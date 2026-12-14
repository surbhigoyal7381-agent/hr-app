# Slice 176 Goal check-ins: senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The server side is sound. The security rules, the audit row for HR reads, the migrate and the removal of the old endpoints all hold up. **But two CSS faults make the main phone screens look broken.** The manager's waiting list and every history list are squeezed into side-by-side columns, and the employee cannot see which outlook button they pressed. Each fix is one or two CSS lines. Fix both and check them in a browser at 390 px before the slice goes to `dev`.

`SHIP WITH FIXES` is advice. It is not permission to push or deploy. The user decides.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, head `065d91c17`. I diffed it against `origin/dev` `bba61277f`. `git fetch origin dev` on 14 Dec showed `origin/dev` still at `bba61277f`, so nothing came in from anyone else. Every one of the 8 commits is the engineer's or the tester's. I read the slice docs in the main checkout's `docs/slices/176-goal-check-ins/`. I started no containers and did not touch `a176-*`, `alv659-*` or `gci-*`.

**What I ran myself:**
- The DOM test file `alvoraa_portal/tests/portal_goal_checkins_176_test.js` on HEAD: **87 passed, 0 failed.** This matches the engineer's round-2 figure.
- Pinned `ruff 0.6.9` (the CI version) with `hrms/pyproject.toml`, installed into my scratchpad (results in the ruff section below).
- A field-by-field comparison of `goal_check_in.json`, old against new.
- Greps for every caller of the removed endpoints.

**What I did not run:** any Python test, and the migrate. Python figures in this review come from `03` and `04` and are **not checked by me**. Running them needs my own bench stack.

---

## 1. Findings, worst first

### Majors (P2: fix before the dev push, or the user accepts the risk in writing)

**M1. A clash of CSS class names squeezes the history and the waiting list into columns. Proven.**
- *State.* `panels.css:337` already has `.ci-item{display:flex;align-items:center;gap:14px;padding:10px 0}`. It belongs to an old check-in timeline. No current markup uses it: I grepped `portal.js`, the templates and `www`, and the only `ci-item` users are this slice's new lines. The slice reuses the class name `ci-item` for each note in `ciNoteHtml` (history) and in `ciOpenWaiting` (waiting list). The slice's own rule at the end of the file sets only a border and padding. It never resets `display`.
- *What happens.* Every note lays out as one flex row: goal | note | reply in narrow columns. In the waiting list the Reply box joins the same row once opened. Two of the tester's screenshots show it, taken before rounds 1 and 2. Rounds 1 and 2 did not touch this CSS.
  - `j2-04-confirm.png`, desktop: the confirm text and buttons are squeezed into a fourth column.
  - `r3-marker-m.png`, 390 px: "No note." wraps beside each goal.
- *Why it is wrong.* The manager on a phone is the main user of the waiting list (US-8, AC-24, AC-44). The text reads badly and the reply box is cramped. On first use this looks broken. Ranked on rung 3 (does what the business asked, for the persona who asked).
- *Smallest fix.* Delete the dead old rules at `panels.css:335-342` (`.checkin-timeline`, `.ci-item`, `.ci-dot*`, `.ci-type`). Check first that nothing uses them. Deleting them is better than adding `display:block`, because the old rule is dead code. Then look at the waiting list and history at 390 px.

**M2. The two outlook buttons never show which one is pressed. Proven.**
- *State.* `ciGoalHtml` draws "On track" and "Needs help" as `.btn.btn-outline.ci-ol` and sets `aria-pressed`. No CSS rule styles `.ci-ol[aria-pressed=true]`. My grep of every CSS file found pressed-state rules only for `.nf-chip` and `.pfx-why`. The slice deleted the old `.checkin-traj-btn.active` rule (diff at `panels.css:242`). Prototype-v2 has `.seg button[aria-pressed="true"]{background:var(--primary-lt);border-color:var(--primary)}`.
- *What happens.* An employee taps "Needs help". Both buttons still look the same. The tester's `j1-04-needs-help.png` shows exactly this: the "Tell QbRavi what help you need" error proves "Needs help" was pressed, yet the two buttons look identical. The only clue is the "2 of 3 goals covered" tally.
- *Why it is wrong.* This is the core input of the form, on a phone. The prototype she approved draws a pressed state, so this is a parity break too. AC-24 ("same colour when pressed") is met only in the empty sense that neither button has any colour.
- *Smallest fix.* Add one rule: `.ci-ol[aria-pressed=true]{background:var(--primary-lt);border-color:var(--primary)}`. Both buttons get the same neutral fill, as AC-24 asks.

### Minors (P3: can ship if written down with an owner)

**m1. Two endpoints skip the goals-plan check, so a tenant without goals still sees parts of the feature (AC-83 partial). Proven by reading.**
- `checkin_settings` and `save_checkin_settings` (`goal_checkins.py:743-768`) never call `feature_on()`. The impact analysis said "every new endpoint must check `has_feature("goals")`".
- On a tenant without goals, HR sees a "Goal check-ins" card in Org Settings. They can save a rhythm that does nothing.
- The Team View card also gets a "Check-in history" button whatever the plan (`portal.js` `renderTeamData`). Clicking it returns "not part of your organisation's plan" and writes a refusal line to `security.log`.
- The same button shows for a viewer who will always be refused, such as a System Manager without an HR role who has a Team View list. *Inferred.* I did not check which roles get the HR-scope Team View.
- Fix: add `feature_on()` to both settings endpoints. Draw the Team View button only when the goals feature is on.

**m2. The "no manager" sentence carries two different numbers. Proven by reading.**
- The HR bell (`_tell_hr_no_manager`) counts people with **a waiting note** and no usable manager, as AC-69 says.
- The HR Home row and the HR page card use `_no_manager_count`. That counts people with **any open goal** and no usable manager, whether or not they ever wrote a note. It also skips the current-cycle filter that every other count uses.
- So HR can get a bell saying "3 people have no manager on record. Their check-ins wait for HR..." and then see Home say "40 people..." in the same words (AC-70).
- Also: the bell's duplicate marker `checkin-nomanager::<start>` is per HR user, not per company. An HR person who covers two companies with the same rhythm gets only the first company's count. The jobs run per company in no fixed order.
- *Question for `hrms-business-analyst`:* should the Home row and the HR card count "no manager **and** a waiting note", as the bell does? I read AC-70 that way. I am ranking this provisionally as P3.

**m3. One test assertion cannot fail, and two ACs are tested through a function no screen calls. Proven.**
- `test_goal_checkins_qa_176.py:651` reads `self.assertFalse(gc.is_due(...) and False)`. `X and False` is always False, so the assertion passes whatever `is_due` returns. It was meant to prove AC-92's last sentence (switching Weekly to Monthly makes anyone with a row on or after the 1st not due). That sentence is unproven.
- The same test proves AC-92 "due live" and AC-93 "Home shows Check in at once" by calling `gc.is_due`. My grep found 0 production callers. The Home card and the form work out "due" with their own lines in `get_checkin_home` and `get_checkin_form`. The logic looks the same (*Inferred*), but the test cannot show the Home card's behaviour.
- Fix: drop `and False`, assert against `get_checkin_home()["due"]`, and delete `is_due`.

**m4. The manager-change marker does not match the prototype. Proven (screenshot and CSS).**
- Built: `.ci-marker` is a solid **amber** pill at the top of the history (`r3-marker-m.png`).
- Prototype-v2: a neutral **dashed** grey line with a swap icon.
- The design avoided warning colours on purpose (persona scenario P1). This is a visual change she did not agree to. Her rule is "build it as drawn". Either fix it or get her yes.

**m5. Round 2 Home card: two small layout and wording faults. Inferred from the engineer's own round-2 screenshot `r6-home-imran-m.png`. The tester did not re-test round 2.**
- The check-in text inside "Pending for you" has no left padding. It sits flush with the card edge while the "Goal check-in" heading is indented.
- When a check-in is due, the same card reads "Nothing waiting on you." just above "Your December check-in is due". The two lines contradict each other.
- Fix: give `#home-checkin-body` the card's padding, and either soften the empty line or let it say a check-in is due.

### Nits (P4, backlog)
- `_whole()` (`goal_checkins.py:310`). A crafted request with `NaN` or `Infinity` as the percent is accepted by `json.loads`. Then `int(nan)` raises, so the caller gets a 500 error instead of the plain gap message. Only possible with a hand-made request.
- Home replies (`get_checkin_home`). The server keeps only 5 replies, then the browser shows one line per goal. If all 5 are on one goal, replies on other goals are hidden until those are opened.
- The HR "Checked in" list has no open-goal or cycle filter, but its count does (`everyone - unchecked`). In edge cases the count and the list total differ (AC-62).
- `_hr_list("waiting")` reads every Active employee of the company just to look up names. A join would do.
- `_tell_hr_no_manager` reads `User.enabled` once per HR user, inside the job. The number of HR users is small, so this is fine.
- Toast says "Sent: Seen." where AC-46 says "Sent to Asha: Seen.". The left-menu label is "Goal check-ins" where T-12 says "Check-ins".
- An HR person in scope now also has a second way into notes: the Team View "Check-in history" button. It is logged like the HR page, so nothing new becomes visible. Write it down.

---

## 2. Things I was asked to check specifically

| Item | Result | Label |
|---|---|---|
| **Re-indent of `goal_check_in.json`** | The old file was hand-compacted. The new one is Frappe's standard export format (one key per line), so that is where the 196-line diff comes from. I compared both files field by field. **The only real changes:** `search_index` on `goal` and `employee`; `note` `reqd` 1 to 0, plus a description; 14 new fields; `field_order`; `modified`. Permissions are unchanged (System Manager only, ALV-663). No other branch has touched the file since ALV-663, which is already in base (`git log --all --since=2026-11-15`). **No action.** Future Desk saves will now give small diffs. | Proven |
| **Removal of `create_checkin` / `get_checkins`** | I grepped every file in the worktree (all apps, `demo/`, `scripts/`, `mobile/`, every file type, `node_modules` excluded). The names appear only in `docs/` and in `test_goal_checkins.py`, which asserts they are gone. `hrms`'s `create_checkin_records_for_overtime` is a different name. The portal's old modal functions and the Desk sidebar link are also gone. **Nothing calls the removed endpoints.** | Proven |
| **Migrate effect on existing Goal Check-In rows** | New `Int`/`Check` columns are NOT NULL, default 0, so old rows get `completion_pct = 0`, `reply_owed = 0`. `trajectory` is a new nullable column, so old rows hold NULL. `_pct()` returns NULL whenever `trajectory` is empty, and all four SELECTs that return the percent use it. So **old rows read blank, not "0% done"**. And because `reply_owed = 0`, **no old note appears as waiting** to any manager (AC-79/80 intent). The old `create_checkin` set `completion_pct`/`trajectory` attributes that did not exist as columns on `origin/dev`, so old rows never held those values. **Not checked:** the migrate itself (AC-79); how many old rows each live tenant has; whether any tenant carries its own Custom Field named `trajectory` or `completion_pct` on Goal Check-In (that would clash with the new standard fields); and whether `bench migrate` removes the deleted Desk sidebar link. All four need a migrate dry run on a copy, which is OPS-24 at release. | Proven for the read path; migrate not checked |
| **`throttle_user_limit` note** | Not in any commit (the diff has it only in a test docstring). CI already sets `throttle_user_limit 1000` on its throwaway `test_site` (`ci.yml:652`). The slice's tests reuse users through `ensure_user`, so a fresh site makes about 25 of them. **No CI risk.** The engineer's 100000 is local only. | Proven (CI file and test helper read); CI run not observed |
| **ruff** | Pinned 0.6.9 on the 14 changed `.py` files: 62 findings, against 43 on the same files at `origin/dev`. **19 new.** 1 is in `goal_checkins.py` (UP031, `%` formatting). 18 are in the two new test files: E731, RUF005, RUF015, UP031, UP038, I001, one F841 (an unused variable `a`) and one B007 (an unused loop variable). I read the two that could hide a weak test: neither weakens anything. `ruff format --check` would reformat `goal_checkins.py`. CI runs ruff with `continue-on-error: true` on the alvoraa apps, so **ruff does not block, but it does not pass clean either.** | Proven (ran it) |
| **Round 2 (`065d91c17`), reviewed with extra care** | `get_history` now uses `_gate` when the caller has an Active Employee, and `_hr_gate` otherwise. `_hr_gate` needs the HR role, at least one company in scope and the goals feature; a System Manager alone is refused. `who_may_read` is unchanged. With no Employee, only its HR branch can say yes, and that needs the role **and** `employee_in_scope` for the person being read. POST-only and the audit row are untouched. **Nothing widens.** The new N-1 test checks the allow, the Company-B refusal with no log row, and the refusal for someone with no HR role. Radios: they match the prototype rows and help text, and the DOM checks cover choose, keep and Save. Home card: it now sits inside "Pending for you", but see m5. Replies: one line per goal, but see the P4 note on the limit of 5. | Server: Proven by reading; Python test not run by me. DOM: Proven (87/87) |

---

## 3. AC check (grouped; ACs I did not trace myself say so)

| AC | Status | Evidence |
|---|---|---|
| AC-1 to AC-7, AC-9 to AC-12 (send, all-or-none, one key) | met | `send_checkin` read in full: row lock on the Employee, then `client_key` checked under the lock; gaps come back as a list; employee, date and owner come from the server. Tests per `04` (not run by me) |
| AC-2 old rows blank | met | `_pct()` in all 4 reads (Proven); test per `04` |
| AC-8 / AC-91 (S-1, closed goal skipped and the person told) | met | `send_checkin` `closed` and `_closed_message` (Proven) |
| AC-17 to AC-23 (form wording, draft, timeout) | met | read in `portal.js`; the timeout path reuses the same key and asks `checkin_sent` before resending (Proven) |
| **AC-24 (phone)** | **partial** | **M1, M2** |
| AC-25 to AC-34 (due rule, bells, job) | met, except AC-29 | bell window `<= 2` days (D-F) proven; job isolated per company. AC-29 (scheduler off) is inference only, per `04` |
| AC-35 (rhythm card) | met | radios plus help text, Proven in the DOM run |
| AC-36 to AC-38 | met | `guard_company_settings` reuses `held_day._may_change_settings` (Proven) |
| AC-39 to AC-51 (waiting list, reply) | met for the server; **layout partial (M1)** | `send_reply` re-reads under `for_update`; `who_may_read` must say "manager" (Proven) |
| AC-52 to AC-56 | met | read in `ciWho`/`ciNoteHtml` (Proven); M1 affects the layout |
| AC-57 | met | Team View button (Proven); see m1 |
| AC-58, AC-59 | met; **marker style partial (m4)** | live `reports_to` (Proven) |
| AC-60, AC-61, AC-62 | met, with the P4 edge case | the allow-list keys in `_hr_list` hold no words (Proven) |
| AC-63 to AC-67 (HR read logged, fail closed, POST-only) | met | `_log_read` runs before rows are read and fails closed; `methods=["POST"]` (Proven) |
| AC-68, AC-69 | met | `_nudge`, `_tell_hr_no_manager` (Proven); see m2 on the multi-company marker |
| **AC-70** | **partial** | m2: same words, different number |
| AC-71 to AC-78 | met per `04` | the role is checked before scope in `who_may_read` (Proven) |
| AC-79 | **not checked** | needs a migrate dry run (OPS-24) |
| AC-80, AC-81, AC-84 to AC-87 | met | old endpoints gone (Proven); no write to `Individual Goal` anywhere in `goal_checkins.py` (Proven) |
| AC-82, AC-88 | open | release-note sentences, not written yet |
| **AC-83** | **partial** | m1 |
| **AC-92, AC-93** | **partial** | m3: hollow assertion |
| AC-94 | met per `04` | every new string goes through `drT`/`_()` in the lines I read |
| AC-95 | open | five-person usability session, manual |
| AC-96 | met | `send_reply` checks `who_may_read` at send time (Proven) |
| AC-97 (S-2 wording) | met per `04` | one `get_checkin_home` call; `assets.json` not in the diff (Proven by `git diff --name-only`) |

## 4. NFR check

| Budget (`nfr-budget.md` section 2) | Measured or reasoned | Result |
|---|---|---|
| API p95 at most 500 ms | `get_checkin_home` warm about 11-28 ms; over HTTP 21-61 ms (`03`, `04`); 9-person tenant | pass (small sample, not at 1,000 people) |
| Queries flat for 20 and 1,000 | AC-34, AC-41 tests per `04`. The waiting list, HR counts and Inbox are one statement each, whatever the headcount (Proven by reading) | pass |
| Scope stays in the database | Yes for the counts. `get_waiting` sends at most 20 ids back for one page, `_bell_due` sends users in chunks of 500 in the job | pass (paging, not scope) |
| Inbox count on every frame load | +1 COUNT, 10 ms at 400,000 rows with the `employee` index, 1.5 s without (`03`) | pass; the index is needed |
| Over 2 s of work goes to a background job | the job is on the long queue, 20 s at 1,000 due people, 900 s timeout | pass |

| Dimension | Impact analysis said | Code as written |
|---|---|---|
| Performance | degrades a little (+1 COUNT) | matches |
| Security | improves | matches. One gap: the settings endpoints skip the plan check (m1) |
| Reliability | improves | matches: all-or-none send, lock, isolated job, a rerun sends nothing |
| Scalability | degrades (accepted, rows) | matches. Job cost grows with people, not rows |
| Maintainability | neutral | matches. **The CSS name clash (M1) is a maintainability cost the analysis did not foresee.** 893-line module, 19 new ruff findings |
| Data integrity | improves | matches: no write to the goal; the reply is final under a lock |
| Compliance / privacy | improves | matches: HR read logged and fail closed; no words in bells, logs or errors (read every `_tell`, `refuse` and `log_error` call) |

## 5. Compliance check

| Obligation | Mechanism | Test | Status |
|---|---|---|---|
| SEC-1 Desk/REST closed | ALV-663 hooks, unchanged | 7 tests plus HTTP matrix (per `04`) | discharged |
| SEC-2 one read rule | `who_may_read`, role before scope | actor matrix, break-tested (per `04`) | discharged |
| SEC-3/4 write and reply paths | session-derived fields, lock, `for_update` | per `04` | discharged |
| SEC-5 render as text | `esc`/`textContent` everywhere I read | DOM hostile-text checks (ran: pass) | discharged |
| SEC-6 signed in, refusals logged | `_gate`/`_hr_gate` plus `access.refuse` | per `04` | discharged. The plan check is partial (m1) |
| PRIV-1 HR read logged, fail closed | `_log_read` before the rows are read; POST-only | GET 403 test, log-failure test (per `04`) | discharged |
| PRIV-2 names only | allow-list keys | payload assertion (per `04`) | discharged |
| PRIV-3/4 no words in bells or logs; counts only | bells carry fixed strings and counts | per `04` | discharged |
| PRIV-5 phone draft | key per Employee id, 7-day expiry, other drafts swept | DOM | discharged |
| PRIV-6 retention | none (her decision 5) | n/a | not discharged; accepted in writing |

## 6. What to delete

- The old dead `.checkin-timeline` / `.ci-item` / `.ci-dot` / `.ci-type` rules at `panels.css:335-342`. Deleting them **is** the fix for M1.
- `is_due()`. No production caller; only the hollow test uses it (m3).
- `_no_store()` and `test_history_sets_no_cache`. The tester proved Frappe already sends `no-store` on every `/api` response. The engineer's reason to keep it ("a test fails without it") is circular, because that test only pins this same helper.
- The `CI_REPLY` branch in `ciSweepDrafts`. Nothing ever writes a reply draft.
- Nothing bigger. No new DocType, no new app, no flag, no cache. The rhythm sits on Company because it is per company; HR Settings is one per site. The validate rules in `goal_check_in.py` partly repeat `send_checkin`. That is acceptable, since they guard the one other way in (Administrator in Desk), and the `reply_owed` flag needs to be set there anyway.

## 7. What was done well

- **The role is checked before scope in `who_may_read`.** A System Manager counts as "in scope" for everyone, so checking scope first would let a CXO read every note. Break-tested.
- **The HR read is logged before any rows are read, and fails closed.** "Your opening is recorded" can never be untrue. POST-only closed the GET rollback hole.
- **`reply_owed` defaults to 0 on migrate.** Release day cannot flood managers with years of old notes.
- **The send is safe to repeat through a row lock plus `client_key`.** The timeout path asks `checkin_sent` before ever sending again.
- **Bells use a fixed `checkin-` marker and the own-copy list in `notices.py`.** A Desk share on a check-in can never show up in the feed.
- **Indexes were measured, not guessed.** 10 ms against 1.5 s at 400,000 rows.

## 8. Confidence

- **High** on the server code: I read `goal_checkins.py` and every changed server file in full.
- **High** on M1 and M2: CSS read plus the tester's screenshots.
- **Medium** on m5: one screenshot only.
- **Not checked:**
  - Any Python test run. I quote `03`/`04`. It needs my own bench stack.
  - The migrate (AC-79, OPS-24).
  - Live-tenant row counts and any tenant Custom Fields on Goal Check-In. These need read-only production access.
  - Real-phone behaviour.
  - The whole `alvoraa_portal` suite (about 5.5 hours; nobody has run it).
- **Prototype parity:** I compared the specific items above (outlook pressed state, marker, radios, Home placement, reply confirm, Seen with no confirm per AC-46). I did not walk every prototype screen.

**Subtract pass.** I removed three findings I could not turn into a failure scenario:
- A worry that `save_checkin_settings` needs Company write rights. `held_day.save_settings` uses the same `doc.save()` and is live.
- A worry that the "Pending for you" card hides itself when empty. It does not (`hmPaintPending` read).
- A worry about stored-XSS through employee ids in `onclick`. It is the existing Team View pattern, and ids are system-made.

---

# Re-review, round 1 of 2 (14 Dec 2026)

**Verdict: SHIP WITH FIXES.** Every finding from my first review is closed, and so is the security Blocker B-1. The rebase is clean. **No new Blocker or Major.** What is left is one question for Surbhi about the "no manager" bell (n1, P3) and four small items (P3 and P4). None of them shows a person's notes to anyone who should not see them. If she accepts n1 and n2 as they are, or as written down with an owner, this is ready to present for the dev-push decision.

`SHIP WITH FIXES` is advice, not permission to push. Surbhi decides.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, head `115fbb085`. `git fetch origin dev` on 14 Dec: `origin/dev` is `bcc069d56`, and `HEAD..origin/dev` is empty, so nothing new has come in since the rebase. The slice docs are in the main checkout at `/Users/mac/hr-app/docs/slices/176-goal-check-ins/`. Those docs are **not tracked by git** (`git status` in the main checkout shows the folder as `??`). I started no containers.

**What I ran myself:**
- `git range-diff` of the old 8 commits (`bba61277f..065d91c17`) against the rebased 8 (`origin/dev..d8d4fb37c`). Then the fix diff `d8d4fb37c..115fbb085`.
- `ruff 0.6.9` (the CI version), with `hrms/pyproject.toml`, on all 14 changed `.py` files. I ran it at HEAD and on the same files at `origin/dev`.
- `node --check` on `portal.js`.
- The full DOM suite: `NODE_PATH=/Users/mac/hr-app/node_modules node scripts/run_dom_tests.js`. The result is below.

**What I did not run:** any Python test. The Python figures here (qa_176 40 OK, test_goal_checkins 49 + 6 OK, the neighbours) come from `03` and are **not checked by me**. I would need my own bench stack to run them.

## R1. Earlier findings: closed or not

| Finding | Closed? | What I saw | Label |
|---|---|---|---|
| **B-1** (security): a leaver with an HR role reads notes | **Closed** | `_leavers()` at `goal_checkins.py:246` returns users who have Employee records but no Active one. `_hr_gate` at line 267 refuses them. The three HR doors go through `_hr_gate` when the caller has no Active Employee: `get_history` (604-608), `get_checkin_home` (733) and `hr_checkins` (968). The bell drops leavers at line 1322. The test `test_b1_...` (qa_176:588) checks all three refusals, that no log row is written, the bell, and a control where the same person set back to Active is let in. So the test can fail for the right reason. | Code: proven by reading. Test: read, not run |
| **M-1** (security, her option a) | **Closed** | `hr_companies()` (194) gives a System Manager or Administrator only their own Company User Permissions, and nothing when they have none. An ordinary HR user still goes through `access.permitted_companies`, unchanged. `_in_hr_scope` (208) does the same check for one person. `who_may_read` no longer has an Administrator shortcut. It is used by `_hr_gate`, Home, the bell override (1324-1327) and the rhythm card. `access.py` is not in the diff. This matches her 14 Dec decision word for word, including "no Company User Permission means no company". | Proven by reading |
| M1 `.ci-item` CSS clash | **Closed** | The old timeline block is deleted from `panels.css`. The only `.ci-item` rule left in any CSS file is the slice's own one (`panels.css:3880`), which sets only a border and padding. The `ci-dot` that is left is an element id in `home.html`, not the class. | Proven (grep) |
| M2 pressed state | **Closed** | `.ci-ol[aria-pressed=true]{background:var(--primary-lt);border-color:var(--primary);color:var(--primary)}`. The JS sets `aria-pressed` on both buttons (`portal.js:28746, 28794-28795`). | Proven by reading |
| m1 plan check (AC-83) | **Closed** | `checkin_settings` returns `[]` when goals is off. `save_checkin_settings` refuses. The Team View button is drawn only when `window._features.goals` is true, which is the real global (`portal.js:14911`). | Proven by reading. DOM check present |
| m2 one no-manager number | **Closed, but see n1** | One SQL builder (`_no_manager_sql`, 1023) feeds `no_manager_count` and `no_manager_people`. The HR card, Home and the bell all use it. The bell marker now carries a hash of the company, so the bell is once per HR user, per company, per period. | Proven by reading |
| m3 hollow assertion | **Closed** | `and False` is gone. AC-92/93 now go through `due_people` (the job's rule) and `get_checkin_home` (Home's rule). `is_due` is deleted (0 hits in the repo). | Proven (grep and read) |
| m4 marker style | **Closed** | A dashed, neutral block with the swap icon. It is placed before the first group dated on or before the oldest manager's last note. I traced this against `managers`, which is sorted oldest first (`goal_checkins.py:686`), and it lands between the two managers' notes. | Proven by reading |
| m5 Home card | **Closed** | `#home-checkin-body` has 16 px side padding. Pending's own "Nothing waiting on you." is hidden through `.ci-busy` when the check-in block has something in it. | Proven by reading. Layout not seen by me |
| Deletions | **Done** | `_no_store`, `test_history_sets_no_cache`, `CI_REPLY`, `is_due` and the dead timeline CSS are all gone from this slice's files. The `_no_store` hits that are left are in `advance_loans.py` and `people_trends.py`, which belong to other slices. | Proven (grep) |
| ruff | **Closed** | `ruff check` on the three slice files: "All checks passed!". All 14 changed files: 43 findings at HEAD against 43 on the same files at `origin/dev`, so **0 new**. `ruff format --check` still wants to reformat `test_goal_checkins.py` and `test_goal_checkins_qa_176.py` (see n5). | Proven (ran it) |

## R2. The engineer's ASSUMPTION on "no manager on record"

**My judgement: it fits her decision. Inferred.**
- Her m2 words are "no manager on record". The spec already defines that phrase. The glossary (`02` line 158) defines a "usable manager" as set, Active, with a login, and not the person themselves. The bell sentence in AC-69 uses "no manager on record" for exactly that.
- AC-90, which she approved ("yes to all"), says HR gets the bell when a manager leaves. A literal reading ("reports_to is empty") would quietly break AC-90.
- So the code keeps the meaning the spec gave the phrase. That is not a new reading.
- What her decision does **not** settle is when the bell fires. That is n1.

## R3. The rebase

**It merged cleanly. Proven.**
- `range-diff`: commits 2 to 8 are identical patches (`=`). Commit 1 differs only in the context lines of `test_loan_reminders_inbox_175.py`, where the loans slice renamed a test it owns. So our `portal.js`, `inbox_api.py` and `hooks.py` hunks went in unchanged.
- `inbox_api.py`: `PARTS` holds `loan_reminders` and then `checkin_replies`, in that order. `ROW_KEYS` and `parts()` hold both. The order test pins `[KEY, "checkin_replies"]` as the last two. `total` adds `checkin_replies`. `loan_reminders` is not in `total`, which is how the loans slice built it on `origin/dev`. Our change does not touch that.
- `hooks.py`: the loans slice's `advance_loans.guard_company_settings` and `after_migrate` entries sit next to ours. Neither replaces the other.
- `portal.js`: `node --check` passes. No `ci*` function is defined twice.
- The DOM suite runs both slices' tests (the loans `176:` taps and ours): see R5.

## R4. New findings, worst first

**n1 (P3, should know). The HR "no manager" bell now fires every period, for good, in any company where somebody sits at the top of the tree. Proven by reading. The size on live tenants is not checked.**
- *State.* `_tell_hr_no_manager` (`goal_checkins.py:1307`) returns early only when `no_manager_people(company)` is empty. The old "only when a waiting note exists" condition was removed together with the old count. The head of a company (MD, CEO) has an empty `reports_to` by nature, so they are always counted.
- *What happens.* Every HR user in scope gets "1 person has no manager on record. Their check-ins wait for HR until a manager is set." on every due date. That is monthly by default, and weekly where a company picks Weekly. It happens even when nobody has written a single note. HR cannot clear it, because the MD will never have a manager.
- *Why it matters.* A bell that can never go away teaches HR to ignore the bell that matters: the one after a real manager leaves (AC-90). AC-69 as written was "no usable manager **and** waiting notes". Her 14 Dec decision fixed the **number** ("whatever their goals or notes"). It did not say that the bell must fire when no note is waiting. Rung 3 (does what the business asked).
- *Question for Surbhi (one line):* "Should the no-manager bell go out only when at least one of those people has a note waiting, while still showing the full number?" If yes, it is one condition in `_tell_hr_no_manager`. If no, write it down as accepted.
- Ranked P3 for now, because the bell is noise, not a leak.

**n2 (P3). A leaver with an HR role can still read the rhythm card and change a company's rhythm. Proven by reading. Not run.**
- `checkin_settings` (1131) and `save_checkin_settings` (1155) check `hr_companies()` and nothing else. They never call `_hr_gate`, so `_leavers` is never asked. `guard_company_settings`, through `held_day._may_change_settings` (`held_day.py:250`), lets an HR Manager save for any company in `permitted_companies`. ERPNext gives a leaver that Company permission by itself (security review, B-1).
- *What happens.* An HR Manager who has left, and whose login still works, calls `save_checkin_settings("DTC", "Weekly")`. Every person in DTC then gets weekly bells. They also see head counts per company. **No note text is reachable**, so this is not B-1 again.
- *Not checked:* whether Company's DocPerms let an HR Manager pass `doc.save()`. `held_day.save_settings` uses the same save and is live, so I infer it does.
- *Smallest fix:* refuse `frappe.session.user in _leavers([frappe.session.user])` in both endpoints. The held-day card has the same hole. That is older than this slice, so it needs its own ticket.

**n3 (P4). The bell is less narrow than Home for a System Manager with Branch permissions. Proven by reading.** At line 1327 the bell override for a System Manager keeps only `company` and drops `branch`. But `get_checkin_home` and `_in_hr_scope` apply `access.permitted_branches`. So a System Manager plus HR user limited to one branch hears a company-wide count in the bell, while Home and the card show the branch count. These are counts only, with no names in the bell. Rare.

**n4 (P4). `_leavers(hr_users)` runs once for every HR user. Proven by reading.** At line 1322, `[u for u in hr_users if u not in _leavers(hr_users)]` calls `_leavers` again on every pass of the loop. That is one Employee query per HR user, per company, per day, inside the job. Work it out once before the loop. The job runs in the background and HR users are few, so this costs little today.

**n5 (P4). `ruff format --check` would reformat the two new test files.** CI runs ruff with `continue-on-error`, so this does not block.

**n6 (P4). Two slices share the number 176.** `origin/dev` carries `docs/slices/176-loan-counsel-gates` and 45 commits headed "Slice 176:". This branch's commits are headed "Slice 176" too. On `dev`, `git log --grep "Slice 176"` will mix the two. This slice's docs are also untracked in the main checkout, so they will not travel with the branch. Decide where they are committed before the push.

## R5. DOM run

**Proven (ran it on HEAD `115fbb085`, 14 Dec):** `DOM tests: 61 run, 0 not run, 0 failed`. `portal_goal_checkins_176_test.js`: **96 passed, 0 failed**, which matches the engineer's figure. The loans slice's DOM files also ran green on the same build: `portal_advance_095`, `portal_advance_opening_174`, `portal_advance_payout_175`, `desk_advance_095`, `portal_advance_change_659` and `portal_loan_reminders_175`. So the two slices' `portal.js` changes do not break each other's DOM tests. The full log is at `/private/tmp/claude-501/s/474549855806/scratchpad/dom176.txt`. The M1, M2 and m4 checks read the stylesheet with a regex, because jsdom does not lay pages out. They prove that the rules exist. They do not prove how the page looks.

## R6. What I removed (subtract pass)

- A worry that `hr_companies` ignores `applicable_for` on Company permissions. It copies `access.permitted_companies` exactly, so there is no new behaviour.
- A worry that the marker goes wrong when the current manager has written nothing. I traced it: `first` is empty, so they sort last and the marker lands at the top, which is correct.
- A worry that Home's summed number disagrees with the per-company bells for HR over two companies. The m2 test pins it (Home equals the sum of the cards), and each bell names its own company's count. That is consistent.

## R7. Confidence

- **High** that B-1, M-1 and all my earlier findings are closed in the code. I read every changed line of the fix diff and the functions around it.
- **High** on the rebase (range-diff, node syntax check, DOM run).
- **Not checked:** the Python tests (I quote `03`); the layout in a real browser (I quote the engineer's screenshots, which I did not open); how many people with no manager each live tenant has (n1's size); the migrate (AC-79, OPS-24, unchanged from my first review).

# Re-review, round 2 of 2 (14 Dec 2026)

**Verdict: SHIP.** n1 to n5 are closed in the code, the fix commit brings in nothing new that is wrong, and the rebase onto `b22ddc30a` is clean. One item from round 1 is still open and must be settled before the push, though it is not a code fault: **n6, this slice's docs are not tracked in git** (see below).

`SHIP` means ready to present for the dev-push decision. It is not permission to push. Surbhi decides.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/176-goal-check-ins`, branch `slice/176-goal-check-ins`, head `684ba3208` (clean working tree). `git fetch origin dev` on 14 Dec: `origin/dev` is `b22ddc30a`, and it is the merge base, so nothing newer has come in. Decisions read: `02-functional-spec.md` lines 910-915. I started no containers and edited no source.

**What I ran myself:**
- `git show 684ba3208`. I read every changed line in `goal_checkins.py` and the three new or extended tests in `test_goal_checkins_qa_176.py`.
- `git range-diff bcc069d56..115fbb085 b22ddc30a..2254b8cf5`, and a file-overlap check against the two incoming commits.
- `ruff 0.6.9` with `hrms/pyproject.toml`, at HEAD and at `b22ddc30a`.
- The full DOM suite.

**What I did not run:** any Python test. The figures in `03` (qa_176 42 OK, test_goal_checkins 49 + 6 OK, the neighbours, and the three break-tests) are **not checked by me**. I would need my own bench stack.

## RR1. n1 to n6: closed or not

| Item | Closed? | What I saw | Label |
|---|---|---|---|
| **n1** bell only when a note is waiting | **Closed** | `_tell_hr_no_manager` (`goal_checkins.py:1313`) now builds a second set, `waiting`: the same no-manager people with a `Goal Check-In` where `reply_owed = 1` and `replied_on is null`. For each HR user it keeps their own in-scope people (`mine`). It skips the bell unless one of `mine` is in `waiting`. It then sends `len(mine)`, the full number. This matches her decision (line 914) word for word. Home and the HR card are untouched, so they still show the number at all times. | Proven by reading |
| n1: can the condition ever be true? | Yes | `reply_owed` is set by the controller, `goal_check_in.py:28`: `1 if self.note else 0`. It does not depend on a manager, so a no-manager person's note is counted. The job calls `_tell_hr_no_manager` every day (`run_company`, line 1241), not only in the first 3 days of the period. So a note written mid-period brings the bell the next day. No marker is written on a silent day, so that later bell is not blocked. | Proven by reading |
| n1 test | Can fail | `test_m2_...` (qa_176:894) runs the job with a non-zero number and no waiting note, and expects no bell. It then adds a note, removes Asha's manager, and expects one bell carrying the card's number. Without the new condition, the first assertion fails. That fits the engineer's break-test (`[4] != []`). | Read, not run |
| **n2** leaver on the rhythm card | **Closed** | New `_refuse_leaver` (line 258) holds the old `_hr_gate` check unchanged. It is called by `_hr_gate`, by `checkin_settings` (1141) and by `save_checkin_settings` (1167). In `save_checkin_settings` it runs before the company check and before `doc.save()`. An HR user with no Employee record at all is still let in, as `_leavers` counts only users who have records and none Active. That matches her decision (line 915). | Proven by reading |
| n2 test | Can fail | `test_a_leaver_hr_manager_is_refused_on_both_rhythm_endpoints` (qa_176:1008): a Left HR Manager with a Company permission. Before the fix `checkin_settings` would return a row and the save would go through, so both `assertRaises` would fail. It also checks that the rhythm did not change. | Inferred from reading the code before and after; not run |
| **n3** branch on a System Manager's bell | **Closed** | For a System Manager, the bell's scope now adds `branch` from `access.permitted_branches(u)` when they have companies and branches (lines 1339-1348). This is the same rule as `_in_hr_scope` (208) and Home (738). With no companies the scope stays `NO_EMPLOYEES`, so nothing gets wider. | Proven by reading |
| n3 test | Can fail | `test_system_manager_with_hr_company_and_branch_permissions_...` (qa_176:1026): one person in Branch X and one outside it. It expects 1 from the card, Home and the bell. Without the branch line the bell counts the whole company. | Read, not run |
| **n4** `_leavers` in the loop | **Closed** | `gone = _leavers(hr_users)` is worked out once, before the list is filtered (1336). | Proven by reading |
| **n5** ruff format | **Closed** | `ruff check` on the 3 slice files: "All checks passed!". `ruff format --check`: "3 files already formatted". All 14 changed `.py` files: 43 findings at HEAD and 43 on the same files at `b22ddc30a` (46 there, minus 3 "no such file" for the new files). So **0 new**. | Proven (ran it) |
| **n6** two slices numbered 176; docs untracked | **Still open** | `git status` in the main checkout still shows `docs/slices/176-goal-check-ins/` as `??`. `origin/dev` holds only `docs/slices/176-loan-counsel-gates`. This was not in the n1-n5 list. It does not change the code verdict. But if the branch is pushed as it is, this slice's brief, spec, decisions and reviews stay on one Mac only. **Decide before the push where these docs get committed.** P4, owner: the orchestrating session. | Proven (git status, ls-tree) |

## RR2. Anything new wrong in `684ba3208`?

**No new finding. Proven by reading; the Python behaviour is not run by me.**

What I checked and set aside:
- The `waiting` query uses `_no_manager_sql` with `branches=None` and a tail of `and exists (...)`. `_manager_gap()` ends in a `where (...)`, so the SQL joins on cleanly. The company-wide set is then narrowed per user through `mine`, so a branch-limited HR user is belled only for a waiting note inside their own branch. That is correct.
- It costs one more query per company per day, in a background job. That is small.
- The leaver refusal on the two settings endpoints is logged under `SEC-6`, while `_hr_gate` logs it under `SEC-2`. Both endpoints already used `SEC-6`, so this is consistent within each endpoint. Not a finding.
- `checkin_settings` refuses a leaver only after the plan check. So with goals off a leaver gets `[]`, which holds nothing. Not a finding.
- The new tests leave two test users and a Branch behind. Their Company permissions are deleted in `finally`, and `setUp` puts Asha's manager back. I found no later test that counts those users. Not a finding.
- The rest of the commit in the two test files is the ruff reformat (n5). The function bodies I spot-checked are unchanged apart from layout.

## RR3. The rebase

**Clean. Proven.**
- `range-diff` of the 13 earlier commits (`bcc069d56..115fbb085`) against the 13 rebased ones (`b22ddc30a..2254b8cf5`): all 13 are `=`, identical patches. `684ba3208` is the only new commit on top.
- What came in: `83be77b17` (ALV-682) touches `payroll_rules.py`, `test_night_shift_length_alv679.py` and an ALV-679 slice doc. `b22ddc30a` touches `test_alv625_627_js.py`. `git diff b22ddc30a HEAD` on those four files is empty, so this branch changes none of them. None is a check-in file.

## RR4. DOM run

**Proven (ran it on HEAD `684ba3208`, 14 Dec):** `DOM tests: 61 run, 0 not run, 0 failed`. `portal_goal_checkins_176_test.js`: **96 passed, 0 failed**. No JS or CSS changed in this commit, so the figure matches round 1. Log: `/private/tmp/claude-501/s/474549855806/scratchpad/dom176r2.txt`.

## RR5. What I removed (subtract pass)

- A worry that a note written after day 3 of a period would never bring the bell. I traced `run_company`: the no-manager bell is outside the `BELL_DAYS` window, so it runs every day.
- A worry that a no-manager person's note might never be `reply_owed`. The controller sets it from the note alone.
- The SEC-2 / SEC-6 label difference, demoted from a nit to a note in RR2.

## RR6. Confidence

- **High** that n1 to n5 are closed in the code, and that the rebase is clean.
- **Not checked:** the Python tests and break-tests (I quote `03`); how many people with no manager, and with waiting notes, each live tenant has; the migrate (AC-79, OPS-24), unchanged from my first review.
