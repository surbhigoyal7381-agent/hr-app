# Slice 197 - speed fix: implementation notes (23 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions`, branch `slice/197-absent-tile-actions`,
built on origin/dev `99cfc7eb` (fetched 23 Dec: nothing new came in). Spec: `08-speed-fix-strategy.md` (fixes A and B,
HR's absent list left as it is). Labels: **proven** = measured or run this session.

## Example: Neha marks Ravi as left (made up)

Ravi has a login and is signed in on his phone. Neha presses "Mark left".
Measured on the DTC-size copy, four paired presses each, Mac load about 3:

| | Before | After |
|---|---|---|
| Ravi has no login | 2.3 to 3.4 s (median 3.1) | 1.7 to 2.3 s (median 2.0) |
| Ravi is signed in on his phone | 4.4 to 5.0 s (median 4.6) | 2.3 to 2.9 s (median 2.7) |

Why: before, the system rebuilt what every loan approver can see (1 approver on the copy), and when Ravi's phone was
signed out, Frappe saved to the database mid-save, which emptied the shared memory, so the rest of the save rebuilt
it. After, only Ravi's own login is checked, and the memory is emptied once, at the end.

## What changed

| File | Change | Rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/advance_access.py` `on_employee_update` | A status-only change re-syncs only the employee's own login (`doc.user_id`, if any). A new employee or a company change still re-syncs every approver, as before. | new code in an existing function |
| `alvoraa_portal/alvoraa_portal/overrides/employee.py` `AlvoraEmployee.on_update` | `queue_the_site_cache_clear()` moved to the end, inside `finally`. | one moved line |
| `alvoraa_portal/alvoraa_portal/tests/test_mark_left_speed_197.py` | 7 new tests | tests |

The doc was right everywhere: approver rows are by company, any status (`sync_approver`, `_approver_companies`), so a
status change only touches the person's own approver status. No cache, index, job or flag added. Subtract pass: nothing
left to delete; the one comment in each file says why.

## Tests (proven, on `fresh194.localhost`, an empty site)

| Module | Result |
|---|---|
| `test_mark_left_speed_197` (new) | 7 / 7 |
| `test_employee_save_speed_724` | 7 / 7 |
| `test_absent_194_access / own_line_and_budget / rules` | 14 / 7 / 19 |
| `test_absent_194_setting` | 5 of 6 on the empty site; `test_help_text_words` fails there on stale help text, **passes on `ui194.localhost`** (migrated) |
| `test_absent_197_access / budget / call / footprint / note / real_request / report` | 4 / 1 / 26 / 4 / 5 / 3 / 3 |
| `test_advance_access_095 / opening_174 / qa_095 / rules_095` | 27 / 62 / 50 / 44 |
| `scripts/check_app_integrity.py` | 1363 checks, all consistent |

**Break-tests (commit first, undo the fix, watch the test fail, restore):**
- A undone: `test_a_non_approver_going_left_leaves_the_approver_rows_alone` fails: "the approver was re-synced for a
  person who is not one". The other three A tests pass (they pin what must not move).
- B undone: `test_the_sign_out_commit_does_not_fire_the_clear_and_the_real_commit_does` fails (`[call()] != []`, the
  clear fired mid-save); `test_the_clear_is_still_queued_when_a_later_step_fails` fails ("left no clear queued");
  `test_a_live_session_press_costs_about_what_the_same_press_without_a_session_costs` fails (1087 statements against a
  limit of 454; with the fix 361 against 324).

Test method notes: in-process there is no web login manager, so the tests stand one in that calls Frappe's own
`clear_sessions` (the same call the real one makes, which commits). The B tests commit, so they delete what they made.

## Seven dimensions, against the code written

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **improves** | Press -35% (no login) and -40% (live session), measured. Statements for a live-session save: 1087 to 361 |
| Security | neutral | No permission code touched; the sign-out still happens inside the save (the session row is gone, tested) |
| Reliability | **improves** | The clear is queued in `finally`, so a failing step still gets its clear; tested |
| Scalability | **improves** | The approver rebuild no longer runs per approver on every Left or Active change |
| Maintainability | neutral | A 5-line branch and a moved line; the 724 pin tests still guard the copied upstream method |
| Data integrity | neutral | Cache still cleared in full after the last commit. The status-only skip rests on "rows are by company, any status", read in code and held by the A tests |
| Compliance / privacy | neutral | No new data, no new log line |

## Not done, and limits

- **The live-session press is still about 2.7 s on the copy**, over her 2.5 s line, at a calm Mac (load about 3). Dev's
  real number needs your word to push. The next candidate is the cold cache after the press (item 4 of the strategy).
- HR's absent list was not changed (as agreed).
- Timing used the in-test flag so the full background queue (1,100 jobs) did not block people being created; it skips one
  background job (create contact). `rehmig` holds real DTC data: only made-up people were created, then deleted
  (employee count 656 before and after, 0 leftovers, the company switch back to its old value).
- Not checked: dev timings, Home after a press, a person with many sessions.
- Process note: I copied one throwaway script into the bench container with `docker cp` to run the suites; the file is
  `/tmp/runall.sh` inside `a194-bench` and I could not remove it (permission). It is harmless and outside the repo.
