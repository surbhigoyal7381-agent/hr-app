---
slice: 189-joiner-joined-handover
artifact: 01a-ux-opportunities
author: hrms-ux-designer
date: 2026-12-19
status: draft, for the product manager
---

# Slice 189 — "Joined" hand-over, welcome and colleague notes: UX opportunities scan

**Mode:** opportunities scan. No prototype, no design. The PM decides what goes into the slice.
**What I read:** this worktree, branch `slice/189-joiner-joined-handover`, from `origin/dev` b0553902. Code and docs only.
**What I did not do:** I did not open a running screen and did not sign in as anybody. Every "today" statement below is **read in code** unless it says otherwise. Competitor facts are **read** from vendor pages on 19 Dec 2026 (web search summaries; I opened none of the product screens).
**Labels:** **proven** = I read the line cited. **inferred** = follows from what I read. **not checked** = I did not look.

## 0. Bad news first

1. **Her "Joined" flow reverses a rule written into the code.** Today **HR** makes the Employee record, on a Desk form, with their own rights. The code says on purpose: "There is no endpoint here that creates one" and "Any `ignore_permissions`. 082-SEC-3. Both endpoints run with the caller's own rights" (`joiner_to_employee.py:7-9`, `:32-34`). A reporting manager has no right to create an Employee. A "Joined" button means a server step that does it for them. That is a Tier 1 decision (who can create personal records), and it is hers to make.
2. **The date she asks for can leave a gap in pay.** She wants the joining date to be "the current date" when the manager clicks. If the agreed day is Monday and the manager clicks on Thursday, Monday to Wednesday are before the joining date. They have no attendance and no pay. Today HR can type the real first day (`joiner_to_employee.py:146`, `alvoraa_joiner_submission.js:44-47`).
3. **The manager would see the new password.** Making the employee login also makes a starting password and the WhatsApp message (`joiner_login.py:226-293`, `:390`). Today HR sees it, once. If the manager's click triggers it, the manager's screen would show it. It must go to HR, not the manager (inferred).
4. **The all-employees "who joined" card is the exact thing slice 002 refused to build.** `home_api.py:44-50`: it "waits for a decision rather than shipping with an opt-out bolted on later". The decision, "may somebody decline?", was never answered. Her new line answers "show it". It does not answer "may they decline".

## 1. What exists today (counted)

### 1.1 The HR screen that makes the joiner's access today

**Proven.** There is no "link" any more. Slices 079 and 182 replaced it with a sign-in (a login id and a password, HR sends on WhatsApp). The screen is the **Desk form** "Alvoraa Joiner Submission", not an ESS page (`public/js/alvoraa_joiner_submission.js:20-60`).

| Question | Answer today | Where |
|---|---|---|
| Fields on the row | name, "Signs in with", company, invited by, 9 details the joiner fills in, the employee link, status and erase dates. 30 fields in all | `alvoraa_joiner_submission.json` |
| Agreed joining date | **None.** No field | same |
| Reporting manager | **None.** No field | same |
| HR uploads CV or offer letter | **None.** The only files are the joiner's own uploads, matched by document type (`joiner_to_employee.py:157-160`, `_is_the_file_for`) | `joiner_to_employee.py:154-183` |
| Compulsory documents | The tenant's setting `alvoraa_joiner_required_documents` lists what **the joiner** must upload. It is a tenant list, not "CV and offer letter, set by HR per person" | `portal.js:10652-10670` |
| Button | "Make the sign-in" (HR roles only; HR User too) | `joiner_invite.py:517-526`, `:78-83` |

### 1.2 How the Employee is made from the joiner today

**Proven.** Two HR steps, both on the same Desk form, only once the joiner has **sent** the form (status "Submitted"):

1. **"Make their employee record"** opens an **unsaved** Employee form, prefilled with the name, nine details and **today's date as the joining date**. HR can change it, and a blue note tells them to. **HR's own Save** creates the Employee (`joiner_to_employee.py:114-151`, `js:44-52`, `:212-250`).
2. **"Link the employee record"** asks HR which Employee it became, shows a "Link this invite to X?" confirm, then links (`joiner_to_employee.py:186-300`, `js:260-314`).

What the link step does, all proven in `joiner_to_employee.py`:
- **Documents are copied** to the Employee, one private File each (slice 100), plus the photo as the staff picture (`:305-390`). The invite's own copies stay for 45 days.
- **The Employee is linked back** to the joiner row. "Made an employee" is **terminal, no undo** (`:42-45`).
- **The joiner's sign-in becomes the employee login** (username, Employee role, password the person must change) through `joiner_login.link` (`:233-239`).
- **No notification goes to anyone.** I found no mail, no Notification Log and no ToDo in `joiner_to_employee.py`, `joiner_login.py` or `joiner_public.py`. Not checked: hooks on Employee in other apps (`hooks.py:396-412` lists only portal-cache, device and permission handlers).

So her point "the employee record is automatically linked" is **new** (today a separate manual step). "Documents copied" is **as it works now**, but only for what the joiner uploaded.

### 1.3 Slice 182, the login hand-over

**Proven in code, status from your note.** On main. Username login is off on every tenant: `joiner_login.py:131` refuses to make the login when System Setting `allow_login_using_user_name` is off, and says so in words (`:86-87`). **Inferred:** with it off, the link step makes no usable login yet. It still links the record.

### 1.4 Home, notices and the bell

| Surface | What it is today | Where |
|---|---|---|
| Notices card on Home (076 A/B) | Unread notices, newest first, 5 shown, "See all" sheet. The bell shows the same number | `notices.py:68-182`, `portal.js:9671-9766` |
| What a notice can carry | A **fixed list** of kinds: grooming, announcements, leaver line, advance, held-day, goal check-in. Each is a Notification Log row with a fixed document type | `notices.py:40-60` |
| **Employee to employee message** | **None.** Announcements come only from a person with the "Notice Sender" role (`announcements.py:62-75`). Goal check-in is manager to report. No free-text peer note | proven (grep of the above) |
| Birthdays and anniversaries (076 C) | Own company **and** branch, Active, 5 rows. Name, day, years. Switch **off** by default, System Manager only. A person can hide themselves; nobody else can set that | `home_people.py:1-20`, `:93-136` |
| New joiners card | **Not built, on purpose** (D-8) | `home_api.py:44-50`, `:709-722` |
| Welcome card for a new employee | **Does not exist.** I searched `home_api.py`, `portal.js` and `next-*.js` for "welcome" and "joiner": only the people-settings pickers and the Faces text turned up | grep, 19 Dec |
| What a manager sees about incoming joiners | **Nothing.** No "joining soon" list. `next-team.js` and `next-home.js` have no joiner text | grep, 19 Dec |
| Work that cannot be dismissed (083) | Inbox "Waiting on me": rows stay until the work is done. Badge counts only work the person can clear | `inbox_api.py` `_part_*`; `ux-learnings.md` rows on 083 |

**Limits that shape the UX (proven from memory notes, not re-checked this run):** email is muted across the bench, and DTC logins have no mailbox (`tenant-login-domain-has-no-mailbox`). So **in-portal is the only channel that reliably reaches people.** Hindi is not live (ALV-462).

## 2. Her request, line by line

| She asks | Today | Match |
|---|---|---|
| HR enters agreed joining date and reporting manager before making the access | No fields | **New** (2 fields) |
| CV and offer letter mandatory, other interview documents optional, uploaded by HR | No HR upload path. Joiner-upload only | **New** |
| "Joining soon" list in the **reporting manager's** ESS, with a **Joined** button | No list, no button | **New** |
| Manager's click creates the Employee, date = today | HR creates it, HR picks the date | **Conflict** (§0.1, §0.2) |
| All documents copied to the Employee, record linked back | Copy and link exist, HR-driven | **Reuse** the copy; **new** trigger |
| Payroll, leadership and HR are notified | Nothing notifies anyone | **New** |
| Welcome message on the joiner's Home for a week, switch-off | No such card | **New** |
| Everyone sees who joined, and can send a welcome note | No card (D-8). No peer message | **New**, privacy decision open |
| "Make sure they see it, not ignore it" | Bell and Notices card are read/unread and easy to skip | **Design problem** (§4) |

## 3. Competitors' whole products (read, 19 Dec 2026; vendor pages, no trial accounts)

| Product | Manager confirms arrival / day one | New-hire announcement and welcome | Payroll and other teams told |
|---|---|---|---|
| **Keka** | A **New Joiners** section has a **"Mark as No Show"** action for candidates who do not turn up on the joining date. [Keka help](https://help.keka.com/admin/new-joiners-section). Who clicks it: not stated, not checked. | Onboarding checklist has a task for HR to draft a mail to staff. [Keka checklist](https://www.keka.com/onboarding-checklist). I found no built-in announcement card. | Tasks assigned to stakeholders when onboarding starts. [Keka workflow](https://help.keka.com/hc/en-us/articles/39946797210769-What-is-the-workflow-of-moving-a-candidate-from-Preboarding-to-onboarding) |
| **Zoho People** | Not found. | **Welcome feed** posted to the new joinee or to all department members ("Post To" choice, editable text). [Zoho onboarding guide](https://prezohoweb.zoho.com/people/help/adminguide/onboarding-new.html). A bot post on the Company Wall, triggered by date of joining. [People Plus](https://prezohoweb.zoho.com/peopleplus/help/settings.html). An **Organization > New Hires** page for people who joined in the last two weeks. [Zoho help](https://help.zoho.com/portal/en/kb/people/employee-guide/new-hires/articles/zoho-people-new-hires) | Not found. |
| **Darwinbox** | Not found. | A curated **welcome page** and pre-read videos for the incoming person. [Darwinbox blog](https://darwinbox.com/blog/whats-brewing-latest-from-darwinbox-tech-labs-onboarding) | I found no Darwinbox page on payroll triggers or manager notices. |
| **Rippling** | An alert if a new hire has not finished onboarding by the start date. [Rippling workflows](https://www.rippling.com/en-GB/platform/workflows) | A template message to the manager and team when an offer is accepted, with title and start date. [Rippling blog](https://www.rippling.com/blog/the-top-5-ways-to-automate-your-onboarding-checklist) | Says it syncs employee data to payroll automatically. This is the vendor's own claim. |
| **BambooHR** | Not found. | No native home-page announcement found. New-hire posts to Slack come through integrations. [Zapier template](https://zapier.com/templates/details/2d60a60e80ffc840a49465e06fe71a9b1eab9e97349203cb62400e0b166a5be0) | Not found. |
| **Workday** | Not found. | The new hire sees a **campaigns worklet on Home at every sign-in**, a welcome message and a "message from my manager". [Workday guide](https://doc.workday.com/admin-guide/en-us/human-capital-management/staffing/onboarding/onboarding-landing-page/dan1370797176572.html) | Not found. |
| **greytHR** | Not found. | Employee gets an email after HR verifies the form. [greytHR help](https://greythr.freshdesk.com/support/solutions/articles/1060000049840-how-can-admin-notify-employees-about-onboarding-forms-verifications-) | I found **no** payroll alert in greytHR's own pages. |
| **Frappe HR standard** | **not checked** this run | **not checked** | **not checked** |

What this tells us:
- **Nobody I found has a "manager presses Joined, and that creates the employee" flow.** The nearest is Keka's "No Show" (the opposite state, and the actor is not stated). **Not checked** does not mean absent; I had no trial accounts.
- **Colleague welcome is usually one-way and automatic** (Zoho wall post, Rippling team message). I found **no** competitor where colleagues send a private note that lands in the joiner's own notifications. That part would be our own design, with no competitor proof either way.
- **Workday's "shown at every sign-in until done" is the closest match to her "make sure they see it".**

## 4. How to make sure a notification is seen, not skipped

The bell and the Notices card fail her test: a notice is read-or-unread and can sit there. Principles from earlier work apply. **No dismiss on work owed** and **a badge counts only what the person can act on** (`ux-learnings.md`, 083 rows).

| Person | What they must do | Proposed way to make it unmissable | Rung on the cost ladder |
|---|---|---|---|
| **Reporting manager** | Press Joined on the day | A **"Joining today" row in Home's Pending area**, above Notices, with the person's name, role and the one button. It stays until pressed, or HR cancels. It also counts on the badge, because it is work owed. A **"Joining soon"** line (next 7 days) shows without a button. | Reuse Home Pending and the Inbox "Waiting on me" pattern (`inbox_api._part_*`). One new part. |
| **Payroll** | Create attendance, update bank details | A **task per new person**, with a Done tap. It stays until someone ticks Done. Not a notice. | Reuse the same "Waiting on me" part. Needs a recipient decision (§6.4) |
| **HR** | Send the login message, watch for gaps | The same task list. Plus HR's own **"Joined, no login sent yet"** line. | Reuse |
| **Leadership / CXO** | Know who joined | **One line on their Home**: "3 joined this week" with the names on one tap. Not a task, so it never adds to the badge. | New line on an existing card |
| **New joiner, phone** | Know they are welcome and what to do first | A **welcome card at the top of Home** for 7 days, with a "Hide this" button. Not a pop-up. Shown the first time they open, and on every Home until hidden or day 8. | New card, built on the Notices card pattern |
| **Everyone else** | See who joined, say hello | A **"New colleagues" card** (names, role, branch), with a "Say welcome" button per person | New card, decision needed (§6) |

Rules for all of them, from the standing principles:
- **No pop-ups that block.** A blocker is a nag; the card at the top of Home is enough.
- **Words beside colour.** "Joining today" is a word, not an amber dot.
- **Email cannot be the channel here** (muted; DTC has no mailbox). In-portal only.
- **A tap on a stale row says why**: "Sakshi Verma already marked this person as joined at 9:12 am."

## 5. Persona-by-persona ideas

Sizes are rough: S under a day, M a few days, L a week or more.

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **HR Manager** | One short **"Joining" block** on the invite form: agreed date, reporting manager (existing Employee Link), **CV** and **offer letter** uploads, optional "other documents". "Make the sign-in" stays disabled with a plain reason until all are filled | Nothing is forgotten before day one. HR does it once | Today there are no such fields (§1.1) | M |
| **HR Manager** | Show **"Joining on 22 Dec, reports to Sakshi Verma"** on the joiner row and list, so HR sees who is late to be marked | Spot a person nobody pressed Joined for | Keka's New Joiners section (read) | S |
| **HR Manager** | The login message (182) stays HR's. After the manager's Joined, HR gets a "send the login message" task | Manager never sees the password (§0.3) | `joiner_login.py:226-293` | S |
| **Reporting manager (phone)** | **"Joined" in one tap, then one confirm sheet** naming the person, role, and "Joining date becomes today, 22 Dec", with "Not joined" next to it | Two minutes on a phone; irreversible action gets a confirm (082-SEC-6) | Link step already confirms by name (`js:296-312`) | M |
| **Reporting manager** | **"Did not join"** beside "Joined". Without it a no-show sits on the list for ever | The honest other outcome | Keka "Mark as No Show" (read) | S |
| **Payroll** | A task: "Create attendance and bank details for Anil Kumar", with Done | Their own task is tracked, not just a message | Rippling workflows, vendor claim (read) | M |
| **Leadership / CXO** | "3 joined this week" on Home, names on one tap. Aggregated by branch where small | One figure they can trust, no task | Zoho New Hires page (read) | S |
| **New joiner, frontline phone** | Welcome card: "Welcome, Anil. Your first day. Start here: Check in, My profile, who to ask." In their language when Hindi goes live | Know what to do on day one | Workday Home worklet (read) | M |
| **All employees** | "New colleagues" card, with "Say welcome" | Warm start, no cost to HR | Zoho welcome feed and New Hires (read) | M |

## 6. The colleague welcome note: privacy and abuse

This is the part I would not build without decisions. **⚠ DECISION** items are marked.

### 6.1 What can the joiner's card show to colleagues?

The **least** that serves "who joined": first name and surname initial, role, branch, and the day. The birthday card shows the full name, so full name is the existing precedent. **No** phone, email, date of birth, home town or documents. **Photo only if the person chose it** as their staff picture. A new joiner's photo is copied from the joiner's own upload (`joiner_to_employee.py:367-390`), so it exists, but it was uploaded for HR, not for a wall. Recommend: **photo not shown on this card** until they confirm it on My profile (inferred risk, not asked).

### 6.2 Who sees it?

She said "all employees". The existing precedent is **own company and own branch** (`home_people.py:1-8`). At DTC, with about 500 people in five branches (memory note, not re-checked), "all" means a very large audience for someone on their first day.

| Option | Who sees it | Good | Bad |
|---|---|---|---|
| **A. Branch** (recommended) | Same company and branch, plus the reporting chain | Matches 076 C. People who will actually work with them | A head-office leader sees nobody unless on the leadership line |
| **B. Company** | All in the company | What she said | 100 to 500 strangers. At a small branch, the joiner is the only name, so it is a "spotlight" |
| **C. HR chooses per tenant** | A setting | Both | A new setting screen (needs a named reason) |

**⚠ DECISION (owner: Surbhi, with `hrms-security-privacy-engineer`):** A or B. Risk if it waits: the slice is built to the wrong audience, and widening later is an easy change but narrowing later is a privacy incident.

### 6.3 A joiner who does not want to be announced

D-8 is still open: **"may somebody decline?"** I recommend **yes, and a tick the joiner sets themselves**, never pre-ticked: "Tell my colleagues I have joined" (on the joiner's own form, `joining.html`, where they already see the consent notice). Only the person can set it, the same as the birthday hide (`home_people.py:65-72`, set by the person only). If they do not tick it, they simply do not appear on the card. They still get the manager, HR and payroll steps. **⚠ DECISION (Surbhi):** opt-in tick (recommended, safest) or opt-out tick. The wording "At least a week" and "switch off" in her request is about the joiner's own welcome card, which is a different thing.

### 6.4 Abuse cases and what stops each one

| Case | What stops it | Cost |
|---|---|---|
| **Spam**: someone sends 50 notes, or 400 people send one each | One note per sender per joiner. A note is at most 140 characters (the same as the existing reason box). The existing rate limiter (`field_app_limits._limited`). The joiner's notification shows "12 welcomes" as **one** grouped line, never 400 rows | Small. The grouping is the important part |
| **Inappropriate note** | Plain text only, no links. The sender's **name is always shown** (never anonymous). The joiner has a **Report** button, which tells HR. HR can hide a note. Notes are kept 30 days and are visible to HR for that time | Small to medium |
| **Joiner does not want any notes** | A "Stop welcome notes" switch next to "Hide this" on their card | Small |
| **A note to the wrong person, or a person who is a leaver** | Send is allowed only while the joiner's card is showing (7 days after joining) | None |
| **Pressure**: managers watching who did not send | **Nobody sees who sent or did not send**, beyond the joiner. No "sent by 40 of 90" counter. This is the one-way rule: no ranking of people | None |
| **A fixed-phrase alternative** | Offer three greetings, in English and Hindi, with an optional one-line addition. Fewer free words means less abuse and no translation problem | Small. **Decision for her** |

### 6.5 How can a note reach the joiner?

**Proven:** the notices feed accepts only the fixed kinds in `notices.py:40-60`. A welcome note is a **new kind**, written as a Notification Log row for the joiner, with a fixed document type, the same way slices 089, 095 and 104 added theirs. Small and in the same pattern. It is **not** an "Announcement" (that needs the Notice Sender role). **Inferred, not tested:** it should show in the same bell and Notices card, grouped, so the joiner's number does not jump.

## 7. What not to copy

- **A mail to staff by hand** (Keka's checklist task). Mail is muted here and HR forgets.
- **Rippling-style "alert if not done by the start date" to the person.** It nags a new joiner for something HR owes.
- **A public "New Hires" wall of everyone for two weeks** (Zoho). It gives the joiner no say. Ours is a tick the joiner sets.
- **A "welcome counter"** ("40 of 90 colleagues said hi"). It would shame the 50 who did not.
- **A blocking pop-up** on every sign-in. Workday's Home card is right; a modal is not.

## 8. Questions that change the build (for the PM, not mine to answer)

1. **⚠ DECISION. Who may create the Employee?** Her flow gives it to the reporting manager's tap. Options: (a) the tap marks "Joined" and HR's own step still creates the record and links it (no security change, one extra HR step); (b) the tap creates it through a server step with a named, narrow bypass (Tier 1; reverses 082-SEC-3). My recommendation: **(a) first, because the manager's button, the list and every notification still work and nothing about permissions changes.** Owner: Surbhi, with `hrms-security-privacy-engineer`.
2. **⚠ DECISION. Joining date.** Today's date on the click, or the agreed date HR entered? If the manager is late, "agreed" avoids a pay gap and "today" is what she wrote. Possible middle: the date is the agreed one, the manager sees it on the confirm sheet and can change it only to an earlier or equal day. Owner: Surbhi, `hrms-business-analyst` for the payroll effect.
3. **Does "Joined" mean the person arrived, or that the Employee exists?** Today only a "Submitted" joiner can become an Employee (`joiner_to_employee.py:34-41`). A joiner who never sent the form has nothing to copy. What should the manager's button do then?
4. **Who is "Payroll team" and "Leadership team"?** DTC's payroll people hold HR Manager (memory note), so no separate payroll role exists there. Do we notify a named person or role per company?
5. **CV and offer letter: who can see them after copy?** An offer letter holds pay. Slice 100 already has per-type document visibility; the manager's "joining soon" row must **not** show them. Also retention: the joiner's invite files go after 45 days, but the Employee copy stays.
6. **"Welcome message … at least a week".** Does it start on the Joined click, or on the agreed date?
7. **Hindi.** Not live. The welcome card and the note words need both languages, written by a native reader.

## 9. Not in this slice (ideas only; the PM may drop them)

- A manager "first week" checklist and 1:1 agenda.
- Photos on the New colleagues card.
- A "Joining soon" list for leadership with salary or offer details (do not).
- Auto-reminders to the manager the day after if they did not press Joined (a nag, and the Pending row is enough).

## 10. Subtract pass

Read once more asking "what can I delete?". Removed: a separate "Joining soon" page (it is a block on Home Pending), a settings screen for audience (kept as Option C only, as a question), per-person reminders. Nothing else removed. **Rung:** nearly all of this is **reuse** (Home Pending, Inbox part, Notices pattern, birthday-card pattern). The new parts are two fields plus an upload block on the invite, one new notice kind, and two Home cards.

## 11. Facts I did not check

- Running screens (no login, no phone). All "today" is read in code.
- Whether Frappe HR standard has a "Joined" step at all.
- DTC's headcount per branch and its branch count (from memory notes).
- Competitors' product screens. Vendor pages only, summarised by search.
- Whether `joining.html` has room for an "announce me" tick (not opened).
- Whether the "Employee Onboarding" doctype from Frappe HR is switched on anywhere (not searched).

## 12. Learning loop

No user feedback was given to me in this run, so I added nothing to `.claude/context/ux-learnings.md`. Two things are worth logging when she answers: her view on D-8 (may a joiner decline), and the audience (branch or company).
