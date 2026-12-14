"""Tests for Tier-1 Functional Statutes (Kelsen Stufenbau), auto L2 escalation & Courtroom payload."""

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
from codeislaw.git_ledger import (
    anchor_commit_and_tag,
    ratify_bill,
    read_judicial_note,
    start_bill,
)
from codeislaw.judicial_court import JudicialCourt, MockJudicialBackend
from codeislaw.mcp_server import _build_elements_of_style_preview_state, build_repo_landscape
from codeislaw.models import CourtTier
from codeislaw.seal import verify_seal
from codeislaw.statutes import list_statutes, register_statute, repeal_statute


SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")


def _git(repo: Path, args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC_DIR + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    if extra_env:
        env.update(extra_env)
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True, env=env)


def test_statute_registration_seal_and_auto_l2_escalation(tmp_path: Path) -> None:
    repo = tmp_path / "core_repo"
    const = default_starter_constitution("CoreEngine", "Conservative numerical engine")
    bootstrap_infra(repo, const, sovereign="moulin1024", configure_git_hooks=False)

    (repo / "core").mkdir(parents=True, exist_ok=True)
    (repo / "core" / "kernel.py").write_text("def step_kernel(u):\n    return u\n", encoding="utf-8")
    (repo / "io_util").mkdir(parents=True, exist_ok=True)
    (repo / "io_util" / "exporter.py").write_text("def dump(u):\n    return str(u)\n", encoding="utf-8")

    st = register_statute(
        repo_root=repo,
        title="Core Numerical Kernel",
        module_paths=["core/kernel.py"],
        enacts_articles=["ART-1"],
        normative_contract="Preserves second-order conservative updates in float64; shall not substitute lower-order approximations.",
        sovereign="moulin1024",
    )
    assert st.id == "STAT-001"
    assert verify_seal(repo, const).valid is True
    assert "STAT-001" in (repo / "AGENTS.md").read_text(encoding="utf-8")

    # Tampering with `.codeislaw/statutes/STAT-001.yaml` breaks Tier-0 SHA-256 seal!
    st_file = repo / ".codeislaw" / "statutes" / "STAT-001.yaml"
    orig_yaml = st_file.read_text(encoding="utf-8")
    st_file.write_text(orig_yaml.replace("true", "false"), encoding="utf-8")
    assert verify_seal(repo, const).valid is False
    st_file.write_text(orig_yaml, encoding="utf-8")
    assert verify_seal(repo, const).valid is True

    court = JudicialCourt(MockJudicialBackend(), repo_root=repo)

    # 1. Tier-2 outer glue diff (`io_util/exporter.py`) -> stays on L1 Magistrate Fast Path (0 judge tokens!)
    tier2_diff = "diff --git a/io_util/exporter.py b/io_util/exporter.py\n+++ b/io_util/exporter.py\n+def fmt(x): return x\n"
    res_t2 = court.review(tier2_diff, "Add export formatting helper", const)
    assert res_t2.court_tier == CourtTier.L1_MAGISTRATE
    assert res_t2.judge_invoked is False
    assert res_t2.touched_statutes == []

    # 2. Tier-1 Functional Statute diff (`core/kernel.py`) -> AUTOMATICALLY ESCALATES TO L2 APPELLATE!
    tier1_diff = "diff --git a/core/kernel.py b/core/kernel.py\n+++ b/core/kernel.py\n+def step_kernel(u): return u * 1.0\n"
    res_t1 = court.review(tier1_diff, "Optimize core kernel", const)
    assert res_t1.court_tier == CourtTier.L2_APPELLATE
    assert res_t1.judge_invoked is True
    assert res_t1.appealed_to_appellate is True
    assert res_t1.touched_statutes == ["STAT-001"]
    assert "carbon" in res_t1.judge_model

    # 3. MCP Courtroom landscape classifies `core/kernel.py` as `tier_1_statute` & `io_util/exporter.py` as `tier_2_regulation`
    landscape = build_repo_landscape(repo, run_tests=False)
    assert len(landscape["statutes"]) == 1
    assert landscape["statutes"][0]["id"] == "STAT-001"
    mods_by_path = {m["path"]: m for m in landscape["modules"]}
    assert mods_by_path["core/kernel.py"]["tier"] == "tier_1_statute"
    assert mods_by_path["core/kernel.py"]["statute_id"] == "STAT-001"
    assert mods_by_path["io_util/exporter.py"]["tier"] == "tier_2_regulation"

    # Showcase preview also includes Tier-1 Statutes (STAT-001, STAT-002)
    preview = _build_elements_of_style_preview_state()
    assert len(preview["statutes"]) == 2
    assert preview["statutes"][0]["id"] == "STAT-001"


def test_statute_enforces_l2_ratify_bill_and_cli_prepare_judge(tmp_path: Path, capsys) -> None:
    repo = tmp_path / "git_statute_repo"
    repo.mkdir(parents=True, exist_ok=True)
    assert _git(repo, ["init", "-b", "main"]).returncode == 0
    assert _git(repo, ["config", "user.name", "Sovereign"]).returncode == 0
    assert _git(repo, ["config", "user.email", "s@example.com"]).returncode == 0

    const = default_starter_constitution("CoreEngine", "Numerical solver")
    bootstrap_infra(repo, const, sovereign="moulin1024", configure_git_hooks=True)
    (repo / "core").mkdir(parents=True, exist_ok=True)
    (repo / "core" / "kernel.py").write_text("def step(u):\n    return u\n", encoding="utf-8")
    assert _git(repo, ["add", "core/kernel.py"]).returncode == 0
    anchor_commit_and_tag(repo, const, sovereign="moulin1024")

    # Register STAT-001 via CLI with `--anchor`
    assert (
        cli_main(
            [
                "statute",
                "register",
                "--repo",
                str(repo),
                "--title",
                "Core Integrator Kernel",
                "--path",
                "core/kernel.py",
                "--article",
                "ART-1",
                "--contract",
                "Preserves conservative second-order updates in float64.",
                "--anchor",
            ]
        )
        == 0
    )
    assert cli_main(["statute", "list", "--repo", str(repo)]) == 0

    # Edit core/kernel.py on a bill worktree
    bill = start_bill(repo, "tune-kernel", use_worktree=True)
    wt = Path(bill.worktree_path or repo)
    (wt / "core" / "kernel.py").write_text("def step(u):\n    return u + 0.0\n", encoding="utf-8")
    assert _git(wt, ["add", "core/kernel.py"]).returncode == 0
    c_proc = _git(wt, ["commit", "-m", "perf: tune core kernel"])
    assert c_proc.returncode == 0, c_proc.stderr

    # `prepare-judge --tier auto` auto-upgrades to L2 Appellate Court because STAT-001 was touched!
    capsys.readouterr()
    assert (
        cli_main(["prepare-judge", "--repo", str(wt), "--base", "main", "--tier", "auto", "--task", "Tune kernel"])
        == 0
    )
    pkt = capsys.readouterr().out
    assert "L2 Appellate Court (Heavyweight Deep Audit — Tier-1 Statute Touched)" in pkt
    assert "[TOUCHED -> MANDATORY L2 SCRUTINY] STAT-001" in pkt

    # Attempting to ratify via L1 Magistrate MUST BE REJECTED!
    with pytest.raises(RuntimeError, match="touches Tier-1 Statute\\(s\\) \\['STAT-001'\\]"):
        ratify_bill(repo, "tune-kernel", court_tier="l1_magistrate", run_tests=False)

    # Ratifying with L2 Appellate succeeds and records `Statutes-Touched: STAT-001` trailer + Git Note!
    merge_sha, entry = ratify_bill(
        repo,
        "tune-kernel",
        court_tier="l2_appellate",
        judge_model="codeislaw-judge/pro",
        run_tests=True,
    )
    assert merge_sha
    assert entry.court_tier == "l2_appellate"
    assert entry.statutes_touched == ["STAT-001"]
    msg = _git(repo, ["log", "-1", "--format=%B"]).stdout
    assert "Statutes-Touched: STAT-001" in msg
    note = read_judicial_note(repo, "HEAD")
    assert note is not None and note.statutes_touched == ["STAT-001"]

    # Repealing STAT-001 works cleanly
    repeal_statute(repo, "STAT-001")
    assert list_statutes(repo) == []
    assert len(list_statutes(repo, include_repealed=True)) == 1
