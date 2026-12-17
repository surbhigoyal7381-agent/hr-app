---
slice: 182-joiner-to-employee-handover
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-16
status: draft
inputs: [00-requirements-as-given.md, 01-product-brief.md, 01b-ux-design.md, 07-devops-inputs.md §1 §2]
---

# Slice 182 — security and privacy requirements

**Risk tier: 1.** Who can sign in, a shared credential, personal data, a site-wide change
to the login surface. I did not go a tier down anywhere.

**Everything here is a recommendation. Every approval is Surbhi's. I am not a lawyer; the
two legal questions are in §10, written so counsel can answer them without reading the
rest.**

## What I read and ran, and where

| What | Where |
|---|---|
| Slice docs | `00-requirements-as-given.md`, `01-product-brief.md`, `01b-ux-design.md`, `07-devops-inputs.md` §1 and §2 — worktree `.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, HEAD `a92e0cae1` |
| Our code | `alvoraa_portal/alvoraa_portal/joiner_invite.py` (74-200, 330-460, 517-700, 789-942), `auth.py` (90-140, 250-330, 360-430, 618-700, 740-900), `hooks.py` (18-60, 718-795), `joiner_to_employee.py` (1-260), `field_app_limits.py` (32-80), `alvoraa_joiner_submission.json`, `alvoraa_photo_access_log.json` |
| Earlier requirements | `docs/slices/079-pre-onboarding/01c-...` (SEC-1, SEC-2, SEC-3, SEC-7), `docs/slices/082-joiner-to-employee/01c-...` (SEC-1, SEC-2, SEC-3, SEC-6) |
| CI gate | `scripts/check_no_demo_passwords.py` (1-120), `alvoraa_portal/.../tests/test_portal_security_010.py` (900-1000) |
| Frappe source | container **`a104t-bench`**, image `dev-52f54cf`: `core/doctype/user/user.py` (380-500, 735-870), `user.json`, `core/doctype/version/version.py`, `utils/logger.py`, `auth.py` (505-620), `system_settings.json`. Read-only |
| Ran | On **site `test_site` in `a104t-bench`** (a local dev stack, **not** a live site): one read-only query of `tabUser` and of System Settings. Also `gh repo view`, and a `git log --all -S` search of this repository |

**Which site and role I tested as:** none. I ran **no permission test as any role on any
site**. Every access statement below is read from code or from a doctype's permission rows,
and is labelled as such. The door tests are specified in §6, not performed.

**I did not touch production.** No live tenant was opened, probed or counted.

**Label key:** **Proven in code** (file and line) · **Proven by running it** (the command
named) · **Inference** (what it rests on) · **[ASSUMPTION]** · **Not checked** ·
**Obligation** (source and date).

---

## 0. Bad news first

### 0.1 The repository is PUBLIC, and the plan is to put the shared password in it

**Proven by running it:** `gh repo view --json visibility` on `origin`
(`github.com/surbhigoyal7381-agent/hr-app`) returns `"visibility":"PUBLIC"`,
`"isPrivate":false`, read 16 Dec 2026.

The brief plans the starting password as "a literal in the code" (brief §0 item 4, DevOps
OPS-12). The app lives in this repository. So that literal would be **published on the
internet**, for ever, including in git history, next to:

- the username rule (name plus four digits — `01b` §5 and brief §5),
- the tenant addresses,
- and the fact that no unused login ever expires (her decision, 16 Dec).

That turns the threat in §1 from "a curious colleague" into "anyone who reads our GitHub".
A stranger would then need only the username. See abuse case **A2** for how long that takes.

**Good news: nothing is burned yet.** `git log --all -S'<the value>' --oneline` returns
nothing, and a `grep -rl` of the working tree returns nothing (both run 16 Dec 2026, this
checkout). The value is not in this repository today. It is cheap to keep it out and
impossible to take back once it is in — a secret that reached git history is burned
everywhere.

**This is `⚠ DECISION 1` in §9 and it must be settled before the build starts.**

### 0.2 Turning on username sign-in is not a change for new joiners only

The requirements file and DevOps both say the site-wide switch "adds nothing for a person
who has no username", so until a backfill only new joiners can use it (`00-...md`
requirement 5; DevOps §1, "What turning on `allow_login_using_user_name` exposes").

**That is wrong, and this is the correction.** Stock Frappe gives almost every account a
username already, derived from the first name:

```python
# frappe/core/doctype/user/user.py:742-744  (a104t-bench, image dev-52f54cf)
def validate_username(self):
    if not self.username and self.is_new() and self.first_name:
        self.username = frappe.scrub(self.first_name)
```

**Proven by running it** (site `test_site` in `a104t-bench`, 16 Dec 2026): of **181** User
rows, **176 already carry a username**. On that site the first names are test strings, so
the usernames look like email local parts. On a real tenant the first name is a person's
name, so the auto username is `vikas` or `vikas_garg`.

So flipping `allow_login_using_user_name` at a tenant makes **existing staff accounts
loginable by a short, guessable name immediately** — before any backfill, and for people
who never asked for it. That is a change to the front door for every user there, HR and
System Managers included. It needs its own count before it is flipped (**181-SEC-5**), and
it is `⚠ DECISION 2`.

### 0.3 Four things in the slice documents that are not true of the code

**(Item 4 was added on 17 Dec 2026, at review, and it corrects something I myself got wrong.
See the note at the end of this section.)**

1. **"Every export is logged" style claims do not hold for `frappe.logger("alvoraa")`.**
   `logger.setLevel(frappe.log_level or default_log_level)` and
   `default_log_level = logging.WARNING if frappe._dev_server else logging.ERROR`
   (`frappe/utils/logger.py:12`, read in `a104t-bench`). `common_site_config.json` in that
   bench has **no log key at all** (proven by running it). On a server that is not a dev
   server the level is therefore ERROR, and **every `.info()` line in `joiner_invite.py` is
   discarded**. The durable record is the `Alvoraa Photo Access Log` row written by
   `_record_joiner_event` (`joiner_invite.py:906-923`), not the log line. **Not checked:**
   production's own config — I do not read it. The audit requirement (**181-SEC-8**) is
   built on the row, not on the logger.
2. **The joiner's name is probably already in `User.username` today.** `make_sign_in`
   builds the User with `first_name = full_name` and no username (`joiner_invite.py:591-600`),
   so `validate_username` fills it with `frappe.scrub(full_name)`. 079-SEC-1 clause 4's
   promise is true of the **email** and already false of the **username**. *Inference* from
   those two code paths plus the 176-of-181 measurement; the one check that settles it is one
   `make_sign_in` on a bench, then read `User.username`. It does not block the slice; it
   changes what the privacy inventory may claim.
3. **The old joiner login id fails closed after promotion, which is right, and it will
   write a security-log line on a harmless event.** `JOINER_TERMINAL` contains
   `"Made an employee"` (`auth.py:32`). After promotion the row is terminal and the account
   is still enabled, so `_the_sign_in_hr_made_for` takes branch 4 — "terminal rows whose
   accounts are all still OPEN → nothing, and a security-log line" (`auth.py:780-783`). Good:
   the mobile number HR used does **not** become a second working login. But every promoted
   joiner who types their old id produces a refusal line that looks like an attack. One line
   of noise per curious joiner; see §11.
4. **A promoted account is limited to its own records by OUR hook, not by ERPNext's
   checkbox — and I got this the wrong way round at review.** In `06-security-review.md`
   I first wrote that the new login's row scope rests on ERPNext's **Create User Permission**
   box, which HR can untick. **That was wrong, and the correction is this:**
   `own_record_permission.sync` writes the same User Permission row whenever an Employee is
   linked, **whatever that box says** — `on_employee_update` is wired on `Employee.on_update`
   (`alvoraa_portal/hooks.py:409`) and calls `sync(doc.user_id, doc.name)` on any change of
   `user_id` (`own_record_permission.py:103-114`); `_due` asks only that the login is enabled
   and holds no excluded role (`:60-65`), and a promoted account holds `Employee` alone.
   `on_login` is a second net (`hooks.py:35`). The module exists for exactly this reason and
   says so: ERPNext writes the row only when the box is ticked, our account script linked
   logins with `set_value` and ran no hook, and **no login at DTC had one** (ALV-249 /
   ALV-261). **The engineer proved it by running it** — with the box off, the row was still
   created. Verified in code by me afterwards.

   **Why it still mattered.** Without that row the Employee role has `read` and `report` on
   `Employee` and **plain `read` on `Salary Slip` with no `if_owner` and no row filter**, and
   `hrms/hooks.py` adds no permission query for either. So the row is load-bearing, and
   nothing in the promotion read it back. The build now reads it back and refuses with a new
   reason `no_scope` — which guards against **our own hook going missing**, the real risk, and
   not against the checkbox. The engineer's test has to switch off **both** the box **and** our
   hook to reach that refusal, which is a fair measure of how narrow the gap is.

**Correction, 17 Dec 2026.** Item 4 replaces the premise of finding F2 in
`06-security-review.md`. **The earlier claim was mine and it was wrong**; the mechanism above
is the right one, and the fix in the code stands for a different and better reason. Recorded
here, in the requirements, so the wrong version cannot be quoted back from either document.

---

## 1. Threat model, in four lines

**Who wants this, and what is the cheapest way to get it?** Not an outsider breaking
cryptography. The cheapest way in is to **type a name and a password everyone knows**. The
realistic actors: the colleague who was handed the same message last week; the joiner's
family member reading the WhatsApp message on a shared phone; a departing employee who
still remembers the starting password; and — if §0.1 goes the wrong way — anyone on the
internet with the repository open in a tab.

**Blast radius of one mistake.** One employee per account: their own portal, their own
record, their own pay slips, and the power to set the password so the real joiner cannot get
in. Not a tenant, not cross-tenant. **Except** the username switch (§0.2), which is per
tenant and touches every account there — that one sits higher on the scale and is why it is
a human decision per site, never a line of our code.

**What becomes possible that was impossible before.** A joiner account used to be
**closed** at the moment of hiring (`end_the_sign_in`, `joiner_invite.py:667-690`). After
this slice it becomes a live employee login. A credential can be shown **many times**, not
once. A person's name becomes a login id. And a credential leaves the product entirely, over
WhatsApp, into two phones and whatever backs them up.

**How would we find out?** Today: a customer would tell us. A failed guess leaves an
Activity Log row nobody reads; a successful takeover leaves a normal sign-in. The only
human-visible signal is HR's own state line on the joiner form — "login not used yet" /
"signed in but has not chosen a password" / "signed in and chose their own password". If the
real joiner says "I never signed in" and the line says they did, that is the detection. It
is thin, it is free, and it is why **the middle state must not be deleted** (answering
DevOps OPS-19).

---

## 2. Data inventory

| Field or object | Where it lives | Sensitivity | Purpose | Retention | Who may see it |
|---|---|---|---|---|---|
| **`User.username`** (name plus four digits) | `tabUser`, `unique: 1`, `in_global_search: 1`, `in_standard_filter: 1` (**proven**, `user.json` in `a104t-bench`) | **Internal — weakly identifying.** It is the person's name; it is not a secret | Signing in on a phone without typing a long address | Life of the account. No separate clock, and none is wanted | `read` on `User` is **System Manager only** (plus `Desk User: select`) — proven in `user.json` permission rows. Plus the HR person who is handed it by the new endpoint, for one row |
| **The starting password** | `⚠ DECISION 1`: a code literal in a public repo, or one configured value per tenant | **Restricted — a live credential** until the person changes it | Getting the person in once | Until first sign-in, per account. The value itself has no clock | Whoever can press the button, and whoever receives the WhatsApp message |
| **The handover message** | Built in the response. **Stored nowhere** (181-PRIV-2) | **Restricted** — it carries a live credential plus a first name | One paste into WhatsApp | Not stored, so no clock. It survives on two phones, outside our control | HR, then the joiner, then anyone with either phone |
| **`User.last_password_reset_date`** | `tabUser`, hidden, read-only (**proven**, `user.json`) | Internal | The only signal of whether the starting password is still live | Life of the account | Read by the server. Surfaced to HR only as a state word, never as a date of birth-style fact |
| **`Employee.user_id`** | `tabEmployee` | Internal | Links the login to the person, and is what arms the password lock (`auth.py:407`) | Life of the employee record | As `Employee` today |
| **`User.user_type` = Employee Self Service** | `tabUser`, **permlevel 1** (**proven**, `user.json`) | Internal | The role bundle that lets the person use the portal | Life of the account | permlevel-1 read and write on `User` is System Manager only |
| **Audit row: promotion and each message view** | `Alvoraa Photo Access Log` (existing doctype, existing `source` Select, `company` scoped) | Internal | Evidence of who handed out a credential, and when | **Indefinite**, by Surbhi's decision of 19 Nov 2026 (`joiner_invite.py:881-886`), taken knowing counsel's 18 Sep 2026 position against indefinite retention | `read` is System Manager and HR Manager only (**proven**, `alvoraa_photo_access_log.json`), narrowed by company through the existing `photo_log_query_conditions` hook |

**New personal data created by this slice:** one field, `User.username`. Everything else is
an existing field given a new value, or a value that is never stored.

---

## 3. Access intent — and who must NOT see what

The analyst builds the permission matrix from this table.

| Actor | May press "Link and make their login" | May see the message (the live credential) | May see the state line | Must NOT |
|---|---|---|---|---|
| **HR Manager** | Yes, for a row they can write | Yes, for a row they can read, while the password is unchanged | Yes | See another company's joiner rows, where the tenant has set a Company User Permission |
| **HR User** | Yes — same as today's `make_sign_in` (`HR_ROLES_WIDE`, `joiner_invite.py:83`) | Yes, same conditions | Yes | As above. `⚠ DECISION 3`: she may want credential handover narrowed to HR Manager |
| **System Manager** | Yes | Yes | Yes | — |
| **A manager, a plain employee, the joiner, Guest** | **No** | **No** | **No** | Reach either endpoint at all. A refusal, not an empty result |
| **The promoted person themselves** | n/a | n/a | n/a | Reach anything in the portal before choosing their own password (**181-SEC-6**) |
| **Anyone at all** | n/a | **No message once the person has chosen their own password.** The server refuses, not only the button | — | Ask "is this account still on the starting password?" about an account they cannot already read |

**The row scope, said exactly, because it is weaker than it reads.**
`Alvoraa Joiner Submission` has **no `permission_query_conditions` entry and no
`has_permission` entry** in `hooks.py` — proven by reading `hooks.py:720-795`. It does carry
a `company` Link field (proven, `alvoraa_joiner_submission.json`), so Frappe's own User
Permissions narrow it **if the tenant has set a Company User Permission**. Where a tenant has
set none, Frappe's answer for an HR login is "every row" — the same shape already recorded
for `Attendance Request` (ALV-636, `hooks.py:763`). **Not checked on any tenant.**

This predates slice 182. What slice 182 changes is the value of a row: it now yields a live
credential for a named person. So the inherited gap is named here with an owner (§14), and
the new endpoint must reuse `joiner_to_employee._the_submission()`
(`joiner_to_employee.py:59-83`), which calls `doc.check_permission()` with the document so
User Permissions apply. A role check alone would not.

**Where the promoted person's own scope comes from, said exactly** (added 17 Dec 2026, see
§0.3 item 4): not from this slice, not from a permission query, and **not** from ERPNext's
`create_user_permission` checkbox, but from our own `own_record_permission` hook, which writes
the own-record User Permission on every Employee link. The promotion must **read that row back
and refuse when it is absent**, the same way it reads back `Employee.user_id` and
`User.username` — it is the one row carrying the whole scope of an account we have just
created.

---

## 4. Obligations engaged

| Obligation | Source | Verified | What it means here |
|---|---|---|---|
| **Reasonable security safeguards to prevent a personal data breach** | DPDP Act 2023, **s.8(5)**; minimum measures in the DPDP Rules 2025 (commentary splits on Rule 5(1) vs Rule 6 — **the rule number is not settled by what I read**) | Re-checked **16 Dec 2026** against secondary commentary (dpdpa.com section page, DSCI and KPMG notes). **The Gazette text was not opened.** Baseline row verified 24 Aug 2026, phase dates re-checked 23 Nov 2026 | Handing one shared password to everybody is the exact practice this duty is aimed at. The forced change is the safeguard that makes it arguable. Counsel question Q1 |
| **Breach: immediate intimation to the Data Principal and the Board, detailed report within 72 hours** | DPDP Act 2023 / Rules 2025 | Baseline, verified 24 Aug 2026, phase dates 23 Nov 2026 | A misdirected WhatsApp message, or a login taken over before the joiner uses it, is a candidate personal data breach. **181-PRIV-4** |
| **Report specified cyber incidents to CERT-In within 6 hours of becoming aware**; unauthorised access is a listed category | CERT-In Directions, 28 April 2022, under s.70B(6) IT Act 2000 | Baseline row says 24 Aug 2026, which is **114 days old and therefore stale**. Re-checked **16 Dec 2026** against secondary sources only (a JSA note of June 2026 and a Chambers Cybersecurity 2026 guide both describe the 6-hour clock as current, and unauthorised access as covered). **The CERT-In text itself was not opened, and no amendment search was done** | An account taken over before its owner's first sign-in is unauthorised access. The 6-hour clock is the binding one, tighter than DPDP's 72 hours |
| **Logs for a rolling 180 days, in Indian jurisdiction** | CERT-In Directions, 28 April 2022 | As above — stale, partially re-checked 16 Dec 2026 | Already a known gap (hosting is France, baseline §3a, corrected 6 Sep 2026). This slice adds no new log pipeline, so it neither helps nor worsens it |
| **Data minimisation** | DPDP Act 2023; baseline §2 | 24 Aug 2026 / 23 Nov 2026 | The message carries the four values the person needs and nothing else. **181-PRIV-3** |

**Baseline housekeeping, which I own:** the CERT-In row (24 Aug 2026) and the ISO/SOC rows
are past 90 days. I re-checked the 6-hour clock against secondary sources today and have not
edited `.claude/context/security-compliance-baseline.md`, because other sessions share that
file. The orchestrator should ask for that edit as its own small change.

---

## 5. Abuse cases

Each one is written as *this actor, in this state, calling this path, sees this data.*

| # | Actor and state | Path | What they get | Which requirement answers it |
|---|---|---|---|---|
| **A1** | **A colleague** who was handed the same message last month, signed in or not | The sign-in page, typing a guessed username and the starting password they already know | A working session as the new joiner, and the power to set the password first so the real joiner is locked out. Her decision of 16 Dec accepts this window and gives it **no end** | 181-SEC-8 (the state line is the only detection), and §14 residual risk R1 |
| **A2** | **A stranger on the internet**, if the password is a literal in the public repo (§0.1) | The same page, from anywhere. Four random digits from 2-9 is **8⁴ = 4,096** tries per known name. Frappe's defaults, **proven by running it** on `test_site`: `allow_consecutive_login_attempts = 10`, `allow_login_after_fail = 60` seconds, and there are two trackers — one keyed on the request IP and one on the resolved user (`frappe/auth.py:271, 280`). Ten tries a minute from one address is about **7 hours** to exhaust one name, and it parallelises across addresses | The same session as A1, without ever having worked here | **181-SEC-1**. The lockout slows it; it does not stop it. Live tenant values **not checked** |
| **A3** | **An HR User at a multi-company tenant with no Company User Permission set** | The new "Show login message" endpoint, with another company's submission name | A live credential for a person they have no business with | 181-SEC-3, and the inherited scope gap in §3 |
| **A4** | **Anyone who can call the endpoint**, if it took a user id instead of a submission name | `POST` with a user id they guessed | A yes/no answer to "is this account still on the starting password?" — which maps every account still standing open | 181-SEC-3 clause 1 (DevOps raised this; it is accepted as written) |
| **A5** | **HR**, pasting into the wrong WhatsApp chat | No system path at all | A third party holds a working login to a named employee's record | 181-PRIV-4 (treat as a candidate breach, run both clocks) |
| **A6** | **The promoted person**, on the starting password, pressing the browser Back button | Any portal page or `/api/` call | Whatever the lock misses. This is ALV-242 verbatim: `hooks.py:33-36` records that one password per batch "meant signing in as a colleague and reading their pay" | 181-SEC-6, proven over real HTTP |
| **A7** | **An admin** ticking "Force user to reset password" in System Settings | Nothing. Frappe stamps today onto every empty `last_password_reset_date` (`auth.py:121-129`) | The lock quietly stops for everybody, and HR's state line says green for people who are still on the starting password. **Fails closed on the button, silently wrong on the lock** | 181-SEC-6 clause 5, and the HR how-to |
| **A8** | **A guest on the sign-in page** | Typing a guessed username | Nothing new. Frappe's refusal wording does not change, and our `before_login` hook returns nothing to the browser (`auth.py:726-728`, read) | No new requirement. Named so the review can check it stayed true |

---

## 6. Security requirements

Referred to in this slice as SEC-1 … SEC-8; written in full as `181-SEC-n` so a later slice
can cite them. The analyst must trace each one to an acceptance criterion.

### 181-SEC-1 · The starting password is never published

**What must be true.** The value exists in exactly one place at run time, and that place is
not this public repository. Specifically:

1. No password-shaped literal in `alvoraa_portal`, `hrms`, `alvoraa_goals`, the slice
   documents, the prototype as committed, or a test fixture.
2. The promotion reads one configured value, through the mechanism this feature already
   uses for its other tenant values — `frappe.db.get_default(<key>)` via `org_settings`, the
   same shape as `alvoraa_joiner_link_days` (`joiner_invite.py:586`). **Rung 2 of the cost
   ladder, configuration**, not new code: no new DocType, no new settings page, one key
   beside the four that already exist.
3. **Fail closed.** If the key is empty, the promotion makes **no login** and HR is told in
   plain words which setting is missing and who sets it — the same pattern
   `what_the_employer_has_not_set()` already uses (`joiner_invite.py:528-540`).
4. The value never reaches a log line, a `frappe.throw` message, a job argument, a command
   line, `msgprint`, a Version row, a document field or an Error Log row (see 181-SEC-7).

*How it is tested.* (a) A CI text check: add the module that reads the key to `SCAN_FILES`
in `scripts/check_no_demo_passwords.py`, which today scans only `demo/`,
`docs/pp_jewellers/` and two demo modules (**proven**, lines 52-63) — so an app-code literal
is not scanned at all today. (b) A unit test that with the key unset the promotion refuses,
names the setting, and leaves `User.user_type` unchanged. (c) **Make the test fail on
purpose first**: set the key, see the promotion succeed; clear it, see that exact test fail;
restore.

*What must exist for this to be observable:* a site where the key can be set and cleared.
Nothing else.

**If `⚠ DECISION 1` goes the other way** and Surbhi keeps a code literal, clauses 2 and 3
fall away, clause 1 becomes impossible, and this requirement is recorded as **not met by
decision**, with the consequence written in one sentence on the slice's status page: *the
starting password for every new employee at every tenant is published on the internet.*

### 181-SEC-2 · The promotion runs with HR's own rights, and buys at most one new bypass

**What must be true.** `User.user_type` is **permlevel 1** (**proven**, `user.json`), and
permlevel-1 write on `User` is System Manager only (**proven**, the permission rows). HR
Manager holds no `write` on `User` at all. So the promotion needs a bypass. It gets **one**,
in one place, after `_require_hr()` and after the row checks — exactly as the existing
`user.insert(ignore_permissions=True)` is argued at `joiner_invite.py:605-614`.

- The ceiling for `joiner_invite.py` in
  `test_portal_security_010.TestSec16IgnorePermissionsCeiling` rises from **5 to at most 6**
  (**proven**: the dict entry is 5, line 976), **in the same commit**, with the reason
  written in the dict beside it.
- `auth.py` stays at **0** — nothing in the gate file gains a bypass.
- `joiner_to_employee.py` gains none: 082-SEC-3 says the link runs as HR, and that stays.
- No raw SQL is used to dodge the count.

*How it is tested.* The existing ceiling test, unchanged. Plus one test that performs the
whole promotion **in an HR Manager session**, not as Administrator. A promotion that works
only as Administrator is not a promotion.

### 181-SEC-3 · The "Show login message" endpoint: submission name only, five gates, no cache

**What must be true.** One whitelisted method, `methods=["POST"]`, rate-limited with the
existing `_limited(HR_KEY, "user", limit=30)` (30 an hour per signed-in user, window proven
at `field_app_limits.py:48`). Before it returns one character of the message:

1. **It takes the submission name and nothing else. Never a user id, never an email, never
   a username.** It finds the account from the saved row. Accepted exactly as DevOps wrote
   it: a user-id parameter turns this into an oracle for "is this account still open".
2. `_require_hr("show_login_message", HR_ROLES_WIDE)` — the same role set that makes the
   login, so the slice adds no new privileged group.
3. The row read goes through `joiner_to_employee._the_submission(submission, "read")`, so
   **User Permissions apply** (`joiner_to_employee.py:59-83`). A role check alone would not.
4. It refuses unless: the submission is linked to an Employee; the account named on the row
   exists and is enabled; and that account is the one this slice promoted.
5. It reads `last_password_reset_date` **from the database on every call**, and refuses when
   it is set. It must not read the Redis key `alvoraa_password_chosen`
   (`auth.py:306-322` caches only a "yes"), and must not trust a value copied into the
   browser's document. `Cache-Control: no-store` on the response, the way
   `field_checkin._never_cache` already does.

A refusal goes through the existing `refuse(...)` call so it is attributable
(`joiner_invite.py:156-172`).

*How it is tested.* Door tests over `/api/method`, **not through the screen**, as six
principals: Guest, a joiner account, a plain staff login, a manager, HR User, HR Manager —
the first four refused, the last two allowed. One test with an **HR User narrowed to company
A by a Company User Permission**, asking for a company B submission: refused. One test that
sets `last_password_reset_date` and asserts the **very next call** refuses. One test that a
GET is refused. One test that passing a user id as an extra argument changes nothing.

*What must exist for this to be observable:* a second Company, a User Permission row on the
HR User, a submission on each company, and a promoted account on one of them. **An empty
permission result with no User Permission set is not a pass — it means the wrong fixture.**

### 181-SEC-4 · The username is read back from the database, or no login is handed over

**What must be true.** This is a silent failure in stock Frappe, and it strands the joiner.

```python
# frappe/core/doctype/user/user.py:753-757  (a104t-bench)
if self.username_exists():
    if self.user_type == "System User":
        frappe.msgprint(...); self.suggest_username()
    self.username = ""
```

For a Website User or an Employee Self Service user — which is what this account is — a
clashing username is **blanked with no error and no message**. So:

1. After the write, the code **re-reads `User.username` from the database** and builds the
   message from the stored value, never from the value it intended to write.
2. If the stored value is empty, the promotion **refuses in plain words**: no message, no
   credential handed over, and HR is told to try again. A retry generates new digits.
3. Uniqueness is judged case-insensitively (MariaDB's usual collation does this;
   `[ASSUMPTION]`, the site collation is **not checked**). The value written is lower case.
4. The username is not all digits and contains no `@`, so it cannot collide with a mobile
   number or an email in Frappe's one-query lookup (`find_by_credentials`, `user.py:841-844`,
   `limit=1`, **no ordering and no `enabled` filter** — proven).

*How it is tested.* Create a user holding the exact username the generator will produce
(seed the random digits), run the promotion, and assert: the call refuses, no message comes
back, and the response contains no credential. Then let it retry and assert the message
carries **the value now in `tabUser`**, read back in the test.

### 181-SEC-5 · The site-wide username switch is a human act, with a count taken first

**What must be true.**

1. **No code in this slice ever writes `System Settings`.** When
   `allow_login_using_user_name` is off, the promotion refuses in plain words and names the
   setting and who turns it on — the exact pattern already used for the mobile-number switch
   (`joiner_invite.py:573-584`).
2. Before the switch is turned on at any tenant, a **read-only count** is produced for that
   tenant and written down: how many enabled users already have a non-empty `username`, and
   ten examples of their shape. This exists because of §0.2: most accounts already carry an
   auto-generated first-name username, so the switch widens the front door for existing staff
   on the day it is flipped, not after a backfill.
3. The switch is turned on **per tenant, by a person, on Surbhi's word for that tenant**,
   and the value is **read back and the read-back value recorded** (DevOps OPS-10).
4. The slice ships to every tenant as code whether or not the switch is on there. The
   refusal in clause 1 is therefore the default state at any tenant that has not decided.

*How it is tested.* A unit test that no module in the slice calls
`frappe.db.set_value("System Settings", ...)` or `set_default` for that key, and a test that
with the switch off the promotion refuses and names the setting. The count in clause 2 is
evidence, not a test: it is a file kept **outside the repository**, in
`/Users/mac/hrlocal-data`, because it lists people.

### 181-SEC-6 · The lock must actually catch this account, proven over real HTTP

**What must be true.** `lock_until_password_chosen` already exists and is wired
(`hooks.py:38-42`, proven). It is the control that makes a shared password defensible. The
build must close the four ways it silently does not hold for a promoted account:

1. **`Employee.user_id` points at this account.** The gate returns early unless an Employee
   row exists with this `user_id` (`auth.py:405-407`, proven). Until it is set, the person is
   not locked at all.
2. **The Redis "has chosen" answer is cleared** for this user. `_has_chosen_own_password`
   caches a yes for ever (`auth.py:304-312`, proven), and a joiner who changed their
   stage-one password already has one.
3. **`last_password_reset_date` is cleared** in the same step, for the same reason.
4. **The joiner role is removed** in the same step, or `lock_to_the_joining_page`
   (`auth.py:618-660`) pins the new employee to the joining form for ever. Removal is
   allowed: `keep_the_joiner_role_to_the_invite` refuses *gaining* the role, never holding or
   losing it (`joiner_invite.py:346-383`, proven).
5. **The how-to says what A7 does.** If an admin ticks "Force user to reset password", the
   lock stops for everyone at that tenant and HR's state line lies. No code guard for this —
   a parallel flag of our own would have to be kept in step with Frappe for ever, which is the
   reasoning already written at `auth.py:118-131`. It goes in the HR how-to and in the review
   checklist.

**The sentence everyone must use.** The gate **fails open on error, by design**
(`auth.py:374-377, 421-430`). So the true claim is *"the portal is unusable until they choose
a password, unless the lock itself breaks"*. **Nobody may write "always".**

*How it is tested.* A test **over real HTTP**, not by calling the function. On 29 Oct the
lock passed every unit test and still broke a live tenant, because the page never sends a
path (`auth.py:286-294`). The test: promote an account; sign in with the starting password;
request a portal page — redirected; call an `/api/` method — `PermissionError`; press Back
and request another page — still redirected; change the password; both open. Plus a test
that the Redis key is empty for the account immediately after promotion.

*What must exist for this to be observable:* an `Employee` row whose `user_id` is the
promoted account. **Without it the lock returns early and the test would pass for the wrong
reason** — so the test must also assert that removing `user_id` makes it fail.

### 181-SEC-7 · The credential reaches the response and nothing else

**What must be true.** Neither the starting password nor the whole message may reach:

| Place | Why it is on this list |
|---|---|
| A log line, `frappe.log_error`, an Error Log row | Error Log is readable by System Managers and survives rotation |
| A `frappe.throw` message | Exception text lands in Error Log |
| `frappe.msgprint` or `message_log` | Copied into `_server_messages` and held longer than the call |
| A background-job argument | Redis stores job arguments. Nothing here is enqueued |
| A document field, a Comment, a Version row | `Alvoraa Joiner Submission` has `track_changes: 1` (**proven**, its JSON) and `User` has `track_changes: 1` (**proven**, `user.json`), so a stored field **would** be versioned |
| The URL or a GET | The only argument is the submission name, in a POST body |
| A browser or proxy cache | `no-store`, per 181-SEC-3 clause 5 |
| The repository, including the slice documents and the committed prototype | 181-SEC-1 |

**One Frappe behaviour to check rather than assume, and it looks safe.** `new_password` is
cleared in `validate` before the document is written (`user.py:214-216`, proven), and
`version.get_diff` does **not** skip Password fieldtypes (`version.py:138-140`, proven) — so
the clearing is the only thing keeping the value out of a Version row. A build that sets the
password by any other route must prove the same thing again.

**One outbound email that nobody asked for.** `set_new_password` sends a "Security Alert:
Your password has been changed" mail whenever a default outgoing Email Account exists
(`user.py:386-399`, proven). It carries **no password** (proven: the body is a fixed
sentence). It would be addressed to `joiner-<hash>@joiner.invalid`, a reserved
non-resolving domain (`joiner_invite.py:93`, proven), so it can only hard-bounce. Keep it out
by setting the password at insert time or with the password policy path that does not
notify, and assert no Email Queue row is created by a promotion.

*How it is tested.* After one promotion and one message view, assert: no Error Log row and no
Email Queue row was created by the call; `_server_messages` is empty; no Version row for the
submission or the user contains the value; the submission's fields do not contain it; and the
value appears in exactly one place in the response. A grep test over the two modules for
`logger(`, `log_error(`, `msgprint(` and `throw(` calls that take the message variable.

### 181-SEC-8 · One audit row per handover, and the state line is the detection

**What must be true.**

1. **One row per promotion** and **one row per message view**, on the existing
   `Alvoraa Photo Access Log` — two new values in its existing `source` Select, for example
   "Joiner login handed over" and "Joiner login message shown". No new doctype, no new table,
   no new log pipeline. The precedent and the insert already exist
   (`_write_joiner_row`, `joiner_invite.py:879-903`).
2. **No per-day dedupe.** Every view is a separate disclosure of a live credential, and the
   sibling writers' once-a-day rule must not be copied here — the reasoning is already in that
   docstring.
3. The row carries the submission, the actor, the time and the company. **Never the
   credential.** The company is what lets the existing `photo_log_query_conditions` keep one
   company's HR out of another's rows.
4. **The audit is the row, not the logger line.** See §0.3 item 1: `.info()` is discarded at
   ERROR level. A `frappe.logger("alvoraa").info(...)` line may be kept for a developer, but
   nothing may claim it is an audit trail.
5. **The three-state line on HR's form stays, all three states.** It is the only way a human
   notices abuse case A1 — a joiner who says "I never signed in" against a line that says they
   did. If the middle state is dropped for cost (DevOps OPS-19), the slice's only detection
   goes with it, and that must be said out loud rather than discovered later.

*How it is tested.* After a promotion and two message views: exactly three rows, with the
right `source` values, the right actor and no credential in any field; an HR Manager of
company B cannot list company A's rows. One test that reads the row back **a year's worth of
columns** — enough to answer "who gave this person their login, and when" in a grievance.

---

## 7. Privacy requirements

### 181-PRIV-1 · The username: a name on a unique, globally searchable field

**What must be true.** The username is classified **Internal — weakly identifying**: it is
the person's own name, it is not a secret, and it is the thing they type to sign in. Purpose:
signing in. Retention: the life of the account, with no separate clock.

1. **No new surface shows it.** The only places it appears are the handover message, the
   `User` record itself, and Frappe's own user list and global search — which need `read` on
   `User`, and that is **System Manager only** (**proven**, `user.json` permission rows). No
   report, no list view, no export and no notification is added that carries it.
2. The endpoint that returns the message **does** disclose a `User` field to an HR person who
   holds no read on `User`. That is deliberate — HR has to hand it over — and it is bounded to
   **one row, named by a submission the caller can already read**, which is what 181-SEC-3
   enforces. It is recorded here as a widening rather than left to be noticed at review.
3. **`in_global_search: 1` is not a new leak, and here is the honest reason:** it was already
   1 before this slice (**proven**, `user.json`), Frappe's global search applies the reader's
   own permissions, and read on `User` is System Manager only. **Not checked:** whether
   `username` is one of the `User` doctype's link-search fields, which would make it visible
   through a Link field lookup to anyone with `Desk User: select`. One grep settles it and the
   engineer should do it.
4. **Correction to the record:** 079-SEC-1 clause 4 promised "nothing HR typed is in it". That
   is true of the login **email** and already false of the **username**, which stock Frappe
   fills from the first name (§0.3 item 2). The questionnaire answers and the data inventory
   must say the username carries the name. Surbhi accepted a name-based login on 16 Dec; this
   is only about not claiming otherwise.

*How it is tested.* A test asserting the promoted user's username equals the generated value
in `tabUser`; a static test that no new report, list field, export column or notification
template in the diff references `username`; the link-search grep in clause 3.

### 181-PRIV-2 · The message is built, shown and forgotten

**What must be true.** The message exists only as the value of a call. It is **not** stored
on the submission, not on the User, not in a Comment, not in a Version row, not in a File,
not in a Notification, not in the browser's local storage, and not in any cache. "Show login
message" **rebuilds** it from the stored username and the configured starting password.

This is also what keeps the endpoint small, and it is why the message can be shown many
times without a second copy existing anywhere.

**One promise that changes, and should be written down rather than tripped over at review:**
`make_sign_in`'s docstring says the password "comes back once" (`joiner_invite.py:521-524`).
For this slice it comes back many times, which is consistent with a value that is a shared
constant rather than a per-person secret. Update that comment in the same change, or the next
reader will read a leak where there is none.

*How it is tested.* After a promotion and a view: no Version row, Comment, File, Notification
or field on either document contains any part of the message; a second view returns a string
equal to the first, built from a fresh read.

### 181-PRIV-3 · Minimisation: the message carries four values and a name

**What must be true.** The message is built from one fixed template with a fixed, named set
of substitutions: **first name, username, the starting password, the site address, and the HR
contact** (name and number, left out when the tenant has not set one). It must **not** carry
the employee id, designation, branch, department, date of joining, mobile number, personal
email, salary, any document detail, or the submission reference.

The reason is abuse case A5: this string is going to be pasted by hand into a consumer
messenger. Whatever is in it is what a wrong recipient gets.

*How it is tested.* One test builds the message for a submission whose record carries all of
those fields populated, and asserts **by field value** that none of them appears in the
string. Written from the submission's field list rather than a hand-written list, so a field
added later cannot escape it — the same shape as 082-SEC-1's payload test.

### 181-PRIV-4 · A credential that leaves the product, and what we do when it goes wrong

**What must be true.**

1. **We state plainly, in the HR how-to, that the message carries a live login** and that a
   message sent to the wrong number is a security incident to be reported inside the hour,
   not a mistake to be quietly resent.
2. A misdirected message, or a joiner who says someone else had already set their password,
   is treated as a **candidate personal data breach**: both clocks start — **CERT-In's 6
   hours from awareness** (unauthorised access) and **DPDP's intimation plus the 72-hour
   report**. The affected-record query is "this submission, this user, this employee", which
   the audit rows in 181-SEC-8 make answerable.
3. **No new tooling.** The existing breach route is the route. This requirement is a named
   trigger and a named query, not a workbench.
4. We make **no claim** that we can evidence delivery. WhatsApp is outside our logs, by
   design. Saying so is part of the control.

*How it is tested.* Not by code. By one tabletop run before this ships to a second tenant:
somebody says "HR sent it to the wrong number", and the on-call person produces the audit
rows, the affected account and the two clocks. A runbook that has never been exercised is a
document, not a capability.

### 181-PRIV-5 · Retention: what outlives what

**What must be true.**

1. The promoted account **outlives** the joiner submission. The nightly erase leaves a shell
   of the submission; the `User` and the `Employee` are the employment record from then on,
   under whatever clock the employment record already has. Nothing in this slice adds a clock
   or removes one.
2. The audit rows are kept **indefinitely**, which is the existing decision of 19 Nov 2026
   recorded at `joiner_invite.py:881-886`, taken knowing counsel's 18 Sep 2026 position
   against indefinite retention of personal data. This slice adds rows of the same kind to the
   same table and inherits that decision rather than making a new one.
3. **Legal hold is untouched.** This slice deletes nothing and purges nothing.
4. **Inherited, named, not fixed here:** ERPNext does not disable a leaver's login. Before
   this slice the joiner account was closed at hiring; now it becomes an ordinary employee
   login, and leaver handling for it is exactly as weak or as strong as it already is for every
   other employee at that tenant. This slice does not make it worse and must not claim to make
   it better.

*How it is tested.* A test that the nightly erase of a linked submission leaves the promoted
`User` enabled and the audit rows intact.

---

## 8. What this reverses, and what must be rewritten in the same change

| Reversed | Where it is written today | What replaces it |
|---|---|---|
| **079-SEC-2:** one credential per person, from the server, never reused, shown once | `docs/slices/079-pre-onboarding/01c-...` | One shared value for everybody, shown many times, bounded by the lock. A deliberate reversal, accepted by Surbhi on 16 Dec, and the reason 181-SEC-1 and 181-SEC-6 are not optional |
| **079-SEC-5 / `end_the_sign_in`:** "The account is closed, never promoted" | `joiner_invite.py:681-684` | Promoted on the link move only. The other four endings still close it. **The docstring must be rewritten in the same commit**, or the next engineer is told the opposite of the truth |
| **082-SEC-1:** no date of any kind in the prefill payload | `joiner_to_employee.py:10-16` and `docs/slices/082-.../01c-...:182` | Today's date only, which creates no past days and so cannot trigger the Absent backfill. **The blue warning on the joiner form stays, and the field help line is added.** The payload test must be narrowed deliberately — not deleted — so a `date_of_birth` or a back-dated value still fails it |
| **The two sentences on HR's screen** — "their joiner sign-in is closed" | `alvoraa_joiner_submission.js:275-277, :313` | Rewritten, as `01b` §0 item 4 already says. Wrong words about access, on the screen that creates the access, is a P1 of its own |

**Not reversed, and it must stay:** 082-SEC-6, the confirm step that reads the person's name
back before anything is written. The prefill in the link dialog must not remove the
confirmation — linking the wrong Employee is terminal, and now it also hands that wrong
person's login to somebody.

---

## 9. ⚠ DECISION — what Surbhi must decide, not the team

### ⚠ DECISION 1 — Where the starting password lives. **This blocks the build.**

- **Context:** the repository is public (proven, §0.1). The brief plans the value as a code
  literal.
- **Conflict:** publishing it makes the username the only remaining secret, for every new
  employee at every tenant, for ever, and git history cannot be cleaned retroactively.
- **Who is affected:** every joiner promoted at every tenant from the day it ships.
- **Options:** (a) **one configured value per tenant**, read at promotion, refusing in words
  when unset — my recommendation, one settings key beside four that already exist; (b) a code
  literal, with the consequence written on the status page.
- **Risk if it waits:** none, if it is decided before the first commit. Very high after,
  because the value cannot be unpublished.
- **Fail-closed default I will apply meanwhile:** 181-SEC-1 as written — configured value,
  refuse when unset.

### ⚠ DECISION 2 — Turning on `allow_login_using_user_name`, per tenant

- **Context:** it is one switch per site and it applies to every user there. §0.2 shows most
  accounts **already** carry an auto-generated first-name username, so the widening is
  immediate and does not wait for a backfill. DevOps' note said otherwise; that note is
  corrected here.
- **Conflict:** the feature does not work at a tenant without it; turning it on changes the
  front door for HR, System Managers and every employee at that tenant.
- **Who is affected:** everyone at that tenant. At DTC, about 585 accounts per the project
  notes (**not re-counted**).
- **Options:** (a) on, per tenant, after the count in 181-SEC-5 clause 2; (b) off, and the
  slice refuses in plain words there, which is also the shipping default.
- **Risk if it waits:** none. The code is safe with the switch off.

### ⚠ DECISION 3 — May an HR User hand over a credential, or only an HR Manager?

- **Context:** `make_sign_in` already lets HR User create a joiner sign-in
  (`HR_ROLES_WIDE`, `joiner_invite.py:83`), and the export and the purge are HR Manager only.
- **Why it matters:** this endpoint hands over a working login to a named person, which is
  closer to the export than to the invite.
- **My reading:** keep `HR_ROLES_WIDE`, because narrowing it invents a new privileged group
  for no named threat, and HR User can already create the account. But the choice is hers,
  not mine, because it is about who in her customers' HR teams should hold this.
- **Fail-closed default meanwhile:** `HR_ROLES_WIDE`, as 181-SEC-3 clause 2 is written.

### ⚠ DECISION 4 — Recorded, not re-opened: unused logins never expire

Settled by Surbhi on 16 Dec 2026. **I am not re-proposing an expiry**, and no agent should.
It is carried into §14 as residual risk R1 with her name and that date, because the process
requires an accepted risk to have an owner — not because the decision is in doubt.

---

## 10. Questions for counsel

Each one names the decision it blocks. I am not a lawyer and I have given no legal reading
of my own.

**Q1 (must know, blocks the handover design).** Our customer, as employer, will set the same
known starting password on every new employee's account and hand it over by WhatsApp. The
person is blocked from using the app until they change it, and the block fails open on an
error. Is that a *reasonable security safeguard* within DPDP s.8(5)? If not, what is the
smallest change that makes it one — a per-person generated password, an expiry on the unused
login, or something else? *What it blocks:* whether the slice ships in this shape at all.
*Context counsel needs:* the login is the person's name plus four random digits, the tenant
login domain has no mailbox so nothing can be emailed, and no unused login expires.

**Q2 (should know, blocks the incident wording).** If HR pastes the message into the wrong
WhatsApp chat, a third party holds a working login to a named employee's HR record until it
is changed. Is that a *personal data breach* requiring intimation to the Data Principal and
the Board under DPDP, and is it *unauthorised access* for CERT-In's 6-hour clock, before any
evidence that the recipient used it? *What it blocks:* the trigger wording in 181-PRIV-4 and
the HR how-to. *Our working assumption meanwhile, which is the stricter one:* yes to both,
and both clocks start at the moment HR says "I sent it to the wrong number".

**Q3 (nice to know).** The audit rows naming an HR user are kept indefinitely by Surbhi's
decision of 19 Nov 2026, against counsel's 18 Sep 2026 position. This slice adds more rows of
the same kind. Does the added volume change counsel's view, or does the existing answer
stand? *Blocks nothing; it keeps a known disagreement visible.*

---

## 11. Worries — things I cannot yet write as a finding

These are not requirements. They are concerns I could not state as *this actor, in this
state, calling this path, sees this data.*

1. **Log noise that trains people to ignore the log.** After promotion the submission is
   terminal and the account stays enabled, so a joiner typing their old mobile number hits
   `_the_sign_in_hr_made_for` branch 4 — refuse and write a security line (`auth.py:780-783`).
   Benign, once per curious joiner. The smallest fix is to treat "Made an employee" as
   "resolve to nothing, quietly". **It fails closed today**, so this is tidiness, not a hole.
   **P4.**
2. **Does the Employee Self Service user type open anything the joiner should not see?** The
   brief says every existing staff account is a System User, so this type is new ground here.
   I did not enumerate what it grants. One sign-in as that type, opening the portal Home and
   the desk, settles it. **P2 for the engineer, named in the brief already.**
3. **Our custom login page may refuse a username.** `www/alvoraa_login.py:76` reads the
   mobile-number setting for its own form (DevOps OPS-13). I did not read the page script. If
   it refuses, the whole handover fails at the door and nothing above matters.
4. **Password-strength refusal on a live tenant.** The strength check runs on the User-doc
   path unless `flags.ignore_password_policy` is set (`user.py:760-762`, proven). The value
   scored 4 of 4 on one local bench; **no live tenant's `minimum_password_score` was read.**
   If a tenant refuses it, the promotion must fail loudly rather than quietly skip the policy.
   Do not set `ignore_password_policy` to make it pass.
5. **Shared or second-hand phones.** A WhatsApp message with a working login sits on the
   joiner's phone until they delete it, and in whatever backs that phone up. There is no
   control available to us. It belongs in the HR how-to as a sentence, not as a feature.

---

## 12. What I could not check, and what I would need

| Not checked | What would settle it |
|---|---|
| Any live tenant's System Settings — `minimum_password_score`, `allow_consecutive_login_attempts`, `allow_login_after_fail`, `force_user_to_reset_password`, `allow_login_using_user_name` | One read-only query per tenant, run by someone with access, in the switch-on dry run of 181-SEC-5 |
| Whether any tenant has set Company User Permissions on its HR logins | The same dry run. Until then, abuse case A3 is open at any tenant that has not |
| Whether a promoted joiner's username really is pre-filled by Frappe today (§0.3 item 2) | One `make_sign_in` on a bench, then read `User.username`. *Inference* until then |
| Whether `username` is a link-search field on `User` | One grep of `User`'s search fields (181-PRIV-1 clause 3) |
| Production's `common_site_config.json` log level | Nothing — I will not read production. The claim stands as "proven in the local bench, inferred for production" |
| Any permission behaviour as any role on any site | The door tests in 181-SEC-3. **I ran none.** Every access sentence above is read from permission rows and code |

---

## 13. Subtract pass

**Removed from my own first draft:** a separate login-handover audit DocType (the existing
access log takes two new Select values); a per-view dedupe rule (wrong here, and it would
have hidden repeat disclosures); a new alert on failed sign-ins (no named obligation, and
nobody would operate it); a requirement that the username avoid dictionary words (invented,
no threat behind it); a requirement to notify the joiner that their name is now a login id
(the notice is the employer's words, and this adds nothing they do not see); a proposed
expiry on unused logins (her decision of 16 Dec — removed, not re-argued); and a second
narrower role group for the message endpoint (turned into ⚠ DECISION 3 instead of being
imposed).

**Kept, and each one fails something real without it:** eight SEC items and five PRIV items,
every one tied to a named abuse case or a named obligation.

**Not removed:** nothing else. The list is as short as I can make it and still have the
controls match the threats in §1.

---

## 14. Residual risk

| # | Risk | Severity | Owner | Accepted on |
|---|---|---|---|---|
| **R1** | Between HR pressing the button and the joiner's first sign-in, anyone who guesses the username and knows the starting password can take the account and lock the real joiner out. **No expiry, so the window has no end.** | **High** | **Surbhi** | **16 Dec 2026**, explained in plain words and chosen knowingly. Recorded, not re-proposed |
| **R2** | The password lock fails open on error, by design. A broken lock is a working shared password. | Medium | `hrms-fullstack-engineer` (the real-HTTP test in 181-SEC-6 is the mitigation) | Open — accept at the strategy gate |
| **R3** | "Force user to reset password" in System Settings silently ends the lock tenant-wide and makes HR's state line say green when it is not (A7). | Medium | `hrms-devops-engineer` — the HR how-to and the release checklist | Open |
| **R4** | At a tenant with no Company User Permissions, any HR login can read every joiner row, and after this slice that row yields a live credential. **Predates this slice.** | Medium | Surbhi, per tenant, after the dry-run count | Open |
| **R5** | The credential leaves the product over WhatsApp. We cannot evidence delivery, and a wrong number is only discovered when somebody says so. | Medium | Surbhi, pending counsel Q1 and Q2 | Open |
| **R6** | The starting password published in a public repository, if ⚠ DECISION 1 goes that way. | **High, and irreversible** | Surbhi | **Not accepted. Not decided.** Must be settled before the first commit |

**Debt label for what this slice knowingly leaves behind:** R1 is an **intentional
trade-off**, named and dated. R3 and R4 are **temporary debt** — R3 is removed by a test that
fails when the date is stamped, R4 by the per-tenant User Permission count. **R6 is dangerous
debt and is not allowed to sit quietly in this table**: it is ⚠ DECISION 1 and it is the first
thing in this document.

---

**Date of this assessment: 16 December 2026.** Re-verify the obligations in §4 before any
customer questionnaire quotes them; the CERT-In row rests on secondary sources read today and
on a baseline entry that is 114 days old.
