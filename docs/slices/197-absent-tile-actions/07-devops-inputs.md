# 07 - DevOps inputs, slice 197 (ALV-756), "mark as left" from the absent tile

Sections 1 (brief), 2 (design) and 3 (requirements) together, 21 Dec 2026. Read only: this worktree, branch `slice/197-absent-tile-actions`, plus `git diff` against branch `slice/191-acting-for-a-report` (read from git, no checkout). Nothing was run on any bench, dev or production. No container was started. Labels: **proven** = I read the file named; **inferred** = follows from what I read; **not checked**.

## Bad news first

**P2 - Every "Mark left" still clears the whole site cache once, for everyone.** ALV-724 moved the clear to after the commit. It did not remove it (`alvoraa_portal/overrides/employee.py:41-48, 66-72`, proven). HR's press itself is fast. The next page each user opens right after it rebuilds its DocType metas. One press is fine. Several in a row, or a press while the site is busy, is not (OPS-1).

**P2 - The ERPNext half of the save was not read.** ERPNext's Employee code is not in this worktree (searched). I cannot say what its `validate` demands for Left (a relieving date?), or whether `update_user_status` disables the login. OPS-2 makes the engineer read it.

## What saving an Employee as Left runs (proven, by reading hooks)

| Step | What it does for a Left save | Source |
|---|---|---|
| ERPNext `on_update` (our copy) | NSM tree update, one deferred whole-site cache clear, then user update steps if the person has a login | `overrides/employee.py:66-76`, wired at `hooks.py:1293` |
| `hrms` Employee `validate` x2, `on_update` x3 | onboarding checks, document checks; approver roles (only if leave or expense approver set); a realtime refresh; onboarding summary copy (returns at once without documents) | `hrms/hrms/hooks.py:254-262`; `employee_master.py:48-98`; `employee_documents.py:299-308` |
| Portal `on_update` x8 | portal context cache for the person and their manager; **phones and invite codes blocked** (`field_checkin.py:1239`); manager permissions revoked (`manager_scope.py:168-189`); own-record rule; **open leaver reports closed, and each reporter told once in the bell** (`leaver_report.py:308-329`); photo handler (returns unless image changed) | `alvoraa_portal/hooks.py:403-436` |
| Emails | **None found** in these handlers. `_tell` at `leaver_report.py:72` I did not read to the end, so a bell-only claim is **not checked** | |
| Queued jobs | **None found** in the handlers I read. Not checked for ERPNext's own code | |

Failure half way: it is one request and one database transaction, so a thrown refusal rolls back everything, including the cache-clear queue (`employee.py:21-24`, inferred from the ALV-724 note, which cites Frappe at `database.py:1200`, not re-read here). The leaver-report and photo handlers swallow their own errors and log them (`leaver_report.py:328-329`). So **a Left save can succeed while the reporters' bell line failed**. That is acceptable; OPS-5 says to log it without a name.

## Time on a phone

- **Measured by the ALV-724 author, not by me:** one joiner press 937 ms after the fix, 2,210 ms before (three presses each, that branch's bench). It is a different save, so it is only a guide. **Mark left has no timing yet.**
- The 3G budget is 2.5 s for a page load (`nfr-budget.md`). A press is not a page load, but HR is on a laptop. The manager's "Left?" button only opens the 089 form and saves nothing here. It uses `send_leaver_report`, already limited to 10 per user (`leaver_report.py:109`), with no queue.

## Does it need a migrate?

**Expected: no, with one thing to prove.** The switch is slice 194's per-company Custom Field, added by 194's own `after_migrate` (194 spec, `02-functional-spec.md:840`). Slice 197 adds no field, no DocType, no patch, no hook, no setting. The "note on the record" (her decision 5) should be a stock Comment on the Employee, which needs no migrate. **If the engineer adds anything that needs one, say so before the strategy gate.**

## Release order and collisions

1. **194 must be on dev and on main before 197.** Without 194's field the buttons have no switch and no list to sit on. **Not checked:** 194 has no code on its branch yet (docs only, tip `ef7147ba`).
2. 197 and 191 both change `ess/portal.js`. 191's hunks are at lines 6875-8651 and 20717-21295 (Attendance and trend forms, read from `git diff`). The 089 form 197 changes (D2, D3) is at `portal.js:17603-17850`. **No overlap today, same file, so a rebase is needed.** The 194 tile's file is not yet known; if it is also `portal.js`, expect a text conflict. Rebase on `origin/dev` after each of 194 and 191 land, and read the incoming diff (CLAUDE.md section 1).
3. 197 and 191 both touch `hooks.py`; 191 adds lines in the Attendance Correction blocks (`hooks.py:306, 325, 346`). 197 should add **no** hook line (OPS-4).

## Rollback (be plain about it)

**Rolling the code back does not bring anyone back.** A person marked Left stays Left, their relieving date stays, their phones and codes stay blocked, the reports stay closed (the hook writes real rows). Redeploying the previous image tag with migrations off only removes the buttons. To turn the buttons off fast, untick 194's company box (it gates the server too, per the design, `01b-ux-design.md` section 10 item 2). A wrong person is fixed in Desk (status Active, clear relieving date) and their phone must be re-invited; that is her decision 4. **The backup restore path is broken (ALV-720, memory, 18 Dec): do not count a restore as a rollback.** Whether the rollback tag exists in the package I would pull from: not checked.

## OPS rows (Decision column is for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Time one real Mark left on the local bench with a login-holding employee and print the milliseconds. Run it twice in a row and read how long the next Home load takes. Fail the slice if the press is over 2.5 s on the local bench, or the next Home load is over 2.5 s. | Only the joiner press was ever measured, and the whole-site clear still happens. | HR presses on a busy morning and everyone's next page is slow, with no number to compare. | P2 Recommend | |
| OPS-2 | Engineer reads ERPNext Employee `validate` and `on_update` for status Left on the bench, and writes down: is a relieving date required, is the login disabled, anything queued. Put the answer in the impact analysis. | That code is not in this worktree. | The sheet's date rule, or the "login still works" surprise, is found after release. | P2 Recommend | |
| OPS-3 | One test: HR with a company box off is refused by the server, and the same call on with the box on saves status Left and the date the HR user gave. Also test the date in the past by 20 days: **nothing is recalculated** (count Attendance and Salary Slip rows for the person before and after, expect equal). | A past relieving date is the whole point of the slice. I found no handler that rewrites Attendance or slips (inferred from the hook list above, not run). | Someone assumes old months are corrected, or they silently change. | P2 Recommend | |
| OPS-4 | The slice adds no hook, no scheduled job, no queue, no Custom Field, no DocType. Write that as a footprint test, as 194 does (AC-71 pattern). | Matches "reuse 194's field". Keeps a migrate out of the release. | A "small" slice quietly gains a migrate and needs a rehearsal. | P3 Recommend | |
| OPS-5 | When the reporter's bell line fails, the log line names the case id and company, **never a person's name**. Grep the failure text. After release, watch the Error Log count for "089 leaver report" per day on dev, not names. | `leaver_report.py:329` logs the employee id, not the name (proven); the note comment must do the same. | Names in logs. | P2 Recommend | |
| OPS-6 | The note on the record (decision 5) is written inside the same save transaction, as a stock Comment, after the status change. Test: a refused save leaves no note. Test: the note carries the HR user, the tick wording and the time, and no reason text. | Otherwise a note can exist for a save that did not happen. | A false audit line. | P1 Recommend (counsel needs it) | |
| OPS-7 | Double press: two requests within a second for one person must end with one note and one Left. The 089 code already locks the row for reports (`leaver_report.py:152`); the HR path should read the status inside the save and answer "already left" for the second. | Phones double-tap on slow answers. | Two notes; an HR user sees an error on a success. | P2 Recommend | |
| OPS-8 | Give the HR call a 10-second client limit like 194's OPS-9, and make the sheet show "Could not save, check the list before trying again". Disable the button while it is in flight. | `send()`/`gpFetch` have no time limit today (194 §2). On a hang HR presses again. | Repeat presses; per-IP limit 120 a minute (`nginx.conf:347`, from 194's note). | P2 Recommend | |
| OPS-9 | After release, check on dev only: status counts of Left per company before and after one test press (count, not names), the phones for that test person show blocked, the open report closed. Release gate: dev's Deploy log lists the same image tag on every app container (lesson 2). | Proves landing three ways, not "green". | A green deploy of the wrong tag. | P2 Recommend | |

## Not checked

- ERPNext Employee code (OPS-2). `_tell` full body. Whether Employee or Company keeps change history (194 spec says check). 194's code (not written). Production state, dev state, container tags, disk. Message-queue effect on Redis size from one press: expected zero (no job found).

## Subtract pass

Removed from my draft: a rate limit on the HR call (the 10 a user limit exists on the manager path and HR is a few people), a nightly job to catch missing notes, a separate dashboard for Left counts, and a rehearsal on a copy (no migrate, so `REHEARSAL.md` does not apply unless OPS-4 fails). Kept nothing for "later".

**Correction (21 Dec 2026, checked in git):** slice 194's branch already carries its code, not only documents. The tile is in `absent_without_leave.py`, `home.html` and the `aw` block of `portal.js`. Slice 197 edits that same block, so it is built on top of 194's branch, after 194 is finished.

**Correction (21 Dec 2026): OPS-6 and the "one transaction" claim are replaced by SEC-6 in `01c`.** Read in the pinned Frappe source, not run: marking a signed-in person Left signs them out, and Frappe commits at that point, before the save has finished. So a later failure does not undo the Left. The note on the employee's record is written before the save, not after, and the screen must not say "Nothing was changed" after a crash.
