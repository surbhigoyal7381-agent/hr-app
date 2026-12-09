---
slice: 101-attendance-report-export
artifact: 05-review
author: hrms-technofunctional-reviewer (step 5 of /slice-build)
date: 2026-12-09
risk tier: 1
reviewed: worktree /Users/mac/hr-app/.claude/worktrees/attendance-export, branch slice/attendance-export, HEAD bd2ef831, base origin/dev 55ed5ed7
ran: container attx-bench, site test_site (the container mounts THIS worktree - md5 of attendance_export.py matches on both sides)
not run by me: hrlocal-bench, ppj.localhost, dev, production. No push, no PR, no docker cp, no migrate, no build, no clear-cache. I edited no source file.
---

Labels on every claim: **proven** (I read the line or ran the command and saw the output) ·
**inferred** · **not checked** · **unreviewable**.

# Verdict: SHIP WITH FIXES

One Major and three Minors. Nothing leaks across a company, a branch or a role in any
path I traced. The one finding worth holding the release for is **not** a leak: it is a
screen sentence and a durable audit row that can both understate the size of the widest
export the product makes, and no test written could ever have shown it.

`SHIP WITH FIXES` is advice. It is not permission to deploy.

---

## 0 · What I ran myself, and what I am taking on trust

| Check | Result | Label |
|---|---|---|
| `node scripts/run_dom_tests.js` (whole DOM suite, this worktree) | **DOM tests: 51 run, 0 not run, 0 failed** | proven, re-run by me |
| `bench --site test_site run-tests --module alvoraa_portal.tests.test_attendance_export` | **Ran 39 tests ... OK** (the second batch summary was cut off by my own `tail`; the 39 I saw are green) | proven, re-run by me |
| `bench --site test_site run-tests --module ...test_attendance_export_verify` | **Ran 5 ... OK** and **Ran 14 ... OK** - 19 tests, 0 failed | proven, re-run by me |
| `git fetch origin dev` + read of the incoming diff | 6 commits (ALV-610, ALV-601, ALV-574). They touch `portal.js` at line 23798 (one colour token in `pfRatingLabel`) and `panels.css` at line 3793 (one radius token), plus `goals_api.py`, `performance_api.py`, `fixtures_095.py` and three test files. **Nothing this slice touches, no behaviour overlap, no surprise content.** The new `.tr-dl-*` CSS block sits at line 2633 and the new `trDl*` JS at 18862-19046, far from both | proven |
| `FORMULA_TRIGGER_CHARS` in the image's Frappe | `("=", "+", "-", "@", "\t", "\r")` - no line feed | proven |
| 2,116-row timing, 10 filter states, scope edges, writer bytes, per-user rate limit, nothing on disk or in Redis | the test engineer's figures. I re-ran the suites that hold them and they are green on this HEAD, so the tests pass; I did **not** re-derive the seconds or watch his 29 break-tests fail | partly proven |
| Phone layout, 200% zoom, contrast, Hindi wording, Excel behaviour | **nobody has used a browser or Excel** | not checked - still owed (H1-H4) |
| DTC / dev / production data (G-R1, G-R2, G-R9, G-R10, `enable_early_exit_marking`) | no access | not checked |

**The impact analysis exists and is unusually honest** (`00-impact-analysis.md`): it names
eight pieces of bad news before the strategy, and three of its corrections (the stale
`source` option count, the `employee_number` visibility widening, the `escape_formula_injection`
route) are visible in the code as written. One of its seven dimension claims does not
survive contact with the code - see M1 and the NFR table.

---

## 1 · Blockers

**None.** No P0, no P1.

---

## 2 · Major

### M1 · P2 · The honesty line and the audit row can both understate a whole-site export

*Inputs / state.* A **System Manager** (or Administrator) who also holds one Branch
User Permission - say on `Riverside Store` - opens Attendance → Whole team and presses
Download.

*What actually happens.*

- `attendance_correction.py:2607` returns `branches_limited_to = permitted_branches()`
  for every caller whose `standing == "yes"`.
- `hrms/hrms/alvoraa_hr_core/access.py:263-280` - `permitted_branches()` reads Branch
  User Permissions **with no role test at all** ("or None for everyone else" means
  "nobody set one", not "not an HR role").
- `access.py:320-331` - `permitted_employee_filters()` returns `ALL_EMPLOYEES` for
  Administrator and System Manager and **returns before it ever asks
  `permitted_branches()`**.
- `attendance_correction.py:2451-2453` - when `permitted_companies()` is non-empty the
  people scope **is** `permitted_employee_filters()`; and `access.py:249-250` makes
  `permitted_companies()` non-empty for every System Manager.

So the file correctly holds **every active employee in every company** - they are
entitled to it - while:

- the screen reads **"Your branches only (Riverside Store)"** (`portal.js`, `trDlLine`), and
- the durable audit row's scope reads **"1 branches"** instead of "N companies"
  (`attendance_export.py:106-107`).

*Why that is wrong.* The honesty line is this slice's central privacy promise and in
this case it states the opposite of the truth. Worse, the audit row is the only artefact
that can ever answer "how much did they take" - the whole reason PRIV-1 exists and the
reason the export refuses when the row cannot be written. A row that describes the
widest export the product makes as one branch is misleading evidence in exactly the
situation it was built for.

On the priority order this sits on rung 5 (reliability of a record), not rung 1: no
data reaches anyone who was not already entitled to it.

*Why no test caught it, and could not have.* `test_attendance_export.py:319` asserts
`branches_limited_to is None` for a line manager - who is `standing == "no"`, so the key
is `None` by construction and the assertion passes whatever the code does for a real
exporter. `:326` asserts `[STORE_1]` for store HR, which is the case that works. **No
test anywhere exercises a caller who holds a Branch permission and a role that ignores
it.** Grep of `branches_limited_to` over the app returns exactly these two assertions
plus the client fixtures. (proven)

*Smallest fix.* Derive the claim from the same thing that decides the scope instead of
asking a second, differently-scoped question. At `attendance_correction.py:2451-2453`
capture what the scope actually narrows by -
`limited_branches = (scope.get("branch") or [None, None])[1]` - and return that at
:2607, `None` otherwise. One variable, no new helper, and it is correct for store HR,
company HR, System Manager and Administrator alike. Add one test: a System Manager
holding a Branch User Permission gets `branches_limited_to is None` and an audit row
whose scope counts companies.

*Open question (must know, holds this at P2).* Does any System Manager or Administrator
on `dtc`, `grace` or `aahr` hold a Branch User Permission? **Not checked - I have no
tenant access.** If Surbhi can confirm the answer is none, this drops to **P4** with the
test added, because nothing today can reach the path. Ranked P2 meanwhile, and that
ranking is provisional.

---

## 3 · Minors

### m1 · P3 · Four server sentences drifted from spec §12, and none of the six has a Hindi row

*Proven by grep* - each of these returns **0** matches in `translations/hi.csv`:
"You cannot download the attendance list", "Choose Everything or one of the day types",
"The file was not made because", "The list changed while the file was being made",
"You have made 10 downloads", "The download could not start because".

Spec §12 says plainly: "Every string below is new, goes through `drT` (client) or `_()`
(server), and gets a `hi.csv` row", and its table lists these server sentences. Four of
them also ship with different words from the table (all four are *plainer* than the
spec's version - "Press Download again" rather than "Please try again" - so this is
undocumented improvement, not regression).

One of the six can never be translated whatever `hi.csv` says: `attendance_export.py:57-59`
puts `_( ... )` in the decorator's argument list, which Python evaluates **once at module
import**, before any request has a language. (proven by reading; this is how Python
evaluates call arguments.)

*Impact today is nil* - every portal user is `en` (ALV-462, "Hindi does nothing today").
*Fix:* either add the rows and move the limiter message behind a callable, or accept in
writing and amend §12 so the next reader is not misled. The central-login sentence, which
is the one whose words are Surbhi's, **does** match in all three places - server, client
and `hi.csv` - byte for byte. (proven)

### m2 · P3 · AC-48 is partial: a refusal that lands during a download leaves a Download button beside it

*Inputs / state.* HR presses Download; before the reply arrives they set From to 100 days
before To.

*What happens.* `trLoad` calls `trDlClear()`, which **returns early while
`trDl.state === "working"`** (`portal.js`, `trDlClear`). `team_days` throws its 92-day
refusal, `trLoad`'s catch paints that sentence into `#tr-body` and returns without
touching the slot. When the export reply lands, `trDlPaint()` rebuilds the slot from the
**stale** `trState.data`, so the screen shows "Please choose a period of three months or
less." and a "Download *old total* days" button at the same time.

*Why that is wrong.* AC-48 says in terms: no button "while the page is showing its own
refusal". Pressing it is safe - the server refuses the new dates and the Failed line
appears - so this is confusing, not dangerous. *Fix:* clear the slot unconditionally in
`trLoad`'s catch, or keep one boolean for "the last load failed" and draw nothing.

Note that the *success* variant of the same path is deliberate and correct: AC-54 wants
the in-flight download to finish on the filters it was pressed on, and the Done line to
name that file. Built that way. (proven by reading)

### m3 · P3 · The Failed line has no cross

Design §4.1 says "Red-edged line, **cross** and words" and the prototype's `msg()` draws
`✕` before the sentence. Built draws bold words with no icon (`portal.js`, `trDlMsg`,
the `failed` branch) while Done does carry its `✓`. Words are present, so colour is not
the only signal and AC-71's rule still holds - this is prototype parity, one character.

---

## 4 · Nits (collapsed)

- **n1.** Prototype English: "Branch is **where each person sits** today, not where they
  sat on the day." Built: "Branch is **each person's branch** today, not where they sat
  on the day." The `hi.csv` key matches the built string, so the Hindi still resolves.
  Pick one and make the prototype and the code agree.
- **n2.** `trDl.time` is written in four object literals (`portal.js` 18862, 19016, 19032,
  19036) and **read nowhere**. Dead field - delete all four. The same declaration at
  18862 omits `detail`, which the other three set.
- **n3.** The rate-limit refusal shows a "Try again" button that will refuse again until
  the window closes. It follows AC-53's rule correctly (the refusal is not a
  `PermissionError`; `exc_type` is `TooManyRequestsError`, proven in
  `field_app_errors._EXC_TYPE_FOR_STATUS`), and the prototype shows no button in that
  state. Correct per spec, odd in use. Worth one word to the designer, not a change.
- **n4.** A cell starting with a line feed then `=` becomes `" =1+1"`. I confirmed the
  cause in the image: `FORMULA_TRIGGER_CHARS = ("=", "+", "-", "@", "\t", "\r")` has no
  `\n`, and `_cell` guards before it replaces line breaks. I agree with the test
  engineer's **P4** and his reasoning: Excel, Sheets and LibreOffice parse a formula only
  when the text begins with one of those characters, and a leading space is text. **Not
  tested in Excel** - H3 covers it. Leave it, keep the note. A one-line reorder in
  `_cell` would close the class if anyone wants it, at the cost of changing stored
  leading whitespace.
- **n5.** `_may_review()` is now computed twice per team-page load for an HR caller
  (`attendance_correction.py:2402` and again inside `_export_standing`), and
  `permitted_branches()` twice for a branch-limited one (:2455 and :2607). Inside budget
  (the query test's measured delta is 1 against an allowance of 3), and the M1 fix
  removes the second of the two anyway.

---

## 5 · Acceptance criteria - where I differ from the two reports

I walked all 86. I agree with `04-test-report.md` §5 except on the rows below. Everything
not listed here I read as **met**, on the evidence those two documents give plus the two
suites I re-ran.

| AC | My finding | Evidence |
|---|---|---|
| AC-48 (no button in the wrong moments) | **partial**, not met | m2, traced in `trLoad` / `trDlClear` |
| AC-50 (honesty line) | **partial**: correct for every caller except the M1 shape, where one clause is false | M1 |
| AC-23 second sentence | **not built, and should not be** - see §6 | `_export_standing` returns "yes" only when `_may_review()` is true, and `team_days` takes the HR arm on the same `_may_review()` in the same request |
| AC-70 (strings) | **partial**, and worse than reported: the pin is missing *and* six server sentences have no Hindi row | m1, grep |
| AC-34 (scope in the row) | **partial**: the word is written, but its value is wrong for the M1 shape | M1 |
| AC-46, AC-71, AC-72 | **not checked** - no browser has been used by anybody | both reports say so |
| AC-73 (customer paragraph) | **not met**; unreviewable here - the document does not exist | owner: security engineer |
| AC-4 | **met in parts**, as reported. I would not spend a test on joining them: the button, the pager and the file all read the one server field `total`, and AC-3/AC-61 already refuse a short file | read |
| AC-26 | **met on a fresh install only.** Migrate onto a site that already has the DocType is still unrun. The engineer's correction to his own analysis (Frappe re-imports a DocType on `migration_hash` change, not on `modified`) is right, and makes G-R3 a check rather than a risk | engineer's reading, not re-run by me |
| AC-6, AC-9 to AC-16, AC-78 to AC-81 | **met**. Nine of those tests passed under me in the 39 | proven |
| AC-74 | **met**, and the four JS checks are real assertions on the rendered heading text | read the test |
| AC-77 | **met** - `git diff --stat 55ed5ed7..HEAD -- deploy .github Dockerfile` prints nothing | proven |

---

## 6 · Prototype parity - every difference, however small

The user agreed prototype v1 (`prototype-v1/index.html`, the 8 Dec republish). I compared
it string by string and column by column against the built screen.

**Matches exactly** (proven by reading both):

- The 16 column names, in order, beginning `Record ID`, `Employee number`. The prototype's
  `COLS`, the server's `HEADER` and the client's `TR_DL_HEADER` are character-identical,
  and AC-86's drift test pins the last two together.
- The "Late in / Left early" honesty sentence - including the clause the user asked for,
  that "Left early" is only marked on shifts set up to track it and elsewhere reads "No"
  for everyone. Verbatim in the prototype (`T.en.flags`), in `portal.js` and in `hi.csv`.
  **This is the sentence the question was about, and the shipped wording is the agreed
  wording.** (The spec's §13 and AC-50 still carry the earlier, shorter and now-wrong
  version - a stale document, not a code defect.)
- The central-login sentence, in server, client and `hi.csv`.
- The download button on a phone (Option A, agreed 8 Dec): `@media(max-width:768px)` gives
  the slot full width and the button `min-height:44px`. **Drawn as agreed; never seen in a
  browser.**
- Button, Working, Done, Nothing-to-download wording; the Indian thousands comma; the
  file-name shape including `1-person` and the `YYYY-MM-DD-HHMM` stamp.

**Differences:**

| # | Prototype | Built | Call |
|---|---|---|---|
| 1 | "Branch is where each person sits today..." | "Branch is each person's branch today..." | n1 - needs a word from the user |
| 2 | Failed line begins `✕` | no icon | m3 |
| 3 | Too-many state: no button, amber info box | red alert line with the server's sentence and Try again | Accepted at the spec gate (Q-3, AC-55). The **prototype was not updated** to show it, so a reader comparing them today will think the build drifted |
| 4 | Group heading always "N days", even grouped by date | "N people on this page" when grouped by date | Built is right (it keeps the existing page's own wording) |

Nothing else differs. No screen, control, column or state was added that the prototype
does not carry.

---

## 7 · NFR verification - seven dimensions, impact analysis's claim beside mine

| Budget (`nfr-budget.md`) | Measured or reasoned | Pass? |
|---|---|---|
| Audit export **< 30 s** | 2,116 rows in 0.2-0.3 s in-process (tester, not re-run by me). DTC's 93-day worst case is estimated at 34,000-46,000 rows and **has never been run** | pass at the size tested; **unproven at DTC size** (G-R7) |
| Queries per request: the count must not grow with headcount | The new helper adds a fixed 1 query to the team page (test allowance 3, recorded delta 1). The export is one `team_days` page-read, which already read the whole window before this slice | pass |
| A scope stays in the database | `permitted_employee_filters()` is passed as filters; no list of ids is read into Python and shipped back | pass (proven) |
| Anything > 2 s is a background job | **Deliberately broken, with a number and the user's agreement**: synchronous, bounded by 92 days and 10 calls per 10 minutes, with the Working state and the 15 s client wait handled. At DTC size this may be a 5-27 s synchronous request | **accepted exception**, recorded in N-2/N-7. Worth re-reading after G-R7 |
| Report / dashboard ≤ 3 s or a visible progress state | Working state drawn before the call, `aria-busy`, polite live region | pass (DOM-proven, not browser-proven) |
| Memory in one request | ~5.2 KB/row (DevOps' figure, **not re-measured by anyone**). At 46,000 rows that is ~240 MB plus the CSV string plus the JSON reply, in one request, with no container memory limit | **not checked. This is the one number I would want before a DTC release** |
| Personal data in logs / errors | `frappe.log_error` is given the exception's **type name only**, twice (`attendance_export.py`, `_record` and `_write_audit_first`) | pass (proven by reading) |
| WCAG 2.2 AA | real `<button>`, `aria-busy`, live regions, `role="alert"`, 44 px targets, nothing under 12 px, reduced-motion rule on the spinner | pass **in the DOM only**; 200% zoom and contrast not checked |

**The seven dimensions, before vs after:**

| Dimension | Impact analysis claimed | My finding on the code |
|---|---|---|
| Performance | neutral for the screen; one bounded heavy call | **Agree.** One extra query on the team page, measured. Correction: a branch-limited HR caller now pays `permitted_branches()` twice per load |
| Security | degrades (a new way to take data out), controlled | **Agree.** Three gates, POST only, limiter, audit-first, one source of rows, formula guard, nothing on disk. Independent security review runs beside this one |
| Reliability | neutral; the audit write is a deliberate single point of failure | **Agree.** If the row cannot be written there is no file, and the sentence says so. No retry, no job, no half-write |
| Scalability | neutral now, a watch item later | **Agree, with the memory number still unmeasured at DTC size** |
| Maintainability | slightly degrades, pinned | **Agree.** 16 names in two places, 5 flag words in two; both drift-tested (AC-44, AC-86, green under me) |
| Data integrity | **neutral, with one named hole** ("Left early") | **Disagree - there is a second hole.** M1 makes `branches_limited_to` and the audit row's `scope` wrong for one caller shape. This is the dimension where the analysis and the code part company |
| Compliance / privacy | degrades (a copy leaves our controls), improves the record, one leak closed | **Agree on all three**, including the two real privacy wins: the audit row's `company` left empty on purpose (found by the engineer's own test, break-tested B6) and the payroll number no longer sent to every line manager (D-4). **Except** that M1 makes the record's scope field unreliable for that one shape |

---

## 8 · Compliance verification - obligation → mechanism → test → status

From the spec's own §14. I did not write that analysis and I am not re-deriving it.

| Obligation | Mechanism in this diff | Test that proves it | Status |
|---|---|---|---|
| Purpose limitation / minimum necessary (DPDP, not yet enforceable) | 16 named columns written one by one; no iteration over the row dict; pay, leave reason, GPS, photo and designation excluded | AC-36 (`ast`), AC-37 (marker strings absent from a non-empty file). Both break-tested (B2) | **discharged** |
| Row-level scoping on every path | `team_days` is the only reader; three gates before it; branch and company fences unchanged | AC-9 to AC-16, AC-78 to AC-81; V10 and V12g watched them fail. Nine ran green under me | **discharged** |
| Counsel's rule: log every export. Surbhi 19 Nov: row first, refuse if it cannot be written | `_write_audit_first` inserts **and commits** before `_csv` is called; a failed insert throws a plain sentence and returns nothing | AC-27 (read back after `frappe.db.rollback()`), AC-28 (call-order spy). Break-tested V12a, V12b, V12j | **discharged** |
| The record names no employee | `employee`, `checkin`, `document_type`, `employee_name` left empty; `company` forced to `""`; a named person is the token `person=yes`; the file name carries `1-person` | AC-30, AC-42, PRIV-2/PRIV-4. B6 proved the `company` default leak | **discharged** |
| CERT-In: a durable record, not a 2 MB rotating file | `Alvoraa Photo Access Log` row, not `security_logger` | AC-27, AC-33 (no scheduled job deletes these rows) | **discharged** |
| The record must say how much was taken (OPS-16, "who took what") | `reference_name` carries rows, read time, filters in words and a scope | AC-34 | **partial - M1.** The scope value is wrong for a System Manager holding a Branch permission |
| PRIV-3: the screen's promise matches the shipped control | the durable row is what shipped, so "downloads are logged" is true | **no test** (the AC-70 pin) | **discharged by mechanism, unpinned by test.** See §9 - I recommend retiring the pin rather than writing it |
| PRIV-5: retention of the audit row | no purge job, by decision | AC-33, plus the tester's grep of non-test code | **discharged as the default**; the *decision* (Q-4/G-R8) and counsel's view are still open, and they are not build gates |
| PRIV-6 / AC-73: what the customer is told | **nothing in this diff** | none | **not discharged.** The document does not exist. This axis is **unreviewable** here; owner is the security engineer, and it blocks release to a customer, not the build |
| Automated decisions about people | none - no model, no inference, no ranking, no totals | §14.4, AC-37 | **not engaged** |
| EU AI Act | no AI anywhere in the diff (proven: no model call, no prompt, no LLM import) | - | **not engaged** |

No prohibition in this slice rests on an instruction. Every control I checked is
structural: a role test, a scope filter, a gate that runs before the read, a committed row
before the bytes.

---

## 9 · What to delete

1. **`trDl.time`** - four writes, no reads (`portal.js` 18862, 19016, 19032, 19036). Delete.
2. **AC-23's second sentence - delete it from the spec; do not build it.** "The endpoint
   also refuses when the reply's `everybody` is false" would be unreachable code:
   `_export_standing` returns `"yes"` only when `_may_review()` is true, and `team_days`
   chooses the HR arm from that same `_may_review()` in the same request. The test
   engineer ranked the gap P3; I think the right action is to subtract the requirement,
   not to add a check that can never fire. (proven by reading both functions)
3. **AC-70's pin - delete that too.** A test that pins the English and Hindi strings of
   "downloads are logged" cannot detect the one thing it claims to guard, which is the
   mechanism changing. The mechanism is already proved by AC-27 and AC-28, which I re-ran.
   Writing it would buy confidence rather than evidence - the exact failure shape this
   repo has paid for twice. Keep m1 (the missing Hindi rows) as the real string gap.
4. **Keep the `standing == "central"` branch.** The test engineer is right that removing
   it still refuses the caller - the generic line catches them, with the wrong words. But
   those words are the requirement: AC-82 says they are Surbhi's and must not change, and
   the branch is also what writes the distinct audit outcome `refused: not company-limited`
   (AC-29). It earns its keep. No change.
5. **Nothing else in the diff is deletable.** I looked for the usual shapes and found
   none: no new DocType, no new field, no hook, no patch, no scheduled job, no cache, no
   feature flag, no compatibility shim, no abstraction layer, no dependency, no settings
   page, no hardcoded organisation config. Rung 4 (new code) with every cheaper rung named
   and refused in `00-impact-analysis.md` §4.1, including the two genuinely plausible ones
   - Desk's own Export and Frappe's `build_csv_response` - each refused with a named
   consequence rather than a preference. The one deliberate reuse (`escape_formula_injection`
   instead of the repo's `_csv_cell`) avoids dragging a 3,600-line module and `alvoraa_goals`
   into this import graph. That is the ladder applied properly.

**My own subtract pass.** I cut two findings I could not trace to a failure: a suspected
`only` bypass (no - `only` is checked against `FLAG_WORDS` before it reaches `team_days`)
and a suspected doubled byte-order mark (no - the server prepends it once outside the
writer, and a `Blob` built from a JS string adds none). I also cut a paragraph of advice
about moving the export to a background job: the slice has a number, a cap and a rate
limit, and the user agreed the synchronous route; re-opening it here would be me preferring
a bigger build.

---

## 10 · What was done well

- **The audit row is written and committed before a single byte of the file is built, and
  the export refuses if it cannot be.** That is the control, not the row, and the
  call-order test plus two break-tests say so. This is the right shape and it was built
  the right way round.
- **`company` forced to `""` on the audit row rather than left out.** The engineer's own
  test found that Frappe fills a missing Link from the caller's default Company, which
  would have let one company's HR Manager list who exported what. Found, fixed, pinned,
  and the comment explains it for the next reader.
- **The payroll number and company are added to `team_days`' reply only for callers who
  may export** (D-4). The cheap version would have handed every line manager their
  reports' payroll numbers in a network reply. Catching that in the impact analysis, as a
  correction to the spec's own claim, is exactly what that step is for.
- **One helper, three values, asked by both the button and the gate.** `_export_standing`
  returning `"yes" / "central" / "no"` instead of two booleans is the smaller thing that
  does the whole job, and it makes AC-24/AC-81 ("the flag and the gate cannot differ")
  provable rather than hopeful.
- **The reply check on the client.** Ten malformed replies each produce the Failed state
  and save nothing, and the break-test that mattered is the one where deleting the BOM
  check left the suite **green** - so a reply shape was added until deleting it went red.
  That is how a test earns the right to be believed.
- **Two drift tests instead of a shared constants file.** The 16 names and the 5 flag words
  live in two places each, and a test fails if they diverge. Cheaper than the abstraction,
  and it fails loudly.
- **The test engineer's every-filter proof.** Ten filter states times two sort orders,
  each count derived from the seeding arithmetic rather than from the code under test, with
  four break-tests (V3-V6) showing each filter being dropped turns a specific number wrong.
  That is what AC-2 actually needed.

---

## 11 · Confidence, and what I could not verify

**Proven by me on this HEAD:** the whole DOM suite (51 run, 0 failed) and
`test_attendance_export` (39 OK); that the container runs this worktree's bytes; the
incoming six commits and that they touch nothing this slice touches; Frappe's formula
trigger set; that six server sentences have no Hindi row; the M1 code path end to end,
file and line, in four files; that no test asserts `branches_limited_to` for a System
Manager.

**Taken on the two reports, not re-derived:** the 2,116-row timing in seconds, and the
14 + 29 break-test results - I watched none of them fail. The tests that carry the 10
filter states, the scope edges, the writer bytes, the per-user rate limit and "nothing on
disk or in Redis" all ran green under me (19 of 19), so they pass; whether each would fail
for the right reason rests on the test engineer's break-test table.

**Could not check, and what I would have needed:**

- **A browser and Excel.** The phone layout, 200 % zoom, contrast, the Hindi wording and
  what Excel does with the file are all untested controls (H1-H4). This slice's one new
  user-visible control has never been looked at by a human.
- **DTC, grace and aahr data** for G-R1, G-R2, G-R9, G-R10, the
  `enable_early_exit_marking` question, and the M1 exploitability question. I would need
  tenant admin access.
- **A DTC-sized export**, for the 30 s budget and the memory figure (G-R7). Nobody has run
  more than 2,116 rows.
- **The nine failing test modules.** I did not re-run any of them. Six are proved
  identical on the base. For `test_joiner_079` and `test_joiner_098b` the base check was
  never done, and I believe neither is ours, on this reasoning rather than on a run: every
  error is the single sentence "Choose the company this joiner is joining...", which comes
  from `alvoraa_joiner_submission.py:110` (proven by grep); this diff touches no joiner
  file, and the only file it shares with the joiner path is
  `alvoraa_photo_access_log.json`, where the change is one appended Select option and two
  description sentences - nothing that can make a joiner submission demand a company.
  **Inferred, not proven.** `test_home_076`'s second batch is likewise not base-checked.
  All nine belong in their own tickets; they will turn CI red and they are not this
  slice's to fix.

**Scope words I am flagging as findings, per my own rule:** the engineer's note "All 19
`drT` strings in the block have a row (checked by script)" is true of the **client**
strings and reads as if it covered every new string. It does not - see m1. And
`03-implementation-notes.md` §4 still records AC-74 as "**not built**" while commit
`2ae7bcec` builds it; the notes were not updated after that commit, though §7 does mention
it. Small, but the notes are what a release reads.

## 12 · Open questions, sorted

**Must know (holds the P2 ranking):**

1. Does any System Manager or Administrator on a live tenant hold a Branch User
   Permission? My reading is that if the answer is none, M1 is unreachable today and drops
   to P4 with a test. If any do, the screen is telling them something false about a
   site-wide file and the audit row understates it. Ranked **P2** meanwhile; provisional.
   *Owner:* Surbhi, or whoever holds tenant admin.

**Should know:**

2. Are the four reworded server sentences (m1) accepted? They are plainer than spec §12
   and I would keep them - but the spec should be amended so the next reader is not
   misled. *Owner:* `hrms-business-analyst`.
3. Do we add the Hindi rows for the server sentences, or record that server refusals stay
   English? *Owner:* Surbhi.
4. Prototype wording n1: "where each person sits" or "each person's branch"? *Owner:*
   Surbhi, with the designer.

**Nice to know:**

5. Should AC-23's second sentence and AC-70's pin be struck from the spec (§9, items 2 and
   3)? *Owner:* `hrms-business-analyst`.

---
---

# Re-review, 9 Dec 2026 — after the fix round

```
slice:      101-attendance-report-export (renumbered from 100 today;
            100 on dev is 100-employee-documents-and-visibility, unrelated)
artifact:   05-review, part 2 (appended; part 1 above is unchanged)
author:     hrms-technofunctional-reviewer (step 5 of /slice-build)
risk tier:  1
reviewed:   worktree /Users/mac/hr-app/.claude/worktrees/attendance-export
            branch slice/attendance-export, HEAD fa3b93cd, base origin/dev 55ed5ed7
            diff read: bd2ef831..fa3b93cd, in full, plus the files around every hunk
ran:        container attx-bench, site test_site. The container mounts THIS worktree -
            md5 matched on four files (attendance_correction.py a6b54a51,
            attendance_export.py 36876234, test_attendance_export.py 3dcad257,
            portal.js 0ed2c7c7).
not run:    hrlocal-bench, ppj.localhost, dev, production. No browser, no Excel.
            No push, no PR, no docker cp, no migrate, no build, no clear-cache.
            I edited no file in the repository. One probe copy of a test file was
            made and run in the scratchpad only.
```

## Verdict: SHIP

The one Major is fixed, and the fix is right for every caller shape I could
enumerate, not only the broken one. All three Minors are fixed. The agreed AC-55
change is built and matches prototype v3. Nothing in the fix round broke anything I
could find: the two Python suites, the whole DOM suite, the slice's own JS file and
both static checks are green **under me, on this HEAD**.

What is left is four pieces of document drift (P3/P4, the worst of them the spec row
that caused M1 in the first place), two P4 observations, and the release-gate items
that were already open before this round and are nobody's fix: no browser has opened
this screen, no Excel has opened the file, no Hindi reader has read the Hindi, and
nothing larger than 2,116 rows has ever been exported.

**`SHIP` means ready to present for deploy approval. It is not permission to deploy,**
and it is conditional on the rebase below.

### Before any push — named, because it is not done

The branch is still built on `55ed5ed7`. `origin/dev` is now **`ed7d81c4`**, eleven
commits ahead (five of them new since my first review). What came in, read by me:

| Commits | What they touch |
|---|---|
| `ed7d81c4`, `aa999b48`, `632ec8d4`, `15ad7fe1`, `16acc7ed` (ALV-574) | loan decline + wording, `portal.js` lines 15067-15100 and `panels.css` radius token, `employee_advance_loans.js`, 095 tests and docs, one CI test-isolation fix |
| `d507f336`, `41b9d69b`, `ffb30a59`, `1cd31d60`, `6549868c`, `9528371b` (ALV-610 / ALV-601) | `goals_api.py`, `performance_api.py`, `hr_api.py`, `portal.js` line 23798 (one colour token), new tests |

**Nothing overlaps this slice behaviourally.** The only shared file is `portal.js`, and
the incoming hunks (15067-15100, 23798) are far from this slice's block (18697-19050).
`git merge-tree` reports **0 conflicts** (proven). The rebase is still owed.

## 1 · Every finding from part 1, and what happened to it

| # | Part-1 finding | Status | Evidence |
|---|---|---|---|
| **M1** (P2) | honesty line and audit row understate a whole-site export | **Fixed** | `attendance_correction.py:2405, 2456-2462, 2614`. Section 2 below traces all six caller shapes |
| **m1** (P3) | six server sentences have no Hindi row; four drifted from spec §12 | **Partly fixed** | Rows: all seven of the module's `_()` sentences now have an **exact** `hi.csv` row (proven by a script that parsed every `_("...")` in `attendance_export.py` and matched it against the CSV keys: 7 OK, 0 missing). Spec §12's message table is **still not amended** - see D-1 |
| **m2** (P3) | a refusal that lands during a download leaves a Download button beside it | **Fixed** | Proven three ways: code read, the new JS check, and my own probe run |
| **m3** (P3) | Failed line has no cross | **Fixed** | `portal.js:18962` now `'<b>✕ '`. My probe read the rendered alert and the regex `/^\s*✕/` passes in the AC-53 loop |
| **n1** (P4) | prototype vs built branch wording | **Closed by decision** (Q-17). Prototype v3 line 139 and `portal.js:18935` now carry the same sentence, character for character (proven by reading both) |
| **n2** (P4) | `trDl.time` written, never read | **Fixed** | `grep trDl.time` over `portal.js` returns nothing |
| **n3** (P4) | "Try again" after the rate limit refuses again | **Changed by decision** (AC-55, Surbhi 9 Dec). Built, and matches v3. One half of it remains - see O-1 |
| **n4** (P4) | a cell starting with a line feed then `=` | **Left, as instructed.** Unchanged |
| **n5** (P4) | `permitted_branches()` and `_may_review()` each computed twice | **Half fixed.** `permitted_branches` is now called **once** in `team_days` (grep: only line 2456). `_may_review()` is still computed twice (line 2403 and again inside `_export_standing`). Inside budget; no action |
| §9 item 2 | delete AC-23's second sentence | Retired by Surbhi. Not built. Correct |
| §9 item 3 | delete AC-70's pin | Retired by Surbhi (spec line 663). Not written. Correct |
| §9 item 4 | keep the `standing == "central"` branch | Kept. Correct |

## 2 · The M1 fix, checked hardest — all six caller shapes

The fix replaces a second, differently-scoped question with the thing that actually
narrowed the read:

```python
limited_branches = (scope.get("branch") or [None, None])[1]
```

**The shape assumption holds, and I enumerated the writers rather than assuming.**
`scope["branch"]` has exactly **two** writers, and both write `["in", <list>]`:
`access.py:331` inside `permitted_employee_filters`, and
`attendance_correction.py:2458`. There is no third. (proven by reading
`hrms/hrms/alvoraa_hr_core/access.py:262-331` and grep over `attendance_correction.py`.)
The caller's **own** Branch filter cannot pollute it: a chosen branch goes into
`who_filters`, a different dict, at line 2483 (proven).

| Caller | `permitted_employee_filters` returns | `branches_limited_to` now | Right? |
|---|---|---|---|
| store HR (HR User + Branch permission) | `{"company": [...], "branch": ["in", [S1]]}` | `["ALV100 Store One"]` | **Yes.** Unchanged, and still asserted at `test_attendance_export.py:326`, green under me |
| company HR (HR Manager + Company permission) | `{"company": [...]}` - no branch key | `None` | **Yes** (proven by reading; no test of its own - see D-4) |
| System Manager, no Branch permission | `ALL_EMPLOYEES` - no branch key | `None` | **Yes** |
| **System Manager + a Branch permission** | `ALL_EMPLOYEES` - the permission is never asked | `None` | **Yes. This was M1.** New test, and the engineer's break-test (`['ALV100 Store One'] is not None`) is exactly what the old line would produce: `permitted_branches()` applies no role test (`access.py:263-280`) and `standing` is `"yes"` for a System Manager |
| Administrator | same as System Manager | `None` | **Yes** |
| central HR (no company) | n/a - the else arm runs | `None`, forced by `if standing == "yes"`, and the export is refused first | **Yes** |

**The new test can fail, and its control is real.** `assertIsNone(view["branches_limited_to"])`
is the assertion that goes red under the old code; `assertTrue({in_theirs, no_branch} <= ids(out))`
proves the file really was the whole site, so the test is not passing because nothing
happened. The audit assertion
(`assertNotIn("branches", ...reference_name.split("scope=")[-1])`) would read `"1 branches"`
under the old code and `"N companies"` now. The `User Permission` is created, committed
and deleted in a `finally` with its own commit, so it cannot leak into another test.
(assertions proven by reading; the break-test itself I did not run - I do not edit source
files - so that one line rests on the engineer's report plus my reading of what the old
code returns.)

**One side-effect the fix introduces, which nobody has written down (O-2 below).** In the
one-person path (`if employee:`, line 2419) `limited_branches` is never assigned, so it
stays `None`. Before the fix, a store HR person who picked one person in the Person box
saw "Your branches only (Store One)" in the honesty line and got `scope=1 branches` in
the audit row; now they see neither, and the audit row reads `scope=1 companies`. Both
new values are **true** - the file is one person, and that person is inside their branch
(`_subject` → `_refuse_outside_scope`, line 442, proven) - so nothing is overstated and
no data moves. It is a small loss of a reassurance in a path nobody specified. **P4.**

## 3 · The m2 fix — proven, and it cannot hide a button that should be there

`trState.loadFailed` is set `false` at the top of every `trLoad` (line 18700) and `true`
only in its catch (18719). `trState.data` has exactly one writer (18702), in the same
function, so the flag and the data can never disagree. `trDlSlot` returns `""` while it
is set (18897), **placed after the `working` branch**, so an in-flight download still
draws its own disabled "Preparing…" control - which is right.

**Both halves of the fix earn their keep; I checked whether either was redundant and it
is not.** The explicit `dlSlot.innerHTML = ""` at 18720-18721 is needed because
`trDlClear()` returns early while a download is working (18982), and `trBar()` - the only
thing called after it in the catch - writes `#tr-bar` only; the slot lives in `trChips`
(18848), which the failure path does not call. (proven by reading `trBar`'s body to its
`bar.innerHTML = html`.)

The JS check added for it is a real behavioural check: it holds the export promise open,
fires the page refusal, then resolves the export, and asserts the refusal text is on
screen **and** `#tr-dl-slot button` is absent. It would go red if either half of the fix
were removed.

## 4 · What I ran myself

| Check | Result | Label |
|---|---|---|
| `bench --site test_site run-tests --module alvoraa_portal.tests.test_attendance_export` | **Ran 13 OK** then **Ran 40 OK** - 53 tests, 0 failed | proven, run by me |
| same, `...test_attendance_export_verify` | **Ran 5 OK** then **Ran 14 OK** - 19 tests, 0 failed | proven, run by me |
| `node scripts/run_dom_tests.js` | **DOM tests: 51 run, 0 not run, 0 failed** | proven, run by me |
| `node alvoraa_portal/tests/portal_attendance_export_test.js <page>` | **60 passed, 0 failed** (56 before this round; +4 is exactly the m2 check and AC-55's three) | proven, run by me |
| `python3 scripts/check_app_integrity.py` | **app integrity: 1178 checks - OK, all consistent** | proven, run by me |
| `python3 scripts/check_api_paths.py --max 0` | **resolved 280, UNRESOLVED 0 - OK** | proven, run by me |
| every `_()` sentence in `attendance_export.py` matched against `hi.csv` keys | **7 OK, 0 missing**, exact string match | proven, run by me |
| `git merge-tree` against `origin/dev` `ed7d81c4` | 0 conflicts; incoming `portal.js` hunks read | proven, run by me |
| the slot immediately after the rate-limit refusal | probe run (scratchpad copy of the test file): `{"slotHTML":"Download 1,243 days","slotHasButton":true,"alertButtons":0}` | proven, run by me |
| the engineer's break-tests (M1, m2, AC-55) | I watched none of them fail | **not checked** - taken from `03-implementation-notes.md` §10b, with my own reading of the old code agreeing |
| browser, phone, 200% zoom, contrast, Excel, Hindi wording | **nobody has used a browser or Excel** | not checked - still owed (H1-H4, G-R4, G-R11) |
| DTC / dev / production data, a DTC-sized export, memory | no access | not checked (G-R1, G-R2, G-R7, G-R9, G-R10) |

Every figure the engineer reported matched what I measured, with one understatement: the
verify module is 19 tests (5 + 14), not 14.

## 5 · New findings from this round

### D-1 · P3 · The spec row that caused M1 still says the old thing

`02-functional-spec.md:154` still reads: *"`branches_limited_to` | `permitted_branches()`
(a sorted list, or `None`)"*. That row is now **wrong about the code**, and it is the
same sentence the build followed into M1. The next reader - or the next slice that adds a
caller shape - will follow it again. **Fix:** one row, to say "the branch list the
people-scope actually applied (`scope["branch"][1]`), or `None`", and a line saying why
asking `permitted_branches()` again is wrong. *Owner:* `hrms-business-analyst`.

### D-2 · P3 · Spec §12's message table still carries four sentences the product does not say

The table at `02-functional-spec.md:450-453` lists "You are not allowed to download this
report.", "This download could not be recorded, so it was not made. Please try again…",
"The list changed while the file was being made. Please try again." and "Choose one of the
filters on the page and try again." The shipped words are different (and plainer) in all
four, and it is the **shipped** words that now have `hi.csv` rows. The §12 localisation
paragraph was updated for the six-row gap; the table was not. A translator or a QA reader
working from this table will test four strings that do not exist. *Owner:*
`hrms-business-analyst`.

### D-3 · P4 · A claim in shipped source that is not true

`attendance_export.py:57` says: *"`_limited` takes a plain string; held_team, hr_api and
field_app_join do the same."* **`field_app_join.py` passes no `message=` to any of its
eight `@_limited` decorators** (proven: `grep "message=" field_app_join.py` returns three
hits, none of them a limiter argument; `grep -A2 "@_limited"` returns no `message`). The
true set is `held_team.py` (twice) and `hr_api.py:3075` - three call sites, not five. The
same sentence is repeated in `03-implementation-notes.md:159`. Delete the file name from
both. *Owner:* `hrms-fullstack-engineer`.

### D-4 · P4 · Smaller drift, listed once

- `04-test-report.md:31` says "Ran 13 OK and Ran 39 OK". It is 13 + 40 = 53. The total of 53 is right in both files; only the second batch figure differs, and 40 is the number I saw.
  **53** now (proven by my run). One number.
- `03-implementation-notes.md:84` still marks AC-70 "partly" because the wording pin is
  not written. Surbhi **retired** that pin (spec line 663). Stale row.
- `01b-ux-design.md:217` still calls prototype **v2** "the agreed picture"; line 221 makes
  **v3** current. One word, so a reader does not compare against v2.
- **G-R11** (confirm the six `hi.csv` rows) lives in the spec at line 555 but not in
  `07-devops-inputs.md`, which was written at `bd2ef831`. I have discharged the check
  itself (section 4); the gate list a release reads should carry it.
- No test asserts `branches_limited_to is None` for a **company HR** caller. It is right
  by reading, and the store-HR and System-Manager cases are both pinned, so I would not
  spend a test on it. Noted, not recommended.

### O-1 · P4 · AC-55 removes one of two buttons that do the same refused thing

*Inputs / state.* HR makes an 11th download inside ten minutes. The server refuses.

*What actually happens* (proven by my probe run, not inferred): the red alert carries the
server's sentence with a cross and **no** Try again button - the fix works - while
`#tr-dl-slot` still holds an **enabled** "Download 1,243 days" button directly above it.
Pressing it calls the same endpoint and gets the same refusal.

*Why I am not calling it a defect.* **Prototype v3 draws it exactly this way**: its
`dlSlot()` has no `rate` case, so the ordinary button is drawn in that state too (proven
by reading `prototype-v3/index.html:196-204`). The build matches the agreed drawing, and
AC-55's oracle is written about the Try again control only. But the reason Surbhi gave -
*"pressing it would be refused again… it offers an action that cannot work"* - applies to
the slot button word for word. **One question for her and the designer**, not a change:
should the slot button also go, or read as unavailable, for the rest of the window? If
the answer is "leave it", that is a complete answer and nothing needs doing.

### O-2 · P4 · One-person exports no longer carry the branch clause

Traced in section 2. Both the screen sentence and the audit word are **true** in that
path; the loss is a reassurance, in a case the spec never described. Record it or close
it; do not build for it.

## 6 · The call you asked me to judge — the untranslatable rate-limit sentence

**Leaving it is the right call. I would not spend a ticket on it either.**

The reasoning that matters is the one the engineer gave: `_()` inside the `@_limited(...)`
argument list is evaluated once at import, when there is no request and no language, so
the Hindi row can never be reached (proven by reading - this is how Python evaluates call
arguments, and `field_app_limits.py:88-90` passes the already-evaluated string straight to
`refuse`).

**Two corrections to the justification, neither of which changes the answer.**

1. The blast radius is smaller than stated - three call sites, not five (D-3).
2. The fix is smaller than "changing a shared decorator" sounds. `message` → `_(message)`
   at `field_app_limits.py:89` would do it, and it is behaviour-preserving for every
   existing caller: `_()` on a string with no row returns the string unchanged, and every
   portal user is `en` today (ALV-462). (proven by reading; not tried.)

So the honest statement is "a one-token change in a shared helper, worth nothing today",
not "a risky change". **And "worth nothing today" is the deciding fact**: all 585 users
are `en`, and Hindi is undecided (ALV-462). A ticket of its own would be a ticket nobody
can close, because nobody can say what the right Hindi is until a Hindi reader exists. The
right home for the one token is **ALV-462**, the ticket that already owns "Hindi does
nothing today" - as a note, so whoever switches Hindi on finds every limiter message at
once instead of this one. The comment in the source is the correct amount of
documentation. The `hi.csv` row is harmless and becomes live the day that token changes;
keep it.

What I would **not** accept is the comment as written - see D-3. A false file name in a
comment is how the next engineer concludes the pattern is wider than it is and leaves
something else alone.

## 7 · Prototype parity against v3 — checked again

| Thing | v3 | Built | Call |
|---|---|---|---|
| Failed line | `✕ ` + sentence + advice + Try again | same (18962) | **match** (m3 fixed) |
| Too-many line | `✕ ` + the server's whole sentence, **no** button, no wait time | same (`words` = `failure.message`, `detail` = `""`, `retry` false) | **match** (AC-55 as amended) |
| Too-many: the slot | ordinary Download button still drawn | same | **match** - see O-1 |
| Branch sentence | "Branch is each person's branch today, not where they sat on the day." | identical (18935) | **match** (n1 closed, Q-17) |
| Date-grouped heading | "N people" | same | **match** |
| Done, Working, Nothing-to-download, 16 columns, file name, phone button | as part 1 | unchanged in this round | **match** |

**No difference left between v3 and the build that I can find by reading.** Nothing has
been seen in a browser by anybody, so this is DOM-and-source parity, not visual parity.

## 8 · The seven dimensions, re-checked on the fix diff

Only two rows move; the rest are as part 1 §7.

| Dimension | Part-1 finding | After the fix round |
|---|---|---|
| **Data integrity** | **Disagreed** with the impact analysis - M1 made `branches_limited_to` and the audit `scope` wrong for one caller shape | **Now agree with the analysis.** The value is derived from the same dict that narrowed the read, so the claim and the scope cannot drift apart again. The remaining hole ("Left early") is the named one |
| Performance | one extra query; `permitted_branches()` paid twice by a branch-limited caller | **Improved.** The duplicate call is gone (grep: one call site). `_may_review()` is still twice; inside budget |
| Security, Reliability, Scalability, Maintainability, Compliance/privacy | as part 1 | **Unchanged by this diff.** No new query, endpoint, field, doctype, hook or dependency. The audit-first order, the one source of rows and the three gates are untouched (proven by reading the whole diff) |

**Compliance.** The one row that was **partial** in part 1 §8 - *"the record must say how
much was taken"* (OPS-16, AC-34) - is now **discharged**: the mechanism is
`attendance_correction.py:2461` feeding `attendance_export.py:108-111`, and the test is
`test_a_branch_permission_under_a_role_that_ignores_it_is_not_reported_M1` plus the
existing store-HR assertion. **AC-73 / PRIV-6**, which I marked "not discharged,
unreviewable here", is **closed by `06-security-review.md`** - the security engineer wrote
the paragraph today. I have not read its wording and it is not my axis; `06` itself asks
for an independent reader, and I agree that is still owed.

## 9 · What to delete

**Nothing in the fix diff.** I looked for the usual shapes and checked the two candidates
properly rather than by eye:

- `trState.loadFailed` plus the explicit slot clear - I tried to delete the clear and
  found it load-bearing (section 3). Both stay.
- `limited_branches` - one local, one assignment, and it **removed** a function call.
  Net smaller than what it replaced.
- The six `hi.csv` rows - five are live; the sixth is dead until one token changes
  elsewhere. One row, zero cost, keep it (section 6).

Three things to delete **outside** the code: the wrong file name in the comment and the
notes (D-3), the four phantom sentences in spec §12 (D-2), and the stale §6.2 row (D-1).

**My subtract pass on this re-review.** I cut three things I could not turn into a failure
scenario: a worry that `(scope.get("branch") or [None, None])[1]` would break on a
different operator shape (there is no other writer - I enumerated both); a worry that the
honesty line is redrawn with the *new* dates after a refusal while a *stale* file is
named - true, but it behaves exactly as it did before this diff, so it is not this round's
and it is not worth a line in a release decision; and a paragraph recommending a test for
the company-HR `None` case, which would pin what two neighbouring tests already pin. I
also cut a longer version of section 6 that argued for a ticket, after I checked who could
close it and found the answer was nobody.

## 10 · What was done well

- **The M1 fix was made at the source of the claim, not at the symptom.** The honest value
  is now read out of the same dict that narrowed the database read, so the sentence on
  screen and the scope in the audit row cannot drift from the query again. The cheap fix -
  a role test bolted onto `permitted_branches()` - would have left two definitions to keep
  in step. This one deletes a call instead of adding one.
- **The comment above the fix says what goes wrong and for whom**, in one sentence, naming
  the caller shape. In six months that is the difference between someone trusting the line
  and someone re-introducing M1.
- **The m2 fix uses one boolean set in the one function that owns the data**, next to the
  single writer of `trState.data`, instead of trying to reason about paint order. That is
  why I could prove it in three reads rather than guess at it.
- **The AC-55 change refused the obvious extra.** A countdown is what everybody builds
  here; the server sends no remaining wait, so the number would have been invented. It was
  not built, and the reason is written down.
- **The untranslatable sentence was left alone and said out loud**, with a comment in the
  source. Stopping at the edge of a shared helper, and reporting it, is the right instinct
  even though the justification needs one correction.
- **The new test carries its own control.** "The file really is the whole site" is asserted
  beside the thing under test, so the test cannot pass because nothing happened. That is
  the shape this repository has paid twice to learn.

## 11 · Confidence

**Proven by me on `fa3b93cd`:** the four md5s tying the container to this worktree; 53 +
19 Python tests green; 51 DOM tests run with none skipped; 60 JS checks green; 1178
integrity checks and 280 API paths; that all seven server sentences have exact `hi.csv`
rows; that `field_app_join.py` passes no limiter message; that the slot keeps an enabled
Download button after the rate-limit refusal; that `origin/dev` has moved to `ed7d81c4`
and rebases clean; the M1 code path through all six caller shapes, and that
`scope["branch"]` has exactly two writers.

**Inferred, with the basis named:** that the engineer's three break-tests failed for the
reasons reported - I did not run them, because I do not edit source files; my reading of
the old code says each would fail exactly as described.

**Not checked, and what I would need:** a browser and Excel (H1-H4) - this slice's one new
control has still never been looked at by a human; a Hindi reader (G-R4, G-R11); tenant
admin on dtc / grace / aahr (G-R1, G-R2, G-R9, G-R10, and whether any System Manager there
holds a Branch permission, which is now a curiosity rather than a risk); and an export
larger than 2,116 rows, for the 30 s budget and the memory figure (G-R7).

**The open question from part 1 is answered differently now.** I asked whether any live
System Manager holds a Branch User Permission, and ranked M1 P2 provisionally on it. The
fix makes the answer irrelevant to the release: whatever the tenants hold, the sentence and
the audit row are now correct. The question stays worth asking once, for the other readers
of `permitted_branches()`, and it is no longer this slice's to hold.

## 12 · Open questions, sorted

**Must know: none.** Nothing holds the verdict.

**Should know:**

1. O-1 - after the rate-limit refusal, should the ordinary Download button also go, or
   read as unavailable, until the window closes? "Leave it" is a complete answer.
   *Owner:* Surbhi with `hrms-ux-designer`.
2. D-1 and D-2 - the two spec rows that now contradict the code. These are what the next
   reader will follow. *Owner:* `hrms-business-analyst`.

**Nice to know:**

3. O-2 - record or close the one-person honesty clause. *Owner:* `hrms-business-analyst`.
4. The one token in `field_app_limits.py`, noted on ALV-462 rather than ticketed
   (section 6). *Owner:* `hrms-fullstack-engineer`.
