# Slice 184 — Automatic attendance by boundary check: product brief

Author: `hrms-product-manager`, 17 Dec 2026. **Recommendation only. Surbhi decides.** No code, no design.
Risk tier: **Tier 1** (location data, pay, consent). Checkout read: shared `/Users/mac/hr-app`, files as of today. I had no shell, so I did **not** run `git rev-list --left-right --count dev...origin/dev`. Every file I cite was read this session, but I cannot say how far behind `origin/dev` this checkout is. **Not checked.**

Labels: **Confirmed** (read in a file today) · **[ASSUMPTION]** · **Proxy** (a judgement, no survey) · ⚠ DECISION (Surbhi) · **Not checked**.

---

## 0. A day in the life — Ramesh, security guard (made-up person)

Ramesh Kumar guards the NOIDA store. His shift is 10:30 to 20:30. He has a cheap Android phone. He reads Hindi, not English.

**Today.** Ramesh reaches the gate at 10:20, ties his shoes, takes his post and forgets the phone scan. There is no reader where he starts. At 20:35 he scans out on the machine. That is **one punch**, so the day is **Held**: not absent, but **not paid until someone fixes it by hand**. He finds out when he asks the supervisor about his pay.

**With this slice, after he said yes at the shop-floor briefing.**
1. 10:21: his phone notices he has walked inside the store boundary. It sends one message: "Entered, 10:21". It sends no map point, no route. The day now has a morning IN.
2. 13:00: he steps out for lunch. Nothing happens. Nothing is shown to his supervisor.
3. 20:35: he scans out on the machine as always. Two punches. The day is paid. He did nothing extra.
4. **A bad day.** His phone dies at 15:00. At 20:35 he scans out on the machine. Fine. But suppose he also left early at 16:20 and never scanned: the phone said "Left, 16:20" before it died. The system does **not** record an OUT and does **not** cut his pay. It puts a note on his day: "Your phone noticed you left at about 16:20." He taps **Forgot to Punch Out**, the time is already filled in, and HR approves or corrects it. He can always do this; it is the screen he already has.
5. **If he said no at the briefing:** he uses the Check In button, as today. His day is processed exactly as before. He is not marked, ranked, or asked twice.

---

## 1. Job to be done

In Surbhi's words (her 17 Dec message): the whole purpose is **only to check whether the person has moved out of the office boundary, nothing else — not tracking his location to keep a track of him.**

Job sentence: *"As a frontline worker who forgets to scan at the start of a shift, I want my arrival noticed by my phone, so that my day is not held and my pay is not stuck because of a missing scan."*

- **Persona served: Employee (frontline).** DTC housekeeping, security, counter staff.
- **HR Manager:** fewer held days to chase; gains a switch and a review item. **Manager:** no new view, on purpose. **CXO:** no new screen; the held-day number should fall.
- **Does it quietly harm anyone?** Yes, one person, and it is the risk to watch: the worker who says yes because their supervisor is standing there. §6.

**Current pain (Confirmed from source request, not recounted by me):** DTC December, **272 held days across 154 people**. Project notes (12 Dec, memory) say about 40% of November held days are housekeeping and security with one evening scan and no reader where they start. Surbhi already decided on 12 Dec that the phone app answers the missing morning scan. This slice is how the phone does it **without the person having to remember**.

---

## 2. Three ways to solve it

| | What | Verdict |
|---|---|---|
| **Smaller move first** | Reminder notice at shift start: "Check in?" No background location at all | UX scan and DevOps both name it as the cheapest rung. **But the repo has no push service** (Confirmed by the UX scan: Firebase banned in the build check), so a reminder from the server cannot reach a phone that is closed. Surbhi has already chosen the boundary route, so I do not reopen it. |
| **Conventional** (what the pasted request asked) | Auto IN and auto OUT, both stand as the record, phone watches all the time | **Refused by counsel** (01d §5, §"What this overrules"). |
| **Better — recommended** | Phone watches the boundary **only in the shift window plus overtime**. `Entered` writes the morning IN. `Exited` **never writes a punch**; it becomes a suggestion on the day that the employee or HR can accept. Button always stays. | Fixes the real pain (missing morning scan) and obeys counsel. |
| **Reimagined** | Phone also infers breaks, overtime hours, early leaves automatically | **No.** Turns attendance into a break report. Rejected. |

**Rung on the cost ladder:** new code (rung 4) plus a per-Company setting (rung 2 or 3 — engineer to say which). Cheaper rungs rejected: nothing already there can notice an arrival with the app closed; a Client Script cannot run on a closed phone.

---

## 3. Thin slice — one outcome: "my morning scan happens by itself"

**IN (needed to validate now):**
1. **Per-Company switch, off by default.** Surbhi decided this.
2. **The phone checks the boundary only inside the shift's punch window.** The window covers overtime: the shift's own "before" and "after" allowances (DTC today: 240 min before, up to 510 min after — Surbhi's number, 17 Dec). Outside the window, the phone does nothing.
3. **Message is only `Entered` or `Exited` plus time.** No latitude, longitude or accuracy, ever (01d refinement). Fields as counsel fixed them.
4. **`Entered` writes the IN punch only if the day has no punch yet.** A later re-entry after lunch is ignored. A machine scan already there is not doubled.
5. **`Exited` is never a punch.** The latest one of the day is kept as a provisional note. Shown to the employee and to HR only. If the day already has a real OUT, the note is dropped.
6. **The review route is the existing screen.** Confirmed in source: `punch_fix.can_be_short` (`punch_fix.py:270`) allows any day that has a shift, is not Held and is not a leave day, and a held day is already fixable. So a worker can regularize a short or held day today. The slice only **pre-fills the time from the note.** No new screen.
7. **The Check In button never goes away.** A legal requirement (01d §2), not a nicety.
8. **New notice in the local language, an in-person briefing, a signed or thumb-printed acknowledgment**, before the switch is on for any person. And a **way back**: the employee can turn it off in Settings at any time.
9. **A pilot first** on one site, 10-15 phones, 2 weeks (DevOps §4), distributed as a signed APK, not the Play Store (OPS-1 route c).

**Needed before it can ship (not "later"):** the amended legal papers (the "no background location" and "Nothing between punches" promises are in the notice, the DPA template and the build check — UX scan §3.4); the reviewed change to the permission allow-list in `check_app.mjs` (its own comment demands review); a decision on the signed-key route.

**Deliberately OUT (and why):**
| Out | Why |
|---|---|
| Automatic OUT that stands as a record | Counsel: never. A wrong early OUT is silent and cuts pay (UX scan F2). |
| Manager view of arrivals, exits, minutes away | Surveillance. Refused in product-context §6 item 4. |
| Break or lunch detection | Same. |
| Photo proof for automatic punches | DPA says no face matching. HR is told plainly auto punches carry less proof. |
| iOS, drivers' route tracking, work-from-home sites | Different legal basis or platform. |
| Periodic location checks, a heartbeat, a push service | Cost and privacy for no requirement. |
| Overtime payment prompts | Counsel said bands are not lawful overtime (24 Nov). |
| "Who is ready" HR count per site | **Later.** Useful, but the pilot can run without it. |
| Play Store submission | **Later.** Only after the pilot passes. |

---

## 4. Competition — whole products (read 17 Dec 2026, from the UX scan; I did not re-fetch)

| Product | What it does | Evidence |
|---|---|---|
| greytHR | True auto geofence sign in and out. **Manual sign in/out is "not supported" once auto is on.** Says it does not continuously track | read, 17 Dec 2026 |
| Zoho People | Tracks location between check-in and check-out at set intervals. Employee sees own timeline. After N failed captures it **checks the person out automatically** | read, 17 Dec 2026 |
| Keka | Geofenced clock-in; marketing PDF describes automatic arrival/departure at a store. Store text says location may be used when the app is not open | read via search summary only |
| Darwinbox | Geo-fencing on mobile punch; nothing found on automatic punching | read via search summary only |
| Frappe HR standard | Measures a manual punch against a radius. No background mode | read in our own code comment; **[recall — verify]** for the app |
| CatalystOne | Not researched | not checked |

**What we will deliberately NOT copy, and why it makes us better for the worker:**
- **greytHR removing the manual button.** A worker with a dead phone must still get paid. Our button stays.
- **Zoho auto check-out after failed captures.** A basement or bad signal becomes a punch-out and a pay cut. Our Exit is a suggestion only.
- **Zoho telling the manager when a capture fails.** That moves a phone problem onto a worker's boss. We tell the worker.
- **Interval location trails.** We keep no trail at all.

---

## 5. Kano class and demand

**Class: Performance, drifting toward Must-be, for frontline buyers. This is a PROXY. There is no survey.** Basis: greytHR ships auto geofence and Zoho ships location-timed check-in (read 17 Dec 2026), so buyers can compare on it; and one client has 272 held days a month it cannot clear. For the worker it may be **Attractive** (nobody has to remember). **What would change it:** the survey kit below. Kano drifts: re-classify next quarter.

**Demand evidence:** **seen** — one client (DTC) with 272 held days / 154 people in December, and Surbhi's own request. **Not seen:** any second client asking. I will not write "high demand".

**Kano survey kit (5 questions, ask 8-10 frontline workers and 3-4 HR owners):**
- Functional: "If your phone marked you IN when you reached work, how would you feel?"
- Dysfunctional: "If it did not, and you scanned yourself, how would you feel?"
- Options: Like / Expect / Neutral / Can live with / Dislike.
- Add: "Would you be comfortable if the phone checked only whether you are inside the building?" (yes / no / depends — note the reason).
- Ask in Hindi, orally, by someone who is **not** the supervisor.

---

## 6. Persona scenarios (rule of 6 Dec 2026)

### Cross-functional impact
| Persona | Scenario | Effect, size | Call |
|---|---|---|---|
| HR / payroll | A phone IN and a machine IN arrive 4 min apart. Three punches = odd = Held, caused by the feature | Medium. Mitigated by "write IN only if the day has no punch"; the BA must check the 2-minute fold (UX scan Q3) | **In** |
| HR | Held-day count falls at the pilot site; month-end arrears change | Positive | In |
| HR | The phone sends an event for a day already processed (offline phone) | A processed day does not re-hold (memory: late punch never re-holds); an old event must go to HR through the punch-fix route, not become a quiet punch | **In** |
| Payroll | `Exited` shown as an "early exit" in reports or the late/green/red marks | **Must not.** An automatic time earns no green mark until Surbhi picks a clock (UX scan F4) | ⚠ DECISION |
| Org | Employee transfers branch mid-month: the phone holds the old branch boundary | Wrong boundary. New boundary must reach the phone | Ask engineer |
| Org | Leaver: phone keeps watching | The existing leaver block stops the phone's token; the phone must also stop watching | In |
| Leave | Half-day leave day with an `Entered` | Day is a leave day; the IN must not turn it into a worked day | Ask BA |
| ESS portal | The same day shows "automatic" vs "you pressed" | Small | In |
| Counsel/DPA | 5-year retention of arrival timestamps; are `Exited` notes also kept 5 years? | Open | ⚠ DECISION (counsel) |

### Persona usage bias
| Persona | Scenario | Effect | Call |
|---|---|---|---|
| Frontline | Phone is a shared or very cheap Android; maker kills background apps | Missed `Entered` = same held day as today. Not worse than today, **if** the button stays | In (pilot measures it) |
| Frontline | Never opens the app; never reads notifications | The suggestion on the day is seen only when someone looks. HR must see it too | In |
| Frontline | Android 11+ makes the person choose "Allow all the time" in a system settings page | The hardest step for a Hindi-first worker. Needs supervisor-assisted set-up per phone | In (rollout) |
| Frontline | Hindi-first, low literacy | The notice must be spoken, not only written | In |
| Manager with 40 reports | Tries to use exits to see who stepped out | **Refused. No manager view.** | Out, firm |
| HR in bulk | Switches the whole company on at once | Off by default; per Company; the acknowledgment sheet must exist first | ⚠ DECISION: should the switch refuse to turn on until sheets are recorded? |
| CXO | Looks once a month | Sees the held-day number fall, nothing else | In |
| Worker in overtime | Steps outside at 21:00 for tea, phone says Exited | Dropped if a real OUT exists; otherwise only a suggestion | In |

### Persona psychology (the guard and the housekeeper)
**Ramesh earns about the minimum wage. His phone is his own, bought with his own money.** He is being asked to let his employer's app watch a boundary on it. What he is likely to feel:
- **"Is the company watching me?"** The word *tracking* scares him. The notice must say "Boundary check: the phone only asks whether you are inside the building. It does not record where you go." (counsel's own wording).
- **"If I say no, will I lose my job or my pay?"** This is the real question. **He will say yes in front of the supervisor whatever he feels.** A "yes" given standing next to his boss is not a free yes, even with a thumbprint. So:
  - **Recommend** the briefing is run by HR or a neutral person, not the line supervisor, and "No" is a box on the same sheet as "Yes" with no questions asked.
  - **Recommend** nobody below HR sees who said no. The supervisor gets the day's scans, not the sheet.
  - **Recommend** a decliner is checked later by the **same held-day numbers**: if decliners get more held days than before the switch-on, the feature is punishing them and we stop (kill criterion).
- **"Who pays for my battery and data?"** A person bearing the cost of their employer's check may feel used. ⚠ Open question for the client, not us.
- **"What did the thumbprint sign?"** A thumbprint on paper can feel like a loan or police form. The sheet must be short, in his language, and read aloud.
- **A worker who gets the note "your phone noticed you left at 16:20" may feel accused.** The words must say "Please check", not "You left early". No red. No rupee figure.
- **Who will game it:** a friend carrying a phone to the gate to sign someone in. No photo proof on automatic punches; `is_mock` is only a flag for HR to review, never an automatic penalty.
- **Who will avoid it:** workers who distrust any app. That is fine and must stay fine.

**Honest "yes" or "no".** What makes a real yes: the person can undo it in Settings, sees "what was recorded" in plain words, and nothing visibly changes for the person who declined. What makes a real no: it costs nothing, and nobody asks again.

---

## 7. Persona enhancements through the employee portal / app

| Persona | How it helps | In this slice? | Why |
|---|---|---|---|
| Frontline employee | One status line on Home in words: "Auto check-in is on until 10 pm" or why it is not working | **In** | Without it, the person cannot tell why a day is held |
| Frontline employee | "What was recorded" with automatic vs you-pressed and a "this is wrong" tap | **In, in smallest form**: reuse the existing day list and **Forgot to Punch Out** | Right to see and contest (counsel Q8 area) |
| Frontline employee | Per-brand set-up picture card, in Hindi | Later | Pilot will tell us which brands matter |
| Employee (portal) | Same note on My Attendance | In | Costs almost nothing |
| Line manager | Nothing new; the existing held list should shrink | **No** | Surveillance risk |
| HR Manager | Review of notes and mock flags on the existing punch-fix route; the per-Company switch | In (switch) / in smallest form (review) | The switch is required |
| HR Manager | "Who is ready" count per site | Later | Not needed for a 15-phone pilot |
| CXO | No new screen | No | The held-day number already exists |

## 8. The WOW

**Screen:** Ramesh's phone Home on the morning after, a line above the Check In button:
> **"Your morning scan happened by itself — 10:21 am. Yesterday was not held."**

He never pressed anything. (Hindi at design stage.) That moment is inside this slice because `Entered` writing the IN is the whole slice.

## 9. Run-side reality (DevOps §1, Confirmed)
- Server cost is tiny: about 2,000 rows a day per 1,000 people, one request a second at peak, no new worker. **The cost is on the phone side and in the law.**
- **We have never shipped to a store**: `releases.json` is empty and the pilot signing key does not exist yet (OPS-1/OPS-3). That is calendar time, not money.
- A bad build stays on phones. The only quick stop is server-side: the phone must **stop watching** when the server says so (OPS-8). That is a requirement, not an extra.
- **This changes slice size:** it is a small server change and a **large native and legal change**. The pilot must come before any promise to the client.

## 10. Success measures

| Measure | Baseline | Target | How instrumented |
|---|---|---|---|
| Held days caused by a missing morning scan, opted-in people at the pilot site | DTC-wide 272 days / 154 people in Dec; **per-site baseline unknown — measure first** | Down by at least half after 4 weeks **[ASSUMPTION, my number, Surbhi to set]** | Held-day report, pilot site, before and after |
| Share of `Entered` messages within 10 min of the real arrival, per phone brand | unknown — pilot | At least 98% overall; any brand under 95% stays manual | Compare with machine/manual punches in the pilot |
| **Fairness check:** held-day rate of those who said no | Pre-switch-on rate | Not higher than before | Same report, split by yes/no. Aggregate only, never by name to the supervisor |
| Suggestion acceptance: share of `Exited` notes the employee or HR accepts unchanged | n/a | Report it; **a low rate means the note is unreliable** | Count of notes, accepted, edited, ignored |

## 11. Thriving-workplace lens
- **Engagement:** No more lost pay for a forgotten scan — real relief for the worker.
- **Collaboration:** No effect.
- **Inclusiveness:** Excludes workers with no Android, no Play services, or who decline. Declining must cost nothing; the button is the guarantee.
- **Transparency:** Makes visible to the worker what the phone recorded. Hidden from managers on purpose.

## 12. Regulatory read (not a lawyer)
1. **Regime:** DPDP Act 2023 / Rules 2025; Play Store background-location policy (not a legal question).
2. **Whose duty:** the client company is the data fiduciary and issues the notice; Alvoraa is the **processor** (counsel, 01d §3). We help them discharge it: notice text, the acknowledgment sheet template, the setting.
3. **What becomes possible:** a phone watches a boundary in the background, in shift hours; arrival timestamps kept 5 years. Raw position is never sent. Each is a compliance event.
4. **Honest downside:** if on the front page: "app watches workers' personal phones." We would defend it only with the wording "boundary check", the zero-coordinates payload, and a fallback that costs nothing. ⚠ COMPLIANCE: Surbhi and counsel must decide whether the **trust trade** is acceptable: the phone's own yes/no cannot be checked by the server, so this is **more private and less verifiable** (01d §B). Counsel has not yet ruled on it.

## 13. Workflow flowchart (plain words only)

```mermaid
flowchart TD
    A["Company decides whether to offer automatic check-in<br/>(setting, off until chosen)"] --> B{"Has the company run the<br/>local-language notice, the in-person briefing<br/>and collected the signed or thumb-printed sheets?"}
    B -- "No" --> B1["OPEN QUESTION 1: can the setting refuse to switch on?<br/>Who holds the sheets?"]
    B -- "Yes" --> C["Worker is asked, in person, by HR or a neutral person"]
    C --> D{"Does the worker say yes?"}
    D -- "No" --> D1["Worker keeps using the Check In button.<br/>Nothing changes, nobody asks again"]
    D -- "No answer / undecided" --> D2["OPEN QUESTION 2: same as No.<br/>Is there a reminder? Recommend none"]
    D -- "Yes" --> E["Worker turns on the permission on their own phone"]
    E --> F{"Did the phone allow it?"}
    F -- "No / only while the app is open" --> F1["Auto check-in stays off.<br/>Check In button still works. Home says why"]
    F -- "Yes" --> G["On a work day, only inside the shift hours<br/>including overtime time, phone checks inside or outside"]
    G --> H{"Phone notices worker came inside?"}
    H -- "Yes" --> I{"Does the day already have a scan?"}
    H -- "No answer: phone off, killed, no signal" --> H1["OPEN QUESTION 3: same as today.<br/>Worker presses Check In, or day is held.<br/>Who tells the worker?"]
    I -- "No" --> J["Morning IN is recorded, marked automatic.<br/>Worker sees it on Home"]
    I -- "Yes" --> J1["Ignored. No double scan"]
    J --> K{"Phone notices worker went outside?"}
    K -- "No / no answer" --> L["Normal day. Worker scans out as today"]
    K -- "Yes" --> M["Phone sends: left at this time.<br/>This is NEVER a check-out and NEVER touches pay"]
    M --> N{"Did the worker scan out for real?"}
    N -- "Yes" --> N1["Phone note dropped. Day is paid"]
    N -- "No" --> O["A note appears on the day for the worker and HR:<br/>your phone noticed you left at about this time. Please check"]
    O --> P{"Worker or HR responds?"}
    P -- "Worker accepts or fixes the time through Forgot to Punch Out" --> P1["HR approves. Day is paid"]
    P -- "No answer from worker" --> P2["OPEN QUESTION 4: HR sees the note.<br/>Day stays held, not cut. Reminder? Who chases?"]
    P -- "HR says it was wrong" --> P3["HR corrects the time. Day is paid"]
    G --> Q["Worker can switch it off any time in Settings.<br/>Button always there"]
```

---

## 14. Risks and the honest downside
- **The phone-maker kills the app** → no morning IN → the day is held, exactly as today. Not worse, but the feature then does nothing. Measured in the pilot.
- **The trust trade (⚠ COMPLIANCE):** the phone's yes/no cannot be verified server-side; one deliberate modified build can lie. Manual punch keeps its server check; automatic does not. Counsel and Surbhi must accept this knowingly.
- **A "yes" under pressure.** §6. The legal value of the consent depends on it.
- **A held day is not a pay cut, but it is unpaid until fixed** (memory: "Held is not a pay cut"). The note tells the worker the day is held, so he can fix it.
- **Reverses promises** already signed (notice, DPA, build check). Five places must change together.
- **Store review** takes weeks and may reject twice (DevOps OPS-7). No launch date to a client until the pilot passes.

## 15. Subtract pass
I removed: an HR "who is ready" screen, a per-brand help library, a manager notification, a heartbeat, and any `Exited` display for managers. I did not remove the pilot or the setting. Removed from my first draft of the flow: a separate "review list for HR". It can be the existing punch-fix route.

## 16. Kill criteria (numbers are mine; Surbhi sets them)
Stop if any of these is seen in the pilot:
1. Counsel does not accept the trust trade or sets terms we cannot meet.
2. More than **0.5%** of person-days still have no morning IN after the pilot (DevOps proposal).
3. Any phone brand above **2%** misses; if that is most of the workforce, stop.
4. The battery cost passes **5%** a day **[ASSUMPTION]**.
5. **Decliners show a higher held-day rate than before.** The feature is punishing a "no".
6. A manager asks for exits to be shown to them and Surbhi agrees. That is a different product; stop and re-brief.

---

## ⚠ DECISIONS for Surbhi
1. **Does `Exited` become a punch if nobody responds?** I recommend **no, never.** It stays a suggestion; the day follows the normal held-day rule. This is the safest reading of counsel and of Surbhi's "can never cut pay by itself".
2. **Keep only the latest `Exited` of the day, shown only if no real OUT exists, never to managers** (recommended), or ignore any `Exited` before shift end entirely (less data, but loses a real early leaver).
3. **The trust trade (01d §B):** accept that the phone's own yes/no is not server-checkable; manual punch keeps its server check.
4. **Do coordinates already stored from phone punches (91 + 55 distinct positions on DTC) get the same zero-stored rule?** (01d §A.)
5. **Which clock decides late and early marks** for an automatic time (UX scan F4)? I recommend: no green mark from an automatic time until answered.
6. **Should the company switch refuse to turn on until the acknowledgment sheets are recorded?**

## Open questions
| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Existing staff vs new joiners — same treatment? Counsel did not say | Counsel via Surbhi | Switch-on rule |
| 2 | Who runs the shop-floor briefing at each client and who keeps the sheets | Surbhi with client | Pilot start |
| 3 | Where does a non-punch `Exited` note live? A Custom Field on Employee Checkin would count as a punch. The engineer must say if a small new DocType is unavoidable | Engineer | Build |
| 4 | Does the phone need a way to receive "stop watching" without a push service? (a refusal on its next server contact) | Engineer | OPS-8 |
| 5 | Who is on DTC's field-worker list (they get no fence today) and does every pilot site have a pin and radius of at least 100 m? Not re-checked since 13 Nov | Engineer | Which staff can use it |
| 6 | Does a Play Console account exist? Does `mobile-pilot` have approval rules? | Surbhi / engineer | Distribution route |
| 7 | Who pays for the worker's battery and data? | Client | Consent quality |
| 8 | Retention of `Exited` notes (5 years like arrival?) | Counsel | Retention job |

## Assumptions
- **[ASSUMPTION]** The phone can hold the Branch pin and fence locally (reverses PRIV-6; the amendment is required).
- **[ASSUMPTION]** The pilot site is a DTC branch whose staff mostly have Android with Play services. Not checked.
- **[ASSUMPTION]** Kano class and all targets above are mine, not measured.
- **[ASSUMPTION]** The shift window with overtime is the shift's existing before/after allowance (Surbhi, 17 Dec). Where exactly overtime ends (510 min after) is what DTC's shifts allow today; I did not re-read them.

## Source files read this session
`00-source-request.md`, `01d-counsel-question.md`, `01d-counsel-answer.md` (all 164 lines), `01a-ux-opportunities.md`, `07-devops-inputs.md` §1, `.claude/context/product-context.md`, `.claude/context/usage-discipline.md`, `no-over-engineering.md` (headings), `alvoraa_portal/alvoraa_portal/punch_fix.py:270-273`. Not read: `branch_geofence.py` and `field_checkin.py` directly (relied on the UX scan and DevOps for their behaviour).
