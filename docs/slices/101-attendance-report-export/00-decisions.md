# Slice 100 — Surbhi's decisions

## Brief gate, 8 Dec 2026

| # | Question | Her decision |
|---|---|---|
| 1 | Scope — all three asks now, or export first? | **Export first.** Slice 100 = the export + the AR1 stuck-filter fix. The **held-days filter and the branch group-by move to slice 101.** |
| 2 | CSV or `.xlsx`? | **CSV**, with the UTF-8 BOM so Hindi and Punjabi names stay readable. No `.xlsx` in this slice. The "how this file was made" sheet is therefore out; replaced by a filename carrying the period and filters, an on-screen note, and a log line. |
| 3 | Who gets the download button? | **HR Manager and System Manager, by role** — her words taken literally — **plus** the server's existing scope check. Not the permission-based route the UX agent preferred. |

### What decision 3 means, and the risk she accepted
DTC has its own custom roles (HR User, Payroll team, HR Data Officer). A role
list means any of those not holding HR Manager or System Manager is locked out,
even if they already see the whole company today. Nobody has checked which of
DTC's roles do this work. **The security and privacy engineer must still review
this widening** — it is Tier 1, because a file of attendance leaves our controls.

### Still open, carried to the next gates
- **D7 / compliance, owner `hrms-security-privacy-engineer`:** what a file of
  attendance in a Downloads folder means under DPDP; whether the button should
  show on a phone, given shared handsets; whether the audit trail needs a
  durable row rather than `security_logger`, which rotates at ~2 MB; and whether
  employees need a notice line.
- **The date cap** (DevOps suggests 92 days) and **the rate-limit number**. Both
  wait for the DevOps timing run (OPS-8).
- **Does DTC HR do this by hand today, and how often?** The only real demand
  evidence. Unanswered.
- **The "two doors" question:** DTC's Payroll team can already export Attendance
  from Desk (memory note, 7 Dec 2026). Confirm the portal export serves a
  different person doing a different job.

### AR1 — not confirmed yet
Once HR picks a Branch or Department, that filter box disappears from the bar
and cannot be cleared. **Code-read only; not seen in a browser.** It is in this
slice's scope. If a browser run shows it is real it deserves its own YouTrack
ticket, because it exists today with or without the export. If it is not real,
drop it from the slice.

## Design gate, 8 Dec 2026

| # | Question | Her decision |
|---|---|---|
| D-A | Should the download button appear on a phone? | **Yes — show it on phones too**, full width, the same as on a laptop. The designer's Option B (no button, one sentence) is rejected. |

### What this means
- The honesty line now shows on a phone as well, because it is tied to the
  button being there.
- **Attendance files can be saved onto shared frontline handsets.** She chose
  this knowingly. The security and privacy engineer should still cover it under
  D7, but as a risk to describe, not a decision to reopen.
- Prototype v1 was updated the same day so it shows the agreed design: the
  phone view opens with the button, and the "On a phone" switch marks Option A
  as AGREED. Verified by rendering it, not by reading the code.

### Why she raised it
She reported the button as "not appearing" on the phone design. It was working
as drawn — Option B's replacement sentence is quiet grey text and easy to miss.
**That is the lesson: a deliberate absence that looks like a fault is a design
failure even when the behaviour is correct.**

## Still open at the design gate

- **D-D:** `Late in` and `Left early` are on the screen row today but are not
  among the file's 13 columns. If the promise is "the file is the screen", they
  belong in it. Not yet decided.
- **D-B / D-C:** the download day cap and the too-many-downloads number. Both
  wait for the DevOps timing run (OPS-8).
- **D-E:** whether to show "Downloading is for HR Manager and System Manager…"
  to someone who sees the whole company but lacks the role.
- **D-F:** whether group headings keep saying "13 days on this page".
- **D7 / compliance:** owner `hrms-security-privacy-engineer`.
- **Hindi strings** are machine-drafted and need a native reader.

| D-D | Should `Late in` and `Left early` be in the file? | **Yes, both.** The file now has **15 columns**, with `Late in` and `Left early` sitting between `Punches` and `Needs a look`. |

### One thing to carry into the spec
The two flags are **not computed the same way**, and the file will show them
side by side as if they were:

- **`late`** comes from `late_on(...)` in `attendance_correction.py` — the same
  grace rule the pay engine uses (employee category → shift → company rule set
  → default).
- **`early`** is `bool(r.early_exit)` — Frappe's own flag, with no grace rule of
  ours behind it.

Both are written as Yes / No, and **left empty where there was no punch at all**,
because neither can be known then. The business analyst should decide whether
the difference needs saying anywhere the reader will see it.

## Requirements gate, 8 Dec 2026

| # | Question | Her decision |
|---|---|---|
| Q1 | Given HR User already sees this whole screen, who gets the download button? | **HR Manager, System Manager and HR User.** This REPLACES the brief-gate decision of "HR Manager and System Manager" — made before it was known that HR User already opens this screen with full HR scope. |

### Why it changed
Proven in `origin/dev`, not inferred: `HR User` holds `submit` on Attendance
Request, so `_may_review()` is true for them, and `permitted_companies` treats
HR User as a first-class HR scope holder (`HR_ROLES = {"HR Manager", "HR User"}`).
The ALV-259 test fixture builds its *store HR person* as `roles=("HR User",)`.

So the original list would have taken the button from the exact person the brief
and the design both promise it to, and sent them to an HR Manager — who would
pull a **wider** file, in less accountable hands.

### Still to check on DTC before release — nobody has been able to
Neither agent can reach DTC data.
1. How many accounts hold `HR User` without `HR Manager`.
2. Whether any DTC custom role has since been granted `submit` on Attendance
   Request. On 31 Oct 2026 Surbhi recorded that "none have such permission on
   dtc, grace or aahr" — if that still holds, Payroll team and HR Data Officer
   cannot open this screen at all and lose nothing.

### D7, the audit trail — answered by the security engineer
**Not** a `security_logger` line. That rotates at ~100 KB × 20 ≈ 2.1 MB of total
history, and `security.log` on a bench was already 80,889 bytes — four-fifths of
one rotation. It cannot answer a question six months later, and does not meet
CERT-In's 180-day duty.

Instead: reuse **`Alvoraa Photo Access Log`** with a new `source` option
`"Attendance export"`, **written first — if the row cannot be written the export
refuses and no file is produced.** Same shape Surbhi approved on 19 Nov 2026 for
joiner exports.

### ⚠ COMPLIANCE still open — does not block the build
Employee notice, retention of the audit row, and what the customer is told about
a file outside our controls. The recommendation is **no employee notice screen in
this slice** (there is no notice registry to hang it on), and instead one
paragraph written for the customer's own notice. Counsel decides.

**Caution for anyone quoting this:** the security baseline's DPDP and CERT-In
sections were last verified 24 Aug 2026 — stale by our own 90-day rule. DPDP
ss.3-17 commence about 13 May 2027, so this must not be described to a customer
as an already-enforceable DPDP requirement.

## Spec gate, 8 Dec 2026

| # | Question | Her decision |
|---|---|---|
| Q-3 | The spec departs from the agreed prototype in six places. Accept? | **Accept all six**, and update the prototype to match. |
| Q-5 | May a central HR login download the whole site while being unable to open any one person's month? | **No — block the download for them.** Nobody downloads more than they can open person by person. |
| Q-6 | Which identifier does the file's `Employee ID` column carry? | **Both, as two columns.** The file becomes **16 columns**: the record ID (e.g. `PPJ-0010`) and the payroll employee number. |

### Q-5: what it actually costs — MEASURED, not assumed
"Central HR" means a login whose `permitted_companies()` is **empty**, i.e. no
company User Permission restricting them. Checked on `hrlocal-bench`, site
`ppj.localhost`, 8 Dec 2026:

- **15** enabled accounts hold HR Manager, HR User or System Manager.
- **13 of them are unaffected** — they are restricted to a company and
  `permitted_employees()` returns a real list (404 for PPJ HR).
- **2 would lose the button:** `hr@ppj.dev.alvoraa.co` and
  `neha.kapoor@ppjewellers.demo`.

So the decision does **not** gut the feature on this tenant. But note the shape
of the risk: **on a tenant where nobody ever set company User Permissions,
every HR account is "central" and every one of them would be blocked.** Whether
DTC is such a tenant is **not checked** — add it to the release gates beside
G-R1 and G-R2.

### A consequence that reverses Q-1
The analyst recommended dropping the "Downloading is for HR Manager and System
Manager…" sentence (D-E), because after HR User was added it served nobody.
**Q-5 gives it a job again:** a central HR login now sees the whole team screen
and gets no button. Without a sentence, that is the ALV-619 mistake repeated —
a deliberate absence that reads as a fault.

**Recommendation: keep the sentence, reworded** for the real reason — something
close to "Downloading is not available for a login that is not limited to a
company. Ask your administrator." Needs her yes, and the designer's words.

| Q-15 | A store HR person who has LEFT but still has a live login, and has no Company permission, is now refused the download. Intended? | **Yes, intended.** The leaver fence working as it should. |

### Why this one needed asking
That person is the exact caller the existing ALV-259 scope test uses. The
analyst split AC-6 in two so the leaver fence stays proved rather than becoming
a side effect of the Q-5 refusal — two different reasons to refuse must not
collapse into one test that would still pass if either were removed.

---

# Slice 100 — `/slice-start` COMPLETE, 8 Dec 2026

8 stories · 29 points · 86 acceptance criteria · 12 SEC · 6 PRIV · 17 OPS ·
29 persona scenarios. **Definition of Ready passes.**

Prototype v1 (agreed, matches the spec):
https://claude.ai/artifact/LyyXtASW6o41hzVRSL871p

**Blocked on DTC data before RELEASE, not before build** — G-R1, G-R2, G-R9:
1. How many accounts hold `HR User` without `HR Manager`.
2. Whether any DTC custom role has gained `submit` on Attendance Request.
3. **Whether DTC ever set company User Permissions at all.** If not, every HR
   account there is "central" and every one is blocked by Q-5. The spec carries
   the exact query.

**Still with counsel:** employee notice. Recommendation is none in this slice.

Next step is `/slice-build 101-attendance-report-export`, and it is
Surbhi's decision. Nothing is built and nothing is committed.

## Strategy gate (`/slice-build` step 2), 8 Dec 2026

| # | Question | Her decision |
|---|---|---|
| — | Approve the approach and build? | **Approved — build locally only.** Not a deploy approval. |
| D-2 | "Left early" is less reliable than we told her. What should the file do? | **Keep the column, and say plainly what it means.** |
| D-3 | Should a "too many downloads" refusal write an audit row? | **No.** The limiter refuses before the function body runs; a row per refusal would recreate the flood it exists to stop (~7,200 rows an hour from one source, kept for ever). Those refusals still appear in the server logs. **AC-20 and AC-29 must be amended** so no test looks for a `refused: too many` row. |

### D-2: the correction, and the new wording
**What was said before, and was wrong:** the honesty line read *""Left early" does
not [allow grace] — it marks anyone who left before the shift ended."*

**What is true,** read in hrms `ShiftType.get_attendance`: `early_exit` is set only
when the shift ticks `enable_early_exit_marking`, and it then uses that shift's own
`early_exit_grace_period`. So the old sentence was wrong twice, and worse, on a shift
without the tick the column reads "No" even for someone who left two hours early.

**The agreed wording, now in prototype v1:**
> "Late in" and "Left early" each allow grace minutes, set separately. "Left early"
> is only marked on shifts set up to track it — where it is not, the column reads
> "No" for everyone.

**Still not checked:** whether DTC's shifts tick `enable_early_exit_marking`. Add to
the release gates — if none do, the column is honest but empty for them.

### Decisions I took, not needing her (mechanical, recorded for the record)
- **D-1, the slice number clash.** `docs/slices/100-employee-documents-and-visibility`
  already exists on dev with ten `test_slice_100_*.py` files. **Keep this folder name**,
  but name tests `test_attendance_export*` and commits "Attendance export: …" so
  nothing collides.
- **D-4, adopted.** `company` and `employee_number` go into the `team_days` reply
  **only for callers who may export.** Sending them to everyone would have handed
  every line manager their reports' payroll numbers. This is a privacy fix, not a
  preference.
- **D-5, adopted.** Use Frappe's own `frappe.utils.csvutils.escape_formula_injection`
  rather than `_csv_cell`, which lives in `performance_api.py` and drags in an
  `alvoraa_goals` import.
- **D-6.** The prototype she approved is the one at this file's latest republish,
  including Record ID, Employee number, the central-login sentence and the corrected
  "Left early" wording.
