---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-23
risk tier: 1
read at: worktree .claude/worktrees/197-absent-tile-actions, branch slice/197-absent-tile-actions, HEAD 67a06cfc
---

# 05p · PM final review: "Left?" and "Mark left" on the absent tile

**Verdict: ready with conditions.** The build does what she approved and every recorded decision is followed. Five things need her word or an owner before dev, and three more before main. Labels: **proven** (I read it in this worktree), **inferred**, **not checked**. I have no shell here: I did not run tests, did not check how far `origin/dev` has moved, and did not open a browser. Test and browser results below are the test engineer's and reviewer's, read in their reports. I recommend; she decides.

**Bad news first**
1. **The 2.5 s limit is still unmet.** Local presses took 2.75 to 4.66 s with a live session (1.50 s without). It is re-timed on dev after release (her word, 22 Dec). Over 2.5 s on dev means no main.
2. **Nobody owns "HR ticks 'notices sent' without sending them".** The security review says it needs her name and a date before dev (06 section 6). It is still "Not yet".
3. **The last two screen fixes were not looked at in a browser.** Commit 67a06cfc (Done full width, "Not now" readable in dark) came after the round-3 browser pass (HEAD da16e520). The CSS is there (`panels.css:3960, 3965`, proven). Seen on screen: **not checked**.
4. **The wrong "login stays on after Left" notes are still in the repo**: this slice's own brief line 36, and at least five older slice folders (034, 042, 060, 066, 078; proven by grep). Security review also names 194's 01c line 166 and an agent lesson (I could not find the agent file text by grep).

## 1. Persona needs

| Persona | Need promised | Result | Evidence |
|---|---|---|---|
| **HR confirmer** | Mark left on a name, with last day worked and the notices tick; reporter line; no 31-day limit | **Met** | Spec ACs 15-17, 22-29; `test_absent_197_call` 26 OK, DOM 84 checks (reports 04 round 3); `TICK` and sheet words read at `absent_without_leave.py:480`, `portal.js:13176` |
| | Tile is off unless the company switched it on; same one tick as 194, help text says so | **Met** | `SWITCH`/`HELP` `absent_without_leave.py:42-49` (proven); `_who` drops companies that are off, `:121-123` (proven) |
| | Raiser cannot confirm their own report; lone HR may mark directly | **Met** | `test_raiser_cannot_confirm`, `test_lone_hr_marks_directly` (04) |
| HR **non-confirmer** | Sees the list, no button, no reporter line | **Met** | `test_button_only_for_confirmers`, seen live (04 round 1). Does the screen tell them *who* can act: **not checked** |
| **Manager** | "Left?" opens the existing form, date empty and required; over 31 days says ask HR; row stays as "Waiting for HR" | **Met** | AC-8 to 14; seen live at 360 and 390 (04) |
| | Manager can never set Left | **Met** | Manager's button only calls `send_leaver_report`; ALV-266 tests (23 OK, 04) |
| **DTC Location Manager** | Not promised a special path | **Partly met** | Treated as a manager: Left? for direct reports only (00 section 4.2). A Location Manager sees whole-branch requests today but cannot report a person who is not their direct report; they must tell HR by phone. Whether any also holds HR User: **not checked** |
| **CXO, many companies** | Nothing promised | **Not offered, by design** | `_who` refuses System Manager (`:107`, proven). CXO closes cases in Desk. A CXO without the System Manager role: **not checked**. Fine for this slice; say so in the release note |
| **The employee marked** | Fair line while a report is open; no new screen | **Met, thin** | 089 line unchanged (AC-61). Once Left the login is off and they cannot dispute on the portal. The product tells them nothing. See section 3, psychology |

## 2. Spec and decisions followed

All 68 ACs trace to code or test except the ones below (04 section 4; 05 section 7). Her recorded decisions, each checked against a document:

| Decision | Followed? |
|---|---|
| 21 Dec: manager's press asks HR, HR marks left directly | Yes |
| Counsel: hold salary dropped; per-company opt-in, off by default; HR confirms each case; tick; who and when logged; last day = last day worked | Yes. Note written before the save (`:608-613`, read by security review). Hold: no code |
| 21 Dec design: store name off phone rows, 31-day sentence says ask HR, date empty, no Undo, note not a new log | Yes |
| 22 Dec D1-D4 and N1-N3 | Yes (05 re-review: R1, R2, F1 closed; D1 chained-traceback nit closed) |
| Keep reporter's **full name** (22 Dec) | Yes. No longer a difference |
| Run the browser pass (22 Dec) | **Mostly run** (rounds 2 and 3). 200% text was a 720 px stand-in, not real zoom. Screen reader was the accessibility tree only. Shift+Tab not pressed |
| Re-time on dev after release (22 Dec) | Open by design |

**Open spec differences (all small):**

| Difference | Needs her yes? |
|---|---|
| Manager sheet says "You are reporting: Anil." until a day is chosen (prototype had a date) | No. Follows her own empty-date decision. Tell her in one line |
| Sign-in clause and "Wrong person? In Desk..." sentence | No. Approved by her (Q2, N3, design decision 4); the prototype is stale |
| Manager's Left? sheet keeps two equal buttons | No. Prototype draws it "as built" (05 re-review) |
| Sheet 560 px at all sizes; tile and rows 3 to 11 px taller than drawn | **Ask once.** Small, but prototype parity is her rule. AC-7 stays partial: the 1440 px height was measured (346 and 326 px) but not against the prototype's own row mix |
| Done button full width, "Not now" colour: fixed in code, **not seen** | Needs one quick look, not her yes |
| Light-theme side effect: rule `#lv-host .pfx-acts .btn:not(.btn-primary)` (`panels.css:3960`) now gives 089's own Cancel a border too | **Inferred, not seen.** A small look change on an existing 089 screen. Mention to her |
| AC-47 (double press) and AC-51 (mid-save commit) are scripted or proxy tests, not lasting repo tests | Accepted as debt; security says fix before main |

## 3. Scenarios no test or spec line covers

### Cross-functional impact

| Scenario | Effect, size | Label | Recommend |
|---|---|---|---|
| **Wrongly marked person comes back** (the brief's own "turn up" case). Desk re-save to Active turns the login on, but phones and biometric codes stay blocked | Large for that person: punches lost without anyone noticing. Success sheet explains Desk, not the codes | inferred (brief 01d table; `field_checkin.py:1239-1262` per brief) | Log a ticket for "restore after wrong Left". Add one line to the release note. Confirm the ticket exists: **not checked** |
| **Leaver is a manager.** Count check refuses with a nameless sentence. HR must find the reports in Desk | Medium: HR is stuck on a sentence with no next step | proven (AC-41, 00 section 3b) | Ticket: say where to look. Do not build a screen |
| **Backdated last day.** The next slip is cut at that day; slips already submitted are not touched. Sheet says nothing about slips | Medium, pay | proven for slip date (`payroll_slip.py:278-284`); not run | Accept. One line in HR's rollout note |
| Leaver has an open loan advance, assets, goals or appraisal | Not touched by Left hooks | **not checked** (loans: counsel said no deduction before payment) | Ask engineer to check the loan case before main |
| Org change mid-flow: reporting manager transferred or leaves after reporting; company switch turned off after a report | Report stays open or orphaned; small | inferred | Accept |
| Retention clock now starts at the last day worked (earlier than formal close) | Small today, deletion is off | proven (02 15.5) | Counsel decides before deletion is ever switched on |

### Persona usage bias

| Scenario | Effect, size | Label | Recommend |
|---|---|---|---|
| **HR with 26 names ticks the same sentence 26 times.** Tick fatigue; the tick becomes a reflex | Medium: counsel's whole safeguard weakens | inferred | Accept, with her named as owner of the residual risk. No bulk (already refused) |
| HR who skips the portal and sets Left in Desk: no tick, no note | Medium: the safe door is the longer one | proven (Q3, accepted 22 Dec) | Tell HR in rollout. Revisit if Desk Lefts outnumber tile Lefts |
| Phone-only Hindi-first manager reads "Left?" | Small to medium: two meanings, English only | inferred | Hindi is ALV-462; no change here |
| Manager of 40: three rows then See all 25 at a time; ten reports an hour (089 limit) | Small | proven (04) | Accept |
| Slow press, 10 s give-up: sheet stays, list is stale, "Check the list before trying again" | Small | proven (04 finding 1) | Accept; look again if dev presses are slow |
| Month-end: a handful of presses, each a whole-site cache clear | Small | inferred (07 section 8) | Accept |

### Persona psychology

| Scenario | Effect, size | Label | Recommend |
|---|---|---|---|
| **The employee finds out by being locked out.** Login off at once; only the existing 089 line, and only if a manager reported first. Counsel item 10 (see and dispute before an exit step) is met by checks, not by a window | **Large, and the honest front-page risk.** The system decides nothing, but a person can lose access with no word from the product | proven (02 sections 15.3, 15.6) | Do not switch on at any tenant until counsel accepts this and the employer's notice process is in place. Not a build change |
| **HR feels the tick is their legal exposure** and avoids the button, or ticks to be safe | Medium: either way the control degrades | inferred | Say in the rollout note what the tick records and what it does not |
| Manager reports someone they dislike, or clears their own list | Small: row stays, HR sees who asked, HR can decline | proven (AC-4) | Brief's kill rule (HR declines over half) has no counter. Count the declined ToDos by hand after a month; do not build |
| HR pressured by a named manager on the reporter line | Small | inferred | Accept |
| Colours and words: green only for success, red only for errors, no ageing, no counts | Good | proven (AC-21) | None |

## 4. Open items

**Before dev (her word or an owner):**
1. Rebase onto `origin/dev`. At 23 Dec review it was 76290e84 (slice 199). One conflict is expected, in `scripts/run_dom_tests.js` (count becomes 78). Read the incoming diff aloud. Dev's present position: **not checked by me**.
2. Run every CI group on an empty site before the push (memory, 21 Dec). Only touched modules have run.
3. Name an owner and date for "HR ticks without sending" (06 section 6).
4. Decide on W1: Frappe's own crash record keeps local variables and can hold a name (app-wide, inferred, not run). Suggest a separate ticket.
5. One short browser look at the last two CSS fixes; or accept in writing that 200% zoom and a real screen reader were stand-ins.
6. Correct the wrong "login stays on" notes (the brief first).

**Before main:**
1. **2.5 s re-time on dev**: four presses (two with a live session) and the next Home load, every one under 2.5 s, none averaged (07 section 6). It changes dev data, so ask her at the time. Over the limit means a new decision from her.
2. **194 is not on main**: the main release is 194 + 197 + about 67 commits with two DocType changes. Needs the migrate rehearsal on a copy (07 OPS-14) and the previous `prod-` tag written down (OPS-15).
3. Real-request tests for SEC-6 (c), SEC-7 and SEC-8 (security's temporary debt). After release, the count of Left people whose login is on (OPS-11), once a day for a week.

**Before any tenant switches it on (not a build gate):** counsel's answer on "notices recorded, not checked" (N6); the employee privacy notice line; a dispute path before an exit step. Memory says DTC has no mailbox and an English-only portal: this affects how an employee would hear.

## 5. Thriving-workplace lens

- **Engagement:** a manager is no longer stuck holding a name they cannot close. No effect on recognition.
- **Collaboration:** manager and HR see the same name with one visible hand-over ("Waiting for HR"). Good.
- **Inclusiveness:** English only; phone buttons 44 px; the marked employee, who is locked out, has the least voice. This is the weak spot.
- **Transparency:** HR sees who reported; the employee sees only the 089 line. No ranking, no scoring, no surveillance feature. Nothing prohibited was built.

## 6. Success measure

The brief has kill criteria but no success number. Suggest, after the first month on one tenant: how many closes came through the tile vs Desk; how many manager reports HR declined. Baseline unknown, measure first. By hand from existing records. Build nothing for it.

## Subtract pass

Removed from my draft: a second table of the 68 ACs (04 and 05 have it), a repeat of the security findings M1 to M5, and a "build an Undo" suggestion (her decision 4 refuses it). Nothing else.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| Who owns the "ticked without sending" risk, and from what date? | Surbhi | dev |
| Accept the small prototype gaps (560 px sheet, heights, 089 Cancel border), or ask the designer to close them? | Surbhi | nothing |
| Deal with W1 (Error Log locals) by ticket, or accept? | Surbhi | nothing |
| Does the "restore after wrong Left" ticket exist? | Surbhi | the release note |

## Assumptions

- `[ASSUMPTION]` The test engineer's and reviewer's reported numbers are right (not re-run by me).
- `[ASSUMPTION]` Dev has not changed the files this slice touches since 76290e84.
- `[ASSUMPTION]` Counsel's answers of 21 Dec still stand as written.

## Kill criteria

Stop and re-decide if: dev presses stay over 2.5 s (her rule); counsel rejects recording the tick without checking letters; HR declines more than half of manager reports in the first month; or any Left person is found with a working login after the first week of use.
