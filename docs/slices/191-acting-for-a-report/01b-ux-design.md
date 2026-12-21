# 191 Acting for a report: UX design (v1)

**Date:** 20 Dec 2026. **Mode:** design. **Risk tier:** 1. **Status:** for Surbhi's gate.
**Prototype (Sample people only):** `/Users/mac/hrlocal-data/prototypes/191-acting-for-a-report/prototype-v1.html`. **Not published**: I have no Artifact tool in this run, so the calling session must publish it.
**What I read (worktree `.claude/worktrees/191-acting-for-a-report`, as checked out):** `01-product-brief.md` with Surbhi's 20 Dec decisions, `01a`, `07` §1, `portal.js` (`acForm` line 8055, `acHeldForm` line 8039, `pfx` fix panel around 7090-7200), `panels.css` (`.ac-form`, `.ac-help`, `.pfx-*`), `frame.css` phone rules (line 333 onward), `attendance_correction.py` (`REASONS` line 97, `raise_for_report` line 2867). **Not looked at:** the running portal (no bench opened; code only), and the screen where HR decides a request.
**Persona served:** line manager (acts). HR Manager: reads two facts instead of a buried sentence. Employee with no login: told in person, now on record. Employee with a login: nothing changes. CXO: nothing changes.

## Facts about today (proven by reading the code, not the running page)
1. A manager meets **two** forms from Whole team, not one. A missing-scan day opens the `pfx` panel (button "Send to HR for {first name}", `acHeldForm`). Any other day opens `acForm` (nine reasons in a drop-down, required "Reason" box, button "Ask HR to fix this day").
2. `acForm` already says: "HR decides this. Your name goes on the request, so they know you are standing behind it." The new line **replaces** it, in the same place.
3. Both forms must carry the new line and the box. If only `acForm` does, a no-login report's held day skips the tick. **P1 if missed.**
4. Today's buttons sit on the left (`.ac-acts`). Her rule is right-aligned. The prototype draws them **right-aligned**: a difference from today's code. It is her own rule, but parity needs her yes.
5. The form must be told by the server whether this report has a login. The browser cannot work it out.

## Screens (what the prototype draws)
Phone drawn at 390 px wide, with the real phone rules: fields 16 px and 44 px tall, buttons 44 px, tick box 24 px with a 44 px row. Laptop drawn with today's 13 px fields. Light and dark both work.

**A. Manager, report with no login (Ravi), `acForm`.** Under the written reason, above the buttons:
- Line: "You are asking HR to count Ravi's 14 Dec. HR decides. Your name, Meena Sharma, is on this."
- Box, unticked: "I told Ravi in person." with "Required" beside it, and under it "Ravi has no login, so the portal cannot show them this request."
- Buttons right: Cancel, Ask HR to fix this day.

**B. Same, report with a login (Priya).** The line only. No box, no tick. On success: "Sent to HR. HR decides. Priya will see it in their own list."

**C. Missing-scan day (`pfx` form).** Same line and box, above "Send to HR for Ravi". One big button as that panel has today.

**D. Refusals** (shown inside the form above the buttons, as today; nothing is sent; typed text stays):

| When | Words | New? |
|---|---|---|
| Not a direct report | "{Name} does not report directly to you, so this is their own manager's to raise. You can still open their attendance to see what happened." | No, today's |
| Organisation switch off | "Your organisation does not let a manager ask for somebody else's attendance to be fixed. Ask HR to correct this day." | No, today's |
| No written reason | "Say why, so HR can decide. A reason is needed on every request." | No, today's (ALV-418 kept) |
| No login, box not ticked | "Ravi has no login, so HR cannot show them this request. Tell Ravi in person, then tick the box. Nothing was sent." | **Yes** |

**E. HR's view.** On the request HR already decides, two labelled facts: "Raised by: Meena Sharma", "Told in person: Yes · Meena says she told Ravi (a claim, not a check)" or "Not needed · Priya has a login and sees it herself". Not a new page. Approve and Decline stay right.

## Decisions for Surbhi
- **⚠ DECISION 1: does "never signed in or disabled login" count as "no login" for the tick?** Production count, 20 Dec: by the stored rule 8 people across both sites (DTC 7, Grace 1). Adding Grace's 70 never-used or disabled logins would put the box in front of 70 more people. **Recommendation: no, keep the stored rule for v1.** Reasons: (a) a never-used login can still receive the request, so the box would be noise, and a box ticked by habit tells HR nothing (brief U1); (b) the 70 mix two different things I have not been able to split: a disabled login (the person cannot see anything, so it should count) and a login never used (they can). Ask the engineer for a read-only split of the 70. If most are disabled, add **disabled only** in a later round. Owner: Surbhi. Blocks: the rule behind the box, nothing else.
- **Question for the analyst:** "Told: no" can never occur under the approved rule (the box is required when it matters, hidden when it does not). I drew only "Yes" and "Not needed". Keep "no" only if a path can produce it.
- **Right-aligned buttons** differ from today's code (fact 4). Needs her yes.
- **⚠ COMPLIANCE (carried from the brief):** the box is a claim, never called consent, never pre-ticked. Counsel was not asked, by her choice.

## Privacy and accessibility
- HR sees the manager's name and the claim. Nothing here shows a reason for absence to colleagues. No personal detail in refusals beyond the first name already on screen.
- The box has a visible label, is keyboard reachable, focus is visible, "Required" is in words not colour, refusals use `role="alert"`. WCAG 2.2 AA items for these screens only; not run through a checker.

## Not in this slice (for you to decide, not built)
Hindi wording (needs a native reader); a rate-limit message; a manager filter report for HR; a notice to a no-login person; a bulk version.

## Subtract pass
Removed: a banner, a new page, a "Told: no" state, a Hindi switch, any state for "login created later". Removed nothing else; the design adds one line and one box to two forms.

## For the business analyst, acceptance criteria to write
1. Line shows on both forms for every report; first name and manager name come from the record.
2. Box shows only when the report has no login; unticked every time it opens; refusal text exactly as above.
3. Server refuses a no-login send without the tick, whatever the browser sent. Ticked value stored on the request with the manager.
4. HR sees "Raised by" and "Told in person" on the request; old requests show nothing new.
5. All three existing refusals unchanged. Right-aligned buttons only if Surbhi agrees.
6. Phone: no sideways scroll at 390 px, tap targets 44 px, field text 16 px.

## Usability test (five managers, phone)
Task: raise a fix for a report with no login. Pass: done in under two minutes, nobody ticks the box without having told the person, nobody can say what "HR decides" means wrongly. Change the design if two of five tick it without reading it.

## Surbhi's decision, 20 Dec 2026
"Go with the design, yes count disabled logins."
- Prototype v1 is agreed as drawn. That includes the right-aligned buttons on both forms, no "Told: no" state, and the line and tick on both `acForm` and `acHeldForm`.
- **"No login" means no `user_id` OR a disabled User.** A disabled login also gets the required tick. Read-only fact, 20 Dec: all 70 Grace active employees whose login is never used or disabled are disabled; DTC has 0.

## v2 changes (21 Dec 2026, after Surbhi's OQ-1 and OQ-2 yes)

**Prototype v2 (Sample people only):** `/Users/mac/hrlocal-data/prototypes/191-acting-for-a-report/prototype-v2.html`. v1 is untouched. **Not published**: no Artifact tool in this run. What I read: v1, spec §10/§12/§19 and the 21 Dec decisions, and `trAskForm`, `trSubmit`, `hdlDone` in `portal.js` (worktree as checked out; code only, no running page). The script was syntax-checked and every screen was drawn in a plain script run. I could **not look at it in a browser** (no Playwright here), so the layout is unseen. Draw is at 390 px phone and the laptop width, as v1.

1. **New screen "Team row form"** (what the prototype draws): the Whole team row, same line and never-pre-ticked "I told {First} in person." tick (hidden when the report has a login), "Send to HR" right-aligned, no Cancel (as today's code). The refusal now shows **inside the form** (`role="alert"`) and as a toast; typed text stays. The two other refusals (no reason chosen, no written reason) stay toast-only, as today.
2. **New screen "Several people sent"**, for both sends (switch: held days or several days). Banner is today's. A no-login row says "Not sent." plus S4; rows with a login say "Sent". Nothing is saved for the not-sent rows.
3. **Several-days line (S1m)** shown by the "Several days" switch on the row form; HR lines in neutral words ("their manager", "they told"); row-form success toasts S5 and S6. All eight new sentences are on one page, "All new wordings".

**Not decided by the spec, drawn as a guess** `[ASSUMPTION]`: the row form's several-days success toast uses S5/S6 too; today it reads "Sent to HR. {n} days, one request. HR will decide once." Surbhi to say which. The row form's "Last day" box is drawn only to show a run of days; it follows today's `bkLastBox`, not a new design.

**Subtract pass:** removed nothing from v1; added no state beyond the three above.

---

## What Surbhi decided on v2, 21 Dec 2026

Her words: "yes to all recommendations for 191". Design v2 is agreed (artifact https://claude.ai/artifact/8SdGenRrFd2fKaJTKe1Mc6, version 2).

Several-days success toast on the row form: Surbhi decided on 21 Dec 2026 to keep today's wording, "Sent to HR. 3 days, one request. HR will decide once." The v2 drawing (S5/S6 for several days) is not used in that case.
