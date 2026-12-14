---
name: codeislaw
description: Operate Code is Law constitutional governance natively in Antigravity — free-form Constitutional Convention sessions (ended only when the user replies RATIFY), 5-layer infra bootstrapping, SHA-256 Tier-0 sealing, Formal Court verification, context-isolated read-only Constitutional Judge review, and Case Law precedent compilation.
---

# Code is Law (`codeislaw`) Governance Playbook

Requires `codeislaw` installed (`pip install -e .` from the `codeislaw` repository).

---

## Phase 1 — Free-Form Constitutional Convention (Day 0)

When initializing a repository that does not yet have `.codeislaw/constitution.yaml`:

1. **Silent Inspection & Brief Opening (2–3 lines max)**:
   - Silently inspect the workspace read-only (note whether it is empty or has existing code/files; do **not** print a verbose archaeology dump or stage outline).
   - Open in the user's language with a short, plain-language note explaining the session's purpose and exit trigger:
     - State what workspace we are governing and that this is a **free-form Constitutional Convention** to discuss the project's hard rules and boundaries.
     - Clearly state: **the session stays open for free discussion until you reply `RATIFY`**, at which point the constitution is finalized, bootstrapped, and sealed.
     - End with **one short opening question** (e.g., *"What are we building, or what core rules do you already have in mind?"*).
2. **Completely Free-Form Conversation (Style Rules)**:
   - **No rigid stages, no turn counters, no jargon dumps** (avoid lecturing about Kelsen/Hart/Stufenbau/Penumbra unless the user brings them up).
   - **Keep replies concise and breathable** (typically 2–5 short lines per turn, at most 1 follow-up question unless the user asks for a full draft or list).
   - Follow the user's lead freely: brainstorm invariants, stress-test potential coding-agent loopholes (*"What if an agent passes the test via X?"*), distinguish hard rules vs. flexible implementation choices, or show the evolving draft whenever asked.
   - Internally ensure every agreed article has a crisp `statement`, `rationale`, `violation_criteria`, `compliance_criteria`, and deterministic `formal_rules` where applicable (targeting 3–7 lean articles).
   - **Unified US Legal Drafting + Any-Language Localization (Formal Artifacts Only)**: Set `language` (e.g. `zh`, `en`, `ja`, `de`, `fr`) and `opinion_mode` (`concise` default Holding-First IRAC, or `opinion` for 5-part SCOTUS Opinion of the Court) in `.codeislaw/constitution.yaml` (inspect via `codeislaw style show --lang <tag> --opinion-mode <mode>`). Keep interactive discussion natural, while drafting final Tier-0 articles in US Black-Letter structure (Rule / Prohibition / Proviso) localized idiomatically into `language` with strict statutory modals (`en`: `shall`/`shall not`/`must`; `zh`: `应当`/`不得`/`必须`/`但书`) and zero courtroom cosplay.
3. **Terminate ONLY on Explicit `RATIFY`**:
   - Never finalize or write `.codeislaw/constitution.yaml` before the user explicitly replies **`RATIFY`**.
   - If the user replies `RATIFY` before seeing a final draft, present the concise draft first and ask them to confirm `RATIFY` once; if they have already seen/agreed on the draft and type `RATIFY`, immediately:
     1. Write the ratified constitution YAML and archive the conversation to `.codeislaw/convention_transcript.json`.
     2. Run `codeislaw init <repo> --from-yaml <draft.yaml> --sovereign <handle>` to bootstrap all 5 layers (`.codeislaw/`, `tests/contract/`, 3-stage `.githooks/{pre-commit,commit-msg,pre-push}`, `.github/CODEOWNERS` + CI, `.agents/hooks.json`, `AGENTS.md`) and lock `.codeislaw/constitution.sha256`.
     3. If the workspace is a Git repo, anchor the ratified constitution into an immutable Git tag via `codeislaw anchor --repo <repo> --commit --sovereign <handle>`.
     4. Run `codeislaw audit --repo <repo>` and `codeislaw verify-seal --repo <repo>`, then report that the Constitutional Convention is closed and sealed.

---

## Phase 2 — Separation of Powers Development Loop (Day 1..N)

Never let the same agent context author subordinate code and judge its own constitutional compliance:

1. **Legislate on an Isolated Bill Branch (`codeislaw-legislator` subagent)**:
   - In Git repos, isolate subordinate coding on a legislative branch/worktree via `codeislaw bill start <name> --repo <repo>` (direct agent commits on `main` are blocked by `.githooks/pre-commit`).
   - Delegate implementation and Tier-1/Tier-2 unit tests to `codeislaw-legislator`.
   - Protected Tier-0 files (`.codeislaw/**`, `tests/contract/**`) and verification suppressions (`# noqa`, `# type: ignore`, `@pytest.mark.skip`) are blocked by the `PreToolUse` Amendment Gate hook and `.githooks/pre-commit`.
   - If Tier-0 truly needs revision, file a formal petition via `codeislaw amend propose` and stop for human approval.
2. **Tier 2a Formal Court (Deterministic, Zero-LLM)**:
   - Run `codeislaw verify-seal --repo <repo>` (verifies both `.codeislaw/constitution.sha256` and immutable `codeislaw/const/*` Git tag tree) and `codeislaw review --repo <repo> --formal-only`.
   - Any seal breach, AST violation, forbidden pattern, suppression token, or failing contract test returns immediately to `codeislaw-legislator`.
3. **Tier 2b Substantive Judicial Court (`codeislaw-judge` subagent — Strict Isolation)**:
   - Invoke the strictly read-only **`codeislaw-judge`** subagent in a **fresh conversation** (never forward the Legislator's reasoning trace or justifications).
   - Provide ONLY: the repository path, the task statement, and the raw `git diff`.
   - Act on the Judge's verdict:
     - `RATIFY`: enact the bill into `main` via `codeislaw bill ratify <name> --repo <repo> --judge-model <model>` (merges `--no-ff` with Constitutional Trailers and attaches a `refs/notes/codeislaw` docket note), or record verdict on the commit via `codeislaw record-verdict`.
     - `REJECT_SUBSTANTIVE`: return remediation to `codeislaw-legislator`, re-run Formal Court, and re-adjudicate.
     - `ESCALATE_OPEN_TEXTURE`: pause and present the Judge's single-sentence ruling question to the user.

---

## Phase 3 — Case Law Precedents & Formal Amendments

- **Compile Human Supreme Court Ruling** (add `--anchor` to commit & mint a new `codeislaw/const/*` Git tag):
  ```bash
  codeislaw rule --repo <repo> --article <ART-ID> --holding <HOLDING> \
    --case "<case summary>" --principle "<binding ruling principle>" --anchor
  ```
- **Formal Amendment Ratification** (only after explicit human approval):
  ```bash
  codeislaw amend ratify <AMEND-ID> --repo <repo> --sovereign <handle> --anchor
  ```
- **Inspect Git Constitutional Docket**:
  ```bash
  codeislaw docket --repo <repo>
  ```
