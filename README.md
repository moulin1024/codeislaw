# Code is Law (`codeislaw`)

> **Code is Law, Revisited** — Constitutional Governance, Dual-Tier Judicial Review, Living Case Law, and an Interactive **Courtroom Dashboard** for Agentic Coding (Antigravity Plugin + OpenCode Cross-Model Plugin + Standalone CLI).

`codeislaw` treats autonomous software repositories as **constitutional legal orders** grounded in Kelsen's *Hierarchy of Norms*, H.L.A. Hart's *Secondary Rules & Open Texture*, and Lon Fuller's *Internal Morality of Law*. It works identically for **Greenfield** projects (Constitutional TDD) and **Brownfield** legacy refactorings (e.g., porting scientific computing legacy codes to JAX/Python).

## Architecture at a Glance

| Layer | Role | Implementation |
| :--- | :--- | :--- |
| **Tier 0 · Sovereign Constitution** | Immutable human-ratified invariants | `.codeislaw/constitution.yaml` + SHA-256 seal (`.codeislaw/constitution.sha256`) + **immutable Git tag anchor (`codeislaw/const/vX.Y.Z`)** |
| **Tier 1 · Functional Statutes** | Core enacted algorithm/domain modules | `.codeislaw/statutes/STAT-XXX.yaml` — binds Tier-2 optimizations; any edit touching a Tier-1 module **auto-escalates from L1 Magistrate to L2 Appellate Court** |
| **Rule of Change · Amendment Gate** | Blocks unauthorized Tier-0 & test tampering | Tool-boundary interceptor (`PreToolUse` in Antigravity, `tool.execute.before` in OpenCode) + **3-stage `.githooks/` (`pre-commit`, `commit-msg`, `pre-push`)** |
| **Git Constitutional Ledger** | Branch separation & immutable court docket | Isolated `bill/<name>` branches + `.codeislaw-worktrees/`, Constitutional Git Trailers, and **`refs/notes/codeislaw` Judicial Docket** |
| **4-Tier Judicial Hierarchy** | Real-world speed + rigor triage | **L0 Formal** (0 LLM, ~50 ms) → **L1 Magistrate** (`gemini-decision-1` 0 output tokens / single-turn pre-packed `flash` Judge) → **L2 Appellate** (`pro` / `gemini-4-carbon` only on appeal/penumbra/`opinion`) → **L3 Supreme Court** (Human Sovereign *certiorari* → `PREC-XXX` Case Law pushing future cases down to L1/L0) |
| **Living Case Law** | Resolves Open Texture without re-escalation | Human Supreme Court rulings compiled into `.codeislaw/precedents/PREC-XXX.yaml` with automatic Tier-0 re-sealing |
| **Courtroom Dashboard** | Interactive Legal Topography (`法律地貌`) | Native Antigravity MCP App (`aux_pane` + full-page sidebar) AND standalone browser server (`codeislaw courtroom`) |

## Installation

```bash
git clone git@github.com:moulin1024/codeislaw.git
cd codeislaw
pip install -e .
```

## Quickstart

### 1. Day 0 — Free-Form Constitutional Convention (Ends Only on `RATIFY`)

```bash
# Free-form convention powered by Gemini (stays open until you type RATIFY)
codeislaw convene --repo /path/to/project --lang zh --opinion-mode concise --goal "Port legacy Fortran solver to JAX"

# Or bootstrap 5-layer Constitutional Infra directly (Unified US Black-Letter Structure + any language)
codeislaw init /path/to/project --lang zh --opinion-mode concise --sovereign moulin1024
codeislaw init /path/to/project --from-yaml constitution.yaml --transcript transcript.json --sovereign moulin1024

# Inspect unified US legal drafting grammar, language modal mappings & concise/opinion modes
codeislaw style list
codeislaw style show --lang zh --opinion-mode concise
codeislaw style show --lang zh --opinion-mode opinion

# Bootstrap BOTH Antigravity (.agents/) and OpenCode (.opencode/) together
codeislaw init /path/to/project --with-opencode --judge-model google/gemini-4-carbon
```

### 2. Day 1..N — Git Constitutional Ledger (Anchors, Bills & Judicial Docket)

```bash
# Anchor ratified Tier-0 Constitution into an immutable Git tag (defeats forged local seals)
codeislaw anchor --repo /path/to/project --commit --sovereign moulin1024   # add --sign for GPG/SSH

# Open an isolated legislative branch & worktree (`bill/<name>`) for autonomous coding
codeislaw bill start add-core-kernel --repo /path/to/project
codeislaw bill list --repo /path/to/project

# Verify seal (local SHA-256 + immutable Git tag tree) & Formal / Judicial Courts
codeislaw verify-seal --repo /path/to/project
codeislaw review --repo /path/to/project --formal-only         # L0: Zero-LLM Seal + AST + contracts (~50ms)
codeislaw review --repo /path/to/project --backend gemini --tier auto            # L1 Magistrate -> L2 Appellate triage
codeislaw review --repo /path/to/project --backend gemini --tier appellate --opinion-mode opinion  # Full SCOTUS Opinion
codeislaw prepare-judge --repo /path/to/project --base main --tier magistrate    # Single-turn pre-packed packet for flash Judge
codeislaw audit --repo /path/to/project                        # Lon Fuller Internal Morality audit

# Ratify a passing bill into main with Constitutional Trailers + `refs/notes/codeislaw` docket note
codeislaw bill ratify add-core-kernel --repo /path/to/project --judge-model gemini-4-carbon

# Inspect commit-attached Judicial Docket (`refs/notes/codeislaw`) & tag anchor health
codeislaw docket --repo /path/to/project
```

### 3. Human Supreme Court Precedents & Formal Amendments

```bash
# Compile a binding precedent for an Open-Texture edge case (auto re-seals Tier 0)
codeislaw rule --repo /path/to/project \
  --article ART-3 \
  --holding ALLOW_WITH_CONDITION \
  --case "Deliberate Rule 10 passive voice foregrounding Grassmann's treatise" \
  --principle "Permitted when the grammatical patient must stand as the thematic subject."

# Register a core scientific/functional module as a Tier-1 Statute (edits auto-escalate to L2 Appellate)
codeislaw statute register --repo /path/to/project \
  --title "Core Numerical Integrator" \
  --path src/core/integrator.py \
  --article ART-1 --article ART-2 \
  --contract "Preserves second-order conservative updates in float64; shall not substitute lower-order schemes." --anchor
codeislaw statute list --repo /path/to/project

# Formal Tier-0 amendment workflow
codeislaw amend list --repo /path/to/project
codeislaw amend ratify AMEND-001 --repo /path/to/project --sovereign moulin1024 --anchor

# Constitutional Crisis Halt & Scoped Sunset Emergency Waivers (Derogations)
codeislaw crisis-check --repo /path/to/project --task "Use float32 and nan_to_num for quick prototype"
codeislaw waive grant --repo /path/to/project --article ART-4 --scope experiments/proto.py --ttl-days 7 --reason "Temporary spike" --anchor
codeislaw waive list --repo /path/to/project
codeislaw waive revoke WAIVE-001 --repo /path/to/project --anchor
```

### 4. Interactive Courtroom Dashboard (Legal Topography)

* **Browser (OpenCode / Lecture Projector)**:
  ```bash
  codeislaw courtroom --repo /path/to/project --port 8765
  # Or inspect the interactive Elements of Style (1918) Showcase:
  codeislaw courtroom --repo __preview__ --port 8765
  ```
* **Antigravity Native Plugin**: Installs under `~/.gemini/config/plugins/codeislaw/` with `SessionStart`, `PreToolUse`, `Stop` hooks, `codeislaw-judge` / `codeislaw-legislator` subagents, `codeislaw` skill, and the native **Courtroom** MCP App.

### 5. Cross-Model OpenCode Plugin (CLI & Desktop)

```bash
# Project-scoped (.opencode/ auto-loads in that repo) or global (~/.config/opencode)
codeislaw export-opencode \
  --target /path/to/project/.opencode \
  --judge-model google/gemini-4-carbon \
  --legislator-model anthropic/claude-sonnet-4-5
```

Pre-exported portable OpenCode adapter files live in [`adapters/opencode/`](adapters/opencode/).

### 6. Built-in Replayable Constitutional Example (Strunk 1918 *The Elements of Style*, Public Domain)

`codeislaw` bundles William Strunk Jr.'s complete 1918/1920 public-domain primary text (`strunk_1918_elements_of_style.txt`) and replays all 6 constitutional acts genuinely on a fresh local Git repository (no API key required):

```bash
# List scenarios or inspect verbatim 1918 primary source rules
codeislaw replay list
codeislaw replay source --search "=Possess.="

# Run the full 6-act replay into a real local Git repo (Tag Anchor -> Forged Seal -> L0 -> L2 -> L3 PREC-001 -> L1 Ratify)
codeislaw replay elements-of-style --out ./eos-replay

# Interactive step-by-step courtroom demo (you rule on Act V!) + full SCOTUS opinions + Browser Courtroom
codeislaw replay elements-of-style --step --opinion-mode opinion --open-courtroom
```

## Development & Tests

```bash
# Run full Python, hook, MCP server, OpenCode bridge, and web API test suite
pytest -v

# Rebuild single-file Courtroom Dashboard HTML (optional; prebuilt HTML is bundled)
cd dashboard && npm install && npm run build
```
