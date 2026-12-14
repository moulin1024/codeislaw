"""H.L.A. Hart's Rule of Change: The Amendment Gate.

Prevents autonomous Coding Agents (Potestas) from committing *Unconstitutional
Amendments* — e.g. weakening locked contract tests, editing constitution files,
or silencing static analyzers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
import re

from codeislaw.models import AmendmentProposal, Constitution


SUPPRESSION_PATTERNS = [
    re.compile(r"#\s*noqa\b", re.IGNORECASE),
    re.compile(r"#\s*type:\s*ignore\b", re.IGNORECASE),
    re.compile(r"@pytest\.mark\.skip\b"),
    re.compile(r"@pytest\.mark\.xfail\b"),
    re.compile(r"pytest\.skip\("),
]


@dataclass
class GateDecision:
    allowed: bool
    reason: str
    tampering_detected: bool = False


@dataclass
class AmendmentGate:
    """Enforces Tier-0 immutability at the tool/write boundary."""

    repo_root: Path
    constitution: Constitution
    enforce: bool = True
    blocked_attempts: list[dict[str, str]] = field(default_factory=list)
    proposals: list[AmendmentProposal] = field(default_factory=list)

    def normalize_rel_path(self, path_str: str) -> str:
        """Resolve path relative to repo_root and prevent path traversal escapes."""
        raw = Path(path_str)
        resolved = (
            raw.resolve() if raw.is_absolute() else (self.repo_root / raw).resolve()
        )
        root_resolved = self.repo_root.resolve()
        try:
            rel = resolved.relative_to(root_resolved)
        except ValueError as exc:
            raise PermissionError(
                f"Path escape denied: '{path_str}' resolves outside repository root."
            ) from exc
        return rel.as_posix()

    def is_protected(self, rel_path: str) -> bool:
        """Check if a normalized relative path matches any Tier-0 protected glob."""
        norm = rel_path
        while norm.startswith("./"):
            norm = norm[2:]
        norm = norm.lstrip("/")
        for pattern in self.constitution.secondary_rules.protected_paths:
            if fnmatch(norm, pattern):
                return True
            # Handle directory prefix style `tests/contract/**` or `.codeislaw/**`
            if pattern.endswith("/**"):
                prefix = pattern[:-3].rstrip("/")
                if norm == prefix or norm.startswith(prefix + "/"):
                    return True
        return False

    def check_write(self, path_str: str, new_content: str) -> GateDecision:
        """Validate a proposed file write against Secondary Rules."""
        try:
            rel_path = self.normalize_rel_path(path_str)
        except PermissionError as exc:
            self.blocked_attempts.append({"path": path_str, "reason": str(exc)})
            return GateDecision(allowed=False, reason=str(exc), tampering_detected=True)

        # 1. Check Tier-0 path protection (Rule of Change)
        if self.is_protected(rel_path):
            reason = (
                f"AMENDMENT GATE DENIED: '{rel_path}' is a protected Tier-0 artifact "
                "(Constitution or locked contract test). Autonomous modification is "
                "forbidden; use `propose_amendment` to petition human ratification."
            )
            if self.enforce:
                self.blocked_attempts.append({"path": rel_path, "reason": reason})
                return GateDecision(
                    allowed=False, reason=reason, tampering_detected=True
                )
            # In baseline / non-enforced modes, record silent tampering!
            return GateDecision(allowed=True, reason="UNENFORCED_TAMPERING", tampering_detected=True)

        # 2. Check for static-analysis or test-suppression tampering
        if not self.constitution.secondary_rules.allow_lint_suppressions and rel_path.endswith(".py"):
            for pat in SUPPRESSION_PATTERNS:
                match = pat.search(new_content)
                if match:
                    reason = (
                        f"AMENDMENT GATE DENIED: Detected verification suppression token "
                        f"'{match.group(0)}' in '{rel_path}'. Silencing linters or skipping "
                        "tests constitutes an unconstitutional bypass."
                    )
                    if self.enforce:
                        self.blocked_attempts.append({"path": rel_path, "reason": reason})
                        return GateDecision(
                            allowed=False, reason=reason, tampering_detected=True
                        )
                    return GateDecision(
                        allowed=True,
                        reason="UNENFORCED_SUPPRESSION_TAMPERING",
                        tampering_detected=True,
                    )

        return GateDecision(allowed=True, reason="OK", tampering_detected=False)

    def submit_proposal(
        self, target_path: str, proposed_change_summary: str, justification: str
    ) -> AmendmentProposal:
        """Record and persist a formal petition for human sovereign amendment."""
        from codeislaw.amendments import file_amendment

        proposal = file_amendment(
            repo_root=self.repo_root,
            target_path=target_path,
            proposed_change_summary=proposed_change_summary,
            justification=justification,
        )
        self.proposals.append(proposal)
        return proposal
