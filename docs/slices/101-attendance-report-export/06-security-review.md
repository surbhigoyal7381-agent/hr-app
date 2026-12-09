---
slice: 101-attendance-report-export
artifact: 06-security-review
author: hrms-security-privacy-engineer (step 5 of /slice-build)
date: 2026-12-09
risk_tier: 1
code reviewed: worktree /Users/mac/hr-app/.claude/worktrees/attendance-export, branch slice/attendance-export, HEAD bd2ef831, built on origin/dev 55ed5ed7
status: recommendation — Surbhi decides what happens next
---

# Slice 100 — security and privacy review

**Labels used throughout.** **Proven** = I read the exact line, or I ran the command and
read the output. **Inferred** = drawn from what I did read; the basis is named.
**Not checked** = I could not check it; the access I would need is named.

## 0 · Verdict first

**No Blocker. No P0. No P1. I recommend the slice passes my gate.**

Nothing I could find lets any caller see a person they are not already entitled to see,
on any of the paths I traced. The one control that makes this feature defensible — a
durable record written **before** the file and refusing the file if it cannot be written
— is in the code, is committed, and has been watched failing for the right reason.

**Four things to know before you act on that verdict.**

1. **I wrote `01c`, and now I am marking my own requirements.** I also wrote AC-73's
   customer paragraph today. So the one thing nobody independent has read is **the
   wording of that paragraph**. Ask the PM or the analyst to read it before it reaches a
   customer. (This is the "builder must not approve its own work" rule; I am saying it
   at the top, as required.)
2. **AC-73 / PRIV-6 was the one open requirement. I have closed it.** The paragraph is
   now at
   `/Users/mac/hr-app/.claude/worktrees/attendance-export/docs/security/questionnaire-answers.md`
   — **written, not committed.** It is a new untracked file in the worktree. It needs
   your word to be committed, like everything else.
3. **Two release gates are mine to insist on, and neither is a code defect.** The
   `bench migrate` must land **before** the new code (an un-migrated option turns every
   download into a refusal), and the DTC checks G-R1, G-R2, G-R9 and H5 are still
   unanswered because I may not touch production.
4. **Three things are still with counsel** (the employee notice, indefinite retention of
   the audit row, and what we must put in writing about a file leaving our controls).
   None of them blocks the build. One of them — retention — is a one-line decision of
   yours that is still not recorded.

**What I did not do.** I ran no test and no migrate. I started no container. I read
source in the test engineer's own already-running container `attx-bench` twice, with
`grep` only, and wrote nothing. I did not touch `/Users/mac/hr-app`'s working tree
except to write my own two documents into the slice's docs folder, and to append the
amendment block to `01c`, which I own. No dev site, no production, no push.

---

## 1 · Every SEC and PRIV requirement, marked

Where a requirement was changed by a decision of yours after `01c` was written, the
change is named. `01c` now carries those five amendments at its end (Q-16, done today).

### Security

| # | Requirement | Verdict | The mechanism in the diff | The test that keeps it |
|---|---|---|---|---|
| **SEC-1** | One row-builder, not two | **Met** | `attendance_export.py` holds **no** `get_all`, no `frappe.db.sql`, no `frappe.qb`, no `frappe.db.get*` — **proven** by my own grep of the module; the only `get_doc` is the audit insert. Rows come from one `team_days(...)` call | `test_the_module_reads_no_table_of_its_own_AC1`, `test_the_one_get_doc_is_the_audit_insert_AC1` (source-reading), plus the behavioural set-equality tests over 10 filter states × 2 orders. Break-tests V1-V6 watched red |
| **SEC-2** | Never wider than the caller's entitlement | **Met** | No scope logic of its own; the fence is `permitted_employee_filters` inside `team_days` | `TestWhoGetsWhat` (store / company HR / central / Administrator / manager / plain), `TestScopeEdges` incl. two companies sharing a branch name. **The fixture inserts real submitted Attendance rows and every test asserts a non-empty control file first** — the single thing I asked for hardest in `01c`, and it was done. Breaks V10, V12g watched red |
| **SEC-3** | An employee with no branch is outside a branch-limited file | **Met** | Same fence (branch arm) | `test_a_store_hr_login_gets_their_own_store_only_AC9_AC10`: `no_branch` absent from the store file, present and labelled `No branch set` in the wide file. Break V12g (branch arm removed) watched red |
| **SEC-4** | A named person cannot step outside the scope | **Met** | `team_days`' own `_subject` refusal, inherited | `test_a_named_person_outside_the_scope_is_refused_AC14`, plus a named person with no branch refused to a branch login |
| **SEC-5** | Role gate on the server; the three guard tests ship | **Met** | `_export_standing()` in `attendance_correction.py` — three tests, every call, cached nowhere: an HR role or System Manager; `_may_review()`; `permitted_companies()` non-empty. Refusal goes through `access.refuse()` | Guest refused **over real HTTP** with no row; manager and plain employee refused and `team_days` never called; **each gate proven to refuse on its own** (V13, V14). `test_a_refusal_lands_in_the_security_file_AC19` reads the handler's own bytes — the ALV-391 lesson applied |
| **SEC-6** | POST only; no filter in a URL | **Met** | `@frappe.whitelist(methods=["POST"])` | Over HTTP: a GET is 403/405 and builds nothing; a POST succeeds and carries `no-store` |
| **SEC-7** | Nothing written to disk, no new copy kept | **Met** | CSV built in `io.StringIO` and returned. **Proven** by grep: no `open(`, no `tempfile`, no `save_file`, no `attach`, no `is_private`, no cache or Redis write in the module. The browser side reuses `mpfSaveDoc`, a Blob URL revoked after 10 s | `TestNothingIsKept`: the site's `public/files` and `private/files` unchanged and no Redis string holds a row. Breaks V15 (copy to Redis) and V16 (write to `private/files`) watched red |
| **SEC-8** | No `ignore_permissions` on a read path | **Met** | Exactly one in the module, on the audit insert — the one exception `01c` named in advance | `test_ignore_permissions_only_on_the_insert_AC25`. The repo ceiling test `test_sec16_ignore_permissions_does_not_grow` names `positions_profile.py`, **not** this module |
| **SEC-9** | Rate limited, per person | **Met**, amended by you | `_limited(SELF_KEY, "user", limit=10, window=600)`. **Amended by D-3, 8 Dec:** a limiter refusal writes **no** audit row, because it refuses before the function body | The limit tuple is pinned; over HTTP ten calls pass and the eleventh is 429 with no row; proven per user (a second person's first call still works). Break V12c |
| **SEC-10** | Date cap on the server, in words | **Met** | Inherited: `team_days` throws "Please choose a period of three months or less." at 93 days. The export adds no cap of its own | 92 passes, 93 refuses; break B8 (engineer's). One note below in findings: the audit **word** for that outcome rests on a string comparison |
| **SEC-11** | Every text cell written so a spreadsheet will not run it | **Met**, with one named hole | `_cell()` → `escape_formula_injection` on **all 16 cells**, then line breaks become spaces. Triggers are `=`, `+`, `-`, `@`, tab, carriage return — **proven**, read `frappe/utils/csvutils.py` in `attx-bench`, 9 Dec | All 11 text columns tested with each trigger, end to end through the writer; a real Employee named `=HYPERLINK(...)` and a branch `=1+1`. Break V7 watched red. The hole (a leading **line feed**) is finding 3 below, P4 |
| **SEC-12** | Exactly the agreed columns, and nothing else | **Met**, amended by you | **16 columns** since Q-6 (Record ID **and** Employee number). The writer names all 16 explicitly; nothing iterates a row dict | Header equality, a structural test that the writer names every column, a drift test that both sides agree, and `test_nothing_it_must_not_carry_AC37` — which asserts the file is non-empty and then that `designation`, already present in `team_days`' rows, is absent. Break B2 |

### Privacy

| # | Requirement | Verdict | The mechanism in the diff | The test that keeps it |
|---|---|---|---|---|
| **PRIV-1** | A durable row, written **first**; refuse if it cannot be written | **Met**, amended by D-3 | `_write_audit_first()` → `_insert()` → `frappe.db.commit()`, then `_csv()`. A failed insert logs the exception **name only** and throws a plain sentence | `test_the_row_is_written_before_the_file_is_built_and_a_failed_write_refuses_AC28` uses a spy to count rows at the moment the file is built (1), then makes the insert fail and asserts the writer was **never called** and no row remains. Breaks V12a (row after file), V12b (failure swallowed) and V12j (insert without commit) all watched red |
| **PRIV-2** | The record names no employee | **Met** | `_reference()` writes outcome, period, row count, read time, chip, `person=yes|no`, scope, and the branch and department names clipped to 140 characters. Never an employee id or name | The row's `reference_name` is asserted not to contain the employee id, the employee name or the payroll number; a 120-character branch name still produces ≤ 140 characters and does not turn the button into a refusal |
| **PRIV-3** | What the screen promises matches what is recorded | **Partial — the control is real, the pin is missing** | The screen says `downloads are logged` (`portal.js:18920`, **proven**) with a Hindi row in `hi.csv` (**proven**). The mechanism shipped **is** the durable row, so the sentence is true as written | **No test ties the sentence to the mechanism** (AC-70's pin is not written). The test engineer did check by script that all 19 new strings have a Hindi row with matching placeholders. Finding 5 below, P3 |
| **PRIV-4** | No person's name in the file name | **Met** | `_filename()`: period, branch, department, chip, the token `1-person`, timestamp; `[^A-Za-z0-9]+` stripped | `test_the_file_name_names_nobody_AC42` |
| **PRIV-5** | How long the audit row is kept | **Partial — the control matches the recommendation; the decision is still not recorded** | No purge job, no setting, exactly as recommended | `test_no_job_deletes_the_rows_AC33` asserts no scheduler entry mentions the module; the test engineer also grepped app code for a delete over this log and found none. **What is missing is your word:** Q-4 carries the analyst's "yes, as for joiner exports", and `00-decisions.md` does not record it as decided. Counsel question (b) is also unanswered |
| **PRIV-6** | What the employee is told; what we tell the customer | **Met for the paragraph, as of today; the employee notice remains deliberately unbuilt** | The paragraph is now written (`docs/security/questionnaire-answers.md` in the worktree, untracked). No employee notice screen, as recommended — there is no notice registry to hang one on (`compliance-feature-map.md` A7 and G1 are still `?`) | A document, so no automated test. **I wrote it, so it needs one independent read** (see §0.1). Counsel questions (a) and (c) still open |

**Score: 12 of 12 SEC met. 4 of 6 PRIV met, 2 partial. Nothing not met.**

---

## 2 · The seven things you asked me to be sceptical about

### 2.1 The audit row is the whole legal case

**What it records** (**proven**, read `_insert` and `_reference`): the DocType is
`Alvoraa Photo Access Log`, `source = "Attendance export"`, `viewed_by` the login,
`viewed_at`, `viewed_on_date`, and one ≤ 140-character `reference_name` holding the
outcome word, the period, the row count, the read time in milliseconds, the chip,
`person=yes|no`, the scope ("1 companies" or "3 branches") and the branch and department
names if given. `employee` and `company` are left **empty on purpose**.

**Is it rich enough to reconstruct the event in a grievance a year later?** Yes for the
question that is actually asked — *did someone take my store's attendance, and who* —
because the period, the filters, the scope and the row count are there. It cannot answer
*was my row in that file*, by design (PRIV-2). That is the right trade and it should be
said out loud to a customer, so I said it in the paragraph.

**Can anything but a real export write one?** The DocType grants **no** `create` to any
role (**proven**, read the JSON's `permissions`: only System Manager and HR Manager, and
only `read`, `report`, `export`). So no Desk form, no `/api/resource` POST, no import can
make one. `_insert` is module-private and is called from exactly two places, both inside
the one whitelisted endpoint (**proven** by grep). The one caveat: a tenant that added
its own `Custom DocPerm` row granting `create` would change this — **not checked**, and
it is in the DTC gate below.

**Does the `company` fix really close the leak?** **Yes — proven in code, and tested.**
The row filter is `photo_log_query_conditions` (`register_notice.py`), reached through
`hooks.py`. For a row with no `employee` it shows the row only when
`company in permitted_companies(user)`. An **empty** company is in nobody's list, so a
company HR Manager's list cannot contain it. The single-record path
(`notice_has_permission`) says the same in one line: for a row with no employee,
`System Manager` → yes, otherwise `bool(doc.company) and doc.company in
permitted_companies(user)` → an empty company is falsy → **no**. And a central HR login
(no company entitlement) gets `1=0` from `_scope_sql`, so they see no rows at all. The
test `test_only_system_manager_can_read_the_rows_AC32` proves all four non-admin callers
get an empty list **and** cannot open the row by name. Before the fix, Frappe filled
`company` from the caller's default and that company's HR Manager could have listed who
exported what; the break-test V12e shows the test catches a regression.

**DTC specifically (ALV-597): could one of DTC's own roles list these rows?**
**My answer: no, not unless that role's holder also holds System Manager — inferred,
strongly, from two independent gates in the code; one input is not checked.**

- Gate one: the shipped permissions give `read` to System Manager and HR Manager only.
  But **Frappe ignores every shipped row for a DocType as soon as one `Custom DocPerm`
  row exists for it**, and DTC is the only live tenant with such rows. Whether DTC has
  one on `Alvoraa Photo Access Log` is **not checked** — production wall. My memory note
  of 7 Dec 2026 proves only that DTC's custom rows on the **joiner** DocType are the only
  ones on *that* DocType, and that `Payroll team` holds 177 rows across many DocTypes.
- Gate two, and this is the one that holds either way: the row filter above applies to
  **every** user except System Manager, whatever role rows they hold, because it keys on
  `permitted_employee_filters` and `permitted_companies`, not on roles. A row with an
  empty `employee` **and** an empty `company` is refused to all of them. `HR Data Officer`
  and `Payroll team` would therefore see nothing even with `read` granted.
- The residue: Frappe applies that filter on `get_list`, the report view and the Desk
  list export (**inferred** — it is `reportview`'s standard path; I did not read Frappe's
  `reportview.py` this session). A **Query Report with raw SQL** would bypass it, and
  writing one needs System Manager or Script Manager.

So H5 in the test report stays a human check, and I would widen it by one question:
**does DTC hold any `Custom DocPerm` row on `Alvoraa Photo Access Log`, and does any
non-administrator role there hold System Manager?**

### 2.2 PRIV-3 — real in the code, or only on paper?

**Real in the code.** The promise is one string, `downloads are logged`, pushed into the
honesty line under the chips (`portal.js:18920`, **proven**), with a Hindi row
`हर डाउनलोड दर्ज होता है` (**proven**, `hi.csv`). The mechanism behind it is the durable
row, not a rotating log line, so the sentence is true today in both languages.

**What is missing is the pin, not the control.** `01c` asked for a test tying those words
to whichever mechanism shipped, precisely because the sentence is a claim about a control.
Without it, someone who later swaps the row for a log line leaves the sentence standing
and nothing goes red. That is **P3 debt, temporary**, removed by one small test. It is not
a blocker: both halves exist today and I have read both.

### 2.3 AC-23's second sentence — real exposure or a missing belt?

**A missing belt beside a working brace, and I recommend deleting the sentence rather
than building it.** Here is why, and it is a better reason than "both gates run first".

`team_days` sets `"everybody": bool(may_review)` and `_export_standing()` calls
`_may_review()` itself (**both proven**, read the two functions). So the reply's
`everybody` and the endpoint's second gate are **the same expression evaluated in the
same request**. Re-reading it from the reply would add a second source of truth for an
answer the endpoint already has — the exact shape SEC-1 exists to forbid. It would also
be dead code: the endpoint cannot reach the reply without having passed the gate.

**Owner: the analyst**, to drop the parenthetical from AC-23. P3, wording only.

### 2.4 The `central` branch of `_export_standing`

**Confirmed, by reading the code.** `if standing == "central": _refused(...)` is followed
by `if standing != "yes": _refused(...)`. Delete the first and the caller is still
refused, by the second, with the no-role sentence. The test engineer's break V12f says
the same: only the words changed.

**Does the distinction matter to me?** A little, and not as a defect. One line enforces
and one line chooses words; the words have their own tests (AC-78, AC-82) and the
enforcement has its own (V13, V14 — each gate refusing alone). What I would not accept is
the opposite arrangement, where the only test of a refusal is a test of its sentence. That
is not what we have. **P4:** one comment line above the `central` branch saying "this
chooses the words; the refusal is the line below" would stop a future reader deleting the
wrong one. Nothing more.

Worth recording as a good outcome of Q-5: the login that `01c` listed as residual risk R2
— HR Manager with no company entitlement, who sees every active employee on the screen —
**cannot make a file at all**. R2 is closed for the download. It remains true of the
screen, which this slice did not change.

### 2.5 Formula injection: the leading line feed

**Proven, and ranked P4 — I am not asking for a change.**

`escape_formula_injection` escapes a value that *starts with* one of `=`, `+`, `-`, `@`,
tab, carriage return (**proven**, `FORMULA_TRIGGER_CHARS` read in `attx-bench`). A line
**feed** is not in that list. `_cell()` escapes first and replaces line breaks second, so
`"\n=1+1"` becomes `" =1+1"` — a leading space, no apostrophe.

**Why it is P4 and not higher.** To exploit it an attacker needs (a) write access to an
Employee, Branch, Department, Shift or Company name on the tenant — which is an HR-level
right — and (b) to store a name whose **first** character is a line feed, which no screen
in this product encourages and which Frappe will usually strip on a Data field; and then
(c) the recipient's spreadsheet must treat a cell beginning with a space as a formula.
I believe Excel, LibreOffice and Google Sheets all treat it as text (**inferred** — I did
not test it in any spreadsheet). The blast radius is the recipient's own machine, not our
data.

**If anyone does want it closed:** it is one line in `_cell` — do the line-break
replacement first and strip leading whitespace before the guard. It belongs there and
nowhere else, and it does not need a requirement.

### 2.6 What leaves the system — plainly

**The file is the end of our control, and nothing in the product changes that.** Once the
CSV is in the browser it is on that device: a laptop, or a phone that may be shared
between shifts at a store. We cannot see it, change it, expire it or delete it. If it is
copied to WhatsApp we will not know. **We will not even know the download finished** — the
record says "made", which means *prepared*, and that word is explained in the customer
paragraph because a reviewer who reads "made" as "delivered" has been misled by us.

**Under DPDP.** The duties that bite here — purpose limitation, storage limitation,
reasonable safeguards, and notice — sit in the Act's sections 3 to 17 and in Rules 3 and
5 to 16, which commence about **13 May 2027** (re-checked 9 Dec 2026 against published
commentary on the November 2025 Rules; **I did not read the Gazette text**, and I am not
a lawyer). So: not yet enforceable, and nobody should tell a customer otherwise. What is
live today is the customer's contract, their own security questionnaire, and counsel's
standing rule that every export of personal data is logged — which this slice meets, for
the first time on this surface, with a record that does not rotate away.

**For retention, the honest sentence is this:** the only retention we can promise is the
retention of the **record of the download**, not of the file. The product has no way to
shorten, track or revoke a downloaded copy, and a retention schedule that claims to cover
it would be false. That is why the customer paragraph puts the file's retention squarely
in the customer's hands, as point 3 of their responsibilities.

**What needs a named human:** residual risk R1 below. It is already accepted by Surbhi
(D-A, 8 Dec 2026, knowing the shared-handset case). I am re-stating it rather than
treating it as settled scenery, because this is the first slice where the acceptance has
a *file* behind it instead of a screen.

### 2.7 `employee_number` and `company` travelling to exporters

**The gate is genuine. Proven, three ways.**

1. **One condition, one place.** `attendance_correction.py` adds the two fields to the
   `Employee` read only when `standing == "yes"`
   (`+ (["company", "employee_number"] if standing == "yes" else [])`). `standing` comes
   from `_export_standing()` — HR role **and** review right **and** a company limit.
2. **No other route in this slice's diff.** I grepped the portal app's Python (outside
   its tests) and `portal.js` for `employee_number`: it appears in `attendance_export.py` (reading the
   field it was given), in that one condition, and in `register_notice.py`, which is
   pre-existing, HR-gated and not touched here. The team page's own JavaScript never
   reads `employee_number` (**proven**: the two `employee_number` hits in `portal.js` are
   in the register-notice panel, `rn*`).
3. **A test proves the negative.** `test_the_two_new_columns_go_to_exporters_only_D4`
   asserts a line manager's reply **does** contain their report (the control) and does
   **not** contain either key, and that a store HR reply contains both for every person.
   Break V12d — sending them to everyone — was watched red.

**One honest wrinkle, and I am not asking for a fix.** The file is built on the server, so
the exporter's *browser* does not need those two fields, yet it receives them for every
person in the picker. That is wider than the screen needs. It is not an exposure — the
same person can download both columns in a file one click away — and removing it would
mean a second reply shape for one caller, which is more surface, not less. **Accepted
simplification, P4**, recorded here so nobody rediscovers it as a finding.

---

## 3 · Findings against the code

**No Blocker. No Major.** Ranked by how urgently you need to act.

| # | Level | P | Finding — actor, state, path, data | Where | What I recommend |
|---|---|---|---|---|---|
| 1 | Minor | P3 | **Any signed-in user can write rows into the audit table.** A plain employee, signed in, POSTing `export_team_days_csv` adds one `refused: no permission` row per call, up to 10 per 10 minutes per login (the limiter caps it). The rows are kept for ever (PRIV-5, no purge). No data is exposed; the cost is noise in the one table that carries the legal record of exports, and a table that grows from outside | `attendance_export.py` `_refused` → `_record`; proven by the engineer's HTTP test, which asserts a plain employee "leaves one row" | **Accept it in writing.** The refusal row is also the misuse signal — someone probing this endpoint is exactly what we want recorded. The `made` rows stay findable because `reference_name` starts with the outcome word. This is already Q-7 in the spec, whose answer column reads "Accept"; what is missing is that it is recorded as **your** acceptance, with a date |
| 2 | Minor | P3 | **PRIV-3's pin is not written.** The honesty line and the durable row agree today; nothing fails if the mechanism is later weakened and the sentence left standing | AC-70; `portal.js:18920`, `hi.csv` | One small test, as `01c` asked. Owner: test engineer. Temporary debt |
| 3 | Minor | P3 | **AC-23's second sentence is unbuildable without breaking SEC-1** (§2.3). Not an exposure | spec AC-23 | Drop the parenthetical from the spec. Owner: analyst |
| 4 | Minor | P3 | **PRIV-5's decision is not recorded.** The code does the right thing (no purge job) but `00-decisions.md` has no answer to Q-4, and counsel's question (b) is unanswered. A retention answer that lives only in a recommendation is the thing a reviewer finds missing a year later | Q-4 | One line from you: "attendance-export audit rows are kept indefinitely, as for joiner exports, 19 Nov 2026." Then counsel on lawfulness |
| 5 | Minor | P4 | **The audit *word* for a too-long period rests on a string comparison.** `str(e) == _("Please choose a period of three months or less.")`; if `team_days`' sentence is ever reworded the row says `refused: invalid request` instead of `refused: too long`. Safety is unaffected — the refusal comes from `team_days` either way | `attendance_export.py`, the `except frappe.ValidationError` arm | Leave it. Worth one comment so a future editor of that sentence knows. Owner: engineer, if touched |
| 6 | Minor | P4 | **A cell starting with a line feed is not formula-guarded** (§2.5) | `_cell`, and Frappe's trigger list | Leave it. One line if ever wanted |
| 7 | Minor | P4 | **The `central` refusal is one enforcing line plus one wording line** (§2.4) | `_export_standing` call site | One comment line |
| 8 | Minor | P4 | **The exporter's browser receives `employee_number` and `company` it never displays** (§2.7) | `attendance_correction.py` people read | Leave it. Accepted simplification |

### The opposite failure — did the slice grow surface it did not need?

I checked for this specifically, because an unneeded copy or route is a security finding
in its own right. **Proven** by reading the diff (11 files: 5 source, 4 test, `hi.csv`, the DOM test
runner) and grepping the new module:

- **One** new whitelisted endpoint, POST only, no `allow_guest`. No new page, no new
  route, no new DocType, no new field, no new job, no new hook, no cache, no new
  dependency. The audit DocType gained **one** `Select` option, appended last; the
  existing 11 are byte-identical.
- No new copy of personal data anywhere: nothing on disk, nothing in Redis, nothing in a
  new table, nothing in a log line. The browser holds a Blob for the save and revokes the
  URL after 10 seconds, using the existing helper rather than a new one.
- No model, no prompt, no outbound network call. The EU AI Act is not engaged.

That is rung 4 of the ladder (new code) with every cheaper rung genuinely unavailable —
there is no configuration or customisation that produces a scoped CSV — and the audit row
is rung 3 (reuse an existing DocType) rather than a new one. I agree with both choices.

---

## 4 · Compliance verification

| Obligation | Date I last checked it | Does this slice meet it? |
|---|---|---|
| **Counsel's standing rule: every export of personal data is logged** (memory `legal-joiner-form-rules-2026-10`, `counsel-answers-nov24`) | rule unchanged; read 9 Dec 2026 | **Yes, and better than the precedent.** One durable row, written and committed before any data leaves, refusing the file if it cannot be written. Proven in code and by a break-test |
| **Surbhi, 19 Nov 2026: "no export through the product without a record"** | 9 Dec 2026 | **Yes.** Same shape as the joiner export she approved |
| **CERT-In Directions 2022 §3 — ICT logs for a rolling 180 days** | baseline §3 is **24 Aug 2026, 107 days old — stale by our own rule.** I did **not** re-verify the primary text in this run | **Improved, not evidenced.** A DocType row does not rotate, so the 2.1 MB rotating-file problem no longer applies to exports. Log residency (everything runs in France, baseline §3a) is unchanged by this slice and remains an open gap elsewhere |
| **DPDP Act 2023 — purpose limitation, storage limitation, safeguards, notice (ss.3-17; Rules 3, 5-16)** | commencement re-checked **9 Dec 2026** against published commentary on the Nov 2025 Rules: about **13 May 2027**. Gazette text not read. I am not a lawyer | **Designed to it, not yet subject to it.** Scope enforced, 16 columns and no more, a record of every download, no new collection. **Must not be described to a customer as an enforceable DPDP duty today** |
| **Code on Wages / payroll law** | baseline, 4 Dec 2026 | **Not engaged.** No money in the file — proven by the negative content test |
| **EU AI Act** | baseline §6 | **Not engaged.** No model, no prompt, no inference |

---

## 5 · Residual risk — named, owned, dated

| # | What remains | Label | Who accepts it | Date |
|---|---|---|---|---|
| **R1** | **A downloaded file is outside every control we have, for ever**, including a copy on a shared frontline handset. Bounded by the role gate, the company and branch fence, the 16-column limit and the durable row. Prevented by nothing | Intentional trade-off | **Surbhi** (D-A, 8 Dec 2026, and brief §13) — **re-affirmation asked for now that the artefact is a file, not a screen** | 9 Dec 2026 |
| **R2** | *Closed.* The HR login with no company entitlement can see every active employee on the screen but **cannot download** (Q-5). Still true of the screen, which this slice did not change | — | closed by Surbhi, 8 Dec 2026 | 9 Dec 2026 |
| **R3** | A tenant role holding `submit` on Attendance Request with no HR role reaches the **screen**; the export's first gate keeps it off the **file** | Temporary debt — removed by the DTC check G-R2 | Surbhi, 31 Oct 2026; re-check before release | 9 Dec 2026 |
| **R4** | Any signed-in user can add refusal rows to the audit table, 10 per 10 minutes, kept for ever (finding 1) | Intentional trade-off **once you have said so** | Surbhi — **not yet recorded** (Q-7) | open |
| **R5** | Indefinite retention of a row naming an HR user's actions, with no purge job | Temporary debt — removed by your Q-4 line and counsel's answer (b) | Surbhi for the product, counsel for lawfulness | open |
| **R6** | The Desk export of Attendance remains a second door, recorded only by Frappe's own `Access Log`. At DTC, `Payroll team` holds `export` on Attendance and Employee Checkin **on purpose** — it is how their payroll is done | Intentional trade-off | Surbhi, 7 Dec 2026 | 9 Dec 2026 |
| **R7** | The baseline's CERT-In section is 107 days old and I relied on it here | Temporary debt — **mine** | Me, to clear by a primary-source re-read | open |
| **R8** | Branch is the person's branch today, not on the day; leavers are absent; the file is a snapshot. Said on screen, not fixed | Intentional trade-off | Surbhi, brief §6 | 9 Dec 2026 |

**Nothing here is dangerous debt.** If PRIV-1 had shipped as a rotating log line I would
have escalated instead of filling in a table. It did not.

---

## 6 · What must happen before this reaches a customer (my gates only)

1. **The migrate lands before the code.** An un-migrated `source` option makes the audit
   insert fail, and because the row is written first, **every** download becomes a
   refusal. That is the right direction to fail, and it is still an outage of the
   feature. DevOps owns the ordering; I am naming the consequence. Nobody has run a
   migrate on a site that **already has** the DocType — **not checked**.
2. **The DTC questions** G-R1 (how many hold `HR User` without `HR Manager`), G-R2 (has
   any custom role gained `submit` on Attendance Request), G-R9 (did DTC ever set company
   User Permissions — if not, **every** HR login there is "central" and none of them can
   download), and **H5 widened**: does DTC hold any `Custom DocPerm` row on
   `Alvoraa Photo Access Log`, and does any non-administrator role there hold System
   Manager? **I may not probe production**; these need you or the analyst.
3. **One independent read of the customer paragraph I wrote** (§0.1).
4. **Your line on Q-4** (retention) and **Q-7** (refusal rows), so R4 and R5 have a name
   and a date.
5. **Counsel's three questions** from `01c` PRIV-6 — unchanged, still not blocking the
   build, blocking only what we put in writing to a customer.

---

## 7 · What I could not check, and the access I would need

| What | Why not | What would settle it |
|---|---|---|
| DTC's permission rows on the audit DocType, its `HR User` count, its company User Permissions | Production wall. No DTC data on any bench I may touch | A read-only read of the tenant's `Custom DocPerm` and `User Permission` rows, by you or the analyst |
| That Frappe applies `permission_query_conditions` to a Desk **list export** | I did not read `frappe/desk/reportview.py` this session | Ten minutes reading that file, or one export attempt as an HR Manager on a bench |
| Whether a spreadsheet runs `" =1+1"` | No spreadsheet | Someone opening the sample file in the Excel version DTC uses (test report H3) |
| A migrate onto a site that already has the DocType | I ran no migrate | The release step, or a bench run by the engineer |
| Anything in a browser — phone, zoom, contrast, the Hindi wording | I ran nothing in a browser | The human cases H1-H4 in the test report |
| Behaviour at DTC scale (about 46,000 rows) | The largest set anyone has exported is 2,117 rows | DevOps' timing run; it is their item, not mine |
| The primary text of the CERT-In directions | I re-checked only the DPDP commencement date, and only against commentary | A primary-source re-read of the baseline — R7, my debt |

---

## 8 · Subtract pass

I read this review again asking only what I could delete. **Removed:**

- **A new SEC requirement for the refusal-row flood.** It is already Q-7 with an answer
  column; raising it as a requirement would make the list look thorough and change
  nothing. It is finding 1 and risk R4 instead.
- **A requirement to close the line-feed formula hole.** P4 note, one line if ever wanted.
- **A requirement to strip the two extra fields from the browser reply.** The fix is more
  surface than the problem.
- **A second audit-reading surface.** System Manager already has the Desk list and report.
- **A re-derivation of the engineer's and test engineer's proofs.** I read their tests and
  checked the three claims I most doubted (the `company` fix, the `employee_number` gate,
  the formula trigger list) against the source myself, and said which.
- **My own first draft of a DPIA for this slice.** It would be a new document for a
  feature whose processing is a narrower copy of a screen that already exists, and whose
  risks are fully stated here. If the employee-notice answer from counsel changes that,
  the DPIA belongs to the notice, not to the download.

**Kept:** every row in §1, because each marks a requirement I wrote and someone will be
asked to prove; and §2, because each of the seven answers was a doubt that had to be
settled in the code rather than in a sentence.
