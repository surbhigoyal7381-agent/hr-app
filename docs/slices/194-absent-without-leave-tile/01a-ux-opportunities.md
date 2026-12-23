# Slice 194 — "Absent without leave" tile, and a Home that does not bury what matters

**Mode:** opportunities scan (no prototype yet) · **Written:** 21 Dec 2026 · **Author:** UX designer
**Reads:** worktree `.claude/worktrees/194-absent-without-leave-tile`, branch `slice/194-absent-without-leave-tile`, off `origin/dev` 8d4f780c.
**Risk tier (usage-discipline §1):** Tier 1. The tile names people, it is scoped by reporting line and company, and it touches attendance records. When in doubt, one tier up.

Labels used below: **proven** = I read it in this worktree and cite the line · **inferred** = worked out from code or CSS, not seen on a screen · **not checked** = I did not look · **read (date)** = a vendor page I read today · `[recall — verify]` = from memory.

## 0. What I did NOT do

- **Proven:** I did not open the running portal, sign in, or touch any container. The bench mounts the main checkout, not this worktree (ux-learnings checklist), and since ALV-232 a staff login lands on "Set Password".
- **So every "how far down the page" figure in §3 is inferred from CSS and markup, not measured.** First job of the design step: measure Home at 390 x 844 and 1440 x 900 with a real HR login and a real manager login. I give a range, not a number.
- **Not checked:** how many people at PPJ, DTC or Grace actually have 7 or more Absent rows. That count decides whether the tile is empty most days or never empty. One read-only count on a copy answers it. I did not run it.
- Applied from `ux-learnings.md`: P1 (plain English), P2 (whole-product benchmark), P4 (measure, do not eyeball), P9 (space economy, sleek, saves time, exact facts), "count the surfaces first" (17 Oct 2026), "a count must say its period" and "a reminder targets what the person can act on" (slice 104), "Home has two pages" (slice 104), "one person, two roles, two lists" (slice 009), "a growing generic list loses attention; a dated item about a person gets its own section" (19 Dec 2026).

## 1. The ask, in plain words

Two lists on the Home of an HR Manager and of a line manager. Her answers (21 Dec):

- **List A:** people absent **7 or more days in a row**, with no leave application.
- **List B:** people absent **7 or more days this calendar month** (in a row or not), with no leave application.
- A manager sees direct reports only. HR sees their company.
- New scope, same day: make Home work so that critical items like these are not hidden by a long scroll (§3 to §6).

**Persona served first:** HR Manager and line manager. **Changes for the others:** the absent employee gets one nudge (§2.6); CXO is not in the request (§2.7); frontline staff are the people on the list, not readers of it.

## 2. Part one — the absent tile

### 2.1 What already exists (count first)

| # | Surface | What it already does | Evidence | Verdict |
|---|---|---|---|---|
| 1 | **Manager's "Absent days" fix list** (slice 096) | For the caller's **direct reports**, finds every `Absent` or `Held` day in a window of up to 7 days, groups by person, says whether a fix request is already waiting. Sends nothing but id, name, kind and dates (no leave type, no reason). Three queries however many people. | `held_team.py:345-403` `bulk_days`; scope from `_team()` at `held_team.py:45-51`; window cap `BULK_MAX_DAYS = ac.RANGE_MAX_DAYS`, which is 7 (`held_team.py:314`, `attendance_correction.py:1829`); drawn at `portal.js:21171-21437` | **Proven. Closest thing.** Same people, same scope, same privacy rule. It looks at Absent days to **fix** them; it does not ask "is there a leave application" and does not count runs. Reuse its scope and its payload discipline. |
| 2 | **Manager's held-days list** (slice 086) | Held days (unpaid, waiting for a time) of direct reports, this month | `held_team.py:62-108` | Proven. Held is a different problem and stays separate (§2.3). |
| 3 | **Attendance Insights** (slice 060/090 era) | Per-person `absent` count over a date range, for "mine / team / organisation" views. Counts only `status == "Absent"`; Held counted as its own thing, "expected, not absent". | `attendance_analytics.py:316-376` (`_analyse`, Absent at `:367`, Held at `:371-374`); views gate at `:126-141`; org roles default `HR Manager,HR User,System Manager` at `:56-57` | Proven. A range count by person exists. **No run length for absence**; `_longest_run` at `:378-391` is only for short days. No leave-application test. |
| 4 | **People trends** (slice 090) | Company-level absent **percentage**, with small-group suppression | `people_trends.py:495`, `:547`, `:676` | Proven. Aggregate only, names nothing. Useful pattern for a CXO line (§2.7), wrong tool for a named list. |
| 5 | **Data to review / Doubtful day** (ALV-573 era, slice 012) | A **day** is "doubtful" when 95% or more of a branch is marked absent, and is then left out of figures | `data_review.py:33-34` (`WINDOW_DAYS = 35`, `ABSENT_PCT = 95`); `org_figures.py:117-123` `_OPEN_DOUBTFUL`; used at `people_trends.py:500-512` | Proven. **Reuse this test:** a day already judged doubtful must not count towards anyone's run. |
| 6 | **ALV-573 detector** | Finds punches wrongly flagged "handled" so the stored day is wrong (worked days stored Absent; DTC had 429 such days) | `docs/slices/alv-573-flag-reconciliation/00-proven-facts.md` (the fault, the 2,611 flagged punches, and "a day stored Absent that really had punches feeds the engine as Absent") | Proven. **The main false-accusation source.** See §2.4. |
| 7 | **Home inbox** | Fixed list of "parts" (leave approvals, expenses, goals, attendance fixes, shifts, waivers, policies, documents, my requests, loan reminders, check-in replies, joiners). **No absence or held part.** Parts are an ordered tuple, "nothing here is appended to at run time". | `inbox_api.py:74-98` (`PARTS`), `:101-102` (`APPROVAL_PARTS`), `ROW_KEYS` rule "no absence reason, anywhere" at `:109-122` | Proven. Adding a part adds to the bell number and to "Pending for you". See §2.5 for why that is the wrong home. |
| 8 | **Home today** | Ten blocks, none about absence or held days | `parts/home.html`, listed in §3.1 | Proven. |
| 9 | **Weekly offs and holidays** | An employee's own holiday list is found through the Holiday List Assignment; the weekly-off weekdays come from its `weekly_off` rows | `time_api.py:166-199` `_days_off` | Proven. The tile must use the **employee's** list, never a site-wide one (slice 035's fault). |
| 10 | **Leave Application filing rules** | At a company with a Payroll Rule Set (DTC): leave can be filed for the **current calendar month only**, and Leave Without Pay is capped at 5 days a month, counting waiting and approved | `leave_rules.py:12-14`, `:36-40` (`LWP_MONTH_LIMIT = 5`) | Proven. Decides the nudge (§2.6). |
| 11 | **Branch / location view for HR** | Attendance, check-ins and leave carry a copied `alvoraa_branch`, so a store HR person with a Branch User Permission sees only their store | `branch_scope.py:1-39` | Proven. Gives the "HR sees their company" scope a branch edge for free. |
| 12 | **DTC Location Managers** | Read and approve all branch requests, not only direct reports (Surbhi: "leave as is") | memory `dtc-location-manager-branch-access.md`; **not re-read in code today** | Not checked in code. See ⚠ D3. |
| 13 | **CXO** | On Home, "CXO" is simply a System Manager: `hmIsCxo()` = `_roles.is_system_manager`; their Pending card shows **counts by kind and no people** | `portal.js:9407`, `:9423-9440` | Proven. There is a precedent for "counts, no names". |

**Rung on the cost ladder (no-over-engineering):** the data is already stored (Attendance, Leave Application, holiday list). The tile is **new code that reads existing records**: no new DocType, no stored count. Rungs "already there" and "configuration" are rejected because nothing today answers "7 in a row with no leave application"; `bulk_days` is the nearest and answers a different question. Do **not** add a stored "absent streak" field: it would drift the day somebody resigns (the 090 note at `attendance_analytics.py:27-28` says the same).

### 2.2 What counts as "absent without leave" — rules the BA must pin down

A wrong name here is an accusation. Every rule below is a **recommendation**; each is a ⚠ decision where marked.

| Case | What I recommend | Why | Evidence |
|---|---|---|---|
| Status `Absent` | Counts | The only stored absence | `attendance_analytics.py:367` |
| **`Held`** | **Never counts.** Show it separately, as today | Held is an unpaid day waiting for a time, not an absence. A held day is a punch problem, not a person problem | `attendance_analytics.py:371-374`; memory "one punch = present, not absent" |
| **`Half Day`** | Not counted as an absent day | Half a day worked. Counting it as 0.5 invites arguments about who is "7" | `attendance_analytics.py:361-364` |
| `On Leave`, and any approved Leave Application covering the day | Does not count, and **breaks a run** | They applied | status `On Leave` at `:362-366` |
| **Leave Application waiting (Open), or Rejected** | ⚠ D1. Recommend: a day covered by an **Open** application does not count (they applied; the manager has not decided); a **Rejected** one counts | "Without a leave application" is the user's phrase. A pending request is an application | `Leave Application` status values: **not checked** in this worktree |
| **Open Attendance Request / punch-fix** for the day | Does not count while it is open | The person or their manager is already fixing it. `bulk_days` already treats these as "waiting" | `held_team.py:366-368`, `:381-383` |
| **Weekly off, holiday** | No row, and **does not break a run**; do not count it either | A person absent Mon to Sat, off Sunday, absent Mon is **7 working days in a row**, spanning 8 calendar days. Calendar-day runs would hide exactly the people she wants to see | `time_api.py:166-199`. How Frappe HR stores weekly offs: **not checked** (its source is not in the worktree) |
| **Absent row on a weekly off** | Must not count | Real fault: Ambala's Mondays still carry Absent rows because a shift's holiday list overrides the employee's (ALV-354) | `data_review.py:515-527` (read) |
| **Doubtful day** (95%+ of the branch absent) | Must not count | The day is a data fault, not 95 people on strike | `data_review.py:33-34`, `org_figures.py:117` |
| **Employee joined this month, or left, or on notice** | Count only days from joining date to relieving date | A new joiner with 7 Absent rows from before they started is a fault | not checked in code |
| **Agency / outsourced staff** | ⚠ D4. Recommend: leave off the list unless they have an Employee record and a real device id | DTC has 44 outsourced staff; "an unknown device id loses punches silently" (memory `dtc-agency-staff.md`, not re-read today) | memory only |
| **Today** | Not counted until the day is processed | Attendance for today is not final until processed | inferred |
| **Data freshness** | Show "up to <date>", and say "Needs review" instead of a name when the month has open doubtful days or flag-drift for that person | P5 and the "data up to" checklist | `ux-learnings.md` checklist |

**"In a row" for list A:** consecutive **working days** for that employee, per their own holiday list, with no `On Leave` or covering leave application between. **"7 or more in the month" for list B:** 7 or more Absent working days in the current calendar month up to yesterday. Every person in A is also in B once the run is within one month; at a month turn A can hold people who are **not** in B (a run of 7 that crosses 28 Dec to 6 Jan). That is why her two lists are not the same list; name this on screen (§2.5).

**The count is "who is on the list", not "how many days".** I recommend the tile never rank people by days (one-way rule: it would let a manager rank people). Sort by longest run, then name. ⚠ D5: she may want to see the count of days beside each name. I recommend yes, as a plain fact ("9 working days, 3 to 13 Dec"), with no ranking colour.

### 2.3 Where the false accusations come from (flag these before the brief)

| Risk | Why it makes someone look absent | Proven? | Design answer |
|---|---|---|---|
| **Missing punches** | Stored `Absent` when the person worked. ALV-573: punches flagged "handled" with no linked Attendance row; **429 DTC worked days stored Absent**, 63 would flip to Held | Proven (`00-proven-facts.md`; memory) | Run only on days with **no punch at all**; a day with any punch for that person is never absent here. A cheap guard. ⚠ D6: does the BA agree a punch means "not absent"? Matches the one-punch rule in memory |
| **Wrong shift tag** | The wrong shift makes a real punch fall outside the window and the day is stored Absent ("absent_not_counted" in `attendance_correction.py:2456-2461`) | Proven | Same guard: any punch that day removes it from the count |
| **Weekly-off list wrong** (Ambala Mondays, ALV-354) | Absent rows on days the branch is shut | Proven | Check against the employee's own list |
| **A branch-wide bad day** | Machine down, 95%+ marked absent | Proven (rule exists) | Skip doubtful days |
| **Agency staff, unknown device id** | No punches ever recorded | memory | ⚠ D4 |
| **Someone on notice, or relieved but still Active** | Absent rows after the last day | not checked | Respect relieving date |
| **Someone already known to HR** (long sickness, suspension, unpaid leave HR keyed late) | Real absence, wrong accusation | not checked | A "Seen by HR" or "Leave being sorted" state? ⚠ D7, see §2.5. Not drawn unless she asks |

**Principle for the screen:** the list's words say what the records show, not what the person did. "Marked absent 9 working days (3 to 13 Dec). No leave application on record." Never "absconding", "AWOL", "unauthorised". Keka's own guidance leaves the name to the company's policy (read below); we should not put a legal label on a person from a calculated field.

### 2.4 Privacy and the one-way rule

- **Proven:** `ROW_KEYS` forbids an absence **reason** anywhere in the Home inbox (`inbox_api.py:109-122`), and `bulk_days` already sends only id, name, kind, dates (`held_team.py:350-352`). The tile follows both. A list of **names with absence counts** is more sensitive than anything Home shows today; it is the first Home block that names a person as a concern.
- The one-way rule: this must not help a manager at the cost of the employee. The employee must be able to see, on their own Time page, that they are on the list and why (§2.6). Otherwise the tile is surveillance by another name. ⚠ COMPLIANCE for `hrms-security-privacy-engineer`: confirm the tile is lawful as a processing purpose and decide retention (it holds no stored data if computed on read, which I recommend).
- A manager sees **direct reports only** (`held_team._team()` reading rule, `held_team.py:45-51`), not deep reports. Shown on screen: "Your direct reports only".
- **HR sees "their company".** HR with a Branch permission (store HR) sees their branch only; `branch_scope.py` gives that for free. A multi-company HR needs a company switcher or a combined list ⚠ D8.
- Shared handsets (441 DTC logins): no names in `localStorage`, nothing cached after logout (slice 070 acceptance criteria).
- Small groups: not applicable to a named list for the person who manages them. It **is** applicable to any count a CXO sees (§2.7).

### 2.5 Shape of the tile

**Recommendation (not drawn yet):** one card, **two stacked, labelled lists** inside it, never merged (matches her "both, shown separately", and the "two lists, not one with hidden rules" pattern).

```
Absent without leave                            [Up to 20 Dec]
Direct reports only · working days · no leave application on record

7 or more days in a row                         2 people
  Anil K.     9 days · 3 to 13 Dec              [Open]
  Meena R.    7 days · 8 to 16 Dec              [Open]
7 or more days this month                       3 people
  Anil K.     ... shown in list A, so folded here "also above"
  Suresh P.   8 of 14 working days              [Open]
  ...
```

Design rules I would apply (P9):

1. **Hidden when empty for the manager** (a manager with zero cases sees nothing; a tile that says "all clear" is a green tick that claims a check; unknown is never green). **HR** sees it always, with a plain "No one this month. Checked up to 20 Dec."
2. A person in A is not repeated in B: B says "also in the list above" or B is "this month, not already above". ⚠ D9, two readings, I recommend the second (no duplicate rows).
3. Each row: name, one fact line ("9 working days · 3 to 13 Dec"), one action on the right. First 3 rows, then "Showing 3 of 11 · See all 11" (the Home footer pattern, `hm-foot`; same as 083's cap rule).
4. **The action opens the existing screens, no new one:** the manager's existing fix screen (`bulk_days`, `portal.js:21171`) or the person's Time month; HR opens that person's month. "Ask them to apply leave" is the second action (§2.6).
5. A reason for absence is **never** shown. A note "HR knows" is not drawn (⚠ D7).
6. **Not a Pending-for-you row, not an inbox part, not counted in the bell.** Reasons: Home's Pending list is work the person must do and clears when done (`083`: "no dismiss on a row that is work owed", "a badge counts only what the person can act on"); a list of absent people clears only when someone applies leave or comes back, which the manager cannot do. Counting it in the bell would give a number the manager cannot reduce. It also needs no `PARTS` change (`inbox_api.py:74`). It is an **attention strip entry** (§5), not an inbox item.

**Tile or notification?** She wrote "notify". Recommendation: the tile **is** the notification; no push, no email. DTC logins cannot receive email (memory `tenant-login-domain-has-no-mailbox.md`, not re-read today), and a daily nag fails the "one standing notice per person" rule (slice 104). ⚠ D10 if she wants a bell entry too.

### 2.6 The absent employee themselves

| Idea | Job it serves | Evidence | Size |
|---|---|---|---|
| **A quiet line on their own Home/Time**, from day 3 of a run: "You were marked absent 3 working days (8 to 10 Dec). No leave application on record. If you were on leave, apply here." Button: "Apply leave". Stops the moment they apply or the days are fixed. | They are told before a manager is, and can fix it themselves. One-way rule: they must see what the manager sees | "Act where you see the problem" (principle 4); slice 104 reminder rules | S to M |
| The **same line must not appear for a day they cannot apply for.** At a company with a rule set, leave is current month only and Leave Without Pay is 5 a month (`leave_rules.py:12-14`, `:36-40`). A nudge for a last-month day, or a 6th LWP day, would send them to a form that refuses | Honest states; no button that fails on click | proven | — |
| ⚠ D11 **Conflict, not mine to settle:** if the rule set stops leave being filed for last month and caps LWP at 5, list B ("7 days this month") can never be cleared by the employee at DTC. Only HR can (an attendance fix or a leave HR keys). The tile must then say "Ask HR" on those rows, not "Ask them to apply". Owner: `hrms-business-analyst` with Surbhi | | | |
| Frontline reality: many have no email, a shared phone, and Hindi first. The line is words in the same language switch as the rest; no email. Machine-drafted Hindi needs a native check | | | |

### 2.7 CXO

Not asked. **Recommendation:** none in this slice. If she wants it later, counts per company with no names ("3 people, 2 branches"), small groups hidden under the people-trends rule, because a CXO should not be a reader of named absence lists (their Pending card already has this precedent, `portal.js:9423-9440`). Put on the "not in this slice" list.

### 2.8 How competitors flag long or repeated unexplained absence

I ran four searches on 21 Dec 2026. **Read** means a help or product page. **Not seen on a screen:** no trial accounts; I looked at no product screenshots for this part, so what is listed is what vendors write, not what a user sees.

| Product | What I found | Label |
|---|---|---|
| **Zoho People** | **Absent Scheduler** (Settings > Attendance > Automation): a scheduled job that emails the employee, the reporting manager or named people. Up to 10 notifications for up to 10 consecutive days of absence; separate templates for one day and consecutive days. A separate option can convert absence to leave **with no approval** where a balance exists, otherwise the day stays absent. Scope by location, department, designation, role | read 21 Dec 2026, [zoho.com/people/help/adminguide/absentschedule.html](https://zoho.com/people/help/adminguide/absentschedule.html) |
| **Keka** | A day with no attendance, leave or remote-work request is a **"no show"**; a no-show report downloadable for a date range; the attendance dashboard shows a count of employees absent without leave; the Custom Report Builder lists "No Shows" among compliance exception reports; penalisation policy can count adjacent weekly offs and holidays when a set number of consecutive days has no attendance. Its no-call-no-show guide leaves the consecutive-day threshold to the company (example: 3 business days) | read 21 Dec 2026, [help.keka.com/admin/admin-help/how-to-download-no-show-report](https://help.keka.com/admin/admin-help/how-to-download-no-show-report), [keka.com/blog/no-call-no-show-ncns](https://www.keka.com/blog/no-call-no-show-ncns) |
| **greytHR** | **Absent Report** (Reports Gallery): date range and category, day-wise view, **shows days where leave was applied but is still pending approval**. Attendance policy rule: after a set number of consecutive absent days, scheduled Rest Days or Weekly Offs are **converted to Absent**. Alert templates found were for late-in and early-out, not absence | read 21 Dec 2026, [greythr.freshdesk.com ...absent-report](https://greythr.freshdesk.com/support/solutions/articles/1060000051160-how-can-admin-generate-absent-report-) |
| **Workday** | Absence occurrences and consecutive absence are admin-guide topics, and Oracle customers ask for a "consecutive absence report" as a gap | search results only, **not opened**; `[recall — verify]` |
| **Darwinbox, BambooHR, Rippling** | Nothing found on named-list unexplained absence | not checked; `[recall — verify]` |

What this teaches:

1. **The market answer is a scheduled alert to the manager and the employee, plus a downloadable report, not a Home tile.** Nobody I found puts a named list on the home page. A tile is a real difference; it is also a risk (a name on a front page).
2. **Zoho's best idea: tell the employee too**, in steps (day 1, day 3, day 7). Our §2.6 does it without email.
3. **greytHR counts weekly offs inside a run** (converted to Absent after N consecutive days). We recommend only that weekly offs **do not break** a run, not that they are penalised. Do not copy the conversion: it turns an off day into a pay problem.
4. **greytHR shows leave-pending days in the same report.** This supports ⚠ D1: pending leave must be visible, not silently counted as absence.
5. **Keka calls it a "no show" and leaves the threshold to the company.** Supports a setting for 7 later, but she gave 7; do not build a setting now.

**Do not copy:** an "AWOL" or "unauthorised" label, automatic conversion of weekly offs to absent, auto-converting absence to leave without approval (Zoho; it changes pay and balances with nobody deciding), a ranking of absentees, a daily email.

## 3. Part two — what Home looks like today (the page, not the tile)

**Proven by reading the template and the script. Not seen on a screen.** Live Home is `/hrms-employee`, file `alvoraa_portal/alvoraa_portal/templates/includes/ess/parts/home.html`. The preview page `/hrms-employee-next` is a different layout and is built to 404 on production (`www/hrms_employee_next.py:1-20`), so nothing here is about it.

### 3.1 Every block, in its real order

The page is a header, one check-in hero, then a `home-grid` of cards (`home.html:41`). The grid is **two columns from 1024 px up and one column below** (`panels.css:660-663`). Order is the same for everyone, and **there is no role-based ordering**: HR, manager, CXO and shop-floor employee get the same sequence, with cards hidden when they do not apply.

| # | Block | Line | Shown to | Height, **inferred** (rows are at least 56 px, `panels.css:677`) |
|---|---|---|---|---|
| 1 | Page header: greeting, sub, "+ Apply Leave" | `home.html:3-9` | everyone | 70 to 100 px on a phone (button wraps) |
| 2 | **Check-in hero** (name, status, clock, big Check In button, Today strip inside) | `:12-39` | everyone | about 330 to 450 px on a phone (padding 22, column layout, `panels.css:367`); about 180 to 240 px on a laptop |
| 3 | Welcome (joiner's own, 7 days) | `:45` | new joiners | hidden otherwise |
| 4 | New joiners card (slice 189) | `:46-53` | people who must act | hidden when empty |
| 5 | **Pending for you** (approvals oldest first; "check-in" reply block inside; the person's own open requests under it) | `:56-68` | everyone; **never hidden** | up to 5 rows + 5 own rows, each 56 px or more, plus head 52 and foot 48: **about 380 px with only approvals, up to about 700 px with both** (`HM_CAP = 5`, `portal.js:9201`, `:9550-9552`) |
| 6 | Notices | `:71-79` | everyone | one row to 5 rows |
| 7 | Leave balance | `:80-92` | everyone with a record | 150 to 250 px |
| 8 | Birthdays and anniversaries | `:94-101` | when the setting is on and there are some | hidden otherwise |
| 9 | Upcoming holidays | `:103-121` | everyone | 150 to 250 px |
| 10 | My goals | `:123-133` | where goals are on | variable |
| 11 | Team goals (manager) | `:135-145` | managers | variable |
| 12 | Policies | `:147-157` | when any are due | variable |

Nothing on this list shows **held days, absent days, joiners-that-are-late (only joiners "that must act"), attendance fixes waiting for HR as a figure, or Data to review**. Those live in the sidebar and the nav badges (`inbox_api.get_nav_counts` exists with no live caller, NX1 in ux-learnings, **not re-checked today**). A held-day or absent-day problem is **two navigation steps away**, on the Time page.

### 3.2 How far down things sit (inferred)

- **Phone, 390 x 844:** top bar about 56 px and the bottom bar take the edges. The hero takes the first 400 to 550 px including the header. **"Pending for you" begins at roughly 450 to 600 px and its third or fourth row falls under the fold.** Notices begins roughly 1,000 to 1,300 px down, **one and a half to two screens**. Leave balance, birthdays, holidays, goals, team goals, policies follow, so a block added **after Pending** (where a Home block would naturally go) lands **two to four screens down**. At 360 px (the real DTC handset) it is a little longer.
- **Laptop, 1440 x 900:** header and hero take about 300 to 380 px. Row 1 of the grid is Pending (left) and Notices (right), stretched to the taller one (`align-items:stretch`, `panels.css:660`). A Pending card with 5 + 5 rows is about 700 px, so **row 2 begins near y = 1,000 and falls under the fold**. A new card in the grid's third or fourth slot is below the first screen on a laptop too.
- **The consequence that matters:** the manager's one real job on Home is Pending. The hero (a check-in button, a clock, a Today strip) is for every employee, but sits above everything and is **the tallest single block on a phone**.
- **Measured:** not checked. Do it before the design is agreed: scroll depth, heights, and tap targets at 390 and 360 px, 1440 px, and **200% text** (195 CSS px of room).
- Mixed signal I found while reading: `.hm-scroll` (`panels.css:723`, max 190 px, scrolls inside the card) exists for My Documents and is a **scroll box inside a scrolling page**. Not on Home today; do not use it for the tile (a scroll area inside a scroll area hides rows).

### 3.3 Which critical items sit below the first screen (inferred)

| Critical item | Where it is today | Below the first phone screen? |
|---|---|---|
| Pending approvals (HR, manager) | Block 5, starts about 450 to 600 px | **Half visible at best on a phone** |
| Held days to fix (manager) | Not on Home. Time page, then Held | **Not on Home at all** |
| Held days (HR, payroll risk before month end) | Not on Home | Not on Home |
| Absent without leave (this slice) | Not on Home | Not on Home |
| New joiners that need action | Block 4, directly above Pending, hidden when empty | Same position as Pending; fine |
| Policies waiting to be accepted | Block 12, last | **Bottom of the page, and a legal acknowledgement** |
| Documents still to send | Counted in the inbox (`inbox_api.py:80-84`) but drawn only in My profile | Not on Home |
| Notices | Block 6 | One to two screens down |

## 4. How competitors keep "needs your action" above the fold

**Seen** = a screenshot of a vendor page I viewed. I viewed **none** today. Everything below is **read** (vendor or university help pages, 21 Dec 2026) or `[recall — verify]`.

| Product | Pattern | Label |
|---|---|---|
| **BambooHR** | **"Needs Your Attention" widget at the top of Home** when something waits; admins and managers pick **which categories** show on their Home. The inbox icon top right carries a count of items waiting for approval. Managers and admins also have an Insights dashboard | read, [bamboohr.com/product-updates/needs-your-attention-widget-beta](https://www.bamboohr.com/product-updates/needs-your-attention-widget-beta) |
| **Workday** | Home section **"Awaiting Your Action"** shows the three most recent inbox items with a link to the full inbox (My Tasks); **a manager-only section** carries reminders and action items about the team | read (several university guides), e.g. [workday.yale.edu/node/162](https://workday.yale.edu/node/162); manager section from a Workday admin-guide page named "manager experience on the home page", search listing only |
| **Keka** | An attendance dashboard with counts (including absent without leave) and report downloads for admins; a Home with an inbox of approvals | read; Home layout itself `[recall — verify]` |
| **Zoho People** | Home dashboard of widgets (to-do, leave summary, team on leave) that a user can rearrange `[recall — verify]` | recall |
| **greytHR, Darwinbox, Rippling** | Not found in today's searches | not checked |

Patterns that repeat among the two I could read:

1. **One "needs your action" block, first on the page, shown only when something waits, with a count and a drill-in** (BambooHR, Workday).
2. **Role-based: managers and admins get extra categories**; employees do not see empty ones (BambooHR's per-role choice, Workday's manager section).
3. **A short list, not the whole queue**: three recent items and a link (Workday). We already do 5 and "See all".
4. **Counts with drill-in** at the top, detail one tap away.

Where we differ, and what I would **not copy**: BambooHR's choice of categories by an admin and Zoho's drag-and-drop widgets are **personalisation**. The no-over-engineering rule bars it, and the 076 Home was approved fixed-order ("Order is the same for everyone", `home.html:36-40`, **Surbhi, 27 Oct 2026**, entry in ux-learnings). I would change the order **by role**, not let people move things.

## 5. Best-practice rules and what I would move, merge or collapse

**Rules (recommendations, all from the evidence above or `ux-learnings.md`):**

1. **Order by urgency and by who the reader is.** What the person must act on, then what is happening, then what is nice to know.
2. **One summary strip of counts at the top, each chip a drill-in.** A line of at most 4 or 5 chips, one tap each, hidden when zero (BambooHR, Workday; our "Needs you" strip pattern, applied in the 11 Sep prototype and in slice 104's scan). Words beside the number ("2 absent 7+ days"), never colour alone.
3. **Hide empty blocks.** A card that says "nothing" costs 100 px. Home already hides joiners, birthdays, goals, policies when empty. Do the same for the new tile for managers. HR is the exception (an all-clear is information for HR, as long as it names its check and date).
4. **Collapse low-value blocks on a phone** (holidays, leave balance, goals, policies) behind one-line rows ("Leave balance: 8 days" with a chevron); expand on tap. The 076 design already caps lists at 5 and offers "See all".
5. **The hero should not dominate a manager's first screen.** Keep the check-in button (principle: check-in is the phone's main job, PH3) but cut the height: one line of status, one big button; move the Today strip and day-marks into a tap. This is **a design change to approved work**; flagged ⚠ D12 for her.
6. **A count must equal its list** and carry its period ("this month", "up to 20 Dec").
7. **Do not add everything to Pending for you.** It is a work queue (083). Time-bound items about a person get their **own section** above it (her own words, 19 Dec 2026, slice 189). This applies to the absent tile.
8. **Critical legal items go up, not down.** Policies awaiting acceptance must not be the last card; at most a chip in the strip.

**What I would move, merge or collapse (proposal, not drawn):**

| Today | Proposal | Reason |
|---|---|---|
| Nothing for held, absent, late joiner | **New "Needs attention" strip** (manager and HR only) directly under the hero: up to 4 chips, e.g. "Approvals 6" · "Held days 4" · "Absent 7+ days 2" · "Policies 1". Each is a link to the existing screen. Hidden when all zero, with one line for HR | Rule 1, 2; BambooHR's pattern |
| Absent tile as a card in the grid | Card **directly under the strip** for HR and managers, above Pending | Rule 7; it is a named list so it needs words, not only a number |
| Hero 330 to 450 px on a phone | Shorter hero on a phone | Rule 5, ⚠ D12 |
| Pending, Notices | Keep, directly after the new section | Unchanged |
| Leave balance, Holidays, Policies (employee info) | **Collapse on a phone to one row each**, expand on tap | Rule 4 |
| Birthdays | Keep, hidden when empty | Unchanged |
| Team goals (manager) | Keep, after Pending | Unchanged |
| My Documents, joiners | Unchanged | No evidence to change |

**Net effect I would expect (inferred, to be measured in the prototype):** a manager's first phone screen shows the check-in button (smaller), the attention strip with real counts, and the top of the absent card or Pending. Today it shows the check-in hero and the top of Pending.

**Conflict:** the strip and the tile show the same fact twice (a chip "Absent 7+ days: 2" and the card below). I recommend one or the other, not both. **Lighter option:** drop the strip, put the new card above Pending, and shorten the hero. **Heavier option:** the strip, with the cards below it. Strip is the better answer to her new ask ("critical information … doesn't go hidden"); the card is the better answer to the original. ⚠ D13: she chooses; I recommend the **strip with the tile directly below it for HR and managers**, and nothing for people who have nothing to act on.

**App-wide ESS type scale (slice 189 / ALV-731):** PARKED on her word. Not folded in. I note only that text size changes would also change every height in §3.2, so the measurement should be redone if it is ever unparked.

## 6. Persona by persona

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **HR Manager** | Attention strip plus the absent card, company-wide, with a plain "all clear, up to <date>" and a branch switch for multi-branch HR | See who is not ready before month end; act on hundreds | §2.1 rows 1, 3, 11; BambooHR pattern | M |
| **HR Manager** | List opens the person's existing month, no new page | One tap to the evidence | `bulk_days` reuse | S |
| **Line manager** | Same card, direct reports only, hidden when empty, "Ask them to apply" / "Fix the day" | Sees the one person who needs them, not 18 who do not | `held_team._team()` | S to M |
| **Line manager** | Held days as a chip in the strip (the list exists: `held_team.held_days`) | Held days are invisible on Home today | `held_team.py:62-108` | S (the call exists) |
| **Absent employee** | A line on their own Time page after day 3 (not email) | They can fix it before a manager sees it; the one-way rule | §2.6 | S to M |
| **Frontline employee and supervisor** | Nothing new on the employee's Home except the line above; the supervisor (a line manager) gets the strip | Two minutes on a phone | measure §3.2 | — |
| **CXO** | Not in this slice. Later: a company-wide count with no names | One trusted number | `portal.js:9423-9440` | M later |
| **Customer IT / DPO** | The tile is computed on read, stores nothing, and keeps no name in a cache or `localStorage` | Visible minimum data | §2.4 | S |

## 7. Decisions and questions (for the brief)

| ID | Decision or question | Owner | Recommend |
|---|---|---|---|
| ⚠ D1 | Does a **pending** (Open) leave application make the day "with leave application"? Rejected? | Surbhi | Open = counts as applied; Rejected = counts as absent |
| ⚠ D2 | A **day with any punch** is never "absent" for this tile | `hrms-business-analyst` with Surbhi | Yes; the cheap guard for ALV-573-type faults |
| ⚠ D3 | **DTC Location Managers** see their branch, not only direct reports. Does the tile follow their branch or only direct reports? | Surbhi | Direct reports only on the tile (her answer); the existing branch view stays |
| ⚠ D4 | Agency staff on the list? | Surbhi | Off the list |
| ⚠ D5 | Show the day count beside each name? | Surbhi | Yes, as a fact, no ranking colour; sort by longest run then name |
| ⚠ D6 | Is "any punch = not absent" agreed? | BA | See D2 (one decision) |
| ⚠ D7 | A "HR is already handling this" mark to quiet a known case | Surbhi | Not now; it is a new field and a new state |
| ⚠ D8 | Multi-company HR: switcher or combined list? | Surbhi | Follow the Home's existing company scope; check how HR's company is read today (**not checked**) |
| ⚠ D9 | List B shows people already in list A, or only the rest? | Surbhi | Only the rest ("also above" is noise) |
| ⚠ D10 | A bell entry or email as well as the tile? | Surbhi | No; the tile is the notice |
| ⚠ D11 | **Conflict:** at a company with a rule set, leave can be filed for the current month only, and LWP is capped at 5 a month. The employee cannot clear list B by applying | BA with Surbhi | Tile says "Ask HR" on rows the employee cannot fix themselves |
| ⚠ D12 | Shorten the check-in hero on a phone (changes approved 076 design) | Surbhi | Yes, to be seen in the prototype |
| ⚠ D13 | Strip plus card, card only, or strip only | Surbhi | Strip with the card under it for HR and managers |
| ⚠ COMPLIANCE | A named absence list on Home: purpose, who may see, retention (none if computed on read) | `hrms-security-privacy-engineer` | Before the spec |
| ⚠ Perf | Per-person run calculation across a company (DTC about 600 people, 30 to 35 days): one query for rows, one for leave applications, one for holiday lists, no per-person query. Need the numbers | `hrms-fullstack-engineer`, `hrms-devops-engineer` | Must fit nfr-budget §2 for a Home call. Not measured |

## 8. Red-team and what I would check before design

- A manager with 400 reports (a large DTC branch head): the list shows 3 and a total, never 400 rows on Home.
- A person with a long name and Hindi labels: wrap, never truncate the name that matters.
- Network drops mid-load: the tile shows its own retry line. Never "Loading" for ever (anti-pattern N4). A failed tile **never** says "No one" (a false all-clear).
- A month turn (1 to 7 Jan): list B has few people, list A has more. State that in words.
- A person returns on day 8: they leave the list at once, no residue; no stored list to clear.
- HR is on the list (HR's own manager sees them). Self-view must not hide the person from their own manager; **conflict-of-interest:** HR cannot act on their own row (pattern from slice 009).
- Phone measurement at 360, 390 and 200% text before any claim about the fold.

## 9. Not in this slice (for her to choose, none drawn)

Push or email alerts; a setting for the number 7 or for the notice steps (Zoho's day 1/3/7 ladder); an HR "already handling" mark; a CXO count; a downloadable report (Keka and greytHR have one: HR can already use Attendance Insights `attendance_analytics.summary`); drag-to-reorder or per-user widgets (BambooHR, Zoho); converting weekly offs to absent (greytHR); auto-converting absence to leave (Zoho).

## 10. Subtract pass

Deleted from my own first outline: a stored "streak" field; a new DocType for flagged cases; a Home inbox part; a company setting for the day count; a CXO chart; a third list for "5 to 6 days"; a "Seen by manager" state; per-user widget order; a new full page for absent people. Kept: one tile of two lists, reusing `held_team._team()`, the Home footer pattern and the existing fix screen. Removed nothing from the competitor table; it is evidence.

## 11. Learnings to log (for `ux-learnings.md`, **not written by me** because the brief said write only this file)

1. A tile that names people about absence is the first Home block that names a person as a concern: it needs the employee-side line (one-way rule) in the same slice.
2. "In a row" needs a definition over **working days** and the employee's own holiday list, or it hides the people it was written for.
3. A feature that counts "Absent" inherits every upstream data fault (ALV-573, wrong weekly-off list, doubtful days). Any punch that day removes it.
4. At a rule-set company, a nudge to "apply leave" can send a person to a form that refuses (current month only, LWP cap 5).
5. Home has no role-based order today; every critical manager item beyond Pending is two navigation steps away.

## 12. Hand-off note

- **Disagreement with the brief above me: none.** The ask is clear. One flag: the new Home scope (§3 to §5) changes an approved 076 design (hero height, order). That is her call (⚠ D12, D13).
- Nothing was built, committed, pushed or deployed. No container touched. No screenshots taken, so none are stored.
- **Not checked** (listed so nobody assumes): the live Home on a screen; the real count of 7+ absent people at any tenant; how Frappe HR stores weekly offs; Leave Application status values; DTC Location Manager code; Workday, Darwinbox, Rippling, Zoho Home layouts.
