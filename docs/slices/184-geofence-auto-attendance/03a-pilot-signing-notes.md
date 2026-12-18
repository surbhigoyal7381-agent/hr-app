# 184 - pilot signing and manual pilot build (17 Dec 2026)

Built on worktree /Users/mac/hr-app (shared checkout), branch dev, base d009a17a6. Not committed.
Rung: new code in two existing files. No new dependency, no new file besides this note.

## What changed
- `mobile/field-app/android/app/build.gradle`: a `pilot` signing config, used by the `pilot` build type only.
  Values come first from `~/hrlocal-data/android-keys/keystore.properties` (keys storeFile, storePassword,
  keyAlias, keyPassword; not created), then from env vars ANDROID_KEYSTORE_FILE, ANDROID_KEYSTORE_PASSWORD,
  ANDROID_KEY_ALIAS, ANDROID_KEY_PASSWORD. No `-P` arguments. If anything is missing, any build that
  includes a pilot task stops with a message naming the missing keys; it never falls back to debug signing.
  The comment block no longer says pilot holds no key. `debug` and `release` are untouched.
- `.github/workflows/mobile.yml`: new job `pilot-apk`. Runs on workflow_dispatch only, environment `mobile-pilot`,
  `permissions: contents: read`, refuses any ref but `refs/heads/dev`. Keystore decoded under RUNNER_TEMP
  (outside the workspace), `assemblePilot`, APK size and SHA-256 printed, upload (14 days), keystore removed
  with `if: always()`. The public-repo warning is in the header comment.

## Corrections to existing files
1. Workflow concurrency group was `mobile-${{ github.ref }}` with cancel-in-progress. A push to dev would have
   cancelled a running pilot build. It now includes the event name.
2. `scripts/check_app.mjs` finds the pilot build type by the first text "pilot {". A signingConfigs block written
   `pilot {` broke `npm run check`. It is written `create('pilot') {` instead. check_app.mjs was not changed.

## Checks run
- `npm test` and `npm run check` in mobile/field-app: pass (check failed before correction 2).
- `scripts/check_app_integrity.py`: OK, 1109 checks.
- Workflow parsed with Ruby YAML: jobs app-checks and pilot-apk. (Python has no yaml module here.)
- `git check-ignore`: `*.keystore` and `keystore.properties` are ignored; both .gitignore files untouched.

## What the first real run proved (18 Dec 2026)

The gated run is `50200220845`, dispatched by hand on `363ce41d2`, finished 01:20 UTC
(06:50 IST). Both jobs green: "Pilot APK (signed, by hand, dev only)" and "App checks
(no keys, no SDK)".

**Proven:**

- The reviewer gate and the branch policy work; the run waited for approval.
- All four `mobile-pilot` secrets resolve, and nothing is echoed.
- The keystore decodes under `RUNNER_TEMP`, signs, and is deleted (`if: always()`).
- `npx cap sync android` works with scripts disabled; AGP 8.13 / compileSdk 36 build.
- The APK path is found. The signed APK is **5,767,597 bytes (5.50 MB)**, SHA-256
  `323466f03ee72dead7d9fdc6a65815128bb98bdf444eb4a722c76e7107ff441f` - under the 10 MB
  limit. It is uploaded as artifact
  `alvora-pilot-apk-363ce41d2302f1a0ac0a3fe66af64d17ff426613` (the zip is 4,769,868 bytes,
  a smaller number because it is compressed - the APK's own size is the one the check
  measures). The artifact expires **1 Jan 2027**.
- Java actually used: Temurin **21.0.13**.
- `check_built_apk.mjs` runs and passes. It was proven able to fail three ways before it
  was trusted: a debuggable APK refused, a permission removed from the allow-list refused,
  and the real pilot APK passed.

**Two things the run corrected, which earlier drafts of this file got wrong:**

- **Java 21, not 17.** `@capacitor/android` requires 21
  (`node_modules/@capacitor/android/capacitor/build.gradle:66`); the workflow had pinned 17
  and the build died with "invalid source release: 21".
- **`setup-android@v3` needs `packages: ''`**, or it fails looking for the obsolete `tools`
  package. The first dispatch (`50198000428`, on `192c14f0116`) failed there.

**Still not proven, and still a human's job:** that the APK installs and runs on a real
phone, and that the key and its passwords are backed up off this Mac (OPS-35, pilot
checklist row 3.3 - **not confirmed**).

**The gate is a pause, not a second pair of eyes.** The required reviewer on `mobile-pilot`
and `production` is `surbhigoyal7381-agent`, the same account that pushes, and
`prevent_self_review` is false. Claude did not and will not approve its own run.

**The repository is public.** Workflow artifacts on a public repo are downloadable by
anyone with the link until they expire. Surbhi was told this and accepted it.
