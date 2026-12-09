---
slice: 101-attendance-report-export
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-08
status: draft
inputs: [00-decisions.md, 00-idea.md, 01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md]
---

# 100 Download the Attendance report - UX design v1

**Risk tier 1** (a file of staff attendance leaves our controls; who may download it is a permission question).
**Prototype:** `/Users/mac/hrlocal-data/prototypes/101-attendance-report-export/prototype-v1.html` (outside the repo: it carries a layout of the real screen). **Not published.** I have no Artifact tool in this run, so the session that ran me must publish it and give Surbhi the link. It also opens by double-click. Every person, branch and number in it is **Sample**.

## Bad news first

1. **The "too long" refusal may never need to exist.** The Attendance page already refuses any period over 92 days: `team_days` throws "Please choose a period of three months or less." (read, `attendance_correction.py`, origin/dev `2b078baa`). If the download cap is also 92, the screen cannot reach a period the file would refuse. A refusal state only appears if the cap is **below** 92. I designed it anyway, in case OPS-8 forces a lower number. See D-B.
2. **A role list will lock some people out silently.** A person who sees the whole company today but does not hold HR Manager or System Manager gets no button and no reason. Surbhi accepted the lock-out. I have softened it with one sentence (D-E), which is hers to accept or drop.
3. **AR1 is real in the code but I have not seen it in a browser.** My prototype reproduces it in a switch, but that is my model of the code, not the product.

## 1. Frame, personas, what changes for each

HR Manager or System Manager, on a laptop at month end, on the Attendance page in "Whole team", who wants exactly the days on screen in a spreadsheet, and who must not be surprised by what is missing from it.

| Persona | What changes |
|---|---|
| **HR Manager** (single or many companies, or limited to some branches) | Gets the button, one honesty line and a file. Store-limited HR gets only their branches and the line says so. |
| **System Manager / CXO-level** | Same button. The widest file. Shown "No branch set" for people with none. (This is the widest file we make; the log is the control.) |
| **Employee** | Nothing on their screen. Their attendance is what sits in the file. The notice line is a security question (D7), not a screen. |
| **Line manager** | Nothing. No button, no note. (Brief: not given to managers.) |
| **HR User or Payroll team with the customer's own role** | No button. One short sentence says why and what to do (D-E). |
| **Frontline employee** | Nothing. Not an HR role. |

One-way rule check: nothing here improves HR's convenience at the cost of an employee's screen. The employee's cost is the file's existence, which is why the screen says "downloads are logged" in plain words.

## 2. Evidence

**Read (this run), not seen in a browser.** `trBar`, `trSet`, `trChips`, `TR_FLAGS`, `trDay` in `public/js/ess/portal.js` on origin/dev as held in the shared checkout (`2b078baa`; I did not confirm the fetch itself succeeded). `team_days` in `attendance_correction.py` same ref. `panels.css` `.tr-*` rules. I cite function names, not line numbers, as the idea file instructs. I took no screenshots of the real product, ran nothing on the local bench, and changed no implementation file. The prototype reuses the real class names and the design-system tokens in light and dark.

## 3. Findings

| ID | Finding | Impact | Kind | Size | Severity | Evidence |
|---|---|---|---|---|---|---|
| **AR1** | **A chosen Branch or Department cannot be cleared.** See section 6. | High | Fix | S | **P1** for this slice | Code read: `trBar`, `team_days`. Not seen in a browser |
| DL1 | No way to take the days out of the page | High | New | M | P2 | The ask |
| DL2 | Page loads Active employees only and does not say so; a payroll clerk sees fewer people than payroll has | High for a file | Improve | S (words) | P2 | `team_days` docstring; brief AR3 |
| DL3 | Group headings count the page ("13 days"), not the set | Medium | Fix | S (words) | P3 | `trRows` groups one page. Brief kept this in. Not in Surbhi's decisions, so I show it in the prototype as "13 days on this page" and list it as D-F |
| DL4 | `Held` rows are in the data and the file's Status column carries them | Keep | Keep | | | brief section 4 |
| K1-K3 | Attendance facts only, no money; the server decides who is seen; no button where the server would refuse | Keep | Keep | | | `portal.js` comment above `trState` |

## 4. The download, screen by screen

### 4.1 The button (the one new control)

One compact outline button at the **right end of the chips row**, the place "Fix for several people" already uses. It is the existing `btn btn-outline btn-sm` (Frappe-first: no new component). A small download arrow beside the **words**. No new control in the filter bar.

| State | What the person sees (English) | Hindi (machine draft, needs native review) |
|---|---|---|
| **At rest** | `[arrow] Download 1,243 days` (singular: `Download 1 day`). The number is the pager's total for what is on screen. | `1,243 दिन डाउनलोड करें` |
| **Working** | Button stays in place, disabled, spinner plus `Preparing 1,243 days…`, `aria-busy`. Beneath: "Preparing your file. It is built fresh from what you chose, so it holds the latest punches. Large periods take longer. You can keep working." Same wording for a quiet reduced-motion spinner. | `तैयार हो रहा है…` |
| **Done** | Button back to rest. A green-edged line with a tick and words: "Downloaded: 1,243 days", the file name, then "Share it only with people who need it." It stays until the filters change (no timer: a vanishing message cannot be read by everyone). | `डाउनलोड हो गया` |
| **Failed** | Red-edged line, cross and words: "The file could not be made. Nothing was downloaded. Check your connection and try again. If it keeps failing, tell your administrator the time 11:42." plus `Try again`. Filters are kept. | |
| **Nothing to download** | **No button.** Plain text in its place: "No days to download for these filters." (The list below already says no days match.) | `इन फ़िल्टर के लिए…` |
| **Period too long** (only if cap < 92) | **No button.** Text: "This period is too long to download." and a line below: **"That is 61 days. A download can cover 31 days at most."** "Use a shorter period, or download one month at a time." plus one button `Use the last 31 days`, which sets From so the period ends on the current To. | `यह अवधि…` |
| **Too many downloads** | No button. "You have made 10 downloads in the last 10 minutes. You can download again in about 4 minutes. Your filters are kept." The numbers are placeholders (D-C). | |

Rules behind these:

- **No greyed-out button that does nothing, except while working** (principle 7). I differ from the brief on one point: the brief says "button disabled, Nothing to download". A disabled button hides the reason; text in the same place gives it. Small and reversible, so my call.
- **The count on the button is the pager's total and the number of rows in the file.** The file is built fresh at the click from the filters in force at the click, and the "Downloaded" line takes its number and name from the same reply. If the person changes a filter while it works, the file still matches what they asked for, and the line names it.
- **A second click while working is impossible** (disabled).
- **Tap target:** 44 px tall on a phone, as the existing chips and the "Fix for several people" button do.
- **If the network drops mid-way:** the Failed state. Nothing is half-downloaded; a file arrives whole or not at all.

### 4.2 The honesty line (before the click)

Directly under the chips row, `12 px`, `--text2`, one line that wraps. Built from what is chosen; defaults are not repeated. No dialog, no tick box.

> Active employees only: people who have left are not in the file, so payroll may count more · 16 Nov – 30 Nov 2026 · Branch Riverside Store · sorted by person, then date · downloads are logged

- It covers the three things Surbhi asked for (Active only, the period, the filters) plus the sort order (Group by is sort only) and the log notice. "Payroll may count more" is there so the 360-against-363 surprise is read **before** the click.
- It adds a branch scope when a person is limited: "Your branches only (Riverside Store, Hillview Store)". A store HR person must not think the file is company-wide.
- Names are never in the file **name** (see section 7), but a chosen Person is named in this line on the person's own screen.
- "Share it only with people who need it" is said **after** the click, in the Done line, where the file now exists. Saying it twice would be nagging.
- ⚠ COMPLIANCE: whether employees need a notice line, and the exact "downloads are logged" promise, are `hrms-security-privacy-engineer`'s. If the log is only `security_logger` (rotates at about 2 MB), the words "are logged" must not promise more than that.

### 4.3 The refusal

Principle: say what is wrong, give the number, give the way forward in one button. Never just "no". The wording is above ("That is 61 days. A download can cover 31 days at most. Use a shorter period, or download one month at a time. [Use the last 31 days]"). It is also the **server's** reply if the endpoint is called directly, so the screen and the server say the same thing. The 31 is a placeholder in the prototype; the real number is Surbhi's after OPS-8.

### 4.4 AR1, the stuck filter

**What causes it, in my words (code read, not seen in a browser).** `trBar` builds the Branch and Department lists from the people the server sent back. When a person picks a branch, the server sends back only the people in that branch, so the list now holds one branch. `trBar` draws the Branch box only when the list holds **more than one**. The box vanishes the moment it is used, and the choice stays in `trState`, so the page stays narrowed with no way to widen it. Department behaves the same. Because the file is made from those filters, a stuck filter would silently shrink a file.

**Corrected behaviour (smallest fix):** draw the box when there is more than one value **or** a value is chosen; keep the chosen value in the list; the first option is "All" and clears it. Switching directly from one branch to another then takes two steps (choose All, then the other), which is acceptable (P3). The better fix, a server reply that carries the full lists, is bigger and I do not recommend it for this slice. Prototype: switch "Branch / Department box" between "AR1 fixed" and "As built today", pick a branch, and compare.

⚠ **If a browser run shows AR1 is not real, drop this section.** Surbhi's decision file already says so.

### 4.5 The phone ⚠ DECISION D-A (owner: Surbhi, with `hrms-security-privacy-engineer`)

Conflict: the person's outcome (HR on a phone downloading a list) against privacy (a copy of staff attendance sitting in Downloads on a handset that may be shared, and that we can never wipe). A CSV on a phone with no spreadsheet app is also a file nobody can open.

| Option | What the person sees on a phone | Cost |
|---|---|---|
| **B (recommended)** | No button. One sentence in its place: **"To download this list, open Alvoraa on a computer."** (`यह सूची डाउनलोड करने के लिए Alvoraa को कंप्यूटर पर खोलें।`) | HR on a phone loses the ability. The sentence tells them why. |
| A | The same button, full width, 44 px tall, on its own row | A file may land on a shared handset. |

My reasons for B: the people for this role are laptop users (persona table); the file is hard to use on a phone; the risk is permanent. **It is a courtesy, not a control.** Anyone can ask a phone browser for the desktop site, so do not describe it to a customer as a safeguard. The control is the role, the scope and the log. Not decided by me; prototype has the switch "On a phone".

### 4.6 Who sees the button

Role list as decided: HR Manager and System Manager, plus the server's scope check. The server refuses a caller outside the rule even if they build the request by hand. Softening of the lock-out (⚠ DECISION D-E): for a person the server already gives the whole-company view who lacks the role, show one sentence in the button's place: **"Downloading is for HR Manager and System Manager. To get it, ask your administrator."** This needs one extra yes/no from the server. Without it the person sees nothing and calls HR. Not designed for line managers: they see nothing.

## 5. The file ⚠ for security: check the columns

CSV, UTF-8 with a byte-order mark (the three-byte mark that makes Excel read Hindi and Punjabi correctly). One header row, then one row per person per day. **Group by changes the order of rows only. The columns never move**, so a person's Excel macro does not break.

| # | Column | Notes |
|---|---|---|
| 1 | Employee ID | New on screen; payroll joins on it (D6) |
| 2 | Name | |
| 3 | Company | Always present, even with one company, so the shape never changes |
| 4 | Branch | "No branch set" for a person with none (HR Manager and System Manager only) |
| 5 | Department | |
| 6 | Date | `2026-11-16`, a real date Excel can sort |
| 7 | Status | The screen's own word: Present, Absent, Half Day, On Leave, Held |
| 8 | Shift | |
| 9 | First in | `09:07`, 24-hour, empty if none (never `--:--`) |
| 10 | Last out | same |
| 11 | Hours | A number such as `8.4`, never "8h 24m" |
| 12 | Punches | A whole number |
| 13 | Needs a look | The screen's words: Absent, Short hours, No clock-out, Absent: check-out not counted, Absent: too few hours. Blank when fine. Empty for a Held day, as on screen where the hold is on |

**Sample (all invented; the last three rows show the Hindi and Punjabi reading and a no-branch person):**

| Employee ID | Name | Company | Branch | Department | Date | Status | Shift | First in | Last out | Hours | Punches | Needs a look |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| EMP-400 | Meera Kapoor | Sample Company A | Riverside Store | Sales | 2026-11-16 | Present | General 9-6 | 09:07 | 18:22 | 8.4 | 2 | |
| EMP-400 | Meera Kapoor | Sample Company A | Riverside Store | Sales | 2026-11-25 | Absent | General 9-6 | | | | 0 | Absent |
| EMP-400 | Meera Kapoor | Sample Company A | Riverside Store | Sales | 2026-11-26 | Held | General 9-6 | 09:07 | | | 1 | |
| EMP-421 | सुनील कुमार | Sample Company A | Riverside Store | Stockroom | 2026-11-16 | Present | General 9-6 | 09:03 | 15:10 | 6.1 | 2 | Short hours |
| EMP-428 | ਹਰਪ੍ਰੀਤ ਸਿੰਘ | Sample Company A | Hillview Store | Sales | 2026-11-16 | Present | General 9-6 | 09:01 | 18:05 | 8.1 | 2 | |
| EMP-561 | Kabir Anand | Sample Company A | No branch set | Stockroom | 2026-11-16 | Present | General 9-6 | 09:04 | 18:30 | 8.5 | 2 | |

**Left out on purpose:** pay, leave type or reason, GPS, photo, designation, any total, rank or score per person. (`On Leave` as a **status** is on the screen today; the leave type and reason are not and stay out.) The prototype's second view, "The file it makes", shows the live first rows and has a **Save this sample file** button that writes a real BOM CSV, so Surbhi can open it in Excel and read the Hindi and Punjabi names.

**⚠ DECISION D-D (small):** the screen row also says "late in" and "left early" (`trDay`). The scan's column list left them out, so the file would have two facts fewer than the screen. I recommend two more columns, `Late in` and `Left early`, filled with `Yes` or empty. Recommendation, not decided. If Surbhi says no, "the file is the screen" has two exceptions to say.

**For the analyst:** formula guard (a value starting `=`, `+`, `-`, `@` is prefixed with `'`) and the BOM are both required. The file's date and time forms are the file's own, a deliberate exception to the portal's one-date-format rule (machines read this file, not people).

## 6. File name and the log line

- Name: `attendance_2026-11-16_to_2026-11-30_Riverside-Store_2026-12-08-1142.csv`. Period, then Branch, Department and chip if chosen, then the time the file was made.
- **A chosen Person is never put in the name** (`..._1-person_...`). A name in a file name leaks into the browser history, email subjects and shared drives. Letters outside A-Z and digits are dropped from the name; a Hindi branch name is left out of the name and still sits in the Branch column.
- Log line (for the analyst; the person never sees it): who, when, period, each filter in words, the count, the company scope, and the outcome (made, refused: too long, refused: no permission, refused: too many). **No employee names in the log line.** Whether the log is durable is D7.

## 7. Flow, states and accessibility

Happy path: open Attendance, "Whole team", pick period and branch, read the line, click `Download 312 days`, button says `Preparing 312 days…`, file arrives, Done line says what and "Share it only with people who need it". Two minutes or less. Frontline bar: not applicable (HR role).

| State | Covered |
|---|---|
| Empty | "No days to download for these filters." |
| Loading | Working (acknowledged at once; no unmeasured time promised: the NFR is 3 s or a visible progress state, `nfr-budget.md` section 2) |
| Error | Failed with Try again |
| No permission | Line manager: nothing. HR User with own role: the D-E sentence. Direct call: server refusal in words |
| Too long, too often | sections 4.1, 4.3 |
| 400-person team | Count is the pager's total, 33,000 is "33,000 days" with the Indian thousands comma; never a table of that size on screen (50 per page) |
| Hindi runs about 30% longer | Honesty line wraps; button wraps below the chips on a phone and fills the width |

Accessibility (WCAG 2.2 AA, `nfr-budget.md` section 7): the button is a real `button`; focus ring visible; the working state uses `aria-busy`; the Done, Failed and refusal lines are in a polite live region, and Failed is `role="alert"`; every state has words beside its colour or icon; amber means "needs a look" and red means "wrong", not a count; touch targets 44 px on a phone; text 12 px at the floor on desktop, and field text is 16 px on a phone in the prototype. Contrast: `--text2` on `--bg` in both themes (design-system tokens; not re-measured).

## 8. Heuristics, persona walkthrough, red team

- **Visibility of status:** working, done, failed each have words. **Match with the real world:** "days", not "records". **Error prevention:** the button is absent where the action would fail. **Recognition not recall:** the line states the filters; nothing to remember. **Help:** each refusal has its next step.
- **Persona walkthrough, HR Manager, month end:** before, copy rows by hand or ask someone with Desk (and Desk ignores this page's flags and filters). After: pick period and store, one click, a file. Seven stores means seven clicks; the rate limit must allow it (D-C).
- **Red team:** brand-new person reads the line and knows what is missing. An expert in a hurry clicks twice: second click is impossible. No data: text, no button. Network drops: Failed, nothing half-saved. Not allowed: a sentence or nothing, and a server refusal. 100x the data: the cap and the 50-row page. An old filter nobody can see: AR1 fix. A branch name in Hindi: file name drops it, column keeps it.
- **Refusals:** nothing from the list crept in. No ranking, no per-person total, no reason for absence, no AI.
- **Usability test plan (High impact):** five people who do month-end attendance (HR at DTC if Surbhi allows, else HR staff of another tenant). Tasks: (1) download November for one store, (2) say what is **not** in the file, (3) download a period that is too long, (4) clear a Branch filter. Success: all five do 1 in under a minute; at least four say in their own words that leavers are missing; all five recover from 3 without help; all five clear the filter. Change the design if two or more read the file as "everyone, including leavers".

## 9. Subtract pass

Removed from my own earlier scan, because the decisions removed them: the "How this file was made" second sheet, the `.xlsx` format, the Held filter, the Branch group-by, any permission-based button rule, a Company column that appears only sometimes. Removed in this run: a disabled "Nothing to download" button (text instead), a dialog for the honesty line, a timer on the Done message, any progress percentage. **Did not remove:** the "Use the last N days" button, because a refusal with no next step is just no; and the file-name rule for a person.

## Not in this slice (for Surbhi to decide, nothing built)

Download for line managers; scheduled or emailed files; a column picker; PDF; a download-history screen; true whole-set grouping on screen; the Held filter and Branch group-by (slice 101).

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| ⚠ D-A | Phone: option B (no button, a sentence) or A (same button)? | Surbhi, with `hrms-security-privacy-engineer` | The phone layout and the spec |
| ⚠ D-B | Cap equal to the page's own 92 (no new refusal state) or lower after OPS-8? | Surbhi, after the DevOps timing run | Whether section 4.3 is built at all |
| ⚠ D-C | Too-many-downloads number; "10 in 10 minutes" is a placeholder | Surbhi, after OPS-8 | The wording of one state |
| ⚠ D-D | Add `Late in` and `Left early` columns? Recommend yes | Surbhi | The column list |
| ⚠ D-E | Show the one-sentence no-access note to people who see the whole company but lack the role? Recommend yes; needs one server yes/no | Surbhi | One sentence, one flag |
| ⚠ D-F | Keep "13 days on this page" on group headings in this slice? The brief says yes; her decisions file is silent | Surbhi | One wording |
| D7 | Durable log row, retention line, employee notice line, wording of "downloads are logged" | `hrms-security-privacy-engineer`, counsel | The line's last words |
| Q1 | Which of DTC's own roles (HR User, Payroll team, HR Data Officer) see the whole company today? Not checked | Business analyst, from the tenant | Whether the lock-out hits real people |
| Q2 | Is AR1 real in a browser? | Engineer or me, one run | Whether section 4.4 stays |
| Q3 | Hindi strings are machine-drafted | A native reader | Release |

## Assumptions

- `[ASSUMPTION]` The code I read (`2b078baa`, the shared checkout's view of origin/dev) is the code Surbhi will build on.
- `[ASSUMPTION]` Held rows reach `team_days` with status `Held` (brief assumption, not re-checked by me).
- `[ASSUMPTION]` Excel in India reads `2026-11-16` as a date and `09:07` as a time on double-click; recall, not tested.
- `[ASSUMPTION]` An HR Manager with a phone-only setup is rare. No data.

## Handoff note

For the business analyst: turn into acceptance criteria (a) button count = pager total = rows in file for every filter, chip and group-by, including "Absent 22 downloads 22" and a result over 2,000; (b) every state in section 4.1 with its exact words; (c) role list plus a server refusal when the endpoint is called by hand; (d) the 13 columns in order, the BOM, the formula guard, no pay, reason, GPS or photo; (e) the file name rule, with no person name; (f) AR1: a chosen Branch or Department stays visible and "All" clears it; (g) the log fields, no names; (h) the phone behaviour once D-A is decided. Watch: if the cap is 92, delete section 4.3 from the spec rather than build a state nobody can reach. I did not disagree with the brief or the decisions file; I differ from the brief in one small place (text instead of a disabled button) and say so in 4.1. Prototype is not published and cannot be, from this run.

## Prototype v2 (9 Dec 2026)

`prototype-v2/index.html` replaces v1 as the agreed picture. It differs from v1 in three places, all to match the build and the spec gate (Q-3, AC-55): the "too many downloads" state is red with the server's sentence in bold, a cross and a Try again button (pressing it shows the same refusal again, as the build does); the Branch sentence reads "Branch is each person's branch today, not where they sat on the day."; a date-grouped heading reads "N people". Nothing else changed. The cross on the Failed line stays in the prototype; the build is adding it.

## Prototype v3 (9 Dec 2026)

`prototype-v3/index.html` differs from v2 in one place: the "too many downloads" state has no Try again button (Surbhi's decision, 9 Dec; this changes AC-55's button). It keeps the red edge, the cross and the server's whole sentence, and shows no wait time because the server sends none. The Branch sentence stays as in v2. v1 and v2 are kept as the record.
