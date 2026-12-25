---
slice: 210-proof-backed-regularisation-earns-marks
artifact: 00-impact-analysis
ticket: ALV-823
author: hrms-fullstack-engineer
date: 2026-12-25
status: waiting for the owner's approval. No code written.
tier: 1 (changes pay)
---

# Impact analysis: a corrected time is judged like a scanned one

Read on `origin/dev` `410be5ea`, worktree `.claude/worktrees/210-...`. Paths are under
`alvoraa_portal/alvoraa_portal/`. **proven** = read in the code. Nothing was run.

## Recommendation

**One tick on the Payroll Rule Set, off by default.** Not on Company.

Meena forgets to scan out, types 19:55, Anil approves.

1. Tick off: as today. No green, no overtime.
2. Tick on: the engine treats 19:55 like a scan. Night green, and overtime if she is eligible.

## Rule Set or Company?

| | Rule Set (recommended) | Company (design) | No setting |
|---|---|---|---|
| Code | 1 field, 1 line in `prepare`, pass it to `evaluate_day`, 2 lines there | also: Custom Field, `COMPANY_SETTINGS` guard, a Company read in `prepare` | delete the typed guards |
| Who can tick | System Manager. HR Manager can only read (app default; live sites not checked) | HR Manager of the company, or System Manager | nobody |
| Build and tests (estimate) | about 45 min | about 60-75 min | about 30 min |
| Who changes | only companies that tick | only companies that tick | **every company with a rule set on** |

- **The design is wrong on placement.** The other green and overtime rules are on the Rule Set,
  and there is one Rule Set per company (`autoname: field:company`, proven). So "the company
  chooses" still holds. "Held Days" is about missing scans, not pay rules.
- The one real point for Company: an HR Manager can tick it without a System Manager.
- **No setting** is least work but least safe. It changes pay for companies that never asked, and
  reverses the 25 November rule for all. Not recommended.

Cost ladder: rungs 1-3 rejected (no existing setting does this; a field alone does nothing).
Rung 4: one field on an existing DocType plus a few lines. No new DocType, screen or endpoint.

The tick does one job: when on, the typed flags are cleared before the greens and overtime blocks.
Plus the design's one reason line, "... was entered by a person. It counts like a punch."

## Things she must know

1. **A hidden safety assumption breaks** (proven, `payroll_rules_apply.py` about 886-906). The
   "Confirmed Out Time" on an Attendance record is pushed to the next day in two odd cases. The
   comment says this is safe only because such a time can never pay. With the tick it can:
   - day shift, confirmed `00:00` reads as midnight and can pay night green and overtime;
   - night shift, a confirmed time mistyped just before the shift start reads as about 12 hours
     late and can pay.
   This time is typed in Desk by whoever may edit Attendance. No approval and no proof.
   **Recommended:** the tick covers correction requests (the two punch flags) only; the Desk
   "Confirmed Out Time" stays as today. The brief and design say confirmations count too, so
   this needs her yes. Correction requests are safe here: a time outside the shift's punch window
   is refused (proven, `punch_fix.apply`).
2. **Old months move on screen at once.** `month_summary` judges live (proven). The salary report,
   Daily Attendance Workings and any new or draft slip for a past month show the new greens and
   overtime as soon as the box is ticked. Submitted slips keep their figures (inferred). Stored
   chips on the portal stay old until the day is re-judged, so the two can disagree.
3. **Today's case is not fixed by the tick alone.** That day must be re-judged (reprocess). A
   reprocess over a range can raise other people's days too. Preview first.
4. **More than missing punches.** Any approved request that adds times (for example Work From
   Home or On Duty with both times) will earn too. This matches her "no scan at all" answer.
5. **Release.** New field, so the deploy needs `bench migrate`. Tier 1 needs an independent
   review and a separate security check, then her word for dev and again for main. Built tonight:
   yes. Safely on production tonight: unlikely (my judgement; CI time not checked).

## Reach

`judge` (the one place that reads the typed flags) is called by (proven, grep):

| Caller | Effect when ticked |
|---|---|
| `payroll_rules_apply.on_attendance_submit`, `evaluate_attendance` (used by `punch_fix`) | stored greens, overtime, reason |
| `payroll_slip.month_summary` | salary slip, grooming check before submit |
| Salary Components and Workings report, `leave_rules` (both use `month_summary`) | new figures |
| Daily Attendance Workings report | new figures and reasons |
| `payroll_reprocess` (preview and run) | new figures |
| Attendance Waiver (3 calls) | reds and quarters only: no change |
| `alv291_attendance_fix` | reds only: no change |

`evaluate_day` has one production caller, `judge`. Screens that only read the stored result
(portal month chips and totals, Attendance form) need no edit. Approver card: no change.
"Why this day": out of scope, own ticket.

- **Personas:** Employee can gain. HR or System Manager ticks one box. An approver's yes can now
  create green and overtime pay. CXO: cost can rise, amount not measured.
- **HRMS domain:** attendance and payroll. No change to leave balances, appraisals or org.
- **Other apps:** no edit to `alvoraa_goals`, `alvox_compensation`, `hrms`, `erpnext` (inferred;
  the caller grep was inside `alvoraa_portal` only).

## Seven non-functional dimensions (recommended tick)

| Dimension | Verdict |
|---|---|
| Performance | neutral: no new query, the Rule Set is already loaded |
| Security | degrades slightly: a typed time can now create pay; off by default |
| Reliability | neutral with item 1 as recommended; degrades without it |
| Scalability | neutral |
| Maintainability | neutral: one field, one rule |
| Data integrity | degrades slightly: live reports and stored chips can differ for old days |
| Compliance / privacy | neutral on personal data; the Rule Set keeps change history |

## Tests

- **Break:** none expected with the tick off by default (not run).
- With **no setting** these would break: `test_typed_punch_pay_alv492.py` (the "typed earns
  nothing" tests and the held-day one), `test_overtime_091.py`
  `test_a_time_a_person_typed_pays_no_night_green_either`, `test_overtime_settings_094.py`
  about line 216.
- **New**, in the ALV-492 file: tick on, typed out earns night green and overtime; typed in earns
  morning green; a not-eligible person earns nothing and the reason says so; tick off unchanged
  (old tests); confirmed Desk time still earns nothing; one test through `judge` with a ticked
  Rule Set and a marked punch. Each break-tested.

## Parallel-work check

- Files: `payroll_rules.py`, `payroll_rules_apply.py`, the Rule Set JSON, one test file, this folder.
- No uncommitted change to the code files in the shared checkout. Older work-board rows list
  `payroll_rules.py` (094, ALV-326, ALV-516); whether all are shipped is not checked. Old branch
  `slice/194-absent-without-leave-tile` has one commit in these paths not in `origin/dev` by hash.
- Brief and design are still untracked files in the shared checkout. Rebase before commit;
  ALV-782 is the newest work on `origin/dev`.

## Questions for Surbhi

1. Rule Set (recommended) or Company?
2. Desk "Confirmed Out Time": leave as today (recommended), or make it count too? If it counts,
   the two midnight cases need a guard first.
