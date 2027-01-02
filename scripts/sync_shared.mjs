#!/usr/bin/env node
/**
 * Sync canonical files from /shared into web/src/generated/shared and website/src/generated/shared.
 * - Safe in isolated deploys (e.g. `vercel --cwd website`): exits 0 if ../shared is absent.
 * - Pass `--check` to verify exact SHA-256 parity without writing.
 */
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const FILES = ["tokens.css", "skills.catalog.json", "contract.ts"];
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const sharedDir = path.join(rootDir, "shared");
const targets = [
  path.join(rootDir, "web", "src", "generated", "shared"),
  path.join(rootDir, "website", "src", "generated", "shared"),
];

const checkOnly = process.argv.includes("--check");
const sha256 = (buf) => crypto.createHash("sha256").update(buf).digest("hex");

if (!fs.existsSync(sharedDir)) {
  console.log("[sync_shared] ../shared not found (isolated deploy); keeping committed generated files.");
  process.exit(0);
}

let drifted = false;
for (const file of FILES) {
  const srcPath = path.join(sharedDir, file);
  const srcBuf = fs.readFileSync(srcPath);
  const srcHash = sha256(srcBuf);

  for (const dir of targets) {
    if (!fs.existsSync(path.resolve(dir, "..", "..", ".."))) continue;
    const dstPath = path.join(dir, file);
    const dstHash = fs.existsSync(dstPath) ? sha256(fs.readFileSync(dstPath)) : "";
    if (dstHash !== srcHash) {
      if (checkOnly) {
        console.error(`[sync_shared] DRIFT: ${path.relative(rootDir, dstPath)} != shared/${file}`);
        drifted = true;
      } else {
        fs.mkdirSync(dir, { recursive: true });
        fs.writeFileSync(dstPath, srcBuf);
        console.log(`[sync_shared] updated ${path.relative(rootDir, dstPath)}`);
      }
    }
  }
}

if (checkOnly && drifted) {
  process.exit(1);
}
console.log(checkOnly ? "[sync_shared] OK (all targets match shared/ SHA-256)." : "[sync_shared] Done.");
