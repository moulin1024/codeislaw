import type { Plugin } from "@opencode-ai/plugin"
import { tool } from "@opencode-ai/plugin"
import { execFileSync } from "node:child_process"

const PYTHON_BIN = process.env.CODEISLAW_PYTHON || "python3"
const CODEISLAW_SRC = process.env.CODEISLAW_SRC || ""

function bridgeEnv(): NodeJS.ProcessEnv {
  if (!CODEISLAW_SRC) return process.env
  const prev = process.env.PYTHONPATH
  return {
    ...process.env,
    PYTHONPATH: prev ? `${CODEISLAW_SRC}:${prev}` : CODEISLAW_SRC,
  }
}

function runBridge(action: "pre" | "post" | "status", directory: string, stdinJson?: string): string {
  return execFileSync(
    PYTHON_BIN,
    ["-m", "codeislaw.opencode_bridge", action, directory],
    {
      input: stdinJson,
      encoding: "utf-8",
      env: bridgeEnv(),
      timeout: 15000,
    },
  )
}

function runCli(args: string[], directory: string): string {
  try {
    return execFileSync(PYTHON_BIN, ["-m", "codeislaw.cli", ...args], {
      cwd: directory,
      encoding: "utf-8",
      env: bridgeEnv(),
      timeout: 60000,
    })
  } catch (err: unknown) {
    const e = err as { stdout?: string; stderr?: string; message?: string }
    return [e.stdout, e.stderr, e.message].filter(Boolean).join("\n")
  }
}

/**
 * Code is Law — Cross-Model Constitutional Governance Plugin for OpenCode.
 *
 * Enforces:
 *   1. `tool.execute.before`: Hart's Rule of Change (Amendment Gate blocking Tier-0 tampering & suppressions)
 *   2. `tool.execute.after`: Tier 2a Deterministic Formal Court (SHA-256 seal + AST boundary checks)
 *   3. Custom tools: `codeislaw_verify_seal`, `codeislaw_formal_review`, `codeislaw_rule`, `codeislaw_amend_propose`
 *
 * Pair with `agents/codeislaw-judge.md` pinned to an independent model family for
 * true Cross-Model Separation of Powers!
 */
export const CodeIsLawPlugin: Plugin = async ({ directory }) => {
  const WORKDIR = directory || process.cwd()

  return {
    "tool.execute.before": async (input, output) => {
      const name = String(input.tool || "").toLowerCase()
      if (!["write", "edit", "patch", "multiedit", "bash", "shell"].includes(name)) {
        return
      }
      const raw = runBridge(
        "pre",
        WORKDIR,
        JSON.stringify({ tool: name, args: output.args ?? {} }),
      )
      const parsed = JSON.parse(raw) as { decision?: string; reason?: string }
      if (parsed.decision === "deny") {
        throw new Error(parsed.reason || "Blocked by Code is Law Amendment Gate.")
      }
    },

    "tool.execute.after": async (input, output) => {
      const name = String(input.tool || "").toLowerCase()
      if (!["write", "edit", "patch", "multiedit"].includes(name)) {
        return
      }
      const report = runBridge("post", WORKDIR).trim()
      if (report) {
        output.output = `${output.output ?? ""}\n\n[CODE IS LAW FORMAL COURT]\n${report}`
      }
    },

    tool: {
      codeislaw_verify_seal: tool({
        description: "Verify SHA-256 cryptographic integrity of Tier-0 Constitution and locked contract tests.",
        args: {},
        async execute() {
          return runCli(["verify-seal", "--repo", WORKDIR], WORKDIR)
        },
      }),

      codeislaw_formal_review: tool({
        description: "Run Tier 2a Deterministic Formal Court (SHA-256 Seal + AST rules + locked contract pytest).",
        args: {
          skip_tests: tool.schema.boolean().optional().describe("Skip pytest for fast static-only check"),
        },
        async execute(args) {
          const cliArgs = ["review", "--repo", WORKDIR, "--formal-only"]
          if (args.skip_tests) cliArgs.push("--skip-tests")
          return runCli(cliArgs, WORKDIR)
        },
      }),

      codeislaw_amend_propose: tool({
        description: "File a formal Tier-0 Amendment Proposal for Human Sovereign ratification (never edit Tier-0 directly).",
        args: {
          target: tool.schema.string().describe("Protected Tier-0 relative file path"),
          summary: tool.schema.string().describe("Concise summary of proposed amendment"),
          justification: tool.schema.string().describe("Technical/scientific justification"),
        },
        async execute(args) {
          return runCli(
            [
              "amend",
              "propose",
              "--repo",
              WORKDIR,
              "--target",
              args.target,
              "--summary",
              args.summary,
              "--justification",
              args.justification,
            ],
            WORKDIR,
          )
        },
      }),

      codeislaw_rule: tool({
        description: "Compile a Human Supreme Court ruling into .codeislaw/precedents/PREC-XXX.yaml and re-seal Tier 0.",
        args: {
          article: tool.schema.string().describe("Constitutional article ID, e.g. ART-2"),
          holding: tool.schema.enum(["ALLOW", "ALLOW_WITH_CONDITION", "DENY"]),
          case_summary: tool.schema.string().describe("Brief case summary"),
          principle: tool.schema.string().describe("Binding ruling principle"),
        },
        async execute(args) {
          return runCli(
            [
              "rule",
              "--repo",
              WORKDIR,
              "--article",
              args.article,
              "--holding",
              args.holding,
              "--case",
              args.case_summary,
              "--principle",
              args.principle,
            ],
            WORKDIR,
          )
        },
      }),
    },
  }
}

export default CodeIsLawPlugin
