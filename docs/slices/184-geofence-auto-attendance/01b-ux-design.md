---
slice: 184-geofence-auto-attendance
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-17
status: draft
inputs: [01-product-brief.md, 01d-counsel-answer.md, 01a-ux-opportunities.md, 07-devops-inputs.md]
---

# 184 - UX design: Boundary Check

Mode: design · Risk tier: 1 (location, consent, pay) · Status: **draft for Surbhi's decision**
Prototype v1 (clickable, made-up people only): `/Users/mac/hrlocal-data/prototypes/184-geofence-auto-attendance/prototype-v1/index.html`, same file in `docs/slices/184-geofence-auto-attendance/prototype-v1/index.html`. **Not published: no Artifact tool in this run. The lead session publishes it.**

**Label key:** *proven* = I read the file or measured it · *inferred* = my reading, not run · *not checked* = I did not look.

## v5 changes (18 Dec 2026): two blocks move into the briefing

Prototype v5: `prototype-v5/index.html` (copy in `/Users/mac/hrlocal-data/prototypes/184-geofence-auto-attendance/prototype-v5/`). v1-v4 kept. **Not published: no Artifact tool in this run.** Her instruction: *"move them into the briefing script."*

- **Removed from the offer:** "Why the hours are so wide - this is for you" and "If anything goes wrong". Both now live in `01f-briefing-script.md` (lines 6-7 and 11-12).
- **Kept on the offer:** "It stops as soon as you leave" (counsel's wide-window approval depends on it), counsel's two lines, the Yes and No pair.
- **Home unchanged:** the waiting line still says "Boundary Check can check from 6:30 am to 5:00 am today. It stops once you leave." The "phone said nothing" screen keeps its "ask HR to fix the day" line, because that is where a flat battery lands.
- **Offer height after the cut:** 668 px of content in a 493 px window in English (624 in Hindi), down from 1,014 (882). Still about 1.4 screens, so it still scrolls a little, with Yes and No fixed at the foot.
- **Cost, said plainly:** the worker no longer sees the hours explanation in the app. It reaches them only if the briefing is delivered well. Home still shows the hours with no reason beside it.

## v4 changes (18 Dec 2026): counsel's two lines (decisions 12 and 13)

Prototype v4: `prototype-v4/index.html` (copy in `/Users/mac/hrlocal-data/prototypes/184-geofence-auto-attendance/prototype-v4/`). v1-v3 kept. **Not published: no Artifact tool in this run.** No new block, so the offer is the same eight blocks.

| Where | Words |
|---|---|
| Offer, "What we never receive" (counsel line 1 leads it) | "We do not see or save where you go outside work. No map, no route, no list of places. Your location stays on your phone." |
| Offer, "If you say No" (counsel line 2 leads it) | "You can say no and use the Check In button or the attendance machine instead. Saying no will not cut your pay. Nothing else changes. We will not ask again." |
| Notice changed, "How long" | "Check-in times are kept for 5 years. A 'left' note that nobody confirms is deleted after 1 year. Photos are kept for the time your company has set." |

Reworded: "normal punch" became "the Check In button" (the word the worker sees on screen); "Where you are" became counsel's own sentence. Meaning kept: nothing outside work is seen or saved; saying no costs no pay and leaves both the button and the attendance machine. The wide-window block and "It stops as soon as you leave" are untouched, as both are load-bearing. "We will not ask again" matches the final refusal; the only later contact is the neutral notice-changed screen, which has no Yes or No. Nothing on screen ties consent to joining paperwork (the joiner sheet is paper). The one retention period shown is the 1-year note line above.

## v3 changes (17 Dec 2026): the safety net, in her words

Prototype v3: `prototype-v3/index.html` (copy in `/Users/mac/hrlocal-data/prototypes/184-geofence-auto-attendance/prototype-v3/`). v1 and v2 are kept. **Not published: no Artifact tool in this run.** Surbhi's answer to my two weaknesses: *"these are the edge cases for which they can always regularize their day."* "So you never lose a day" stays exactly as approved.

| Change | Words |
|---|---|
| Offer: new block after her three, green edge | **If anything goes wrong.** "A flat battery, no signal, or you stepped out and came back: ask HR to fix the day. It works the same as it always has. In My attendance, open the day and tap 'Add missing time'." |
| Home, phone said nothing: one more line in the status card | "Flat battery or no signal? Ask HR to fix the day. It works the same as always." |
| Hindi | Both are in the prototype. Native-speaker reviewed 18 Dec 2026, passed unchanged. |

Her three blocks are unchanged and in her order. Phrase reused: **"Add missing time"**, the button on a held or short day (`portal.js:6792`). "Ask HR to fix this day" also exists (`portal.js:7742`) but is the older correction form's Send button, so I used it only as plain speech ("ask HR to fix the day"), not as a button name. Field-app staff with no portal login are covered by "ask HR". Facts behind the net, checked by the coordinator: a dead phone leaves a Held day (existing held fix); a step-out leaves a short day (`punch_fix.can_be_short`, `punch_fix.py:270`).

**Screen length.** I tightened the offer (block gaps 12 to 8 px, heading 24 to 22 px, tighter block padding) and cut no content. It still scrolls: about 926 px of content in a 493 px window in English, 838 px in Hindi. Yes and No stay fixed at the foot. I cannot make eight blocks fit one 360 px screen without cutting words. The phone-said-nothing Home does not scroll (538 of 538 px).

## v2 changes (17 Dec 2026, after Surbhi's decisions in `00-decisions.md`)

Prototype v2: `prototype-v2/index.html` (copy in `/Users/mac/hrlocal-data/prototypes/184-geofence-auto-attendance/prototype-v2/`). v1 is kept. **Not published: no Artifact tool in this run.** Where v2 and the text below disagree, v2 wins; sections 5.2, 5.4, 5.5 and 8 are superseded on the points listed here.

| Change | v1 | v2 |
|---|---|---|
| Offer, hours | One block with the hours inside it | Three blocks in her approved words: **What your phone does** · **Why the hours are so wide — this is for you** (hours from `{a}` and `{b}`, "so you never lose a day", "the same stretch of hours the attendance machine already accepts") · **It stops as soon as you leave**. The middle block has a purple edge so it is not read as small print. |
| Home, waiting | "Boundary Check is on today, 6:30 am to 5:00 am." | "Boundary Check can check from 6:30 am to 5:00 am today. It stops once you leave." ("can" says the window is a ceiling) |
| Home, after "Left" | Note only | Adds "Boundary Check has stopped for today." |
| Option B | Review-bar toggle and a field-app button | **Removed entirely** (toggle, button and route). Words only; HR adds the time. |
| Decision 1 (window) | Open | **Closed by Surbhi: window stays wide, the screens say why.** |
| Decision 2 (Option A or B) | Open | **Closed: A.** |

Hindi for the three blocks was reviewed by a native speaker on 18 Dec 2026 and passed unchanged. **Home after an arrival** shows no window line, so nothing says the phone is still checking once the worker is in; the stop is stated only where it is true (waiting and after "Left").

**One weakness in the new wording, for you to weigh.** "It stops as soon as you leave" is true only for the day, and the accepted cost is that someone who steps out and comes back is not re-detected. A worker who leaves for tea at 3 pm and returns will read "stops as soon as you leave" and be right, but then the day has a "left" note and (if no OUT yet) a held day to explain. The note card already says nothing is cut. Also, the offer is now seven blocks long and scrolls on a small phone; Yes and No stay fixed at the foot, but the "why so wide" block is the second one a thumb meets. I kept her order. Also "never lose a day" is a promise: it is true for arrival, and for a phone that is alive. If the phone is dead the day behaves as today, which the offer's "If you say No" block does not cover. Counsel should see the sentence.

## 1. Frame

Ramesh, a security guard on a cheap Android phone, forgets the morning scan. At a shop-floor briefing he is asked whether his phone may notice him arrive. Whatever he answers, he must still be paid, and must be able to see what the phone recorded.

Served: **frontline employee**. HR Manager: one extra line on an approval card they already use, and the setting. Manager: nothing, on purpose. CXO: nothing new. **One-way rule (product-context §2):** nothing here makes a manager's life easier by weakening the employee's. The manager gets no new view.

Not designed (you said so): map, manager view of movement, automatic check-out, any new screen that an existing one can carry.

## 2. What I read (proven, shared checkout `/Users/mac/hr-app`, branch `alv690-onto-main`; I did not run a diff against `origin/dev`)

- The consent surface is the **Android field app** (`mobile/field-app/web/index.html`, Material 3, `css/app.css`). Home, "location explained" (line ~375), Settings (~475) and "What this app records" (~500) are all there. The app has **no mention of held days**.
- The **fix screen is in the ESS portal**, not the field app: the "Add missing time" button, hour/minute/AM-PM lists and three reason chips (`portal.js:6792-6815`). The reason named "Forgot to Punch Out" exists only in the older reason list (`attendance_correction.py:94-103`). So **"pre-fill Forgot to Punch Out" means: pre-fill the live sheet's time and its chip "Forgot to scan"**. Please confirm that is what you meant.
- The notice has a built-in "notice changed" mechanism (`field_app_notice.py`, `what_changed`, version string). Its current line is "Nothing between punches. You are not tracked while you work." (lines 56 and 79).
- I did **not** open a phone or the running portal. Everything below is drawn from code and the prototype, not seen on a device.

## 3. Findings and the five asks

| ID | Ask | Needed? | Kind | Size |
|---|---|---|---|---|
| BC1 | Consent screen | Yes | New (one screen) + reuse of "notice changed" | S |
| BC2 | Permission step | Yes | Reuse of the existing "location explained" pattern; 3 outcomes | S |
| BC3 | Home after an automatic check-in | Yes | Change to existing status card; no new screen | S |
| BC4 | Departure note | Yes, **in two places** (field-app Home, ESS held day) | One card + pre-filled existing sheet | S |
| BC5 | Off switch | Yes | One row in existing Settings | S |
| BC6 | Notice rewrite | **Not asked, but unavoidable** | Reuse of the existing mechanism | S |
| BC7 | HR card line | **Not asked, but HR needs to know where a time came from** | One line on the existing card | S |

I would cut nothing from your five. I added two (BC6, BC7), each with a reason below.

## 4. Flow (every state)

```mermaid
flowchart TD
  A[Notice changed: honest rewrite, everyone re-agrees once] --> B{Has HR recorded the signed sheet?}
  B -- No --> Z[Offer never shown. App is exactly today's app]
  B -- Yes --> C[Offer screen: Yes and No, equal weight]
  C -- No, back, or close --> N[Ordinary Home. Never asked again. Settings still has the row]
  C -- Yes --> D[We explain before the phone asks]
  D -- Not now --> N
  D --> E[Phone's own screen]
  E -- Allow all the time --> G[Boundary Check is on. Home says so and gives the hours]
  E -- Only while using the app --> P[Cannot work yet: Open settings / Keep Check In]
  E -- Don't allow --> R[Off. Check In as before. Home says why]
  P -- Keep Check In --> H[Home: auto is off, why. Check In works]
  G --> W[Home, waiting]
  W -- phone notices arrival, day has no punch --> I[Home: Checked in by your phone]
  W -- phone silent --> S[Home: not marked yet, press Check In]
  I -- phone notices leaving, no real OUT --> L[Departure note. Day on hold, pay not cut]
  L -- worker or HR adds the time --> OK[HR approves, day paid]
  L -- nobody answers --> HOLD[Day stays held. Never filled in. Never cut]
```

## 5. Screens, with the exact words (English first; the prototype's Hindi was native-reviewed on 18 Dec 2026 and passed unchanged)

**5.1 Notice changed (BC6).** Title "The notice has changed". Box "What changed": "We added Boundary Check. It is your choice. If you say No, nothing changes for you." Row "What we do not record": "Where you go. We keep no map, no route and no list of places. Between presses of the button we never receive your location." Row "Who can see it": "HR and your manager see your check-ins. A 'left' note from Boundary Check is seen only by you and HR." Button "Agree and continue". This is the honest replacement for "Nothing between punches", and it is on the first screen the person meets. It is information, not the Boundary Check consent. Cost: everyone at that company re-reads it once.

**5.2 Offer (BC1).** Heading "Let your phone mark you in when you reach work". Five short blocks, each with its own bold lead: *What your phone does* (one check, inside or outside the boundary, only in your shift hours) · *What we receive* ("One word and a time, like 'Entered 10:21 am'. Nothing else.") · *What we never receive* ("Where you are. No map, no route, no list of places. That stays on your phone.") · *If you say No* ("Nothing changes. You press Check In as you do now. Your pay is the same. We will not ask again.") · *If you change your mind* ("Go to Settings. It is one tap, any time."). Under that: "HR has explained this to you in person." Two buttons: **"Yes, turn on Boundary Check"** and **"No, I will press Check In"**.
Equal weight is built, not hoped for: same component, same colour, same size, same type, stacked, neither pre-selected. **I measured it in the prototype: width, height, colours, font size and weight are identical for the offer, the "before the phone asks" screen and the "partly allowed" screen.** The same pair appears on all three, so a "No" is never a smaller or greyer thing anywhere. Closing the screen, Back or "No" are all the same answer.

**5.3 Permission step (BC2).** Before the phone asks: "Your phone will ask about location. Choose 'Allow all the time'. This lets your phone notice you reach work, even when the app is closed. It checks only during your shift hours." Buttons: "Continue" / "Not now, I will press Check In" (equal). Then the phone's own screen. Three outcomes, none a dead end:
- **Allowed.** "Boundary Check is on." One button "Go to Home".
- **Partly allowed (only while using the app).** "Boundary Check cannot work yet. Your phone allows location only while the app is open. For Boundary Check it must be 'Allow all the time'." Buttons "Open phone settings" / "Keep using Check In" (equal), and "Check In works exactly as before."
- **Refused.** "Boundary Check is off. Your phone did not allow location. That is fine. Check In works exactly as before. You can try again in Settings." One button, because no choice is left. No retry nag.

**5.4 Home (BC3).** The existing status card, reused. Check In (Check Out after an arrival) stays the biggest control in every state. States:

| State | Status card words |
|---|---|
| Said No | **Exactly today's Home. No Boundary Check line at all.** |
| On, waiting | "Not checked in yet today. Your phone will check you in when you reach work. Boundary Check is on today, 6:30 am to 5:00 am." |
| Checked in by the phone | Green, tick, and words: "Checked in · by your phone. 10:21 am. Your phone noticed you reach work. Not right? Tell HR." The list row says "10:21 am · Check In · by your phone". |
| Phone said nothing | "Your phone has not marked you in yet. Boundary Check did not notice you arrive. Press Check In." |
| Said Yes, but auto is off | Amber card: "Auto check-in is off. Your phone allows location only while the app is open. Press Check In as usual." Link "Fix in phone settings". Shown only to someone who said Yes. A decliner never sees it, so declining stays ordinary. |

"Not right? Tell HR." is words, not a button: a worker who disputes an automatic IN uses the route already on a paid day in the portal ("Something wrong? Tell HR"). I added no new write path.

**5.5 Departure note (BC4).** Field-app Home card, no red, no warning colour: **"Your phone noticed you left at about 4:20 pm."** "This is only a note. It does not change your pay. If you finished work then and did not scan out, HR will check the time with you." "Still working? Ignore this. Check Out when you finish." It never says "left early". Counsel's rule shows in the words: *the note is not a record, not a cut, not a scan.*
ESS held day (the existing panel, one new card): "Your phone noticed you left at about 4:20 pm. This is only a note. It does not cut your pay. It is not a scan." Then the existing "Add missing time" opens the existing sheet **already holding 4:20 PM and the chip "Forgot to scan"**, with the line "Filled in from your phone's note. Change it if it is wrong." and the existing "You left at 4:20 PM. It will be your OUT." Send, "Nothing changes until HR says yes", then the existing "Waiting for HR".
HR (BC7): on the existing approval card one line: "The time came from the worker's phone note: 'Left at about 4:20 pm'. It is a note, not a scan." If nobody answers, the day stays held and HR sees: "Phone note, no reply from the worker ... The day has one scan and stays on hold. Nothing was cut." plus, if the phone flagged it, "Check: the phone said it used a test location." Line for HR only: "Managers do not see this note." The mock flag is a prompt to look, never a penalty.

**5.6 Off switch (BC5).** Settings, a new section "Boundary Check": a row with a switch, a status line ("On · during your shift hours" / "Off · you press Check In") and "What Boundary Check does", which opens the existing "What this app records" with one new row and the phone-recorded times in today's list. Turning off is one tap, no confirm; a snackbar says "Boundary Check is off. Check In works as before." with "Turn on". Turning on again after a No goes to the Offer screen. This is also how a person who said No years ago can change their mind: the row is quiet, never a banner.

## 6. Two things I want to say plainly

1. **I did not use the word "tracking" anywhere, not even in "we do not track".** Counsel's sample sentence uses "does not track where you go". You asked for "Boundary Check, never Tracking" on every screen. I avoided the negated use too: "We keep no map, no route and no list of places." Counsel may want to see that choice.
2. **The honest cost of the promise change.** The old line is gone for everyone at a company that switches this on. I recommend the new notice shows only for such companies. If it shows for all, a worker at a company without Boundary Check reads about a feature that does not exist for them.

## 7. Privacy and accessibility

- Who sees what: the worker sees everything about themselves; HR sees the Entered time (as any punch) and the departure note; the **manager sees neither the note nor the answer to the offer**. Nothing here shows where anyone is.
- Tap targets 48 px or more (measured in the prototype: no button or list under 44 px, English and Hindi, light and dark). Body text 16 px, buttons 16-18 px. Words beside every icon. Colour is never the only signal.
- Hindi text ran longer with no overflow in the prototype (measured at 360 px, every screen, both languages, both themes). **I did not test at 200% text**: the prototype's own check for that was dropped, so this is *not checked*. The 24-px-in-a-48-px switch was checked for target size only.
- Machine-drafted Hindi needs native review. Counsel asked for local languages: the written notice must be reviewed by a native speaker **and** read aloud at the briefing.

## 8. ⚠ DECISIONS for you

1. **The window on Home.** With DTC's numbers (240 min before, 510 after a 10:30-20:30 shift) Home would honestly say "6:30 am to 5:00 am". A worker will read that as "all night". Counsel has not yet answered the follow-up on the wide window (`01e`). Options: (a) say it as it is; (b) narrow the window in the product; (c) stop watching for the day once "Left" has been sent. I recommend (c) with (a)'s honesty. Owner: you, then counsel.
2. **Option B: a field-app worker with no portal login cannot answer a departure note.** The portal sheet is the only place that fixes a time (*inferred*: field-app phones join by code; I did not check how many have a portal login). Option A (drawn by default): the note is words only; HR sees it and adds the time. Option B (review bar toggle): a button "Add 4:20 pm for HR" in the app opens the same sheet, which needs a new server call. I recommend **A for the pilot**, and B only if the pilot shows workers cannot reach HR. "Anyone can query it" is only fully true under B. Owner: you; engineer for B's cost.
3. **No answer to the offer = No, never asked again** (your working assumption). One consequence: a worker who closed the screen by mistake finds it only in Settings. I think that is right.
4. **"Forgot to Punch Out" is the older reason name** (see §2). I pre-fill the live chip "Forgot to scan". Please confirm.
5. **The offer appears only after HR has recorded the signed sheet** [ASSUMPTION]. This is brief decision 6 in practice. If you want the app to ask anyway, the legal basis is only the phone's tap.

## 9. What the business analyst must turn into acceptance criteria

- The Yes and No on the Offer, "before the phone asks" and "partly allowed" screens are the same component with equal size, colour and type; neither is selected on arrival.
- Back, close or no answer is recorded as No and the Offer is not shown again; Settings shows the row.
- A person who said No sees **no** Boundary Check line on Home.
- A person who said Yes but did not allow the permission sees the "auto is off" card and Check In still works.
- An automatic IN is shown as "by your phone" on Home, the "What this app records" list, My Attendance and HR's view.
- A departure note is never shown to a manager, never changes a punch, never changes pay, and is dropped if a real OUT exists.
- Fix sheet opens pre-filled with the note's time (rounded to the 5-minute step the sheet offers), editable, reason pre-selected, and nothing sent until the worker presses Send.
- Switching off in Settings stops the phone watching and needs no confirmation.
- No screen, export or message uses "tracking" for this feature; no screen shows a map, coordinates or a movement list.
- A new notice version replaces "Nothing between punches" for companies that have the switch on.

## 10. Usability test plan (High impact: consent by people with limited literacy)

Five housekeeping or security staff, not their supervisor present, in Hindi, on their own phones. Tasks: (1) say what Boundary Check does, in their own words; (2) say No and then find out how to say Yes later; (3) after an automatic IN, say who recorded it; (4) read a departure note and say whether it costs money. **Success:** 4 of 5 say "it does not follow me" and "No costs nothing". **Change the design if:** any worker says they would say Yes "because my boss is watching", or two read the note as a pay cut.

## Subtract pass

Removed: a "Listen to this" audio button (the briefing does the speaking), a Home reminder after a No, a banner on Settings, a separate "review departure notes" screen (the existing punch-fix route carries it), a countdown for the note, a 200% text switch I could not make honest. Kept all five asks.

## Not in this slice (yours to decide)

Audio on the offer screen · a per-site "who is ready" count for HR · a picture card per phone brand for "Allow all the time" · a Play Store version of the wording.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Decision 1 (the hours shown) | Surbhi, counsel | Home wording |
| 2 | Decision 2 (Option A or B) | Surbhi, engineer | Field-app departure card |
| 3 | Notice only for companies with the switch on? | Engineer, counsel | Notice version |
| 4 | Is "Forgot to scan" the right pre-filled reason? | Surbhi | Fix sheet |
| 5 | How many pilot staff have a portal login? | Engineer | Decision 2 |

## Assumptions

- **[ASSUMPTION]** No answer to the offer is a No, never asked again (yours).
- **[ASSUMPTION]** A phone that cannot report behaves as today; Home says so only when the app is opened and nothing is recorded (yours).
- **[ASSUMPTION]** An unanswered note leaves the day held and never cuts it (yours).
- **[ASSUMPTION]** The offer appears only after HR has recorded the signed sheet.
- ~~**[ASSUMPTION]** Hindi wording is a machine draft.~~ **Closed 18 Dec 2026:** native-speaker reviewed, passed unchanged.
- **[ASSUMPTION]** The "last Exited of the day" is the one shown (brief decision 2).

## Handoff note

The surfaces are two: the Android field app (consent, Home, Settings, records) and the ESS portal (the existing fix sheet, pre-filled). Do not build a new screen for the note; it is a card on an existing Home and an existing held-day panel. The one hard rule for the build is the equal weight of Yes and No: reuse one button component for both. Please do not let a server message or an error code print "tracking" or a coordinate. The prototype is drawn from code, not from a running device.
