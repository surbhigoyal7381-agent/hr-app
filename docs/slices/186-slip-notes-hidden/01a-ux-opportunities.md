# Slice 186 — HR notes on a Salary Slip stay HR-only: UX opportunities scan

**Mode:** opportunities scan (no prototype). **Author:** hrms-ux-designer. **Date:** 17 Dec 2026.
**Read:** worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, SHA `a4fca9c82`.
**Not done:** no bench opened, no screenshots, no web research. Everything about running behaviour
comes from the brief (ALV-708) and is labelled "brief". I read files only.

Labels: **proven** (I read it in this checkout) · **brief** (the brief says it was proven on a bench or on production; I did not repeat it) · **inferred** · **not checked** · `[recall — verify]`.

---

## 1. The answer first

**Bad news first: two facts in the brief and in the code disagree, and the answer changes the fix.**

- `hr_api.py` (about lines 2124-2170) says the **Employee role no longer reads Salary Slip at all**,
  and that the portal shows each payslip itself after an ownership check. (proven, comment in the code)
- The brief says production still lets Employee read Salary Slip on all 7 sites, and a local bench
  returned the notes over real HTTP. (brief)
- I found no patch in `alvoraa_portal/alvoraa_portal/patches` that removes that permission. (proven for that folder only; hrms and site data not checked)

So the comment may describe an intent that never reached the sites. Either way the guard is still right:
the notes must be unreadable even where the slip is readable. But the engineer should ask which is true
before writing the spec, because if the Employee read is the real hole, closing it may be a second, bigger fix.

**No new screen is needed.** This is a back-end guard. The only visible change worth considering is a
one-line hint on the HR timeline (section 5). The employee sees nothing new, and nothing is taken away.

---

## 2. Where a slip's notes show today

| Surface | Who sees notes | Evidence |
|---|---|---|
| Desk Salary Slip form, timeline | Anyone allowed to open the slip. Intended: HR. Real today: also the slip's own employee. | brief (getdoc and get_docinfo return them in full) |
| `/api/resource/Salary Slip?fields=["_comments"]` | First 97 characters, same people | brief |
| Slip print view | No notes | brief |
| ESS Pay screen and `_payslip_payload` | No notes. I searched `templates/includes/ess/parts/pay.html` for "comment" and "note": nothing. | proven (pay.html); payload function body brief only |
| Line manager | No path found. Managers get User Permissions on four named doctypes and Salary Slip is deliberately not one of them (`manager_scope.py` docstring and line ~102). So a manager has no slip read from that route. | proven (docstring); a manager who is also HR not checked |
| Employee Advance notes (the guard to copy) | Only people who may read that advance | proven, see section 3 |

The notes are written by `post_slip_notes` in `payroll_slip.py` (about line 455) with
`doc.add_comment("Comment", text)`. The first note will be the held-day note. Its text says days are
"neither paid nor deducted until … HR approves it". That is HR working language about pay. An employee
reading it without context could read it as an accusation or a pay cut. (proven, `_held_note`)

---

## 3. The guard that already exists (to describe, not to redesign)

- `advance_access.py`: `comment_query_conditions` (lists) and `comment_has_permission` (one row),
  wired in `hooks.py` under `permission_query_conditions` and `has_permission` with key `"Comment"`.
  (proven, hooks.py about lines 783 and 821)
- Rule: a Comment on an Employee Advance follows the advance's own rule. Comments on every other
  doctype pass untouched. Administrator passes. (proven)
- **Trap for the engineer, not the designer:** Frappe takes one function per doctype key. `"Comment"`
  already points at the advance function, so Salary Slip cannot add a second entry. The two rules must
  be joined in one place. Also, `"Comment"` already has a `validate` hook (`grooming.refuse_side_record`),
  so there are two other Comment rules to keep working. (proven; how Frappe merges them is inferred)
- **Sibling to check, not in scope:** `salary_slip_history.py` turns on change tracking for Salary Slip
  (ALV-487), which creates Version rows. The Advance guard covers Version as well as Comment because the
  history carries the same facts. A slip's Version rows may also show HR's after-submit edits to the
  employee. Not checked. Recommend the spec decide yes or no.

---

## 4. Competitors (all `[recall — verify]`; no trial accounts, no pages fetched this run)

| Product | How internal payroll notes are separated from the payslip | Label |
|---|---|---|
| Keka | Payslip is a published, employee-facing document. Payroll-run remarks live in the admin payroll screens. | `[recall — verify]` |
| Darwinbox | Same shape: employees get a published payslip; HR processing comments sit in the payroll admin. | `[recall — verify]` |
| greytHR | Employee sees released payslip; HR sees processing and hold remarks in the payroll console. | `[recall — verify]` |
| Zoho People | Payslip is a generated PDF; notes on a payroll run are admin-side. | `[recall — verify]` |
| Workday | Strong separation by design: security groups decide which fields and notes a role can see. | `[recall — verify]` |
| SAP SuccessFactors | Role-based permissions per data field, so payroll comments are a different permission from payslip view. | `[recall — verify]` |

**What the pattern says (inferred, weak because unverified):** nobody mixes HR notes into the employee's
own document. The employee gets a published payslip. The notes sit in a separate HR place. We have the
same split, except ours is one record, so the split must be enforced by a guard. I would not rely on
this table for a decision. It is context only.

---

## 5. Persona by persona

| Persona | Idea | Job it serves | In a thin slice? | Size |
|---|---|---|---|---|
| **Employee** | Nothing changes. Own payslip, deductions and "why" stay as they are. Notes are simply never returned. | Trust: they never see HR's working words about their pay. | **Yes**, that is the whole fix | S |
| **Employee** | If a held day affects their slip, tell them in their own words on the payslip ("2 days are held, see Time"). | Understand every number that affects them | **No.** Out of scope per the brief. Put in "not in this slice". | M |
| **HR Manager** | Keep reading and writing slip notes in the Desk timeline exactly as now. A person with HR scope must still see them. | HR keeps its working record | **Yes**, must still work; this is the main regression risk | S |
| **HR Manager** | One-line hint above the timeline comment box: "Notes on a payslip are visible to HR only." | A person typing a note knows who can read it | **Maybe.** See below. | S |
| **Line manager** | Nothing. No slip access today, so no notes. State in the spec that a manager who is not HR gets none. | Privacy of a report's pay | **Yes**, as an acceptance line only | S |
| **CXO** | Nothing visible. They read aggregates, not slips. If a CXO login has HR scope it behaves as HR. | One trusted figure | **No change**; confirm only | S |
| **Customer IT / DPO** | One sentence in the privacy notes: "HR notes on pay records are not readable by the employee." | Visible isolation | Docs only | S |

### Does HR need a visible cue?

**Recommendation (not a decision):** a hint is optional and I lean to **yes, if it costs no new code path**.
Reasons for: today the Desk timeline looks identical to every other form, and HR cannot tell from the
screen that these notes are private. HR writing a candid note on a held day deserves to know the
employee cannot read it. Reasons against: it needs a client script on Salary Slip, and
`public/js/salary_slip_recovery.js` is already loaded for that form (proven, hooks.py line 141), so the
cost is about one line in an existing file. That is rung "customisation", not a new component.
If the engineer finds it needs more than that, drop it. The guard alone meets the goal.

**Prototype:** none. A one-line hint is not worth a clickable page. I would show the user the exact words
in the brief instead.

Exact words (English): **"Notes here are visible to HR only. The employee cannot see them."**
Hindi (machine-drafted, needs native review): "यहाँ लिखे नोट्स केवल HR को दिखते हैं। कर्मचारी इन्हें नहीं देख सकता।"
(The Desk form is an HR screen today; Hindi is only needed if HR works in Hindi. Not checked.)

---

## 6. What not to copy

- **A second "employee-visible note" field on the slip.** Competitors publish remarks to the employee, but
  our brief says out of scope, and a held-day explanation for the employee is a separate design.
- **A new HR-notes screen or tab.** The Desk timeline is already where HR looks.
- **Hiding notes by removing the timeline for everyone but HR on the client.** Client-side hiding fails:
  the API returned them over real HTTP (brief). The guard must be on the server.

---

## 7. Findings (severity on the P0-P4 ladder)

| ID | Finding | Kind | Impact | Severity |
|---|---|---|---|---|
| SN1 | Employee can read HR's slip notes through four server paths (brief). No note exists on any slip in production yet (brief). | Fix | High, privacy | **P1 before the held-day note is switched on; P2 today** (nothing to leak yet) |
| SN2 | Code comment and production report disagree on whether Employee has read on Salary Slip | Question | High | Resolve before spec |
| SN3 | One `"Comment"` hook slot, already used by the Employee Advance rule | Risk | Medium | Spec must say how the two rules join |
| SN4 | Version rows on Salary Slip (ALV-487) may expose HR edits | Risk | Medium | Not checked; spec to decide |
| SN5 | HR sees no cue that notes are private | Improve | Low | P4 |
| SN6 | Held-day note wording is HR's, not plain-words for a worker | Keep out | Low | Moot once hidden; but if it ever becomes employee-visible it needs rewriting |

**Keep (works today):** the ESS payslip never shows Comments; the print view does not; another person's
slip is refused (all brief).

---

## 8. Questions and decisions

- **Question (SN2) — owner: hrms-fullstack-engineer.** Does the Employee role really hold read on Salary
  Slip on the production sites, or only on the local bench? Why it matters: if yes, the code comment in
  `hr_api.py` is untrue, and the other fields on the slip are exposed to Desk access too (not just notes).
  Smallest question: read the Custom DocPerm rows for Salary Slip on one tenant, read-only.
- **Decision (user, SN4):** include the slip's Version history in this guard, as Employee Advance does?
  My recommendation: include it if the check is as small as the Comment one; otherwise log a ticket.
- **Decision (user, SN5):** add the one-line HR hint? My recommendation: yes, if it fits in
  `salary_slip_recovery.js` with no new file.

---

## 9. Not in this slice

- Plain-words held-day message on the employee's payslip.
- A "notes for the employee" field.
- A list of all notes across slips for HR.
- Notifying HR when a note is written.

---

## 10. What the analyst must turn into acceptance criteria

1. An Employee, and a line manager without HR scope, cannot read a Comment on a Salary Slip by any path:
   `getdoc`, `get_docinfo`, `/api/resource/Salary Slip` with `_comments`, `/api/resource/Comment`, and a
   report or list view. Each path gets its own test that sends the real request.
2. An HR Manager in scope still reads and writes slip notes in the Desk timeline.
3. The employee still reads their own slip and still sees their own payslip in ESS, unchanged.
4. Employee Advance comments behave exactly as before. Other doctypes' comments are untouched.
5. The held-day note is written once per save as it is today and is not shown to the employee.
6. A refusal looks the same as "not found" and names no person or amount.
7. Decide SN2, SN4 and SN5 before the spec is final.

---

## 11. Subtract pass

Removed from my own draft: a per-persona "notification when a note is added" idea, a notes-search page,
and a long competitor table of screenshots (no evidence to fill it). Kept the optional HR hint only
because it costs about one line in an existing file; flagged for the user to drop.

**Personas:** CXO — no change. HR Manager — keeps notes, optional hint. Employee — no change, notes never returned.
