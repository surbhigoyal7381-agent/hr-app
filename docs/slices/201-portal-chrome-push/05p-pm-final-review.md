# Slice 201 (ALV-764) phone notifications: PM final review

Date 23 Dec 2026. Reviewer: product manager agent. **I recommend. She decides.** I am not a lawyer.
Risk tier 1 (who sees what, personal data).

## Verdict (bad news first)

**READY FOR A DEV PILOT, WITH CONDITIONS. NOT READY FOR ANY REAL COMPANY.**

- **No real push has been seen on a real phone.** Every "met" below is a code reading or an automated test. Nobody has pressed Chrome's Allow, and nobody has seen the line on a lock screen.
- The strip was measured at 8.5% of a 360 x 740 frame in desktop Chrome. She told me the real portal on a real phone was bigger than drawn (memory, 19 Dec). **The 10% promise is not proven on a phone.**
- One decision she gave was built differently: "Not now" is kept on the server, not in the browser (section 2, row 1).
- Seven points are still hers. Four need an answer before a real company. Two (work counts, a named watcher) need one before the dev pilot.

**Conditions for the dev pilot:** (1) her answer on work counts, row or Redis (security's condition); (2) `developer_mode` read on the dev site (security's condition); (3) a named person who reads `web_push.log` (nobody is named); (4) key made only on her word; (5) test people only, every other company switch left off; (6) the first pilot task is the phone checklist H1 to H19 in `04-test-report.md`, on a real Android phone, including a real push and the real strip size.

## A worked example (read this first)

Meena works the counter at a store. She has one scan a day, in the evening, so her day is "held".

1. 7:00 am. The held-day job writes her reminder. At about 7:05 her phone shows "Alvora: You have something new".
2. She taps it. The Notifications page opens. It says a day is not paid yet. She cannot fix it herself, because she has no morning reader.
3. Next morning, same line. The day after, same line.

This is exactly what she asked for ("every morning until fixed"). It is also the most likely way people will come to hate the feature. Section 3 says why, and what to do.

Second example, the other half. Ravi manages 40 people. At 11:02 a leave request arrives. At 11:05 the check sees his "leave approvals" count go from 3 to 4. His phone shows the same line. If his 7:05 line is still on his screen, the new one **replaces it without a sound** (the code sets one tag and no re-alert; Chrome's behaviour is inferred, not tested on a phone).

## What I read

Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD `7d775cd3` per your brief. I did not run git (no shell), so I did not check the HEAD myself.
- `alvoraa_portal/alvoraa_portal/web_push.py`: lines 170-834, whole (`eligible`, `state`, `subscribe`, `hr_card`, `hr_save`, `count_as`, constants at 454-471, `_run`, `_chunk`, `_decide`, `_pushable`, `_deliver`, leaver hooks).
- `notices.py` lines 165-240 (`bell_rows`, `NOTICE_DOCTYPES` at 65). `field_app_pwa.py` 395-445 (the service worker). `hooks.py` (grep: lines 436, 510, 603, 961, 1101, 1238). `held_reminders.py` (grep: 283-289, the renewal).
- `public/js/ess/portal.js` 9270-9320, 10250-10503 (strip, sheets, sign-out, HR card), 12943-12960 (night hint); grep for every `wpOpen`, `wpStart` call (9982, 33030). I did not read `org-settings.html` or `notifications.html`.
- Slice docs: `00-decisions.md` (all), `01-product-brief-v2.md` (all), `04-test-report.md` (round 3, most), `05-review.md` re-review, `06-security-review.md` re-check, `07-devops-inputs.md` section 5 (top half), `03-implementation-notes.md` fix rounds, grep of `02-functional-spec-v2.md` and `01c`. **Not read in full:** `01b-ux-design.md`, `prototype-v4`, `01-flowchart.mmd`, `01c`, spec v2 (headings and grep only).
- `explain-the-outcome.md` does not exist in `.claude/context/`. I read `usage-discipline.md` and the repo rules in `CLAUDE.md`.
- **Not run by me:** any test, any phone, any server. Test counts are the test engineer's.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| **Frontline employee, own Android Chrome phone** | A notification for what is in their portal bell | **Partly met** | Code: portal-only logins get only rows `notices.bell_rows` would show (`web_push.py:695-705`). Tests green. **Not on a real phone.** |
| | Can find and turn it on | **Partly met** | The offer is drawn only when the Notifications page opens (`portal.js:9982`). Someone who uses Home and never opens that page is never asked. Nothing on Home points to it. |
| | "Not now" and later change of mind | **Met (code)** | `quiet` is kept per login; the page then shows "Notifications on this phone are off" with a Turn on button (`portal.js:10353`). They are not asked again with a big strip, but the small line stays. Built on the server, not the browser: see section 2. |
| | A held day fixed every morning until fixed | **Met in code, not proven at 7 am** | The renewal changes the row's creation time (`held_reminders.py:288`), so it counts as new (`_decide`, `web_push.py:682`). One unit test (`_qa_held`). DevOps says the 7 am timing on a busy queue was never measured (OPS-89). |
| **Frontline employee, shared handset** | Earlier person's push gone when the next person starts | **Mostly met** | Sign-out removes this phone's address (`portal.js:10435`). The next person's first portal load removes it (`wpStart`, `portal.js:10283`, boot at 33030). DOM test fails when removed (test report section 3). **Not on a real phone (H16).** Still open: a phone where the next person never opens the portal in Chrome (other pages, Desk, the Android app). |
| | Nothing readable by a bystander | **Met by design** | Fixed text in the worker (`field_app_pwa.py:413-415`): title "Alvora", body "You have something new". No data comes in the push. |
| **Manager or approver** | A push when waiting work grows | **Partly met** | `count_as` counts as the person, per kind (`web_push.py:432-449`); a rise pushes (`:690`). Gaps: arrive and resolve in one check = no push; a daytime stop of 15+ minutes drops the rise (`:551`, her call 1); a second line replaces the first silently. |
| | A manager with 40 approvals is not flooded | **Met** | At most one push per person per check (`_decide` returns one yes/no), and one tag. |
| | Tap lands where the work is | **Not met, by design** | Every tap opens `#notifications` (`field_app_pwa.py:423-426`), not Approvals. Inferred: that page lists the waiting-work half. Not checked on screen. |
| **HR Manager** | Turn on or off for a company, hear the limits | **Met (code, one wrong sentence)** | `hr_card`/`hr_save`, guard on Company save (`web_push.py:363-378`), night hint (`portal.js:12945`). A failed save shows "Could not turn on. Nothing changed." even when turning OFF (`portal.js:10501`, her point 5). |
| | Count of people, never who | **Met** | Shown only at 5 or more (`web_push.py:381-389`). HR therefore cannot tell if the channel works. |
| | Know when the channel is dead | **Not met** | "Last good send" dropped on her word. Nothing on screen. The only sign is `web_push.log`, a file in the sites volume (DevOps OPS-91). |
| **Office (Desk) user** | A push for what lands in the Desk bell | **Partly met** | Every fresh unread row for them counts (`_pushable`, `:695-700`), her decision B. But a tap opens the portal Notifications page, which does not list Desk-only rows (decision f, accepted for the pilot). |
| **CXO** | A push when a kind of waiting work grows | **Met (code)** | Her strategy decision 3. Not proven on a phone. Many CXOs also hold an office login, so they get decision B rows too. |
| **System Manager at Alvora** | Stop-all, key, hosts without a deploy | **Met (code)** | Site config keys read each batch (`web_push.py:63`, `:531`). |
| | Watch for a dead channel | **Not met** | No name. No alert. Log file only. |

## 2. Spec and decisions: what differs

**Built differently from what she decided**

| # | She decided | What is built | Approved? |
|---|---|---|---|
| 1 | Design gate Q1: "Not now" is remembered **in the browser**, per person | Kept **on the server** under the login (`state`, `quiet`, `web_push.py:275-276`). Spec line 333 and AC-65 still say browser. Effect: "Not now" on one phone silences the strip on all of that person's phones. | **I found no approval in `00-decisions.md`.** Ask her. |
| 2 | Spec AC-115: look-back **30** minutes | Built **10** (`LOOK_BACK_MINUTES = 10`, `:455`) | No. Her point 3. |
| 3 | 23 Dec: "everything that goes to the bell goes to the phone", no daily limit | A work rise in a daytime gap of 15 minutes or more is dropped (`:551`) | No. Her point 1. |
| 4 | Words only from the agreed table | Two refusal sentences, the aria-label "Notifications on this phone", and "Could not turn on. Nothing changed." reused for the HR save failure | No. Her points 4 and 5. |
| 5 | "Last good send" for System Manager | Dropped on her "ok go ahead" | Yes. Code removed (grep per implementation notes). |
| 6 | Strip no more than 10% of the phone | 63 px = 8.5% of a 360 x 740 frame in desktop Chrome. Sheets (explain, blocked) were not measured at all. | Measurement is not on a phone. |

**In the bell, but will NOT reach the phone** (each with an example)

1. **Anything made from 9 pm to 7 am.** A notice sent at 10 pm waits in the bell. By her decision.
2. **A row made at 8:52 to 8:59 pm.** Created at 8:57, checked at 9:02: the run stops at night, so it is never pushed. Known gap, small.
3. **A row the check sees late.** The 7 am held-day job and the check share the `long` queue. If the check starts more than 10 minutes after the row is written, **that morning's held-day push is lost**, silently. Not measured (OPS-89).
4. **Waiting work that arrives while the check was down for 15+ minutes**, even at 2 pm. Example: the scheduler stalls 20 minutes, Ravi's new leave request lands in the gap, and he never gets a push for it.
5. **Waiting work that arrived before the person turned push on, or overnight.** No catch-up.
6. **Work that came and went inside one 5-minute check**, or one arrived while another was decided (net count same).
7. **My own open requests** (decision c, not counted by the bell either).
8. **A person with two Employee records where one company is switched off:** `eligible` needs every Active record in a switched-on company (`:211`). Nobody is pushed.
9. **Anyone who cannot get push:** iPhone Safari outside the Home Screen app; Chrome with notifications blocked; the Android app (nothing drawn, `portal.js:10300`); people who never open the Notifications page.
10. **A row already read** before the check runs. Fine.

**Reaches the phone, but is not in the portal bell**

1. **Office logins: assignments, shares, mentions, "report is ready", "may have stopped sending punches", "document expired".** DTC data (23 Dec): the 3 am "document expired" rows are held back by quiet hours, but the daytime ones (69 punch rows to 7 people, 27 report rows to 4) will push. They tap in and the portal page shows nothing new. Her decision B.
2. **A rise in one kind of work when the bell number did not move.** CXO: decision 3.
3. **A manager's held-day "counts only" row**, renewed every morning: the supervisor gets a push every morning while any report has a held day.

## 3. Scenarios nothing covers

Labels: **proven** = I read it in code; **inferred** = follows from the code, not seen; **not checked**.

### Cross-functional impact

| Scenario | Effect, size | Label | Recommend |
|---|---|---|---|
| **Email is muted on production** (memory). Push is then the only channel outside the portal. A person who never turned it on, or has an iPhone, gets nothing, and may think "they said everything reaches the phone". | Large for trust | inferred | Say plainly in the pilot note: push is opt-in, Chrome on Android only. Log a ticket. |
| **Held-day push depends on the 07:00 job and the 10-minute look-back** | Medium: one lost morning, no sign | inferred | Take 30 (her point 3) and time it on dev at 7 am. |
| **HR switches the company on when nobody has opted in** | Small: nothing is sent; people see an offer only on the Notifications page. HR sees no count until 5 people join. | proven | Accept. Tell HR the card shows "fewer than 5" for a long time. |
| **A leaver mid-save** | Handled and tested (round 3): rows go, a stale one is cleaned next check. | proven (test report) | Accept. |
| **Rows written when a person opens the app** (waive-off "closed") push while they are already in the app | Tiny | inferred | Accept. |
| **Pilot company's time zone** not read (OPS-19). 07:00 and 21:00 are site time. | A wrong zone puts pushes at night | not checked | Read it before the pilot company switches on. |
| **Error rows**: a broken part can write about 39 Error Log rows per run (review m4 leftover) | Medium on a 40-person site | proven (reviewer) | Her call; log a ticket. |
| **A bad person-row** now skips that person, up to 3, then ends the run (`SKIP_STOP`) | A fault that hits everyone ends the run quietly | proven | Accept; the log line says `halt=error`. Needs the named watcher. |

### Persona usage bias

| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| **Meena, evening-scan worker, daily line for a day she cannot fix** | The phone nags her about pay she cannot change. | proven that it is sent | **Her decision stands, but I would ask once more** after the pilot: the held-day line could stop after day 3 or when the person has no way to fix it. Needs her yes; it is not a code change I will make for her. Do not hide this from the pilot readout. |
| **One silent line that never says what it is** | A worker taps, finds a notice about a mark or a loan, and learns to ignore the line, or fears it. | inferred | Measure turn-off in 14 days (brief criterion). |
| **A later push replaces the first with no sound** | If yesterday's line is still showing, a new approval does not alert. A manager can miss the point of the feature. | inferred (no `renotify` in `field_app_pwa.py:413`) | **Test on a real phone first.** If true, decide with her: re-alert (one word in the worker), or accept. |
| **Manager with 40 approvals** | One line per check, not 40. Good. A pending count that never reaches zero still pushes only on rises. | proven | Accept. |
| **Office user mentioned by colleagues all day** | Each mention pushes (decision B). No daily limit. | proven | Watch the weekly count in the pilot. |
| **"Not now" once** | The big strip does not return. A small "off" line with Turn on stays on the Notifications page. Nothing elsewhere ever offers it again. | proven (`portal.js:10353`) | Accept. Tell her plainly it is a quiet line, not a re-ask. |
| **Never opens Notifications** | Never sees the offer. Real adoption may be far under what she expects. | proven | Her call: a one-line pointer on Home is a new slice, not this one. Measure first. |
| **Chrome notifications blocked** | Strip says "Chrome is blocking notifications from Alvora" with a How to fix sheet. | proven | Accept. |
| **iPhone** | "First add Alvora to your Home Screen" sheet. Whether push then works for them was never tested. | proven (words); not checked (works) | Keep the pilot to Android. |
| **Android app user** | Nothing drawn, nothing said. They still think "everything goes to the phone". | proven | Say it in the pilot note; Firebase is a separate decision. |
| **Hindi-first user** | The lock-screen line and the strip are English only (the worker's text is a fixed string). All 585 users are `en` today. | proven | Log a ticket. |
| **Shared handset, never signs out** | First person keeps getting the line. Accepted (brief decision 3). | proven | Accept. |
| **The strip on a real phone** | Possibly over 10% (her earlier real-phone finding). | not checked | Measure on the pilot phone before she is shown "done". |

### Persona psychology

| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| **A buzz about a loan or a mark** with a generic line | A bystander sees the phone buzz and may ask. Medium on a shared phone. | inferred | Counsel Q-C4. |
| **Held-day every morning** | Feels like blame; a person who cannot fix it may switch push off, and then also miss real notices. | inferred | See above. |
| **HR gets one row per waive-off decision, no cap** | Heaviest load, may switch off | inferred | Pilot count. |
| **"Everything is also in the bell" lines** | If she turns it off at night, people may think nothing was sent. The night hint tells HR; employees see a quiet line in the sheet. | proven | Accept. |
| **Gaming** | None found. One push per person per check. No way to push another person. | proven | Accept. |

## 4. The seven open points

| # | Point | My recommendation | Settle before |
|---|---|---|---|
| 1 | Gap rule | Keep the "start again after a gap" for the first check after the night only. For a daytime stop, let a rise push late (one line, once per person). Cost: a late line, never a flood, because there is one push per person per check. Needs a code change. | **Real company** |
| 2 | Work counts on the row or in Redis | Security wants Redis. The figures are small (`{"leave_approvals": 3}`), but they hint who is an approver, and they sit in backups. A Redis flush would then act like a gap (point 1). I lean to **the row, with her written acceptance, for the pilot only**, and Redis only if counsel objects. This is my judgement, not a finding. | **Dev pilot** (security's condition) |
| 3 | Look-back 10 or 30 | **30.** Reviewer and security agree. `last_pushed` stops repeats. At 10, a late 7 am check loses that day's held-day push. | Real company (one number; do it now) |
| 4 | Two refusal sentences (and the aria-label) | Show her the exact words. They only appear on an odd path. Accept as written if she likes them. | Real company |
| 5 | A failed switch-off shows "Could not turn on" | Needs a new sentence, for example "Could not save. Nothing changed." Her yes needed. Also, a failed personal turn-off is swallowed and says "off" (`portal.js:10404-10409`): if both the server call and the browser call fail, the strip says off while still on. Inferred, not tested. | Real company |
| 6 | A misspelt host list hard-deletes sign-ups | **Refuse and delete nothing**, as an empty list already does. Include `[""]`. | Real company (Alvora sets the list at switch-on) |
| 7 | Named watcher for a dead channel; counsel Q-C1 to Q-C4 | **A name before the dev pilot**, since the pilot is when the log is read. Without a name nobody learns the channel is dead. Counsel: before a real company, not dev. Q-C4 (money and discipline kinds on a lock screen) is the one that can change scope. | Name: **dev pilot**. Counsel: **real company** |

## 5. Before any real company

1. A real push seen on a real Android phone (Allow, lock screen, tap, tag behaviour, shared phone H16).
2. Strip and sheets measured on a real phone, against her 10%.
3. Points 1, 3, 4, 5, 6 settled and built; point 2 answered.
4. Counsel Q-C1 to Q-C4. The person who watches the log, named.
5. Time-zone read and the 7 am timing measured on the pilot company.
6. Her answer on "Not now" server versus browser.
7. Production key and hosts made and set only on her word. CI groups 2 to 6 and payroll run or waived in writing (DevOps OPS-81).

## Subtract pass

I removed a long note on iPhone behaviour and a table of every error path, because the reviewers cover them. I removed nothing that a persona would feel. I did not find anything in the build that should be deleted.

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| Was server-side "Not now" approved? | She | Spec line 333, AC-65 |
| Held-day line: every morning without end, or stop after some days? | She | Pilot readout |
| Silent replacement: re-alert or accept? | She, after a phone test | Manager value |
| Named watcher | She | Dev pilot |
| Work counts: row or Redis | She | Dev pilot |

## Assumptions

- `[ASSUMPTION]` Chrome on Android replaces a same-tag notification without sound when no re-alert flag is set. Not tested.
- `[ASSUMPTION]` The Notifications page lists waiting work as well as notices, so a tap about work lands somewhere useful. Not checked on screen.
- `[ASSUMPTION]` HEAD is `7d775cd3` as told; the last small fix was not read by me beyond what the files show.

## Kill criteria

Stop and rethink if the pilot shows: the lock screen shows anything but the fixed line; more than a quarter of pilot users turn it off in 14 days; held-day people switch it off in numbers; a push reaches a person who signed out; or no one can say whether the channel is alive.
