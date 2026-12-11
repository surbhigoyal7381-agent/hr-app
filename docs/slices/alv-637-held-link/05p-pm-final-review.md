# ALV-637 + ALV-638 - PM final review (9 Dec 2026)

Read: worktree `.claude/worktrees/alv-637`, branch `slice/alv-637-held-link`; docs 00, 03, 05, 06 and `held_team.py:42-68`. I did not re-run any test or open a browser. There is no brief or spec; her request and nine decisions on 9 Dec are the spec. Labels: proven = read in code or docs; inferred = reasoned.

## 1. Persona needs
| Persona | Need | Verdict | Evidence |
|---|---|---|---|
| Store manager (phone, DTC) | One link opens their team's held days in the portal, no download | **Partly met** | Opens Whole team > Held (DOM test, 14 checks). Real phone, real sign-in over HTTP: **not checked** by anyone (05, 06). Nobody sends the link to managers yet (no bell, ALV-639) |
| HR / payroll team | Managers fix in the system, so HR stops chasing downloads | **Partly met** | Fix goes through the unchanged 086 path to HR. But HR has to hand out the link by hand, and nothing shows HR who has not opened it |
| Owner / CXO | Nothing new needed | **Met (neutral)** | No company-wide list by decision; "Nobody reports to you" if they have no reports (`held_team.py:64-68`) |
| Employee whose day is held | Day gets fixed sooner | **Not changed** | No screen for them. Gain only if managers act |

## 2. Request and decisions followed
All nine followed (05 table, plus 03): link opens Whole team > Held; sign-in keeps the link for portal users only; feature off gives the plain empty view; HR/CXO get no company list; ALV-638 closed in its own commit `2fe1c863e`; address stripped; no bell; `hrms-employee-next` untouched. Nothing built that was not asked. Built differently: none found. Not yet proven: the link on a real phone.

## 3. Scenarios not covered
**Cross-functional**
| Scenario | Effect | Call |
|---|---|---|
| Manager of a manager: only DIRECT reports show (`_reports_to(deep=False)`). A store's days held under a store manager who left, or under an area manager, never appear for the person who now has the link | Held days nobody sees; pay stays held (inferred, medium) | **ask**: who owns days of leavers' teams at DTC? |
| Manager changed or left mid-flow: list follows the reporting line today; a request already sent stays with HR | Low | out |
| Held days older than 92 days drop off the list (`PERIOD_DAYS`) | A month-end held day could vanish unseen before payroll | **ask** (proven) |
| Company switch off, or `manager_on_behalf_on` off: manager sees "Nobody reports to you" | Wrong message, confusing (analysis R3) | ask: one sentence later |

**Persona usage bias**
| Scenario | Effect | Call |
|---|---|---|
| Link lives in a WhatsApp chat; manager is already signed in on a phone or on a shared store PC | Opens fine; a shared PC shows the previous person's session | ask: confirm store PCs are not shared |
| Manager has a first-use password or joiner status: link dropped, lands on Home | They think the link is broken | out (by design) |
| Link pasted with `#att-record` or extra query: Home opens silently | Low | out |
| Hindi-first / low-literacy: screen is English only (memory: Hindi nothing set) | Existing gap | out |

**Persona psychology**
| Scenario | Effect | Call |
|---|---|---|
| A bare link from HR reads as "chasing" if it is sent daily to the same managers | Managers ignore it | ask: who sends it, how often |
| "Held" with money riding on it: manager who sends a wrong time to clear pay | Existing 086 risk, HR still decides | out |
| Employee fears manager now sees punch gaps on a phone in a store | Same data as the download; not new | out |

## 4. Verdict
**Ready with listed gaps.** The code meets her request and every decision, with a clean security and architect review; the open items are a real-phone check on dev and the two "ask" rows (leavers' teams, 92-day limit). I recommend nothing be built for them now. You decide.

Open questions: (1) leavers' and indirect teams, owner Surbhi, blocks whether DTC held days can be missed; (2) who sends the link and how, owner Surbhi/DTC HR, blocks ALV-639 priority.
Assumption: [ASSUMPTION] store PCs are not shared.
