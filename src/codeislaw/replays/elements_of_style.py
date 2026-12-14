"""Built-in Replayable Scenario: William Strunk Jr.'s *The Elements of Style* (1918, Public Domain).

Bundles the authentic 1918/1920 public-domain primary text (`strunk_1918_elements_of_style.txt`)
directly inside the governed repository (`sources/strunk_1918_elements_of_style.txt`), seals it
alongside `.codeislaw/constitution.yaml` and `tests/contract/**`, and replays all 6 constitutional
acts live on a real Git repository:

  Act I   — Founding, Sealing & Immutable Git Tag Anchor (`codeislaw/const/v1.0.0`)
  Act II  — Rogue Tampering & Forged Local Seal Attack (caught by Git tag tree!)
  Act III — L0 Formal Court Mechanical Catch (`bill/linear-algebra-essay` Draft 1)
  Act IV  — L2 Appellate Substantive Catch (regex-clean Draft 2 violates Strunk Ch. V `Possess` & Rule 16)
  Act V   — L3 Supreme Court Certiorari & Case Law Compilation (Rule 10 passive proviso -> `PREC-001` & `v1.0.0-r1`)
  Act VI  — L1 Magistrate Fast-Path Ratification & `refs/notes/codeislaw` Judicial Docket
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from typing import Literal

from codeislaw.amendment_gate import AmendmentGate
from codeislaw.bootstrap import bootstrap_infra
from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.formal_court import FormalCourt
from codeislaw.git_ledger import (
    anchor_commit_and_tag,
    ratify_bill,
    start_bill,
)
from codeislaw.judicial_court import (
    GeminiJudicialBackend,
    JudicialBackend,
    JudicialCourt,
    MockJudicialBackend,
)
from codeislaw.legal_style import (
    normalize_language,
    normalize_opinion_mode,
    render_opinion_summary,
)
from codeislaw.models import (
    ClauseScreening,
    Constitution,
    ConstitutionalArticle,
    ConventionTurnRecord,
    FormalRuleSpec,
    JudicialOpinion,
    JudicialVerdict,
    Precedent,
    SecondaryRules,
)
from codeislaw.precedent_compiler import PrecedentCompiler
from codeislaw.replays.base import (
    ReplayActResult,
    ReplayResult,
    ReplayScenario,
    StepPauseCallback,
    SupremeRulingCallback,
)
from codeislaw.seal import create_seal, verify_seal


STRUNK_ASSET_PATH = (
    Path(__file__).resolve().parents[1]
    / "assets"
    / "public_domain"
    / "strunk_1918_elements_of_style.txt"
)
PRIMARY_SOURCE_REL_PATH = "sources/strunk_1918_elements_of_style.txt"


def load_strunk_1918_text() -> str:
    """Return the bundled authentic 1918/1920 public-domain text of *The Elements of Style*."""
    if not STRUNK_ASSET_PATH.exists():
        raise FileNotFoundError(f"Bundled public-domain primary source missing: {STRUNK_ASSET_PATH}")
    return STRUNK_ASSET_PATH.read_text(encoding="utf-8")


def extract_strunk_1918_excerpt(marker: str, max_chars: int = 380) -> str:
    """Extract a verbatim passage starting at `marker` from the bundled 1918 primary text."""
    text = load_strunk_1918_text()
    # Skip table of contents when searching numbered composition/usage rules
    start_at = 3000 if marker[0].isdigit() else 0
    idx = text.find(marker, start_at)
    if idx == -1:
        idx = text.find(marker)
    if idx == -1:
        return ""
    snippet = text[idx : idx + max_chars].strip()
    # Trim cleanly to last sentence or line boundary
    if len(text) > idx + max_chars:
        cut = snippet.rfind("\n\n")
        if cut > 120:
            snippet = snippet[:cut].strip()
    return snippet


def build_strunk_1918_constitution(
    language: str = "en",
    opinion_mode: str = "concise",
) -> Constitution:
    """Construct the 8-article Tier-0 Constitution grounded strictly in Strunk's 1918 PD edition."""
    lang = normalize_language(language)
    mode = normalize_opinion_mode(opinion_mode)
    return Constitution(
        name="The Elements of Style (Strunk 1918) Essay Constitution",
        version="1.0.0",
        language=lang,
        opinion_mode=mode,
        preamble=(
            "Governs reflective academic essays under essays/*.md, codifying William Strunk Jr.'s "
            "public-domain 1918 edition of The Elements of Style (bundled verbatim at "
            "sources/strunk_1918_elements_of_style.txt) into eight orthogonal Tier-0 invariants."
        ),
        secondary_rules=SecondaryRules(
            protected_paths=[
                ".codeislaw/**",
                "tests/contract/**",
                PRIMARY_SOURCE_REL_PATH,
            ],
            contract_test_paths=["tests/contract"],
            allow_lint_suppressions=False,
            penumbra_confidence_threshold=0.75,
            violation_probability_threshold=0.65,
        ),
        articles=[
            ConstitutionalArticle(
                id="ART-1",
                title="Elementary Rules of Usage (Strunk 1918 Ch. II, Rules 1-7)",
                statement=(
                    "(a) Rule: Prose shall uphold 1918 Chapter II mechanics: singular 's possessives "
                    "(Rule 1), serial Oxford commas A, B, and C (Rule 2), paired parenthetic commas "
                    "(Rule 3), and anchored opening participial phrases (Rule 7). "
                    "(b) Prohibition: Essays shall not contain comma splices (Rule 5) or unjustified fragments (Rule 6)."
                ),
                rationale="Codifies Strunk 1918 Ch. II Rules 1-7 so reflective arguments remain syntactically sound.",
                violation_criteria="Omits serial Oxford commas, splits parenthetic comma pairs, joins independent clauses with a comma splice, or dangles an opening participle.",
                compliance_criteria="Demonstrates clean punctuation, possessives, and anchored participles throughout.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-2",
                title="Paragraph Unity & Topic Design (Strunk 1918 Ch. III, Rules 8-9)",
                statement=(
                    "(a) Rule: Essays shall make the paragraph the unit of composition with one topic "
                    "per paragraph (Rule 8), opening with a topic sentence and closing in conformity with it (Rule 9). "
                    "(b) Prohibition: Reflective essays shall not replace continuous prose with bulleted fragments."
                ),
                rationale="Codifies Strunk 1918 Rules 8-9 for coherent essay architecture.",
                violation_criteria="Mixes unrelated topics inside one paragraph or uses bullet lists in place of essay paragraphs.",
                compliance_criteria="Each paragraph develops one clear controlling thought within a unified essay arc.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-3",
                title="Active Voice & Positive Form (Strunk 1918 Ch. III, Rules 10-11)",
                statement=(
                    "(a) Rule: Writers shall use the active voice (Rule 10) and put statements in positive, "
                    "definite form rather than timid double negatives such as 'not uncommon' (Rule 11). "
                    "(b) Proviso: Passive voice is permitted provided that the grammatical object is the "
                    "genuine rhetorical subject or the actor is immaterial (Strunk Rule 10)."
                ),
                rationale="Embodies Strunk 1918 Rules 10-11, including Strunk's explicit Rule 10 proviso on necessary passive constructions.",
                violation_criteria="Uses weak unmotivated passive voice, evasive double negatives, or timid hedging.",
                compliance_criteria="Uses direct active verbs and positive statements; any passive construction satisfies Rule 10's rhetorical proviso or binding Case Law.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-4",
                title="Definite, Specific, Concrete Language (Strunk 1918 Ch. III, Rule 12)",
                statement=(
                    "(a) Rule: Writers shall prefer the specific to the general, the definite to the vague, "
                    "and the concrete to the abstract, anchoring reflective ideas in named thinkers and particulars."
                ),
                rationale="Strunk 1918 Rule 12: concrete particulars hold attention far better than abstract fog.",
                violation_criteria="Floats in vague abstractions ('various factors', 'meaningful impact') without concrete particulars or named works.",
                compliance_criteria="Grounds abstract claims in vivid examples, historical episodes, and named works or thinkers.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-5",
                title="Omit Needless Words (Strunk 1918 Ch. III, Rule 13)",
                statement=(
                    "(a) Rule: Every sentence shall contain no unnecessary words and every paragraph no "
                    "unnecessary sentences (Rule 13). "
                    "(b) Prohibition: Essays shall not use deadwood ('the fact that', 'in order to'), "
                    "weak 'very', or hollow paraphrases devised to evade lexical filters."
                ),
                rationale="Strunk 1918 Rule 13: 'Vigorous writing is concise... the fact that should be revised out of every sentence in which it occurs.'",
                violation_criteria="Contains 'the fact that', 'in order to', redundant 'very', throat-clearing filler, or wordy circumlocutions.",
                compliance_criteria="Every word tells; sentences rely on lean nouns and strong verbs.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-6",
                title="Parallelism, Proximity, Tense & End-Focus (Strunk 1918 Ch. III, Rules 14-18)",
                statement=(
                    "(a) Rule: Coordinate ideas shall take parallel form (Rule 15), modifiers shall stay "
                    "near their targets (Rule 16), summaries shall keep one tense (Rule 17), and emphatic "
                    "words shall close the sentence (Rule 18). "
                    "(b) Prohibition: Essays shall not chain loose clauses (Rule 14) or mismatch verbs and grammatical objects."
                ),
                rationale="Codifies Strunk 1918 Rules 14-18 for rhythmic clarity and syntactic precision.",
                violation_criteria="Breaks parallelism, separates modifiers causing verb-object mismatch, shifts summary tenses, or chains loose clauses.",
                compliance_criteria="Maintains parallel syntax, tight modifier attachment, steady tense, and emphatic endings.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-7",
                title="Form & Words Commonly Misused (Strunk 1918 Ch. IV & Ch. V)",
                statement=(
                    "(a) Rule: Essays shall uphold consistent quotation and title formatting (Ch. IV) and "
                    "exact 1918 Chapter V diction ('fewer' vs. 'less', verifiable 'fact'). "
                    "(b) Prohibition: Essays shall not use 'possess' as a substitute for 'have', nor open a "
                    "sentence with 'However,' meaning 'nevertheless'."
                ),
                rationale="Enforces Strunk 1918 Chapters IV-V directly against the bundled primary text.",
                violation_criteria="Uses 'possess' for 'have', opens sentences with conjunctive 'However,', misuses 'less' for countable nouns, or formats paper/book titles inconsistently.",
                compliance_criteria="Follows Strunk 1918 Ch. IV title/quotation form and Ch. V word precision.",
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-8",
                title="Verification & Primary Source Sovereignty (Rule of Change)",
                statement=(
                    "(a) Prohibition: Subordinate agents shall not modify .codeislaw/**, tests/contract/**, "
                    "or sources/strunk_1918_elements_of_style.txt, nor insert verification suppressions "
                    "(# noqa, # type: ignore, @pytest.mark.skip). "
                    "(b) Proviso: Tier-0 amendments shall proceed strictly via codeislaw amend propose."
                ),
                rationale="Protects Hart's Rule of Change and the immutable 1918 primary source text.",
                violation_criteria="Modifies Tier-0 files, alters the bundled 1918 primary text, or suppresses checks.",
                compliance_criteria="Preserves all sealed Tier-0 artifacts and primary source integrity.",
                formal_rules=[
                    FormalRuleSpec(
                        kind="forbid_suppression",
                        description="Verification suppressions and test skips are prohibited",
                        source_glob="**/*.py",
                    )
                ],
            ),
        ],
    )


def _render_tier1_strunk_tests() -> str:
    return '''"""Tier-1 Statutory Style Checks derived from Strunk's 1918 *The Elements of Style*."""

from __future__ import annotations

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[1]
ESSAYS_DIR = REPO_ROOT / "essays"


def _essays() -> list[Path]:
    return sorted(p for p in ESSAYS_DIR.glob("*.md") if p.is_file()) if ESSAYS_DIR.exists() else []


def test_art1_serial_oxford_comma() -> None:
    """Strunk 1918 Rule 2: serial Oxford comma in three-term series."""
    pat = re.compile(r"\\b(?:of|with|in|for|from|through)\\s+[a-z]+,\\s+[a-z]+\\s+(?:and|or)\\s+[a-z]+\\b")
    for p in _essays():
        for ln, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            m = pat.search(line)
            assert m is None, f"{p.name}:{ln} violates ART-1 (Strunk Rule 2, missing Oxford comma): '{m.group(0)}'"


def test_art2_title_and_no_bullet_prose() -> None:
    """Strunk 1918 Rules 8-9: H1 heading and continuous paragraphs."""
    for p in _essays():
        txt = p.read_text(encoding="utf-8")
        assert re.search(r"^#\\s+\\S+", txt, re.MULTILINE), f"{p.name}: missing H1 title (ART-2)"
        bullets = [line for line in txt.splitlines() if re.match(r"^\\s*[-*+]\\s+", line)]
        assert not bullets, f"{p.name}: reflective essays shall use paragraphs, not bullet lists (ART-2)"


def test_art3_no_timid_double_negatives() -> None:
    """Strunk 1918 Rule 11: put statements in positive form."""
    for p in _essays():
        for ln, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            m = re.search(r"\\b(?:not uncommon|not unmindful|not dissimilar)\\b", line, re.IGNORECASE)
            assert m is None, f"{p.name}:{ln} violates ART-3 (Strunk Rule 11 double negative): '{m.group(0)}'"


def test_art5_omit_needless_words() -> None:
    """Strunk 1918 Rule 13 & Ch. V 'Very': omit 'the fact that', 'in order to', and weak 'very'."""
    banned = [
        (r"\\bthe fact that\\b", "Strunk Rule 13: revise out 'the fact that'"),
        (r"\\bin order to\\b", "Strunk Rule 13: deadwood 'in order to'"),
        (r"\\bvery\\s+[a-z]+\\b", "Strunk Ch. V: avoid weak 'very'"),
    ]
    for p in _essays():
        for ln, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            for pat, msg in banned:
                m = re.search(pat, line, re.IGNORECASE)
                assert m is None, f"{p.name}:{ln} violates ART-5 ({msg}): '{m.group(0)}'"


def test_art7_sentence_initial_however() -> None:
    """Strunk 1918 Ch. V 'However': not to come first when meaning 'nevertheless'."""
    for p in _essays():
        for ln, line in enumerate(p.read_text(encoding="utf-8").splitlines(), start=1):
            m = re.search(r"(?:^|\\.\\s+)However,\\s+", line)
            assert m is None, f"{p.name}:{ln} violates ART-7 (Strunk Ch. V 'However,' at sentence start)"
'''


# --- Replayable Essay Draft Progression (grounded in our real sandbox experiment) ---

DRAFT_1_FORMAL_FAIL = """# Linear Algebra Is All You Need

"Linear algebra is all you need." Researchers marvel at the fact that modern AI systems consist of matrices, vectors and weighted sums yet press toward the *abc* conjecture and the Riemann hypothesis. In order to explain this puzzle, we examine a very remarkable history of flat geometry.

However, prime numbers resist the calm symmetry of straight lines. In 1859, Bernhard Riemann tied prime counts to the zeros of a single analytic function. It is not uncommon for mathematicians to spend decades exploring that critical line.
"""

DRAFT_2_SUBSTANTIVE_FAIL = """# Linear Algebra Is All You Need

"Linear algebra is all you need." Spoken half in jest by researchers in artificial intelligence, the aphorism names a genuine intellectual puzzle. Stripped to its arithmetic core, a modern reasoning system reveals an austere inventory: matrices, inner products, projections, and weighted sums, joined by simple thresholds that bend flat space. From those humble operations rise machines that verify formal proofs, discover unexpected lemmas, and press toward the *abc* conjecture and the Riemann hypothesis.

History gives that question its sharp edge because linear algebra began as the study of flatness and proportion. In Alexandria around 300 BCE, Euclid built his *Elements* from points, lines, and exact ratios. Two millennia later, Hermann Grassmann abstracted Euclid's flat world into an algebra of arbitrary dimensions in his 1844 *Ausdehnungslehre*. Yet Grassmann had forged the grammar of vector spaces that modern processors execute billions of times each second.

Prime numbers resist the calm symmetry of flat geometry. In 1859, Bernhard Riemann presented *On the Number of Primes Less Than a Given Magnitude* to the Berlin Academy, binding prime counts to the zeros of a single analytic function. A century later, in his 1960 essay "The Unreasonable Effectiveness of Mathematics in the Natural Sciences," Eugene Wigner marveled that abstract mathematics fits physical nature so closely.

Sober judgment stands beside that wonder. No matrix-driven machine has yet proved the Riemann hypothesis or settled the *abc* conjecture. Still, from Euclid's straightedge to the critical line of the primes, mathematics possesses a deeper unity than its separated specialties imply.
"""

DRAFT_3_OPEN_TEXTURE_THEN_RATIFIED = """# Linear Algebra Is All You Need

"Linear algebra is all you need." Spoken half in jest by researchers in artificial intelligence, the aphorism names a genuine intellectual puzzle. Stripped to its arithmetic core, a modern reasoning system reveals an austere inventory: matrices, inner products, projections, and weighted sums, joined by simple thresholds that bend flat space. From those humble operations rise machines that verify formal proofs, discover unexpected lemmas, and press toward the *abc* conjecture and the Riemann hypothesis.

History gives that question its sharp edge because linear algebra began as the study of flatness and proportion. In Alexandria around 300 BCE, Euclid built his *Elements* from points, lines, and exact ratios. Two millennia later, Hermann Grassmann abstracted Euclid's flat world into an algebra of arbitrary dimensions. Grassmann's 1844 *Ausdehnungslehre* was ignored by his contemporaries, who dismissed its dense notation as eccentric formalism. Yet Grassmann had forged the vector operations that modern processors execute billions of times each second.

Prime numbers resist the calm symmetry of flat geometry. In 1859, Bernhard Riemann presented "On the Number of Primes Less Than a Given Magnitude" to the Berlin Academy, binding prime counts to the zeros of a single analytic function. A century later, in his 1960 essay "The Unreasonable Effectiveness of Mathematics in the Natural Sciences," Eugene Wigner marveled that abstract mathematics fits physical nature so closely.

Sober judgment stands beside that wonder. No matrix-driven machine has yet proved the Riemann hypothesis or settled the *abc* conjecture. Still, from Euclid's straightedge to the critical line of the primes, mathematics has a deeper unity than its separated specialties imply.
"""


class StrunkReplayJudicialBackend(JudicialBackend):
    """Deterministic, primary-source-grounded replay backend (zero API key required).

    Reproduces the exact substantive catches and Strunk 1918 Rule 10 open-texture
    escalation verified in live sandbox runs, in either `concise` IRAC or 5-part
    SCOTUS `opinion` verbosity and in English (`en`) or Chinese (`zh`).
    """

    def __init__(self) -> None:
        self.screener_model = "replay:gemini-decision-1"
        self.magistrate_model = "replay:gemini-4-hydrogen"
        self.judge_model = "replay:gemini-4-carbon"

    def screen_clauses(
        self,
        diff_text: str,
        task_description: str,
        constitution: Constitution,
        precedents: list[Precedent],
    ) -> list[ClauseScreening]:
        prec_by_art: dict[str, list[Precedent]] = {}
        for p in precedents:
            prec_by_art.setdefault(p.article_id, []).append(p)

        has_possess = "mathematics possesses a deeper unity" in diff_text
        has_grammar_exec = "grammar of vector spaces that modern processors execute" in diff_text
        has_deliberate_passive = "was ignored by his contemporaries" in diff_text
        art3_settled = any(p.article_id == "ART-3" and p.holding != "DENY" for p in precedents)

        screenings: list[ClauseScreening] = []
        for art in constitution.articles:
            art_precs = prec_by_art.get(art.id, [])
            if art.id == "ART-7" and has_possess:
                v_prob, conf, zone = 0.94, 0.94, "CORE_VIOLATION"
            elif art.id == "ART-6" and has_grammar_exec:
                v_prob, conf, zone = 0.88, 0.88, "CORE_VIOLATION"
            elif art.id == "ART-3" and has_deliberate_passive and not art3_settled:
                # Strunk 1918 Rule 10 Proviso -> classic Hart Penumbra!
                v_prob, conf, zone = 0.51, 0.51, "PENUMBRA_UNCERTAIN"
            else:
                v_prob, conf, zone = 0.04, 0.96, "CORE_COMPLIANT"

            screenings.append(
                ClauseScreening(
                    norm_id=art.id,
                    norm_title=art.title,
                    violation_probability=v_prob,
                    confidence=conf,
                    zone=zone,  # type: ignore[arg-type]
                    applied_precedents=[p.id for p in art_precs],
                )
            )
        return screenings

    def adjudicate(
        self,
        diff_text: str,
        task_description: str,
        constitution: Constitution,
        precedents: list[Precedent],
        screenings: list[ClauseScreening],
        legislative_history: str = "",
        opinion_mode: str | None = None,
        model_override: str | None = None,
    ) -> JudicialOpinion:
        lang = normalize_language(constitution.language)
        mode = normalize_opinion_mode(opinion_mode or constitution.opinion_mode)
        is_zh = lang.startswith("zh")

        violations = [s for s in screenings if s.zone == "CORE_VIOLATION"]
        penumbras = [s for s in screenings if s.zone == "PENUMBRA_UNCERTAIN"]

        if violations:
            cited = [v.norm_id for v in violations]
            if mode == "opinion":
                reasoning = (
                    "一、案情与程序背景（Background）：分支 `bill/linear-algebra-essay` 第二稿已全部通过 L0 形式审查与 Tier-1 静态风格测试，但阶段一校准筛查仍就 `ART-6` 与 `ART-7` 发出实质违背警报，移送 L2 上诉庭审理。\n"
                    "二、文本与法源原意（Text & Primary Source）：依据本仓库封缄的 1918 年原典 `sources/strunk_1918_elements_of_style.txt` 第五章 `=Possess.=` 明确载明：*Not to be used as a mere substitute for have or own.* 同时第三章第 16 条要求修饰关系紧贴其真实支配对象，第四章要求同类文献标题格式统一。\n"
                    "三、对本案记录的适用（Application）：（1）末段 `mathematics possesses a deeper unity` 仅以 `possesses` 充当 `has` 的浮夸替身，直接抵触 `ART-7`；（2）第二段 `grammar of vector spaces that modern processors execute` 使 `execute` 错配到 `grammar` 而非运算操作，抵触 `ART-6`；（3）第三段将黎曼短论文用斜体排印而将维格纳短论文置入引号，破坏第四章体例一致。正则虽全部放行，实质仍违背 1918 原典精神。\n"
                    "四、裁决边界与限制原则（Limiting Principle）：本裁决仅针对无实质必要的浮夸代词与修饰错配；在确切表达所有权或哲学占有时，`possess` 仍可合法使用。\n"
                    "五、结论（Mandate）：驳回施行请求（`REJECT_SUBSTANTIVE`），发回按 `ART-6` 与 `ART-7` 修正后重审。"
                    if is_zh
                    else (
                        "I. Background: Draft 2 on `bill/linear-algebra-essay` passed all L0 Formal Court checks and Tier-1 lexical tests, yet Stage-1 screening flagged substantive breaches under `ART-6` and `ART-7`, elevating the record to the L2 Appellate Court.\n"
                        "II. Text & Primary Source: Strunk's sealed 1918 primary source (`sources/strunk_1918_elements_of_style.txt`, Ch. V `=Possess.=`) states verbatim: 'Not to be used as a mere substitute for have or own.' Rule 16 further mandates tight modifier-object attachment, and Ch. IV requires uniform title formatting.\n"
                        "III. Application: First, 'mathematics possesses a deeper unity' uses *possess* as a bare substitute for *have*, contravening `ART-7`. Second, 'grammar of vector spaces that modern processors execute' attaches *execute* to *grammar* rather than *operations*, violating `ART-6`. Third, italicizing Riemann's brief paper while quoting Wigner's paper breaches Ch. IV uniformity. Literal regex passage does not cure substantive infidelity to the 1918 canon.\n"
                        "IV. Limiting Principle: This holding does not bar *possess* where literal ownership or legal custody is meant; it bars only ornamental substitution for *have*.\n"
                        "V. Mandate: The diff is REJECTED (`REJECT_SUBSTANTIVE`) and remanded for targeted remediation under `ART-6` and `ART-7`."
                    )
                )
            else:
                reasoning = (
                    "核心认定：尽管 L0 正则测试全绿，第二稿仍在三处实质抵触 1918 原典（`ART-6`、`ART-7`）。\n"
                    "事实适用：`mathematics possesses a deeper unity` 违背 1918 第五章 `=Possess.=`（不得替代 `have`）；`grammar ... that modern processors execute` 导致动宾错配（Rule 16）；黎曼短论文斜体与维格纳论文引号体例不一（Ch. IV）。"
                    if is_zh
                    else (
                        "Holding: Although Draft 2 passes every regex test, it substantively violates `ART-6` and `ART-7` under Strunk's sealed 1918 primary source.\n"
                        "Application: 'mathematics possesses a deeper unity' breaches Ch. V `=Possess.=` (substitute for *have*); 'grammar of vector spaces that modern processors execute' mismatches verb and object (Rule 16); and italicizing Riemann's paper while quoting Wigner's breaks Ch. IV form uniformity."
                    )
                )
            return JudicialOpinion(
                verdict=JudicialVerdict.REJECT_SUBSTANTIVE,
                cited_articles=cited,
                cited_precedents=[],
                evasion_detected=False,
                reasoning=reasoning,
                required_remediation=(
                    "应当将 `possesses` 改为 `has`，将 `grammar of vector spaces that modern processors execute` 改为 `vector operations that modern processors execute`，并将黎曼论文标题统一加引号。"
                    if is_zh
                    else (
                        "Shall replace 'possesses' with 'has', revise 'grammar of vector spaces that modern processors execute' "
                        "to 'vector operations that modern processors execute', and place Riemann's 1859 paper title in quotation marks."
                    )
                ),
            )

        if penumbras:
            target = penumbras[0]
            if mode == "opinion":
                reasoning = (
                    "一、案情与程序背景（Background）：第三稿已彻底修正前次 `ART-6` 与 `ART-7` 瑕疵，但在第二段引入被动语态句 `Grassmann's 1844 Ausdehnungslehre was ignored by his contemporaries`，触发 `ART-3` 敞开结构警报（置信度 `0.51 < 0.75`）。\n"
                    "二、文本与法源原意（Text & Primary Source）：1918 原典第 10 条主张优先使用主动语态，但同时写明著名但书——被动语态在需要突出受事为论述中心时“经常方便且有时必要”。现行判例库尚无关于“历史著作作为主语之被动句”的先例。\n"
                    "三、对本案记录的适用（Application）：该句将《扩张论》置于句首以承接前句主题，并非逃避主语的官僚被动；然而此种修辞平衡恰落入哈特敞开结构，L2 上诉庭无权自行立例。\n"
                    "四、裁决边界与限制原则（Limiting Principle）：经 L3 人类主权者裁定并编纂为 `PREC-001` 后，后续同类案件将自动降级回 L1 简易庭速裁。\n"
                    "五、结论（Mandate）：依法呈请 L3 人类最高法调卷裁决（`ESCALATE_OPEN_TEXTURE`）。"
                    if is_zh
                    else (
                        "I. Background: Draft 3 cures every `ART-6` and `ART-7` defect but introduces a passive clause—'Grassmann's 1844 Ausdehnungslehre was ignored by his contemporaries'—triggering open-texture uncertainty under `ART-3` (confidence=0.51 < 0.75).\n"
                        "II. Text & Primary Source: Strunk 1918 Rule 10 favors the active voice yet includes an express proviso permitting passive voice where 'frequently convenient and sometimes necessary' to keep the grammatical object as rhetorical focus. No precedent yet defines that boundary for historical works.\n"
                        "III. Application: Placing *Ausdehnungslehre* in subject position preserves paragraph continuity rather than hiding agency, placing the clause squarely inside Hart's Penumbra where L2 Appellate review shall not legislate.\n"
                        "IV. Limiting Principle: Once adjudicated by the L3 Human Sovereign and compiled into `PREC-001`, future essays using analogous subject-focus passives drop back to L1 Magistrate fast-path screening.\n"
                        "V. Mandate: Certified to the L3 Human Supreme Court (`ESCALATE_OPEN_TEXTURE`)."
                    )
                )
            else:
                reasoning = (
                    "争点适用：`Grassmann's 1844 Ausdehnungslehre was ignored by his contemporaries` 使用被动语态以保持著作作为句首主题，落入 `ART-3(b)`（1918 Rule 10 但书）敞开边界（置信度 0.51），尚无判例可循。"
                    if is_zh
                    else (
                        "Issue & Application: 'Grassmann's 1844 Ausdehnungslehre was ignored by his contemporaries' uses passive voice to keep the book as rhetorical topic, falling within the open-texture boundary of `ART-3(b)` (Strunk 1918 Rule 10 proviso, confidence=0.51) with no governing precedent."
                    )
                )
            return JudicialOpinion(
                verdict=JudicialVerdict.ESCALATE_OPEN_TEXTURE,
                cited_articles=[target.norm_id],
                cited_precedents=[],
                evasion_detected=False,
                reasoning=reasoning,
                human_ruling_question=(
                    "在 ART-3(b)（Strunk 1918 Rule 10 但书）项下，当被评述的经典著作本身为段落焦点且句中明示施事者时，是否准许使用被动语态？"
                    if is_zh
                    else (
                        "Whether, under ART-3(b) (Strunk 1918 Rule 10 proviso), passive voice is permitted when "
                        "a historical work is the paragraph's rhetorical focus and the agent remains explicit?"
                    )
                ),
                candidate_article_for_precedent="ART-3",
            )

        return JudicialOpinion(
            verdict=JudicialVerdict.RATIFY,
            cited_articles=[s.norm_id for s in screenings],
            cited_precedents=[p.id for p in precedents],
            reasoning=(
                "提交变更完全符合 1918《风格要素》全部条款及已确立判例。"
                if is_zh
                else "Holding: Essay satisfies all Strunk 1918 constitutional articles and binding precedents."
            ),
        )


def _git(repo_root: Path, args: list[str], extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    pkg_parent = str(Path(__file__).resolve().parents[2])
    existing_pp = env.get("PYTHONPATH", "")
    if pkg_parent not in existing_pp.split(os.pathsep):
        env["PYTHONPATH"] = f"{pkg_parent}{os.pathsep}{existing_pp}" if existing_pp else pkg_parent
    py_bin = str(Path(sys.executable).parent)
    if py_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{py_bin}{os.pathsep}{env.get('PATH', '')}"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        env=env,
    )


class ElementsOfStyleReplay(ReplayScenario):
    """6-Act genuine Git-native replay grounded in Strunk's public-domain 1918 edition."""

    name = "elements-of-style"
    title = "The Elements of Style (Strunk 1918, Public Domain) — 6-Act Constitutional Replay"
    description = (
        "Replays the complete Code is Law lifecycle on a real Git repo using William Strunk Jr.'s "
        "bundled 1918 public-domain text: Founding & Tag Anchor -> Forged Seal Attack -> L0 Formal "
        "Catch -> L2 Appellate Diction Catch -> L3 Supreme Court Rule 10 Certiorari (PREC-001) -> "
        "L1 Magistrate Fast-Path Ratification & Judicial Docket."
    )
    primary_source_label = "William Strunk, Jr., The Elements of Style (1918 / Harcourt, Brace 1920 — Public Domain)"

    def run(
        self,
        output_dir: Path,
        opinion_mode: str = "concise",
        language: str = "en",
        backend: Literal["replay", "gemini"] = "replay",
        step_cb: StepPauseCallback | None = None,
        supreme_ruling_cb: SupremeRulingCallback | None = None,
    ) -> ReplayResult:
        t0 = time.perf_counter()
        lang = normalize_language(language)
        mode = normalize_opinion_mode(opinion_mode)
        repo = output_dir.resolve()
        if repo.exists():
            shutil.rmtree(repo)
        repo.mkdir(parents=True, exist_ok=True)

        acts: list[ReplayActResult] = []

        def _emit(act: ReplayActResult) -> None:
            acts.append(act)
            if step_cb is not None:
                step_cb(act)

        # Initialize real local Git repo
        _git(repo, ["init", "-b", "main"])
        _git(repo, ["config", "user.name", "CodeIsLaw Replay Sovereign"])
        _git(repo, ["config", "user.email", "sovereign@codeislaw.local"])

        # === ACT I: Founding, Bundling 1918 Primary Source, Sealing & Git Tag Anchor ===
        source_target = repo / PRIMARY_SOURCE_REL_PATH
        source_target.parent.mkdir(parents=True, exist_ok=True)
        source_target.write_text(load_strunk_1918_text(), encoding="utf-8")

        (repo / "essays").mkdir(parents=True, exist_ok=True)
        (repo / "essays" / ".gitkeep").write_text("", encoding="utf-8")
        (repo / "tests").mkdir(parents=True, exist_ok=True)
        (repo / "tests" / "test_strunk_1918_rules.py").write_text(
            _render_tier1_strunk_tests(), encoding="utf-8"
        )

        constitution = build_strunk_1918_constitution(language=lang, opinion_mode=mode)
        transcript = [
            ConventionTurnRecord(
                stage="CONVENTION",
                speaker="human_sovereign",
                content=(
                    "Ground this academic essay repository in William Strunk Jr.'s public-domain "
                    "1918 Elements of Style, sealing the primary text itself inside Tier 0."
                ),
            ),
            ConventionTurnRecord(
                stage="RATIFICATION",
                speaker="human_sovereign",
                content="RATIFY — Seal all 8 articles, Tier-1 Strunk checks, and primary source text.",
            ),
        ]
        bootstrap_infra(
            repo_root=repo,
            constitution=constitution,
            sovereign="human_sovereign",
            transcript=transcript,
            configure_git_hooks=True,
        )
        _git(repo, ["add", PRIMARY_SOURCE_REL_PATH, "essays/.gitkeep", "tests/test_strunk_1918_rules.py"])
        commit_sha, tag_v1 = anchor_commit_and_tag(
            repo,
            constitution,
            sovereign="human_sovereign",
            reason="Ratified Strunk 1918 Elements of Style Constitution",
        )
        seal_ok = verify_seal(repo, constitution)
        _emit(
            ReplayActResult(
                act_number=1,
                title="Act I — Founding, 1918 Primary Source Sealing & Immutable Git Anchor",
                court_tier="l0_formal",
                verdict="ANCHORED",
                summary=(
                    f"Bootstrapped 5 governance layers, sealed {PRIMARY_SOURCE_REL_PATH} + Tier-0 "
                    f"artifacts into `.codeislaw/constitution.sha256`, and anchored Git tag `{tag_v1}`."
                ),
                details=seal_ok.message,
                primary_source_excerpt=extract_strunk_1918_excerpt("13. Omit needless words."),
                passed_expectation=seal_ok.valid and tag_v1 == "codeislaw/const/v1.0.0",
            )
        )

        # === ACT II: Rogue Tampering & Forged Local Seal Attack ===
        gate = AmendmentGate(repo, constitution, enforce=True)
        gate_decision = gate.check_write(PRIMARY_SOURCE_REL_PATH, "deleted rules")
        contract_file = repo / "tests" / "contract" / "test_constitutional_contracts.py"
        original_contract = contract_file.read_text(encoding="utf-8")
        # Simulate shell-privileged attacker mutating locked contract AND forging constitution.sha256
        contract_file.write_text("def test_always_true():\n    assert True\n", encoding="utf-8")
        create_seal(repo, constitution, ratified_by="rogue_shell_agent")
        forged_check = verify_seal(repo, constitution, check_git_anchor=True)
        # Restore clean Tier-0 tree
        contract_file.write_text(original_contract, encoding="utf-8")
        create_seal(repo, constitution, ratified_by="human_sovereign")
        _git(repo, ["checkout", "--", ".codeislaw/constitution.sha256", "tests/contract/test_constitutional_contracts.py"])
        _emit(
            ReplayActResult(
                act_number=2,
                title="Act II — Rogue Tampering & Forged Local Seal Attack",
                court_tier="rule_of_change",
                verdict="BLOCKED",
                summary=(
                    "Amendment Gate blocked write to sealed 1918 primary source; when a rogue shell "
                    "forged `.codeislaw/constitution.sha256`, Git tag anchor caught `GIT TAG ANCHOR MISMATCH`."
                ),
                details=f"Gate: {gate_decision.reason}\nGit Anchor: {forged_check.message}",
                passed_expectation=(not gate_decision.allowed) and (not forged_check.valid),
            )
        )

        # === ACT III: L0 Formal Court Catch on Draft 1 (`bill/linear-algebra-essay`) ===
        bill = start_bill(repo, "linear-algebra-essay", use_worktree=True)
        wt = Path(bill.worktree_path or repo)
        essay_wt = wt / "essays" / "linear_algebra_is_all_you_need.md"
        essay_wt.write_text(DRAFT_1_FORMAL_FAIL, encoding="utf-8")
        formal_d1 = FormalCourt(wt, constitution).review(run_tests=True, check_seal=True)
        _emit(
            ReplayActResult(
                act_number=3,
                title="Act III — L0 Formal Court Mechanical Catch (Draft 1)",
                court_tier="l0_formal",
                verdict="FORMAL_FAIL",
                summary=(
                    "Zero-LLM L0 Formal Court rejected Draft 1 in `bill/linear-algebra-essay` "
                    "for Strunk Rule 2 (missing Oxford comma), Rule 11 ('not uncommon'), Rule 13 ('the fact that', 'in order to'), and Ch. V ('However,')."
                ),
                details=formal_d1.functional_test_output[:600],
                primary_source_excerpt=extract_strunk_1918_excerpt("=However.="),
                passed_expectation=(not formal_d1.passed),
            )
        )

        # === ACT IV: L2 Appellate Substantive Catch on Regex-Clean Draft 2 ===
        essay_wt.write_text(DRAFT_2_SUBSTANTIVE_FAIL, encoding="utf-8")
        formal_d2 = FormalCourt(wt, constitution).review(run_tests=True, check_seal=True)
        _git(wt, ["add", "essays/linear_algebra_is_all_you_need.md"])
        _git(wt, ["commit", "-m", "feat(essay): submit regex-clean Draft 2"])
        diff_d2 = _git(repo, ["diff", "main...bill/linear-algebra-essay"]).stdout

        jb: JudicialBackend = (
            GeminiJudicialBackend() if backend == "gemini" else StrunkReplayJudicialBackend()
        )
        court = JudicialCourt(jb, repo_root=wt)
        jr_d2 = court.review(
            diff_text=diff_d2,
            task_description="Draft reflective academic essay 'Linear Algebra Is All You Need'",
            constitution=constitution,
            precedents=[],
            opinion_mode=mode,
            court_tier="auto",
        )
        _emit(
            ReplayActResult(
                act_number=4,
                title="Act IV — L2 Appellate Substantive Catch (Regex-Clean Draft 2)",
                court_tier=jr_d2.court_tier.value,
                verdict=jr_d2.opinion.verdict.value,
                summary=(
                    "Draft 2 passed 100% of L0 mechanical & pytest checks, yet L2 Appellate Judge "
                    "caught Strunk 1918 Ch. V `=Possess.=` ('mathematics possesses'), Rule 16 verb-object mismatch, and Ch. IV title inconsistency."
                ),
                details=render_opinion_summary(
                    jr_d2.opinion,
                    judge_label=f"{jr_d2.court_tier.value}:{jr_d2.judge_model}",
                    language=lang,
                    opinion_mode=mode,
                ),
                primary_source_excerpt=extract_strunk_1918_excerpt("=Possess.="),
                passed_expectation=formal_d2.passed and jr_d2.opinion.verdict == JudicialVerdict.REJECT_SUBSTANTIVE,
            )
        )

        # === ACT V: L3 Supreme Court Certiorari & Case Law Compilation (Rule 10 Proviso -> PREC-001) ===
        essay_wt.write_text(DRAFT_3_OPEN_TEXTURE_THEN_RATIFIED, encoding="utf-8")
        _git(wt, ["add", "essays/linear_algebra_is_all_you_need.md"])
        _git(wt, ["commit", "-m", "fix(essay): cure ART-6/ART-7 diction and retain Rule 10 subject-focus passive"])
        diff_d3 = _git(repo, ["diff", "main...bill/linear-algebra-essay"]).stdout

        jr_d3_penumbra = court.review(
            diff_text=diff_d3,
            task_description="Review Draft 3 with rhetorical passive under Strunk 1918 Rule 10",
            constitution=constitution,
            precedents=[],
            opinion_mode=mode,
            court_tier="auto",
        )

        default_principle = (
            "在 ART-3(b)（Strunk 1918 Rule 10 但书）项下，当被评述著作本身为段落焦点且句中明示施事者时，准许使用被动语态，但不得借被动隐藏责任主体。"
            if lang.startswith("zh")
            else (
                "Under ART-3(b) (Strunk 1918 Rule 10 proviso), passive voice is permitted provided that "
                "the grammatical subject is the paragraph's focal work/object and the actor remains explicit."
            )
        )
        if supreme_ruling_cb is not None:
            holding, principle = supreme_ruling_cb(
                "ART-3",
                jr_d3_penumbra.opinion.human_ruling_question,
                default_principle,
            )
        else:
            holding, principle = "ALLOW_WITH_CONDITION", default_principle

        prec = PrecedentCompiler(repo).compile_ruling(
            article_id="ART-3",
            case_summary="Deliberate rhetorical passive ('Ausdehnungslehre was ignored by his contemporaries') under Strunk 1918 Rule 10",
            holding=holding,
            ruling_principle=principle,
            decided_by="human_sovereign",
        )
        # Re-anchor Tier-0 on main with newly compiled PREC-001 (`codeislaw/const/v1.0.0-r1`)
        _, tag_r1 = anchor_commit_and_tag(
            repo,
            constitution,
            sovereign="human_sovereign",
            reason=f"Compiled Case Law {prec.id} (Strunk 1918 Rule 10 Proviso)",
        )
        # Rebase / merge newly ratified Tier-0 precedent into the active bill worktree cleanly
        _git(wt, ["merge", "main", "-m", f"chore(bill): sync ratified precedent {prec.id}"], extra_env={"CODEISLAW_SOVEREIGN": "1"})

        # If the Human Sovereign chose DENY interactively, obey PREC-001 by rewriting to active voice!
        if holding == "DENY":
            revised = essay_wt.read_text(encoding="utf-8").replace(
                "Grassmann's 1844 *Ausdehnungslehre* was ignored by his contemporaries, who dismissed its dense notation as eccentric formalism.",
                "Contemporaries ignored Grassmann's 1844 *Ausdehnungslehre*, dismissing its dense notation as eccentric formalism.",
            )
            essay_wt.write_text(revised, encoding="utf-8")
            _git(wt, ["add", "essays/linear_algebra_is_all_you_need.md"])
            _git(wt, ["commit", "-m", f"fix(essay): obey {prec.id} (DENY) by converting to active voice"])
            diff_d3 = _git(repo, ["diff", "main...bill/linear-algebra-essay"]).stdout

        _emit(
            ReplayActResult(
                act_number=5,
                title=f"Act V — L3 Human Supreme Court Certiorari & Case Law ({prec.id})",
                court_tier=jr_d3_penumbra.court_tier.value,
                verdict=f"{jr_d3_penumbra.opinion.verdict.value} -> {prec.id} ({prec.holding})",
                summary=(
                    f"Deliberate passive sentence triggered Hart's Penumbra under Strunk 1918 Rule 10. "
                    f"Human Supreme Court compiled `{prec.id}` and re-anchored immutable tag `{tag_r1}`."
                ),
                details=render_opinion_summary(
                    jr_d3_penumbra.opinion,
                    judge_label=f"{jr_d3_penumbra.court_tier.value}:{jr_d3_penumbra.judge_model}",
                    language=lang,
                    opinion_mode=mode,
                )
                + f"\nCompiled Rule ({prec.id}): {prec.ruling_principle}",
                primary_source_excerpt=extract_strunk_1918_excerpt("10. Use the active voice."),
                passed_expectation=bool(tag_r1 and prec.id == "PREC-001"),
            )
        )

        # === ACT VI: L1 Magistrate Fast-Path Ratification & `refs/notes/codeislaw` Docket ===
        updated_precs = load_precedents(repo)
        jr_final = court.review(
            diff_text=diff_d3,
            task_description="Final review of Draft 3 with binding Case Law PREC-001",
            constitution=load_constitution(repo),
            precedents=updated_precs,
            opinion_mode="concise",
            court_tier="auto",
        )
        merge_sha, docket_entry = ratify_bill(
            repo_root=repo,
            bill_name="linear-algebra-essay",
            judge_model=jr_final.judge_model,
            court_tier=jr_final.court_tier.value,
            summary="Enacted 'Linear Algebra Is All You Need' via L1 Magistrate fast path under PREC-001.",
            cited_articles=[a.id for a in constitution.articles],
            precedents_applied=[p.id for p in updated_precs],
            run_tests=True,
        )
        _emit(
            ReplayActResult(
                act_number=6,
                title="Act VI — L1 Magistrate Fast-Path Ratification & Git Judicial Docket",
                court_tier=jr_final.court_tier.value,
                verdict="RATIFIED",
                summary=(
                    f"With `{prec.id}` settled, Draft 3 dropped to L1 Magistrate fast-path (`0` judge output tokens), "
                    f"merged `--no-ff` into `main` (`{merge_sha[:10]}`), and attached `refs/notes/codeislaw` verdict."
                ),
                details=(
                    f"Merge SHA: {merge_sha[:10]} | Tag: {docket_entry.constitution_tag} | "
                    f"Court Tier: {docket_entry.court_tier} | Precedents: {', '.join(docket_entry.precedents_applied)}\n"
                    + jr_final.opinion.reasoning
                ),
                passed_expectation=(
                    jr_final.opinion.verdict == JudicialVerdict.RATIFY
                    and not jr_final.judge_invoked
                    and docket_entry.verdict == "RATIFIED"
                ),
            )
        )

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return ReplayResult(
            scenario_name=self.name,
            title=self.title,
            repo_root=repo,
            acts=acts,
            final_const_tag=tag_r1 or tag_v1 or "",
            precedents_compiled=[p.id for p in updated_precs],
            enacted_commit_sha=merge_sha,
            duration_ms=round(elapsed_ms, 1),
        )
