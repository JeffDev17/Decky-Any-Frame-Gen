// npm run preview: builds the plugin and opens it on a pretend Deck. Add "-- --real" for real downloads.
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { build } from "esbuild";
import { execFileSync } from "node:child_process";

if (!existsSync(".work/mako/plugin/dist/index.js")) execFileSync("node", ["scripts/mako.mjs"], { stdio: "inherit" });
await import("../scripts/mako-release.mjs");
execFileSync("npx", ["rollup", "-c"], { stdio: ["ignore", "ignore", "inherit"] });
await build({ entryPoints: ["preview/shell.tsx"], bundle: true, outfile: "out/preview/shell.js", sourcemap: "inline",
  jsx: "transform", tsconfigRaw: { compilerOptions: { jsx: "react" } }, define: { "process.env.NODE_ENV": '"development"' } });
spawn("python3", ["preview/server.py", ...process.argv.slice(2)], { stdio: "inherit" });
