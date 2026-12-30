import deckyPlugin from "@decky/rollup";
import path from "node:path";

// MAKO's panel is built first (npm run mako) and joined here, with its Decky calls going through our shim.
const cfg = await deckyPlugin({});
cfg.plugins.unshift({
  name: "afg-mako",
  resolveId(source) {
    if (source === "upstream:mako") return path.resolve(".work/mako/plugin/dist/index.js");
    if (source === "afg:mako-api") return path.resolve("src/shims/mako-api.ts");
    return null;
  },
});
export default cfg;
