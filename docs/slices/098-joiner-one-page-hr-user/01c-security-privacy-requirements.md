---
slice: 098-joiner-one-page-hr-user
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-06
status: draft - for the business analyst to trace into acceptance criteria
risk tier: 1 (a permission widening; a login can be created; identity documents)
inputs: [01-product-brief.md, 01b-ux-design.md (all, incl. §14 and §15), 07-devops-inputs.md §1 and §2, prototype v2, security-compliance-baseline.md, compliance-feature-map.md, 082-joiner-to-employee/01c, alv-318-joiner-role-lockout/]
read: shared checkout /Users/mac/hr-app, branch dev, commit 54218858. Frappe v16.35.0 and ERPNext read read-only inside the throwaway container `alv097a-bench` (NOT hrlocal-bench, NOT dev, NOT production). Nothing was changed, started, migrated or deployed. No tenant data was read.
---

# 098 - Security and privacy requirements

## 0. Read this first

**Bad news first, in bold. Four things.**

1. **The widening as the brief describes it would hand Export and Purge to every HR
   User, and nobody has noticed.** The brief says to change `HR_ROLES` at
   `joiner_invite.py:78`. That one tuple is the *only* gate on **five** endpoints, and
   two of them are the ones Surbhi decided must stay with HR Manager. **Verified in
   code:** `export_submission` calls `_require_hr()` at `joiner_invite.py:770` and
   `purge_submission` calls it at `joiner_invite.py:895`; `_require_hr` reads
   `HR_ROLES` at `joiner_invite.py:154-156`. Changing the tuple widens all five at
   once. **This is the single most important sentence in this document** - see SEC-1.
   This is a **P1** on the design as written, not a defect in shipped code.

2. **"Export stays HR Manager only" is true of the joiner form and false of the
   workforce.** **Verified by reading ERPNext's own `employee.json` in
   `alv097a-bench`:** HR User ships with `read/create/write/delete/export = 1` on
   `Employee` at permlevel 0, and **nothing in our apps takes `export` away from HR
   User** (`employee_field_rights.py:176-179` removes `share` and `export` from
   `Employee Self Service` only). So an HR User can already export every employee's
   personal details, including both emergency contacts. **No questionnaire answer may
   say "an HR User cannot export personal data."** The honest sentence is in §9.

3. **Every joiner audit line in this feature writes nowhere.** All 25
   `frappe.logger("alvoraa")` calls in these two apps are at `.info()`, and only the
   **`"security"`** logger has its level raised (`hrms/alvoraa_hr_core/access.py:64-65`).
   The `"alvoraa"` logger has no such raise anywhere in either app
   (`grep -rn "setLevel"` across `hrms` and `alvoraa_portal`, excluding tests, returns
   exactly that one line). Frappe's default level is `ERROR` off a dev server. So
   "joiner sign-in made by \<user\>", "joiner submission exported", "joiner submission
   purged" and "joiner linked to an employee" are **discarded before they reach a
   file**. The existing test at `test_joiner_079.py:764-790` forces the level up and
   says so in its own comment. Do not write an audit requirement that rests on those
   lines - see PRIV-3.

4. **Removing the "bring it on day one" button does not create the hard stop, and I
   verified the hole the coordinator described.** `what_is_still_needed` at
   `joiner_public.py:496-499` does `if d["name"] in promised or d["name"] in sent:
   continue`, and `submit_invite` at `joiner_public.py:415` still takes `bringing=None`
   and writes it at `:430-435`. A crafted POST with `bringing` set still sends the
   form with no document at all. **And there is a second hole nobody has named:**
   "which document type is held" is decided by a **substring** match on the stored
   file name (`_sent_types`, `joiner_public.py:250-252`:
   `any(d["name"] in name for name in names)`). One document can satisfy another
   type's hard stop, and a replace-on-retake keyed the same way can delete the wrong
   person's wrong file. See SEC-6 and SEC-7.

**I approve nothing and I decide no point of law.** I am not a lawyer. Where counsel's
words appear below they are quoted with their date and marked as counsel's.

**I did not write the brief or the design, and I did not specify this slice.** Nothing
here is me reviewing my own work.

---

## 1. Threat model in four lines

**1 · Who would want this data, and what is the cheapest way to get it?**
Not an outsider. The row holds one candidate's name, mobile, personal email, home
address, two emergency contacts, and photographs of their identity cards. The cheapest
route is **a colleague who already has a Desk login**. Today that needs HR Manager.
After this slice it needs HR User - a role one tenant admin tick away, and a role DTC's
one-person HR team may well already hold (brief open question 6, **not checked**: I
cannot see which role DTC's staff hold without touching production, and I will not).
Second cheapest: the joiner's own sign-in, which is a `Website User` with a password
an HR User can now mint.

**2 · What is the blast radius of one mistake?**
**One tenant, every candidate in it.** The submission list is not row-scoped to the
inviting HR user - `_the_submission` (`joiner_to_employee.py:56-79`) relies on Frappe's
own `has_permission` with the document, so a User Permission would narrow it, but
nothing in this feature *creates* one. No cross-tenant path: every endpoint resolves
its row from `frappe.session.user` or from an argument checked against the caller's
rights, within one site. **A role widening is the top of this slice's scale**; it is
below cross-tenant and above everything else in the priority order.

**3 · What does this make possible that was impossible before?**
Four new things for an HR User: **mint a login** (a `User` row created with
`ignore_permissions=True` at `joiner_invite.py:603`, with the password returned once in
the response), **write the submission row** (so also set or clear `legal_hold`), **link
an Employee**, **cancel an invite**. Two things it must *not* make possible: export and
purge. One thing it takes away from the joiner: the "I will bring it on my first day"
escape. **No new personal data is collected** - see PRIV-1.

**4 · How would we find out?**
**We would not, and that is the gap.** Per §0 item 3 the log lines are discarded. What
survives in the database is: `Alvoraa Joiner Submission.invited_by` (default `__user`,
`read_only: 1`, `reqd: 1`, and it survives erasure - read in the DocType JSON), the
`Version` rows from HR's own Desk edits (`track_changes: 1`), and `User.owner` on the
joiner login - **which is deleted when the row is erased**
(`_delete_the_sign_in`, `delete_permanently=True`). So after a retention erase there is
no record at all of who minted that login. Exports and purges *are* durably recorded, in
`Alvoraa Photo Access Log`, and the export refuses if the row cannot be written
(`log_an_export`, `joiner_invite.py:794-840`). That mechanism is the model; PRIV-3 asks
for one more row.

---

## 2. Data inventory - what is new

**Nothing new is collected. I agree with the coordinator.** Verified in code:

- The stored allow-list is `_write_the_allow_list` (`joiner_public.py:383-406`). It
  writes `full_name` plus the columns in `COLUMN_FOR_TICK` for ticks the organisation
  has enabled, trimmed and truncated to 500 characters (140 for the name), **and
  nothing else**. This slice does not add a key to it.
- The three second-emergency-contact columns already exist on `Employee` and on the
  submission (ALV-495, `3ac90381`, on dev and main). This slice renames two **labels**.
- `_LABELS` (`joiner_public.py:518+`) gains three entries. A label is not a field.
- The file cap moves 6 → 12. That is a **volume** change, not a new category.

| Thing | Sensitivity class | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Nothing new | - | - | - | - |
| *(changed)* uploaded identity documents, up to **12** instead of 6, 20 MB total | **statutory-id** (feature map C1/C3) | HR verifying who this person is | `alvoraa_joiner_document_days`, shipped default **45**, range 30-60 | HR Manager, **and now HR User** (read already was theirs) |
| *(changed, no new data)* the submission row | **sensitive** | pre-hire record | `alvoraa_joiner_not_hired_days` 180 / backstop 90 | as above |
| *(new label only)* "Second contact: …" | - | - | - | - |

**Correction to the brief, and it is in our favour.** The brief and
`memory/joiner-retention-180-45.md` both say "code and DTC still 30". **The code is no
longer 30.** `settings.py:223` ships `"alvoraa_joiner_document_days": 45` and
`joiner_housekeeping.py:215` reads `_days("alvoraa_joiner_document_days", 45)`. The
record clock is 180 at `settings.py:133`. **What I could not check** is the value stored
in each tenant's own `DefaultValue` table - memory says DTC is set to 30 - because that
needs a production read and I will not do one. See PRIV-4.

---

## 3. Access intent, including who must NOT see what

This is the table the business analyst builds the permission matrix from. **Every row
below is an intent, not a claim about shipped code.**

| Capability | HR User (after) | HR Manager | System Manager | Joiner | Everyone else |
|---|---|---|---|---|---|
| Create a submission row (`create` on the DocType) | **Yes** | Yes | Yes | No | **No** |
| Read a submission (already theirs today) | Yes | Yes | Yes | own row only, via `_mine()` | **No** |
| Write a submission (`write`) - needed for *Link the employee record* | **Yes, new** | Yes | Yes | No | **No** |
| Mint the sign-in (`make_sign_in`) | **Yes, new** | Yes | Yes | No | **No** |
| Cancel / invite again (`cancel_invite`) | **Yes, new** | Yes | Yes | No | **No** |
| Prefill an Employee (`details_for_a_new_employee`) | **already possible today** - see note | Yes | Yes | No | No |
| Link the Employee (`link_the_employee`) | **Yes, new** (needs `write`) | Yes | Yes | No | **No** |
| `joiner_counts` | **Yes** (Surbhi's Decision 1) | Yes | Yes | No | **No** |
| **Export (`export_submission`)** | **NO** | Yes | Yes | No | **No** |
| **Purge (`purge_submission`)** | **NO** | Yes | Yes | No | **No** |
| **Report / Export the list from Desk** | **NO** | **NO** | Yes | No | **No** |
| **Delete a submission row** | **NO** | **NO** | Yes | No | **No** |
| Set or clear `legal_hold` | **see SEC-5 - open** | Yes | Yes | No | **No** |

**Note on the prefill, and it corrects the brief's framing.**
`details_for_a_new_employee` carries **no role check at all**. It needs `create` on
`Employee` and `read` on the submission (`joiner_to_employee.py:124-126`). HR User holds
both **today** (ERPNext ships HR User `create: 1` on `Employee`; the submission JSON
gives HR User `read: 1`). So an HR User can already read a candidate's address through
that endpoint. **This slice does not create that capability and must not be credited
with removing it.** The brief's kill criterion ("can an HR User save the prefilled
Employee?") is therefore about Frappe's own `Employee` permlevel rows at the tenant, not
about this endpoint.

---

## 4. Obligations engaged

| Obligation | What it touches here | Source and the date I checked |
|---|---|---|
| **DPDP Act 2023 + Rules 2025** - notice, purpose limitation, storage limitation, erasure, reasonable safeguards | the whole joiner form | Baseline §2. **Verified 24 Aug 2026, phase dates re-checked 23 Nov 2026.** Fresh |
| **CERT-In Directions, 28 Apr 2022** - 6-hour incident report; 180-day ICT log retention in India | a widened role is a bigger blast radius for one breach; and §0 item 3 means we hold *no* readable log of who minted a login | Baseline §3 says **verified 24 Aug 2026 - that is 104 days ago and therefore STALE by my own 90-day rule.** I re-checked it today, 6 Dec 2026, against reputable secondary sources (Nishith Desai, Trilegal, Linklaters, Khaitan). **No amendment to the 6-hour window or the logging duty was found.** I did **not** read the CERT-In primary page. ⚠ counsel to confirm; the baseline row needs its date moved and I have not edited that file (see §10) |
| **Counsel, 31 Oct 2026, on the joiner form** - two clocks; Aadhaar must be voluntary and alternative IDs accepted; Aadhaar masked to 8 digits on the image; log every export | PRIV-5, PRIV-4, PRIV-3 | `memory/legal-joiner-form-rules-2026-10.md`. **Oral advice, recorded by Surbhi.** Quoted, never paraphrased, below |
| **Counsel, 18 Sep 2026** - indefinite retention of personal data is not acceptable | the audit rows Surbhi chose to keep for ever (19 Nov 2026) | `memory/legal-retention-rules-2026-09.md`. Already a recorded, named, dated acceptance - not re-opened here |
| **082-SEC-6** - the link step names the person before it merges | Decision 5 keeps the Link step manual, so 082-SEC-6 survives untouched. **Any later auto-link re-opens it** | `docs/slices/082-joiner-to-employee/01c:279-287` |
| **082-PRIV-1 / 082-PRIV-2** - who can read an `Employee`; the retention answer for a moved document | **Not engaged.** Ask 7 is explicitly out of this slice, and `joiner_to_employee.py` still moves no file | `082/01c:291, :329` |
| Feature map **B3** (permission matrix as data), **B4** (`ignore_permissions` register), **C1/C3** (masking, document vault) | SEC-2, SEC-3, PRIV-5 | `compliance-feature-map.md` - **every Status cell in that file is still `?`**; this slice does not change that |

---

## 5. Abuse cases

Each one is written as *this actor, in this state, calling this path, sees this data*.
Anything I cannot write that way is in §8 (worries), not here.

| # | Actor and state | Path | What they get | Requirement |
|---|---|---|---|---|
| **A1** | **A curious HR User** at a tenant where somebody changed one tuple | `POST /api/method/alvoraa_portal.joiner_invite.export_submission` with any `submission` | A JSON file with one candidate's name, mobile, personal email, home address, both emergency contacts and the list of their identity files. **One call per candidate, no rate limit on that endpoint** (no `@_limited` on `joiner_invite.py:755`) | **SEC-1** |
| **A2** | **The same HR User** | `purge_submission` | Irreversible deletion of a candidate's record and every identity file, `force=True`, **ignoring legal hold** (`joiner_invite.py:886-901`) | **SEC-1** |
| **A3** | **An HR User who now holds `write`** | Desk, or `frappe.client.set_value` on `legal_hold` | Either keeps a record past its clock (`joiner_housekeeping.py:90` filters `legal_hold = 0`), or clears a hold somebody set to preserve evidence for a grievance | **SEC-5** |
| **A4** | **A scripted joiner session** (a real invited candidate, or whoever has their password) | `POST submit_invite` with `bringing: ["Aadhaar card"]` and no file | The form sends with **no** mandatory document. The hard stop Surbhi decided does not exist | **SEC-6** |
| **A5** | **The same joiner** at a tenant with two type names where one contains the other (e.g. "PAN" and "PAN card") | upload one file for "PAN card", then `submit_invite` | **`_sent_types` reports BOTH types as sent** (`joiner_public.py:250-252`, substring match). The hard stop passes on a document that was never sent | **SEC-7** |
| **A6** | **The same joiner**, after replace-on-retake ships keyed the same way | re-send "PAN" | The replace deletes the file belonging to "PAN card". **An identity document is destroyed with no record** | **SEC-7, SEC-8** |
| **A7** | **An over-scoped HR User** who makes the Employee record | Desk list view → Export on `Employee` | Every employee's personal details **and both emergency contacts**, because HR User keeps `export: 1` on `Employee` at permlevel 0 and the six emergency fields are on `SELF_EDITABLE` → level 0 (`employee_field_rights.py:77-85`). **Pre-existing and live; not created here** | **PRIV-7** (finding against the live feature) |
| **A8** | **A departing HR User** with a valid session on their last day | any of the five endpoints | Everything above. Frappe does not disable a leaver's login, and nothing in this feature checks `Employee.status = "Active"` | **SEC-2's enumeration** - noted, not solved here; it is the tenant's offboarding |
| **A9** | **A guest** on the public page | `/joining` | Nothing. `_mine()` throws for Guest (`joiner_public.py:132-134`), the form must be switched on, and the row is resolved from `frappe.session.user` with **no row-selecting argument in the module** - the docstring's claim, and a static test asserts it. **Verified in code.** | **SEC-10** keeps it that way |
| **A10** | **Any site** that cross-posts to our joiner endpoints | a form on another origin | Nothing, **if** every new call goes through `post()` (`joining.html:385-401`, which sends `X-Frappe-CSRF-Token`). A `navigator.sendBeacon` leave-page save would send **no** CSRF header and quietly undo ALV-343 | **SEC-10** |
| **A11** | **A joiner on a bad line** | 41 `save_draft` calls in an hour | Locked out of saving for up to an hour, and the design's 5/15/30 s retries burn three more refused calls (DevOps OPS-4). **A denial of service against the candidate, by us** | **SEC-12** |

---

## 6. Numbered requirements

Every one says what must be true and **how it will be tested**. The analyst must trace
each to an acceptance criterion.

### Security

---

#### SEC-1 · The widening must not travel through `HR_ROLES`. Export, Purge and Counts get their own checks. **P1**

**What must be true.** After this slice, `export_submission` and `purge_submission`
refuse an HR User who holds no other role. `make_sign_in`, `cancel_invite` and
`joiner_counts` accept an HR User.

The constant `HR_ROLES = ("HR Manager", "System Manager")` at `joiner_invite.py:78` is
read by `_require_hr()` (`:151-157`), which gates **five** endpoints:
`make_sign_in` (`:515`), `cancel_invite` (`:636`), `export_submission` (`:770`),
`purge_submission` (`:895`), and - by import - `joiner_counts`
(`joiner_housekeeping.py:374-376`). **Verified in code, every line read.**

The smallest correct shape, and the one I recommend: **leave `HR_ROLES` exactly as it
is** and add a second, wider tuple for the three endpoints that widen. Then the
narrower name keeps guarding the two dangerous calls, and the diff shows which
endpoints moved. The opposite shape - widen `HR_ROLES` and add a narrow check in two
places - fails closed in the wrong direction: a sixth endpoint added later would
silently inherit the wide tuple.

Whichever shape the engineer picks, the refusal must go through
`hrms.alvoraa_hr_core.access.refuse` as `_require_hr` already does, so it reaches the
**`"security"`** logger, which *is* level-raised (`access.py:64-65`) - unlike the
`"alvoraa"` logger.

**One small audit defect to fix while in there.** `_require_hr` hard-codes its refusal
as `f"{ENDPOINT}.make_sign_in"` (`joiner_invite.py:157`). So a refused **export** or
**purge** is recorded in the security log as a refused *make_sign_in*. With five
endpoints behind one helper that was already wrong; after this slice it would make the
only record of "somebody tried to export a candidate" name the wrong call. Pass the
endpoint in, or give each endpoint its own check.

*How it is tested.* A table test over **all five** endpoint names, each called as a real
HR User and as a real HR Manager, asserting the exact outcome per cell - ten
assertions, not two. Plus a **static** test that fails if `_require_hr` ever becomes the
gate on `export_submission` or `purge_submission` again (read the source, find the
call sites, assert the set). The table must be driven by a list of endpoint names, so a
sixth endpoint added without a row makes the test fail. **The test must be shown
failing before it is trusted** (CLAUDE.md §0 habit 5): revert the role split, watch the
export test go red, restore.

---

#### SEC-2 · The new permission is exactly the flags Decision 1 needs, and nothing drifts in beside them. **P1**

**What must be true.** On `Alvoraa Joiner Submission`, the HR User row holds
`read`, `write`, `create` and **nothing else**. Specifically `export = 0`,
`report = 0`, `delete = 0`, `import = 0`, `share = 0`, `print`/`email` unchanged from
today, `permlevel = 0`, and `if_owner = 0` (an `if_owner` row would hide other HR
people's invites and break the one-person-HR-team job this slice exists for).

**Read `joiner_sign_in_replaces_the_link.py` before writing a line of this.** That
patch already strips `report` and `export` from **HR Manager** and `report` from
**HR User** on this DocType, in both tables (`_narrow_the_rows`), for counsel's ruling
9 of 29 Oct 2026. **Nothing in this slice may undo it.** The new patch adds `write` and
`create` to a row whose `report` and `export` must stay at 0.

There is already a static test that pins this:
`test_joiner_079.py:743-762` asserts HR Manager and HR User hold neither `report` nor
`export` in the shipped JSON, and that System Manager keeps `export`. **Extend it, do
not relax it** - add `delete` to the asserted-false list, and add a second test that
reads the **runtime** permission (see SEC-3), because the shipped JSON is not the live
table on a site that has custom rows.

**No field needs a permlevel for this widening, with one exception.** I read every
field in the DocType JSON: all 28 are at `permlevel 0`, and the sensitive ones
(`mobile`, `personal_email`, `current_address`, both emergency sets) are already
readable by HR User today, so `read` is not widened by this slice at all. The
exception is `legal_hold` - see SEC-5.

*How it is tested.* (a) The extended static test above. (b) A runtime test that signs
in as a real HR User and calls `frappe.has_permission(DOCTYPE, ptype)` for each of
`read, write, create, delete, export, report, import, share` and asserts the exact
eight-value vector. **State the site and the role you tested as in the test name** - an
empty permission result usually means the wrong role, not an open door.

---

#### SEC-3 · One idempotent patch, both tables, read back per site, and the read-back is reported in words. **P1**

**What must be true.** The permission change reaches every site, including one that has
ever opened Role Permissions Manager.

**Why the JSON alone is not enough:** Frappe ignores a DocType's shipped `DocPerm` rows
entirely once **any** `Custom DocPerm` row exists for that DocType. The 079 patch's own
docstring says so and that patch already writes both tables; DevOps OPS-3 and OPS-13
say the same. The patch must:

1. Write **both** `DocPerm` and `Custom DocPerm`.
2. Skip a table that does not exist (as `_narrow_the_rows` does).
3. Find an existing HR User row at `permlevel 0` before inserting, so a second run
   changes nothing.
4. Set **only** the flags SEC-2 names. **Never add `export`, `report`, `delete`,
   `import` or `share`**, and never clear a flag it did not set.
5. Leave every **other** role's row alone, and leave a site's own hand-made rows alone.
   DTC has 18 hand-made permlevel rows on `Employee`
   (`memory/dtc-handmade-permlevel-rows.md`) - **do not generalise from those to this
   DocType**, and do not tidy anything.
6. `frappe.clear_cache(doctype=...)` afterwards.

*How it is tested.* (a) A test runs `execute()` **twice** on a fresh site and asserts
the second run changes no row (compare `modified` on every row for this DocType).
(b) A test seeds a `Custom DocPerm` row for an unrelated role, runs the patch, and
asserts that row is byte-identical afterwards. (c) A test runs the patch on a site that
has a `Custom DocPerm` row for HR User with `export = 1` and asserts it comes out `0`.
(d) **At release, per site, read back and print the numbers**: the count of rows for
role HR User on this DocType in each table, and the eight flags on each. A release note
that says "the patch ran" is not evidence; the printed values are.

---

#### SEC-4 · An HR User sees no export or purge control, and the server check is the real control. **P2**

**What must be true.** On the submission form, an HR User sees **no "Their rights"
menu at all** - not a greyed button, not a disabled item, not a sentence pointing at
one (Surbhi's decision, design §6.4).

**Which layer is the real control: the server.** `_require_hr()` on
`export_submission` and `purge_submission` is what refuses. The client change is
**usability and honesty, not security** - an endpoint is reachable from the browser
console, from `curl`, and from the REST API whatever the Desk form draws. Say it that
way in the spec so nobody later removes the server check because "the button is gone".

**Verified by me in source:** `alvoraa_joiner_submission.js:101-120` adds both buttons
inside `refresh()` with **no condition**, and the file contains **zero** `has_role`
calls (grep over the whole 314-line file). So today an HR User with read already sees
both and gets a refusal on click.

The condition the design proposes is right:
`frappe.user.has_role("HR Manager") || frappe.user.has_role("System Manager")`,
matching whatever `HR_ROLES` still holds after SEC-1.

*How it is tested.* A Desk test as a real HR User asserts **no button whose label is
"Export everything held" or "Purge on their request" exists in the DOM**, and no
`Their rights` group exists. As a real HR Manager, both exist. Plus the server-side
half of SEC-1's table, which is the one that matters. **Test what it sends, not just
what it draws** - the HR User case must also prove the `POST` is refused.

---

#### SEC-5 · `legal_hold` must not become a flag any HR User can flip. **P2 - and it needs a decision**

**What must be true.** Whatever is decided, it is decided deliberately and written down.

`legal_hold` is a `Check` at `permlevel 0` and **not** `read_only` (read in the DocType
JSON). It is load-bearing twice: `joiner_housekeeping.py:90` sets
`filters["legal_hold"] = 0` so a held row is never auto-erased, and `erase()`
(`alvoraa_joiner_submission.py:199-200`) returns `False` on a held row unless `force`.
Granting `write` at level 0 therefore grants both **setting** a hold (keeping personal
data past the clock Surbhi and counsel agreed) and **clearing** one (destroying the
evidence that defends a decision in a grievance - the priority order's auditability
point).

**My reading, and the smallest question that resolves it:** I am assuming a legal hold
is an HR Manager judgement, not day-to-day HR work, because the only reason to set one
is a dispute. **The question for Surbhi: may a plain HR User set or clear a legal hold
on a joiner record?** It blocks nothing else in the slice.

**The fail-closed default I would apply meanwhile, and it is cheap:** move `legal_hold`
to `permlevel 1` and let the existing `LEVEL_1_ROLE = "HR Manager"` machinery hold it.
**But I must flag a trap before anyone builds that:** `permlevel` is not a scale in the
direction people assume, and `make_property_setter` **cannot update** an existing
permlevel - `memory/frappe-permlevel-order-and-setters.md` and
`employee_field_rights.py`'s own comments both say so. So the cheaper answer may be
**rung 2, configuration**: leave the field at level 0 and refuse the change in the
controller's `validate` when the caller holds no HR Manager role. The engineer picks;
the requirement is that one of the two exists and is tested.

*How it is tested.* A test as a real HR User attempts to set `legal_hold = 1` through
`frappe.client.set_value` **and** through `doc.save()`, and asserts both are refused
and the stored value is unchanged. A second test does the same as HR Manager and
asserts it succeeds. If Surbhi answers "HR User may", the test is inverted and the
answer is recorded with her name and the date.

---

#### SEC-6 · The hard stop is enforced by the server, and `bringing` stops being an answer. **P1**

**What must be true.** A required document is satisfied **only** by a stored file. A
request that carries `bringing` cannot send the form without one.

**Verified in code, both halves of the hole:**
`what_is_still_needed` (`joiner_public.py:496-499`) treats a promise exactly like a
file - `if d["name"] in promised or d["name"] in sent: continue` - and `submit_invite`
(`:415`, `:428-435`) still accepts and stores a `bringing` argument. Removing the third
button from `joining.html` changes neither. **A page without a button is not a gate.**

Three things must change together:

1. `what_is_still_needed` stops reading `promised` for a **required** document.
2. `submit_invite` stops accepting `bringing`. Drop the parameter rather than
   ignoring it - a parameter that is accepted and dropped is the shape that gets
   re-wired by accident later.
3. **The `bring_on_day_one` column stays, and existing values stay** (brief's decision,
   and I agree: removing a column is work with no benefit). But it must become **inert**
   everywhere a decision is taken from it. Specifically: `open_invite` still returns
   `"promised"` (`:280`) and counts a promise as a done document (`:302-303`); the HR
   form still shows it; `export_submission` still exports it (`:787`). Those are fine as
   **history**, and the design's B2 (show the field only when it holds a value) is the
   right treatment. **What is not fine is any code path that still derives "this is
   satisfied" from it.** The spec must list each of the eight places the brief counted
   and say, for each, *history* or *removed*.
4. The three refusal sentences that still offer the escape must be rewritten:
   `joiner_public.py:571-575` (file count cap), `:589-592` (byte cap) and **`_bad_type`
   at `:646-655`**, which the design did not list. All three end with "Bring the rest
   on your first day" or offer the choice by name. Each needs the contact line from
   design §5.5 instead.

**Existing rows that hold a promise.** Production has had **zero** invites
(`memory/joiner-feature-unused-on-production.md`), so I expect none. DTC has the
feature ON and **I have not counted its rows and will not** - that is a read of a
tenant's data. Design open question 8 asks the engineer to count it read-only on a dev
copy. The requirement is: **the code must behave correctly on a row that holds a
promise, whether or not any such row exists.** Which means a test fixture must create
one. This is the slice-028 lesson: a rule that passes its tests because the data never
reaches the stage it guards has not been proven. **For this control to be observable you
need a submission with a required document, no file, and `bring_on_day_one` set.** Say
that in the test.

*How it is tested.* **A crafted request, not the page.** A test calls
`submit_invite(values=..., bringing=json.dumps(["<a required type>"]))` as a real
signed-in joiner, with no file on the row, and asserts (a) it throws, (b) the message
names the document, (c) `submitted_at` is still empty, (d) `status` is still `Invited`.
A second test does the same with the file present and asserts it succeeds. A third
asserts a pre-existing `bring_on_day_one` value does not satisfy anything.

---

#### SEC-7 · "Which document type is held" must be an exact identity, not a substring. **P1**

**What must be true.** A file stored for document type X satisfies the hard stop for X
and for no other type, and a replace for X deletes only X's file.

**This is mine, and nobody has named it.** `_sent_types` at
`joiner_public.py:238-252` works the type out from the stored file name:

```python
names = [f.file_name or "" for f in files]
return sorted(d["name"] for d in documents
              if any(d["name"] in name for name in names))
```

`d["name"]` is the **document type's own title** (an `Employee Document Type` record
name) and `name` is the stored file name, built at `:628-631` as
`joiner-{doc.name}-{cstr(document_type)[:40]}.{ext}`. Two consequences, both real:

- **Substring collision.** A tenant with types "PAN" and "PAN card" gets
  `joiner-ALV-J-0007-PAN card.jpg`, which **contains** "PAN". So `_sent_types` reports
  **both** as sent. Today that only mis-draws a "Sent" tick. **After SEC-6 it decides
  the hard stop**, and after the design's replace-on-retake it decides which file gets
  deleted. The same mechanism then becomes a wrong refusal, a wrong pass and a wrong
  deletion.
- **40-character truncation.** Two type names sharing their first 40 characters produce
  the same `file_name` stem. Frappe then appends a hash suffix only if the path exists
  (`generate_file_name`, read in `alv097a-bench`,
  `frappe/core/doctype/file/utils.py:192-207`), so the rows differ on disk but
  `_sent_types` cannot tell them apart at all.

**Smallest fix, and it stays on the cheap rungs.** Do **not** add a field to the File
DocType and do **not** add a mapping table. Match on an **exact stem**: the stored name
begins `joiner-{row}-{type}` and the type is followed by `.` or by the
suffix separator. An exact equality check against the computed stem is a few characters
of code and removes the whole class. If a type name is longer than 40 characters the
stem is ambiguous by construction - **refuse the upload with a plain sentence naming
the type**, rather than storing a file we cannot later identify. That is fail-closed on
something about a person, which is the right direction.

*How it is tested.* A test creates two document types where one name is a strict prefix
of the other, both required, uploads a file for the longer one, and asserts
(a) `what_is_still_needed` still names the shorter one, (b) `submit_invite` refuses,
(c) after a replace for the longer one the shorter one's file - if present - is
untouched. A second test uses two types sharing 40 leading characters. **These two tests
are the proof of SEC-7; without them the hard stop rests on a substring.**

---

#### SEC-8 · A replaced file is deleted, bytes included, and a failed replacement keeps the earlier file. **P1**

**What must be true.** After a retake of document type X, exactly one `File` row exists
for X on that row, the earlier file's bytes are gone unless another row legitimately
shares them, and a replacement that fails leaves the earlier file in place.

**Confirming the design's flag, with the mechanism.** The design says "a replaced file
must be deleted, not orphaned - security should confirm". **Confirmed, and here is why
it matters more than it looks.**

- **Today there is no replace and no de-duplication.** The upload path
  (`joiner_public.py:537-644`) counts rows, checks the caps, inserts a `File` and
  commits. `grep -n "delete_doc" joiner_public.py` returns **nothing** - the file is
  read in full, and there is no deletion anywhere in it. **Verified.**
- **The pattern to copy already exists in this feature.** `delete_the_documents`
  (`alvoraa_joiner_submission.py:235-259`) uses
  `frappe.delete_doc("File", name, force=True, ignore_permissions=True,
  delete_permanently=True)`. That is the call the replace must use - the same one the
  retention clock uses, so the two cannot drift.
- **Whether the bytes actually go depends on Frappe's content hash, and I read the
  source.** `File._delete_file_on_disk`
  (`frappe/core/doctype/file/file.py:620-634`, v16.35.0, read in `alv097a-bench`)
  deletes the bytes **only if no other `File` row shares the same `content_hash`** -
  and note the `is_private` filter in that query is **commented out**, so a public row
  with the same bytes also keeps them alive. On insert (`:840-856`) Frappe looks up any
  existing row with the same `content_hash` and `is_private` and **reuses its
  `file_url`** rather than writing new bytes.
  **Consequence to state plainly in the spec:** if two joiners upload a byte-identical
  file, the second row points at the first's bytes; deleting one row leaves the bytes
  serving the other. That is correct behaviour, but it means **"deleted" is per row, not
  per URL**, and a URL somebody wrote down can still serve bytes after one row's clock
  has run. Low likelihood for a camera photo of a card; not zero for a PDF everybody
  downloads from the same website. Record it; do not build anything for it.
- **Order matters, and the design already got this right:** store the new file first,
  then delete the old one, in the **same transaction** - so a replacement that fails
  leaves the earlier file and the joiner's hard stop still satisfied. Doing it the
  other way round destroys an identity document on a bad signal.

**One deletion to think about, which the design did not:** the replace deletes a
candidate's identity document on their own action. That is not a rights-request
erasure, so I do **not** think it needs an `Alvoraa Photo Access Log` row - the person
asked for it by pressing the button, and `_record_purge` exists for the other case. I
am stating that as my judgement so it can be overruled cheaply.

*How it is tested.* (a) Upload for type X, upload again for X, assert exactly one
`File` row for X, assert the old row is gone, and assert the file is **not on disk**
when no other row shares its hash (read the path; do not trust the row count).
(b) Upload byte-identical content for two different types, delete one, assert the bytes
survive for the other - the hash-sharing case, proven rather than assumed.
(c) Make the second upload fail after the insert (patch the delete to raise) and assert
the earlier file is still there and still satisfies `what_is_still_needed`.
(d) Assert the per-joiner **byte** total is recomputed from the surviving rows, not
accumulated - see PRIV-2.

---

#### SEC-9 · The format checks run at Send only. A draft stores anything, and the guards on the draft save still run. **P2**

**What must be true.** `save_draft` stores a half-typed value with no error, and
`submit_invite` refuses a malformed one.

**I was asked to confirm or correct the design's reasoning about `ignore_validate`, and
it is correct.** The draft is written by `_keep` at `joiner_public.py:379`:
`doc.save(ignore_permissions=True, ignore_version=True)`. A real `doc.save()` runs the
controller's `validate()`, and that method carries `_refuse_a_revival`,
`_follow_the_employee` and `_stamp_the_closing` (read in
`alvoraa_joiner_submission.py`). **So passing `ignore_validate` to skip a format check
would also skip the guard that keeps a dead invite dead** - the one `alv-318`'s notes
call out as the thing keeping a cancelled link cancelled. The design's rejection of
`ignore_validate` is right, and so is its rejection of switching on `options`
("Phone"/"Email") on the DocType, because Frappe would run those inside the same
`doc.save()`.

**Verified, so the analyst does not have to re-derive it:** all four phone/email columns
(`mobile`, `personal_email`, `emergency_phone`, `second_emergency_phone`) are
`fieldtype: Data` with `options` **unset**, and `current_address` is `Small Text`. The
only treatment today is `_write_the_allow_list` at `joiner_public.py:400-406`: `cstr`,
`.strip()`, `[:500]` (and `[:140]` for the name). **No format check exists anywhere.**

**Now the question I was actually asked: does a check that lives only on the Send path
leave any way to store a malformed or hostile value?**

**Yes, and that is acceptable, because the stored value is not trusted anywhere.** I
traced it:

- **Length is capped** at 500 and 140 characters before storage, so there is no
  unbounded write.
- **The key set is closed.** `_write_the_allow_list` writes only `full_name` plus
  `COLUMN_FOR_TICK[tick]` for ticks the organisation enabled. A posted key that is not
  on the list is **dropped silently** - deliberately, so an error does not confirm a
  field exists.
- **No SQL is built from it.** Every write is through the ORM
  (`doc.set` / `doc.save`). I ran the string-built-SQL grep over `joiner_public.py`,
  `joiner_invite.py`, `joiner_to_employee.py` and `joiner_housekeeping.py` and read
  every hit: **none**.
- **No HTML is built from it unescaped.** Values reach the page through `esc()`
  (`joining.html:351-355`, escapes `& < > "`) and into **double-quoted** attributes
  (`:526-528`), so the unescaped `'` cannot break out. Error text goes to
  `.textContent` throughout (`:448-449`, `:554`).
- **The Employee prefill passes the raw value to an unsaved form** that HR looks at
  before pressing Save, and `Employee`'s own validation then applies. **Not checked:**
  whether `Employee.cell_number`'s or the second emergency phone's `options: "Phone"`
  (`second_emergency_contact.py:73`) refuses a value this form accepted - for example
  `+44 7911 123456` with spaces. Design §14.11 already lists this as open; it belongs
  to the engineer on a dev copy, and it is a usability failure, not a security one.

So the requirement is **not** "check earlier". It is: **the three properties above must
not be weakened while adding the check.** A new check that is implemented by switching
on `options`, by passing `ignore_validate`, or by widening the allow-list, breaks one of
them.

**On injection and log forging in the new messages:** the design's reason sentences
(§14.2) are **generic and contain no value** - "This number looks too short. An Indian
mobile number has 10 digits." The server's refusal (§14.3) names **labels**, not values.
**That is the right design and the requirement is to keep it:** no new message, on the
page or from the server, may contain the joiner's typed value. That closes reflected
injection, log forging and the "error message as a disclosure channel" case in one rule.
The one place a value-like string already reaches a log line is
`upload_invite_file`'s trace (`:638-640`) which logs `document_type` - and that value is
validated against the asked set first (`:566-569`), so it is an HR-authored type name,
not joiner input. Leave it.

*How it is tested.* (a) Every "refused" row of design §14.8 saved as a draft and read
back unchanged, with no error - this is design AC-16. (b) A test that **fails if anyone
later sets `options` on any of the four columns** (read the DocType JSON, assert
`options` is falsy) - cheap, and it stops the regression the design is most afraid of.
(c) A test that asserts `_keep` is still called with `ignore_validate` absent, by
asserting a cancelled row cannot be draft-saved (which is `_refuse_a_revival` firing).
(d) A test that posts a key not on the allow-list and asserts it is neither stored nor
named in any message. (e) A static test over the new strings asserting none interpolates
a field **value** (labels only).

---

#### SEC-10 · No new public surface, and ALV-343 stays fixed. **P2**

**What must be true.** The slice adds no `allow_guest` endpoint, no guest route, no new
argument that selects a row, and every new call carries the CSRF token.

**The current state, verified:** the four joiner endpoints (`open_invite`,
`save_draft`, `submit_invite`, `upload_invite_file`) are all
`@frappe.whitelist(methods=["POST"])`, all session-bound through `_mine()`, and the
module takes **no row-selecting argument anywhere** - `joiner_public.py`'s docstring
claims it and says a static test asserts it. `_mine()` throws for Guest at `:132-134`.
`post()` at `joining.html:385-401` sends `X-Frappe-CSRF-Token` from
`window.frappe.csrf_token`, which `joining.py` guarantees (ALV-343, fixed on dev **and**
main, browser-tested by Surbhi - `memory/joiner-page-csrf-alv343.md`).

**The design does not undo it, on one condition.** Every new call - the autosave, the
"Try again" button, and the save-before-Send - must go through **`post()`**. DevOps
OPS-10 is right and I am making it a requirement: **`navigator.sendBeacon` must not be
used anywhere on this page**, for the leave-page save or anything else. It sends no
custom header, so it would carry no CSRF token, and it would be a cross-site-writable
endpoint reachable from any page the joiner visits. The design's leave-page **prompt**
(not a beacon) is the right mechanism and is unaffected.

I also note, so nobody re-derives it: `export_submission` is
`@frappe.whitelist()` with **no** `methods=["POST"]` (`joiner_invite.py:755`), so it is
GET-reachable, and it writes an access-log row. That is a state change on a GET and it
has no rate limit. **It is not widened by this slice** (SEC-1 keeps it at HR Manager)
and I am not asking for it here - it goes in §8 as a Minor to pick up separately.

*How it is tested.* (a) A static test over `joining.html` asserting **zero** occurrences
of `sendBeacon` and that every `fetch(` is inside `post()` (count the `fetch(` calls;
there is one today). (b) A static test over the app asserting the joiner endpoint count
and that none carries `allow_guest`. (c) An **over-HTTP** test that posts to
`save_draft` with no `X-Frappe-CSRF-Token` and asserts a refusal - the ALV-343
regression guard the memory note says is still missing as an automated browser check.

---

#### SEC-11 · No joiner value reaches a log line, an error, a notification or a model prompt. **P2**

**What must be true.** The new code adds no personal value to any output.

Today's lines are disciplined and must stay that way: `save_draft` logs the row and a
**count** (`:348-349`), `submit_invite` logs the row and the time (`:457-458`),
`link_the_employee` logs counts (`joiner_to_employee.py:205-208`), `erase` logs a count
and a reason. The notification helpers (`_tell_hr_the_documents_went`,
`_warn_hr_before_the_backstop`) go to `invited_by`, who is HR - **not** to a
non-entitled recipient.

**There is no AI in this slice and none may be added.** No model prompt, no OCR on an
identity card (the brief rules OCR out by name). A requirement with nothing to enforce
is still worth one line, because the next slice is where somebody adds it.

*How it is tested.* A static test over the diff's new strings and log calls asserting
none interpolates a value from `COLUMN_FOR_TICK`, `full_name`, `login_id` or a file's
bytes. A test that runs a full joiner flow with a distinctive marker value in every
field and asserts the marker appears in **no** log record captured during the run. The
second test is the one that can actually fail.

---

#### SEC-12 · The `save_draft` cap is a capacity control, not a security control - and the slice must say which. **P2**

**My answer to the question I was asked: it is capacity, almost entirely.** Working it
out rather than asserting it:

- The bucket is **per signed-in joiner**, hashed, in Redis, for a fixed one-hour window
  (`_limited`, `field_app_limits.py:59-101`, with `rate_limit(..., ip_based=False)`).
  So it is not a defence against an attacker with many accounts - a joiner holds exactly
  one row, and `_mine()` resolves it from the session.
- The **damage ceiling is set by the allow-list, not by the cap.** Whatever a hostile
  session does, it can only overwrite its own row's own columns, each capped at 500
  characters. 40 calls or 120, the stored data is the same size and the same shape:
  about 60 KB of writes an hour at 120. There is no new row, no new table, no `Version`
  row (`_keep` passes `ignore_version=True`), and `track_changes` writes nothing for the
  joiner's own saves. **So raising 40 → 120 creates no new disclosure, no new
  persistence and no new privilege.** DevOps' arithmetic (OPS-4) agrees from the
  capacity side.
- The cap's **real** security value is as a stop on a runaway loop. That value does not
  change between 40 and 120.
- **The cap's real cost today falls on the candidate** (abuse case A11): a hesitant
  person on a bad line is locked out for up to an hour, and the design's retries cannot
  succeed because Frappe counts the refused call too. **That is us denying service to
  the person the data is about**, which sits above delivery speed in the priority order.

**So: I have no security objection to 120.** I am not setting it - a number is a
product decision and DevOps owns the capacity view. What I **do** require:

1. Whatever the number is, it is **one constant** in the existing decorator - no new
   setting, no new table, no per-tenant override.
2. The page **stops retrying on HTTP 429** and shows the wait. `post()` today reads only
   `_server_messages` and sets `err.refused` on 403 (`joining.html:392-398`), so it
   cannot see `retry_after_s`. Retrying into a lock-out is wasted calls that make the
   lock-out longer in wall-clock terms and teach the joiner the form is broken.
3. **One save in flight, carrying all values.** `typed()` already builds every field
   (`joining.html:537-543`), so one in-flight save with the latest values covers
   everything that changed. This is the cheapest fix and it keeps the real count near
   11-20 whatever the signal does.
4. The refusal keeps going through `refuse(...)`, so it lands in the **`"security"`**
   log, which is the one logger that is level-raised.

*How it is tested.* (a) The existing test that pins the whole limit table
(`__alvoraa_limit__` in `field_app_limits.py`) is updated with the new number - so the
number cannot change again without a visible diff. (b) A test walks a normal ten-field
run with the "only if changed" and "one in flight" rules and asserts the call count
stays well under the cap. (c) A test drives the endpoint to the cap and asserts the
429, the `retry_after_s`, **and that the page's handler does not schedule a retry**.
(d) A test asserts a refusal writes a `security` log line (read the file, not the call -
the ALV-391 lesson).

---

### Privacy

---

#### PRIV-1 · Nothing new is collected, and the allow-list is the fence that keeps it that way. **P2**

**What must be true.** The slice adds no field to the closed allow-list, no new
outbound flow, and no new copy of personal data.

**I agree with the coordinator that nothing new is collected, and here is the
evidence**, not the assurance: `_write_the_allow_list` (`joiner_public.py:383-406`)
writes `full_name` plus `COLUMN_FOR_TICK` members only; the three second-contact columns
pre-date this slice (ALV-495, `3ac90381`, in dev and in main per DevOps' `git
merge-base` check); `_LABELS` gains **labels**; the file cap is a count.

**The opposite failure is the one to check at review** (and I am naming it now so the
reviewer looks): did the slice build a cache, a browser copy, a new export, a new public
route or a new log of values it did not need? Two specific temptations in this design:

- **A browser copy.** `joining.html` deliberately keeps **nothing** in the browser - its
  header comment says so and `grep localStorage` finds 2 hits, **both comments**
  (verified). A borrowed handset holds nothing. **Autosave must not change that.** The
  design is explicit that the only copy during a failing save is on screen, and that the
  leave-page prompt is there to protect it. **No `localStorage`, no `sessionStorage`, no
  IndexedDB, no service worker.**
- **A new endpoint for on-blur validation.** The design rejected one. Keep it rejected -
  it would be a per-keystroke-ish channel carrying values over the wire.

*How it is tested.* (a) A static test asserting the allow-list's key set is exactly
what it was plus nothing (pin the set, so adding a key needs a visible diff).
(b) A static test over `joining.html` asserting zero non-comment occurrences of
`localStorage`, `sessionStorage`, `indexedDB` and `serviceWorker`. (c) A static test
asserting the joiner endpoint list is unchanged in length.

---

#### PRIV-2 · Twelve files instead of six: the byte ceiling and the replace must be decided together. **P2**

**What must be true.** The per-joiner **byte** ceiling is a deliberate number, and
`MAX_BYTES_PER_JOINER` is enforced against the **surviving** rows after a replace.

**Answering the question directly: does raising the cap to 12 change the total-bytes
exposure per joiner? No, and it should not move.** Verified:
`MAX_FILES_PER_JOINER = 6` and `MAX_BYTES_PER_JOINER = 20 * 1024 * 1024` are separate
constants (`joiner_public.py:93-96`), and the byte check at `:590-593` is
`used + len(blob) > MAX_BYTES_PER_JOINER` where `used` is summed from the rows on the
row (`_my_files`). The byte ceiling binds **independently** of the count, so 12 slots of
5 MB each is still 20 MB in total. **The exposure does not change and 20 MB should
stay.** Keeping it is also the data-minimisation answer: 12 slots exist to absorb
retakes and a lost response, not to hold more identity documents.

**And replace-on-retake makes the count cap nearly moot, which is the point.** With a
replace, a joiner with 5 documents plus a photo uses 6 slots however many times they
retake. 12 is then headroom for a lost response (the file is stored and committed
**before** the answer is sent - `:632-636` - so a dropped reply leaves a stored file the
page reported as failed; DevOps OPS-7, verified in code). **That is the honest reason for
12, and it should be written in the code comment**, so the next person does not read it
as "we decided to hold twice as many identity documents".

**The one thing a replace must get right for retention:** `used` must be recomputed from
the rows **after** the delete, not carried. Otherwise the byte ceiling drifts down over
a few retakes and a legitimate joiner is refused. Same shape as the
`memory/hold-count-must-come-from-punches.md` lesson - always recompute before writing.

*How it is tested.* (a) A test that uploads, replaces four times, and asserts the
stored byte total equals the size of the surviving files only. (b) A test that asserts
`MAX_BYTES_PER_JOINER` is still 20 MB (pin it, so a change is visible). (c) A test that
fills 12 slots with 12 distinct required types and asserts the cap refusal fires with
the **new** wording from SEC-6 item 4, not the "bring it on your first day" sentence.

---

#### PRIV-3 · The new HR User capabilities need a durable record, because the log line writes nowhere. **P1**

**What must be true.** After this slice, "which HR person created this joiner's login,
and when" is answerable from the database a year later - or Surbhi has accepted, by
name and date, that it is not.

**The bad news, restated because it is the heart of this requirement.** The invite's
audit line is `frappe.logger("alvoraa").info("joiner sign-in made: ... by ... at ...")`
(`joiner_invite.py:613-615`). **That line reaches no file at any tenant.** Proven in
layers: Frappe fixes a logger's level at creation from `frappe.log_level or
default_log_level`, and `default_log_level` is `WARNING` on a dev server and `ERROR`
elsewhere; nothing reads `log_level` from site config; only the **`"security"`** logger
is raised (`hrms/alvoraa_hr_core/access.py:64-65`), and `grep -rn "setLevel"` across
both apps outside tests returns **that one line and nothing else**. The feature's own
test forces the level up and its comment says exactly this
(`test_joiner_079.py:775-782`). ALV-391 recorded the same thing for `security.log` and
measured every file at 0 bytes on production.

**What survives in the database today, verified:**

| Question | Answered by | Survives erasure? |
|---|---|---|
| Who created the submission row | `invited_by`, `default: "__user"`, `read_only: 1`, `reqd: 1` | **Yes** - the field's own description says so |
| Who minted the **login** | only `User.owner` on the joiner's `User` row | **No** - `_delete_the_sign_in` deletes it with `delete_permanently=True` |
| Who exported | `Alvoraa Photo Access Log` row, and the export **refuses** if the row cannot be written | **Yes** |
| Who purged | same table; a failed write is swallowed on purpose | **Yes** |
| Who changed a field | `Version` rows from HR's Desk edits (`track_changes: 1`) | **No** - `_sweep_the_history` deletes them at erasure, by design (079-PRIV-2) |

So: **creating a login is the one new HR User power with no durable record**, and it is
the most sensitive of the five, because it hands out a credential.

**What I require, on the cheapest rung that works.** Not a new DocType, not a new log
pipeline, not a new gate. **Reuse `Alvoraa Photo Access Log` and `_write_joiner_row`**,
which already exist, already take `reference_name`, `viewed_by`, `viewed_at` and a
`source`, are already kept for ever by Surbhi's decision of 19 Nov 2026, and already
have a test harness. One new `source` option - "Joiner sign-in made" - and one call in
`make_sign_in`. **Which failure mode:** follow the **purge** pattern, not the export
pattern - log the attempt and **swallow** a failed write (`_record_purge`'s shape), so a
missing Select option on an un-migrated site cannot stop HR inviting anybody. The
invite is not a disclosure; blocking it on bookkeeping would be the wrong trade.

**Note the DocType's own name is wrong for this use** ("Photo Access Log") and the
export already stretches it. **Do not rename it** - a rename is migration risk for a
cosmetic gain, and the `source` option carries the meaning. Say so in the spec so nobody
"tidies" it.

**ALV-383 is the adjacent open gap and must not be confused with this one.** ALV-383 is
Surbhi's recorded decision (19 Nov 2026) to **leave** the Desk-export gap: a System
Manager exporting the list from Desk leaves only Frappe's own `Access Log` row with no
masked flag. This slice does not touch it, and **the honest questionnaire sentence while
it is open stays the one in `memory/joiner-audit-decisions-nov19.md`**: *"each export
through the product writes an immutable row naming the user, the time, the record and
whether it was masked"* - **never "every export is logged"**.

*How it is tested.* (a) A test calls `make_sign_in` as a real HR User and asserts
exactly one `Alvoraa Photo Access Log` row exists naming that user, that submission and
the new `source`. (b) A test makes the row write fail and asserts the invite **still
succeeds** (the swallow), and that a `log_error` was written. (c) A test asserts the row
**survives** `erase()` - this is the whole point, so it must be asserted, not assumed.
(d) **A test that reads the log file**, not the call, for whichever lines the slice
relies on - the ALV-391 lesson is that 24 tests asserted the call and none read the
file. If a line is relied on and the file is empty, the requirement is not met.

---

#### PRIV-4 · Retention is untouched, and the outstanding gap is recorded here rather than fixed here. **P2**

**What must be true.** This slice changes no retention period, and the open item is
written down with what closes it.

**Correction first, because the brief and a memory note are both out of date.** The
brief says "decided 180 and 45 days, code and DTC still 30". **The code is 45.**
Verified: `settings.py:223` ships `"alvoraa_joiner_document_days": 45`, the allowed
range is `(30, 60)` at `:557`, `joiner_housekeeping.py:215` falls back to `45`, and the
module's own docstring table at `:10` says 45. The record clock is 180 at
`settings.py:133` with range `(180, 365)`. Both sit inside counsel's ranges of
31 Oct 2026. **`memory/joiner-retention-180-45.md` needs this correction** and I have
flagged it in my report rather than editing a memory file mid-slice.

**What is still outstanding, and must NOT be silently fixed inside this slice:** the
value **stored** at each tenant. The memory note says DTC is set to 180 and **30**, and
changing a tenant's stored setting is a production settings change that needs Surbhi's
word on its own. **I could not check DTC's stored value** - that needs a read of a
production or dev tenant's `DefaultValue` rows, and I will not probe a tenant for a
security review. **I have no ticket number for it**; the memory note is the only record
I found (`grep -rn "ALV-383"` across the repo returns exactly one hit, the brief's own
line, so I could not confirm a ticket exists for the retention item either).

**What this slice must do: nothing, and prove it.**

*How it is tested.* A test asserts the two shipped defaults are still 180 and 45 and the
two ranges still `(180, 365)` and `(30, 60)` - a pin, so the slice cannot move them by
accident. Plus: the replace in SEC-8 must leave the surviving file on the **same** clock
(the document clock selects by "attached to the joiner row", so a replaced-in file
inherits it automatically - but a test should assert the new file is deleted by
`_delete_the_documents_sooner` at the cutoff, because that is the claim).

---

#### PRIV-5 · The Aadhaar warning is a warning. It must never be described as a control. **P2 · ⚠ COMPLIANCE**

**What must be true.** The warning exists where HR decides, its limits are written down,
and nobody - not a spec, not a release note, not a questionnaire answer - calls it a
safeguard.

**Counsel's words, quoted, with the date.** From
`memory/legal-joiner-form-rules-2026-10.md`, counsel, **31 October 2026**, recorded by
Surbhi: *"Aadhaar. Must be voluntary, alternative IDs must be accepted."* The same
record carries the masking rule - the **first 8 digits masked on the uploaded image**.
**That is counsel's advice as recorded, not my legal conclusion. I am not a lawyer.**

**Surbhi's decision, quoted with its date.** Brief §4, **6 December 2026**: mandatory
means a hard stop; she considered counsel's voluntariness point, noted that the Org
Setting is organisation-level so a tenant ticking Aadhaar mandatory leaves that joiner no
choice, noted counsel's position that the privacy notice belongs to the employer, and
**decided to proceed**. Her choice of **option A** (a warning, no gate) is hers and is
dated. I am not re-opening it.

**What I am required to say plainly, and it is three things.**

1. **The warning cannot fire reliably, and the design says so honestly.** Detection is a
   match on the **document type's own name**. The design proposes
   `aadhaar|aadhar|adhaar|uidai`. For reference, the pattern already in the codebase
   (`event_form.py:97`) is
   `aadhaar|aadhar|(?<![a-z])pan(?![a-z])|passport|voter|bank|...` - note it has
   **neither `adhaar` nor `uidai`**, so the design's list is wider than the existing one,
   and the existing one already misses the spelling `joining.html`'s own comment says
   tenants use. **A type named "ID proof", "UID", "Govt ID" or "आधार" gets no warning
   at all.** Nothing in the data model identifies an Aadhaar type, and I found none.
2. **The masking rule is not met and this slice does not meet it.** The joiner page shows
   masking **advice** to the person. The image is stored as sent (re-encoded to 1600 px,
   which strips metadata and nothing else). ALV-215 gates the actual masking. **So the
   product does not mask Aadhaar on the uploaded image, and no answer may say it does.**
3. **The hard stop is what makes voluntariness fail, and the warning does not change
   it.** After SEC-6 a joiner at a tenant that ticked Aadhaar mandatory has **no path**
   through the form. The warning informs the tenant; it does not give the joiner a
   choice.

**What it would take to make it real, cheapest first.** I am listing options, not
choosing:

| Option | What it does | Cost | Who decides |
|---|---|---|---|
| **A (Surbhi's choice, 6 Dec)** | Name-match warning in settings, Save never blocked | small, as designed | **done** |
| A+ | Same, plus an explicit **"this document is an identity document"** tick on `Employee Document Type`, so detection stops guessing from a name | rung 3, one Custom Field, and it also feeds C1/C3 later | **Surbhi** |
| B | Aadhaar-named types cannot be ticked "Must send" | smaller code; overrules her decision | **Surbhi** |
| **"One of these IDs"** | A required *group* satisfied by any one of several documents. **This is the only option that actually delivers counsel's "alternative IDs must be accepted"** inside a hard stop | rung 4, real work; rejected in the UX scan | **Surbhi, and worth a counsel question** |
| Masking the image | ALV-215 | out of scope everywhere | **Surbhi, after counsel** |

**The question for counsel, written so it blocks something specific:** *"Where an
employer makes Aadhaar a mandatory upload on a pre-hire form and our product offers no
alternative-ID path, does the obligation to accept an alternative ID sit with the
employer alone, or does the product have a duty not to make the mandatory setting
available? This blocks whether option B or the 'one of these IDs' group is required
before the hard stop ships."* **It blocks nothing in this slice** on Surbhi's word; it
decides whether a later slice is needed.

*How it is tested.* (a) The warning appears for each of the four spellings and for
`UIDAI`, and **a test asserts it does NOT appear** for a type named "ID proof" - the
test that documents the gap, so the gap cannot be forgotten. (b) Save is never blocked,
proved as a server-side assertion and not only as a DOM check. (c) A static test over
product copy and `docs/security/questionnaire-answers.md` (when it exists) asserting the
word "mask" is not used of the uploaded image.

---

#### PRIV-6 · Removing the escape must not leave the joiner with a dead end. **P2**

**What must be true.** A joiner who cannot produce a mandatory document learns it
**before** they start, and always has a named human to contact.

This is a privacy and fairness requirement, not a UX nicety, because the alternative is
that the product's own refusal is the only thing a candidate ever hears from us. The
design's three mitigations are the requirement:

1. The notice screen names the Needed documents before any input, with "(optional)"
   after the optional ones (design §5.4, §6.1).
2. The contact line appears while any Needed document is outstanding and under a failed
   Needed upload (§5.5). It must use `hr_contact()` - the **employer's** phone or email,
   never ours. **Verified:** `hr_contact()` returns a phone and/or email and **no
   person's name** (read in `joiner_invite.py:199+`), so the brief's "Ring Priya"
   example cannot be built and the design's four-case wording is correct.
3. The three cap-and-type refusals keep a way forward that is not "try again"
   (SEC-6 item 4). `_bad_type`'s docstring already states that principle; it must keep
   it while losing the escape it currently names.

**One real failure the design flags and I am making explicit:** a joiner whose camera
produces a file over 5 MB has **no in-page route** past a mandatory document. DevOps
OPS-8 suggests shrinking in the browser before sending. **I am not requiring it** - it is
a capability question, not a control - but the spec must say which it is: browser
shrinking, or "HR relaxes the tick for that tenant". A requirement that depends on an
unnamed human is not operable, and a control nobody can operate reads as safe and is not.

*How it is tested.* (a) The notice lists Needed and optional documents, asserted from
the rendered page for a tenant with a mix. (b) The contact line's four cases
(phone+email, phone, email, neither) each render the right sentence. (c) A test fails an
upload for a Needed document and asserts the contact line appears under **that**
document. (d) A test asserts each of the three refusal messages contains the contact
words and **does not** contain "first day".

---

#### PRIV-7 · The second emergency contact at permlevel 0 - a finding against the live feature, not a blocker on this slice. **P2**

**I was asked whether permlevel 0 is right for a third party's name and phone number,
given that person never consented to our processing. My answer: it is defensible, and
one part of it is not.**

**What is live, verified.** `second_emergency_contact.py` creates three `Employee`
Custom Fields and they are on `SELF_EDITABLE`
(`employee_field_rights.py:77-85`), which puts them at **permlevel 0**. Surbhi's
decision of 28 Nov 2026 chose level 0 deliberately, so the employee can maintain their
own next of kin from the portal. **The first emergency contact set
(`person_to_be_contacted`, `relation`, `emergency_phone_number`) is at the same level**,
and is ERPNext's own.

**Why level 0 is defensible.** The purpose - ringing somebody if a person is hurt at
work - requires the record to be readable **in an emergency**, by whoever is there.
Putting it behind HR Manager would mean the one field whose purpose is urgency is the
one nobody on site can read. Making the employee unable to correct their own next of kin
is worse for the third party than the exposure is, because the stale number is the real
harm. **And nothing in this slice changes any of it** - 098 renames two labels.

**What is not defensible, and it is not the permlevel.** It is **export**:

> **Verified by reading ERPNext's shipped `employee.json` in `alv097a-bench`:** HR User
> holds `export: 1` on `Employee` at permlevel 0. **Verified in our code:**
> `employee_field_rights.py:176-179` removes `share` and `export` from **`Employee Self
> Service` only**. So **a plain HR User can export the entire workforce's two emergency
> contacts** - names and phone numbers of people who are not our customer's employees
> and have never heard of us - in one Desk click, with only Frappe's own `Access Log` row
> to show for it.

That is the ALV-266 reasoning (a manager's CSV of their reports' personal details)
applied to one role and not the next one along. **It is live today, it is not created by
this slice, and it is bigger than anything in this slice.** I am raising it as a finding
with an owner, exactly as I was asked to, and **not** as a blocker on 098.

**What must be true for this slice:** the two label changes do not move a permlevel, do
not add a field, and do not widen a reader. **And the slice's own export promise must be
stated narrowly** - see §9.

*How it is tested.* (a) A test asserts the three fields' permlevel is still 0 and their
`SELF_EDITABLE` membership unchanged after this slice (a pin). (b) A test asserts the
label strings and the `_LABELS` entries are equal on both sides, which the existing test
already does for the other fields. (c) **For the finding, separately:** a test that
records today's truth - HR User holds `export` on `Employee` - so that when somebody
decides to remove it, the decision is visible rather than silent.

---

## 7. ⚠ COMPLIANCE items, and who must decide each one

| # | Item | Decision needed | Owner | What it blocks |
|---|---|---|---|---|
| **C-1** | **Aadhaar: the warning is not a control.** Name-matching cannot catch a differently-named type; the image is not masked (ALV-215); a mandatory tick plus the new hard stop leaves a joiner with no path. Counsel's recorded words, 31 Oct 2026: *"Must be voluntary, alternative IDs must be accepted."* Surbhi chose option A on 6 Dec 2026 | Whether option A stands, or A+ / B / an "one of these IDs" group is needed. And whether counsel is asked the question in PRIV-5 | **Surbhi**, with counsel on the question as written | **Nothing in this slice** (her word). It decides whether a later slice exists. The spec must carry the gap in writing |
| **C-2** | **`legal_hold` becomes writable by HR User** if `write` is granted at level 0 | May a plain HR User set or clear a legal hold on a joiner record? | **Surbhi** | **SEC-5** only. Fail-closed default meanwhile: HR Manager and above |
| **C-3** | **HR User can export the whole workforce's personal details, including two emergency contacts, from `Employee`** (PRIV-7) | Should `export` be removed from HR User on `Employee`, as it already was for `Employee Self Service`? | **Surbhi**, with the techno-functional reviewer on the breakage (an HR User who legitimately exports a roster today would lose it) | **Nothing in 098.** It blocks any questionnaire sentence of the form "an HR User cannot export personal data" |
| **C-4** | **CERT-In baseline row is stale** - verified 24 Aug 2026, 104 days. I re-checked the 6-hour window and the 180-day log duty today, 6 Dec 2026, against reputable secondary sources and found no amendment; **I did not read the CERT-In primary page** | Confirm the current text with counsel and move the date | **me, with counsel.** I did **not** edit `security-compliance-baseline.md` - another session has it modified in the working tree and I will not clobber it | Any questionnaire answer citing CERT-In timings |
| **C-5** | **Joiner document retention at DTC** - the code is 180/45, but the stored tenant value may still be 30 (memory, 16 Nov 2026). **I could not check it**; I found no ticket | Ask separately before touching DTC's setting | **Surbhi** | **Nothing in 098** - explicitly out of scope, recorded in PRIV-4 |

---

## 8. Worries - things I cannot yet write as *this actor, calling this path, sees this data*

These are **not** findings. They are listed so they are not lost and not mistaken for
proof.

1. **Which role DTC's HR staff hold.** The whole business case for the widening rests on
   it. **Not checked** - it needs a tenant read I will not do. If they already hold HR
   Manager, this slice widens a role nobody at our only live customer uses, and the
   right answer might be to do nothing. **Access I would need:** a read-only role list
   on a dev copy of the DTC site, or Surbhi's answer.
2. **Whether DTC's 18 hand-made `Employee` permlevel rows stop an HR User saving the
   prefilled Employee.** The brief's own kill criterion. Not checkable from code.
3. **`export_submission` is GET-reachable and unrated** (`@frappe.whitelist()` with no
   `methods`, no `@_limited`, `joiner_invite.py:755`). Same-origin policy stops an
   attacker reading the response, so I cannot write the sentence that makes it a
   finding - but it is a state change (an access-log row) on a GET, and an HR Manager
   can enumerate candidates one call at a time with nothing slowing them down.
   **Minor, separate from this slice.**
4. **A read-only field is not write-protected against the API.** `invited_by`, `status`,
   `employee` and others are `read_only: 1`, which is a form-display property. An HR
   User with `write` could set them through `frappe.client.set_value`. **This is true of
   HR Manager today**, so it is not new, and I have not tested it. Worth one test if the
   analyst wants certainty.
5. **Whether anyone reads any log on production at all.** DevOps said the same. Until
   somebody does, every "we would detect it" sentence about this feature is a hope.
6. **Whether the `Employee` form's own phone validation refuses a value this form
   accepts.** Design §14.11 lists it; it is the engineer's to settle on a dev copy. A
   usability failure, not a control failure.

---

## 9. The honest sentences, for the questionnaire and the release note

Written here so nobody has to invent them later, and so nobody writes the wrong one.

- ✅ *"On the joiner submission record, export and deletion are restricted to HR Manager
  and System Manager. Export is refused if its audit row cannot be written."*
  **True after SEC-1 and SEC-3, and the refusal-on-failed-audit part is true today.**
- ✅ *"Each export of a joiner record **through the product** writes a row naming the
  user, the time, the record and whether it was masked, in a table no role can edit or
  delete."* **Surbhi's own wording, 19 Nov 2026. Keep it word for word.**
- ❌ *"Every export is logged."* **False** - a System Manager's Desk export leaves only
  Frappe's `Access Log` row with no masked flag (ALV-383, accepted).
- ❌ *"An HR User cannot export personal data."* **False** - HR User holds `export` on
  `Employee`. The true sentence is: *"An HR User cannot export a **candidate's**
  pre-hire record."*
- ❌ *"Aadhaar is masked."* **False** - the product shows the joiner masking advice; the
  image is stored as sent. ALV-215.
- ❌ *"Every joiner action is logged."* **False** - the `alvoraa` logger's lines reach no
  file. Only the `security` logger is raised, and only refusals go to it.
- ✅ *"The joiner form has no guest endpoint. Every call requires a session, and no
  request argument can select another person's record."* **True in code today, and
  SEC-10 keeps it.**

---

## 10. Residual risk

| # | Risk | Level | Owner | Date | Status |
|---|---|---|---|---|---|
| **R1** | **Creating a joiner login leaves no durable record** until PRIV-3 ships, and none at all after the row is erased | **P1** | Surbhi | 6 Dec 2026 | **open** - PRIV-3 closes it |
| **R2** | **An HR User can export every employee's personal details and both emergency contacts** from `Employee`. Live today, not created here | **P2** | Surbhi (C-3) | 6 Dec 2026 | **open** |
| **R3** | **Aadhaar is not masked on the uploaded image**, and the new warning cannot detect a differently-named type. A mandatory tick plus the new hard stop leaves a joiner no path | **P2 · ⚠ COMPLIANCE** | Surbhi, decided option A on 6 Dec 2026; counsel question outstanding | 6 Dec 2026 | **accepted by Surbhi, 6 Dec 2026**, with the gap recorded |
| **R4** | **Joiner audit rows are kept for ever**, against counsel's 18 Sep 2026 position on indefinite retention, and they name an HR user | **P3** | Surbhi | **19 Nov 2026** | **accepted, named, dated.** Not re-opened |
| **R5** | **The Desk export gap** (ALV-383): a System Manager's list export leaves no masked flag | **P3** | Surbhi | **19 Nov 2026** | **accepted, ticketed** |
| **R6** | **DTC's stored document-retention value may still be 30 days**, not 45. The code is 45; the tenant value is unchecked | **P3** | Surbhi (C-5) | 6 Dec 2026 | **open, out of scope here** |
| **R7** | **Nobody reads any production log**, so detection for this feature rests on a customer telling us | **P3** | Surbhi / DevOps | 6 Dec 2026 | **open** |
| **R8** | **Which role DTC's HR staff hold is unknown**, so the need for the widening itself is unproven | **P2** | Surbhi | 6 Dec 2026 | **open** - it is a brief question, not a control |

**Debt I am leaving behind, labelled:**
- **Intentional trade-off:** `legal_hold` at level 0 if Surbhi says HR User may flip it
  (C-2); the warning-not-gate on Aadhaar (R3, her decision).
- **Temporary debt:** PRIV-3's audit row. Removed by one `source` option and one call.
- **Acceptable simplification:** keeping `bring_on_day_one` as an inert history column.
- **Dangerous debt - escalate now:** **R1** and **the SEC-1 trap**. The second one is
  not in a table quietly: *if the engineer widens `HR_ROLES`, export and purge go with
  it, and the slice ships the opposite of Surbhi's decision.*

---

## 11. Subtract pass

**What I deleted from my own draft, and why:**

- A requirement that the "Saved" indicator must only follow a real server success. It is
  **DevOps OPS-11**, it is a data-integrity point not a control, and duplicating it here
  would have given two owners one line. Cited, not re-stated.
- A separate `SEC` requirement for `joiner_counts`. It is the same `HR_ROLES` constant as
  everything else - folded into **SEC-1**.
- A separate `SEC` requirement for "the widening must not widen anything else". It is the
  **test** for SEC-2 and belongs there.
- A `PRIV` requirement that no personal data reaches a model prompt. There is no model in
  this slice; it is one sentence inside **SEC-11**.
- A proposal for a new "joiner audit" DocType. `Alvoraa Photo Access Log` already does
  the job, already has a writer, already has the retention decision and already has
  tests. **Rung 2 beat rung 5.**
- A proposal for an "identity document" flag on `Employee Document Type` as a
  requirement. It is a good idea and it is **not needed by this slice** - it sits in
  PRIV-5's options table as **A+** for Surbhi, not as a requirement I imposed.
- A permlevel change for the sensitive submission fields. Pointless: HR User already
  holds `read` on all of them, so this slice widens no reader, and a permlevel I invented
  would have been a control nobody asked for that breaks HR Manager's own screen.
- A threat-model document in `docs/security/`. This slice does not span several slices;
  §1 above is four lines, as it should be.
- Three "abuse cases" that were really worries. They are in §8, labelled.

**Count: 12 `SEC` and 7 `PRIV`.** Started at 15 and 8.

---

## 12. What I could not verify, and the access I would need

| Could not check | Why | What I would need |
|---|---|---|
| Which role DTC's HR staff hold | Needs a tenant read; production is walled and I will not probe it | A read-only role list on a **dev copy** of the DTC site, or Surbhi's answer |
| DTC's stored joiner retention values (30 or 45) | Same | Same |
| Whether any DTC row holds a `bring_on_day_one` promise | Same. Production has zero invites; DTC has the feature on | A read-only count on a dev copy (design open question 8) |
| Whether an HR User can save the prefilled `Employee` at DTC | Needs the tenant's own 18 hand-made permlevel rows | The engineer, on a dev copy, signed in as a real HR User |
| Whether `security.log` is non-empty on production since the ALV-391 fix | I may not read production | DevOps, on their next look |
| CERT-In's primary text | I read reputable secondary sources only | The CERT-In page, and counsel |
| That this checkout matches `origin/dev` | I read the shared checkout at `54218858` and did not fetch | `git fetch && git rev-list --left-right --count dev...origin/dev` by the lead session |

**Everything I assert about code names a file and a line, and was read in
`/Users/mac/hr-app` on branch `dev` at `54218858` this session.** Frappe v16.35.0 and
ERPNext were read read-only inside `alv097a-bench`, a throwaway slice container - not
`hrlocal-bench`, not dev, not production.
