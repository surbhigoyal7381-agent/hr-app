# Slice 103 · Senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The server rules are sound and the `decide()` move is a faithful copy. But the Approvals page shipped without its tick and result styling (it does not match the agreed prototype), and at least one older test suite will very likely go red in CI because proof is now on by default.

`SHIP WITH FIXES` here means: fix M1 and M2 (or get Surbhi's written yes to leave them), then present for the push to `dev`. It is not permission to push or deploy.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/103-proof-setting`, branch `slice/103-proof-setting`, HEAD `19c489858`. `origin/dev` fetched today. `git log HEAD..origin/dev` is empty, so nothing from anyone else came in and nothing needs a rebase. Merge base is `df458a6f`. Diff read: `git diff origin/dev...HEAD`, 32 files. I read every changed Python file in full where it matters (`attendance_proof.py` entirely, `decide_gates`/`decide`, `to_review`, `raise_correction`, `punch_fix.send`, `open_evidence`, `guard_company_settings`, the hooks block). I also read the whole `portal.js` diff and the three Python test files plus the DOM test.

**What I ran.** I did not use any container (the brief said not to), so **I ran no Python test**. Every Python count below is the test engineer's, not mine. What I ran myself:
- `python3 -m py_compile` on the six changed Python files: OK.
- `node --check portal.js`: OK.
- The full DOM suite (`NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js`): result in the Confidence section.

Labels used below: **proven** (I read the line or ran the command), **inferred** (drawn from what I read; the basis is given), **not checked**.

---

## Blockers

None.

## Majors

### M1 · P2 · The tick column and the result block have no styling. The built page does not match the approved prototype.

- **Proven.** `grep -rn "ap-tk\|ap-result\|ap-bulk" alvoraa_portal/alvoraa_portal/public/css/` returns nothing. The markup is at `portal.js:8251-8256` (tick and the "invisible slot" `<span class="ap-tk ap-tk0">`) and `portal.js:8299-8307` (result). The only CSS this slice added is `.ap-vq` (the viewer line).
- **What happens.** Rows with a verified file → the tick box is drawn at the browser's default size (about 13 px). The empty `.ap-tk0` span has no width. So ticked rows are pushed right and the other rows are not. You can see it in `screenshots/4-approvals-verified-ticked-approve-3.jpg`: ticked rows start about 16 px further right. After a bulk press, "Approved 3." is plain black text pressed against the group heading, with no green box (`screenshots/5-approved-3-result.jpg`).
- **Why it is wrong.**
  - The prototype draws a 24 px slot with a 20 px input, a hidden slot on other rows, and 44 px on the phone (`prototype-v1/index.html:69-70`). It also draws a styled result box (`:178`) that is green or amber.
  - AC-54 says "an invisible slot elsewhere, so rows do not jump". AC-59 says "a green block". AC-65 needs 24 px targets on a laptop and 44 px on a phone. None of these is met.
  - The memory rule "prototype parity: build it as drawn" applies.
  - The test report (round 2) says the screens match apart from "Replace" and the text link. That is not right. Its own screenshots show this gap.
- **Smallest fix.** About six CSS rules in `panels.css`, copied from the prototype's `.tk` rules and its result box: `.ap-tk` 24 px flex slot, `.ap-tk0{visibility:hidden}`, input 20 px (24 px with a 44 px slot under 640 px), and `.ap-result` with the existing ok-box colours. No JS change.

### M2 · P2 · Default ON will very likely break older test suites that raise an employee's own fix on a company the proof-off fixture never touches. Those suites were never run.

- **Proven (read).** `a7c71b088` switches proof off in only three places: `fixtures_043.ensure_company`, `CorrectionCase.setUp` and one 081 test. The 085/087/096/simplify suites get it through `ensure_company`, so they are safe (`test_held_day_085.py:47-49, 72`).
- **Two suites are not covered.**
  - `test_leave_063_rules.py:529-531` calls `raise_correction(d, d, "Forgot to Punch Out")` as Priya (her own record) with no file. Her company is created by `leave_063_fixtures.py:57-61` with a plain insert. A new Company starts with both switches at 1 (proven by the slice's own `test_a_new_company_starts_with_both_ticked`). Then `attendance_correction.py:1303` throws the proof sentence. **Inferred: `test_a_half_day_correction_reaches_a_half_day_leave_day` fails.**
  - `test_employee_window_084_independent.py:37` uses `frappe.db.get_value("Company", {}, "name")`, which is whichever company comes first. Route `"a"` is `raise_correction` with no file (`:96`). If that company has proof on, two things go wrong:
    - `test_the_boundary_day_is_allowed_on_every_way_in…` (`:126-131`) is refused.
    - `test_AC9_to_11…` gets the proof sentence instead of the window sentence. The proof check runs before insert, and the window rule runs inside insert. So its `assertIn("older than your organisation…")` fails.
  - **Inferred: likely to fail. It depends on which company the site returns first.**
- **Why it matters.**
  - The 07 §4 condition for the `decide()` move was "acceptable if the full decide test files (33) pass".
  - The test report lists as **not run**: the full Python suite, `test_attendance_correction` (round 2), `test_punch_fix_087` (never listed), 084, 063, 086, 096, simplify. So that condition is not shown by any recorded run.
  - A red CI on the `dev` push cancels the deploy, and the memory rule says to wait for CI.
- **Smallest fix.** Switch proof off in `leave_063_fixtures` (company creation) and in `Independent084.setUp`, the same one-line pattern as `a7c71b088`. Then run, one module at a time, every module that raises an employee's own request: 063 rules, 084 independent, 087, 086, 096, 096 QA, simplify, simplify QA, `test_attendance_correction`. Record the counts in `04-test-report.md`. My grep found 17 test files that touch Attendance Request without going through the proof-off fixtures. Most insert as Administrator (stamp 0) and are safe. Those two are the ones I traced to a refusal.

## Minors

### m1 · P3 · Mixed switches: an employee can turn a held-day fix (stamp 0) into an ordinary fix and skip the ordinary proof rule. Open question OQ-8 was never reported.

- **Inferred (read, not run).** The 00 analysis said OQ-8 would be "tested in the build and reported". `03-implementation-notes.md` is silent on it.
- The Employee role has `write` on Attendance Request (`hrms/.../attendance_request.json`, proven).
- `punch_fix._refuse_a_changed_time` refuses an employee's ordinary → held edit (`punch_fix.py:652`, proven). That direction is closed.
- But it allows held → ordinary by the employee on purpose (085 F4, comment at `:648-651`). Scenario: company has fix = 1 and held = 0 → employee sends a held fix (stamp 0, no file) → edits it by REST PUT into an ordinary request → the stamp stays 0 → the approver sees "No proof attached (not required for this request)" and can approve it.
- Limits: it needs mixed switches and a REST call, and a human still approves. Pay is not released without a person.
- **Fix options (decision for Surbhi or the BA):**
  - (a) in `guard_proof_fields`, raise the stamp to 1 when an own request stops being a punch fix and the ordinary switch is on;
  - (b) accept it and write it down.

  My recommendation is (a), about four lines. It never lowers a stamp, so OPS-22 holds.

### m2 · P3 · Closing the viewer does not redraw the list. "Mark proof verified" on the row then never appears until a reload.

- **Inferred from code**, consistent with the tester's P3 (a). `apViewerFor` sets `AP.opened[name]` (`portal.js:8485`), but only the end of a walk calls `apPaint()`. A plain Close (`mpfCloseDoc`) does not.
- **What happens.** The approver presses View → presses Close → the row still has no "Mark proof verified". AC-50 says it shows "after View has been opened on this page".
- **Fix.** Repaint the Approvals list when the viewer closes while `AP.vq` is set or `AP.opened` changed. Or redraw just that row.

### m3 · P3 · "Verified by …, 9 Dec, 4:12 pm" uses the browser's clock and an unchecked date parse.

- **Proven.** `apVerifiedBy` (`portal.js:8134`) does `new Date(on.replace(" ", "T"))`. The `on` value is `str(datetime)` with microseconds (from `frappe.utils.now()`), and it has no time zone.
- **What happens.** An approver whose browser is not set to the site's time zone sees a shifted time. If a browser rejects the 6-digit fraction, `ptClock` returns `""`, and the line reads "Verified by you, 9 Dec, " with nothing after it. Safari is not checked.
- The portal already has `ptStamp(stamp)` (`portal.js:6612`), described as "the site's clock, not the browser's", and AC-50 asks for "the portal's one clock helper".
- **Fix.** `ptStamp(v.on)` in place of the `new Date(...)` parse.

### m4 · P3 · The 20-row bulk time is still an estimate, and the timing assertion sits in the unit suite.

- `Timing.test_ac74…` times `decide()` alone. `approve_verified` per row also runs `decide_gates` a second time, a File read, a commit and a savepoint. So the reported ~7.5 s for 20 rows (worst, cold) is a lower bound for the real press. **Inferred.**
- nginx and gunicorn wait 120 s (07 §4, OPS-33), so nothing times out. The real cost is one worker held for that long.
- The `assertLess(20 * max(...), 10)` wall-clock check runs in CI and may flake on a slow runner (see ALV-235).
- **Fix.** Time one real `approve_verified` call of 20 rows once and write the figure in the notes. Consider moving the wall-clock assert out of the CI suite (keep the print).

### m5 · P3 · Two AC-49 cases are not proven through `verify_proof` itself.

- The "employee on own request" case is refused at `_may_review` (no submit permission), before `refuse_own_decision` is reached. The raiser and `not_yours_yet` cases have no `verify_proof` test.
- Risk is low, because the gates are `decide_gates`, which is shared with `decide()` by construction (proven by diff, below). Recorded so nobody reads AC-49 as fully covered.

### m6 · P3 · Prototype differences that still need Surbhi's yes

- "Replace" instead of "Choose another" (the shared `evPaint` button, `portal.js:13846`).
- **"Tick all verified" as a text link is NOT a difference.** The prototype draws it as a link-style button too (`prototype-v1/index.html:180`, class `ev-link`). The test report counted it as one; it is not.

<details><summary>Nits (P4)</summary>

- `to_review` (`attendance_correction.py:2127`): `p.pop("one_file")` only runs when `can_decide` is true, so rows the caller cannot decide still carry `one_file` in the payload. It is a harmless boolean. Pop it unconditionally.
- `proof_rows` docstring and the notes say "at most four queries". The code can make five: File, `exists("DocType", ACCESS_LOG)`, the log, User, Has Role. The count is still constant per page.
- `03-implementation-notes.md` says "No file name or person's name goes to a log". `verify_proof` logs the request id and the approver's login (`attendance_proof.py:227`). That is allowed by PRIV-2 ("request name, rule and actor"), but the note overstates it.
- `test_ac56_each_left_out_row_has_its_own_sentence`: the variable `own` is a clean row, not an own request. The name misleads the next reader.
- AC-14 says "Send stays unavailable until the upload finishes". The build keeps Send live and says "Wait for the picture to finish sending" (consistent with AC-16 and PX1). This is the better reading of two clashing ACs; record it as such.
</details>

---

## The two regressions the brief asked about

**`decide()` gate block → `decide_gates()`. Proven faithful.** I diffed the old `decide()` body (from `origin/dev`) against the new `decide_gates()`. The only differences are:
- the literal `"attendance_correction.decide"` became the `endpoint` argument in three `refuse` calls (log label only);
- `return capacity` was added.

`decide()` still does `_may_review`, the locked `get_doc` and the "not found reads as out of scope" refusal itself, then calls `decide_gates`. The approve and decline paths after it are byte-for-byte the same. Signature unchanged. Callers: `portal.js` (Approvals row) and `next-inbox.js` (the discarded page), as the 00 analysis listed.

**`CorrectionCase.setUp` switches proof off. Proof-on is still tested. Proven.** The proof-on tests do not inherit `CorrectionCase`:
- `ProofCase` builds on `test_punch_fix_087.PunchFixCase` and calls `self.switches(1, 1)` inside each test body, after setUp. So the fixture's `_proof_off` cannot undo it.
- That covers 103 (27), 103_b (20) and 103_c (9), all at stamp 1.
- `test_the_three_row_states_and_no_proof_keys_leak` covers proof-on with the Approvals rows.

The cost is M2: switching off in two shared fixtures hides the new default from the suites that use them, and two suites that do not use them were missed.

---

## AC verification

| AC | Status | Evidence |
|---|---|---|
| 1, 2, 4, 9 | met | `held_day.py` FIELDS, `COMPANY_DEFAULTS`, guard fix (read); tests in `Switches` (tester ran) |
| 3 | not checked | Desk amber line never rendered by anyone |
| 5, 7 | not checked | needs a tenant copy (release item OPS-20) |
| 6, 8 | met (local) | 103_c `Migration` |
| 10, 12, 13 | met | own form now calls `evInit` (`portal.js:6036`); DOM test "own form"; browser round 2 |
| 11, 18 | met | pre-check before `reserve` in both endpoints (read); `Filing` tests |
| 14 | partial | extra line drawn on upload failure (read); Send live, not "unavailable" (see Nits) |
| 15, 16 | met (hand walk) | no DOM test; tester's browser walk |
| 17, 19, 20 | met | `send` reserve/attach (read); `Filing` tests |
| 21 | not checked | 61st upload not run |
| 22-27 | met | `stamp_proof_required`, `guard_proof_fields` (read); `Stamp` tests; breaks by the engineer |
| 28-31, 33 | met | `require_proof_before_approval` before `punch_fix.before_submit` (hooks read); `Approval` tests |
| 32 | met, weak | the stamp is only written at insert; the tester notes the pin cannot fail |
| 34, 35 | met (logic) | `apRowHtml` (read); DOM test |
| 36, 63 | partial | constant count is shown for File reads only; the views and log queries are not counted |
| 37 | not checked | manager row path not driven |
| 38, 39, 41 | met | `acForm` hides `#ac-file` for others; `acPf.who` hides the block; 103_c |
| 40 | partial | inferred from AC-23; Team Fix, `send_held` and `send_bulk` not run |
| 42, 43, 45 | met | `open_evidence` scope (read); tests |
| 44, 47, 62, 66 | met | tests; I read the log lines |
| 46 | met | 103_c |
| 48, 51, 52, 53 | met | `verify_proof` (read); `Verify` tests |
| 49 | partial | see m5 |
| 50 | partial | logic right; the row button needs a repaint (m2); time helper (m3) |
| 54 | **partial** | logic and wording right; **no slot or size styling (M1)** |
| 55, 56, 58, 60 | met | `approve_verified` (read); `Bulk` tests |
| 57, 61 | not checked | no test |
| 59 | **partial** | words right; **not a green block (M1)** |
| 64, 69 | met | signature test; shared gates |
| 65 | **not met** | tick targets are the browser default (M1); 360 px pass not done |
| 67, 68 | met | tests |
| 70-73, 75, 76 | not checked | release / DevOps items |
| 74 | partial | `decide()` timed; bulk itself not timed (m4) |

## NFR verification

| Budget / dimension | 00 claim | What the code does | Result |
|---|---|---|---|
| Performance, Approvals page | neutral, max 3 queries | up to 5 batched queries plus `_employee_for` (1); constant in rows. **Inferred** | pass, claim slightly off |
| Performance, bulk | "the one place that could degrade" | 20 × (gates twice + File read + `decide`) in one request; about 7.5 s+ estimated, not measured | accepted trade-off (Surbhi, OQ-4); measure once (m4) |
| Security | improves | stamp by the server at `before_insert`, caller value ignored, guard on save, approval refused at `before_submit` for every door, SEC-9 closed, gates shared with `decide`. No `ignore_permissions` added (grep) | **pass** |
| Reliability | neutral | stamp fails closed; per-row commit + savepoint with plain-rollback fallback; replacement request exempt | pass |
| Scalability | neutral | cap 20 enforced on the server before any read | pass |
| Maintainability | neutral | one new file; gates shared. Dead code noted under What to delete | pass |
| Data integrity | improves | "verified" derived from the one private file; `db_set(update_modified=False)` keeps the held-day token (AC-51 test) | pass; OQ-8 gap (m1) |
| Compliance / privacy | degrades, knowingly | mandatory files from release day with the clean-up OFF | **OQ-1 still open; blocks `main`** (spec, 07 OPS-1 P1) |

## Compliance verification

| Obligation | Mechanism in the diff | Test | Status |
|---|---|---|---|
| Access control on files (DPDP s.8(5), Rule 6(1)(b)) | `open_evidence` scope via `_scope_conditions` | `test_ac42…`, `test_ac43_ac45…` | discharged |
| Logs and review (Rule 6(1)(c)) | view log + verified-by/on/file + review stamps | `test_ac68…` | discharged. **Caveat:** `refuse()` security lines are 0 bytes everywhere (ALV-391), so "refusals are logged" must not be claimed |
| Notice before collection (PRIV-1) | hint above the buttons, both modes, both forms | DOM "own form" + hand walk | discharged (day-fix form DOM-tested; held panel by hand only) |
| No file detail leaves the file (PRIV-2) | names and sentences only | `test_ac44…`, `test_ac47…`, `test_ac62…` | discharged |
| Employee does not see the HR verifier (PRIV-3) | `_shape` drops 4 keys; `request_fields` untouched | `test_ac66…` | discharged for portal payloads. **Not checked:** the employee's own `GET /api/resource/Attendance Request/<name>` (the Employee role has read) would return `alvoraa_proof_verified_by`. PRIV-3 is written about `my_requests` and the day sheet only, so this is outside its words. It belongs to the security review (06) |
| Storage limitation | none: clean-up stays OFF | none | **not discharged. OQ-1 (Surbhi + counsel) blocks `main`** |
| Retention + legal hold (PRIV-4) | held-day proof is `kind="dayfix"` | `test_ac46…` | discharged (when switched on) |
| Fail-closed approval | `before_submit` refusal, no warn path | `test_ac28…` | discharged |

## What to delete

1. `attendance_proof._is_my_own` (`attendance_proof.py:189-191`). It is defined and never called (grep: 1 hit, the definition). Nothing breaks if it goes.
2. The other-person branch change at `portal.js:6065-6069`. `acForm` no longer draws `#ac-file` when `is_self === false`, and `d.proof_fix` is only sent for one's own month. So `if (document.getElementById("ac-file")) evInit(...)` in that branch can never run. Delete the block rather than keep editing it.

Nothing else: every field, hook and endpoint maps to an AC. No new DocType, no flag, no cache, no new dependency, no edit to `hrms`/`erpnext`/`frappe` (proven by the diff file list).

## What was done well

- **The rule lives on the document, not the screen.** Stamp at `before_insert`, guard at `validate`, refusal at `before_submit`. Desk, REST, import and the portal all meet the same three checks. The form check is only a courtesy that says the sentence first.
- **"Same gates as decide" is true by construction.** The gate block was moved, not copied. The move is a clean cut (diffed above).
- **"Verified" is worked out from the file itself** (exactly one private file whose id matches). A swapped or second file voids the mark without anybody clearing a flag.
- **`db_set(update_modified=False)`** keeps the held-day `seen` token valid after verify, with a test (AC-51) that would catch it.
- **Bulk has no approval logic of its own.** Each row is a real `decide()` in its own savepoint, with the `held_team` rollback fallback. Out-of-scope and missing names get one shared sentence, so request names cannot be guessed and walked (099's lesson kept).
- **The guard on new Companies** compares against the field's default, so default-ON does not lock a non-System-Manager out of creating a company.
- **The test engineer strengthened the Wiring test** after watching a one-wrong-call break pass it, and recorded that.

## Confidence

- **Proven by me:** the `decide_gates` move; the hook order; the stamp, guard and approval logic; the absence of tick/result CSS; dead code; nothing incoming from `origin/dev`; Python compile and JS syntax OK.
- **DOM suite (run by me, HEAD `19c489858`):** "DOM tests: 53 run, 0 not run, 0 failed" (exit 0). The slice's own `portal_proof_103_test.js`: 31 passed, 0 failed. This confirms the test engineer's round-2 figure of 53/53. Note that this suite stubs the server, so it cannot catch M1 (it checks markup, not styling) or M2 (Python).
- **Not run by me:** every Python test. All Python counts (103: 27, 103_b: 20, 103_c: 9, 087_proof: 11, 099: 26, 081: 51) are the test engineer's from round 2, on `e2e603`. To confirm M2 I would need a bench with this worktree mounted. The commands would be `bench run-tests --module alvoraa_portal.tests.test_leave_063_rules` and `…test_employee_window_084_independent`.
- **Not checked:** the Desk amber line (AC-3); phone 360 px and Safari; a tenant-copy migrate (AC-5/7); OQ-5 (can the employee delete their own proof File after approval; that is the security review's); OQ-9 (Company version history).

**Must-know questions (they hold the verdict):**
1. M1: build the tick and result styling as drawn (my recommendation), or does Surbhi accept the unstyled page in writing?
2. M2: will the engineer fix the two fixtures and record the full list of modules that raise employees' own requests before the `dev` push? Until that is done, I am ranking it provisionally as "CI will go red".

**Should know:** m1 (OQ-8) is a decision for Surbhi or the BA: close it with a raise-only re-stamp, or accept and write it down.

**Release gate already known and unchanged:** OQ-1 retention blocks the push to `main`, not `dev`.

## Subtract pass on this review

I removed three draft findings that I could not turn into a failure scenario:
- a worry that `stamp_proof_required` trusts `owner`: Frappe sets `owner` to the session user on insert, as cited in 00 §5.1;
- a suspected `can_decide` ordering bug in `to_review`: `_with_decide_flag` runs before the loop;
- a SEC-9 regression for line managers: `_scope_conditions` returns `None` for non-HR callers without Branch permissions, the same as `decide`.

I also dropped a separate finding about the `verify_proof` log line. PRIV-2 permits it, so it moved to the Nits.
