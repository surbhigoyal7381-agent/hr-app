---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 06-security-review
reviewer: hrms-security-privacy-engineer
date: 2026-12-24
read: worktree /Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat, branch slice/alv-793-leaver-empty-seat, head 30ac4d16 (confirmed), origin/dev e6f77bf1 is an ancestor, 11 commits ahead, worktree clean before this file
frappe/erpnext source read: running container a194-bench (alvoraa-app:dev-52f54cf), read only with docker exec. I started no container and ran no test.
risk tier: 1 (who can change what, deletion, a script that writes production data)
builder conflict: none. I did not write or specify any part of this slice.
---

# 208 security and privacy review: a leaver's seat shows as empty

**Verdict: SHIP WITH FIXES. No blocker and nothing at P0.** Five should-fix items, all small. Four are about the one-time script and the audit trail, and none of them is in the code that runs on every Employee save. The joiner auto-seat is acceptable once the owner accepts one sentence in writing (item 1).

**What I could not check:** I ran no test (the brief said no containers). Every test result here is the engineer's. I did not read any tenant's site settings, Custom DocPerm rows or user permissions. So "who has Employee write at DTC" and "is managers-see-all on at DTC" are **not checked**.

## The outcome, in one example (made-up people)

**The example:** Orlith Vane in HR marks Pemberly Snow as Left. Pemberly's last day was 20 Dec. On 2 Jan, Orlith adds a joiner, Teodric Halm, with the same job and branch.

**Before this slice:**
1. Orlith saves Pemberly as Left. Pemberly stays in the seat for good.
2. Anybody who can see that part of the chart still sees Pemberly's name and photo there.
3. Teodric waits in the "In no seat" tray until someone with a positions right places him.

**After this slice:**
1. Orlith saves Pemberly as Left. In the same save, Pemberly's seat ends on 20 Dec. A history row records that Orlith did it, and when.
2. From 21 Dec the seat reads empty. A chart for an earlier day still shows Pemberly.
3. Teodric is put in the seat on 2 Jan, because it is the only seat with that job and branch, and it has room. Orlith needs no right on positions for either step.
4. If Pemberly's last day were **31 Dec**, nothing is written anywhere now. The seat empties after 31 Dec, when the nightly check (ALV-791, not built yet) runs.

| Who | Before | After |
|---|---|---|
| Orlith (HR, no right on positions) | cannot end or fill seats | ends the leaver's seats and fills a single matching seat, just by saving the Employee |
| Pemberly (leaver) | stays on the chart | gone from the day after the last day; a future last day is not stored anywhere new |
| Teodric (joiner) | in the tray | in the seat, and gets what any holder of that seat gets (see item 1) |
| People in Pemberly's old team | approvals stay with whoever has them | an acting cover's borrowed approvals go back on the leave, as before, but with no history row (SF4) |
| Other tenants | - | not touched; the script is bound to one site and one company (SF5 is about one gap) |

---

## 1. The six questions, decided

### Q1. Joiner auto-seat with no right on positions: **accept, with one condition**

**What a seat gives its holder (verified in code):**

| What | Where | Holder gets it from the auto-seat? |
|---|---|---|
| A chart window around the seat, 2 up and 2 down by default | `api.py:980-1027` (`_within_reach`). On a company that keeps positions, a person with no seat gets no window at all (`:1001-1003`) | yes |
| The whole chart, when the company has "managers see all" on and the seat has seats under it | `api.py:930-931`, `:962-968` | yes |
| **Dotted-line feedback on other people's appraisals** | `dotted_line.py:47-100`: a Permanent holder of a seat that a reporting line points at becomes a required feedback giver; `:120-145` inserts an Employee Performance Feedback row naming them, and `:150-165` blocks the appraisal until they answer | **yes. The architect review (`05` S8) did not list this one.** It only runs when the org-structure feature is on |
| Approvals (leave, expense) | `hiring.py:221` sets `delegate_authority: 0`; a Permanent link is not cover (`alvoraa_position_assignment.py:61-64`) and only cover delegates (`:275`) | **no** |
| Anything in the portal app | grep of `alvoraa_portal/alvoraa_portal` (not tests): no file reads seat links. Uses of the org-structure module are `register.may_view` (Read on Alvoraa Position, a role right, `register.py:68-72`), settings and `people_fields` | **no** |
| Replacement plans | `plans.py:108-152`: readers are chosen by role and scope; the seat holder is the subject, never the reader | no new reader |

**Can a crafted designation, branch or department widen access?** Only like this (inference from the code above):
- Fennick Orr, an HR User who may create Employees in the company, creates Employee "Lusa Brack" with designation and branch set to match a vacant seat that a dotted line points at, and links a login to her.
- Lusa is seated. She is then asked for feedback on the appraisals of everyone the dotted line covers, and their appraisals wait for her. With "managers see all" on and seats under hers, she also sees the whole chart.

**Why I still accept it:**
- The seat must be in the joiner's own company, Active, in effect, the only match on designation + branch (+ department), and have room (`hiring.py:275-306`). It cannot reach another company or tenant.
- Fennick can already give Lusa the "manages people" chart reach by pointing someone's `reports_to` at her (`api.py:957`; `reports_to` is permlevel 0 in ERPNext's `employee.json`, read in the container). Pointing `reports_to` also makes her the solid-line manager, which is more than a dotted line.
- Setting a person's job title is HR's job. A vacant seat with exactly that title is meant to be filled by that person.
- It is recorded: the link's owner is Fennick and its reason is "Seated on joining by designation and branch (ALV-793)" (`hiring.py:307`).

**Condition:** the owner accepts in writing: *"Anyone who may create an Employee in a company may, by choosing the job and branch, put that person in a vacant seat that matches only that job and branch. This includes manager seats and dotted-line seats."* If she does not accept it, the smallest change is to skip the auto-seat when the seat has seats under it or a reporting line points at it. That is two `exists` reads in `_place_by_designation`, and such joiners go to the tray as today.

The SEC-7 comment at `hiring.py:235-240` now names both routes (S8's code part is done).

### Q2. Ceiling for `register.py` from 4 to 5: **accept the ceiling at 5, no code change**

- The fifth use is `register.py:1064`, `frappe.delete_doc(..., force=True, ignore_permissions=True)`.
- **Needed:** an HR User has no delete right on seat links (`alvoraa_position_assignment.json`: only HR Manager and System Manager). The link cannot be ended instead, because it would end before it began (`register.py:947-954` refuses that). If it were left alone, the leaver would show in that seat from its start date.
- **Tightly scoped (verified):** it runs only for links of the one employee passed in, only when that employee's status is Left (`:1055`, `:1062`), only for links that start after the last day, and only when the last day has passed (`:1053`). The delete goes to Deleted Documents, because `delete_permanently` is not set (Frappe `delete_doc.py:225-226`, read). A test checks that (`test_leaver_seat_208.py:132-133`).
- Small: the ceiling comment at `test_portal_security_010.py:898` says "(SEC-7)", but this slice has no SEC-7. Say "slice 208" instead. P4.

### Q3. Can `free_seats` be reached from the client? **No. Accept.**

- `free_seats` (`register.py:1028`), `free_seats_of_leaver` (`:988`) and `_end` (`:937`) have no `@frappe.whitelist()`. Frappe refuses any `/api/method` call to a function that is not in `frappe.whitelisted` (`frappe/__init__.py:479-487`, read).
- They are module functions, not controller methods, so `run_doc_method` cannot reach them.
- No whitelisted wrapper calls them. grep across `hrms` and `alvoraa_portal`: the only callers are the Employee hook (`hooks.py:264`) and the script (`scripts/alv793_seat_the_unseated.py:349`). `override_whitelisted_methods` in both apps does not name them.
- `end_assignment` (whitelisted, `register.py:909`) still checks the seat's scope before it calls `_end` (`:933`).
- **The one indirect route, by design:** anyone who may save an Employee (in the shipped ERPNext file: HR User and HR Manager) can cause it, by setting the status to Left or changing the last day. That includes doing it from the browser through `frappe.client.save`.
- **Condition on ALV-791 (not this slice):** the nightly job must also not be whitelisted, and must choose its people carefully. `free_seats` ends seats for **any** employee given a past date, even an Active one (`test_leaver_seat_208.py:157-168` is the contract). In the 24 Dec DTC extract, 2 Active people already have a past last day (counted, no names read). If ALV-791 selects "last day has passed" regardless of status, those two lose their seats.

### Q4. A last day that has not passed: **accept. Nothing in the code writes it.**

Verified by reading:
- **Hook:** `free_seats` returns at `register.py:1053-1054` before any read of links, so no assignment change, no Version row and no Deleted Document is written. The hook throws the return value away (`:1010`). It shows the saver no message.
- **Error Log:** only when something fails, and the message is the employee id and the error's class name (`register.py:1014-1016`). Frappe stores the given message instead of the traceback when a message is passed (`frappe/utils/error.py:61-68`, read). Error Log is readable by System Manager only (`error_log.json`).
- **Logger lines:** none added in this slice (grep of the diff).
- **Script:** a future last day is not written to the database (`script:89-95`). **It does appear in the text of sheet 6** ("Marked Left with a last day that has not passed yet (31 Dec)"), `script:92-94`. That sheet is for the owner and the client's HR, who can read the Employee record anyway. Accept; dropping the date from that sentence is a P4 tidy-up.
- **In the DTC extract of 24 Dec there are 0 people with a last day of today or later** (counted). So the script would write no future date there today.

**Who can read the history rows, and what they hold:**

| Row | Who can read it | What it holds | Wider than the seat link itself? |
|---|---|---|---|
| Version row on a seat link | System Manager in the list (`version.json`); on the form's timeline, anyone who can open the link (`frappe/desk/form/load.py:240-249`), which is HR Manager and System Manager in the shipped file | the old and new `to_date` and `modified` | no |
| Deleted Document | System Manager only (`deleted_document.json`) | a full copy of the deleted link | no |

Test gap (P4): `test_a_future_last_day_writes_nothing` checks `to_date` only. It would not notice a Version row or a Comment that carried the date. Count Version rows on the link before and after.

### Q5. The script's files: **accept with two should-fixes (SF1, SF5)**

**Where they are now (verified by listing; I read field names and counts, no names):**
- The script has **not** been run against DTC yet. No `plan.json` or `undo.json` for ALV-793 exists under `/Users/mac/hrlocal-data`.
- The read-only extract behind the impact analysis is in `/Users/mac/hrlocal-data/dtc-positions-2026-12-24/`: two CSV sheets (26 and 151 rows) and `raw.json`. `raw.json` holds 659 DTC employees (name, status, last day, designation, branch, manager, joining date), 376 seat links and 92 seats, plus 23 Grace people.
- File modes are `-rw-r--r--` (0644) in a `drwxr-xr-x` folder. The parent `/Users/mac/hrlocal-data` is `drwx------` (0700), so on this Mac no other account can reach them.

**What the script will create:** the folder gets mode 0755 (`script:439`, `os.makedirs`) and the files 0644 (`script:233`, `:299`, `:341`, `:463`, default `open`) with the usual umask 022. Safe only when the folder sits inside a private one. On a server or in a container, `/tmp/alv793` would be readable by every account there (SF1). `undo.json` also holds names, because the deleted links are copied whole (`script:332-337`).

**Site and company binding (verified):** the plan file stores site and company (`script:464`) and apply refuses a mismatch (`:472-474`). The undo file stores both (`:334`) and undo refuses a mismatch (`:400-402`). Every read is filtered by company (`:58-72`). The skip file is covered by the plan fingerprint. One gap remains (SF5).

**Real data in the repo (my own scan of every added line in the 11 commits, `git log -p origin/dev..HEAD`):**
- 0 of the 1,058 employee and link ids in the extract appear. 0 full names appear. No `HR-EMP-nnnnn` id appears at all.
- 0 phone-shaped numbers, 0 PAN-shaped and 0 Aadhaar-shaped strings. One email, `scope194.leaver208@example.com`, which is made up. The two dates of birth are the fixture value `1990-01-01`.
- 4 capitalised words in the docs are also real DTC first names. None appears next to that person's branch or designation, so none points at a real person.
- The B1 commit `330e9bba` is no longer in the branch history, and no branch or tag holds it.
- The example in `00-impact-analysis.md:146` now uses a made-up name. Its seat ("Store Manager - Ambala") matches no real seat link. Its date (13 Nov) is one real leaver's last day, but on a different seat, so it does not identify anyone. P4: change the date too.

**Retention (proposed; the owner decides):** [ASSUMPTION: 30 days is my proposal, not counsel's and not the owner's yet.]
- Delete the review sheets, `plan.json` and the `dtc-positions-2026-12-24` extract 30 days after the owner accepts the DTC run.
- Keep `undo.json` until the undo window closes, then delete it, unless SF2 makes it the run's audit record. In that case keep it with the other audit evidence for one year (DPDP Rule 6(1)(e), "for a period of one year", read on a mirror on 6 Dec 2026 per the baseline; whether a run record counts as such a log is a question for counsel).
- Never email or upload the sheets. Hand them over the way the owner already reads such sheets.

### Q6. Can every seat change be traced (who, when, why)? **Partly. Should fix (SF2, SF3, SF4).**

| Change | Who is recorded | When | Why | Verified |
|---|---|---|---|---|
| Hook ends a link | Version row owned by the saver; `modified_by` is the saver (`frappe/model/document.py:1532-1540`) | Version time | not in the row; found from the Employee's own Version row at the same moment (Employee tracks changes, `employee.json`) | code |
| Hook deletes a never-held link | Deleted Document owned by the saver | yes | same as above | code + test `:132` |
| Hook gives a cover's approvals back | **nobody**: `restore_delegation` writes the team's approver fields with `db.set_value(update_modified=False)` and deletes the record of who had them (`alvoraa_position_assignment.py:303-313`), after the Version row was already written (`register.py:963` before `:982`) | no | no | code (SF4) |
| Joiner seated | link owner is the saver; reason "Seated on joining by designation and branch (ALV-793)" | creation | yes | code |
| Script ends a link | Version row owned by **Administrator** (`script:447`); the operator's name is printed and never stored (`script:479`) | yes | no run id on the ended link | code (SF2) |
| Script deletes a link | **nothing in the database**: `delete_permanently=True` (`script:354-355`); only `undo.json` remembers it | no | no | code (SF3) |
| Script raises a seat count | no Version (`db.set_value`, `script:358`); `undo.json` keeps the old count | no | no | code |
| Script seats a person | link owner Administrator; reason carries the run id (`script:384`) | yes | yes | code |
| Nightly job (ALV-791, not built) | will be Administrator too | - | - | not built |

**So: the hook's changes can be traced. The script's ends, and the nightly job's ends, would look the same afterwards** (both by Administrator, no reason), apart from the time of day.

---

## 2. Findings

### Blocker
None. Nothing at P0.

### Should fix

**SF1 (P2, privacy): the script's files can be read by every account on the machine where it runs.**
- `script:439` (folder, 0755) and `:233`, `:299`, `:341`, `:463` (files, 0644).
- Scenario: someone runs the dry run on a server with `--out-dir /tmp/alv793`. Another account on that server opens `1-leavers-to-free.csv` and reads every DTC leaver's name and last day, and the last check-in day of every Inactive person.
- Smallest fix: `os.umask(0o077)` as the first line of `run()`. Files become 0600 and the folder 0700. One line. Add the retention line from Q5 to the script's docstring.

**SF2 (P3, audit): who ran the script is not stored.**
- `script:479` prints the operator. `script:334-339` does not save it in `undo.json`. Every change is made as Administrator (`:447`).
- Scenario: in a grievance next year, Wenna Strake asks why her seat ended on 13 Nov. The history shows Administrator. Nobody can tell the one-time run from the nightly job.
- Smallest fix: add `"operator"`, `"run"` (already there) and the start time to `undo.json` and to `summary.txt`, and keep `undo.json` as the run's record (Q5 retention). For ALV-791, ask that job to add one line to the ended link, for example a Comment "Ended by the nightly leaver check", so its ends can be told apart.

**SF3 (P3, audit): the script deletes links with no copy in the database.**
- `script:354-355`, `delete_permanently=True`.
- Scenario: the undo file is deleted under the retention rule. Six months later nobody can show that a link ever existed, or who removed it.
- Smallest fix: drop `delete_permanently=True` at `:355`, the same as the hook (review S7). Deleted Documents then records it. Undo still works, because it checks `exists` before it puts a row back (`:424`).

**SF4 (P3, audit): giving a cover's approvals back leaves no history.**
- `register.py:963` writes the Version row before `register.py:982` gives the approvals back. `restore_delegation` changes the team's approver fields with no Version row and deletes the list of who had them.
- This is older code (`end_assignment` did the same), but this slice makes it happen automatically on every Left save of someone covering a seat.
- Scenario: Jory Calloway was acting manager and is marked Left. Six people's leave approver changes back. A month later one of them asks why their leave went to someone else. Nothing records the change.
- Smallest fix: move `a.save_version()` from `:963` to after the hand-back block (after `:982`). The Version row then also shows the approval rows that were removed (review N3). One line moves. Test: an ended cover's Version row names `delegated_approvals`.

**SF5 (P3, cross-environment): an undo file from a copy of the same site would pass the site check.**
- `script:400` compares `frappe.local.site` and company only.
- Scenario [ASSUMPTION: the dev rehearsal copy keeps the production site name; I did not check]: someone runs `--undo` on production with the undo file from the rehearsal. The check passes. Production leavers' links whose end date matches are opened again (`:420-422`), and seat counts go back (`:418-419`). The people production seated stay in place, because they carry another run id. Seats end up over-full.
- Smallest fix: when `undo["ended"]` or the seating list is not empty, refuse unless at least one link with reason `TAG + run` exists on this site, or one ended link's Version row was written after the run's start time. One `exists` before line 403.

### Accept (P4, note only)
- The ceiling comment says "(SEC-7)" (`test_portal_security_010.py:898`). Say "slice 208".
- Sheet 6 prints a future last day (`script:92-94`). It is for HR, who can read it anyway. Optional: drop the date.
- `00-impact-analysis.md:146` example date matches one real leaver (different seat). Optional: change the date.
- `test_a_future_last_day_writes_nothing` checks only `to_date` (Q4).
- HR with Employee write can, by moving a Left person's last day earlier, end or delete that person's seat links (Deleted Documents keeps them, Version rows name the saver). This is in scope for HR and can be undone. Accepted as designed.
- Approvals go back to whoever held them before the cover, even if that person has since left (`alvoraa_position_assignment.py:308-311`). Older code; review N4 asks for a ticket. I agree.

## 3. Was skipping `01c` acceptable?

**No.** By the usage rule this slice is Tier 1 on three counts: who can change what (an HR User now ends, deletes and fills seats with no positions right), deletion, and a script that writes production data. Tier 1 needs separate security requirements. The work was still careful, but nothing was written down for anyone to test against.

The requirements that should have been written. These are the minimum, one per real threat. Each test is named, and either already exists or needs one or two lines:

| Id | What must be true | How it is tested | State today |
|---|---|---|---|
| SEC-1 | `free_seats`, `free_seats_of_leaver` and `_end` are never callable from the client | assert none of the three is in `frappe.whitelisted` | met in code; **no test** |
| SEC-2 | The joiner route seats only in the joiner's own company, in one exactly matching seat with room, and grants no approvals | the 11 joiner tests (`test_leaver_seat_208.py:303-375`), plus one assert that `delegate_authority` is 0 and no approver field changed | met; one assert to add |
| SEC-3 | No new permission bypass beyond the one delete, which is for a Left person's never-held link only | `test_sec16_ignore_permissions_does_not_grow` at 5; `test_a_person_who_is_not_left_never_loses...` | met |
| PRIV-1 | A last day of today or later is written nowhere: not on the link, and not in a Version, Comment or Error Log row | extend `test_a_future_last_day_writes_nothing` to count those rows before and after | met in code; test partial |
| PRIV-2 | Logs carry ids only, never a name or a date | assert the Error Log message equals `Employee <id>: <Class>` in `test_a_fault_in_the_hook...` | met in code; no assert |
| PRIV-3 | Script output stays outside the repo, private to its owner (0600/0700), bound to one site and company, and deleted on a set date | `test_the_sheets_must_stay_outside_the_repository`, the two refusal tests, plus a mode check after SF1 | partial (SF1, SF5) |
| SEC-4 | Every seat change says who made it, when, and from which route (save, script run, nightly job) | `test_ending_a_link_leaves_a_version_row` checks the owner; a script test checks the operator in `undo.json` | partial (SF2, SF3, SF4) |

Please add this table to `03` or to a short `01c`, so the test engineer can trace it.

## 4. Obligations engaged

| Obligation | Source and date checked | How this slice meets it |
|---|---|---|
| Reasonable security safeguards; access control (DPDP s.8(5), Rule 6(1)(b)) | baseline §2, re-read on a mirror 6 Dec 2026 | Q1 to Q3: the new paths stay inside Frappe's permission on Employee; no new endpoint |
| Visibility of access through logs, kept one year (Rule 6(1)(c), (e)) | baseline §2, 6 Dec 2026 (mirror, not the gazette) | Version rows for the hook; gaps SF2 to SF4. Most DPDP duties apply from **13 May 2027** "in most sources" (baseline §2, re-checked 23 Nov 2026) |
| Data minimisation and erasure when the purpose is done | baseline §2; that table was last verified 24 Aug 2026 and is **stale** (over 90 days). I did not re-verify it today | retention proposal in Q5 |

I am not a lawyer. Whether a script's run record counts as a Rule 6 log is a question for counsel (below).

## 5. Data shape: what must exist for each control to be seen working

- The leaver hook only shows anything on a company that keeps positions, for a person who holds a seat and has a past last day. DTC: 85 Left people, 26 of them still in a seat (extract, 24 Dec, counted).
- The joiner route only fires on a **new** Employee in a company that keeps positions (`hiring.py:276-277`). Grace has none yet, so it is inert there.
- The future-day rule cannot be seen on DTC today: 0 people have a last day of today or later.
- The dotted-line effect in Q1 needs the org-structure feature on and reporting lines on the seat. I did not check whether DTC has any.

## 6. Worries (not findings; I cannot yet write the full scenario)

- A local branch `alv-791-chart-leavers` (commit `259b9383`, not on dev) adds a second Employee hook and a nightly job that end seats with `db.set_value`, which writes no Version row, and it logs assignment ids to the Error Log on success. Per the ALV-791 decisions on dev (`docs/slices/alv-791-chart-leavers/00-decisions.md`, point 3), that branch is superseded by this slice. If it were ever merged, two hooks would end the same seats, one of them without history.
- Which roles have Employee write on each tenant (Custom DocPerm), and whether DTC has "managers see all" on. Both change how wide Q1 is. Access needed: a read-only look at DTC's DocPerm and site settings.

## 7. Questions

**Must know:** none. Nothing here blocks the verdict.

**Should know:**
1. For the owner: do you accept the sentence in Q1? If not, manager and dotted-line seats go to the tray (two reads). Until you answer, I treat it as **not accepted** for DTC. That means the slice can go to dev, but not to DTC production, before you answer.
2. For the owner: is 30 days after the run the right time to delete the sheets and the extract (Q5)?
3. For counsel (low priority, blocks nothing now): does a one-time data-repair run record count as an access or processing log that Rule 6(1)(e) requires us to keep for one year?

## 8. Residual risk

| Risk | Label | Owner | Accepted on |
|---|---|---|---|
| Employee create can fill a vacant matching seat, including manager and dotted-line seats (Q1) | intentional trade-off | the owner | **not yet accepted** |
| A future last day keeps the leaver in the seat until ALV-791 runs | intentional trade-off (owner's decision, 24 Dec 2026: "store nothing now, the nightly check empties the seat"; also `alv-791` decisions point 4) | the owner | 24 Dec 2026 |
| Employee Transfer sets Left without a save, so no hook runs (`05` table) | temporary debt; ALV-791's nightly check removes it | ALV-791 owner | the owner chose no detector (decision 10) |
| Script ends look like the nightly job's ends | temporary debt; SF2 removes it | engineer | not accepted |
| Approvals hand-back with no history | temporary debt; SF4 removes it | engineer | not accepted |

## Subtract pass

I removed three things from my draft: a walk through every Frappe path that calls `has_permission` (it changes no decision), a finding about the cross-company case of a person with seats in two companies (ending all of them is correct when the person has gone), and a suggested new test file for SEC-1 (one assert in the existing file is enough).
