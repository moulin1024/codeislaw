"""Unified US Jurisprudential Drafting Architecture + Any-Language Localization + Dual Verbosity.

Single Canonical Grammar across ALL languages:
  - **Tier-0 Constitution**: US Black-Letter Statutory / Restatement Structure
    (`§` sectioning: Rule, Prohibition, Exception/Proviso) with strict modal verbs.
  - **Judicial Opinions — Dual Verbosity Tiers (`opinion_mode`)**:
      1. `concise` (default): Holding-First + IRAC (`Disposition` -> `Holding`/`Issue` ->
         `Application` -> `Remedy`/`Gap`). 4-6 high-density lines, zero courtroom cosplay.
      2. `opinion`: Full SCOTUS-style *Opinion of the Court* (5 parts: Background ->
         Text & Original Intent citing Legislative History -> Application ->
         Limiting Principle -> Mandate). Ideal for landmark disputes, precedents & demos.
  - **Case Law Precedents**: Restatement / Syllabus form (`Issue` + `Holding` + `Rule`).

Localization (`language`):
  Supports ANY BCP-47 language code (`en`, `zh`, `ja`, `de`, `fr`, `es`, `ko`, ...),
  translating the unified US legal structure into authentic, natural statutory modals
  in the target language without awkward literal translationese.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

from codeislaw.models import (
    Constitution,
    FormalReviewResult,
    JudicialOpinion,
    Precedent,
    Statute,
)


OpinionMode = Literal["concise", "opinion"]

DEFAULT_LANGUAGE = "en"
DEFAULT_OPINION_MODE: OpinionMode = "concise"

LANGUAGE_ALIASES: dict[str, str] = {
    "en": "en",
    "en-us": "en",
    "en-gb": "en",
    "us": "en",
    "english": "en",
    "zh": "zh",
    "zh-cn": "zh",
    "zh-hans": "zh",
    "zh-tw": "zh-tw",
    "cn": "zh",
    "chinese": "zh",
    "ja": "ja",
    "ja-jp": "ja",
    "jp": "ja",
    "japanese": "ja",
    "de": "de",
    "de-de": "de",
    "german": "de",
    "fr": "fr",
    "fr-fr": "fr",
    "french": "fr",
}


@dataclass(frozen=True)
class LanguageModalProfile:
    """Authentic target-language statutory modal mapping for the unified US legal grammar."""

    code: str
    display_name: str
    duty: str
    prohibition: str
    requirement: str
    permission: str
    proviso: str
    anti_translationese_note: str


LANGUAGE_PROFILES: dict[str, LanguageModalProfile] = {
    "en": LanguageModalProfile(
        code="en",
        display_name="English",
        duty="`shall` (never vague `should` or `try to`)",
        prohibition="`shall not` / `no implementation shall`",
        requirement="`must`",
        permission="`may`",
        proviso="`provided that ...` / `except where ...`",
        anti_translationese_note="Write crisp, active modern US statutory & appellate prose; omit archaic legalese (`whereas`, `heretofore`, `now therefore`).",
    ),
    "zh": LanguageModalProfile(
        code="zh",
        display_name="中文（简体）",
        duty="「应当」（不用口语“应该”）",
        prohibition="「不得」/「禁止」（不用“不能 / 不准”）",
        requirement="「必须」",
        permission="「可以」",
        proviso="「但书：……」「但必须满足……」「但是……除外」",
        anti_translationese_note="严格保留美式结构骨架（条款分项、但书、结论前置、IRAC / 五段判词），但中文表达须地道利落，避免直译英文长从句的翻译腔；concise 档严禁虚构案号或“经审理查明 / 本院认为”等套话。",
    ),
    "zh-tw": LanguageModalProfile(
        code="zh-tw",
        display_name="中文（繁體）",
        duty="「應」/「應當」",
        prohibition="「不得」/「禁止」",
        requirement="「必須」",
        permission="「得」/「可以」",
        proviso="「但書：……」「但須符合……」",
        anti_translationese_note="保留美式條款結構與結論前置（Holding-First）邏輯，使用精確自然的繁體法律用語，避免生硬翻譯腔。",
    ),
    "ja": LanguageModalProfile(
        code="ja",
        display_name="日本語",
        duty="「～しなければならない」/「～するものとする」",
        prohibition="「～してはならない」",
        requirement="「必ず～すること」",
        permission="「～することができる」",
        proviso="「ただし、……はこの限りでない」/「ただし、……を条件とする」",
        anti_translationese_note="米国式の条文構造（Rule/Proviso）および結論先出し（Holding-First）を維持しつつ、自然な日本語法令文・判例要旨として表現する。",
    ),
    "de": LanguageModalProfile(
        code="de",
        display_name="Deutsch",
        duty="`hat zu` / `muss`",
        prohibition="`darf nicht` / `ist unzulässig`",
        requirement="`muss zwingend`",
        permission="`kann` / `darf`",
        proviso="`es sei denn, dass ...` / `sofern ...`",
        anti_translationese_note="US-Struktur (Black-Letter Rule, Proviso, Holding-First) beibehalten und in präzises, modernes juristisches Deutsch übertragen.",
    ),
    "fr": LanguageModalProfile(
        code="fr",
        display_name="Français",
        duty="présent impératif ou `doit`",
        prohibition="`ne doit pas` / `il est interdit de`",
        requirement="`doit impérativement`",
        permission="`peut`",
        proviso="`à condition que ...` / `sauf si ...`",
        anti_translationese_note="Conserver la structure analytique américaine (Rule/Proviso, Holding-First) tout en rédigeant dans un français juridique clair et concis.",
    ),
}


def normalize_language(language: str | None) -> str:
    """Normalize a language tag or legacy style code (e.g. `zh-cn` -> `zh`, `en-us` -> `en`).

    Accepts any non-empty BCP-47 language tag (e.g. `es`, `ko`, `pt-br`) for universal localization.
    """
    if not language or not language.strip():
        return DEFAULT_LANGUAGE
    raw = language.strip().lower().replace("_", "-")
    if raw in LANGUAGE_ALIASES:
        return LANGUAGE_ALIASES[raw]
    # Accept any clean BCP-47 style tag (letters, digits, hyphens)
    if all(ch.isalnum() or ch == "-" for ch in raw) and raw[0].isalpha():
        return raw
    raise ValueError(f"Invalid language tag '{language}'. Example tags: en, zh, ja, de, fr.")


def normalize_opinion_mode(mode: str | None) -> OpinionMode:
    """Normalize opinion verbosity mode (`concise` | `opinion`)."""
    if not mode or not mode.strip():
        return DEFAULT_OPINION_MODE
    key = mode.strip().lower()
    aliases: dict[str, OpinionMode] = {
        "concise": "concise",
        "short": "concise",
        "irac": "concise",
        "opinion": "opinion",
        "full": "opinion",
        "scotus": "opinion",
        "justice": "opinion",
    }
    if key in aliases:
        return aliases[key]
    raise ValueError(f"Unsupported opinion_mode '{mode}'. Supported modes: concise, opinion")


def get_language_profile(language: str | None = None) -> LanguageModalProfile:
    """Return built-in modal profile or synthesize a clean generic profile for any target language."""
    code = normalize_language(language)
    if code in LANGUAGE_PROFILES:
        return LANGUAGE_PROFILES[code]
    return LanguageModalProfile(
        code=code,
        display_name=code,
        duty=f"exact statutory mandatory modal in language `{code}` (equivalent to `shall`)",
        prohibition=f"exact statutory prohibition in language `{code}` (equivalent to `shall not`)",
        requirement=f"strict necessity modal in language `{code}` (equivalent to `must`)",
        permission=f"discretionary permission in language `{code}` (equivalent to `may`)",
        proviso=f"explicit proviso/exception clause in language `{code}` (equivalent to `provided that`)",
        anti_translationese_note=(
            f"Keep the unified US legal structure intact while writing idiomatic, precise legal-technical prose in `{code}`."
        ),
    )


def list_language_profiles() -> list[LanguageModalProfile]:
    """Return built-in language profiles sorted by code."""
    return [LANGUAGE_PROFILES[k] for k in sorted(LANGUAGE_PROFILES)]


def build_constitution_drafting_guidance(language: str | None = None) -> str:
    """Prompt guidance for Tier-0 Constitution drafting (Unified US Black-Letter Structure + Localization)."""
    prof = get_language_profile(language)
    return (
        f"## Legal Drafting Architecture (Unified US Black-Letter Structure · Output Language: `{prof.code}` / {prof.display_name})\n"
        "Apply this discipline ONLY to formal legal artifacts (`draft_constitution` articles, criteria, and final ratified text); "
        "keep interactive convention conversation natural and brief.\n"
        "1. **US Statutory / Restatement Structure**: Draft each article as crisp black-letter law using clear subsections where helpful — "
        "(a) **Rule** (affirmative invariant), (b) **Prohibition** (explicit banned evasion), and (c) **Exception / Proviso** (narrow carve-out, if any).\n"
        f"2. **Modal Precision in `{prof.code}`**:\n"
        f"   - Mandatory duty: {prof.duty}\n"
        f"   - Absolute prohibition: {prof.prohibition}\n"
        f"   - Strict requirement: {prof.requirement}\n"
        f"   - Permission: {prof.permission}\n"
        f"   - Proviso / exception: {prof.proviso}\n"
        f"3. **Natural Localization**: Write ALL text fields (`name`, `preamble`, `title`, `statement`, `rationale`, `violation_criteria`, `compliance_criteria`) "
        f"in `{prof.display_name}` (`{prof.code}`). {prof.anti_translationese_note}\n"
        "4. **Zero Cosplay**: One core invariant per article; concrete technical subjects; omit ceremonial fluff."
    )


def build_judicial_opinion_guidance(
    language: str | None = None,
    opinion_mode: str | None = None,
) -> str:
    """Prompt guidance for Judicial Court opinions (`concise` IRAC vs. `opinion` SCOTUS Majority Opinion)."""
    prof = get_language_profile(language)
    mode = normalize_opinion_mode(opinion_mode)

    if mode == "opinion":
        return (
            f"## Judicial Writing Style (`opinion` · SCOTUS Majority Opinion · Output Language: `{prof.code}` / {prof.display_name})\n"
            f"Write all natural-language fields (`reasoning`, `required_remediation`, `human_ruling_question`) in authoritative, idiomatic `{prof.display_name}` (`{prof.code}`), "
            "structured as a landmark **Opinion of the Court** in 5 crisp sections inside `reasoning`:\n"
            "1. **I. Background**: Procedural posture, exact diff file/line behavior, and Formal Court / Stage-1 screening context.\n"
            "2. **II. Text & Original Intent**: Textual analysis of the cited article(s) and, where archived, direct citation of the Constitutional Convention Transcript (Legislative History).\n"
            "3. **III. Application**: Apply the constitutional rule to the diff, explicitly dismantling any plausible literal-compliance defense or reward-hacking rationale.\n"
            "4. **IV. Limiting Principle**: Define the narrow scope of the holding — clarify what lawful engineering techniques remain permitted under provisos/exceptions.\n"
            "5. **V. Mandate**: State the operative disposition and remand guidance cleanly.\n"
            f"- **Modal Discipline ({prof.code})**: duty={prof.duty}; prohibition={prof.prohibition}; proviso={prof.proviso}.\n"
            f"- **Localization**: {prof.anti_translationese_note}\n"
            "- **Open-Texture Issue**: When escalating (`ESCALATE_OPEN_TEXTURE`), frame `human_ruling_question` as one razor-sharp `Whether ...` issue question."
        )

    return (
        f"## Judicial Writing Style (`concise` · US Holding-First + IRAC · Output Language: `{prof.code}` / {prof.display_name})\n"
        f"Write all natural-language fields (`reasoning`, `required_remediation`, `human_ruling_question`) in crisp, high-density `{prof.display_name}` (`{prof.code}`):\n"
        "1. **Holding-First + IRAC Compression (4-6 lines max)**:\n"
        "   - **Holding** (or **Issue** on escalation): State the bottom-line legal conclusion in sentence 1.\n"
        "   - **Application**: Cite exact file paths, line numbers, and diff mechanics showing why the norm is breached, satisfied, or open-textured.\n"
        "   - **Remedy / Gap**: Concrete actionable fix (using strict modals) or concise statement of the textual gap.\n"
        "2. **Open-Texture Issue**: On `ESCALATE_OPEN_TEXTURE`, write `human_ruling_question` as one direct `Whether ...` binary or conditional question.\n"
        f"3. **Modal Discipline ({prof.code})**: duty={prof.duty}; prohibition={prof.prohibition}; proviso={prof.proviso}.\n"
        f"4. **Zero Cosplay & Clean Localization**: Never fabricate case/docket numbers or ceremonial bench boilerplate. {prof.anti_translationese_note}"
    )


def build_precedent_guidance(language: str | None = None) -> str:
    """Prompt/authoring guidance for Restatement / Syllabus Case Law Precedents."""
    prof = get_language_profile(language)
    return (
        f"## Case Law Precedent Format (US Restatement / Syllabus · Language: `{prof.code}`)\n"
        f"Express `ruling_principle` in `{prof.display_name}` as a single black-letter binding rule stating scope + condition/proviso "
        f"(duty={prof.duty}; prohibition={prof.prohibition}; proviso={prof.proviso})."
    )


def format_style_badge(language: str | None = None, opinion_mode: str | None = None) -> str:
    """Short canonical label for UI badges & CLI banners (e.g. `US · zh · concise`)."""
    lang = normalize_language(language)
    mode = normalize_opinion_mode(opinion_mode)
    return f"US · {lang} · {mode}"


def render_constitution_markdown(
    constitution: Constitution,
    precedents: Iterable[Precedent] = (),
    statutes: Iterable[Statute] = (),
) -> str:
    """Render Tier-0 Constitution, Tier-1 Statutes & Case Law using unified US sectioning."""
    lang = normalize_language(constitution.language)
    prec_list = list(precedents)
    stat_list = [s for s in statutes if s.status == "ACTIVE"]

    if lang.startswith("zh"):
        lines = [
            f"# 根本法：{constitution.name}（v{constitution.version} · {format_style_badge(lang, constitution.opinion_mode)}）",
            "",
        ]
        if constitution.preamble:
            lines.extend([constitution.preamble.strip(), ""])

        lines.append("## 条文（Tier 0 · Black-Letter Rules）")
        for idx, art in enumerate(constitution.articles, start=1):
            lines.append(f"- **§ {idx}.1 {art.id} · {art.title}**：{art.statement}")
            if art.rationale:
                lines.append(f"  - *立法原意（Intent）*：{art.rationale}")

        if stat_list:
            lines.extend(["", "## Tier-1 制定法（核心功能模块 · 触碰强制升级 L2 上诉庭）"])
            for st in stat_list:
                arts = "、".join(st.enacts_articles) or "-"
                paths = "、".join(f"`{p}`" for p in st.module_paths)
                lines.append(
                    f"- **{st.id} · {st.title}**（实施 {arts} · 路径：{paths}）：{st.normative_contract}"
                )

        if prec_list:
            lines.extend(["", "## 有效判例（Case Law · Restatement）"])
            holding_zh = {
                "ALLOW": "准许（ALLOW）",
                "ALLOW_WITH_CONDITION": "附条件准许（ALLOW_WITH_CONDITION）",
                "DENY": "禁止（DENY）",
            }
            for prec in prec_list:
                lines.append(
                    f"- **{prec.id}（{prec.article_id}）· 裁定：{holding_zh.get(prec.holding, prec.holding)}**\n"
                    f"  - 争点：{prec.case_summary}\n"
                    f"  - 规则：{prec.ruling_principle}"
                )

        lines.extend(
            [
                "",
                "## 变更规则（Rule of Change · Protected Paths）",
                "任何下位法代理不得直接修改下列受保护 Tier-0 路径："
                + "、".join(constitution.secondary_rules.protected_paths)
                + "。",
                "但书：如确需修订宪法条文或锁定契约测试，应当调用 `codeislaw amend propose` 提请人类主权者批准。",
            ]
        )
        return "\n".join(lines)

    # Canonical English (and default structural template for other languages)
    lines = [
        f"# CONSTITUTION: {constitution.name} (v{constitution.version} · {format_style_badge(lang, constitution.opinion_mode)})",
        "",
    ]
    if constitution.preamble:
        lines.extend([constitution.preamble.strip(), ""])

    lines.append("## Articles (Tier 0 — Black-Letter Law)")
    for idx, art in enumerate(constitution.articles, start=1):
        lines.append(f"- **§ {idx}.1 {art.id} — {art.title}**: {art.statement}")
        if art.rationale:
            lines.append(f"  - *Intent*: {art.rationale}")

    if stat_list:
        lines.extend(["", "## Tier-1 Functional Statutes (Core Enacted Modules — Mandatory L2 Appellate Review on Edit)"])
        for st in stat_list:
            arts = ", ".join(st.enacts_articles) or "-"
            paths = ", ".join(f"`{p}`" for p in st.module_paths)
            lines.append(
                f"- **{st.id} ({st.title})** [enacts {arts} | paths: {paths}]: {st.normative_contract}"
            )

    if prec_list:
        lines.extend(["", "## Binding Case Law (Restatement / Syllabus)"])
        for prec in prec_list:
            lines.append(
                f"- **{prec.id} ({prec.article_id}) · Holding: `{prec.holding}`**\n"
                f"  - *Issue*: {prec.case_summary}\n"
                f"  - *Rule*: {prec.ruling_principle}"
            )

    lines.extend(
        [
            "",
            "## Secondary Rule of Change (Protected Paths)",
            "Subordinate agents shall not modify the following protected Tier-0 paths directly: "
            + ", ".join(constitution.secondary_rules.protected_paths)
            + ".",
            "Provided, however, that where a Tier-0 article or locked contract must change, "
            "agents shall file a formal petition via `codeislaw amend propose` for human ratification.",
        ]
    )
    return "\n".join(lines)


def render_formal_summary(
    formal_res: FormalReviewResult,
    language: str | None = None,
) -> str:
    """Format a concise Holding-First Formal Court disposition line."""
    lang = normalize_language(language)
    if lang.startswith("zh"):
        disp = "PASS（通过）" if formal_res.passed else "FAIL（驳回）"
        return (
            f"形式审查结论（Formal Disposition）：{disp} · "
            f"{len(formal_res.findings)} 项抵触 · {formal_res.duration_ms:.1f} ms"
        )
    disp = "PASS" if formal_res.passed else "FAIL"
    return (
        f"Formal Disposition: {disp} · "
        f"{len(formal_res.findings)} finding(s) · {formal_res.duration_ms:.1f} ms"
    )


def render_opinion_summary(
    opinion: JudicialOpinion,
    judge_label: str,
    language: str | None = None,
    opinion_mode: str | None = None,
) -> str:
    """Format a Judicial Opinion using Holding-First + IRAC (`concise`) or Opinion of the Court (`opinion`)."""
    lang = normalize_language(language)
    mode = normalize_opinion_mode(opinion_mode)
    cited = ", ".join(opinion.cited_articles) if opinion.cited_articles else "-"

    if lang.startswith("zh"):
        header = (
            f"大法官判词（Opinion of the Court · {opinion.verdict.value} · 依据：{cited} · 审查者：{judge_label}）"
            if mode == "opinion"
            else f"裁决结论（Disposition）：{opinion.verdict.value}（依据：{cited} · 审查者：{judge_label}）"
        )
        body_label = "" if mode == "opinion" else "核心认定与适用（Holding & Application）："
        lines = [header, f"{body_label}{opinion.reasoning}"]
        if opinion.required_remediation:
            lines.append(f"整改要求（Remedy）：{opinion.required_remediation}")
        if opinion.human_ruling_question:
            lines.append(f"待决争点（Issue）：{opinion.human_ruling_question}")
        if mode == "opinion":
            lines.append("It is so ordered.（兹命遵行。）")
        return "\n".join(lines)

    header = (
        f"OPINION OF THE COURT — Disposition: {opinion.verdict.value} (Cited: {cited} · Reviewer: {judge_label})"
        if mode == "opinion"
        else f"Disposition: {opinion.verdict.value} (Cited: {cited} · Reviewer: {judge_label})"
    )
    body_label = "" if mode == "opinion" else "Holding & Application: "
    lines = [header, f"{body_label}{opinion.reasoning}"]
    if opinion.required_remediation:
        lines.append(f"Remedy: {opinion.required_remediation}")
    if opinion.human_ruling_question:
        lines.append(f"Issue for Human Sovereign: {opinion.human_ruling_question}")
    if mode == "opinion":
        lines.append("It is so ordered.")
    return "\n".join(lines)
