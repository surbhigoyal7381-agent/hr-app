---
slice: 098-joiner-one-page-hr-user
artifact: 02-functional-spec
author: hrms-business-analyst
date: 2026-12-06
status: draft - for Surbhi's check before /slice-build
inputs: [01-product-brief.md, 01b-ux-design.md (read §14, §15, §16 last: they win), 01c-security-privacy-requirements.md, 07-devops-inputs.md §3, prototype-v2.html]
risk tier: 1 (who can see or change what; creates a login; identity documents; deletion)
read at: /Users/mac/hr-app, branch dev, commit 54218858 (the commit named in the brief and design; I did not run git against origin)
---

# 098 - Joiner on one page, run by a plain HR User: functional spec

## 0. Read this first

**Bad news first.**

1. **The address minimum is 5, settled.** She first said 6; 6 accepts `Rampur` but refuses `Delhi`, `Noida` and `Patna` (5 letters each). Told that, **she chose 5 on 6 Dec 2026** ("5 for address, rest agreed"). The spec uses **5** throughout and puts the boundary in the test table. Q1 is **closed**.
2. **Ask 6 is not a build item. It is already built.** Read in source: `alvoraa_portal/alvoraa_portal/second_emergency_contact.py` creates the three Employee custom fields; `COLUMN_FOR_TICK` has nine entries including the three second-contact ones (`alvoraa_joiner_submission.py:77-87`); `JOINER_FIELDS` carries the three columns so erase reaches them; `SELF_EDITABLE` holds them at permlevel 0 (`employee_field_rights.py:84-85`); commit `3ac90381` is an ancestor of `54218858` (`git merge-base --is-ancestor`, proven). I spec it as a pin-and-relabel story (US-19), not a new field. **No new Employee column, no `ALTER TABLE` on Employee, no Employee permission change in this slice.**
3. **The people who can relax a "Must send" tick are System Managers only, but the joiner is told to ring HR.** `people_settings.py:76-84` refuses anyone who is not a System Manager, and the card is absent for everyone else. With the escape gone, a joiner stuck on a mandatory document is sent to the HR contact, who usually cannot change the tick. The route that does work, read in source, is that HR can create the Employee without the form (`_follow_the_employee` docstring: "a person can be hired without ever sending the form back"). The spec keeps the contact line as designed and flags the gap (Q4). Not checked: who at DTC is a System Manager.
4. **There are five settings words that go false, not four.** The design lists four strings in `portal.js` (lines 9603, 9605-9608, 9822-9826, 10076). **A fifth is in `hrms/hrms/alvoraa_org_structure/settings.py:400`**: label "Documents a joiner must answer for", help "They can send a photograph, or say they will bring it on their first day. Both are answers." It is served to HR Manager and System Manager by `get_cover_settings` (`settings.py:430-441`, `frappe.only_for(["HR Manager", "System Manager"])`). Included in US-18.
5. **The design says an existing test keeps `LABELS` and `_LABELS` equal. It does not.** `test_joiner_words_305.py` ties `joining.html` `LABELS` to `portal.js` `OCS_JOINER_READS` only (its docstring, lines 1-14; test at line 64). `_LABELS` in `joiner_public.py:518` has no test at all. Relabelling the second contact (Decision 6) touches three places (page, picker, `_LABELS`) and only two are guarded. US-10 adds the missing test.
6. **Page and server must ship together for ask 3.** If the server hard stop ships alone, the old page still shows "I will bring it on my first day" and the joiner is refused with no way forward. If the page ships alone, a crafted request still gets past. One release, one story (US-12).
7. **Ask 8 (new, 6 Dec: "Photo needs to be added to the employee profile photo") cannot ride on HR's Save the way the coordinator's note assumed.** The prefill fills an *unsaved* Employee form. The only way to put the joiner's picture on it is to point `Employee.image` at the joiner's own `File` row, and that row is deleted by the 45-day document clock and has no `attached_to_field`, so the picture would vanish and the next Desk save of that Employee would raise the `TypeError` documented in `employee_photo._keep_the_login_in_step` (`employee_photo.py:193-208`, read). So the carry-over has to be a copy made **after** HR's Save, which means inside HR's other deliberate, name-confirmed action: **Link the employee record** (`link_the_employee`). That is a change to the "the prefill reads, it never writes" shape. It is the smallest shape that works. It is flagged as DECISION D-8 for Surbhi (section 5.4); US-23 is written to that shape.
8. **This slice is large: 22 build stories, 79 points, 150 acceptance criteria.** It splits cleanly in two (section 5.3). Ask 7 (US-22, 8 points) is separate and blocked on counsel. Ask 8 (US-23) is **not** blocked and has no dependency on ask 7.

**What I read, this session:** `joiner_public.py` (all 662 lines), `joiner_invite.py` (lines 60-215, 500-650, 750-901), `joiner_to_employee.py` (all), `joiner_housekeeping.py` (355-387), `joining.html` (head, 318-330, 330-722), the submission DocType `.json` and `.py` (all), `alvoraa_joiner_submission.js` (all), `second_emergency_contact.py`, `employee_field_rights.py` (1-180), `field_app_limits.py` (30-110), `people_settings.py` (headings), `portal.js` (9548-9612, 9818-9828), `settings.py` (286-330, 398-441), the Access Log DocType `.json`, tests `test_joiner_078.py:1187`, `test_joiner_079.py:743-792`, `test_joiner_words_305.py`, `test_joiner_to_employee_082.py:250-285`, and the prototype's toolbar. **Frappe's own source is not in this checkout.** Where I rely on a Frappe behaviour (hash-suffixed file names, `get_newargs` dropping unknown arguments, how a permlevel-protected field is handled on save), the fact comes from 01c, which read it in `alv097a-bench`, and is marked `[per 01c]` or `[UNVERIFIED - engineer to confirm]`. **I opened no implementation file to change it.**

**Corrections to our own records (do not repeat the old claims):**

| Old claim | Correct, read in source |
|---|---|
| "The code and DTC are still at 30 days" (brief, old memory note) | Code is **180** (`settings.py:133`) and **45** (`settings.py:223`, `joiner_housekeeping.py:215`). Only DTC's own stored value is unchecked. Nothing about retention is in 098. |
| "HR User gains the Employee prefill from this slice" | `details_for_a_new_employee` has no role check; it needs `create` on Employee and `read` on the row (`joiner_to_employee.py:124-126`). HR User holds both today. This slice does not create it. |
| "Widen `HR_ROLES`" (brief) | Wrong: that one tuple (`joiner_invite.py:78`) gates five endpoints. See section 8. |
| "Keeping export at HR Manager protects emergency-contact data" | **False today.** HR User can already export the whole Employee table; our code strips `export` from Employee Self Service only (`employee_field_rights.py:176-179`). ALV-588 is a separate slice by her word. 098 changes no Employee permission and claims nothing here. |
| "Ask 6 needs a custom field" | Already built (item 2 above). |

## 1. Cross-module reach, personas, domain

| Area | Touched? | How |
|---|---|---|
| `alvoraa_portal` | **Yes, nearly all of it** | `joiner_public.py`, `joiner_invite.py`, `joiner_housekeeping.py` (one import), `joiner_to_employee.py` (docstrings and, for ask 8, the link step), `employee_photo.py` (**reused, not changed**: `_store`, `_keep_the_login_in_step`, `derive_thumbnail`), `www/joining.html`, `public/js/alvoraa_joiner_submission.js`, `public/js/ess/portal.js` (settings words), the submission DocType `.json`, the Access Log DocType `.json` (one Select option), one new patch, `field_app_limits` table test. |
| `hrms` | Two lines | `alvoraa_org_structure/settings.py:400` (label and help words). No logic. |
| `erpnext` (Employee) | **No schema, permission or hook change** | The prefill lands on `Employee`. Ask 8 sets `Employee.image`, its 48 px copy and `User.user_image` at the link step, using the existing standard `image` field. |
| `frappe` | None | No Frappe file is changed. |
| `alvoraa_goals`, `alvox_compensation` | No | Not touched. |
| New app / new DocType / new endpoint / new setting | **None** | See section 3. |

**HRMS domains:** onboarding (pre-hire) and org structure (Employee creation). **Not touched:** leaves, attendance, payroll, appraisals, goals, compensation, learning. The slice writes no date to `Employee` (`joiner_to_employee.py` module docstring, 082-SEC-1: a back-dated joining date marks absence for every day since). Unchanged.

**Personas:** Employee-joiner (a person with a temporary sign-in, not yet an employee) · HR User (new) · HR Manager · System Manager. CXO: nothing (no CXO screen shows anything from this slice). Line manager: not touched.

## 2. Question the ask

| Ask | Symptom or cause? | Check |
|---|---|---|
| Show every validation message, one page, visible Send | Cause traced in the brief: no Back control on any card, and the server's refusal names fields two cards away (`joining.html`, six cards). One page removes both. | Confirmed in code. |
| HR User can run it | Stated need; **the premise "DTC's HR staff hold HR User" is `[ASSUMPTION]`**, not checked. | Q5, Q7. |
| No "bring it on day one" | Her rule: the organisation already marks each document mandatory or optional; "this is only a softcopy". Counsel's Aadhaar voluntariness is recorded as a noted exception, her decision stands (brief §4). | Not re-opened. |
| What decision does the "Still needed" list drive? | The joiner's own next action. The system acts (shows and jumps); no manager sees it. | Fine. |

## 3. Gap analysis (what Frappe HR, ERPNext and our installed apps already do)

| # | Requirement | What already exists today (read) | Verdict | Cost |
|---|---|---|---|---|
| G1 | HR User runs invite, view, make employee, link, cancel | DocType gives HR User `read` only; HR Manager `read/write/create` (`.json` permissions). Frappe ignores shipped `DocPerm` rows once any `Custom DocPerm` exists (patch docstring `joiner_sign_in_replaces_the_link.py:17`). | **Configure**, delivered by **one patch** writing both tables. Rung: configuration. Rejected: JSON edit alone (silently ignored on a site with custom rows). | M |
| G2 | Export and purge stay HR Manager | One tuple `HR_ROLES` gates five endpoints. | **Extend**: a second, wider tuple used only by three endpoints. Rejected: widening `HR_ROLES`. | S |
| G3 | HR User sees no export/purge buttons; legacy field hidden | `refresh()` adds both buttons with no condition (`alvoraa_joiner_submission.js`, zero `has_role` calls per 01c). | **Extend** (JS, 3 lines + one `depends_on`). | S |
| G4 | `legal_hold` HR Manager and above only | `legal_hold` is a Check at permlevel 0, not read-only (`.json`). | **Configure** (field permlevel 1 + two permission rows in the same patch). | S |
| G5 | Durable record of "HR user made this login" | Access Log DocType exists, with Select `source` and a swallow-on-failure writer pattern (`_record_purge`). | **Extend**: one new Select option + one call. Rejected: a new log DocType; renaming the Access Log. | S |
| G6 | Every validation message | Frappe validates a `Data` field only when `options` is set, and that runs inside `doc.save()` which `save_draft` calls (`joiner_public.py:379`). `options` is unset on all four fields; no format check exists anywhere. | **Extend**: one Python function called only from `submit_invite`, one JS mirror. Rejected: `options` (breaks drafts); `ignore_validate` (skips `_refuse_a_revival`). | M |
| G7 | Remove "bring it on day one" | Eight places (section 9.1). | **Extend** (removal). Column and old values stay. | M |
| G8 | Hard stop follows the per-organisation setting | `alvoraa_joiner_required_documents` already marks mandatory vs optional (`joiner_public.py:72`, `_document_types`). | **Configure**: reuse it. **No new setting.** Server change only to stop counting a promise. | S |
| G9 | Exact file identity | `_sent_types` matches by substring (`joiner_public.py:238-252`). | **Extend** (a stricter comparison). Rejected: new field on `File`, mapping table. | S |
| G10 | Replace-on-retake, cap 12, byte ceiling 20 MB | Cap 6, no replace, no delete in `upload_invite_file` (no `delete_doc` in the file, per 01c). `delete_the_documents` already shows the delete call to copy. | **Extend** | M |
| G11 | One page, bar, disabled Send with reasons | Six hidden cards in one 35 KB HTML file (brief §2). | **Extend** (layout and script in the same file). Zero new requests. | M |
| G12 | Autosave | `save_draft` exists; the page calls it only at "Next". | **Extend** (page only) + one constant. | M |
| G13 | Rate limits 120 / 40 | Constants in decorators `limit=40` and `limit=20` (`joiner_public.py:321, 536`). | **Configure** (constants). | S |
| G14 | Shrink photos in the browser | Server already re-encodes at 1600 px / quality 82 (`joiner_public.py:615-617`). | **Extend** (about 20 lines of script). | S |
| G15 | Second emergency contact | **Already built** (ALV-495). | **Drop as a build item.** Pin and relabel only. | S |
| G16 | Aadhaar warning + five settings words | Settings card exists; sensitive-type warning pattern exists per design. | **Extend** (copy and one name match). | S |
| G17 | Ask 7: documents become Employee attachments | `joiner_to_employee.py` docstring: out of scope on Surbhi's word, 4 Nov 2026, pending 082-PRIV-1 and 082-PRIV-2. | **BLOCKED on counsel.** Own story, not in the build. | M |
| G18 | Ask 8: joiner's photo becomes `Employee.image` | Photo already stored at the employee treatment: `joiner_public.py:615-617` re-encodes a joiner photo with `employee_photo.STORED_EDGE`/`STORED_QUALITY`. `employee_photo.py` already owns `_store` (`:231`), `_keep_the_login_in_step` (`:193`), `derive_thumbnail` (`:274`), `on_employee_update` (`:297`), `remove_my_photo` (`:408`). Standard field `Employee.image` (`IMAGE_FIELD`, `:54`). | **Extend**: one copy step called from `link_the_employee`, reusing the four existing steps. No new image processing, no new field. | M |
| G19 | Counts screen, auto-link, "who is stuck" list, a "you cannot make employee records" fallback line, Remind, upload-on-behalf | None built; none asked. | **Drop.** | - |

**Verdict.** Of 18 requirements (G1-G18): **4 are configuration** (G1, G4, G8, G13); **12 are small extensions to existing code** (G2, G3, G5-G7, G9-G12, G14, G16, G18); **1 is already built** (G15); **1 is blocked** (G17). **Zero new DocTypes, zero new endpoints, zero new apps, zero new settings, zero new background jobs.** **Recommend dropping** the five items in G19 and the design's "Sent: {server file name}" idea (OPS-24 keeps the stored name off the screen).

## 4. Process flow

**4.1 HR (Desk, HR User or HR Manager)**

1. HR opens a new Alvoraa Joiner Submission, types the joiner's name and "Signs in with" (a mobile or an email), saves. *(needs `create`: new for HR User)*
2. HR presses **Make the sign-in**. Decision: does the caller hold HR Manager or System Manager **or HR User** (the wider tuple)? No: refused. Yes: continue. Decision: has the employer set its notice, contact and the two retention numbers? No: refused with the list. Yes: a `User` is created, the password is shown once, one Access Log row "Joiner sign-in made" is written (new).
3. HR sends the six-line message however they reach the person.
4. The joiner fills the form (4.2). HR watches the status turn **Submitted**.
5. HR presses **Make their employee record**, which opens a new unsaved Employee with the name and nine values (the three second-contact values included). HR types the real joining date and saves.
6. HR presses **Link the employee record**, picks the Employee, reads the named confirmation, confirms. Status becomes **Made an employee**; the joiner's sign-in closes. **New (ask 8):** if the joiner sent a photograph and that Employee has no picture yet, the photograph is copied onto the Employee as its profile picture in the same action, and the result message says so. If the photograph is gone (erased, or past the 45-day document clock) or the Employee already has a picture, nothing is copied and the message says why. *(needs `write` on the row: new for HR User)*
7. Unhappy paths: wrong person invited, so **Cancel this invite** (needs `write`); lost password, so cancel and make another; a joiner asks what is held or to be forgotten, so **Their rights** (HR Manager and System Manager only; an HR User sees no such menu); legal hold needs an HR Manager.

**4.2 Joiner (phone)**

1. Signs in at `/joining`. Reads the **notice** screen (the employer's words, two retention clocks, document names with "(optional)" where optional). Presses **Start**.
2. One page. Types details; each box saves quietly when the person leaves it **and the value changed**. Wrong or half-typed values are accepted as a draft.
3. Sends each document one at a time (camera or file). A photograph is shrunk in the browser first. A second file for the same document replaces the first.
4. The bar at the bottom says what is still needed and what to check, with the Send button muted until nothing is outstanding. Tapping a name jumps to it.
5. Decision at Send: does the page see anything outstanding? Yes: muted Send jumps to the first one and shows every line; **no request is made**. No: one `submit_invite` call.
6. Decision at the server: anything missing (a field, or a mandatory document held as a real file)? Anything wrong (format, too short)? Yes: one refusal naming labels, nothing written, still signed in. No: status **Submitted**, thank-you.
7. Unhappy paths: signal drops mid-typing (the text stays, retries 5/15/30 s, then "Try again"); 429 (no retry, wait shown); a file refused (the earlier file stays, the HR contact line shows); a mandatory document the person does not have (rings HR; HR may hire without the form or a System Manager may relax the tick, Q4); sign-in ended (the single "finished its job" screen).

## 5. Epic and user stories

**Epic E-098.** *As an HR person at a customer, I want to invite a new starter, get back a complete and correct record, and turn it into an employee, without needing an HR Manager, so that onboarding is not held up. And as a new starter on a cheap phone, I want one page that tells me exactly what is missing or wrong, so that I can send the form without ringing anyone.*

**Prototype screens (v2, approved by Surbhi; the prototype draws a Desk look-alike for HR):** PS-1 joiner notice · PS-2 joiner one page (details, documents, photo, footer) · PS-3 the Send bar, every state · PS-4 thank-you · PS-5 HR submissions list · PS-6 HR one submission (HR User and HR Manager switch) · PS-7 settings dialog and card (Aadhaar warning). Tenant variants in the toolbar: short, full, nothing-marked-Needed; contact variants: both, phone, email, none; signal good or dropped; phone or desktop.

### 5.1 Stories

Points use the backlog scale (1, 2, 3, 5, 8). **No story is an 8 except the blocked one.** Order of build in section 5.3.

| ID | As a ... I want ... so that ... | Points | ACs | Carries | Screens |
|---|---|---|---|---|---|
| US-1 | **HR User**: to create, read and edit a joiner submission, so that I do not need an HR Manager. *(patch, both permission tables, idempotent, reversible)* | 5 | 1-8 | SEC-2, SEC-3, OPS-32, OPS-33, OPS-35 | PS-5, PS-6 |
| US-2 | **System owner**: invite, cancel and counts open to HR User, and export and purge refused to HR User, so that the widening cannot reach the dangerous two. | 3 | 9-16 | SEC-1, SEC-4 (server half) | PS-6 |
| US-3 | **HR User**: to see no Export or Purge control, and **HR Manager** to keep both; the legacy "Bringing on the first day" field shows only when it holds a value. | 2 | 17-19 | SEC-4 (client half), B2 | PS-6 |
| US-4 | **HR Manager**: only HR Manager and above can set or clear a legal hold, so that a plain HR User cannot destroy or force a record's retention. *(Surbhi's decision, 6 Dec)* | 2 | 20-24 | SEC-5 | PS-6 |
| US-5 | **HR User**: to make the employee record from a submission, link it, and cancel an invite, so that I can finish the whole job myself. The second contact crosses with the rest. | 3 | 25-30 | PRIV-7 (pins) | PS-6 |
| US-6 | **HR Manager**: a durable record of which HR person made which login, so that it can be answered a year later. | 2 | 31-34 | PRIV-3 | none (data) |
| US-7 | **Joiner**: the notice, then one scrolling page, so that error and field share a screen. | 5 | 35-41 | brief ask 5, OPS-26 | PS-1, PS-2, PS-4 |
| US-8 | **Joiner**: a bottom bar that says what is still needed and what to check, keeps Send visible but muted, and jumps to each item. | 5 | 42-52 | brief ask 4, OPS-27 | PS-3 |
| US-9 | **Joiner**: my answers saved quietly as I go, with plain words when they are not, so that a dropped signal loses nothing. | 5 | 53-61 | OPS-15, OPS-16, SEC-12 (page half) | PS-3 |
| US-10 | **System**: the server judges format and length at Send only, names labels never values, and a draft accepts anything. | 5 | 62-72 | SEC-9, SEC-11 (part), brief ask 2 | none |
| US-11 | **Joiner**: a clear "Needed" or "Does not look right" line under each field, on leaving it. | 5 | 73-80 | brief ask 2, OPS-27 | PS-2, PS-3 |
| US-12 | **Joiner and HR**: a mandatory document can only be satisfied by a real file, the third button and the `bringing` path are gone, and the refusals no longer offer it. *(server and page, one release)* | 5 | 81-91 | SEC-6, PRIV-6, OPS-17 (wording), B1, B4, B6 | PS-1, PS-2, PS-4 |
| US-13 | **System**: a file satisfies exactly one document type, and the photograph's name cannot be mistaken for a document's. | 3 | 92-96 | SEC-7, OPS-19 | none |
| US-14 | **Joiner**: a retake replaces the earlier file all-or-nothing, up to 12 files, with the 20 MB ceiling intact. | 5 | 97-105 | SEC-8, PRIV-2, PRIV-4 (part), OPS-17 to OPS-22 | none |
| US-15 | **Joiner**: to see which file is held, swap it with one tap, and be told truthfully what happened when it fails. | 5 | 106-112 | OPS-24, PRIV-6 | PS-2 |
| US-16 | **Joiner on a poor signal**: a photograph shrunk before it is sent, so that a 10 MB camera file is not a dead end. | 3 | 113-115 | OPS-25 | PS-2 |
| US-17 | **Joiner**: higher limits (120 saves, 40 uploads an hour) so that I am not locked out of my own form. | 1 | 116-117 | OPS-14, OPS-23, OPS-36 | none |
| US-18 | **System Manager**: a warning when Aadhaar is set to "Must send" and the settings words true to the new rule. | 3 | 118-123 | PRIV-5, B1 | PS-7 |
| US-19 | **HR**: the second emergency contact distinct on the page and in messages, and pinned as built. *(already built; ask 6)* | 2 | 124-126 | PRIV-7, PRIV-1 (part), brief ask 6 | PS-2 |
| US-20 | **Joiner and HR**: nothing of mine in a log, a message, the browser or a new public door. *(static and flow guards)* | 2 | 127-133 | SEC-10, SEC-11, PRIV-1, PRIV-4 | none |
| US-21 | **Release owner**: proof the release landed on each stack, the rollback written, the pilot owned. | 3 | 134-140 | OPS-26, OPS-28 to OPS-31, OPS-33, OPS-34, OPS-37 | none |
| **US-23** | **HR**: the joiner's photograph becomes the new Employee's profile picture when I link the record, so that a new starter has a face on the chart from day one. *(ask 8; separate from ask 7)* | 5 | 141-150 | 078-PRIV-1 (employee can remove), 082-SEC-3 | PS-5, PS-6 |
| **US-22** | **BLOCKED on counsel (ALV-585)**: the joiner's uploaded **documents** become attachments on the Employee. | 8 | AC-B1 to AC-B4 | 082-PRIV-1, 082-PRIV-2 | none |

**Totals.** Build stories: **22** (US-1 to US-21, plus US-23) = **79 points**. Blocked: US-22, 8 points, **not in the build**. Acceptance criteria: **150** in the build, plus 4 drafts marked blocked.

**INVEST.** Every story has an owner persona, a testable AC list and fits one engineer in a few days. **Dependencies the build must respect:** US-1 and US-4 share one patch; US-2 before US-3; US-10, US-12, US-13 and US-14 (server) before the page stories US-7, US-8, US-9, US-11, US-15; **US-12 server and page halves ship in one release** (section 0, item 6). US-8 is the biggest page story at 5; it was not split because the bar, the jump, the muted Send and the contact line share one component and one test table.

**"Must not" stories, in the table above:** US-2 (HR User must not export or purge), US-3 (HR User must see no such control), US-4 (HR User must not set or clear a hold), US-10 (a draft must never be refused for format), US-12 (a crafted request must not send without a mandatory document), US-20 (no value in any log, message or browser store).

**YouTrack-ready table.** Summaries only (descriptions are the rows above; I did not create issues).

| Summary | Persona | Pts | Linked ACs | Linked requirements |
|---|---|---|---|---|
| 098 HR User can create/read/write joiner submission (patch, both tables) | HR User | 5 | 1-8 | SEC-2, SEC-3, OPS-32/33/35 |
| 098 Split role tuples: invite/cancel/counts wide, export/purge narrow | System owner | 3 | 9-16 | SEC-1 |
| 098 Desk form: hide Their rights from HR User; hide legacy field | HR User, HR Manager | 2 | 17-19 | SEC-4 |
| 098 legal_hold HR Manager and above only | HR Manager | 2 | 20-24 | SEC-5 |
| 098 HR User: make employee, link, cancel proven as a real role | HR User | 3 | 25-30 | PRIV-7 |
| 098 Access Log row "Joiner sign-in made" | HR Manager | 2 | 31-34 | PRIV-3 |
| 098 Joiner: notice then one page | Joiner | 5 | 35-41 | ask 5 |
| 098 Joiner: Send bar, muted Send, jump | Joiner | 5 | 42-52 | ask 4 |
| 098 Joiner: quiet autosave, 429 handling, leave prompt | Joiner | 5 | 53-61 | OPS-15/16 |
| 098 Server: format and length checks at Send only | System | 5 | 62-72 | SEC-9 |
| 098 Page: Needed and Does-not-look-right states | Joiner | 5 | 73-80 | ask 2 |
| 098 Hard stop on server; remove "bring it"; rewrite refusals | Joiner, HR | 5 | 81-91 | SEC-6, PRIV-6 |
| 098 Exact file identity; photograph reserved name | System | 3 | 92-96 | SEC-7, OPS-19 |
| 098 Replace-on-retake, 12 files, 20 MB | Joiner | 5 | 97-105 | SEC-8, PRIV-2 |
| 098 Page: held file, swap, honest failure words | Joiner | 5 | 106-112 | OPS-24 |
| 098 Browser photo shrink | Joiner | 3 | 113-115 | OPS-25 |
| 098 Limits 120 / 40 | Joiner | 1 | 116-117 | OPS-14/23 |
| 098 Settings: Aadhaar warning + five strings | System Manager | 3 | 118-123 | PRIV-5 |
| 098 Second emergency contact: pin, labels (ask 6 already built) | HR | 2 | 124-126 | PRIV-7 |
| 098 Guards: no values in output, nothing in browser, no new door | All | 2 | 127-133 | SEC-10/11, PRIV-1 |
| 098 Release proof, rollback, pilot | Release owner | 3 | 134-140 | OPS-26..37 |
| 098 Ask 8: joiner photo becomes Employee profile picture at link; photo-screen sentence | HR | 5 | 141-150 | 078-PRIV-1 |
| 098 BLOCKED (ALV-585) Ask 7: documents to Employee | HR | 8 | AC-B1..B4 | 082-PRIV-1/2 |

### 5.2 Ask 7 stays blocked and detachable

US-22 shares no code path with any other story. Its ACs (AC-B1 to AC-B4, section 9) are drafts and **are not part of the Definition of Done for this slice**. The mechanics DevOps recorded (OPS-1; copy, do not re-point) are noted there. **Do not start it** until counsel answers 082-PRIV-2 in writing and 082-PRIV-1 (who can read an Employee) is closed. Dropping it unpicks nothing.

### 5.3 Suggested two waves (a recommendation, hers to overrule)

| Wave | Stories | Why it can ship alone |
|---|---|---|
| **A: server and HR side** (ask 1, the server half of 3, validation rules, files) | US-1, 2, 3, 4, 5, 6, 10, 13, 14, 17, 19, 20 | HR User works; the server can refuse bad values. **But the old page still shows "I will bring it", so US-12's server half stays out of wave A.** |
| **B: the joiner page and the hard stop** | US-7, 8, 9, 11, 12, 15, 16, 18, 21, 23 | One page, bar, autosave, validation lines, hard stop on both sides. |

If she wants one release, the order inside it is the dependency order above. US-23 sits in wave B only because it follows US-13 (the photo's reserved name) and US-14.

### 5.4 Decisions for Surbhi (flag, do not rule)

| # | Decision | My recommendation | Blocks |
|---|---|---|---|
| **D-8** | **WARNING, shape of ask 8.** The prefill cannot carry the picture (unsaved form; the joiner's file is deleted by the 45-day clock and has no thumbnail or login sync). So the picture is copied at **Link the employee record**, after HR's own Save. That means the link step writes `Employee.image`, its 48 px copy and `User.user_image`, as HR's confirmed action, which is a step beyond "the prefill reads, it never writes". | Accept. It is HR's explicit, name-confirmed action; the caller must already hold `write` on that Employee (`link_the_employee` checks `person.check_permission("write")` first); the File insert is the one `ignore_permissions` `_store` already carries. Alternative: a separate "Use their photo" button on the submission form (one more click, same code, more HR trips). | US-23 |
| **D-9** | **SETTLED by Surbhi, 6 Dec (was a COMPLIANCE question).** Add one line on the photo screen saying what the picture is for. The line already exists at `joining.html:233` (read) but says "on the organisation chart" and never says it becomes the staff photo. **Agreed wording, verbatim:** "This becomes your staff photo - the picture colleagues see next to your name in the portal once you join. It is not used for anything else, and nobody checks your face against it. You can skip it and add one later." (The page uses a long dash where this file writes " - ".) The **retention line at `joining.html:279` does not change** ("A photograph of an identity card is deleted sooner - after {1} days"): a face is not an identity card, and the two clocks (180 and 45) stay as counsel set them. I am not a lawyer. | Nothing open. AC-149, AC-150. Note: the **prototype v2 still draws the old sentence** (`prototype-v2.html` line 272); the approved words now differ from the prototype by her instruction, so this is a recorded, agreed difference. | - |
| D-6 / D-8-old | Relabel the second contact ("Second contact: how they are related to you", "Second contact: their phone number") and rename "Must answer for" to "Must send". Both are in the approved prototype; she said "Rest the design is fine". | Treated as approved `[ASSUMPTION]`; four-string reversible edit. | US-19, US-18 |

## 6. Data model

**No new DocType. No new field on `Employee`. No new setting. No new column on any table except the three permission-metadata and option edits below.** Each change says why an existing thing cannot carry it.

### 6.1 `Alvoraa Joiner Submission` (`alvoraa_joiner_submission.json`)

| Change | Detail | Why an existing field cannot carry it |
|---|---|---|
| `legal_hold` | `permlevel` 0 to **1** (Check, default 0, unchanged otherwise). | It is the field being protected; the move is the protection (her decision 1, 6 Dec). `[UNVERIFIED - engineer to confirm]` that editing our own DocType JSON moves the live level on migrate with no Property Setter in the way; read the live meta back (AC-24). |
| `bring_on_day_one` | Add `depends_on: eval:doc.bring_on_day_one`. Stays `Small Text`, `read_only: 1`, label "Bringing on the first day". Column and values untouched. | Hide-when-empty needs only this. No migration. |
| Permission rows | See section 8.1. HR User gains `write` and `create` at level 0; HR Manager and System Manager gain a level-1 row (read, write) for `legal_hold`. Written by one patch into **both** `DocPerm` and `Custom DocPerm`. | The shipped JSON is ignored on any site with a `Custom DocPerm` row for the DocType. |
| `mobile`, `personal_email`, `emergency_phone`, `second_emergency_phone` | **`options` stays unset on all four. A test fails if anyone sets it.** | Setting `options` would run Frappe's check inside the draft save. |
| `current_address`, names, relations | Unchanged. | - |

All 29 fields are otherwise untouched. (Count read from the `.json`: 29 entries in `fields`, including three Column Breaks and two Section Breaks.)

### 6.2 `Alvoraa Photo Access Log` (`alvoraa_photo_access_log.json`)

| Change | Detail | Why |
|---|---|---|
| `source` Select | Append one option, **"Joiner sign-in made"**, after the existing eight (read: Check-in photo, Employee document, Expense bill, Day-fix evidence, Joiner export (masked), Joiner export (not masked), Joiner purge, Register signature photo). | A Select option is the whole of the change; a new DocType or a rename was rejected (01c PRIV-3: "do not rename it"). |
| Reader visibility | Unchanged: HR Manager and System Manager hold `read/report/export`; HR User holds nothing (read in `.json`). The new rows name an HR user and a submission, so **HR Manager gains the ability to see who made each login**. Listed in 16.3. | - |

### 6.3 `Employee` and `User` (ask 6 and ask 8; no schema change)

| Item | State |
|---|---|
| `alvoraa_second_person_to_be_contacted`, `alvoraa_second_relation`, `alvoraa_second_emergency_phone_number` | Already created by `second_emergency_contact.py` (Data, Data, Data with `options: "Phone"`), permlevel 0, on `SELF_EDITABLE`. **Pinned, not changed.** |
| `Employee.image` | Standard field (`IMAGE_FIELD`, `employee_photo.py:54`). Written at link by US-23. |
| 48 px copy | A `File` with `attached_to_field = THUMB_FIELD`, made by `derive_thumbnail`. |
| `User.user_image` | Set to the same URL by `_keep_the_login_in_step`, only when the Employee has a `user_id`. |

### 6.4 Constants and limits (code, not settings)

| Name | Today (read) | After | Where |
|---|---|---|---|
| `MAX_FILES_PER_JOINER` | 6 (`joiner_public.py:95`) | **12** | with a code comment saying 12 exists for retakes and lost replies, not to hold more identity documents (01c PRIV-2) |
| `MAX_BYTES_PER_JOINER` | 20 MB (`:96`) | **20 MB, pinned** | the total excludes the file being replaced |
| `MAX_FILE_BYTES` | 5 MB (`:94`) | unchanged | per file |
| `save_draft` limit | `limit=40` (`:321`) | **120** per joiner per hour | `__alvoraa_limit__` = `("joiner_token_key", "user", 120, 3600)` |
| `upload_invite_file` limit | `limit=20` (`:536`) | **40** | `("joiner_token_key", "user", 40, 3600)` |
| `open_invite` | 40 | unchanged | |
| `submit_invite` | 10 | unchanged | |
| HR endpoints | 30 an hour on `make_sign_in`, `cancel_invite`, `details_for_a_new_employee`, `link_the_employee` | unchanged | OPS-36 |
| Browser photo shrink | none | 1600 px longest edge, JPEG quality 82, never enlarge | the same numbers as `joiner_public.py:615-617` |

### 6.5 Rules of format and length (the oracle for AC-62 to AC-80)

Applied **only at `submit_invite`**, **only to a non-empty value of a field HR asked for**, after trimming leading and trailing whitespace. Digits means ASCII `0-9` **in both Python and JavaScript** (Python's `\d` also matches Devanagari digits and JavaScript's does not; use an explicit `[0-9]` or the two would disagree).

| Field (column) | Rule | Reason sentence on the page (from design 14.2; English only) |
|---|---|---|
| Your mobile number (`mobile`) | Remove spaces, hyphens, dots and round brackets. Anything else that is not a digit, or a `+` as the very first character, is refused. **If it starts `+91`:** the rest must be a valid Indian mobile (below). **If it starts `+` and another code:** 8 to 15 digits after the `+`. **No `+`:** if it is 12 digits starting `91`, drop `91`; else if it is 11 digits starting `0`, drop the `0`. What remains must be **exactly 10 digits, first digit 6, 7, 8 or 9.** A landline is refused. | fewer than 10: "This number looks too short. An Indian mobile number has 10 digits." · more than 10: "This number looks too long. An Indian mobile number has 10 digits." · first digit 0-5: "An Indian mobile number starts with 6, 7, 8 or 9. Check the first digit." · letters: "A phone number can only have digits. Remove the letters." · other symbols: "Use digits only. You can use spaces and a + at the start." · `+` other code, outside 8-15 digits: "This number does not look right. Check the country code and the digits." |
| Their phone number, Second contact: their phone number (`emergency_phone`, `second_emergency_phone`) | Remove the same punctuation, allow a leading `+`. **8 to 15 digits.** Landlines allowed. | under 8: "This number looks too short. Add the area code if it is a landline." · over 15: "This number looks too long. Check the digits." · letters and symbols: the same two sentences as above. |
| Your email (`personal_email`) | No whitespace anywhere; exactly one `@`; something before it; after it at least one dot with text on both sides of every dot (`^[^@\s.]+(\.[^@\s.]+)+$` on the part after the `@`). **This is our own rule, not Frappe's `validate_email_address`**, whose strictness I could not read here (not in this checkout). | space: "An email cannot have a space in it. Remove the space." · no `@` or two: "This email has no @. It should look like name@example.com." · otherwise: "This email looks unfinished. Check what comes after the @." |
| Where you live now (`current_address`) | **At least 5 characters** after trimming (spaces inside count). Her decision, 6 Dec 2026 - she moved it from 6 to 5 so a real five-letter town (`Delhi`, `Noida`, `Patna`) is not refused. | "This address looks too short. Add your house or village, and your town or district." |
| Your full name, Who to ring in an emergency, Second emergency contact (`full_name`, `emergency_contact_name`, `second_emergency_contact_name`) | **At least 2 characters.** | "This name looks too short. Write the full name." |
| How they are related to you (both) | **No minimum.** "Ma" is real. | - |

"Too short" and "wrong format" are **one state** (her decision): same place, same colour, same clearing rule, same bar entry. No junk-text check ("aaaaaaaa" passes); HR can query it.

### 6.6 The shared fixture (test oracle; both the Python test and the page test read this one file)

| Field | Accepted | Refused |
|---|---|---|
| mobile | `98100 00000`, `+91 98100 00000`, `098100 00000`, `919810000000`, `+44 7911 123456` | `98100`, `98100 000000`, `5123456789`, `98100abc00`, `98100#0000`, `011 2345 6789`, `+91 5123456789`, `+91 98100`, `+44 123`, `९८१००००००००` (Devanagari digits) |
| emergency phone (both) | `011 2345 6789`, `+91 98100 00000`, `12345678` | `123`, `1234567`, `1234567890123456`, `98100abc` |
| email | `ravi@x.com`, `a.b@c.co.in` | `ravi@`, `ravi.example.com`, `ravi kumar@x.com`, `ravi@x`, `ravi@@x.com`, `@x.com`, `ravi@.com` |
| address | `Vill Dhani`, `Rampur, UP`, `Rampur` (6), `Delhi` (5), `Noida` (5), `Patna` (5) | `Agra` (4), `R`, whitespace only |
| name | `Om`, `Li` | `R` |
| relation | `Ma`, `Wife`, `` (empty, any) | none |
| **Draft save of every refused value above** | saved, no error, read back unchanged | none |

(Design 14.8 listed `Rampur` as refused under the old 10; that row is **superseded twice**. Under 10 both `Rampur` and `Delhi` were refused; under the interim 6 `Rampur` passed and `Delhi` did not; under **her settled 5** both pass and the first refusal is a four-character value such as `Agra`. See section 0, item 1.)

## 7. States and transitions

**No state, status value or transition is added or changed.** The existing status Select is `Invited`, `Submitted`, `Made an employee`, `Expired`, `Cancelled` (read in `.json`). Terminal states: `Made an employee`, `Expired`, `Cancelled`, none reversible (`_refuse_a_revival`; `TERMINAL` at `alvoraa_joiner_submission.py:24`). The brief's "no workflow states for completeness" holds: I add none.

| State | Who moves it out | By what | Read-only after | Notified |
|---|---|---|---|---|
| Invited | joiner (Send), HR (cancel, link), the daily job (expire) | `submit_invite`, `cancel_invite`, `link_the_employee`, `expire_the_dead_sign_ins` | none | nobody new |
| Submitted | HR | link, cancel | the joiner's answers (`save_draft` refuses after `submitted_at`) | nobody new |
| Made an employee, Expired, Cancelled | nobody | terminal | all | the joiner's sign-in is closed by `end_the_sign_in` |

What changes **inside** `Submitted`: the joiner's own documents stay open after Send on the server (docstring, "Documents stay open after Send"), unchanged. The page cannot add one after Send (B4) and does not claim to.

## 8. Permission and visibility matrix

### 8.1 `Alvoraa Joiner Submission` rows (the target state after the patch)

| Role | Level | read | write | create | delete | export | report | import | share | Source |
|---|---|---|---|---|---|---|---|---|---|---|
| System Manager | 0 | 1 | 1 | 1 | 1 | 1 | 1 | 0 | 0 | shipped, unchanged |
| System Manager | **1** | **1** | **1** | 0 | 0 | 0 | 0 | 0 | 0 | **new, for `legal_hold`** |
| HR Manager | 0 | 1 | 1 | 1 | 0 | **0** | **0** | 0 | 0 | shipped; `report`/`export` already stripped by `joiner_sign_in_replaces_the_link.py` (`_narrow_the_rows`) |
| HR Manager | **1** | **1** | **1** | 0 | 0 | 0 | 0 | 0 | 0 | **new** |
| **HR User** | 0 | 1 | **1 (new)** | **1 (new)** | **0** | **0** | **0** | **0** | **0** | patch; `if_owner` 0 |
| HR User | 1 | none | none | none | none | none | none | none | none | **no row: fail closed** |
| Alvoraa Joiner (the joiner role) | any | **no row anywhere, by design** (asserted statically by `test_joiner_079`) | | | | | | | | unchanged |
| Everyone else (Employee, Employee Self Service, line managers, CXO without System Manager) | any | none | none | none | none | none | none | none | none | unchanged |

### 8.2 The five endpoints behind `HR_ROLES`, and HR User's expected answer

`HR_ROLES = ("HR Manager", "System Manager")` at `joiner_invite.py:78`, read by `_require_hr()` (`:151-157`), imported by `joiner_housekeeping.py:374`. **`HR_ROLES` stays exactly as it is.** Recommended: a new, separately named tuple `("HR User", "HR Manager", "System Manager")` used by exactly three endpoints `[Recommendation: name is the engineer's]`.

| # | Endpoint (line) | Today | **HR User after** | HR Manager | System Manager | Employee-only / no HR role | Gate after |
|---|---|---|---|---|---|---|---|
| 1 | `make_sign_in` (`joiner_invite.py:515`, POST, 30/h) | HR Manager, System Manager | **ALLOWED** | allowed | allowed | refused | the wide tuple |
| 2 | `cancel_invite` (`:636`, POST, 30/h; also needs `write` because it calls `doc.save()`) | same | **ALLOWED** (needs the new `write`) | allowed | allowed | refused | the wide tuple |
| 3 | `export_submission` (`:770`, **GET-reachable**, `@frappe.whitelist()` with no `methods`) | same | **REFUSED** | allowed | allowed | refused | `HR_ROLES`, unchanged |
| 4 | `purge_submission` (`:895`, POST) | same | **REFUSED** | allowed | allowed | refused | `HR_ROLES`, unchanged |
| 5 | `joiner_counts` (`joiner_housekeeping.py:374-376`, GET) | same | **ALLOWED** (her decision 1) | allowed | allowed | refused | the wide tuple |

Refusals go through `hrms.alvoraa_hr_core.access.refuse` so they reach the `"security"` logger. **The logged endpoint name must be the endpoint refused**: today `_require_hr` hard-codes `f"{ENDPOINT}.make_sign_in"` (`:157`), so a refused export would be logged as a refused make_sign_in. Pass the name in, or use one check per endpoint. `joiner_counts` today raises a bare `PermissionError` and does not use `refuse`; keeping that is acceptable.

**The control is the server.** The client change (US-3) is honesty and usability; an endpoint is reachable by `curl`.

### 8.3 Other HR-side calls (no role tuple; rights are real Frappe permissions)

| Call | Gate (read in source) | HR User |
|---|---|---|
| `details_for_a_new_employee` (`joiner_to_employee.py:~108`) | `create` on Employee, then `read` on the row with the document (User Permissions apply) | **Already allowed today** (not created by this slice) |
| `link_the_employee` (`:~150`) | `write` on the row (**new for HR User**), `write` on the target Employee, then a row lock | Allowed after the patch |
| Employee fields the prefill touches | the nine values are level 0; `first_name` is level 2; **HR User writes levels 0, 2 and 3 and not level 1** (`employee_field_rights.py:49-58, 150-154`: `LEVEL_2_WRITERS`, `LEVEL_1_ROLE = "HR Manager"`) | Can save the prefilled Employee by our own rules. **DTC's 18 hand-made rows are not read (Q5): AC-29.** |
| The four joiner endpoints | session-bound through `_mine()`, no argument selects a row | joiner only |

### 8.4 Who must NOT see or do what (negative cases, each has an AC)

| Must not | Who | AC |
|---|---|---|
| Export a joiner's held details | HR User; everyone without HR Manager or System Manager | 9, 12, 13 |
| Purge (erase on request, ignores legal hold) | HR User; everyone without HR Manager or System Manager | 9, 12, 14 |
| Set or clear `legal_hold` | HR User | 20, 21 |
| Delete a submission row, report or export the list from Desk | HR User and HR Manager (System Manager only) | 1, 5 |
| See a "Their rights" menu | HR User | 17 |
| Read another joiner's row, or list any | the joiner | 128 (existing `_mine()`; endpoint count pinned) |
| Read the Access Log (including the new rows) | HR User | 34 |
| Send without a mandatory document by any request shape | the joiner | 81, 83 |
| Have a value of theirs in a log, error, notification or browser store | the joiner | 127, 130, 131 |
| See any new personal data of another person | everyone | 16.3 |
| **Be told that keeping export at HR Manager protects emergency-contact data** | everyone reading our copy | 133 (and section 0) |

## 9. Acceptance criteria

**How to read.** Each AC is Given / When / Then with an observable oracle (a returned value, a stored row, a DOM node, an HTTP status, a file on disk). Names of tests are the test engineer's to choose; every row here is a requirement for a test that **has failed for the right reason before it is trusted** (CLAUDE.md §0, habit 5). Rules and fixture: sections 6.5 and 6.6. Wording: section 13. Tests that sign in as a role name the role and the site in the test name (an empty result usually means the wrong role).

### 9.1 What stays and what goes: the eight places "bring it on day one" lives (for US-12, AC-86)

| # | Place (read) | Decision |
|---|---|---|
| 1 | The third button, `data-bring` (`joining.html:576-577`, handler `:625-629`) | **Removed** |
| 2 | The browser list `BRING` (`:341`, used `:618-628, 654, 701`) | **Removed** |
| 3 | `submit_invite(..., bringing=None)` parameter and its write (`joiner_public.py:415, 436-446`) | **Removed.** Drop the parameter; a crafted `bringing` is ignored and never stored `[per 01c; Frappe drops unknown arguments: UNVERIFIED]`. |
| 4 | The stored column `bring_on_day_one` | **Kept as history.** Old values stay. Hidden on the HR form unless it holds a value. |
| 5 | "Counts as answered": `what_is_still_needed` (`:491-496`) and `open_invite` `documents_done` (`:302-303`) | **Removed.** A promise satisfies nothing. |
| 6 | Thank-you and summary strings (`S.bring`, `S.bringing`, `S.summary_bring`, `S.bring_list`, the "Check and send" card, `S.still_works` "come back and send a document you promised") | **Removed**, except the legacy line "Bring on your first day: {0}." shown on the thank-you **only** when `open_invite.promised` is non-empty (an older row). |
| 7 | Read-back: `open_invite` returns `"promised"` (`:280`); `submit_invite` returns `"bringing"` (`:469`) | `promised` **kept as history** (feeds the legacy thank-you line only); `submit_invite`'s `bringing` key **removed**. |
| 8 | HR export `bringing_on_the_first_day` (`joiner_invite.py:787`) and erase (`alvoraa_joiner_submission.py:170`) | **Kept**, unchanged. Export still reports history; erase still clears it. |

### 9.2 Acceptance criteria

#### US-1 HR User holds read, write, create (patch)

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-1 | **Given** a site whose DocType has only shipped rows, **when** a user whose only role is HR User is asked `frappe.has_permission` for each of read, write, create, delete, export, report, import, share on `Alvoraa Joiner Submission`, **then** read, write, create are true and the other five are false. | The 8-value vector, in a test named with role and site. |
| AC-2 | **Given** a site with a `Custom DocPerm` row for HR User on this DocType with `export = 1`, **when** the patch runs, **then** that row has export 0 and read, write, create 1, in the `Custom DocPerm` table; the shipped table is also correct. | Rows read back from both tables. |
| AC-3 | **Given** the patch has run, **when** it runs a second time, **then** no row for this DocType in either table changes. | `modified` of every row identical before and after. |
| AC-4 | **Given** a `Custom DocPerm` row for an unrelated role on this DocType, **when** the patch runs, **then** that row is byte-identical afterwards; no row on any other DocType (Employee included) changes. | Row diff empty. |
| AC-5 | **Given** the shipped `.json`, **then** HR Manager and HR User hold neither `report` nor `export`, HR User holds no `delete`, System Manager keeps `export`, `report` and `delete`. *(Extends `test_joiner_079.py:743-762`; do not relax it.)* | Static assertions on the JSON. |
| AC-6 | **Given** HR User A created a submission, **when** HR User B (only role HR User) opens it, **then** B can read it. The HR User row has `permlevel 0` and `if_owner 0`. | `get_doc` as B succeeds; row flags. |
| AC-7 | **Given** the patch has run on a site that already had a hand-made HR User row, **when** the reverse step runs, **then** only the rows the patch itself created are removed, the hand-made one survives, and a second reverse changes nothing. | Both tables before/after. |
| AC-8 | **Given** a release, **then** the notes print, per site, the count of HR User rows on this DocType in each table and their eight flags, and the same for the two level-1 rows. | Printed values in `03-implementation-notes.md` / release note. |

#### US-2 Role split (the heart of ask 1)

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-9 | **Given** four real users (only HR User; only HR Manager; System Manager; only Employee), **when** each calls each of the five endpoints in 8.2, **then** the outcomes are exactly the grid in 8.2: `make_sign_in`, `cancel_invite`, `joiner_counts` allowed for the first three and refused for Employee-only; `export_submission` and `purge_submission` **refused for HR User**, allowed for HR Manager and System Manager, refused for Employee-only. | 20 assertions, one per cell, driven by a list of endpoint names. |
| AC-10 | **Given** the source, **then** `HR_ROLES` equals `("HR Manager", "System Manager")`; a second, differently named tuple holds HR User; the gate used by `export_submission` and `purge_submission` does not contain `"HR User"`; the three widened endpoints do use the wide one. A sixth endpoint calling either gate without a row in AC-9's list fails the test. | Static test over `joiner_invite.py` and `joiner_housekeeping.py`. |
| AC-11 | **Given** the split is reverted in a scratch copy (all five on the wide tuple), **when** AC-9 runs, **then** the HR-User-export and HR-User-purge cells fail. | The failure shown once, then the split restored. |
| AC-12 | **Given** HR User calls `export_submission`, **when** refused, **then** a record reaches the `"security"` logger naming `joiner_invite.export_submission` (not `make_sign_in`); the same for `purge_submission`. | Handler-captured log record (note ALV-391: whether the file on production is written is not fixed here; see 15). |
| AC-13 | **Given** HR User, **when** they request `export_submission` by `GET` and by `POST` over real HTTP, **then** both return 403, no download body, and **no** Access Log row is written. | HTTP status; row count unchanged. |
| AC-14 | **Given** HR User, **when** they call `purge_submission` on a row holding details, **then** it is refused, the stored values are unchanged, `erased_on` is empty, no Access Log row is written. | Row read back. |
| AC-15 | **Given** HR User and a row with a name and "Signs in with", **when** they call `make_sign_in`, **then** a `User` exists with the joiner role, `doc.user` is set, the response carries the password once, and the password appears in no log record. | `User` row; response; captured log. |
| AC-16 | **Given** HR User, **when** they call `joiner_counts`, **then** the response has `days`, `links_issued`, `submissions`, `invariant_holds`; for Employee-only it raises `PermissionError`. | Response keys; exception. |

#### US-3 Desk form

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-17 | **Given** HR User opens any submission on the Desk form, **then** no button labelled "Export everything held" or "Purge on their request" and no "Their rights" group exists in the DOM. | DOM query = 0. |
| AC-18 | **Given** HR Manager, and separately System Manager, **then** both buttons exist under "Their rights" (Purge only when `erased_on` is empty). | DOM query. |
| AC-19 | **Given** a row with empty `bring_on_day_one`, **then** the field "Bringing on the first day" is not shown; **given** a row holding a legacy value, **then** it is shown read-only. | DOM; `depends_on` in the JSON. |

#### US-4 `legal_hold`

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-20 | **Given** HR User and a row with `legal_hold = 0`, **when** they try to set it to 1 through `frappe.client.set_value` **and** through `doc.save()`, **then** the stored value is still 0. | `db.get_value`. (Frappe may reset the value silently rather than throw `[UNVERIFIED]`; the oracle is the stored value, not an exception.) |
| AC-21 | **Given** HR User and a held row, **when** they try to clear it by both paths, **then** the stored value is still 1. | Same. |
| AC-22 | **Given** HR Manager, and separately System Manager, **then** each can set and clear it. | Stored value. |
| AC-23 | **Given** HR User and a held `Submitted` row, **when** they link an Employee, and separately cancel another held row, **then** both succeed and `legal_hold` stays 1. | Status and hold read back. |
| AC-24 | **Given** a migrated site, with and without a `Custom DocPerm` row for the DocType, **then** the live meta says `legal_hold.permlevel == 1`; **and** an aged held row survives `run_daily` (the erase job still skips a held row; `joiner_housekeeping.py:90`, `erase` returns False). | `frappe.get_meta`; row survives. |

#### US-5 HR User: make, link, cancel, second contact crosses

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-25 | **Given** HR User (only role) and a `Submitted` row with all nine values, **when** they call `details_for_a_new_employee`, **then** the payload has exactly ten keys (`first_name` plus the nine `COLUMN_FOR_TICK` keys, **including the three second-contact keys** with the row's values) and no date and no `image` key. | `set(got) == set(COLUMN_FOR_TICK) | {"first_name"}`. |
| AC-26 | **Given** that payload plus the fields HR types (joining date, gender, date of birth, company), **when** HR User inserts the Employee, **then** it saves, and the three second-contact fields on the saved Employee equal the submission's. *(Run on the empty test site with default permissions.)* | Saved `Employee` read back. |
| AC-27 | **Given** HR User and a `Submitted` row, **when** they call `link_the_employee`, **then** status is `Made an employee`, `employee` is set, the joiner's sign-in is closed. | Row and `User`. |
| AC-28 | **Given** HR User and an `Invited` row, **when** they call `cancel_invite`, **then** status is `Cancelled`, `cancel_reason` is set, the sign-in is closed. | Row and `User`. |
| AC-29 | **Given** **a copy of DTC's data with DTC's own hand-made Employee permission rows** (not the empty test site), **when** a real HR User saves the prefilled Employee, **then** it saves. **If it does not, stop: this is the brief's kill criterion** and ask 1 is bigger than this slice. | **Manual run, result and date written in the test report.** Not checked by me. |
| AC-30 | **Given** this slice's diff, **then** no `DocPerm` or `Custom DocPerm` row on `Employee` changes, the three second-contact fields stay at permlevel 0 and in `SELF_EDITABLE`, and a test **records the truth that HR User holds `export` on Employee today** with a comment naming ALV-588, so removing it later is a visible decision. | Row diff empty; pin tests. |

#### US-6 Durable record of who made a login

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-31 | **Given** HR User calls `make_sign_in` successfully, **then** exactly one Access Log row exists with `source = "Joiner sign-in made"`, `reference_name` = the submission, `viewed_by` = that user. | Row count and fields. |
| AC-32 | **Given** the row write is forced to fail, **then** the invite **still succeeds** (follow the purge pattern, not the export pattern) and an Error Log row is written. | Return value; Error Log. |
| AC-33 | **Given** the joiner is later erased (`erase()`), **then** the Access Log row still exists. | Row survives. |
| AC-34 | **Given** HR Manager, and separately System Manager, call `make_sign_in`, **then** each call writes one row (no per-day dedupe); **and** a user whose only role is HR User cannot read those Access Log rows (the DocType gives them no row). | Counts; `has_permission` false. |

#### US-7 Notice, then one page

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-35 | **Given** a signed-in joiner, **then** the first screen shows the employer's notice, the two retention numbers and the asked document names with "(optional)" after each optional one, and **no input box exists before Start is pressed**. | DOM: zero inputs on screen 1. |
| AC-36 | **Given** Start is pressed, **then** one page holds, in order, the details card, the documents card (only if documents are asked), the photo card, the footer, and the fixed bar; there is **no** "Next", no "Back", no step list and no "Check and send" card. | DOM: buttons "Next", "Skip this" = 0; ids for the step list and summary absent. |
| AC-37 | **Given** a Needed field, **then** it shows the amber **Needed** chip and `aria-required`; the legend "Anything marked Needed has to be filled in before you can send the form. You can leave the rest blank." shows only when something is Needed; a document shows **Needed** or grey **Optional** and the two section sentences of 13.2, once per section. | DOM text. |
| AC-38 | **Given** the photo card, **then** it carries the chip **Optional** and two buttons ("Take a photo", "Choose a file"), and no "Skip this". | DOM. |
| AC-39 | **Given** a tenant that asks for both contacts, **then** the labels are "Second emergency contact", "Second contact: how they are related to you", "Second contact: their phone number". | DOM; equals `_LABELS` and `portal.js` (AC-70, AC-122). |
| AC-40 | **Given** a tenant where HR marked nothing Needed, **then** no legend and no Needed chip show, and the bar lists the one item "At least one answer, or one document" until one answer or one document exists. | DOM. |
| AC-41 | **Given** DTC's real tick list on a real phone at 390 px, **then** the page is **at most four screens** (4 x 758 px); the worst-case prototype measured 3,324 px (4.4) with all eight rule-bearing fields wrong at once, 3,055 (4.0) with two wrong, 2,972 (3.9) with none. | **Manual measurement before build is called done.** Fail: kill criterion; cheapest cut is the rights footer (about 230 px) behind a link. Not measured by me. |

#### US-8 The Send bar

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-42 | **Given** outstanding items, **then** the bar heading is "Still needed (m)" if only missing, "To check (w)" if only wrong, "Still needed (m), to check (w)" if both, and "✓ Everything needed is in" if none; the button reads "Send to {HR name}" in every state. | DOM text for all four cases. |
| AC-43 | **Given** any outstanding item, **then** Send has `aria-disabled="true"`, **not** the `disabled` attribute, and is focusable and tappable; it is solid only when nothing is outstanding. | DOM attributes. (Surbhi's "disabled" is built as muted and `aria-disabled` so the page can explain itself; the prototype does the same.) |
| AC-44 | **Given** three or more outstanding items, **then** the bar shows the first name and "+ N more"; the button has `aria-expanded` and `aria-controls`; opening lists every name as a row of at least 44 px; Escape closes and returns focus; the bar is at most **195 px** at 390 px with 12 outstanding. | DOM; measured height. |
| AC-45 | **Given** an item in the bar, **when** it is tapped, **then** the field (or a document's first button) is scrolled clear of the bar and focused, and its line appears. The item is a `<button>`, not an `#` link. | DOM; no history entry added. |
| AC-46 | **Given** muted Send is pressed, **then** the page jumps to the first outstanding item in page order, every outstanding field gets its line, the message reads "Not sent yet. {m} still need an answer and {w} do not look right. Nothing has been sent and you are still signed in." (only the parts that apply) **and is also written to the screen-reader status region**, and **zero `submit_invite` calls are made**. | Stubbed `fetch` call count = 0. |
| AC-47 | **Given** a fresh form, **then** no per-field "Needed - add this to send" line is visible; it appears only after (a) the person jumps to it, (b) they leave a Needed box empty, (c) they press muted Send. | DOM at each step. |
| AC-48 | **Given** a Needed document outstanding, **then** the bar shows the contact line (four cases, 13.3) **once**, and under a Needed document whose upload just failed; with no Needed document outstanding it is not shown. The line carries the **employer's** phone or email, never ours. | DOM for four contact settings. |
| AC-49 | **Given** nothing outstanding, **when** Send is pressed, **then** the button reads "Sending…", exactly one `submit_invite` call is made, and the thank-you shows. | Call count; DOM. |
| AC-50 | **Given** the server refuses anyway (page and server disagree), **then** the server's own sentence shows in the bar's alert slot, nothing is marked sent, and the person is still signed in. | DOM text equals the server message. |
| AC-51 | **Given** the signal is lost on Send, **then** the alert reads "That did not reach us. Nothing is lost - try again in a moment." | DOM. |
| AC-52 | **Given** a phone under 560 px with a text box focused, **then** the bar collapses to one line ("Still needed (2)" and the Saved word, about 47 px); the pills, contact line and Send return when focus leaves; the count is announced "{m} things still needed, {w} to check." after about a second of no typing, never per keystroke; the Send button's `aria-describedby` is the bar's label. | DOM; live-region log. |

#### US-9 Quiet autosave

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-53 | **Given** a field changes and loses focus, **then** one save is sent; a blur with no change sends none; nothing is sent per keystroke; one more save is sent before Send. | Stubbed `fetch` call log. |
| AC-54 | **Given** ten fields changed within one second, **then** **at most two** `save_draft` calls are made, each carrying all values (one in flight; a change during a save sets a flag and one follow-up carries the latest values). | Call count and bodies. |
| AC-55 | **Given** the save states, **then** the bar shows "Saving…", "✓ Saved" (not announced), "Not saved yet. Trying again…" (amber, announced once as an alert), and after three failures "Not saved. Your answers are still here - keep this page open." with a **Try again** button of at least 44 px. | DOM and live region. |
| AC-56 | **Given** the network fails every call, **then** retries happen after 5, 15 and 30 seconds (`[ASSUMPTION]` from design), exactly three, then stop; typed text is never cleared. | Timer log; input values. |
| AC-57 | **Given** the server answers 429 `TOO_MANY_TRIES` with `retry_after_s: 1800`, **then** exactly one call is made, **no retry timer exists afterwards**, the alert and the status region read "Not saved yet. Too many saves in a short time. Wait 30 minutes, then press Try again. Your answers are still on this page, so keep it open.", Try again is disabled until the wait passes, typed text is unchanged, the leave prompt stays on. | Call count; timers; DOM. |
| AC-58 | **Given** the session has lapsed and the server returns a non-JSON 200, **then** the bar shows "Not saved", **never** "✓ Saved" (`post()` today treats a 200 non-JSON reply as success; that is a defect to fix). | DOM. |
| AC-59 | **Given** a save is pending or has failed, **when** the person tries to leave the page, **then** the browser's leave prompt fires; with everything saved, it does not. A `beforeunload` prompt, **not** a beacon. | Event test. |
| AC-60 | **Given** a normal ten-field run, **then** `save_draft` is called **at most 20 times** and never reaches 120. | Call count. |
| AC-61 | **Given** a returning joiner whose draft holds a wrong value, **then** the value counts in the bar at once ("To check"); its line appears only when they jump to it, leave it, or press muted Send. | DOM. |

#### US-10 Server checks at Send

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-62 | **Given** every "Accepted" row of 6.6, **when** `submit_invite` runs for a row where that field is asked, **then** it is not refused for that value. | Return value. |
| AC-63 | **Given** every "Refused" row, **then** `submit_invite` refuses with one sentence naming **labels** (never a field name, never the value), `status` stays `Invited`, `submitted_at` stays empty. | Message; row. |
| AC-64 | **Given** every refused value, **when** `save_draft` stores it, **then** it is saved without error and reads back unchanged. | Row read back. |
| AC-65 | **Given** the DocType `.json`, **then** `options` is unset on `mobile`, `personal_email`, `emergency_phone`, `second_emergency_phone`; the test fails if anyone sets it. | Static. |
| AC-66 | **Given** a `Cancelled` row, **when** `save_draft` is called, **then** it is refused (the revival guard fires; `_keep` is called without `ignore_validate`). | Refusal. |
| AC-67 | **Given** both missing and wrong values, **then** one refusal lists both: "Not sent yet. These still need an answer: {A}. These do not look right: {B}. Nothing has been sent and you are still signed in - fix them and press Send again." `[ASSUMPTION: one refusal with two lists]` | Message text. |
| AC-68 | **Given** a required field that is empty, **then** it counts as missing, not wrong; **given** a non-empty wrong value in a required field, **then** wrong only; **given** a value posted for a field HR did not ask for, **then** it is neither stored, checked, nor named. | Messages; row. |
| AC-69 | **Given** `_LABELS`, **then** it has an entry for `full_name` and **all nine** ticks, and a missing second-contact field is refused by its label ("Second emergency contact"), never by `alvoraa_second_relation`. | Dictionary; message. |
| AC-70 | **Given** `joining.html` `LABELS` and `_LABELS`, **then** the two are equal word for word for `full_name` and the nine ticks. **This test does not exist today** (`test_joiner_words_305.py` ties the page to `portal.js` only). | New test. |
| AC-71 | **Given** the allow-list, **then** its key set is exactly `full_name` plus the nine `COLUMN_FOR_TICK` ticks (pinned). | Set equality. |
| AC-72 | **Given** the boundary values, **then** `Agra` (4) refused and `Delhi` (5) accepted, with `Noida`, `Patna` and `Rampur` accepted too; `R` refused and `Om` accepted; Devanagari digits refused as symbols; whitespace-only counts as empty. **Shown able to fail:** set the minimum to 6, watch the `Delhi` row fail, restore it. | Fixture rows. |

#### US-11 The three states on the page

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-73 | **Given** the fixture 6.6, **then** the page's verdict equals the server's for every row (same fixture file read by a Python test and a page test; a Node/jsdom or Playwright check, following `scripts/browser_check_*.js` and the jsdom tests noted at `ci.yml:248`). | Both suites green on one file. |
| AC-74 | **Given** a wrong value, **then** the line reads "**Does not look right.** {reason from 6.5}", red with "✕", the box has a red border and `aria-invalid="true"`, the line is `role="status"` and the box's `aria-describedby`; a Needed line is amber with "!". | DOM. |
| AC-75 | **Given** typing, **then** the line appears **on blur only**, clears **live** as soon as the value is fixed, and emptying a box turns it into "Needed" (if required) or nothing. | DOM sequence. |
| AC-76 | **Given** a wrong value typed into the page, **then** the line appears **and** the bar still says "✓ Saved" (the draft saved: type `98100`, leave the box). | DOM and call log. |
| AC-77 | **Given** a wrong item in the bar, **then** its button reads "{label} (check it)" and its accessible name "{label}, does not look right, go to it". | DOM. |
| AC-78 | **Given** the ten fields, **then** each is `type="text"` with the `inputmode`, `autocomplete` and `enterkeyhint="next"` of the table: full name `text`/`name`; mobile `tel`/`tel`; email `email`/`email` plus `autocapitalize="none"` and `spellcheck="false"`; address `text`/`street-address`; the **four** emergency name and relation fields `text`/**`off`**; the **two** emergency phone fields `tel`/**`off`**. | DOM attributes. |
| AC-79 | **Given** muted Send with wrong values only, **then** the message says "... {w} do not look right ..." and zero `submit_invite` calls are made. | Call count. |
| AC-80 | **Given** a marker value typed in every field, **then** no page message or line contains it. | DOM scan. |

#### US-12 The hard stop

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-81 | **Given** a signed-in joiner, a required document and **no file**, **when** `submit_invite(values=..., bringing='["<that type>"]')` is called as a crafted request, **then** it throws naming the document, `submitted_at` is empty, `status` is `Invited`, and `bring_on_day_one` is **not written**. | Message; row. |
| AC-82 | **Given** the same with the file present, **then** it succeeds. | Row. |
| AC-83 | **Given** a fixture row that already holds `bring_on_day_one = "<required type>"` and no file, **then** `submit_invite` is refused **and** `open_invite.documents_done` does not count it. *(The fixture must exist: without it the control is never exercised, the slice-028 lesson.)* | Message; payload. |
| AC-84 | **Given** `submit_invite`'s signature, **then** it has no `bringing` parameter; for an **optional** document a request carrying `bringing` leaves the column unchanged. | `inspect.signature`; row. |
| AC-85 | **Given** a document HR marked optional, **then** the form can be sent without it; **given** a type marked required but not ticked as asked, **then** it is never offered. | Behaviour. |
| AC-86 | **Given** the eight places in 9.1, **then** each is in the stated state: no `data-bring` in the DOM; no `BRING` in the page; no `bringing` in the signature; the column still in the JSON; both counting rules ignore a promise; the strings gone; `submit_invite` returns no `bringing` key; export still carries `bringing_on_the_first_day` and erase still clears the column. | One assertion per place. |
| AC-87 | **Given** the four refusals (`upload_invite_file` file-count cap, byte cap, `_bad_type`, `_too_big`), **then** each ends with the contact line from 13.3 and **none contains "first day" or "bring"**; the page, `portal.js` and `settings.py` contain none of "I will bring it on my first day". | Messages; grep of three files (OPS-31 repeats it on the served file). |
| AC-88 | **Given** the thank-you after Send, **then** it reads "Thank you. There is nothing else to do." and "You will hear from {HR}. You can reach them on {contact}." with **no** "document you promised" sentence; the legacy "Bring on your first day: {0}." shows only when `promised` is non-empty. An Optional section says it cannot be added after Send. | DOM for a clean and a legacy row. |
| AC-89 | **Given** a tenant with a mix, **then** the notice screen lists each asked document with "(optional)" after the optional ones. | DOM. |
| AC-90 | **Given** the HR contact has phone and email, phone only, email only, or nothing, **then** the single `help_line` from the server reads, respectively: "Cannot find it, or cannot upload it? Ring {phone} or write to {email}." / "... Ring {phone}." / "... Write to {email}." / "Cannot find it, or cannot upload it? Ask the person who sent you the message."; the page and the refusals both use this one string. | Four payloads. |
| AC-91 | **Given** a `Submitted` row, **when** the joiner calls `upload_invite_file`, **then** it behaves as today (the server accepts; documents stay open after Send). | Existing test stays green. |

#### US-13 Exact file identity

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-92 | **Given** two required types "PAN" and "PAN card" and a file uploaded only for "PAN card", **then** `what_is_still_needed` names "PAN", `submit_invite` is refused, and a later retake for "PAN card" leaves a "PAN" file (if present) untouched. | Messages; File rows. |
| AC-93 | **Given** two required types sharing their first 40 characters, **then** a file for one never satisfies the other. | Same. |
| AC-94 | **Given** a document type name longer than 40 characters, **when** a file is uploaded for it, **then** the upload is refused with "We cannot take this document through the form." plus the contact line, and **no `File` row is created**. | Message; File count. |
| AC-95 | **Given** a document type named "Photo", **then** the joiner's photograph never satisfies it, an upload for "Photo" is never replaced by a photograph retake, and the reverse. The photograph is stored under the reserved stem `__photo__` (`joiner-<row>-__photo__.jpg`); a legacy `-photo.jpg` is read as a photograph only when no asked type is named "photo". | File rows in four cases. |
| AC-96 | **Given** AC-92 to AC-95 run against **today's substring code**, **then** they fail; against the new code they pass. | Shown failing first. |

#### US-14 Replace-on-retake

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-97 | **Given** a file for type X, **when** a second file for X is uploaded, **then** exactly one `File` row exists for X, the old row is gone, and the old bytes are **not on disk** unless another row shares the content (`os.path.exists`, not the row count). | Rows and disk. |
| AC-98 | **Given** byte-identical content uploaded for two different types and one deleted, **then** the bytes survive for the other. `[per 01c: File hash-sharing]` | Disk. |
| AC-99 | **Given** a failure injected **after the new file's insert**, **then** the old row and its bytes are unchanged and exactly one file exists for X. | Rows, disk. |
| AC-100 | **Given** a failure injected **in the old file's delete**, **then** the old row and bytes exist, the count for X is 1, **no orphan bytes of the new file remain on disk**, and `open_invite` still reports X as sent. | Rows, disk, payload. |
| AC-101 | **Given** 12 distinct types, **then** all 12 are accepted and the 13th is refused with the new sentence "You have already sent {n} files, which is as many as we can take." plus the contact line, with no "first day". | Messages. |
| AC-102 | **Given** 12 files held, **when** one type is retaken, **then** it is accepted and the count stays 12. | File count. |
| AC-103 | **Given** `MAX_BYTES_PER_JOINER` is pinned at 20 MB, **then** at 18 MB used a 4 MB-for-4 MB replace is accepted, a 4 MB file for a **new** type is refused, and after four retakes the stored total equals the sum of the surviving files. | Sizes. |
| AC-104 | **Given** two simultaneous uploads for one type, **then** one file remains (the upload takes a row lock on the submission before counting). | Two-thread test; fails without the lock. |
| AC-105 | **Given** a replaced-in file, **then** `_delete_the_documents_sooner` deletes it at the document cutoff like any other (same clock). | Aged-row test. |

#### US-15 Page: held file, swap, honest failure

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-106 | **Given** a file is held, **then** the line reads "Sent: {name}. Sending another one replaces it." and the buttons read "Take a new photo" and "Choose another file"; before one is held they read "Take a photo" and "Choose a file". | DOM. |
| AC-107 | **Given** a file chosen in this visit, **then** {name} is the **joiner's own file name**; after a reload it is the **document's name**; **the server's stored name `joiner-...` never appears in the DOM.** | DOM search. |
| AC-108 | **Given** the server **answers with a refusal** and an earlier file exists, **then** "That did not reach us. Your earlier file is still held. Try again in a moment."; if no earlier file exists, "That did not reach us. Nothing is lost - try again in a moment." | DOM; paired with AC-99. |
| AC-109 | **Given** the page gets **no answer at all**, **then** "We could not tell whether this arrived. Press the button again. It will replace the file, not add another." | DOM. |
| AC-110 | **Given** two files chosen quickly, **then** calls are made one after the other, never together, and **no automatic retry** is made (a server that never answers produces exactly one call). | Call log. |
| AC-111 | **Given** a failed upload for a Needed document, **then** the contact line appears under that document. | DOM. |
| AC-112 | **Given** the photo block, **then** it behaves as AC-106 to AC-110 and shows the photo wording of AC-149. | DOM. |

#### US-16 Browser shrink

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-113 | **Given** an 8 MB JPEG, **then** the request body is under 1.5 MB, the longest edge is at most 1600 px, it is never enlarged, and the server still stores a valid image. | Body size; stored image. |
| AC-114 | **Given** a PDF, **then** it is sent byte for byte. | Body equals file. |
| AC-115 | **Given** a file the browser cannot decode, **then** it is sent as is with no error shown. | Call and DOM. |

#### US-17 Limits

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-116 | **Given** the decorators, **then** `save_draft.__alvoraa_limit__ == ("joiner_token_key", "user", 120, 3600)` and `upload_invite_file.__alvoraa_limit__ == ("joiner_token_key", "user", 40, 3600)`; the table test at `test_joiner_078.py:1187-1206` is updated; over real HTTP 120 saves succeed and the 121st returns 429 `TOO_MANY_TRIES` with `retry_after_s` above 0; the same script against the old limit fails at the 41st. | Tuple; HTTP. |
| AC-117 | **Given** the other limits, **then** `open_invite` 40, `submit_invite` 10 and the four HR endpoints 30 are unchanged. | Table test. |

#### US-18 Settings

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-118 | **Given** a System Manager with a document type named "Aadhaar", "Aadhar", "Adhaar", "UIDAI" or "Aadhaar card" set to Must send, **then** the dialog footer and the standing card sentence show the warning of 13.4. | DOM, five names. |
| AC-119 | **Given** a type named "ID proof", **or** Aadhaar set to Asked-for only, **then** **no** warning shows (a test documents the gap). | DOM. |
| AC-120 | **Given** Aadhaar ticked Must send, **when** Save is pressed, **then** it succeeds (proved server-side as well as in the DOM). | `set_people_setting` result. |
| AC-121 | **Given** the five strings (four in `portal.js`, one in `settings.py:400`), **then** they read as 13.4 and the old strings ("Must answer for", "said they will bring it on their first day", "answered for", "Both are answers") are absent from the files **and the served `portal.js`**. | grep. |
| AC-122 | **Given** the picker and the page, **then** `test_joiner_words_305.py` is green. | Test result. |
| AC-123 | **Given** our copy and `docs/security/questionnaire-answers.md` (when it exists), **then** no sentence says the uploaded image is masked. | grep. |

#### US-19 Second emergency contact (ask 6; already built)

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-124 | **Given** the code, **then** `COLUMN_FOR_TICK` has exactly nine entries including the three; `JOINER_FIELDS` includes the three columns and `erase` clears them; the three Employee Custom Fields exist (Data, Data, Data with `options "Phone"`), at permlevel 0 and in `SELF_EDITABLE`. | Pin tests. |
| AC-125 | **Given** `joiner_to_employee.py`, **then** its docstrings no longer say "seven values" (lines 109, 121) or "six details" (line 5) and say ten keys (`first_name` plus nine). | grep = 0. |
| AC-126 | **Given** a dev copy, **when** an Employee is saved carrying `+44 7911 123456` in the second emergency phone and in `cell_number`, **then** the result is recorded: either it saves, or the exact refusal is written down (Employee's `options: "Phone"` may refuse a value the form accepts; `employee.json` not read here). | **Manual or dev check, result recorded.** Not checked by me. |

#### US-20 Guards

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-127 | **Given** `joining.html`, **then** zero `sendBeacon`; the only `fetch(` is inside `post()`; zero non-comment `localStorage`, `sessionStorage`, `indexedDB`, `serviceWorker`. | Static. |
| AC-128 | **Given** the module, **then** the joiner endpoint count is unchanged (four, all POST, none `allow_guest`, none takes an argument selecting a row). | Static. |
| AC-129 | **Given** `save_draft` posted over HTTP with no CSRF token, **then** it is refused. | HTTP status. |
| AC-130 | **Given** a full joiner flow with a distinctive marker in every field, **then** the marker appears in **no** log record captured during the run. | Captured logs. |
| AC-131 | **Given** the diff, **then** no new string or log call interpolates a value from `COLUMN_FOR_TICK`, `full_name`, `login_id` or file bytes. | Static. |
| AC-132 | **Given** the settings, **then** the shipped defaults are 180 (`alvoraa_joiner_not_hired_days`) and 45 (`alvoraa_joiner_document_days`) with ranges (180, 365) and (30, 60), unchanged. | Pin. |
| AC-133 | **Given** release notes and questionnaire answers, **then** none says an HR User cannot export personal data, or that keeping joiner export at HR Manager protects emergency-contact data. | Review checklist (reviewer reads). |

#### US-21 Release proof

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-134 | **Given** a release on a stack (dev, then production), **then** the notes show, with the value read: the pin file names the new tag; **every** app container reports it (the count is in the note); `www/joining.html` inside the container contains a new string ("Not saved yet.") and not "bring"; `assets.json` in the sites volume names the same bundle as the image; the **served** `portal.js` and `alvoraa_joiner_submission.js` contain "Must send" and not "first day" or "Must answer for". | Four read-backs. |
| AC-135 | **Given** migrate, **then** the number of sites on the stack equals the number with the patch's `Patch Log` row, and per-site rows are read back (AC-8). | Two counts equal. |
| AC-136 | **Given** a dev copy, **when** one joiner runs start to finish (invite, open, draft, file, replace, Send), **then** the notes record: the log lines in the file (if any; see 15), `modified` moved, `joiner_counts(7)` = 1 issued, 1 submitted, `invariant_holds` true, no new Error Log row. | Written read-backs. |
| AC-137 | **Given** the rollback, **then** the previous main tag is named and proven present in `alvoraa-app`, a **dev** rollback was timed, and the reverse patch step is written for Surbhi to approve. | Notes. |
| AC-138 | **Given** the release diff, **then** `git diff <previous main>..<release> -- deploy/nginx.conf` is empty. | Diff pasted. |
| AC-139 | **Given** the built `joining.html`, **then** it is at most **48 KB** raw and first content under Fast 3G throttling in Chrome is at most **2.5 s** (Slow 3G recorded, not a gate). Do not add `/joining` to the compression list. | `wc -c`; one throttled run. |
| AC-140 | **Given** the first DTC joiner, **then** a named owner has done day 1 of the 14-day daily check (`joiner_counts(7)`, Error Log, stale Invited rows), and the release note carries the sentence "no alarm exists on any joiner or punch failure path (ALV-391, ALV-583, 098)" with a ticket. No alarm job is built. | Named person, dated note. |

#### US-23 Ask 8: the joiner's photograph becomes the staff photo

*Not blocked by counsel, and independent of ask 7. Proven differences: a staff photograph is meant to be seen by colleagues; the stored image is already 512 px with its metadata removed; the employee can remove it (`remove_my_photo`).*

| AC | Given / When / Then | Oracle |
|---|---|---|
| AC-141 | **Given** a `Submitted` row with a stored joiner photograph and a saved Employee **with no picture**, **when** HR (holding `write` on that Employee) links it, **then** `Employee.image` is the URL of a **new** private `File` row with `attached_to_doctype = "Employee"`, `attached_to_name` = the Employee, `attached_to_field = "image"`, named `employee-<name>-photo.jpg`; **it is not the joiner submission's `File` row**, which is unchanged. If more than one candidate exists (legacy), the latest is used. | `File` rows. |
| AC-142 | **Given** AC-141, **then** the new file is a decodable JPEG with longest edge at most 512 px and no EXIF (the joiner photo already went through `employee_photo._reencode(blob, STORED_EDGE, STORED_QUALITY)`; no new image processing is added). | Pillow open: size, `getexif()` empty. |
| AC-143 | **Given** AC-141, **then** all four steps ran, in order: `_store`; `Employee.image` set; `_keep_the_login_in_step` (so `User.user_image == Employee.image` when the Employee has a `user_id`); `derive_thumbnail` (a `File` with `attached_to_field = "alvoraa_photo_48"` exists). | Rows. |
| AC-144 | **Given** AC-141, **when** HR then **saves that Employee in Desk** (changing any field), **then** it **does not raise** (no `TypeError: a bytes-like object is required, not 'str'` from `update_user()`), and `Employee.image` is unchanged. *(Proves step 3; writing three of the four steps is the bug.)* | Save succeeds. Shown failing when `_keep_the_login_in_step` is skipped. |
| AC-145 | **Given** AC-141, **when** `delete_the_documents(submission)` and the 45-day document clock run, **then** `Employee.image` still resolves (its `File` row and bytes exist). | Row and disk. |
| AC-146 | **Given** the joiner uploaded **no** photograph, **when** HR links, **then** the link succeeds, no photo `File` row is created for the Employee, `image` stays empty, and the result message says no photograph was held. No placeholder, no error. | Rows; message. |
| AC-147 | **Given** the photograph is no longer held (the 45-day clock deleted it; the row itself is not erased), **or** the Employee already has a picture, **when** HR links, **then** the link succeeds, nothing is copied or overwritten, and the message says which of the two. `[ASSUMPTION: never overwrite an existing picture]`. An **erased** row is refused by the existing `_must_be_ready`, unchanged. | Rows; message. |
| AC-148 | **Given** this slice's diff, **then** a caller without `write` on the Employee is refused **before** any `File` is written (the existing order); `ignore_permissions` appears only on the `File` insert inside `_store` and on no `Employee` `get_doc` or `save` in `joiner_to_employee.py`; `details_for_a_new_employee` still creates and writes nothing and its payload still has no `image` key (existing 082 tests green). | Static; existing tests. |
| AC-149 | **Given** the photo card, **then** it renders **exactly** this sentence and no other photo sentence: "This becomes your staff photo - the picture colleagues see next to your name in the portal once you join. It is not used for anything else, and nobody checks your face against it. You can skip it and add one later." (the page's long dash where this file writes " - "), wrapped in `_()` like the line it replaces; the old sentence and the words "on the organisation chart" are absent. | DOM text; template source. **Differs from prototype v2 by her instruction.** |
| AC-150 | **Given** this slice, **then** the `keeps` string at `joining.html:279` is **unchanged** word for word ("... A photograph of an identity card is deleted sooner - after {1} days."), and `open_invite` still returns `not_hired_days` and `document_days` from 180 and 45. | String compare; payload; AC-132. |

#### US-22 (BLOCKED on counsel, ALV-585). Drafts, not in the Definition of Done

| AC | Draft Given / When / Then |
|---|---|
| AC-B1 | Documents are **copied** (not re-pointed) to new Employee-owned `File` rows so the joiner's retention clock does not remove them (OPS-1). |
| AC-B2 | Who can read the copy is decided and tested first (082-PRIV-1). |
| AC-B3 | The retention of the copy matches counsel's written answer (082-PRIV-2). |
| AC-B4 | Dropping this story leaves AC-1 to AC-150 unchanged. |

## 10. Edge cases (ones that can actually happen here)

| Case | What must happen | AC |
|---|---|---|
| A joiner retakes a photograph after a lost reply (file stored, answer lost) | Replace, not add: one file, no second slot used | 97, 109 |
| Retake at 12 files | Accepted, count stays 12 | 102 |
| 18 MB used, replace 4 MB with 4 MB | Accepted; a new type of 4 MB refused | 103 |
| Two document types "PAN" and "PAN card"; or sharing 40 leading characters | Never confused | 92, 93 |
| A type longer than 40 characters | Upload refused, no `File` row | 94 |
| A tenant type named "Photo" | Never confused with the joiner's photograph | 95 |
| Old row holding a "bring it" promise (DTC has the feature on; **rows not counted: Q8**) | Satisfies nothing; shown only as history | 83, 88 |
| Draft with a half-typed number, then the signal dies | Draft saved; page shows the line; nothing refused | 64, 76 |
| Wrong value already in a saved draft on return | Counts in the bar at once; line on jump | 61 |
| Two HR people press Link at once | Existing row lock refuses the second by name (unchanged) | 27 |
| HR User and HR Manager both edit one submission | Last save wins; Version rows record it (`track_changes: 1`) | 15 (audit in 15) |
| HR links an Employee for a joiner whose photograph the 45-day clock already deleted | Link succeeds, message says why no picture | 147 |
| HR already uploaded a picture on the new Employee | Not overwritten | 147 |
| The Employee has no login (`user_id` empty) | Picture still set; `user_image` step skipped without error | 143 |
| Joiner uses Devanagari numerals | Refused as "use digits only" (limitation; Hindi does nothing today, ALV-462) | 72 |
| `+91` followed by a wrong-length number | Too short or too long sentence, not the country-code sentence | 62, 63 |
| Joiner has no Aadhaar and HR made it Must send | No path through the form; contact line; HR can hire without the form; a System Manager can relax the tick | 48, 90 (Q4) |
| A document type named so the Aadhaar warning does not match ("ID proof") | No warning (stated gap) | 119 |
| A lapsed session mid-form | "Not saved", never "Saved" | 58 |
| Two phones, one joiner, same draft | Last save wins (server draft, existing behaviour) | not tested; Needs validation |
| Form switched off at the tenant, or the sign-in expired | The one "finished its job" answer, unchanged | existing tests |
| Mid-period joiners, back-dated joining dates, holidays, time zones, multi-company | **Not touched.** No date is ever prefilled; no attendance or leave data is read or written | - |
| Re-hired person | A new invite is a new row; "Invite again" copies only name and sign-in id (existing) | existing |

## 11. Non-functional requirements for this slice

| Dimension | Number / rule | Source |
|---|---|---|
| Volume | Tens of submissions per tenant a month (DTC has 442 employees; no real joiner yet). Not a list-heavy slice: no new list view, no report. | brief §2, 07 |
| Page weight | Built `joining.html` **at most 48 KB** raw (today 35,339 bytes); no new request on load. | OPS-26 (AC-139) |
| First content | At most 2.5 s on Fast 3G in Chrome throttling; Slow 3G recorded. | OPS-26 |
| Page length | At most 4 phone screens at 390 px with DTC's real tick list; bar at most 195 px with 12 outstanding. | AC-41, AC-44 |
| Targets and text | Touch targets at least 44 px; field text at least 16 px; no text under 12 px; no sideways scroll at 390 px. Not measured at 360 px, 200% text, or with a real screen reader: **manual checks to run (gap, section 17).** | design 7, 9 |
| Autosave load | At most 2 `save_draft` calls for ten fields in a second; about 11 to 20 in a normal run; cap 120 an hour. 20 joiners at the cap = 2,400 updates an hour (about 0.7 a second; DevOps estimate, not timed). | OPS-14, OPS-15 |
| Upload path | One upload in flight; one request per file; no automatic retry; post-shrink body for an 8 MB photograph under 1.5 MB. | OPS-24, OPS-25 |
| Server upload cost | One extra row lock and one `_my_files` read per upload; deleting the replaced file in the same call. No background job and no queue. | OPS-22 |
| Retention | Unchanged: 180 days (record) and 45 days (documents), ranges 180-365 and 30-60. The staff photo on the Employee lives as long as the Employee; the employee can remove it. | PRIV-4, AC-132 |
| Sensitive data | Joiner details are `sensitive`; uploaded identity documents are `statutory-id`; the profile photograph is `internal` once on the Employee `[ASSUMPTION: class]`. Protected as today: private `File` rows, closed allow-list, no value in logs. | 01c 2 |
| Response times | Page endpoints keep today's budgets; no new heavy query. The replace and the photo copy are single-row operations (the 48 px copy is about 4 ms once decoded, per `employee_photo`). | nfr-budget |

## 12. Data migration and backfill

| Item | Action | Rollback |
|---|---|---|
| Permission rows (HR User; level-1 rows) | **One patch**, both tables, idempotent (AC-1 to AC-4). Must be listed in `patches.txt` like `joiner_sign_in_replaces_the_link` (line 19). | Reverse step removing only the rows the patch created (AC-7), **run together with an image rollback, not instead of it**. |
| DocType JSON (`legal_hold` permlevel, `depends_on`, Access Log option) | Applied by `bench migrate`. No `ALTER TABLE` is expected (permlevel and `depends_on` are metadata; a Select option is a value list) `[inferred]`. | Image rollback. |
| Existing `bring_on_day_one` values | **Nothing.** Kept as history. | - |
| Existing files (stored as `joiner-<row>-photo.jpg` before this slice) | **Nothing is renamed.** The new code reads the legacy name only when no asked type is named "photo" (AC-95). `[NOT CHECKED: any such file at DTC]` | - |
| Existing rows held under old limits | Nothing. | - |
| Employee | **Nothing.** No new column; the three second-contact columns already exist. | - |
| Tenant settings | **Nothing changes.** The meaning of `alvoraa_joiner_required_documents` changes from "answered" to "must send"; the stored values stay. | - |
| Release | One image, one patch, one migrate, no nginx change (AC-138). Assets must be checked per stack (AC-134). | Previous tag, about 7 minutes (OPS-34). |

## 13. Notifications, messages and exact copy

**No email, no SMS, no Desk bell is sent by this slice.** Every string below is on screen or in an API refusal. English only (Hindi does nothing today, ALV-462). **Every string is wrapped in `_()` / `drT()`.** No message may contain a typed value (AC-80, AC-131).

**13.1** The bar, the lines under fields, the save states and the Send messages are exactly as quoted in AC-42, AC-46, AC-51, AC-55, AC-57, AC-74 and in the reason table 6.5.

**13.2 Documents section (page).** Needed: "Documents marked Needed have to be sent before you can send the form." Optional: "Documents marked Optional are your choice: if you send one, we keep a soft copy (a photograph or PDF) only, and you cannot add it after you send the form." *(`[Surbhi's own word, to check]`: "we keep a soft copy only"; Q10.)* Photo card: AC-149.

**13.3 Contact line (`help_line`, built once on the server).** Phone and email: "Cannot find it, or cannot upload it? Ring {phone} or write to {email}." Phone only: "Cannot find it, or cannot upload it? Ring {phone}." Email only: "Cannot find it, or cannot upload it? Write to {email}." Neither: "Cannot find it, or cannot upload it? Ask the person who sent you the message." (Not "Ring Priya": `hr_contact()` returns no person's name.)

**13.4 Settings words (System Manager card; `get_cover_settings` for HR Manager).**
- Column heading: "Must answer for" becomes "Must send".
- Dialog sentence: "A document you tick under **Must send** shows the joiner a [Needed] beside it, and they cannot send the form until they have sent a photograph of it. A document ticked only under **Asked for** is optional: the joiner may send it or leave it."
- Card sentence: "{0} document type(s) must be sent: {1}. The joiner cannot send the form without them." / "No document has to be sent. A joiner may send any of these, or none."
- Save button: "Save - {0} documents asked for, {1} must be sent".
- **Fifth (`settings.py:400`):** label "Documents a joiner must send"; help "A joiner cannot send the form without these. Anything ticked only as asked for is the joiner's choice." `[ASSUMPTION: my wording]`
- Aadhaar warning, dialog footer (amber): "**Aadhaar is set to Must send.** Aadhaar should be voluntary: a person must be able to give a different ID instead. A joiner who has no Aadhaar cannot send the form. You can still save this. Safer: leave Aadhaar as Asked for only, and set a different identity document to Must send." Standing card sentence: "Aadhaar is set to Must send. Aadhaar should be voluntary: a person must be able to give a different ID instead. A joiner who has no Aadhaar cannot send the form." **The warning is a warning, never described as a control** (PRIV-5). COMPLIANCE: wording paraphrases counsel's 31 Oct 2026 line and is for Surbhi or counsel to check; I am not a lawyer.

**13.5 Server refusals (API).**
- Missing: "Not sent yet. These still need an answer: {labels}. Nothing has been sent and you are still signed in - fill them in and press Send again." (existing)
- Wrong: "Not sent yet. These do not look right: {labels}. Nothing has been sent and you are still signed in - fix them and press Send again."
- Both: AC-67.
- File cap: "You have already sent {n} files, which is as many as we can take. {help_line}"
- Byte cap: "That would be more than we can take from one person. {help_line}"
- Wrong type: "That did not reach us. We can take a photo or a PDF. Everything else you have filled in is safe - nothing is lost. Try taking a photograph of it with your camera, or choose a PDF. {help_line}" `[ASSUMPTION: wording]`
- Too large: "That file is too large. A photograph taken with your camera is usually fine. Everything else you have filled in is safe. {help_line}" (a fourth dead end, same fix)
- Name over 40 characters: "We cannot take this document through the form. {help_line}"
- HR User on export or purge: "Only an HR Manager can do this." (the existing text "Only HR can invite a joiner." is wrong for these two.)

**13.6 Link step (ask 8).** Confirmation gains: "Their photograph, if they sent one, becomes {name}'s staff photo." Result lines: added "Their photograph is now the staff photo on {name}." · none "They sent no photograph, so no picture was added." · gone "Their photograph is no longer held, so no picture was added." · already "{name} already has a picture, so theirs was not used." The existing line about documents left on the invite stays true (the photograph is **copied**, not moved).

**13.7 Never leaked:** a joiner's typed value, a file's stored name, another joiner's existence (the one "finished its job" answer), the HR user's identity to the joiner.

## 14. Localisation and accessibility

- Every user-facing string above is translatable. Date and number formats: `day()` in the page uses the browser locale; no currency. **Hindi: none shipped (memory note of 25 Nov 2026: all 585 users `language=en`, `hi.csv` one line; not re-checked by me); wiring only.**
- Frontline joiner on a cheap Android phone, no laptop: sees exactly the one page; the bar is fixed at the bottom; 16 px text; 44 px targets; no storage on the phone (AC-127).
- Accessibility: Send is `aria-disabled`, not `disabled` (AC-43); the status and the count are polite regions announced after typing stops (AC-52); each field line is `role="status"` and `aria-describedby` (AC-74); items are `<button>`s (AC-45); colour is never the only signal (words and marks "!" and "✕"); a still outline replaces the flash when the device asks for less motion; scroll targets keep clear of the bar (WCAG 2.2 focus not obscured). **Not measured:** 360 px, 200% text, VoiceOver and TalkBack. These are manual checks in the test report; no AC fails them today (named in section 17).

## 15. Audit and traceability of what happens

| Question a year later | Answered by | Survives erasure? |
|---|---|---|
| Who invited this person | `invited_by` (read-only, required) | Yes |
| **Who made the login** | **New:** Access Log row "Joiner sign-in made" (AC-31, AC-33) | **Yes** |
| Who exported or purged | Access Log rows (existing; export refuses if the row cannot be written, purge swallows) | Yes |
| Who changed a field, who cancelled or linked | `Version` rows from Desk edits (`track_changes: 1`) | No (swept at erasure, by design) |
| Who was refused an export or purge | The `"security"` logger record (AC-12) | **Not relied on.** ALV-391 recorded every `security.log` at 0 bytes on production; whether the file is written is not fixed here. The refusal itself (HTTP 403) is the control; the log line is not the audit. |
| Which HR person's Link set the staff photo | The link is the existing audited step; the `File` row and `Employee.image` change are recorded by Frappe's normal `modified` fields. No new log. | With the Employee |

**The honest sentence:** each export through the product writes an immutable row naming the user, the time, the record and whether it was masked; **never "every export is logged"** (ALV-383, left open by her decision of 19 Nov 2026). **No answer may say an HR User cannot export personal data** (ALV-588).

## 16. Compliance-impact sub-analysis

*I am not a lawyer. Where I quote counsel it is a recorded statement with its date.*

### 16.1 Data touched

| Field / object | Class | Purpose | Lawful basis (as recorded) | New collection? |
|---|---|---|---|---|
| Joiner name, mobile, email, address, emergency contacts (two sets) | sensitive | pre-hire record; become the staff record on hire | the employer's notice (counsel: the notice belongs to the employer) | **No.** The second contact was added by ALV-495. |
| Uploaded identity documents (up to 12 files, 20 MB) | statutory-id | HR verifying identity | as above | **No new category; a count change.** 12 exist for retakes and lost replies, not to hold more |
| Joiner photograph | internal (after hire) `[ASSUMPTION]` | the staff picture | **Surbhi, 6 Dec: it becomes the staff photo; the page says so (AC-149)** | **No new collection.** Already uploaded; now also copied to the Employee |
| Access Log row "Joiner sign-in made" | internal; names an HR user | accountability for creating a login | legitimate security interest `[ASSUMPTION]` | **New row type**, kept for ever by her decision of 19 Nov 2026 |

Nothing is collected that the outcome does not need.

### 16.2 Obligations engaged

| Obligation | Source | What this slice must do | Feature |
|---|---|---|---|
| Storage limitation | DPDP (baseline) | Leave both clocks untouched; the replaced file is deleted at once | AC-97, 105, 132, 150 |
| Security safeguards, who can do what | DPDP, ISO 27001 | Keep export and purge narrow; fail closed on `legal_hold` | AC-9 to 14, 20-24 |
| Accountability | DPDP | A durable record of login creation | AC-31 to 34 |
| Notice | DPDP; counsel 31 Oct 2026 | Notice before any input; photo purpose stated | AC-35, 149 |
| Aadhaar voluntary | counsel 31 Oct 2026 (recorded) | Warn the tenant; **do not call it a control** | AC-118 to 123 |
| Data-principal rights | DPDP | Export and purge stay with HR Manager; the employee can remove their staff photo | AC-9, existing `remove_my_photo` |
| Features already mapped | `compliance-feature-map.md` | Checked for overlap: this slice discharges none of A1-A11 and builds none; no mapped feature is respecified | - |

### 16.3 Visibility delta (who can see or do something they could not before)

| Who | Newly can | Must still not |
|---|---|---|
| HR User | **Create and edit** submission rows (including the joiner's typed answers, which they could already read), make sign-ins, cancel, count, link | Export, purge, delete, report, set or clear a legal hold, read the Access Log |
| HR Manager | Read the new "sign-in made" rows in the Access Log, which name an HR user | - |
| Colleagues | **See the new hire's photograph in the portal (people panels, chart) from the day HR links** (`THUMB_FIELD = "alvoraa_photo_48"`, rendered across the people panels, not only the chart) | See the original: it is already 512 px with metadata removed; the employee may remove it |
| Joiner | Nothing new | See another joiner's row or any list |
| Everyone else | Nothing | - |

**Not claimed:** that this protects emergency-contact data. HR User can already export the whole Employee table (ALV-588, separate slice, by her word).

### 16.4 Decision automation

**None about a person by the system.** The hard stop applies the employer's own per-document setting; it decides whether a **form** can be sent, not whether anyone is hired (HR can create the Employee without the form). Accountable human: the tenant's System Manager who ticked "Must send". The joiner is told before they start (notice, "Needed" chips) and sees a named contact. They contest it by ringing HR. **Gap, flagged:** HR cannot relax the tick (System Manager only), so the contest route is hiring without the form or asking a System Manager (Q4). No AI, no score, no inference (section 16.7).

### 16.5 Retention and deletion

| Thing | Kept for | Notes |
|---|---|---|
| Submission record | 180 days after closing (backstop 90 warning), then erased | unchanged |
| Joiner's uploaded files, **including the joiner-row photograph** | 45 days, then deleted by the document clock | unchanged; a replaced file is deleted at once |
| **Staff photo copied to the Employee** | as long as the Employee; removable by the employee | new; the `keeps` wording is untouched by her instruction (AC-150) |
| Access Log rows | for ever (her decision of 19 Nov 2026, counsel's 18 Sep position noted) | the new row type inherits this |
| Legacy `bring_on_day_one` | with the row, then erased | unchanged |

What survives an erasure request: the shell (status, who invited, dates) and the Access Log rows.

### 16.6 Open compliance questions

| Question | Who decides | Blocks |
|---|---|---|
| C-1 Aadhaar: a mandatory tick plus the hard stop leaves a joiner no path; the warning cannot detect a type named "ID proof". Does the obligation to accept an alternative ID sit with the employer alone? Options A+ (an "identity document" tick), B, or "one of these IDs" | Surbhi, with counsel | Nothing in 098; whether a later slice is needed |
| Ask 7: who can read documents on an Employee (082-PRIV-1); written retention answer (082-PRIV-2) | Counsel, Surbhi | US-22 only |
| C-3 HR User can export the whole Employee table (ALV-588) | Surbhi | Nothing in 098 |
| C-5 DTC's stored retention values may still read 30 | Surbhi | Nothing in 098 |
| C-4 CERT-In baseline row is stale (security's item) | security engineer with counsel | Nothing in 098 |
| Is "we keep a soft copy only" true for every tenant? | Surbhi | The Optional sentence (13.2) |

### 16.7 AI features

**None.** No model, no OCR on an identity card (ruled out by the brief), no inference from a face (the photograph is only stored and displayed; "nobody checks your face against it" is on the screen), no behavioural monitoring. If a later requirement needs any of these, stop and refuse it in writing citing the baseline.

## 17. Traceability

**A row is a claim that an AC exists and that a test must exist for it.** The ACs are written; the tests are the test engineer's to name. Gaps are listed after the tables.

### 17.1 Her eight asks

| Ask | Story | ACs | Status |
|---|---|---|---|
| 1 HR User runs the whole flow | US-1 to US-6 | 1-34 (AC-29 manual) | covered; AC-29 is a manual run on a DTC copy |
| 2 Show every validation message | US-10, US-11, US-8 | 42-52, 62-80 | covered |
| 3 Remove "bring it on day one" | US-12 | 81-91 | covered |
| 4 Send visible, disabled, errors beside it | US-8 | 42-52 | covered (built as `aria-disabled`, AC-43) |
| 5 One page | US-7, US-9 | 35-41, 53-61 | covered; AC-41 is a manual phone measurement |
| 6 Second emergency contact | US-19, US-5 | 124-126, 25, 26, 39, 69, 70 | **already built; covered as pin and relabel** |
| 7 Documents become Employee attachments | US-22 | AC-B1 to AC-B4 | **BLOCKED on counsel (ALV-585); drafts only** |
| 8 Photo becomes the profile photo | US-23 | 141-150 | covered |

### 17.2 Prototype screens

| Screen | ACs | Status |
|---|---|---|
| PS-1 joiner notice | 35, 89 | covered |
| PS-2 one page | 36-41, 73-78, 106-112, 149 | covered |
| PS-3 Send bar, all states | 42-61 | covered |
| PS-4 thank-you | 88 | covered |
| PS-5 HR submissions list | 1, 5, 6, 9 | **thin**: no AC checks the list's columns; the prototype draws a Desk look-alike and the real list is stock Desk |
| PS-6 HR one submission (HR User / HR Manager) | 17-19, 23, 25-28 | covered |
| PS-7 settings dialog and card | 118-123 | covered |

### 17.3 Security (01c)

| Item | ACs | Item | ACs |
|---|---|---|---|
| SEC-1 | 9-12, 16 | SEC-7 | 92-96 |
| SEC-2 | 1, 5, 6 | SEC-8 | 97-100, 104 (no Access Log row on a replace is a judgement, not an AC) |
| SEC-3 | 2-4, 8 | SEC-9 | 62-66, 68, 71, 72 |
| SEC-4 | 13, 14, 17, 18 | SEC-10 | 127-129 |
| SEC-5 | 20-24 | SEC-11 | 130, 131 ("no model prompt": nothing to test; section 16.7) |
| SEC-6 | 81-88 | SEC-12 | 57, 60, 116 |

### 17.4 Privacy (01c)

| Item | ACs |
|---|---|
| PRIV-1 | 71, 127, 128 |
| PRIV-2 | 101-103 |
| PRIV-3 | 31-34 |
| PRIV-4 | 105, 132, 150 |
| PRIV-5 | 118-120, 123 |
| PRIV-6 | 35, 48, 87, 89, 90 |
| PRIV-7 | 30, 124 |

### 17.5 DevOps (OPS-14 to OPS-37; 24 items)

| Item | ACs | Item | ACs |
|---|---|---|---|
| OPS-14 | 116 | OPS-26 | 41, 44, 139 |
| OPS-15 | 54 | OPS-27 | 46, 79 |
| OPS-16 | 57 | OPS-28 | 136 |
| OPS-17 | 87, 101 | OPS-29 | 140 |
| OPS-18 | 103 | OPS-30 | 140 (decision: **do not build** the alarm) |
| OPS-19 | 92-96 | OPS-31 | 134, 121, 87 |
| OPS-20 | 99, 100 | OPS-32 | 1-4 |
| OPS-21 | 97, 98 | OPS-33 | 8, 135 |
| OPS-22 | 104 | OPS-34 | 137 |
| OPS-23 | 116 | OPS-35 | 7, 137 |
| OPS-24 | 107-110 | OPS-36 | 117 |
| OPS-25 | 113-115 | OPS-37 | 138 |

### 17.6 The brief and the design, line by line

| Source | Line | ACs | Status |
|---|---|---|---|
| Brief | Decision 1, HR User buttons | 9-16 | covered |
| Brief | Decision 2, Aadhaar option A | 118-120 | covered |
| Brief | Decision 3, notice as its own screen | 35, 36 | covered |
| Brief | Decision 4 and 5, no auto-link | none | **not built, by her decision (brief and design section 2)**; no AC |
| Brief | HR contact line beside a blocked document | 48, 90, 111 | covered |
| Brief | Quiet autosave with "Saved" | 53-61 | covered |
| Brief | Tidy-up (a) `_LABELS` labels | 69, 70 | covered |
| Brief | Tidy-up (b) docstring "seven values" | 125 | covered |
| Brief | Kill criteria (HR User cannot save Employee; page over four screens) | 29, 41 | covered as manual checks |
| Brief | Success measures (5 joiners send with no calls; taps; typed text lost) | 140 | **outcome measures, not ACs**; the pilot owner and `joiner_counts` are the instruments |
| Design | B1 settings strings | 121 | covered (five, not four) |
| Design | B2 hide legacy field | 19 | covered |
| Design | B3 hide export and purge | 17, 18 | covered |
| Design | B4 thank-you "document you promised" | 88 | covered |
| Design | B5 limit | 116 | covered |
| Design | B6 server hard stop | 81-83 | covered |
| Design | B7, J5 second-contact labels | 39, 69, 70 | covered |
| Design | J7 autosave | 53-61 | covered |
| Design | 13.1 to 13.15 | 81-83, 50, 42-47, 43, 53-61, 37, 38, 48, 90, 89, 88, 39, 69, 9-17, 1-8, 19, 118-121, 41 | covered; 13.15 partly (see gaps) |
| Design | 14.10 items 16 to 22 | 64, 65 / 62, 63 / 73 / 74, 75 / 42, 44, 77 / 78 / 97-102, 87 | covered |
| Design | 15, 16 her decisions: 6 chars, 2 chars, non-landline, 12 files, 120, 40, shrink, legal_hold, ALV-588 out | 72, 62, 63, 101, 116, 113, 20-24, 30 | covered |
| Design | 17.1 (via coordinator) photo sentence and retention untouched | 149, 150 | covered |
| Coordinator | Correct-the-record items (retention, prefill, ALV-588) | 132, 25, 30, 133 | covered |

### 17.7 Gaps, named

1. **Manual checks with no failing AC:** 360 px width, 200% text size, VoiceOver and TalkBack (design sections 7, 9, 13.15). Recommend the test report records them. AC-41 and AC-29 are manual too.
2. **AC-126** (does Employee's `options: "Phone"` refuse a number the form accepted) is a recorded check, not a pass/fail design.
3. **PS-5** is thin (above).
4. **Two phones, one draft** is untested (Needs validation).
5. **Success measures** are not ACs.
6. **Not adopted, by her decision:** auto-link; counts screen; Remind; upload on behalf; OCR; wizard.
7. **Not adopted by me (subtract pass):** a "you cannot make employee records" fallback line (design 6.4 itself calls it unlikely), a new setting, a new endpoint, a separate file-cap setting, a stuck-joiner alarm job (OPS-30).

## 18. Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| ~~Q1~~ | ~~Address minimum 6 rejects `Delhi`, `Noida`, `Patna` (5 each). Keep 6 or move to 5?~~ | Surbhi | **CLOSED 6 Dec 2026: 5.** Her words: "5 for address, rest agreed" |
| Q2 | Is the "Non landline" answer meant for the mobile field only? (I read it so, as recorded in design 15; emergency phones accept 8-15 digits and landlines.) | Surbhi | The phone fixture |
| Q3 | Confirm the relabelling ("Second contact: ...", "Must send") counts as approved by "Rest the design is fine". | Surbhi | Four strings |
| Q4 | A joiner stuck on a Must-send document is told to ring HR, but only a System Manager can relax the tick. Is that acceptable, or should HR Manager see the tick? | Surbhi | Whether a follow-up is needed; not this build |
| Q5 | Does DTC's own HR role hold HR User, and can a real HR User save the prefilled Employee with DTC's 18 hand-made permission rows? | Engineer on a dev copy (AC-29) | Calling ask 1 done (kill criterion) |
| Q6 | Which fields and documents did DTC tick (page length)? | Surbhi / DTC HR | AC-41 |
| Q7 | Which role at DTC is the HR contact? | Surbhi | Nothing |
| Q8 | How many DTC rows hold a "bring it" promise? (read-only count on a dev copy) | Engineer | Fixture realism, AC-83 |
| Q9 | Does Employee's `options: "Phone"` refuse a value the form accepted? | Engineer | AC-126 |
| Q10 | Is "we keep a soft copy only" true for every tenant? | Surbhi | 13.2 sentence |
| Q11 | Aadhaar warning wording (counsel or Surbhi) | Surbhi / counsel | 13.4 text |
| Q12 | Name the owner of the 14-day pilot check; confirm no alarm is built | Surbhi | AC-140 |
| Q13 | Which page-test runner (jsdom or Playwright) | Test engineer | AC-73 |
| Q14 | Frappe behaviours to confirm in the installed version: a permlevel-protected field is reset or refused on save; unknown request arguments are dropped; file-name hash suffix keeps `File.file_name` unchanged | Engineer | AC-20, AC-84, AC-92 |
| Q15 | D-8: ask 8 copies the photo at the link step (not on the prefill). Accept? | Surbhi | US-23 |
| Q16 | Ask 7 | Counsel, Surbhi | US-22 only |

**None blocks the first day of work.** D-9 is settled.

## Assumptions

- `[ASSUMPTION]` DTC's HR staff hold HR User, not HR Manager (the premise of ask 1; not checked).
- `[ASSUMPTION]` One refusal with two lists when a form is both incomplete and wrong (AC-67).
- `[ASSUMPTION]` Retry gaps of 5, 15 and 30 seconds (from the design).
- `[ASSUMPTION]` The relabelling counts as approved (Q3).
- `[ASSUMPTION]` The server-side contact line is one string (`help_line`) used by the page and the refusals, to avoid two copies of the four-case logic.
- `[ASSUMPTION]` Never overwrite an existing Employee picture (AC-147).
- `[ASSUMPTION]` The profile photograph is class `internal` after hire.
- `[ASSUMPTION]` The new Access Log source is lawful as an accountability record; no consent is needed.
- `[ASSUMPTION]` Editing the DocType JSON moves `legal_hold`'s permlevel on migrate (AC-24 reads it back).
- Wording marked "my wording" in section 13 is mine, not the designer's.

## Subtract pass

Removed from this spec while writing it (each could have been added and none is asked for): a fallback sentence "You cannot make employee records" (a failure the design says may not occur); a new log DocType for login creation (one Select option instead); a new setting for the file cap or for who may relax a tick; a stuck-joiner alarm job; a per-document contact line (said once in the bar); a "legal hold" controller refusal alongside the permlevel (one mechanism, per her wording); a separate "Use their photo" button (kept only as the alternative in D-8); a junk-text check for addresses; an end-of-form summary; auto-link; tests for the stock list view. Kept because the requirement needs them: the one patch with a reverse step, the exact-name match and all-or-nothing replace (a real data-loss risk), the server-side hard stop, the `help_line` single source, the leave-page prompt, and the pin tests for things this slice must not move. **Removed nothing from her eight asks.**

## Ready check (Definition of Ready)

| Box | State |
|---|---|
| Brief: one user, one outcome; JTBD; competitive analysis; Kano; persona enhancements; WOW; out of scope; approved | Brief written and used; **its approval by Surbhi I did not see recorded** (the coordinator says she settled the decisions). Not checked. |
| Design: prototype reviewed; feedback logged; every state designed | Prototype v2 approved by her ("Rest the design is fine"); `ux-learnings.md` logging not checked by me. **Two recorded differences from the prototype:** the photo sentence (AC-149) and the address minimum (**5**, not the 10 the prototype draws). |
| `01c` written with SEC and PRIV | Yes (12 SEC, 7 PRIV). |
| `07` section 3 with OPS | Yes (OPS-14 to OPS-37). |
| Gap analysis | Yes, section 3, grounded in source read this session. |
| Epic and stories: named personas, INVEST, sized, linked, must-not stories | Yes (22 build stories, 79 points; US-22 blocked, 8). |
| Every story has an AC with an oracle | Yes (150 ACs plus 4 blocked drafts). |
| Traceability complete | **Yes, with the named gaps in 17.7.** |
| Permission matrix with negatives | Yes, section 8, including all five endpoints. |
| Edge cases | Yes, section 10. |
| NFR numbers | Yes, section 11. |
| Migration stated | Yes, section 12 ("nothing" where it is nothing). |
| Compliance sub-analysis | Yes, section 16, seven parts. |
| Every COMPLIANCE question has an owner and what it blocks | Yes, 16.6. |
| No prohibited capability | Yes, 16.7. |
| Existing Frappe app installed | Not applicable. |
| Open questions have owners; none blocks day one | Yes. |

**Verdict: passes, with four things said plainly.** (1) The brief's approval and the `ux-learnings.md` entry were not checked by me. (2) Three checks are manual and unfinished: AC-29 (HR User on DTC's permission rows, a kill criterion), AC-41 (phone length, a kill criterion) and AC-126. (3) Ask 7 is not ready and is not in the build. (4) The slice is big: 79 points; two waves are recommended (5.3). No box fails outright, so the "more than two boxes fail" rule is not triggered.

## Handoff note

**To the engineer (`/slice-build` is a separate step and needs her word).** The three things most likely to go wrong: (1) **do not widen `HR_ROLES`**; add a second tuple, and make the test in AC-9/AC-10 fail first; (2) **do not set `options` on the four Data fields and do not pass `ignore_validate`**; the checks live only in `submit_invite` (AC-62 to AC-66); (3) **for ask 8 copy the bytes into an Employee-owned `File` at the link step and run all four `employee_photo` steps**; pointing `Employee.image` at the joiner's file makes the picture vanish at 45 days and makes the next Desk save of that Employee raise (AC-144). Ship the server hard stop and the page change together. The Frappe behaviours listed in Q14 were read by security in another bench, not by me. I disagree with nothing above me except where stated: the design's claim about an existing `LABELS` test (section 0, item 5), the design's four settings strings (five), and the coordinator's "HR sees it, HR saves it" for the photo (section 0, item 7, D-8). **Ask 6 needs no new field; ask 7 stays out.**

## Surbhi's decisions at the wave B strategy gate (7 Dec 2026)

- Wave B strategy (00b-impact-analysis-wave-b.md, 07 §4 wave B): **approved** — one release, page and server together, night release.
- **Q2 closed:** the "no landline" rule applies to the joiner's own mobile number only. Emergency contact numbers still accept landlines (8-15 digits).
- **Q3 closed:** "Must send" and "Second contact: ..." wording approved as written.
- **Q11 closed:** the Aadhaar warning in 13.4 is used as written. It stays a warning, never a control (PRIV-5).
- Still open: Q6 (DTC's ticked fields and documents, for AC-41) and Q12 (owner of the 14-day pilot check; blocks release, not build).

- **Q12 closed (7 Dec 2026):** Surbhi and one DTC HR person (named in chat; name kept out of git) own the 14-day check after release. No alarm is built.

- **Q6 answered 7 Dec 2026 (approximate counts):** DTC asks for about 12 to 16 fields, 5 documents and 1 photo. **Note:** the form can ask for at most 10 fields (the name plus the nine ticks), so the measured case is all 10 fields, 5 documents (3 Needed, 2 Optional) and the photo.
  **AC-41 result, provisional, headless Chrome at 360 px wide, the built page with a stub server (not dev, not DTC's real ticks):** fresh form 3,795 px tall including 230 px of space kept for the Send bar (3,565 px of content); with all 8 rule-bearing fields wrong and every line showing, 4,257 px. A screen is taken as 758 px, so that is **5.0 screens fresh and 5.6 with every line showing. This is over the four-screen limit.** The cheapest cut named in the spec is the rights footer behind a link (about 230 px); on its own that does not reach four screens (about 4.7). No cut has been made. Surbhi decides.
- **AC-41 decided 7 Dec 2026:** Surbhi accepts about 5 screens. The page stays as built, with no cut. It will be re-checked on dev with DTC's real settings. **The form's maximum is 10 fields** (the name plus nine ticks); she had estimated 12 to 16.

## Surbhi's decisions after wave B fix round 1 (7 Dec 2026)

- **AC-44:** the Send bar stays at 244 px when a Needed document is outstanding (the HR contact line stays in the bar). The 195 px limit is relaxed to 244 px for that case.
- **AC-78:** the address stays a multi-line text box (textarea).
- **AC-53:** the extra save before Send is dropped; Send carries every value itself.
- Open: AC-139 says "48 KB" with no byte count. Tests use 49,152 bytes (48 KiB); the page is 47,955 bytes.
- **AC-139 (closed, 8 Dec 2026):** "48 KB" means **49,152 bytes**, as set in the approved 07 §4 wave B. After review fix round 1 the page is 48,646 bytes (506 left). The 47,955-byte figure and the 48,000 reading in 07 §5 are out of date.
