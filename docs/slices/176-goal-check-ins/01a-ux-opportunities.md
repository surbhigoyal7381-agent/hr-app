# 176 Goal check-ins as a recurring conversation: UX opportunities scan

**Mode:** opportunities scan (no prototype). **Date:** 13 Dec 2026. **Author:** UX designer agent.
**Risk tier (usage-discipline.md):** Tier 2 as drawn (new screens and flow, no pay effect). It becomes **Tier 1** if a check-in can change a rating or any pay figure, or if HR may read every employee's notes (who-can-see rules).
**Read this session:** `origin/dev` at `7d31e061a` (fetched 13 Dec). Everything under "Today" is **read in code, not run in a browser**. No login, no tenant and no screenshot: I did not open the local bench. `ux-learnings.md` read first.

---

## 1. Frame

A frontline employee (phone) or an office employee, and their manager, once per rhythm the company chose, talking about progress on goals, with the manager answering, and the history kept where all three parties (employee, manager, HR) can read it. In scope: employee, manager, HR Manager, CXO. Frontline-on-a-phone is the design bar for all of them.

## 2. Today (fact, read in code on `origin/dev`)

| What | Where | State |
|---|---|---|
| Check-in button on a goal row, **own goals only** (`mine` guard) | `portal.js` ~24389, `tv-icon` button, title "Log a check-in" | Icon only, no word beside it |
| Check-in modal: Note (required), % Complete (optional), Outlook "Likely to Succeed / Unlikely to Succeed" (optional) | `growth-modals.html` ~362-399, `gpOpenCheckin` / `gpSubmitCheckin` (`portal.js` ~28574-28600) | Works as a one-way note |
| Save | `goals_api.create_checkin` (~1102) writes the Goal Check-In, then copies % and outlook onto the Individual Goal | Caller must own the goal |
| **History call** | `goals_api.get_checkins` (~1145) lets the employee, the direct manager (via `reports_to`) and HR read | **No screen calls it** (grep of `*.js`, `*.html` on `origin/dev`: only the modal title matches "Goal Check-In") |
| **Doctype columns** | `goal_check_in.json`: goal, employee, employee_name, checkin_date, **progress_value**, note | **No completion_pct, no trajectory, no reply, no author, no status.** `create_checkin` assigns `completion_pct` and `trajectory` onto a doc with no such column. ALV-662 |
| `get_checkins` asks for `completion_pct` and `trajectory` | same file | [inferred, not run] Frappe errors on an unknown column, so history may fail outright, not just be empty. Settle with one read-only call before the brief says either |
| Rhythm, reminder, reply, "who is overdue" | searched `alvoraa_portal` and `alvoraa_goals` on `origin/dev` for `1:1`, `one-on-one`, `checkin_frequency`, `check_in_frequency` | **None found.** Not searched: Desk-only scripts, Server Scripts stored in a tenant database |
| Permission rows | Goal Check-In: Employee has read, write, create | Needs a look at who-can-read in Desk before any history screen (a plain Employee row with no owner filter is a privacy question for the security agent) |
| Org-level setting mechanism | `hr_api.ALLOWED_ORG_SETTINGS` with `get_org_setting` / `set_org_setting` (HR-only, allow-list, `range`) | Exists. A frequency choice (weekly / monthly / quarterly) fits it without a new settings screen |
| Manager-side approval pattern | `hr_api.approve_kpi_progress` / `reject_kpi_progress` | Exists for KPI progress; not for check-ins |

**Not checked:** how the manager sees an employee's goals today in Team View and whether a check-in could be added there; the phone layout of the goal tree; anything for CXO.

## 3. Competitors (whole product, not one screen)

I did one web search per product on 13 Dec 2026. **Read** = a vendor help or product page found by search. Vendor pages are marketing as much as documentation. No trial account, no screenshots viewed.

| Product | What it does | Label |
|---|---|---|
| **15Five** | Weekly check-in the employee answers; the manager reads it and replies (react, comment, flag for follow-up, add to the next 1:1). Employee can lock a comment private to the manager. | read, 13 Dec 2026, success.15five.com help centre |
| **Lattice** | 1:1s are now "Meetings". Both people add talking points to a shared agenda; a context panel pulls in the report's recent updates and growth areas; after the meeting an email asks which items were discussed and carries the rest forward. Own research: weekly is the most common cadence. | read, 13 Dec 2026, help.lattice.com and lattice.com |
| **Keka** | 1:1 module for goals, progress and blockers; templates; managers see meeting frequency and completion across departments; admins can prompt managers about pending 1:1s; feedback and 1:1 notes feed the performance summary used at appraisal. AI notes are marketed. | read, 13 Dec 2026, help.keka.com and keka.com |
| **SAP SuccessFactors Continuous Performance** | Three views: Activities (tied to goals), Achievements, Feedback, plus free "discussion topics". "Save and Finish" freezes the meeting into history; discussed items leave the live list but stay in history. Meeting notes can be owner-only. | read, 13 Dec 2026, learning.sap.com and SAP blogs (some older) |
| Culture Amp (Perform 1-on-1s with shared agenda and notes), Zoho People (goal-level progress comments, Zoho "1:1" via Zoho Cliq or Performance, manager comments), Darwinbox (continuous feedback plus 1:1 meetings tied to goals), Workday (check-ins on goals, "Feedback" and "Check-ins" in the performance area, manager-initiated) | `[recall — verify]` I did not search these. Do not quote them in the brief without a check |
| Frappe HRMS standard | `[recall — verify]` Appraisal, Employee Performance Feedback and KRA only; no recurring check-in. Not opened this session |

**The pattern across the four I read:** a shared record, both sides can write, a reply from the manager, a rhythm with a nudge to the manager, and the history flows into the review. **Fact in our code:** none of those five parts exists except the one-way note.

## 4. Findings

| ID | Impact | Kind | Size | Severity | Evidence |
|---|---|---|---|---|---|
| CI1 | High | Fix | S | **P1** | Percent and outlook are dropped on save (ALV-662), so the goal row can show a progress that no check-in explains. The tree is then told something the evidence behind it cannot show (breaks "explain every number") |
| CI2 | High | New | M | P2 | History has a server call and no screen. An employee cannot see what they said last month |
| CI3 | High | New | M | P2 | No manager reply. A one-way note teaches people it goes nowhere. This is the core of the idea |
| CI4 | Medium | Improve | S | P3 | The entry point is an icon with no word, on a row of icons; it appears only on your own goals |
| CI5 | Medium | New | S | P3 | No rhythm: nothing says "your check-in is due Friday", and nothing tells a manager who has not answered |
| CI6 | Medium | Improve | S | P3 | "Likely to Succeed / Unlikely to Succeed" sits beside a field called `trajectory` with values On Track / At Risk; one idea, two names |
| CI7 | Keep | Keep | - | - | Note is required, % and outlook optional: the right amount for a phone. Keep it |
| CI8 | Keep | Keep | - | - | Server refuses non-owners and cancelled goals; `get_checkins` already limits readers to self, direct manager and HR. Keep |

## 5. Ideas, persona by persona

All are **proposals for the PM**. Rung on the cost ladder is given where I could tell.

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **Employee (phone)** | **One check-in, not one per goal.** A single short form for the period: one line per goal ("What moved? Anything blocking?"), % and outlook optional, goals prefilled. Today it is one modal per goal row | Two minutes on a phone. A person with six goals will not open six modals | Current modal is per-goal (read); 15Five asks one set of questions per person (read) | M |
| **Employee** | **See the reply under your own note**, with date and the manager's name, in the same thread. Show history for the goal, newest first, from the existing `get_checkins` | "Did anyone read this?" | CI2, CI3; 15Five and Lattice reply and carry-forward (read) | M |
| **Employee** | Past check-ins appear on the "My role" card (097a) and the development goal, so the words they wrote at 1:1 time sit next to the KRA they relate to. A link, not a copy | Know where I stand against my role | 097a is in the repo; I did not re-open it this run | S |
| **Frontline employee** | A **button with a word** ("Check in", 16 px field text, 44 px target) in the Needs-you strip on Home when a check-in is due; nothing when it is not. Hindi strings, to check at +30% length | Do it without asking anyone | Home has a Needs-you strip (applied pattern, `ux-learnings.md`) | S |
| **Line manager** | **Replies waiting for me** as an exception list ("3 of 12 check-ins not answered", names, oldest first), reply inline with one box, one button | Approve and answer in one action | Exceptions-before-lists pattern; Keka shows manager completion (read) | M |
| **Line manager (store, phone)** | Reply by picking one of three plain words ("Seen", "Let us talk", "On track") with an optional line. A reply of one tap still counts as a reply | A store manager with 18 reports will not type 18 paragraphs. **Risk:** one-tap replies can become a rubber stamp, and the employee should see that a reply is only "Seen" | Assumption; needs two real managers at DTC | S |
| **Line manager** | Running 1:1 agenda: unanswered check-ins, flagged items and next conversation topics in one place. **Not in this slice.** See §7 | | Lattice and SAP (read) | L |
| **HR Manager** | **One setting: how often (weekly / monthly / quarterly)**, using `ALLOWED_ORG_SETTINGS`. A line under it shows the effect ("Next check-in due 3 Jan; 214 people") | "Configure once and it runs" | Org-setting mechanism exists (read); no check on whether a per-company key is possible on a multi-company tenant | S, rung 2 (configuration) |
| **HR Manager** | **Who has not checked in / who has not been answered**, counts per branch with names behind a tap; **small groups hidden** | See who is not ready before the cycle | Keka admin prompts (read). Privacy: apply the "Not shared: too few people" rule | M |
| **HR Manager** | Read any employee's history for a cycle, with a log that HR looked (reads are audited in the same way as other personal-data reads, to be confirmed with security) | Appraisal evidence | Brief says HR can read | S |
| **CXO** | One number: "Check-ins answered within 7 days: 78%", trend, one tap to the branches. **Aggregated only, never a person's note** | A figure to trust | Pattern from slice 012; this is a proposal, the user did not ask for it | S |
| **Appraisal (all)** | The check-ins for the period appear in the appraisal as a read-only list under each goal, "what happened during the year". **No auto summary, no AI score, no rating suggestion** | Evidence-first | 097b frame; ALV-589 hides manager entries until submit. Keka does a similar thing (read) | M |

## 6. Questions and decisions that change the design

| # | Question | Why it matters | My default |
|---|---|---|---|
| Q1 | Is a check-in one per goal, or one per person per period with a line per goal? | Changes the screen, the doctype and how history reads | One per person, lines per goal. The doctype is per goal today, so this may add a parent record. **Cost: new DocType. Needs the strategy gate.** If cheaper, keep per-goal rows with a shared "check-in date" |
| Q2 | Does the manager's reply **hide until submit** like ALV-589 manager entries? | An employee reading a half-typed reply is the ALV-589 failure again | Reply is visible when sent. A reply is an answer, not an assessment. **⚠ DECISION: PM / Surbhi** |
| Q3 | Can a reply or check-in change a rating, a score, or anything in pay? | Tier 2 vs Tier 1; also AI refusal list (an AI never sets a rating) | **No.** Check-ins are evidence only, read by a human |
| Q4 | Who reads notes? Employee, direct manager (or effective manager?), HR. Does the manager's manager read? | `get_checkins` uses `reports_to`; `create_checkin` and goal code use effective manager elsewhere. Two definitions of "manager" leave a gap for people whose manager changed. Also the Employee write row on the doctype | Same readers as today, with the effective-manager definition. **⚠ DECISION: security agent + BA** |
| Q5 | Per company or per tenant? `get_default` is site-wide | "Each company's choice" | `[ASSUMPTION]` one tenant = one company at DTC; check multi-company tenants (PPJ) before the spec |
| Q6 | What happens when a check-in is missed? | Nagging is a refused pattern | One in-app reminder when due, one to the manager when a reply is 7 days late, **nothing else, no streak, no leaderboard** |
| Q7 | Can a check-in be edited or deleted after sending? | Audit and trust: manager may already have replied | Edit within an hour while no reply; after that, add a follow-up. Needs counsel only if notes are used in disciplinary action |

## 7. What not to copy, and why

- **A meetings product (calendar, agenda, scheduling).** Lattice, Keka and SAP are built around a meeting. Ours is a note and a reply. The user asked for a recurring conversation, not a calendar. Cost-ladder: a separate meetings DocType and agenda is a new surface for the one outcome.
- **AI note-taking, AI agenda, AI summary of check-ins** (Keka, Lattice market these). An AI summary of a person's words that then reads as their record, in a product where a rating is evidence-first, is a risk we have no need to take.
- **Public praise, high-fives, reactions** (15Five). Not asked for; it is a social feed.
- **A weekly engagement question set** (15Five / Culture Amp style "how are you feeling"). This is passive inference about a person's state; a refusal in `product-context §6` (nothing about emotion or monitoring).
- **Manager streaks, completion leaderboards.** Keka shows manager completion; we use a count and a name list, never a ranking.
- **Private manager-only notes about the employee** (SAP "owner-only" meeting notes, 15Five private comments). This breaks the one-way rule if used to rate someone out of the employee's sight. If managers need to prepare, give them a note that is **theirs to read, and clearly marked as a draft that nobody else sees, deleted when the reply is sent**. Not in this slice.
- **Frequency per person.** The user said per company. Do not add a per-employee override.

## 8. Subtract pass

Removed from my first draft: an extra "1:1 agenda" screen (kept as a not-in-this-slice item), a separate "Check-ins" menu page (check-ins live inside Goals and the Needs-you strip), a trend chart for managers, check-in templates, attachments on check-ins, and Hindi templates. Not removed: the HR frequency setting, because the user asked for it and it uses a mechanism that already exists.

## 9. Top ideas, in order

1. **Fix ALV-662 first** and confirm whether `get_checkins` throws. Nothing else is trustworthy until it is done (CI1).
2. **Show history, newest first, on the goal** using the call that already exists (CI2).
3. **Manager reply** under each note, with "unanswered" as an exception list on manager Home (CI3).
4. **One check-in per person per period**, not per goal (needs the Q1 decision).
5. **One HR setting** for how often, on the existing org-setting allow-list, with an "answered" count and no ranking.
6. **Link, do not copy** into "My role", development goals and the appraisal, read-only, no AI summary.

## 10. Not checked

The running portal at any width; whether DTC managers can reach the goal tree on a phone; Culture Amp, Zoho, Darwinbox, Workday and Frappe HRMS standard; whether one-tap replies suit managers (needs two real conversations).
