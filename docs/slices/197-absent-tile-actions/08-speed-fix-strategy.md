# Slice 197 - speed fix: strategy only (23 Dec 2026)

Worktree `/Users/mac/hr-app/.claude/worktrees/197-absent-tile-actions`, branch `slice/197-absent-tile-actions`,
built on origin/dev `99cfc7eb` plus five local doc/test commits. **No product code was changed.**
Labels: **proven** = I measured or read it this session. **inferred** = follows from what I read. **not checked** = say so.

## 1. The rule and the problem

- Her rule: a "Mark left" press slower than 2.5 s does not go to main. HR's absent list should be about 500 ms.
- Dev today: press 1.4-3.5 s with no login, 3.9-9.1 s for a person with a live session; Home right after a
  live-session press 3.2-3.5 s (normal 1.6-1.9 s); list 0.76-1.22 s. **Fails.**

## 2. Where the time goes (all proven on `rehmig.localhost`, DTC-size copy, `a194-bench`)

The Mac was at load 9-16 the whole time, so totals are inflated 3-5x against dev (load 2.4). Compare shares and
before/after pairs, not seconds.

| # | Cause | Evidence | Share of a press |
|---|---|---|---|
| 1 | `advance_access.on_employee_update` runs on every Employee save where the status or company changed. For a Left, it re-syncs **every Loan Approver's** permission rows. The one approver on the copy needs `get_user_permissions` (hundreds of rows, rebuilt cold) | 0.95 s in a 3.0 s press, and 1.65-2.7 s in two cProfile runs (30-35%) | **one third** |
| 2 | **Live-session path only.** Switching the login off makes Frappe delete the person's sessions, and each delete **commits in the middle of the save**. That commit fires the "clear the whole site cache after commit" job we queued earlier (ALV-724 fix), so the rest of the save rebuilds everything from the database | Meta rebuilds 46 -> 93, queries 1,438 -> 2,328, press +1.5 s. `clear_cache` seen firing inside `delete_session`. Each extra session adds about 0.1 s (8 sessions: +0.7 s) | **+50%** |
| 3 | The re-check `lists_for` (one person) | 0.29-0.68 s in a profile, not 1.4 s. Its doubtful-day query for one branch measured 45-140 ms (all 6 branches: 460 ms). The 1.4 s I saw before was cold cache plus load | 5-10% |
| 4 | Everything after the save is cold, because the queued clear empties the site cache once the request ends | Inferred from 2 and from Home 3.2-3.5 s. The Home load was **not** re-measured | the Home slowness |

Not the cause: a missing index. `alvoraa_branch_attendance_date_index` and `company_attendance_date_index` already exist
(proven, `show index`); the one-branch query already uses the first. My covering index earlier did not help either.

## 3. Recommendation: two small changes, no cache, no new index

Ladder rung: **new code in two existing functions**. Configuration and customisation cannot reorder our own handlers.
A cache, a new table or a background job was rejected (section 6).

**Change A - `advance_access.on_employee_update` stops doing work that cannot change anything.**
Today: any company or status change re-syncs all approvers. What really matters, read from `sync_approver` and
`_approver_companies`: the approver's rows are "every employee of the approver's companies, any status"; the only
thing a status change touches is **that person's own approver status** (a Left approver reads nothing).
So: a new employee (no `before`) or a company change still re-syncs all approvers, exactly as now. A status-only
change re-syncs only the employee's own login (`doc.user_id`, if any). Same outcome, a few queries instead of the
approver rebuild. `on_user_update` (enabled flag) already handles the login switch-off separately.

**Change B - `overrides/employee.py` queues the site-cache clear last, not first.**
Move `queue_the_site_cache_clear()` to the end of `AlvoraEmployee.on_update`, inside `finally`, so a failed step
still queues it. The clear still happens in full, once, after the final commit. A mid-save commit by Frappe's session
delete then has nothing queued to fire. The existing pin test only checks the call is present and `frappe.clear_cache()`
is absent, so it stays green and must still pass.

**Measured effect of the two together (my own throwaway patch in a script, not committed; two paired runs, load 11 and 15):**

| press | before | after |
|---|---|---|
| no login | 2.9 / 2.8 s; 6.4 / 6.2 s | 2.7 / 2.0 s; 3.5 / 2.7 s |
| 1 live session | 4.8 / 4.4 s; 19.2 / 6.8 s | 3.3 / 2.9 s; 4.7 / 3.5 s |
| 8 live sessions | 5.5 / 3.5 s; 7.3 / 6.4 s | 2.9 / 2.7 s; 3.4 / 4.0 s |

The two pairs disagree by 2x because the load changed, but after is lower in all 12 pairs, by 0.3-3.5 s (no login) and
1.1-14.5 s (sessions; the 14.5 s is one cold outlier). **Expected on dev (inferred, not proven): no login about 1.0-2.0 s; live session about 2.0-2.5 s.
This is close to the 2.5 s line for the live-session case.** The real answer is a measurement on dev after you say
"push to dev". If the live-session press is still over, the next candidate is item 4 (the empty cache after the press),
below.

## 4. Home right after a press, and HR's list

- **Home after a press (item 4):** not fixed by A+B. The site cache is still cleared after the commit, as ALV-724 left
  it. I do not recommend dropping that clear: it is ERPNext's, and a stale Employee cache is a worse failure than one slow
  page. If dev still shows 3 s after the fix, bring me the number and we choose then.
- **HR's list (budget 500 ms): not reachable with a safe small change that I could prove.** On DTC size the list is
  about 1.1 s; the biggest piece is the one-company attendance count (460 ms) plus the check-in count (120 ms).
  What I tried: (a) an "Absent-only first" pre-filter forced onto the `status` index cut that one query 2x
  (about 0.2 s), but with the real day limit it still passes 299 branch-days on, so the second query is no smaller;
  (b) a short cache of the doubtful set: it holds no personal data, but HR opens the list once in a while, so most
  opens miss and it would add a correctness question for little. **Recommendation: do not change the list now.**
  Ship A+B, re-time the list on dev (it was 0.76-1.22 s there, at DTC size), and ask her whether 500 ms is still a hard
  rule. Not checked: dev's actual attendance volume.

## 5. Plain steps: what happens when HR presses "Mark left"

Example: HR presses it for Asha (made up), who has a login and is signed in on her phone.

| | Today | After the fix |
|---|---|---|
| 1 | The server checks HR may do this, and that Asha is still on the list. | Same. |
| 2 | It writes a note on Asha's record. | Same. |
| 3 | It saves Asha as Left. ERPNext switches her login off. | Same. |
| 4 | **Her phone is signed out. Frappe saves its work to the database at that moment, which also empties the shared memory of screens and settings.** | Her phone is signed out. The memory is **not** emptied yet. |
| 5 | **Every step left in the save (the note, the loan-approver permission check, the checks) has to rebuild what it needs from scratch.** | The rest of the save uses the memory it already has. |
| 6 | **The loan-approver check re-does the permissions of every Loan Approver, even though Asha is not one.** | The check looks only at Asha's own login. It finishes in a fraction of the time. |
| 7 | The page says "marked as left". | Same. |
| 8 | The shared memory is emptied once, after the answer. | Same. The next page opened by anybody is a little slower, once. |

Bold rows are what changes. What does **not** change: who may press it, every refusal sentence, the note, the
status and last day saved, the log lines.

## 6. What I rejected, and why

| Idea | Why not |
|---|---|
| Narrow the re-check to one person's run days | It is 5-10% of a press (item 3). A new rule that must give the same answer as the list is risk for little gain |
| Cache the doubtful set | Low hit rate on the list; the press must read fresh. Invalidation is by time only. Not worth it at this size |
| New or covering index | Indexes exist; my covering one was not used and changed nothing |
| Skip the whole-site cache clear for a Left | Changes ALV-724's agreed safety argument; ERPNext's own call |
| Cap or skip deleting sessions | It is Frappe's behaviour and the only thing that signs the phone out (SEC-6) |
| Move the work to a background job | The page must say "done" and the person must be signed out when it does |

## 7. Impact, personas and the other slices

- **Callers (grep, worktree):** `on_employee_update` in `advance_access.py`: 1 hook (`hooks.py:434`), no direct caller; `AlvoraEmployee.on_update`:
  1 override (`hooks.py:1311`), pinned by `tests/test_employee_save_speed_724.py` (3 pins). `_doubtful_days` (not changed): 3 callers (the tile, Data review
  D5, one test).
- **Cross-slice:** Change A belongs to loans 174/175 (slice 095 rows). It touches **only** the status-only branch. Run `test_advance_access_095`,
  `test_advance_rules_095`, `test_advance_opening_174`, `test_advance_qa_095`. Change B touches every Employee save on every tenant (joiner, payroll
  edits); the 724 tests plus the full 197 and 194 groups must pass.
- **Personas:** HR Manager and CXO: faster press, same refusals. Manager and Employee: unchanged (Home after a press unchanged).
- **Seven dimensions:** Performance **improves** (-30 to -55% on a press); Security **neutral** (no permission code changes; the sign-out still happens in
  the save); Reliability **improves** (fewer rebuilds mid-save; `finally` keeps the clear queued on failure); Scalability **improves** (the approver
  re-sync was per approver, per Left); Maintainability **neutral** (a smaller branch plus one moved line); Data integrity **neutral to a small risk**
  (see below); Compliance/privacy **neutral** (no new data, no log change).
- **Risks:** (1) If approver rows ever depended on an employee's status for **other** approvers, Change A would leave them stale: read in
  `sync_approver`, they do not (rows are by company, any status), and the existing tests must prove it. (2) An approver whose own login is changed via the
  employee's `user_id` swap is **not** handled today either; unchanged. (3) Change B: the cache is cleared after the last commit as before; the only
  new window is "a mid-save commit happens, then the save fails": the `finally` queues the clear for that.

## 8. How the tests will prove it (each is break-tested: undo the change, watch that test fail)

1. **A, same result:** approver with SYNC rows; a non-approver employee goes Left -> the approver's rows are identical and `sync_approver` was not called for
   that approver. Fails on today's code (it is called).
2. **A, still works:** the approver's **own** Employee goes Left -> their rows are removed. A new employee in the company -> the approver gains a row.
   A company change -> both approvers re-synced. These pass before and after (they pin what must not move).
3. **B, no mid-save clear:** an employee with a login and one real Sessions row is saved Left; count whole-site `frappe.clear_cache()` calls: **0 before the
   commit, 1 after**. Today it is 1 before. A second test: a step after `update_user_status` raises -> the clear is still queued.
4. **Speed pin (no clock):** the statement count of a live-session press, measured with the same counter `test_absent_197_budget` uses, must be within a
   fixed bound of the no-login press (today 2,328 vs 1,438; the bound is set from the fixed code). A count does not wobble with load.
5. Existing: the 724 group, the 095/174 advance group, 194 and 197 groups, `check_app_integrity.py`.
6. **Real timing is on dev only**, after your word to push: one press with no login, one with a live session, then Home, three each, load noted.

## 9. Not checked / limits

- Dev timings after the fix (needs dev). The Home load after a press. A person with many sessions on a phone (I tried 1 and 8).
- Absolute numbers on the Mac (load 9-16). `rehmig` holds real DTC data; only made-up "ZZ" people were created and then deleted. The
  `a194-redis` queue on this stack was already at its 1,100-job limit, so my script ran with the in-test flag; that skips one background job (create contact).
- Whether the one Loan Approver on the copy matches DTC's real count (more approvers = a larger share for item 1; fewer = smaller).
- I did not profile `ui194.localhost`, dev or production.
