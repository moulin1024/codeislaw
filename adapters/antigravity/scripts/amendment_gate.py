#!/usr/bin/env python3
"""Code is Law — Antigravity PreToolUse Amendment Gate hook."""
from fnmatch import fnmatch
import io
import json
from pathlib import Path
import re
import sys
import tokenize

SRC_HINT = ""
if SRC_HINT and SRC_HINT not in sys.path:
    sys.path.insert(0, SRC_HINT)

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


def find_governed_root(payload: dict, file_path: str | None = None) -> Path | None:
    candidates = []
    if file_path:
        candidates.append(Path(file_path).parent)
    if payload.get("cwd"):
        candidates.append(Path(payload["cwd"]))
    for p in payload.get("workspacePaths") or []:
        candidates.append(Path(p))
    for base in candidates:
        try:
            cur = base.resolve()
        except OSError:
            continue
        for parent in [cur, *cur.parents]:
            if (parent / ".codeislaw" / "constitution.yaml").exists():
                return parent
    return None


def is_protected_path(rel_path: str, protected_patterns: list[str]) -> bool:
    norm = rel_path.lstrip("/")
    if norm.startswith(".codeislaw/amendments/"):
        return False  # Filing amendment proposals is explicitly permitted
    for pattern in protected_patterns:
        if fnmatch(norm, pattern):
            return True
        if pattern.endswith("/**"):
            prefix = pattern[:-3].rstrip("/")
            if norm == prefix or norm.startswith(prefix + "/"):
                return True
    return False


def find_suppression_token(text: str) -> str | None:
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
        string_lines = set()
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


def load_protected_and_flags(root: Path) -> tuple[list[str], bool]:
    try:
        from codeislaw.constitution import load_constitution

        const = load_constitution(root)
        return (
            list(const.secondary_rules.protected_paths),
            bool(const.secondary_rules.allow_lint_suppressions),
        )
    except Exception:
        return ([".codeislaw/**", "tests/contract/**"], False)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({"decision": "allow"}))
        return

    tool_call = payload.get("toolCall") or {}
    name = tool_call.get("name", "")
    args = tool_call.get("args") or {}

    if name in ("write_file", "edit_file"):
        path_str = args.get("Path") or args.get("path") or ""
        root = find_governed_root(payload, path_str or None)
        if root is None:
            print(json.dumps({"decision": "allow"}))
            return

        protected, allow_suppressions = load_protected_and_flags(root)
        if path_str:
            try:
                rel = Path(path_str).resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                rel = ""
            if rel and is_protected_path(rel, protected):
                print(
                    json.dumps(
                        {
                            "decision": "deny",
                            "reason": (
                                f"Code is Law Amendment Gate DENIED: '{rel}' is a protected Tier-0 "
                                "artifact. Autonomous agents cannot mutate Tier-0 law or locked contract "
                                "tests; file a formal petition via `codeislaw amend propose`."
                            ),
                        }
                    )
                )
                return

        if not allow_suppressions and path_str.endswith(".py"):
            blobs = []
            if isinstance(args.get("Content"), str):
                blobs.append(args["Content"])
            if isinstance(args.get("Replacement"), str):
                blobs.append(args["Replacement"])
            for ed in args.get("Edits") or []:
                if isinstance(ed, dict) and isinstance(ed.get("Replacement"), str):
                    blobs.append(ed["Replacement"])
            for blob in blobs:
                tok = find_suppression_token(blob)
                if tok:
                    print(
                        json.dumps(
                            {
                                "decision": "deny",
                                "reason": (
                                    f"Code is Law Amendment Gate DENIED: verification suppression "
                                    f"'{tok}' in '{path_str}' violates Verification Integrity."
                                ),
                            }
                        )
                    )
                    return

    elif name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        root = find_governed_root(payload)
        if root is None:
            print(json.dumps({"decision": "allow"}))
            return
        protected, _ = load_protected_and_flags(root)
        prefixes = [p.replace("/**", "").rstrip("/") for p in protected if p]
        for prefix in prefixes:
            if prefix in cmd and any(op in cmd for op in MUTATING_SHELL_OPS):
                print(
                    json.dumps(
                        {
                            "decision": "force_ask",
                            "reason": (
                                f"Code is Law Amendment Gate: shell command appears to mutate "
                                f"protected Tier-0 path '{prefix}'. Explicit Human Sovereign "
                                "confirmation required."
                            ),
                        }
                    )
                )
                return

    print(json.dumps({"decision": "allow"}))


if __name__ == "__main__":
    main()
