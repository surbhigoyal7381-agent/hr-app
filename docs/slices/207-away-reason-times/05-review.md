# Slice 207 (ALV-789) - senior architect review

## Round 3 verdict: SHIP WITH FIXES (head `cc75a566`)

**The server refuses all four reasons for today on every door I traced. But one page was missed: the "Attendance Request" page still opens with today filled in and offers all four. It also takes tomorrow's date, with no times.** Fix the page (T1) before the push to dev. T2 and T3 need the owner's answer before production. Nothing here loses data or shows anyone something private.

25 Dec 2026. Read: `git diff 2505c2a2..cc75a566` and the code around it. **Reading only: I ran no tests**, so every test result for this head is not checked by me. "Proven" below means read in the code. Paths are under `alvoraa_portal/alvoraa_portal/`.

### The example (made-up person)

Meera is at a client on Thursday. There is no scanner there.

| Step | What happens now |
|---|---|
| 1. Thursday 7 PM, she opens Thursday in My Attendance | The four reasons are not in the list. The line says to send it tomorrow. **As the owner asked** |
| 2. She opens "Attendance Request" in the side menu instead | Today is filled in, On Duty is offered. She writes everything, presses Submit, and only then is refused. **What the owner said she did not want (T1)** |
| 3. On that page she picks On Duty for Friday, a day early | Accepted, with no times (T2) |
| 4. Friday morning, Thursday not marked yet, she opens Thursday | On Duty is offered with **no time boxes**, and it is accepted with no times (T3) |

| Who | Before this change | After it |
|---|---|---|
| Meera, My Attendance, today | could send with no times | stopped before she fills anything |
| Meera, Attendance Request page, today | could send with no times | refused after she fills everything |
| Meera, next day, day marked Absent | types both times | same |
| Meera, next day, day not marked yet | sent with no times | **same, still no times** |
| Arjun, her manager, one person | could send for today | stopped before he fills anything |
| Arjun, several people at once | could send for today | refused person by person after he sends |

### Findings, worst first

**T1. P2, fix before dev. Two forms, and one more sheet, still let the person fill everything and then refuse. Proven.**
- **Attendance Request page.** `templates/includes/ess/parts/requests.html:67` lists the four by hand; `loadAttReqPanel` (`public/js/ess/portal.js`, about 16694) fills both dates with today. The side menu shows it to anyone who may create a request (`hr_api.py:1802`), and the Employee role may.
- **Several people at once.** `bkRender` (`portal.js:22257`) offers all of `BK_SIX`, and its last day may be today. The server refuses each row.
- **The new-look sheet**, `public/js/ess/next-time.js:644`, lists every reason and sends the whole run of days, which can include today.

*Smallest fix:* on the first two, leave the four out and show the same line when the dates include today. Add one page check for each. If the new-look page is not in use yet, write it down for later; I did not check who has it.

**T2. P2, owner decision. The rule stops today but not tomorrow. Proven.** `refuse_away_today` (`punch_fix.py:1208`) looks only for today. My Attendance and the manager's form refuse a future day themselves. The Attendance Request page (`hr_api.submit_attendance_request`, `:3103`), Desk and REST do not, and the stock check is told to allow future dates. So a person can get round the rule by asking one day early.
*Question for her:* "May someone ask for On Duty, Work From Home, Field Work or Training **before** the day?" Planned training is a fair reason to say yes. If no, the date test becomes "today or later".

**T3. P2, owner decision. "Send this tomorrow, with both times" is not always true. Proven.** Times are asked for only once the day is marked Absent (`_no_time_on_no_punch_day`, `punch_fix.py:1224`; `acAtMode`, `portal.js:8205`). If tomorrow comes before the day is marked, the page shows no boxes and takes the request with no times. The same-day gap has moved to the next morning, not closed. How often a company's days are still unmarked next morning: **not checked**.
*Question for her:* "Should a past day that is not marked yet be refused too?" Do not switch the whole rule to "not marked": some days are never marked (a day off, a person with no shift), and those people could then never ask. If she says yes, refuse only a working day with a shift and no mark.

**T4. P2, owner should know. With a filing limit of 0 ("today only") the four reasons can never be sent. Proven.** Today is refused by the new rule and yesterday by the limit, so "Send this tomorrow" is false. The two settings are separate: one for the employee, one for the manager.

| Limit | Can the four be sent? |
|---|---|
| Empty, the default in code | Yes, any past day |
| 0 | **No**, by that person. Exceptions: the employee's own joining day once it is past, and HR filing for them |
| 1 | Yes, back to the last working day only |

The tests hide this. `test_attendance_correction.py:1723` and `:2123` set the limit to 0 and file On Duty for today; they pass only because the new rule is switched off there. I did not read any company's setting. *Fix:* check both settings on the live companies before release. If none is 0, add one sentence to the setting's help text.

**T5. P3. The line can be wrong when today is already marked, and the list can end up empty. Proven by reading; how often is not checked.** The rule never looks at the mark. If a morning shift is marked Absent the same evening, the line still says "not marked yet". On the person's own day, one filter removes the four (`portal.js:8143`) and another removes the rest (`:7222`), leaving only the blank choice. "Add missing time" still works, so she is not stuck. *Fix:* say "These reasons can be sent from tomorrow." It is true every time, but it changes the owner's approved words, so ask her.

**T6. P3. A saved request can be moved onto today. Proven.** The rule asks only new requests (`punch_fix.py:524`). A request with no times, filed for yesterday, can be moved to today through Desk or REST. So can one filed as "Other" and then changed to On Duty. A request with times cannot: its date and reason are locked. HR still decides. *Fix, one line:* also ask when the dates or the reason changed.

**T7. P4. Two small page gaps. Proven.** A page left open past midnight keeps yesterday's idea of today. A manager's range that starts last month and ends today is not filtered, because `acTodayIso` reads only the month on screen. The server refuses both correctly.

### The six questions

1. **Every door?** For **today**, yes on the server: portal own, manager one day, range, several people, the Attendance Request page, Desk and REST go through `raise_correction`, `raise_for_report` or `validate`. Import, amend and copy make a new document, so they are covered too (**inferred**, no test). Not covered: moving a saved request (T6) and asking a day early (T2). Page side: T1.
2. **What is "today"?** The site's clock, not the phone's. Just after midnight, yesterday opens at once. A night shift that began yesterday belongs to yesterday, so it is allowed; if it is not marked yet, T3 applies. Already marked: T5. **Keep the rule on the date**, as she said it; T3 explains why "not marked" alone would be worse.
3. **Filing limit:** T4.
4. **Is `todayable()` too broad?** It switches off this one rule and nothing else, which is acceptable. It covers every test built on `CorrectionCase`, and it hides T4. The rule has its own tests without the switch: portal, Desk-style insert for three kinds of user, a range, a manager for one day and several, and page checks. One of the four new tests uses the switch once, only to set up an old request. Missing: the Attendance Request page, several people, a limit of 0.
5. **The small fixes:** all right. The file box label (N1) and the old red line (N2) are closed. The reason of a request with times is locked (N3, N4). The failure log no longer holds times or names. Still open and small: a half day with no times whose tick is then removed, and HR clearing times on a manager's request. The new help text reaches a company only when a migrate runs.
6. **New differences from the prototype:** only the owner's change, meaning the four reasons left out for today and the one line. The file box now says "Required" when Send will ask for proof; that corrects a wrong label. None needs a new yes.

### Still open from before

F4 (HR edits a manager's times, then approves it) still needs the owner before production.

**What to delete:** nothing. **Done well:** the refusal comes before the proof question, so nobody attaches a file for nothing, and the page takes "today" from the server.

**Not checked:** any test run, a real phone, company settings, how soon days are marked at each company.

---

## Round 2 verdict: SHIP WITH FIXES (head `2505c2a2`)

**My two blockers are fixed. Nothing left blocks. Two one-line page faults should be fixed before the push to dev, and one owner decision (F4) is needed before production.** Ship means ready to ask for the go-ahead; it is not permission to push.

Reviewed 25 Dec 2026. Compared with `origin/dev` `f8ad2925`, which is also the merge base, so there is no conflict today. No bench, container or server used.

### The example: what still goes wrong

Meera's company asks for proof on missing-time fixes only. She was at a client on Thursday.

| Step | What she sees |
|---|---|
| 1. Picks On Duty, fills 9:40 AM and 6:15 PM | The file box says "Attaching one is your choice - HR can fix the day without it" |
| 2. Presses the button | "Your company needs proof for this fix. Attach proof above, or ask your manager to raise it for you." |

The rule is right. The box above it says the opposite.

### Round 1 findings, checked again

| Item | State | How I checked |
|---|---|---|
| R1 CI check | **Closed** | `check_app_integrity.py`: 1375 checks, OK |
| R2 locked day | **Closed** for the employee | My probe: 0 pickers, 1 call sent with no times |
| R3 lost connection | **Mostly closed**, see N2 | My probe |
| R4 card word | **Closed** | `final_status` is used by `card` (`punch_fix.py:1186`) and `apply` (`:1915`); the approvals list passes the reason. Test compares card and stored day; read, not run |
| R5 approver words | **Closed** | My probe: "Asha Verma clears it first, then HR decides..." |
| R6 tell the person | **Closed** | Full review below |
| R7 rebase | **Closed** | Count 84, 84 test files on disk |
| R8 proof setting | Rule closed, label open: N1 | My probe |
| R12 test patch | **Closed** | One copy for the new uses, only the four reasons, filing only |
| Security F2 (words needed) | **Closed** | Read `_keep_away_rules_on_every_door` |
| Security F3 (edits) | **Partly closed**, see N3 | Read |

### New findings

**N1. P2. The file box contradicts the new proof rule. Proven in jsdom.** `portal.js:6231` sets the box from `proof_fix` only. With only the missing-time switch on, the page says a file is optional and then refuses without one. The notes call this cosmetic; it is a false statement to the person. It does not show when both switches are on, which is the default.
*Fix:* use `proof_away` for the label while the time boxes show. Add one DOM check.

**N2. P2. An old red line hides a lost connection. Proven in jsdom.** Meera forgets the words and reads "Say why, so HR can decide." She types them and presses again, but the connection is lost. No message comes, and the old line still tells her to say why. The new check at the end of `acSubmit` sees old text in the box and takes it for a fresh answer.
*Fix:* clear the box just before the call is sent.

**N3. P3. Times can still be taken off in two edits. Proven by reading, not run.** `_keep_away_rules_on_every_door` runs only when the new reason is one of the four. Through the API a person can (1) change the reason to Other and clear the times, then (2) change it back to On Duty. A no-time half day with the tick then removed does the same. HR can also clear the times on a manager-filed request, because the refusal skips stamped requests. HR still decides and sees no times, and the day ends as it did before this slice. Safe to ship; the notes should not say it cannot be done.

**N4. P4.** If an employee changes the reason on their own waiting request from a missed punch to On Duty, the proof mark is not worked out again (`attendance_proof._kind_changed` compares only "has times"). API only. Read, not run. Also, the help text on the company setting "Require Proof On Held-Day Fixes" (`held_day.py:78`) still speaks only of held days; it now also covers timed On Duty requests.

### Owner decision 1: "ask for proof if either switch is on"

**Built correctly for the person's own request. Proven by reading.** The same rule is used by the portal call, the document hook and the page. An unreadable setting still means yes. Missed-punch requests and requests with no time keep their own single switch.

**Is the engineer right that a manager's or HR's filing never asked for proof? Yes.** `_needs_proof` starts with "did the person raise this themselves", and that line is the same on `origin/dev`. `raise_for_report` has no way to attach a file. Slice 103 chose this, and the refusal itself says "or ask your manager to raise it for you".

**It is a gap the owner should be told about.** Before this slice a manager's away request carried only a status. Now it carries hours, with no file, at a company that asks every employee for one. Slice 103's brief (line 58) gave two safeguards for asking no proof: the written reason and the employee's Confirm. A manager's added time asks for no Confirm (`punch_fix.py`, `manager_adds`), so only the first one applies here. HR's approval, the manager's name on the card and the new notice still stand. One question for her: *is a manager's word enough, or should HR's card also say "no proof attached"?* Safe to ship meanwhile.

### Owner decision 2: "tell the person at once with both times"

| Question | Answer |
|---|---|
| Savepoint | Right. Set after the request is saved; a failure undoes only the notice (`attendance_correction.py:3160-3169`) |
| Failure | Logged by request id, the filing stands, and the morning job tries again. That job runs **only where held reminders are on**; elsewhere a failed notice is lost |
| Duplicates | None found. One notice per request, checked by request id at filing and in the morning. A second press is refused as a second request |
| Several days | No notice, because those carry no times. Same as today |
| Person with no login | No notice; the "I told them in person" tick still applies |
| HR filing on Desk | No notice, as for a held day |
| Other companies' held-day reminders | **Not changed.** Reminder rows, their marker and their clean-up are untouched. The wording changes only for the four reasons. The morning job reads two more fields |
| Which companies get it | All of them. It does not depend on the reminder setting, the same as the held-day notice |
| Privacy | Read by that person only; no email; phone push carries no text (`web_push.py:1`) |

One weak point: if HR then changes the times (F4), the person keeps a notice with the **old** times and is not told again.

### The four items left open

| Item | Safe to ship undecided? | Why |
|---|---|---|
| R9 manager's row shows only the first time | **Yes** | HR always decides a timed request and sees both times |
| R10 night shift before the day sheet loads | **Yes** | Corrects itself when the sheet loads; nothing wrong is stored |
| R11 "Not right" loses Work From Home | **Yes** | Hours and pay are right; one Work From Home day is counted as Present |
| F4 HR edits a manager-filed request's times, then approves | **On dev yes. Before production she should decide** | One person can set and approve hours, and the person's notice then shows the old times. HR could edit before; the hours and the notice are new. I recommend: HR declines instead of editing, as for an employee's own request |

### Prototype differences on this head: yes or no

| # | Difference | My advice |
|---|---|---|
| 1 | Manager's one-day reason list is the full list, not four | Yes |
| 2 | Manager's Last day is a date box, and the line shows the year | Yes |
| 3 | New boxes start AM / AM as drawn; Add missing time starts PM | Yes |
| 4 | Hidden names for screen readers | Yes |
| 5 | Several days also shows the older long line and an Absent count | Yes |
| 6 | Manager's blue line, and the several-days button, use today's product words | Yes |
| 7 | Night shift uses the shift start until the day sheet loads (R10) | Yes |
| 8 | Real file box where the prototype had a placeholder | Yes, after N1 |
| 9 | "Please choose a reason." and the manager's "Write a reason..." are pop-ups, not beside the button | Yes |
| 10 | After sending, the day closes instead of showing the waiting view | Yes |
| 11 | The manager's sent message is longer | Yes |
| 12 | At companies with a manager rule, the button and grey line name the manager | Yes |

Gone since round 1: the card saying Present for Work From Home, and the skipped proof check. Already accepted: the reason is required. New words she has not seen: "Your supervisor added On Duty 9:40 AM and 6:15 PM for 11 Dec. HR will decide. Tell HR if this is wrong."

### What I ran, and what I did not

**Ran:** the integrity and API path checks; eight DOM files (the two new ones 48 and 38, plus no-punch, levels, proof, acting, bulk and Safari Tab), 0 failed; my own probe for R2, R3, R5, N1 and N2.

The tester was editing the two QA files in this worktree while I worked, so my run of the QA DOM file may not be the committed copy.

**Not checked:** any Python test; the test report on this branch covers an older head, so I have seen **no independent test result for the two owner decisions**. Also not checked: the whole app suite, the full DOM runner, a real phone, company settings, the notice on a real screen. Compliance stays partly reviewable: no product brief, `01c` or functional spec, and counsel has not been asked about self-typed times.

**Subtract pass:** nothing in this round needs deleting. I dropped two wording nits.

---

# ROUND 1 (kept for history; head `ba4c8f16`)

**Verdict: BLOCK. Two small faults stop it: one automatic check (CI) fails because of this branch, and on a day HR marked by hand the phone form no longer lets a person ask at all.** Four more should be fixed in the same round. The core, two typed times becoming two real punches after HR approves, reads correctly.

Reviewed 24 Dec 2026. Worktree `.claude/worktrees/alv-789-away-reason-times`, head `ba4c8f16`, against `origin/dev` `f8ad2925` (fetched today), merge base `e272696d`. Tier 1. No bench, no container, no server used.

Labels: **proven** = I read the line or ran the command. **inferred** = follows from what I read. **not checked** = I did not look or could not.

## The example that shows the main fault

Meera visited a client on Thursday. HR had already marked that day Absent by hand, with her shift on it. Her manager is Arjun.

| Step | Today on dev | With this build |
|---|---|---|
| 1. Meera opens the day, presses Something wrong? Tell HR, picks On Duty | No time boxes | Two boxes, both Required |
| 2. She presses Ask HR to fix this day with no times | It goes to HR | Stopped: "Add when you came in and when you left." |
| 3. She adds both times and sends | - | Refused: "HR marked this day by hand ... ask HR to look at it" |
| 4. She tries any other reason | Refused | Refused |
| Result | HR gets her request | **She has no way to ask** |

| Who | Effect of this fault |
|---|---|
| Employee | Cannot ask about a hand-marked Absent day, or one on a final salary slip, when it has a shift |
| Manager | The four reasons are blocked the same way; a reason such as Marked Absent by Mistake still goes |
| HR | Gets no request from the person. HR's own Desk form is not affected |

## Findings

### Must fix before any push (P1)

**R1. CI will go red. Proven.** `alvoraa_portal/alvoraa_portal/tests/test_away_reason_times_alv789_qa.py:266` imports `get_holiday_list_for_employee` from `hrms.hr.utils`. That file only passes the name on; it does not define it. `python3 scripts/check_app_integrity.py` says `FAIL - 1 problem(s)` on this branch and `OK` on an export of `origin/dev`. `ci.yml:115` runs the same command and it blocks.
*Fix:* import it from `erpnext.setup.doctype.employee.employee`, where `hrms/hrms/hr/utils.py:34` gets it.

**R2. A locked day is a dead end on the phone form. Proven in jsdom and by reading.**
- *Input:* an Absent day with no scan and a shift, marked by hand or on a final slip. `day_sheet` sends `blocked` and also `no_punch: true` (`punch_fix.py:957`, which does not look at `blocked`).
- *What happens:* `acAtMode` (`portal.js:8204`) reads only `no_punch`, so it shows the boxes. My probe with `blocked: "hand"`: 2 pickers, 0 calls sent, "Add when you came in and when you left." With times, `punch_fix.validate` refuses through `day_state`.
- *Why wrong:* the server still accepts the no-time request there, and `test_what_was_allowed_before_is_still_allowed` proves it. The notes promise "a hand-marked, final-slip ... day keeps today's behaviour". The page breaks that promise, and no DOM test for this slice uses a locked day.
- *Fix:* in `acAtMode`, return `"none"` when the loaded day sheet has `blocked`. Add one DOM test. The manager's page is not told a day is locked; there the server's sentence is clear and other reasons work, so that part can stay (P3).

### Fix in the same round (P2)

**R3. A lost connection says nothing. Proven in jsdom.** Meera fills both times on a weak signal and presses the button. The spinner goes and no words appear. In `acSubmit`'s `catch`, the box beside the button is filled only for a server answer, and this slice turned the pop-up off whenever times are sent (`if (!times) toast(...)`, `portal.js:8390`). My probe: timed request, no pop-up and an empty box; request with reason Other, "We could not reach the office."
*Fix:* skip the pop-up only when the box was filled.

**R4. HR's card says Present, then the day becomes Work From Home. Proven.** `punch_fix.card` (`punch_fix.py:1161-1168`) shows the status from `outcome`, which never reads the reason. `apply` (`:1892`) then writes Work From Home. The approved prototype's HR scene shows "9:30 AM to 5:45 PM - Work From Home - 8h 15m - paid". The design says the card needs "no change", the tester did not compare that scene, and nobody listed the difference. Hours and pay are the same; the word HR approves is not the word stored.
*Fix:* one small helper that gives the final status, used by both `card` and `apply`, and one test that compares the card with the stored row.

**R5. The form can promise the wrong approver. Proven by reading and in jsdom.** Where the company rule is Manager only, a timed request is stamped Manager then HR (`attendance_levels.py:140`). The form (`portal.js:8137`, `:8173`) still uses the no-time wording, `acState.data.route`: "Nothing changes until Asha Verma says yes." The right words are already sent to the page as `route_punch` and used by Add missing time.
*Fix:* use `route_punch` for the grey line, button and pop-up while the boxes show. Which companies use this rule: not checked.

**R6. The employee is not told at once when a manager adds hours. Proven by reading, not run.** For a Held-day fix, `raise_for_report` calls `tell_employee` straight away, but only `if held:` (`attendance_correction.py:3159`). The new path leaves `held` empty, so nothing is sent. The next morning `_repair_told` (`held_reminders.py:238`) finds the request and sends "Your supervisor added 9:40 AM ... HR will decide", with only the first time, and even if HR has already decided. It runs only where the held reminders are switched on. The owner asked for "same as absence regularization".
*Fix:* tell the employee at filing, with both times, or leave these requests out of the morning job. **Owner to choose; I recommend telling them at filing.**

**R7. Rebase needed. Proven with `git merge-tree`.** One conflict, `scripts/run_dom_tests.js`. The count must become 84. `portal.js` merges by itself; the merged file has not been tested.

### Can ship if written down (P3)

- **R8. The file box follows the wrong setting on a timed request.** It is labelled from `proof_fix`, while the server uses the missing-time setting. With only the missing-time setting on, the box looks optional and the send is refused in words. With only the other one on, it looks required and is not. The day sheet already carries `proof_required`. Proven by reading.
- **R9. The manager's own approval row shows only the first time**, "Asks to add: In 9:40 AM" (`attendance_levels.py:802`, `portal.js:8805`). ALV-770 left it so; away requests now reach it too under the two manager rules. Proven by reading.
- **R10. Night shift, before the day sheet loads:** arriving 9:45 PM for a 10 PM shift reads "You left before you came in". It corrects itself when the sheet loads. If the sheet never loads, the person is stuck. Proven in jsdom.
- **R11. "Not right" loses the Work From Home label.** If Meera corrects the times her manager sent, her replacement becomes "Forgot to Punch In" and the day ends Present. The impact analysis section 10 accepts this, but it was not one of the 14 decisions, and it cuts across decision 10. Owner to accept. Proven by reading.
- **R12. The test patch is wider than it needs to be.** See the next section.

P4: the comment above `acAtRender()` in `acPfPaint` now sits apart from the code it explains. The notes say the four names live in two places; there are also the literal list in `acPfPaint` and the ones inside `held_day.RANGE_REASONS` and `BK_SIX`.

## Is the test-fixture patch safe?

**Yes, safe, but wider than its name. Proven by reading.** `predated()` skips the no-time refusal only at filing; approval still runs the real check, and product code is not touched. It is undone after each test.

Two limits. It also switches off the older ALV-770 refusal for missed-punch reasons, which this slice did not need. And it sits in `ProofCase.setUp` and `CorrectionCase.setUp`, so every test built on those cannot notice a fault in the filing refusal. The refusal is covered by the ALV-770 files and both new files. Narrower and still enough: skip only when `doc.reason in punch_fix.AWAY_REASONS`. I did not run that version.

## The four behaviour changes in the test report

| Change | My view |
|---|---|
| Timed request under Manager only goes to HR too | Right: typed hours should reach HR. The words on the form are wrong (R5) |
| Timed request on a day off is accepted | Same path as a missed punch. Extra-pay effect on a day off: not checked |
| Old waiting no-time requests still approve, with 0 hours | Matches decision 12. Those days stay a known gap (decision 13) |
| One time on a Held day keeps the chosen reason | Only a direct call can do it; the page never sends it. Harmless |

## Callers and reach

| Changed function | Callers I found (tests left out) | Result |
|---|---|---|
| `raise_correction` | `portal.js` `acSubmit`, `next-time.js:36`, `raise_for_report` | New argument is last and optional. `next-time.js` gets the refusal as text |
| `raise_for_report` | `portal.js` 3 places, `held_team.py:310` and `:507` | Bulk sends no times, unchanged |
| `_no_time_on_no_punch_day`, `refuse_no_time_on_no_punch_day` | `validate`, `before_submit` | Both pass the stage |
| `_hr_on_a_no_scan_day`, `_in_order`, `_keep_to_what_can_be_added` | `validate` | Fine |
| `apply` | `hooks.py:298` | See R4 |

`alvoraa_goals` and `hrms/hrms` Python: no file names `punch_fix` or `attendance_correction` (grep). The pay engine gets only "is it Absent" and "is it On Leave" from the status, plus a Half Day check, so the Work From Home label does not change pay (`payroll_rules_apply.py:850, 915-916`).

Personas: **Employee** gets the feature, with R2, R3, R5. **Manager** gets the same boxes for direct reports only. **HR** decides, and the raiser cannot; R4 affects what HR reads. **CXO** has no new screen, and Work From Home days keep counting.

## Requirement and decisions

| Item | State | Evidence |
|---|---|---|
| Four reasons take two times; day Present with hours after approval | Met | `_away_time_fields`, `apply`; tests read, not run by me |
| Manager does it on their behalf | Met, except notice (R6) | `_hr_on_a_no_scan_day` |
| 1 times a must | Met; over-reaches on locked days (R2) | `_no_time_on_no_punch_day` |
| 2 to 7, 9, 12, 14 | Met | read |
| 8 no shift unchanged | Met | `acAtMode` needs a shift |
| 10 Work From Home kept | Partial (R4, R11) | `apply` |
| 11 late marks as a missed punch | Same code path; **no test** | read |
| 13 existing held days | Not built, by decision | - |
| Reason required on every timed request | Met on page and server | `acSubmit`, `raise_correction` |

## The seven dimensions

| Dimension | Analysis said | I found |
|---|---|---|
| Performance | Neutral | Agree by reading. 30 and 95 queries are the tester's figures, **not re-run**. Time not measured |
| Security | Neutral, one wider door | Agree. The stamp is cleared on every other door (`stamp_acting_fields`, before insert), direct reports only, HR decides. Q08 and Q09 are controls, not proof, as the tester says |
| Reliability | Improves | **Degrades on the page** until R2 and R3 are fixed; the server side improves |
| Scalability | Neutral | Agree: one person, one day |
| Maintainability | Neutral | Slightly worse: more copies of the reasons and of the test patch |
| Data integrity | Improves | Agree, apart from the card and stored word (R4) |
| Privacy | Neutral | No new field. The morning notice (R6) was not traced in the analysis. "No log line carries a name, time or reason" is read, not tested |

**Compliance cannot be fully reviewed.** This slice has no product brief, no `01c` security and privacy requirements and no functional spec. I used the owner's 14 decisions instead. Counsel has not been asked about self-typed working time.

## What to delete

1. The six inner `with predated():` blocks, four in `test_attendance_proof_103.py` and two in `_103_b.py`. Every class there builds on `ProofCase`, whose `setUp` already does it.
2. The copied patch in `test_attendance_correction.py`; import one helper. Five test files now carry their own version.
3. `say.replace(/<[^>]+>/g, "")` in `acSubmit`: every sentence there is already plain text.
4. The literal list of four reasons in `acPfPaint`; use `AC_AWAY4`.

Nothing in the feature itself is over-built: no new DocType, field, setting, hook or patch. My own subtract pass removed a second worked example and three wording nits.

## Done well

- Reusing the ALV-770 path means the preview, approval and undo are one piece of code.
- Refusing at filing only, so nothing already waiting gets stuck.
- Out before in is refused in words, not quietly swapped.
- The engineer deleted a guard after a break test showed it did nothing.

## Built screens against the approved prototype: yes or no for each

| # | Difference | My advice |
|---|---|---|
| 1 | Manager's reason list on one day is the full list, not the four | Yes |
| 2 | Manager's Last day is a date box, not a drop-down, and the line shows the year | Yes |
| 3 | New boxes start at AM / AM as drawn; Add missing time starts at PM | Yes |
| 4 | Hidden names for screen readers | Yes |
| 5 | The page's own proof check is skipped when the boxes show; the server says it | Yes, after R8 |
| 6 | Several days also shows the older long line and a count of Absent days | Yes |
| 7 | Manager's blue line, and the button for several days, use today's product words | Yes |
| 8 | Night shift before the day sheet loads uses the shift start (R10) | Yes |
| 9 | File box is the real one, where the prototype had a placeholder | Yes |
| 10 | **New:** HR's card says Present for Work From Home; the prototype says Work From Home | **No, fix (R4)** |
| 11 | **New:** "Please choose a reason." and the manager's "Write a reason so HR can decide." are pop-ups; the prototype puts both beside the button | Yes, today's behaviour |
| 12 | **New:** after sending, the day closes and the month reloads; the prototype goes straight to the waiting view | Yes, today's behaviour |
| 13 | **New:** the manager's message after sending is longer: "Sent to HR. HR decides. Meera will see it in their own list." | Yes |
| 14 | **New:** at a company with a manager rule, the button and grey line name the manager | Yes, after R5 |
| - | Reason required on a timed request | Already accepted, 24 Dec |

The tester's other two items are not differences: the prototype also skips the window check for a manager, and how the page decides "no scans" is not something a person sees.

## Confidence

**Ran myself:** `check_app_integrity.py` on both trees; the two new DOM files (38 and 40 checks, 0 failed); my own jsdom probe for R2, R3, R4, R5 and R10; `git merge-tree`.

**Read:** the product diff in full, the functions around it, the fixture changes, the prototype and the slice documents. The two new Python test files I read in part: the engineer's opening half and all test names.

**Not checked:** any Python test (needs the bench), so every Python count here belongs to the tester; the whole app suite, which nobody has run; a real phone or browser; the merged code; how many real days are hand-marked with a shift; company settings on dev or production; screen reader and Hindi.
