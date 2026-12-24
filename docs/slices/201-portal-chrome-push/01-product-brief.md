# Slice 201 — Chrome push for the portal: product brief

Ticket ALV-764. Date 22 Dec 2026. Author: product manager. Status: **draft for your decision**.
**Risk tier: 1** (it sends words to a lock screen, and who receives what on a shared phone). I went one tier up because the tier was not named.
I recommend; you decide. I am not a lawyer; the points marked ⚠ COMPLIANCE need a human to decide.

**What I read.** The slice's `00-source-request.md`, `01a-ux-opportunities.md`, `07-devops-inputs.md` §1, and `product-context.md`. I grepped `/Users/mac/hr-app/alvoraa_portal` for `PushManager`, `requestPermission`, `showNotification`, `pushManager`: **no match** (proven, for that shared checkout only). **I could not run git here**, so I did not check whether the checkout is current against `origin/dev` (not checked). The UX and DevOps notes read dev at 8f986b52; DevOps says `origin/dev` has since moved to 15dffc80 and was not re-diffed. The priorities review does not exist for this idea, so it has no rank.

## 1. Job to be done

**Persona: Employee first** (including the frontline worker on a phone). **What changes for the others:** HR Manager gets one switch and a head-count, and nothing else. CXO: no change (nothing pushed to them by default). Line manager: no change in this slice (approvals are later, see §6).

> "As a packer on the shop floor, when HR sends a notice and I am not looking at the portal, I want my phone to tell me, so I do not hear about the holiday from a colleague on Friday."

Your words, 22 Dec: *"does this also enable the push notifications from the chrome browser like other applications do. can we include that as well."*

## 2. Current pain (a story, no numbers)

HR sends a notice. It lands in the bell. Nobody sees it until they open the portal. **Email is muted on production, and tenant login domains such as dtc.alvoraa.co have no mailbox**, so the portal is the only channel and it only works if the person already came. Anita does not open the portal on a Monday morning; she hears from a friend on Thursday. I have **no count** of how many notices go unread today (baseline unknown, measure first).

## 3. Competitors (whole products, only on evidence)

| Capability | What they do | Label | What we do |
|---|---|---|---|
| Push for actions (greytHR) | On by default for leave apply, forward, regularisation and leave approved. Admin can switch on more event types. The employee turns it on or off in the **phone's own settings**. Quiet hours and lock-screen text not mentioned. | read, 22 Dec 2026 (greytHR help, per the UX scan) | Per-person opt-in in the portal; fixed generic text |
| Push for reminders (Keka) | Admin sets event triggers. Clock-in and clock-out reminders by push, leave and penalty reminders by email. Employee mute option not found. | read, 22 Dec 2026, search summary only (the article gave a 403) | Notices only at first |
| Frappe HR standard | Not checked for web push. DevOps read Frappe's own push: it goes through a relay and Firebase tokens, built for the Android route. | proven (local bench only, Frappe 16.33.1) | Direct web push, our own key |
| Zoho People, Darwinbox, HiBob, CatalystOne | **No evidence found.** I use nothing from them. | none | none |

**What we will deliberately NOT do that the two I could read do:** (1) leave the off switch to the phone's system settings, which a frontline worker will not find; (2) let an admin switch on push for every event with no employee choice; (3) put names, pay or reasons on the lock screen. Why it is better for our user: a shared, cheap phone and an HR head who answers "why did my phone show my salary?" are the real risks. **I have no evidence that competitors fall short on lock-screen text; they did not say.**

## 4. Three ways to solve it

- **Conventional:** a push for every event type, as greytHR does. Rejected: work owed is not stored, so each type needs its own new trigger.
- **Better:** push only for stored notices, through one hook on a new notice row.
- **Reimagined:** AI-written summaries. **Refused**: not needed, and words must stay fixed and generic.
- **Could we not build it?** A "turn on email" route is not available: email is muted. The Frappe relay is not a fit (§8).
- **I propose "better"**, on the cost ladder: **new code, plus one new DocType** (a table of phone subscriptions). Cheaper rungs rejected: *configuration* — Frappe's push settings only drive the relay; *customisation* — no existing field holds several browsers per person.

## 5. Kano class and demand

**Performance, drifting to Must-be — proxy, not a survey.** Evidence: two reference products ship push for HR events (greytHR, Keka; read 22 Dec 2026); here it is also the only channel outside the portal. Demand evidence: **one request, yours, 22 Dec 2026 (seen). No tenant or demo request is recorded** that I could find. That is thin. A tenant asking would raise it; a pilot where under 10% turn it on would lower it.

## 6. Persona enhancements through the portal

| Persona | Idea | Job it serves | In this slice? | Why |
|---|---|---|---|---|
| Employee | Push for a notice HR sends | Know without opening the portal | **Yes** | Rows already exist; cheapest |
| Employee | A calm ask card on the Notices page; never at load or sign-in | Allow rate, no blocked permission | **Yes** | Without it the slice fails |
| Employee | Turn off in the portal, one tap, plus a line about Chrome settings | Control | **Yes** | Needed to ship |
| Frontline on shared phone | Off by default; card shows "On this phone, for Anita"; sign-out removes the push | Wrong person must not get a notice | **Yes** | ⚠ COMPLIANCE |
| Frontline | Hindi wording | Own language | **No, later** | All users are "en" today; no unreviewed machine Hindi |
| Line manager | One grouped push "3 requests are waiting" | Approve in one action | **Later** | Work owed is not stored; needs a new trigger per request type |
| HR Manager | Company switch, off by default, plus a count of people who turned push on | Roll out without watching individuals | **Yes** | Count only, never who read what |
| HR Manager | Push for joiner steps, data to review | Month-end | **Later** | Same trigger problem |
| CXO | Anything | One trusted number | **No** | A figure on a lock screen is a leak |

## 7. The WOW

Anita's phone is locked in her pocket, Chrome closed. HR sends the Friday-holiday notice. **Within a minute her lock screen shows: "Alvora — You have a new notice."** She taps it; the portal opens on **Notices** with the holiday notice at the top.
The ask, a week before, on her Notices page: *"Get a buzz on this phone when HR sends a notice. We only say 'You have a new notice.' We never show pay, leave reasons or names. You can turn it off here at any time."* Buttons: **Turn on for this phone** · **Not now**. After yes: *"On for Anita on this phone."* iPhone line: *"On an iPhone, first add Alvora to your Home Screen."* (iPhone rule: from memory, **[recall — verify]**.)

## 8. Thin slice

| Pile | Items |
|---|---|
| **Needed to validate** | Push for announcements only (one writer, `announcements.py` `_write_rows`; see Q1). The ask card, turn-off, "On this phone, for <name>". Sign-out removes that phone's push. A push listener and tap handler added to the portal's service worker. One new table of subscriptions. Company switch and stop-all switch. HR head-count. A log line per send (who, when, result; no words). |
| **Needed before shipping** | Direct web push with our own key pair (DevOps: Frappe's relay goes through Firebase and is built for the Android route; dev and production versions not checked). One library added to `requirements.txt` (needs an image rebuild). Dead phones deleted on a "gone" answer. Send through the background queue, never inside a save, so a failed push cannot break the action that caused it. Counsel's view on the ask wording (Q12). |
| **Later** | Manager approvals push; other notice kinds; Hindi; quiet-hour times per person; push in the Android app. |
| **Not doing** | Per-event settings screen; a push dashboard; digest fallback; pictures or buttons in a push; push on the check-in page worker; per-tenant keys; any nginx change (DevOps found none needed). |

**Out of scope, plainly: push inside the Android phone app (`mobile/field-app`).** Its My HR page is an Android WebView, and a WebView cannot receive web push. That app needs Firebase Cloud Messaging, a new permission and a new build. It is a separate slice and is not a first instalment of this one: this slice stands alone on Chrome (Android, desktop, a home-screen portal; iPhone only when added to the Home Screen).

**Run side (DevOps §1):** free web push service; no new container or vendor; cost is build time, an image rebuild, one library to patch and **one new secret to guard**. DevOps red flags carried: P1 no kill switch (so the stop-all switch comes first); P2 lock-screen text; P2 shared browser; P2 the key pair does not exist yet (**creating it needs your word**); P3 the scheduler ticks about every 4 minutes, so a push sent from a scheduled job can be minutes late (event-triggered ones are not); P3 silent failure matters because it is the only channel; not checked: dev and production Frappe versions, and whether workers may reach push services outbound.

## 9. Success measures

| Measure | Baseline | Target | How |
|---|---|---|---|
| **Adoption:** share of people with a portal login in the last 30 days who turned push on, per company | baseline unknown | at least 40% in the pilot company after 4 weeks `[ASSUMPTION]` | count of subscription rows by person |
| **Speed (outcome):** median time from a notice to its first read, push-on group vs push-off group, shown only for groups of 5 or more | baseline unknown, measure first | push-on group clearly faster; I will not set a number before the first reading | read time already stored on notices; compared in aggregate, never per person |
| **Quality:** pushes that reach a different person than the one who turned them on | 0 expected | **0** | test plus support tickets |
| **Annoyance:** people who turn push off within 14 days | unknown | under 15% `[ASSUMPTION]` | turn-off count |

No AI in this slice, so no acceptance-rate measure.

## 10. Thriving-workplace lens

- **Engagement:** people hear what HR said, when it was said. Small but felt.
- **Collaboration:** no effect in this slice.
- **Inclusiveness:** helps those who do not open the portal. Excludes the Hindi-first (English only) and iPhone users who have not added to the Home Screen. Said plainly.
- **Transparency:** makes a notice visible sooner, not new data. The HR count is a head-count, never who read what.

## 11. Regulatory read (four lines)

1. **Regime:** DPDP (consent and notice for a new device-level channel); no AI.
2. **Whose duty:** the employer's (our customer). A per-person opt-in with plain words and a company switch helps them discharge it.
3. **What is new:** a new stored item per person (a browser address and two keys), a new channel to a person's lock screen, and a new send log. ⚠ COMPLIANCE: whether an in-portal opt-in is enough consent, and whether the push address is personal data we must delete on leaving. Decide: **named compliance owner is still a TODO** in `product-context.md`; I suggest you ask counsel. Blocks: switching on any real tenant.
4. **Honest downside:** a push to the wrong person on a shared phone. On the front page we would defend it only with generic text, opt-in and sign-out removal.

## 12. Persona scenarios

Status key: **decided** = my recommendation is in the build unless you object; **ask** = needs your answer (number from §14).

### Cross-functional impact
| Scenario | Persona | Effect, size | Status |
|---|---|---|---|
| A person leaves or login is disabled | Employee, HR | Their pushes must stop and their phone's row must go. Size: medium if missed. | **decided** (no push to a disabled login; row removed) |
| Manager changes or a transfer to another company mid-flow | Employee | The push is tied to the person, and the company switch is read at send time. A transfer to a company with the switch off stops pushes. Small. | **decided** |
| Notice written by other features (grooming marks, held-day reminders, loan reminders, punch-fix result) | Employee, HR | If every notice row pushed, a held-day reminder could buzz daily for something a person cannot fix. Size: large for annoyance. | **ask** Q1 |
| Email stays muted | HR | Push does not replace the bell, which stays the full record. | **decided** |
| Exports and reports | HR | Push log holds no words. No change to reports. | **decided** |
| Payroll, attendance, appraisals | — | None; no pay figure ever sent. | **decided** |
| A push sent from a scheduled job | Employee | Can be minutes late (4-minute tick). | **decided**; accept |

### Persona usage bias
| Scenario | Persona | Effect, size | Status |
|---|---|---|---|
| Shared phone, second person signs in | Frontline | Anita's phone shows Anita's notices to Ravi. Size: large. | Sign-out removal **decided**; "never signed out" is **ask** Q3 |
| One person on a phone and a laptop | Employee | Several subscriptions per person; turn-off must remove all or say which. Small. | **decided**: turn-off removes only this device |
| Person taps "Block" in Chrome | Employee | The ask card cannot ask again; show a plain "Turn on in Chrome settings" line. Medium. | **decided** |
| iPhone user | Employee | Card looks broken unless told about Home Screen. | **decided** (the line in §7) |
| Hindi-first user | Frontline | English text only. | **ask**: later, out of this slice |
| Never opens Desk, HR works in bulk | HR | The switch and count must be on one screen they can find. Where is for design. | **decided** |
| Manager with 40 reports, CXO once a month | Manager, CXO | Not pushed anything in this slice. | **decided** |

### Persona psychology
| Scenario | Persona | Effect, size | Status |
|---|---|---|---|
| "My company is watching my phone" | Employee | Words must say what is and is not sent; no read tracking per person. Medium. | **decided** |
| HR sees who turned push on | HR, Employee | Individuals may feel judged for refusing. Count only, groups under 5 hidden. | **ask** Q7 |
| Push to a blocked or off person | Employee | They simply are not told; the off switch must say so in plain words. | **decided** |
| Someone ignores or turns off push | Employee | No blame, no repeat push, no marking of "ignored". | **decided** |
| A manager asks HR "did she see it?" | Manager, HR | Refused: no per-person read-after-push view. | **decided** |
| Night buzz | Frontline | Feels like work after hours. | **ask** Q6 |

## 13. Workflow flowchart

The same chart is in `/Users/mac/hr-app/docs/slices/201-portal-chrome-push/01-flowchart.mmd`. Open branches are marked OPEN with the question number from §14.

```mermaid
flowchart TD
  EX["EXAMPLE. Anita Verma packs orders at a made-up distributor. Last week she tapped Turn on for this phone. On Monday HR sends a notice: Holiday on Friday. Her phone is locked in her pocket."]
  EX --> S1["HR sender sends the notice. Every person in the audience gets it in the bell, as today."]
  S1 --> D1{"Is push switched on for Anita's company?"}
  D1 -- "No" --> B1["Notice stays in the bell only. Nothing else happens. Same as today."]
  D1 -- "Yes" --> D2{"Has Anita turned push on for this phone?"}
  D2 -- "No" --> B1
  D2 -- "Yes" --> D3{"Is the stop-all switch on? OPEN Q9"}
  D3 -- "Yes" --> B1
  D3 -- "No" --> D4{"Is it night, 9 pm to 7 am? OPEN Q6"}
  D4 -- "Yes, and we skip it" --> B2["No push. Notice waits in the bell. Anita may see it only in the morning."]
  D4 -- "No" --> D5{"Is Anita still an active employee with a working login?"}
  D5 -- "No, she has left" --> B3["No push. Her phone's push is removed."]
  D5 -- "Yes" --> S2["Her phone shows: You have a new notice in Alvora. No names, no pay, no reasons."]
  S2 --> D6{"What does the phone's push service say?"}
  D6 -- "Delivered" --> D7{"Does Anita tap it?"}
  D6 -- "This phone is gone or Anita blocked it" --> B4["The push for that phone is deleted. The bell still holds the notice. Anita sees a plain line in her profile: push is off on this phone."]
  D6 -- "No answer, service down" --> B5["Nothing reaches the phone. The send is written in a log, without the words. The bell still holds the notice. OPEN Q10: how soon does anyone notice a dead channel?"]
  D7 -- "Yes" --> S3["The portal opens on Notices. If Anita is signed out she signs in first, then lands on Notices."]
  D7 -- "No, she ignores it" --> B6["The notice stays unread in the bell. No second push, no repeat."]
  S3 --> E1["Tapping the push does not mark anything read. The Notices page does that, as today."]
  SH["SHARED PHONE. Anita lends her phone to Ravi, who signs in as himself."] --> D8{"Did Anita sign out first?"}
  D8 -- "Yes" --> S4["Anita's push for this phone is removed at sign-out. Ravi sees the ask card for himself. He decides."]
  D8 -- "No, her sign-in stays" --> B7["Pushes for Anita keep arriving on that phone. Generic words limit the harm. OPEN Q3: is that acceptable?"]
```

**Who may act, who waits.** HR sender: sends; everyone waits for the company switch. Anita: the only person who can turn on her own phone; HR cannot turn it on for her. HR Manager: sets the company switch and sees the count. Nobody else acts.

## 14. Decisions for you (one list, my recommendation first)

| # | Question | Recommendation |
|---|---|---|
| 1 | Which events push? (UX and DevOps both asked.) | **Announcements only**, behind an allow-list of notice kinds so more can be added one at a time. Not held-day, loan or grooming notices (nag risk). Manager approvals later: work owed is not stored. |
| 2 | Per-person opt-in plus a per-company switch, both **off by default**? | **Yes.** |
| 3 | Drop a person's push on that phone at sign-out? And accept that someone who never signs out keeps receiving? | **Yes, drop at sign-out.** Accept the rest with generic text; show "On this phone, for <name>". |
| 4 | Send direct with our own key, not Frappe's relay? | **Yes, direct.** The relay sends notice text through a third party and is built for the Android route. |
| 5 | One key pair **per environment** (dev, production), not per tenant? Who holds the secret? | **Yes, per environment**; kept in site config, set by hand with your approval; never in code or logs. Rotating makes everyone allow again. |
| 6 | Quiet hours? | **Send nothing 9 pm to 7 am** as a fixed rule; the notice still sits in the bell. Honest cost: a night notice is not pushed at all. |
| 7 | May HR see **how many** people turned push on? | **Yes, count only**, hidden for groups under 5; never who, never who read. |
| 8 | Lock-screen text? | **One fixed line: "You have a new notice in Alvora."** No names, pay, reasons or notice title. |
| 9 | A stop-all switch settable without a deploy? | **Yes.** Build it first; it is the rollback. |
| 10 | Who watches for a dead channel, and how? | A log line per send (no words) plus HR sees "last successful send" beside the count. Owner: you to name. |
| 11 | Pilot order? | **dev.alvoraa.co with test people first.** Then one tenant, chosen by you, with an HR contact who will report back. I have not checked tenant sizes. |
| 12 | ⚠ COMPLIANCE: does the ask wording count as consent under DPDP, and is the stored push address personal data to delete on leaving? | Ask counsel before any real tenant switches on. Owner: you. Not a blocker for dev. |

## 15. Risks and the honest downside

1. Wrong person on a shared phone (§12). 2. A bug in the push listener sits in the same file that keeps the portal installable; the worker is never cached, so a fix reaches phones at once (DevOps F3). 3. Outbound traffic to push services may be blocked: silent no-send; test from a dev worker (not checked). 4. Low opt-in makes the whole idea moot: cheapest test is the dev pilot. 5. A leaked private key lets anyone send as us. 6. Support tickets: "I turned it on and got nothing" (night rule, blocked in Chrome, iPhone not on Home Screen, company switch off). Cheapest way to learn before full build: ship the ask card and subscription table to dev test users first.

## Subtract pass

Removed from the brief: push for manager approvals, joiner and data-review pushes, Hindi, per-person quiet hours, a push dashboard, a digest fallback. Kept: one event kind, opt-in, two switches, one table, one library. If you accept only a smaller slice, drop the HR count and quiet hours: the slice still works.

## Open questions

All in §14. Decisions that block: Q4 and Q5 block starting the build; Q12 blocks switching on a real tenant; the rest improve the design.

## Assumptions

- `[ASSUMPTION]` Announcements are the notice kind HR cares about first; no tenant has told me so.
- `[ASSUMPTION]` Targets of 40% opt-in and under 15% turn-off; no baseline exists.
- `[ASSUMPTION]` iPhone web push works only from the Home Screen (**[recall — verify]**).
- `[ASSUMPTION]` Chrome on Android, desktop and home-screen installs behave alike (not tested).
- Not checked: dev and production Frappe version; outbound network; the checkout's currency against `origin/dev`; real counts of notices per person.

## Kill criteria

Stop and rethink if any of these is seen: (1) one confirmed push to a person other than the one who turned it on; (2) under 10% of eligible people turn it on in a pilot company after 4 weeks; (3) more than 25% turn it off within 14 days; (4) workers cannot reach push services and the cause cannot be fixed in the slice; (5) the new listener stops the portal from installing or loading; (6) counsel says an in-portal opt-in is not enough consent.
