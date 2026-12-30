// Makes out/any-frame-gen.zip, the file Decky installs. Everything is built from source; the only
// binary inside is MAKO's renderer, checked against its checksum. OptiScaler and HelixSR are not
// included: the plugin downloads them from their authors.
import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";

const run = (cmd, ...args) => execFileSync(cmd, args, { stdio: "inherit" });
run("node", "scripts/mako.mjs");
const { dir: mako } = await import("./mako-release.mjs");
run("npm", "run", "build");

const stage = "out/any-frame-gen";
rmSync(stage, { recursive: true, force: true });
rmSync("out/any-frame-gen.zip", { force: true });
mkdirSync(stage, { recursive: true });
const copy = (from, to = from) => {
  if (existsSync(`${stage}/${to}`)) throw new Error(`${to} exists twice in the package`);
  cpSync(from, `${stage}/${to}`, { recursive: true, filter: (f) => !/__pycache__|\.pyc$|\.map$/.test(f) });
};
for (const name of ["main.py", "plugin.json", "upstream.json", "LICENSE", "README.md", "NOTICE.md", "dist", "py_modules/afg"]) copy(name);
// MAKO's backend, unedited. It finds these files from its place in py_modules.
copy(`${mako}/py_modules/mako_plugin`, "py_modules/mako_plugin");
for (const name of ["shared_config.py", "shared_flatpak_runtimes.py", "bin"]) copy(`${mako}/${name}`, name);
for (const name of ["LICENSE.md", "THIRD_PARTY_NOTICES.md", "ASSET_PROVENANCE.md", "third_party_licenses"]) copy(`${mako}/${name}`, `licenses/mako/${name}`);
copy("licenses/qrcode-generator.txt");
const theirs = JSON.parse(readFileSync(`${mako}/package.json`, "utf8"));
// Named "bundled_renderer" in ours: Decky would download a "remote_binary" again, MAKO reads both.
const renderer = theirs.bundled_renderer ?? (theirs.remote_binary?.length === 1 ? theirs.remote_binary[0] : null);
if (!renderer) throw new Error("MAKO's package.json no longer describes its renderer the way we expect");
// Decky reads "type": without "module" it loads the screen the old way and stops at the first `export`.
const { name, version, description, type, license, author, repository } = JSON.parse(readFileSync("package.json", "utf8"));
writeFileSync(`${stage}/package.json`, JSON.stringify({ name, version, description, type, license, author, repository, bundled_renderer: renderer }, null, 2));
run("python3", "-c", "import shutil; shutil.make_archive('out/any-frame-gen', 'zip', 'out', 'any-frame-gen')");
console.log("out/any-frame-gen.zip");
