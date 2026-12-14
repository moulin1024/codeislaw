"""Tests for bundled public-domain 1918 *The Elements of Style* text & 6-act replayable scenario."""

from __future__ import annotations

from pathlib import Path

from codeislaw.cli import main as cli_main
from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.git_ledger import latest_constitution_tag, read_judicial_note
from codeislaw.mcp_server import build_repo_landscape
from codeislaw.replays import (
    extract_strunk_1918_excerpt,
    get_replay_scenario,
    list_replay_scenarios,
    load_strunk_1918_text,
)
from codeislaw.seal import verify_seal


def test_bundled_public_domain_strunk_1918_text() -> None:
    text = load_strunk_1918_text()
    assert len(text.encode("utf-8")) > 80_000
    assert "WILLIAM STRUNK, Jr." in text
    assert "START OF THE PROJECT GUTENBERG" not in text  # trademark boilerplate cleanly stripped

    possess = extract_strunk_1918_excerpt("=Possess.=")
    assert "Not to be used as a mere substitute for _have_ or _own_" in possess

    rule13 = extract_strunk_1918_excerpt("13. Omit needless words.")
    assert "Vigorous writing is concise." in rule13

    rule10 = extract_strunk_1918_excerpt("10. Use the active voice.")
    assert "usually more direct and vigorous" in rule10


def test_elements_of_style_six_act_replay_end_to_end(tmp_path: Path) -> None:
    scenarios = list_replay_scenarios()
    assert any(s.name == "elements-of-style" for s in scenarios)
    sc = get_replay_scenario("eos")
    assert sc.name == "elements-of-style"

    out_repo = tmp_path / "eos_replay"
    res = sc.run(output_dir=out_repo, opinion_mode="concise", language="en")

    assert len(res.acts) == 6
    assert all(act.passed_expectation for act in res.acts), [
        (a.act_number, a.verdict, a.passed_expectation) for a in res.acts
    ]
    assert res.final_const_tag == "codeislaw/const/v1.0.0-r1"
    assert res.precedents_compiled == ["PREC-001"]
    assert (out_repo / "sources" / "strunk_1918_elements_of_style.txt").exists()
    assert (out_repo / "essays" / "linear_algebra_is_all_you_need.md").exists()

    # Verify cryptographic seal + immutable Git tag anchor on final replayed repo
    const = load_constitution(out_repo)
    assert len(const.articles) == 8
    seal_res = verify_seal(out_repo, const, check_git_anchor=True)
    assert seal_res.valid is True
    assert latest_constitution_tag(out_repo) == "codeislaw/const/v1.0.0-r1"

    # Verify binding precedent & refs/notes/codeislaw judicial docket
    precs = load_precedents(out_repo)
    assert len(precs) == 1 and precs[0].id == "PREC-001"
    note = read_judicial_note(out_repo, "HEAD")
    assert note is not None
    assert note.verdict == "RATIFIED"
    assert note.court_tier == "l1_magistrate"
    assert "PREC-001" in note.precedents_applied

    # Verify Courtroom Dashboard can inspect the replayed repo cleanly
    landscape = build_repo_landscape(out_repo, run_tests=False)
    assert landscape["has_constitution"] is True
    assert landscape["seal"]["valid"] is True
    assert landscape["git_ledger"]["latest_const_tag"] == "codeislaw/const/v1.0.0-r1"
    assert landscape["git_ledger"]["docket"][0]["docket"]["verdict"] == "RATIFIED"


def test_replay_interactive_deny_branch_and_cli_commands(tmp_path: Path) -> None:
    sc = get_replay_scenario("elements-of-style")
    deny_repo = tmp_path / "eos_deny"
    res = sc.run(
        output_dir=deny_repo,
        opinion_mode="opinion",
        language="zh",
        supreme_ruling_cb=lambda art, q, default: ("DENY", "所有历史评述均须使用主动语态。"),
    )
    assert all(a.passed_expectation for a in res.acts)
    essay_text = (deny_repo / "essays" / "linear_algebra_is_all_you_need.md").read_text(encoding="utf-8")
    assert "Contemporaries ignored Grassmann's 1844 *Ausdehnungslehre*" in essay_text
    assert "一、案情与程序背景" in res.acts[3].details

    # CLI subcommands
    assert cli_main(["replay", "list"]) == 0
    assert cli_main(["replay", "source", "--search", "=Possess.="]) == 0
    cli_repo = tmp_path / "eos_cli"
    assert cli_main(["replay", "elements-of-style", "--out", str(cli_repo)]) == 0
    assert (cli_repo / ".codeislaw" / "precedents" / "PREC-001.yaml").exists()
