# ALV-610 and ALV-601: senior architect review

**Verdict: SHIP WITH FIXES.** The server lock is correct and has no gaps I could find, and its tests can fail. But the "hide the button" half of ALV-610 sits on a screen no user can reach today. Nobody can see it work, and if the screen came back it would read the old rule.

`SHIP WITH FIXES` means ready to present for a push decision once the user answers Q1. It is not permission to push.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv610-601`, branch `slice/alv610-601`, HEAD `fd367b54`. Diff `55ed5ed7..fd367b54`, 3 commits, all by this slice. Since the base, the local `origin/dev` ref (`16acc7ed`) has one more commit (ALV-574 CI). It does not touch `goals_api.py`, `performance_api.py` or `portal.js`. I did not fetch fresh from GitHub, so a newer remote is **not checked**.
Python tests ran on bench `e2e603-bench`, site `e2e603.localhost`. That bench mounts the **other** worktree, `alv602-603-e2e`, which is checked out at `72f1f720`. I compared the three changed Python files byte for byte with `cmp`, and they are the same (proven).

Risk tier: 1 for ALV-610 (who may change what, review text). 3 for ALV-601.
Labels: **P** proven (read or ran it), **I** inferred, **N** not checked.

## Blockers
None.

## Majors
None.

## Minors

### m1 (P3). The "button hidden" change sits on a screen no user can reach, and that screen's real payload still uses the old rule
- **Proven:**
  - `gpLoadPerformance` draws the Save Self-Assessment button (`portal.js:21330-21350`). It has three callers: `apOpen`, `apSync` and `apSubmit` (`portal.js:21083, 21146, 21156`). All three pass an appraisal name.
  - So the payload always comes from `performance_api.get_appraisal`, never from `goals_api.get_appraisal_data`. Its `get_appraisal_data` fallback (`portal.js:21235`) is never taken.
  - `get_appraisal` still sets `can_self_assess = docstatus == 0 and own` (`performance_api.py:897`), with no stage check. `list_appraisals` does the same at `:848`, but no JS reads that one.
  - The screen itself is dead. `_gpLoadAppraisal` (`portal.js:20997`) has no caller. No template or JS string anywhere in the worktree creates `ap-list-view`, `ap-detail-view` or `gp-perf-body`. I grepped the whole worktree, excluding `node_modules` and `docs`.
- **Inferred:** no employee can see the button today, so no employee meets a mismatch. `scripts/run_dom_tests.js` agrees: its header says `#panel-appraisals` is "a panel the page has not had for a long time".
- **Scenario if the screen is revived:** employee sends the self-review (stage Manager Review), then opens their own appraisal through `apOpen` → `get_appraisal` returns `can_self_assess: 1` → the button shows → clicking it gets the new refusal. The button shows when the server would refuse, which is the opposite of what was approved.
- **What this means for Q3 of the brief.** On `get_appraisal_data` itself, the new flag matches the server rule exactly (P). Both use the same stage read, `Extension.review_status or "Not Started"`, and the same tuple, `review_items.SELF_REVIEW_DRAFT`. The flag also has `docstatus == 0`, which the server matches with its own `docstatus == 1` refusal. Docstatus 2 is filtered out of that query. But the approved outcome, "the button is hidden after sending", cannot be shown on any live screen.
- **Smallest fix (pick one; needs the user, see Q1):**
  - (a) Make `performance_api.py:897` use the same rule. That is one line: `ap.docstatus == 0 and ap.employee == me and _review_status(appraisal) in _SELF_REVIEW_DRAFT`.
  - (b) Accept that the screen is dead. Delete the `can_self_assess` line in `goals_api.py:1011`, because nothing breaks without it. Raise a backlog ticket to remove the dead Appraisals panel code.
  - I lean to (b), by the delete test. It is the user's call, because she approved decision 2.

### m2 (P4). The new chip colour is just under the AA contrast line in light mode
- **Proven, by computing it:** `--green #1B7F5A` on `--green-lt #E8F4EF` gives 4.40:1. AA for small text needs 4.5:1. Dark mode gives 6.11:1.
- Before the fix the text was invisible. The pair is the same one the "Completed" chip and `pfTeamReviewStatusBadge` already use, so this is the existing palette, not something new. Backlog only.

## AC verification

| AC (approved 8 Dec) | Result | Evidence |
|---|---|---|
| `save_self_assessment` refuses outside Not Started / Employee Review | **met** (P) | `goals_api.py:1029-1032`. Test `test_self_assessment_is_refused_after_the_self_review_is_sent` covers all 4 locked stages and checks the stored text is unchanged. |
| `save_reflections` refuses the same way | **met** (P) | `performance_api.py:950-952`, and its own test |
| Employee branch of `save_forward_planning` refuses; manager/HR branch unchanged | **met** (P) | `performance_api.py:3208-3210`. The check runs before `_get_or_create_extension`, so a refusal creates no record. The test proves the manager still saves in Manager Review. HR (not the subject) skips the check because `ap.employee != me`. That is proven by reading; no test. |
| A send-back reopens editing | **met** (P) | `test_a_send_back_opens_the_words_again` goes through the real `return_for_revision`. It asserts on `save_self_assessment` and calls `save_forward_planning`, which would raise if refused. It does not call `save_reflections`; that endpoint uses the same tuple and the same helper. |
| Save Self-Assessment button hidden after sending | **partial** | Correct in `get_appraisal_data` (P), but that payload never reaches the button, and the screen is unreachable (m1). Not browser-testable (N). |
| ALV-601: Feedback Ready text readable | **met** (P) | `portal.js:23801` changes to `var(--green)`. 4.40:1 contrast (m2). |

## The five checks asked for

1. **No other server path can write the employee's words after sending (P).** I grepped every write in `alvoraa_portal` and `alvoraa_goals`, excluding tests and patches, to these fields:
   - `reflections`, `achievements_text`, `challenges_text`, `development_needs_text`, `support_needed`, `next_period_goals_text`, `overall_comment`, `page_data`, `self_rating` and `self_comment`.

   Each writer is one of these:
   - stage-checked: `save_self_review_narrative` :3176, `save_support_needed` :3738, `save_review_page` :4476, `submit_employee_review` :4602, and the item endpoints through `_review_actor` / `_ITEM_STAGES["subject"]`
   - retired: `save_kpi_self_review`
   - one of the three fixed here

   **`set_review_selection` is safe (P).** It calls `_selection_record`, which refuses through `refuse(...)` when `_review_status(appraisal) not in _SELF_REVIEW_DRAFT` (`performance_api.py:4324-4326`). That happens before any write. The engineer's claim holds.

   **There is no Desk route either (P).**
   - `has_appraisal_permission` returns False when the user is the subject (`alvoraa_goals/permissions.py:410-412`).
   - The Extension DocType gives no permission to the Employee role. Its JSON lists System Manager, HR Manager and HR User only.

2. **The right record, and no skip (P).**
   - The Extension is named `field:appraisal`, which is unique, so reading by the Appraisal's name is correct. The three checks read it this way, as do `_review_status` and its existing neighbours.
   - When no Extension exists, the stage counts as "Not Started", which is allowed. That is correct, because a review cannot be sent without one: `submit_employee_review` creates the record before it moves the stage.
   - `review_status` only allows the six known stages, so no stray value can slip past the check.
   - HR and manager paths: the new checks only apply to the subject, either through the owner checks or through `ap.employee == me`. HR Desk edits of an Appraisal are untouched.
   - Administrator: these endpoints call `_require_employee`, which is unchanged by this diff. The Administrator path through `has_appraisal_permission` is also unchanged (P).
3. **Does `can_self_assess` match the server rule?** Yes, inside `get_appraisal_data`. No, for the payload the button really reads. See m1.
4. **Can the tests fail?**
   - `test_alv610_reflections_lock`: the three refusal tests use `assertRaises(frappe.ValidationError)`, and they check the stored value afterwards. `frappe.PermissionError` is not a `ValidationError`, so a failing owner check would not pass the test by mistake [I, from Frappe's exception tree; N this session]. The engineer reports a break test: with the checks removed, those three failed with "not raised". I did not repeat it (N). The two "must still work" tests guard against locking too much. They pass with or without the fix, which is right for them.
   - The ALV-601 test **can fail (P)**. I ran its regex on an in-memory copy with the old value restored, and it reported `[23801]`. On the real file it reports `[]`. Its blind spot: it only sees `bg` written before `color`. I checked the 6 maps in `portal.js` that put `color` first (lines 22363-22371). None has the same colour twice (P).
   - **Does `can_self_assess` need a test?** Not while it sits on a dead screen. Testing an unreachable flag would buy false confidence. If the user picks fix (a), add one assertion on `get_appraisal(ap)["can_self_assess"]` in Manager Review. `get_appraisal` needs no active cycle.
5. **DOM tests:** see Confidence.

## NFRs and the seven dimensions

| Dimension | Impact analysis said | Code as written |
|---|---|---|
| Performance | neutral | neutral (P). One single-value read per save, and one more in `get_appraisal_data`, which already does that same read. |
| Security | improves | improves (P). A server-side check on the stored stage. Nothing the client sends is trusted. |
| Reliability | neutral | neutral (P). Each refusal comes before any write. `save_forward_planning` now refuses before it creates a record. |
| Scalability | neutral | neutral (P). No loops. |
| Maintainability | neutral | neutral (P). Three inline copies of a one-line check, which matches the existing style. One new import of `alvoraa_goals.review_items`, an app `performance_api` already imports. |
| Data integrity | improves | improves (P). What the manager reads can no longer change under them. |
| Compliance / privacy | improves (I) | improves (I). No personal data is added to any message or log. The refusal text names no one. |

## Compliance
**Partly unreviewable.** These are bug tickets with no functional spec, so there is no compliance-impact sub-analysis to check row by row. On what can be judged: the lock keeps the self-review as it was sent, which supports replaying a rating decision. A send-back stays the only way to reopen it, and it is recorded in `return_reason` (P). No retention, audit or AI element is in scope.

## What to delete
- If the user agrees under Q1: the `can_self_assess` line in `goals_api.py:1011`, because nothing breaks without it. Also the dead Appraisals panel in `portal.js` (about 20990-21400), on a backlog ticket and **not** in this slice.
- Nothing else. The diff is small and stays on its approved scope: 2 Python files, 1 JS value, 2 tests and 2 docs.

## What was done well
- The engineer found two more open paths (`save_reflections` and the employee branch of `save_forward_planning`) and fixed the same hole everywhere, instead of only the line the ticket named.
- In `save_forward_planning`, the refusal comes before `_get_or_create_extension`, so a refused call leaves nothing behind.
- The tests check that the stored value did not change, not only that an error was raised. They also include two "must still work" cases, so the lock cannot quietly grow too wide.
- The ALV-601 test checks the whole file for the pattern, not one line, and it reports line numbers.

## Questions

**Q1, must know, changes the fix:** is the "Self Assessment" card meant to be a live screen?
- My reading: the code is dead and no employee reaches it.
- If it is meant to be live, apply fix (a), then do a browser run.
- If it is dead, apply fix (b) and raise a ticket to remove the panel.
- Until you answer, I am treating it as P3.

## Confidence
- **Ran (P):**
  - `bench run-tests --module alvoraa_portal.tests.test_alv610_reflections_lock` on `e2e603.localhost`: **Ran 5 tests, OK**.
  - The ALV-601 regex break check.
  - The contrast arithmetic.
- **DOM tests:** see the line added at the end of this file.
- **Not checked (N):**
  - A fresh fetch of `origin/dev`.
  - The engineer's break test of the Python checks.
  - Any browser run.
  - The neighbour suite `test_review_outside_010d`. The engineer reports 28 of 28; I did not re-run it.

**Subtract pass.** I removed an early note about a millisecond race between reading the stage and writing. It is not a real failure in practice.

**DOM tests (P):** `node scripts/run_dom_tests.js` in this worktree, final line: `DOM tests: 49 run, 0 not run, 0 failed`. The ALV-601 source test ran with plain `python3 -m unittest`: 1 test, OK.
