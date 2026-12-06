---
slice: 099-approvals-page
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-06
tier: 2 (new screen, no new data). The moved block carries Tier 1 rules (who may decide, scope); they must not change.
status: draft for Surbhi. I recommend; she decides.
read_from: worktree .claude/worktrees/099-approvals-page, origin/dev 3a2fb816 (SHA as given in the task; I could not run git here, so I did not re-count commits behind)
---

# 099 · Approvals page for HR and managers

**Bad news first.** The idea is smaller than it sounds. Most of an "approvals inbox" is already built (slices 076 and 083). What is wrong is that **HR and managers cannot find it, and attendance fixes are the one thing it cannot decide.** So this slice is a move and a re-point, not a new system.

## 1 · Job to be done
Surbhi, 6 Dec 2026 (seen): "For the HR and manager it is not so obvious to find all the approvals after the attendance table in the Attendance page. How about moving it out in a separate page only accessible to HR and Manager."

One sentence: **"When I sit down to clear what is waiting on me, I want one page called Approvals, so I do not have to open Attendance and scroll under a month table."**

- **Persona served:** HR Manager (densest user; at DTC-style clients, one person) and line manager.
- **CXO:** no change. Home keeps its one-count-per-kind rows. **Employee:** must not see the page, the menu item or its badge.

## 2 · What already exists (checked; count = 10 places)
Source: UX scan `01a` rows 1 to 10, plus my own reads today.
- **Confirmed (read `inbox_api.py`):** `get_inbox` and `get_nav_counts` both build from one helper `parts()` (line 1080). The parts are leave, expense, goal updates, attendance fixes, shift requests, policies and "my requests".
- **Confirmed:** the nav item for that list is called **"Notifications"** (`frame.html:62-65`), shown to everyone. The "To do" chip lives inside it. That is why HR does not find it: the name says news, not work.
- **Confirmed (grep, 0 hits for "held" in `inbox_api.py`):** held days are not in the inbox.
- **From UX scan, not re-read by me:** attendance fixes are decided only in the Attendance "Waiting for you" block (`portal.js` `acReviewQueue` / `acDecide`); the inbox row's "Open" sends you there. That block also shows rows the person cannot press yet; the bell does not count those. Two lists, two numbers.
- **Not checked:** the running portal; how long `get_nav_counts` takes for HR on DTC-sized data (DevOps OPS-3).

## 3 · Three ways, and the smallest one
| Way | What | Rung |
|---|---|---|
| Do nothing but point | Banner or badge on Attendance: "3 fixes waiting" | Configuration |
| **Conventional** | Move the attendance block to a new page. Nothing else moves | Customisation |
| **Better (recommended)** | The same move, plus the page also lists the other waiting kinds from the existing `get_inbox`, plus a menu item named Approvals for the right people | Customisation over existing calls |
| Reimagined | One page that decides every kind inline (UX Option B in full) | Customisation, but large; touches Home sheet, Team View, bell |

**Recommendation: the "better" row, cut thin (section 4).** Rung: **customisation** (move a block, one new menu item, one server gate). Rejected below it: *configuration* only renames "Notifications", which still shows to employees and still cannot decide attendance. Rejected above it: no new endpoint, DocType or app is needed, because the inbox already returns everything. This follows the UX scan's Option B, but I would deliver only the first half of it (UX itself says "two steps").

## 4 · Thinnest slice
**Needed to validate now (in):**
1. A sidebar item **"Approvals"** (and a short label on the phone bottom bar) shown only to people who can decide something. Employees get no item; a typed address drops them to Home.
2. On the page, **top: the attendance "Waiting for you" cards, moved as they are** (including the punch-fix card and "not yours yet" sentences). They leave the Attendance page. Same code, same server rules.
3. On the page, **below: the other waiting kinds from `get_inbox`** (leave, expense, goals, policies) drawn the way the Notifications "To do" chip draws them today, with leave and expense decided in the existing sheet.
4. The **badge on the Approvals item is the existing `get_nav_counts` number** (what the person can press today). One number, one writer.
5. The inbox row for an attendance fix says "Open" and must now land on Approvals, not Attendance (UX finding AP3).

**Needed before it can ship:** the nav gate and the page gate are decided on the server, not only by hiding a link; the group for a feature a company has switched off is not shown; the release step "compare `assets.json`" (OPS-6).

**Worth doing later (not in):** held days as a part in the inbox; removing the duplicate leave and goal lists on Team View; the bell and Home "See all" polish.
**Not doing:** shift-request and advance approval screens (no approver surface exists, UX AP6); "decide several at once"; filters, saved views, snooze or dismiss; email digests; moving the "Before payroll" and register-notice cards (they have no Approve button, they stay on Attendance); any new server call, cache or timer.

**One user outcome:** HR opens one page and clears every attendance fix and leave request in scope.

## 5 · Competitive headline
Whole products, from UX scan section 2 (read 6 Nov and 6 Dec 2026; search summaries, no trials):
- **Keka:** one Inbox with a "Take Action" tab and a count. **Workday:** My Tasks for work, notifications separate. **Zoho People:** one Approvals view; Zoho Payroll splits it into Leave and Attendance tabs. **BambooHR:** inbox icon plus a "Needs Your Attention" widget. **Frappe HR standard:** no inbox; I found no manager approvals view in its mobile app (negative from search, not checked in the app).
- **Headline:** the products with a work inbox keep **one place for work, named for work, and a separate place for news.** We have both, but we named the work place "Notifications". We are not behind on function; we are behind on the name and on attendance.
- **We will not copy:** Workday's filter builder (our HR has tens of rows, not thousands); sounds; hide-when-empty and per-category mute; snooze on work owed. **Why that helps our user:** one HR person who also does the accounts gets a short, boring, complete list, not a configurable tool.

## 6 · Kano class and demand
- **Class: Must-be for HR and managers, proxy (no survey).** Reason: every competitor above that has an inbox puts approvals in one place, and the request came from a first-hand look at the product. A page that is hard to find causes irritation; a findable one earns little praise. **Kano drift:** this is already an expectation.
- **Demand evidence:** **one** request, from Surbhi, 6 Dec 2026 (seen). I have no ticket, no customer quote and no lost-deal note. **Evidence required:** did any HR user (DTC especially) say they could not find a waiting fix? That would turn this from her observation into customer demand.
- **What would change the class:** if HR already finds the fixes through the bell badge and never scrolls, it is Indifferent and should shrink to "rename Notifications".

## 7 · Persona enhancements through the portal
| Persona | What the page does for them | Job served | In this slice? | Why |
|---|---|---|---|---|
| **HR Manager, single-HR (DTC)** | Approvals item with a badge; attendance cards on top; leave and expense under them; one page at month end | Clear everything waiting in one visit | **In** | It is her ask |
| **Line manager, 360 px phone** | Same page, one column, cards stack, a short bottom-bar label, decide with one tap with the reason showing | Decide between customers | **In** (one column is the default for a card list) | Check with the 360 px prototype |
| Manager **without** the attendance-submit right | Sees leave, goals, expense only; never an empty attendance group | Do not show a door that fails | **In** (it follows from the gate) | UX constraint C1 |
| **CXO** | Keeps Home's one-count-per-kind rows. No cards on this page | One number in five minutes | **Later / no change** | Already built; cards add nothing for them |
| **Employee** | Sees nothing new. Their own requests stay on Attendance and "My requests" | Must not be surveilled or shown others' work | **In, as a guard** | Server refuses; the link is absent |
| Frontline supervisor with the submit right | Same as manager. Words, not icons | | **In** | Same page |
| HR: held days to review | One more part in the list | Clear held days before payroll | **Later** | Not in the inbox today; flows by 086 already; ask Surbhi |
| Anyone: "Before payroll" and register-notice cards | Stay on Attendance | | **No** | No decision to take |

## 8 · The WOW
A single moment: HR taps **Approvals (4)** in the sidebar and sees the attendance fixes first, already the cards they know, with a one-line header: **"4 waiting for you. 2 more are not yours yet."** After the last Approve the header changes to **"Nothing is waiting for you."** and the badge disappears. No scrolling under a month table, and the number on the badge equals the number of cards they can press.
(Exact copy is for the designer; "not yours yet" rows stay quiet and uncounted.)

## 9 · Run-side reality (DevOps §1)
- No new container, queue, worker or dependency. No new endpoint if OPS-1 holds. Run cost near zero.
- **One real risk (OPS-3, inferred):** `_part_attendance_fixes` loads the whole queue and checks permission per row, so the count cost grows with queue size. Measure `get_nav_counts` for an HR user on a DTC-sized copy before we rely on a badge. Not measured yet. If slow, cap the count at "20+" rather than add a cache.
- Page loads once on opening. No polling, no timer (OPS-2). Do not cache (OPS-5).
- Release: after deploy, compare the sites volume `assets.json` with the image, then hard-reload (OPS-6).

## 10 · Success measures
| Measure | Baseline | Target | How |
|---|---|---|---|
| **Time for HR to open the first waiting attendance fix from Home or any page** (efficiency) | baseline unknown: measure first | 2 taps or fewer from any screen | Click path on the test sheet; badge to card |
| **Share of attendance fixes decided within 2 working days** (lagging, quality) | baseline unknown: measure first | Not lower than before, ideally up | Attendance Request creation vs. decision time, existing fields, one query before and after |
| **Employees who can open the page** | n/a | 0 | Automated permission test (a must-pass) |
| **Bell count equals cards you can press** | today they can differ (UX AP2) | equal on every tested login | Test on HR, manager with right, manager without |
Banned: page views of the new page.

## 11 · Risks (red-team)
- **Wrong people in or out.** The review right is the Attendance Request submit permission, not the manager role (UX C1; DevOps OPS-4). A role-list gate would lock out a shift supervisor who has the right, or let a plain manager see an empty door. Gate on the server on the same check the cards use.
- **Moving the block must not change rules:** raiser cannot approve, HR waits two working days where a manager can decide, `decided_as` set by the server, scope by company and branch, the `seen` token on punch fixes (UX C2 to C9). They are acceptance criteria, not options.
- **Whole-team view hides the block today** (`portal.js:5648` per UX). Moving it fixes this by accident; do not re-create it on the new page.
- **Two places is worse than one:** if the block is copied and not moved, HR has two lists. Move it.
- **10x data:** DTC-sized queue; see OPS-3. **Leaver or manager change mid-flow:** unchanged, the server decides.
- **Support tickets likely:** "where did Waiting for you go?" Cheapest guard: the inbox "Open" and the badge lead to the new page; a one-time pointer line is optional (question 5).
- **Cheapest way to find out before building:** ask one HR user to find a waiting fix on dev with no help, and time it.

## 12 · Thriving-workplace lens
- **Engagement:** no effect beyond clarity for HR. **Collaboration:** a manager's request gets a visible answer sooner. **Inclusiveness:** one-column cards at 360 px; words not icons; Hindi not covered (portal Hindi is not wired today, ALV-462). **Transparency:** nothing new is shown; the same rows to the same people, no ranking of individuals.

## 13 · Regulatory read (not a lawyer)
1. **Regime:** none new; employment record handling under DPDP, same data as today.
2. **Whose obligation:** the customer's. A page that lets HR decide on time helps them meet the notice and register duties already in force (counsel notes 21 and 27 Nov 2026).
3. **What becomes possible:** no new data, no new visibility, no automated decision. The only compliance event is who can open the page: an employee must not.
4. **Honest downside:** if the gate is wrong, a person sees colleagues' attendance reasons. Defensible only with a server check and a test.

## 14 · Subtract pass
Removed from my own draft: a "decide several at once" button, a Team View clean-up, the held-day part, a CXO card view, moving the two HR cards, a cache design. **Kept:** the move, one nav item, one gate, and re-pointing the existing inbox row.

## Open questions (for Surbhi)
| # | Question | My default | Blocks |
|---|---|---|---|
| 1 | Have you seen the existing **Notifications > To do** list? Is it hard to find, or is it not what you meant? (DevOps asks the same.) | It is hard to find because of its name; proceed with the Approvals page | The whole shape: if she means only a rename, the slice is Tier 3 and almost free |
| 2 | **"HR and manager":** HR plus anyone who holds the Attendance Request submit right? A plain manager without it would see only leave, goal, expense. (UX decision 1) | Yes | Nav gate and the page's groups |
| 3 | Show only what the person can press (as the bell does), or also the "not yours yet" rows (as Attendance does today)? (UX decision 2) | Both, with "not yours yet" quiet and uncounted. It is the lowest-change move | Whether the page and the bell can ever disagree |
| 4 | Do "Before payroll" and the register-notice cards stay on Attendance? (UX decision 3) | Yes | Size of the move |
| 5 | After the move, should Attendance show a one-line pointer "3 waiting, open Approvals"? | No; the badge does it | Support tickets |
| 6 | Should held days appear in the inbox now? (Not in it today.) | Later | A second slice |
| 7 | Is leave and goals on the new page what she wants, or attendance only? (UX Option A vs B) | Attendance on top, other kinds below, read from the existing list | Size: attendance-only is smaller but makes a third "waiting on me" place |
| 8 | **Evidence:** has any customer HR said they cannot find a waiting fix? | n/a | Kano class |

## Assumptions
- `[ASSUMPTION]` DTC-style clients have one HR user and a queue of tens, not thousands.
- `[ASSUMPTION]` The UX scan's line references (`portal.js`, `attendance_correction.py`) are right; I re-read only `inbox_api.py` and `frame.html`.
- `[ASSUMPTION]` Moving the block does not need a change to `acDecide` or the server rules.
- `[ASSUMPTION]` Kano class is a proxy; no survey was run.

## Kill criteria
Stop and shrink to "rename Notifications to something like Approvals and tell people" if any of these is seen:
- Surbhi answers question 1 with "that list is what I meant, I just did not know it was there".
- `get_nav_counts` for an HR user on DTC-sized data misses the 2.5 s budget and the only fix is a cache or polling.
- Moving the attendance block cannot keep every rule C1 to C9 unchanged without new server code.
- HR users, asked to find a waiting fix on dev today, find it in under a minute without help.

## Surbhi's decisions at the brief gate (6 Dec 2026)

1. **Build this** — an "Approvals" sidebar item with the existing count; the attendance "Waiting for you" cards moved onto it unchanged; the other waiting kinds below from `get_inbox`; the inbox row's "Open" re-pointed to it. No new endpoint, DocType, cache or polling.
2. **All kinds** — attendance fixes first, then leave, expense, goals, shift requests and policies on the one page. Held days stay **out of scope** (later).
3. **Who sees it: anyone with something to decide** — HR, plus any manager or supervisor who has approvals waiting (leave, expense, attendance where they hold the permission). Employees never see it, and the server refuses them. Attendance decision rights stay as they are (the Attendance Request submit permission); this slice does not widen them.
4. **"Not yours yet" rows: shown, in a quiet uncounted group** with the date they become yours; the badge counts only what the person can press today.

Still open (not asked at this gate): whether a pointer line stays on the Attendance page; whether any customer HR has reported not finding a waiting fix. The two HR cards (before payroll, register notice) stay on Attendance, as the brief proposes.
