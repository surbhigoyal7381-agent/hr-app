# Slice 179: KPI self-approval block (ALV-692)

**Opened:** 14 Dec 2026. Surbhi: "ship the self-approval fix first as its own slice".

**Problem (proven 14 Dec 2026 on the local bench, rolled back):** an Active employee with only the Employee role can save their own KPI reading as Approved, with themselves as approver, and set its value. The score goes to 100%. The same user can save `Individual Goal.progress_pct` and `kra`. The cause: the approval fields are `read_only` only, which Frappe does not enforce on save. Over HTTP: not yet proven (same save steps, inferred). Production: same code on main (inferred). Client data at risk today: none found (DTC and Grace have 0 KPIs).

**Requirement:** SEC-3 in `docs/slices/178-kra-anchored-scoring/01c-security-privacy-requirements.md`, plus abuse cases A1 and A2 there.

**Shape:** back-end only. No new screen, so no prototype. Its own small slice, ahead of slice 178.

**Also to correct:** `docs/product/legal/data-processing-agreement-template.md` line 658 ("no self-rating or self-approval") is false until this ships.

## Strategy gate — Surbhi's decisions, 14 Dec 2026

"approve, yes to all recommendations, go with the hotfix"

- Approach approved: hook guard `refuse_self_approval` + server flag `doc.flags.alvoraa_approval_write`, no permlevel.
- Q1 yes (goal number moves only on approval) · Q2 yes (subject refused on set_goal_progress) · Q3 copy the 176 approver rule now · Q4 include Goal Evidence approval fields · Q5 freeze both KPI number and reading value · Q6 item 0.4 not in this slice · Q7 run the read-only self-approved-rows check on aahr, teemac, tft (and demo).
- OPS-1 to OPS-8 accepted (all were recommendations).
- Release path: **(b) hotfix** — build on a slice branch off origin/dev, then cherry-pick the 179 commits onto a branch off main for the main release. Commits must cherry-pick cleanly onto main (no import from goal_checkins.py). Second test pass on the main-based branch.
- This approves the local build only. No push, no deploy.

## Surbhi's decisions, 15 Dec 2026 ("Yes, yes")

1. The main hotfix keeps the check-in change (fa2c6f759 + test fa6139a65): on main, a typed "% complete" in a goal check-in no longer moves the goal's number. The note and outlook still save. At Release A, take dev's goals_api.py (176 deletes create_checkin) and delete test_self_approval_block_179_main.py by hand.
2. DPA line 658 ("no self-rating or self-approval") stays unchanged until slice 178's target lock (SEC-5) is live on main. The narrower sentence to consider after 179 reaches main: "A person cannot approve their own KPI readings, goal updates or goal evidence." The final wording is Surbhi's, and counsel's for a signed DPA.
3. 15 Dec: "yes, relabel the % Complete field on main" — on the hotfix branch only, the goal check-in form's "% Complete" label is reworded so it does not read as if it moves the goal's number.

## Surbhi's decisions, 15 Dec 2026 ("yes to all three, push 179 to dev once green")

4. F2 accepted: a reading's value and date are frozen as soon as it is logged, Pending included. A wrong waiting reading is rejected by the manager and logged again.
5. A wrong APPROVED reading is fixed for now by a developer script, on Surbhi's word for each case. A small HR "reopen" action can be its own ticket later.
6. No feature videos for slice 179 (one label and one hidden button only).
7. Push the dev branch to dev once the re-run after the rebase onto 11035b63e is green. Main is NOT approved; it needs its own word, in the night window, after CI by hand on the exact hotfix SHA.
