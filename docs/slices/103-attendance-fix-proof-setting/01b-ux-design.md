---
slice: 103-attendance-fix-proof-setting
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-09
status: draft
inputs: [01-product-brief.md]
mode: design (prototype v1)
read_from: worktree .claude/worktrees/103-proof-setting, branch slice/103-proof-setting. Code read only; the running portal was not opened and no screenshots were taken of it. I did look at the prototype in Chrome (laptop and phone).
tier: 1 (brief)
---

# 103 · Proof on attendance fixes: UX design

**Prototype v1 (open in a browser):** `docs/slices/103-attendance-fix-proof-setting/prototype-v1/index.html`. Copy outside the repo: `/Users/mac/hrlocal-data/prototypes/103-attendance-fix-proof-setting/prototype-v1.html`. **Not published** (no publish tool in this run). All names in it are tagged "Sample". It has six screens, a laptop / phone switch, light / dark, and one box that pretends a verified file was changed.

## Bad news first
1. **Today's day-fix form for a manager shows a file block and then throws the file away.** Proven in code: the block is drawn for every day-fix form (`portal.js` 7691, `evInit("ac-file",...)` at 6056), but `acSubmit` sends `file_id` only on the employee's own call; the `raise_for_report` call has none (`portal.js` 7769-7775). Not seen in a browser. Design: no proof block on a manager's form (screen 6).
2. **The brief says the approval cards are on the Approvals page. That is true on this branch** (`portal.js` 7962 onward, `apRowHtml`, slice 099), so Part B builds on that row. The old Attendance-page cards now only point to Approvals (`portal.js` 7918-7933).
3. **Nothing was measured in the live portal** (tap sizes, widths). I reused the product's own classes and sizes (44 px on phone), but the first real measurement is the build's job.

## 1 · Who this is for
| Persona | What changes |
|---|---|
| **Employee (main)** | One more thing to do, only where the company ticks the box. Told what to attach, what not to attach, who sees it, and what to do if they cannot. |
| **Frontline / phone** | Never stuck: the message always offers "ask your manager to raise it". Two big buttons, 44 px, text 16 px. |
| **Approver (HR Manager, line manager)** | Sees the proof on the row, ticks "verified", clears several at once. |
| **HR Manager (as admin)** | Two tick boxes on the Company form in Desk. |
| **CXO** | Nothing changes. |
| Manager raising for someone | Nothing new. No proof asked. |

## 2 · Four checks on every screen (Surbhi's rule P9)
| Check | How it is met |
|---|---|
| Space | Proof is one line inside the request row ("Proof attached · View · Verified by …"). No new boxes on the Approvals page. The employee's proof block is the existing `.ev-block`. |
| Sleek | Buttons on the right, one line, as in 099. Tick boxes only on verified rows. One bulk button, counted ("Approve 2 verified"). |
| Saves time | Verified row: tick, tick, one press. An unverified row still approves in one tap, exactly as today. |
| Right facts, no more | The approver sees: what now, what if approved, proof state, who verified and when. The bulk result names only the rows left out and why. |

## 3 · Screens, with the real words
### S1 · Desk, Company form, "Held Days"
Two tick boxes under the three that exist (Hold Days With A Missing Punch, Monthly Request Limit, Exempt From The Limit). Both **unticked** by default. Labels are Title Case like their neighbours.
- **Require Proof On Attendance Fix Requests.** Help: "When ticked, an employee must attach proof (a photo or PDF) to a fix they raise for themselves. A fix a manager or HR raises for someone does not need proof. Requests already sent are not affected."
- **Require Proof On Held-Day Fixes.** Help: "Same, for the fix an employee sends for a held day (a missing punch). Pay stays held, not cut, while proof is missing."
- When either is ticked, one amber line: "Before you switch this on, decide how long these files are kept. Files collected here stay until the clean-up is switched on." (This is the brief's ⚠ COMPLIANCE, Q9, shown to the person who flips the switch. Words are a proposal; Surbhi and counsel own the final sentence.)
- Who can save: HR Manager of that company, System Manager (existing guard). Everyone else gets the framework's own refusal. Not designed further.

### S2 · Employee, day-fix form (Time page → a day → "Ask HR to fix this day")
**Proof required.** Block title "Proof" with a "Required" tag (same tag as the Reason on a manager's form). Hint, **above the buttons**, plain grey (081's rule: position is the requirement; never a coloured box):
> Your company needs proof for this. Attach a photo of a gate slip, the register or a supervisor's note. **Do not attach medical papers here.** Your manager and HR can see it.

Buttons "Take a photo" and "Choose a file". After a file: thumbnail tile, "Proof attached", size and name, "View full size", "Replace" (Surbhi, 10 Dec 2026: use "Replace"; the product's own states; the bill word becomes "Proof").
**Send with no file.** Nothing is sent. Inline red box under the block, focus moves to it (`role="alert"`):
> **Your company needs proof for this fix.** Attach proof above, or ask your manager to raise it for you.

**Switched off.** Exactly today's block and words: "Your manager reads this request, and will see any file you attach. Attaching one is your choice — HR can fix the day without it." Send works with nothing attached.
Hindi: English only until ALV-462 (brief Q11). Strings go through `drT` so they can be translated later.

### S3 · Employee, held-day panel (day sheet, after "Why?")
Same `.ev-block`, placed between "Why?" and the big "Send to HR" button. Required: same hint and same refusal as S2. Optional (box not ticked): "Optional. A gate slip or a supervisor's note helps HR. Do not attach medical papers here. Your manager and HR can see it." **The Send button is never greyed for a missing file**; it is pressable and says why it stopped (a greyed button gives no reason; Principle 7). Today the panel has no file control at all (`acPfSend`, `pfxPayload`), so this is new even when optional. Sent: "Sent to HR. Nothing changes until HR says yes." (existing).

### S4 · Approver, one request (the row, one per state)
Third line of the row on the Approvals page. Same line holds all proof states:
| State | Words on the line | Buttons |
|---|---|---|
| File, not looked at | Proof attached · **View** | Approve, Decline |
| File, looked at (View pressed and closed) | Proof attached · View · **Mark proof verified** (small button, same line) | Approve, Decline |
| Verified | Proof attached · View · ✓ Verified by **you** / by *name (manager)*, 9 Dec, 4:12 pm | Approve, Decline |
| Optional, no file | No proof attached (optional at this company). Approve it one at a time. | Approve, Decline |
| **Needs proof, none** (made in Desk) | **This request needs proof and has none. Decline it, or attach proof to it in Desk first.** | **Decline only** |
- "Mark proof verified" shows **only after View has been opened** and **only when a file exists**. "Verified by you" is said only to the person who did it; others read the name ("You only when true", learnings entry).
- Verified means "I looked at this file". It does not approve. Approve stays a separate press.
- If the file is later changed, the line goes back to "Proof attached · View" and the tick vanishes (the engineer clears it; prototype row "Divya" shows this with the review-bar box).

### S5 · Approvals page, "Attendance fixes"
Tick boxes on the left of **verified rows only** (an empty, invisible slot on the others, so rows do not jump and the tab order stays clean). In the group header on the right: a link "Tick all verified (2)" and a button **"Approve 2 verified"**. With nothing ticked the button is replaced by a grey sentence "Tick verified rows to approve them together". Up to 20; "Tick all verified" stops at 20. On the phone the tick is a 44 px target and the Approve and Decline buttons stay one right-aligned line under the facts.
**Result line** (green, above the list, stays until the page is left):
> **Approved 1.** Left out 1, not approved:
> • Divya P. · Fri 4 Dec: the proof was changed after you marked it verified. Open it and check it again.

Other left-out sentences the build must supply (same shape, plain): "this request was already decided", "it changed after the page loaded; open it and look again", "this person's file is no longer there", "you cannot approve this one (it is yours, or not yours yet)". **Not decided and not approved is said, never "failed".**

### S6 · Manager or HR raising for someone
No proof block at all. Everything else as today (Reason required, "HR decides this. Your name goes on the request…", "Send to HR for Meera"). Reason for no proof: their written reason and the employee's Confirm stand in (brief §3 paths 4-8). This is also the frontline worker's way out.

## 4 · States to build (not only the happy path)
| State | Design |
|---|---|
| Upload in progress / failed | The existing `.ev-say` spinner and "We could not send the picture. Nothing was lost." with retry; Send is held until the upload finishes. |
| Network drops on Send | Existing rule: say "it may have gone through", check before re-sending (checklist item on timeouts). |
| Empty Approvals | Unchanged (099). The verified controls simply do not appear. |
| 400 waiting rows | Group already caps and paginates (099). The tick covers rows on screen; the 20 cap is enforced and said. |
| Bulk, nothing left out | "Approved 2." only. |
| Bulk, all left out | "Approved 0. Left out 2, not approved:" and the list. The ticks clear. |
| Employee, old request sent before the box was ticked | Looks as today. No proof line asked. |
| No permission | A line manager sees "Verified" controls only on rows they may decide today. A row that is "not yours yet" has no controls (existing "Not yours yet" group). |

## 5 · Findings
| ID | Impact | Kind | Size | P | Evidence |
|---|---|---|---|---|---|
| PX1 | High | New | M | P1 if the Send button is greyed instead of explaining | Held-day panel has no file control and `pfxReady` greys Send (`portal.js` 6870). Required proof must not turn into a silent grey button. |
| PX2 | Med | Fix | S | P3 | Manager's day-fix form draws a file block whose file is dropped (`portal.js` 7691, 7769-7775). |
| PX3 | Med | Improve | S | P2 | Optional wording today has no "no medical papers" line, while a doctor's note is the natural file for a sick-day reason (⚠ DECISION 2). |
| PX4 | High | New | M | P1 | "Approve N verified" moves pay on many rows: the result must name every row left out. |
| PX5 | Low | Keep | - | - | The `.ev-block` already puts its hint above the buttons, plain grey, 44 px buttons, 16 px text. Reused as is. |
| PX6 | Low | Keep | - | - | 099 row shape (facts left, buttons right) carries the proof line without a new component. |

## 6 · Three biggest decisions
1. **Required means "cannot send", but the way out is always on the screen.** The message names the escape (ask your manager to raise it) so a worker with no camera is never stuck, and no "no proof possible" box exists to be ticked by habit.
2. **Verified is a step the approver does on purpose, after looking.** The button appears only after View and only when a file exists; it says who and when; it never approves by itself. This is what makes the bulk button defensible and not a rubber stamp.
3. **Reuse, no new screens.** One proof block (existing `.ev-block`) on two forms; one proof line inside the existing 099 row; one tick column and one button on the existing group. Settings are two boxes in an existing Desk section.

## 7. ⚠ DECISIONS (only three)
- **⚠ DECISION 1 (Surbhi): the "needs proof, none attached" row.** I hide Approve and show the sentence (no button that fails, Principle 7). The server still refuses an approval with the **same sentence** if a stale page or Desk tries it. Alternative: show Approve and refuse on press (what you described). I recommend hiding.
- **⚠ DECISION 2 (Surbhi): add "Do not attach medical papers here" to the existing optional wording too** (today's text has no such line). Recommend yes: same file, same risk. Blocks nothing.
- **⚠ COMPLIANCE (Surbhi with counsel; brief Q9, not new):** the amber line in S1 repeats that switching on collects files with no retention clock until the clean-up is on. Blocks switch-on, not the build.

## 8. Privacy and accessibility
- **Privacy:** the form tells the employee who sees the file and bans medical papers. Approver sees the file only through "View" (existing view log). No file name or thumbnail appears on the Approvals list (no preload; 081). Verified shows a name and time of an approver, not of the employee's file contents. Bulk result lists names of people already on the page the approver can see.
- **Accessibility (WCAG 2.2 AA):** every tick has a spoken name ("Tick Rahul S. for bulk approval"); the refusal and the bulk result are `role="alert"` / `role="status"`; Verified and Needs proof are words, never colour alone; View, Verified and tick are real buttons or inputs; tick in the tab order only on verified rows; targets 24 px laptop, 44 px phone; text 16 px in fields. Dark mode checked in the prototype.
- **Phone:** both buttons wrap under the facts; no sideways scroll expected (not measured on the real product).

## 9. Heuristics and red team (short)
Visibility: every proof state has words. Error prevention: required is explained before Send, and Send is explained after. Recovery: ask-your-manager route; decline always available. Brand new employee: hint says what to attach. Expert approver in a hurry: tick, tick, press. Network drops: existing upload retry. 100x rows: 20 cap and the group's own paging. A photo of nothing passes: accepted, no AI (brief §10). Nothing from the refusals list appears: no ranking of people, no monitoring, no pre-ticked box, no nagging.

## 10. Usability test plan (High impact: employee blocked by required proof; approver bulk)
Five people: 3 frontline employees on a 360 px phone, 2 HR approvers. Tasks: (a) fix a held day with the box on; (b) fix a day when you have no photo; (c) approve 4 fixes you have checked; (d) approve when one was left out. Success: (a) under 2 minutes, (b) finds "ask your manager" without help, (c) no one ticks before opening View, (d) can say which row was left out and why. Change the design if: two of three frontline people cannot find the escape, or approvers tick Verified without opening View.

## 11. Not in this slice (for you to decide later)
A portal switch for HR (Desk only today); Hindi hint; a weekly sample of verified rows for audit; "send back to add proof"; a proof column in the export; counting how often a manager raises on an employee's behalf (success measure, not a screen).

## 12. Subtract pass
Removed from my first draft: a "No proof possible" box, an "Approve anyway?" confirm on rows not verified (a confirm on a normal approval is a nag), a thumbnail on the Approvals list, a separate Verified filter, a Hindi string set. Kept: nothing that the brief did not ask for.

## For the business analyst: acceptance criteria to write
1. Two Check fields on Company, default 0, inside "Held Days"; labels and help text as in S1; saved only by HR Manager of that company or System Manager.
2. S2/S3: required hint above the file buttons, exact words; Send with no file sends nothing, shows the S2 message, moves focus to it; switched off = today's words and behaviour; held-day panel has the file block in both modes.
3. Manager/HR forms (day-fix, held-day in someone's month, Team Fix, bulk sends) show no proof block and send no file.
4. A request stamped "proof required" cannot be approved without a file from any door (Desk, API, import); decline is always allowed; refusal sentence = S4 "needs proof" sentence. An old request is unaffected.
5. "Mark proof verified" shown only when a file exists **and** the viewer has opened it (server checks the view log, not the browser alone); stores who, when, which file; shown as "you" to the verifier only; void when the file changes.
6. Tick only on verified rows the person can decide today; "Approve N verified" max 20; per-row result; left-out rows named with one of the sentences in S5; raiser rule, company scope and `seen` token unchanged; result readable by a screen reader.
7. Each Sample state in the prototype maps to a test.

## Open questions
| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | ⚠ DECISION 1 above | Surbhi | S4 row |
| 2 | ⚠ DECISION 2 above | Surbhi | S2 optional wording |
| 3 | Final sentence of the S1 retention line (Q9) | Surbhi + counsel | Switch-on |
| 4 | Where does "has this approver opened the file" come from: is the existing view log queryable per viewer and file in time? | hrms-fullstack-engineer | AC 5 |

## Assumptions
- `[ASSUMPTION]` A line manager can mark Verified on an ordinary fix, and HR then sees "Verified by <name> (manager)" (brief Q5). Held days are HR-only, so only HR verifies those.
- `[ASSUMPTION]` The three views of who can see the file (employee, manager, HR) match the brief §7; not re-checked in code.
- `[ASSUMPTION]` The Approvals row can take one more line without breaking the 099 height budget; not measured.

## Handoff note
For the analyst: AC 4 and 5 are the two that protect pay, so write them as failing tests first (Desk create then approve with no file; verify without viewing). Watch the prototype's two shortcuts: it records "viewed" in the browser, but the real rule must live on the server; and it shows a manager's Verified on an ordinary fix only. Do not add a confirm on a single Approve. If anything on a screen has to differ from the prototype, it needs Surbhi's yes (prototype parity).

## Change after the design run (9 Dec 2026)
Surbhi: "make the default setting of both proof mandatory". Both Company switches default to ticked. Prototype v1 shows them ticked; the amber line now says they are on by default and how to make proof optional.

## Design agreed (Surbhi, 9 Dec 2026: "go with this design, continue to build")
Prototype v1 (https://claude.ai/artifact/Tf5qsGA69RiTX2pnLv7zHM) approved as drawn, with both switches ticked by default. The two ⚠ DECISIONS are taken as recommended: (1) a Desk-made request that needs proof and has none hides Approve and shows the sentence; the server refuses with the same sentence; (2) the optional wording also says "Do not attach medical papers here". The COMPLIANCE item (clean-up before switch-on) stays with Surbhi and counsel.
