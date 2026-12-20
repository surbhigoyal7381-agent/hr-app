# Slice 189 (ALV-733): senior architect review (step 5)

## 1. Verdict: BLOCK. Two small fixes in the new deletion job, then SHIP WITH FIXES

**The new daily deletion job (C3) can delete the wrong files, for good.** I proved both ways it can happen on `a189-bench`. Backups cannot be restored today (ALV-720), so these block the release. Each fix is a few lines. Everything else in the slice is in good shape. If she wants to ship before the fix, the C3+C9 commit can be left out (it was built as its own commit for exactly this).

This verdict is advice. She decides.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, head `d383838f`. Diff `git diff origin/dev...HEAD`, with origin/dev at `590d49fd` after a fresh fetch (merge base is also `590d49fd`, so nothing new came in since the engineer's second rebase). 68 commits, all by the one agent identity; 11 of them only touch `docs/slices/189-...`. No change under `deploy/` or `.github/` (proven, empty diff). Bench `a189-bench`, site `test_site`. I changed no source file and pushed nothing.

**What I ran (proven):**

| Run | Result |
|---|---|
| `test_inbox_parts_042` (the Home budget test D1 broke) | 32 run, OK |
| `test_employee_document_retention_189` | 14 run, OK |
| `test_joiner_joined_189` | 51 run, OK |
| `test_joiner_joined_189_proof` (the tester's, including D2, D3 and D4 now fixed) | 22 run, OK |
| My own probe script, rolled back (in the session scratchpad, not committed) | P1 and P2 below, both confirmed |

**Not run by me:** the DOM suite, the other ~25 joiner modules, the static checks. Their figures in 03 and 04 are the engineer's and tester's, **unverified by me**. Another session was running `test_joiner_joined_189_proof` on the same site when I started; I waited for it to finish before running anything.

## 2. Blockers (P1: must be fixed before release)

### B1. The document job deletes every file with the same bytes, not just this person's file (P1)

- **Where:** `alvoraa_portal/alvoraa_portal/employee_document_retention.py:90-94` (`_delete_a_file(url=...)`), called at `:107`.
- **Scenario:** Frappe gives two private files with identical bytes one shared address (`frappe/core/doctype/file/file.py` `save_file`, about line 844; `store_a_copy`'s own docstring says so). The job finds every `File` row with that address and deletes them all, bytes included. So when the CV of a person who left 6 months ago is due, the job also deletes any other record's file with the same bytes: the same person's CV on their **new** Employee record after a rehire, or the CV that HR downloaded from a Job Applicant and uploaded again, or a joiner row on legal hold that carries the same file.
- **Why it is wrong:** irreversible deletion of someone else's document, against her rule that the clock is per person. It can also defeat a legal hold on another row.
- **Proof (ran it):** two private files with the same bytes; `_delete_a_file(url=A)`: `same address: True`, then `A row exists False | B row exists False | bytes on disk False`.
- **The tests could never show it:** `test_employee_document_retention_189._file` gives every file random bytes (`frappe.generate_hash`), so no two files ever share an address.
- **Also:** `scripts/employee_document_clock_count.py` counts rows, so the dry run would not show these extra deletions either.
- **Smallest fix:** delete only this person's own copy. Look up the `File` rows by address **and** `file_name` starting `empdoc-<parent>-` (the name `store_a_copy` gives). Let `frappe.delete_doc` keep the bytes when another row still shares them (Frappe already does this, `_delete_file_on_disk`). Add one test with two files of the same bytes on two people.

### B2. One number typed on any document type starts deleting files of Active employees that night (P1)

- **Where:** `employee_document_retention.py:48-50` (`_types()` takes every type with `keep_months > 0`), `:65-68` (anything that is not "Exit date" is read as the joining-date clock). The fields are on `employee_document_type.json:131-141`. `keep_months` and `counted_from` are not required, and HR Manager has write on this DocType.
- **Scenario:** an HR Manager on DTC opens the "Aadhaar" type on Desk and types 60 in "Keep the file for (months)", leaving "Counted from" blank. That night the job starts deleting the Aadhaar of every employee, Active ones included, who joined more than 5 years ago, 200 a night, until none are left.
- **Why it is wrong:** the field's description says "Set only on the three types the joiner hand-over makes". That rule exists only in words, nothing enforces it, and the blank choice fails open.
- **Proof (ran it, rolled back):** a new type with `keep_months=1` and nothing else: `counted_from ''`, and a file of that type on an Active employee who joined before 2025 is in `_due_rows`: `True`.
- **Smallest fix:** in `_types()`, keep only types where `hr_only = 1` and `counted_from` is one of the two values, and use the joining-date clock only when `counted_from == "Joining date"`. Two lines, plus a test for each refusal. (The other option is to delete the two fields and use the `CLOCKS` constant, as C9 already does with `AUDIT_YEARS`. She approved fields, so I recommend the guard.)

## 3. Majors

### M1. Undo leaves the person's documents behind with no clock, and a full copy of the Employee record for ever (P2)

- **Where:** `joiner_joined.py:623-679` (`undo_the_press`), delete at `:655`.
- **Scenario A (proven by reading):** the press copies the joiner's files with `store_a_copy`. These are private `File` rows that hang off nothing (`employee_documents.py:42-73`), named `empdoc-<employee>-...`. `frappe.delete_doc("Employee", ...)` removes the child rows and the files **attached** to the Employee only (`frappe/model/delete_doc.py:199`, `remove_all`). So the CV, offer letter and identity document copies stay, with no row pointing at them. No clock ever reads them again: C3 reads `Employee Document` rows, and housekeeping reads the joiner row's own files. Frappe also reuses the deleted Employee's name for the next hire (`revert_series_if_last`), so the leftover files carry the next person's employee id in their names. (Supporting, not proof: `test_site` holds 647 `empdoc-` files, 363 with no matching Employee. Test cleanups also delete Employees, so I cannot say how many came from undo.)
- **Scenario B (proven by reading Frappe):** `delete_doc` is called without `delete_permanently`, so Frappe writes a `Deleted Document` row holding the whole Employee as JSON (`delete_doc.py:225-246`). That includes gender, date of birth, mobile and every ticked detail. For a person HR undoes because they never really joined, this copy outlives the 45-day wipe of gender and date of birth (counsel C4/C7, her decision 1), and nothing ever deletes it.
- **Why it matters:** two copies of personal data with no end date, from the one path whose purpose was to put things back.
- **Smallest fix:** in the undo, before `delete_doc`, delete the `File` rows named `empdoc-<employee>-` (by name, not by address, see B1). Then pass `delete_permanently=True`. Add one test that counts both after an undo.

### M2. The deletion job has no switch: deploy is switch-on (P2, needs her written acceptance or a release step)

- **Where:** `hooks.py:881` registers `employee_document_retention.daily` for every site. `daily()` (`employee_document_retention.py:160`) checks nothing. `set_the_clocks` runs at migrate.
- **Scenario:** her decision 7 says the dry-run count is "a switch-on blocker" on each real tenant. In the code, switch-on happens the first night after migrate on every tenant (DTC, aahr, Grace). The only guard is a sentence in the notes. The same is true of the Q7 company rule: it changes what HR sees on Desk the moment it is deployed. Its count script is also described as "before switch-on".
- **Why it is P2, not P1:** the three types are new at migrate, so on the first nights only rows copied by new presses, or added by HR by hand, can match. CV deletion needs a person who left more than 6 months ago (inferred from `_due_rows`). The risk is real, but it starts small.
- **Fix (no code):** put the three count scripts into the release plan as steps that run **before** `bench migrate` on each tenant, with her reading the output. A switch would be a feature flag, which the rules ban. So I recommend the release step and her written acceptance that deploy means switched on.

### M3. A rehire with the same mobile cannot be completed by anyone (P2)

- **Where:** `joiner_joined.py:177-187` (`manager_can_press`), `:313` (the duplicate refusal), `joiner_to_employee.py:112-120` (`_leave_it_to_the_manager`, called from `details_for_a_new_employee` and `link_the_employee`).
- **Scenario:** an ex-employee (Left) comes back. HR invites them with the same mobile number. On the day, the manager presses Joined and gets "A person with this mobile number ... already has an employee record. Tell HR." HR opens the joiner form to link the person by hand and is refused: "{manager} marks this person as joined on the day ... Please wait for them. If they cannot, mark this person as did not join, or set another reporting manager." Both suggestions are dead ends. Did not join makes the row Cancelled, and the link needs Submitted (`_must_be_ready`). Any new manager can press too, so the refusal stays. The only way out is to clear the reporting manager on Desk, which nobody is told.
- **Why it is wrong:** spec §edge cases (`02-functional-spec.md:475`) says "The duplicate guard refuses; HR uses the existing manual path." That path is blocked.
- **Smallest fix:** `manager_can_press` returns False when `_duplicate(row)` is true, so HR's manual path opens exactly when the press cannot work. Add one test.

## 4. Minors

| # | P | Finding | Where |
|---|---|---|---|
| m1 | P3 | Audit rows the undo keeps (source "Employee document", D3 fix) have no clock at all. This is already an open question in 03. It needs her one-line answer, not code. | `joiner_joined.py:641-646` |
| m2 | P3 | C9 finds "joiner" audit rows by the prefix "Joiner" on the source name. Any later slice that adds a source starting "Joiner" joins the 5-year deletion without anyone deciding it. A fixed tuple of today's sources is safer, and just as short. | `employee_document_retention.py:124-127` |
| m3 | P4 | A document row that fails every night keeps its place in the 200, and is logged every night. 200 such rows would stop the job for good. Unlikely, but nothing would notice except the Error Log. | `employee_document_retention.py:101-119` |
| m4 | P4 | `_hr_type_is_safe` repeats the `HR_FILE_TYPES` check its caller already made (the tester found the equivalent mutant). | `joiner_joined.py:144-147` |
| m5 | P4 | `_duplicate` is raw SQL with `regexp_replace` over the company's whole Employee table on each press. Acceptable: there is no ORM form of it, and it runs once per press. | `joiner_joined.py:223-233` |

## 5. Prototype v3: built vs agreed

| Difference | Source | My call |
|---|---|---|
| First day is "today", no picker | her D12 | Agreed earlier. Fine |
| WhatsApp through the phone's share sheet, or copy then empty WhatsApp | SEC-7 (no message in a URL) | Fine, safer than drawn |
| Welcome card names the HR inviter and HR phone | her decision | Fine |
| Joining soon = 14 days | prototype | Fine (the spec's "no cap" note is now stale) |
| "Pressed by mistake? Tell HR" on both sheets | her R2 | Fine |
| Desk: "Set a new date", "Mark did not join", "Undo" under a **Joining** menu | engineer | Needs her nod only. Tidier than loose buttons |
| "Not here yet" is a list of five, not a text box | counsel C6, her decision | Fine |
| "they / their" instead of "he / his" | engineer | Tell her. Better for a mixed workforce |
| Payroll warning says "for this period", not "December" | engineer | Tell her. Small |

None of these blocks. Not checked by me: the Desk form, real phone widths, 200% text (also not automated; 04 §6 lists them for a human).

## 6. AC verification (summary; the per-AC table is in `04-test-report.md` §2, and I checked the ones below myself)

| AC | State | Evidence (mine) |
|---|---|---|
| AC-22/23/29 press makes one Employee from row and server values only | met | read `joiner_joined.py:289-345`, `_make_the_employee`; tester's signature test |
| AC-25 double press | met, inferred | `for_update` lock at `:170`; proven by a spy only, never two real connections (open in 04) |
| AC-27 duplicate guard | met for the press; **the HR path behind it is blocked (M3)** | read |
| AC-28 one refusal sentence | met | read `_row_for_the_manager` |
| AC-38 press time | met to her Q1 wording | tester's 1.08 s / 1.44 s, not re-measured by me |
| AC-66/71 Home cost | met | `test_inbox_parts_042` 32 OK (ran it) |
| AC-67 Desk half | left out by her decision 20 Dec | recorded in 00 |
| AC-99 to AC-105 document clocks | **partial**: right for the slice's three types, wrong for shared files (B1) and blank clocks (B2) | probe |
| AC-104 legal hold | met for the person's own Employee; can be defeated through a shared file (B1) | read `_due_rows:57` |
| AC-106 to AC-108 45-day wipe | met | read `joiner_housekeeping.py:263-301`; `between` guards the empty date |
| AC-119 to AC-125 undo | **partial**: the Employee is deleted safely when nothing links to it; the copies and the Deleted Document copy stay (M1) | read; tests read |
| AC-126 to AC-131 audit clock | met; m2 is a future risk | read `_due_audit_rows` |

## 7. NFR and the seven dimensions (impact analysis claim vs what I found)

| Dimension | 03 says | I find |
|---|---|---|
| Performance | neutral | Agree. Home 32/32 in budget (ran). One whole-site cache clear per press, after the commit (ALV-724 override, `overrides/employee.py:61`). The undo deletes the Employee without a site-wide clear (read: ERPNext `Employee.on_trash` has none). Not measured: 1,000 rows on Home, 12 files on a slow phone |
| Security | improves | Agree. 11 POST-only endpoints. Each checks the caller on the specific row and company, on the server: manager by `reporting_manager` + company + Active + enabled login; HR by role + row permission + `_in_scope`; undo HR Manager/System Manager only. Each `ignore_permissions` is commented and counted in `CEILINGS`. Q7 list and open rules match |
| Reliability | improves | Mostly agree. Press is one transaction, and the bytes of a failed press are removed. The deletion job has no switch (M2) |
| Scalability | neutral | Agree. Batches of 200 (C3) and 200 joiner rows (C9); the cap is real (read `_due_rows:69-73`, test with BATCH=2) |
| Maintainability | neutral | Agree. One new module, the rest extends existing code |
| Data integrity | improves | **Degraded in two places the analysis did not see:** B1 (deletion by shared address) and M1 (orphan copies after undo). The empty-date class is handled correctly (housekeeping `between`, retention `isnotnull`) |
| Compliance / privacy | improves | **Partly.** C3 deletes too much (B1, B2). Undo keeps too much (M1). Everything else is discharged |

## 8. Compliance: each obligation against a mechanism and a test

| Obligation | Mechanism | Test | State |
|---|---|---|---|
| C1 screen line | `portal.js` sign-in sheet | DOM | discharged |
| C2 manager cancel + 72 h / 6 h | `cancel_password_now`, shared `cancel_and_record` | A: presser only, once | discharged (counsel still to confirm the wording) |
| C3 document clocks | `employee_document_retention.delete_the_documents` | R | **partial** (B1, B2) |
| C4/C7 45-day wipe of gender, DOB, reason | `_clear_the_early_fields` + history sweep | A, R | discharged; **undo's Deleted Document copy escapes it (M1)** |
| C6 fixed reasons | `REASONS`, `_clean_reason` | A | discharged |
| C8a own CV and offer letter | `person_may_see` on the two read paths | A, P | discharged |
| C8b undo, tell Payroll and Leadership | `undo_the_press`, `_undone_lines` | A | **partial** (M1) |
| C9 audit 5 years | `delete_the_audit_rows` | R | discharged (m2 is a future risk) |
| Her decision 7: dry run before switch-on | none in code | none | **not discharged by a mechanism**: release step (M2) |
| PRIV-5 no stored notice | none written (read) | not counted (04) | partial, as 04 says |

## 9. What to delete

- Nothing large. The slice stays on the cheapest rungs: fields on the existing row, the existing log, one new module, no new DocType.
- `_hr_type_is_safe`'s first half (m4).
- If she prefers it to the guard in B2: the two fields `keep_months` and `counted_from`, in favour of the `CLOCKS` constant. Counsel's numbers are not the employer's choice, which is the same reason C9 already uses a constant.
- `scripts/gender_list_check_189.py` could be one query in the release plan. Keep it if DevOps wants a script; it writes nothing (read).

## 10. What was done well

- **Every refusal of a press is one sentence**, and the caller is re-read from the database under the row lock. That prevents both the probe-the-rows leak and the stale-manager press.
- **Empty-date bug class closed twice.** The housekeeping clock uses `between` with a floor date, and the retention clocks use `isnotnull`, each with a comment saying why. That is the defect that would have erased every undated row.
- **"Left with no relieving date" is kept and counted**, never deleted on a guess.
- **The undo keeps who-looked audit rows** and re-points them, instead of deleting them to get past the link check.
- **The deletion and the undo were built as their own commits**, so either can be left out of a release.

## 11. Confidence and open questions

- **Proven:** B1 and B2 (probe output above); the code paths for M1, M2 and M3 (file and line read); the test results in §1.
- **Inferred:** that nothing old matches C3 in the first weeks after deploy (M2); the two-connection race (spy only).
- **Not checked:** real tenants (no access, and not allowed); Desk screens and phones; DOM and static checks after head `d383838f`; how many of the 363 orphan copies on `test_site` came from undo.
- **Must know, holds the verdict:** none. B1 and B2 are defects whatever the answer.
- **Should know:** m1 (does the kept audit row need a clock?); M2 (does she accept that deploy = switch-on, with the counts run before migrate?).

Subtract pass: I removed a finding about the HR rows' unbounded `not_here_on` read (bounded by the 200 limit and the erase clocks, so not a real failure). I also removed a finding about the `Has Role` re-insert in undo (it is stripped again in the same transaction).
