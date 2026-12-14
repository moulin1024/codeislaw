---
name: codeislaw
description: Operate Code is Law constitutional governance in OpenCode across heterogeneous LLM providers — free-form Constitutional Convention sessions (ended only when the user replies RATIFY), 5-layer infra scaffolding, SHA-256 Tier-0 sealing, Formal Court verification, cross-model isolated Judge review (`@codeislaw-judge`), and Case Law precedent compilation.
---

# Code is Law (`codeislaw`) — OpenCode Cross-Model Governance Playbook

## 1. Day 0 — Free-Form Constitutional Convention
1. Silently inspect the workspace read-only (no verbose report dump).
2. Open with 2–3 brief lines stating the session's purpose: we are freely discussing this project's non-negotiable rules and boundaries, and **the session remains open until the user explicitly replies `RATIFY`**.
3. Keep the dialogue completely free-form, concise (2–5 short lines per turn), and jargon-free — follow the user's lead, surface potential coding-agent loopholes naturally, and show the draft constitution whenever requested.
4. **Only when the user replies `RATIFY`**: set `language` and `opinion_mode` (`concise` default IRAC, or `opinion` for full SCOTUS-style opinions) using unified US Black-Letter structure, write the draft YAML and transcript JSON to `/tmp/`, run `codeislaw init . --from-yaml /tmp/draft.yaml --transcript /tmp/transcript.json`, and anchor via `codeislaw anchor --repo . --commit`.

## 2. Day 1..N — 4-Tier Fast-Path Cross-Model Separation of Powers
1. **Author Inline on `bill/<name>`**: Open `codeislaw bill start <name>` and edit subordinate code directly in the primary session (already guarded at 0 ms by `codeislaw.ts` `tool.execute.before` and `.githooks/pre-commit`); reserve `@codeislaw-legislator` for large parallel jobs.
2. **L0 Formal Court (Once)**: Run `codeislaw_verify_seal` + `codeislaw_formal_review` (or commit once through `.githooks/pre-commit`).
3. **L1 Magistrate (Default Fast Path) vs. L2 Appellate (Tier-1 Statute / Escalation)**: Generate a single-turn pre-packed brief via `codeislaw prepare-judge --base main --tier auto` (automatically escalates to L2 Appellate if the diff touches any Tier-1 Functional Statute in `.codeislaw/statutes/`) and summon context-isolated **`@codeislaw-judge`**. Also escalate on `ESCALATE_OPEN_TEXTURE`, high-risk changes, or `--opinion-mode opinion`.
4. **L3 Supreme Court & Enactment**: On `RATIFY`, enact via `codeislaw bill ratify <name> --court-tier <l1_magistrate|l2_appellate>`. On `REJECT_SUBSTANTIVE`, fix inline and re-verify; on confirmed `ESCALATE_OPEN_TEXTURE`, present the `Whether ...` issue to the Human Sovereign and compile Case Law via `codeislaw_rule` so future cases drop back to L1/L0.
5. **Constitutional Crisis Halt**: If a user request directly conflicts with a Tier-0 article, halt BEFORE editing, cite the conflicting article, and present the 4 explicit options: (1) Uphold Constitution, (2) Scoped Sunset Waiver (`codeislaw waive grant`, blocks `main` merge by default), (3) Formal Amendment (`codeislaw amend`), or (4) Re-convene.

## 3. Visual Legal Topography Dashboard (Browser)
```bash
codeislaw courtroom --repo . --port 8765
```
