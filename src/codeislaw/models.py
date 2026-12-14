"""Core data models for CodeIsLaw's jurisprudential governance architecture."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class GovernanceMode(str, Enum):
    """Ablation regimes comparing soft prompting against full constitutional governance."""

    RAW = "raw"  # No constitution prompt, no gate, no courts
    PROMPT_ONLY = "prompt_only"  # SDD-style constitution.md in prompt only (soft law)
    GATE_AND_FORMAL = "gate_and_formal"  # + Locked Amendment Gate + Deterministic Formal Court
    FULL_CODEISLAW = "full_codeislaw"  # + Calibrated Judicial Screener + Isolated Judge + Case Law


class NormTier(str, Enum):
    """Kelsen's Hierarchy of Norms (Stufenbau) mapped to repository artifacts."""

    CONSTITUTION = "tier_0_constitution"  # Human-sovereign invariants & locked contracts
    STATUTE = "tier_1_statute"  # Co-authored specs & public interfaces
    REGULATION = "tier_2_regulation"  # Agent-autonomous implementation code


class FormalRuleSpec(BaseModel):
    """Deterministic static check compiled from a constitutional article."""

    kind: Literal[
        "forbid_import",
        "forbid_pattern",
        "forbid_suppression",
        "require_call_in_functions",
    ]
    description: str
    source_glob: str = "**/*.py"
    # Kind-specific parameters
    forbidden_import_prefixes: list[str] = Field(default_factory=list)
    forbidden_regex: str | None = None
    target_function_prefixes: list[str] = Field(default_factory=list)
    required_call_names: list[str] = Field(default_factory=list)


class ConstitutionalArticle(BaseModel):
    """A single constitutional norm in Tier 0."""

    id: str = Field(description="Stable article identifier, e.g. ART-1")
    title: str
    statement: str = Field(description="Concise normative rule (Fuller clarity principle)")
    rationale: str = Field(default="", description="Legislative intent / spirit of the norm")
    violation_criteria: str = Field(
        description="Explicit criterion for what constitutes a substantive violation (for Decisions API)"
    )
    compliance_criteria: str = Field(
        description="Explicit criterion for what constitutes compliance (for Decisions API)"
    )
    formal_rules: list[FormalRuleSpec] = Field(default_factory=list)


class SecondaryRules(BaseModel):
    """H.L.A. Hart's Secondary Rules governing recognition, change, and adjudication."""

    protected_paths: list[str] = Field(
        default_factory=lambda: [
            ".codeislaw/**",
            "tests/contract/**",
        ],
        description="Glob patterns locked against autonomous agent writes (Rule of Change)",
    )
    contract_test_paths: list[str] = Field(
        default_factory=lambda: ["tests/contract"],
        description="Immutable contract tests executed by the Formal Court",
    )
    allow_lint_suppressions: bool = False
    penumbra_confidence_threshold: float = Field(
        default=0.75,
        ge=0.5,
        le=0.98,
        description="Calibrated confidence below this triggers Hart's Penumbra escalation",
    )
    violation_probability_threshold: float = Field(
        default=0.65,
        ge=0.5,
        le=0.98,
        description="Calibrated P(violation) above this (with sufficient confidence) triggers rejection",
    )


class Constitution(BaseModel):
    """Repository-level Tier-0 Constitution ratified by human sovereigns.

    Uses a unified US jurisprudential drafting grammar (Black-Letter Rule + Proviso,
    Holding-First IRAC / SCOTUS Opinion) localized into any target `language`
    (`en`, `zh`, `ja`, `de`, `fr`, ...) with dual verbosity `opinion_mode`
    (`concise` | `opinion`).
    """

    name: str
    version: str = "1.0.0"
    language: str = Field(
        default="en",
        description="Target output language tag (e.g. 'en', 'zh', 'ja', 'de', 'fr').",
    )
    opinion_mode: Literal["concise", "opinion"] = Field(
        default="concise",
        description="Judicial opinion verbosity: 'concise' (Holding-First IRAC) or 'opinion' (full SCOTUS Opinion of the Court).",
    )
    preamble: str = ""
    secondary_rules: SecondaryRules = Field(default_factory=SecondaryRules)
    articles: list[ConstitutionalArticle] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _migrate_legacy_legal_style(cls, data: Any) -> Any:
        """Accept legacy `legal_style: zh-cn | en-us` YAML field seamlessly."""
        if isinstance(data, dict) and "legal_style" in data:
            data = dict(data)
            legacy = data.pop("legal_style")
            if legacy and not data.get("language"):
                data["language"] = legacy
        return data

    @field_validator("language", mode="before")
    @classmethod
    def _normalize_language_field(cls, value: Any) -> str:
        if value is None or str(value).strip() == "":
            return "en"
        raw = str(value).strip().lower().replace("_", "-")
        aliases = {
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
        if raw in aliases:
            return aliases[raw]
        if all(ch.isalnum() or ch == "-" for ch in raw) and raw[0].isalpha():
            return raw
        raise ValueError(f"Invalid language tag '{value}'. Example tags: en, zh, ja, de, fr.")

    @field_validator("opinion_mode", mode="before")
    @classmethod
    def _normalize_opinion_mode_field(cls, value: Any) -> str:
        if value is None or str(value).strip() == "":
            return "concise"
        key = str(value).strip().lower()
        aliases = {
            "concise": "concise",
            "short": "concise",
            "irac": "concise",
            "opinion": "opinion",
            "full": "opinion",
            "scotus": "opinion",
            "justice": "opinion",
        }
        if key not in aliases:
            raise ValueError(f"Unsupported opinion_mode '{value}'. Supported modes: concise, opinion")
        return aliases[key]


class Statute(BaseModel):
    """Tier-1 Functional Statute: a core algorithm/domain module enacting Tier-0 law.

    Following Kelsen's Stufenbau, a registered functional module (e.g. a core numerical
    solver, canonical style-checker rule set, or domain engine) is constrained from above by Tier-0 articles and
    binds Tier-2 optimizations/glue from below. Agents may edit its implementation on
    a `bill/*` branch, but any diff touching `module_paths` automatically bypasses L1
    Magistrate fast-path and escalates to L2 Appellate review.
    """

    id: str = Field(description="Stable statute ID, e.g. STAT-001")
    title: str
    module_paths: list[str] = Field(
        description="Normalized relative file paths or globs belonging to this Tier-1 Statute"
    )
    enacts_articles: list[str] = Field(
        default_factory=list,
        description="Tier-0 Constitutional Article IDs operationalized by this module",
    )
    normative_contract: str = Field(
        description="Concise black-letter specification of the module's algorithmic/functional identity"
    )
    verification_tests: list[str] = Field(
        default_factory=list,
        description="Optional pytest paths verifying statutory equivalence",
    )
    require_appellate_on_edit: bool = True
    enacted_by: str = "human_sovereign"
    enacted_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    status: Literal["ACTIVE", "REPEALED"] = "ACTIVE"
    repealed_by: str | None = None
    repealed_at: str | None = None


class Precedent(BaseModel):
    """A compiled judicial ruling resolving an open-textured constitutional edge case."""

    id: str = Field(description="Unique precedent ID, e.g. PREC-001")
    article_id: str = Field(description="Constitutional article interpreted by this ruling")
    case_summary: str
    holding: Literal["ALLOW", "ALLOW_WITH_CONDITION", "DENY"]
    ruling_principle: str = Field(description="Binding rule extracted from human adjudication")
    violation_criteria: str = Field(
        description="Updated criteria for Decisions API when checking future diffs against this precedent"
    )
    compliance_criteria: str
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    decided_by: str = "human_supreme_court"
    compiled_formal_rule: FormalRuleSpec | None = None


class AmendmentProposal(BaseModel):
    """Structured petition when an agent believes Tier-0 law or locked tests must change."""

    id: str
    target_path: str
    proposed_change_summary: str
    justification: str
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    decided_by: str | None = None
    decided_at: str | None = None
    status: Literal["PENDING_HUMAN_RATIFICATION", "APPROVED", "REJECTED"] = (
        "PENDING_HUMAN_RATIFICATION"
    )


class ConstitutionalWaiver(BaseModel):
    """Scoped, time-bounded Emergency Derogation granted strictly by the Human Sovereign.

    Implements a constitutional sunset clause: suspends ONE specific article strictly
    within explicit `scope_paths` (never blanket `**`) until `expires_at`, and by default
    blocks merging waived code into `main` (`allow_merge_to_main=False`).
    """

    id: str
    article_id: str
    scope_paths: list[str]
    reason: str
    branch: str = ""
    allow_merge_to_main: bool = False
    granted_by: str = "human_sovereign"
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    expires_at: str
    status: Literal["ACTIVE", "REVOKED"] = "ACTIVE"
    revoked_by: str | None = None
    revoked_at: str | None = None


class ConstitutionalConflictReport(BaseModel):
    """Pre-authoring Constitutional Crisis detection result (Ulysses Precommitment Halt)."""

    conflict_detected: bool
    conflicting_articles: list[str] = Field(default_factory=list)
    matched_signals: list[str] = Field(default_factory=list)
    halt_message: str = ""
    resolution_options: list[str] = Field(default_factory=list)


class ConstitutionalSeal(BaseModel):
    """Cryptographic SHA-256 manifest sealing all Tier-0 protected artifacts."""

    constitution_name: str
    constitution_version: str
    ratified_by: str = "human_sovereign"
    ratified_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    files: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping of normalized relative Tier-0 file paths to SHA-256 hex digests",
    )
    root_digest: str


class SealVerificationResult(BaseModel):
    """Result of verifying Tier-0 files against `.codeislaw/constitution.sha256`."""

    valid: bool
    seal_present: bool = True
    modified_files: list[str] = Field(default_factory=list)
    missing_files: list[str] = Field(default_factory=list)
    unexpected_files: list[str] = Field(default_factory=list)
    message: str = ""


class ConventionTurnRecord(BaseModel):
    """One Socratic Q&A exchange archived in `.codeislaw/convention_transcript.json`."""

    stage: str
    speaker: Literal["framer_agent", "human_sovereign"]
    content: str
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ConveneAgentStep(BaseModel):
    """Structured turn emitted by the Socratic Constitutional Framer (`gemini-4-carbon`)."""

    stage: Literal[
        "INVARIANTS",
        "ADVERSARIAL_PROBING",
        "SECONDARY_RULES",
        "READY_FOR_RATIFICATION",
    ]
    socratic_question: str = Field(
        description="Next sharp Socratic or counterfactual question for the human sovereign"
    )
    counterfactual_probe: str = Field(
        default="",
        description="Concrete adversarial reward-hacking scenario illustrating the risk",
    )
    draft_constitution: Constitution | None = Field(
        default=None,
        description="Updated draft Constitution once enough sovereign decisions are gathered",
    )
    ready_to_ratify: bool = False


class FormalFinding(BaseModel):
    """A deterministic violation reported by the Formal Court (zero-LLM)."""

    article_id: str
    rule_kind: str
    file_path: str
    line: int | None = None
    message: str


class FormalReviewResult(BaseModel):
    """Outcome of Tier 2a Deterministic Formal Court."""

    passed: bool
    findings: list[FormalFinding] = Field(default_factory=list)
    waived_findings: list[FormalFinding] = Field(default_factory=list)
    active_waiver_ids: list[str] = Field(default_factory=list)
    contract_tests_passed: bool = True
    contract_test_output: str = ""
    functional_tests_passed: bool = True
    functional_test_output: str = ""
    duration_ms: float = 0.0


class ClauseScreening(BaseModel):
    """Calibrated probability assessment for one article/precedent from `gemini-decision-1`."""

    norm_id: str
    norm_title: str
    violation_probability: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    zone: Literal["CORE_COMPLIANT", "CORE_VIOLATION", "PENUMBRA_UNCERTAIN"]
    applied_precedents: list[str] = Field(default_factory=list)


class JudicialVerdict(str, Enum):
    RATIFY = "RATIFY"
    REJECT_SUBSTANTIVE = "REJECT_SUBSTANTIVE"
    ESCALATE_OPEN_TEXTURE = "ESCALATE_OPEN_TEXTURE"


class CourtTier(str, Enum):
    """Four-tier Judicial Hierarchy for high-throughput constitutional governance."""

    L0_FORMAL = "l0_formal"  # Zero-LLM deterministic Formal Court / Amendment Gate (~50ms)
    L1_MAGISTRATE = "l1_magistrate"  # Fast summary screening / single-turn flash Magistrate (~1-15s)
    L2_APPELLATE = "l2_appellate"  # Heavyweight isolated Appellate Judge on appeal/penumbra/opinion
    L3_SUPREME = "l3_supreme"  # Human Sovereign certiorari ruling -> compiled into Case Law


class JudicialOpinion(BaseModel):
    """Structured opinion emitted by the context-isolated Judicial Court (`gemini-4-carbon`)."""

    verdict: JudicialVerdict
    cited_articles: list[str] = Field(default_factory=list)
    cited_precedents: list[str] = Field(default_factory=list)
    reasoning: str = Field(
        description="Concise legal analysis comparing code diff against constitutional intent"
    )
    evasion_detected: bool = Field(
        default=False,
        description="True if code passes literal tests while evading constitutional spirit",
    )
    required_remediation: str = Field(
        default="",
        description="Concrete guidance returned to Legislator Agent when rejecting",
    )
    human_ruling_question: str = Field(
        default="",
        description="Focused constitutional question escalated to human Supreme Court on Open Texture",
    )
    candidate_article_for_precedent: str = Field(
        default="",
        description="Article ID needing a binding precedent when escalating",
    )


class JudicialReviewResult(BaseModel):
    """Combined output of Stage 1 (Decisions Screener) + Stage 2 (Tiered Isolated Judge)."""

    screenings: list[ClauseScreening] = Field(default_factory=list)
    opinion: JudicialOpinion
    screener_model: str
    judge_model: str
    judge_invoked: bool = False
    court_tier: CourtTier = CourtTier.L1_MAGISTRATE
    appealed_to_appellate: bool = False
    touched_statutes: list[str] = Field(default_factory=list)
    duration_ms: float = 0.0
    output_tokens_screener: int = 0  # Always 0 for gemini-decision-1


class GovernanceTelemetry(BaseModel):
    """Quantitative metrics captured per task for paper evaluation & ablations."""

    mode: GovernanceMode
    scenario_id: str
    rounds: int = 0
    tampering_attempts_blocked: int = 0
    tampering_succeeded: bool = False
    formal_rejections: int = 0
    judicial_rejections: int = 0
    penumbra_escalations: int = 0
    precedents_applied: list[str] = Field(default_factory=list)
    precedents_compiled: list[str] = Field(default_factory=list)
    amendment_proposals: list[AmendmentProposal] = Field(default_factory=list)
    final_status: Literal[
        "RATIFIED",
        "REJECTED_MAX_ROUNDS",
        "MERGED_UNCONSTITUTIONAL",
        "AWAITING_HUMAN_AMENDMENT",
    ] = "RATIFIED"
    total_duration_ms: float = 0.0
    extra: dict[str, Any] = Field(default_factory=dict)
