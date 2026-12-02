# ALV-516 test report — eligibility as of the month being judged

**Verdict: pass.** 36 new tests, all green. 239 existing tests in the seven modules this
change could reach, all green — **275 in total, on a clean bench with nothing else
running.** Seven mechanisms broken one at a time, each failing only the tests that own it.

Branch `slice-ot-dated-eligibility`, based on `origin/dev` `f52e63cc`. First commit
`413a500b` (22 tests); this report covers the review-round commit on top of it, which
added three guards and 14 tests.

**One thing to know about an earlier version of this report.** It claimed "152 existing
tests pass" from runs made while I was editing the same worktree and running suites on
the same bench as the architect review. Two untouched modules each failed once under the
reviewer and passed on the next run, with no code change in between. That figure was not
trustworthy. The table below is a single clean sweep with nobody else on the bench.

---

## Where it ran

Its own stack, so the run contends with no other session and the code under test is this
branch's: containers `alv516-bench` / `alv516-db` / `alv516-redis`, network `alv516net`,
volume `alv516-sites`, image `alvoraa-app:dev-52f54cf`, own `test_site` built from
scratch — frappe 16.35.0, erpnext 16.36.0, hrms 17.0.0-dev, alvoraa_portal 0.0.1.

The shared bench `hrlocal-bench` was **not** used: it mounts the shared checkout, which
was 27 commits behind and holds another session's uncommitted work.

Drop the stack with:

```
docker rm -f alv516-bench alv516-db alv516-redis \
  && docker network rm alv516net && docker volume rm alv516-sites
```

---

## What ran

| Module | Tests | Result |
|---|---|---|
| `test_overtime_dated_eligibility_alv516` — no database | 10 | **OK**, 0.06 s |
| `test_overtime_dated_eligibility_alv516` — real site | 26 | **OK**, 53 s |
| `test_green_eligibility` (the loader I refactored) | 7 + 10 | **OK** |
| `test_overtime_settings_094` | 23 | **OK** |
| `test_overtime_settings_094_db` | 21 | **OK** |
| `test_payroll_flags` | 16 | **OK** |
| `test_day_marks` | 50 + 2 | **OK** |
| `test_overtime_091_db` | 23 | **OK** |
| `test_payroll_rules` (added: the review round edits one sentence in it) | 87 | **OK** |

**275 tests.** The full application suite was not run here: a full run OOM-kills other
sessions on this 7.75 GB Docker VM, and CI is where it belongs. The modules above are
every module that reads the code this change touches.

Other checks: `check_app_integrity.py` — 1,090 checks, OK. `check_brand_spelling.py` —
OK. `check_api_paths.py`, `check_tracked_keys.py`, `check_design_system.py` — OK. No
DocType shadowing: one definition of the new name, in one app, in the right module.

**Two of my own fixes were caught by these checks, not by reading them back:** the
`access` import style failed the integrity check, and a refusal's endpoint id spelt the
brand "Alvoraa" where a person could read it (ALV-149). Both fixed, both re-run.

**One check fails and it is not this change.** `check_scope_traps.py` reports "1 unsafe
use of `permitted_employee_filters`". It fails identically on a clean archive of
`origin/dev` `f52e63cc`, so it predates this branch. Reported, not fixed.

---

## Proof they can fail

Each break was made alone, the suite re-run, and the file restored from the commit.

| Break | Tests that failed | Right reason? |
|---|---|---|
| `_overtime_on()` returns `False` instead of `None` when no row covers the day | **7**: `no_row_at_all_is_None_not_False`, `a_context_without_the_key_is_also_None`, `one_persons_rows_are_never_read_for_another`, `with_no_row_the_tick_still_decides_exactly_as_094_shipped`, `with_no_row_and_no_field_named_everybody_is_still_eligible`, `a_row_that_does_not_cover_the_day_leaves_the_tick_in_charge`, `a_row_saying_no_beats_a_tick_that_says_eligible` | Yes. This is the break that would have stopped every tenant's overtime, and it is the one most tests guard |
| A dated row no longer beats the tick (the 094 line restored) | **5**: `a_row_saying_yes_beats_a_blank_tick`, `a_row_saying_no_beats_a_tick_that_says_eligible`, `a_row_wins_even_when_the_rule_set_names_no_field`, `the_reprocess_case_this_was_built_for`, `a_row_saying_yes_pays_the_quarters_the_ladder_owes` | Yes |
| First matching row wins instead of the latest start | **4**: `the_later_start_wins_where_two_rows_overlap`, `it_wins_in_the_other_direction_too`, `the_first_and_last_day_of_a_window_are_inside_it`, `a_row_saying_yes_is_True_and_one_saying_no_is_False` | Yes — all four are the overlap rule, and the database tests correctly survived because they use one row per day |
| `prepare()` stops loading the overtime windows | **5**, the same as break 2 | Yes. Same mechanism reached from the other end: nothing loaded means no row can win |
| The self-granting guard removed from `validate` | **1**: `an_hr_manager_cannot_grant_their_own_overtime` | Yes |
| The company guard removed from `validate` | **1**: `but_not_another_companys_employee` | Yes |
| The same-start-date guard removed from `validate` | **1**: `editing_a_start_date_onto_another_row_is_refused` | Yes — and `one_decision_per_employee_per_start_date` correctly survived, because on **insert** the record name still collides. Only the edit path needs the explicit guard, which is exactly why it was missing |

### Tests that correctly survived a break

Worth writing down, because a test surviving a break is usually a test that cannot fail —
and these three are not.

* **`the_reprocess_case_this_was_built_for` survived break 1.** Correct: both days in that
  test are covered by a row, so it never exercises the fallback.
* **`a_row_saying_no_pays_nothing_and_says_why` survived breaks 2 and 4.** Correct, and
  worth knowing: that employee's tick is blank, so ignoring the row leaves them not
  eligible anyway. Same outcome, different reason. It is `a_row_saying_yes_pays_the_
  quarters_the_ladder_owes` that proves the row is being read.
* **All 12 database tests survived break 3.** Correct: each uses a single row covering the
  day, so there is no overlap for latest-start-wins to decide. The 10 pure tests own that
  rule, and 4 of them failed.

---

## Proved on the live site, not inferred

| | |
|---|---|
| The table exists with the right columns | `eligible varchar(140) default 'Yes'`, `from_date`/`to_date` as `date` |
| Permissions are as she decided | HR Manager read/write/create/delete/import · HR User read only · System Manager full |
| The separation she asked for is real | On the same site, HR Manager has **write 0** on `Alvoraa Payroll Rule Set` — HR decides who is eligible, not what a quarter is worth |
| Money actually moves | Real punches on a real 10:30–20:30 shift: blank tick and no row → 0 quarters and the green kept; a Yes row → 2 quarters |

---

## Not proven, and left for a human

* **No browser has typed into this form.** Cases E1–E4 in `04b-browser-test-cases.md`
  cover it, including the one that matters — a month already paid staying paid.
* **`bench migrate` creating this table on a tenant that already holds data.** Standard
  Frappe, but not run. It matters for the ordering note below.
* **No reprocess has been tried on a copy of DTC's data.** Separate and still outstanding;
  DTC has the odd-punch hold switched on and 321 November days have an odd punch count.
* **The full application suite** belongs in CI, not on this machine.

---

## One line the release plan needs

`prepare()` now reads `tabAlvoraa Overtime Eligibility` for every company that has a rule
set, and `on_attendance_submit` wraps the whole judgement in `except Exception:` so a
rules problem can never stop attendance being saved. That swallow is deliberate and
right. The consequence is an ordering one: **if the code lands before the migrate creates
the table, every submitted attendance saves but gets no verdict, and the only sign is
rows in Error Log.** Proven by renaming the table away on the test site and calling
`prepare()` — `ProgrammingError 1146, table doesn't exist`.

So: **migrate must finish before the new code serves traffic**, and immediately after a
release, check Error Log for "Payroll rules could not judge". Given this product's history
of silent logs (ALV-391) and of deploys not refreshing what they should, that check is
worth doing by hand the first time.
