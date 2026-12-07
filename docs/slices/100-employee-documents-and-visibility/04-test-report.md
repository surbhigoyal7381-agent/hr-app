# Slice 100 — Test report (step 4)

**Verdict: FAIL.** Two real defects are open (P1). Three older tests are out of date against the new spec (P1 for the suite). Everything else I could run is green.

Tested code: branch `alv585-employee-documents`, HEAD `d804ba84` (my test commit is `9ed5aae4`). Not pushed.

## Where it ran
- Private stack `alv585-*` (image `alvoraa-app:dev-52f54cf`), Frappe 16.35.0. Two cloned sites: `proof_site` (tests) and `browser_site` (browser checks, port 8001). I never used the engineer's `test_site`. Schema came from this branch's code.
- **Results from overlapped windows are void.** The engineer and I once ran on the same site and containers were stopped by someone else mid-run. Every number below is from a quiet re-run.

## Commands I ran (all `bench --site proof_site run-tests --app alvoraa_portal --module alvoraa_portal.tests.<m>` unless noted)

| Module | Ran | Result |
|---|---|---|
| test_slice_100_documents | 52 | OK on re-run (first full run: 3 failures + 1 error, see "Not reproducible") |
| test_slice_100_proof (mine) | 18 | **2 FAIL, both real defects** (D1, D2) |
| test_slice_100_http | 4 | OK (earlier run, before the last HEAD; not re-run on d804ba84) |
| test_slice_100_d26 / w4 | 6 / 2 | OK / OK |
| test_employee_documents_078 | 21 | **2 FAIL** (stale tests, S1) after I cleared leftover state |
| test_company_scope_078 | 9 | OK (3 errors on dirty state, then OK three times in a row) |
| test_leaver_report_089 | 47 | **1 FAIL** (stale test, S2) |
| test_joiner_to_employee_082 / joiner_098_photo / joiner_098_pins | 33 / 7 / 8 | OK |
| test_mini_profile_078, leaver_report_089_qa, my_photo_078, alternative_number_080, second_emergency_contact_495 | 12 / 10 / 35 / 12 / 11 | OK |
| test_inbox_parts_042 / inbox_counts_034 | 32 / 17 | OK |
| test_joiner_079 | 92 | 1 error on first run (leftover user); the class re-run alone: 12 OK. Full module took 1261 s. **Not re-run whole after cleanup. No baseline measured, so no before/after comparison.** |
| hrms `test_employee_documents` (`--skip-before-tests`) | 8 | OK |
| JavaScript DOM runner (full) | 45 run, 0 not run | **0 failed** |
| JS: next_frame, portal_faces_078, portal_joiner_079, portal_leaver_report_089, portal_settings_dialog_310 | | Run inside the DOM runner above (its final line: "DOM tests: 45 run, 0 not run, 0 failed"). I did not list them one by one. |

## Defects

**D1 (P1) — Removal does not erase what the spec says (AC-114).** Test `TestRemovalErasesWhatTheSpecSays` is red. Repro: remove a copied document as HR, then look for what AC-114 lists. Owner: hrms-fullstack-engineer. Proven red: I watched it fail twice.

**D2 (P1, privacy) — The reason typed when removing a document is readable by people who must not see it.** `TestTheCommentOnRemoval`: manager, employee and peer can read the removal Comment. Repro: remove a document with reason "wrong person", sign in as the employee, read the Comment. Owner: engineer; flag to the security engineer.

**S1 (P1 for the suite) — two old tests contradict the spec.** `test_employee_documents_078` `test_only_the_ticked_types_appear` (AC-65) and `test_nothing_ticked_means_no_section_at_all` (AC-45) assert that HR sees ticked types only. The spec (access table, line 401) says HR opens any type. [INFERENCE: stale tests, not a code fault; the engineer must confirm which side is right.]

**S2 (P1 for the suite) — one old test contradicts D25.** `test_leaver_report_089` `test_an_hr_manager_is_refused_and_a_system_manager_leaves_a_version_row` expects HR Manager to be refused on the manager-visibility key. D25 opened it on purpose. [INFERENCE: stale test.]

**P2 findings**
- Query count grows with the number of readers: 93 readers at 1,000 employees gave about 365 queries per `position_reach` call (1,823 for 5 calls), about 4 per reader, not one. It is capped at 100 readers, so it is bounded, but the brief said one count per reader. Warning for the Positions key: about 187 queries per call.
- No test is named after a `SEC` or `PRIV` id (one mentions PRIV-12). The behaviour is tested, but you cannot hand an auditor a list by id. Untested-by-id controls: SEC-1..14, PRIV-1..13 (except PRIV-12).
- AC-92 (rate limit): tested, but I did not break-test it.
- AC-26/27: the refusal words differ between "in scope" and "out of scope" HR. Recorded, not asserted equal. A refusal that differs can tell a prober which employees exist. Please decide.

## Not reproducible (leaks I could not pin to one test)
First full run of `test_slice_100_documents` failed 4 tests (all in `TestPartBSettingsPage`); they pass alone and passed in the full module afterwards. Separately, the fixture files of HR-EMP-00012 and -00017 vanished from disk while their database rows stayed, which broke `test_employee_documents_078` (5 errors), `test_company_scope_078` (3 errors). I cleared the dangling rows and ran documents, company_scope, proof, company_scope again: all green, so neither module leaks on a clean run. Cause: **unknown**, most likely my overlapped window and the killed containers. A fresh CI site is the honest check.

## Acceptance criteria
- 124 ACs in the spec. **90 carry an AC tag in a test file; 34 carry none** (tag is a label, not proof): AC-7, 8, 14, 15, 32, 33, 35, 36, 37, 44, 46-50, 52-59, 61-63, 67, 86, 91, 105, 109, 119, 121, 122. Some are probably covered by the DOM runner under other labels (for example LOCK-1, HINT-1). **I did not trace each one by hand: treat these 34 as gaps until someone does.**
- ACs I proved myself over real HTTP: AC-26/27, 87, 92, 93, 95, 115, 116 (four endpoints), and the D25 four cases: HR Manager reaches both cards, saves, audit row carries her name; HR Manager refused every other Org Setup key; HR User refused both cards; manager, store manager, supervisor and peer reach neither. D26: tick raises the warning, sends `warning_version`, passes the recount and writes the audit row; the two controls read one value; manager, store manager, supervisor, peer reach neither route (engineer's d26 tests, which I ran and break-tested).
- D27: three numbers render from settings; Hindi row exists (pinned). Hindi wording is machine-drafted and **unreviewed — residual item, I did not judge it.**

## Break-tests (fix switched off in-process, same test run)
| Break | Went red |
|---|---|
| Copy attached to the employee | the closed-door tests |
| Plan gate (`lock_off`) | the plan-gate test |
| D25 opened to HR User | "HR User refused both cards" |
| D25 dropped for HR Manager | "reads only the two cards" |
| D25 allowed on every key | "still refused every other key" |
| D26 image tick skips the warning | check 1 and check 3 |
| D26 HR Manager may tick images | check 4 |
| D26 standing line ignores images | check 3 and the standing-line test |
| W4 "five" hard-coded | the W4 sentence test |
| W4 third number not passed | the same test |
| Left employees not filtered | AC-116 tests |
I also deleted one D27 test I wrote because it could never fail.

## Browser checks (real browser, `browser_site`)
- My profile at 390 px: cards flow side by side wide, stack on a phone, picture card full width; warning panel and employee sheet fit. Walked.
- Inbox documents row: opens; the widened link allow-list let no other route through.
- D26 group on the Positions dialog: "Nothing is masked" shows with the group; the warning raises. D25: HR Manager sees the two cards.
- **Not checked in a browser:** un-ticking in one control and watching the other (covered only by the Python test).

## NFR (measured on `browser_site`, 1,000 Active employees, 93 HR Manager readers)
| Item | Budget | Measured |
|---|---|---|
| `position_reach` steady | 1.5 s page, 500 ms API | 0.54-0.61 s (first call 2.23 s cold) |
| Warning, Positions key | same | 0.60-0.72 s |
| Warning, managers key | same | 0.003-0.008 s, 6 queries over 5 calls |
Cold 2.2 s and Positions warning 0.7 s are over the 500 ms API budget if these are API calls [ASSUMPTION: both are whitelisted calls]. Query count scales with readers (cap 100), not employees. I did not measure at 20 readers.

## Not automated (human list)
Cases below need a person. Labels are from the spec and prototype, **not read from the live screen: confirm each word on screen, and ask the System Manager for any label that differs.** Sign-in is `https://dev.alvoraa.co`. Setup: a company with the Employee Documents feature on and one joiner with an Aadhaar image. Each case has a Result box: Not run / Pass / Fail / Blocked.
1. **H1. HR removes a document, then a manager looks.** Sign in as HR Manager (portal), open the employee, remove a copied document with reason "test". Sign in as that employee's manager and read the employee's Comments in Desk. You should see no reason text. It is a Fail if the reason shows (this is D2). Why: the reason can name another person.
2. **H2. Warning panel on a phone.** As System Manager, open the Positions dialog on a 390 px screen, tick Aadhaar card. You should see the amber warning and "Nothing is masked". It is a Fail if the page scrolls sideways.
3. **H3. Hindi.** A Hindi speaker reads the new sentences. All are machine-drafted.
4. **H4. A real restore drill, and a CERT-In breach drill.** Not automatable. Cadence: before each release that touches documents.
5. **H5. Clock-drift and log-retention settings.** Not asserted by any test here.
Result boxes: all Not run.

## Subtract pass
Removed: one D27 test that could never fail. Removed nothing else; my 18 tests each map to a named AC or decision.

## Cleanup
Containers `alv585-*` and sites `proof_site`, `browser_site` are left up for the engineer's fix and re-run; the proxy and `bench serve` on 8001 are mine and should be stopped by whoever closes the slice. I appended and released my row on the work board.
