"""Tier-1 Functional Statute Registry (`.codeislaw/statutes/STAT-XXX.yaml`).

Realizes Hans Kelsen's three-tier *Stufenbau* in software engineering & scientific computing:
  - Tier 0 (Constitution): physical conservation laws & axioms (immutable; human amendment only).
  - Tier 1 (Statutes): core functional/algorithmic modules (e.g. core numerical kernels,
    domain rule engines, canonical schemas) that enact Tier-0 law and bind Tier-2 optimizations.
    Agents may propose edits on `bill/*` branches, but touching any registered Tier-1 module
    automatically disables L1 Magistrate fast-path and escalates to L2 Appellate Court.
  - Tier 2 (Regulations): outer glue, I/O, JIT/sharding optimizations (L1 fast-path autonomy).

Security: `.codeislaw/statutes/*.yaml` lives inside `.codeislaw/**` and IS sealed in
`.codeislaw/constitution.sha256` + immutable Git tags, so agents cannot silently repeal
or weaken a statute's normative identity.
"""

from __future__ import annotations

from datetime import datetime, timezone
from fnmatch import fnmatch
from pathlib import Path
import re
from typing import Iterable

import yaml

from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.models import Statute
from codeislaw.seal import SEAL_REL_PATH, create_seal


STATUTES_REL_DIR = Path(".codeislaw/statutes")


def _normalize_rel(path_str: str) -> str:
    norm = path_str.strip()
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def list_statutes(repo_root: Path, include_repealed: bool = False) -> list[Statute]:
    """Load persisted Tier-1 Statutes sorted by ID (active only by default)."""
    s_dir = repo_root / STATUTES_REL_DIR
    if not s_dir.exists():
        return []
    statutes: list[Statute] = []
    for file in sorted(s_dir.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        if data:
            st = Statute.model_validate(data)
            if include_repealed or st.status == "ACTIVE":
                statutes.append(st)
    return sorted(statutes, key=lambda s: s.id)


def _next_statute_id(repo_root: Path) -> str:
    existing = list_statutes(repo_root, include_repealed=True)
    max_num = 0
    for s in existing:
        parts = s.id.split("-")
        if len(parts) == 2 and parts[1].isdigit():
            max_num = max(max_num, int(parts[1]))
    return f"STAT-{max_num + 1:03d}"


def statute_matches_path(statute: Statute, rel_path: str) -> bool:
    """Return True if `rel_path` matches one of `statute.module_paths`."""
    norm = _normalize_rel(rel_path)
    for pattern in statute.module_paths:
        pat = _normalize_rel(pattern)
        if fnmatch(norm, pat):
            return True
        if pat.endswith("/**"):
            prefix = pat[:-3].rstrip("/")
            if norm == prefix or norm.startswith(prefix + "/"):
                return True
    return False


def match_statute_for_path(statutes: Iterable[Statute], rel_path: str) -> Statute | None:
    """Return the first active Tier-1 Statute governing `rel_path`, or None."""
    for st in statutes:
        if st.status == "ACTIVE" and statute_matches_path(st, rel_path):
            return st
    return None


def extract_diff_paths(diff_text: str) -> list[str]:
    """Extract normalized relative file paths modified in a unified `git diff`."""
    paths: set[str] = set()
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"^diff --git a/(.+?) b/(.+)$", line)
            if m:
                paths.add(_normalize_rel(m.group(2)))
        elif line.startswith("+++ b/"):
            paths.add(_normalize_rel(line[len("+++ b/") :]))
        elif line.startswith("--- a/"):
            paths.add(_normalize_rel(line[len("--- a/") :]))
    return sorted(p for p in paths if p and p != "/dev/null")


def find_touched_statutes(
    statutes: Iterable[Statute],
    changed_paths: Iterable[str],
) -> list[Statute]:
    """Return active Tier-1 Statutes whose `module_paths` intersect `changed_paths`."""
    norm_paths = [_normalize_rel(p) for p in changed_paths if p and p.strip()]
    touched: list[Statute] = []
    for st in statutes:
        if st.status != "ACTIVE":
            continue
        if any(statute_matches_path(st, p) for p in norm_paths):
            touched.append(st)
    return touched


def register_statute(
    repo_root: Path,
    title: str,
    module_paths: list[str],
    enacts_articles: list[str],
    normative_contract: str,
    verification_tests: list[str] | None = None,
    require_appellate_on_edit: bool = True,
    sovereign: str = "human_sovereign",
    reseal: bool = True,
) -> Statute:
    """Enact a core functional module as a Tier-1 Statute and re-seal Tier-0 metadata."""
    constitution = load_constitution(repo_root)
    valid_art_ids = {a.id for a in constitution.articles}
    for art_id in enacts_articles:
        if art_id not in valid_art_ids:
            raise ValueError(
                f"Unknown article ID '{art_id}' in enacts_articles. Valid: {sorted(valid_art_ids)}"
            )

    cleaned_paths = [_normalize_rel(p) for p in module_paths if p and p.strip()]
    if not cleaned_paths:
        raise ValueError("Statute registration requires at least one path in `module_paths`.")

    statute = Statute(
        id=_next_statute_id(repo_root),
        title=title.strip(),
        module_paths=cleaned_paths,
        enacts_articles=list(dict.fromkeys(enacts_articles)),
        normative_contract=normative_contract.strip(),
        verification_tests=[_normalize_rel(t) for t in (verification_tests or []) if t.strip()],
        require_appellate_on_edit=require_appellate_on_edit,
        enacted_by=sovereign,
        status="ACTIVE",
    )

    out_dir = repo_root / STATUTES_REL_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{statute.id}.yaml"
    out_path.write_text(
        yaml.safe_dump(statute.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )

    if reseal and (repo_root / SEAL_REL_PATH).exists():
        from codeislaw.bootstrap import render_agents_md

        precs = load_precedents(repo_root)
        all_stats = list_statutes(repo_root)
        if (repo_root / "AGENTS.md").exists():
            (repo_root / "AGENTS.md").write_text(
                render_agents_md(constitution, precs, all_stats), encoding="utf-8"
            )
        create_seal(repo_root, constitution, ratified_by=sovereign)

    return statute


def repeal_statute(
    repo_root: Path,
    statute_id: str,
    sovereign: str = "human_sovereign",
    reseal: bool = True,
) -> Statute:
    """Repeal a Tier-1 Statute (downgrading its modules back to Tier-2) and re-seal."""
    path = repo_root / STATUTES_REL_DIR / f"{statute_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Statute not found: {path}")

    statute = Statute.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    statute.status = "REPEALED"
    statute.repealed_by = sovereign
    statute.repealed_at = datetime.now(timezone.utc).isoformat()
    path.write_text(
        yaml.safe_dump(statute.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )

    if reseal and (repo_root / SEAL_REL_PATH).exists():
        from codeislaw.bootstrap import render_agents_md

        constitution = load_constitution(repo_root)
        precs = load_precedents(repo_root)
        all_stats = list_statutes(repo_root)
        if (repo_root / "AGENTS.md").exists():
            (repo_root / "AGENTS.md").write_text(
                render_agents_md(constitution, precs, all_stats), encoding="utf-8"
            )
        create_seal(repo_root, constitution, ratified_by=sovereign)

    return statute
