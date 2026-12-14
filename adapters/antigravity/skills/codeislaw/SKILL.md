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
     1. Write the ratified constitution YAML and conversation transcript JSON to temporary scratch files (e.g. `/tmp/draft_constitution.yaml` and `/tmp/transcript.json`) — do NOT write `.codeislaw/constitution.yaml` manually first, or the `PreToolUse` Amendment Gate will immediately lock `.codeislaw/**`.
     2. Run `codeislaw init <repo> --from-yaml /tmp/draft_constitution.yaml --transcript /tmp/transcript.json --sovereign <handle>` to atomically archive the transcript, bootstrap all 5 layers, and seal `.codeislaw/constitution.sha256`.
     3. If the workspace is a Git repo, anchor the ratified constitution into an immutable Git tag via `codeislaw anchor --repo <repo> --commit --sovereign <handle>`.
     4. Run `codeislaw audit --repo <repo>` and `codeislaw verify-seal --repo <repo>`, then report that the Constitutional Convention is closed and sealed.

---

## Phase 2 — 4-Tier Fast-Path Separation of Powers (Day 1..N)

Never let the same context author subordinate code/prose and judge its own constitutional compliance, **while keeping routine latency near zero-shot** through real-world judicial hierarchy triage:

1. **Author Inline on a `bill/<name>` Worktree (Fast Default)**:
   - Open an isolated branch/worktree via `codeislaw bill start <name> --repo <repo>` (direct agent commits on `main` are blocked by `.githooks/pre-commit`).
   - Author subordinate code/prose **inline in the main turn** (already protected at 0 ms by `PreToolUse` Amendment Gate + `.githooks/pre-commit`); only spawn `codeislaw-legislator` for large parallel/isolated coding jobs.
   - If Tier-0 truly needs revision, file a formal petition via `codeislaw amend propose` and stop for human approval.
2. **L0 Formal Court (Zero-LLM, Run Once)**:
   - Commit inside the bill worktree (firing `.githooks/pre-commit` + `.githooks/commit-msg` trailers once) or run `codeislaw review --repo <worktree> --formal-only` once. Avoid redundant back-to-back test reruns.
3. **L1 Magistrate Court (Default Fast Path, ~5–15 s)**:
   - Run `codeislaw prepare-judge --repo <worktree> --base main --tier magistrate --task "<task>"` to assemble a self-contained single-turn packet (Tier-0 articles + precedents + raw `git diff`, zero author reasoning).
   - Invoke the strictly read-only **`codeislaw-judge`** subagent in a fresh conversation with **`Model: "flash"`** using that pre-packed prompt (finishes in 1 turn with zero `read_file` ping-pong!).
4. **L2 Appellate Court (On Tier-1 Statute Edit / Appeal / Escalation / Landmark)**:
   - Escalate to `codeislaw-judge` with **`Model: "pro"`** (or `inherit`) and `codeislaw prepare-judge --tier auto` (auto-upgrades to `appellate` whenever a diff touches a registered **Tier-1 Functional Statute** under `.codeislaw/statutes/`), OR when L1 flags `ESCALATE_OPEN_TEXTURE`, high-risk diffs, contested rejections, or `--opinion-mode opinion`.
   - Enacting bills touching Tier-1 Statutes requires `--court-tier l2_appellate` on `codeislaw bill ratify`.
5. **L3 Supreme Court & Enactment**:
   - `RATIFY`: enact into `main` via `codeislaw bill ratify <name> --repo <repo> --court-tier <l1_magistrate|l2_appellate> --judge-model <model>` (merges `--no-ff` with Constitutional Trailers and `refs/notes/codeislaw` note).
   - `REJECT_SUBSTANTIVE`: fix inline in the worktree and re-verify via L1 Magistrate.
   - `ESCALATE_OPEN_TEXTURE` (confirmed by L2): pause and present the Judge's single-sentence `Whether ...` question to the Human Sovereign (L3), then compile Case Law via `codeislaw rule` so future cases drop back down to L1/L0.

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
- **Constitutional Crisis Halt & Scoped Sunset Waivers**:
  If a user request directly conflicts with a ratified Tier-0 article, halt BEFORE editing (`codeislaw crisis-check --repo <repo> --task "..."`), cite the conflicting article, and ask the Human Sovereign to choose: (1) Uphold Constitution, (2) Scoped Sunset Waiver (sealed in Tier 0, blocks `main` merge by default), (3) Formal Amendment, or (4) Re-convene.
  ```bash
  codeislaw waive grant --repo <repo> --article <ART-ID> --scope <path> --ttl-days 7 --reason "<why>" --anchor
  codeislaw waive revoke <WAIVE-ID> --repo <repo> --anchor
  ```
- **Inspect Git Constitutional Docket**:
  ```bash
  codeislaw docket --repo <repo>
  ```
