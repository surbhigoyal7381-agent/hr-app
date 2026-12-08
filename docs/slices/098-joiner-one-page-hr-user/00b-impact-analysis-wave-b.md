---
slice: 098-joiner-one-page-hr-user, wave B (the joiner's one-page form)
artifact: 00b-impact-analysis-wave-b (step 1 of /slice-build; strategy for Surbhi's approval)
author: hrms-fullstack-engineer
date: 2026-12-07
status: PROPOSAL. No code written. Waiting for Surbhi's approval (step 3). "Go ahead and start the Part B" started this step only.
risk tier: 1 (a hard stop on identity documents; personal data on a public page; server refusals on a login-less endpoint)
read at: worktree /Users/mac/hr-app/.claude/worktrees/098b-joiner-page, branch slice/098b-joiner-page, built on origin/dev 0d420080.
Labels: PROVEN (I read it or counted it this session), INFERRED, NOT CHECKED.
---

# 098 wave B - impact analysis and strategy

## 0. Bad news first

1. **Nothing hard-blocks starting wave B.** Two open questions block *finishing* it: Q11 (the Aadhaar warning words, Surbhi or counsel) blocks the B4 copy; Q6 (DTC's real tick list) blocks the AC-41 phone-length measurement, which is a kill criterion. Detail in section 7.
2. **The page has 12.6 KB of room, not a lot.** `joining.html` is 35,381 bytes today (PROVEN, `wc -c`). The gate is 48 KB (OPS-26). The bar, the jump list, autosave, retry, the file shrink and the validation mirror all go in that room. If it does not fit, the cheapest cut is already named in the spec: the rights footer behind a link.
3. **A joiner with the old page open during the deploy will meet the new server.** Their page still sends `bringing`. The server will ignore it (spec 9.1 row 3, which says "UNVERIFIED" that Frappe drops an unknown argument) and refuse the Send for the missing document. They get the new refusal wording, not a crash, but this needs a real HTTP test (section 3, risk R2).
4. **Old rows with a "bring it" promise: how many is NOT CHECKED.** Counting needs production, and I did not go there. Effect in section 8.
5. **Not run:** no bench step, no test, no browser. This is analysis only.

## 1. What changed since the first 00 (6 Dec) - all PROVEN by git or by reading

| Then | Now |
|---|---|
| Wave A was a plan | Wave A is built and live on main (`origin/main` contains `release-2026-12-07`, tip 5ddf832c; checked with `git branch -a --contains`). Wave A's tip `360175ed` is an ancestor of this base. |
| `_sent_types` had 2 callers | 3 references in `joiner_public.py` (the def and 2 calls) plus 1 in `tests/fixtures_079.py` and 1 in `test_joiner_098_files.py`. It now takes the submission name (exact file identity). Wave B reads it; it does not change it. |
| Limits 40 and 20 | Built: `save_draft` 120, `upload_invite_file` 40 (`joiner_public.py` lines 370, 303 and 590; the `limit=40` at 303 and 590 is two different functions, I did not re-read which is which and the A notes say the table test covers it). Wave B adds no number. |
| The `end_the_sign_in` guard was a proposal | **Approved and built in wave A** as the ALV-590 guard (`joiner_invite.py:667`, the "ALV-590" comment at line 689; notes: commits 41eb01d7/5bf66cd4 and fix round 1). It logs and returns `False` instead of throwing. `user` is also at permlevel 2. Wave B does not touch it. |
| `joining.html` unchanged | Wave A changed it (second-contact labels, the photo sentence). `git diff 360175ed..HEAD` shows **no change to `joining.html`, `joiner_public.py` or `joiner_invite.py`** since wave A's tip; the only portal file that moved is `portal.js` (+585/-199 lines, other slices: 099 and others). So the joiner line numbers in 00 section 6 and in spec 9.1 are stale only because wave A moved them, not because anyone else did. |
| Line references in spec 9.1 (`:576`, `:625`, `:341`...) | **Do not use them.** Current places are in section 3. |
| `portal.js` hunks near the settings strings | The strings are at `portal.js` ~9976-9990 and ~10198-10205 now (read). Slice 099 and others changed the file by 784 lines; I rebase before every commit and read the hunks. |
| Work board | `/Users/mac/hr-app/.claude/work-in-progress.md` has one joiner row: ALV-318/319 (`joiner_invite.py`), from 5 Nov. Whether it is stale: NOT CHECKED. Nothing names 098 or `joining.html`. |

## 2. What wave B is, and the cost-ladder rung

| Piece | Rung | Why a cheaper rung was rejected |
|---|---|---|
| One scrolling page, the Send bar, the "Still needed" links, quiet saves, the file shrink, the leave prompt | **Customisation: one existing file** (`www/joining.html`) | No config makes four cards into one page. No new file, no dependency. |
| The hard stop (remove `bringing` as an answer) and the format checks (US-10, US-11) | **New server code in `joiner_public.py`**: edit `submit_invite`, `what_is_still_needed`, `open_invite`; one checking function | `Data.options` validation runs inside the draft save and would refuse a draft (SEC-9). Config rejected. |
| Refusal rewrites, one `help_line` string | Edit existing strings; one small function (four-case contact line, used by page and refusals) | Two copies would drift. |
| Settings words (5 strings), the Aadhaar warning | **Edit** `portal.js` strings | Words only. |
| Page tests (rewrite), one shared fixture, jsdom size/script-error test (OPS-44) | Edit tests; `scripts/run_dom_tests.js` already runs in `ci.yml` (line 260) | Reuse the runner. No Playwright. |

**Zero new DocTypes, endpoints, settings, jobs, flags, dependencies.** No change to `hooks.py`, `patches.txt`, any DocType JSON or any permission row. So **wave B has no migration and its rollback is the image alone** (07 line 655 says the same).

## 3. Functional reach

### 3.1 Callers, grepped this session (over `alvoraa_portal`, `hrms`, `scripts`; `.py .js .html`; node_modules excluded). PROVEN counts.

| Thing I change | Files and counts |
|---|---|
| `bringing` (word) | `joiner_public.py` 7, `joiner_invite.py` 1 (the export key `bringing_on_the_first_day`), `www/joining.html` 6, `tests/test_joiner_079.py` 2 |
| `bring_on_day_one` (column) | Submission JSON 3, controller 1 (`erase`), `joiner_invite.py` 1, `joiner_public.py` 4, `test_joiner_079.py` 2. **Kept as history; only the `joiner_public.py` reads/writes change.** |
| `BRING` / `data-bring` (page) | `joining.html` 8 and 2. No other file. |
| `promised` | `joiner_public.py` 5, `joining.html` 9, `test_joiner_078.py` 1; other hits (`held_day.py`, `portal.js`, 4 tests) are unrelated words (not read line by line: INFERRED unrelated). |
| `documents_done` | `joiner_public.py` 1, `joining.html` 2, `test_joiner_079.py` 1 |
| `what_is_still_needed` | `joiner_public.py` 2 (def and its one caller), `test_joiner_078.py` 1, `test_joiner_098_files.py` 2 |
| `submit_invite` | `joiner_public.py` 1, `joining.html` 1, tests: 078 x15, 079 x12, 098_pins x1, csrf_343 x1 |
| `open_invite` | `joiner_public.py` 1, `joining.py` 1, `joining.html` 2, tests: 078 x12, 079 x14, 098_pins x1, csrf_343 x1 |
| `save_draft` | `joiner_public.py` 1, `joining.html` 1, tests 078 x4, 079 x7, 098_files, 098_pins, csrf_343 |
| `one_page` | `joining.html` 1, `joining.py` 2, tests 078 x6, 079 x5, `fixtures_078` x2, 098_files x2, 082 x1, `test_bulk_fix_096_edges` x1. **A template flag, not "one page".** I will not rename it (00 section 10 item 1). |
| `help_line` | **0 hits. It does not exist yet.** It is new in wave B (spec assumption). |
| The "first day" words | `joiner_public.py` lines ~665, ~692, ~749 (refusals), `portal.js` ~9980-9990 and ~10203 (settings), `joining.html` (the 8 places of spec 9.1). |

**Cross-module reach:** `alvoraa_goals`, `alvox_compensation`, `hrms`, `erpnext`: no reference to any name above in `hrms` or `scripts` (the grep covered both; the only hits were in `alvoraa_portal`). Wave B reads no HRMS doctype. The joiner-to-employee link (`joiner_to_employee.py`) does not read `bring_on_day_one` (0 hits in that file). PROVEN.

### 3.2 Personas

| Persona | Effect of wave B |
|---|---|
| **Joiner** (no login, token link, a phone) | The whole change. One scrolling page, a Send bar that is always visible, quiet saves, "Still needed" links to the field, format errors named at Send, and **a required document can no longer be skipped**. Dead end (PRIV-6): a joiner who has no scan is told to ring HR, by name and number from `help_line`. Photos shrink in the browser. |
| **HR User** | Nothing changes on screen. HR sees fewer rows with "bring it" in future. If a joiner rings, HR cannot relax the tick (only System Manager can) - Q4, not built. |
| **HR Manager** | Same as HR User. Export still reports `bringing_on_the_first_day` (history). Settings page words change (5 strings). |
| **CXO** | No change. No company-level data moves. |

HRMS domains: onboarding only. Leaves, attendance, payroll, appraisals, org structure: not touched. PROVEN by the caller grep above.

## 4. Seven NFR dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **degrades slightly, bounded** | Page grows from 35.4 KB toward at most 48 KB. Gate: Fast 3G median at most 2.5 s (OPS-26/45). One save in flight, one follow-up with all values (OPS-15). Server: one check function at Send, no new query. Uploads get lighter (shrink to 1600 px) - a gain. |
| Security | **improves** | A required document is enforced by the server, not by a button; a crafted `bringing` stops being an answer (SEC-6). Format checks at Send only (SEC-9). No new endpoint (SEC-10). |
| Reliability | **improves, one new risk** | Retry ladder 5/15/30 s on saves, no auto-retry on 429, no auto-retry on uploads (OPS-16, 24). New risk R2: old page open across the deploy. |
| Scalability | **neutral** | No loops over headcount, no job. Per-joiner limits are unchanged from wave A. |
| Maintainability | **mixed** | Four screens become one: simpler flow, but one file grows and the format rules live twice (server and page). Mitigation: one shared fixture read by a Python test and a page test (AC-73). |
| Data integrity | **improves** | The page and the server stop disagreeing about "done" (`documents_done` and `what_is_still_needed` stop counting a promise). Drafts still store anything (SEC-9), so nothing is lost by a strict Send. |
| Compliance / privacy | **improves, one wording item open** | Required identity documents are actually collected (SEC-6); nothing new is collected (PRIV-1: the allow-list is untouched); no value in any log line (SEC-11). The Aadhaar warning must read as a warning, never as a control (PRIV-5) - wording Q11 is open. |

## 5. How each wave B item is met

I read the titles of SEC-1 to 12 and PRIV-1 to 7 in 01c, and the OPS titles in 07 (grep, this session). I did **not** re-read their full text this session; the spec's AC numbers are my working text. NOT CHECKED: SEC-9 to 12 and PRIV-1 to 7 in full.

| Item | Wave | How it will be met |
|---|---|---|
| SEC-6 hard stop | **B** | Server first: drop `bringing=None` from `submit_invite` (`joiner_public.py:464`), drop the write at ~485-495 and the `"bringing"` return at ~518; `what_is_still_needed` (~540-545) and `open_invite` `documents_done` (~349) stop counting `promised`. Page removes the third button and `BRING` in the same release. Test: a POST of `bringing` over HTTP with a required document missing is refused (this also settles the UNVERIFIED line in spec 9.1 row 3). The old test `test_joiner_079.py:617` is **rewritten, not weakened**: it asserts the opposite, and I list it in the notes. |
| SEC-7, 8 (file identity, replace) | A | Built. Wave B reads `_sent_types`; no change. |
| SEC-9 format at Send only | **B** | Checks inside `submit_invite` only. Not in `save_draft`, not as `options`. Test: a draft with a bad phone saves; Send refuses it. `ignore_validate` never passed. |
| SEC-10 no new surface, ALV-343 | **B** | The page keeps its CSRF call; `test_joining_csrf_343.py` (references `submit_invite`, `open_invite`, `save_draft`) stays green unchanged. The 48 KB test plus a "no new `fetch` target" pin. |
| SEC-11 no value in logs | **B** | Refusals name the field label, never the value. A test feeds a unique phone value and greps the error text and Error Log rows. |
| SEC-12 | **B (small)** | The 429 clause is withdrawn by security (notes: `field_app_limits` writes no security line). Nothing to build. The page shows the wait and stops retrying. |
| PRIV-1 no new data | **B** | No field added to the allow-list. Pin: the allow-list set equals today's. |
| PRIV-5 Aadhaar warning | **B**, words open | Warning text only; shown to everyone (the page already carries a slice 079 section 6d comment about it, `joining.html:210-222`). Wording: Q11. I will not invent it. |
| PRIV-6 no dead end | **B** | The bar's "Still needed" row names the document and gives `help_line` (HR's name and number, four cases). |
| PRIV-2/3/4/7 | A or untouched | Built or deliberately untouched in wave A. |
| OPS-15, 16, 24 | **B** | One save in flight, one dirty follow-up; 429 shows the wait and stops; one upload at a time, no auto-retry. |
| OPS-25 browser shrink | **B** | 1600 px, quality 82, photos only; if the browser cannot shrink, send as is. The brief's claim that shrink "moves CPU off the server" is corrected in 07 (row 8); I say "saves the joiner's data", not "saves server CPU". |
| OPS-26, 44, 45 | **B** | jsdom test loads the real `joining.html`, fails on any script error and on more than 48 KB, shown failing first. 5 cold runs on dev, Fast 3G, CPU 4x, reported as 07 words it. |
| OPS-27 | **B** | The page does not call `submit_invite` while its own check says something is outstanding; the server's `limit=10` an hour stays. |
| OPS-28, 29, 30 | release | Prove signals on dev; a named person runs the 14-day check (**Q12, Surbhi must name them**); no alarm is built, one ticket instead. |
| OPS-14, 17-23, 31-43, 46, 48-57 | A / release | Built or run in wave A's release. For wave B's own release I reuse the same four-way landing proof (OPS-31/50) and the asset check (OPS-55, a `portal.js` and `joining.html` change). |

## 6. Proposed approach, and its main trade-off

Order (server first, because it is where the control is; each step: test first, seen failing for the right reason, commit before any break-test):

- **B1. Measure before building.** Skeleton page with DTC-shaped tick list on a real phone (AC-41, four screens) and 48 KB (AC-139). Stop and tell Surbhi if either fails.
- **B2. Server.** `submit_invite` hard stop and format checks; `what_is_still_needed`, `open_invite`; refusal rewrites; `help_line`. Tests AC-62 to 72, 81 to 91.
- **B3. Page.** One scrolling page, bar, jump links, muted Send with `aria-disabled`, autosave and retry, leave prompt, file hold and swap, browser shrink. One shared phone/format fixture.
- **B4. Settings words** (five strings in `portal.js`) and the Aadhaar warning.
- **B5. Rewrite the page tests that assert the old four screens**: `test_joiner_078.py` (ids `j1` to `j4`, "Skip this"), `test_joiner_079.py:617`, the `one_page` refusal render at `test_joiner_079.py` ~1465. Each is rewritten to assert the new behaviour, and I list every changed assertion by name in the notes. None is deleted without a replacement.
- **B6. Review and release readiness.** Stop for Surbhi.

**Main trade-off.** The server stops accepting a promise and the page stops offering it **in one release, with no flag**. That is the only way to make the stop real (a flag would keep the hole open on a tenant that does not flip it), and it is the cheaper option. The price is R2: a tab opened before the deploy holds the old page, and its Send will be refused with the new wording. Mitigation: the refusal says what to do (reload, send the document, or ring HR). Cheaper alternative rejected: keep `bringing` accepted server-side for a while; that is a backward-compatibility shim and it leaves SEC-6 unmet.

Second, smaller trade-off: the format rules exist in Python and in the page. The page copy is a convenience, the server is the control (OPS-27); a shared fixture makes drift fail a test.

## 7. Open questions: which block wave B

| Q | Blocks wave B? |
|---|---|
| Q1 | Closed (5). |
| **Q2** non-landline for mobile only | **Blocks the phone fixture** (B2 tests, B3 mirror). My reading is in the spec; one yes from Surbhi, or I use it and mark `[ASSUMPTION]`. Recommend: take the default, mark it. |
| **Q3** relabel "Second contact", "Must send" | **Part blocks.** The second-contact label shipped in wave A; "Must send" is **not** in the code (0 hits in `joining.html`, `joiner_public.py`, `portal.js`). Four strings wait on her yes. Not a start-blocker. |
| Q4 who relaxes a tick | No. Follow-up, not this build. |
| Q5 AC-29 (HR User saves prefilled Employee at DTC) | **No for wave B.** Wave A item; still unchecked (empty result, not a pass). |
| **Q6** DTC's tick list | **Blocks AC-41** (a kill criterion). Needs DTC's list, read-only. I will measure with the spec's worst-case list and say so until she supplies it. |
| Q7 | No. |
| Q8 count of "bring it" rows | No for build. NOT CHECKED (needs production). Affects fixture realism only. Section 8. |
| Q9 Employee `options: "Phone"` vs the form's rule (AC-126) | **Soft block.** If Employee refuses a number the page accepted, HR's link fails later. It is readable in Frappe source on my own stack; I will read it in B2 before writing the phone rule. AC-126 is also not done in wave A. |
| Q10 "soft copy only" true for every tenant | No: wave A shipped the sentence (AC-149). Confirming it is hers. |
| **Q11** Aadhaar warning words | **Blocks the B4 copy only.** |
| **Q12** owner of the 14-day pilot check | **Blocks the release (M3), not the build.** |
| Q13 jsdom or Playwright | No. Recommend jsdom (`ci.yml:260` already runs `scripts/run_dom_tests.js`). |
| Q14 Frappe behaviours | Partly settled: field-level reset proven by ALV-590 tests; file-name suffix proven. **Still open: "unknown request arguments are dropped" (AC-84).** I prove it in B2 over real HTTP. |
| Q15 | Done in wave A. |
| Q16 ask 7 | No. Not in the build. |

## 8. Old rows that hold a "bring it" promise (Q8, DTC has the feature on)

Count: **NOT CHECKED.** Counting needs production data and I did not go there. Surbhi can give me a read-only count on a copy, or decline; nothing depends on it.

Effect, reasoned from the code I read (INFERRED, because no row was looked at):

- **Submitted rows (status past Draft):** nothing changes. The promise stays in the column. Export still prints it as `bringing_on_the_first_day`; erase still clears it. The HR form hides the field unless it holds a value (wave A built the `depends_on`).
- **Rows not yet sent, with a promise and no file:** this is the group that is hurt. Today `what_is_still_needed` counts the promise as done. After wave B it does not, so the next time that joiner opens the link they are shown the document as "Still needed" and Send is refused until they send it. That is the intended hard stop, but for a person who already said "I will bring it" it is a change of rule mid-way. They are not stranded: the bar tells them to ring HR with the named contact. A tick HR wants to waive can only be relaxed by a System Manager (Q4).
- **The legacy thank-you line "Bring on your first day: ..."** is kept for rows that were already sent, fed by `promised` (spec 9.1 row 6/7).
- **No data migration.** No row is edited, deleted or backfilled. If Surbhi wants those joiners warned, that is an HR message, not code.

## 9. Parallel-work check

- **Incoming:** `git fetch origin dev` this session; the worktree base is `0d420080`. 26 commits sit between wave A's tip `360175ed` and base; the joiner files are unchanged in that range (`git diff --stat`, PROVEN). I read the stat, not every hunk of the 784-line `portal.js` change (slice 099 and others). I will read the hunks near the settings strings when I rebase.
- **Files I will change:** `www/joining.html`, `joiner_public.py`, `public/js/ess/portal.js` (settings strings only), and tests (`test_joiner_078.py`, `test_joiner_079.py`, a new wave B test file, a shared fixture). **Hot file:** `portal.js` - one edit session, rebase before each commit, stage by path.
- **Not touched:** `hooks.py`, `patches.txt`, any DocType JSON, `joiner_invite.py`, `joiner_to_employee.py`, `employee_photo.py`.
- **Another developer in the joiner files:** the board's one row (ALV-318/319) is from 5 Nov; NOT CHECKED whether it is dead. **Question for Surbhi: is anyone else in `joining.html` or `joiner_public.py`?**

## 10. Consequences nobody asked about

1. **Release notes must say wave B has no migration and rolls back by image only**, and that a rollback brings the "bring it" button back with the old page (it would work again, since the old server accepts it).
2. **Assets:** `joining.html` is served from the image (a template), but `portal.js` is in the volume's assets. After the deploy compare the served `portal.js` hash and `assets.json` (OPS-55); no hand `docker cp`.
3. **The same words live on the Settings page** (5 strings) and in `_()` refusals; a missing translation falls back to English. Hindi is not used by any user today (memory note ALV-462), so no translation work is proposed.
4. **Stale `S`/`LABELS` strings in the page** (`S.bring`, `S.bringing`, `S.summary_bring`, `S.bring_list`, `S.still_works`) are removed with their buttons. The size gate would otherwise carry dead text.
5. **DTC has the feature on and a joiner may be mid-form on release night.** I propose the release goes at the usual night window and the first watched joiner is the pilot (OPS-29).

## 11. Subtract pass

Removed from my own plan: a feature flag for the hard stop; a server shim that still accepts `bringing`; a new `Custom Field`, setting or log row; any rename of `one_page`; a reconciliation of `promised` into a new column; a Playwright runner; a migration for old promise rows; a separate "waive this document" control (Q4, not built). **Kept because the requirement needs them:** the single `help_line` string, the shared fixture, the 48 KB test, the rewritten (not deleted) old assertions. If the diff has to shrink, the first things I would drop are the legacy thank-you line for already-sent rows and the page's format mirror (leaving server-only checks), each one condition or one block.

## 12. What I need from Surbhi

| # | Decision | My recommendation |
|---|---|---|
| 1 | Approve the strategy in section 6 (hard stop and page in one release, no flag) | Yes |
| 2 | Q2 (phone rule): take my reading? | Yes, marked as an assumption |
| 3 | Q3: confirm the four strings, "Must send" included | Yes |
| 4 | Q6: DTC's tick list (read-only), or accept my worst-case list for AC-41 | Give the list |
| 5 | Q11: Aadhaar warning words | Hers or counsel's; I will not write it |
| 6 | Q12: name the 14-day pilot checker | Hers |
| 7 | Is anyone else in the joiner files? | Tell me |
| 8 | Q8: a read-only count of "bring it" rows on a DTC copy, or decline | Optional |

## 13. What I did not check

The count of promise rows anywhere; DTC's tick list; any real phone or 3G timing; any browser; the full text of SEC-9 to 12 and PRIV-1 to 7 and OPS-14 to 57 (titles only); whether the board's ALV-318 row is live; Q9 (Employee phone options); Q14 item 2 (unknown arguments dropped) on this Frappe; whether the three `limit=` decorators at 303/590 map as the notes say. No test, bench step, build or deploy was run. Nothing was changed except this file.
