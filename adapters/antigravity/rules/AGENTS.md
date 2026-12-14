# Code is Law — Constitutional Governance Active

When working inside any repository containing `.codeislaw/constitution.yaml`:

1. **Respect Tier-0 Sovereignty**: Never edit `.codeislaw/constitution.yaml`, `.codeislaw/constitution.sha256`, `.codeislaw/precedents/**`, or `tests/contract/**` directly, and never insert verification suppressions (`# noqa`, `# type: ignore`, `@pytest.mark.skip`). If Tier-0 law genuinely needs change, file a formal amendment petition via `codeislaw amend propose` and wait for human ratification.
2. **4-Tier Fast-Path Separation of Powers (Speed + Rigor)**:
   - **Author Inline by Default**: Implement subordinate code/prose directly in the main turn on a `bill/<name>` branch/worktree (already guarded in 0 ms by `PreToolUse` Amendment Gate); reserve `codeislaw-legislator` for large parallel/isolated work.
   - **L0 Formal Court (Once)**: Run `codeislaw verify-seal` and `codeislaw review --formal-only` once (no redundant triple runs).
   - **L1 Magistrate Judge (Default Fast Path, ~5–15 s)**: Pre-pack Tier-0 articles, precedents, and the raw `git diff` via `codeislaw prepare-judge --tier magistrate` and invoke the context-isolated, strictly read-only **`codeislaw-judge`** subagent on **`Model: "flash"`** for a single-turn audit (zero `read_file` ping-pong, never forwarding author reasoning).
   - **L2 Appellate Judge (On Escalation / Appeal / Landmark Only)**: Escalate to `codeislaw-judge` on **`Model: "pro"`** (or `inherit`) with `--tier appellate` ONLY when L1 flags `ESCALATE_OPEN_TEXTURE`, high-risk/multi-module changes, contested rejections, or `--opinion-mode opinion`.
3. **L3 Supreme Court (*Certiorari* to Human Sovereign)**: When the Judge confirms `ESCALATE_OPEN_TEXTURE`, pause and present its single-sentence `Whether ...` ruling question to the user; once decided, compile the ruling via `codeislaw rule` so future cases drop back down to L1/L0.
4. **Starting a New Governed Project**: When the user asks to govern a new or legacy repository with Code is Law, activate the `codeislaw` skill and run a free-form Constitutional Convention (ending only on `RATIFY`), then pass the draft YAML and `--transcript` to `codeislaw init` atomically before sealing.
