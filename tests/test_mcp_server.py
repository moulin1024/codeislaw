"""Tests for the Code is Law Courtroom MCP App server."""

from pathlib import Path

from codeislaw.amendments import file_amendment
from codeislaw.bootstrap import bootstrap_infra
from codeislaw.constitution import load_constitution
from codeislaw.convene import default_starter_constitution
from codeislaw.mcp_server import (
    APP_URI,
    app_compile_precedent,
    app_decide_amendment,
    app_get_landscape,
    app_run_formal_court,
    courtroom_html,
    open_courtroom,
)
from codeislaw.seal import verify_seal


def test_courtroom_html_resource_built_and_valid() -> None:
    html = courtroom_html()
    assert html.startswith("<!DOCTYPE html>")
    assert "Code is Law" in html
    assert len(html) < 10 * 1024 * 1024
    assert APP_URI.startswith("ui://")


def test_empty_unconstituted_repo_marked_empty(tmp_path: Path) -> None:
    empty_dir = tmp_path / "ungoverned_repo"
    empty_dir.mkdir()
    (empty_dir / "solver.py").write_text("x = 1\n", encoding="utf-8")

    res = open_courtroom(str(empty_dir))
    sc = res.structured_content
    assert sc is not None
    assert sc["has_constitution"] is False
    assert sc["articles"] == []
    assert sc["constitution_file_path"].endswith(".codeislaw/constitution.yaml")
    assert sc["seal"]["seal_present"] is False
    assert any(m["path"] == "solver.py" for m in sc["modules"])


def test_showcase_preview_and_live_ruling_convergence() -> None:
    res = open_courtroom("__preview__")
    sc = res.structured_content
    assert sc is not None
    assert sc["is_preview"] is True
    assert len(sc["articles"]) == 5

    # ART-3 starts in Hart's Penumbra (Strunk Rule 10 active vs deliberate passive proviso)
    art3_before = next(a for a in sc["articles"] if a["id"] == "ART-3")
    assert art3_before["zone"] == "PENUMBRA_UNCERTAIN"

    # Mint a live ruling in Showcase mode -> snaps ART-3 to CORE_COMPLIANT!
    ruled = app_compile_precedent(
        repo_path="__preview__",
        article_id="ART-3",
        holding="ALLOW_WITH_CONDITION",
        case_summary="Deliberate Rule 10 passive voice foregrounding Grassmann's treatise",
        ruling_principle="Permitted when the grammatical patient must remain the thematic subject.",
    ).structured_content
    assert ruled is not None
    art3_after = next(a for a in ruled["articles"] if a["id"] == "ART-3")
    assert art3_after["zone"] == "CORE_COMPLIANT"
    assert len(ruled["precedents"]) >= 1


def test_live_governed_repo_landscape_precedent_and_amendment(tmp_path: Path) -> None:
    repo = tmp_path / "sci_repo"
    bootstrap_infra(repo, default_starter_constitution("SciSolver", goal="JAX solver"))
    (repo / "src").mkdir()
    (repo / "src/solver.py").write_text("def advance(u):\n    return u\n", encoding="utf-8")

    res = app_get_landscape(str(repo)).structured_content
    assert res is not None
    assert res["is_preview"] is False
    assert res["seal"]["valid"] is True
    assert res["formal"]["passed"] is True

    # Run Formal Court + pytest contracts via app tool
    fc = app_run_formal_court(str(repo), run_tests=True).structured_content
    assert fc is not None
    assert fc["formal"]["tests_executed"] is True
    assert fc["formal"]["contract_tests_passed"] is True

    # Compile real precedent on disk & verify SHA-256 seal stays valid!
    pc = app_compile_precedent(
        repo_path=str(repo),
        article_id="ART-1",
        holding="ALLOW_WITH_CONDITION",
        case_summary="Mixed precision preconditioner",
        ruling_principle="Permitted with float64 outer residual certification.",
    ).structured_content
    assert pc is not None
    assert len(pc["precedents"]) == 1
    assert pc["precedents"][0]["id"] == "PREC-001"
    assert verify_seal(repo, load_constitution(repo)).valid

    # File and ratify amendment through MCP App tool
    prop = file_amendment(repo, "tests/contract/test_constitutional_contracts.py", "Add check", "Needed")
    am = app_decide_amendment(str(repo), prop.id, "APPROVED", sovereign="lead").structured_content
    assert am is not None
    assert am["amendments"][0]["status"] == "APPROVED"
    assert verify_seal(repo, load_constitution(repo)).valid
