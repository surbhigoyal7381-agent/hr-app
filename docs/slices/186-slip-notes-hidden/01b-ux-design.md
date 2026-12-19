---
slice: 186-slip-notes-hidden
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-18
status: draft
inputs: [01-product-brief.md (approved 18 Dec), 01a-ux-opportunities.md]
---

# Slice 186 — UX design: HR notes on a Salary Slip

**Risk tier: 1** (named in the brief). **Prototype:** `docs/slices/186-slip-notes-hidden/prototype-v1/index.html` (made-up data only, so it is safe in the repo). No artifact tool in this run, so I have **not published** it. The session that ran me should publish it for Surbhi.

**What I read:** worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`. I read `salary_slip_recovery.js` (27 lines, one `refresh` handler, draws a headline alert from `frm.doc.__onload`) and Frappe's `form_timeline.js` from an older checkout (Frappe 16.22, not the 16.35 the brief names). **Not checked:** the running portal, the real Desk form, any screenshot. Everything about how Desk draws the timeline is **inferred** from that older source.

## 1. The answer first

The employee-visible change is **nothing you can see, plus one thing taken away**: no notes, no change history, and (default) no Activity area at all. HR gets **one line of grey text** under the comment box. No new screen, no new button, no new file.

Persona check (as CLAUDE.md asks):

| Persona | What changes |
|---|---|
| HR Manager | Same form, same notes. One new hint line. |
| Employee | Same slip figures. The Activity area is gone (default). Their ESS Pay screen is untouched. |
| CXO | Nothing. Behaves as HR only if the login has HR scope. |

Line manager (no HR role): cannot open the slip today, so sees nothing either way.

## 2. Screens (what the prototype draws)

**A. HR view (Desk, Salary Slip form).** Below the earnings and deductions, the Activity block as Frappe draws it today: comment box, then the entries. New: one line under the comment box.

> ⓘ Notes here are visible to HR only. The employee cannot see them.

Grey, 12 px, no colour, no icon button. The sample shows the held-day note ("2 held days, neither paid nor deducted until HR approves.") and one change-history line ("Priya Sharma changed the value of Working days from 29 to 27"). All names and numbers are tagged **Sample**.

**B. Employee view (own slip).** Same header, same earnings, deductions and net pay. **No Activity heading, no comment box, no notes, no history, no hint.**

**Frontline phone user:** Desk is not their screen; the ESS Pay screen is unchanged, so their two-minute task is untouched.

## 3. Words

| Where | English | Hindi (machine-drafted, needs native review) |
|---|---|---|
| Hint under the comment box (HR only) | Notes here are visible to HR only. The employee cannot see them. | यहाँ लिखे नोट्स केवल HR को दिखते हैं। कर्मचारी इन्हें नहीं देख सकता। |
| Employee, if empty line chosen (D-B) | Nothing to show here. | यहाँ दिखाने के लिए कुछ नहीं है। |

The hint is said **once** and is exactly Surbhi's approved line. Desk is an HR screen, so Hindi only matters if HR works in Hindi (not checked).

## 4. States

| State | What happens |
|---|---|
| HR, slip has no notes yet | Comment box and hint show. Entries area is empty as Frappe draws it today. |
| HR, many notes | Frappe's own timeline. Not redrawn. |
| Employee opens own slip | Slip as before; Activity area absent. |
| Employee opens someone else's slip | Frappe's normal "not permitted" page, naming no person or amount (brief, §14). |
| Server answer arrives with no notes for a non-HR person | The page draws as the employee view. It must not flash a hint or an empty box first (see ⚠ UX-3). |
| Network error loading the slip | Frappe's own error. Not redesigned. |

## 5. Decisions and risks

⚠ **DECISION D-A: where the hint sits.** Default: **directly under the comment box**, so it is read at the moment of typing. Option: a blue banner at the top of Activity. I prefer under the box (quieter, nothing for HR to dismiss). **Owner: Surbhi.** Costs the same either way.

⚠ **DECISION D-B: what the employee sees where Activity was.** Default (the brief's, hers to change): **absent**. Option: the "Activity" heading with "Nothing to show here." My view: absent is right, because an empty heading tells the employee a record exists that they cannot see. **Owner: Surbhi.**

⚠ **UX-3: absent is not free in Frappe.** (**Inferred**, not tested.) Frappe draws the Activity block and comment box from the form itself. A server guard that returns no comments leaves an **empty heading and possibly a comment box** on the employee's screen. To make it truly absent, `salary_slip_recovery.js` needs a few more lines that hide that block for someone who is not HR. That is still the existing file, no new file. **Owner: engineer** to confirm on the running 16.35 form, at the strategy gate. If it cannot be done cheaply, the fallback is D-B's "empty" version, and I will redraw.

⚠ **UX-4: the hint must show to HR only, so the client needs to know the person is HR.** Showing "the employee cannot see them" to the employee would announce that hidden notes exist. The file already receives an HR-only value from the server (`slip_onload`, HR roles only, proven by the 27-line file's own comment). The same value can switch the hint on and the block off, so the rule is **decided on the server, only drawn in the browser**, as the file does today. **Owner: engineer.**

⚠ **UX-5: if the employee has a comment box, their comment would be read by HR on their own slip.** Likely not allowed today (not checked). Under the default (absent) the question disappears. Under D-B "empty", the box must still be hidden.

**Wording honesty:** "visible to HR only" is true for people in HR scope. A branch-scoped HR person sees only their own branch's slips already. Not a new claim. System Manager and Administrator can also read; I judged this too fine a point for one line. **Owner to confirm: security engineer.**

## 6. Four checks (P9)

1. **Space economy:** one line of 12 px text. No panel.
2. **Sleek:** grey, no colour, nothing to dismiss.
3. **Saves time:** no click added. HR still types and presses Comment.
4. **Facts needed:** HR learns who can read what they type. Nothing more.

## 7. Accessibility and privacy

- Hint is plain text in the page flow (role "note" in the prototype), 12 px (floor is 12), contrast of grey on white about 7:1 (**inferred** from Desk's own `--text-muted`; not measured). Not colour-only: it is words.
- The hint is not tied to the comment box with `aria-describedby` in Frappe by default. Cheap to add if the engineer can reach the box; **not required**.
- Privacy: employee gets less than before, never more. No new data. No personal data in any error.
- Keyboard: nothing new to focus. The hint is not a control.

## 8. What Frappe cannot draw as I drew it

- The prototype uses plain neutral styling that **approximates** Desk. Real Desk fonts, spacing and the Activity block come from Frappe. Build as "Frappe's block + one text line", not as the pixels in the prototype.
- "Absent" for the employee needs extra script (UX-3).
- The prototype has no dark theme, no phone-width Desk. Desk's own responsive layout applies.
- Position D-A "banner" is a Frappe `set_headline`-style alert or a prepended `div`; the "under the box" version is a prepended or appended `div` in the timeline wrapper. The exact hook is the engineer's to confirm on 16.35.

## 9. Not in this slice

Plain-words held-day message on the employee's payslip · a note field the employee can see · a list of all notes for HR · a notification when a note is written · dark-theme and Hindi check of the hint.

## 10. Subtract pass

Removed from my own draft: a third review control (hint wording), a dark theme, a phone frame, a "what the API returns" panel, and a Hindi hint switch. Kept two choices because Surbhi asked for the position and the employee default to be changeable.

## 11. Usability test

Not High impact, so no five-person test. One check on dev after the build: **sign in as an employee and as HR on a slip with a note**; HR sees note and hint, the employee sees neither and no empty box. Result that would change the design: an empty box or heading visible to the employee.

## 12. What the analyst must turn into acceptance criteria

1. HR in scope sees the line "Notes here are visible to HR only. The employee cannot see them." on the Desk Salary Slip form, in the same view as the comment box, on every slip status (draft, submitted, cancelled).
2. The line is in `salary_slip_recovery.js`; no new file.
3. A person who is not HR sees **no** hint line.
4. Default: an employee opening their own slip sees no Activity heading, no comment box, no notes and no change history. (Replace if Surbhi picks the "empty" option.)
5. The employee's slip figures, and the ESS Pay screen, look exactly as before.
6. The hint decision is made by the server, drawn by the browser; the file holds no role rule of its own.
7. The slip's other uses of this file (the over-limit banner) still work.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| D-A | Hint under the comment box, or banner at top? | Surbhi | Spec wording |
| D-B | Employee: Activity absent (default) or empty line? | Surbhi | Spec, engineer effort |
| UX-3 | Can the Activity block be hidden for non-HR cheaply on 16.35? | Engineer | D-B |
| UX-4 | Reuse `slip_onload` for the HR flag? | Engineer | Spec |
| UX-5 | Can an employee post a comment on own slip today? | Security engineer | Whether the box must be hidden |

## Assumptions

- `[ASSUMPTION]` Frappe 16.35 draws the Activity block like 16.22 (read from an older checkout).
- `[ASSUMPTION]` Desk is the only screen where HR writes slip notes.
- `[ASSUMPTION]` HR works in English on Desk.

## Handoff note

Analyst: the thin slice is one text line for HR and, by default, an absent Activity area for the employee. The second part is **not free** in Frappe (UX-3); do not write it as an acceptance line until the engineer says it is cheap, or Surbhi picks the empty option. Never decide "who is HR" in the browser; use the value the server already sends. I drew nothing the brief did not approve, and I did not read the running form.

## Design check decisions (18 Dec 2026)
Her answer: "go with this design, use your recommendations". Recorded as:
- prototype-v1 is the agreed design.
- **D-A:** the hint sits directly under the comment box, grey, small.
- **D-B:** for the employee the Activity area is **absent** (no heading, comment box, notes or history). If the engineer finds at the strategy gate that "absent" is not cheap, the fallback ("Activity" with "Nothing to show here.") comes back to her as a decision; it is not taken silently.
- The hint wording is sent by the server to HR only (DevOps OPS-7), never written into the shared JS file.
