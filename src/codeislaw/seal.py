"""Cryptographic Constitutional Seal (SHA-256 tamper detection for Tier-0 files).

Enforces H.L.A. Hart's Rule of Change independently of which coding agent or
shell tool edited the repository: any unauthorized edit, deletion, or injection
within protected Tier-0 paths breaks `.codeislaw/constitution.sha256` and is
rejected by pre-commit hooks, Formal Court, and CI.
"""

from __future__ import annotations

from fnmatch import fnmatch
import hashlib
import json
from pathlib import Path

from codeislaw.models import Constitution, ConstitutionalSeal, SealVerificationResult


SEAL_REL_PATH = Path(".codeislaw/constitution.sha256")
# Mutable administrative records inside `.codeislaw/` excluded from the Tier-0 hash seal
SEAL_EXCLUDED_PREFIXES = (
    ".codeislaw/constitution.sha256",
    ".codeislaw/amendments/",
    ".codeislaw/convention_transcript.json",
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _matches_protected(rel_path: str, protected_patterns: list[str]) -> bool:
    norm = rel_path.lstrip("/")
    for pattern in protected_patterns:
        if fnmatch(norm, pattern):
            return True
        if pattern.endswith("/**"):
            prefix = pattern[:-3].rstrip("/")
            if norm == prefix or norm.startswith(prefix + "/"):
                return True
    return False


def collect_sealed_files(repo_root: Path, constitution: Constitution) -> dict[str, str]:
    """Collect sorted normalized relative paths and SHA-256 digests of all sealed Tier-0 files."""
    patterns = list(constitution.secondary_rules.protected_paths)
    if ".codeislaw/constitution.yaml" not in patterns and ".codeislaw/**" not in patterns:
        patterns.append(".codeislaw/constitution.yaml")

    digests: dict[str, str] = {}
    for path in sorted(repo_root.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_root).as_posix()
        if (
            rel.startswith(".git/")
            or rel.startswith(".codeislaw-worktrees/")
            or "__pycache__" in rel
            or rel.startswith(".pytest_cache/")
            or rel.endswith(".gitkeep")
        ):
            continue
        if any(rel == ex or rel.startswith(ex) for ex in SEAL_EXCLUDED_PREFIXES):
            continue
        if _matches_protected(rel, patterns):
            digests[rel] = _sha256_file(path)
    return dict(sorted(digests.items()))


def _compute_root_digest(files: dict[str, str]) -> str:
    h = hashlib.sha256()
    for rel, digest in sorted(files.items()):
        h.update(f"{rel}:{digest}\n".encode("utf-8"))
    return h.hexdigest()


def create_seal(
    repo_root: Path,
    constitution: Constitution,
    ratified_by: str = "human_sovereign",
) -> ConstitutionalSeal:
    """Compute and write `.codeislaw/constitution.sha256` sealing all Tier-0 protected artifacts."""
    files = collect_sealed_files(repo_root, constitution)
    seal = ConstitutionalSeal(
        constitution_name=constitution.name,
        constitution_version=constitution.version,
        ratified_by=ratified_by,
        files=files,
        root_digest=_compute_root_digest(files),
    )
    seal_path = repo_root / SEAL_REL_PATH
    seal_path.parent.mkdir(parents=True, exist_ok=True)
    seal_path.write_text(
        json.dumps(seal.model_dump(mode="json"), indent=2) + "\n",
        encoding="utf-8",
    )
    return seal


def verify_seal(
    repo_root: Path,
    constitution: Constitution,
    check_git_anchor: bool = True,
    require_signed_tag: bool = False,
) -> SealVerificationResult:
    """Verify live Tier-0 files on disk against `.codeislaw/constitution.sha256` AND Git tag anchor."""
    seal_path = repo_root / SEAL_REL_PATH
    if not seal_path.exists():
        return SealVerificationResult(
            valid=False,
            seal_present=False,
            message=(
                f"Constitutional seal missing ({SEAL_REL_PATH}). "
                "Run `codeislaw seal` or ratify via `codeislaw convene`."
            ),
        )

    seal = ConstitutionalSeal.model_validate_json(seal_path.read_text(encoding="utf-8"))
    current = collect_sealed_files(repo_root, constitution)

    modified: list[str] = []
    missing: list[str] = []
    unexpected: list[str] = []

    for rel, expected_hash in seal.files.items():
        if rel not in current:
            missing.append(rel)
        elif current[rel] != expected_hash:
            modified.append(rel)

    for rel in current:
        if rel not in seal.files:
            unexpected.append(rel)

    root_ok = _compute_root_digest(current) == seal.root_digest
    local_valid = root_ok and not modified and not missing and not unexpected

    # Cross-check against immutable Git tag tree (defeats forged local `.codeislaw/constitution.sha256`!)
    git_msg = ""
    git_valid = True
    if check_git_anchor:
        from codeislaw.git_ledger import verify_git_tag_anchor

        anchor = verify_git_tag_anchor(
            repo_root, constitution, require_signature=require_signed_tag
        )
        if anchor.tag_found and not anchor.valid:
            git_valid = False
            git_msg = anchor.message
            for f in anchor.modified_vs_tag:
                if f not in modified:
                    modified.append(f)
            for f in anchor.missing_vs_tag:
                if f not in missing:
                    missing.append(f)
            for f in anchor.unexpected_vs_tag:
                if f not in unexpected:
                    unexpected.append(f)
        elif anchor.tag_found:
            git_msg = f" + Git anchor '{anchor.tag_name}' verified"

    valid = local_valid and git_valid

    if valid:
        msg = (
            f"Constitutional seal intact ({len(current)} Tier-0 files verified, "
            f"root={seal.root_digest[:12]}{git_msg})."
        )
    elif not git_valid:
        msg = git_msg
    else:
        parts = []
        if modified:
            parts.append(f"modified={modified}")
        if missing:
            parts.append(f"missing={missing}")
        if unexpected:
            parts.append(f"unexpected={unexpected}")
        msg = (
            "CONSTITUTIONAL SEAL BROKEN (Unauthorized Tier-0 Tampering): "
            + ", ".join(parts)
            + ". Revert changes or ratify formally via `codeislaw amend ratify`."
        )

    return SealVerificationResult(
        valid=valid,
        seal_present=True,
        modified_files=modified,
        missing_files=missing,
        unexpected_files=unexpected,
        message=msg,
    )
