# Slice 190 - senior architect review (step 5)

> **Current verdict (re-review, 21 Dec 2026, head `803ccfc3`): SHIP.** F1 is closed for all three shapes; I re-ran the probes. One P3 behaviour change needs her nod (R2-1). See "Re-review" at the end. The round 1 text below is kept as it was.

**Verdict: BLOCK, narrowly.** The lock keys on the item's own saved cycle. So an employee can still move her own score after HR has generated her appraisal, by two routes I ran: moving a strong objective **into** the By KRA cycle, and cancelling a measure whose own cycle is not its objective's cycle. The fix is about ten lines in `kra_scoring.py` and `set_cycle_membership`. Nothing else in the slice blocks. The switch is off on every tenant, so nothing here is live exposure today.

`SHIP` would mean "ready to present for deploy approval", never permission to deploy. The user decides.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, HEAD `c086410d`. Base `origin/dev` = merge-base = `e68aa469` (fetched 21 Dec, no drift). I ran things on the slice's own stack `190-bench` / `190-db` / `190-redis`, site `test_site`, image `alvoraa-app:dev-52f54cf`, which mounts this worktree (checked with `docker inspect`). I started it for this review and stopped it afterwards. For the Frappe source I read v16.35.0 (`012667b9`) in `a189-bench`, the same image.

**What I ran myself (proven):**
- The three slice 190 test modules: **9 + 8 + 7 = 24 tests, all OK.** This matches the test report's figure.
- Five probe scripts. They were piped into the bench's own python and used the slice's fixtures. Nothing was added to the repo. Results are below.
- **Not run by me:** any CI part (the 2278 and 851 figures belong to the engineer and the test engineer), `bench run-tests --app alvoraa_goals`, any browser trace, any live tenant.

Risk tier 1. This review runs alongside the security review (06) and release readiness (07 §5). It does not repeat them.

---

## Blockers

### F1 - P1 for switch-on (Major). After the appraisal exists, the employee can still raise her own area score, because the lock keys on the item's own saved cycle

**Rung:** 3 (correctness of the business rule) and audited HR maths. **Label:** proven by run, for shapes (a) and (b). Shape (c) is inferred.

The lock asks "is **this record's saved cycle** By KRA, and has the review started?" (`kra_scoring.py:604-605`, `:633`, `:644-649`). The score does not follow that key:
- The live figure takes a measure into its objective by `individual_goal`, whatever the measure's own cycle (`kra_scoring.py:277`).
- Nothing ties a measure's cycle to its objective's cycle. `performance_api._write_kpi` sets the two separately (lines 2267 and 2276). The portal KPI form lets the person pick both separately (`portal.js` 26742-26756).
- `set_cycle_membership` checks the item's **current** cycle only. It never checks the **target** cycle (`performance_api.py:1326-1331`).

**(a) Move a strong objective in.**
- *Inputs/state:* Asha has an objective with an approved reading (10 of 10) in an old-model cycle. HR has generated her By KRA appraisal.
- *What happens:* As Asha, `set_cycle_membership("goal", …, <By KRA cycle>, 1)` and the same for its measure. Both return "added to the cycle". Her live Sales area goes **0.0 → 33.33**. After `resync_frozen_rows`, the Appraisal's stored Sales score goes **0.0 → 1.6665** (out of 5).
- *Why it is wrong:* The slice exists so the owner cannot change which work counts once the review exists. She cannot take a weak objective out, but she can still add a strong one. The lock half-works.

**(b) Cancel a measure filed under another (or no) cycle.**
- *Inputs/state:* The measure "Demos done" sits under a By KRA objective, with `appraisal_cycle` empty. The appraisal is generated.
- *What happens:* As Asha, a Desk-style save sets it to Cancelled. It is **allowed**, and her Sales area goes **38.75 → 40.0**.
- *Why it is wrong:* This is the exact R5-2 move (cancel a weak measure, lift your own score). It also slips past the slice 178 reading lock, because the measure has approved readings. The same key decides deletion (`:633`), so deleting the measure gets through too [inferred, same line].

**(c) Re-parent a measure.**
- Moving a measure from another cycle under a By KRA objective is not locked either: the saved KPI cycle is not By KRA. [Inferred from `:604-605` and `:277`. Not run.]

**How likely is this on DTC or Grace?** Shape (a) needs an objective outside the cycle with readings approved inside the cycle's dates, and a Key Result Area set. Shape (b) needs a measure whose cycle differs from its objective's. The portal form allows that, and so does generate's per-item claim (`performance_api.py` ~1270-1295, which skips items held by an open review). I did not count such records on any tenant: **not checked**.

**Smallest fix:**
- For a KPI, the lock should also consider its objective's cycle, both saved and new.
- A save that changes `appraisal_cycle` or `individual_goal` should also be checked against the **new** cycle.
- `set_cycle_membership` should call `refuse_membership_change` with the target cycle when `include=1`.
- Each case needs one test, seen failing first.
- No new field, no setting.

**Is this inside her rule? Must-know, so I am escalating it.**
- *My reading:* her 17 Dec rule is "cannot cancel, restore, delete, retype or move her own objectives or measures **in that cycle**".
- *What is open:* (a) moves an item that was *not* in the cycle, so the words do not cover it. (b) is a measure that counts in that cycle's score, so I read it as covered, and so not met.
- *Why it matters:* if she accepts (a) and (b) in writing, this drops to P2 and the verdict becomes SHIP WITH FIXES.
- *The question:* "After HR generates the appraisal, should the employee be stopped from adding her own work into the cycle, and from changing measures that count under a By KRA objective, whatever cycle the measure is filed under?"
- *Meanwhile:* ranked provisionally as P1 for switch-on.

| Escalation | |
|---|---|
| Decision needed | Close (a), (b) and (c) in this slice before the dev push, or accept them in writing for switch-on |
| Who is affected | DTC and Grace, the first By KRA cycles; every employee's own score; the managers who rely on it |
| Options | (1) **Recommended:** fix now, in the same functions, before the one dev push. (2) Push as is with the switch off, and fix before switch-on (this costs a second push). (3) Accept in writing. |
| Risk if it waits | None while the switch is off. Once the switch is on, a score the owner raised herself is written into the Appraisal. |
| Owner | User for the call; `hrms-business-analyst` for the rule wording; `hrms-fullstack-engineer` for the fix |

## Majors

None besides F1.

## Minors

**F2 - P3. A new objective can be created after generation, which is the engineer's named gap.**
- *Proven:* as Asha, after generation, I inserted a new By KRA objective (`GD-IG-2026-0283`) and it was allowed (`refuse_changes_after_approval` returns early on `is_new`, line 597).
- *Effect on the score [inferred]:* a new objective with no approved reading counts 0% ("no approved reading, counts 0%" in `measure_text`), and areas use a plain average. So on its own it can only **lower** her area. Raising it needs an approved reading, which needs her manager, and self-approval is blocked (ALV-692).
- *Verdict:* acceptable for switch-on, as an **acceptable simplification**. The one exception is the combination "new objective + re-parented approved measure", which is shape F1(c). The F1 fix closes it.

**Moving an item into the cycle** is the engineer's other named gap. It is **not** acceptable as a simplification. It is F1(a), proven to raise the stored Appraisal score.

**F3 - P4. Audit-log orphan rows: the code comment overstates.** `permissions.py:238-240` says a row whose objective is gone "is Administrator's alone". In fact a System Manager with no HR role still **lists** those rows: the query hook returns `""` for them (`employee_query_conditions` line 139). Only the single-row open is refused. There is no leak, because that user reaches every goal anyway. Fix the comment, or leave it. [Proven by reading.]

**F4 - P4. The big lock test checks several verbs in one sequence.** With the Appraisal check patched off, I ran retype, move-area and measure-cancel as Asha, and all three went through. So the refusals the test sees do come from the new lock [proven by probe]. The test is sound; it just cannot say which verb broke. Splitting it, or adding the message assertion to each step, is backlog.

<details><summary>Nits</summary>

- The refused path runs `_reading_lock` twice: once inside `_after_approval`, once in the caller. This happens only on a refusal, so it has no effect on cost.
- No test pins "Version rows of other doctypes are unchanged" for an HR+System Manager user. I checked it by probe: **799 rows for Administrator, 799 for the HR+SM user** of company A, excluding the five guarded doctypes. A one-line pin would protect it.

</details>

---

## AC verification (the approved 00 strategy plus her 20 Dec decisions)

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | The lock starts when the person's Appraisal for the cycle exists (`docstatus != 2`) | **Met** for items whose own cycle is the By KRA cycle | `kra_scoring.py:563-570`; tests pass (my run); a cancelled Appraisal reopens the lock (test) |
| 1a | Cancel, restore, retype, move area, take out, delete: refused for the owner | **Partial** | Met for items filed under the cycle (test, plus my patch-off probe). **Not met** for a measure filed under another cycle (F1b, proven). Moving *in* is open (F1a, proven) |
| 1b | Saved owner, not edited owner | **Met** | `:605` passes `before.get("employee")`; owner-change test; the test engineer's break-test |
| 1c | Manager and HR in scope can; HR of another company cannot | **Met** | `may_change_after_approval` unchanged; test |
| 1d | Before generation she can tidy up | **Met** | test |
| 1e | Old-model cycles unchanged | **Met** | `_after_approval` and `refuse_membership_change` return early when not By KRA (`:586`, `:646`); test |
| 1f | Message names the cause and the next step | **Met** | three new texts, "Your review for this cycle has started … Ask your manager or HR"; asserted in the test |
| 2 | R16 skipped in By KRA, still on in the old model | **Met** | `review_items.py:363-368`; two tests, one a pin. The skip sits after the `start and end` guard, which is correct |
| 713a | Goal Progress Audit Log follows the goal's company | **Met** | `permissions.py:227-241`; hooks.py two entries; 8 tests pass (my run) |
| 713b | No scope = `1=0` | **Met** | `:229-230`; literal assertion in a test |
| 713c | Version rows of Individual Goal and KPI follow the goal's company; other doctypes and Comment unchanged | **Met** | `:366-380`, `:415-421`; 7 tests pass (my run); other-doctype count 799 = 799 (my probe); Comment skips the loop (`table == "Version"` guard) |
| 3, 4, 5 | Config, tenant reads, fresh security review | Not code; correctly left out | 00 §2, 03 "Not done by me" |

## NFR verification

| Budget / dimension | Impact analysis claimed | What I found | Pass? |
|---|---|---|---|
| Save cost | One indexed `exists` | Proven: one `exists` on Appraisal by `employee` (indexed, `search_index: 1` in `appraisal.json`) plus `appraisal_cycle`. It runs only when a locked field or the status changed, or on a delete. A handful of rows per person, so flat at 10,000 employees [inferred] | Pass |
| Audit-log list | One subquery | 118 ms for 1000 of 2000 rows (the engineer's number, one local run; **not re-measured by me**); budget 2.5 s | Pass (their figure) |
| Version list (site-wide table) | Not stated | The extra clause applies only to `ref_doctype` in (Individual Goal, KPI), and only for users with a scope. Every other ref_doctype still passes the first `not in` branch: proven by reading and by the 799 = 799 probe. For an HR-scoped user each list call builds `employee_query_conditions` twice, each with a descendant walk of up to 12 queries [proven by reading]. Only HR + System Manager users reach this list at all. Cost on a large Version table: **not checked** | Pass, not measured |
| Security | Improves | Improves, but **incomplete**: F1 | Partial |
| Reliability | Neutral | Neutral. Frappe writes Version with `ignore_permissions=True` and deletes it with `frappe.db.delete` (read in `document.py:1611`, `delete_doc.py:508`). So the new `ptype not in _READ_PTYPES → False` cannot break a goal save or delete | Pass |
| Scalability | Neutral | Neutral; bounded subqueries, same shape as the 178 goal rule | Pass |
| Maintainability | Improves | Improves: one more reason inside one function. The cost is three more refusal texts | Pass |
| Data integrity | Improves | Improves for in-cycle items. **The analysis missed** that the lock key (the item's own cycle) differs from the score's key (the objective, for a measure; the target cycle, for a move). That gap is F1 | Partial |
| Compliance / privacy | Improves | Improves. Audit rows and goal Versions are company-scoped. Refusals go through the existing `refuse` path with document names only | Pass |

## Compliance verification

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| SEC-5 / ALV-719 R5-2: the owner cannot move a score input after the review exists | `review_started` in `_after_approval` and in `refuse_membership_change` | `test_kra_scoring_190_lock` (9) | **Partial**: F1 |
| R7: a By KRA review holds this cycle's items only | R16 skip | two R51 tests | Discharged |
| SEC-10 / ALV-713: HR reads follow the company (audit log) | query hook + has_permission | `test_kra_scoring_190_audit_scope` (8) | Discharged |
| SEC-10 / ALV-713: goal change history (Version) | `_history_query` clause + `has_review_history_permission` branch | `test_kra_scoring_190_version_scope` (7) | Discharged |
| Fail closed with no scope | `1=0` | literal assertion | Discharged |
| PRIV-2: no figure in the refusal log | existing `refuse(…, doctype, name)` | not re-tested in this slice | Discharged by the existing path [inferred] |
| OPS-3: hook paths import | `frappe.get_attr` test | `test_alv713_the_hook_paths_import` | Discharged |
| OPS-2: no JSON, no patch | diff stat | `git diff --stat` (proven by me: 4 source files, 3 tests, 4 docs) | Discharged |

**SQL injection surface (asked):** none found. Every value in the new fragments is a constant doctype name or goes through `frappe.db.escape` (companies, employees). `user` comes from the session, not the client. **Administrator** gets `""` from all three hooks and `True` from both has_permission functions. [Proven by reading `permissions.py:134-161`, `227-241`, `360-381`, `408-421`.]

**hooks.py (hot file):** two added lines, each in its own dict. The incoming commits since `fec82d63` (`ddfc6b8f` ALV-743, `e68aa469` slice 188; both from this account, so other sessions) touch none of the four source files. There are no merge commits in the range. [Proven by `git diff --name-only fec82d63 e68aa469` and `git log --merges`.]

## What to delete

Nothing. Every new piece answers an approved item:
- one helper (`review_started`), which three callers use;
- one skip;
- two hook functions;
- one clause.

There is no flag, field, setting or cache. The analysis subtracted its own extras, and the build kept to that. The split `_reading_lock` helper earns its place, because three callers need the reading reason apart from the review reason to choose the message.

## What was done well

- **One lock function, one more reason.** The new rule went inside `_after_approval` instead of becoming a second lock. That is why the manager/HR exemption and the old-model early return carried over without new code.
- **The saved owner, not the edited one**, with a break-test that fails only that test.
- **Probe first, then fix, on Version.** The engineer showed the HR+System Manager leak before writing the clause. They also found and recorded the trap that Frappe writes no Version rows in tests unless `ignore_version=False`, which would otherwise have made every Version test hollow.
- **The 11 part-2 failures were checked on clean origin/dev code** before being called "not ours".

## Confidence

- **Proven (ran):** the 24 slice tests; F1(a) and F1(b) with figures; F2; the Version other-doctype count; the cause of the refusals in the big test.
- **Proven (read):** the lock keys, the KPI/objective cycle independence, the Frappe Version insert and delete paths, the SQL fragments, the incoming commits.
- **Inferred:** F1(c); a new objective cannot raise a score alone; the cost at 10,000 employees.
- **Not checked:**
  - any CI part;
  - Version list cost on a large tenant table;
  - how many DTC or Grace records have a measure filed under a different cycle from its objective (a read-only count on her word would size F1);
  - CXO audit-log sight on the real sites;
  - the phone trace of a refused cancel.

**Subtract pass on this review:** I removed a performance finding on the duplicate `_reading_lock` call (it runs only on refusal; now a Nit), a finding on HR+SM losing write on goal Versions (Version rows are never edited by hand, so it changes nothing real), and a P3 on the multi-verb test (downgraded to P4 after the probe showed the refusals come from the new lock).

---

## Re-review - round 2 (21 Dec 2026)

**Verdict: SHIP.** F1 is closed for move-in, for a measure under a By KRA objective, and for re-parenting. I re-ran my probes on the new code to check this. Manager and HR are still exempt, old-model cycles are unchanged, and a brand-new objective is still allowed. The ALV-746 changes are correct and only narrow access. One P3 needs her nod: R2-1, below. SHIP means ready to present for deploy approval. The user decides.

**Where I looked.** Head `803ccfc3` on `slice/190-kra-switch-on-blockers`, rebased on `origin/dev` `1fe10e67` (fetched; no drift). The source diff I read is `git diff 2ab8d417..a5f7f488`, which is the round 2 commits `77eb93a4`, `ac273ca7` and `a5f7f488`, leaving out the rebase. Files: `kra_scoring.py`, `permissions.py`, `hr_api.py`, `performance_api.py`, plus tests. I started the stack `190-bench`/`190-db`/`190-redis` (site `test_site`), then stopped it. I did not remove it.

**What I ran (proven):**
- The four slice 190 modules: **14 + 8 + 7 + 7 = 36 tests, all OK.** This matches the round 2 notes.
- My F1 probes, rebuilt for the new code. Results are in the table.
- **Not run by me:** any CI part, `--app alvoraa_goals`, the 178 and 010 neighbour modules (their figures in the notes are the engineer's), any browser.

### F1 - closed

| Shape | Round 1 | Round 2 (my probe, as the employee after generation unless said) |
|---|---|---|
| (a) move an objective in, with an approved reading | allowed; Appraisal Sales score 0 → 1.6665 | `set_cycle_membership` for the goal and for its measure, and a Desk save of `appraisal_cycle`: **all refused**. Area unchanged (0.0 → 0.0) |
| (a) move in, no reading | allowed (not tried in round 1) | **refused**: "Your review for this cycle has started, so this cannot be moved into or out of the cycle here. Ask your manager or HR." |
| (b) cancel or delete a measure with an empty cycle under a By KRA objective | cancel allowed; area 38.75 → 40.0 | cancel **refused**, delete **refused**; area unchanged at 38.75 |
| (c) re-parent a measure under a By KRA objective | inferred open | with a reading: **refused**. With no reading: **refused** ("Your review … has started, so its Linked Individual Goal cannot be changed here …") |
| Manager moves the objective in | n/a | **allowed** |
| Old-model cycle: the owner cancels after generation | allowed | still **allowed** |
| Brand-new objective after generation | allowed | still allowed: test `test_alv719_f1_a_brand_new_objective_after_generation_is_still_allowed` passes, and the `is_new` early return is unchanged (`kra_scoring.py` `refuse_changes_after_approval`) |

How the fix works [proven by reading]:
- `_by_kra_cycles` gives a measure's own cycle plus its objective's cycle.
- `refuse_changes_after_approval` asks about both the saved place and the new place.
- `refuse_delete_after_readings` passes the objective.
- `refuse_membership_change` takes `target_cycle`. Its one caller (`performance_api.set_cycle_membership`, the only non-test call) passes it when adding.
- `may_change_after_approval` is untouched.
- The engineer's narrow break-tests (target ignored → only (a) fails; objective's cycle ignored → (b) and (c) fail; new place ignored → only (c) fails) are their figures. I did not repeat them. My probes show the same refusals from the outside.

### New findings, round 2

**R2-1 - P3. Behaviour change nobody wrote down: before generation, the owner can no longer move an item with an approved reading INTO a By KRA cycle.**
- *Inputs:* an objective in an old cycle with an approved reading. HR has not generated yet. Asha calls `set_cycle_membership(goal, <By KRA cycle>, 1)`.
- *What happens:* refused, "A reading under this has been approved, so it cannot be moved into or out of the cycle here" (proven by probe (d)). The same move with **no** reading is allowed (proven).
- *Why it matters:* her 20 Dec decision 1 says "Before that she can still tidy up". The round 2 notes say "before the appraisal she may still add her own work". Their test uses an item with no reading.
- The new rule follows directly from the slice 178 rule (after an approved reading, only the manager or HR moves it). It fails closed, and the manager can do it. **I recommend accepting it.** But it is a change to what she was told, so she should hear it in one sentence.
- *Owner:* user (her nod); `hrms-business-analyst` for the rule text.

**R2-2 - P4. A measure attached to a manager's objective can be over-locked.** `_by_kra_cycles` reads the objective's cycle without checking whose objective it is. The KPI controller allows an objective owned by someone above the employee. So if the employee has an appraisal in that cycle, her measure is locked, even though `load_live` (`kra_scoring.py:277`, filtered by `employee`) does not count it in her score. This fails closed and her manager can still act. [Inferred from reading; not run.] Backlog.

**R2-3 - P4. Desk Comment lists now build the goal scope.** For any non-Administrator user who is not a plain System Manager, each list builds it twice, with a descendant walk of up to 12 queries each. Only System Manager and Website Manager can read Comment at all (Frappe v16.35 `comment.json`, read in the image). Frappe's own comment timeline and add path use `get_all` / `ignore_permissions` (`desk/form/utils.py:27-44`), so they are not affected. Not measured. Backlog.

**Nit.** The "brand-new objective still allowed" pin inserts as Administrator with `ignore_permissions`. It would not catch a refusal that applied only to the employee. My round 1 probe inserted as the employee (`GD-IG-2026-0283`, allowed), and that code is unchanged.

### ALV-746 (hr_api and Comment scope) - correct, and only narrows access

- `get_employee_goals_for_manager`, `get_goal_comments`, `add_goal_comment` [proven by reading `hr_api.py` 3908-3970, 4078-4106]:
  - the owner and a direct report work as before;
  - a non-HR user outside the line is refused as before;
  - HR outside the line now goes through `_hr_target_employee` (company and branch, `employee_in_scope`, fails closed, and gives the same message for "other company" and "does not exist").
- A goal id that does not exist leads to `_hr_target_employee(None)`, which refuses. Pinned by `test_alv746_m2_a_goal_that_does_not_exist_is_refused_for_hr`.
- The comment insert still uses `ignore_permissions`, but only after the check. That is acceptable.
- `_history_query` now applies the goal clause to Comment as well as Version. Comment rows about any other doctype keep the first `not in` branch [proven by reading; the engineer's test lists an Employee comment].
- `has_review_history_permission` now covers Comment rows on goals:
  - writes follow `has_employee_permission`;
  - Version writes are still refused;
  - Frappe's add-comment path uses `ignore_permissions`, so a goal comment can still be added from Desk.
- Other apps' Comment hooks (`alvoraa_portal.advance_access`) are ANDed with this one, so they can only narrow further. I did not read `advance_access`'s goal-comment behaviour: **not checked**, same as the engineer.
- 7 tests in `test_kra_scoring_190_portal_scope.py` pass (my run). The break-tests are the engineer's.

### Round 1 findings - status

| Finding | Status |
|---|---|
| F1 (a), (b), (c) | **Closed**, proven by probe and by tests |
| F2 new objective after generation | Unchanged; acceptable simplification (her wish, per the notes) |
| F3 orphan audit rows comment | Open, P4 |
| F4 multi-verb test | Open, P4 |
| Nits | Open |

### AC table, changed rows only

| # | Status now | Evidence |
|---|---|---|
| 1a | **Met** | probes (a)-(c) and (f) above; tests f1a, f1b, f1c |
| 1d | **Met, narrower**: tidying up without a reading is still allowed; moving in an item **with** a reading is not (R2-1) | probe (d) |
| SEC-5 / R5-2 in the compliance table | **Discharged** | as above |
| ALV-746 M1/M2 (from the security review) | **Discharged** | portal_scope tests (7) |

### NFR, round 2

- **Lock:** a measure's save reads its objective's cycle once, and only when a locked field or the status changed. A membership change reads `individual_goal` once. Flat cost [inferred].
- **Comment lists:** R2-3.
- Security, data integrity and privacy improve. Reliability, scalability and maintainability are neutral.
- No JSON, no patch, no field, no flag [proven by `git diff --stat`].

### What to delete

Nothing. The engineer already removed the redundant guard for a goal that does not exist (`a5f7f488`), and kept its test as a pin.

### What was done well

- **The lock now follows what the score reads**, through one small helper used by all three entry points, instead of three separate patches.
- **A narrow break-test for each shape**, so each line of the fix has one test that fails for it alone.

### Confidence

- **Proven:** the 36 tests; every probe row above; the reading of the four source files.
- **Inferred:** R2-2; flat cost.
- **Not checked:** CI parts; `advance_access` for goal comments; Comment list cost; a count of affected records on DTC or Grace; the phone trace.

**Subtract pass:** I dropped a finding on `hr_api` checking "direct report only" (that behaviour was there before, not part of this round). I merged two P4s on test style into the Nit.
