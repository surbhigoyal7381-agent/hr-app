# 178 KRA-anchored scoring: senior architect review (step 5)

**Verdict: BLOCK. Two acceptance criteria are not met, and both are small fixes. AC-51: the old-cycle Create New Goal form changed for every tenant on deploy. AC-43: a goal saved with no area chosen goes through silently.** Fix those two and the test isolation (M1), and this becomes SHIP WITH FIXES. The scoring maths, the 179 interlock and the scope rules are sound.

`SHIP` would only mean ready to ask for deploy approval. Surbhi decides.

**Where I looked.** Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip `82fc260af`, on `origin/dev` `9c0a5db27` (merge-base proven). It has 33 commits, all from one author, with no merges. The only thing that came in after the tested base `cbc714eb8` is `9c0a5db27`, a one-file encashment test. Containers `a178-bench`/`a178-db` mount this worktree (proven with `docker inspect`). Site: `fresh178`. The upstream docs (00, 01, 01a, 01b, 01c, 02, 07, prototype-v1) are in the main checkout and are **untracked**. They are not on this branch (see m7).

**What I ran (proven):**
- `alvoraa_goals.tests.test_kra_scoring`: 32 OK.
- `test_kra_scoring_178`: 17 OK.
- `test_kra_scoring_178_review`: **24 run, 3 FAILED on fresh178** (see M1). The test report says 24 OK on that same site. That figure no longer holds.

**Not run by me:** the DOM runner and the other 35 modules. I have not checked them; the figures in 04 are reported, not re-proven. Reviewing the code takes priority over polish (rung 3 against rung 8).

---

## Blockers (P1)

**B1. AC-51 not met: Item weights cycles do not behave as before. This affects every tenant on deploy, with the switch off.**
- **What happens.** `portal.js:21643` `gpLoadKras` always calls `gpLoadKraGuide()`. `growth-modals.html:89` now hides `#gp-c-kra` for every cycle. The old `"Title (40%)"` option builder was deleted (diff, removed lines 114-120). Nothing checks the person's cycle. So an employee in an old cycle opens Create New Goal and sees the new radio guide, which ends with "No area · Counts nowhere in the review". In an item-weights cycle the area does not decide scoring at all; the goal's own weightage does. So that sentence is wrong, and the spec said "the guide call is not made".
- **The evidence missed it.** 04 marks AC-51 "Ran". But the cited tests (`ac51`, DOM "item weights has no area page") cover the Goals area page, not the create form. They could never have shown this.
- **Smallest fix.** Have `get_kra_guide` return `by_kra` for the subject's current cycle, or let the browser check `_gkPage.by_kra`. When it is false, rebuild the old options and leave the select visible. Add one DOM assertion: an old cycle shows the select and makes no `get_kra_guide` call.

**B2. AC-43 not built: in a By KRA cycle, saving with no area chosen silently makes an objective that counts nowhere.**
- **What happens.** `gpSubmitCreateGoal` (`portal.js:~22009-22053`) never checks whether a radio is ticked. "Nothing ticked" and "No area" both send `kra: undefined`, so the goal is created with no area. The person can lose score without being told: the ready list only flags an area that is empty, not a stray objective.
- The prototype draws "Pick the area it belongs to, or choose No area." That string is nowhere in the build (grep). Yet the notes say "Differences from prototype-v1 still left: None known". That claim is wrong.
- **Fix.** When `#gp-kra-guide` holds radios and none is checked, call `showErr(...)` with that sentence.

## Majors (P2)

**M1. The 178 generate tests write onto other modules' records, and fail whenever an earlier module leaves a live goal in the default company.**
- **Proven on fresh178.** `test_kra_scoring_178_review` fails 3 of 24: `7 != 2` people, `Lists differ: ['DTeamstranger S010', 'Test Goal Employee', ...]`, and `ValidationError not raised`.
- **Cause.** `Gen178.generate` calls `hr_generate_appraisals` with the default `attach_ongoing=1`, so `attach_ongoing_to_cycle` claims every live, cycle-less goal in the company. `Base178.setUp` deletes the cycle with `force` and remakes it under the same name. The foreign goals keep pointing at it, so the next test inherits them.
- **Damage left on the site.** 17 goals of `Cascade*`, `Test Goal Employee` and `DTeamstranger S010` are now tagged `S178 By KRA cycle`. 3 S045 goals are tagged `S178 Old cycle`, a cycle that no longer exists (SQL read).
- **CI.** In CI (`ci.yml:699`, 6 parts cut by timings), the 178 files fall in part 4 at position 5. The five files before them do not create goals (grep, inferred). So CI is **probably green today**. But the cut moves whenever the timings or the file list change, and every developer run in another order fails.
- **Fix.** In `Gen178.generate` and the `_178_qa` calls, pass `attach_ongoing=0`, or attach per S178 employee (`attach_ongoing_to_cycle(cycle, employee=...)`). In `tearDown`, set `appraisal_cycle` to empty on any goal or KPI pointing at an `S178 %` cycle. Assert on S178 people only.

**M2. One query per KPI on the performance tree, for every cycle including old ones.**
- **Where.** `performance_api.py:2521` builds `{... for k in kpis if ... kra_scoring.is_by_kra(k["appraisal_cycle"])}`. The condition runs once per KPI row, and each run is a `get_value`.
- **Effect.** For HR with scope "organisation", that is one query per KPI in the tenant, on every tree load. The impact analysis and 03 both say performance is "neutral".
- **Fix.** `cycles = {k["appraisal_cycle"] for k in kpis if k.get("appraisal_cycle")}`, then one `is_by_kra` per cycle, or a single `get_all` on Appraisal Cycle.

**M3. Who loses access on deploy is wider than the spec says (must know).**
- **The spec's claim.** Q-3 says "a single-company tenant sees no difference".
- **What the code does.**
  - `hr_scope_companies` (`approval_lock.py:184-201`) returns `[]` for a System Manager who also holds an HR role but has no Company User Permission. It also returns `[]` for Administrator, and for HR with no Company permission and no Employee record.
  - Those users lose Desk and REST reads of every Individual Goal and KPI outside their own reporting line (`permissions.py` `employee_query_conditions`).
  - They also lose Generate and the ready list for old cycles (`_hr_generate_scope` raises 178-SEC-7).
  - A System Manager with **no** HR role keeps full Desk reach, so adding a role reduces access.
- **Status.** This matches the agreed rule, and it is the same rule as 179's `_in_hr_scope`. But nobody has counted who it hits on `dtc`, `aahr` and Grace. I have not checked that; it needs a read-only query on each tenant.
- **Decision needed (Surbhi; owner `hrms-devops-engineer` for the count):** accept it in writing with the count, or treat "System Manager with no Company permission" as every company, as `access.permitted_companies` does. I am ranking it P2 for now.

## Minors (P3)

- **m1.** `kra_scoring.card_figures` (`:898`) runs `load_live` (about 8 reads) per person and cycle. On Home and Approvals that is up to `LIST_CAP` 50 people, so about 400 extra queries. This breaks the nfr-budget rule (the same query count for 20 people as for 1,000), and no test counts them. The cap keeps it bounded. Group the reads, or accept it in writing.
- **m2.** The approval card's "after" figure is wrong for an `Absolute` measure when the pending reading has the same `log_date` as an approved one. In `shape_live(also_count=...)` the pending row has `approved_on` None, so `review_items._reading_order` (`:704`) sorts it as oldest and "after" equals "before". Example: the card says 40% to 40%, and approving gives 60%. Fix: set `approved_on` to now on the counted copy.
- **m3.** One "anyway" per person merges two separate decisions. A person with both an off-role objective and waiting readings appears in two decision rows, and both send the same employee id (`pfAnywayIds`). The server generates them if named once (`_by_kra_holds`). HR sees the cost of only the row they clicked, and the screen says "This cannot be changed here afterwards". Require both decisions, or show both costs on each row.
- **m4.** "Generate N reviews" counts people in a waiting group who also have a fix-first cause. The server holds them, so the number is too high.
- **m5.** Three wording ACs are not built, though the prototype draws them:
  - AC-65: second empty-state line "When someone logs a reading on a measure...".
  - AC-84: old-cycle review label "This cycle started before KRA scoring..." (`portal.js:27467` returns "").
  - AC-75: the "N more" link (plain text only).
- **m6.** `recalculate_objective` takes `SELECT ... FOR UPDATE` and a `get_doc` **before** `is_measured`. So every KPI save with an `individual_goal`, in every cycle including old ones, locks the goal row. Check `is_measured` first. Also, after a goal is deleted, the `after_delete` path writes a misleading "KRA figure not recalculated" Error Log row.
- **m7.** The upstream docs are untracked in the main checkout and are not on this branch, so the slice would land on `dev` without its spec, design or 01c. Commit them before the push.
- **m8.** `get_my_goals(include_team=1)` now computes live figures for each subordinate (about 10 reads per person). No screen calls it with that flag (grep), but the endpoint is whitelisted. Skip `attach_figures` for other people, to match decision 3.

<details><summary>Nits (P4)</summary>

- The stored `total_score` (HRMS sums unrounded `score × weight`) can differ from the written sum's rating by up to about 0.0003 for each area. You would only see it at a .005 edge.
- The old-cycle ready-list wording differs slightly from AC-73's sentence.
- The held-person loop in `hr_generate_appraisals` does one `get_value` per held person.
- An SM-only user opening the HR cycle page writes a 178-SEC-7 line to `security.log` each time, because `pfLoadReady` calls `hr_ready_list`.
</details>

---

## AC verification (from the code; "test" means the named test exists. I re-ran only the modules listed above.)

| AC | Status | Evidence |
|---|---|---|
| 12, 13 (SEC-10) | met (but see M3) | `permissions.py` subquery by company; X tests (reported break-test) |
| 14, 18, 97-100 | not checked | release-time manual steps; none run |
| 15-17, 19 | met | `guard_scoring_mark`, `stamp_new_cycle` both makers, hourly skip `goal.py:83`; G/A tests, re-ran G 32 OK |
| 20-33 | met | `compute` reads R2-R9 correctly. I worked the example by hand: Sales (77.5+100)/2 = 88.75; 0.4×88.75 + 0.6×70 = 77.5; rating 3.875 (matches the test) |
| 34-40 | met | measure dialog, `refuse_weights`, SEC-6 refusals |
| 41, 42, 45-50 | met | guide code read; DOM reported |
| **43** | **not met** | B2 |
| 44 | partial | reload on "Goal for" (`growth-modals.html:47`) and last-pick-wins built; "own areas never under her name" not asserted |
| **51** | **not met** | B1 |
| 52-59 | met | lock hooks, `refuse_membership_change`, `hr_cancel_kpi` scope |
| 60-62 | met; m2 edge | `card_figures`; R tests |
| 63, 64 | met | DOM reported |
| 65 | partial | m5 |
| 66-73 | met; m3, m4 | `hr_ready_list`, `_by_kra_holds`; R tests (order-dependent, M1) |
| 74 | met in code, untested | `portal.js:26463-26471` loading line and failure with Try again. A single line, not "three grey rows" (wording gap) |
| 75 | partial | caps at 50 with "and N more.", no link |
| 76-80, 85, 89 | met | `get_goal_score` stage rule; SEC-6 manager rating refused |
| 81-83, 87, 88 | met | Q tests; `kra_scoring` reads no check-in table (whole file read) |
| 84 | not met (wording) | m5 |
| 86, 90, 91, 92 | met | descriptions in JSON; picker label `portal.js:22875` |
| 96 | partial | owner's average test exists; "Asha sees the name, not the progress" not asserted. Inferred met: the tree gives live figures for own objectives only |

**The untested ACs you asked about:**
- **AC-43** is a real gap: not built.
- **AC-65** is a real but small gap: wording.
- **AC-74** is built; it only lacks a test.
- **AC-75** is partial; a missing link.
- **AC-84** is a real wording gap. The old table is still shown and still not shut, so "nothing changed" holds.
- **AC-44 and AC-96** are test gaps, not code gaps, as far as I read.

## NFR and the seven dimensions

| Dimension | Impact analysis / 03 said | Found |
|---|---|---|
| Performance | neutral | **worse for everyone.** M2: tree N+1 in all cycles. m1: card reads per person. m6: extra lock and `get_doc` on every KPI save. The hourly job adds 2-4 reads per goal. 363-person generate: not checked |
| Security | better | better: SEC-1/5/6/7/9/10 have mechanisms. One new `ignore_permissions` is in the ceiling table. M3 is an access change on deploy that nobody has counted |
| Reliability | neutral | neutral: one writer, a savepoint, logs with names only. A failure leaves a stale stored figure; the live pages read facts fresh |
| Scalability | neutral | slightly worse: M2, m1 |
| Maintainability | neutral | neutral. `kra_scoring.py` is 908 lines, but it is the one place for these rules |
| Data integrity | better | better: the 179 flag is kept, frozen rows follow the copies. m2 is a preview error only |
| Compliance / privacy | better | better; see the table below |

**179 interlock (proven by reading):**
- `goals_api.approve_goal_update` wraps only the `actual_progress`/`progress_pct` write in `if approved and not is_measured(goal)`. The `goal.flags.alvoraa_approval_write = True` line is unmoved.
- In `hooks.py`, every 179 entry is still there (the diff only adds; the two `on_trash` strings became lists that keep the old entry).
- `recalculate_objective` sets `APPROVAL_WRITE_FLAG`.
- Check-ins never feed the score: no check-in read in `kra_scoring.py` (whole file read).

## Compliance

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| PRIV-1: overall score only via `get_goal_score`, subject after release | `public_objective`/`public_area` whitelist keys; `get_goal_score` stage rule; Desk Appraisal blocked for non-HR (`has_appraisal_permission`) | R `ac76_to_ac79`, `score_is_in_no_other_answer` | discharged |
| PRIV-2: no figure in logs | `log_error` messages carry names only | Q `ac94`, `ops_36` | discharged; exports, bells and prints are a diff read only |
| PRIV-3: one function, sum = stored | `compute` everywhere; `resync_frozen_rows` | R `ac76`, Q `ac82` | discharged; nit on rounding |
| PRIV-4: no new DocType or cache | one JSON field and one Custom Field | diff read | discharged |
| SEC-1/2: guide reader rule and answer shape | `_may_read_guide`, exact keys | X matrix | discharged |
| SEC-5: lock after approval | `refuse_changes_after_approval`, delete, membership | X | discharged (By KRA only, Administrator exempt: accepted 16 Dec) |
| SEC-6: no typed progress or manager rating | `_refuse_typed_progress_on_measured`, `save_review_item_rating` | A `ac38`, R `ac80` | discharged |
| SEC-7/8: generate scope, anyway re-checked | `_hr_generate_scope`, `_by_kra_holds` | R (order-dependent, M1) | partial until M1 is fixed |
| SEC-9: who opens the goal score | `get_goal_score` | R `who_may_open` | discharged |
| SEC-10: HR reads by company | `permissions.py` | X | discharged; M3 needs the count |
| Audit of score movement | Version row and audit log on the goal; the Appraisal score moves by `db_update` with no Version | none | partial: it can be rebuilt from the review copies, but there is no before/after row on the Appraisal |

## What to delete

- Nothing large.
- `kra_api._kra_rows` builds rows that `get_kra_guide` immediately copies again. Fold the two into one.
- `performance_api._hr_scope_companies` is a one-line wrapper. Call `hr_scope_companies` directly.

## What was done well

- **The maths is pure.** `compute` takes plain dicts, rounds half-up explicitly, and drops `pct`/`adds` from a waiting level instead of hiding them in the browser. So nothing leaks through a hidden level.
- **The written sum is built on the server** (`explain`). The browser cannot add it up differently.
- **The cycle mark** is a server-only flag plus a validate guard. Desk and REST cannot forge "By KRA".
- **The 179 interlock is surgical:** one wrapped write and an unmoved flag.
- **The Desk HR scope** uses a subquery, so the SQL does not grow with headcount.

## Confidence

- **Proven:** the code paths named above, the three module runs, the pollution on fresh178 (SQL), and where the 178 files sit in CI.
- **Inferred:** CI part 4 is green today, because the five earlier files create no goals.
- **Not checked:**
  - the DOM suite and the other modules (reported in 04, not re-run)
  - a real browser or phone, and prototype parity pixel by pixel (I spot-checked strings only)
  - the 363-person generate time
  - the M3 counts on live tenants
  - AC-14's snapshot

**Subtract pass:** I removed a draft finding on the employee working out her own score from area figures; that is the agreed design. I also removed one on branch scope in `get_goal_score`; it matches the existing review rule.

---

# Re-review 1 (16 Dec 2026)

**Verdict: SHIP WITH FIXES. Both earlier blockers are fixed. One new P2 is left: in an old "Item weights" cycle, a System Manager (the CXO) or a branch-limited HR person who picks someone outside their guide scope still sees the area list vanish and a new sentence, so AC-51 does not hold for them. The fix is two lines on the server.** Nothing here is P0 or P1. `SHIP WITH FIXES` means ready to ask for deploy approval once the P2 is fixed or accepted in writing. Surbhi decides.

**Where I looked.** Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip `60f755050`. The fix round was rebased, so `7731b8297` is no longer an ancestor; I compared the two trees (`git diff 7731b8297..60f755050`). Containers `a178-bench`/`a178-db`/`a178-redis` mount this worktree (proven with `docker inspect`). Site `fresh178`.

**What came in with the rebase (proven, read).** `70b1dde9a` and `123183205`, slice 180: `test_grooming_card_180.py` now lets two counts differ by 2 and counts `tabPermission Type` apart, plus 180's notes. Test-only; no 178 file touched. **`origin/dev` has moved one more commit since:** `6d026a6dc` ("two more borrowed records made locally"), touching `test_encashment_043.py` and `test_erpnext_integration_178.py`. That second file belongs to ticket ALV-178 (Frappe HR payment hooks), not this slice, and the slice does not touch either file. A rebase is needed before any push. It should be clean (inferred: no file overlap).

**What I ran (proven):**
- `test_kra_scoring_178_review`: 28 run, OK (was 3 of 24 failing at my first review).
- `test_kra_scoring_178_access`: 25 run, OK.
- DOM file `portal_kra_178_test.js` on the host: 98 passed, 0 failed. This matches the figure in 03.

**Not run by me:** the other 33 portal modules, the `alvoraa_goals` app, the full DOM runner, and the static checks. Those figures in 03/04 are reported, not re-proven. I did not break any test myself (read-only brief); for "can it fail" I read each test against the old code, and the engineer's break results are in 03.

## Earlier findings: status

| Finding | Status | Evidence |
|---|---|---|
| **B1 AC-51** old-cycle Create New Goal | **Fixed for the normal case; partly for HR/CXO (see N1)** | `kra_api.py` `get_kra_guide` returns `{designation, by_kra: 0, kras: []}` when the person's current cycle is not By KRA. `portal.js` `gpLoadKras` fills the old "Title (40%)" list again from `get_my_kras`; `gpFillKraSelect` builds exactly dev's options (`"- None -"`, `title + "  (" + weightage + "%)"`), proven by comparing with `123183205`. The template select is visible again, as on dev. While loading: no words, today's select. On a failed call: no words, today's select. DOM asserts for all three pass (run). Server: `X test_ac51_in_an_item_weights_cycle...` (in the access module). The guide call is still made; the answer carries nothing. Acceptable, recorded in 03 |
| **B2 AC-43** save with no area ticked | **Fixed** | `gpSubmitCreateGoal` refuses with "Pick the area it belongs to, or choose No area." when radios show, none is ticked, and it is a new goal. DOM: error text, no `create_goal` call, "No area" ticked creates with `kra` undefined. Each would fail on the old code (read) |
| **M1** test isolation | **Fixed for generate; a smaller copy came back in a new test (N3)** | `Gen178.generate` defaults `attach_ongoing=0`; the old-cycle test passes 0; `tearDown` clears S178 cycle tags. The `_review` module now passes on fresh178, the same site where it failed 3 of 24 (run) |
| **M2** tree N+1 | **Fixed** | `performance_api.py:2521`: the distinct cycles first, then one `is_by_kra` each. `X test_m2_the_tree_reads_each_cycle_once...` counts calls with 1 and 5 measures; the old per-KPI code gives 1 vs 5, so it can fail |
| **m2** wrong "after" figure | **Fixed** | `kra_scoring.shape_live` stamps the counted copy `approved_on=now_datetime()`. `R test_m2_an_absolute_reading_on_the_same_date...` asserts (40, 60), then approves and checks the stored figure equals the card's after. The old code gave (40, 40) (read; matches 03's break) |
| **m4** Generate N count | **Fixed** | `hr_ready_list` adds `anyway_people` (no fix-first cause); the browser uses only those and removes duplicates in `pfAnywayIds`. A row with nobody gets "Fix the cause above first..." and no button. `R test_m4...` and the DOM "counted once" test would fail on the old lists (read) |
| **m5** wording AC-65 / AC-84 / AC-75 | **Fixed** | AC-65: second line when the `goal_updates` part exists (`portal.js:8651`), spec wording exact. AC-84: `prGoalScoreShell` label and sentence for `by_kra === 0`, spec wording exact, old table still shown, no score call. AC-75: "and N more." plus a link. One DOM test each (run, pass) |
| **M3** who loses access on deploy (count) | **Not addressed; still open** | No count on `dtc`, `aahr`, Grace in 03/04. Still P2 for Surbhi. Fix round M-3 (security's finding) makes it slightly wider; see (b) below |
| m1 card reads, m3 one click two decisions | accepted by Surbhi (03) | not re-reviewed |
| m6, m7, m8 | **not addressed** | m6: `recalculate_objective` still locks before `is_measured` (not changed in the diff). m7: the upstream docs are still untracked in the main checkout, not on this branch (proven: `ls` there, absent here). m8: not in the diff |

Also fixed (security review items, read): `has_approved_reading` counts approved Goal Progress Update and Goal Evidence; `LOCKED` adds the reading window and goal dates. Both run only for a By KRA cycle (`_after_approval` returns early otherwise), so old cycles are untouched (proven by reading `kra_scoring.py:562-568`). Dates are compared through `_lock_value`, which normalises text and date objects, so an unchanged date sent as text does not trip the lock (read, `review_items.py:1840`). `get_goal_score` now needs the manager to be Active.

## New findings

**N1 (P2, Major). AC-51 still fails for the CXO and for branch-limited HR: in an old cycle the area list vanishes and a new sentence appears.**
- **State.** A user with System Manager (any HR role or none, no Company User Permission), or an HR person limited to one branch. An old "Item weights" cycle. The switch is off, so this is every cycle on every tenant.
- **What happens.** `get_manageable_employees` (`goals_api.py:476-493`) lists everyone in `permitted_companies()`, which gives a System Manager every company (`access.py:249`) and gives HR their companies without a branch limit. `_may_read_guide` (`kra_api.py:120-141`) refuses a System Manager with no HR role, a System Manager with an HR role but no Company permission (`approval_lock._in_hr_scope:135-146`), and HR outside their branch. `get_kra_guide` refuses **before** it reads the cycle mark (`kra_api.py:163-166` comes before the new `by_kra` check). The browser's refusal branch (`portal.js` `gpLoadKraGuide` `.catch`) hides the select, empties it, and shows "The Key Result Areas are not shown to you for this person... Until then it counts nowhere." Every such pick also writes a 178-SEC-1 line to `security.log`.
- **Why it is wrong.** On dev today that person sees the "Title (40%)" list. AC-51 and Surbhi's follow-up decision say old cycles stay unchanged. If HR has made the area mandatory (`kra_link_mandatory`), an active goal with no area is refused by `validate_goal_kra` (inferred: depends on the status the form saves with), so the CXO may now be unable to save one they could save before.
- **Proven by reading**, not by a run: I traced the three functions; I did not log in as such a user.
- **Smallest fix.** In `get_kra_guide`, read the cycle mark first; when it is not By KRA, answer `{designation: "", by_kra: 0, kras: []}` without the reader check. This tells the caller only that the person's cycle is not By KRA, to someone who may already create that person's goal. The refusal then only ever happens in a By KRA cycle, where it is meant to. One server test: a System Manager with no HR role, old cycle, gets `by_kra: 0` and no 178-SEC-1 line.

**N2 (P2 before switching By KRA on; P3 now). Reopening Create New Goal asks the guide about the last person picked, not the person shown.** This was already there at my first review and I missed it.
- **What happens.** `gpOpenCreateGoal` calls `gpLoadKras()` (which calls `gpLoadKraGuide()` at once, reading `#gp-c-employee`) **before** `gpFillGoalEmployees()` resets the picker to "(me)". Setting the value in code fires no `change`, so the guide is never asked again (`portal.js:21787` and `:21800`; `gpFillGoalEmployees` read in full).
- **Example.** A manager makes a goal for Asha, closes the form, and opens it again for herself. In a By KRA cycle she sees Asha's areas and counts under "Your areas", and AC-43 makes her pick one of them, so her own goal gets one of Asha's areas and counts nowhere. In an old cycle, after an N1-type refusal for the last person, her own form also loses the select.
- **Smallest fix.** Call `gpLoadKraGuide()` in the `.then` after `gpFillGoalEmployees()` in `gpOpenCreateGoal`, and not from `gpLoadKras`. One DOM test: open for E2, reopen, assert the guide call's `employee` is the self row.

**N3 (P3). The new M-3 test claims other modules' goals again.** `test_m3_the_attach_step...` ends with `attach_ongoing_to_cycle(self.cycle)` as `hr_user`, with no `employee`. That claims every live goal in Company A that has no cycle or sits in a Completed cycle, and commits (`performance_api.py:1298`). `tearDown` then sets them to no cycle, so a goal that was in a Completed cycle loses that tag for good. This is M1 on a smaller scale. Fix: pass `employee=self.emp` in that call. The test also has the same `assertFalse` line twice (nit).

**N4 (P3, question). The AC-84 label shows on every review on every tenant from deploy, with the switch off.** The wording is the agreed design (01b, AC-84). But on a tenant that never turns KRA scoring on, a cycle made after this release also reads "This cycle started before KRA scoring". That is not true for such a cycle. **Should know:** did Surbhi mean the label for tenants with the switch off? Ranked P3 meanwhile. Same question, smaller, for the AC-65 line about "a reading on a measure" on every manager's empty Approvals page.

**N5 (P4).** In an old cycle, changing "Goal for" now rebuilds the select (`gpLoadKraGuide` on `onchange`, `growth-modals.html:47`), so an area picked before the person is cleared. Dev keeps it. The form puts "Goal for" first, so few will meet it.

## The three engineer choices

- **(a) AC-75 link to `/app/individual-goal?appraisal_cycle=<cycle>`. Accept, for now.** The link only reaches HR (the ready list is HR-only). Desk applies the same company scope (SEC-10 query condition), so it widens nothing. The cycle name is URL-encoded and the text escaped (read). The limit: the hidden rows include people with no goal (no template, empty area), and a goal list cannot show them. So the link label "See everyone in this cycle" promises a little more than it gives. It is still the smallest thing that meets "a link". Needs Surbhi's yes, as 03 says.
- **(b) M-3 also narrows the stand-alone `attach_ongoing_to_cycle`. Accept.** No screen calls it alone (grep of all `.js` and `.html`: only `hr_generate_appraisals` calls it). Generate already refused out-of-scope users before attach ran, so the visible change is small: a branch-limited HR person no longer pulls other branches' goals into the cycle. Those goals are attached when their own HR generates. A System Manager with no HR role calling it over REST is now refused with 178-SEC-7. Two copies of the scope rule would be worse. The cost: it adds to the people M3 asks Surbhi to count, so put it in that count.
- **(c) A refused guide call still hides the select. Accept in a By KRA cycle only; reject in an old cycle.** The reason given (never show your own areas under someone else's goal) is right for By KRA. But in an old cycle the "Title (40%)" list *is* the caller's own areas under someone else's goal, for every line manager, by design of AC-51. So hiding it there protects nothing and breaks AC-51 (N1). The N1 server fix settles it without touching the browser.

## Updated AC table (only rows that changed)

| AC | Was | Now | Evidence |
|---|---|---|---|
| 43 | not met | met | B2 above |
| 51 | not met | partial | met for self and line managers; not for CXO and branch HR (N1) |
| 65 | partial | met | DOM test, spec words |
| 74 | met, untested | met, untested | unchanged in the diff |
| 75 | partial | met, target pending her yes | (a) |
| 84 | not met | met; N4 question | DOM test |

## NFR, before vs after this round

| Dimension | At first review | Now |
|---|---|---|
| Performance | worse (M2, m1, m6) | better than before: M2 gone. m1 accepted. m6 still open. The guide adds 2 reads in old cycles (cycle mark), within the 12-read test (reported, OPS-20) |
| Security | better; M3 uncounted | better. Locks wider in By KRA only. M3 count still missing |
| Reliability | neutral | neutral. A failed guide call now says nothing, so a By KRA user does not learn it failed (accepted trade-off in 03) |
| Data integrity | better | better; "after" preview corrected |
| Compliance / privacy | better | unchanged; no new data in logs (read) |

## What to delete

- Nothing new. The two items from my first review (`_kra_rows` fold, `_hr_scope_companies` wrapper) are still there. Low value; backlog.

## What was done well

- **The answer says what kind of cycle it is, and the browser obeys it.** One extra key, `by_kra`, instead of a second call or a client-side guess.
- **"Generate anyway" now counts from the server's own rule** (`anyway_people` uses `FIX_FIRST`), so the number on the button and the reviews made can no longer disagree.
- **Each fix came with a test that was broken once and seen failing**, and the earlier 3 failures on fresh178 are gone on the same site.

## Confidence

- **Proven:** the diff read in full; the two 178 server modules and the 178 DOM file run here; the rebase's incoming commits read; dev's original select code compared.
- **Inferred:** N1 and N2 by tracing code, not by a run; the clean rebase onto `6d026a6dc`.
- **Not checked:** the other modules and static checks (reported only); a real browser; the M3 counts on live tenants.

**Subtract pass:** I removed a draft point that the failed-call path in a By KRA cycle lets a goal keep an off-role area: 03 already names that cost and the ready list flags off-role goals. I also removed a point on raw SQL in `tearDown`: it is test code, and the Frappe-first rule is about app code.

---

# Re-review 2 (17 Dec 2026)

**Verdict: SHIP WITH FIXES, for a release with KRA scoring switched off. Every fix-round-2 item is done and tested. One new finding, missed in my two earlier rounds: the manager's and HR's view of a By KRA review never learns the cycle is By KRA (N6). It cannot be met while the switch is off, but together with security's N-3 and N-4 it blocks switching KRA scoring on.** The M3 count of who loses access on deploy is still open (P2, needs Surbhi's written acceptance or the count). Nothing is P0. Surbhi decides.

**Where I looked.** Worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip `bd575cf94` (code `af2ddcd39`, docs `8383d79f5`). Base `origin/dev` `193f1c26f`; I fetched again and `origin/dev` has not moved, so no further rebase is needed. Containers `a178-bench`/`a178-db`/`a178-redis` mount this worktree (proven, `docker inspect`). Site `fresh178`.

**What I ran (proven):**
- `test_kra_scoring_178_access`: 27 run, OK.
- `test_kra_scoring_178_review`: 29 run, OK.
- `test_portal_security_010.test_sec16_ignore_permissions_does_not_grow`: 1 run, OK (both 178's and 181's ceiling rows present after the rebase).
- DOM `portal_kra_178_test.js` on the host: 103 passed, 0 failed. Matches 04.
- Note: an earlier attempt to run two single classes overlapped the security probe's "SR2" records (03:11:48-03:12:15 UTC) and printed no result; I do not count it. The full-module runs above started after the window.

**Not run by me:** the other portal modules, `alvoraa_goals`, the full DOM runner, static checks. Those figures in 04 are reported, not re-proven. I did not break tests myself (read-only brief); for "can it fail" I read each test against the old code and rely on the engineer's break results in 03 where stated.

## Fix-round-2 items

| Item | Status | Evidence |
|---|---|---|
| **N1** guide answers old cycles before the reader check | **Fixed** | `kra_api.py:163-170`: `cycle_by_employee` first; an existing person whose current cycle is not By KRA (including a company with no cycle, since `is_by_kra(None)` is False) gets `{designation: "", by_kra: 0, kras: []}` with no reader check and no log line. An unknown or empty employee is not in the map and still reaches `_may_read_guide`, which refuses (read `goals_api.py:147-159`). Test `test_n1_...` first proves both actors are refused in By KRA (2 SEC-1 lines), then gets the old answer with 0 lines. Against the old order it raises PermissionError, so it can fail (read; matches 03) |
| **N2** picker resets before the guide call | **Fixed** | `gpLoadKras` no longer calls the guide (`portal.js:21639`); `gpOpenCreateGoal` clears the guide box, shows the select, and calls `gpLoadKraGuide()` in the `.then` after `gpFillGoalEmployees()` (`portal.js:21800-21803`). `gpOpenEditGoal` never called the guide, unchanged. DOM test picks E2, closes, reopens, and asserts exactly one guide call with `E1`; the old code calls with E2 (read; 03's break) |
| **AC-84 `kra_on`** | **Fixed for the employee view** | `get_my_review` returns `kra_on = int(new_cycles_on())`, which is true only for config exactly "1" (`kra_scoring.py:173-175`). `prGoalScoreShell` shows the label only when `by_kra === 0 && kra_on`. Server test walks `"1", 1, None, "0", "true", ""` and restores the config; DOM tests both cases. Manager/HR view: see N6 |
| **AC-75** | **Fixed** | Link text "See this cycle's goals in Desk", target unchanged; DOM matches the exact text (`^...$`) |
| **N3** M-3 test claims other goals | **Fixed** | the last attach passes `employee=self.emp`; the duplicate line is gone; a new assert that only `S178`-named goals come back (all this slice's test goals carry the `S178` tag) |
| **5a** refusal keeps the select hidden | **Fixed** | DOM asserts `display: none` and no pickable option after a refusal. A refusal can now only come from a By KRA cycle (N1), which is where Surbhi accepted hiding it |
| **N-1 / N-2** target and goal type locked | **Fixed** | both added to `LOCKED["Individual Goal"]` (`kra_scoring.py:510-512`). Target is a Float, so `_lock_value` compares `"10"` and `10.0` as equal; an edit that resends the same target does not trip. Goal type defaults to Business, so a resend of the shown value does not trip either. The lock still runs only after an approved reading in a By KRA cycle. Test saves with `ignore_permissions` so only the lock can refuse, checks the stored value is unchanged, and lets the manager change the target. 03 records the break result for each field |
| N4, N5, the flash | **Closed by Surbhi's decisions of 17 Dec** | — |

**Rebase interaction (proven, read).** The 13 incoming commits touch `alvoraa_portal/hooks.py` (slice 181) and 181 touches `test_portal_security_010.py`; `test_erpnext_integration_178.py` came in with `6d026a6dc` (ticket ALV-178, not this slice) and the slice does not touch it. **178's hook changes are in a different file**, `alvoraa_goals/hooks.py`, on Individual Goal, KPI and Appraisal Cycle. 181's hooks are on Salary Slip (`onload`), Company (`validate`) and Payroll Entry (`onload`), plus two `doctype_js` lines. No doctype in common, so no ordering or overwrite between them. In `test_portal_security_010.py` each slice adds its own ceiling row (181: `recovery_limit.py: 2`; 178: `kra_scoring.py: 1`); the test passes with both (run).

## New finding

**N6 (P1 before switch-on; P2 for this release). In a By KRA cycle, the manager's and HR's review screen behaves as if it were an old cycle.**
- **State.** A By KRA cycle (only possible after the switch is on). The manager or HR opens the review, which loads through `get_manager_review`.
- **What happens.** `get_manager_review` returns an explicit dict (`performance_api.py:5381-5415`) with no `by_kra` key (proven: no `by_kra` anywhere in that function). The browser reads `_pr.data.by_kra` in four places, all of which then take the old-cycle path:
  - `portal.js:28459` shows a "Manager rating" box on every item. The server refuses each save (SEC-6, `performance_api.py:5053`), with a security.log line each time. A button that fails.
  - `portal.js:27621` shows "Fill empty ratings from attainment"; it returns nothing.
  - `portal.js:27525` and `:27636` never draw the goal-score card or load it, so the manager never sees the sum or the line "You no longer type a rating on each measure..." that AC-80 and 01b (manager view) require. The whole non-own branch of `prGoalScoreShell` is unreachable.
  - The AC-84 label never shows in this view either (no `by_kra`, no `kra_on`).
- **Why it is wrong.** AC-80's last sentence is not met, and the manager is offered an input the server refuses. No test covers it: the DOM fixture only boots `get_my_review` with `viewer_role: ""`, and `test_ac80` checks only the server refusal. I marked AC-76-80 "met" in my first review; that was wrong for AC-80's display line.
- **Why not P1 now.** While `kra_scoring_new_cycles` is not "1", no cycle is By KRA, so no client can meet this. It blocks switching KRA scoring on.
- **Smallest fix.** Add `"by_kra": int(kra_scoring.is_by_kra(ap.appraisal_cycle))` and `"kra_on": int(kra_scoring.new_cycles_on())` to the `get_manager_review` return. One server test that the key is there for a By KRA review, and one DOM test that boots `get_manager_review` with `by_kra: 1` and asserts no rating input, the note, and a `get_goal_score` call.

**N7 (P4, for the security reviewer to weigh, not a fix request).** After N1, any signed-in user with the goals feature can ask `get_kra_guide` about any employee ID and learn two things: the ID exists, and whether that person's current cycle is By KRA (old cycle: an answer; By KRA: a refusal). 03 names this. It reveals no name, role or area. I accept it.

**Security's N-3 and N-4** (un-cancel, `upload_date` on approved evidence) are reported by the security review and I do not repeat them. They do not change this verdict for a switched-off release; they join N6 on the switch-on list.

## AC table (only rows that changed)

| AC | Was | Now | Evidence |
|---|---|---|---|
| 51 | partial | met | N1 |
| 75 | met, target pending | met | wording per Surbhi; target accepted |
| 80 | met (my error) | partial | refusal met; manager view not met (N6) |
| 84 | met; N4 question | met for the employee view, only where the switch is on; not shown to manager/HR (N6) | `kra_on` tests |

## NFR, before vs after this round

| Dimension | Re-review 1 | Now |
|---|---|---|
| Performance | better; guide +2 reads in old cycles | slightly better: old cycles skip the reader check and the designation read |
| Security | better; M3 uncounted | better: target and goal type locked. N7 accepted. M3 count still missing |
| Reliability | neutral | neutral. If `get_manageable_employees` fails, the guide is now not asked at all and the old select stays (inferred from `portal.js:21803`); the form also had no picker in that case before, so P4, no action |
| Data integrity | better | better |
| Compliance / privacy | unchanged | unchanged; old-cycle calls write no log line at all now |

## Switch-on list (open, all must close before `kra_scoring_new_cycles = "1"` anywhere)
N6 (this review), security N-3 and N-4, M-4 (ALV-713), and the M3 count.

## What to delete
Nothing new.

## What was done well
- **N1 fixed in the order of the checks, not with a second endpoint.** The cycle question comes first, so old cycles never meet the 178 permission rule at all.
- **The N1 test proves its own setup.** It shows both actors are refused in By KRA before it shows they are not refused in an old cycle, so a passing old-cycle half cannot be an accident of the fixture.

## Confidence
- **Proven:** the fix diff read in full, plus `get_kra_guide`, `cycle_by_employee`, `refuse_changes_after_approval`, `_lock_value`, `update_goal`, `get_manager_review`'s return and every browser read of `by_kra`; the runs listed above; the rebase overlap.
- **Inferred:** N6's on-screen effect, by reading code, not a browser run; can-fail for the new tests, from reading plus 03's break results.
- **Not checked:** a real browser or phone; the other modules and static checks; the M3 counts on live tenants.

**Subtract pass:** I removed a draft nit that the N1 test's "HR limited to another branch" may be refused for a missing Company permission rather than the branch; either refusal is enough for what the test proves. I also removed a point about blank `goal_type` tripping the new lock, because new goals default to Business and only By KRA cycles are locked.

---

# Re-review 3 (17 Dec 2026)

**Verdict: SHIP WITH FIXES, for a release with KRA scoring switched off. N6 and security's N-3 and N-4 are fixed, tested, and each new test can fail. Nothing found in this round. The only open item from Re-review 2 is the M3 count (P2): who loses access on deploy still needs Surbhi's written acceptance or the count. With M3 settled this round adds nothing that blocks switch-on. Surbhi decides.**

Where I looked: worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip `4c777f9b4` (code `b3f6a5768`, test fix `645dc81dd`). Tests on site `fresh178`, stack `a178-*` (the worktree is bind-mounted into `a178-bench`, so it ran this code). I read the round-3 diff in full, plus `approval_lock.py` in full, `refuse_changes_after_approval` with `_after_approval` and `LOCKED`, `get_manager_review` around the new keys, the four `by_kra` reads in `portal.js`, and every `upload_date` reference outside the tests.

## What I ran (proven, my runs)

| Module | Result |
|---|---|
| `test_kra_scoring_178` | 17 + 1 OK |
| `test_kra_scoring_178_access` | 28 OK |
| `test_kra_scoring_178_review` | 30 OK |
| `test_kra_scoring_178_page` | 9 OK |
| `test_kra_scoring_178_qa` | 5 OK |
| `test_self_approval_block_179` | 42 OK |
| `test_self_approval_block_179_qa` | 17 OK |
| `portal_kra_178_test.js` (DOM), scratch copy with two extra checks | 110 passed, 0 failed (108 of them are the engineer's) |

Not run by me: the other portal modules, `alvoraa_goals`, the static checks, a real browser.

## The three fixes

**N-3, un-cancel (met).** `kra_scoring.py:583` now treats a move into Cancelled and a move out of it the same. The owner is refused; HR and the line manager pass through `may_change_after_approval`, as for a cancel. A KPI gets its own message ("...Ask your manager or HR to restore it."). An Individual Goal gets the general one ("...its status cannot be changed here"). That is clear enough. Re-sending the same status is no change, and the test shows it.
- **The engineer's gap is now closed (proven, my run).** I patched the old rule back in for Individual Goal only, with KPI left fixed, and ran the N-3 test. It failed with `PermissionError not raised : Individual Goal`. Without the patch it passed. So the Individual Goal half of the test catches a fault in the Individual Goal path by itself. (I ran this as a one-off script copied into `a178-bench` `/tmp` and deleted it afterwards. No repo file was changed.)

**N-4, ALV-716, `upload_date` on evidence (met; minimal; I found no case where it refuses a save it should allow).** This is in 179's live lock, so I read it closely:
- **Size.** The change adds `upload_date` to the evidence row's frozen tuple, and to the date branch of `_same_form`. That is two words in one file and nothing else.
- **The same value in another format.** The comparison is `cstr(getdate(...))` on both sides, so a string, a datetime, a date, or a value with microseconds all compare equal. The test re-sends all three forms. A change of time inside the same day is allowed. That is harmless: the review window reads `upload_date` by date (`review_items.py:608`, `:712`).
- **The server's own writers.** Proven by grep. Only two places write `upload_date`: `goal_api.py:89` and `evidence.py:14-15` (a `before_insert` filler). Both are for new rows, and the lock only compares existing rows. Approve and reject write the row with `frappe.db.set_value` (`evidence.py:120`, `:138`), which runs no parent hook. The other approve paths set the approval flag (`performance_api.py:589`, `goals_api.py:977`, `:1308`, `goal.py:111`, `kra_scoring.py:464`). None of them moves `upload_date`.
- **An empty value.** Old rows with no `upload_date` compare `""` to `""`, so nothing is refused.
- **Scope note (P4, wording only).** The commit and the brief say "approved evidence". The frozen tuple actually applies to every existing evidence row, whatever its status (`approval_lock.py:84` `elif`). That matches how `value` and `extracted_date` already work, and no code edits `upload_date` on a waiting row. The real effect: HR can no longer change the upload date of a *waiting* row by hand in Desk. I accept that. It is the stricter and consistent reading.
- **Can fail (inferred, from reading).** Without the tuple entry, the yesterday save goes through and `assertRaises` fails. Without the `_same_form` entry, a string compared with a datetime differs, so re-sending the same value is refused and the test errors.

**N6, the manager review knows a By KRA cycle (met).** `get_manager_review` returns `by_kra` (from `is_by_kra(cycle_name)`, where `cycle_name = ap.appraisal_cycle`) and `kra_on`. The test sets the switch and restores it in `finally`. It checks manager and HR in a By KRA cycle, and the manager in an old cycle. Without the fix it raises `KeyError`, so it can fail.
- **DOM, By KRA cycle.** The screen shows the AC-80 line and makes one `get_goal_score` call. There is no fill-from-attainment button and no `.pr-rating-inp` box.
- **DOM, old cycle.** No note, no card, no score call, and the fill button is kept.
- **The engineer's second gap is now closed (proven, my run).** I added two checks to a scratch copy of the DOM test. (1) The old-cycle manager review still draws the per-item **Manager rating** input: PASS. (2) The By KRA review still draws its items (comment box present): PASS. Check (2) matters because it shows that "no rating box" in By KRA is real. Without it, a screen that drew no items at all would also pass.

## Findings
None new. Still open from earlier rounds: the M3 count (P2), and M-4 / ALV-713 as tracked.

## AC table (only rows that changed)

| AC | Was | Now | Evidence |
|---|---|---|---|
| 80 | partial (manager view, N6) | met | N6 server and DOM tests, plus my old-cycle check |
| 84 | met for the employee view | met for the manager and HR views too | `kra_on` in `get_manager_review`, N6 test |

## What to delete
Nothing.

## What was done well
- **N-4 changed the one place the rule lives**, the frozen tuple and the date comparison. There is no new hook and no new flag.
- **The N6 server test sets the switch it depends on and restores it**, so it does not depend on the site's config.

## Confidence
- **Proven:** the diff read, the runs above, the Individual Goal break run, the two extra DOM checks, the `upload_date` writer grep.
- **Inferred:** can-fail for the N-4 and N6 tests, from reading. 03's break results agree.
- **Not checked:** a real browser or phone; the other portal modules and static checks; any live tenant's data.

**Subtract pass:** I removed a draft concern that Desk might send `upload_date` in the user's time zone. Frappe converts it back to system time before save, and the comparison is by date anyway. I also removed a restatement of the 179 lock's design, which earlier rounds already covered.

# Re-review 4 (17 Dec 2026): the writer sweep

**Verdict: SHIP WITH FIXES, for a release with KRA scoring switched off. All three round-4 changes do what they say, and each new test fails when its fix is undone (my runs). The legitimate actions still work (my runs). Security's two switch-on blockers, R3-1 and R3-2, are closed. Two things are new: the HR company rule on `update_goal_status` takes effect on deploy for every tenant and every cycle, switch or no switch, so it joins the M3 count (P2, Surbhi); and the inventory's row 17 is not "server-only", which needs one answer from Surbhi before switch-on (P3, provisional). Surbhi decides.**

Where I looked: worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`, tip `a3be2bfc8`, code `e254f0711`, working tree clean. Tests on site `fresh178`, stack `a178-*`; `a178-bench` bind-mounts this worktree's `alvoraa_goals`, `alvoraa_portal` and `hrms` (proven, `docker inspect`), so the runs used this code. I read the round-4 diff in full, `update_goal_status` in full, `refuse_changes_after_approval` with `_after_approval` and `may_change_after_approval`, `hr_scope_companies`, `_in_hr_scope`, `approver_kind`, `access.permitted_companies`, `recalculate_progress`, `recalculate_all_progress`, `attach_ongoing_to_cycle`, `write_back`, `save_review_item_definition`, `change_definition`, the portal's `updateGoalStatus` and the drawer that draws it.

## What I ran (proven, my runs)

| Run | Result |
|---|---|
| `bench --site fresh178 run-tests --module alvoraa_portal.tests.test_kra_scoring_178_access` | Ran 32, OK |
| The four new tests, unchanged code | 4 ok |
| Lock call taken out of `update_goal_status` (monkeypatch) | `test_r3_1_...` FAIL: `PermissionError not raised` |
| Old HR rule put back (any HR role = every company) | `test_alv717_...` FAIL: `PermissionError not raised` |
| `is_future_plan` taken out of `LOCKED` | `test_r3_2_...` FAIL: `PermissionError not raised` |
| Old `recalculate_progress` (no Cancelled guard) | `test_an_approval_does_not_restore_...` FAIL: `'Completed' != 'Cancelled'` |
| My legitimate-path check (one extra test, scratch only) | ok, see below |

All break runs and the extra check were one script, copied into `a178-bench:/tmp`, patching modules in memory. No repo file was changed. The script created one test user (`s178.smhr2`) and one Employee on `fresh178`; it is a test site.

Not run by me: the other 178 and 179 modules, the other portal modules, `alvoraa_goals`, the DOM runner, the static checks, a real browser. 04's counts for those are the engineer's, not mine.

## The three changes

**R3-1 and ALV-717, `hr_api.update_goal_status` (met).** It loads the goal, sets the new status on the document, asks `refuse_changes_after_approval`, then writes with `set_value` as before (`hr_api.py:3868-3892`). `get_doc_before_save()` is empty on a freshly loaded document, so `before` is a fresh read and only `status` differs. That is correct. Access: own goal, or a direct report (Active), or the goal's company is in `hr_scope_companies()`.

Legitimate actions, proven by my extra check on `fresh178`:
- Before any approval the owner can still cancel, restore and mark Completed (the live behaviour on main is kept).
- After an approval: HR cancels and the line manager restores; the engineer's test covers the other way round and the owner's Completed.
- An Active objective with no measures that reaches 100% from approved evidence still becomes Completed.
- A System Manager + HR Manager with a Company B permission only is refused on a Company A goal.

**R3-2, `is_future_plan` (met).** In `LOCKED["Individual Goal"]` (`kra_scoring.py:511-512`). The only writer in code sets it on a new document (`performance_api.py:4956`, `insert`), which the lock skips. The `Check` branch in `_lock_value` (`review_items.py:1848`) is also used by `enforce_definition_lock` (`:1877`); `LOCKED_FIELDS` has no Check field, so nothing changes there.

**ALV-718, `recalculate_progress` (met).** One condition (`goal.py:102`). The hourly job (`scheduled_jobs.py:4-15`) only picks Active goals, so it never meets a Cancelled one. Approve-evidence and the `recalculate_progress` endpoint go through the same function. Note (P4, accept): this also changes old cycles, but only to stop an approval quietly un-cancelling a goal. That is a fix everywhere.

## Findings

**N7 · P2 (Surbhi's written acceptance or the count) · the HR company rule on `update_goal_status` is live on deploy, not behind the switch.** Proven by reading, and by my run.
- *State:* any tenant, any cycle, a user with HR Manager or HR User.
- *What happens:* before, any HR user could change any goal's status in any company. Now: HR without System Manager is held to their Company permissions, or their own Employee's company if they have none (`access.py:238-260`). A System Manager who also has an HR role is held to their Company permissions **with no fallback**, so with none they are refused everywhere except their own direct reports (my run printed `SMHR-NOPERM: REFUSED`).
- *Why it matters:* this is the agreed rule (01c line 69, the 176 rule), and it is a narrowing, not a leak. But it reaches main on deploy with KRA scoring off. A CXO-type login with HR roles and no Company permission loses the portal's "Update Status" on goals it used to change. Add `update_goal_status` to the M3 count. Not checked: how many such logins exist on `dtc`, `aahr`, Grace.

**N8 · P3 (provisional, one question for Surbhi, before switch-on) · inventory row 17 is not "server-only".** Proven by reading.
- *State:* a By KRA cycle, an objective or measure with an approved reading, the review in Employee Review.
- *What happens:* the employee can call `save_review_item_definition` as `subject` (`performance_api.py:5139-5153`) and lower the **target on her review copy**. `get_goal_score` builds the score from the copies (`performance_api.py:3105-3131`), so her review goal score rises. At completion, `write_back` saves the change to the live record with `WRITE_BACK_FLAG`, which `refuse_changes_after_approval` skips (`kra_scoring.py:577`).
- *What stops it today:* the manager must submit the review. The manager's screen shows "Changed in this review: target" in amber (`portal.js:28404-28413`). The design says the manager's submit counts as agreeing (`save_review_item_definition` docstring; R2, decision 6).
- *Why it may be wrong:* AC-57 and US-9 say the person cannot lower a target after approval, "on every path". The review is a path. Whether "the manager submitted the review with an amber note on it" counts as the approval is a business rule nobody has written down for By KRA cycles.
- *The question:* "In a By KRA cycle, may the employee propose a lower target inside her own review, if the manager then sends the review on?" If yes, this is closed and 03 should drop "server-only" for row 17. If no, the smallest fix is to refuse a subject's `target_value` change on a copy whose source has an approved reading, in By KRA cycles only. Ranked P3 meanwhile. It does not affect a switched-off release: `get_goal_score` refuses non-By-KRA cycles.
- Owner: Surbhi for the rule; `hrms-business-analyst` to write it.

**N9 · P4 · a refused status change leaves the dropdown on the refused value.** `updateGoalStatus` (`portal.js:18634-18656`) shows the error toast but does not set the select back. The badge stays correct. A person sees "Cancelled" in the box and "Active" on the badge until they reopen the drawer. This is old behaviour, now reachable more often. Backlog.

**Minor note, no action (P4).** `update_goal_status` holds HR to company, not branch. A branch-limited HR person can change the status of a goal in another branch of their company before any approval. After an approval, `may_change_after_approval` → `_in_hr_scope` applies the branch and refuses. This is the same company-only rule as the Desk permission (`permissions.py:174-177`, SEC-10), so I accept it.

## The inventory itself

- **My grep agrees with rows 1-19** (proven): every `frappe.db.set_value` on Individual Goal, KPI and the fact tables in non-test code is in the table (`performance_api.py:1289, 1295, 1331, 1334, 2676`, `hr_api.py:3890`, `evidence.py:120, 138`). No `db_set` or `db_update` touches those tables. The only `db_update` nearby is `resync_frozen_rows` (`kra_scoring.py:830-831`), which writes the Appraisal, not the goal.
- **Row 7, re-traced** (`attach_ongoing_to_cycle`, `performance_api.py:1228-1298`): HR only (`_require_hr`), held to company **and branch** by `_hr_generate_scope`. It moves only goals whose cycle is empty or Completed, and readings count only inside the new cycle's dates (`load_live` → `_load_facts(..., start, end)`). No owner can reach it. Safe (inferred from reading).
- **Row 17, re-traced:** see N8. The write itself is server-side; the value it carries can come from the employee.
- **Patches** (proven by grep): one patch touches these tables, `make_evidence_files_private` (`evidence_file` URL only, not a score field). This branch adds no patch.
- **Demo scripts:** `demo/seed_goals.py` and three `demo/pp_jewellers/*` scripts write goals and evidence, run by an admin as Administrator (`may_change_after_approval` returns True for Administrator). This branch changes none of them. Not run.
- **Scope word (P4):** 03 calls this "a full writer sweep" but marks patches and demo scripts as not checked. With my check above, the sweep is now complete for code, patches and demo scripts. It did not cover the review copy rows, and 03 says so.

## AC and SEC table (only rows that changed)

| Item | Was | Now | Evidence |
|---|---|---|---|
| AC-57 (target, area) | met on the save path | met on save and `update_goal_status`; **review copy path open as N8** | `test_r3_1`, `test_r3_2`, my break runs |
| SEC-5 cancel / un-cancel, Individual Goal | not met (R3-1) | met | `test_r3_1`, break run |
| SEC-5 `is_future_plan` | not met (R3-2) | met | `test_r3_2`, break run |
| SEC-10 (HR by company), `update_goal_status` | not met (any HR) | met | `test_alv717`, break run |

## NFR, before vs after this round

| Dimension | 03 says | I found |
|---|---|---|
| Security | better | better. Two owner paths closed; HR held to company. N8 open as a rule question |
| Performance | neutral | neutral: `update_goal_status` adds one `get_doc` and the lock's reads, once per click |
| Reliability | better | better: an approval no longer un-cancels |
| Data integrity | better | better |
| Compliance / privacy | better | better; N7 changes who can act on deploy (M3) |
| Scalability, maintainability | neutral | neutral; the lock is called, not copied |

## Still open
M3 count (P2, now including N7), M-4 / ALV-713 (tracked), N8 (P3, a question).

## What to delete
Nothing. The round is three small changes and four tests.

## What was done well
- **`update_goal_status` calls the existing lock** instead of copying its rules, and keeps `set_value` so a submitted goal's status still changes.
- **The Check comparison was fixed where the rule lives** (`_lock_value`), so `false`, `0` and `"0"` are one value on every locked path.

## Confidence
- **Proven:** the diff read; the access module run; four break runs; the legitimate-path run; the writer grep; the patch grep.
- **Inferred:** row 7 is safe, from reading; N8's score effect, from `get_goal_score`'s docstring and code (I did not run it).
- **Not checked:** a real browser or phone; the other test modules this round; how many logins on live tenants lose `update_goal_status` (N7).

**Subtract pass:** I removed a draft concern that HR could move their own goals into a new cycle through `attach_ongoing_to_cycle`. Readings count only inside the new cycle's dates, and this is the designed carry-over, so there is nothing to fix. I also removed a note about the old hourly job only picking submitted goals; it is old and outside this round.

# Re-review 5 (17 Dec 2026): her rule on By KRA review items

**Verdict: SHIP WITH FIXES, for a release with KRA scoring switched off (unchanged). Her rule is met on the four review-item endpoints, the manager and HR still remove, old cycles are unchanged, and the key tests fail when the fix is undone (my runs). But By KRA still cannot be switched on: I proved by a run that the employee can still take a low objective out of her own score by cancelling the live objective during her review (R5-2, P1 for switch-on, same as security's finding). One smaller fault is new in this round: a manager's agreed target can be lost on write-back after a send-back (P3). Surbhi decides.**

Where I looked: worktree `.claude/worktrees/178-kra-anchored-scoring`, branch `slice/178-kra-anchored-scoring`. Code `216658d07`, test `cd62e6903`, notes `38f309006`. Tests on site `fresh178`, stack `a178-*`, which bind-mounts this worktree (proven in Re-review 4). **Incoming:** while I worked, `2cfe27117` (security re-review 5) landed on this branch. It changes `06-security-review.md` only, no code. I read it.

## What I ran (proven, my runs)

| Run | Result |
|---|---|
| `test_kra_scoring_178` | Ran 17 + 1, OK |
| `test_kra_scoring_178_access` | Ran 32, OK |
| `test_kra_scoring_178_page` | Ran 9, OK |
| `test_kra_scoring_178_review` | Ran 35, OK |
| `test_kra_scoring_178_qa` | Ran 5, OK |
| `test_erpnext_integration_178` | Ran 15, OK |
| `test_review_copies_010d` / `_fixround_010d` / `_fixround2_010d` | 37 / 38 + 6 / 12 + 3, all OK |
| `test_review_screens_010d` / `_outside_010d` / `_line_hr_010d` / `_page_010d` | 39 + 1 / 28 / 9 + 1 / 26, all OK |
| `portal_kra_178_test.js` (jsdom) | 114 passed, 0 failed |
| Break: refusal helper made a no-op | the remove/deselect/delete/add test FAILS (`PermissionError not raised : remove_review_item`); the target/period test FAILS (`PermissionError not raised`) |
| Break: refusal helper always refuses | the old-cycle test FAILS (`PermissionError: ... (forced)`), so it does prove old cycles are untouched |
| My DOM check: HR view at HR Review and manager view at Manager Review, By KRA and old cycle | Remove is shown in all four |
| Same DOM check with the `!_pr.viewerRole` guard taken out | the two By KRA rows FAIL, so the check can fail |
| Probe A: employee cancels an unread objective during her review | see R5-2 below |
| Probe B: manager retargets, sends back, employee renames | see N10 below |

Break runs and probes were one scratch script in `a178-bench:/tmp`, patching in memory; one scratch DOM file outside the repo. No repo file changed. Not run by me: the other portal modules, `alvoraa_goals`, the static checks, a real browser or phone.

## The five changes, judged

| Change | Verdict | Evidence |
|---|---|---|
| Employee refused in `set_review_selection`, `remove_review_item`, `delete_review_item` (`performance_api.py:4704, 5091, 5123`) | **Met** | Test and break run above. Called only for `role == "subject"`, so manager and HR paths are untouched (read; their test passes with the helper forced to refuse). |
| Target and period refused in `save_review_item_definition` (`:5171-5172`) | **Met** | The check runs after the compare, so a re-sent same target and a rename still pass (test asserts `changed == ["title"]`). The in-memory change is never saved: the refusal raises before `save_review_record`. |
| **Period** added by the engineer | **Accept** | A copy's own period sets which readings count (`_numbers_for` → `_row_window`), so it moves the figure exactly as a target does. It is the same rule, not new scope. One line for Surbhi to note: she said "retarget"; the period is included. |
| `write_back` skips an employee's change in By KRA (`review_items.py:1693-1707`) | **Works, but redundant, and has a side effect: N10** | |
| UI: buttons hidden, target and dates read-only (`portal.js` `riItemsLocked`, `riTargetLocked`) | **Met** | Both test `!_pr.viewerRole`. The manager and HR views set `viewerRole` from the server's `viewer_role`, which is always `manager` or `hr` (`_require_review_view` refuses anything else). My DOM check proves HR's Remove still shows. The only UI caller of `set_review_selection` is the hidden Add/remove dialog (`portal.js:28168`), so no normal flow hits the refusal. |
| No cycle filter in `add_items` | **Agree** | One caller in non-test code (`performance_api.py:4740`, grep over `alvoraa_portal`, `alvoraa_goals`, `hrms`). It refuses the employee first in By KRA, and nobody else adds. A filter would be code nothing reaches. |

## Findings

**R5-2 · P1 for switch-on (no effect while switched off) · the employee can still take a low objective out of her own By KRA score by cancelling it.** Proven by my run. Security found the same by reading (06, R5-2); this is the second reader it asked for.
- *State:* By KRA cycle, review in Employee Review, copies taken. Under Sales: "Win 10 new accounts" 77.5, "Grow repeat orders" 100, and an objective with no measure and no approved reading, which counts 0 in a review (R13).
- *What happens:* as the employee, `hr_api.update_goal_status(<idle objective>, "Cancelled")` succeeds. `refuse_changes_after_approval` lets it through because the objective has no approved reading (`kra_scoring._after_approval`). The next open refreshes the copy's `source_cancelled` (`review_items.py:550-566`), and `compute` leaves a cancelled objective out (`_why_it_counts_nowhere`). My run printed: **Sales 59.17 → 88.75, total 65.67 → 77.5.**
- *Why it is wrong:* her rule says the employee may not remove her own review items. This does the same thing through the live record. R4-1's Option 2 ("allow removal only with no approved reading") was the option she did not choose, and this path is exactly that exception. Slice 010d decision 20 says cancelling is never locked by a review (`enforce_definition_lock` docstring), so the two rules now conflict.
- *Inferred, not run:* a measure with no reading can be cancelled by its owner the same way (`_after_approval` for a KPI checks `has_any_reading`). After copies are taken, a `goal_type` or `kra` change does **not** reach the copy (refresh updates numbers and `source_cancelled` only); before copies are taken, it does.
- *Smallest fix:* security's Option 1 (06, R5-2): treat an existing Appraisal for that person and cycle as "locked", in `_after_approval`. One test: owner cancel refused with no reading, manager cancel allowed, area figure unchanged.
- *Decision needed (Surbhi):* "Once her review exists in a By KRA cycle, may she still cancel her own objective that has no approved reading?" Default meanwhile: no.

**N10 · P3 · a manager's agreed target is lost on write-back after a send-back rename.** Proven by my run. Security noted it as P4 (06, Minor).
- *State:* By KRA, Manager Review. The manager lowers an objective's target 100 → 50 in the review. The review is sent back. The employee renames the item (still allowed).
- *What happens:* `change_definition` sets `definition_changed_by` to the employee. At completion `write_back` skips the whole row because the last changer is the employee (`review_items.py:1704`). My run: copy target 50, live target stays **100**, title not written either. The note says "only the manager or HR change a target", which is wrong for a row the manager changed.
- *Why it matters:* the review score uses 50, the live Goals page and any carry-over keep 100. The two disagree, with a misleading note.
- *Smallest fix:* **delete the `write_back` guard.** What breaks if it goes? Nothing: `change_definition` has one caller (`performance_api.py:5168`), and it now refuses an employee's target or period change in By KRA. Without the guard, a rename is written back as in old cycles. Delete `test_by_kra_a_target_the_employee_changed_is_not_written_back_to_the_live_goal` with it, since it calls `change_definition` directly and bypasses the real refusal. If you want to keep a second guard, drop only `target_value` and the period fields when the employee changed them, not the whole row.

**R5-1 (security, P2):** objectives pulled in by the R16 "held by another open review" rule (`_items_for_review`). I read the code. It is a server rule, not the employee's choice, and it predates this round. I agree it is a rule question for `hrms-business-analyst`. I did not run it.

## Old cycles

Unchanged (proven): every new check is behind `kra_scoring.is_by_kra`, and the old-cycle test fails if the check ignores the cycle. Off-switch tenants have no By KRA cycle, so nothing changes on deploy.

## Still open
R5-2 (P1, switch-on), R5-1 (P2, switch-on), N10 (P3), M3 count (P2, incl. N7), M-4 / ALV-713, N9 (P4). N8 from Re-review 4 is **closed** by this round.

## What to delete
The `write_back` guard and its test (N10). Everything else in the round is needed.

## What was done well
- **One helper, called only for the subject, in the four endpoints.** The manager and HR paths needed no change and got none.
- **The target check runs after the compare**, so the edit form, which always sends the target, still works for a rename.
- **The engineer caught his own hollow test.** The delete refusal first passed for a different reason; he made it check the reason (`cd62e6903`). My break run confirms the test now fails for the right reason.
- **Leaving `add_items` alone** was the right call, with the reason written down.

## Confidence
- **Proven:** the diff read; 13 Python modules and the 178 DOM file run; two break runs; my HR/manager DOM check and its break; probes A and B.
- **Inferred:** the KPI cancel variant of R5-2; `set_review_selection` and `delete_review_item` each fail alone without the guard (my no-op break stopped at the first call; 03 reports each one separately).
- **Not checked:** a real browser or phone; the other test modules and static checks this round; any live tenant.

**Subtract pass:** I removed a draft concern that an employee could still change an item's weight in By KRA. Weights there come from the Appraisal's area rows, not the item, so it moves nothing. I also removed a re-check of R16 beyond one read, since security owns it.
