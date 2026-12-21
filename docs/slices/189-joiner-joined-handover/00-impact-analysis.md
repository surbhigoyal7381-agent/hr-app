---
slice: 189-joiner-joined-handover
artifact: 00-impact-analysis (impact analysis and strategy only; no code written)
author: hrms-fullstack-engineer
date: 2026-12-19
status: for Surbhi's approval. Nothing below is built.
risk tier: 1
---

# Slice 189: impact analysis and strategy

**Labels:** **proven** = I read the line (file named). **inferred** = follows from what I read. **not checked** = I did not look. I ran no test, no container, no server command, no commit. The only command that touched the network was `git fetch origin dev`.

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/189-joiner-joined-handover`, branch `slice/189-joiner-joined-handover`, HEAD `318f8249`. Every file in the slice folder (the long ones by section, ends included: brief decisions, 01b v2/v3/design/payroll-role, 01c with her answers, 07 §1-3 with her decisions, spec 1-716), prototype-v3 not opened (the spec quotes it; **not checked** by me). Code: `joiner_to_employee.py`, `joiner_login.py`, `joiner_housekeeping.py`, `joiner_invite.py` (385-445, 517-700, 875-947), `joiner_public.py` (60-330, 330-800), the joiner DocType JSON and controller, `alvoraa_joiner_submission.js` (1-120, function list), `home_api.py` (1-140, 690-834), `inbox_api.py` (60-110, 200-420, 1130-1210, 1295-1451), `employee_documents_read.py`, `hrms/.../employee_documents.py`, `hrms/.../employee_document_type.json`, `people_settings.py` (262-300), `auth.py` (760-880, 935-990), `settings.py` (262-345, 570-590, 875-905), `hooks.py` (grep), `overrides/employee.py` (docstring), `portal.js` (9150-9520, 9671-9700), `joining.html` (360-392, 560-592).

## 0. Branch state (asked for first)

| Fact | Value | Label |
|---|---|---|
| Fetched | `git fetch origin dev` done | proven |
| Merge base with `origin/dev` | `b0553902` | proven |
| This branch vs `origin/dev` | **16 ahead, 14 behind** (`git rev-list --left-right --count HEAD...origin/dev`) | proven |
| Not rebased, not committed, not pushed | as told | proven |

**What came in (14 commits, read as stat only, not rebased):** ALV-729 (Data review for System Managers: `data_review.py`, `frame_api.py`, `hr_api.py` 9 lines, `portal.js` 10 lines, `next-frame.js`, six test files), ALV-724 measurement notes (`92c0d821`), and a CI Node-24 change (`.github/workflows`). **None touches the joiner files.** It does touch `portal.js` (7 added, 3 removed) and `hr_api.py`, both files I will edit, so I rebase before any build.

## 1. Bad news first (things the spec and the code disagree on)

1. **The spec puts the New joiners card on `get_home`. The live portal does not call `get_home`.** Proven: `grep get_home portal.js` finds nothing. The live Home (`/hrms-employee`) draws "Pending for you" from `inbox_api.get_inbox` (`portal.js:9335`) and the bell from `get_nav_counts`. `get_home` is read only by `next-home.js`, on `/hrms-employee-next`, which `hrms_employee_next.py:1-24` says "does not exist on production" (404 without the `portal_preview` flag, System Manager only) and `portal.js:9188` calls "discarded". **So G4, `HOME_KEYS` going from 9 to 10, AC-18, AC-66, AC-68, AC-70 to AC-72 point at a page no manager sees.** My fix: an inbox Part (section 5, change C4). Spec ACs need re-pointing, not re-writing.
2. **The press cannot meet the 500 ms budget (AC-38).** Proven (commit message `92c0d821`, read): today's link press, which saves one Employee, measured **2,289 ms median on dev** after ALV-724's fix (4,382 ms without it), with no HTTP or sign-in cost in that figure. Slice 182 itself measured 7.9 to 9.1 s on dev before that fix (`08-dev-checks.md`, quoted in 182's notes). An Employee **insert** plus file copies cannot be faster. Honest budget: **about 2.5 s on dev, shown with a "Saving..." sheet**, never 500 ms. This is a **degrade** and needs her to accept the number (open question Q1).
3. **HR's company scope is not enforced on the joiner doctype today.** Proven: `hooks.py` has no `permission_query_conditions` or `has_permission` entry for "Alvoraa Joiner Submission" (grep), and the DocType JSON gives HR Manager and HR User read and write with no company condition. `permitted_companies()` (`access.py:238`) is a helper, not a doctype rule. Frappe's own `File` permission follows the parent document, so **any HR Manager who can open a joiner row can open its CV and offer letter by link**. AC-8, AC-57, AC-67, AC-69 and SEC-12 cannot pass without one `has_permission` and one `permission_query_conditions` hook (section 5, C9). The offer letter holds pay, so this gap matters more once the slice ships.
4. **Her answer on "His manager cannot mark him" removes a branch of the press.** She said HR acts "from her new joiner form as it works today". So SEC-1(b) and AC-20 (HR presses Joined) go. But SEC-4 says HR's `details_for_a_new_employee` must refuse while a manager row waits. **Both together leave HR stuck when the manager has Left.** Fix: that refusal applies only while the manager *can* press (Active, same company, enabled login); otherwise HR's form path stays open. Needs her one-line yes (Q3).
5. **"Share the existing login id" when the username switch is off: today's message carries no login id at all.** Proven: `make_the_login` returns `{"reason": "switch_off"}` from `why_not` (`joiner_login.py:121-122, ~196-198`) before any message is built, and `_the_message` takes only `username`. So there is nothing to "keep sharing". Candidates are in section 7; **she must pick one** (Q2).
6. **Her OQ-2 decision (row waits up to 4 months, link closes at 7 days) collides with how a closed link works.** `end_the_sign_in` (`joiner_invite.py:667-760`) disables the account, deletes **all** its roles, releases `mobile_no`, destroys the password. The press then finds an account with no joiner role and `why_not` answers `no_account` (`joiner_login.py:123-125`). The press must **reopen** that account. Nobody wrote that path. Also the nightly job would call `end_the_sign_in` every night on an already-closed account and write an Error Log line each time (the ALV-590 guard `:690-700` logs a refusal for "not a joiner's account"). Both fixed in section 5, C6.
7. **A row whose form was never sent still expires at day 7 (her decision 3).** Then HR's date, manager, CV and offer letter on that row are on an `Expired` row, and the manager never sees it. HR must "Invite again" and re-enter. That follows her words, but it is a loss she may not have meant (Q4).
8. **Identity documents on a waiting row now live up to about 165 days** (120 days ahead plus the 45-day clock starting at the joining date) against counsel's 30 to 60 (`joiner_housekeeping.py:10`). She added this as C4. **It degrades compliance until counsel answers**; it is a switch-on blocker, not a build blocker.
9. **HR's three file types would show on the joiner's own form if a tenant ticked them.** `joiner_public._document_types()` reads the joiner tick; a joiner upload of type "CV" **replaces** HR's file of the same stem (`upload_invite_file`, `same = [... _is_the_file_for ...]`, `joiner_public.py:~712`). Fix: `_document_types()` drops `hr_only` types (one line, protects both the form and the upload).
10. **Gender and date of birth cannot go in `COLUMN_FOR_TICK`.** Proven: five test files pin it at 9 entries (`test_joiner_098_pins.py:61`, `test_joiner_098_files.py:355`, `test_joiner_098b.py:116` and others), it is the "tick" list HR chooses from, and `test_joiner_to_employee_082.py:220` pins the prefill payload to it. And `JOINER_FIELDS` is pinned at **10** (`test_joiner_078.py:383`). Gender and DOB go in `JOINER_FIELDS` (12) and a new always-asked pair, not in the tick map. `joining.html` draws every field as `<input type="text">` (`:565-583`), so it needs a select and a date input.
11. **The migrate step the spec describes would fail a test.** Creating the three document types "at migrate" must also run on a new tenant: `test_install_hooks_parity.py` fails any `after_migrate` entry that is not also in `after_install`. And setting `hr_only=1` on a type that **already exists** with that name (e.g. a tenant's own "CV") would silently remove it from the joiner's form and from managers who may read it today. **Not checked:** which tenants already have these names. I recommend: create if missing, never flip an existing one, report the clash (Q5).
12. **`SEC-3` lists only writes as bypasses.** The Home rows are read for people who hold no read right on the joiner table (a manager, Leadership). Those reads are bypasses too and must be counted in the `CEILINGS` entry (section 5, C5).
13. **Day-one punches may be lost.** From memory notes (not re-checked): DTC's biometric sync skips an unknown device id for good, and a shiftless punch is lost on rebuild. The press makes an Employee with no `attendance_device_id`, `default_shift`, or `holiday_list`. The payroll task is how that is fixed, so the task text and the manager's "tell payroll today" must be loud. Risk R-ATT below.

## 2. Cross-module reach

| Area | Touched | How | Label |
|---|---|---|---|
| `alvoraa_portal` | **Yes, main** | 1 new module; edits to the joiner DocType, `joiner_to_employee`, `joiner_login`, `joiner_housekeeping`, `joiner_invite`, `joiner_public`, `inbox_api`, `employee_documents_read`, `people_settings`, `hr_api`, `hooks.py`, `portal.js`, `joining.html`, Desk JS, `en.csv` | proven by reading |
| `hrms` (our own copy in this repo) | Yes | `Employee Document Type` (one Check), `employee_documents.py` (no change expected), `alvoraa_org_structure/settings.py` (one key), reads `Salary Slip` | proven |
| `erpnext` | Read and write | `Employee` insert with existing fields; `Gender`, `Branch`, `Designation` links. ERPNext's own `employee.json` is not in this checkout, so its required-field list comes from 01c, **not checked by me** | not checked |
| `frappe` | Read | `File` privacy, CSRF, `rate_limit` | proven (cited by 01c) |
| `alvoraa_goals`, `alvox_compensation`, grace | **No** | No file of theirs is named. `goal_checkins` is an existing inbox part; I do not touch it | proven by grep of the planned files |
| New app, queue, worker, container, nginx route, cache | **No** | | design |

**HRMS domains.** Org structure (reports_to, branch, designation set once at the press). **Attendance:** `date_of_joining = today()` in the site's time zone, so no back-dated Absent marks (the trap in `joiner_to_employee.py:10-16`); the open risk is R-ATT above. **Payroll:** a warning when a Salary Slip already covers the first day. **Employee documents:** three new HR-only types. Leaves, appraisals, goals: not touched. **Hooks that fire on the press insert** (proven, names read): `manager_scope.on_employee_update`, `own_record_permission.on_employee_update` (gives the manager a permission over the new person at once, as for any report), `leaver_report`, `advance_access`, `employee_documents.fill_checklist`, `hiring.place_hire`, `update_job_applicant_and_offer`. What each does to a brand-new Employee: **not checked**, to be read at build.

## 3. Personas

| Persona | What changes | What they must not get |
|---|---|---|
| **CXO** (System Manager = every company) | Same Home card as HR for all companies; Leadership line only if they also hold the Leadership role | Nothing new beyond HR's own view |
| **HR Manager / HR User** (own companies) | Joining block on the joiner row; one HR card (payroll task, retry copy, not-here-yet, details-not-sent, pressed-by-mistake); set a new date; mark did not join. HR User may do the same as HR Manager (`HR_ROLES_WIDE`) except the payroll task when a payroll role is set | Another company's rows (needs C9) |
| **Payroll-role holder** (DTC: "Payroll team", 2 people, one also HR Manager, from 01b, read 19 Dec) | The task and the warning, own company, nothing else | The reason text, the joiner row on Desk |
| **Reporting manager** | New joiners card; Joined, Not here yet, the sign-in message once, "Pressed by mistake? Tell HR" | CV, offer letter, pay, phone, address, the reason after sending |
| **Joiner / new employee** | Two more questions on the form; welcome card 7 days | HR-only files, the reason |
| **Everyone else** | Nothing | Even the existence of a row |

## 4. Callers of everything I plan to change (grep, counted)

Method: `grep -rnE '\bname\b'` over `alvoraa_portal` and `hrms/hrms`, `.py .js .html .json`; "code" excludes `/tests/`; counts include the `def` line and comments. Script at `/private/tmp/claude-501/s/491756322270/scratchpad/callers.sh`, run on this worktree at `318f8249`. Counts say "how many places mention it", not "how many call it". **Where I name callers, I read them.**

| Function / name | Code refs | Test refs | Where (read) | What I change |
|---|---|---|---|---|
| `joiner_login.make_the_login` | 3 | 0 direct | def; `link` (`:338`); `_issue` (`:478`) | add a keyword for the press: skip the `switch_off` refusal, accept a closed-but-waiting account, take the help-line name. Defaults keep HR's path exactly as today |
| `joiner_login._the_message` | 3 | 7 | def; `make_the_login`; `_new_message` | one new argument `who` (default = today's `get_fullname()`), and a login-id variant when username sign-in is off. Default call unchanged, so the 7 tests stay |
| `joiner_login.why_not` | 15 (14 are other modules' own `why_not`, unrelated) | 14 | `make_the_login`, `the_state` | none, unless Q2 picks "no username"; then the switch test moves into the caller |
| `joiner_login.link` / `the_state` / `_issue` / `_new_message` | 4 / 3 / 2 / 3 | 0 direct | `link_the_employee`, controller `onload`, HR buttons | none (HR path unchanged) |
| `joiner_to_employee.details_for_a_new_employee` | 2 | 16 | `alvoraa_joiner_submission.js`, def | refuse only while the manager can still press (Bad news 4) |
| `joiner_to_employee.link_the_employee` | 6 | 28 | JS, controller comment, `joiner_login`, `joiner_public`, def | same guard; copies the three HR types too |
| `joiner_to_employee._copy_the_documents` | 2 | 0 direct | def, `link_the_employee` | type list = joiner's asked types **plus** the `hr_only` types. The press calls it unchanged otherwise |
| `joiner_to_employee._must_be_ready`, `_the_submission` | 3 / 6 | 0 direct | the three endpoints; `joiner_login` | none (the press has its own stricter check) |
| `joiner_housekeeping.expire_the_dead_sign_ins` | 3 | 1 | `daily()`, `auth.py` (comment), def | waiting rows: close the account, keep the status |
| `_delete_the_documents_sooner` / `_erase_the_untouched` / `_warn_hr_before_the_backstop` | 3 / 2 / 2 | 5 / 2 / 2 | `run_daily`, `daily()` | clock start = `agreed_joining_date` for a waiting row |
| `_erase_the_ones_who_did_not_join`, `_erase_the_redundant_copies` | 2 / 2 | 4 / 9 | `run_daily` | none |
| `joiner_invite.end_the_sign_in` | 14 | 12 | controller `_close_the_sign_in`, `cancel_invite` path, `auth.py`, login page words | quiet early return when the account is already closed (no refusal log, no Error Log) |
| `joiner_invite._write_joiner_row` | 8 | 5 | `joiner_invite`, `joiner_login` | none; the new module calls it with `commit=False` |
| `joiner_invite.hr_contact` | 9 | 8 | invite, login, public | none |
| `joiner_invite.make_sign_in` | 1 route | many | Desk button | refuse a date beyond 120 days or a missing block item (AC-2, AC-4 replaced) |
| `joiner_public._document_types` | 8 | 0 direct | public, `joiner_to_employee` | drop `hr_only` types |
| `joiner_public._fields_for_the_page`, `_write_the_allow_list`, `what_is_still_needed`, `_wrong_looking` | 2 / 3 / 2 / 1 | 4 (`what_is_still_needed`) | `open_invite`, `save_draft`, `submit_invite` | append gender and DOB as two always-asked, always-required fields |
| `joiner_public.upload_invite_file` | 1 route (page JS) | many | `joining.html` | extract the checking and storing middle into one function; this endpoint and the new HR upload both call it |
| controller `strip_personal_fields`, `JOINER_FIELDS` | 3 / 7 test files | 2 | erase, purge, export | add gender, DOB, `not_here_reason`; pin test 10 becomes 12 on purpose |
| `inbox_api.parts`, `PARTS`, `ROW_KEYS`, `get_nav_counts`, `get_inbox` | `get_nav_counts` 14 code, 58 test refs | 4 test files name a neighbour part (`test_home_076`, `test_notices_076`, `test_goal_checkins`, `test_loan_reminders_inbox_175`) | `portal.js`, `next-home.js`, `next-frame.js`, `home_api.py` docstring, `hrms-employee-next.html` | one new part `joiners`; one exception in the "rows when count is 0" condition (precedent: `shift_requests`) |
| `home_api.get_home`, `HOME_KEYS` | consumed by `next-home.js` only | `test_home_api_042.py:101,506`; `test_frame_endpoint_registry_034.py:96` | | **no change** (see Bad news 1) |
| `employee_documents_read.ticked_types` | 5 | 2 | itself, `get_employee_documents`, `open_employee_document`, `what_is_shown_about_me`, `joiner_public` (comment) | drop `hr_only` types |
| `employee_documents_read.open_employee_document`, `open_earlier_copy` | 2 routes (`portal.js:16538`, `:16860`) | | | HR-only types open for HR roles in scope only |
| `employee_documents_read.open_my_document`, `hr_api.get_my_documents` (`:4264`) | `portal.js:5176` | | | leave HR-only types out for the person themselves (her Q3) |
| `people_settings` document-types setter (`DOCS_KEY`, `:346-364`) | | | | refuse ticking an HR-only type |
| `inbox_api._part_documents` (`:1139`) | | | | none: HR-only types use `collect_from` = HR, so they are never chased |
| `hr_api.set_org_setting` (`:3659`) and `settings.py` (DEFAULTS `:115`, `ACCESS_GRANTING :266`, `RULE_FOR_KEY :342`, labels `:385`, special check `:575`, `confirm_role :880`) | 5 places in `settings.py` for the leaver key | | | one new key, copied from `alvoraa_leaver_confirm_role` |
| `joining.html` (`LABELS :365`, `ATTR :381`, `drawPage :560`) | | | | a select for gender, a date input for DOB |
| `alvoraa_joiner_submission.js` | | | functions at `:18, 153, 243, 262, 320...` | Joining section, Joining status, three file buttons, set a new date, mark did not join |
| `hooks.py` | `after_migrate` 37 entries, `after_install` 39 | `test_install_hooks_parity.py` | | one entry in both lists; two permission hooks |
| `notices.py` | | | | **no change.** No Notification Log kind (PRIV-5). The spec lists it as a caller; I found nothing to change |

## 5. Proposed approach (cost ladder)

**Rung:** customisation (fields, one Check, one setting key, two permission hooks) plus new code (one new module of POST endpoints, one inbox part). **Rejected below it:** *already there*: no Frappe or HRMS feature lets a non-HR login insert an Employee, and `Employee Onboarding` needs a Job Applicant and still has HR make the Employee (spec G3, JSON read by the analyst). *Configuration*: no setting grants that right, and a Role permission change would give the manager Employee-create everywhere. **Not climbed:** new DocType, new app, queue, scheduler job, cache, realtime, e-mail.

### The changes (14, in build order)

| # | Change | Where | Rung and why |
|---|---|---|---|
| C1 | 14 new fields on the joiner DocType: `agreed_joining_date`, `reporting_manager`, `designation`, `branch`, `gender`, `date_of_birth`, `joined_on`, `joined_by`, `not_here_on`, `not_here_reason`, `payroll_done_by`, `payroll_done_on`, `files_not_copied`, `mistake_told_on`. No new status value. | DocType JSON, controller | Customisation. Spec had 13; I dropped `not_here_by` (the audit row names the actor) and added `files_not_copied` (type names only, so the HR "file did not copy" row is one field read, not a File query per row) and `mistake_told_on` (her new link; single use) |
| C2 | Controller rules: date today or later and inside 120 days; manager Active, same company, with a login; the read-only audit fields cannot be changed by hand; gender and DOB join `JOINER_FIELDS` | controller `validate` | New code, small |
| C3 | **One new module `joiner_joined.py`** holding every new endpoint and the row builder. Endpoints (all `methods=["POST"]`, `_limited` 10 an hour per user): `joined`, `not_here_yet`, `tell_hr_mistake`, `hide_welcome`; HR: `upload_hr_file`, `set_new_date`, `did_not_join` (calls the existing `cancel_invite` path with the existing reason), `retry_copy`, `payroll_done` | new file | New code. Putting it in a new file gives one `CEILINGS` line (`test_portal_security_010.py:731`), one place to read every bypass, and keeps `home_api.py` and `inbox_api.py` free of bypasses (`home_api.py` states "No ignore_permissions" in its docstring) |
| C4 | **One new inbox part `joiners`** after `checkin_replies` in `PARTS`, its row-key list in `ROW_KEYS`, and `"joiners"` added to the one condition `n or (page and p.key == "shift_requests")` in `get_inbox` so rows come back when the count is 0 ("Joining soon", welcome, Leadership line). Its count = rows to act on only. The bell already sums every part (`ntWorkOwed`, `portal.js:9170-9180`), so the bell works with no extra number. `portal.js`: skip `joiners` in `hmPendingRows`, draw a New joiners card above Pending, and take joiners **out of the Pending chip** (`hmPaintPending` uses `ntWorkOwed(d)` for both the bell and the chip, so this needs care: `portal_home_076_test.js` pins it) | `inbox_api.py`, `portal.js`, `templates/includes/ess/parts/home.html` | New code, but the cheapest shape that exists: slice 175's `loan_reminders` is the same pattern (HR rows built in their own module and listed here). One call, no second HTTP round trip, count and rows from the same function |
| C5 | **The press `joined(submission)`**, in this order: read the caller's own Employee; read the row `for_update`; refuse unless the caller is **now** the row's reporting manager (Employee Active, same company, enabled login, all read fresh), the row is live, due, `employee`, `joined_on`, `erased_on` empty, the form window rules hold; duplicate guard (`user_id`, then company plus `cell_number`); insert Employee from row and server values only (`date_of_joining = today()` in the site time zone); set `user_id`; reuse `_copy_the_documents` (per-file savepoints) and `joiner_login.make_the_login`; write `joined_on/by`, `files_not_copied`; one audit row via `_write_joiner_row(..., commit=False)`; one commit at the end. **If the joiner never sent gender and DOB, or the Employee insert is refused by a validation rule (a tenant's own mandatory Custom Field), the press rolls back the insert and records arrival only** (`joined_on/by`, audit row) and HR's card says why in words. Header `Cache-Control: no-store` on the reply, same as `_the_row_for_a_login_button` (`_the_row_for_a_login_button` in `joiner_login.py`). **Named bypass lines, counted:** the Employee insert, `user_id`, the joiner row save, the File copy and audit write (already bypassed in the helpers), User role and enable changes (the existing one), and the **reads** for rows (manager, Leadership, welcome) | `joiner_joined.py`, `joiner_login.py` | New code. The ordering reuses 182's: copy files first (isolated per file, never raises), save the link, **one** commit at the end. That is simpler than the spec's "Employee, commit, then copy" (OPS-19) and gives the same result: "Done" means done, and a failed file is a counted row, not a half-made person |
| C6 | **Waiting rows (her OQ-2).** (a) `expire_the_dead_sign_ins` splits: rows with an `agreed_joining_date` that are still live: close the **account** (`end_the_sign_in`) and leave `status` alone; everything else expires as today. (b) `end_the_sign_in` returns quietly when the account is already closed. (c) The press reopens a closed account: enable it, restore the role path through `person.save()` (Employee role comes from `Employee.update_user`, **not checked in ERPNext source here**), then the existing steps. (d) The three clocks: for rows with an agreed date, count from `agreed_joining_date`, not `creation`, with one more filter set in each loop (the loops already take a list of filter sets, `:215-216`) | `joiner_housekeeping.py`, `joiner_invite.py`, `joiner_login.py` | New code. No new field: "closed" is read from `User.enabled` for the batch in **one** `get_all` on User |
| C7 | **HR-only document class.** One Check `hr_only` on `Employee Document Type` (hrms). Creation of the three types in `after_migrate` **and** `after_install`; never flips an existing type. Every reader obeys it (list in section 4). `has_expiry` stays off so the 03:00 expiry job never touches them (memory: the 10 Dec 2026 job moved 1,166 DTC rows) | `employee_document_type.json`, `employee_documents_read.py`, `joiner_public.py`, `people_settings.py`, `hr_api.py` | Customisation. Spec asks for this; cheaper options (name list) break on a differently-named type |
| C8 | **HR file upload.** Extract the check-and-store middle of `upload_invite_file` (session aside) into one function: type asked, count and byte ceilings, strict base64, magic bytes, image re-encode, private `File` named `joiner-<row>-<type>`. Two callers: the joiner's endpoint and `joiner_joined.upload_hr_file` (HR role, write on the row, company in scope). Desk gets three buttons that read the file in the browser and call it; no Desk "Attach" field | `joiner_public.py`, Desk JS | New code, an extraction not an abstraction: the second caller of a security check, and a copy would drift |
| C9 | **Company scope on the joiner doctype.** `has_permission` and `permission_query_conditions` using `permitted_companies()`; a row with no company is System Manager only (matches D41). Template: the photo-access-log hooks at `hooks.py:~824` | `hooks.py`, one small function | New code, 2 hooks. Needed for AC-8, 57, 67, 69. Risk: an HR user whose `permitted_companies()` is empty (no Company permission and no Employee record) stops seeing joiner rows. **Not checked** on live tenants. Needs a read-only count per tenant before switch-on |
| C10 | **Joiner form.** Gender (a select filled by the server from Gender, checked against it) and DOB (date, not in the future) always asked and required; refusal names each by label. `submit_invite` and `what_is_still_needed` extended; `strip_personal_fields` clears both | `joiner_public.py`, `joining.html`, `en.csv` | New code. Not in `MY_PROFILE_WRITE_FIELDS` (AC-12) |
| C11 | **Payroll role key** `alvoraa_payroll_role`, per site (she accepted OQ-5), copied from `alvoraa_leaver_confirm_role`: DEFAULTS, `ACCESS_GRANTING` (System Manager only, change logged), `RULE_FOR_KEY`, label, and a check that the role exists and is not a broad role. Blank means HR Managers. **UI row:** AC-61 says "Org setup". That is a copy of the leaver-role block in `portal.js` (`LV_ROLE_KEY`, `:16980`). **Cheaper rung I recommend asking about:** ship the key without a screen and have a System Manager set it once for DTC. Her call (Q6) | `settings.py`, `hr_api.py` allow-list, `portal.js` | Configuration pattern |
| C12 | **Payroll warning** in the HR row builder: one `Salary Slip` read for all HR rows (company in, `start_date <= first day <= end_date`, `docstatus < 2`), computed in Python per row. No setting | `joiner_joined.py` | New code, one query |
| C13 | **Leadership line and welcome card** are rows of the same part, built lazily inside `rows_fn` so `get_nav_counts` (which only counts) never pays for them. Leadership: one grouped `Employee` read by branch for the caller's own Active company, last 7 days, role `Leadership`. Welcome: caller's own `date_of_joining` (one primary-key read), card shown if within 7 days, Hide stored as a per-user default (existing pattern `people_trends.py:736`) | `joiner_joined.py` | New code |
| C14 | **Pressed by mistake? Tell HR (her new decision).** After Joined, both confirmation sheets show the link. `tell_hr_mistake(submission)`: POST, 10 an hour, only the person in `joined_by`, once (`mistake_told_on`), writes one audit row (new source "Joiner pressed by mistake reported"), no reason text. HR's New joiners card shows "Pressed by mistake · {name}" / "{manager} told you on {date}. Check the record." with Open. **It undoes nothing.** HR fixes by existing means: the Employee record on Desk, and "Sent to wrong number" (`joiner_login.py`) if the password may be out | `joiner_joined.py`, `portal.js`, one new audit option | New code. A live row, not a Notification Log, so PRIV-5 stays true; she said "it notifies HR to act" and a card row with a count does that |

### The "login id when username sign-in is off" decision (her answer, section "Sign-in not ready")

**Confirmed in code:** with the switch off, today's flow builds **no message and no password**. `why_not` returns `switch_off`, `make_the_login` returns early, HR is shown words (`_words("switch_off")`). The password is not even made.

What does exist and could be shared (all **inferred**, none tested):

| Option | What the joiner types | Cost and catch |
|---|---|---|
| **A. The account's own name** (`doc.user`, an opaque `joiner-<18 hex>@joiner.invalid`, `joiner_invite._login_id()`) | That address plus the password | Always works with the switch off (Frappe accepts a user's own name `[not checked in frappe source here]`). **Hostile to type**: about 38 characters. Copy and paste works if the joiner long-presses the WhatsApp message |
| **B. The mobile number HR typed in "Signs in with"** (`doc.login_id`) | Their own mobile | Works only if "Allow Login using Mobile Number" is on (already required for any invite by number, `make_sign_in`). After the press the old resolver stops mapping it (`auth._the_sign_in_hr_made_for` refuses terminal rows with open accounts) and writes a security-log line on **every** sign-in; Frappe's own mobile lookup then finds `User.mobile_no`. **Puts a phone number in the press reply**, which SEC-7 says must not happen |
| **C. Turn the username switch on** | The generated username | The 182 dev check says speed must be fixed **before** any tenant switches it on; the press is already about 2.3 s |

**My recommendation: A**, with `_write_the_username` still run so a later "Issue a new password" (which reads `User.username`) is not left with an empty username. One variant of `_the_message`. Q2.

## 6. Where each guard sits (technical architecture)

```mermaid
flowchart LR
  subgraph BR[Browser]
    PJ[portal.js Home: New joiners card, sheets, Hide, mistake link]
    DJ[Desk JS on the joiner row: Joining section, 3 file buttons, new date, did not join]
    JH[joining.html: + gender select, DOB date]
  end

  subgraph EDGE[nginx and Frappe edge]
    N1[G1 nginx /api/ 120 per min, unchanged, no nginx edit]
    N2[G2 POST only + CSRF token check, Guest refused]
    N3[G3 _limited 10 per hour per user per endpoint]
  end

  subgraph NEW[NEW module joiner_joined.py]
    J[joined]
    NH[not_here_yet]
    TM[tell_hr_mistake]
    HU[upload_hr_file]
    HD[set_new_date / did_not_join / retry_copy / payroll_done]
    RB[rows builder: manager, HR, Leadership, welcome]
  end

  subgraph CHG[CHANGED existing code]
    IN[inbox_api: Part joiners + ROW_KEYS + rows when count 0]
    JL[joiner_login: make_the_login keyword, _the_message who + login id variant]
    JT[joiner_to_employee: prefill refusal only while manager can press; copy 3 HR types]
    JP[joiner_public: _document_types drops hr_only; shared store function; gender+DOB]
    HK[joiner_housekeeping: waiting rows close account not status; clocks from agreed date]
    JI[joiner_invite: end_the_sign_in quiet when already closed]
    ER[employee_documents_read, hr_api, people_settings: hr_only honoured]
    ST[hrms settings.py: alvoraa_payroll_role]
  end

  subgraph GUARDS[Server-side guards inside joined]
    G4[G4 caller is NOW the row's reporting manager: Employee Active, same company, login enabled. read fresh. one refusal sentence for all failures]
    G5[G5 row lock for_update: employee, joined_on, erased_on empty, status live, due today or earlier, not already marked]
    G6[G6 duplicate guard: user_id, company + mobile]
    G7[G7 values only from row and server; date_of_joining = site today]
    G8[G8 named bypass lines counted in CEILINGS, no set_user]
    G9[G9 audit row in same transaction, one commit at the end]
    G10[G10 reply Cache-Control no-store; password only via joiner_login]
  end

  subgraph DB[(Database)]
    JS[Alvoraa Joiner Submission + 14 fields]
    EM[Employee, User, Employee Document]
    FL[File private, owner Administrator]
    AL[Alvoraa Photo Access Log + 7 sources]
    ET[Employee Document Type + hr_only]
    SS[Salary Slip read only]
  end

  PJ --> N1 --> N2 --> N3
  DJ --> N1
  JH --> N1
  N3 --> J & NH & TM & HU & HD
  PJ -. get_inbox / get_nav_counts .-> IN --> RB
  J --> G4 --> G5 --> G6 --> G7 --> G8 --> G9 --> G10
  G8 --> EM
  G8 --> FL
  G9 --> AL
  J --> JL
  J --> JT
  RB --> JS
  RB --> SS
  HU --> JP --> FL
  HK --> JS
  HK --> JI
  ER --> ET
  ER --> FL
  C9[G11 NEW has_permission + permission_query_conditions on the joiner doctype by permitted_companies] --> JS
  ST --> RB
```

**Reading it.** G1 to G3 are the edge. G4 to G10 sit inside the one function that changes anything. **G11 (company scope on the doctype) is the guard that does not exist today.** Reads for the Home card use the same function as the count, so card and bell cannot disagree. Nothing new is cached.

## 7. Seven non-functional dimensions, before and after

| Dimension | Verdict | Numbers and reasons | Label |
|---|---|---|---|
| **Performance** | **Degrades** | Press: **about 2.3 s median** for the Employee save alone today (dev, no HTTP); insert plus two file copies will be at least that. Home path: manager query is one read per `get_inbox` and per `get_nav_counts`; HR adds one read plus one Salary Slip read only when rows exist; welcome adds one primary-key read per `get_inbox` for everyone. **Estimate +1 to +3 small indexed reads, about 1 to 2 KB JSON, not timed.** Joiner table is tens of rows a month per tenant, shells kept for ever, so no index until measured. Spec's AC-71 "zero new queries for someone who manages nobody" cannot be met literally, because the question "do I manage anyone?" is itself one read. I would restate it as "flat, and the same for 1 or 50 rows" | press: proven by commit text; rest inferred |
| **Security** | **Degrades the attack surface, improves the controls** | New: a non-HR login inserts an Employee and holds a live credential (D1, D3, R1 accepted by her). Added: live manager check, row lock, duplicate guard, no values from the client, POST, CSRF, rate limit, no-store, HR-only class, company scope on the doctype (G11, a real fix of an existing gap), counted bypasses. **Residual:** R1 (manager can take the account), R2 (ghost Employee for a no-show, now with the mistake link) | design |
| **Reliability** | **Slightly degrades** | One transaction, per-file savepoints, arrival-only fallback when the Employee insert or the form is short. New complexity: reopening a closed account (C6) and a stale row after a network drop (second press answers "already marked by you") | design |
| **Scalability** | **Neutral** | Tens of joiners a month per tenant, 5 rows shown, caps unchanged, batch 500 in the nightly job, one `User` batch read for waiting rows (a few hundred at most, `[inferred]` from ~50 a month at DTC times 4 months) | inferred |
| **Maintainability** | **Slightly degrades** | One new module, but the slice touches about 20 files including hot ones (`portal.js`, `hooks.py`, `inbox_api.py`), and 4 old pin tests change on purpose (10 to 12 `JOINER_FIELDS`; `PARTS` 10 to 11; `HOME`-style chip test; one hr_only reader test). Extraction in C8 removes a copy rather than adding one | proven (counts) |
| **Data integrity** | **Improves, one new risk** | One Employee per joiner by lock plus duplicate guard; audit rows in the same transaction; the Employee becomes the only truth after the press; no cache. New risk: waiting accounts reopened after up to 4 months; clocks moved to the joining date | design |
| **Compliance and privacy** | **Degrades until counsel answers** | Improves: HR-only is structural, reason erased with the row, no stored notice, no phone in reply, company scope. Degrades: ID documents kept up to about 165 days against counsel's 30 to 60 (C4); a manager holds a credential (C1, C2, R1); offer letter and interview notes on the Employee have no deletion date (C3, R5) | proven for the numbers |

## 8. Requirement coverage: SEC, PRIV, OPS to mechanism and AC

AC numbers are the spec's. **Changed** means my change points the AC at a different surface or adds a condition.

| ID | Mechanism | AC |
|---|---|---|
| SEC-1 manager live, same sentence | G4 in C5; HR leg dropped (her answer, Bad news 4) | AC-28; AC-20 **dropped, needs her yes** |
| SEC-2 caller supplies the row only | G7 | AC-23 |
| SEC-3 bypass named and counted | G8, plus the **reads** (Bad news 12); new `CEILINGS` entry | AC-83 **changed**: reads counted too |
| SEC-4 lock, duplicate guard | G5, G6; HR prefill refusal only while the manager can press | AC-25, 26, 27 **changed** (26) |
| SEC-5 second press names who and when, no secret | audit row or `joined_by` | AC-25 |
| SEC-6 password once, nowhere stored | existing `joiner_login` path, `no-store`, fresh error | AC-47 |
| SEC-7 WhatsApp without the password in the link | JS only; reply has no phone | AC-45 |
| SEC-8 first sign-in lock, 7 days | unchanged code; **observable on a test site with the switch off too**, if Q2 = A | AC-50 **changed** |
| SEC-9 only HR re-issues | existing `HR_ROLES_WIDE` | AC-43, 49 |
| SEC-10 HR-only class | C7 | AC-67 |
| SEC-11 HR uploads private, checked | C8 | AC-6 |
| SEC-12 one company everywhere | C9 plus per-endpoint `permitted_companies()` | AC-5, 8, 69 |
| SEC-13 fixed key sets | `ROW_KEYS` for part `joiners` (one list, one place) | AC-18 **changed**: asserted on `get_inbox`, not `get_home` |
| SEC-14 POST, CSRF, rate limit | `methods=["POST"]`, `_limited` | AC-31, 81 |
| SEC-15 audit rows | `_write_joiner_row(commit=False)`, 7 new `source` options (6 in spec plus mistake) | AC-73 |
| PRIV-1 erase new fields | `strip_personal_fields` + `JOINER_FIELDS` | AC-75 |
| PRIV-2 reason short, HR only | 100-char server check, escaped, HR only | AC-53 |
| PRIV-3 clocks | C6(d) | AC-75 (C3, C4 open) |
| PRIV-4 Leadership four facts | C13 | AC-63 |
| PRIV-5 no stored notice | none written; mistake link is a live row | AC-82 |
| PRIV-6 true help line | string | AC-7 |
| OPS-1, 14, 33 lock tested from two connections | test, break `for_update` once | AC-25 |
| OPS-2, 27 payroll task, role key | C11, C12 | AC-58 to 62 |
| OPS-3, 15, 17 files private, HR-only | C7, C8 | AC-35, 67 |
| OPS-5 no e-mail | none | AC-14 |
| OPS-8 welcome 7 days, no job | C13 | AC-64 to 66 **changed**: zero extra query is not possible, one read |
| OPS-9 retention | C6(d) | AC-75 |
| OPS-10, 35 migrate rehearsal | columns only; one `after_migrate` + `after_install` function | AC-77 |
| OPS-11, 12, 34 Home speed and query shape | one part, one query per persona, same for 1 or 50 rows | AC-70 to 72 **changed** surface |
| OPS-13, 19, 20, 30 timing, copy in the request | measure on the local bench; queue only if 12 files miss. **The 500 ms figure is replaced** | AC-38 **changed** (Q1) |
| OPS-16, 28, 29 password and header | `no-store`, read back with `curl -si` after build | AC-47, 79 |
| OPS-21, 22, 23 limit, POST | as above | AC-31 |
| OPS-24 no nginx edit | none | AC-78 |
| OPS-25, 26, 36 private path from outside, rollback, release | per release plan; rollback is the previous image tag with migrations off | AC-79, 80 |
| OPS-31 logs without personal data | reference, counts, outcome, user id | AC-74 |
| OPS-32 weekly counts | not adopted | none |
| **New AC for her mistake link** | C14 | **AC-86** link shown on both confirmation sheets and works once, only for the pressing manager; **AC-87** HR row text, no reason, no name in any log; **AC-88** a stranger or a second tap gets the one refusal sentence; audit row written; nothing on the Employee changes |
| **Changed AC for her OQ-2** | C6 | AC-4 becomes "beyond 120 days refused"; new **AC-89** a waiting row's account closes at day 7 and its status stays; **AC-90** the press reopens it and makes a fresh 7-day password; **AC-91** the three clocks count from the agreed date; **AC-92** `end_the_sign_in` on a closed account writes no refusal and no Error Log |
| **Changed AC for her sign-in answer** | | AC-48 becomes "switch off: Employee made, manager sees the login-id message"; AC-85 drops "username switch on" as a blocker |

## 9. Migration and patches

- **Migrate adds columns only:** 14 on the joiner table, one Check on `Employee Document Type`, 7 more `source` options on the access log. No data patch, nothing in `patches.txt` (`[inferred]`: older code ignores new columns, so the rollback is "previous image tag, migrations off").
- **One idempotent function in `after_migrate` and `after_install`** creates the three document types if missing (never flips an existing one), `has_expiry` off, `collect_from` HR. Parity test forces both.
- **Existing joiner rows:** empty block, no agreed date, so they follow today's clocks and never show a manager row (AC-9). Proven by design: every new filter requires `agreed_joining_date`.
- **Existing tenants:** payroll role blank means HR Managers; welcome Hide absent means shown.
- **Rehearsal (OPS-35):** `REHEARSAL.md`, own `COMPOSE_PROJECT_NAME`, read it back before each command; row count before and after; `scripts/check_app_integrity.py`. Two known traps from slice 182 (memory, not re-checked): the scope check fails on a clean dev site, and the MariaDB dump and server versions differ (ALV-720).
- **Read-only checks before switch-on, per tenant** (add to AC-85): users with an empty `permitted_companies()` (C9); existing document types named CV, Offer letter, Other interview documents (Q5); Custom Fields that make other Employee fields mandatory; Leadership holders; HR phone set.

## 10. Parallel-work check

| File | Others in it (work board, read; `.claude/work-in-progress.md`) | Plan |
|---|---|---|
| `portal.js` (31,715 lines) | Slice 186 (hot, `hdl*`, `bk*`, `ev*`), 187 (Check In hide). 14 commits just came in touching 10 lines | Rebase first. Put my edits in three small hunks: one new card block next to `homePending`, one line in `hmPendingRows`, one change in the Pending chip. Ask her which of 186/187 lands first |
| `hooks.py` | 187 (one before_request), ALV-734 (one line) | Two small additions in different lists; rebase before commit |
| `inbox_api.py` | none on the board | |
| `joiner_login.py`, `joiner_housekeeping.py`, `alvoraa_joiner_submission.js`, tests `test_joiner_handover_182.py` | Slice 182 changed these on 17 to 19 Dec; **all already in my base** (the 14 incoming commits do not touch them) | Read the 182 notes' two known failing tests before running the neighbours |
| `settings.py`, `people_settings.py`, `employee_documents_read.py` | none on the board | |
| `patches.txt` | not touched | |

Other joiner worktrees on disk (098, 098b, alv394, alv396-399, 182) are old or at `origin/dev`. **Not checked** whether anyone has uncommitted work in them. I will ask before build.

## 11. Subtract pass

**Removed from the spec by this plan, because the code makes it unnecessary or because she said so:**
`HOME_KEYS` key and every `get_home` AC (the page is a preview); the welcome and the Leadership endpoints (rows of the one part); `not_here_by` and a separate `mistake_told_by` (the audit row names the actor); HR pressing Joined and its HR row (her answer); the "Sign-in not ready" HR row (her answer); the 14-day "Joining soon" cap (spec already proposed it); a second copy of the upload checks (extraction instead); the copy-after-commit step (the existing in-transaction order does the same); any Notification Log, e-mail, queue, cache, nginx edit.
**Kept although it looks like extra:** `files_not_copied` (without it the HR row costs a File query per row on every Home load), `has_permission` for the doctype (without it AC-8/57/67/69 cannot pass), the arrival-only fallback for a refused Employee insert (without it a manager is left at "Could not save" for a reason he cannot fix).
**Left alone though tempting:** the latent gap that HR's "Issue a new password" ignores the username switch for promoted accounts (`joiner_login.py:_issue`); the existing `cancel_invite` has no company check (C9 covers it at the doctype); `home_api.get_home` and the preview page.
**What else could go:** the payroll-role UI row (Q6). If she says no, C11 shrinks to the settings key.

## 12. Risks and open questions (the smallest question each, with my default)

| # | Question or risk | Why it changes the code | My default |
|---|---|---|---|
| **Q1** | Accept the press budget **about 2.5 s with a "Saving..." sheet**, replacing 500 ms? | AC-38; whether file copy moves to a queue (OPS-20) | Yes. Measure on the local bench; queue only if 12 files miss 2 s |
| **Q2** | Username switch off: which login id goes in the message: A (the account's own address), B (the mobile), or C (switch username on)? | C5, `_the_message`, SEC-7 | **A** |
| **Q3** | Confirm: HR does **not** press for an absent manager (AC-20, SEC-1(b) dropped); HR's Desk form stays open when the manager cannot press | SEC-4 guard exception | Yes |
| **Q4** | A row whose form was never sent still expires at day 7 with HR's date, files and manager on it. Keep it that way (her decision 3 as written), or let the same "close the account, keep the row" rule cover it? | C6(a) is one filter either way | As written (expires); the second option costs about the same code, so tell me if she wants it |
| **Q5** | If a tenant already has a document type named CV or Offer letter: create ours under the same name and leave its flag alone (my plan), or pick names that cannot clash? | C7 | Leave existing alone; report each clash to her at rehearsal |
| **Q6** | Payroll-role screen in Org setup (AC-61) or the key only, set once by a System Manager? | C11, about 25 lines of JS | Key only for now |
| **Q7** | Doctype-level company scope (C9) for joiner rows: yes? It changes what HR sees on Desk today for any HR whose company list is empty | C9 | Yes, after a read-only count per tenant |
| **R-ATT** | Employee made with no device id, shift or holiday list; DTC drops punches from unknown device ids (memory, not re-checked) | the payroll task wording; AC-58 | Say it in the task text; no code |
| **R-RET** | C4 (ID documents up to about 165 days) and C3 (offer letter on the Employee, no deletion date) | switch-on only | Counsel before any live press; clocks are settings, so no code change if counsel shortens |
| **R-REOPEN** | Reopening a closed account depends on how `Employee.update_user` treats a disabled user (**not checked**, ERPNext source not in this checkout) | C6(c) | Read it first thing at build; if it misbehaves, the fallback is to enable the user in the same function |
| **R-EMP** | Tenant Custom Fields may make more Employee fields mandatory (**not checked**) | the press fails for a clean joiner | Arrival-only fallback plus a per-tenant read before switch-on |
| **R-CHIP** | The Pending chip and the bell share `ntWorkOwed` by design (slice 083); splitting them for joiners is the one part of this slice that can break an existing screen | `portal_home_076_test.js` | Test first, then change |
| Switch-on blockers (not build blockers) | R2 (ghost Employee), C1, C2, C3, C4, per-tenant checklist (AC-85) | | Her and counsel |

**Conflicts with her decisions:** none that I would build against. Two places where her words and the spec's text disagree and I follow her words: HR does not press (Q3), and the login id answer cannot be "keep sharing" because nothing is shared today (Q2). **Where her decision creates a cost she may not have seen:** OQ-2 decision 3 (Q4), and the 4-month document clock (R-RET).

## 13. What I need from her before any code

Answers to Q1, Q2, Q3, Q5, Q6, Q7 (Q4 and Q8-style items default as stated). Then: rebase on `origin/dev`, the two tests-that-fail-first (lock, and the HR-only readers), and the build. **I will not build until she says so, and I will not push.**

## Her decision on the strategy (19 Dec 2026)

Her words: "approve, go with your recommendations". Approved for the local build only.
Nothing is pushed or deployed.

| Q | Decision |
|---|---|
| Q1 Speed | Accept about 2.5 s with a "Saving…" sheet. Measure on the local bench before any number is promised. |
| Q2 Login id when username sign-in is off | A: the account's own id (copy-and-paste). Not the mobile number. |
| Q3 HR presses Joined | No. HR uses its existing joiner form when the manager cannot press. |
| Q4 A form never sent | Still expires at day 7, as today. |
| Q5 Existing "CV" / "Offer letter" document type | Keep the tenant's own, untouched; report each clash. |
| Q6 Payroll role | Set by key only, no settings screen. |
| Q7 Company scope on joiner records | Add it, built last, after a per-tenant count of HR users with an empty company list. |

Carried into the build: the JOINER_FIELDS count is 13, not 12 (test_joiner_078.py's
"date_of_birth must never be on the list" line changes on purpose), and the
"Pressed by mistake? Tell HR" link gets its own acceptance criteria.

## Delta for counsel's answers (20 Dec 2026). PLAN ONLY, no code

Source: `09-counsel-answers.md` and her decision in it (all adopted into 189; interview notes 12 months). The build as it stands (commits on `slice/189-joiner-joined-handover`) is untouched by this section. Nothing below is built until she approves it. Checks I made for this plan are named; anything else is marked "not checked".

**Order I suggest:** C1 and C6 first (small), then C8a, C7 and C4 (one housekeeping change), then C2, then C8b, and C3 last (largest, irreversible deletion). C3 and C8b should each be a separate commit so either can be left out of a release.

### C1. Screen line "Forward once and delete. Do not sign in as this employee."
- Files: `portal.js` (the sign-in sheet, `jnLoginSheet`), `portal_joiners_189_test.js`.
- ACs: AC-93 the sign-in sheet shows the line, above the buttons, in the words counsel gave.
- NFR: neutral. Risk: none. Rung: wording.

### C2. Manager "Cancel password now", with both deadlines on screen
- Reuse, checked: HR's `joiner_login.sent_to_wrong_number` (line 655) already does the cancel, the one record for the breach report and the session end in one transaction. It is HR-only (`_the_row_for_a_login_button` requires an HR role). Plan: pull its cancel-and-record middle into one function in `joiner_login.py`; HR's button and a new `joiner_joined.cancel_password_now(submission)` both call it. The manager's version makes **no new password** (HR issues it).
- Who may call it: only the person who pressed (`joined_by` is the caller) and only while that password is alive (7 days from the press); everyone else gets the one refusal sentence. Rate limit 10 an hour, POST only, same as the other manager endpoints.
- Screen: a "Sent to the wrong person? Cancel password now" button on the sign-in sheet, and the deadlines in words: "The law gives your company 72 hours to tell the Data Protection Board and 6 hours to tell CERT-In, counted from when YOU find out. Cancel it now, then tell HR." (Wording for counsel to confirm; I am quoting her summary, not the statute.)
- HR sees a new Home row "Password cancelled by <manager>: make a new one" until HR presses the existing Issue a new password. The audit row uses the existing `Joiner login sent to wrong number` source with the reason "cancelled by the manager".
- Files: `joiner_login.py`, `joiner_joined.py` (endpoint, HR row kind), `portal.js`, `inbox_api.py` ROW_KEYS (one key at most), `test_portal_security_010.py` (ceiling: aim for no new bypass; the existing password write is reused).
- ACs: AC-94 only the presser can cancel, once per password; AC-95 the old password stops working at once and sessions end; AC-96 one audit record exists even if nothing else succeeds; AC-97 HR sees the row; AC-98 both deadlines are on the screen.
- NFR: security improves (shortens exposure); reliability: same single transaction as HR's button. Risk: a manager can lock out a joiner by mistake. HR's reissue is the cure. Counsel's "clock starts when the manager finds out" is met only if the manager actually taps; the audit row timestamps the tap.

### C3. Deletion clock per document type on the Employee record (the large one)
- What is deleted (checked: `Employee Document` is a child table with `document_type`, `attachment`, `earlier_copies`): the attached File and its bytes, the `earlier_copies` files, and the child row. One audit row per employee and type: no name, no file name.
- Clocks: put them on **Employee Document Type** as two new fields: "Keep for (months)" and "Counted from" (Joining date or Exit date). Set at migrate only on our three types: Offer letter, exit + 60; CV, exit + 6; Other interview documents, joining + 12 (her pick inside counsel's 6 to 12). A tenant's own type is never touched (Q5). Configuration, not code, for the numbers.
- "Exit": `Employee.relieving_date` (standard field; checked that the code base already reads it, e.g. `alvoraa_org_structure/register.py:364`). An employee with status Left and **no relieving date is not deleted** (fails closed) and is counted in the job's log line so HR can fill the date in. An active employee's CV and offer letter are never deleted by this clock; the interview notes clock runs from `date_of_joining` even while employed.
- Job: new daily function in `hrms/.../alvoraa_employee_documents/` registered in `scheduler_events` (daily), batch of 200 rows a night so a first run cannot run for hours; it logs counts only.
- Already past: an ex-employee whose date has long passed is deleted on the first night that the job runs, in batches. **That is irreversible, so before the job reaches any real tenant a read-only dry-run count is required** (how many files, per type, per company), as with the Q7 script. Backups cannot be restored today (known, ALV-720), so I would treat the dry run as a switch-on blocker.
- Open points for her: (1) does a legal hold exist for employee documents? None does today (not checked beyond the joiner row), so a hold would be new; (2) the earlier-copies field: delete with the file (my plan).
- Files: `employee_document_type.json`, new job file, `hooks.py` (`scheduler_events` and `after_migrate`/`after_install` for the numbers), `joiner_joined.make_the_hr_only_types`, new `scripts/employee_document_clock_count.py`, audit source value on `alvoraa_photo_access_log.json`, tests.
- ACs: AC-99 each type has its own clock; AC-100 nothing is deleted before its date; AC-101 file bytes, `earlier_copies` and the child row are gone, with one audit row; AC-102 Left with no relieving date is kept and counted; AC-103 a tenant's own type of the same name is untouched; AC-104 a second run deletes nothing more; AC-105 200-row cap per night.
- NFR: privacy and compliance improve (it is the first date-based deletion of employee documents); performance: one indexed read per night; reliability: each employee in its own try, so one bad row does not stop the batch; data integrity: **irreversible**; scalability bounded by the cap. Risk: **highest of the delta**. Also, saving an Employee wipes the whole site cache (ALV-724), so the job must delete child rows directly, not by saving the Employee.

### C4. Cancelled rows and missed dates: 45 days
- Checked in `joiner_housekeeping.py`: for Cancelled and Expired rows, the **documents** go 45 days after `closed_on` (setting `alvoraa_joiner_document_days`, default 45, lines 234 on); the **typed record** goes at `alvoraa_joiner_not_hired_days`, default **180**, from `closed_on`. So counsel's 45 matches the documents but **not** the typed record. The only typed fields counsel names are gender and date of birth (C7); I plan to wipe those two (and the Not here yet reason) at 45 and leave the rest of the record on its existing 180-day setting. If she wants the whole record at 45, that is changing one setting default, not code.
- Missed joining date with nobody cancelling: today a waiting row is kept until the 90-day backstop counted from the joining date. Counsel's "45 days after a missed joining date" needs a new rule: at agreed date + 45 with no Joined, the documents and the early fields go, as for a cancelled row. I would **not** change the row's status by machine (a state change with no named human); HR is told in the existing 75-day warning. She should confirm.
- Files: `joiner_housekeeping.py`, tests. ACs: AC-106 a cancelled or expired row loses documents and gender, date of birth and reason at 45 days from `closed_on`; AC-107 a waiting row whose joining date is 45 days past loses the same; AC-108 a row that joined is not touched by either.
- NFR: privacy improves; risk low (same functions, one more filter).

### C6. "Not here yet" reason becomes fixed choices
- Choices: Running late, Unreachable, Asked to postpone, Declined, Other - call manager. Stored as the choice text in the existing `not_here_reason` field (no schema change; length 100 is ample), validated against the list on the server (anything else is refused). No free text anywhere, so the health-words hint goes. The box becomes a pick list; "Declined" cancels nothing and the row stays live. HR sees the choice on its row and on the Desk status line. The choice is not translated in storage (stored in English, shown translated).
- Files: `joiner_joined.py` (`_clean_reason`, constant), `portal.js` (`jnNotHereSheet`), `alvoraa_joiner_submission.js` (shows the choice as is), `test_joiner_joined_189.py` (the 100-letter test becomes a choice test), `portal_joiners_189_test.js`. Reverses her earlier R3 acceptance (recorded).
- ACs: AC-109 the sheet offers exactly the five choices and no text box; AC-110 any other value is refused; AC-111 "Declined" changes nothing but the stamp; AC-112 the choice is HR-only (same keys test).
- NFR: privacy improves (no free text can hold health words); neutral elsewhere. Risk low.

### C7. Gender "Prefer not to say" and the 45-day wipe
- The form reads the tenant's own Gender list (`joiner_public.the_genders`, checked). "Prefer not to say" appears if the tenant's list has it. Read 19 Dec: `test_site` has it; **production tenants not checked**. Plan: a read-only per-tenant check script (list Gender names, say whether "Prefer not to say" is there) run on `a189-bench` only. If a tenant lacks it, the decision is hers: create the master record at migrate (small) or leave the list as the employer made it. I recommend creating it, but it is a change to the tenant's master data, so it needs her word.
- 45-day wipe: see C4 (same function). Today a no-show's gender and date of birth would go at 180 days with the record.
- Files: new `scripts/gender_list_check_189.py`, `joiner_housekeeping.py`. ACs: AC-113 "Prefer not to say" is offered when the Gender list has it; AC-114 the wipe in C4 clears gender and date of birth, with no copy left in Version history.
- NFR: privacy improves. Risk low.

### C8a. The person sees their own CV and offer letter; interview notes stay HR only
- Today (built): one flag, `hr_only`, hides all three from the joiner form, tick lists, the checklist, My documents and `open_my_document`.
- Split: keep `hr_only` meaning "not on the joiner's form, not in any tick list the manager's reading is decided by, not a checklist row for everyone" for all three, and add one new Check on the type, `person_may_see`. Set 1 on CV and Offer letter, 0 on Other interview documents. `get_my_documents` and `open_my_document` allow an hr_only type only when `person_may_see` is 1, and only on the person's **own** record. The manager still sees none (the tick lists still skip them). One flag added, nothing renamed.
- Assumption to confirm: "the joiner sees" means the **employee after the press**, in My documents. Before the press the person has only the joiner form and no Employee record, so there is nothing to show there.
- Files: `employee_document_type.json`, `employee_documents_read.py`, `hr_api.py`, `joiner_joined.make_the_hr_only_types`, tests (the existing "stay out of My documents" test flips for CV and offer letter and keeps interview notes). Reverses her Q3 for the two types.
- ACs: AC-115 the person sees their own CV and offer letter in My documents and can open them; AC-116 interview notes are in neither; AC-117 the manager sees none of the three; AC-118 another employee cannot open the person's file by name.
- NFR: security neutral if AC-118 holds (the open path already checks the own record); privacy: it gives the data subject access to their own record (DPDP access right). Risk low to medium: the open path is a permission path.

### C8b. HR can undo a mistaken press
- Checked: nothing like this exists in the joiner code today (grep for "void" and "undo" in `joiner_*.py`: no match). The "Pressed by mistake" link only tells HR (built).
- Plan: `joiner_joined.undo_the_press(submission)`, HR Manager or System Manager only, in the company scope (the new row rule), POST, rate limited. In one transaction: (1) cancel the password with the same function as C2 and close the account; (2) remove the Employee if nothing else links to it, else refuse with a plain message ("This person already has attendance or pay records. Mark them as left on the Employee form instead"); I will not delete a record with history; (3) clear `employee`, `joined_on`, `joined_by`; the row goes back to waiting, due today, so the manager can press correctly or HR can set a new date; (4) payroll's task row disappears (it needs a joined Employee) and, if payroll had already ticked Done, HR is told on the row; (5) Leadership: the "joined this week" line reads Active employees, so the person drops out by itself, no message; (6) the copied files go with the Employee's child rows (same delete as C3, no Employee save); (7) one audit row `Joiner press undone`.
- Open points for her: a window (I suggest only if the joining date is within 7 days); "tell Payroll and Leadership" is read as: payroll sees their task vanish and HR is told if payroll had acted, Leadership needs no message. Confirm that is enough, or name who must be messaged.
- Files: `joiner_joined.py`, `joiner_login.py` (shared cancel), `joiner_invite.py` (reuse the close), `alvoraa_photo_access_log.json` (source), `alvoraa_joiner_submission.js` (button), `test_portal_security_010.py` (ceiling for the Employee delete), tests.
- ACs: AC-119 only HR in scope can undo; AC-120 the password stops working; AC-121 the Employee is removed when it has no history and refused with a plain message when it has; AC-122 the row is waiting again and the manager's Joined row returns; AC-123 payroll's task is gone and HR is told if it was done; AC-124 one audit row; AC-125 a second undo is a no-op.
- NFR: reliability: deleting an Employee runs its hooks and, via the Employee save/delete cache path, can clear the whole site cache (ALV-724); data integrity: **destructive**, so the history check is the safety. Risk: high; it needs her review of the rules above.

### Cross-cutting
- New tests: one per AC above, each break-tested; the existing 189 tests for the reason and for My documents change on purpose and will say so.
- Counsel: C3's numbers and the 72-hour and 6-hour wording should be shown to counsel once as built wording, not only as her summary.
- Privacy notice: a separate task (not code).
- Effect on the build that is done: none of C1 to C8b needs a schema change except the two new Checks and the two retention fields on Employee Document Type, and one audit source value. All are new fields; nothing existing is renamed.
- Her decisions needed: (1) whole typed record at 45 days or only gender, date of birth and reason; (2) missed joining date: wipe by machine without changing status (my plan)?; (3) Left with no relieving date: keep and count (my plan)?; (4) create "Prefer not to say" on tenants that lack it?; (5) C8a meaning "after the press"; (6) C8b window and who is told; (7) mandatory dry-run count before C3 reaches any real tenant.

### C9. The joiner audit rows: kept while the person works here and 5 years after they leave (her decision, 09-counsel-answers.md). PLAN ONLY
- **Which doctype:** one, `Alvoraa Photo Access Log` (fields checked: `reference_name` = the joiner row's name, `source`, `viewed_by`, `viewed_at`, `employee`, `company`, `reason`). Every step of this slice writes its row there (Joined, Not here yet, new date, did not join, retry, payroll Done, pressed by mistake). The press also writes the HANDED and, later, the wrong-number rows. **Nothing deletes this log today** (grep of the app for any delete or purge of it: none found), so "indefinitely" is the present behaviour.
- **How a row is tied to the exit date:** by two hops that already exist: log row `reference_name` -> joiner row -> its `employee` link -> `Employee.relieving_date`. The joiner row's shell survives the 180/90-day erase with its `employee` link (checked in `erase`: "the Employee link where there is one" is kept), so the hop still works after the typed data is gone. The log row's own `employee` and `company` fields are not reliably filled for joiner rows, so I would not clock on them.
- **The rule, per row:** (a) the person joined: delete when `relieving_date` + 5 years has passed; while employed, or Left with no relieving date, keep (fails closed, same as C3); (b) the person never joined (cancelled, expired, did not join, erased shell with no employee): **decided by her: 5 years after the joiner row's `closed_on`**. (c) Legal hold on the joiner row keeps its log rows.
- **Reuse:** the same daily job as C3, as a second pass (`delete the audit rows past their clock`), same batch cap (200 a night), same log line of counts only, same "delete by direct query, not by saving the Employee" rule. No new setting: the 5 years is a constant beside the C3 numbers (counsel's number, not the employer's choice), recorded in the notes and visible in the dry-run script.
- **What else writes to this log:** the log also holds photo-access and other slices' rows (the `source` list has many values). The pass must delete **only** the rows whose `source` is one of the joiner values AND whose `reference_name` is a joiner row. Other sources are untouched; their retention is not decided here.
- **Dry run first:** the same read-only count script as C3 prints how many log rows would go per tenant. Irreversible, so same switch-on blocker.
- **Files:** the C3 job file, `scripts/employee_document_clock_count.py` (extended), tests. **ACs:** AC-126 a joiner audit row of an employee who left more than 5 years ago is deleted; AC-127 a row of someone still employed, or Left with no relieving date, is kept; AC-128 a row of a never-joined person goes 5 years after `closed_on`; AC-129 rows of other sources are never touched; AC-130 legal hold keeps them; AC-131 a second run deletes nothing more.
- **NFR:** compliance improves (a defined end for an audit trail that was kept indefinitely); scalability: one indexed read per night with a cap; data integrity: **irreversible**, and shortening the trail also shortens what a breach investigation can see, which is why the period is long. Risk medium. No open question left in C9.

## Her decision on the delta (19 Dec 2026, about 23:45 IST)

Her words: "approve, go with your recommendations". Approved for the local build only.

1. No-show at 45 days: documents, gender, date of birth and reason only; other typed details stay at 180 days.
2. Missed joining date: wipe by machine at 45 days, no status change, HR told.
3. Left with no relieving date: keep and count, never delete on a guess.
4. "Prefer not to say" missing on a tenant: add it, but only on her word at release (tenant data).
5. C8a: the person sees their CV and offer letter after the press, in My documents.
6. C8b: undo within 7 days of the joining date; Payroll AND Leadership each get a Home line that the press was undone (counsel's words).
7. A read-only dry-run count is a switch-on blocker for the C3/C9 deletion job on any real tenant.

Build order as planned: C1, C6, C8a, C7+C4, C2, C8b (own commit), C3+C9 (own commit, last).

## Her decisions after the test pass (20 Dec 2026)

- **D8 welcome card:** every new employee in their first 7 days sees it, however their record was made (her pick, "Every new employee"). No code change.
- **AC-67 Desk-form half:** left out (her pick, "Leave it out"). The files already refuse to open on all five routes; non-HR users may see that a document row exists. Recorded as a known gap.

## Her decisions after the review round (20 Dec 2026)

- **Deletion ships OFF.** The "keep for" periods ship blank (blank = nothing deleted). Per company, after its dry-run count and her word, a System Manager fills in the three periods in Desk. Only System Managers may edit those fields. No new setting key.
- **R1 accepted again**, now covering the manager reading the CV and offer letter (pay) if they sign in first as the joiner (security review F5).
- **Audit rows kept by undo (D3):** keep their company, and are deleted 5 years after the joiner record closes, like other never-joined audit rows.
- **Slice 187** is cleared to go to main with 189, on her word at release.
- Legal hold (D2) stays defined as "the joiner row that made the Employee is on hold" (the app has no Employee-level hold).

## Her decisions after the re-review (20 Dec 2026)

Asked: "Should the engineer run that third fix round: the branch check on export, delete and sign-in, plus the missing test?" and "Should an arrived joiner's record be protected from the 90-day clean-up, with a reminder to HR instead, or should the 90 days stand?"

Her words: "yes to the third fix round, protect arrived records with reminder"

- Fix round 3 (approved by her, beyond the two-round cap): branch scope on `export_submission`, `purge_submission`, `make_sign_in` (security F2 remainder), via `_the_submission`, added to `TestBranchScope`; an automated test for `let_system_managers_set_the_clocks` (architect n1).
- F3 second half: a joiner row with `joined_on` set is never erased by the 90-day backstop. At 90 days HR is reminded to finish the Employee instead.

## Her word on the CI fix push (21 Dec 2026)

Asked: "Want me to push the fixes to dev once they pass?" Her words: "yes, push the fixes to dev once they pass". Scope: the fixes for the 13 failures in dev CI run 50701099037 only, one push, after the full alvoraa_portal suite passes locally.
