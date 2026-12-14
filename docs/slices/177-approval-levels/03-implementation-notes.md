# Slice 177: implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`. Built on `d2a347365`
(strategy approved). `origin/dev` was `b22ddc30a` at the last fetch; nothing came in that touches these files.
Local instance only: own stack `a177` (`a177-bench`, `a177-db`, `a177-redis`, site `test_site`). Nothing pushed, nothing deployed.

## What was built, file by file

Rung of the ladder: new code inside the existing app, one new module. No new DocType, no cache, no index, no job, no library.
The eight fields are custom fields on the existing Attendance Request. The two settings are Global Defaults keys.

| File | What | Why this rung |
|---|---|---|
| `attendance_levels.py` (new) | The eight fields; rule and wait readers; live manager; stamp at insert; hand-edit guard; `before_submit` order check; manager endpoints `clear`, `decline`, `approve`, `verify_manager_proof`; setting cross-checks; the words (`words`, `trail`, `record_lines`, `route_words`); the manager list and HR groups; one preload so the cost does not grow with the rows | New code. Nothing in Frappe HR holds a two-level attendance approval. One module keeps the hot files small |
| `hooks.py` | three doc_events entries (`before_insert`, `validate`, `before_submit`) | Configuration; hook order is load-bearing |
| `attendance_correction.py` | `not_yours_yet` turn order, `decided_as`, `_with_decide_flag` memo, `_shape` words and record, `to_review`, `withdraw` sentence, `month` carries the route | Extend what is there |
| `overrides/attendance_request.py` | a Withdrawn draft or a manager-declined draft no longer blocks a new request for the day (HR's decline still does) | Extend the existing overlap check |
| `expense_evidence.py` | the manager may open a report's proof, only for an Attendance Request with a manager stamp and only for the live direct manager; logged to the same access log | Coordinator's option (a) |
| `hr_api.py` | two keys in `ALLOWED_ORG_SETTINGS`, cross-checks, a Version row per real change | Extend the existing allowlist |
| `inbox_api.py` | the bell counts and lists the manager's own rows from the same reader as the page | Extend |
| `punch_fix.py`, `register_notice.py` | the day panel carries `level` and `record`; the notice row carries the clearer's name and date only when there is a clear | Extend |
| `portal.js`, `panels.css`, `org-settings.html`, `hi.csv` | settings card; manager group; HR trail, "With managers", "Declined by manager"; employee pill, line, Raise again, record, route words; notice line; Hindi (machine drafted) | Extend |
| `tests/test_levels_177_spike.py` (9), `test_levels_177.py` (43), `test_levels_177_views.py` (24), `portal_levels_177_test.js` (53 checks) | the slice's tests | |
| `scripts/run_dom_tests.js` | one list entry, count 60 to 61 | |

The one use of `ignore_permissions` is in `_approve_as_manager`, reached only after the live-manager gate and the proof gate
(a source test pins that it is the only one; `record_change` is the settings Version row, which is not a request).

## AC list

Backed by a named test, unless a line below says otherwise. I did not re-number the spec's 101 ACs here; the groups:
stamping and guard (AC-13 to 18), manager step and its refusals (AC-30 to 40), HR turn, skip, wait (AC-41 to 60),
record (AC-66 to 69), words and raise again (AC-23 to 29, 75 to 77), privacy (AC-78 to 81), release (AC-82 to 94),
notice (AC-95 to 99), punch fix route (AC-100, 101). **Not satisfied or not proved, see Known gaps**: AC-87 (3G timing, not
measured), AC-84 (DTC copy, not run, needs OPS-18 stack), parts of AC-26 for the punch-fix day panel.

## Seven dimensions, against the code I wrote

| Dimension | Before | After | Why |
|---|---|---|---|
| Performance | n/a | neutral | Counts below are flat from 3 to 15 requests. No cache, no index |
| Security | | improves, with one watch | Every manager endpoint is POST, gated on the live manager, with one refusal sentence for a bad name and a wrong person. One `ignore_permissions`, after both gates. The watch: `open_evidence` has a new clause (Attendance Request, stamped, live manager only) |
| Reliability | | neutral | Rule changes leave stamped requests alone. A tenant Workflow still refuses clear and decline (ALV-434 sentence). A clear goes stale if the request is saved or a file changes |
| Scalability | | neutral | Whole-queue reads batch into a fixed number of queries; capped after |
| Maintainability | | improves | One server function per set of words; the portal reads it. Three copies of "Waiting for HR" now follow the server; two older ones remain (below) |
| Data integrity | | improves | The manager step is a stored fact, written by one function; the record reads stored fields only |
| Compliance and privacy | | neutral | No new personal data. The decline reason is visible to the employee, the manager and HR only. The notice line holds a name and a date only |

## Measured query counts (OPS-28 method)

One warm-up call, then the statements counted with `frappe.db.sql` patched. Same counts with 3 and with 15 requests waiting:

| Call | Queries at 3 | Queries at 15 |
|---|---|---|
| `manager_queue` | 6 | 6 |
| `hr_groups` | 21 | 21 |
| `to_review` (HR queue) | 27 | 27 |
| bell (`_part_attendance_fixes`) | 19 | 19 |

I measured 3 versus 15, not the spec's 5 versus 200 or 1 versus 400. The shape (batched reads, no per-row query) is the same;
the larger sizes are **not checked**. The test also asserts the counter counts more than zero, because my first version counted
zero for both and passed.

## What moved while I worked

Fetched `origin/dev` at each sitting. At the last one `HEAD..origin/dev` was empty. Shared files I edited, in small hunks:
`hooks.py` (3 lines), `inbox_api.py`, `portal.js`, `org-settings.html`, `scripts/run_dom_tests.js`. Slice 176 also edits some
of these; I saw no conflict because nothing of theirs was on `origin/dev` yet. **Not checked**: their unpushed branch.

## Checks run

- `scripts/check_scope_traps.py`: OK inside `a177-bench` (Python 3.14), self-test OK. On the Mac (Python 3.9) it reports one
  unsafe use because `hrms/.../employee_ctc_break_up.py` "cannot be parsed" (f-string syntax). That file is not touched by this
  branch (`git diff origin/dev` lists 0 lines for it), so the failure is the same on `origin/dev`.
- `check_app_integrity`, `check_api_paths`, `check_design_system`, `check_portal_handlers`, `check_portal_trays --static`,
  `check_undefined_js`, `check_tag_balance`, `check_brand_spelling`, `check_portal_assets_gate`, `check_tracked_keys`: all OK.
- ruff 0.6.9 on the touched files: no new findings (the changed files carry the same counts as before; the new files are clean).
- `run_dom_tests.js` with `npm ci`: the first full run failed 7 files with `Cannot read properties of undefined (reading 'length')`.
  That was a real bug in my code (a stub answering `[]` for `manager_queue`). Fixed; the 7 files pass when run on their own.
  A final full run is listed in the report.
- Break tests (undo the fix, watch that exact test fail, restore): JS, four of them (manager verify goes to the HR endpoint;
  Clear shown without a verified proof; HR Approve shown for an unverified checked proof; notice line dropped). Each failed
  for the reason it exists. Python: the open-evidence clause (spike), and the gate (see report).

## Known gaps

| Gap | Label |
|---|---|
| The prototype's "Now: {punches}" on the manager row is not shown. It needs the day's punches per row, which would add a read per row. The row shows what the employee asks to add instead | acceptable simplification; needs her yes (prototype parity) |
| Settings card, second hint line: the prototype says "Punch fixes, and requests that HR or a manager raises for someone, always go to HR." Her 14 Dec answer (OQ-1) sends an employee's punch fix to the manager first, so I wrote "Requests that HR or a manager raises for someone always go to HR." | **deviation; needs her yes** |
| The Manager only record has no prototype variant. I wrote "Approved by {name}, {date}" and "Not needed. The manager's approval is final." | needs her yes (wording) |
| On the employee's day panel for a typed-time punch fix, after a manager decline the existing "Add missing time" button serves as Raise again; it is not labelled "Raise again" | temporary debt |
| Home's "my requests" rows keep "Waiting to be decided" (true under every rule). I did not change that row | acceptable simplification |
| A person who is both a manager and HR sees two "Attendance fixes" headings (theirs to clear, then HR's) | acceptable simplification |
| The monthly notice line cannot print today: the notice lists only changes somebody other than the employee filed, and a clear exists only on an employee's own request (spec OQ-11) | known and flagged in the spec |
| AC-87 (3G timing), AC-84 (DTC copy), the 5 versus 200 and 1 versus 400 counts, and a real-browser walk of the screens were not done. DOM tests drive the real page and script, but a browser was not used | not checked |
| Hindi lines are machine drafted | needs a native reader |

## Review fixes round 1 (15 Dec 2026)

Built on worktree `.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, rebased on `origin/dev` 847ed447f (two slice-176 commits came in: a Desk-tile test and a doc; no shared file). Tests are in `test_levels_177_fixes.py` (18). Each was seen red on the unfixed code first, then green; a few were break-tested again after the fix (see the report).

| Finding | Fix | Test |
|---|---|---|
| B-1 | `before_submit` refuses a stamped request whose manager step is Declined, or whose status is Declined or Withdrawn, with a plain sentence. Desk submit, `frappe.client.submit`, portal decide and `approve_verified` all refuse | `FinalDecline.test_b1_*` |
| F1 | `decline` refuses a request the manager already cleared | `test_f1_*` |
| F2 | `record_lines` adds the Proof line only for an HR caller (the same rule as `hr_view_fields`) | `test_f2_*` |
| F3 | Confirmed. `month(employee=X)` hides a manager's decline reason from anyone but HR and that employee's live manager (`may_read_reason`, `hide_reason`). `day_sheet` is the caller's own record only, so it was never exposed | `test_f3_*` |
| M-1 | `_my_requests_between` and `my_requests` open the call memo and call `attendance_levels.preload`. 14 / 44 statements for `my_requests` at 1 / 4 requests became 11 / 11; `month` 40 / 70 became 37 / 37. `day_sheet` is 9 at any count: it builds one request only, so it was not changed | `Flat.test_m1_*` |
| m-2 | `manager_rows` leaves out, for a caller who is also HR in scope, a row whose wait has passed (HR's own list shows it). One extra read, and only for HR callers | `Overlap.test_m2_*` |
| m-3 | `before_submit` now refuses a non-HR user on every stamped request, "HR only" too, as the portal does (AC-56, OPS-19) | `test_m3_*` |
| m-5 | Measured: the bell costs two statements (the caller's Employee row, then their direct reports). `PAGE_BUDGET` stays 62 and the no-argument limit stays 27 because those are the measured numbers (62 and 27, printed by the tests); the comments now say two and that no spare is left | `BellCost.test_m5_*` |
| m-7 | Not changed. AC-44, 01c and the spec's permission matrix give the live manager the report's proof with no "while waiting" condition, and Frappe's own `manager_scope` read right already reaches a decided request. The comment in `open_evidence` now says so | none |
| AC-66 (b), (f); review item 6; item 4 | (b) "The employee raised the day again on {date} as a new request." added to Result when a later request covers the day (`raised_again`, filled for a list in `preload`). (f) full stop added. Item 6: the typed-time privacy line says "Your manager and HR" under a manager rule. Item 4: an HR row raised by the person's live manager reads "Raised by this person’s manager. No manager step." The prototype's "Punch fix. No manager step." is not built: after OQ-1 it is false | `test_ac66_*`, `test_item4_*`, JS "177 item 6" |
| Deletes | `_same_time` removed; module docstring and the inbox "D-2 not built" docstring rewritten; "THE ONE use" docstring now names both uses; `attendance_levels.py: 2` added to the `ignore_permissions` ceiling test; `open_evidence` comment corrected | `test_sec16_*` |

Not done: the security-log line for a refused HR User in `hr_api._require_hr`. That helper serves five endpoints, so the line would change them all; left for you to decide. Founder-decision items (Now: punches, settings hint, Manager only wording, Withdraw vs Take it back, Add missing time vs Raise again, gender-neutral trail) are as built.

## Review fixes round 2 (15 Dec 2026)

Built on worktree `.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, from `82631fd13`. `origin/dev` is still `847ed447f`: nothing came in, no rebase needed. Tests are in `test_levels_177_fixes.py` (now 23). Each new test was seen red on the unfixed code first.

| Item | What I did | Test and red-then-green |
|---|---|---|
| r-1 cost of `_hr_will_see` | **Measured, not guessed.** For a person who is HR and the manager, the hiding cost **15 statements** on the manager's page (`manager_queue` 21 against 6) and **15 on the bell** (`get_nav_counts` 80 against 65). Flat: the same at 1 and at 4 requests. The bell does not need it: it already reads HR's own list, so it now takes those names out of the manager rows itself (`manager_rows(..., hide_hr_seen=False)` plus one set in `_part_attendance_fixes`). **Bell: 80 became 65, an extra cost of 0.** The manager's page keeps the 15 (own call, own screen, no budget; it is flat) | `HrWhoIsAlsoTheManager.test_r1_*`: red `15 not less than or equal to 0` on the bell, green after. `test_m2_*` (row once in the lists and the bell) still green. 099 budgets not moved: 62, 62, 27 and `get_nav_counts` 24 (limit 25) |
| r-2 F2 | New test: an APPROVED request, HR verifier set to a name no other line holds ("Zulu Verifier"), read by the employee through `punch_fix.confirm` and `punch_fix.day_sheet`: no Proof line, no verifier name; HR's own read has both | Break-test (removed `_is_hr` from the Proof line): red `'Zulu Verifier' unexpectedly found`. Restored |
| r-2 F3 | Built the per-report User Permission with `manager_scope.grant`. The live manager's month call now reads the reason. A former manager is refused the whole month (stronger than hiding the reason; `_subject`) | Break-test (`may_read_reason` HR only): red `'Zebra reason' not found`. Restored |
| r-3 day sheet | `day_sheet` now reads `from_date` and `to_date`; "The employee raised the day again on {date} as a new request." shows | `test_r3_*`: red `'Not approved.' != 'Not approved. The employee raised...'`, green after |
| Nit: `raised_again` twice | `record_lines` keeps the first answer in a variable | covered by `test_ac66_b` |
| Nit: preload on HR-only lists | `_fill_boundaries` returns at once for an empty list, so an HR-only list reads no Holiday List Assignment or Holiday | `test_nit_*`: red (one Holiday List Assignment read), green |
| Nit: typed-time line | Wrapped in `gpEsc(drT(...))`, two whole sentences, no joined sentence. **No Hindi rows added** to hi.csv; the line falls back to English until a native reader gives them | DOM suite |

Not done, as told: the security-log line in `hr_api._require_hr` (R1) and any field lock on Attendance Request (R3). The six prototype differences are unchanged.

Known, small: the m-2 hiding on the bell now depends on HR's list `can_decide` (not on the same Python check as the page). They agree on the tested cases (`test_m2_*`); a row HR may not press (a permission refusal for one approver) stays on the manager's side. Label: acceptable simplification.
