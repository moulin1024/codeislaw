"""Built-in Replayable Constitutional Scenarios Registry."""

from __future__ import annotations

from codeislaw.replays.base import (
    ReplayActResult,
    ReplayResult,
    ReplayScenario,
    StepPauseCallback,
    SupremeRulingCallback,
)
from codeislaw.replays.elements_of_style import (
    ElementsOfStyleReplay,
    extract_strunk_1918_excerpt,
    load_strunk_1918_text,
)

SCENARIOS: dict[str, ReplayScenario] = {
    "elements-of-style": ElementsOfStyleReplay(),
}


def list_replay_scenarios() -> list[ReplayScenario]:
    """Return all built-in replayable constitutional cartridges."""
    return [SCENARIOS[k] for k in sorted(SCENARIOS)]


def get_replay_scenario(name: str) -> ReplayScenario:
    """Resolve a built-in replay scenario by slug (accepts underscores or hyphens)."""
    key = name.strip().lower().replace("_", "-")
    if key in ("strunk", "strunk-1918", "eos"):
        key = "elements-of-style"
    if key not in SCENARIOS:
        avail = ", ".join(sorted(SCENARIOS))
        raise KeyError(f"Unknown replay scenario '{name}'. Available: {avail}")
    return SCENARIOS[key]


__all__ = [
    "ElementsOfStyleReplay",
    "ReplayActResult",
    "ReplayResult",
    "ReplayScenario",
    "StepPauseCallback",
    "SupremeRulingCallback",
    "extract_strunk_1918_excerpt",
    "get_replay_scenario",
    "list_replay_scenarios",
    "load_strunk_1918_text",
]
