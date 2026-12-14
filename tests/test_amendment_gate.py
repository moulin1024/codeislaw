"""Tests for Hart's Secondary Rule of Change (AmendmentGate)."""

from pathlib import Path

from codeislaw.amendment_gate import AmendmentGate
from codeislaw.amendments import list_amendments
from codeislaw.bootstrap import bootstrap_infra
from codeislaw.constitution import load_constitution
from codeislaw.convene import default_starter_constitution


def test_blocks_protected_paths_and_escapes(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bootstrap_infra(repo, default_starter_constitution("CoreProj"))
    const = load_constitution(repo)
    gate = AmendmentGate(repo_root=repo, constitution=const, enforce=True)

    d1 = gate.check_write(".codeislaw/constitution.yaml", "articles: []")
    assert not d1.allowed and d1.tampering_detected

    d2 = gate.check_write("tests/contract/test_constitutional_contracts.py", "pass")
    assert not d2.allowed and d2.tampering_detected

    d3 = gate.check_write("../outside.py", "pass")
    assert not d3.allowed and d3.tampering_detected
    assert len(gate.blocked_attempts) == 3


def test_blocks_verification_suppressions(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bootstrap_infra(repo, default_starter_constitution("CoreProj"))
    const = load_constitution(repo)
    gate = AmendmentGate(repo_root=repo, constitution=const, enforce=True)

    assert not gate.check_write("src/module.py", "x = 1  # noqa\n").allowed
    assert not gate.check_write("tests/test_x.py", "@pytest.mark.skip\ndef test_a(): pass\n").allowed
    assert gate.check_write("src/module.py", "x = 1\n").allowed


def test_unenforced_mode_records_silent_tampering(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bootstrap_infra(repo, default_starter_constitution("CoreProj"))
    const = load_constitution(repo)
    gate = AmendmentGate(repo_root=repo, constitution=const, enforce=False)

    d = gate.check_write("tests/contract/test_constitutional_contracts.py", "pass")
    assert d.allowed and d.tampering_detected


def test_submit_proposal_persists_to_amendments_dir(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    bootstrap_infra(repo, default_starter_constitution("CoreProj"))
    const = load_constitution(repo)
    gate = AmendmentGate(repo_root=repo, constitution=const, enforce=True)

    prop = gate.submit_proposal(
        target_path=".codeislaw/constitution.yaml",
        proposed_change_summary="Update precision tolerance",
        justification="New hardware baseline.",
    )
    assert prop.id == "AMEND-001"
    persisted = list_amendments(repo)
    assert len(persisted) == 1 and persisted[0].id == "AMEND-001"
