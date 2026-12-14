import { build } from "esbuild";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const outHtml = resolve(here, "../src/codeislaw/assets/courtroom.html");
const pluginHtml = process.env.CODEISLAW_PLUGIN_HTML || "";

const jsResult = await build({
  entryPoints: [resolve(here, "src/app.ts")],
  bundle: true,
  minify: true,
  format: "iife",
  target: ["es2022"],
  write: false,
});

const bundledJs = jsResult.outputFiles[0].text;
const template = readFileSync(resolve(here, "src/index.html"), "utf-8");
const styles = readFileSync(resolve(here, "src/styles.css"), "utf-8");

const finalHtml = template
  .replace("/*__INLINE_CSS__*/", styles)
  .replace("/*__INLINE_JS__*/", bundledJs);

mkdirSync(dirname(outHtml), { recursive: true });
writeFileSync(outHtml, finalHtml, "utf-8");
console.log(`Built single-file MCP App HTML (${(finalHtml.length / 1024).toFixed(1)} KB) -> ${outHtml}`);

if (pluginHtml) {
  mkdirSync(dirname(pluginHtml), { recursive: true });
  writeFileSync(pluginHtml, finalHtml, "utf-8");
  console.log(`Synced MCP App HTML -> ${pluginHtml}`);
}
