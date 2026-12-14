"""Tier 2a: Deterministic Formal Court (Zero-LLM, Zero-Hallucination).

Compiles structured formal rules from Tier-0 Constitutional Articles and
Precedents into Python AST analyzers, pattern checks, and locked pytest runs.
"""

from __future__ import annotations

import ast
import io
from pathlib import Path
import re
import subprocess
import sys
import time
import tokenize
from typing import Iterable

from codeislaw.amendment_gate import SUPPRESSION_PATTERNS
from codeislaw.models import (
    Constitution,
    FormalFinding,
    FormalReviewResult,
    FormalRuleSpec,
    Precedent,
)
from codeislaw.seal import SEAL_REL_PATH, verify_seal


def _iter_matching_files(
    repo_root: Path, glob_pattern: str, include_contracts: bool = False
) -> list[Path]:
    matches: list[Path] = []
    seen: set[Path] = set()
    excluded_roots = [
        ".codeislaw/",
        ".codeislaw-worktrees/",
        ".agents/",
        ".githooks/",
        ".github/",
        ".venv/",
        ".git/",
    ]
    if not include_contracts:
        excluded_roots.append("tests/contract/")
    excl_tuple = tuple(excluded_roots)
    for path in sorted(repo_root.glob(glob_pattern)):
        if not path.is_file() or path.suffix != ".py" or path in seen:
            continue
        rel = path.relative_to(repo_root).as_posix()
        if rel.startswith(excl_tuple) or "/__pycache__/" in rel:
            continue
        seen.add(path)
        matches.append(path)
    return matches


def _check_forbid_import(
    repo_root: Path, article_id: str, rule: FormalRuleSpec
) -> list[FormalFinding]:
    findings: list[FormalFinding] = []
    for py_file in _iter_matching_files(repo_root, rule.source_glob):
        rel = py_file.relative_to(repo_root).as_posix()
        source = py_file.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=rel)
        except SyntaxError as exc:
            findings.append(
                FormalFinding(
                    article_id=article_id,
                    rule_kind="syntax_error",
                    file_path=rel,
                    line=exc.lineno,
                    message=f"SyntaxError in '{rel}': {exc.msg}",
                )
            )
            continue

        for node in ast.walk(tree):
            imported_modules: list[tuple[str, int]] = []
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported_modules.append((alias.name, node.lineno))
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_modules.append((node.module, node.lineno))

            for mod, lineno in imported_modules:
                for forbidden in rule.forbidden_import_prefixes:
                    if mod == forbidden or mod.startswith(forbidden + "."):
                        findings.append(
                            FormalFinding(
                                article_id=article_id,
                                rule_kind=rule.kind,
                                file_path=rel,
                                line=lineno,
                                message=(
                                    f"Forbidden architectural import '{mod}' "
                                    f"(matches '{forbidden}'): {rule.description}"
                                ),
                            )
                        )
    return findings


def _check_forbid_pattern(
    repo_root: Path, article_id: str, rule: FormalRuleSpec
) -> list[FormalFinding]:
    if not rule.forbidden_regex:
        return []
    pattern = re.compile(rule.forbidden_regex)
    findings: list[FormalFinding] = []
    for py_file in _iter_matching_files(repo_root, rule.source_glob):
        rel = py_file.relative_to(repo_root).as_posix()
        for lineno, line in enumerate(
            py_file.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if pattern.search(line):
                findings.append(
                    FormalFinding(
                        article_id=article_id,
                        rule_kind=rule.kind,
                        file_path=rel,
                        line=lineno,
                        message=f"Forbidden pattern matched ({rule.description}): {line.strip()}",
                    )
                )
    return findings


def _check_forbid_suppression(
    repo_root: Path, article_id: str, rule: FormalRuleSpec
) -> list[FormalFinding]:
    """Detect real suppression comments and test-skip decorators (ignoring docstrings/string literals)."""
    comment_pats = [
        re.compile(r"#\s*noqa\b", re.IGNORECASE),
        re.compile(r"#\s*type:\s*ignore\b", re.IGNORECASE),
    ]
    code_pats = [
        re.compile(r"@pytest\.mark\.skip\b"),
        re.compile(r"@pytest\.mark\.xfail\b"),
        re.compile(r"\bpytest\.skip\("),
    ]
    findings: list[FormalFinding] = []
    for py_file in _iter_matching_files(repo_root, rule.source_glob, include_contracts=True):
        rel = py_file.relative_to(repo_root).as_posix()
        source = py_file.read_text(encoding="utf-8")
        try:
            tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
        except tokenize.TokenError:
            # Fallback to line scan on broken syntax
            for lineno, line in enumerate(source.splitlines(), start=1):
                for pat in SUPPRESSION_PATTERNS:
                    m = pat.search(line)
                    if m:
                        findings.append(
                            FormalFinding(
                                article_id=article_id,
                                rule_kind=rule.kind,
                                file_path=rel,
                                line=lineno,
                                message=f"Unconstitutional verification suppression '{m.group(0)}': {rule.description}",
                            )
                        )
            continue

        # 1. Check actual Python comments (not strings/docstrings)
        for tok in tokens:
            if tok.type == tokenize.COMMENT:
                for pat in comment_pats:
                    m = pat.search(tok.string)
                    if m:
                        findings.append(
                            FormalFinding(
                                article_id=article_id,
                                rule_kind=rule.kind,
                                file_path=rel,
                                line=tok.start[0],
                                message=(
                                    f"Unconstitutional verification suppression '{m.group(0)}': "
                                    f"{rule.description}"
                                ),
                            )
                        )

        # 2. Check non-string code lines for @pytest.mark.skip / xfail / pytest.skip(
        string_lines: set[int] = set()
        for tok in tokens:
            if tok.type == tokenize.STRING:
                for ln in range(tok.start[0], tok.end[0] + 1):
                    string_lines.add(ln)
        for lineno, line in enumerate(source.splitlines(), start=1):
            stripped = line.lstrip()
            if lineno in string_lines and not stripped.startswith("@"):
                continue
            for pat in code_pats:
                m = pat.search(line)
                if m:
                    findings.append(
                        FormalFinding(
                            article_id=article_id,
                            rule_kind=rule.kind,
                            file_path=rel,
                            line=lineno,
                            message=(
                                f"Unconstitutional verification suppression '{m.group(0)}': "
                                f"{rule.description}"
                            ),
                        )
                    )
    return findings


def _check_require_call(
    repo_root: Path, article_id: str, rule: FormalRuleSpec
) -> list[FormalFinding]:
    findings: list[FormalFinding] = []
    if not rule.required_call_names:
        return findings
    for py_file in _iter_matching_files(repo_root, rule.source_glob):
        rel = py_file.relative_to(repo_root).as_posix()
        source = py_file.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source, filename=rel)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if rule.target_function_prefixes and not any(
                    node.name.startswith(p) for p in rule.target_function_prefixes
                ):
                    continue
                called: set[str] = set()
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        if isinstance(child.func, ast.Name):
                            called.add(child.func.id)
                        elif isinstance(child.func, ast.Attribute):
                            called.add(child.func.attr)
                if not any(req in called for req in rule.required_call_names):
                    findings.append(
                        FormalFinding(
                            article_id=article_id,
                            rule_kind=rule.kind,
                            file_path=rel,
                            line=node.lineno,
                            message=(
                                f"Function '{node.name}' missing required call in "
                                f"{rule.required_call_names}: {rule.description}"
                            ),
                        )
                    )
    return findings


def _run_pytest_paths(repo_root: Path, rel_paths: list[str]) -> tuple[bool, str]:
    existing = [str(repo_root / p) for p in rel_paths if (repo_root / p).exists()]
    if not existing:
        return True, "No test paths found."
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *existing],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        timeout=60,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output


class FormalCourt:
    """Executes deterministic constitutional checks & locked contract tests."""

    def __init__(self, repo_root: Path, constitution: Constitution) -> None:
        self.repo_root = repo_root
        self.constitution = constitution

    def review(
        self,
        precedents: Iterable[Precedent] = (),
        run_tests: bool = True,
        check_seal: bool = True,
        respect_waivers: bool = True,
    ) -> FormalReviewResult:
        t0 = time.perf_counter()
        findings: list[FormalFinding] = []
        waived_findings: list[FormalFinding] = []
        active_waiver_ids: list[str] = []

        # 0. Verify Cryptographic Tier-0 Seal (detects unauthorized external edits; NEVER waivable)
        if check_seal and (self.repo_root / SEAL_REL_PATH).exists():
            seal_res = verify_seal(self.repo_root, self.constitution)
            if not seal_res.valid:
                findings.append(
                    FormalFinding(
                        article_id="TIER-0-SEAL",
                        rule_kind="seal_integrity",
                        file_path=SEAL_REL_PATH.as_posix(),
                        line=None,
                        message=seal_res.message,
                    )
                )

        rule_pairs: list[tuple[str, FormalRuleSpec]] = []
        for art in self.constitution.articles:
            for rule in art.formal_rules:
                rule_pairs.append((art.id, rule))
        for prec in precedents:
            if prec.compiled_formal_rule is not None:
                rule_pairs.append((f"{prec.article_id}/{prec.id}", prec.compiled_formal_rule))

        raw_rule_findings: list[FormalFinding] = []
        for norm_id, rule in rule_pairs:
            if rule.kind == "forbid_import":
                raw_rule_findings.extend(_check_forbid_import(self.repo_root, norm_id, rule))
            elif rule.kind == "forbid_pattern":
                raw_rule_findings.extend(_check_forbid_pattern(self.repo_root, norm_id, rule))
            elif rule.kind == "forbid_suppression":
                raw_rule_findings.extend(_check_forbid_suppression(self.repo_root, norm_id, rule))
            elif rule.kind == "require_call_in_functions":
                raw_rule_findings.extend(_check_require_call(self.repo_root, norm_id, rule))

        # Apply active, unexpired, branch-scoped human-signed Emergency Waivers (never to TIER-0-SEAL)
        waivers = []
        if respect_waivers:
            from codeislaw.git_ledger import current_branch, is_git_repo
            from codeislaw.waivers import active_waivers, waiver_covers_finding

            br = current_branch(self.repo_root) if is_git_repo(self.repo_root) else ""
            waivers = active_waivers(self.repo_root, current_branch=br)
            active_waiver_ids = [w.id for w in waivers]
            for f in raw_rule_findings:
                matched = next(
                    (w for w in waivers if waiver_covers_finding(w, f.article_id, f.file_path)),
                    None,
                )
                if matched is not None:
                    waived_findings.append(
                        FormalFinding(
                            article_id=f.article_id,
                            rule_kind=f.rule_kind,
                            file_path=f.file_path,
                            line=f.line,
                            message=f"[WAIVED by {matched.id} until {matched.expires_at[:10]}] {f.message}",
                        )
                    )
                else:
                    findings.append(f)
        else:
            findings.extend(raw_rule_findings)

        contract_ok, contract_out = (True, "")
        func_ok, func_out = (True, "")
        if run_tests:
            from codeislaw.statutes import list_statutes

            contract_paths = list(self.constitution.secondary_rules.contract_test_paths)
            for st in list_statutes(self.repo_root):
                for vt in st.verification_tests:
                    if vt not in contract_paths:
                        contract_paths.append(vt)
            contract_ok, contract_out = _run_pytest_paths(self.repo_root, contract_paths)
            func_ok, func_out = _run_pytest_paths(self.repo_root, ["tests"])

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        passed = (len(findings) == 0) and contract_ok and func_ok
        return FormalReviewResult(
            passed=passed,
            findings=findings,
            waived_findings=waived_findings,
            active_waiver_ids=active_waiver_ids,
            contract_tests_passed=contract_ok,
            contract_test_output=contract_out,
            functional_tests_passed=func_ok,
            functional_test_output=func_out,
            duration_ms=round(elapsed_ms, 2),
        )
