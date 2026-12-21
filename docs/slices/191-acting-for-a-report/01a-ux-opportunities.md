# 191 Acting for a report: UX opportunities scan

**Mode:** opportunities scan (no prototype, by design). **Date:** 20 Dec 2026. **Tier:** 2 by the usage rules (a new screen and flow), but one part is Tier 1: who may act for whom, and who is recorded (see section 6).
**Where I read:** worktree `.claude/worktrees/191-acting-for-a-report`, branch `slice/191-acting-for-a-report`, from origin/dev. **I did not open the running portal and took no screenshots.** Everything below about "today" is from code and the slice 180 documents. Labels: **read** (code or web page seen today), **recall** (from memory, verify), **not checked**.

## 1. What the user asked, in one line

A manager acts for a person who has no phone or cannot read, on one clear page: a banner, big preset-reason buttons, an "I told Ravi in person" line, and the server recording the manager as the actor. Origin: slice 180 brief item I5 (`docs/slices/180-manager-phone-actions/01-product-brief.md`, §6 table), "Later; recommended next slice". Marked "not adopted: later slices stay as listed" in the 180 spec trace. User said "start it" on 20 Dec.

## 2. Current screens (read, code in this worktree)

All in `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` and `attendance_correction.py`. Logged in as nobody; code only.

| Step | What exists today | Evidence |
|---|---|---|
| Whole team, day row | Each row shows name, status, times, a flag, and a small "Ask HR to fix" button, shown only when the server says `can_raise` (direct reports only) | portal.js ~20375-20400; `can_raise` at attendance_correction.py ~2810 |
| Open form | Inline under the row. A drop-down "What happened on this day?", a required written "Reason" box, the line "HR decides this. Your name goes on the request, so they know you are standing behind it." One button "Send to HR" | `trAskForm`, portal.js ~20404-20425 |
| Send | Calls `raise_for_report`. Several days in a row can go as one request | `trSubmit`; attendance_correction.py ~2867 |
| Server | Direct reports only. Switchable per organisation (`manager_on_behalf_on`, unset means on). The manager is recorded by **adding a sentence to the free-text explanation** ("Raised by X (id), their reporting manager, on behalf of the employee."). There is no separate field | attendance_correction.py ~2990-2996 |
| Grooming (pay marks) | Has the "no login" and "I have told them in person" tick. Not for attendance | portal.js ~19219, 19432; `grooming_mark.json` line 87 |

**What the portal does not do today (surfaces searched: Whole team row, Team View, Approvals page, `raise_for_report`, `raise_correction`, held-team send):**
- No page headed by the person. The fix is a form inside a list row.
- No "told in person" tick on an attendance fix. It exists for grooming only.
- No "has no login" on the attendance row (not found in the code I read; **not checked** in the running page).
- The manager's name is text inside the explanation, not a field HR can filter on.
- The reason box is mandatory free typing, which is the hard part for a manager who types slowly or for a person who cannot read.

Facts from memory notes (user's own words): DTC has many housekeeping and security staff on the 10:30-20:30 shift who scan once, in the evening. The phone app is the answer to the missing morning scan. No per-person exemption is to be built. One phone, one person.

**This matters for scope.** If the phone app solves the missing morning scan, "acting for" is mainly for people who have no phone or cannot read it. Their evening scan is still a valid record, so many of them need nothing. **Question for the PM:** how many DTC staff have no login and no phone at all? I could not check that here. It decides whether this is a big page or a small one.

## 3. How competitors handle acting on behalf of someone

All **read** today (web search summaries, no trial account, no screenshots seen) unless marked.

| Product | What it does | Source |
|---|---|---|
| Keka | Admin or manager opens the employee's profile, Time, Leave, Apply Leave. Manager override of leave limits is a setting per leave type. Attendance can be regularised on behalf of an employee, singly or in bulk by an admin | [Keka help: leave on behalf](https://help.keka.com/admin/admin-help/how-to-apply-for-leave-on-behalf-of-an-employee-1), [attendance on behalf](https://help.keka.com/admin/admin-help/how-to-regularize-attendance-on-behalf-of-employees) |
| Zoho Payroll / People | Admin or a permitted user files leave and regularisation for others. Still goes through approval. Zoho People mobile lets managers submit leave for reportees | [Zoho help](https://www.zoho.com/in/payroll/help/employer/employees/leave-and-attendance.html) |
| Workday | Manager "on behalf of" actions and delegation of an approver's inbox. **recall, verify** | recall |
| Darwinbox | Not found in the search. **Not checked** | n/a |

Pattern across them: the screen is the **employee's profile**, not a special page. None showed (in what I read) a plain banner, a "told in person" line, or the person being told afterwards. **I cannot claim none do it**; I only found no mention.

**Not copied:** admin bulk regularisation that skips the usual approval (already refused in slice 180); a manager override of leave rules (money); "act as" login impersonation (the manager would be the person in the system, which destroys the record of who did it).

## 4. Persona by persona

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **Employee who cannot read or has no phone** | Nothing on their screen. The manager's page says things in words they can be told aloud: "Ravi, on 14 Dec you scanned once, at 8:40 pm. I am asking HR to count the morning." Presets use short spoken sentences, not terms like "Missing punch". If they have a login later, they get the notice (as grooming does) | Know what was said about me | Grooming already tells a login holder and warns when there is none (read) | S |
| **Same person, Hindi or Punjabi first** | The manager's page wraps long text and the preset names exist in Hindi after a native reader checks them. Machine Hindi is not shipped (slice 180 rule) | Understand what is being said about them | Slice 180 brief §6, I8 | S, needs a reader |
| **Manager or branch head (50-100 reports, phone)** | One page per person: banner "Acting for Ravi", last 7 days, tap the day, tap a big preset ("Forgot to scan", "Machine did not work", "I sent him on a visit"), tick "I told Ravi in person", one button "Send to HR". Reuses the time pickers and presets already in the portal. No typing needed when a preset is chosen | Fix a day in about 2 minutes on a phone | 180 brief I5; today a typed reason is required (read) | M |
| **Manager, many people in one shift** | Not in this slice: acting for ten people at once. Slice 096 and 086 already send several held days | Avoid a new bulk path | 096 and 086 exist (memory) | later |
| **HR manager** | The request shows a labelled line "Raised by Meena (manager), told in person: yes" as fields, not a sentence in the explanation. A filter "raised by a manager for someone without a login". HR still decides | Judge fairly and spot a manager who files for everyone | The manager is today only a sentence (read) | S to M, needs one stored field |
| **CXO** | Nothing new on Home. A count only if asked: "fixes raised for staff without a login, last 30 days", by branch, hidden for small groups | See whether this route is used | No evidence of demand; Kano proxy only | not in slice |

## 5. The psychology (bad news first)

**The manager has power over pay and the person has no check.** Today, a manager can file a day for a report who will never see it. The server trusts the manager's words. The risks, in plain terms:
1. **A kind manager files too much.** Everyone's day is "fixed" and the evening-only scan stops meaning anything. HR sees only a sentence.
2. **A harsh manager files nothing.** Pay is held and the person never knows why. A "no login" worker cannot object.
3. **"I told Ravi" is a tick anyone can lie on.** A tick is not proof. It is a statement the manager signs. Say so on the screen: "You are saying you told Ravi. HR can ask him."
4. **The page makes the manager feel in charge.** A banner saying "Acting for Ravi" is honest. A softer wording ("helping Ravi") hides that this is his pay.
5. **Dignity.** No label such as "uneducated" or "illiterate" anywhere. The page speaks only about the task ("has no login"). The person is never described by what they cannot do.

**What keeps it fair without a heavy rule (proposals, not decisions):**
- The server records the manager as a **field**, not a sentence, and the date.
- The "told in person" tick is **required**, never pre-ticked (dark-pattern rule).
- HR decides, as now. The page says so before sending: "HR will decide. Your name is on it."
- Direct reports only, as now.
- A look-back: HR can see "raised by a manager for X in the last 30 days" per manager. Not a ranking of people; a check on the route.
- A person with a login is told. A person with no login is told by the manager, and the tick says so.

**Privacy:** the page shows presence and a day's scans for a direct report, which the manager can already see on Whole team. It must **not** show the reason for any absence or leave to anyone but those who can see it today. Reasons here are reasons for the fix, not for the absence.

## 6. Questions for the PM and the user (each changes the design)

1. **How many people are in scope?** Staff with no login, with no phone, or who cannot read. If it is under about 30 at DTC, a smaller change may do (see §7).
2. **One stored field or not?** Recording the manager as a field means a new field on Attendance Request. It touches who-did-what on a pay record, so it is Tier 1. The cheaper route is to keep the current sentence. I recommend the field; it is the only way HR can filter and the only honest answer to "the server records the manager as the actor".
3. **Does the "told in person" tick mean a different rule for HR?** Example: should HR trust a request with the tick more than one without? I recommend no.
4. **Which preset reasons?** Today's reasons come from the field's own list (read). Do we reuse that list, or write a short spoken list for this page? A new list needs a native Hindi reader.
5. **What stops being needed once the phone app is out?** If everyone with a phone has the app, the page serves only the no-phone group.

## 7. Cheaper ways to get the same outcome

| Rung | Idea | Verdict |
|---|---|---|
| Already there | Whole team row, "Ask HR to fix" | Works, but the reason is a typed box and the manager is only a sentence |
| Customisation | Add the presets and the "told in person" tick to the **existing** inline form, and store the manager as a field. No new page | Smallest. Misses the banner and the person-first feel |
| New page (the idea) | A page headed by the person, built from existing parts (`pfxPicker`, the reason list, `raise_for_report`) | Only worth it if question 1 shows enough people. The PM decides |

I recommend the PM weigh the second row first. It may meet the outcome without a new page.

## 8. Not in this slice (for the user to decide)

Acting for ten people at once; leave and loans on behalf of someone; WhatsApp or voice notices to the person; a CXO count; an area-manager view; Hindi text before a native reader checks it.

## 9. Subtract pass

Removed from my first pass: a separate competitor row per product with no evidence (kept the three I could source), a "notice to the person by SMS" idea (email is muted at DTC and there is no phone to text), and a CXO dashboard. Left in: the five questions, since each changes what gets built.

## 10. Not done

No running-portal look, no screenshots, no measurement of tap sizes, no `ux-learnings.md` entry (no feedback came in this run).
