---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-22
risk tier: 1 (ends a person's login, phone attendance and pay date; personal data)
read: worktree .claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions. Code read at 599e7857 (diff e6b5af8e..599e7857). HEAD moved to 380c0a4b during the review; that commit changes only 07-devops-inputs.md, so the code reviewed is the code at HEAD.
pinned sources read: ERPNext v16.36.0 and Frappe v16.35.0 (deploy/Dockerfile:74-75), public tags, files fetched to a scratch folder
---

# 06 · Security and privacy review: "Mark left" from the absent tile

## Verdict: PASS. No Blocker, no P0, no P1.

Every SEC and PRIV item from 01c, and her Q1-Q3, is met in the code. Four are only **partly proven by tests** (SEC-6, SEC-7, SEC-8, and PRIV-3's log row). Each one is named below with what is missing. None is a code fault.

**Note first: I wrote the 01c this review checks against** (lesson 6). The code was written by the engineer and tested by an independent test round, but the requirements and this check came from the same agent. A second reader for section 1 would be good. I recommend the technofunctional reviewer reads it.

**Bad news first.**

1. **Three notes in the repo say the login stays on after Left. They are wrong** for the normal save this slice uses (section 4). ERPNext switches the login off. I have not edited them; that was the brief.
2. **One residual risk has no owner yet:** HR can tick "notices were sent" without sending them. 01c section 8 left it "Not yet: Surbhi". It needs her name and a date (section 6).
3. **App-wide, not caused by this slice:** when any call crashes with a server error, Frappe saves a crash record that includes the local variables of the code. For this call that can include the person's name. It is outside this slice, so I list it as a worry with a suggested ticket, not a finding against 197 (section 5, W1).

Labels: **proven (code)** = I read the line. **proven (run)** = the test report shows a run I could check against the test file. **inferred** = worked out from what I read. **not checked** = said so. I ran nothing myself: no site, no dev, no production.

## 1. SEC and PRIV items

| # | What must be true | Code (file:line) | Test (04-test-report.md) | Result |
|---|---|---|---|---|
| **SEC-1** | Only HR who confirm leavers can mark left; a manager never can | `absent_without_leave.py:533-535`: refuses unless `_who()` says `"hr"` **and** `_is_confirmer()`. `_is_confirmer` at `:384-392` needs the setting's role and a place in `eligible_confirmers` (`settings.py:903-922`, which also needs HR User, HR Manager or System Manager, `settings.py:740`). `_who` (`:104-131`) refuses Guest, Administrator, any System Manager, and anyone with no **Active** Employee record. POST only (`:517`). The manager's button calls only `send_leaver_report`, which writes no status | `test_who_may_not` (manager, HR User, System Manager, Administrator, Left HR, plain employee, Guest: all refused, status Active; confirmer works). `test_confirm_role_is_read_each_time` break-tested by the test round. `test_post_only`. The manager's own REST save of Left: left to the ALV-266 tests (23 OK); the test round removed a new one because stock permissions refuse first | **Met** |
| **SEC-2** | The server decides whose record it is; out of scope, switched off and made-up ids get one sentence naming nobody | `:546-549`: one lookup with `_who`'s conditions plus `name = employee`. The conditions hold the caller's companies **that have the switch on** (`:118-124`, conditions at `:124`) and a store HR's branches (`permitted_employee_filters`, `access.py:297-331`). Every miss gets `not_here`, which names nobody (`:538`) | `test_scope_matrix` (other company, a switched-off company, another branch, a made-up id: the same exact sentence; in-scope works). `test_box_off_refused` | **Met** |
| **SEC-3** | Not yourself; not a person you reported yourself | (a) `_who` adds `name != caller` (`:124`). (b) `:563-565`: `open_reports_by([employee])` reads only ToDos `assigned_by` the caller (`leaver_report.py:216-230`) | `test_nobody_marks_themselves`, `test_raiser_cannot_confirm` (second confirmer works), `test_lone_hr_marks_directly` (added and break-tested by the test round) | **Met** |
| **SEC-4** | Still on the list at that moment; a list that failed is a refusal | `:575-581`: `lists_for` again for this one person; `None` refuses | `test_on_list_recheck_and_a_failed_list` | **Met** |
| **SEC-5** | Tick, date, not future, not before joining, no work after it, no open request after it | Tick `:541-543`. Empty or bad date `:554-559` (empty is refused before `getdate`, which would read it as today). Future and joining `:567-572`. Punch, worked day, open leave or fix request `:497-514` and `:583-593`. No 31-day limit for HR | `test_tick_and_date_required`, `test_date_rules` (40 days back works), `test_punch_after_date` (a punch this morning), `test_worked_day_after_date`, `test_open_request_after_date` | **Met** |
| **SEC-6** | No Left without the note: note first, then the normal save; nothing hides a failure | `:608-613`: `add_comment` (`:610`), then `doc.save()` (`:613`). The `try` at `:612-627` re-raises every error. No savepoint, no commit of our own (also checked by `test_no_bypass_and_the_order`). The chain that makes the order matter is real in the pinned source: `employee.py:172-178` and `:300-309` (ERPNext) → `user.py:231` and `:379-380` → `auth.py:367-378` → `sessions.py:49-50` and `:97-98` (`frappe.db.commit`) | (a) `test_note_fails_nothing_saved`. (b) `test_refused_save_leaves_no_note`. (c) **proxy only**: `test_note_and_left_are_written_before_the_login_step` checks the note and Left are written when ERPNext reaches the login step. A real web request with a live session and a failing later hook was **not** run | **Met in code; partly proven** |
| **SEC-7** | Two presses at once: one Left, one note, a clean second answer | `:561-562`: `get_doc(..., for_update=True)`, then "already marked as left" | The test round's two-connection script: with the lock, "already marked as left"; without it Frappe's own timestamp check still kept one Left and one note. **A script, not a repo test.** `test_second_press_says_already_left` covers the sentence only | **Met; proven by a script, no lasting test** |
| **SEC-8** | The document's own save, no bypass, and a read-back | `doc.save()` `:613`; no `ignore_permissions` in the new code (0 added outside tests, counted from the diff); `has_permission` write check `:604-605`; read-back `:631-634` | `test_silent_revert_is_caught` (mocks the read, does not remove a real level-2 right). `test_happy_path_and_what_a_left_save_does`: login disabled, open report closed. **Sessions removed: not tested** (in-process tests have no login manager, so ERPNext's sign-out is skipped) | **Met in code; partly proven** |
| **PRIV-1** | The note's exact words and nothing more | `:609-610` and `TICK` `:480`. A fixed sentence and a date; no reason, no count, no reporter | `test_exact_text_and_who` (exact text, owner is the HR user, banned words absent) | **Met** |
| **PRIV-2** | Reporter line to confirming HR only, for rows already on their list | `_add_actions` `:395-417`: ids come only from the rows being returned; reporter details only when `can_mark_left`. A manager gets `reported: true` only (`open_reports_by` is the caller's own). `open_reports_about` has one caller (`:408`, grep) | `test_hr_row_reporter_line_and_nobody_else_gets_it` (HR User, manager, other-company HR get no key), `test_manager_row_reported_flag_only`, `test_button_only_for_confirmers` | **Met** |
| **PRIV-3** | No personal data in logs or stray messages; ERPNext's HTML caught | Refusals go through `access.refuse` (`:487-491`), which logs user, endpoint, doctype, employee id and rule only (`access.py:71-98`). D1: `still_report` counts first (`:595-603`); if ERPNext still raises, `clear_messages()` drops its HTML list of names and our count sentence is thrown instead (`:614-618`). D2 log: `:619-627`, employee id, company and the error's class name, never the message. No new email, bell or push | `test_nothing_personal_in_logs` (security lines and the D2 log call, by mock). `test_still_reporting_count_and_the_race` (forces ERPNext's error; no `<`, no names in the answer or the message log). `test_no_new_message`. **The D2 row actually appearing in the Error Log list: not checked** (needs dev, OPS-10). See W1 for Frappe's own crash record | **Met for our code** |
| **PRIV-4** | After a failure, tell HR the truth | `portal.js:13209`: our refusals (PermissionError) show their own sentence; any other server sentence, a crash or a lost answer adds "It may already have been saved". 10 s give-up `:13195` | DOM test `portal_absent_197_test.js:208-228` (refusal, crash, lost connection, other sentence); seen live at the 10 s give-up | **Met** (small gap: M2) |

### Her decisions, 22 Dec 2026 (01c section 9; 00-impact-analysis "Her approval")

| # | Decision | Code | Result |
|---|---|---|---|
| **Q1** | Only the "who confirms a leaver" setting gets Mark left; an HR User sees the list without the button | Server: `:533`. Screen: `portal.js` `awRowHtml` draws the button only when `can_mark_left`. Test: `test_button_only_for_confirmers`; seen live | **Met** |
| **Q2** | The sheet says "Anil can no longer sign in, and phone check-in stops." | `portal.js` `awMarkPaint`, the sentence after the tick. Login part: true (section 4). Phone part: slice 013's hook, **inferred, not re-read** | **Met** (true except in the rare D2 case) |
| **Q3** | Desk left as is, gap accepted by her | No Desk change; `test_adds_only_the_call` (no hook line) | **Met; accepted 22 Dec 2026** |
| **D1** | Catch ERPNext's HTML "still reporting" message | Above, PRIV-3 | **Met** |
| **D2** | Accept the rare "Left but login back on" case with an error-level log of id and company only | `:619-627`. No name: the message holds `employee`, `row.company` and `e.__class__.__name__` only. Frappe adds request details (`error.py:149-150`, `form_dict`: id, date, tick) and the user id; no name. Written with `defer_insert` so it survives the rollback | **Met in code.** Row flush on dev not checked |
| **D4** | Empty date refused on the server | Mark left `:554-559`; manager report `leaver_report.py:139-146` | **Met** (`test_absent_197_report`, `test_tick_and_date_required`) |

## 2. Findings against the code

No Blocker. No Major.

| # | Level | Finding (actor, state, path, result) | File:line | Label |
|---|---|---|---|---|
| **M1** | Minor, P3 | **"Nothing was changed" can be wrong in one odd tenant setup.** A confirmer whose role can write `status` but not `relieving_date` presses Mark left on a person with a live session. Frappe quietly puts the old date back, status Left goes through, the sign-out commits, then the read-back fails and says "Nothing was changed". The person is Left. Our own scheme puts both fields at level 2 together (`employee_field_rights.py:56`), so it needs a hand-made permission row that splits them. DTC has hand-made rows (memory note), which I did not read | `absent_without_leave.py:631-634` | inferred, not run |
| **M2** | Minor, P3 | **A late hook that raises a PermissionError after the sign-out commit shows its sentence without "may already have been saved".** HR may think nothing happened while the person is Left. Needs a live session and such a hook; the engineer did not audit the 11 `on_update` hooks (00 section 3) | `portal.js:13209` | inferred |
| **M3** | P4 | The D2 log line is also written for an ordinary refusal inside the save (any `ValidationError` from a validate hook), when nothing was saved. Noise in the Error Log, no personal data | `absent_without_leave.py:619` | proven (code) |
| **M4** | P4 | The re-raise after `still_report()` (`:618`) is very unlikely to be reached: in one transaction both reads see the same rows. If it were reached, the HTML list could reach the response's `exception` field for a System User **only** when System Settings allow tracebacks. The portal does not show that field (`portal.js` `gpErr`) | `absent_without_leave.py:618` | inferred |
| **M5** | P4 | The reporter's login id (an email) is shown to confirming HR when that user has no full name (already in 04 finding 2) | `leaver_report.py:249` | proven (code) |

**Checked and fine:**

- **XSS.** Every name, store, company, reporter and server sentence goes through `esc()` (`portal.js:338-342`), after `drT`. Attributes are double-quoted, and `esc` escapes `"`. Inline handlers carry no data. The note is a fixed sentence. DOM test with `<img onerror>` in a name and in a refusal. **Proven (code and run).**
- **Name in refusals.** Every refusal before the person is found in scope names nobody: tick (`:541`), missing id, out of scope (`:538, 545, 549`). A name appears only after the in-scope lookup, to HR who already see that row. **Proven (code).**
- **Company scope.** No path reads a person before `_who`'s conditions are applied. The tile's extra data (`_add_actions`) uses only ids from rows already returned. I grepped for other callers of `open_reports_about` and `_is_confirmer`: one each (lesson 2). **Proven (code).**
- **Leavers (lesson 3).** `_who` reads the caller's Employee with `status = "Active"` (`:109`). **Proven (code).**
- **No new surface.** One new endpoint, one helper, no field, DocType, hook, job, cache, export or message. 0 new `ignore_permissions` outside tests. **Proven (code; `test_adds_only_the_call`, `test_no_new_message`).**

## 3. What must exist for these controls to be seen working (lesson 1)

On any site, nothing here shows unless **all** of these are true:

- a Company with the "Absence Follow-up" tick **on** (off by default, slice 194);
- an HR login with an **Active** Employee record, a Company permission for that company, the confirmer role (HR Manager unless changed), and **no** System Manager role;
- people with 7 or more counted working days absent.

Without them, "no Mark left presses" and "0 rows" mean nothing. For the D2 check after a release (OPS-11), the count "Left with an enabled login" is only meaningful once someone has pressed Mark left on a person with a live session. **Which tenants meet these on dev: not checked** (no live reads, per the brief).

## 4. The wrong "login stays on" lines

**They are wrong for a normal save. Proven (code), pinned source.**

- ERPNext v16.36.0 `employee.py:172-178`: `on_update` calls `update_user_status()` when the Employee has a linked login.
- `employee.py:300-309`: if the status is anything but Active (Left, Inactive, Suspended) and the login is enabled, it sets `enabled = 0` and saves the User.
- Our override keeps that call: `alvoraa_portal/overrides/employee.py:68-77`.
- Frappe v16.35.0 `user.py:379-380`: a disabled User's sessions are cleared, in a web request.
- The browser test saw it: a real press left the login disabled (04, AC-55).

| Where | What it says | Verdict |
|---|---|---|
| `docs/slices/194-absent-without-leave-tile/01c-security-privacy-requirements.md:166` | "ERPNext does not disable a leaver's login (lesson 3)" | **Wrong** for a document save with a linked login. 194's own control (Active-only `_who`) is still right to keep |
| `docs/slices/197-absent-tile-actions/01-product-brief.md:36` ("Login on Left" row) | "01c SEC-6 says ERPNext does not disable the login. I did not re-verify it." | **Wrong.** The brief also misquotes: 197's 01c says the opposite (bad news 2) |
| `.claude/agents/hrms-security-privacy-engineer.md:225` (lesson 3) | "ERPNext does not disable a leaver's login." | **Wrong as written.** The practical rule under it still matters: a login stays on when the status is changed **without** a document save (`frappe.db.set_value`, SQL, some imports), when no login is linked to the Employee, while the status stays Active until a future relieving date, and in this slice's D2 case. A suggested wording: "ERPNext disables the login only when the Employee is saved with a non-Active status and a linked user. Any other route leaves it on, so 'who am I' helpers must still filter on Active." |

Note: the reverse is also true at `employee.py:306`: saving the person back to Active switches the login on again. The success sheet's undo advice relies on that.

## 5. Worries (not findings: I cannot yet write the full scenario as proven)

- **W1 · App-wide: Frappe's crash record keeps local variables.** When any call ends in a server error (500), Frappe writes an Error Log row with a traceback that lists each frame's variables (`app.py:448-449` → `error.py:168-175` → `utils/__init__.py:315-326`, `traceback_with_variables`, which hides only password-like keys). For this call that would include `row` and `first`, the person's name. Error Log is a System Manager screen. This is Frappe's normal behaviour for every endpoint, and this slice does not cause it, but it means "nothing that names a person is ever logged" (module docstring, `absent_without_leave.py:19`) is true for our lines only. **Inferred from the source, not run.** Suggest a ticket: decide whether to accept it app-wide, or limit who reads Error Log and how long it is kept.
- **W2 · Which `on_update` hooks can raise after the sign-out commit.** This decides how often D2 and M2 can happen. Not audited by anyone (00 section 3). Not checked.
- **W3 · The security log sink.** The refusal lines go to `frappe.logger("security")` at INFO (`access.py:62-68`). Whether that file is written and kept on dev and production: not checked.

## 6. Residual risk

| Risk | Owner | Accepted |
|---|---|---|
| **HR ticks "notices were sent" without sending them.** We record the claim, not the letters | Employer, by counsel's rule; product decision Surbhi | **Owned by the company (the employer using the feature), her decision 23 Dec 2026** |
| Rare: person is Left with the note, but the login is back on after a late hook failure (D2) | Surbhi; the read-only count after each release (OPS-10, OPS-11) is DevOps's | Yes, Surbhi, 22 Dec 2026 ("approve, go with your recommendations") |
| Desk can set Left with no tick and no note (Q3) | Surbhi | Yes, Surbhi, 22 Dec 2026 |
| One HR person can mark left alone | Surbhi | Yes, 21 Dec 2026 |
| Wrong person marked: login, phone and pay stop until HR fixes it in Desk | Surbhi | Yes, 21 Dec 2026 |
| SEC-6 (c), SEC-7 and the session part of SEC-8 had no lasting repo test. **Now covered** (23 Dec 2026) by `test_absent_197_real_request.py`: `test_sec6c_sec7_sec8_real_request_with_live_session`, `test_sec6c_a_later_hook_fails_after_the_sign_out_note_and_left_both_stay`, `test_sec7_two_hr_people_at_once_one_left_one_note`. Break-tested (note moved after the save, hooks bypassed, lock removed); see `04-test-report.md` round 4 | Test automation engineer | **Closed**, pending review |
| W1, Frappe's crash record holds names (app-wide) | Surbhi | Not yet. Suggest a separate ticket |

**Labels on what is left behind:** M1, M2 are **acceptable simplifications** (rare, wording only, the record is still correct and visible). The missing lasting tests are **temporary debt**. Nothing here is dangerous debt.

## 7. Not checked

- Anything on a running site: dev, production, or a local bench. I ran no test.
- The 15 engineer break-tests (the test round did not repeat them either).
- Which roles and hand-made permission rows each tenant holds (M1).
- Slice 013's phone block on Left (Q2's second half).
- Whether production runs exactly the pinned versions.
- The baseline's DPDP table is past 90 days (verified 24 Aug 2026). This slice's obligations come from counsel's answers of 21 Dec 2026 (`09-counsel-answers.md`), so I did not rely on it.

**Subtract pass:** I removed a repeat of the test report's AC table, a section on CSRF (Frappe's standard check, nothing new here), and a proposed new test for the manager's REST save (the test round already showed it tests Frappe, not us).
