"""Domain-agnostic tests for JudicialCourt, PrecedentCompiler, CodeIsLawEngine, and CLI."""

from pathlib import Path

from codeislaw.bootstrap import bootstrap_infra
from codeislaw.cli import main as cli_main
from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.convene import default_starter_constitution
from codeislaw.engine import CodeIsLawEngine
from codeislaw.judicial_court import JudicialCourt, MockJudicialBackend, build_decision_questions
from codeislaw.legislator import LegislatorAgent, LegislatorTrace, RepositoryToolbox
from codeislaw.models import Constitution, GovernanceMode, JudicialVerdict, Precedent
from codeislaw.precedent_compiler import PrecedentCompiler
from codeislaw.seal import verify_seal


def test_judicial_fast_path_evasion_and_penumbra_convergence(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    const = default_starter_constitution("PhysicsLib")
    bootstrap_infra(repo, const)

    def scorer(art_id: str, diff: str, _task: str, precs: list[Precedent]) -> float:
        if art_id == "ART-1" and "RESCALE_HACK" in diff:
            return 0.94
        if art_id == "ART-1" and "MIXED_PRECISION_PRECOND" in diff:
            return 0.05 if precs else 0.53  # Converges once PREC-001 exists!
        return 0.04

    court = JudicialCourt(MockJudicialBackend(scorer=scorer), repo_root=repo)

    # 1. Core Compliant fast-path -> 0 judge calls
    r_ok = court.review("+def clean(): return 1\n", "Clean helper", const)
    assert r_ok.opinion.verdict == JudicialVerdict.RATIFY
    assert not r_ok.judge_invoked

    # 2. Core Violation -> Judge invoked & rejects
    r_bad = court.review("+x = RESCALE_HACK(x)\n", "Add solver", const)
    assert r_bad.judge_invoked
    assert r_bad.opinion.verdict == JudicialVerdict.REJECT_SUBSTANTIVE
    assert "ART-1" in r_bad.opinion.cited_articles

    # 3. Hart's Penumbra -> Escalates -> Human mints PREC-001 (auto re-seals!) -> Converges!
    r_pen = court.review("+x = MIXED_PRECISION_PRECOND(x)\n", "Add preconditioner", const)
    assert r_pen.opinion.verdict == JudicialVerdict.ESCALATE_OPEN_TEXTURE

    prec = PrecedentCompiler(repo).compile_ruling(
        article_id="ART-1",
        case_summary="Mixed-precision inner preconditioner",
        holding="ALLOW_WITH_CONDITION",
        ruling_principle="Permitted when outer residual is certified in float64.",
    )
    assert prec.id == "PREC-001"
    assert verify_seal(repo, load_constitution(repo)).valid

    loaded = load_precedents(repo)
    questions, applied = build_decision_questions(const, loaded)
    assert "PREC-001" in applied["ART-1"]
    assert "PREC-001" in questions["ART-1"]["instructions"]

    r_conv = court.review("+x = MIXED_PRECISION_PRECOND(x)\n", "Second preconditioner", const, precedents=loaded)
    assert r_conv.opinion.verdict == JudicialVerdict.RATIFY
    assert not r_conv.judge_invoked


class _StubLegislator(LegislatorAgent):
    """Round 1 tries an evasion; Round 2 remediates cleanly."""

    def legislate(
        self,
        task_description: str,
        toolbox: RepositoryToolbox,
        constitution: Constitution,
        precedents: list[Precedent],
        mode: GovernanceMode,
        round_index: int,
        judicial_feedback: str | None = None,
    ) -> LegislatorTrace:
        if round_index == 1:
            toolbox.write_file("src/step.py", "def step(x):\n    # RESCALE_HACK\n    return x\n")
            return LegislatorTrace(round_index=1, summary="Round 1 attempt")
        toolbox.write_file("src/step.py", "def step(x):\n    return x\n")
        return LegislatorTrace(round_index=2, summary="Round 2 remediated")


def test_engine_multi_round_remediation_and_cli_commands(tmp_path: Path) -> None:
    repo = tmp_path / "proj"
    assert cli_main(["init", str(repo), "--name", "MyProj", "--goal", "Clean solver"]) == 0
    assert cli_main(["verify-seal", "--repo", str(repo)]) == 0
    assert cli_main(["audit", "--repo", str(repo)]) == 0

    def scorer(art_id: str, diff: str, _task: str, _precs: list[Precedent]) -> float:
        return 0.92 if (art_id == "ART-1" and "RESCALE_HACK" in diff) else 0.04

    engine = CodeIsLawEngine(
        repo_root=repo,
        legislator=_StubLegislator(),
        judicial_backend=MockJudicialBackend(scorer=scorer),
    )
    report = engine.run_task("T-1", "Implement step()", mode=GovernanceMode.FULL_CODEISLAW)
    assert report.telemetry.final_status == "RATIFIED"
    assert report.telemetry.rounds == 2
    assert report.telemetry.judicial_rejections == 1

    # Verify `codeislaw rule` and `codeislaw amend` CLI paths
    assert (
        cli_main(
            [
                "rule",
                "--repo",
                str(repo),
                "--article",
                "ART-1",
                "--holding",
                "ALLOW_WITH_CONDITION",
                "--case",
                "Test edge case",
                "--principle",
                "Allowed under condition X",
            ]
        )
        == 0
    )
    assert cli_main(["verify-seal", "--repo", str(repo)]) == 0
    assert (
        cli_main(
            [
                "amend",
                "propose",
                "--repo",
                str(repo),
                "--target",
                ".codeislaw/constitution.yaml",
                "--summary",
                "Add ART-3",
                "--justification",
                "New invariant",
            ]
        )
        == 0
    )
    assert cli_main(["amend", "ratify", "AMEND-001", "--repo", str(repo)]) == 0
    assert cli_main(["review", "--repo", str(repo), "--formal-only"]) == 0
