// Fetches MAKO's Decky plugin at the version pinned in upstream.json and builds its panel, unedited.
// The one substitution is made by the bundler: its "@decky/api" becomes src/shims/mako-api.ts, which
// puts "mako__" in front of its backend calls. Result: .work/mako/plugin/dist/index.js
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const pin = JSON.parse(readFileSync(path.join(ROOT, "upstream.json"), "utf8")).mako;
const source = path.join(ROOT, ".work", "mako");
const plugin = path.join(source, "plugin");
const run = (cmd, args, cwd) => execFileSync(cmd, args, { cwd, stdio: "inherit" });
const head = () => execFileSync("git", ["-C", source, "rev-parse", "HEAD"], { encoding: "utf8" }).trim();

if (!existsSync(source) || head() !== pin.commit) {
  rmSync(source, { recursive: true, force: true });
  run("git", ["clone", "--quiet", "--depth", "1", "--branch", pin.tag, pin.repo, source], ROOT);
}
if (head() !== pin.commit) throw new Error(`${pin.tag} is no longer commit ${pin.commit}`);

if (!existsSync(path.join(plugin, "node_modules")))
  run("npx", ["--yes", "pnpm@11.17.0", "install", "--frozen-lockfile", "--ignore-scripts"], plugin);

// The steps of MAKO's own build that come before its bundler.
writeFileSync(path.join(plugin, "src/config/devBuildInfo.generated.ts"),
  'import type { LocalDevelopmentBuildInfo } from "./devBuildInfo";\n\n' +
  "export const localDevelopmentBuildInfo: LocalDevelopmentBuildInfo | null = null;\n");
run("node", ["scripts/manage-i18n.mjs", "--generate"], plugin);
run("python3", ["scripts/check_generated_config.py"], plugin);

// Image addresses are made from plugin.json's name, and the images will sit in our plugin.
const manifest = path.join(plugin, "plugin.json"), original = readFileSync(manifest, "utf8");
const config = path.join(plugin, "rollup.afg.mjs");
writeFileSync(config, `import base from "./rollup.config.js";
const cfg = await base;
cfg.plugins.unshift({ name: "afg-api", resolveId: (s) => s === "@decky/api" ? { id: "afg:mako-api", external: true } : null });
export default cfg;
`);
try {
  const ours = JSON.parse(readFileSync(path.join(ROOT, "plugin.json"), "utf8"));
  writeFileSync(manifest, JSON.stringify({ ...JSON.parse(original), name: ours.name }, null, 2));
  run("npx", ["rollup", "-c", "rollup.afg.mjs"], plugin);
} finally {
  writeFileSync(manifest, original);
  rmSync(config, { force: true });
}
const bundle = readFileSync(path.join(plugin, "dist/index.js"), "utf8");
if (!bundle.includes("afg:mako-api") || bundle.includes("deckyLoaderAPIInit"))
  throw new Error("MAKO's panel was built without our API shim");
console.log(`MAKO ${pin.version} panel built`);
