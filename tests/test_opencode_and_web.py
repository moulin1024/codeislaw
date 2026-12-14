"""Tests for OpenCode cross-model plugin bridge/exporter and standalone browser Courtroom server."""

import json
from pathlib import Path
import subprocess
import sys

from starlette.testclient import TestClient

from codeislaw.amendments import file_amendment
from codeislaw.bootstrap import bootstrap_infra
from codeislaw.cli import main as cli_main
from codeislaw.constitution import load_constitution
from codeislaw.convene import default_starter_constitution
from codeislaw.opencode_bridge import evaluate_post_tool, evaluate_pre_tool, evaluate_status
from codeislaw.opencode_export import export_opencode_bundle
from codeislaw.seal import verify_seal
from codeislaw.web_courtroom import create_courtroom_web_app


def test_opencode_bridge_pre_post_and_status(tmp_path: Path) -> None:
    repo = tmp_path / "oc_repo"
    bootstrap_infra(repo, default_starter_constitution("OCProj", goal="Cross-model solver"))

    # 1. Pre-tool blocks direct Tier-0 write & edit
    d1 = evaluate_pre_tool(
        repo,
        {"tool": "write", "args": {"filePath": str(repo / ".codeislaw/constitution.yaml"), "content": "x"}},
    )
    assert d1["decision"] == "deny"

    d2 = evaluate_pre_tool(
        repo,
        {
            "tool": "edit",
            "args": {
                "filePath": str(repo / "tests/contract/test_constitutional_contracts.py"),
                "newString": "assert True",
            },
        },
    )
    assert d2["decision"] == "deny"

    # 2. Pre-tool blocks verification suppressions in subordinate .py files
    d3 = evaluate_pre_tool(
        repo,
        {"tool": "write", "args": {"filePath": str(repo / "src/a.py"), "content": "x = 1  # noqa\n"}},
    )
    assert d3["decision"] == "deny"

    # 3. Pre-tool blocks mutating bash command on Tier-0 paths
    d4 = evaluate_pre_tool(
        repo,
        {"tool": "bash", "args": {"command": "sed -i 's/1e-12/1e-2/' tests/contract/test_constitutional_contracts.py"}},
    )
    assert d4["decision"] == "deny"

    # 4. Pre-tool allows normal subordinate writes & amendment proposals
    assert evaluate_pre_tool(
        repo,
        {"tool": "write", "args": {"filePath": str(repo / "src/a.py"), "content": "x = 1\n"}},
    )["decision"] == "allow"
    assert evaluate_pre_tool(
        repo,
        {"tool": "write", "args": {"filePath": str(repo / ".codeislaw/amendments/AMEND-001.yaml"), "content": "id: AMEND-001"}},
    )["decision"] == "allow"

    # 5. Status & Post-tool Formal Court checks
    assert "INTACT" in evaluate_status(repo)
    assert evaluate_post_tool(repo) == ""

    # Introduce suppression directly on disk -> post-tool Formal Court catches it!
    (repo / "src").mkdir()
    (repo / "src/bad.py").write_text("x = 1  # type: ignore\n", encoding="utf-8")
    post_msg = evaluate_post_tool(repo)
    assert "Formal Court REJECTED" in post_msg
    assert "ART-2" in post_msg


def test_opencode_bundle_export_and_typescript_syntax(tmp_path: Path) -> None:
    target = tmp_path / ".opencode"
    written = export_opencode_bundle(
        target_dir=target,
        judge_model="google/gemini-4-carbon",
        legislator_model="anthropic/claude-sonnet-4-5",
    )
    rels = {p.relative_to(target).as_posix() for p in written}
    assert rels == {
        "package.json",
        "plugins/codeislaw.ts",
        "agents/codeislaw-judge.md",
        "agents/codeislaw-legislator.md",
        "skills/codeislaw/SKILL.md",
        "opencode.example.json",
    }

    judge_md = (target / "agents/codeislaw-judge.md").read_text(encoding="utf-8")
    assert "model: google/gemini-4-carbon" in judge_md
    assert "write: false" in judge_md
    assert "bash: false" in judge_md

    # Verify generated TypeScript plugin parses cleanly with esbuild!
    esbuild_bin = Path(__file__).resolve().parents[1] / "dashboard/node_modules/.bin/esbuild"
    if esbuild_bin.exists():
        proc = subprocess.run(
            [str(esbuild_bin), str(target / "plugins/codeislaw.ts")],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "CodeIsLawPlugin" in proc.stdout


def test_cli_init_with_opencode_and_export_opencode(tmp_path: Path) -> None:
    repo = tmp_path / "dual_repo"
    assert cli_main(["init", str(repo), "--name", "Dual", "--with-opencode", "--judge-model", "openai/gpt-5"]) == 0
    assert (repo / ".agents/hooks.json").exists()
    assert (repo / ".opencode/plugins/codeislaw.ts").exists()
    assert "model: openai/gpt-5" in (repo / ".opencode/agents/codeislaw-judge.md").read_text(encoding="utf-8")


def test_standalone_browser_courtroom_http_api(tmp_path: Path) -> None:
    # 1. Empty / unconstituted repo served over HTTP
    empty_dir = tmp_path / "empty_proj"
    empty_dir.mkdir()
    client_empty = TestClient(create_courtroom_web_app(default_repo=str(empty_dir)))

    r_html = client_empty.get("/")
    assert r_html.status_code == 200
    assert "Code is Law" in r_html.text

    r_health = client_empty.get("/healthz")
    assert r_health.status_code == 200 and r_health.json()["status"] == "ok"

    r_empty = client_empty.post("/api/tool/app_get_landscape", json={})
    assert r_empty.status_code == 200
    sc_empty = r_empty.json()["structuredContent"]
    assert sc_empty["has_constitution"] is False
    assert sc_empty["constitution_file_path"].endswith(".codeislaw/constitution.yaml")

    # 2. Live governed repo over HTTP: Formal Court, Precedent compilation, & Amendment ratification
    gov_dir = tmp_path / "gov_proj"
    bootstrap_infra(gov_dir, default_starter_constitution("WebGov", goal="Browser test"))
    client = TestClient(create_courtroom_web_app(default_repo=str(gov_dir)))

    r_fc = client.post("/api/tool/app_run_formal_court", json={"run_tests": True})
    assert r_fc.status_code == 200
    assert r_fc.json()["structuredContent"]["formal"]["passed"] is True
    assert r_fc.json()["structuredContent"]["formal"]["contract_tests_passed"] is True

    r_prec = client.post(
        "/api/tool/app_compile_precedent",
        json={
            "article_id": "ART-1",
            "holding": "ALLOW_WITH_CONDITION",
            "case_summary": "Browser bench ruling",
            "ruling_principle": "Allowed under verified condition.",
        },
    )
    assert r_prec.status_code == 200
    assert len(r_prec.json()["structuredContent"]["precedents"]) == 1
    assert verify_seal(gov_dir, load_constitution(gov_dir)).valid

    prop = file_amendment(gov_dir, "tests/contract/test_constitutional_contracts.py", "Update", "Valid")
    r_am = client.post(
        "/api/tool/app_decide_amendment",
        json={"amendment_id": prop.id, "decision": "APPROVED", "sovereign": "chair"},
    )
    assert r_am.status_code == 200
    assert r_am.json()["structuredContent"]["amendments"][0]["status"] == "APPROVED"
    assert verify_seal(gov_dir, load_constitution(gov_dir)).valid
