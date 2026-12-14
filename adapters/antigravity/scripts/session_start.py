#!/usr/bin/env python3
"""Code is Law — Antigravity SessionStart hook."""
import json
from pathlib import Path
import sys

SRC_HINT = ""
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
        print(json.dumps({}))
        return

    root = find_governed_root(payload)
    if root is None:
        print(json.dumps({}))
        return

    try:
        from codeislaw.constitution import load_constitution, load_precedents
        from codeislaw.seal import verify_seal

        const = load_constitution(root)
        precs = load_precedents(root)
        seal = verify_seal(root, const)
        seal_status = "INTACT" if seal.valid else f"BROKEN ({seal.message})"
        msg = (
            f"[Code is Law Active] Constitution '{const.name}' v{const.version} "
            f"({len(const.articles)} articles, {len(precs)} precedents) | "
            f"Tier-0 Seal: {seal_status}. "
            "Protected Tier-0 files are locked by Amendment Gate; use the `codeislaw` skill "
            "and invoke the isolated read-only `codeislaw-judge` subagent before concluding substantive changes."
        )
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}))
    except Exception:
        print(json.dumps({}))


if __name__ == "__main__":
    main()
