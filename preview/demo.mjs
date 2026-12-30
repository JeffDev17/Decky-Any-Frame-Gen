// npm run demo: puts the clickable demo into one file, out/demo.html, that opens without a server.
import { readFileSync, writeFileSync } from "node:fs";
import { build } from "esbuild";

const made = await build({ stdin: { contents: 'import "./demo"; import "./shell";', resolveDir: "preview" }, bundle: true, write: false, minify: true,
  outfile: "x.js", jsx: "transform", tsconfigRaw: { compilerOptions: { jsx: "react" } }, define: { "process.env.NODE_ENV": '"production"' } });
const code = made.outputFiles[0].text.replaceAll("</script", "<\\/script");
const head = `<title>Any Frame Gen, clickable demo</title><meta name="viewport" content="width=device-width">
<meta name="claude:search" content="A clickable demo of Any Frame Gen, a Decky plugin for frame generation and upscaling. Try the small panel and the full screen on a pretend Steam Deck: pick a game, apply tools, update them and undo.">`;
writeFileSync("out/demo.html", readFileSync("preview/index.html", "utf8")
  .replace(/<title>.*?<\/title>/, () => head).replace('<script src="/shell.js"></script>', () => `<script>${code}</script>`));
console.log("out/demo.html");
