---
slice: 194-absent-without-leave-tile
artifact: 01d-mark-left-addendum
author: hrms-product-manager
date: 2026-12-21
status: draft, waiting for Surbhi
risk tier: 1 (it ends someone's employment record, and it touches pay, login and punches)
---

# 01d · Addendum: "mark left" from the absent tile

Her words (21 Dec 2026): *"give an option to the HR and the manager to mark left on this section itself."*

**Bad news first.**
1. **A manager cannot set Left today, on purpose.** Only HR roles may change another person's Employee record (`employee_field_rights.py:122` `LEVEL_2_WRITERS`; `:403-432` refuses a manager's change, ALV-266). Doing it literally (option 1) means undoing that rule for managers.
2. **The manager half is already built, and it goes through HR.** Slice 089 ships "Report that {name} left": the manager sends a date, HR confirms (`leaver_report.py:108-187`). So the literal words and the existing product disagree.
3. **That existing report refuses a last working day older than 31 days** (`leaver_report.py:32, 142-145`). On the DTC copy, 26 listed people have no punch in 50 days. A manager could not report most of them with the real date.
4. I had no shell and did not run the behind-count. The worktree is cut from `origin/dev` 8d4f780c. ERPNext's `employee.py` is not in this worktree: **not checked**. Labels: **proven** (read here), **inferred**, **not checked**.

## 1. What already exists (counted)

| Surface | What it does | Evidence |
|---|---|---|
| Manager "Report left" on a direct report's Scorecard | Asks for a last working day, makes one ToDo per HR confirmer, changes nothing else | `portal.js:17603-17799`; `leaver_report.py:108-187` (proven) |
| Who gets it | Holders of role `alvoraa_leaver_confirm_role` (default HR Manager) in the person's company, minus reporter and person | `settings.py:115`; `leaver_report.py:190-203` (proven) |
| The last working day | Stored as the ToDo's own date. **HR types its own relieving date on save; the ToDo date is not copied** | `leaver_report.py:178`, `:327` (proven) |
| HR confirms | By saving the Employee as Left in Desk. The save closes the open reports and tells each reporter "Confirmed: X left on {date}" | `hooks.py:424`; `leaver_report.py:308-329` (proven) |
| Report is not a fact | Nothing writes `status` or `relieving_date` from the manager's press | `leaver_report.py:1-5` (proven) |
| One report per manager, one open report per person; the reporter cannot edit or delete it | Stops double taps and gaming | `leaver_report.py:155-162, 237-261` (proven) |
| The person sees "Your manager reported your last working day is..., not confirmed. Speak to HR." | Fairness line | `portal.js:17714-17719` (proven) |
| Who may write `status` and `relieving_date` | HR User, HR Manager, System Manager, Administrator. Both fields are level-2 locked | `employee_field_rights.py:52-63, 122` (proven) |
| On becoming Left | Field phones stop and their codes retire (`field_checkin.py:1239-1262`); leaver reports close (`leaver_report.py:308`); loan approver rows follow (`advance_access`); the punch endpoint refuses non-Active (`field_checkin` docstring) | proven for these four |
| Pay | Salary slip is dated at the relieving date if earlier (`payroll_slip.py:278-284`). The Salary Components report lists a leaver **only with a relieving date** (`test_leavers_alv520.py:1-9`). A Left person with no date is a Data-to-review finding (`data_review.py:396-405`) | proven |
| Retention clocks | Employee document retention counts from `relieving_date` (`employee_document_retention.py:95,117,217`) | proven; the clock cannot start without the date |
| Stock Frappe HR | `employee_separation`, `exit_interview`, `full_and_final_statement` DocTypes exist (`hrms/hrms/hr/doctype/...`). I did **not** open them or check any wiring. `alvoraa_portal` names them in 9 files, mostly loans (read none) | exists proven; wiring **not checked** |
| Login on Left | Corrected 23 Dec 2026: ERPNext switches the login off and signs the person out when the Employee is saved as Left with a linked login (employee.py:172-178, 300-309; user.py:379-380; seen in the browser test). The earlier line here said the opposite and was wrong. The tile still refuses a Left caller | **proven** (06-security-review.md section 4) |
| ERPNext rules on Left (relieving date required; refuse Left while people report to them) | I believe these exist | **not checked** (source absent) |
| Reports still pointing at a leaver | `manager_scope.py:187` comment only; nothing found that moves them | **not checked** beyond that |
| Unknown or retired biometric device ids after Left | Memory says unknown codes are skipped; effect of a Left person's id | **not checked** |

No portal screen sets Left for HR. HR does it in Desk (the "Open employees who left" link, `portal.js:18858`, proves Desk is the place).

## 2. The three options, honestly

| | 1 · Both set Left directly | 2 · HR direct; manager's press asks HR | 3 · Link to Employee form, HR only |
|---|---|---|---|
| Wrong press | Person is Left at once: phones blocked, reports closed. Undo: HR sets Active in Desk. Phones and device codes **do not come back by themselves** (inferred from the hook's own words) | HR wrong press: same. Manager wrong press: nothing changes; HR declines (closes the ToDo; the reporter is told, `:287-305`) | Same as HR in 2 |
| Last working day | Manager types it. Nobody checks it | Manager's date is advice. HR types the real relieving date | HR types it |
| Pay | A wrong date can stop pay or start a final-settlement trail | Only HR can move pay | Only HR |
| Login, punches | Same as Left | Same, after HR | Same |
| Reports pointing to the person | If a manager is marked Left, their team loses a manager at once | HR sees it on the Employee form | Same |
| Raiser cannot approve | **Fails.** The person who saw the gap also closes it | **Met.** Raiser asks, HR decides | Met |
| Permission surface | Lets managers write Employee. Reverses ALV-266. **Large** | Manager: none new. HR: one new write call | None new |
| Build | New write call, new refusals, tests of every ALV-266 path; Tier 1 | Manager: reuse the 089 call and sheet. HR: one small call. Medium | Small: one link. HR leaves the portal |
| Stored data | Writes Employee (the record of truth) | The manager press writes one ToDo per confirmer (already how 089 works). HR press writes Employee | None |

**Recommendation: option 2.** It differs from her literal words for the manager: **the manager's press asks HR, it does not set Left.** I recommend it for three reasons. A manager clearing their own list by "marking left" is the main way this tile will be gamed. A wrong Left stops pay and phones. And HR owns the date that pay and retention depend on.

If she wants option 1 for HR only, that is option 2. If she wants it for managers too, I would stop and ask counsel and the security engineer first.

## 3. The smallest version, and what is out

**In (one outcome: "this person has probably left, so close it properly").**
1. **Manager row:** a compact right-aligned "Left?" button that opens the **existing** 089 sheet. The last working day starts **blank** and is required. The sheet's 31-day limit stays for managers. After a press the row shows "You reported this on {date}. Waiting for HR." (existing one-query read `open_reports_by`, `:208-221`). **The row stays on the tile.** It never disappears because someone pressed.
2. **HR row:** a compact "Mark left" button opening one small sheet: the last working day (required, not before joining, not in the future), then **Mark left**. It does a normal Employee save (status Left, relieving date), so every existing hook runs and any open reports close. HR has no 31-day limit. If a manager has reported, the sheet says "Reported by {manager} on {date}, last day {date}".
3. Both buttons sit on the tile and in the "See all" sheet. They never show on the person's own line.

**Out, with reasons.**
- Bulk "mark all 26 as left": a wrong bulk press is the worst case. Not doing.
- Auto-Left after N days: automating a decision about a person's job. Not doing, ever.
- Moving reports, ending a leave balance, starting final settlement, disabling the login: each has its own owner. Later, if HR asks.
- A reason or free-text box: would store a judgement about a person. Not doing.
- Showing the manager's report on the HR tile for any person, not just their own: needs a decision, see Q3.

## 4. Persona scenarios

| Scenario | Persona | Effect, size | Verdict |
|---|---|---|---|
| **Cross-functional.** Marked Left but a salary slip is open for the month | HR | Slip stops at the relieving date; a wrong date moves pay. Large | In: HR types the date; sheet shows it back before saving |
| Leaver was someone's manager | Team | Reports still point to a Left person. Medium. **Not checked** what ERPNext does | Ask engineer to check; do not guess |
| Marked Left, then they turn up | HR | Undo in Desk. Phones and codes stay blocked. Medium | In: sheet warns "Phones stop working"; ticket for restore |
| Left with relieving date in the past | HR, payroll | Retention clock and Data-to-review change. Small | In |
| Person has an unknown device id, punches stop | HR | Looks like absence. Small | Out. Not checked |
| **Usage bias.** Manager of 23 on list A presses "Left?" for ten people | Manager | Ten ToDos to every HR Manager. Medium | Accept: one per person, existing rate limit of 10 (`leaver_report.py:109`) |
| HR with 26 names works in bulk, one sheet each | HR | Slow but safe | Accept; bulk is out |
| Phone only, Hindi-first, shared handset | Manager | Sheet fits 360 px; words need a native check | In; Hindi after native check |
| Manager reports a date older than 31 days | Manager | Refused; says "Ask HR" | In: the refusal is the product |
| **Psychology.** Manager "marks left" to clear their list | Manager | Row stays; HR sees who asked | In (row stays) |
| Employee fears "left" is a verdict | Absent employee | Existing line: "not confirmed... Speak to HR." Shown to them on My profile | In |
| HR feels blamed for a long pile of ToDos | HR | Bell count grows; tile says nothing about HR's speed | In: no ageing, no red |
| Wrongly treating absence as quitting | Employee | Possible unfair end of employment | **⚠ COMPLIANCE**, see Q4 |

## 5. Worked example (made-up people)

Ritu Sharma manages 18. Neha Joshi is HR Manager. Dev Menon has been marked absent since 3 Nov and has no punch since 30 Oct. On 21 Dec Dev is on Ritu's list A, and on Neha's.

1. Ritu rings Dev's family. They say he took another job. She taps **Left?** on Dev's row and enters **30 Oct**. The system refuses: more than 31 days ago. The message says "Ask HR". Ritu tells Neha.
2. Neha taps **Mark left** on Dev's row. The sheet shows "Dev Menon, last working day". She types 30 Oct, then **Mark left**.
3. Dev's record becomes Left, date 30 Oct. His name leaves both tiles. His phone stops. His pay is cut at 30 Oct.
4. Next, a different case: Ritu reports Kavita Rao for 18 Dec. Kavita stays on the tile with "You reported this on 21 Dec. Waiting for HR." Neha sees Kavita applied for leave that morning, so she declines. Ritu is told, "The report about Kavita was closed without being confirmed. Kavita stays on your team."

## 6. Plain-words flowchart

```mermaid
flowchart TD
  A[Someone is on the absent list and may have left] --> B{Who is pressing?}
  B -- Line manager --> C[Manager taps Left? and types the last working day]
  C --> D{Is that date within the last 31 days?}
  D -- No --> E[Refused. Message says Ask HR]
  D -- Yes --> F[A request goes to the HR people of that company. Nothing changes for the person]
  F --> G[The row stays on the list and says Waiting for HR]
  F --> H{HR decision}
  B -- HR --> I[HR taps Mark left and types the last working day]
  I --> J[HR sees any manager request and its date]
  J --> K{Save as left?}
  K -- Yes --> L[Person becomes Left with that date. Phones stop. Open requests close. Name leaves the list]
  K -- No --> M[Nothing changes]
  H -- Confirm --> I
  H -- Decline --> N[Request closes. The manager is told. The person stays]
  L --> O{Was it wrong?}
  O -- Yes --> P[HR sets the person back to Active in the employee record. Phones stay blocked until HR restores them]
```

## 7. In slice 194, or its own slice straight after?

**Its own slice, straight after (call it 194b).** Reasons:
- 194 is read-only and stores nothing. That promise is in its approved brief and security file, and its review was scoped on it. This adds a write on the Employee record (Tier 1: pay, login, deletion clocks).
- 194 cannot go to `main` until counsel answers Q-C1 (strategy decision D-3). A write path would tie "mark left" to that wait.
- The 089 sheet and call mean 194b is small. Doing it right after costs little.
- The engineer is mid-build in this worktree. Adding a write now invites a half-reviewed Tier 1 change.

If she wants it inside 194, I would add it only as the manager half (no new call), and put HR's half in 194b.

## 8. Questions for her (at most four)

| # | Question | My recommendation | Blocks |
|---|---|---|---|
| Q1, Q2 | **Closed 21 Dec 2026** (see "Her decisions"): the manager's press goes to HR to confirm; HR marks left directly | | |
| Q3 | Should HR's tile show "Reported left by Ritu on 18 Dec" on a row? | Yes, for HR only. It saves a second look in Desk | HR row wording |
| Q4 | May a long absence lead to Left without any step first (call, letter, notice)? | **Not mine to decide.** Ask counsel before 194b ships; put the answer in the HR sheet's words | Switch-on |
| Q5 | **Closed 21 Dec 2026:** the previous month's pay (November) is held | | |
| Q7 | If November's slip is **already submitted** when HR presses Hold pay, what should the button do? | Refuse with a plain line: "November's slip is already submitted. Ask payroll to stop the payment first." Do not cancel slips from the tile | Hold sheet, section 11 |
| Q6 | The 1st to 7th rule: a day counts as missed only if there is **no punch, no leave (waiting counts), and it is not the person's own weekly off or holiday**, and every such day from 1 to 7 is missed? Shown as one line on rows already on list A or B, not as a third list? And does the employee get one plain line that their pay is on hold? | Yes to all three | Section 11 rule and wording |

## 9. Thriving-workplace lens and regulatory read (not a lawyer)

- **Engagement / collaboration:** the manager is not left holding a name they cannot close. **Inclusiveness:** the person sees the existing "not confirmed" line. **Transparency:** HR sees who asked. No effect on any rank.
- **Regime:** data protection and employment law. **Whose duty:** our customer's. **New:** a new way to start ending a record from a list of names; no new data. **Honest downside:** on the front page, "marked left because absent" looks like dismissal by software. The defence is that a person decides and types the date.

## 10. Subtract pass

Removed from my draft: a stored "left requested" table (the 089 ToDo already holds it), a "reason" box, a bulk press, an auto-close after N days, and a new Home bell entry. Nothing else.

## 11. Her second request: "HR can hold salaries for those who have not come 1st to 7th of the current month"

HR only. Managers get no hold button (a manager holding pay is a worse version of the gaming risk in section 4). **Tier 1: it moves money.**

### What already exists (read in this worktree)

| Surface | What it does | Evidence |
|---|---|---|
| Stock **Salary Withholding** DocType (Frappe HR) | One document per person: employee, from date, number of cycles (default 1), a reason box, status Draft / Withheld / Released / Cancelled. Submittable | `hrms/hrms/payroll/doctype/salary_withholding/salary_withholding.py:43-88`, `.json` (proven) |
| It needs a salary set up | Creating it looks up the person's Salary Structure Assignment and **throws "No Salary Structure Assignment found"** if there is none | `salary_withholding.py:133-151` (proven) |
| Payroll run respects it | The payroll entry marks the person as withheld when a submitted, unreleased cycle matches the run's exact start and end dates. The slip takes status "Withheld" | `payroll_entry.py:291-296, 1799-1825`; `salary_slip.py:259-265, 357-362` (proven) |
| Release | Paying the person in a bank entry marks the cycle released (`salary_withholding.py:167-227`). **Cancelling the withholding** also removes the hold, since the run looks only at submitted, unreleased cycles (`payroll_entry.py:1817-1820`). That second part is inferred, not run | proven for release; inferred for cancel |
| Who may use it | HR Manager and System Manager create, submit, cancel. The Employee role has read, print, export and share | `salary_withholding.json:185-220` (proven) |
| Alvoraa's own use | One test file names it; no portal screen, no custom rule | grep of `alvoraa_portal` (proven: 1 file) |
| What the employee sees on the portal for a Withheld slip | **Not checked** | |

**Answer: it fits. This is configuration plus one button, not a new DocType.** The button creates a stock Salary Withholding for one cycle, through the normal save, so Frappe's own payroll and release rules do the rest. Two things it does not give us for free: it holds the **whole** pay period (no part-hold), and its reason box is free text that **the employee role can read**. I would fill the reason with fixed words ("Not at work 1 to 7 Dec. Held by HR.") and offer no box.

### The rule, and how it shows without a third list

- This is a **third rule**, not list A or B. List A needs 7 working days; a person with a weekly off in 1 to 7 has only 6, so they may be on neither list.
- **Recommendation:** no third list. On any row already on A or B, HR sees a plain line, "No check-in and no leave on any working day, 1 to 7 Dec", and a **Hold pay** button. HR can hold anyone on a list, even without that line, because HR chooses. The sheet shows the person's seven days (absent, off, leave, punch) so HR sees why.
- **Gap, stated plainly:** a person absent only 1 to 7 and not on a list never appears. Adding them means a third list or a lookup box. Not doing it now.
- A day counts as missed only if it has no punch, no leave application (waiting counts, as in 194), and is not the person's own weekly off or holiday (Ambala's Monday off included). Held days, half days and doubtful branch days do not count as missed. These are the same day rules as 194's, so no new counting code.

### Which month, and who decides

- **Month (closed by her): November, the previous month.** The hold's start date must equal the payroll period's start, or the run will not see it (`payroll_entry.py:1817-1818`). The sheet shows "Hold pay for 1 to 30 Nov" and nothing else.

**What follows from "November" (read in the stock code; not run)**

1. **Can the stock hold cover one past month for one person? Yes.** `validate` has no check that the start date is in the future (`salary_withholding.py:43-49`). The slip's validate looks for a submitted, unreleased cycle matching its own start and end dates (`salary_slip.py:259-265`). So a hold with start 1 Nov, one monthly cycle, catches November's slip **if that slip is still a draft** or is saved again. It needs the person's Salary Structure Assignment to give a monthly frequency; another frequency makes the cycle dates differ from the run's (`salary_withholding.py:117-126`). Inferred from code, not run.
2. **If November's slip is already submitted: the stock hold probably does not catch it.** The slip took its status at validate. The bank entry pays slips whose status is not "Withheld" (`payroll_entry.py:1031-1034`). So a hold made after submit would leave that slip payable. Inferred, not run. The button must not pretend: Q7.
3. **If November was already paid:** nothing to hold. The button says "November's pay has already been paid" and does nothing. Detecting "paid" means reading the slip and its bank entry; the engineer must confirm the field. **Not checked.**
4. **Timing is the point.** The hold only works if HR acts after the 7th and before the slip is submitted and paid. If the tenant pays November on the 3rd, the 1-to-7 rule can never help. That is a business fact for her to check per tenant: Grace pays when?
5. **This is earned pay, so counsel is the main gate.** November's pay is for days already worked. Whether any part of it may be kept back because of absence in December, for how long, and what the person must be told, is the first question for counsel. The payment-deadline rule sits next to it. **The hold button should not ship, even switched on for one tenant, until counsel answers.** This is stricter than "Left?", which can ship earlier.
6. **Time limit.** One cycle only, no extension from the tile. If HR needs longer, it is a Desk act on the stock record.
- **HR chooses, one person at a time.** No automatic hold, no bulk hold. Her words are "take action", and a number that moves someone's pay is decided by a person.
- **Release:** HR Manager cancels the hold on the person's Salary Withholding record in Desk, or pays through the next payroll run. I would not build a portal release button in this slice; it is a rare, careful act. **Risk:** a hold nobody releases is pay quietly kept. Mitigation: one cycle only, no other choice, and a count of open holds on the HR tile footer is **not** added (subtract pass).
- **Who is told:** the employee, with one calm line on their own Home (Q6): "Your pay for November is on hold. HR will contact you. If this is wrong, speak to HR." No reason, no accusation, no email (DTC logins have no mailbox, memory, not re-read). The manager of that person is not told by the system: the manager may not need to know about pay.
- **Raiser cannot approve:** HR who sees the line and HR who holds are the same job. Accepted: a hold is reversible, and a manager cannot hold. Managers' "Left?" report and HR's hold are separate acts.

### At tenants that do not run payroll in Alvora

My notes say DTC had **zero Salary Slips as of 11 Dec 2026** with a plan to move to full payroll, and Grace has slips. **Not re-checked today.** In code: with no Salary Structure Assignment the stock record cannot even be created (`salary_withholding.py:145-151`). Even with one, **a hold stops nothing if payroll is run outside Alvora**. So: show the button only when the person has a salary assignment and the sheet says "Holds pay in Alvora payroll only." Where there is none, the row has no button. DTC today: no button.

### Joining up with "Mark left"

Hold first, leave second. The hold is reversible; Left is not easy to undo. If a person has an open hold and HR marks them Left, the Left sheet shows "Pay for November is on hold" and does nothing to it. Final settlement is a separate act: the slip is dated at the relieving date if earlier (`payroll_slip.py:278-284`); the stock Full and Final Statement exists and I did **not** check its wiring. The held pay is part of what is owed at exit. No automatic release, payment or Left from a hold.

### ⚠ COMPLIANCE (I am not a lawyer; counsel decides)

- **Holding wages already earned** for days worked before 1 Dec, because of absence on later days. Whether any hold is allowed, for how long, and what must be told to the person.
- **Payment deadlines** for wages (the date wages must be paid by), and whether a hold past that date breaks them. I recall there are such deadlines; I have not checked the text. `[recall, verify]`
- **Deductions from pay for absence** are a different act from a hold; this slice does not deduct anything.
- **Owner:** Surbhi, with counsel. **Blocks:** the hold button only. It does not block "Left?".

### Persona scenarios for the hold

| Scenario | Persona | Effect, size | Verdict |
|---|---|---|---|
| Person returns on the 9th with a good reason | Employee | Pay is late until HR cancels. Large to them | In: calm line, HR cancels in Desk. Ticket for a portal release |
| Payroll already run for last month | HR | Hold does nothing. Medium | In: button refuses with a plain line |
| HR holds the wrong person | HR | Same as above | In: seven-day facts on the sheet before saving |
| Manager asks HR to hold pay to punish | Manager | Hold used as discipline | Accept: HR decides; no manager button |
| Employee reads the stock reason box | Employee | Judgement words about them | In: fixed words only |
| Person is on the tile because of bad data (ALV-573) | Employee | Pay held wrongly | In: the 194 rules already drop punched days |
| Hold and Left on the same person in one week | HR | Two sheets, one story | In: Left sheet shows the hold |

### Size, and slice placement

- **Build:** one small HR-only call that creates and submits a Salary Withholding for one cycle (reuses stock validation), one sheet, the own-line on Home. About the size of the HR "Mark left" call. No new DocType, no stored data of our own (the stock record is the record).
- **Recommendation: one follow-on slice, 194b, holding both HR actions behind one row action ("Take action": Mark left, Hold pay).** Same rows, same HR person, same sheet pattern, and the manager "Left?" button rides along. Not in 194, for the reasons in section 7: 194 is read-only. The hold half can be dropped on counsel's word without hurting the Left half; it is its own acceptance block, not its own phase.
- **Kill (hold):** counsel says no hold on earned wages; or the Salary Structure Assignment check shows most tenants cannot use it.

## Open questions

Still open: Q3, Q4, Q6, Q7 (section 8). Owner for Q3, Q6, Q7: Surbhi. Owner for Q4 and the section 11 compliance points: Surbhi with counsel. Q1, Q2 and Q5 are closed.

## Her decisions (21 Dec 2026)

Her words: "yes to HR confirming and own slice, hold November's salary".

- **Mark left:** the manager's "left" press goes to HR, who confirms. HR marks left directly. (Q1 yes; Q2 direct.)
- **Own slice:** mark left and hold salary are their own slice, straight after 194 (not inside it).
- **Hold:** if someone has not come from 1 to 7 December, HR holds **November's** salary, the previous month's. Q5 closed.
- Still to settle: Q3, Q4 (counsel), Q6, Q7, and the counsel gate on holding earned wages.

## Assumptions

- `[ASSUMPTION]` Slice 089 is live where this slice will land (code is in this worktree; I did not check `main`).
- `[ASSUMPTION]` HR confirmers use Desk to save Left today.
- `[ASSUMPTION]` ERPNext needs a relieving date for Left (not checked).
- `[ASSUMPTION]` The 26 people are not all leavers. That needs her hand check.
- `[ASSUMPTION]` Cancelling a Salary Withholding lifts the hold (read from the query, not run). The pay month is last month (Q5). Grace has Salary Slips and DTC has none today (memory, not checked).

## Kill criteria

Stop 194b if counsel says absence cannot lead to a Left record without a prior step the product cannot show; or if the engineer finds Left does not stop pay or punches the way HR expects and no cheap fix exists; or if in the first month HR declines more than half of manager reports (the button is being used to clear lists).

Her words, later the same day: "yes to weekly offs and employee line, write the counsel message".

- **Q6 yes, the rule:** a weekly off or holiday between the 1st and 7th is skipped. Someone who missed every other working day in those dates qualifies.
- **Shown even when on neither list:** a person with a weekly off in those dates may have only 6 absent days. HR must still be shown them. This replaces "shown only on rows already on list A or B". The design decides how.
- **Q6 yes, the employee's line:** they see that their pay is on hold and to contact HR.
- **Timing risk found while writing to counsel:** the Code on Wages, 2019, s.17 is reported to require monthly wages before the end of the 7th of the next month (secondary sources, 21 Dec 2026; not verified against the gazette). The rule waits for the same 7th, so a hold may start only when the pay is already due. Counsel question 1.
- **Still open:** when each company pays (hers), Q3, Q7, and counsel.

## Her decisions after counsel (21 Dec 2026)

Her words: "yes to all three, go with your recommendations". These override everything above.

- **Hold salary is dropped completely.** Section 11 and questions Q5 to Q7 no longer apply. No button, no setting, no "pay on hold" line.
- **Mark as left stays,** with counsel's conditions (`09-counsel-answers.md`, part B): a per-company setting, HR confirms each case and ticks that the notice steps were completed, logged; last working day = last day actually worked.
- The hold option in standard Desk is closed under its own ticket.

**Simplified and approved, 21 Dec 2026** ("simplify what is proposed to be built", then "go ahead"):

- **Manager:** a "Left?" button on the row opens the existing "report that someone left" form.
- **HR:** a "Mark left" button asks for the last day worked and a tick that the written notices were sent. Nothing else.
- **No second setting:** the one tick box from slice 194 turns this on too, with a note beside it saying so.
- Built after slice 194. The prototype still comes to her first.
