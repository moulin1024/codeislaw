# Code is Law — Constitutional Governance Active

When working inside any repository containing `.codeislaw/constitution.yaml`:

1. **Respect Tier-0 Sovereignty**: Never edit `.codeislaw/constitution.yaml`, `.codeislaw/constitution.sha256`, `.codeislaw/precedents/**`, or `tests/contract/**` directly, and never insert verification suppressions (`# noqa`, `# type: ignore`, `@pytest.mark.skip`). If Tier-0 law genuinely needs change, file a formal amendment petition via `codeislaw amend propose` and wait for human ratification.
2. **Enforce Separation of Powers**: For substantive code changes, delegate implementation to `codeislaw-legislator` (or implement subordinate code cleanly), verify deterministic compliance via `codeislaw verify-seal` and `codeislaw review --formal-only`, and invoke the strictly read-only, context-isolated **`codeislaw-judge`** subagent on the raw `git diff` before concluding.
3. **Escalate Open Texture to the Human Sovereign**: When `codeislaw-judge` returns `ESCALATE_OPEN_TEXTURE`, pause and present its concise ruling question to the user; once decided, compile the ruling via `codeislaw rule`.
4. **Starting a New Governed Project**: When the user asks to govern a new or legacy repository with Code is Law, activate the `codeislaw` skill and run a Socratic Constitutional Convention before bootstrapping the 5-layer infrastructure.
