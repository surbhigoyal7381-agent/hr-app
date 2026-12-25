# Review: the nightly job that empties a leaver's seat (ALV-791)

**Verdict: SHIP WITH FIXES. No blocker in the code.** It does what the owner approved. But the first night on DTC would also change people the one-time sheets say are "not touched" (M1). She must know that before the switch goes on. This is advice to present for a push decision. It is not permission to push or deploy.

**Read:** worktree `alv-791-nightly-job`, head `c7ea4251`, `git diff 7a6d84a5 HEAD`, base slice 208 on `origin/dev` `410be5ea` (still the tip after a fetch today). Frappe 16.35.0 and `employee_transfer.py` read inside `alv791n-bench`. No server or tenant was read.
**Ran:** `scripts/check_app_integrity.py` (1380 checks, OK).
**Did not run:** the test suite, because a test engineer is using that site. Every test figure in `03b` is unverified by me.

## The outcome, in one example (made-up people)

Zoya in HR marks Anil Left on Monday. His last day is Friday.

1. Monday: nothing is written. Anil stays on the chart.
2. Friday: nothing. It is still his last day.
3. Just after midnight on Saturday, if the switch is on: his seat ends on Friday and reads Vacant.
4. The seat link's history shows Administrator, the time, and a note that the nightly job did it.

| Who | Switch off | Switch on |
|---|---|---|
| Zoya (HR) | ends the seat by hand | nothing to do |
| Anil (Left) | stays on the chart | gone after his last day |
| An Active person with a past last day | not touched | not touched |
| A Left person covering a seat, whom the sheets say is "not touched" | not touched | **cover ended the first night (M1)** |

## Blockers

None.

## Major

### M1 (P2). The first night overrides what the sheets told her would be left alone

**Proven in code, not run.** The script and the job use different rules for the same people:

- `scripts/alv793_seat_the_unseated.py:100` leaves out anyone on the skip list.
- `:102-105` leaves out cover links (Acting, Interim, Additional Charge) and tells her: "Their link is cover, not a permanent seat. Not touched by this run."
- `register.py:1103-1110` (the job) has neither exception. `free_seats` ends every kind of link.

**Scenario:** Anil is Left and still "Acting" in a second store. The sheet says he is not touched. She reads the sheets and turns the job on. That night his cover ends. If he held the team's approvals, those go back to the earlier approvers (`_end`, `restore_delegation`). A Left person HR put on the skip list also loses their seat. No sheet said so.

Ending a leaver's cover is probably right, and it matches slice 208's "every kind of link goes". The fault is that her condition ("I read the sheets first") would not cover these people.

**Smallest fix, no code:** before the switch goes on, give her the list of Left people who still hold a link, with cover links and skip-list people marked. Put this in the switch-on steps in `03b` and `07`. Do the same on any other tenant: only DTC has sheets, so elsewhere the first run is an unseen bulk clean-up. How many people this is on DTC: **not checked**.

## Minor

### m1 (P3). Nobody can see or change the switch on a screen: her decision

**Proven.** I searched 1,230 tracked `.js`, `.html`, `.vue`, `.ts` and `.json` files. Neither `alvoraa_leaver_seat_nightly_on` nor `alvoraa_document_chase_on` appears in any. The same search does find `alvoraa_joiner_form_on` and `alvoraa_photo_in_emails` in `portal.js`, so it could have found them. `get_cover_settings`, whose docstring says a page draws it, has no caller in those files.

**Scenario:** Zoya's System Manager wants the job off tonight. There is no button. Somebody technical has to do it.

Acceptable for a switch set once per tenant, if she agrees that we set it. A screen would be extra scope. **Ask her; do not build it quietly.**

### m2 (P3). Two ways to set the switch wrongly, on the only route there is

**Proven by reading, not run.**

- **Off, sent as the number 0, is refused.** `people_settings.py:357` passes `value or ""`, so `0` becomes blank and the answer is "Give 0 or 1". The number 1 works. So a person can turn it on and then fail to turn it off the same way.
- **A stray space reads as on but is off.** `settings.py:657` checks the stripped value, but `new = cstr(value)` stores it unstripped. `" 1"` is saved and reported back as 1, while `register.py:1100` compares with exactly `"1"` and does nothing.

**Smallest fix:** in `03b`, say to send the text `"1"` or `"0"`, and give the exact command for both. The code fault is older and shared with other switches; log it separately.

### m3 (P3). If one person fails after a link was removed, that link can lose its history

**Path traced in Frappe source, not reproduced.** `delete_doc` queues `delete_dynamic_links` to run after the commit. `Database.rollback(save_point=...)` does not clear that queue; only a full rollback does. The queued step deletes the link's Version and Comment rows.

**Scenario:** Anil has two links. The first began after his last day and is removed. The second fails because a row is locked. His changes are rolled back, so the first link is back, but its history is then deleted.

Rare, and slice 208's save hook has the same gap. `03b` names it honestly. **Accept as temporary debt with an owner.** No fix needed for this push.

### m4 (P4). The note HR reads is a ticket number

`register.py:1084` and `:1137` write "ALV-791 nightly job: ended" on the seat link. HR Managers can read it. A year later, Zoya cannot tell what it means.

**Fix:** "Nightly check: seat ended because this person has left." Change the test's expected words too.

### m5 (P4). Three lines of the notes are out of date or misleading

- `03b` says the branch starts on `179f24ee` and still needs a rebase. It now sits on `7a6d84a5`.
- `03b`'s test table is for `0f05b1d6`, before the rebase. It must not be quoted for this head.
- "After `erase_due_plans`" in the daily list means nothing. Frappe shuffles the jobs before queueing (`utils/scheduler.py`, `random.shuffle(all_jobs)`), and two workers can run them together.

## Checked, and no finding

| Question | Answer |
|---|---|
| Who is selected | Links with no end date, or one of today or later, then status `Left` only (`:1103-1110`). This matches how the chart decides who is seated (`api.py:171`). |
| Rehired person | Status is Active, so not selected. |
| Two seats | Both end, in one savepoint. The job's own tests use one seat; slice 208 tests several on `free_seats`. |
| No last day | Ends as of yesterday. A link that began today is removed and noted on the seat. |
| Is the before-and-after note sound? | Yes at the default isolation level, REPEATABLE READ (seen in the local MariaDB 10.11.20 defaults): both reads use one snapshot, so another session's change cannot appear between them. The cost is two small reads per leaver. Production's setting: not checked. |
| HR edits the same link during the run | The job can overwrite HR's end date with the leaver's last day. The window is the length of the run, around midnight. Accept. |
| A deadlock | The database undoes the whole run, the outer handler logs it, and the next night tries again. Inferred. |
| Dates and time zone | `nowdate` and the scheduler both use the site's time zone (inferred). DTC's setting: not checked. |
| `erase_due_plans` | Safe in either order. A Left person's plan is already due ("left company"), and its query uses a left join, so a removed link still counts as "left seat" (`plans.py:523-570`). |
| Daily entry | `sync_jobs` creates the row at migrate and at install. A release without migrate has no job. |
| Scheduler off | The job never runs, and nothing warns anyone. If the scheduler is turned on later, a late daytime run is still correct. |

## Can a stale chart keep showing the leaver? No, on the server

**Proven by reading.** The chart reads assignments from the database on every request (`_people_in`, `api.py:161`). The caches in that module live on `frappe.local`, which lasts one request or one job.

The Employee save also clears `portal_ctx_<user>` after the commit (ALV-782). The job does not, and does not need to: that data comes from the Employee record and roles, never from seats (`hr_api.py:318-402`). Slice 208's `_end` clears no page cache either, so both routes end up the same. A page already open in a browser stays old until it is reloaded.

## Her decisions

| Decision | Result | Evidence |
|---|---|---|
| Off by default, switch per site | met | default 0; exact `"1"` check |
| "Left only" | met | `register.py:1108-1109`; `test_a_person_who_is_not_left_is_never_touched` |
| Last day today or later writes nothing | met | `free_seats` returns first; `test_a_future_last_day_waits_...` |
| Left with no last day ends as of yesterday | met | `test_left_with_no_last_day_is_ended_as_of_yesterday` |
| Off on DTC until she has read the sheets | met in code, **partial in practice** | M1 |
| Error logs carry the id only | met | id and error class; `test_it_rolls_back_that_person_only_and_logs_the_id_only` |
| SEC-4: who, when, which route | met for this job | Version row plus note; a removed link is noted on the seat. Both have tests. |

I read the tests. They check stored dates, notes and log rows, and would fail if these rules broke. Whether they pass on this head is for the test engineer to say.

## Seven dimensions, against the code

| Dimension | Engineer | My finding | Evidence |
|---|---|---|---|
| Performance | neutral | neutral | Off: one default read a day. On: two reads, then a few per leaver. Not timed. |
| Security | neutral | neutral | Not whitelisted; System Manager only (`ACCESS_GRANTING`); no new `ignore_permissions` in `register.py`. |
| Reliability | improves | improves | Savepoint per person. Also catches leavers from Employee Transfer, which skips the save hook. |
| Scalability | neutral | neutral | One transaction for the whole run; fine for a daily trickle. Largest on the first night. |
| Maintainability | neutral | neutral | Two small functions that reuse slice 208's rules. |
| Data integrity | improves, one limit | improves, two limits | No undo file, and m3. |
| Compliance / privacy | improves | improves | Leavers' names leave the chart; no name or date in notes or logs. |

**CLAUDE.md:** Frappe's own data calls, no raw SQL, one approved switch. Plain words apart from m4.

## What to delete

Nothing. The label and the accepted-key line look optional, but `get_cover_settings` fails without the label, and the switch cannot be set without the key.

## Done well

- The job calls slice 208's function instead of copying its rules, and does not edit that code.
- The note for a removed link goes on the seat, because the link's own notes are deleted with it.

## Before the next steps

1. **Before a push to dev:** a test run on this exact head. A security check of this job is also still owed: it deletes records, so it is Tier 1, and `06-security-review.md` still lists it as open.
2. **Before the switch goes on anywhere:** M1's list, read by her.
3. **Not checked:** DTC's data, scheduler and time zone; a real overnight run by a worker; the chart in a browser.
