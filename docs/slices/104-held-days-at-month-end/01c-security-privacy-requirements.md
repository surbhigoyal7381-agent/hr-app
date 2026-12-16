---
slice: 104-held-days-at-month-end
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-11
status: draft - for the business analyst, with ⚠ items for Surbhi and counsel
inputs: [01-product-brief.md, 01b-ux-design.md, 07-devops-inputs.md §2, security-compliance-baseline.md, compliance-feature-map.md]
---

# 104 Held days at month end: security and privacy requirements

**Risk tier 1** (pay, permissions, personal data, messages to named people). I recommend; Surbhi decides. A ⚠ COMPLIANCE item needs her or counsel before the thing it gates ships.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`, SHA `76b40563e`. Files read this session: `attendance_correction.py` (`_employee_for` :283, `_export_standing` :313, `_scope_conditions` :340, `_refuse_outside_scope` :374, `_subject` :406, `month` :530, `_held_flags` :1039, `_totals` :1063, the range-reason gate :1780-1800, `team_days` :2403), `time_api.py` (docstring :1-41, `TIME_KEYS` :57, `SUBJECT_KEYS` :72, `get_time` :442, `_get_time` :462 and the §5 rule :468-471, `_month_block` :530-568), `held_day.py` (company fields :22-73, `_held_row` :330, `is_in_final_slip` :425, `_write_release` :430, `deduct_held_days` :542, `held_dates` :653, `_holidays` :665), `held_team.py` (`_team` :42, `held_days` :59, `send_held` :154-234, `MAX_ROWS`/`BULK_MAX_ROWS` :33-34), `punch_fix.py` (counsel comment :686-691, `refuse_slip_while_unconfirmed` :1204-1240), `notices.py` (`OWN_COPY` :51, `NOTICE_DOCTYPES` :52, `notices_feed` :60-165, `mark_all_seen` :206), `announcements.py` (`_write_rows` :445, `_email` :458), `payroll_slip.py` (`ENGINE_REF` :87, `_set_additional_salary` :216-272), `register_notice.py` (docstring, `_changes` :225-249), `attendance_export.py` :1-120, `access.py` (`security_logger` :29, `log_refusal` :71, `refuse` :96), `field_app_limits.py` :1-60, `portal.js` (`acHeldOn` :6546, `acHeldBanner` :6550-6572).

**Frappe source: read somewhere else, not from our bench.** There is no Frappe checkout in this repository or under `/Users/mac/hr-app`. I read `Notification Log` and `Notification Settings` in **another project's** checkout, `/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe` at `2a9a312aa4` (2 Dec 2026). Two facts below rest on that, and they are **not** verified against the Frappe version installed in `hrlocal-bench` or on production. Both need one check on our own bench before anybody relies on them.

**I did not touch dev or production.** Production numbers (456 held days, 196 people, 13,818 queued mails, 457 of 496 logins) are Surbhi's, read 11 Dec 2026. I did not re-read them and could not: a security review is done against the code and a dev environment.

**Labels used throughout:** **Verified in code** (file and line named) · **Verified by running it** (none in this document) · **Inference** · `[ASSUMPTION]` · **Unknown / not checked** · **Worry** (in its own list, §11) · **Obligation** (source and date).

---

## 0. Bad news first

1. **The arrear, built the way the brief suggests, would lose money and leave the wrong audit trail.** `payroll_slip._set_additional_salary` keys on `employee + salary_component + payroll_date inside the slip period + docstatus 1 + ref_doctype = ENGINE_REF` (`payroll_slip.py:233-239`) and keeps **one** record per that key, cancelling any other. Two held days released in the same month for one person would therefore pay **one** of them. Its reference also points at a rule set (`ref_docname = rule_set.name`, :266), not at the day, so the chain "this money → this day → this approval" cannot be walked. Verified in code. This is **P1 (blocks the release of part 4)** and it is cheap to get right now: see SEC-10.
2. **The arrear switch defaults ON at DTC** (Surbhi, 11 Dec), so the first thing part 4 does on a live tenant is write pay into a later month by itself, at a company with **zero** salary slips today. There is no dry-run evidence yet. Counsel's answer on next-month payment (brief Q8) is owed and no longer gates the default, which is her call to make; it does still gate my sign-off on the money path, so I have written it as ⚠ COMPLIANCE-2 rather than quietly dropped it.
3. **Good news, stated plainly because it was the thing most at risk:** the cross-month check does **not** break `time_api`'s §5 rule, and it creates no visibility a permitted caller does not already have. The full answer is §4.1.
4. **A type `Alert` notification does not send email** — `is_email_notifications_enabled_for_type` returns `False` for `"Alert"` before looking at any setting (`frappe/desk/doctype/notification_settings/notification_settings.py:56-57`, read in the other project's checkout at `2a9a312aa4`). So this slice does not add to the 13,818 queued mails and **unmuting would release nothing this slice writes** — *provided* SEC-7 holds, the row type really is `Alert`, and nothing in the new code calls `frappe.sendmail` (`announcements._email` :458 does; the reminder must not reuse that path). Needs one re-check on our own bench, because the version differs.
5. **Notification Log is not world-readable, but Administrator reads every row.** The doctype grants `read` to role `All` (`notification_log.json` permissions block) and narrows it with a permission query condition `for_user = <session user>`, with **an early return for `Administrator`** (`notification_log.py:53-60`, same outside checkout). So a support or break-glass session reads every person's notice subject. That is a second reason the dates-only rule matters, and the reason PRIV-1 is a Blocker-grade requirement rather than a style note.

---

## 1. Threat model in four lines

**1 · Who would want this data, and what is the cheapest way to get it?** Nobody outside. The realistic actors are a **supervisor** who can now see which of their people have unpaid days and can type a time in their name; a **store HR login** who could try to name any employee id at the new endpoint; a **colleague on a shared handset** reading a pinned notice; and an **Administrator or support session**, which reads every Notification Log row. The cheapest attack is not an attack: it is calling the new endpoint with somebody else's employee id.

**2 · What is the blast radius of one mistake?** One person per wrong answer at the endpoint, because it takes one employee id. One tenant if `_subject` is bypassed, because `held_day.held_dates` and the other Held readers use `frappe.get_all`, which applies no permissions (`held_day.py:653`). One person's **money** per mistake in part 4, and 196 people at once if the arrear job misfires on the DTC backlog. Nothing here crosses a tenant: every site is a separate Frappe site.

**3 · What does this make possible that was impossible before?** Four things. (a) A per-person count of **unpaid days across earlier months** in one call. (b) A daily unsolicited message about a person's pay. (c) A supervisor-initiated time entry pushed at the deadline — the filing right already exists (`held_team.send_held`), the push and the list are new. (d) **Money written by a job after the slip is final.** (d) is the one with no precedent in this product.

**4 · How would we find out?** Refusals are logged and now actually reach the file: `access.security_logger` raises the level that made every line vanish before ALV-391 (`access.py:29-60`). The gap: there is **no counter for this slice's job** (DevOps OPS-11) and **nothing that would tell us the arrear paid the wrong person** except the person's payslip. For the reminder, "a customer would tell us" is the honest answer today, which is why SEC-11 and PRIV-7 ask for the two counts rather than a log pipeline.

---

## 2. Data inventory

New fields are only the four on Company. Everything else is existing data reshaped, which is the point: nothing new about a person is collected.

| Field or object | Sensitivity | Purpose | Retention | Who may see it |
|---|---|---|---|---|
| Held-day **count per earlier month**, per person (new endpoint answer) | sensitive (pay-related) | tell the person, or a person entitled to act for them, that a day is unpaid | not stored — derived on each call, no cache | the person; their manager through `_subject`; HR inside their company and branch scope |
| "Days the person can still fix" count | sensitive | avoid asking for a fix that cannot be made (ALV-648) | not stored | same |
| Oldest held month | internal | where the "Show" button and the notice link land | not stored | same |
| **Reminder row** (`Notification Log`: `for_user`, `subject` = fixed sentence + dates, `link`, `read`) | sensitive — the subject reveals that this person has unpaid days, and which dates | tell the person | **one row per person, renewed in place, deleted when nothing is open.** No history. Frappe deletes rows over 180 days old (`NotificationLog.clear_old_logs(days=180)`, outside checkout) | the person; Administrator (see §0.5) |
| **Supervisor reminder row** | sensitive | tell the supervisor there is work | same, counts only, no names | the supervisor; Administrator |
| Supervisor-supplied **time** and **reason** (existing `Attendance Request` fields) | sensitive | correct a wage record | wage record — **at least 5 years** (counsel, 21 Nov 2026, relayed by Surbhi) | the employee, the filer, HR |
| **Arrear** (`Additional Salary`, amount, payroll date, reference) | sensitive — money | pay a day approved after the slip was final | wage record — at least 5 years | the employee on their payslip; HR; payroll |
| Company settings: bulk cap, payroll day, arrear switch, reminder switch | internal, not personal | configuration | with the Company record | whoever may edit Company in Desk |
| First-sight line "seen" marker | not personal if it stays on the device | show it once | device only, never written on the server (design D2) | nobody but the device |

**No new personal data is collected by this slice.** No GPS, no photo, no device id, no amount in any message, no free text in any notice. That sentence is a requirement, not a description: PRIV-1 and SEC-8 are what make it true.

---

## 3. Access intent, including who must NOT see what

The analyst builds the permission matrix from this table. "Already enforced" names the control that does it today; a new requirement number means the slice has to add it.

| Surface | Who may | Who must **not** | Enforced by |
|---|---|---|---|
| Cross-month check, own answer | the signed-in employee, for themselves | `Guest` | `_subject` returns `(me, True)` only for an **Active** employee (`attendance_correction.py:283-291`, the status filter at :289) — so a leaver's live login gets no answer. Already enforced; SEC-1 keeps it |
| Cross-month check, somebody else | a manager, for people in `_reports_to(deep=True)`; HR with the submit right, inside `_scope_conditions` | an employee for a colleague; a manager for a non-report; HR outside its companies or branches; **an HR login with no company and no branch — it looks after nobody** (`_scope_conditions` :370-374) | `_subject` → `_refuse_outside_scope` → `access.refuse("SEC-17")`. SEC-1 |
| Cross-month answer, content | counts and the oldest month | **anybody, including HR, must not get an amount of money, a day list, a punch time, a device id or a reason from this endpoint** | new: SEC-3 |
| Employee reminder | the person it is about | a manager, HR, a colleague, anyone reading the Home card over a shoulder (dates only) | new: PRIV-1. Frappe pins `for_user` (`notices.py` :95-99 and the doctype's query condition) |
| Supervisor reminder | the supervisor | anybody else; and it must name **no people** | new: PRIV-3 |
| Supervisor files a time | the employee's own manager, direct reports only (`_team` uses `deep=False`) | a manager for somebody else's report — one fixed sentence, no name, logged `SEC-1` (`held_team.py:194-198`) | already enforced |
| Bulk send size | up to the company's number | anybody sending more, whatever the client posts | new: SEC-5 |
| HR close line | HR, counts only | anybody; and **no ranking, no per-manager count, no "who ignored a reminder"** (AC-62 stands) | new: PRIV-3 |
| Arrear | written by the job after HR's approval | **no client may ask for it**; no manager may cause it directly; nobody may approve their own (`access.refuse_own_decision`, :109) | new: SEC-9 |
| Company's four new fields | whoever may edit Company in Desk | the employee never sees them | Frappe permissions; SEC-5 adds the server-side range check |

---

## 4. The four questions I was asked

### 4.1 Does the cross-month check break `time_api._get_time`'s §5 rule? — **No, and it is not a loophole.**

**What the rule actually says.** Two places. The module docstring: *"When the subject is not the caller, THIS MODULE RETURNS THE MONTH AND NOTHING ELSE … adding a key to the non-self branch is a visibility change, not a convenience"* (`time_api.py:16-23`). And the code comment at the branch itself: *"Adding a key here widens what a manager may see about a person's pay or leave, which §5 forbids for every persona including HR"* (`time_api.py:468-471`). It is enforced by `SUBJECT_KEYS = ("me", "is_self", "month")` (:72) and a test that asserts the non-self payload carries nothing outside that tuple. **Verified in code.**

**So the rule has a precise object: the keys of `get_time`'s non-self return.** The new check is a separate whitelisted call, not a key in that payload. Literally, it sits outside the rule.

**Does it widen anything in substance? No.** A caller who may open somebody's month can already get that month's held count: `attendance_correction.month(year, month, employee)` returns the day list and `_totals`, which includes `"held"` (:1063-1086), and `get_time`'s non-self branch ships `_month_block(payload, None)` — whose return includes `"totals"` (`time_api.py:556-568`). The portal already draws the non-self held banner naming the person: *"<name>'s held days are not paid until fixed"* (`portal.js:6569`). So twelve calls to `month()` already yield twelve months of held counts, through the same `_subject` gate. The new call replaces twelve calls with one. **Inference**, resting on those four line references.

**What does change, and what I require because of it.** Discoverability (one call, not twelve) and the words "not paid". Both stay inside the same gate. Three rules make that safe, and they are the requirements, not the reassurance:

- **SEC-2:** the answer must be a **separate** call. It must not be added as a key to `get_time` — that *would* break §5 as written, and would also fail the existing `SUBJECT_KEYS` test. It must also fail on its own, so a failure shows grey instead of green (design state D).
- **SEC-3:** the answer carries **counts and the oldest month, and nothing else**, for self and non-self alike. No money. The brief and the design never asked for an amount; HR's figure belongs on the payslip, which the person opens deliberately.
- **SEC-1:** it goes through `_subject`, with no scope logic of its own — the lesson from ALV-349, where the picker asked nothing of its own and offered 106 people a caller could open 34 of.

### 4.2 Does the pinned Home notice leak anything over a shoulder? — **A little, and the design already carries the right control. I am not asking for a new one.**

What a bystander could read, as drawn: *"3 days not paid yet: 4, 7 and 9 Nov. Add the missing time by 3 Dec."* That tells them this person has three unpaid days and which dates. It does **not** tell them an amount, a reason, who their supervisor is, or anything about anybody else. The design's dates-only glance rule (§4.2) and the name-inside-the-sheet choice (D3) are the controls, and they are the right ones.

Two honest qualifications.

- **The marginal leak is small, because the Attendance screen behind it already shows the whole month in larger type.** A control that hides one line while the screen behind it shows ten would be theatre.
- **The real exposure on a shared handset is the session, not the notice.** `System Settings.session_expiry` is site-wide; **I could not check DTC's value** — it is a production setting and I will not probe production. Slice 079 twice recorded that this setting is deliberately left alone because it is site-wide (`079/01c` :430, `joiner_invite.py:675`). So I am **not** proposing a session change in this slice: it would touch every member of staff for a one-line gain. It goes in residual risk with a named owner instead.

So: PRIV-1 makes dates-only binding and testable, PRIV-2 keeps the first-sight line free of a date and an amount, and the rest is accepted residual risk R-2.

### 4.3 Retention: is keeping **no** history of who was reminded right? — **Yes. Keep none. Here is what must be kept instead.**

I am not a lawyer. What I can say:

- **Obligation, data minimisation and storage limitation (DPDP Act 2023 s.8; Rules 2025).** A dated trail of who was reminded is personal data with no stated purpose. We would be keeping it in case someone later asks a question nobody has asked. That is the pattern DPDP tells us not to follow. *(Baseline §2; the §2 table was last verified 24 Aug 2026 and is **stale** past 90 days — this particular principle is not in doubt, but say "stale" if it is quoted to a customer.)*
- **Obligation, DPDP Rules 2025 Rule 6(1)(c) and (e)** — "visibility on the accessing of such personal data, through appropriate logs" and logs kept "for a period of one year" — read on `dpdpa.com` (a mirror, not the gazette) on **6 Dec 2026** for slice 099, per the baseline. **My reading: this is about *access to* personal data, not about a notice sent to the data principal themselves.** A reminder is not an access by a third party. So no one-year log duty attaches to it. **This is a reading, not advice** — it is ⚠ COMPLIANCE-1 below, and it blocks nothing, because keeping nothing is the conservative side of it.
- **What must be kept, and for five years: the wage record.** Counsel, 21 Nov 2026 (relayed by Surbhi, unsigned paste): *"attendance and wage records at least 5 years from the last entry (6 to 8 for tax/PF audits)"*, and *"Logging is a strict rule: who asked, who approved, timestamps, the reason, and the before and after values."* That lands on the `Attendance Request`, the three release fields on `Attendance` (`alvoraa_release_how / _by / _on`, `held_day.py:430-441`) and the `Additional Salary` — **not** on a reminder. PRIV-6 says so, and says no purge may touch them.
- **One cost, and it cuts both ways.** With no history we cannot answer "nobody told me." Neither can a worker prove we did not. I recommend accepting it: the held day is on the record, the fix route was open, and a nag trail is exactly the manager-watching view slices 085 and 086 refused. If Surbhi ever wants a defence, the cheapest honest version is a **count per company per month, no names** — and I would not build even that until somebody asks for it.
- Frappe's own clean-up deletes `Notification Log` rows older than 180 days (`clear_old_logs(days=180)`, outside checkout, not verified on our bench). That is not a control and must not be cited as one; it is a reason to reset `creation` on renewal (DevOps OPS-14) so a live reminder is not deleted under the person.

### 4.4 The arrear writes money. What audit trail is required, and by what rule?

**The rule is counsel's, 21 Nov 2026** (relayed by Surbhi): who asked, who approved, timestamps, the reason, and the before and after values; wage records kept at least five years. DPDP s.8(5) and Rule 6 are about security logging, not about money; they do not supply this. The grievance defence supplies the rest: a year later, the only question is "why is this line on my payslip, and who decided it".

**What that means concretely, and what is missing today.**

| Must be answerable | From what | State |
|---|---|---|
| Which held day is this money for? | the arrear's own reference | **Missing.** `ref_docname` is the rule set (`payroll_slip.py:266`). SEC-10 |
| Who asked for the time, and who typed it — the person or their supervisor? | `Attendance Request.owner`, and `_filed_for_someone_else` already distinguishes them (`punch_fix.py:610`) | exists, if the arrear points at the request. SEC-10 |
| What reason was given? | the request's mandatory reason | exists |
| Who approved, and when? | `alvoraa_reviewed_by` / `alvoraa_reviewed_on`, and the submit itself | exists |
| Before and after on the day | `alvoraa_release_how / _by / _on` on Attendance — they exist **because** `frappe.db.set_value` writes no Version row (`held_day.py:438-441`) | exists |
| Was the second held day in the same month also paid? | **Nothing answers this today**, and the existing keying would have overwritten it | SEC-10 |
| Who authorised the job to write money? | nothing: `_set_additional_salary` runs `ignore_permissions = True` on cancel, insert and submit (`payroll_slip.py:248, 269-271`) | SEC-9: the job must re-read the approval itself and refuse without it |

**A log line is not enough for a money event.** `access.security_logger`'s own docstring says the handler rotates at 100 KB with 20 backups, *"roughly 2 MB of history and then the oldest lines are gone for good … not a record you can answer a question about six months later"* (`access.py:49-53`). The record has to be the documents. The PM's subtract pass already said the `Additional Salary` **is** the record — that is right, and it is only true once SEC-10 makes it point at the day.

---

## 5. Obligations engaged

| Obligation | Source, and the date I last verified it | What it binds in this slice |
|---|---|---|
| **DPDP Act 2023, s.8 — minimisation, storage limitation, security safeguards** | baseline §2; table verified 24 Aug 2026 — **stale past 90 days**; s.8(5) and Rule 6(1)(b)(c)(e) re-read on `dpdpa.com` 6 Dec 2026 | PRIV-1, PRIV-6, SEC-3 |
| **DPDP — notice and purpose** | baseline §2, 24 Aug 2026, **stale** | nothing new: no new collection, no new purpose. Recorded so the answer is not "we did not think about it" |
| **Code on Wages 2019 and the Wages (Central) Rules 2026 (Form IX); Delhi Forms G/H; Haryana Forms C/D** | counsel, 21 Nov 2026, relayed by Surbhi, unsigned | PRIV-5: a supervisor-filed time must be visible on the monthly register notice or the payslip |
| **Counsel's conditions on a manager addition** — HR approval, mandatory reason, shown on the register or payslip; **no employee Confirm needed** for an addition in the employee's favour | counsel, 21 Nov 2026, relayed; implemented at `punch_fix.py:686-691` | part 2 rests on this. PRIV-4, PRIV-5 |
| **Retention of attendance and wage records: at least 5 years** | counsel, 21 Nov 2026, relayed | PRIV-6 |
| **A time HR itself changes must go on the notice, with HR's own reason** | counsel, 27 Nov 2026, relayed | unchanged by this slice; stated so part 2 is not mistaken for that case |
| **CERT-In 2022 — 6-hour incident report; 180-day India-resident logs** | baseline §3, verified 24 Aug 2026 — **stale**; the log-residency gap is open and is not this slice's to close | nothing new. This slice adds no log pipeline |
| **EU AI Act, GDPR** | baseline §4, 24 Aug 2026, **stale** | **not engaged.** No model, no profiling, no automated decision: nothing in this slice decides anything by clock or by rule. The design's §9 says the same |
| **OWASP ASVS 5.0 L2** | baseline §5, adopted | SEC-2 (authenticated POST, Guest refused), SEC-8 (no untrusted text into stored HTML) |

**Compliance feature map rows this slice leans on, with their honest status:** B4 *`ignore_permissions` register and a CI counter that can only go down* — status `?`; A2 *immutable audit ledger* — `?`; A6 *retention and purge engine with legal hold* — `?`; F4 *comp data visibility scoped tightly* — `?`. **None of these exists as a platform control.** So this slice cannot lean on them: SEC-4 uses a measured count instead of a register, and PRIV-6 states the five-year rule as "no purge job may touch these" rather than as a policy in an engine that is not built.

---

## 6. Abuse cases

Each one uses the production shape Surbhi read on 11 Dec 2026, and each names what must exist for the control to be observable at all — the slice 028 lesson, where a rule read 0 on 806 appraisals because no review had reached the stage it guarded.

| # | Actor, state, path | What they would see or do | Control | Observable only if |
|---|---|---|---|---|
| A1 | **A store HR login with no company and no branch**, calling the new check with any employee id | nothing: `_scope_conditions` returns `[["name","in",[]]]` for an HR role with no scope (`attendance_correction.py:370-374`) | SEC-1 | the test site has an HR login holding `HR User` with no company **and** no User Permission. An empty result from the wrong role looks identical to an open door |
| A2 | **A manager**, valid session, posting a colleague's employee id (not a report) | refused, and one `SEC-17` line is logged | SEC-1 | the manager has at least one real report, or `_team`/`_subject` short-circuit for a different reason |
| A3 | **A curious supervisor** at DTC on hand-over day | sees, for their direct reports only, how many days need a time — a list that already exists (`held_team.held_days`) | existing scope + PRIV-3 (counts in the notice, no names) | at least two reports with an odd-punch Held day inside the 92-day look-back |
| A4 | **An over-scoped supervisor** who bulk-sends 20 invented times without asking anybody | invented times reach HR; HR approves in a pile. The field is empty by design, the hint says "the time you were told or saw", HR sees it was added by a supervisor, the employee is told (D3) and can dispute | PRIV-4 + existing `_filed_for_someone_else` + the ⚠ aggregate check in brief P5, **out of scope here** | the employee has a login. **457 of 496 do; some affected people have none**, and for them the dispute path does not exist. That is R-3 |
| A5 | **A colleague on a shared handset**, portal already signed in | the pinned row: N unpaid days and up to three dates | PRIV-1 (dates only) | the person has at least one held day they can fix |
| A6 | **A departing employee** whose Frappe login still works (ERPNext does not disable a leaver's login) | nothing: every lookup in this path is `_employee_for`, which filters `status = "Active"` (`attendance_correction.py:289`) | SEC-1, PRIV-8 | a test employee with `status = "Left"` and a live `user_id`. Without that row the control is untested |
| A7 | **Administrator or a support session** reading `Notification Log` in Desk | every person's notice subject, because the permission query condition returns early for Administrator (outside checkout, `notification_log.py:56-57`) | PRIV-1 is the only control: dates, never amounts or names | — |
| A8 | **A guest** on any portal route | refused. No public page, no guest access, no self sign-up in this slice | SEC-2 | — |
| A9 | **The job itself**, on day one at DTC | 196 people get a notice at once, and the arrear switch is ON | SEC-6 (reminder off switch, read first), brief Q5 (backlog) | the company switch `alvoraa_hold_odd_punch_days` is on **and** odd-punch days exist. On a clean test site **nothing is Held**, so a green reminder test proves nothing without seeded Held rows |
| A10 | **Two held days for one person released in the same month**, arrear ON | one of the two is paid; the other is silently cancelled by the replace-not-add key | **SEC-10. This is the money bug** | two Held days for one employee in one month, both approved after the slip is final. 66 of the 92 November people have exactly one day, so a careless test would never hit it |
| A11 | **A reprocess** pushes an arrear-paid day back to Held | pay for a day that is held again | SEC-11 | a reprocess run on a month that already carries an arrear |
| A12 | **An employee types a reason containing HTML** on a fix, and a notice repeats it | stored-script risk: `notices.py:160` runs `html.unescape` on the subject for `OWN_COPY` kinds | SEC-8: no free text in any notice subject | a reason field containing `<img src=x onerror=...>` in the test |

---

## 7. Security requirements

Each one says what must be true and how it will be tested. The analyst traces every one to an acceptance criterion.

| # | Requirement | How it will be tested |
|---|---|---|
| **SEC-1** | The cross-month check resolves its subject through `attendance_correction._subject` and **has no scope logic of its own**. It refuses, with the existing words and one `access.log_refusal` line, for: a colleague, a non-report, HR outside `_scope_conditions`, an HR login with no company and no branch, and a login whose Employee record is not `Active`. | Four negative tests, one per actor in §6 A1, A2, A6 and an employee-for-colleague case, each asserting `frappe.PermissionError` **and** that a refusal line was written (assert the logger output, not that `log_refusal` was called — the ALV-391 lesson: 24 tests asserted the call while every line was thrown away). One positive test per permitted persona, naming the role and the site in the test name. |
| **SEC-2** | The check is **its own** `@frappe.whitelist(methods=["POST"])` call, refuses `Guest`, is not added as a key to `time_api.get_time`'s payload (self or non-self), carries **no server cache and no client cache beyond the open panel**, and fails on its own — an error or timeout returns an error, never `0` and never an empty list. | The existing `TIME_KEYS` / `SUBJECT_KEYS` payload-key test stays green with no edit. A `Guest` call asserts `PermissionError`. A test that forces the read to raise asserts the endpoint returns an error and that the banner paints state D (grey), never state A. |
| **SEC-3** | The answer's top-level keys are a **declared tuple** asserted by a test, the same discipline as `SUBJECT_KEYS`. It carries: per earlier month, the count of unpaid held days and the count the person can still fix; the oldest held month; and an error marker. It carries **no money, no day list, no punch time, no device id, no reason, no employee name beyond the subject's own** — for every persona, including HR. | A test asserts the key tuple and fails on any key outside it. A second test asserts that no value in the answer is a currency amount, for a self caller and for an HR caller. |
| **SEC-4** | No new unscoped reader. The new code must not query Attendance, Attendance Request, Salary Slip or Holiday for a subject before `_subject` has returned, and must not call `held_day.held_dates` (which is `frappe.get_all`, so no permission applies — `held_day.py:653`). `ignore_permissions` in `alvoraa_portal` must not rise above **1957**, the count measured in this worktree today (`grep -rn "ignore_permissions" --include="*.py" alvoraa_portal | wc -l`). | A static test that the new module contains no `ignore_permissions` and no `get_all` on those four doctypes outside the gated function. The CI counter from map row B4 — which does not exist yet; until it does, the review re-runs the grep and compares to 1957. |
| **SEC-5** | The bulk cap is read from the subject company **on the server at call time** and enforced in **both** `send_held` and `send_bulk`. The client's number is never trusted. The Company field refuses a save outside 1-50 by name, range and value; `0` is not "no limit"; the list's 50-row page length (`held_team.MAX_ROWS`) is unchanged. | Post 21 rows with the company cap at 20 → refused, nothing filed. Post 21 rows after editing the cap in the browser → still refused. Save the Company with 80 → refused with the words in design §6. Assert `MAX_ROWS` is still 50. |
| **SEC-6** | The daily job reads the company's **reminder switch first** and returns before any other query when it is off; it never writes for an employee who is not `Active`; it deletes a person's row when they leave, go on approved leave covering the days, or the company switches held days or reminders off. Running it twice writes **nothing** the second time. | Run the job at a company with the switch off and assert zero writes and one settings read. Seed a `Left` employee with a live `user_id` and a held day; assert no row. Run the job twice; assert zero writes on the second run (DevOps OPS-18). |
| **SEC-7** | Nothing in this slice sends or enqueues email. Rows are written with `type = "Alert"`; the new modules contain no `frappe.sendmail` and do not reuse `announcements._email`. | Count `Email Queue` rows before and after the job and after an arrear write; require no change. A static check for `sendmail` in the new modules. |
| **SEC-8** | No employee-supplied or supervisor-supplied free text ever reaches a `Notification Log.subject` or the Home row. Every sentence is a fixed template; dates and times are formatted on the server. | File a fix whose reason contains `<img src=x onerror=alert(1)>`, run the job and the supervisor-send path, then assert that string appears in no notice subject and that the rendered Home card contains no `<img`. |
| **SEC-9** | The arrear runs as **its own job**, never inside a Salary Slip save. Before writing, it **re-reads** the authorising approval — a submitted Attendance Request for that employee and day, with its approval recorded — and refuses, writing nothing, if it is absent. No client argument can cause an arrear. The `ignore_permissions` use stays confined to the `Additional Salary` insert/submit/cancel. | Call the arrear function for a day with no approved request → nothing written. Call it for a cancelled or withdrawn request → nothing written. Assert no whitelisted endpoint reaches it. Assert the slip's `validate`/`on_submit` path does not call it. |
| **SEC-10** | **One `Additional Salary` per (employee, held day)**, not per month and component. Each one carries a reference the auditor can walk: `ref_doctype` / `ref_docname` pointing at the authorising `Attendance Request` (or the `Attendance` row), **never at a rule set**. Two held days released in the same month produce **two** lines, both amounts intact. Running the job twice produces no duplicate and no cancel-and-amend churn. | The §6 A10 test: two held days, same person, same month, both approved after the slip was final; assert two lines, both amounts, and that each reference resolves to the right day. Re-run; assert no new document and no cancellation. |
| **SEC-11** | A reprocess that returns an arrear-paid day to Held cancels that arrear, and the day is never paid twice. The job emits two numbers a day — arrears made, arrears failed — with **no names, no dates and no amounts**; the worker's arguments carry the company only. | Pay an arrear, reprocess the month, assert the day is Held and the arrear cancelled and that the net effect on the person is one payment or none, never two. Assert the log line matches a fixed shape with no personal values. |

---

## 8. Privacy requirements

| # | Requirement | How it will be tested |
|---|---|---|
| **PRIV-1** | **The glance rule.** No `Notification Log.subject` and no Home card row written by this slice contains an amount of money, a person's name (the supervisor's included), a reason, a punch time other than the one time a supervisor added, or a device id. Dates only, plus "Your supervisor" where the design says so. The supervisor's name appears only inside the opened sheet. | A test over every sentence the slice can write (all three employee moments and the supervisor moment) asserting: no `₹`, no digit group that is a currency amount, and no employee or supervisor `employee_name` substring. Run it with a seeded person whose name is a common word, so the assertion cannot pass by luck. |
| **PRIV-2** | The first-sight line carries **no date and no amount**, is kept on the device, and **nothing records on the server who saw it**. | Assert the string has no date and no amount. Assert no server write happens when it is shown or dismissed: no new DocType row, no field on Employee or User. |
| **PRIV-3** | The supervisor notice and HR's close line carry **counts only** — people and days, where each day sits. No names in the notice, no ranking, no per-manager count, no count of reminders sent or ignored, anywhere, on any surface (AC-62 stands). | Assert the supervisor notice contains no employee name. A static test that no new endpoint or payload key returns a per-manager or per-person reminder count. |
| **PRIV-4** | When a supervisor files a time, the employee is told **in the same request that files it** (design D3). A failure to write that notice is logged and **must not** block the filing, and must not leave the employee untold silently — the next run of the job repairs it. | File as a supervisor; assert the employee's row exists with the D3 wording. Force the notice write to raise; assert the request is still filed, the failure is logged, and the next job run creates the row. |
| **PRIV-5** | ⚠ COMPLIANCE-3. A supervisor-filed time that HR approves must be visible to the employee on the **monthly register notice or the payslip**, per counsel's 21 Nov condition. `register_notice._changes` already includes a manager-filed row — it skips only the employee's own (`register_notice.py:244-247`) — but the whole paper round sits behind the Company switch described in `register_notice.py`'s docstring, which **ships off**, and **I could not check whether DTC has it on**. So the slice must state, per company, which of the two discharges the condition, and the payslip must name the day when the register notice is off. | A test that a manager-filed held-day fix appears in `register_notice`'s rows for the month. A second test that, with the register switch off, the approved day is named on the payslip (held-days block or the Arrear line). **The per-company check at DTC is a question for Surbhi, not a test** — see ⚠ COMPLIANCE-3. |
| **PRIV-6** | **Retention.** No history of who was reminded: one row per person, renewed in place, `creation` reset on renewal, deleted when nothing is open. No new DocType. No per-person log line. And the decision-bearing records — `Attendance` with its three release fields, `Attendance Request`, `Additional Salary` — are **wage records kept at least five years** (counsel, 21 Nov 2026): no purge, clean-up or job added by this slice may delete or anonymise them. | Fix the last day and assert the row is gone. Renew and assert `creation` moved (re-read the row after writing). Count rows after 30 simulated days for one person and require **1**. A test that the slice adds no delete or purge path touching those three doctypes. |
| **PRIV-7** | The job's own observability is **two counts a day and nothing else**: rows written, rows deleted, failures. No names, no dates, no amounts, in the log line or in the worker's arguments. A failure for one person does not stop the rest. | Assert the log line against a fixed shape. Make one person's write raise; assert the others still ran and the count reports one failure. |
| **PRIV-8** | Nobody is reminded about a day they cannot fix: the ALV-648 days whose scans already pair, the ALV-651 days that never pair, a day with a request already waiting, a day covered by approved leave, and a leaver's days. This is kill criterion 5 in the brief and a dignity harm, not a cosmetic one. | One test per category, each asserting no row and no date in any row. The leave case needs an approved `Leave Application` covering the held day — the brief's X11, which is marked "not checked". |

---

## 9. ⚠ COMPLIANCE items — Surbhi or counsel

| # | Item | Who | What it blocks | My fail-closed default meanwhile |
|---|---|---|---|---|
| **⚠ C-1** | My reading that DPDP Rules 2025 Rule 6(1)(c)/(e) logging duties concern *access to* personal data and not *notices sent to the data principal*, so keeping no reminder history is correct. I am not a lawyer. | counsel; Surbhi owns the question | nothing — keeping nothing is the conservative side | keep no history (PRIV-6) |
| **⚠ C-2** | Brief Q8, still owed: is paying a day that was worked in the **next** month's run, after HR's approval, acceptable under the Code on Wages? Surbhi has decided the switch defaults **ON** where held days are on and that counsel no longer gates the default (11 Dec 2026). I record that this is **her decision, taken before counsel answered**, and that part 4 writes pay by itself at DTC on that basis. | counsel; Surbhi has already accepted the risk | my sign-off on part 4 going live, not the build | the arrear only ever follows a human approval, is named on the payslip, and is cancelled if the day returns to Held (SEC-9, SEC-10, SEC-11) |
| **⚠ C-3** | Counsel's 21 Nov condition for a manager-added time includes *"showing it on the monthly register or payslip"*. **Is slice 088's monthly register notice switched on at DTC?** I will not probe production to find out. If it is off, the payslip is the only disclosure, and with the arrear switch off and HR paying by hand there would be **no disclosure at all**. | Surbhi, in one look at the Company record | part 2 at any company where the register notice is off and the arrear switch is off | PRIV-5: the payslip must name the day whenever the register notice is off |
| **⚠ C-4** | Brief Q5: does the day-one run send the October and November backlog — 456 days, 196 people — or only days from the start date? This is a volume and tone decision, not a legal one, but 196 unsolicited pay messages in one morning at one customer is the kind of thing a customer hears about first. | Surbhi | the first live run | start from the switch-on date; send the backlog only on her word |

---

## 10. Findings against existing code (requirements stage)

Not a review — these are what I noticed while tracing the paths this slice will use.

| Level | Finding | Scenario |
|---|---|---|
| **P1** | `payroll_slip._set_additional_salary` cannot carry two arrears for one person in one month, and its reference points at a rule set | §0.1 and §6 A10. **Verified in code**, `payroll_slip.py:233-239, 266`. Fixed by SEC-10 before part 4 is built, not after |
| **P3** | `notices.py:160` unescapes the subject for `OWN_COPY` kinds. Safe today because every such subject is server-built, but it is one careless `format(reason)` away from stored script | SEC-8 keeps it safe for this slice. The general hardening is not this slice's work |
| **P4** | DevOps §2 bad-news 5 asked whether Frappe deletes old `Notification Log` rows. **Answer: yes, `clear_old_logs(days=180)`** — read in another project's Frappe checkout at `2a9a312aa4`, not ours. Worth one check on our bench; it supports OPS-14's "reset `creation`" either way | — |
| **P4** | DevOps §2 4 says a notice subject "is searchable on Desk by anyone with that doctype's read". **Narrower than that**: the permission query condition pins `for_user`, with an early return for `Administrator` (same outside checkout). Dates-only is still the right rule, for the Administrator case | — |

**Scoped-reader siblings (lesson 2).** I grepped every reader of `status = "Held"` in `alvoraa_portal` and `hrms` outside tests: `punch_fix` (7 call sites, all inside a day the caller already reached), `payroll_slip:178`, `attendance_analytics:370`, `held_day:332/463/656`, `attendance_export:232`, `attendance_correction:984/1044/1793/2614-2616`, `held_team:73/270/340`. Of these, `held_day.held_dates` and `held_day._held_row` apply **no** permission of their own — they are called from slip and release paths that already know their subject. **The new check must not become the first unscoped sibling** (SEC-4). I did **not** read `attendance_analytics`' own branch gate; `attendance_correction.py:395-396` says it uses the same `SEC-17` code, but I have not verified the analytics line. **Not checked.**

---

## 11. Worries — not findings

Each of these I could not write as *this actor, in this state, calling this path, sees this data*.

1. **A 29-day daily notice about Rs 830 could read as pressure.** The brief's P1 says the same. I cannot state it as a control failure, and I would not build a snooze on a guess.
2. **A supervisor who types a round shift end for a favourite.** The brief's P5 proposes an aggregate check and leaves it out of scope. I agree with leaving it out: a per-person check would be the watch view we refuse.
3. **Session persistence on a shared handset.** Site-wide setting, value at DTC not checked, and changing it would touch every member of staff for a one-line gain.
4. **196 notices in one morning** reading as a tenant-wide incident to a customer who was not told it was coming. Operational, not a control.

---

## 12. What I could not verify, and the access I would need

| Not checked | What would settle it |
|---|---|
| Frappe's `Notification Log` behaviour **on our bench** — `clear_old_logs`, the `Administrator` early return, and that `Alert` never emails | `grep` those three functions in the Frappe inside `hrlocal-bench`. I had no Frappe checkout under `/Users/mac/hr-app` and read another project's copy instead |
| Whether DTC has slice 088's monthly register notice switched on | one look at the Company record on dev, or Surbhi's answer (⚠ C-3). Not by probing production |
| `System Settings.session_expiry` at DTC | same |
| Whether DTC has an `Arrear` salary component, and whether its "Depends on Payment Days" is off | the brief marks it `[ASSUMPTION]`, seen only in tests (`test_pay_slip_marks_067.py:39-40, 529-539`). A dev check before part 4 |
| `attendance_analytics`' own branch gate | read the function; one grep |
| Anything at all by running it | I ran no bench command, no site, no test. Every claim here is from reading code |

---

## 13. Residual risk

| # | Risk | Accepted by | Date |
|---|---|---|---|
| **R-1** | Part 4 writes pay into a later month by itself at any company where held days are on, with counsel's answer on next-month payment still owed | Surbhi (decision 8, brief §5) | 11 Dec 2026 |
| **R-2** | A bystander on a shared handset can read that the signed-in person has N unpaid days and the dates. Mitigated to dates-only; the session itself is unchanged | **proposed to Surbhi — unaccepted until she says so** | — |
| **R-3** | Some affected people have no login at all, so a supervisor acts for them and the D3 disclosure and the dispute path do not reach them. Counsel's register-notice route is the substitute, and ⚠ C-3 is open | **proposed to Surbhi — unaccepted** | — |
| **R-4** | We keep no record that a person was reminded, so we cannot answer "nobody told me" | **proposed to Surbhi — unaccepted.** My recommendation is to accept it (§4.3) | — |
| **R-5** | No platform audit ledger, retention engine or `ignore_permissions` CI counter exists (map rows A2, A6, B4 all `?`), so the five-year wage-record rule rests on "no purge job touches these" rather than on a control | security engineer, carried from the baseline | 11 Dec 2026 |

---

## 14. Subtract pass

**Removed from my own draft, with the reason:**

- A **rate limit** on the new endpoint. `month()` has none, the call is about four indexed reads, and `_subject` refuses and logs anything outside scope, so a limit would buy nothing and add a failure mode on a shop-floor phone.
- A **new audit DocType for the arrear.** The `Additional Salary` is the record once SEC-10 makes it point at the day. A second record would need its own retention answer.
- **Reveal-with-reason** on the cross-month count. The count is already visible one month at a time to the same callers; a reason prompt on an aggregate of what you may already read is theatre.
- A **DPIA** for this slice. No new collection, no new purpose, no profiling, no model. The baseline's DPIA gate is on the measurement engine, not here.
- A **consent record** for the reminder. It is a notice to the data principal about their own pay, and the employment basis already covers the underlying processing. ⚠ C-1 is the open question, and it does not need a consent object either way.
- A **session-expiry change** for shared handsets. Site-wide, affects everybody, one-line gain. It is R-2 instead.
- A **new security log pipeline or CI gate.** `access.security_logger` already writes since ALV-391, and this slice adds no new refusal class. The two daily counts in PRIV-7 are the whole of the new observability.
- An **"amount unpaid" figure** in the new answer, which I briefly considered because HR would like it. It is the one real widening available here, and nothing in the brief or design asked for it.

**Nothing was added for completeness.** Nineteen requirements, each tied to one of the twelve abuse cases or to a named obligation. If the analyst finds one that traces to neither, it should be deleted.
