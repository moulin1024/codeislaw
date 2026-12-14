"""Tests for 4-Tier Judicial Hierarchy triage, prepare-judge packets, and atomic init --transcript."""

from __future__ import annotations

import json
from pathlib import Path

from codeislaw.cli import main as cli_main
from codeislaw.convene import default_starter_constitution
from codeislaw.judicial_court import (
    JudicialCourt,
    MockJudicialBackend,
    build_prepacked_judge_prompt,
)
from codeislaw.models import CourtTier, JudicialVerdict


def test_four_tier_judicial_triage() -> None:
    const = default_starter_constitution("TriageDemo", language="en", opinion_mode="concise")

    # 1. Clean diff -> L1 Magistrate fast-path summary ratification (0 LLM judge tokens)
    clean_res = JudicialCourt(MockJudicialBackend()).review("+ x = 1", "Clean change", const)
    assert clean_res.opinion.verdict == JudicialVerdict.RATIFY
    assert clean_res.judge_invoked is False
    assert clean_res.court_tier == CourtTier.L1_MAGISTRATE
    assert clean_res.appealed_to_appellate is False

    # 2. Routine single-article violation -> stays in L1 Magistrate (fast hydrogen model)
    single_viol = MockJudicialBackend(scorer=lambda art_id, *_: 0.92 if art_id == "ART-1" else 0.04)
    l1_res = JudicialCourt(single_viol).review("+ rho *= 1.0", "Fix mass", const, court_tier="auto")
    assert l1_res.opinion.verdict == JudicialVerdict.REJECT_SUBSTANTIVE
    assert l1_res.judge_invoked is True
    assert l1_res.court_tier == CourtTier.L1_MAGISTRATE
    assert l1_res.appealed_to_appellate is False
    assert "hydrogen" in l1_res.judge_model

    # 3. Explicit appeal (`court_tier="appellate"`) -> escalates to L2 Appellate (heavy carbon model)
    l2_appeal = JudicialCourt(single_viol).review("+ rho *= 1.0", "Fix mass", const, court_tier="appellate")
    assert l2_appeal.court_tier == CourtTier.L2_APPELLATE
    assert l2_appeal.appealed_to_appellate is True
    assert "carbon" in l2_appeal.judge_model

    # 4. Full SCOTUS `opinion` mode -> routes to L2 Appellate even on clean diff
    l2_opinion = JudicialCourt(MockJudicialBackend()).review(
        "+ x = 1", "Landmark change", const, opinion_mode="opinion"
    )
    assert l2_opinion.court_tier == CourtTier.L2_APPELLATE
    assert l2_opinion.appealed_to_appellate is True

    # 5. Penumbra uncertainty -> L2 Appellate double-checks -> confirms L3 Supreme Court certiorari
    penumbra_backend = MockJudicialBackend(scorer=lambda art_id, *_: 0.52 if art_id == "ART-1" else 0.04)
    l3_res = JudicialCourt(penumbra_backend).review("+ damped_step()", "Edge-case update", const, court_tier="auto")
    assert l3_res.opinion.verdict == JudicialVerdict.ESCALATE_OPEN_TEXTURE
    assert l3_res.appealed_to_appellate is True
    assert l3_res.court_tier == CourtTier.L3_SUPREME


def test_init_with_atomic_transcript_and_prepare_judge_packet(tmp_path: Path, capsys) -> None:
    transcript_file = tmp_path / "conv_transcript.json"
    transcript_file.write_text(
        json.dumps(
            [
                {"stage": "CONVENTION", "speaker": "human_sovereign", "content": "Keep prose concise."},
                {"stage": "RATIFICATION", "speaker": "human_sovereign", "content": "RATIFY"},
            ]
        ),
        encoding="utf-8",
    )
    repo = tmp_path / "atomic_repo"
    assert (
        cli_main(
            [
                "init",
                str(repo),
                "--name",
                "AtomicProj",
                "--lang",
                "en",
                "--transcript",
                str(transcript_file),
            ]
        )
        == 0
    )

    archived = repo / ".codeislaw" / "convention_transcript.json"
    assert archived.exists()
    assert len(json.loads(archived.read_text(encoding="utf-8"))) == 2

    # Build a single-turn pre-packed prompt packet via helper & CLI
    diff_file = tmp_path / "sample.diff"
    diff_file.write_text("+ def clean() -> int:\n+     return 1\n", encoding="utf-8")

    capsys.readouterr()
    assert (
        cli_main(
            [
                "prepare-judge",
                "--repo",
                str(repo),
                "--diff-file",
                str(diff_file),
                "--tier",
                "magistrate",
                "--task",
                "Add clean helper",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "L1 Magistrate Court" in out
    assert "ART-1" in out
    assert "+ def clean() -> int:" in out

    # Appellate tier includes legislative history from archived transcript!
    appellate_pkt = build_prepacked_judge_prompt(
        constitution=default_starter_constitution("AtomicProj"),
        precedents=[],
        diff_text="+ x = 1",
        task_description="Audit",
        court_tier="appellate",
        legislative_history="[CONVENTION | human_sovereign]: Keep prose concise.",
    )
    assert "L2 Appellate Court" in appellate_pkt
    assert "Keep prose concise." in appellate_pkt
