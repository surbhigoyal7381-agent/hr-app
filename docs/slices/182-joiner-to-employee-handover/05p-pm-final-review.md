---
slice: 182-joiner-to-employee-handover
ticket: ALV-711
artifact: 05p-pm-final-review
author: hrms-product-manager
date: 2026-12-17
status: draft for Surbhi's decision
risk_tier: 1
---

# Slice 182: PM final review

**I recommend. Surbhi decides. I approve nothing and pushed nothing.**

## Verdict, and the bad news first

**Verdict: not ready to push today.** One sentence why: three gates she set are still open (the Hindi, a browser look at every screen, the migrate rehearsal), and no human has seen a single Desk screen of this feature.

The build itself is sound. The architect and security fixes are in. Once those three gates close, I would call it **ready with listed gaps** for a push to **dev only**. For production (DTC) I would not, until the "Before DTC" list in section 5 is done.

**Not met, in one place:**

1. **A frontline worker who forgets the password they chose themselves has no way back inside this slice.** "Issue a new password" refuses once they have chosen one (`joiner_login.py:509-510`, outcome "stale"). DTC logins cannot receive email. The brief said "HR resets it by hand". **The HR how-to that would say how (AC-99) is not written**, and neither is the by-hand undo (OPS-49).
2. **A worker with no smartphone gets nothing.** By design, but nobody has counted them. Evidence required: how many of the 495 DTC staff, and whether the 44 agency staff are even in scope.
3. **The "delete this message" line removes the worker's only copy of HR's phone number.** The contact line sits inside the same message (`joiner_login.py:279-281`). A worker who deletes it, as told, then has nobody to call.

**Partly met:** the frontline Employee need (sections 1 and 3), HR's "notice my own mistake" need, and the CXO's "no surprise" need.

## What I read

Worktree `.claude/worktrees/182-joiner-to-employee-handover`, head `23d3e5814` as given to me. **I did not run `git rev-list`: this run has no shell, so checkout freshness is not checked by me.** I read all of `00`, `01`, `04`, `05`, `06` and `07` §5. I read `joiner_login.py` lines 75-283 and 455-535, the expired-password strings in `auth.py` and `alvoraa-login.html`, and the banner line in the form JS. I did **not** open prototype v2, `01b`, or the spec in full. I did not run any test or any screen. "Proven" below means I read that line this session. "Inferred" means I reasoned from it.

## 1. Persona needs

### HR Manager (main user)

| Need | Verdict | Evidence |
|---|---|---|
| One block to paste into WhatsApp, Hindi first, with a Copy button | **Partly met** | Message built and tested (`_the_message`, test report AC-43 to 51). The dialog and Copy button are JS that **no one has run** (test report §3, §8). Hindi unread by Surbhi |
| Joining date filled in, and a banner that says so | **Met in code, unseen** | Banner now reads "filled in with today's date" (`alvoraa_joiner_submission.js:44`, proven). The line under the field hangs on a 600 ms timer, unrun |
| See the state of a login (unused / signed in / expired / chose) | **Partly met** | State logic proven. The four texts have **no test and no browser trace** |
| Issue a new password | **Met** | Server proven; about 160 ms; old password dies; break-tested |
| Report a message sent to the wrong number, in one press | **Met server-side, unseen on screen** | Evidence read before cancel, breach record kept, six-hour line word for word, works with the feature switched off (all break-tested). The result screen order and the bold fourth item have not been seen |
| Be told plainly when no login was made | **Met** | `_words(...)`, one sentence per cause, seven causes |
| **Notice and admit their own mistake** | **Partly met** | The whole breach path starts only if HR notices and presses it. See scenario P-7 |
| A written how-to and a by-hand undo | **Not met** | AC-99 and OPS-49: both unwritten (test report §9, DevOps §5) |

### CXO

| Need | Verdict | Evidence |
|---|---|---|
| Nothing to see, nothing to approve | **Met** | No CXO screen was promised |
| Not surprised by what one switch does | **Partly met** | Everything is in docs only. **Nothing on any screen says that turning on username sign-in changes sign-in for every user, or that it can never be turned off once one person is promoted** (the promoted login keeps a hidden `joiner-<hash>` address; DevOps §5 bad news 4; you proved it yourself) |
| Breach duties carried by the employer, not Alvora | **Met** | Counsel confirmed 17 Dec; on screen as approved |

### Employee: the frontline joiner on a cheap, possibly shared phone

| Need | Verdict | Evidence |
|---|---|---|
| A login that works on day one, in the language they read | **Partly met** | Unique password, username sign-in, lock proven over real HTTP. Hindi is a draft. The first screen after sign-in is **Frappe's English change-password page** (brief §8: logged as a follow-up). The message walks them through its three labels in Hindi |
| Told what happens if they wait | **Not met** | The message **never mentions the 7 days** (read `_the_message`, lines 241-281) |
| Told who to call | **Partly met** | HR name and number appear only if the tenant has set them. With neither set, both lines are dropped (AC-51). The expired-password sentence on the sign-in page (`auth.py:985`, `alvoraa-login.html:623`) says "Ask HR" and **names no one**, in **English only** |
| Cannot be trapped by someone else | **Partly met** | Unique password and 7-day expiry shrink it. Anyone who reads the message can still sign in first and choose the password. The wrong-number button covers it only if the worker tells HR |
| Privacy of own payslip on a family phone | **Not covered** | Scenario U-1 |

## 2. Spec and recorded decisions: followed?

I checked each against what the docs say shipped, not what was proposed. The architect and test engineer have run most of these. Where I only read their word, I say so.

| Decision | Followed? |
|---|---|
| Unique random password per worker (reverses her req. 2) | **Yes.** `_a_password` draws one per press |
| Unused password expires in 7 days (reverses "leave it working") | **Yes**, over real HTTP, break-tested. **Gap: the worker is not told** |
| Fail closed, narrowly | **Built, and it closes very little.** Everyone says so. She accepted fail-open on the sign-in look-up on 17 Dec |
| Reset setting locked | **Yes for a change.** Blind to a tenant where it is already on (review R8). Her choice: a by-hand check each release |
| "Delete this message", Hindi and English | **Yes** (line 256). See the contact-line problem above |
| Sent-to-wrong-number button, no feature-switch gate | **Yes**, break-tested both ways |
| CERT-In six-hour line, word for word | **Yes**, asserted by test; unseen on screen |
| Fourth state line, amber, "Issue a new password" rename | **Built; unseen** |
| Account = System User with the Employee role, not Employee Self Service | **Yes.** The spec was corrected in `23d3e5814` (AC-10) |
| Erased row keeps its link | **Yes**, tested |
| Sign-in page gets one sentence | **Yes**, English only |
| Banner tells the truth | **Yes** (JS line 44) |
| 2.0 s press accepted in writing | **Recorded. Condition now closed, and it FAILED:** dev measured 7.9-9.1 s against her 2.5 s limit (`08-dev-checks.md`). Surbhi accepted it on 18 Dec 2026, to be fixed before username login is switched on for any tenant. A loading message was added at her request, so the screen no longer goes blank |
| Six digits stay | **Yes** (`_six_digits`) |

**Drift to name:**

- **Brief item J6, "show the message again", became "Issue a new password".** Her approved change of 16 Dec, not drift. But it means HR can no longer re-see the same message, only replace it. HR who closes the box without copying is forced into a new password every time. Acceptable, and recorded.
- **Default A9** (with the switch off, the joiner's temporary account stays open until retention) was carried as a default and **not put to her**. DevOps asked that it be said to her out loud (OPS-48 item 3). I am saying it here: **it changes who can sign in.**
- **The review's R6** ("do it today, the invite may be cleared tonight") was added to the switch-off words. Good. It is new wording that **nobody has said she approved**. It goes in front of her with the Hindi.
- **Prototype parity.** Three screens differ from v2 and each has her yes (banner, CERT-In line, sign-in sentence). I did not open v2 to confirm nothing else drifted. **Not checked.**

## 3. Scenarios nothing covers

Each is **proven** (I read the code line) or **inferred**.

### Cross-functional impact

| # | Scenario | Effect and size | Label | Call |
|---|---|---|---|---|
| X-1 | **Joining date defaults to today. The joiner starts in 10 days.** The banner warns about a date in the past. It says nothing about a date in the future or too early | Pay for days before the real start, and leave allocated from the wrong day. Payroll and leave read this date. **Medium** | Inferred (I did not read payroll) | **Fix now: one more sentence, same banner.** Needs her yes and a re-read of the words |
| X-2 | **A promoted joiner is now a System User** and is counted as one (`usage.py:106` counts `user_type = "System User"`) | My own brief said the lighter type was not counted. That reversed on 17 Dec. If any tenant has a seat cap or a bill that follows this count, each hire adds one | Inferred | **Ask:** is a plan or a bill tied to that count? |
| X-3 | **Flip the username switch, then promote one person: there is no way back** | Turning the switch off locks out every promoted worker. DTC has 495 staff | Proven (DevOps, and your own check) | Accept, but **put it on the first line of the HR/IT switch-on note** |
| X-4 | Flipping the switch changes sign-in for **every existing user** (176 of 181 on the bench already carry an auto-set name). Privileged accounts included | Guessable short names on System Manager or HR accounts | Proven (OPS-46 S3) | Already in OPS-46. Keep DTC last |
| X-5 | **Leaver before first sign-in** | Frappe's Employee save disables the login. **No test (AC-20)** | Review read the source | Log a ticket |
| X-6 | Company transfer before first sign-in | Scope row follows the Employee. **No test of company scope at all (AC-82)** | Proven gap | Log a ticket, before DTC |
| X-7 | The promoted account keeps a `joiner-<hash>@joiner.invalid` address. Anything that emails "the Employee's user" goes nowhere | Email is muted today, so nothing breaks now | Inferred | Accept; note it in the how-to |
| X-8 | The nightly clean-up and a promoted login | Guard is proven and break-tested. **The first real test is 30 to 90 days after the first hire** | Proven (DevOps G-day) | Put the date in someone's calendar |

### Persona usage bias

| # | Scenario | Effect and size | Label | Call |
|---|---|---|---|---|
| U-1 | **Shared or family phone.** The message tells the worker to install Alvora on the home screen. Any family member who opens it sees the worker's **payslips** (the Employee role has plain read on Salary Slip, review F2) | Real privacy exposure for the person with least say. Your own memory index says the phone punch app is "one phone, one person". Sign-in has no such rule | Inferred | **Ask Surbhi.** Cheapest answer is one line in the message and the how-to: "do not install on a phone someone else uses". A rule is out of scope |
| U-2 | **Worker deletes the message before setting a password**, as one line of the message teaches | Loses the password and HR's number. HR must re-issue, and the worker must know to call | Proven (contact line is inside the message) | **Fix with the Hindi:** one line "save HR's number first". Wording only |
| U-3 | **Worker cannot read English or Hindi well** | The username (name plus six digits, up to about 26 characters with a dot), the password (three English words, hyphens, two digits) and an English page. The message does not say "switch your keyboard to English" | Proven (`_stem`, `_six_digits`, message text). Brief flagged this and deferred it | **Ask:** can HR read it out by phone? Test on one real Hindi-first worker before DTC |
| U-4 | **Devanagari name** | `_stem` keeps a to z only, so the stem is "user" (line 149-150). Username is `user` plus six digits. Works, but looks like nothing to the worker | Proven | Accept; tell HR |
| U-5 | **Worker has no smartphone** | No login. HR needs another route, which is not written | Proven by absence | Count them first |
| U-6 | **Seven days lapse while they travel to start the job** | Sign-in says "Your starting password has expired. Ask HR for a new one." in English, with no name or number. The worker's first day starts with a refusal | Proven | **Fix now:** put the HR contact on that sentence. Cheap, but it is a screen outside v2: her yes |
| U-7 | **HR does 20 hires in a morning, copying a live password into WhatsApp by hand each time** | The wrong chat is the most likely mistake. Every message also stays in HR's own WhatsApp history | Inferred | Accept (no bulk send, by decision). Say in the how-to: **check the name at the top of the chat before pressing send** |
| U-8 | **Worker forgets their own new password** | See "Not met" 1 | Proven | **Fix before DTC:** write the how-to |
| U-9 | **HR sends the message from a laptop (WhatsApp Web)** | The password sits on screen and in a browser | Inferred | Accept |

### Persona psychology

| # | Scenario | Effect and size | Label | Call |
|---|---|---|---|---|
| P-1 | **"Ask HR" to a first-day worker who does not know who HR is** | Feels like being blamed or turned away on day one. Some will just not come back | Inferred | Same fix as U-6 |
| P-2 | **HR hides a wrong-number mistake by pressing the routine "Issue a new password"** | Kills the old password and writes **no breach record**. The prototype points HR to the other button, but nothing stops this. This is the cheapest path and the most human one | Proven (both buttons are separate; `_issue` writes only a "shown" row) | **Accept and ask.** I would not add policing. A one-line pointer is already in the box |
| P-3 | **A six-hour deadline and a record kept for ever, on the screen of someone who just made a mistake** | HR may avoid the button, or press it and panic. The words "It happens" help. I cannot tell if it helps enough | Inferred, **needs validation** with one real HR user on dev | Include in gate B |
| P-4 | **A worker finds a colleague already chose their password** | Humiliating and a security event. HR sees "chose their own password" but cannot tell it was not the worker | Inferred | Accept; wrong-number button covers it if HR is told |
| P-5 | Name-based usernames appear in user lists | Surbhi accepted this by name | Proven | Accept |
| P-6 | **The state line "login not used yet" turns into a chase list** | HR will ring workers who have not signed in. That is the intended use. It must stay a fixed day, not a "last seen" time | Proven (AC-62 keeps it a day) | Accept |

## 4. What I would not have you re-open

The 2.0 s link press: Surbhi accepted it in writing, the cause is ERPNext's own code, and the only fix would remove the new login's access limits. I agree. **The one dev measurement is the only open part.**

## 5. Before any push, and before DTC

**Before dev (her three gates, already set):**

1. She reads the Hindi (AC-56). **This is the moment to add the U-2 line and the R6 sentence.**
2. One human opens H1 to H8 of the test report on the **local** bench first, then H1, H5, H6 on dev. P-3 needs one real HR user.
3. The migrate rehearsal (OPS-43).

**After dev, before any real worker on production:**

1. Write the HR how-to (AC-99): forgotten password, wrong chat, no smartphone, the switch cannot be turned off.
2. Write the by-hand undo (OPS-49) and run it once locally.
3. Run the breach tabletop once (security R10). A runbook nobody has run is a document.
4. Answer X-1, X-2, U-1 and U-6.
5. Read the tenant settings per OPS-46. The first promotion is one real hire, with HR watching. **DTC last.**
6. ~~One dev measurement of the link press, at or under 2.5 s.~~ **Done 18 Dec 2026
   and it failed: 7.9-9.1 s. Surbhi accepted it for now and asked for a loading
   indicator, which is built. Speed must be fixed before any tenant's username
   login is switched on. See `08-dev-checks.md`.**

## Thriving-workplace lens

- **Engagement:** a worker with a working login on day one, in their language, if the Hindi holds. Today's likely failure is the first screen after sign-in, in English.
- **Collaboration:** no effect.
- **Inclusiveness:** the weak spot of the slice. Worker with no smartphone: excluded. Hindi-only reader: helped by the message, then handed an English page. Shared phone: exposed.
- **Transparency:** nothing new shown about a person. The state line stays a day, not a "last seen".

## Regulatory read (not a lawyer)

1. **Regime:** DPDP (breach and safeguards) and CERT-In.
2. **Whose duty:** the employer's. The slice helps them discharge it (the button, the record).
3. **New:** a live credential leaves the product on WhatsApp, outside our logs. We cannot see delivery.
4. **Honest downside:** if this were on the front page: "a password goes by WhatsApp, and HR must notice their own mistake". Defensible because it is unique, expires, and has a cancel button. **Not defensible without the how-to and the tabletop.** ⚠ COMPLIANCE: the retention of breach-record rows (first names kept for ever) is still unput to counsel (security §6).

## Subtract pass

I removed from my own draft: a request for a bulk "who has not signed in" view, a second warning on the breach screen, a new rule for shared phones, and a Hindi sign-in page. Each is new scope. Nothing else could go.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | Is any plan, bill or seat cap tied to the System User count? (X-2) | Surbhi | DTC switch-on |
| 2 | How many DTC staff have no smartphone, and can HR read the message out by phone? (U-3, U-5) | Surbhi / DTC HR | whether the slice serves them |
| 3 | Add "save HR's number before you delete" and "do not install on a shared phone" to the message? (U-1, U-2) | Surbhi | the Hindi read |
| 4 | Put HR's number on the expired-password sentence? (U-6) | Surbhi | the sign-in page words |
| 5 | Add the future-date sentence to the banner? (X-1) | Surbhi | the banner words |
| 6 | Is default A9 acceptable now that she has heard it? | Surbhi | none |

## Assumptions

- `[ASSUMPTION]` DTC HR sends from a phone, one hire at a time.
- `[ASSUMPTION]` Payroll and leave start from the Employee's joining date (X-1). I did not read them.
- `[ASSUMPTION]` Nobody is in a hurry at DTC: the first real promotion is one hire with HR watching.

## Kill criteria

Stop and rethink if: (a) any of the first five real hires cannot get past the English change-password page without a call; (b) the first promoted login is found missing; (c) the dev measurement of the link press is over 2.5 s; (d) a worker is found signed in by someone else.
