# Assessment: approval levels for attendance regularization

Date: 14 Dec 2026. Mode: assessment only, not a slice. Tier (usage-discipline): **1** (it decides who may change attendance, and attendance drives pay).
You recommend nothing here is decided. The founder decides.

**What I read, and what I could not.** I had no git command in this run. I read the shared working tree `/Users/mac/hr-app`, **not** `origin/dev`, and I could not run `git rev-list` to say how far behind it is. An earlier note (memory, 4 Dec) says `attendance_correction.py` was identical on dev and main at that time. Treat every line number below as "working tree, possibly stale". I did not find the installed `hrms` app in the checkout, so Frappe's own Attendance Request is **not checked**; points about it are recall.

**Founder decision, 14 Dec 2026:** for DTC, the mode to switch on is **leave approver first, then HR** (mode 2).

**Checked against `origin/dev` afterwards (orchestrator, 14 Dec):** the working tree's `attendance_correction.py` differs from `origin/dev` by about 330 lines, so the line numbers below are stale. On `origin/dev`, these were read and still hold: the manager is `reports_to` (`_manager_user_for`, about line 1904), the module never reads `leave_approver` (0 hits), and `not_yours_yet` (line 2003) is a fallback wait for HR, not a second level. The raiser cannot decide; punch fixes are HR only; a manager-raised request skips the wait.

## 1. The requirement in one line

"Employee raises a request. A setting chooses who approves: (1) HR only, (2) leave approver first, then HR, (3) leave approver only."

## 2. What happens today (proven unless marked)

File: `alvoraa_portal/alvoraa_portal/attendance_correction.py`.

- **Approving is submitting.** Whoever may submit an Attendance Request may decide it (`_may_review`, line 301). Decline is final (`decide`, ~2227-2231).
- **"Manager" means `reports_to`, not the leave approver.** `_manager_user_for` (1797) reads `reports_to` only, on purpose (045 AC-25). The leave approver field is not used anywhere in this module (grep of the portal files found it only in leave and shift inbox code). **So "leave approver" in the request is a different field from what the product uses today.**
- **There is only one level today.** A manager's approval submits the request and writes the Attendance row. HR is not asked afterwards. `decided_as` (1874) just stamps "Manager" or "HR" on whoever decided.
- **The two-working-day wait (`not_yours_yet`, 1926) is a fallback, not a second level.** HR may decide at once if: the employee has no manager login (1974); the manager raised it (1982); the manager cannot submit anyway (1993). Most line managers hold only the Employee role, so for them HR is effectively the only decider. HR waits only when the manager *can* submit. After two working days HR may decide alone.
- **Other rules.** The raiser never decides their own request (1946). A punch fix is HR only, no wait (1949). A manager raising for a report (`raise_for_report`, 2554) files, and HR decides at once. Direct reports only. A tenant Frappe Workflow on Attendance Request **blocks every portal approval** (`_refuse_if_workflow_governs`, 2087; it broke Grace for five weeks, ALV-434).

**Which mode does the product run today?** It is none of the three. It is "HR only" where managers cannot submit (most tenants), and "manager or HR, whichever first, HR after two days" where they can. Nobody can switch between them, and no mode makes HR come *after* the manager.

## 3. Does Frappe already do this? (cost ladder)

- Frappe Workflow on Attendance Request can model two levels. That is configuration, the cheapest rung. **But it is refused by our own portal** (above), so it would turn the portal's Approve button off. Using it means rebuilding the approve path around workflow states. Rejected as the first move.
- Standard Attendance Request has no approver field and no levels `[recall, not checked in installed hrms]`. Standard Leave Application has a leave approver; Attendance Request is submit-by-role.
- So: not already there, not just configuration. This is **customisation** (a setting + a small new state), no new DocType.

## 4. Who is asking, who is touched

- The client is probably DTC (main live tenant; inferred from the founder's phrasing "the client", not confirmed). DTC runs several HR logins and mostly Employee-role managers (memory).
- **Employee:** wants to know where the request is. Needs "waiting for your manager" / "waiting for HR". Fear: a second wait delays held days they are owed.
- **Manager:** today most cannot decide at all. Mode 2/3 gives them a real job they were not given before. Cost: they must act within days.
- **HR:** in mode 2 sees only manager-cleared requests, fewer and better. In mode 3 loses the decision (see decisions).
- **CXO:** no direct effect. Gains an audit answer ("who approved, in what order").

## 5. Kano, size, effects

- **Kano: Performance, proxy.** Two-step regularization is common in HR tools `[recall, verify: Keka, Zoho People]`. No survey, no lost-deal note in what I read. **Evidence required:** the client's exact wording, and whether it is a deal condition.
- **Size: M**, Tier 1. Mode 1 and 3 are small changes inside `not_yours_yet` and `decide`. Mode 2 is the real work (below).
- **Held days and pay.** Mode 2 adds a wait before a held day is released, so held pay is held longer. Memory: held is not a pay cut, but DTC's December held days are growing fast. Run cost: none expected (no new worker or storage) [inferred].
- **Notices and Forms C/D.** Counsel (21 Nov, 27 Nov): a second approver "is not required, but helps where a change triggers overtime". HR-changed times must go on the notice. A manager's level-1 note must not change that rule. Not checked: `register_notice.py` logic for a two-step record.
- **Not checked:** approvals page (slice 099), bell counts, notification emails. All read the queue through `review_queue_filters` (1358), so a new state must change that one function and the bell follows [inferred].

## 6. The hard design fact

In mode 2 the manager **cannot use submit** for level 1. Submit writes attendance, and most managers lack the permission. So level 1 needs a new "manager cleared" mark (a custom field plus user and time) set by a new endpoint that checks the manager is the employee's `reports_to`. HR's existing Approve then does the final submit. Level 1 does not change attendance. That is the smallest honest design.

## 7. Decisions for the founder

| # | Question | Recommendation |
|---|---|---|
| 1 | Which field is the "leave approver": `reports_to` or `leave_approver`? | `reports_to`. It is what held days, bulk send and the wait already use. DTC's data was fixed on 13 Dec so both match for 6 people; check whether they differ elsewhere before choosing. |
| 2 | No manager login (or none recorded): stuck or skip? | Skip level 1, go to HR. This is today's no-manager rule. In mode 3 also go to HR, or the request is stuck. |
| 3 | Mode 3, "leave approver only": may HR still decide after the wait, or never? | HR keeps the override after the existing two working days, recorded as HR. Pure "never" strands requests when a manager leaves. |
| 4 | Manager declines in mode 2: final, or does HR see it? | Final, with the reason shown to the employee. HR sees it in a read-only list. HR can ask the employee to raise again. Keeps level 1 meaningful. |
| 5 | Who is covered: manager-raised bulk sends, HR-raised fixes, punch fixes? | Punch fixes and HR-raised stay HR only in all modes (slice 087, counsel). A manager-raised request already counts as level 1 and goes to HR. In mode 3 a manager-raised request goes to HR (the raiser cannot approve their own). |

Smaller points I recommend without asking: the same person may not do both levels (four eyes). If the manager is also the only HR person, record it and allow, saying so on the record. A changed setting applies to new requests only. Requests already waiting keep the rule they were raised under (store the mode on the request). The employee sees one plain status line, no extra buttons.

## 8. Recommended thin slice

1. One tenant-wide setting, same pattern as `alvoraa_manager_on_behalf_enabled` (Frappe default, no new DocType, no new settings page), with four values: **unchanged (default, today's behaviour)**, HR only, manager then HR, manager only. The default means nobody changes on release.
2. Mode 1 and 3 as rules in `not_yours_yet` and `decide`.
3. Mode 2: a "manager cleared" mark plus one endpoint, the queue filter (HR sees only cleared requests), one status line for the employee.
4. Log who cleared, who decided, when, and the mode in force.

**WOW:** the employee's request shows "With your manager, then HR" and moves to "With HR" the moment the manager clears it.

**Leave out:** per-company setting (start per tenant; held switch is per company, so ask), more than two levels, escalation to the manager's manager, auto-approve after N days, Frappe Workflow, new dashboard, leave and expense (this is attendance only).

**Subtract pass:** I removed per-company, escalation and an SLA reminder. I kept the "unchanged" default because without it a release silently changes DTC's live behaviour.

## 8a. Founder decision for DTC (14 Dec 2026, relayed by the coordinator)

**For DTC, the mode to enable is "leave approver followed by HR" (two levels).** The other two modes stay as settings for other tenants. This replaces my "build all three equally" shape: **build mode 2 first and make it work for DTC; modes 1 and 3 are the same setting with two more values, small rule changes, done in the same pass only because they sit in the same function.**

Reshaped thin slice for DTC: (1) the setting, default "unchanged", set to "manager then HR" on DTC only; (2) the manager-cleared mark and endpoint (section 6); (3) HR queue shows only cleared requests, plus manager-raised ones; (4) employee status line; (5) the audit fields. DTC's switch-on is a separate, later step on her word, not part of the build.

**What in DTC's data makes this mode hard.** I cannot reach production. Everything marked "memory" is from my notes of 13 Dec, not re-checked today.

| Issue | Why it matters for mode 2 | Label |
|---|---|---|
| 3 active employees have no `reports_to` | Level 1 is skipped for them and they go straight to HR (the no-manager rule, line 1974). That is the safe answer, but DTC will see "two levels" not apply to them. Current count today: not checked. | Rule proven in code; count "3" is memory of 13 Dec; today's count not checked |
| `reports_to` vs `leave_approver` may differ | She said "leave approver". The product reads `reports_to`. On 13 Dec both were changed together for 6 people because the Branch permission covers both. How many of the other ~490 differ: not checked. If they differ, the manager who clears a request could be a different person from the one DTC means. | Inferred; count not checked |
| Cross-branch managers | A manager can only act for people whose branch their login permits. Memory says 16 were wrong and fixed on 13 Dec, now 0 of 491. Any new joiner or transfer can reopen it. In mode 2 a wrong manager means a request nobody can clear, so HR never sees it. | Memory; today not checked |
| One Location Manager per branch | Each branch has exactly one correct manager. If that person is on leave or leaves, level 1 has no one. Needs the HR fallback (decision 3 and the manager-change scenario). | Memory; inferred effect |
| Managers hold only the Employee role | They cannot submit today. Mode 2 must not need submit for level 1 (section 6). Which DTC managers hold more than Employee: not checked. | Rule proven in code (line 1993); DTC roles not checked |
| Managers who are also HR | `decided_as` makes "being the manager" win (line 1889). In mode 2 a person who clears as manager cannot then approve as HR (four eyes). If any DTC Location Manager also holds an HR role, they would need a second HR person. DTC has several HR logins (memory), so a second person exists. Who is both: not checked. | Code proven; DTC overlap not checked |
| 149 November requests already filed, all waiting for HR | They were raised as each person's own manager (owner = manager). A manager-raised request already counts as level 1 and HR may decide at once (line 1982). So they should flow to HR under mode 2 unchanged. They carry a "filed centrally by the system administrator, manager did not personally review" first paragraph, so counting them as "manager cleared" would be a false claim. Recommend: the clearing mark is **not** stamped on them; they are treated as HR-queue items because the manager raised them, and the record keeps its provenance text. | Memory (149, all docstatus 0); rule proven; the exact current count not checked |
| Requests already waiting when mode 2 is switched on | Store the mode on each request when it is raised. Waiting ones keep today's rule. Otherwise HR's queue empties overnight. | Recommendation |
| Leavers and inactive staff | `_reports_to()` filters to Active (memory), so a leaver's open request has no clearer. Falls to HR. | Memory; inferred |
| 3 test records (ALV-660) on the tenant | Would show in queues. Not checked now. | Memory |

**Two questions only she can answer, before the brief:** (a) is a manager's clearance a must for the 3 people with no manager, or does HR alone suffice for them (my recommendation: HR alone, stated on screen)? (b) does DTC want held days exempt from level 1, since DTC's housekeeping and security staff mostly have one scan and managers will be asked to clear hundreds of near-identical days (memory: 154 odd-punch days in December)? My recommendation: no exemption; keep the rule simple, and watch how many days wait. Needs her call because it changes how long pay is held.

**Run-side:** no new worker or storage. DTC has about 490 active staff [memory], so queue size is the only load.

## 9. Persona scenarios

| Persona | Scenario | Effect, size | Call |
|---|---|---|---|
| Cross-functional | Manager transfers or leaves while level 1 is open | Request sticks with nobody; medium | In: re-read `reports_to` live, fall back to HR |
| Cross-functional | Held day waits on manager at month end | Pay held longer; medium | Ask founder (decision 3 wait) |
| Usage bias | Manager never opens the portal | Mode 2/3 stalls all their team; high | In: reminder via existing bell; no SLA now |
| Usage bias | HR bulk-approves a month | Must only show cleared ones; medium | In |
| Psychology | Manager feels judged on delay, employee feels doubted by two checks | Wording matters; low | In: neutral status words |
| Psychology | Manager approves everything to be liked | HR still reads each; low | Accept |

## Open questions

- Which client, and is two-level a condition of sale? Owner: founder. Blocks: priority.
- Decisions 1-5 above. Owner: founder. Block: the brief.
- Does counsel want the manager's clearance on the monthly notice? Owner: founder with counsel. Blocks: notice wording only.

## Assumptions

- The client is DTC (now confirmed by the founder's decision on 14 Dec; the mode for DTC is "manager then HR").
- `[ASSUMPTION]` The working tree matches origin/dev for these files.
- `[ASSUMPTION]` Per-tenant, not per-company, is enough.

## Kill criteria

Stop if the client will accept today's behaviour plus a Workflow-free manager notification, or if DTC's managers will not act in the portal (check how many have ever opened it first).
