// MAKO's own release package, checked against the checksum in upstream.json: its backend, renderer,
// helper programs and notices, exactly as its author ships them. Result: .work/mako-release/Mako
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const work = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../.work");
const pin = JSON.parse(readFileSync(path.join(work, "../upstream.json"), "utf8")).mako;
const target = path.join(work, "mako-release"), zip = path.join(work, "mako-release.zip"), stamp = path.join(target, pin.sha256);
export const dir = path.join(target, "Mako");
const good = (f) => existsSync(f) && createHash("sha256").update(readFileSync(f)).digest("hex") === pin.sha256;

if (!existsSync(stamp)) {
  mkdirSync(work, { recursive: true });
  if (!good(zip)) {
    execFileSync("curl", ["-fsSL", "--retry", "3", "-o", zip + ".part", `${pin.repo}/releases/download/${pin.tag}/MAKO-Decky-v${pin.version}.zip`], { stdio: "inherit" });
    if (!good(zip + ".part")) throw new Error("MAKO's release does not match its checksum");
    renameSync(zip + ".part", zip);
  }
  rmSync(target, { recursive: true, force: true });
  execFileSync("python3", ["-c", "import shutil, sys; shutil.unpack_archive(sys.argv[1], sys.argv[2], 'zip')", zip, target]);
  writeFileSync(stamp, "");
}
