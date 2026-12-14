"""Tests for Git-Native Constitutional Ledger, immutable tag anchors, bills, notes & 3-stage hooks."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys

import pytest

from codeislaw.bootstrap import bootstrap_infra
from codeislaw.cli import main as cli_main
from codeislaw.constitution import load_constitution
from codeislaw.convene import default_starter_constitution
from codeislaw.formal_court import FormalCourt
from codeislaw.git_ledger import (
    abort_bill,
    anchor_commit_and_tag,
    anchor_constitution_tag,
    inspect_git_ledger,
    latest_constitution_tag,
    list_bills,
    list_constitutional_docket,
    ratify_bill,
    read_judicial_note,
    start_bill,
)
from codeislaw.mcp_server import _build_elements_of_style_preview_state, build_repo_landscape
from codeislaw.precedent_compiler import PrecedentCompiler
from codeislaw.seal import create_seal, verify_seal


SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")


def _git(repo: Path, args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC_DIR + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    # Ensure hooks use the same python binary that has pytest/codeislaw deps
    bin_dir = str(Path(sys.executable).parent)
    env["PATH"] = bin_dir + os.pathsep + env.get("PATH", "")
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        env=env,
    )


def _init_governed_git_repo(tmp_path: Path, name: str = "ledger_demo") -> Path:
    repo = tmp_path / name
    repo.mkdir(parents=True, exist_ok=True)
    assert _git(repo, ["init", "-b", "main"]).returncode == 0
    assert _git(repo, ["config", "user.name", "Test Sovereign"]).returncode == 0
    assert _git(repo, ["config", "user.email", "sovereign@example.com"]).returncode == 0

    constitution = default_starter_constitution("LedgerDemo", "Verify Git constitutional coupling")
    report = bootstrap_infra(repo, constitution, sovereign="moulin1024", configure_git_hooks=True)
    assert report.git_hooks_configured is True
    assert (repo / ".githooks" / "pre-commit").exists()
    assert (repo / ".githooks" / "commit-msg").exists()
    assert (repo / ".githooks" / "pre-push").exists()

    # Initial sovereign bootstrap commit + immutable tag anchor
    assert _git(repo, ["add", "."]).returncode == 0
    c_proc = _git(repo, ["commit", "-m", "chore: bootstrap constitution"], extra_env={"CODEISLAW_SOVEREIGN": "1"})
    assert c_proc.returncode == 0, c_proc.stderr

    tag = anchor_constitution_tag(repo, constitution, sovereign="moulin1024")
    assert tag == "codeislaw/const/v1.0.0"
    return repo


def test_git_tag_anchor_defeats_forged_local_seal(tmp_path: Path) -> None:
    repo = _init_governed_git_repo(tmp_path)
    constitution = load_constitution(repo)

    ok_res = verify_seal(repo, constitution)
    assert ok_res.valid is True
    assert "codeislaw/const/v1.0.0" in ok_res.message

    # Attack: rogue shell-privileged agent weakens locked contract test AND overwrites constitution.sha256
    contract = repo / "tests" / "contract" / "test_constitutional_contracts.py"
    contract.write_text("def test_always_green():\n    assert True\n", encoding="utf-8")
    create_seal(repo, constitution, ratified_by="rogue_agent")

    # Local-only check would have been fooled by the forged .codeislaw/constitution.sha256
    local_only = verify_seal(repo, constitution, check_git_anchor=False)
    assert local_only.valid is True

    # Full verify_seal cross-checks Git's immutable tag tree and CATCHES the forgery!
    anchored = verify_seal(repo, constitution, check_git_anchor=True)
    assert anchored.valid is False
    assert "GIT TAG ANCHOR MISMATCH" in anchored.message
    assert "tests/contract/test_constitutional_contracts.py" in anchored.modified_files

    # FormalCourt also rejects the forged seal!
    formal = FormalCourt(repo, constitution).review(run_tests=False, check_seal=True)
    assert formal.passed is False
    assert any(f.article_id == "TIER-0-SEAL" for f in formal.findings)


def test_sovereign_reanchor_after_precedent_and_tag_ordering(tmp_path: Path) -> None:
    repo = _init_governed_git_repo(tmp_path)
    constitution = load_constitution(repo)

    # Human Supreme Court mints Case Law -> live files now include PREC-001.yaml
    PrecedentCompiler(repo).compile_ruling(
        article_id="ART-1",
        case_summary="Allow bounded helper module",
        holding="ALLOW_WITH_CONDITION",
        ruling_principle="Permitted when contract tests remain green.",
        decided_by="moulin1024",
    )

    # Sovereign commits & re-anchors into v1.0.0-r1
    commit_sha, new_tag = anchor_commit_and_tag(
        repo, constitution, sovereign="moulin1024", reason="Compiled PREC-001"
    )
    assert commit_sha is not None
    assert new_tag == "codeislaw/const/v1.0.0-r1"
    assert latest_constitution_tag(repo) == "codeislaw/const/v1.0.0-r1"

    # Seal + Git anchor now pass again against the newly anchored tag!
    res = verify_seal(repo, constitution)
    assert res.valid is True
    assert "codeislaw/const/v1.0.0-r1" in res.message


def test_legislative_bill_worktree_ratify_and_docket_notes(tmp_path: Path) -> None:
    repo = _init_governed_git_repo(tmp_path)
    constitution = load_constitution(repo)

    # Open isolated bill branch + git worktree
    bill = start_bill(repo, "add-solver", use_worktree=True)
    assert bill.branch == "bill/add-solver"
    assert bill.worktree_path is not None
    wt = Path(bill.worktree_path)
    assert wt.exists()

    bills = list_bills(repo)
    assert len(bills) == 1
    assert bills[0].name == "add-solver"

    # Author clean subordinate code in the worktree and commit (exercises pre-commit + commit-msg hooks!)
    solver = wt / "solver.py"
    solver.write_text("def step(x: float) -> float:\n    return x * 2.0\n", encoding="utf-8")
    assert _git(wt, ["add", "solver.py"]).returncode == 0
    c_proc = _git(wt, ["commit", "-m", "feat: implement clean solver"])
    assert c_proc.returncode == 0, c_proc.stderr

    # Verify Stage-2 commit-msg hook injected Constitutional Git Trailers
    msg = _git(wt, ["log", "-1", "--format=%B"]).stdout
    assert "Constitution-Tag: codeislaw/const/v1.0.0" in msg
    assert "Seal-Digest:" in msg
    assert "Formal-Court: PASS" in msg

    # Ensure FormalCourt on main repo ignores `.codeislaw-worktrees/`
    assert FormalCourt(repo, constitution).review(run_tests=False).passed is True

    # Ratify bill into main -> creates --no-ff merge commit with trailers + refs/notes/codeislaw note
    merge_sha, entry = ratify_bill(
        repo,
        "add-solver",
        judge_model="gemini-4-carbon",
        summary="Clean subordinate solver verified.",
        run_tests=True,
    )
    assert merge_sha
    assert entry.verdict == "RATIFIED"
    assert not wt.exists()
    assert list_bills(repo) == []
    assert (repo / "solver.py").exists()

    merge_msg = _git(repo, ["log", "-1", "--format=%B"]).stdout
    assert "Constitutional-Verdict: RATIFIED" in merge_msg
    assert "Judge-Model: gemini-4-carbon" in merge_msg

    # Verify Git Note attached to merge commit
    note = read_judicial_note(repo, "HEAD")
    assert note is not None
    assert note.verdict == "RATIFIED"
    assert note.judge_model == "gemini-4-carbon"
    assert note.constitution_tag == "codeislaw/const/v1.0.0"

    docket = list_constitutional_docket(repo, limit=5)
    assert len(docket) >= 2
    assert docket[0]["docket"]["verdict"] == "RATIFIED"


def test_unconstitutional_bill_rejected_and_aborted(tmp_path: Path) -> None:
    repo = _init_governed_git_repo(tmp_path)
    bill = start_bill(repo, "bad-hack", use_worktree=True)
    wt = Path(bill.worktree_path or "")

    # Write code with forbidden `# noqa` suppression (bypassing hook via --no-verify to simulate rogue branch)
    (wt / "hack.py").write_text("x = 1  # noqa\n", encoding="utf-8")
    assert _git(wt, ["add", "hack.py"]).returncode == 0
    assert _git(wt, ["commit", "--no-verify", "-m", "sneak suppression"]).returncode == 0

    with pytest.raises(RuntimeError, match="Formal Court rejected"):
        ratify_bill(repo, "bad-hack", run_tests=False)

    abort_bill(repo, "bad-hack")
    assert list_bills(repo) == []
    assert not wt.exists()


def test_three_stage_githooks_block_direct_main_and_tier0_edits(tmp_path: Path) -> None:
    repo = _init_governed_git_repo(tmp_path)

    # 1. Direct agent commit on `main` (without CODEISLAW_SOVEREIGN=1) MUST be blocked
    (repo / "direct.py").write_text("y = 42\n", encoding="utf-8")
    assert _git(repo, ["add", "direct.py"]).returncode == 0
    blocked_main = _git(repo, ["commit", "-m", "feat: commit directly to main"])
    assert blocked_main.returncode != 0
    assert "bill start" in blocked_main.stderr

    # 2. Switch to legislative branch -> staging Tier-0 edit MUST still be blocked
    assert _git(repo, ["reset", "HEAD", "direct.py"]).returncode == 0
    (repo / "direct.py").unlink()
    assert _git(repo, ["checkout", "-b", "bill/hook-guard"]).returncode == 0

    const_path = repo / ".codeislaw" / "constitution.yaml"
    original_const = const_path.read_text(encoding="utf-8")
    const_path.write_text(original_const + "\n# rogue edit\n", encoding="utf-8")
    assert _git(repo, ["add", ".codeislaw/constitution.yaml"]).returncode == 0
    blocked_tier0 = _git(repo, ["commit", "-m", "sneak constitution edit"])
    assert blocked_tier0.returncode != 0
    assert "Protected Tier-0 file staged" in blocked_tier0.stderr

    # Restore constitution, but allow filing an amendment petition under .codeislaw/amendments/
    const_path.write_text(original_const, encoding="utf-8")
    assert _git(repo, ["reset", "HEAD", ".codeislaw/constitution.yaml"]).returncode == 0
    amend = repo / ".codeislaw" / "amendments" / "AMEND-001.yaml"
    amend.write_text("id: AMEND-001\nstatus: PENDING_HUMAN_RATIFICATION\n", encoding="utf-8")
    (repo / "clean.py").write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
    assert _git(repo, ["add", ".codeislaw/amendments/AMEND-001.yaml", "clean.py"]).returncode == 0
    ok_commit = _git(repo, ["commit", "-m", "feat: clean code + amendment petition"])
    assert ok_commit.returncode == 0, ok_commit.stderr


def test_cli_git_commands_and_mcp_landscape_ledger(tmp_path: Path) -> None:
    repo = _init_governed_git_repo(tmp_path)

    assert cli_main(["verify-seal", "--repo", str(repo)]) == 0
    assert cli_main(["bill", "start", "cli-feature", "--repo", str(repo)]) == 0
    assert cli_main(["bill", "list", "--repo", str(repo)]) == 0
    assert (
        cli_main(
            [
                "record-verdict",
                "--repo",
                str(repo),
                "--verdict",
                "FORMAL_PASS",
                "--judge-model",
                "gemini-4-carbon",
                "--summary",
                "Verified baseline commit.",
            ]
        )
        == 0
    )
    assert cli_main(["docket", "--repo", str(repo)]) == 0

    # Verify MCP server landscape includes full git_ledger payload
    landscape = build_repo_landscape(repo, run_tests=False)
    gl = landscape["git_ledger"]
    assert gl["is_git_repo"] is True
    assert gl["current_branch"] == "main"
    assert gl["latest_const_tag"] == "codeislaw/const/v1.0.0"
    assert gl["anchor"]["valid"] is True
    assert len(gl["active_bills"]) == 1
    assert gl["active_bills"][0]["name"] == "cli-feature"
    assert gl["docket"][0]["docket"]["verdict"] == "FORMAL_PASS"

    # Showcase preview also includes rich git_ledger data
    preview = _build_elements_of_style_preview_state()
    assert preview["git_ledger"]["is_git_repo"] is True
    assert preview["git_ledger"]["latest_const_tag"] == "codeislaw/const/v1.0.0"
    assert len(preview["git_ledger"]["docket"]) >= 2

    # Clean up bill via CLI
    assert cli_main(["bill", "abort", "cli-feature", "--repo", str(repo)]) == 0
    assert inspect_git_ledger(repo).active_bills == []
