---
slice: 201-portal-chrome-push
artifact: 01b-ux-design
author: hrms-ux-designer
date: 2026-12-22
status: draft (prototype v4 words for everything-to-the-bell, awaiting her yes; prototype v3: layout agreed at v2, words changed 22 Dec; v1 sections marked superseded below)
inputs: [00-source-request.md, 00-decisions.md, 01-product-brief.md, 01a-ux-opportunities.md, 07-devops-inputs.md, .claude/context/ux-learnings.md]
---

> **Correction, 23-24 Dec 2026 (wins over the text below).** The HR card's "last good send" lines, W-37, W-38 and W-39, are **withdrawn and not built** (her decision, 23 Dec). "Not now" is remembered on the server per login, not in the browser. New line on the employee strip (her yes, 24 Dec): "Could not turn off. Nothing changed.", shown only when turning off failed at both the server and the browser. See `00-decisions.md`.

# 201 - Chrome push for the portal: UX design (v1)

**Risk tier: 1** (a line on a lock screen, and who gets what on a shared phone).
**Prototype v1:** `docs/slices/201-portal-chrome-push/prototype-v1/index.html` (copy: `/Users/mac/hrlocal-data/prototypes/201-portal-chrome-push/prototype-v1.html`). **Not published: I have no Artifact tool in this run. The lead session publishes it.** Open it in Chrome; the Screens, Flow and Words buttons at the top switch view.


## 0c. v4 (23 Dec 2026): scope widened to everything that goes to the bell

**What changed.** She decided that everything that goes to the portal bell also goes to the phone, and both halves are in this slice: the 8 kinds of saved notice and work waiting for you (`00-decisions.md`, "Scope change" and "Brief v2 gate"). The v3 words were agreed for "HR notices only", so **only the words that name that scope are reopened**. Layout is unchanged. **Prototype v4:** `docs/slices/201-portal-chrome-push/prototype-v4/index.html` (copy outside the repo: `/Users/mac/hrlocal-data/prototypes/201-portal-chrome-push/prototype-v4.html`). Not published (no Artifact tool in this run). Two review switches were added to its top bar: **Lock-screen option** (L3 or L2) and **Daily limit** (not adopted or 5 a day). Both change words only.

**Changed words (v3, which she agreed, to v4, which she has not seen).** Ids are unchanged.

| Id | v3 | v4 |
|---|---|---|
| W-1 | Get HR notices on this phone | Get notifications on this phone |
| W-2 | ...when HR or management sends you a notice. | This phone will show a notification when something new comes to your bell, such as a notice or work waiting for you. |
| W-3 | We never send your pay, your leave reasons or your approvals this way. | It never shows your pay, anyone's name, a reason, or what it is about. (The old line was false once work waiting is pushed. The new one says what is never shown, not which category is never sent.) |
| W-4 | ...only says "You have a new notice." ... | ...only says "You have something new." ... (L3; with L2 see W-49) |
| W-9 | ...when HR sends you a notice. Every notice is also in the bell. | This phone shows a notification when something new comes to your bell. Everything is also in the bell. |
| W-10 | ...A notice sent at night waits in the bell. | ...Anything new at night waits in the bell. |
| W-13 | Notices on this phone are off | Notifications on this phone are off |
| W-22 | Every notice is still in the bell... | Everything is still in the bell... |
| W-23 | To get notices on an iPhone... | To get notifications on an iPhone... |
| W-25 / W-26 | Notices are on / off for this phone. | Notifications are on / off for this phone. |
| W-28 | You have a new notice | You have something new (L3 only; see the lock-screen section) |
| W-30 | ...when HR sends a notice. It only says "You have a new notice."... | ...for what comes to their bell: notices and work waiting for them. It never shows names, pay or what it is about. Each person chooses for themselves. (Written so it is true under L3 or L2.) |
| W-34 | ...Notices are still in the bell... | ...Everything is still in the bell... |
| W-40 | ...notices are still in the bell... | ...everything is still in the bell... |
| W-43 | Get HR notices on this phone? | Get notifications on this phone? |

**New ids, after W-46:** W-47 "You have a new notice" and W-48 "Something is waiting for you" (the two L2 lines); W-49 (W-4 for L2: "The notification only says "You have a new notice" or "Something is waiting for you." You can turn it off..."); W-50 (W-10 if a daily limit is adopted, see the limit section).

**Read and left unchanged, and why.** W-5, 6, 7, 8, 11, 12, 14 to 21, 24, 27, 29, 31 to 33, 35 to 38, 44 to 46: say nothing about the scope. **W-29** "Phone notifications": already general. **W-37, W-38** "Last notification that reached a phone": already general. **W-39** "If this time did not move after a notice you sent by day...": HR can still test by sending a notice, so it stays true. **W-41, W-42** (night hints on Send a notice): they speak to the person sending a notice about that notice, so they stay true; they say nothing about other kinds and need not. The PM's "should check" list: all of W-10, 13, 22, 23, 25, 26, 34, 40 needed a change (table above). **W-3** was a "must" and changed.

**HR card (W-29 to W-40).** Only W-30, W-34 and W-40 named the old scope. After the edit the card says what people get (notices and work waiting) and that it never shows what it is about. Measured card height: 556 px on a 360-wide phone with the longer W-30 (v3: 516). It is a settings screen, not under the 10% rule.

**Strip title.** The ask strip title is now 31 characters (v3: 28). **I checked and v3's title already ran on two lines at 360 px, in the same 62 px strip; v4 is also two lines in 62 px.** The lead asked for one line; I could not meet that without dropping words, and the height rule (about 10%) is what matters and holds. If she wants one line, the only candidate is "Get notifications here" and I do not recommend it (it loses "this phone").

### Lock-screen line (she chooses L3 or L2)

Drawn as two scenarios, "12. Lock screen, option L3" and "12b. Lock screen, option L2". Both are fixed text, no names, pay, reasons, titles, and never the kind. The title line stays "Alvora" (W-27).

| | Words (candidates, at most three) | Recommendation |
|---|---|---|
| **L3: one line for everything** | **"You have something new"** (recommended); "Something new is waiting for you"; "Open Alvora to see what is new" | **I recommend L3.** True for every kind. One tag, so a second push replaces the first and the lock screen never stacks. An onlooker learns only that Alvora has something for this person. |
| **L2: two fixed lines** | Notices: "You have a new notice" (the agreed W-28 words). Work: "Something is waiting for you" (recommended); "You have work waiting for you"; "You have something to do" | Tells an onlooker slightly more: it shows whether this is a notice or work. "Work waiting" hints that this person has things to decide, which is more than a notice does. Two tags, so up to two lines can stack. Gain: the person can tell a notice from a task without opening. |

Why L3: the one-way rule and shared phones argue for telling a bystander the least; the gain of L2 is small because the Notifications page lists what needs you first. **She decides.** (Recommendation, not tested with users. Experiment: the usability test plan, task 2, can ask five people which line they would want.)

### Where a tap lands

**Both land on the Notifications page.** Proven by reading `origin/dev` (e6b5af8e): the bell button is `onclick="switchPanel('notifications',null)"` (`frame.html:189`), and the page `panel-notifications` shows three groups in a fixed order: what needs you, notices from HR, what you are waiting on (`parts/notifications.html` comment). That one page holds both halves of the bell, so there is no second page to invent. A row on that page already opens its own screen (for example Approvals, Policies or Team; `HM_SCREEN` in `portal.js` at about line 9300). With L3 (one line) the tap lands on Notifications too. I did **not** propose a deep link to the "To do" filter: whether the page can be opened on that filter from outside is not checked, and the page already puts work first. Prototype: "13. Tap a notice" and "13b. Tap work waiting".

### A daily limit (⚠ DECISION 7)

Not decided by her; the brief proposes 5 a day as a guess. **If adopted, I recommend the smallest honest answer: fold it into one existing line, not a new screen.** W-10 becomes W-50: "No notifications between 9 pm and 7 am, and no more than 5 in a day. Anything else waits in the bell." It lives in the On sheet (not the strip, which stays 62 px). Without it, a person who sees a sixth item in the bell and no notification would think push broke. If not adopted: nothing changes and W-10 stays. **Owner: Surbhi (the number is hers). Switch "Daily limit" in the prototype's top bar to see it.**

### Measured in prototype v4 (headless Chrome via Playwright, Chrome channel, phone frame 372 px wide including its border, desktop frame 980)

- Ask strip: **62 px = 8.4% of 740** in every state: ask, explain, Chrome asking, turning on, on, on-details, failure, blocked, blocked-steps, not supported, iPhone. The off line is **52 px (7.0%)**. Same in L3, L2, with and without the limit, light and dark (448 views). **Max 62 px.**
- Night hint on Send a notice: 60 px (unchanged). HR card with the stop-all banner is taller than before; the stop-all screen frame is 857 px high in total.
- Words: "buzz" appears **0** times. External URLs in the file: **0**. Script errors: **0**. Script syntax checked with `node --check`.
- **Not clean:** my scan found 3 buttons under 44 px on the HR screens and the send form, and 1 text under 12 px on desktop. **I ran the same HR check on v3 and found the same 3 buttons, so they are not new**; the 12 px item I did not trace. Not re-run: 200% text, TalkBack, keyboard-only.

### What the analyst must turn into acceptance criteria (added)

(1) Strip and sheet words are exactly the v4 table once she agrees them. (2) Lock-screen text is one of two fixed forms she picks, never varies by kind, person or content. (3) A tap from either push lands on Notifications. (4) With the limit adopted, the sixth item in a day produces no notification and still shows in the bell, and W-50 is shown. (5) No word in the product says "HR notices" as the only thing that is pushed.

## 0. v2 (22 Dec 2026): her feedback, and what changed

**Her words on v1:** "it is taking almost 60 percent of the phone screen it should not expand more than 10% of the screen". **Measured in v1 (360x740 phone, drawn at 348 px inner width):** ask card 346 px = **46.7%**; On 320 px (43%); failure 377 px (**51%**); blocked 237 (32%); iPhone 190 (26%); not supported 165 (22%). She saw about 60%, probably on a real phone with larger text; the direction is right either way. **Rule now in `ux-learnings.md`: an ask or prompt card never takes more than about 10% of the phone screen (74 px on 360x740).**

**Prototype v2:** `docs/slices/201-portal-chrome-push/prototype-v2/index.html` (v1 kept untouched). Not published (no Artifact tool); the lead session publishes.

**The pick.** The ask is now **one strip**: "Get a buzz for new notices" on the left, **Not now** and **Turn on** on the right. **Tapping Turn on opens a short sheet** ("Buzz this phone for new notices?") holding the three explanation lines (what is sent, what is not, the fixed line) and **Continue**. Continue opens Chrome's own box. So the explanation is always read before Chrome asks, and the strip stays small.
**Rejected:** a "What is sent?" link in the strip (optional, so some people would reach Chrome's box unread, and a 44 px link would push the strip over 10%); showing the explanation in the strip by default (that was v1). **Cost:** one more tap (Turn on, Continue, Allow = 3 taps after the page opens, was 2).

**Every other shape follows the same rule: the strip never grows; anything longer opens in the same bottom sheet.** On: tick-free strip with a green edge, "On for this phone, for Anita", "Sign out removes this."; tap it for the two longer lines and Turn off. Off: the same one quiet line. Blocked: strip + **How to fix** (steps in a sheet). Not supported and iPhone: one strip, details in a sheet, no action button. Failure: one line + Try again.

**Measured in v2 (360x740 phone; inner width 360), strip heights:**

| State | v1 px (%) | v2 px (%) |
|---|---|---|
| Ask | 346 (46.7) | 62 (8.4) |
| Chrome asking / turning on | 346 | 62 (8.4) |
| On | 320 (43.2) | 62 (8.4) |
| Off line | 52 (7.0) | 52 (7.0) |
| Failure | 377 (51.0) | 62 (8.4) |
| Blocked | 237 (32.0) | 62 (8.4) |
| Not supported | 165 (22.3) | 62 (8.4) |
| iPhone | 190 (25.7) | 62 (8.4) |

**None is over 10%.** Sheets (opened by a tap, modal, not on the page): On 251 px, Not supported 165, iPhone 213, explain sheet about 300. Taps are 44 px or more and text 12 px or more on all screens at phone and desktop, light and dark (0 past the edge, 0 clipped; script, one look). **HR card** (settings screen, not under the 10% rule): about 516 px at 360 wide when on (was longer; I shortened W-30, W-39, W-40), 649 px with the stop-all banner. **Night hint:** 60 px (8%), shortened (W-41, W-42). **Words:** W-1, W-4, W-5, W-12, W-15, W-30, W-39, W-40, W-41, W-42 reworded; new **W-43** (sheet title), **W-44** (Continue), **W-45** (How to fix), **W-46** (Close). Ids unchanged.

**Superseded by v2:** section 3 decision 1's "ask card" and section 4 step 2 (now strip, sheet, Chrome), section 6 "Ask card", "On", "Blocked" bullets, and "3 taps" in section 11. Everything else stands.
**New thing for her:** the strip's second tap is the cost of keeping it small. If she prefers the explanation to be optional (a link), say so; I recommend against it.


## 0b. v3 (22 Dec 2026): plainer words, layout unchanged

**Her words on v2:** "the text is difficult to understand what it means 'get a buzz..' simplify it the rest is fine". The v2 layout is agreed. **Prototype v3:** `docs/slices/201-portal-chrome-push/prototype-v3/index.html` (v2 and v1 untouched). Not published (no Artifact tool).
**Rule (now P13 in `ux-learnings.md`):** no slang or figurative verbs for what the phone does. Say the plain thing. "Notification" is the word Chrome's own box and Android settings use, so we use it. The portal's page stays "Notifications"; for the thing the phone shows we say "a notification" or "on this phone". The word "buzz" appears nowhere now (checked by search). Lock-screen text stays "You have a new notice": it is already plain.
**Strip heights are unchanged: 62 px (8.4%) in every strip state; off line 52 px; HR card 516 px (649 with the banner); night hint 60 px.** 0 problems in the scan of all screens (edge, clipping, 44 px taps, 12 px text).

| Id | v2 words | v3 words |
|---|---|---|
| W-1 | Get a buzz for new notices | Get HR notices on this phone |
| W-2 | This phone will buzz when HR or management sends you a notice. | This phone will show a notification when HR or management sends you a notice. |
| W-4 | The message only says “You have a new notice.” You can turn it off on the Notifications page at any time. | The notification only says “You have a new notice.” You can turn it off on the Notifications page at any time. |
| W-9 | This phone will buzz when HR sends you a notice. Every notice is also in the bell. | This phone shows a notification when HR sends you a notice. Every notice is also in the bell. |
| W-10 | Nothing buzzes between 9 pm and 7 am. A notice sent at night waits in the bell. | No notifications between 9 pm and 7 am. A notice sent at night waits in the bell. |
| W-17 | Chrome is blocking notices from Alvora | Chrome is blocking notifications from Alvora |
| W-21 | This browser cannot buzz you for notices | This browser cannot show phone notifications |
| W-22 | Every notice is still in the bell. Chrome on an Android phone or a computer can buzz you. | Every notice is still in the bell. Chrome on an Android phone or a computer can show notifications. |
| W-29 | Notices on people's phones | Phone notifications |
| W-30 | People in this company can choose a buzz on their phone or computer when HR sends a notice. It only says “You have a new notice.” Each person chooses for themselves. | People in this company can choose to get a notification on their phone or computer when HR sends a notice. It only says “You have a new notice.” Each person chooses for themselves. |
| W-31 | Let people in this company turn on notices for their phone | Let people in this company turn on phone notifications |
| W-34 | Saved. Phones stop buzzing now. Notices are still in the bell. If you switch this on again, people who turned it on start getting the buzz again. | Saved. Phones stop showing notifications now. Notices are still in the bell. If you switch this on again, people who turned it on get notifications again. |
| W-37 | Last notice that reached a phone: {when} | Last notification that reached a phone: {when} |
| W-38 | No notice has reached a phone yet. | No notification has reached a phone yet. |
| W-40 | Notices on phones are paused by Alvora. Nothing buzzes now; notices are still in the bell. Your setting is kept. | Notifications on phones are paused by Alvora. None are shown now; notices are still in the bell. Your setting is kept. |
| W-41 | It is night, so phones will not buzz. People will see this in the bell. For a buzz, use Send later and a time after 7 am. | It is night, so phones will not show a notification. People will see this in the bell. To show one, use Send later and a time after 7 am. |
| W-42 | Quiet hours (9 pm to 7 am): phones will not buzz. People will see this in the bell. Pick a time after 7 am for a buzz. | Quiet hours (9 pm to 7 am): phones will not show a notification. People will see this in the bell. Pick a time after 7 am to show one. |
| W-43 | Buzz this phone for new notices? | Get HR notices on this phone? |

## 1. Frame

Anita packs orders on a shared Android phone. She opens Notifications, is asked once, calmly, and says yes. Later her locked phone says "Alvora - You have a new notice". HR's Meera switches the feature on for her company and sees how many people took it up.
**Serves:** Employee first (including frontline on a phone). **For the others:** HR Manager gets one checkbox, a head-count and a "last good send" line. CXO: nothing changes (they only get a buzz for a notice someone sends them). Line manager: nothing in this slice. **Left out:** the Android phone app (a separate slice), Hindi (all users are "en"; no machine Hindi).
**Her 12 decisions (00-decisions.md) are settled. I design to them and do not reopen them.**

## 2. Evidence (read in code, not seen on a screen)

Labels: **proven** = read this session; **inferred** = my reasoning; **not checked** = said so.
I read the worktree `.claude/worktrees/193-one-app`, commit `8f986b52` (proven by `git log`). **I did not open the portal, used no login and looked at no tenant.** Every "today" below is code. Nothing was seen on a phone.

| What | Where | Label |
|---|---|---|
| The page a person reads notices on is titled **"Notifications"** (not "Notices"). My own scan called it "the Notices page"; that was loose. It is `panel-notifications`: title, sub-line "Last 30 days", three chips (All, To do, Unread notices), then groups. Reached from the bell, the sidebar item, or "See all" on Home's Notices card. | `parts/notifications.html`, `portal.js` `nfPaint` (~10102) | proven |
| Home has a "Notices" card with "See all". Not where the ask goes: Home is where Check In lives. | `portal.js` ~9880 | proven |
| Per-company switches in this product are **custom fields on Company**, edited in a card on **Organisation settings** with a "Company" picker, a checkbox and Save (held days, salary slips, goal check-ins). | `held_day.py` `SWITCH`, `COMPANY_SETTINGS`; `parts/org-settings.html` cards `org-held-card`, `org-checkin-card`, `org-slips-card` | proven |
| HR Settings is **one record for the whole site**, not per company, so it cannot hold a per-company switch. | `field_app_settings.py` (switches are on HR Settings) | proven |
| "Send a notice" is a sheet with a **"When"** group: **Send now** or **Send later** with a date and a time ("goes out about this time, up to 4 minutes later"). | `portal.js` `ncOpen` ~12522, `When` block ~12636 | proven |
| Inside the phone app the page is marked `html.in-my-hr-app`; the app hides its own sign-out. | `frame.css` (slice 193 block) | proven |
| Sign-out words today: **"Log out"** on desktop, **"Sign out"** on phone. | `frame.html` 218 and 244 | proven |
| Phone type scale: 12 / 13 / 15 / 16 px (xs, sm, base, md), page title 18 px; desktop 11 / 12 / 13 / 15. Prototype uses these. | `frame.css` ~342, `panels.css` ~372 | proven |
| The notice badge is 11 px on desktop (an old finding, NB3). Not ours. | prototype measure | proven |
| How many people open the Notifications page. | | **not checked**. It decides how many people ever meet the ask card. |
| Whether Chrome's steps for unblocking and the iPhone Home Screen rule are as I wrote. | | **from memory [recall - verify]**, marked "to verify" |
| Which time zone "9 pm to 7 am" uses on each tenant. | | **not checked** |

## 3. The three biggest design decisions

**1. The ask is a calm card at the top of the Notifications page. It never appears on first load, at sign-in, or on Home.**
Rejected: *asking when the portal loads* (people tap Block, and a blocked permission is hard to undo); *only a switch in the profile menu* (nobody finds it, so almost nobody turns it on, and the brief's whole point is lost); *a card on Home* (Home is the Check In page and the first thing every frontline worker sees; a first-morning ask is the nag we refuse).
Why this one: only a person who opened Notifications on purpose meets it, and the words come before Chrome's own box. This is the existing pattern "explain before the system asks" (ux-learnings, slice 013).

**2. One component in three shapes: ask card, "On for this phone, for Anita", and one quiet line. The off switch lives in the same place.**
Rejected: *a separate "Notification settings" page* (a new page for one switch; against "fewer screens"); *per-event settings* (decision 1 says one event); *a confirm before turning off* (the safe direction must cost one tap).
Why: after "Not now" or "Turn off" the card shrinks to **"Notices on this phone are off  [Turn on]"**. It never grows back by itself and never asks twice. That is how we avoid a nagging loop without a timer.

**3. HR gets one checkbox per company, a head-count and a "last good send" line, in the existing Organisation settings page. No dashboard, no list of people.**
Rejected: *a Desk-only Company form* (HR who never opens Desk cannot find it; but the field lives on Company, so Desk also works); *a new push dashboard* (the brief's "not doing"); *a list of who turned it on* (individuals could feel judged for refusing; decision 7).
Why: it reuses the held-days card shape (Company custom field, Company picker, checkbox, Save).

**Also a quiet design choice:** quiet hours are said out loud to both sides: one line on the employee's "On" card, and one line for HR when they send a notice at night. Silence about it would give support tickets ("I turned it on and got nothing") and give HR a false picture.

## 4. Flows (screen-flow list)

Employee (Anita, phone). Numbers match the prototype's Screen list.
1. Anita opens **Notifications** (bell, sidebar or See all). Company switch on, browser able, not yet on, not "Not now" -> **ask card (1)**.
2. **Turn on for this phone** -> **Chrome's own box (2)** -> **Turning on (3)** -> **On (4)** + toast W-25.
   - Allow, but the save fails -> **failure line (5)**, retry. Nothing changed.
   - Block -> **blocked (7)**. Chrome will not ask again; we say how to undo it, and have **no Turn on button** (it would fail again). Check again re-reads the browser's answer.
3. **Not now** -> quiet line (6). **Turn on** on that line opens the ask card again (the words must come before Chrome's box).
4. **Turn off** (in On, 4) -> quiet line (6) + toast W-26. No confirm.
5. Cannot show a card: browser cannot do push -> **(8)**; iPhone not on the Home Screen -> **(9)**; company switch off -> **nothing drawn (10)**; inside the Alvora phone app -> **nothing drawn (11)**. States 8 and 9 have no button: nothing the person can press would help.
6. **The notice:** **lock screen (12)** -> tap -> **Notifications with the new notice on top (13)**. Signed out -> sign in first, then Notifications (14). Tapping marks nothing read; the page does that, as today.
7. **Shared phone (15):** Anita on -> Anita signs out (her push for this phone is removed) -> Ravi signs in as himself -> **Ravi gets his own ask card** -> Turn on -> "On for this phone, for Ravi".

HR (Meera): Organisation settings -> card **"Notices on people's phones"** (16 to 20). Send a notice -> "When" -> quiet-hours line (21).

**Phone, 200% text and Hindi:** English only in this slice. Strings must go through the portal's `drT()` (the notifications part holds no template words, `notifications.html` comment), so Hindi can follow without a redesign. The longest line (W-30) wraps in the card; nothing is nowrap.

## 5. Where each thing lives (Frappe-first, cost ladder)

| Thing | Where | Rung | Why cheaper rungs fail |
|---|---|---|---|
| Per-company switch (default off) | A **Check custom field on Company**, shown as a checkbox in an **Organisation settings card** (same shape as `org-held-card`) | Configuration + one card | HR Settings is site-wide, so it cannot be per company. A new settings screen is not needed. |
| Head-count and "last good send" | Read-only lines **in the same card**, computed from the subscription table the brief already adds. No stored field. | New code (small) | Nothing existing counts push addresses |
| Stop-all | **Site config key**, set by Alvora without a deploy; HR sees a banner (W-40), cannot change it | Configuration | Decision 9. The engineer names the key; I do not. |
| Ask / on / off card | **One card on the Notifications page**, painted by `nfPaint`-style code through `drT()` | New code | Nothing existing |
| Night line for HR | One hint line in the existing "When" group of Send a notice | New code (a line) | |

**Who may see the HR card:** the same guard as the held-days and salary-slip cards (the code comment says "the same rule about who may change it"; I did not read that guard). **Not checked.** The engineer confirms it is HR Manager and System Manager, not HR User.

## 6. Screen specs and exact words

Every word is in the table in section 8 by id. Phone numbers are the real ones above.
- **Ask card (1).** A normal `pf-card`: title 16 px bold (W-1); three short lines 15 px (W-2 what **is** sent, W-3 what is **not**, W-4 the one line it says and "turn off any time"); buttons **right-aligned** (rule from slice 180: compact, right): **Not now** (outline) and **Turn on for this phone** (primary), both 44 px tall. On a 360 px phone they wrap onto two rows, still right-aligned; the prototype shows this. Order on screen: **Not now first, primary last** (the existing portal pairing).
- **Chrome's box (2).** Drawn dashed and labelled "not ours". We cannot style it. We open it only after the tap.
- **On (4).** Green tick **and words** ("On for this phone, for Anita", first name only: on a shared phone the name is the point). W-9, W-10 (quiet hours), W-12 (sign-out). One button, **Turn off**.
- **Quiet line (6).** One row, 44 px button **Turn on**. No icon, no colour.
- **Blocked (7).** Amber warning mark **and** words. Steps are from memory and must be checked on a phone. One button, Check again.
- **Lock screen (12).** Title **"Alvora"**, one line **"You have a new notice"**. Same line every time. No name, amount, reason or notice title. Chrome adds its own site line; we cannot remove it.
- **HR card (16 to 20).** Title, explanation, Company picker, checkbox, a message line, a grey stats box, Save.
  - Count **5 or more**: "41 people have turned this on". **Under 5**: W-36 (no number). The wording follows the agreed "Not shown: too few people" pattern.
  - "Last notice that reached a phone: today, 2:12 pm" or W-38.
  - Stop-all: amber banner W-40 **above** the checkbox. The checkbox is **not greyed** (nothing is greyed in this product; the setting is kept).
  - Switching **off** says what happens to people who already turned it on (W-34): they stop buzzing now and resume if it is switched on again.
- **Send a notice at night (21).** Under "When", a plain hint (no amber: it is not a warning of harm). Send now at night -> W-41. Send later with a time in 9 pm to 7 am -> W-42, and it changes live when the time changes. In daytime: nothing. Exactly 9:00 pm is in; 7:00 am is out.

## 7. ⚠ DECISIONS for you

| # | Decision | My recommendation | Owner | If it waits |
|---|---|---|---|---|
| **⚠ DECISION 1** | Where is "Not now" remembered? A) not at all: the full card returns each visit (a mild nag). B) **in the browser, under that person's own id**, so Ravi on the same phone still gets his own card. C) on the server (a new field). | **B.** Needs one small key in the browser that holds a user id; **security to confirm** it is acceptable on a shared phone. | You, then security | The card either nags or the shared-phone case breaks |
| **⚠ DECISION 2** | A notice sent at 9:05 pm is **never pushed later** in this slice. Add a 7 am catch-up push? | **No, not in this slice.** A catch-up needs a scheduled job and a "held for morning" state. The HR line (W-41) says it honestly and gives the way out: **Send later, after 7 am**, which already exists. | You | Friday-night notices never buzz; HR can plan around it |
| **⚠ DECISION 3** | Show HR the night line at all? | **Yes.** Without it HR assumes everyone was buzzed. Shown only when push is on for a company the notice reaches (if the server cannot tell cheaply, when push is on for the sender's company). | You; engineer on cost | |
| **⚠ DECISION 4** | When Ravi signs in on a browser that still holds **Anita's** push address (she never signed out), the page removes it silently. | **Yes.** It closes part of the gap you accepted in decision 3 (Anita keeps getting buzzes on a phone Ravi now uses). It does not reopen decision 3. If you say no, accepted-as-is stays. | Engineer (feasible?), security | A person who never signs out keeps buzzing the next user's phone |
| **⚠ DECISION 5** | Who watches the dead channel? Your decision 10 left the person unnamed. W-39 says "Tell your Alvora contact", which is a promise somebody must keep. | Name one person at Alvora before the pilot. | You | A dead channel is found by a person who has nobody to tell |
| **⚠ DECISION 6** | Inside the Alvora phone app, no card is drawn and nothing is said (the app cannot receive web push). | **Say nothing.** Telling a frontline worker to "open Chrome" would send her out of the app (slice 193 promised she need not leave). | You | |

For the **engineer**, not decisions: which return address survives sign-in after a signed-out tap (screen 14); which time zone the 9 pm to 7 am uses; whether the "last good send" line can be read cheaply.

## 8. Every word on screen

(Built from the same list the prototype uses. Agree or change by id. English only. Names and numbers in the prototype are made up and carry a visible "Sample" tag.)

| Id | Words | Where |
|---|---|---|
| W-1 | Get HR notices on this phone | Ask strip, one line |
| W-2 | This phone will show a notification when HR or management sends you a notice. | Explain sheet, says what IS sent |
| W-3 | We never send your pay, your leave reasons or your approvals this way. | Explain sheet, says what is NOT sent |
| W-4 | The notification only says “You have a new notice.” You can turn it off on the Notifications page at any time. | Explain sheet, last line |
| W-5 | Turn on | Ask strip, main button (opens the explain sheet first) |
| W-6 | Not now | Ask card, second button |
| W-7 | Turning on… | Button while working |
| W-8 | On for this phone, for {name} | On state, title (first name) |
| W-9 | This phone shows a notification when HR sends you a notice. Every notice is also in the bell. | On sheet, line 1 |
| W-10 | No notifications between 9 pm and 7 am. A notice sent at night waits in the bell. | On sheet, line 2 (quiet hours) |
| W-11 | Turn off | On state, button |
| W-12 | Sign out removes this. | On strip second line, and on the On sheet |
| W-13 | Notices on this phone are off | One quiet line after Not now or Turn off |
| W-14 | Turn on | Button on the quiet line (opens the ask card again) |
| W-15 | Could not turn on. Nothing changed. | Failure strip |
| W-16 | Try again | Failure button |
| W-17 | Chrome is blocking notifications from Alvora | Blocked, title |
| W-18 | To turn them on, tap the icon next to the web address, then Permissions, then set Notifications to Allow. Then tap Check again. | Blocked sheet, steps (to verify on a real phone) |
| W-19 | Check again | Blocked sheet, button |
| W-20 | Chrome still says no. Nothing has changed. | Blocked sheet, after Check again fails |
| W-21 | This browser cannot show phone notifications | Not supported, title |
| W-22 | Every notice is still in the bell. Chrome on an Android phone or a computer can show notifications. | Not supported sheet |
| W-23 | To get notices on an iPhone, first add Alvora to your Home Screen | iPhone, title (to verify) |
| W-24 | In Safari, tap Share, then Add to Home Screen. Open Alvora from the new icon, then come back to this page. | iPhone sheet (to verify on a real iPhone) |
| W-25 | Notices are on for this phone. | Toast after turning on |
| W-26 | Notices are off for this phone. | Toast after turning off |
| W-27 | Alvora | Lock screen, title |
| W-28 | You have a new notice | Lock screen, text. Fixed. Never changes. |
| W-29 | Phone notifications | HR card, title |
| W-30 | People in this company can choose to get a notification on their phone or computer when HR sends a notice. It only says “You have a new notice.” Each person chooses for themselves. | HR card, explanation |
| W-31 | Let people in this company turn on phone notifications | HR card, checkbox |
| W-32 | Save | HR card, button |
| W-33 | Saved. People can now choose to turn this on. | HR card, after switching on |
| W-34 | Saved. Phones stop showing notifications now. Notices are still in the bell. If you switch this on again, people who turned it on get notifications again. | HR card, after switching off |
| W-35 | {n} people have turned this on | HR card, count of 5 or more |
| W-36 | Not shown: fewer than 5 people have turned this on, which is too few for a fair picture. We never show who. | HR card, count under 5 |
| W-37 | Last notification that reached a phone: {when} | HR card, last good send |
| W-38 | No notification has reached a phone yet. | HR card, nothing sent yet |
| W-39 | If this time did not move after a notice you sent by day, tell your Alvora contact. | HR card, dead-channel hint |
| W-40 | Notifications on phones are paused by Alvora. None are shown now; notices are still in the bell. Your setting is kept. | HR card, stop-all banner |
| W-41 | It is night, so phones will not show a notification. People will see this in the bell. To show one, use Send later and a time after 7 am. | Send a notice, Send now at night |
| W-42 | Quiet hours (9 pm to 7 am): phones will not show a notification. People will see this in the bell. Pick a time after 7 am to show one. | Send a notice, Send later at night |
| W-43 | Get HR notices on this phone? | Explain sheet, title |
| W-44 | Continue | Explain sheet, button (then Chrome asks) |
| W-45 | How to fix | Blocked strip, button (opens the steps) |
| W-46 | Close | Blocked sheet, second button |

**Words I deliberately avoided:** "Allow notifications" (that is Chrome's word, and "allow" pushes a person to say yes), "track", "monitor", "we will remind you", and anything counting what a person read.
**Words that need a check on a real phone** (marked "to verify"): W-18, W-23, W-24.
**One word for one thing:** "notice" for what HR sends; "Notifications" is the page's existing title; "bell" is how the portal already speaks about the badge. I use **"Signing out"** (phone word). The desktop says "Log out" (existing P3 inconsistency, not changed here).

## 9. Persona check

| Persona | What changes |
|---|---|
| **Employee** | One card, one choice, one-tap off, on their own phone. Words say what is and is not sent. **Nothing is worse for them:** the bell stays the full record. |
| **Frontline on a shared phone** | Off by default. Card shows whose phone it is. Sign-out removes it. Hindi later. |
| **CXO** | Nothing new. A figure on a lock screen is a leak, so none is ever sent. |
| **HR Manager** | One checkbox per company, a head-count (hidden under 5), a last-send line, a night line when sending. No list of people, nothing about who read what. |
| **Line manager** | No change. No view of who turned push on. |
| **One-way rule** | No manager gains anything at an employee's expense. A manager cannot see who is on or off. |

## 10. Accessibility (WCAG 2.2 AA, nfr-budget section 7) and privacy

- Every button 44 px or taller on the phone. Prototype measured on 84 views (21 screens x phone and desktop x light and dark): **0 past the edge, 0 clipped, 0 targets under 44 px, 0 text under 12 px** (review scaffolding excluded). The one exception is the portal's own desktop notice badge at 11 px (existing, not ours). **Not run:** 200% text, TalkBack, keyboard-only pass on a real phone.
- The checkbox and the card are labelled. The card is a `section` with an `h2`. A status line (`role="status"`) announces "Notices are on for this phone."
- **Focus:** after Turn on succeeds, focus goes to the new heading; after Turn off or Not now, to the quiet line's button; after the Chrome box, back into the card. The prototype moves focus this way, but **I did not run a keyboard or screen-reader test** (not checked).
- State is never colour alone: green tick plus "On for this phone"; amber mark plus "Chrome is blocking".
- Contrast uses the design-system tokens in both themes. Not separately calculated.
- **Privacy:** HR sees a count only (under 5: no number), never who, never who read. The lock line never varies. The push log holds no words (brief). The "Not now" key (decision 1) is a user id in the browser: **security to confirm.**

## 11. Heuristics, refusals, subtract pass

- **Heuristics:** visibility of status (the On card says whose phone and what happens); user control (one-tap off, no confirm; Not now never penalised); error prevention (no Turn on button where Chrome will refuse); plain language (no jargon: "buzz", "bell"); recognition not recall (steps shown, not "see settings").
- **Refusals:** no read-tracking per person, no AI, no dark patterns (no pre-ticked box, no repeat ask, no guilt words, off is as easy as on), nothing in the lock text but one fixed line.
- **The frontline bar:** turning on takes **3 taps** from Notifications (Turn on, Allow, done). Not timed on a phone.
- **Red-team:** *Network drops while turning on* -> failure line, nothing changed, retry (5). *Brand-new person* -> card explains first. *Expert in a hurry* -> Turn on, Allow. *Chrome blocked earlier* -> (7). *400 people* -> head-count, no list. *Company switch off after people turned it on* -> they stop buzzing (W-34); their card disappears. *Person left or login disabled* -> no push (brief). *AI* -> none.
- **Subtract pass.** I removed: a "Send me a test notice" button (useful for "I turned it on and got nothing" but not asked for; listed below), a confirm on Turn off, a separate settings page, a per-person quiet-hour setting, a dashboard, any Hindi text, and an "On" badge on the bell. I kept the quiet line, the night lines and the blocked/iPhone/unsupported states because each one removes a support call the brief already predicted (brief section 15, risk 6).

**Not in this slice (for you to decide later):** a "Send me a test notice" button; a 7 am catch-up (decision 2); pictures or buttons in the push; push for manager approvals; Hindi; per-person quiet hours; a reminder to people who never opened Notifications (the card only reaches people who do; how many that is, is not checked).

## 12. Usability test plan (High impact: lock screen and shared phone)

Five frontline people on their own Android phones, with the dev build and made-up notices.
Tasks: (1) turn notices on; (2) say what the phone will and will not show; (3) turn them off; (4) lend the phone, sign out, and say whether the next person sees your notices.
**Success:** four of five finish task 1 in under two minutes without help; five of five can say pay and leave reasons are not sent; five of five turn off in one try.
**What would change the design:** two people tap Block (the ask comes too early or sounds like an order); two do not understand "buzz" (replace the word); anyone thinks sign-out does not remove it (move W-12 higher).

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| ⚠ DECISIONS 1 to 6 above | You; security on 1 and 4; engineer on 3 and 4 | The spec for the card, the night line and sign-in cleanup |
| Is the HR card guarded as HR Manager and System Manager, not HR User? | Engineer | The HR card |
| Which time zone is 9 pm to 7 am? | Engineer, you | W-10, W-41, W-42 |
| Does the return address survive sign-in after a signed-out tap? | Engineer | Screen 14 |
| Chrome unblock steps (W-18) and iPhone Home Screen steps (W-23, W-24) on real devices | Designer or you, on a phone | The final words |
| Counsel on the ask wording (decision 12) | You | Any real company switching on, not dev |

## Assumptions

- [ASSUMPTION] People reach Notifications often enough for the card to be seen. Not checked; the dev pilot measures it.
- [ASSUMPTION] The ask card shows to every signed-in portal person in a company with the switch on, including CXO and HR. Nothing in the brief limits it.
- [ASSUMPTION] "Buzz" is understood by frontline staff. Test plan task 2 checks it.
- [ASSUMPTION] Chrome's permission box and the lock-screen layout look as I drew them (from memory). They are Chrome's and Android's, not ours.
- [ASSUMPTION] The lock screen title is "Alvora" and the text "You have a new notice". The brief's section 8 said "You have a new notice in Alvora"; your instruction to me gave the two-part form. The words are the same, only the order differs. Confirm.

## Handoff note

For the analyst: acceptance criteria should cover (1) the card never renders on load, at sign-in, or on Home; (2) the card is absent when the company switch is off, when the browser cannot do push, and inside the phone app (`html.in-my-hr-app`); (3) the ten phone states and four HR states each with the exact words by id; (4) turn-off is one tap with no confirm; (5) Ravi sees his own ask card after Anita signs out, and Anita's push for that browser is gone; (6) the head-count shows no number under 5, and shows no person anywhere; (7) the lock-screen text is the same fixed two lines for every notice; (8) the night line appears for Send now and Send later in the quiet window, and changes live; (9) the stop-all banner appears and the checkbox stays usable; (10) every string goes through `drT()`. The words in section 8 wait for your yes. Two lines are drawn from memory and need a real phone (W-18, W-23, W-24). I did not touch the production code, any tenant or any key. I did not edit `ux-learnings.md`: there is no feedback yet. After your reaction I will log it and build prototype-v2 rather than overwrite v1.
