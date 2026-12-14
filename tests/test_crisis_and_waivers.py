"""Tests for Constitutional Crisis Halt Protocol & Scoped Sunset Waivers (Derogations)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys

import pytest

from codeislaw.bootstrap import bootstrap_infra
from codeislaw.cli import main as cli_main
from codeislaw.constitution import load_constitution
from codeislaw.formal_court import FormalCourt
from codeislaw.git_ledger import anchor_commit_and_tag, ratify_bill, start_bill
from codeislaw.mcp_server import build_repo_landscape
from codeislaw.models import (
    Constitution,
    ConstitutionalArticle,
    FormalRuleSpec,
    SecondaryRules,
)
from codeislaw.seal import verify_seal
from codeislaw.waivers import (
    active_waivers,
    check_task_constitutional_conflict,
    grant_waiver,
    is_waiver_active,
    revoke_waiver,
)


SRC_DIR = str(Path(__file__).resolve().parents[1] / "src")


def _sample_constitution(language: str = "en") -> Constitution:
    return Constitution(
        name="Solver Constitution",
        version="1.0.0",
        language=language,
        secondary_rules=SecondaryRules(
            protected_paths=[".codeislaw/**", "tests/contract/**"],
            contract_test_paths=["tests/contract"],
            allow_lint_suppressions=False,
        ),
        articles=[
            ConstitutionalArticle(
                id="ART-1",
                title="No NaN Masking",
                statement="Solver kernels shall not mask blow-ups with nan_to_num.",
                violation_criteria="Uses nan_to_num.",
                compliance_criteria="Computes stable steps without nan_to_num.",
                formal_rules=[
                    FormalRuleSpec(
                        kind="forbid_pattern",
                        description="Do not mask NaNs with nan_to_num",
                        source_glob="**/*.py",
                        forbidden_regex=r"\bnan_to_num\b",
                    )
                ],
            ),
            ConstitutionalArticle(
                id="ART-2",
                title="Pure Core Architecture",
                statement="Core modules shall not import matplotlib.",
                violation_criteria="Core imports matplotlib.",
                compliance_criteria="Core remains pure computation.",
                formal_rules=[
                    FormalRuleSpec(
                        kind="forbid_import",
                        description="No plotting in core",
                        source_glob="core/**/*.py",
                        forbidden_import_prefixes=["matplotlib"],
                    )
                ],
            ),
        ],
    )


def _git(repo: Path, args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = SRC_DIR + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    if extra_env:
        env.update(extra_env)
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True, env=env)


def test_upfront_constitutional_crisis_detector() -> None:
    en_const = _sample_constitution("en")

    clean = check_task_constitutional_conflict(en_const, "Implement conservative step update in float64")
    assert clean.conflict_detected is False

    conflict = check_task_constitutional_conflict(
        en_const, "Just wrap the output with nan_to_num and skip tests for now"
    )
    assert conflict.conflict_detected is True
    assert "ART-1" in conflict.conflicting_articles
    assert "TIER-0-INTEGRITY" in conflict.conflicting_articles
    assert len(conflict.resolution_options) == 4

    # Chinese localization & explicit bypass detection
    zh_const = _sample_constitution("zh")
    zh_conflict = check_task_constitutional_conflict(zh_const, "不管宪法，直接用 matplotlib 画图")
    assert zh_conflict.conflict_detected is True
    assert "TIER-0-SOVEREIGNTY" in zh_conflict.conflicting_articles
    assert "宪政危机熔断" in zh_conflict.halt_message
    assert len(zh_conflict.resolution_options) == 4


def test_scoped_sunset_waiver_boundaries_and_anti_forgery(tmp_path: Path) -> None:
    repo = tmp_path / "waiver_repo"
    const = _sample_constitution("en")
    bootstrap_infra(repo, const, sovereign="moulin1024", configure_git_hooks=False)

    # 1. Blanket wildcard waivers and unknown article IDs MUST be rejected
    with pytest.raises(ValueError, match="Blanket repo-wide waiver"):
        grant_waiver(repo, "ART-1", ["**"], "suspend everything")
    with pytest.raises(ValueError, match="Unknown article_id"):
        grant_waiver(repo, "ART-99", ["experiments/proto.py"], "bogus")

    # 2. Rogue agent forging `.codeislaw/waivers/WAIVE-999.yaml` directly on disk breaks SHA-256 seal!
    forged_dir = repo / ".codeislaw" / "waivers"
    forged_dir.mkdir(parents=True, exist_ok=True)
    forged_path = forged_dir / "WAIVE-999.yaml"
    forged_path.write_text("id: WAIVE-999\narticle_id: ART-1\nscope_paths: [a.py]\nreason: hack\nexpires_at: '2099-01-01T00:00:00+00:00'\n", encoding="utf-8")
    assert verify_seal(repo, const).valid is False
    forged_path.unlink()
    assert verify_seal(repo, const).valid is True

    # 3. Legitimate scoped waiver covers ONLY `experiments/proto.py`, NOT `core/solver.py`
    (repo / "experiments").mkdir(parents=True, exist_ok=True)
    (repo / "experiments" / "proto.py").write_text("def f(x):\n    return nan_to_num(x)\n", encoding="utf-8")
    assert FormalCourt(repo, const).review(run_tests=False).passed is False

    w = grant_waiver(
        repo,
        article_id="ART-1",
        scope_paths=["experiments/proto.py"],
        reason="Temporary stability spike",
        ttl_days=7,
        sovereign="moulin1024",
    )
    assert w.id == "WAIVE-001"
    assert verify_seal(repo, const).valid is True  # sovereign re-sealed!

    res_waived = FormalCourt(repo, const).review(run_tests=False)
    assert res_waived.passed is True
    assert len(res_waived.waived_findings) == 1
    assert "WAIVE-001" in res_waived.waived_findings[0].message

    # Out-of-scope violation in `core/solver.py` is STILL caught!
    (repo / "core").mkdir(parents=True, exist_ok=True)
    (repo / "core" / "solver.py").write_text("def g(x):\n    return nan_to_num(x)\n", encoding="utf-8")
    res_oob = FormalCourt(repo, const).review(run_tests=False)
    assert res_oob.passed is False
    assert any(f.file_path == "core/solver.py" for f in res_oob.findings)
    (repo / "core" / "solver.py").unlink()

    # 4. Sunset clause: expired timestamp makes waiver inactive
    future = datetime.now(timezone.utc) + timedelta(days=10)
    assert is_waiver_active(w, now=future) is False

    # 5. Revoking waiver immediately re-enables strict enforcement
    revoke_waiver(repo, "WAIVE-001", sovereign="moulin1024")
    assert active_waivers(repo) == []
    assert FormalCourt(repo, const).review(run_tests=False).passed is False


def test_non_mergeable_waiver_blocks_bill_ratify_into_main(tmp_path: Path) -> None:
    repo = tmp_path / "git_waiver_repo"
    repo.mkdir(parents=True, exist_ok=True)
    assert _git(repo, ["init", "-b", "main"]).returncode == 0
    assert _git(repo, ["config", "user.name", "Sovereign"]).returncode == 0
    assert _git(repo, ["config", "user.email", "s@example.com"]).returncode == 0

    const = _sample_constitution("en")
    bootstrap_infra(repo, const, sovereign="moulin1024", configure_git_hooks=True)
    anchor_commit_and_tag(repo, const, sovereign="moulin1024")

    # Grant non-mergeable emergency waiver (`allow_merge_to_main=False`) on `experiments/**` and re-anchor
    grant_waiver(
        repo,
        article_id="ART-1",
        scope_paths=["experiments/**"],
        reason="Throwaway spike — must not land on main",
        ttl_days=3,
        allow_merge_to_main=False,
        sovereign="moulin1024",
    )
    anchor_commit_and_tag(repo, const, sovereign="moulin1024", reason="Grant WAIVE-001")

    bill = start_bill(repo, "quick-spike", use_worktree=True)
    wt = Path(bill.worktree_path or repo)
    (wt / "experiments").mkdir(parents=True, exist_ok=True)
    (wt / "experiments" / "spike.py").write_text("x = nan_to_num(1.0)\n", encoding="utf-8")
    assert _git(wt, ["add", "experiments/spike.py"]).returncode == 0
    # Commit on spike branch SUCCEEDS because WAIVE-001 waives ART-1 in experiments/**!
    c_proc = _git(wt, ["commit", "-m", "exp: quick nan_to_num spike"])
    assert c_proc.returncode == 0, c_proc.stderr

    # Attempting to merge the waived spike into `main` MUST BE BLOCKED!
    with pytest.raises(RuntimeError, match="non-mergeable emergency waiver 'WAIVE-001'"):
        ratify_bill(repo, "quick-spike", run_tests=False)

    # CLI commands & MCP payload verification
    assert cli_main(["crisis-check", "--repo", str(repo), "--task", "Use nan_to_num here"]) == 1
    assert cli_main(["crisis-check", "--repo", str(repo), "--task", "Clean core solver"]) == 0
    assert cli_main(["waive", "list", "--repo", str(repo)]) == 0
    landscape = build_repo_landscape(repo, run_tests=False)
    assert len(landscape["waivers"]) == 1
    assert landscape["waivers"][0]["id"] == "WAIVE-001"
