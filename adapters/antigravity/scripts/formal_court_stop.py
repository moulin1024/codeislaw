#!/usr/bin/env python3
"""Code is Law — Antigravity Stop hook (Tier 2a Formal Court & Seal Check)."""
import json
from pathlib import Path
import sys

SRC_HINT = ""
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
        print(json.dumps({}))
        return

    # Loop guard: only gate normal turn completion, never endlessly loop after a continuation
    if payload.get("terminationReason") != "NO_TOOL_CALL" or payload.get("continuationActive"):
        print(json.dumps({}))
        return

    root = find_governed_root(payload)
    if root is None:
        print(json.dumps({}))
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
                f"[{f.article_id}] {f.file_path}:{f.line or '?'} {f.message}"
                for f in res.findings[:6]
            )
            print(
                json.dumps(
                    {
                        "decision": "continue",
                        "reason": (
                            "CODE IS LAW FORMAL COURT REJECTION — you cannot conclude while "
                            f"constitutional violations remain: {details}. Remediate them now."
                        ),
                    }
                )
            )
            return
    except Exception:
        pass

    print(json.dumps({}))


if __name__ == "__main__":
    main()
