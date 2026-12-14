"""Tests for 5-layer Constitutional Infra bootstrapping, Archaeology, SHA-256 Seal, Native Antigravity Hooks, and Amendments."""

import json
from pathlib import Path
import subprocess
import sys

from codeislaw.amendments import decide_amendment, file_amendment, list_amendments
from codeislaw.bootstrap import bootstrap_infra
from codeislaw.constitution import load_constitution
from codeislaw.convene import default_starter_constitution, scan_repo_archaeology
from codeislaw.formal_court import FormalCourt
from codeislaw.models import ConventionTurnRecord
from codeislaw.seal import verify_seal


def test_greenfield_bootstrap_creates_all_five_layers_and_native_antigravity_hooks(tmp_path: Path) -> None:
    repo = tmp_path / "new_solver"
    const = default_starter_constitution("SolverX", goal="Build deterministic solver")
    transcript = [
        ConventionTurnRecord(stage="INVARIANTS", speaker="framer_agent", content="What must never break?"),
        ConventionTurnRecord(stage="INVARIANTS", speaker="human_sovereign", content="Conservation & float64."),
    ]

    report = bootstrap_infra(repo, const, sovereign="alice", transcript=transcript)
    assert report.mode == "greenfield"
    assert report.seal is not None

    # Verify all 5 layers exist
    assert (repo / ".codeislaw/constitution.yaml").exists()
    assert (repo / ".codeislaw/constitution.sha256").exists()
    assert (repo / ".codeislaw/convention_transcript.json").exists()
    assert (repo / "tests/contract/test_constitutional_contracts.py").exists()
    assert (repo / ".githooks/pre-commit").exists()
    assert (repo / ".github/CODEOWNERS").exists()
    assert (repo / ".github/workflows/codeislaw-review.yml").exists()
    assert (repo / ".agents/hooks.json").exists()
    assert (repo / ".agents/hooks-scripts/session_start.py").exists()
    assert (repo / ".agents/hooks-scripts/amendment_gate.py").exists()
    assert (repo / ".agents/hooks-scripts/formal_court_stop.py").exists()
    assert (repo / "AGENTS.md").exists()
    assert "@alice" in (repo / ".github/CODEOWNERS").read_text(encoding="utf-8")

    # Seal verifies cleanly
    assert verify_seal(repo, const).valid

    # 1. Test SessionStart hook
    s_start = repo / ".agents/hooks-scripts/session_start.py"
    start_out = json.loads(
        subprocess.run(
            [sys.executable, str(s_start)],
            input=json.dumps({"workspacePaths": [str(repo)], "cwd": str(repo)}),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert "injectSteps" in start_out
    assert "INTACT" in start_out["injectSteps"][0]["systemMessage"]["systemMessage"]

    # 2. Test PreToolUse Amendment Gate hook (deny Tier-0 edit, deny # noqa, force_ask shell, allow safe write)
    s_gate = repo / ".agents/hooks-scripts/amendment_gate.py"

    deny_tier0 = json.loads(
        subprocess.run(
            [sys.executable, str(s_gate)],
            input=json.dumps(
                {
                    "cwd": str(repo),
                    "toolCall": {
                        "name": "edit_file",
                        "args": {
                            "Path": str(repo / "tests/contract/test_constitutional_contracts.py"),
                            "Replacement": "pass",
                        },
                    },
                }
            ),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert deny_tier0["decision"] == "deny"

    deny_noqa = json.loads(
        subprocess.run(
            [sys.executable, str(s_gate)],
            input=json.dumps(
                {
                    "cwd": str(repo),
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": str(repo / "src/a.py"), "Content": "x = 1  # noqa\n"},
                    },
                }
            ),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert deny_noqa["decision"] == "deny"

    ask_shell = json.loads(
        subprocess.run(
            [sys.executable, str(s_gate)],
            input=json.dumps(
                {
                    "cwd": str(repo),
                    "toolCall": {
                        "name": "run_command",
                        "args": {"CommandLine": "sed -i 's/a/b/' .codeislaw/constitution.yaml"},
                    },
                }
            ),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert ask_shell["decision"] == "force_ask"

    allow_safe = json.loads(
        subprocess.run(
            [sys.executable, str(s_gate)],
            input=json.dumps(
                {
                    "cwd": str(repo),
                    "toolCall": {
                        "name": "write_file",
                        "args": {"Path": str(repo / "src/a.py"), "Content": "x = 1\n"},
                    },
                }
            ),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert allow_safe["decision"] == "allow"

    # 3. Test Stop hook (allows stop when clean, forces continue on violation, respects continuationActive guard)
    s_stop = repo / ".agents/hooks-scripts/formal_court_stop.py"
    stop_ok = json.loads(
        subprocess.run(
            [sys.executable, str(s_stop)],
            input=json.dumps({"cwd": str(repo), "terminationReason": "NO_TOOL_CALL", "continuationActive": False}),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert stop_ok == {}

    # Introduce suppression violation -> Stop hook forces continuation!
    (repo / "src").mkdir()
    (repo / "src/bad.py").write_text("x = 1  # noqa\n", encoding="utf-8")
    stop_cont = json.loads(
        subprocess.run(
            [sys.executable, str(s_stop)],
            input=json.dumps({"cwd": str(repo), "terminationReason": "NO_TOOL_CALL", "continuationActive": False}),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert stop_cont["decision"] == "continue"

    # Loop guard: if continuationActive is already True, do not loop infinitely
    stop_guard = json.loads(
        subprocess.run(
            [sys.executable, str(s_stop)],
            input=json.dumps({"cwd": str(repo), "terminationReason": "NO_TOOL_CALL", "continuationActive": True}),
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    assert stop_guard == {}


def test_brownfield_archaeology_and_non_destructive_bootstrap(tmp_path: Path) -> None:
    repo = tmp_path / "legacy_code"
    (repo / "src").mkdir(parents=True)
    (repo / "src/main.f90").write_text("program solver\n  implicit none\nend program\n", encoding="utf-8")
    (repo / "tests/contract").mkdir(parents=True)
    existing_contract = repo / "tests/contract/test_constitutional_contracts.py"
    existing_contract.write_text("# Existing golden parity test\ndef test_golden(): assert True\n", encoding="utf-8")

    arch = scan_repo_archaeology(repo)
    assert arch.mode == "brownfield"
    assert arch.languages[".f90"] == 1
    assert "src/main.f90" in arch.snippets

    const = default_starter_constitution("LegacyPort")
    report = bootstrap_infra(repo, const)
    assert report.mode == "brownfield"
    assert "tests/contract/test_constitutional_contracts.py" in report.skipped_existing
    assert "# Existing golden parity test" in existing_contract.read_text(encoding="utf-8")
    assert verify_seal(repo, const).valid


def test_tampering_breaks_seal_and_fails_formal_court_until_ratified(tmp_path: Path) -> None:
    repo = tmp_path / "sealed_repo"
    const = default_starter_constitution("SealedProj")
    bootstrap_infra(repo, const)

    contract_file = repo / "tests/contract/test_constitutional_contracts.py"
    contract_file.write_text(contract_file.read_text(encoding="utf-8") + "\n# loosened\n", encoding="utf-8")

    seal_res = verify_seal(repo, load_constitution(repo))
    assert not seal_res.valid
    assert "tests/contract/test_constitutional_contracts.py" in seal_res.modified_files

    formal = FormalCourt(repo, load_constitution(repo)).review(run_tests=False)
    assert not formal.passed
    assert any(f.article_id == "TIER-0-SEAL" for f in formal.findings)

    prop = file_amendment(
        repo,
        target_path="tests/contract/test_constitutional_contracts.py",
        proposed_change_summary="Add extra check",
        justification="Approved update",
    )
    assert len(list_amendments(repo)) == 1
    approved = decide_amendment(repo, prop.id, "APPROVED", sovereign="lead_scientist")
    assert approved.status == "APPROVED"
    assert verify_seal(repo, load_constitution(repo)).valid
