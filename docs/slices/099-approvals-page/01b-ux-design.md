---
slice: 099-approvals-page
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-06
mode: design (prototype v3; v1 and v2 kept beside it)
read_from: worktree .claude/worktrees/099-approvals-page, origin/dev 3a2fb816 (code read only; running portal not opened)
tier: 2
---

# 099 · Approvals page: UX design

**Prototype v1 (kept):** `prototype-v1.html` in this folder (copy: `/Users/mac/hrlocal-data/prototypes/099-approvals-page/prototype-v1.html`). Not published: I have no publish tool in this run, so the session that ran me should publish it. All names, dates and amounts are made up (Sample). The prototype is drawn, not coded: it proves the flow only.

**Serves:** HR Manager (densest), line manager and frontline supervisor on a 360 px phone. **CXO:** unchanged, keeps Home's count rows. **Employee:** sees nothing new and cannot open the page (one-way rule kept).

**Rung:** customisation of existing screens over existing calls (brief §3). Nothing here needs a new component: cards are the existing `ac-req` and punch-fix cards; other kinds are drawn like the Notifications "To do" rows.

## v3 (6 Dec 2026, design round 2): sleek, one line, right-aligned

**Prototype v3:** `prototype-v3.html` in this folder (copy in `/Users/mac/hrlocal-data/prototypes/099-approvals-page/`). v1 and v2 are unchanged. Not published (no publish tool in this run).

**Her words:** "Bring all buttons to the right side in the same line. look at the space economy as well as making the design more sleek as well as ensuring the user saves time, while having required information to decide, also ensure these parameters are considered while designing in future as well." This is now a standing rule (P9 in `ux-learnings.md`).

**What changed**
- **One row per item, actions on the right, level with the facts.** Each group is one card with hairline-divided rows, not one box per item. Two lines of facts at most (three for expenses and the punch fix). Nothing decorative.
- **Laptop:** on an attendance row the buttons read "See their month", "Approve", "Decline", right-aligned. Leave and expense show "Approve", "Decline". Goals and shift requests show "Open"; policies show "Read". Buttons are 34 px high on a laptop.
- **Phone (360 px), what I did:** Approve and Decline stay on one line at the right, 44 px high (measured: none under 44, no sideways scroll). "See their month" cannot fit as a third button, so on the phone it is an underlined text link at the end of the facts line, still 44 px tall to tap and still words. The date moves from the first line to the second so the name and reason have room.
- **Decline:** the buttons make way for a compact reason box on the row: "Why are you declining? {first name} will read this." (max 140 letters), then "Cancel" and "Send decline" on the right. Empty reason: "Write a short reason first." (the dialog's own words).
- **Expenses decided (Surbhi): inline.** Row shows name, type, amount (bold), date, note, "View bill" (or "No bill attached"), and one short line "Approving sends it to accounts. You cannot take it back here." Approve and Decline send `hr_api.decide_expense({name, action: "approve" | "decline", reason})`, as the dialog does. The dialog is no longer used on this page for leave or expenses.
- **Leave balance decided (Surbhi): shown.** Leave row: "Casual leave · Tue 8 – Wed 9 Dec · 2 days · **balance after 6 days** · waiting 2 days".
- **Punch-fix row:** "Now: In 09:42 · Out missing · Held" and "If approved: In 09:42 · Out 18:05 · 8h 23m · Present" (the second on a soft green). Same facts, two lines.
- **Quiet "Not yours yet" group:** same row shape, dashed, no Approve or Decline; the bold date or reason comes first.
- Kept: Approvals right after Attendance, pointer line on Attendance, Policies last, header sentence, empty, loading, failure.

**Balance after: what the value is, for the analyst to spec (flagged for the spec, not a design question).** The value is the employee's balance **for that leave type, after this application is taken off**: balance of that leave type on the leave's start date, minus the application's days. It needs a **new field on the leave rows that `get_inbox` returns**; the dialog does not show it today (proven, `hmLeaveSheet`). The analyst must say where it comes from; the natural source is Frappe HR's leave-balance function (`hrms...leave_application.get_leave_balance_on`, **name not checked, verify before use**), and what to show when the type has no limit (e.g. leave without pay: show no balance, not 0). It must not slow the list: one call per row on a queue of tens is fine, on hundreds it needs the "See all N" cap (spec).

**Space measured (same data, page height in the prototype):** laptop 1,929 px in v2, 1,051 px in v3 (about 45% less). Phone 2,575 px in v2, 1,384 px in v3 (about 46% less). Measured with a script on the HR scenario; the real portal will differ a little.

**⚠ DECISION (Surbhi):** on the phone, "See their month" is a text link, not a button, so the rest of the row can stay on one line. Alternative: keep it a button and let the row use two lines. My recommendation: the link.

## v2 (6 Dec 2026): what changed after Surbhi's review

**Prototype v2:** `prototype-v2.html` in this folder (copy in `/Users/mac/hrlocal-data/prototypes/099-approvals-page/`). v1 is unchanged. Not published (no publish tool in this run).

**Her words:** "Have approve decline buttons of the leaves as well on the screen itself not on the dialog."

| Her answer | What v2 does |
|---|---|
| **Leave decided on the card** | Each leave row is a card like the attendance cards: Approve and Decline on it. Approve first and full width on a phone, 44 px (measured). Decline opens a reason box on the card and sends only with a reason; an empty reason says "Write a short reason so they know what to do next." The reason box stops at 140 letters, as the dialog does. |
| **D1 decided: YES** | Pointer line on Attendance, only while fixes you can decide are waiting. Wording in D1 below. |
| **D2 decided** | Approvals sits **right after Attendance** in the side menu (redrawn). The phone bottom bar already put it after Attendance. This moves past slice 060's "Attendance second" pin only by one place below it, so the Attendance item stays second. |
| **D3 decided: KEEP** | "Policies to read" stays, as the last counted group. |

**What the card shows (proven from `hmLeaveSheet`, `portal.js` ~8497):** name, leave type, dates, number of days, and how long it has waited. **Correction to v1:** v1 drew "Balance after: 6 days" on the leave row. **The dialog does not show a balance today**, so I took it out. Showing a balance would be a new fact on screen and a new server field. ⚠ DECISION (Surbhi, with `hrms-business-analyst`): add "balance after" to the leave card, or keep what the dialog shows today? My default: keep what the dialog shows; add the balance only if HR says they need it to decide.

**What the card must send (proven, same as the dialog):** `hmDecide` calls `api("action_leave", {leave_id, action, reason})` (`portal.js` 8559 to 8599), which is the whitelisted `alvoraa_portal.hr_api.action_leave(leave_id, action, reason=None)` (`hr_api.py:1077`).
- `leave_id` = the leave application name. `action` = `"approve"` or `"reject"` (note: the word is `reject`, not `decline`). `reason` = sent only on a decline, 1 to 140 letters (`DECLINE_REASON_MAX = 140`).
- On success: the row leaves the page at once, the badge falls by one, and a toast says "Approved. {name}'s leave is approved." or "Declined. {first name} will see your reason." On a refusal the server's own sentence is shown on the card; a lost network answer uses the same "may have gone through" message as today (`mayHaveGone`). The two buttons stay disabled while it is sending.
- The inline buttons must call the **same function** as the dialog, not a new endpoint. The Team View drawer (`portal.js` 15483, 15652) also calls `action_leave` with `{leave_id, action}` only, so the endpoint already accepts a decision with no reason for an approve.

**(v2 note, now superseded by v3: expenses go inline.) Expenses stayed on the existing dialog in v2** (she did not mention them). The dialog shows amount, type and date, note, how long it waited, "Approving passes it to accounts for payment. You cannot take it back here.", and "View bill". Its call is `alvoraa_portal.hr_api.decide_expense` with `{name, action: "approve" | "decline", reason}` (`portal.js` 8590 to 8600).
⚠ DECISION (Surbhi): **should expenses also be decided on the card?** For: leave and attendance already are, and one pattern is easier to learn. Against: money cannot be taken back, and the bill should be seen before the act, so a card would need "View bill" on it and the "cannot take it back" line beside Approve. My recommendation: yes, inline too, with both of those kept on the card, so the whole page works one way. This is a small change on top of v2.

**Other open choices unchanged:** D4 and D5 below.

## What I checked (proven) and did not
- Proven by reading: bottom bar has Home, Attendance, Finances and a hidden Trends item (`templates/includes/ess/parts/drawers.html:66-90`), so a fourth visible item fits. The Attendance card renders in `portal.js` `acReviewQueue` (7960), with `not_yet` sentence and no buttons when `can_decide === false`. Sidebar Notifications item and slice 060 pin ("Attendance stays second") at `frame.html:40-65`. Tokens: `--r:10px`, `--r-sm:6px`, `--r-full:999px` (the pill), in `design_system.html`.
- Not checked: the running portal; real card pixel layout; Hindi (not wired, ALV-462, so the prototype is English only and strings are short and plain).

## Three biggest decisions
1. **Order is "work first, then not yours yet".** Groups: Attendance fixes, Leave, Expenses, Goal updates, Shift requests, Policies to read, then a quiet "Not yours yet" group at the bottom. A group with nothing in it is not drawn (no empty headings, no greyed tabs). One sentence under the title carries both numbers: **"9 waiting for you. 2 more are not yours yet."** The menu badge equals the first number, never the second.
2. **Phone gets its own door.** For anyone with something to decide, a fourth bottom-bar item "Approvals" with the same badge. One column, Approve first and full width, 44 px targets, reason box at 16 px text. A store manager with no attendance right sees only the Leave group: no empty attendance section.
3. **Declining always asks for a reason, on the card or in the sheet**, because `acDecide` requires one today. In v2 leave is decided on the card (see v2 section); expense still opens the existing "Decide" sheet; goals, shift requests and policies keep today's "Open" (no decide screen exists for them, brief §4).

## ⚠ DECISION list
| # | Decision | Owner | My proposal | Blocks |
|---|---|---|---|---|
| D1 | **DECIDED YES (Surbhi, 6 Dec).** **Pointer line on Attendance after the cards leave.** | Surbhi | **Yes, one quiet line, only while at least one fix you can press is waiting:** "3 attendance fixes are waiting for you. They moved to Approvals. [Open Approvals]". It sits exactly where the cards used to be, has no dismiss, and disappears at 0 (so it is tied to the badge, not a nag). Not for a manager without the right. Brief default was "no"; I differ because HR will look under the month table by habit and the first week's "where did it go?" is the likeliest support ticket. Prototype toggle: "Pointer on Attendance". | Attendance page copy |
| D2 | **DECIDED (Surbhi, 6 Dec): right after Attendance.** **Where Approvals sits in the sidebar.** Slice 060 pinned Attendance second. I drew Approvals after Notifications, to leave that pin alone. Placing it straight after Attendance reads better for HR. | Surbhi | Keep the pin; Approvals after Notifications. | Sidebar order test |
| D3 | **DECIDED KEEP (Surbhi, 6 Dec), last group.** **Policies to read** are not decisions. Show them as the last counted group (as the inbox counts them today) or leave them to Notifications. | Surbhi | Keep them, last, as the inbox does today. | The number on the badge |
| D4 | **Does the Home "Pending for you" sheet keep deciding leave and expense?** Two places could decide the same leave. | hrms-product-manager | Yes, no change this slice. | Nothing now |
| D5 | **Whole team view** hides today's cards (`portal.js:5648`). On the new page that never happens. Say so in the spec. | hrms-business-analyst | Acceptance criterion | Spec |

## States (all clickable in the prototype)
| State | What the person sees | Words |
|---|---|---|
| HR, several kinds | Header sentence, six groups, quiet group at the bottom | "9 waiting for you. 2 more are not yours yet." |
| Store manager, phone | Leave group only, bottom-bar badge 2 | "2 waiting for you." |
| Only not-yours-yet | No badge, header says so, quiet rows with dates | "Nothing is waiting for you. 2 are not yours yet." |
| Empty | Tick, title, one explanation, no button (nothing to do) | "Nothing is waiting for you." / "Attendance fixes, leave, expenses, goal updates and policies that need you will appear here. The number on the Approvals menu item goes away when this page is clear." |
| After the last decision | Page redraws as Empty, badge disappears | same as Empty |
| Loading | Three grey blocks within 300 ms, then rows | no spinner |
| Load fails | Amber box, a retry button | "Could not load this page." / "Check your connection and try again. Nothing has been lost." |
| Decline | Reason box opens in place; empty reason says what to do | "Why are you declining? They will see this." / "Write a short reason so they know what to do next." |
| Employee | No menu item, no badge. A typed address opens Home | (no words) |
| Attendance after the move | Month table, optional pointer line, "Before payroll" and register-notice cards (HR only), "Corrections you have asked for" | see D1 |

**Not yours yet rows** keep today's card with no Approve or Decline, only "See their month", plus a bold line with the date it becomes yours ("Becomes yours on Wed 9 Dec") or why it is never theirs ("Not to decide: you raised it"). The date comes from the server's `not_yet` sentence; the browser never works it out (UX scan C3). The group is dashed, has a grey count, and is explained once: "These are not in the number on the menu."

## Privacy, accessibility, performance
- **Privacy:** the page shows the same rows to the same people as today; employees are refused on the server, not only hidden. No reason for absence is shown beyond what the Attendance card shows an approver today. No ranking, no per-person totals.
- **Accessibility (WCAG 2.2 AA, checked in the prototype by measurement):** every control a real button; visible focus; sheet closes on Escape; header count is a polite live region; colour never the only signal (the group name, a count and words carry meaning); no phone button under 44 px (measured, one fixed); no sideways scroll at 360 px (measured, 0).
- **Performance:** one load on opening, skeleton at once (NFR 300 ms), no polling. A queue of hundreds: groups need a cap with "See all N" as the Notifications page does (`NF_CAP`); the cap value is for the spec, not guessed here.

## Findings
| ID | Finding | Impact | Kind | Severity |
|---|---|---|---|---|
| AP1-3 | From the scan: now solved by the move and the re-pointed "Open" | High | Fix | P2 |
| AP8 | The re-pointed inbox "Open" must land on `#approvals`, and the Back button must return to where the person was | Medium | Fix | P3 |
| AP9 | Keep: server `not_yet` sentences, evidence "View" per file, `seen` token on punch fixes, raiser cannot approve | | Keep | |

## Not in this slice (for you to decide later)
Hindi strings; "See all N" cap values; filters, bulk decide, snooze, held days; removing the Team View duplicates.

## For the business analyst: acceptance criteria to write
1. The nav item and bottom-bar item appear only when the server says the person has something to decide or holds the Attendance Request submit right (D: brief decision 3); an employee gets neither and a typed address opens Home.
2. Badge number equals the sum of pressable rows; "Not yours yet" rows are never in it.
3. The moved cards behave exactly as before (decide, decline with reason, raiser cannot approve, two-working-day wait, `seen` token, evidence View).
4. A group is drawn only if it has rows and its feature is on for that company.
5. Inbox "Open" for an attendance fix lands on the page.
6. The two HR cards stay on Attendance; pointer line per D1.
7. Empty, loading, failure and not-yours-yet wording as the table above.

## Usability test plan (High impact: HR finding a waiting fix)
Five HR or manager users, on dev, no help. Task: "Find and approve the oldest attendance fix." Success: under one minute, at most two taps from Home. A result that would change the design: two of five open Attendance first, which would make D1 required, not optional.

## Subtract pass
Removed from my draft (v1): a language switch (Hindi is not wired), jump links between groups, per-group collapse, a "decide all" button, a CXO view. Removed nothing from the requested states.

**v2 subtract pass:** removed the invented leave balance; added nothing beyond the inline leave buttons and the moved menu item.

**v2 for the analyst, add to the criteria:** a leave card Approve and Decline call `action_leave` with the exact arguments above; Decline needs a reason (1 to 140 letters) before it sends; the card shows the same facts as the dialog and no more; the dialog is no longer opened for leave from this page.

## Design agreed (6 Dec 2026)

Surbhi agreed **prototype v3** (artifact version 1796553990-b9ae, "v3.1") with the words "now its good". Decided across the three rounds: Approvals straight after Attendance; pointer line on Attendance while fixes you can decide wait; Policies to read kept, last; "not yours yet" in a quiet uncounted group; leave AND expenses decided on the row (no dialog); "balance after" shown on leave rows (new server field — for the spec); every action right-aligned on one line, compact rows. Phone: "See their month" as a text link (designer's default; not separately confirmed).

Prototype fault found at the gate: v3 switched itself to the phone layout in any window under 700 px (the claude.ai side pane is about that wide), and its footer note still said expenses used the dialog — so v3 looked like v2 to her. Fixed in v3.1 (phone layout only below 420 px or by the Device button; note corrected).

**v3.2 (6 Dec 2026, Surbhi):** "just the mobile view need to wrap the buttons to the next row instead of current congested look". On the phone, each row's buttons now sit on their own line under the facts, right-aligned, 44 px tall and at least 96 px wide, 8 px apart. Laptop layout unchanged (buttons right, same line). Artifact version after this change is the agreed design.

**Shift requests (6 Dec 2026, Surbhi at the spec gate):** decided on the row with Approve / Decline exactly like leave rows (right-aligned on laptop, own line on phone per v3.2, decline needs a reason). The prototype still shows "Open" for shifts; the leave row is the pattern to build.
