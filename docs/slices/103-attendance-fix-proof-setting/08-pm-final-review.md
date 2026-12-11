---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635
artifact: 08-pm-final-review (PM final review)
author: hrms-product-manager
date: 2026-12-10
branch: slice/103-proof-setting, HEAD 29cff9184
---

# PM final review, slice 103

**Verdict: ready with listed gaps.** I recommend; Surbhi decides.

**How I checked.** I read the brief, spec (ACs and the decision sections), implementation notes, test report, architect review, security review, DevOps inputs, the UX design headings, and screenshots 3 and 4. I did not run code. I did not read the prototype HTML line by line. Labels: **proven** (read in a document or seen in a screenshot), **inferred** (my reasoning), **not checked**. Where I say "proven", the source is the slice's own documents, not my own run.

**Bad news first.**
1. **Default ON from release day, on every tenant including DTC, with the file clean-up OFF.** Surbhi chose ON. The retention question (OQ-1, six months or five years) is still open. It blocks `main`, not `dev`. Proven (spec D-3, 06, 07 OPS-1/OPS-34).
2. **Two security gaps sit directly under the files this slice makes mandatory.** HR of one company can read another company's proof in Desk (ALV-636). An employee can delete their own proof after approval (ALV-641). Both are logged, both open. Proven (06 M1, M2). Neither was introduced here; both get worse because proof is now compulsory.
3. **The architect review (05) is of an earlier build.** Its two Majors (tick styling, older tests) were fixed afterwards (03, "Review round"). No second review of the fixes is recorded. Proven. Screenshot 4 shows a styled, aligned tick column, so M1 looks fixed.
4. **The real-world path was only half walked.** Not driven in a browser: manager as approver, 360 px phone, Desk Company form line, a real file attached on the day-fix form, the real 20-row press. Proven (03 known gaps, 04).

---

## 1 · Persona needs

| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| Employee | Told in plain words, before sending, what proof is wanted and who sees it | **Met** | Notice above the buttons on both forms, "Do not attach medical papers here" (06 PRIV-1; screenshots 1, 2). Held-day panel walked by hand only, no DOM test. |
| Employee | Held-day panel has a file control (it had none) | **Met** | 04 round 1 journey 2; 06 SEC-4. |
| Employee | A way out if no camera or phone | **Met, by design** | Ask the manager to raise it; the refusal sentence says so (04 journey 1). Not tested as a lived path (see scenarios). |
| Employee | Declining, withdrawing, old requests not frozen | **Met** | Stamp is 0 on old rows; decline never needs proof (06 SEC-3, tests AC-29/30/31). |
| Employee | Does not see which HR person verified | **Partly met** | Portal hides it (AC-66). A REST read of their own request would show it (06 m1, inferred). Left for Surbhi. |
| Manager-approver | Open the proof, mark verified, "Verified, next" / "Skip" | **Met** | Screenshot 3 and 04 round 2 journey 3 (real browser, HR login). |
| Manager-approver | Tick verified rows, approve up to 20, see a clear result | **Met** | Screenshots 4, 5; "Approved 8." in a green box (03). |
| Manager-approver | Same rules as one-at-a-time (raiser, 2-day wait, scope, held-day HR only) | **Met in code**, partly proven in bulk | Shared `decide_gates`; the bulk cases were added later (03 "SEC-8 bulk tests added"). Manager-as-approver on screen: **not checked**. |
| HR Manager | Two switches per company, default ON, only HR of that company changes them | **Met** | 06 SEC-1; AC-2 and AC-9 tests. The Company form amber line (AC-3) has never been rendered by anyone: **not checked**. |
| HR Manager | Holds the safety brake (untick both) without freezing the waiting queue | **Met** | AC-31, AC-71 (06 SEC-3). |
| HR Manager | Volume: at least 100 requests a day, 1 or 2 approvers | **Partly met** | Viewer walk plus 20-per-press is the right shape. But "Tick all verified" ticks only the 10 rows shown, not up to 20 (03; AC-54 said 20). So 100 a day means paging "See all N" and many presses. Inferred. |
| CXO | No change was promised | **Met** (nothing to build) | Brief §1. But the brief's own success measures and kill criteria (share raised by managers; verified without a view) have **no report or count built**. Not checked in code; I found none in the file list I read. |

## 2 · Spec followed

Differences between what was specced or drawn and what was built:

| # | Difference | Kind | Approved by Surbhi? |
|---|---|---|---|
| D1 | Button says "Replace", prototype said "Choose another" | built differently | **No.** Flagged in 03, 04, 05 m6. Waiting for her yes. |
| D2 | AC-14 said Send is unavailable until upload ends; build keeps Send live and says "Wait for the picture to finish sending" | built differently | **No.** Reviewer calls it the better reading of two clashing ACs. Needs her yes. |
| D3 | "Tick all verified" ticks only the rows on screen (10), AC-54 said stops at 20 | built differently | **No**, but it fixed a real bug (it ticked 35 rows, 25 unseen). Recommend she accepts. |
| D4 | "Verified, next" and "Skip" in the viewer | built, not in v1 prototype | **Yes** (spec "Volume and review flow", 9 Dec). |
| D5 | Replacement request (disputed time) exempt from proof | built, not in the spec | **Yes** (06 coordinator note, 9 Dec). |
| D6 | Up to 4 to 5 queries per approvals page, analysis said 3 | built differently | Not asked. Constant per page, harmless. |
| D7 | Prototype was updated by Surbhi's "go with this design" on 9 Dec; tick and result styling were missing at review, then added | fixed | Fixed, screenshot 4. Prototype parity is now good on what I could see. Viewer vs prototype: **not checked** (04 says the prototype has no viewer markup). |
| D8 | ACs with no proof: AC-3, 5, 7, 21, 37, 61, 63 (full), 65 (keyboard, 360 px), 70, 72, 73, 75, 76 | specced, not shown | Not approved to skip; they are release or human-checklist items. |
| D9 | Open, by decision: REST view of the verifier, Desk door (ALV-636), ALV-641 | left on purpose | Listed for her, not yet answered. |

Nothing was built that was not specced, apart from D4 and D5 (both approved).

## 3 · Scenarios not covered

None of these has a test, a spec line or a review that settles it. Size: H high, M medium, L low.

### Cross-functional impact
| Scenario | Likely effect | Size | Label | Recommendation |
|---|---|---|---|---|
| **Month-end payroll.** 100 a day, 1 or 2 approvers, a held day waits for proof or for an approver, and the slip is drawn on the 1st. Held is not a pay cut, but a late release hits the next slip, or `slip_final` warns HR. | Workers paid late for days they worked; HR blamed | H | inferred | **Ticket**: a "proof waiting more than N days" count for HR in the last week of the month. Without it, no one sees the backlog. Until then, tell DTC's HR the cut-off day in plain words. |
| **Approver on leave or leaves the company.** Held-day approval is HR only; 1 or 2 approvers. Nobody else can approve or verify. | Held pay stuck for the whole absence | H | inferred (06 and brief: held day HR only) | **Ticket**: name a backup HR approver per company before switch-on. No new code needed if a second HR role holder exists. Add to the switch-on checklist. |
| **Declined then raised again.** Counts twice on the monthly limit (Surbhi: "count it twice"). Each raise needs a new proof file. | A worker whose first photo was blurry hits the limit, then is refused | M | proven (spec decision) | **Accept** for now; watch it. If the monthly limit is small for held-day-heavy staff, raise a ticket. Held-day fixes do not count (brief §10), so the risk is the ordinary fix only. |
| **Org change mid-wait.** Manager changes, employee transfers company. Stamp is from the old company; approval follows the new manager. | Sometimes a proof rule from the wrong company | L | proven (brief "Other cases") | **Accept** |
| **Export and reports.** No proof-required or verified column; HR cannot answer an auditor "how many fixes were approved with proof?" without Desk. | Audit asks, HR cannot answer fast | M | inferred (brief §10: out) | **Ticket**, only if HR or counsel asks. AC-68 says one query can reconstruct it. |
| **Release day on a live tenant.** Every company is ON at once; DTC workers meet a new form on the first morning with no warning. | Spike of "I cannot send" calls and manager-raised fixes | H | proven (OPS-34) | **Fix now (a plan, not code)**: before release, Surbhi decides whether DTC's boxes are set to 0 until HR has told staff. Tell DTC HR and managers first. |
| **Desk and import.** Door closed in code by the stamp and the approval refusal. | None | - | proven (06 SEC-3) | - |

### Persona usage bias
| Scenario | Likely effect | Size | Label | Recommendation |
|---|---|---|---|---|
| **Approver marks "verified" without really looking.** The server only requires that the file was opened once. "Verified, next" can be pressed in under a second per file. The log shows an open, not a look. | Verified becomes a rubber stamp; the 20-press becomes a rubber stamp | H | proven for the mechanism (06 SEC-5: one view row after file creation), inferred for behaviour | **Accept, with a measure**: after 4 weeks, someone compares verified-on time against the view time for a sample (the audit fields exist: AC-68). Do **not** add a timer or a keystroke monitor; that is surveillance of the approver and is not needed. This is already kill criterion 2 in the brief; **nobody owns the check**. Assign it. |
| **Employee uploads a blank, wrong or unrelated photo.** The server cannot tell. | Proof means "a file exists" | H | proven (accepted by Surbhi 9 Dec) | **Accept.** No AI, no image check. The human check is the approver; see the line above. |
| **Photo of a register that holds other workers' names and times.** | Others' data collected without notice | M | proven (06, compliance item 3, flagged only) | **Ticket** for counsel (OQ-2). Wording was kept as agreed. |
| **Phone camera, frontline staff.** Cheap phone, large photo, weak signal, 1 MB image cap, 60 uploads per hour. The 4 MB photo over a slow link (AC-75) was never run. | Upload fails; worker is blocked; manager is asked to raise it | H | proven that AC-75 was not run (04); inferred for effect | **Fix now (a test, not code)**: run AC-75 on a throttled link and on a real low-end phone before switch-on. If the phone does not shrink the photo before upload, that is a ticket. |
| **Manager-raise loophole.** Workers learn to ask the manager to raise it. Managers get the burden of 500 staff. | Proof rule quietly bypassed; manager workload | M | proven the loophole exists (brief §10, accepted) | **Accept**, but the measure (share raised by managers, before and after) has no report. **Ticket** a simple count. |
| **Hindi-first worker.** The refusal sentence and the notice are in English. | Misunderstands what to attach, or that "ask your manager" is the way out | M | proven (all 585 users are en; ALV-462 undecided) | **Ticket** (existing ALV-462). Not a blocker if staff are told in person. |
| **Approver with 100 a day, page shows 10.** "Tick all verified" only ticks what is on screen. | Many presses; fatigue; temptation to skip the walk | M | proven (03) | **Accept for first release.** Re-check after a week of real use; raising the page size is a small change if needed. |
| **Approver opens it on a phone.** Viewer and tick targets not seen at 360 px. | Mis-taps on approve | M | not checked | **Fix now (a check)**: run the 360 px pass (AC-65). Bulk approve moves pay, so a mis-tap matters. |
| **Manager as approver (ordinary fix, first 2 working days).** Not driven in a browser. | Unknown | M | not checked | **Fix now (a check)**: one walk as a line manager. |

### Persona psychology
| Scenario | Likely effect | Size | Label | Recommendation |
|---|---|---|---|---|
| **"My word is not enough."** A worker told to prove a missed punch. | Feels distrusted; may stop reporting problems | M | inferred | **Accept.** Wording is "your company needs", not "prove it". Tell staff in person that it is the company's rule. |
| **Pay held while waiting on a photo.** | Worker fears loss of pay; blames HR | H | inferred | **Accept** with the plain line "held, not cut" in the staff briefing. Check the notice on the form says so; I did not see that line in the screenshots (not checked). |
| **HR fears blame for a wrong approval.** "Verified by <name>" is stamped on the row, and the next person sees it. | Either HR over-checks and clears slowly, or HR rubber-stamps to protect themselves | M | inferred | **Accept.** Say in the HR note that "verified" means "I opened the file", not "I guarantee it is true". |
| **Manager sees a medical paper despite the warning.** | Health data with a line manager | M | proven (warning exists; nothing stops it) | **Accept.** The employer chose it; the warning is shown before the button. |
| **Approver's screen shows the file; others may read over the shoulder.** The viewer says so ("Anyone who can see your screen can read it"). | Low | L | proven (screenshot 3) | **Accept.** |
| **The employee who loses a file after approval** (M2). | Evidence behind a pay decision can vanish | M | proven (06 M2) | **Ticket exists (ALV-641).** Fix before `main`. |

## 4 · Thriving-workplace lens

- **Engagement:** no effect. **Collaboration:** the approver sees the evidence at the moment of deciding. **Inclusiveness:** the risk is the phone-only worker; the manager-raise route is the way out but it was never walked. **Transparency:** more visible to managers, bounded by the notice; the employee is not shown who verified.

## 5 · Verdict

**Ready with listed gaps.** The personas' main needs are met and the spec was followed, with three unapproved small differences (D1, D2, D3) and two approved additions.

**What I recommend before Surbhi pushes to `dev`** (all cheap, none a code redesign):
1. Say yes or no to D1, D2, D3 in one line each.
2. Walk the manager-as-approver path and the 360 px phone once (AC-65, AC-37).
3. Decide DTC's switch position for release day (on, or off until staff are told).

**Before `main`:** OQ-1 retention, ALV-636, ALV-641, AC-75 (slow-link upload), the backup-approver question, and an owner for the "verified without looking" sample check.

## Subtract pass
I deleted a draft finding about a "verified" timer (surveillance of the approver, and not needed) and a finding about the viewer's privacy line (already shown). I added nothing to the build.

## Open questions
| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | D1, D2, D3: accept? | Surbhi | Tidy sign-off; none blocks dev |
| 2 | DTC switches on or off at release; who tells the staff? | Surbhi | Release day, `main` |
| 3 | Retention answer and ALV-636 / ALV-641 before `main`? | Surbhi, counsel | `main` |
| 4 | Who is DTC's backup HR approver, and who checks the verified sample at week 4? | Surbhi with DTC HR | Switch-on at DTC |

## Assumptions
- `[ASSUMPTION]` The slice documents describe the code correctly. I did not read the code.
- `[ASSUMPTION]` DTC's real approver count and daily volume are as Surbhi said (1 or 2 approvers, 100+ a day). Not measured.
- `[ASSUMPTION]` The notice says "held, not cut" nowhere; I did not see it in the screenshots I opened (1 and 2 not opened by me).

## Kill criteria (carried from the brief)
- Stop if, in the first month, the share of fixes raised by managers for staff jumps.
- Stop Part B if the sample shows verified marks with no matching view, or marks made within seconds of each other across many rows.
