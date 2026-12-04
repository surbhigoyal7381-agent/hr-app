# 095 Employee loans - UX design (v2: v1 plus notifications and the approver setting)

Author: `hrms-ux-designer`, 4 Dec 2026. **Risk tier 1** (pay, money, personal pay data). Mode: design.
Prototype v2 (two files, script not inline): `docs/slices/095-employee-loans/prototype-v2/index.html` + `app.js`. v1 screens are kept; v2 adds the notification screens, the approver setting and two Ask variants. Earlier: `prototype-v1.html` (every name and figure is tagged Sample). **Not published: this run had no Artifact tool, so the session that ran me must publish it (private) and give Surbhi the link.**
Labels: **proven** = read this session · **inferred** = my reasoning · **not checked**. Marked `[ASSUMPTION]` where a guess travels.
Read: checkout `/Users/mac/hr-app` (HEAD as given). **Not looked at: the running portal.** I read the Request Advance panel in code (`templates/includes/ess/parts/requests.html` lines 92-122, proven) and the design tokens (`templates/includes/design_system.html`, proven). No login, no tenant, no screenshot. The prototype draws a design; none of it is built.

## Bad news first

1. **Nothing in our code says who "the owner" is.** I searched `alvoraa_portal/alvoraa_portal/*.py` for "company owner", "is_founder", "CXO", "Alvoraa Owner": the only hits are two comments in `goals_api.py` (lines 563, 594) about the owner's goal. I did not search JSON role files or the database. So the owner must be named on purpose (section 3). ⚠ DECISION.
2. **The founder rule "no accept or decline by the employee" means a person can be given a smaller loan than they asked for and has no say.** That is a debt on their pay they did not agree to at that amount. I drew it as decided and flagged it (⚠ D-5).
3. **For a company that pays outside Frappe (DTC), the screen cannot honestly say "taken from your salary"** because nothing takes it. I worded the repayment page so it is true either way (section 5.9) and flagged it (⚠ D-6).

## 1. Frame

An employee, often on a phone, a few days before a big expense, wants to know how much they can ask for and what it costs each month. Then the owner decides in one screen. HR sees what is open and what it does to the deduction.
**Serves:** Employee (main), owner (approver), HR Manager.
**Left out on purpose:** line manager (not an approver; sees nothing about loans, which is the privacy rule), CXO tile (later, per brief).
**What changes for CXO / HR / Employee:** CXO who is the owner gets one new approval card. HR gets an open-loans list and one settings card, and loses nothing. Employee gains a loan page. **One-way rule check:** nothing here makes the owner's or HR's life easier by hiding a number from the employee. The employee sees limit, monthly cost, the owner's note and the plan.

## 2. Reuse (cost ladder, brief section 6)

Rung 5 in the brief (new DocType). On the **screens** I stay on rung 3 or lower: the form is the Request Advance panel's shape (card, two boxes, one button, `form-err` under a box, a `send-fail` line for a failed send); approval lives in the Inbox "Waiting on me" pattern (ux-learnings, pattern "Bell plus Inbox"); settings is one card on the existing organisation settings, not a new page. No new component. The only new thing is a **live line** under the amount box, which the existing form lacks.
**Entry point:** one new line "Loan" in the Pay group of the menu, next to Request Advance, **shown only if the company's loan policy is on** (same rule as `features.advance_request`, hr_api.py lines 1726-1730, proven in the 01a scan). No greyed line.

## 3. How the owner is identified, and when not set (⚠ D-1)

| | |
|---|---|
| Recommendation | One person, picked by HR in the loan settings card: "Who approves loans". The text beside it says: the company owner, not HR, not a line manager. |
| Why not work it out automatically | "The person at the top of the org chart" may be nobody or several people. A wrong guess sends a debt request to the wrong person with no error. [ASSUMPTION: DTC has one top person; not checked.] |
| Not set | **Loans cannot be switched on.** HR sees "Loans cannot be switched on yet. Choose who approves them first." and the Save button is disabled with that reason beside it (prototype: HR, settings, owner not set). Staff never see a form that goes nowhere. |
| Owner removed later (left, login off) | New requests pause. Staff see "You cannot send a loan request right now ... Please ask HR" with a copyable message for HR (prototype: Employee, owner not set). Loans already running keep deducting. Waiting requests move to whoever HR picks next. |
| Owner asks for a loan | The owner cannot approve their own loan (same rule as "the raiser cannot approve"). **Who decides is not settled.** ⚠ D-2. Options: (a) a second named person, (b) HR approves only the owner's request, (c) the owner is not eligible. I recommend (b), the smallest, because HR already holds the open-loans list. Needs Surbhi. |
| Who sees a request | Owner: amount, reason, limit, other loans. **Not** pay. HR: only after approval, no reason. Manager: nothing. |

## 4. Findings (kept short; one new feature, so mostly decisions)

| ID | Impact | Kind | Size | Severity | Finding |
|---|---|---|---|---|---|
| L1 | High | Fix | S | P2 | Today's advance form shows no limit and no repayment (proven in code). The loan form shows both before the person types. |
| L2 | High | New | M | P1 if missed | Server must re-check the limit at **approve** as well as at ask. The owner's screen shows "limit changed" (prototype). |
| L3 | High | New | S | P2 | No-salary staff under a % limit get an honest page, never ₹0 and never "no limit". |
| L4 | Medium | New | S | P3 | A failed send keeps what was typed on screen, says "it may have gone through" and points to Your loan before a second send. Nothing is stored on the device (shared handsets). |
| L5 | Medium | Keep | S | - | Request Advance stays as is. Two ways to borrow is confusing: ⚠ D-7. |
| L6 | High | New | S | P2 | A rounding rule that payroll can reproduce: equal EMIs, last one takes the difference (₹10,000 over 6 = ₹1,667 x 5 + ₹1,665). Shown in words on the form. |

## 5. Screens (exact words; the prototype has all of them)

Words rule: "EMI" appears with its meaning ("the fixed amount you pay each month") on the repayment page; elsewhere "a month". No jargon. English only: Hindi is not wired today (585 users on `en`, memory note, not re-checked), so Hindi copy is **not in this slice**. Hindi runs about 30% longer: the phone layout is one column and has no fixed-width cells, so it will wrap, but I did not test it. [not checked]

**5.1 Policy off** (Employee). Pay menu has no "Loan" line (not greyed). If the address is typed: "Loans are not set up at your company. ... you can use Request Advance in the Pay menu, or ask HR." One button "Go to Pay".

**5.2 Ask: fixed limit.** Order: limit first, then boxes, then the live line.
- Limit card: "Your limit / You can ask for up to ₹20,000". "How is this worked out?" opens: "Your company lets every member of staff ask for up to ₹20,000. You have no other loan, so all of it is open to you. You pay it back over 6 months, with no interest and no extra charge."
- "How much do you need? (₹)" whole rupees, 16 px, numeric keypad.
- Live line before anything is typed: "Type an amount to see what you will pay each month." After: "If approved as asked: ₹2,500 a month for 6 months. Taken from your salary, starting with your January 2027 salary. No interest. Nothing else is charged. The owner may approve less; you will see the final amount here." For an amount that does not divide evenly: "₹1,667 a month for 5 months, then ₹1,665 in the last month".
- "Why do you need it?" with the line: "The owner reads this. HR and your manager do not. Write only what you are happy to share."
- Button: "Send to Rajesh Malhotra" (the owner's name). Never greyed: an empty box moves focus to it and says why.

**5.3 Ask: percentage limit.** Same, with the "How is this worked out?" sentence: "Your company lets staff ask for up to 15% of a year of their pay. A year of pay is your monthly basic pay on file times 12. ... We never show your pay on this screen."
**Does showing "up to ₹X" reveal salary?** Only to the person whose salary it is, who already knows it. The screen never prints the pay or the sum. I recommend showing it. The one risk is a shared phone: nothing is kept on the device. This answers the brief's open "should know" (⚠ D-8, for Surbhi to confirm).

**5.4 Above the limit.** Under the box, in text with a role of alert: "₹25,000 is more than the ₹20,000 you can ask for. Ask for ₹20,000 or less." The same sentence is used on send. The number comes from the same function as the limit line (checklist: hint and refusal must agree).

**5.5 No pay on file, % limit.** No form. "We cannot work out your limit yet / Your company sets the loan limit as a share of your yearly pay, and your pay details are not on file. Nothing is wrong with your account. HR needs to add your pay details first." Button "Copy a message for HR" and the message shown. HR's matching place: the settings card says "25 of 440 staff cannot ask ... See the 25 names" (checklist: a "needs review" label needs a place for the person who can fix it). ⚠ D-3 below.

**5.6 Already has an open loan.** "You already have a loan / You can have one loan at a time. You still owe ₹6,666. The last instalment is in June 2027. After that you can ask again." Button "See Your loan". A request waiting for the owner counts as the open loan (the pending screen says so).

**5.7 After sending.** Page "Your loan": "Your request: Waiting for Rajesh Malhotra. You asked for ₹15,000 on 4 Dec 2026. If approved as asked: ... 1 Sent. 2 The owner decides. They may approve a smaller amount and will say why. 3 Instalments start with your January 2027 salary." Status is a word in a chip, not colour alone.

**5.8 The answer.**
- *Approved less:* "Approved: ₹10,000. You asked for ₹15,000. Rajesh Malhotra approved ₹10,000. Note from Rajesh Malhotra: 'Balance from next quarter.' You will pay ₹1,667 a month for 5 months, then ₹1,665 in the last month." Plus: "Look at the amount. It is less than you asked for. If you do not want this loan, tell HR before January 2027." (the workaround for ⚠ D-5)
- *Approved as asked:* same page, "No note."
- *Rejected:* "Not approved ... Reason from Rajesh Malhotra: '...'. Nothing will be taken from your salary. You can ask again whenever you want." Button "Ask again". No cooling-off period.

**5.9 Repayment progress.** "You have paid back ₹3,334 of ₹10,000" with a bar **and** words "2 of 6 instalments taken. You still owe ₹6,666." A table where each row carries its own verb (P11): "Jan 2027 · ₹1,667 · Taken from your salary", "Mar 2027 · Due this month", "Apr 2027 · Will be taken from your salary", "Jun 2027 · ₹1,665 · Last one: will be taken...". Footer: "An instalment counts as taken when your salary slip for that month is final. On your payslip it shows as 'Loan EMI'. EMI means the fixed amount you pay each month. No interest." The "as on" date is printed (checklist: every figure shows its date). For a company with no salary slip run, "taken" would be untrue: ⚠ D-6.

**5.10 Owner: waiting list** (Inbox "Waiting on me"). Row: person, role, amount asked, date, button "Decide". Line: "Only you, as the company owner, see loan requests and the reasons. HR sees the loan only after you approve it. The person's manager never sees it."

**5.11 Owner: decide.** Shows asked amount, their limit, other loans, their reason. **No pay.** Then: "Amount you approve (₹)" prefilled with the asked amount; above it: "You can approve up to ₹15,000, the amount asked. A larger amount cannot be approved." A live line: "Anita Rao would pay ₹1,667 a month for 5 months, then ₹1,665 in the last month from the January 2027 salary." "Note for Anita Rao (needed if you approve less than she asked)": the box is always on the page (checklist: a field shown only when a condition is true has no way in). The button reads "Approve ₹10,000" and changes with the box. One decline, a quieter red outline "Reject this request", opens a sheet: "She will see your reason. Nothing is taken from her salary. She can ask again." Reason required.
- *Limit changed since asked:* "Her limit has changed since she asked. It is now ₹12,000 (it was ₹20,000). You can approve up to ₹12,000." Reason for the change is not shown.
- *After deciding:* "Done. Anita Rao will see your decision and your note ... HR now sees this loan."

**5.12 HR: open loans.** Table (phone: person, approved, left to pay; the rest drops under it). Columns: person, approved, left to pay, taken "2 of 6", next EMI, **Deduction** ("On salary slip" or "Add by hand: no slip run"), "Stop". Line: "1 request is waiting for the owner. Reasons and amounts asked are not shown to HR." Below, a drawn row of the Salary Components and Workings report with a **new column "Loan EMI" beside "Other deductions"**, not inside it (⚠ D-9; the report's real columns are not checked by me).
Stop a loan: sheet "Stop Anita Rao's loan? This stops all future deductions. She still owes ₹6,666 and this screen does not collect it. Her next salary slip will not have the EMI. Any draft slip is rebuilt." Choice list for the reason (paid early, left the company, entered by mistake, other), the person can read it. Buttons "Stop this loan" (red outline) and "Keep it running" (equal weight is wrong here: stop is the quieter one).

**5.13 HR: settings** (one card). "Staff can ask for loans" switch (off: "nobody sees the Loan menu line. Loans already running keep running"). "Who approves loans". "Most a person can ask for": fixed amount **or** share of a year's pay (one mode, the other box not shown). "Number of monthly instalments (EMIs)": "One number for every loan. Changing it affects only loans approved after the change." A **preview from the same function the portal uses**: "A person on monthly basic pay of ₹12,000 (Sample) could ask for up to ₹21,600, repaid as ...". Save button names the effect: "Save: loans on for all 440 staff".

## 6. Open points (all ⚠ DECISION)

| ID | Decision | Options | Recommendation | Owner | Blocks |
|---|---|---|---|---|---|
| D-1 | How the approver is identified. **Changed 4 Dec 2026 (Surbhi): it is a setting, not fixed to the owner.** See section 10 | Named person (owner default) / anyone with a role / the person's reports-to manager | All three, named person recommended and default | Surbhi | Settings card, approval routing |
| D-2 | Owner's own loan | (a) second named person (b) HR decides (c) owner not eligible | (b) | Surbhi | Owner's own request screen |
| D-3 | No salary on file under a % limit | (a) refuse with a clear message (b) HR sets a personal fixed limit for them (c) company uses a fixed limit | (a), and DTC uses (c). Drawn as (a) | Surbhi | Screen 5.5 |
| D-4 | **First EMI start: SETTLED by Surbhi, 4 Dec 2026** ("first EMI from the month after approval") | The salary of the month after approval. Drawn that way everywhere. It still assumes the company pays the money out before that salary; the system does not move money. | Settled | - | Nothing |
| D-5 | Employee cannot refuse an approved lower amount | (a) as decided (b) add one "Accept / I do not want this" step | **Needs counsel (⚠ COMPLIANCE):** a pay deduction normally needs the employee's written consent. If counsel says it does, (b) is required. Drawn as (a) with a "tell HR before January" line | Counsel / Surbhi | Release, not design |
| D-6 | A company that pays outside Frappe (DTC): who marks an EMI taken | (a) slip final (b) HR ticks it in the open-loans list | (a) where slips run; for no-slip companies the word is "Due" and HR ticks it. Needs the analyst | `hrms-business-analyst` | Screen 5.9, 5.12 |
| D-7 | Two ways to borrow: Request Advance and Loan | (a) both for now (b) hide Advance where loans are on | (a), measure first | Surbhi | Menu |
| D-8 | Show "up to ₹X" under a % limit | show / show only a refusal | Show (5.3) | Surbhi, security | Limit card |
| D-9 | EMI in the report: own column or inside "Other deductions" | own column | Own column | Surbhi | Report |
| **D-10** | **Balance at exit** | (a) show the balance only on the exit sheet (b) recover it from final pay (c) HR stops it and decides case by case | **⚠ COMPLIANCE (Payment of Wages Act, recovery from final settlement): counsel first.** Drawn: HR "Stop this loan" says the screen does not collect the rest. I recommend (a) until counsel answers. | Counsel / Surbhi | Exit flow; not in this slice's screens |
| D-11 | Rounding | last EMI takes the difference | as drawn | Analyst | Form words |

## 7. States, privacy, NFR and accessibility

- **Loading / failed:** a skeleton within 300 ms and a "Try again" after a timeout (nfr-budget numbers: not re-read this run, so quote them from the file when the analyst builds). Failed send: "Not sent... It may have gone through. Check Your loan before you send again." with "Check Your loan" and "Try again" (checklist: a timeout is not "nothing was sent").
- **Privacy:** the reason is seen only by the owner. HR sees amounts and balances, no reason. The line manager sees nothing. No count of borrowers to anyone below owner or HR; no CXO tile now. Pay is never sent to the browser (DevOps OPS-4): the screens use only the result. Errors and logs carry the limit, never pay. No loan figure on a notification preview (shared phones) [recommendation]. ⚠ COMPLIANCE: DPDP retention of loan records and the consent notice are counsel's (brief section 12).
- **Colour:** green for approved/taken, amber for waiting/due, grey for not approved/later. **Red is never used for a loan existing.** Red is only for an error and for the two destructive buttons. Not approved is grey on purpose: it is not the person's fault. Every status carries words.
- **Phone:** 390 px one column, 48 px boxes and buttons, field text 16 px, nothing under 12 px. HR table drops columns on a phone. **I did not measure this in a browser; the prototype was only script-checked** (every screen renders with no script error). Measure before design sign-off.
- **WCAG 2.2 AA:** every box has a label, errors use role alert and move focus to the box, status is not colour alone, the sheet has role dialog and a Go back button. Escape and focus return are **not** built in the prototype; the real build must add them.

## 8. Heuristics, red-team, test plan

- **Red-team:** brand-new person (limit first); expert in a hurry (owner: one screen, button says the amount); no data (no policy, no owner, no pay); network drop (L4); not allowed (manager: no menu line, direct link gives the plain page); 100x bigger (HR list needs paging; one open loan per person keeps rows equal to borrowers). Owner switched off mid-request (waiting requests move).
- **Frontline bar:** ask in under two minutes on a phone: one number, one reason, one button. [not timed]
- **Usability test (High impact):** five staff on a real phone: (1) find where to ask, (2) say how much they will pay each month, (3) read an approved-less result and say how much they get and when payments start, (4) explain why they cannot ask when no pay is on file. Success: 5 of 5 get 2 and 3 right. Change the design if two get the first-EMI month wrong.

## 9. For the business analyst

Turn into acceptance criteria: limit shown before any box; same function for hint, refusal and server check at ask **and** approve; approved is greater than 0 and not above asked, enforced on the server; note required if less; reject needs a reason; one open or waiting loan per person (server); policy off means no menu line and the plain page by link; policy cannot be on without an approver; no pay on file under % gives no form, never zero, never no limit; EMI count copied at approval; rounding rule; first EMI month (D-4); EMI on slip (Additional Salary) and "Loan EMI" in the report; stop rebuilds a draft slip (OPS-7); reason visible to owner only; Sample data in tests only.

## 10. Who approves: a setting (Surbhi, 4 Dec 2026)

Prototype v2: HR, "Loan settings" (four screens: named person, role, reports-to manager, not set) and employee "Ask" variants for role and manager.
**Short list, kept to what the design needs.** Fieldname and role names are not read by me; the analyst confirms them.

| Choice | Who gets the request | Who reads the reason | Own request | Cost |
|---|---|---|---|---|
| **One named person** (default: the owner; recommended) | That person | That person only | If the named person asks, ⚠ D-2 (still open) | One picker |
| **Anyone with a role** (picker: HR Manager and others) | Everyone with the role, minus the person asking. First to decide closes it; the others see "Already decided by ..." | Those people, on the decide screen only. Never in the Open loans list | The person is left out of the group. If nobody is left, that person sees "Please ask HR" | One role picker |
| **The person's reports-to manager** | That manager. A manager's own request goes to their manager | That manager. **The employee is told on the form** ("Your manager, Sunil Verma, reads this. HR does not.") | Cannot happen: a person is not their own manager. No manager above: the required backup person decides | One backup picker |

Rule kept in all three: **nobody decides their own request; the reason is visible only to whoever can approve.** HR sees a loan after approval, without the reason, even when HR is the approver (they read it on the decide screen only).
Each setting screen shows a box "What this choice means": who gets the notice, who can read the reason, who sees the loan later, what happens on their own request. It updates as the choice changes. Changing the choice affects only requests sent after saving; waiting ones move to the new approver and the employee sees the new name.

**Why not more choices:** a list of several named approvers, an approval chain, amount tiers (the manager up to X, the owner above) are not asked for. They are in "Not in this slice".
**⚠ DECISION D-12 (Surbhi, `hrms-business-analyst`):** (a) with the manager choice, the manager reads the employee's reason and amount. That breaks the v1 line "your manager sees nothing". It is drawn with a disclosure on the form. ⚠ COMPLIANCE: counsel/security to say whether this is acceptable. I recommend the named person stays the default and the manager choice stays available. (b) With the role choice, the group may have only one person who then asks for a loan. Drawn: they are told to ask HR. (c) When the setting changes while a request waits, the employee is not sent a notice; they see the new name on Your loan. Recommend this.
**Employee-facing words change by choice:** button "Send to Rajesh Malhotra" / "Send to HR Managers" / "Send to Sunil Verma, your manager"; and the privacy line under the reason box says who reads it. The word on the form and the real recipient come from the same setting.

## 11. Notifications (Surbhi, 4 Dec 2026: "ensure that notifications are also added")

Prototype v2, Who = "Notifications": the event table, the bell for each person, the outside-the-portal text for each, and the channels page.
Labels: **proven** = read this session in `alvoraa_portal/` or the Dockerfile; **not checked** = not looked at.

**What exists to reuse (rung "already there", nothing new built).**
- **Portal bell and notifications page: proven.** `templates/includes/ess/frame.html` has the bell button (`mob-notif`, `toggleNotifPanel`); `public/js/ess/portal.js` line 8099 reads and marks `Notification Log`. Staff use the portal, not Desk, so this is where they will see a notice.
- **A Notification Log row of type "Alert" shows only in the bell and never sends an email (memory note, proven earlier).** So every email must be sent separately with `frappe.sendmail`, as `announcements.py` does (line 462, proven).
- **Code that already builds a bell in code, not an editable record, and picks HR by scope: proven** in `grooming.py` (`_notify`, line 840; `_hr_users_for`, line 878). Loans can follow the same pattern. Their link carries ids only, no words.
- **Email: depends on the tenant. Not checked today.** Memory says production outgoing email was muted on 19 Sep 2026, with one per-site exception, and that the first client went live in October. I did not read DTC's current site setting. ⚠ DECISION N-1.
- **WhatsApp: `frappe_whatsapp` is in the image (`deploy/Dockerfile`, lines 68-76, proven), sold as the `whatsapp` feature (`subscription.py` line 410, proven), installed only where sold. Not checked for any tenant.** It needs Meta-approved message templates. ⚠ DECISION N-2.

**Rule for all notices.** Outside the portal (lock screen, email, WhatsApp) there is only a plain sentence that something is waiting. Inside the bell there is the kind of thing, in words. **No notice anywhere has a rupee amount, a reason, a note, a limit, a salary or an instalment count.** Those live on the page the notice opens. No reminders, no repeats: a person is told once.

| # | Event | Who gets it | Channel | Bell says (signed in) | Outside says | Never contains |
|---|---|---|---|---|---|---|
| 1 | Request sent | The approver (per section 10). For the role choice, everyone in the role | Bell + email (+ WhatsApp ⚠ N-2) | "Anita Rao has sent a loan request. Open it to decide." | "You have a request waiting for your decision." | reason, amount asked, limit, pay |
| 2 | Receipt | The employee | Bell only | "Your loan request was sent to Rajesh Malhotra." | nothing | amount, reason |
| 3a | Approved as asked | The employee | Bell + email | "Your loan request was approved." | "You have an update on your loan request." | amounts |
| 3b | Approved less | The employee | Bell + email | "Your loan request was approved for less than you asked. Open Your loan to read the note." | same sentence | the note, both amounts |
| 3c | Rejected | The employee | Bell + email | "Your loan request was not approved. Open Your loan to read why." | same sentence | the reason |
| 4 | Loan approved | HR with scope over that person; not the person, not the approver | Bell + email | "A loan was approved for Anita Rao. Check how the instalments will be taken." | "You have something to check in Alvoraa." | the reason, the amount asked |
| 5 | HR stopped a loan | The employee | Bell + email | "HR stopped your loan. Open Your loan to see why." | "You have an update on your loan request." | HR's reason, the balance |
| 6 | No approver set, or the approver left | HR who can change loan settings | Bell + email, once when it starts | "Loan requests are paused. No one is named to approve them. Open Loan settings." | "You have something to check in Alvoraa." | names of staff who tried |
| 7 | Limit changed since asked | The approver, on the decide screen only | In the screen. No bell, no email | - | - | A message about it would show that pay changed |
| 8 | A month before the last instalment (optional) | The employee | Bell only | "Your last loan instalment is next month." | nothing | amount |

**Why outside text is this bare:** a lock-screen preview and a shared handset show it to anyone nearby. "You have an update on your loan request" is Surbhi's own example. The link in an email carries only the loan's number. Opening it needs a sign-in [not checked: that the portal returns to the loan page after sign-in].
**Self-notice:** nobody gets a notice for an action they took themselves (the approver gets none for event 3, HR who stopped the loan gets none for event 5).
**If email is off (DTC today, ⚠ N-1):** the bell is the only channel, and a bell reaches nobody whose app is closed. The dependable fallback is the Inbox "Waiting on me" list (v1 screen 5.10) and the employee's Your loan page, which are always correct. I recommend writing this into the release note for any tenant with email off.

**Open points**

| ID | Decision | Options | Recommendation | Owner |
|---|---|---|---|---|
| ⚠ N-1 | Is email on for DTC? | on / muted | Read the site setting, read-only, before design sign-off. Not checked by me | Surbhi / `hrms-devops-engineer` |
| ⚠ N-2 | WhatsApp for the approver | none / template message | None in this slice. Owners do read WhatsApp, so ask again after launch | Surbhi |
| ⚠ N-3 | The word "loan" on a lock screen | "update on your loan request" / "update in Alvoraa" | The first, as Surbhi wrote it | Surbhi |
| ⚠ N-4 | Last-instalment reminder (event 8) | in / out | Out. It is optional and nothing needs it | Surbhi |

**For the analyst:** one bell per recipient per event; HR list from scope, minus the requester and the decider; email sent separately from the bell (type Alert does not email); failure to notify never blocks the decision (log the loan's number only); text above is fixed, not editable per tenant; a test that no notice text contains a digit group that looks like money, the reason or the note; event 6 sent once per change, not per staff attempt; a muted tenant creates the bell and no email, with no error.

## Not in this slice
Several named approvers, an approval chain, amount tiers for approvers, WhatsApp, reminders and repeat notices, a notice when the approver setting changes, Withdraw while pending, early part-payment, skip an EMI, CXO "money lent" figure, Hindi, warnings about total deductions (counsel first), per-person limits.

## Subtract pass
Removed from the design: a "loan calculator" page, a separate approval page (Inbox is used), a cooling-off timer after rejection, a progress chart beyond one bar, an amount-change history table. Kept the "Stop this loan" action because the brief needs a cancel path that rebuilds the slip.
Removed in v2: D-4 as a decision (settled). Not added: a reminder, a digest, a notice for the limit change, WhatsApp wording. Nothing else removed.
