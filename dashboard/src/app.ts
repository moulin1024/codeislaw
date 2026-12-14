import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";
import { z } from "zod";

interface FormalRule {
  kind: string;
  description: string;
  source_glob: string;
  forbidden_import_prefixes?: string[];
  forbidden_regex?: string | null;
}

interface ArticleData {
  id: string;
  title: string;
  statement: string;
  rationale: string;
  violation_criteria: string;
  compliance_criteria: string;
  formal_rules: FormalRule[];
  zone: "CORE_COMPLIANT" | "CORE_VIOLATION" | "PENUMBRA_UNCERTAIN";
  violation_probability: number;
  confidence: number;
  precedent_ids: string[];
  formal_finding_count: number;
}

interface PrecedentData {
  id: string;
  article_id: string;
  case_summary: string;
  holding: "ALLOW" | "ALLOW_WITH_CONDITION" | "DENY";
  ruling_principle: string;
  created_at: string;
  decided_by: string;
}

interface AmendmentData {
  id: string;
  target_path: string;
  proposed_change_summary: string;
  justification: string;
  status: string;
  created_at: string;
}

interface FindingData {
  article_id: string;
  rule_kind: string;
  file_path: string;
  line: number | null;
  message: string;
}

interface StatuteData {
  id: string;
  title: string;
  module_paths: string[];
  enacts_articles: string[];
  normative_contract: string;
  verification_tests: string[];
  require_appellate_on_edit: boolean;
  enacted_by: string;
  status: string;
}

interface ModuleNode {
  path: string;
  tier: "tier_1_contract" | "tier_1_statute" | "tier_2_regulation";
  statute_id?: string | null;
  status: "ok" | "violation" | "modified";
  violated_articles: string[];
  sealed?: boolean;
}

interface TranscriptTurn {
  stage: string;
  speaker: string;
  content: string;
  timestamp?: string;
}

interface GitDocketCommit {
  sha: string;
  short_sha: string;
  author: string;
  date: string;
  subject: string;
  docket: {
    verdict: string;
    constitution_version: string;
    constitution_tag: string;
    seal_digest: string;
    formal_passed: boolean;
    git_anchor_valid: boolean;
    judge_model: string;
    cited_articles: string[];
    precedents_applied: string[];
    evasion_detected: boolean;
    summary: string;
  } | null;
}

interface GitLedgerData {
  is_git_repo: boolean;
  current_branch: string;
  latest_const_tag: string;
  anchor: {
    git_repo: boolean;
    tag_found: boolean;
    tag_name: string;
    valid: boolean;
    signature_verified?: boolean | null;
    message: string;
  };
  active_bills: Array<{
    name: string;
    branch: string;
    worktree_path: string | null;
    head_sha: string;
  }>;
  docket: GitDocketCommit[];
}

interface LandscapePayload {
  is_preview: boolean;
  has_constitution: boolean;
  constitution_file_path: string;
  repo_path: string;
  repo_label: string;
  discovered_repos: Array<{ path: string; label: string }>;
  constitution: {
    name: string;
    version: string;
    language?: string;
    opinion_mode?: string;
    legal_style_label?: string;
    preamble: string;
    penumbra_confidence_threshold: number;
    violation_probability_threshold: number;
    protected_paths: string[];
  };
  seal: {
    valid: boolean;
    seal_present: boolean;
    root_digest: string;
    sealed_file_count: number;
    modified_files: string[];
    missing_files: string[];
    unexpected_files: string[];
    message: string;
  };
  articles: ArticleData[];
  precedents: PrecedentData[];
  statutes?: StatuteData[];
  amendments: AmendmentData[];
  formal: {
    passed: boolean;
    findings: FindingData[];
    contract_tests_passed: boolean;
    contract_test_output: string;
    duration_ms: number;
    tests_executed: boolean;
  };
  modules: ModuleNode[];
  fuller_warnings: string[];
  transcript: TranscriptTurn[];
  git_diff: string;
  git_ledger?: GitLedgerData;
}

type Selection =
  | { kind: "article"; id: string }
  | { kind: "precedent"; id: string }
  | { kind: "statute"; id: string }
  | { kind: "module"; path: string };

const isStandaloneWeb = (() => {
  try {
    return window.self === window.top;
  } catch {
    return false;
  }
})();

const app = new App({ name: "Code is Law Courtroom", version: "0.1.0" }, {});
let state: LandscapePayload | null = null;
let selection: Selection | null = null;
let canSendMessage = false;

const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

function esc(s: string): string {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg: string, kind: "info" | "ok" | "err" = "info"): void {
  const el = $("toast-bar");
  el.textContent = msg;
  el.className = `toast ${kind === "ok" ? "ok" : kind === "err" ? "err" : ""}`;
  setTimeout(() => {
    if (el.textContent === msg) el.classList.add("hidden");
  }, 4500);
}

async function openFileInHost(relPath: string): Promise<void> {
  if (!state || state.is_preview || !state.repo_path) {
    showToast("File jump is available on live disk repositories.", "info");
    return;
  }
  const full = `${state.repo_path.replace(/\/$/, "")}/${relPath.replace(/^\//, "")}`;
  if (isStandaloneWeb) {
    try {
      await navigator.clipboard?.writeText(full);
      showToast(`Copied file path: ${full}`, "ok");
    } catch {
      showToast(`File path: ${full}`, "info");
    }
    return;
  }
  try {
    await app.request(
      {
        method: "com.google.antigravity/toggle-aux-pane",
        params: { tabType: "fileView", uri: `file://${full}` },
      },
      z.object({ isError: z.boolean().optional() }).passthrough(),
    );
  } catch {
    showToast(`File path: ${full}`, "info");
  }
}

function zoneColor(zone: ArticleData["zone"]): string {
  if (zone === "CORE_VIOLATION") return "var(--danger)";
  if (zone === "PENUMBRA_UNCERTAIN") return "var(--warn)";
  return "var(--ok)";
}

function zoneChipClass(zone: ArticleData["zone"]): string {
  if (zone === "CORE_VIOLATION") return "chip-danger";
  if (zone === "PENUMBRA_UNCERTAIN") return "chip-warn";
  return "chip-ok";
}

function holdingChipClass(holding: PrecedentData["holding"]): string {
  if (holding === "DENY") return "chip-danger";
  if (holding === "ALLOW") return "chip-ok";
  return "chip-prec";
}

function renderTopbar(data: LandscapePayload): void {
  $("repo-subtitle").textContent = data.is_preview
    ? `Interactive Showcase · ${data.constitution.name} v${data.constitution.version}`
    : !data.has_constitution
      ? `${data.repo_path || "No active governed workspace"} · 空 (未制定宪法)`
      : `${data.repo_path} · v${data.constitution.version}`;

  const sel = $<HTMLSelectElement>("repo-select");
  sel.innerHTML = "";
  const emptyOpt = document.createElement("option");
  emptyOpt.value = "";
  emptyOpt.textContent =
    data.discovered_repos.length === 0
      ? "Current Workspace (空 · No Constitution)"
      : "Auto-Detect Governed Repo";
  sel.appendChild(emptyOpt);

  const previewOpt = document.createElement("option");
  previewOpt.value = "__preview__";
  previewOpt.textContent = "Showcase: The Elements of Style (1918)";
  sel.appendChild(previewOpt);

  for (const r of data.discovered_repos) {
    const opt = document.createElement("option");
    opt.value = r.path;
    opt.textContent = r.label;
    sel.appendChild(opt);
  }
  sel.value = data.is_preview ? "__preview__" : data.repo_path;
  if (!data.is_preview && data.repo_path && sel.value !== data.repo_path) {
    const customOpt = document.createElement("option");
    customOpt.value = data.repo_path;
    customOpt.textContent = `${data.repo_label}${data.has_constitution ? "" : " (空)"}`;
    sel.appendChild(customOpt);
    sel.value = data.repo_path;
  }

  const sealEl = $("seal-badge");
  if (!data.has_constitution) {
    sealEl.className = "seal-pill seal-neutral";
    sealEl.textContent = "空 · UNCONSTITUTED";
  } else if (data.seal.valid) {
    sealEl.className = "seal-pill seal-ok";
    sealEl.textContent = `🔒 SEAL INTACT · ${data.seal.root_digest.slice(0, 10)}`;
  } else {
    sealEl.className = "seal-pill seal-bad";
    sealEl.textContent = "⚠ SEAL BREACHED · TAMPERING";
  }

  // Prominent Tier-0 Constitution File Anchor Banner
  const banner = $("constitution-banner");
  const chip = $("const-status-chip");
  const pathEl = $("const-file-path");
  const btnOpen = $("btn-open-const-top");
  const btnConvene = $("btn-convene-chat");
  const btnShowcase = $("btn-load-showcase");
  const styleChip = $("style-chip");
  const gitChip = $("git-anchor-chip");

  if (data.has_constitution && data.constitution.legal_style_label) {
    styleChip.textContent = data.constitution.legal_style_label;
    styleChip.className = "chip chip-prec";
  } else {
    styleChip.className = "chip chip-neutral hidden";
  }

  if (data.git_ledger?.is_git_repo) {
    const gl = data.git_ledger;
    const br = gl.current_branch || "detached";
    const tagPart = gl.latest_const_tag ? ` · 🏷 ${gl.latest_const_tag}` : " · untagged";
    gitChip.textContent = `⎇ ${br}${tagPart}`;
    gitChip.className = gl.anchor.tag_found
      ? gl.anchor.valid
        ? "chip chip-ok"
        : "chip chip-danger"
      : "chip chip-neutral";
  } else {
    gitChip.className = "chip chip-neutral hidden";
  }

  if (!data.has_constitution) {
    banner.className = "const-banner const-banner-empty";
    chip.className = "chip chip-warn";
    chip.textContent = "空 · NOT ESTABLISHED (未制定)";
    pathEl.textContent = `${data.constitution_file_path}  (file not created yet)`;
    btnOpen.classList.add("hidden");
    btnShowcase.classList.remove("hidden");
    btnConvene.classList.toggle("hidden", !canSendMessage);
  } else {
    banner.className = "const-banner const-banner-active";
    chip.className = data.is_preview ? "chip chip-prec" : "chip chip-ok";
    chip.textContent = data.is_preview
      ? "SHOWCASE PREVIEW"
      : `ESTABLISHED · v${data.constitution.version} · ${data.articles.length} ARTICLES`;
    pathEl.textContent = data.constitution_file_path;
    btnOpen.classList.toggle("hidden", data.is_preview);
    btnConvene.classList.add("hidden");
    btnShowcase.classList.add("hidden");
  }

  const pendingAmendments = data.amendments.filter(
    (a) => a.status === "PENDING_HUMAN_RATIFICATION",
  ).length;
  const penumbraCount = data.articles.filter((a) => a.zone === "PENUMBRA_UNCERTAIN").length;
  const totalBench = pendingAmendments + penumbraCount;
  const badge = $("bench-count");
  if (totalBench > 0) {
    badge.textContent = String(totalBench);
    badge.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
  }

  // Populate Precedent form article dropdown
  const artSel = $<HTMLSelectElement>("prec-article");
  const prevVal = artSel.value;
  artSel.innerHTML = data.articles
    .map((a) => `<option value="${esc(a.id)}">${esc(a.id)} — ${esc(a.title)}</option>`)
    .join("");
  if (prevVal && data.articles.some((a) => a.id === prevVal)) {
    artSel.value = prevVal;
  }
}

function renderKpis(data: LandscapePayload): void {
  const formalRules = data.articles.reduce((acc, a) => acc + a.formal_rules.length, 0);
  const statutesCount = (data.statutes || []).length;
  const penumbras = data.articles.filter((a) => a.zone === "PENUMBRA_UNCERTAIN").length;
  const violations =
    data.formal.findings.length +
    data.articles.filter((a) => a.zone === "CORE_VIOLATION").length;
  const pendingAmends = data.amendments.filter(
    (a) => a.status === "PENDING_HUMAN_RATIFICATION",
  ).length;

  $("kpi-strip").innerHTML = `
    <div class="kpi">
      <div class="kpi-label">Tier-0 Articles</div>
      <div class="kpi-val">${data.articles.length}</div>
      <div class="kpi-sub">${formalRules} compiled AST/regex rules</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Tier-1 Statutes</div>
      <div class="kpi-val" style="color:#22d3ee">${statutesCount}</div>
      <div class="kpi-sub">Core modules · auto L2 gate</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Case Law Precedents</div>
      <div class="kpi-val" style="color:var(--prec)">${data.precedents.length}</div>
      <div class="kpi-sub">Bound to articles · shrinks Penumbra</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Hart Penumbra Zones</div>
      <div class="kpi-val" style="color:${penumbras > 0 ? "var(--warn)" : "var(--ok)"}">${penumbras}</div>
      <div class="kpi-sub">Threshold τ = ${data.constitution.penumbra_confidence_threshold.toFixed(2)}</div>
    </div>
    <div class="kpi">
      <div class="kpi-label">Active Findings</div>
      <div class="kpi-val" style="color:${violations > 0 ? "var(--danger)" : "var(--ok)"}">${violations}</div>
      <div class="kpi-sub">${pendingAmends} pending amendment petition(s)</div>
    </div>
  `;
}

function renderTopographySvg(data: LandscapePayload): void {
  const W = 860;
  const H = 520;
  const articles = data.articles;
  const precedents = data.precedents;
  const statutes = data.statutes || [];
  const contracts = data.modules.filter((m) => m.tier === "tier_1_contract");
  const subMods = data.modules.filter((m) => m.tier === "tier_2_regulation");

  // Compute Tier-0 article positions across summit ridge (y = 112)
  const artPos = new Map<string, { x: number; y: number }>();
  const artStep = W / Math.max(articles.length + 1, 2);
  articles.forEach((a, idx) => {
    const x = artStep * (idx + 1);
    const arcLift = Math.sin(((idx + 1) / (articles.length + 1)) * Math.PI) * 18;
    artPos.set(a.id, { x, y: 118 - arcLift });
  });

  // Compute Tier-1 Terrace positions (y = 276): Precedents (left), Functional Statutes (center), Locked Contracts (right)
  const precPos = new Map<string, { x: number; y: number }>();
  const statPos = new Map<string, { x: number; y: number }>();
  const contractPos = new Map<string, { x: number; y: number }>();

  const hasStats = statutes.length > 0;
  const precSpan = hasStats ? 235 : Math.max(360, W * 0.54);
  precedents.forEach((p, idx) => {
    const x = (precSpan / (precedents.length + 1)) * (idx + 1) + 18;
    precPos.set(p.id, { x, y: 274 + (idx % 2 === 0 ? -10 : 12) });
  });

  const statStart = hasStats ? (precedents.length > 0 ? 260 : 40) : 0;
  const statSpan = hasStats ? (precedents.length > 0 ? 315 : 535) : 0;
  statutes.forEach((s, idx) => {
    const x = statStart + (statSpan / (statutes.length + 1)) * (idx + 1);
    statPos.set(s.id, { x, y: 276 + (idx % 2 === 0 ? -8 : 10) });
  });

  const rightStart = hasStats ? 590 : precSpan + 36;
  const rightSpan = W - rightStart - 20;
  contracts.forEach((c, idx) => {
    const x = rightStart + (rightSpan / (contracts.length + 1)) * (idx + 1);
    contractPos.set(c.path, { x, y: 276 });
  });

  // Compute Tier-2 subordinate code module positions (y = 432)
  const modPos = new Map<string, { x: number; y: number }>();
  const shownMods = subMods.slice(0, 7);
  const modStep = W / Math.max(shownMods.length + 1, 2);
  shownMods.forEach((m, idx) => {
    modPos.set(m.path, { x: modStep * (idx + 1), y: 432 + (idx % 2 === 0 ? -8 : 10) });
  });

  // Topographical contour elevation lines
  const contours = [
    `<path d="M0,178 Q220,142 430,162 T860,174 L860,0 L0,0 Z" fill="var(--accent)" fill-opacity="0.05"/>`,
    `<path d="M0,180 Q220,144 430,164 T860,176" fill="none" stroke="var(--accent)" stroke-opacity="0.22" stroke-width="1.2" stroke-dasharray="4 4"/>`,
    `<path d="M0,342 Q260,318 470,334 T860,346" fill="none" stroke="var(--prec)" stroke-opacity="0.22" stroke-width="1.2" stroke-dasharray="4 4"/>`,
    `<path d="M0,96 Q215,62 430,78 T860,94" fill="none" stroke="var(--tx-2)" stroke-opacity="0.08" stroke-width="1"/>`,
    `<path d="M0,256 Q240,232 450,248 T860,258" fill="none" stroke="var(--tx-2)" stroke-opacity="0.07" stroke-width="1"/>`,
    `<path d="M0,410 Q250,392 480,404 T860,414" fill="none" stroke="var(--tx-2)" stroke-opacity="0.07" stroke-width="1"/>`,
  ];

  // Edges: Precedent -> Article
  const edges: string[] = [];
  for (const p of precedents) {
    const aXY = artPos.get(p.article_id);
    const pXY = precPos.get(p.id);
    if (aXY && pXY) {
      const midY = (aXY.y + pXY.y) / 2;
      edges.push(
        `<path d="M${pXY.x},${pXY.y - 16} C${pXY.x},${midY} ${aXY.x},${midY} ${aXY.x},${aXY.y + 34}" ` +
          `fill="none" stroke="var(--prec)" stroke-width="1.8" stroke-opacity="0.7" />`,
      );
    }
  }

  // Edges: Tier-1 Functional Statute -> Enacted Tier-0 Articles (cyan normative arcs!)
  for (const s of statutes) {
    const sXY = statPos.get(s.id);
    if (!sXY) continue;
    for (const artId of s.enacts_articles) {
      const aXY = artPos.get(artId);
      if (aXY) {
        const midY = (aXY.y + sXY.y) / 2;
        edges.push(
          `<path d="M${sXY.x},${sXY.y - 18} C${sXY.x},${midY} ${aXY.x},${midY} ${aXY.x},${aXY.y + 34}" ` +
            `fill="none" stroke="#22d3ee" stroke-width="1.6" stroke-opacity="0.65" stroke-dasharray="4 3" />`,
        );
      }
    }
  }

  // Edges: Violating Module -> Violated Article (glowing crimson arc!)
  for (const m of shownMods) {
    const mXY = modPos.get(m.path);
    if (!mXY) continue;
    for (const artId of m.violated_articles) {
      const aXY = artPos.get(artId);
      if (aXY) {
        const ctrlY = (mXY.y + aXY.y) / 2;
        edges.push(
          `<path d="M${mXY.x},${mXY.y - 18} C${mXY.x},${ctrlY} ${aXY.x},${ctrlY} ${aXY.x},${aXY.y + 36}" ` +
            `fill="none" stroke="var(--danger)" stroke-width="2.2" stroke-dasharray="6 3" />`,
        );
      }
    }
  }

  // Nodes: Tier 0 Articles (Inner Core Circle + Outer Dashed Penumbra Halo!)
  const artNodes = articles
    .map((a) => {
      const pt = artPos.get(a.id)!;
      const col = zoneColor(a.zone);
      const isSelected = selection?.kind === "article" && selection.id === a.id;
      // Outer penumbra halo radius visibly shrinks when precedents settle the article!
      const penumbraRadius =
        a.zone === "PENUMBRA_UNCERTAIN"
          ? 42
          : Math.max(30, 38 - a.precedent_ids.length * 4);
      const shortTitle = a.title.length > 18 ? a.title.slice(0, 17) + "…" : a.title;
      return `
        <g class="topo-node" data-kind="article" data-id="${esc(a.id)}" transform="translate(${pt.x},${pt.y})">
          <circle r="${penumbraRadius}" fill="${col}" fill-opacity="${a.zone === "PENUMBRA_UNCERTAIN" ? "0.14" : "0.06"}"
            stroke="${col}" stroke-opacity="${a.zone === "PENUMBRA_UNCERTAIN" ? "0.9" : "0.35"}"
            stroke-width="${a.zone === "PENUMBRA_UNCERTAIN" ? "2" : "1.2"}" stroke-dasharray="4 3" />
          <circle r="27" fill="var(--bg-2)" stroke="${col}" stroke-width="${isSelected ? "3.2" : "2.2"}" />
          <text y="-3" text-anchor="middle" fill="var(--tx-1)" font-family="var(--mono)" font-size="11.5" font-weight="700">${esc(a.id)}</text>
          <text y="12" text-anchor="middle" fill="${col}" font-family="var(--mono)" font-size="9.5" font-weight="600">c=${a.confidence.toFixed(2)}</text>
          <text y="53" text-anchor="middle" fill="var(--tx-2)" font-size="10.5" font-weight="600">${esc(shortTitle)}</text>
        </g>`;
    })
    .join("");

  // Nodes: Tier 1 Precedents
  const precNodes = precedents
    .map((p) => {
      const pt = precPos.get(p.id)!;
      const isSelected = selection?.kind === "precedent" && selection.id === p.id;
      const stroke = p.holding === "DENY" ? "var(--danger)" : "var(--prec)";
      return `
        <g class="topo-node" data-kind="precedent" data-id="${esc(p.id)}" transform="translate(${pt.x},${pt.y})">
          <rect x="-56" y="-17" width="112" height="34" rx="17" fill="var(--bg-2)" stroke="${stroke}" stroke-width="${isSelected ? "2.8" : "1.8"}" />
          <text y="-2" text-anchor="middle" fill="${stroke}" font-family="var(--mono)" font-size="10.5" font-weight="700">${esc(p.id)}</text>
          <text y="11" text-anchor="middle" fill="var(--tx-2)" font-size="9">${esc(p.holding)}</text>
        </g>`;
    })
    .join("");

  // Nodes: Tier 1 Functional Statutes
  const statNodes = statutes
    .map((s) => {
      const pt = statPos.get(s.id)!;
      const isSelected = selection?.kind === "statute" && selection.id === s.id;
      const shortName = s.title.length > 20 ? s.title.slice(0, 19) + "…" : s.title;
      return `
        <g class="topo-node" data-kind="statute" data-id="${esc(s.id)}" transform="translate(${pt.x},${pt.y})">
          <rect x="-74" y="-19" width="148" height="38" rx="8" fill="var(--bg-2)" stroke="#22d3ee" stroke-width="${isSelected ? "2.8" : "1.8"}" />
          <text y="-3" text-anchor="middle" fill="#22d3ee" font-family="var(--mono)" font-size="10" font-weight="700">⚖ ${esc(s.id)} · L2</text>
          <text y="11" text-anchor="middle" fill="var(--tx-1)" font-size="9.3" font-weight="600">${esc(shortName)}</text>
        </g>`;
    })
    .join("");

  // Nodes: Tier 1 Locked Contracts
  const contractNodes = contracts
    .map((c) => {
      const pt = contractPos.get(c.path)!;
      const isSelected = selection?.kind === "module" && selection.path === c.path;
      const col = c.status === "violation" ? "var(--danger)" : "var(--ok)";
      const label = c.path.split("/").pop() || c.path;
      const shortLabel = label.length > 22 ? label.slice(0, 21) + "…" : label;
      return `
        <g class="topo-node" data-kind="module" data-id="${esc(c.path)}" transform="translate(${pt.x},${pt.y})">
          <rect x="-78" y="-18" width="156" height="36" rx="7" fill="var(--bg-2)" stroke="${col}" stroke-width="${isSelected ? "2.6" : "1.6"}" />
          <text y="-2" text-anchor="middle" fill="${col}" font-family="var(--mono)" font-size="10" font-weight="700">🔒 CONTRACT</text>
          <text y="11" text-anchor="middle" fill="var(--tx-1)" font-family="var(--mono)" font-size="9.5">${esc(shortLabel)}</text>
        </g>`;
    })
    .join("");

  // Nodes: Tier 2 Subordinate Code Modules
  const modNodes = shownMods
    .map((m) => {
      const pt = modPos.get(m.path)!;
      const isSelected = selection?.kind === "module" && selection.path === m.path;
      const col =
        m.status === "violation"
          ? "var(--danger)"
          : m.status === "modified"
            ? "var(--accent)"
            : "var(--bd-1)";
      const shortPath = m.path.length > 19 ? "…" + m.path.slice(-18) : m.path;
      return `
        <g class="topo-node" data-kind="module" data-id="${esc(m.path)}" transform="translate(${pt.x},${pt.y})">
          <rect x="-56" y="-17" width="112" height="34" rx="6" fill="var(--bg-2)" stroke="${col}" stroke-width="${isSelected ? "2.6" : "1.5"}" />
          <text y="-1" text-anchor="middle" fill="var(--tx-1)" font-family="var(--mono)" font-size="9.5" font-weight="600">${esc(shortPath)}</text>
          <text y="11" text-anchor="middle" fill="${m.status === "violation" ? "var(--danger)" : "var(--tx-3)"}" font-size="8.8">${m.status === "violation" ? "UNCONSTITUTIONAL" : m.status === "modified" ? "DIFF PENDING" : "SUBORDINATE"}</text>
        </g>`;
    })
    .join("");

  const emptyPrecNotice =
    !data.has_constitution
      ? `<text x="430" y="278" text-anchor="middle" fill="var(--tx-3)" font-size="11.5" font-style="italic">空 · No Tier-1 Statutes, Precedents, or Contracts — establish Tier-0 Constitution first</text>`
      : precedents.length === 0 && statutes.length === 0
        ? `<text x="190" y="278" text-anchor="middle" fill="var(--tx-3)" font-size="11" font-style="italic">No Precedents or Tier-1 Statutes yet — register core modules or rule on Penumbra cases</text>`
        : "";

  const shortConstPath =
    data.constitution_file_path.length > 56
      ? "…" + data.constitution_file_path.slice(-55)
      : data.constitution_file_path;

  const summitFileBadge = data.has_constitution
    ? `<g class="topo-node" data-kind="constitution_file" data-id=".codeislaw/constitution.yaml" transform="translate(590, 18)">
         <rect x="-150" y="-12" width="405" height="24" rx="12" fill="var(--bg-2)" stroke="var(--accent)" stroke-width="1.3" />
         <text x="52" y="4" text-anchor="middle" fill="var(--accent)" font-family="var(--mono)" font-size="10" font-weight="700">📜 ${esc(shortConstPath)}</text>
       </g>`
    : `<g transform="translate(430, 104)">
         <rect x="-270" y="-44" width="540" height="88" rx="12" fill="var(--warn-bg)" fill-opacity="0.45" stroke="var(--warn)" stroke-width="2" stroke-dasharray="7 5" />
         <text y="-10" text-anchor="middle" fill="var(--warn)" font-family="var(--mono)" font-size="14" font-weight="700">空 · CONSTITUTION NOT YET ESTABLISHED (未制定)</text>
         <text y="12" text-anchor="middle" fill="var(--tx-2)" font-family="var(--mono)" font-size="10.5">Expected file: ${esc(shortConstPath)}</text>
         <text y="30" text-anchor="middle" fill="var(--tx-3)" font-size="10.5">Run a Socratic Constitutional Convention (codeislaw convene) to ratify Tier-0 law</text>
       </g>`;

  const svg = `
    <svg class="topo-svg" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">
      ${contours.join("")}
      <!-- Stratum Elevation Labels -->
      <text x="14" y="22" fill="var(--accent)" font-family="var(--mono)" font-size="10.5" font-weight="700">TIER 0 · SOVEREIGN CONSTITUTION (IMMUTABLE SUMMIT)</text>
      ${summitFileBadge}
      <text x="14" y="204" fill="var(--prec)" font-family="var(--mono)" font-size="10.5" font-weight="700">TIER 1 · FUNCTIONAL STATUTES, CASE LAW &amp; LOCKED CONTRACTS (TERRACE)</text>
      <text x="14" y="368" fill="var(--tx-2)" font-family="var(--mono)" font-size="10.5" font-weight="700">TIER 2 · SUBORDINATE CODEBASE &amp; LIVE DIFF (VALLEY FLOOR)</text>
      ${edges.join("")}
      ${artNodes}
      ${emptyPrecNotice}
      ${precNodes}
      ${statNodes}
      ${contractNodes}
      ${modNodes}
    </svg>
  `;

  const host = $("topo-svg-host");
  host.innerHTML = svg;
  host.querySelectorAll<SVGGElement>(".topo-node").forEach((el) => {
    el.addEventListener("click", () => {
      const kind = el.dataset.kind;
      const id = el.dataset.id || "";
      if (kind === "constitution_file") {
        openFileInHost(".codeislaw/constitution.yaml");
        return;
      }
      if (kind === "article") selection = { kind: "article", id };
      else if (kind === "precedent") selection = { kind: "precedent", id };
      else if (kind === "statute") selection = { kind: "statute", id };
      else if (kind === "module") selection = { kind: "module", path: id };
      renderTopographySvg(data);
      renderInspector(data);
    });
  });
}

function renderInspector(data: LandscapePayload): void {
  const titleEl = $("inspector-title");
  const tierEl = $("inspector-tier-badge");
  const bodyEl = $("inspector-body");

  if (!data.has_constitution && selection?.kind !== "module") {
    titleEl.textContent = "Constitution: 空 (Empty)";
    tierEl.textContent = "UNCONSTITUTED";
    bodyEl.innerHTML = `
      <div class="insp-section">
        <div class="insp-label">Expected Tier-0 Constitution Location</div>
        <div class="insp-text"><span class="code-inline">${esc(data.constitution_file_path)}</span></div>
        <div class="card-hint" style="margin-top:6px">Status: <strong style="color:var(--warn)">空 · File does not exist yet (未制定)</strong></div>
      </div>
      <div class="insp-section">
        <div class="insp-label">How to Establish Law (Day 0)</div>
        <div class="insp-text">Start a Socratic Constitutional Convention in Antigravity chat or run <span class="code-inline">codeislaw convene --repo &lt;path&gt; --goal "..."</span> to co-create Tier-0 articles, compile Formal Court AST rules, and seal <span class="code-inline">.codeislaw/constitution.sha256</span>.</div>
      </div>
      <div class="row-actions">
        <button id="btn-insp-showcase" class="btn btn-accent">Preview Elements of Style (1918) Showcase</button>
      </div>
    `;
    $("btn-insp-showcase")?.addEventListener("click", () =>
      callAppTool("app_get_landscape", { repo_path: "__preview__" }),
    );
    return;
  }

  if (!selection && data.articles.length > 0) {
    selection = { kind: "article", id: data.articles[0].id };
  }

  if (selection?.kind === "article") {
    const art = data.articles.find((a) => a.id === selection!.id) || data.articles[0];
    if (!art) return;
    titleEl.textContent = `${art.id} · ${art.title}`;
    tierEl.textContent = "TIER 0 · CONSTITUTION";
    const boundPrecs = data.precedents.filter((p) => p.article_id === art.id);
    const vPct = Math.round(art.violation_probability * 100);
    const tPct = Math.round(data.constitution.violation_probability_threshold * 100);
    bodyEl.innerHTML = `
      <div class="insp-section">
        <div class="item-head">
          <span class="insp-label">Hart Adjudication Zone</span>
          <span class="chip ${zoneChipClass(art.zone)}">${esc(art.zone)}</span>
        </div>
        <div class="spectrum-bar">
          <div class="spectrum-fill" style="width:${vPct}%;background:${zoneColor(art.zone)}"></div>
          <div class="spectrum-marker" style="left:${tPct}%" title="Violation threshold"></div>
        </div>
        <div class="card-hint">P(violation) = <strong>${art.violation_probability.toFixed(2)}</strong> · Calibrated Confidence = <strong>${art.confidence.toFixed(2)}</strong> (Penumbra &lt; ${data.constitution.penumbra_confidence_threshold.toFixed(2)})</div>
      </div>
      <div class="insp-section">
        <div class="insp-label">Constitutional Statement</div>
        <div class="insp-text">${esc(art.statement)}</div>
        ${art.rationale ? `<div class="card-hint" style="margin-top:6px"><em>Intent:</em> ${esc(art.rationale)}</div>` : ""}
      </div>
      <div class="insp-section">
        <div class="insp-label">Calibrated Screening Criteria (gemini-decision-1)</div>
        <div class="insp-text"><strong style="color:var(--danger)">Violation:</strong> ${esc(art.violation_criteria)}</div>
        <div class="insp-text" style="margin-top:5px"><strong style="color:var(--ok)">Compliant:</strong> ${esc(art.compliance_criteria)}</div>
      </div>
      <div class="insp-section">
        <div class="insp-label">Compiled Formal Court Rules (${art.formal_rules.length})</div>
        ${
          art.formal_rules.length === 0
            ? `<div class="card-hint">Semantic-only article (enforced by Tier 2b Judicial Court).</div>`
            : art.formal_rules
                .map(
                  (r) =>
                    `<div class="insp-text" style="margin-top:4px"><span class="code-inline">${esc(r.kind)}</span> (${esc(r.source_glob)}) — ${esc(r.description)}</div>`,
                )
                .join("")
        }
      </div>
      <div class="insp-section">
        <div class="insp-label">Bound Case Law Precedents (${boundPrecs.length})</div>
        ${
          boundPrecs.length === 0
            ? `<div class="card-hint">None minted yet.</div>`
            : boundPrecs
                .map(
                  (p) =>
                    `<div class="insp-text" style="margin-top:4px"><span class="chip ${holdingChipClass(p.holding)}">${esc(p.id)}</span> ${esc(p.ruling_principle)}</div>`,
                )
                .join("")
        }
      </div>
      <div class="row-actions">
        <button id="btn-open-const" class="btn btn-secondary">Open constitution.yaml</button>
        ${
          art.zone === "PENUMBRA_UNCERTAIN"
            ? `<button id="btn-jump-rule" class="btn btn-primary">Rule on Penumbra →</button>`
            : ""
        }
      </div>
    `;
    $("btn-open-const")?.addEventListener("click", () => openFileInHost(".codeislaw/constitution.yaml"));
    $("btn-jump-rule")?.addEventListener("click", () => {
      $<HTMLSelectElement>("prec-article").value = art.id;
      switchTab("bench");
    });
    return;
  }

  if (selection?.kind === "precedent") {
    const prec = data.precedents.find((p) => p.id === selection!.id);
    if (!prec) return;
    titleEl.textContent = `${prec.id} · Case Law`;
    tierEl.textContent = `TIER 1 · INTERPRETS ${prec.article_id}`;
    bodyEl.innerHTML = `
      <div class="insp-section">
        <div class="item-head">
          <span class="insp-label">Supreme Court Holding</span>
          <span class="chip ${holdingChipClass(prec.holding)}">${esc(prec.holding)}</span>
        </div>
        <div class="insp-text">${esc(prec.ruling_principle)}</div>
      </div>
      <div class="insp-section">
        <div class="insp-label">Originating Case</div>
        <div class="insp-text">${esc(prec.case_summary)}</div>
        <div class="card-hint" style="margin-top:6px">Decided by ${esc(prec.decided_by)} · ${esc(prec.created_at)}</div>
      </div>
      <button id="btn-open-prec" class="btn btn-secondary">Open ${esc(prec.id)}.yaml</button>
    `;
    $("btn-open-prec")?.addEventListener("click", () =>
      openFileInHost(`.codeislaw/precedents/${prec.id}.yaml`),
    );
    return;
  }

  if (selection?.kind === "statute") {
    const st = (data.statutes || []).find((s) => s.id === selection!.id);
    if (!st) return;
    titleEl.textContent = `${st.id} · ${st.title}`;
    tierEl.textContent = "TIER 1 · FUNCTIONAL STATUTE";
    bodyEl.innerHTML = `
      <div class="insp-section">
        <div class="item-head">
          <span class="insp-label">Judicial Escalation Policy</span>
          <span class="chip ${st.require_appellate_on_edit ? "chip-warn" : "chip-ok"}">${st.require_appellate_on_edit ? "MANDATORY L2 APPELLATE" : "L1 MAGISTRATE"}</span>
        </div>
        <div class="insp-text">Enacts Tier-0: <strong>${esc(st.enacts_articles.join(", ") || "—")}</strong></div>
      </div>
      <div class="insp-section">
        <div class="insp-label">Normative Algorithmic Contract</div>
        <div class="insp-text">${esc(st.normative_contract)}</div>
      </div>
      <div class="insp-section">
        <div class="insp-label">Enacted Module Paths</div>
        ${st.module_paths.map((p) => `<div class="insp-text"><span class="code-inline">${esc(p)}</span></div>`).join("")}
      </div>
      ${
        st.verification_tests.length > 0
          ? `<div class="insp-section"><div class="insp-label">Equivalence Verification Tests</div>${st.verification_tests
              .map((t) => `<div class="insp-text"><span class="code-inline">${esc(t)}</span></div>`)
              .join("")}</div>`
          : ""
      }
      <div class="row-actions">
        <button id="btn-open-stat-mod" class="btn btn-secondary">Open Module File</button>
        <button id="btn-open-stat-yaml" class="btn btn-secondary">Open ${esc(st.id)}.yaml</button>
      </div>
    `;
    $("btn-open-stat-mod")?.addEventListener("click", () => {
      if (st.module_paths[0] && !st.module_paths[0].includes("*")) {
        openFileInHost(st.module_paths[0]);
      } else {
        showToast(`Glob scope: ${st.module_paths.join(", ")}`, "info");
      }
    });
    $("btn-open-stat-yaml")?.addEventListener("click", () =>
      openFileInHost(`.codeislaw/statutes/${st.id}.yaml`),
    );
    return;
  }

  if (selection?.kind === "module") {
    const mod = data.modules.find((m) => m.path === selection!.path);
    if (!mod) return;
    titleEl.textContent = mod.path.split("/").pop() || mod.path;
    tierEl.textContent = mod.tier === "tier_1_contract" ? "TIER 0/1 · LOCKED CONTRACT" : "TIER 2 · SUBORDINATE CODE";
    const fileFindings = data.formal.findings.filter((f) => f.file_path === mod.path);
    bodyEl.innerHTML = `
      <div class="insp-section">
        <div class="insp-label">Repository Path</div>
        <div class="insp-text"><span class="code-inline">${esc(mod.path)}</span></div>
      </div>
      <div class="insp-section">
        <div class="insp-label">Constitutional Status</div>
        <div class="insp-text">${
          mod.status === "violation"
            ? `<span class="chip chip-danger">VIOLATION</span> Touches ${esc(mod.violated_articles.join(", "))}`
            : mod.tier === "tier_1_contract"
              ? `<span class="chip chip-ok">SEALED</span> Immutable under Amendment Gate`
              : `<span class="chip chip-ok">COMPLIANT</span> Subordinate implementation module`
        }</div>
      </div>
      ${
        fileFindings.length > 0
          ? `<div class="insp-section"><div class="insp-label">Formal Findings</div>${fileFindings
              .map((f) => `<div class="insp-text" style="color:var(--danger)">L${f.line ?? "?"} [${esc(f.article_id)}] ${esc(f.message)}</div>`)
              .join("")}</div>`
          : ""
      }
      <button id="btn-open-mod" class="btn btn-secondary">Open File in Antigravity</button>
    `;
    $("btn-open-mod")?.addEventListener("click", () => openFileInHost(mod.path));
  }
}

function renderCourtsTab(data: LandscapePayload): void {
  const anchorHtml = data.git_ledger?.is_git_repo
    ? `<div class="item-box">
        <div class="item-head">
          <span class="item-id">Immutable Git Tag Anchor (${esc(data.git_ledger.latest_const_tag || "not anchored yet")})</span>
          <span class="chip ${!data.git_ledger.anchor.tag_found ? "chip-neutral" : data.git_ledger.anchor.valid ? "chip-ok" : "chip-danger"}">${!data.git_ledger.anchor.tag_found ? "UNTAGGED" : data.git_ledger.anchor.valid ? "ANCHOR INTACT" : "FORGED SEAL"}</span>
        </div>
        <div class="insp-text">${esc(data.git_ledger.anchor.message || "Run codeislaw anchor --commit to bind Tier-0 files to an immutable Git tag.")}</div>
      </div>`
    : "";

  const formalHtml = `
    <div class="item-box">
      <div class="item-head">
        <span class="item-id">Cryptographic Tier-0 Seal (.codeislaw/constitution.sha256)</span>
        <span class="chip ${data.seal.valid ? "chip-ok" : "chip-danger"}">${data.seal.valid ? "VALID" : "BROKEN"}</span>
      </div>
      <div class="insp-text">${esc(data.seal.message)}</div>
    </div>
    ${anchorHtml}
    <div class="item-box">
      <div class="item-head">
        <span class="item-id">Deterministic AST &amp; Pattern Checks</span>
        <span class="chip ${data.formal.findings.length === 0 ? "chip-ok" : "chip-danger"}">${data.formal.findings.length} findings · ${data.formal.duration_ms.toFixed(1)} ms</span>
      </div>
      ${
        data.formal.findings.length === 0
          ? `<div class="card-hint">Zero deterministic violations detected (0 LLM tokens).</div>`
          : data.formal.findings
              .map(
                (f) => `
              <div style="margin-top:6px;padding-top:6px;border-top:1px solid var(--bd-2)">
                <span class="chip chip-danger">${esc(f.article_id)}</span>
                <span class="code-inline">${esc(f.file_path)}:${f.line ?? "?"}</span>
                <div class="insp-text" style="margin-top:3px">${esc(f.message)}</div>
              </div>`,
              )
              .join("")
      }
    </div>
    ${
      data.formal.tests_executed
        ? `<div class="item-box">
            <div class="item-head">
              <span class="item-id">Locked Contract pytest Suite</span>
              <span class="chip ${data.formal.contract_tests_passed ? "chip-ok" : "chip-danger"}">${data.formal.contract_tests_passed ? "PASSED" : "FAILED"}</span>
            </div>
            <pre class="diff-box">${esc(data.formal.contract_test_output || "OK")}</pre>
          </div>`
        : ""
    }
  `;
  $("formal-body").innerHTML = formalHtml;

  const gaugeRows = data.articles
    .map((a) => {
      const pct = Math.round(a.violation_probability * 100);
      return `
        <div class="item-box">
          <div class="item-head">
            <span class="item-id">${esc(a.id)} · ${esc(a.title)}</span>
            <span class="chip ${zoneChipClass(a.zone)}">${esc(a.zone)}</span>
          </div>
          <div class="spectrum-bar">
            <div class="spectrum-fill" style="width:${pct}%;background:${zoneColor(a.zone)}"></div>
          </div>
          <div class="card-hint">P(violation)=${a.violation_probability.toFixed(2)} · Confidence=${a.confidence.toFixed(2)} · Precedents: ${a.precedent_ids.join(", ") || "none"}</div>
        </div>
      `;
    })
    .join("");

  const diffHtml = data.git_diff.trim()
    ? data.git_diff
        .split("\n")
        .slice(0, 120)
        .map((line) => {
          if (line.startsWith("+") && !line.startsWith("+++"))
            return `<span class="diff-add">${esc(line)}</span>`;
          if (line.startsWith("-") && !line.startsWith("---"))
            return `<span class="diff-del">${esc(line)}</span>`;
          if (line.startsWith("@@") || line.startsWith("diff "))
            return `<span class="diff-hdr">${esc(line)}</span>`;
          return esc(line);
        })
        .join("\n")
    : "(Working tree clean — no uncommitted git diff)";

  $("judicial-body").innerHTML = `
    ${gaugeRows}
    <div class="item-box">
      <div class="item-head">
        <span class="item-id">Active Untrusted Diff</span>
        <span class="chip chip-neutral">0 output tokens screener</span>
      </div>
      <div class="diff-box">${diffHtml}</div>
    </div>
  `;
}

function renderBenchTab(data: LandscapePayload): void {
  const amendHost = $("amendments-list");
  if (data.amendments.length === 0) {
    amendHost.innerHTML = `<div class="card-hint">No amendment petitions on file.</div>`;
  } else {
    amendHost.innerHTML = data.amendments
      .map(
        (a) => `
      <div class="item-box">
        <div class="item-head">
          <span class="item-id">${esc(a.id)} · <span class="code-inline">${esc(a.target_path)}</span></span>
          <span class="chip ${a.status === "APPROVED" ? "chip-ok" : a.status === "REJECTED" ? "chip-danger" : "chip-warn"}">${esc(a.status)}</span>
        </div>
        <div class="insp-text"><strong>Summary:</strong> ${esc(a.proposed_change_summary)}</div>
        <div class="card-hint" style="margin-top:4px"><strong>Justification:</strong> ${esc(a.justification)}</div>
        ${
          a.status === "PENDING_HUMAN_RATIFICATION"
            ? `<div class="row-actions" style="margin-top:8px">
                <button class="btn btn-ok" data-amend-id="${esc(a.id)}" data-decision="APPROVED">Ratify &amp; Re-Seal</button>
                <button class="btn btn-danger" data-amend-id="${esc(a.id)}" data-decision="REJECTED">Reject</button>
              </div>`
            : ""
        }
      </div>`,
      )
      .join("");

    amendHost.querySelectorAll<HTMLButtonElement>("button[data-amend-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!state) return;
        const amendId = btn.dataset.amendId!;
        const decision = btn.dataset.decision!;
        await callAppTool("app_decide_amendment", {
          repo_path: state.is_preview ? "__preview__" : state.repo_path,
          amendment_id: amendId,
          decision,
        });
        showToast(`Amendment ${amendId} marked ${decision}.`, "ok");
      });
    });
  }

  const precHost = $("precedents-list");
  if (data.precedents.length === 0) {
    precHost.innerHTML = `<div class="card-hint">No precedents compiled yet.</div>`;
  } else {
    precHost.innerHTML = data.precedents
      .map(
        (p) => `
      <div class="item-box">
        <div class="item-head">
          <span class="item-id">${esc(p.id)} → ${esc(p.article_id)}</span>
          <span class="chip ${holdingChipClass(p.holding)}">${esc(p.holding)}</span>
        </div>
        <div class="insp-text">${esc(p.ruling_principle)}</div>
        <div class="card-hint" style="margin-top:4px">Case: ${esc(p.case_summary)}</div>
      </div>`,
      )
      .join("");
  }
}

function renderHistoryTab(data: LandscapePayload): void {
  const glHost = $("git-ledger-body");
  const glChip = $("ledger-summary-chip");
  const gl = data.git_ledger;
  if (!gl || !gl.is_git_repo) {
    glChip.className = "chip chip-neutral";
    glChip.textContent = "NO GIT REPO";
    glHost.innerHTML = `<div class="card-hint">Initialize Git and run <span class="code-inline">codeislaw anchor --commit</span> to enable immutable Tier-0 Git tags, <span class="code-inline">bill/*</span> worktree isolation, and <span class="code-inline">refs/notes/codeislaw</span> judicial dockets.</div>`;
  } else {
    glChip.className = gl.anchor.valid ? "chip chip-ok" : "chip chip-danger";
    glChip.textContent = `⎇ ${gl.current_branch || "HEAD"} · ${gl.latest_const_tag || "untagged"}`;

    const billsHtml =
      gl.active_bills.length === 0
        ? `<div class="card-hint">No active legislative bills. Open one with <span class="code-inline">codeislaw bill start &lt;name&gt;</span>.</div>`
        : gl.active_bills
            .map(
              (b) => `
          <div class="item-box">
            <div class="item-head">
              <span class="item-id">⎇ ${esc(b.branch)}</span>
              <span class="chip chip-prec">${esc(b.head_sha || "HEAD")}</span>
            </div>
            <div class="card-hint">${esc(b.worktree_path || "in-place branch")}</div>
          </div>`,
            )
            .join("");

    const docketHtml =
      gl.docket.length === 0
        ? `<div class="card-hint">No commits recorded yet.</div>`
        : gl.docket
            .map((c) => {
              const d = c.docket;
              const chipCls = !d
                ? "chip-neutral"
                : d.verdict === "RATIFIED" || d.verdict === "FORMAL_PASS"
                  ? "chip-ok"
                  : d.verdict === "ESCALATE_OPEN_TEXTURE"
                    ? "chip-warn"
                    : "chip-danger";
              return `
          <div class="item-box">
            <div class="item-head">
              <span class="item-id"><span class="code-inline">${esc(c.short_sha)}</span> ${esc(c.subject)}</span>
              <span class="chip ${chipCls}">${esc(d ? d.verdict : "UNREVIEWED")}</span>
            </div>
            ${
              d
                ? `<div class="insp-text">${esc(d.summary || "Verified constitutional commit.")}</div>
                   <div class="card-hint" style="margin-top:3px">Judge: ${esc(d.judge_model)} · Tag: ${esc(d.constitution_tag || "untagged")}${d.cited_articles.length ? ` · Articles: ${esc(d.cited_articles.join(", "))}` : ""}</div>`
                : `<div class="card-hint">Author: ${esc(c.author)} · no refs/notes/codeislaw note attached</div>`
            }
          </div>`;
            })
            .join("");

    glHost.innerHTML = `
      <div class="stack">
        <div class="insp-label">Active Legislative Bills (${gl.active_bills.length})</div>
        ${billsHtml}
      </div>
      <div class="stack">
        <div class="insp-label">Commit Judicial Docket · refs/notes/codeislaw (${gl.docket.length})</div>
        ${docketHtml}
      </div>`;
  }

  const tHost = $("transcript-list");
  if (data.transcript.length === 0) {
    tHost.innerHTML = `<div class="card-hint">No convention transcript archived yet. Run a Socratic Constitutional Convention via the \`codeislaw\` skill.</div>`;
  } else {
    tHost.innerHTML = data.transcript
      .map(
        (t) => `
      <div class="item-box">
        <div class="item-head">
          <span class="item-id">${esc(t.speaker === "human_sovereign" ? "Human Sovereign" : "Constitutional Framer")}</span>
          <span class="chip chip-neutral">${esc(t.stage)}</span>
        </div>
        <div class="insp-text">${esc(t.content)}</div>
      </div>`,
      )
      .join("");
  }

  const fHost = $("fuller-body");
  if (data.fuller_warnings.length === 0) {
    fHost.innerHTML = `
      <div class="item-box">
        <div class="item-head">
          <span class="item-id">Lon Fuller Internal Morality Audit</span>
          <span class="chip chip-ok">PASS</span>
        </div>
        <div class="insp-text">Constitution is concise (${data.articles.length} ≤ 12 articles), non-contradictory, defines explicit screening criteria, and anchors hard boundaries to Formal Court AST rules.</div>
      </div>`;
  } else {
    fHost.innerHTML = data.fuller_warnings
      .map(
        (w) => `
      <div class="item-box">
        <span class="chip chip-warn">WARNING</span>
        <div class="insp-text" style="margin-top:4px">${esc(w)}</div>
      </div>`,
      )
      .join("");
  }
}

function renderAll(data: LandscapePayload): void {
  state = data;
  if (
    selection?.kind === "article" &&
    !data.articles.some((a) => a.id === selection!.id)
  ) {
    selection = null;
  }
  renderTopbar(data);
  renderKpis(data);
  renderTopographySvg(data);
  renderInspector(data);
  renderCourtsTab(data);
  renderBenchTab(data);
  renderHistoryTab(data);
}

function switchTab(name: string): void {
  document.querySelectorAll<HTMLButtonElement>(".tab").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === name);
  });
  document.querySelectorAll<HTMLElement>(".panel").forEach((p) => {
    p.classList.toggle("active", p.id === `panel-${name}`);
  });
}

async function callAppTool(name: string, args: Record<string, unknown>): Promise<void> {
  try {
    if (isStandaloneWeb) {
      const resp = await fetch(`/api/tool/${encodeURIComponent(name)}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(args),
      });
      if (!resp.ok) {
        const errText = await resp.text();
        showToast(`HTTP ${resp.status} (${name}): ${errText}`, "err");
        return;
      }
      const data = (await resp.json()) as { structuredContent?: LandscapePayload };
      if (data.structuredContent) {
        renderAll(data.structuredContent);
      }
      return;
    }

    const res = await app.callServerTool({ name, arguments: args });
    const sc = (res as { structuredContent?: LandscapePayload }).structuredContent;
    if (sc) {
      renderAll(sc);
    }
  } catch (err) {
    showToast(`Tool error (${name}): ${String(err)}`, "err");
  }
}

// Wire static DOM handlers
document.querySelectorAll<HTMLButtonElement>(".tab").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab || "topography"));
});

$("repo-select").addEventListener("change", async () => {
  const val = $<HTMLSelectElement>("repo-select").value;
  await callAppTool("app_get_landscape", { repo_path: val });
});

$("btn-load-repo").addEventListener("click", async () => {
  const custom = $<HTMLInputElement>("repo-custom").value.trim();
  if (!custom) return;
  await callAppTool("app_get_landscape", { repo_path: custom });
});

$("btn-run-formal").addEventListener("click", async () => {
  if (!state) return;
  await callAppTool("app_run_formal_court", {
    repo_path: state.is_preview ? "__preview__" : state.repo_path,
    run_tests: false,
  });
  showToast("Formal Court & SHA-256 Seal verification completed.", "ok");
});

$("btn-formal-fast").addEventListener("click", async () => {
  if (!state) return;
  await callAppTool("app_run_formal_court", {
    repo_path: state.is_preview ? "__preview__" : state.repo_path,
    run_tests: false,
  });
  showToast("AST + Seal verification updated.", "ok");
});

$("btn-formal-pytest").addEventListener("click", async () => {
  if (!state) return;
  showToast("Running locked contract pytest suite...", "info");
  await callAppTool("app_run_formal_court", {
    repo_path: state.is_preview ? "__preview__" : state.repo_path,
    run_tests: true,
  });
  showToast("Contract pytest verification completed.", "ok");
});

$("precedent-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state) return;
  if (!state.has_constitution) {
    showToast("Constitution is empty (空) — establish .codeislaw/constitution.yaml first.", "err");
    return;
  }
  const article_id = $<HTMLSelectElement>("prec-article").value;
  const holding = $<HTMLSelectElement>("prec-holding").value;
  const case_summary = $<HTMLInputElement>("prec-case").value.trim();
  const ruling_principle = $<HTMLTextAreaElement>("prec-principle").value.trim();
  if (!case_summary || !ruling_principle) return;

  await callAppTool("app_compile_precedent", {
    repo_path: state.is_preview ? "__preview__" : state.repo_path,
    article_id,
    holding,
    case_summary,
    ruling_principle,
  });
  $<HTMLInputElement>("prec-case").value = "";
  $<HTMLTextAreaElement>("prec-principle").value = "";
  showToast(`Compiled new binding Case Law precedent for ${article_id} and updated Legal Topography!`, "ok");
  switchTab("topography");
});

$("btn-open-const-top").addEventListener("click", () => {
  openFileInHost(".codeislaw/constitution.yaml");
});

$("btn-load-showcase").addEventListener("click", async () => {
  await callAppTool("app_get_landscape", { repo_path: "__preview__" });
});

$("btn-convene-chat").addEventListener("click", async () => {
  if (!canSendMessage || !state) return;
  const target = state.repo_path || "the current workspace";
  await app.sendMessage({
    role: "user",
    content: [
      {
        type: "text",
        text: `Activate the \`codeislaw\` skill and start a Socratic Constitutional Convention to establish .codeislaw/constitution.yaml for ${target}.`,
      },
    ],
  });
});

$("btn-summon-judge").addEventListener("click", async () => {
  if (!canSendMessage || !state) return;
  const target = state.is_preview ? "current workspace" : state.repo_path;
  await app.sendMessage({
    role: "user",
    content: [
      {
        type: "text",
        text: `Invoke the isolated read-only \`codeislaw-judge\` subagent to audit the current git diff in ${target} against .codeislaw/constitution.yaml and .codeislaw/precedents/.`,
      },
    ],
  });
});

// Register MCP App lifecycle handlers BEFORE connect()
app.ontoolresult = (result) => {
  const sc = (result as { structuredContent?: LandscapePayload }).structuredContent;
  if (sc) renderAll(sc);
};

app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function boot(): Promise<void> {
  if (isStandaloneWeb) {
    // Standalone browser mode (`codeislaw courtroom --port 8765`) for OpenCode / projector demos
    const params = new URLSearchParams(window.location.search);
    const initialRepo = params.get("repo") || "";
    canSendMessage = false;
    await callAppTool("app_get_landscape", { repo_path: initialRepo });
    return;
  }

  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);

  const caps = app.getHostCapabilities() as Record<string, unknown> | undefined;
  canSendMessage = Boolean(caps && (caps.message || caps.sendMessage));
  if (canSendMessage) {
    $("btn-summon-judge").classList.remove("hidden");
  }

  // Fallback initial fetch if launched directly from entrypoint with empty result
  if (!state) {
    await callAppTool("app_get_landscape", { repo_path: "" });
  }
}

boot().catch((err) => {
  $("repo-subtitle").textContent = `Bridge error: ${String(err)}`;
});
