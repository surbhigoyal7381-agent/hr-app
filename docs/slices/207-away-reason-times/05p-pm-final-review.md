# Slice 207 (ALV-789): PM final review

25 Dec 2026. Head `20d1cbd4`. Local only, nothing pushed. Tier 1.

## Verdict: ready with listed gaps

Good to test on dev. Before production the owner should decide the same-day gap and F4.

**Not met: a person who sends On Duty on the same day is not asked for times.** Times are also not asked for a future Training day filed on Desk, and cannot be sent for several days at once.

**No product brief, no `01c` security and privacy requirements and no functional spec exist.** This came as a direct request. I judged it against the owner's words, the 14 decisions and the approved prototype.

**The tester's "1,342 passed" is for head `2505c2a2`, not for this head.** The last round of fixes (file box label, lost connection, changing the reason, error log) came after it. I read three of them in the code. No review or test report covers them.

How I checked: I read the slice files, the prototype and the code paths named below. I ran nothing (no shell, no bench, no phone). "Proven" means read in code or in a named test. "Inferred" means it follows from the code.

## The same-day gap, in one example (made-up person)

Meera visits a client on Thursday. There is no scanner there.

1. Thursday 7 PM, on her phone, she opens today and picks "On Duty". The day is not marked Absent yet.
2. No time boxes appear. She writes "client visit" and sends.
3. The server takes it with no times (`_no_time_on_no_punch_day` holds the four reasons to times only on a day already marked Absent).
4. HR approves. The day becomes Present with 0 hours.
5. At a company with a pay rule set the day stays Held.

Had she waited until the day showed Absent, both times would have been required. Steps 1 to 4: proven by reading (`acAtMode`, `punch_fix.py:1214-1239`, `raise_correction` allows today). Step 5: inferred, as in the impact analysis. Not run.

Decision 1 says "on a one-day request on a no-scan Absent day", so the build follows it. I could not find this consequence put to her in plain words.

| Who | Before this slice | After |
|---|---|---|
| Meera, sends next day | no time boxes, day ends Held | types both times, day Present with hours |
| Meera, sends same day | day ends Held | **same as before** |
| Arjun (manager) | status only | can add both times, one day at a time |
| Priya (HR) | approves a status | sees typed times and the result before approving |

## 1. Persona needs

| Persona | Need | Result | Evidence |
|---|---|---|---|
| Employee | Both times on a no-scan Absent day | Met | `acAtRender`; tester QA file, round 3 |
| Employee | Times on a day not yet marked | **Not met** | example above |
| Employee | Told when a manager adds times | Met (needs a login) | Q41, Q42 |
| Employee | Say it is wrong | Partly: corrected request loses Work From Home (R11) | `punch_fix.py:1835` |
| Employee, phone only | Works on a real phone | Not checked | host DOM tests only |
| Manager | Add both times for a direct report | Met | Q41 to Q45, DOM tests |
| Manager | A team's training or a week, with hours | **Not met** (decisions 4 and 5) | form shows "No times for several days" |
| Manager, approving | See both times | Partly: first time only, at companies with a manager rule (R9) | `attendance_levels.py:802` |
| HR Manager | See typed times before approving | Met | existing card, `final_status` |
| HR Manager | Enter times on Desk | Met | 04 round 3, Q38, Q47 |
| HR Manager | Portal form, or many people at once | Not met (known gap, not promised) | no such screen |
| CXO | Work From Home days still counted | Partly (R11) | `final_status` |

## 2. Owner's words and the 14 decisions

| Owner's words | Followed | Note |
|---|---|---|
| 1. All four "need to enter time" | **Partly** | Required only on a day already marked Absent with no scan |
| 2. "Allow timing in all these cases" | **Partly** | Not on unmarked days, several days, or bulk send |
| 2. "Manager does it on their behalf" | Yes, one day | Server still lets the bulk and direct-call door send none |
| 2. "Same as absence regularization" | Yes | Same checks, card, approval, correction, no overtime |
| 3. Approach and design | Yes, with differences | 04 list; 12 to 14 are her decisions, the others still need her yes |
| 4. Reason required | Yes | page and server, Q32, Q47 |
| 5. Proof if either switch is on | Yes | Q35 to Q40; own request only |
| 6. Told at once, both times | Yes | Q41; no notice if the person has no login |

**No decision was broken.** 2 to 9, 12 and 14 are followed (read; 6 and 9 also tested). Four need a note:
- **1** followed as written, with the gap above.
- **10** followed on approval. A "Not right" correction ends as Present.
- **11** follows the same code as a missed punch. No test for late marks.
- **13** not built, as agreed. I found no sign the read-only count was done.

Prototype differences: I recommend accepting 1 to 11 and 16 to 18. Item 15 is the label rule she approved.

## 3. Scenarios nothing covers (most important first)

| # | Scenario | Effect and size | Label | Do |
|---|---|---|---|---|
| | **Persona usage** | | | |
| 1 | Field staff send the same evening | No times, day held. Likely common | proven by reading | fix before production |
| 2 | Field or sales staff send one request a day | Each counts against the company's monthly limit (`held_day.py:346`). After the limit, refused; HR must file. Large where a limit is set | proven by reading; tenant limits not checked | read DTC and Grace settings before production |
| | **Persona psychology** | | | |
| 3 | Meera honestly types 9:45 on a 9:00 shift | Late red mark. A person typing 9:00 gets none. The form does not warn her. Rewards typing the shift start | mark proven by reading; gaming inferred | keep the rule; tell staff; add one test |
| 4 | Arjun types Meera's arrival from memory | A guess can give her a red mark. The notice gives times but not the mark | inferred | accept; HR checks the card's result |
| | **Cross-functional** | | | |
| 5 | Field technician works until 9 PM and types it | No overtime, no night green. Nothing on the form says so. Pay dispute | proven (`payroll_rules.py:836, 1107`) | tell HR and staff before release |
| 6 | Company-wide training, 30 people, no scanner | 30 separate requests, or HR Desk entry one by one. Bulk send gives Held days | proven (bulk sends no times) | log a ticket |
| 7 | Priya changes Arjun's times and approves | One person sets and approves hours; Meera's notice shows the old times (F4) | proven by reading | fix before production |
| 8 | Manager changes or person leaves while a request waits | Who sees it, and whether the notice still makes sense | not checked | one walk-through on dev |

## 4. Open questions for the owner

| Question | My one-line recommendation |
|---|---|
| **New: same-day request** | Do not accept the four reasons with no times on an unmarked day; say "Send this tomorrow, with both times." Times cannot be written before the day is marked (`apply` needs the day's row) |
| Manager proof | Keep as is (no proof); the manager's name, the reason, HR's approval and the notice are enough for now |
| F4, HR edits then approves | Block the edit of times on a manager's request; HR declines and it is sent again |
| R9, one time on approval row | Fix before production if any tenant uses a manager approval rule; otherwise a ticket |
| R10, night shift before load | Accept; it corrects itself and stores nothing wrong |
| R11, Work From Home label lost | Accept for release, log a ticket |
| Prototype differences | Accept |
| Counsel on self-typed times | Ask before production: is a typed time, approved by HR, enough as a working-time record? |

## Kill criteria

Stop and rethink if, in the first month on dev or production, many approved requests of these four reasons still carry no times, or HR keeps declining typed times as not believable.

## Assumptions

- [ASSUMPTION] Staff often file for away work on the same day. I have no data on this.
- [ASSUMPTION] "All need to enter time" means every one-day request, not only Absent days. Only the owner can confirm.
