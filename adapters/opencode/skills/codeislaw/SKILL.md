---
name: codeislaw
description: Operate Code is Law constitutional governance in OpenCode across heterogeneous LLM providers — free-form Constitutional Convention sessions (ended only when the user replies RATIFY), 5-layer infra scaffolding, SHA-256 Tier-0 sealing, Formal Court verification, cross-model isolated Judge review (`@codeislaw-judge`), and Case Law precedent compilation.
---

# Code is Law (`codeislaw`) — OpenCode Cross-Model Governance Playbook

## 1. Day 0 — Free-Form Constitutional Convention
1. Silently inspect the workspace read-only (no verbose report dump).
2. Open with 2–3 brief lines stating the session's purpose: we are freely discussing this project's non-negotiable rules and boundaries, and **the session remains open until the user explicitly replies `RATIFY`**.
3. Keep the dialogue completely free-form, concise (2–5 short lines per turn), and jargon-free — follow the user's lead, surface potential coding-agent loopholes naturally, and show the draft constitution whenever requested.
4. **Only when the user replies `RATIFY`**: set `language` (matching the user's language, e.g. `zh`, `en`, `ja`, `de`, `fr`) and `opinion_mode` (`concise` default IRAC, or `opinion` for full SCOTUS-style opinions) using unified US Black-Letter structure (Rule / Prohibition / Proviso, zero cosplay), archive `.codeislaw/convention_transcript.json`, write `.codeislaw/constitution.yaml`, run `codeislaw init . --from-yaml <draft.yaml>`, and anchor the Git tag via `codeislaw anchor --repo . --commit`.

## 2. Day 1..N — Cross-Model Separation of Powers Loop
1. Open an isolated legislative branch via `codeislaw bill start <name>` and implement subordinate code (primary session or `@codeislaw-legislator`). The `codeislaw.ts` plugin and 3-stage `.githooks/` enforce the Amendment Gate and Formal Court.
2. Run `codeislaw_verify_seal` (checks both `.codeislaw/constitution.sha256` and immutable `codeislaw/const/*` Git tags) and `codeislaw_formal_review`.
3. Summon the context-isolated, strictly read-only cross-model judge **`@codeislaw-judge`** on the raw `git diff`.
4. On `RATIFY`, enact via `codeislaw bill ratify <name>` (merges into `main` with Constitutional Trailers + `refs/notes/codeislaw` docket note). On `REJECT_SUBSTANTIVE`, remediate and re-verify; on `ESCALATE_OPEN_TEXTURE`, ask the Human Sovereign and compile Case Law via `codeislaw_rule`. Inspect commit verdicts anytime with `codeislaw docket`.

## 3. Visual Legal Topography Dashboard (Browser)
```bash
codeislaw courtroom --repo . --port 8765
```
