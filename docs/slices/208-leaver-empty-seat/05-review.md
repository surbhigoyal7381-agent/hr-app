---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 05-review (senior architect review, step 5)
reviewer: hrms-technofunctional-reviewer
date: 2026-12-24
read: worktree /Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat, branch slice/alv-793-leaver-empty-seat, head 487814da, on origin/dev e272696d (confirmed: origin/dev is an ancestor; 8 commits ahead; worktree clean; branch not on any remote)
frappe source read: container a194-bench (image alvoraa-app:dev-52f54cf, same tag as the engineer's test stack), Frappe 16.35.0, read only. No container started.
risk tier: 1
---

# 208 review: a leaver's seat shows as empty

**Verdict: BLOCK. One fix is needed before any push: a real DTC employee's name, last day and seat is written in a committed slice doc.** It takes about 10 minutes to fix. After that the slice is SHIP WITH FIXES, and one owner decision is still open (S1).

**I ran no tests.** I was asked not to start containers. Every test result below is the engineer's figure, and I have not checked it. What I did run myself: `py_compile` on the 5 changed Python files (all compile), `scripts/check_app_integrity.py` ("1378 checks, OK - all consistent", the same as the engineer's figure), a name and id scan of the diff against the DTC extract, and reads of Frappe's `db_set`, `save_version` and ERPNext's `validate_status` in the running bench. `ruff` is not installed on this Mac, so I did not check it.

**Upstream gap:** the slice has only `00-impact-analysis.md` and `03-implementation-notes.md`. There is no brief, design, security/privacy requirements, functional spec or test report. So the compliance axis **cannot be reviewed against SEC/PRIV items**, because none were written. I reviewed against the 10 approved decisions instead (section 4).

## The outcome, in one example

**The example:** Zoya in HR marks Anil (Store Manager, Ambala) as Left on 24 Dec. His last day was 20 Dec. Sunita joins as Store Manager, Ambala, on 2 Jan.

**Today (on dev):**
1. Zoya saves Anil as Left. His seat link stays open.
2. The chart keeps showing Anil in the seat. It never reads "Vacant".
3. Sunita joins. She lands in the "In no seat" tray, or is refused with "that seat is full".

**After this slice:**
1. Zoya saves Anil as Left. In the same save, his seat link ends on 20 Dec. The save costs a few extra small writes. A save that does not change the status or the last day costs nothing extra.
2. From 21 Dec the chart shows the seat as Vacant to people who could already see it. A chart for 15 Dec still shows Anil.
3. Sunita joins. She is the only Store Manager at Ambala and there is exactly one such seat with room, so she is put in it on 2 Jan.

| Who | Today | After |
|---|---|---|
| Zoya (HR, no right on positions) | leaver stays in the seat | seat ends; no extra right needed |
| Anil (the leaver) | name and photo stay on the chart | gone from 21 Dec; history kept |
| Sunita (joiner) | waits in the tray | seated when there is exactly one fit; otherwise tray, as before |
| Anil's team | seats stay under his seat | the same |
| A colleague who cannot see notices | sees nothing early | the same, as long as the future-date rule holds (S1, S3) |

**Still not handled (S1):** if Zoya marks Anil Left on 24 Dec with a last day of **31 Dec**, nothing is written and nobody is told. Anil stays in the seat until another session's nightly job (ALV-791) exists, or until someone saves him again.

---

## 1. Blockers

### B1. A real employee's exit is in a committed doc. P1, Blocker (privacy). Proven.

- **Where:** `docs/slices/208-leaver-empty-seat/00-impact-analysis.md:146`, committed in `330e9bba`. The example sentence names a person, gives his last day (13 Nov) and his seat and branch.
- **Proof:** the same name is in `/Users/mac/hrlocal-data/dtc-positions-2026-12-24/1-leavers-still-in-a-seat.csv`, on a row with a 13 Nov last day. A scan of the full diff against the 146 names in the two extract sheets found this one match. A scan against the 203 employee and link ids found 0 matches.
- **What happens:** once pushed, a named DTC employee's leaving date and seat sit in `dev` history for good. The analysis itself (section 5, privacy row) says names "stay in `~/hrlocal-data`, never in the repo".
- **Not P0:** `git branch -r --contains 330e9bba` returns nothing, and the branch is not on origin. It has not left this Mac.
- **Smallest fix:** change the example to a made-up name and seat, and rewrite commit `330e9bba` on the slice branch (a fixup and rebase of the slice's own unpushed commits). A later commit that edits the line is not enough, because the name would still be in the pushed history.

## 2. Should fix

### S1. A future last day frees nothing, and nothing in this slice tries again. P2, needs the owner's decision. Proven.
- **Where:** `register.py:1018-1027` (`WRITE_FUTURE_LAST_DAY = False`) and `register.py:1050-1051`.
- **What happens:** HR marks Ravi Left with a last day of 31 Dec → `free_seats` returns `waiting_until` → the hook drops it and tells HR nothing → Ravi stays in the seat in January. That lasts until ALV-791's nightly job exists, or until the Employee's status or last day changes again.
- **Why it is a finding:** decision 3, which the owner approved, says "use the last day". The hold-back comes from a rule relayed by another session that was never confirmed here. It is the safer side for privacy, but it changes approved behaviour, and the change is not written in `00` §11. Slice 197 refuses a future date, but Desk and Employee Transfer do not (inferred; I did not count how often it happens).
- **Fix:** ask the owner one question (see section 9). Until then, do not switch this on for DTC unless ALV-791 is also there or someone accepts the gap in writing. Optionally add one `_say` line in the hook telling HR when the seat will free.

### S2. Called with no last day, `free_seats` writes yesterday, not the person's real last day. P2. Proven by reading; the effect on ALV-791 is inferred.
- **Where:** `register.py:1049` (`last = ... add_days(today, -1)`).
- **What happens:** the relayed contract is that ALV-791 calls `free_seats(employee, last_day=None)` for people whose last day has passed. Take Anil, last day 20 Dec, with the job running on 23 Dec. The link ends on **22 Dec**, so the charts for 21 and 22 Dec still show him in the seat. If the job is a week late, the history is a week wrong. "Links that began after the last day" are also judged against the wrong day.
- **Fix:** when `last_day` is None, use `Employee.relieving_date` if it is set, and only otherwise yesterday. That is one `get_value`, which can share the existing status read at `register.py:1052`. Or agree with ALV-791 that it always passes the date. Settle it before ALV-791 is built.

### S3. The script writes a future end date, which the hook refuses to do. P2. Proven by reading; whether DTC has such rows is not checked.
- **Where:** `scripts/alv793_seat_the_unseated.py:88` sets `end = relieving_date` with no "after the run day" check, then `:342` calls `register._end`, which ignores the switch.
- **What happens:** a person who is Left with a last day after the run day gets that future date written on their seat link. Every role with Read on Alvoraa Position Assignment can read it (HR Manager and System Manager in the shipped file, `alvoraa_position_assignment.json`, plus any role a tenant adds). That is the notice leak the switch exists to stop.
- **Fix:** put any row whose `end > as_at` on the "needs a look" sheet instead of the leavers sheet. Two lines.

### S4. The script's undo opens a link that had an end date before. P3. Proven by reading.
- **Where:** `script:328` stores `"to_date_before": None` for every ended link, and `script:412` puts back `None`.
- **What happens:** say a leaver's Permanent link already ended on 31 Mar 2027 (a fixed-term seat; `script:73` keeps links that end after the run day). The run ends it on the last day. Undo then sets it to **no end at all**, not back to 31 Mar.
- **Could the test have shown it?** No. `test_undo_puts_every_row_back` has no link that ends in the future, so it passes whatever happens to that field.
- **Fix:** store the link's real `to_date` (it is already fetched at `script:70-71`), and restore that value.

### S5. The plan and undo files are not tied to a site. P3. Proven by reading.
- **Where:** `script:453-454` writes only the fingerprint. `script:389-416` never checks `undo["site"]` (which is not stored) or `undo["company"]` (which is stored and never read).
- **What happens:** someone runs `--undo --site <production>` with the undo file from the dev rehearsal. Production leavers' links whose `to_date` matches are opened again (`:411-412`), and seat counts go back down (`:408-409`). Meanwhile the people production seated stay where they are, because their tag carries the production run id. The result is seats filled past their count, half undone.
- **Fix:** write `site` and `company` into `plan.json` and `undo.json`, and refuse when `--site` or `--company` differ.

### S6. The hook has no savepoint, so a half-done end survives and is never retried. P3. Inferred from reading.
- **Where:** `register.py:1009-1015`, compared with `_seat`, `hiring.py:230-252`, which does use one.
- **What happens:** `free_seats` ends link 1. On link 2, a fault comes after `db_set` and before `restore_delegation` (for example a lock timeout). The exception is caught and the Employee save commits. Link 2 is ended, but its approvals were **never handed back**. A later save skips the link (`to_date <= last`), and the hook re-runs only when the status or last day changes. The cover's approvals stay with a person who has gone, and the only trace is one Error Log line.
- **Fix:** `frappe.db.savepoint(...)` before `free_seats`, and `rollback(save_point=...)` in the `except`. That is 4 lines, the same pattern as `_seat`.

### S7. A Left person's "never held" link is erased with no copy kept. P3. Proven by reading; the scenario is inferred.
- **Where:** `register.py:1063-1064`, `delete_permanently=True`.
- **What happens:** Tara is marked Left (last day 20 Dec) by mistake. She is set back to Active; ERPNext keeps the old last day. HR places her again from 24 Dec. On 10 Jan she is marked Left and nobody changes the last day. Her link from 24 Dec "began after the last day", so it is deleted permanently. Two weeks of a seat she really held are gone, with no Deleted Document to bring back.
- **Fix:** drop `delete_permanently=True` in the hook path, so Frappe keeps a copy in Deleted Documents. One argument. The approved rule (delete) stays the same. The script is fine as it is, because it has `undo.json`.

### S8. The joiner route puts a person in a seat with no opening behind it. P3, needs a written acceptance, no code. Proven by reading.
- **Where:** `hiring.py:261-307`. The SEC-7 comment at `hiring.py:235-239` justifies `ignore_permissions` by "an opening somebody with that right linked to this seat". On the new route that justification is false.
- **What a seat gives (proven):** the chart window around the seat (`api.py:980-1008`). A seat with seats under it counts as "manages people" (`api.py:962-967`), and that gives the **whole chart** when `alvoraa_org_managers_see_all` is on (`api.py:930-931`). It gives **no approvals**: `_seat` sets `delegate_authority: 0` (`hiring.py:221`), and a Permanent link never delegates (`alvoraa_position_assignment.py:269`). Nothing outside `alvoraa_org_structure/` reads seat links (grep: 7 files, all in that module).
- **Is it a privilege problem?** Inferred: **no new reach for the saver.** Anyone who can save Employees can already give the joiner the same "manages people" reach by pointing someone's `reports_to` at them (`api.py:957`). A crafted designation and branch can only land the joiner in a seat that is Active, in the same company, the only match, and has room. The saver must already be allowed to create an Employee in that company (and, for branch-restricted users, that branch; inferred from Frappe user permissions, not tested).
- **Fix:** rewrite the SEC-7 comment for both routes. Then ask `hrms-security-privacy-engineer` for a one-line acceptance in `06`.

## 3. Nice to have

- **N1. Delete the switch.** `WRITE_FUTURE_LAST_DAY` (`register.py:1018-1027`) and its test (`test_leaver_seat_208.py:135-142`) form a feature flag for a rule nobody has decided. Keep the "hold back" line, and write the other branch when the owner decides.
- **N2. Delete `register.py:966`.** Frappe 16.35 `db_set` already loads `_doc_before_save` when it is empty (`frappe/model/document.py:1539-1540`). The line costs one extra query per link. Version rows are the same either way.
- **N3. Call `a.save_version()` after the hand-back block** (`register.py:968`, compared with `:985-988`). The Version row would then also record the removed approval rows, which is what someone reads in a grievance.
- **N4. Pre-existing, not from this slice:** approvals go back to whoever held them before the cover (`alvoraa_position_assignment.py:313-317`), even if that person has since left or HR has changed it. This slice makes it routine. Raise a ticket.
- **N5. Make one test stricter.** `test_a_fault_in_the_hook_never_stops_the_employee_save` (`test_leaver_seat_208.py:216`) passes on any old Error Log row with that title. Count before and after, as `:299-302` does.

## 4. Approved decisions, checked against the code

| # | Decision | Result | Evidence |
|---|---|---|---|
| 1 | Left ends every seat link | **met, but see S1** | `register.py:994-1015`, `:1052-1069`; tests `:77-113`. A future last day waits |
| 2 | Inactive does not free a seat in the hook | met | `register.py:1007`; test `:188-196` |
| 3 | Last day; none → day of marking; before the start → delete | **partial** | Future last days are held back on an unconfirmed relay (S1). The "none" case is reachable only from direct calls, because ERPNext requires a last day on Left (`erpnext/setup/doctype/employee/employee.py:293-294`, read). S2 and S7 |
| 4 | DTC: raise seat counts | met | `script:158-163`, `:350-352`; apply test `:160-161` |
| 5 | Department stays in the DTC key | met | `script:137`; `hiring.py:284-285`; tests |
| 6 | Seat a joiner only when exactly one seat fits | met | `hiring.py:261-307`; 11 tests `:268-358`. See S8 |
| 7 | Who sees the empty seat is unchanged | met | no reader of seat links was changed (diff) |
| 8 | Seats stay under the empty seat; people follow their manager | not checked by me | the engineer read `portal.js`; nobody ran it in a browser |
| 9 | Dev copy first, then DTC on the owner's word | not started | correct for this stage |
| 10 | No health-screen check | met (nothing built) | diff |

## 5. Non-functional checks, and the seven dimensions

**Saving an Employee (ALV-724 was a save that wiped the whole site cache).** Proven by reading: the hook returns on its first line unless the status is Left, and on its second unless the status or last day changed (`register.py:1007-1010`). Both checks read the copy Frappe already loaded, so they make **no query**, and no cache is cleared. A Left save adds one list read, then about 5 small writes per link. Nothing was timed.

**Every way an Employee is saved:**

| Save path | Runs the hook? |
|---|---|
| Desk save, bulk edit, slice-197 "mark left" | Yes; they call `doc.save()` (`absent_without_leave.py:619`, read) |
| Data Import | Yes (the engineer read `importer.py:289`; I did not re-read it) |
| Slice-182 joiner handover | Inserts; Left is never set there |
| Employee Transfer | **No.** It uses `db_set("status","Left")` (`employee_transfer.py:66-67`). Known debt; the owner chose no detector (decision 10) |
| Re-activation | Does nothing (tested) |
| Rename or merge | No hook. The links follow the rename |

| Dimension | Analysis said | What I found in the code |
|---|---|---|
| Performance | neutral | neutral (proven by reading; not timed) |
| Security | neutral | **slightly worse:** a new route creates a seat link with no opening (S8), and a new `ignore_permissions` permanent delete (S7). No new endpoint: neither `free_seats` nor the hook is whitelisted |
| Reliability | improves | improves, but a half-done write can survive (S6) and a future last day waits (S1) |
| Scalability | neutral | neutral |
| Maintainability | neutral | neutral. `_seat` removes a copied block. Two lines to delete (N1, N2) |
| Data integrity | improves | improves, with three gaps: permanent delete on a stale last day (S7), inexact undo (S4), and dates in the ALV-791 contract (S2) |
| Compliance / privacy | improves | **worse until B1 is fixed.** Also S3 |

## 5b. Compliance (against the approved decisions; there are no SEC or PRIV items to check)

| Obligation | How the code meets it | Test | Result |
|---|---|---|---|
| No names in logs | ids only (`register.py:1013-1015`, `hiring.py:244-247`) | none asserts the text | discharged, by reading |
| Sheets with names stay out of the repo | `script:425-428` | `test_the_sheets_must_stay_outside_the_repository` | discharged |
| No real names in the repo | none | none | **not discharged (B1)** |
| History kept, not deleted | `_end` with a Version row from Frappe's own `save_version` (`document.py:1588-1611`) | `test_ending_a_link_leaves_a_version_row` | partial (S7, N3) |
| No early notice of a leaving | the hold-back switch | `:123-133` | partial (S3: the script ignores it) |
| Who may see the Version row | Version: System Manager read (`version.json`); the timeline is for people who can read the link | none | no wider than before (proven) |

## 6. What to delete
- The `WRITE_FUTURE_LAST_DAY` switch and its test (N1).
- `register.py:966` (N2).
- Nothing else. The `_seat` split earns its place.

## 7. What was done well
- **Fixed at write time, not on read.** Old charts stay true, and no reader of seat links changed. The test at `test_leaver_seat_208.py:87-93` guards that choice.
- **`db_set` plus Frappe's own `save_version`, instead of a full save or a new skip-flag on the doctype.** This is the smallest honest way. A save would run the over-full check, which refuses for the wrong reason, plus five more rules on old records. A flag would add a new bypass. The Version row is Frappe's own shape, because Frappe's method builds it.
- **The joiner rule is "exactly one fit, or nothing".** And a seat with no limit is never chosen by guess.
- **A rehire guard in `free_seats`:** a link is deleted only when the person is Left (`:1062`), and there is a test for it.
- **The script's safeguards:** the fingerprint is checked, the undo file is written to disk before anything changes, existing positions are compared before and after, and the sheets are refused inside the repo.

## 8. Confidence
- **Proven:** everything given with a file and line, the Frappe and ERPNext reads, the name and id scan, the integrity check, and the CI wiring. `ci.yml:711-712` runs **all** alvoraa_portal tests in 6 parts, so both new files run in CI. `ci.yml:750-752` runs hrms tests for 6 doctypes only, so `test_register_fill_194`, `test_cover_policy`, `test_reach` and the other org-structure tests are **not** in CI.
- **Not checked:** which of the 6 parts each new file lands in (that needs a site, so the engineer's "part 4 / part 6" is unverified); every test count in `03`; ruff; the browser; DTC data for Left people with a future last day (S3). Whether the new tests pass on an empty CI site is inferred, from the engineer's run on a fresh `test_site` and from fixtures that create their own designations, branches and departments.
- **Correction to `03`:** the rebase brought in **four** commits, not two: `3dee3e6e`, `e1848b43`, `b7d41e08` and `e272696d`, all by surbhigoyal7381-agent. They touch portal.js, a web-push test, a DOM test and the slice-201 decisions file, and no file of this slice. There are no merge commits. The tests were not re-run after the rebase.
- **Pre-existing:** `test_register_fill_194.test_the_seat_reports_the_soonest_last_day` hard-codes 1 Nov and 31 Dec 2026 (`:417-424`). It fails now and will fail completely after 31 Dec. It does not come from this slice. Raise a ticket.

## 9. Questions

**Must know (changes the verdict):**
1. When a person is marked Left with a last day still in the future, should the seat end on that day automatically (A), or only after the day has passed, once the nightly job runs (B, as built)? If B, does this slice wait for ALV-791 before it goes to DTC? *Ranked meanwhile:* P2, built as B. Owner: the user.

**Should know:**
2. Will ALV-791 pass the person's last day, or `None`? (S2.) Owner: whoever owns ALV-791.

## Subtract pass
I removed four things from my draft: a nit about the script's `--operator` value being printed and not stored, a note about two runs at once handing approvals back twice (the result is harmless), a long walk through Frappe's insert hook order, and a reach scenario for a login that has no Employee record. None of them changes a decision.
