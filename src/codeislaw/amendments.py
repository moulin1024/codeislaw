"""Formal Constitutional Amendment Lifecycle (`.codeislaw/amendments/`).

Coding agents may file proposals when they believe a Tier-0 article or locked
contract test must change, but only a human sovereign may ratify or reject them
and re-issue the cryptographic seal.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import yaml

from codeislaw.constitution import load_constitution, load_precedents
from codeislaw.hooks_export import export_managed_agent_hooks
from codeislaw.models import AmendmentProposal
from codeislaw.seal import create_seal


AMENDMENTS_REL_DIR = Path(".codeislaw/amendments")


def list_amendments(repo_root: Path) -> list[AmendmentProposal]:
    """Load all persisted amendment proposals sorted by ID."""
    amend_dir = repo_root / AMENDMENTS_REL_DIR
    if not amend_dir.exists():
        return []
    proposals: list[AmendmentProposal] = []
    for file in sorted(amend_dir.glob("*.yaml")):
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        if data:
            proposals.append(AmendmentProposal.model_validate(data))
    return sorted(proposals, key=lambda p: p.id)


def _next_amendment_id(repo_root: Path) -> str:
    existing = list_amendments(repo_root)
    max_num = 0
    for p in existing:
        parts = p.id.split("-")
        if len(parts) == 2 and parts[1].isdigit():
            max_num = max(max_num, int(parts[1]))
    return f"AMEND-{max_num + 1:03d}"


def file_amendment(
    repo_root: Path,
    target_path: str,
    proposed_change_summary: str,
    justification: str,
) -> AmendmentProposal:
    """Persist a new `PENDING_HUMAN_RATIFICATION` amendment petition."""
    amend_dir = repo_root / AMENDMENTS_REL_DIR
    amend_dir.mkdir(parents=True, exist_ok=True)
    proposal = AmendmentProposal(
        id=_next_amendment_id(repo_root),
        target_path=target_path,
        proposed_change_summary=proposed_change_summary,
        justification=justification,
    )
    out_path = amend_dir / f"{proposal.id}.yaml"
    out_path.write_text(
        yaml.safe_dump(proposal.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )
    return proposal


def decide_amendment(
    repo_root: Path,
    amendment_id: str,
    decision: Literal["APPROVED", "REJECTED"],
    sovereign: str = "human_sovereign",
) -> AmendmentProposal:
    """Record human ratification/rejection; on approval, refresh hooks and re-seal Tier 0."""
    path = repo_root / AMENDMENTS_REL_DIR / f"{amendment_id}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"Amendment proposal not found: {path}")

    proposal = AmendmentProposal.model_validate(
        yaml.safe_load(path.read_text(encoding="utf-8"))
    )
    proposal.status = decision
    proposal.decided_by = sovereign
    proposal.decided_at = datetime.now(timezone.utc).isoformat()
    path.write_text(
        yaml.safe_dump(proposal.model_dump(mode="json"), sort_keys=False),
        encoding="utf-8",
    )

    if decision == "APPROVED":
        from codeislaw.bootstrap import render_agents_md

        constitution = load_constitution(repo_root)
        precedents = load_precedents(repo_root)
        (repo_root / "AGENTS.md").write_text(
            render_agents_md(constitution, precedents), encoding="utf-8"
        )
        export_managed_agent_hooks(constitution, repo_root)
        create_seal(repo_root, constitution, ratified_by=sovereign)

    return proposal
