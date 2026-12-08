# ALV-610 and ALV-601: impact analysis and strategy (no code written)

Worktree `.claude/worktrees/alv610-601`, branch `slice/alv610-601`, built on **55ed5ed7**.
`git fetch origin dev` FAILED (no route to github.com), so 55ed5ed7 is the local copy of origin/dev, not a fresh fetch. Re-fetch and read incoming diffs before the build.
Risk tier: **1** for ALV-610 (who may change what, personal review text). **3** for ALV-601 (one CSS colour).
Labels: P = proven (read the code or ran it this session), I = inferred, N = not checked.

## ALV-610: reflections must lock once the self-review is sent

### What "sent" and "sent back" mean (P)
The review stage is `review_status` on `Alvoraa Appraisal Extension`, named the same as the Appraisal. Sending moves it to Manager Review (`submit_employee_review`). A send-back (`return_for_revision`) sets it back to `Employee Review` and fills `return_reason`. So one rule covers both: **the employee may write only while the stage is in `SELF_REVIEW_DRAFT = ("Not Started", "Employee Review")`** (`review_items.py:826`; `_SELF_REVIEW_DRAFT` in `performance_api.py:3003`). A send-back therefore reopens the words with no extra code. A missing extension record counts as "Not Started" (same as `_review_status`).

### Every server path that writes the employee's own words (P, read each one)
| Endpoint | File:line | Checks stage? |
|---|---|---|
| `save_self_assessment` (writes `Appraisal.reflections`) | goals_api.py:1018 | **No.** Owner + docstatus only. This is ALV-610. |
| `save_reflections` (same field, same gap) | performance_api.py:942 | **No.** Same gap. Not called by any JS (grep), but still whitelisted. |
| `save_forward_planning`, employee branch (`next_period_goals_text`) | performance_api.py:3186 | **No** for the employee. Only the manager branch is stage-checked. Same bug class. |
| `save_self_review_narrative` | performance_api.py:3163 | Yes (Not Started / Employee Review) |
| `save_support_needed` | performance_api.py:3725 | Yes |
| `save_review_page` (wizard autosave) | performance_api.py:4461 | Yes ("Your review is no longer editable.") |
| `submit_employee_review` | performance_api.py:4580 | Yes (refuses a second send) |
| `save_review_item_rating`, `save_review_item_definition`, `remove_review_item`, `delete_review_item` | performance_api.py:4761 and after | Yes, through `_review_actor` and `_ITEM_STAGES["subject"]` |
| `set_review_selection` | performance_api.py:4403 | Not read in full. It calls `_selection_record` and `_refuse_items_changing_after_send_back`. **N** whether `_selection_record` checks the stage. |
| `save_kpi_self_review` | performance_api.py:694 | Retired, always refuses. |

So **three** unchecked paths, not one. Ticket names one; I recommend fixing all three (see decision 1).

### Smallest fix (P that the pieces exist; the change itself is I)
Add one stage check, inline, in each of the three functions, copying the shape of `save_review_page`:
- performance_api (two functions): `if _review_status(appraisal) not in _SELF_REVIEW_DRAFT: frappe.throw(...)`. Employee branch only in `save_forward_planning`.
- goals_api: read `review_status` of the extension with one `frappe.db.get_value(...) or "Not Started"` and compare with `review_items.SELF_REVIEW_DRAFT`. goals_api has no import of performance_api and performance_api none of goals_api (grep), so I do not add a shared helper (rung: new code, two or three plain lines each, no helper).
- Check goes before the write, after the owner check. It reads the live stage, not anything the client sends.
- Refusal wording (plain, says what and what next): "Your self-review has been sent to your manager, so you cannot change it now. If your manager sends it back to you, you can edit it again." Matches the existing `submit_employee_review` / `save_review_page` tone. I use `frappe.throw` like those neighbours, not `refuse()` (security log is never written today, ALV-391).
- Not used: `riCanRateAsManager`. grep found no such helper in Python (N for JS), and it is a manager helper anyway. "PRIV-2 style" here only means the stage tuple.

### Does the portal call these after sending? (P for what I read, N for the rest)
- `save_self_assessment`: only from a **manual "Save Self-Assessment" button** (portal.js:21391). Not autosave. The button shows when `ap.docstatus === 0` (goals page payload has no `can_self_assess`, so it falls back to docstatus). So in Manager Review the button still shows and a click would show the new refusal in the inline red box (`gp-perf-error`), not a toast. Harmless, but the button should ideally hide (decision 2).
- `save_self_review_narrative`, `save_support_needed`, `save_forward_planning`: one "Save Narrative" button chain (portal.js:25019). Narrative already refuses in Manager Review, so forward planning is never reached from the UI. No change in what the user sees.
- ALV-603 autosave calls `save_review_page` and `save_review_item_rating`. Both already refuse after sending and are not changed. The save line shows the server's words and does not retry (portal.js:25520). Whether the wizard goes read-only once sent: **N**.
- `save_reflections`: no JS caller (grep). So the new check adds no new error on any screen.

### Callers and personas (P, grep over .py/.js/.html, excluding node_modules and docs)
- `save_self_assessment`: 1 JS caller, 1 test (`tests/test_review_outside_010d.py:174,179`). That test uses a review in Employee Review, which stays allowed.
- `save_reflections`: 0 JS callers, 0 tests. `save_forward_planning`: 1 JS caller (portal.js:25030), tests not counted (N).
- Employee: loses the ability to edit after sending (the intent). Gets it back on send-back.
- Manager: reads text that can no longer change. HR/CXO: no change. HR Desk edits of the Appraisal form are untouched (the check is on the portal endpoints only).
- HRMS domain: appraisals only. No leave, attendance or payroll path.

### Seven NFR dimensions
| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | one extra single-value read per save (`save_forward_planning` and `save_reflections` already load the extension or doc). |
| Security | **improves** | closes a server hole: the manager's reading can no longer be changed under them. Check is server-side and uses the stored stage. |
| Reliability | neutral | a refusal before any write, nothing half-written. The write is unchanged. |
| Scalability | neutral | no loop, no new query shape. |
| Maintainability | neutral | the same stage tuple the other endpoints already use. Three copies of a one-line check; no helper until a fourth. |
| Data integrity | **improves** | what the manager and HR read now matches what was sent. |
| Compliance / privacy | **improves** (I) | review words are a record of a decision input; keeping them fixed after sending supports replay. No personal data added to logs or messages. |

### Tests to add (each fails on today's code; run on the bench, **N** run yet)
In `alvoraa_portal/alvoraa_portal/tests/`, reusing the `_review_of(subject, stage)` helper from `test_review_outside_010d.py`:
1. Owner calls `save_self_assessment` in Manager Review, then Employee Final Review, HR Review, Completed: each refused, stored `reflections` unchanged. Today: saves.
2. Same for `save_reflections`. Today: saves.
3. Owner calls `save_forward_planning` in Manager Review: refused, `next_period_goals_text` unchanged. Manager's own call in the same stage is not refused by the new check. Today: employee call saves.
4. After `return_for_revision` (stage back to Employee Review): `save_self_assessment` works again (guards against over-locking).
5. No extension record (Not Started): `save_self_assessment` works (the first save must not break).
Break-test plan: commit the fix, remove each check in turn, watch the matching test fail, restore.

### Size
2 source files, about 12 lines (3 checks plus wording), 1 new test file. No migration, no patch, no DocType, no `hooks.py`.

## ALV-601: "Feedback Ready" chip is invisible

- **Confirmed (P).** `pfTeamReviewCard`, `portal.js:23801` on this base: `"Employee Final Review": {bg:"var(--green-lt)", color:"var(--green-lt)", label:"Feedback Ready"}`. Text and background are the same colour. Fix: `color:"var(--green)"`. The sister map `pfTeamReviewStatusBadge` (line 23776) already uses `var(--green)` for the same status.
- **Other chips (P).** I scanned the whole of portal.js with a regex for any `bg:"X", color:"X"` pair with the same token. Exactly **one** hit: line 23801. The other five entries in that map differ (surface2/text3, primary-lt/primary, amber-lt/amber, primary-lt/primary, green-lt/green). A CSS-style `background:X; color:X` scan found none. Contrast of `--green` on `--green-lt` for real: **N** (not measured).
- **`check_design_system.py` (P).** It counts colours, radii and similar totals. It does not compare a chip's bg with its text colour, so it cannot catch this. On this base it already FAILS with "hrms-employee.html: 4 radii (limit 3)", which is a separate, existing failure and not mine to fix.
- Personas: manager only (team review card). Seven NFR dimensions: all neutral, except Accessibility, which improves (text becomes readable; it was not even colour-dependent before, it was absent).
- **Test (fails today):** a source test that reads portal.js and fails if any `bg:"var(--x)", color:"var(--x)"` pair exists. It reports line 23801 today. Break-test by restoring the bad value.
- Size: 1 line in portal.js, 1 small test.

## Decisions for you
1. **Fix all three paths, or only the one in the ticket?** I recommend all three (`save_self_assessment`, `save_reflections`, employee `save_forward_planning`). They are the same hole; leaving two open means ALV-610 is not really closed. Cost: about 6 more lines.
2. **Hide the Save Self-Assessment button after sending?** Without it the button stays and shows a clear refusal on click. Hiding needs the goals page payload to return `can_self_assess` (about 2 more server lines plus no JS change, since the JS already reads that field). I recommend yes, but it is optional.
3. **Release together or apart?** The two are unrelated. They can go as two commits in one push to dev. Dev CI is red from slice 100; I have not touched that.
