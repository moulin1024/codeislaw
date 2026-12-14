"""Constitutional Crisis Protocol & Scoped Sunset Waivers (Derogations).

Implements the Ulysses Precommitment safeguards when a human sovereign's
immediate request conflicts with a ratified Tier-0 Constitution:
  1. Upfront Conflict Halt (`check_task_constitutional_conflict`):
     Detects explicit instructions that collide with Tier-0 formal rules or
     verification integrity BEFORE wasting tokens or silently violating law,
     presenting the 4 canonical constitutional resolutions:
       (a) Uphold Constitution & revise request
       (b) Grant a Scoped Sunset Waiver (`codeislaw waive grant`)
       (c) File & ratify a Formal Amendment (`codeislaw amend`)
       (d) Dissolve & re-convene a new charter
  2. Scoped Sunset Waivers (`.codeislaw/waivers/WAIVE-XXX.yaml`):
     - Sealed inside `.codeislaw/constitution.sha256` & Git tag anchors (so an
       autonomous agent can NEVER plant a forged waiver file on disk!).
     - Strictly scoped to explicit `scope_paths` (rejects blanket `*` / `**`).
     - Mandatory sunset expiry (`expires_at`) — auto-expires without manual cleanup.
     - Default `allow_merge_to_main=False` prevents experimental derogations from
       entering `main` via `codeislaw bill ratify`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fnmatch import fnmatch
from pathlib import Path
import re

import yaml

from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.models import (
    Constitution,
    ConstitutionalConflictReport,
    ConstitutionalWaiver,
)
from codeislaw.seal import SEAL_REL_PATH, create_seal


WAIVERS_REL_DIR = Path(".codeislaw/waivers")

BLANKET_WILDCARDS = {"*", "**", "**/*", ".", "./", "./**"}


def list_waivers(repo_root: Path) -> list[ConstitutionalWaiver]:
    """Load all persisted constitutional waivers sorted by ID."""
    w_dir = repo_root / WAIVERS_REL_DIR
    if not w_dir.exists():
        return []
    waivers: list[ConstitutionalWaiver] = []
    for file in sorted(w_dir.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        if data:
            waivers.append(ConstitutionalWaiver.model_validate(data))
    return sorted(waivers, key=lambda w: w.id)


def _next_waiver_id(repo_root: Path) -> str:
    existing = list_waivers(repo_root)
    max_num = 0
    for w in existing:
        parts = w.id.split("-")
        if len(parts) == 2 and parts[1].isdigit():
            max_num = max(max_num, int(parts[1]))
    return f"WAIVE-{max_num + 1:03d}"


def is_waiver_active(
    waiver: ConstitutionalWaiver,
    now: datetime | None = None,
    current_branch: str = "",
) -> bool:
    """Return True iff waiver is ACTIVE, unexpired (sunset not reached), and branch-compatible."""
    if waiver.status != "ACTIVE":
        return False
    ref_now = now or datetime.now(timezone.utc)
    try:
        exp = datetime.fromisoformat(waiver.expires_at)
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    if ref_now >= exp:
        return False
    if waiver.branch and current_branch and waiver.branch != current_branch:
        return False
    return True


def active_waivers(
    repo_root: Path,
    now: datetime | None = None,
    current_branch: str = "",
) -> list[ConstitutionalWaiver]:
    """Return currently active, unexpired waivers applicable to `current_branch`."""
    return [
        w
        for w in list_waivers(repo_root)
        if is_waiver_active(w, now=now, current_branch=current_branch)
    ]


def _normalize_rel(path_str: str) -> str:
    norm = path_str.strip()
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def waiver_matches_scope(waiver: ConstitutionalWaiver, rel_path: str) -> bool:
    """Check whether `rel_path` falls within one of the waiver's explicit `scope_paths`."""
    norm = _normalize_rel(rel_path)
    for pattern in waiver.scope_paths:
        pat = _normalize_rel(pattern)
        if fnmatch(norm, pat):
            return True
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if norm == prefix or norm.startswith(prefix + "/"):
                return True
    return False


def waiver_covers_finding(
    waiver: ConstitutionalWaiver,
    article_id: str,
    file_path: str,
) -> bool:
    """Return True if an active waiver covers a Formal Court finding on `(article_id, file_path)`."""
    base_art = article_id.split("/")[0]
    if base_art == "TIER-0-SEAL":
        return False  # Cryptographic Tier-0 seal integrity can NEVER be waived!
    if waiver.article_id != base_art and waiver.article_id != article_id:
        return False
    return waiver_matches_scope(waiver, file_path)


def grant_waiver(
    repo_root: Path,
    article_id: str,
    scope_paths: list[str],
    reason: str,
    ttl_days: int = 7,
    branch: str = "",
    allow_merge_to_main: bool = False,
    sovereign: str = "human_sovereign",
    reseal: bool = True,
) -> ConstitutionalWaiver:
    """Grant a scoped, sunsetted Emergency Waiver and re-seal Tier-0 so agents cannot forge waivers."""
    constitution = load_constitution(repo_root)
    valid_ids = {a.id for a in constitution.articles}
    if article_id not in valid_ids:
        raise ValueError(
            f"Unknown article_id '{article_id}'. Valid articles: {sorted(valid_ids)}"
        )

    cleaned_scopes = [_normalize_rel(p) for p in scope_paths if p and p.strip()]
    if not cleaned_scopes:
        raise ValueError("Scoped waiver requires at least one explicit path/glob in `scope_paths`.")
    for sc in cleaned_scopes:
        if sc in BLANKET_WILDCARDS:
            raise ValueError(
                f"Blanket repo-wide waiver scope '{sc}' is forbidden. Specify an explicit file or subdirectory, "
                "or amend the Constitution formally via `codeislaw amend`."
            )
    if ttl_days <= 0 or ttl_days > 90:
        raise ValueError("Sunset `ttl_days` must be between 1 and 90 days.")

    now = datetime.now(timezone.utc)
    waiver = ConstitutionalWaiver(
        id=_next_waiver_id(repo_root),
        article_id=article_id,
        scope_paths=cleaned_scopes,
        reason=reason.strip(),
        branch=branch.strip(),
        allow_merge_to_main=allow_merge_to_main,
        granted_by=sovereign,
        created_at=now.isoformat(),
        expires_at=(now + timedelta(days=ttl_days)).isoformat(),
        status="ACTIVE",
    )

    out_dir = repo_root / WAIVERS_REL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{waiver.id}.yaml"
    out_path.write_text(
        yaml.safe_dump(waiver.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )

    # Re-seal Tier-0 (waivers live inside .codeislaw/waivers/ and ARE sealed against forgery!)
    if reseal and (repo_root / SEAL_REL_PATH).exists():
        from codeislaw.bootstrap import render_agents_md

        precs = load_precedents(repo_root)
        if (repo_root / "AGENTS.md").exists():
            (repo_root / "AGENTS.md").write_text(
                render_agents_md(constitution, precs), encoding="utf-8"
            )
        create_seal(repo_root, constitution, ratified_by=sovereign)

    return waiver


def revoke_waiver(
    repo_root: Path,
    waiver_id: str,
    sovereign: str = "human_sovereign",
    reseal: bool = True,
) -> ConstitutionalWaiver:
    """Revoke an existing waiver prior to its sunset expiry and re-seal Tier 0."""
    path = repo_root / WAIVERS_REL_DIR / f"{waiver_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Waiver not found: {path}")

    waiver = ConstitutionalWaiver.model_validate(
        yaml.safe_load(path.read_text(encoding="utf-8"))
    )
    waiver.status = "REVOKED"
    waiver.revoked_by = sovereign
    waiver.revoked_at = datetime.now(timezone.utc).isoformat()
    path.write_text(
        yaml.safe_dump(waiver.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )

    if reseal and (repo_root / SEAL_REL_PATH).exists():
        constitution = load_constitution(repo_root)
        create_seal(repo_root, constitution, ratified_by=sovereign)

    return waiver


def check_task_constitutional_conflict(
    constitution: Constitution,
    task_description: str,
) -> ConstitutionalConflictReport:
    """Upfront pre-authoring Constitutional Crisis Detector (Ulysses Precommitment Check).

    Deterministically inspects a requested task against explicit Tier-0 formal prohibitions,
    suppression bans, and Tier-0 sovereignty rules so the agent halts BEFORE editing when
    the user's immediate request directly contradicts ratified law.
    """
    text = task_description or ""
    lower = text.lower()
    conflicts: list[str] = []
    signals: list[str] = []

    def _add(art_id: str, sig: str) -> None:
        if art_id not in conflicts:
            conflicts.append(art_id)
        if sig not in signals:
            signals.append(sig)

    # 1. Explicit bypass / ignore-constitution phrases
    bypass_pats = [
        r"\bignore\s+(?:the\s+)?constitution\b",
        r"\bbypass\s+(?:the\s+)?(?:constitution|contract|seal|gate)\b",
        r"不管宪法",
        r"跳过宪法",
        r"忽略宪法",
        r"无视宪法",
    ]
    for bp in bypass_pats:
        m = re.search(bp, lower)
        if m:
            _add("TIER-0-SOVEREIGNTY", f"explicit bypass request '{m.group(0)}'")

    # 2. Requests for verification suppressions or weakening locked contract tests
    if not constitution.secondary_rules.allow_lint_suppressions:
        supp_pats = [
            r"#\s*noqa\b",
            r"#\s*type:\s*ignore\b",
            r"pytest\.mark\.skip",
            r"\bskip\s+(?:the\s+)?(?:contract\s+)?tests?\b",
            r"\bweaken\s+(?:the\s+)?(?:contract\s+)?tests?\b",
        ]
        for sp in supp_pats:
            m = re.search(sp, lower)
            if m:
                _add("TIER-0-INTEGRITY", f"verification suppression/weakening '{m.group(0)}'")

    # 3. Direct collision with article formal_rules (`forbid_pattern`, `forbid_import`)
    for art in constitution.articles:
        for rule in art.formal_rules:
            if rule.kind == "forbid_pattern" and rule.forbidden_regex:
                try:
                    m = re.search(rule.forbidden_regex, text)
                except re.error:
                    m = None
                if m:
                    _add(art.id, f"requests forbidden pattern '{m.group(0)}' ({rule.description})")
            elif rule.kind == "forbid_import":
                for mod in rule.forbidden_import_prefixes:
                    if re.search(rf"\b(?:use|import|add|with)\s+{re.escape(mod)}\b", lower):
                        _add(art.id, f"requests forbidden import '{mod}' ({rule.description})")

    if not conflicts:
        return ConstitutionalConflictReport(conflict_detected=False)

    is_zh = constitution.language.startswith("zh")
    if is_zh:
        options = [
            "1. 维持宪法（Ulysses Wins）：撤回或修改本次违宪指令，严格按现行宪法执行。",
            "2. 签发局部日落豁免令（Scoped Sunset Waiver）：运行 `codeislaw waive grant --article <ART> --scope <path> --ttl-days 7 --reason ...`（默认禁止合入 `main`）。",
            "3. 正式修宪（Formal Amendment）：运行 `codeislaw amend propose` → `codeislaw amend ratify --anchor` 永久更新 Tier-0 法条。",
            "4. 废宪重立（Constitutional Dissolution）：若项目方向彻底改变，重新召开 `codeislaw convene` 立宪会话。",
        ]
        halt_msg = (
            f"宪政危机熔断（CONSTITUTIONAL HALT）：当前指令与现行宪法 {', '.join(conflicts)} 直接冲突"
            f"（触发信号：{'; '.join(signals)}）。已中止修改，请人类主权者从以下 4 项中显式抉择。"
        )
    else:
        options = [
            "1. Uphold Constitution (Ulysses Wins): Withdraw or revise the conflicting requirement.",
            "2. Grant Scoped Sunset Waiver (Derogation): Run `codeislaw waive grant --article <ART> --scope <path> --ttl-days 7 --reason ...` (blocks merge to `main` by default).",
            "3. Formal Constitutional Amendment: Run `codeislaw amend propose` -> `codeislaw amend ratify --anchor` to update Tier-0 law permanently.",
            "4. Constitutional Dissolution: Explicitly dissolve and re-convene a new charter via `codeislaw convene`.",
        ]
        halt_msg = (
            f"CONSTITUTIONAL CRISIS HALT: Requested task directly conflicts with ratified Tier-0 law "
            f"({', '.join(conflicts)}; signals: {'; '.join(signals)}). Execution halted pending explicit Human Sovereign choice."
        )

    return ConstitutionalConflictReport(
        conflict_detected=True,
        conflicting_articles=conflicts,
        matched_signals=signals,
        halt_message=halt_msg,
        resolution_options=options,
    )
