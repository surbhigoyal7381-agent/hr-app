---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 00-impact-analysis (study only, no code written)
author: hrms-fullstack-engineer
date: 2026-12-24
worktree: /Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat
branch: slice/alv-793-leaver-empty-seat, built on origin/dev 469c9f97
risk tier: 1 (touches who sits where, scripts that write production data, retention of seat history)
status: WAITING FOR THE OWNER'S APPROVAL. Nothing pushed, nothing run on any server.
---

# 208 - A leaver's seat shows as empty, and a joiner fills it

Labels: **proven** = I read the code or data this session. **inferred** = follows from what I read. **not checked** = said so.

## 0. The answer first

1. **Nothing ends a seat link when someone is marked Left. Proven.** I searched both apps' hooks, the Employee override, slice 197 "mark left" (`absent_without_leave.py`), `register.py`, `people_fields.py`, and the bare word `Left`. The only code that sets an assignment's end date is `register.end_assignment` (a button) and `_let_go_of` (moving a person). Slice 072 already wrote this down as debt R3.
2. **So a leaver keeps their name, photo and share of the seat on every screen, and the seat never shows empty.** That is why DTC has 26 leavers still in seats and 32 empty seats nobody can see. It also blocks the replacement: `hiring.place_hire` refuses with "that seat is full" while the leaver's link is open (proven, `hiring.py` `_place`).
3. **The empty seat is already drawn once the link is ended.** The seat record (`Alvoraa Position`) stays; only people are removed. I found no need for a new "vacant" record or screen.
4. **Smallest fix: one hook on Employee save that ends the leaver's links (write-time), plus a one-time DTC script.** A read-time filter ("ignore Left people") is the wrong fix on its own, because the chart can be viewed at a past date (`as_at`) and would erase the leaver from last October's chart. Proven by reading `as_at` use in `api.py` and `register.py`.
5. **"Seat mode per client" needs no new switch.** `_positions_kept(company)` asks per company (proven, `api.py:54`). Creating the first Active position for a company turns seat mode on for that company only.
6. **`create_proposed_positions` must not be reused on DTC.** Proof in section 3(e).
7. **DTC numbers from the read-only extract** (`/Users/mac/hrlocal-data/dtc-positions-2026-12-24/raw.json`, which I re-computed, not the coordinator's totals): after the 26 links end, 348 of 380 seats are filled. Seating the 151 unseated people fills the rest and **overfills 19 positions by 91 people**, so seat counts must be raised in the one-time step (decision 4).

## 1. How it works today (proven by reading)

### 1.1 What each place shows for a person who is Left but still linked

| Place | Code | What it does with a Left person today |
|---|---|---|
| Positions chart, a level (`get_children`) | `api.py` `_position_children` -> `_people_in` | Draws their name and photo. Counts their weight as filled. `vacancy = seats - filled`, so the seat reads full. `_people_in` filters only on `from_date`/`to_date`. |
| Positions table | `register.py` `position_table` (~l.296-318) | Same. It already fetches `employee.status as emp_status`, but uses it only for the manager line and `seated_active`. `filled` and `people` ignore it. `leaving` is only for Active people. |
| Headline numbers | `metrics.py` `_assignments` / `org_health` | `seats_filled` and `seats_vacant` count the leaver as filled. No status filter. |
| Wall-chart print | `portal.js` ~l.3589-3680 builds from the table rows | **inferred:** the same rows, so the same error. Print not run. |
| Team view and "my view" | `api.py` `_holders_of`, `_team_under`, `_position_subtree`, `_my_view_by_position` | A leaver appears as a peer, as a team member, and as the manager in the breadcrumb. The seat's "Vacant" flag (`_node_flags`) does not fire. |
| Employee's own view | `_my_view_by_position` | A Left person has no login. **Not applicable.** |
| Replacement hire | `hiring.py` `_place` (count by `_current_assignments`) | Refused: "that seat is full". |
| "In no seat" tray | `register.py` `_unseated` | Only Active people. A leaver is never listed, so nobody is reminded. |
| Replacement plans | `plans.py` | Plans already check `e.status = 'Active'` and erase plans of people who left. Not changed. |

### 1.2 After the link is ended (to_date set, status Left)

Every reader above already skips a link whose `to_date` is before the date asked (proven: the same `to_date < as_at` test is in `_people_in`, `_running`, `position_table`, `_current_assignments`, `_assignments`). So the leaver disappears, `open` rises by their weight, `Vacant` / `Key seat empty` flags fire, the headline "seats vacant" rises, and `place_hire` has room. The seat and its child seats stay where they are. **No reader needs to change.**

### 1.3 The leaver's own reports

Marking Left is refused while Active people still report to the person (slice 197 `still_report()`, proven; ERPNext's `InactiveEmployeeStatusError` backs it up, as the 197 code comment says). So HR moves the team to a new manager first.
- The team's **seats** stay under the vacant seat (`reports_to_position` is on the seat, not the person).
- The team's **people** are drawn under their new manager (slice 072 "seats follow reporting"). **inferred from the 072 spec, lines 94 and 146; I did not re-read the 072 drawing code in `portal.js`.** So "his team still under the empty seat" is true for seats and not for people. See decision 8.

### 1.4 One worked example (made-up)

Anil is Store Manager at Ambala, seat has 1 place. He is marked Left on 20 Dec, last day 20 Dec.

| | Today | After this slice |
|---|---|---|
| 21 Dec chart | "Store Manager - Anil", seat full, no flag | "Store Manager - Vacant" (HR sees the tag), child seats still under it |
| Headline | seats vacant unchanged | seats vacant +1 |
| Sunita joins as Store Manager, Ambala | Refused to seat her: "that seat is full" (if hired from a linked opening). Otherwise she sits in the "In no seat" tray and nobody knows the seat is Anil's | She is placed in the seat (or HR taps Place in the tray). Vacant goes. |
| Chart as at 15 Dec | Anil | Anil (his link ends 20 Dec, so the past is kept) |

## 2. Every caller of what I would change (counts from grep in this worktree)

| Thing | Change | Callers |
|---|---|---|
| `register.end_assignment` | Split its body into a permission-free `_end(a, out_from)`; `end_assignment` keeps its signature and its `_position_in_scope` check and calls `_end` | 1 line in `register.py` (`_let_go_of`, l.830), 1 line in `portal.js`, 8 lines in 2 test files (`test_cover_policy.py`: 2, `test_register_fill_194.py`: 6). Signature unchanged, so none break. |
| `hiring.place_hire` | Add a fallback: no linked opening -> match by designation + branch | 1 hook entry (`hrms/hooks.py` Employee `after_insert`). Employee creators that reach it: Desk, the slice-182 joiner press (`joiner_joined._make_the_employee`, which sets designation, branch, reports_to, **no department**), Data Import (**inferred**, Frappe import calls `insert`). |
| `hrms/hooks.py` | One new entry in the Employee `on_update` list | Hot file (see 6). |
| `api.py` / `metrics.py` / `plans.py` readers | **None changed** | 8 reader sites of `Alvoraa Position Assignment` in `api.py`, 1 `metrics.py`, 1 `dotted_line.py` (2 reads), 1 `plans.py`, 1 `settings.py`, `alvoraa_position.py` 1. All already honour `to_date`. |
| `propose_positions` / `create_proposed_positions` | **Not changed, not reused on DTC** | `portal.js`: 3 lines, `api.py`: 4, `test_register_194.py`: 4. |

## 3. The smallest approach, cost ladder first

**Rung already there:** the seat record, the vacancy arithmetic, the Vacant flags, the "In no seat" tray with a Place button (slice 071), `end_assignment`, `assign_person(add_place=1)`, `place_hire`. All kept.
**Rung configuration:** none helps. Nothing in settings ends a link on Left.
**Rung small code:** (A) one hook, (B) one fallback in the existing hire hook, (C) one script. No new DocType, field, endpoint, job, cache or index.

### 3(a) Ending the link when a person is marked Left

- **Event:** Employee `on_update`. First line returns unless the status just became Left, or the status is Left and `relieving_date` just changed (zero queries on an ordinary save; same shape as `leaver_report.on_employee_update`, proven). A script that sets Left with `db_set` skips hooks (`employee_transfer.py:67` does exactly that, proven). Those paths are caught by the one-time list now and by a check in decision 10.
- **Date:** `to_date = relieving_date` (the last day worked; this matches `end_assignment`, where `to_date` is "the last day they held it"). With no `relieving_date`: the day of marking (`out_from = today`, so `to_date = yesterday`). Matches Anil's example: last day 20 Dec, vacant from 21 Dec.
- **Back-dated exit:** same rule; the past stays as it was. If the last day is before the link started (3 of the 26 DTC rows: last days 1, 7 and 11 Oct, links from 14 Oct), a link cannot end before it starts (`_check_dates`). Delete it, as `_let_go_of` already does for a seat nobody sat in. Decision 3.
- **Future-dated exit:** `to_date` is that future day, so the person stays until then. Slice 197 refuses future dates; Employee Transfer may set one. A cover link with delegated approvals would not hand approvals back until a later save. Rare. **temporary debt**, written down.
- **Re-activated by mistake:** nothing automatic. They show in the "In no seat" tray (proven, `_unseated`). HR places them again. If the seat was refilled meanwhile, the tray offers "Place anyway". Putting the link back automatically would guess which seat; rejected.
- **Part-weight, acting, additional charge, two seats:** the hook ends **every** open link of the person, whatever the type or weight (one loop over their open rows). Cover links with `delegated_approvals` call `restore_delegation()`, as `end_assignment` does.
- **Who is allowed:** the hook runs inside the Employee save of whoever marked them Left. It must not use `end_assignment`'s seat-permission check (an HR User at DTC has no right on positions; `hiring.py` says so). It uses `_end` directly. No endpoint is added, nothing is exposed. Marking Left is already guarded by Employee permissions and 197's rules.
- **Never fails the save:** `try/except`, `frappe.log_error` with the Employee id only, no names (same as `place_hire`).
- **Safe to run twice:** it only touches links with no `to_date`, or a `to_date` after the last day. A second run finds none.

### 3(b) Filling the seat when someone with the same designation joins

Two steps, in this order:
1. **Already there:** hires from a linked opening are placed by `place_hire`. Once the leaver's link is ended, "seat is full" stops. No change.
2. **New fallback (phase 2):** for an Employee with no linked opening: find Active positions of the same company with the same designation and same branch (and the same department when the person has one) **that have room**. **Exactly one: seat them from the joining date. None or several: do nothing; they appear in the "In no seat" tray and HR taps Place.** Automatic only when there is no doubt. "Same" with branches: branch must match, otherwise a Sunita joining Ambala could take Anil's Ambala seat only when it is the only Ambala Store Manager seat with room. Slice-182 joiners carry designation and branch but no department, so a branch with two department-split seats of one designation goes to the tray. The fallback reuses `_place`'s checks (company, closed seat, already seated, room). Bulk import: runs per row, a few reads each; fine for hundreds, **not measured**.

### 3(c) Read-time fix instead of, or as well?

| | Write-time (hook) | Read-time (`_people_in` ignores non-Active) |
|---|---|---|
| Past dates | Kept. Chart as at 15 Dec still shows Anil | Wrong. Uses today's status, so the leaver vanishes from every past chart |
| Places to change | 1 hook | 10 sites that read assignments (list above) |
| Replacement hire | Fixed (room appears) | Not fixed unless `_current_assignments` also changes |
| Cost per chart | None | One extra join on every chart read |
| Catches a `db_set` status change | No | Yes |

**Recommendation: write-time only.** Read-time is not needed once the 26 are cleaned. `position_table` already carries `emp_status` and could skip non-Active people cheaply, but that again breaks past dates. Skip it.

### 3(d) Who sees the empty seat

Today: `get_children` gives `vacancy` to HR/System Manager only (proven `_may_see_vacancies`); `position_table` and the wall chart show `open` to anyone who may open the Positions page; the team chart's `Vacant` flag is shown to anyone with reach (proven, `_node_flags`: "anybody may see that a seat next to them is open"). The owner's sentence may mean everyone. **I changed nothing**; the existing rules already show it to the people who see the chart. A person's name is not exposed by this change; the leaver's name leaves the screens. Decision 7.

### 3(e) One-time data steps (separate scripts, owner approves a row list first)

**`create_proposed_positions` is not safe to reuse on DTC. Proven by reading `api.py:354-416`:**
1. `propose_positions` proposes for all 499 Active people, not the unseated 151. Rows it proposes for the 92 existing positions are skipped when **created** (the title is the primary key, `autoname: field:position_title`, proven) but their people are **not** skipped.
2. Its assignment loop only checks "already in this same position". A person already in position X and proposed for position Y gets a second 100% link. `_check_person_adds_up` then throws, and the whole request fails. Positions created earlier in the same request are rolled back with it, so the failure is loud but nothing is done.
3. For an existing position the `seats` value from the proposal is ignored, so a person added to a full seat trips `_check_position_not_overfilled` and throws.
4. Its parent is the group of the manager, not the manager's real seat. On DTC that can point at a different branch's seat.
5. It cannot end a link or raise a seat.
It is fine for **Grace**: zero positions, every row new, nobody seated (proven by the counts you gave; not re-queried).

**New script `scripts/alv793_seat_the_unseated.py`, same shape as `scripts/alv648_release_paired_held_days.py`:** dry run by default, `--apply` refused unless the dry run ran and matched, undo file written before any change, chunks committed per 50, `--undo`. Per run, in this order:
1. **End the leavers' links** (26 DTC rows). Left: last day. Inactive (10, none has a last day): the day before the run, listed with a "last check-in" column so the owner can see anyone who still works. 3 rows end before they started: delete.
2. **Add what is missing:** for each of the 151, key = designation + department + branch. Existing position with that key: use it. None: one new position for the group, `seats` = people in it, parent = the commonest seat held by the group's managers (their real current seat), else no parent and listed. Never touches an existing position's title, parent or status.
3. **Seat the unseated:** weight 100, from the joining date, reason "Seated from the reporting structure (ALV-793)". Two existing positions share a key (Cashier, Pitampura, Accounts; Owner, Sector 34, Management): choose the one with room, else list it and do nothing.
4. **Seats:** if the position is full, raise `seats` by the shortfall and show "6 -> 8" in the row list. Rule in decision 4.

**DTC counts, recomputed from `raw.json` (proven for the data as extracted this morning):**

| Item | Number |
|---|---|
| Current links | 374 (376 rows, 2 already ended) |
| Held by non-Active | 26 (16 Left with a last day, 10 Inactive with none); 3 end before they started |
| Active people with no seat | 151 (the same as the extract) |
| ...matching one existing position (designation + department + branch) | 101 people in 21 positions (2 keys have two positions) |
| ...needing a new position, key with department | 50 people in 29 new positions |
| ...needing a new position, key without department | 40 people in 21 new positions |
| Positions that would go over their seats after seating | 19 of 21, by 91 people in all |
| Unseated whose manager holds no seat | 19, so the new position gets no parent and is listed |
| Existing titles | follow `Designation - Department - Branch` (for example `Cashier - Sales - Ambala`), so a new title will not collide |

Why department stays in the DTC key: existing DTC seats are already split by department (6 designation+branch pairs hold two positions, for example RSO at Pitampura in Sales and Back Office). Dropping it would put people in the wrong seat. It changes the result: 29 new positions instead of 21. Decision 5.

**Making the list reviewable by a non-technical owner:** three plain sheets, one row per person or seat, no ids except the Employee ID, a last column "What will happen" in a sentence (for example "Anil Sharma left on 13 Nov. His seat Store Manager - Ambala becomes empty from 14 Nov."), and a "Change this?" column she can mark. A one-page summary on top (26 / 29 / 151 / 91). The script reads her marked sheet back and skips those rows. The two existing files are the start of sheets 1 and 3.

**Grace:** `/Users/mac/hrlocal-data/grace-positions-2026-12-24/proposal.json` has 43 positions, 25 with no parent because 23 people have no manager (proven from the file name and your note, not re-opened). Her rule "rely on designation and reporting manager" is how `propose_positions` already finds the parent. It still groups by department as well; with no branches it is designation + department. 23 of Grace's people also carry no designation (first row of `grace_no_manager` has `designation: null`), so they would become "Unspecified". **Wait for her to fix the managers, then re-run `propose_positions` and use `create_proposed_positions`**, which is safe there. Creating the first position flips the whole company to seat mode, so create all of them in one go.

### 3(f) "In future we will ask each client"

Confirmed, no new switch. `_positions_kept(company)` counts Active positions for that company only (proven `api.py:54-85`). It also needs the tenant feature `org_structure` (`_enabled()`, proven). **Not checked: whether the Grace site has that feature on.** If Grace is a separate site from DTC it must be checked before anything is created.

## 4. Open decisions for the owner (yes/no, with my recommendation)

1. End a person's seat links when they are marked Left? **Yes.**
2. Does Inactive free the seat? **Not by the hook; only in the one-time DTC step, for the 10 listed rows, after she looks at them.** Inactive can be temporary, and ending the link is hard to take back by accident.
3. Last day rule: use the last day; none -> the day of marking; last day before the link started -> delete the link? **Yes.**
4. DTC one-time step: raise seats to fit (19 positions, 91 places) so the unseated can be seated? **Yes.** DTC seats mean headcount, not budget; otherwise 91 people stay in the tray. Afterwards "Vacant" means someone left. Alternative: seat only where there is room and list the rest (about 60 of the 101).
5. Keep department in the DTC match key (29 new positions, not 21)? **Yes.** For Grace decide when her list is ready.
6. Seat a joiner automatically when exactly one seat with the same designation and branch has room; otherwise leave in the tray for one tap? **Yes, as phase 2**, after the hook is proven on DTC.
7. Who sees the empty seat: keep today's rules? **Yes.**
8. Accept that a leaver's team **seats** stay under the empty seat but the team's **people** draw under their new manager? **Yes.** A vacancy has no person, and ERPNext will not let people keep reporting to a Left employee.
9. Run order: dev copy first, then DTC production only after she approves the row sheets, and only on her word? **Yes.**
10. A small read-only check "Left person still in a seat" on the org health screen, to catch status changes that skip hooks? **No for now.** Add it if one shows up.

## 5. Seven dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | Hook: 0 queries on an ordinary save; 1 read + a few writes on a Left save. Readers unchanged. Fallback: 1-2 reads per new Employee. |
| Security | neutral | No endpoint, no new `ignore_permissions` beyond the existing hire-hook precedent (`a.insert(ignore_permissions=True)` in `_place`). The script needs a System Manager shell. |
| Reliability | improves | Seat counts become true; `place_hire` stops refusing. Hook cannot fail a save; the script is dry-run, resumable, undoable. |
| Scalability | neutral | Month-end mass "Left" runs one small loop per person. Script is chunked by 50. |
| Maintainability | neutral | One function split (`_end`), one hook, one fallback. No new files except tests and one script. |
| Data integrity | improves | Counts match reality; history kept (end date, not delete) except the 3 never-held links. Undo file for every one-time change. |
| Compliance / privacy | improves | A leaver's name, photo and seat vanish from charts and team views from the next day. Row lists hold names, so they stay in `~/hrlocal-data`, never in the repo or a log. Logs hold ids only. |

## 6. Parallel work (proven by listing)

- Other worktree: `alv-789-away-reason-times` (slice 207, attendance). Not in my files. Not touched.
- Hot files I would edit: `hrms/hrms/hooks.py` (one line each in Employee `on_update` and, for phase 2, nothing more; `after_insert` already has `place_hire`), `register.py`, `hiring.py`. No one else is in them per the work board **(board not re-read; I did not check `.claude/work-in-progress.md`)**. Rebase before each commit.
- Slice numbers 205, 206, 207 are taken (shared checkout, worktrees); I used 208.

## 7. Diagrams

### 7.1 Architecture

```
Employee save (Desk, slice-197 "Mark left", import)
   |
   |-- on_update hook (new) ------------------> register._end(link, out_from)   [no permission check]
   |       status just became Left?                |-- sets to_date (last day)
   |       yes: for every open link of the person  |-- restore_delegation() for cover links
   |                                               |-- deletes a link that ended before it began
   |
   '-- after_insert hook (existing place_hire)
           linked opening? -> place in that seat          (today)
           else (phase 2): one seat, same company+designation+branch, has room -> place
                           none or several -> stays in "In no seat" tray

Readers (unchanged): api._people_in / _holders_of, register.position_table, metrics._assignments,
                     hiring._current_assignments  -- all skip a link whose to_date has passed

scripts/alv793_seat_the_unseated.py (DTC now, Grace later; run by hand)
   dry run -> three sheets -> owner marks -> --apply -> undo file
```

### 7.2 Plain-words flowchart

```
HR marks Anil as Left, last day 20 Dec
        |
        v
Does Anil sit in any seat?  --no--> nothing to do
        | yes (any seat, any share)
        v
End each link on 20 Dec (kept as history)
        |
        v
From 21 Dec the seat reads "Vacant"; his team's seats stay under it
        |
Sunita joins as Store Manager, Ambala
        |
        v
Exactly one Store Manager seat in Ambala with room?
   yes -> she takes it, Vacant goes       no -> she waits in "In no seat"; HR taps Place
```

## 8. Tests to add (`alvoraa_portal/alvoraa_portal/tests/`, because CI runs only that folder, per slice 071's note)

Fixtures: `RegisterCase` (`test_register_194.py`) already gives `pos`, `person`, `assign`, `editors`, `hr_user` (**inferred from their use in `test_unseated_071.py`; not read**). That removes most fixture cost.
1. Pin test: status Left with last day -> link `to_date` = last day; chart `open` rises by the weight; `place_hire` then accepts a replacement.
2. Two links (60/40), one acting with delegated approvals: both end, approvals handed back.
3. No last day: ends the day before today. Last day before link start: link deleted.
4. Second save: no change (idempotent). Re-activate: link stays ended, person in the tray.
5. Chart as at a day before the last day still lists the person (guards against the read-time mistake).
6. HR User with no position rights marks Left: seat ends, no refusal.
7. Hook raising an error does not stop the Employee save.
8. Phase 2: one match -> placed; two -> not placed; none -> not placed; wrong branch/company -> not placed.
9. Script: dry run changes nothing; apply; second apply no-op; undo restores seat counts, ended links, created positions. On a copy with 3 leavers, 2 positions sharing a key, 1 full seat.
Each test gets a break test (remove the line, watch it fail) before it counts.

## 9. Size, honestly

| Part | Code | Tests incl. fixtures | Days |
|---|---|---|---|
| A. Hook + `_end` split | 0.5 | 1 (tests 1-7; shared fixtures exist) | 1.5 |
| B. Joiner fallback (phase 2) | 0.5 | 0.75 (test 8; five cases) | 1.25 |
| C. DTC script, dry run, sheets, undo | 1.5 | 1 (test 9: needs a multi-position fixture) | 2.5 |
| D. Dev copy rehearsal with real-shaped data, row-list review round, fixes | | | 1 |
| E. Grace run later | 0.25 (re-run, check feature, sheets) | | 0.25 |
| **Total** | | | **about 6.5 working days; 5.25 without phase 2** |

Drivers: the script (undo and the review sheets) and its fixture; the review round with the owner is waiting time, not work. Likely wrong: the 0.75 for phase 2 if the import path needs its own test (+0.5). The earlier relay was low by 3x because fixtures were not counted; here they are counted, and the shared case class is the reason they are small. **Not measured: any query count or timing; no bench was started.**

## 10. Not checked

- The Grace site's `org_structure` feature.
- The 072 drawing code in `portal.js` (people under new manager).
- The wall-chart print output, by running it.
- `.claude/work-in-progress.md`.
- That Frappe Data Import calls `after_insert`.
- Delivery of `scripts/` to the production host.
- `metrics._vacancies` flags in detail.
- Production data after the extract of this morning.

## 11. Decisions - APPROVED by the owner, 24 Dec 2026

The owner said "approve this approach with the recommended answers". All ten decisions in section 4 are approved as recommended:
1 yes · 2 not by the hook (only the 10 DTC Inactive rows in the one-time step, after she reads them) · 3 yes · 4 yes (raise seats) · 5 yes (department stays in the DTC key) · 6 yes (phase 2) · 7 yes · 8 yes · 9 yes · 10 no.
This approves the build on the local instance only. No push, no deploy, no production data change.

Added 24 Dec 2026 (owner, review round): a person marked Left with a last day that has not passed (today included, my reading of "strictly before today") has nothing written. Her words: "store nothing now, the nightly check empties the seat". Slice 208 alone does not free a future-dated leaver's seat and must not go to DTC production before the ALV-791 nightly job is on the same build.
