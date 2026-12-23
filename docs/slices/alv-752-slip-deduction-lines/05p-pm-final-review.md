# ALV-752 - PM final review (22 Dec 2026)

Slip shows Basic for the whole month, each pay loss as its own line, behind an off-by-default tick. Report gains the double-deduction columns.
I read: impact analysis, notes rounds 1-4, test report (3 rounds), review and security review (with re-reviews), DevOps inputs, `screens/`. I did not open a browser, run a test or read DTC's real data. There is no brief or spec; I judge against her words on the ticket. I am not a lawyer.

**Bad news first.**
1. With the tick OFF, the slip still shows no itemised losses. Her main ask ("shown in the Salary slip under other deductions") is met only once the tick is ON, and the tick-on case has had no counsel answer, no read of DTC's salary structure, no real-screen look.
2. "Held Days (Not Paid Yet)" promises a payment nothing delivers. The slip note says a day approved after the slip is final "is paid by hand today: nothing adds it to a later slip" (`screens/desk_slip_tick_on.txt`). The employee sees "Not Paid Yet"; the code never pays it later. (proven: screen text)
3. Weekend and special-day doubling is already live in Basic on DTC. With the tick off, an employee's Basic is lower with no named line. This is her decision; I note it only because it explains the first item.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| DTC employee | See each loss by name, Net unchanged | **Met with tick on** (sample slip), **not met with tick off** (by design) | `screens/desk_slip_tick_on.txt`: Basic 31,000, five deduction lines, Net 24,800 = tick off Net |
| DTC employee | Understand a line when they tap "Why?" | **Not met** | One shared sentence "Worked out from your attendance this month" for every line (`pay_api.py` returns only `from_attendance`). Notes round 4, item 6: not done, awaiting her word |
| DTC employee | Header makes sense | **Partly met** | "Payment Days 24 / Paid days 24" sits beside whole Basic 31,000 (test report round 3, item 6). Nothing explains it |
| DTC HR (payroll) | Itemised lines to answer a pay query | **Met** (tick on) | 9 lines from one summary; report columns equal slip lines; Net agrees; 1-paisa gap on Absence (3,100.00 report, 3,099.99 slip) fixed in round 4 |
| DTC HR | Safe: nobody overpaid, wrong setup visible | **Met** | Net guard, fallback with a note, submit refusals; tester's 12 breakers all refused or right; tick-off = base on 28 of 28 slips |
| DTC HR | Knows what to do before switching on | **Partly met** | Switch-on steps S1-S6 exist in `07-devops-inputs.md`. Nobody has told HR the tick, the notes, or the weekly-day-off interaction (known, not re-raised) |
| Owner / CXO | Net unchanged, double-deduction column, report shows deductions properly | **Met** | Report "Double deduction" columns filled with tick on or off; line columns blank unless one whole month |
| Owner / CXO | Gross on slips, year-to-date and PF/tax bases stay sensible | **Partly met** | Gross is now bigger by design; Net is guarded, Gross/tax base are not. DTC structure unread (D2 class falls back safely, with a note, so the feature may simply not show) |
| Grace (later) | Same lines when its rules go live | **Met in code, untested** | Keyed on `rule_set_for(company)`, no company name. Tested on one other rule-set company only. Basic found "by amount" - Grace's structure may show nothing (review m4) |
| Other tenants | Untouched | **Met** | Plain-company slips equal base (tester); no new endpoint; `ignore_permissions` count unchanged. Nine empty components appear on every tenant (harmless) |

## 2. Her words and decisions

| Her words | Followed? |
|---|---|
| Approved leave on a special day not doubled | Yes (`test_an_approved_leave_on_a_special_day_adds_nothing`) |
| Double every weekend from 1 Nov | Yes, already live; unchanged here |
| Column of double deductions in the salary report | Yes |
| Report shows deductions properly | Yes for whole months; blank for part-months (said on the footer) |
| Deductions itemised on the slip after waive-offs (option B) | Yes with tick on. Not under a heading "Other deductions": each is its own row (print-format job, never asked again) |
| 1 Absence as a line / 2 Held days / 3 Days Not On Payroll / 4 credit as earning / 5 Net to the paisa / 6 Grace later | Yes. 4 renamed "Leave Credit Pay" on her 22 Dec "yes". 5 holds on 13 of 13 shapes; where it cannot, the slip keeps old pricing with a note |
| 7 Two-month lump line | Dropped on her "Yes", 22 Dec. Two-month and part-month slips price as today with no lines |
| 8 Counsel before DTC switch-on | **Not yet done.** Counsel's C1-C5 questions are still open (double deduction as a fine, 50% cap, held days, retention, label) |
| Tick off by default; 50% warning measured against pay earned | Yes (tested: same verdict on and off) |

Differences she may not know: (a) a slip that cannot show lines falls back to old pricing and refuses nothing, with a note HR must read; no alert fires. (b) The "Held" note keeps the "neither paid nor deducted" wording while the line reads as a deduction. (c) One tester test (`..._qa_round3`) still asserts the old behaviour for a draft submitted after the tick goes off; the engineer says it must change, and it is not his file.

## 3. Scenarios nothing covers

**Cross-functional impact**
- HR ticks ON mid-month with drafts open: old drafts stay old-priced until saved; a submit of an untouched old draft is fine; a mix of old and new slips in one payroll run, and one month's report next to a different month's slip. Effect: confusion, not money. Size: medium. Recommend: tell HR to switch only between payroll cycles, and re-save drafts. Inferred.
- Ledger: DTC has no accounts on any component, and Payroll Entry rolls the whole run back without them (review M1, proven in hrms code, not run). Only bites when DTC starts posting. Log a ticket. Proven.
- Tax history: full Basic counts as taxable in later months for tenants with slabs (M3). DTC shows Income Tax 0. Accept for DTC; blocks Grace if she has taxable staff.
- Mid-flow org change: a leaver or transfer mid-month is priced by "Days Not On Payroll"; a final-and-full slip and a late waive-off after submit were not tested as employees would see them. Inferred.
- Rollback after slips exist doubles draft pricing (DevOps item 5, inferred). Do the tester's OPS-2 run before main.

**Persona usage bias**
- The employee uses the portal on a phone, Hindi-first at DTC. They read "Double Deduction", "Held Days (Not Paid Yet)", "Late Window Deduction", "Days Not On Payroll" in English only. Nothing translated or explained (Why? is one sentence). Proven: screens; Hindi-first is inferred from past notes.
- HR works in bulk, 534 slips. Submit costs about 1.4x the time with the tick on (30 slips, one by one); a real Payroll Entry run and the 534-slip run were not timed.
- Nobody ever saw the real Desk form, portal payslip or report in a browser. Only print is real. Fix before switch-on: one browser pass with a sample slip.

**Persona psychology**
- First read of "Double Deduction 1,550": feels like a fine. A bare amount with no day named. Counsel C1 is exactly this. Size: high at DTC (weekend doubling is already unpopular by nature). Recommend: do not switch the tick on until counsel and the wording answer it. Inferred.
- "Held Days (Not Paid Yet) 2,066.67" in the deductions list reads as money taken. The wording promises it comes back; the product only pays it "by hand". Employee will ask HR where it is. Recommend: either name a real route to pay it, or rename to something that makes no promise. Ask her.
- Comparing last month's slip with this one: Basic jumps from 24,800 to 31,000, Gross jumps, Net is equal. The employee asks "did I get a raise?", then "why is my deduction column full?" Mostly harmless; a person on a bad month may feel blamed by a list of five red lines. The header "Paid days 24" beside whole Basic adds to it. Recommend: a one-line note on the portal slip ("Basic is shown for the full month; each loss below is taken off it. Take-home is the same.").
- "Days Not On Payroll" for a joiner from the 25th shows ~80% of Basic "deducted" for days they were not employed. Not rendered by anyone. Feels wrong to a new joiner, on their first slip.
- Gaming: a manager who knows the lines are visible may fight waive-offs harder; an employee may ask for more waive-offs. No test; accept and watch the waive-off numbers.

## 4. Verdict

**(a) Push to dev with the tick off: ready with listed gaps.** Off equals base on 28 of 28 slips, no new endpoint, Net guarded, CI green on a separate branch except one test that also fails on dev from another session. Gaps: rebase and read the 22+ incoming diffs; the order-dependent test in the tester's round-3 file; DevOps items OPS-2 and OPS-3 are for before main, not dev.

**(b) Switch the tick on at DTC: not ready.** Reasons: counsel (C1-C5) unanswered, DTC's salary structure and ledger accounts unread, no look at real screens, the "Why?" wording and the Held promise unresolved, no rehearsal on a copy of DTC data.

## Questions for her (yes / no)

1. May I push to dev with the tick off, now? **Recommend yes.**
2. Rename "Held Days (Not Paid Yet)" so it promises nothing, until a real way to pay it exists? **Recommend yes.**
3. Add per-line "Why?" wording and the one-line "Basic is shown for the full month" note on the portal slip before the tick is switched on at DTC? **Recommend yes.**

## Open questions
- Counsel's answers C1-C5 - owner: her; blocks the tick at DTC.
- DTC salary structure and component accounts read - owner: her with payroll adviser; blocks the tick.
- Who tells DTC HR how to switch on - owner: her; blocks the tick.

## Assumptions
- `[ASSUMPTION]` DTC employees mostly read the portal on a phone in English or Hindi; no survey.
- `[ASSUMPTION]` The sample slip in `screens/` is representative of a real month.
- `[ASSUMPTION]` Tick-off behaviour equals today for DTC because tester's 28-slip compare is on the same base the owner approved.

## Subtract pass
Removed from this draft: a persona table for "Location Manager" (no change for them) and a long list of tester-only details. Nothing else could go.
