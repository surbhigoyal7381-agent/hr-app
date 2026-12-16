---
slice: 181-deduction-limit
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-16
status: draft
inputs: [01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md]
---
# 181 Deduction limit: UX design (ALV-704)

**Mode:** design. **Tier:** 1 (pay). **Persona served:** HR Manager, on Frappe Desk, laptop. **Left out on purpose:** employee, line manager, CXO, frontline. They see nothing new (brief §5, one-way rule).
**Prototype v1** (clickable, made-up names, every figure tagged Sample): `docs/slices/181-deduction-limit/prototype-v1/index.html`, copy at `/Users/mac/hrlocal-data/prototypes/181-deduction-limit/prototype-v1.html`. **Not published: I have no Artifact tool in this run. The lead session publishes it.**
**Evidence:** I read the three briefs and the learnings file. **I did not open the running Desk or take screenshots.** The "today" facts (no Salary Slip script, one Payroll Entry script) are from `01a` §2, read from code, not re-checked here. The prototype draws Desk's look; it is not Desk. Rung: **already there**. The banner uses Frappe's own form headline alert, the note uses the existing slip note, the field help is the standard field description. No new component.

## The three biggest design decisions
1. **A banner on the slip, a note in the timeline, and nothing else.** The banner is the live view, worked out from the slip each time. The note is the record, written once when the state changes. No acknowledgement, no popup, no stored flag.
2. **Amber, with the word "Over limit" and the slip's own gross in the sentence.** Never red alone, never "blocked". The last line is always "You can still submit this slip." Submit stays a normal button.
3. **The Payroll Entry says one line, then names.** Count first, up to 10 names that open the slip, then "and N more". When none are over it still says so, and when the limit is off it says that instead, so "no warning" is never mistaken for "all clear".

## Screens and exact words (English; Hindi not drafted, HR-only Desk, brief §10)
**1. Company form.** Beside "Advance limit (% of monthly pay)", new field **"Recovery limit (% of gross pay)"**, placeholder 50.
- Help under Advance limit (existing field, only a sentence added): "Caps the size of ONE advance request. It does not look at what is already being recovered."
- Help under Recovery limit: "Caps the TOTAL taken back each month on one Salary Slip: Loan EMI + Advance Recovery + Loss Recovery. HR is warned when it goes over; the slip is not stopped. Empty means 50. 0 turns the warning off."
- A live line below it: empty "Empty: the limit is 50%." · 60 "The limit is 60%." · 0 "0: the warning is off for this company." · bad value "Enter a number from 0 to 100, or leave empty for 50."
- Save toast: "Saved. The new limit shows the next time HR opens a slip or a payroll run." [new words, agreed by Surbhi, 16 Dec 2026]

**2. Salary Slip.** Amber banner under the title, one block:
- Tag: **Over limit**
- Line: "Loan and advance recovery is ₹22,000, which is 55% of gross pay ₹40,000 on this slip. The company limit is 50%."
- Parts, one line: "Loan EMI ₹12,000 · Advance Recovery ₹6,000 · Loss Recovery ₹4,000 · Total ₹22,000"
- Last line: "You can still submit this slip."
- Status chip: "Draft · Over limit".
- Timeline note (written once, when the slip first goes over): same sentence as the banner.
- **Within limit, after HR lowers an amount and saves:** banner gone. One new timeline note: "Within the limit now. Loan and advance recovery is ₹18,000, which is 45% of gross pay ₹40,000. The company limit is 50%." The earlier note stays.
- **Limit off (0):** nothing shown, no note. **Gross 0 or less:** nothing shown, no note, no error.
- Percentage: whole number when whole, else one decimal (44.9%, never rounded up to 45 or 50 where that would hide or invent an "over"). Over means strictly more than the limit; exactly 50% is within.
- Submitted slip: banner stays, without the last line. [ASSUMPTION, see ⚠ 3.]

**3. Payroll Entry.** One amber line, then names.
- "**3 of 40 slips are over the recovery limit**" then "Meera Nair, Arjun Rao, Kavita Iyer". Past 10: "…Omar Farooq and 4 more". Each name opens that slip.
- None over: "0 of 40 slips are over the recovery limit." Limit off: "The recovery limit is off for this company, so slips are not checked."

## States and flows (every state drawn in the prototype)
| Screen | Over | Within | Limit off | Gross 0 | Empty setting |
|---|---|---|---|---|---|
| Company | n/a | n/a | "0" line | n/a | "Empty: 50%" line |
| Slip | banner + note | note only | nothing | nothing | reads as 50 |
| Payroll Entry | count + names | "0 of 40…" | "limit is off" line | slips skipped (⚠ 2) | reads as 50 |
Loading, error and no-permission are Desk's own. Nothing new is drawn. If the check itself fails, the slip saves and shows nothing (brief §13). That is a silent miss, so the engineer logs the slip name only.

## Findings
| ID | Impact | Kind | Size | Evidence |
|---|---|---|---|---|
| S1 | High | New | S | Slip has no warning today (`01a` §2, from code) |
| S2 | Medium | New | S | Over-limit state needs a record that survives the banner |
| PE1 | High | New | S | HR will not open 40 slips; the count is the only way it is seen |
| C1 | Medium | Improve | S | Two limits with near-identical labels will be confused (`07` OPS-1) |
| K1 | n/a | **Keep** | | Slip still submits; Frappe's own alert component; right-aligned compact buttons (learnings P9) |

## Four-test check (learnings P9)
Space: banner is 3 lines, parts on one line. Sleek: one amber block, no icons, no card stack. Saves time: names open the slip from the entry; nothing to acknowledge. Facts to decide: gross, the three parts, total, %, limit. Submit and Print stay right-aligned in the page head.

## Accessibility and privacy
- Amber is never alone: the word "Over limit" and the numbers carry the meaning. Text on amber #3d2a00 on #fff6e5 is far above 4.5:1 (my reading, not measured with a tool). Banner has `role="status"`. Names are real links; the field has a visible label.
- HR-only: the banner and note use pay figures, so who may read the slip Comment matters (⚠ 1). Employee, manager and the payslip print show nothing. Names on the Payroll Entry appear only to those who can already open that Payroll Entry. No amounts in error logs.

## ⚠ DECISION
- **⚠ 1 (owner: engineer, brief Q3).** Can an employee or the payslip print read a slip Comment? If yes, drop the timeline note and keep the banner only. Blocks the note, not the banner.
- **⚠ 2 (owner: Surbhi).** Slips skipped for gross 0 are silent on the Payroll Entry. Recommend: leave silent, as the brief says "skip". Alternative: add "2 slips had no gross pay and were not checked". I did not add it (not asked).
- **⚠ 3 (owner: Surbhi).** Banner on a submitted slip: recommend keep, without "You can still submit". The brief covers draft only. Recommend yes, since the note has already gone.
- **⚠ COMPLIANCE (brief Q5, open).** The banner must never say "compliant" or "lawful". Counsel's answer on warn-only and on "wages" blocks only that claim.

## Not in this slice
CXO count, employee wording, Hindi, a stored acknowledgement, a warning before slips are made, listing skipped slips.

## Usability test plan
Impact is High but the screens are standard Desk. Run with Grace payroll when Q6 is answered: 3 people, tasks: (1) find the over-limit slips from the Payroll Entry, (2) say what the banner asks them to do, (3) lower an amount and confirm it cleared. Success: all three finish without help and nobody says the slip was blocked. Change the design if anyone reads the amber as a stop.

## Subtract pass
Removed: a dark theme and device switch in the prototype, an icon on the banner, a "view all over-limit slips" button, an acknowledge button. Kept: three screens and their states.

## For the analyst: turn into acceptance criteria
1. Field label, placeholder, help text and live line exactly as above; Advance limit gets its added sentence.
2. Empty reads as 50; 0 is off; values above 100 or below 0 are refused with the live-line message.
3. Over means total strictly greater than limit% of the slip's own gross; gross ≤ 0 shows nothing and does not raise.
4. Banner words and parts as above, only on HR's view of the slip; Submit is never disabled.
5. Note written once on entering over, once on returning within; none on repeat saves.
6. Payroll Entry line for each of the four cases; up to 10 names, then "and N more"; names open slips.
7. No banner, note or count for employee, manager or the payslip print.
8. The words "blocked", "refused", "violation", "compliant", "lawful" appear nowhere.

## Open questions
⚠ 1 (engineer), ⚠ 2 and ⚠ 3 (Surbhi), brief Q5 (counsel via Surbhi), Q6 (Grace).

## Assumptions
- [ASSUMPTION] Frappe's form headline alert can carry this text and the names list; I did not test it.
- [ASSUMPTION] The Payroll Entry line can be drawn after slips exist (`07` §1 item 6 says how Payroll Entry exposes slips is not checked).
- [ASSUMPTION] The same 10-name limit is fine for the Payroll Entry on a phone; HR does this on a laptop.

## Handoff note
The prototype draws Desk's look, not Desk's code. Build from the words above, and tell Surbhi of any difference (parity rule). Watch three things: the percentage must be worked out from the slip each time, the note must not repeat on re-save, and the Payroll Entry count needs a query over its slips, once, not per slip.

## Design check decisions (16 Dec 2026)
Surbhi: "go with this design, use your recommendations". Recorded as:
- prototype-v1 is the agreed design.
- Slips skipped because gross is 0 stay silent on the Payroll Entry line.
- Submitted slips keep the banner, without the "You can still submit this slip" line.
- Whether an employee (or the payslip print) can read a Salary Slip Comment is tested on the local bench at impact analysis. If yes, the note is dropped and the banner stays.

## Final-review decisions (16 Dec 2026)
Her answer: "Go", to "make the 0 of 40 line neutral, and accept the four prototype differences".
- The "0 of N slips are over the recovery limit." line on the payroll run is **blue (neutral), not green**. Green can read as "all clear, lawful", but only 3 of the wage law's deduction heads are counted.
- Accepted differences from prototype-v1: the "limit is off" line is white (Frappe has no grey); the slip banner uses Frappe's standard headline block with a bold "Over limit"; the "Limit saved" toast shows only when the value changes; there is no "Submitted" toast.
