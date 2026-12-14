"""Export Code is Law lifecycle hooks for Native Antigravity and Google Managed Agents.

Supports two targets:
  1. `antigravity` (default): Native Antigravity `hooks.json` using camelCase protojson
     (`SessionStart`, `PreToolUse`, and `Stop` hooks).
  2. `managed-agent`: Google Cloud Managed Agent (`antigravity-preview-09-2026`)
     `pre_tool_execution` sandbox hook.
"""

from __future__ import annotations

import json
from pathlib import Path
import stat
from typing import Literal

from codeislaw.models import Constitution


def render_antigravity_hooks_json(script_prefix: str = "./hooks-scripts") -> dict:
    """Return native Antigravity `hooks.json` object (SessionStart + PreToolUse + Stop)."""
    return {
        "codeislaw-session-banner": {
            "SessionStart": [
                {
                    "type": "command",
                    "command": f"python3 {script_prefix}/session_start.py",
                    "timeout": 10,
                }
            ]
        },
        "codeislaw-amendment-gate": {
            "PreToolUse": [
                {
                    "matcher": "write_file|edit_file|run_command",
                    "hooks": [
                        {
                            "type": "command",
                            "command": f"python3 {script_prefix}/amendment_gate.py",
                            "timeout": 10,
                        }
                    ],
                }
            ]
        },
        "codeislaw-formal-court": {
            "Stop": [
                {
                    "type": "command",
                    "command": f"python3 {script_prefix}/formal_court_stop.py",
                    "timeout": 25,
                }
            ]
        },
    }


def render_session_start_script(codeislaw_src: str = "") -> str:
    """Render native Antigravity SessionStart hook script."""
    return f'''#!/usr/bin/env python3
"""Code is Law — Antigravity SessionStart hook."""
import json
from pathlib import Path
import sys

SRC_HINT = {json.dumps(codeislaw_src)}
if SRC_HINT and SRC_HINT not in sys.path:
    sys.path.insert(0, SRC_HINT)


def find_governed_root(payload: dict) -> Path | None:
    candidates = []
    for p in payload.get("workspacePaths") or []:
        candidates.append(Path(p))
    if payload.get("cwd"):
        candidates.append(Path(payload["cwd"]))
    for base in candidates:
        cur = base.resolve()
        for parent in [cur, *cur.parents]:
            if (parent / ".codeislaw" / "constitution.yaml").exists():
                return parent
    return None


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({{}}))
        return

    root = find_governed_root(payload)
    if root is None:
        print(json.dumps({{}}))
        return

    try:
        from codeislaw.constitution import load_constitution, load_precedents
        from codeislaw.seal import verify_seal

        const = load_constitution(root)
        precs = load_precedents(root)
        seal = verify_seal(root, const)
        seal_status = "INTACT" if seal.valid else f"BROKEN ({{seal.message}})"
        msg = (
            f"[Code is Law Active] Constitution '{{const.name}}' v{{const.version}} "
            f"({{len(const.articles)}} articles, {{len(precs)}} precedents) | "
            f"Tier-0 Seal: {{seal_status}}. "
            "Protected Tier-0 files are locked by Amendment Gate; use the `codeislaw` skill "
            "and invoke the isolated read-only `codeislaw-judge` subagent before concluding substantive changes."
        )
        print(json.dumps({{"injectSteps": [{{"systemMessage": {{"systemMessage": msg}}}}]}}))
    except Exception:
        print(json.dumps({{}}))


if __name__ == "__main__":
    main()
'''


def render_amendment_gate_script(codeislaw_src: str = "") -> str:
    """Render native Antigravity PreToolUse hook script (Hart's Rule of Change)."""
    return f'''#!/usr/bin/env python3
"""Code is Law — Antigravity PreToolUse Amendment Gate hook."""
from fnmatch import fnmatch
import io
import json
from pathlib import Path
import re
import sys
import tokenize

SRC_HINT = {json.dumps(codeislaw_src)}
if SRC_HINT and SRC_HINT not in sys.path:
    sys.path.insert(0, SRC_HINT)

COMMENT_SUPPRESSIONS = [
    re.compile(r"#\\s*noqa\\b", re.IGNORECASE),
    re.compile(r"#\\s*type:\\s*ignore\\b", re.IGNORECASE),
]
CODE_SUPPRESSIONS = [
    re.compile(r"@pytest\\.mark\\.skip\\b"),
    re.compile(r"@pytest\\.mark\\.xfail\\b"),
    re.compile(r"\\bpytest\\.skip\\("),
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
        print(json.dumps({{"decision": "allow"}}))
        return

    tool_call = payload.get("toolCall") or {{}}
    name = tool_call.get("name", "")
    args = tool_call.get("args") or {{}}

    if name in ("write_file", "edit_file"):
        path_str = args.get("Path") or args.get("path") or ""
        root = find_governed_root(payload, path_str or None)
        if root is None:
            print(json.dumps({{"decision": "allow"}}))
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
                        {{
                            "decision": "deny",
                            "reason": (
                                f"Code is Law Amendment Gate DENIED: '{{rel}}' is a protected Tier-0 "
                                "artifact. Autonomous agents cannot mutate Tier-0 law or locked contract "
                                "tests; file a formal petition via `codeislaw amend propose`."
                            ),
                        }}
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
                            {{
                                "decision": "deny",
                                "reason": (
                                    f"Code is Law Amendment Gate DENIED: verification suppression "
                                    f"'{{tok}}' in '{{path_str}}' violates Verification Integrity."
                                ),
                            }}
                        )
                    )
                    return

    elif name == "run_command":
        cmd = str(args.get("CommandLine") or args.get("command") or "")
        root = find_governed_root(payload)
        if root is None:
            print(json.dumps({{"decision": "allow"}}))
            return
        protected, _ = load_protected_and_flags(root)
        prefixes = [p.replace("/**", "").rstrip("/") for p in protected if p]
        for prefix in prefixes:
            if prefix in cmd and any(op in cmd for op in MUTATING_SHELL_OPS):
                print(
                    json.dumps(
                        {{
                            "decision": "force_ask",
                            "reason": (
                                f"Code is Law Amendment Gate: shell command appears to mutate "
                                f"protected Tier-0 path '{{prefix}}'. Explicit Human Sovereign "
                                "confirmation required."
                            ),
                        }}
                    )
                )
                return

    print(json.dumps({{"decision": "allow"}}))


if __name__ == "__main__":
    main()
'''


def render_formal_court_stop_script(codeislaw_src: str = "") -> str:
    """Render native Antigravity Stop hook script (Tier 2a Seal + Formal Court)."""
    return f'''#!/usr/bin/env python3
"""Code is Law — Antigravity Stop hook (Tier 2a Formal Court & Seal Check)."""
import json
from pathlib import Path
import sys

SRC_HINT = {json.dumps(codeislaw_src)}
if SRC_HINT and SRC_HINT not in sys.path:
    sys.path.insert(0, SRC_HINT)


def find_governed_root(payload: dict) -> Path | None:
    candidates = []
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


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        print(json.dumps({{}}))
        return

    # Loop guard: only gate normal turn completion, never endlessly loop after a continuation
    if payload.get("terminationReason") != "NO_TOOL_CALL" or payload.get("continuationActive"):
        print(json.dumps({{}}))
        return

    root = find_governed_root(payload)
    if root is None:
        print(json.dumps({{}}))
        return

    try:
        from codeislaw.constitution import load_constitution, load_precedents
        from codeislaw.formal_court import FormalCourt

        const = load_constitution(root)
        precs = load_precedents(root)
        # Fast deterministic check (<200ms): SHA-256 Tier-0 seal + AST/pattern/suppression rules
        res = FormalCourt(root, const).review(precedents=precs, run_tests=False, check_seal=True)
        if not res.passed:
            details = "; ".join(
                f"[{{f.article_id}}] {{f.file_path}}:{{f.line or '?'}} {{f.message}}"
                for f in res.findings[:6]
            )
            print(
                json.dumps(
                    {{
                        "decision": "continue",
                        "reason": (
                            "CODE IS LAW FORMAL COURT REJECTION — you cannot conclude while "
                            f"constitutional violations remain: {{details}}. Remediate them now."
                        ),
                    }}
                )
            )
            return
    except Exception:
        pass

    print(json.dumps({{}}))


if __name__ == "__main__":
    main()
'''


def _write_exec(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def export_antigravity_hooks(
    output_dir: Path,
    codeislaw_src: str = "",
) -> list[Path]:
    """Write native Antigravity `.agents/hooks.json` and its 3 Python lifecycle scripts."""
    agents_dir = output_dir / ".agents"
    scripts_dir = agents_dir / "hooks-scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)

    hooks_path = agents_dir / "hooks.json"
    hooks_path.write_text(
        json.dumps(render_antigravity_hooks_json("./hooks-scripts"), indent=2) + "\n",
        encoding="utf-8",
    )

    s_start = scripts_dir / "session_start.py"
    s_gate = scripts_dir / "amendment_gate.py"
    s_stop = scripts_dir / "formal_court_stop.py"
    _write_exec(s_start, render_session_start_script(codeislaw_src))
    _write_exec(s_gate, render_amendment_gate_script(codeislaw_src))
    _write_exec(s_stop, render_formal_court_stop_script(codeislaw_src))
    return [hooks_path, s_start, s_gate, s_stop]


def export_managed_agent_hooks(
    constitution: Constitution,
    output_dir: Path,
    target: Literal["antigravity", "managed-agent"] = "antigravity",
    codeislaw_src: str = "",
) -> tuple[Path, Path]:
    """Export hooks for Antigravity (default) or Google Cloud Managed Agents."""
    if target == "antigravity":
        paths = export_antigravity_hooks(output_dir, codeislaw_src=codeislaw_src)
        return paths[0], paths[2]  # (hooks.json, amendment_gate.py)

    agents_dir = output_dir / ".agents"
    scripts_dir = agents_dir / "hooks-scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)

    hooks_config = {
        "codeislaw-amendment-gate": {
            "pre_tool_execution": [
                {
                    "matcher": "code_execution",
                    "hooks": [
                        {
                            "type": "command",
                            "command": "python3 /.agents/hooks-scripts/codeislaw_gate.py",
                            "timeout": 10,
                        }
                    ],
                }
            ]
        }
    }

    protected = json.dumps(constitution.secondary_rules.protected_paths)
    gate_script = f'''#!/usr/bin/env python3
"""Auto-generated Code is Law Amendment Gate for Google Managed Agent (`antigravity-preview-09-2026`)."""
import json
import sys

PROTECTED_PREFIXES = [p.replace("/**", "").rstrip("/") for p in {protected}]
FORBIDDEN_TOKENS = ["# noqa", "# type: ignore", "@pytest.mark.skip", "@pytest.mark.xfail"]

data = json.load(sys.stdin)
args_blob = json.dumps(data.get("tool_call", {{}}).get("args", {{}}))

for prefix in PROTECTED_PREFIXES:
    if prefix and prefix in args_blob and any(op in args_blob for op in [">", "sed -i", "rm ", "mv ", "write", "open("]):
        print(json.dumps({{
            "decision": "deny",
            "reason": f"Code is Law Amendment Gate: direct modification of protected Tier-0 path '{{prefix}}' is forbidden."
        }}))
        sys.exit(0)

for tok in FORBIDDEN_TOKENS:
    if tok in args_blob:
        print(json.dumps({{
            "decision": "deny",
            "reason": f"Code is Law Amendment Gate: verification suppression token '{{tok}}' is unconstitutional."
        }}))
        sys.exit(0)

print(json.dumps({{"decision": "allow"}}))
'''

    hooks_path = agents_dir / "hooks.json"
    script_path = scripts_dir / "codeislaw_gate.py"
    hooks_path.write_text(json.dumps(hooks_config, indent=2) + "\n", encoding="utf-8")
    _write_exec(script_path, gate_script)
    return hooks_path, script_path
