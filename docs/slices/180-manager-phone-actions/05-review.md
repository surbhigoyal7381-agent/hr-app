# 180 - Senior architect review (`/slice-build` step 5)

**Verdict: BLOCK.** The review block now replaces the whole card body. But the server puts a review in the manager's month reply the moment a person reaches the limit. So on real data the manager loses **Raise it with HR**, the **Undo** for the third mark, and, for a whole month, **Mark grooming red** for anyone whose last-month review is still open. The tests did not catch this because they feed the card a reply shape the server never sends.

This is advice. Surbhi decides whether the slice ships. `BLOCK` means "fix first". It is not a judgement on the rest of the build, which is careful and mostly right.

- **Where I looked:** worktree `/Users/mac/hr-app/.claude/worktrees/180-manager-phone-actions`, branch `slice/180-manager-phone-actions`, head `d28770b61`, base `origin/dev` `f16977dbc`. Diff `git diff f16977dbc..d28770b61`. Python ran on `a180-bench` / `a180-db` / `a180-redis`, site `a180.local`. Its mounted export matches the worktree for every Python file (`diff -rq`; the only difference is one JS test file, which bench does not run). I started the containers and stopped them again. I touched no other container.
- **Incoming work:** `git fetch` shows one new commit on `origin/dev` since the base: `e33b3f6dc` (ALV-684, by another session). It changes only `test_advance_opening_174.py` and touches no file in this slice. The branch needs a rebase before any push.
- **Labels:** **Proven** = I ran it or read the line. **Inferred** = drawn from what I read. **Not checked** = I did not look.

## 1. Blocker

### B-1 (P1). The review block hides the card's actions on the server's real replies

**File:** `portal.js:19004-19007` (`gcPaint`). When `g.month.review` has any entry, `gc-a` and `gc-b` are emptied. Those two hold every button the card has (Mark, Undo, Raise) and the "Raised with HR" line.

**Why the review list is almost never empty when an action is due (Proven, server read and run):**

- `flag_for` (`grooming.py:665-703`) raises the review flag **at the mark that reaches the limit**. `_raise_states` (`grooming.py:~1300`) uses the same `_raise_point` to decide `raise.can`. So "at the limit, can raise" and "review pending" are always the same moment.
- `month_lines` (`grooming.py:1425-1431`) also adds **last month's** pending flag, marked `carried`, to the current month.
- I ran a probe test on `a180.local` (a throwaway file in the mounted export, deleted afterwards, never in the repo). It used the 066 fixture: Kiran, with manager Ravi.

| Fixture state | `today()` row for Ravi | `month(employee=Kiran)` review for Ravi |
|---|---|---|
| 3 marks this month | `why_code=R12`, `raise={'can': True}` | `[('pending','max')]` |
| after Ravi raises it | `raise={'can': False, 'raised_on': 'Wed 16 Dec'}` | `[('pending','raised')]` |
| 0 marks this month, 3 last month | `can_mark=True` | `[('pending','max', carried=True)]` |

**What happens (Inferred from the table above plus `gcPaint`; every step is a line I read):**

1. **Dev reaches the limit.** The card should show the limit sentence and **Raise it with HR** (AC-22). Instead it shows only "HR will talk to Dev about it. You do not need to do anything." Raise it with HR, a live 066 feature that used to sit on Whole team, now works only when the month call **fails** (AC-29). No other screen opens the raise sheet: `gcRaise` is its only caller.
2. **The manager marks Dev's third red today.** The flag rises on that mark, so the reload hides **Undo** (AC-20, AC-34). The focus step at `portal.js:19537` finds no `gc-undo`.
3. **After a raise:** "Raised with HR on …" (AC-23) is never drawn. After the raise the keyboard does not land on that line (AC-35).
4. **Rohit hit the limit in November and HR has not recorded the review.** For all of December the card shows only "Grooming review pending (November)" and **no Mark button**, even though the server says `can_mark=True` (AC-15). The old Whole-team list was the manager's only other place to mark, and this slice deletes it.
5. **After HR records a review before any raise** (Z16, `after_raise=False`), the manager may still raise once. That button is hidden too (Inferred from `_raise_verdict`, `grooming.py:807`, which does not look at reviews).

**Why it is wrong:** AC-15, AC-20, AC-22, AC-23, AC-34 and AC-35 are agreed criteria, and they fail on the replies the server really sends. The rule sits on rung 3 of the priority order: correctness of what the business asked for. A branch head on the shop floor cannot raise a repeat case, and cannot undo a mistaken third mark before midnight. That is the kind of fault a client meets in week one.

**How it got through.** Surbhi's decision 3 (16 Dec) was about *placement*: the review replaces the body, as prototype v3 draws it. Prototype v3 draws "limit", "raised" and "pending" as separate states. The server makes them happen at the same time. The first build put the review *under* the body, and `03` §2 item 2 says so ("a person at the limit with a pending review therefore shows the limit sentence, then the review block under it"). Nobody showed her that "replace" would remove the buttons. **This is a design gap the build exposed, not a coding slip.** So it needs her call (see §9, Q1).

**Smallest fix (recommendation, waiting on her answer):** let the review block replace the body only when the card has no action to offer. If the person has a Mark, Undo or Raise button, or a "Raised with HR" line, keep that, and show the review block in place of the limit sentence only. Never let a `carried` review replace the body: show it under the card. About 3 lines in `gcPaint`, plus tests (see M-1).

## 2. Majors

### M-1 (P1, part of B-1). The tests for AC-22, 23 and 35 use a reply shape the server never sends, and the AC-24 test encodes the fault

`portal_grooming_card_180_test.js:214-219` and `:391-398` open the at-limit and raised cards with `MONTH()`, whose `review` is `[]` (line 95). The table in B-1 shows the server never sends that pair. Lines `222-228` then feed the real pair (limit row plus pending review) and **assert** "no Raise it with HR, no button" as correct. So the suite passes *because of* the fault. The test report's note "no fixture differs from what the real tenant has" (`04` §7) is wrong on this point.

**Fix:** give the limit, raised, third-mark and carried cases the review list the server really sends (copy the shapes from the probe table). Assert the button is there. Break-test it.

## 3. Minors

- **m-1 (P4). An old tab shows "[object Object]" during the release.** A browser tab still running the old `portal.js` (`origin/dev` `portal.js:18831`, `gpEsc(d.not_in[0])`) against the new server prints "[object Object] and N others have not clocked in today" on Whole team. It stops after a reload. EC-15 is "not checked" in `04`. A release-note line ("reload the portal") is enough. **Inferred** from both code versions; not run in a real tab.
- **m-2 (P4). Two-word first names.** A person who has not clocked in is greeted by the first word of `employee_name` (`gcFirst`, `03` §2 item 3), because PRIV-1 pins `not_in` to two keys. This is not in her list of decisions. Accept it in writing, or record it as a known limit.
- **m-3 (P3). The shared `.btn` wrap rule was measured on made-up data only.** `panels.css:234-236` changes every `.btn` on phones. She accepted the three changed buttons (decision 4). Real-tenant pages were **not checked** (`03` §8). Look once on dev.
- **m-4 (P4, carried over from 066, not new).** `gcUndo` treats *any* refusal that is not a network fault as "the undo closed at midnight". For example, HR removed the mark a moment earlier. The old `gmUndo` did the same, so there is no new harm. Write it down only.

No nits: the repo has formatters and check scripts, and they are clean.

## 4. AC verification (only where my finding differs from `04`. Every other AC: I accept `04`, with my spot checks below)

| AC | State | Evidence |
|---|---|---|
| 15 (can mark) | **partial** | Met for the current month. **Not met** while a carried last-month review is pending (B-1 row 3) |
| 20, 33, 34 (mine, Undo, focus) | **partial** | Met for the first and second marks. **Not met** for the mark that reaches the limit (B-1 step 2) |
| 22, 35 (limit, Raise) | **not met on real data** | Met only when the month call fails. Probe row 1 |
| 23 (already raised) | **not met on real data** | Probe row 2: a review is pending, so the line is hidden |
| 24, 25 (review replaces body) | met as decided | `portal.js:19004-19007`, but see B-1 for the side effect |
| 9 (420 px), 71 (full grid row) | met, as she accepted | `04` real-Chrome figures; not re-run by me |
| 38, 39, 40, 41, 43, 46 (id-only, late reply, escaping, shape, guest) | met | Read in code: `gcFind` matches ids only and only when `show === true`; `live()` checks token and seq; every value goes through `esc` (`esc` escapes `& < > "`, and the attributes are double-quoted). I re-ran `test_grooming_card_180`: **Ran 13, OK** (Proven) |
| 42 (server untouched) | met | `grooming.py` diff is the one `not_in.append` line (Proven). The only readers of `not_in` are `portal.js` and the two Python tests (`git grep`, Proven) |
| 1-3, 8-13, 45, 48, 58 | met | I re-ran the DOM test: **96 passed, 0 failed**; and `portal_grooming_066_test.js`: **14 passed, 0 failed** (Proven) |
| 50, 51, 53, 56, 64 | as in `04` | Not re-measured by me. After-release ACs are open |

## 5. NFR and the seven dimensions (the impact analysis's claim, then what I found)

| Dimension | 00 / 03 claim | My finding |
|---|---|---|
| Performance | neutral | Agree. Each scorecard open now makes two extra calls (`today`, `month`), for every viewer including HR. 21 queries flat (`04`). p95 136.9 ms was **not re-measured** by me |
| Security | neutral to improves | Agree. No new endpoint, id-only matching, fails closed, escaped. No `ignore_permissions` added |
| Reliability | neutral | Agree on errors. But correctness under the real flag lifecycle is **degraded** (B-1) |
| Scalability | neutral | Agree (inferred: one person per call) |
| Maintainability | improves | Agree: the old list and its CSS are deleted. Small cost: `gmState.today` duplicates `gcState.today`. The month-page sheet falls back to `GM_REASONS`, which equals the server's `REASONS` (`grooming.py:50`), so dropping it causes no regression (Proven) |
| Data integrity | neutral | Agree. Nothing new is stored. Writes go through the three existing POST calls with the card's own id |
| Compliance / privacy | improves | Agree. Names appear only after the manager opens one person. I found no storage, console or log writes in the diff |
| **Functional (not in the seven)** | "card shows the person's state" | **Degraded**: a live 066 action (Raise) becomes unreachable. The impact analysis did not see that limit means pending |

## 5b. Compliance and security items

| Item | Mechanism | Test | State |
|---|---|---|---|
| SEC-1 (draw only for a direct report) | `show === true` and `gcFind` by id | PY AC-38, JS | discharged |
| SEC-2 (server unchanged) | one-line diff | 066 suites, security ceiling | discharged |
| SEC-3 (no name match) | `gcFind` uses `x.employee === emp` only | two-Rohit tests | discharged |
| SEC-4 (late reply) | `gcState === g && g.seq === seq`, plus `tok` on the sheet | late-reply and older-answer tests | discharged |
| SEC-5 (escaping) | `gcT` maps `esc` before `drT` | AC-41 | discharged |
| PRIV-1 to PRIV-5 | two-key `not_in`, no load-time call, no storage or console | PY key set, JS spies | discharged |
| PRIV-3 (the employee is still told) | server path unchanged | PY mark/undo | discharged |
| Raise: "HR is told, no fine" (066 obligation) | server unchanged, but **the manager cannot reach the button** | test hollow (M-1) | **partial**, until B-1 is fixed |

The separate security review (`06`) and release readiness (`07` §5) are not repeated here.

## 6. What to delete

Nothing. The slice already deleted the old Whole-team list (`gmToday`, `gmCard`, `gmRow` and the rest, plus their CSS). I grepped and found no live caller. No new DocType, field, endpoint, setting, flag or dependency. The rung is right: new code, small.

## 7. What was done well

- **Fail-closed drawing** (`gcView` returns `null` unless `show === true` and the reply names this person's id). Each guard was break-tested, and the break table in `03` §5 is a good habit to copy.
- **A token plus a counter for late replies** instead of a "stale reply" module. That is the smallest thing that works.
- **The one-line server change** is pinned by tests that read ids, not names.
- **The tester's catches:** the storage spy that could not fail, and the draw-time call the old test could not see.

## 8. Confidence

- **Proven:** the B-1 probe (run on `a180.local`), the Python and DOM runs listed above, and the code reads with their line numbers.
- **Inferred:** steps 2 and 5 of B-1 (from the probe plus the docstring at `grooming.py:668` and `_raise_verdict`). They were not run end to end in a browser.
- **Not checked:** real-Chrome pixel figures (I accepted `04`), the p95 timing, the dev and production stages, a screen reader, real-tenant pages for the `.btn` rule, and a side-by-side look at the prototype beyond the strings and the order I grepped (they match v3).

## 9. Questions

**Q1 - must know (holds the verdict).**
- **Decision needed:** when a person has a review block *and* an action (Raise, Undo, Mark), which does the card show?
- **Context:** the server raises the review at the same moment the limit is reached, and carries last month's open review into this month.
- **Who is affected:** every branch head at the limit, and anyone whose last-month review is still open.
- **Options:**
  - **(A) Recommended.** The review replaces the limit sentence only. The buttons and the "Raised" line stay. A carried review never replaces the body.
  - **(B)** Put the review back under the body. This is the first build, and the spec's wording before 16 Dec.
  - **(C)** Keep the build as it is, and drop AC-22, 23 and 35 (and with them the manager's Raise).
- **Risk if it waits:** none on dev or production yet, because nothing is pushed.
- **Owner:** Surbhi for the call, `hrms-business-analyst` for the AC wording, `hrms-fullstack-engineer` for the fix and the tests in M-1.

## Subtract pass

I removed a draft Minor about focus not returning after a sheet closes when the card has gone. The sheet is modal, so I could not state a real failure. I also removed a draft note about `drT` placeholders inside names, which has no harmful outcome. I deleted nothing else.

---

## Re-review 16 Dec (fix round 1)

**Verdict: SHIP.** This means the slice is ready to show Surbhi for her decision to push to dev. It is not permission to push. B-1 and M-1 are closed, on the real server shapes. The P3 and P4 items from round 1 stay open, and the new P3 below is a test gap only.

**Where I looked:** the same worktree, head `fad032685`, rebased on `origin/dev` `7d23e7ee1`. I read the fix commits `cacd547e5` (her decision, docs only), `6dcd647a2` (code and tests) and `fad032685` (spec and notes), plus her decision at the end of `03`. I followed the same rules: one round, the fix diff only.

**Incoming commits:**
- `e33b3f6dc`: a loans test only.
- `b9338d97a` and `7d23e7ee1` (slice 177): 3 lines in `acPfPaint`, the punch-fix "Raise again" label (`portal.js:6979-6984`). That function shares nothing with the grooming card's code: no `gc*` or `gm*` name, no shared state. **No interaction** (Proven, by reading the diff `f16977dbc..7d23e7ee1`).

**B-1 is closed (Proven by reading, and by running).**
- Before drawing, `gcPaint` now splits the month call's review list into this month's and carried ones.
- `gcView(g, rv)` puts this month's review in place of the limit sentence only, in the R12 branch. Mark, Undo and Raise are built as before.
- The marked-by-you branch runs before R12, so after the third mark Undo stays, and the review block sits in `#gc-r` under the card.
- A carried review becomes one escaped line: "A grooming review from {0} is still open with HR."
- This matches her decision word for word.

**The test fixtures now match the server (Proven).** I ran a throwaway probe on `a180.local`. I deleted it afterwards, and I stopped `a180-*` again. The manager's month `review` really is:
- at the limit: `{state:pending, why:max, carried:false, month:"December", live, count}`;
- after a raise: `why:raised`, plus `raise_on`, `raise_by` and `raise_by_me`;
- with last month's review still open: `carried:true, month:"November"`.

The new DOM fixtures (`portal_grooming_card_180_test.js`, `pend`, `raisedRv`, `carriedRv`) have these keys and values. They also carry rupee keys that the manager never receives, which only makes the "no ₹" check stricter.

**The new tests would have caught the fault (Proven).**
- The new test file against the fixed code: **104 passed, 0 failed**.
- The same test file against the pre-fix `portal.js` (`6dcd647a2^`), in a scratch export: **98 passed, 6 failed**. The 6 failures are exactly the Raise, raised-line, recorded-review, carried-plus-Mark, carried-plus-Undo and carried-plus-this-month checks.
- The test that asserted the fault is gone.

**New, P3 (a test gap, not a defect).** No test covers "third mark by you today plus this month's pending review", which is the B-1 step 2 case. The code keeps Undo there: the `m` branch returns before R12 (Inferred, by reading). A one-line case would pin it. It can ship tracked.

**Not checked:** I did not re-run the Python suites or Chrome. The server code is unchanged since round 1, and the only JS change is in the card.

**Subtract pass:** nothing to delete in the fix. It is +20 lines of code, with no new state and no new call.
