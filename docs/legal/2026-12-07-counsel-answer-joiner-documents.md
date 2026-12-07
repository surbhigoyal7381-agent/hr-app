# Counsel's answer — joiner documents on the employee record

**Date received:** 7 December 2026
**Question put:** `docs/legal/2026-12-07-joiner-documents-on-the-employee-record.md`
**Ticket:** ALV-585
**Blockers it was asked to clear:** 082-PRIV-1 (who may see it), 082-PRIV-2 (how long we keep it)

---

## 1. What counsel decided

| # | Question | Answer |
|---|---|---|
| 1 | May we keep the identity document after hire? | **Yes.** Purpose shifts from recruitment to employment and statutory compliance (DPDP s.7(i)). |
| 2 | For how long, counting from what? | **5 years after exit** (statutory registers, Income Tax KYC, EPF/ESIC, Shops & Establishments). Counsel notes 5 to 8 years typically. |
| 3 | Does the 45-day clock still apply? | **Only to the joining-form copy.** That copy still purges at 45 days. The employee-record copy runs on the 5-year clock. |
| 4 | May an employee ask for erasure? | **Not while the statutory purpose stands** (DPDP s.12). Only an unnecessary extra document may be erased on request. |
| 5 | Who may see it? | HR / Onboarding: full. Payroll / Compliance / Finance: **only the specific statutory IDs they file with** (PAN, UAN). The employee: read-only on their own. **Line managers, store managers, supervisors and peers: zero access.** |
| 6 | Other controls | **Bulk download and export blocked.** **Every HR and Payroll view logged in an audit trail.** Aadhaar **stored and displayed masked** (last 4 digits) unless unmasked is strictly required for EPFO/UAN. |
| 7 | The five live joiners at DTC | **Copy their documents onto the Employee record now, before the 45-day timer deletes them.** |

Counsel did not answer "move or copy" as a question. The answer implies **copy**: the
joining-form copy is left to purge on its own clock.

---

## 2. 082-PRIV-2 — CLEARED

We have a number and an event: **5 years from exit**. This is buildable as a new
retention setting alongside the three joiner clocks in `joiner_housekeeping.py`.

One conflict to record, not to resolve here: counsel's 24 November answer set
**5 years from the end of the wage month** for the register notice, and the
21 November note said "at least 5, 6 to 8 for tax and PF". Today's answer says
"5 to 8 years after the last entry/exit". The three are compatible if we build
**one setting, defaulting to 5 years from exit**, and let a tenant raise it.

---

## 3. 082-PRIV-1 — NOT CLEARED. Counsel's standard is stricter than the platform

Counsel's rule is **zero access for line managers**. The platform cannot deliver that
through the obvious design.

**Proven, read in the code on 7 December 2026:**

| Fact | Where |
|---|---|
| A private file's permission check ends at the parent record's read permission. There is no hook to narrow it. | `employee_documents_read.py:25-38` |
| `Employee Document` is a child table with no permission rows and no field levels. | its DocType JSON |
| DTC's store managers hold read on `Employee`. | `dtc-user-permission-pattern` |
| There is **no Aadhaar image masker** anywhere in the product. The only Aadhaar control is a sentence asking the joiner to download UIDAI's own masked copy. | `www/joining.html:226`; masker dropped on the product owner's word, 2 November 2026 |
| Employee-document views **are** logged, one row per viewer per document per day, never a person's own. | `employee_documents_read.py:213` `log_document_view` |
| That logging covers the portal endpoint only. A Desk user or a direct file URL leaves no row. | same file; `hooks.py:688` |

**So the naive build — copy the files into the `Employee Document` child table — hands
every DTC store manager an Aadhaar image. That is the exact thing counsel forbids.**

**What this means for the build.** The document cannot be an ordinary attachment on a
record managers can read. The options, cheapest first:

1. **Serve it only through the logged portal endpoint**, and keep the `File` row attached
   to a parent that managers cannot read. The endpoint already has a role check and
   already writes an access-log row.
2. Narrow DTC's own `Employee` read permission. Breaks the phone-directory use it was
   granted for. Not ours to decide alone.
3. Build an image masker. Dropped once already; large; does not solve PAN or passport.

Option 1 is the only one that meets counsel's standard without taking something away
from the customer. It needs its own impact analysis.

**Still unmeasured, and ours to measure:** how many logins actually hold read on
`Employee` at DTC. Nobody has counted.

**Not met and cannot be met for documents already uploaded:** masked Aadhaar. An image
already sent unmasked stays unmasked. The honest options are to leave Aadhaar behind
when copying, or to accept the unmasked image under counsel's EPFO/UAN exception and
say so in the privacy notice.

---

## 4. The urgent action — and why copying is not it

Counsel says copy the five DTC joiners' documents before the timer fires. We cannot do
that safely yet, because §3 is unsolved: copying them today puts them where store
managers can read them.

**There is a safer step that costs nothing and buys time.** The document purge skips any
submission with `legal_hold` ticked:

```
_todo() sets filters["legal_hold"] = 0        # joiner_housekeeping.py:90
days = _days("alvoraa_joiner_document_days", 45)   # line 215
```

A hired row counts from `closed_on`, because `"Made an employee"` is in `TERMINAL`.
So ticking **legal hold** on those rows stops the 45-day clock, keeps the documents
exactly where they are, and changes nothing else. It is reversible.

**Recommended order:**

1. Tick legal hold on the affected DTC submissions. Stops the loss. *(Needs the product
   owner's word — it is a change to a live customer's records.)*
2. Count who holds read on `Employee` at DTC.
3. Impact analysis for option 1 above, then build: the copy, the 5-year clock, the
   role split, the export block, and the Desk-route logging gap.
4. Then copy the five, with the controls in place.

---

## 5. Corrections this answer forces

- **ALV-585's description says the document clock is "still at 30" days. It is 45**
  (`joiner_housekeeping.py:215`). Not yet fixed in the ticket.
- The test plan's §6.1 says documents stay on the invite "by design". That is still
  true of the shipped code, but the design decision is now overturned. The cases stay
  valid for this release.

---

## 6. The product owner's decisions, 7 December 2026

Taken after reading counsel's answer.

| # | Decision |
|---|---|
| D1 | **Legal hold set** on the three DTC invites holding documents (`0btdcdu5dc`, `k6jgna8d5q`, `3cqilp198f`), so nothing can be deleted while the move is built. **Done and verified.** |
| D2 | **Managers get no personal information by default.** They ask HR if they need something. |
| D3 | **What a manager sees is the HR Manager's deliberate choice**, made in organisation settings, with a warning before anything sensitive is ticked. Not a hard block in code. |
| D4 | **The choice covers both the document images and the employee data** — the Aadhaar and PAN images, and the number fields, bank details, date of birth and salary. |
| D5 | The reasoning: **we are the processor, the customer is the controller.** If the HR Manager is told clearly and still chooses to share, the decision and its consequences are the customer's. |

### What D3 and D4 require

**A control is being removed, not added.** Today `people_fields.POSITIONS_PROFILE_FIELDS`
plus `NEVER` / `is_denied()` make the sensitive fields unreachable by any tick, checked
twice — once at the setter and once at the reader. D4 replaces that with a warning.

**The warning is not the control. The record is.** D5 only holds if we can prove the HR
Manager was told and chose anyway. So the build is:

1. the warning sentence before the tick is saved;
2. **a stored row — who ticked it, when, and exactly which fields** — on the table that
   already holds "who looked at a face" and "who looked at a document", or its own;
3. the manager-side read, logged the same way the employee-document read already is.

Without item 2 we have only our own account of what the customer chose.

### Conflict to record, not to re-open

Counsel's answer of **7 December 2026 says in writing that line managers, store
managers, supervisors and peers must have zero access** to employee identity documents.
D3 and D4 ship a setting that lets an HR Manager grant exactly that access.

The product owner's position is that this is the controller's decision to make. That is
a coherent reading for a tenant like DTC, which is the employer and the controller. It is
recorded here because the advice was given to us, it is dated, and it is on file.

### One engineering consequence worth knowing before the build

**From an earlier session's note, not re-checked today:** DTC has **18 hand-made
permission-level rows of its own** locking its pay fields. Those are the customer's, not
ours, and must never be tidied away. If they are still in place, then opening the
allow-list will **not** expose pay at DTC — the field will be ticked and still hidden.

That produces a confusing outcome for HR: a tick that appears to do nothing. The build
should either show that state honestly, or refuse the tick with the reason.

### Next step

This is not a patch. It needs its own slice: impact analysis across the Positions
profile, the employee-document reader, the settings setter, the allow-list in `hrms`,
and the audit tables — then the product owner's approval of the strategy before any code.

---

## 7. Two decisions amended, 7 December 2026 (after the UX scan)

The scan found that D3 as worded could not be built, and that D4 did not say which
audience it opened. Both were put back to the product owner, who decided:

| # | Amended decision |
|---|---|
| **D3'** | **The System Manager chooses, as the screen is built today.** The settings card refuses an HR Manager on purpose (`people_settings.py` `_require_system_manager`; `hrms/alvoraa_org_structure/settings.py:473`) and that refusal stays. D3's original wording named the HR Manager; it is superseded by this. |
| **D4'** | **Both doors.** The choice governs the direct-manager card (`MANAGER_SEES_FIELDS`) **and** the Positions / org-chart reader. One setting, both screens. |

### What D3' means in practice

At DTC the System Manager may well be an IT person rather than an HR one. So:

- the warning must be written for a reader who is **not** an HR specialist and may not
  know what is sensitive about a given field;
- **an HR Manager who wants a field shown must ask the System Manager.** That request
  path does not exist on screen today and the brief should say whether it needs to.

### Correction to §6's "one engineering consequence"

§6 said DTC's 18 hand-made permission locks would make a tick appear to do nothing.
**That is probably backwards.** Both readers (`positions_profile.py`,
`leaver_report.py:88`) use `frappe.db.get_value`, which is believed not to apply field
permission levels. If so, a tick would **expose** the field despite DTC's own locks,
while DTC believed the lock still held.

**Inferred, not proven.** The engineer must prove it on a copy before anything ships.
It is the more dangerous of the two outcomes and the design must assume it until proven
otherwise.
