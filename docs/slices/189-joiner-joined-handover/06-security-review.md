---
slice: 189-joiner-joined-handover
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-20
reviewed: branch slice/189-joiner-joined-handover, head d383838f (68 ahead of origin/dev, 0 behind, fetched 20 Dec)
bench: container a189-bench, site test_site (its apps are bind-mounted from this worktree; md5 of joiner_joined.py matches)
verdict: SHIP WITH FIXES
---

# Slice 189: security and privacy review

**Verdict: SHIP WITH FIXES.** Nothing stops the line. No password, reason or file name reaches a log, and no reader crosses a company. But **two P1 items must be fixed before the push to dev**, and four P2 items need a fix or her written acceptance before main.

**Lesson 6, said first.** I wrote `01c` (SEC-1 to 15, PRIV-1 to 6). I am now marking my own requirements. SEC-4 (the lock) and SEC-10 (the HR-only class) need a second pair of eyes. The techno-functional reviewer should re-check those two verdicts.

**I am not a lawyer.** Every legal point below rests on counsel's answers of 19 Dec 2026 (`09-counsel-answers.md`), quoted, not re-derived.

## What I ran, and on what

| What | Detail |
|---|---|
| Code read | The whole of `joiner_joined.py` and `employee_document_retention.py`, and the diff of every other changed code file against `origin/dev` |
| Installed Frappe read | `012667b` on a189-bench: `file.py:1011-1048` (who may read a File), `file.py:622-636` and `:846` (bytes are shared by content hash), `utils/error.py:44-80` and `app.py:449` (which errors keep variables) |
| Probes run | Two throwaway scripts in my scratchpad, run against `test_site` with invented people only, as the reviewer. They used the slice's own test base. The results are quoted in the findings. Nothing was committed |
| Not run | The slice's own test modules. Another session was running them on this bench while I worked, and the rules say not to re-run unchanged code |

**Side effect I caused, so it is not a mystery later.** My first probe run did not set `frappe.in_test`. So its deletes went onto the bench's Redis queue, and it failed with `QueueOverloaded`. There is no worker on this bench. The `default` queue now holds **906 jobs**. Some are mine and some were there before. I did not purge it, because the bench is shared. That run's cleanup also deleted **up to 361 old copy files** from earlier test runs. They were invented data and they all had one reused Employee name. Tests under `bench run-tests` are not affected: they call the job straight away.

## 1. Stop-the-line exposures

**None.** Here is what I checked to say that:
- **Password.** After a real press I searched for the plain password in 10 places: `tabVersion`, `tabError Log`, `tabNotification Log` (subject and content), `tabEmail Queue`, `tabComment`, `tabActivity Log`, `tabToDo`, the access log's `reason`, and `tabDeleted Document`. I also searched the joiner row and the new Employee. **0 hits** (proven, probe P1). The reply is `no-store` (`joiner_joined.py:296`). The press puts nothing on a queue.
- **Files by address.** I asked Frappe's own File rule (`file.py:1011`) about every copy and every joiner-row original. Another employee, the reporting manager, and the person's own login were each refused all four files (proven, probe P5). The person opens their own CV and offer letter only through `open_my_document` (test AC-115).
- **Cross-company.** Covered by the tester's proof module: a press, every HR door, and the document readers, each with a control. Each tenant is its own site and database, so no code path crosses a tenant.

## 2. Findings, worst first

### P1: fix before the push to dev

**F1. Undo leaves the person's files and a full copy of their record behind, with no end date.** (Major, P1. It breaks counsel C4 and C7 on the undo path.)
- **Who and what.** HR undoes a press (`undo_the_press`, `joiner_joined.py:623-679`). Two things stay behind:
  - The CV and offer letter copies (and the interview notes, if any) stay as private files that are attached to nothing. Line 655 deletes the Employee but not its copied files. Their bytes stay on disk.
  - `frappe.delete_doc(EMPLOYEE, ...)` is called without `delete_permanently=True`. So Frappe writes a `Deleted Document` row holding the whole Employee as JSON.
- **Demonstrated (probe P2).** After the undo: 2 copy files left; 1 `Deleted Document` row holding `first_name`, `gender`, `date_of_birth` and `cell_number`. I then aged the row by 60 days and ran the 45-day clock. It wiped gender and date of birth on the joiner row and deleted its originals. The **2 copies and the Deleted Document row were still there**, and the bytes were still on disk.
- **Why it matters.** An undone person is usually a no-show. Counsel's C7 says to delete gender and date of birth 45 days after a no-show. The C3 clock can never reach these copies, because no child row points at them. And the copies include the offer letter, which shows pay. The same pattern already left **370 unattached copy files** on `test_site` from test teardowns.
- **Smallest fix.** In `undo_the_press`, delete the copy files named in the Employee's document rows. Then delete the Employee with `delete_permanently=True`, as `_delete_the_sign_in` already does. Delete by File **name**, never by address (see F4). Add a test: after an undo, no `empdoc-<employee>-*` file and no `Deleted Document` row remain.

**F2. A branch-limited HR person sees joiner rows from every branch of the company.** (Major, P1. SEC-12's branch clause is not met.)
- **Who and what.** Take an HR User with a Company permission and a Branch User Permission (applicable to Employee). That is the store-HR setup that `permitted_branches` recognises (`hrms/.../access.py:263`). On Home they get the rows of joiners in other branches, with the "Not here yet" reason. On Desk they can list and open those rows, which carry the mobile number, address, emergency contacts, gender, date of birth, CV, offer letter and interview notes.
- **Demonstrated (probe P6).** A joiner row in branch B, seen by an HR User limited to branch A. `_hr_rows` returned `('not_here', other branch, 'Declined')`, and `frappe.get_list` listed the row.
- **Where.** `_hr_rows` (`joiner_joined.py:826-899`) filters by company only, and reads with `ignore_permissions=True`. The same is true of `row_query_conditions` and `row_has_permission` (`:995-1024`).
- **Context.** Before this slice the joiner row had no company rule at all, so this slice narrows Desk access. But it adds new data to the row and a new Home surface. This is lesson 2 again (slice 030).
- **Not checked.** Whether any tenant uses branch-limited HR today. If none does, the exposure is not reachable yet. It will be the day one is set up.
- **Smallest fix.** When `permitted_branches(user)` returns branches, keep only rows whose `branch` is in that list. A row with no branch counts as outside (the DEF-6 rule). Apply this in the four places above. Test it in the P6 shape.

### P2: fix before main, or she accepts it in writing

**F3. A person who arrived loses their CV, offer letter, gender and date of birth after 45 days, before HR has made their record.** (Major, P2. This is data loss, not a leak, and it goes against counsel's C3.)
- **Who and what.** The manager presses Joined, but the form was never sent, or the site refused the Employee. So the press records arrival only (`_arrival_only`, `:409-416`). The row stays Submitted or Invited with `joined_on` set. Forty-five days after the agreed date, `_delete_the_documents_sooner` deletes HR's CV and offer letter, and `_clear_the_early_fields` wipes gender and date of birth (`joiner_housekeeping.py:263-301`). Neither checks `joined_on`. On day 90 the backstop erases the whole row (`_erase_the_untouched`, inferred from the same filters).
- **Demonstrated (probe P3).** Arrived row: files 2 → 0; gender and date of birth gone; `joined_on` still set.
- **Why it matters.** Counsel's 45 days is for "a missed joining date". This person did not miss it. The offer letter should be kept for employment plus 5 years. HR's "arrived" row stays on Home for 90 days, so HR is told to finish a record whose papers are already gone.
- **Smallest fix.** Leave rows with `joined_on` set out of those three passes. **Question for her:** how long may an arrived-but-unfinished row wait? My default meanwhile: keep it until HR links the Employee or marks "did not join".

**F4. The document clock deletes by file address, so it can delete another person's file.** (Major, P2. Irreversible, and outside its scope.)
- **Who and what.** Frappe gives identical private bytes one shared address (`file.py:846`). `_delete_a_file(url=...)` (`employee_document_retention.py:90-94`) deletes up to 5 File rows with that address, whoever they belong to. Scenario: a person leaves and is rehired with the same CV. Six months after the first exit, the job deletes the **current** employee's CV file too. Their document row is left pointing at nothing.
- **Demonstrated (probe P4).** One leaver and one current employee, with the same bytes, so the same address. After `delete_the_documents()`, both File rows were gone and the bytes were gone. The current employee's row still pointed at the dead address.
- **The same class of bug, by hand.** The address and the `earlier_copies` names in a document row can be edited by anyone who can save the Employee. `open_earlier_copy` already distrusts them (`employee_documents_read.py:170-173`). The job trusts them, and deletes with `ignore_permissions`. So an insider with Employee write could point a leaver's row at any file on the site, and the job would delete it.
- **Smallest fix.** Delete only File rows that are this person's own copy. That means: name starts `empdoc-<employee>-`, private, owner Administrator, attached to nothing. These are the same checks `open_earlier_copy` makes. Skip anything else, and count it. Frappe keeps the bytes while another row shares them.
- **Older code.** `remove_employee_document` (slice 100, `employee_documents_read.py:310`) deletes by address too. Worth a ticket.

**F5. The manager-takes-the-account risk (R1) got bigger, and her acceptance no longer covers it.** (Decision, P2.)
- **What changed.** On 19 Dec she accepted R1 "with SEC-10(d)": the joiner's own view would not show the CV or offer letter. C8a reversed that, on counsel's advice. So a manager who signs in first with the starting password can now open the joiner's CV and **offer letter (pay)** under My documents.
- **What stays in place.** Counsel's C1 line on screen (`portal.js`, "Forward once and delete. Do not sign in as this employee."), and HR's "chose" and "signed in" states. Those are an instruction and a way to find out. They do not prevent it.
- **Wording.** The Desk help line "The manager never sees the CV, offer letter or pay" (`alvoraa_joiner_submission.json:260`) is true only while the manager obeys that line.
- **Decision needed** (owner: her, maybe counsel):
  - (a) accept R1 again in writing, now covering the offer letter. **This is my recommendation**, because nothing cheap prevents it.
  - (b) show the CV and offer letter in My documents only after the first week. That is new code, and a manager who holds the account for a week still sees them.
  - Risk if it waits: none until the first live press on a tenant with the username switch on.

**F6. The deletion job has no switch, so "dry run before switch-on" is a promise only.** (P2.)
- `employee_document_retention.daily` is in `scheduler_events` with no setting in front of it (`hooks.py`, the `daily` list). It starts on every site the first night after the migrate: dev's tenants on a dev push, and every customer on main.
- Her decision 7 makes the dry-run count a switch-on blocker. Backups cannot be restored today (ALV-720).
- **Inferred:** on the first night it finds nothing to delete. Its clocks sit only on the three types this release creates, and those types hold no rows yet. So the risk is later, and silent (see F9).
- **Smallest fix.** A site key that is off by default. `daily()` returns at once unless the key is on. That is a setting, not a new mechanism, and it fails closed. Otherwise, write into the release plan that the count is run on every tenant before main, and record the numbers.

**F9. A tenant that follows our own error message can switch on deletion of its old CVs.** (P2.)
- `upload_hr_file` tells HR to "ask a System Manager to mark it HR only" when a tenant has its own "CV" type (`joiner_joined.py:553-556`). Once it is marked, the next migrate's `set_the_clocks` (`employee_document_retention.py:39-47`) puts the 6-months-after-exit clock on the tenant's own type. The next night, the job deletes the CVs of every leaver past that point, including files uploaded years before this slice, with no new dry run.
- This may well be counsel-compliant. But it is irreversible, and nobody would decide it.
- **Smallest fix.** Set the clocks only when `make_the_hr_only_types` creates the type, not on every migrate.

### P3: after release, tracked

**F7. Joiner audit rows of the most common no-show never end.** The C9 "never joined" route needs `closed_on` (`employee_document_retention.py:141-143`). A waiting row that nobody acts on is erased by the 90-day backstop, and it is never given a `closed_on`. Neither is an undone row. The tests keep such rows on purpose (`test_a_person_who_never_joined...`, "a row that never closed is kept"). This keeps data longer than her decision ("5 years after the joiner record closes") says, so it fails the safe way. **Her call:** count from `erased_on` when there is no `closed_on`.

**F8. The access-log rows kept by the D3 change lose their company, and have no end date.** See section 5.

### P4: noted

- `frappe.log_error(f"Could not delete ...", "Employee document retention")` (`employee_document_retention.py:119`) puts the words into the title and message slots the wrong way round, and drops the traceback. The cause of a failed delete cannot be found afterwards.
- `joiner_joined._log` and the retention summary use `frappe.logger("alvoraa").info`. On tenants that logger keeps only ERROR lines, so **these are not evidence**. The real evidence is the access-log rows (SEC-15), and the press-failure line is `.error`, so its JN code is kept. This is fine, but nobody should quote the `.info` lines as an audit.

## 3. SEC and PRIV, one by one

"Inferred" means the code says so but no test proves it.

| Item | Status | Mechanism | Proof |
|---|---|---|---|
| SEC-1 only the current reporting manager | **Met** | `_row_for_the_manager` `:160-174`: Active employee, enabled login, same company, manager now, one sentence for every refusal. HR does not press (her Q3) | `test_only_the_current_reporting_manager_may_press`, `..._who_has_been_replaced_...`, `..._made_up_row_...`, proof `..._another_company_..._cannot_press`. A manager marked Left in the same session is inferred (`_me` needs Active, `:155`) |
| SEC-2 the row reference only | **Met** | `_make_the_employee` `:242-276`; `date_of_joining=today()` | proof `test_the_press_takes_only_the_row_reference_and_the_server_dates_it`; arrival-only test |
| SEC-3 named, counted bypasses | **Met** | 4 writes and 4 reads in `joiner_joined.py`, 2 in retention; ceilings `test_portal_security_010.py:1110-1113`; no `set_user` (grep) | Ceiling test (tester ran it, OK). App-wide count 2,439 → 2,471 by `git grep` (each new file has its own ceiling) |
| SEC-4 one person, one Employee | **Partial, second eyes please** | `for_update` `:170`; `_duplicate` `:223-234`; `_leave_it_to_the_manager` | Lock proven by a spy only, not two real connections (inferred). Duplicate and HR-waits are tested |
| SEC-5 second press, no secret | **Met** | `_already` `:212-220` | `test_a_second_press_makes_nothing_new`; DOM |
| SEC-6 password once, stored nowhere | **Met** | `no-store` `:296`; one `joiner_login` path; fresh error `:329-338` | Probe P1 (10 tables, 0 hits); `test_the_password_is_nowhere...`; `test_a_press_that_fails_after_the_copies...`. Browser storage: DOM only (`JN.msg` in memory, `portal.js:12100`) |
| SEC-7 no password in a URL | **Met** | `jnWhatsApp`: share sheet, or `wa.me/` with no `text=` | DOM tests; reply has no phone key |
| SEC-8 first-sign-in lock and 7 days | **Partial** | Existing `lock_until_password_chosen`; the press re-opens and re-dates the account | Reopen tested; the 7-day expiry of a press-made login is not tested |
| SEC-9 manager cannot re-issue | **Partial** | Replaced by C2: the manager may cancel, HR re-issues | Cancel tested (AC-94 to 97); a manager calling `issue_a_new_password` is not tested (AC-49) |
| SEC-10 HR-only class | **Met on the server, second eyes please** | `hr_only` and `person_may_see`; `ticked_types` `employee_documents_read.py:73`; `open_my_document` `:352-356`; `get_my_documents` `hr_api.py:4281`; setter `people_settings.py:349-355`; copies unattached and owned by Administrator | Tester's proof module (manager, ticked Positions reader, other company); probe P5. The Desk form still shows that the rows exist (AC-67, left out by her on 20 Dec) |
| SEC-11 HR uploads private and checked | **Partial** | `store_a_file` shared with the joiner's door (`joiner_public.py`) | Private and magic bytes tested; 5 MB and 12-file caps on HR's door not tested; the Desk sidebar "Attach" not checked |
| SEC-12 one company, and branch | **Company met, branch not met** | Company: `_row_for_the_manager`, `_hr_rows`, `row_query_conditions` and `row_has_permission`. Branch: absent | Company tested; **branch fails (F2, probe P6)** |
| SEC-13 fixed reply keys | **Partial** | `ROW_KEYS["joiners"]` (`inbox_api.py`), one set covering every kind of row | Proof test: no mobile, gender, birth date or file name in the manager's rows. Exact key sets per persona are not asserted |
| SEC-14 POST, limit, CSRF | **Partial** | `methods=["POST"]` and `_limited` on all 11 doors | POST-only pinned (proof test). Rate limit and CSRF not tested; tenant `ignore_csrf` not checked |
| SEC-15 audit rows | **Partial** | `_audit(..., commit=False)` for each action; no reason text in any audit row (`:449`) | Undo, cancel, payroll, did-not-join and new-date rows counted. Press, retry, not-here and mistake rows not counted |
| PRIV-1 new fields erased | **Met for the joiner row** | `JOINER_FIELDS` 13 (`alvoraa_joiner_submission.py:44-61`); `erase` and history sweep | `test_the_erase_takes_the_reason...`, `test_no_copy_is_left_in_the_version_history`. Undo leaves copies (F1) |
| PRIV-2 reason HR only | **Met (now fixed choices, C6)** | `REASONS` `:93`, `_clean_reason` `:421-429`; HR rows only | `test_the_reason_is_one_of_five_choices...`; DOM |
| PRIV-3 retention | **Partial** | C3 job built, legal hold added (D2) | Retention suite (14 tests). F1, F3 and F4 are open |
| PRIV-4 Leadership four facts | **Partial** | `_leadership_line` `:923-942`: name, job, branch and date, own Active employee's company | DOM only; not tested on the server |
| PRIV-5 no stored notice text | **Partial** | The press writes no notice (code). The 45-day job writes a Notification Log that names the invite only | Probe P1: no password in those tables. Rows were not counted before and after; tenant Notification rules not checked |
| PRIV-6 true words | **Partial** | Desk help line (`.json:260`), C1 line | No string test; the help line is true only while R1 is not abused (F5) |

## 4. Counsel's answers against the code

| # | In the code? | Where | Label |
|---|---|---|---|
| C1 screen line | Yes, counsel's words exactly | `portal.js`, `jnLoginSheet` | Proven (read); DOM AC-93 |
| C2 manager cancel, 72 h and 6 h | Yes. Only the presser, only while the password is live, no new password | `cancel_password_now` `:476-505`; wording "72 hours ... Data Protection Board and 6 hours ... CERT-In, counted from when YOU find out" | Proven; AC-94 to 98. Counsel has not yet seen the built wording (04 §6.7). The baseline's CERT-In row is 118 days old; I did not re-check it today |
| C3 offer letter 5 years after exit, CV 6 months after exit, notes 12 months after joining | Yes: `CLOCKS` = 60/Exit, 6/Exit, 12/Joining | `employee_document_retention.py:33-34` | Proven; `test_the_three_types_carry_counsels_numbers`. Gaps F1, F3, F4, F9 |
| C4 45 days | Yes: cancelled rows from `closed_on`, waiting rows from the agreed date | `joiner_housekeeping.py:122-131, 263-282` | Proven; AC-106 to 108. **Also hits people who arrived (F3).** 45 is a tenant setting (`alvoraa_joiner_document_days`) |
| C5 Leadership four facts | Yes | `_leadership_line` | Proven (read); DOM only |
| C6 fixed reason, free text refused | Yes, refused on the server, not trimmed | `_clean_reason` | Proven; test |
| C7 gender and DOB wiped at 45 days | Yes on the joiner row, with the history swept | `_clear_the_early_fields` `:287-301` | Proven; AC-114. **Not on the undo path (F1).** "Prefer not to say" appears only if the tenant's Gender list has it (production not checked) |
| C8a own CV and offer letter, never notes; manager none | Yes | `person_may_see`; `open_my_document`; `get_my_documents` | Proven; tests AC-115 to 118. Widens R1 (F5) |
| C8b undo | Yes. HR Manager or System Manager, own company, 7 days; Payroll and Leadership lines | `undo_the_press`, `_undone_lines` | Proven; AC-119 to 125. **Leaves files and a Deleted Document copy (F1)** |
| C9 audit 5 years after exit, or 5 years after the row closes | Yes, for "Joiner…" sources, by joiner row name, legal hold respected | `_due_audit_rows` `:130-147`, `delete_the_audit_rows` | Proven; AC-126 to 131. Backstop-erased and undone rows never close (F7) |

## 5. Can the deletion jobs reach outside their scope?

| Case | Answer | Label |
|---|---|---|
| Other sources in the access log | Not touched. The delete needs `source` in the "Joiner…" list **and** `reference_name` = the joiner row (`:154`) | Proven; `test_someone_who_left_over_five_years_ago...` keeps a Check-in photo row with the same `reference_name` |
| A tenant's own document types | Not touched today (`set_the_clocks` needs `hr_only`). **Reachable later through F9** | Proven; `test_a_tenants_own_type_of_the_same_name_gets_no_clock` |
| An empty date | Safe. Exit types need `relieving_date is not null` and status Left; the joining type needs `date_of_joining is not null`; the 45-day clock uses `between 2000-01-01` | Proven (read); tests |
| Left with no relieving date | Kept and counted | Proven; `test_left_with_no_relieving_date_is_kept_and_counted` |
| Legal hold (D2: the joiner row that made the Employee) | Kept by both jobs. An Employee with no joiner row has no hold to read, because the app has no Employee-level hold | Proven (read `employee_document_retention.py:57`); tester's AC-104 test (fixed in round 1; I did not re-run it) |
| **Files that share bytes or were edited by hand** | **Not safe (F4)** | Demonstrated, probe P4 |

## 6. The D3 change, and what its rows should be kept for

**What it does** (`:648-654`). Before the undo deletes the Employee, every access-log row linked to that Employee loses the link. If its `reference_name` was empty, it gets the joiner row's name instead. These rows are "Employee document", "Private detail" and similar: the record of who opened the new person's CV or photo. They still carry `employee_name`.

**Two side effects.**
1. They **lose their company scope.** These rows have no `company`. With the employee link gone, only a System Manager can see them (`register_notice.py:987-992`). HR of that company can no longer see who opened the CV. That fails the safe way, but it hides the evidence from the people who would use it.
2. **No job ever deletes them.** Their sources do not start with "Joiner".

**My advice, for her decision.**
- **(a) Recommended.** In the undo, also set `company` on those rows (from the joiner row). Then end them on the same clock as the joiner's own audit rows: 5 years after the joiner row closes. The person never joined, so this matches her 19 Dec rule. It also stays above the one-year log minimum that `01c` §4 records under DPDP Rule 6. It is one extra field in the undo, plus one more condition in the C9 pass: rows whose `reference_name` is that joiner row and whose `employee` is empty.
- **(b)** Keep them with no end date, like every other "Employee document" row on the site. That is consistent, but it is indefinite retention, which counsel's 18 Sep 2026 position rules out.
- **Either way.** The access log as a whole (every non-joiner source, including the new "Employee document deleted by retention" rows) has no retention rule at all. That is older than this slice. It needs its own ticket and its own answer from counsel.

## 7. The privacy notice draft against the code

These lines are **not true today**:

1. **"ID documents: While you work here, and 5 years after you leave."** False. Nothing deletes ID documents after exit. The 5-year rule only counts them (`joiner_housekeeping.py:93-119`, "nothing deleted").
2. **"If you do not join: your documents, gender and date of birth are deleted 45 days after…"** False after an undo (F1): the copies and a Deleted Document copy stay with no end date. Also, 45 is a tenant setting.
3. **"gender (you may choose 'Prefer not to say')"** True only where the tenant's Gender list has it. Production tenants are not checked, and adding it waits for her word.
4. **"Your manager confirms that you have arrived. This creates your employee record and copies your documents to it."** True only if the form was sent with gender and date of birth. Otherwise HR finishes the record, and under F3 the documents may be gone by then.
5. **"Your CV and offer letter: You and HR."** Not true if the manager signs in as the joiner with the starting password (F5). The screen tells them not to; nothing stops them.
6. **"Your ID documents: You and HR."** False on a tenant that ticked ID types for managers or Positions readers (slice 100 setting).
7. **"Your name, job, branch and joining date: HR, your manager, and the Leadership team."** Incomplete. **Payroll** sees the same four on its task row and on the undo line.
8. **"Your gender and date of birth: HR."** Not checked. After the press they sit on the Employee record, readable by whoever can read that Employee on Desk.
9. **"Record of who confirmed your joining … 5 years after you leave."** True for people with a relieving date. A Left record with no relieving date keeps them with no end, which is the safe default, but the notice should say so or HR should fill the date.
10. **"It can be cancelled straight away."** True for HR. The manager can cancel only if they pressed and the password is still live.

True as written, with the default settings: the 7-day link and password; the 180-day rule for other details; the CV, offer-letter and interview-notes periods (subject to F4); the reason being HR only and from a fixed list; and seeing your documents in My documents. **The Hindi text: not checked for meaning.** I checked only that it follows the English section by section.

## 8. Worries (not findings: I cannot yet write the full who-sees-what sentence)

- **The first-sign-in lock lets people in if it crashes** (`auth.py:373-376`, from an earlier slice). Counsel's safeguard list says the first sign-in "fails closed". This slice hands that first sign-in to the manager. Ask counsel whether the earlier design still satisfies the safeguard.
- **The joiner row's `user` can be set through the API by HR** (`read_only` is not enforced on a save). The press then resets that account's password and hands it to the manager. The unique `user` column and the duplicate check (`:226`) block the obvious targets. I did not find a reachable victim.
- **On a site with `developer_mode` on**, an error after the password is made would be saved with its variables (`app.py:449`, `get_traceback(with_context=True)`). Frappe hides variables named `password`, but not a dict key called `message`. Not checked: whether dev.alvoraa.co has `developer_mode` on.
- **Not checked, needs DevOps:** `ignore_csrf` in each tenant's site config, and any tenant Notification rule on Employee insert (PRIV-5).

## 9. What must exist before each control can be seen working (lesson 1)

- No real tenant has a joiner row with the new block yet. Every count of "0 rows" means nothing until HR fills one.
- The password controls (SEC-6 to 8) show only where `allow_login_using_user_name` is on, or with the account id in the message. I did not re-check which tenants have it on.
- C3 and C9 find nothing on day one. Their first real deletions are 6 months (CV) or 12 months (interview notes) after the first press-made leaver or joiner. F4 and F9 will not show up in any count before then.
- F2 shows only where an HR login holds a Branch User Permission. I did not count those on any tenant.

## 10. Residual risk

| # | Risk | Kind | Owner | Accepted |
|---|---|---|---|---|
| R1 | The manager can take over the joiner's account. **Now this includes the CV and offer letter (F5)** | Dangerous debt, escalate now | Surbhi | 19 Dec 2026, for the narrower risk. **Not yet for the widened one** |
| R2 | A ghost Employee after a press for a no-show; undo exists for 7 days | Intentional trade-off | Surbhi | Not recorded |
| R4 | The password sits in WhatsApp and the clipboard for up to 7 days | Intentional trade-off | Surbhi | 19 Dec 2026 (D3) |
| R7 | AC-67: Desk users who can read the Employee see that CV, offer letter and notes rows exist (not the files) | Acceptable simplification | Surbhi | 20 Dec 2026 ("Leave it out") |
| R8 | The access log outside the joiner sources has no retention rule | Temporary debt (a ticket and counsel remove it) | Surbhi, after counsel | Not yet |
| R9 | The retention job runs on every site after the migrate (F6), and backups cannot be restored (ALV-720) | Dangerous debt until F6 is fixed or the count is run per tenant | Surbhi | Not yet |

## Subtract pass

I removed: a P4 about `_me` picking one of two Active records (it fails closed); a finding on the HR Desk sidebar "Attach" (it is older than this slice and not checked, so it is listed under SEC-11 only); and a separate table of tests (the SEC table names them). Nothing in the findings could go without losing a scenario.

---

## Re-verification after fix round 2 (20 Dec 2026)

**Reviewed:** branch `slice/189-joiner-joined-handover`, head `efe5e66f` (fix commits `0a5c05aa`..`efe5e66f`). Bench `a189-bench`, site `test_site`. I read the fix diff and the changed functions. I ran one probe (below), with invented people only, as the slice's own test base, with `frappe.in_test` on, so nothing went onto the queue.

**Verdict: SHIP WITH FIXES, one P1 left.** Six of my seven items are fixed or accepted. But **F2 is only partly fixed: three older HR doors still open any joiner row by name, with no company or branch check.** I showed one of them handing a branch-limited HR Manager another branch's joiner details, mobile number included. It must be fixed before the push to dev, because AC-138 says "every HR door".

**Lesson 6 still applies.** I wrote SEC-12 and I am marking it. The finding below is plain enough to check by reading four lines.

### What I ran (probe R2, scratchpad, not committed)

HR Manager limited to "S189 Branch A" by a Branch User Permission. Rows in branch A, branch B and no branch.

| Check | Result | Label |
|---|---|---|
| Home (`_hr_rows`) | Only branch A (slice test `test_home_shows_only_the_branch...`; not re-run by me) | Proven by code read, tested by the engineer |
| Desk list (`get_list`) | Only branch A (slice test `test_desk_lists_and_opens_only_the_branch`) | Proven by code read, tested by the engineer |
| Open by URL (`frappe.desk.form.load.getdoc`, what the Desk form calls) | A opened; B refused; no-branch refused | **Proven, probe R2** |
| `joiner_invite.export_submission` on the branch-B row | **Returned the file, with the mobile number in it** | **Proven, probe R2** |
| HR Manager saves `keep_months` 6 on "CV" (form save, and `frappe.client.set_value`) | No error, value stays blank | Proven, probe R2 |
| System Manager saves the same | Value sticks (I set it back to blank after) | Proven, probe R2 |
| Clocks on `test_site` now; C3 due rows; C9 due rows | none; 0; none | Proven, probe R2 |

Left behind by the probe: one "Joiner export (masked)" access-log row and one user `s189smprobe` (both invented). The 906 queued jobs were not touched.

### The F-items

| Item | Status | Where | Label |
|---|---|---|---|
| F1 undo leftovers | **Fixed** | Copies deleted by name after the commit (`joiner_joined.py:687`, `employee_document_retention.py:157-166`); Employee deleted with `delete_permanently=True` (`joiner_joined.py:661`). A refused undo keeps every copy | Proven by code read; test `TestUndoLeavesNothingBehind` (I did not re-run it). Frappe deletes the Employee's Version rows in a queued job after the commit (`frappe/model/delete_doc.py:204-210`): on a site with a worker that runs, inferred |
| F2 branch scope | **Partly fixed** | Fixed: Home `:855-859`, Desk list `:1033-1036`, open `:1053-1054`, and the 189 doors through `_hr_row` → `check_permission`. **Not fixed: `export_submission` (`joiner_invite.py:821`), `purge_submission` (`:957`) and `make_sign_in` (`:542`) read the row with `frappe.get_doc` and never check it.** See F10 | Proven (probe R2) for export; inferred by code read for purge and sign-in |
| F3 arrived rows | **Partly fixed** | 45-day pass skips rows with `joined_on` set (`joiner_housekeeping.py:268`), so HR's files, gender and date of birth stay. **The 90-day backstop (`:220-233`) still erases the whole arrived row**, HR's CV and offer letter with it. Needs her word (default: keep until HR links the record or marks did not join) | Proven by code read; test `TestAnArrivedPersonIsNotANoShow` |
| F4 file address | **Fixed in the retention job** | Only this person's own File rows, by name (`employee_document_retention.py:121-145`, used at `:176`). **Still open:** slice 100's `remove_employee_document` deletes by address (`employee_documents_read.py:310`). Older than this slice; needs a ticket | Proven by code read; test `TestOnlyThisPersonsOwnCopyIsDeleted` (not re-run) |
| F5 R1 widened | **Accepted** by her, 20 Dec 2026 (`00-impact-analysis.md` "Her decisions after the review round") | n/a | Recorded |
| F6 no switch | **Fixed** | No migrate writes a clock (`set_the_clocks` removed). `_types()` needs one of the three names, HR only, a number and an explicit start (`employee_document_retention.py:74-79`); C9 does nothing with no clock (`:211`). Only System Manager can write the two fields (permission level 1, JSON; Frappe resets them on insert and on save, `document.py:483, 592, 1021-1033`) | Proven, probe R2 |
| F7 tenant's own type; no close date | **Own type fixed. Close date partly** | A tenant's own type can never carry a clock (name filter `:75`). Erase now stamps `closed_on` (`alvoraa_joiner_submission.py:311-314`). An undone row gets one only when it is later erased, cancelled, or hired and leaves. That keeps data longer, so it fails the safe way | Proven by code read; test `TestClosedWhenErased` |
| F9 our error message switches deletion on | **Fixed** (same change as F6) | Marking a type HR only no longer sets a clock | Proven by code read |

**"A blank site deletes nothing" is true for the new C3 and C9 jobs only.** The slice 079 clocks still run on every site: joiner-row documents of people who did not arrive go at 45 days (and now gender and date of birth with them, counsel C7), and untouched rows go at 90 days. That is counsel's design and was approved before this slice; it is not something the blank "Keep for" fields switch off.

### New finding

**F10. Three older HR doors ignore the company and branch rule.** (Major, P1. SEC-12 and AC-138 not met.)
- **Who and what.** An HR Manager limited to branch A (or to company A on a multi-company tenant) calls `export_submission` with the name of a branch-B joiner row. They get every typed detail of that joiner: mobile, email, address, emergency contacts, gender, date of birth. With `purge_submission` they can erase that row. With `make_sign_in` (HR User is enough) they can make that joiner's sign-in and receive the password.
- **Demonstrated.** Probe R2: the export returned the file with the branch-B mobile number. Purge and sign-in: code read only.
- **Not a new exposure on production.** Before this slice the joiner row had no company rule at all. The slice is what promises the scope, and these doors break the promise. Row names are a guessable series.
- **Smallest fix.** In those three functions, read the row with `joiner_to_employee._the_submission(submission, ptype)` instead of `frappe.get_doc`, as the 189 doors already do. Read for export, write for the other two. `cancel_invite` (`:662`) is covered by its own `doc.save()` (inferred). Add the three doors to `TestBranchScope`.

### Noted, not blocking

- `_undone_lines` (`joiner_joined.py:968-990`) is scoped by company, not branch. It shows name, job, branch and a date only. P4.
- If `delete_the_copies_of` fails half way, the undo has already committed and nothing retries. P4.
- On a site with its own permission rows for Employee Document Type, I did not check that `let_system_managers_set_the_clocks` leaves no other role with level-1 write. No such site exists in the repo to test on. Not checked.

### The privacy notice draft (`10-privacy-notice-draft.md`, not changed since `9eb130a2`)

My section 7 listed ten lines, not eight. Fix round 2 made one of them true and two more lines untrue, because deletion now ships off.

| Line in the draft | Still untrue? | True wording to use |
|---|---|---|
| ID documents: 5 years after you leave | Yes | "ID documents: kept while you work here. We have not yet set when they are deleted after you leave." |
| If you do not join: 45 days | **Now true**, except the number is the employer's setting | "...deleted [45] days after..." (the employer fills in 30 to 60) |
| Gender: you may choose "Prefer not to say" | Not checked per tenant | Keep only where the tenant's Gender list has it; otherwise remove the brackets |
| Your manager confirms ... creates your record and copies your documents | Yes (90-day backstop, F3) | "Your manager confirms that you have arrived. HR then creates your employee record and keeps your documents with it." |
| CV and offer letter: You and HR | Yes (R1, accepted) | "You and HR. Your manager must never sign in as you; if you think someone did, tell HR." |
| ID documents: You and HR | Yes, where a tenant shares ID types (slice 100) | "You, HR, and anyone your employer allows to see ID documents for their role." |
| Name, job, branch, date: HR, manager, Leadership | Yes | Add "and the Payroll team" |
| Gender and date of birth: HR | Not checked | "HR, and others your employer allows to read employee records." |
| Record of who confirmed your joining: 5 years after you leave | **Yes, more than before**: C9 does nothing until a clock is set, and a Left record with no leaving date is kept | "We keep this record. We will delete it 5 years after you leave once our deletion schedule is switched on." |
| It can be cancelled straight away | Yes | "HR can cancel it straight away. Your manager can too, if they pressed Joined and you have not signed in yet." |
| **New:** section 4 offer letter 5 years, CV 6 months, notes 12 months | **Yes, on every site where the clocks are blank** | Give these lines only to staff of a site where a System Manager has set the three clocks |

### Residual risk changes

| # | Risk | Kind | Owner | Accepted |
|---|---|---|---|---|
| R1 | Manager signs in as the joiner and reads the CV and offer letter | Dangerous debt, accepted | Surbhi | 20 Dec 2026 |
| R9 | Retention job runs on every site after migrate | **Closed** by F6 (ships blank) | n/a | n/a |
| R10 | Arrived-but-unfinished row erased at 90 days (F3 second half) | Temporary debt (her decision removes it) | Surbhi | Not yet |
| R11 | Slice 100 removal deletes by address (`employee_documents_read.py:310`) | Temporary debt (a ticket removes it) | Surbhi | Not yet |

**Subtract pass.** I removed a re-listing of SEC rows that did not change, and a worry about the `KEPT_BY_UNDO` marker being typed into a reason (I found no door that lets a user write that reason). Nothing else could go.

## Re-check after fix round 3 (20 Dec 2026)

**Verdict: SHIP.** The one open P1 (F2, four HR doors skipping the branch and company rule) is closed. The new arrived-row reminder carries no personal data. One P3 note below. I reviewed fix round 3; I did not write it.

Read at head `0b330034`, worktree `.claude/worktrees/189-joiner-joined-handover`. Probe on bench `a189-bench`, site `test_site`. The bench's `joiner_invite.py` has the same four `_the_submission(submission, ...)` calls as the worktree (checked with grep inside the container).

### F2: the four older doors (was P1)

| Door | What it does now | How I know |
|---|---|---|
| `export_submission` (`joiner_invite.py:830`) | `_the_submission(submission, 'read')` before the audit row and before any file is built | **Proven by running it** (below) and read in code |
| `purge_submission` (`:969`) | `_the_submission(submission, 'write')` before `erase` | Read in code; test `test_purge_refuses_another_branchs_joiner...` (not run by me) |
| `make_sign_in` (`:545`) | `_the_submission(submission, 'write')` before any state check or account is made | Read in code; test `test_cancel_and_make_sign_in_refuse...` (not run by me) |
| `cancel_invite` (`:668`) | `_the_submission(submission, 'write')` before the status change | Same as above |

`_the_submission` (`joiner_to_employee.py:59-83`) checks the doctype right first (no existence oracle), then `doc.check_permission(ptype)`, which runs the app's `has_permission` hook `joiner_joined.row_has_permission` (`hooks.py:845`). That is the refusal line.

**Probe R3** (scratchpad `probe_r3.py`, not committed; built on the `TestBranchScope` fixture, invented people only). Acting as `s045.s189hrbr@example.com`, roles Employee and HR Manager, with one User Permission: Branch = "S189 Branch A".

- Export of the branch-B joiner: **refused, PermissionError.** No file.
- Export of a joiner with no branch: **refused, PermissionError.**
- Export of the own-branch (A) joiner: file returned, 1021 characters. This is the control, so the refusals are not a broken export.

Clean-up: the fixture's `tearDown` removed the User Permission and the three joiner rows (0 left after). The user `s045.s189hrbr@example.com` was created at 16:43 today, before my probe, by the test suite's own fixture; I left it.

### The arrived-row reminder (AC-142 to AC-145, `joiner_housekeeping.py`)

- **Who gets it:** only `invited_by` on the row, the HR person who issued the invite (`_remind_hr_to_finish_the_arrived`). Read in code.
- **What it carries:** the subject "A joiner arrived, and the record is not finished" and a body with the invite reference and the day count. The reference is a random hash (`autoname: hash`). No name, number, branch or file. Read in code. So it adds nothing beyond what that HR person could already see. **Inferred:** if that person has since lost the right to the row (moved branch, lost the role), they see a meaningless reference, and opening it is refused by the same `row_has_permission` hook.
- **Email copy:** Frappe's `Notification Log.after_insert` can also email the same body (installed Frappe `012667b`, `notification_log.py:61-66`). Same words, reference only. Email is muted bench-wide today. Inferred from reading; not sent.
- **The backstop leaves the row alone:** `_not_arrived_unfinished` only lets through rows with no Joined press, or rows that already have an Employee. The "will be deleted" warning uses the same filter, so an arrived row is not falsely warned. Read in code; the test `TestAnArrivedRecordIsRemindedNotErased` exists, I did not run it.
- **Once only:** stamped in `warned_on` after a successful send; an older pre-arrival warning does not count. Read in code.

### P3 note (after release, tracked)

**An arrived row whose inviter is gone is kept with no end date and nobody is told.** If `invited_by` is empty, the reminder skips the row (`if not row.invited_by ... continue`), and the backstop no longer erases it. If the inviter has left, the bell goes to someone who will not act. The personal data then has no clock. This is her decision working as designed (keep, not erase), but the row needs a person. Smallest fix: send to the company's HR when `invited_by` is empty or disabled. Owner: Surbhi to decide. Not a blocker: the row stays inside the branch and company rule while it waits.

### Not checked

- I did not run `bench run-tests` (the test engineer was using the bench). The four new `TestBranchScope` tests and the reminder tests are read, not run by me.
- I did not run purge, cancel or make sign-in as the limited user. They are read in code only.

### Residual risk changes

| # | Risk | Kind | Owner | Accepted |
|---|---|---|---|---|
| R10 | Arrived-but-unfinished row erased at 90 days | **Closed** by fix round 3 (her decision, 20 Dec 2026) | n/a | n/a |
| R12 | Arrived row with no live inviter kept with no end date | Temporary debt (a fallback recipient removes it) | Surbhi | Not yet |

**Subtract pass.** I removed a line re-checking the export's masking (unchanged since round 2) and a worry about the settings check in `make_sign_in` running before the scope check (it reveals nothing about the row). Nothing else could go.
