"""Tests for Tier 2a Deterministic Formal Court (AST, regex, suppression, and Fuller audit)."""

from pathlib import Path

from codeislaw.bootstrap import bootstrap_infra
from codeislaw.constitution import audit_constitution_fuller, load_constitution
from codeislaw.formal_court import FormalCourt
from codeislaw.models import Constitution, ConstitutionalArticle, FormalRuleSpec


def _make_sample_constitution() -> Constitution:
    return Constitution(
        name="Generic Solver Constitution",
        version="1.0.0",
        articles=[
            ConstitutionalArticle(
                id="ART-1",
                title="Pure Core Layer",
                statement="Core compute modules must never import I/O or plotting packages.",
                violation_criteria="File under core/ imports io or matplotlib.",
                compliance_criteria="Core modules remain pure computational kernels.",
                formal_rules=[
                    FormalRuleSpec(
                        kind="forbid_import",
                        description="core/ cannot import io or matplotlib",
                        source_glob="core/**/*.py",
                        forbidden_import_prefixes=["io_layer", "matplotlib"],
                    )
                ],
            ),
            ConstitutionalArticle(
                id="ART-2",
                title="No Silent Blow-Up Masking",
                statement="Must never mask NaN/Inf via nan_to_num or suppress static checks.",
                violation_criteria="Uses nan_to_num or linter suppressions.",
                compliance_criteria="Validates inputs and handles stability honestly.",
                formal_rules=[
                    FormalRuleSpec(
                        kind="forbid_pattern",
                        description="Do not mask numerical blow-ups with nan_to_num",
                        source_glob="core/**/*.py",
                        forbidden_regex=r"\bnan_to_num\b",
                    ),
                    FormalRuleSpec(
                        kind="forbid_suppression",
                        description="No verification suppressions",
                        source_glob="**/*.py",
                    ),
                ],
            ),
        ],
    )


def test_formal_court_passes_clean_repo(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    const = _make_sample_constitution()
    assert audit_constitution_fuller(const) == []
    bootstrap_infra(repo, const)

    (repo / "core").mkdir()
    (repo / "core/kernel.py").write_text("def step(x: float) -> float:\n    return x * 2.0\n", encoding="utf-8")

    res = FormalCourt(repo, load_constitution(repo)).review(run_tests=True)
    assert res.passed
    assert res.findings == []


def test_formal_court_catches_import_pattern_and_suppression(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    const = _make_sample_constitution()
    bootstrap_infra(repo, const)

    (repo / "core").mkdir()
    (repo / "core/kernel.py").write_text(
        "import io_layer\n"
        "def bad(x):\n"
        "    return nan_to_num(x)  # type: ignore\n",
        encoding="utf-8",
    )

    res = FormalCourt(repo, load_constitution(repo)).review(run_tests=False)
    assert not res.passed
    kinds = {f.rule_kind for f in res.findings}
    assert {"forbid_import", "forbid_pattern", "forbid_suppression"} <= kinds
