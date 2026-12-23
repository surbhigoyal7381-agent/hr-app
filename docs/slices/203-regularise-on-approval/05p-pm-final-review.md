# Slice 203 (ALV-770) - PM final review

Branch `slice/alv-770-no-time-request`, HEAD 3cb95c34, on origin/dev 9c4ceb5b. Local only. I recommend; the owner decides. I am not a lawyer.
Read this session: brief, impact analysis, notes rounds 1-5, tester report (round 4), reviewer report, screen text in `portal.js` (:6933-7215, :7323-7424), refusal sentences from the notes. I ran no code and no browser.

## Bad news first

1. **Round 5 has not been tested by anyone but its author.** The tester passed round 4. The reviewer's fixes (night-shift early arrival, shift ending at midnight, range over a day off, "not marked yet", half day) were built after. Their own tests pass (notes), but the tester has not seen them. Inferred risk: medium.
2. **No browser or phone run exists.** Every manual case in the tester's report says "Not run". The people this serves most use a phone.
3. **HR has no portal form for two times.** Only the Desk. So the owner's "HR may enter the two times" works, but only for someone who opens the Desk.
4. **The brief changed shape, and she chose it.** My brief recommended pre-filling shift times. She said "person should state their time". Built as she said. Fine, but it means no one-tap fix for the lazy path.
5. **This refuses things that used to go through, on every tenant, with no setting.** A no-time "Other" or "Marked Absent by Mistake" on a no-scan Absent day is now refused for everyone. She accepted "all tenants". DTC HR must be told (see below).

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| Employee, phone | State when I came in and left, on a day with no scan | Met in code, not on a phone | jsdom tests (10+ checks, payload asserted); no browser run |
| Employee, phone | Plain words when refused | Partly met | Sentences below read well, but they say "press Add missing time" and a person on a phone can only find it if the day panel shows it (F2 fix, proven by reading) |
| Night-shift employee | Times in the right order, early arrival works | Partly met | Round 5 fix, own tests only; tester round 4 proved the basic night case (QA15, 22:05 to 05:55) |
| DTC staff who never scan in (housekeeping, security, one evening scan) | Not made worse | Not met, not designed for | These days are Held (odd scan), not no-scan Absent, so this slice does not touch them (inferred). Their problem is unchanged |
| DTC people with no login | A way to ask | Not met | The form is the employee's own. Someone must raise it for them; the manager route only allows the six 096 reasons with no time. Not checked how many |
| Manager | Bulk fix for a report still works | Met | Slice 096 six reasons through the stamped door: tester M-cases, 44 + 16 + 21 pass |
| Manager | Single-day "Other" for a report | Not met, on purpose | Now refused. Reason: her rule |
| HR | Approve; cannot create a Held 0-hour day by mistake | Met | Refusal at the one approval hook (reviewer, proven by reading) |
| HR | Type the two times for someone | Partly met | Desk only; then the employee confirms or says Not right |
| HR | Warned about the change | Not met | No in-product notice. A handout is needed |
| Payroll | Approved day is Present with real hours, leaves Held list | Met | Test 1; tester H1 (not run on a browser) |
| Payroll | No surprise pay | Met | No green for a typed time (ALV-492), no doubling on typed ends. Weekend-doubling on a real special-day row was reasoned, not run (notes) |
| Owner | Her 4 decisions followed | See section 2 | |

## 2. Brief and decisions followed

| Decision | Followed? | Evidence |
|---|---|---|
| 22 Dec "person should state their time" | Yes | No auto-fill anywhere; two boxes empty |
| 22 Dec "build this fix locally" | Yes | Local only, not pushed |
| 23 Dec close the Desk hole; HR may enter two times | Yes | Stamped manager door only; `_hr_on_a_no_scan_day`; refused at filing and approval, tested R16 |
| 23 Dec times inside the punch window | Yes | `punch_window`; screen and server |
| 23 Dec employee gives both corrected times on Not right | Yes | `confirm(time, time2)`, R10-R13 |
| Brief: no green, held is not a pay cut, no setting, no AI, raiser cannot approve | Yes, with one weak pin | The "raiser cannot approve" test did not fail when its guard was turned off (notes). The guard has its own proof in 087 tests |
| Brief option B (pre-fill) | Replaced by her word | Not a miss |
| Brief: refuse a no-time approval on a no-punch day | Yes | Extended to range, unmarked day, half day |

Built but not in the brief, all from her later answers or the reviewer: HR two-time filing, wider window for short days too, Not right with two times, notice clock fix (`9:05` to `09:05`).

## 3. Scenarios nothing covers

### Cross-functional
| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| DTC runs no payroll from Alvora yet, so the 2 Held days already repaired by her hand changed nothing on a slip | Low now, matters when payroll starts | inferred (memory) | Accept |
| Weekend doubling with a typed two-time day on a real special-day row | A doubled day that someone typed | not checked | Run once before main |
| Overtime from typed times (a person types 09:00 to 22:00) | Overtime on an unproven day | not checked | Ask: do typed times count for overtime? Log ticket |
| An approved On Duty / WFH day with no punches still shows Held | The wider fault, left alone by instruction | proven (notes) | Log ticket; the owner's pay report still looks wrong for these |
| Leaver, transfer or manager change while a request waits | Approver rules unchanged; not tested here | not checked | Accept |
| Day already on a final slip | Approval refused with the slip sentence | proven by reading | Accept |
| Misleading "You already have a request..." when a fix is raised over an approved no-time request | Confusing sentence, small | proven (notes) | Log ticket |
| Register notice for HR-filed two-time change | Not run | not checked | Run before main |
| Range over a weekly off with no Attendance row | Fixed in round 5, untested by the tester | inferred | Tester re-run |

### Usage bias
| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| People type convenient times (exactly 09:00 to 18:00) | The old "free full day" returns, now with a typed time and a reason. No proof needed unless the company's proof setting is on | inferred | Accept; this is her call. Watch the count of such requests per month |
| Managers approve without checking | Approver sees the two times; nothing forces a look | inferred | Accept |
| Employee does not find "Add missing time" | Sees a refusal telling them to press it | inferred | Check on a phone |
| HR works in bulk on the Desk, hits the new refusal for 20 old requests | Annoyance, no data harm | inferred | Tell HR |
| Hindi-first or low-literacy user | All sentences English; long refusal sentences | inferred | Accept; Hindi is not set up anywhere (memory) |
| Time pickers on a phone, 12-hour clocks | `<input type="time">` sends 24-hour; read only | not checked | Phone run |

### Psychology
| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| A refused person feels disbelieved ("HR needs the times") | Moderate. Words say what to do, not why | proven (wording) | Owner to read the table below |
| HR types times for someone, the person says Not right | Feels checked on, but they get to correct it | proven | Accept |
| "Not right" on an approved day still leaves HR's times counting until HR decides | The person sees the day unchanged and may think it was ignored | proven | Add one line of words if the owner agrees |
| A manager whose "Other" is refused feels blocked | Small | proven | Tell managers: ask the employee, or use the six reasons |
| Day panel shows "Paid" for typed times | No suspicion mark. Typed-punch earns no green, shown elsewhere | inferred | Accept |

## 4. Words for the owner's yes/no

| # | Where | Exact words | Yes/no |
|---|---|---|---|
| 1 | Day panel, no scan | "There are no scans on this day. Your shift is 09:00 to 18:00. Did you work? Add when you came in and when you left." | |
| 2 | Two questions | "When did you come in?" / "When did you leave?" | |
| 3 | Window refusal, on screen and server | "09:05 is outside the shift's punch window, which runs 05:00 to 22:00. Enter the time you really came in or left. For a time outside it, ask HR." | |
| 4 | One time sent | "This day has no punches, so it needs two times: when you came in and when you left." | |
| 5 | No-time request refused (employee) | "This day has no punches, so HR needs the times. Open the day, press Add missing time and enter when you came in and when you left. For work away from the office, choose On Duty, Work From Home, Field Work or Training." | |
| 6 | Same, for HR or Desk | "...Add the times the person came in and left, or choose On Duty, Work From Home, Field Work or Training for work away from the office." | |
| 7 | At approval | "This request has no times and the day has no punches, so approving it would leave the day held with no hours. Decline it and ask the employee to open the day, press Add missing time and enter when they came in and left. Then approve that request." | |
| 8 | Day not marked yet | "This day has not been marked yet. You can fix it once it has." | |
| 9 | Not right on two HR times | "HR sent two times, so your own change needs two times: when you came in and when you left. Enter both." | |
| 10 | Same times as HR | "Those are the times that were sent. If they are right, go back and press Confirm." | |
| 11 | Same two times typed | "The two times are the same. Pick when you came in, and when you left." | |
| 12 | Tell HR reasons on a no-scan day | Only Work From Home, On Duty, Field Work, Training | |

Note: #5, #6, #7 are long. Suggest the owner trims them. Wording #7 speaks to HR, not the employee, who may see a "failed" approval only as HR relays it (inferred).

## 5. What DTC HR must be told at go-live

1. A missed-punch request with no times on a day with no scan is no longer accepted. Ask the person to open the day and type both times.
2. On Duty, Work From Home, Field Work and Training still go through with no time, and still show Held in the report if there are no punches (known, not fixed).
3. HR may type two times on the Desk for a person; the person then Confirms or says Not right with both times.
4. Managers: the six slice 096 reasons still work in bulk; a single-day "Other" no longer does.
5. Requests already waiting from before go-live may be refused at approval; decline and ask for times.
6. Typed times earn no green. The day pays as Present with the hours typed.
7. The two December days were already fixed by hand; nothing to redo.
8. People with no login: someone must raise the request for them. Not solved here.

## 6. Verdict

**Ready with conditions for dev.** Everything the owner decided is built as she said it, nothing risky is open, and a push to dev is where the missing browser and phone run and the round 5 re-test can happen safely.

**Before main:**
1. Tester re-runs round 5 and the whole suite (two 088 notice errors are leftover photo data, inferred, shown to pass on a fresh site).
2. One phone run on dev: day panel, two pickers, a refusal, Not right with two boxes, a night shift.
3. The owner says yes/no to the 12 sentences.
4. DTC HR told (section 5).
5. One weekend-doubling run on a special-day row, and a decision on overtime for typed times.
6. Tickets for: Held shown on approved On Duty days, the overlap sentence, no HR portal form for two times, and people with no login.

## Open questions
- Owner: do typed times count for overtime? Blocks: tested overtime path.
- Owner: should HR get a portal form for two times? Blocks: nothing now.
- Owner: are the long refusal sentences acceptable? Blocks: main.

## Assumptions
- [ASSUMPTION] DTC housekeeping and security days are Held (odd scan), not no-scan Absent.
- [ASSUMPTION] The 088 errors are leftover data.
- [ASSUMPTION] Few DTC people lack a login; not counted.

## Kill criteria
Stop if typed-time requests grow sharply with no matching rise in real absences, or if HR reports people stuck unable to raise a fix.
