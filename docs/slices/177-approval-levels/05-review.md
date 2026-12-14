---
slice: 177-approval-levels
artifact: 05-review (change process step 5, senior architect review)
author: hrms-technofunctional-reviewer
date: 2026-12-15
tier: 1
read: worktree /Users/mac/hr-app/.claude/worktrees/177-approval-levels, branch slice/177-approval-levels, diff origin/dev...HEAD (merge-base 0476d26a1, origin/dev 847ed447f). HEAD was 39a130e2f when I started; two doc commits by other agents landed during the review (b9fe09286 DevOps 07 §5, a4ecf6375 security review). Neither touches code.
ran: own stack a177 (a177-bench, site test_site), started for this review and stopped afterwards
---

# Verdict: BLOCK. One fix of a few lines lifts it.

**HR can approve a request from Desk after the manager declined it, and the record then says the manager never acted.** I proved this on `test_site` (finding B-1). The manager's "who declined and when" is overwritten, so the audit answer this slice exists to give is false for that request. The fix is a few lines in `attendance_levels.before_submit` plus one test.

Nothing is exposed today. The rule ships switched off on every tenant (OPS-20), so no request is stamped until HR picks a manager rule. **B-1 must be fixed before any tenant switches on.** Everything else is P2 or below.

`SHIP` would only have meant "ready to ask for deploy approval". It is never permission to deploy. You decide.

**What I ran, and what I did not**

- **Proven by my own runs:**
  - `test_levels_177_spike`: 9 tests, OK.
  - `portal_levels_177_test.js`: 67 passed, 0 failed. That includes the 4 new AC-32 checks.
  - A probe on `test_site` that rolls back everything it writes. The draft count was 336 before and 336 after. It gave findings B-1, M-1 and m-5.
- **Not re-run by me:** `test_levels_177` (43), `_views` (24), `_qa` (26), `_http` (7), `test_approvals_099`, and the 14 existing suites. Their counts come from `04-test-report.md` and are **unverified by me**.
- **Not checked:** a real browser, the DTC-copy rehearsal (AC-84), 200 and 400 row sizes, 3G timing.

---

## Blockers

### B-1 · P1 · HR's Desk submit overrules a manager's final decline and rewrites the record

`attendance_levels.py:303-315` (`before_submit`) and `:290-300` (`stamp_outcome`).

**Scenario (proven, my probe):**
- The rule is `manager_then_hr`. The employee raises a request and the live manager declines it with "Not on site.".
- Stored before: `docstatus 0`, status `Declined`, `alvoraa_mgr_step "Declined"`, step by = the manager.
- HR opens the draft in Desk and presses Submit.
- `before_submit` → `clear_is_valid` is False → `stamp_outcome` → `write_step("Skipped", hr)`.
- **Submit succeeds.** Stored after: `docstatus 1`, `Approved`, `alvoraa_mgr_step "Skipped"`, step by = HR.
- `on_submit` (`attendance_correction.py:265`) also overwrites `alvoraa_reviewed_by`.
- `record_lines` now reads "Manager step: Skipped. HR approved it from the Desk before the manager acted."

**Why it is wrong:**
- The spec says a manager's decline is final: the AC-49 note, record variant (b), and edge-case row "HR acts from Desk ... before the manager".
- After this submit, the manager's decline exists nowhere in the eight fields. `db_set` writes no Version row.
- The record states something untrue. That is priority rung 2 (counsel 21 Nov: "who approved, when, before and after").
- The same path rewrites a stamped **Withdrawn** draft as "Skipped".

**Context:**
- Desk-submitting an *HR*-declined draft was already possible before this slice. That is not new.
- What is new: the manager's final step can be erased, and a false line is written over it.

**Smallest fix:** in `before_submit`, after the role check, refuse when `doc.get(STEP) == "Declined"` or the status is `Declined`/`Withdrawn` on a stamped request. Suggested words: "A manager declined this, and that is final. The employee can raise the day again." Add one test that submits a manager-declined draft as HR and expects a refusal with nothing written. See it fail first.

**Must-know question (holds the rank):** may HR overrule a manager's decline from Desk at all?
- If **no** (my reading of "final"): this stays P1, with the fix above.
- If **yes**: it drops to P2. Then the fix is only "never overwrite a `Declined` step; write the HR step beside it", and the record wording needs a new line you agree.
- **Ranked P1 until you say.** Owner of the rule: `hrms-business-analyst`. Owner of the fix: `hrms-fullstack-engineer`.

---

## Majors

### M-1 · P2 · The employee's own lists run about 15 queries per waiting levelled request

`attendance_correction.py:1276-1287` (`_my_requests_between`), `my_requests`, `_shape` → `attendance_levels.words` / `record_lines`, and `punch_fix.day_sheet` (`punch_fix.py:921`).

**Proven (probe, warm call, rule `manager_then_hr`):** with 0 → 3 waiting stamped requests, `my_requests` went from **3 → 48 SQL statements**. An earlier cold run showed 6 → 36 for 1 → 4.

**Why:**
- No call memo is open on these paths.
- So for each row, these run again: `live_manager` (3 reads), `may_act_from` → `_working_days_away` (holiday list plus holidays), and `files_of` (on a cleared row).
- `month()` also calls `route_words` twice (`:756-757`), and each call repeats `live_manager`.

**Why it is wrong:** `nfr-budget.md:64` says "no query inside a loop". The impact analysis (§4, Performance) promised flat counts, but only the HR, bell and manager lists were measured.

**Bound:** it is limited to one employee's own requests, at most 20 or a month. It does not grow with the company. That is why it is P2, not P1.

**Smallest fix:** in `_my_requests_between` and `day_sheet`, open the call memo and call the existing `attendance_levels.preload(rows)` before shaping. `_with_decide_flag` already does exactly this. Add one count test at 1 against 10 requests.

---

## Minors

- **m-1 · P3 · AC-66 not met word for word.** AC-66 asks for "the exact words of the prototype".
  - Variant (f): `attendance_levels.py:602-604` joins "Approved by {0}, {1}" and "No other HR person was set…" with a space and no full stop. It reads "Approved by Dev Malhotra, Thu 10 Dec No other HR person was set…". No test asserts this line (grep: 0 hits).
  - Variant (b): the result is "Not approved." The prototype has "Not approved. The employee raised the day again on {date} as a new request." (`prototype-v2.html:432`).
  - The test report marks AC-66 "covered". That is not so for these two variants.
- **m-2 · P3 · A person who is both HR and the live manager sees the same row twice once the wait has passed** (inferred from code, not run).
  - `manager_rows` (`attendance_levels.py:676-683`) keeps every unclear row, even after N days.
  - After N days, `turn_sentence` (`:273-278`) also makes the row HR-decidable.
  - So `_part_attendance_fixes` counts and lists it twice (`inbox_api.py:949, 973`), and the Approvals page shows it in both groups.
  - The engineer listed "two headings" as an acceptable simplification. The double count was not listed.
- **m-3 · P3 · A Shift Supervisor is refused on "HR only" rows in the portal but not on Desk.**
  - `not_yours_yet` → `turn_sentence` refuses any non-HR caller on every stamped row (`:265-266`).
  - `before_submit` returns at once for "HR only" (`:307`).
  - **Should know:** does AC-56's "levelled request" include "HR only" stamps? If yes, `before_submit` needs the same role check. If no, the portal is stricter than the spec.
- **m-4 · P3 · `manager_rows` sends the list of direct-report IDs back to the database as `IN (...)`** (`:666-670`).
  - The approved strategy (SEC-11, §6.4) said "one `frappe.qb` join".
  - `nfr-budget.md:65` asks for the scope to stay inside the query.
  - Flat in count, but the statement grows with team size. Fine at DTC sizes. The approved design was not built.
- **m-5 · P3 · The "+1 statement" note in `test_approvals_099.py:180-182, 232` is wrong. It is +2.**
  - Proven (probe, warm): the bell for a non-manager is 24 statements, and 22 with `manager_rows` stubbed out.
  - The second statement is `_employee_for(user)` inside `manager_rows`, although the bell already holds `who.employee`.
  - The budgets 62 and 27 still hold, thanks to headroom (not re-run).
  - Fix: pass the employee in (back to +1), or correct the comment.
- **m-6 · P3 · The typed-time form's privacy line still says only HR will read the explanation** (`portal.js:6996`, the only copy of that line). Under a manager rule the manager reads it too. The prototype has "Your manager and HR can ask you in person." (`prototype-v2.html:330`). See prototype difference 6.
- **m-7 · P3 · `open_evidence`'s new clause does not check that the request is still waiting** (`expense_evidence.py:681-682`, `attendance_levels.py:107-117`).
  - The live manager can open the proof of an approved or declined request for as long as they stay the manager.
  - Each open is logged. **Should know:** is that the intended reach? Spec §16.3 says "act on a direct report's request".

<details><summary>Nits (P4)</summary>

- `_same_time` (`attendance_levels.py:199-202`) has 0 callers. Delete it.
- The module docstring (`:7-9`) still says "Built so far: …" and lists half the module.
- `_approve_as_manager`'s docstring (`:422`) says "THE ONE use of `ignore_permissions` in this slice". `record_change` (`:484`) is a second one, justified there and allowed by the source test (`test_levels_177.py:487`). Make the sentence true.
- `inbox_api.py:961` hard-codes `can_decide: True`. The strategy (§6.8) said `False` for manager rows. The only reader that draws buttons from it is the preview page `next-inbox.js:204`, which is System Manager only and does not exist on production (`hrms_employee_next.py:1-25`). Harmless, but the flag no longer means anything.
- `approval_rule()` writes a security-log line on every read of an unknown stored value (`:71-74`), so one bad value logs on every bell. It cannot be written through the API.
- `decided_as` for an "HR only" stamp still returns "Manager" for HR who is also the manager (`attendance_correction.py:1996`).
- The `_part_attendance_fixes` docstring still says "D-2 is not built here".
- The branch is 2 commits behind `origin/dev`. Both are slice 176 (`847ed447f` a Desk-tile test, `95d4a8db3` a doc). They touch no file of this slice. Rebase before any push.
- `test_site` holds 336 drafts. The test report said 333 after its runs. My probe left the count unchanged, so 3 more were left by a run after the report.

</details>

---

## The points you asked me to look hard at

| Point | Finding | Label |
|---|---|---|
| Manager step, then HR | `not_yours_yet` asks the stamped branch before the punch-fix clause (`attendance_correction.py:2056-2059`). `turn_sentence`: HR role → a valid clear → no live manager → N working days | Proven by read |
| HR wait read live | `hr_wait_days()` is read on every call. Only `alvoraa_mgr_wait_days` is stored, at decision time (`write_step`). No wait date is stored | Proven by read |
| No live manager → HR at once | `turn_sentence:273-275`. `live_manager` checks Active, login, enabled, and not self (`:93-102`). `preload` repeats the same checks (`:801-807`) | Proven by read |
| Same person cannot do both | Portal: `turn_sentence:270`. Every door: `before_submit:316`. The exception uses `employee_in_scope` per HR user (`:247-260`) | Proven by read; the other-company case is untested (04) |
| Manager- and HR-raised → HR | `stamp_rule:135-138`: owner ≠ the employee's login → "HR only". `punch_fix_replaces` → "HR only" (the flag is cleared in `finally`, `punch_fix.py:1654-1658`) | Proven by read |
| Manager only sends punch fixes and held days through Manager then HR | `stamp_rule:139-140` (`is_punch_fix` = has a typed time or set-aside) | Proven by read; AC-100 per 04 |
| Every door that submits hits `before_submit` | All in-app submits of an Attendance Request go through `_submit_or_say_why` → `doc.submit()` (grep of `.submit()` outside tests). Desk, `frappe.client.submit` (`client.py:271-279`, read in v16.35.0) and workflow actions all call `Document.submit`. `level_one_approval` lives in `doc.flags`, and `flags` is a reserved key a client payload cannot set (`base_document.py:1598-1606`, `set():349`) | Proven by read. **Gap: B-1** |
| The one `ignore_permissions` in `_approve_as_manager` | Reached only after `_gate` (live manager, row lock, Workflow refusal, owner is the employee) and `_proof_gate`. It runs as the manager, so `on_submit` and `refuse_raiser_submit` see the real user. Spike AC-70 passed under me | Proven |
| `open_evidence` clause | Applies only when `parent_doctype == "Attendance Request"` and the caller is the live manager of a request with a manager stamp. Opens are still logged. Spike AC-44 (6 cases) passed under me | Proven. See m-7 |
| Hook order | validate: `guard_fields` sits before `guard_proof_fields` (still last). before_submit: after the three refusals, before `require_proof_before_approval` and `punch_fix.before_submit`. before_insert: after `stamp_proof_required` (`hooks.py:294-319`) | Proven by read |
| inbox_api and its +1 | Manager rows come from the same reader as the page. +2, not +1 | Proven, m-5 |
| Overlap check | Same query as stock (`hrms/.../attendance_request.py:109-132`, identical in repo and v16.35.0). It skips only a draft that is Withdrawn, or Declined **with** `mgr_step == "Declined"`. An HR decline (step empty, Cleared, Not acted, Skipped or No manager) still blocks. The check is the same in both directions, so a Desk submit of the old draft is blocked by the new one | Proven by read; break tests per 04 |
| Settings cross-checks | `check_settings` runs before `record_change` and `set_default` (`hr_api.py:3699-3702`). The window is tested with `is None` and `== 0`, never by truthiness (`:460-469`) | Proven by read |
| Stale clear | `clear_is_valid`: a stored `modified` after the clear, or a different set of private files, voids it (`:205-224`). Every writer on a waiting request I found (`verify_proof`, `withdraw`, decide decline, punch-fix confirm/dispute) uses `update_modified=False`, except `punch_fix.py:1599` (confirm on HR-filed rows, which are "HR only"). A void sends the request back to the manager, never on to HR | Proven by read |
| Rebase onto 176 | The hunks in `hooks.py`, `inbox_api.py`, `portal.js`, `panels.css`, `org-settings.html` and `run_dom_tests.js` touch only 177 lines. The 176 entries are intact (`run_dom_tests.js` 61 → 62 keeps the 176 file). No merge commits on the branch | Proven by read |
| Coordinator changes | (1) `manager_rows(who.user, with_quiet=False)` at `inbox_api.py:918`; budgets 62 and 27 in the diff. (2) `frappe.db.commit` stubbed for the whole test (`test_levels_177.py:28-35`, `spike:27-34`); `_qa` and `_views` inherit `LevelCase`. (3) `apEmptyLine` (`portal.js`, diff lines 376-386), two `hi.csv` rows (`:252-253`), 4 DOM checks, all passing under me | Proven |

**Do the tests test what they claim?** I read the fixture (`LevelCase`), the source pin (`test_levels_177.py:474-488`, which really parses both modules) and the spike. The break-test table in 04 is credible, and the two hollow tests it found (`test_ac79`, `test_ac90`) were fixed honestly. The gaps that matter are these:

- No test submits a **manager-declined** draft from Desk. Its absence is why B-1 got through.
- No test counts queries on the employee's own lists. That is why M-1 got through.

---

## Prototype differences (built against prototype-v2)

The first three were already known and are waiting for the founder. I assess them; I do not decide them.

| # | Screen | Prototype | Built | My view |
|---|---|---|---|---|
| 1 | S3 manager row | "Now: In 09:42 · Out missing · Asks to add: Out 18:05" | No "Now:". "Asks to add" only when a time was typed | Known. The reason holds: it needs the day's punches per row, which breaks M-1's rule. Your call |
| 2 | S1 hint | "Punch fixes, and requests that HR or a manager raises for someone, always go to HR." | "Requests that HR or a manager raises for someone always go to HR." | Known. The built line matches OQ-1 (an employee's punch fix goes to the manager). The prototype line would now be false |
| 3 | S6, Manager only | no variant drawn | "Approved by {name}, {date}" / "Not needed. The manager's approval is final." | Known. Reads consistently with variant (b) |
| 4 | S4 HR trail on "HR only" rows | "Raised by her manager. No manager step." / "Punch fix. No manager step." | No trail line (`trail()` returns None for non-manager stamps, `:611-613`) | New. The punch-fix line is false after OQ-1. The manager-raised line is simply missing |
| 5 | S2 | "Take it back" | "Withdraw" (existing word) | New. Wording only |
| 6 | S2 form | "Do not write health or family details. Your manager and HR can ask you in person." | "…HR can ask you in person." | New. m-6 |
| 7 | S6 (b) | "Not approved. The employee raised the day again on {date} as a new request." | "Not approved." | New. m-1 |
| 8 | S6 (f) | "Approved by {name}, {date}. No other HR person was set…" | full stop missing | New. m-1 |
| 9 | S6 for the employee | Proof line shown "for HR and the employee" | No Proof line for the employee | Spec wins (AC-67, PRIV-4, OQ-3 decided). Not a defect |
| 10 | S4 trail wording | "No manager is recorded for him." / "Her manager did not act in N working days." | "…for this person." / "This person's manager has not acted in N working days." | New. Gender-neutral. Wording only |
| 11 | S2 typed-time punch fix after a manager decline | "Raise again" | "Add missing time" | The engineer listed it as temporary debt |

---

## AC verification (grouped; 101 ACs)

"04" means the test report's claim, which I did not re-run.

| ACs | Status | Evidence |
|---|---|---|
| 1-9 settings | met (3, 4, 20: the log line and store-HR not asserted) | 04; code `check_settings`, `hr_api.py:3602-3605` read |
| 10 settings card | partial (no browser) | DOM 67/67 under me |
| 11-12 live wait, batch boundary | partial (04) | `_fill_boundaries` read. The parity test is per 04 |
| 13-20 stamp, guard | met in-process; REST PUT not run | code read; 04 |
| 21-28 employee words | partial: 26 (typed-time punch fix), 28 (human) | DOM under me; 04 |
| 29-32 manager list | met. AC-32 is now met | DOM 4 AC-32 checks under me |
| 33-40 manager step | met; 35 has no real race | 04; `_gate` read |
| 41-45 proof | met except 45 (gap, 04) | spike under me |
| 46-51 HR page | partial (04); 51 toast gap | code read |
| 52-57 HR turn | met; 56 portal and Desk for manager stamps; see m-3 | code read; 04 |
| 58-59 Desk skip | **partial: B-1** (manager-declined and Withdrawn drafts are rewritten as "Skipped") | **probe under me** |
| 60-65 workflow, same person, HR proof | partial (61: exceptions untested; 62: bulk) | code read; 04 |
| 66-69 record | **partial: m-1** (variants b, f) | code read against prototype |
| 70-74 Manager only | met | spike under me; 04 |
| 75-77 raise again | met; 77 met by existing code (`held_day.py` excludes Declined and Withdrawn from the count) | code read |
| 78-81 privacy | met (78 store HR not set up) | 04; code read |
| 82-92 release | 82 on `test_site` only; 84, 87 not run; 85 met at 60 rows; 91 gap (no monitoring query found in 07 or code) | 04 |
| 93-99 notice | met (OQ-11: prints on no real row today) | 04; `register_notice.py:582-601` read |
| 100-101 punch-fix route | met / partial | 04 |

## NFR verification

| Budget | Measured or reasoned | Result |
|---|---|---|
| Flat query count on lists (nfr 64, OPS-16) | HR, bell and manager lists flat at 5 against 60 (04, not re-run). Employee's own lists **3 → 48 at 0 → 3 rows** (mine) | **fail on the employee paths (M-1)** |
| Scope stays inside the query (nfr 65) | `manager_rows` uses an ID `IN` list | minor miss (m-4) |
| Bell cost | +2 statements on every Inbox read (mine) | pass, the comment is wrong (m-5) |
| Response times, 3G | not measured | not checked |

| Dimension | Impact analysis said | What the code does |
|---|---|---|
| Performance | slight cost, flat, nothing added when the rule is `unchanged` | The bell adds 2 statements even when `unchanged` (manager_rows cannot short-circuit, because of Q-E). The employee's lists are not flat (M-1) |
| Security | neutral, more control | Holds. One Desk door is missing a refusal (B-1). One new read surface (`open_evidence`), correctly narrow (m-7) |
| Reliability | neutral | Holds. A void sends the request to the safe side. Bulk keeps its savepoint per row |
| Scalability | neutral | Holds for HR and bell. `IN` lists (m-4) |
| Maintainability | slight cost, one module | Holds. 808 lines in one module, with one dead helper |
| Data integrity | neutral; only gap is a redone clear | **Degraded by B-1**: a final manager step can be overwritten by HR's Desk submit |
| Compliance / privacy | improves | Improves, except B-1 (a false audit line) |

## Compliance verification (spec §16)

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| Log who asked, who approved, when, before and after | 8 stored fields, `write_step` as the only writer, `record_lines` | V Record (04) | **partial: B-1 overwrites a final step; m-1 wording** |
| A second approver can be offered, not required | rule plus stamp at insert | T Stamp (04) | discharged |
| Notice rows unchanged; a clear names the manager | `register_notice.py:232-233, 585-601`; fingerprint untouched | V Notice (04) | discharged (prints on no real row, OQ-11) |
| DPDP access control and access logs | live-manager gate; `open_evidence` log; HR scope on groups | spike (mine), Q ac78/79 (04) | discharged; see m-7 |
| Retention: no change | nothing purges | none needed | discharged |
| AI | none | - | not applicable |

---

## What to delete

- `attendance_levels._same_time` (0 callers).
- The stale module docstring (`:7-9`) and the inbox "D-2 is not built" sentence.
- Nothing structural. The batch boundary resolver is the one piece I would question. It is approved (Q-D), and without it AC-85 fails, so it stays.

## What was done well

- **The stamp is written at insert and the state is worked out on read.** A changed setting moves only dates and never touches a request row. Nothing needs a backfill or a hand reset.
- **The Manager only path keeps the session user as the manager**, instead of `set_user("Administrator")`. So `on_submit` records the real decider, and `refuse_raiser_submit` still runs.
- **The level-one flag lives in `doc.flags`**, which Frappe refuses to fill from a client payload (`RESERVED_KEYWORDS`). The skip cannot be forged.
- **Every manager-step write uses `update_modified=False`.** So a clear does not void itself or HR's held-day token, and any other save voids it towards the manager, the safe side.
- **The overlap loosening is two exact cases on top of the stock query**, with the HR decline still blocking. It is not a rewrite of the overlap check.
- **The test engineer said plainly which build tests were hollow**, and fixed them without deleting them.

## Confidence

- **Proven:** the items marked proven above. Commands: spike module (9 OK); DOM file (67/0); one rollback probe giving B-1, M-1 and m-5. I read Frappe and HRMS v16.35.0 inside `a178-bench`, read only.
- **Inferred:**
  - m-2, from `manager_rows` and `turn_sentence`.
  - m-3, from `before_submit:307`.
  - "Every in-app submit goes through `doc.submit()`", from a grep of `.submit()` call sites. Data Import was not run.
- **Not checked:** a real browser, the DTC-copy rehearsal, 200/400 rows, 3G, Data Import as a door, the full existing suites.

## Subtract pass on this review

**Removed:**
- A suspected contradiction between the HR trail and "not yours yet". `trail` is drawn only on decidable rows (`portal.js` `apRowHtml`, `k === "att"`).
- A suspected read leak to a manager who has Left. `_employee_for` filters on Active (`attendance_correction.py:287-295`).
- A suspected stale clear caused by HR's own proof check. `verify_proof` uses `update_modified=False` (`attendance_proof.py:237-239`).

None of the three survived the trace.


---

## Re-review, round 1 (15 Dec 2026)

**Verdict: SHIP WITH FIXES. B-1 is fixed, and the fix brings in no new blocker.** What is left is P3 and below: one cost note that is wrong, two tests weaker than their claims, and one sentence that can go missing on one screen. `SHIP WITH FIXES` means ready to ask for deploy approval once you accept or close the P3 items below. It is never permission to deploy. You decide.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, HEAD `eb98990ef` when I started. The diff I read is `ac75df1e2..eb98990ef` (10 files). I read the changed functions in full, plus their callers. Stack `a177` (`a177-bench`, site `test_site`); its app folders are bind mounts of this worktree (checked with `docker inspect`).

**Came in during this review:** `a80f334ac`, the security re-verification. Same login as the slice. It touches only `06-security-review.md` (+104 lines). No code.

**What I ran**

- `test_levels_177_fixes`: **18 tests, OK** (276 s). It printed `my_requests 11, month 37, day_sheet 9` at 1 request and at 4, the same as the engineer's figures.
- `test_approvals_099`: **26 tests, OK**. It printed 62 statements with 5 waiting and 62 with 40 (budget 62), 27 with no argument (limit 27), and `get_nav_counts` 24 (limit 25). So the m-5 budgets hold, and they have no spare at all.
- One read-only probe on `test_site`: the SQL Frappe builds for `raised_again` when a row has no dates (finding r-3). It wrote nothing.
- **Not re-run by me:** `test_levels_177` (43) and `test_levels_177_views` (24). Those counts come from the orchestrator's run and are **not verified by me**. `test_portal_security_010` (its ceiling went up to 2) was changed in this round, and **as far as the notes say, nobody has run it this round**. I read the counter instead (the security re-verification did the same).
- I hit no failure caused by the roughly 339 leftover drafts on `test_site`.
- **Not checked:** a real browser, and the DOM test for "177 item 6" (`portal_punchfix_simplify_qa_test.js`).

### The claims, one by one

| Claim | What the code does | Label |
|---|---|---|
| **B-1** fixed | `before_submit` (`attendance_levels.py:298-325`) now refuses a manager-stamped request whose step is `Declined`, or whose status is `Declined` or `Withdrawn`, before `stamp_outcome` can write "Skipped". It is a document hook, so Desk, `frappe.client.submit`, `decide` and `approve_verified` all reach it. The manager's own approval skips it by flag, but `_gate` (`:358-359`) already refuses a decided request. The test `test_b1_desk_submit_*` would fail on the old code, because the old submit succeeded | Proven by read; doors tested by `test_b1_*` |
| **m-3** fixed | The non-HR refusal now runs for every stamp, "HR only" included (`:302-308`) | Proven by read |
| **m-2** fixed | `manager_rows` drops rows that HR's own queue already shows, for an HR caller (`:750-751`, `_hr_will_see :675-698`). `test_m2_*` counts the row once in the lists and once in the bell | Proven by read and test (orchestrator's run). **The cost claim is wrong**, see r-1 |
| **m-5** | Comments now say two statements, and the budgets 62 and 27 are left with no spare | Proven: 62 and 27 printed under me |
| **M-1** fixed | `_my_requests_between` and `my_requests` open the call memo and call `preload` (`attendance_correction.py:1285-1293, 1311-1319`). `Flat.test_m1_*` compares 1 against 4 requests | Proven: 11 / 37 / 9 printed under me, at 1 and at 4 |
| **F1, F2, F3** | Fixed as the security re-verification says. I agree with its reading, including its R2 (the F2 test cannot fail on the HR name) | Proven by read |
| **AC-66 (b), (f); items 4 and 6** | (b) `raised_again` plus `_fill_raised_again`; (f) the full stop; item 4 a new "HR only" trail line; item 6 the typed-time line | Proven by read. (b) has a gap on one screen, see r-3 |
| **Deletes and docstrings** | `_same_time` gone (0 callers before), docstrings corrected, ceiling 2 added | Proven by read |

### The four things you asked me to look at

**1. Does the new `before_submit` order change anything for unstamped requests or for existing approvers?** No. *Proven by read.*

- The first line is now `if not stamp or level_one_approval: return`. An unstamped request returns exactly as before.
- A request is unstamped whenever the tenant rule is `unchanged` or unset: `stamp_rule` returns before writing anything (`:126-130`), and `guard_fields` stops anyone setting the stamp by hand.
- The only code that submits an Attendance Request is `decide` (`attendance_correction.py:2400`) and `_approve_as_manager` (`attendance_levels.py:442`). I grepped every `.submit()` outside tests in `alvoraa_portal` and `hrms/alvoraa_hr_core`. `approve_verified` calls `decide` per row. `punch_fix.confirm` and dispute use `db_set`, not submit. The bulk paths (`held_team.bulk_days`, slice 096) file requests; HR decides them through `decide`.
- Scheduled jobs run as Administrator, and Administrator holds System Manager, which is in `HR_ROLES`.
- The new refusals sit after the role check, so a Shift Supervisor gets the role refusal, not the "final" one.

**2. Could the m-3 change refuse a submit that works today on a tenant with the rule unset?** No. *Proven by read.* With the rule unset there is no stamp, and the hook returns on its first line. It changes behaviour only for "HR only" stamps, which exist only after a tenant picks a rule. That matches AC-56: "on an empty-rule request they act as today". One effect to know: if a tenant switches a rule on and later back to `unchanged`, its older "HR only" requests keep their stamp, so a Shift Supervisor still cannot submit those from Desk. The portal already refused them. That is the slice's "a stamped request keeps it" rule, not a defect.

**3. The extra queries in `raised_again` and `_hr_will_see` when no memo is open.**

- `raised_again`: with no memo, `record_lines` calls it twice when it finds a later request (`:616-617`), so two reads for one row. It only runs for a manager-declined row shaped on its own (a single decide or withdraw answer). Lists preload it in one read. Nit, see the list.
- `_hr_will_see`: it opens its own memo, so `preload` always works inside it. The cost does not grow with rows. But it is about ten statements, not one. See r-1.

**4. Does `hide_reason` / `may_read_reason` leave any path that shows a manager's decline reason to someone else?** None that I found in the portal. *Proven by read.*

- In `_shape`, the reason reaches `note`, `alvoraa_review_note`, `level.line` (from `words`, `:529`) and `record` (`:583`). `hide_reason` blanks all four.
- Other readers of `alvoraa_review_note`: `to_review` (waiting rows only), `hr_groups` (HR only), `manager_rows` (waiting rows only), `punch_fix.day_sheet` and `status_cards` (the caller's own record), and the inbox list (`inbox_api.py:1228-1243`, the employee's own). None gives a manager's reason to a third person.
- `may_read_reason` checks the HR role, not HR scope. That is safe because `month()` has already refused an HR person outside their scope in `_subject`.
- Outside the portal, a REST read of the document is not covered. The security re-verification raised that as its R3. I do not repeat it.

### Findings, worst first

**r-1 · P3 · The m-2 fix costs about ten statements, not "one extra read", and no test measures it.** *Inferred from reading; not measured.*
- `attendance_levels.py:675-698`. Who it hits: a person who is both HR and a manager, with at least one waiting levelled request from a direct report.
- What runs: `review_queue_filters` (the caller's Employee row, permitted companies, permitted employees), then `preload` (files, user names, the employee and manager rows, enabled logins, three reads for the HR boundary), then one `get_list`. This happens on `manager_queue` and on every bell read for that person.
- It does not grow with the number of requests, so it is not a loop. But the notes say "one extra read", and the 099 budget test cannot see it: its caller (`w.boss`) has no levelled requests, so `_hr_will_see` returns at once (`test_approvals_099.py:186-194`). The budget is 62 and the measured figure is 62 (my run), so there is no spare. The bell for someone who is both HR and a manager is the one case nobody has shown fits inside it.
- **Smallest fix:** one count test for an HR person who is also a manager, and the right number in the notes. Owner: test engineer.

**r-2 · P3 · Two of the new tests are weaker than the finding they close.** *Proven by reading the tests.*
- F2: the test uses a manager-declined request, where the Proof line was always "Not looked at". So the "no HR name" half could never fail. The security re-verification found this (its R2); I agree and do not repeat the fix.
- F3: the live manager's month read is only checked by calling `may_read_reason` directly (`test_levels_177_fixes.py:117-120`), because the fixture has no `manager_scope` User Permission. The rule is proven; the screen for that person is not.
- These are proof gaps, not code faults. The code they cover reads correctly.

**r-3 · P4 · On the day sheet, the "raised the day again" sentence can never appear.** *Proven: SQL printed on `test_site`.*
- `punch_fix.day_sheet` (`punch_fix.py:890-899`) reads its rows without `from_date` or `to_date`. `record_lines` → `raised_again` then filters on empty dates, and Frappe turns that into `from_date IS NULL AND to_date IS NULL` (probe output). So it always finds nothing, and the Result line says only "Not approved."
- Who would notice: an employee whose newest punch fix for a day was declined by the manager, and who then raised the same day as an ordinary request. Narrow, and the month view and "My requests" do show the sentence.
- **Smallest fix:** add `from_date` and `to_date` to that field list.

<details><summary>Nits (P4)</summary>

- `record_lines` calls `raised_again(row)` twice (`:616-617`). With no memo open that is two reads. Keep the first answer in a variable.
- `preload` now runs its employee and boundary reads for a list that holds only "HR only" stamps (`:859-887`). `_fill_boundaries([])` still asks the Employee and Holiday List Assignment tables with an empty list. Constant, small.
- The new typed-time line (`portal.js:6996`) is not wrapped in `drT`, so it has no Hindi line. The line it replaced was not wrapped either.
- The m-2 filter hides a row from the manager list once HR's queue holds it. HR's list shows 50 rows. On a tenant with more than 50 waiting, that row can sit past the 50 like any other. Same cap as every other row, so no new loss.

</details>

### m-7 and the skipped security-log line

- **m-7 (the manager can open a decided request's proof): acceptable. I close it.** AC-44 and the spec's permission matrix give the live manager their direct reports' proof with no "while waiting" condition. Frappe's own `manager_scope` read already reaches the decided request. Every open is still logged. The comment in `open_evidence` now says so. Debt label: **intentional trade-off**.
- **No log line in `hr_api._require_hr`: acceptable for this slice, as a ticket.** The refusal itself works. It is older than this slice and serves five endpoints, so changing it here would change five screens the slice did not approve. The security re-verification ranks it P3 (its R1) and SEC-10 stays partial until it is done or you accept it in writing. Debt label: **temporary debt**, removed by the ticket.

### What was done well

- The B-1 fix sits in the document hook, not the portal endpoint, so every door is closed by one check. A control test proves HR can still Desk-submit a waiting request.
- The F2 fix asks who the **caller** is, not what is in the payload. That closes every portal answer at once.
- The M-1 fix reused the existing `preload` and call memo instead of adding a new cache.
- m-7 was left alone with a written reason tied to the AC, instead of being changed to please the review.

### Must-know questions

None. B-1's open question (may HR overrule a manager's decline from Desk?) is now settled in code as "no". If you meant "yes", say so and it becomes a new change.

### Subtract pass on this section

I removed a paragraph repeating the security re-verification's REST finding (R3), and a list of every test name. Nothing else could go without losing a finding or a label.

## Re-review, round 2 (15 Dec 2026)

**Verdict: SHIP WITH FIXES.** The three round-1 findings and the nits are done as asked, and I found no new defect. The open items are the same written-acceptance items as before (security R1 log line and R3 REST read, the six prototype differences), plus one P4 below.

Where I looked: worktree `.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels`, HEAD `222a1260a`, diff `82631fd13..222a1260a` (two commits, both this slice's own; `origin/dev` still `847ed447f`, nothing came in). Read only. **No test was run by me** — the stack is stopped. The engineer's figures (fixes 23, levels 43, views 24, qa 26, http 7, approvals_099 26, portal_security_010 45, DOM 62/0; bell 80 to 65) are **their claim, not checked by me**.

### r-1 — closed. *Proven by read.*
- `inbox_api.py:945-949`: the rows taken out of the manager part are exactly `decidable(filters, None)` — the same list `count_fn` and `rows_fn` count and show as HR's part. So a row can only leave the manager part by being in HR's counted part. **It cannot vanish from both.** A row HR may not press (`can_decide` false) stays in the manager part, so it is not lost either.
- The closures (`mine_to_clear`, `count_fn`) read `mgr_rows` when called, after the reassignment, so count and list use the filtered list. `available` is read before the filter but is already true for HR.
- Does the bell drop the same rows as the page's `_hr_will_see`? For a manager row (a direct report's, not yet cleared, live manager is the caller), `turn_sentence` (`attendance_levels.py:258-275`) lets HR decide only once the wait has passed — the same test `_hr_will_see` uses (`not clear_is_valid and not with_manager`). Both then apply HR's `review_queue_filters`. *Inferred* they agree; the engineer's "acceptable simplification" note is fair.
- The test (`HrWhoIsAlsoTheManager`) proves the bell no longer calls `_hr_will_see` and the page cost is flat. It does not itself check the bell count; `test_m2_*` does that (engineer's claim, green).

### r-2 — closed. *Proven by reading the tests.*
- F2 now uses an approved request with a verifier name found nowhere else, read through `confirm` and `day_sheet`, plus a control that HR does see it. It could fail; the notes record a break-test.
- F3 now grants the real per-report User Permission, so the month screen is read as the live manager. After `reports_to` changes, the former manager still holds the permission, so the refusal must come from the code. This test can fail for the right reason.

### r-3 — closed. *Proven by read.*
`punch_fix.py:894` now reads `from_date` and `to_date`, so `raised_again` gets real dates. `test_r3_*` checks both sentences.

### Nits — done.
`record_lines` reads `raised_again` once (`:616`). `_fill_boundaries` returns at once on an empty list (`:822`); its one caller (`:892`) uses no return value.

### New finding
**r2-1 · P4 · The three new portal sentences show English to a Hindi user.** *Proven:* `grep` finds none of them in `translations/hi.csv`. The line it replaced was plain English with no `drT`, so nothing got worse, and no user on any tenant is set to Hindi today (ALV-462). **Acceptable for now** as temporary debt: add the rows when a native reader gives them. Owner: whoever does the next Hindi batch.

### Subtract pass
I removed a line repeating the round-1 m-7 and R1 decisions. Nothing else could go.
