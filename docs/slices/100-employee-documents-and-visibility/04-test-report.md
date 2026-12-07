# Slice 100 — Test report (step 4, re-verify after the fixes)

**Verdict: FAIL.** The two defects I raised in round 1 (D1, D2) are fixed and proven, and so is the cross-company read I found while re-checking D2. What is still broken is listed under "Still broken". Two exposures that are **not** this slice's code stay open and must not be read as "fixed": **ALV-611** and **ALV-613**.

**Code tested: `9ba7b306`** (the code is identical at `d5ce674a`; `56d320df` and `d5ce674a` changed documents only). My own test files are at `427b63f7`. Nothing pushed, nothing deployed. `origin/dev` has one commit this branch lacks: `1ac56954` (ALV-586 follow-up, four lines in `test_held_day_085.py`, unrelated).
Site: my own cloned `proof_site` (tests) and `browser_site` (timing) in the private stack `alv585-*`, Frappe 16.35.0, schema from this branch. I never used the engineer's `test_site`. **This needs `bench migrate` for the new `reason` field on `Alvoraa Photo Access Log`; it has run only on the private stack.**

## Open exposures (not fixed by this slice; do not drop them)
- **ALV-611 (Critical, pre-existing).** An employee's direct manager can read HR's rejection note (`Employee Document.remarks`) and the typed document number (`document_number`) through `GET /api/resource/Employee/<id>`, `frappe.client.get` and `getdoc`. Proven over real HTTP on this site's default permissions (a login with only the Employee role who is the `reports_to`). The two fields come from the original B4 commit `7563c313`, before this slice. **Not checked:** DTC's own permission rows. The test is kept as an **expected failure** pointing at ALV-611, so it cannot turn green by being skipped.
- **ALV-613 (disk leak and retention).** Copies named `empdoc-<employee>-...` can be left on disk with nothing pointing at them: when a deletion fails after the commit (D1 trade-off, below) and on the "already there" path. I proved the first case. Nothing in the repo cleans them up.
- **ALV-612** (three `hrms` doctypes with a query condition and no `has_permission`): out of scope, not tested.

## Still broken (only this)
1. **AC-8, AC-14, AC-15: the hire dialog is not what the spec says.** Ran it: `node alvoraa_portal/tests/joiner_dialog_100_test.js`, 6 passed, **5 failed**, against the real `alvoraa_joiner_submission.js` (unchanged since the first run). The counts, "never says all" and "They uploaded no documents." pass. These fail: no "{x} of {y} copied"; no "Nothing is lost yet" amber note; no footer "The copies on this invite are deleted on {date}"; no "No photograph is on this invite." (the dialog says "No photograph was held, so no staff picture was added."). The implementation notes record no decision to drop them. Owner: product owner / analyst to say whether the spec or the dialog is right.
2. **PRIV-2 / AC-17 / AC-75: red on two strings.** `test_slice100_priv2_ac17_ac75_...` (round 3) applies the rewritten rule from `d5ce674a` (HTML and Jinja comments stripped; "Not masked", "Nothing is masked" and the slice 079 sentence allowed). The 079 sentence passes untouched. Two strings in `portal.js` fail: "...the whole document image, not a masked number." They are honest warnings, not a claim that our copy is masked, but the criterion names only two permitted phrases. **A wording decision, not a leak.** Break-it from the criterion, run: adding "Your Aadhaar copy is masked." goes red for the right reason; the advice sentence alone stays green.
3. **Two engineer tests that are wrong or fragile** (test debt, P3):
   - `test_slice_100_documents.test_slice100_the_manager_audience_is_the_distinct_managers_not_the_rows` still asserts the OLD rule (distinct `reports_to`, which is the spec's own break-it). It fails whenever any manager has a disabled login (got 10 and 19, expected 11 and 20 on this site) and passes only on a site with none.
   - `test_slice_100_r2fixes.test_slice100_ac50_...` passes the first time and fails on every re-run (3 and 9 instead of 2 and 7): saving an Active Employee switches a disabled linked login back on (ERPNext `update_user_status`), so the disabled manager is counted the second time. Setting `enabled = 0` after the employee is saved fixes it; my round-3 version does that.
4. **hi.csv.** The pin `test_slice100_every_new_sentence_on_the_two_sheets_has_a_hindi_row` is green and I break-tested it (remove one row: red). **But it names 5 sentences, not "every new sentence"** as the notes say. A scan of the diff found 34 new translatable strings; **33 have no Hindi row** (for example "Sent. HR will check it.", "{0} documents to send", "Documents waiting for you", "Pick the document you are sending."). All users are `en` today (ALV-462), so nothing breaks. The 113 Hindi rows that exist are machine-drafted and **not reviewed by a native speaker**; I did not judge them.

## Re-verified (Ran it, at 9ba7b306 unless noted)
| What | Result |
|---|---|
| `test_slice_100_proof` | 18 OK (was 2 red in round 1) |
| `test_slice_100_round2` (mine) | 21 ran, OK, 1 expected failure (ALV-611) |
| `test_slice_100_round3` (mine) | 6 ran: 5 OK, 1 red (PRIV-2, above) |
| `test_slice_100_r2fixes` | 4 ran: OK first time; FAILED (1) on both re-runs (item 3) |
| `perf` 3, `ac86` 2, `d25` 4, `d26` 6, `w4` 2, `http` 4, `logscope` 2 | all OK |
| `test_slice_100_documents` | 52 ran, 1 failure (item 3) |
| hrms `test_employee_documents` | 8 OK |
| Full `alvoraa_portal` suite, `DOM runner` | see the last section |

## The things you asked me to check
**D2 (removal reason).** Fixed, and I looked for other doors. Seven routes (`/api/resource/<doctype>/<name>`, `frappe.client.get`, `get_value`, `getdoc`, `reportview.get`, the resource list, `get_list`) as manager, employee, peer and HR User: none returns the reason. **Cross-company, at `ec67cadd`: an HR Manager of company A read company B's whole log row, reason included, by name through three routes (resource-by-name, `frappe.client.get`, `getdoc`). The cause was a list row filter with no `has_permission` hook.** The hook added at `65dcc77a` closes it. **Allowed case checked as well:** the in-scope HR Manager reads her own row by all three routes (200 with the reason), the CXO reads both, and the other company's row, an HR User, the manager, the employee and the peer are refused. Break-tests: hook returns `None` goes red on "in-scope HR Manager refused ... 403 != 200"; hook returns `True` goes red on the cross-company read. Frappe itself answers 200 with an empty list to `getdoc` on a name that does not exist but 403 on one you may not read; that is core behaviour, and row names are random.

**D1 (AC-114).** Fixed. The red test is green. Bytes are now deleted after the commit: a failure before the commit leaves the row, the log row and the bytes untouched; a deletion failing after it leaves the row cleared and the **bytes orphaned on disk**, with the File name logged (proven). The row can no longer point at a missing file. **A trade, not a closed window, and nothing cleans the orphans (ALV-613).** The shared-file case (copy shares its address with the joiner's invite): removal leaves the invite's bytes, and the invite's own clock still clears them. Break-test: putting the deletion back before the commit goes red ("the row is restored to a file whose bytes were already deleted").

**AC-50 (who is a manager), my seeded case, old rule against new.** M1 Active with login and 5 reports, M2 login disabled with 2, M3 Left with 3, M4 whose only report is Left, M5 Active with login and 2 reports. **Old rule: 4 managers and 12 people. New rule: 2 and 7, which is the spec's figure.** The engineer's 4/12 and 2/7 are confirmed. Break-test: back to the old rule goes red on "(4, 12) != (2, 7)". **The reach figure has no row-count fault:** `position_readers` counts distinct enabled users, so a login holding two reader roles counts once and a disabled login counts not at all (break-test: counting role rows goes red).

**PRIV-1.** The CODE changed to match the spec, not the other way: a blank `category` is now listed as sensitive in both places. I first called the spec sentence mistaken, and withdrew that on reading the change. A new type cannot be saved blank, because the required Select starts on its first option, "Identity", which is itself sensitive; the branch is reached only by a direct write or an import. I pinned that the first option stays a sensitive one.

**The moved pins.** `test_leaver_report_089`: I agree. D25 opened that key; the test still checks she is refused the leaver-role key and that the record carries her name. `test_employee_documents_078` (AC-65, AC-45): I agree with the spec reading (AC-28, HR opens any type that has a file). **A limit to keep: the "reader who is not HR" half is simulated with `mock.patch` on `HR_ROLES`, not a real Positions reader. It proves the branch, not the persona.** Case 2 ("every other key refused"): the diff shows exactly one key removed, `alvoraa_positions_document_types`, with the same one-key change in the d25 and people_settings tests. **The non-System-Manager rule is strict:** a non-System-Manager may change only the Aadhaar and PAN image names. Proven in process with six refused combinations (an everyday type added beside an image, an everyday type dropped, a type swapped for an image, a plain everyday type, a lower-case look-alike), and tick, un-tick and image-for-image swap allowed. Break-test: treating every type as private goes red.

**The bulk scope read.** One reader at a time and in bulk now agree for: company-wide and store HR, System Manager, a non-HR login holding a company permission, an HR login whose only employee has Left, two companies, a Branch permission that applies to another doctype, and a child company with `hide_descendants` both ways. I found no narrowing lost. Break-test (earlier, engineer's): branch narrowing dropped goes red.

**AC-26/27 from a scoped-out caller.** Over real HTTP, 25 calls each: **same status, same exception, same message texts, in the same order, for a real out-of-scope row and a made-up one; median 17.3 ms against 17.4 ms.** (Both carry two messages, "You cannot see that person's details." and "You cannot open that document.") Control: the same login opens a document in her own branch. Break-test: the old two-route code goes red.

**Cold `position_reach`.** Measured on `browser_site` (1,000 active employees, 93 HR Manager readers), on the code at `9ba7b306`:
| Case | First call | Queries |
|---|---|---|
| fresh process, after a container restart | 1.21 s | 14 |
| fresh process, after Redis and the container restarted | 0.80 s | 14 |
| every reader's own cache cleared | 0.05 s | 15 |
| warm | 0.03 to 0.04 s | 14 |
The old 2.23 s cold figure (about 365 queries) is replaced by 0.8 to 1.2 s and 14 queries. **That is inside the 1.5 s page budget and over the 500 ms whole-API budget on the very first call after a restart**; the cost is process start-up, not the reach query. The Positions warning: 0.04 s, 18 queries, warm. Another stack was running in the same Docker machine; I did not control for it.

**The nine ACs with no test.** AC-8, 14, 15: JS test above (3 pass, red where the spec and dialog differ). AC-35, 54, 58, 62, 67, 91 and the partial AC-7 (log line carries the invite id and the type, no person and no file): green, in `test_slice_100_round2`. AC-50 (above), AC-105 and AC-119 (the engineer's versions in `r2fixes` pass; **my first versions were test defects, because they never switched the plan feature on, and I removed them**), AC-122 (green). AC-40 (who reads Comments on a joiner invite): **passes**, a manager, a peer, a store-manager login and the employee read nothing, HR reads it (default permissions of this site only; DTC's rows not checked).
AC-37 stays a release check (a human step: the read-only look at who holds `export` on Employee at DTC). AC-44 is replaced by D25. AC-57 is not chosen (DEC-2 is option Q).

**SEC and PRIV ids with no test carrying the id.** SEC-6: confirm read names the person (round 2). SEC-8: no shipped text claims a payroll restriction (round 2). SEC-13: no test; **I ran a diff scan against the merge base `0d420080`: no added `allow_guest`; 7 new whitelisted functions (`open_earlier_copy`, `remove_employee_document`, `open_my_document`, `zip_files`, `send_my_document`, `what_will_be_copied`, `get_visibility_warning`)**, none returning a file address. PRIV-1: pinned, see above. PRIV-2: red, item 2. **PRIV-6: untested by design.** There is no `alvoraa_legal_hold` field on Employee and no purge (D18 counts only). PRIV-11: the AC-119 test. SEC-6's recovery step (HR removes a misfiled row, a log row records why) is the D1/D2 path and is covered.

**Could not check or not run:** the full `alvoraa_portal` suite and the DOM runner at this SHA (see the last section); a browser re-check of the 390 px screens at `9ba7b306` (the browser site lacks the new field and I did not migrate it; the earlier browser checks were at `d804ba84`); `test_joiner_079` timing against a baseline; DTC's real permission rows; the Hindi wording.

## Full suite and DOM runner
FULL_SUITE_LINE

## Human checklist (not automated)
Each case: signed in as the role named, on `https://dev.alvoraa.co`. Labels below come from the spec and prototype and were **not read off the live screen: confirm every word, and ask the System Manager where a label differs.** Result box on every case: Not run.
- **H1. Hire dialog (AC-14).** HR Manager, Desk, open a submitted joiner invite with two documents, one that cannot be copied. Press the link button. You should see "Nothing is lost yet..." with the type name. It is a Fail if the dialog gives no sign of which file failed (it is today's behaviour). Result: Not run.
- **H2. Removal reason.** HR Manager removes a document with the reason "test". Sign in as that employee's manager and open the employee in Desk: you should see no reason anywhere. Result: Not run.
- **H3. A restore drill and a breach drill, ALV-613 orphan sweep.** Not automatable. Cadence: before each release that touches documents.
- **H4. Hindi.** A Hindi reader reads the 113 machine-drafted sentences. Result: Not run.
- **H5. AC-37.** A read-only look at who holds `export` on Employee at DTC, dated note in this folder. Result: Not run.
