"""Tests for Unified US Jurisprudential Structure + Any-Language Localization + concise/opinion Dual Mode."""

from __future__ import annotations

from pathlib import Path

import pytest

from codeislaw.bootstrap import render_agents_md
from codeislaw.cli import main as cli_main
from codeislaw.constitution import load_constitution, render_constitution_for_prompt
from codeislaw.convene import build_framer_system_instruction, default_starter_constitution
from codeislaw.formal_court import FormalCourt
from codeislaw.judicial_court import (
    JudicialCourt,
    MockJudicialBackend,
    build_judge_system_instruction,
)
from codeislaw.legal_style import (
    build_constitution_drafting_guidance,
    build_judicial_opinion_guidance,
    format_style_badge,
    get_language_profile,
    list_language_profiles,
    normalize_language,
    normalize_opinion_mode,
    render_formal_summary,
    render_opinion_summary,
)
from codeislaw.mcp_server import build_repo_landscape
from codeislaw.models import Constitution, JudicialVerdict, Precedent


def test_language_and_opinion_mode_normalization() -> None:
    assert normalize_language(None) == "en"
    assert normalize_language("en-us") == "en"
    assert normalize_language("zh-CN") == "zh"
    assert normalize_language("cn") == "zh"
    assert normalize_language("ja-JP") == "ja"
    assert normalize_language("de") == "de"
    assert normalize_language("fr") == "fr"
    # Arbitrary BCP-47 target language supported dynamically!
    assert normalize_language("es") == "es"
    assert normalize_language("ko-KR") == "ko-kr"

    es_prof = get_language_profile("es")
    assert es_prof.code == "es"
    assert "shall" in es_prof.duty

    assert normalize_opinion_mode(None) == "concise"
    assert normalize_opinion_mode("irac") == "concise"
    assert normalize_opinion_mode("opinion") == "opinion"
    assert normalize_opinion_mode("scotus") == "opinion"

    with pytest.raises(ValueError, match="Unsupported opinion_mode"):
        normalize_opinion_mode("opera")

    built_in_codes = [p.code for p in list_language_profiles()]
    assert {"en", "zh", "ja", "de", "fr"}.issubset(set(built_in_codes))
    assert format_style_badge("zh", "opinion") == "US · zh · opinion"


def test_unified_us_structure_and_dual_mode_prompts() -> None:
    zh_const = default_starter_constitution("PlasmaSim", goal="守恒磁流体求解器", language="zh")
    assert zh_const.language == "zh"
    assert zh_const.opinion_mode == "concise"
    assert "（a）规则" in zh_const.articles[0].statement
    assert "应当" in zh_const.articles[0].statement
    assert "不得" in zh_const.articles[0].statement
    assert "但书" in zh_const.articles[1].statement

    prec = Precedent(
        id="PREC-001",
        article_id="ART-1",
        case_summary="二维散度清理",
        holding="ALLOW_WITH_CONDITION",
        ruling_principle="可以采用 Dedner GLM，但必须满足 max |div B| dx / |B| < 1e-3。",
        violation_criteria="省略 psi 阻尼项。",
        compliance_criteria="满足散度上界。",
    )
    rendered = render_constitution_for_prompt(zh_const, [prec])
    assert "§ 1.1 ART-1" in rendered
    assert "有效判例（Case Law · Restatement）" in rendered
    assert "但书" in rendered

    agents_md = render_agents_md(zh_const, [prec])
    assert "US · zh · concise" in agents_md
    assert "不得直接修改受保护的 Tier-0 文件" in agents_md

    # Drafting prompt uses unified US Black-Letter structure localized to any target language
    assert "US Statutory / Restatement Structure" in build_constitution_drafting_guidance("ja")
    assert "～しなければならない" in build_constitution_drafting_guidance("ja")
    assert "draft_constitution.opinion_mode" in build_framer_system_instruction("zh", "opinion")

    # Concise vs Opinion Judge instructions
    concise_prompt = build_judge_system_instruction(zh_const, opinion_mode="concise")
    assert "Holding-First + IRAC" in concise_prompt
    assert "Zero Cosplay" in concise_prompt

    opinion_prompt = build_judge_system_instruction(zh_const, opinion_mode="opinion")
    assert "Opinion of the Court" in opinion_prompt
    assert "Limiting Principle" in opinion_prompt
    assert "Text & Original Intent" in opinion_prompt


def test_dual_mode_judicial_opinions_and_override() -> None:
    zh_const = default_starter_constitution("Sim", language="zh", opinion_mode="concise")
    rej_backend = MockJudicialBackend(scorer=lambda art_id, *_: 0.92 if art_id == "ART-1" else 0.03)
    pen_backend = MockJudicialBackend(scorer=lambda art_id, *_: 0.52 if art_id == "ART-1" else 0.03)

    # Default concise mode (Holding-First IRAC)
    rej_short = JudicialCourt(rej_backend).review("+ rho *= 1.0", "Update rho", zh_const)
    assert rej_short.opinion.verdict == JudicialVerdict.REJECT_SUBSTANTIVE
    assert "一、案情与程序背景" not in rej_short.opinion.reasoning
    assert "裁决结论（Disposition）" in render_opinion_summary(
        rej_short.opinion, "gemini-4-carbon", language="zh", opinion_mode="concise"
    )

    # On-demand per-review override -> full 5-part SCOTUS Opinion of the Court!
    rej_full = JudicialCourt(rej_backend).review(
        "+ rho *= 1.0", "Update rho", zh_const, opinion_mode="opinion"
    )
    assert "一、案情与程序背景" in rej_full.opinion.reasoning
    assert "四、裁决边界与限制原则" in rej_full.opinion.reasoning
    full_rendered = render_opinion_summary(
        rej_full.opinion, "gemini-4-carbon", language="zh", opinion_mode="opinion"
    )
    assert "大法官判词（Opinion of the Court" in full_rendered
    assert "It is so ordered." in full_rendered

    # English full opinion check + open-texture `Whether ...` issue
    en_const = default_starter_constitution("Sim", language="en", opinion_mode="opinion")
    pen_en = JudicialCourt(pen_backend).review("+ glm()", "GLM cleaning", en_const)
    assert pen_en.opinion.verdict == JudicialVerdict.ESCALATE_OPEN_TEXTURE
    assert "IV. Limiting Principle" in pen_en.opinion.reasoning
    assert pen_en.opinion.human_ruling_question.startswith("Whether, under ART-1")


def test_cli_init_style_review_mcp_and_legacy_migration(tmp_path: Path) -> None:
    assert cli_main(["style", "list"]) == 0
    assert cli_main(["style", "show", "--lang", "zh", "--opinion-mode", "concise"]) == 0
    assert cli_main(["style", "show", "--lang", "zh", "--opinion-mode", "opinion"]) == 0
    assert cli_main(["style", "show", "--lang", "ja"]) == 0

    repo = tmp_path / "zh_opinion_repo"
    assert (
        cli_main(
            ["init", str(repo), "--lang", "zh", "--opinion-mode", "opinion", "--name", "核聚变仿真"]
        )
        == 0
    )

    loaded = load_constitution(repo)
    assert loaded.language == "zh"
    assert loaded.opinion_mode == "opinion"

    formal_res = FormalCourt(repo, loaded).review(run_tests=False)
    assert "形式审查结论" in render_formal_summary(formal_res, loaded.language)

    landscape = build_repo_landscape(repo, run_tests=False)
    assert landscape["constitution"]["language"] == "zh"
    assert landscape["constitution"]["opinion_mode"] == "opinion"
    assert landscape["constitution"]["legal_style_label"] == "US · zh · opinion"

    # Legacy YAML using old `legal_style: zh-cn` migrates seamlessly to `language="zh"`
    migrated = Constitution.model_validate({"name": "Legacy", "legal_style": "zh-cn", "articles": []})
    assert migrated.language == "zh"
    assert migrated.opinion_mode == "concise"
