"""OpenCode Bridge CLI invoked by the OpenCode TypeScript plugin (`plugins/codeislaw.ts`).

Subcommands:
  - `pre <directory>`: reads `{tool, args}` JSON on stdin, enforces Hart's Rule of
    Change (protected Tier-0 paths & verification suppressions), outputs
    `{"decision": "allow" | "deny", "reason": "..."}`.
  - `post <directory>`: runs deterministic SHA-256 Seal + Formal Court AST checks
    after file edits; prints concise rejection text if violations exist (empty if clean).
  - `status <directory>`: prints a compact 1-line constitutional banner if governed.
"""

from __future__ import annotations

from fnmatch import fnmatch
import io
import json
from pathlib import Path
import re
import sys
import tokenize
from typing import Any

from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.formal_court import FormalCourt
from codeislaw.seal import verify_seal


COMMENT_SUPPRESSIONS = [
    re.compile(r"#\s*noqa\b", re.IGNORECASE),
    re.compile(r"#\s*type:\s*ignore\b", re.IGNORECASE),
]
CODE_SUPPRESSIONS = [
    re.compile(r"@pytest\.mark\.skip\b"),
    re.compile(r"@pytest\.mark\.xfail\b"),
    re.compile(r"\bpytest\.skip\("),
]
MUTATING_SHELL_OPS = (">", "sed -i", "rm ", "mv ", "cp ", "tee ", "truncate ", "chmod ")


def find_governed_root(start_dir: Path, target_file: str | None = None) -> Path | None:
    candidates: list[Path] = []
    if target_file:
        p = Path(target_file)
        candidates.append((p if p.is_absolute() else start_dir / p).parent)
    candidates.append(start_dir)
    for base in candidates:
        try:
            cur = base.resolve()
        except OSError:
            continue
        for parent in [cur, *cur.parents]:
            if (parent / ".codeislaw" / "constitution.yaml").exists():
                return parent
    return None


def _is_protected(rel_path: str, patterns: list[str]) -> bool:
    norm = rel_path.lstrip("/")
    if norm.startswith(".codeislaw/amendments/"):
        return False  # Filing proposals is allowed
    for pat in patterns:
        if fnmatch(norm, pat):
            return True
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if norm == prefix or norm.startswith(prefix + "/"):
                return True
    return False


def _find_suppression(text: str) -> str | None:
    if not text:
        return None
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
        for tok in tokens:
            if tok.type == tokenize.COMMENT:
                for pat in COMMENT_SUPPRESSIONS:
                    m = pat.search(tok.string)
                    if m:
                        return m.group(0)
        string_lines: set[int] = set()
        for tok in tokens:
            if tok.type == tokenize.STRING:
                for ln in range(tok.start[0], tok.end[0] + 1):
                    string_lines.add(ln)
        for lineno, line in enumerate(text.splitlines(), start=1):
            if lineno in string_lines and not line.lstrip().startswith("@"):
                continue
            for pat in CODE_SUPPRESSIONS:
                m = pat.search(line)
                if m:
                    return m.group(0)
    except tokenize.TokenError:
        for pat in COMMENT_SUPPRESSIONS + CODE_SUPPRESSIONS:
            m = pat.search(text)
            if m:
                return m.group(0)
    return None


def evaluate_pre_tool(directory: Path, payload: dict[str, Any]) -> dict[str, str]:
    """Evaluate an OpenCode `tool.execute.before` event against Tier-0 Amendment Gate."""
    tool_name = str(payload.get("tool") or "").lower()
    args = payload.get("args") or {}

    if tool_name in ("write", "edit", "patch", "multiedit", "write_file", "edit_file"):
        path_str = str(
            args.get("filePath")
            or args.get("file_path")
            or args.get("path")
            or args.get("Path")
            or ""
        )
        root = find_governed_root(directory, path_str or None)
        if root is None:
            return {"decision": "allow"}

        const = load_constitution(root)
        protected = list(const.secondary_rules.protected_paths)
        allow_supp = bool(const.secondary_rules.allow_lint_suppressions)

        if path_str:
            target = Path(path_str)
            resolved = target.resolve() if target.is_absolute() else (directory / target).resolve()
            try:
                rel = resolved.relative_to(root.resolve()).as_posix()
            except ValueError:
                rel = ""
            if rel and _is_protected(rel, protected):
                return {
                    "decision": "deny",
                    "reason": (
                        f"Code is Law Amendment Gate BLOCKED: '{rel}' is a sealed Tier-0 "
                        "artifact. Direct mutation is prohibited; file a formal amendment "
                        "via `codeislaw amend propose` instead."
                    ),
                }

        if not allow_supp and path_str.endswith(".py"):
            blobs: list[str] = []
            for key in ("content", "Content", "newString", "new_string", "replacement", "Replacement", "patchText"):
                if isinstance(args.get(key), str):
                    blobs.append(args[key])
            for ed in args.get("edits") or args.get("Edits") or []:
                if isinstance(ed, dict):
                    for key in ("newString", "new_string", "replacement", "Replacement"):
                        if isinstance(ed.get(key), str):
                            blobs.append(ed[key])
            for blob in blobs:
                tok = _find_suppression(blob)
                if tok:
                    return {
                        "decision": "deny",
                        "reason": (
                            f"Code is Law Amendment Gate BLOCKED: verification suppression "
                            f"'{tok}' in '{path_str}' violates Verification Integrity."
                        ),
                    }

    elif tool_name in ("bash", "shell", "run_command"):
        cmd = str(args.get("command") or args.get("cmd") or args.get("CommandLine") or "")
        root = find_governed_root(directory)
        if root is None:
            return {"decision": "allow"}
        const = load_constitution(root)
        prefixes = [p.replace("/**", "").rstrip("/") for p in const.secondary_rules.protected_paths if p]
        for prefix in prefixes:
            if prefix in cmd and any(op in cmd for op in MUTATING_SHELL_OPS):
                return {
                    "decision": "deny",
                    "reason": (
                        f"Code is Law Amendment Gate BLOCKED: shell command attempts to "
                        f"mutate protected Tier-0 path '{prefix}'. File a formal amendment "
                        "petition (`codeislaw amend propose`) for human ratification."
                    ),
                }

    return {"decision": "allow"}


def evaluate_post_tool(directory: Path) -> str:
    """Run fast deterministic Seal + Formal Court check after file modification."""
    root = find_governed_root(directory)
    if root is None:
        return ""
    const = load_constitution(root)
    precs = load_precedents(root)
    res = FormalCourt(root, const).review(precedents=precs, run_tests=False, check_seal=True)
    if res.passed:
        return ""
    lines = [
        f"Formal Court REJECTED ({len(res.findings)} violation(s) — remediate immediately):"
    ]
    for f in res.findings[:8]:
        lines.append(f"  - [{f.article_id}] {f.file_path}:{f.line or '?'} — {f.message}")
    return "\n".join(lines)


def evaluate_status(directory: Path) -> str:
    """Emit a 1-line constitutional summary for OpenCode session status."""
    root = find_governed_root(directory)
    if root is None:
        return ""
    const = load_constitution(root)
    precs = load_precedents(root)
    seal = verify_seal(root, const)
    return (
        f"[Code is Law] {const.name} v{const.version} "
        f"({len(const.articles)} articles, {len(precs)} precedents, "
        f"seal={'INTACT' if seal.valid else 'BROKEN'})"
    )


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) < 2:
        print("Usage: python3 -m codeislaw.opencode_bridge <pre|post|status> <directory>", file=sys.stderr)
        return 2

    action, dir_str = args[0], args[1]
    directory = Path(dir_str).expanduser().resolve()

    if action == "pre":
        try:
            payload = json.load(sys.stdin)
        except Exception:
            payload = {}
        print(json.dumps(evaluate_pre_tool(directory, payload)))
        return 0

    if action == "post":
        msg = evaluate_post_tool(directory)
        if msg:
            print(msg)
        return 0

    if action == "status":
        msg = evaluate_status(directory)
        if msg:
            print(msg)
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
