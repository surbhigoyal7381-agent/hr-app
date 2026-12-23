# ALV-768 - PM final review (Longest Break setting)

Tier 1 (pay). I read `00`, `03`, `04`, `05` in this worktree. I did not run code, open a screen or query DTC data. Labels: proven (read in those files), inferred, not checked. I am not a lawyer.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| Employee | A phone tap near a machine scan stops costing a quarter-day. | **Met** | 04 section 1 (DTC day 100%, 0 quarters), M6 portal break 0 (manual check not yet run) |
| Employee | Understands why a day changed. | **Partly** | Reason line is plain (03 round 2). Not seen on a screen (04 section 8). |
| Manager | Form unchanged; adding a 4th punch no longer costs pay. | **Met** | 00 section 5; 04 regression, punch_fix 134 OK |
| HR / payroll | Attendance screen, Salary working and Daily Attendance Workings agree. | **Met** | 05 M1 fixed; 04 four-surfaces test |
| HR / payroll | Can see days where a long real gap was paid in full. | **Not met** | Text only, no mark or filter (05 M2). Accepted by owner. |
| CXO | No new view, none needed. | **Met (nothing owed)** | 00 section 5 |
| System Manager | A setting, default 180, refuses bad values, HR Manager cannot change it. | **Met** | 04 sections 1, 3; permission test B15 |
| System Manager | Knows what a sensible value is. | **Partly** | Help text says "must be more than the break allowance". It does not say 180 is the standard or what to do for split shifts. |

## 2. Owner's decisions followed?

- Setting, not constant, default 3 hours: **followed** (field on the rule set, 180, migrate-proven in 04 section 3).
- Real out-and-back above the limit paid in full, seen only in the reason line: **followed, and honest**. 05 M2 shows it. No mark exists.
- Mis-paired shape under the limit is a separate ticket: **followed**. 05 M3 (double tap plus a scanned lunch inside 3 hours, still charged, 1 red) is the same family. **Check it is written into ALV-772.** 00 section 3 said "every shape"; that is wrong and 03 should not repeat it.
- 7 DTC days repaired by hand: not touched. Whether they move is not checked.
- Not built beyond the ask: no patch, flag or UI. Nothing to remove.

## 3. Scenarios not covered

**Cross-functional**
- Other tenants get 180 silently on migrate (proven, 04 section 3). Only companies with an enabled rule set are affected, and the code comment says that is DTC alone (inferred, 00 section 5). Grace and PPJ unchecked. Size: low.
- Stored days do not change until judged again. The live Salary working report and Reprocess will show new figures for old days (05 m4). No slips exist at DTC, so no money moves today. When payroll starts, a report can differ from the stored Attendance. Size: medium later.
- The 7 other DTC days since 1 Oct with a stored break over 180 minutes: **not looked at** (00 Q4 and 03 "Known gaps": read-only count never run). Some may be real long absences that will now read as paid in full on the next re-judge. Recommend: run the count before main.
- Report Break column versus portal break differ at the shift edges (04 N1, older than this change). Low.
- Saving a rule set between deploy and migrate crashes (04 D1). System Manager only. Being fixed.

**Persona usage bias**
- Nobody will know the setting exists. It sits in a Desk screen only a System Manager can change. HR cannot read it as a rule, only in a reason line (inferred).
- HR works in bulk and will not open each Why line. A long absence now paid in full is invisible in lists (05 M2).
- DTC has early-morning single-scan staff and split or odd shifts (memory notes). Q2 (any real out-and-back over 3 hours) is still unanswered (03).

**Persona psychology**
- Fairness: a person who really left for 4 hours is now paid; honest colleagues who see this may feel it is unfair. A manager may feel overruled. Size: low, hard to see.
- Gaming: a deliberate long absence with two extra scans is now paid. It was already paid on a 2-punch day (05 M2), so no new trick. Inferred small.
- An employee whose day flips after a Reprocess will ask why. The reason line helps, but only if the portal shows it (not checked).

## 4. To tell DTC HR

"A phone tap a few minutes after a machine scan no longer shows as a long break and no longer takes quarters off. The limit is 3 hours. A real gap longer than 3 hours between two punches is also not charged, so check absences by hand."

## 5. Verdict

- **Ready for dev with conditions.** Conditions: the D1 fix is in, the 03 and 00 wording stops claiming "every shape", and M3 is named in ALV-772.
- **Before main:** (a) the read-only count of DTC even-count days with a gap over 180, looked at by the owner; (b) the manual checks M1 to M7 in 04 section 9, which are all "Not run"; (c) CI groups all green (04 says only a list of modules was run, not the full suite).

## Recommendations (yes or no for the owner)

1. Run the read-only count on DTC production before main? Yes.
2. Tell DTC HR the two sentences in section 4 when this goes live? Yes.
3. Add one line to the help text: "Standard is 180. Raise it if a real break can be longer"? Yes, tiny.
4. Log "HR cannot list days where a long gap was paid in full" as a separate ticket, not built now? Yes.

## Open questions
- Owner: any real DTC role with an out-and-back over 3 hours (Q2)? Blocks setting the default for DTC with confidence.
- Owner: yes to the production count? Blocks main.

## Assumptions
- [ASSUMPTION] DTC is the only company with an enabled rule set.
- [ASSUMPTION] No scheduled job re-judges stored days (00 section 1, inferred).

## Kill criteria
Stop if the count finds real people with long out-and-backs who would now be paid in full.
