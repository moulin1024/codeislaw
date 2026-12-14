"""Git-Native Constitutional Ledger for Code is Law.

Deeply couples constitutional governance to Git's immutable object graph:
  1. Immutable Tier-0 Git Tag Anchors (`codeislaw/const/vX.Y.Z[-rN]`):
     Defeats even shell-privileged agents that rewrite `.codeislaw/constitution.sha256`,
     by comparing live Tier-0 files directly against Git's immutable tag tree (with
     optional cryptographic GPG/SSH signature verification via `git tag -v`).
  2. Git Notes Judicial Docket (`refs/notes/codeislaw`):
     Attaches structured JSON verdicts (Formal Court + Isolated Judge + Precedents)
     directly onto commit SHAs with zero working-tree clutter.
  3. Legislative Branch & Worktree Separation (`bill/<name>` vs. `main`):
     Isolates autonomous coding on `bill/*` worktrees and merges ratified bills into
     `main` with Constitutional Git Trailers + Judicial Docket notes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Literal

from pydantic import BaseModel, Field

from codeislaw.models import Constitution


NOTES_REF = "codeislaw"
CONST_TAG_PREFIX = "codeislaw/const/"
BILL_BRANCH_PREFIX = "bill/"
WORKTREE_DIR_NAME = ".codeislaw-worktrees"


class GitAnchorResult(BaseModel):
    """Verification result comparing live Tier-0 files against the latest ratified Git tag."""

    git_repo: bool = False
    tag_found: bool = False
    tag_name: str = ""
    valid: bool = True
    signature_verified: bool | None = None
    modified_vs_tag: list[str] = Field(default_factory=list)
    missing_vs_tag: list[str] = Field(default_factory=list)
    unexpected_vs_tag: list[str] = Field(default_factory=list)
    message: str = ""


class JudicialDocketEntry(BaseModel):
    """Structured court verdict attached to a commit via `git notes --ref=codeislaw`."""

    verdict: Literal[
        "RATIFIED",
        "FORMAL_PASS",
        "FORMAL_FAIL",
        "REJECT_SUBSTANTIVE",
        "ESCALATE_OPEN_TEXTURE",
    ]
    constitution_version: str
    constitution_tag: str = ""
    seal_digest: str = ""
    formal_passed: bool = True
    git_anchor_valid: bool = True
    court_tier: str = "l1_magistrate"
    judge_model: str = "deterministic-formal-court"
    cited_articles: list[str] = Field(default_factory=list)
    precedents_applied: list[str] = Field(default_factory=list)
    statutes_touched: list[str] = Field(default_factory=list)
    evasion_detected: bool = False
    summary: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class BillInfo:
    name: str
    branch: str
    worktree_path: str | None = None
    head_sha: str = ""


@dataclass
class GitLedgerSnapshot:
    is_git_repo: bool = False
    current_branch: str = ""
    latest_const_tag: str = ""
    anchor: GitAnchorResult = field(default_factory=GitAnchorResult)
    active_bills: list[BillInfo] = field(default_factory=list)
    docket: list[dict[str, Any]] = field(default_factory=list)


def _run_git(
    repo_root: Path,
    args: list[str],
    check: bool = False,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    run_env = dict(os.environ)
    pkg_parent = str(Path(__file__).resolve().parents[1])
    existing_pp = run_env.get("PYTHONPATH", "")
    if pkg_parent not in existing_pp.split(os.pathsep):
        run_env["PYTHONPATH"] = f"{pkg_parent}{os.pathsep}{existing_pp}" if existing_pp else pkg_parent
    py_bin = str(Path(sys.executable).parent)
    existing_path = run_env.get("PATH", "")
    if py_bin not in existing_path.split(os.pathsep):
        run_env["PATH"] = f"{py_bin}{os.pathsep}{existing_path}" if existing_path else py_bin
    if env is not None:
        run_env.update(env)
    return subprocess.run(
        ["git", *args],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        check=check,
        env=run_env,
    )


def is_git_repo(repo_root: Path) -> bool:
    if not repo_root.exists():
        return False
    proc = _run_git(repo_root, ["rev-parse", "--is-inside-work-tree"])
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def has_commits(repo_root: Path) -> bool:
    proc = _run_git(repo_root, ["rev-parse", "--verify", "HEAD"])
    return proc.returncode == 0


def current_branch(repo_root: Path) -> str:
    proc = _run_git(repo_root, ["rev-parse", "--abbrev-ref", "HEAD"])
    return proc.stdout.strip() if proc.returncode == 0 else ""


def default_main_branch(repo_root: Path) -> str:
    for candidate in ("main", "master"):
        if _run_git(repo_root, ["show-ref", "--verify", f"refs/heads/{candidate}"]).returncode == 0:
            return candidate
    return current_branch(repo_root) or "main"


def _tag_sort_key(tag_name: str) -> tuple[int, int, int, int]:
    """Parse `codeislaw/const/vX.Y.Z[-rN]` into a sortable version tuple."""
    suffix = tag_name.removeprefix(CONST_TAG_PREFIX)
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)(?:-r(\d+))?$", suffix)
    if not m:
        return (0, 0, 0, 0)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4) or 0))


def latest_constitution_tag(repo_root: Path) -> str:
    """Return the most recently created `codeislaw/const/*` annotated tag, or empty string."""
    if not is_git_repo(repo_root):
        return ""
    proc = _run_git(
        repo_root,
        ["tag", "--list", f"{CONST_TAG_PREFIX}*", "--format=%(creatordate:unix)%09%(refname:short)"],
    )
    if proc.returncode != 0:
        return ""
    entries: list[tuple[int, tuple[int, int, int, int], str]] = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t", 1)
        if len(parts) != 2:
            continue
        try:
            ts = int(parts[0].strip() or "0")
        except ValueError:
            ts = 0
        tag = parts[1].strip()
        entries.append((ts, _tag_sort_key(tag), tag))
    if not entries:
        return ""
    entries.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    return entries[0][2]


def has_dirty_tier0_files(repo_root: Path, constitution: Constitution) -> list[str]:
    """Return modified or untracked Tier-0 files not yet committed to Git HEAD."""
    if not is_git_repo(repo_root):
        return []
    from codeislaw.seal import SEAL_EXCLUDED_PREFIXES, _matches_protected

    patterns = list(constitution.secondary_rules.protected_paths)
    if ".codeislaw/constitution.yaml" not in patterns and ".codeislaw/**" not in patterns:
        patterns.append(".codeislaw/constitution.yaml")

    proc = _run_git(repo_root, ["status", "--porcelain", "-uall"])
    if proc.returncode != 0:
        return []

    dirty: list[str] = []
    for line in proc.stdout.splitlines():
        if len(line) <= 3:
            continue
        rel = line[3:].strip()
        if " -> " in rel:
            rel = rel.split(" -> ", 1)[1].strip()
        if rel.endswith(".gitkeep"):
            continue
        if any(rel == ex or rel.startswith(ex) for ex in SEAL_EXCLUDED_PREFIXES):
            continue
        if _matches_protected(rel, patterns):
            dirty.append(rel)
    return sorted(set(dirty))


def anchor_commit_and_tag(
    repo_root: Path,
    constitution: Constitution,
    sovereign: str = "human_sovereign",
    sign: bool = False,
    reason: str = "Ratified Tier-0 Constitution",
) -> tuple[str | None, str | None]:
    """Stage & sovereign-commit pending Tier-0 governance files, then create immutable Git tag.

    Returns `(commit_sha_or_none, tag_name_or_none)`.
    """
    if not is_git_repo(repo_root):
        return None, None

    candidate_paths = [
        ".codeislaw",
        "tests/contract",
        "AGENTS.md",
        ".githooks",
        ".github",
        ".agents",
    ]
    existing_paths = [p for p in candidate_paths if (repo_root / p).exists()]
    if existing_paths:
        _run_git(repo_root, ["add", "--", *existing_paths], check=True)

    commit_sha: str | None = None
    staged_diff = _run_git(repo_root, ["diff", "--cached", "--quiet"])
    if staged_diff.returncode != 0 or not has_commits(repo_root):
        msg = (
            f"constitution(v{constitution.version}): {reason}\n\n"
            f"Sovereign-Act: RATIFY_CONSTITUTION\n"
            f"Constitution-Version: {constitution.version}\n"
            f"Sovereign: {sovereign}\n"
        )
        c_proc = _run_git(
            repo_root,
            ["commit", "-m", msg],
            env={"CODEISLAW_SOVEREIGN": "1"},
        )
        if c_proc.returncode != 0:
            raise RuntimeError(f"Sovereign constitutional commit failed: {c_proc.stderr.strip()}")
        commit_sha = _run_git(repo_root, ["rev-parse", "HEAD"], check=True).stdout.strip()

    tag_name = anchor_constitution_tag(
        repo_root=repo_root,
        constitution=constitution,
        sovereign=sovereign,
        sign=sign,
        reason=reason,
    )
    return commit_sha, tag_name


def anchor_constitution_tag(
    repo_root: Path,
    constitution: Constitution,
    sovereign: str = "human_sovereign",
    sign: bool = False,
    reason: str = "Ratified Tier-0 Constitution",
) -> str | None:
    """Create an immutable `codeislaw/const/vX.Y.Z[-rN]` tag anchoring HEAD's Tier-0 tree.

    Returns the created tag name, or None if repo is not a Git repository with commits.
    """
    if not is_git_repo(repo_root) or not has_commits(repo_root):
        return None

    base_tag = f"{CONST_TAG_PREFIX}v{constitution.version}"
    existing = set(
        t.strip()
        for t in _run_git(repo_root, ["tag", "--list", f"{base_tag}*"]).stdout.splitlines()
        if t.strip()
    )
    if base_tag not in existing:
        tag_name = base_tag
    else:
        rev = 1
        while f"{base_tag}-r{rev}" in existing:
            rev += 1
        tag_name = f"{base_tag}-r{rev}"

    msg = (
        f"{reason}\n\n"
        f"Constitution: {constitution.name} v{constitution.version}\n"
        f"Sovereign: {sovereign}\n"
        f"Articles: {len(constitution.articles)}\n"
    )
    flag = "-s" if sign else "-a"
    proc = _run_git(repo_root, ["tag", flag, tag_name, "-m", msg])
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to create constitutional Git tag '{tag_name}': {proc.stderr.strip()}")
    return tag_name


def _list_tag_tier0_files(repo_root: Path, tag_name: str, protected_patterns: list[str]) -> dict[str, str]:
    """Return {rel_path: sha256(blob_bytes)} for all sealed Tier-0 files inside a Git tag tree."""
    from codeislaw.seal import SEAL_EXCLUDED_PREFIXES, _matches_protected

    patterns = list(protected_patterns)
    if ".codeislaw/constitution.yaml" not in patterns and ".codeislaw/**" not in patterns:
        patterns.append(".codeislaw/constitution.yaml")

    ls_proc = _run_git(repo_root, ["ls-tree", "-r", "--name-only", tag_name])
    if ls_proc.returncode != 0:
        return {}

    digests: dict[str, str] = {}
    for rel in sorted(ls_proc.stdout.splitlines()):
        rel = rel.strip()
        if not rel or rel.endswith(".gitkeep"):
            continue
        if any(rel == ex or rel.startswith(ex) for ex in SEAL_EXCLUDED_PREFIXES):
            continue
        if not _matches_protected(rel, patterns):
            continue
        blob = subprocess.run(
            ["git", "show", f"{tag_name}:{rel}"],
            cwd=str(repo_root),
            capture_output=True,
        )
        if blob.returncode == 0:
            digests[rel] = hashlib.sha256(blob.stdout).hexdigest()
    return digests


def verify_git_tag_anchor(
    repo_root: Path,
    constitution: Constitution,
    require_signature: bool = False,
) -> GitAnchorResult:
    """Compare live Tier-0 files on disk directly against the latest ratified Git tag tree.

    Even if a rogue agent edits a Tier-0 file AND overwrites `.codeislaw/constitution.sha256`,
    this check catches the forgery against Git's immutable object database.
    """
    from codeislaw.seal import collect_sealed_files

    if not is_git_repo(repo_root):
        return GitAnchorResult(git_repo=False, valid=True, message="Not a Git repository.")

    tag = latest_constitution_tag(repo_root)
    if not tag:
        return GitAnchorResult(
            git_repo=True,
            tag_found=False,
            valid=True,
            message="No constitutional Git tag anchored yet (run `codeislaw anchor`).",
        )

    tag_files = _list_tag_tier0_files(repo_root, tag, list(constitution.secondary_rules.protected_paths))
    live_files = collect_sealed_files(repo_root, constitution)

    modified: list[str] = []
    missing: list[str] = []
    unexpected: list[str] = []

    for rel, expected_sha in tag_files.items():
        if rel not in live_files:
            missing.append(rel)
        elif live_files[rel] != expected_sha:
            modified.append(rel)
    for rel in live_files:
        if rel not in tag_files:
            unexpected.append(rel)

    sig_ok: bool | None = None
    if require_signature:
        v_proc = _run_git(repo_root, ["tag", "-v", tag])
        sig_ok = v_proc.returncode == 0

    valid = (not modified) and (not missing) and (not unexpected) and (sig_ok is not False)
    if valid:
        msg = f"Git tag anchor '{tag}' intact ({len(tag_files)} Tier-0 files match immutable Git tree)."
    else:
        parts = []
        if modified:
            parts.append(f"modified={modified}")
        if missing:
            parts.append(f"missing={missing}")
        if unexpected:
            parts.append(f"unexpected={unexpected}")
        if sig_ok is False:
            parts.append("tag_signature=INVALID")
        msg = (
            f"GIT TAG ANCHOR MISMATCH against '{tag}' (possible forged local seal): "
            + ", ".join(parts)
        )

    return GitAnchorResult(
        git_repo=True,
        tag_found=True,
        tag_name=tag,
        valid=valid,
        signature_verified=sig_ok,
        modified_vs_tag=modified,
        missing_vs_tag=missing,
        unexpected_vs_tag=unexpected,
        message=msg,
    )


def record_judicial_note(
    repo_root: Path,
    entry: JudicialDocketEntry,
    commit_ref: str = "HEAD",
) -> str:
    """Attach a structured Judicial Docket entry to a commit via `git notes --ref=codeislaw`."""
    sha_proc = _run_git(repo_root, ["rev-parse", commit_ref], check=True)
    commit_sha = sha_proc.stdout.strip()
    payload = json.dumps(entry.model_dump(mode="json"), indent=2)
    _run_git(
        repo_root,
        ["notes", f"--ref={NOTES_REF}", "add", "-f", "-m", payload, commit_sha],
        check=True,
    )
    return commit_sha


def read_judicial_note(repo_root: Path, commit_ref: str = "HEAD") -> JudicialDocketEntry | None:
    """Read a Judicial Docket note from `refs/notes/codeislaw` for a commit."""
    proc = _run_git(repo_root, ["notes", f"--ref={NOTES_REF}", "show", commit_ref])
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        return JudicialDocketEntry.model_validate_json(proc.stdout)
    except Exception:
        return None


def list_constitutional_docket(repo_root: Path, limit: int = 20) -> list[dict[str, Any]]:
    """Return recent commit history joined with `refs/notes/codeislaw` judicial verdicts."""
    if not is_git_repo(repo_root) or not has_commits(repo_root):
        return []
    proc = _run_git(
        repo_root,
        ["log", f"-n{limit}", "--format=%H%x1f%h%x1f%an%x1f%aI%x1f%s"],
    )
    if proc.returncode != 0:
        return []

    rows: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\x1f")
        if len(parts) != 5:
            continue
        full_sha, short_sha, author, date_iso, subject = parts
        note = read_judicial_note(repo_root, full_sha)
        rows.append(
            {
                "sha": full_sha,
                "short_sha": short_sha,
                "author": author,
                "date": date_iso,
                "subject": subject,
                "docket": note.model_dump(mode="json") if note else None,
            }
        )
    return rows


def _ensure_worktree_excluded(repo_root: Path) -> None:
    exclude_path = repo_root / ".git" / "info" / "exclude"
    if not exclude_path.parent.exists():
        return
    existing = exclude_path.read_text(encoding="utf-8") if exclude_path.exists() else ""
    marker = f"{WORKTREE_DIR_NAME}/"
    if marker not in existing.splitlines():
        prefix = "" if not existing or existing.endswith("\n") else "\n"
        exclude_path.write_text(f"{existing}{prefix}{marker}\n", encoding="utf-8")


def start_bill(
    repo_root: Path,
    bill_name: str,
    use_worktree: bool = True,
) -> BillInfo:
    """Create an isolated legislative branch (`bill/<name>`) and optional `git worktree`."""
    if not is_git_repo(repo_root) or not has_commits(repo_root):
        raise RuntimeError("Repository must be an initialized Git repository with at least one commit.")

    slug = bill_name.strip().removeprefix(BILL_BRANCH_PREFIX).replace(" ", "-")
    branch = f"{BILL_BRANCH_PREFIX}{slug}"
    base = default_main_branch(repo_root)

    if use_worktree:
        _ensure_worktree_excluded(repo_root)
        wt_path = repo_root / WORKTREE_DIR_NAME / slug
        wt_path.parent.mkdir(parents=True, exist_ok=True)
        proc = _run_git(repo_root, ["worktree", "add", "-b", branch, str(wt_path), base])
        if proc.returncode != 0:
            raise RuntimeError(f"Failed to create bill worktree '{branch}': {proc.stderr.strip()}")
        head = _run_git(wt_path, ["rev-parse", "--short", "HEAD"]).stdout.strip()
        return BillInfo(name=slug, branch=branch, worktree_path=str(wt_path), head_sha=head)

    proc = _run_git(repo_root, ["checkout", "-b", branch, base])
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to create bill branch '{branch}': {proc.stderr.strip()}")
    head = _run_git(repo_root, ["rev-parse", "--short", "HEAD"]).stdout.strip()
    return BillInfo(name=slug, branch=branch, worktree_path=None, head_sha=head)


def list_bills(repo_root: Path) -> list[BillInfo]:
    """List active `bill/*` branches and any associated Git worktree paths."""
    if not is_git_repo(repo_root):
        return []
    wt_by_branch: dict[str, str] = {}
    wt_proc = _run_git(repo_root, ["worktree", "list", "--porcelain"])
    if wt_proc.returncode == 0:
        cur_wt: str | None = None
        for line in wt_proc.stdout.splitlines():
            if line.startswith("worktree "):
                cur_wt = line[len("worktree ") :].strip()
            elif line.startswith("branch refs/heads/") and cur_wt:
                br = line[len("branch refs/heads/") :].strip()
                wt_by_branch[br] = cur_wt

    br_proc = _run_git(
        repo_root,
        ["for-each-ref", "--format=%(refname:short)%09%(objectname:short)", f"refs/heads/{BILL_BRANCH_PREFIX}*"],
    )
    if br_proc.returncode != 0:
        return []

    bills: list[BillInfo] = []
    for line in br_proc.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        br = parts[0]
        sha = parts[1] if len(parts) > 1 else ""
        bills.append(
            BillInfo(
                name=br.removeprefix(BILL_BRANCH_PREFIX),
                branch=br,
                worktree_path=wt_by_branch.get(br),
                head_sha=sha,
            )
        )
    return bills


def abort_bill(repo_root: Path, bill_name: str) -> None:
    """Remove a bill worktree (if present) and force-delete the `bill/<name>` branch."""
    slug = bill_name.strip().removeprefix(BILL_BRANCH_PREFIX)
    branch = f"{BILL_BRANCH_PREFIX}{slug}"
    wt_path = repo_root / WORKTREE_DIR_NAME / slug
    if wt_path.exists():
        _run_git(repo_root, ["worktree", "remove", "--force", str(wt_path)])
        if wt_path.exists():
            shutil.rmtree(wt_path, ignore_errors=True)
    if current_branch(repo_root) == branch:
        _run_git(repo_root, ["checkout", default_main_branch(repo_root)], check=True)
    _run_git(repo_root, ["branch", "-D", branch])


def ratify_bill(
    repo_root: Path,
    bill_name: str,
    judge_model: str = "codeislaw-judge/flash",
    court_tier: str = "l1_magistrate",
    summary: str = "",
    cited_articles: list[str] | None = None,
    precedents_applied: list[str] | None = None,
    run_tests: bool = True,
) -> tuple[str, JudicialDocketEntry]:
    """Verify a `bill/<name>` branch with Formal Court, merge into `main` with trailers, and attach Git Note."""
    from codeislaw.constitution import load_constitution, load_precedents
    from codeislaw.formal_court import FormalCourt
    from codeislaw.seal import SEAL_REL_PATH

    slug = bill_name.strip().removeprefix(BILL_BRANCH_PREFIX)
    branch = f"{BILL_BRANCH_PREFIX}{slug}"
    main_branch = default_main_branch(repo_root)

    wt_path = repo_root / WORKTREE_DIR_NAME / slug
    eval_root = wt_path if wt_path.exists() else repo_root

    constitution = load_constitution(eval_root)
    precedents = load_precedents(eval_root)
    formal = FormalCourt(eval_root, constitution).review(
        precedents=precedents, run_tests=run_tests, check_seal=True
    )
    if not formal.passed:
        reasons = "; ".join(f"[{f.article_id}] {f.message}" for f in formal.findings)
        if not formal.contract_tests_passed:
            reasons += f" | Contract tests failed: {formal.contract_test_output[:300]}"
        if not formal.functional_tests_passed:
            reasons += f" | Functional tests failed: {formal.functional_test_output[:300]}"
        raise RuntimeError(f"Cannot ratify bill '{branch}' — Formal Court rejected: {reasons.strip(' |')}")

    # Verify bill did not touch Tier-0 files relative to main
    diff_files = _run_git(
        repo_root, ["diff", "--name-only", f"{main_branch}...{branch}"]
    ).stdout.splitlines()
    from codeislaw.seal import _matches_protected
    from codeislaw.waivers import active_waivers, waiver_matches_scope

    for rel in diff_files:
        rel = rel.strip()
        if rel and not rel.startswith(".codeislaw/amendments/") and _matches_protected(
            rel, list(constitution.secondary_rules.protected_paths)
        ):
            raise RuntimeError(
                f"Cannot ratify bill '{branch}': touches protected Tier-0 file '{rel}'. "
                "Use `codeislaw amend` instead."
            )

    # Tier-1 Functional Statute Guard: touching any `require_appellate_on_edit` statute forbids L1 fast-path merge!
    from codeislaw.statutes import find_touched_statutes, list_statutes

    touched_statutes = find_touched_statutes(list_statutes(eval_root), diff_files)
    touched_statute_ids = [s.id for s in touched_statutes]
    if any(s.require_appellate_on_edit for s in touched_statutes) and court_tier == "l1_magistrate":
        raise RuntimeError(
            f"Cannot ratify bill '{branch}' via L1 Magistrate: diff touches Tier-1 Statute(s) "
            f"{touched_statute_ids}. Complete L2 Appellate review and pass `--court-tier l2_appellate`."
        )

    # Constitutional Derogation Guard: block merge into `main` if bill relies on a non-mergeable emergency waiver!
    bill_waivers = active_waivers(eval_root, current_branch=branch)
    applied_waiver_ids: list[str] = []
    for w in bill_waivers:
        touched_in_scope = any(waiver_matches_scope(w, rel.strip()) for rel in diff_files if rel.strip())
        if touched_in_scope or (w.branch == branch):
            if not w.allow_merge_to_main:
                raise RuntimeError(
                    f"Cannot ratify bill '{branch}' into '{main_branch}' while non-mergeable emergency "
                    f"waiver '{w.id}' ({w.article_id}, expires {w.expires_at[:10]}) is active. "
                    "Remediate code and run `codeislaw waive revoke` before merging into main."
                )
            applied_waiver_ids.append(w.id)

    const_tag = latest_constitution_tag(repo_root)
    seal_digest = ""
    seal_file = repo_root / SEAL_REL_PATH
    if seal_file.exists():
        try:
            seal_digest = json.loads(seal_file.read_text(encoding="utf-8")).get("root_digest", "")[:12]
        except Exception:
            pass

    precs = precedents_applied or [p.id for p in precedents]
    arts = cited_articles or [a.id for a in constitution.articles]
    merge_msg_lines = [
        f"ratify({slug}): enact bill/{slug}",
        "",
        summary or f"Constitutional ratification of subordinate legislation from {branch}.",
        "",
        "Constitutional-Verdict: RATIFIED",
        f"Constitution-Version: {constitution.version}",
        f"Constitution-Tag: {const_tag or 'untagged'}",
        f"Seal-Digest: {seal_digest or 'none'}",
        "Formal-Court: PASS",
        f"Court-Tier: {court_tier}",
        f"Judge-Model: {judge_model}",
    ]
    if precs:
        merge_msg_lines.append(f"Precedents-Applied: {', '.join(precs)}")
    if touched_statute_ids:
        merge_msg_lines.append(f"Statutes-Touched: {', '.join(touched_statute_ids)}")
    if applied_waiver_ids:
        merge_msg_lines.append(f"Sovereign-Waivers: {', '.join(applied_waiver_ids)}")

    # Ensure we are on main before merging
    if current_branch(repo_root) != main_branch:
        _run_git(repo_root, ["checkout", main_branch], check=True)

    # Remove worktree before branch cleanup (branch ref remains for merge)
    if wt_path.exists():
        _run_git(repo_root, ["worktree", "remove", "--force", str(wt_path)])
        if wt_path.exists():
            shutil.rmtree(wt_path, ignore_errors=True)

    merge_proc = _run_git(
        repo_root,
        ["merge", "--no-ff", branch, "-m", "\n".join(merge_msg_lines)],
        env={"CODEISLAW_SOVEREIGN": "1"},
    )
    if merge_proc.returncode != 0:
        raise RuntimeError(f"Git merge failed for '{branch}': {merge_proc.stderr.strip()}")

    docket_entry = JudicialDocketEntry(
        verdict="RATIFIED",
        constitution_version=constitution.version,
        constitution_tag=const_tag,
        seal_digest=seal_digest,
        formal_passed=True,
        git_anchor_valid=True,
        court_tier=court_tier,
        judge_model=judge_model,
        cited_articles=arts,
        precedents_applied=precs,
        statutes_touched=touched_statute_ids,
        evasion_detected=False,
        summary=summary or f"Bill '{branch}' ratified and merged into '{main_branch}'.",
    )
    commit_sha = record_judicial_note(repo_root, docket_entry, commit_ref="HEAD")
    _run_git(repo_root, ["branch", "-d", branch])
    return commit_sha, docket_entry


def inspect_git_ledger(repo_root: Path, constitution: Constitution | None = None) -> GitLedgerSnapshot:
    """Build complete Git Constitutional Ledger snapshot for CLI or Courtroom Dashboard."""
    if not is_git_repo(repo_root):
        return GitLedgerSnapshot(is_git_repo=False)

    anchor = (
        verify_git_tag_anchor(repo_root, constitution)
        if constitution is not None
        else GitAnchorResult(git_repo=True, tag_found=False, valid=True)
    )
    return GitLedgerSnapshot(
        is_git_repo=True,
        current_branch=current_branch(repo_root),
        latest_const_tag=latest_constitution_tag(repo_root),
        anchor=anchor,
        active_bills=list_bills(repo_root),
        docket=list_constitutional_docket(repo_root, limit=15),
    )


def git_ledger_to_dict(snapshot: GitLedgerSnapshot) -> dict[str, Any]:
    """Serialize `GitLedgerSnapshot` to a JSON-ready dict for MCP/Dashboard consumers."""
    return {
        "is_git_repo": snapshot.is_git_repo,
        "current_branch": snapshot.current_branch,
        "latest_const_tag": snapshot.latest_const_tag,
        "anchor": snapshot.anchor.model_dump(mode="json"),
        "active_bills": [
            {
                "name": b.name,
                "branch": b.branch,
                "worktree_path": b.worktree_path,
                "head_sha": b.head_sha,
            }
            for b in snapshot.active_bills
        ],
        "docket": snapshot.docket,
    }
