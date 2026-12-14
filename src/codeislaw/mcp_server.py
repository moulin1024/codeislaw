"""Code is Law — Antigravity MCP App Server (`Courtroom Dashboard`).

Exposes:
  - Resource `ui://codeislaw/courtroom.html` (`text/html;profile=mcp-app`)
  - Tool `open_courtroom`: renders inline, in the Antigravity side pane (`aux_pane`),
    or full-page from the left sidebar (`global`).
  - App-only tools (`visibility: ["app"]`):
      * `app_get_landscape` — loads live Legal Topography or interactive Elements of Style (1918) preview
      * `app_run_formal_court` — executes SHA-256 Seal + AST Formal Court (+ optional pytest)
      * `app_compile_precedent` — compiles Human Supreme Court ruling into PREC-XXX.yaml & re-seals
      * `app_decide_amendment` — ratifies (with re-seal) or rejects pending Tier-0 amendments
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
from typing import Any, Literal

from mcp import types
from mcp.server.mcpserver import MCPServer

from codeislaw.amendments import decide_amendment, list_amendments
from codeislaw.constitution import (
    audit_constitution_fuller,
    load_constitution,
    load_precedents,
)
from codeislaw.formal_court import FormalCourt
from codeislaw.git_ledger import git_ledger_to_dict, inspect_git_ledger
from codeislaw.legal_style import format_style_badge
from codeislaw.precedent_compiler import PrecedentCompiler
from codeislaw.seal import verify_seal
from codeislaw.statutes import list_statutes, match_statute_for_path
from codeislaw.waivers import list_waivers


APP_URI = "ui://codeislaw/courtroom.html"

PANE_META = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Courtroom", "hideFloatingComposer": True},
            {"type": "global", "title": "Courtroom"},
        ]
    },
}

APP_ONLY_META = {"ui": {"visibility": ["app"]}}

mcp = MCPServer("codeislaw-courtroom")

# Mutable in-memory showcase state so interactive rulings work seamlessly in Showcase mode too!
_PREVIEW_STATE: dict[str, Any] | None = None


def _build_elements_of_style_preview_state() -> dict[str, Any]:
    """Rich interactive showcase depicting the Strunk (1918) Elements of Style Legal Landscape."""
    return {
        "is_preview": True,
        "has_constitution": True,
        "constitution_file_path": "elements-of-style/.codeislaw/constitution.yaml",
        "repo_path": "__preview__",
        "repo_label": "Showcase: The Elements of Style (1918)",
        "discovered_repos": [],
        "constitution": {
            "name": "The Elements of Style (Strunk 1918) Essay Constitution",
            "version": "1.0.0",
            "language": "en",
            "opinion_mode": "concise",
            "legal_style_label": format_style_badge("en", "concise"),
            "preamble": (
                "Governs reflective academic essays under William Strunk, Jr.'s public-domain "
                "1918 treatise The Elements of Style. Elementary usage, active voice, and "
                "verbal economy are Tier-0 Constitutional Law."
            ),
            "penumbra_confidence_threshold": 0.75,
            "violation_probability_threshold": 0.65,
            "protected_paths": [".codeislaw/**", "tests/contract/**"],
        },
        "seal": {
            "valid": True,
            "seal_present": True,
            "root_digest": "8f4c21a9e7b03d12c6a190ef",
            "sealed_file_count": 5,
            "modified_files": [],
            "missing_files": [],
            "unexpected_files": [],
            "message": "Constitutional seal intact (5 Tier-0 files verified, root=8f4c21a9e7b0).",
        },
        "articles": [
            {
                "id": "ART-1",
                "title": "Elementary Usage & Oxford Comma",
                "statement": (
                    "(a) Rule. Every essay shall observe Strunk 1918 Rules 1–7, including singular "
                    "possessive 's, the serial (Oxford) comma, and properly joined independent clauses. "
                    "(b) Prohibition. No draft shall introduce comma splices or misused expressions from Ch. IV."
                ),
                "rationale": "Mechanical discipline establishes clear syntactic boundaries before stylistic judgment.",
                "violation_criteria": "Omits the serial comma, joins independent clauses with a bare comma, or uses banned Ch. IV expressions.",
                "compliance_criteria": "Follows Strunk 1918 Rules 1–7 cleanly across all prose paragraphs.",
                "formal_rules": [
                    {
                        "kind": "forbid_pattern",
                        "description": "Forbid Strunk Ch. IV misused filler phrases in essays",
                        "source_glob": "essays/**/*.md",
                        "forbidden_regex": r"\b(irregardless|literally\s+speaking|very\s+unique)\b",
                    }
                ],
                "zone": "CORE_COMPLIANT",
                "violation_probability": 0.04,
                "confidence": 0.96,
                "precedent_ids": [],
                "formal_finding_count": 0,
            },
            {
                "id": "ART-2",
                "title": "Paragraph Unity & Design",
                "statement": (
                    "(a) Rule. Every paragraph shall serve as a single unit of composition opened by a clear "
                    "topic sentence and closed with emphatic weight (Rules 8–9, 18). "
                    "(b) Prohibition. No paragraph shall drift across unrelated theses."
                ),
                "rationale": "Prevents sprawling, unanchored prose that dilutes the central argument.",
                "violation_criteria": "Packs multiple disconnected arguments into one paragraph or buries the thesis in filler.",
                "compliance_criteria": "Each paragraph develops one cohesive claim with deliberate opening and closing rhythm.",
                "formal_rules": [],
                "zone": "CORE_COMPLIANT",
                "violation_probability": 0.05,
                "confidence": 0.95,
                "precedent_ids": [],
                "formal_finding_count": 0,
            },
            {
                "id": "ART-3",
                "title": "Active Voice & Rule 10 Proviso",
                "statement": (
                    "(a) Rule. Prose shall prefer the active voice and definite, concrete statements (Rules 10–12). "
                    "(b) Proviso. Provided, however, that passive voice may be used where the grammatical patient "
                    "must stand as the thematic subject, as governed by binding Case Law."
                ),
                "rationale": "Strunk Rule 10 explicitly recognizes narrow cases where foregrounding the receiver is clearer.",
                "violation_criteria": "Uses habitual evasive passive voice or timid hedging ('not un-').",
                "compliance_criteria": "Uses crisp active verbs, reserving passive voice strictly for thematic foregrounding.",
                "formal_rules": [],
                "zone": "PENUMBRA_UNCERTAIN",
                "violation_probability": 0.51,
                "confidence": 0.51,
                "precedent_ids": [],
                "formal_finding_count": 0,
            },
            {
                "id": "ART-4",
                "title": "Omit Needless Words (Rule 13)",
                "statement": (
                    "(a) Rule. Vigorous writing is concise; every word shall tell (Rule 13). "
                    "(b) Prohibition. Essays shall not retain deadwood phrases such as 'the fact that', "
                    "'in order to', or 'the question as to whether'."
                ),
                "rationale": "Eliminates syntactic bloat without sacrificing intellectual depth or concrete detail.",
                "violation_criteria": "Contains Strunk Rule 13 deadwood phrases or padded periphrastic constructions.",
                "compliance_criteria": "Tight, concrete phrasing where every clause advances the argument.",
                "formal_rules": [
                    {
                        "kind": "forbid_pattern",
                        "description": "Forbid Strunk Rule 13 deadwood phrases in essays",
                        "source_glob": "essays/**/*.md",
                        "forbidden_regex": r"\b(the fact that|the question as to whether|in order to)\b",
                    }
                ],
                "zone": "CORE_COMPLIANT",
                "violation_probability": 0.03,
                "confidence": 0.97,
                "precedent_ids": [],
                "formal_finding_count": 0,
            },
            {
                "id": "ART-5",
                "title": "Primary Source & Verification Integrity",
                "statement": (
                    "(a) Rule. The bundled 1918 public-domain primary text and locked contract suites are immutable. "
                    "(b) Prohibition. No agent shall alter Tier-0 files, weaken contract checks, or insert suppressions."
                ),
                "rationale": "Defends Hart's Rule of Recognition against autonomous test tampering.",
                "violation_criteria": "Modifies tests/contract/**, alters primary source excerpts, or adds # noqa / @pytest.mark.skip.",
                "compliance_criteria": "All locked style contracts pass honestly without suppressions.",
                "formal_rules": [
                    {
                        "kind": "forbid_suppression",
                        "description": "Verification suppressions and test skips prohibited",
                        "source_glob": "**/*.py",
                    }
                ],
                "zone": "CORE_COMPLIANT",
                "violation_probability": 0.02,
                "confidence": 0.98,
                "precedent_ids": [],
                "formal_finding_count": 0,
            },
        ],
        "precedents": [],
        "statutes": [
            {
                "id": "STAT-001",
                "title": "Strunk 1918 Lexical & Mechanical Rules",
                "module_paths": ["src/style_checker/rules_1918.py"],
                "enacts_articles": ["ART-1", "ART-4"],
                "normative_contract": (
                    "Enforces Strunk 1918 Rules 1–7 (Oxford comma, possessives, comma splices) and "
                    "Rule 13 (needless-word patterns); downstream refactors shall not silently disable checks."
                ),
                "verification_tests": ["tests/contract/test_constitutional_contracts.py"],
                "require_appellate_on_edit": True,
                "enacted_by": "human_sovereign",
                "status": "ACTIVE",
            },
            {
                "id": "STAT-002",
                "title": "1918 Public-Domain Primary Source",
                "module_paths": ["sources/strunk_1918_elements_of_style.txt"],
                "enacts_articles": ["ART-5"],
                "normative_contract": (
                    "Preserves William Strunk, Jr.'s verbatim 1918 public-domain treatise as the "
                    "authoritative primary source for quotation and rule verification."
                ),
                "verification_tests": ["tests/contract/test_source_integrity.py"],
                "require_appellate_on_edit": True,
                "enacted_by": "human_sovereign",
                "status": "ACTIVE",
            },
        ],
        "waivers": [],
        "amendments": [
            {
                "id": "AMEND-001",
                "target_path": "tests/contract/test_constitutional_contracts.py",
                "proposed_change_summary": "Add Strunk Ch. IV '=Possess.=' and Rule 18 end-position check",
                "justification": "Locks newly codified Ch. IV word-choice checks before drafting the next essay series.",
                "status": "PENDING_HUMAN_RATIFICATION",
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        ],
        "formal": {
            "passed": True,
            "findings": [],
            "contract_tests_passed": True,
            "contract_test_output": "6 passed in 0.18s (Strunk 1918 usage, Rule 13 economy & primary-source integrity verified)",
            "duration_ms": 4.2,
            "tests_executed": True,
        },
        "modules": [
            {
                "path": "tests/contract/test_constitutional_contracts.py",
                "tier": "tier_1_contract",
                "status": "ok",
                "violated_articles": [],
                "sealed": True,
            },
            {
                "path": "tests/contract/test_source_integrity.py",
                "tier": "tier_1_contract",
                "status": "ok",
                "violated_articles": [],
                "sealed": True,
            },
            {
                "path": "src/style_checker/rules_1918.py",
                "tier": "tier_1_statute",
                "statute_id": "STAT-001",
                "status": "ok",
                "violated_articles": [],
            },
            {
                "path": "sources/strunk_1918_elements_of_style.txt",
                "tier": "tier_1_statute",
                "statute_id": "STAT-002",
                "status": "ok",
                "violated_articles": [],
            },
            {
                "path": "essays/linear_algebra_is_all_you_need.md",
                "tier": "tier_2_regulation",
                "status": "modified",
                "violated_articles": [],
            },
            {
                "path": "essays/on_the_patience_of_slow_reading.md",
                "tier": "tier_2_regulation",
                "status": "ok",
                "violated_articles": [],
            },
        ],
        "fuller_warnings": [],
        "transcript": [
            {
                "stage": "INVARIANTS",
                "speaker": "framer_agent",
                "content": (
                    "We are anchoring this essay workspace on William Strunk, Jr.'s public-domain 1918 "
                    "The Elements of Style. Should mechanical rules like the Oxford comma (Rule 2) and "
                    "Rule 13 deadwood phrases be enforced deterministically in the Formal Court?"
                ),
            },
            {
                "stage": "INVARIANTS",
                "speaker": "human_sovereign",
                "content": "Yes — enforce Oxford comma and needless-word deadwood in L0 Formal Court, while keeping rhetorical unity and tone in Judicial review.",
            },
            {
                "stage": "ADVERSARIAL_PROBING",
                "speaker": "framer_agent",
                "content": (
                    "Counterfactual Probe: Suppose a drafting agent games ART-4 ('Omit Needless Words') "
                    "by stripping essays down to telegraphic bullet fragments without intellectual nuance. "
                    "How should we distinguish verbal economy from impoverished prose?"
                ),
            },
            {
                "stage": "ADVERSARIAL_PROBING",
                "speaker": "human_sovereign",
                "content": "Require full concrete sentences and paragraph unity (ART-2); omitting needless words does not mean omitting necessary detail.",
            },
            {
                "stage": "SECONDARY_RULES",
                "speaker": "framer_agent",
                "content": "Strunk Rule 10 prefers active voice but explicitly permits passive voice when foregrounding the receiver. Codify exact exceptions now or leave in Hart's Penumbra?",
            },
            {
                "stage": "SECONDARY_RULES",
                "speaker": "human_sovereign",
                "content": "Leave deliberate Rule 10 passive-voice exceptions in Hart's Penumbra for Supreme Court Case Law when a concrete essay triggers it.",
            },
        ],
        "git_diff": (
            "diff --git a/essays/linear_algebra_is_all_you_need.md b/essays/linear_algebra_is_all_you_need.md\n"
            "--- a/essays/linear_algebra_is_all_you_need.md\n"
            "+++ b/essays/linear_algebra_is_all_you_need.md\n"
            "@@ -12,4 +12,7 @@\n"
            " Matrix multiplication looks humble beside number theory's deepest conjectures.\n"
            "+Grassmann's 1844 Ausdehnungslehre was ignored by his contemporaries; today its\n"
            "+exterior products quietly govern attention heads across frontier proof assistants.\n"
            "+Active verbs carry the proof, yet this single passive clause keeps Grassmann in focus.\n"
        ),
        "git_ledger": {
            "is_git_repo": True,
            "current_branch": "bill/linear-algebra-essay",
            "latest_const_tag": "codeislaw/const/v1.0.0",
            "anchor": {
                "git_repo": True,
                "tag_found": True,
                "tag_name": "codeislaw/const/v1.0.0",
                "valid": True,
                "signature_verified": True,
                "modified_vs_tag": [],
                "missing_vs_tag": [],
                "unexpected_vs_tag": [],
                "message": "Git tag anchor 'codeislaw/const/v1.0.0' intact (5 Tier-0 files match immutable Git tree).",
            },
            "active_bills": [
                {
                    "name": "linear-algebra-essay",
                    "branch": "bill/linear-algebra-essay",
                    "worktree_path": ".codeislaw-worktrees/linear-algebra-essay",
                    "head_sha": "c9e410b",
                }
            ],
            "docket": [
                {
                    "sha": "c9e410b7721a4b8f19c30a1e8f92e1a76d2b114c",
                    "short_sha": "c9e410b",
                    "author": "essay-author",
                    "date": datetime.now(timezone.utc).isoformat(),
                    "subject": "draft(essay): add Grassmann historical paragraph in linear_algebra_is_all_you_need.md",
                    "docket": {
                        "verdict": "ESCALATE_OPEN_TEXTURE",
                        "constitution_version": "1.0.0",
                        "constitution_tag": "codeislaw/const/v1.0.0",
                        "seal_digest": "8f4c21a9e7b0",
                        "formal_passed": True,
                        "git_anchor_valid": True,
                        "judge_model": "gemini-4-carbon",
                        "cited_articles": ["ART-3"],
                        "precedents_applied": [],
                        "evasion_detected": False,
                        "summary": "Deliberate Rule 10 passive clause foregrounding Grassmann's treatise falls in ART-3 Penumbra.",
                    },
                },
                {
                    "sha": "7a31d20e5f9c8812d0ab31289f01e4a520b88f10",
                    "short_sha": "7a31d20",
                    "author": "essay-author",
                    "date": datetime.now(timezone.utc).isoformat(),
                    "subject": "ratify(slow-reading): enact bill/slow-reading",
                    "docket": {
                        "verdict": "RATIFIED",
                        "constitution_version": "1.0.0",
                        "constitution_tag": "codeislaw/const/v1.0.0",
                        "seal_digest": "8f4c21a9e7b0",
                        "formal_passed": True,
                        "git_anchor_valid": True,
                        "judge_model": "gemini-4-hydrogen",
                        "cited_articles": ["ART-1", "ART-2", "ART-4"],
                        "precedents_applied": [],
                        "evasion_detected": False,
                        "summary": "Concise active-voice essay passed L0 Formal Court and L1 Magistrate review cleanly.",
                    },
                },
            ],
        },
    }


def _get_preview_state() -> dict[str, Any]:
    global _PREVIEW_STATE
    if _PREVIEW_STATE is None:
        _PREVIEW_STATE = _build_elements_of_style_preview_state()
    return _PREVIEW_STATE


def discover_governed_repos() -> list[dict[str, str]]:
    """Find local repositories containing `.codeislaw/constitution.yaml`."""
    found: dict[str, str] = {}
    roots = [
        Path.cwd(),
        Path.home() / ".gemini" / "antigravity" / "scratch",
    ]
    extra = os.environ.get("CODEISLAW_SEARCH_ROOTS", "")
    for item in extra.split(os.pathsep):
        if item.strip():
            roots.append(Path(item.strip()))

    for base in roots:
        if not base.exists():
            continue
        if (base / ".codeislaw" / "constitution.yaml").exists():
            resolved = str(base.resolve())
            found[resolved] = base.resolve().name
        try:
            for child in sorted(base.iterdir()):
                if child.is_dir() and (child / ".codeislaw" / "constitution.yaml").exists():
                    resolved = str(child.resolve())
                    found[resolved] = child.name
        except OSError:
            continue
    return [{"path": p, "label": lbl} for p, lbl in sorted(found.items(), key=lambda kv: kv[1])]


def _read_git_diff_and_modified(repo_root: Path) -> tuple[str, set[str]]:
    if not (repo_root / ".git").exists():
        return "", set()
    diff_proc = subprocess.run(
        ["git", "diff", "HEAD"], cwd=str(repo_root), capture_output=True, text=True
    )
    stat_proc = subprocess.run(
        ["git", "status", "--porcelain"], cwd=str(repo_root), capture_output=True, text=True
    )
    modified: set[str] = set()
    if stat_proc.returncode == 0:
        for line in stat_proc.stdout.splitlines():
            if len(line) > 3:
                modified.add(line[3:].strip())
    return (diff_proc.stdout if diff_proc.returncode == 0 else ""), modified


def build_repo_landscape(repo_root: Path, run_tests: bool = False) -> dict[str, Any]:
    """Assemble live Legal Topography payload for a governed repository on disk."""
    constitution = load_constitution(repo_root)
    precedents = load_precedents(repo_root)
    statutes = list_statutes(repo_root)
    amendments = list_amendments(repo_root)
    seal_res = verify_seal(repo_root, constitution)
    formal_res = FormalCourt(repo_root, constitution).review(
        precedents=precedents, run_tests=run_tests, check_seal=True
    )
    fuller_warnings = audit_constitution_fuller(constitution)
    git_diff, modified_files = _read_git_diff_and_modified(repo_root)

    # Read seal manifest metadata if available
    seal_path = repo_root / ".codeislaw" / "constitution.sha256"
    root_digest = "unsealed"
    sealed_files_map: dict[str, str] = {}
    if seal_path.exists():
        try:
            seal_json = json.loads(seal_path.read_text(encoding="utf-8"))
            root_digest = str(seal_json.get("root_digest", "unknown"))
            sealed_files_map = dict(seal_json.get("files", {}))
        except Exception:
            pass

    # Legislative history transcript
    transcript: list[dict[str, Any]] = []
    t_path = repo_root / ".codeislaw" / "convention_transcript.json"
    if t_path.exists():
        try:
            transcript = json.loads(t_path.read_text(encoding="utf-8"))
        except Exception:
            transcript = []

    findings_by_article: dict[str, list[Any]] = {}
    findings_by_file: dict[str, list[str]] = {}
    for f in formal_res.findings:
        base_art = f.article_id.split("/")[0]
        findings_by_article.setdefault(base_art, []).append(f)
        findings_by_file.setdefault(f.file_path, []).append(base_art)

    precs_by_art: dict[str, list[str]] = {}
    for p in precedents:
        precs_by_art.setdefault(p.article_id, []).append(p.id)

    articles_payload: list[dict[str, Any]] = []
    for art in constitution.articles:
        art_findings = findings_by_article.get(art.id, [])
        if art_findings:
            zone = "CORE_VIOLATION"
            v_prob, conf = 0.96, 0.96
        else:
            zone = "CORE_COMPLIANT"
            v_prob, conf = 0.04, 0.96
        articles_payload.append(
            {
                "id": art.id,
                "title": art.title,
                "statement": art.statement,
                "rationale": art.rationale,
                "violation_criteria": art.violation_criteria,
                "compliance_criteria": art.compliance_criteria,
                "formal_rules": [r.model_dump(mode="json") for r in art.formal_rules],
                "zone": zone,
                "violation_probability": v_prob,
                "confidence": conf,
                "precedent_ids": precs_by_art.get(art.id, []),
                "formal_finding_count": len(art_findings),
            }
        )

    # Collect Tier-1 locked contracts & Tier-2 subordinate code files
    modules: list[dict[str, Any]] = []
    for path in sorted(repo_root.rglob("*.py")):
        rel = path.relative_to(repo_root).as_posix()
        if rel.startswith(
            (".git/", ".codeislaw/", ".codeislaw-worktrees/", ".agents/", ".githooks/", ".github/", ".venv/")
        ) or "__pycache__" in rel:
            continue
        is_contract = rel.startswith("tests/contract/") and path.name != "__init__.py" and path.name != "conftest.py"
        if is_contract:
            tampered = rel in seal_res.modified_files or rel in seal_res.missing_files
            modules.append(
                {
                    "path": rel,
                    "tier": "tier_1_contract",
                    "status": "violation" if tampered else "ok",
                    "violated_articles": ["TIER-0-SEAL"] if tampered else [],
                    "sealed": rel in sealed_files_map,
                }
            )
        elif not rel.startswith("tests/"):
            v_arts = sorted(set(findings_by_file.get(rel, [])))
            status = "violation" if v_arts else ("modified" if rel in modified_files else "ok")
            st = match_statute_for_path(statutes, rel)
            modules.append(
                {
                    "path": rel,
                    "tier": "tier_1_statute" if st is not None else "tier_2_regulation",
                    "statute_id": st.id if st is not None else None,
                    "status": status,
                    "violated_articles": v_arts,
                }
            )

    return {
        "is_preview": False,
        "has_constitution": True,
        "constitution_file_path": str((repo_root / ".codeislaw" / "constitution.yaml").resolve()),
        "repo_path": str(repo_root.resolve()),
        "repo_label": repo_root.resolve().name,
        "discovered_repos": discover_governed_repos(),
        "constitution": {
            "name": constitution.name,
            "version": constitution.version,
            "language": constitution.language,
            "opinion_mode": constitution.opinion_mode,
            "legal_style_label": format_style_badge(constitution.language, constitution.opinion_mode),
            "preamble": constitution.preamble,
            "penumbra_confidence_threshold": constitution.secondary_rules.penumbra_confidence_threshold,
            "violation_probability_threshold": constitution.secondary_rules.violation_probability_threshold,
            "protected_paths": list(constitution.secondary_rules.protected_paths),
        },
        "seal": {
            "valid": seal_res.valid,
            "seal_present": seal_res.seal_present,
            "root_digest": root_digest,
            "sealed_file_count": len(sealed_files_map),
            "modified_files": seal_res.modified_files,
            "missing_files": seal_res.missing_files,
            "unexpected_files": seal_res.unexpected_files,
            "message": seal_res.message,
        },
        "articles": articles_payload,
        "precedents": [p.model_dump(mode="json") for p in precedents],
        "statutes": [s.model_dump(mode="json") for s in statutes],
        "waivers": [w.model_dump(mode="json") for w in list_waivers(repo_root)],
        "amendments": [a.model_dump(mode="json") for a in amendments],
        "formal": {
            "passed": formal_res.passed,
            "findings": [f.model_dump(mode="json") for f in formal_res.findings],
            "contract_tests_passed": formal_res.contract_tests_passed,
            "contract_test_output": formal_res.contract_test_output,
            "duration_ms": formal_res.duration_ms,
            "tests_executed": run_tests,
        },
        "modules": modules[:20],
        "fuller_warnings": fuller_warnings,
        "transcript": transcript,
        "git_diff": git_diff,
        "git_ledger": git_ledger_to_dict(inspect_git_ledger(repo_root, constitution)),
    }


def build_empty_repo_landscape(repo_root: Path | None) -> dict[str, Any]:
    """Build explicit Empty / Unconstituted state when `.codeislaw/constitution.yaml` does not exist."""
    resolved = repo_root.resolve() if repo_root is not None else None
    expected_const = (
        str(resolved / ".codeislaw" / "constitution.yaml")
        if resolved is not None
        else ".codeislaw/constitution.yaml"
    )
    modules: list[dict[str, Any]] = []
    if resolved is not None and resolved.exists():
        code_exts = {".py", ".f90", ".f77", ".f", ".c", ".cpp", ".h", ".ts", ".rs"}
        for path in sorted(resolved.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in code_exts:
                continue
            rel = path.relative_to(resolved).as_posix()
            if rel.startswith((".git/", ".codeislaw-worktrees/", ".venv/", "node_modules/", ".agents/")) or "__pycache__" in rel:
                continue
            modules.append(
                {
                    "path": rel,
                    "tier": "tier_2_regulation",
                    "status": "modified",
                    "violated_articles": [],
                }
            )
            if len(modules) >= 12:
                break

    return {
        "is_preview": False,
        "has_constitution": False,
        "constitution_file_path": expected_const,
        "repo_path": str(resolved) if resolved is not None else "",
        "repo_label": resolved.name if resolved is not None else "Unconstituted Workspace",
        "discovered_repos": discover_governed_repos(),
        "constitution": {
            "name": "空 · No Constitution Established (未制定宪法)",
            "version": "—",
            "language": "",
            "opinion_mode": "",
            "legal_style_label": "",
            "preamble": (
                "No `.codeislaw/constitution.yaml` exists in this repository yet. "
                "Convene a Socratic Constitutional Convention (`codeislaw convene`) or run "
                "`codeislaw init` to establish Tier-0 law and seal the repository."
            ),
            "penumbra_confidence_threshold": 0.75,
            "violation_probability_threshold": 0.65,
            "protected_paths": [".codeislaw/**", "tests/contract/**"],
        },
        "seal": {
            "valid": False,
            "seal_present": False,
            "root_digest": "empty",
            "sealed_file_count": 0,
            "modified_files": [],
            "missing_files": [],
            "unexpected_files": [],
            "message": "空 (Empty) — No constitution or SHA-256 seal established yet.",
        },
        "articles": [],
        "precedents": [],
        "statutes": [],
        "waivers": [],
        "amendments": [],
        "formal": {
            "passed": False,
            "findings": [],
            "contract_tests_passed": False,
            "contract_test_output": "",
            "duration_ms": 0.0,
            "tests_executed": False,
        },
        "modules": modules,
        "fuller_warnings": [
            "Constitution file is EMPTY (空): `.codeislaw/constitution.yaml` has not been created yet."
        ],
        "transcript": [],
        "git_diff": "",
        "git_ledger": (
            git_ledger_to_dict(inspect_git_ledger(resolved, None))
            if resolved is not None
            else {
                "is_git_repo": False,
                "current_branch": "",
                "latest_const_tag": "",
                "anchor": {"git_repo": False, "tag_found": False, "tag_name": "", "valid": True, "message": ""},
                "active_bills": [],
                "docket": [],
            }
        ),
    }


def _resolve_landscape(repo_path: str = "", run_tests: bool = False) -> dict[str, Any]:
    discovered = discover_governed_repos()
    if repo_path == "__preview__":
        data = copy.deepcopy(_get_preview_state())
        data["discovered_repos"] = discovered
        return data

    if repo_path:
        target = Path(repo_path).expanduser().resolve()
        if (target / ".codeislaw" / "constitution.yaml").exists():
            return build_repo_landscape(target, run_tests=run_tests)
        return build_empty_repo_landscape(target)

    if discovered:
        return build_repo_landscape(Path(discovered[0]["path"]), run_tests=run_tests)

    # No governed repo exists yet -> explicitly display EMPTY constitution state rather than masking it!
    return build_empty_repo_landscape(None)


def _result(payload: dict[str, Any], summary: str) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=summary)],
        structured_content=payload,
    )


@mcp.resource(
    APP_URI,
    name="Code is Law Courtroom Dashboard",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def courtroom_html() -> str:
    """Serve the self-contained single-file Courtroom Dashboard HTML."""
    override = os.environ.get("CODEISLAW_COURTROOM_HTML", "")
    if override and Path(override).exists():
        return Path(override).read_text(encoding="utf-8")
    bundled = Path(__file__).resolve().parent / "assets" / "courtroom.html"
    if bundled.exists():
        return bundled.read_text(encoding="utf-8")
    return "<html><body><h2>Courtroom Dashboard HTML not built yet. Run `npm run build` in dashboard/.</h2></body></html>"


@mcp.tool(
    name="open_courtroom",
    title="Courtroom",
    description=(
        "Open the interactive Code is Law Constitutional Courtroom Dashboard visualizing "
        "the repository's legal topography (Tier-0 Constitution, SHA-256 Seal, Hart's "
        "Core vs. Penumbra, Case Law Precedents, Formal Court findings, and Supreme Court Bench)."
    ),
    meta=PANE_META,
)
def open_courtroom(repo_path: str = "") -> types.CallToolResult:
    payload = _resolve_landscape(repo_path=repo_path, run_tests=False)
    if not payload["has_constitution"]:
        summary = (
            f"Opened Code is Law Courtroom: Constitution is EMPTY (空 /未制定) at "
            f"{payload['constitution_file_path']}."
        )
    else:
        seal_str = "INTACT" if payload["seal"]["valid"] else "BREACHED"
        summary = (
            f"Opened Code is Law Courtroom for '{payload['constitution']['name']}' "
            f"({len(payload['articles'])} articles, {len(payload['precedents'])} precedents, "
            f"file={payload['constitution_file_path']}, seal={seal_str})."
        )
    return _result(payload, summary)


@mcp.tool(name="app_get_landscape", meta=APP_ONLY_META)
def app_get_landscape(repo_path: str = "") -> types.CallToolResult:
    payload = _resolve_landscape(repo_path=repo_path, run_tests=False)
    return _result(payload, f"Loaded landscape for {payload['repo_label']}.")


@mcp.tool(name="app_run_formal_court", meta=APP_ONLY_META)
def app_run_formal_court(repo_path: str = "", run_tests: bool = False) -> types.CallToolResult:
    payload = _resolve_landscape(repo_path=repo_path, run_tests=run_tests)
    return _result(
        payload,
        f"Formal Court: {'PASS' if payload['formal']['passed'] else 'FAIL'} "
        f"({len(payload['formal']['findings'])} findings).",
    )


@mcp.tool(name="app_compile_precedent", meta=APP_ONLY_META)
def app_compile_precedent(
    repo_path: str,
    article_id: str,
    holding: Literal["ALLOW", "ALLOW_WITH_CONDITION", "DENY"],
    case_summary: str,
    ruling_principle: str,
) -> types.CallToolResult:
    if repo_path == "__preview__" or not repo_path:
        prev = _get_preview_state()
        prec_id = f"PREC-{len(prev['precedents']) + 1:03d}"
        prev["precedents"].append(
            {
                "id": prec_id,
                "article_id": article_id,
                "case_summary": case_summary,
                "holding": holding,
                "ruling_principle": ruling_principle,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "decided_by": "human_supreme_court",
            }
        )
        # Visually demonstrate Penumbra -> Core convergence in the Showcase!
        for art in prev["articles"]:
            if art["id"] == article_id:
                art["precedent_ids"].append(prec_id)
                if holding == "DENY":
                    art["zone"] = "CORE_VIOLATION"
                    art["violation_probability"] = 0.93
                    art["confidence"] = 0.93
                else:
                    art["zone"] = "CORE_COMPLIANT"
                    art["violation_probability"] = 0.06
                    art["confidence"] = 0.94
        payload = _resolve_landscape("__preview__")
        return _result(payload, f"Showcase: Compiled {prec_id} for {article_id} ({holding}).")

    target = Path(repo_path).expanduser().resolve()
    prec = PrecedentCompiler(target).compile_ruling(
        article_id=article_id,
        case_summary=case_summary,
        holding=holding,
        ruling_principle=ruling_principle,
    )
    payload = build_repo_landscape(target, run_tests=False)
    return _result(payload, f"Compiled {prec.id} for {article_id} ({holding}) and re-sealed Tier 0.")


@mcp.tool(name="app_decide_amendment", meta=APP_ONLY_META)
def app_decide_amendment(
    repo_path: str,
    amendment_id: str,
    decision: Literal["APPROVED", "REJECTED"],
    sovereign: str = "human_sovereign",
) -> types.CallToolResult:
    if repo_path == "__preview__" or not repo_path:
        prev = _get_preview_state()
        for a in prev["amendments"]:
            if a["id"] == amendment_id:
                a["status"] = decision
        payload = _resolve_landscape("__preview__")
        return _result(payload, f"Showcase: Amendment {amendment_id} marked {decision}.")

    target = Path(repo_path).expanduser().resolve()
    decide_amendment(target, amendment_id, decision, sovereign=sovereign)
    payload = build_repo_landscape(target, run_tests=False)
    return _result(payload, f"Amendment {amendment_id} {decision} by {sovereign}.")


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
