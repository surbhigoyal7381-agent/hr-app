# ALV-501: faster CI (built local, not pushed)

Base: origin/dev 13b66788. Branch ci/alv-501-ci-speed.

## 1. Docs-only pushes skip the heavy jobs

- New job `changes` in `.github/workflows/ci.yml`. It says "heavy" or not.
- Docs-only means every changed file is under `docs/` or `.claude/`, or is a `.md` file at the repo root. A `.md` inside an app is NOT docs: Frappe Notification templates (`hrms/**/notification/*.md`) are live code, found 30 Nov 2026.
- `Python tests (parts)` and `Frontend build` run only when heavy. Lint and Key guard run on every push (no gating).
- The job named `Python tests` (the check main requires, with `Lint`) always runs. It passes when the parts passed, or when they were skipped because the change was docs-only. A skipped workflow would have left a docs-only pull request waiting forever; this shape avoids that.
- A push is also "heavy" unless the commit before it has a finished green CI run. Reason: a new push cancels the CI of the previous one. Without this, a code push cancelled by a docs push would never be tested.
- Anything unclear (manual run, new branch, force push, `gh` lookup fails) means a full run.
- Branch protection on main (read with `gh api`): required checks are `Python tests` and `Lint`. Key guard is not required. Dev has no protection.

Build Image and Deploy (changed 30 Nov 2026, Surbhi's decision): build-image.yml now ignores `docs/**`, `.claude/**` and root `*.md`, so a notes-only push neither builds an image nor deploys dev. A deploy can restart the nginx production shares, so a deploy for notes alone was risk for nothing. A push that mixes notes and code still builds.

## 2. Balanced Python test parts

- Was: Frappe's `run-parallel-tests` cuts the sorted file list by test COUNT. Parts took 21, 44, 21, 40 minutes (run 46273373539).
- Now: `scripts/ci_test_part.py` uses the same Frappe runner and the same file order. Only the cut points move: by seconds per file from `scripts/ci_test_timings.json` (read from the 29 Nov run logs, 259 files).
- A file not in the timings file counts as the median (7.5 s), so new tests need no edit. Refresh the timings from a CI log now and then; stale numbers only make the balance a bit worse.
- Six parts of alvoraa_portal plus payroll (unchanged, ~9 min).

Expected time per part (setup was 3.8 min in the logs, plus test minutes from the timings):

| Part | Test min | Expected job |
|---|---|---|
| 1 | 18.4 | ~22.5 |
| 2 | 19.0 | ~23 |
| 3 | 18.9 | ~23 |
| 4 | 19.1 | ~23 |
| 5 | 19.3 | ~23.5 |
| 6 | 18.0 | ~22 |
| payroll | - | ~9 |

Old for comparison: 21 / 44 / 21 / 40 / 9. Fit check: the same method reproduced the old four-part split as 17.9 / 39.6 / 15.7 / 39.6 test minutes against the measured 17.7 / 39.6 / 17.7 / 37.3.
Five parts would give a slowest part of about 29.5 min; six gives margin for new tests and drift.

## Order traps

Files stay in alphabetical order inside a part. Checked: the three files that call Desk `savedocs` (ALV-485 trap) have the same earlier "response wipers" in their part as before. No part holds one file alone (smallest has 12). Not proven in a real run.

## Proof done without a push

- YAML parses (ruby YAML; actionlint not installed).
- All 262 test files are in exactly one part, none lost or doubled, for 4, 5 and 6 parts.
- `--list` ran under real Frappe in a running bench container and gave 75/41/12/77/12/45 files = 262.
- The docs-only file test was run on sample file lists.

Not proven: the real timings, the `changes` job on GitHub (the `gh run list` call needs the token to read Actions), and the test-running path of `ci_test_part.py`. These need one CI run after approval to push.
