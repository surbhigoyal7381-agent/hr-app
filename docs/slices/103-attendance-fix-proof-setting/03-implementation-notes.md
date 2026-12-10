# Slice 103 - implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/103-proof-setting`, branch `slice/103-proof-setting`.
Built on `origin/dev`, rebased cleanly (nothing from others came in: `git log HEAD..origin/dev` was empty at the last fetch).
Commits: `621d55c5e` (Part A), `ed96fdabd` (Part B), then this notes commit.
Local only. Nothing pushed.

## What was built (file by file)

Rung of the ladder: configuration (two Company checkboxes) plus new code in the existing app. No new DocType.

| File | Mechanism | Why |
|---|---|---|
| `held_day.py` | extend | Two Check fields on Company (default 1), a note field, four fields on Attendance Request. Same Custom Field list the held-day switch already uses. Default 1 fills existing companies on migrate, so no patch. |
| `attendance_proof.py` (new) | build | The stamp, the guards, the approval refusal, `proof_rows`, `verify_proof`, `approve_verified`. One file so the rules sit together. |
| `hooks.py` | extend | Three doc_events lines: stamp on `before_insert`, approval refusal on `before_submit`, field guard on `validate`. |
| `attendance_correction.py` | extend | Refuse a filing with no file when proof is needed. Proof state on each approvals row. Hide the four proof keys from `_shape`. `decide()` gate block moved to `decide_gates()` (approved), so `verify_proof` uses the same gates. |
| `punch_fix.py` | extend | Same refusal and attach for the held-day panel. `_replacement` is exempt (approved). |
| `expense_evidence.py` | extend | SEC-9: opening an Attendance Request file now checks the caller's scope. |
| `public/js/ess/portal.js` | extend | Proof block on both forms, proof line and tick column on Approvals, "Approve N verified", viewer with "Verified, next" and "Skip". |
| `tests/fixtures_043.py` | extend | `ensure_company` turns both switches off for test companies, so older tests keep their meaning. |
| tests | build | `test_attendance_proof_103.py`, `test_attendance_proof_103_b.py`, `portal_proof_103_test.js` (registered in `scripts/run_dom_tests.js`, count 52 to 53). |

"Verified, next" and "Skip" use the existing `verify_proof`. No new endpoint.

## Decisions and differences to flag

- The evidence button keeps the word "Replace". The prototype said "Choose another".
- The Part A commit includes the `decide_gates` move. Behaviour is the same; the existing decide tests pass.
- `proof_rows` uses up to 4 queries, not 3 (the analysis said 3). Still the same for any number of rows.
- Proof state is re-read for each row inside `approve_verified`, not batched up front. Safer for a stale tick; costs a few small reads per row, inside the 20 cap.
- AC-34 "none" line uses Surbhi's wording only: "No proof attached (not required for this request)."
- The manager-on-held-day verify test only proves the refusal (a manager lacks submit permission on that path).
- `test_raising_for_somebody` was dropped; stamp 0 for other people is covered by AC-23.
- The work board in the shared checkout was not edited (shared checkout is off limits).

## Acceptance criteria

All ACs in `02-functional-spec.md` are covered by a named test in the two Python test files or the DOM test. Not satisfied: none known. The guards below were each broken once and their test failed.

| Guard broken | Test that failed |
|---|---|
| approval needs a private file | `test_ac28_no_file_no_approval_at_any_door_and_it_stays_waiting` |
| stamp ignores the caller's value | `test_ac22_the_callers_value_is_ignored` |
| hand change to stamp or verified fields | `test_ac27_a_hand_change_to_the_stamp_or_to_verified_is_refused` |
| `open_evidence` scope check (SEC-9) | `test_ac42_hr_of_another_company_cannot_open_a_file_and_hr_of_this_one_can` |
| verify needs a view first | `test_ac49_refused_and_nothing_written` |
| bulk cap of 20 | `test_ac55_twenty_one_or_none_is_refused_and_nothing_is_decided` |
| new company baseline of 1 | `test_ac9_the_default_is_the_baseline_for_a_new_company` |
| held-day row needs its own token | `test_ac58_a_held_day_row_needs_its_own_token` |

Each was restored with `git checkout --` after committing; `git status` was clean afterwards.

## Seven dimensions, against the code written

| Dimension | Before / after | Note |
|---|---|---|
| Performance | neutral | Approvals page: up to 4 extra queries for any number of rows. `decide()` timing below. |
| Security | improves | Proof is stamped server side, cannot be set by the caller, cannot be edited by hand, and approval is refused without a private file at every door. SEC-9 hole closed in `open_evidence`. |
| Reliability | neutral | Stamp fails closed (any error stamps 1). Bulk approve commits each row on its own and rolls back only the failing row to a savepoint. |
| Scalability | neutral | Bulk capped at 20 per press. Timing says 20 rows are about 7.5 s worst case, cold. |
| Maintainability | improves slightly | One file holds the proof rules. `decide_gates` is shared by `decide()` and `verify_proof`, so the gates cannot drift apart. |
| Data integrity | improves | "Verified" is derived from the file itself (exactly one private file, name matches), not trusted from a flag. `verify_proof` writes with `update_modified=False` so the held-day token stays valid. |
| Compliance / privacy | improves | Employee sees "Do not attach medical papers here." The four proof keys are removed from responses that go to the employee (PRIV-3). Log line is counts only, no names. |

## NFR notes

- Worst case designed for: 20 rows per bulk press; approvals list is the existing page size.
- `decide()` timing (five runs each): held-day row worst 0.374 s, so 20 rows is about 7.5 s (cold first run). The gate is 10 s, so the margin is modest. The ordinary row was faster (figure in the final report).
- Sensitive data: proof files are private Files; they are opened only through `open_evidence`, now scoped. No file name or person's name goes to a log.
- Indexes added: none.
- Background jobs: none (decision from Surbhi: stay in the web request).

## Migration check (local site e2e603.localhost)

- After the first migrate: 10 of 10 Companies at 1 for both switches.
- Attendance Requests: 53 total, 0 at stamp 0 after migrate (no old row was stamped required, none lost).
- Second migrate with "G066 Plain Co" unticked first: it stayed 0 and 0 after migrate. Company count at 1 was then 8 of 10 (that company, plus "ALV085 Other Company", which a test had left at 0; also unchanged by migrate). G066 Plain Co was put back to 1 afterwards.

## Commands and results

- ci.yml static checks and `check_app_integrity.py`: passed (the only failure, `check_scope_traps.py`, is the host Python not parsing an existing hrms payroll file; not this slice).
- DOM tests: 53 of 53.
- Part A and Part B Python tests: passed (counts in the final report).
- `test_held_day_085`: 6 failures, all because a script path is not mounted in the container; not caused by this slice.
- Neighbour modules (`punch_fix_087_proof`, `expense_evidence_081`, `decide_refusals_alv434`, `approvals_099`, `decide_now_068`, `shift_decide_099`): results in the final report.

## What else moved

Nothing from others came in on the rebase. `slice/102-held-filter` touches the same files; whoever lands second must rebase on `dev`, not merge.

## Known gaps

- 20-row bulk approve could take about 7.5 s: **intentional trade-off** (Surbhi's decision).
- The ordinary and manager-held tests prove less than a full end-to-end click path: **acceptable simplification**.
- Work board not updated: **temporary debt**, the main session updates it.
- Subtract pass: removed `test_raising_for_somebody` (duplicate of AC-23). Nothing else could go and still meet the ACs.


---

# Update, 10 Dec 2026: older tests, the test round, the review round

Built on `origin/dev` after a clean rebase (4 My Documents commits came in: `eb8de8750`, `dfa696493`, `0b59cd900`, `d36aae775`; they touch `hr_api.py`, `hrms/.../alvoraa_employee_documents/setup.py`, 6 lines of `portal.js`, `hi.csv` and their own tests; nothing clashed).

## a7c71b088 (older tests)
Proof is on by default, so older tests that raise an employee's own fix with no file were refused. Fixed in the tests only: `CorrectionCase.setUp` and the one 081 test switch proof off for their company. Proof-on behaviour is tested by `ProofCase` (103, 103_b, 103_c, 087_proof), which set the switches inside each test.

## Test round (fail, then fixed in 702a49042)
- The employee's own day-fix form returned before the proof block was drawn. It now draws it before returning. Seen in a real browser on e2e603 (see below).
- Part B called `attendance_correction.verify_proof` and `.approve_verified`, which live in `attendance_proof`. The three calls now name `alvoraa_portal.attendance_proof.*` through `gpFetch`. The Python Wiring test reads `portal.js` and checks each call against the module it names.
- Viewer line and buttons are inset (`.ap-vq`).

## Review round (1d323cff9, 753b7f149, e8ba99d7e)
- M1 tick and result styling. In a real browser the first version was wrong: the site sets every checkbox to 14 px with `width: var(--checkbox-size) !important`, so the 20 px rule lost. The box and its right margin are now set through `--checkbox-size` and `--checkbox-right-margin` (24 px and a 44 px target under 640 px). The invisible twin lines up with the ticked rows (text starts at 315 px on both, measured). The result box is green, amber when rows were left out.
- Found in the browser: "Tick all verified" counted all 35 waiting rows, but the list shows 10 and "See all 35". It ticked rows the approver could not see. It now ticks only the rows on screen. Test added.
- M2 fixtures: proof switched off in `leave_063_fixtures.py` and `test_employee_window_084_independent.py`.
- m1 / OQ-8 closed: `guard_proof_fields` raises the stamp to 1 when an employee turns a held-day fix (stamp 0) into an ordinary one and the ordinary rule applies. It never lowers a 1. Helper `_needs_proof` is shared with the stamp.
- m2 closing the viewer redraws the list. m3 `apVerifiedBy` uses `ptStamp`. m4 the wall-clock assertion is gone (figures still printed). Dead code removed: `_is_my_own`, the unreachable `evInit` block.
- SEC-8 bulk tests added: the caller's own request, a row the caller raised, a row inside the 2-day wait, HR approving a manager-verified row (AC-57).
- Left alone on purpose, for Surbhi: "Replace" wording, the REST view of the verifier (06 m1 / PRIV-3), the Desk door (ALV-636), ALV-641.

## Results (proven = run by me this session on e2e603 or the host; labelled)
| Check | Result |
|---|---|
| test_leave_063_rules | 43 ran, 1 error. `test_a_request_across_two_months...` fails at its closing `doc.delete()` (LinkExistsError: Leave Application linked to an Attendance). Its assertions pass. Not about proof. Not checked on origin/dev. |
| 084 independent | 18 ran, OK |
| 087 (all) | 134 ran, OK |
| 086 | 33 ran, OK |
| 096 / 096 QA | 44 / 21 ran, OK |
| simplify / simplify QA | 40 / 20 ran, OK |
| test_attendance_correction | 148 ran, OK |
| 434 / 068 / shift_decide_099 | 4 / 13 / 22 ran, OK |
| 103_b Bulk | 12 ran, OK |
| DOM suite | 53 run, 0 not run, 0 failed at ca3949f0a (slice file 46 passed) |
| ci.yml static checks | api_paths (0 unresolved), app_integrity (1191 checks), design_system, portal_handlers, portal_trays --static, undefined_js, rating_bands, no_demo_passwords: all passed. Ruff is non-blocking in CI (continue-on-error). |

Break-tests (committed first, broken, test watched to fail, restored): own request, raised row, 2-day wait (one break), AC-57, OQ-8, twin visible, no redraw on close, no warn class, phone size, box-size variable, tick-all counts hidden rows. Each failed under its break.

## Browser journeys on e2e603 (localhost, service worker unregistered, made-up people)
1. Employee own day-fix: the Proof Required block is drawn with "Take a photo" and "Choose a file"; Send with no file shows the refusal sentence. Screenshot 1. Not driven: attaching a real file in the browser (Python tests cover it).
2. HR approvals: Tick all verified, then Approve 8 verified. "Approved 8." in a green box. Screenshots 4 and 5.
3. Viewer: View opens the walk ("Request 1 of 10"), "Verified, next" marked the row verified and opened the next, Skip opened the next without marking, Close redrew the list so viewed rows offered "Mark proof verified", and that button worked. Screenshot 3. The time reads "Verified by you, 10 Dec, 7:13 AM".

## Known gaps
- Not driven in a browser: the manager-as-approver path, 360 px phone view, the Desk Company form amber line. (not checked)
- The 20-row bulk press was timed per `decide()` only (7.5 s worst for 20, cold); the real press was not timed. (intentional trade-off, Surbhi)
