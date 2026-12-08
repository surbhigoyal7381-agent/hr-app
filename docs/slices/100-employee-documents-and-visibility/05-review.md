# Slice 100 — senior architect review (step 5)

**Verdict: SHIP WITH FIXES to `dev`. BLOCK on `main`** — the code is sound and the three new
gates hold, but one release gate the spec itself set (AC-85) is unmet, one acceptance
criterion silently makes a release check impossible (AC-109 → AC-113), and the branch has
not been rebased onto the 51 commits that landed on `origin/dev`, two of which touch the
exact sentences two decisions approved.

`SHIP WITH FIXES` means: ready to present for a dev-deploy decision once P1 and P2 are
answered. It is not permission to deploy anything.

## What I read, and where

| | |
|---|---|
| Worktree | `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents` |
| Branch | `alv585-employee-documents` |
| **Code read at** | **`34b6e71e500cbf903a21933503604b49fdf6962c`** (`git rev-parse HEAD` when I started) |
| HEAD when I finished | `0c6ac559` — the DevOps agent committed §5 of `07-devops-inputs.md` while I worked. `git diff --name-only 34b6e71e..HEAD` printed **one file, a document**. No code changed under me. |
| Diff base | `0d420080` |
| Ran | `node` DOM suites and `python3 -m py_compile` on this Mac. **Nothing in any container**, per the brief. |
| Did not run | every Python test. The `alv585-bench` container is the test engineer's. |

Artifacts read in full: `00-decisions.md` (D1–D31), `00-impact-analysis.md`,
`03-implementation-notes.md`, `04-test-report.md`, `07-devops-inputs.md` §5, plus
`02-functional-spec.md` §7–§9, §11 (Parts B, C, D), §18–§19 and `01b-ux-design.md` §3–§7.
Code read in full: the nine changed server modules, the two `hooks.py`, the two doctype
JSONs, and the changed blocks of `portal.js` and `alvoraa_joiner_submission.js`.

**What I ran myself (proven):**

```
node alvoraa_portal/tests/joiner_dialog_100_test.js   → 18 passed, 0 failed
node alvoraa_portal/tests/portal_visibility_100_test.js → 76 passed, 0 failed
node alvoraa_portal/tests/next_panels_test.js          → 51 passed, 0 failed
node alvoraa_portal/tests/portal_role_card_097a_test.js → 45 passed, 0 failed
node alvoraa_portal/tests/portal_faces_078_test.js     → 185 passed, 0 failed
node alvoraa_portal/tests/portal_joiner_079_test.js    → 40 passed, 0 failed
node alvoraa_portal/tests/portal_leaver_report_089_test.js → 37 passed, 0 failed
python3 -m py_compile (12 changed modules)  → clean
node --check portal.js, alvoraa_joiner_submission.js → clean
```

So **D28 is now proven done by me**: the five dialog cases the test report had red on
8 December (`{x} of {y} copied`, the amber "Nothing is lost yet" note, the footer date,
"No photograph is on this invite.") all pass, and D31's sentence passes word for word.
The visibility DOM count the notes claim (76) is the number I saw.

**Every Python figure in `03` and `04` is unverified by me.** I could not run them. Where a
claim below rests on somebody else's run, I say so.

## Findings, worst first

### P1 — BLOCK on `main`

**B1. The employee's card and the joining form promise a deletion the product cannot do,
and the spec's own gate for that sentence is unmet.** `portal.js:5243` ships
`"Kept for {0} years after you leave. Then deleted."` and `www/joining.html:279` now
promises a joiner that the copy "is kept with it until {2} years after you leave".

- AC-85 (`02-functional-spec.md:715`) and DEC-13 say in terms: **"Then deleted." does not
  reach `main` until the three production backup facts are written in `docs/` by the
  product owner.** I grepped for them. `07-devops-inputs.md:695` (OPS-23) still reads
  *"Not answered anywhere in the repo or decisions"*, and `00-decisions.md` D1–D31 carries
  no entry. **Proven by reading, today.**
- Second, smaller, and worth saying once: D18 dropped the delete branch, so **no code in
  this slice or anywhere else deletes an employee document.** Part C counts and logs. The
  sentence is a policy statement, not a description of a mechanism, until some slice
  before 2031 builds one.
- **Why it is P1 and not P2:** it is a sentence shown to every employee and to every
  candidate at the moment they hand over an Aadhaar, it is the one compliance question
  counsel left open (C8, spec:987), and the spec set the gate itself. Nothing in `03` or
  `04` mentions AC-85, so it was about to pass unremarked.
- **Smallest fix (no code):** the product owner writes the three numbers in `docs/`
  (DEC-13 asks for exactly that, and it is hers to answer); or the two sentences change to
  the policy form until a delete exists. Either closes it. Dev is unaffected.

### P2 — needs a written answer before release

**B2. `chase_documents` returns before it counts, so the release check that has to happen
before the chase is ever switched on cannot be produced.**
`hrms/hrms/alvoraa_employee_documents/employee_documents.py:398-400`:

```python
if not feature_enabled(FEATURE) or cstr(frappe.db.get_default(CHASE_KEY)) != "1":
    return {"skipped": "the daily document reminder is switched off"}
```

- AC-109 requires that **at 0** the 09:00 job logs
  `employee documents chase: counted {e} employees, {d} documents, nothing sent`.
- AC-113 then makes that figure a release check: *"The first count-only run at DTC is read.
  The lead's expected figure is 226 documents, 9 people. If the run shows anything else,
  the engineer reports the difference and the product owner decides before the switch goes
  on."*
- **Inputs / state → what happens:** the switch is 0 at DTC on release night; the 09:00 job
  runs; it returns immediately; nothing is counted and nothing is logged. The product owner
  asks for the count-only figure before turning the chase on and there is none. The only
  way to get it is to turn the switch on, which is the thing the check exists to gate.
- The existing test `test_slice100_the_chase_does_nothing_while_switched_off` is **green
  and would stay green** either way, because it asserts that nothing is sent. The missing
  behaviour has no test. (Not run by me; read.)
- **Smallest fix:** count first, log the AC-109 line, then return. About six lines, no new
  query shape — the grouping code already exists above.
- Not a blocker for the release itself, because the feature ships off. It **is** a blocker
  for switching it on.

**B3. D26's privacy control turns on a document-type *name*, and DTC's type names were
never read.** `hrms/hrms/alvoraa_org_structure/settings.py:742`:

```python
_PRIVATE_DOC_NAME = re.compile(r"aadhaar|aadhar|(?<![a-z])pan(?![a-z])", re.I)
```

`private_document_types()` drives three separate things: which types an HR Manager may
tick, which ticks raise the warning panel, and which ticks write `private_added` into the
Version record (the legal record of the choice).

- **Inputs / state → what happens:** a tenant whose Aadhaar type is called
  `Identity Card`, `UID proof` or `ID proof` — anything without those letters — gets
  no match. A System Manager ticks it in the document picker; the tick is saved with **no
  warning panel, no `warning_version`, no AC-51 recount and no `private_added` entry**, and
  the Positions card draws no standing line for it. Every Positions reader in that company
  and branch can then open the whole identity image, and nothing on any screen says a
  choice was made.
- `03-implementation-notes.md:84` is honest about it: *"**Assumption to confirm:** DTC's
  type names. I did not look at production."* Nothing has confirmed them since.
- The app already owns a sensitivity signal for exactly this: `Employee Document Type.category`,
  a Select whose first option is `Identity` (read in
  `employee_document_type.json` today), and `people_settings.SENSITIVE_CATEGORIES` is used
  two lines away from this code for PRIV-1.
- **Smallest fix, in two parts:** (a) require the warning panel and the `private_added`
  record for **any** document-type tick — one condition, and it removes the name dependency
  from the privacy control entirely, because every identity document image is sensitive;
  (b) keep the regex only for the narrow thing D26 needs it for, which is *which* names an
  HR Manager may change. Plus: read DTC's actual type names before release — it is one
  read-only query, and D17 has already set the precedent for that permission.

**B4. The warning panel offers an HR Manager a button that is refused, silently, and logs
her as a security refusal.**

- `people_settings.py:310` — `who_can_open_positions()` calls
  `_require_system_manager(...)`, which goes through `access.refuse(...)`, writing a
  `078-SEC-5` security-log entry.
- `portal.js:10137` — the panel renders `[See who]` for the Positions door with no role
  condition.
- `portal.js:10172-10175` — the failure handler is `function () {}`.
- `portal.js:10331` — the **card** already hides the same button on `d.visibility_only`,
  which is the flag `_visibility_cards()` sets for an HR Manager. The panel was missed.
- **Inputs / state → what happens:** Meera (HR Manager, not System Manager — the person
  D25 built this screen for) ticks date of birth, presses *Review and save*, reads
  "7 people on the Positions page … [See who]", clicks it, and **nothing happens at all**.
  Meanwhile a refusal is written against her name in the security log, which is where
  someone later looks for attempted bypasses.
- **Smallest fix:** the same `visibility_only` test at line 10137 that line 10331 already
  uses. One condition.

**B5. The slice adds child rows that anyone above a person in the reporting chain can read,
and ALV-611 as written does not cover them.** The brief told me not to re-report ALV-611
(`remarks` and `document_number`) — this is the part it does not say.

- `record_received_copy` (`employee_documents.py:66-100`) writes `Employee Document` rows
  carrying `document_type`, `status`, `received_on`, `received_by` and **`attachment`** (the
  copy's `/private/files/...` address), and creates a brand-new row for a type that was not
  on the checklist.
- `04-test-report.md` proves that a direct manager reads that child table through
  `GET /api/resource/Employee/<id>`, `frappe.client.get` and `getdoc`. The whole row comes
  back, not two fields of it.
- **So, new today:** a manager (and, proven two levels up by the test engineer, a
  grandparent manager) can learn **which identity documents HR holds for a report, and when
  they arrived**, and can read the file URL of the Aadhaar copy. The **bytes are still
  refused** — the copy is unattached, private and owned by `Administrator`, and AC-18's door
  test covers it. The exposure is metadata plus a URL, not content.
- D30 settled that ALV-611 does not block this slice. I am not re-opening that. The finding
  is narrower: **ALV-611's agreed fix shape names two fields, so it would leave this open.**
- **Smallest fix:** no code in this slice. Add the whole `Employee Document` child row to
  ALV-611 and say on the ticket that the copy's `attachment` URL is in scope.

**B6. The branch has not been rebased, and the two incoming files most likely to conflict
are the ones carrying D27 and AC-68.** The DevOps agent raised the rebase; this is the part
that is specific to decisions.

- I verified the count: `git log 34b6e71e..origin/dev | wc -l` → **51**.
- `git diff --stat 0d420080..origin/dev` on the shared files: `www/joining.html` **729
  lines**, `ess/portal.js` **515 lines**, `joiner_public.py` 179, `settings.py` 6,
  `run_dom_tests.js` 11, `panels.css` 4.
- `origin/dev` still holds the **old** `keeps` sentence in `joining.html` *and* reformatted
  its call site to one line. This slice rewrites that exact sentence (D27, approved word
  for word) and adds a third argument `{2}`. That is a guaranteed conflict on
  decision-bearing text, and the careless resolution is the one that keeps dev's version.
- `settings.py` on dev edits `LABELS` at line ~397; this slice rewrites `LABELS` at 375 and
  adds entries at ~415 (AC-68's two sentences).
- **Every green figure in `03` and `04` is for the un-rebased tree.**
- **Smallest fix:** rebase; say aloud which commits came in and what they touched; then
  re-run `test_slice_100_w4`, the AC-68 label assertions, the string/word checks and all the
  DOM suites on the rebased SHA. The dev-side change to "Documents a joiner must send" also
  changes joiner behaviour, so AC-113's expected 226/9 figure predates it.

**B7. The test report is not finished at HEAD.** `04-test-report.md` still contains the
literal placeholder `FULL_SUITE_LINE` where the full-suite and DOM-runner result goes, and
its verdict line says **FAIL at `9ba7b306`**. The round-4 verdict is pending, as the brief
said. I verified the placeholder by reading the file at HEAD. **Nobody has yet seen the
whole suite pass at any SHA on this branch.** That is a statement of fact, not a criticism
of the test engineer, who is still running.

**B8. AC-107 is not met, and `03` reads as though it were.** The digest in
`chase_documents` sends subject `"Documents waiting for you"` and a bare `<ul>` of type
names under *"Please send these documents from My profile:"*. AC-107 requires the subject
**"Documents HR is waiting for"** and the **state in words** per document — "not yet sent",
"sent back, please send a clearer copy", "needs renewing". `03-implementation-notes.md:44`
describes it as *"one digest per employee naming TYPES only"*, which is what was built, not
what was asked. P2 because it ships switched off and no customer meets it; it must be fixed
before the switch, alongside B2.

### P3 — ship if written down with an owner

**m1. AC-106's shape differs from the spec in two ways.** The inbox part key is
`documents`, the spec says `my_documents` (`inbox_api.py:82`, spec AC-106). And
`ROW_KEYS` for it is `("name", "title", "action", "waiting_since")` — **no `status`**,
which AC-106 lists. The consequence is small but real: the row cannot say *why* a document
is waiting, which is the same information AC-107 wants in the email. The contract test pins
the code's own names, so it cannot catch either. Either fix the code or correct the AC.

**m2. The per-hour caps on the three document readers do nothing against a hand-made GET.**
`_limited` runs Frappe's limiter with `methods=["POST"]` (`field_app_limits.py:74`), and
`open_employee_document`, `open_my_document` and `open_earlier_copy` are plain
`@frappe.whitelist()`. The engineer **already names this** in a comment at
`portal.js:15225-15227` — credit for that. The browser POSTs, so AC-71's sixty an hour is
real in normal use; a crafted GET bypasses it. The caller is still permission-checked and
scope-checked, so this is bulk-rate, not access. **Smallest fix:** `methods=["POST"]` on the
three whitelists — one word each, and the browser already POSTs.

**m3. The daily chase mails a disabled login.** `chase_documents` filters `status = "Active"`
and `user_id is set`, but not `User.enabled`. `manager_audience()` in the same slice gets
this right and treats a disabled login as no login. AC-105 lists the no-`user_id` case and
not this one. One filter.

**m4. A renewed document loses its expiry date and never expires again.**
`attach_document` (`employee_documents.py:289-291`) clears `expiry_date` when it is in the
past, so the 03:00 job cannot snap the row straight back to `Expired` — correct, and PRIV-8
asks for it. But nothing then asks anybody for the new expiry date, so the renewed document
has no clock and will never be flagged again until HR types one. Say whether HR should be
prompted.

**m5. Prototype parity: the warning panel is a second stacked modal, not the drawn one.**
`01b` §3 says the panel is *"Shown inside the same dialog, replacing the body (one focus
trap, one Escape)"*. The code appends a second overlay and leaves the picker open behind it
on purpose (`portal.js:10856-10857`), and there is no focus trap — Escape works, but Tab
walks out of the panel into the ticks underneath. Everything else in the panel matches the
drawing closely (title with the count and the word "private", one row per field with a
Sample example, two audience lines with roles, the bold "This is not a lock", the
record-keeping line, D29's "This is not consent", equal-looking Go back / Save, focus on the
heading, no form so Enter cannot submit). Needs her yes for the stacking, or a focus trap.

**m6. A permission widening is authorised only in the implementation notes.** Opening
`alvoraa_positions_document_types` to an HR Manager — which is what lets a non-System-Manager
show an identity image to every Positions reader — appears in
`03-implementation-notes.md:131` as *"Her decision"*. It is **not in `00-decisions.md`**;
D1–D31 do not carry it, and D26's own text says the opposite ("the document-types key is
still System Manager only"). The code implements the wider rule
(`may_change_access_key`, `settings.py:480-486`). I am not saying it was unauthorised — I am
saying the decision record does not hold it, and this is the one key where that matters.
Ask her to record it as a numbered decision.

**m7. Spec §9's matrix contradicts D25 and was never corrected.** Two rows still read that
an HR Manager may **not** change either visibility setting and may **not** read the standing
line. AC-44 is marked superseded; the matrix is not. A reader of the spec in six months will
believe the old rule. BA fix, no code.

**m8. D20's cost, in its concrete shape.** With `HR_ROLES = ("System Manager", "HR Manager")`
an HR User who attaches a wrong document in Desk can now neither delete the file (the new
`File` hook refuses) nor use Remove (HR-Manager-only). Her only route is to ask an HR
Manager. D20 said "watch for it after release"; this is the exact thing to watch. At DTC
that is one account (Rama Pandey, per the D17 counts).

**m9. The copy at hire ignores the plan feature.** `_copy_the_documents` and
`_count_documents_past_retention` do not call `feature_enabled("employee_documents")`, so a
tenant without the feature still gets copies and checklist rows written at hire, which no
portal screen will ever show. Harmless today; decide whether it should skip.

### P4 — backlog (collapsed)

- AC-101's log line reads `employee documents job: {n} expired, {m} reminded`; the spec's
  exact string is `employee documents: expired {n}, pre-expiry notices {m}`. No test pins
  either.
- `get_people_settings` for a System Manager calls `manager_audience()` twice and
  `position_readers()` two or three times in one payload (line 211 plus `_standing`).
  Harmless at DTC's size; a cheap tidy.
- `permitted_employee_filters_many` reads `User Permission` directly rather than through
  Frappe's `get_user_permissions`, so an upstream change can make bulk and single-user
  answers drift. The equality test pins only the eight reader shapes that were tried; the
  docstring is honest about the restatement.
- `Administrator` is silently absent from `permitted_employee_filters_many`'s result rather
  than mapped to `ALL_EMPLOYEES`. Only `position_reach` calls it, and that excludes
  `Administrator` already, so no live path is wrong.
- `open_my_document` resolves the File by `file_url`, which hash-identical copies share, so
  the download filename could in principle carry another employee's id. Needs byte-identical
  documents; cosmetic.

## The four things the brief asked me to look hardest at

**1. The three new gates.** All three return explicit booleans on every path. Read line by
line:

- `_require_visibility_editor` (`people_settings.py:91-100`) — refuses Guest and empty,
  then requires `{"HR Manager","System Manager"}`. It guards `get_people_settings` and
  `set_people_setting` for the visibility keys and the docs key. For an HR Manager,
  `get_people_settings` returns `_visibility_cards()` and **no other setting's value** —
  I read every key in that dict. The other endpoints in the module
  (`get_document_type_choices:247`, `who_can_open_positions:310`) still call
  `_require_system_manager`. Correct, and it is what produced B4.
- `may_change_access_key` (`settings.py:480-486`) — System Manager for anything,
  HR Manager for `VISIBILITY_KEYS + (POSITIONS_DOCS_KEY,)`. It is the gate on the one path
  that writes the audit row (`_set_access_setting`), and `set_cover_setting` is itself
  whitelisted, so there is no way round it; I checked the only other `frappe.db.set_default`
  caller that takes a key from a request (`hr_api.set_org_setting:3570`) and the slice's
  keys are not in its allow-list. One wording slip: a user refused on the **docs** key gets
  the org-chart sentence, because the message test is `key in VISIBILITY_KEYS` only.
- `has_permission["Alvoraa Photo Access Log"] = register_notice.notice_has_permission`
  (`alvoraa_portal/hooks.py:724`) — returns `False` for a row with no employee and
  `bool(employee_in_scope(...))` otherwise. Never `None`. **One consequence nobody has
  named:** the joiner-export rows deliberately carry an **empty** `employee`
  (`joiner_invite.py:835-836`), so after this hook **no one, System Manager included, can
  open one of those audit rows by name** in Desk or through `/api/resource`. The list still
  shows them (the query condition returns "" for a System Manager). Counsel's ruling 9
  audit trail is still there and still listable, but no longer openable row by row. Rank:
  P3, worth a line in the release note or a `return True` for a System Manager.
  On "does Frappe read `None` as a refusal": **not checked by me** — Frappe is not in this
  worktree. The engineer's break-test on 16.35.0 says yes. The code returns explicit
  booleans, so it is safe either way.
- The `File` hook (`employee_documents.file_has_permission`) returns `True` immediately for
  every ptype but `delete`, `True` for Administrator and HR, and `False` only for an
  `empdoc-` file or a file that is an `Employee Document.attachment`. Every path ends in an
  explicit return. **Proven by reading.**

**2. The removal reason.** Ordering is right. `remove_employee_document`
(`employee_documents_read.py:276-335`) writes the access-log row **first**, then clears the
row, then `commit()`, and only then deletes bytes. A failure before the commit leaves row,
log row and bytes as they were; a failure after it leaves cleared row plus orphan bytes,
logged with the File name only — that is ALV-613, known, and it is the deliberate trade
recorded in round 2. The reason lives on a read-only `reason` field on an HR-only doctype,
never on the Employee. **Can the row end up pointing at bytes that are gone?** No: the
pointer is cleared before any delete, so the fault runs the safe way round. One thing I could
not settle here: whether Frappe spares the shared bytes when the copy and the joiner's
invite file share a `content_hash`. The code and the test report both say it does and the
test engineer measured it; **I could not read Frappe's `File.on_trash` in this worktree —
not checked by me.**

**3. The manager count.** `manager_audience()` (`settings.py:816-834`) implements spec 7.5
exactly as written: Active, `user_id` set, that User enabled, at least one *other* Active
employee reporting in; self-reports dropped; reach counts each report once. I grepped for a
second count and there is none left — both payload sites and the panel read this one
function, and `manager_sees_people` is now `manager_audience()["reports"]` in both places
(`people_settings.py:117` and `:211`). The old `frappe.db.count` is gone from the diff.
`audience_count()` returns `managers` for the manager door and `people` for the Positions
door, which is what the panel prints and what AC-51 recounts. Agrees end to end, by reading.
The 4/12 → 2/7 figures are the test engineer's run, **not re-run by me.**

**4. The bulk scope read.** I compared `permitted_employee_filters_many`
(`access.py:334-381`) against `permitted_employee_filters`, `permitted_companies` and
`permitted_branches` rule by rule: System Manager → ALL; HR role required before any
company; Company permissions regardless of `applicable_for`; Branch permissions only when
`applicable_for` is empty or `Employee`; child companies added unless `hide_descendants`;
the own-employee company fallback when there are no Company permissions; `NO_EMPLOYEES` for
anyone else, never `{}`. **I found no narrowing lost.** The one structural difference is the
P4 above: it reads the `User Permission` table instead of Frappe's own helper, so the two can
drift on an upgrade, and the equality test pins only the shapes that were tried. The test
engineer's eight-shape equality run is the behavioural evidence; **not re-run by me.**

## AC verification — the ones I checked

I walked the ACs named in the brief, the ones the diff touches, and §9's ten negative cases.
I did not walk all 124; for the rest, `03`'s hand trace and `04` stand, and I have not
re-verified them.

| AC | Verdict | Evidence |
|---|---|---|
| AC-8, AC-14, AC-15, AC-10 (dialog), D31 | **met** | I ran `joiner_dialog_100_test.js`: 18/18, including the count, the amber note with the type and the date, the footer, the legal-hold wording and "No photograph is on this invite." |
| AC-17, AC-75 (no screen claims our copy is masked) | **met as widened by D29** | `test_slice_100_round3.claims_our_copy_is_safe` now strips the one allowed sentence and still flags a claim written beside it — I read the new negative case at `34b6e71e`. The check can still fail. |
| AC-18 (the door) | **met, on someone else's evidence** | unattached private File, owner reset to `Administrator` after insert, `store_a_copy` docstring explains why. Engineer's in-process door test, twice. **Not run by me.** |
| AC-25, AC-28 (HR opens any type; others only ticked) | **met** | `employee_documents_read.py:113-119, 247-250`; `HR_ROLES = ("System Manager","HR Manager")` per D20. |
| AC-26, AC-27 (same refusal for a real out-of-scope row and a made-up one) | **met** | `_scoped()` gives one path for both; the test engineer measured equal words, equal work, 17.3 vs 17.4 ms. **Not run by me.** |
| AC-50 (who is a manager) | **met** | see §3 above; matches spec 7.5 line for line. |
| AC-51 (the number must still be true at save) | **met** | `_set_access_setting:745-752` recounts on the server and refuses a missing number. |
| AC-56, AC-64 (ctc, pan_number, bank_ac_no refused by name) | **met** | `LOCKED_FIELDS` checked before the generic off-list refusal, with D21's exact words. |
| AC-60 (the record is not called consent) | **met as relaxed by D29** | the panel says "This is not consent. It is a record of your choice."; the word check removes that sentence before scanning. |
| AC-86 (one predicate) | **met** | `employee_can_act` used by `attach_document`, `send_my_document`, `get_my_documents` and the chase; plus the 20-row table and the scan for a second status tuple. |
| AC-104 (HR hears only about their own scope) | **met** | `_notify` builds `scope = {u: access.permitted_employees(u)}` and filters recipients. |
| AC-106 (inbox part) | **partial** | works and costs no query while off; **key name and the missing `status` key differ from the AC** — m1. |
| AC-107 (the digest's words) | **not met** | B8. |
| AC-109 (the off-state count and log line) | **not met** | B2. |
| AC-113 (first count-only run read) | **not achievable** | consequence of B2. |
| AC-114 (removal) | **met** | log row first, every field in the list cleared, HR-only `reason`, bytes last by decision. |
| AC-117 (no new guest route; POST where it writes) | **met** | seven new whitelisted functions; the three that write are POST; the readers are GET — m2. |
| AC-118 (blank category is sensitive) | **met** | both places: `people_settings.py:154` and `:263`. |
| AC-120 (no cache, no second copy, no AI) | **met** | no new cache in the diff; copies rely on Frappe's hash sharing; no model call anywhere. |
| AC-121 (the HR bell says the copy is safe) | **met** | `joiner_housekeeping._tell_hr_the_documents_went`, guarded on a row with a file. |
| AC-122 (the link log line carries counts) | **met** | `joiner_to_employee.py:258-261`. |
| AC-85 (release evidence for "Then deleted.") | **not met** | B1. |
| AC-123 (five non-HR people read the panel) | **not done** | release check, a human step, nobody has run it. The brief's own kill criterion for Part B. |
| AC-37, AC-102 | **not done** | release checks at DTC, read-only, need her go. |
| §9 negative cases 1–9 | **met on the engineer's and test engineer's runs**; case 10 (payroll not limited to PAN/UAN) is the recorded gap, unchanged | **not run by me.** |

## NFR and the seven dimensions — the analysis's claim beside what I found

| Budget (`nfr-budget.md`, as quoted in the spec) | Measured or reasoned | Pass |
|---|---|---|
| whitelisted call p95 < 500 ms | `position_reach` **0.8–1.2 s on the very first call after a container restart**, 0.03–0.05 s warm, 14 queries (test engineer, `browser_site`, 1,000 employees, 93 readers) | **fails cold, passes warm.** The cost is process start-up, and the call happens when an HR Manager opens one card. Accept in writing or cache nothing and say so. Not re-measured by me. |
| page p95 < 1.5 s | inside it even cold, per the same run | pass (inferred) |
| self-service action p95 < 1.5 s | not measured for `send_my_document` | **not checked** |
| hire copy < 5 s (spec's proposal) | not measured | **not checked** |

| Dimension | Impact analysis said | What I found |
|---|---|---|
| Performance | Neutral, slightly worse with the chase on | **Agree.** Inbox part costs nothing while off (`Part.count` early-returns on `available`, read). The `File` hook costs one role read, and a `db.exists` only for a non-HR delete — the analysis's "one string comparison" understates it, measured 26 µs. Duplicate audience counting in one payload is new (P4). |
| Security | Improves, then widens by choice | **Agree, with B3 and B4.** The three gates are real and fail closed. B3 means one of the widenings can happen **without** the warning and the record that make it a choice. |
| Reliability | Improves | **Agree.** Savepoint per copied file; link never fails on a document; chase commits per employee and is idempotent on `last_chased_on`; retention count has its own guard. |
| Scalability | Neutral | **Agree.** Every new query is bounded by one employee, one invite or one reader, and `position_reach` is capped at 100 readers and returns `None` past it rather than guessing. |
| Maintainability | Slightly worse | **Agree, and slightly worse than stated.** Two new name-based rules (`_PRIVATE_DOC_NAME`, the `empdoc-` prefix) now carry security meaning, and `joiner_housekeeping` owns employee retention. |
| Data integrity | Improves | **Agree.** D12 on the server; `verified_*` kept on Expired; a renewal no longer snaps back; the removal cannot leave a row pointing at missing bytes. Orphan bytes remain (ALV-613). |
| Compliance / privacy | Improves where counsel asked, worsens where the owner decided | **Agree on the direction. The analysis does not carry AC-85 (B1), and it does not carry the child-row metadata delta (B5).** Both belong in §18's visibility delta. |

## Compliance verification

| Obligation | Mechanism in this diff | Test that proves it | Verdict |
|---|---|---|---|
| Removal reason readable only by HR (counsel 7 Dec; PRIV-12) | read-only `reason` on `Alvoraa Photo Access Log`, written before anything is removed; no Comment, no Employee field | `test_slice100_priv12_*` over seven routes as manager, peer, employee, HR User, with an HR control; break-test put the Comment back and went red | **discharged** (test engineer's run, not mine) |
| One company's HR must not read another's log row | `has_permission` on the log, explicit bool, no-employee row refused | `test_slice_100_logscope` plus the engineer's refusal test; both breaks went red, including the `None` break | **discharged**; one side effect, the joiner-export rows, named above |
| Each opening of a private detail is recorded, or it is not shown (Q4) | `log_private_read` returns False and the reader drops `PRIVATE_FIELDS`; `values` is read before the check but never returned — I traced that `rows` is the only thing that leaves | `test_slice100_if_the_log_cannot_be_written_the_private_detail_is_withheld` | **discharged** |
| A visibility choice is recorded against a named human, with the audience of that day | `Version` row with `private_added`, `warning_version`, `audience`, counted on the server; `docname` is the key so one row cannot stand for both doors | `test_slice100_the_private_names_must_be_warned_for_...`, `..._the_two_keys_are_independent`, `d25` | **partial** — true for a field tick and for a name-matched document type; **B3 is the hole** |
| Pay, bank and identity numbers not tickable (DEC-2 option Q) | `LOCKED_FIELDS` refused by name with D21's words; the names are off both allow-lists; readers intersect again | `..._the_three_locked_names_are_refused_by_name`, `..._a_locked_name_written_straight_into_the_setting_reaches_nothing` (break-tested with real pay values) | **discharged** |
| 5-year retention stated honestly to the joiner and the employee (PRIV-7, C8) | the D27 sentence on `joining.html`, all three numbers from settings; the card's "Kept for N years … Then deleted." | `test_slice_100_w4` with three number sets | **partial — B1.** The words are right; the evidence the spec demands before `main` does not exist, and no code deletes |
| Retention clock exists and deletes nothing (PRIV-5, D18) | `_count_documents_past_retention`, fails closed on an unreadable setting, counts only | 2 tests; break-test ignoring the cutoff went red | **discharged** |
| Employee cannot delete, and cannot replace what HR holds (SEC-7, SEC-11) | `File` hook refuses delete; `employee_can_act` on the server | HTTP delete test (break-tested with a file she owns, so only the hook stands in the way); 5-status tests | **discharged** |
| Bulk download closed (DEC-10) | `zip_files` override under **both** Frappe names, System Manager only | both names asserted in `frappe.get_hooks`; break-test returned a zip with the override off | **discharged** |
| No personal data in logs (PRIV-11) | counts and ids only; the copy failure logs the exception class, never the traceback (it would carry the bytes) | AC-119 diff scan | **discharged** |
| Hindi for every new sentence | 113 rows, machine-drafted | the pin covers 5 sentences; the test engineer counted **33 of 34 new strings with no row** | **partial, known (ALV-462).** Every user is `en` today, so nothing shows |

## What to delete

I looked for it on purpose and there is very little. The slice is at the right rung:
existing doctypes, two hidden fields on a table we own, three `DefaultValue` keys, one hook
entry each for `File` and the log, no new DocType, no new app, no feature flag beyond the
switch the spec asked for.

- **One deletable block, and it is hers to decide: `earlier_copies` + `open_earlier_copy` +
  the "Earlier copy" drawer button.** They exist because DEC-1's fail-closed default is
  option B, taken under D14. **DEC-1 is still unanswered** (`00-decisions.md` D12 says "Not
  yet decided"; spec §19 calls it "the one you have not ruled on"). If she rules A or C,
  delete the field, the endpoint and the button. If she confirms B, record it, because
  three pieces of code currently rest on a default rather than on a decision.
- `link_the_employee` returns both `invite_older_than_document_days` and `document_days`
  when the browser could derive the first from the second. Two keys for one fact. P4, not
  worth a commit on its own.
- Nothing else. I found no new abstraction, no shim, no cache and no settings page the
  criteria do not ask for.

**My own subtract pass:** I cut four findings from this review before handing it over — two
style points the formatter owns, a "consider adding an index" with no query behind it, and a
duplicated-comment note. I also cut a claim about Frappe's `File.on_trash` that I could not
read in this worktree, and replaced it with "not checked".

## What was done well

- **The log-row-first, bytes-last ordering in `remove_employee_document`**, with the trade
  written down in the code comment rather than discovered later. The safe failure is the one
  that happens.
- **Moving the removal reason off a Comment onto an HR-only field**, and correcting the AC
  rather than the code. The reasoning — a Comment is readable by anyone who can read the
  Employee — is exactly the right instinct.
- **`employee_can_act` as one predicate, with a truth table and a scan that no other file
  keeps its own tuple of status names.** That is how D12 and D13 are stopped from drifting
  apart next year.
- **`log_private_read` returning False and the reader dropping the fields.** "Each opening
  is recorded" is made true by structure, not by a sentence.
- **`permitted_employee_filters_many` with an equality test against the single-user
  function**, rather than a faster rewrite nobody can check: 2.23 s and ~365 queries down to
  0.8–1.2 s cold and 14.
- **Explicit `return True` on every non-refusing path in both new `has_permission` hooks**,
  with the reason in the docstring.
- **Naming the GET/POST rate-limit gap in a code comment** instead of leaving it to be
  found. That comment is why m2 took me two minutes instead of an afternoon.
- **The honest "NOT built" and "not checked" lists** in `03`, and the record of the break
  test that proved nothing and was redone. That is the habit that makes the rest of the
  notes worth believing.

## Must-know questions (these hold the verdict)

1. **AC-85 / DEC-13.** Do you write the three backup facts, or do the two sentences change?
   Until one of those, I block `main`. If you are content for "Then deleted." to be a policy
   statement while nothing deletes, say so in `00-decisions.md` and I will drop B1 to P2.
2. **B3, the document-type name rule.** May the engineer make the warning panel and the
   audit record apply to **every** document-type tick, and may someone read DTC's actual
   type names read-only before release? I am ranking B3 as P2 meanwhile. If DTC's Aadhaar
   type does not match the regex, it becomes P1, because a tick would then widen access to
   an identity image with no warning and no record.
3. **m6.** Was opening `alvoraa_positions_document_types` to the HR Manager your decision?
   The notes say yes; `00-decisions.md` does not carry it and D26 says the opposite. One
   line in the decisions file settles it.
4. **B2 and B8.** Do AC-109's count line and AC-107's wording get fixed now, or does the
   chase switch stay shut until they are? Either answer is fine; the thing that is not fine
   is turning the switch on without them.

## Confidence

- **Proven by me:** every line of the nine changed server modules, the two `hooks.py`, both
  doctype JSONs, the changed blocks of `portal.js` and the joiner dialog; the seven DOM
  suites above; the compile of twelve Python modules; the caller greps for
  `position_readers`, `attach_my_document`, `attach_document`, `set_cover_setting`,
  `is_denied`, `manager_sees_people` and every `frappe.db.set_default` that takes a key from
  a request; the 51-commit gap and the incoming diff on the six shared files; the absence of
  the backup facts in `docs/` and in `00-decisions.md`.
- **Inferred:** Frappe's hash-sharing on `File` delete; that `None` from a `has_permission`
  hook refuses on 16.35.0; that the limiter skips a GET. All three rest on the engineer's or
  the test engineer's observations, and the code is safe under either reading of each.
- **Not checked:** every Python test on this branch — I ran none, by instruction. The
  figures in `03` and `04` are theirs, not mine. The 390 px check on the real page (the
  engineer says it was done on a static mock and must not be called done). DTC's live
  permission rows and document-type names. The Hindi wording. Whether the full suite passes
  at any SHA on this branch — `04-test-report.md` still says `FULL_SUITE_LINE`.
- **Unreviewable:** nothing. Every upstream artifact exists, and `00-decisions.md` is
  unusually complete — the two gaps I found in it (m6, DEC-1) are both one line each.

**What would raise my confidence most, in order:** the test engineer's round-4 verdict at a
named SHA with the full-suite line filled in; a rebase onto `origin/dev` with the suites
re-run; and one read-only query for DTC's `Employee Document Type` names.
