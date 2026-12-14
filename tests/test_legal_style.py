"""Tests for built-in zero-cosplay Legal Drafting Style Packs (`zh-cn` & `en-us`)."""

from __future__ import annotations

from pathlib import Path

import pytest

from codeislaw.bootstrap import bootstrap_infra, render_agents_md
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
    get_style_pack,
    list_style_packs,
    normalize_style_code,
    render_formal_summary,
    render_opinion_summary,
)
from codeislaw.mcp_server import build_repo_landscape
from codeislaw.models import Constitution, JudicialVerdict, Precedent


def test_style_pack_normalization_and_registry() -> None:
    assert normalize_style_code(None) == "en-us"
    assert normalize_style_code("en") == "en-us"
    assert normalize_style_code("EN_US") == "en-us"
    assert normalize_style_code("zh") == "zh-cn"
    assert normalize_style_code("cn") == "zh-cn"
    assert normalize_style_code("zh-CN") == "zh-cn"

    with pytest.raises(ValueError, match="Unsupported legal_style"):
        normalize_style_code("mars-lex")

    codes = [p.code for p in list_style_packs()]
    assert codes == ["en-us", "zh-cn"]

    zh = get_style_pack("zh-cn")
    assert "应当" in zh.constitution_drafting_guidance
    assert "不得" in zh.constitution_drafting_guidance
    assert "本院认为" in zh.judicial_opinion_guidance  # explicitly forbidden in anti-cosplay rules

    en = get_style_pack("en-us")
    assert "shall" in en.constitution_drafting_guidance
    assert "shall not" in en.constitution_drafting_guidance
    assert "whereas" in en.judicial_opinion_guidance  # explicitly forbidden


def test_zh_cn_constitution_agents_md_and_prompts(tmp_path: Path) -> None:
    const = default_starter_constitution("PlasmaSim", goal="守恒磁流体求解器", legal_style="zh")
    assert const.legal_style == "zh-cn"
    assert "应当" in const.articles[0].statement
    assert "不得" in const.articles[0].statement

    prec = Precedent(
        id="PREC-001",
        article_id="ART-1",
        case_summary="二维散度清理",
        holding="ALLOW_WITH_CONDITION",
        ruling_principle="可以采用 Dedner GLM，但必须满足 max |div B| dx / |B| < 1e-3。",
        violation_criteria="省略 psi 阻尼项。",
        compliance_criteria="满足散度上界。",
    )
    rendered = render_constitution_for_prompt(const, [prec])
    assert "## 宪法条文（Tier 0 · 根本法）" in rendered
    assert "## 有效判例（Case Law）" in rendered
    assert "附条件准许" in rendered

    agents_md = render_agents_md(const, [prec])
    assert "## 合宪性审查流程" in agents_md
    assert "不得直接修改受保护的 Tier-0 文件" in agents_md

    framer_prompt = build_framer_system_instruction("zh-cn")
    assert "zh-cn" in framer_prompt
    assert "零法庭扮演" in framer_prompt

    judge_prompt = build_judge_system_instruction(const)
    assert "严禁法庭扮演" in judge_prompt

    # Verify en-us prompts inject statutory/common-law rules
    en_const = default_starter_constitution("PlasmaSim", legal_style="en-us")
    assert "shall" in en_const.articles[0].statement
    assert "Zero cosplay" in build_judge_system_instruction(en_const)


def test_judicial_court_respects_zh_cn_and_en_us_styles() -> None:
    zh_const = default_starter_constitution("Sim", legal_style="zh-cn")

    # Violation case -> Chinese reasoning & remediation
    rej_backend = MockJudicialBackend(scorer=lambda art_id, *_: 0.92 if art_id == "ART-1" else 0.03)
    rej = JudicialCourt(rej_backend).review("+ rho *= 1.0", "Update rho", zh_const)
    assert rej.opinion.verdict == JudicialVerdict.REJECT_SUBSTANTIVE
    assert "抵触" in rej.opinion.reasoning
    assert "应当" in rej.opinion.required_remediation
    summary_zh = render_opinion_summary(rej.opinion, "gemini-4-carbon", "zh-cn")
    assert "实质审查：驳回" in summary_zh

    # Open texture case -> Chinese ruling question
    pen_backend = MockJudicialBackend(scorer=lambda art_id, *_: 0.52 if art_id == "ART-1" else 0.03)
    pen = JudicialCourt(pen_backend).review("+ glm()", "GLM cleaning", zh_const)
    assert pen.opinion.verdict == JudicialVerdict.ESCALATE_OPEN_TEXTURE
    assert "是否准许" in pen.opinion.human_ruling_question

    # English style check
    en_const = default_starter_constitution("Sim", legal_style="en-us")
    en_rej = JudicialCourt(rej_backend).review("+ rho *= 1.0", "Update rho", en_const)
    assert "Shall remediate" in en_rej.opinion.required_remediation
    summary_en = render_opinion_summary(en_rej.opinion, "gemini-4-carbon", "en-us")
    assert "Substantive Review: REJECT_SUBSTANTIVE" in summary_en


def test_cli_style_commands_and_init_zh_cn_end_to_end(tmp_path: Path) -> None:
    assert cli_main(["style", "list"]) == 0
    assert cli_main(["style", "show", "zh-cn"]) == 0
    assert cli_main(["style", "show", "en-us"]) == 0

    repo = tmp_path / "zh_repo"
    assert cli_main(["init", str(repo), "--style", "zh", "--name", "核聚变仿真"]) == 0

    loaded = load_constitution(repo)
    assert loaded.legal_style == "zh-cn"
    assert "应当" in loaded.articles[0].statement

    formal_res = FormalCourt(repo, loaded).review(run_tests=False)
    assert "形式审查：通过" in render_formal_summary(formal_res, loaded.legal_style)

    landscape = build_repo_landscape(repo, run_tests=False)
    assert landscape["constitution"]["legal_style"] == "zh-cn"
    assert "中文" in landscape["constitution"]["legal_style_label"]

    # Also verify existing YAML without explicit legal_style defaults to en-us cleanly
    minimal = Constitution.model_validate({"name": "Legacy", "articles": []})
    assert minimal.legal_style == "en-us"
