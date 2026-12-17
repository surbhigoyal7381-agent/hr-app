---
slice: 182-joiner-to-employee-handover
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-16
status: draft, revision 2 (prototype v2 approved 16 Dec 2026)
risk_tier: 1
inputs: [prototype-v2.html, 00-counsel-answers-2026-12-16.md, 01b-ux-design.md §00, 00-requirements-as-given.md, 00-counsel-questions-2026-12-16.md, 01-product-brief.md, 01b-ux-design.md, prototype-v1.html, 01c-security-privacy-requirements.md, 07-devops-inputs.md §1-§3]
---

# Slice 182 — Joiner to employee handover: functional spec

**Risk tier 1** (who can sign in, a shared password, personal data). **Everything here is a recommendation. Every approval is Surbhi's. I am not a lawyer.**

**The starting password is not written in this document.** It is called "the starting password" throughout. It must stay out of every file in this folder (see 0.3).

Label key used below: **Confirmed** = I read it in source or ran it (file and line given). **[ASSUMPTION]** = my guess. **Not checked** = I did not look. **DEFAULT** = what the build does unless Surbhi says otherwise.

## Revision 2 (16 Dec 2026): what changed, because prototype v2 was approved "as drawn"

Surbhi approved prototype v2 with all five of the designer's own decisions (`00-counsel-answers-2026-12-16.md`, "Design gate, v2"). Numbering is kept. This table is the whole change list.

| # | Change | Where |
|---|---|---|
| R1 | The button **Show login message** is renamed **Issue a new password** everywhere, including M-strings, the endpoint's user-facing words, the box title and the story. The endpoint still takes **only the submission name, never a user id** (AC-86). | US-8, AC-40, AC-57 to AC-61, M-17 |
| R2 | OQ-1 is **closed: build the button**. The not-ready line has it; the C3 line ("No login was made") has none. | AC-40, AC-59, M-27, M-28 |
| R3 | **Sent to wrong number** is now **drawn**. Placement, confirm and result are specified from v2. It also shows on the **expired** line. | AC-108 to AC-114, AC-129 to AC-131, AC-134 |
| R4 | The fourth state line is **amber, not grey**, with the button right-aligned. | AC-122, AC-62 |
| R5 | The **misuse guard**: the Issue a new password box points HR to Sent to wrong number. | AC-130 |
| R6 | Findings come **first** on the result screen, in four variants, and "no sign-in" is **never** said when the check could not be read. A failed press changes nothing, says so, and tells HR not to wait for the button. No permanent mark is left on the form. | AC-110, AC-112, AC-113, AC-131 |
| R7 | The message now carries the delete-this-message pair and the "Do this AFTER you have signed in" pair, in a fixed order. The password in every example is an obvious fake. | AC-46, AC-107, AC-132, AC-133 |
| R8 | **D-B (unique password) and D-C (7-day expiry) are drawn in v2 and the drawing is approved.** I treat both as **accepted**. **One line from Surbhi confirming that she means to reverse her requirement 2 and her "leave it working" decision is still wanted:** the approval note I read names the five design decisions, not these two reversals by name. If accepted: ⚠ D-A is moot, US-5 and AC-32, 33, 37 are withdrawn, AC-49 is withdrawn, and AC-116 is withdrawn. | section 9A, 16 |
| R9 | **Untouched, on purpose:** US-12 and AC-77 to AC-80. The nightly retention job and HR's Purge button would permanently delete a promoted employee's login (0.1). The most serious finding in this slice. | US-12 |
| R10 | **Still open, not designed away:** OQ-5 (Frappe's English password page: a named follow-up); **V2-5** (counsel question 3, queued, **not sent**: two sentences on the wrong-number screen and whether the CERT-In six-hour clock needs a line); **V2-6** (the Hindi is a draft until Surbhi reads it). V2-5 and V2-6 **gate the release, not the build**. | section 16 |


---

## 0. Bad news first

### 0.1 The nightly clean-up job would delete every login this slice makes

**Confirmed.** `joiner_housekeeping._erase_the_redundant_copies` (`joiner_housekeeping.py:130-169`) erases every row in status "Made an employee" once its uploaded files are gone (the document clock, 30 to 60 days: `_DAYS` in `settings.py`). `erase()` calls `_delete_the_sign_in(doc)` (`alvoraa_joiner_submission.py:203-258`, `:310-341`), which runs `frappe.delete_doc("User", name, force=True, …)`. `force=True` skips the link checks (`frappe/model/delete_doc.py:45`, `:181`), so the Employee's `user_id` does not stop it. After this slice, `submission.user` points at the **employee's real login**, so about a month after hiring, the job would delete it. HR's own "Purge on their request" button (`joiner_invite.py:938`) does the same thing, at once.
`01c` PRIV-5 asks for a test that the erase "leaves the promoted User enabled", but nothing in `01c` says the code must change. **It must.** See US-12, AC-77 to AC-80.

### 0.2 The way the starting password is to be stored would send it to every signed-in browser

Surbhi decided: one configured value per tenant, "read the way the feature reads its other settings keys". Those keys are global defaults (`frappe.db.get_default`). **Confirmed:**
- Frappe puts **every** global default into the page data of every signed-in browser: `boot.py:51` `bootinfo.sysdefaults = frappe.defaults.get_defaults()`, which merges all rows of parent `__default` (`defaults.py:105-118`, `:235-267`).
- The Organisation Settings page returns the **value** of every key to any HR Manager: `get_cover_settings` (`hrms/alvoraa_org_structure/settings.py:448-458`).
- A guarded key writes its old and new value into a `Version` row (`settings.py:689`, `:713-718`).

So a password kept as a global default would be readable by every signed-in person whose browser loads Frappe's page data. The decision and the facts collide. **I have not changed her decision. I have written the requirement as an outcome (AC-37) and put the choice in front of her as ⚠ D-A (section 14).** Nothing can be built for the password until she picks.

### 0.3 Three slice documents already contain the password, and the folder is not committed yet

**Confirmed (grep, 16 Dec 2026):** `00-requirements-as-given.md` (9 hits), `01a-ux-opportunities.md` (6) and `01-product-brief.md` (5) contain it. `git status` shows `docs/slices/182-joiner-to-employee-handover/` as untracked, and `git check-ignore` says it is **not ignored**. `git log --all -S` finds nothing, so nothing is burned. **If anyone commits this folder as it is, the value goes onto a public repository for ever.** Scrub those three files before any `git add` of this folder. AC-36 makes CI fail if it ever happens.

### 0.4 The approved prototype disagrees with the decisions, or with itself, in four places

| # | Where | What | What I did |
|---|---|---|---|
| 1 | Prototype v1 state C2 | The dialog promised a button the form did not show. | **Closed by v2 (R2):** both places now say the same and the form has the button. |
| 2 | Prototype message | It has **no** "do this after you have signed in" line. Surbhi decided it must be there. | Specified in AC-46. This is a change from the prototype that she asked for; I still list it so her "yes" is on record. |
| 3 | Prototype, Employee form | Shows an "Open Hemant's joining form" button. `01b` §9 says a banner back to the joiner form is **not** in this slice. | Treated as review scaffolding, **not shipped**. Listed as untraced (U-3). |
| 4 | `01b` Screen 1 | Calls the help text "a field description". A fixed description would also appear on a blank New Employee form and say "Today's date", which is false there. | Spec: the text shows only on the form that was prefilled (AC-3, AC-4). Same words, same place. Only the mechanism differs. |

### 0.5 Four claims in the earlier documents are not true of the code

| Claim | Where | What the code does |
|---|---|---|
| "ERPNext does not disable a leaver's login" | `01c` PRIV-5 clause 4 | **Confirmed false once `Employee.user_id` is set.** `employee.py:300-309` `update_user_status`, run from `on_update` (`:172-177`), disables the linked User when the Employee is not Active. AC-20 pins it. |
| "The old joiner login id fails closed after promotion" | `00-requirements` and `01c` §0.3 item 3 | True of our own `before_login` hook (it refuses and writes a security line). **Not true of Frappe's own lookup** when `allow_login_using_mobile_number` is on and `User.mobile_no` is kept: `find_by_credentials` (`user.py:825-845`) matches `mobile_no`, so the old number plus the starting password reaches the same account. AC-18 pins both cases. |
| "Nothing here is enqueued" | `01c` SEC-7 | Frappe's own `User.on_update` enqueues `create_contact` with the whole User document as an argument (`user.py:328-334`). A document pickles its `__dict__` (`base_document.py:260-266`), and Frappe keeps a new password on the document in a private attribute (`user.py:214-216`). **Inference, not measured:** setting the password through a document save can leave it inside a queue job. AC-93 makes the engineer measure it. |
| "Tests cannot prove the password rule through a User save" | (new) | `user.py:218-219`: `if not frappe.in_test: self.password_strength_test()`. In a test run the rule is **skipped**. The promotion must call the strength test itself, and the test must call it explicitly (AC-34). |

### 0.5a Counsel answered on 16 Dec 2026, and it changes this spec (`00-counsel-answers-2026-12-16.md`)

Counsel's two answers both go against the plan. Where they land in this spec:

| Counsel's point | Status | Where |
|---|---|---|
| Lock the global "Force user to reset password" setting so it cannot switch the forced-change check off by accident | **SETTLED, in** | US-19, AC-103 to AC-105. Replaces the old AC-64. |
| A line in Hindi and English asking the worker to delete the WhatsApp message once they have their own password | **SETTLED, in** | AC-107 |
| A **Sent to Wrong Number** button: cancel the password at once, issue a new one, check whether anyone signed in first, save a record for the client's breach report | **SETTLED, in. Drawn in prototype v2, approved** | US-20, AC-108 to AC-116 |
| A **unique random starting password per worker** instead of one shared value | **Drawn in prototype v2 and approved as drawn; treated as accepted, one-line confirmation wanted (R8).** Reverses her requirement 2 of 16 Dec. | ⚠ D-B, US-21, AC-117 to AC-120 |
| **Unused starting passwords expire after 7 days**, HR has a button to issue a fresh one | **Drawn in prototype v2 and approved as drawn; treated as accepted, one-line confirmation wanted (R8).** Reverses her decision "No, leave it working". | ⚠ D-C, US-22, AC-121 to AC-125 |
| The first-login password check **fails closed** | **Engineering's recommendation, Surbhi to accept** (narrow version) | ⚠ D-D, US-23, AC-126 to AC-128 |

**If Surbhi accepts D-B, the whole constraint "the starting password is never a value in the code" disappears.** There is no shared value left to keep out of a public repository and no per-tenant settings key is needed. Then 0.2, 0.3, ⚠ D-A, US-5 and AC-32 to AC-37 fall away (AC-34, AC-35 and AC-36 stay, applied to the generated password). Until she decides, the rest of this spec is written for the shared value she asked for, and the new button already needs a per-person password (see 9A).

### 0.6 What I could not do

No live tenant was opened. No phone was used. I did not run a promotion. I ran read-only queries on **`test_site` in container `a104t-bench`** only. Whether the Employee Self Service user type works for every portal call is **not proven anywhere** (the site has 0 users of that type: 152 System User, 29 Website User, read 16 Dec 2026).

---

## 1. What I read, and the reach of this slice

**Checkout:** worktree `.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, HEAD `a92e0cae1`. **Frappe source:** container `a104t-bench`, image `dev-52f54cf`, read-only. **Freshness against `origin/dev`: not checked.**

**Read in full or in the part cited:** the six slice inputs; `prototype-v1.html` (all of it); `joiner_to_employee.py`; `joiner_invite.py` (60-260, 330-720, 720-942); `auth.py` (20-60, 95-200, 280-560, 560-905); `alvoraa_joiner_submission.py` (85-190, 203-262, 300-360) and its JSON; `alvoraa_joiner_submission.js` (all 375 lines); `joiner_housekeeping.py` (120-170); `hooks.py` (28-46); `own_record_permission.py` (1-60); `employee_field_rights.py` (40-75); `www/alvoraa-login.html` (495-520, 712-760) and `alvoraa_login.py` (60-95); `www/field-checkin.html` (858-892); `hrms/hrms/setup.py` (596-680); `hrms/alvoraa_org_structure/settings.py` (140-170, 244-340, 395-480, 560-760); `scripts/check_no_demo_passwords.py` (48-66); `alvoraa_photo_access_log.json`. **Frappe/ERPNext:** `user.py` (205-262, 321-351, 380-402, 417-450, 451-476, 738-800, 820-850, 960-975), `user_type.py` (237-259), `employee.py` (120-326, 349-366), `system_settings.py` (140-160, 208-241), `boot.py`, `defaults.py`, `sessions.py:292`, `www/update-password.html`.

**Apps touched**

| App | How |
|---|---|
| `alvoraa_portal` | Almost all of it: `joiner_invite.py`, `joiner_to_employee.py`, the joiner submission controller and `.js`, `joiner_housekeeping.py`, a one-line check on the sign-in page, one new test module. `auth.py`: **no logic change expected**; it gains tests (its `ignore_permissions` ceiling stays 0). |
| `hrms` | Only if D-A picks the Organisation Settings route (a masked row). Otherwise none. `hrms.alvoraa_hr_core.access.refuse` is reused. |
| `erpnext` | Behaviour only, no change: `Employee.validate`/`on_update` run when `user_id` is set (`employee.py:120-177`). |
| `frappe` | Behaviour only, no change: `User`, `User Type`, `System Settings`, sessions, the sign-in lookup. |
| `alvoraa_goals` | **Not touched.** Grep for `joiner_invite`, `Alvoraa Joiner`, `joiner_to_employee` found nothing. |
| `alvox_compensation` | **Does not exist in this checkout.** Not touched. |

**HRMS domains reached:** org structure and the employee record (the joining date and the login), attendance (a joining date of today must create no past days: AC-5), leave and payroll (they read the Employee, not the User: AC-19, AC-20). Appraisals, goals, compensation and learning: **not reached**.

**Personas:** HR Manager and HR User (they press the buttons); the joiner, who becomes an Employee (reads the message; meets the lock); CXO (nothing to see; one fact in section 8); line manager and frontline employee (not in this moment; the joiner is the frontline person).

## 2. Question the ask

- **Symptom or cause?** Today the link move **closes** the joiner's sign-in (`end_the_sign_in`, `joiner_invite.py:667`), so a new employee has no working login until someone makes one another way. That is the cause. Not a symptom.
- **What decision does each new screen drive?** The message: HR sends it. The state line: HR chases a person who has not signed in, or notices one who says "I never signed in" against a line that says they did. That is the only detection of a taken-over login (`01c` §1). So the line has a job.
- **Could the system act instead?** Not safely here. Sending the message needs a mailbox the tenants do not have. Surbhi decided WhatsApp by hand.
- **Automation test.** We are automating a handover that is already good for one person at a time. The weak part, one shared password with no expiry, is a trade Surbhi made knowingly on 16 Dec. The lock and the state line are what make it defensible.

## 3. Gap analysis

| # | Requirement | What exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | Joining date = today | `details_for_a_new_employee` returns ten keys and **no date** by design (`joiner_to_employee.py:10-16`, `:114-143`). `date_of_joining` is `reqd` on Employee, no default (`employee.json`, read). | **Extend**: add one key; narrow, never delete, the 082-SEC-1 test. | S |
| G2 | Help line under the date | Banner exists on the wrong form (`.js:36-58`). | **Extend**: client text on the prefilled form only. | S |
| G3 | Link dialog prefilled | `linkEmployeeRecord` prompt has an empty Link field (`.js:255-300`). | **Extend** `.js` | S |
| G4 | Joiner account becomes an employee login | Stock Frappe HR ships user type "Employee Self Service": role `Employee Self Service`, `apply_user_permission_on` Employee, `user_id_field` `user_id`, not standard (`hrms/setup.py:606-660`; query on `test_site`: `is_standard=0`). Setting `User.user_type` makes Frappe rebuild the roles (`user.py:417-426`). | **Extend**: use the standard type. No role list hand-built. | M |
| G5 | Forced change, user cannot use the app until done | **Exists**: `lock_until_password_chosen` (`hooks.py:38-42`, `auth.py:366-430`), keyed on an empty `last_password_reset_date`, only for a login that has an Employee row (`auth.py:405-407`). Stock Frappe has no per-user "must change" switch (DevOps OPS-7, grep only). It **fails open** on error, by design (`auth.py:421-430`). | **Extend**: no new gate. Make sure it catches this account (user_id, two caches, date, last_login), and prove it over real HTTP. | S-M |
| G6 | Readable login id | `User.username`: Data, `unique: 1` (`user.json`, read via `01c`). `allow_login_using_user_name` is stock; Frappe's lookup matches it (`user.py:825-845`). Frappe already fills a username from the first name on every new user (`user.py:738-744`); 176 of 181 on `test_site`. | **Extend**: our generator. **Configure**: the switch is a per-tenant human act, not in this slice. | S-M |
| G7 | Starting password per tenant | Global defaults leak to browsers (0.2). `site_config` is not read by `boot`. | **Configure** (D-A) | S |
| G8 | The message | Nothing standard: Frappe's "Email Template"/"Notification" need a mailbox, which these tenants lack (DevOps OPS-11). `makeSignIn` builds one English text in the browser (`.js:151-200`). | **Build new**: one text template built on the server and one endpoint. Cheaper rungs rejected: email (impossible), print format (cannot be pasted to WhatsApp from a phone), browser-built text (the username must come from the database: SEC-4). | M |
| G9 | Show the message again; state line | None. | **Extend**: one button, one server call, one form-load read. | S |
| G10 | Audit of handover and views | `Alvoraa Photo Access Log` has a `source` Select and `reason` (Small Text) (`alvoraa_photo_access_log.json`). `_write_joiner_row` writes it (`joiner_invite.py:879-903`). | **Configure**: two new `source` values; reuse `reason`. No new DocType. | S |
| G11 | Do not delete the promoted login | `erase()` deletes `submission.user` (0.1). | **Extend**: guard in `_delete_the_sign_in`. | S |
| G12 | Install steps for Android and iPhone, Hindi and English | `renderA2HS` in `field-checkin.html:864-885` has all four, in production. | **Reuse the words**; a test ties the two copies together. | S |
| G13 | English change-password page | Frappe's `www/update-password.html`; first screen after sign-in. | **Drop from this slice**: named follow-up (decided default, OQ-5). | — |
| G14 | Expiry of unused logins | None. | **Drop**: Surbhi decided, 16 Dec. Not re-proposed. | — |
| G15 | Backfill of usernames | None. | **Drop**: slice 182, ALV-712. | — |
| G16 | Turn on `allow_login_using_user_name` | Default 0; nothing in the repo writes it (DevOps OPS-20). | **Drop from code**: a person per tenant. | — |
| G17 | Email or SMS delivery, bulk send, language setting | None. | **Drop**. | — |

**One source of truth for the login id:** `User.username`, read back from the database. The message is built from the stored value, never the intended one (AC-27).

---

## 4. Process flow

### 4.1 The day, in the actors' words

1. **HR** opens a joiner whose details have arrived (status "Submitted") and presses **Make their employee record**. A new Employee form opens. **Date of Joining already says today**, with a line saying why the real first day matters. The blue warning on the joiner form stays.
2. **HR** checks the details and presses **Save** on the Employee. (Nothing else in this slice saves an Employee.)
3. **HR** goes back to the joiner form and presses **Link the employee record**. The Employee just saved is already filled in. **Next.** The confirm step reads the person's name, id, post and branch back. **HR** presses **Link and make their login**.
4. The system, in one transaction: links the Employee, copies the photograph and documents as today, and **turns the joiner's sign-in into the employee's login** (rules in US-3 to US-5). It then builds the message from what is stored in the database.
   - **Decision A:** is `allow_login_using_user_name` on for this tenant? **No** → the link still happens, no login is changed, HR is told in words (**DEFAULT**, ⚠ marked in 0.4 row 1 and OQ-1).
   - **Decision B:** is the starting password set for this tenant, strong enough, and does the Employee have no other login? **No** → same as A.
   - **Decision C:** does the joiner have a sign-in at all? **No** → the link still happens, no login is made, HR is told.
   - **Decision D:** did the username survive in the database? **No, after five tries** → same as A.
5. HR sees **"{Name} is now an employee"** and the message in Hindi and English with a **Copy message** button. HR copies it, opens WhatsApp, pastes, sends. *Closed the box without copying?* Press **Issue a new password** on the joiner form while the person has not chosen their own password.
6. The joiner opens the address, types the username and the starting password. A page in English asks for a new password. Nothing else opens until they choose one. They choose it. The starting password stops working. They land on the portal Home.
   - *Typed it wrong:* Frappe's own refusal; after repeated failures Frappe locks the account for a while (value on live tenants not checked).
   - *Closes the password page:* sent back to it on every request.
   - *The lock itself breaks:* the person gets in on the starting password. This is accepted, and tested for.
   - *Forgets the new password:* HR resets it by hand. No email works at these tenants.
7. HR's joiner form shows **Login not used yet**, **Signed in on {date}, but has not chosen their own password yet**, or **Signed in on {date}. They have chosen their own password.**

### 4.2 Flowchart

```mermaid
flowchart TD
  A[HR: Make their employee record] --> B[Employee form: date = today, help line]
  B --> C[HR saves Employee]
  C --> D[HR: Link the employee record - prefilled]
  D --> E{Confirm name: Link and make their login?}
  E -- Cancel --> D
  E -- Yes --> F{Joiner has an account?}
  F -- No --> N3[Link done. Words: no login was made. State: no login]
  F -- Yes --> G{Username switch on?}
  G -- No --> N1[Link done. Account untouched. Words: switch is off. DEFAULT]
  G -- Yes --> H{Starting password set, passes the site rule, Employee has no other login?}
  H -- No --> N2[Link done. Account untouched. Words say which]
  H -- Yes --> I[Make username: 6 digits, read it back from the database, up to 5 draws]
  I -- still blank --> N4[Link done. Account untouched. Words: try again]
  I -- stored --> J[One transaction: Employee.user_id, type, roles, password, caches, sessions, audit row]
  J -- any unexpected error --> R[Everything rolled back, including the link. HR sees an error and presses again]
  J -- ok --> K[Box: message + Copy]
  K --> L[HR pastes in WhatsApp]
  L --> M[Joiner signs in with username + starting password]
  M --> P[Lock: only the password page opens]
  P --> Q[Joiner chooses own password]
  Q --> S[Portal Home. Issue a new password now refused]
  N1 -. System Manager turns the switch on .-> T[HR: Issue a new password - makes the login now. OQ-1]
  N2 -. setting fixed .-> T
  N4 -. press again .-> T
  T --> K
```

### 4.3 State diagram (the login, after the link)

```mermaid
stateDiagram-v2
  [*] --> JoinerAccountOpen: HR made the joiner sign-in (existing)
  JoinerAccountOpen --> LoginUnused: link + all checks pass (HR, server)
  JoinerAccountOpen --> LinkedNoLogin: link + a check fails (HR, server) - account kept
  JoinerAccountOpen --> NoAccount: link with no joiner sign-in (HR, server)
  LinkedNoLogin --> LoginUnused: Issue a new password once the cause is fixed (HR, server) - OQ-1
  LinkedNoLogin --> Deleted: retention job deletes a leftover JOINER account (job) - as today
  LoginUnused --> SignedInNoOwnPassword: joiner signs in (Frappe stamps last_login)
  LoginUnused --> ChoseOwn: joiner chooses password (Frappe stamps last_password_reset_date)
  SignedInNoOwnPassword --> ChoseOwn: joiner chooses password
  LoginUnused --> LoginDisabled: Employee saved as not Active (Frappe, employee.py:300-309)
  SignedInNoOwnPassword --> LoginDisabled: same
  ChoseOwn --> LoginDisabled: same
```

Section 7 gives, for each state, who may move it, the server guard, what is refused, and the AC.

---

## 5. Epic and user stories

**Epic E-181.** *When HR links a joiner to their employee record, the joiner's sign-in becomes a working employee login that opens only after they choose their own password, and HR gets one Hindi-and-English message to paste into WhatsApp.*

Size: 1, 2, 3, 5. No 8: the first draft's "promotion" story was split into four.

| ID | Story | Pts | INVEST note |
|---|---|---|---|
| **US-1** | As an **HR Manager** I want Date of Joining filled with today and a line saying what to do with it, so that I do not type the same date on every hire, and I do not back-date by accident. | 2 | Independent. Testable. |
| **US-2** | As an **HR Manager** I want "Their employee record" already filled with the Employee I just saved, so that I do not pick the same person twice, and I still read the name back before it cannot be undone. | 2 | Valuable: removes the double pick. |
| **US-3** | As an **HR Manager** I want the link to turn the joiner's sign-in into the employee's login (type, roles, Employee link, caches, sessions), so that the new employee can sign in. | 5 | Core. Split from US-4/5. |
| **US-4** | As an **HR Manager** I want a readable username (name plus six random digits) that I read back from the database, so that the login I hand over is the login that exists. | 3 | Carries SEC-4. |
| **US-5** | As an **HR Manager** I want the starting password to come from one per-tenant setting and the button to refuse in words when it is missing or too weak, so that no password lives in our public code. | 3 | Carries SEC-1. Blocked by ⚠ D-A. |
| **US-6** | As an **HR Manager** I want the link to still complete, with a plain-words reason and an untouched account, when a login cannot be made now (switch off, no password set, no sign-in, another login on the Employee, username not stored), so that a login problem never stops a hire. | 3 | The OPS-30 DEFAULT. |
| **US-7** | As an **HR Manager** I want one message, Hindi and English, with the login first and the install steps for Android and iPhone after, and a Copy button that works on a phone, so that I can send it on WhatsApp in one paste. | 5 | The WOW. Hindi is a draft for Surbhi. |
| **US-8** | As an **HR Manager** I want an **Issue a new password** button that makes a fresh unique password and a new message while the person has not chosen their own, and is refused on the server after that, so that closing the box or losing the message does not cost me a redo. | 3 | The earlier password stops working each time; the box points to Sent to wrong number (AC-130). |
| **US-9** | As an **HR Manager** I want a state line on the joiner form (not used / signed in but no own password / chose own password), so that I can chase the right person and notice a login someone else used first. | 3 | Detection for R1. |
| **US-10** | As a **joiner (Employee)** I must be unable to use the portal or any API until I have chosen my own password, so that the shared starting password is worth nothing after my first visit. | 5 | Real HTTP test. Fails open on error, said honestly. |
| **US-11** | As a **joiner turned employee** I must see only my own record, so that the shared starting password never shows me a colleague's pay. | 3 | "Must not". |
| **US-12** | As a **System Manager** I must be sure the nightly retention job and HR's Purge button never delete or strip an employee's login, so that the handover does not undo itself a month later. | 3 | Found by the BA. |
| **US-13** | As an **HR User of one company** I must not be able to read another company's login message, learn whether an account is still on the starting password, or exceed 30 calls an hour, so that a credential is only given to the people who may hand it over. | 5 | "Must not". |
| **US-14** | As **Surbhi** I want one audit row for each handover and each viewing of the message, with the old account type and roles on the handover row, so that a grievance a year later can be answered and a wrong promotion can be undone by hand. | 2 | |
| **US-15** | As **Surbhi** I want the starting password and the message kept out of logs, queue jobs, version history, email, the browser's page data, caches and this repository, so that the only copy is the one on HR's screen. | 3 | Carries SEC-7. |
| **US-16** | As a **System Manager / CXO** I want the slice never to switch `allow_login_using_user_name` on, so that the front door of every employee at a tenant changes only when a person decides, tenant by tenant. | 1 | Carries SEC-5, OPS-20. |
| **US-17** | As an **HR Manager** I want a short how-to that says what the message is, what to do if it goes to the wrong number, what a forgotten password needs, and what ticking "Force user to reset password" does, so that I do not learn it by accident. | 2 | Words only. |
| **US-18** | As a **maintainer** I want every sentence and comment that says the link "closes" the joiner sign-in rewritten, so that nobody is told the opposite of what the code does. | 1 | P1 wording (L2). |
| **US-19** | As **Surbhi** I want the System Settings "Force user to reset password" to be **locked** so that nobody can tick it and quietly switch off the forced-change check for the whole tenant. | 2 | Settled by counsel. |
| **US-20** | As an **HR Manager** I want a **Sent to wrong number** button that stops the old password at once, issues a new one, tells me first whether anyone signed in, and saves a record for the company's breach report, so that a mistyped number is handled in one press and can be reported. | 5 | Settled by counsel; **drawn in v2 and approved**. |
| **US-21** | As an **HR Manager** I want a unique random starting password for each worker, so that one leaked message opens one account and not every pending one. | 3 | **Drawn in v2, treated as accepted (R8).** Counsel's item. |
| **US-22** | As an **HR Manager** I want an unused starting password to stop working after 7 days and an amber line with a button to issue a fresh one, so that a forgotten login does not stay open for ever. | 3 | **Drawn in v2, treated as accepted (R8).** |
| **US-23** | ⚠ **Awaiting Surbhi (D-D).** As a **System Manager** I want the first-login lock to refuse when it breaks, **only** for people still on a starting password, so that a broken check can block new joiners but never the existing workforce. | 2 | Engineering's recommendation. |

**YouTrack-ready table** (do not import; the user decides)

| ID | Summary | Persona | Pts | ACs | Requirements |
|---|---|---|---|---|---|
| US-1 | Prefill Date of Joining with today, add help line | HR Manager | 2 | AC-1 to AC-6 | Ask 1; J3; 082-SEC-1 narrowed |
| US-2 | Prefill link dialog; keep the name read-back | HR Manager | 2 | AC-7 to AC-9 | J2; 082-SEC-6 |
| US-3 | Promote the joiner account to a System User with the Employee role on link | HR Manager | 5 | AC-10 to AC-22, AC-101, AC-102 | Ask 2; SEC-2, SEC-6; OPS-28 |
| US-4 | Username: name plus six digits, read back | HR Manager | 3 | AC-23 to AC-31 | Ask 3, Req 5; SEC-4; OPS-22, OPS-24 |
| US-5 | Starting password from one per-tenant setting; refuse when unset or weak | HR Manager | 3 | AC-32 to AC-37 | SEC-1; OPS-12, OPS-26 |
| US-6 | Link completes with words when no login can be made | HR Manager | 3 | AC-38 to AC-42 | SEC-5; OPS-20, OPS-30 |
| US-7 | Bilingual message with Copy, Android and iPhone steps | HR Manager | 5 | AC-43 to AC-56, AC-107 | Ask 4, Req 7; PRIV-2, PRIV-3; OPS-14, OPS-18 |
| US-8 | Issue a new password while unused | HR Manager | 3 | AC-57 to AC-61 | SEC-3; OPS-16 |
| US-9 | Three-line state on the joiner form | HR Manager | 3 | AC-62 to AC-64 | SEC-8 cl.5; OPS-19, OPS-27 |
| US-10 | Block until own password, over real HTTP | Employee | 5 | AC-65 to AC-73 | SEC-6; OPS-7, OPS-23, OPS-31 |
| US-11 | Promoted person sees only own record | Employee | 3 | AC-74 to AC-76 | (found: visibility) |
| US-12 | Retention job and Purge never delete the login | System Manager | 3 | AC-77 to AC-80 | PRIV-5 |
| US-13 | Door tests for Issue a new password | HR User, others | 5 | AC-81 to AC-86 | SEC-3; OPS-17, OPS-25 |
| US-14 | Audit rows | Surbhi | 2 | AC-87 to AC-91 | SEC-8; OPS-28, OPS-29 |
| US-15 | Credential reaches the response and nothing else | Surbhi | 3 | AC-92 to AC-96 | SEC-7; OPS-26 |
| US-16 | Slice never writes the username switch | CXO / System Manager | 1 | AC-41, AC-97, AC-98 | SEC-5; OPS-20, OPS-21 |
| US-17 | HR how-to | HR Manager | 2 | AC-99 | PRIV-4; OPS-11, OPS-18, OPS-28 |
| US-18 | Rewrite the "closed" sentences and comments | Maintainer | 1 | AC-9, AC-100 | L2; 01c §8 |
| US-19 | Lock the global reset setting | CXO / System Manager | 2 | AC-103 to AC-106 | Counsel item 3; SEC-6 cl.5; OPS-27 |
| US-20 | Sent to wrong number button and breach record | HR Manager | 5 | AC-108 to AC-115, AC-129 to AC-134 | Counsel answer 2; PRIV-4 |
| US-21 | Unique starting password per worker (awaiting D-B) | HR Manager | 3 | AC-117 to AC-120 | Counsel item 1 |
| US-22 | 7-day expiry of unused starting passwords (awaiting D-C) | HR Manager | 3 | AC-121 to AC-125 | Counsel item 2 |
| US-23 | Narrow fail-closed lock (awaiting D-D) | System Manager | 2 | AC-126 to AC-128 | Counsel item 3 |

**Settled stories (US-1 to US-20): 61 points** (54 for US-1 to US-18, plus 2 and 5). **US-21 and US-22 (6 points) are drawn in v2 and treated as accepted (R8). US-23 (2 points) awaits her.** US-5 (3 points) is withdrawn with D-B.

---

## 6. Data model

**No new DocType. No new field on any DocType.** Every row below is an existing field given a value, or an existing Select given two options.

| DocType | Field | Read / written | Why an existing field carries it |
|---|---|---|---|
| `User` | `user_type` (permlevel 1) | **Written**: "Website User" → "Employee Self Service" | Frappe's own bundle; `01c` §2. |
| `User` | roles (`Has Role`) | **Written by Frappe** when the type is set: becomes exactly the type's one role (`user.py:417-426`). The "Alvoraa Joiner" row goes. | The type rebuilds it; no hand-assembled list. |
| `User` | `username` (Data, unique) | **Written**: replaces the auto-made first-name value. **Read back** from the database. | The only field Frappe's lookup reads for a username (`user.py:825-845`). |
| `User` | password (`__Auth`) | **Written** | Frappe's own store. |
| `User` | `last_password_reset_date` | **Cleared**. Read for the lock and the state. | The signal the lock already reads (`auth.py:315-322`). |
| `User` | `last_login` (read-only) | **Cleared** at promotion. Read for the state line. | The earlier stamp is from the joining-form sign-in and would make a fresh login read "signed in". **Recommendation** (my choice; the alternative is to compare it to the handover time on the audit row). |
| `User` | `mobile_no`, `enabled`, `email` | **Untouched** | See AC-18. |
| `Employee` | `user_id` (permlevel 2 on tenants; HR writes it) | **Written** = the account | The lock only fires for a login that has an Employee row (`auth.py:405-407`); the type only keeps its role if the Employee already holds this `user_id` (`user_type.py:237-259`). |
| `Employee` | `date_of_joining` | Prefilled client-side from one new payload key | `reqd` on Employee. |
| `Alvoraa Joiner Submission` | `user`, `employee`, `status` | `user` and `status` are **not changed** by this slice; `employee` as today | "Which account was promoted" is **derived** (type is Employee Self Service **and** `Employee[row.employee].user_id == row.user`), so no marker field. |
| `Alvoraa Photo Access Log` | `source` (Select) | **Two new options:** "Joiner login handed over", "Joiner login message shown" | The doctype is already the joiner audit (`joiner_invite.py:879-903`). |
| `Alvoraa Photo Access Log` | `reason` (Small Text) | Written on the handover row: the old user type and old role names. **Never a credential.** | Gives the by-hand undo (OPS-28) a record that survives. `frappe.logger` lines are discarded at ERROR level in production (`01c` §0.3 item 1, `logger.py:12`), so a log line would not. |
| Redis hashes `alvoraa_password_chosen`, `alvoraa_is_a_joiner` | one entry each, per user | **Cleared** for the account | Two caches hold a stale answer (`auth.py:315-322`, `:544-552`). |
| Tenant setting: the starting password | one value per tenant | **Read only**; never in the repository | **⚠ D-A** decides where it lives. |

**What is derived and never stored:** the message (rebuilt on every press), the three state words, whether an account was promoted.

---

## 7. States and transitions

Terminal states and reversal: **linking is final** ("Made an employee" is terminal: `_refuse_a_revival`, `alvoraa_joiner_submission.py:157-165`). The promotion has **no Undo button**. The by-hand undo (set the type back to Website User, remove the role, clear the username, set a new random password, clear `Employee.user_id`, clear the cache keys) is written in the how-to and run once on the local bench (OPS-28; AC-99). Do not restore a database backup for one person.

| State | Who moves it, and the server guard | What becomes refused | HR sees | AC |
|---|---|---|---|---|
| **S1 Submitted** (existing) | HR presses **Link and make their login**. Guard: write on the row and on that Employee (`_the_submission(…,"write")`, `person.check_permission("write")`); row lock; `_must_be_ready`. | Linking twice | Blue banner, two buttons | AC-8, AC-17 |
| **S2 Made an employee, login unused** | Only the link. | **Issue a new password** is the only way to see the credential | Grey line | AC-10, AC-57, AC-62 |
| **S3 Signed in, no own password** | The joiner. Frappe stamps `last_login` (`sessions.py:292`). | Everything but the password page (lock) | Amber line | AC-62, AC-65 |
| **S4 Chose own password** | The joiner, through `update_password` (`auth.py:138-201` wraps Frappe's). | The message (server refuses); the button is hidden | Green line, no button | AC-58, AC-62 |
| **S5 Made an employee, login not made** (account kept, joiner role) | The link, when a check fails (AC-38, AC-40, AC-42). | Employee has no login; lock not armed (no `user_id`) | Amber "The login is not ready…" in the box; joiner form: see OQ-1 | AC-38 to AC-42 |
| **S6 Made an employee, no account** | The link, when the row has no `user` or the account is gone. | Nothing to show | Amber "No login was made…" | AC-39 |
| **S7 Login disabled** | Frappe, when the Employee is saved as not Active. | Sign-in | Not shown by this slice | AC-20 |

**Retention rule by state:** S2, S3, S4, S7 are **never** deleted or stripped by the retention job or Purge (AC-77 to AC-80). S5 is a joiner account and **is** deleted as today (AC-80).

---

## 8. Permission and visibility matrix

Roles: **HR Manager** and **HR User** (the two hand-over roles, `HR_ROLES_WIDE` in `joiner_invite.py:83`, DEFAULT; narrowing to HR Manager is `01c` ⚠ DECISION 3, OQ-7), **System Manager**, **CXO** (sees all companies; holds no extra right here), **Line manager**, **Plain employee**, **The joiner, before the link**, **The promoted person**, **Guest**.

| Action | HR Manager | HR User | System Manager | CXO | Line mgr / plain employee | Joiner before link | Promoted person | Guest |
|---|---|---|---|---|---|---|---|---|
| Press **Make their employee record** (prefill with date) | Yes (create on Employee) | Yes if create on Employee | Yes | no extra | No | No | No | No |
| Press **Link and make their login** | Yes, row they can write + Employee they can write | Same | Yes | no extra | No | No | No | No |
| See the message (first time, in the link answer) | Yes | Yes | Yes | no extra | **No** | **No** | **No** | **No** |
| **Issue a new password** | Yes, row they can read, company-scoped by User Permission, while unused | Same | Yes | no extra | **No: refused** | **No** | **No** | **No** |
| See the state line | Yes (loads with the form they can read) | Same | Yes | no extra | **No** | No | No | No |
| Read `User.username` / `User` record | **No read on User** (`01c` §2). The username reaches HR only inside the message for one row they can read. | Same | Yes | no extra | No | No | No | No |
| Read the audit rows | Yes, company-scoped by the existing hook | **No** (only System Manager and HR Manager hold read) | Yes | no extra | No | No | No | No |
| Set or read the starting password | **No** | **No** | Per ⚠ D-A | no extra | No | No | No | No |
| Switch `allow_login_using_user_name` | No | No | **Yes, by hand, per tenant, on Surbhi's word** | no | No | No | No | No |
| Read another employee's record or pay | as today | as today | as today | as today | as today | n/a | **No** (own row only) | No |

**Negative cases, said plainly (each has a test):**
- A line manager, a plain employee, a joiner, a promoted person and Guest **cannot** call **Issue a new password** (AC-81).
- An HR User narrowed to company A **cannot** open company B's message (AC-82).
- **No one** can ask whether an account is still on the starting password except by naming a joiner row they can already read (AC-83). The call takes the submission name and nothing else.
- The promoted person **cannot** read another employee (AC-74).
- HR who press the button have **no** read on `User`; they still receive one username, for one row. That is a **widening** and is recorded here (PRIV-1 cl.2).

**Row scope, said exactly:** `Alvoraa Joiner Submission` has **no** `permission_query_conditions` and **no** `has_permission` hook (`01c` §3, from `hooks.py:720-795`; I did not re-read those lines). It has a `company` Link, so a **Company User Permission narrows it only where a tenant has set one**. Where none is set, an HR login reads every row. **Not checked on any tenant.** This predates the slice (`01c` R4); the slice raises the value of a row, so it is named with an owner in section 14.

---

## 9. Acceptance criteria

Every AC names its oracle (a field value, a document state, an HTTP status, a text). **"Fails first"** means: the test must be run once against a deliberately broken build and be seen to fail for the right reason, then restored (CLAUDE.md §0, habit 5). Test fixtures use a **random starting password made at test time**, never a literal. All tests run as **HR Manager**, not Administrator, unless stated.

The words in quotes are in section 10 (M-n). Text marked **DRAFT** is mine and is for Surbhi to correct.

### US-1 · Joining date

- **AC-1** *Given* a Submitted, unlinked, unerased joiner and an HR Manager, *when* they press **Make their employee record**, *then* `details_for_a_new_employee` returns the ten keys it returns today **plus** `date_of_joining` equal to `frappe.utils.today()`, and the new Employee form shows that date. *Oracle:* the key set has 11 members; the value equals today.
- **AC-2** *Given* the same call, *then* no other date key is returned. *Oracle:* key-set equality. The 082-SEC-1 test is **narrowed to allow exactly `date_of_joining`, not deleted**; it **fails first** when `date_of_birth` is added.
- **AC-3** *Given* an HR user opens a plain **New Employee**, *then* Date of Joining is empty and the help line of AC-4 is not shown.
- **AC-4** *(Withdrawn 17 Dec 2026.)* The help line under Date of Joining hung on a 600 ms timer and may not appear; the blue banner of AC-6 is the warning. The timer is removed.
- **AC-5** *Given* HR saves that Employee with today's date, *then* no `Attendance` row dated before today exists for them. *Oracle:* `frappe.db.count("Attendance", {"employee": e, "attendance_date": ["<", today]}) == 0`. *(A back-dated date is HR's own act, covered by the blue banner. Not an AC.)*
- **AC-6** *Given* status "Submitted" and no employee, *then* the joiner form's blue banner reads exactly "The joining date is filled in with today's date. Change it to their real first working day, earlier or later — any day before their real start marks them absent for every day since." *(Surbhi, 17 Dec 2026, replacing the old "It will not fill in the joining date" wording, which this slice made false. It is outside prototype v2, with her yes.)* *Oracle:* string equality with the banner in `alvoraa_joiner_submission.js`.

### US-2 · The link dialog

- **AC-7** *Given* HR has just saved the Employee that was opened from this joiner form, *when* they press **Link the employee record**, *then* "Their employee record" shows that Employee as `HR-EMP-00431 · Hemant Bhandari` with the help text of the prototype. *Given* no Employee, or **more than one** Employee, qualifies, *then* the field is **empty**. *Oracle:* two Employees of the same name created by the same HR user today produce an empty field. **The rule for "qualifies" is OQ-4** (DEFAULT: created by this HR user today, `employee_name` equal to the joiner's full name, no `user_id`, not named on another joiner row).
- **AC-8** *Given* the field is prefilled, *then* **nothing is linked** until HR presses **Next** and then **Link and make their login**; the confirm step still shows the name, id, designation, branch, joining date and the photograph and document lines **read from the Employee row**, not from the form (082-SEC-6). *Oracle:* no call to `link_the_employee` is made before the second button; the confirm title is "Link this invite to {name}?".
- **AC-9** *Given* the confirm step, *then* its body contains M-13 and its buttons read **Cancel** and **Link and make their login**; and the old sentence "their joiner sign-in is closed" appears **nowhere** in `alvoraa_joiner_submission.js`. *Oracle:* text equality; a grep for the old phrase returns 0 (**fails first**).

### US-3 · The promotion

- **AC-10** *Given* the username switch is on, the starting password is set and passes the site rule, a joiner row with an open account A (Website User, joiner role, enabled) and an Employee E with no `user_id`, *when* an **HR Manager** confirms the link, *then*: `Employee[E].user_id == A`; `User[A].user_type == "System User"` (Surbhi, 17 Dec 2026: the account is a System User holding the Employee role, not Employee Self Service); the roles of A are exactly `{"Employee"}` and there is **no** `Has Role` row for "Alvoraa Joiner"; `User[A].enabled == 1`; the row's `employee == E` and status is "Made an employee". *Oracle:* those database values. *Not an Administrator session* (SEC-2).
- **AC-11** *Given* AC-10, *then* the roles of A are **not empty**. *Why this has its own line:* Frappe empties the roles when the type is set and only puts the type's role back **if an Employee row already holds `user_id`** (`user.py:417-426`, `user_type.py:237-259`). A build that sets the type first fails here. **Fails first:** swap the order.
- **AC-12** *Given* any one step of the promotion raises an **unexpected** error (force one after the type is set), *then* **nothing** changed: type, roles, username, password hash, `Employee.user_id`, the row's `employee` and status, the two caches, the audit rows. *Oracle:* each read back equals its value before. *(The five **expected** reasons in AC-42 are different: there the link completes.)*
- **AC-13** *Given* both caches were seeded with "yes" for A before the press, *then* afterwards `frappe.cache().hget("alvoraa_password_chosen", A)` and `hget("alvoraa_is_a_joiner", A)` are **empty or 0**. **Fails first:** skip the clear. *(The first cache re-arms the lock; the second would otherwise keep pinning a promoted person to the joining form.)*
- **AC-14** *Given* A held a live session, *then* afterwards there is no `Sessions` row for A.
- **AC-15** *Given* A had a `last_password_reset_date` (the joiner changed a stage-one password) and a `last_login`, *then* afterwards **both are empty**. **Fails first:** leave the date and watch AC-65 fail.
- **AC-16** *Given* Employee E already has `user_id` = B where B ≠ A, *then* the link completes, A is **unchanged**, `Employee[E].user_id` is still B, and HR sees M-6. *Given* `user_id` is already A, *then* the promotion proceeds and is safe to run (idempotent).
- **AC-17** *Given* the link has been made once, *when* HR (or a second HR user) presses link again, *then* it is refused with the existing words ("is already the employee record for this person…") and **exactly one** "Joiner login handed over" row exists. *Oracle:* row count; the two presses are sequential in the test (the row lock `for_update` at `joiner_to_employee.py:~176` is what serialises real concurrent presses).
- **AC-18** *Given* the old sign-in id was a mobile number and `User.mobile_no` is kept, *then*: **(a)** with `allow_login_using_mobile_number` **off**, `POST /api/method/login` with that number and the starting password is refused with Frappe's standard refusal; **(b)** with it **on**, the same request signs in to **A only**, and the lock (AC-65) redirects to the password page. *Oracle:* HTTP status and body. **DEFAULT:** `mobile_no` is left untouched. *(This corrects the earlier claim "fails closed" — 0.5.)*
- **AC-19** *Given* an HR user re-saves Employee E afterwards (changes designation), *then* A's type is still "Employee Self Service", its roles are still exactly `{"Employee Self Service"}`, its username is unchanged and it is enabled. *(Frappe's `Employee.update_user` re-saves the User; this proves it does no harm.)*
- **AC-20** *Given* Employee E is saved as **Left**, *then* `User[A].enabled == 0`. *Oracle:* the value. Frappe standard (`employee.py:300-309`); pinned so a future change is noticed.
- **AC-21** *Given* a joiner row is set to **Cancelled** or **Expired**, *then* `end_the_sign_in` still closes its account (enabled 0, roles gone, password destroyed, sessions cleared). *And given* "Made an employee" with **no** promotion (AC-42), *then* the account is **not** closed.
- **AC-22** *Given* the diff, *then* `ignore_permissions` in `joiner_invite.py` rises from 5 to **at most 6**, in `auth.py` stays **0**, in `joiner_to_employee.py` gains **none**, in the **same commit** as the ceiling test with the reason beside it; and the whole promotion works in an **HR Manager** session. *Oracle:* the existing `TestSec16IgnorePermissionsCeiling` (`test_portal_security_010.py`, ~976) plus one HR-Manager end-to-end test. *(I read the dict at ~968-982 but did not re-count the 5; `01c` §6 SEC-2 states it.)*

### US-4 · The username

- **AC-23** *Given* a promotion, *then* the stored username matches `^[a-z.]+[2-9]{6}$` (letters and dots, then **six digits, each 2 to 9**) and is not all digits and holds no `@`. *Oracle:* regex on `User.username` read from the database.
- **AC-24** *Given* the full name "Hemant Kumar Bhandari", *then* the stem is `hemant.bhandari` (first and last word); "Hemant" gives `hemant`. *Given* "D'Souza Anne-Marie", *then* characters outside a to z are dropped from each word before joining. Stem truncated to 20 characters. **[ASSUMPTION]** (OQ-9): the brief says "name plus numbers" and gives one two-word example. *Oracle:* the three examples.
- **AC-25** *Given* a name with **no Latin letters** ("हेमंत भंडारी"), *then* the stem is `user`, so the login is `user` plus six digits, and the sign-in works (AC-65). **[ASSUMPTION]** `user` is the brief's own example (§17).
- **AC-26** *Given* the digits, *then* they come from the `secrets` module, and `random` and counters are not used. *Oracle:* static check of the module's imports. *(This proves the source, not randomness. Said plainly.)*
- **AC-27** **(SEC-4, the silent blank)** *Given* another user already holds the exact username the generator will draw (seed the digits), *when* A is promoted, *then*: Frappe blanks A's username without any message (`user.py:753-757`); the code **reads `User.username` back**, sees it empty, draws again (up to **5** draws in all), and the message HR receives contains **the value now in `tabUser`**. *Oracle:* the message's username line `==` `frappe.db.get_value("User", A, "username")` read in the test. **Fails first:** remove the read-back; the message then names a username that is not in `tabUser`.
- **AC-28** *Given* all five draws clash (seed all five), *then* no login is made, the response holds **no message and no credential**, A's type, roles, password and `Employee.user_id` are unchanged, the link completes, and HR sees M-7.
- **AC-29** *Given* an existing user whose username differs only in **case** (`Hemant.Bhandari482917`), *then* it counts as a clash. *Oracle:* `tabUser.username` collation is `utf8mb4_unicode_ci` on `test_site` (**read 16 Dec 2026**); live tenants **not checked**.
- **AC-30** *Given* the database itself raises a duplicate-key error on the write (two presses between "check" and "write"), *then* the code treats it as a clash and redraws; HR never sees a stack trace and A is never left half-written.
- **AC-31** *Given* the joiner account carried Frappe's auto-made username (`hemant_bhandari`, `user.py:742-744`), *then* after promotion that old value is **gone**: it matches no account at sign-in. *Oracle:* `User.find_by_credentials("hemant_bhandari", …)` returns nothing.

### US-5 · The starting password

- **AC-32** *Given* the setting is **empty or only spaces**, *when* HR presses link, *then* the link completes, A is unchanged (AC-42), and HR sees M-4, which **names the missing setting and who sets it**. **Fails first** (SEC-1b, c): set it, see the promotion succeed; clear it, see this test fail; restore.
- **AC-33** *Given* the setting holds a test value V, *then* after promotion the sign-in with V works for A. *Oracle:* `frappe.utils.password.check_password(A, V)` succeeds, over HTTP in AC-65.
- **AC-34** *Given* the site's password rule is on at score 2 (`enable_password_policy = 1`, `minimum_password_score = 2` on `test_site`, read 16 Dec 2026), *then* the promotion **runs `test_password_strength` on V itself** and refuses with M-5 if V fails. *Oracle:* a weak V is refused; a strong V passes. **The test calls the strength check directly**, because a User save skips it under test (`user.py:218-219`). *(Live tenants' values: not checked.)*
- **AC-35** *Given* the diff, *then* `ignore_password_policy` appears **nowhere**. *Oracle:* grep returns 0.
- **AC-36** *Given* CI, *then* `scripts/check_no_demo_passwords.py` scans the new modules and `docs/slices/182-joiner-to-employee-handover/`, which it does not today (`SCAN_DIRS`/`SCAN_FILES` at lines 48-63 list only `demo`, `docs/pp_jewellers` and three files). *Oracle:* the check **fails** when a password-shaped literal is put into a new module (**fails first**); it passes on the scrubbed docs.
- **AC-37** *Given* V is set, *then*: **(a)** `frappe.defaults.get_defaults()` (the source of the browser's `sysdefaults`) does not contain V; **(b)** `get_cover_settings()` as HR Manager returns no V; **(c)** no `Version` row contains V; **(d)** `get_cover_settings` and `all_settings` show at most "set" or "not set". *Oracle:* substring search. **This AC passes under either D-A route. It is the one that fails if the value is stored as a plain global default.**

### US-6 · When a login cannot be made now

**⚠ DEFAULT for AC-38 (OPS-30): the link still happens, no login is changed, HR is told in words.** The alternative (refuse the whole link while the switch is off) is Surbhi's to ask for.

- **AC-38** *Given* `allow_login_using_user_name` is **off**, *when* HR confirms the link, *then*: the row has `employee` set and status "Made an employee"; the photograph and documents were copied as today; **A is unchanged** (type "Website User", roles `{"Alvoraa Joiner"}`, username, password hash, `Employee.user_id` empty); there is **no** "handed over" row; the response has **no** message; HR sees M-2 and the counts line reads "Their joiner sign-in is kept, not yet an employee login."
- **AC-39** *Given* the row has no `user`, or the account is gone, *then* the link completes, nothing is created, HR sees M-3, the counts line has no sign-in sentence, and the joiner form shows M-12.
- **AC-40** *(OQ-1 closed: build it)* *Given* S5 (the login is not ready because the switch is off, the setting is missing, and so on), *then* the joiner form shows the amber line M-27 **with the button Issue a new password on the right**. *When* HR presses it **while the cause remains**, *then* a short box (M-28) says nothing was changed and no row is written. *When* the cause is fixed (switch on), *then* the press makes the login **by the same function** and rules as AC-10 to AC-37, the box shows the message, and one "Joiner login handed over" row is written. *Given* the account has since been deleted by retention (AC-80), *then* HR sees M-3. The C3 line ("No login was made", M-12) has **no** button. *Oracle:* button presence per state; the row count; the text.
- **AC-41** *Given* any press, *then* `System Settings.allow_login_using_user_name` has the same value before and after, and no module in the diff calls `set_value`, `set_single_value` or `set_default` on it or saves System Settings. *Oracle:* the value; a static scan.
- **AC-42** *Given* each of the six causes (switch off; setting unset; setting too weak; Employee has another login; username not stored; no account), *then* in every case: the link completed; A and the Employee are unchanged where AC-38 says so; **no** "handed over" row; **no** credential in the response; the right M text. *Oracle:* one parametrised test, six rows.

### US-7 · The message

The template is the approved text in `01b` §5 and in `prototype-v1.html` (`buildMessage`), plus the line of AC-46. **The Hindi is a draft for Surbhi.**

- **AC-43** *Given* a built message, *then* the lines for username, password and address (the three values) all occur **before** the first install step ("ANDROID"). *Oracle:* `index(address) < index("ANDROID")`, and the username and password lines come before the address line. *(The prototype's 186 of 1,423 characters is a measurement of the sample, not the test.)*
- **AC-44** *Given* a joiner whose record has every other field filled (employee id, designation, branch, department, date of joining, mobile, personal email, address, documents, the submission name), *then* **none** of those values appears in the message. *Oracle:* a test **built from the submission's field list**, so a field added later cannot escape it (PRIV-3). The only substituted values are: first name, username, starting password, address, HR name and contact.
- **AC-45** *Given* the message, *then* it holds, in order: Android (Chrome) steps 1 to 3 and iPhone (Safari) steps 1 to 3, each as a Hindi line then an English line, and each string **equals** the one in `www/field-checkin.html` `renderA2HS` (lines 864-885). *Oracle:* the test reads that file and compares; a change to either copy fails the test.
- **AC-46** *Given* the heading "फ़ोन पर Alvora रखें / Keep Alvora on your phone", *then* the **next** pair, before the phone blocks, reads in English "Do this AFTER you have signed in and the app is open." and in Hindi **DRAFT** "यह तभी करें जब आप साइन इन करके ऐप खोल चुके हों।" *Why:* the sign-in page carries no manifest, so Chrome there offers only a plain shortcut (DevOps §2, **inferred, not run**). **Not in prototype v1; drawn in v2 and approved 16 Dec 2026.** *Oracle:* string present, after the heading, before "ANDROID".
- **AC-47** *Given* the message, *then* it names the three labels **"Old Password"**, **"New Password"**, **"Confirm New Password"**, and the test reads `frappe/www/update-password.html` in the installed Frappe and asserts all three are present, so a Frappe upgrade that renames them fails. *(Present at lines 26, 40, 69 of the file in `a104t-bench`, read 16 Dec 2026.)*
- **AC-48** *Given* the product, *then* the Hindi line comes first in each pair, **both** languages are always present, and **no** English-first switch, language setting or per-user choice exists. *Oracle:* a search of the diff for a language parameter; the message has Hindi before English in every pair. *(The prototype's switch is review scaffolding.)*
- **AC-49** *Given* every string the slice adds, *then* none contains "expire", "expires", "valid until", "stops working", "countdown", or the Hindi for "expires". *Oracle:* a search of the message template and the new JS strings (**fails first**). *(Surbhi's decision: unused logins do not expire.)*
- **AC-50** *Given* the message template, *then* it equals the approved template with the five placeholders, so a sentence added later fails. In particular it contains **no sentence telling the person not to share their password**. *(The word "Share" in the iPhone step is the Share button, not advice.)* *Oracle:* string equality of the template.
- **AC-51** *Given* the tenant has an HR phone or email set, *then* the last line reads "If you get stuck, call: {HR name, number}" with the HR name = the signed-in HR user's full name and the contact = `hr_contact()` (phone, else email). *Given* the tenant has neither, *then* **both** language lines are left out. **[ASSUMPTION]** on the source of the HR name (the prototype shows a sample only). *Oracle:* the string with and without settings.
- **AC-52** *Given* the box, *when* HR presses **Copy message**, *then* the text written to the clipboard **equals** the text in the box (one build, not two). *Given* the clipboard works, *then* the button reads "Copied" for four seconds and the status line reads M-15a. *Given* the browser refuses, *then* the whole text is selected and the status reads M-15b. *Oracle:* the argument to the clipboard call equals the textarea value; both paths run (the local bench over plain HTTP exercises the refusal path).
- **AC-53** *Given* the result box, *then*: title M-1; heading and one-line help M-16; the message in a **read-only** box of 16 px text; the status line has `role="status"`; the counts sit **below** the box (M-1's "details" line, photograph line, documents line); an **amber document alert, when there is one, sits above the box** ([ASSUMPTION], `01b` open question 6); actions are **Close** then **Copy message**, right-aligned on one line; focus lands on **Copy message**; Escape closes. *Oracle:* DOM order and attributes in a browser test.
- **AC-54** *Given* the address line, *then* it is this site's own address (no default port: `_plain_url()`, `joiner_invite.py:~340`) followed by `/hrms-employee`, and opening it signed-out on a phone reaches the sign-in page. **[UNVERIFIED — engineer to confirm]**: the prototype shows `/hrms-employee`; I did not run a signed-out request.
- **AC-55** *Given* a 390 px wide screen, *then* **Copy message** is visible without scrolling the dialog and is at least 44 px high. *Oracle:* manual check, recorded in the test report. (Not testable on the bench; DevOps §3 item 7.)
- **AC-56** **(process gate)** *Given* the release, *then* it does not go to any real person until the user has written in this folder that she has read the Hindi (every line marked DRAFT here and in the prototype). *Oracle:* a dated line from the user in `docs/slices/181-…/`. **Nothing in the build treats the designer's or engineer's Hindi as approved.**

### US-8 · Issue a new password

- **AC-57** *Given* a promoted account that has no password of its own, *when* HR presses **Issue a new password** (the button on the form, in S2, S3, expired, and the not-ready line once the cause is fixed), *then* the box (title "Issue a new password") shows the message with a **new** unique password and the note M-17; **the earlier password stops working at once** and any live session of the account ends. *Given* the button is pressed twice, *then* the second password differs from the first and only the second signs in. *Oracle:* sign-in with each password; string inequality. *(Replaces "same string again": with a unique password per person and no stored copy, "show" would be false. D-B is drawn in v2 and approved.)*
- **AC-58** *Given* `last_password_reset_date` is set in the database, *then* the call is refused with M-8 and the response holds **no message**; and *given* it is set one moment later, **the very next call refuses**. *Given* the Redis "has chosen" entry says yes but the database date is empty (a stale yes), *then* the call **still shows the message**, because it reads the database, not the cache. **Fails first.**
- **AC-59** *Given* the form loads, *then* the button **Issue a new password** shows, on the right of the state line, in: grey (not used), amber (signed in, no own password), **amber (expired)** and amber (not ready). It is **hidden, not greyed**, in green (chose own password), in C3 (no login was made), and on any row that is not "Made an employee". *Oracle:* button presence per state, over the six states.
- **AC-60** *Given* the row was erased (`erased_on` set), *then* the call is refused with M-9. *(The message needs the first name, which erasure removes.)*
- **AC-61** *Given* a row made an employee **before this slice** (its account closed, disabled, no roles) or one whose account is not the promoted one, *then* the call is refused with M-21 and creates no row. *(Existing hired rows are not touched by this slice: section 12.)*

### US-9 · The state line

- **AC-62** *Given* a promoted account, *then* the joiner form shows exactly one of:
  - `last_login` empty, `last_password_reset_date` empty, handover under {n} days old → **grey**: "**Login not used yet.** Made on {date}." + **Issue a new password**. *{date}* = the day of the **latest** "Joiner login handed over" or "Joiner login message shown" audit row (V2-7: the prototype keeps the original date after a wrong-number press; I recommend the latest, because that is when the working password was made. Surbhi to confirm).
  - `last_login` set, `last_password_reset_date` empty → **amber**: "**Signed in on {date}, but has not chosen their own password yet.** They may be stuck on the password page." + **Issue a new password**. *{date}* = the day of `last_login`.
  - handover older than {n} days and no date → **amber, expired** (AC-122).
  - `last_password_reset_date` set → **green**: "**Signed in on {date}.** They have chosen their own password." and **no** Issue button. *{date}* = the day they chose it, **not** the latest sign-in.
  *Oracle:* four fixtures, four texts. **My choice, not in the prototype:** the green date is a fixed day, so the form is not a live activity monitor (compliance prohibition on individual-level surveillance). Surbhi may overrule.
- **AC-63** *Given* the form loads, *then* the state is **computed on the server at load**, from the database, and is **not stored** in any field; it is **not** shown on the Employee form (`01b` ⚠ DECISION 4, DEFAULT). *Oracle:* no new column; the Employee form has no such line.
- **AC-64** *(replaced after counsel, see AC-103)* *Given* System Settings `force_user_to_reset_password` is changed from empty or 0 to a number, *then* the save is **refused** and no user's `last_password_reset_date` changes. The old characterisation test (stock Frappe stamps today on every empty date: `system_settings.py:148-152`, `:212-213`, `:233-241`) is kept **only** as the proof that the refusal is needed: it runs with the lock removed, fails, and is restored (**fails first**).

### US-10 · Blocked until the person chooses their own password (real HTTP)

- **AC-65** *Given* a promoted account A with `Employee.user_id` set, *then*, over **real HTTP** (not by calling the function):
  1. `POST /api/method/login` with A's **username** and the starting password → signed in (status 200).
  2. `GET /hrms-employee` → **302 to `/update-password`**.
  3. `GET /api/method/<any portal method>` → **403** with M-10.
  4. A second portal page request (the Back button) → **still 302**.
  5. `POST update_password` with the starting password as Old Password and a strong new one → success.
  6. `GET /hrms-employee` → **200**; the API call → **200**.
  *Oracle:* the six statuses.
- **AC-66** *(so the test cannot pass for the wrong reason)* *Given* AC-65 but with `Employee.user_id` cleared, *then* step 2 does **not** redirect, and the test asserts that. *Why:* the gate returns early for a login with no Employee row (`auth.py:405-407`).
- **AC-67** *Given* the promoted person signs in, *then* they are **not** sent to `/joining?one-page=1` and are not refused with "This sign-in only opens your joining form". *Oracle:* the redirect target; the joiner-role cache is empty (AC-13).
- **AC-68** *Given* the new password is chosen, *then* signing in with the starting password is **refused**. *Oracle:* status and Frappe's refusal.
- **AC-69** *Given* a new password that fails Frappe's rule (for example 6 characters), *then* the page refuses it in English, the password is **unchanged** and the lock still holds. *Oracle:* the response and AC-65 step 2 afterwards. *(Recorded, not fixed: OQ-5.)*
- **AC-70** *Given* the lock raises an unexpected error, *then* the person gets in (the existing `test_it_fails_open` stays green). **No** text in the message, the box, the how-to or this slice's strings says the portal is "always" or "cannot" be used before the password changes. The true sentence is: **"the portal is unusable until they choose a password, unless the lock itself breaks."** *Oracle:* a search of those strings for "always".
- **AC-71** *Given* `allow_consecutive_login_attempts` is on at the bench's own value, *when* six wrong sign-ins are sent for A and then the **right** password, *then* the account-lock refusal is returned. *Oracle:* the refusal text. *(The nginx 5-a-minute limit is not testable on the bench: DevOps OPS-23; **not claimed**.)* Live tenant values of `allow_consecutive_login_attempts` and `allow_login_after_fail` are read before each switch-on (section 14).
- **AC-72** *Given* A's username `hemant.bhandari482917`, *then* signing in with `Hemant.bhandari482917` reaches **the same account**, and so does signing in by the **email**. *Oracle:* the account name from `/api/method/frappe.auth.get_logged_user` in each case. *(Case-insensitivity rests on the collation in AC-29; if a tenant's collation differs, this fails there and the how-to says so.)*
- **AC-73** *Given* the sign-in page for a signed-out person (not the joining-form variant), *then* its username label reads "Email / Username" and a `usr` value that is a username is posted to `/api/method/login` unchanged (`alvoraa-login.html:509`, `:714-740`). *Oracle:* the label text; AC-65 step 1.

### US-11 · Own record only

- **AC-74** *Given* the promoted person has signed in and chosen a password, *then*, as that person over HTTP: a request for **another employee's** `Employee` record is refused; a list of `Employee` returns only their own row; a request for another employee's `Salary Slip` is refused. *Oracle:* statuses and row counts. Fixture: a second Employee with a Salary Slip. **An empty result is not a pass**; the fixture must show the other rows exist for an HR user.
- **AC-75** *Given* the first sign-in has happened (at the latest), *then* a `User Permission` row exists: allow Employee, `for_value` E, user A (`own_record_permission.on_login`, `hooks.py:28-30`; ERPNext also makes it on an Employee save when `create_user_permission` is ticked, default 1 in `employee.json`). *Oracle:* the row.
- **AC-76** *(kill criterion 2; brief persona scenario C1)* *Given* A signed in as an Employee Self Service user, *then* the portal Home loads and **every call its first paint makes** returns 200. *Oracle:* the list of calls is produced by reading the page and is attached to the test; any 403 fails. **Needs validation (OQ-10):** this account type has never been exercised on this bench. If a call needs the `Employee` role, which Frappe removes from this type on every save (`user.py:417-426`), stop and send back to the product manager.

### US-12 · The retention job and Purge

- **AC-77** *Given* a promoted account A, a row in "Made an employee" with its files already deleted, *when* `joiner_housekeeping._erase_the_redundant_copies` runs, *then* the row is erased (fields stripped, `erased_on` set) **and A still exists, is enabled, is "Employee Self Service", has exactly its role, and `Employee.user_id` still equals A**. **Fails first:** with the guard removed, A is deleted.
- **AC-78** *Given* the same row, *when* an HR Manager presses **Purge on their request**, *then* the same holds.
- **AC-79** *Given* the guard, *then* it decides by the account (it no longer holds the joiner role), the way `end_the_sign_in` already refuses a non-joiner account (`joiner_invite.py:~705`, ALV-590); it must **not** strip the name, disable it or delete its roles on the fallback path either. *Oracle:* A's first name, `enabled` and roles after a forced delete failure.
- **AC-80** *Given* an account that is **still a joiner account** (S5), *when* the job erases the row, *then* it is deleted as today (pinned).

### US-13 · The doors of Issue a new password

- **AC-81** *Given* six callers over `/api/method`, *then*: Guest, a joiner account, a plain staff login and a line manager are **refused**; an HR User and an HR Manager are **allowed** on a row they can read. *Oracle:* six statuses. The refusal goes through `refuse(...)` so it is logged.
- **AC-82** *Given* an HR User narrowed to company A by a **Company User Permission**, and a promoted account on a company B submission, *then* the call is refused. Fixture: a second Company, the User Permission row, a submission on each, a promoted account on B. **An empty result with no User Permission set is not a pass; it means the wrong fixture.**
- **AC-83** *Given* a `GET`, *then* refused. *Given* an extra `user` or `email` argument, *then* the response is identical to the call without it. *Given* a submission name that does not exist, and one the caller may not read, *then* the **same sentence** (M-19) comes back for both. **[Small difference from `_the_submission`, which answers a missing row and a refused row differently; the engineer wraps it.]**
- **AC-84** *Given* the 31st call by one user within an hour, *then* it is refused (`_limited(HR_KEY, "user", limit=30)`). *Oracle:* the 31st status.
- **AC-85** *Given* any answer from the endpoint, *then* the response carries `Cache-Control: no-store`.
- **AC-86** *Given* the call, *then* it takes **only** the submission name, `require_form_on()` and `_require_hr(…, HR_ROLES_WIDE)` apply, and the row is read through `_the_submission(…, "read")` so User Permissions apply. *Oracle:* the function signature has one parameter; the three calls are present.

### US-14 · Audit

- **AC-87** *Given* one promotion and two views, *then* `Alvoraa Photo Access Log` holds exactly **three** new rows: one "Joiner login handed over" and two "Joiner login message shown", each with `viewed_by` = the actor, `reference_name` = the submission, `company` = the submission's company; **two views on one day give two rows** (no daily dedupe). *Oracle:* row count and values. **No column of any row contains the starting password or any part of the message** (substring search over every field).
- **AC-88** *Given* an HR Manager of company B, *then* they cannot list company A's rows (the existing `photo_log_query_conditions` hook). *Oracle:* a list as that user.
- **AC-89** *Given* the audit row **cannot be written**, *then* the view is **refused** and the promotion is rolled back (as `log_an_export` refuses an export it cannot record: `joiner_invite.py:~838-851`). **[Recommendation to the security engineer]** `01c` says "one row per", not what happens on failure. *Oracle:* force the insert to fail; no message in the response.
- **AC-90** *Given* a migrated site, *then* a row with each of the two new `source` values inserts. **Needs a migrate** (release plan).
- **AC-91** *Given* the handover row, *then* its `reason` holds the account's old `user_type` and old role names and **nothing else** (no username, no credential). *Oracle:* equals `"was Website User; roles: Alvoraa Joiner"`-shaped text (**DRAFT** wording).

### US-15 · The credential reaches the response, and nothing else

- **AC-92** *Given* one promotion and one view, *then*: no `Error Log` row and no `Email Queue` row was created by the call; `frappe.local.message_log` and `_server_messages` are empty; no `Version`, `Comment`, `File`, `Notification Log` or `Communication` row, and no field on the submission or the User, contains the starting password or the username-plus-password string; the starting password appears **once** in the response. *Oracle:* substring searches over those tables.
- **AC-93** *Given* a mock on `frappe.enqueue`, *when* the promotion runs, *then* **no** argument it receives, **including the attributes of any Document passed in**, contains the starting password. **Fails first** if the password is set through a User-document save (Frappe keeps it on the document; `user.py:214-216`, `base_document.py:260-266`). *Why:* closes the gap in 0.5. The shape exists today in `make_sign_in` (**not measured**).
- **AC-94** *Given* the two new modules, *then* no `logger(`, `log_error(`, `msgprint(` or `throw(` call takes the message or password variable. *Oracle:* a static test; **put one in on purpose and watch it fail**, then remove it.
- **AC-95** *Given* a default outgoing Email Account **exists** on the test site, *then* a promotion still creates **no** `Email Queue` row. *Why:* Frappe sends a "Security Alert: Your password has been changed" mail when a default outgoing account exists (`user.py:386-399`). *Oracle:* the row count. **Fails first** with the account present.
- **AC-96** *Given* the endpoints, *then* they accept `POST` only and the only argument is in the body. (Covered by AC-83 for the GET.)

### US-16 · The switch is a human act

- **AC-97** *Given* `bench migrate` on a rehearsal copy where the switch is 1, *then* it is still 1 afterwards, and the value read is written in the rehearsal log (OPS-21). *Oracle:* the log line "value before == value after". **Process check**, not a unit test.
- **AC-98** *Given* a tenant about to have the switch turned on, *then* a read-only count of enabled users that already have a non-empty `username`, with ten examples of their shape, and the tenant's values of `allow_consecutive_login_attempts`, `allow_login_after_fail`, `force_user_to_reset_password`, `enable_password_policy` and `minimum_password_score`, are written down **outside the repository** (`/Users/mac/hrlocal-data`), and the switch's value is **read back and recorded** after it is set (SEC-5 cl.2, 3; OPS-10, OPS-20, OPS-23, OPS-27a). *Oracle:* the file exists before the go-ahead. **Process check.** *(Why the count matters: 176 of 181 users on `test_site` already hold a username, so the switch widens the front door for existing staff **the day it is turned on**, not after a backfill.)*

### US-17 · The HR how-to

- **AC-99** *Given* the how-to, *then* it says, in plain words: **(1)** the message holds a live login; if it goes to the wrong number, report it **within the hour** (PRIV-4); **(2)** forgotten passwords are reset by hand because no email reaches these tenants (OPS-11); **(3)** ticking "Force user to reset password" in System Settings quietly turns the lock off for everyone and makes the state line lie (A7, OPS-27); **(4)** do not paste the box into a ticket (OPS-17); **(5)** a message on a shared phone stays there until deleted (`01c` §11 item 5); **(6)** the by-hand undo, **run once on the local bench and read back** (OPS-28); **(7)** the switch-on steps of AC-98; **(8)** if a joiner says "I never signed in" and the line says they did, treat it as a possible takeover, and System Manager sets a new password by hand (OQ-6). *(17 Dec 2026: written at `docs/runbooks/joiner-login-how-to.md`. Points 1 to 5, 7 and 8 are in it, with full navigation for the forgotten password. **Point 6, the by-hand undo, is NOT written or run yet** and the how-to says so.)* *Oracle:* the eight sentences are present; the undo was run (a line in the test report). One **tabletop run** of "HR sent it to the wrong number" before a second tenant (PRIV-4).

### US-18 · Wording and comments

- **AC-100** *Given* the diff, *then* these are rewritten: the `end_the_sign_in` docstring "The account is closed, never promoted" (`joiner_invite.py:681`), the `make_sign_in` text saying the password "comes back once" (`:521-524` and `:631`), the `link_the_employee` docstring "closes the joiner's sign-in" (`joiner_to_employee.py:~159-164`), `_close_the_sign_in` and the `.js` sentences "…and their joiner sign-in is closed" (`linkItNow`) and "their joiner sign-in is closed" (`linkEmployeeRecord`). *Oracle:* a grep for "never promoted" and "is closed" in those files returns only the ones for the four endings that still close.

### Cross-cutting

- **AC-101** *Given* the local bench, *then* one link press with a promotion is timed once and the number written in the test report; it is under the **500 ms** whitelisted-call budget (`nfr-budget.md` line 57) or the report says by how much it is over and why (password hashing is the slow step: estimate). *Oracle:* the number.
- **AC-102** *Given* the endpoints, *then* each takes **one** submission name per call; there is no list, batch or "send all" call. *(Brief persona scenario U3, no bulk button.)* *Oracle:* the signature.

---

## 9A. Counsel's answers: settled items, and the three awaiting Surbhi

### US-19 · Lock the global reset setting (SETTLED)

**What is locked, in plain words.** Today, if anyone ticks "Force user to reset password" in System Settings (changing it from empty or 0 to a number), Frappe stamps today's date onto **every** user who has no date (`system_settings.py:148-152`, `:212-213`, `:233-241`). Our lock then thinks all those people chose their own password, and stops catching them, with nothing visibly broken (`auth.py:121-129`). The fix is to refuse that one change. **No flag field of our own is added** (the reason at `auth.py:118-131` still holds); the setting itself is guarded.

- **AC-103** *Given* System Settings where `force_user_to_reset_password` is empty or 0, *when* anyone, including a System Manager, saves it with a number above 0, *then* the save is **refused** with M-22, `force_user_to_reset_password` is unchanged, and **no** `User.last_password_reset_date` changed. *Oracle:* the setting's value and `count(User where last_password_reset_date is set)` before and after. **Fails first** (AC-64).
- **AC-104** *Given* the setting is already above 0 and is changed to another number or back to 0, *then* the save is **not** refused. *(Frappe stamps only when it goes from empty or 0 to a number; the other moves are harmless.)* *Oracle:* the save succeeds.
- **AC-105** *(release check, not a unit test)* *Given* each live tenant, *then* the value is read, and if it is **already above 0**, Surbhi is told: the stamp has already happened there, the lock does not catch accounts that had no date at that time, and they need the date cleared before they are promoted (OPS-27a). *Oracle:* one line per tenant in the release log. **Not checked on any tenant.**
- **AC-106** *Given* the diff, *then* the promotion leaves `last_password_reset_date` empty (AC-15) and **no** code of ours sets it except Frappe's `update_password`. *Oracle:* a search for writes to that field.
- **Limit, said plainly:** a person with database access, or a patch that writes the table directly, can still go around the lock. The lock stops the **accident**.

### US-7 addition · "Delete this message" line (SETTLED)

- **AC-107** *Given* the message, *then* it holds, **after** the first-time-step pair and **before** the install steps, a pair of lines: English "After you have set your own password, please delete this message." and Hindi **DRAFT** "अपना पासवर्ड बनाने के बाद कृपया यह मैसेज डिलीट कर दें।", Hindi first. *Oracle:* the string is present, before "ANDROID", after "Confirm New Password". **Not in the approved prototype; added on counsel's requirement.** The Hindi is for Surbhi to correct (AC-56). The "template equals the approved template" test (AC-50) is updated in the same commit.

### US-20 · "Sent to wrong number" (SETTLED; drawn in prototype v2, approved)

**Counsel's position (reproduced as the requirement, not argued):** a message that went to the wrong number is a reportable breach **as soon as it is discovered**, with **no evidence of use needed**. The employer must tell the worker and the Data Protection Board. **This slice builds the button and the record. It does not design the notification letters.**

**Prototype parity:** this was not in v1. **Prototype v2 draws it and Surbhi approved it as drawn on 16 Dec 2026.** Build it as drawn. The words in M-23 to M-26b and M-30 to M-33 are copied from v2; counsel has **not** yet confirmed two sentences in them (V2-5, a release gate, section 16).

**A fact that shapes it:** the new password must be **unique to that person**, because a new shared value for one worker makes no sense. So this button **already needs a per-person generated password**, whatever Surbhi decides on D-B. `_new_credential()` (`joiner_invite.py`, three words and two digits from `secrets`) already makes one; **recommendation: reuse it**, and run the site's password rule over it as AC-34 does.

- **AC-108** *(doors, and the confirm)* *Given* the button, *then* it meets **every** condition of AC-81 to AC-86 (submission name only, POST, HR Manager / HR User / System Manager, row read through `_the_submission`, company User Permissions apply, one refusal sentence for "not found" and "not yours", 30 calls an hour, `Cache-Control: no-store`). **Plus** the confirm of AC-129.
- **AC-109** *(effects)* *Given* a promoted account A, *when* HR confirms, *then*, over real HTTP: **(a)** the **old** password is refused at once; **(b)** the **new** password signs in, and the lock sends the person to the password page (AC-65 steps 2 to 4); **(c)** every live session of A is gone; **(d)** `last_password_reset_date` is empty and both caches are cleared (AC-13), so the lock is **armed again even if someone had already chosen a password**; **(e)** `username`, `user_type`, roles and `Employee.user_id` are unchanged. *Oracle:* the statuses and the database values.
- **AC-110** *(the check, read BEFORE anything is cancelled; four variants)* *Given* four fixtures: **(1)** A never signed in; **(2)** A signed in at a time and has no own password; **(3)** a password was chosen on a date; **(4)** the sign-in evidence **cannot be read** (force the read to raise), *then* the findings are, respectively, M-24 (no sign-in found), M-25a (sign-in recorded at {time}, "we cannot tell whether it was {First name}"), M-25b (password chosen on {date}, may have locked the worker out), M-26 ("we could not tell… treat it as if someone did, and report it"). *Oracle:* the finding text per fixture. **A test fails if the words "no sign-in" or "nobody signed in" appear in variant (4).** The evidence is `last_login`, `last_password_reset_date` and Frappe's `Activity Log` rows for that user since the handover time. **[UNVERIFIED — engineer to confirm]** the Activity Log field names and that a login writes one on these tenants; if it cannot answer, variant (4) applies.
- **AC-111** *(the record)* *Given* one press, *then* exactly one `Alvoraa Photo Access Log` row is written with `source` = "Joiner login sent to wrong number", `viewed_by`, `viewed_at`, `reference_name` = the submission, `company`, and `reason` = the findings of AC-110 (state before, number and times of sign-ins, the time the old password was cancelled). **No credential in any field.** HR Manager and System Manager can read it; an HR Manager of another company cannot (the existing hook). *Oracle:* the row and a substring search.
- **AC-112** *(what HR sees, in this order, top to bottom)* *Given* success, *then* the result box shows: **(1)** what was found (AC-110, M-24 to M-26b); **(2)** "What your company needs to do now" (M-30); **(3)** the one-line record notice (M-31); **(4)** the short note (M-32); **(5)** the new message with **Close** and **Copy message** (same behaviour as AC-52). The new password appears **once**, in this response only (AC-92). *Oracle:* DOM order; one occurrence of the password.
- **AC-113** *(a failed press leaves everything unchanged, and says so)* *Given* any step of the cancel or the new password raises, *then* **nothing** changed (the old password still works; the date, sessions and caches are as before), the findings read first are not lost, **and no audit row is written**. HR sees M-33 in a box titled "Nothing was changed" with **Close** and **Try again**, whose words include **"Do not wait for the button"** and tell HR to write down the time they found out and tell the company's data protection contact. *Oracle:* the old password still signs in; row count unchanged; the text. *(Counsel's clock starts when HR discovers the mistake, not when the button works.)*
- **AC-114** *(widened by v2, approved)* *Given* the joiner form, *then* **Sent to wrong number** shows, as a quiet right-aligned second row at the bottom of the state box with the words "Did the message go to the wrong number?", in **grey, amber (signed in), green, and the expired line**. It is **hidden** where nothing was sent: the not-ready line (S5), "No login was made" (S6) and any row that is not promoted. *Why the expired line too:* the message already left with the worker's name, login and link; counsel says the breach is the sending, not the password. *Oracle:* button presence over the six states and the not-promoted row.
- **AC-115** *(fails first)* **Break it once on purpose:** skip the clear of the date; AC-109(d) fails. Skip the session clear; AC-109(c) fails.
- **AC-116** *(withdrawn)* The shared-value mode no longer exists in the approved design (every password is unique, D-B). Kept as a number so references do not move.

- **AC-129** *(the confirm is built into the page; added by v2)* *Given* HR presses **Sent to wrong number**, *then* a box titled "Sent to the wrong number?" opens **inside the page** (no browser `confirm()`), opening "It happens. Telling us straight away is the right thing to do.", with **four bullets** (M-23): the old password stops and everyone signed in is signed out; a new password is made; we check whether anyone signed in; a record is saved for the company's breach report, holding the time, HR's name and what was found and **never a password**. Then "You cannot undo this. {First name}'s username stays the same. Not sure it went to the wrong number? Press **Go back**. Nothing changes." Buttons right-aligned: **Go back**, **Stop the old password**. **Focus lands on Go back**; a stray Enter changes nothing. **No typed word, tick box or countdown.** *Oracle:* the DOM text; `document.activeElement` is Go back; no `window.confirm` call; **Enter with focus on Go back makes no server call** (fails first).
- **AC-130** *(the misuse guard; approved v2 design)* *Given* the **Issue a new password** box, *then* it says both: M-17 ("A new password is made each time you press the button. The earlier one stops working. If you already sent a message, send this one instead.") **and** M-17b ("Did the first message go to the wrong number? Close this box and press **Sent to wrong number** on the form. That keeps the record your company needs."). *Why:* the routine button changes the password and writes no breach record, so it must not be usable to bury a reportable mistake. The routine button keeps **no confirm step** (approved in v1). *Oracle:* both sentences present in the box, for every state that shows the button.
- **AC-131** *(no permanent mark)* *Given* a wrong-number press succeeded, *then* the joiner form carries **no** permanent "sent to wrong number" line, flag or badge; it shows the ordinary grey line again (AC-62). The record exists only as the audit row (AC-111). *Oracle:* the form's rendered lines after the press; no new field. *(Approved; V2-4 default.)*
- **AC-132** *(the message order, v2)* *Given* a built message, *then* the parts occur in this order: heading and greeting; username, password, address; "Type them exactly as shown above."; the first-time pair with the three labels; the **delete-this-message pair** (AC-107); the install heading; the **"Do this AFTER you have signed in" pair** (AC-46); Android steps; iPhone steps; the HR contact pair. *Oracle:* index comparison of the parts. *(The v2 sample is 1,660 characters, the credentials ending at character 199: a measurement of the sample, not the test.)*
- **AC-133** *(no usable password anywhere in documents or prototypes)* *Given* every file in `docs/slices/182-joiner-to-employee-handover/` and every prototype, *then* any password in an example is an obvious fake placeholder (v2 uses `SAMPLE-PASSWORD-NOT-REAL`), and the repository check of AC-36 passes after the three files named in 0.3 are scrubbed. *Oracle:* the CI check; a search for the old value returns 0. *(The repository is public.)*
- **AC-134** *(findings first, never false comfort)* *Given* the result box of AC-112, *then* the "no sign-in found" sentence (M-24) is the **only** place in the product that says no sign-in was found, and it is produced only when the evidence was read successfully. *Oracle:* a static search that M-24 is referenced from one branch only, plus AC-110 variant (4).
### D-B · A unique random starting password per worker (DRAWN IN V2, treated as accepted: R8)

- **What it reverses:** her requirement 2 of 16 Dec ("the password set by the system to a fixed value").
- **What gets simpler:** there is **no shared value** to keep out of a public repository, so **no per-tenant settings key, no D-A, and no exposure through browser page data, the Organisation Settings page or Version rows** (0.2). US-5 and AC-32, AC-33, AC-37 are withdrawn. The password format reuses `_new_credential()`, which is **already in the code**.
- **What it costs:** the message can no longer be rebuilt from a stored value, so **Issue a new password becomes "issue a fresh password and show it"** (each press makes a new one and the earlier one stops working). The docstring "comes back once" (`joiner_invite.py:521-524`) becomes **true again**.
- **Six digits in the username stay**, per counsel: the reason for them got smaller, not wrong.
- **Risk if she says no:** counsel's answer 1 stands: "anyone who learns that one password could break into any pending worker's account". Live tenants should **not** be switched on in that shape without her written acceptance of that risk.
- **AC-117** *Given* two promotions, *then* the two starting passwords **differ**, both come from `secrets`, both pass the site's rule (AC-34), and **no** per-tenant setting is read. *Oracle:* inequality; static import check; the setting is not consulted.
- **AC-118** *Given* **Issue a new password** is pressed twice on one unused account, *then* the second press makes a **new** password, the **first stops working**, and each press writes one "Joiner login message shown" row. *Oracle:* sign-in with the first password is refused after the second press.
- **AC-119** *Given* D-B, *then* the starting password appears in **no** setting, default, Version row or browser page data, because none exists (AC-37 holds trivially) and `scripts/check_no_demo_passwords.py` still passes (AC-36).
- **AC-120** *Given* D-B, *then* AC-57's "the same string as the first" no longer applies and is replaced by AC-118; AC-58 (refused after own password) and AC-93 (nothing in a queue job) still apply unchanged.

### D-C · Unused starting passwords expire after 7 days (DRAWN IN V2, treated as accepted: R8)

- **What it reverses:** her decision of 16 Dec, "leave it working". **The v2 prototype draws the expiry and she approved it as drawn, so it is built (R8); AC-49 (no expiry words) is withdrawn.** The earlier "no expiry" decision no longer applies.
- **Meaning:** "unused" = the person has **not replaced** the starting password within **7 days** of the handover (`last_password_reset_date` still empty). [ASSUMPTION] Someone stuck on the password page for 7 days counts as unused too. Counsel's words are "unused starting passwords"; this is the safer reading.
- **The 7 days:** [ASSUMPTION] read from the existing `alvoraa_joiner_link_days` (default 7, `joiner_invite.py:~586`). That key is documented as the joining sign-in's life, so reusing it is a convenience, not a fit. Alternative: a fixed 7. OQ-14.
- **What expiry does:** a daily job destroys the **password** (`delete_all_passwords_for`, the same call `end_the_sign_in` uses), so sign-in is refused. The **account, the username, the Employee link and the type stay**. The password is never written to a log.
- **AC-121** *Given* a promoted account whose handover is older than 7 days and `last_password_reset_date` is empty, *when* the daily job runs, *then* signing in with the starting password is **refused**; the account is still enabled, still "Employee Self Service", `Employee.user_id` unchanged. *Given* an account with a date, or younger than 7 days, *then* it is **not touched**. *Oracle:* sign-in results; the job is safe to run twice.
- **AC-122** *Given* an expired account, *then* the joiner form shows a **fourth** line, **amber** (not grey: the worker cannot get in and HR must act): "**The starting password expired on {date}.** {First name} did not choose their own password within {n} days. Issue a new one." with **Issue a new password** right-aligned on the line, and the quiet **Sent to wrong number** row below. *{date}* = the handover day plus {n}; *{n}* = 7 (OQ-14). *Oracle:* the text, the colour class and the buttons for an expired fixture. Her original three lines are **unchanged**.
- **AC-123** *Given* **Issue a new password** is pressed on an expired account, *then* the **same server function** as AC-109 makes the new password (sessions cleared, date cleared, caches cleared), **without** a breach record, writes one audit row with `source` "Joiner login message shown", and the state line reads grey again. *Oracle:* as AC-109 (a) to (e); no "wrong number" row.
- **AC-124** *Given* the job, *then* it runs on the **daily** scheduler, one pass per tenant, touches only rows it can name by submission, writes **no** credential to any log, and reports a count of accounts expired. *Oracle:* a run on fixtures; the log line holds only counts.
- **AC-125** *Given* the how-to, *then* it says an expired password is reissued with the button, and that the message does not tell the worker the 7 days (counsel did not ask for that line; **OQ-14b**).

### ⚠ D-D · The first-login lock refuses when it breaks, for people still on a starting password only (RECOMMENDATION; Surbhi to accept)

- **Today:** `lock_until_password_chosen` fails **open** on any error, on purpose, so a broken check cannot lock a whole workforce out (`auth.py:366-430`, docstring at `:371-376`, `:421-430`).
- **Counsel wants:** fail **closed**.
- **Recommendation, the narrow version:** follow the shape `lock_to_the_joining_page` already has (`auth.py:~620-660`): the first stage that **works out who is asking** still fails **open**. Once the code **knows** the person has an Employee row and **no** `last_password_reset_date`, any failure from there on **refuses** (redirect or "Choose your own password before using the app"). So a broken check can only ever block people still on a starting password, never the existing workforce.
- **What stays open, said plainly:** if the error happens **before** the code can tell who the person is (for example the database read of the date fails), it still lets them through. That cannot be closed without locking everyone out. If the database is unreachable the whole site is down anyway.
- **Her risk to accept:** a bug in the refusal stage would block **new joiners** from the portal until fixed. HR can see it in the amber state line.
- **AC-126** *Given* a promoted account on the starting password and a forced exception in the refusal stage, *then* the request is **refused** (302 to `/update-password`, or 403 for `/api/`). **Fails first.**
- **AC-127** *Given* an ordinary employee (has a date) and a forced exception in the fact-finding stage, *then* the request **passes** (the existing `test_it_fails_open` stays green).
- **AC-128** *Given* D-D, *then* AC-70's sentence changes to: "the portal is unusable until they choose a password, unless the check cannot tell who is asking". Until she accepts, **AC-70 as written stands.**

### Effect of counsel's items on earlier ACs

| Earlier AC | Under settled items | If D-B accepted | If D-C accepted | If D-D accepted |
|---|---|---|---|---|
| AC-32 to AC-37 | stand | AC-32, 33, 37 withdrawn; 34, 35, 36 apply to the generated password | no change | no change |
| AC-49 (no expiry words) | stands | no change | **withdrawn** | no change |
| AC-57 (same string again) | stands | replaced by AC-118 | no change | no change |
| AC-64 | replaced by AC-103 | no change | no change | no change |
| AC-70 | stands | no change | no change | replaced by AC-128 |
| AC-99 (3) force-tick warning | still said, but the tick is now refused; the sentence becomes "it is locked; if it is ever unlocked…" | no change | no change | no change |

---

## 10. Notifications and messages

**No email, SMS or push is sent by this slice.** Email cannot be delivered on these tenants (DevOps OPS-11). AC-95 proves no `Email Queue` row appears. The only outgoing text is the WhatsApp message HR pastes by hand.

All strings are translatable (`__()` / `_()`). **[prototype]** = copied from `prototype-v1.html`. **DRAFT** = written by me for Surbhi to correct.

| ID | Where | Words | Source |
|---|---|---|---|
| M-1 | Result box title; counts line | "{Name} is now an employee". "{n} details are now on {Name} ({id}). Their joiner sign-in is now their employee login." Photograph line and documents line as today. | [prototype] |
| M-2 | Switch off | "The login is not ready. Signing in with a username is switched off for {company}, so the username would not work. Ask a System Manager to switch it on. Then press Issue a new password on the joining form." Counts line: "Their joiner sign-in is kept, not yet an employee login." | [prototype] |
| M-3 | No sign-in or account gone | "No login was made. {First name} never signed in to the joining form, so there is no login to hand over. The employee record is saved. A login for them has to be made another way." | [prototype] |
| M-4 | Starting password not set (shared mode only) | "The login is not ready. The starting password for new employees has not been set for {company}. {who sets it}. The employee record is saved and linked. Then press Issue a new password on the joining form." *{who sets it}* depends on ⚠ D-A. | DRAFT |
| M-5 | Starting password fails the site rule (shared mode only) | "The login is not ready. The starting password set for {company} does not pass this site's password rule. {who sets it} to choose a stronger one. The employee record is saved and linked. Then press Issue a new password on the joining form." | DRAFT |
| M-6 | Employee has another login | "No login was made. {Employee id} already has a login of its own, so the joining sign-in was not turned into one. The employee record is saved and linked." | DRAFT |
| M-7 | Username not stored | "The login is not ready. A username could not be made for {First name} after five tries. The employee record is saved and linked. Press Issue a new password on the joining form to try again." | DRAFT |
| M-8 | Stale **Issue a new password** | "{First name} has already chosen their own password. The starting password no longer works, so there is no message to copy." and "Reload this form to see their state." Title "Nothing to show". | [prototype] |
| M-9 | Erased row | "The details on this record were erased, so there is no message to show." | DRAFT |
| M-10 | The lock, for an API call | "Choose your own password before using the app." | existing, `auth.py` |
| M-11 | State line | Three lines of AC-62 (plus the fourth of AC-122 if D-C). | [prototype] |
| M-12 | Joiner form, no login was made (S6, no button) | "No login was made for this person. There is nothing to show here." | [prototype v1] |
| M-13 | Confirm step | "Their joiner sign-in becomes their employee login, with a new username and a starting password. This cannot be undone. Check the name is the right one." | [prototype] |
| M-14 | Help under Date of Joining | "Today's date. Change it to their real first working day. A date in the past marks them absent for every day since." | [prototype] |
| M-15a / b | Copy | a: button "Copied" for 4 s, status "Copied. Now open WhatsApp and paste it." b: "Copying did not work here. The message is selected: press Ctrl+C, or on a phone hold and choose Copy." | [prototype] |
| M-16 | Box heading | "Send this to {First name} on WhatsApp" / "Hindi and English in one message. Copy it, open WhatsApp, paste." | [prototype] |
| M-17 | Issue a new password box | "A new password is made each time you press the button. **The earlier one stops working.** If you already sent a message, send this one instead." | [prototype v2] |
| M-17b | Same box, the guard (AC-130) | "Did the first message go to the wrong number? Close this box and press **Sent to wrong number** on the form. That keeps the record your company needs." | [prototype v2] |
| M-18 | Not HR | "Only HR can do this." | DRAFT |
| M-19 | Not found or not yours | "You cannot open this login message." | DRAFT |
| M-20 | Rate limit | Frappe's own text | existing |
| M-21 | Not a promoted account | "There is no login message for this person." | DRAFT |
| M-22 | Reset setting locked | "This setting cannot be switched on from here. Switching it on would make the first-sign-in password check stop working for new joiners, with no warning. Ask your Alvora administrator." | DRAFT |
| M-23 | Wrong-number confirm | Title "Sent to the wrong number?". "It happens. Telling us straight away is the right thing to do. Pressing the button below does four things at once:" then the four bullets of AC-129; "You cannot undo this. {First name}'s username stays the same. Not sure it went to the wrong number? Press Go back. Nothing changes." Buttons **Go back**, **Stop the old password**. | [prototype v2] |
| M-24 | Finding 1, no sign-in found | "**The old password is cancelled.** We found no sign-in with it before you pressed this." | [prototype v2] |
| M-25a | Finding 2, a sign-in | "**The old password is cancelled.** A sign-in was recorded on {date}, {time}, before you pressed this. We cannot tell whether it was {First name}. Your company needs to report this." | [prototype v2] |
| M-25b | Finding 3, a password was chosen | "**The old password is cancelled.** A password was chosen on {date} before you pressed this. We cannot tell whether it was {First name}. If it was not, {First name} could not sign in. The new password below fixes that." | [prototype v2] |
| M-26 | Finding 4, could not be read | "**The old password is cancelled.** We could not tell whether anyone signed in. Treat it as if someone did, and report it." | [prototype v2] |
| M-27 | Not-ready line on the joiner form (with the button) | "**The login is not ready.** Signing in with a username is switched off for {company}. Ask a System Manager to switch it on, then press **Issue a new password**." Amber. | [prototype v2] |
| M-28 | Press while the cause remains | "**Signing in with a username is still switched off for {company}.** Ask a System Manager to switch it on, then press **Issue a new password** again. Nothing was changed." | [prototype v2] |
| M-29 | Expired line | AC-122 | [prototype v2] |
| M-30 | After the press: what the company does | Title "What your company needs to do now". 1 "**Tell {First name}.** Their name, username, app link and password went to another number." 2 "**Tell the Data Protection Board.** Your company makes this report, not Alvora." 3 "**Write down when you found out.** The report counts from then, not from when you pressed the button." Then "This screen does not send those notices. Ask your data protection contact how to send them." **Items 2 and 3 await counsel (V2-5).** | [prototype v2] |
| M-31 | The record notice | "**Record saved:** “Joiner login sent to wrong number”, {date, time}, by {HR name}. It holds what we found and no password." | [prototype v2] |
| M-32 | The short note | "Check the number on {First name}'s employee record before you send. **Closed this box too soon?** Press **Issue a new password** on the form and send that one." | [prototype v2] |
| M-33 | Failed press | Title "Nothing was changed". "**The old password still works.** Something went wrong and no change was made. Press **Sent to wrong number** again." "**Do not wait for the button.** If it fails again, write down the time you found out and tell your company's data protection contact now. The report starts from when you found out, not from when the button works." Buttons **Close**, **Try again**. | [prototype v2] |

**What must never appear in a message to HR or in anything but the one response:** the starting password, except in the message itself; the joiner's mobile, personal email, address, documents, employee id, branch (AC-44); a leave or pay detail.

## 11. Edge cases that can happen here

| Case | What the spec says |
|---|---|
| HR **back-dates** the joining date | HR's own act. The blue banner says what happens, for a date before the real start in either direction (17 Dec 2026). No AC beyond AC-6. |
| "Today" near midnight, HR in another time zone | The date is the **site's** today (`frappe.utils.today()`); HR can change it. DST: not applicable (a date, not a time). |
| **Re-hire**: the person was an employee before and the Employee has a `user_id` | AC-16: no overwrite; M-6. |
| **Two people with the same name** | Same stem, different digits; a clash is read back and redrawn (AC-27). The prefill refuses to guess between two Employees of one name (AC-7). |
| A joiner **already changed** a stage-one password | Date and `last_login` cleared at promotion (AC-15). |
| A joiner is **signed in** while HR links | Sessions ended (AC-14). |
| HR **closes the box** or the **network drops** after the server finished | The login exists. **Issue a new password** recovers it (AC-57); the state line says "Login not used yet". |
| Two HR users press at once | Row lock; the second is refused by name (AC-17). |
| Employee later saved as **Left**, or edited | AC-20, AC-19. |
| **Multi-company**, HR narrowed to one company | AC-82. Where no Company User Permission is set, an HR login reads every row: inherited gap R4, named in section 14. |
| Employee with **no manager** | Not relevant: nothing here reads a manager. |
| **Cancelled or amended** documents | Not relevant: Employee is not submittable. A cancelled **invite** still closes (AC-21). |
| **Bulk import** of Employees | They never go through this button; no joiner account is touched. |
| Joiner with only a **Devanagari** name | AC-25. |
| Pre-onboarding switched **off** later | `require_form_on()` (AC-86) makes **Issue a new password** refuse. Accepted: a tenant that switches the form off has stopped using it. |
| Sign-in by **mobile number** after promotion | AC-18. |
| A **past** hired row from before this slice | Untouched; **Issue a new password** refuses (AC-61). |

## 12. Non-functional requirements for this slice

| Item | Number or rule |
|---|---|
| Volume | One press per hire. DTC held 5 submissions on 7 Dec 2026 (project notes, not re-counted). Tens a month at most. No list view is added. |
| Response time | Link press with promotion: **≤ 500 ms** p95 whitelisted call (`nfr-budget.md` line 57). Password hashing is the slow step (estimate). AC-101 times it once. |
| Worst-case query | A handful of single-row reads and writes; the username check is one equality on an indexed unique column. Nothing scans `tabUser`. Five draws at most. |
| Background work | **None** in the settled scope: the message is built inside the request and nothing is enqueued by us (AC-93). Under D-C only: one **daily** scheduler job. |
| Page weight | The message is about 2 KB of text. No new Hindi font, no new asset (OPS-14; AC: nothing in the diff adds `@font-face` or a font file). The joiner's **first** sign-in is about 860 KB and about 4 s on 3G because of the existing portal. **Named exception to the 2.5 s budget, owner the product manager, accepted by Surbhi** (OPS-15). Not fixed here. |
| Retention | The promoted `User` and `Employee` follow the employment record. The audit rows are kept **indefinitely** (Surbhi, 19 Nov 2026, against counsel's 18 Sep position: `joiner_invite.py:881-886`). The message is stored **nowhere**. |
| Personal or sensitive data | `User.username` (weakly identifying), the starting password (a live credential until changed), the message (credential plus a first name). Protection: AC-37, AC-44, AC-92 to AC-96. |
| Rate limit | 30 an hour per signed-in user, on every endpoint of this slice. |
| Migration needed | **Yes**: two or three new `source` Select options (AC-90). |

## 13. Data migration and backfill

**Nothing is backfilled and nothing is recomputed.** Specifically:
- **Existing hired rows** ("Made an employee" before this slice) keep their **closed** accounts. They are not promoted and **Issue a new password** refuses them (AC-61).
- **Existing users' usernames** are **not** touched. That is slice 183 (ALV-712), out of scope by Surbhi's decision.
- **System Settings** is **not** written (AC-41, AC-97). Turning on `allow_login_using_user_name` is a per-tenant human act (AC-98).
- **Needs** a `bench migrate` for the Select options. **Needs** the Employee Self Service user type to exist on each tenant: **verified on `test_site` only**; read it on every live tenant before the release (OQ-12).
- **Needs** (shared mode only) the starting password set on each tenant before the first press. Without it the button refuses in words (AC-32).
- **Rollback:** reverting the code does **not** undo a promotion. A promoted account stays promoted. The undo for one person is the by-hand runbook (AC-99, OPS-28); a database restore for one person is **not** advised because it rolls back everyone's attendance and leave.

## 14. Localisation, accessibility, audit and the frontline worker

**Localisation.** Every HR-screen string is translatable. The message is **always both languages**, Hindi first, whatever the reader's language setting (all 585 users are set to English; ALV-462 is open). Dates use the user's own format on screen. The message contains no date. Devanagari renders from the phone's own font; **no font is shipped**. A very old Android with no Hindi font is **not checked**.

**Accessibility.** The message box has a label. The status line is `role="status"`. The refusal alert is `role="alert"`. Focus lands on **Copy message**; Escape closes. Targets are 44 px on a phone, 24 px on a laptop. Text in the box is 16 px (no zoom on iPhone). Colour is never the only signal: the words carry the state. **Not checked:** how Desk's modal traps focus.

**The frontline worker on a phone.** They see the WhatsApp message: values on their own lines, login first. Then Frappe's English password page. Then the portal. The installed shortcut comes after sign-in (AC-46). **The English password page is the weakest point and is OQ-5.**

**Audit.** Each handover, each viewing of the message, and each wrong-number press is **one row** in `Alvoraa Photo Access Log`: who, when, which submission, which company, and (handover and wrong-number only) the old type and roles or the findings, never a credential. A year later it answers "who gave this person their login, and when?" The `frappe.logger` lines are developer traces and **are not an audit trail** (they are discarded at ERROR level: `frappe/utils/logger.py:12`).

---

## 15. Compliance-impact sub-analysis

**I am not a lawyer. Where counsel has spoken, I carry her words as the requirement, not as my reading.**

### 15.1 Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| `User.username` (name plus six digits) | internal, weakly identifying | Signing in on a phone | Employment (the employer's); not recorded by us | **Yes, one value.** Impossible without it: the outcome is a readable login. Frappe already writes a first-name username on every user, so the person's name was already there (`01c` §0.3). |
| The starting password | **sensitive**: a live credential until changed | Getting the person in once | Same | Yes, a value; shared (default) or per person (D-B) |
| The message | sensitive | One paste into WhatsApp | Same | Built, never stored |
| `last_login`, `last_password_reset_date` | internal | The lock and the state line | Same | No; existing fields given new use. HR now sees a **day**, not a time |
| Audit rows | internal | Evidence of who handed out a credential | Same | Rows of an existing kind |
| Breach findings in `reason` (sign-in times) | internal | The client's breach report | Counsel | Yes, only when the wrong-number button is pressed |

### 15.2 Obligations engaged (from `01c` §4; I did not re-verify them)

| Obligation | What this slice must do | Feature |
|---|---|---|
| DPDP Act s.8(5), reasonable security safeguards | Counsel says a shared password with no expiry and a lock that fails open is **not** safe enough | D-B, D-C, D-D (awaiting), US-19 (settled) |
| DPDP breach: tell the person and the Board as soon as discovered | Counsel: a message to a wrong number is a breach **at once**, no evidence of use needed | US-20 (the button and the record). **Letters not designed here.** |
| CERT-In, 6 hours from awareness of unauthorised access | Counsel's answer is about DPDP; whether a wrong-number message also starts the CERT-In clock is **not answered** | OQ-8 |
| Data minimisation | Four values and a name in the message | AC-44 |

`compliance-feature-map.md` was **not** read for an existing feature that discharges these. **Not checked.** Owner: the security engineer.

### 15.3 Visibility delta

HR (HR Manager, HR User, System Manager) can now see one username and, in shared mode, the starting password, for **one row they can read**, while the person has no password of their own. They could not before. They also see a **day** of the person's first sign-in on the state line. **Who must NOT:** line managers, plain employees, joiners, the promoted person, Guest, and HR of another company where a Company User Permission is set. Where **no** Company User Permission is set, HR of any company can read the row (inherited R4). `User.username` appears in Frappe's own user list for those with `read` on User (System Manager only). No new report, list column or export carries it (AC in 14: PRIV-1).

### 15.4 Decision automation

**None.** The system makes a login; it decides nothing about a person. A human, HR, presses every button. The scheduled expiry under D-C stops a **password**, not a person's rights, and HR can issue a fresh one.

### 15.5 Retention and deletion

Nothing new is kept for a new period. The promoted login follows the employment record; the audit rows stay indefinitely under Surbhi's 19 Nov decision. **An erasure of the joiner row must not delete the employee's login** (US-12): without that fix this slice would silently destroy employment records. A legal hold on a row stops the clock job but **not** HR's Purge (`force=True`); neither may delete the promoted login.

### 15.6 ⚠ Open compliance questions

| Question | Who decides | Blocks |
|---|---|---|
| Does a wrong-number message also start the **CERT-In 6-hour clock**? | Counsel | The wording of M-23 and the how-to |
| Who notifies the worker and the Board, and in what words? | The client (employer) and counsel; **not designed here** | Nothing in the build; the record is the input |
| Counsel's answers are oral or short; written confirmation? | Surbhi | Live switch-on |
| Whether HR User, not only HR Manager, may hand over a credential (`01c` D3) | Surbhi | DEFAULT: both |
| Audit rows kept indefinitely against counsel's earlier view (`01c` Q3) | Surbhi / counsel | Nothing; known |

### 15.7 AI

**None.** No AI feature, no prohibited capability. No rating, emotion, voice, face or behavioural inference. The state line shows a fixed day, not a "last seen" time, so it does not become activity monitoring (AC-62).

---

## 16. Open questions and decisions

**Blocks the first day of work: nothing.** D-A is moot under D-B and OQ-1 is closed. **Blocks the release, not the build:** V2-5 (counsel question 3 not yet sent) and V2-6 (Surbhi reads the Hindi). OQ-5 stays an open follow-up. One-line confirmation of D-B and D-C is still wanted (R8).

| # | Question | Owner | What it blocks | DEFAULT / recommendation |
|---|---|---|---|---|
| **⚠ D-A** | Where does a **shared** starting password live? | Surbhi | Nothing, if D-B is accepted (R8) | **Moot under D-B**: no shared value, no settings key. Kept only for the record: a global default leaks to every signed-in browser (0.2). |
| **D-B** | A unique random password per worker. Drawn in v2. | Surbhi (one-line confirmation, R8) | Nothing in the build | **Treated as accepted.** ACs 117-120. |
| **D-C** | Unused passwords expire after 7 days. Drawn in v2. | Surbhi (one-line confirmation, R8) | Nothing in the build | **Treated as accepted.** ACs 121-125. AC-49 withdrawn. |
| **⚠ D-D** | Fail closed for people still on a starting password only. | **Surbhi to accept** | US-23 | **Recommended.** |
| **OQ-1** | CLOSED by v2: the button is built on the not-ready line. | — | — | AC-40 |
| **OQ-2** | Link while the username switch is off: the link still happens, nothing is changed, HR is told (**DEFAULT** carried). | Surbhi | AC-38 | DEFAULT |
| **OQ-3 / V2-6** | The Hindi is a draft until Surbhi reads it: the message and the two new v2 lines. | Surbhi | **The RELEASE, not the build** (AC-56) | Her reading |
| **OQ-4** | The rule for which Employee is prefilled. | Surbhi / engineer | AC-7 | DEFAULT in AC-7. A suggestion only; the name read-back stays. |
| **OQ-5** | **Frappe's change-password page is in English with Frappe's logo and is the first screen every joiner sees.** Fix in this slice, or a follow-up? | **Surbhi** | Nothing in the build | **DEFAULT: a named FOLLOW-UP slice, not designed here.** The message names the three labels (AC-47). If the first week shows joiners failing here, it moves up. |
| **OQ-6** | After a takeover or a wrong number in state S4 the person is locked out. The wrong-number button covers it (AC-109 d). A **lost** own password: HR cannot reset it (no `write` on User); a System Manager does it by hand. | Surbhi | Nothing | Said in the how-to |
| **OQ-7** | HR User may hand over a credential, or HR Manager only? | Surbhi | AC-81 | DEFAULT: both |
| **OQ-8 / V2-5** | Counsel question 3, **queued, not sent**: confirm "your company makes this report, not Alvora" and "the report counts from when you found out" (M-30), and whether the CERT-In six-hour clock needs a line. | Counsel, via Surbhi | **The RELEASE, not the build.** If counsel corrects the words, the wording changes, not the design. | The sentences as drawn |
| **OQ-9** | Username stem for multi-word, accented and non-Latin names (AC-24, AC-25). | Surbhi | AC-24, AC-25 | DEFAULT in the ACs |
| **OQ-10** | Does the Employee Self Service type work for every portal call? **Never run on this bench.** If the portal needs the `Employee` role, which Frappe removes from this type on every save, stop. | Engineer (one sign-in and the AC-76 list) | The whole slice (kill criterion 2) | Cheapest check first |
| **OQ-11** | Does `/hrms-employee` reach the sign-in page for a signed-out phone? | Engineer | AC-54 | — |
| **OQ-12** | Does the user type exist, and what are the password rule, lockout and `force_user_to_reset_password` values, on each live tenant? | DevOps, read-only | Each tenant's switch-on | One line per tenant |
| **OQ-13** | Per-tenant go-ahead to turn on `allow_login_using_user_name`, with the count first. | Surbhi | Each tenant | AC-98 |
| **OQ-14** | Under D-C: the 7 days from `alvoraa_joiner_link_days` or fixed; tell the worker the 7 days? | Surbhi | AC-121, AC-125 | Fixed 7; no line to the worker |
| **OQ-15** | The three Activity Log facts for AC-110. | Engineer | AC-110 | "not recorded" never says "nobody" |
| **OQ-16** | CLOSED by v2: the wrong-number button is drawn and approved. | — | — | AC-129 to AC-134 |
| **OQ-17 (withdrawn if D-B)** | Under shared mode, accept that the same value opens every pending login until D-B or the lock settles it. Counsel says this is **not safe enough**. | **Surbhi** | Any live switch-on | See 0.5a |

## 17. Assumptions

`[ASSUMPTION]` Promotion happens when HR presses **Link**, not on Employee Save. · The HR name in the last line is the signed-in HR user (AC-51). · Stem rules in AC-24 and AC-25. · The amber document alert stays above the message box (AC-53). · "HR's form" is the joiner form (AC-63). · Case-insensitive username match holds on live tenants (verified on `test_site` only). · "Unused" under D-C includes "stuck on the password page" (D-C). · `alvoraa_joiner_link_days` is the 7 days (D-C). · The audit write must succeed or the action is refused (AC-89). · `last_login` is cleared at promotion (section 6).

---

## 18. Traceability

"AC" cells name tests that **will exist**. None exists yet; every row is a claim about this spec, not about the code. **A row with no AC is a gap and appears in section 19.**

### 18.1 Brief and requirements

| Source | Line | Story | AC | Status |
|---|---|---|---|---|
| Ask | 1: joining date today | US-1 | AC-1 to AC-6 | covered |
| Ask | 2: Employee Self Service type, permissions | US-3 | AC-10, AC-11, AC-19, AC-76 | covered (OQ-10 open) |
| Ask | 2: starting password set by the system | US-5 / US-21 | AC-32 to AC-37 / AC-117 | covered; **D-B awaiting** |
| Ask | 3: login id name plus numbers; Req 5 username, no rename | US-4 | AC-23 to AC-31 | covered |
| Ask | 4: message with login, address, install steps, Hindi and English | US-7 | AC-43 to AC-56, AC-107 | covered |
| Req 6 | usernames on every live site | — | — | **out of scope: slice 182** (user's decision) |
| Req 7 | iPhone too | US-7 | AC-45 | covered |
| Decision | Forced change blocks until changed | US-10 | AC-65 to AC-73 | covered |
| Decision | HR sends by WhatsApp, copy button | US-7 | AC-52, AC-53 | covered |
| Decision | Unused logins do not expire | US-7 | AC-49 | covered; **D-C awaiting** (reverses it) |
| Decision | Six random digits | US-4 | AC-23 | covered |
| Decision | Username in `User.username`, email not renamed | US-4 | AC-10, AC-23 | covered |
| Decision | Starting password never in code | US-5 | AC-36, AC-37 | covered; **moot if D-B** |
| Decision | Three state lines stay | US-9 | AC-62 | covered |
| Decision | "do this after you have signed in" | US-7 | AC-46 | covered |
| Decision | Hindi reviewed by Surbhi | US-7 | AC-56 | covered (process gate) |
| Decision | Switch off: link happens, HR told (DEFAULT) | US-6 | AC-38, AC-42 | covered, marked DEFAULT |
| Decision | Backfill is 182 | — | — | out of scope (user) |
| Trap | Blank username on clash (`user.py:753-757`) | US-4 | AC-27, AC-28, AC-30 | covered, fails first |
| Trap | "Force reset" stamps every user (`auth.py:121-129`) | US-19 | AC-103 to AC-106, AC-64 | covered (now locked) |
| Fact | Frappe auto-sets a username; 176 of 181 | US-16 | AC-31, AC-98 | covered |
| Open | Frappe's English password page | — | AC-47, AC-69 | **open item OQ-5**, follow-up, not designed |
| Brief §0.1 | Lock already exists; four gaps | US-3, US-10 | AC-10, AC-13, AC-15, AC-65, AC-66 | covered |
| Brief §0.2 | BLOCK first-come risk (R1) | US-9 | AC-62 | accepted residual; detection covered |
| Brief §0.3 | Backfill not in this slice | — | — | out of scope (user) |
| Brief §0.4 | Shared password literal | US-5 | AC-36 | superseded by decision |
| Brief §1 | One block to paste into WhatsApp | US-7 | AC-43 to AC-53 | covered |
| Brief §3 | Promote same account, six moves | US-3 | AC-10 to AC-15 | covered |
| Brief §3 | Other four endings still close | US-3 | AC-21 | covered |
| Brief §3 | Rewrite the "closed, never promoted" comment | US-18 | AC-100 | covered |
| Brief §3 | Seat count: ESS is not a billable seat (`usage.py:106`) | — | — | **untraced**: U-7 |
| Brief §5 | Username rule (stem, digits, unique, not number-like) | US-4 | AC-23 to AC-29 | covered |
| Brief §6 | Switch is a person's act, refusal in words | US-6, US-16 | AC-38, AC-41, AC-97, AC-98 | covered |
| Brief §7 | Gaps 1 to 4, real-HTTP test | US-3, US-10 | AC-10, AC-13, AC-15, AC-64, AC-65, AC-66 | covered |
| Brief §7 | "Unusable is almost true" | US-10 | AC-70 | covered |
| Brief §8 | Change-password page, follow-up | — | AC-47 | open item OQ-5 |
| Brief §10 | J1, J2, J3, J6, name the failure, Hindi-first, frontline | US-7, US-2, US-1, US-8, US-6 | AC-43, AC-7, AC-4, AC-57, AC-38 | covered |
| Brief §10 | "Deliberately not built": bulk, email, SMS, language setting | US-7 | AC-48, AC-95, AC-102 | covered |
| Brief §11 | WOW | US-7 | AC-43 to AC-53 | covered |
| Brief §12 | Thin slice piles | all | see above | covered |
| Brief §15 | Regulatory read | 15.2 | counsel items | covered by section 15 |
| Brief §16 | Success measures | — | — | **untraced**: U-1 |
| Brief §17 | R1 to R6; Devanagari stem | US-4, US-9, US-10 | AC-25, AC-62, AC-70 | covered |
| Brief §18 | Workflow steps 1 to 8 and "no" branches | section 4 | AC-7 to AC-73 | covered |
| Brief §19 | DevOps red flags | OPS rows | see 18.4 | covered |
| Brief | Open questions 1 to 12 | section 16 | — | all carried |
| Brief | Kill criteria 1 to 5 | US-10, US-11 | AC-65, AC-66, AC-76 | 1, 2, 3 covered; **4 untraced** (U-2); 5 is her decision |
| Counsel | Lock the reset setting | US-19 | AC-103 to AC-106 | covered |
| Counsel | Delete-this-message line | US-7 | AC-107 | covered |
| Counsel | Sent to Wrong Number | US-20 | AC-108 to AC-115, AC-129 to AC-134 | covered, drawn in v2 |
| Counsel | Unique password | US-21 | AC-117 to AC-120 | covered, drawn in v2 (R8) |
| Counsel | 7-day expiry | US-22 | AC-121 to AC-125 | covered, drawn in v2 (R8) |
| Counsel | Fail closed | US-23 | AC-126 to AC-128 | covered, recommendation |

### 18.2 Prototype v2 (approved 16 Dec 2026): every screen and state

| Prototype item | Story | AC | Status |
|---|---|---|---|
| Employee form, unsaved: Date of Joining = today, help | US-1 | AC-1, AC-3, AC-4 | covered |
| Employee form, saved + "Open Hemant's joining form" button | — | — | **not shipped** (scaffolding): U-3 |
| Joiner form before linking: blue banner, two buttons | US-1, US-2 | AC-6 | covered |
| Link dialog steps 1 and 2 | US-2, US-18 | AC-7, AC-8, AC-9 | covered |
| Result box, login made; copy ok / copied / blocked | US-7 | AC-52, AC-53 | covered |
| Result box, switch off (C2), with the Issue a new password pointer | US-6 | AC-38, AC-40 | covered |
| Result box, never signed in (C3), no button (M-12) | US-6 | AC-39 | covered |
| State line 1 grey "not used yet" | US-9 | AC-62 | covered |
| State line 2 amber "not ready" with button (M-27, M-28) | US-6, US-8 | AC-40, AC-59, AC-62 | covered |
| State line 3 amber "expired" with Issue and Sent to wrong number | US-22 | AC-122, AC-114 | covered |
| State line 4 green "chose their own password" | US-9 | AC-62 | covered |
| Issue a new password box with the guard (M-17, M-17b) | US-8 | AC-57, AC-130 | covered |
| Stale press "Nothing to show" | US-8 | AC-58 | covered |
| Sent to wrong number confirm, built into the page (M-23) | US-20 | AC-108, AC-129 | covered |
| Wrong-number result: four findings first, duties, record notice, note (M-24 to M-26, M-30 to M-32) | US-20 | AC-110, AC-112, AC-134 | covered; M-30 items 2 and 3 await counsel (V2-5) |
| Wrong-number failure box "Nothing was changed" (M-33) | US-20 | AC-113 | covered |
| No permanent mark on the form after wrong-number | US-20 | AC-131 | covered |
| Delete-this-message and "after you have signed in" pairs, order | US-7 | AC-46, AC-107, AC-132 | covered |
| Placeholder password, never a usable one | US-5 | AC-133 | covered |
| "On the joiner's phone" view, fold line | — | — | review aid; fold unchecked (E1): U-4 |
| Phone width 390 px | US-7 | AC-55 | covered (manual) |
| Hindi-first / English-first switch | US-7 | AC-48 | **not shipped**, tested absent |
| Review controls (device, link result, login state, copy works) | — | — | **not shipped** |
| Indicators "Not Saved" / "Enabled" / "Submitted" / "Made an employee" | — | — | Frappe's own; no AC |

### 18.3 Security and privacy items

| Item | AC | Status |
|---|---|---|
| SEC-1 password never published | AC-32 to AC-37 | covered; **moot clauses if D-B** |
| SEC-2 one bypass, HR's own rights | AC-22, AC-10 | covered |
| SEC-3 Show endpoint, five gates | AC-57, AC-58, AC-81 to AC-86 | covered |
| SEC-4 read back the username | AC-27, AC-28, AC-30 | covered |
| SEC-5 switch is a human act, count first | AC-38, AC-41, AC-97, AC-98 | covered (98 is process) |
| SEC-6 lock proven over HTTP; four gaps; the how-to | AC-10, AC-13, AC-15, AC-65, AC-66, AC-70, AC-99 | covered |
| SEC-7 credential reaches the response only | AC-92 to AC-96 | covered |
| SEC-8 one row each; state line detects | AC-87 to AC-91, AC-62 | covered |
| PRIV-1 username not on new surfaces | AC-92, AC-44, AC-83; **link-search grep (01c)** | **partly**: the grep has no AC. U-5 |
| PRIV-2 message stored nowhere | AC-92, AC-57 | covered |
| PRIV-3 four values and a name | AC-44 | covered |
| PRIV-4 wrong-number path and tabletop | AC-99, AC-108 to AC-116 | covered (tabletop is process) |
| PRIV-5 retention | AC-77 to AC-80 | covered (found a bigger fault than 01c named) |

### 18.4 DevOps items

| OPS | Story | AC | Status |
|---|---|---|---|
| OPS-1 to OPS-6 (backfill) | — | — | out of scope: slice 182 |
| OPS-7 forced-change mechanism proven | US-10 | AC-65 | covered |
| OPS-8 exposure window | US-9 | AC-62, AC-71 | covered; accepted R1 |
| OPS-9, OPS-10 switch by a person, read back | US-16 | AC-41, AC-98 | covered |
| OPS-11 no email | US-15, US-17 | AC-95, AC-99 | covered |
| OPS-12 no literal | US-5 | AC-36 | covered |
| OPS-13 login page accepts a username | US-10 | AC-73 | covered |
| OPS-14 no webfont | US-7 | section 12 row; **no AC** | **gap**: U-6 |
| OPS-15 first sign-in weight | — | — | named exception, owner PM: U-8 |
| OPS-16 gate reads the database | US-8 | AC-58 | covered |
| OPS-17 endpoint rules | US-13, US-15 | AC-81 to AC-86, AC-92 to AC-96 | covered |
| OPS-18 install after sign-in; how-to line | US-7, US-17 | AC-46, AC-99 | covered |
| OPS-19 middle state kept | US-9 | AC-62 | covered (decided) |
| OPS-20 switch by a person | US-16 | AC-41, AC-98 | covered |
| OPS-21 migrate does not change it | US-16 | AC-97 | covered (process) |
| OPS-22 username write cannot fail silently | US-4 | AC-27 to AC-31 | covered |
| OPS-23 lockout, nginx unchanged | US-10 | AC-71, AC-98 | covered |
| OPS-24 suffix length | US-4 | AC-23 | covered (six) |
| OPS-25 endpoint limits and same wording | US-13 | AC-83, AC-84, AC-85 | covered |
| OPS-26 nothing in logs | US-15 | AC-92 to AC-94 | covered |
| OPS-27 notice the switch-off | US-19 | AC-103 to AC-105 | covered (now locked) |
| OPS-28 undo by hand, one record | US-14, US-17 | AC-91, AC-99 | covered (the "log line" is replaced by the audit row's `reason`, see section 6) |
| OPS-29 audit each view | US-14 | AC-87 | covered |
| OPS-30 link when switch off | US-6 | AC-38 | covered, DEFAULT |
| OPS-31 capital letter, login page | US-10 | AC-72, AC-73 | covered |
| OPS-32 run cost | US-3 | AC-101 | covered |

### 18.5 Persona scenarios (from the brief) and the ones I added

| ID | Scenario | Heading | AC / decision | Status |
|---|---|---|---|---|
| X1 | ESS type vs System Users; portal calls | Cross-functional | AC-76 | covered, needs validation (OQ-10) |
| X2 | Payroll, leave, attendance read the Employee | Cross-functional | AC-5, AC-19 | covered |
| X3 | Transfer or manager change | Cross-functional | AC-19 | covered |
| X4 | Leaver before first sign-in | Cross-functional | AC-20 | covered (Frappe disables; pinned) |
| X5 | HR links by mistake | Cross-functional | AC-8, AC-9 (and "cannot be undone") | covered |
| X6 | Username next to status in lists | Cross-functional | PRIV-1, accepted by Surbhi | accepted; no new surface (AC-92 sweep) |
| X7 | Forgot password does not reach DTC | Cross-functional | AC-99 (2), AC-95 | covered |
| U1 | Capital first letter | Usage bias | AC-72 | covered |
| U2 | `@` on a Hindi keyboard | Usage bias | — | **untraced**: U-9 (the brief says "ask"; under D-B the `@` is gone) |
| U3 | 20 hires in a morning | Usage bias | AC-102 | covered |
| U4 | HR closes the box | Usage bias | AC-57, AC-62 | covered |
| U5 | iPhone joiners | Usage bias | AC-45 | covered |
| U6 | Given the old joining login first | Usage bias | AC-43 title "आपका नया लॉगिन / Your new login" | **partly**: the brief's extra line is not in the approved prototype; the title is the only signal: U-10 |
| U7 | Joiner never opens the message | Usage bias | AC-62 | covered |
| P1 | English-only first screen | Psychology | AC-47; OQ-5 | covered in message; **page is the open follow-up** |
| P2 | No "do not share" blame line | Psychology | AC-50 | covered |
| P3 | A colleague learns the shared password (R1) | Psychology | AC-62; counsel D-B | accepted residual; D-B awaiting |
| P4 | A colleague set the password first | Psychology | AC-109 (d), AC-110 (3) | covered by the wrong-number button |
| P5 | HR feels blamed | Psychology | AC-51 | covered |
| P6 | Name plus numbers in lists | Psychology | accepted by Surbhi | accepted |
| N1 | **Added:** retention job deletes the login | Cross-functional | AC-77 to AC-80 | covered |
| N2 | **Added:** the password in browser data | Cross-functional | AC-37 | covered |
| N3 | **Added:** stale joiner-role cache pins the new employee | Cross-functional | AC-13, AC-67 | covered |
| N4 | **Added:** old mobile number still reaches the account | Usage bias | AC-18 | covered |
| N5 | **Added:** promoted account sees other people's pay | Cross-functional | AC-74, AC-75 | covered |
| N6 | **Added:** Employee already has a login (re-hire) | Cross-functional | AC-16 | covered |
| N7 | **Added:** the network drops after the server finished | Usage bias | AC-57 | covered |
| N8 | **Added:** flipping the switch exposes 176 of 181 existing users | Cross-functional | AC-98 | covered (process) |
| N9 | **Added:** the password written in three slice documents | Cross-functional | AC-36 | covered |
| N10 | **Added:** Frappe sends a "password changed" email | Cross-functional | AC-95 | covered |
| N11 | **Added:** a person lost their own password after takeover | Psychology | AC-109, OQ-6 | covered |

## 19. Untraced, and why

| ID | Item | Reason |
|---|---|---|
| U-1 | Brief §16 success measures (80% in 3 days, under 10% unused at 7 days, HR calls, first-try rate) | Measures taken after release, from `last_password_reset_date`; not a build behaviour. Owner: product manager. Baselines unknown. |
| U-2 | Kill criterion 4 (first five real joiners) | Observed after release. |
| U-3 | Prototype's "Open Hemant's joining form" button | Review scaffolding, and `01b` §9 says it is not in the slice. **Needs Surbhi's yes** because it is drawn. |
| U-4 | WhatsApp fold position (`01b` E1 to E4 phone tests) | Needs real phones. Not testable on the bench. Order is tested (AC-43); the fold is not. |
| U-5 | `01c` PRIV-1 cl.3: is `username` a link-search field on User? | One grep by the engineer; no AC written. Add one if the grep finds it. |
| U-6 | OPS-14 no new font or asset | A one-line check in the diff review; I did not write an AC. |
| U-7 | Brief §3: ESS is not a billable seat (`usage.py:106`) | Counted from `user_type = "System User"`; whether the type has its own limit is **not checked**. Owner: DevOps. |
| U-8 | OPS-15 heavy first sign-in | Named exception to the 2.5 s budget, owner the product manager, accepted by Surbhi. |
| U-9 | Persona U2 `@` on a Hindi keyboard | The brief says add a line only if a test shows need. Phone test needed. Under D-B the starting password has no `@`. |
| U-10 | Persona U6, an extra line telling the person the old joining login is dead | The approved prototype and `01b` §5 deliberately say only "new login". **User's decision needed to add it.** |
| U-11 | The **notification letters** to the worker and the Board | Counsel's position, not designed here by instruction. The record (AC-111) is the input. |
| U-12 | The restyled English password page | OQ-5, a follow-up. |

## 20. Ready check

- [x] Brief and design exist; the user approved the design 16 Dec 2026 (the brief's own approval: **not confirmed by me**).
- [x] `01c` and `07` §1-§3 exist, with numbered SEC, PRIV and OPS items.
- [x] Gap analysis done against source (section 3).
- [x] Epic and stories, INVEST, sized, with "must not" stories (US-11, US-12, US-13).
- [x] Every story has Given/When/Then with an oracle.
- [x] Permission matrix and negative cases (section 8). [x] State diagram (4.3, section 7). [x] Edge cases (11). [x] NFRs (12). [x] Migration (13). [x] Compliance sub-analysis (15).
- [x] **Open questions with owners, none blocking the first day.** Passes: D-A is moot, OQ-1 and OQ-16 are closed. **Release gates (not build blockers):** V2-5 counsel question 3 (queued, not sent), V2-6 Hindi read by Surbhi. Open follow-up: OQ-5. Wanted: Surbhi's one-line confirmation of D-B and D-C (R8).
- [x] **Prototype covers every screen.** Passes with v2: the wrong-number flow, the amber expired line and the delete-message line are drawn. Not drawn, by choice: the not-shipped scaffolding (18.2).
- [ ] **Slice documents safe to commit.** **Fails:** three files hold the starting password (0.3): `00-requirements-as-given.md`, `01a-ux-opportunities.md`, `01-product-brief.md`. Scrub before any commit.
- [ ] **Traceability complete.** Twelve untraced items are listed with reasons (section 19), as above.

**Verdict: ready to build, with three conditions.** (1) Nothing is committed from this folder until the three files are scrubbed. (2) Surbhi confirms D-B and D-C in one line; if she says no, the password work reverts to the shared-value route and D-A returns. (3) **The release waits for V2-5 and V2-6.** Engineering validations that remain are listed in section 16 (OQ-10 and the others). US-12 and AC-77 to AC-80 are unchanged and are the most serious item.

## 21. Subtract pass

**Removed or refused:** a marker field for "this account was promoted" (derived instead); a new audit DocType (two or three `source` options and the existing `reason`); a language setting and the English-first switch; a code guard against the force-reset tick as a parallel flag (the setting itself is locked instead); an expiry, until Surbhi says yes; any design of the notification letters; a bulk button; a fourth state line until D-C; a stored copy of the message. **Cut from 01c's test list:** none. **Added that nobody asked for:** the retention-job guard (US-12) and the audit row's `reason` carrying the old type and roles. Both are needed: the first stops the slice undoing itself, the second makes the by-hand undo possible when log lines are discarded in production. **Kept in spite of DevOps' offer to cut it:** the amber middle state line.
