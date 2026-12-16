# 180 - UX opportunities scan: what a branch head does on a phone

Date: 15 Dec 2026. Mode: opportunities scan (no screens, no prototype). Risk tier: 3 (docs only; no code, no push).
Asked by Surbhi, 15 Dec 2026: "think of DTC's branch head, who have the reporting of 50 to 100 employees ... the mobile view is very cluttered at present because first the grooming red is lined up ... first evaluate all such cases of actions that a manager has to perform, and suggest a better ux for the phone responsive view first along with web design. all our clients have the mobile preferred usage."

**Learnings read first** (`ux-learnings.md`): P2 whole-product benchmark, P4 measure phones, P5 check the fact first, P7 persona ideas before the brief, P9/P10 (a mark that moves pay is named as money; a pay screen is shut by default), "exceptions before lists" (MH1), "no button where no action works", and the checklist items on read/done badges and on one idea under two names. Nothing contradicted the request.

## 0. The short version (bad news first)

1. **The clutter is not on Home. It is on Attendance, "Whole team".** The grooming card is drawn at the top of that page, above the filters and the days that need a look. It has **one row and one button for every direct report who has clocked in, with no cap**. For a branch head with 80 reports (70 in), I measured **9,676 px of page before the first thing a manager must act on** - about 12 screens of 360 x 800. [proven by measurement on a static render of the real code, see section 2]
2. **The colour is not the problem; the repetition is.** The grooming card holds no red-coloured element. What the eye meets is the words "Grooming red" **66 times** as identical buttons. The real red on that page sits further down, on "No clock-out" and "Absent" flags, where it belongs. [proven]
3. **The same job has several doors.** Leave can be approved in three places, attendance fixes in four, goal updates in three. A manager cannot tell which is "the" place. [proven by reading code]
4. **A branch head cannot do two things a branch head with a phone-less team needs:** apply leave for a report (HR roles only, `hr_api._leave_subject`) and decide a loan or advance (not on the Approvals page at `origin/dev`). [proven by reading code]
5. **The manager pages are English only in practice.** The grooming block has **0** `drT(` (the portal's translate call) in about 700 lines; the Whole-team day rows have 2 in about 115. The Approvals page has 112. [proven by count] Hindi lines in `hi.csv`: about 250 against 2,109 `drT(` calls in `portal.js`. [proven by count; whether any user is set to Hindi: not checked]
6. **What is already good:** a real Approvals page (slice 099) with inline Approve and Decline, "Tick all verified" bulk approve capped at 20, and a "Not yours yet" group; the manager step of approval levels (177); held-day send bar; a CXO Home that already shows **one row per kind with a count**. The fix is mostly **moving and ordering what exists**, not building.

## 1. What I read, and what I could not

| Item | Detail |
|---|---|
| Code read | `git show origin/dev` at **11035b63e** (fetched 15 Dec): `public/js/ess/portal.js` (30,891 lines), `public/css/ess/frame.css`, `panels.css`, `inbox_api.py`, `hr_api.py`, `grooming.py`, `attendance_correction.py`, `held_team.py`, `attendance_levels.py`, `templates/includes/ess/parts/{home,team,policies,approvals,drawers}.html`, `frame.html`. Copies are in the scratchpad, not the repo. |
| Live portal | **Not opened. No login, no tenant.** I did not touch any bench or any dev or production data. Docker shows several benches running; I left them alone. |
| Measurement | A static page that loads the **real** `design_system.html`, `frame.css` and `panels.css`, and builds the markup by calling the **real** `gmCard`, `gmRow`, `trDay`, `hmPendRowHtml` extracted from `portal.js`. The data is **made up** (names such as "Asha Sample 1", marked Sample in the files). Frames at **360 x 800 and 390 x 844** (Chrome headless; the page sits in an iframe because headless Chrome will not go narrower than 500 px). Pictures: `/Users/mac/hrlocal-data/ux-review/2026-12-15/` (outside the repo). |
| Limits of the measurement | Real tenant data will change row heights a little (long names, "no login" lines). The tenant brand colour was not applied (default tokens). Home's check-in card is drawn in its loading state, so Home numbers are **lower bounds**. Real Team View also has an "On Leave Today" and a "Late List" card between the tiles and the leave approvals that I did not draw, so that number is also a **lower bound**. |
| Not checked | Which DTC branches have the grooming card switched on (it needs the "Grooming Red Value" Salary Component enabled, `grooming.is_on`); whether the Attendance tab remembers "Whole team"; how many reports each DTC branch head really has; how often each action happens (section 3 uses stated assumptions); Hindi on any real handset; Surbhi's own phone screenshots (not given to me). |
| Prototype vs code | Everything below is **the code at `origin/dev`**. I did not compare it with any prototype. The grooming card was agreed as prototype v2 on 24 Oct 2026 (per `grooming.py`/`portal.js` comments), so **changing it needs Surbhi's yes** (prototype parity rule). |
| Slice 179 | A hotfix on a local branch, back end only, no screen. Not on dev. It changes nothing in this scan except that a manager can no longer approve **their own** KPI reading. |

## 2. Why the phone view is cluttered - measured

Test: a branch head, signed in on a phone, opens **Attendance, picks "Whole team"**. Made-up team, 360 x 800 unless stated.

| Reports (clocked in today) | Grooming rows | Identical "Grooming red" buttons | Page height | Distance to the first day needing a look | Screens of 800 px |
|---|---|---|---|---|---|
| 50 (45) | 45 | 42 | 8,569 px | **6,462 px** | 8.1 |
| **80 (70)** | **70** | **66** | 11,783 px | **9,676 px** | **12.1** (11.5 at 390 x 844) |
| 100 (88) | 88 | 83 | 14,127 px | **12,019 px** | 15.0 |

About **130 px per person**. The buttons that are not "Grooming red" are the 3 people already marked and 1 at the monthly limit in my data. [proven for these inputs; inferred for DTC]

**Causes, in the order a person meets them**

| # | Cause | Evidence |
|---|---|---|
| C1 | **The grooming card comes first and has no cap, no fold, no search.** `gmToday()` is called from `trOpen()` and draws the card above the filter chips. The server answers with **every** active direct report who has punched in (`grooming.today`, lines 1224-1273, no limit). | `portal.js` `trOpen`, `gmPaintToday`; `grooming.py` `today`; `policies.html` line 36 puts `#gm-today` above `#tr-bar` |
| C2 | **The repeated word is "Grooming red", on a button, 66 times.** The tag is amber and appears only on rows already marked (3 of 70 here). So the screen reads as "red" because of the word, not the colour. | measured: 0 red-coloured elements inside the card; `.ac-tag.warn` is amber (`panels.css` 2075) |
| C3 | **The jobs a branch head actually has are all below it:** the Held chip, "Fix for several people", Absent, No clock-out, and the day rows. | `trChips`; measured position |
| C4 | **Each flagged day has its own full-width "Ask HR to fix" button.** 14 days gave 14 more identical buttons. 14 name buttons are **20 px high**, under our 44 px phone floor. | measured: `tr-open@20` x 14 |
| C5 | **Team View is a wall of tiles.** One tile per report, each with a "Check-in history" button when goals are on. First pending leave approval is at **10,191 px** with 80 reports (6,643 px with 50, 12,555 px with 100). A lower bound. | measured; `portal.js` `loadTeamPanel` (line ~17617) |
| C6 | **The same job has many doors.** Leave: Home sheet, Approvals page, Team View card. Attendance fix: Approvals, "Ask HR to fix" row, Held view, Fix for several people, one person's month. Goal update: Home row, Approvals "Open", Team View "Pending Progress Approvals". | `hmPendOpen`, `AP_GROUPS`, `team.html` |
| C7 | **Two ways to ask "what is waiting on me", two numbers.** Home counts work owed (`ntWorkOwed`, which skips only `my_requests`). The Approvals tab badge is approvals **plus policies to read** (`apGate`: `AP.n = approvals_total + pol`). [inferred: I did not see the two numbers differ on a screen] | `portal.js` 8226-8236, 8993-9001 |
| C8 | **Home's "Pending for you" is oldest first across all kinds, 5 rows, then "See all N".** Each row needs 2 taps (open the row, then Approve). First row sits at about **400 px** (a lower bound), so Home itself is not the buried one. Nothing ranks by what is about to go to HR (177 wait days) or month end. | `hmPendingRows`, `hmPendRowHtml` |
| C9 | **The bottom bar is Home, Attendance, Approvals, Finances (and Trends for leaders).** Approvals appears only when something waits or the person holds the review right, so the bar changes shape. Team View is not on the bar; it is behind the menu. Finances (own pay) holds a slot a manager might want for the team. | `drawers.html` 66-95; `apPaintNav` |
| C10 | **Red on an ordinary count.** Every `.nav-badge` is `var(--red)`, including the Approvals count. Already logged three times (PF4, NB4). | `frame.css` 208-212 |
| C11 | **Words a branch head cannot read in Hindi**, see headline 5. | counts above |

**Where red is used on the Whole-team page (proven):** only on the "bad" flags ("No clock-out", "Absent: ..." chip, dot and label). Amber: "Held" chip, "warn" flags, the tag on a marked grooming row. Home (my render): no red, no amber.

## 3. Action inventory - everything a branch head does in the portal

Taps are counted **from Home on a phone, by reading the code; I did not run these flows**. "Frequency" is **[ASSUMPTION]** for every row: I have no DTC counts. DTC facts I can lean on come from Surbhi's own memory notes of 12-13 Dec and are **not re-checked today**: about 214-272 held days across the company in Dec (more than were cleared); 149 November requests filed centrally; some DTC reports have no login (the notes say 441 logins; the headcount behind that is not re-checked).

| # | Action | Where it lives (screen, tab, card) | Taps from Home (phone) | What it does on the phone today | DTC frequency [ASSUMPTION] |
|---|---|---|---|---|---|
| A1 | See who is in, on leave, late | Team View > Team Attendance: stat chips, tile grid, On Leave Today, Late List (menu, not bottom bar) | 2 (menu, Team View) | One tile per report; 80 tiles = a very long page; Late List is a table | Daily |
| A2 | Approve or decline a leave | (a) Home > Pending for you > row > sheet; (b) Approvals tab > Leave group (inline Approve / Decline); (c) Team View > Pending Leave Approvals | (a) 2; (b) 2; (c) 3+ | Sheet or inline; decline asks "Why are you declining?" (max 140 characters); the Approvals row shows the approver's own balance after the leave | Weekly, a few at a time |
| A3 | Decide an attendance fix an employee raised (levels, slice 177) | Approvals > Attendance fixes (10 rows, then "See all"); "Clear for HR" or "Approve" by tenant rule; proof check first where proof is required; "Not yours to clear" quiet group | 2 for one; **3 for up to 20** (Tick all verified > Approve N verified) | Inline buttons; bulk only for **verified** rows; manager has a wait window (default 2 days) before HR takes it | Month-end peaks |
| A4 | **Fix a day for a report** (including one with no phone or no login) | Attendance > picker "Whole team" > a day row > "Ask HR to fix" > reason list + a required written reason > send. Server door: `raise_for_report`; scope is the reporting line (`reports_to`); I found no check of the report's own login in `_subject`. | 5-6 plus typing | One row at a time; **HR decides**; the manager's name is recorded in the request | Daily at some branches |
| A5 | **Held days** (one scan only, 086) | Attendance > Whole team > **Held** chip (below the grooming list) > "Add missing time" > hour, minute, AM or PM > reason (Forgot to scan / Machine not working / Other) > Done > "Send N to HR" > confirm | **about 7 for the first day, about 6 for each next**, then 2 to send (inferred; picker detail not run) | Row by row; send cap per company (default 50) | Month-end; **the biggest job**, per the 12-13 Dec notes |
| A6 | Fix **absent** days for several people (096) | Attendance > Whole team > "Fix for several people": up to 7 days, up to 20 people per send, a shared reason as an opt-in tick | many (date range, ticks, reasons) | A grid; typed reasons per person by default | Month-end |
| A7 | Mark a **grooming red**, undo it, record the review, raise it with HR | Attendance > Whole team > the grooming card (first thing on the page) > "Grooming red" on that person > sheet with reasons (a tick "I told them in person" when the report has no login) > Mark. Undo until midnight. At 3 marks: "Record the review" or "Raise it with HR". | 3 for one person (+ 2 to open the page) | The list of every clocked-in report; a mark is a pay deduction (P10); a manager is never sent a rupee figure | Daily **view**, rare **action** per person |
| A8 | Approve an expense claim | Home row > sheet (bill opened on tap) > Approve; or Approvals > Expenses | 2 | Only if the person is the named approver. "No bill attached" shown in grey, not red | Occasional |
| A9 | Approve a goal or KPI update, or goal evidence | Home row or Approvals > Goal updates > "Open" > drawer > Approve / Reject; Team View > Pending Progress Approvals | 3 | Opens a desktop-style drawer | Weekly |
| A10 | Answer goal check-ins (176) | Home > "Check-in notes to answer" (one summary row, no names) > replies page; own check-in due card; per-report "Check-in history" on each Team View tile | 2-3 | One row per goal; Send asks to confirm | Per cycle |
| A11 | Approve a shift change | Approvals > Shift requests (past-start ones cannot be decided) | 2 | Inline | Occasional |
| A12 | Review a team appraisal | Goals (Performance) > Reviews > "With You" | 3+ (menu) | Not in Home or Approvals counts | Cycle only [not checked at DTC] |
| A13 | Read notices; **send** a notice | Home > Notices card. "Send a notice" is drawn only for Notice Sender holders. | 1 / 2 | Unread only | Read: daily. Send: not a default right |
| A14 | Write a manager note on a report | Team View > Manager Notes > "+ Add Note" | 3 | A form with dates and a picker | Rare |
| A15 | **Apply leave for a report** | Leave modal "Apply on behalf of" is for **HR roles only**; a branch head is refused ("You can only apply for leave for yourself", `hr_api._leave_subject`). | - | **Not available to a branch head.** A report with no phone must ask someone else | Not known |
| A16 | **Decide a loan or advance** | Employee side only on the portal (`adv-req`). The approver is whoever holds the Loan Approver role, not the branch head by default. No loan group in `AP_GROUPS` and none in the Inbox parts at `origin/dev` (the only loan part is HR's reminder to `/app/employee-advance`). **Surfaces searched:** `AP_GROUPS`, `inbox_api.PARTS`, `ADV` block, nav items. | - | **Nothing for a branch head** unless given the role; then the Desk | Not known |
| A17 | Own check-in, own leave, own punch, own pay | Home hero, Attendance, Finances | 1 | Out of scope here, but they share the phone and the bottom bar | Daily |

**Count of doors:** 17 actions, **9 different screens, tabs or views** (Home, Attendance/Whole team, Held, Fix for several, Approvals, Team View, Goals > Reviews, Notices, Check-in page). The three most frequent jobs for a branch head with a floor team (A4, A5, A7) are all on **one** screen, and all behind the grooming list.

## 4. People and what each needs

| Persona | Device, moment | What "good" is | What the screen does to them today | Design rule |
|---|---|---|---|---|
| **Branch head, 50-100 reports** | Phone, on their feet, minutes between customers | One look: who is not in, what needs me, done. Acts on the exception, not the list. | 9,676 px of grooming rows before the work. Names of 70 staff each beside a pay-affecting button, visible to anyone glancing at the phone on a shop floor. | Needs-you counts first; list only on request. |
| **Report with no phone or no login** (how many at DTC: not re-checked) | Never opens the portal | Gets paid and credited correctly; knows what was said about them | Held and absent days are fixable by the manager (A4-A6) but there is **no "acting for Ravi" screen**; the person lives as one row in a list. Leave cannot be filed for them (A15). | A person page for the manager acting for a report: says who is acted for, says HR sees the manager's name, offers the preset reasons only, a tick "I told them in person" (the pattern the grooming sheet already uses). |
| **Report who reads little** (English or any text) | Phone, maybe, or told in person | Does not need to read anything to be treated fairly | Reasons are preset on held days (good). Grooming and day-row words are English only (0 and 2 `drT`). | Words **and** pictures on the manager's presets; the manager is the interface, so the manager's screen must be in the manager's language and the employee must be **told in person** (tick) when no login exists. Not "uneducated": never a label in the product. |
| **Area manager** (reports are branch heads; deeper reports in the hundreds) | Phone and laptop | Which branch is behind, not which person | `trState.depth` defaults to `"direct"`; a deep view exists for one person's month (`_reports_to(deep=True)`) but I found no per-branch roll-up of "needs you". | Counts per branch, one level down on tap, never a 400-row list. Later, not this slice's first cut. |
| **HR Manager** | Laptop, month end | Sees which branch heads have not acted; acts on the pile | Has `hr_groups` ("with managers", "declined") from 177 and the review queue. | Same Approvals page; make sure the numbers agree with the manager's. Nothing new needed. |
| **CXO** | Phone | One number | Home already draws one row per kind with a count (`hmPendingRows`, CXO branch). | **That pattern is the model for a branch head**; no change for CXO. |
| **Employee** (one-way rule) | Phone | Knows who acted for them, fair | A manager acting for them is recorded in the request; the grooming mark tells them at once with the reason. | Anything made easier for the manager must **also** tell the employee and show the manager's name. Moving the grooming list down must not hide a mark the person was owed a notice for. |

**Usage bias and psychology (my reading; nothing here is tested with users)**

- **Red as shame / a menu of punishments.** A screen that offers "Grooming red" next to every name every morning makes marking the default thing to do with a list of staff. It also puts staff names beside a pay action on a handset customers can see. [Risk; inferred] This is why a count plus a deliberate "Mark someone" is better than a list, **not** because marking is bad: the rule is Surbhi's and counsel-checked (slice 066).
- **Alert fatigue.** Red on every count (C10), a number that includes "policies to read" (C7), and per-request notices in competitors (section 5) all teach people to stop looking. The bell is also all DTC has: email is muted and the tenant domain has no mailbox (13 Dec note), so a **digest has to live inside the portal**, not in email.
- **Clearing a list without reading it.** Oldest-first, one tap per row, and "Approve N verified" invite a thumb to run down the page. Keep the **verified-only** gate; show **who and which day** on the confirm; never add "approve all" for leave or expenses (money and cover). Workday itself caps bulk at 100 and keeps critical errors out of the bulk grid (read, section 5).
- **Authority and omission.** A branch head fixing 40 held days for staff who cannot read is exercising power over pay with no check from the employee. The server records the manager and HR decides (good). The screen should say so in words, every time.
- **Dignity.** Design for "reads slowly" and "has no phone", never for a label. No icon-only screens: words beside icons, in the manager's language.

## 5. Competitors - whole products (all **read**, from search summaries on 15 Dec 2026; no trial account, **no product screenshots viewed**, no Keka help page opened (it often returns 403))

| Product | Manager queue on a phone | Bulk | Acting for someone else | Language | Source |
|---|---|---|---|---|---|
| **Keka** | One **Inbox** in the app for leave and attendance requests (App Store text) | **Bulk regularisation is a web function** (Time Attend > Attendance Tracking > Bulk Regularisation) and one help page says it **skips the usual approval workflow**; no source on mobile bulk | Managers and HR regularise for many at once (web) | not checked | [Keka Bulk Attendance Regularisation](https://help.keka.com/admin/admin-help/bulk-attendance-regularisation); [Keka mobile guide](https://help.keka.com/user-guide/managing-leave-and-attendance-with-kekas-mobile-app) |
| **greytHR** | Explore > To Do > **Review**; one request at a time; Active and Closed tabs; managers can reject swipes | **Admins** can approve, reject or forward many on the web Review page (March 2026 note); not shown for managers on mobile | not checked | not checked | [greytHR review leave requests](https://www.greythr.com/help-ess-mobile/review-requests/review-leave-requests); [greytHR workflows](https://www.greythr.com/help-admin/workflows/review-monitor-track-workflows/) |
| **Darwinbox** | App Store text: view and approve leave, attendance, requisitions; **push notices**; features depend on role and company setup | none found | none found | **Hindi among about 20 languages** (store text) | [Darwinbox App Store](https://apps.apple.com/in/app/id1268513740) |
| **Zoho People** | Approvals tab (Home > My Space) or Attendance > Team > Regularization; **direct reports only**; one at a time | none found | Zoho Payroll has a page on managing leave and attendance on behalf of employees (admin side) | not checked | [Zoho regularization](https://help.zoho.com/portal/en/kb/people/administrator-guide/attendance-management/operations/articles/managing-regularization-requests); [Zoho on behalf](https://www.zoho.com/in/payroll/help/employer/employees/leave-and-attendance.html) |
| **Workday** | Inbox / My Tasks | **Bulk Approve** where the process allows it; **100 at a time**; the Inbox filter applies; **critical validation errors are left out of the bulk grid**; mobile bulk **not confirmed** | Delegation; delegated items are left out of the delegate's bulk grid | not checked | [Workday bulk approval](https://doc.workday.com/admin-guide/en-us/manage-workday/business-processes/manage-business-processes/mcc1590008202670.html); [Texas A&M job aid](https://it.tamus.edu/workdayservices/training/job_aid/bulk-approve-under-my-tasks) |
| **SAP SuccessFactors** | To-Do > Approve Requests; SAP's own notes describe mobile time-off approval problems | "Mass approve" in the To-Do screen (b1702); mobile **not confirmed** | not checked | not checked | [SAP KBA 2452969](https://userapps.support.sap.com/sap/support/knowledge/en/2452969); [SAP KBA 3722650](https://userapps.support.sap.com/sap/support/knowledge/en/3722650) |

Outside the six, also **read**: Humanforce lets a manager tap and hold or "Select all" on mobile ([Humanforce](https://help.humanforce.com/hc/en-au/articles/6949598225039)); one vendor (althr.my, not Darwinbox) shows "On Behalf Of" then "Bulk Approve" on mobile ([althr.my](https://help.althr.my/support/solutions/articles/44002237474-how-to-bulk-approve-team-requests-for-leaves-mobile-app-)); Attendo offers a blue-collar HR app in **11 Indian languages** with photo punch-in ([Deccan Herald](https://www.deccanherald.com/connect/attendo-gives-blue-collar-staff-an-hr-app-in-their-own-language-4236059)).

**What the evidence says, and its limit.** Every product I read has **one inbox, one request at a time on a phone, bulk on the web or for admins**. I found **no** source showing a branch-head queue at 50-100 scale on a phone, and no benchmark of a grooming-style list. So the competitors do not tell us the answer; **our own measurement does**. Alvoraa is already ahead on the phone for verified bulk approval.

**Deliberately not copying**
- **Per-request push to every manager.** Alert fatigue; email is muted at DTC; the bell stays the single channel.
- **Keka's bulk regularisation that skips the approval workflow.** Our rule is evidence first and HR (or the level rule) decides; slice 177 and counsel's notes on punches say so.
- **"Approve all" for leave or money.** Workday needs a special permission and a cap for this; we have the verified-only gate.
- **A dense task grid with filters on a phone** (Workday, SAP). Wrong size for a branch head on their feet.
- **Any ranking of people by a score for the manager** (refusal: no view that lets a manager rank or watch one person).

## 6. Ideas, phone first and then web

Persona, idea, the job, evidence, rung on the cost ladder (`no-over-engineering.md`: already there > configuration > customisation > new code), size. **Ideas only. The PM decides what enters the slice.**

| # | Persona | Idea (phone first, then web) | Job it serves | Evidence | Rung, and why cheaper rungs fail | Size |
|---|---|---|---|---|---|---|
| I1 | Branch head | **Grooming as a count and a door, not a list.** The card shrinks to one line: "Grooming red: 3 marked this month. Mark someone." Tapping opens a **searchable sheet of people who have clocked in**; picking one opens the **same reason sheet that exists today** (`gmOpen`). Web: same card, same line. | Takes 66 repeated buttons off the page and makes a pay mark a deliberate act | C1, C2; 9,676 px | **Customisation** of one card. Already-there fails (no collapse exists). Configuration fails (nothing to switch). | S-M |
| I2 | Branch head | **Put the work first on Whole team.** Order: counts line ("Held 9 · Absent 5 · No clock-out 6"), then the day list, then grooming last. Even without I1, move the card below the list. | The job they came for is on the first screen | C3: today the first day is 9,676 px down | **Customisation** (move a block; chips already carry the counts) | S |
| I3 | Branch head, CXO pattern | **"Needs you" on Home as counts by kind**, the way the CXO's Home already draws it ("Leave 3 · Attendance fixes 7 · Expenses 1"), then tap a kind. Ordered by what is about to move: leave starting soonest, fixes about to go to HR after the wait days, held days near month end. Web: the same card, with the first two items per kind. | One look, then act | `hmPendingRows` CXO branch; C8 | **Customisation**: reuse the CXO branch for a manager above a threshold. New code only for the ordering rule. | M |
| I4 | Branch head | **Two doors, each with one verb.** **Approvals** = "what people asked you for" (leave, fixes they raised, expenses, goals, shifts). **Fix for my team** = "what you ask HR for" (held, absent, no clock-out, grooming). Home shows counts for both. Remove the third door for leave (Team View card) and the duplicate goal door, or make them links to Approvals. | Stops "which door?" | C6 | **Customisation**; fewer screens, not more | M |
| I5 | Branch head, report with no phone | **"Acting for Ravi" page.** From a row, open a page headed by the person's name and a plain banner: "Ravi has no phone login. You are acting for him. HR will see your name." Last 7 days, the preset reasons as large buttons (Forgot to scan, Machine not working), the time pickers that already exist (`pfxPicker`), and the tick "I told Ravi in person". After sending: what was sent and who decides. | Fix a day in about 2 minutes, with no typing | A4-A5; grooming already has `has_login` and the "told in person" tick | **Customisation**: compose existing panel parts. No new endpoint if `raise_for_report` is reused. | M |
| I6 | Branch head | **Bulk with a check step, kept small.** Keep "Tick all verified" (max 20) for fixes. Before the send, a sheet lists **who, which day, what time** and says "You are approving 8. HR is told". Held days keep their send bar. **No bulk for leave or expenses.** | Speed without rubber-stamping | Workday's cap and exclusions (read); A3 | **Customisation** of an existing confirm | S |
| I7 | Branch head | **Team View on a phone = exceptions first.** "3 on leave · 7 not in yet · 2 late" with names only for those; the other 68 behind "All 80 people" with search. Web: the same, tiles kept for a small team. | Exceptions before lists (MH1) | C5 | **Customisation** (draw fewer tiles by default) | M |
| I8 | Report who reads little | **Make the manager pages translatable, then review the Hindi.** Wrap the grooming card, day-row flags and "Ask HR to fix" in `drT`; add lines to `hi.csv`; **a native reader reviews** (learnings: machine Hindi is a draft). | Manager and report can use their own language | 0 and 2 `drT` counts; `hi.csv` about 250 lines | **Customisation**; an existing mechanism | S-M, plus review time |
| I9 | Branch head | **Acting on behalf is announced to the employee.** For any fix a manager files for a report: the employee's own month shows "Raised for you by Sanjay, 12 Dec" (the request already records it). Not a new notice. | One-way rule | A4; one-way rule | **Already there** (check only) | S |
| I10 | Branch head | **No red on a count.** Count badges go neutral; red stays on "No clock-out" and "Absent". | Colour means something | C10, PF4, NB4 (third sighting) | **Customisation**, CSS | S |
| I11 | Area manager | **Per-branch "Needs you" counts**, tap a branch to see its branch head's counts, tap again for people. No person-level list at the top. | See which branch is behind | `depth`, `_reports_to(deep=True)` | **New code** (a roll-up); do later | M-L |
| I12 | HR Manager | **No new screen.** Check HR's Approvals and the manager's number agree, and that "with managers" (177 `hr_groups`) stays. | Month-end | `hr_groups` | **Already there** | S (check) |
| I13 | Branch head | **A "since you last looked" line in the bell** (one notice: "4 fixes waiting, 12 held days, month end in 9 days"), **in the portal only**. | A digest without email | Email muted; tenant has no mailbox | **Configuration or small code** on the existing bell; verify the bell can carry it | S-M |

**Suggested first cut for the PM to weigh (my recommendation only):** I2 and I1 (the page Surbhi named), I10, I6's confirm, and I8's wrapping. They are all small, all on existing parts, and all measurable by the same test (distance to the first action). I3 to I5 are the larger design and need the prototype. I11 and I13 can wait.

**One conflict to name.** Moving or shrinking the grooming card helps staff (no mass-marking prompt) and helps the manager's phone, but slice 066's prototype v2 was approved, so **this is a change Surbhi has to say yes to**. It does not touch the counsel-checked rules (limit of 3, told at once, one reason).

## 7. Decisions and questions (marked for the person who must answer)

| # | ⚠ | Question | Why it changes the design | Owner | My default |
|---|---|---|---|---|---|
| Q1 | ⚠ DECISION | Is "the grooming red lined up" the **Whole team** card I measured? I have no screenshot of her phone. | If she meant another place, the first cut changes | Surbhi | Assume yes; confirm with one screenshot |
| Q2 | ⚠ DECISION | May the approved grooming card (prototype v2, 24 Oct) change to a count plus a search sheet (I1)? Options: (a) keep the list, move it last; (b) count + search sheet; (c) list only when 8 or fewer people. | Parity rule; (c) adds a second behaviour to test | Surbhi | (b): one rule, deliberate act |
| Q3 | ⚠ DECISION | Two doors with two verbs (I4): are **Approvals** and **Fix for my team** acceptable names? | Fewer screens; touches menu words | Surbhi / PM | Yes |
| Q4 | ⚠ DECISION | May a branch head **apply leave for a report** (today HR roles only)? | Needs a permission and a security look; counsel on records filed by others | Surbhi, then `hrms-security-privacy-engineer` | Not in this slice; list for PM |
| Q5 | ⚠ DECISION | Should a branch head decide loans or advances? Today a Loan Approver role does. | Money; approver rule is the company's | Surbhi | Leave as is |
| Q6 | Question | Real frequencies per action, and the real number of reports per branch head, at DTC. I used assumptions. Option: Surbhi lets me ask two or three branch heads, or authorises a **read-only count** of requests by type. | Decides which idea matters most and whether 20 per bulk send is enough | Surbhi | Ask two branch heads |
| Q7 | Question | Is any DTC branch head or report set to Hindi, and who reviews the Hindi? | Decides I8 | Surbhi | Not checked; native review needed |
| Q8 | Question | The bottom bar: keep Finances in the manager's four slots, or give managers a Team slot? | One-way rule not at stake (managers only); changes the bar | PM | Keep; do I4 first |

## 8. Experiments (to run before anything is trusted)

- **E1:** give two real branch heads (50+ reports) the phone and ask them to find "who has not scanned out" and "mark one person". Time it. Today's page should take them past 12 screens.
- **E2:** the same two tasks on I1 + I2 once drawn. Success: first action within 1 screen; marking still takes no more than 4 taps.
- **E3:** show the Hindi draft of the day rows to one native reader before any shipping.

## 9. Subtract pass

Removed from this document before handing it over: a full persona-by-persona competitor table for the employee and HR sides (the brief asks about the manager queue only); a plan for voice input and read-aloud (put under "not in this slice"); and a per-branch dashboard design. I kept the inventory complete because Surbhi asked for **every** action.

**Not in this slice (for the PM to decide):** voice notes or read-aloud for staff who cannot read; a manager "undo all"; per-branch roll-ups (I11); WhatsApp notices (needs counsel and a tenant decision); a leave-for-a-report right (Q4); personal filters on the Whole-team list.

## 10. Hand-off to the PM

- Facts to put in the brief: sections 0 and 2 (numbers), section 3 (inventory).
- Open before the brief can close: Q1, Q2, Q6.
- No prototype yet, as asked. After Surbhi approves the brief, the design step builds one on the design-system tokens, at 360 and 390 px and at 200% text, with a team of 100.
- Measurement pictures and the render files are in `/Users/mac/hrlocal-data/ux-review/2026-12-15/` and the scratchpad; no screenshot and no tenant data is in the repo.
