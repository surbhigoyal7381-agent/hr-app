# Slice 201 — Chrome push for the portal: UX opportunities scan

**Mode:** opportunities scan (no design, no prototype). **Date:** 22 Dec 2026. **Author:** UX designer.
**Risk tier:** not named in the brief I was given. This touches personal data on a lock screen and
who receives what on a shared phone, so I treat it as **Tier 1** (go one up when unsure).

**What I read.** Code: worktree `.claude/worktrees/193-one-app`, branch `slice/193-one-app`, SHA `8f986b52`
(the tip of `origin/dev` you named). Local Frappe: container `hrlocal-bench`, Frappe 16.33.1 (it may differ
from dev). **What I did not do:** I did not open the portal in a browser. No login was used, no tenant was
looked at, no screenshots were taken. Everything below about "what a person sees" comes from code, not from a
rendered screen. Labels: **proven** = read in the code this session; **inferred** = my reasoning from code;
**not checked** = said so; **read** = a web page read on 22 Dec 2026; **[recall — verify]** = from memory.

---

## 1. Current state: what notices a person gets today

### 1.1 One service worker exists, and it does nothing (proven)
- `www/hrms-employee.html` lines 104-112 register `alvoraa_portal.field_app_pwa.portal_service_worker`,
  scope `/hrms-employee`. `field_app_pwa.py` line 405-409: the worker has only `install`, `activate` and an
  empty `fetch`. No `push` listener, no `showNotification`. The check-in page registers a second worker
  (`www/field-checkin.html` line 1360-1366, scope `/checkin`).
- Its own comment says "caches nothing" and "failure is swallowed". So a push listener would be added to a
  worker whose rule is "do nothing that can break the portal". **Risk:** a bug in a new push listener
  would be in the same file that makes the portal installable.

### 1.2 Where a person is told something inside the portal (proven)
| Surface | What it holds | Where in code | Who |
|---|---|---|---|
| **The bell** (`nf-bell`, top bar) | One number = work owed + unread notices. Tapping goes to the Inbox page. | `next-frame.js` ~1099-1207; sum written only by `ntPaintBadge()`, `portal.js` ~9268 | Everyone with the new portal |
| **Pending for you** (Home card) and **Inbox** | Work owed: leave approvals, expense approvals, goal updates, attendance fixes, shift requests, waiver requests, policies to read, documents, loan reminders, check-in replies, new joiners; "my requests" are shown but **not counted** | `inbox_api.py` `_part_*` functions; `get_inbox` | Managers and HR see most; an employee sees policies, documents, own requests |
| **Notices** (Home card, "See all" sheet, bell) | Unread/read notices from `Notification Log` rows | `notices.py` `notices_feed` | Everyone |
| **Announcements** (slice 076) | A "Notice Sender" writes one `Notification Log` row per person, type "Alert" (so Frappe never emails it) | `announcements.py` `_write_rows` | Everyone in the sender's audience |
| Other writers of `Notification Log` rows | Grooming marks, held-day reminders, advance/loan reminders, leaver-report outcome, goal check-in, data review, punch-fix result, leave rules | `grooming.py`, `held_reminders.py`, `advance_loans.py`, `leaver_report.py`, `goal_checkins.py`, `data_review.py`, `punch_fix.py`, `leave_rules.py` | Varies |
| **Email** | An announcement can also email, only if the sender ticks it **and** email is on for the tenant | `announcements.py` `email_is_active()` | Muted on production (see 4) |

### 1.3 Two kinds of "something is waiting" — a fact that decides the design (inferred, from the code above)
- **Notices are stored rows** (`Notification Log`). One hook on a new row would see all of them.
- **Work owed is not stored.** `get_inbox` works it out live from leave, expense, attendance etc. There is no row
  when a leave request arrives for a manager. Pushing "a leave request is waiting for you" therefore needs a
  new trigger on each request type, or a notice row written at that moment. This is the main cost driver
  for the manager's push. It is a question for the engineer, not decided here.
- The existing rule in `ux-learnings.md` (slice 083): *a notice is read/unread, an approval is done/not done;
  never let a tap on a task mark anything.* A push is a third way to see the same thing. **Recommendation:** a
  push never changes read or done state; tapping it opens the page and the page decides.

### 1.4 What Frappe already gives (checked in the container, not yet tried)
- `frappe/push_notification.py` and the DocType **Push Notification Settings** exist. Fields: "Enable Push
  Notification Relay", API Key, API Secret; saving fails unless site config has `push_relay_server_url`. The
  class talks to a "notification_relay" with **FCM tokens**. (proven: read the files.)
- **Inferred:** this is Frappe's relay for the Frappe mobile app (an outside service, a Firebase token per
  device). It is not browser web push with our own key pair, and it would send our users' notice text through
  a third party's relay. **Not checked:** whether the relay supports browsers at all, and whether dev or
  production has it switched on. Frappe-first means the engineer must answer this before any new code.
- Frappe's own **Notification Settings** DocType (per-user "enable email notifications", per-event) exists;
  not read in detail. **Not checked:** whether it has a place for a push choice.

### 1.5 Not checked at all
Content-Security-Policy and nginx limits on a push subscription; real counts of `Notification Log` rows per
person on DTC (PPJ has 2,016 rows and zero notice kinds — an old finding in `ux-learnings.md`); how the portal
looks on a phone today; the Android app (out of scope).

---

## 2. How others handle push (whole products)

Honest limit: I had no trial accounts. Three searches and one page read. Most rows are from what vendors say.

| Product | What I found | Label |
|---|---|---|
| **greytHR** | Default-on push for Leave Apply, Leave Forward, Apply Regularization, Leave Approved. Admin can switch more event types on (joining, confirmation, resignation, contract renewal are named as event types). The employee must turn notifications on in the **phone's own settings**; no in-app per-event choice is described. Quiet hours and lock-screen text: **not mentioned**. | read, 22 Dec 2026 ([greytHR help](https://www.greythr.com/help-admin/employee-settings/manage-notifications-mobile-app/)) |
| **Keka** | Admin sets "Event Triggers" under Communications; clock-in and clock-out reminders go by **push**, leave and penalty reminders by **email**. The Inbox in the app holds requests and notices. Employee mute option: not found. (A 403 stopped me reading the article itself; this is the search summary.) | read (summary only), 22 Dec 2026 ([Keka help](https://help.keka.com/hc/en-us/articles/39946811861009-Proactive-Attendance-Leave-Reminders)) |
| **Darwinbox, Zoho People, BambooHR, Rippling** | The search returned nothing about them. I have **no evidence**. From memory: apps push approvals and a few reminders, and the choice sits in the phone's settings. | **[recall — verify]**, not used for any decision |
| **Chat tools (Teams, Webex, Freshdesk)** — not HR, but the quiet-hours pattern | Teams and Webex have scheduled quiet hours under Notifications; Freshdesk sends one "you may have unread notifications" at the end of quiet time. | read, 22 Dec 2026 (search summary) |
| **Browser rules** | Chrome on Android shows a push only after the person says "Allow"; a page that asks on load is easily blocked and then hard to undo. iPhone Safari allows web push only for a site added to the Home Screen. Rules change; recheck before the design. | **[recall — verify]** |

**What this tells us.** (1) HR products keep the push list **short and about action** (approve, applied, approved,
clock in). (2) The employee's off switch is mostly the phone's system settings — which a frontline worker does not
find. (3) Nobody I could read talked about lock-screen text or shared phones. That gap is where our promise (no
pay, no reasons) can be a real difference, but I have no evidence competitors fall short, only that they did
not say.

**Do not copy:** an admin switching push on for every event type with no employee choice; "off only in system
settings"; chat-style quiet hours as the answer to pay-related pushes (quiet hours do not fix a lock screen).

---

## 3. Persona by persona

Size: S, M, L (rough, for the PM). "Needs" = needs a new trigger beyond a stored notice row (see 1.3).

### Employee (laptop or phone)
| Idea | Job it serves | Evidence | Size |
|---|---|---|---|
| Push only for things the person must act on or was told by HR: **a notice/announcement**, **their request was decided** ("Your leave request has an answer"), **a day needs fixing / held-day reminder** | Know without opening the portal; the held-day reminder exists today as a stored row, so it is cheap | `held_reminders.py` writes rows; Slice 087 finding: a confirmation nobody sees fails closed and the person pays | S (rows) / M (decisions need trigger) |
| **Ask only after a reason**: a calm "Tell me about notices on this phone" card on the Notices or Inbox page, with one line on what will and will not be shown. Never at first load, never at sign-in. | Allow rate; no blocked permission | Same pattern as "Explain before the system asks" (P-pattern, slice 013) | S |
| **Turn off in the portal**, in the profile menu, in one tap, plus a plain line "You can also turn off in Chrome settings" | Control; a blocked permission is hard to undo | greytHR leaves this to system settings; that is the weak spot | S |
| **Never** push: pay figures, deductions, leave reasons, ratings, goal scores, "you were absent". Generic words only: "You have a new notice." | P9 (own pay/standing is shut by default); one-way rule | `ux-learnings.md` P9; slice 095 note: outside the portal a notice says only that something is waiting | rule, S |

### Frontline / shift employee on a shared or low-end Android phone
| Idea | Job | Evidence | Size |
|---|---|---|---|
| Push is **off by default and the ask is explicit**; the first screen after the person says yes shows "On this phone, for <first name>" so a coworker sees whose it is | Shared phone: a notice for A must not appear to B | Phones are sometimes shared (source request); slice 193 note: "a lock does not fix a shared phone" | M |
| **Sign out removes the subscription for that person on that browser**, and the worker never shows a push when nobody is signed in or a different person is | A coworker signs in on the same Chrome and sees the previous person's notice | **inferred**: a push subscription belongs to the browser, not the person. The server must key it to the person and drop it at sign-out. Risk if wrong: a notice goes to the wrong person. ⚠ COMPLIANCE | M |
| Words in the person's language, short, one line | Hindi/Punjabi first | Today every user is `en` (`ux-learnings.md` / memory: 585 users all "en"); so English first, wording kept short enough to double | S |
| Very few pushes (the PM sets a cap) | A shop-floor phone buzzing all day gets blocked | Inference | S |

### Line manager
| Idea | Job | Evidence | Size |
|---|---|---|---|
| **One push per kind, grouped**: "3 requests are waiting for you" — not one per person, and no names or reasons on the lock screen | Approves in one action; sees the exception, not the 18 | Competitors push each leave apply (greytHR); a grouped line is the opposite and fits "exceptions before lists" | M (needs trigger, 1.3) |
| Tap lands on the **Inbox group** for that kind, not on Home | Act where you see it | Existing Inbox has inline Approve/Decline | S |
| **A one-way-rule check:** the manager's convenience must not mean an employee gets a "your manager looked at your record" push | Never improve a manager's convenience by degrading an employee's | `product-context` §2 | rule |

### HR Manager
| Idea | Job | Evidence | Size |
|---|---|---|---|
| The same grouped approvals push, plus **data to review / joiner steps waiting** | Month-end pressure; HR has many tabs | Inbox parts `joiners`, `documents`; HR works on laptops, so push on desktop Chrome matters more here than for staff | M |
| **A company switch, off by default**, with a plain line of what it changes ("People who choose to turn it on will get notices on their phone or computer") and a count of how many have | Say clearly when a change affects everyone | `product-context` §2 HR rules | S-M |
| HR sees **how many people turned push on**, never who read what | Rollout without watching individuals | Counsel: no "who read it" without security review (slice 083 ⚠ 4, ⚠ COMPLIANCE) | S |

### CXO / founder
| Idea | Job | Evidence | Size |
|---|---|---|---|
| **Nothing by default.** At most the one notice a sender chose to send them. No daily figures on a lock screen. | One number they trust, five minutes, on a phone | A CXO gets one row per *kind* in the bell (portal.js `ntWorkOwed`), so the count is already small; a figure on a lock screen is a data leak risk | rule |

### Who pushes would annoy (proven or inferred)
- A push per leave request to the manager of a 400-person team (inferred).
- A push for "my request is still pending" — the bell already refuses to count those (proven, `NT_SKIP`).
- Any push repeating the held-day reminder daily. Memory: held-day reminders exist and DTC cannot fix "no scan" for 40% of November; a daily buzz for something a person cannot fix is a nag, not help.
- A push at night. Quiet hours: **not designed**; the PM decides if needed. Cheapest honest option is to send nothing between 9 pm and 7 am (rule, not a setting), but that is not mine to pick.

---

## 4. Constraints I must carry

| Constraint | What it means for the experience | Label |
|---|---|---|
| **Email is muted on production; tenant login domains have no mailbox** | Push could be the **only** way a person is told outside the portal. So a person who opts out is simply not told — design must say so in plain words at the off switch, and the in-portal bell stays the full record. | proven (memory, `announcements.py` `email_is_active`) |
| **Pay figures and leave reasons must not show on a locked screen** | Push text is fixed, generic, set per kind in code, never built from a record. No names. A reason, amount or rating is never sent. | requirement |
| **All users are `en` today** | English only for the first version; keep sentences short; no machine Hindi shipped unreviewed. | proven (memory, ALV-462) |
| **Real phone sizes** | When the design stage starts, draw the lock screen and the opt-in card at 360 and 390 px, 16 px text, 44 px taps. A push shown by Chrome is not ours to style; draw it labelled "not ours". | requirement |
| **iPhone** | Web push there works only after the portal is added to the Home Screen (recall — verify). Say so in the ask, otherwise the card looks broken. | [recall — verify] |
| **Service worker scope `/hrms-employee`** | The worker cannot show a push that opens anything outside the portal. Good: a tap can never land on the Desk. | proven (`field_app_pwa.py` header comment) |

---

## 5. Risks (first)

1. **A push on the wrong person's phone** (shared phone, sign-out, another person signs in). Privacy risk, ⚠ COMPLIANCE. Needs `hrms-security-privacy-engineer`.
2. **Text on the lock screen leaks.** Mitigation: fixed generic text; test that no record data reaches the payload.
3. **Work owed has no stored row** (1.3), so the manager's push is more work than the notice push. The PM should split: notices first, approvals second.
4. **A bug in the push listener breaks the only service worker** that also keeps the portal installable (1.1).
5. **Frappe's own relay may already cover part, or may send our text through a third party** (1.4). Check before building. If it is a relay, that is a privacy decision.
6. **Opt-in rate is unknown.** If few say yes, the "only channel outside" idea fails. HR needs the count (see 3).

## 6. Questions for you (each changes the brief)

1. **Who gets a push first?** My suggestion: everyone, for **notices only** (rows already exist), then managers' approvals. OK?
2. **Is "off by default, per person opt-in, company switch also off by default" right?** My suggestion yes; it is also the cheapest.
3. **Shared phones: at sign-out, drop that person's push on that browser?** My suggestion yes, always.
4. **Does the Frappe relay (third party) count as acceptable, or must web push go direct from our server with our own key?** Owner: you, with security.
5. **Quiet hours: none, or a fixed night rule (my suggestion: none sent 9 pm to 7 am)?** Owner: PM.
6. **May HR see how many have push on (a count only)?** My suggestion yes.

## 7. Subtract pass
Removed from this scan: per-event settings screen for staff, per-person quiet-hour times, push for CXO figures, rich pictures/buttons in a push, a "digest" email fallback. None is needed to meet the request. Nothing else removed.

## 8. Not in this slice (for you to decide later)
Per-event choices, Hindi wording, phone-app push (Firebase), digest of missed pushes, reminders for check-in.
