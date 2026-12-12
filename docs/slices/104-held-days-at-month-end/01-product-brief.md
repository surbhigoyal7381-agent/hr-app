---
slice: 104-held-days-at-month-end
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-11
status: APPROVED by Surbhi, 11 Dec 2026
inputs: [01a-ux-opportunities.md, 07-devops-inputs.md §1, 085 and 086 briefs, product-context.md]
---


> ## Decisions 11 to 13 — Surbhi, 11 Dec 2026
>
> **11. The arrear (Part 4): payroll is being handled by hand, and December is being kept clean daily.**
> Her words: *"Payroll team has already handled in manually for November and for December we are getting
> it fixed everyday."* So November's pay was done outside Alvora, and December's held days are being
> fixed as they appear rather than piling up to month end. **CONFIRMED by Surbhi, 11 Dec 2026, in her words "yes, arrear out of this slice":
> Part 4 is NOT built in this slice.** With no slips there is nothing to pay into, and the operational
> gap the arrear was meant to close is currently being closed by hand. O-8 and O-10 stop blocking the
> slice. Build Parts 0b, 1, 2 and 3.
>
> **12. A day's pay = base ÷ the number of days in that month.** Overrules my recommendation of base ÷ 26.
> This matches what `payroll_reprocess._daily_rates` already does (`payroll_reprocess.py:81-84`), so the
> slip and the reprocess preview agree — which is the standing requirement that the slip and the report
> must not disagree. **Still open, and it is the other half of O-8:** a test comment says DTC's "Arrear"
> component has *Depends on Payment Days* ON (`test_pay_slip_marks_067.py:40`, not checked on DTC). If it
> is ON, a per-month-days amount would then be scaled by payment days as well and the worker would be
> underpaid twice over. **Whoever builds Part 4 must read that component on DTC first.** AC-60 tests it.
>
> **13. Counsel's disclosure condition: switch the slice 088 register notice ON at DTC.**
> It is a setting, not code, and it meets counsel's condition in counsel's own words. Two things must
> happen before the switch is flipped: (a) check what the register actually produces at a company with no
> payroll running — **not checked**; (b) Surbhi's explicit go-ahead for a production configuration change.
> Until it is on, AC-45's fail-closed default stands and D3 (the bell notice) carries the disclosure.
# 104 Held days at month end: product brief

> ## ✅ FINAL SCOPE — Surbhi, 11 Dec 2026: "go with the third option"
>
> **In this slice (four parts, plus one honesty fix):**
>
> | Part | What |
> |---|---|
> | **0b** | The Attendance banner names an earlier month that still holds unpaid days, with **Show** to reach them. Earned green tick; grey when the check fails |
> | **1** | The daily reminder — bell plus the existing pinned Home Notices row. **The urgent part**: December is adding ~24 held days a day |
> | **2** | Five days before the payroll cutoff, unfixed days pass to the supervisor, who files the time; HR approves, as today |
> | **3** | The bulk cap becomes a per-company setting instead of hard-coded 50 / 20 |
> | **4-lite** | **The payslip and month notes stop promising an Arrear that no code delivers.** Two strings, both HR-facing, both verified verbatim today: `payroll_slip._held_note` — *"...is then released as an Arrear."* (`payroll_slip.py:463-469`) and `payroll_month.py:208-211` — *"each is released as an Arrear once a manager confirms it."* Same shape of fix as ALV-653: say only what is true. **Note while rewording:** both also say *"a manager confirms"*, but it is **HR** who approves (`punch_fix.py:686-691`), so that is wrong too and should be corrected in the same edit |
>
> **NOT in this slice:** the arrear itself. It becomes its own slice after December's payroll has run in
> Alvora once. **ALV-650 stays open and is the next slice.**
>
> **Consequences that must not be missed:**
> 1. **No arrear switch field ships.** Decision 8 (*"arrear switch defaults ON where held days are on"*)
>    is **parked, not cancelled** — it applies to the arrear slice. Do not build a Company switch for a
>    feature that is not here. The Company gains **three** new fields, not four: the bulk cap, the payroll
>    day, and the reminder on/off switch (D5).
> 2. `alvoraa_arrear_from` is dropped with it. `alvoraa_reminders_from` stays.
> 3. **AC-52 to AC-66 move out of scope** into the arrear slice, including AC-52 (two held days in one
>    month must both be paid) and AC-60 (the *Depends on Payment Days* trap). Keep them written — they are
>    the arrear slice's starting point, and AC-52 still fails against today's code.
> 4. O-8 (the per-day amount) and O-10 (bespoke sweep vs stock `Payroll Correction`) move with them. Her
>    decision 12 — **base ÷ the days in that month** — carries forward to that slice.
> 5. **Nothing in slice 104 now writes money.** The whole payroll-correctness risk leaves this slice.
>
> **Still blocking Part 2 and nothing else: the December payroll run date (O-2).** Asked twice, not yet
> supplied. Parts 0b, 1, 3 and 4-lite do not depend on it.

> ## ⚠⚠ PREMISE UPDATE 2 — 11 Dec 2026. This supersedes the correction below it.
>
> **From December 2026 onwards, DTC's salaries ARE created in Alvora.** Surbhi, 11 Dec 2026:
> *"daily reminders are required as from December onwards the salaries are going to be created from
> Alvora only."*
>
> So the "no payroll here" correction applies to **November and earlier only**. For December:
>
> | | |
> |---|---|
> | **December held days, measured 11 Dec** | **241 and climbing — about 24 a day, 1 to 10 Dec, none being cleared** |
> | What happens when December payroll runs in Alvora | Each of those days is **unpaid**. `deduct_held_days` lowers `payment_days`; a rule-set company gets `day_credit = 0.0` |
> | November's 214 days | Paid by hand, outside Alvora. They are a record-quality problem, not a wage problem |
> | HR "fixing them daily" | HR is fixing the **pay**, by hand, outside Alvora. `hr@dtc.alvoraa.co` created **3** scan rows in all of December. Nobody is clearing the held days inside Alvora |
>
> **The daily reminder (Part 1) is therefore confirmed as required, and it is now the urgent part**,
> not the optional one. Every day without it adds about 24 unpaid days to December's payroll.
>
> **⚠ THE ARREAR DECISION WAS TAKEN ON THE OLD PREMISE.** "Arrear out of this slice" was decided when
> the belief was that Alvora never pays DTC. With December's payroll running in Alvora, **a held day
> fixed after the December slip is final is paid by nothing** — which is exactly ALV-650, now live this
> month rather than hypothetical. **Re-put to Surbhi; do not treat the deferral as settled.**
>
> **The five-days-before-cutoff deadline now has something to anchor to** — the December payroll run.
> That date is still unknown (O-2) and is now on the critical path, not a nice-to-have.

> ## ⚠ PREMISE CORRECTION — 11 Dec 2026. Read this before building anything.
>
> **DTC does not run payroll from Alvora. Measured, not inferred:** the DTC production site
> (`dtc.alvoraa.co`) has **zero Salary Slip records — none, ever** — and its only Payroll Entry
> is one from September 2026 with `docstatus = 2` (cancelled). Surbhi confirmed the intent:
> November salaries are not being done from Alvora.
>
> **So the 456 held days are NOT withholding anyone's wages today.** Every sentence in this
> slice's documents, and in ALV-653 and ALV-650, that says a held day is "unpaid" is true of the
> code and **not yet true of DTC**.
>
> **What this changes**
>
> | Item | Before | Now |
> |---|---|---|
> | The urgency | Rescue of unpaid wages | **Preparation before payroll go-live.** Fixing 456 days at a 3% response rate is far harder after payroll starts than before |
> | Part 4, the arrear (ALV-650) | Critical | **Not urgent.** With no slips there is no late fix to pay. The switch still defaults ON per Surbhi's decision, but it has nothing to act on at DTC yet |
> | The 5-days-before-cutoff deadline | Needs the cutoff date (Q1, Q4) | **There is no cutoff yet.** Q1 and Q4 had no answer because the thing does not exist. Anchor them to the payroll go-live date, which is still unknown |
> | DevOps §3 P1 item 1, "the arrear's first run is unwatched, on real pay" | P1 | **Downgraded at DTC** — there is no real pay to touch. Keep the dry run and the backup rule for whenever payroll does go live, and for any tenant that already runs payroll |
> | DevOps Q-A, "what if no later slip exists" | An edge case | **This is the NORMAL case at DTC**, not an edge case. Specify it as the main path |
>
> **What is unchanged and still worth building:** the held days are real and will suppress pay
> the moment DTC moves onto Alvora payroll; the Noida pattern and the six heaviest people will
> keep producing held days every month until the shift setup is looked at; and the banner was a
> genuine defect because it made a claim about pay its own data could not support.

**Risk tier: 1** (pay, and messages to named people). I recommend; Surbhi decides. Her calls are marked `⚠ DECISION`, compliance flags `⚠ COMPLIANCE`.

**What I read:** worktree `.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, `9bca6f694` (= `origin/dev`, as given in the brief; I did not re-run the commit count). Production numbers are the ones Surbhi read on 11 Dec 2026. I did not re-read production.

## Bad news first

1. **A daily reminder reaches about half the staff at best.** 457 of 496 have a login, but only 219 (41 this month + 178 in November) have signed in since 1 Nov. 238 have not signed in since before November. Email is dead. Nobody gets a lock-screen push. **Part 1 alone cannot fix the 3%; the supervisor in part 2 is the real safety net for the silent half.** (proven from the figures; the split for the 92 November people is not checked)
2. **There is no payroll cutoff date anywhere.** Part 2 has nothing to count back from. It is the biggest open question (Q1).
3. **With the arrear switch off, a held day fixed after the slip is final is never paid.** No code pays it today either, at any company.
4. **Part 0 may do most of the work.** The screen told 92 people "all paid" on 1 December. Fixing that might lift the 3% before any reminder runs.

> **Part 0 was split into two, on her word ("simplify", 11 Dec 2026). Only the first half is built.**
>
> | Half | What it does | State |
> |---|---|---|
> | **0a — stop the false claim** | The clean banner no longer says anything about pay. It reads "✓ No held days in December 2026." | **Built**, commit `15f230196` (ALV-653). 12 lines in `portal.js`, no new server surface, no new payload key |
> | **0b — show the earlier months** | Tell the person that an earlier month still holds unpaid days, and let them reach those days | **Not built, not dropped.** It needs a cross-month count the current payload does not carry. It rides with Part 1 (the reminder), because both answer the same question: how does the person learn about a day that is not on the screen in front of them |
>
> 0a on its own makes the screen honest; it does not make the person aware. So the 3% baseline should be measured again **after 0b**, not after 0a. One open design point stays with 0b: the clean state is still a **green tick**, which reads as all-clear even though the words no longer promise it. Her call, with 0b.

---

## 0. A worked example

Meet **Priya** (made up), a helper in a store. Her supervisor is **Mohan**. HR is **Neha**. DTC-style setting: the company enters "Payroll runs on day **8** of next month". The hand-over date is 5 days before: **3 December**. [ASSUMPTION: the day is marked Held the morning after]

| Date | What happens | Who sees it |
|---|---|---|
| Wed 4 Nov | Priya scans in. The machine misses her scan out. | nobody |
| Thu 5 Nov | The day is **Held**, not paid. Priya's bell shows **one** notice: "1 day not paid yet: 4 Nov. Add the missing time by 3 Dec." | Priya, if she opens the portal |
| 6 Nov to 2 Dec | The same one notice is renewed each morning. It never piles up. Priya does not open the portal (like 238 others). **Nothing happens.** | nobody |
| 1 Dec | Priya opens Attendance. It opens on December. Today it says "No held days". **After part 0** it says: "1 day not paid from November: 4 Nov. Add the missing time." | Priya |
| Thu 3 Dec | **Hand-over.** Mohan gets one notice: "Pay runs 8 Dec. 3 people, 4 days need a time from you." His held list shows them. Priya's notice now reads: "Mohan has been asked to help. You can still add it yourself." | Mohan, Priya |
| 3 Dec | Mohan asks Priya on the floor. She says she left at about 6:10 pm. He types 6:10 pm and the reason, and sends it. | Mohan |
| 3 Dec | Priya gets one notice: "Mohan added 6:10 pm for 4 Nov. HR will decide. Tell HR if this is wrong." | Priya |
| Fri 4 Dec | Neha approves. The day is paid on **November's** salary slip, because that slip is still a draft. About Rs 830. | Neha, Priya |
| *If Neha had approved on 10 Dec instead* | The slip was already final. **Switch on:** December's slip carries a named line "Arrear: held day 4 Nov". **Switch off:** the system pays nothing. Neha must pay it by hand. | Neha, Priya |

The ending we are avoiding: Priya never opens the portal, nobody asks Mohan, and the first payroll run quietly leaves her day unpaid.

---

## 1. Job to be done

**Surbhi's words:** "A day with a missing punch is Held and unpaid. At month end, if employees have not fixed their held days, what do we do?"

**One sentence:** *As an HR manager one week before payroll, I want every held day to have been seen by a person who can fix it, so nobody is short-paid by silence.*

| Persona | What changes |
|---|---|
| **Employee (frontline)**, the one stuck | Told, in one line, that a day is unpaid and how to fix it. If silent, a person they know steps in. |
| **Manager** | Gets one push at the hand-over date and a short list. Sends up to a company-set number of people to HR in one go. |
| **HR manager** | Walks into payroll knowing what is open. Pays a late fix by one switch, not a spreadsheet. |
| **CXO** | Nothing. |

## 2. Current pain (numbers read on 11 Dec 2026)

- **456 held days unfixed, 196 people.** Oldest 10 Oct. November (closed): **214 days, 92 people** (about 1 in 5 of 496). 66 of the 92 have exactly one day.
- Money: 180 of the 214 November days have a salary base, about **Rs 1.49 lakh** (average base Rs 21,588 a month, about Rs 830 a day).
- **Only about 3%** of held days get a request (14 sent and 8 drafts against 455 since 1 Nov).
- **Zero salary slips exist at DTC.** Nothing is lost yet. The first run makes it real, and a draft slip's deduction cannot be undone by a later fix once it is final.
- Why 3%, in order: the screen hides earlier months (`portal.js:6553`, proven in code); nothing tells anyone; the route is 8 to 10 taps (read in code, not confirmed on screen); half never open the portal.

## 3. How others do it, whole products

| Capability | Others | Label | Us |
|---|---|---|---|
| Missing-punch notice | UKG sends email or in-app notice when information is missing; managers must clear it before the period ends | read, UNH FAQ, 11 Dec 2026 (UX scan) | one bell notice per person |
| Who clears it | UKG: the manager types the time; it is stamped and flagged for audit | read (UX scan) | supervisor files, **HR approves** |
| Deadline | Keka: attendance locks at the cut-off on the pay cycle; admin can regularise for someone | read, Keka help, 11 Dec 2026 (UX scan) | a company date; hand-over 5 days before |
| Late fix | Keka: paid in the next run, shown as "Arrear LOP" | read (UX scan) | named Arrear line, **behind a switch** |
| ADP | exception on timecard, supervisor clears at close | `[recall, verify]` | n/a |
| Frappe HR standard | Attendance Request and Additional Salary exist. There is no held state: our own code says "Held is not a status stock Frappe reads" (`held_day.py:628`). Reminder behaviour: not checked | read in our code | built on Attendance Request |
| Zoho People, CatalystOne, Darwinbox | not checked this run | not checked | n/a |

**The settled pattern:** hard exception, employee first, then the supervisor at the deadline, sign-off locks it, a later fix is paid next period. We follow it, with one difference: nothing is ever decided by a clock.

**What we will NOT copy, and why we are better for it:**

1. **Auto-approve at the deadline.** Oregon's state payroll office did this and stopped: it announced the change on 14 Jul 2025, effective from the 11 Aug 2025 payroll, because auto-approved time caused over- and underpayments ([Oregon DAS talking points, Jul 2025](https://omls.oregon.gov/pipermail/osps-news/attachments/20250714/de228e0b/attachment.pdf); [DAS Workday Wednesday, Aug 2025](https://www.oregon.gov/das/HR/Pages/Workday-Wednesday.aspx)). A held day stays unpaid and visible until a person decides. We never turn Held into Absent or Present by date.
2. **A weekly report ranking who forgets most** (UKG advice). That is the "who forgets most" view that slices 085 and 086 refused. It stays refused.
3. **Email as the only channel.** It reaches 6 of 496 people.
4. **A hard lock.** Our date is when HR runs payroll. It locks nothing in the portal.

## 4. Three ways to solve it

| | Shape | Verdict |
|---|---|---|
| Conventional | Daily email, a "who has not fixed" report, auto-convert to Absent at close | Rejected: email is dead, the report is a ranking, auto-convert is the Oregon failure |
| **Better (proposed)** | Fix the false banner; one standing bell notice per person; at hand-over the supervisor gets a push and the existing held list; the late fix pays by a switch | **This.** Each piece reuses something live |
| Reimagined | WhatsApp or SMS to the person with a one-tap fix | Out. Real reach, but cost, consent and counsel (⚠ COMPLIANCE) are a separate decision. Revisit after we measure the bell |
| Not build at all? | Part 0 alone | Cannot replace the rest: it does not help a person who never opens the portal. But it should go first and be measured. **Part 0a shipped alone; 0b rides with Part 1 — see §1** |

## 5. Her decisions, carried

| # | Decision | How it appears here |
|---|---|---|
| 1 | Daily reminders | One standing notice per person, **renewed each morning**, ending when nothing is open. Reverses 085's "no nag loop" and 086 AC-62 **for the reminder only** |
| 2 | Supervisor raises, HR approves | Existing path, nothing new (`punch_fix.py:686-691` cites counsel, 21 Nov) |
| 3 | 5 days before payroll cutoff | Needs the date (Q1) |
| 4 | Cap per company | One setting (Part 3) |
| 5 | One slice | One slice |
| 6 | Arrear per company | One switch (Part 4) |
| 7 | Part 0 first | Yes |
| 8 | **Arrear switch defaults ON where held days are on** (given 11 Dec 2026) | Default ON at any company whose `alvoraa_hold_odd_punch_days` is on, OFF elsewhere. This **overrules the designer's D4**, which asked for OFF everywhere until counsel answered Q8. The reason: with it off, a held day fixed after the slip is final is never paid at all, and silent non-payment is the worse failure. Counsel's Q8 answer is still owed but no longer gates the default. |
| 9 | **Design approved** (11 Dec 2026): earned green tick, the first-sight line, and the employee is told when a supervisor adds a time | Design D1, D2, D3. **Closes brief Q6.** |
| 10 | **A reminder on/off switch per company** (11 Dec 2026), raised by DevOps | New fourth Company field. Default on only where held days are on. Lets a bad reminder be stopped in minutes without a deploy |

## 6. The thin slice

**Rung:** configuration plus customisation plus a little new code. **No new DocType. No new app. No new page.**

| Part | What | Rung, and why a cheaper one fails |
|---|---|---|
| **0** | Attendance banner counts held days from **every** month still open. Never says "No held days" while an earlier month holds some. Tapping opens the oldest held month. | Customisation of an existing screen. Nothing cheaper reads other months |
| **1** | One bell notice per person per day, one grouped query per company, stamped so a restart never doubles it. A one-line pointer on the live Home page while something is held. **Skips** a day the person cannot fix (punches already pair, ALV-648) and a day with a request already waiting. Text changes at hand-over. Ends on fix, on leaving, and when held is off. | New code. Bell has no attendance kind today (`notices.py:52`). Email is muted; no push exists |
| **2** | On the hand-over date the supervisor gets one notice and the held list opens on the rows that are now theirs. Sending reuses `held_team.send_held`. The employee is told when a supervisor sends a time. | New code, small. Rights already exist; this is a push and a date |
| **3** | The bulk-send cap becomes a company number. Default **20** (her 4 Dec cut), floor 1, ceiling 50, enforced by the server. The screen reads the number from the server, never a literal (`BK_MAX = 20`, `portal.js:20052`). The list's 50-row page length stays fixed. | Customisation: one Int in the Company "Held Days" section, beside five settings read in `held_day.py:44-70`. No settings page |
| **4** | If a held day is approved after its slip is final, **and the switch is on**, an Additional Salary named for the day is written for the open month, reusing the replace-not-add path in `payroll_slip._set_additional_salary` (named in the DevOps notes; I did not read its body). Runs as its own job, never inside slip save. Reprocess cancels it if the day returns to Held. | New code on an existing rung. DTC has an "Arrear" component (named in our tests; **not checked on the DTC site**) |

**Order inside the one slice (my recommendation):** 0, then 3 and 2, then 1, then 4 last, after a timed dry run on a copy of November. Each part is tested before the next. ⚠ DECISION: this is the order of work, not a split into slices.

**Out of scope, with the pile each cut landed in:**

| Cut | Pile |
|---|---|
| ALV-651 (six people, 101 days, punches never pair) | later, own ticket. Their days are only **skipped** by the reminder |
| Auto-convert to Absent or auto-approve | **not doing** (Oregon) |
| Unmuting email, clearing 13,818 queued mails (ALV-652) | not this slice. Unmuting fires the whole queue from a shared sender |
| WhatsApp, SMS, push | later, after we measure |
| Hindi (ALV-462: all users `en`) | later. English now |
| Rest of AC-62: per-manager counts, rankings, "who ignored reminders" | **not doing** |
| "Next held day" button; calendar; snooze | worth doing later; not needed to validate |
| A manager-visible count of reminders sent | **not doing** (a watch view) |
| Money line when the employee sends ("paid with next month's salary") | removed in my subtract pass; two arrear moments are enough |

## 7. Kano class (all **proxy**; we have no survey)

| Part | Class | Why | Evidence that would change it |
|---|---|---|---|
| 0 Banner | **Must-be** | A screen saying "all paid" when it is not is a defect | Complaints after fix (none to read yet) |
| 1 Reminder | **Performance** | UKG notifies (read); buyers will compare how well it *reaches* people | The reach measure below |
| 2 Hand-over | **Must-be** | The settled pattern; Keka lets admin file for someone (read) | A prospect who does not expect it |
| 3 Cap setting | **Indifferent** to staff; small Performance for HR | Nobody asked; Surbhi decided | Never asked for again |
| 4 Arrear | **Must-be** | Next-run payment is standard (Keka, read). Silent non-payment makes people angry | Same |

Nothing here is Attractive. The only delight is the money arriving. Kano drift: re-classify next quarter. A survey kit is not included: five proxies do not justify one.

## 8. Persona enhancements through the portal

| Persona | Idea | In this slice? | Why |
|---|---|---|---|
| Employee | Every open month in the banner | **Yes** (Part 0) | explains most of the 3% |
| Employee | One-line Home pointer while held | **Yes** (Part 1) | Home is what they open |
| Employee | Date up front: "Add it by 3 Dec" | **Yes** | makes the hand-over fair |
| Employee | Told when a supervisor adds a time | **Yes** (Part 2) | consent |
| Employee | "Next held day" button | later | 66 of 92 have one day |
| Frontline, shared phone | Short notice, no names, no amounts | **Yes** | privacy on a shared screen |
| Frontline | Hindi | later (ALV-462) | no one is set to Hindi |
| Frontline | Drop proof for "forgot to scan" | no | slice 103 owns it |
| Manager | One push at hand-over, then a short list; opens `?held=team` | **Yes** | exists |
| Manager | "Punches never pair, send to HR" as one line, not rows | **Yes** | six people would fill a 20-row send |
| Manager | Times pre-filled | **no** | never pre-fill the shift end |
| HR | "At close: N days, N people, how many with HR, with a supervisor, unsent" on the existing `heldall` chip | **Yes** | one line, no new dashboard |
| HR | A "how it was released" word on each row | later | three routes exist; not needed to pay |
| CXO | Anything | no | one aggregate if asked, never names |

## 9. The WOW

**Mohan opens the held list on 3 Dec.** The first line reads **"Pay runs 8 Dec. 3 people, 4 days need a time from you."** Each row has the person's first name, the date, and the time field empty with the words *"Enter the time you were told or saw."* One tap sends everyone, up to the company's number, to HR.

For Priya, the WOW is a payslip that shows **"Held day 4 Nov: paid"** or **"Arrear: held day 4 Nov"** instead of a short slip nobody explained.

## 10. Success measures

All counts, never per person on any manager screen. Targets are my proposals, not facts.

| Measure | Baseline | Target | How |
|---|---|---|---|
| Held days with a request filed, by hand-over date | **about 3%** (14 of 455) | at least 60% | count of held-day requests over held days, per month |
| Held days still held when payroll runs | November: **214 days, 92 people** | under 25 days | same query at the run date |
| Reach: share of reminded people who open the portal within 3 days | **baseline unknown, measure first**. Ceiling today about 48% (219 of 457 signed in since 1 Nov) | rise from the measured start | sign-in times against notice dates, as a count |
| Supervisor rows sent by payroll day | baseline unknown | at least 80% of hand-over rows | rows vs requests |
| Guardrail: reminders about days the person could not fix | not measured | **0** | test and a monthly count |
| Guardrail: approved held days after a final slip with no pay line, at ON companies | 0 slips today | **0** | count |

The numbers measured for Part 0 alone (a week after it ships) give the true baseline for Part 1.

## 11. Thriving-workplace check

| Lens | Answer |
|---|---|
| Engagement | A worker learns, plainly, that a day of pay is waiting for them to fix. That is clarity they lack. |
| Collaboration | The supervisor finally has the list at the moment it matters. |
| Inclusiveness | Half the staff never open the portal. The supervisor step is the only inclusive part. Hindi readers get nothing yet. |
| Transparency | Makes a person's own unpaid days visible to them. Does not show managers "who ignored it". |

## 12. Regulatory read ⚠ COMPLIANCE

1. **Regime:** data protection (DPDP) and wage law. I am not a lawyer.
2. **Whose duty:** the employer's. Telling a worker their pay is held, and why, helps the customer discharge it.
3. **What it makes possible:** a daily notice about a person's pay; supervisors acting for workers (counsel advised on this 21 Nov, per the code comment); money written automatically after a human decision.
4. **Honest downside:** a 29-day daily notice about Rs 830 could read as pressure. And paying a day only in the *next* month's run may touch wage-payment timing. **Counsel question for Surbhi (owner):** is next-month payment of a day that was worked, after HR approval, acceptable? It blocks Part 4 going live.

No notice leaves the portal in this slice, so there is no lock-screen exposure. The security engineer should still check the shared-phone case.

---

## 13. Workflow flowchart (plain words)

```mermaid
flowchart TD
  A["A day has a missing scan"] --> B["The day is marked Held and is not paid"]
  B --> C{"Can the worker add the missing time?"}
  C -- "No: the scans already pair, or never pair" --> HR1["Goes to HR's list. The worker gets no reminder. HR looks at it."]
  C -- "Yes" --> D["The worker gets one notice each morning"]
  D --> E{"What does the worker do?"}
  E -- "Adds the time" --> REQ["A request goes to HR"]
  E -- "Says the machine failed" --> REQ
  E -- "Withdraws the request" --> B
  E -- "No answer" --> F{"Is it 5 days before payroll yet?"}
  F -- "Not yet" --> D
  F -- "Payroll date was never set" --> G0["No hand-over happens. The notice goes on. HR sees the open days."]
  F -- "Yes" --> H["The supervisor gets one notice. The worker is told. The worker can still add the time."]
  H --> I{"Is there a supervisor who uses the portal?"}
  I -- "No supervisor" --> HR2["Goes to HR's list, marked: no supervisor"]
  I -- "Yes" --> J{"What does the supervisor do?"}
  J -- "Sends a time" --> REQ2["The worker is told. A request goes to HR."]
  J -- "Does not know the time" --> HR3["Stays held. Goes to HR's list: not confirmed."]
  J -- "No answer" --> K{"Has payroll day come?"}
  K -- "Not yet" --> J
  K -- "Yes" --> STAY["The day stays Held and unpaid. Nothing decides it by the clock. HR sees it on the close line."]
  REQ --> L{"What does HR decide?"}
  REQ2 --> L
  L -- "Approves" --> M{"Is the month's salary slip already final?"}
  L -- "Refuses" --> N["The day stays unpaid. The worker is told why."]
  L -- "No answer" --> STAY
  M -- "No, still a draft" --> P["MONEY: the day is paid on this month's slip"]
  M -- "Yes, and the arrear switch is ON" --> Q["MONEY: paid as a named Arrear line in the next open month. The worker is told."]
  M -- "Yes, and the switch is OFF" --> R["Not paid by the system. HR pays by hand and tells the worker. The word Arrear is never shown."]
  STAY --> L
  Q --> S{"Is the day later pushed back to Held by a rebuild of the month?"}
  S -- "Yes" --> T["The Arrear is cancelled with it. HR is told."]
  S -- "No" --> Z["Done"]
  B --> V{"Does the worker leave the company?"}
  V -- "Yes" --> W["Reminders stop. The held days go on HR's list for the final settlement."]
```

**Who acts, who waits**

| Step | Who may act | Who waits |
|---|---|---|
| Notice each morning | system | worker |
| Add the time | the worker, or the supervisor from hand-over (the supervisor may file from day one; the hand-over is a push, not a permission) | HR |
| Approve or refuse | HR only | worker and supervisor |
| Arrear line | system, after HR's decision, and only if the switch is on | HR sees it |
| "Payroll day passed, nothing done" | nobody. **A person must decide.** | the worker is unpaid |

**Branches I could not close, so they are open questions:** HR "no answer" before payroll and a leaver's settlement (Q7). A supervisor who also never opens the portal (Q2).

---

## 14. Persona scenarios

Size: S small, M medium, L large. **in / out / ask** = Surbhi's call.

### Cross-functional impact

| # | Persona | Scenario | Effect, size | Call |
|---|---|---|---|---|
| X1 | HR, payroll | First DTC payroll run happens with 456 held days open | Rs 1.49 lakh of November pay withheld, final once slips are submitted. **L** | **ask: when is the first run?** (Q4) |
| X2 | Employee | Day fixed after the slip is final, switch off | never paid by the system. **L** per person | in (this is Part 4); default is Q3 |
| X3 | HR | A reprocess of the month returns an arrear-paid day to Held | pay for a held day. Known trap (reprocess holds odd days) | in: cancel the arrear with it |
| X4 | HR | Slip submit gate (087) | a supervisor's added time never blocks a slip (`punch_fix.py:1207`); an HR-filed one does | out, no change |
| X5 | Leaver | Leaves with open held days | reminders must stop; settlement route unclear | in (stop); **ask** on settlement (Q7) |
| X6 | Employee, manager | Transfer or manager change on hand-over day | goes to the supervisor at that moment | in |
| X7 | Everyone | Day-one backlog: 196 people, 456 days, one switch-on | a flood of 196 notices and a full cap | **ask:** send the old backlog, or only days from 1 Dec? (Q5) |
| X8 | HR | Several managers each send 20 at once | HR gets 60 requests and may approve in a pile | **ask** whether HR needs a bulk approve (not checked whether it exists) |
| X9 | Other tenants | A company with held days off | job returns before any query, costs one setting read | in |
| X10 | Ops | Daily notice rows grow | one standing notice renewed, not added | in |
| X11 | Employee on leave | An approved leave covers a held day | **not checked** whether the reminder skips it | in: engineer to check |

### Persona usage bias

| # | Persona | Scenario | Effect, size | Call |
|---|---|---|---|---|
| U1 | Worker | Not opened the portal since October (238 of 457) | never sees any notice. **L** | in: the supervisor step is the answer; **ask** channel (Q2) |
| U2 | Manager | 60 reports, bulk-sends without looking, types a time he does not know | invented times reach HR. **M** | in: field empty, "time you were told or saw", reason box, HR approves and sees "added by supervisor" |
| U3 | Worker | The six whose scans never pair, reminded daily for a day they cannot fix | anger, wrong pressure. **M** | in: the skip rule; fix itself is ALV-651, out |
| U4 | Worker | Shared phone, someone else opens the portal | sees "3 days not paid" | in: no amounts, no names; security to check |
| U5 | Worker | Hindi first | reads nothing | out (ALV-462) |
| U6 | Worker | 29 of 30 days held | a wall of dates | in: show the first few and "and N more" |
| U7 | Worker | 8 to 10 taps | stops at proof (8 drafts vs 14 sent) | in: notice opens the right month; ask slice 103 owner about proof |
| U8 | HR, bulk | One person, month-end pressure | needs one line, not a page | in: the close line |
| U9 | CXO | Looks once a month | nothing here | out |

### Persona psychology

| # | Persona | Scenario | Effect, size | Call |
|---|---|---|---|---|
| P1 | Worker | A daily message about unpaid money from the employer | feels watched, hurried. **M** | in: one notice, plain, no red, no "last warning", no counts of misses, ends when fixed |
| P2 | Worker | Wording that says "you forgot" when the machine failed | feels blamed. **M** | in: "The machine has one scan for these days"; keep the "machine not working" choice |
| P3 | Worker | A supervisor has written their hours | feels a boss decides | in: told at once, can say "not right" |
| P4 | Manager | Feels made the payroll chaser | resentment; may rubber-stamp | in: list not ranking; no per-manager count (AC-62 stands) |
| P5 | Manager | Pays a favourite a round shift end | unfair pay | in: HR sees the source. **ask:** an aggregate "share equal to shift end" check, never per person |
| P6 | Worker | First look at Part 0 shows November's 3 unpaid days that the screen hid | shock, distrust | **ask:** one honest line, "We did not show earlier months before. Now we do." I recommend yes |
| P7 | Worker | The word "Held" | means nothing | in: say "not paid yet" |
| P8 | HR | Blamed for 456 days | defends | in: close line shows who holds each day, not who failed |
| P9 | Anyone | Gaming: invent a time to be paid | false record | in: HR approval stays human, proof setting exists |

---

## 15. Subtract pass

**Removed on this pass:** a Home count of "days you missed"; one message per held day; the "money line at send" (UX moment 1); a snooze; a second cap (the 50-row page length stays fixed); a manager-visible reminder count; a separate arrear log (the Additional Salary is the record); a "how released" word on every row; an email variant; a stop-reminder-at-hand-over rule from the DevOps notes. I **disagree** with that last one: after hand-over the worker can still fix it, and silence would repeat the 3%. The notice stays, with new words.
**Not removed:** the Home pointer. It is the only thing a person who skips the bell would see. If the engineer finds it costs more than one line, it is the first thing to cut, and I would say so.

## 16. Run-side reality (DevOps §1)

No new container, queue or secret. One `daily` entry that hands to the `long` worker, one grouped query per company, a "sent today" stamp, a hard ceiling on the cap, two daily numbers (notices sent; arrears made and failed, no names). Retention for the notice rows is open (OPS-12). DevOps says "release in three steps"; Surbhi chose one slice, so I keep one slice and ship in the order above.

---

## Open questions

| # | Question (my recommended answer) | Owner | Blocks |
|---|---|---|---|
| **Q1** | **Where does the payroll cutoff date live?** (A) One Int in the Company "Held Days" section: "Payroll runs on day __ of next month". **Recommend.** One number, set by DTC HR. (B) The Payroll Period: rejected, DTC's is a whole year. (C) Last day of the month: a guess that ships a wrong date. (D) The first Payroll Entry: none exist. If blank, no hand-over happens and the setting says so. | Surbhi, DTC HR for the number | Part 2 |
| Q2 | Reminder channel. Bell plus Home line first; measure reach; supervisors chase in person; WhatsApp or SMS only after. | Surbhi | whether Part 1 reaches anyone |
| Q3 | Arrear default. **Recommend ON where held days are already on, OFF elsewhere**, because HR has already approved the day and silent non-payment is the worse failure. DevOps agrees. It is pay logic: only after a timed dry run on November's copy. | Surbhi | Part 4 |
| Q4 | When is DTC's first payroll run? | Surbhi | how urgent Parts 0, 2 and 4 are |
| Q5 | Backlog on switch-on: send the October and November days to supervisors, or only days from the start date? | Surbhi | Part 2 launch |
| Q6 | Is a supervisor-filed time announced to the employee? **Recommend yes.** | Surbhi | consent wording |
| Q7 | A leaver's held days, and HR "no answer" before payroll: who pays what? | Surbhi, HR | flowchart branches |
| Q8 | Counsel: next-month payment of an approved held day. I am not a lawyer. | Surbhi to counsel | Part 4 live |
| Q9 | How many of the 92 November people, and how many supervisors, signed in this month? | engineer, one count | whether Part 1 earns its place |

## Assumptions

- `[ASSUMPTION]` A day becomes Held the morning after. Not checked.
- `[ASSUMPTION]` "Payroll cutoff" means the day HR starts the run. Nothing is locked in the portal.
- `[ASSUMPTION]` The supervisor is the `reports_to` person. Not checked for DTC.
- `[ASSUMPTION]` DTC has an "Arrear" salary component. Seen only in tests.
- `[ASSUMPTION]` Targets in §10 are proposals.
- Not checked: the running portal, any login, `hrms` code for reminder behaviour, whether bulk HR approval exists.

## Kill criteria

I stop and bring it back to Surbhi if any of these happens:

1. **Part 0 alone lifts requests to 60% or more** within two weeks: Parts 1 and 2 may not be needed.
2. **Under a third of reminded people open the portal within 3 days AND supervisors do not act:** the bell is not the channel. Stop Part 1; decide WhatsApp.
3. **Employees dispute more than 1 in 10 supervisor-sent times:** stop the hand-over and its bulk send.
4. **The dry run shows an arrear paid twice, or paid for a day that went back to Held:** stop Part 4.
5. **One report of a reminder about a day the person could not fix:** stop and fix the skip rule.
6. **Counsel says no** to next-month payment: Part 4 stays off.
