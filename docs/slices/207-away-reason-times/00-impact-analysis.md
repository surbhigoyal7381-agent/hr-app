# Slice 207 (ALV-789) - On Duty, Work From Home, Field Work, Training: enter in and out times

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-789-away-reason-times`, branch `slice/alv-789-away-reason-times`, built on origin/dev 469c9f97 (contains ALV-770 cacd4413, proven with `git merge-base --is-ancestor`). Study only: no product code written, nothing pushed, no bench used. Risk tier: **1** (it changes who can write a day's hours, and so pay). All paths are under `alvoraa_portal/alvoraa_portal/` unless stated. Line numbers are from 469c9f97.

Labels: **proven** = I read the code this session. **inferred** = follows from code I read, not run. **not checked** = I did not look.

Slice number: 205 and 206 are taken (`205-leaver-hr-access`, `206-company-scope-gaps`, on origin/dev and in the work board). 207 was free in origin/dev, in the shared checkout and on the work board (proven by listing all three).

## The requirement, and my reading of it (owner confirms at the gate)

Owner, 24 Dec: "we need to allow people to enter timing in all these cases as well. even manager does it on their behalf it would work same as currently absence regularization does."

Reading: a request with reason On Duty, Work From Home, Field Work or Training can carry an in time and an out time, like the missed-punch request of ALV-770. The person, or a manager for a direct report, types them. When HR approves, the two times are written as real punches, so the day is Present with hours and leaves the Held list.

## 1. How it works today (proven by reading code)

### 1.1 The one fact that explains everything
`is_punch_fix(doc)` is true when a request carries a time or a set-aside punch (`punch_fix.py:225`). Everything special - one day only, HR-only decision from the review card, the "If approved" preview, real punches written on approval, the Confirm / Not right answer - hangs on that one test. It never reads the **reason** (proven: the only code that sets "Forgot to Punch In/Out" is `send` :853, `_replacement` :1778 and `_held_request_fields` `attendance_correction.py:1451`; nothing downstream reads those two reasons). So a request with reason On Duty **and** two times is already treated as a punch fix by the server. What is missing is a door that lets a person file that combination.

### 1.2 What approval of each of the four reasons does now (no times)
Stock HRMS `on_submit` marks the day (`hrms/hrms/hr/doctype/attendance_request/attendance_request.py:154-221`): Work From Home gives status "Work From Home", every other reason gives "Present"; a half day request gives "Half Day". It only changes the status. It writes no punch, no in time, no hours. Our `punch_fix.apply` does nothing for it (not a punch fix, :1798).

| Day | What approval does today (no times) | Label |
|---|---|---|
| (a) no-scan, marked Absent | Status becomes Present (or Work From Home). Hours stay 0, no punches. For a company with a pay rule set, `payroll_rules.evaluate_day` sees no punches and not "Absent", so the pay report shows the day **Held** (ALV-770 analysis, `payroll_rules.py:907-915`, `payroll_rules_apply.py:912`) | code proven; the Held outcome was inferred in ALV-770 and I did not rerun it |
| (b) one scan (Held, odd count) | Status becomes Present/WFH. Still one punch, so the engine holds it again (ALV-351 odd-punch rule). Approval does not fix pay | inferred |
| (c) normal day, scans in order | Present stays Present. A Work From Home request only relabels it. Nothing to fix | proven |
| (d) not marked yet | Stock creates a new Attendance row, Present/WFH, no times | proven (:205-221) |
| (e) a day off | Stock skips it with a message unless "include holidays" is ticked | proven (:223-232) |

Doors, today:
- **Employee form** ("Something wrong? Tell HR", `acSubmit`, `portal.js:8203`): sends reason, explanation, optional file to `raise_correction`. No time box. On a no-scan Absent day the reason list is trimmed to the four away reasons (`portal.js:7222`, ALV-770). Approval by HR or the manager (manager first, two working days, slice 045; levels, slice 177 - not re-read).
- **Manager for a report**: same form with `other` set, goes to `raise_for_report` (`attendance_correction.py:2958`). Direct reports only. Stamps `alvoraa_raised_by_manager`. A one-day plain status fix skips the employee Confirm (`punch_fix.py:731-736`). HR decides; the raiser can never (`not_yours_yet`, :2167).
- **HR on Desk**: the Attendance Request form. The four reasons file and approve with no time. Because the form already has the time fields, HR can **already** file reason On Duty plus two times on a no-scan day: `_hr_on_a_no_scan_day` (`punch_fix.py:574`) does not read the reason (inferred - read, not run).
- **Slice 096 bulk fix**: `held_team.send_bulk` calls `raise_for_report` once per row (`held_team.py:310`, `:507`), up to 7 days and 20 people, the six `RANGE_REASONS`, no time. The stamped door is exempt from the ALV-770 refusal at filing and approval (`punch_fix.py:1191`).

### 1.3 The ALV-770 path that writes two typed times (what I would reuse)
`punch_fix.send` (:805) builds a request with `alvoraa_missing_time` and `alvoraa_missing_time_2`, and sets the reason itself ("Forgot to Punch In/Out", :853). Then `validate` (:511-572): one day only; a day with no punch and a shift takes exactly two times; times must sit in `punch_window` (:277); not in the future; not within 2 minutes of a scan; night shifts ordered by `_in_order`. HR approves from the review card, which shows "If approved" (`card`, :1090). `apply` (:1798) writes two real punches (marked `ADDED`), judges the day with `outcome`, writes the status, hours, late and early, and keeps a before/after snapshot. Undo (`undo_change`, :1616) marks them not counted and re-judges. Cancel of an approved punch fix is refused (`refuse_cancel`, :1791).

### 1.4 One worked example (made-up person)
Meera works field sales at a company with a pay rule set. On Thursday 11 Dec she visited a client in Noida. No reader there, no scan. Her day shows Absent.

**Before.** She presses Something wrong? Tell HR, picks On Duty, writes "client visit, Noida", Send. HR approves. Meera's day now says Present, 0 hours, no punches. The pay report holds it as Held (inferred). She asks HR why her day is still not paid.

**After (my proposal).** In the same form, when she picks On Duty, two time boxes appear: "When did you come in?" and "When did you leave?". She enters 09:40 and 18:15 and sends. HR's review card says: adds IN 09:40 and OUT 18:15; if approved the day is Present, 8.6 hours. HR approves. Two punches exist, marked "Added by HR". The day is Present with hours and is not Held. Her reason on the request still reads On Duty.

## 2. Callers of everything I would change (counts by grep, this session)

All counts are `grep -rn` over `alvoraa_portal` with `--include='*.py' '*.js' '*.csv'`, `node_modules` excluded, on 469c9f97.

| Function / name | Callers | Where |
|---|---|---|
| `_no_time_on_no_punch_day` | 1 in code (`refuse_no_time_on_no_punch_day`, :1193); 7 in tests | tests: `test_no_time_request_alv770.py` 6, `_qa4.py` 1 |
| `refuse_no_time_on_no_punch_day` | 2 in code (`validate` :525 "filing", `before_submit` :1228 "approval"); 8 in tests (patched or called) | tests: `test_no_time_request_alv770.py` 4, `_qa.py` 2, `test_bulk_fix_096.py` 2 |
| `AWAY_REASONS` | 2 lines, both in `punch_fix.py` (:1160, :1170) | none in tests or JS (the four names are repeated as a literal in `portal.js:7224`) |
| `_hr_on_a_no_scan_day` | 1 caller (`validate` :533) + its definition | none in tests |
| `_held_request_fields` | 2 callers (`raise_correction` :1390, `raise_for_report` :3045) | |
| `punch_fix.send` | 1 JS caller (`pfApi("send")`, `portal.js` `acPfSend`); about 20 test call sites in 8 test files | signature gains nothing in the recommended approach |
| `raise_correction` | 1 JS caller (`portal.js:8265`) + `next-time.js:36` (not read - **not checked** whether it sends times); 1 internal (`raise_for_report`, :3006) | gains 2 optional arguments |
| `raise_for_report` | JS: `portal.js:7288`, `:8261`, `:21572`; Python: `held_team.py:310`, `:507` | gains the same 2 optional arguments; bulk callers send neither |
| Five refusal sentences that name the four reasons | in `punch_fix.py`; 1 test asserts one of them (`test_no_time_request_alv770.py`, the "choose On Duty" assertion) | grep "choose On Duty": 5 in `punch_fix.py`, 1 in tests |

Bare-word search done as well (not only quoted strings): "AWAY", "away", "On Duty", "Field Work" in non-test Python and JS found no other reader of the four names outside `attendance_correction.py` (reason list and `_becomes`), `held_day.RANGE_REASONS` and `portal.js:21989` (`BK_SIX`, the bulk form) (proven by grep).

Readers of the status "Work From Home" that a change of status would touch: `org_figures.py`, `hr_api.py:1294,1475,1583`, `people_trends.py:494`, `attendance_analytics.py:62`, `home_api.py:459`, `leave_rules.py:859`, `absent_without_leave.py:501` (8 files, grep-proven). This matters for decision 10.

## 3. The smallest approach that meets the requirement

**Cost ladder.** Already there: the typed-time request, its card, its approval, its undo (rung 1, reused as is). Configuration: no setting can add a time to a reason (rejected). Customisation: no new field or DocType. New code: a few branches on existing functions (rung 4, chosen). New DocType and new app: not needed. The reason field and both time fields already exist on Attendance Request.

### 3.1 What changes, by place

**Phone / ESS form (employee).** In the existing Tell HR form, when the person picks one of the four reasons **and the day is a no-scan Absent day**, two time boxes appear ("When did you come in?" / "When did you leave?"), drawn with the existing `pfxPicker` (it already takes its own state object and handler; the manager bulk rows use it that way). The form sends `missing_time` and `missing_time_2` with the reason. Nothing else on the form changes. Not offered on a day that has scans, a range, or a day with no shift. Rejected alternative: add the four reasons to the "Why?" list of the Add missing time panel. That panel has the live preview and window check, but a manager has no such panel for a no-scan day (the manager's panel is built from held days, `acHeldRun`, `portal.js:6773`), so it would need a second build for managers. Needs the owner's yes because it changes a screen (prototype parity rule): the UX designer should draw it first.

**Manager for a report.** Same Tell HR form, `other` set, the two boxes go to `raise_for_report`. Direct reports only, window and filing-window checks, "told in person" box and "say why" all stay (all existing code). The request is stamped, HR decides, the raiser cannot. The employee sees it with "Not right" available (existing, `manager_adds`, :725). Server change: today `validate` refuses a manager's time on an ordinary day (:540) and refuses two times from anyone but the employee (:567). I would extend `_hr_on_a_no_scan_day` to also accept the stamped manager door when the reason is one of the four. The manager is still held to the employee's limits (`_keep_to_what_can_be_added` runs for non-HR filers, :576-). Needs the owner's yes: this widens a manager's power from "raise a status" to "put hours on a person's day". HR still decides, so the same two people vouch as for a Held-day fix (086).

**HR on Desk.** Works today (inferred). One change: the ALV-770 refusal now applies to HR too for a single no-scan day with no time (decision 1). HR gets two time fields already on the form. No portal form for HR: a known gap from ALV-770, not changed.

**The refusal sentences.** Six throws in `refuse_no_time_on_no_punch_day`; five end with "choose On Duty, Work From Home, Field Work or Training". Under decision 1 "yes", on a single no-scan day those four reasons are no longer an escape:
- filing, own day: "This day has no punches, so HR needs the times. Open the day and press Something wrong? Tell HR, choose why, and enter when you came in and when you left." (the Add missing time button remains for Forgot to scan)
- filing, HR or Desk: "...Add the times the person came in and left." (tail removed)
- filing, locked day (hand-marked): "...so HR needs to look at it. Ask HR." (tail removed)
- filing and approval, **range** sentences: unchanged, because a range with an away reason stays allowed with no time (decision 4), so "choose On Duty..." is still true there for a range of mixed days.
- approval, single day: unchanged sentence; and **old waiting no-time away requests stay approvable** (decision 12), so there is no stuck queue.

### 3.2 Server changes, file by file (about 60 lines, inferred)
- `punch_fix.py`: `_no_time_on_no_punch_day` stops exempting the four reasons for a **one-day request at filing** when the day's row exists, is Absent and has no counted scan (an unmarked day, a day off and a range keep today's behaviour). `_hr_on_a_no_scan_day` also true for the stamped manager door with one of the four reasons. `apply`: if the reason is Work From Home and the judged status is Present, write "Work From Home" (decision 10, 3 lines). A half-day request that carries times is refused (decision 7, 3 lines).
- `attendance_correction.py`: `_held_request_fields` keeps the reason when it is one of the four and a time is given (today it forces "Forgot to Punch In/Out" and demands `missing_log`); `raise_correction` and `raise_for_report` pass the second time. `validate` already works out In/Out, so the client never sends it (SEC rule kept).
- `public/js/ess/portal.js`: the two boxes in `acForm`, the payload in `acSubmit` (two call sites: own, manager), and the no-scan trim at :7222 stays.
- Translation file: the changed sentences (`en.csv`; the project rule is one row per user-visible sentence - not re-read this session, **not checked** exact file).
- Nothing in hooks, DocTypes, fixtures or patches. No migration. No setting.

### 3.3 What I will not touch
The wider Held fault for an approved no-time On Duty day (stays); the slice-096 bulk form; ranges; the review card; undo; confirm; the pay engine.

## 4. Open decisions for the owner (yes/no, with my recommendation)

1. **Are the times a must on a one-day request on a no-scan Absent day?** Recommend **yes** (employee and HR). A "may" leaves the easy path that still ends Held, and that is the thing she is trying to remove. The stamped manager door stays "may" because slice 096's bulk send shares it. Cost of "yes": On Duty with no time stops filing on that one kind of day, so about 13 test files need new fixtures (section 6). Cost of "no / may": almost nothing breaks, but people who skip the times still get Held days.
2. **Should times also be asked on a day that already HAS scans?** Recommend **no**. A normal day needs no fix. A one-scan day and a short day keep Add missing time, which already works with one or two times.
3. **Pre-fill the boxes with the shift times?** Recommend **no**: she said on 22 Dec "person should state their time". Pre-fill is one tap and brings back the free full day.
4. **Several days in one request?** Recommend **no times on a range, no change**: a Training week or a WFH week is still one request with no time, and HR approves it as today (still Held in the report, known). A person who wants hours sends one day per request. ALV-770 already says the same for missed punches. One pair of times for every day would make `apply`, the card, the undo and the snapshot loop over days: I estimate 3 to 4 more days and more risk to pay. Not recommended now.
5. **Slice-096 manager bulk fix with these reasons?** Recommend **leave as is, no times**. 20 people times 7 days has no sensible single in/out pair.
6. **Night shift?** Yes, same as ALV-770 (early arrival, end after midnight): reused code, proven by its tests, not re-run by me.
7. **Half day with times?** Recommend **refuse** with a sentence ("A half day cannot carry times. Send the times alone or ask for a half day without times"). Judging a half day from typed times is a new rule nobody asked for.
8. **Person with no shift?** Recommend **as today, no times**: no shift means no punch window, and `day_state` already stops the fix. HR sets the shift first.
9. **Withdraw and cancel?** Withdraw before approval simply drops the request; nothing was written (proven, `attendance_correction.withdraw`, :1456). After approval, cancel is refused with "Raise a new request to change this day" (`refuse_cancel`); the way back is the employee saying Not right and HR's Undo, which re-judges the day (a typed On Duty day with no punches left becomes Absent). Today an approved On Duty with no time **can** be cancelled; with times it cannot. Recommend **accept**. Say yes/no.
10. **Keep the status "Work From Home" for a Work From Home request?** Recommend **yes**. Else the day becomes Present and 8 files that count WFH (org figures, HR dashboard, trends) lose those days silently.
11. **Late, early and overtime marks from typed times?** Recommend **same as the missed-punch request today**: whatever `outcome` gives. She said "same as absence regularization". The PM review of ALV-770 left the overtime question open; I did not trace whether the engine marks a typed punch late (**not checked**). Please answer: should an On Duty start typed as 09:45 earn a late mark?
12. **Old waiting no-time On Duty requests: still approvable?** Recommend **yes**, filing-only refusal. Else the queue gets stuck on the day of release.
13. **Existing approved On Duty days that are Held now.** Recommend **a separate step**: one read-only count first. HR can file two times on the Desk for one of them (inferred); the person cannot, because the day sheet hides Add missing time once a request is linked (`punch_fix.py:938`).
14. **Where the boxes live (screen).** Recommend **inside the Tell HR form**, as in 3.1. Needs a drawn screen and her yes before build.

### 4.1 Approved by the owner, 24 Dec 2026
"approve this approach with the recommended answers" - **all 14 decisions approved as recommended** (1 yes, must, employee and HR; 2 no; 3 no; 4 no times on a range; 5 bulk unchanged; 6 night shift reused; 7 half day with times refused; 8 no shift unchanged; 9 accept; 10 keep Work From Home; 11 same as missed punch; 12 old waiting requests approvable; 13 separate step; 14 boxes in the Tell HR form, designer draws first). This approves building only. No push, no deploy. The phone form (decision 14) waits for the designer's screen; this build is the server and the manager door.

Three details I settled while building, inside the approved decisions (see 03-implementation-notes.md): the "must" applies only when the day can really take times (`day_state` is None), so a hand-marked, final-slip, leave or no-shift day keeps today's behaviour; an away **half-day** request with no time on such a day is also left as today (it cannot carry times, decision 7); and "refused at filing only" for the four reasons, so nothing waiting gets stuck (decision 12).

## 5. Non-functional dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | neutral | A filing of the four reasons adds 2 reads (`day_row`, `counted`) on a one-day request. Ranges and approvals unchanged. Approval and card already do these reads for any typed-time request. No new loop. Not measured |
| Security | neutral, with one widened door | A manager can now put times on a report's day. Held by: direct reports only (`attendance_correction.py:3031`), stamped door, HR-only decision, raiser cannot decide, window and no-future checks, client never sends In/Out. Tests must prove each, including a REST post with a forged `alvoraa_raised_by_manager` (cleared by `stamp_acting_fields`, :1882) |
| Reliability | improves | Fewer approved days that stay Held. `apply` is already atomic (savepoint, read-back check, `_engine_must_agree`) |
| Scalability | neutral | One day per request, bounded as before |
| Maintainability | neutral | One more reason-list in code (the four names appear in `punch_fix.py`, `portal.js:7224`, `held_day.RANGE_REASONS`, `portal.js:21989`). I would not add a fifth copy; the JS list is the only one I would touch |
| Data integrity | improves, one care | Approved days carry real punches and hours. Care: typed times are the person's own word and show as "Added by HR" (`_source`, `punch_fix.py:883`); the card says "typed". WFH status must be kept (decision 10) |
| Compliance / privacy | neutral | No new field. The explanation stays private as today. No log line carries a name, time or reason text (the existing security-log lines in `apply` carry document names, the approver login and the outcome, not times or reason text (read, `punch_fix.py` end of `apply`)). A typed time becomes a working-time record: I am not a lawyer; ask counsel if the owner wants a view on self-declared times for away work (not checked) |

## 6. Tests

### 6.1 Tests to add (about 22 Python, 6 jsdom; each break-tested after commit)
Python (`tests/test_away_reason_times_alv789.py`):
1. Each of the four reasons, own request, two times, no-scan day: reason kept, times stored, HR approves, two punches, Present with hours, engine verdict not Held.
2. Work From Home keeps status "Work From Home" (and counts in `org_figures`).
3. One time only with an away reason on a no-scan day: refused, says two times.
4. Times outside the punch window, in the future, within 2 minutes of nothing: refused. Night shift 22:05 to 05:55 and early arrival.
5. Away reason, no time, one-day no-scan Absent day, employee and Desk HR: refused (decision 1); sentences exact.
6. Unchanged: away no-time on a range; on an unmarked day; on a day off; on a day with scans; person with no shift; slice-096 bulk through the stamped door; an old waiting no-time request still approves.
7. Times plus a range, times plus a half day: refused.
8. Manager door: direct report with two times files, is stamped, employee sees Not right, manager cannot approve, skip-level and non-report refused, filing window and told-in-person rules kept, a REST post with a forged stamp loses it.
9. Desk HR: On Duty plus two times files and approves (proves "works today").
10. Not right with two times on an away request; Undo re-judges to Absent; cancel refused with the sentence.
11. Monthly limit and proof-file rules: counted the same way as other requests. The proof rule moves from the plain-request setting to the punch-fix setting once times are present (`attendance_proof.proof_needed`, :63): test both settings.
12. Permission walk: another employee, another company's HR, cross-company manager.
13. Log lines carry no name, time or reason.
jsdom (`portal_away_times_789_test.js`): boxes appear only for the four reasons on a no-scan day; hidden on other days and reasons; payload carries both times and the reason; manager payload; refusal text kept beside the button; labels and keyboard focus.

### 6.2 Existing tests: how many break, and the fix
- **52 test files mention the four reasons** (proven: `grep -rlE` over `alvoraa_portal` and `hrms/hrms/alvoraa_hr_core`, `*test*.py` and `*test*.js`; 57 if all `hrms` is searched).
- **Decision 1 = "may" (optional): I expect none to break** (inferred). Nothing refuses what files today.
- **Decision 1 = "yes" (must): at least 13 files break (proven by round 6 and round 3 of ALV-770, which changed their fixtures to On Duty because the day had no scan)**: `test_decided_as_045`, `test_decline_scope`, `test_withdraw_after_decline`, `test_attendance_proof_103`, `_103_b`, `test_decide_refusals_alv434`, `test_attendance_doors_085`, `test_company_scope_085`, `test_leave_063_rules` (nine, round 6), plus `test_attendance_correction`, `test_bulk_fix_096` (the employee's own request), `test_punch_fix_simplify_qa`, `test_held_day_085` (round 3). The three ALV-770 test files (`test_no_time_request_alv770.py`, `_qa.py`, `_qa4.py`) assert "On Duty with no time still files": they are rewritten, not just fixed. The other ~36 files: **not checked** (most use days with scans or no row; I did not open them).
- **Fix for fixtures** (no assertion weakened): do not change the reason again. File the throwaway request the way three files already do: a one-line patch that switches off only the filing refusal (`predated()` in `test_bulk_fix_096.py:70`, `old_request` in `test_no_time_request_alv770.py:53`). It is the same idea: these tests need "a request exists", not "a no-time request is allowed". A second choice is to give the fixture day two scans. I would pick the patch. 13 files times about 4 lines.

## 7. Technical architecture diagram

```mermaid
flowchart LR
  subgraph Phone/ESS portal.js
    A[Tell HR form acForm<br/>reason + 2 time boxes<br/>only 4 away reasons, no-scan day]
  end
  A -->|own day: reason, missing_time, missing_time_2| B[attendance_correction.raise_correction]
  A -->|report's day, same fields| C[attendance_correction.raise_for_report<br/>direct reports only, stamps ACTING_BY]
  D[HR on Desk<br/>Attendance Request form] --> E
  B --> F[_held_request_fields<br/>keeps away reason, drops missing_log demand]
  C --> F
  F --> E[Attendance Request insert]
  E --> G[punch_fix.validate<br/>is_punch_fix = has time<br/>one day, 2 times, window, no future<br/>refuse no-time on no-scan Absent day]
  G --> H[(Attendance Request<br/>Waiting)]
  H -->|HR review card: If approved| I[attendance_correction.decide]
  I --> J[HRMS stock on_submit<br/>sets status]
  J --> K[punch_fix.apply<br/>writes 2 punches, judges day,<br/>keeps WFH status, snapshot]
  K --> L[(Attendance: Present + hours<br/>pay engine: not Held)]
```

## 8. Plain-words flowchart

```
Person (or manager for a direct report) opens a day with no scan, marked Absent
        |
        v
Presses "Something wrong? Tell HR" and picks On Duty / Work From Home / Field Work / Training
        |
        v
Two boxes appear: "When did you come in?" "When did you leave?"
        |
   +----+----------------------------------+
   | times filled                          | times left empty
   v                                       v
Server checks: one day, shift exists,     Refused with words: "This day has no
both times inside the shift's window,     punches, so HR needs the times..."
not in the future, not a half day         (manager's own form: allowed, stays Held)
   |
   v
Request waits for HR. HR sees: "adds IN 09:40, OUT 18:15 -> Present, 8.6 h"
   |
   +-- HR says no  -> day unchanged, person told why
   |
   +-- HR approves -> two punches written ("Added by HR"), day Present with hours,
                      Work From Home label kept, leaves the Held list
                      Person can still say "Not right" with two corrected times
```

## 9. Size estimate (working days, inferred, nothing built)

| Piece | Days | What drives it |
|---|---|---|
| Server: reason kept, 2 times through both doors, manager door in validate, WFH status, half-day refusal, sentences | 1.0 | Small diff, but `validate` is a hot, heavy function; each change needs a break-test |
| ESS form: two boxes in Tell HR, two payloads, hide/show rules, UX drawing first | 1.5 | `pfxPicker` reused; the UX drawing and the owner's yes on the screen; jsdom tests |
| New tests (22 + 6) with break-tests | 1.5 | Permission walk and manager door are the long ones |
| Fixture repair of 13 files + rewrite of 3 ALV-770 files (only if decision 1 = yes) | 1.0 | Mechanical but wide, and each file must still pass |
| Review, security check, fixes, notes | 1.0 | ALV-770 needed six rounds; I assume two here because the path is reused |
| **Total** | **about 6 days** with decision 1 = yes; **about 5 days** with "may" | Not counted: owner's gate waits, a phone run on dev (ALV-770 still lacks one), the Held-day count (decision 13) |

If the owner wants employee and Desk only (no manager door), take off about 1 day (validate branch, manager tests, manager payload).

## 10. Subtract pass
I removed from my own first draft: a new `reason` argument on `punch_fix.send` (the Tell HR form already has the reason); a second time-entry panel for managers; a setting to switch the rule per company; changing `_replacement` to keep the away reason (the employee's own Not right replacement keeps saying "Forgot to Punch", accepted, **intentional simplification**).

## 11. Assumptions and not checked
- [ASSUMPTION] The owner means a **one-day** request when she says the times are entered. If she means weeks of WFH with one pair of times, decision 4 changes and the estimate grows.
- Not checked: `next-time.js:36` (it calls `raise_correction`); the levelled-approval path of slice 177 for a typed away request (`attendance_levels`); how the engine marks a typed punch late; the other ~36 test files; whether a Held-day count exists for production (no access, and I did not look).
- Not run: everything above is read, not executed. No bench was used.
