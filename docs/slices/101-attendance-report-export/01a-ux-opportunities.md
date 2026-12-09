# Slice 100 — UX opportunities scan: Attendance report export, held filter, branch group-by

**Mode:** opportunities scan (no prototype). **Date:** 8 Dec 2026. **Owner:** `hrms-ux-designer`.
**Risk tier (usage-discipline §1):** **Tier 1.** A file of attendance for up to a whole company leaves our controls, and the scope of who may download it is a permission question. I went one tier up on purpose.

## What I read, and what I did not

| What | Where | Label |
|---|---|---|
| The team view code: `trState`, `trLoad`, `trBar`, `trSet`, `trChips`, `trRows`, `trPager`, `hdlLoad` | `/Users/mac/hr-app` working tree, branch `dev`, HEAD `9ab39cee`, `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` lines 17546-17960 | Proven (read) |
| The same region on `origin/dev` (`2b078baa`) and on `c78d8117` | Same code. Only the line numbers differ (`trState` is at line **17856** there, **17546** here) because this checkout is behind. I diffed `team_days` and the `trState`..`hdlLoad` block between my tree and `origin/dev`: **no difference.** I cite function names, not line numbers | Proven (diff) |
| Server: `team_days` | `attendance_correction.py` ~2321-2540 | Proven (read) |
| Server: `held_days`, `_team` | `held_team.py` | Proven (read) |
| Scope helpers `permitted_companies`, `permitted_branches`, `permitted_employee_filters` | `hrms/hrms/alvoraa_hr_core/access.py` | Proven (read) |
| Panel markup | `templates/includes/ess/parts/policies.html` 15-45 | Proven (read) |
| Existing exports in the portal | `performance_api.export_cycle_kpis_csv`, `pdExportCSV`, `calExportCsv` in `portal.js` | Proven (read) |
| Frappe's own Excel writer | `frappe/utils/xlsxutils.py` has `make_xlsx` and `build_xlsx_response`, read inside container `hrlocal-bench` | Proven (read) |
| Local data | `hrlocal-bench`, site `ppj.localhost`, read-only query: 410 active employees, 7 branches, 1 active employee with no branch, 6 `Held` attendance rows, hold switch **off** for PP Jewellers and **on** for Sample Retail | Proven (query) |
| Competitors | Help pages through web search, 8 Dec 2026 (see §3) | Read / not checked, labelled per line |

**Not done: no browser capture.** I signed in as nobody. Every statement about "what a person sees" is read from the code, not seen on a screen. Where it matters I say "run it in a browser first".
No code was changed. No data on the bench was changed.

---

## 1. The current screen, honestly

**Frame.** Someone who looks after attendance (HR Manager, System Manager, or a line manager) is on the Attendance page, has chosen "Whole team", and wants the days that need a look, on a laptop most of the time, sometimes a phone.

**What a person sees, top to bottom** (read from `trBar`, `trChips`, `trRows`, `trPager`):

1. Page title "Attendance", sub-line "Whole team · days that need a look".
2. The manager's Today card (`gm-today`), only where it applies.
3. **Filter bar**, wrapping row of labelled boxes: From, To, Person, then **Department** and **Branch** only when the people in view span more than one, then **Group by** (Person or Date), then **Show** (direct reports or everyone below) for line managers only. HR does not get Show, because the server says `everybody`.
4. **Chips row**: Everything, then the amber **Held N** chip (conditions in §2), then one chip per kind of problem with its count, then, for managers who can act, a button "Fix for several people".
5. The list, in groups (a heading with the person or the date, and "N days" or "N people"), each day a row with a coloured dot, status, times, hours, punches.
6. A pager: "Showing 1-50 of 1,243", Previous, Next. Page size is 50 (`trState.size`).

**Where the eye goes.** First to the chips, because they are the only coloured things on the page (amber Held, red and amber dots). The filter bar is plain boxes of equal weight and reads as one band.

**What is already crowded.**
- HR on a laptop: up to **six** controls in the bar (From, To, Person, Department, Branch, Group by). A line manager: up to seven. On a 390 px phone each box is `flex: 1 1 140px`, so about two per row: HR's bar is **three rows of boxes before the first chip** (`panels.css` 2628-2629). Inferred from the CSS, not measured.
- The chips row is already one chip per problem plus Held plus a button.

**How I would handle the crowding: add no new control to the filter bar at all.**

| Her ask | Where it goes | New controls on the bar |
|---|---|---|
| Branch group-by | One more option in the existing **Group by** box. | 0 |
| Held filter | The Held chip that already exists (see §2 and Decision D2 for what it should mean for HR). | 0 |
| Export | One compact, right-aligned outline button at the right end of the chips row (the place that already holds "Fix for several people"). Label: "Download", with the count in it ("Download 1,243 days"). Surbhi's 6 Dec rule: actions on the right, one line, sleek. | 1, in the chips row, not the bar |

On a phone the button wraps onto the next line and stays 44 px tall. It should not be hidden by width: a rule that hides a button at a width with no visible reason is the thing the learnings warn about. Whether it should show on a phone at all is a security question (D7).

**Findings on the current screen, found while reading:**

| ID | Finding | Impact | Kind | Size | Severity | Evidence |
|---|---|---|---|---|---|---|
| AR1 | **Once HR picks a Branch (or a Department), that control disappears and they cannot clear it.** `trBar` builds the Branch list from `d.people`, and the server narrows `people` by the chosen branch, so after choosing one branch only one is left, and the box is drawn only when there is more than one. Same for Department. `trState` is a module variable, so the choice survives leaving and returning. | High | Fix | S | **P1 for this slice**: the export is promised "as per the filters applied", and the filter that decides the file would be invisible | Proven in code. **Run it in a browser before design.** |
| AR2 | **Group by only rearranges the 50 rows on the page** (`trSet` for `group` calls `trRows()` with no fetch; `trRows` groups `d.rows`, which is one page, sorted worst-first). A person's days can split across page 1 and page 2, and the heading "3 days" is true only of this page. | High | Fix | S (wording) to M (true grouping) | P2 | Proven in code |
| AR3 | **The page is Active employees only** ("Active only, because this page is about who is in today", `team_days`). Someone who left on the 10th is missing from the whole month's file. A payroll clerk will count 360 people, not 363, and not know why. | High for a file | Improve | S (say it) | P2 | Proven for HR. Manager path (`_reports_to`) not checked |
| AR4 | **Branch is the person's branch today, not on the day.** `team_days` reads `Employee.branch`. A transferred person's old days regroup under the new branch. | Medium | Improve | S (say it) | P3 | Proven in code |
| AR5 | **No company on any row.** The row payload has no company. A System Manager or a multi-company HR person sees every company in one list with nothing saying which. Local data has two companies. | Medium for CXO | Improve | S | P3 | Proven in code (row fields) and query |
| AR6 | **The same held day is worded two ways for two callers.** Where `hdl.data.hold_on` is true, `trDay` hides the "No clock-out" pill. A caller with no Employee record gets `hold_on: False` from `held_days` (the `nobody` return), so for them the same day shows status "Held" **and** a "No clock-out" pill. | Medium | Fix | S | P3 | Proven in code |
| **K1** | **Keep:** attendance facts only, no money (the page's own rule, and a test asserts it). The file must keep it. | | Keep | | | `portal.js` comment above `trState` |
| **K2** | **Keep:** the server decides who may be seen; `team_days` narrows HR by `permitted_employee_filters` and fails closed on branch. | | Keep | | | `team_days` comments, ALV-259 |
| **K3** | **Keep:** the person-narrowing and the "no button where it would refuse" rule. | | Keep | | | `can_raise` |

---

## 2. Does an HR Manager or System Manager see the Held chip today?

**Answer: almost never, and when they do it is the wrong number for them. Her impression is right. Proven in code; not seen on a screen.**

The chip is drawn only when `hdl.data.hold_on && !hdl.data.nobody && (hdl.data.total || only === "held")`. `hdl.data` comes from `held_team.held_days`, which starts with `_team()`:

1. It needs `ac._employee_for(session.user)`: an **active Employee record linked to the login**. No record, and `held_days` returns `nobody: True, hold_on: False`. The chip never draws. `team_days` itself comments that a tenant's central HR login is "HR Manager with no Employee record", so that is a normal HR login.
2. It then reads `ac._reports_to(me.name, deep=False)`: **direct reports only.** No direct reports, and it returns `nobody: True`. No chip.
3. Only if the HR person is also somebody's line manager does the chip draw, and its number is **their own direct reports' held days**, with no role check anywhere in `held_days`. System Manager gets nothing extra.
4. `hold_on` is read for `me.company` only (one company's switch), so a multi-company HR person sees one company's switch.
5. It also leaves out a day that already has an open request waiting for HR, and looks back a fixed 92 days from today.

So for HR the position is:

| Caller | Sees the Held chip? | If yes, what does it count? |
|---|---|---|
| Central HR login with no Employee record | No | n/a |
| HR person with an Employee record and no direct reports | No | n/a |
| HR person who also manages a team | Yes, when that team has held days and their company's switch is on | Only their own direct reports, not the people on the page |
| System Manager | Same three rows as above | Same |
| Line manager | Yes (its purpose) | Their direct reports, as an action list |

**Worse, for the third row the chip would mislead.** HR with two direct reports would see "Held 3" beside a page listing 363 people. The count does not match the page. That is the "a count must equal its list" failure from the learnings.

**What the chip is for.** It is not a report filter. It opens `hdlRender`, a **to-do list for a manager** who types the missing time and sends it to HR (slice 086). Separately, its bar is replaced by a single "Show" day box. So making the chip "reach HR" would give HR a to-do list for people they cannot act for (acting stops at direct reports even for HR, per `can_raise`). **What she asked for is a filter in the report, a different thing.** This is D2.

**What Held is in the data:** an Attendance row with `status == "Held"` (`held_day.HELD`, filtered in `held_days`). `team_days` reads Attendance with no status filter, so held days **already come back on the page**, tagged by the server as flag `no_clock_out` when the punches are odd. A held filter for HR is a filter on a status the page already reads. It needs no new data. (How the server would be changed is for the spec.)

Local data: only Sample Retail has the hold switch on (6 held rows exist). On PP Jewellers the chip cannot appear for anyone. A tenant that has the switch off should offer no Held filter at all; where it is on but nobody is held, follow the existing rule and hide it.

---

## 3. How other products do it

**Honesty note.** I have no trial account for any of these. Everything is from help pages found by web search on 8 Dec 2026. I could not find Darwinbox documentation for this, and I did not look at BambooHR, Rippling or Workday at all (**not checked**; I will not put them in a table with a guess).

| Product | Where the export lives | Filtered view or everything? | Long exports | How a "grouped" file is shaped | Label |
|---|---|---|---|---|---|
| **Zoho People** | The "..." (ellipsis) menu on each report: Export, Download, Print | **Filtered list by default.** A checkbox "Include All User Entries for Export" widens it to everyone. XLS, XLSX and CSV. Options for what rows to include (all check-in/out/break entries or only breaks) and extra employee fields to add (Reporting To, Business Unit, Department, Location...) | Not mentioned in the page | The page does not mention group-by in the report or the file | **Read**, `help.zoho.com/.../attendance-reports`, fetched 8 Dec 2026 |
| **Keka** | Time Attend > Reports; the Download icon on a run report. Excel or PDF. Column show/hide from the three-dot menu | Run with a date range and "Advance Filters" (department, business unit, location), then download what was run | A Custom Report Builder can **schedule** a report on a recurring basis | Not stated | **Read** via search summaries of `help.keka.com` articles, 8 Dec 2026 (pages not opened one by one) |
| **greytHR** | "Excel Export" on the Attendance Muster; also PDF or Excel from the Attendance Info page | Search summary says the exported file reflects the active filters and **shows the filter criteria inside the file**. **I could not confirm this** when I opened the filter article (it covers filters only) | A help article exists about a full-month muster hitting an Excel row and column limit; the workaround is a different output type | Daily view groups by category (department, role, location) on screen, not described for the file | **Read**, partly. The "criteria shown in the file" line is a search summary only: treat as `[recall - verify]` |
| **Darwinbox** | Not found | Not found | Not found | Not found | **Not checked** |
| Generic pattern from smaller products | | Some cap the date range per export (one month) | Some build a big export in the background and email a link | | Read, search results only; not our named set |

**What this teaches (not what to copy):**
1. **Export what is filtered, by default.** Zoho does this and makes widening a visible choice. We should have no widening choice at all (see "do not copy").
2. **Zoho users complain that hours in the Excel export are badly formatted and totals do not add up** (a community thread in the same search). Lesson for columns: hours as a number, dates as dates, never "7h 30m" text.
3. **A big export hits a spreadsheet row limit** (greytHR help). We are nowhere near it: Excel holds 1,048,576 rows (`[recall - verify]`) and our worst case is about 33,000. The risk is not the file. It is our own server cap (§5, item 1).

**What we should deliberately not copy**

| Not copying | Why |
|---|---|
| Zoho's "Include all entries" checkbox | It is a button that makes the file **not** match the screen, behind a tick. Her request is the opposite: the file is the screen. One promise, no exception. |
| Keka and Zoho's column pickers and "add employee fields" | Every field is a personal-data decision. A fixed, short column list is easier to defend under DPDP and has nothing to configure. |
| A format menu (Excel, CSV, PDF) | She said "excel or csv". Two formats is two things to test and two ways to open with broken text (§4). Pick one (D1). |
| Emailed links, scheduled reports, background jobs | Our server already reads the whole period every time the page loads (`team_days` reads everything, then slices). The file costs about one page load. A queue is a new moving part the numbers do not ask for yet. No-over-engineering §2: "a queue... until a measured number says so". |
| A file with section rows, subtotals or merged cells per group | Looks like a report, breaks the pivot someone is about to build (§4). |

---

## 4. Persona by persona: who needs this and what they do with the file in five minutes

| Persona | Idea | The job | What they do with the file in 5 minutes | Evidence | Size |
|---|---|---|---|---|---|
| **HR Manager, single company** (the person asked for) | Download the filtered days; filter Held; group by Branch | "Who was short or held last month, by store, before I lock payroll" | Opens in Excel and **pivots or filters**: by branch, by person, by status. Sometimes pastes into an email to a store head. | Her message; month-end pressure in the persona table | S to M |
| **HR Manager, multi-company** | Same, plus a **Company** column and the header saying which companies are in | One file for two entities that must not be mixed up | Filters by company in Excel | AR5; 2 companies on the local bench | S |
| **Store / location HR (limited by branch)** | Same file, narrower. Branch group-by has one value, so it is hidden, as the screen's own rule says | Send their store's days to the store manager | Emails it | `permitted_branches` | none extra |
| **System Manager / CXO** | Same as HR, widest scope (every company, every branch, including people with no branch) | The CXO does **not** need a file: product-context says one number, a trend, a tap. A System Manager will, mostly for audit or a founder's question | Forwards it. This is the widest, least-controlled file we make. | `permitted_companies` treats System Manager as CXO | none extra |
| **Line manager** | **Nothing asked for, nothing designed.** Their screen gains Branch group-by only where their reports span more than one branch (same rule as the Branch filter that exists today). | They need the action list, not a file | n/a | She asked for HR and System Manager. D5 | none |
| **Employee** | **Nothing changes on their screen.** One-way rule: no convenience for a manager is bought with the employee's experience, and here the employee's record is in somebody's Downloads folder. That is a notice and retention question for security (§7), not a screen. | | | | none |

**What this does to the columns.** The file is pivoted far more than it is read, so:

- **One flat table, one header row, one row per person per day.** No title rows above the header, no blank rows, no merged cells, no subtotals. Every row carries its own branch, department and name so a filter in Excel works on any row.
- **Group by decides the order of rows, and puts the group column first.** It does not change the shape. A file "grouped by branch" is sorted Branch, then Person, then Date.
- **One-file-with-a-tab-per-group is the wrong shape.** Group by Person would be 363 tabs. I raise it so it can be refused on the record (D3).
- **Numbers as numbers, dates as real dates**, and times as `HH:MM` text (the screen shows `--:--` for a missing one; leave the cell empty instead, so no "--:--" breaks a time column).
- **Minimum columns (recommendation):** Employee ID, Name, Company (only when the file spans more than one), Branch, Department, Date, Status, Shift, First in, Last out, Hours, Punches, What needs a look (the screen's own word for the flag). **Left out on purpose:** designation (not needed to pivot), GPS, photo, leave type, any reason for absence (the one-way rule and product-context §2: presence can be shown, the reason never), any pay figure (K1).
- **Employee ID is included**, because a payroll clerk joins on it. The screen does not show it today, so this is the one place the file carries something the page does not. Say so (D6).
- **The words in the file are the screen's words**, from one list. `TR_FLAGS` lives in the browser today, and `trDay` builds "Absent: under 2 hours worked" there. If the file is built on the server it needs the same words from the same source or the two will drift.

---

## 5. The heart of it: every place the file and the screen could silently disagree

Her words: "export report as per the currently applied filters and group by". That is a promise that **the file is the screen**, whole. I count **fourteen** places it can break. Each is read from code.

| # | Where | The screen does | A file written the obvious way would | What I recommend | Severity |
|---|---|---|---|---|---|
| 1 | **Paging** | Shows 50 of N (`size: 50`) | Hold 50 rows if it reuses the page, **or 2,000 at most** if it calls `team_days` with a big page: `team_days` does `size = min(page_length, limit)` with `limit=2000`, and `team_days` is the only door. DTC has 363 people; a default fortnight is about 363 x 14 = **5,082 rows**, three months about **33,000** (inferred: assumes a row per person per day). It would stop at 2,000 **with no error.** | The file holds **every** row the filters match. The button says how many ("Download 1,243 days"). If the server cannot give all of them, it **refuses in words**; it never clips. | **P1** |
| 2 | **The Held chip** | `trSet("only","held")` returns early to `hdlLoad()` and draws a different view (`held_days`): **ignores From, To, Person, Department and Branch** (it takes only `day` and `start`), looks back a fixed 92 days, direct reports only, leaves out days already sent to HR, and replaces the filter bar with one "Show" box | A file "as per filters" while on Held would carry the bar's hidden values, not what the held list shows | **No Download in the manager's Held to-do view and none in "Fix for several people".** They are action lists, not the report. The HR held filter (D2) is a normal report filter, so Download works there and means the same thing as everywhere else. | **P1** |
| 3 | **The Branch (and Department) box vanishes after use** (AR1) | Drawn only when more than one value is in the returned people; after a choice there is one | A file filtered by a branch the person can no longer see or clear | Fix AR1 in this slice. And **the file starts with the filters in words** (item 4) | **P1** |
| 4 | **Filters nobody can see** | The bar shows five values. `depth` (managers), `only` (chip) and the page are elsewhere | A file with no record of how it was made | A **"How this file was made"** block: period, person, department, branch, group by, the chip (in words), "Active employees only", count, "as at 8 Dec 2026 11:42", who downloaded. Where? In Excel a **second sheet** keeps the data sheet clean for pivoting. CSV cannot, so another reason for D1. | P2 |
| 5 | **Group by is page-only** (AR2) | Regroups 50 rows | Group the whole set: "3 days" on screen, 11 in the file | Say "on this page" on the heading when there is more than one page (S). A true whole-set grouping on screen is bigger (M). Not required for the file to be right. D4. | P2 |
| 6 | **Sort order** | Worst first, then date, then name | Same order | Sort by group, then person, then date. Say nothing; keep the flag word as a column so "worst first" is one Excel sort away. | P3 |
| 7 | **Active only** (AR3) | A leaver is invisible | A file with 360 where payroll has 363 | Say it on screen near the count and in the file block. | P2 |
| 8 | **Branch as of today** (AR4) | Today's branch | Same | One line in the file block. | P3 |
| 9 | **No-branch people** | Appear for System Manager and central HR; a store HR person never sees them (`permitted_employee_filters`, fails closed) | A blank in the Branch column; a group with no name | Group heading and cell say **"No branch set"**. Never let this become a way around the store HR person's scope (the server still decides). Local: 1 of 410 active has no branch. | P3 |
| 10 | **Time moves** | Loaded at 10:00 | File built at 11:00 with a clock-out that arrived at 10:30 | The file is built fresh on the click, and says "as at" with the time. Not from the screen's copy. | P2 |
| 11 | **Click while loading** | `trSet` changes `trState` before the data arrives; the count on the button is the old one | A button count that disagrees with the file | Keep the button as it is, but build the file from `trState`, and take the count from the same call. | P3 |
| 12 | **Wording per caller** (AR6) | Two ways to word one held day | Two words in one file, or the wrong one | One word for the file: "Held" where the status is Held. | P3 |
| 13 | **Company** (AR5) | None | Rows from two companies, unlabelled | A Company column only when the person's scope spans more than one company. | P3 |
| 14 | **A chip that is a count of a different set** | `counts` is the whole period for the people in view; the chip's rows are the same set | Equal. **Test that "Absent 12" downloads 12.** | Add as an acceptance check. | Keep |

**Rule I recommend for the spec:** one function builds "the rows that match the filters". The screen's page is a slice of it. The file is all of it. They cannot disagree because they are the same list cut two ways. The acceptance test is: *for each combination of filter, chip and group by, the count on the button equals the rows in the file, and equals the sum of the pager's total.*

---

## 6. Opportunities she did not ask for, ranked, one-line cost

Only things the slice needs, or that are cheaper done now than found later. Nothing here is built unless she says so.

| Rank | Idea | Why | Cost | In this slice? |
|---|---|---|---|---|
| 1 | **Fix AR1** (Branch/Department box vanishing) | Without it the new Branch group-by and the file's filters are a trap | S | **Needed.** Without it the ask does not work |
| 2 | **"How this file was made" block + "Active employees only" line** (items 4, 7, 8, 10) | A file that cannot say how it was made cannot be defended with a customer | S | Needed |
| 3 | **Heading says "on this page"** when grouped and more than one page (AR2) | Stops a count that lies | S | Recommended |
| 4 | **A Company column when more than one** | One file, two entities | S | Recommended, only if D6 allows |
| 5 | **One word for a held day for every caller** (AR6) | Same day, two words | S | Recommended, comes free with D2 |
| 6 | Whole-set grouping on screen | True group totals | M | No. Not asked. Wait |
| 7 | Download for line managers | Might be wanted; needs its own privacy answer (a manager's phone, 18 people) | S + security | No. Not asked |
| 8 | Scheduled or emailed report (Keka does) | Month-end convenience | L (a job, a mail path, a new place for the file to leak) | No |
| 9 | A column picker, a PDF, a print view, a download-history screen | Not asked; each is a new surface | M each | No. Listed only so the choice is on the record |

---

## 7. Decisions for Surbhi

Each carries my recommendation. I recommend; she decides.

**⚠ DECISION D1: one format or two?** She wrote "excel or csv".
Recommend **Excel (.xlsx) only.** Reasons: (a) Frappe already ships `make_xlsx` / `build_xlsx_response` (rung 1, read in the container), so no new package; (b) a CSV opened in Excel shows Hindi, Punjabi and accented names as garbage unless it carries a special first mark (a "BOM"). **No export in this repo writes one**: `pdExportCSV`, `calExportCsv`, `export_cycle_kpis_csv` do not (read). (c) A second sheet can hold "How this file was made"; a CSV cannot. Against: a plain CSV is what a payroll system imports. If she says she needs CSV, add it as the second format; do not ship the choice by default.

**⚠ DECISION D2: what does "held days filter" mean for HR?** Her words: "a filter of held days of employees in the Attendance report". The existing chip is a manager's action list (§2).
Recommend: **for HR and System Manager, the Held chip is a read-only report filter** over everyone in their scope, honouring From, To, Person, Department and Branch, counting every held day (including days already sent to HR, labelled so), shown only where the company switch is on and there is at least one. **For a line manager, the chip stays exactly as built (the action list).** For someone who is both, show HR's version and leave the "send times" action where it is: this is the "one person, two roles, two lists" pattern from the learnings (row 78), and it means they never see "Held 3" beside a 363-person page. Not recommended: widening the existing chip so HR gets a to-do list for people they cannot act for.
*Who decides:* Surbhi. *What it blocks:* the server change and the test list. *Risk if it waits:* low.

**⚠ DECISION D3: does Group by change the shape of the file?**
Recommend **no.** One flat table, sorted by the group, group column first (§4). Refuse a tab per group (363 tabs for Person) and section rows (they break a pivot). If someone wants a per-branch file, they pick the Branch filter and download once per branch.

**⚠ DECISION D4: Group by on screen: say "on this page", or group the whole set?**
Recommend **say "on this page"** now. True whole-set grouping is a separate piece of work that the file does not need.

**⚠ DECISION D5: who sees what? Her second message says "available to the HR manager and system manager".** Does this cover all three asks, or only the two branch ones?
- Download: recommend **only people for whom the page already returns `everybody`** (they hold the permission to submit an Attendance Request, which is the test `team_days` already uses; it is a permission, not a role name, so a new role that is given it gets the screen for free). Line managers: no Download.
- Held filter: as D2.
- Branch group-by: **follow the data.** Show the option wherever the Branch filter is shown (more than one branch among the people in view). A line manager whose team spans two branches would also see it. That discloses nothing (they already see these people and the Branch filter), and a role check would add a rule for no gain. If she wants it HR-only, it is one extra condition.
*Owner:* Surbhi, with `hrms-security-privacy-engineer` for the Download row.

**⚠ DECISION D6: the file carries Employee ID and, for several companies, Company.** The screen shows neither. Recommend yes to both (§4); say so in the brief.

**⚠ COMPLIANCE D7: a file with up to 33,000 attendance rows leaves our controls.** I am not answering this; the security agent must, plainly: what DPDP means for a file in a Downloads folder, whether it needs a retention or "delete after use" line, and what we tell the customer. UX asks of security, in order: (a) **log every export** (counsel's rule); the existing precedent writes one security-log line per export, but `security_logger`'s own docstring says that log rotates at about 2 MB, so a durable record may need a row in a DocType (it was done for the joiner exports, ALV-353); (b) **does Download appear on a phone at all?** DTC has about 441 logins on shared handsets (product notes). I recommend it stays visible on every width and security decides; (c) a one-line note at the button ("Holds attendance for 363 people. Share it only with people who need it.") as plain text, **not a confirm dialog**, which would be a nag with no information. `⚠ COMPLIANCE`, owner `hrms-security-privacy-engineer`.

**Rung on the ladder** (no-over-engineering §1) for the download itself:
1. *Already there:* Desk's Report View can export Attendance for HR roles (a learnings line notes HR's Export button is added on Desk with no role check). **Rejected:** it is Desk, not the portal she named; it cannot carry this page's flags, its team scope or its "as per the filters on screen".
2. *Configuration, customisation:* no Report doctype fits (a new Script Report would be a new DocType and a second scope definition that can drift from `team_days`).
3. **Rung 4, new code:** one whitelisted call that reuses the same row list `team_days` builds, writing with Frappe's own `make_xlsx`. No new DocType, queue or package.

## 8. Subtract pass

Read once more asking what could go. What I did **not** put in, because the ask does not need it: a new control on the filter bar, a format menu, a column picker, a PDF or print view, scheduled or emailed reports, a queue, a download-history screen (the log is enough), Download for line managers, whole-set grouping on screen, a tab per group. Those stay as "no" or "not in this slice" above. I kept the fourteen-point list in §5 whole because it is the core of the slice. I deleted nothing else.

## 9. Not checked

- No browser run, no phone measurement, no screenshot. AR1 and AR2 are from reading code, and need one run before design.
- Whether a manager's team (`_reports_to`) is Active-only (AR3 proven for HR only).
- Row counts at DTC. 5,082 and 33,396 are arithmetic from "363 people" in `team_days`'s docstring, assuming a row per person-day. The PPJ copy's attendance is too thin to test (34 rows in the last 14 days at its latest date).
- Speed of a 33,000-row call. The NFR is a report at **3 s or less, or a visible progress state** (`nfr-budget.md` §2) and 500 ms for a whitelisted call. Not measured. The file costs about one `team_days` read, which the page already does on every load, but that is inferred.
- Darwinbox, BambooHR, Rippling, Workday: not looked at. Keka and greytHR: search summaries, not hands-on.
- Whether Excel's row limit is 1,048,576 is `[recall - verify]`.

## 10. For the brief and the analyst

Acceptance themes the analyst should turn into criteria (not the criteria themselves):
1. For every filter, chip and group-by combination, button count = file rows = pager total (§5 closing rule), including a chip, a person, a branch and a 2,000+ result set.
2. The file never holds pay, leave type, a reason, GPS or a photo.
3. A caller outside the Download rule gets no button and a refusal if they call the endpoint directly (the server decides, as the screen's own rule says).
4. A store HR person's file contains only their branches and no person without a branch. A System Manager's contains no-branch people, labelled.
5. Every download is logged with who, when, count and filters, and no personal data goes in the log line.
6. AR1 fixed: a chosen Branch or Department can always be cleared.
7. Hindi: the button and the file block translate through the existing `drT`; machine-drafted strings are marked for native review.
