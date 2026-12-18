// Checks on the BUILT package, the ones check_app.mjs has always said were
// "NOT YET" (DevOps 07 §4 gate 5, SEC-20, OPS-45). Run from mobile/field-app:
//
//     node scripts/check_built_apk.mjs <path-to.apk>      exit 0 = pass
//
// Why a built APK and not the source manifest: a library can add permissions
// the source manifest never mentions. Only the MERGED manifest inside the
// finished APK tells the truth. On 17 Dec 2026 the first pilot build showed
// Capacitor pulling in its own permission this way.
//
// The permission allow-list is imported from check_app.mjs on purpose. Two
// copies of that list is how background location gets in: one copy gets the
// reviewed change, the other quietly does not.

import { existsSync, statSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { execFileSync } from "node:child_process";
import { ALLOWED_PERMISSIONS } from "./check_app.mjs";

const MAX_BYTES = 10 * 1024 * 1024; // 10 MB (DevOps 07 §4 gate 5)

function findAapt2() {
  const home = process.env.ANDROID_HOME || process.env.ANDROID_SDK_ROOT;
  if (!home) return null;
  const dir = join(home, "build-tools");
  if (!existsSync(dir)) return null;
  // Newest build-tools first, so a fresh runner image needs no pinning here.
  for (const v of readdirSync(dir).sort().reverse()) {
    const p = join(dir, v, "aapt2");
    if (existsSync(p)) return p;
  }
  return null;
}

function main() {
  const apk = process.argv[2];
  const problems = [];

  if (!apk || !existsSync(apk)) {
    console.log(`FAIL: no APK at '${apk ?? "(no path given)"}'. Pass the built APK as the first argument.`);
    process.exit(1);
  }
  const aapt2 = findAapt2();
  if (!aapt2) {
    console.log("FAIL: no aapt2 found. Set ANDROID_HOME to an SDK that has build-tools; this check cannot be skipped quietly.");
    process.exit(1);
  }

  const badging = execFileSync(aapt2, ["dump", "badging", apk], { encoding: "utf8" });
  const perms = execFileSync(aapt2, ["dump", "permissions", apk], { encoding: "utf8" });

  // 1. Size.
  const bytes = statSync(apk).size;
  if (bytes > MAX_BYTES) {
    problems.push(`the APK is ${(bytes / 1048576).toFixed(2)} MB, over the 10 MB limit.`);
  }

  // 2. Debuggable. A pilot or release build must behave like a real phone.
  if (/application-debuggable/.test(badging)) {
    problems.push("the APK is debuggable. A pilot or release build must never be.");
  }

  // 3. Every permission in the MERGED manifest is on the reviewed allow-list.
  // A permission namespaced under the app's own id is one Android generates
  // for the app itself (Capacitor's DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION),
  // not a capability over the person's phone, so it is not on the list.
  const pkg = (badging.match(/^package: name='([^']+)'/m) || [])[1];
  const used = [...perms.matchAll(/^uses-permission: name='([^']+)'/gm)].map((m) => m[1]);
  for (const p of used) {
    if (pkg && p.startsWith(pkg + ".")) continue;
    if (!ALLOWED_PERMISSIONS.has(p)) {
      problems.push(`permission '${p}' is in the built app but not on the reviewed allow-list in check_app.mjs (SEC-20).`);
    }
  }
  if (!used.length) {
    problems.push("the built app declares no permissions at all - that cannot be right; the check probably read the wrong file.");
  }

  console.log(`Read: ${apk}`);
  console.log(`  package     ${pkg ?? "(not found)"}`);
  console.log(`  size        ${(bytes / 1048576).toFixed(2)} MB`);
  console.log(`  debuggable  ${/application-debuggable/.test(badging) ? "YES" : "no"}`);
  console.log(`  permissions ${used.join(", ") || "(none)"}`);

  if (problems.length) {
    console.log(`FAIL: ${problems.length} problem(s).`);
    for (const p of problems) console.log(`  - ${p}`);
    process.exit(1);
  }
  console.log("OK: the built package passes - size, debuggable flag and merged-manifest permissions.");
}

main();
