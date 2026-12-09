# Slice 103 test report (ALV-635)

Tester: test automation engineer. Date: 9 Dec 2026.
Code tested: worktree `103-proof-setting`, branch `slice/103-proof-setting`, HEAD `262cc2c66` (on top of `a7c71b088`, `10ab82eec`, `ed96fdabd`, `621d55c5e`), plus the uncommitted Wiring test described below.
Stack: `e2e603-bench` / `e2e603-db`, site `e2e603.localhost`. Schema came from this slice's code (hrms, alvoraa_portal, alvoraa_goals mounted from this worktree). Nothing pushed.

## ROUND 2 (after 702a49042): VERDICT PASS WITH KNOWN DEFECTS (P3 only)
Round 1 below is kept as history. Both P1 bugs are fixed, proven in a real browser.

**Counts (my runs, e2e603, one module at a time; schema from this slice's code; HEAD 8f27e5056):**
test_attendance_proof_103 27 OK . test_attendance_proof_103_b 20 OK . test_attendance_proof_103_c 9 OK . test_punch_fix_087_proof 11 OK . test_approvals_099 26 OK . test_expense_evidence_081 51 OK . DOM suite (`NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js`): 53 run, 0 not run, 0 failed. Not re-run this round: 434, 068, shift_decide_099, held_day_085, test_attendance_correction, full Python suite, fresh-site install.

**The engineer's two uncommitted edits:** the AC-56 edit was right (it passed). But my first run of 103_b FAILED: `Walk.test_verified_next_has_no_endpoint_of_its_own` still scanned portal.js for `acApi("...")`, which the fix removed. I changed it to read both call forms (committed). The Wiring test as the engineer rewrote it passed, but a break of ONE verify_proof call did not fail it (a set hides one wrong call among two correct ones); I added a count of all three calls and a check that no `attendance_correction.(verify_proof|approve_verified)` remains.

**Break tests (each broken once, watched fail, restored with git checkout, tree clean):**
- AC-56: changed-proof check removed -> `(3, 3) != (2, 4)` FAILED.
- Wiring: approve_verified asked of attendance_correction -> FAILED.
- Wiring: first verify_proof call asked of attendance_correction -> passed before my strengthening; FAILED after ("Lists differ").
- AC-32 pin: approval reads the live company switch instead of the stamp -> FAILED. (The pin is no longer weak.)

**Browser, e2e603 (localhost:8603, SW unregistered, hard refresh needed because the browser had cached the old portal.js and panels.css; the served files had the fix):**
1. Employee own day-fix, proof ON: block shows ("Proof / Required / Your company needs proof for this. ... Do not attach medical papers here. Your manager and HR can see it." above Take a photo / Choose a file). No file: "Your company needs proof for this fix. Attach proof above, or ask your manager to raise it for you.", nothing created. With file: sent; DB: stamp 1, one private file. (screenshots/1)
2. Proof OFF: block reads "Add a photo or document if you have one ... Your manager reads this request ... Do not attach medical papers here." Send with no file works; DB: stamp 0, no file. (screenshots/2)
3. Approver: viewer footer now padded and matches the rule in panels.css (screenshots/3). Real "Verified, next" (no patch) marked rows and opened the next ("Request 4 of 10, 5 of 10 ..."); "Skip" opened the next and marked nothing (server log and DB agree: 30 Nov and 28 Nov verified, 29 Nov not). "Tick all verified (3)", "Approve 3 verified" (screenshots/4), result "Approved 3." and 13 to 10 waiting (screenshots/5). "Mark proof verified" on a row after View: shows "Verified by you, 9 Dec, 11:38 PM" (screenshots/6). The needs-proof row still shows its sentence with Decline only.
Differences from prototype: "Replace" not "Choose another" (engineer flagged, needs Surbhi's yes); "Tick all verified (N)" is a text link; I did not compare the viewer to the prototype pixel by pixel (the prototype has no viewer markup I could find).

**Known defects, P3:** (a) closing the proof viewer with "Close" part-way through a walk does not redraw the list: rows just verified still show "Mark proof verified" until the page is reloaded (server state is right). (b) Stale committed rows left by older tests still fill the Approvals page on a shared test site. (c) Browsers may show cached old portal.js/panels.css after a deploy; the `?v=` stamp did not change on e2e603 (deploy item for DevOps, not this slice).
Still gaps (unchanged): AC-3, AC-5/7 on a tenant copy, DOM tests for the forms' DOM (AC-10/14/15/16/38 now covered only by hand walk), AC-21, 37, 57, 61, 63, 65, 70, 72, 73, 75, 76 and the human checklist below.

---
## ROUND 1 history: Verdict: FAIL

Two bugs stop the slice. Both show only in a real browser; every earlier test passed over them.

**P1-1. The employee's day-fix form has no proof control.** `portal.js:6034` returns early for an employee's own record, before `evInit("ac-file", ...)` at `portal.js:6065`. The block `#ac-file` stays empty. With proof required, the employee presses Send, is told "Attach proof above", and there is nothing to attach. A day-fix through this form cannot be sent. (Reproduced as Employee on e2e603: Attendance, click Tue 8 Dec, "Something wrong? Tell HR", pick a reason, press "Ask HR to fix this day". The grey empty bar and the refusal were on screen. Calling `evInit` by hand showed the correct "Proof Required" block and the send then worked.) The held-day panel is fine. Fails AC-10, AC-12, AC-14 on the live screen. The same early return existed before the slice, so the 081 optional block was never drawn on this path either, but this slice makes it required.

**P1-2. Part B never works in the browser.** `portal.js:8423`, `:8456`, `:8516` call `alvoraa_portal.attendance_correction.verify_proof` and `.approve_verified` (through `acApi`, `portal.js:5657`). Both functions live in `attendance_proof.py`. The browser got: "module 'alvoraa_portal.attendance_correction' has no attribute 'verify_proof'". "Mark proof verified", "Verified, next" and "Approve N verified" all fail. Fails AC-48, AC-50, AC-54, AC-59. Why nothing caught it: Python tests call the function directly; the DOM test stubs the route by bare name. With acApi patched by hand in the page to the right module, all three actions worked end to end (see journeys).

Fix hints (not mine to apply): for P1-2, call `alvoraa_portal.attendance_proof.<fn>` from those three places (or import the two into `attendance_correction`). For P1-1, call `evInit("ac-file", ...)` before the early return, or when the form is opened.

## Counts (all run by me on e2e603, one module at a time)

| Module | Ran | Result |
|---|---|---|
| test_attendance_proof_103 (Part A) | 27 | OK |
| test_attendance_proof_103_b (Part B) | 20 | OK |
| test_attendance_proof_103_c (mine, gap fillers) | 9 | 8 pass, **1 fail on purpose** (the Wiring test; it catches P1-2) |
| test_punch_fix_087_proof | 11 | OK |
| test_expense_evidence_081 | 51 | OK |
| test_decide_refusals_alv434 | 4 | OK |
| test_approvals_099 | 26 | OK |
| test_decide_now_068 | 13 | OK |
| test_shift_decide_099 | 22 | OK |
| test_held_day_085 | 45 | 39 pass, 6 fail (see below) |

Not run: DOM suite (`scripts/run_dom_tests.js`), the full Python suite, `test_attendance_correction` (the engineer reports 148; I did not run it), a fresh-site install (OPS-23 / AC-70), CI.

**Neighbour failures before `a7c71b088` (seen in the engineer's first run)**: 081 (1 error) and 434 (4 errors) failed because proof is on by default and those fixtures file as an employee with no file. They pass now.

**test_held_day_085, 6 failures**: all say "the backfill script is not at /home/frappe/frappe-bench/scripts/alv392_held_backfill_grace.py". The file exists in the repo (`scripts/alv392_held_backfill_grace.py`), the container mounts only `alvoraa_goals`, `alvoraa_portal`, `hrms` and `sites`, so `scripts/` is absent. Neither the script nor `test_held_day_085.py` differs from origin/dev in this slice (`git diff origin/dev --stat` on both is empty). Proven cause: unmounted path. Not run: the same module on origin/dev code (no second stack). Inference: independent of the slice.

## a7c71b088 switches proof OFF in CorrectionCase and one 081 test: does it hide anything?
Proof-on behaviour is tested by the slice's own modules (103, 103_b, 103_c, 087_proof use the default of 1 and pass). The switched-off classes test other rules (decide wording, approvals page, etc.). One cost: no test combines proof-on with the Approvals page rows for old stamp-0 requests except `test_the_three_row_states...` in Part A. Acceptable.

## Break tests (guard broken, test must fail, then restored with `git checkout --`; I edited repo files in my own worktree, not in-process, then restored; `git status` clean after)
| Guard broken | Test that failed |
|---|---|
| stamp ignores who raised it (`own = True`) | `test_ac39_ac41_...` (1 != 0) |
| verify stores no verifier | `test_ac68_...` |
| verify answer leaks the file URL | `test_ac47_ac44_...` ("/private" found) |
| validate guard removed, for AC-32 | **did not fail** (test passes). AC-32 is a no-regression pin; the stamp is only written at insert, so there is nothing to break. Weak by nature. |
| the engineer's 8 breaks (table in 03-implementation-notes) | not re-done by me; the engineer's account only |

## Coverage: AC to test
Part A and Part B tests named by the engineer: AC-1, 2, 4, 9, 11, 12, 13, 17, 18, 19, 20, 22-31, 34, 35, 36, 42, 44, 48-56, 58-60, 62, 64, 66, 67, 69, 74 (all pass; names in the test files).
Added by me (file `test_attendance_proof_103_c.py`): AC-6 and AC-8 (second migrate keeps an untick; old stamp-0 request approves), AC-32, AC-33, AC-39 and AC-41, AC-43 and AC-45, AC-46, AC-47, AC-68, plus the Wiring test.
Written as tests but proving only part: AC-7 (I check old requests approve, not the before/after counts on a tenant copy), AC-40 (inferred from AC-23: Team Fix, send_held, send_bulk run as a manager so the stamp rule gives 0; not run through those three).
**Gaps (no automated proof):**
- AC-3 (Company form amber line, Desk): not tested.
- AC-5 / AC-7 / AC-20a-c counts on a copy of a real tenant database: not run (no tenant copy; forbidden to use real data). On e2e603 after migrate the engineer reports 10 of 10 companies at 1, not re-checked by me.
- AC-10, 14, 15, 16, 38 (DOM of the forms): no DOM test exists. AC-10/12/14 fail live (P1-1). AC-15 and AC-16 walked by hand: held panel shows the block above Send, Send is disabled until time and reason are set, then the refusal sentence shows with no file, then it sends with one (stamp 1, private file confirmed in the database).
- AC-21 (61st upload refused): not run; the 081 module covers the shared limit by kind "bill" only [ASSUMPTION: same code path].
- AC-37, AC-57 (manager-verified row approved by HR), AC-61 (two approvers at once), AC-63 (one query for the views lookup at 5 and 50 rows; Part A has the files count only), AC-65 (accessibility: aria-label on ticks is in the DOM test, keyboard, 24/44 px and 360 px phone pass not done).
- AC-70 (fresh site), AC-72, AC-73, AC-75, AC-76 (release and deploy items): not automatable here; for the human or DevOps list.
- AC-74 timing: the test passes under its half-second bound; I did not record the figures.

SEC: 1 (AC-2, 9), 2 (AC-22-27), 3 (AC-28), 4 (AC-17-19), 5 (AC-48, 49), 6 (AC-27, 67), 7 (AC-52), 8 (AC-55, 56, 58, 60), 9 (AC-42, SEC-9 broken and failed by engineer). PRIV-1 text seen in the held panel and in a hand-initialised day-fix block (not on the real day-fix path, P1-1). PRIV-2 (AC-47, 62), PRIV-3 (AC-66, plus I saw that `punch_fix.send` returns no proof key), PRIV-4 (AC-46). OPS-4/5/11/12/15/17/18/19/22: covered by tests above. OPS-1, 2, 3, 9, 20, 23-27: human or DevOps, not automated.

## Journeys in the browser (e2e603, localhost:8603, synthetic users, service worker unregistered, 0 registered)
Setup: company "ALV085 Company" (both switches on), employee Meera and others, HR. I set stale test requests from earlier runs to Withdrawn on this stack so the Approvals page was readable; an earlier run's debris was 72 waiting rows (tests commit rows and leave them: P3).
1. Employee day-fix, proof required, no file: refusal text shown, nothing sent, but no way to attach (P1-1). With `evInit` called by hand: block text matches prototype word for word ("Proof / Required / Your company needs proof for this. ... Do not attach medical papers here. Your manager and HR can see it."); photo attached; sent; request stamp 1 with one private file.
2. Held-day panel: block between "Why?" chips and Send, "Required" tag, text correct. Send with no file: red "Your company needs proof for this fix. Attach proof above, or ask your manager to raise it for you." Send with file: request created, stamp 1, private file, time 18:05.
3. Approver (HR): rows show "Proof attached . View"; row with stamp and no file shows "This request needs proof and has none. Decline it, or attach proof to it in Desk first." with Decline only; no tick on unverified rows; "Tick all verified (N)" link present.
4. Viewer: "Request 4 of 6 . name . 5 Dec", "Verified, next", "Skip". "Verified, next" **failed** with the module error (P1-2). With acApi patched in the page: Verified, next marked the row and opened the next; Skip opened nothing further and marked nothing; last row ended the viewer.
5. Mark proof verified on a row after viewing it: shown only after View; works only with the patch; then "Verified by you, 9 Dec, 10:47 PM".
6. Approve N verified (patched): label "Approve 2 verified", result block "Approved 2.", list refreshed from 7 to 5 waiting.
Differences from prototype: button says "Replace", not "Choose another" (engineer's note, needs Surbhi's yes); in the viewer the "Request n of m" line and the two buttons sit flush against the left edge with no padding (cosmetic, P3); "Tick all verified (N)" is a text link, not styled as a button [prototype not compared pixel by pixel].
Not driven: manager-as-approver path; the 360 px phone pass; Desk Company form.

## Other findings
- P3: `test_ac56_each_left_out_row_has_its_own_sentence` has a self-comparing assertion (`assertEqual(out["approved"], 1 if status(own)==0 else out["approved"])`) that cannot fail. Test debt.
- P3: tests leave committed rows behind (bulk and 085 backfill commit); a fresh Approvals page on the shared test site fills with stale "Hd..." rows.
- P4: the Wiring test prints the whole portal.js into the failure output (local variable dump). Cosmetic.

## Files
- Test file I added: `alvoraa_portal/alvoraa_portal/tests/test_attendance_proof_103_c.py` (committed `262cc2c66`; the Wiring class added after is uncommitted until the coordinator says otherwise — see below).
- This report. Seed scripts and logs: `/private/tmp/claude-501/s/491756322270/scratchpad/` (t103*.log, brk103.log, seed103.py).

## Human checklist (not automated)
Desk Company form amber line (AC-3); phone 360 px pass and accessibility (AC-65); 4 MB photo over a slow link (AC-75); disk and File count before switch-on (OPS-2); migration on a copy of a real tenant (OPS-20); fresh-site install and `check_app_integrity.py` (OPS-23); release items AC-72/73/76; retention answer before switching on (OPS-1). Each needs a named person and a cadence from DevOps.
