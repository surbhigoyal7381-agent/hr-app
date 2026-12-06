---
slice: 099-approvals-page
artifact: 01a-ux-opportunities
author: hrms-ux-designer
date: 2026-12-06
mode: opportunities scan (no prototype)
read_from: worktree .claude/worktrees/099-approvals-page, branch slice/099-approvals-page, origin/dev 3a2fb816
tier: 2 (new screen, no new data; the moved section carries Tier 1 rules that must not change)
---

# 099 · A separate Approvals page for HR and managers — UX opportunities

**Surbhi, 6 Dec 2026:** "For the HR and manager it is not so obvious to find all the approvals after the attendance table in the Attendance page. How about moving it out in a separate page only accessible to HR and Manager."

Labels: **proven** = I read it in this worktree, file:line given. **inferred** = reasoned from proven things. **not checked** = said so. I read code only. I did not open the running portal, so nothing here says what a person sees on screen today, only what the code draws. No tenant staff names are used.

## 0 · The answer in five lines

1. **Most of the "one inbox" was built already** (slices 076 and 083). Home has "Pending for you", the bell and a Notifications page. So the idea is not new ground. The gap is narrower: **attendance decisions are the one kind the inbox sends you away to decide.** (proven, §1)
2. **There are two different lists for attendance fixes.** The Attendance page shows every waiting fix, including ones this person cannot press yet. The inbox and the bell count only the ones they can press today. So the same person can see "0 to decide" in the bell and a full list on the Attendance page. (proven, §1 rows 4 and 1)
3. **Surprise: most line managers never see the Attendance "Waiting for you" section at all.** It needs the Attendance Request submit right, not the manager role. "Accessible to HR and Manager" is therefore not one rule today. (proven, §4 constraint C1) ⚠ DECISION
4. **Recommendation:** one page called **Approvals**, built on the inbox calls that already exist, with attendance fixes drawn in full on it. No new server call, no new doctype. The user decides between this and attendance-only. (§5)
5. Employees must not get the sidebar item, and a typed address must not open it. The server already refuses them. (§4)

## 1 · REUSE FIRST — every place a decision for HR or a manager already shows

Counted at `3a2fb816`. **10 places in the portal show a decision waiting, 3 more places let a manager send work to HR (not decisions), and 2 places sit outside the portal.**

### A. Portal surfaces that show a decision waiting (10)

| # | Surface | Where (file:line) | Shows | Who sees it | Can decide here? |
|---|---|---|---|---|---|
| 1 | **Home "Pending for you"** card and its sheet | `templates/includes/ess/parts/home.html:44`; `public/js/ess/portal.js` `hmPaintPending` 8425, `hmDecide` 8546 | Leave, expense, goal/KPI, attendance fix, policy; oldest first. A CXO gets one count row per kind (8334) | Everyone with Home; rows depend on the part (`inbox_api.py:1080`) | **Leave and expense: yes**, in a sheet (8598). Goal, attendance fix, policy: "Open" only |
| 2 | **Notifications page**, "To do" chip | `portal.js` `nfLoad` 8805, `nfPaint` 8929; nav item `frame.html:62` | The same `get_inbox` answer as Home, plus notices | Everyone (the nav item has the word "Notifications") | Same as row 1 |
| 3 | **Bell and sidebar badge** | `portal.js` `ntBellBoot` 8686, `ntWorkOwed` 8143; bell `frame.html:176` | A number only: work owed plus unread notices | Everyone | No. Navigates |
| 4 | **Attendance page "Waiting for you"** (below the month table) | `templates/includes/ess/parts/policies.html:43` (the panel is `panel-att-record`, line 15); `portal.js` `acReviewQueue` 7960, called at 5666 | Every waiting attendance fix in scope, with Approve / Decline / See their month. Shows rows this person **cannot** press yet, with a sentence (`not_yet`, 7989) | Only if `can_review` (`attendance_correction.py:702`, `_may_review` 301) | **Yes**, `acDecide` 8054 |
| 5 | **Punch-fix review card** (inside row 4) | `portal.js` `acPfCard` 7595, chosen at 7969 | The old and new times side by side. Decided on the card with a token | Same as row 4; only HR decides a punch fix (`attendance_correction.py:1944`) | Yes |
| 6 | **"Before payroll" card** | `portal.js` `acPrepay` ~7010, inserted above row 4 | Changes filed by HR or a manager that wait for the employee's yes. Plus a count of requests managers filed that still wait for HR | HR only (`can_review`, 5666) | Withdraw only. Not a decision |
| 7 | **Register-notice month card** | `portal.js` `rnLoad` 7105 | Days changed by someone else, paper outstanding | HR only (5666) | No |
| 8 | **Team View: Pending Leave Approvals** | `templates/includes/ess/parts/team.html:55`; `portal.js` 15742 | Leave waiting, Approve / Reject inline | Managers (`nav-team`, 13718) | Yes |
| 9 | **Team View: Pending Progress Approvals** (goal and KPI) | `team.html:61`; `renderProgressApprovals` 15768, `actionProgressApproval` 15814 | Goal and KPI updates, Approve / Reject | Managers | Yes. On failure it prints "Could not load progress approvals." (15690), a raw failure (anti-pattern TV1, seen again) |
| 10 | **Employee drawer "Pending requests"** and the **Organisation Health "Pending leaves" tile** | `portal.js` 15429 and 15480 (`scActionLeave`); 15600; 15891, 15898; tile click opens Desk `team.html:137` | One person's pending leave with Approve / Reject; a count tile that opens the Desk list | Manager / HR | Yes in the drawer; the tile leaves the portal |

Rows 1, 2, 3 and the bell read **one** server call set: `inbox_api.get_nav_counts` (1119) and `get_inbox` (1162), which build seven parts from one helper `parts()` (1080). Proven.

### B. Places that send work toward HR (not decisions) (3)

| # | Surface | Where | What it is |
|---|---|---|---|
| 11 | **Whole team** (the `acState.team` view of the Attendance page) with the Today card | `portal.js` `acLoad` 5640, `trOpen`, `gmToday` 16870 | Days that need a look. Hides row 4 while it is open (`portal.js:5648`) |
| 12 | **Held-day send** (086) | `portal.js` 17892 to 18236; server `held_team.py:59` `held_days`, `:154` `send_held` | A manager sends held days to HR. Raises requests |
| 13 | **Bulk fixes** (096) "Fix for several people" | `portal.js:17701`, 18251 to 18514; server `held_team.py:327` `bulk_days`, `:385` `send_bulk` | A manager or HR files one reason for up to 20 people (`BK_MAX`, 18256) |

### C. Outside the portal (2)

| # | Surface | Evidence |
|---|---|---|
| 14 | **Frappe Desk lists**: Leave Application, Expense Claim, Attendance Request, Shift Request, Employee Advance | Only the Leave Application link is proven (`team.html:137`, `/app/leave-application?status=Open`). The other four are standard doctypes; **not checked** whether any link points at them |
| 15 | **Frappe To Do** | A query to HR lands in To Do and row 4 says so (`portal.js:7975`, "Read it in your To Do"). Not checked beyond that line |

### What the 18 Sep priority 15 became (item 15, "one inbox for every approval")
`/Users/mac/hr-app/docs/priorities/2026-09-18-priority-order.md:76`. **Built, in part:**
- Wave 2 was slice 042; the live build was slices **076** (Home Pending card and sheet) and **083** (bell, sidebar badge, Notifications page). Proven by the code in rows 1 to 3 and by `docs/slices/083-ess-notifications/`.
- An earlier inbox page `next-inbox.html` exists only on the old `/hrms-employee-next` page (`www/hrms_employee_next.py:3`). The live portal comment calls its route strings "discarded" (`portal.js:8160`). Proven.
- **Not built:** (a) shift requests have no decide screen, so the Home and the bell leave them out (`portal.js:8145`, 8356); (b) **Employee Advance has no approver surface that I found** in `inbox_api.py` or `hr_api.py` (inferred; I searched those two files and the portal for an approver call and found only create and list); (c) attendance fixes are listed but **decided on row 4**, because the inbox row's "Open" goes to `att-record` (`portal.js:8165`).

### What the inventory says
- Leave, expense and goal/KPI are each reachable in 2 to 4 places. Attendance fixes are decided in exactly one.
- Row 4 and row 1 disagree on purpose. The inbox counts only what the caller can press (`inbox_api.py:804` docstring, Surbhi 23 Oct 2026); row 4 shows the rest with a sentence. Any new page must pick one and say so.
- Row 9 and row 1 both list goal and KPI approvals. Row 8 and row 1 both list leave.
- Row 4 is hidden when "Whole team" is open (`portal.js:5648`). A manager on the team view cannot see their queue.

## 2 · How competitors handle it (whole products)

Reused from `docs/slices/083-ess-notifications/01a-ux-opportunities.md` §4 (read 6 Nov 2026), plus two new searches today. No trial accounts. No product screenshots viewed. Keka and Gusto help pages returned 403 then, so those rows are search summaries.

| Product | One inbox or per module? | Badge | Mobile | Label |
|---|---|---|---|---|
| **Keka** | One **Inbox** in the left nav with a count and a "Take Action" tab; notifications kept in a separate section | Yes | not checked | read (search summary), 6 Nov 2026 |
| **Workday** | One **My Tasks** inbox for work; notifications are "solely informational" | Yes | not checked | read (university guides), 6 Nov 2026 |
| **Zoho People** | One **Approvals** view for requests to act on and own requests; attendance regularisation also has its own path under Attendance. Zoho Payroll splits Approvals into Leave and Attendance tabs; a manager approves direct reports only there | not found | not checked | read, 6 Dec 2026 (zoho.com/people welcome guide; zoho.com/in/payroll help, Approvals pages). Zoho People and Payroll may differ. A community user complained read state hides whether work got done (083) |
| **BambooHR** | An inbox icon plus a "Needs Your Attention" Home widget, grouped by type; hides when empty | Number on icon | not checked | read, 6 Nov 2026 |
| **greytHR** | "To Do > Tasks" with an Open tab | dot on Message Center | not checked | read, 6 Nov 2026 |
| **Darwinbox** | I could not find their own help pages | | | not found |
| **Frappe HR** (standard) | No inbox. Leave Approver sees leave applications of their department; the mobile app is described for check-in, leave, claims, advances and slips, and I found **no manager approvals view in it** | none | PWA | read, 6 Dec 2026 (frappe.io/hr/mobile-app; docs.frappe.io leave approvers). A negative from search, not a check of the app |

**Pattern:** the products that have a work inbox keep **one place for work** and a bell for news, and each also keeps a Home widget. Zoho's split by type inside Approvals is the closest to "attendance as its own tab." This is evidence for a single Approvals page, and against making a second inbox beside the existing one.

**Not copied:** Workday's filter builder and saved views (our HR is one person with tens of rows); Keka's sound; BambooHR's "turn off a category" and its hide-when-empty (083 §4 reasons stand); any dismiss or snooze on work owed (083 rule).

## 3 · Persona by persona

| Persona | Idea | Job | Evidence | Size |
|---|---|---|---|---|
| **HR Manager, single-HR client (DTC style)** | "Approvals" in the sidebar with the word, a badge, and groups: Attendance fixes · Leave · Expense · Goals. Attendance cards exactly as row 4 draws them | Open one page at month end and clear it. Today, to find fixes you open Attendance, then scroll under the month table | Row 4 sits after the table (`policies.html:43`). HR is the densest user | M |
| | Keep the two HR cards (rows 6, 7) **on the Attendance page** | They are about people and payroll, not "waiting on me" | They have no Approve button | S (saves moving them) |
| **Line manager, 360 px phone (store manager)** | Same page, one column. Short label on the bottom bar ("Approvals"). Cards stack. Decide with one tap, with the reason shown | Decide between customers | Short bottom-bar labels pattern (ux-learnings) | M |
| | If the manager has no submit right, show them **leave, goals and expense only**, never an empty attendance group | Do not show a door that fails (ux-learnings: hide what a person cannot use) | `_may_review` (`attendance_correction.py:301`) | S |
| **CXO / founder** | **Do not give the CXO this page's cards.** Keep Home's one-row-per-kind counts (`portal.js:8334`). Optionally the page opens to the same counts and a tap opens the oldest | One number, five minutes | The CXO view is already built | S |
| **Employee** | **Must not see it.** No nav item, no tab, no bell number from other people's work. A typed `#approvals` drops to Home. Their own pending requests stay where they are (Attendance "Corrections you have asked for", `policies.html:48`) | The one-way rule: nobody's convenience costs an employee anything | `mayOpenPanel` resolves only a **visible** nav item (`portal.js:4798`, `frame.html:56` comment) | S |
| **Frontline supervisor with submit right** | Same as manager. Words not icons | | | |

## 4 · Constraints that carry over unchanged (the page only moves where decisions are shown)

| # | Rule | Proven at | What the page must do |
|---|---|---|---|
| C1 | **Who may decide attendance** = Attendance Request submit permission, not a role list | `attendance_correction.py:301`, `:2133` | Nav item and group depend on this. **⚠ DECISION (hrms-business-analyst, then user):** "HR and manager" means HR plus whoever holds submit. A plain Employee-role manager sees no attendance group (inferred from `not_yours_yet` comment, `:1982`, that most line managers "can never decide") |
| C2 | **The raiser cannot approve** their own request | `:1940` `not_yours_yet` | Card shows the sentence, no buttons. Do not copy the rule onto the page |
| C3 | **HR waits two working days** where a manager who can decide exists (`not_yours_yet`); a request the manager raised is not waited on; a punch fix is HR only, no wait | `:1926` to `:1999` | Draw `not_yet` and `can_decide` from the server, as row 4 does (`portal.js:7989`, 8001). Never compute the date in the browser |
| C4 | **`decided_as`** is stamped by the server, never sent by the page | `:1874`, `:2187` to `:2205` | `acDecide` must keep sending only name, approve, note, seen |
| C5 | **Scope:** `_refuse_outside_scope` for HR (permitted companies and branches); a non-HR reviewer keeps their queue; `to_review` and `review_queue_filters` | `:343`, `:1358`, `:2042` | Reuse `to_review` and `get_inbox`. No new filter |
| C6 | **Feature switches per company:** `manager_on_behalf_on` (unset means ON) gates raising for a report; module access and enabled features hide unsold tabs | `:1541`, `:679`; ALV-577 memory | Hide a group whose feature is off. A group is not greyed. Check `enabled_features` before showing |
| C7 | **The badge counts only what the person can press** (083 rule) | `inbox_api.py:804` | The page's group counts equal `get_inbox` counts. One number, one writer: `ntPaintBadge` (`portal.js:8645`) |
| C8 | **No dismiss or snooze** on work owed (083) | ux-learnings | A stale row says why it left, in words |
| C9 | Punch-fix decide takes a `seen` token | `portal.js:7969`, `:8054` | Keep it |

## 5 · The open question — one inbox for every approval vs attendance first (the user decides)

| Option | What it is | Reuse rung | Pros | Cons |
|---|---|---|---|---|
| **A. Attendance only** | Move rows 4 and 5 to a new page "Approvals". Nothing else moves | Customisation: move one block. No server change | Smallest. Exactly what she said | Creates a **third** place that says "waiting on me" for managers. The inbox's attendance row still says "Open" and must now go to the new page. Leave and goals still live on Team View and Home |
| **B. One page for every kind** (my recommendation) | New "Approvals" page draws the existing `get_inbox` groups. Leave and expense reuse the Home sheet. Goal/KPI reuse row 9's buttons. Attendance fixes use row 4's cards. Home card stays, with a "See all" to it | Customisation of existing JS over **existing** calls. No new endpoint, no new doctype | One place for work, which is the market pattern (§2). Retires the Team View duplicates later. Fixes the "bell says 0, page says 5" confusion by naming the groups | Larger. Touches `hmDecide`, Team View and the bell routes. Needs the C1 decision first |
| **C. Do nothing but point** | Leave row 4, add a link and badge on the Attendance nav item and a banner "3 fixes waiting for you" | Configuration | Almost free | Not what she asked. Does not fix the two-list problem |

**Recommendation: B, delivered in two steps.** Step 1 is her ask (attendance fixes on the Approvals page) **plus** the other kinds the inbox already returns, because they cost nothing extra to draw. Step 2 later removes the duplicates on Team View. **Reasons:** (1) the inbox exists, so A would add a fourth list for the same kind of work; (2) `get_inbox` already returns every kind, so B adds no server work; (3) the bell, Home and the page then agree on one number; (4) every competitor with an inbox has one place for work. **If she wants the smallest step, A is safe,** but the inbox row's "Open" must be re-pointed in the same slice or the sidebar badge sends people to the wrong page.

**Decide before design starts:**
1. ⚠ DECISION (user, with `hrms-business-analyst`): does a manager without the submit right see anything about attendance on this page? My default: no group, and a one-line note "HR decides attendance fixes" is not needed.
2. ⚠ DECISION (`hrms-product-manager`): the page shows what the caller can press **and** what they cannot yet (row 4 today), or only what they can (the inbox today)? My default: both, with the cannot-yet rows in a quiet "Not yours yet" group, uncounted.
3. ⚠ DECISION: do rows 6 and 7 (before payroll, register notice) stay on Attendance? My default: stay.

## 6 · Findings

| ID | Finding | Impact | Kind | Size | Severity |
|---|---|---|---|---|---|
| AP1 | Attendance "Waiting for you" is below the month table and hidden on Whole team (`portal.js:5648`) | High | Fix | M | P2 |
| AP2 | Two lists for one thing: row 4 shows rows the caller cannot press; the bell and Home do not | High | Improve | S | P2 |
| AP3 | The inbox row for an attendance fix says "Open" and lands on the Attendance page (`portal.js:8165`) | Medium | Improve | S | P3 |
| AP4 | Team View repeats leave and goal approvals that the inbox already holds (rows 8, 9) | Medium | Improve | M | P3 |
| AP5 | "Could not load progress approvals." printed raw (`portal.js:15690`) | Medium | Fix | S | P3 (anti-pattern TV1, second sighting) |
| AP6 | Shift requests and advances have no approver surface | Medium | New | L | out of scope; list for PM |
| AP7 | **Keep:** the inbox counts only what can be pressed, the rows say whose they are and until when, no dismiss. | | Keep | | |

## 7 · Subtract pass
Removed from my own draft: a Hindi-label table, a per-persona phone sketch, a "filters" section, an "AI summary" idea, a saved-views idea, and a notifications-merge idea. None is in her request. Not in this slice, for the user to decide: approvals for shift and advance; a "decide several at once" button; email digests.

## 8 · Not checked
- The running portal on any login. This is code only.
- Whether Desk lists for Expense Claim, Attendance Request, Shift Request or Employee Advance are linked from the portal.
- Performance of one page calling `get_inbox` and `to_review` together. Budget to hold: `nfr-budget.md` §2 (I did not re-read it for this scan).
- Hindi strings.

## 9 · Handoff note to `hrms-product-manager`
Pick A, B or C (§5), and answer the three decisions. The design step then needs a prototype with: manager on a 360 px phone, single-HR at 1440 px, CXO, and an employee with no item. Keep C1 to C9 as acceptance criteria.
