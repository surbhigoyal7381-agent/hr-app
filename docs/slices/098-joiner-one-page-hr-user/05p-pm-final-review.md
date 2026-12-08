---
slice: 098-joiner-one-page-hr-user
artifact: 05p-pm-final-review
section: wave B (the joiner's one-page form)
author: hrms-product-manager
date: 2026-12-08
risk tier: 1
read: worktree .claude/worktrees/098b-joiner-page, HEAD 513c6450 (as given). Docs 01, 02 (to the end), 03 (wave B and both fix rounds), 04 (re-test), 05 (Round 2), 06 (Round 2), 07 §4/§5. Code spot-checked: portal.js Aadhaar lines, joining.html contact lines. I could not run a shell, so I ran no test and measured no byte count.
---

# Wave B - PM final review

Labels: **proven** = I read the line or document. **inferred** = follows from what I read. **not checked** = I did not look.

## Verdict: READY WITH CONDITIONS (for dev). Not ready for main yet.

Every defect the tester and both reviewers raised is closed or decided by Surbhi. The conditions are things nobody has seen on a real phone or on dev (section 4). I recommend; Surbhi decides.

## 1. Persona needs

| Persona | Need promised | State | Evidence |
|---|---|---|---|
| **Joiner, cheap Android** | One page, no Back hunting | **Met** (about 5 screens, accepted AC-41) | 04: 4.97 screens at true 360 px; 03 AC-41. Real-phone check on dev not done (**not checked**). |
| Joiner | Send visible, muted, with "Still needed" links | **Met** | 04 journeys 1-3; page test 155 pass (05 R2, ran by reviewer) |
| Joiner | Message after a muted Send is readable at 360 px | **Met** | 04 re-test D3, real Chrome. Proven. |
| Joiner | Quiet save, "Saved" in words, lost signal keeps typing | **Met** | 04 journey 6; 403 mid-form now shows the "gone" screen (D4 closed) |
| Joiner | No dead end at a mandatory document: "Cannot find it? Ring X" | **Partly met** | Line exists (AC-48, AC-111; joining.html `contactWords()` lines 447, 510, 889). It shows only when HR has set a contact (a plain fallback sentence exists). **Inferred:** a tenant with no contact leaves the joiner with a sentence and no number. |
| Joiner | A held file says what is held; a lost signal on a file is explained | **Met** | 04 D1 closed, word for word |
| Joiner | Browser shrinks a big photo before upload | **Partly met** | Stand-in canvas test proves size, type and quality rules (05 R2). Real image quality and phone rotation: human case H2, **not run**. |
| **HR User** | Run the whole flow without the HR Manager | **Wave A, not wave B.** Wave B adds nothing here except the wording they see. Roles tested in wave A (`098_roles` 20 OK per 03). Wave A's F1 is still open (06 R2). |
| **HR Manager** | Settings say "Must send"; Aadhaar warning, warning only | **Met** | 04 D2 closed (five spellings, "Radar" excluded); `portal.js` 10437-10446. Wording equals 13.4 (04). |
| HR Manager | Told which open invites will stop counting | **Not met, by design** | No code does it. 07 §5 asks for a read-only count and a word to HR before main. Still owed. |
| **CXO** | No change | **Met** | No CXO surface touched (brief). |

## 2. Spec and decisions followed

| Item | Result |
|---|---|
| US-15 held-file words (AC-106 to 112) | **Built after the tester's FAIL.** Was silent scope loss (04 D1); now closed. |
| Q2 mobile-only landline rule; Q3 wording; Q11 Aadhaar warning as written | **Followed** (03 wave B; 04 AC-118 to 121). |
| Q12 14-day check, Surbhi + one DTC HR person | **Followed on paper.** No alarm built, as decided. Nobody has yet run day 1. |
| AC-41 five screens | **Followed.** |
| AC-44 244 px bar | **Decided; built at 244 px** (04 D5 measure). Spec text still says 195 until the BA edits it (**inferred**; 02 end records the decision). |
| AC-78 address textarea; AC-53 extra save dropped | **Built as decided.** Spec text for both not yet reworded (**inferred**). |
| 48 KB gate = 49,152 | **Followed.** Page 48,646 bytes (05 R2, reviewer ran `wc -c`). **Only 506 bytes left.** 07 §5 still quotes 47,955 and a 45-byte margin against 48,000; that paragraph is stale. Against 48,000 the page would now fail by 646. Surbhi's number settles it; 07 §5 and AC-139 should say 49,152. |
| Q6 (DTC wants 12 to 16 fields) | **Difference, accepted for AC-41 but not resolved.** See 3a. |
| Review fixes M1, F-B1, m1-m3 | **Closed** (05 R2, 06 R2). |
| Still open | F-B2 (no over-HTTP proof a token-less POST is refused, P3, 06); wave A F1; AC-123, AC-131 static check, AC-133 (04: not checked). |

## 3. Scenarios not covered

### 3a. Cross-functional impact

| Scenario | Effect, size | Label | Recommendation |
|---|---|---|---|
| **DTC says 12-16 fields; the form holds at most 10 (name plus nine ticks).** | Two to six things DTC expects to collect are not on this form. HR will find out on the first real joiner. Medium. | proven (02 end) | **Ask DTC HR now** which fields are missing and whether "fields" included documents. Do not widen the form here. |
| **Joiner has no Aadhaar and Aadhaar is "Must send".** | Hard stop. The page names the document, shows the contact line, nothing else. Joiner cannot send. HR must untick Aadhaar for the whole tenant or help by phone. The settings warning says so in words. Medium for that person. | proven (portal.js 10438; brief section 4) | Accept, per her decision. **Before main:** confirm DTC's contact line is filled. Counsel's 31 Oct wording and her 6 Dec decision sit side by side in the brief. |
| **Old "bring it" rows, open at release.** | They stop counting. The joiner must now upload; Send is refused naming the document. Rows submitted earlier are untouched. Size: unknown (zero expected at DTC, **not checked**). | proven (04 journey 4; 07 §6) | Run the read-only count, tell HR the names. Already on 07's "before main" list. |
| **Joiner mid-form at release.** | Drafts survive (same columns, inferred). An old open tab sends `bringing`; the server drops it and Send is refused by name. Migrate maintenance mode can drop the last edit. Low at night. | inferred (07 §5; old-tab test is a bench test, not run by me) | Night window. Optional: one "reload this page" sentence in that refusal; not required. |
| **Old tab at Send after rollback or release.** | Same as above. The refusal is clean, no 500, no row stored (bench test only). | inferred | Read the status once on dev (07 check 8). |
| **Employee created from a submission (wave A link step).** | Not touched by wave B. Second phone `+44...` in Desk (H3) never tried. | not checked | Run H3 on dev. |
| **Joiner leaves or HR cancels mid-flow.** | A cancelled invite refuses Send (reviewer inferred, 06 R2.4). | inferred | Accept. |

### 3b. Persona usage bias

| Scenario | Effect, size | Label | Recommendation |
|---|---|---|---|
| **Hindi-first joiner.** | The whole form is English. A "Needed" line in English is no help. All 585 portal users are `en` (memory, ALV-462). Medium for the frontline. | inferred | Accept this wave; keep ALV-462 visible. Ask DTC HR how many joiners read English. |
| **Joiner with a phone camera refused, or file over 5 MB.** | With "bring it" gone, a mandatory document has no way past except a call. Mitigated by the contact line and the shrink. The shrink is untested on a real phone (H2). Medium. | proven (04 H2 not run) | Run H2 before main. |
| **Poor signal on a file upload.** | Words fixed (D1). Real 3G first-content time not measured (07 check 4). | not checked | Measure on dev. |
| **HR works in bulk.** | One-at-a-time invite is unchanged. HR sees no "who is stuck" view. Only the 14-day check by hand. | proven | Accept; revisit after the first five joiners. |
| **Manager with 40 reports / CXO monthly.** | No surface. | proven | None. |
| **Page near its size limit.** | 506 bytes. The next wording change (say, a Hindi string) breaks the gate. | proven | Log a ticket: any joiner-page copy change must check size first. |

### 3c. Persona psychology

| Scenario | Effect, size | Label | Recommendation |
|---|---|---|---|
| **A joiner without Aadhaar reads "Needed - add this to send" as "I am not trusted / I will not get the job".** | The words are neutral, but a red line next to an ID the person cannot give feels like an accusation. Medium. | inferred | The contact line is the cure; keep it close to the red item. On dev, ask one joiner. |
| **Muted Send feels broken.** | Brief kill criterion: if first joiners find it more confusing than the old error, revert to cards. 04 shows the message now reads at 360 px. | proven (04) | Watch in the 14-day check. |
| **Joiner types a wrong-looking mobile.** | Draft saves it; Send refuses "Does not look right." in red. Might feel policed. Low. | proven | Accept. |
| **HR blamed for forcing Aadhaar.** | The tenant ticked it, our dialog warned in plain words. This is the defence the brief asked for. If the warning is missed (it is a warning, not a block), the front-page risk stays. | proven | Accept; counsel unchanged. |
| **HR User feels refused on export.** | Wording from wave A. Not retested here. | not checked | Out of wave B. |
| **Someone games it.** | A joiner uploads any file to pass a mandatory document. The server checks presence, not content (inferred). HR still reviews. | inferred | Accept. |

## 4. Conditions (what makes this ready for dev, and then for main)

1. **Dev:** 07 §5 checks 1-9 written down, with the page size read as **48,646**, not 47,955.
2. **Before main:** Surbhi's 49,152 written into AC-139 and 07; the open-invite "bring it" count back and HR told; DTC's HR contact line confirmed; H1, H2, H3 and a Fast 3G run done on a real phone; CI green on the exact pushed SHA.
3. **Ask DTC HR** about the 12-16 fields versus the form's 10.
4. **Tickets:** F-B2; wave A F1; the 506-byte margin; spec text for AC-44, 53, 78 and 139 to match her decisions.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Which of DTC's 12-16 "fields" cannot be collected in 10? | Surbhi / DTC HR | Whether DTC is satisfied at first use |
| 2 | Is DTC's HR contact set? | Surbhi / DTC HR | The no-dead-end promise |
| 3 | Count of open "bring it" rows per tenant | Surbhi (read-only count) | Main |

## Assumptions

- [ASSUMPTION] Zero joiner invites on production at release, so very few joiners are affected by rule changes.
- [ASSUMPTION] DTC's HR contact is not yet set.

## Subtract pass

I removed a planned re-run of the tests (the reviewers ran them) and a check of the wave A role paths (not wave B). I added nothing new to the do-not-build list.
