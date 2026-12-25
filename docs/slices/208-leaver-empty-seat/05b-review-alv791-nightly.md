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

---

# Round 2 (26 Dec 2026), head `e7f55e61`

**Verdict: SHIP WITH FIXES. The code fixes are right and no code change is needed. One line is missing from the notes: nothing tells anyone to give her the list before the switch goes on at DTC (R2-1).** Ready to present for a push to `dev` once the branch is rebased and the parallel test run is green. This is not permission to push.

**Read:** worktree `alv-791-nightly-job`, `git diff 676c29b8 HEAD`. **Ran:** `check_app_integrity.py` (1381 checks, OK) and a trial merge with `origin/dev` (no conflict). **Did not run:** any test. The 779-test figure in `03b` is the engineer's, not verified by me. The owner's decisions are as passed on by the coordinating session.

## One example (made-up people)

Meera is a System Manager. She wants the nightly job off tonight.

1. **Before:** she sent the number 0 and was refused. If she had sent `" 1"` earlier, it read as on while the job was off.
2. **Now:** the number 0 turns it off. `" 1"` is saved as `1`, and the job runs.
3. If somebody emails her a link that would flip the switch, following it is refused.

| Who | Before | Now |
|---|---|---|
| Meera (System Manager) | could be caught by a link; 0 refused | a link is refused; 0 means off |
| HR Manager | told the switch is about "who may see the org chart" | told it is about emptying leavers' seats |
| HR reading a seat's history | "ALV-791 nightly job: ended" | "Nightly check: seat ended because this person has left." |

## Are the findings closed?

| Finding | Result | Evidence |
|---|---|---|
| M1 first night goes past the sheets | **decided by the owner: no exception. One step still missing, R2-1** | `03b`, owner decision 2 |
| m1 no button on any screen | **still open for her.** It is not among the four points she accepted | `03b`, "Read first" 2 |
| m2 number 0, stray space | closed on both routes | `people_settings.py:358`, `settings.py:659-664`; `test_what_is_saved_is_what_the_job_reads` |
| m3 rare lost history | accepted by the owner | `03b`, decision 3 |
| m4 ticket number in the note | closed; no name or date in it | `register.py:1084`, `:1134-1138` |
| m5 stale notes | closed: base, tested code and test table are updated | `03b`. The daily-list order is still mentioned but nothing relies on it |
| Security F1 a link can flip the switch | closed | `settings.py:479`; the new test checks the allowed methods and Frappe's own refusal of GET |
| Security F2 returning person | closed as asked: one help sentence. No screen shows that text today, so tell HR directly | `settings.py:439` |
| Security F4 test gaps | closed | history row (who, old, new); HR User and an Employee without HR roles refused |

## R2-1 (P2, notes only). Nobody is told to give her the list

Her answer "Both" settles what the job does. It does not replace seeing the names. `03b` says only that she reads the one-time sheets first, and those sheets tell her cover links are "Not touched by this run". `07-devops-inputs.md` has no switch-on step either.

**Scenario:** Anil is Left and covering a second store. She reads the sheets, somebody turns the switch on from `03b`, and his cover ends that night. She had agreed to the rule but never saw his name.

**Fix:** one line in `03b`, under "Turning it on and off": "Before switching on at DTC, give the owner the list of Left people who still hold a seat, with cover links and skip-list people marked. Wait for her yes."

## The shared line (`people_settings.py:358`)

23 settings pass through it. The text `"0"`, blank and None behave **exactly as before** for all of them. Only the number 0 changed, together with `false` and `0.0`, which Python treats as equal to 0.

| Settings | Number 0 before | Number 0 now | Surprise? |
|---|---|---|---|
| 4 switches: this one, document reminder, joiner form, photos in emails | refused | off | no, this is the point |
| 6 numbers: not-hired, backstop, warning, document and link days, document years | refused | refused | no change |
| 6 field lists: Positions, My Profile (and required), joiner (and required), what managers see | **list emptied** | refused | safer |
| Positions document types | list emptied | refused (needs the warning first, or a System Manager) | safer |
| 2 joiner document lists | emptied | saves `"0"`, which is not a real document type | no: it still asks for nothing |
| 3 texts: joiner notice, HR phone, HR email | blanked | saves `"0"` as the text | odd; see below |
| Who confirms a leaver | refused | refused | no change |

**The odd one:** a notice or phone of `"0"` counts as "set", so it no longer blocks joiner invites. It needs a hand-made call with a bare number. The portal always sends text (I checked each of its calls), and typing `0` on the screen already saved `"0"` before this change.

**In scope?** Strictly, it is wider than this switch. **Keep it, do not narrow it:** no screen reaches the change, it is safer for the lists, and a rule for one key would add code. Name it on the ticket so it is not a surprise.

## POST only (`settings.py:479`)

- **Callers in this repository:** one, `set_people_setting`, which calls it in Python and is not affected. No JavaScript, HTML or other file calls it.
- **Tests:** the one HTTP test file that uses this address (`test_slice_100_proof.py`) uses POST. The others call it in Python.
- **Tenant Client Scripts:** `frappe.call` uses POST unless told otherwise (`request.js:110`), so the usual pattern keeps working. Only a script that asks for GET, PUT or DELETE would break. Scripts stored on the tenants: **not checked**.

## What to delete

Nothing has to go. Two small overlaps could, if the test files are touched again: the padded-`1` and number-0 cases are now in both test files, and so is the plain refusal test. Not worth another round.

## Before a push to dev

1. R2-1's line.
2. Rebase: `origin/dev` now has five ALV-823 commits. No file is shared with this branch.
3. A green run on the rebased head.

**Not checked:** DTC's data, scheduler, time zone and stored scripts; a real overnight run; the chart in a browser.
