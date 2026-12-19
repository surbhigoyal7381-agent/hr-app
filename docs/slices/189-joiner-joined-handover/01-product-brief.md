---
slice: 189-joiner-joined-handover
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-19
status: draft, for Surbhi's decision
risk tier: 1 (creates a personal record, holds CV and offer letter, notices to everyone)
---

# Slice 189 brief: "Joined" hand-over, welcome, colleague notes

**What I read:** `01a-ux-opportunities.md`, `07-devops-inputs.md` §1, `product-context.md`, the notes on D-8 in `home_api.py:44-50` and `:706-722`. **Not checked:** the checkout against `origin/dev` (I have no shell; the worktree was cut from `origin/dev` b0553902 per your note). No running screen. Whether Frappe HR's own "Employee Onboarding" has a "joined" step (the word turns up only in 6 portal files, none a joined step I read). Competitors are from 01a (vendor pages, read 19 Dec 2026), not trials.

## Bad news first

1. **Her "Joined" tap reverses a written rule.** Today HR creates the Employee. The code says there is "no endpoint that creates one" (slice 082/100 rule, per 01a). A manager has no right to create an Employee. The tap would need a narrow server step. That is a Tier 1 decision and it is hers.
2. **"Current date as joining date" can leave a pay gap.** Agreed Monday, tap on Thursday: Monday to Wednesday have no attendance and no pay.
3. **The starting password must not reach the manager.** Making the login also makes a password and a WhatsApp message. HR sees it once today.
4. **The "who joined" card for all staff is the one thing slice 002 refused to build** (D-8: "may somebody decline?"). Her new line does not answer it.
5. **Email is muted, and DTC has no mailbox.** "Notified" can only mean in-portal. (Memory notes, not re-checked.)

## 1. Job to be done (her words)

> "When HR generates the new joiner's access, they enter the agreed joining date, reporting manager, CV and offer letter. The manager sees 'joining soon' and presses **Joined**. The Employee record is made, linked, documents copied. Payroll, leadership and HR are told. The new joiner sees a welcome for at least a week. Everyone sees who joined and can send a welcome note."

Personas: **HR Manager** (fills the block, owns the login message), **Reporting manager** (presses Joined), **Payroll / leadership** (are told, have a task), **New joiner** (welcome card). Others: **CXO** gets one line "3 joined this week". **Ordinary employee** is untouched in slice A; gets the colleague card in slice B.

## 2. Current pain (story, no data)

[Proven in 01a] Nobody tells the manager a person is coming. Nobody tells payroll a person has arrived. HR holds it in her head, then makes the Employee on Desk. [Inferred] The usual result: attendance and bank details are chased on WhatsApp in week two. I have no count of how often. **Baseline unknown, measure first.**

## 3. Competitors (whole product; read from 01a, 19 Dec 2026, vendor pages)

| Area | What they do | We do |
|---|---|---|
| Manager confirms arrival | Keka: "Mark as No Show" in New Joiners (actor not stated). Rippling: alert if onboarding not done by start date. Others: none found. **Nobody found has "manager presses Joined and the Employee is made".** | New. Needs a decision (D1). |
| Team told | Rippling: template message to manager and team. Keka: tasks to stakeholders. Zoho: welcome feed or Company Wall post. | A task per team with a Done tap, in the portal. |
| New joiner welcome | Workday: Home worklet at every sign-in. Darwinbox: welcome page. | Welcome card on Home for 7 days, hide button. |
| Colleague welcome | Zoho: automatic wall post and a New Hires page, no say for the joiner. **No private colleague note found anywhere.** | Slice B. Joiner opts in. |

**We will deliberately NOT do:** a mail to staff (muted here); a public wall the joiner cannot refuse (Zoho); a "40 of 90 said hi" counter (shames the rest); a blocking pop-up; nagging the new joiner for what HR owes; a manager "first week checklist" (not asked).

## 3a. Three ways, and what I propose

- **Conventional:** a new "Onboarding" module with stages, tasks, templates. Rejected: that is Keka's race (context §6 item 10).
- **Better:** reuse what exists. Two fields and an upload block on the invite; one "Joining soon / Joining today" row in Home's Pending area (the 083 pattern); tasks in "Waiting on me"; one new notice kind. **Proposed.**
- **Reimagined:** no HR form at all; the offer-accepted event feeds everything. Not possible here (no recruitment app, Alvora Hire is a separate repo).
- **Could we not build it?** Partly. The Employee step and the link already exist. What is truly missing is *telling people*. That is the heart of the slice.

**Cost-ladder rung:** customisation of existing doctype and portal pieces (fields, one Pending part, one notice kind, one card). No new app, queue, worker or DocType (DevOps §1: nothing new to run). A new DocType for notes was rejected: `Notification Log` does the job.

## 4. Kano and demand

- **Manager "Joined" plus team tasks:** Performance, **proxy**. Rippling and Keka both ship a version; nobody found ships ours exactly.
- **Welcome card for the joiner:** Attractive, **proxy** (Workday does a version; nobody found in the Indian mid-market set).
- **Colleague notes:** Attractive if opt-in; **Reverse risk** if forced or counted. **Proxy.**
- **Demand evidence:** **seen = one source: Surbhi's own request, 19 Dec 2026.** No customer, ticket or demo note. [Needs validation] Ask one HR contact at DTC or Grace whether payroll is chased today. That would change "Performance" to "Must-be" or to "Indifferent".

## 5. Persona enhancements (portal)

| Persona | Enhancement | In slice A / B / later / no | Why |
|---|---|---|---|
| HR Manager | "Joining" block on the invite (date, manager, CV, offer letter, optional others). "Make the sign-in" stays off, with the reason in words, until filled | **A** | Her first sentence |
| HR Manager | "Joining on 22 Dec, reports to Sakshi" on the row; "Joined, login not sent" task | **A** | Keeps the password away from the manager |
| Reporting manager (phone) | Pending row "Joining today: Anil Kumar, Packer" with **Joined** and **Did not join**; one confirm sheet | **A** | Her request; no-show is the honest other end |
| Payroll | Task "Create attendance and bank details for Anil Kumar", stays till Done | **A** | Her request |
| Leadership | One Home line "3 joined this week", names on one tap, not a task | **A** | Her request |
| New joiner (frontline, phone) | Welcome card, top of Home, 7 days, "Hide this" | **A** | Her request |
| All employees | "New colleagues" card + "Say welcome" notes | **B** | D-8 and audience open |
| Joiner | Opt-in tick "Tell my colleagues I have joined" | **B** | D-8 |
| Hindi text | Both languages | **Later** | Hindi is not live (ALV-462) |
| Photo on the colleague card, "first week" checklist, next-day reminders to the manager | | **No** | Not asked; nag; privacy |

## 6. The WOW

On the manager's phone, 22 Dec, the first thing on Home, above Notices:

> **Joining today: Anil Kumar, Packer, Noida.**  [ Joined ]  [ Did not join ]

Tap Joined, the sheet says: *"Anil Kumar started on 22 Dec? Payroll and HR will be told. [Yes, he started] [Back]"*. Then: *"Done. Payroll, HR and leadership have been told."* The row goes away. Anil opens his phone and sees: *"Welcome, Anil. We are glad you are here."* The manager did two taps and chased nobody.

## 7. Thin slice

**Recommend: split into two slices.**

**Slice 189 (A):** HR block on the invite; Joining soon / today row for the manager; Joined and Did not join; HR task for the login message; Payroll and HR tasks; leadership line; joiner's welcome card.
**Slice 190 (B):** the all-staff "New colleagues" card, the opt-in tick, welcome notes. *Why split:* B carries the privacy decision (D-8), the audience, the abuse rules and the busiest data (500 rows). A can ship without it and stand alone: every person in A has a complete outcome. B shipping first would be a card with no one to fill it.

| Pile | Items |
|---|---|
| Needed to validate now | HR block; manager row and Joined; one task for Payroll/HR; welcome card |
| Needed before it ships | Press-twice lock (OPS-1); documents stay private (OPS-3); manager never sees CV, offer letter or password; stale-row message; Did not join |
| Later | Hindi; leadership line detail by branch; B entirely |
| Not doing | Email; realtime; new notes DocType; photos; reminders; counters |

**Out of scope for A:** colleague card, notes, joiner tick, anything for people other than the five above.

## 8. Run-side reality (DevOps §1)

Nothing new to run. In-portal only. One shared read for the colleague card (B), per-person rows only for manager, payroll, HR, joiner. Copy of 12 files may miss the 500 ms budget: measure on the local bench; move only the copy to the existing queue if it does. Migrate rehearsal needed (new fields).

## 9. Success measures (all baselines unknown; measure first)

| Measure | Target | How |
|---|---|---|
| Employee exists within 1 working day of the joining date | 90% | joiner row vs Employee creation date |
| Payroll task done within 2 working days | 90% | task closed date |
| Duplicate Employees from a double press | **0** | test plus count query |
| Welcome card hidden before day 3 (a sign it annoys) | under 30% | the stored hide switch |
| *(B)* Notes marked "report" | under 2% of notes | report button count |

No logins or page views.

## 10. Thriving-workplace lens

- **Engagement:** joiner feels expected on day one. Yes.
- **Collaboration:** payroll and manager see the same fact at the right moment. Yes.
- **Inclusiveness:** phone-first, plain words. Hindi missing; a joiner with no phone sees nothing (HR says it aloud).
- **Transparency:** manager sees the person's name, role and date only. Never CV, offer letter or pay.

## 11. Regulatory read (I am not a lawyer)

1. **Regime:** DPDP (personal data, offer letter holds pay). Employment law: none new.
2. **Whose duty:** the customer's, as employer. We help: documents stay private, role-limited, retention stated.
3. **New:** HR collects CV and offer letter earlier; a manager can trigger creation of a personal record; (B) names shown to colleagues.
4. **Honest downside:** if the front page said "managers can create employee records, and all staff are told who joined", we would defend the first only with the narrow step and a log; the second only with the joiner's say. ⚠ COMPLIANCE: Surbhi accepts the risk by name (she is the interim owner); security engineer sets the requirements.

## 12. Decisions for Surbhi

Each is her call. "Her words" = what she wrote. Rec = my recommendation.

| # | Conflict | Option 1 | Option 2 | Rec |
|---|---|---|---|---|
| **D1** | Who makes the Employee? Her words: manager's tap does. Code rule: no endpoint creates one; HR does. | **(b) Her words.** Tap makes the Employee through a narrow server step (reverses 082-SEC-3; Tier 1; logged; refuses a second press). Risk: Employee may need fields beyond the nine the joiner gave (not checked). | **(a)** Tap records "Joined" and tells everyone; HR's existing step, now one click from a task, makes and links the record. No permission change. | **(a) first.** Everything she listed works except the automatic creation. If she wants (b), it is the same slice with more security work. **Her call; I am not overruling her.** |
| **D2** | Joining date. Her words: current date. Risk: pay gap if tap is late. | Today's date at the tap. | Confirm sheet pre-fills the agreed date; manager may pick any day from agreed date to today ("when did he start?"). Button appears only from the agreed date. | **Option 2.** Same as hers when tapped on the day. |
| **D3** | Password. | Manager's tap triggers login and shows it. | Manager never sees it; HR gets a "send login message" task. | **HR.** |
| **D4** | Payroll and Leadership: who? No such roles per company at DTC (payroll holds HR Manager). | Named people per company, chosen by HR. | Payroll and HR = the company's HR Managers; leadership = the existing leadership role (name **not checked**), one line, no task. | **Option 2**; tell me the role names. |
| **D5** | Who sees CV and offer letter (offer letter holds pay)? | HR roles only; manager sees neither, not even a file name. | Manager too. | **HR only.** Copied to Employee under slice 100's rules (per-type rule for these two **not checked**). |
| **D6** | No-shows: her words have no "did not join". | Add **Did not join** button; HR can also cancel. | None; row stays forever. | **Add it.** |
| **D7** | Welcome card "at least a week": from when? | From the Joined tap, 7 days, hide button (stores only the hide). | From the agreed date. | **From the tap.** |
| **D8** | D-8: may a joiner decline being announced? (B) | Joiner opt-in tick, never pre-ticked. | Opt-out tick. | **Opt-in.** Blocks all of B. |
| **D9** | Audience of "who joined" (B). Her words: all employees. | Same company and branch (like birthdays). | Whole company. At a small branch the joiner is a spotlight. | **Branch.** Narrowing later is a privacy incident; widening is easy. |
| **D10** | Split into A and B? | Yes. | One slice. | **Split.** |

## 13. Persona scenarios

"Ask" = needs Surbhi.

**Cross-functional impact**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| Manager presses late; payroll month closed | Payroll | Pay or attendance gap; money, medium | **Ask** (D2) |
| Reporting manager is changed or leaves before the date | Manager, HR | Row sits with the wrong person; medium | **In:** row follows the Employee's current manager; if none, goes to HR |
| HR and manager both act (double Employee) | HR | Worst case, irreversible | **In** (lock, test presses twice) |
| Joiner never submitted the form | HR, manager | Nothing to copy | **Ask** (what should Joined do?). Rec: tap still records arrival; HR finishes |
| No-show | Manager, HR | Row stuck; low | **In** (D6) |
| Document copy fails midway | HR | Employee made, files missing; medium | **In:** say which file failed; HR retries |
| CV and offer letter after the 45-day erase | HR | Copy on the Employee stays; retention rule per counsel | **Ask** (OPS-9) |
| Multi-company: card or note crosses company | all | Privacy; high | **In** (OPS-7) |

**Persona usage bias**

| Scenario | Persona | Effect | Call |
|---|---|---|---|
| Manager only uses the phone and never opens Home on the day | Manager | Missed; row persists, counts on the badge | **In** |
| Manager with 40 reports, 6 joiners in one week | Manager | Needs short rows; low | **In** |
| HR enters 10 joiners in a bulk week | HR | Block must be quick; one date and manager per row | **In** |
| CXO looks once a month | CXO | One line "joined this month", not tasks | **In** |
| Joiner has no smartphone | Joiner | Welcome never seen | Accept, HR says it aloud |
| Hindi-first joiner sees English | Joiner | Welcome not understood | **Later** (ALV-462) |
| Payroll person marks Done without doing it | Payroll | Nothing checks; low | Accept |

**Persona psychology**

| Scenario | Persona | Effect | Call |
|---|---|---|---|
| Manager fears pressing Joined "creates" something they will be blamed for | Manager | Avoids tap; wording says "Anil started" | **In** (wording) |
| Manager sees offer letter or pay | Manager, team | Fairness damage; high | **In** (D5) |
| Joiner feels announced against will | Joiner | Trust loss; high | **Ask** (D8, B) |
| Joiner sees a "welcome" from HR automatically and it feels cold | Joiner | Low; the words are plain, not gushy | **In** |
| Notes become a popularity test, or a spam wall | Joiner, staff | Shame or noise; medium | **B** only: one note each, name shown, no counters |
| A colleague who does not send is judged | Staff | Pressure; no one but the joiner sees who sent | **B** |
| Payroll tasks read as "HR is checking me" | Payroll | Low; tasks are theirs, not scored | **In** |

## 14. Flowchart (functional scenarios, plain words)

```mermaid
flowchart TD
  A[HR fills the joining block: date, manager, CV, offer letter] --> B{CV and offer letter both there?}
  B -- No --> B1[HR cannot make the sign-in. The screen says what is missing]
  B1 --> A
  B -- Yes --> C[HR makes the sign-in. HR sees the password once and sends it]
  C --> D[Manager sees Joining soon, no button]
  D --> E{Is it the joining day yet?}
  E -- Not yet --> D
  E -- Yes --> F[Manager sees Joining today with Joined and Did not join]
  F --> G{What does the manager do?}
  G -- No answer for days --> G1[Row stays and counts on the manager's badge. HR sees Overdue on the joiner's row]
  G1 --> F
  G -- Did not join --> H[HR is told. Nothing is made. HR can cancel or set a new date]
  G -- Joined --> I{Has someone already marked this person?}
  I -- Yes --> I1[Screen says who did it and when. Nothing new is made]
  I -- No --> J[Manager confirms the start date: agreed date up to today]
  J --> K{Did the joiner send the form?}
  K -- No --> K1[Arrival is recorded. HR gets a task to finish the details]
  K -- Yes --> L[Employee record is made and linked. Documents are copied]
  L --> M{Did every document copy?}
  M -- No --> M1[HR is told which one failed and can retry]
  M -- Yes --> N[Payroll, HR and leadership are told]
  N --> O[HR gets task: send login message]
  N --> P[Payroll gets task: attendance and bank details]
  P --> Q{Payroll ticks Done?}
  Q -- No answer --> Q1[Task stays on their list. After 3 days HR sees it]
  Q -- Yes --> R[Task closed]
  N --> S[Joiner sees welcome card for 7 days]
  S --> T{Joiner taps Hide?}
  T -- Yes --> T1[Card goes and stays gone]
  T -- No answer --> T2[Card ends on day 8]
  R --> U[Slice B: does the joiner agree to be announced?]
  U -- No or no answer --> U1[No colleague card. Nothing else changes]
  U -- Yes --> V[Colleagues on the same branch see the name. Each may send one short note]
  V --> W{Does the joiner want notes?}
  W -- Stop --> W1[Notes switched off]
  W -- Report a note --> W2[HR is told and may hide it]
  W -- Reads them --> W3[Notes appear as one grouped line]
```

(Slice A ends at the welcome card; B starts at "Does the joiner agree".)

## 15. Risks and kill criteria

**Risks:** double press (OPS-1); pay gap (OPS-2); documents public (OPS-3); notice text naming a person or file (OPS-4); in-portal not seen (OPS-5); notes spam (OPS-6); wrong company (OPS-7); Employee save fails on missing fields if D1 is (b) [not checked]; copy misses 500 ms budget [inferred].

**Kill criteria:** stop if (a) any duplicate Employee appears in testing or use; (b) a manager can see a CV, offer letter or pay in any screen or notice; (c) a reader of the brief cannot name who makes the Employee (D1 unresolved); (d) after two weeks live, under half of due rows are pressed within 2 days (the row is being ignored; the idea is wrong, not the wording); (e) any joiner is announced without their tick (B).

## 16. Subtract pass

Removed: any new settings screen for audience, a notes DocType, reminders, a first-week checklist, photos, a separate "Joining soon" page. Nothing else.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| D1 to D10 above | Surbhi (D1, D5, D8, D9 with `hrms-security-privacy-engineer`) | Spec: D1, D2, D4; slice B: D8, D9 |
| Role names for payroll and leadership per company | Surbhi | D4 |
| Does the Employee save need fields beyond the nine? | Engineer | D1 option (b) |
| Do HR's CV and offer letter follow the same retention as the joiner's? | Counsel via Surbhi | Switch-on |
| Per-tenant payroll cut-off day | Surbhi | Late-press warning wording |

## Assumptions

- [ASSUMPTION] "Payroll team" = the company's HR Managers where no payroll role exists.
- [ASSUMPTION] The joiner's agreed date is entered in the future, not backdated.
- [ASSUMPTION] Email stays muted; in-portal is the only channel.
- [ASSUMPTION] DTC has about 500 staff in five branches (memory note, not re-checked).
- [ASSUMPTION] Kano classes are proxy; demand is one source, Surbhi's.

## Her answers so far (19 Dec 2026, in chat)

- **D4:** "there is a role call Leadership". The role exists in the code (`people_trends.py:37` `ROLE = "Leadership"`; `attendance_analytics.py:80`). Leadership = users holding that role, within their own company.
- **D6:** her worry, in her words: "the branch manager might be clicking it too soon. It might be that the employee couldn't join the same day due to any reason and the joining date hasn't been communicated to the manager." Proposed answer (awaiting her yes): the manager's second button is **"Not here yet"**, not "Did not join". It cancels nothing; the row stays, HR is told, and only HR can set a new date or mark a real no-show.
- **CV and offer letter retention:** "same as other document uploaded by the new joiner". So: if the person never joins, they are erased on the joiner's document clock (45 days, `alvoraa_joiner_document_days`, decided 16 Nov 2026); if they join, the copy on the Employee is kept like the employee's other documents.
- **Payroll cut-off:** she asked for a plain explanation. Proposed: no new cut-off setting; warn HR when the start date falls in a month whose salary slips already exist (awaiting her yes).

## Her decisions (19 Dec 2026, in chat) — brief approved: "build this"

- **"Not here yet"** replaces "Did not join": **yes**. **Payroll warning** instead of a cut-off setting: **yes**.
- **D1: (b), the Joined press makes the Employee record.** This reverses the slice 082/100 rule that only HR creates an Employee. It needs a narrow server step with its own permission checks (security requirements in 01c).
- **D3 changed:** the manager generates the WhatsApp login message with the temporary password. Her reason: "it is a temporary password, which the employee will anyways reset otherwise he won't be able to access the application so its ok." Code read (not tested): the starting password has an expiry (`joiner_login.py:203-212`), and a first-sign-in lock makes the person choose their own (`:724-735`).
- **D2, D5, D7, D8, D9, D10:** her answer was "all ok". The start date is filled in with the agreed date, and the manager can pick a date up to today. The CV and offer letter are for HR only. The welcome card shows for 7 days with Hide. In 190, the joiner opts in, and the announcement goes to their branch. The work is split into 189 and 190.
- **D4:** the Leadership role. **Retention:** the same as the joiner's documents.
