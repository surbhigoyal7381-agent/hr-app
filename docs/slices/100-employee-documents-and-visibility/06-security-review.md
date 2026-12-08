---
slice: 100-employee-documents-and-visibility
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-08
ticket: ALV-585
risk_tier: 1
verdict: Ship-with-fixes
---

# 100 · Security and privacy review

**Verdict: Ship-with-fixes.** No P0. Nothing I found is a Blocker. Every `SEC` and
`PRIV` requirement from `01c` is marked below, with the mechanism and the test. Eight
items are P2 — fix before release or accept in writing, with a name and a date. Three of
them are release checks, not code.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`,
branch `alv585-employee-documents` at **`34b6e71e500cbf903a21933503604b49fdf6962c`**.
Merge base with `origin/dev`: `0d4200801e18baee4e39149e47b3f7d46138931e`. Frappe's own
source was read **read-only** inside `e2e603-bench` (another session's dev container),
which runs **Frappe 16.35.0** — the version production pins — on our own image (it carries
`ALVORAA PATCH 078`). I did not touch `alv585-bench`, as instructed. I ran nothing against
dev or production and queried no production data.

**Labels.** **Proven** = I read that file and line, or ran it and read the output.
**Inferred** = follows from what I read. **Not checked** = I could not or did not.

**I approve nothing and I do not decide points of law.** I am not a lawyer.

**Declaration.** I wrote `01c`, so I am marking my own requirements. Where a judgement is
mine on both sides I say so. The three places where that matters most — SEC-2's shape,
PRIV-10's wording rule and PRIV-11's "no second copy" — are flagged inline and want a
second pair of eyes.

---

## 0 · Read this first — five things, in order

### 0.1 The open question I was asked: does a non-interactive login get the own-record row? **No. Proven.**

The ALV-249 own-record `User Permission` row is what closes an ordinary colleague.
`alvoraa_portal/own_record_permission.py` registers it on `on_login` (`hooks.py:27-30`),
on an `Employee` save (`:346`) and on a `User` save (`:421`), plus the one-off `run_once`.

Read in **Frappe 16.35.0**, `frappe/auth.py`:

| Route | What happens | Does `on_login` run? |
|---|---|---|
| Form or `/api/method/login` | `login()` → `post_login()` → `run_trigger("on_login")` (`:146, 169, 172`) | **Yes** |
| `Authorization: token key:secret` | `validate_auth_via_api_keys` → `validate_api_key_secret` → `frappe.set_user(user)` (`:695, 752-784`) | **No** |
| `Authorization: Basic …` | same function, same path | **No** |
| OAuth bearer token | `validate_oauth` → `frappe.set_user(...)` (`:660-693`) | **No** |

`validate_auth` (`:629`) never calls `LoginManager.login()`, so `post_login` and the
trigger are skipped entirely. The only other door is `auth_hooks`
(`validate_auth_via_hooks`, `:787`), and **neither of our apps registers one** — the entry
in `hrms/hrms/hooks.py:488` is commented out, and `alvoraa_portal` has none. Proven by
enumeration of both files.

**What this means, said carefully.** The row is a database row, not a per-session thing.
Once any of the four writers has made it, it stays. So the exposure is narrow and
specific, and it is **one account shape**:

> an enabled login that is the `user_id` of an Employee, holds **only** `Employee` /
> `Employee Self Service` (so `excluded_roles()` does not skip it), was created **after**
> `run_once` was run on that tenant, was linked by `frappe.db.set_value` without the
> account script's `sync_user` call, has **never** signed in interactively, and
> authenticates by API key or bearer token.

Such an account lists every `Employee` row its role permits, because the one row that
would have restricted it was never written.

**Does one exist?** **Not checked.** I do not probe production. The integration accounts I
know of are not at risk: `Biometric Sync` is one of the nine roles that read `Employee`
(D17 count), so `excluded_roles()` never gives those accounts a row and they already read
every employee by design (ALV-386).

**The smallest question that settles it** — one read-only count at DTC, in the shape D17
already allowed: *enabled Users with `api_key` set, who are the `user_id` of an Employee,
holding none of the nine Employee-reading roles.* If that count is 0, there is nothing to
build. If it is not 0, the cheapest fix is an `auth_hooks` entry calling the existing
`sync_user` — **not** a new mechanism. Owner: product owner, for the go-ahead on the count.

### 0.2 The agreed ALV-611 fix works. **Proven, with three conditions.**

The agreed shape is: give `Employee Document.remarks` and `document_number` a permission
level above 0, serve them only through the visibility choice, default off. The premise
nobody had checked was whether Frappe applies field permission levels to **child-table**
rows. It does.

`frappe/model/document.py:956-985`, `apply_fieldlevel_read_permissions`: after handling
the parent's own fields it loops `self.meta.get_table_fields(include_computed=True)`, reads
each child doctype's meta, and for any child field whose `permlevel` is not in the
caller's access it calls `delattr` on **every child row** (`:978-983`). All three routes
the test engineer proved ALV-611 through call it:

| Route | Where it applies the levels |
|---|---|
| `/api/resource/Employee/<id>` | `frappe/api/v1.py:81`, `frappe/api/v2.py:67` |
| `frappe.client.get` | `frappe/client.py:115` |
| `frappe.desk.form.load.getdoc` | `frappe/desk/form/load.py:47` |

**Three conditions, or the fix will disappoint.**

1. **The level is granted on `Employee`, not on the child table.** `has_access_to` comes
   from `self.get_permlevel_access("read")` — the parent's. `Employee Document` is
   `istable: 1` with an **empty** `permissions` array and all **sixteen** fields at
   permlevel 0 (proven, I read the JSON at HEAD). So the row that grants the level belongs
   in `employee_field_rights.py`, and ALV-215's rule applies: `apply()` only ever moves a
   level towards **fewer** readers, so the level has to be right the first time.
2. **It closes those three routes and nothing else.** `frappe.db.get_value` and the query
   builder apply no permission at all (`01c` §0.1, still true at HEAD — both readers still
   call `get_value`). Any future reader that selects those two fields directly would be
   unaffected.
3. **It will not break the employee's own screen.** `get_my_documents` reads them with
   `frappe.get_all` (`hr_api.py:4172-4176`), which ignores permissions. Proven.

**Add two fields to that fix.** This slice put **`earlier_copies`** and
**`last_chased_on`** on the same child table at permlevel 0 (proven, the DocType JSON).
So a manager above a person now also reads the internal `File` names of her replaced
documents and whether she is being chased. The bytes are safe — the `File` rows are
unreadable (§0.3) and `open_earlier_copy` is HR-only — but these are two new level-0 fields
on a table that, since 8 December, is known to be readable up the reporting chain. They
should go up with `remarks` and `document_number`, in the same change.

### 0.3 SEC-1's door is sound at the framework level, and stronger than `01c` asked

I did not take this from the implementation notes. `store_a_copy`
(`employee_documents.py:41-66`) writes a **private** `File`, attached to nothing, and resets
`owner` to `Administrator` after the insert. Read in Frappe 16.35.0:

- **Document reads** — `frappe/core/doctype/file/file.py:1011-1048`: Administrator passes;
  a public file passes; the **owner** passes; an explicit share passes; an **attached**
  file defers to the parent. Our copy is none of those, so the function reaches
  `return False`. And `frappe/hooks.py:147` registers that function as the `File`
  `has_permission` hook, so it runs on every ORM and REST read — and
  `frappe/permissions.py:483-500` calls **every** registered hook and refuses on the first
  falsy one, so our own `file_has_permission` cannot grant anything back.
- **List reads** — `file.py:1050-1091` is registered at `frappe/hooks.py:129`. For a system
  user the only clause that could match an unattached file is
  `attached_to_doctype IS NULL AND owner = <the user>`. The owner is Administrator, so
  **no non-Administrator can even list the copy**. That is better than SEC-1 asked for.
- **The byte route** — `/private/files/...` ends at `File.is_downloadable()` →
  `has_permission(self, "read")` (`file.py:914-915`), the same refusal.

**The one honest exception, and it is not new.** `find_file_by_url`
(`frappe/core/doctype/file/utils.py:452-465`) loops over **every** `File` row sharing that
address and serves the bytes if **any one** of them is downloadable. A copy shares its
address with the joiner invite's own file (content hash), so until that invite's files are
deleted, anyone who may read the invite — HR Manager **and HR User** — can fetch the bytes
by pasting the URL. The engineer measured exactly this (Finding 1) and the release
sequencing requirement in `03` handles it. It matters for one sentence only:

> **Do not write "only an HR Manager or a System Manager can reach a copied document."**
> The true sentence is: *"Only an HR Manager or a System Manager can open a copied document
> through the product. Until an invite's own files are deleted, an HR User who can read
> that invite can still fetch the same bytes by their address."*

DTC's three held invites keep that window open for as long as the holds stand. **P2,
wording and sequencing, not code.**

### 0.4 Four new log lines are discarded on a production site, and one of them is Part C's only output

`frappe/utils/logger.py:12-13` sets `default_log_level = WARNING if frappe._dev_server else
ERROR`, and `:80` is `logger.setLevel(frappe.log_level or default_log_level)`. This
repository's own record (slice 083's brief, four separate lines) says `log_level` **cannot
be set** — it is read from no config. So on a customer site every `logger("alvoraa").info`
and `.warning` call writes nothing.

The slice adds four (enumerated from the diff):

| Line | Where | Consequence |
|---|---|---|
| `employee documents past retention: N employee(s), nothing deleted` | `joiner_housekeeping.py:115` | **Part C's only output** |
| `employee documents retention count skipped: the setting could not be read` | `:118` | the fail-closed path is silent |
| `employee documents job: N expired, N reminded` | `employee_documents.py` | the expiry job is silent |
| `document reminder: N employee(s) reminded` | same | the chase is silent |

`run_daily` returns its counts to the scheduler, which discards them (`:61-87`). So
**PRIV-5 as shipped cannot be observed on a customer site at all** — see PRIV-5 below.
This does **not** weaken SEC-10: the audit control there is a database row, not a log line.

### 0.5 ALV-612 confirmed, and extended to the third app

The brief asked me to check the sibling pattern everywhere. I enumerated all three apps
rather than trusting the note:

| App | `permission_query_conditions` | `has_permission` | Query-only (the hole) |
|---|---|---|---|
| `alvoraa_portal` | 11 | 14 | **none** |
| `alvoraa_goals` | 6 | 6 | **none** |
| `hrms` | 11 | 8 | **three** |

The three are `Policy Acknowledgement`, `PMS Business Goal`, `PMS Calibration Session`
(`hrms/hrms/hooks.py:158, 160, 163`). I also ruled out the obvious cover: the one
`has_permission` in `alvoraa_policy_library/access.py:105` says in its own docstring it is
for **Policy Document**, and `hooks.py:310`'s `PMS Business Goal` entry is `doc_events`, not
permissions. So **ALV-612 stands, at three doctypes, and `alvoraa_goals` is clean.** Out of
scope for this slice; it should not stay unowned.

---

## 1 · Every SEC requirement

| # | Verdict | Mechanism (proven at HEAD) | Test |
|---|---|---|---|
| **SEC-1** · one logged door | **Met**, one scoped exception | `store_a_copy` + Frappe's own File gate and list scope (§0.3) + the endpoint's five checks in order (`employee_documents_read.py:163-192`) + `file_has_permission` delete veto | `test_slice100_sec1_*` (3), `TestTheDoor`, the HTTP suite. Exception in §0.3 → **P2 wording** |
| **SEC-2** · a tick must not show what the rest hides | **Met by exclusion, not as written** | Both readers still use `frappe.db.get_value`, so they still honour no level. **But neither allow-list holds a level-1 or level-3 name** — enumerated: `MANAGER_SEES_FIELDS` 8 names, `POSITIONS_PROFILE_FIELDS` 14, intersection with the 13 level-1 and 9 level-3 names is empty; all 13 level-1 names sit in `NEVER` | `..._the_locked_names_are_pinned_to_level_1_and_the_private_ones_are_not`; `..._a_locked_name_written_straight_into_the_setting_reaches_nothing`, break-tested with real pay, bank and PAN values. **Temporary debt:** the reader is still the wrong shape; the allow-list is the only thing holding |
| **SEC-3** · fail closed on a level-1 tick | **Met** | `LOCKED_FIELDS = ("ctc","pan_number","bank_ac_no")` refused by name with D21's words; nothing saved | `..._the_three_locked_names_are_refused_by_name_and_nothing_is_saved` |
| **SEC-4** · two keys, two refusals, two records | **Met**, as amended by D25/D26 | `VISIBILITY_KEYS` is exactly the two; `may_change_access_key` (`settings.py:480-487`); the `Version` row is written in the same transaction as `set_default` (`:709-718`) | `..._the_two_keys_are_independent`, `test_slice_100_d25` 1-4 over real HTTP |
| **SEC-5** · the reader intersects again | **Met** | `people_fields.allowed()` at the setter and at both readers (`leaver_report.py:85`, `positions_profile.py:68`); the two false sentences are gone (AC-68) | break-tested: a locked name written straight into `DefaultValue` reaches nothing |
| **SEC-6** · the confirm names the person **and** the documents | **Met** | `what_will_be_copied` returns name, designation, branch, joining date and document **types** — no address, no bytes, no file name — and requires `write` on the invite **and** on that Employee (`joiner_to_employee.py:148-175`). D28's dialog lines built | `..._the_confirm_read_names_types_and_returns_no_address`; **I ran** `joiner_dialog_100_test.js`: **18 passed, 0 failed** |
| **SEC-7** · one named role set, in code | **Met** | `HR_ROLES = ("System Manager", "HR Manager")` (`employee_documents.py:23`) — D20. One constant, used by the reader, `open_earlier_copy`, `remove_employee_document` and the `can_remove` flag, which is a flag and re-checked server-side | `..._employee_cannot_delete_a_document_file_but_hr_can`, `..._ac115_*` |
| **SEC-8** · we do not claim a payroll restriction | **Met** | No shipped text claims one | the round-2 string test. **A3 is still unverified** — the gap stands and must never appear in a questionnaire |
| **SEC-9** · bulk download and export | **Met for the five routes named** | `zip_files` System-Manager-only under **both** of Frappe's names (`hooks.py:1062-1064`); the copy is unlistable in the `File` list (§0.3); `Employee Self Service` still loses `share` and `export` on `Employee` on every migrate (`employee_field_rights.py:176-179`); one file per request, 60/hour/user | `..._zip_files_*` (both names), `..._sec9_*`. **AC-37 is a human release check, not run** |
| **SEC-10** · every read writes a row | **Met** | Access-log row: who, when, whose, which **type** — never a value, never the URL. **Stronger than specified for private details:** `log_private_read` returns False and the caller drops the private fields (`positions_profile.py:94-119`, `leaver_report.py:89-96`) | `..._the_hr_reader_serves_the_bytes_to_hr_logs_it_and_refuses_everyone_else`, `..._if_the_log_cannot_be_written_the_private_detail_is_withheld`. §0.4 does not weaken this: the control is the row |
| **SEC-11** · D12 on the server | **Met** | One rule, `employee_can_act` (`employee_documents.py:29-38`), enforced inside `attach_document` (`:279-283`) **and** `send_my_document` (`hr_api.py:4265-4267`), with a `for_update` row lock. The employee can never delete, in any state | `..._only_open_statuses_can_be_replaced_on_the_server`, `test_slice_100_ac86` 20-row truth table, break-tested |
| **SEC-12** · own record only | **Met** | `send_my_document` takes **no** `file_url`, checks `parent == emp.name`, decodes and type-sniffs before storing, 5 MB, 10/hour. And now proven at the framework level: Frappe refuses a private unattached file to any non-owner (§0.3) | `..._ac95_generic_upload_file_cannot_attach_to_another_employee`, `..._someone_elses_row_is_refused` |
| **SEC-13** · no new surface | **Met — I verified this myself at HEAD** | `git diff 0d420080 HEAD -- '*.py' \| grep allow_guest` → **no lines added or removed**. Seven new whitelisted endpoints: `open_earlier_copy`, `remove_employee_document`, `open_my_document`, `zip_files`, `send_my_document`, `what_will_be_copied`, `get_visibility_warning`. I read all seven: none returns a file address. No new role, no app installed, no self sign-up | the diff scan |
| **SEC-14** · the Positions image tick keeps the five checks | **Partial** | The five checks are intact and in order, scope **before** the ticked-type check. Both D26 doors go through one stored key, so they cannot disagree | `test_slice_100_d26` (6, incl. real HTTP refusals). **The gap is the detection — see F3 below** |

---

## 2 · Every PRIV requirement

| # | Verdict | Mechanism (proven at HEAD) | Test |
|---|---|---|---|
| **PRIV-1** · class, purpose, retention before it ships | **Partial** | A blank `category` is sensitive in both places (`people_settings.py:154, 263`), break-tested. **But three new fields are not in `01c` §3's inventory:** `reason` (HR-only, on the access log, kept as the other rows are), `earlier_copies` and `last_chased_on` (both child-table, level 0, and §0.2 shows they are readable up the chain) | `..._priv1_*`. **P2: add the three rows, and take the two child fields up with the ALV-611 fix** |
| **PRIV-2** · unmasked, and we say what it costs | **Met in the product. Still blocked in compliance** | **Verified by running it**: I executed the round-3 rule against the three shipped files at HEAD — `portal.js`, `alvoraa_joiner_submission.js`, `joining.html` → **0 hits**, and the slice 079 advice is still shipped. Then I planted five claims; it refused all five, including one placed beside D29's permitted sentence | `..._priv2_ac17_ac75_*`. See F7 on D29 |
| **PRIV-3** · the record of the choice | **Met, and better than specified** | The `Version` row carries key, old, new, owner, creation **plus** `private_added`, `warning_version` (`"100-1"`) and `audience`, **counted on the server and never taken from the browser** (`settings.py:690-707`). AC-51 recount fails closed, including when no number is sent | `..._the_private_names_must_be_warned_for_and_the_record_holds_the_audience`. **It proves she was shown a sentence. It is not consent, and nothing may say it is** |
| **PRIV-4** · the warning names its audience and number | **Met** | Two panels, two audiences; the figure is the server's with the roles; the Positions reach is printed as "up to N" (an upper bound, honestly) and dropped past 100 readers; "This is not a lock." | **I ran** `portal_visibility_100_test.js`: **76 passed, 0 failed** |
| **PRIV-5** · one setting, 5 years from exit, count only | **Partial — the code is right and the result is invisible** | `_count_documents_past_retention` (`joiner_housekeeping.py:93-119`): raw read, 5-50 range check, **fails closed** to "do nothing", a blank `relieving_date` is never counted, deletes nothing (D18), no names | `..._counts_leavers_past_the_years_and_deletes_nothing`, `..._the_retention_years_accept_5_to_8_only`. **F1: its only output is two discarded log lines (§0.4). Part C produces no durable evidence on a customer site** |
| **PRIV-6** · a hold on the Employee | **Not met — deliberately, and it is now a precondition** | There is **no** `alvoraa_legal_hold` on `Employee`. Enumerated: the only holders in the repo are `Alvoraa Joiner Submission.legal_hold`, `Employee Checkin.alvoraa_legal_hold` (`field_checkin.py:1185`) and expense evidence (`expense_evidence.py:193`). The test report's "untested by design" is correct, and the honest word is **not built** | none, correctly. This is the right call while D18 keeps the delete branch out — building a hold for a purge that does not exist would be over-engineering. **It becomes a hard precondition the day the delete branch is written. F2** |
| **PRIV-7** · the joiner's notice changes in the same release | **Met, with a provenance caveat that must travel with it** | The approved W4 sentence is on `joining.html`; all three numbers render from settings; the old pin was replaced, not edited to match | `test_slice_100_w4` renders the real template with three sets of numbers. **D27: the wording was derived from counsel's written answer 3 and approved by the product owner. Counsel did not approve the wording, and the letter was deliberately not sent. Never describe it as counsel-approved** |
| **PRIV-8** · added alongside, never replaced | **Met in substance, one real gap** | The earlier file is kept in `earlier_copies` and HR can open it; `open_earlier_copy` does **not** trust the stored name — it re-checks prefix, private, owner and unattached (`employee_documents_read.py:167-183`). A renewal clears a past expiry so the 03:00 job cannot flip it straight back | `..._a_replacement_keeps_the_earlier_file_for_hr`, `..._a_renewal_clears_the_past_expiry`. **F4: `attach_document` clears `verified_on`/`verified_by` (`:288-289`) and `previous` carries only `{file, replaced_on}`. So who verified the filed copy is destroyed — PRIV-8's own stated harm** |
| **PRIV-9** · the unlock is recorded | **Met** | `update_modified=False` is gone from the expiry write (`employee_documents.py:361`), so `modified` and `modified_by` move and the job's user is visible | `test_expiry_job` |
| **PRIV-10** · a nudge, not a disclosure | **Met for the chase. Met for scope. One noted departure** | The chase (`chase_documents:391-440`) ships **OFF** behind a System Manager switch, names **types only**, goes to the employee alone, never to HR, and stamps `last_chased_on`. `_notify` now scopes every HR Manager by `access.permitted_employees` (`:454, 464`) — **R6 closed** | `..._an_hr_manager_hears_only_about_people_in_their_scope` (break-tested), `..._the_chase_reminds_once_a_day_and_only_for_open_rows`. **F6: `_notify` still names the person in the subject and the expiry date in the body, which PRIV-10's words forbade. My judgement: P3, not a leak — every recipient is entitled, and it fires once per expiry event, not daily** |
| **PRIV-11** · no second copy, no new cache, no new export | **Partial** | No new cache in product code (I grepped the diff: the only `frappe.cache.delete` additions are in test files). No new export. Bytes are shared through the content hash | **F5 / ALV-613: the "already there" path creates an unreferenced `File` row on the normal path** — `store_a_copy` runs **before** `record_received_copy`, which returns False and leaves the row alone (`joiner_to_employee.py:331-336`). See below; this is the one place "deleted" is true in the database and false on disk |
| **PRIV-12** · what we answer when she asks us to delete | **Met, and the round-1 fix verified** | The reason is a read-only `reason` field on `Alvoraa Photo Access Log`, whose `permissions` array is **exactly** `System Manager` and `HR Manager`, read/report/export, **and no write for anyone** (I read the JSON). The log row is written **first**, so a failed log removes nothing (`employee_documents_read.py:300-307`). Removal clears the number, the earlier copies and both stamps | `test_slice100_priv12_*` over four URLs as manager, peer and employee with an HR control; `..._ac114_*`. Break-tested: writing the reason as a Comment again goes red |
| **PRIV-13** · do not promise a leaver a screen | **Met** | `_get_employee` and `open_my_document` both filter `status = "Active"` (`employee_documents_read.py:348-349`) | `..._priv13_ac116_*` |

**Cross-company read (round-2 finding), verified independently.** The hook is registered
(`alvoraa_portal/hooks.py:723-725` → `register_notice.notice_has_permission`), and that
function returns an **explicit bool**, refuses a row with no employee, and applies the same
company-and-branch scope as the list (`register_notice.py:972-976`). Frappe calls every
registered `has_permission` hook and refuses on the first falsy one
(`frappe/permissions.py:491-500`), so the hook cannot be bypassed by another app granting.

---

## 3 · Findings

Ranked. Each is *this actor, in this state, calling this path, sees this data* — except
where I say it is a worry.

### F1 · PRIV-5 ships with no durable output · **P2**

*A System Manager at DTC, on 1 January 2031, asking "is anything past its retention?",
calling nothing, sees nothing.* The nightly count writes only
`frappe.logger("alvoraa").info(...)` (`joiner_housekeeping.py:115`) and `run_daily`'s
return value is discarded by the scheduler. On a production site that line is dropped
(§0.4, proven in Frappe 16.35.0 plus this repo's own record that `log_level` cannot be set).
Part C's whole purpose in release 1 is early warning, and the warning cannot be seen.

**Smallest fix:** the product already solved this once — ALV-353 replaced a dropped log
line with a durable row. The cheapest honest options are (a) an `Error Log` row when the
count is non-zero, (b) a `Notification Log` row to HR, or (c) write it down as accepted and
tell whoever asks to run the function by hand. **Do not build a new log pipeline.** Owner:
product owner to choose; it is one line either way.

### F2 · PRIV-6 is not built, and nothing records that the delete branch may not ship without it · **P2**

No `alvoraa_legal_hold` on `Employee` (enumerated above). That is the right call today,
because D18 dropped the delete branch. The risk is that the deleting half is written in
2031 by somebody who reads "PRIV-6: untested by design" as "not needed".

*Priya raises a grievance about her 2029 rating in 2036; the purge, written later without a
hold, deletes the documents that evidence it.*

**Smallest fix:** no code. One sentence, in the slice folder and on the ticket for the
delete branch: **the delete branch does not ship without the `Employee.alvoraa_legal_hold`
field and the skip count.** Owner: me, now, in this file. It is written here.

### F3 · The D26 private-document detection is by name, not by sensitivity · **P2, and it needs one read-only count at DTC**

*A System Manager at a tenant whose Aadhaar document type is called "UID card" ticks it in
the Positions document picker; every Positions reader in their company and branch can then
open the whole unmasked identity image; the warning panel never appeared, no
`warning_version` was required, the audience was not recounted, and the `Version` row
carries no `private_added`.*

`private_added` and the D26 group decide what is private with
`_PRIVATE_DOC_NAME = re.compile(r"aadhaar|aadhar|(?<![a-z])pan(?![a-z])", re.I)` over the
tenant's own type names (`settings.py:748-760`). Meanwhile the product already has a
sensitivity mechanism for exactly this question — `category` and
`people_settings.SENSITIVE_CATEGORIES`, with a blank category treated as sensitive
(PRIV-1). **Two mechanisms for "is this document private", and the weaker one guards the
stronger control.**

What tempers it: the change is still recorded in a `Version` row with who and when, the
078 standing amber line still names the roles on the card, and an HR Manager who is not a
System Manager is **refused** outright for an undetected type (fail-closed, proven at
`settings.py:678-687`). So the exposure needs a System Manager, and it is attributable.
What is lost is the D5/D8 defence itself: "she was shown a specific warning and chose
anyway" is exactly what does not happen for that type.

**Smallest fix, in order of preference:** (1) one read-only count at DTC — the Employee
Document Type names — in the shape D17 already allowed; if they match, this is closed for
the only live tenant and the finding becomes P3 debt. (2) If they do not match, use
`category in SENSITIVE_CATEGORIES` instead of the name regex. Owner: product owner for the
count; the engineer for (2). The engineer already flagged the assumption honestly.

### F4 · A replacement destroys the record of who verified the filed copy · **P2**

*Priya's passport was Verified by Meera in 2027. In 2030 the 03:00 job marks it Expired. Priya
uploads a new one. HR, in 2036, can open the 2027 file but cannot tell who verified it or
when.* `attach_document` sets `verified_on = None` and `verified_by = None` unconditionally
(`employee_documents.py:288-289`), and the kept record is only
`{"file": <name>, "replaced_on": <date>}` (`hr_api.py:4273`).

PRIV-8 named this harm in its own words — "the record of who verified it is erased". The
file survives; the verification does not. For a five-year statutory retention whose point is
*what was filed*, that is the half that matters in a dispute.

**Smallest fix:** put the two stamps into the `previous` dict. Two keys, one line, no new
field. Owner: engineer.

### F5 · ALV-613 — an unreferenced copy is created on the normal path, and it keeps the joiner's bytes alive past 45 days · **P2**

Two ways in, and the first is not an error path:

1. **The "already there" path.** `_copy_the_documents` calls `store_a_copy` and **then**
   `record_received_copy`, which returns False and leaves the row alone when the type is
   already `Received` or `Verified` (`joiner_to_employee.py:331-336`). The `File` row just
   created stays, with **no `Employee Document` row pointing at it**.
2. **A delete failing after the commit** in `remove_employee_document` — the engineer's
   deliberate trade, logged with the `File` name, proven by the test engineer.

The disk is the least of it. Because `store_a_copy` passes `content=`, Frappe reuses the
address of an identical file — so the orphan row **shares the content hash with the joiner
invite's own file**. When the invite's 45-day purge deletes the invite's row, Frappe keeps
the bytes while another row shares the hash. So:

*A joiner's identity photograph stays on disk indefinitely, with nothing in the product
pointing at it, after the day the product told her it was deleted* — and the sentence that
promises that deletion is the W4 sentence **this slice ships**: "the photographs you upload
on this form are deleted after {1} days." It is also invisible to any erasure or
subject-access answer built from `Employee Document` rows, and `--with-files` backups carry
it.

**Smallest fix:** reorder — ask `record_received_copy` first and only store when it will be
used. That closes case 1 entirely, and case 1 is the one on the normal path. Case 2 stays as
the accepted trade with its `Error Log` line, plus the H3 orphan sweep already in the
checklist. **Do not build a purge job for this.** Owner: engineer for the reorder; product
owner to accept case 2 in writing.

### F6 · The expiry notification still names the person and the expiry date · **P3**

`_notify` emails and bells the employee plus the **in-scope** HR Managers, with
`f"{subject}: {emp.employee_name}"` and `(expires <date>)` in the body
(`employee_documents.py:457-489`). PRIV-10's words were "never a number". My judgement: this
is a departure from my own requirement's wording, not a leak — every recipient is entitled
to know, and it fires once per expiry event, not daily (the row leaves `Received`/`Verified`
on the first pass, so the next night's query does not select it). I am marking it rather
than softening it, because I wrote the rule. **A second reader should confirm the call.**

### F7 · D29's widening did not hollow out the rule · **no action — recorded as verified**

I ran the rewritten PRIV-2 / AC-17 / AC-75 check against the three shipped files at HEAD:
**0 hits**, the slice 079 advice is still present, and five planted claims were all caught —
including "Your Aadhaar copy is masked." placed **beside** the permitted sentence, which
still returns one hit. The exemption is a literal, first-occurrence `re.sub` of one phrase,
not a loosened word list. The AC-60 twin does the same thing in JS with a literal
`.replace` of one sentence (`portal_visibility_100_test.js:136`). Both are narrow. **The
rule still refuses what it was built to refuse.**

### F8 · Stale docstring on the one function that decides who may widen visibility · **P4**

`_set_access_setting`'s docstring still says "System Manager only, and anyone else is
refused and logged - **an HR Manager included**" (`settings.py:489-498`). D25 and D26
reversed that, and the code is right (`may_change_access_key`). A wrong explanation sends the
next person to the wrong conclusion about a permission boundary. One-line fix. Owner:
engineer.

### Worries — not findings

I cannot yet write the actor-state-path-data sentence for these.

1. Whether any production joiner `File` row has an empty `content_hash`. I do not probe
   production; DevOps proved the mechanism, not the data.
2. The PDF shown in an iframe with no sandbox (`open_employee_document`'s docstring records
   the decision and the reasoning). Nothing changed here; I did not re-test it.
3. The 390 px check on the new warning panel and the employee sheet was done on a **static
   mock**, not the real page, by the engineer's own account. Not a security matter, but it is
   unverified and labelled as such.

---

## 4 · The opposite failure — did the slice grow surface it did not need?

I checked this deliberately, because unneeded surface is a security finding.

| Added | Needed? |
|---|---|
| 7 whitelisted endpoints | Yes. `zip_files` **removes** a route; `send_my_document` **replaces** a worse one (the old `attach_my_document` took any `file_url` from the browser) |
| `reason` on the access log | Yes — it is the round-1 privacy fix |
| 2 new `source` options on an existing Select | Yes, and it is the cheap rung: no new DocType |
| `earlier_copies`, `last_chased_on` on the child table | Yes for the feature, **but at level 0 on a table now known to be readable up the chain** (§0.2) |
| New cache | **None in product code.** Verified against the diff |
| New guest route / role / app | **None.** Verified (SEC-13) |
| Unreferenced `File` rows | **No — F5.** This is the one piece of unneeded surface, and it holds a person's identity image |
| New log pipeline, new CI gate, new audit DocType | **None.** `01c`'s subtract pass held: the `Version` row plus one Select option did the job |

**One credit worth recording:** `get_my_documents` no longer hands the employee's browser a
raw `/private/files/...` address — it returns `has_file` instead (`hr_api.py:4187`). That
closes worry 3 from `01c` §6.

---

## 5 · Compliance verification

Each row is against the source named. **I did not re-verify the statutes themselves this
run.**

| Obligation | Source, date | State at HEAD |
|---|---|---|
| Keep identity and tax documents **5 years after exit** (5-8 typical) | counsel, 7 Dec 2026, §1 row 2 | **Built as the setting** (5-8, default 5). Counting only (D18). F1: unobservable |
| The 45-day clock applies to the **joining-form copy only** | same, §1 row 3 | **Built**, and the notice now says so (PRIV-7). **F5 breaks it for an orphaned copy** |
| No erasure while the statutory purpose stands | same, §1 row 4 | **Built** (PRIV-12), with HR able to remove an unnecessary extra document, with a reason |
| **Zero access** for line managers, store managers, supervisors, peers | same, §1 row 5 | **Departed from, twice.** By choice under D5/D7 (the visibility cards, warned and recorded). **And by ALV-611, which no choice controls** — see §6 |
| Payroll / Compliance / Finance see only PAN and UAN | same, §1 row 5 | **Not met.** No payroll-scoped document role exists and none was built. SEC-8 keeps us from claiming otherwise. A3 unverified |
| Bulk download and export blocked | same, §1 row 6 | **Met for the five enumerated routes.** The honest claim is in SEC-9's row, not stronger |
| Every HR and Payroll view logged | same, §1 row 6 | **Met** for views through the product. Desk and URL routes are closed rather than logged (§0.3) |
| Aadhaar **stored and displayed masked** unless required for EPFO/UAN | same, §1 row 6 | **Not met by design (D6).** Counsel's written EPFO/UAN confirmation is **still not on file** — the three DTC invites stay held (AC-39) |
| Employee read-only on their own | same, §1 row 5 | **Departed from under D10, narrowed by D12**, enforced on the server (SEC-11) |
| Notice at collection must state how long it is kept | DPDP; `01-product-brief` §5 A4 | **Met** (PRIV-7), with D27's provenance caveat |
| The File-delete guard counsel's 24 Nov answer said was still needed | memory note `counsel-answers-nov24`, point 2 | **Built in this slice** — `file_has_permission`, delete-only. Credit where it is due |

**The compliance baseline is stale and I own it.** `.claude/context/security-compliance-baseline.md`
says "Verified 24 Aug 2026" in three places and "verified 6 Sep 2026" in a fourth — 106 and
93 days ago. **I did not re-verify it this run.** Nothing in it may be quoted in a customer
questionnaire until I have. `compliance-feature-map.md` is still `Status: DRAFT` with every
status `?`. **P3, owner: me.**

**No DPIA exists.** `01c` recommended one before Part B ships. It has not been written. With
D24 naming the compliance owner, there is now somebody to sign it. **P2, owner: Surbhi as
interim compliance owner.**

---

## 6 · ALV-611 — stated plainly, because D30 accepted it

*A login holding only the `Employee` role, who is the `reports_to` of another employee,
calling `GET /api/resource/Employee/<that employee>`, reads `Employee Document.remarks`
(HR's rejection note) and `document_number` — on an Aadhaar row where somebody typed the
number, that is the Aadhaar number.* Proven over real HTTP by the test engineer on a default
build; pre-existing from commit `7563c313`; kept as an **expected failure** naming ALV-611
so it cannot turn green by being skipped. All sixteen child fields are at permlevel 0 and
the table's `permissions` array is empty — I confirmed both at HEAD.

**This is a departure from counsel's §1 row 5 *and* row 6**, not one of them. Row 5 is zero
access for line managers; row 6 is Aadhaar displayed masked. A typed Aadhaar number shown in
full to a manager two levels up fails both.

**Three facts that belong together, so neither side can be quoted alone:**

1. **The product owner has decided it does not block this slice (D30, 8 Dec 2026),** on the
   grounds that this is HR's choice to make.
2. **It is not reached through anything this slice builds.** It comes from Frappe's default
   `Employee` permissions and the D-2 tree decision of 31 October 2026, which
   `own_record_permission.py` records deliberately in its docstring. No HR Manager chose it,
   no screen shows it is on, and turning both visibility cards off does not turn it off.
3. **The number has to have been typed.** The copy at hire never sets `document_number`
   (`record_received_copy`'s stamp does not include it). It is populated only when the
   employee or HR types it — a route that **already existed** at the merge base
   (`attach_my_document(row, file_url, document_number=None)`), so this slice did not widen
   it. I checked that before asserting it.

**What this costs in a sentence anyone may write:** while ALV-611 is open, **we may not say
that line managers have no access to identity data**, in a questionnaire, a privacy notice
or a release note. The agreed fix (§0.2) is proven to work and should land before Part B is
offered to a second tenant. Residual risk R-611 below.

---

## 7 · What I could not check

1. **Anything on DTC's live site.** The Employee Document Type names (F3), whether
   `relieving_date` is filled, whether any Employee-grade API-key account exists (§0.1),
   DTC's own permission rows. I do not probe production. What I need: the go-ahead for
   read-only counts in the shape D17 already allowed, or someone pasting the output.
2. **The full test suite at this SHA.** `04-test-report.md` tested **`9ba7b306`** and its
   full-suite section is still the placeholder `FULL_SUITE_LINE`. Rounds 3 and 4 landed
   after it. So this review rests on the suites named in `03`, plus the three things I ran
   myself. **The full-suite result at `34b6e71e` does not exist yet** — that is a release
   gate, not a finding.
3. **D28's server side.** `link_the_employee`'s five new keys were never executed and no
   Python test asserts them; round 3's two test fixes were only `py_compile`d. I confirmed
   the five date helpers are imported (`joiner_to_employee.py:43`), so there is no
   `NameError` waiting, but "the dialog draws it" is not "the server sends it". **P2 for the
   test engineer** — the rule is test what it sends.
4. **The Hindi rows.** 113 rows, machine-drafted, unreviewed by a native speaker; the test
   report found 33 of 34 new strings with no row at all, measured at `9ba7b306`. Rounds 3-4
   added more rows and **I did not recount at HEAD.** Every user is `en` today (ALV-462), so
   nothing is shown. P4 until a Hindi user exists.
5. **Whether the slice's controls behave the same on DTC's hand-made permission rows.** The
   18 rows DTC made itself are not ours and were not in scope.

---

## 8 · Residual risk — each needs a named human

| # | Risk | Priority | Who must accept it | Date |
|---|---|---|---|---|
| **R1** | Counsel says line managers get zero access; the slice ships a setting that grants it. Both are on file; neither may be quoted without the other. The D5 processor/controller question is still unanswered by counsel | **P1 — open** | Product owner, after counsel | open, 7 Dec 2026 |
| **R2** | Aadhaar held unmasked against counsel's §1 row 6, unless the EPFO/UAN exception is confirmed in writing for DTC | **P1 — blocks lifting the three holds (AC-39)** | Counsel, then the product owner | open, 7 Dec 2026 |
| **R-611** | A line manager reads a typed Aadhaar number and HR's rejection note. Pre-existing; **accepted as non-blocking** | **P1 severity, accepted** | **Surbhi, product owner — D30, 8 December 2026** | accepted 8 Dec 2026 |
| **R3** | A tick on salary, PAN or bank would show a field our own level 1 hides | **Closed for this release** — D14's default withholds the tick; the allow-lists are empty of level-1 names (verified) | — | closed 7 Dec 2026 |
| **R4** | We do not meet counsel's payroll rule (PAN and UAN only); A3 unverified | **P2 — accept in writing; never claim otherwise** | Product owner | open, 7 Dec 2026 |
| **R5** | ALV-613: an unreferenced identity copy, kept past the 45 days the form promises, nothing cleans it (F5) | **P2** | Product owner, after the reorder fix | open, 8 Dec 2026 |
| **R6** | PRIV-5 produces no durable evidence on a customer site (F1) | **P2** | Product owner | open, 8 Dec 2026 |
| **R7** | The warning-and-record path for an identity image keys off the type's **name** (F3) | **P2 — one read-only count settles it for DTC** | Product owner | open, 8 Dec 2026 |
| **R8** | ALV-612: three `hrms` doctypes have a row filter and no `has_permission`. Unowned and uninvestigated | **P2 — out of this slice, needs an owner** | Product owner to assign | open, 8 Dec 2026 |
| **R9** | No DPIA for processing that warrants one | **P2 — before Part B ships to a second tenant** | Surbhi, interim compliance owner (D24) | open, 7 Dec 2026 |
| **R10** | The compliance baseline is 93-106 days stale and must not be quoted | **P3** | Me | open, 8 Dec 2026 |
| **R11** | An account authenticating by API key may never have received the own-record row (§0.1). Mechanism proven; existence not checked | **P3 until the count says otherwise** | Product owner, for the count | open, 8 Dec 2026 |
| **R12** | Every privacy risk here is accepted by the founder, who is also the person who wants it shipped (D24 says this itself). It will not survive a customer's security questionnaire | **P3 — a second name should exist before one arrives** | Surbhi | open, 7 Dec 2026 |

**Debt, labelled the way an engineer would.**

- **Intentional trade-off:** unmasked Aadhaar (D6); the visibility cards at all (D5, D7);
  the employee may upload (D10, narrowed by D12); orphan bytes after a post-commit delete
  failure, logged (D1); two doors to the same image (D26, with the panel on both).
- **Temporary debt:** SEC-2's real shape — the two readers still honour no permission level,
  and only the allow-list stands between a future tick and a hidden field. What removes it:
  either the reader stops using `frappe.db.get_value` for ticked fields, or the allow-list
  pinning test stays and is never relaxed.
- **Acceptable simplification:** the record proves the warning was **shown**, not understood
  (D8); Part C counts before it deletes (D18); no legal hold while nothing deletes (F2).
- **Dangerous debt — escalate now:** **F5 (ALV-613)**, because "deleted" is true in the
  database and false on disk for a person's identity photograph, and the sentence that
  promises the deletion ships in this slice. **F3**, because it is the one path where the
  D5 defence silently does not happen. Neither is quiet in a table: both are in §3 with a
  fix and an owner.

---

## 9 · Verdict and the release gates

**Ship-with-fixes.** The security work in this slice is the strongest in this repository:
the copy has a door that Frappe itself refuses three ways, the private-detail read is
withheld when it cannot be logged, the choice record counts its own audience on the server,
and the fail-closed defaults were taken rather than argued away. Two round-1 and round-2
findings were fixed properly — the reason moved to an HR-only table, and the cross-company
read was closed with the same hook shape used elsewhere, with every sibling in both apps
enumerated.

**Before Part A reaches a tenant:**

1. F5's reorder (one-line), or written acceptance of R5.
2. F4's two keys in `previous` (one line).
3. The F3 count at DTC — read-only, D17 shape.
4. A full-suite result at this SHA, and a Python test for D28's server keys.
5. `bench migrate` for the `reason` field, and a process restart for the two new
   `has_permission` entries. Both are in `03`'s release plan.

**Before Part B reaches a second tenant:** the ALV-611 permlevel fix (§0.2, with
`earlier_copies` and `last_chased_on`), a DPIA, and counsel's answer on D5.

**A Blocker from me would stop the slice. There is none.** The P1-severity items are either
owner-accepted with a date (R-611) or were already open before this slice (R1, R2).

---

## 10 · Subtract pass

I read this back asking only what I could delete.

**Removed before handing over:** a proposed fifth CI gate for document access (the four I
own cover it); a proposed new "orphan sweep" job for F5 (the reorder closes the path that
matters, and H3 already has the drill); a proposed requirement that the chase carry a
tenant-set stop date (D13 says daily, and the switch ships off — not mine to re-open); a
table restating all 27 requirements twice; and a section re-arguing D6 and D10, which are
decided.

**Kept after challenge:** §0.1 and §0.2 in full, because both are answers to questions
nobody had answered and both will be quoted; §0.4, because four discarded log lines look
like evidence and are not; the F5 reasoning about the shared content hash, because without
it the finding reads as a disk-space problem.

---

## 11 · Re-check: D37's company rule on the access log (8 December 2026)

Asked for by the product owner after this review found a defect two green suites had
missed. **Scope: D37 and D37a only.** ALV-611, ALV-612, ALV-613, the retention wording and
PRIV-6 are unchanged and are not revisited.

**What I read.** The same worktree at **`12da5e6b418aee9c4e88685559fe04d6ba7405fa`** — one
commit past the `070cb23f` I was given (`12da5e6b` is the test report). Reading only. **I
ran nothing, in any container**, as instructed, so nothing here rests on the test
engineer's site or on a migration.

**Answers in one line each: leak — no. Over-block — yes, by design, and it is unbounded
and invisible. The patch — sound, with one wrong sentence in its own docstring and one
cheap accuracy improvement. Verdict unchanged: Ship-with-fixes.**

### 11.1 Does it leak? No — and here is why, including the doors I went looking for

The rule (`register_notice.py:972-984` by name, `:992-1008` for lists):

- A row **with** an employee takes the old path unchanged — `employee_in_scope`. The list
  clause's second branch requires `ifnull(employee,'') = ''`, so **no employee row can ever
  be admitted by its company**. That is the property that matters, and it holds. **Proven.**
- A row with no employee needs `doc.company in permitted_companies(user)`; with no company
  it is System Manager only.
- `Register Notice` and `Punch Change` are untouched: the shared function returns `False`
  for a no-employee row of any other doctype (`:979-980`), and their list rules call
  `_scope_sql` directly. **Proven.**
- The list string is **fully parenthesised** — `(base or (employee='' and company in (...)))`
  — so Frappe's `and`-joining of conditions cannot turn it into "anything with this company".
  An unparenthesised version of this exact line would have leaked every joiner row past every
  other condition. **Proven by reading.**
- `base` is a single `in (select ...)` predicate with no `or` inside it. **Proven.**

**The doors I went looking for, beyond the two that are tested:**

| Door | Answer |
|---|---|
| **HR User** reading a no-employee row by name — `permitted_companies` does grant companies to HR User (`access.py:251`) | **Refused before the rule runs.** The doctype's `permissions` array is exactly `System Manager` and `HR Manager`, read/report/export, **no write for anyone** (I read the JSON at this SHA). The hook can only narrow; the role permission is the grant. **Proven** |
| A manager, an employee, a peer | Same: no read on the doctype at all |
| Re-pointing an invite to steal its rows | **Possible, and it is the one new door — see 11.2.** Existing rows are safe: `_write_joiner_row` copies the company as a stored value at write time (`joiner_invite.py:893-901`), so a later edit cannot retro-change them. **Proven** |
| Frappe's own User Permission narrowing on the new `company` Link field | Narrows, never widens, and a company-less row still fails both branches. **Inferred** — I did not re-read Frappe's user-permission SQL this pass |
| `get_count`, report view, export, linked-documents on a Company | All go through `frappe.get_list`, so the same condition applies. **Inferred** |
| Is `_write_joiner_row` really the only writer that leaves `employee` empty? | **Confirmed.** I enumerated all six other insert sites myself — `field_app_access.py:514`, `expense_evidence.py:754`, `employee_documents_read.py:302` and `:412`, `positions_profile.py:112`, and the joiner writer. Each of the five non-joiner sites sets `employee` from a guarded argument or from a doc field that is mandatory on its own doctype. **Proven for the five; the "mandatory on its own doctype" last step is inferred for `Employee Checkin.employee`** |

### 11.2 The one new door · an HR Manager can re-point whose HR sees the *future* rows · **P3**

*An HR Manager of company A, who can already list and read every joiner invite on the site
(`Alvoraa Joiner Submission` has no `permission_query_conditions` entry — it is not among the
eleven I enumerated), opens an invite created for company B, changes `Company` to A, and
saves.* `_set_the_company` allows it: the refusal fires only when the new value is **outside**
her own scope (`:105-109`). From then on, that joiner's new export, purge and sign-in rows are
written with company A — readable by her, hidden from B's HR.

It is narrow: the invite itself was always fully readable to her, the rows carry a submission
id and an HR user rather than a joiner's name, and rows already written keep their own
company. But the **scope of an audit record is now writable by any HR Manager**, with no
record of the change beyond Frappe's `Version` row.

**Smallest fix:** one more condition in `_set_the_company` — once `company` is set, only a
System Manager may change it. That is the same shape as the field being `read_only` on the log
row, and it costs one line. Owner: engineer. **Not a blocker:** it needs an HR Manager, and it
cannot reach a document, an employee row or another company's existing rows.

### 11.3 Does it over-block? Yes — by design, but unbounded and invisible · **P2**

A row with no company is System Manager only. **Which rows end that way is deterministic, and
I can name them even though I cannot count them:**

1. **Every invite whose creator covered ≠ 1 company and who did not pick.** The auto-fill is
   `if self.is_new() and not self.company and len(companies) == 1`. For a **System Manager**,
   `permitted_companies` returns **every** company (`access.py:249-250`) — so at a
   multi-company tenant `len(companies) == 1` is false and a System Manager's invites are
   **blank unless they pick**. The field is **not `reqd`** (I read the JSON), so nothing makes
   them. **Proven.**
2. **Old invites the patch has to skip** — a sender covering ≠ 1 company now, or whose account
   is gone. Their old log rows stay blank for ever (see 11.4).
3. **A Company user permission on a parent company, with the invite stamped with a child
   company.** `permitted_companies` returns the User Permission values with **no descendant
   expansion** (`access.py:254-258`), while the bulk employee helper's own docstring says
   "with child companies". So a parent-scoped HR Manager is refused a child company's joiner
   rows. **Proven from the two functions; the mismatch is inherited, not introduced here.**

**How many rows, on a real tenant: not checked.** I have no production access and did not use
a container. **It turns on one fact I could not establish: how many companies DTC has.** If it
is one, the auto-fill always succeeds and cases 1 and 3 are theoretical there. One read-only
count settles it, in the shape D17 already allowed: `frappe.db.count("Company")`, plus the
count of `Alvoraa Joiner Submission` rows with no company.

**Is a permanently unreadable audit row a problem in its own right?** My judgement:

- **Not a retention problem.** The row is kept, not lost — these rows are kept indefinitely by
  the 19 November 2026 decision, and a System Manager can still read and export them. Nothing
  is destroyed and no clock is affected.
- **It is a mild accountability problem, and it is the inverse of the AC-34 fault.** The
  question these rows answer is "who exported this joiner's documents?", and the person who
  asks it is usually a company's own HR Manager. At DTC the System Manager is an IT person,
  not HR. So for those invites the answer becomes "ask IT", silently — AC-34's promise is
  unmet and nothing on any screen says so.

**Smallest fix:** make the picker required when the saver covers ≠ 1 company — one condition
in the same method that already auto-fills, which is what D37a's own reasoning implies. **Do
not build a report or a reconciliation job for this.** Owner: product owner to accept or ask
for the condition.

### 11.4 The patch · sound, one wrong sentence, one cheap improvement

`alvoraa_portal/alvoraa_portal/patches/v1_0/joiner_rows_get_a_company_d37.py`, registered last
in `alvoraa_portal/alvoraa_portal/patches.txt` (line 26 of 26). **Note the real path: it is
`alvoraa_portal/alvoraa_portal/patches/...`, not `alvoraa_portal/patches/...`.**

| Question | Answer |
|---|---|
| Does it write only what it should? | **Yes. Proven.** Submissions: only `company is not set`. Log rows: only `employee is not set` **and** `company is not set` **and** `reference_name is set`. It never touches an employee row and never overwrites an existing company |
| Is a second run harmless? | **Yes. Proven.** Both loops filter on "still empty" and `set_value` is idempotent. `reload_doc` for both doctypes first, which is the right order because patches run before the schema sync |
| Can it place a row on the **wrong** company? | **Yes, in one case the docstring does not name: a sender who has since moved.** `permitted_companies(sub.invited_by)` reads that person's **current** scope. An invite sent for company A in 2026 by an HR person who moved to company B is filled with **B** — B's HR gains those rows and A's HR loses them. The docstring anticipates "covers several" and "account is gone", not "has moved". **Proven from the code; likelihood at DTC not checked** |
| A missing or multi-company sender | Correctly skipped — `frappe.db.exists("User", ...)` and `len(companies) == 1`. Safe direction (blank, not wrong) |
| `update_modified=False` on both writes | Defensible: it keeps the patch from looking like an HR edit, and for a log row the evidence is `viewed_at`, not `modified`. Worth knowing when someone asks who set these values — the answer is "the patch", and only this file says so |

**The wrong sentence.** The docstring says of a blank row: *"the fix for it is to set the
company on the invite and save it."* **It is not.** Setting the company on an old invite
backfills nothing: `_set_the_company` does not touch log rows, `_write_joiner_row` only stamps
new ones, and `on_update` runs `_close_the_sign_in()` alone. A patch runs once, so the second
loop will not run again either. **Proven by reading all three.** A wrong remedy in a docstring
sends the next person to the wrong file — fix the sentence, or add the backfill it promises.

**The cheap improvement.** For an invite that already links to an Employee, the company is
knowable **exactly** — `Employee.company` — instead of guessed from the sender. The joiner rows
of a hired joiner never carry the employee themselves, so this is precisely the case where the
proxy is both avoidable and most likely to be used (DTC's five live submissions). Two lines:
prefer `submission.employee`'s company, fall back to the sender. Owner: engineer.

### 11.5 The consequence I was asked to judge, not just note

*An HR Manager with no Employee record and no Company user permission can no longer open these
rows.* **I agree with the test engineer, and D37 is not what took it away.**

`permitted_companies` returns `[]` for them (`access.py:251-260`), so
`permitted_employee_filters` returns `NO_EMPLOYEES` (`:324-326`), so `_scope_sql` returns
`1=0`. **They already see zero employee rows in this log — that was slice 100's company
scoping, not D37.** D37 only adds an `or` branch they cannot satisfy; it removes nothing
further. And such a login sees no employees on any other HR screen either, so refusing them
the audit rows is the product's own rule applied consistently. 098's test passed only because
the log had no filter at all before this slice. **Proven.**

**Does it need her word? Measure first, then decide — and the measurement is one query.**
ALV-226 is the reason I will not wave this through: three real HR Managers were once cut off by
one User Permission, so "nobody is really in that state" is a claim, not a fact. **The query:
enabled users holding HR Manager who have neither a Company User Permission nor an Active
Employee record.** If that count is 0 at DTC, no decision is needed and this is closed. If it
is not 0, those people lost a capability they had yesterday and **it needs the product owner's
word** — not mine. Owner: product owner, for the count.

### 11.6 What this changes in the verdict

**Nothing. Ship-with-fixes stands.** D37 is the right shape — exact scoping by a stored value
rather than a lookup proxy, the employee path untouched, the sibling doctypes untouched, and
the dangerous SQL correctly parenthesised. Two new items join §8's list: **R13** (11.2, the
re-point door, P3) and **R14** (11.3, blank-company rows are System-Manager-only, unbounded
and invisible, P2 — and it is the item to settle before the dev push, because it needs only
the company count to size it). The patch's docstring sentence (11.4) is P4, and the
"has since moved" case is P3.

**Three read-only counts would close most of this** — companies at DTC, submissions with no
company, and HR Managers with no company scope. None of them touches a record.
