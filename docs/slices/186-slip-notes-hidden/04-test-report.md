---
slice: 186-slip-notes-hidden (ALV-708)
artifact: 04-test-report
author: hrms-test-automation-engineer
date: 2026-12-18
risk tier: 1
tested: branch slice/186-slip-notes-hidden, code e5d6f5d45, notes ce1a0d838 (plus my test commit on top)
stack: a176-bench, site test_site, schema from this worktree's apps (alvoraa_portal, alvoraa_goals, hrms mounted from the worktree). Frappe 16.35.
verdict: FAIL (2 P1 defects)
---

# Slice 186: test report

## 1. The answer first

**FAIL. Two defects block the release.**

**P1-A. The browser gate fails. The employee still sees the Activity area on the first slip they open, and HR does not see the hint.** (AC-37 and AC-39.) I ran this in a real Chrome, 12 of 12 loads: every employee load shows the "Comments" box, the "Activity" heading and "created this / last edited this" lines from the first frame the form appears to the last. Every HR load shows no hint line. The cause is proven: on a fresh page load Frappe fires `render_complete` at 1258 ms and the wrapper in `salary_slip_recovery.js` is installed 5 ms later (1263 ms), so the first un-hide of the footer is never wrapped. The wrapper works from the second render on (proven below). **No note text, no Version text reached the employee in any of these loads** (the server side holds). What leaks is the empty Activity frame and an open comment box, and HR is not told who can read their notes. The engineer's reading ("onload fires before the first render_complete", notes section 4) is wrong on 16.35 in a real browser. It was only reasoned in Node.

**P1-B. A person who fails the rule can no longer save a Salary Slip if they have "Auto follow documents that you create" on.** Proven with a failing test. Frappe's `Document.insert` follows the new slip for its creator; our `Document Follow.validate` refusal raises; the slip insert dies with "You cannot do this for this salary slip." Two logins hit it: **a tenant payroll role** (a role with Salary Slip read but not HR) **and an HR Manager creating their own slip** (the rule says an HR person never reads their own slip's notes). The second one matters most: a payroll run executed by an HR Manager who has that switch on would fail the whole creation when it reaches their own slip. A System Manager with no HR role was not affected (no follow row is made for them, with or without the guard). The default for the switch is 0 and `test_site` has 0 of 797 users with it on; production is **not checked**. The fix is the engineer's (refuse the follow quietly, do not raise from the auto-follow path). I did not touch product code.

Everything else I ran is green: **50 of the 51 tests in `test_slip_notes_186` (47 the engineer wrote plus 4 of mine; the one red test is D-2 below), and all 7 neighbour suites** (section 5).

## 2. What I ran (exact commands, today, a176 / test_site)

All through `docker exec -w /home/frappe/frappe-bench a176-bench bench --site test_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<module>`, one at a time. Before each: `pgrep -af run-tests` in a176-bench (nothing), `docker ps` (no other session on a176).

| Run | Result (both batch summaries read) |
|---|---|
| `test_slip_notes_186`, first run, engineer's file as handed over | **Ran 9 OK (no-database batch, includes the 5 Node tests); Ran 38 OK.** 47 in all |
| `test_slip_notes_186`, final run with my 4 additions | **Ran 9 OK; then Ran 42, FAILED (errors=2)**. 51 tests in all, 50 pass. The 2 errors are two subtests of one test, the P1-B test (payroll role, and HR's own slip). |
| `test_advance_access_095` | Ran 27 OK |
| `test_advance_qa_095` | Ran 49 OK (expected failures=1, as before); Ran 2 OK |
| `test_recovery_limit_181` | Ran 51 OK; Ran 26 OK |
| `test_salary_slip_history_487` | Ran 9 OK |
| `test_portal_security_010` | Ran 45 OK; Ran 5 OK |
| `test_held_slip_085` | Ran 1 OK; Ran 7 OK |
| `test_held_day_085` | **Ran 52 OK.** The 6 failures the engineer saw were only the missing `scripts/alv392_held_backfill_grace.py`. I copied that one file into a176's `/home/frappe/frappe-bench/scripts/`, ran, and removed the folder again (no repo or other-stack file touched). |
| `scripts/check_app_integrity.py` | 1289 checks OK |
| CI part check (the file is in a CI part) | `ci_test_part.py --app alvoraa_portal --part N --parts 6 --list` in the bench: the file is in **part 6** only |

**Not run:** the full alvoraa_portal suite (the brief asked for the named neighbours; the full suite is a pre-release-candidate job). `bench build`, migrate, any deploy: not run, not allowed.

**Environment trap found (not a product defect).** `test_site` queues background jobs and a176 has no worker. After about 500 queued jobs, `setUpClass` fails with `QueueOverloaded: Too many queued background jobs (550)`. It hit my break-test runs. I emptied the two RQ lists in a176-redis (my stack) between runs. A future run on a176 can hit this and look like a product failure. Named so nobody chases it.

## 3. Fixture honesty

- Slips are written with `db_insert` (employee, company, branch, gross), not by a real payroll run. The held-day note is written by the real `post_slip_notes`, the typed note by `add_comment`, the Version row by a real insert, the ToDo and DocShare are real. This is stated in the file header. It is a shape difference from a payroll-made slip. **Label: acceptable simplification**, because what the slice reads is employee, company, branch, `_comments` and the comments. My browser-gate slips use the same builder, so the gate saw the same shape.
- `test_ac26_..._neither_hidden_nor_shown_differently` is thin: it checks that the clause text names Employee Advance and that a ToDo passes. It does not read a real Employee Advance comment as the owner. The real guard is held up by `test_advance_access_095` (27 OK, no edit). **P4 test debt.**
- `test_slice_181_banner_data_still_arrives_beside_the_new_flag` sets the over-limit value only `if` the Company field exists, then asserts only that the flag is there. It does not prove the banner data. The 181 suite (51 + 26 OK, unchanged) is the real proof. **P4.**
- Tests AC-47 and AC-48 still pass with the rule forced to "yes" (I proved this). That is correct: Frappe's own permission engine refuses those, not our rule. They are pins on stock behaviour, not guards of this slice. Named so they are not counted as guard proof.

## 4. Coverage: AC to test to result

"Proven" = I saw the test fail with the guard off, for the right reason, and pass with it on (section 6). "Ran" = passed, not break-tested by me (the engineer's table says he did; I re-proved the key ones).

| AC | Test(s) | Result | Label |
|---|---|---|---|
| 1-10 rule | `TestTheRule.test_the_table` (19 rows), `test_ac10_...`, SQL equals Python, other-doctype rows pass | pass | Ran; rule-yes break makes the guarded doors fail (Proven) |
| 11, 15, 17 getdoc (employee none, HR all, fixture holds notes) | `TestDoors.test_ac11_ac15...`, `test_ac17...` | pass | **Proven** (scrub off: fails, canary text in the body) |
| 12, 13 get_docinfo (both shapes) | `test_ac12`, `test_ac13` | pass | **Proven** (ac12 with scrub off) |
| 14 activity readers | `test_ac14_the_activity_readers` | pass | Ran |
| 16 other doctypes | `test_ac16...` | pass | Ran |
| 18 assignment, share | inside ac11 and ac14 | pass | Ran |
| 19, 22 `_comments`, whole save | `TestCommentsCopy.test_ac19`, `test_ac22`, communication test | pass | **Proven** (clear off: 3 fail) |
| 20 HR positive | ac15, ac44 | pass | Ran |
| 21 query count | `test_ac21...` | pass: **16 queries employee, 21 HR, at 21 slips and at 201 slips** (my run) | Ran |
| 23-25 lists | `TestLists.test_ac23_to_ac25` | pass | **Proven** (clause off: fails) |
| 26 Advance unchanged | `test_advance_access_095` 27 OK, no edit; `test_ac26` | pass | Ran; new case is thin (P4) |
| 27 hooks single value | `TestHooksAndWrappers` (4 tests) | pass | Ran (static) |
| 28 one row by name | `test_ac28...` | pass | Ran |
| 29 other doctypes' comments | `test_ac29...` | pass | Ran |
| 30, 31 live room | `TestLiveRoom.test_ac30_ac31` | pass | **Proven** (rule-yes: fails) |
| **32 Advance room** | **my `test_ac32_the_live_room_of_an_employee_advance_is_unchanged`** (was a gap in the engineer's notes) | pass | **Proven** (wrapper pointed at Employee Advance: fails with a refusal) |
| 33, 34 follow button | `TestFollow.test_ac33_ac34` | pass | **Proven** (guard off: row is made, 200) |
| 35 follow rows are 0 | not a test; `test_site` count is 0 | n/a | Pre-release read on production: **not checked** |
| 36 flag on draft, submitted, cancelled | `TestHint.test_ac36` | pass | Ran; also seen in the browser: server sent flag and wording to HR |
| 38 no flag, no wording to others; JS holds no wording | `test_ac38` | pass | **Proven** (rule-yes: fails) |
| 40, 41 JS default hidden, 181 banner | `TestBrowserFile` (5 Node tests); 181 suite | pass | Ran. **But see P1-A: these Node tests pass while the real browser fails.** |
| **37, 39 browser** | my CDP run, section 7 | **FAIL** | **Proven in a real browser** |
| 42, 44 HR unchanged | `TestHrUnchanged` | pass | Ran |
| 43 machine-account re-save posts the note; batch with one failing clear | `test_ac43_...resave...`, `test_ac43_a_batch_where...` | pass | **Proven** (clear off: fails) |
| 45 figures | getdoc positive controls (gross present) | pass | Ran |
| **46 `get_payslip` and the PDF** | **my `test_ac46_get_payslip_carries_no_note_and_the_same_figures`** calls the real `_own_payslip` and `_payslip_payload` | pass | Ran. **Not break-tested**: no function the payslip reads was changed, so there is no guard to switch off. **The PDF itself: not run.** The "same body before and after" part: **not run** (no pre-change build on this stack); I assert note text absent and the figure present. |
| 47, 48 | `test_ac47`, `test_ac48` | pass | Ran; pins on stock Frappe, see section 3 |
| 49, 50 fault fails closed | `test_ac10...`; **my `test_ac49_ac50_...over_http`** | pass | **Proven** (rule-yes: fails). HR and employee both get a 200 with no timeline and no flag, and the exception text is not in the body. The "Error Log row" of AC-50 became a security-log line (the strategy's change); that `access.log_refusal` really writes a line (ALV-391) is **not checked**. |
| 51 no content or name in new log calls, no bypass | `test_ac51...` (AST) | pass | Ran |
| 52-55, 57 | release steps for Surbhi | n/a | **Not run** (no deploy). Checklist in section 10 |
| 56 timing | `test_ac56...` | pass | My run, in-process, 40 calls, test_site, 18 Dec 2026: HR getdoc median / p95 **35.8 / 39.6 ms stock, 39.4 / 43.7 ms ours** (about +4 ms). Budget p95 1.5 s. The engineer's run gave 27.3 / 29.2 and 30.6 / 33.0. In-process, not HTTP. |

## 5. SEC, PRIV, OPS

| Item | Test | Result |
|---|---|---|
| SEC-1 one rule | `TestTheRule` | pass |
| SEC-2 timeline doors | `TestDoors`, `TestSaveSubmitCancelDiscard` | pass, Proven |
| SEC-3 `_comments` | `TestCommentsCopy` | pass, Proven |
| SEC-4 lists | `TestLists` | pass, Proven |
| SEC-5 live push | `TestLiveRoom` (+ my AC-32) | pass, Proven |
| SEC-6 follow | `TestFollow` | pass, Proven. **But the same guard breaks the auto-follow save (P1-B)** |
| SEC-7 real HTTP, red first | all door tests go through the WSGI app with an API token; red-first shown in section 6 | pass |
| SEC-8 screen follows server | server flag tests pass; **browser draw FAILS (P1-A)** | **Fail** |
| PRIV-1 no new copy of a note | `test_ac51` (AST: one `db.set_value`, no content/name args) | pass. Log content on a real log path: not checked |
| PRIV-2 employee loses nothing of theirs | AC-45, AC-46 test | pass for figures; **PDF and ESS Pay screen: not run** |
| OPS-1, 2, 10, 12, 13 raw-body tests with positive control | as above | pass |
| OPS-3, 14 hooks: one entry per path, ours alone | `test_every_wrapper_signature_equals..._and_the_path_is_ours_alone` (merged hooks list for each of the 10 wrapped paths equals exactly our one function), `test_one_literal_dict_each_and_no_repeated_key` (doc_events literal key counts, single dict for each of 5 hook dicts), `test_comment_validate_is_still_the_grooming_guard...` | **pass** (known item 4 answered) |
| OPS-15 query count | AC-21 | pass: 16 / 21, equal at 21 and 201 slips |
| OPS-16 timing | AC-56 | pass, numbers above |
| OPS-24 fail closed, HR not broken | AC-10 and my AC-49/50 | pass. The `slip_onload` and `_clause` except branches are not separately forced: **P3 untested branch** |
| OPS-25 hint wording absent from employee reply and JS | `test_ac38` | pass |
| OPS-7, 8 server sends the hint, on all statuses | `test_ac36` | pass |
| OPS-9 hiding is cosmetic only | confirmed: in P1-A the employee's frame leaked nothing | n/a |
| OPS-11, 17-23, 26-29 | post-deploy and release steps | **Not run. Untested controls**, in section 10 |

## 6. Break-tests I ran myself (in-process patch, script piped to the container, no repo file edited)

Method: `mock.patch` on the one guard, then the same tests. Script: `/tmp/brk.py` copied into a176 (scratch copy in the scratchpad). Each row: tests run, tests that failed with the guard off.

| Guard switched off | Tests run | Failed | Reason seen |
|---|---|---|---|
| `_scrub_docinfo` (getdoc timeline cut) | ac11, ac12 | **2 of 2** | the held-day note text found in the employee's raw reply |
| rule always yes | ac11, ac30/31, ac38, ac33/34, ac47, ac48 (+ac23-25) | **4 of 7** (ac11, ac30/31, ac38, ac33/34). ac23-25 use the SQL clause, so a separate break; ac47 and ac48 are stock-Frappe pins | employee gets notes, room, flag, follow row |
| `_clause` (SQL) returns "1=1" | ac23-25, ac28 | **1 of 2** (ac23-25) | note rows listed. ac28 (one row by name) goes through the hook functions, which this patch does not reach; the engineer's note says he broke that one separately (one-row Comment permission): **not re-run by me** |
| `clear_comments_copy` off | ac22, ac43 batch, ac19 | **3 of 3** | `_comments` holds the note text |
| `refuse_follow` off | ac33/34, my auto-follow test | ac33/34 fails; my test fails on the row it expects not to exist | |
| `DOCTYPE` pointed at Employee Advance (wrapper hits the wrong room) | my AC-32 | **1 of 1** | the refusal reply has no `message` key |
| rule always yes, HTTP fault test | my ac49/50 | **1 of 1** | note or flag in the reply |

Break-tests the engineer reported and I did **not** repeat: JS hide, onload flag, timeline wrapper check, realtime wrapper, signature/path test, own-employee rule, leaver check, one-row Comment hook. The first two are moot after P1-A (they test Node stubs, not the browser).

**P1-B test went red for the right reason.** With the guard on: `PermissionError: You cannot do this for this salary slip.`, raised at `document.py:526 insert` > `document_follow.py:75 _follow_document` > `slip_notes.py:280 refuse_follow`. With the guard switched off: the slip saves, and the test then fails on the *second* assertion (a follow row exists for the payroll role and for HR's own slip). So the test reaches the behaviour and can fail both ways.

## 7. Browser gate (AC-37, AC-39) in a real browser

Setup, all removed afterwards: `bench serve` in a176-bench; one throwaway nginx container on network a176net publishing `127.0.0.1:18186` and setting `Host: test_site`; headless Chrome (`/Applications/Google Chrome.app`) driven over the DevTools protocol by a small Node script. It records one sample per animation frame: is the form shown, is `.form-footer` visible, is `.comment-box` visible, is `.alvoraa-slip-notes-hint` visible. Two network modes: throttled (600 ms latency, 120 KB/s, CPU x6) and unthrottled. Users were two made-up logins on test_site; the password was random and kept only in a git-ignored scratch file. Proxy removed, web process stopped, scratch files deleted. Script and fixture are kept in `docs/slices/186-slip-notes-hidden/browser-gate/` (no password) so the gate can be re-run after the fix.

Result, 12 loads (employee and HR, slips at docstatus 0, 1, 2, throttled and not):

| Check | Expected | Found |
|---|---|---|
| Employee: Activity footer visible in any frame once the form is shown | 0 frames | **every frame after the form appears, 6 of 6 loads** (257 to 430 frames each); Comments box visible in the same frames |
| Employee: a frame before the form is shown with the footer | 0 | 0 (so "no flash before" is moot: it never goes away) |
| HR: hint visible | on every status | **0 frames, 6 of 6 loads; element not in the page at all** |
| Server sent the flag and wording to HR | yes | yes (direct call: `alvoraa_slip_notes: {hint: "Notes here are visible to HR only. The employee cannot see them."}`) |
| Server sent nothing to the employee | yes | yes (no `__onload` flag key) |

Screenshots (mine, made-up people "T186 Person", "Ramesh S043", "Kavita S043"): `docs/slices/186-slip-notes-hidden/browser-gate/shots/employee-first-load-shows-activity.png` (employee sees Comments box, Activity heading, "Administrator created this" lines) and `.../hr-first-load-no-hint.png` (HR sees the notes and no hint line). More in `/private/tmp/claude-501/s/491756322270/scratchpad/shots186/`.

**Cause, proven (not guessed).** Order recorded in the page on a first load: `render_complete` at 1258 ms, then the wrapper installed at 1263 ms by `alvoraa_slip_notes` called from the `refresh` handler of `salary_slip_recovery.js`. Frappe's footer un-hides itself on that first `render_complete`; our wrapper is not there yet. **Control:** firing `render_complete` again by hand in the same page makes the employee's footer hide and puts exactly one hint under the comment box for HR. **Second slip in the same session** (opened with `frappe.set_route`): works for both (footer hidden for the employee, one hint for HR). So the defect is the **first slip form opened in a page session**: a direct link, F5, a new tab. That is the common way an employee gets there.

Not checked in the browser: that the hint is grey and 12 px (the element never appeared); the 181 orange banner sitting beside the hint; Hindi; dark theme; a phone-width Desk.

## 8. Journeys against the prototype (`prototype-v1`, agreed design)

| Screen | Journey | Result |
|---|---|---|
| A. HR, Desk Salary Slip | opens a draft, submitted, cancelled slip; sees notes; sees the one hint line under the comment box | Notes: **yes**. Hint: **NO (P1-A)** |
| B. Employee, Desk own slip | same header, figures; no Activity heading, no comment box, no notes, no hint | Figures: yes. Notes absent: **yes**. **No Activity heading and no comment box: NO (P1-A)** |
| HR typing a note | note saves and shows | Ran (AC-42), pass |
| Employee opens another's slip | plain refusal, no name or amount | Ran (AC-47), pass |
| ESS Pay screen and PDF unchanged | | **Not run** |

## 9. Defects

| # | Sev | What | Where | Reproduce | Owner |
|---|---|---|---|---|---|
| D-1 | **P1** | Employee sees Activity and an open comment box on the first slip opened in a page session; HR never sees the hint on it | `public/js/salary_slip_recovery.js`; wrapper installed 5 ms after the first `render_complete` | `browser-gate/` script, or: sign in as the employee, open `/app/salary-slip/<own slip>` by URL, look under the form | hrms-fullstack-engineer |
| D-2 | **P1** | Auto-follow turns a refused follow into a failed Salary Slip save, for a payroll role and for an HR Manager's own slip | `slip_notes.refuse_follow` (Document Follow validate) | `TestQa186.test_auto_follow_never_fails_the_slip_save_of_a_person_outside_the_rule`, red | hrms-fullstack-engineer |
| D-3 | P3 | `slip_onload` and `_clause` fault branches are not forced by any test | `slip_notes.py` | read the file | test debt |
| D-4 | P4 | AC-26 new case and 181-banner-beside-flag test are thin | test file | section 3 | test debt |
| D-5 | P3 (env) | `QueueOverloaded` after about 500 queued jobs on a176 | stack, not product | repeat runs without clearing RQ | devops |

Stop-the-line check: **no cross-tenant leak, no permission bypass, no statutory ID in a log, no personal data to a model**. In every load in the browser and every HTTP test the note text never reached the employee. D-1 is a UI exposure of an empty Activity frame and an open comment box, not of note data. I am calling it P1 because AC-37/39 and the agreed design promise the opposite, not because data leaks.

A side fact worth a decision, not a defect of this slice: the employee's open comment box means an employee could type a comment on their own slip that HR then reads (R1 family in 03, "employee comment by API", not covered). Hiding the box (D-1 fix) removes the easy route; the API route stays.

## 10. Human checklist (not automatable here)

Rules for these cases: Desk (not the employee portal) for all of them; the screen is the Salary Slip form. Use made-up people only. Each case has a Result box.

**How to reach the Salary Slip form (used in every case below):** open `https://dev.alvoraa.co/login` (after the dev deploy, on Surbhi's word), sign in, then in the address bar type `https://dev.alvoraa.co/app/salary-slip` and press Enter. In the list, click the slip's name. (Left menu: **Payroll**, then **Salary Slip**.)

**Setup for H1 to H4:** one employee with a login and a draft slip; HR Manager login for the same company; at least one note on that slip. How to make one: as HR Manager open the slip, click the box "Type a reply / comment", type "test note", click **Comment**. A tester who cannot make a slip asks the System Manager.

- **H1. Employee opens own slip (re-run after the D-1 fix). Desk.** Sign in as the Employee. Open the slip by pasting its address (`/app/salary-slip/<name>`) into a fresh browser tab, not by clicking from the list. You should see: the slip's figures, and under them **no** "Comments" heading, **no** box saying "Type a reply / comment", **no** "Activity" heading, **no** lines like "created this". It is a Fail if any of those appear even for a moment. Why it matters: an empty Activity frame tells the employee that hidden notes exist, and the box invites a comment HR would read. Result: Not run.
- **H2. HR sees the hint. Desk.** Sign in as HR Manager, same address route. Open a draft, then a submitted, then a cancelled slip. You should see directly under the box "Type a reply / comment" one grey line: "Notes here are visible to HR only. The employee cannot see them." once, not twice. It is a Fail if it is missing, doubled, or shown to the employee (H1). Result: Not run.
- **H3. Raw server reply as the employee (AC-53, OPS-17). Desk, browser developer tools.** Sign in as the Employee, open the slip, press F12, click **Network**, reload, click the request named `getdoc`, then **Response**. You should see no note text, `comments` empty, `versions` empty or without HR's edits, no `_comments` text, no words "visible to HR only". As HR the same request shows all of them. Write down tenant, image tag and time. Result: Not run.
- **H4. Another person's slip, and an Employee Advance (AC-54, OPS-19). Desk.** As the Employee, paste the address of a colleague's slip. You should see Frappe's "Not Permitted" page naming no person or amount. Then open the employee's own Employee Advance that has a comment: the comment still shows. Result: Not run.
- **H5. Auto follow (after the D-2 fix). Desk.** As a user who holds HR Manager, open **User** (search "User" in the awesome bar), your own record, tick "Auto follow documents that you create" (needs "Document follow notify" ticked first). Create a Salary Slip for yourself or ask the System Manager to run payroll for a company that includes you. You should see the slip saved with no error. It is a Fail if a red "You cannot do this for this salary slip." appears. Put the tick back afterwards. Result: Not run.
- **Release read-backs, not run by anyone yet:** AC-52 (a to e, read-only counts per site: slips with non-empty `_comments`, Document Follow rows on Salary Slip, Website Manager and System-Manager-only holders, roles with read on Salary Slip/Comment/Version, tenant Print Formats), AC-55 and OPS-26 (same image tag in every app container, new lines present), AC-57 (previous tag exists, no payroll or Deploy running, ships before DTC's first payroll), OPS-18, 20, 21, 22, 23, 27, 28, 29. Cadence: once per deploy. **These are untested controls, not covered.**
- **Not automated, still open:** the PDF and ESS Pay screen unchanged (AC-46 PDF, PRIV-2); a real socket for the live room (spec said no); whether `log_refusal` writes a file line (ALV-391); the Frappe-upgrade risk R1 (a new door appears): only the doors the tests call are covered.

## 11. Extra cases I added, and what I removed

Added in `test_slip_notes_186.py`, class `TestQa186` (4 tests): the auto-follow side effect (red, D-2); AC-32 Employee Advance room; AC-46 `get_payslip` payload; AC-49/50 over HTTP. Added `docs/.../browser-gate/` (fixture, Node driver, two screenshots, README).

Subtract pass: I deleted nothing of the engineer's. I considered removing `test_ac26_...` and the 181-banner test as too thin, and kept them with their weakness named, because the neighbour suites carry the real proof. I did not add a test framework, runner or helper library. The Node driver is outside the Python suite and not in CI.

## 12. Housekeeping

- `fetch origin dev`: two new commits came in, `206331fbd` (slice 098 pin test, one line in `test_joiner_098_pins.py`) and `77cec2558` (slices 178 and 180 documents). **None touches slice 186 code or hooks.** I did not rebase, so the code I tested is the code at `e5d6f5d45`. The engineer rebases before push.
- Stack: a176 only. Not touched: hrlocal-*, alv642-*, vid100-*, e2e603-*, a177/a178/a179-*, dev, production. No push, no deploy, no `bench migrate`, `build` or `clear-cache`.
- Left behind on a176: browser-gate users keep their random password (test_site only); the T186 slips were not wiped by me, the next test's setUp wipes them; the scratch breaking script `/tmp/brk.py` and `/tmp/gate_fixture.py` inside a176-bench (root-owned copy that I could not delete; harmless). Containers started and stopped: nginx proxy `t186-proxy` (removed), `bench serve` (stopped). The a176 containers themselves are still up (they were up before me).
- Site schema: from this worktree's code at `e5d6f5d45` (the a176 mounts). No other branch's schema.

---

# Round 2 (18 Dec 2026): re-test after fix round 1 (commits 440f9d3ae, 5b31f20fc)

Stack a176 / `test_site`, schema from this worktree's code (bench mounts it). One run at a time, RQ queues 0 before and after. Everything below I ran myself today.

## R2.1 Verdict: **PASS.** D-1 and D-2 are both fixed. No new defect.

| Defect | Result | Evidence |
|---|---|---|
| D-1 first-load Activity footer | **Fixed (Proven)** | Browser gate, 12 of 12 loads pass (below). With the old JS put back, the same gate fails (4 of 4 loads, footer and Comments box shown to the employee). |
| D-2 slip save fails with auto-follow | **Fixed (Proven)** | `TestQa186` auto-follow test passes; with the override switched off it fails 2 errors (payroll role, HR's own slip) with `FollowRefused`. A real Payroll Entry run works (R2.3). |

## R2.2 D-1: browser gate re-run by me (my own run, not the engineer's numbers)

Driver `browser-gate/cdp186.mjs` and `gate_fixture.py` (unchanged), fresh Chrome per load, one sample per animation frame, made-up people. Served JS checked to contain the new wrapper. 12 loads: employee and HR, docstatus 0, 1, 2, each throttled (600 ms, 120 KB/s, CPU x6) and not throttled.

| | Employee (6 loads) | HR (6 loads) |
|---|---|---|
| Frames with Activity footer visible | **0 in all 6** (277 to 1356 frames each) | visible in every frame after the form shows |
| Frames with Comment box visible | 0 | same frames as the footer |
| "Activity" word in the final page | none | present |
| Hint element | 0 in the page | exactly 1 in the page, visible in every frame the footer is (e.g. 423 of 423, 262 of 262), text "Notes here are visible to HR only. The employee cannot see them." |

One slow HR docstatus-2 load had only 498 frames (a slow browser run); it still showed 92 footer frames, 92 hint frames, 1 element. Not a fault.

**Break-test:** I put the old JS (`cf6ff3ba8`) back in the file (committed state first, restored with `git checkout` after; `git status` clean after), cleared the cache, ran the gate on docstatus 0, 4 loads: employee footer visible in 425 of 1356 and 260 of 277 frames, Comment box visible in the same frames, hint never shown to HR. So the gate does reach the defect and does fail without the fix.

Node tests (`TestBrowserFile`, 7 tests) with the old JS: **4 of 7 fail** (ac40, ac37, reused form, load-twice). With the fix: 7 of 7 pass.

Not checked in the browser: grey and 12 px by eye (screenshots exist in the scratchpad only), Hindi, dark theme, a phone-width Desk, the 181 banner beside the hint.

## R2.3 D-2: override and a real Payroll Entry

- **Clash check (Ran it):** `override_doctype_class` read in hrms, india_compliance, crm, lms, helpdesk and alvoraa_portal on a176. Only this app overrides Salary Slip (hrms: Payment Entry, Project; india_compliance: Customize Form). A new slip's class at runtime is `alvoraa_portal.overrides.salary_slip.AlvoraSalarySlip`.
- **Real Payroll Entry (Ran it, throw-away script, made-up people, using the 085 company, salary structure and the app's own slip calculation, auto-follow on for the user):**

| Run | Override on | Override switched off (in process) |
|---|---|---|
| A. payroll-role user (not HR) runs `create_salary_slips_for_employees` for 3 employees | **3 of 3 slips, Payroll Entry Submitted, 0 follow rows** | **0 of 3 slips, whole run fails**, Error Log "Salary Slip creation failed", `FollowRefused` |
| B. HR Manager runs Payroll Entry's `create_salary_slips()` incl. own slip | **3 of 3, Submitted; follow rows on the 2 others' slips, none on own** | script stopped here (Payroll Entry rolled back by run A) |

So without the fix, one such user would have stopped a whole payroll run; with it, the run completes. (B-off not captured: run A's rollback removed the entry first. A shows the break clearly.) Manual follow refusal: ac33/34 and the follow-row test are still green.
- Gap in the test (P4): in `test_auto_follow_...` the System Manager row never fails even with the override off, so only 2 of its 3 subtests can fail. Harmless.
- Not run: Payroll Entry queued (more than 30 employees, worker). The same class and the same insert run there, but I did not run it. a176 has no worker.

## R2.4 Test counts (today, both batch summaries read)

| Module | Result |
|---|---|
| `test_slip_notes_186` | Ran 11 OK (Node batch, incl. 7 browser-file tests); Ran 42 OK. **53 of 53** |
| `test_recovery_limit_181` | **Ran 51 OK; Ran 26 OK** (both batches read) |
| `test_held_day_085` | Ran 52 OK. The missing script was copied into a176's `scripts/` for the run and the folder removed again (checked gone). |
| `test_held_slip_085` | Ran 1 OK; Ran 7 OK |
| `test_salary_slip_history_487` | Ran 9 OK |
| `test_advance_access_095` | Ran 27 OK |
| `test_portal_security_010` | Ran 45 OK; Ran 5 OK |

**Not run:** the full alvoraa_portal suite (many hours at this speed; held_day_085 alone took about 20 minutes; belongs in CI); `test_advance_qa_095`, `test_punch_fix_location_alv475` (engineer ran them green in round 1, I did not repeat); Payroll Entry through a worker; PDF and ESS Pay screen; a real browser on a phone.

## R2.5 Housekeeping

Proxy container and `bench serve` stopped; fixture and gate files removed from a176 (the root-owned `/tmp/brk.py` and `/tmp/gate_fixture.py` are gone, removed as root inside a176). `probe1.py` and `probe2.py` are still in a176 `/tmp`; not mine, left alone. My throw-away users, role rows (Custom DocPerm for the test role), slips and Payroll Entries are deleted. No repo file was changed except this report (the JS break-test file was restored, `git status` clean). The 085 company, employees and holiday list stay on test_site as after any normal run.

## R2.6 Still open

- Prototype wrapper on Frappe's footer class: re-read `footer.js` after every Frappe upgrade (engineer already lists it).
- Pre-release read of how many tenants have auto-follow on for a payroll role (AC-35). Not checkable here.
- Human checklist from section 10 still applies (hint look, Hindi, phone width).
