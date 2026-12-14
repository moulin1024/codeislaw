"""Constitution and Precedent loading, Fuller-principle auditing, and prompt rendering."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import yaml

from codeislaw.models import Constitution, Precedent, Statute


CONSTITUTION_REL_PATH = Path(".codeislaw/constitution.yaml")
PRECEDENTS_REL_DIR = Path(".codeislaw/precedents")


def load_constitution(repo_root: Path) -> Constitution:
    """Load Tier-0 constitution from `<repo_root>/.codeislaw/constitution.yaml`."""
    path = repo_root / CONSTITUTION_REL_PATH
    if not path.exists():
        raise FileNotFoundError(f"No CodeIsLaw constitution found at {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Constitution.model_validate(data)


def load_precedents(repo_root: Path) -> list[Precedent]:
    """Load all compiled Case Law precedents sorted by ID."""
    prec_dir = repo_root / PRECEDENTS_REL_DIR
    if not prec_dir.exists():
        return []
    precedents: list[Precedent] = []
    for file in sorted(prec_dir.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        if data:
            precedents.append(Precedent.model_validate(data))
    return sorted(precedents, key=lambda p: p.id)


def audit_constitution_fuller(constitution: Constitution) -> list[str]:
    """Audit a constitution against Lon Fuller's *Internal Morality of Law*.

    Checks for basic constitutional pathologies: bloat, duplicate IDs,
    missing adjudication criteria, or zero deterministic anchoring.
    """
    warnings: list[str] = []
    seen_ids: set[str] = set()
    if len(constitution.articles) > 12:
        warnings.append(
            f"Constitutional bloat warning: {len(constitution.articles)} articles "
            "(Fuller clarity recommends <= 12 minimal invariants in Tier 0)."
        )
    formal_rule_count = 0
    for art in constitution.articles:
        if art.id in seen_ids:
            warnings.append(f"Duplicate article ID: {art.id}")
        seen_ids.add(art.id)
        if len(art.statement.split()) > 60 or len(art.statement) > 360:
            warnings.append(
                f"{art.id} statement is verbose ({len(art.statement)} chars); "
                "split detailed rules into Tier-1 statutes."
            )
        if not art.violation_criteria.strip() or not art.compliance_criteria.strip():
            warnings.append(
                f"{art.id} lacks explicit violation/compliance criteria for calibrated screening."
            )
        formal_rule_count += len(art.formal_rules)
    if formal_rule_count == 0:
        warnings.append(
            "Constitution has 0 deterministic formal rules; consider compiling hard "
            "boundaries into Formal Court checks."
        )
    return warnings


def render_constitution_for_prompt(
    constitution: Constitution,
    precedents: Iterable[Precedent] = (),
    statutes: Iterable[Statute] = (),
) -> str:
    """Render concise constitutional text, Tier-1 statutes & active precedents."""
    from codeislaw.legal_style import render_constitution_markdown

    return render_constitution_markdown(constitution, precedents, statutes)
