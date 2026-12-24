# Slice 201 (ALV-764) phone notifications: senior architect review (step 5)

**Verdict: BLOCK.** One P1: on a shared phone, the second person's sign-in does not remove the first person's push until they open the Notifications page. That breaks AC-80 and SEC-12, and DTC's 441 shared factory handsets are exactly that case. The fix is small (about 10 lines of JS). Three P2s also need a fix or her written yes before any real company. Nothing here is P0. Push, key and data are all safe. **This verdict is advice. She decides.**

**What I read, and what I could not run (read this first)**
- Code: worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD `38c9fcc6`. Diff `99cfc7eb..HEAD`: 25 files, +4,357 / -28, 20 commits. All of them are by the slice's own engineer and tester. **There are no merge commits and nothing came in from anyone else** (proven: `git log --merges` gives 0). `origin/dev` is still at `99cfc7eb` (proven: `git rev-parse origin/dev` after a dry-run fetch).
- I read these in full: `web_push.py` (744 lines), the DocType, the `notices.py` diff, `announcements.notice_reach`, `field_app_pwa.py` (the worker), `hooks.py` (the diff), the portal.js `wp` block, the night hint, the three templates and the CSS. I also read the code those depend on: `inbox_api.parts`, the loan and joiner parts, `held_reminders._put` / `run_company`, `grooming._readable`, `held_day._may_change_settings`, and the bell's `ntWorkOwed` / `NT_SKIP`.
- Docs: `00-decisions.md` (all), `02-functional-spec-v2.md` §7 (the ACs I name below) and §8, `01c` (SEC-12, PRIV-3, PRIV-6, PRIV-7), `07-devops-inputs.md` (OPS-25, 52-59), `00-impact-analysis.md` §4.4, §4.12, §6 and §7, `03`, `04`, and the `prototype-v4/index.html` word table and renderers.
- Frappe behaviour: I read a **Frappe 16.22** copy at `/Users/mac/Recruitment-ai-app/tci-agents-wt/frappe`. That is not the bench's 16.33/16.35, so every Frappe claim below is **inferred** for this stack.
- **I ran no Frappe test.** The brief told me not to touch any container. Every test count below is the tester's (`04`). I did not see it myself. What I did run: `py_compile web_push.py` OK; `node --check portal.js` OK; the DocType JSON parses; `check_portal_trays.js --static` gives "38 found, 38 in INVENTORY, 0 problems", **the same result `04` claims**. I also compared every word of prototype-v4 with the code using a script (results in §3).

---

## 1. Findings, worst first

### P1 (blocks the release)

**B1 · The next person on a shared phone does not remove the first person's push on sign-in. It only happens when the Notifications page is opened.** *Rung 1-2 (privacy of a shared phone).*
- Where: `portal.js` `nfOpen()` (line 9982) is the **only** caller of `wpOpen()` (proven by grep: one caller). The only clean-up is inside `wpOpen` (`portal.js` about 10295-10300).
- What it should do: SEC-12 (`01c` line 427) says "once per signed-in session, **on the first portal page load**". AC-80 says "When Ravi loads the portal". The spec's flowchart (line 124) says "next person's first load removes it silently". Her design decision 4 says the first person's push "is removed silently".
- Scenario: Anita turned it on, on a DTC factory handset. Her session expires (no sign-out, which is AC-82's accepted case). Ravi signs in on that handset and uses Home and Attendance. → Anita's row stays, and the check keeps pushing "You have something new" for **Anita** to the phone Ravi is holding, every time her bell gets something. → Ravi is buzzed for someone else's items. That is the exact case decision 4 was made for. The clean-up only happens if Ravi opens Notifications or taps the push.
- Harm: small. No words, names or kinds leak, and a tap shows Ravi his own bell. But the AC and the security requirement are not met. On this repo's scale, an AC not met is P1.
- Smallest fix: on portal start, once per session, run only the first half of `wpOpen`. That is `wpSub()`; if there is a subscription, `state({endpoint})`; if not `mine`, `sub.unsubscribe()`. `getSubscription()` is local, so a browser with no subscription pays nothing. Add one DOM test that boots the portal without `nfOpen` and asserts the `state` call and the unsubscribe.

### P2 (fix, or her written acceptance, before any real company)

**M1 · A row older than 10 minutes at check time is never pushed. The check often runs late at 07:00, so the held-day push can be lost silently.** *(This is D-11. It is not only a spec line.)*
- Where: `web_push.py:443` `LOOK_BACK_MINUTES = 10`, used at `:563`.
- What the documents say: AC-115 says "only rows made in the last **30** minutes can be pushed". Spec line 106 says "last 10 minutes (**never older than 30**)". The impact analysis (§4.4 step 4) says "last 10 minutes (**hard cap 30**)", and §7 says "the 30-minute look-back decides". The build has a flat 10, so rows aged 10 to 30 minutes are lost. AC-115's test cannot catch this: pushing fewer rows still passes it.
- Why it is likely, not rare: one `worker-long` serves every site and runs one job at a time (`docker-compose.app.yml:313`; OPS-57 says "proven"). At 07:00, cron queues one `held_reminders.run_company` per company per site on `long` (`hooks.py:950`, timeout 900 s). The 06:30 data-review checks are also on `long`. The production scheduler ticks every 4 minutes (memory note; `07` OPS-52). Scenario: the held-day rows are renewed at 07:00:40 (`held_reminders._put` moves `creation` to now) → the check waits behind other tenants' 07:00 jobs and starts at 07:11 → the window starts at 07:01 → **every held-day row of that morning is never pushed**. Her decision 3 ("every morning until fixed") fails that day, and nothing says so.
- **Not checked:** how long the 06:30 and 07:00 `long` jobs take on production. That one number settles whether this happens every morning or never.
- Smallest fix: `LOOK_BACK_MINUTES = 30`. That is what AC-115 and the impact analysis say. `last_pushed` already stops repeats, and `daytime(r.creation)` already keeps night rows out, so a wider window cannot push anything twice or anything from the night. Update `test_the_look_back_is_ten_minutes` to the agreed number.

**M2 · The check always starts at the same login and never picks up where it stopped. So D-14 (one bad person) and any run that hits the 240 s limit silence the same people every run.** *(Your D-14 and a sibling.)*
- Where: `web_push.py:535` `people = sorted(...)`. `:519-520` stops at `RUN_SECONDS`. `:537-542` returns. There is no saved place to resume from.
- D-14, judged: the severity is right (P2). It is not a blocker, because it needs bad data and it is loud: one Error Log row every 5 minutes. But it is silent to the people it hurts. The tester's `expectedFailure` test proves it (`04`; I did not re-run it).
- Its sibling, not listed anywhere: OPS-25 (`07` line 287) promised "whoever is left is handled by the next run". The build does not do that. Scenario: the push service is slow but answering (each send near the 5 s read timeout, plus the 2 s wait and a retry) → about 13 people fit in 240 s → `halt=out_of_time` → the next run starts again at the same first login → **the same people near the end of the alphabet get nothing for as long as the slowness lasts**. The breaker (`:695`) does not trip, because some sends succeed. At the NFR design size (1,000 to 2,000 people) and the measured 43-123 ms per person, a normal run is also near 240 s.
- Smallest fix, two lines: (1) around the person's decision at `:576`, add `try: decision = _decide(...)` / `except Exception as e: _withhold("web_push: one person skipped", e); continue`. (2) Replace `sorted(...)` with `random.shuffle(people)` (or rotate from a cached offset), so a cut-off run never hurts the same people twice in a row.

### P3 (ship once written down with an owner)

**m1 · A run that stops right after a person's push forgets that person, so the next check pushes them again.** `web_push.py:588-590`: `if total["halt"]: break` comes **before** `_save(...)` and the commit. Scenario: Ravi has two browsers. Browser 1 gets 201, browser 2 gets 429 → `halt=rate_limited` → break → Ravi's state is not saved → the next check sees the same fresh rows and rise → browser 1 is pushed again. The same happens when stop-all is set between two browsers of one person. Fix: move the `_save` and its commit above the `break`. This is new; it is not in `04`.

**m2 · Quiet hours can be missed by minutes when the push service is slow.** PRIV-6 says "no call leaves from 9:00 pm". The clock is re-read only every `BATCH = 50` browsers (`:579-582`). `ttl_for(now)` uses the chunk's start time (`:584`, `now` from `:550`). The worst case for one send is about 18 s (3+5, wait 2, 3+5), so 50 sends can take minutes. A batch started at 20:59:30 can still be sending at 21:0x, with a TTL that is still above zero. Fix, one line: in `_deliver`, use `ttl = ttl_for(now_datetime())`, and stop (`halt="night"`) when it is 0.

**m3 · D-15, judged: P3 is right, but the likeliest cause is not a typo.** `address_ok` (`:120-121`) takes `web_push_hosts` as given. `bench set-config web_push_hosts fcm.googleapis.com` without `-p` stores a **string**, not a list (inferred from how bench usually behaves; not checked on this bench). Python then loops over its letters, no host matches, and `_deliver` (`:669-677`) hard-deletes every row it reaches. Smallest fix, one line: `if not isinstance(allowed, (list, tuple)): return False`, and treat it like an empty list in `_deliver` (stop, delete nothing). Whether an off-list row should be deleted at all (AC-40) stays her call.

**m4 · D-16, judged: P3, but with real numbers.** The look is after each chunk (`:544`). With fewer than 200 subscribers it **never runs before the run ends**. A broken loan or joiner part (they log their own row, `inbox_api.py:1240`, `:1283`) then writes about one Error Log row per person per check: 50 people × 168 daytime checks is about 8,400 rows a day, every day, until someone mends it. Also, `frappe.db.count("Error Log", ...)` counts **every** Error Log row on the site, so another job's errors can switch off work counting for this run. Smallest fix: look every 20 people inside `_chunk`, and count only `title like 'web_push%'` plus the two inbox titles.

**m5 · D-17, judged: P3, and her call. Here is a cheaper rule to offer her.** Today any gap over 15 minutes, a flushed cache or a Company save (see m8) starts the work figures again (`:532-534`). Offer her this instead: start again only when the last check was **not today** (or is missing). That covers the night, which is what AC-56 and AC-151 are about, and stops a daytime restart from dropping work silently. Whichever she picks, pin it with a test.

**m6 · The HR card shows a wrong message when switching OFF fails.** `portal.js` `orgPushSave`: `.catch(... e.message || drT("Could not turn on. Nothing changed."))`. Scenario: HR unticks, and the save fails with no message (the network) → the toast says "Could not turn on". That is wrong, and the word table has no line for "could not turn off". Ask her for the words, or show W-15 only when `on === 1`.

**m7 · The card is drawn differently from the prototype** (§3, items 2-5). Each difference needs her yes.

**m8 · A Company permission row is written on every tenant.** `after_migrate` calls `add_permission(COMPANY, "System Manager", 1)` (`:337-339`). Frappe's `add_permission` first copies Company's standard permission rows into Custom DocPerm when none exist (the code comment says so; read in the 16.22 copy). From then on, a future ERPNext or HRMS change to Company's standard permissions **no longer applies on that tenant**. The repo precedent for level 1 (`held_day.PROOF_LEVEL`) is on Attendance Request, not Company (proven: `held_day.py:180-193`). So this is the first such row on Company. It costs nothing today. It is a hidden upgrade cost and a migration-rehearsal item (DevOps already lists it). See also §6: this field and its permission row can be deleted.

### P4 (backlog, or her yes on words)

- **New sentences that need her yes.** (a) `web_push.py:356` "Only an HR Manager of this company or a System Manager can change phone notifications." (b) `:410` "That company is outside the companies you look after." (c) W-15 reused as the toast fallback (and wrong when switching off; see m6). **(d) The aria-label "Notifications on this phone" is NOT new.** It is in the prototype's own markup (`strip()`, `aria-label="Notifications on this phone"`); it is just missing from the word table. The engineer's flag on it can be closed.
- **W-39 was not built.** Decision 2 of the strategy gate says W-37 to W-39 are "for System Manager only", which reads as all three. W-39 says "tell your Alvora contact". For an Alvora System Manager that makes little sense, so leaving it out is reasonable. It still needs her yes.
- **D-18, judged: P4 is right.** It is existing code, the text has no variables, and it is limited once m4 is fixed.
- **The old cached `portal.js`:** not checked. If the asset URL carries a build stamp, a deploy refreshes it.
- `hooks.py:438` the comment "the four handlers above" now has five above it. `.btn-t` is a new global CSS class (`panels.css:3462`). No clash found by grep.

---

## 2. Does it deliver what she asked?

| Her ask | Built? | Evidence |
|---|---|---|
| Everything in the portal bell, notices half (8 kinds) | **Yes**, through the page's own filter | `_pushable` → `notices.bell_rows` (`web_push.py:629-630`). `bell_rows` is the moved middle of `notices_feed`, unchanged (diff read). Its only callers are `notices_feed` and `_pushable` (proven by grep, bare word) |
| Work waiting half | **Yes** | `count_as` → `inbox_api.parts()` as the person, without `my_requests` (`:433-435`). That matches the bell's `NT_SKIP = {my_requests: 1}` (`portal.js:9287`) |
| Office (Desk) bell rows for office logins (D-3 = B) | **Yes** | `:625-626` every fresh unread row when `user_type != "Website User"` |
| Quiet 9 pm to 7 am, no catch-up | **Yes**, but see m2 | `daytime()` on the row and on the check, TTL capped at 21:00, gap rule for work |
| No daily limit; at most one push per person per check | **Yes** | One `_deliver` per person per check |
| Held day every morning until fixed | **Yes in design, at risk in practice** (M1) | `_put` moves `creation` to now and sets `read = 0` each morning (`held_reminders.py:288-289`) |
| One fixed lock-screen line | **Yes** | The worker shows the constants 'Alvora' / 'You have something new' and never reads `e.data` (`field_app_pwa.py` diff) |

**In the bell, but would NOT reach the phone:**
1. Rows made 21:00 to 06:59, and work that rose at night (decided).
2. Rows older than 10 minutes when the check runs: a late queue or a stop of 10 to 30 minutes (**M1**).
3. Everything for people sorted after a person whose data throws, or after the 240 s cut-off (**M2**).
4. Work that rises during a daytime gap of more than 15 minutes, or after a cache flush or a Company save (D-17, m5).
5. Work that comes and goes between two checks, or one item done and one new **in the same part** within one check (the per-part count does not move). This is built as designed (OPS-56), but she has not been told in these words. Tell her.
6. A login with no Active Employee record, or one with an Active record in a switched-off company (decided: AC-33, fail-closed).
7. Not a loss, but **a push she may not feel**: one tag with no re-alert means that while yesterday's or this morning's line is still on the lock screen, later pushes **replace it without a buzz** (AC-25, AC-28, as specified). A person who never swipes it away gets one buzz, and then silence all day. This is in the spec. Make sure she understands it before the pilot.

**Would reach the phone, but is not in the bell:** none found, beyond what she decided. A CXO is pushed when a kind grows even if the bell number does not move (strategy decision 3).

---

## 3. Prototype parity (prototype-v4 vs the build)

A script compared W-1 to W-50 from the prototype's own `words` table with the `wp` block, the night hint and the worker (proven):
- W-1 to W-38 and W-40 to W-46: **found word for word.**
- W-39: **missing** (P4 above). W-47 to W-50: missing, correctly (not adopted).
- Only one `drT()` string in the block is not in the table: "Notifications on this phone". It is the prototype's own aria-label (see P4 (d)).

Layout and behaviour differences I found by reading both renderers:
1. **Shared phone clean-up**: the prototype's journey runs clean-up when Ravi signs in. The build runs it on the Notifications page only (**B1**).
2. **HR card, saved message**: the prototype shows W-33 / W-34 inline under the tick (`#hrmsg`, `role="status"`). The build uses a toast.
3. **HR card, switch off**: the prototype shows **no** count line while the switch is off (`if(on||mode!=='hrstate')`). The build always shows the count line, so a switched-off company reads "Not shown: fewer than 5 people...".
4. **HR card, stop-all banner**: the prototype has a warning mark and a highlighted box. The build has plain text.
5. **HR card, title**: the prototype uses `<h2>` with `aria-labelledby` on the section. The build uses a `<div>` (a screen reader loses the heading). The count of 5 or more is bold in the prototype and plain in the build.
6. **Blocked sheet**: in the prototype, W-20 is a `role="status"` error line. In the build it is a plain `<p>`, so a screen reader does not announce it.
7. **Focus**: after turn-on or Not now, the prototype moves focus to the strip or quiet-line button. The build does not.
- The prototype's sign-in page lines ("You have signed out. Notifications for you are removed from this phone.") are review scaffolding, not in the word table. Not built, correctly. Confirm with her.

Items 2 to 7 are P3/P4. Each needs her yes or a fix.

---

## 4. Frappe-first and the subtract pass

The rung is right: new code plus one closed DocType. Nothing cheaper can hold an address per browser. There is no new package (PyJWT, cryptography and requests are already present), no raw SQL and no `ignore_permissions` (proven by reading). The Company switch is a Custom Field, the same as held days. Organisation config is on Company, and the key is in site config. Good.

**What can be deleted with no loss of anything she asked for:**
1. **"Last good send" on Company** (the `LAST_GOOD` field, `LAST_GOOD_LEVEL`, the `add_permission` call, `_note_last_good`, the SM branch in `hr_card`, about 8 JS lines). It costs a permission row on every tenant (m8), one SELECT per company per check, and the only reader is a System Manager. The log line already has `sent=` for every check, and DevOps offered exactly this as the alternative (OPS-67, "show the time in the log line only"). **Recommend: offer her the deletion.** She chose (d) before the permission-row cost was stated.
2. `_counts_text` (a 2-line wrapper used once). Inline it. Trivial.
3. The OPS-69 error stop as built (`:543-546`) buys little (m4). Either fix it as in m4 or delete it. Do not keep it as it is.

Nothing was built beyond what was approved. The DocType's 5 fields are all used. `MAX_BROWSERS`, `key_id`, the breaker and the retry are each tied to a requirement.

**Under-built:** B1 (clean-up on first load), and M2's resume.

---

## 5. Non-functional, from the code

| Dimension | Impact analysis said | What the code does | Verdict |
|---|---|---|---|
| Performance | Neutral for the portal; `long` worker degraded, bounded | Portal: `notices_feed` unchanged (the tester measured 13 statements, ceiling 14; not re-run by me). `notice_reach` gains one Company query. A site with nobody opted in: **zero SQL from our code while the flag is warm**, one query per 10 minutes when it is cold (`:212-218`, short-circuit read). Not literally zero: the scheduler's own bookkeeping runs every 5 minutes on every site (inferred: Frappe's scheduled-job log) | Matches |
| Security | Adds an outbound path, closed table | Allow-list, https-only, no IP, no port, no redirects, 3/5 s timeouts, no body, the key only in config, the session login only. The `count_as` switch has `finally` (`:432-437`). Commits never happen while switched (`:540`, `:592`). The cache keys are site-scoped (`make_key` prefixes `db_name`, inferred from 16.22). The job id is site-scoped (`create_job_id`). **Shared phone: B1** | Matches, except B1 |
| Reliability | Neutral | No per-person catch and no resume (**M2**); state not saved on a halt after a send (m1); OPS-69 weak (m4); a host-list mistake deletes everything (m3) | **Degrades, not neutral** |
| Scalability | Neutral to slightly worse, ceiling about 300 per site | O(people) statements per check (about 26-59 per person, `03`). The budget's "flat count" rule is broken **by design**; DevOps accepted that with a ceiling. Nothing enforces the ceiling, and beyond it the same tail is starved (M2) | Degrades, as stated, plus M2 |
| Maintainability | Improves (one `bell_rows`) | True. `bell_rows` is one function for the page and the push. One new 744-line module, readable. m8 adds a hidden upgrade cost | Matches, plus m8 |
| Data integrity | Neutral | `_save` writes only on change and by user, so all browsers agree. Per-person commit after a push. m1 can cause a repeat. The gap marker is in Redis, so a flush starts again (by design) | Matches, plus m1 |
| Compliance / privacy | Degrades in one named way | No body. Fixed line. Error Log gets the error kind only (`_withhold`). The log line holds counts only. The table is closed. Rows are hard-deleted on the 6 paths. **PRIV-6 quiet hours: m2. PRIV-3: per-kind counts are stored (her decision e); security must re-check that against PRIV-3's "one whole number"** | Matches, plus m2 |

Seven dimensions, before and after, in one line: performance and maintainability are as claimed. Reliability and scalability are **worse than the analysis claimed** (M2, m1). Privacy is as claimed except the quiet-hours edge (m2) and the shared-phone gap (B1).

---

## 5b. Compliance (key obligations; the full SEC/PRIV walk belongs to the security review `06`)

| Obligation | Mechanism in the diff | Test that proves it (per `04`, not re-run by me) | Result |
|---|---|---|---|
| SEC-1 stop-all first | `send()` reads stop-all at the last step; `_halted` per batch | `test_stop_all_sends_nothing`, `test_stop_all_set_in_the_middle_of_a_run_ends_it` | Discharged |
| SEC-4 fixed words | worker constants, no `e.data` | `test_the_worker_shows_one_fixed_line_and_never_reads_the_push` | Discharged |
| SEC-9 closed table | `permissions: []`, no Desk link | `test_ac20_no_role_reads_the_table_through_any_door` | Discharged |
| SEC-11 sign-out removes | `wpSignOut` on both links, 2 s race | DOM test section 12 | Discharged (no real phone) |
| **SEC-12 next person removes** | Notifications page only | DOM test section 9 (through `nfOpen`) | **Partial (B1)** |
| SEC-14 nothing personal in errors | `_withhold`, `run_check` catch-all | qa_r2 four error probes | Discharged |
| SEC-18 office rule fresh | `eligible()` reads `user_type` every chunk | `test_ac153_the_login_type_is_read_at_each_send_not_remembered` | Discharged |
| SEC-19 counted as the person | `set_user` + `finally`, no write while switched | `test_nothing_is_written_while_the_session_is_a_person`, qa_r2 commit watcher | Discharged |
| PRIV-1 off by default, HR of that company | default 0, Company validate guard | `test_only_an_hr_manager_of_that_company_or_a_system_manager_changes_the_switch`, `test_a_direct_save_by_rest_is_refused_too` | Discharged |
| PRIV-4 count hidden under 5 | `_people_count` | `test_the_count_is_hidden_under_five_people_and_counts_people_not_browsers` | Discharged |
| **PRIV-6 quiet hours** | `daytime()`, TTL | `test_ac53_the_two_clocks_at_the_four_edges` | **Partial (m2: the batch edge is not tested)** |
| PRIV-7 delete when not needed | 6 delete paths, hard delete | one test per path | Discharged (counsel Q-C2 still open) |
| PRIV-8 Not now leaves nothing in the browser | server default `QUIET` | DOM + `test_not_now_is_kept_on_the_server_for_that_login_only` | Discharged |

The spec has a compliance sub-analysis (§14), so this axis can be reviewed. Counsel Q-C1 to Q-C4 are still open, and they gate any real company.

---

## 6. Cross-module reach (grep of the bare words, worktree, ignoring docs)

- `bell_rows`: 2 callers (`notices.notices_feed:128`, `web_push._pushable:630`). The page's return is unchanged (`03` says the payload hash is identical; not re-checked by me).
- `notice_reach`: 1 JS caller (`portal.js:12780`). The two new keys are only *read* by `wpNightHint`. The existing JS test mocks (`portal_notices_send_076_test.js`) leave them out, so the hint draws nothing there, which is correct. The Python key-set test is updated.
- "Announcements hooks": **the diff changes no announcement hook.** Only `notice_reach` gains 2 keys and a module import (proven by the `announcements.py` diff).
- Leaver hooks: added to the end of the `Employee.on_update` and `User.on_update` lists (`hooks.py:436`, `:510`). Both catch their own errors, so neither can break a save. The cost is one `exists` on a non-Active Employee save and one delete on a disabled-User save.
- `Company.validate`: one more guard (`hooks.py:603`), which only acts when the switch changes.
- `alvoraa_goals` and `hrms`: no caller of any changed function (grep: 0).

---

## 7. Tests: ten that matter, and can each one fail?

| Test | Would it fail if the feature broke? |
|---|---|
| `test_stop_all_set_in_the_middle_of_a_run_ends_it` | Yes. It counts the calls after stop-all is set with BATCH=1 |
| `test_ac53_the_two_clocks_at_the_four_edges` | Yes, for row time and check-start time. **No** for m2 (the clock is pinned for the whole run) |
| `test_ac130_a_held_day_pushes_once_each_morning_until_it_is_fixed` + `qa_held` (the real `run_company`) | Yes, but only with the renewal 3 minutes before the check. **Nothing tests a late check (M1)** |
| `test_the_session_is_put_back_when_a_part_fails` | Yes (`04`/`03` say the break was seen) |
| `test_the_real_count_is_what_the_persons_own_bell_counts` | **Weak.** One person (Ravi). If his counts are all 0 on the fixture world, it cannot tell the two paths apart. **Not checked.** OPS-56 asked for 5 roles. The `qa_writers` Shift Request and Leave tests (real counts above 0) are the real guard |
| `test_ac152_*` / qa_r2 25 row shapes | Yes. Old rule put back: 2 fail (`04`) |
| `test_defect_one_person_whose_notice_filter_throws_...` | Yes. It is `expectedFailure` today and turns green with the fix (D-14) |
| `test_d13_an_empty_host_list_deletes_nothing_and_stops_the_run` | Yes. **No test for a list typed as a string (m3)** |
| `test_ac34_a_run_killed_after_the_first_chunk...` / `test_d10_*` | Yes for a kill. **No test for a halt after a send to a 2-browser person (m1)** |
| DOM section 9 (somebody else's address) | Yes, but it goes through `nfOpen`, so it **hides B1** |

**Important behaviour with no test:** clean-up on first portal load (B1); a late check losing rows (M1); fair coverage after `out_of_time` (M2); a halt between two browsers (m1); sends after 21:00 inside one batch (m2); a host list typed as a string (m3). The brief's other figures (79 DOM tests, about 100 of 161 ACs with a test, the 18+58 / 37+10 / 32+1 / 5 / 1 Python counts) are **the tester's and not seen by me**. The tester also says the full portal suite and CI parts 2 to 6 were not run.

---

## 8. AC check (the ones I walked against the code; the other ACs were not walked by me)

| AC | Result | Evidence |
|---|---|---|
| AC-1, AC-4 stop-all | Met | `send()` `:138`, `_halted` `:515` |
| AC-7, AC-8 switch off by default, guard | Met | FIELDS default 0; `guard_company_settings` |
| AC-9 off is off at the next check | Met | `switched_on_companies()` read every run (`:525`) |
| AC-16, AC-80 one owner per address | **Partial** | Server: met (`subscribe`, `state`). Page: Notifications only (B1) |
| AC-25, AC-28 worker | Met (code); the phone part is not seen | `field_app_pwa.py` |
| AC-33 every Active record switched on | Met | `eligible()` `:199` |
| AC-40 off-list row deleted | Met; hazard m3 | `_deliver` `:669-677` |
| AC-50 no personal data in errors | Met | `_withhold`, `run_check` |
| AC-53 to AC-55 quiet hours, TTL | Met at the edges; **partial** inside a slow batch (m2) | `daytime`, `ttl_for` |
| AC-56, AC-151 no morning catch-up | Met | gap rule `:533` |
| AC-77, AC-78 sign-out | Met (DOM); the real phone is not seen | `wpSignOut` |
| AC-109 new subscriber pushes nothing old | Met | `_decide` `:602-606`; `subscribe` copies state from the person's other browsers |
| AC-110 one push per person per check | Met | one `_deliver` per person |
| AC-114 late commit | Met **within 10 minutes only** | M1 |
| AC-115 30-minute look-back | Formally met (never older than 30); in spirit **partial** (M1) | `:443` |
| AC-131, AC-155 page filter for portal-only | Met | `_pushable` |
| AC-148 to AC-150 counted as the person | Met | `count_as` |
| AC-152 office rows | Met | `_pushable` `:625` |
| AC-158 07:01 work | Pinned to "starting figure at the first daytime check" | gap rule |

---

## 9. What was done well

- **One function for the page and the push** (`bell_rows`), moved and not copied, with the page's payload hash checked before and after. That closes the "push and bell drift apart" risk for good.
- **The signing check at the last step** (`send()` reads stop-all and the key on every call), so no caller can forget it.
- **`_withhold` and the catch-all in `run_check`**: an error record names only the kind of error, and the tester proved a double fault still leaks nothing.
- **The empty host list is "not set up", not "everything is bad"** (`:672-674`). That is the right instinct; extend it to the string case (m3).
- **"Not now" kept on the server under the person's own login** instead of a browser key. That is simpler and fits the shared-handset reality.
- **Real writers in the tests** (`create_notice`, `run_company`, a real Shift Request and Leave Application). Those tests can fail for the right reason.

---

## 10. Open questions (must know first)

1. **Must know (M1):** how long do the 06:30 and 07:00 `long` jobs take on production, across all tenants? If together they run past about 07:08, the held-day push is lost every morning on 10 minutes. Ranked P2 until someone measures it. Owner: `hrms-devops-engineer`.
2. **Must know (B1):** does she accept "the next person's push clean-up happens only when they open Notifications"? I read decision 4 and SEC-12 as **no**. Ranked P1 until she says otherwise. Owner: the user. Fix owner: `hrms-fullstack-engineer`.
3. Should know: does she want "last good send" kept, now that it means a permission row on Company on every tenant (§4.1)? Owner: the user.
4. Should know: is she happy that a notification left on the lock screen makes later pushes silent (§2 item 7)? Owner: `hrms-product-manager`.

**Smallest set of fixes to reach SHIP WITH FIXES:** B1 (JS start-up clean-up plus 1 DOM test), M1 (one constant plus its test), M2 (per-person catch plus shuffle), and m1 (move `_save` above `break`). The re-review should read only that fix diff.

## Confidence

- **Proven by my own reading:** the line references above; the word comparison; the callers; the tray check (38/38); syntax checks.
- **Inferred:** Frappe behaviour (cache key, job id, `add_permission` copying, `set_user`), all from a 16.22 copy and not this stack; the `bench set-config` string behaviour; the production `long` queue timing (M1).
- **Not checked:** any test run (no container, per the brief); a real phone, push service or iPhone; production scheduler and queue timing; whether Ravi's fixture counts are above 0; the full SEC/PRIV/OPS walk (left to `06` and `07` §5, which run alongside).

**Subtract pass on this review:** I removed three candidate findings I could not trace to a failure: a User-delete link block, an ERPNext Company `on_update` cache wipe, and a race in `subscribe` on one address. I removed a duplicate restatement of D-11 as its own finding (it is inside M1). I cut the AC table to the ACs I actually walked.

---

# Re-review (23 Dec 2026)

**Verdict: SHIP WITH FIXES, to dev only, with every company switch left off.** The P1 (B1) is fixed, and I watched its test fail when I took the fix out. Nothing at P0 or P1 is left. One P2 (M1, the look-back) waits for her decision and must be settled before any real company switches on. One new P3: the "pick up where it stopped" fix does not work when the push service is slow. **This is advice. She decides.**

**What I read, what I ran, and what I could not run (read this first)**
- Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD `dfce3121`. The fix diff is `git diff 19b1b98d..HEAD`: 4 commits (`edba23d0`, `c33dfd86`, `f0061c54`, `dfce3121`), 8 files, +491 / -74. I read all of it, plus the code in `web_push.py` that it now depends on (`run_check`, `_withhold`, `_halted`, `eligible`, `send`, `_save`, `_decide`, the endpoints).
- The branch sits on `origin/dev` `9c4ceb5b` (proven: `git merge-base HEAD origin/dev`). All 24 commits on top are by the same agent login, and there are no merge commits (proven). **No file changed by both slice 197's commits (`99cfc7eb..9c4ceb5b`) and this branch** (proven: `comm` of the two file lists is empty).
- **I ran no Frappe Python test.** The brief said no containers. Every Python test result below is the engineer's (`03`, "Fix round 2"). I did not see those results. I read the tests to judge whether they can fail.
- **What I ran myself:** the slice's DOM test (`node alvoraa_portal/tests/portal_web_push_201_test.js ...`): **85 passed, 0 failed**. A break test in a scratch copy (`/private/tmp/claude-501/s/855406635193/scratchpad/bt`, nothing in the worktree touched): I commented out the `wpStart()` boot call, and the test failed ("portal start asks the server once ... got <0> want <1>", then stopped). Also: `node --check portal.js`, `py_compile` on the four changed Python files, `check_undefined_js.js` ("none"), `check_tag_balance.py` (OK), `check_portal_trays.js --static` (38 / 38 / 0 problems). All passed.
- Frappe behaviour comes from reading a **Frappe 16.22** copy (`/Users/mac/Recruitment-ai-app/tci-agents-wt/frappe`). The bench runs 16.33 / 16.35, so every Frappe claim below is **inferred** for this stack. I did not read ERPNext's `update_user_status`. What I say about it comes from slice 197's own documents (`docs/slices/197-absent-tile-actions/05-review.md:241`, `01c:76`).

## R1. The earlier findings, one by one

| Finding | Now | Evidence |
|---|---|---|
| **B1** shared-phone clean-up only on the Notifications page | **Closed** | Proven by reading: `portal.js:10283` `wpStart`, called from the boot at `:33032`, so it runs on every full load of the portal page (deep link, refresh, home-screen launch, a push tap). It is skipped in the Android app (`myHrApp`) and where there is no service worker, Push API or Notification (`wpSupported`). No subscription means no request (`getSubscription` is local). Permission denied normally means no subscription, so no request. Every step is inside a promise with a `.catch`, so it cannot fail portal start (inferred: the sync parts are `in` checks and `getRegistration()`, which rejects rather than throws). The server deletes the earlier person's row whatever the new person's own eligibility (`state`, `web_push.py:281-286`). DOM test 9b boots without `nfOpen`. It would see 2 `state` calls if `nfOpen` had run, and it sees 1. I ran it and broke it (above). See N5 and N6 for two small notes. |
| **M1** look-back 10 vs 30 minutes | **Waiting for her** | Unchanged (`web_push.py:477`). Still P2. Settle it **before any real company switches on**, not before dev. |
| **M2a** one person's bad data stops the run (D-14) | **Closed** | `web_push.py:643-650`: a catch around `_decide`, then `_withhold` (the error name only, `:545-549`), then the run goes on. `test_m2_one_person...` checks that Sunil is still pushed, and that the stored row has no login, no address and no error text. It could fail, because the old code had no catch. The tester's D-14 test is now a normal pass. Its body is unchanged; only the docstring changed (read). |
| **M2b** a stopped run always restarts at the same login (OPS-25) | **Closed for a run that stops itself. Still open when the job is cut off: see N1** | `:577-593`. The place is kept as a **login**, not a list index, and found with `bisect` in the sorted list. So people added or removed between runs move nothing: a removed login resumes at the next one. Nobody is skipped, and the list wraps round. The key is site-scoped (16.22 `redis_wrapper.py:62` puts `db_name|` in front of every key). It expires after 24 h. A Redis flush means "start at the top", which is the old behaviour. Two runs at once are prevented by `job_id` + `deduplicate` (`:516`), which was already the case. Nobody can be pushed twice because of the resume: a person reached and then stopped on is saved first (m1), so a resumed run finds nothing new for them. The resume test can fail: with the stored place ignored, `order[0]` is Rahul, not Ravi. |
| **m1** save before the stop | **Closed** | `:661-667`: the save comes before the stop, unless nothing reached the person. Both tests can fail, one for each half (read). |
| **m2** quiet hours read at each send | **Closed** | `_ttl_now` (`:793-801`) runs before each send and again before the one retry (`:804-818`). At 0, or outside 07:00-21:00, it halts as "night" and nothing is sent. The test moves the clock inside the first send, and the second browser is not sent to. With the old fixed TTL, it would be. |
| **m3** a host list typed as a plain string | **Closed** | `_hosts()` (`:108-112`): anything other than a non-empty list or tuple means "not set up". `address_ok` then refuses, and `_deliver` stops the run and deletes nothing (`:763-765`). A real list with a misspelt host still deletes (that part waits for her). Small note: the log says `halt=stopped`, the same word as stop-all, so whoever reads it cannot tell a typo from a deliberate stop. P4. |
| **m4** the error stop | **Closed as I asked. One leftover, still P3** | `_watch_errors` (`:596-603`) runs every 20 people (`:641`). It counts only rows whose `method` is in `ERROR_TITLES`. Frappe stores the title in `method` (16.22 `utils/error.py:67`), so the engineer is right and my "title" was wrong. The two inbox titles match `inbox_api.py:1240` and `:1283` word for word (proven by grep). **Leftover:** a run still writes up to about 39 rows before it stops counting (it looks at person 20, then 40). The next run starts from zero again, because nothing is remembered between runs. A site with 40 or more subscribers and a broken part therefore gets about 39 × 168 ≈ 6,500 rows a day. Before, a 50-person site got about 50 rows a run, so it is better at scale and only a little better on a small tenant. Her call: accept it, or set `ERROR_LOOK` lower. |
| **m5** gap rule (D-17) | **Waiting for her** | Unchanged. |
| **m6** wrong toast when turning OFF fails | **Waiting for her words** | Left alone on purpose, correctly: there is no agreed sentence. Cheapest fix once she gives one: show W-15 only when `on === 1`. |
| **m7** HR card vs prototype | **Closed** | Compared with `prototype-v4/index.html:404-416` and `:461-476`: an `<h2>` inside a `<section aria-labelledby>`; the stop-all notice as a warning box with an `aria-hidden` mark; the saved line under the tick in a `role=status aria-live=polite` region, with focus kept on the tick; no count line and no "last send" line while the switch is off; a count of 5 or more in bold; W-20 as a status line; focus moves after Turn on, Not now and Turn off. The CSS variables used (`--amber`, `--amber-lt`, `--r`, `--green`) exist (grep). The DOM checks for all of these ran and passed under me. |
| **m8** Company permission row from "last good send" | **Waiting for her. Settle before dev if she might drop it** | The first migrate on dev writes Custom DocPerm rows on Company on every dev tenant. Removing them later needs its own clean-up. |
| P4: the two extra refusal sentences, W-39 | **Waiting for her** | Before a real company. |
| P4: the `hooks.py` comment "the four handlers above" | **Still open (nit)** | Not touched. |

**Security items in the same diff (owned by `06`; I checked the code only):**
- **Endpoint errors scrub the address: closed.** In 16.22, `get_error_metadata` stores `form_dict` in the row's `metadata`, and its hide-list does not cover `endpoint` (`utils/error.py:83-115`). `_no_trace` removes `endpoint` from `form_dict` before `_withhold` (`web_push.py:250`). The `dfce3121` test change is correct, not a weakening: `frappe.set_user` replaces `form_dict` (16.22 `__init__.py:374`). Without the change, the test's address was wiped before the error, so the scrub test could never fail. Frappe's own refusals still pass through (`:245-246`, tested).
- **Bad ports: closed.** `:120-126`. `:0`, `:99999` and `:abc` all mean no. A stored row like that is deleted at the next send, and the check goes on.
- **People who stopped qualifying: closed.** `_drop_unqualified` (`:672-684`) deletes the rows of people with a disabled or missing login, or no Active Employee record. It **keeps** the rows of people with an Active record in a company whose switch is off, because `eligible` drops them but `_drop_unqualified` only looks at login and Active status. The test covers all five cases (read).
- **"Not now" cleared for a leaver: closed in the code.** The test only proves half of it: see N2.
- **Rows made under an old key are now deleted** (`:633-637`). PRIV-7 asks for this. **For the release plan (DevOps):** a wrong but valid key pair pasted into a site config now hard-deletes every row at the next check, and there is no undo. Before, those rows were only skipped.

## R2. New findings, worst first

**N1 · P3 · The "pick up where it stopped" place is saved only when the run stops itself. On a slow push service the job is cut off first, so the same people at the end of the list still get nothing.** *(Priority rung 5, reliability.)*
- Where: `_halted` (the 240 s check) runs only at the start of each chunk (`web_push.py:584`) and after every `BATCH = 50` sends (`:653-656`). The job's limit is 300 s (`:516`). One send can take up to about 18 s: 3 s connect + 5 s read, a 2 s wait, then the same again.
- Scenario: the push service answers slowly with a 503, then a 201 on the retry, about 12 s per browser. Some sends succeed, so the breaker (`:786`) never trips. 25 sends take about 300 s, so the job is cut off before the 50th send, when the clock would next be checked. (Inferred: rq's timeout raises an exception inside the job. It is caught in `run_check`, which records `halt=error`, and the resume code at `:590-593` never runs.) The next run starts from the old place, or from the top, and is cut off at about the same person. **That is the exact scenario my M2 described, and it is not covered.**
- Smallest fix, one line, no I/O: check only the clock before each push in `_chunk`. For example: `if time.monotonic() - started > RUN_SECONDS: total["halt"] = "out_of_time"; return`. Keep stop-all at every 50 sends as it is now. Add a test with a slow fake `_post` and a patched `time.monotonic`.
- Not a blocker for dev, where no real company is on. Fix it before a real company.

**N2 · P4 · The test for "Not now cleared for a leaver" cannot fail on the leaver line itself.**
- `test_sec_m6_...` saves Rahul as Left. Per slice 197's reading of ERPNext, the same Employee save runs `update_user_status`, which switches the login off and saves the User. That fires `drop_for_disabled_user`, and it clears "Not now" first (`:840`). So the test passes with the new leaver line (`:852`) removed. (Inferred from 197's documents; I did not read ERPNext.) The engineer's "break-test seen: yes" does not say which line was broken.
- Smallest fix: in the leaver half, patch `update_user_status` to do nothing, so only `drop_for_leaver` can clear it. Or drop the line, if the User-save route is judged enough. Read the subtract note below first.

**N3 · P4 · The leaver hooks now clear a person's whole user cache on every save of any non-Active Employee or disabled User, not only when the status changes.**
- `drop_for_leaver` runs whenever `status != "Active"` (`:848-852`), and `drop_for_disabled_user` whenever `enabled` is 0 (`:838-840`). `clear_user_default` always runs a DELETE and then `frappe.clear_cache(user=...)` (16.22 `defaults.py:121-122`, `:231-233`, `:270-273`). That also clears the site's web routing caches (`cache_manager.py:316`, `router.py:313-323`).
- Scenario: a script or a bulk edit saves 500 Left records → 500 DELETEs and 500 cache clears, for people who left long ago. It costs little, it is not measured, and it does no harm to data.
- Smallest fix: clear only when there is something to clear: `if frappe.defaults.get_user_default(QUIET, user): ...clear_user_default(...)`.

**N4 · P4 · More than one `state` request per session.** A browser that holds a subscription now sends one `state` per full page load. A load that lands on Notifications (a push tap) sends two: one from `wpStart` and one from `wpOpen`. SEC-12 says "once per signed-in session". But once per session would need a marker in browser storage, and PRIV-8 / AC-81 forbid that. So I count this as an **acceptable simplification**. Write it down. The cost is small: a few statements per call, inside the 120-an-hour limit on `state`.

**N5 · Nit · `wpStart()` is called before the boot's `addEventListener("hashchange", ...)`** (`portal.js:33032-33035`). I found no path where it throws straight away. But if a later edit makes it throw, Back and Forward would stop working. Move it to the last line of the boot.

**Slice 197 interaction (check 6): no harm found.** The order on a Mark left press (inferred from 197's documents and our hooks): the Employee save → `update_user_status` saves the User → `drop_for_disabled_user` deletes the rows and clears "Not now" → the sign-out commits partway through the save → the Employee `on_update` hooks run → `drop_for_leaver` finds no rows and clears again → the whole-site cache clear runs after the commit. If a later step fails after that mid-save commit, the push rows are already gone. That is the safe direction: the person has to turn it on again, and nothing leaks. 197's speed test (`test_mark_left_speed_197.py:160`) compares two saves that both run our hooks, so a ratio cannot move. The added cost per press is two per-user cache clears and two small DELETEs. Not measured; inferred to be tiny next to the 2.7 s that 197's own profile puts in `update_user_status` (their figure, not mine).

## R3. The edited tests (check 7)

| Edit | Weakened? | Why |
|---|---|---|
| `die_on_second` and the `_deliver` calls lose `ttl`; `_deliver` calls now patch the clock to 10:00 | No | The signature changed. Without the clock patch, a test run at night would send nothing, for a reason that has nothing to do with the test. |
| The mistyped-list test now uses a misspelt **list** | No | The string case moved to its own new test, which proves the opposite (nothing deleted). The list case still describes the open D-15 hazard. |
| D-14: `expectedFailure` removed | No | The same body is now a normal pass. Correct once the defect is fixed. |
| OPS-69 "per chunk" test replaced with "every few people" (expects 3 rows) | **A little**: the old second assertion ("the next run writes the same again: no memory between runs") was deleted | That behaviour is still true (see the m4 leftover). The new test can fail: a look once per chunk gives 8 rows. Put the "next run" assertion back as a description, so the leftover cannot be forgotten. |
| Round-1 error-stop test: `CHUNK=1` changed to `ERROR_LOOK=1` | No | I traced it by hand: it gives 2 rows, then stops; without the stop it would be 3. |
| **Statement-ceiling test warms the cache first, then reads 9 (was 21 cold)** | **Honest for the reason given, with one open question** | The cold cost comes from the tester's `clean()`, which calls `clear_user_default` for every test person, and that runs `frappe.clear_cache(user=...)`. A signed-in person's real request finds that cache warm, except straight after their own Not now or Turn off, or a deploy. So measuring warm is the normal case, not a hidden cost on a cold page. **Open question (should know):** the warm-up runs in the same process, and `frappe.set_user` does not reset `frappe.local.request_cache` (16.22 `__init__.py:367-380`). A real new request starts without it. The reading fell from 13 (an earlier warm run) to 9, which suggests the warm-up warmed more than the User record. To settle it: clear `frappe.local.request_cache` before the measured call and report the number. If it stays at 14 or under, close it. |

## R4. What is still open by design: before dev, or before a real company?

| Item | Settle before |
|---|---|
| LOOK_BACK 10 vs 30 (M1, P2) | **A real company switching on** |
| Gap rule (D-17, m5) | A real company |
| Work counts on the row vs Redis (security R10, PRIV-3) | A real company |
| "Last good send" and its Company `add_permission` row (m8) | **Dev**, if she might drop it (the first dev migrate writes the rows on every dev tenant). Otherwise before main |
| The two extra refusal sentences | A real company |
| W-39 | A real company |
| Delete on a misspelt host in a real list (D-15, second half) | A real company (Alvora sets the list at switch-on; the string case is now safe) |
| Also, from `01c`: counsel Q-C1, Q-C2, Q-C4 | A real company (already marked there as switch-on blockers) |

## R5. Subtract pass

- On the diff: nothing new to delete. `_drop_unqualified`, `_hosts`, `_ttl_now`, `_no_trace` and the resume key are each tied to a finding or a PRIV/SEC line. The clean-up half of `wpOpen` now repeats most of `wpStart`, but it covers a `wpStart` call that failed, and it is one line, so I leave it. The earlier deletion offer ("last good send", §4 above) still stands.
- On my own text: I removed a point about decorator order (`_no_trace` sits inside the rate limiter, so a Redis failure inside the limiter would bypass the scrub). It needs Redis to fail halfway through a request whose session Redis has just served, and I could not state a realistic case.

## Confidence

- **Proven:** B1's fix and its test (I read it, ran it, and broke it). The code paths cited for every closed item. The Frappe 16.22 facts cited (metadata stores `form_dict`; `set_user` replaces `form_dict` and does not reset `request_cache`; `clear_user_default` clears the user cache and the routing caches; cache keys carry the site name). No file overlaps slice 197.
- **Inferred:** that these Frappe facts hold on 16.33 / 16.35. That `getRegistration()` rejects and does not throw. rq's timeout behaviour (N1). ERPNext `update_user_status` switching the login off (from 197's documents).
- **Not checked:** every Python test result (they are the engineer's, from a stack I did not touch). How slow the push service really is (N1's likelihood). N3's cost. Whether any `request_cache` function is on the `notices_feed` path.

# Final check (23 Dec 2026)

**Verdict: SHIP WITH FIXES, to dev only.** The fix commit does what it says. Nothing in it is a P0, P1 or P2. Four small things are left. The biggest one: the error row that is now kept for a failed phone call names the person's login. A one-line change avoids that.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD `7d775cd3`. `origin/dev` is `9c4ceb5b` and is an ancestor of HEAD (proven, `git merge-base`). I read `git diff c6d1210c..HEAD` (9 files) and all of `web_push.py` lines 136-830. For Frappe I read a v16.22.0 copy at `/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe`. Our pin is v16.35.0 (`deploy/Dockerfile:74`), so every Frappe fact below is **inferred** for our version.

**What I ran.**
- DOM test `portal_web_push_201_test.js`: **85 passed, 0 failed** (proven).
- N5 break test, on a scratch copy: I put the old order back and took out the `try`. **2 checks failed**, both N5 checks (proven). So that test can fail.
- All seven `test_web_push_201*.py` files parse (proven).
- A small model of `_run` and `_chunk` for the three-run table (below).
- **Not run:** every Python bench test. I have no container access in this check. The engineer's pass counts are **unverified** by me.

## Findings, worst first

**F1 · P3 · The kept "endpoint failed" row names the person.** *(Rung 2, privacy.)*
- `web_push.py:251` now calls `log_error(..., defer_insert=True)`.
- In Frappe 16.22, `get_error_metadata` (`frappe/utils/error.py:105-111`) stores three things for a web request: `form_dict`, `metadata["user"] = session.user`, and the request path and referrer. `deferred_insert` (`frappe/model/document.py:1928-1940`) also sets `owner` and `modified_by` to the session user.
- **Scenario:** Ravi's `subscribe` call hits a database error. The row goes into Redis. Redis keeps it until `save_to_db` runs (every 15 minutes, `frappe/hooks.py:216`). Then it is written to the Error Log, and it holds `ravi@...` twice. Before this commit the row was rolled back, so no login was ever kept.
- The push address is gone (popped at `:250`). The test checks for the address and for `"endpoint"` (`test_web_push_201.py` near line 1395). It does not check for the login.
- The threat table in `01c` (line 171) names "login in Error Log" as a risk. AC-50 says "nor the login", but only for the job.
- **Smallest fix:** in `_no_trace`, write the file log line instead of an Error Log row: `_log().warning("web_push: an endpoint failed: %s", type(e).__name__)`. A file log line is not rolled back, and it names nobody.
- **Or:** accept the row in writing as residual risk under SEC-14, and add the login to the test's not-in list.
- Owner: `hrms-security-privacy-engineer`, because 06 raised n1.

**F2 · P3 · `SKIP_STOP = 3` brings back a smaller version of "the same people miss out" once 4 or more people fail in one run.** *(Rung 5, reliability.)* The table is below. Proven by reading `:640-653` and `:557-571`, and by the model.
- **With 3 or fewer bad people:** nothing changes. Everyone else is reached on every run.
- **With 4 bad people in a row:** 1 run in 4 reaches nobody.
- **With k bad people spread over N:** each run reaches about 3N/k people, and the resume place moves forward each time. Example: 30 bad people in 600 means each run reaches about 60, so a person is reached about once every 10 runs. **Inferred:** with the 10-minute look-back, most "new notice" pushes would then be lost. The notices stay in the bell.
- This is a step back from round 2 for faults inside `_decide`. Round 2 skipped those with no limit. A `_decide` fault sends nothing, so it can never cause a repeat push. A cap there only limits Error Log rows.
- **Smallest fix:** count a skip toward `SKIP_STOP` only when a push already left for that person, because only that case can repeat a push. Or keep it as it is and write it down as an intentional trade-off (fewer Error Log rows during a fault that hits everyone).
- **Is 3 sensible?** Yes, as a stop for a fault that hits everyone. It is too low if it also counts bad data that sends nothing.
- This is the user's call. Not blocking dev.

**F3 · P4 · After a stop is set, a failed save still lets the next person be pushed. It also overwrites the reason for the stop.** *(Rung 5.)*
- **Scenario:** Ravi has two browsers. The first send is accepted. The second gets a 429, so `_deliver` sets `halt="rate_limited"` and returns True (`:768-770`). Then `_save` raises.
- The `except` (`:645-653`) runs `continue`, so the loop goes on to Sunil. `_deliver` never checks `halt` before it sends, so Sunil gets one push after the push service said "slow down". The same happens after stop-all and after the failure breaker.
- If this was the 4th skip, `halt="error"` replaces `rate_limited`, so the log line names the wrong reason.
- The harm is one push at most, and only when a save fails at that exact moment.
- **Smallest fix:** at the top of the `except`, after the withheld row and the counter, add `if total["halt"]: break`, and set `halt="error"` only when it is empty.

**F4 · P4 · The engineer's note "bounded by SKIP_STOP per run" is true only within one run.**
- `03-implementation-notes.md`, the "Known cost of #1" line.
- **Scenario:** the send to a person works, then their save fails.
  - A news-based push repeats only while the notice is under 10 minutes old. That is about 2 or 3 runs (proven, `LOOK_BACK_MINUTES` at `:458` and the filter at `:597`).
  - A push caused by work counts repeats on **every run** while the count stays above the stored one and the save keeps failing. That is up to about 168 times in one day (07:00 to 21:00, every 5 minutes).
- I found no plausible cause for one person's save to fail over and over. `_save` is one UPDATE on a Datetime field and a Small Text field (`:731-737`, and the DocType JSON). So the real case is a passing lock problem, and that gives one repeat. **Inferred.**
- **Fix:** correct the sentence in 03. No code change needed.

**F5 · P4 · The spec still promises what was dropped.**
- `02-functional-spec-v2.md:538` (AC-89) still says a System Manager sees W-37 and W-38.
- The trace rows for PRIV-5, OPS-47 and OPS-61 (lines 1051, 1106, 1120) still say "waiting d". `01b-ux-design.md:277-279` still lists W-37 to W-39 as copy.
- **Fix:** mark AC-89 "dropped 23 Dec, see 00-decisions", and close the "waiting d" rows the same way.

**F6 · P4 · No rollback in the per-person `except`.** In my reading this is safe.
- A lock-wait timeout undoes only that one statement.
- A deadlock undoes the whole open transaction (MariaDB behaviour, **inferred**). That loses the state saves since the last commit for people who were not pushed. On an ordinary run, the next run simply works them out again.
- On a "start again after a gap" run, the reset work figures would be lost. The next run could then push about work from the gap (AC-56).
- This is rare. I would not add code for it. Write it down.

## The seven checks you asked for

1. **"Last good send" is gone from the code. Proven.**
   - `git grep -i "last_good|last good|lastgood|reached a phone|org-push-last|_is_system_manager"` at HEAD, outside `docs/`, finds nothing. `add_permission` is left only in other modules. `en.csv` has one 201 row (the table name).
   - The pinned DOM list (`scripts/run_dom_tests.js:274`) still names the same file.
   - The HR card template lost only the one `<div>` (`org-settings.html:277` before the change). Every other element matches prototype-v4. The prototype's W-37/W-38 lines (`prototype-v4/index.html:278,282`) are the ones she dropped.
   - Both hook lists still call `web_push.after_migrate` (`hooks.py:1101` and `:1238`). It now only creates the section and the switch.
   - The field was never on any remote: `git branch -r --contains 73af8f984` (the first commit with `LAST_GOOD`) is empty. So no tenant needs a clean-up patch.
   - **Inferred:** only local benches that migrated this branch keep the old column and the copied Company permission rows. The engineer lists them.
2. **Commit inside the catch: safe here. Proven by reading, apart from F6.**
   - The only `set_user` is in `count_as` (`:444-449`). It is put back in a `finally` before `_decide` returns.
   - The commit at `:642` runs after that, so nothing is committed while switched to another person.
   - `inbox_api.py` has no `commit` and no `set_user`. Its callees were **not checked**.
   - A failed commit leaves the transaction open, and the next commit writes it, including that person's save. So a failed commit does not cause a repeat. **Inferred.**
3. **SKIP_STOP:** see the table below and F2.
4. **The four changed tester tests: none lost its point. Proven by reading.**
   - Each one still forces the error and still checks that no address, login, key or notice text is stored (`_qa.py:622-648`, `_qa_r2.py:224-261`).
   - The new `skipped` checks pin more than `halt=error` did.
   - The outer `run_check` catch is still covered (`_qa_r3.py:234`).
   - The r3 test that went from FINDING to fix now proves Sunil is reached, and checks the withheld row for the login and the address.
   - Gap: no test runs a second check after a failed save, so the repeat in F4 is untested. It is written down instead.
5. **The small fixes:**
   - **N1, proven.** The clock is read before every push (`:627-629`). `return` keeps `next` at this person, so the next run starts there. The test patches `monotonic` and checks the resume place. A run of 200 people with no push still has no clock check between them. That was already so before this commit.
   - **N5, proven.** The code is right, and I broke the test and watched it fail.
   - **N3, proven.** `_forget_not_now` reads `DefaultValue` first (`:807-811`). Both hooks use it. The test patches `clear_user_default` both ways.
   - **n1:** what sits in Redis under `insert_queue_for_Error Log`, for up to 15 minutes, is the full Error Log record. That is the kind-only message, the title, the trace id, and metadata with the request path, referrer, the rest of `form_dict` (for `state`, the "Not now" choice) and **the login**, plus `owner` and `modified_by`. No push address. If Redis restarts before the flush, the row is lost, and Frappe's own docstring says so. **Inferred** from 16.22. See F1.
6. **D-21: the engineer is right.**
   - `frappe/utils/background_jobs.py:119-125` (16.22): `deduplicate` refuses a new job while the old one is QUEUED or STARTED.
   - A job past its timeout: rq raises its timeout error inside the job. Our `except Exception` (per person at `:645`, or the outer one at `:507`) catches it. The status stays STARTED, so no second job is queued. The run ends at the next push (out of time) or at the next chunk boundary. **Inferred:** rq has no source on this machine, so I could not check it.
   - If the worker is killed outright, rq later marks the job failed and the next run is queued. A run can pause, but two runs do not overlap.
7. **Repeat push after a failed save:** see F4. At most once per run. Across runs, the 10-minute look-back bounds it for new notices, but nothing bounds it for work counts.

## Point 3: three runs in a row

The model copies the resume rule at `:557-571` and the skip rule at `:645-653`. It assumes the bad people fail inside `_decide`, so nothing is sent to them. Good people are reached unless the run stops first.

| Case | Run 1 | Run 2 | Run 3 | Pattern |
|---|---|---|---|---|
| (a) 3 bad, then 100 good | 3 skipped, no stop, **100 reached**, resume place cleared | same | same | Everyone reached every run. 3 Error Log rows per run (about 500 a day) |
| (b) 4 bad, then 100 good | stops at bad #4, **0 reached**, resume = bad #4 | starts at bad #4, **100 reached**, stops at bad #3 after wrapping | starts at bad #3, **100 reached**, stops at bad #2 | Run 4 reaches 100 (resume = bad #1). Run 5 reaches **0**. So 1 run in 4 reaches nobody (F2) |
| (c) a fault that hits everyone | 4 skipped, stops, resume = person #4 | 4 skipped, resume = #7 | 4 skipped, resume = #10 | The place moves on by 3 each run. 4 Error Log rows per run. If the fault comes after the send, about 4 repeat pushes per run, spread over different people |

## Subtract pass

I removed nothing from this section. Nothing in the commit should be deleted. `SKIP_STOP` is the only thing added that nobody asked for. It is justified as a cap on repeat pushes during a fault that hits everyone; F2 is about what it covers, not whether it should exist.

## Confidence

- **Proven:** the removal (grep, hook lists, remote check). The code paths in F2 to F4 and F6. The DOM result and the N5 break test. The three-run model of the code as written.
- **Inferred:** the Frappe 16.22 facts (`metadata["user"]`, `deferred_insert`, the dedupe rule) hold on v16.35. rq's timeout behaviour. MariaDB deadlock behaviour.
- **Not checked:** every Python bench result. Whether `inbox_api`'s callees commit.

# Round 4 check (23 Dec 2026)

**Verdict: SHIP WITH FIXES, to dev only.** The seven decisions are built as she asked, and I found nothing that blocks dev. Two small things are left before a real company: what happens after a key change, and the employee's own Turn off.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/201-chrome-push`, branch `slice/201-chrome-push`, HEAD `712796ce`, on `origin/dev` `cacd4413`. I read `git diff HEAD~2..HEAD` (9 files) and all of `web_push.py` (834 lines), plus the push code in `portal.js` (`10306-10460`, `10522-10536`, `gpFetch` and `gpErr`). For Frappe I read a v16.22.0 copy at `/Users/mac/Recruitment-ai-app/recruitment-AI-automation/frappe`. Our pin is v16.35.0 (`deploy/Dockerfile:74`), so every Frappe fact below is **inferred** for our version. The slice docs are read from the main checkout (see R4-7).

**What I ran (all read-only).**
- The slice's own diff before and after today's rebase (`9c4ceb5b..227f0e8e` against `cacd4413..HEAD`, minus hunk headers and `run_dom_tests.js`): **identical** (proven). The rebase changed nothing of this slice.
- DOM list against the files on disk: **81 files, 81 listed, the same names** (proven). `EXPECTED_BROWSER_TESTS = 81` is right.
- `node --check portal.js`, a Python parse of `web_push.py`, a JSON parse of the DocType file: all OK (proven).
- **Not run:** any Python bench test (no container in this check), and the DOM tests (two DOM runs were already going, `pgrep` showed pids 18677 and 22082). So the engineer's pass counts are **unverified** by me. The engineer's "79 run" for the full DOM runner was before the rebase; nobody has shown a run of HEAD with 81.

## Findings, worst first

**R4-1 · P3 · After a key change, a person's phone looks "On" and gets nothing. The engineer's one-line fix would not help.** *(Rung 3, correctness.)*
- **Scenario:** ops changes the push key. Ravi's row still has the old key id. The check skips it and counts it (`web_push.py:599-602`). Ravi opens Notifications. `state` finds a row he owns and says `mine` (`:281`), so the strip says "On for this phone" (`portal.js` in `wpOpen`). Nothing ever arrives.
- **Why the suggested fix misses:** the strip draws "On" from `state`. Ravi never reaches `subscribe` while it says On. And a browser that already holds a subscription under the old key cannot subscribe again with the new key and the same address: the browser refuses (Push API rule, **inferred**, not run). So "same address, old key id" in `subscribe` (`:305`) almost never happens.
- **Risk of fixing it in `state` instead** (say `mine` only when the key id matches): if someone pastes another environment's valid key pair by mistake, every portal load (`wpStart`) would quietly drop that browser's subscription. When the key is put right, everyone must turn it on again. That undoes decision 6.
- **Smallest fix, no code:** one line in the key-change runbook. "After a deliberate key change, delete the rows whose key id is not the new one." Then `state` says "not yours", the browser lets go, and the strip asks again. The `skipped_key` count in the check's log line shows how many rows are waiting. **Before any key change, and before a real company.**

**R4-2 · P3 · The employee's own Turn off can say "off" while the phone still gets notifications.** *(Rung 2, the person's choice.)*
- `portal.js:10437-10443`: both failures are swallowed, then "Notifications are off for this phone." is shown.
- **Scenario:** Ravi is offline and taps Turn off. The server call fails at once (offline). The browser's own unsubscribe can also fail when offline. The row stays and the browser is still subscribed. Back online, he still gets "You have something new". The strip shows "On" again only the next time he opens Notifications. The push carries no content, so this is a broken promise, not a leak.
- **Is "Could not turn off. Nothing changed." right here?** Only when BOTH steps failed. If either one worked, it really is off: no row means nothing is sent, and a dropped browser subscription means the address is dead.
- **Smallest fix:** remember whether each step failed. If both failed, keep the "On" strip and show "Could not turn off. Nothing changed." Otherwise draw "off" as today.
- **Needs her yes:** it is a new failure line on the employee screen (prototype parity). **Before a real company.**

**R4-3 · P4 · "Nothing changed" on the HR card can be untrue after a timeout.**
- `hr_save` is not on the write list (`portal.js` `WRITE_CALL`), so it gets the 15-second client timeout. If the server is slow, HR sees "Could not turn on. Nothing changed." while the save still finishes.
- Opening the card again shows the truth. Other screens use the same pattern (`portal.js:3504`). So this is the house habit, not a new fault. Write it down; no change needed now.

**R4-4 · P4 · The F2 rule has a cost to write down: an error that hits everybody before any send no longer stops the run.**
- **Proven** by reading `:633-646`: only a failure after a send counts toward `SKIP_STOP`.
- **Scenario:** a bug in the bell filter (`_pushable`, `notices.bell_rows`) breaks for every portal-only login. A notice goes to 600 people. Each check writes one Error Log row per person. Their `last_pushed` does not move, so the next checks retry them while the notice is inside the 30 minutes. That is up to about 6 checks, so about 3,600 rows. **Inferred.** Nobody gets a repeat push, and the notices stay in the bell.
- This is what she chose in decision 3. Add one line to `03` or the release notes. No code.

**R4-5 · P4 · A failed save after a send can now repeat a notice push up to about 6 times, not 2 or 3.**
- The 30-minute look-back (`:453`) is the bound. The work-count half got better: `_remember` runs before the database write in `_save` (`:735-737`), so a failed write no longer repeats a work push. Only a fault inside `_deliver` after a send still does. **Inferred** by reading. Engineer's note in `03` already says this. No change.

**R4-6 · P4 · A per-person cache clear also loses that person's work figures.**
- In 16.22, `clear_user_cache(user)` deletes every `user:<login>…` key (`frappe/cache_manager.py:90`, **inferred** for v16.35). The figures sit under such a key. So a save of the person's User record, or a role change, means the next check takes fresh figures and misses one rise.
- Same class as "the cache was flushed", which is already decided. Accept.

**R4-7 · P3 · The slice's documents are not in git.**
- `git status` in `/Users/mac/hr-app` (branch `dev`) shows `?? docs/slices/201-portal-chrome-push/`. Proven. They are not on the slice branch either: the worktree has no `docs/slices/201-*`.
- Other slices bring their docs to `dev` (slice 203's came in today).
- **Fix:** before the dev push, copy the folder to the slice branch and commit it there by path.

**R4-8 · P4 · The DOM count will clash with another slice.**
- A DOM run going on now in `.claude/worktrees/205-leaver-hr-access` changes the same line from 80 to 81 (seen in the process list, not in git). Whichever slice lands on `dev` second must make it 82 and keep both files in the list.

## The nine checks

1. **Work figures in the cache only. Proven, with one inferred piece.**
   - **Time zone:** `now_datetime()` gives site time (16.22 `frappe/utils/data.py:371-373`, **inferred** for v16.35). The life is "seconds until 21:00", worked out from two site-time values. That is a length of time, so the server's own clock zone does not matter. Proven by reading `:724-729`.
   - **Site-scoped key:** the key is `<db_name>|user:<login>:alvoraa_web_push_counts` (16.22 `redis_wrapper.py:52-62`, **inferred** for v16.35).
   - **Check at 20:59:58 that writes after 21:00:** `now` is fixed when the chunk starts (`_chunk`). So the life is 1 to 60 seconds, and the figure expires minutes after 21:00. Even if it lived on, `_baseline` takes a figure only when it was kept on the same date and not later than now (`:714-721`). Two separate guards. Proven.
   - **Quiet hours across midnight:** both guards use site time, so this is covered. Proven.
   - **First check of the day:** nothing is kept, so figures are taken and nothing is pushed for work. Proven.
   - **Opting in mid-day:** a person with no `last_pushed` goes down the "new subscriber" path. It takes figures and pushes nothing, whatever the cache holds. Proven (`:670-674`).
   - **Two browsers:** one key per login, one decision per person per check. Proven.
   - **Database:** no code writes figures any more. `git grep work_counts` finds only the two tests that check it is gone. The DocType JSON has no field. Proven. The DocType was never on `origin/dev` (`git show` fails), so no deployed site has the old column. The engineer dropped it by hand on the two local sites; **not checked** by me.
2. **Night work cannot reach a 07:00 push. Proven.** A check during quiet hours stops at `_halted` in `_run` (`:540`). That is before it reads anybody or touches the cache. Nothing can write a figure at 22:00.
3. **Look-back 30 minutes. Proven.** A row made 06:31-06:59 is inside the window but fails `daytime(r.creation)` (`:675`). One row is not pushed twice: only rows newer than `last_pushed` count (`:675`). The one way to repeat is a failure after the send (R4-5).
4. **Host or key mismatch: skipped, counted, never deleted. Proven** (`:599-602`, `:753-761`). The "looks On" side effect is R4-1. My severity is P3. The engineer's fix is the wrong place; use the runbook line.
5. **F1-F3:** see the table below and the three runs.
6. **Failure sentences and `en.csv`. Proven.**
   - Before: `e.message` was always filled (by `gpErr` or `gpCallErr`), so the connection words always won. The engineer is right.
   - Now: the server's own words for a refusal, otherwise the sentence for the direction (`portal.js:10534`). The same `e.server && e.message` pattern is used elsewhere (`:3489`, `:7302`).
   - `en.csv`: all 60 rows are DocType names starting "Alvoraa". The one row this slice needs, `Alvoraa Push Subscription`, is at line 44. The DocType is in `subscription.py:639`. Both registrations are there. No sentence row is missing. Hindi is a separate decision.
7. **Employee Turn off:** R4-2, P3.
8. **Rebase. Proven.** ALV-770 changed `extra_when` in `held_day.py` and `_clock` in `register_notice.py`. Neither one makes a bell row, and this slice uses neither. `_may_change_settings` did not change. `notices.py` did not change. ALV-770's `punch_fix.py` change makes no new notification. `run_dom_tests.js` keeps both slices' files (`:172-173`, `:277`), and 81 matches the disk.
9. **What can be deleted:** see the subtract pass.

## F1 to F6

| | What it was | Now | Evidence |
|---|---|---|---|
| F1 | Endpoint failure row kept the login | **Closed** | `:247-251`: one file-log line, error name only, no Error Log row. Test `TestEndpointFailureLog` read, not run |
| F2 | A skip with no send counted toward the stop | **Closed** | `:640-646`; cost is R4-4 |
| F3 | After a stop, the next person could still be pushed; the reason was overwritten | **Closed** | `:638-639` breaks and keeps the reason |
| F4 | "Bounded by SKIP_STOP" sentence in 03 | **Closed** | `03` line 183, corrected |
| F5 | Spec still promises W-37/W-38 (AC-89 and the "waiting d" rows) | **Open** | `02-functional-spec-v2.md:538`, `:921`, `:1010`, `:1051`, `:1077`, `:1106`, `:1120`; `01b:277-279`. Docs only |
| F6 | No rollback in the per-person catch | **Closed** (written down) | `03`, "F6 edge" |

## Three runs in a row (code as it is now)

"Bad before send" means the error happens in the decide step, so nothing is sent. "Bad after send" means a push left, then something failed.

| Case | Run 1 | Run 2 | Run 3 | Pattern |
|---|---|---|---|---|
| (a) 3 bad before send, then 100 good | 3 skipped, **100 reached**, no stop | same | same | Everyone reached every run. 3 Error Log rows per run |
| (b) 4 bad before send, then 100 good | 4 skipped, **100 reached**, no stop | same | same | Everyone reached every run (was: 1 run in 4 reached nobody) |
| (b') 4 bad AFTER send, then 100 good | stops at bad #4, **0 reached**, restart place = bad #4 | **100 reached**, stops at bad #3 | **100 reached**, stops at bad #2 | Run 5 reaches 0 again. So 1 run in 4 still reaches nobody, and the 4 bad people are pushed again every run. This is the case the stop exists for |
| (c) error after the send for everyone | 4 pushed, stops, restart place = #4 | #4 to #7, restart = #7 | #7 to #10 | 4 pushes and 4 Error Log rows per run. Each stop person is pushed twice (end of one run, start of the next) |

## Before the dev push

1. Run every Python group and the full DOM runner on HEAD `712796ce` (81 files). Nobody has shown either on the rebased code. I could not run them.
2. Commit the slice docs on the slice branch (R4-7).
3. F5: mark AC-89 and the "waiting d" rows as dropped on 23 Dec.
4. Sort out the DOM count with slice 205, whichever lands second (R4-8).
5. Her word to push. This review is not that.

## Before a real company switches it on

1. R4-1: the key-change runbook line.
2. R4-2: her yes on the Turn off failure line, then the small change.
3. Write down R4-3, R4-4 and R4-6 as accepted.
4. Already open from earlier rounds: the real host list from real dev subscriptions, the key set on the site, and whether production Redis writes to disk (**not checked**).

## Subtract pass

- In the diff: nothing to delete. The round removed more than it added (a column, the gap rule, two helpers, an import, an argument).
- One nit: the 24-hour cap in `_remember` (`:728`) can never apply, because a check runs only from 07:00, so the life is at most 14 hours. She named "max 24 h", so keep it.
- In this section I took out a finding about the cache's in-job copy. Each person is read once per run, so it cannot matter.

## Confidence

- **Proven:** the code paths above, by reading. The rebase did not change this slice's diff. The DOM list and count. The syntax and JSON checks. `en.csv` and `subscription.py`. The docs are untracked.
- **Inferred:** the Frappe 16.22 facts hold on v16.35 (site time, the key prefix, the per-user cache clear). The Push API refuses a second subscribe with another key. The Error Log numbers in R4-4.
- **Not checked:** every Python and DOM test result on HEAD. Production Redis persistence. The hand-dropped column on the local sites.
