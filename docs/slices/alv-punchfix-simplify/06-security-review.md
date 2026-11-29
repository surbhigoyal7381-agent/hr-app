# Missing-scan fix, simpler · Security and privacy review, RELEASE 1

## Round 2 · 29 Nov 2026 · re-review of the fixes (`8cef4042..76b675c6`)

Same reviewer, same caveat as round 1: I wrote the requirements I am checking (lesson 6).

**What I read and ran.** Branch `slice/alv-punchfix-simplify` at `76b675c6`, the fix diff only (`punch_fix.py`,
`register_notice.py`, `attendance_correction.py`, `portal.js`, the two test files) and section 0000 of `03`.
Frappe 16.35.0 source read inside `pfs-bench` (`base_document.update_if_missing`, `_validate_selects`).
Run on the `pfs` stack (`pfs-bench`, `pfs-db`, `pfs-redis`, site `test_site`, this worktree mounted):
- `test_punch_fix_simplify`: **39 run, OK**.
- `test_punch_fix_simplify_qa`: **20 run, OK** on a clean second run. The first run had 1 error; I did not capture which, because my command kept only the summary. **Inferred, not proven:** it was a lock wait left by my probe, which ran just before it and hit three lock waits of its own.
- A throwaway probe (scratchpad only, never in the repo, rolled back), built on the slice's own test fixtures,
  as the test employee, the test HR User and Administrator. Its results are quoted below as "probe".
Not run by me: 085, 086, 087, 088 suites and the JS suites (the engineer's runs in `03` §0000 only).

### Verdict, round 2

**No stop-the-line (P0) finding. No Blocker.** All five round 1 findings are closed.
**One new Minor (m4, P2): HR and Administrator can still put a second time on a request by EDITING one
they filed.** That gets round Surbhi's 29 Nov decision D-B ("anyone else is refused, Administrator
included"). Proven by running it. Fix is one condition.

| Count (01c items, release 1) | Items |
|---|---|
| **Met: 12** | SEC-1, SEC-2, SEC-3, SEC-5, SEC-6, SEC-7, SEC-8, SEC-9, SEC-10, PRIV-1, PRIV-2, D11.6 |
| **Partial: 0** | |
| **Not met: 0** | |
| Not in release 1 | SEC-4 |
| New decision, not in 01c | **D-B: partial** (m4) |

### R2.1 · The round 1 findings

| Finding | Closed? | Evidence |
|---|---|---|
| **M1** status rewritten through REST | **Closed** | `punch_fix.py:488-494`: on an edit the stored `alvoraa_review_status` is put back; on insert Declined, Withdrawn or Approved become Waiting. It sits before the punch-fix early return, so it covers every Attendance Request on a migrated site. Test `test_the_employee_cannot_reopen_a_request_through_rest` (`tests/test_punch_fix_simplify.py:389`), Withdrawn and Declined, passed in my run. Probe: a full-document `frappe.client.save` of a Withdrawn request with status Waiting left it **Withdrawn**. |
| **M2** HR strips the times | **Closed** | `punch_fix.py:642-654`: the "ordinary request" exception now holds only when `frappe.session.user == login` (the employee). Test `test_hr_cannot_strip_the_times_off_an_employees_request` (`:401`) passed. |
| **m1** second time not in `CONFIRMED_CONTENT` | **Closed** | `punch_fix.py:68` adds `SECOND`. `register_notice.py:229` reads it behind `second_ready()`, `:582` prints a second sentence, `:559` leaves an empty second time out of the fingerprint. Tests `:431`, `:443`, `:453` passed. The fingerprint test compares with the old formula, so old signed rows keep their hash. |
| **m2** HR rewrites the reason | **Closed** for everyone but the employee | `explanation` is in `asks()` when the saver is not the employee (`punch_fix.py:642-647`). Test `:416` passed. The employee may still edit it (Surbhi, for 087). That is safe: the edit changes `modified`, so the seen token HR holds no longer matches and an approval from an old card is refused (`attendance_correction.py` decide, the `seen` check). |
| **m3** test gaps | **Closed** | SEC-1: `:468` reads the line from `security.log`, the file, and checks the reason is not in it. SEC-5: the JS test calls `acPfDecide` and checks the payload carries `seen`. It does not click the card's button, but the button passes `seen` (`portal.js:7576`) and a missing token is refused by the server, so a broken wire fails closed. SEC-6: `:382` (12:03 accepted, 12:02 refused). |

### R2.2 · Can M1's status lock be got round?

Checked door by door. **No way round found.**
- **A different field.** The status is the only field the queue, SEC-8 and the overlap rule read. Every writer of it uses `db_set` (`attendance_correction.py:259`, `:272`, `:1318`, `:2120`; `punch_fix.py:1266`, `:1416`), so the restore cannot swallow a real decision. `decide` saves the status unchanged ("Waiting") and `on_submit` writes "Approved".
- **`db_set`.** Not reachable from a client. No whitelisted method in the app writes the status except take back (Waiting to Withdrawn) and decline. None moves a request back to Waiting.
- **Another whitelisted method.** `frappe.client.set_value`, `save`, `bulk_update` and the Desk save all call `validate`. Probe: `set_value` and full `save` both left the status as stored.
- **A submitted request.** The field is not `allow_on_submit` (`attendance_correction.py:194-198`), so Frappe refuses a change after submit.
- **Residue (P4).** An insert with status `""` is stored as `""` (probe). Frappe fills a default only when the value is `None`, and skips the option check for an empty value (`base_document.py:315-317`, `:1106`). Every reader treats `""` like Waiting, and SEC-8 counts it, so it fails safe. Tidy-up: on insert always write "Waiting".

### R2.3 · Does the odd-day button open a new server path?

**No.** D-A changes `portal.js` only (`acPfPaint`, `acOwnStatus`, `acOwnWorked`). The button sends one time through the existing `send`. The server rules for one time did not change: the even-count rule and the repeat window (`punch_fix.py:572-583`), `day_state`, SEC-1. The test `test_an_odd_day_that_is_not_held_takes_one_time` (`:357`) shows the server already accepted it. The button only makes an existing door visible. HR still approves each one from the card.

D-C (a leave day is not short): `can_be_short` (`punch_fix.py:270-273`) reads `leave_application`, which `DAY_FIELDS` does select (`:286-288`), so the server check is real and not always false. The month list uses `att.leave_type`, which is a different field. The server stays the authority, and the test covers the panel, the list and the server.

### R2.4 · New finding

#### m4 · Minor, P2 · HR and Administrator can turn a one-time request into a two-time request by editing it

**Who, state, path, result (proven by running it, probe on `test_site`).** The test HR User files one time
(12:40) for an employee's held day, which is allowed. HR then saves the same request with
`alvoraa_missing_time_2 = 13:10`. **Accepted.** A second HR approved it from the card: **two check-ins
written, status Approved.** Administrator: the same edit was accepted too.

**Why.** The D-B check sits behind `doc.is_new()` (`punch_fix.py:545-547`). `_refuse_a_changed_time`
covers only requests the employee filed (`:639`). `_refuse_edit_by_others` lets HR and Administrator through.
A manager's edit is still refused, because `SECOND` is now in `CONFIRMED_CONTENT`.

**Harm.** This breaks Surbhi's 29 Nov decision, not counsel's condition. The change is on the record:
HR filed it, so it reaches the notice, now with both times (m1 fix), and the Confirm is cleared. Pay effect
for HR: none on a held day, because an odd count plus two is still odd, and HR can file only on a held day.
Administrator can file on any day, so Administrator can produce a paid two-time fix this way. Treat
Administrator as a break-glass account, not a user.

**Fix (one condition).** Drop `doc.is_new()` from the D-B check and refuse when there are two times, the
saver is not the employee, and the request is new or `SECOND` changed:
`len(types) == 2 and filer != login and (doc.is_new() or doc.has_value_changed(SECOND))`.
HR's approval save does not change `SECOND`, so it stays green. Test: HR and Administrator add a second
time by edit and are refused. The employee's own two-time request is still approved. Break it once.
**Owner:** `hrms-fullstack-engineer`, or Surbhi accepts it in writing.

### R2.5 · Worries and side effects (no finding)

- **A wider lock, on purpose.** `asks()` now applies to every request the employee filed, ordinary ones too (`punch_fix.py:651`). HR and Administrator can no longer change the dates or reason of an employee's ordinary request on the Desk. They say no instead. This fails closed. The functional reviewer should confirm no HR flow relied on it. The engineer reports 085, 086 and 088 green; I did not run them.
- **Older than this slice (P4).** The probe showed the employee can write `alvoraa_reviewed_by` and `alvoraa_review_note` on their own Waiting request. A portal decision overwrites both (`attendance_correction.py:2084-2086`). A Desk submit of an ordinary request overwrites the decider but keeps the forged note. Add both fields to the M1 restore when convenient.

### R2.6 · Residual risk (proposed; owner Surbhi; nothing accepted until she says so)

| Risk | Label | Removed by |
|---|---|---|
| m4, D-B can be got round by an HR or Administrator edit | temporary debt | the one-condition fix above |
| `""` status on insert, forged note fields | acceptable simplification (P4) | always write Waiting on insert; restore the two note fields |

**Subtract pass.** I removed a re-statement of the round 1 threat model and the compliance table: neither
changed. Nothing else could go without losing a finding.

---

# Round 1 (kept as written)

Written 29 Nov 2026 by `hrms-security-privacy-engineer`, review mode (`/slice-build` step 5). Risk tier **1**.

**Read this first: I wrote the requirements I am checking.** `01c-security-privacy-requirements.md`
(SEC-1 to SEC-10, PRIV-1, PRIV-2 and the D11 addendum) is my own work. Lesson 6 says the builder must
not approve its own requirements. The code here is the engineer's, so checking it is fair. But nobody
independent has checked whether the requirements themselves are right. **Please have the
`hrms-technofunctional-reviewer` read sections 5 and D11.4 of 01c with that question in mind.**

## What I read, and how

| | |
|---|---|
| Code | worktree `.claude/worktrees/alv-punchfix-simplify`, branch `slice/alv-punchfix-simplify` at `8cef4042`, diff against `origin/dev` `f771f2cb` (fetched 29 Nov: nothing new on `origin/dev`) |
| Framework source | Frappe **16.35.0** and Frappe HR, read from the image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` in a throwaway container with no network |
| Requirements | `01c` (main checkout, untracked; not in the worktree), `02-functional-spec.md` decision list (main checkout), `03-implementation-notes.md` sections 000 and 00, `04-test-report.md` round 2 |
| Run | **Nothing run on a site.** No test, no bench call. Every "proven" below is proven by reading code, unless it quotes the test report's run |
| Site, role | None queried. Roles are reasoned from the DocPerm rows in `attendance_request.json` (Employee: create, read, write, delete; no submit) |

## Verdict

**No stop-the-line (P0) finding. No Blocker.** The slice does what 01c asked on the main paths: the
employee cannot set a scan aside, a sent request is locked, two times only on a real short day, inside
the shift, not in the future, both or neither.

**Two Major findings (P2: fix before release, or accept in writing).** Both are small fixes:

1. **SEC-8 can be got round by a REST edit of the review status** (M1). Root cause is older than this
   slice, but SEC-8 depends on it.
2. **HR can strip the times from an employee's request and approve it as an ordinary "mark Present"
   request from the Desk**, off the notice and with no HR reason (M2). This is a gap in counsel's
   27 Nov condition.

| Count | Items |
|---|---|
| **Met: 8** | SEC-2, SEC-3, SEC-6, SEC-7, SEC-9, SEC-10, PRIV-1, PRIV-2 |
| **Partial: 4** | SEC-1 (test only), SEC-5 (test only), SEC-8 (one door open, M1), D11.6 counsel condition (M2) |
| **Not met: 0** | |
| Not in release 1 | SEC-4 (the 12/24 setting is release 2; nothing built, nothing to check) |

## 1 · Requirement by requirement

| Item | Result | Mechanism in the diff | Test that proves it |
|---|---|---|---|
| **SEC-1** employee cannot set a scan aside, any door | **Partial** (control met, one test weaker than asked) | New request: `punch_fix.py:519-522`, `access.refuse` with rule "SEC-1". Edit of a sent request: `_refuse_a_changed_time` compares the set-aside list (`punch_fix.py:614-636`). Lives in `validate`, so portal, REST and Desk all pass through it | QA `test_sec1_...rest_insert...`, `test_sec1_..._by_editing_it`, and `test_sec1_the_refusal_is_logged_without_the_time_or_the_reason`. Break-tested (04 R2-1). **Gap:** 01c asked for the line to be read back from `security.log`, the file. The test adds a handler to the real logger (`test_punch_fix_087.py:34-55`). That proves the logger level is raised (the ALV-391 trap), but not the file sink. P3 |
| **SEC-2** server decides IN/OUT, screen shows the server's answer | **Met** | `send` has no log-type argument (`punch_fix.py:742`). `derive_many` (`:374-395`) at send, validate, card and apply. Waiting screen draws `log_type` / `log_type_2` from the server (`_second_type`, `:888-892`; P2-1 fixed) | QA `test_sec2_a_log_type_in_the_call_is_not_read` (not break-tested; nothing to remove). QA JS AC-19 now green |
| **SEC-3** what is sent is 24-hour | **Met** | Payload `{date, time, set_aside: "[]", note}` (`portal.js:6610`) | QA JS: five edge times in both clocks, 12:05 AM and 12:05 PM; break-tested |
| **SEC-4** 12/24 setting | **Not in release 1** | Nothing built. `say_time` (`punch_fix.py:238-241`) returns 24-hour for everyone | n/a |
| **SEC-5** HR's card keeps what HR needs | **Partial** (control met, test missing) | Card draws "If approved … still held / not paid" from `card()["after"]`, the filer, "This asks to set aside a punch from the machine", and sends `seen` with Approve (`portal.js:7521-7575`). Server refuses Approve without the right `seen` (`attendance_correction.py:2096-2098`) | Server side: 087 suite. **Gap:** no payload test that the shorter card sends `seen`, and no break test of it (04 AC-23). P3 |
| **SEC-6** no 5-minute server rule | **Met** (a written "no") | No rule added. Server repeat window unchanged, now also between the two times (`punch_fix.py:727-738`) | 087 repeat test. The extra "08:33 is accepted" test was not added. P4 |
| **SEC-7** server bounds a short-day request | **Met** | `_keep_to_what_can_be_added` (`punch_fix.py:556-588`): even result, two times only from the employee, short day from counted scans (`short_day`, `:258-267`, never `working_hours`), inside the shift (`shift_window`, `:270-275`), not after now. Runs on new requests only; edits are refused by `_refuse_a_changed_time`, which now also locks the day (ALV-496) | Eng + QA tests (a) to (f), each break-tested; R2 `test_the_employee_cannot_move_a_waiting_request_to_another_day` now a normal test, break-tested (03 §000) |
| **SEC-8** one two-time request per day | **Partial** | `punch_fix.py:583-588`: refused when a waiting or approved two-time request exists for the day, Declined and Withdrawn left out. **Runs on a new request only. M1 shows a revived old request is never checked** | Eng + QA (approved, declined, REST insert, take back and resend), break-tested |
| **SEC-9** HR sees the cost | **Met** | `card()` returns `asks`, both added punches in `after.punches`, now and if-approved status and hours (`punch_fix.py:1031-1040`). Card marks "typed by the employee, not scanned" and shows the reason (`portal.js:7553-7562`) | Eng `..._card_carries_both_times...` + JS; break-tested ("Asks to add" removed) |
| **SEC-10** both or neither, the record shows both | **Met** | One savepoint around both inserts, rolled back and re-raised on any refusal (`punch_fix.py:1481-1502`). `_snapshot` lists every counted punch | QA `test_sec10_...` (second insert forced to fail: first check-in absent, request still Waiting); break-tested |
| **PRIV-1** no promise about the notice | **Met** | The employee's own send draws no "printed on" line. The three remaining "printed on" lines (`portal.js:6850`, `:7626`, `:17878`) are in flows filed for the employee or by a manager, which do reach the notice; unchanged by this diff | QA JS AC-38, five states |
| **PRIV-2** small free text, honest choices | **Met** | Hint under Other (`portal.js:6739`). Quick choice sent as its English words in `note`. Reason required (`punch_fix.py:766-767`); a reason the database would empty is refused (ALV-436, unchanged) | QA JS AC-15 to AC-17; break-tested |
| **D11.6 counsel condition**: HR cannot change the time, or if it can, the change reaches the notice with an HR reason | **Partial** | Time, second time, set-aside and day are locked for everyone once the employee has sent it (`_refuse_a_changed_time`). `decide` takes no time (`attendance_correction.py:2016-2117`, read in full for the write path). **But the "turn it into an ordinary request" exception is open to every login, HR included: M2** | QA: HR via REST, Desk save, Administrator adding a second time; break-tested |

## 2 · Findings

### M1 · Major, P2 · An employee can get round SEC-8 by rewriting the review status through REST

**Who, state, path, result.** An employee with a login (Employee role holds write on Attendance
Request). Their short day has a two-time request A, waiting.
1. They take A back (portal `withdraw`), or set `alvoraa_review_status = "Withdrawn"` on A with
   `frappe.client.set_value`.
2. They send B, two different times, same day. SEC-8 leaves Withdrawn out (`punch_fix.py:585`), and the
   overlap rule does too (`overrides/attendance_request.py:40`). B is accepted.
3. HR approves B. The day gets its pair.
4. They save A with `alvoraa_review_status = "Waiting"` through `frappe.client.set_value` or
   `PUT /api/resource/Attendance Request/<A>`.
   - `_refuse_a_changed_time` does not object: the times, the set-aside and the day are unchanged.
   - SEC-8 does not run: it is inside `if limited`, and `limited` needs `doc.is_new()` (`punch_fix.py:519`).
   - The overlap rule passes: B is an approved punch fix, which does not block (`overrides/attendance_request.py:41`).
   - The monthly limit runs on the edit and counts B (`held_day.py:248-253`). With a limit of 1 the
     revival is refused. **With no limit (0) or a limit of 2 or more, it goes through.**
5. A is back in HR's queue. If HR approves it, the day gets a second added pair.

**Why it works.** `alvoraa_review_status` is `read_only: 1` (`attendance_correction.py:194-198`). That only
locks the Desk form. **Frappe 16.35.0 does not enforce `read_only` on the server**: I found no field-level
`read_only` check in `frappe/model/`, `frappe/api/`, `frappe/client.py` or `frappe/handler.py`, and
`client.set_value` refuses only the standard fields (`client.py:192`). The field is not in `SERVER_OWNED`
(`punch_fix.py:60-63`) either.

**The same hole, older than this slice:** the employee can turn a request **HR declined** back to
"Waiting". HR's note and name stay on it, but it reads as undecided and returns to the queue. The Version
row records the change (`track_changes: 1` in `attendance_request.json`).

**Limits.** HR still approves A by hand, and the card shows the day "now" with four scans already. This
is why it is P2 and not P1.

**Evidence: verified in code, not run.** To demonstrate it I need a stack with this branch (`pfs-bench`
was stopped while I worked), one short-day fixture with the limit at 0, and the four calls above made as
the employee.

**Fix (one place, no new mechanism).** In `_own_the_confirm_fields`, on an edit, put `alvoraa_review_status`
back to the stored value, as is done for `SERVER_OWNED`. On insert, force it to "Waiting". This is safe:
- every real writer uses `db_set`, which skips `validate` (`attendance_correction.py:259`, `:272`, `:1315`, `:2117`; `punch_fix.py:1246`, `:1396`);
- the approve path saves the status unchanged, as "Waiting", then `on_submit` writes "Approved".

Restore **only the status**. Do not also restore `alvoraa_reviewed_by` or `alvoraa_review_note`: `decide`
writes those through `doc.update` before it submits (`attendance_correction.py:2103`). Test: as the
employee, `set_value` the status on a Withdrawn and on a Declined request, and the stored value is
unchanged. Break the restore and watch the test fail.
**Owner:** `hrms-fullstack-engineer`. **Debt label:** temporary debt, removed by the fix above.

### M2 · Major, P2 · HR can turn an employee's request into a "mark Present" request, off the notice and with no HR reason

**Who, state, path, result.** An HR User in scope. An employee's waiting short-day or held-day request,
for example "add 14:00 and 20:30".
1. On the Desk (or `set_value`), HR clears `alvoraa_missing_time` and `alvoraa_missing_time_2`.
2. `_refuse_a_changed_time` lets it through, because the result is no longer a punch fix
   (`punch_fix.py:633`, `if is_punch_fix(doc) and ...`). This is the 085 F4 exception.
3. `punch_fix.validate` returns early for a non-punch-fix (`:500-501`). The monthly limit skips HR (`held_day.py:225-226`).
4. HR presses Submit on the Desk. `punch_fix.before_submit` returns at once for a non-punch-fix
   (`:1055-1056`), so the review-card rule ("approved from the card") does not apply.
5. **The request now reads as the employee's own ask**: the owner is still the employee, and so is the
   reason. The monthly notice lists only punch fixes, and never the employee's own (`register_notice.py:241-244`).
   So HR's change reaches no notice and carries no HR reason.

This is the case counsel named on 27 Nov: *"if HR changes the time the employee asked for, the entry must
go on the monthly notice and HR must log its own reason"* (relayed by Surbhi, unsigned).

**What I could not prove.** What the stock Frappe HR submit then writes to a held day (I expect "Present",
from the stock `create_attendance_records`), and whether `day_state`'s blocks still apply on that path.
I did not run it.

**Fix (one condition).** Allow the F4 exception only when the person saving **is the employee**. Every
other login gets the same "cannot be changed here" refusal. `test_held_day_085` F4 saves as the
employee (`tests/test_held_day_085.py:510-530`), so it stays green. Test: HR clears both times, and the
save is refused. The employee clears them, and it is allowed (F4). Break-test it once.
**Owner:** `hrms-fullstack-engineer`.

**Context, not a reason to wait:** HR can already file its own ordinary request or edit Attendance
directly, and neither reaches the notice. That is an older, wider question for Surbhi and counsel, and
this review does not try to settle it. What M2 adds is the disguise: HR's change is recorded as the
employee's own request.

### m1 · Minor, P3 · The new field `alvoraa_missing_time_2` was not added to `CONFIRMED_CONTENT`, and the notice prints only the first time

`CONFIRMED_CONTENT` (`punch_fix.py:67-68`) drives three older controls:
- 086 SEC-7, "only HR may change a request filed for somebody" (`:609`);
- the rule that clears a Confirm when the content changes (`:705`);
- the 088 signed-notice fingerprint (`register_notice.py:546`, `:720`).

None of the three can see the second time.

**Who can put a second time on a request not filed by the employee?**
- HR can file a two-time request on a **held** day through the Desk or REST. `validate` lets a
  non-employee file a held-day time (`punch_fix.py:507-510`), and the "two times only from the employee"
  rule sits inside `if limited`, which HR and Administrator skip.
- Administrator can file one on any day.
- A manager, or the employee it is about, can **add** a second time by a REST edit of a request filed for
  the employee.

**What then goes wrong:**
- a Confirm, or a signed paper notice, still counts as covering the request after the second time changes;
- the notice sentence names only `alvoraa_missing_time` (`register_notice.py:496`), while the printed
  hours include both punches.

**Pay effect: inferred small.** A held day has an odd count, so adding two leaves it odd and still held,
and the card says "still held". The harm is to the evidence, not to pay.

**Fix.**
1. Apply the "two times only from the employee" rule to every filer except Administrator, on insert and on edit.
2. Add the field to `CONFIRMED_CONTENT`, behind the column guard. **Care is needed:** adding a field
   changes the fingerprint of every notice row printed before. Leave the second field out of the hash
   when it is empty, or every old signed row will read as "edited since print".

**Owner:** `hrms-fullstack-engineer`.

### m2 · Minor, P3 · HR can rewrite the employee's reason before approving

`explanation` is not among the values `_refuse_a_changed_time` locks (`punch_fix.py:628-631`). HR can
edit it on the Desk and then approve from the card. Counsel's 27 Nov answer 2 relies on *"the employee's
own mandatory reason"*. The Version row keeps the original, so nothing is lost. But the record and the
card then show HR's words as the employee's.
**Fix:** add `explanation` to `asks()`. The employee corrects it by taking the request back, as for a time.
**Owner:** engineer, or Surbhi accepts it.

### m3 · Minor, P3/P4 · Test gaps

These are listed in the table above:
- SEC-1: the log line is not read from the file;
- SEC-5: no payload test that the card sends `seen`;
- SEC-6: no "08:33 is accepted" test.

None hides a failing control. Each makes it harder to show the control is there.

## 3 · The questions in the brief, answered

| Question | Answer | Label |
|---|---|---|
| Permission bypass through a whitelisted method | `send` takes the employee from the session through `ac._me()`, which reads only an **Active** employee (`attendance_correction.py:285`), so a leaver cannot send. No `ignore_permissions` is added by this diff (grep of the diff: none). `decide` cannot change a time. `before_submit` refuses any punch-fix submit that did not come through the card (`punch_fix.py:1057-1059`) | Verified in code |
| An employee acting for another | `send` cannot name another employee. A REST insert for a colleague: two times are refused for anyone but the employee (`:569-570`), and a non-held day is refused for a non-owner (`:507-510`). A peer filing **one** time on a colleague's held day is older 085 behaviour, governed by the Employee User Permission. Not changed here and not re-checked | Verified in code; peer case not checked |
| HR or a manager changing a time without it reaching the notice | The time change itself is refused for everyone (D11.6). **Open: M2** (stripping the times), m1 (second time on a request filed by someone else), m2 (the reason) | Verified in code |
| Desk or REST edits that bypass the portal | Times, second time, set-aside and day are locked (`_refuse_a_changed_time`). Desk submit of a punch fix is refused. **Open: M1** (review status), M2 | Verified in code; Frappe source read |
| The new Custom Field | `held_day.py:63-67`. Time, permission level 0, not read-only, so it is writable by REST. That is safe on the employee's own request (locked after send, judged at insert), and partly safe elsewhere (m1). It holds no new kind of personal data: it is an attendance time, the same class as `alvoraa_missing_time`. Retention: as the Attendance Request, unchanged | Verified in code |
| Personal data in logs or error messages | New refusals go through `access.refuse`, which logs user id, endpoint, DocType, document name and rule. No time, no reason (`hrms/alvoraa_hr_core/access.py:71-90`). QA test proves no reason and no time in the line. New error sentences carry times of the filer's own day only. The one new `print` is in a test (`SEND-MEASURE`) | Verified in code + test report |
| **Withdrawn not counted: abuse paths** | **Send and take back, without end:** gains nothing. A Withdrawn request cannot be decided (`attendance_correction.py:2069`), and Desk submit needs the card (`punch_fix.py:1057`). Each cycle leaves a row, which is fine for the record. **Beating the limit by reviving a Withdrawn request:** blocked, because the limit is checked on every draft edit and leaves out only the request itself (`held_day.py:248-253`). **Getting round SEC-8:** possible, M1. **Notification spam:** `punch_fix.send` sends no mail and queues nothing (grep). Site-level Notification records on Attendance Request: **not checked** | Verified in code; site notifications not checked |

## 4 · Real data: what must exist before each control can be seen working

Unchanged from 01c §7 and D11.8. Two additions:
- **M1** needs a company whose monthly limit is 0 or at least 2. DTC's and Grace's values are still
  **not checked**. At a company with the limit at 1, M1 is closed by the limit.
- **M2** needs an HR login that uses the Desk. Whether HR at DTC or Grace uses the Attendance Request
  form on the Desk at all: **not checked**.

## 5 · Compliance verification

| Obligation | Source and date | This slice |
|---|---|---|
| A reason on every correction; log who asked, who approved, before and after | Counsel 21 Nov 2026, relayed by Surbhi | Kept: the reason is required, and `_snapshot` lists both times |
| Do not delete a wrong scan, mark it not counted | Same | Kept. The employee's set-aside is now refused (SEC-1); only Administrator can set a scan aside (Surbhi's D1, 27 Nov) |
| Notice lists every manual punch addition with a reason code | Counsel 24 Nov 2026, answer 4 | Narrowed by counsel on 27 Nov: the employee's own request, approved unchanged, stays off. **M2 and m1 are the places where the notice can still miss a change HR made** |
| HR-changed time goes on the notice with an HR reason | Counsel 27 Nov 2026 (D11.6), relayed in chat, unsigned | Time change refused (met); stripping the times is open (M2) |
| DPDP Rules phase dates | Baseline: phase dates re-checked 23 Nov 2026 | Not engaged beyond the existing attendance data. No new personal data |
| CERT-In directions | Baseline row verified 24 Aug 2026: **97 days old, stale** | Not engaged by this slice. Needs re-verifying before anyone relies on it, but not by this slice |

## 6 · Residual risk (proposed. Owner: Surbhi. Nothing is accepted until she says so)

| Risk | Label | Removed by |
|---|---|---|
| M1: a revived request gets a second pair on a day already fixed, where the limit is 0 or 2+. Also: an HR decline can be turned back to Waiting (older) | Temporary debt | One restore in `_own_the_confirm_fields` |
| M2: HR's change recorded as the employee's own request, off the notice | Temporary debt; **becomes dangerous debt** if the notice switch goes on at any company before it is fixed | One condition in `_refuse_a_changed_time` |
| m1: a second time on a request not filed by the employee is invisible to Confirm, the 086 edit rule and the notice | Temporary debt | R5 for every filer except Administrator, plus a careful `CONFIRMED_CONTENT` change |
| m2: HR can rewrite the employee's reason | Acceptable simplification, if Surbhi accepts it (the Version row keeps the original) | `explanation` in `asks()` |
| ALV-492: request-added punches earn greens and overtime in the engine | Dangerous debt **if a rule set is switched on first**. Out of scope, logged | Its own ticket |
| `security.log` rotates at about 2 MB, so refusals are not durable evidence | Known (ALV-391) | Not made worse here |
| A padded request that HR approves | Intentional trade-off (01c D11.10), still needs her date | n/a |

## 7 · What I could not check

- **Nothing was run.** M1 and M2 are proven in code, not demonstrated. A demonstration needs this
  branch's stack (`pfs-bench`, stopped while I worked) and the calls written in each finding.
- What the stock submit writes to a held day when HR approves a stripped request (M2).
- Site values: the monthly limits, whether rule sets are on, Custom DocPerm on Attendance Request,
  Notification records, and whether `security.log` is written on production. Each needs a read-only
  query on the site.
- Whether the employee's User Permission stops a peer filing on a colleague's held day (older behaviour).

## 8 · Subtract pass

- **Removed:** a finding that the unlimited send and take-back cycle is abuse. It gains nothing, so it
  became one line in section 3.
- **Removed:** a suggestion to rate-limit `send`. No real threat behind it.
- **Removed:** a re-review of the 087 and 088 controls this diff does not touch.
- **Kept:** two Majors and three Minors. M1 and M2 are the two that matter. Each is a one-place fix,
  with no new mechanism.
