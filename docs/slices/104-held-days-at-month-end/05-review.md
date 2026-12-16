---
slice: 104-held-days-at-month-end
artifact: 05-review (senior techno-functional review, change-process step 5)
author: hrms-technofunctional-reviewer
date: 2026-12-12
read-from: worktree /Users/mac/hr-app/.claude/worktrees/slice-104, branch slice/104-held-days-month-end
head: 239fea23ed65e32d655f0181c733fc5ac519c74d
base: 28ccf62e106be101e0affe621b91528755d4318d (git merge-base with origin/dev, confirmed)
note: origin/dev in this worktree is c7458e3007654f942e9ea401a6f0ec3150dadc29, 12 commits past the base
---

# Slice 104 review: held days at month end

## Verdict

**BLOCK** — three acceptance criteria that are **in scope** are not built (AC-35, AC-48, and the
SEC-17 log line AC-3 and AC-4 ask for), and the branch now carries three tests that fail on
purpose. Nothing is wrong with the code's design; the block is a scope-and-record gap and it
clears either with two small builds or with Surbhi accepting the gaps in writing.

**What this verdict is not.** It is not a judgement on quality. The daily job, the four-state
banner and the test work are among the better pieces of engineering I have reviewed in this
repository, and I say where below. Two things I would still change before this reaches a client:
one new endpoint reads the whole site on an HR page load (F2), and the notice sheet the designer
drew is not on the screen at all (F3).

**I ran nothing.** A full `bench run-tests` is using `test_site` on `a104t-bench`, so by the
instruction in my brief I ran no bench command, no test and no container command. Everything
labelled **proven** below means *I read the code or ran a read-only command and saw the result* —
never *I watched a test pass*. The only commands I ran were `git`, `grep`, `python3 -m py_compile`
and `node --check`.

- `python3 -m py_compile` on all eight changed Python files, the patch and the four new test
  files: **clean** (proven, ran it).
- `node --check` on `portal.js` and the new DOM test: **clean** (proven, ran it).
- Every test count, statement count and timing in `03-implementation-notes.md` and
  `04-test-report.md`: **not checked by me.** I re-derived the one figure I could without the
  site (the DOM test registry count, F5) and it is wrong in the notes.

---

## 1. Findings, worst first

### F1 · Blocker · P1 — three in-scope criteria are unbuilt, and three tests are red by design

*Proven.*

| AC | What is missing | Evidence |
|---|---|---|
| AC-35 | HR's Held list row never says `No supervisor on the portal` | `grep -rn "No supervisor on the portal" alvoraa_portal/` returns **only** the test that asserts it (`tests/test_held_qa_104.py:201`). Nothing in `portal.js`. |
| AC-48 | HR's Approve message for a **draft** slip does not exist | `grep` for the sentence and for `still a draft` across `portal.js` and the Python modules: no match on the approve path. |
| AC-3, AC-4 | A refused cross-month check writes **no** `SEC-17` line | `attendance_correction._subject` throws at `:428-441` with no `access.log_refusal` on the colleague branch or the non-report branch. Only the HR-scope branch logs, through `_refuse_outside_scope` (`:375`). |

**Scenario for AC-35.** DTC has 44 outsourced staff and people with no `reports_to`.
1 January, HR opens the Held list to clear December. A helper with one held day has no supervisor
on the portal, so nobody is ever asked on their behalf. HR's close line counts their day silently
under `not sent` (`held_reminders.close_counts`, the `rest` bucket), and the row itself looks like
every other row. HR has no way to see which days nobody will chase, which is the exact job AC-35
exists to do. The day stays unpaid.

**Scenario for AC-3/AC-4.** An employee posts `held_months` with a colleague's id. The refusal is
correct — that part is proven by `test_held_qa_104.py:138-158`, which reads the bytes of the
security log file rather than trusting a mock. But the log gains nothing, so a run of probing is
invisible. This is the same shape as ALV-391, where every `security.log` was 0 bytes.

**Three tests in this branch fail on purpose** (proven by reading them):
`NoSupervisorMark...AC35`, and the two AC-3/AC-4 log-line tests, which assert exactly one
`SEC-17` line. They carry no `skip` and no `expectedFailure`. So a `bench run-tests --app
alvoraa_portal` on this branch **will be red**, and anyone reading "0 failures" from a run is
reading a run that did not reach `test_held_qa_104`.

**Smallest fix — pick one, and write it down either way.**
1. Build the two small pieces: one `drT("No supervisor on the portal")` on HR's row, one sentence
   on the draft-slip Approve path, and one `access.log_refusal("SEC-17", ...)` call on each of
   the two `_subject` branches (3 lines, and it fixes `month()` at the same time).
2. Or Surbhi accepts all three in writing and moves them to the next slice — in which case the
   three tests must be marked `expectedFailure` with the ticket number in the reason, so the
   suite goes green honestly instead of quietly.

---

### F2 · Major · P2 — the HR close line is the one new call that reads the whole site, and no analysis or test covers it

*Proven by reading; not timed.*

`attendance_correction.held_close` (`:552-570`) reads **every Active employee in the caller's
scope** into Python, then `held_reminders.close_counts` (`:373-405`) walks them in chunks of 200
and, for each chunk, runs the full `fixable_days` machinery — Attendance, Employee, Attendance
Request, Leave Application, holidays, **and every Employee Checkin in the 92-day window for those
200 people**.

**Scenario.** HR at DTC (reported 495 staff) taps the **Held** chip on the Attendance page.
`trCloseLine` (`portal.js:19696`) fires `held_close` synchronously. Three chunks × about eight
statements, plus three punch reads covering 92 days for 200 people each. On DTC's punch volume
that is on the order of 10⁵ rows pulled into Python for one summary line of five numbers. For a
System Manager or CXO, `permitted_companies` returns every company (`hrms/.../access.py:249`), so
the loop runs once per company over the whole site.

This breaks two written budgets (`.claude/context/nfr-budget.md`):
- *"Queries per request: the gate is that the count is the SAME for twenty people as for a
  thousand."* Here it grows with `ceil(people / 200)`.
- *"A scope inside a query — a join or a subquery, never a list of ids read into Python and
  shipped back as `IN (...)`."* This is that list, 200 at a time.

And nothing covers it: `00-impact-analysis.md` never mentions `held_close` or `close_counts` in
its performance row (line 285 covers the check, Home, `held_days` and the job only), and
`grep held_close` across the tests finds three functional uses and **no** statement-count or
timing test.

**Smallest fix, cheapest first.**
1. **Delete the close line from this slice.** The impact analysis's own D-6 says *"Build the HR
   close line last, or leave it out"*, it is not in the FINAL SCOPE table, and S-3 says its drawn
   screen is wrong and must be redrawn as prototype-v2 — which never happened. Deleting it costs
   nothing anyone has promised and removes the only site-wide synchronous scan in the slice.
2. If it stays: count with aggregate SQL over `tabAttendance` joined to the scope instead of
   rebuilding fixability per person, and add the statement-count test the rest of the slice has.

---

### F3 · Major · P2 — the notice sheet the designer drew is not on the screen; its text is written, served, and dropped

*Proven.* `01b-ux-design.md` §4.3, §4.4 and §5.1 each draw a sheet with a second, explaining
paragraph, and AC-25 and AC-43 quote the words. In the build:

- The employee's sheet text is written to `Notification Log.description`
  (`held_reminders.sentences` second return value, stored at `_insert`), and `notices_feed` now
  selects `description` and returns it as a new `body` key (`notices.py:103, 170`).
- **No client reads it.** `grep` for `n.body` / `item.body` across `alvoraa_portal`, `mobile` and
  `hrms` finds only unrelated request bodies. `ntOpenOne` (`portal.js:19445`) renders
  `esc(n.text)` — the one-line subject — and nothing else.
- The supervisor's sheet paragraph is **not written at all**: `_supervisor_rows` calls
  `_put(..., line, "", ...)` (`held_reminders.py:347`), so `description` is empty.

**Scenario.** A DTC helper taps the pinned row. She reads "3 days not paid yet: 4, 7 and 9 Nov.
Add the missing time by 3 Dec." and sees **Close** and **Open it**. The sentence that tells her
*why* — "The machine has one scan for these days… choose *Machine not working* when you send the
time" — exists in the database and in the JSON on her phone, and is never drawn. For the D3
notice the same is true of "Mohan added 6:10 PM for 4 Nov", which is the part counsel's condition
is about; the glance row does tell her a time was added, so I do **not** read this as a
compliance failure, only as the design not being delivered.

**Smallest fix.** Two lines in `ntOpenOne`: when `n.body` exists, draw it under `n.text`, escaped.
Then write the supervisor's paragraph in `_supervisor_rows`. **Or**, if the sheet is deliberately
out, delete the `description` select, the `body` key and the second return value of `sentences` —
do not ship a payload nothing reads.

---

### F4 · Major · P2 — the three measurements the impact analysis made a condition of "done" were never taken

*Proven from the documents.* `00-impact-analysis.md:285` says: *"Measures before I call it done:
M1 (check, 20 calls, p50/p95, bar 500 ms), M3 (whole job, bar 60 s), M4 (Slow-3G panel and Home,
budget 2.5 s). If M4 slips, the check moves behind the first paint."* `07-devops-inputs.md`
OPS-35 repeats the 500 ms bar "on a DTC copy".

`03-implementation-notes.md` §4 and §6 say, in the engineer's own words, "**Not timed**" for the
job and "the heaviest call was **not timed**". So zero of three were taken, and the slice adds one
request to the first paint of the Attendance panel — the budget M4 was written to protect.

This is not a demand for a lab. M1 is twenty calls on the engineer's own bench; M3 is one job run
with a clock around it. **Not checked by me** — I could not run them under the constraint in my
brief.

---

### F5 · Major · P2 — the rebase onto today's `origin/dev` collides on two counters that fail quietly

*Proven, read-only `git`.* `origin/dev` is `c7458e300`, 12 commits past this branch's base, all
slice 175 / ALV-649 work (nothing of this slice's authors). Three files are edited on both sides:
`portal.js`, `tests/test_notices_076.py`, `scripts/run_dom_tests.js`.

Two of the three are counters, and a careless conflict resolution loses a gate without failing:

| File | On dev | On this branch | After rebase it must be |
|---|---|---|---|
| `run_dom_tests.js` | `EXPECTED_BROWSER_TESTS = 57` (adds `portal_loan_reminders_175_test.js`) | `= 57` (adds `portal_held_months_104_test.js`) | **58**, with both files in `RUN` |
| `test_notices_076.py` | `len(inbox_api.ROW_KEYS) == 9` | `== 8`, plus `"Attendance"` added to the kinds set | **both**: 9 **and** the kinds set with `"Attendance"` |

The two edits are inside the same few lines of `TestTheTrueUnreadCount`, so git will raise it —
but the resolution is where the risk is. Also: `03-implementation-notes.md` records the DOM count
change as "55 to 56"; the diff shows **56 to 57**. Small, but it is the kind of number people
quote later.

---

### F6 · Minor · P3 — the hostile-input test can pass without the hostile input ever being filed

*Proven.* `test_held_reminders_104.py:413` sends one row whose reason is
`<img src=x onerror=alert(1)>`, then asserts no row's subject or description contains `<img`.
But `held_team.send_held` **never raises for a bad row** — it returns `{"ok": False, "sentence":
...}` (`held_team.py:186-225`). So if the row is refused for any reason, nothing is filed, no D3
notice is written, and the loop iterates over the plain reminder row from `run_company`, which
cannot contain `<img` whatever the code does. Green, and it proved nothing about the path it
names. SEC-8's control itself looks sound by construction (every sentence is a fixed template with
server-formatted dates), so this is a proof gap, not a hole — but it is two lines to close:
assert `answer["sent"] == 1` and that the `Your supervisor added%` row exists before scanning it.

(The test engineer reached the same conclusion independently in `04-test-report.md` §0 item 2. I
checked it against the source rather than repeating it.)

---

### F7 · Minor · P3 — a switched-off company still reads its whole Employee table every morning

*Proven.* `held_reminders.run_company` (`:286-298`) reads `_settings`, then **unconditionally**
reads every Employee of the company with a `user_id`, and only then tests `if not on`. AC-29 and
OPS-28 both say an off company costs *"one read per company and a return: no other query, no
write"*. It costs one settings read, one full Employee read and one DELETE, every day.

The test cannot catch it: `test_held_qa_104.py:300` forbids `tabAttendance`, `tabAttendance
Request`, `tabEmployee Checkin`, `tabLeave Application`, `tabHoliday` and `tabSalary Slip` in the
captured SQL — **`tabEmployee` is not on that list**.

This is also where the known AC-29 / AC-40 point lives: the DELETE runs daily rather than once.
One statement a day per off company is cheap, so my advice is to correct the two documents to say
what the code does, and add `tabEmployee` to the forbidden list after moving the read below the
switch. Do not build a "already cleaned" flag for this.

---

### F8 · Minor · P3 — the banner counts days the person cannot act on; the reminder does not

*Proven.* `held_months` counts **every** submitted Held day (`attendance_correction.py:544`) with
no fixability rule and no date floor. `fixable_days` excludes four categories (paired scans, a
request already waiting, approved leave, holiday) and starts from `alvoraa_reminders_from`. AC-1
asked for `can_fix` beside `unpaid`; `03-implementation-notes.md` §2 says it was *"dropped by
decision"* and names nobody. SEC-3 in `01c` also declares it as a key.

**Scenario.** A DTC helper's 4 November day is already waiting with HR. Her notice correctly says
nothing. Her Attendance banner says, every day, amber: "1 day from November is still not paid",
with a **Show** button that opens November, where she can do nothing. Two surfaces, one day, two
different stories, and no "waiting with HR" wording anywhere.

Dropping data is the right instinct and it is privacy-cheaper, so I am not asking for `can_fix`
back. I am asking for the decision to be recorded, and for someone to decide whether the banner
should say "waiting with HR" for those days. **Ranked P3 provisionally**; if Surbhi's intent was
that the banner only ever names days the person can still act on, it is P2.

---

### F9 · Minor · P3 — the earlier-month sentence names every month, with no cap

*Proven.* `acEarlierText` (`portal.js:6626`) joins **all** earlier held months. The design drew
one or two; the prototype's state B and C each show one. With the spec's reported DTC backlog
(456 held days, stakeholder figure, I did not read production) the first sentence a person sees
on day one could name four or five months on a phone, which is exactly the "screen that suddenly
shows a debt looks like an accusation" risk `01b` §3 warns about. A cap of two months plus
"and earlier" would match the drawn design and the notice's own `and N more` pattern.

---

### F10 · Minor · P3 — holidays are resolved as of today, not as of each day

*Proven.* `held_reminders._holidays` (`:173-188`) takes the latest Holiday List Assignment with
`from_date <= today` and applies that one list across the whole 92-day window. The per-person
function it mirrors, `held_day._holidays`, calls `get_holiday_list_for_employee`, which resolves
`as_on` for the day asked about (`hrms/utils/holiday_list.py:100-137`).

**Scenario.** Ambala moved to a Monday weekly off on a dated assignment from 9 November (recorded
in project memory). Days before 9 November are now judged against the new list. A held day on an
old Monday is then treated as a holiday and dropped from the reminder (or the reverse at another
tenant). The parity test (`test_held_reminders_104.py:170`) compares the two functions on **one
day**, so it cannot see this. Low likelihood, easy to document; the fix is to key the holiday
lookup by the day's own date.

---

### F11 · Minor · P3 — AC-38's "0 is refused" is not met, and the test that replaced the old cap pin asserts something weaker

*Proven and already admitted by the engineer.* `_check_slice_104_fields` (`held_day.py:220-230`)
guards `if cap and not 1 <= cap <= 50`, so a typed `0` passes the form and reads as 20 on the
server. An Int field cannot tell 0 from empty, so I accept the behaviour — but AC-38 says 0 is
refused, so **the AC or the code must move**, and the help text should say "leave empty for 20".

Separately: `test_bulk_fix_096.test_the_send_cap_is_the_company_setting_and_the_page_stays_50`
asserts `held_day.bulk_cap("No Such Company") == 20` — that is the **exception fallback** for a
company that does not exist, not the Company field's default. The notes say it "asserts the
company default is 20". It does not. One line: read the field default from `held_day.FIELDS`.

---

### F12 · Minor · P3 — one rule, three copies

*Proven.* `("Declined", "Withdrawn")` is `attendance_correction.DONE_STATES` (`:1445`) and is used
by `held_team._open_filters`. `held_reminders` hardcodes the pair as a literal in three places
(`:144`, `:230`, `:391`). They agree today. The project's own rule is one definition per rule, and
the slice's parity with `held_team` depends on it. Move the tuple to `held_day` (which both
import) and use it.

---

### F13 · Minor · P3 — the bell never returns to zero for a day nobody fixes (a question, not a defect)

*Proven mechanism, consequence unmeasured.* `_put` (`:259-277`) renews the row with `read = 0`
whenever the sentence changed **or** `creation` is not today — so every morning, for ever, while
the day is open. `03-implementation-notes.md` §7 accepts unbounded growth deliberately.

**Scenario.** Project memory records three Noida people who never scan out: 98 of 122 branch held
days. Their days are "fixable" in the code's sense (they can send a time) but in practice sit for
weeks. Their notification badge shows at least 1 every day, and "mark all seen" is undone by
07:00 the next morning. For those people the badge stops carrying information.

I would not build a suppression rule in this slice. **The question for Surbhi:** after how many
days should a renewal stop, or is a permanent row the point? Whichever she says, write it down.

---

### Nits (P4) — no action needed unless convenient

- `payroll_month.py:208` now reads "…is paid by hand **today**." The word "today" means "as things
  stand today" and reads as "paid today". "…is paid by hand, because nothing adds it to a later
  slip" would be plainer. The test asserts only `paid by hand`, so rewording is free.
- The prototype gives the first-sight line `role="note"`; the build gives it none
  (`portal.js:6652`).
- `notices._unread_own_alerts` and `notices._unread_advance_notices` now overlap; the second is
  still used for the unread total. One of them can go.
- The implementation notes' "19 mutations" list and the DOM count "55 to 56" are both off by a
  little (see F5).

---

## 2. Acceptance criteria

In-scope ACs only. The arrear block (AC-52 to AC-66) and AC-41 / AC-51 are out of scope per the
spec's §7 table and are not judged. **"Proven" means I read the code and the test and the test
checks what the row says — not that I watched it run.**

| AC | Verdict | Evidence |
|---|---|---|
| AC-1 counts per month, oldest named | **Partial** | `held_months` returns `{year, month, unpaid}` + `oldest`; `can_fix` dropped, decision-maker unrecorded (F8). Test `test_held_months_104.py:30`. |
| AC-2 declared key tuple, no sensitive value | Met | `HELD_MONTHS_KEYS`; `test_held_months_104.py:43` asserts the tuple and that the day string is absent. |
| AC-3 colleague refused **+ one SEC-17 line** | **Not met** (refusal met, log not) | F1. Test exists and is red by design. |
| AC-4 non-report refused **+ one SEC-17 line** | **Not met** (as above) | F1. |
| AC-5 HR with no scope refused and logged; scoped HR answered | Met | `_refuse_outside_scope` logs; `test_held_qa_104.py:121,129` read the log file's bytes. |
| AC-6 Guest / GET / leaver refused over real HTTP | Met | `test_held_qa_104.py:417` drives a real `Client` with login, CSRF and a 403 for a leaver. |
| AC-7 a failed read errors, never answers 0 | Met | `held_months` raises; `test_held_months_104.py:87`; DOM draws grey. |
| AC-8 state A is the only tick | Met | `acHeldInner` green branch is last; DOM test asserts the exact sentence and `.ok`. |
| AC-9 states B and C | Met | Strings match the prototype word for word (I diffed them by hand). |
| AC-10 state D, skeleton, non-self wording | Met | `.ac-banner.grey` + **Try again**; skeleton branch before it. |
| AC-11 one call on open, none on arrows, one after a fix | Met | `keepHeld` in `acNav` / `acJump`; DOM test counts the calls. |
| AC-12 same cost for 1 and 6 months, no `ignore_permissions`, no `get_all` on Attendance | **Partial** | `get_list` used, cost equal for 1 and 3 (`test_held_months_104.py:75`). The repo-wide `ignore_permissions` count was not run (engineer's own note). |
| AC-13 first-sight line, once per device, self only | Met | DOM test, including "no server call". |
| AC-14 registered in `NOTICE_DOCTYPES` / `OWN_COPY` / `unread_total` | Met | `notices.py:52-56, 143`; `test_notices_076.py:279`. |
| AC-15 delivered through `notices_feed`, with a negative control | Met | `test_held_reminders_104.py:96` and `:109` (the Desk row of the same doctype stays out). |
| AC-16 the supervisor reads their own row | Met | `test_held_qa_104.py:175`, with HR and the employee as negative controls. |
| AC-17 `notices_feed` ceiling | Met by reading; **figure not re-measured by me** | Engineer and coordinator both measured 12 of 14 on each ref. |
| AC-18 announcement pinned above the held row | Met | `notices.py:134` sort key; `test_held_reminders_104.py:236`. |
| AC-19 the four sentence shapes | Met | `test_held_reminders_104.py:27` asserts all four verbatim. |
| AC-20 "supervisor has been asked", only when reachable | Met | `run_company:318-321`; tests `:347`, `:366`. |
| AC-21 renewed unread each morning, dated today | **Partial** | `creation` is re-read (`:126`); `modified` is never asserted, and the "bell shows 1" clause has no test. |
| AC-22 one row, writes only on change | **Partial** | A second run is proven to write nothing; the "30 daily runs" clause is not tested. |
| AC-23 nobody is reminded of a day they cannot fix | **Partial** | (a) paired, (b) waiting, (c) leave, (d) holiday proven; (f) has no definition in the spec. Holiday rule has F10. |
| AC-24 glance rule, hostile input | **Partial** | No name in the subject is proven; the hostile-input half is hollow (F6). |
| AC-25 banned words, and the opened sheet's words | **Partial** | Banned-word test is real (`:44`). **The sheet is never drawn** (F3). |
| AC-26 leaver / leave / switch-off deletes the row | Met | `:164`, `:176`. |
| AC-27 the fix removes the row in the same request, failure logged | Met | `:208`, `:215`; `refresh_after_filing` swallows and logs by request name. |
| AC-28 no email, with a positive control | Met | `test_held_qa_104.py:211` sends a real mail first and **voids itself** if the queue did not rise. This is the right shape. |
| AC-29 switch first | **Partial** | The switch is re-read per chunk and chunk 2 is proven silent. "No statement beyond the company list" is false: the Employee read happens first (F7). |
| AC-30 safe to repeat and to kill | Met | `test_held_qa_104.py:260` kills chunk 2 and compares end states; per-person savepoint proven at `:190`. |
| AC-31 exactly one cron line | **Partial** | `hooks.py:860` and `test_held_reminders_104.py:252`. The System Settings time zone was **not read**, so "07:00 India time" is unproven. |
| AC-32 "Open it" opens the oldest held month | Met | DOM test boots `?held=me` and asserts the first `month` call is the oldest. |
| AC-33 hand-over as a date sum | Met | `:51` covers day 8, day 3 (same month), December→January and empty. |
| AC-34 supervisor sentence, counts only, renewed | Met | `:335`; no name asserted. |
| AC-35 "No supervisor on the portal" | **Not met** | F1. |
| AC-36 the strip above the held list | **Partial** | The server line is built and tested (`:381`). Its drawn screen was never redrawn (S-3 asked for prototype-v2), so I cannot check parity. |
| AC-37 the cap read server-side in both sends | Met | `held_team.py:170, 407`; `:271`, `:280` including 0, 51 and −3. |
| AC-38 the four fields, refusals by field, range and value | **Partial** | Refusals proven (`:290`); typed 0 is not refused (F11). |
| AC-39 reminder switch default and survival across a re-migrate | Met | `test_held_qa_104.py:346` runs the patch twice and `after_migrate` after it. |
| AC-40 untick deletes rows once, then silence | **Partial** | Silence after the delete is proven; the delete repeats daily (F7). |
| AC-42 start date 1 Dec 2026, nothing before it | Met | `test_held_qa_104.py:321` with on/before/both people and a data-derived count. |
| AC-43 D3 row in the same request, no name on the row | **Partial** | Row proven (`:387`). The sheet with the name is never drawn (F3). |
| AC-44 a failed D3 write never blocks the filing; the job repairs it | Met | `:401` — filed, missing, repaired, and repaired only once. |
| AC-45 approved supervisor time on the register notice / payslip | **Not built, open decision D-4** | No code, no test. Counsel's 21 Nov condition. Owner: Surbhi + counsel. |
| AC-46 HR's close line | **Built, unapproved, uncovered** | Line and buckets proven (`:420`). D-6 left it optional; no drawn screen; no cost test (F2). |
| AC-47 counts only, caller's scope | Met | `test_held_qa_104.py:106, 114` including the no-scope HR control. |
| AC-48 Approve message, draft slip | **Not met** | F1. |
| AC-49 the non-arrear half | **Not met** | Depends on AC-35. |
| AC-50 the slip comment is true and server-chosen | Met (as 4-lite) | `payroll_slip._held_note`; `test_payroll_month.py:77` fails if the old Arrear sentence returns. |
| AC-67 unchanged behaviour | Met by reading | No edit to `punch_fix.refuse_slip_while_unconfirmed`; `MAX_ROWS` still 50. |
| AC-68 no new delete/purge path | Met by reading | Nothing in the diff deletes Attendance, Attendance Request or Additional Salary. |
| AC-69 `_()` / `drT`, glyph plus words, 44 px | **Partial** | Server strings go through `_()`; `.ac-show,.ac-again{min-height:44px}`. Focus return and Escape on the new banner are untested. |
| AC-70 release gate on a DTC copy | **Not done** | Engineer's own note. DevOps owns it (`07` §5). |
| AC-71 the daily log counts | **Partial** | One log line with six counts and no personal data (`:335`). No test asserts it; `health.collect_scheduled` untouched. |

---

## 3. Non-functional budget, and the seven dimensions

| Budget (`nfr-budget.md`) | Claim | My finding |
|---|---|---|
| Whitelisted call p95 ≤ 500 ms | OPS-35, "under 500 ms on a DTC copy" | **Unproven.** Nothing timed (F4). `held_close` is the one I would expect to breach it (F2). |
| Employee surface ≤ 2.5 s, skeleton in 300 ms | M4 in the impact analysis | **Unproven.** Skeleton exists in code (`.ac-banner.skel`); no timing. |
| Queries per request bounded, same for 20 people as for 1,000 | "statements follow holiday lists, not people" | **True for the reminder job and the check. False for `held_close`** (F2). |
| Scope stays in the database | — | **Breached in `held_close` / `close_counts`**: ids read into Python, shipped back as `IN (...)`, 200 at a time (F2). |
| `ignore_permissions` only goes down | +1, declared | Met and declared honestly: one use, one `CEILINGS` row (`test_portal_security_010.py:783`). The repo-wide total was not re-counted. |

| Dimension | Impact analysis said | I find |
|---|---|---|
| Performance | "slightly degrades" | **Degrades more than claimed**, in one place the analysis never named: `held_close` (F2). The rest matches — the check is one extra ~1 KB call, the feed adds no statement, `mark_all_seen` costs one more and the ceiling was moved on purpose. |
| Security | "neutral, one declared +1" | **Agree, with one gap**: the +1 is declared and pinned; cap, scope and payroll day are all server-side. But two refusal paths write no SEC-17 line (F1). |
| Reliability | "improves" | **Agree, and this is the strongest part.** Savepoint per person, switch re-read per chunk, `deduplicate` job id, timeout 900, a failed notice never undoes a filing, a repair pass the next morning, a failed check paints grey not green. |
| Scalability | "neutral" | **Agree for the job** (chunked, background, one per company). **Not neutral for `held_close`.** At 10,000 employees the job is 50 chunks each reading 92 days of punches for 200 people — untimed against the 900 s timeout. |
| Maintainability | "mixed" | **Agree.** One cap instead of three literals and two false sentences gone, against a second definition of "can this day be fixed" (answered with a parity test) and three copies of `DONE_STATES` (F12). |
| Data integrity | "neutral" | **Agree.** Nothing writes money; the rows are a recomputed view; `creation` is hand-written and read back; the start date is server-owned and a save cannot move it (`test_held_reminders_104.py:300`). |
| Compliance / privacy | "improves, two open items" | **Agree.** Dates only on every glance row, no email (with a positive control), no reminder history, no purge path. Open: PRIV-5 / AC-45 (counsel), and the shared-handset reading risk. The one dead payload key carries a supervisor's name to a phone that never draws it (F3) — not a leak, but delete it or draw it. |

---

## 4. Compliance verification

| Obligation (`01c`) | Mechanism in the diff | Test that proves it | Verdict |
|---|---|---|---|
| SEC-1 subject resolved by `_subject`, refusal logged | `held_months` calls `_subject` first | `test_held_qa_104.py:121-158` (reads the log file) | **Partial** — refusals right, two of four paths log nothing (F1) |
| SEC-2 POST only, no Guest, no shared cache | `@frappe.whitelist(methods=["POST"])` | `test_held_months_104.py:71`; HTTP test asserts `Cache-Control` | Discharged |
| SEC-3 declared key tuple | `HELD_MONTHS_KEYS` | `test_held_months_104.py:43` | **Partial** — `can_fix` dropped without a recorded decision (F8) |
| SEC-4 no unscoped reader, no `held_dates` | `get_list` after `_subject`; no `held_dates` call | key-set and cost tests | Discharged by reading |
| SEC-5 cap server-side in both sends | `held_day.bulk_cap` in `send_held` and `send_bulk` | `test_held_reminders_104.py:271-298` | Discharged |
| SEC-6 switch read first; no write for a non-Active person | `_settings` then `fixable_days` (Active + `user_id`) | `test_held_qa_104.py:285-318` | **Partial** — switch is not literally first (F7) |
| SEC-7 no email | `type = "Alert"`, no `sendmail` in the module | `test_held_qa_104.py:211` with a void-check positive control | Discharged |
| SEC-8 no free text in a subject | Fixed templates, server-formatted dates | `test_held_reminders_104.py:413` | **Partial** — the proof is hollow (F6); the mechanism looks sound |
| PRIV-1 glance rule | Templates with dates only | `:256`, `:343`, `:413` | Discharged for names and markup |
| PRIV-2 first-sight line, device-only | `localStorage`, no server write | DOM test asserts zero calls | Discharged |
| PRIV-3 counts only to supervisor and HR | `supervisor_line`, `close_counts` | `:335`, `:420`, `test_held_qa_104.py:175` | Discharged |
| PRIV-4 employee told in the same request, failure never blocks | `raise_for_report` tail + `_repair_told` | `:387`, `:401` | Discharged |
| PRIV-5 approved supervisor time visible on the register notice / payslip | **nothing** | none | **Not discharged** — open decision D-4, counsel's 21 Nov condition. This is the one compliance item I would put in front of Surbhi with the release question. |
| PRIV-6 no reminder history, five-year records untouched | One renewed row; no new DocType; no delete path | by reading | Discharged by reading |
| PRIV-7 log carries counts only | One `log.info`, company + six counts | none | **Partial** — mechanism right, no test |
| PRIV-8 nobody reminded of a day they cannot fix | four exclusions in `fixable_days` | `:146`, `:155`, `:164`, `:170` | **Partial** — category (f) undefined; holiday rule has F10 |

The spec does carry a compliance sub-analysis (§13), so this axis is reviewable. Nothing in the
diff writes money, and that is worth saying plainly: the whole payroll-correctness risk left this
slice with the arrear.

---

## 5. Does the built screen match the approved prototype?

| Screen | Verdict |
|---|---|
| Banner states A, B, C, D | **Matches, word for word.** I compared `prototype-v1/index.html:93-123` against `acHeldInner` by hand, including the `small` second line, the amber/green/grey classes, the tick in state A only, and the `Show the 3 held days in November` aria-label. |
| First-sight line | Matches, minus `role="note"` (nit). |
| Opened notice sheet (§4.3, §4.4, §5.1) | **Does not match — the second paragraph is not drawn at all** (F3). |
| Supervisor strip above the held list | **No approved drawing.** S-3 in the impact analysis said the prototype is wrong and must be redrawn as prototype-v2; the folder holds only prototype-v1. |
| HR close line | **No approved drawing**, same reason, and S-3 says the drawn version is not derivable from the data (F2). |

So two of the five surfaces that shipped have no drawing anyone approved. That is a process gap
to close before the next slice, not a code fault.

---

## 6. What to delete

1. **The HR close line: `held_close`, `close_counts` and `trCloseLine`.** Not in the FINAL SCOPE
   table; D-6 said "build it last, or leave it out"; no approved drawing; the only site-wide
   synchronous scan in the slice; no cost test. Deleting it removes about 120 lines and the whole
   of F2. If Surbhi wants it, it comes back as its own small slice with a drawing and a query that
   counts in the database.
2. **The `description` select and the `body` key in `notices_feed`, and the second return value of
   `sentences`** — *unless* the sheet in F3 is built in the same change. Today they are a payload
   nothing reads.
3. **One of `_unread_own_alerts` / `_unread_advance_notices`** (the first is a superset).

I checked the rest of the diff for things to cut and found none worth naming: no new DocType, no
new app, no feature flag, no compatibility shim, no abstraction layer, four Custom Fields on
Company where the ladder says they belong, and one cron line reusing the existing dict. The
engineer's own subtract pass deleted `BULK_MAX_ROWS` and declined four tempting extras. That is
the right instinct and it shows.

---

## 7. What was done well

- **The false-green rule has exactly one enforcement point.** `acHeldInner` reaches the tick only
  after the "off", "loading" and "error" branches have each returned, and a late answer for
  another subject is dropped by identity (`acState.held === h`). One place to read, one place to
  break — and the DOM test breaks it.
- **The per-person savepoint.** The engineer found that a rollback inside the chunk loop undid
  everybody else in the chunk, and fixed it with `frappe.db.savepoint` per person. That is the
  difference between "one person's bad data" and "450 people got no reminder".
- **The statement-ceiling work on 12 Dec.** A claim in the notes ("folded in to stay at 5") was
  measured, found false, isolated in a two-arm test (5 without a held row, 6 with), the bound was
  moved **on a recorded decision**, and the old seed was fixed because it could never reach the
  number it asserted. That is the project's rule about ceilings, followed exactly.
- **`_wipe()` in `test_grooming_066.py` gaining `notices.HELD`.** A leftover row was inflating
  four unrelated tests in another module. Fixing the shared wipe rather than the four tests is the
  right call, and the note that slice 095's `ADVANCE` is still missing from it is a gift to
  whoever meets it next.
- **The AC-28 positive control that voids itself.** "If a real `frappe.sendmail` did not raise the
  queue count, this test proves nothing" is the shape every "nothing happened" test should have.
- **Reuse over invention.** The D3 notice reuses the existing `?grooming=YYYY-MM-DD` route and the
  existing notice sheet; the supervisor's link reuses ALV-637's `?held=team`; no new route, no new
  doctype, no new overlay.
- **4-lite.** Deleting two sentences that promised an Arrear no code delivers is the smallest
  possible fix to ALV-650's honesty problem, it is pinned by a test that fails if the old wording
  returns, and it shipped instead of the arrear. Good judgement about what to leave out.
- **The gaps are written down, including the awkward ones** — the uncounted `ignore_permissions`
  total, the untimed job, the time zone not read, the test that over-claims. A review is much
  cheaper when the engineer has already told the truth.

---

## 8. Open questions

**Must know — these change the verdict.**

1. **AC-35, AC-48 and the SEC-17 log lines: build, or accept in writing?** My reading is that all
   three are in scope (they sit outside the arrear table). If Surbhi accepts them for a later
   slice, F1 drops to P2 and the verdict becomes SHIP WITH FIXES; the three red tests must then be
   marked `expectedFailure` with a ticket, so the suite is honestly green. Ranked P1 meanwhile.
2. **Does the HR close line stay?** D-6 left it optional and it was built anyway, with no approved
   drawing and the heaviest query in the slice. One word from Surbhi — "keep" or "drop" — settles
   F2. Ranked P2 meanwhile.
3. **AC-45 / PRIV-5 — counsel's 21 Nov condition.** An HR-approved, supervisor-filed time must
   reach the employee's register notice or payslip. Nothing in this slice does that, and the
   decision (D-4) is open. The bell notice is the only disclosure that exists. Owner: Surbhi and
   counsel.

**Should know.**

4. Should the banner say "waiting with HR" for days the person cannot act on (F8), and who dropped
   `can_fix`?
5. After how many mornings should a reminder stop renewing itself unread (F13)?
6. Is 07:00 the site's local 07:00? Nobody has read `System Settings.time_zone` on dev or
   production (OPS-25).

---

## 9. Confidence

**What I proved:** every file in the diff read in full; `_subject`, `_scope_conditions`,
`permitted_companies`, `permitted_branches`, `held_day._holidays`, `held_day._day_logs`,
`held_team._open_filters`, `payroll_rules_apply.shift_day` and `hrms/utils/holiday_list.py` read
to settle parity questions rather than guessing; all five new test files read line by line;
the prototype compared against the built strings by hand; the incoming `origin/dev` commits and
their file overlap derived with `git`; `py_compile` and `node --check` run clean.

**What I could not check, and what it would take.**

- **Every test result.** I ran no test, by instruction. All of §2 is "the test exists and checks
  what it says", never "it passed". To close this: read the full `a104t-bench` run when it lands,
  and expect at least the three red-by-design tests.
- **Every timing and every statement count** (F4). Needs a bench I am allowed to use.
- **Production and dev data** — the 456 held days, the December figures, DTC's stored field
  values, the System Settings time zone. I read none of them; every such number here is a
  stakeholder statement carried from the spec, labelled as one.
- **The parity of the batched holiday rule across a dated assignment change** (F10). Needs a
  seeded two-list run.

**Subtract pass on this review.** I cut four candidate findings after checking them, and say so
because each is a trap the next reviewer will meet:
`held_months` could *not* return a false "all clear" from a permission-empty read, because
`month()` reads Attendance through the same `frappe.get_list` and would be empty too;
the `shift_day` dictionary key is a string on both sides, so the pairing rule does match the
screen's; the batched holiday fallback does mirror `get_holiday_list_for_employee`'s
employee-then-company order; and `held_close`'s site-wide read for a non-HR submit holder follows
the **existing** `_scope_conditions() or []` shape at `attendance_correction.py:478`, which
already hands that caller names, so it is not a new widening. I also dropped a style section
entirely: the repo has formatters, and that is their job.
