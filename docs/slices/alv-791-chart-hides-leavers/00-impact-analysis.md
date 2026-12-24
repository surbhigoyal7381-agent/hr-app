# ALV-791 - The chart still seats people who have gone

Read from: worktree `/Users/mac/hr-app/.claude/worktrees/alv790-panel-head`, branch `alv-790-panel-head`, SHA `469c9f97` (origin/dev fetched; nothing newer came in). Local files only. Production not read. No code written.
Labels: **proven** = I read the line. **inferred** = follows from what I read. **not checked** = said so.
Risk tier: **1** (it writes to live HR records, and it changes who a screen says holds a seat). Strong model for the build, independent review.

## 1. What she decided (24 Dec 2026)

A person marked Left, or whose last day has passed, drops off the seat. The seat shows as open. And the sentence "leaves on <a past date>" is wrong and must be corrected.

## 2. The worked example

Sona holds seat "FM - Management - Chandigarh Sector 22". HR keyed her last day as 2 Nov 2026. Her Employee status is still **Active** (proven by the panel text: "leaves on" is only written when status is Active, `portal.js mpfLeftLine`, and `positions_profile.py` sets `still_here = status == "Active"`).

Today (24 Dec) the chart still shows Sona in the seat, because a seat is held until the assignment row has an end date, and nobody gave hers one.

After the change: the day after 2 Nov, Sona's assignment is ended on 2 Nov. The seat shows open (1 of 1 open). Her profile says "Sona's last day was 2 Nov 2026. HR has not marked her as Left yet." The old chart for 1 Nov (if anyone could ask for it) would still show her.

**Important:** ending the seat when someone is marked Left would NOT have fixed Sona. She is Active. The rule needs the "last day has passed" half, which is what she asked for.

## 3. Who decides "who holds a seat" today (proven by grep, 25 matching lines in 7 files)

Every reader repeats the same rule: started, and `to_date` empty or not yet passed. **None looks at Employee status or relieving date** except where noted. Nothing ends an assignment when an Employee is marked Left: I read `hooks.py` Employee `on_update` list, `leaver_report.on_employee_update` (only closes ToDos) and `absent_without_leave.mark_left_from_absent_list` (sets status and relieving_date, touches no seat). The only caller of `end_assignment` is the "Take out" button (`portal.js` line 2234).

| Reader | What it feeds | Changes under A? | Should it? |
|---|---|---|---|
| `register.position_table` (the chart, table, tray) | filled, open, people, `leaving_on`, `seated_active`, reporting line | Yes | Yes, this is the bug |
| `Position._current_assignments`, `filled_weight`, `vacancy` | seat room checks, `assign_person`, "Place anyway" adds a seat when "full" (register.py ~886) | Yes | **Yes.** Today a gone person makes a seat "full", so "Place anyway" inflates the seat count |
| `hiring.place_hire` | puts a new hire in the seat | Yes | Yes. Today it says "that seat is full" because of a ghost |
| `register._unseated` ("on no chart") | Active people with no current seat | Yes, an Active-past-date person would appear here | **Her call** (Q3) |
| `register.what_they_hold`, `where_does_this_person_sit`, `candidates_for` (load) | a person's own seats and load | Yes | Yes |
| `api._people_in`, `_running` (6 callers), `my_view` | the subtree chart, "my view", peers, team | Yes | Yes |
| `api.reporting_mismatches` | already requires `emp.status == Active` | Yes (past-date people drop out) | Yes |
| `plans._condition` / `_why_due` / `erase_due_plans`, `plans` held check | replacement plans, hiring gate on full seats | Yes: a plan on a person with an ended assignment is "left seat" and is erased by the daily job (PRIV-3, 2-day grace) | Yes, but say it: plans for Active-past-date people will now be erased |
| `dotted_line._holders`, `_current_positions` | who gets dotted-line feedback | Yes | Yes (a gone person should not be asked) |
| `metrics` (line 62) | over-capacity counts | Yes | Yes |
| `settings.long_cover` | cover older than N days | Cover rows only | Yes, same rule |
| `api` prefetch (line ~1091) | warms cards, no date filter | No | n/a, harmless |
| `api.create_proposed_positions` duplicate check | `to_date is not set` | No | n/a |

Tests that pin today's behaviour (proven by reading `test_register_fill_194.py`): `test_somebody_already_gone_is_not_on_notice` only asserts `leaving_on` is None, so it passes either way (it does not prove the person is hidden). Two neighbours use fixed dates: `"2026-12-31"` (breaks on 1 Jan 2027 whatever we do) and `"2026-11-01"`, which is already in the past today, so `test_the_seat_reports_the_soonest_last_day` probably fails today (**inferred, not run**). Fix those to relative dates in the same change. The portal never sends `as_at` to `position_table` (`portal.js` lines 739 and 2539 pass `{}`), so the "as at" history exists only for API callers and tests (`test_reports_to_072.py` line 152). Whether any other tests seat a Left person: **not checked one by one**.

## 4. The options (cheapest rung first)

Ladder: already there, no. Configuration, no (no setting ends a seat). So customisation or small code.

| | What it does | Fixes Sona? | All ~25 reader lines agree? | Cost |
|---|---|---|---|---|
| **(i-a) Read-time, chart only**: skip a person in `position_table` when relieving date is before `as_at` (add `employee.relieving_date` to the same link join) | chart only | Yes | **No.** Chart says open; hire check and "Place anyway" still say full. Worse than today | 0 extra queries, ~3 lines |
| **(i-b) Read-time in every reader** | all | Yes | Yes, but 25 edits and the next new reader forgets it | big, brittle |
| **(ii) Write: end the assignment** (`to_date = relieving_date`) by one function, called nightly and from Employee `on_update` | all readers fixed with no reader edit; history kept | Yes (the "Active but past" half is in the nightly job) | Yes | one function, one daily-job line, one hook line |
| **(iii) (ii) plus the read-time rule in the chart** | chart right even between runs | Yes | Yes | adds a second copy of the rule, which can drift |

**I recommend (ii).** It is the only option where the 25 places cannot disagree, because they all already honour `to_date`. It also keeps history: the person stays visible for any `as_at` up to their last day.

### How (ii) should work (the smallest version)

- One function `end_assignments_of_people_who_left()` in `register.py`. It finds assignments of any type that are still open and whose employee has `relieving_date < today`, or status Left. It sets `to_date = relieving_date` with `db_set` (the same way `end_assignment` does, so no validation reruns).
- Called by: the daily scheduler (the same list `erase_due_plans` is already on, `hooks.py` ~line 384) and a line in Employee `on_update` that returns at once unless status just became Left or relieving_date changed (the pattern `leaver_report.on_employee_update` already uses: zero queries on an ordinary save).
- Safe to run twice (it only touches rows still open). The first nightly run is also the clean-up of every past leaver, so **no separate patch** is needed. That first run can touch many rows on a live tenant (see section 8), which is why it is Tier 1.
- Cover rows: the function must give back borrowed approvals (`restore_delegation`), as `end_assignment` does. `end_assignment` itself calls `_position_in_scope` for the logged-in user, so I would **not** call it from a job. **Not checked:** whether that scope check passes for Administrator. The engineer must settle it.
- Audit: **not checked** whether a `db_set` end writes the audit row that `AUDITED` expects for Position Assignment (register.py ~line 91, 114). The engineer must check, and log the assignment names (never names of people) to the Error Log on each run.

## 5. The privacy rule (the careful part)

Today only HR, leadership and the person's own reporting line are told that someone is *about to* leave (`_may_see_who_is_leaving`). A pending resignation is the person's private news.

- **Disappearing on the day after the last day is not a disclosure.** By then the date has passed and anybody can see the person is gone. The rule must be **strictly "before today"**: a person whose last day is today stays in the seat that whole day.
- **Never end a seat early.** A future relieving date must not end anything, and a Left person with a **future** relieving date stays in the seat until it passes. If we hid them sooner, the chart would reveal a notice to readers who are not allowed to see it. (The `leaving` flag stays gated exactly as it is.)
- The ended `to_date` is written only after the day has passed, so the stored data cannot reveal it either.
- **A hole I found that is not part of this change:** `positions_profile.get_positions_profile` returns `left_on` and `still_here` to **any** reader in scope, with **no** `_may_see_who_is_leaving` check (proven by reading it; it only calls `_guard`). So a future "leaves on 2 Jan" can already be read by a reader the chart hides it from. **I did not touch it.** Raise it as its own ticket (Q5).

## 6. The sentence

Where a past "leaves on" can appear (proven): only `mpfLeftLine` (`portal.js` ~line 17571); the "leaving <date>" tags elsewhere come from the server `leaving` value, which only exists for dates on or after today, so they cannot be past.

After (ii), a person with a past last day can still be opened from search (`search_people` lists Active people) and, if Q3 says so, from the "on no chart" list. Proposed wording:

- Active, last day passed: **"{0}'s last day was {1}. Their record has not been marked Left yet."**
- Left (existing line): **"{0} left on {1}."** I would drop "You are looking at how the seat was, not how it is." because the portal has no way to look at a past date (inferred: it never sends `as_at`). Her call (Q4).
- Active, last day today or later: unchanged, "{0} leaves on {1}."

JS change: in `mpfLeftLine`, compare `d.left_on` with today; add the new sentence and an `en.csv` translation row. **This sits next to the ALV-790 edits to `mpfPaint` in `portal.js`: do it after ALV-790 lands, or in the same commit, not in parallel.** `hooks.py` and `portal.js` are hot files.

## 7. The seven NFR dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Reads: 0 new statements, `position_table` stays at its budgeted two for 403 people, because nothing changes in it under (ii). The job: 1 select plus one update per ended row, once a night. Ordinary Employee saves: 0 queries. (i-a) would also be 0 (one more joined column). |
| Security | neutral | No new endpoint. Job runs with no user, writes only `to_date`. Disclosure rule in section 5. |
| Reliability | improves | Chart, hiring, "Place anyway" and plans stop disagreeing about a leaver. Job is safe to run twice. Risk: a typo'd past last day ends someone's seat by itself. It is undone by clearing `to_date`, and the run logs the row names. |
| Scalability | neutral | One bounded select per night; first run is the largest. Not measured. |
| Maintainability | improves | One rule written once, instead of 25 copies each needing an edit. |
| Data integrity | improves, with a one-time write | Stops ghost "full" seats and inflated seat counts. Writes only on rows past their last day. Reactivated person: the old seat stays ended and they show in "on no chart" for HR to place. |
| Compliance / privacy | neutral, one open finding | The strict "before today" rule keeps notices private. The `left_on` gap (section 5) exists today. Plans for gone people get erased sooner (PRIV-3 intent). |

## 8. Data note (for the user to approve, NOT run, read-only, per tenant)

```sql
-- A. Active people whose last day has passed and who still hold a seat
SELECT COUNT(DISTINCT a.employee) AS active_past_last_day, COUNT(*) AS open_assignments
FROM `tabAlvoraa Position Assignment` a JOIN `tabEmployee` e ON e.name = a.employee
WHERE a.from_date <= CURDATE() AND (a.to_date IS NULL OR a.to_date >= CURDATE())
  AND e.status = 'Active' AND e.relieving_date < CURDATE();

-- B. Left people who still hold a seat, split by whether a last day exists and whether it is in the future
SELECT (e.relieving_date IS NULL) AS no_last_day, (e.relieving_date >= CURDATE()) AS last_day_not_yet,
       COUNT(*) AS open_assignments
FROM `tabAlvoraa Position Assignment` a JOIN `tabEmployee` e ON e.name = a.employee
WHERE a.from_date <= CURDATE() AND (a.to_date IS NULL OR a.to_date >= CURDATE())
  AND e.status = 'Left'
GROUP BY 1, 2;

-- C. Assignments that carry delegated approvals and would be ended (cover rows)
SELECT COUNT(*) FROM `tabAlvoraa Position Assignment` a JOIN `tabEmployee` e ON e.name = a.employee
WHERE a.assignment_type != 'Permanent' AND (a.to_date IS NULL OR a.to_date >= CURDATE())
  AND (e.status = 'Left' OR e.relieving_date < CURDATE());
```
Counts only; no names. They tell her how many seats the first run will open.

## 9. Tests that must be able to fail (break each: remove the job line, watch it fail, restore; commit first)

1. Active, last day yesterday, in a one-seat seat: after the function runs, `position_table` shows `filled 0`, `open 1`, no person. (Fails if the function is removed.)
2. Same person, `as_at` = their last day: still shown. (Fails if `to_date` is set a day early.)
3. Last day **today**: not ended, still shown with `leaving`. (Fails if `<=` is used.)
4. Active, last day in the future: not ended; a non-reader's reply has no `leaving` key and is identical to the reply with no resignation (privacy).
5. Left with a future last day: not ended.
6. Left, no last day: follows Q2.
7. Cover row ended: the borrowed approvals are handed back.
8. Run twice: second run changes nothing.
9. `place_hire` into a seat whose only holder had left: succeeds (today: "seat is full").
10. Employee save of an ordinary change: no extra statements.
11. DOM test for the new sentence, and that a future date still reads "leaves on".
12. Make the two fixed-date tests in `test_register_fill_194.py` relative to `nowdate()`.

Also run the neighbour modules: `test_register_194`, `test_register_fill_194`, `test_org_structure`, `test_cover_policy`, `test_hiring_064`, `test_replacement_plan_065`, `test_positions_064`, `test_reports_to_072`, `test_unseated_071`. Not run yet.

## 10. Parallel-work check

Files I would touch: `register.py` (new function), `hooks.py` (one scheduler line, one Employee `on_update` line), `portal.js` (`mpfLeftLine`), `en.csv`, the test files above. I did not read `.claude/work-in-progress.md` (file absent in this worktree). ALV-790 is editing `portal.js` `mpfPaint`, `panels.css` and `portal_faces_078_test.js` in this same worktree: sequence after it. Slice 201 / ALV-764 and others may touch `hooks.py`: rebase before editing.

## 11. Questions for her

1. **Hide by writing the end date (nightly job plus on Left), not by a chart-only filter?** Recommend yes. The chart-only filter would show the seat open while hiring still says it is full.
2. **A person marked Left with no last day: end the seat as of yesterday?** Recommend yes (Left means gone). The alternative is to leave them until HR types a date.
3. **Should an Active person whose last day has passed appear in the "on no chart" list?** Recommend **no**: that list means "needs a seat", and they need to be marked Left instead. (Or yes, as a nudge. Her call.)
4. **Drop "You are looking at how the seat was, not how it is." from the Left sentence?** Recommend yes: the portal has no past view.
5. **Raise a separate ticket for `get_positions_profile` showing a future "leaves on" to readers the chart hides it from?** Recommend yes.
6. Replacement plans for people past their last day will be erased by the existing nightly rule once their seat ends. **Fine?** Recommend yes.

## 12. Not checked

- Whether anything in Frappe HR marks someone Left automatically after the relieving date (no hit in the alvoraa modules or the scheduler list I read).
- Whether Administrator passes `_position_in_scope`, and whether `db_set` leaves an audit row for Position Assignment.
- What time the daily scheduler runs on a tenant, so how long a person stays after their last day.
- Every other test that seats a Left person.
- Whether Sona's record really is Active with 2 Nov (inferred from the panel text only).
