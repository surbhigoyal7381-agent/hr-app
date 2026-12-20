---
slice: 189-joiner-joined-handover (ALV-733)
artifact: 05p-pm-final-review
author: hrms-product-manager (final-review mode)
date: 2026-12-20
risk tier: 1
---

# Slice 189: PM final review

**What I read:** brief, UX design, spec (ACs 1 to 147), impact analysis with every "Her decision" section, counsel answers, implementation notes (fix rounds 1 to 3), architect review, security review, DevOps §5, test report, privacy notice draft. Code read, not run: `joiner_joined.py`, `joiner_housekeeping.py`, `employee_document_retention.py`, `portal.js` (the Joined, cancel-password and Hide paths). Branch `slice/189-joiner-joined-handover`, head `0b330034`. I ran no bench, so every test result below is the engineer's, tester's or reviewer's, not mine.

## Not met, and not ready for main (read this first)

1. **Nobody independent has checked fix rounds 1 to 3. (Process, not met.)** The only test report (`04-test-report.md`) still says **FAIL** and was written before any fix. The architect's SHIP and DevOps's READY were given at `efe5e66f`; round 3 came after. Round 3 closed security's last P1 (F10: four HR doors ignored branch scope) and the arrived-record rule, and no one outside the engineer has re-read it. Proven by file dates and verdict lines. Cheapest cure: a diff-only re-check of round 3 by security and the tester.
2. **The privacy notice is not usable yet. (Not met for main.)** Security found about ten lines in the draft that are now untrue (deletion ships off; R1; "and the Payroll team"). The draft was not changed after that. Counsel has not seen the built C2 wording ("72 hours ... 6 hours"). Neither blocks dev. Both block any real tenant.
3. **Switch-on blockers are open on real tenants** (DevOps §5): dry-run counts, company-scope count, Q5 clash check, "Prefer not to say", restore is broken (ALV-720), no migrate rehearsal for 187 plus 189. Deletion is OFF, so this blocks switch-on, not dev.
4. **Prototype deviations are not recorded as approved**: Desk "Joining" menu grouping, "they/their" wording, "for this period" in the payroll warning, 14-day "Joining soon", first day is today only. The architect says "tell her". I found no yes from her in the docs.

## 1. Persona needs

| Persona | Need (her words) | State | Evidence |
|---|---|---|---|
| HR Manager | Enter date, manager, CV, offer letter (mandatory), interview documents (optional) before the sign-in | **Met** | `REQUIRED_HR_FILES = ("CV","Offer letter")`, `what_is_missing_to_make_the_sign_in` (`joiner_joined.py:68,570`); tests in 03 |
| HR Manager | Told about exceptions; can fix a mistake | **Met** | rows for failed copy, not-here-yet, arrived-no-form; `undo_the_press` (7 days); `TestUndoLeavesNothingBehind` |
| HR Manager | Not left with a silent dead record | **Partly** | An arrived row with no Employee is now kept for ever, with **one** bell message at day 90 to whoever issued the invite (`joiner_housekeeping.py:420-455`). No second prompt. If the inviter is blank, nothing is sent, and no one is told. |
| Reporting manager | "Joining soon" list and a Joined button that makes the Employee, today's date, copies documents, links records | **Met** | `joined()` `:292`; one transaction; press lock; duplicate guard; rehire path (`TestARehireIsNotStuck`) |
| Reporting manager | Cancel a wrong-number password (counsel C2) | **Met** | `cancel_password_now` `:480`, button `portal.js:12362`, both deadlines on screen `:12294` |
| Joiner | Welcome card on Home, at least a week, can switch off | **Partly** | Card and Hide exist (`_welcome` `:992`, `hide_welcome` `:512`). The week counts from the joining date (the press day, her D7), not from the first sign-in. If the manager sends the password on day 3 the joiner sees 4 days. Her D7 allows it; her first sentence ("at least a week") does not guarantee it. |
| Joiner | Sees own CV and offer letter (counsel C8a) | **Met** | `person_may_see`, tests in 03 |
| Payroll | Told, with a task | **Met as designed** | One shared task row with the HR Managers (her design yes), amber warning when slips exist. A tenant with a separate payroll role needs a key set by hand. Anyone can tick Done and it closes for all; no undo. |
| Leadership | Told | **Met as designed** | One line "N joined this week", own company, not counted, not on the bell (`_leadership_line` `:946`). That is passive on purpose. It does not fit "people must actually notice". She accepted the design. |
| CXO | Sees all companies | **Partly** | The Leadership line reads `me.company` only (`:953`). A CXO who looks across companies sees one company's arrivals. Proven by read; whether a CXO holds an Employee record on each tenant is not checked. |
| System Manager | Turns deletion on per company | **Met in code, not ready in practice** | Two fields at permission level 1; steps in 03; dry-run script exists; no one has run it on a real tenant |

## 2. Spec and decisions followed

All ACs 1 to 147 are traced in `04-test-report.md` and `02` §traceability. Test results are the engineer's, plus the architect's runs at `efe5e66f`. Round 3's tests are the engineer's own.

| Her decision | Followed? | Evidence |
|---|---|---|
| Deletion ships OFF; System Manager sets it per company | **Yes** | No code writes `keep_months` (grep of app `.py`; architect and DevOps agree); `_types()` needs name, HR only, number and start; AC-132, 134 |
| Welcome card for every new employee | **Yes** | `_welcome` keys on `date_of_joining` alone |
| AC-67 Desk-form hiding left out | **Yes**, recorded as a known gap | `00` "after the test pass". File open paths do refuse. Non-HR may see that a document row exists. |
| R1 accepted (manager signs in first) | **Yes** | Recorded; the notice must say "your manager must never sign in as you" |
| Audit rows 5 years after exit, or after the joiner record closes | **Yes in code, inert until a clock is set** | `AUDIT_YEARS = 5` (`retention.py:40`); AC-137, 141. The C9 pass waits on the same clock as C3, so it also ships off. Her words were a retention date, not a switch; she should know both are off together. |
| Slice 187 goes with 189 | **Nothing to follow in code** | Release step; its index effect on migrate is not checked (DevOps) |
| Interview notes 12 months; manager cancel button | **Yes** | 12 is the recommended number a System Manager types; button above |
| Arrived record never erased at 90 days; HR reminded once | **Yes** | AC-142 to 145; `TestAnArrivedRecordIsRemindedNotErased` (5 tests, break-tested by the engineer) |

Built but not specced: "they/their", the Desk Joining menu. Specced but not built: the Desk half of AC-67 (her call). Built differently: first day today only (her earlier D12).

## 3. Scenarios no test, spec line or review covers

**Cross-functional impact**

| Scenario | Effect, size | Label | Recommend |
|---|---|---|---|
| Manager pressed, HR never finishes: typed details, gender, date of birth, CV, offer letter stay with no end | Personal data kept with no clock; counsel said "never indefinite". Medium | proven | Accept for dev. Before main, one more reminder or a count on HR's Home. Her call. |
| Inviter has left or is disabled when day 90 arrives | The one reminder reaches nobody; row stays; nobody is told | inferred (`:442` skips a blank inviter; a disabled user is not checked) | Log a ticket: send to the company's HR Managers if the inviter is gone |
| Employee marked Left with no relieving date | Kept for ever and counted in a log line. Nobody owns filling the date | proven (design choice) | Log a ticket: a Home row for HR, before switch-on |
| Payroll month already closed, manager unaware | Money gap; only HR's row warns | proven | Accept (her payroll decision) |
| Reporting manager changes or leaves before the date | Row follows the Employee's manager | inferred from brief; not retested after round 3 | Accept |
| Slice 187 plus 189 on main together | Migrate adds an index and new fields on every tenant | not checked | DevOps rehearsal before main |

**Persona usage bias**

| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| Hindi-first frontline joiner | Welcome, sign-in line and the legal cancel text are English only | proven (ALV-462) | Accept; the deadline text is the one that matters. Ask counsel if English is enough |
| Joiner has no smartphone, or signs in late | Never sees the card, or sees under 7 days | inferred | Accept; HR says it aloud |
| HR enters ten joiners in a bulk week | One file at a time, per person | inferred | Accept |
| Payroll person ticks Done without doing it | Nothing checks it | proven | Accept |
| CXO who looks once a month | Leadership line is a week long; a CXO sees only one company | proven | Log a ticket if CXOs are in scope |

**Persona psychology**

| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| Manager reads "72 hours ... 6 hours CERT-In" on a sheet they open on day one | May frighten them off pressing Joined, or make them cancel by reflex and lock the joiner out | inferred | Fix before main: counsel confirms the wording; test it with two real managers |
| Joiner learns their manager held their password and could read their offer letter (R1) | Trust loss if found out. Pay is in the offer | inferred | Notice must say it plainly. Accepted by her |
| HR feels blamed by "the record is not finished" at day 90 | Mild. The text names no person | inferred | Accept |
| Anyone can tick Payroll Done for all | Someone ticks to clear the badge | inferred | Accept |
| Leadership sees names of joiners | Allowed by counsel C5 if the notice says so | proven | Notice line "and Leadership" |

## 4. Verdict

**Ready with notes: for the push to dev only. Not ready for main or for switch-on.** Every persona's main outcome works, all eight of her later decisions were followed, and deletion is off. But the last independent word on tests is still FAIL and round 3 has not been re-read by anyone but its author. I recommend a diff-only re-check of round 3 (security and tester) before she says push. She decides.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| Does she accept the five prototype deviations in §0 item 4? | Surbhi | Final go-ahead |
| Day-90 prompt: one reminder enough, or a second one or an HR count? | Surbhi | Main |
| Does a CXO need arrivals across companies? | Surbhi | Nothing yet |
| Counsel confirms the C2 wording and the notice | Surbhi with counsel | Main, switch-on |

## Assumptions

- [ASSUMPTION] Test results quoted from 03, 04 and 05 are accurate; I ran none.
- [ASSUMPTION] A disabled inviter would not see a bell message. Not checked.
- [ASSUMPTION] Kano and demand are unchanged: one source (her request), proxy class.

---

**Correction by the coordinator (20 Dec 2026):** point 2 above says the privacy notice draft
was not changed after security's re-verification. That is wrong. Commit 8b4194ea (on this
branch, before head 0b330034) changed all ten lines to security's true wording, in English and
Hindi. What still stands: counsel has not seen the corrected draft or the built "72 hours / 6
hours" wording, and the Hindi needs a native reader. Point 1 is being acted on: security and
the test engineer are re-checking fix round 3 now.
