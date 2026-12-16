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
