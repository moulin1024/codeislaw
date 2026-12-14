"""Built-in Legal Drafting Style Packs (`en-us` & `zh-cn`).

Provides authentic, concise statutory & judicial linguistic discipline WITHOUT
theatrical courtroom cosplay (no mock docket numbers, no archaic legalese,
no boilerplate bench rhetoric):
  - `en-us`: English Statutory & Common-Law Holding Precision (`shall` / `shall not` / `must`)
  - `zh-cn`: 中文精炼立法与裁判体（`应当` / `不得` / `必须` / `但是……除外`）

Architecture note:
  Machine-readable enums (`RATIFY`, `REJECT_SUBSTANTIVE`, `ESCALATE_OPEN_TEXTURE`,
  `ALLOW`, `ALLOW_WITH_CONDITION`, `DENY`) and JSON schemas stay invariant across
  all jurisdictions; style packs govern natural-language drafting prompts and
  deterministic Markdown/CLI renderers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from codeislaw.models import (
    Constitution,
    FormalReviewResult,
    JudicialOpinion,
    Precedent,
)


DEFAULT_LEGAL_STYLE = "en-us"

STYLE_ALIASES: dict[str, str] = {
    "en": "en-us",
    "en-us": "en-us",
    "en_us": "en-us",
    "us": "en-us",
    "english": "en-us",
    "zh": "zh-cn",
    "zh-cn": "zh-cn",
    "zh_cn": "zh-cn",
    "cn": "zh-cn",
    "chinese": "zh-cn",
}


@dataclass(frozen=True)
class LegalStylePack:
    """Linguistic specification and deterministic formatting rules for one legal tradition."""

    code: str
    name: str
    native_name: str
    summary: str
    modal_rules: tuple[str, ...]
    anti_cosplay_rules: tuple[str, ...]
    constitution_drafting_guidance: str
    judicial_opinion_guidance: str
    precedent_guidance: str


EN_US_STYLE = LegalStylePack(
    code="en-us",
    name="English Statutory & Common-Law Holding",
    native_name="English (Statutory / Common-Law)",
    summary="Concise statutory imperatives (`shall` / `shall not` / `must`) and crisp Holding + Rule opinions with zero courtroom theatrics.",
    modal_rules=(
        "Mandatory duty: `shall` or `must` (never vague `should` or `try to`).",
        "Absolute prohibition: `shall not` or `must not`.",
        "Narrow exception: `except where ...` or `provided that ...`.",
        "Discretionary permission: `may`.",
    ),
    anti_cosplay_rules=(
        "No mock case/docket numbers or ceremonial headers.",
        "No archaic legalese (`whereas`, `heretofore`, `hereinafter`, `now therefore`).",
        "No theatrical bench phrasing; prioritize engineering precision and brevity.",
    ),
    constitution_drafting_guidance="""## Legal Drafting Style (`en-us` — Statutory & Common-Law Precision)
Apply these rules ONLY to formal legal artifacts (`draft_constitution` articles, criteria, and final ratified text); keep interactive conversation natural and concise.
1. **Modal discipline**: Use `shall` / `must` for mandatory duties, `shall not` / `must not` for prohibitions, `may` for permissions, and `provided that ...` / `except where ...` for narrow exceptions. Never write vague `should` or `try to` in Tier-0 articles.
2. **Clarity & economy**: One core invariant per article; short, declarative sentences with concrete technical subjects (files, types, invariants, tolerances).
3. **Zero cosplay**: Omit ceremonial preambles, archaic legalese (`whereas`, `heretofore`), and theatrical courtroom phrasing.""",
    judicial_opinion_guidance="""## Judicial Writing Style (`en-us` — Crisp Common-Law Opinion, Zero Cosplay)
Write all natural-language fields (`reasoning`, `required_remediation`, `human_ruling_question`) in concise, authoritative English legal-technical prose:
1. **Three-part compression**: State (a) the exact diff fact (file/line/mechanism), (b) the norm violated or left open (citing exact article/precedent IDs), and (c) the concrete disposition.
2. **Modal precision**: Use `shall` / `must` / `shall not` in remediation instructions.
3. **Open-texture questions**: One direct binary or conditional question ready for human adjudication (e.g., *"Under ART-2, is X permitted, and if so, subject to what bound?"*).
4. **Zero cosplay**: Do NOT fabricate case numbers, docket headers, or archaic legalese (`whereas`, `now therefore`, `this Court hereby orders`).""",
    precedent_guidance="""## Case Law Drafting (`en-us` — Holding + Rule)
Express `ruling_principle` as a single self-contained rule stating scope + condition (e.g., *"Under ART-2, Dedner GLM cleaning is permitted provided that max |div B| dx / |B| < 1e-3 and psi damping is retained."*).""",
)


ZH_CN_STYLE = LegalStylePack(
    code="zh-cn",
    name="Chinese Statutory & Judicial Precision",
    native_name="中文精炼立法与裁判体",
    summary="遵循现代中文立法情态词规范（应当 / 不得 / 必须 / 但是……除外）与事实-依据-结论三段式精炼裁决，去法庭扮演套话。",
    modal_rules=(
        "强制义务：使用「应当」（不用口语“应该”）。",
        "绝对禁止：使用「不得」或「禁止」（不用“不能 / 不准”）。",
        "必要条件：使用「必须」。",
        "授权裁量：使用「可以」。",
        "例外限定：使用「但是……除外」或「但必须满足……」。",
    ),
    anti_cosplay_rules=(
        "严禁虚构案号（如“（2026）码审字第X号”）、官僚文头或落款盖章式扮演。",
        "严禁堆砌“经审理查明 / 本院认为 / 裁定如下”等冗长法庭套话或文言文 cosplay。",
        "直接陈述代码事实、抵触条文与可执行结论，保持高信息密度。",
    ),
    constitution_drafting_guidance="""## 法律文书风格（`zh-cn` · 中文精炼立法体，去扮演）
以下规范仅用于正式法律产物（`draft_constitution` 的条文、判定标准与最终文本）；日常立宪讨论请保持自然简短。
1. **精确情态词**：强制义务一律用「应当」（不用“应该”）；绝对禁止用「不得」「禁止」（不用“不能/不准”）；必要前提用「必须」；裁量许可用「可以」；例外用「但是……除外」。
2. **短句直陈**：一条一核心不变量，主语明确（精确到模块、精度、误差上界、接口或约束），避免排比修辞与学术术语堆砌。
3. **零法庭扮演**：不写官样序言、不编造案号、不模仿公文套话。""",
    judicial_opinion_guidance="""## 审查意见文风（`zh-cn` · 中文精炼裁判体，去扮演）
所有自然语言字段（`reasoning`、`required_remediation`、`human_ruling_question`）一律使用精炼中文，遵循以下规则：
1. **三段式高密度结构**：（一）精确代码事实（文件路径、行号或具体逻辑动作）；（二）法律依据（明确指出抵触哪一条宪法/判例，或说明为何落入敞开边界）；（三）明确结论或可执行整改要求。
2. **情态词严谨**：整改要求与规则表述严格使用「应当 / 不得 / 必须 / 可以」。
3. **待决问题精炼**：触发 `ESCALATE_OPEN_TEXTURE` 时，`human_ruling_question` 须压缩为一句话的是非或附条件裁决问题。
4. **严禁法庭扮演**：不得出现虚构案号、“经审理查明”“本院认为”“特此裁定如下”等戏剧化套话。""",
    precedent_guidance="""## 判例规则编写（`zh-cn` · 一句话裁判要点）
`ruling_principle` 须压缩为一句可直接援引的规则，写明适用前提与准许/禁止条件（例：「二维算例中可以采用 Dedner GLM 散度清理，但必须满足 max |div B| dx / |B| < 1e-3 且不得省略 psi 场阻尼项。」）。""",
)


STYLE_PACKS: dict[str, LegalStylePack] = {
    "en-us": EN_US_STYLE,
    "zh-cn": ZH_CN_STYLE,
}


def normalize_style_code(style: str | None) -> str:
    """Normalize a style code or alias (`en`, `zh`, `cn`, etc.) to a canonical pack key."""
    if not style or not style.strip():
        return DEFAULT_LEGAL_STYLE
    key = style.strip().lower().replace("_", "-")
    if key in STYLE_ALIASES:
        return STYLE_ALIASES[key]
    supported = ", ".join(sorted(STYLE_PACKS))
    raise ValueError(f"Unsupported legal_style '{style}'. Supported styles: {supported}")


def get_style_pack(style: str | None = None) -> LegalStylePack:
    """Return the `LegalStylePack` for `style` (defaults to `en-us`)."""
    return STYLE_PACKS[normalize_style_code(style)]


def list_style_packs() -> list[LegalStylePack]:
    """Return all built-in legal drafting style packs sorted by code."""
    return [STYLE_PACKS[k] for k in sorted(STYLE_PACKS)]


def render_constitution_markdown(
    constitution: Constitution,
    precedents: Iterable[Precedent] = (),
) -> str:
    """Render Tier-0 Constitution & Case Law in the repository's configured legal style."""
    style = normalize_style_code(constitution.legal_style)
    prec_list = list(precedents)

    if style == "zh-cn":
        lines = [
            f"# 仓库宪法：{constitution.name}（v{constitution.version}）",
            "",
        ]
        if constitution.preamble:
            lines.extend([constitution.preamble.strip(), ""])
        lines.append("## 宪法条文（Tier 0 · 根本法）")
        for art in constitution.articles:
            lines.append(f"- **{art.id} · {art.title}**：{art.statement}")
            if art.rationale:
                lines.append(f"  - *立法意图*：{art.rationale}")
        if prec_list:
            lines.extend(["", "## 有效判例（Case Law）"])
            holding_zh = {
                "ALLOW": "准许",
                "ALLOW_WITH_CONDITION": "附条件准许",
                "DENY": "禁止",
            }
            for prec in prec_list:
                h_label = holding_zh.get(prec.holding, prec.holding)
                lines.append(
                    f"- **{prec.id} · {prec.article_id} · {h_label}**：{prec.ruling_principle}"
                )
        lines.extend(
            [
                "",
                "## 变更规则（受保护 Tier-0 路径）",
                "不得直接修改下列受保护路径："
                + "、".join(constitution.secondary_rules.protected_paths)
                + "。",
                "如确需修订宪法条文或锁定契约测试，应当调用 `codeislaw amend propose` 提请人类主权者批准。",
            ]
        )
        return "\n".join(lines)

    # Default: `en-us`
    lines = [
        f"# REPOSITORY CONSTITUTION: {constitution.name} (v{constitution.version})",
        "",
    ]
    if constitution.preamble:
        lines.extend([constitution.preamble.strip(), ""])

    lines.append("## Constitutional Articles (Tier 0 — Supreme Law)")
    for art in constitution.articles:
        lines.append(f"- **{art.id} ({art.title})**: {art.statement}")
        if art.rationale:
            lines.append(f"  - *Intent*: {art.rationale}")

    if prec_list:
        lines.extend(["", "## Binding Case Law (Precedents)"])
        for prec in prec_list:
            lines.append(
                f"- **{prec.id} [interprets {prec.article_id} | {prec.holding}]**: "
                f"{prec.ruling_principle}"
            )

    lines.extend(
        [
            "",
            "## Secondary Rule of Change (Protected Paths)",
            "Subordinate agents shall not modify the following protected Tier-0 paths directly: "
            + ", ".join(constitution.secondary_rules.protected_paths),
            "Where a Tier-0 article or locked contract test must change, agents shall file "
            "an amendment via `propose_amendment` (`codeislaw amend propose`) for human ratification.",
        ]
    )
    return "\n".join(lines)


def render_formal_summary(formal_res: FormalReviewResult, legal_style: str | None = None) -> str:
    """Format a concise, style-consistent Formal Court summary line."""
    style = normalize_style_code(legal_style)
    if style == "zh-cn":
        status = "通过" if formal_res.passed else "不通过"
        return (
            f"形式审查：{status}（{formal_res.duration_ms:.1f} ms，"
            f"{len(formal_res.findings)} 项抵触）"
        )
    status = "PASS" if formal_res.passed else "FAIL"
    return (
        f"Formal Review: {status} ({formal_res.duration_ms:.1f} ms, "
        f"{len(formal_res.findings)} finding(s))"
    )


def render_opinion_summary(
    opinion: JudicialOpinion,
    judge_label: str,
    legal_style: str | None = None,
) -> str:
    """Format a crisp, zero-cosplay Judicial Opinion summary block."""
    style = normalize_style_code(legal_style)
    cited = ", ".join(opinion.cited_articles) if opinion.cited_articles else "-"
    if style == "zh-cn":
        verdict_zh = {
            "RATIFY": "核准通过",
            "REJECT_SUBSTANTIVE": "驳回",
            "ESCALATE_OPEN_TEXTURE": "待裁决（边界未明）",
        }.get(opinion.verdict.value, opinion.verdict.value)
        lines = [
            f"实质审查：{verdict_zh}（{opinion.verdict.value} · 依据：{cited} · 审查者：{judge_label}）",
            opinion.reasoning,
        ]
        if opinion.required_remediation:
            lines.append(f"整改要求：{opinion.required_remediation}")
        if opinion.human_ruling_question:
            lines.append(f"待决问题：{opinion.human_ruling_question}")
        return "\n".join(lines)

    lines = [
        f"Substantive Review: {opinion.verdict.value} (Cited: {cited} · Reviewer: {judge_label})",
        opinion.reasoning,
    ]
    if opinion.required_remediation:
        lines.append(f"Required Remediation: {opinion.required_remediation}")
    if opinion.human_ruling_question:
        lines.append(f"Question for Human Sovereign: {opinion.human_ruling_question}")
    return "\n".join(lines)
