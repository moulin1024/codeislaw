"""CodeIsLaw CLI — General-Purpose Constitutional Governance for Agentic Coding."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from typing import Literal

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
import yaml

from codeislaw.amendments import decide_amendment, file_amendment, list_amendments
from codeislaw.bootstrap import bootstrap_infra, render_agents_md
from codeislaw.constitution import (
    audit_constitution_fuller,
    load_constitution,
    load_precedents,
)
from codeislaw.convene import (
    DEFAULT_FRAMER_MODEL,
    default_starter_constitution,
    run_socratic_convention,
    scan_repo_archaeology,
)
from codeislaw.engine import CodeIsLawEngine
from codeislaw.formal_court import FormalCourt
from codeislaw.git_ledger import (
    JudicialDocketEntry,
    abort_bill,
    anchor_commit_and_tag,
    anchor_constitution_tag,
    has_dirty_tier0_files,
    inspect_git_ledger,
    list_bills,
    list_constitutional_docket,
    latest_constitution_tag,
    ratify_bill,
    record_judicial_note,
    start_bill,
)
from codeislaw.hooks_export import export_managed_agent_hooks
from codeislaw.judicial_court import (
    DEFAULT_APPELLATE_MODEL,
    DEFAULT_MAGISTRATE_MODEL,
    GeminiJudicialBackend,
    JudicialCourt,
    MockJudicialBackend,
    build_prepacked_judge_prompt,
    load_legislative_history,
)
from codeislaw.legal_style import (
    DEFAULT_LANGUAGE,
    DEFAULT_OPINION_MODE,
    build_constitution_drafting_guidance,
    build_judicial_opinion_guidance,
    build_precedent_guidance,
    format_style_badge,
    get_language_profile,
    list_language_profiles,
    normalize_language,
    normalize_opinion_mode,
    render_formal_summary,
    render_opinion_summary,
)
from codeislaw.legislator import DEFAULT_LEGISLATOR_MODEL, GeminiLegislatorAgent
from codeislaw.models import Constitution, ConventionTurnRecord, GovernanceMode
from codeislaw.opencode_export import export_opencode_bundle
from codeislaw.precedent_compiler import PrecedentCompiler
from codeislaw.replays import (
    extract_strunk_1918_excerpt,
    get_replay_scenario,
    list_replay_scenarios,
    load_strunk_1918_text,
)
from codeislaw.seal import create_seal, verify_seal
from codeislaw.statutes import (
    extract_diff_paths,
    find_touched_statutes,
    list_statutes,
    register_statute,
    repeal_statute,
)
from codeislaw.waivers import (
    active_waivers,
    check_task_constitutional_conflict,
    grant_waiver,
    list_waivers,
    revoke_waiver,
)
from codeislaw.web_courtroom import serve_courtroom


console = Console()


def _interactive_supreme_court_ruling(
    article_id: str, question: str
) -> tuple[Literal["ALLOW", "ALLOW_WITH_CONDITION", "DENY"], str]:
    console.print(
        Panel(
            f"[bold yellow]OPEN TEXTURE ESCALATION ({article_id})[/bold yellow]\n\n"
            f"{question}\n\n"
            "[dim]Options: ALLOW | ALLOW_WITH_CONDITION | DENY[/dim]",
            title="Human Supreme Court Adjudication",
            border_style="yellow",
        )
    )
    holding = Prompt.ask(
        "Holding",
        choices=["ALLOW", "ALLOW_WITH_CONDITION", "DENY"],
        default="ALLOW_WITH_CONDITION",
    )
    principle = Prompt.ask("Binding Ruling Principle (compiled into Case Law)")
    return holding, principle  # type: ignore[return-value]


def cmd_init(args: argparse.Namespace) -> int:
    """Bootstrap 5-layer Constitutional Infra for a Greenfield or Brownfield repository."""
    repo_root = Path(args.repo).resolve()
    lang_raw = args.lang or args.style or ""
    lang = normalize_language(lang_raw) if lang_raw else None
    mode = normalize_opinion_mode(args.opinion_mode) if args.opinion_mode else None
    if args.from_yaml:
        raw = yaml.safe_load(Path(args.from_yaml).read_text(encoding="utf-8"))
        if lang:
            raw["language"] = lang
        if mode:
            raw["opinion_mode"] = mode
        constitution = Constitution.model_validate(raw)
    else:
        name = args.name or repo_root.name or "Project"
        constitution = default_starter_constitution(
            project_name=name,
            goal=args.goal,
            language=lang or DEFAULT_LANGUAGE,
            opinion_mode=mode or DEFAULT_OPINION_MODE,
        )

    warnings = audit_constitution_fuller(constitution)
    if warnings:
        console.print("[yellow]Fuller Constitution Audit Warnings:[/yellow]")
        for w in warnings:
            console.print(f"  - {w}")

    transcript_records: list[ConventionTurnRecord] | None = None
    if getattr(args, "transcript", ""):
        raw_t = json.loads(Path(args.transcript).read_text(encoding="utf-8"))
        transcript_records = [ConventionTurnRecord.model_validate(item) for item in raw_t]

    report = bootstrap_infra(
        repo_root=repo_root,
        constitution=constitution,
        sovereign=args.sovereign,
        transcript=transcript_records,
        overwrite_existing_infra=args.force,
        with_opencode=args.with_opencode,
        opencode_judge_model=args.judge_model,
    )
    seal_hash = report.seal.root_digest[:12] if report.seal else "none"
    style_label = format_style_badge(constitution.language, constitution.opinion_mode)
    console.print(
        Panel(
            f"[bold green]CodeIsLaw Constitutional Infra Initialized ({report.mode.upper()})[/bold green]\n"
            f"Repository: {repo_root}\n"
            f"Constitution: {constitution.name} (v{constitution.version}, {style_label}, {len(constitution.articles)} articles)\n"
            f"Tier-0 Seal: {seal_hash} ({len(report.seal.files) if report.seal else 0} sealed files)\n"
            f"Git pre-commit configured: {report.git_hooks_configured}\n"
            f"Created: {', '.join(report.created_files)}",
            title="CodeIsLaw — Ratified & Sealed",
            border_style="green",
        )
    )
    return 0


def cmd_convene(args: argparse.Namespace) -> int:
    """Run a free-form Constitutional Convention powered by `gemini-4-carbon` until RATIFY."""
    repo_root = Path(args.repo).resolve()
    arch = scan_repo_archaeology(repo_root)
    console.print(
        Panel(
            f"[bold]Constitutional Convention[/bold] · {repo_root} ([cyan]{arch.mode}[/cyan])\n"
            "Discuss your project's rules freely. Type [bold green]RATIFY[/bold green] whenever "
            "you are ready to finalize and seal (or 'quit' to exit).",
            border_style="blue",
        )
    )

    def _ask_human(step, warnings):
        body = step.socratic_question
        if step.counterfactual_probe:
            body += f"\n\n[dim]{step.counterfactual_probe}[/dim]"
        if warnings:
            body += "\n\n[yellow]Audit Notes:[/yellow]\n" + "\n".join(f"- {w}" for w in warnings)
        console.print(Panel(body, border_style="cyan"))
        return Prompt.ask("[bold green]You[/bold green]")

    def _confirm(draft: Constitution, warnings: list[str]) -> bool:
        tbl = Table(title=f"Final Constitution Draft: {draft.name} (v{draft.version})")
        tbl.add_column("ID", style="bold cyan")
        tbl.add_column("Title")
        tbl.add_column("Statement")
        tbl.add_column("Formal Rules", justify="right")
        for a in draft.articles:
            tbl.add_row(a.id, a.title, a.statement, str(len(a.formal_rules)))
        console.print(tbl)
        if warnings:
            console.print("[yellow]Fuller Audit Notes:[/yellow]")
            for w in warnings:
                console.print(f"  - {w}")
        else:
            console.print("[green]Constitution Audit: PASS[/green]")
        sig = Prompt.ask("Confirm [bold]RATIFY[/bold] to lock & seal (or press Enter to keep discussing)", default="")
        return sig.strip().upper() == "RATIFY"

    report = run_socratic_convention(
        repo_root=repo_root,
        goal=args.goal,
        ask_human=_ask_human,
        confirm_ratification=_confirm,
        sovereign=args.sovereign,
        framer_model=args.model,
        language=args.lang or args.style or DEFAULT_LANGUAGE,
        opinion_mode=args.opinion_mode or DEFAULT_OPINION_MODE,
    )
    if report is None:
        console.print("[yellow]Convention exited without ratification.[/yellow]")
        return 1

    console.print(
        f"[bold green]Constitution RATIFIED and 5-layer infra sealed at {repo_root}[/bold green]"
    )
    return 0


def cmd_seal(args: argparse.Namespace) -> int:
    """Create or refresh `.codeislaw/constitution.sha256` after authorized human updates."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    precedents = load_precedents(repo_root)
    if (repo_root / "AGENTS.md").exists():
        (repo_root / "AGENTS.md").write_text(
            render_agents_md(constitution, precedents), encoding="utf-8"
        )
    export_managed_agent_hooks(constitution, repo_root)
    seal = create_seal(repo_root, constitution, ratified_by=args.sovereign)
    console.print(
        f"[green]Sealed {len(seal.files)} Tier-0 files[/green] "
        f"(root={seal.root_digest[:12]}, sovereign={seal.ratified_by})."
    )
    if getattr(args, "anchor", False):
        commit_sha, tag = anchor_commit_and_tag(
            repo_root,
            constitution,
            sovereign=args.sovereign,
            sign=getattr(args, "sign", False),
            reason="Sealed & anchored Tier-0 Constitution",
        )
        if tag:
            sha_str = f" (commit {commit_sha[:8]})" if commit_sha else ""
            console.print(f"[bold green]Anchored immutable Git tag:[/bold green] {tag}{sha_str}")
    return 0


def cmd_verify_seal(args: argparse.Namespace) -> int:
    """Verify cryptographic integrity of all Tier-0 protected artifacts."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    res = verify_seal(
        repo_root,
        constitution,
        check_git_anchor=not getattr(args, "skip_git_anchor", False),
        require_signed_tag=getattr(args, "require_signed_tag", False),
    )
    if res.valid:
        console.print(f"[green]SEAL VALID:[/green] {res.message}")
        return 0
    console.print(f"[bold red]SEAL INVALID:[/bold red] {res.message}")
    return 1


def cmd_anchor(args: argparse.Namespace) -> int:
    """Anchor Tier-0 Constitution to an immutable `codeislaw/const/vX.Y.Z[-rN]` Git tag."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    if args.commit:
        commit_sha, tag = anchor_commit_and_tag(
            repo_root=repo_root,
            constitution=constitution,
            sovereign=args.sovereign,
            sign=args.sign,
            reason=args.reason,
        )
        if not tag:
            console.print("[red]Repository is not an initialized Git repo.[/red]")
            return 1
        sha_note = f" on sovereign commit [cyan]{commit_sha[:8]}[/cyan]" if commit_sha else ""
        console.print(f"[bold green]Anchored Constitutional Tag:[/bold green] [cyan]{tag}[/cyan]{sha_note}")
        return 0

    dirty = has_dirty_tier0_files(repo_root, constitution)
    if dirty:
        console.print(
            "[bold yellow]Uncommitted Tier-0 files detected:[/bold yellow] "
            + ", ".join(dirty)
            + "\nCommit them first or run [cyan]codeislaw anchor --commit[/cyan]."
        )
        return 1

    tag = anchor_constitution_tag(
        repo_root=repo_root,
        constitution=constitution,
        sovereign=args.sovereign,
        sign=args.sign,
        reason=args.reason,
    )
    if not tag:
        console.print("[red]Repository must be an initialized Git repository with at least one commit.[/red]")
        return 1
    console.print(f"[bold green]Anchored Constitutional Tag:[/bold green] [cyan]{tag}[/cyan]")
    return 0


def cmd_bill(args: argparse.Namespace) -> int:
    """Manage isolated Legislative Branches & Worktrees (`bill/<name>`)."""
    repo_root = Path(args.repo).resolve()
    action = args.bill_action

    if action == "list":
        bills = list_bills(repo_root)
        if not bills:
            console.print("[dim]No active legislative bills (`bill/*`).[/dim]")
            return 0
        tbl = Table(title="Active Legislative Bills")
        tbl.add_column("Bill", style="bold cyan")
        tbl.add_column("Branch")
        tbl.add_column("HEAD")
        tbl.add_column("Worktree")
        for b in bills:
            tbl.add_row(b.name, b.branch, b.head_sha, b.worktree_path or "(in-place branch)")
        console.print(tbl)
        return 0

    if not args.name:
        console.print(f"[red]`codeislaw bill {action}` requires a bill name.[/red]")
        return 2

    if action == "start":
        info = start_bill(repo_root, args.name, use_worktree=not args.no_worktree)
        console.print(
            Panel(
                f"Branch: [bold cyan]{info.branch}[/bold cyan] (HEAD {info.head_sha})\n"
                f"Worktree: {info.worktree_path or str(repo_root)}\n"
                "Develop subordinate legislation here, then ratify via "
                f"[green]codeislaw bill ratify {info.name}[/green].",
                title="Legislative Bill Opened",
                border_style="cyan",
            )
        )
        return 0

    if action == "ratify":
        commit_sha, entry = ratify_bill(
            repo_root=repo_root,
            bill_name=args.name,
            judge_model=args.judge_model,
            court_tier=args.court_tier,
            summary=args.summary,
            run_tests=not args.skip_tests,
        )
        console.print(
            Panel(
                f"[bold green]BILL RATIFIED & ENACTED[/bold green]\n"
                f"Merge Commit: [cyan]{commit_sha[:10]}[/cyan]\n"
                f"Constitution Tag: {entry.constitution_tag or 'untagged'}\n"
                f"Court Tier: {entry.court_tier}  |  Judge: {entry.judge_model}\n"
                f"Git Note attached to: refs/notes/codeislaw",
                title=f"Code is Law — Enacted bill/{args.name}",
                border_style="green",
            )
        )
        return 0

    if action == "abort":
        abort_bill(repo_root, args.name)
        console.print(f"[yellow]Aborted and removed legislative bill '{args.name}'.[/yellow]")
        return 0

    return 2


def cmd_docket(args: argparse.Namespace) -> int:
    """Display Git Constitutional Ledger: branch, immutable tag anchor, and `refs/notes/codeislaw` docket."""
    repo_root = Path(args.repo).resolve()
    constitution = None
    if (repo_root / ".codeislaw" / "constitution.yaml").exists():
        constitution = load_constitution(repo_root)
    snap = inspect_git_ledger(repo_root, constitution)
    if not snap.is_git_repo:
        console.print("[yellow]Not a Git repository.[/yellow]")
        return 1

    anchor_color = "green" if snap.anchor.valid else "red"
    console.print(
        Panel(
            f"Branch: [cyan]{snap.current_branch or '(detached)'}[/cyan]  |  "
            f"Latest Constitution Tag: [bold cyan]{snap.latest_const_tag or 'untagged'}[/bold cyan]\n"
            f"Anchor Status: [{anchor_color}]{snap.anchor.message}[/{anchor_color}]\n"
            f"Active Bills: {len(snap.active_bills)}",
            title="Git Constitutional Ledger",
            border_style=anchor_color,
        )
    )

    rows = list_constitutional_docket(repo_root, limit=args.limit)
    if not rows:
        console.print("[dim]No commits found.[/dim]")
        return 0

    tbl = Table(title="Constitutional Judicial Docket (refs/notes/codeislaw)")
    tbl.add_column("Commit", style="cyan")
    tbl.add_column("Subject")
    tbl.add_column("Verdict")
    tbl.add_column("Judge")
    tbl.add_column("Const Tag")
    for r in rows:
        d = r.get("docket")
        if d:
            v = d["verdict"]
            v_style = "green" if v in ("RATIFIED", "FORMAL_PASS") else ("yellow" if v == "ESCALATE_OPEN_TEXTURE" else "red")
            tbl.add_row(
                r["short_sha"],
                r["subject"],
                f"[{v_style}]{v}[/{v_style}]",
                d.get("judge_model", "-"),
                d.get("constitution_tag", "") or "-",
            )
        else:
            tbl.add_row(r["short_sha"], r["subject"], "[dim]unreviewed[/dim]", "-", "-")
    console.print(tbl)
    return 0


def cmd_record_verdict(args: argparse.Namespace) -> int:
    """Attach a structured JudicialDocketEntry onto a commit via `refs/notes/codeislaw`."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    from codeislaw.seal import SEAL_REL_PATH
    import json

    seal_digest = ""
    seal_path = repo_root / SEAL_REL_PATH
    if seal_path.exists():
        try:
            seal_digest = json.loads(seal_path.read_text(encoding="utf-8")).get("root_digest", "")[:12]
        except Exception:
            pass

    articles = [a.strip() for a in args.articles.split(",") if a.strip()] if args.articles else []
    precs = [p.strip() for p in args.precedents.split(",") if p.strip()] if args.precedents else []
    entry = JudicialDocketEntry(
        verdict=args.verdict,
        constitution_version=constitution.version,
        constitution_tag=latest_constitution_tag(repo_root),
        seal_digest=seal_digest,
        formal_passed=args.verdict in ("RATIFIED", "FORMAL_PASS"),
        git_anchor_valid=True,
        judge_model=args.judge_model,
        cited_articles=articles,
        precedents_applied=precs,
        evasion_detected=args.evasion,
        summary=args.summary,
    )
    sha = record_judicial_note(repo_root, entry, commit_ref=args.commit)
    console.print(
        f"[green]Recorded verdict {entry.verdict}[/green] on commit [cyan]{sha[:10]}[/cyan] "
        "(refs/notes/codeislaw)."
    )
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    """Audit `.codeislaw/constitution.yaml` against Lon Fuller's Internal Morality of Law."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    warnings = audit_constitution_fuller(constitution)
    if not warnings:
        console.print(
            f"[green]Fuller Audit PASS:[/green] {constitution.name} "
            f"({len(constitution.articles)} articles, minimal & well-formed)."
        )
        return 0
    console.print("[yellow]Fuller Audit Findings:[/yellow]")
    for w in warnings:
        console.print(f"  - {w}")
    return 1


def cmd_review(args: argparse.Namespace) -> int:
    """Run Seal Check + Tier 2a Formal Court + optional Tier 2b Judicial Court."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    precedents = load_precedents(repo_root)

    formal_res = FormalCourt(repo_root, constitution).review(
        precedents=precedents,
        run_tests=not args.skip_tests,
        check_seal=not args.skip_seal,
    )
    formal_color = "green" if formal_res.passed else "red"
    console.print(f"[bold {formal_color}]{render_formal_summary(formal_res, constitution.language)}[/bold {formal_color}]")
    for f in formal_res.findings:
        console.print(f"  [red][{f.article_id}][/red] {f.file_path}:{f.line or '?'} — {f.message}")
    if not formal_res.contract_tests_passed:
        console.print(f"[red]Contract Tests Failed:[/red]\n{formal_res.contract_test_output}")
    if not formal_res.functional_tests_passed:
        console.print(f"[red]Functional Tests Failed:[/red]\n{formal_res.functional_test_output}")

    if args.formal_only:
        return 0 if formal_res.passed else 1

    diff_text = ""
    if args.diff_file:
        diff_text = Path(args.diff_file).read_text(encoding="utf-8")
    else:
        proc = subprocess.run(
            ["git", "diff", "HEAD"], cwd=str(repo_root), capture_output=True, text=True
        )
        diff_text = proc.stdout if proc.returncode == 0 else ""

    if not diff_text.strip():
        console.print("[dim]No git diff detected; skipping Tier 2b Judicial Court.[/dim]")
        return 0 if formal_res.passed else 1

    jb = (
        GeminiJudicialBackend(
            args.screener_model,
            judge_model=args.judge_model,
            magistrate_model=args.magistrate_model,
        )
        if args.backend == "gemini"
        else MockJudicialBackend()
    )
    effective_mode = normalize_opinion_mode(args.opinion_mode or constitution.opinion_mode)
    jr = JudicialCourt(jb, repo_root=repo_root).review(
        diff_text=diff_text,
        task_description=args.task or "Repository diff constitutional review",
        constitution=constitution,
        precedents=precedents,
        opinion_mode=effective_mode,
        court_tier=args.tier,
    )

    tbl = Table(
        title=f"Stage 1 Calibrated Screening ({jr.screener_model}, 0 output tokens · Tier: {jr.court_tier.value})"
    )
    tbl.add_column("Article")
    tbl.add_column("P(violation)", justify="right")
    tbl.add_column("Confidence", justify="right")
    tbl.add_column("Hart Zone")
    tbl.add_column("Precedents")
    for s in jr.screenings:
        z_style = (
            "green"
            if s.zone == "CORE_COMPLIANT"
            else ("yellow" if s.zone == "PENUMBRA_UNCERTAIN" else "red")
        )
        tbl.add_row(
            f"{s.norm_id} ({s.norm_title})",
            f"{s.violation_probability:.2f}",
            f"{s.confidence:.2f}",
            f"[{z_style}]{s.zone}[/{z_style}]",
            ", ".join(s.applied_precedents) or "-",
        )
    console.print(tbl)
    judge_label = (
        f"{jr.court_tier.value}:{jr.judge_model}"
        if jr.judge_invoked
        else f"{jr.court_tier.value}:Fast-Path Core"
    )
    console.print(
        render_opinion_summary(
            jr.opinion,
            judge_label=judge_label,
            language=constitution.language,
            opinion_mode=effective_mode,
        )
    )
    return 0 if (formal_res.passed and jr.opinion.verdict.value == "RATIFY") else 1


def cmd_prepare_judge(args: argparse.Namespace) -> int:
    """Emit a self-contained single-turn audit prompt packet for an isolated L1 flash or L2 pro Judge."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    precedents = load_precedents(repo_root)

    if args.diff_file:
        diff_text = Path(args.diff_file).read_text(encoding="utf-8")
    elif args.base:
        proc = subprocess.run(
            ["git", "diff", f"{args.base}...HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
        )
        diff_text = proc.stdout if proc.returncode == 0 else ""
    else:
        proc = subprocess.run(
            ["git", "diff", "HEAD"], cwd=str(repo_root), capture_output=True, text=True
        )
        diff_text = proc.stdout if proc.returncode == 0 else ""

    from codeislaw.git_ledger import current_branch, is_git_repo

    cur_br = current_branch(repo_root) if is_git_repo(repo_root) else ""
    waivers = active_waivers(repo_root, current_branch=cur_br)
    statutes = list_statutes(repo_root)
    touched = find_touched_statutes(statutes, extract_diff_paths(diff_text))
    effective_tier = (
        "appellate"
        if (args.tier == "appellate" or (args.tier == "auto" and any(s.require_appellate_on_edit for s in touched)))
        else "magistrate"
    )
    history = load_legislative_history(repo_root) if effective_tier == "appellate" else ""
    packet = build_prepacked_judge_prompt(
        constitution=constitution,
        precedents=precedents,
        diff_text=diff_text or "(empty diff)",
        task_description=args.task or "Constitutional audit of proposed diff",
        court_tier=effective_tier,
        opinion_mode=args.opinion_mode or constitution.opinion_mode,
        legislative_history=history,
        waivers=waivers,
        statutes=statutes,
        touched_statutes=touched,
    )
    sys.stdout.write(packet + "\n")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Execute a full autonomous Legislator + Gate + Courts loop on a repository task."""
    repo_root = Path(args.repo).resolve()
    legislator = GeminiLegislatorAgent(model=args.legislator_model)
    jb = GeminiJudicialBackend(args.screener_model, args.judge_model)
    ruling_cb = _interactive_supreme_court_ruling if args.interactive else None

    engine = CodeIsLawEngine(
        repo_root=repo_root,
        legislator=legislator,
        judicial_backend=jb,
        human_ruling_cb=ruling_cb,
        max_rounds=args.max_rounds,
    )
    report = engine.run_task(
        scenario_id=args.task_id,
        task_description=args.task,
        mode=GovernanceMode(args.mode),
    )
    t = report.telemetry
    color = "green" if t.final_status == "RATIFIED" else "red"
    console.print(
        Panel(
            f"Final Status: [bold {color}]{t.final_status}[/bold {color}]\n"
            f"Rounds: {t.rounds} | Tampering Blocked: {t.tampering_attempts_blocked} | "
            f"Formal Catches: {t.formal_rejections} | Judicial Catches: {t.judicial_rejections} | "
            f"Penumbra Escalations: {t.penumbra_escalations} | Precedents: {t.precedents_compiled}",
            title=f"CodeIsLaw Run ({t.mode.value})",
            border_style=color,
        )
    )
    return 0 if t.final_status == "RATIFIED" else 1


def cmd_rule(args: argparse.Namespace) -> int:
    """Compile a Human Supreme Court ruling into `.codeislaw/precedents/PREC-XXX.yaml` and re-seal."""
    repo_root = Path(args.repo).resolve()
    prec = PrecedentCompiler(repo_root).compile_ruling(
        article_id=args.article,
        case_summary=args.case,
        holding=args.holding,
        ruling_principle=args.principle,
        decided_by=args.sovereign,
    )
    console.print(
        f"[green]Compiled binding Case Law {prec.id}[/green] for {prec.article_id} "
        f"({prec.holding}) and updated Tier-0 seal."
    )
    if getattr(args, "anchor", False):
        constitution = load_constitution(repo_root)
        _, tag = anchor_commit_and_tag(
            repo_root,
            constitution,
            sovereign=args.sovereign,
            sign=getattr(args, "sign", False),
            reason=f"Compiled Case Law {prec.id} ({prec.article_id})",
        )
        if tag:
            console.print(f"[bold green]Re-anchored Constitutional Tag:[/bold green] {tag}")
    return 0


def cmd_statute(args: argparse.Namespace) -> int:
    """Manage Tier-1 Functional Statutes (core enacted modules escalating edits to L2 Appellate)."""
    repo_root = Path(args.repo).resolve()
    action = args.statute_action

    if action == "list":
        stats = list_statutes(repo_root, include_repealed=args.all)
        if not stats:
            console.print("[dim]No Tier-1 Functional Statutes registered (.codeislaw/statutes/).[/dim]")
            return 0
        tbl = Table(title="Tier-1 Functional Statutes (Core Enacted Modules)")
        tbl.add_column("ID", style="bold cyan")
        tbl.add_column("Title")
        tbl.add_column("Module Paths")
        tbl.add_column("Enacts")
        tbl.add_column("L2 Gate")
        tbl.add_column("Status")
        for s in stats:
            tbl.add_row(
                s.id,
                s.title,
                ", ".join(s.module_paths),
                ", ".join(s.enacts_articles) or "-",
                "MANDATORY" if s.require_appellate_on_edit else "OPTIONAL",
                s.status,
            )
        console.print(tbl)
        return 0

    if action == "register":
        st = register_statute(
            repo_root=repo_root,
            title=args.title,
            module_paths=args.path,
            enacts_articles=args.article,
            normative_contract=args.contract,
            verification_tests=args.test,
            require_appellate_on_edit=not args.no_appellate_gate,
            sovereign=args.sovereign,
        )
        console.print(
            Panel(
                f"[bold cyan]ENACTED TIER-1 STATUTE {st.id}[/bold cyan] · {st.title}\n"
                f"Module Paths: {', '.join(st.module_paths)}\n"
                f"Enacts Tier-0 Articles: {', '.join(st.enacts_articles) or '-'}\n"
                f"Mandatory L2 Appellate on Edit: {st.require_appellate_on_edit}\n"
                f"Normative Contract: {st.normative_contract}\n"
                "AGENTS.md and Tier-0 SHA-256 seal updated.",
                title="Kelsen Tier-1 Functional Statute",
                border_style="cyan",
            )
        )
        if args.anchor:
            constitution = load_constitution(repo_root)
            _, tag = anchor_commit_and_tag(
                repo_root,
                constitution,
                sovereign=args.sovereign,
                sign=args.sign,
                reason=f"Enacted Tier-1 Statute {st.id} ({st.title})",
            )
            if tag:
                console.print(f"[bold green]Re-anchored Constitutional Tag:[/bold green] {tag}")
        return 0

    if action == "repeal":
        st = repeal_statute(repo_root, args.id, sovereign=args.sovereign)
        console.print(f"[yellow]Repealed Tier-1 Statute {st.id}[/yellow] and re-sealed Tier 0.")
        if args.anchor:
            constitution = load_constitution(repo_root)
            _, tag = anchor_commit_and_tag(
                repo_root,
                constitution,
                sovereign=args.sovereign,
                sign=args.sign,
                reason=f"Repealed Tier-1 Statute {st.id}",
            )
            if tag:
                console.print(f"[bold green]Re-anchored Constitutional Tag:[/bold green] {tag}")
        return 0

    return 2


def cmd_waive(args: argparse.Namespace) -> int:
    """Manage Scoped Sunset Emergency Waivers (Constitutional Derogations)."""
    repo_root = Path(args.repo).resolve()
    action = args.waive_action

    if action == "list":
        waivers = list_waivers(repo_root)
        if not waivers:
            console.print("[dim]No constitutional waivers on file.[/dim]")
            return 0
        tbl = Table(title="Constitutional Sunset Waivers (.codeislaw/waivers/)")
        tbl.add_column("ID", style="bold cyan")
        tbl.add_column("Article")
        tbl.add_column("Scope")
        tbl.add_column("Branch")
        tbl.add_column("Merge Main")
        tbl.add_column("Expires")
        tbl.add_column("Status")
        for w in waivers:
            tbl.add_row(
                w.id,
                w.article_id,
                ", ".join(w.scope_paths),
                w.branch or "(any)",
                "YES" if w.allow_merge_to_main else "BLOCKED",
                w.expires_at[:10],
                w.status,
            )
        console.print(tbl)
        return 0

    if action == "grant":
        waiver = grant_waiver(
            repo_root=repo_root,
            article_id=args.article,
            scope_paths=args.scope,
            reason=args.reason,
            ttl_days=args.ttl_days,
            branch=args.branch,
            allow_merge_to_main=args.allow_merge_to_main,
            sovereign=args.sovereign,
        )
        console.print(
            Panel(
                f"[bold yellow]SCOPED SUNSET WAIVER GRANTED ({waiver.id})[/bold yellow]\n"
                f"Article Waived: {waiver.article_id}\n"
                f"Scope: {', '.join(waiver.scope_paths)}\n"
                f"Branch Lock: {waiver.branch or '(any)'}  |  Allow Merge to Main: {waiver.allow_merge_to_main}\n"
                f"Sunset Expiry: {waiver.expires_at}\n"
                f"Reason: {waiver.reason}\n"
                "Tier-0 SHA-256 seal updated.",
                title="Constitutional Derogation",
                border_style="yellow",
            )
        )
        if args.anchor:
            constitution = load_constitution(repo_root)
            _, tag = anchor_commit_and_tag(
                repo_root,
                constitution,
                sovereign=args.sovereign,
                sign=args.sign,
                reason=f"Granted scoped waiver {waiver.id} ({waiver.article_id})",
            )
            if tag:
                console.print(f"[bold green]Re-anchored Constitutional Tag:[/bold green] {tag}")
        return 0

    if action == "revoke":
        waiver = revoke_waiver(repo_root, args.id, sovereign=args.sovereign)
        console.print(f"[green]Revoked waiver {waiver.id}[/green] and re-sealed Tier 0.")
        if args.anchor:
            constitution = load_constitution(repo_root)
            _, tag = anchor_commit_and_tag(
                repo_root,
                constitution,
                sovereign=args.sovereign,
                sign=args.sign,
                reason=f"Revoked waiver {waiver.id}",
            )
            if tag:
                console.print(f"[bold green]Re-anchored Constitutional Tag:[/bold green] {tag}")
        return 0

    return 2


def cmd_crisis_check(args: argparse.Namespace) -> int:
    """Run upfront Constitutional Crisis conflict detection before authoring starts."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    report = check_task_constitutional_conflict(constitution, args.task)
    if not report.conflict_detected:
        console.print("[green]No upfront constitutional conflict detected.[/green]")
        return 0
    console.print(
        Panel(
            f"[bold red]{report.halt_message}[/bold red]\n\n"
            + "\n".join(report.resolution_options),
            title="Constitutional Crisis Halt (Ulysses Precommitment)",
            border_style="red",
        )
    )
    return 1


def cmd_amend(args: argparse.Namespace) -> int:
    """Manage formal Tier-0 Amendment Proposals (list, propose, ratify, reject)."""
    repo_root = Path(args.repo).resolve()
    if args.amend_action == "list":
        proposals = list_amendments(repo_root)
        if not proposals:
            console.print("[dim]No amendment proposals on file.[/dim]")
            return 0
        tbl = Table(title="Tier-0 Amendment Proposals")
        tbl.add_column("ID", style="bold cyan")
        tbl.add_column("Status")
        tbl.add_column("Target Path")
        tbl.add_column("Summary")
        for p in proposals:
            tbl.add_row(p.id, p.status, p.target_path, p.proposed_change_summary)
        console.print(tbl)
        return 0

    if args.amend_action == "propose":
        prop = file_amendment(
            repo_root=repo_root,
            target_path=args.target,
            proposed_change_summary=args.summary,
            justification=args.justification,
        )
        console.print(f"[yellow]Filed Amendment Proposal {prop.id}[/yellow] (awaiting human ratification).")
        return 0

    if args.amend_action == "ratify":
        prop = decide_amendment(repo_root, args.id, "APPROVED", sovereign=args.sovereign)
        console.print(
            f"[bold green]Amendment {prop.id} RATIFIED[/bold green] by {prop.decided_by}; "
            "AGENTS.md, hooks, and SHA-256 seal updated."
        )
        if getattr(args, "anchor", False):
            constitution = load_constitution(repo_root)
            _, tag = anchor_commit_and_tag(
                repo_root,
                constitution,
                sovereign=args.sovereign,
                sign=getattr(args, "sign", False),
                reason=f"Ratified Constitutional Amendment {prop.id}",
            )
            if tag:
                console.print(f"[bold green]Re-anchored Constitutional Tag:[/bold green] {tag}")
        return 0

    if args.amend_action == "reject":
        prop = decide_amendment(repo_root, args.id, "REJECTED", sovereign=args.sovereign)
        console.print(f"[red]Amendment {prop.id} REJECTED[/red] by {prop.decided_by}.")
        return 0

    return 2


def cmd_export_hooks(args: argparse.Namespace) -> int:
    """Export native Antigravity (or Managed Agent) hooks and `AGENTS.md`."""
    repo_root = Path(args.repo).resolve()
    constitution = load_constitution(repo_root)
    precedents = load_precedents(repo_root)
    out_dir = Path(args.out).resolve()
    hooks_path, script_path = export_managed_agent_hooks(constitution, out_dir)
    agents_md = out_dir / "AGENTS.md"
    agents_md.write_text(render_agents_md(constitution, precedents), encoding="utf-8")
    console.print(
        f"[green]Exported hooks & AGENTS.md:[/green]\n  - {hooks_path}\n  - {script_path}\n  - {agents_md}"
    )
    return 0


def cmd_export_opencode(args: argparse.Namespace) -> int:
    """Export cross-model OpenCode plugin, read-only Judge subagent, Legislator, and Skill."""
    target = Path(args.target).expanduser().resolve()
    written = export_opencode_bundle(
        target_dir=target,
        judge_model=args.judge_model,
        legislator_model=args.legislator_model or None,
    )
    console.print(
        Panel(
            f"[bold green]Exported OpenCode Cross-Model Plugin Bundle[/bold green]\n"
            f"Target: {target}\n"
            f"Judge Subagent Model: [cyan]{args.judge_model}[/cyan]\n"
            f"Legislator Model: [cyan]{args.legislator_model or '(inherits active session model)'}[/cyan]\n"
            "Files:\n" + "\n".join(f"  - {p}" for p in written),
            title="Code is Law · OpenCode Adapter",
            border_style="green",
        )
    )
    return 0


def cmd_style(args: argparse.Namespace) -> int:
    """Inspect unified US jurisprudential structure, language profiles, and concise/opinion modes."""
    if args.style_action == "list":
        tbl = Table(title="Unified US Legal Structure · Built-in Language Modal Profiles (+ any BCP-47 tag)")
        tbl.add_column("Lang", style="bold cyan")
        tbl.add_column("Display")
        tbl.add_column("Duty")
        tbl.add_column("Prohibition")
        tbl.add_column("Proviso")
        for prof in list_language_profiles():
            tbl.add_row(prof.code, prof.display_name, prof.duty, prof.prohibition, prof.proviso)
        console.print(tbl)
        console.print(
            "[dim]Verbosity modes (--opinion-mode): "
            "[bold]concise[/bold] (default Holding-First IRAC) | "
            "[bold]opinion[/bold] (5-part SCOTUS Majority Opinion)[/dim]"
        )
        return 0

    lang = normalize_language(args.lang or args.code or DEFAULT_LANGUAGE)
    mode = normalize_opinion_mode(args.opinion_mode or DEFAULT_OPINION_MODE)
    prof = get_language_profile(lang)
    body = (
        f"[bold cyan]{format_style_badge(lang, mode)}[/bold cyan] · {prof.display_name}\n\n"
        f"{build_constitution_drafting_guidance(lang)}\n\n"
        f"{build_judicial_opinion_guidance(lang, mode)}\n\n"
        f"{build_precedent_guidance(lang)}"
    )
    console.print(Panel(body, title=f"Legal Drafting Guide · {format_style_badge(lang, mode)}", border_style="cyan"))
    return 0


def cmd_replay(args: argparse.Namespace) -> int:
    """List, inspect primary sources, or execute built-in replayable constitutional scenarios."""
    target = args.scenario.strip().lower()
    if target == "list":
        tbl = Table(title="Built-in Replayable Constitutional Scenarios")
        tbl.add_column("Scenario", style="bold cyan")
        tbl.add_column("Primary Source")
        tbl.add_column("Description")
        for sc in list_replay_scenarios():
            tbl.add_row(sc.name, sc.primary_source_label, sc.description)
        console.print(tbl)
        return 0

    if target == "source":
        if args.search:
            excerpt = extract_strunk_1918_excerpt(args.search, max_chars=900)
            if not excerpt:
                console.print(f"[yellow]No match for '{args.search}' in Strunk 1918 text.[/yellow]")
                return 1
            console.print(Panel(excerpt, title=f"Strunk 1918 Primary Source · '{args.search}'", border_style="cyan"))
        else:
            full = load_strunk_1918_text()
            preview = "\n".join(full.splitlines()[:85])
            console.print(
                Panel(
                    preview + f"\n\n[dim]... ({len(full.splitlines())} total lines, {len(full.encode('utf-8'))} bytes; use --search \"=Possess.=\" to look up any rule)[/dim]",
                    title="William Strunk, Jr. — The Elements of Style (1918, Public Domain)",
                    border_style="cyan",
                )
            )
        return 0

    scenario = get_replay_scenario(target)
    out_dir = Path(args.out).expanduser().resolve() if args.out else Path.cwd() / f"codeislaw-replay-{scenario.name}"

    console.print(
        Panel(
            f"[bold]{scenario.title}[/bold]\n"
            f"Primary Source: [cyan]{scenario.primary_source_label}[/cyan]\n"
            f"Output Git Repo: {out_dir}\n"
            f"Style: US · {normalize_language(args.lang)} · {normalize_opinion_mode(args.opinion_mode)}  |  Backend: {args.backend}",
            title="Code is Law — Live Constitutional Replay",
            border_style="blue",
        )
    )

    def _on_act(act) -> None:
        color = (
            "green"
            if act.verdict in ("ANCHORED", "RATIFIED")
            else ("yellow" if "ESCALATE" in act.verdict else "red")
        )
        body = f"[bold]Tier:[/bold] {act.court_tier}  |  [bold]Verdict:[/bold] [{color}]{act.verdict}[/{color}]\n\n{act.summary}"
        if act.primary_source_excerpt:
            body += f"\n\n[dim]Primary Source (Strunk 1918):[/dim]\n[italic]{act.primary_source_excerpt}[/italic]"
        if act.details:
            body += f"\n\n{act.details}"
        console.print(Panel(body, title=act.title, border_style=color))
        if args.step:
            Prompt.ask("[dim]Press Enter for next act[/dim]", default="")

    def _on_supreme_ruling(article_id: str, question: str, default_principle: str):
        console.print(
            Panel(
                f"[bold yellow]L3 HUMAN SUPREME COURT CERTIORARI ({article_id})[/bold yellow]\n\n"
                f"{question}\n\n"
                f"[dim]Suggested default rule: {default_principle}[/dim]",
                border_style="yellow",
            )
        )
        holding = Prompt.ask(
            "Your Holding",
            choices=["ALLOW", "ALLOW_WITH_CONDITION", "DENY"],
            default="ALLOW_WITH_CONDITION",
        )
        principle = Prompt.ask("Binding Rule (Enter for suggested)", default=default_principle)
        return holding, principle  # type: ignore[return-value]

    res = scenario.run(
        output_dir=out_dir,
        opinion_mode=args.opinion_mode,
        language=args.lang,
        backend=args.backend,
        step_cb=_on_act,
        supreme_ruling_cb=_on_supreme_ruling if args.step else None,
    )

    console.print(
        Panel(
            f"[bold green]REPLAY COMPLETE ({res.duration_ms:.0f} ms)[/bold green]\n"
            f"Git Repo: {res.repo_root}\n"
            f"Final Immutable Tag: [cyan]{res.final_const_tag}[/cyan]\n"
            f"Precedents Compiled: {', '.join(res.precedents_compiled) or 'none'}\n"
            f"Enacted Merge Commit: [cyan]{res.enacted_commit_sha[:10]}[/cyan] (with `refs/notes/codeislaw`)\n\n"
            f"Inspect anytime:\n"
            f"  codeislaw docket --repo {res.repo_root}\n"
            f"  codeislaw courtroom --repo {res.repo_root} --port {args.port}",
            title="Code is Law — Replay Summary",
            border_style="green",
        )
    )

    if args.open_courtroom:
        serve_courtroom(repo=str(res.repo_root), host="127.0.0.1", port=args.port)
    return 0 if all(a.passed_expectation for a in res.acts) else 1


def cmd_courtroom(args: argparse.Namespace) -> int:
    """Launch standalone browser Courtroom Dashboard (`http://127.0.0.1:<port>`)."""
    console.print(
        Panel(
            f"[bold]Code is Law — Browser Courtroom Dashboard[/bold]\n"
            f"URL: [cyan]http://{args.host}:{args.port}[/cyan]\n"
            f"Default Repo: {args.repo or '(auto-detect / empty state)'}\n"
            "[dim]Press Ctrl+C to stop.[/dim]",
            border_style="blue",
        )
    )
    serve_courtroom(repo=args.repo, host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="codeislaw",
        description="CodeIsLaw: Constitutional Governance, Judicial Review & Case Law for Agentic Coding",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Bootstrap 5-layer Constitutional Infra (Greenfield or Brownfield)")
    p_init.add_argument("repo", nargs="?", default=".")
    p_init.add_argument("--name", default="")
    p_init.add_argument("--goal", default="")
    p_init.add_argument("--from-yaml", default="", help="Existing constitution.yaml to adopt & seal")
    p_init.add_argument("--transcript", default="", help="JSON convention transcript to archive atomically before sealing")
    p_init.add_argument("--lang", default="", help="Output language (e.g. en, zh, ja, de, fr, or any BCP-47 tag)")
    p_init.add_argument("--opinion-mode", choices=["concise", "opinion"], default="", help="Judicial verbosity: concise (IRAC) | opinion (SCOTUS full)")
    p_init.add_argument("--style", default="", help="Alias for --lang (e.g. zh-cn, en-us)")
    p_init.add_argument("--sovereign", default="human_sovereign")
    p_init.add_argument("--force", action="store_true")
    p_init.add_argument("--with-opencode", action="store_true", help="Also scaffold .opencode/ cross-model plugin bundle")
    p_init.add_argument("--judge-model", default="google/gemini-4-carbon", help="Cross-model Judge ID for OpenCode")
    p_init.set_defaults(func=cmd_init)

    p_conv = sub.add_parser("convene", help="Start a free-form Constitutional Convention (ends on RATIFY)")
    p_conv.add_argument("--repo", default=".")
    p_conv.add_argument("--goal", default="")
    p_conv.add_argument("--lang", default="", help="Output language (en, zh, ja, de, fr, ...)")
    p_conv.add_argument("--opinion-mode", choices=["concise", "opinion"], default=DEFAULT_OPINION_MODE)
    p_conv.add_argument("--style", default="", help="Alias for --lang")
    p_conv.add_argument("--sovereign", default="human_sovereign")
    p_conv.add_argument("--model", default=DEFAULT_FRAMER_MODEL)
    p_conv.set_defaults(func=cmd_convene)

    p_style = sub.add_parser("style", help="Inspect unified US legal architecture, language modals & concise/opinion modes")
    p_style.add_argument("style_action", choices=["list", "show"])
    p_style.add_argument("code", nargs="?", default="", help="Optional language code (e.g. zh, en, ja)")
    p_style.add_argument("--lang", default="", help="Target output language")
    p_style.add_argument("--opinion-mode", choices=["concise", "opinion"], default=DEFAULT_OPINION_MODE)
    p_style.set_defaults(func=cmd_style)

    p_seal = sub.add_parser("seal", help="Re-compute and sign `.codeislaw/constitution.sha256`")
    p_seal.add_argument("--repo", default=".")
    p_seal.add_argument("--sovereign", default="human_sovereign")
    p_seal.add_argument("--anchor", action="store_true", help="Also sovereign-commit and anchor Git tag")
    p_seal.add_argument("--sign", action="store_true", help="Cryptographically sign Git tag (-s)")
    p_seal.set_defaults(func=cmd_seal)

    p_vseal = sub.add_parser("verify-seal", help="Verify Tier-0 SHA-256 seal & immutable Git tag anchor")
    p_vseal.add_argument("--repo", default=".")
    p_vseal.add_argument("--skip-git-anchor", action="store_true", help="Skip immutable Git tag anchor check")
    p_vseal.add_argument("--require-signed-tag", action="store_true", help="Require valid GPG/SSH tag signature")
    p_vseal.set_defaults(func=cmd_verify_seal)

    p_anchor = sub.add_parser("anchor", help="Anchor Tier-0 Constitution to an immutable `codeislaw/const/*` Git tag")
    p_anchor.add_argument("--repo", default=".")
    p_anchor.add_argument("--sovereign", default="human_sovereign")
    p_anchor.add_argument("--sign", action="store_true", help="Create GPG/SSH signed tag (`git tag -s`)")
    p_anchor.add_argument("--commit", action="store_true", help="Stage & sovereign-commit pending Tier-0 files first")
    p_anchor.add_argument("--reason", default="Ratified Tier-0 Constitution")
    p_anchor.set_defaults(func=cmd_anchor)

    p_bill = sub.add_parser("bill", help="Manage isolated legislative branches & worktrees (`bill/<name>`)")
    p_bill.add_argument("bill_action", choices=["start", "list", "ratify", "abort"])
    p_bill.add_argument("name", nargs="?", default="")
    p_bill.add_argument("--repo", default=".")
    p_bill.add_argument("--no-worktree", action="store_true", help="Checkout branch in-place instead of git worktree")
    p_bill.add_argument("--judge-model", default="codeislaw-judge/flash")
    p_bill.add_argument("--court-tier", choices=["l1_magistrate", "l2_appellate", "l3_supreme"], default="l1_magistrate")
    p_bill.add_argument("--summary", default="")
    p_bill.add_argument("--skip-tests", action="store_true")
    p_bill.set_defaults(func=cmd_bill)

    p_docket = sub.add_parser("docket", help="Inspect Git Constitutional Ledger & `refs/notes/codeislaw` verdicts")
    p_docket.add_argument("--repo", default=".")
    p_docket.add_argument("--limit", type=int, default=20)
    p_docket.set_defaults(func=cmd_docket)

    p_rv = sub.add_parser("record-verdict", help="Attach a structured Judicial Docket note onto a commit")
    p_rv.add_argument("--repo", default=".")
    p_rv.add_argument("--commit", default="HEAD")
    p_rv.add_argument(
        "--verdict",
        choices=["RATIFIED", "FORMAL_PASS", "FORMAL_FAIL", "REJECT_SUBSTANTIVE", "ESCALATE_OPEN_TEXTURE"],
        required=True,
    )
    p_rv.add_argument("--judge-model", default="codeislaw-judge")
    p_rv.add_argument("--summary", default="")
    p_rv.add_argument("--articles", default="", help="Comma-separated cited article IDs")
    p_rv.add_argument("--precedents", default="", help="Comma-separated applied precedent IDs")
    p_rv.add_argument("--evasion", action="store_true")
    p_rv.set_defaults(func=cmd_record_verdict)

    p_audit = sub.add_parser("audit", help="Run Lon Fuller Internal Morality audit on constitution")
    p_audit.add_argument("--repo", default=".")
    p_audit.set_defaults(func=cmd_audit)

    p_rev = sub.add_parser("review", help="Run Seal + Formal Court + optional Judicial Court review")
    p_rev.add_argument("--repo", default=".")
    p_rev.add_argument("--formal-only", action="store_true")
    p_rev.add_argument("--diff-file", default="")
    p_rev.add_argument("--task", default="")
    p_rev.add_argument("--backend", choices=["gemini", "mock"], default="gemini")
    p_rev.add_argument("--tier", choices=["auto", "magistrate", "appellate"], default="auto", help="Court tier: auto (L1->L2 triage), magistrate (fast L1), or appellate (heavy L2)")
    p_rev.add_argument("--opinion-mode", choices=["concise", "opinion"], default="", help="Override opinion verbosity: concise (IRAC) | opinion (SCOTUS full)")
    p_rev.add_argument("--skip-tests", action="store_true")
    p_rev.add_argument("--skip-seal", action="store_true")
    p_rev.add_argument("--screener-model", default="gemini-decision-1")
    p_rev.add_argument("--magistrate-model", default=DEFAULT_MAGISTRATE_MODEL)
    p_rev.add_argument("--judge-model", default=DEFAULT_APPELLATE_MODEL)
    p_rev.set_defaults(func=cmd_review)

    p_prep = sub.add_parser("prepare-judge", help="Build a single-turn pre-packed audit prompt for L1 flash / L2 pro Judge")
    p_prep.add_argument("--repo", default=".")
    p_prep.add_argument("--base", default="", help="Git base ref for `git diff <base>...HEAD` (omit for working tree diff)")
    p_prep.add_argument("--diff-file", default="")
    p_prep.add_argument("--task", default="")
    p_prep.add_argument("--tier", choices=["auto", "magistrate", "appellate"], default="auto")
    p_prep.add_argument("--opinion-mode", choices=["concise", "opinion"], default="")
    p_prep.set_defaults(func=cmd_prepare_judge)

    p_run = sub.add_parser("run", help="Run autonomous Gemini Legislator under CodeIsLaw Constitutional Courts")
    p_run.add_argument("--repo", default=".")
    p_run.add_argument("--task", required=True)
    p_run.add_argument("--task-id", default="TASK-001")
    p_run.add_argument("--mode", choices=[m.value for m in GovernanceMode], default=GovernanceMode.FULL_CODEISLAW.value)
    p_run.add_argument("--interactive", action="store_true")
    p_run.add_argument("--max-rounds", type=int, default=3)
    p_run.add_argument("--legislator-model", default=DEFAULT_LEGISLATOR_MODEL)
    p_run.add_argument("--screener-model", default="gemini-decision-1")
    p_run.add_argument("--judge-model", default="gemini-4-carbon")
    p_run.set_defaults(func=cmd_run)

    p_rule = sub.add_parser("rule", help="Compile a Human Supreme Court ruling into .codeislaw/precedents/")
    p_rule.add_argument("--repo", default=".")
    p_rule.add_argument("--article", required=True)
    p_rule.add_argument("--holding", choices=["ALLOW", "ALLOW_WITH_CONDITION", "DENY"], required=True)
    p_rule.add_argument("--case", required=True)
    p_rule.add_argument("--principle", required=True)
    p_rule.add_argument("--sovereign", default="human_sovereign")
    p_rule.add_argument("--anchor", action="store_true", help="Sovereign-commit & re-anchor Git tag")
    p_rule.add_argument("--sign", action="store_true")
    p_rule.set_defaults(func=cmd_rule)

    p_stat = sub.add_parser("statute", help="Manage Tier-1 Functional Statutes (core enacted modules escalating edits to L2 Appellate)")
    p_stat.add_argument("statute_action", choices=["list", "register", "repeal"])
    p_stat.add_argument("id", nargs="?", default="")
    p_stat.add_argument("--repo", default=".")
    p_stat.add_argument("--title", default="")
    p_stat.add_argument("--path", action="append", default=[], help="Module path or glob (repeatable)")
    p_stat.add_argument("--article", action="append", default=[], help="Tier-0 article ID enacted (repeatable)")
    p_stat.add_argument("--contract", default="", help="Black-letter algorithmic/functional contract")
    p_stat.add_argument("--test", action="append", default=[], help="Optional equivalence pytest path (repeatable)")
    p_stat.add_argument("--no-appellate-gate", action="store_true")
    p_stat.add_argument("--all", action="store_true", help="Include repealed statutes when listing")
    p_stat.add_argument("--sovereign", default="human_sovereign")
    p_stat.add_argument("--anchor", action="store_true")
    p_stat.add_argument("--sign", action="store_true")
    p_stat.set_defaults(func=cmd_statute)

    p_waive = sub.add_parser("waive", help="Manage Scoped Sunset Emergency Waivers (Constitutional Derogations)")
    p_waive.add_argument("waive_action", choices=["list", "grant", "revoke"])
    p_waive.add_argument("id", nargs="?", default="")
    p_waive.add_argument("--repo", default=".")
    p_waive.add_argument("--article", default="")
    p_waive.add_argument("--scope", action="append", default=[], help="Explicit file/glob scope (repeatable; blanket '**' forbidden)")
    p_waive.add_argument("--reason", default="")
    p_waive.add_argument("--ttl-days", type=int, default=7, help="Mandatory sunset expiry in days (1-90)")
    p_waive.add_argument("--branch", default="", help="Optional branch lock (e.g. bill/quick-spike)")
    p_waive.add_argument("--allow-merge-to-main", action="store_true", help="Permit merging waived branch into main (blocked by default)")
    p_waive.add_argument("--sovereign", default="human_sovereign")
    p_waive.add_argument("--anchor", action="store_true", help="Sovereign-commit & re-anchor Git tag")
    p_waive.add_argument("--sign", action="store_true")
    p_waive.set_defaults(func=cmd_waive)

    p_crisis = sub.add_parser("crisis-check", help="Pre-authoring Constitutional Crisis conflict detector (Ulysses Halt)")
    p_crisis.add_argument("--repo", default=".")
    p_crisis.add_argument("--task", required=True)
    p_crisis.set_defaults(func=cmd_crisis_check)

    p_amend = sub.add_parser("amend", help="Manage Tier-0 Amendment Proposals")
    p_amend.add_argument("amend_action", choices=["list", "propose", "ratify", "reject"])
    p_amend.add_argument("id", nargs="?", default="")
    p_amend.add_argument("--repo", default=".")
    p_amend.add_argument("--target", default="")
    p_amend.add_argument("--summary", default="")
    p_amend.add_argument("--justification", default="")
    p_amend.add_argument("--sovereign", default="human_sovereign")
    p_amend.add_argument("--anchor", action="store_true", help="On ratify, sovereign-commit & re-anchor Git tag")
    p_amend.add_argument("--sign", action="store_true")
    p_amend.set_defaults(func=cmd_amend)

    p_hooks = sub.add_parser("export-hooks", help="Export Antigravity hooks & AGENTS.md")
    p_hooks.add_argument("--repo", default=".")
    p_hooks.add_argument("--out", default=".")
    p_hooks.set_defaults(func=cmd_export_hooks)

    p_oc = sub.add_parser("export-opencode", help="Export cross-model OpenCode plugin bundle")
    p_oc.add_argument("--target", default=".opencode", help="Destination dir (e.g. ~/.config/opencode or .opencode)")
    p_oc.add_argument("--judge-model", default="google/gemini-4-carbon", help="Model ID for isolated read-only Judge")
    p_oc.add_argument("--legislator-model", default="", help="Optional model ID for Legislator subagent")
    p_oc.set_defaults(func=cmd_export_opencode)

    p_rep = sub.add_parser(
        "replay",
        help="Run built-in replayable constitutional scenarios (e.g. `elements-of-style` with 1918 PD text)",
    )
    p_rep.add_argument("scenario", nargs="?", default="list", help="Scenario name (`elements-of-style`), `list`, or `source`")
    p_rep.add_argument("--out", default="", help="Output directory for the replayed real Git repository")
    p_rep.add_argument("--step", action="store_true", help="Interactive act-by-act replay with live Supreme Court ruling")
    p_rep.add_argument("--lang", default=DEFAULT_LANGUAGE, help="Output language (`en`, `zh`, ...)")
    p_rep.add_argument("--opinion-mode", choices=["concise", "opinion"], default=DEFAULT_OPINION_MODE)
    p_rep.add_argument("--backend", choices=["replay", "gemini"], default="replay")
    p_rep.add_argument("--search", default="", help="When scenario='source', search verbatim text in Strunk 1918")
    p_rep.add_argument("--open-courtroom", action="store_true", help="Launch browser Courtroom Dashboard on the replayed repo")
    p_rep.add_argument("--port", type=int, default=8765)
    p_rep.set_defaults(func=cmd_replay)

    p_web = sub.add_parser("courtroom", help="Launch standalone browser Courtroom Dashboard")
    p_web.add_argument("--repo", default="", help="Target repository path (or __preview__ for Showcase)")
    p_web.add_argument("--host", default="127.0.0.1")
    p_web.add_argument("--port", type=int, default=8765)
    p_web.set_defaults(func=cmd_courtroom)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
