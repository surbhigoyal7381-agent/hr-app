---
slice: 194-absent-without-leave-tile
ticket: ALV-750
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-21
status: draft, for the business analyst (spec) and for Surbhi (three questions, section 9)
inputs: [01-product-brief.md (her decision), 01b-ux-design.md (her decision), prototype-v1/index.html (not opened in a browser), 07-devops-inputs.md §1-§3 and her §3 decisions, security-compliance-baseline.md]
risk tier: 1 (names people, scoped by reporting line and company, reads attendance)
read at: worktree /Users/mac/hr-app/.claude/worktrees/194-absent-without-leave-tile, branch slice/194-absent-without-leave-tile, HEAD fa1722e8
---

# 01c · Security and privacy requirements: "Absent without leave" on Home

**Bad news first.**

1. **The easiest way to build this leaks names to colleagues.** Home's own scope helper,
   `_scope_filters`, gives a plain employee a **"peers"** group: everyone with the same manager
   (`home_api.py:398-404`). Today that only feeds counts. If the tile reuses it, any employee
   sees which colleagues are on an absence list. SEC-2 forbids it. (proven in code)
2. **The same helper hands a CXO every company.** `permitted_companies()` gives a System Manager
   every company (`access.py:248-249`), and `permitted_employee_filters()` gives them every
   employee (`access.py:318-319`). Home counts that person as HR (`home_api.py:795`). So a tile
   built on "is HR" names every absent person in every company to a CXO. The brief says the CXO
   gets nothing. SEC-3 says so in code. (proven in code)
3. **A wrong name is the biggest privacy risk here, not a hacker.** DTC had 429 worked days
   stored as Absent (ALV-573). DTC's punch feed drops a punch from an unknown device id and logs
   nothing (memory note, not re-read). A name shown on that data is a false accusation on a
   front page. PRIV-4 and PRIV-5 guard it, and Step 0 must be done on real data before it ships.
4. **I could not check any real data.** I was told not to touch containers. So I cannot say how
   many people would be named, or whether the rules ever fire. Section 8 says what must exist for
   each control to be seen working.
5. **Whether the employer must tell staff about this list is a point of law.** I am not a lawyer.
   One question for counsel is in section 9. It does not block the build. It blocks switching it
   on for a customer without a written answer, unless Surbhi accepts that in writing.

Labels: **proven** = I read the file and line this session. **inferred** = worked out from what I
read. **not checked** = I did not look, or could not. **[ASSUMPTION]** = my working guess.

---

## 1. Threat model in four lines

1. **Who wants this data, and the cheapest way in?** A curious colleague who wants to know who
   is "in trouble". Cheapest path: a scope helper that already returns their peers (bad news 1),
   or changing an argument on the sheet's call. Second: a manager of another team. Third: someone
   picking up a shared shop phone after a manager logged out.
2. **Blast radius of one mistake.** A wrong scope rule names people to the wrong person, at most
   one tenant's whole company (each tenant is its own site and database: inferred from how the
   tenants are set up, not re-checked). A wrong data rule names one innocent person to their
   manager and HR, as "absent without leave".
3. **What becomes possible that was not before.** A named list of long absences on the first
   screen, with no search needed. Today the same facts exist, spread over the Time and team
   screens, without the "no leave application" test or the run count. Nothing new is collected or
   stored.
4. **How would we find out?** About a leak: today, only if someone complained. This slice adds no
   access log (section 6 says why). About a wrong name: the named person sees the same line on
   their own Home (the one-way rule), so they can say "that is wrong". That is the main detection,
   and it is why PRIV-3 is a requirement, not a nice extra.

## 2. Data inventory

Nothing is stored. Every row below is read live and sent in one answer, then gone.

| Item | Class [ASSUMPTION: Confidential = HR-sensitive; there is no sensitivity-class register yet, feature-map A-row not built] | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Employee name and employee id | Confidential | Find and reach the person (the tap needs the id) | Not stored | Their direct manager; HR of their company (store HR: their branch); the person themselves |
| Count of absent working days, and for list A the first and last date of the run | Confidential (attendance) | Show the gap in the record | Not stored | Same as above |
| Branch (store) | Internal | HR knows where the person works | Not stored | HR only |
| Company | Internal | Only when an HR person covers more than one company | Not stored | HR only |
| "Checked up to" date | Not personal | Shows how fresh the check is | Not stored | Everyone who sees the tile |
| The employee's own line (own count, own dates, "can apply" or "ask HR") | Confidential, own data | Tell the person what their manager sees | Not stored | The person only |

**Never sent, not even hidden in the answer** (N9): the reason for absence, leave type, leave
status, punch times, shift, designation, department, photo, phone, email, reporting manager.

## 3. Who sees what, and who must NOT

| Persona | Sees | Must NOT see |
|---|---|---|
| **Line manager** (incl. a DTC Location Manager, her Q4) | Their **direct reports** who are Active, on either list | Reports of their reports; their branch beyond direct reports; any peer; anyone in another team |
| **HR Manager / HR User** | Active employees in their **permitted companies** (her Q5), narrowed to their branches for store HR | Other companies; for store HR, other branches and people with no branch; **their own row** (their manager sees it) |
| **CXO** (System Manager) | **No tile and no names.** They keep what they have today (counts on Pending) | Any name from this tile, in any company |
| **Plain employee** | Only their own line, only while they are on a list | Any colleague, any count about colleagues |
| **Peer employee** (same manager) | Nothing about peers | That a peer is on a list (bad news 1) |
| **Absent employee** | One line about themselves | Who else is on a list; whether HR or the manager has looked |
| **Leaver** (status not Active), even with a working login | Nothing | Any list, including as a former manager or former HR |
| **HR login with no Active Employee record** | No tile (Home already shows nothing for them, `home_api.py:783-786`) | Any list |
| **Guest** | Nothing | Anything |

## 4. Abuse cases

| # | Who | What they try | What stops it |
|---|---|---|---|
| A1 | Curious colleague | Calls the tile's method by hand from the browser | SEC-1, SEC-2: server refuses anyone who is not a manager with reports or HR |
| A2 | Manager of team X | Adds `employee=`, `company=`, `branch=` or `manager=` to the sheet's call to read team Y | SEC-4: the server takes no scope argument; only `list` (A or B) and `start` (a number) |
| A3 | Any manager | Pages with `start=-1`, `start=999999`, a huge page size, or a text value | SEC-5: page size fixed at 25 on the server; bad `start` is read as 0 or gives an empty page; never widens scope |
| A4 | Any manager | Reads the `total` count to learn the size of someone else's team | SEC-4: totals are only ever counts inside the caller's own scope |
| A5 | Manager at a shared shop phone | Logs out; the next person presses Back | SEC-8 (her R15): tile and sheet cleared when the page is hidden; real-phone test before dev |
| A6 | Departing manager or HR with a live session | Opens Home after being marked Left | SEC-6: caller must have an Active Employee record, checked in the tile's call itself |
| A7 | CXO | Opens Home and sees every company's names | SEC-3 |
| A8 | Wrong data | An innocent person is named (ALV-573, unknown device id, wrong weekly off) | PRIV-4, PRIV-5, PRIV-6 and Step 0 |
| A9 | A name holding markup, e.g. `<img onerror=…>` | Script runs in HR's browser | SEC-9 (N7) |
| A10 | Server fault | Query fails and the tile reads "No one" | SEC-10 (OPS-8) |
| A11 | Manager, HR | Uses the list to rank or punish without checking | Not a code control. Wording rules (PRIV-7) and the kill criterion in the brief. Residual risk, section 10 |

---

## 5. Requirements

Each one says what must be true and how it is tested. The analyst traces each to an
acceptance criterion. "Seen to fail" means: break the rule in the code, watch that test go red,
put it back (verify rule 5).

### Security

**SEC-1 · Only managers and HR can call the tile, decided on the server.**
The tile's method is `@frappe.whitelist()` without `allow_guest`, and it refuses Guest
explicitly, as `get_home` does (`home_api.py:740-742`). It answers only when the caller is
(a) HR by `permitted_companies()` (`access.py:238-259`) and not a System Manager (SEC-3), or
(b) has at least one Active direct report. Anyone else gets a `frappe.PermissionError`, not an
empty list. The Home flag that tells the page to call it (OPS-11) is a hint only; the server
never trusts it.
*Test:* as a plain employee, a peer, a Guest and a Vendor User, call the method: each refused.
Seen to fail with the role check removed.

**SEC-2 · Never use the "peers" group.**
The tile must not use `_scope_filters` (`home_api.py:384-405`) as written, because its third
branch returns the caller's peers (`:398-404`). Use only two scopes:
- manager: Active employees with `reports_to` = the caller, one level only, as `_reports`
  (`home_api.py:347-354`) or `held_team._team` (`held_team.py:45-51`, which uses
  `_reports_to(me.name, deep=False)`, `attendance_analytics.py:105-114`);
- HR: `permitted_employee_filters()` (`access.py:297-331`) plus `status = Active`, pushed into the
  database query.
**Note for the engineer:** `held_team._team` also returns nobody when the tenant's
"manager on behalf" switch is "0" (`held_team.py:49`, `attendance_correction.py:1679-1694`).
That is a product choice, not a security one. Do not reuse `_team` unless that is wanted; say
which in the strategy.
*Test:* employee E has manager M and peer P. P is on list A. As E: refused. As M: P is listed.
Seen to fail by switching the code to `_scope_filters`.

**SEC-3 · A CXO gets no names.**
A caller holding System Manager (or Administrator) gets no tile, even though
`permitted_companies()` gives them every company (`access.py:248-249`). Fail-closed default
until Surbhi answers Q-S1 (section 9).
*Test:* a System Manager login with two companies, each with someone on list A: refused, and
the Home flag is off. Seen to fail with the check removed.

**SEC-4 · The browser sends no scope.**
The only arguments are `list` (`"a"` or `"b"`, anything else refused) and `start` (an integer).
The server reads the caller from the session. No employee, company, branch, manager or date
argument is read, even if sent (N8). Totals count only rows inside the caller's own scope.
*Test:* as manager M of team X, call with `employee=<team Y person>`, `company=<other company>`,
`branch=<other branch>`: the answer is byte-for-byte the same as without them.

**SEC-5 · Paging cannot widen anything.**
Page size is 25, set on the server, not read from the browser. `start` below 0 or not a number
counts as 0. `start` past the end returns an empty page with the same total. Home shows 3 per
list.
*Test:* `start=-5`, `start="x"`, `start=10**9`, `page_length=10000`: none returns more than 25
rows or anyone outside scope.

**SEC-6 · The caller must be an Active employee.**
Both manager and HR callers need an Active Employee record behind their login, read with
`status = "Active"` as `_me` does (`home_api.py:110-121`) and `_employee_for` does
(`attendance_correction.py:287-295`). ERPNext switches a leaver's login off only when the Employee is saved with a non-Active status and a linked login; a status changed any other way, or no linked login, leaves it on (lesson 3; corrected 23 Dec 2026, see 197's 06-security-review.md section 4), and
`permitted_companies()` can still give a leaver HR companies through their User Permissions
(`access.py:253-256` does not check the Employee status). Listed people are Active only.
*Test:* HR user H with Company permission, Employee set to Left, login still enabled: refused.
Manager set to Left: refused. A Left report is never listed.

**SEC-7 · Nothing is stored, cached or sent elsewhere.**
No DocType, table, Redis key, job, notification, bell count or email (OPS-1, OPS-5, N5). Any
memo lives for one call only, as `get_home` does (`home_api.py:748-756`). The answer carries
`Cache-Control: no-store` (OPS-13, N3), travels by POST, and no name or id goes in a URL (N2) or
in `localStorage` / `sessionStorage` (N6).
*Test:* after a call, no new Notification Log, Email Queue or Error Log row; response header
checked; a grep test that the tile's JS writes no storage key.

**SEC-8 · Back after logout on a shared phone (her R15, 21 Dec 2026).**
When the page is hidden (`pagehide`) the tile and sheet are emptied from the page. When the page
comes back from the browser's back-forward memory (`pageshow` with `persisted`), the tile is
emptied and asks the server again, which refuses after logout. My ruling on OPS-14: this is
enough for this slice; a `no-store` header on the whole portal page is wider than this slice
needs.
*Test:* on one real Android phone in Chrome (the DTC handset type) and on desktop Chrome: open
Home as a manager with a name showing, log out, press Back. No name is visible. Done **before
dev**, recorded with the phone model and browser version.

**SEC-9 · Names are shown as text.**
Every name, branch and company in the tile and the sheet goes through the frame's `esc` helper
(`next-home.js:14-19`, N7).
*Test:* an employee named `<img src=x onerror=alert(1)>` on list A shows as text in the tile and
the sheet.

**SEC-10 · "Could not check" never looks like "No one" (OPS-8).**
The tile is run without a default passed to `_card` (`home_api.py:95-107` returns the default
silently when one is given). A failure returns an error state; the page draws "No one" (HR) or
nothing (manager) only from a complete answer with a `checked_up_to` date and two lists. A scope
lookup that fails must raise, never fall back to "nobody". Error Log rows carry the card name
and the traceback only, never a name or employee id (N4, `home_api.py:96-100`).
*Test:* make the query throw: the manager's Home shows the error card, not nothing; the Error Log
row contains no fixture name or id. Seen to fail with `default=[]`.

### Privacy

**PRIV-1 · Only the allowed fields leave the server.**
Each row carries exactly: employee id, employee name, days, (list A) first and last date, and for
HR the branch and, when the caller covers more than one company, the company. The top level
carries the two lists, their totals and `checked_up_to`. Nothing else (section 2, N9).
*Test:* the keys of every row and of the answer are compared to a fixed list. Adding one field
fails the test.

**PRIV-2 · The employee's own line is about the caller only (her R9, 21 Dec 2026).**
The line's data comes inside `get_home`, as one new key in `HOME_KEYS` (`home_api.py:64-72`),
computed for the caller's own Employee and nobody else. It uses **the same function** as the tile,
so the person and their manager see the same fact. `get_home` still carries no other person's
name (OPS-15).
*Test:* the own-line key holds only the caller's own count and dates; a test asserts `get_home`
for a manager contains no report's name or id; a test that the own line and the manager's row
agree for the same person on the same day.

**PRIV-3 · The one-way rule: if a manager can see it, the person can.**
Whenever a person is on list A or B for their manager or HR, their own Home shows the line, in the
wording of 01b section 6.4. "Ask HR" with no button where they cannot file (her Q2).
*Test:* for each fixture on a list, their own Home shows the line; for each fixture not on a
list, it does not.

**PRIV-4 · Do not name a person when the record is in doubt (accuracy, s.8(3)).**
A day is left out (never counted) when any of these is true. This is the brief's section 5 rule
table; I make each one a privacy rule because each one stops a false name:
- the person has **any** Employee Checkin on that day, **including one HR set aside**
  (`aside_filter`, `payroll_rules_apply.py:654-657`, would hide set-aside punches; for naming,
  any punch at all is doubt) [ASSUMPTION: the BA confirms this with Surbhi; it is the
  fail-closed reading];
- a leave application that is Open or Approved covers it (her Q1; statuses are
  Open / Approved / Rejected / Cancelled, `leave_application.json:179`);
- an Attendance Request for the day is still open;
- the day is a weekly off or holiday on the **person's own** holiday list;
- almost the whole branch is Absent that day (the doubtful-day rule the brief cites at
  `data_review.py:33-34`: 95% or more Absent and under 5% checked in);
- the day is before joining, after relieving, or today.
*Test:* one fixture per rule, each one that would be named without the rule. Each test seen to
fail with its rule removed (01b AC 12).

**PRIV-5 · Agency staff are never named (her Q9).**
An employee with the `employment_agency` field set (`org_label.py:29`, the one agency field for
all sites) is left off both lists and gets no own line. If the field does not exist on a site,
no one there is agency; the code must check the field exists rather than fail or guess.
*Test:* an agency fixture with 10 Absent days and no punches is not listed. A site without the
field still answers.

**PRIV-6 · Step 0: check real names before it ships (kill criterion 2).**
Before main, on a copy of each tenant with data (DTC, Grace, PPJ): count who would be named, and
hand-check 30 names (or all, if fewer) against punches and leave. Target: 0 wrong. More than 3 in
30 wrong stops the slice. The result, the site, the date and who checked it go in the slice
folder, with counts only, no names.
*Test:* this is a recorded check, not code. The reviewer reads the record.

**PRIV-7 · Words that state a record, not a judgement.**
No reason, no "AWOL", "absconding" or "unauthorised", no ranking, no red. "Marked absent. No
leave application on record." The "How counted" sheet says the rules in PRIV-4.
*Test:* a word-list test on the tile, sheet and own line in English and Hindi.

---

## 6. Obligations engaged

I am not a lawyer. These are engineering readings of published text.

| Obligation | What it means here | Source and date checked |
|---|---|---|
| DPDP Act s.7(i): processing "for the purposes of employment or those related to safeguarding the employer from loss or liability" | The likely basis for an employer reviewing attendance. Whether it covers a named list on Home is for counsel (Q-C1) | dpdpa.com (a mirror, not the gazette), read 21 Dec 2026; baseline also read it 23 Nov 2026 |
| DPDP Act s.5(1): notice goes with "every request made to a Data Principal under section 6 for consent" | If the basis is s.7(i), not consent, a s.5 notice may not be required. Counsel must say (Q-C1) | dpdpa.com, read 21 Dec 2026 |
| DPDP Act s.8(3): where data is "likely to be (a) used to make a decision that affects the Data Principal … the Data Fiduciary … shall ensure its completeness, accuracy and consistency" | A manager may act on this list. So accuracy is a duty, not a nicety. PRIV-4, PRIV-5, PRIV-6 | dpdpa.com, read 21 Dec 2026 |
| DPDP Act s.8(5): "reasonable security safeguards" | SEC-1 to SEC-10 | dpdpa.com, read 21 Dec 2026; baseline 6 Dec 2026 |
| DPDP Rule 6(1)(c): "visibility on the accessing of such personal data, through appropriate logs" | Not met by this slice, and not met by Home today. A view log per Home load is a new log pipeline; no stated obligation is in force yet. Programme gap, section 10 | baseline, re-read 6 Dec 2026 (under 90 days) |
| Commencement: most of the Act and Rules 3, 5-16 from **13 May 2027** ("in most sources (one says 12 May)") | Not in force today; we build to it now | baseline, re-checked 23 Nov 2026 (under 90 days) |

**Stale entry:** the baseline's DPDP obligations table (notice, consent, accuracy rows) was last
verified 24 Aug 2026, 119 days ago. I re-read s.5, s.7 and s.8 today on the same mirror, which
covers what this slice relies on. I did not update the baseline file in this run (I was asked
to write only this file). Updating its date is a follow-up for me.

**The data-minimisation flag (brief, 01b):** met by PRIV-1 and N9: no reason, leave type or
punch time leaves the server.

**The purpose and notice flag:** purpose is "help the employer's manager and HR see and fix gaps
in attendance records". No new collection. On notice, see Q-C1.

**Does the joiner-style notice need a line?** The joiner page shows the **tenant's own words**
from a site setting (`joiner_public.py:343`), not ours, and only to people joining. There is no
general employee privacy notice in the product (feature map A7 and G1, status "?"). So: we do
not edit the joiner notice text. If counsel says staff must be told, the tenant adds a sentence
to its own employee notice and its joiner notice text, for example *"Your manager and HR can see
when you have been marked absent for 7 or more working days with no leave application."* That
is a switch-on checklist item for each tenant, not code.

## 7. Small findings in existing code (not blocking)

- **P4 · `is_hr` turns true on an error.** `home_api.py:795` is
  `bool(_card("hr_scope", permitted_companies, default=None))`. On a failure `_card` returns
  `{"error": True}`, which is truthy. Today no leak follows, because the next HR read calls
  `permitted_employee_filters()`, which returns `NO_EMPLOYEES` for a non-HR person
  (`access.py:321-322`). For this slice it is why SEC-1 says the server never trusts the Home
  flag. (proven in code; the failure path not run)

## 8. What must exist for each control to be seen working (lesson 1)

| Control | Needs, in test data or on the real site |
|---|---|
| SEC-2 | An employee with a peer who is on a list |
| SEC-3 | A System Manager login, two companies, a named person in each |
| SEC-6 | A Left manager and a Left HR user whose logins still work |
| PRIV-4 | Absent runs of 7+ with, on one day each: a punch, a set-aside punch, Open leave, an open request, a weekly off, a branch-wide day |
| PRIV-5 | An agency employee with long Absent runs (DTC has 44 agency staff, memory note; on the real site, not checked) |
| PRIV-6 | Real Absent runs on a tenant copy. **If nobody on any tenant reaches 7, every control reads 0 and proves nothing.** Step 0 says which |

## 9. Questions

**Must know**

| # | For | Question | My reading, and the default meanwhile | Blocks |
|---|---|---|---|---|
| Q-S1 | Surbhi | A CXO (System Manager) gets no tile. And an HR person who also holds System Manager also gets none, because the code cannot tell the two apart without a new rule. Is that right? | Yes, no tile. Fail-closed. I believe DTC's HR users do not hold System Manager (they lost "Data to review", memory ALV-729), so this probably costs nobody. **not checked on data** | SEC-3 |

**Should know**

| # | For | Question | Default meanwhile | Blocks |
|---|---|---|---|---|
| Q-C1 | Counsel | "Our customers' managers and HR will see, on their home screen, the names of their own staff who are recorded absent 7 or more working days with no leave application. Nothing is stored; the staff member sees the same line about themselves. (a) Is this covered by s.7(i) without consent? (b) Must the employer tell staff, and where (employee notice, joiner notice)? (c) Does s.8(3) need anything beyond the accuracy rules we apply (section 5, PRIV-4 to PRIV-6)?" | Build as specified; do not switch on for a customer until answered or Surbhi accepts in writing | Switch-on, not the build |
| Q-S2 | Surbhi | PRIV-4: a punch that HR set aside still keeps the day off the list? | Yes, keep it off (fail-closed for naming) | One PRIV-4 rule |

**Nice to know:** whether Hindi wording gets a native check before Hindi users see it (01b already
lists this).

## 10. Residual risk

| Risk | Label | Owner | Accepted? |
|---|---|---|---|
| A manager acts on a list built from a wrong record that the PRIV-4 rules do not catch | Intentional trade-off; Step 0 measures it | Surbhi | Not yet. Needs her name and date after Step 0 |
| No record of who viewed whom on Home (DPDP Rule 6(1)(c), from 13 May 2027) | Temporary debt for the whole product; removed by a product-wide access log, not by this slice | Surbhi | Not yet |
| The list is used to rank or punish | Acceptable simplification; wording only, no code control | Surbhi (kill criterion 5 in the brief) | Not yet |
| Notice duty unclear (Q-C1) | Temporary debt; removed by counsel's answer | Counsel, then Surbhi | Not yet |
| At 360 px, Pending's first row is cut while the tile shows (01b) | UX, not security | Surbhi | Accepted 21 Dec 2026 with the design |

No accepted security risk exists yet for this slice. Each "Not yet" needs a name and a date before
release.

## 11. What I could not check

- Any real data: how many would be named, the 30-name sample, whether DTC HR users hold System
  Manager. Needs a read-only query on a tenant copy (Step 0).
- The destination screens' own scope checks. The manager's fix-the-day screen checks scope on
  every row according to its docstring (`held_team.py:12-14`); HR's month screen not read. This
  slice must not change them; the review checks that a tap cannot open someone out of scope.
- Back-after-logout on a phone (SEC-8 makes it a test).
- The prototype in a browser. I read the design text, not the drawing.
- That each tenant is a separate database. Not re-checked this session.

## 12. Subtract pass

Removed from my draft: an access log of who viewed the tile (a new log pipeline with no
obligation in force; kept as residual risk instead); a whole-page `no-store` header (wider than
needed; SEC-8 is smaller); a separate requirement for multi-company HR (her Q5 answer is already
what `permitted_employee_filters()` does, so it sits in SEC-2); a rate limit for the sheet (nginx
already counts per IP, `nginx.conf:347-348`, per DevOps; nothing in scope needs more); a sensitivity
class register (product-wide, not this slice). Ten SEC and seven PRIV items remain; each answers
a named abuse case or obligation.

---

**For the analyst:** every SEC and PRIV item needs an acceptance criterion. SEC-2, SEC-3, SEC-10
and each PRIV-4 rule need a test seen to fail. **For the engineer:** read bad news 1 and 2 before
choosing a scope helper. **For the reviewer:** I wrote these requirements, so I should not be the
only one who checks them at review (lesson 6).
