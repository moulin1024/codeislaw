"""Case Law Compiler: turns human Supreme Court rulings into binding Precedents.

When the Judicial Court escalates an open-textured ambiguity (Hart's Penumbra),
the human sovereign issues a concise ruling. `PrecedentCompiler` persists it to
`.codeislaw/precedents/PREC-XXX.yaml`, updates `AGENTS.md`, and re-seals Tier 0.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml

from codeislaw.constitution import PRECEDENTS_REL_DIR, load_constitution, load_precedents
from codeislaw.models import FormalRuleSpec, Precedent
from codeislaw.seal import SEAL_REL_PATH, create_seal


class PrecedentCompiler:
    """Compiles human constitutional adjudications into persistent Case Law."""

    def __init__(self, repo_root: Path) -> None:
        self.repo_root = repo_root

    def next_precedent_id(self) -> str:
        existing = load_precedents(self.repo_root)
        max_num = 0
        for p in existing:
            parts = p.id.split("-")
            if len(parts) == 2 and parts[1].isdigit():
                max_num = max(max_num, int(parts[1]))
        return f"PREC-{max_num + 1:03d}"

    def compile_ruling(
        self,
        article_id: str,
        case_summary: str,
        holding: Literal["ALLOW", "ALLOW_WITH_CONDITION", "DENY"],
        ruling_principle: str,
        violation_criteria: str | None = None,
        compliance_criteria: str | None = None,
        compiled_formal_rule: FormalRuleSpec | None = None,
        decided_by: str = "human_sovereign",
        reseal: bool = True,
    ) -> Precedent:
        prec_id = self.next_precedent_id()

        if violation_criteria is None:
            if holding == "DENY":
                violation_criteria = f"Matches disallowed pattern: {ruling_principle}"
            else:
                violation_criteria = (
                    f"Violates the conditions of precedent {prec_id}: {ruling_principle}"
                )
        if compliance_criteria is None:
            if holding == "DENY":
                compliance_criteria = f"Avoids prohibited behavior under {prec_id}."
            else:
                compliance_criteria = f"Satisfies precedent {prec_id}: {ruling_principle}"

        precedent = Precedent(
            id=prec_id,
            article_id=article_id,
            case_summary=case_summary,
            holding=holding,
            ruling_principle=ruling_principle,
            violation_criteria=violation_criteria,
            compliance_criteria=compliance_criteria,
            decided_by=decided_by,
            compiled_formal_rule=compiled_formal_rule,
        )

        out_dir = self.repo_root / PRECEDENTS_REL_DIR
        out_dir.mkdir(parents=True, exist_ok=True)
        out_path = out_dir / f"{prec_id}.yaml"
        out_path.write_text(
            yaml.safe_dump(precedent.model_dump(mode="json"), sort_keys=False),
            encoding="utf-8",
        )

        # Keep AGENTS.md and SHA-256 seal synchronized when a human sovereign mints Case Law
        if reseal and (self.repo_root / SEAL_REL_PATH).exists():
            from codeislaw.bootstrap import render_agents_md

            constitution = load_constitution(self.repo_root)
            all_precs = load_precedents(self.repo_root)
            if (self.repo_root / "AGENTS.md").exists():
                (self.repo_root / "AGENTS.md").write_text(
                    render_agents_md(constitution, all_precs), encoding="utf-8"
                )
            create_seal(self.repo_root, constitution, ratified_by=decided_by)

        return precedent
