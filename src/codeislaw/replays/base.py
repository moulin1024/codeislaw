"""Replayable Constitutional Governance Scenarios (Cartridges) for Code is Law.

Each scenario executes the full end-to-end constitutional lifecycle genuinely on a
real local Git repository (Tier-0 sealing, immutable Git tag anchoring, forged-seal
tampering detection, L0 Formal Court, L2 Substantive Judicial Court, L3 Human
Supreme Court certiorari -> Case Law compilation, and L1 Magistrate fast-path
enactment into `main` + `refs/notes/codeislaw`).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Literal


HoldingChoice = Literal["ALLOW", "ALLOW_WITH_CONDITION", "DENY"]
SupremeRulingCallback = Callable[[str, str, str], tuple[HoldingChoice, str]]
StepPauseCallback = Callable[["ReplayActResult"], None]


@dataclass
class ReplayActResult:
    """Outcome of one act inside a replayable constitutional scenario."""

    act_number: int
    title: str
    court_tier: str  # l0_formal | l1_magistrate | l2_appellate | l3_supreme | rule_of_change
    verdict: str
    summary: str
    details: str = ""
    primary_source_excerpt: str = ""
    passed_expectation: bool = True


@dataclass
class ReplayResult:
    """Summary of a full replayable scenario execution on disk."""

    scenario_name: str
    title: str
    repo_root: Path
    acts: list[ReplayActResult] = field(default_factory=list)
    final_const_tag: str = ""
    precedents_compiled: list[str] = field(default_factory=list)
    enacted_commit_sha: str = ""
    duration_ms: float = 0.0


class ReplayScenario(ABC):
    """Base interface for built-in replayable constitutional cartridges."""

    name: str
    title: str
    description: str
    primary_source_label: str

    @abstractmethod
    def run(
        self,
        output_dir: Path,
        opinion_mode: str = "concise",
        language: str = "en",
        backend: Literal["replay", "gemini"] = "replay",
        step_cb: StepPauseCallback | None = None,
        supreme_ruling_cb: SupremeRulingCallback | None = None,
    ) -> ReplayResult:
        """Execute all acts genuinely inside `output_dir` and return a `ReplayResult`."""
