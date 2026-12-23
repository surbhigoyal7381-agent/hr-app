# Slice 201 — Chrome push: product brief, version 2

Date 22 Dec 2026. Author: product manager. Status: **draft for your decision**. Risk tier **1** (unchanged: words reach a lock screen, and who gets what on a shared phone). I recommend; you decide. I am not a lawyer; points marked ⚠ COMPLIANCE need a human.
`01-product-brief.md` (v1) is untouched. Where v1 and this page differ, this page governs once you agree it.

## 0. What changed, and why

**Brief decision 1 is replaced.** v1 said: push only HR announcements. On 22 Dec you said: *"I want that everything that goes to the bell goes to the phone, How can we achieve that."* The other 11 decisions and the three design-gate answers stand.

**Bad news first.**
1. **"The bell" is two different things, and only one of them is stored.** Unread notices are stored rows, so a push can be triggered when the row is written. Work owed (approvals, policies, documents, joiners) is counted live each time the bell is drawn. **No row is written and no event fires when new work arrives** for most of those kinds.
2. **The spec was written to avoid exactly the hook this needs.** `02-functional-spec.md` row 42 says: one call inside announcements only, "no new hook on the shared `Notification Log`, so no other feature can push by accident". Pushing every kind means reversing that, with a guard (see §3).
3. **Some rows are renewed, not created** (held-day reminders). A push on "a row was created" would miss them, and the bell and the phone would then differ. See §1, row 6.
4. **Some Notification Log rows reach only Desk, not the portal bell.** I list them so you can say whether "the bell" means the portal bell. I assume it does.

**What I read.** The portal's own code at `alv-770-no-time-request` (a worktree of the shared checkout; its branch is not `origin/dev`). `.git/refs/remotes/origin/dev` in the shared checkout names **e6b5af8e**, the SHA you and the engineer quote. **I could not run git here (no shell), so I did not fetch, and I could not prove that worktree equals e6b5af8e.** It does show the 8 notice kinds and the 12 inbox parts your note describes. Files read: `notices.py`, `inbox_api.py`, `held_reminders.py`, `goal_checkins.py`, `attendance_waiver.py`, `advance_loans.py` (constants), `announcements.py` (grep), `grooming.py` (grep), `leaver_report.py` (grep), `hooks.py` (two lines), `performance_api.py`, `goals_api.py`, `kra_api.py`, `leave_rules.py`, `joiner_housekeeping.py`, `expense_evidence.py`, `portal.js` (the bell's two halves, about line 9272). **Not re-read in full:** `01c`, `07` §3, `02` (judged from headings and grep; §7 says so).

## 1. The full list: unread notices (stored rows)

The portal's Notices page, Home card and bell half read one function, `notices_feed`, which keeps only Notification Log rows whose document type is in `NOTICE_DOCTYPES` — **8 types** (`notices.py:65`, proven): Grooming Mark, Grooming Review, Announcement, ToDo (only leaver lines), Employee Advance, Attendance, Goal Check-In, Alvoraa Attendance Waiver. Frappe's own rows of those types (assignments, shares) are filtered out by "only OUR rows" tests (proven in `notices.py` comments).

"Lock screen" = how bad it would be if the **kind itself** showed. With one fixed line it never shows.

| # | Kind, in plain words | Who gets it | How often it can fire (from code) | Lock-screen risk if the kind showed | Stored row so a push can fire? |
|---|---|---|---|---|---|
| 1 | **HR notice** (Announcement) | The audience the sender picks, active people with a login | One row per person per send. A sender may send **5 a day** (`announcements.py:286`). One send to a company is thousands of rows written 200 at a time | Low | **Yes**, inserted one by one (`announcements.py:453`) |
| 2 | **Grooming mark** told to the employee: marked, removed, kept | The marked person | Once per mark event | **High** (discipline) | Yes (`grooming._notify`, `grooming.py:840`) |
| 2b | Grooming: "asked HR", "raised", "flag" | HR of that employee; the manager for "raised" | Once per event | High | Yes, same function |
| 3 | **Grooming review recorded** | The person; their manager | Once per review | High | Yes |
| 4 | **Leaver report outcome** (ToDo-typed) | The manager who filed it | Once per report | Medium | Yes (`leaver_report.py:282`) |
| 5 | **Advance or loan**: 8 fixed sentences, plus "approved" and "your monthly amount is now…" | Borrower: declined, not accepted, lapsed, approved, new amount. HR and approvers: waiting for decision, accepted, not accepted, not accepted in time | Once per step of a request | **High** (money; the amount sentence carries a figure) | Yes (`advance_loans._notice`, `:1047`) |
| 6 | **Held-day reminder** (a day not paid yet that you can still fix) | The person; and one counts-only row to their supervisor; plus "your supervisor added a time" per request | Daily job **07:00** (`hooks.py:943`). A new row only when none exists; **otherwise the same row is renewed in place**: `frappe.db.set_value(... read=0, creation=now)` (`held_reminders.py:288`), then the bell lights again | Medium-high (it hints at pay) | **First day only.** A renewal is a direct database write, so a hook on "row inserted" **does not see it** (inferred from how Frappe works; **not checked by a test**) |
| 7 | **Goal check-in** (4 sentences): due; "sent you a check-in"; 7-day nudge; HR "people with no manager" | Employee (due); manager (nudge: **one row per manager per day**, each note told once); HR (once per period per company) | Job **07:15** daily. Due bell: on the due day and 2 days after (`BELL_DAYS = 2`), once per period. Period is Weekly, **Monthly (default)** or Quarterly (`goal_checkins.py:34-42`) | Low | Yes (`_tell`, `:1199`) |
| 8 | **Waive-off of a grooming mark** (asked, changed, closed with no answer) | Approvers; the manager (an FYI, "you do not need to do anything"); the person; **every HR user of the company** on a waive | Per request, 2 to 4 rows per person-event. "Closed" rows are written **when the person next opens the app**, not by a job (`attendance_waiver.tell_closed`) | Medium | Yes (`attendance_waiver.tell`, `:290`) |

Count: 8 document types, about 20 sentences. **Not checked:** the exact count of sentences in grooming and waiver, and the real rows per person per day (no data: see Ask 6).

**Rows that reach Desk only, not the portal bell** (document type is not one of the 8, so the portal does not read them; proven for the filter at `notices.py:65` and `:109`; "reach the Desk bell" is inferred, since I did not open Desk): policy new version (`policy_document.py:120`), "X will be away" up the chain (`leave_rules.py:277`, DTC only), KPI update and goal update to the manager (`performance_api.py:573`, `goals_api.py:1288`), missing KRA to HR (`kra_api.py:229`), Data to review (`data_review.py:1137`), app-code alerts (`field_app_alerts.py`), joiner copies deleted, expense bills erased, "objectives locked in open reviews", employee-document chase. That is **11 writers**; I did not open `fleet_reallocation.py` or `employee_documents.py` beyond a grep. `notices.py:44-46` says one tenant (DTC) has **902 unread Desk "Employee" rows** (a code comment, not re-counted). **Pushing the Desk bell would be pure noise. I recommend "the bell" = the portal bell.** (Ask 1.)

## 2. The full list: work owed (counted live, no row)

12 parts (`PARTS`, `inbox_api.py:74-95`, proven). 11 are counted; "my own open requests" is shown but **not** counted (`portal.js` NT_SKIP). A CXO gets one row per kind, so the badge counts **kinds (1 to 5)**, not rows.

| Part, plain words | Who | Where "new work arrived" exists in code |
|---|---|---|
| Leave to approve | The named approver | On the Leave Application save. **No stored row.** (HR-hook not checked) |
| Expense claims to approve | Named expense approver | On the claim save. No stored row |
| Goal and KPI updates to approve | Manager | **A stored row exists but Desk-only** (`performance_api.py:573`, `goals_api.py:1288`) |
| Attendance fixes to decide | Manager, HR | On the Attendance Request save. No stored row (the supervisor's held row is notice 6) |
| Shift changes to approve | Named approver | On the Shift Request save. No stored row |
| Waive-offs to decide | Holders of the approver role | **Yes: notice 8 is written at the same moment.** Covered by Option A |
| Policies to accept | Employee | New version: a Desk-only row (`policy_document.py:120`). "On joining": derived, **no event** |
| Documents to send | Employee | Derived each time, **no event** (and off until the chase switch is on) |
| Loan reminders | HR Manager | Partly: "accepted, please pay" is notice 5. "Documents to give back" and "old loans on hold" have no event |
| Replies to check-ins | Manager | Partly: the 7-day nudge is notice 7. **Nothing at the moment a note arrives** |
| New joiners | Reporting manager, HR, payroll | **None. `joiner_joined.py:41` says it writes no Notification Log on purpose** |
| My requests (not counted) | Employee | Not pushed |

Count: **11 counted parts. Event exists for 1 (waive-off), partly for 3 (loans, check-ins, goal updates via a Desk-only row), none for 7.**

## 3. Options for "everything"

| | What it is | Cost | Risk |
|---|---|---|---|
| **A** | **Every kind in §1.** One hook after a Notification Log row is inserted. It does nothing unless the row passes the **same test the Notices page uses** (one shared function, so the phone and the bell cannot disagree). It only queues a job; it never sends inside the save. | Smaller than v1's plan in one way (no per-writer call) and larger in another: the hook sits on a DocType every Frappe feature writes to. Rung: **new code**, same one new table. | Wrong kind pushes if the test is copied, not shared. Burst at 07:00 and a 5 000-person notice. Held-day renewals stay silent (see Ask 3) |
| **B** | **Both halves now.** A, plus work owed. Two ways. **B1:** a hook on each of about 7 source documents (leave, expense, attendance request, shift, policies, documents, joiners). **B2:** a job every scheduler tick (**about 4 minutes**) that runs the inbox for each opted-in person, and pushes when a kind's count goes up (for a CXO, when a kind goes from none to some). | B1: 7 new hooks in HR code, each with its own "who is the approver". B2: one mechanism, but it must remember "last counts" per person (a field on the subscription row, no new DocType), run the inbox **as each person** (security engineer must judge impersonation in a worker), and costs one inbox read per opted-in person per tick. | B2: push can be 4 minutes late; query load grows with opt-in; counts that go up and down may repeat pushes. B1: a missed hook means a silent hole in "everything" |
| **C** | A with a written **allow-list in code** that leaves out the noisy kinds for the pilot (held-day daily, check-in due, "you do not need to do anything" FYIs). | Smallest. The same hook, one list | It is not "everything". Only for if the pilot shows annoyance |

**Recommendation: A in this slice, with B2 as the next slice (202), decided after the pilot gives real counts.** Why, in the order of the cost ladder:
- A **stands alone**: every red notice on the Notices page reaches the phone. That is a complete outcome, not a first instalment.
- B2 needs three things A does not: impersonation in a worker, "last counts" storage, and a polling cost. None can be sized until we know the opt-in share and rows per person (§5).
- Honest cost of waiting: **the busiest person, a manager with approvals, gets almost no phone benefit from A** (only waive-offs, check-in nudges and loan items). If approvals are what you meant by "everything", A alone will disappoint. (Ask 2.)

If you want B in this slice, I recommend **B2, built after A is proven on dev, in the same pilot**, not B1.

## 4. The lock-screen line

Your rule stands: one fixed line, nothing personal. The kind must never show: loans, grooming and held days are each sensitive by themselves (§1).

| Option | Line (words are yours to agree) | When it is true | Note |
|---|---|---|---|
| **L1** | "You have a new notice" (**the current W-28**) | Option A: **true**, because the portal's Notices page lists exactly the 8 kinds | No change to the line. Only the words that say "HR" change (§6) |
| **L2** | Two fixed lines: "You have a new notice" and "Something is waiting for you" | Option B: the second is for work owed | The second line tells a bystander that this person has work to decide, which hints at a manager's role. Small |
| **L3** | One line for all: "You have something new in Alvora" | Either | Simplest, true for both halves, a little less helpful |
| L4 | One line per kind | — | **Refused:** the kind is the secret |

**Recommendation:** with Option A keep L1. If B is built later, L2. Never L4.

## 5. Volume and annoyance (from the code; **not measured**)

I have **no count of rows per person per day.** Everything below is the ceiling the code allows.

| Persona | What can push, from code | Rough ceiling | Needs |
|---|---|---|---|
| **Employee** | HR notices (the sender cap is 5 a day per sender, number of senders unknown); check-in due (1 per period, Monthly by default, in a 3-day window); held-day reminder (**1 push when an episode starts if renewals stay silent; otherwise 1 every morning, up to 7 a week**); a mark, a loan step or a waive-off (event-driven, 1 to 4 per event) | Typical: **about 1 to 3 a week**. Held-day person with renewals on: up to 7 more | A **merge** |
| **Manager** | The above, plus: waive-off FYI per request of any report (a manager with 40 reports: unknown), the 7-day check-in nudge (max 1 a day), the supervisor held-day row (renewed daily, silent), leaver outcome | **About 2 to 6 a week, bursty** | Merge. Drop the FYIs that say "nothing for you to do" if annoyance shows (Ask 4) |
| **HR** | Waive-off: **every HR user of the company gets a row for each decision.** Plus grooming "asked HR", loan items, check-in "no manager" (1 per period per company), announcements | **The heaviest, scales with company size** | A **daily cap per person**, and the merge |
| **CXO** | Only what their roles give. They get HR-type rows only if they hold an HR role. Under B, their bell counts **kinds**, so push means "a kind went from none to some", **at most 5 pushes**, never one per row | Low | Under B2 push on a kind turning on, never on a row |

Where each control is needed:
- **Merge (needed).** Give every push the same tag, so a second push **replaces** the first on the lock screen instead of stacking. Needed because the 07:00 and 07:15 jobs can both fire for one person within 15 minutes, and one notice send can follow. (Browser tag behaviour: **inferred, test on a real phone**.)
- **Cap (needed for HR, harmless for others).** After a fixed number of pushes a day to one person, the rest wait in the bell. **I propose 5 a day `[ASSUMPTION]`; number is yours (Ask 5).**
- **Per-kind off switch (not needed now).** The allow-list in code is the switch. A per-person per-kind screen is **not doing** (subtract pass).
- **Quiet hours** still hold. The held and check-in jobs run at 07:00 and 07:15 **in the site's time zone, which I did not read** (the spec asks for it before any pilot). If the site zone is not India time, both jobs fall at the wrong hour.
- **A 5 000-person notice** becomes 5 000 sends at once. They must go through the background queue in chunks (DevOps §3 already requires a queue; the numbers need re-checking).

## 6. Words that must change (not rewritten here)

From the agreed table in `01b-ux-design.md` (second table, W-1 to W-46). Rewording needs your yes.

- **Say something false once more than HR notices push (must change):** W-1, W-2, W-4 (if the line changes), W-9, W-30, W-43 (all say "HR notices" or "when HR sends"). **W-3** says "We never send your pay, your leave reasons or your approvals this way": under B an approval-waiting push exists, so it needs a true sentence. **W-28** changes only if you choose L2 or L3.
- **Narrow, should change:** W-13, W-22, W-23, W-25, W-26 ("Notices are on/off"), W-10, W-34, W-40 ("notices are still in the bell": the bell also holds work owed under B).
- **Unchanged:** W-41, W-42 (they speak to the person sending a notice, and that is still true), W-27, W-29, W-31, W-35 to W-39. Count: **6 must change (7 under B or L2/L3), 8 should change, 9 named unchanged.** The rest I did not review.

## 7. Persona scenarios (new or changed; v1's list still stands unless replaced here)

**Cross-functional impact**
| Scenario | Effect, size | Status |
|---|---|---|
| A hook on the shared Notification Log sees every Frappe row (assignments, shares, 902 Desk rows at one tenant) | A wrong filter pushes noise to thousands. **Large** | **decided**: shared test with the Notices page |
| Writers that insert one by one inside a long job (check-in commits every N rows; notice send commits every 200) | A push must wait for the commit, or it can name a row that rolls back. Medium | **decided**: queue after commit |
| An org change mid-flow (manager changes, transfer, leaver) | Rows already written for the old manager still push. Push checks active, enabled login and company switch **at send time** | **decided** |
| Held-day renewals | Bell lights daily, phone does not. Is that right? | **ask** 3 |
| "Closed" waive-off rows are written when someone opens the app | The push arrives while they are already in the app. Small | accept |
| A kind added to `NOTICE_DOCTYPES` later | It pushes automatically. Good for parity; a risk if added without thought | **decided**: tests name the 8 |
| Payroll, attendance, appraisals data | Unchanged: no figure ever sent | decided |

**Persona usage bias**
| Scenario | Effect | Status |
|---|---|---|
| HR person in bulk on a busy day | Cap and merge stop a wall of pushes. They may switch push off, and then miss an HR notice | **ask** 5 |
| Manager with 40 reports | Waive-off FYIs are bursty | **ask** 4 |
| Employee who opens the portal daily | A push arrives for something already read. Tapping marks nothing. Small | decided |
| CXO once a month | No push in A. Under B only on a kind turning on | decided |
| Shared phone, never signed out | v1 Ask 3 stands: more kinds now reach the wrong screen, still one fixed line | accepted v1 |
| Work-owed push opens where? | Tap goes to Notices (A) or Home or Approvals (B). Design must decide | **ask** for design |

**Persona psychology**
| Scenario | Effect | Status |
|---|---|---|
| "A phone buzz about a loan or a grooming mark" | The fact of a buzz is a signal to a bystander even with a generic line. Medium on a shared phone | **ask** 1: could HR-type kinds be left out for the pilot? |
| Held-day push every morning | Feels like nagging and blame for something a person may not be able to fix | **ask** 3 |
| A push for "nothing for you to do" | Pure noise, teaches people to ignore push | **ask** 4 |
| A manager's push about a report's grooming waive-off | The report may feel watched | stays: text is generic |
| Under B: "something is waiting for you" every few hours | Anxiety, "work follows me home". Quiet hours help | accept with cap |

## 8. Kano, success and kill criteria (changed)

**Kano:** Performance, drifting to Must-be — **proxy, not a survey**. New reason: once any red dot reaches the phone, people will expect every red dot to. Evidence: **two requests, both yours, 22 Dec 2026 (seen)**; no tenant request found.

**Success (v1's four stand; add):**
| Measure | Baseline | Target | How |
|---|---|---|---|
| Pushes per opted-in person per week, by persona (aggregate only) | unknown, measure first | median under 5; 90th percentile under 12 `[ASSUMPTION]` | the send log (counts, no words) |
| Turn-off within 14 days | unknown | under 15% (v1) | turn-off count |
| Bell and phone agree: notices on the Notices page that were **not** pushed to an opted-in, awake person | n/a | 0 in test | a test over all 8 types |

**New kill criteria (v1's six stand):** (7) 90th percentile above 12 pushes a week in the pilot after cap and merge; (8) more than 25% turn off within 14 days **because of** a kind (ask people); (9) a push shows the kind or any word that is not the fixed line; (10) the Notification Log hook slows a save or a send by a measurable amount (**threshold: the engineer sets it from the nfr budget**).

**Out of scope, plainly:** push inside the Android app; the **Desk bell**; Hindi; per-person per-kind settings; a dashboard; pictures or buttons; email.

## 9. What this does to the written documents (judged from headings and grep; not re-read in full)

| Document | Survives | Must be redone |
|---|---|---|
| `01c` security | Key, subscription data, consent, shared phone, sign-out, quiet hours, stop-all (about 60% by headings) | The send path and trigger (§2, §6, §7 that say "announcements only", 10 mentions); a new threat: the hook on the shared DocType and its filter; B2: impersonation in a worker; a fresh "who must not see what" for held, loan and grooming kinds |
| `07` §3 | Key, library, network, backups, rollback | Queue sizing (5 000-person sends, 07:00 burst), the held-day and check-in jobs, any B2 poll cost (2 mentions of announcements) |
| `02` spec | Stories for store, strip, sign-out, HR card, leaver, stop-all, results | Row 42 (the reversed decision), US-5 send path, state diagram B, section 3.1, 12 mentions of announcements, the ACs for "which events", the word table references |

## 10. Subtract pass

Removed: B1 as the recommended path; a per-kind screen; push for Desk rows; a digest. Kept: one hook behind one shared test, one cap, one merge. If you accept only part, drop the cap, then keep merge. I removed nothing else.

## 11. Decisions for you ("ask")

| # | Question | Recommendation |
|---|---|---|
| 1 | Is "the bell" the **portal bell only**? And for the pilot, may the High-risk kinds (loans, grooming, waive-offs) be left out? | Portal bell only (yes). Keep them in, since a fixed line shows nothing; leave out only if counsel says so |
| 2 | A in this slice and B2 as slice 202, or B2 in this slice? | A now, B2 after the pilot |
| 3 | A held-day reminder renewed each morning: push on the first day only, or every morning? | First day only. The bell still lights daily |
| 4 | Push the rows that say "you do not need to do anything"? | Yes in pilot, measure, then decide |
| 5 | Daily cap per person, and how many? | Yes, 5 `[ASSUMPTION]` |
| 6 | May the engineer run a **read-only count** of Notification Log rows by type per person per day on one production tenant? | Yes. It replaces every estimate above. **It is a production read: your word** |
| 7 | Lock-screen line: L1, L2 or L3? | L1 with A |
| 8 | Wording changes (§6): the designer drafts, you agree | Yes |

## Open questions

Ask 1 blocks the hook's filter. Ask 2 blocks sizing the next slice. Ask 6 blocks the cap numbers. Asks 3, 4, 5, 7 block the spec's ACs. Counsel's questions (v1 Ask 12) now also cover **sensitive kinds on a phone**: owner you.

## Assumptions

- `[ASSUMPTION]` A held-day renewal is a database write that skips document hooks. Inferred from `frappe.db.set_value` at `held_reminders.py:288`. Needs a test.
- `[ASSUMPTION]` A shared tag merges browser notifications. Needs a real phone.
- `[ASSUMPTION]` Cap of 5 a day; 12 a week for the 90th percentile.
- `[ASSUMPTION]` The worktree I read matches e6b5af8e for these files.

## Not checked

`git fetch` and `git log` (no shell here); `make_notification_logs` runs insert hooks (so the leave "away" rows would fire a hook; they are Desk-only anyway); the site time zone; real row counts; hooks for the 7 work-owed source documents; the full text of `01c`, `07` §3 and `02`; competitor claims beyond v1 (none added); whether Frappe sends its own push for these rows today.

## Kill criteria

v1's six, plus items 7 to 10 in §8. If the read-only count (Ask 6) shows a median employee would get more than 12 pushes a week even after merge and cap, stop and ship Option C.
