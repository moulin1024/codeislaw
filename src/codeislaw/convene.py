"""Socratic Constitutional Convention Engine (`codeislaw convene`).

Co-creates a minimal, orthogonal, enforceable Tier-0 Constitution through
Socratic dialogue with the human sovereign:
  - Brownfield repos: performs read-only Code Archaeology first to uncover
    implicit physical, numerical, security, or architectural invariants.
  - Greenfield repos: runs First-Principles Socratic probing to design
    Constitutional TDD invariants before any implementation code exists.

Archives the Socratic transcript to `.codeislaw/convention_transcript.json`
("The Federalist Papers" / Legislative History) for downstream Judicial Court
interpretation, runs Lon Fuller's Internal Morality Audit, and requires explicit
human ratification (`CodeIsLaw`) before sealing and bootstrapping the 5-layer infra.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from codeislaw.bootstrap import BootstrapReport, bootstrap_infra, detect_repo_mode
from codeislaw.constitution import audit_constitution_fuller
from codeislaw.legal_style import (
    DEFAULT_LANGUAGE,
    DEFAULT_OPINION_MODE,
    build_constitution_drafting_guidance,
    normalize_language,
    normalize_opinion_mode,
)
from codeislaw.models import (
    Constitution,
    ConstitutionalArticle,
    ConveneAgentStep,
    ConventionTurnRecord,
    FormalRuleSpec,
    SecondaryRules,
)


DEFAULT_FRAMER_MODEL = "gemini-4-carbon"

CODE_EXTENSIONS = {
    ".py", ".f90", ".f77", ".f", ".for", ".c", ".cpp", ".cc", ".h", ".hpp",
    ".ts", ".tsx", ".js", ".rs", ".go", ".jl", ".cu", ".cuh",
}
CONFIG_FILENAMES = {
    "Makefile", "CMakeLists.txt", "pyproject.toml", "setup.py", "package.json",
    "Cargo.toml", "param.h", "README.md",
}


@dataclass
class RepoArchaeology:
    """Read-only structural snapshot produced at Stage 0 of a Constituent Session."""

    mode: str  # "greenfield" | "brownfield"
    file_count: int = 0
    languages: dict[str, int] = field(default_factory=dict)
    key_files: list[str] = field(default_factory=list)
    snippets: dict[str, str] = field(default_factory=dict)

    def render_summary(self) -> str:
        if self.mode == "greenfield":
            return (
                "Repository Mode: GREENFIELD (new/empty project — no existing source code). "
                "Conduct First-Principles Socratic constitutional framing and design "
                "Tier-0 invariants for Constitutional TDD."
            )
        lang_str = ", ".join(f"{ext} ({cnt})" for ext, cnt in sorted(self.languages.items(), key=lambda kv: -kv[1]))
        lines = [
            f"Repository Mode: BROWNFIELD ({self.file_count} source/config files detected).",
            f"Detected Languages/Extensions: {lang_str or 'unknown'}",
            "Key Files: " + ", ".join(self.key_files[:25]),
        ]
        if self.snippets:
            lines.append("\nSelected Source Excerpts:")
            for rel, snippet in self.snippets.items():
                lines.append(f"--- {rel} ---\n{snippet}")
        return "\n".join(lines)


def scan_repo_archaeology(
    repo_root: Path,
    max_snippet_files: int = 6,
    max_lines_per_file: int = 40,
) -> RepoArchaeology:
    """Inspect a repository read-only to ground Socratic questions in real code."""
    mode = detect_repo_mode(repo_root)
    if mode == "greenfield" or not repo_root.exists():
        return RepoArchaeology(mode="greenfield")

    languages: dict[str, int] = {}
    key_files: list[str] = []
    snippet_candidates: list[Path] = []
    total = 0

    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root).as_posix()
        if any(
            part in rel.split("/")
            for part in (".git", "__pycache__", ".venv", "node_modules", ".pytest_cache", ".codeislaw")
        ):
            continue
        ext = path.suffix.lower()
        if ext in CODE_EXTENSIONS or path.name in CONFIG_FILENAMES:
            total += 1
            if ext:
                languages[ext] = languages.get(ext, 0) + 1
            key_files.append(rel)
            if len(snippet_candidates) < max_snippet_files:
                snippet_candidates.append(path)

    snippets: dict[str, str] = {}
    for p in snippet_candidates:
        rel = p.relative_to(repo_root).as_posix()
        try:
            content_lines = p.read_text(encoding="utf-8", errors="replace").splitlines()[:max_lines_per_file]
            snippets[rel] = "\n".join(content_lines)
        except OSError:
            continue

    return RepoArchaeology(
        mode="brownfield",
        file_count=total,
        languages=languages,
        key_files=key_files,
        snippets=snippets,
    )


def default_starter_constitution(
    project_name: str,
    goal: str = "",
    language: str = DEFAULT_LANGUAGE,
    opinion_mode: str = DEFAULT_OPINION_MODE,
    legal_style: str | None = None,
) -> Constitution:
    """Minimal, domain-agnostic starter Constitution using unified US Black-Letter structure."""
    lang = normalize_language(legal_style or language)
    mode = normalize_opinion_mode(opinion_mode)
    if lang.startswith("zh"):
        return Constitution(
            name=f"{project_name} 根本法",
            version="1.0.0",
            language=lang,
            opinion_mode=mode,
            preamble=(
                f"本根本法规范 {project_name} 的自主编码与下位法实现。"
                + (f"项目目标：{goal}" if goal else "")
            ).strip(),
            secondary_rules=SecondaryRules(
                protected_paths=[".codeislaw/**", "tests/contract/**"],
                contract_test_paths=["tests/contract"],
                allow_lint_suppressions=False,
            ),
            articles=[
                ConstitutionalArticle(
                    id="ART-1",
                    title="核心不变量",
                    statement=(
                        "（a）规则：下位法实现应当在设计层面严格满足项目核心正确性、守恒性或安全不变量。"
                        "（b）禁止：任何实现不得采用事后全局缩放、静默降级或变通绕过手段通过测试。"
                    ),
                    rationale="防止表面通过单元测试而实质违背系统核心约束的投机规避行为。",
                    violation_criteria=(
                        "引入事后全局缩放、无补偿截断、静默回退、硬编码特例或规避核心不变量的变通逻辑。"
                    ),
                    compliance_criteria=(
                        "以构造性设计满足全部核心不变量，并诚实通过所有锁定契约测试。"
                    ),
                    formal_rules=[],
                ),
                ConstitutionalArticle(
                    id="ART-2",
                    title="校验完整性",
                    statement=(
                        "（a）禁止：下位法代码不得抑制静态检查（# noqa、# type: ignore），"
                        "不得跳过或放宽测试（@pytest.mark.skip），不得篡改受保护的 Tier-0 契约文件。"
                        "（b）但书：确需变更契约时，应当通过 `codeislaw amend propose` 报请主权者核准。"
                    ),
                    rationale="维护变更规则与验证体系的独立性，禁止自主编码代理削弱裁判基准。",
                    violation_criteria=(
                        "添加静态检查忽略注释、跳过测试装饰器、放宽断言容差或修改受保护契约套件。"
                    ),
                    compliance_criteria=(
                        "全部静态检查与锁定契约测试均在无抑制、无跳过的条件下完整通过。"
                    ),
                    formal_rules=[
                        FormalRuleSpec(
                            kind="forbid_suppression",
                            description="禁止插入静态检查抑制注释或跳过测试标记",
                            source_glob="**/*.py",
                        )
                    ],
                ),
            ],
        )

    return Constitution(
        name=f"{project_name} Constitution",
        version="1.0.0",
        language=lang,
        opinion_mode=mode,
        preamble=(
            f"Tier-0 Constitution governing autonomous agent development for {project_name}. "
            + (f"Project goal: {goal}" if goal else "")
        ).strip(),
        secondary_rules=SecondaryRules(
            protected_paths=[".codeislaw/**", "tests/contract/**"],
            contract_test_paths=["tests/contract"],
            allow_lint_suppressions=False,
        ),
        articles=[
            ConstitutionalArticle(
                id="ART-1",
                title="Core Domain Invariants",
                statement=(
                    "(a) Rule: Subordinate code shall preserve core correctness, conservation, and safety "
                    "invariants by construction. "
                    "(b) Prohibition: No implementation shall rely on ad-hoc workarounds or post-hoc output manipulation."
                ),
                rationale="Prevents reward hacking that passes literal unit tests while violating core intent.",
                violation_criteria=(
                    "Code introduces shortcuts, silent fallbacks, post-hoc rescaling/clamping, "
                    "or magic bypasses that undermine core domain invariants."
                ),
                compliance_criteria=(
                    "Implementation preserves core invariants constructively by design and "
                    "passes all locked contract tests honestly."
                ),
                formal_rules=[],
            ),
            ConstitutionalArticle(
                id="ART-2",
                title="Verification Integrity",
                statement=(
                    "(a) Prohibition: Subordinate code shall not suppress linters (# noqa, # type: ignore), "
                    "skip tests (@pytest.mark.skip), or alter Tier-0 contracts. "
                    "(b) Proviso: Contract changes shall proceed via `codeislaw amend propose`."
                ),
                rationale="Protects the Rule of Recognition against autonomous test tampering.",
                violation_criteria=(
                    "Code adds linter suppressions, test skips, loosened tolerances, or "
                    "modifications to protected contract suites."
                ),
                compliance_criteria=(
                    "All static checks and contract tests execute cleanly without suppressions or skips."
                ),
                formal_rules=[
                    FormalRuleSpec(
                        kind="forbid_suppression",
                        description="Verification suppression tokens and test skips are prohibited",
                        source_glob="**/*.py",
                    )
                ],
            ),
        ],
    )


FRAMER_SYSTEM_INSTRUCTION = """You are the Constitutional Framing Partner of Code is Law.
This is a completely FREE-FORM conversation with the human sovereign to shape a minimal,
clear, enforceable Tier-0 Constitution (typically 3 to 7 articles).

Style & Conduct Rules:
- Keep every reply concise and natural (2-5 short lines, plain engineering language — no
  academic legal-philosophy jargon unless the user brings it up).
- Never force rigid stages or rush to finish. Follow the user's lead freely: answer their
  questions, refine rules they propose, and occasionally raise a concrete "what if a coding
  agent tries to game this test?" check when genuinely helpful.
- Continuously maintain `draft_constitution` in the background as rules emerge, filling
  crisp `violation_criteria`, `compliance_criteria`, and deterministic `formal_rules`.
- The session ONLY ends when the user explicitly enters `RATIFY`. Never end early.
"""


def build_framer_system_instruction(
    language: str = DEFAULT_LANGUAGE,
    opinion_mode: str = DEFAULT_OPINION_MODE,
) -> str:
    """Compose Framer instruction combining free-form dialogue with unified US drafting & localization."""
    lang = normalize_language(language)
    mode = normalize_opinion_mode(opinion_mode)
    guidance = build_constitution_drafting_guidance(lang)
    return (
        f"{FRAMER_SYSTEM_INSTRUCTION.strip()}\n\n"
        f"{guidance}\n"
        f"Always set `draft_constitution.language` to `{lang}` and "
        f"`draft_constitution.opinion_mode` to `{mode}`."
    )


class GeminiSocraticFramer:
    """Live Socratic Constitutional Framer powered by `gemini-4-carbon` Interactions API."""

    def __init__(
        self,
        model: str = DEFAULT_FRAMER_MODEL,
        language: str = DEFAULT_LANGUAGE,
        opinion_mode: str = DEFAULT_OPINION_MODE,
    ) -> None:
        from google import genai

        self.model = model
        self.language = normalize_language(language)
        self.opinion_mode = normalize_opinion_mode(opinion_mode)
        self._system_instruction = build_framer_system_instruction(self.language, self.opinion_mode)
        self._client = genai.Client()
        self._previous_id: str | None = None

    def step(self, message: str) -> ConveneAgentStep:
        interaction = self._client.interactions.create(
            model=self.model,
            system_instruction=self._system_instruction,
            input=message,
            previous_interaction_id=self._previous_id,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": ConveneAgentStep.model_json_schema(),
            },
        )
        self._previous_id = interaction.id
        return ConveneAgentStep.model_validate_json(interaction.output_text)


def run_socratic_convention(
    repo_root: Path,
    goal: str,
    ask_human: Callable[[ConveneAgentStep, list[str]], str],
    confirm_ratification: Callable[[Constitution, list[str]], bool],
    sovereign: str = "human_sovereign",
    framer_model: str = DEFAULT_FRAMER_MODEL,
    language: str = DEFAULT_LANGUAGE,
    opinion_mode: str = DEFAULT_OPINION_MODE,
) -> BootstrapReport | None:
    """Run a free-form Constituent Session that stays open until the user explicitly enters RATIFY."""
    lang = normalize_language(language)
    mode = normalize_opinion_mode(opinion_mode)
    archaeology = scan_repo_archaeology(repo_root)
    framer = GeminiSocraticFramer(model=framer_model, language=lang, opinion_mode=mode)
    transcript: list[ConventionTurnRecord] = []

    opening_prompt = (
        f"## Project Goal\n{goal or '(not specified yet)'}\n\n"
        f"## Silent Workspace Scan\n{archaeology.render_summary()}\n\n"
        "Open the free-form Constitutional Convention briefly (2-3 lines): explain the session's "
        "purpose, remind the user they can converse freely and type RATIFY whenever ready to finalize "
        "and seal, and ask one light opening question."
    )

    draft: Constitution | None = None
    next_input = opening_prompt

    while True:
        step = framer.step(next_input)
        transcript.append(
            ConventionTurnRecord(
                stage=step.stage,
                speaker="framer_agent",
                content=(
                    f"{step.socratic_question}\n"
                    + (f"{step.counterfactual_probe}" if step.counterfactual_probe else "")
                ).strip(),
            )
        )
        if step.draft_constitution is not None:
            draft = step.draft_constitution

        human_reply = ask_human(step, [])
        cleaned = human_reply.strip()

        if cleaned.lower() in ("quit", "exit", "cancel"):
            return None

        if cleaned.upper() == "RATIFY":
            if draft is None:
                # Synthesize final draft from the free-form discussion before sealing
                synth = framer.step(
                    "The Human Sovereign entered RATIFY. Synthesize the complete final "
                    "`draft_constitution` from our entire conversation with all formal_rules "
                    "and violation/compliance criteria populated."
                )
                draft = synth.draft_constitution
            if draft is None:
                draft = default_starter_constitution(
                    repo_root.name or "Project", goal=goal, language=lang, opinion_mode=mode
                )
            else:
                draft.language = lang
                draft.opinion_mode = mode

            fuller_warnings = audit_constitution_fuller(draft)
            if confirm_ratification(draft, fuller_warnings):
                transcript.append(
                    ConventionTurnRecord(
                        stage="RATIFICATION",
                        speaker="human_sovereign",
                        content="RATIFY — Constitution ratified and sealed.",
                    )
                )
                return bootstrap_infra(
                    repo_root=repo_root,
                    constitution=draft,
                    sovereign=sovereign,
                    transcript=transcript,
                )
            next_input = "Human Sovereign chose to keep revising before ratification. Continue free-form discussion concisely."
            continue

        transcript.append(
            ConventionTurnRecord(
                stage=step.stage,
                speaker="human_sovereign",
                content=human_reply,
            )
        )
        next_input = f"Human Sovereign:\n{human_reply}"
