# 180 - Security and privacy requirements: grooming moves into the person's card

Date: 15 Dec 2026 · Author: `hrms-security-privacy-engineer` · Mode: requirements (before the spec)
Read: `origin/dev` at **`11035b63e`** (fetched 15 Dec 2026, same commit the brief, design and DevOps read), by `git show` and `git grep` only. Slice docs: `01-product-brief.md` (with both decision blocks), `01b-ux-design.md` (with "Surbhi's design decision — 15 Dec 2026"; prototype v2 agreed), `07-devops-inputs.md` §1-§2, `01a-ux-opportunities.md` (headings only).
**No bench, no dev site, no production. Nothing was run.** Every "proven" below means "I read the line at that commit". No permission result here was tested as a real user on a real site.

Labels: **proven** = read in code at `11035b63e` · **inferred** = my reading, not run · **not checked** = I did not look · `[ASSUMPTION]` = my working guess.

## Bad news first

1. **The browser receives the whole team's grooming state to draw one person.** `grooming.today()` sends one row per clocked-in direct report: name, job title, clock-in time, half-day leave this afternoon, today's mark with its reason (including a manager's typed "Other" words) and who marked it, and why a mark is refused. The audience has not changed (it is the same manager, the same people, the same call Whole team makes today). What is new is that it now arrives every time a card opens, while the screen shows one person. **Acceptable, with the guards below.** [proven: `grooming.py:1213-1284`]
2. **A wrong-person risk on a pay screen, in two places.** (a) `not_in` carries names only, so the card would have to match by name (`grooming.py:1254`). (b) The card fetches its data in the background. If a slow reply for one person lands after the manager has opened someone else, the card could show the first person's state, and Mark could go to the wrong person. Both are fixable cheaply (SEC-3, SEC-4). [(a) proven; (b) inferred from `openEmpScorecard` (`portal.js:17167`) and `gpFetch`'s "late" answer, not run]
3. **The new card pastes server text into the page.** `drT` drops its arguments in as raw text (`portal.js:17838-17842`), and the "Other" reason is free text typed by a manager, checked only for banned words, not for HTML (`grooming.py:99-109`). If the new card passes a name or reason into `drT` without escaping it, one manager's typed words could run as code in HR's or another viewer's browser. SEC-5. [proven: code read]
4. **Risk tier.** The brief says Tier 2. The server rules do not change, so I agree the build is Tier 2 work. But the card shows pay-related personal data and decides on screen whose Mark button appears, and `usage-discipline.md` §1 puts personal data in Tier 1. **I recommend Tier 2 for the build, with a separate security verification at review (06), not a reviewer-only check.** Surbhi decides (Q5).

## 1. Threat model in four lines

1. **Who wants this, and the cheapest way in.** A curious colleague or a customer looking over a branch head's shoulder (the screen in a shop). A manager who marks people outside their team, marks someone who was not there, or marks a lot of people. A manager who marks and then undoes the mark to scare someone. A manager who has left but still has a login.
2. **Blast radius of one mistake.** One person's pay for one month (one mark, at most 3 per month, capped at the legal limit). If the scope check failed, it would be one manager's whole team of 50-100 people. A cross-company or cross-tenant leak is not possible through this slice: there is no new endpoint and no new query (inferred: the only server change is one extra field in an existing reply).
3. **What becomes possible that was not before.** Nothing new on the server. On screen: grooming for one person inside their card, and a name search on Team View that runs in the browser. Grooming leaves Whole team, so 70 names next to a pay button are no longer on screen every morning. **On balance this slice reduces exposure.**
4. **How we would find out.** The marked person is told at once, with the manager's name and reason (`notify_marked`, `grooming.py:891`). People with no login are not told by the system. HR gets a bell at the third mark (`notify_flag`). Refusals go to the security log, which holds about 2 MB before old lines are lost (memory `alv391`; working on production **not checked**). No alert tells anyone when one manager suddenly marks many people (see Worries).

## 2. Data inventory

The slice stores no new data. It adds one field to one reply.

| Data | Where it comes from | Class (baseline A1) | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| Grooming mark: person, day, reason, "Other" text, marked by, as Manager or HR, told in person | `Grooming Mark` (existing) | **sensitive** (a disciplinary, pay-affecting record) | The month's grooming deduction; the person's right to know and to ask | Existing: erased 6 months after the person leaves (proven: the controller's `on_trash` message, `grooming_mark.py:38-41`; the erase job was not re-read) | The person; the marker; the current direct manager for today's marks; HR in scope (`may_read`, `grooming.py:507`) |
| Today's state per report: may be marked or not, why not, at the limit, raised with HR | Worked out per request, never stored | sensitive | To show the right button | None (not stored) | Direct manager (`today`), HR in the month |
| First clock-in time today | `Employee Checkin` via `_facts` | internal | "Clocked in 9:12" line | Existing punch retention | Direct manager (already shown) |
| Half-day leave this afternoon (a yes or no, no leave type) | `Leave Application` | internal | Tells the manager the person leaves at midday | Existing | Direct manager (they approve the leave) |
| Review lines and HR's review note | `Grooming Review` via `month_lines` | sensitive | Manager knows HR will talk to the person | Existing | Person, direct manager, HR |
| **New: the employee id in each `not_in` entry** | `Employee.name` | internal | Match the card by id, never by name | Not stored | Direct manager (the same people as now) |
| "Find a person" typed text | The manager's keyboard | internal | Filter tiles already on the page | **Memory only, gone on page change** | The manager |
| Money (rate, Basic, limit in rupees) | | sensitive | Not for a manager | | **Never a manager** (proven: `month_lines` adds `rate_words` only for self or HR, line 1371; the 066 test asserts no "₹" in `today()`) |

## 3. Who must see what, and who must NOT

**Rule for the card (fail closed):** the grooming card appears only when the opened person's **employee id** is in `today()`'s `rows` or `not_in`. Nothing else counts: not being allowed to open the scorecard, not a name match, not a tile on the page.

| Who | Tiles on Team View | The card on opening a person | The network replies | Proven / inferred |
|---|---|---|---|---|
| **Direct manager** (Active, person's `reports_to`) | No grooming word, colour or count | Yes, for an Active direct report in a company with grooming on | `today()`: their whole clocked-in team. Month call: that person's month, grooming key with own marks plus today's marks | proven: `today()` filter `reports_to = me, status Active` (`grooming.py:1224`) |
| **Effective manager who is not `reports_to`** (the HR Manager employee, for people with no manager; `get_effective_manager`, `alvoraa_goals/permissions.py:64-71`) | Can open the scorecard (`hr_api.py:1210`) | **No card.** `today()` does not list people with no `reports_to` | No row for that person | proven for the gate and the filter; the card behaviour is a requirement, not built |
| **Skip-level manager** (deep reports) | Not on the tiles for a manager (inferred: tiles draw `d.team`, the direct reports, `portal.js` `renderTeamData`) | **No card.** The scorecard refuses a non-HR viewer who is not the effective manager (`hr_api.py:1211-1216`) | The month call allows deep reports (`_subject`, `attendance_correction.py:443`), but `month_lines` returns no grooming key unless direct manager or the marker (`grooming.py:1360`) | proven |
| **Former manager** (person moved to someone else, same or earlier day) | Person not on their tiles | No card (not in `today()`) | Month call: only if still a deep report; the grooming key then shows only marks they made (`owns`, line 1357) | proven; existing behaviour, not changed |
| **HR in scope** (HR Manager / HR User) | Team View is their HR scope, capped at 50 (`hr_api.py:585-617`) | **Card only for their own direct reports.** HR marks everyone else from the person's month, as today (design §1) | `today()` lists only their own direct reports | proven for the reply; "HR sees no card for others" is the design and my default (Q1) |
| **HR out of scope / another company** | Not on tiles | No card; the scorecard refuses (`_hr_target_employee`, `hr_api.py:1220`) | Nothing | proven for the gate |
| **CXO** | Whatever their roles give them on Team View | Card only for their own direct reports | Same as a manager or HR, by role | inferred: I did not find a separate CXO role path in these files; not checked |
| **The marked person** | Not applicable (not their own manager) | Never a card about themselves; marking yourself is refused (R2, `grooming.py:405`) | Their own month, unchanged | proven |
| **A colleague with no reports** | Team View empty | Nothing | `today()` returns `{"show": False}` (line 1225-1226) | proven |
| **A manager who has left** (login still on; ERPNext does not disable it) | `get_manager_dashboard` has no employee | Scorecard refused SEC-16 (`hr_api.py:1201-1206`) | `today()` returns `{"show": False}`: `_active_employee` needs status Active (line 194-196) | proven |
| **A report who has left** | Not on tiles (Active only) | No card | Not in `today()` (Active only); the 066 test asserts it (`test_grooming_066.py:821`) | proven |
| **Guest** | - | - | `today` is a plain `@frappe.whitelist()`, which refuses Guest (line 1213) | proven |
| **Someone looking over the shoulder** | Tiles carry nothing about grooming | One person, only after the manager chose them | - | design rule; PRIV-2 |

## 4. Abuse cases

| # | Actor and action | What stops it today | What this slice must keep or add | Label |
|---|---|---|---|---|
| A1 | **A manager marks someone outside their team** (sends another manager's report's id to `mark`) | The record's `validate` runs `may_mark` with a row lock (`grooming_mark.py:43-59`); R6 refuses anyone who is not a direct report or in HR scope (`grooming.py:409-414`). This applies to every door: portal, Desk, REST, import | No change to the rule. The card never offers Mark outside `today()` (SEC-1). Proof the server still refuses (SEC-2) | proven in code; existing tests `test_ac72_not_in_manager_scope`, `test_ac46_a_manager_whose_report_moved_today_is_refused` (not re-run) |
| A2 | **A manager marks a person who was not there** | R8: no counting punch today, no mark (`grooming.py:482-484`). R9: on leave all day. R7: a manager can mark only today | No change. **Keep Q9's answer "leave as today":** the punch is the only structural proof the person came in. Letting a manager mark a present person who never punches would rest the fine on the manager's word alone | proven |
| A3 | **Mass marking** (many people in one day, by hand or script) | One live mark per person per day (R10), 3 per person per month (R12), the legal limit, each person told, owner and time recorded (`track_changes: 1` in the DocType). **No limit on how many people one manager marks in a day, and no alert** | Moving Mark into one card at a time makes mass marking slower than the old list (inferred). No new control proposed (Q3) | proven for the limits; "no alert" inferred from the code I read |
| A4 | **Using Undo to hide a mark, or mark-undo-mark to scare someone** | Undo is a cancel, never a delete: the record stays with `removal_reason = "Marked by mistake"` (`grooming_mark.py:139-155`); Undo works only for the marker, only as Manager, only the same day, only before the slip. A person with a login is told both times (`notify_removed`, line 924). After an undo, a fresh mark the same day is allowed, because cancelled marks do not count (`_facts` reads `docstatus < 2`, line 352) | The card's Undo must call the same `undo` (PRIV-3). No new rule (Q4) | proven |
| A5 | **Name collision**: two reports called "Rohit Khan" | Tiles show the job title under the name (`renderTeamData`); `mark` takes the employee id, not a name (line 1134); HR can remove with "Marked on the wrong person" | `not_in` gets the id (SEC-3); the card matches by id only (SEC-1); a slow reply cannot paint the wrong person (SEC-4) | proven for today; the fixes are requirements |
| A6 | **A manager's typed "Other" words carry HTML** | `clean_other` limits length and bans words about religion, health and so on, but does not strip markup (`grooming.py:99-109`). The existing grooming code escapes with `gpEsc` | Every value in the new card is escaped, including values passed to `drT` (SEC-5) | proven |
| A7 | **Shared handset**: the next person to pick up the phone sees the last manager's card | Login is per person; `today()` is sent as POST (`gpSend` uses POST whenever there are arguments, `portal.js` `gpSend`), so the browser does not cache the reply (inferred) | Nothing grooming-related or the search text goes into storage or a URL (PRIV-4) | inferred |
| A8 | **A manager who has left keeps using their login** | `_active_employee` and `_get_employee` both require status Active | No change; tested in SEC-1 | proven |

## 5. Obligations engaged

I am not a lawyer. These are engineering readings of published sources.

| Obligation | What it asks of this slice | Source and date checked |
|---|---|---|
| **DPDP Act s.8(5) and Rule 6: reasonable security safeguards** (access control among the minimum measures) | The card must not show grooming to anyone the server does not already allow (SEC-1, SEC-4, SEC-5) | Commencement **13 May 2027** in most sources (one says 12 May). Search summaries of PIB, Mondaq and Legal500, read **15 Dec 2026**; gazette not read. The baseline's DPDP table says "Verified 24 Aug 2026" (stale by the 90-day rule) and its phase dates were re-checked 23 Nov 2026 |
| **DPDP Act s.8(3): completeness, accuracy and consistency** where data is used for a decision about the person | A mark that reaches pay must be on the right person: match by id, never by name (SEC-3, SEC-4) | Act text summarised by dpdpa.com and others, read **15 Dec 2026**; secondary sources only. Same commencement date. ⚠ Not in the baseline file today; I recommend adding it (not done: the baseline has someone else's unsaved edit in the shared checkout) |
| **Code on Wages s.18 (deductions and fines)** | **Not changed.** The grooming rules (3 per month, the 3% limit, told at once, one reason, undo until midnight) stay exactly as slice 066 built them with counsel | Baseline row verified 4 Dec 2026 (fresh) |

No question for counsel: the slice changes no rule. If the build changes any of R1-R13 in `_decide`, it becomes Tier 1 and goes back to counsel (design ⚠10).

## 6. Requirements

Each one is something the BA turns into an acceptance criterion and the test engineer proves. The test must be able to fail: break the guard, watch the test fail, put it back.

### SEC-1 · The card appears only for a direct, Active report, decided by employee id

The grooming card is drawn only when the opened person's employee id is in `today().rows[].employee` or `today().not_in[].employee`. No other signal decides it: not scorecard access, not a name, not a tile. If `today()` says `show: false`, fails, or does not list the person, there is no card and no Mark button.

**Test.**
- Python, as a manager (name the site and the test users): `today()` contains **no row and no `not_in` entry** for (a) another manager's report, (b) a deep report, (c) a person with no `reports_to` (effective-manager case), (d) a report who has left, (e) a report in a company with grooming off. As a manager who has left: `{"show": False}`.
- JS: open the scorecard for (b) and (c) as the HR Manager employee: no element with the grooming card's id and no Mark button. Open it for a direct report: the card is there.
- Break-to-fail: in the JS test, make the card fall back to "draw if the scorecard opened". The test must go red.

### SEC-2 · The server still refuses, whatever the card shows

The card calls the existing `grooming.mark`, `grooming.undo` and `grooming.raise_with_hr` and nothing else. No new endpoint, no `ignore_permissions`, no change to `_decide`, `may_mark`, `may_read`, `mark_has_permission` or the controller.

**Test.** The 066 suites pass unchanged apart from the `not_in` shape (`test_grooming_066.py`, `test_grooming_cap_066.py`, `grooming_race_066.py`, `portal_grooming_066_test.js`). The review names, from those suites, the tests for: R6 outside the team, R7 not today, R8 no punch, R10 second mark, R12 limit. The diff check: `git diff` on `grooming.py` touches only the `not_in` line; the `ignore_permissions` count in `grooming.py` stays 0 (today it appears only in the docstring, line 20).

### SEC-3 · `not_in` carries the employee id

Each `not_in` entry carries the employee id and the name. The card never matches anyone by name.

**Test.** Python: two Active direct reports with the same `employee_name`, one with a punch today and one without. `today()` lists one in `rows` and one in `not_in`, each with its own id. JS: open each card; each shows its own state ("Clocked in" with Mark, versus "has not clocked in today"). Note for the engineer: `test_grooming_066.py:820` asserts `"Asha G066" in d["not_in"]` and will need updating to the new shape. The only browser reader of `not_in` today is the Whole team card (`portal.js:18829`), which this slice removes.

### SEC-4 · A late reply never paints the wrong person

A grooming reply is drawn only if it belongs to the card that is open now, for the same employee id. Mark, Undo and Raise send the id or mark name that came with the reply on screen. If the manager closes the card or opens another person before the reply arrives, the reply is thrown away. This includes the "late" answer that `gpFetch` hands back after a 15-second timeout.

**Test.** JS: open person A, hold A's `today` reply, go back, open person B, then release A's reply. B's card shows B's state or the loading state, never A's. Then tap Mark on B's card: the `mark` call's `employee` is B's id. Break-to-fail: remove the guard and watch the test fail.

### SEC-5 · Everything from the server is escaped before it reaches the page

Every value the card shows (first name, full name, reason including the typed "Other" words, the marker's name, the server's refusal sentence, HR's review note) is escaped before it goes into HTML. That includes values passed as arguments to `drT`, because `drT` inserts its arguments as they are.

**Test.** JS: give a report the name `<img src=x onerror=window.__x=1>` and a mark with "Other" words `<b>x</b>`. Render the card in every state that shows those values. Assert that no `img` or `b` element is created inside the card and that `window.__x` is not set. Break-to-fail: remove one `gpEsc`.

### PRIV-1 · The `today()` reply grows by one field only, and never carries money

The only change to the reply is the employee id in `not_in`. No other key is added to a row, to `not_in` or to the top level. A manager's reply never contains a rupee figure, Basic or rate.

**Test.** Python: pin the exact set of keys of a `rows` entry (both the marked shape and the not-marked shape), of a `not_in` entry and of the top level. Keep the existing `assertNotIn("₹", ...)`.

### PRIV-2 · Grooming shows for one person at a time, after the manager picks them

Team View tiles, the "Find a person" results and Whole team show no grooming word, colour, count or button. Opening Team View does not call `grooming.today`. Only opening a person's card does. Whole team no longer calls it at all.

**Test.** JS: open Team View with a team that has marks today. Assert zero calls to `alvoraa_portal.grooming.today` and no "grooming" text or grooming class in the tile area. Open Whole team: zero calls. Open one card: exactly one `today` call. Type in "Find a person": zero network calls of any kind.

### PRIV-3 · The person is still told, and Undo stays a recorded cancel

A mark made from the card notifies the person at once, with the manager's name and the reason, as before. Undo from the card is a cancel with the reason "Marked by mistake". The record stays, and the person is told it was removed. The "I told {name} in person" tick still blocks a mark for a person with no login.

**Test.** Python, using the same endpoints the card uses: mark, and assert a notice to the subject with the marker's name and the reason. Undo, and assert `docstatus = 2`, `removal_reason = "Marked by mistake"`, a removal notice, and that the record still exists. For a person with no login, `mark` without the tick is refused (R13). JS: the card's buttons call `mark` and `undo` with the open person's id or mark name.

### PRIV-4 · Nothing about grooming, and no search text, is stored or put in a URL

The grooming replies and the "Find a person" text live in page memory only. They are not written to `localStorage`, `sessionStorage`, IndexedDB, a service-worker cache, the URL, the browser history or the page title. A reply is dropped when its card closes.

**Test.** JS: spy on `localStorage.setItem`, `sessionStorage.setItem` and `history.pushState`/`replaceState`. Open a card, mark, undo, and type a name in the search. Assert no call carries a grooming key, a name or the typed text, and that `location.href` has none of them. Review step: read the response headers once on the local bench for `grooming.today` and confirm they do not allow a shared cache. Not checked yet. The calls are POST, which browsers do not cache by default.

### PRIV-5 · No personal data in logs or the browser console

The new code writes no name, reason or reply to a server log, `console.log` or an error message sent anywhere. Server refusals stay as they are: login and rule code only (066 PRIV-7, `access.refuse`).

**Test.** Review step: `git diff` shows no new `console.log`, `frappe.log_error` or `logger(` calls carrying reply data. JS: render the card while a spy on `console.*` asserts no call contains the test person's name.

## 7. Questions for Surbhi

None of these block the spec. Each has a default I will apply until she answers.

| # | Kind | My reading | Question | My recommendation and the default meanwhile |
|---|---|---|---|---|
| Q1 | Should know | HR opening someone in their HR scope (not a direct report) on Team View gets **no grooming card**. HR still marks from the person's month, as today | Is "HR marks from the month, not from Team View" right? | **Yes, keep it.** A card for all of HR's scope would widen who sees grooming on Team View and needs a server change. Default: no card |
| Q2 | Should know | People with no manager set have the HR Manager employee as "effective manager". That person can open their scorecard but gets **no grooming card**. HR marks them from the month | Accept? | **Accept.** Grooming follows `reports_to` only, the same rule as the server. Default: no card |
| Q3 | Nice to know | Nothing warns HR if one manager marks many people in a day. HR's report "People with grooming reds this month" groups by person, not by who marked (proven: report JSON). HR can still filter the Grooming Mark list by who created it (inferred, not tried) | Do you want anything for this now? | **No build.** This slice makes mass marking slower. Watch the monthly count (brief §9). Build only if the count jumps |
| Q4 | Nice to know | A manager can mark, undo and mark again the same day. Each step sends the person a notice. Every step is kept on record | Leave as is? | **Leave it.** The notices and the kept records are the safeguard. Changing it is a rule change, which goes to counsel |
| Q5 | Should know | The build is Tier 2, but the card shows pay-related personal data | Accept Tier 2 for the build, with a separate security verification at review? | **Yes.** Same cost for the build; my 06 checks SEC-1 to SEC-5 against the diff |
| Q9 (brief) | Should know | A present report who never punches cannot be marked | Still "leave as today"? | **Yes, for a security reason too:** the punch is the only proof the person came in (A2). Default: unchanged |

## 8. Worries (cannot yet be written as "this actor, in this state, calls this path, sees this data")

- **The "told in person" tick is the manager's word only.** For a report with no login, nothing in the system tells the person. This is existing and counsel-checked in 066. The brief's people "with no phone, some who cannot read well" are exactly the people who rely on it. Not changed by this slice. Flagged for the "act for Ravi" slice (I5).
- **The security log may not be working on production.** The fix is in code (`access.py:29-65`, `security_logger`). Nobody has checked that a live `security.log` is no longer empty (memory `alv391`, 25 Nov). "A refused attempt is logged" is proven in code only.
- **"Nobody in your team has that name"** (the no-match text) is false for an HR caller whose Team View is capped at 50 (`team_capped`). It is a wording issue, not a leak. For the BA.
- **Whether `portal.js` keeps API replies anywhere else**, such as a service worker for the ESS portal: not checked. `hrms/frontend/public/sw.js` exists for the Frappe HR PWA; I did not read it.

## 9. What must exist for each control to be observable

On the test site, before anyone says "0 findings": one manager with at least two Active direct reports **with the same name** (one with a punch today, one without), one deep report, one leaver report, one person with no `reports_to`, one report in a company with grooming off, one report with no login, one mark already made today by HR, and one person at 3 marks. Without a punch today, `today()` lists nobody in `rows`, and SEC-1, SEC-4 and PRIV-3 cannot show anything (lesson 1, slice 028).

## 10. Residual risk

| Risk | Kind | Owner | Accepted on |
|---|---|---|---|
| The whole team's grooming state reaches the browser on each card open (same audience as today) | Intentional trade-off. Removed by DevOps OPS-D8 (`today` for one person) only if timing misses | Surbhi | **Not yet accepted.** Accepted in design ⚠3 as "two existing calls"; this sentence needs her yes at the strategy gate |
| No alert for mass marking by one manager | Acceptable simplification | Surbhi (Q3) | Open |
| Production security log not confirmed working | Temporary debt (ALV-391; removed by one read-only check of a live `security.log`) | Surbhi / DevOps | Open |

## Notes

- **The builder must not approve its own requirements.** I wrote these, so my 06 review of SEC-1 to SEC-5 should have a second reader, the technofunctional reviewer, for the same items.
- **Subtract pass.** Removed: a separate "no grooming on tiles" SEC item (folded into PRIV-2); a rate limit on marks (no stated obligation, and it is a rule change); a "show the employee id on same-name tiles" requirement (the tile already shows the job title, and SEC-3 and SEC-4 stop the wrong-person mark); a by-marker HR report (Q3, no build); a cache-header requirement as its own item (folded into PRIV-4 as one review read). The shared `.btn` wrap CSS and the Hindi wrapping touch no data, so they have no requirement here. The wrapped strings must still meet SEC-5.
