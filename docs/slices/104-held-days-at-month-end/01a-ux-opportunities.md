---
slice: 104-held-days-at-month-end
stage: 01a UX opportunities scan
author: hrms-ux-designer
date: 2026-12-11
read: worktree .claude/worktrees/slice-104, branch slice/104-held-days-month-end, 9bca6f694 (= origin/dev)
---

# 104 Held days at month end: UX opportunities scan

## Bottom line (bad news first)

1. **The 3% is mostly "they cannot see it", not "they will not do it".** Three things in the code
   explain it before any nagging is needed (section 1).
2. **The "Needs you" strip on Home is not on production.** It is drawn only by the preview page
   `/hrms-employee-next`, which is built to return 404 on production. Adding a "held" kind there
   reaches nobody today. The live Home is the check-in page.
3. **There is no "payroll cutoff" anywhere in the portal app.** Part 2 ("five days before the
   cutoff") has no date to count from. Someone must say where the date lives. This is a decision
   for Surbhi (D1).
4. **A daily reminder can nag about a day the person cannot fix.** On a held day whose punches
   already pair, the screen says "no missing time to add. Ask HR" (ALV-648). Those days must not be
   reminded to the employee.
5. **At a switch-OFF company, today's HR-facing sentence "released as an Arrear" is false at every
   company, ON or OFF.** No code creates the arrear.

Risk tier I would name for the slice: **Tier 1** (pay, and messages to named people).

## 0. What I read, and what I did not

| Looked at | How | Label |
|---|---|---|
| `public/js/ess/portal.js` (Attendance panel, day panel, held box, team held view, bulk send), `templates/includes/ess/frame.html`, `parts/drawers.html`, `parts/home.html` | read in this worktree | read |
| `held_team.py`, `held_day.py`, `home_api.py`, `time_api.py`, `notices.py`, `payroll_slip.py`, `payroll_month.py`, `payroll_rules.py`, `www/hrms_employee_next.py` | read | read |
| ALV-648 commit `9bca6f694` message and portal.js diff area | read | read |
| Slices 085 and 086 briefs, spec AC-62 | read | read |
| The running portal, any login, any screenshot | **not done.** The shared bench `hrlocal-bench` answers (HTTP 200) but mounts stale `main`, which does not hold ALV-648 or slice 103, and I hold no review login. | **not confirmed on screen** |
| Competitor products | web search, 11 Dec 2026, help pages and university guides | read (secondary) |

Every "current screen" statement below is **read in code, not confirmed on screen**.
Persona logins: none used.

## 1. The current screens, walked

### 1.1 Where a held day shows today

| Who | Where | Pull or push | Read at |
|---|---|---|---|
| Employee | Attendance panel (nav "Attendance", phone bottom bar "Attendance"): amber banner, a "Held days" tile, a "Held" tag on the day row | pull | `acHeldBanner` portal.js:6550, tile :6019, tag :6085 |
| Employee | Payslip, only after the slip exists: "Held days, not paid: N" with the dates | pull | portal.js:14506 |
| Employee | Bell and the live Home | **nothing**. Bell reads `NOTICE_DOCTYPES` (grooming, announcement, leaver, advance); no attendance kind | notices.py:52 |
| Manager | Attendance, Whole team, Held view; reached by the link `/hrms-employee?held=team` that nobody is sent | pull | portal.js:18391, `held_team.held_days` |
| HR | Same page, the `heldall` chip (shown when the person can export) | pull | portal.js:19252 |

### 1.2 Taps from opening the portal to sending the missing time (employee, phone)

Counted from the code of the live page. **Not confirmed on screen.**

1. Attendance (bottom bar).
2. The held day's row. **Only if it is in the month showing** (see 1.3), so add one tap per month back.
3. "Add missing time".
4. Hour. 5. Minute. (The picker is two lists, `pfxPicker`.)
6. Why: "Forgot to scan", "Machine not working" or "Other".
7 to 9. Proof, **if the company has "Require Proof On Held-Day Fixes" on** (default is on, slice 103): open the file chooser, take or pick a photo, confirm. The DTC value is not checked.
10. "Send to HR".

About **8 taps without proof, 10 with**, plus the time to find the day. The employee's route is never
shorter than that, because nothing opens the day for them.

### 1.3 Why 14 sent and 8 drafts (the 3%). Ranked, with how sure I am

| # | Cause | Evidence | Sure? |
|---|---|---|---|
| 1 | **The screen the employee opens shows only the current month.** The panel opens on today's month (`acOpen`, portal.js:5664). The banner and tile count that month's days (`attendance_correction._totals`, reached via `attendance_correction.month`). So from 1 December, November's held days show as **"No held days. Every day this month is paid."** while 214 November days are unpaid. | code | proven in code; not confirmed on screen |
| 2 | **Nothing tells them.** No bell item, no Home line, no email (muted), no push. The service worker is registered (`hrms-employee.html:101`) but I found no push handler in the app. | code | proven in code |
| 3 | **The route is long.** 8 to 10 taps (1.2). 8 drafts against 14 sent means about **8 of 22 who found the door stopped before sending** (inferred; I did not check who made the drafts). Proof is the likeliest stopping point. | counts you gave | inferred |
| 4 | **The person may never open the portal.** DTC staff clock in on a machine. How many of the 196 have ever signed in is **not checked**. | none | not checked |

**Cheapest test before building a reminder** (Experiment): count how many of the 196 people have a sign-in in the last 30 days. If most have none, a bell notice reaches nobody and the reminder must travel by another route (section 4).

## 2. Competitors' whole products

Sources read on 11 Dec 2026. Help pages and customer-written guides, not product screenshots.

| Product | What I read | Label |
|---|---|---|
| **UKG Dimensions** | A missing punch is an exception on the timecard. UNH's FAQ says the system sends email and/or Control Center notifications when information is missing. Managers must approve before the pay period ends. A "Missing Punches" report is advised weekly. The manager types the missing time into the cell; it is stamped and flagged for audit. Prior-period fixes need a separate form. | read, [Monmouth](https://www.monmouth.edu/hr/workforce-management/managing-timecards/), [UNH FAQ](https://www.unh.edu/hr/ukg-faqs), [AdventHealth guide](https://myitservices.adventhealth.com/sites/default/files/2024-09/Approving%20Punch%20Corrections%20for%20Managers.pdf) |
| **Keka** | Attendance is locked at the cut-off set on the pay cycle. A fix made after it is paid in the next run. Admins can limit how many days back an employee may regularise, and can regularise for someone. Its help says an LOP or penalty is shown as "Arrear LOP" next month. I found **no** missing-check-out reminder; that is "not found", not "does not exist". | read, [cut-off article](https://help.keka.com/admin/knowledge/how-to-set-up-attendance-cut-off-date-for-payroll-processing), [past-dated settings](https://help.keka.com/admin/admin-help/how-to-restrict-regularizations-for-the-past-a-certain-number-of-days) |
| **ADP** | Exceptions on the timecard, a supervisor clears them at close | [recall, verify] |
| **Zoho People, CatalystOne, Frappe HR standard** | Not checked this run | not checked |

What the whole-product view shows:

- The **supervisor clears it at the close** is the normal pattern. Nobody leaves it to the employee alone.
- **The notice is informational; the work sits in a queue.** That matches our own rule (the bell tells, the list is the work).
- **The late fix is paid in the next run.** That is the arrear, and Keka puts the date in the pay-cycle settings, next to the cut-off. We have no such date.
- **No source I read shows a daily reminder to the employee.** That does not prove none exists. It means we cannot say "the market does this".

**Not to copy:** (a) UKG's weekly missing-punch report ranked by person: it is the "who forgets most" view that 085 and 086 refused (AC-62 still stands apart from the reminder); (b) a hard lock with no human step before the day is lost; (c) email as the only channel (muted on every production site).

## 3. Ideas, persona by persona

Size: S small, M medium, L large. Rung is the cheapest rung that could do it.

| Persona | Idea | Job | Evidence | Size / rung |
|---|---|---|---|---|
| **Employee** | **Show every month that still holds a held day**, not only the one showing. Banner: "3 days not paid: 4 Nov, 7 Nov, 9 Nov. Add the missing time." with the oldest day opened on tap. Never print "No held days" for a month while an earlier one still holds them. | Know I am unpaid | 1.3 cause 1 | S, small code change to an existing banner |
| **Employee** | **A one-line pointer on the live Home**, shown only while something is held (the "Needs you" idea, on the page people actually open). No count of days "you forgot". | Be told | 1.1: live Home has none | S to M, existing page |
| **Employee** | **Open the day, not the list.** The reminder's link opens the oldest held day with the picker showing. After sending, a "Next held day" button. 66 of 92 people have one day, so most finish in one pass. Target: about 5 taps. | Finish in two minutes | 1.2 | M |
| **Employee** | **Say the date up front**: "Add it by 20 Dec. After that your supervisor will be asked." The hand-over date in the same sentence is what makes the later step fair. | Fair notice | the manufactured-consent risk, section 4 | S |
| **Frontline (shared cheap phone, Hindi first)** | One short notice in their language, no names, no amounts on the lock screen: "2 days need your time. Open Alvoraa." Hindi is set for nobody today (all 585 users are `en`, ALV-462), so the first Hindi notice needs a language choice. | Read it at all | memory: Hindi does nothing today | M, needs D6 |
| **Frontline** | **Proof should not stop "forgot to scan".** Ask whether DTC has held-day proof on, and what a photo proves for a forgotten scan. Not my call; slice 103 owns it. | Not stop at tap 7 | 8 drafts | question only |
| **Frontline** | **A supervisor-sent fix is the real safety net** for someone who never opens the portal: it is why part 2 matters more than part 1 for this person. | Be paid | 1.3 cause 4 | already live |
| **Line manager (60 reports)** | **One push at the five-day moment, then a short list.** "Pay closes 25 Dec. 11 people, 14 days need a time from you." Exceptions first; oldest first; "Waiting for HR" rows grey and uncounted (existing 086 pattern). Opens `?held=team`, which exists. | Clear it in one sitting | 66/92 single-day, so about 11 of 60 people | M |
| **Line manager** | **The cap must not be eaten by one person.** The six people with 101 days between them would fill a 20-row send. Show "punches never pair, send to HR" as a separate line, not as rows. (ALV-651 owns the fix; the list must not break meanwhile.) | Not be blocked | 101 of 214 days | S |
| **Line manager** | **Do not show the manager how many reminders the employee got** or whether they "ignored" them. That is a watch view. | Privacy | refusals | rule |
| **Line manager** | A supervisor types a time they may not know. Keep the existing reason box and say "Enter the time you were told or saw." Never pre-fill the shift end. | Honest record | 086 decision 4 | S |
| **HR manager** | **One line at the payroll meeting, on the page they already use:** "At close: 18 days, 9 people. 12 with HR, 4 waiting for a supervisor, 2 unsent." The `heldall` chip exists; add the date and the split. Not a new dashboard. | Walk into the meeting ready | 456 unfixed | S to M |
| **HR manager** | The three release routes after ALV-648 (approve a request; Machine punch; `release_paired_day`) each need a **"how it was released" word** in the list, so a day is never released twice. The Attendance fields exist (`alvoraa_release_how`: HR decision, Machine punch); ALV-648's door is a third value, **not confirmed on screen**. | One true history | 9bca6f694 | S |
| **CXO** | Nothing new. If asked: one aggregated line "214 days in November, 92 people", never names. | Trust one number | refusal | not in this slice |

## 4. The daily reminder: where it lands

Reach today, by channel:

| Channel | Reaches | Problem |
|---|---|---|
| Portal bell (`Notification Log`) | people who open the portal | the same people who would see the banner anyway |
| Home "Needs you" | **nobody** (preview page only) | see bottom line 2 |
| Email | **nobody** (muted on production) | |
| PWA push | **nobody** (no push handler found) | new build, a bigger rung |
| SMS or WhatsApp | not checked whether any exists in the app | cost, consent under DPDP, counsel; this is where frontline staff actually read. ⚠ DECISION D2 |
| The supervisor, in person | people who never open the portal | already the real safety net, part 2 |

**What I would do**

1. **One standing notice per person, not one per day.** "3 days not paid: 4, 7 and 9 Nov. Add the missing time by 20 Dec." It replaces itself each morning and leaves the bell when nothing is held. Thirty notices from one person would bury the bell (the six heavy people hold up to 29 days).
2. **Remind only when the employee can act.** Skip a held day whose punches already pair (the screen says "Ask HR"). Skip a day with a request already waiting. Those days go to HR and the supervisor.
3. **Stop it the moment they send**, and on the hand-over date change the line to what is true: "Your supervisor has been asked to help. You can still add it yourself."
4. **Say the money fact once, plainly, with the date.** "Not paid until fixed" is true and needed. Do not add counts of days missed, red text or "last warning" wording.
5. **Let the employee say it is wrong.** The existing "Machine not working" chip and "You said this is not right" flow stay. A reminder with no way to dispute it is how consent gets manufactured.
6. **Tell the employee what the supervisor did.** Today nothing tells an employee when a manager adds a time for them (087 finding, still open in the code I read; **not confirmed on screen**). The deadline route makes this common. One notice: "Your supervisor added 9:10 pm for 4 Nov. HR will decide." (time is an example)
7. **Measure the 3%** before and after the banner and Home pointer (ideas 1 and 2), then decide whether a daily push is still needed.

**What I would not do**

- Not several channels at once for the same day.
- Not a manager-facing count of reminders sent or ignored.
- Not a reminder to anyone for a day they cannot fix.
- Not "daily" forever: it ends at the hand-over date and at the month's close.

⚠ DECISION D2 (Surbhi): which channel carries the daily reminder, given email is muted and there is no push.
Options: (a) bell plus a live-Home line only, cheapest, reaches only people who open the portal; (b) add WhatsApp or SMS; (c) tell supervisors to chase in person and keep the bell as the record. I recommend (a) first, plus the sign-in count, then decide (b) with evidence.

## 5. The cap setting

Today, read in code: `held_team.MAX_ROWS = 50` is the **page length** of the held list and the cap of the one-person send; `BULK_MAX_ROWS = 20` caps the several-people send. The screen repeats the number as a literal: `BK_MAX = 20` (portal.js:20052) and `.slice(0, 50)` (19940, 19977).

- **Where:** the Company form's collapsible **Held Days** section. It holds five settings today: the switch, "Monthly Request Limit", "Exempt From The Limit", "Require Proof On Attendance Fix Requests", "Require Proof On Held-Day Fixes" (`held_day.py:44-70`). Add it after the proof pair.
- **Name it unlike the neighbour.** "Monthly Request Limit" already means something else (requests per employee per month). Call the new one "Most People In One Bulk Send", with the help line "A manager can send this many people to HR at once. They can send again for the rest."
- **Not 0 = no limit.** 085's brief refused bulk approval without looking. Give a floor of 1 and a ceiling (suggest 50), clamped on the server.
- **Page length is not a cap.** If the 50-row page length is tied to the setting, a setting of 5 makes the list five rows long. Keep the page length fixed. ⚠ DECISION D4: one setting for the several-people send only (my recommendation), or two.
- **How a manager learns it exists:** the send button already shows the real number ("Send 20 to HR") and the over-cap line says "20 at most in one send. The first 20 go now; N stay here for the next send" (portal.js:20250). Keep that. Add nothing before the cap is hit except that the number comes from the **server's answer**, never a literal in the script. Two copies of one number is how the screen and the server disagree.
- Frappe-first: an `Int` custom field in the same section, like the Monthly Request Limit. No new settings page.

## 6. The arrear

What exists, read in code:

| Sentence | Where | Who reads it | True today? |
|---|---|---|---|
| "…neither paid nor deducted until a manager confirms the employee left on time, and is then released as an Arrear." | `payroll_slip._held_note`, posted as a slip Comment | HR | **No.** Describes a missing-check-out flow that no longer exists; no code creates an arrear |
| "…each is released as an Arrear once a manager confirms it." | `payroll_month.py:207`, a note | not checked who reads it | **No** |
| "Released as an Arrear when a manager confirms it" | `payroll_rules.py:355`, a code comment | developers | No |
| "If one is released after this slip, HR will tell you how it is paid." | portal payslip, portal.js:14509 | the employee | **Yes, and the only one the employee sees.** It already makes no arrear promise |

So there is **no employee-facing arrear promise to un-say**. There are three HR-facing sentences that will be false at a switch-OFF company, and are already false at an ON one.

**How the employee is told that money is coming back.** Three moments, each one sentence, no new page:

1. **When they send:** under "Send to HR", one line, only at a switch-ON company and only when the month's slip is already final: "If HR says yes, this day is paid with next month's salary."
2. **When HR approves:** the same notice as the supervisor one: "4 Nov is paid. It comes in your January salary."
3. **On the payslip:** an earnings line named with the dates, "Arrear: held day 4 Nov", tappable for the "why" (the day, who released it, the date). Never an unnamed lump.

If HR releases the day **before** the slip is final, it simply pays in that month and no arrear exists. Say that in words so nobody waits for one.

**Switch OFF.** The server must choose the sentence, not the script. At a switch-OFF company:

- Never say "arrear" anywhere the employee reads.
- Payslip: "These days were not paid. HR decides them. A day released later is not added to a later slip by itself. HR will tell you how it is paid." (This is today's sentence plus one honest clause.)
- The employee's send panel (moment 1) shows no money line.
- HR's slip Comment: replace the stale sentence at **both** settings with the true one for that setting. Today's wording is wrong at ON too.

⚠ DECISION D5: whether the payslip data carries the per-company switch (I did not check whether `hr_api` returns it), and what the OFF sentence says. Needs the engineer on feasibility.

## 7. Decisions for Surbhi

| # | Decision | Why it matters | My recommendation |
|---|---|---|---|
| D1 | **Where does the payroll cutoff date live?** | Part 2 counts five days back from it; no such date exists in the portal app (searched `payroll_cutoff`, `cutoff_day`, `attendance_cutoff`, `salary_cutoff`, `cut_off_day` in `alvoraa_portal/alvoraa_portal`; `hrms` and `erpnext` not searched) | One more `Int` in the Held Days section, "Payroll closes on day of month". Keep "5 days" fixed until she asks otherwise |
| D2 | Reminder channel (section 4) | email muted, no push | bell + live Home line first; sign-in count; then decide |
| D3 | Fix the Attendance banner so it never says "No held days" while an earlier month holds them, and add a live-Home pointer, **before or with** the reminder | cheapest rung; explains most of the 3% | yes, first. **Split on her word 11 Dec: the banner no longer claims pay (built, ALV-653, `15f230196`); the cross-month warning and the Home pointer are not built and ride with the reminder. See brief §1** |
| D4 | One cap or two (section 5) | page length is not a cap | one, several-people send only |
| D5 | Arrear wording at OFF, and whether the slip knows the switch | a false promise on pay | section 6 |
| D6 | Language of the reminder | Hindi is not set for anyone (ALV-462) | English now; Hindi after a language choice exists |
| D7 | Supervisor-added time: does the employee get told? | the deadline route makes it routine | yes, one notice |

⚠ COMPLIANCE for security: a daily message about a person's unpaid days is personal data on a lock screen of a possibly shared phone. Needs the security engineer on the wording of any SMS or WhatsApp text.

## 8. Not in this slice (for Surbhi to decide)

- A "why was I held" explanation beyond the existing line.
- A sign-in count or "never opened the portal" list for HR (useful for the experiment; reading it is a decision).
- Auto-release at the deadline. **Refused:** a held day is released by a person, never by a clock.
- A CXO figure for held days.
- ALV-651 (punches that never pair) and what the supervisor list should show for them.

## 9. Subtract pass

Removed from my own list: a Hindi variant of every screen; a calendar view of held days across months; a per-manager "cleared" score (a ranking); a second bell group for held days (one standing notice does it); an "I will fix it tomorrow" snooze (a dismissible task is a badge that clears itself, ux-learnings 083). Kept only ideas whose job a person cannot do today.

## 10. Where the earlier screens contradict the new rule

- Slice 085's brief refused "a reminder-and-nag loop"; slice 086's AC-62 says no reminder exists. Surbhi reversed both for the reminder on 11 Dec. The rest of AC-62 (no per-manager count, no "who forgets most" view, no ranking) **is not reversed** and still binds this slice.
