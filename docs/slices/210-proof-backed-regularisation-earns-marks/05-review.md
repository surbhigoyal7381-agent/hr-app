---
slice: 210-proof-backed-regularisation-earns-marks
artifact: 05-review
ticket: ALV-823
author: hrms-technofunctional-reviewer
date: 2026-12-25
tier: 1 (changes pay)
reviewed: branch `slice/210-proof-backed-regularisation-earns-marks`, HEAD `1546ef79`, 4 commits
  on `origin/dev` `410be5ea`; worktree `/Users/mac/hr-app/.claude/worktrees/210-proof-backed-regularisation-earns-marks`
ran_on: my own throwaway stack `r210-bench` / `r210-db` / `r210-redis`, image
  `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf`, MariaDB 10.11.20, fresh site
  `test_site`, this worktree bind-mounted
---

# Review: a corrected day judged like any other day

## Verdict

**SHIP** — the code is correct, the tick is off by default and I proved that with the tick
off nothing changes; the real risks all sit in *switching the tick on*, not in releasing it.

`SHIP` means ready to present for deploy approval. It is not permission to deploy.

**Two conditions, in writing, before the tick is switched on for any company** (neither needs
code, neither holds tonight's release):

1. Read that company's Shift Type punch windows first (finding M1).
2. Confirm that company's register-notice switch is on, or the Desk door writes pay with no
   reason and no change entry (finding M2).

## In one made-up person's day

Meena works 09:30 to 18:30 at a company whose shifts allow a punch up to four hours after the
shift ends. On Thursday she works until 19:55 and the reader misses her scan out. She raises a
correction, types 19:55, and her manager Anil approves it.

**Before this change (and at every company tonight, because the tick is off):**

1. Anil presses Approve.
2. The day is worked out again.
3. Meena's day says *"No night green: the leaving time was confirmed by a person, not punched."*
4. She earns no green and no overtime for the extra 85 minutes.

**After, at a company that ticks the box:**

1. Anil presses Approve. Same screen, same press.
2. The day is worked out again.
3. The day says *"The leaving time was entered by a person, not punched. It counts like a
   punch."* and then *"Night green: out 85 minutes late."*
4. If Meena is marked for overtime, it is worked out from 19:55 by the company's normal bands.
5. **Meena herself still sees only a "1 green" chip, not the sentence** — the own-day
   reason block was split to its own ticket (finding m3).

| Who | Tonight (tick off, every company) | At a company that ticks it |
|---|---|---|
| Meena | no green, no overtime | green, and overtime if she qualifies; no reason on her own screen |
| Anil (approver) | approves | same press, which can now create pay |
| HR | nothing to set | a Confirmed Out Time they type can also create pay, inside the shift's punch window |
| System Manager | - | the only role that can tick it (HR Manager can read it only) |
| A company that does not tick | no change | no change |

## What I ran, and what I did not

Proven, on my own stack, all green under me:

| Module | Result under me | Engineer's figure |
|---|---|---|
| `test_typed_punch_pay_alv492` | **25 OK + 7 OK** | 25 + 7 OK — matches |
| `test_overtime_091` / `_db` | **28 OK / 23 OK** | matches |
| `test_overtime_settings_094` / `_db` | **23 OK / 21 OK** | matches |
| `test_payroll_rules`, `test_payroll_month` | **87 OK, 42 OK** | matches |
| `test_night_shift_length_alv679` | **31 OK** | matches |
| `test_odd_punch_held_alv351`, `test_payroll_reprocess` | **15 OK, 12 OK** | matches |

**Not checked by me:** the whole `alvoraa_portal` suite (CI runs it); `test_punch_fix_087`,
`test_held_day_085`, `test_attendance_waiver_188`, `test_pay_slip_marks_067`,
`test_slip_attendance_lines_alv752` — the engineer reports these green and I did not re-run
them, so for those modules **I am restating his figures, not my own**; any screen in a browser;
`bench migrate` on an existing site; `ruff`; `check_app_integrity.py`.

### Spot-check of the break tests — three reproduced by me

I did not edit source files. I reproduced three of the eleven breaks by mutating the context
the engine is handed, inside my own container, and read the result:

| Break reproduced | What I saw |
|---|---|
| tick ignored | tick on → 1 green + 1 overtime quarter; tick off, same day → 0. The tick, and nothing else, decides it. |
| no window check | a confirmed 22:31 on a 09:30–18:30 shift → 0 greens; with the window widened to ±100000 minutes → **1 green**. The window check is what refuses it. |
| no midnight rule | a confirmed 00:00 on a 10:30–20:30 shift → 0 greens, **and still 0 with the window widened**. The midnight rule is a second, independent stop, as the notes claim. |

Reason text I read off the same runs, unedited:

- refused: `No night green and no overtime from the confirmed leaving time 22:31: it is outside
  the shift's punch window. If it is a typing mistake, HR should correct Confirmed Out Time.`
  — and **only** that line; the old "No night green: the leaving time was confirmed by a
  person" line does not also appear.
- paid: `The leaving time was entered by a person, not punched. It counts like a punch.` then
  `Night green: out 90 minutes late.`

So the answer to your question 5 is **yes, exactly one explanation** — proven, not read.

## Your five questions, answered

**1. The guard — is the window the right bound, applied at every door, can anything get round
it?**

- *Applied at every door:* yes, for the correction-request door, and it is checked **twice**.
  `punch_fix.py:623` refuses an out-of-window time when the person sends the request, and
  `punch_fix.py:1844` refuses it again at approval time if the inserted punch lands with no
  shift. The new guard in `payroll_rules_apply.py:925-926` uses the same two Shift Type fields
  and the same arithmetic as `punch_fix.punch_window` (`punch_fix.py:277-284`) — I compared
  them line by line. One rule, three places, same numbers. That is the right call.
- *Can anything get round it:* I found no way in. `ctx["punch_windows"][shift_name]` cannot
  raise a missing-key error — `judge` returns early at `payroll_rules_apply.py:846-854` when
  the shift is not in `ctx["shifts"]`, and both dicts are filled from the same loop. There is
  no "Confirmed In Time" field, so the Desk door is out-only (`payroll_fields.py:45-70`). A
  punch inserted by hand in Desk with no request marker is read as a machine scan and already
  earns today, tick or no tick — pre-existing, not this slice's.
- *Is it the right bound:* **it is the right rule and a borrowed number.** See M1.

**2. The 17:00-typed-as-22:00 case — is there a cheap tightening?**

**No cheap code tightening exists that keeps your decision intact.** The field is a time with
no date, no approval and no proof; anything that made it provable would be a new approval
flow, which is a slice, not a tightening. I am not proposing one.

But two things reduce it that are not code, and one of them is not in place:

- The day is **not** anonymous. Changing Confirmed Out Time on a submitted Attendance demands a
  reason and writes a change entry — `day_change.before_update_after_submit`
  (`day_change.py:207-218`) and `_update_sentence` (`day_change.py:152-156`), which records
  *"Out time confirmed as HH:MM for a day with a missing punch"*. The Rule Set tick itself is
  version-logged (`track_changes: 1`) and only a System Manager can write it.
- **That audit is conditional, and that is the gap.** `_person_at_a_door` →
  `punch_change._is_a_persons_change` returns False when the company's register notices are off
  (`punch_change.py:77-81`). At a ticked company with notices off, HR can type a Confirmed Out
  Time that creates green and overtime pay with **no reason demanded and no change entry**.
  That is M2, and it is a config check, not code.

**3. Is the tick OFF really today's behaviour?** Yes — proven three ways. The whole new block
sits behind `if typed_times_count and ...` (`payroll_rules.py:1105`); `refused` stays False so
the night-green branch is unchanged; `used_confirmed` is read only inside that block. The 25
pre-existing tests in the ALV-492 file and all 23 + 21 overtime-settings tests pass unchanged
under me, and `test_alv823_with_the_tick_off_the_guard_changes_nothing` compares the two whole
verdicts field by field. My own A/B above shows the same day paying 1 green on and 0 off.
`prepare` reads two more columns in an existing query — no new query.

**4. Are the reason sentences honest and readable?** Yes, with one small blemish (m1). They
never say two contradictory things on one day: the refusal and the old "confirmed by a person"
line are mutually exclusive by construction (`payroll_rules.py:1155-1156`), and I saw that in
the live output above. The design's promise that the "No overtime: not marked eligible"
sentence must appear on a ticked day is kept — `test_alv823_the_tick_gives_nobody_eligibility`
proves it and passed under me.

**5. One explanation for a refused confirmed time?** Yes. Proven, output quoted above.

---

## Findings

### M1 — Major, **P2**. The guard's bound is borrowed, so it is both too loose and silently too tight

`payroll_rules_apply.py:295-297` builds the earning window from the Shift Type's
`begin_check_in_before_shift_start_time` and `allow_check_out_after_shift_end_time`. Those two
fields were set to catch a late scan, not to bound a payment.

*Too loose.* `shift_standard.py:101-102` makes 240 minutes the house standard. On an 18:30
shift that means **a Confirmed Out Time anywhere up to 22:30 pays**. That is your accepted
risk, stated plainly; I am not re-opening it. Memory says DTC's windows were set to the
maximum, so there the earning window is wider still — I did not read live data.

*Silently too tight, and this one is new.* Where a shift's `allow_check_out_after_shift_end_time`
is 0 or unset, the window closes **at the shift end**. The night green needs the leaving time to
be at least 60 minutes after the shift end, so on such a shift a Confirmed Out Time can **never**
pay a night green or overtime — the feature does nothing on held days, in silence. I measured
this: with the unpatched ALV-679 shift rows (no window fields), `prepare` returned
`'Office - 9:30 AM - 6:30 PM': (570, 1110)` — exactly the shift's own span, 09:30 to 18:30.
Worse, the day then carries *"it is outside the shift's punch window. If it is a typing mistake,
HR should correct Confirmed Out Time"*, which blames HR's typing when the real cause is an
unset field on the Shift Type.

**Smallest fix: no code.** Before the tick is switched on for a company, read that company's
Shift Types and look at the two window fields. If any is 0 or unset, either apply the shift
standard first or tell HR the tick will do nothing for held days on that shift.

### M2 — Major, **P2**. The Desk door's audit is switched off with register notices

Inputs / state: a company has ticked `judge_typed_times_like_punches` and has register notices
**off**. A user who may edit Attendance opens a held day, ticks "Out Time Confirmed" and types
a time inside the shift's punch window.

What happens: `_person_at_a_door` → `_is_a_persons_change` returns False (`punch_change.py:80`),
so `before_update_after_submit` returns before `_demand`. No reason is asked for, no change
entry is written, and the engine pays a green and overtime from that typed time.

Why that is wrong: this is the one door in the feature with no approval and no proof. Your
decision was to let it earn; the compensating control was always meant to be that it is
recorded. At a notices-off company it is not recorded by us at all.

**Smallest fix: no code.** Check the register-notice switch is on for any company before its
tick goes on, and record that check. (A code fix — demanding a reason for this one field
regardless of the notice switch — is a separate small slice, not tonight's.)

### m1 — Minor, **P3**. The refusal sentence can appear where nothing was ever going to be earned

`payroll_rules.py:1115-1121` appends the refusal before the green and overtime blocks, so it is
said whenever a confirmed time is out of window, even on a day whose leaving time was never
within an hour of the shift end. On a shift with a small after-window, a confirmed 18:35 on an
18:30 shift would read "No night green and no overtime … it is outside the shift's punch
window" on a day that earned nothing either way. True, but it names a refusal that was not the
cause. Cheapest fix: move the sentence inside the night-green branch. Not worth doing tonight.

### m2 — Minor, **P3**. No test for a confirmed time *before* the window opens on a day shift

The `lo` side of the window is only exercised through the night-shift push case
(`a_night_time_typed_just_before_the_start_never_pays`). A plain day-shift time earlier than
`shift start − begin_check_in_before` has no test. One line to add. The code path is the same
comparison, so I rate this low.

### m3 — Minor, **P3**. The employee cannot see any of the new sentences

The design's one screen change — the existing "Why this day" block on the employee's own-day
panel — was split to a separate ticket on your instruction. Consequence, stated plainly: the
brief's moment does not happen for Meena in this slice. She sees a green chip and no reason,
and cannot tell why this week's correction paid and last month's did not. HR can see it (the
Attendance form and the Daily Attendance Workings report). **I could not check that the
follow-up ticket exists** — I have no YouTrack access from here.

### m4 — Minor, **P3**. A corrected half-day-leave day still earns nothing when ticked

`payroll_rules.py:~862` returns through `_judge_other_half` before the new block, so greens and
overtime are never reached on a half-day leave. Same as today, so not a regression, but nobody
has written it down. Say it once so it is not reported as a bug next week.

### n1 — Nit, **P4**. The notes mark reliability "neutral" after the recommendation was overruled

The impact analysis said reliability is "neutral with item 1 as recommended; degrades without
it". Item 1 — leaving the Desk field out — was **not** adopted; the window guard replaced it.
"Neutral" is defensible because the guard is real, but the notes should say the recommendation
was overruled and name the guard as the substitute, so a later reader does not think the risk
was never raised.

---

## AC verification

There is no `02-functional-spec.md` for this slice, so there are no agreed acceptance criteria.
I walked the brief's own rules and your five recorded decisions instead. **Say plainly that this
table is built from a brief, not from agreed ACs** — the slice is thin on that axis by your own
decision to compress it tonight.

| Rule (from the brief / your decisions) | Met? | Evidence |
|---|---|---|
| One tick, per company, default off | **met** | `alvoraa_payroll_rule_set.json`, `"default": "0"`; `prepare` reads it with `.get()`, so an un-migrated site reads off |
| Ticked: reds and time cuts unchanged, greens and overtime by the normal rules | **met** | the new block clears only the two typed flags, after every red and quarter is already decided (`payroll_rules.py:1105-1121`); 87 `test_payroll_rules` pass |
| Unticked: exactly today's behaviour | **met** | proven three ways, see question 3 |
| A day with both times typed: same rule, no carve-out | **met** | `test_alv823_both_typed_earns_two_greens_and_says_so_once`; the `came and left` branch |
| No start date; past days change only when re-judged | **met** | no date field anywhere in the diff; stored verdicts are untouched until something re-judges |
| Overtime instead of night green: the normal rule, not both | **met** | the 094 branch is reached unchanged once `typed_out` is cleared; 23 + 21 settings tests pass |
| Confirmed Out Time earns too | **met, with the guard** | `TheGuardOnAConfirmedOutTime`, 7 tests, and my own A/B |
| Out-of-window confirmed time sets the day but earns nothing | **met** | proven by my mutation run; `held` stays False and the percentage is the same as the paying case |
| 00:00 on a non-overnight shift never earns | **met** | proven independent of the window |
| The tick grants nobody eligibility | **met** | `test_alv823_the_tick_gives_nobody_eligibility` |
| Employee sees the reason on her own day | **not met, split by your decision** | m3 |

**SEC / PRIV / OPS items:** there is no `01c-security-privacy-requirements.md` and no
`07-devops-inputs.md` for this slice, so **the slice is unreviewable against named SEC, PRIV and
OPS items** — there are none to trace. I am not improvising them. What I can say from the code:
no new personal data, no new endpoint, no new field on any screen an employee sees, writes
restricted to System Manager, the tick version-logged. The security review (06) runs alongside
me and should be read before the tick is ever switched on.

## NFR verification — the seven dimensions, claim beside finding

| Dimension | Analysis claimed | My finding | Verdict |
|---|---|---|---|
| Performance | neutral, no new query | **proven neutral.** Two more columns on one existing `get_all` in `prepare`; no new query, no loop, nothing per-employee | pass |
| Security | degrades slightly, off by default | **agreed, and sharper than claimed.** A typed time can create pay; the Desk door's compensating audit is itself switchable (M2) | pass with M2 recorded |
| Reliability | neutral *with the Desk field excluded* | **neutral as built**, but by a different mechanism than the analysis assumed (guard, not exclusion). See n1 | pass |
| Scalability | neutral | **proven neutral** — nothing new runs per employee or per day | pass |
| Maintainability | neutral | **slightly better than neutral.** The guard reuses `punch_fix`'s window rule rather than inventing a second one. Two parameters added to a function that already has twenty — acceptable, and both are documented in the docstring | pass |
| Data integrity | degrades slightly: live reports move for old months, stored chips do not | **confirmed by reading `month_summary` is live.** This is real: the salary report and a draft slip for a past month move the moment the box is ticked, while portal chips stay old until the day is re-judged | pass, must be said to whoever ticks it |
| Compliance / privacy | neutral | **agreed, proven.** No new personal data, no new log line carrying a name, no third party, nothing in a prompt | pass |

Against `nfr-budget.md`: nothing in this diff touches a budgeted number. **Not measured:** the
money. Nobody has put a figure on the extra green and overtime cost at a ticked company; the
analysis says so too. That is a number for the owner, not a blocker.

## Compliance verification

The functional spec that would carry the compliance sub-analysis does not exist for this slice,
so **this slice is unreviewable on the compliance axis as a traced table.** Naming that is the
finding. What the code does carry, each proven by reading:

| Obligation (from `security-compliance-baseline.md`, my reading) | Mechanism in the diff | Test | Status |
|---|---|---|---|
| A pay rule change is attributable | Rule Set `track_changes: 1`, System Manager write only | none new | **partial** — no test pins the permission; the DocType JSON does |
| A pay decision can be replayed from stored inputs | the reason sentences name the time and the rule applied | the reason assertions | **discharged** |
| A change to a day record names a human and a reason | `day_change` reason + change entry | existing | **partial** — off when register notices are off (M2) |
| No new personal data | no new personal field | n/a | **discharged** |

## What to delete

**Nothing.** I looked for it on purpose. This is rung 4 of the ladder — one Check field on an
existing DocType, about forty lines, two extra columns on an existing query. No new DocType, no
new screen, no new endpoint, no feature flag beyond the one setting the owner asked for, no
abstraction, no shim. I tested the two new parameters by asking what breaks if each is deleted:
delete `typed_times_count` and every company changes, which you rejected; delete
`confirmed_out_can_earn` and the Desk door pays a mistyped midnight. Both earn their place.

One thing I considered and rejected: folding the two parameters into one. It would be shorter
and would destroy the property that makes the tick-off path provably inert. Leave it.

## What was done well

- **The guard reuses `punch_fix`'s punch window instead of inventing a second rule.** One
  number, three places, and I could verify it by comparing two functions rather than by
  guessing what "reasonable" meant.
- **The midnight rule was kept separate from the window rule.** My mutation showed 00:00 is
  still refused with the window widened to infinity. Two independent stops on the one case the
  engineer himself flagged as dangerous — that is the structural guardrail, not a sentence.
- **The refusal is one sentence, by construction, not by luck.** `if refused: pass  # said
  above, once` is ugly and exactly right, and a test asserts the second sentence is absent.
- **The engineer wrote his own warning into the notes before anyone asked him to.** The
  in-window typo risk is stated in plain words, with the numbers, in the artifact the owner
  reads. That is how a Tier 1 change should arrive.
- **The DocType's `modified` timestamp was bumped.** That is what makes `bench migrate` reload
  the doctype and add the column; forgetting it is a classic silent release failure.

## Confidence

**Proven by me:** everything labelled proven above — the code paths I quote with file and line,
the nine test modules I ran, the three mutations, the window numbers, the reason text.

**Restated from the engineer, not verified by me:** `test_punch_fix_087` (134),
`test_held_day_085` (52), `test_attendance_waiver_188` (59 + 3), `test_green_eligibility`,
`test_overtime_dated_eligibility_alv516`, `test_slip_attendance_lines_alv752`,
`test_pay_slip_marks_067`, and `check_app_integrity.py`. Treat those figures as his.

**Not checked, and what I would have needed:**

- `bench migrate` on a site that already has a rule set — I built a fresh site. I would need a
  restored copy of a tenant. The JSON timestamp bump makes me expect this to work; it is
  **inferred**, not proven. Put `bench migrate` in the deploy steps.
- Any screen, in any browser. The slice adds one Desk field and no portal change, so I rate
  the screen risk low, but I did not look.
- Live Shift Type window values on DTC or Grace (M1) and the live register-notice switch (M2).
  Both need the live sites, which I will not touch. These are the two things to check before
  the tick goes on.
- Whether the "Why this day" follow-up ticket exists (m3) — no YouTrack access.

**Subtract pass:** I cut four findings from this review before handing it over — an unbounded
`ctx` key-error worry (disproved: `judge` returns early when the shift is unknown), a
future-time worry on Confirmed Out Time (cannot happen on a past day), a "two parameters where
one would do" note (rejected above), and a note that the help text is longer than the design's
(it is longer because it is more honest).
