# 176 Goal check-ins: PM final review

**Mode:** final review (`/slice-build` step 5c). **Date:** 14 Dec 2026. **Author:** PM agent. I recommend; Surbhi decides.
**Verdict (full reasoning in section 5): READY WITH LISTED GAPS for the push to dev. NOT ready for main until the migrate dry run is done and the tenants are told (section 4).**

**What I read.** The brief, the spec with every decision at its end, implementation notes, test report sections 10 and 11, the code review and re-review, the security review and re-verification, and DevOps section 5. I also read the code in `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins/alvoraa_portal/alvoraa_portal/goal_checkins.py` (the daily job, the rhythm card and the no-manager bell, lines 1135-1360). **I did not run anything, and I did not confirm that the worktree head is `684ba3208`.** The last commit's re-review and security re-check are still running, so findings on n1, n2, N-2 and n4 below rest on my reading of the file, not on their results. Missing videos are not counted (Surbhi has them on hold).

## 1. Persona needs

| Persona | Need promised | Status | Evidence |
|---|---|---|---|
| **Employee** | One form, every open goal, nothing pre-filled, KRA name beside each | **Met** | Browser walk HC-1, 42 of 42 checks at 390 px and 200% zoom (test report 11.4) |
| Employee | Never loses words or double-sends on a bad signal | **Met** | Same-key resend test; AC-19 browser run (10.2); draft kept per person |
| Employee | Sees the reply under the note, and on Home | **Met** (the WOW) | HC-3 "New replies from your manager"; reply shows writer and date |
| Employee | Plain "Due", no red, no "late" | **Met** | AC-27 and AC-54 string tests; pressed outlook button is neutral |
| Employee | Hindi strings | **Partly met** | Wording only. All users are `en` (ALV-462), so it reaches nobody |
| **Manager** | One list of notes waiting, oldest first, one tap "Seen" or a typed reply with a Send confirm | **Met** | HC-2; confirm wording checked in browser |
| Manager | Usable on a phone by a store manager with 18 reports | **Partly met** | Layout passes at 390 px. The real test (AC-95, five real people) has not been done |
| **New manager** | Whole history, can answer older notes, old manager loses access | **Met** | AC-57 to AC-59; tester moved `reports_to` and saw the marker (10.2 D-4) |
| **HR Manager** | Choose the rhythm for their company | **Met** | HC-6 and HC-10, three radio rows with "every Monday" text |
| HR Manager | Names-only list, logged history, no export, no reply | **Met** | HC-4; one access-log row after a browser open |
| HR Manager | Branch counts per HR scope | **Not in this slice, by decision** | Brief section 7, "Later" |
| **CXO** | Nothing new | **Met, by design** | A CXO with no HR role gets a refusal and no link (11.4) |

## 2. Spec and decisions followed

| Decision | Followed? | Evidence |
|---|---|---|
| D-A: a check-in writes nothing to the goal | **Yes** | Module header and `test_ac85`; the only `Individual Goal` lines in `goal_checkins.py` are reads and a goal-owner check |
| D-B: live-portal words, Home card inside "Pending for you" | **Yes** | Moved in round 2; browser check 11.4 |
| D-C, D-D, D-E, D-F (bell on day 0 to 2) | **Yes** | `BELL_DAYS = 2` (line 41), tested. D-D marker says "The manager changed." with the dates on record, not the drawn "Your manager changed." (P4 wording, not approved by name) |
| S-1 cancelled goal skipped and told | **Yes, proven in browser** | 10.2 |
| S-2 one request on first load | **Yes** | Network log: one `get_checkin_home` |
| S-3 HR with no Employee gets the link | **Yes** | HC-9, plus the history fix for N-1 |
| M-1 (a) System Manager follows Company permissions | **Yes** | `hr_companies`; browser cases in 11.4 |
| m2 one no-manager number | **Yes, proven** | Home, card and bell all read 2 in the browser |
| Rhythm card scope | **Yes** | `checkin_settings` and `save_checkin_settings` use `hr_companies()` |
| n1 bell only when a note is waiting | **Yes, by reading** | `_tell_hr_no_manager` lines 1313-1326 return nothing unless a no-manager person has a waiting note; the count shown is still the full number |
| N-1/n2 leavers refused on the rhythm card | **Yes, by reading** | `_refuse_leaver` in both endpoints (1141, 1167). I did not find or run the test for it |

**Differences.** Built and not specced: none that I found. Specced and not done: the migrate dry run (AC-79), the five-person usability session (AC-95), the Desk view of the access log in a browser (HC-5). Built differently, not approved by name: "Reply sent." and "The manager changed." wording; dates follow the browser locale. All P4. The spec said every open goal must be covered, which replaced the brief's "write only on what moved" (Surbhi's v2 decision, so approved).

**Success measures (brief section 13).** The two lasting measures, employees who checked in and answers within 7 days, have **no screen or report**. That is on purpose, because the design refuses reply rates. So Surbhi measures them with a read-only count after the first cycle. Baseline is "none exists". Partly met, and it should be written into the release plan.

## 3. Scenarios nothing covered

Each is **inferred** unless it says proven.

### Cross-functional impact
| Scenario | Effect, size | Recommendation |
|---|---|---|
| **ALV-669 KRA scoring.** The check-in percent is typed by the employee and lives only on the check-in row. If ALV-669 later reads it as a score input, a self-reported number moves pay-linked scoring | High if it happens. Today none: proven (`test_ac85`) | **Write one line into the ALV-669 brief**: check-in percent is a note, not an input. Ticket |
| ALV-669 changes how goals link to KRAs. The form shows `Individual Goal.kra` as a name | Low to medium. A renamed or removed KRA field blanks the label | Add a check to ALV-669's impact analysis |
| Appraisal cycle closes and goals are no longer "open". The form then says "nothing is due" | Medium. People lose the door to old notes unless "All my check-ins" lists closed goals. **Not checked** | Ticket; check before the appraisal season |
| The employee is on leave or off shift on all three bell days (1 to 3 of the month) | Medium. One bell per due date, none after day 3. The Home card still shows. No link to Leave or Attendance (proven: no file touched) | Accept; say it in the release note |
| **Loans slice shares `portal.js`, Home "Pending for you" and the Inbox parts** | The rebase merged clean and both slices' DOM tests pass together (review R3, R5). But the branch was **not rebased onto the 2 newest `origin/dev` commits** when tested, and I could not confirm the head | **Re-fetch and rebase before the push**; grep `ciOpenForm` and the loan names after. Inbox budget was raised 60 to 61 on purpose |
| A manager who is also an HR user sees two check-in rows plus a loan row in one card | Low | Accept |
| Slice number 176 is used twice (loans counsel gates and this one), and this slice's docs are untracked | Low, but history search will mix them | Rename or commit the docs before the push (review n6) |
| Rollback to a tag without ALV-663 reopens every note to every employee | High, but it is today's state on main | DevOps OPS-44 stands |

### Persona usage bias
| Scenario | Effect, size | Recommendation |
|---|---|---|
| **People with no portal login never get a bell and are not counted as due.** DTC has 44 agency staff and some accounts stop at #615 (memory notes, not re-read today) | Medium. Quiet exclusion of the people least likely to be heard | Ask HR to read the count of employees with goals and no login before main |
| Manager rubber-stamps "Seen" on 18 notes | High. It is honest, since the employee sees only "Seen" | Accept. This is Kill criterion (c); measure it |
| HR sees "1 person has no manager" forever, because the head of each company has no manager | Low now. The bell is fixed (n1); Home and the card still show it | Accept |
| A form that needs a percent and an outlook on every goal | Medium. A person with 8 goals may type guesses to get through | Watch in the usability session; Surbhi chose this |
| Hindi-first user | Medium. Nobody has Hindi set | Decision on ALV-462 stays open |
| HR rhythm count ignores branch scope (small, counts only) | Low | Accept |

### Persona psychology
| Scenario | Effect, size | Recommendation |
|---|---|---|
| Employee knows HR can read notes and that each read is recorded | Medium. Honest notes may get shorter. The form says it plainly | Accept; the wording is the mitigation |
| A reply cannot be edited or taken back (counsel Q5 open) | Medium. One bad reply is final | Open for counsel. Ticket |
| HR "Not checked in yet" list turns into a blacklist | Medium. Mitigated: names only, no export, no remind button | Accept; watch |
| The 7-day nudge reaches a manager as "{n} notes have waited 7 days" | Low. Count only; nobody else sees it | Accept |
| "Needs help" is the person's own word and changes nothing | Low. Good | Accept |
| Manager-written words about a person are now a record | High if used later in a disciplinary case | `⚠ COMPLIANCE`: counsel, via Surbhi. Not a blocker for dev |
| Retention: nothing purges performance records after exit plus 6 months | Medium. Written down as accepted 13 Dec | Name an owner and a date for the retention slice |

## 4. First bell per tenant, and what tenants must be told

I could **not** read any tenant's rhythm or goals plan, so treat rows as the rule, not as a check. Every Company is blank today, and blank counts as Monthly (spec AC-26; DevOps section 5).

| Tenant | Rhythm | First bell |
|---|---|---|
| Any tenant with goals on, Monthly (the default; also Quarterly, since Q4 starts 1 Jan) | Monthly | **Fri 1 Jan 2027, about 07:15 to 07:19** (scheduler tick; timezone not checked). Window is 1 to 3 Jan; after that there is no catch-up until 1 Feb |
| A company that sets Weekly before deploy | Weekly | **Mon 21 Dec**, if main deploys first; otherwise the Monday after |
| Dev | Monthly | 1 Jan 2027 unless a dev Company is set to Weekly (a dev data change, Surbhi's word) |
| Demo (scheduler off by decision) | any | None |
| DTC, Grace, Minda: whether goals is on and how many people have open goals | **Not checked** | Ask for a read-only count per site |

Note that 1 Jan is a public holiday and 2 to 3 Jan is a weekend, so **the first bell lands on the worst possible days.** Many store staff will not see it until Monday 4 Jan. The Home card still shows "Check in" then, so it is not lost, but the first-cycle numbers will be lower.

**Tell tenants before main** (one short release note, from OPS-24):
1. Everyone with an open goal gets one bell on the first morning, whatever the date; HR can change the rhythm in Org Settings first.
2. What HR can and cannot do: read names, dates and days waiting; open one history (recorded); never reply or export.
3. Employees see on the form that their manager and HR can read their notes.
4. A reply cannot be edited. The privacy notice should name this (counsel Q5).
5. No old note appears as waiting, and nothing purges notes yet.
6. Bell only, no email.

## 5. Verdict

**Ready with listed gaps** for the push to dev, because every persona's promised need is met or deliberately deferred, every recorded decision is followed in the code and the browser walk, and nothing here lets anyone read notes they should not. **Before main:** (1) run the migrate dry run (AC-79) which nobody has run, (2) rebase on the newest `origin/dev` and let CI pass all six portal parts, (3) tell the tenants as above, (4) note the ALV-669 line, (5) do the usability session (AC-95), which can run on dev. Everything I flagged as "by reading" should be confirmed by the final re-review and security re-check running now.

## Open questions
| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Is the 1 to 3 Jan first bell acceptable, or should HR pick a start date? | Surbhi | Main |
| 2 | May HR read notes and replies, and is an Administrator-only correction enough? | Counsel, via Surbhi | Later disciplinary use only |
| 3 | Which tenants have goals on, and how many employees with open goals have no login? | Surbhi (read-only counts) | Release note wording |

## Assumptions
- `[ASSUMPTION]` The head `684ba3208` holds what I read in the worktree files.
- `[ASSUMPTION]` Tenant rhythms are all blank (Monthly), per the spec and DevOps.

## Kill criteria (carried from the brief)
Stop if after one cycle fewer than a third of due employees checked in, or fewer than a third of check-ins were answered; if managers "Seen" nearly everything; or if counsel says manager comments cannot be shown to HR.

## Subtract pass
Removed from my draft: a request for a CXO figure, a Hindi workstream and a second persona table for a "frontline" role (the employee rows already cover the phone user).

**Videos, 14 Dec 2026:** Surbhi decided to skip the Hinglish and English feature videos for this slice.
