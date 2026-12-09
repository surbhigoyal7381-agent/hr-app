---
slice: 101-attendance-report-export
artifact: 05p-pm-final-review
author: hrms-product-manager (final-review mode, /slice-build step 5c)
date: 2026-12-09
risk tier: 1
read: worktree /Users/mac/hr-app/.claude/worktrees/attendance-export (HEAD fa3b93cd per the notes; I had no shell, so I did not run git or check how far behind dev it is), plus the slice documents
status: recommendation. Surbhi decides.
---

Labels: **proven** (I read the line this session), **inferred**, **not checked**.

## Bad news first

**1. Half of what Surbhi asked for on 8 Dec is NOT in this slice.** Her second message asked for a held-days filter in the Attendance report and a branch group-by and filter, for HR Manager and System Manager. What shipped:

| Her ask | In this slice? | Evidence |
|---|---|---|
| Export, as per the applied filters and group by (CSV) | **Yes** | `attendance_export.py`; 16-column file |
| Branch **filter** | Already existed before this slice; unchanged except the stuck-box fix (ALV-619) | `portal.js` `trBar`, lines 18781-18785 (proven) |
| Branch **group-by** | **No.** Group by offers only Person and Date | `portal.js:18787-18792` (proven) |
| **Held-days filter** for HR | **No.** The Held chip is still the manager's own, fed by `hdl.data`. The export refuses `only=held` | `portal.js:18829-18834` (proven); spec AC-22 |

Surbhi chose this herself at the brief gate (`00-decisions.md`, decision 1: "export first; held filter and branch group-by move to slice 101"). So it is not a miss by the build. **But two things have gone wrong since:**
- That "slice 101" is now **this** slice, after today's renumbering. The follow-up has no home. Spec lines 85, 573, 574, 600 and 678 still say "slice 101" for the work that is not here.
- The folder is called "export-and-**filters**". There is no new filter in it. Anyone reading the name will think the held filter shipped.

**Recommendation:** open the held-days filter and branch group-by as their own slice (say 102) and fix the five spec lines. Her stated need is real: HR wants held days before payroll. Today the only route is to download the whole month and filter the Status column for "Held" in Excel. That is more personal data in a file than the need requires, so the missing filter works against the minimum-data rule.

**2. "HR can filter Held in Excel" was never proved.** The brief's stand-in for the held filter rests on Held rows reaching the file. The only Held test pushes a hand-made dictionary through the file writer (`test_attendance_export.py:627-634`, proven). **No test seeds a real submitted Held Attendance row and follows it through `team_days` into the CSV** (grep of the test files, proven). The spec lists it as an `[ASSUMPTION]`, read from `held_day.py`. I think it is true (`team_days` reads every submitted Attendance row and returns `r.status`, line 2563), but that is inferred. One test closes it. **Fix now.**

**3. Nobody has looked at this screen in a browser, or opened the file in Excel.** Phone layout, 200% zoom, contrast, Hindi names in Excel, and what Excel does with a leading-zero payroll number are all unchecked (proven: all four documents say so). The two feature videos do not exist.

## 1. Persona needs

| Persona | Need promised | Result | Evidence |
|---|---|---|---|
| **Central HR Manager** | Download exactly the filtered days, sorted, never clipped, count on the button equals rows | **Met in tests, not in a browser** | 10 filter states x 2 sort orders, each hand-derived; 2,116 rows in 0.2-0.3 s (tester's figures, re-run green by the reviewer). Nothing larger than 2,116 rows has ever been exported; DTC's worst case is 34,000-46,000 (**not checked**) |
| **Central HR Manager** | Held filter, branch group-by (her words) | **Not met** | Bad news 1 |
| **Store / branch HR** (HR User + Branch permission) | Own store's file only, no person without a branch | **Met** | `test_a_store_hr_login_gets_their_own_store_only_AC9_AC10`; real submitted rows, every test starts with a non-empty control (security review, proven). Her added HR User decision is honoured: `_export_standing` allows `HR Manager`, `HR User`, `System Manager` (`attendance_correction.py:332`, proven) |
| **Store HR on a phone** | Button shown, full width (Option A) | **Partly met** | Drawn and DOM-tested; never seen. A CSV on a shared handset with no spreadsheet app is an accepted risk (R1) |
| **CXO** | Brief: no change, they want one number, not a file | **Met as briefed; see precision below** | brief §8 |
| **Employee** | No change to their screen | **Met** | nothing added to their views |
| **Line manager** | No download; and the payroll number must not reach them | **Met** | `test_the_two_new_columns_go_to_exporters_only_D4`, break-tested |

**Precision on the CXO, because the question's premise is slightly off.** In this repo the CXO *is* the System Manager: `access.py:241` reads "System Manager (treated as CXO for now) and Administrator: every company" (proven). That login passes all three gates and **gets the widest file, every company, logged**. It is not refused. The login that is refused ("central") is an **HR Manager or HR User with no Company User Permission and no active Employee record to fall back on** (`permitted_companies`, `access.py:249-260`, proven). So:
- A CXO who is a System Manager: allowed, widest file. Right per the brief; the risk runs the other way (the person with least need holds the biggest file). It is logged, which is the control.
- A founder who holds HR Manager but not System Manager, with no Employee record: refused, sees the whole team screen, no button. That is Surbhi's own decision (Q-5) and the sentence explains it. **Not a gap, but she should know it can happen to a founder.** Whether any real CXO login at DTC, Grace or AAHR looks like this: **not checked** (release gate G-R9).

## 2. Spec and decisions followed

| Decision | Honoured? | Evidence |
|---|---|---|
| Export first, CSV with BOM | Yes | one BOM, tested (B12) |
| HR Manager + System Manager + **HR User** | Yes | line 332 |
| Button on phones (A) | Yes in the DOM | CSS media rule; unseen |
| Login not limited to a company refused, her words | Yes | AC-78, AC-82; refused before `team_days` runs (B5) |
| Both ID columns | Yes | 16 columns; swap break-tested (B3) |
| "Left early" kept, honest wording | Yes, verbatim | `portal.js:18929`; `hi.csv` |
| No audit row for rate refusals | Yes | 11th call: 429, still 10 rows |
| "N days on this page" headings | Yes | AC-74, built after Q-11 |
| AC-23 second sentence and AC-70 pin retired | Yes, not built | spec line 663 |
| Shipped Branch wording | Yes | Q-17; prototype v3 matches |
| No Try again after the rate refusal | Yes | 60 JS checks; break-tested |

**Differences left over:** (a) AC-73 customer paragraph was written by the same engineer who wrote the requirements and **has had no independent read**. I did not read it. (b) The spec still carries four server sentences the product does not say and one wrong table row (reviewer D-1, D-2). (c) After the rate refusal the ordinary Download button stays on, above a line that says wait. The agreed drawing does the same (reviewer O-1). Surbhi's reason for removing Try again applies to that button too. Her call, "leave it" is a fine answer. (d) The AC-55 sentence promises "Your filters are kept"; I did not trace that claim in the code (**not checked**).

## 3. Scenarios nothing covers

### Cross-functional impact

| Scenario | Effect, size | Label | Call |
|---|---|---|---|
| A real Held day never driven through to the file (above) | If `team_days` drops them, the Held workaround is empty and nobody finds out until month end. M | inferred | **Fix now:** one test |
| HR downloads Monday, a held day is released Tuesday, the file is forwarded Wednesday | A store head acts on a stale "Held". The timestamp in the name is the only guard (CF-5). M | proven (design) | Accept; say it in the training line |
| The 11th store at month end (DTC has more stores than 10 downloads allow) | HR is stopped mid-job. The cheap way round is one big file, then filter in Excel: more data in one file. M | inferred | Ask Surbhi: is 10 per 10 minutes right for DTC's real store count? **Count the stores first** |
| Payroll joins on Employee number; Excel drops leading zeros on double-click | Rows fail to match. The file says it is known and not fixed. M | proven (spec 6.4) | Log a ticket; the Record ID is the safe key |
| Desk export (Payroll team) remains an unlogged second door | A person refused here uses it instead. M | proven (R6) | Accepted by Surbhi 7 Dec |

### Persona usage bias

| Scenario | Effect | Label | Call |
|---|---|---|---|
| Store HR with 14 stores wants "held by branch" and gets Person and Date only | Downloads, sorts in Excel, pastes into WhatsApp. The feature she asked for is replaced by exactly the habit the slice was meant to shorten | inferred | New slice (bad news 1) |
| HR on a phone, no spreadsheet app | Useless file and a copy on a shared handset | proven (R1) | Accepted; **watch the first month of audit rows** for phone-only downloaders |
| HR reads the honesty line once, then never again | It is three lines of grey text under the chips (Q-18 still open). People stop reading a line that never changes | inferred | The "Left early" sentence needs a better home (below) |
| Manager with 40 reports asks HR for a list | HR becomes the bottleneck; the file is the workaround for a manager-side view that does not exist | inferred | Accept; named in the brief |

### Persona psychology

| Scenario | Effect | Label | Call |
|---|---|---|---|
| **Refused: "not limited to a company. Ask your administrator."** | In a small company the administrator may be the same HR person, who cannot fix it. The sentence says what is wrong, not who does what. The likely outcome is a quiet move to the Desk export or a screenshot, which is less logged. M | inferred | Ask Surbhi whether the sentence should name the fix ("an administrator can set your company in User Permissions") |
| **Refused at the 11th download, no button, no wait time** | It reads as broken. She chose no countdown knowingly, since the server sends none. The sentence does say "wait a few minutes" (`attendance_export.py:60`, proven). S | proven | Accept |
| **"No" in Left early** | See the next section. This is the one that can mislead. | proven (code) | Surbhi to decide |
| A 16-column file with names, branches and punch times feels like a spreadsheet, so HR emails it | The safety line "Share it only with people who need it" shows after the download, once. A file looks the same whether it came from a locked system or a drive | inferred | Accept (R1). The audit row is the control; the line is a reminder |
| A store head reads "Held" or "No clock-out" as blame | Neutral words, no totals, no ranking, no colour (AC-36, 37, 40) | proven | Covered |
| Employee learns their attendance sits in HR spreadsheets | No notice built. Counsel unanswered. Dated, not blocking build | proven | Accept for build; **blocks nothing, but ask counsel before a customer is told "no notice needed"** |

## 4. The "Left early" sentence: would a customer understand?

The sentence (proven, `portal.js:18929`): *"Late in" and "Left early" each allow grace minutes, set separately. "Left early" is only marked on shifts set up to track it — where it is not, the column reads "No" for everyone.*

**It is true, and it is the right thing to say. I do not think it is enough.** Four reasons:
1. **It lives on the screen, not in the file.** The file may carry no title rows (SEC-12). The moment HR forwards the CSV to a store head, the warning is gone and the column says "No" next to someone who left two hours early. That is a wrong answer in a column that looks authoritative. (proven by the file contract, spec 6.4)
2. **"Set up to track it" names no setting.** An HR person at DTC cannot tell from this sentence which of her shifts are tracked, or where to look. In the product the switch is "Enable early exit marking" on the Shift Type. The sentence does not give her that.
3. **"Where it is not" is ambiguous when shifts are mixed.** Some rows are real "No", some are "not tracked". The file cannot tell them apart.
4. **We have not checked whether any DTC shift ticks it** (release gate). If none do, the column is "No" for every row, forever, and is worse than absent.

The design itself already has a better answer for a similar case: Late in and Left early are **left empty when there was no punch**, because "neither can be known". A "No" that means "not tracked" is the same unknowable case. **Recommendation, for Surbhi:** (a) check DTC's shifts before release; (b) if the build can tell whether the day's shift tracks early exit, write an empty cell instead of "No" on shifts that do not (**not checked** whether `team_days` carries that fact; an engineer would need to look); (c) failing that, name the setting in the sentence and repeat one short line in the "Downloaded" message, which stays on screen after the click. This is her decision. I would not build any of it without her yes.

## 5. Verdict

**Ready with listed gaps.** The export does what the brief promised and the controls are structural, but the held-days filter and branch group-by Surbhi asked for are not here, no human has seen the screen or the file, and the "Left early" column can say "No" where the truth is "not tracked".

**Before main (not before dev):** one browser pass (phone, 200% zoom, contrast); open the sample file in Excel; one real Held row test; DTC checks G-R1, G-R2, G-R9, G-R10, early-exit marking; a 15,000-row timing run; an independent read of the customer paragraph; Hindi read by a person; the rebase and the migrate-before-code order from DevOps.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Open the held filter and branch group-by as slice 102? Rename this folder, or leave "and-filters"? | Surbhi | Her original ask; the spec's five "slice 101" lines |
| 2 | "Left early": blank instead of "No" on shifts that do not track it, or sentence plus Done line? | Surbhi, then engineer | The one honest column |
| 3 | Does DTC tick early-exit marking on any shift? | Surbhi / DTC admin | Whether the column is worth shipping |
| 4 | Is 10 downloads per 10 minutes enough for DTC's store count? | Surbhi | Month-end use |
| 5 | Should the refused-login sentence say who fixes it? | Surbhi, designer | Quiet workarounds |

## Assumptions

- `[ASSUMPTION]` Held rows reach the file (inferred; untested end to end).
- `[ASSUMPTION]` The CXO persona is the System Manager (the code's own comment, `access.py:241`).
- `[ASSUMPTION]` No git command was run by me; the "HEAD fa3b93cd" is the engineer's and the reviewer's statement.

## Subtract pass

I removed nothing from the slice. From this review I cut a suggestion for a download-history screen and a note on the line-feed formula case (P4, already ruled on by security and the reviewer).
