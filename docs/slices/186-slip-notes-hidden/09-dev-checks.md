---
slice: 186-slip-notes-hidden (ALV-708)
artifact: 09-dev-checks
author: hrms-test-automation-engineer
date: 2026-12-18
---

# Slice 186: dev read-back (AC-53 to AC-55, 07 section 5 step 3)

**Where:** the dev stack on the shared server (containers `devstack-*`), image `dev-60a798a` (commit `60a798ac`, Deploy run 50332353307). Tenant used: `ppj.dev.alvoraa.co` (AK Jewellers, 802 salary slips). `dev.alvoraa.co` has 0 slips, so it cannot hold a note. I touched no `compose-*` (production) container and ran no migrate, build, clear-cache or restart.
**When:** 18 Dec 2026, evening IST. Everything below is **Ran it**: I did it and read the output.

## Result in one table

| # | Check | Result |
|---|---|---|
| 1 | Every dev app container runs `dev-60a798a` | **Pass.** 5 of 5 (backend, worker-default, worker-long, scheduler, socketio). `slip_notes.py` and `salary_slip_recovery.js` have the same checksums in all 5 as in this branch |
| 2 | HR adds a note, sees it, sees the hint with the info mark | **Pass.** Hint: "Notes here are visible to HR only. The employee cannot see them.", 12 px, grey (rgb 82,82,82), one element, under the comment box. Draft slip and submitted slip (a note on each state; cancelled not run). Screenshot below |
| 3 | A non-HR reader sees no note by any door | **Pass, with one finding (F-1).** See section 3 |
| 4 | Payslip print view, PDF, ESS Pay screen | **Pass.** No note text, all render |
| 5 | One queued Payroll Entry | **Pass.** Ran on `devstack-worker-default-1`, finished in about 5 s, slip created. Fully removed |
| 6 | A fault writes a line to the security log | **Pass (forced fault).** Line is in `sites/ppj.dev.alvoraa.co/logs/security.log`, names only |
| 7 | AC-35 count of System Users with follow switches on | **Pass.** 0 on all three dev tenants |

## Findings first

**F-1 (P2, dev data only). A note written before the deploy still shows in the list API.** PPJ slip `Sal Slip/PPJ-0379/00003` holds a held-day note written by Administrator on 14 Dec (before the guard existed). Its copy in the slip's `_comments` column is still there. As a non-HR user (the throwaway user holding Payroll User), `GET /api/resource/Salary Slip?fields=["_comments"]&filters=[["_comments","is","set"]]` returned that slip's `_comments`, with the first words of the note ("4 day(s) are held for a missing check-out and are NOT in these paid days. Each is neither paid no..."). The single-slip reads (`getdoc`, REST get) returned `_comments` empty and no comments, so the Desk form is safe; the list route with `fields=_comments` is the open one. This is exactly risk R4 in 06 ("a note written before this ships is readable"). Production has 0 such slips (08, counted earlier by someone else; I did not re-count production). **It is dev demo data, so I did not change it.** Decision for Surbhi: clear that one `_comments` value on dev, or leave it. The count to repeat on production before main is still AC-52a.

**F-2 (P3, fixture note). On PPJ the stock Employee role cannot open a Salary Slip in Desk.** PPJ has Custom DocPerm rows for Salary Slip (HR Manager and Payroll User only), which replace the stock rows, so an Employee-only login gets 403 on every door, including before the slice. That means the "real employee over Desk" path is closed here for another reason, so my first run proved nothing about the guard. I added the Payroll User role to the throwaway user (the "Payroll team, not HR" person from D-10), who can read slips and so does test the guard. Real employees reach their slip through the ESS API (check 4). Not tested: an Employee-role login on a tenant whose Salary Slip permissions are stock.

**F-3 (note). Employee-only 403 is not a pass for this slice.** Counting the first pass would have been a hollow test: every door gave 403 with or without the guard. All figures below are from the second pass with Payroll User.

**F-4 (note). REST `Comment` list is 403 for HR and for the employee alike**, so it does not separate the two personas on this tenant. It cannot leak, but a leak would not show there either. The guard on that route is the SQL clause, proven by the unit tests, not by this read-back.

## 3. The reader who must not see the note (throwaway user: Payroll User, no HR role, also the slip's own employee)

Marker text in the HR note: `kestrel-4471`. Positive control first: as HR, `getdoc` on the same slip returned the marker and the hint (3 notes), so the check could have found it.

| Door (as the non-HR user) | HTTP | Note text | Hint or flag |
|---|---|---|---|
| `frappe.desk.form.load.getdoc` (v1 and v2) | 200 | absent; `comments` 0, `versions` 0, `_comments` empty | absent |
| `get_docinfo` (v1 and v2) | 200 | absent | absent |
| crm alias `crm.api.activities.get_docinfo` (v1 and v2) | 200 | absent | absent |
| test-module alias `frappe.tests.test_form_load.getdoc` (v1 and v2) | 200 | absent | absent |
| `erpnext.tests.test_zform_loads.getdoc`, `india_compliance.gst_india.utils.get_docinfo` | 200 | absent | absent |
| `get_activity_timeline`, `get_communications` | 200 | empty reply | n/a |
| REST `Comment` list (filtered and open) | 403 | n/a | n/a |
| REST `Version` list, `frappe.client.get_list` on Comment | 403 | n/a | n/a |
| REST Salary Slip get, `frappe.client.get` | 200 | absent; `_comments` empty | absent |
| REST Salary Slip list with `_comments` | 200 | **empty for the new slip; but see F-1 for the older one** | n/a |

**Desk form as that user, in a headless browser** (cookie from a real login; 14 page probes every 250 ms while loading): no probe at any moment showed the Activity area, a comment box, the note text or the hint. Screenshots: `dev-check/employee-slip-no-activity.png` (user) and `dev-check/hr-slip-with-note-and-hint.png` (HR). The probe is a DOM check, not a video; a one-frame flash shorter than 250 ms would not show. The slice's browser gate (04) covers the frame-by-frame case.

## 4. Print, PDF, ESS Pay (as the throwaway employee, submitted slip, take-home Rs 3,008.06)

- Print view (`/printview`, Standard): 200, 30,624 bytes, marker absent. PDF (`download_pdf`): 200, `application/pdf`, 27,369 bytes. **The PDF is compressed, so I searched the print view's HTML for the marker, not the PDF bytes.** The PDF is made from the same HTML. Inference.
- `hr_api.get_payslip`: 200, no note, no hint, take-home matches.
- ESS portal (`https://ppj.dev.alvoraa.co/hrms-employee`, left menu **My Finances**, tab **Salary Slips**, click the **December 2026** row): "Take-home pay Rs 3,008. Exact amount on the payslip: Rs 3,008.06. Working days 31, Paid days 5", earnings and deductions listed. No note text. AC-45 figures: they agree between the ESS screen and the API (3,008.06). I had no "before the change" capture, so "unchanged from before" is **not shown**; only that nothing is missing.
- `hr_api.get_payslip` refuses a **draft** slip ("That payslip is not available."), as designed.

## 5. Queued Payroll Entry

A made-up employee only (no real person's pay touched). Payroll Entry for 1 to 31 Jan 2027, one row, `validate_attendance` off. 30 employees were not needed: I forced the queue with `frappe.flags.enqueue_payroll_entry` (the same switch the code reads), so **this is a forced queue, not a 31-employee run**. The job `create_salary_slips_for_employees` ran on `devstack-worker-default-1` (the log shows start 17:12:06 and "Successfully completed" 17:12:11 UTC), under the new image, and created slip `Sal Slip/HR-EMP-00011/00001` as a draft. This is the path 05p named as not run; it works. Not run: a real 31-plus-employee run, and the submit queue.

## 6. Security log

The guard logs only when it **faults** (a plain refusal writes no line). I forced one: inside the container I made `slip_notes._scope` raise and asked `may_read_notes` for a slip. The answer was False (fails closed) and this line was written to `sites/ppj.dev.alvoraa.co/logs/security.log` (name of the file from `frappe.logger("security")`, found by reading `access.py`; the file exists per site):

`WARNING security {"event": "refused", "at": "2026-12-18 22:42:41...", "user": "zz186hr@example.com", "endpoint": "slip_notes.may_read_notes", "doctype": "Salary Slip", "name": "Sal Slip/None/00001", "rule": "slip_notes_rule_failed"}`

No note text, no employee name, no amount. The slip name shown was a throwaway one. **Not run:** a real fault through HTTP, and who reads this file on dev or production. **That log line stays in the file**; a log is append-only and I did not edit it.

## 7. AC-35 and the other counts (read-only, per dev tenant)

| Tenant | Enabled System Users | `follow_created_documents` on | `follow_commented_documents` on | Document Follow rows on Salary Slip | Slips with `_comments` set |
|---|---|---|---|---|---|
| dev.alvoraa.co | 88 | 0 | 0 | 0 | 0 |
| ppj.dev.alvoraa.co | 408 | 0 | 0 | 0 | **1** (F-1) |
| amata.dev.alvoraa.co | 8 | 0 | 0 | 0 | 0 |

Also on PPJ before I started: 2 Comment rows on slips (the F-1 note, and a "Deleted" stub) and 1 Deleted Document row for a slip (`Sal Slip/PPJ-0305/00003`, deleted 14 Dec, which Frappe keeps for any System Manager to read). That is risk R5; I did not look at its content.

## What I created and what I removed

Created on `ppj.dev.alvoraa.co` only: users `zz186emp@example.com` (roles Employee, Payroll User) and `zz186hr@example.com` (HR Manager) with a Company User Permission; Employee `HR-EMP-00011` (ZZ186 Throwaway, invented); Salary Structure Assignment `HR-SSA-26-12-00002`; Salary Slip `Sal Slip/None/00001` (submitted, 3 HR notes, later cancelled) and `Sal Slip/HR-EMP-00011/00001`; Payroll Entry `HR-PRUN-2026-00003`. Passwords were random, kept in a scratchpad file, never printed, file deleted.

Removed (all by exact name): both slips, the Payroll Entry, the assignment, the employee, both users and their User Permission, every Comment and Version on those slips, the "Deleted" stub comments and Deleted Document rows that my deletes made, the extra Series rows (`Sal Slip/None/`, `Sal Slip/HR-EMP-00011/`; the HR-EMP, HR-PRUN and HR-SSA counters were already back to 10, 2 and 1).

Checked after: slips 802 (was 802), Comment rows on slips 2 (was 2), `_comments` set 1 (was 1), Deleted Document for slips 1 (was 1), enabled System Users 408 (was 408), Email Queue "Not Sent" 1453 (was 1453), Payroll Entries 2 (was 2), assignments 1 (was 1), User Permissions 2848 (was 2848), no Employee or User named ZZ186, no Comment holding the marker. Email on this stack is muted (`mute_emails` is 1), so no mail went anywhere.
**Not put back, cannot be:** the one line in `security.log`, and the line in the worker logs for my job. Both are append-only.

## Not run

- The hint on a **cancelled** slip, and on a slip with the slice-181 banner (AC-41), in a browser.
- AC-54: another employee's slip, and the own Employee Advance comment, as an employee.
- A real Employee-role (stock permissions) login over Desk (F-2).
- Phone-width Desk.
- AC-37 colour by eye: measured by script (12 px, rgb 82,82,82) and seen in the screenshot, but I did not compare it to the prototype.
- AC-52 production counts, and the ones on `amata` and `dev` for `_comments` on Deleted Documents.
- Any second tenant with slips (only PPJ has any).

## Verdict for the dev read-back

**Pass with one known item.** The guard behaves as built on the new image: HR sees note and hint, a non-HR reader gets nothing by every door in the table in section 3 and on the Desk form, print and ESS render, a queued payroll run works on the worker, a fault is logged by name, and no dev user follows slips. **F-1** (an old note still readable through the list API with `fields=_comments`) is the one thing for Surbhi to decide; it matters on production only if production has such a slip (08 says 0, and AC-52a repeats the count before main).

## F-1 closed (19 Dec 2026)

Surbhi chose "add the clean-up". The release patch `slip_notes_clear_old_comments_copy_186` (commit e4930afb) empties `_comments` on every Salary Slip once; the Comment rows are kept.

Read-only check after deploy, dev containers on image `dev-2a1ce24` (includes e4930afb):

| Site | Slips with a `_comments` copy | Patch Log rows for the patch |
|---|---|---|
| ppj.dev.alvoraa.co | 0 (was 1) | 1 |
| dev.alvoraa.co | 0 | 1 |
| amata.dev.alvoraa.co | 0 | 1 |

`Sal Slip/PPJ-0379/00003`: `_comments` is now empty; its 1 HR Comment row is still there. **F-1 is closed on dev.** Production gets the same patch with the main release.
