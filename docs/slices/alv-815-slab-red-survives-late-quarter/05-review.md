# ALV-815 — senior architect review (CLAUDE.md §2 step 5)

**Verdict: SHIP WITH FIXES.** The three lines of logic are correct against the approved rule — I re-ran the engine myself and both of your two people come out exactly as you asked. Two things must be settled before release: one wrong sentence that HR reads in Desk, and the fact that the stored records of the affected past days will keep saying "no red" while the salary report charges one.

`SHIP WITH FIXES` is not deploy permission. You decide.

---

## What I read and ran (so you know where I looked)

Proven, all of it:

- Worktree `/Users/mac/hr-app/.claude/worktrees/alv-815-slab-red-survives-late-quarter`, branch `slice/alv-815-slab-red-survives`, HEAD `6dd09ea3`.
- `git fetch origin dev`: `origin/dev` is still `f8ad2925`, merge-base is `f8ad2925`. **Exactly one commit on top, nothing of anybody else's came in.** 7 files changed: 2 production Python, 1 line of `portal.js`, 2 test files, 2 docs.
- Read in full: `00-impact-analysis.md`, `03-implementation-notes.md`, the whole diff, `payroll_rules.py` lines 85-100 / 291-313 / 930-1075, `day_marks.py` 230-335 and 397-404, `attendance_waiver.py` 400-450, `payroll_rules_apply.py` red-field lines, `portal.js` 13790-13990, both test files.
- **Tests I ran myself** (throwaway container on the `dev-52f54cf` image with this worktree mounted, so the code under test is `/src`, which I printed to prove it): `test_shift_hours_alv326` **34 OK**, `test_payroll_rules` **87 OK**, `test_overtime_091` **28 OK**, `test_leave_063_engine` **23 OK**.
- `scripts/check_app_integrity.py`: 1375 checks, OK.
- My own probe of the engine and the card on four different band tables (not just DTC's).

**Not run by me, so unverified:** every database test, including all of `test_day_marks` (the card tests). I have no bench site. The engineer reports 52+2 OK; I am restating that, not confirming it. I started the DOM suite (`scripts/run_dom_tests.js`) and stopped it after about 12 minutes without a result — **treat "82 run, 0 failed" as the engineer's figure, not mine.** It does not matter much here: I grepped, and **no DOM test asserts the sentence that changed**, so that string is proven by reading only.

**Not checked:** the live DTC figures (18 days, 15 people, Rs 2,300) and "0 Salary Slips on DTC". Those come from the coordinator's SELECT. I have no production access from here and would need the Tailscale SSH session to confirm them.

---

## One worked example, before and after

Shift 10:30 AM – 8:30 PM, 600 minutes. Grace to 10:36. The quarter line is 11:00. Both people are made up.

**Ravi** — walks in at 11:01, leaves at 8:30 PM.

1. He is 31 minutes late, so the arrival costs a quarter.
2. He worked 569 of 600 minutes = 94.8%.
3. That lands in the 90–98.9% band, which takes no quarter of its own but does carry a red.
4. The band took nothing, so its red would be a second charge for the same late walk-in. It is dropped.
5. **Result: 1 quarter, no red. Exactly as today.**

**Meena** — walks in at 1:49 PM, leaves at 10:01 PM.

1. She is 199 minutes late, so the arrival costs a quarter.
2. Only shift hours count, so she is credited 1:49 PM to 8:30 PM = 401 of 600 minutes = 66.8%.
3. That lands in the 65–68% band, which takes **its own** quarter and carries a red.
4. Quarters: the bigger of 1 and 1 is 1. Never added.
5. **Result: 1 quarter and 1 red. Today she gets 1 quarter and no red.**

I ran both through the real engine. Ravi: `pct 94.83, quarters 1, reds 0`. Meena: `pct 66.83, quarters 1, reds 1`. **Proven — this is your rule, exactly.**

| Who | Today | After this change |
|---|---|---|
| Over 30 min late, band takes no quarter (Ravi) | quarter, no red | the same |
| Over 30 min late, band takes quarters and has a red (Meena) | quarter, no red | quarter **+ 1 red** |
| 7–30 min late (arrival red) | 1 red | the same |
| Late in **and** early out, no-quarter red band (two-red rule) | 2 reds | the same — 2 reds |
| On time | the band alone decides | the same |
| Contract and other no-marks staff | 0 reds | 0 reds |
| HR configuring the rule in Desk | reads a correct help sentence | **reads a sentence that is now wrong** (Major 1) |
| The 18 past days already on record | screen says no red | **screen still says no red, report charges one** (Major 2) |

---

## The approved rule, point by point

| Your rule | Met? | Evidence |
|---|---|---|
| 1. Quarters stay `max(arrival, band)`, never added | **Met** | `payroll_rules.py:311` still `max(1, band_quarters)`; the quarters half of the return is untouched. Meena: 1 and 1 → 1, proven in my run. |
| 2. The arrival red (7–30 min) unchanged | **Met** | `payroll_rules.py:312-313` untouched. `test_alv815_the_arrival_red_is_unchanged` pins both shapes. My run: in 10:50 out 20:30 → `(0 quarters, 1 red)`. |
| 3. The band's red survives only where `quarters_off > 0` | **Met** | `payroll_rules.py:311`: `return max(1, band_quarters), 1 if band_red and band_quarters > 0 else 0`. Proven on four table shapes, including one where the no-quarter red band is **not** at the top (rows 0-30 q3, 30-40 q0+red, 40-100 q0): at 34.8% the engine gives 1 quarter, 0 reds. So the new condition is not tied to DTC's table shape. |
| 4. The two-red rule not touched | **Met** | `payroll_rules.py:1043` still reads `and late != "quarter"`, byte for byte. My run: in 10:40 out 20:10 → `(0, 2)` with the two-red sentence. `test_alv815_the_two_red_rule_is_as_it_was` covers all three shapes, including the one that matters most — late quarter plus early out in the no-quarter band stays at **0** reds. |

**Every caller of `charge_for`, grepped and checked (proven, 3 of them):**

| Caller | What it gets now | Correct? |
|---|---|---|
| `payroll_rules.py:1016` (`evaluate_day`) | quarters and the new red | Yes — this is the change. Note it passes the **post-doubling** quarters; since a special day multiplies 0 by 2 and still gets 0, the red answer is identical either way. I checked the doubled path by hand: Meena on a special day → 2 quarters, **1** red. Reds are still never multiplied. |
| `payroll_rules.py:1021` (what the doubling added) | `[0]` only, the quarters | Yes — the red is not read. |
| `day_marks.py:273` (`_ladder`, the Your-day card) | quarters and the new red | Yes, and it is now the only place the card decides. See below. |

**`_judge_other_half` (half-day leave): unaffected, proven.** It never calls `charge_for`; `payroll_rules.py:744` takes the red straight from `row.raises_red`. And there is no late charge at all on a half-day-leave day (the D4 rule), so ALV-815 cannot reach it. Its docstring is still true.

**The card and the engine agree — I checked this, not just the engineer's note.** For DTC's 12-row table with a late quarter, the card shows red windows at 17:31-17:48 (65-68%), 15:01-15:24 (40-44%) and 13:01-13:24 (20-24%), and nothing on the 4-quarter rung. The engine charges a red in exactly those three bands and nowhere else. The 90-98.9% window, which used to be the one that could show a red the payslip would not give, is correctly gone. The fix in `_ladder` is right: for `late == ""` the new `bool(reds)` is arithmetically the same as the old `bool(r.raises_red)`, and for `late == "red"` the old special case is deliberately kept, because `charge_for` returns 1 red for every band in that case and using it would paint a red window on all of them. Proven by reading and by running the ladder both ways.

---

## Findings, worst first

### Major 1 — P2. HR reads a sentence in Desk that is now false

**File:** `alvoraa_portal/alvoraa_portal/alvoraa_portal/doctype/alvoraa_payroll_rule_set/alvoraa_payroll_rule_set.json:128`

The help text under *Late Quarter After Minutes* still reads:

> "Past grace and up to this many minutes after shift start: 1 red. Later: at least a quarter of a day **and no red**. 0 switches the rule off, and the slab table alone decides."

**Inputs / state → what happens → why it is wrong:** an HR Manager opens DTC's Alvoraa Payroll Rule Set to check what the 30-minute line does. The field says a late arrival past 30 minutes costs a quarter **and no red**. After this change, Meena's day costs a quarter **and a red**. The HR Manager answers the employee's question from the field help and gives the wrong answer. This is the one sentence the security-review rule on `payroll_rules.py:1026` exists to prevent — words that hide a red that was charged — and it is the only copy of the old sentence left anywhere in the app. I grepped: every other copy is in the slice docs, which are a record, not a screen.

The implementation notes say this was left alone because "changing it needs a migrate, which was ruled out for this change." **That reason does not hold, and the source settles it:** `.github/workflows/deploy.yml:167` sets `migrate=true` for every branch deploy, including dev. And the repo already does exactly this two-line change — commit `f7752de4` is literally "bump the rule set's modified so migrate adds the column", and `99cfc7eb` ("help text says the standard is 180") changed a description on this same file and bumped `"modified"` with it.

**Smallest fix (two lines, same file):** change the description to "Past grace and up to this many minutes after shift start: 1 red. Later: at least a quarter of a day. Being late adds no red of its own; the band's own red stays only where the band itself took quarters. 0 switches the rule off, and the slab table alone decides." and bump `"modified"` so migrate picks it up.

### Major 2 — P2. On the 18 past days the screen and the pay will disagree, and 13 of them can no longer be disputed

Not a code defect. A release condition, and it needs your word in writing.

**The mechanism, traced end to end (proven):**

1. The salary report and the daily report work each day out **live**: `payroll_slip.py:157` calls `judge(r, ctx)` for every row, which runs the new rule. So a November day is charged the new red the moment the code is live.
2. The employee's attendance month and the waive-off buttons read the **stored** count: `attendance_waiver.py:412` fetches `alvoraa_reds` from Attendance, and line 435 builds the day from it. Nothing re-judges.
3. The stored explanation is also frozen: `payroll_rules_apply.py:1015` writes `alvoraa_rules_why`, and on those 18 days it still carries the old sentence **"No red: the late quarter replaces the band's red."** Anyone opening the Attendance record in Desk reads that while the report charges a red.
4. The waive-off cutoff is counted from the attendance date (`attendance_waiver.py`, `waive_days(company)`, default 10 days). A red created in late December on a November day is **already past its window**. The impact analysis counted 13 of the 18 as out of window.

So: a red appears in December's salary report, the employee's screen says there is no red, the record's own "why" says there is no red, and for 13 days there is no button to ask about it.

You were shown both facts (§2 and §4 of the impact analysis) and chose to include past days. I am not reopening the decision; money has not moved, because DTC has produced no salary slip from Alvora. But three things need an owner before release:

- **Reprocess the affected employees** so the stored reds and the stored "why" match the report. This is a production write and needs your word. The preview shows **Rs 0** for this change because its money column counts quarters only — read the red columns, not the total.
- **Decide what happens to the 13 out-of-window days.** Either HR waives them centrally, or someone accepts that they stand without a route to dispute. There is no mechanism to reopen a window.
- **One must-know question is still open.** §6 of the impact analysis says "compliance degrades — adds a red on past days where the screen said no red. A question for counsel; I do not decide it." Your answer of 25 December ("November pay never went out from this system") settles whether a *payment* is being reversed. It does not settle whether a *verdict already shown to the person* can be changed without telling them. If counsel says it cannot, the fix is to tell the 15 people and reopen the window for those days. **I am ranking this P2, not a blocker, because no pay has left the building** — but it is provisional until someone answers.

### Minor 1 — P3. On a differently shaped band table the card can hide a second red window

**File:** `day_marks.py:278-285`

**Inputs / state → what happens → why it is wrong:** take a rule set shaped like `(0-40%, 2 quarters, no red), (40-50%, 1 quarter, red), (50-60%, 1 quarter, no red), (60-70%, 1 quarter, red), (70-100%, 0 quarters, no red)`. Under a late quarter every band from 40% up costs 1 quarter, so they merge into one card rung, and the merge keeps only the **lowest** red window — each lower red band overwrites `top["red_from"]`. I ran it: the card shows one window, 15:01-16:00. The engine charges a red at 69.8% too (`out 18:00 → 1 quarter, 1 red`), and the card says nothing there. Somebody leaves at 6 PM believing it is safe.

Three reasons this is a Minor and not worse, all proven:

- **It is not new.** The same table with nobody late (`late=""`) hides the same window. This is the one-window-per-rung design in `_ladder`, there before ALV-815.
- **It cannot happen on DTC's table.** I walked all 12 rows: each merged rung holds exactly one red-raising band (20-24 at 3 quarters, 40-44 at 2, 65-68 at 1), and the fourth red band, 90-98.9 with no quarters, is now correctly silent.
- No other tenant has a rule set at all, per the impact analysis (not re-checked by me).

Smallest useful response: a sentence in the `_ladder` docstring saying the rung keeps the lowest red window and that a table with two quarter-charging red bands inside one cost step would hide the upper one. Do not build a multi-window rung for a table nobody has.

### Minor 2 — P3. No test covers the new red on a special day

I checked it by hand and it is right: Meena on a doubled special day gives 2 quarters and **1** red — the quarters doubled, the red did not. Nothing in the suite pins it, so a future change to the doubling block could multiply the red and every test would stay green. One extra assertion inside `test_alv815_a_band_with_quarters_keeps_its_red`, passing `is_special_day=True, double_deduction_applies=True`, closes it.

### Minor 3 — P3. The card test pins where a red window starts, not where it ends

`test_alv815_the_card_shows_a_red_exactly_where_the_payslip_gives_one` asks the engine at every `red_from` and every `leave_after`, which is a genuinely good cross-check. It never asks the engine at `red_to`, so an off-by-one at the **end** of a window would pass. The changed older test does pin one end ("17:40"-"17:57"), and I verified 17:48 for the other anchor by hand, so the code is right today. Adding `engine_reds(arrived, s["red_to"]) == 1` and `engine_reds(arrived, next minute) == 0` would make the test able to catch it.

### Nits — P4

- `day_marks.py:257` is 118 characters and wraps mid-sentence, unlike the paragraph around it. Cosmetic; the repo has no formatter, so no tool will do it.
- The one-line banner (`dayMarksLine`, `portal.js:13809`) still reports only quarters, never reds, so somebody standing inside the new red window sees "a quarter if you left now" with no mention of it until they open the card. Pre-existing, not introduced here.

---

## The tests — read, not counted

**All five new engine tests can genuinely fail, and I confirmed what each one guards by reading it against the code:**

| Test | What it would catch |
|---|---|
| `a_band_with_no_quarters_keeps_no_red` | dropping `and band_quarters > 0` — Ravi would get a red. Also pins both sentences, so the wording cannot drift back. |
| `a_band_with_quarters_keeps_its_red` | the whole change being reverted; and asserts "No red:" is **absent**, which is the security rule about the words. |
| `the_arrival_red_is_unchanged` | any damage to the `late == "red"` line. |
| `a_day_with_no_late_quarter_is_unchanged` | the plain band path, three shapes. |
| `the_two_red_rule_is_as_it_was` | the strongest one. The `("11:01 20:10", (1, 0))` row is what stops the second red creeping back in for a late quarter, and `("10:40 20:10", (0, 2))` proves the two-red rule still fires where it should. |

The engineer's break-and-watch-it-fail table lists a distinct failing test and message for each production line, including the two wording lines. That matches what I read — each assertion is tied to the line it guards. **The one I could not confirm is the card test**, because it needs a bench: `test_alv815_the_card_shows_no_red_on_a_band_with_no_quarters` calls `_ladder` directly on a 3-row table, so it is database-free in substance but sits in a `FrappeTestCase` file I could not load. I ran `_ladder` on that exact table myself and got `[(1, None), (2, None)]` — the value the test asserts. So the assertion is right; whether the file runs green is the engineer's figure.

**The changed old test is your revised intent, not a test bent to fit the code. Proven.** `test_alv326_forty_minutes_late_is_told_it_is_a_quarter` used to assert that no step on the card shows any red window — that was the direct statement of the old rule. I ran the exact day it describes: in 11:10, out 17:40 → 65.0%, band 65-68%, **1 quarter and 1 red**. The card must say so, and the new assertion says exactly that, for exactly that band and window. The only thing lost is the blanket "no window anywhere" guard, which also covered the bottom rung; that is the Minor 3 point.

**One thing worth knowing about that test file:** with DTC's table under a late quarter, every rung except the bottom one has a red window, so the "else" half of the new card test (step with no window → engine gives 0 reds) only ever runs for the 0-20% rung. Thin, not hollow — the assertion is real and would fail if that rung grew a window.

---

## The seven dimensions, against the code that was written

| Dimension | What the analysis claimed | What I found |
|---|---|---|
| Performance | neutral | **Neutral, proven.** One boolean per band. No new query, no new loop, no cache. |
| Security | neutral | **Neutral, proven.** No new endpoint, no whitelist, no `ignore_permissions`, no new field, no client-supplied value. `charge_for` is pure arithmetic. |
| Reliability | neutral | **Neutral, proven.** No new failure path; no document write changed. |
| Scalability | neutral | **Neutral, proven.** Same work per day at 10 employees and at 10,000. |
| Maintainability | improves slightly | **Agreed, and I would go further.** The card no longer decides the red for the quarter case itself — it asks the engine. That is the same bug class the `_ladder` docstring already warns about ("this module got green eligibility wrong once by working the rules out a second time"). One rule, one place. |
| Data integrity | "degrades until reprocessed" | **Agreed, and the analysis understates it by one surface.** It names the stored red count. It does not name `alvoraa_rules_why`, which keeps the old "No red" sentence on the record itself. See Major 2. |
| Compliance / privacy | "privacy neutral; compliance degrades" | **Privacy neutral, proven** — no personal data in a log, a prompt, an export or a new recipient; the reason strings carry only the person's own times, as they already did. **Compliance: I cannot discharge it.** There is no compliance-impact sub-analysis for this slice, and the counsel question §6 raises is still open. Named as a gap, not improvised by me. |

**Process note, said once.** The slice folder has `00-impact-analysis.md` and `03-implementation-notes.md` only. There is no brief, no spec with numbered ACs, no `04-test-report.md`, no security/privacy requirements and no DevOps inputs. For a three-line change to an already-specified rule that is a reasonable shortcut, and the impact analysis is unusually thorough — it carried the callers, the money, the personas and the options. But it means there are no ACs to walk, so I judged the code against your four rule points above, and the slice is **unreviewable on the formal compliance axis**.

---

## What to delete

**Nothing.** This is the cheapest rung that works: three lines of production logic, one of them a boolean, plus wording. A setting could not do it, because removing the red from a band removes it for everyone. No new field, no new DocType, no flag, no shim, no migration, no abstraction. The one thing that looks like it might be spare — keeping the separate `late == "red"` branch in `_ladder` instead of using `charge_for`'s answer everywhere — is load-bearing: `charge_for` returns 1 red for every band in the "red" case, so using it there would paint a red window on every rung. Correct as written.

I ran the subtract pass on my own review and deleted three findings I could not turn into a failure scenario: a worry about `int()` on `quarters_off` (every call site already casts), a worry about doubling flipping the new condition (0 × 2 is still 0, checked), and a worry about the band table being non-monotonic under the new rule (it is, but equally so when nobody is late — it is the shape of the band table, not this change).

## What was done well

- **The card takes its red from the engine's own function instead of re-deriving it.** That is the decision that keeps the screen and the payslip from drifting apart, and it is exactly the lesson the `_ladder` docstring already records from the greens bug.
- **The engineer found the hidden-window trap and wrote a test with a differently shaped table to expose it**, rather than trusting DTC's table. That is the habit this repo keeps paying for when it is missing.
- **The break-and-watch-it-fail table names a distinct failing test and the actual assertion message for every production line**, including the two wording lines. It is checkable, and I checked it.
- **The impact analysis volunteered the counsel question and the out-of-window waive-off count instead of burying them.** Both are the reason this is a "ship with fixes" rather than a quiet ship.
- **The two-red block was left byte for byte alone**, with a comment explaining why, and a test that proves it still fires.

## Confidence

High on the engine: I read it, I ran the real code on four band tables, and both of your people come out right. High on the callers: there are three, all grepped and read. High on the half-day path: it never touches this function.

Lower where I say so. I could not run any database test, so all of `test_day_marks` is the engineer's figure, not mine — I would need a bench with a site to confirm it. The DOM suite did not finish under me, so its 82/0 is also the engineer's figure; I stopped the run I started. The live DTC numbers (18 days, 15 people, Rs 2,300, 0 salary slips) are the coordinator's SELECT and I have no production access from this worktree — that last one matters most, because "no payment is reversed" is the entire basis for having no effective date. Nobody has traced the screens in a browser.

**Before release, in this order:** fix the rule-set field description and bump `modified` (Major 1); get an answer on the counsel question (Major 2); plan the reprocess for the 15 employees and read its red columns, not its money total; and decide what happens to the 13 days that are already past their waive-off window.
