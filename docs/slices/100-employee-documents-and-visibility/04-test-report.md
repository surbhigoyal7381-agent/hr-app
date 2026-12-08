# Slice 100 - Test report (step 4, after rounds 3, 4 and 5 and the rebase)

**Verdict: FAIL, on two things that are ours and small.** Everything else in the slice's own tests is green and the privacy fix is proven. Read "Ours and red" first.

**Code tested: `699278d0`** (the rebased tip; `bfa4410a` after it is notes only). Tests ran on my own cloned site `proof_site` in the private stack `alv585-*` (Frappe 16.35.0, never `test_site`). That site's schema is older than the code (see "Environment"). Nothing was pushed or deployed.

**The full `alvoraa_portal` suite was NOT run at this SHA.** The product owner decided (D36) that CI runs it on the pushed commit. A partial local run of it at an earlier SHA is described below and is not a result.

## Ours and red (P1: fix before dev)
1. **A pinned 098 test went red because of this slice: `test_joiner_098_roles.test_an_hr_user_cannot_read_the_access_log_and_an_hr_manager_can` (AC-34).** Ran it at `2291fe74`: "an HR Manager cannot read it". Proven ours: with our `Alvoraa Photo Access Log` hook (`register_notice.notice_has_permission`) forced to allow, the same test passes; with it live it fails. Cause: the rows a joiner's mint or sign-in writes name **no employee**, and our scope rule (the by-name hook and the list condition `photo_log_query_conditions`) hides a row with no employee from every HR Manager. I checked the list too: HR Manager's list for that row is empty, so by-name and list agree. Effect: HR Managers cannot see the joiner-invite entries of the access log that slice 098 promised them. Fix is the engineer's: decide who may see a no-employee row (scope it by the invite's company, or let HR Manager see it).
2. **`test_notices_076.test_the_two_doctype_sets_stay_disjoint` is red because this slice added an inbox part.** `inbox_api.ROW_KEYS` is now 8, the pin says 7 and tells the next person to check by hand. The new part is `documents` (Employee Document types), which is not a notice doctype, so the check passes by hand; the pin's number needs to become 8. Ours (`inbox_api.py` changed in this slice).

## Open exposures (not fixed by this slice; do not drop them)
- **ALV-611 (Critical, pre-existing).** HR's rejection note (`remarks`) and the typed `document_number` (the Aadhaar number on an Aadhaar row) are readable through `/api/resource/Employee/<id>`, `frappe.client.get` and `getdoc`. Proven over HTTP at `91194d58`: the direct manager reads both; a manager **two levels up**, holding only her own-record permission, reads both; a colleague reads both **only if she holds no own-record User Permission**, and every ordinary login gets that row at sign-in (`own_record_permission.on_login`, ALV-249), which closes the colleague with a 403. So it is the D-2 tree choice (a manager sees everyone below). Decision D30: not blocking this slice. The expected-failure test names ALV-611 and stays.
  Not checked: DTC's real permission rows; how many DTC logins have no own-record row (excluded roles, accounts the sign-in hook has not reached).
- **ALV-613 (orphaned `empdoc-` bytes, no cleanup).** The "already there" path is now closed (F5, below). The case where a deletion fails after the commit still leaves bytes (D1 is a trade, not a closed window).
- **ALV-612**: out of scope, not tested.

## Proven (Ran it). SHA = where I ran it; "carried" = not re-run after the rebase
**At `699278d0` (rebased tree), module by module, all green:** round2 (21 ran, OK, 1 expected failure = ALV-611), round3 (6), round4 (9, OK, 1 expected failure = ALV-611 colleague), round5 (5), r2fixes (4), proof (18), perf (3), ac86 (2), d25 (4), d26 (6), http (4), logscope (2), w4 (2), `test_joiner_to_employee_082` (33), `test_joiner_098_photo` (7), `test_joiner_098_pins` (8). **`test_slice_100_documents`: 52 ran, 1 failed: the Positions-reach test, which is environment, not code (see below).**
**DOM runner at `699278d0`: `DOM tests: 48 run, 0 not run, 0 failed`.**
**At `2291fe74`, carried to `699278d0` (the later commits touched `portal.js`, one CSS file and the integrity script only):** `test_joiner_098_files` (17 OK), `test_joiner_098b` (25 OK), `test_joiner_079` (92 ran; 1 error was debris, see below; the class holding it re-ran 12 OK).

**F5 (the privacy fix), re-proven on the rebased tree at `699278d0`.** In-process, I removed the `copy_has_a_place` check (script on stdin; no repo file edited). Verified-type test RED and Received-type test RED, both "Lists differ: [{'name': ..., 'file_url': '/priv...'}] != []", an orphaned `File` row, the right reason. The control (a Pending row still gets its copy) stays green under the break. With the fix all three pass. The other caller, `send_my_document` (`hr_api.py`), is **read, not run**: it checks `employee_can_act` before `store_a_copy` and `attach_document` always attaches the copy, so I see no orphan there.

**Round 3-5 pins and their break-tests** (each went red for the right reason; controls stayed green): D28 reply keys (`documents_not_copied_types`, `legal_hold`, `delete_on`, `document_days`, `invite_older_than_document_days`) - a typed 45 in place of the nightly job's `_days` goes red, dropping `failed_types` goes red; D31 legal-hold sentence pinned word for word with no date (JS, 18 checks; changed sentence goes red); AC-60 Python word check against the real test - "Your consent is recorded." red, the allowed sentence twice green; PRIV-2 string check now allows the two Positions "not a masked number" sentences (D29) and still flags a claim beside them, "Your Aadhaar copy is masked." red; AC-113 off-chase figures (+1 document, +1 person, nothing sent; no-figures break red); ALV-611 colleague 403 (break: sign-in hook off, red). F4 passes; **not break-tested**.

## Not ours: the 48 failures from the cut local run, classified
(Run at `699278d0` on `proof_site` after clearing the queue keys.)
- **Environment, proven:** `test_growth_045`, `test_growth_screen_045`, `test_review_outside_010d`, `test_manager_release_audit`. The tables `KPI`, `Individual Goal` and `Company Value` do not exist on `proof_site` (`table_exists` is False for all three); the errors are "Module import failed for KPI/Individual Goal/Company Value" and "Table ... doesn't exist". The site needs `bench migrate`, which I may not run. None of those doctypes is in this branch's diff.
- **Environment, proven by a direct count:** the Positions-reach test in the documents module. `position_reach` returns None past 100 readers and `proof_site` holds **213** reader logins (leftovers from many runs). With the cap raised in-process the test passes. A fresh CI site should pass; the test depends on how many reader logins the site holds (P3).
- **Environment, proven:** `test_joiner_079` first-admin error: a leftover `s345.first.admin@example.com` user from my run that I killed mid-test. I deleted it; the class then ran 12 OK.
- **Not classified:** `test_field_app_password_signin_128`, 4 failures ("0 != 1": no sign-in email found in the Email Queue). Nothing in this branch's diff touches the field app or sign-in. The site has an outgoing account called "Alv469 Mail" left by another slice. Cause **not found**. Treat as unknown until CI reports.

## Environment traps I met (so nobody loses time)
- With no worker running, the queue fills (650 jobs) and fresh runs fail with `QueueOverloaded` in `setUpClass`. I cleared the two rq keys on my private redis before runs.
- The container reads the worktree live; a commit mid-run changes the code under a test. I restarted the bench container after each checkout and re-ran.

## Not run / owed
- The full suite (D36: CI). The cold first `position_reach` measurement (machine too busy; plan with the engineer). `test_joiner_079` timing against a baseline. DTC's real permission rows. The Hindi wording (113 machine-drafted rows; the hi.csv pin names 5 sentences, 33 new strings have no Hindi row). F4 break-test.
- **The visibility warning dialog has not been looked at in a browser by anyone**, after the corners changed to the 6px token and the warning sign became an inline SVG. It is owed and unseen.
- AC-60 is in the spec as the product owner's own wording; AC-14 does not yet carry the D31 legal-hold wording (the decision is ahead of the criterion).

## Human checklist (not automated). Labels below come from the spec, not read off the live screen: confirm every word, ask the System Manager where one differs. Result box on each: Not run.
- **H1. Warning dialog look.** HR Manager, Desk or portal as in the spec: open the Positions visibility choice that raises the warning. You should see the warning dialog with corners rounded like the other cards and a warning sign that looks like a triangle, not an emoji. It is a Fail if the sign is missing or the dialog looks different from the approved prototype. Result: Not run.
- **H2. Hire dialog (AC-14, D31).** HR Manager, Desk, open a submitted joiner invite with two documents, one that cannot be copied, then press the button that links the employee. You should see "Nothing is lost yet. The original {type} stays on this invite until {date}. Add it on {first name}'s record before then." (on an invite under a legal hold: "...stays on this invite while a legal hold is on. Add it on {first name}'s record."). It is a Fail if no note names the file that failed. Result: Not run.
- **H3. Removal reason.** HR Manager removes a document with the reason "test". Sign in as that employee's manager and open the employee: you should see no reason. (Today ALV-611 still shows the rejection note and document number to a manager; that is the open exposure.) Result: Not run.
- **H4. Restore drill and breach drill; ALV-613 orphan sweep.** Not automatable. Before each release that touches documents.
- **H5. Hindi.** A Hindi reader reads the machine-drafted sentences. Result: Not run.
- **H6. AC-37.** A dated, read-only note of who holds `export` on Employee at DTC. Result: Not run.
