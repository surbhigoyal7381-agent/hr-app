# 180 - Security and privacy review (`/slice-build` step 5)

Date: 16 Dec 2026 · Reviewer: `hrms-security-privacy-engineer` · Tier: 2 build with a separate security review (Surbhi, 15 Dec, OQ-2)
Read: worktree `.claude/worktrees/180-manager-phone-actions`, branch `slice/180-manager-phone-actions`, head **`d28770b61`**, diff `git diff f16977dbc..d28770b61` (base `origin/dev` f16977dbc). `origin/dev` is now `e33b3f6dc` (one loans test file, ALV-684, untouched by this slice): rebase before any push.
**Static review only. I started no container and ran no test.** Everything labelled "ran" comes from `04-test-report.md` (test engineer, stack `a180.local`, 16 Dec), not from me.
Labels: **proven** = I read the line at `d28770b61` · **from 04** = the test engineer ran it; I read the report, not the output · **inferred** · **not checked**.

> **The builder must not approve its own requirements.** I wrote `01c`. The technofunctional reviewer should read SEC-1 to SEC-5 against the diff as a second pair of eyes.

## Verdict: **PASS. No Blocker, no Major.** Two Minor items (P3, P4), neither blocks the release.

## 1. Requirements

| Item | State | Mechanism in the diff (proven) | Test (from 04) |
|---|---|---|---|
| **SEC-1** card only for a direct, Active report, by id | **Met** | `gcView` returns null (draws nothing) unless `d.show === true` and `gcFind` finds this id in `rows` or `not_in` (`portal.js` ~18845, ~18905). The scorecard host `#sc-grooming` is built only when `gcState.emp === emp.name` (`renderScorecard`). The server list is unchanged: `today()` filters `reports_to = me, status Active` (`grooming.py:1224`) and `_active_employee` refuses a leaver | `test_grooming_card_180.py` AC-38 tests (direct only, leaver, no manager, other manager); JS AC-26/38. Broken by the engineer (bare-name, id-less card, loosened `show`) |
| **SEC-2** server still refuses | **Met** | `grooming.py` diff is the one `not_in.append` line. The card calls only the existing `today`, `undo`, and `mark`/`raise_with_hr` through `gmOpen`. No new `@frappe.whitelist`, `allow_guest` or `ignore_permissions` in non-test code (grep of added lines: the only hits are in test files). `ignore_permissions` in `grooming.py`: 1 hit, the docstring at line 20; ceiling 0 (`test_portal_security_010.py:897`) | `test_grooming_066` 65 OK, `test_grooming_cap_066` 42 OK, `test_portal_security_010` OK. I did not name the R6/R7/R8/R10/R12 tests one by one (AC-42 asks the review to): **not checked by me** |
| **SEC-3** `not_in` carries the id; no name matching | **Met** | `grooming.py:1254` now sends `{"employee", "employee_name"}`. `gcFind` matches `x.employee === emp` only, and skips any entry that is not an object, so an old server's bare-name list draws **no** card (fail closed; answers OQ-8 the safe way). Names are used for display only (`gcFirst`) | PY and JS two-"Rohit Khan" tests; `test_grooming_066.py:819-820` updated to the new shape |
| **SEC-4** late reply never paints the wrong person | **Met** | `gcLoad.live()` needs `gcState === g` and the newest `seq`; the 15-second `e.late` answer goes through the same `live()`. `gcPaint` also checks `host.data-emp === g.emp`. Mark, Undo and Raise take the id or mark name from the open card's own reply (`gcHit`); a sheet carries `tok` and only reloads its own card. Leaving the scorecard runs `gcDrop` (`switchPanel`). A late scorecard reply for person A after B was opened builds no host, because `emp.name !== gcState.emp` | JS late-reply test; broken by the engineer |
| **SEC-5** everything escaped, including `drT` arguments | **Met** | `esc` escapes `& < > "` (`portal.js:303-308`), so the `aria-label="..."` attributes cannot be broken out of. `gcT` escapes every argument before `drT`. The three direct `drT(..., args)` calls pass already-escaped values (`gcMonthLine`, the load-failed and loading lines). The undo flash passes a raw first name but is written with `textContent`. `m.reason`, `m.by`, `why_not`, `raisedOn`, `raiseSpoken` go through `esc`/`gcT`. Find a person uses `textContent` only; its no-match line is `esc`'d. Review blocks reuse 066's `gmReview` (`gpEsc`/`gmName`) | JS AC-41: `<img onerror>` name and `<b>` Other reason in the mine, can-mark, not-clocked-in and refusal states; broken by the engineer |
| **PRIV-1** reply grows by one field, no money | **Met** | The only reply change is the id in `not_in`. The card forces `viewer: "manager"` into `gmReview`, so an HR viewer who is also the manager sees no rupee figure on the card | PY key-set test; `₹` absent |
| **PRIV-2** one person at a time, after the manager picks them | **Met** | `#gm-today` removed from `policies.html`; the old `gmToday`/`gmCard`/`gmRow` paths are gone (04: AC-52 grep). `today` is called only from `gcLoad`, which only `gcOpen` (scorecard open) and retry/reload start. `tvFind` reads tiles and calls nothing | JS: no `today` on Whole team, Team View draw, typing, or employee load (the last three broken by the test engineer) |
| **PRIV-3** person still told; Undo is a recorded cancel | **Met** | Same `mark`/`undo` endpoints and controller; nothing in the server rules changed | PY mark/undo notice tests (not break-tested: existing 066 behaviour) |
| **PRIV-4** nothing stored, nothing in the URL | **Met** | No `localStorage`, `sessionStorage`, IndexedDB, `caches`, `pushState`/`replaceState` or `document.title` in added lines (grep). The hash is `#scorecard`, never the employee id (`switchPanel`). The search box has `autocomplete="off"` and is emptied on every draw. State lives in `gcState` and is dropped by `gcDrop` | JS storage/history/title/URL spies (the spy was fixed so it can fail). Cache-Control header: the engineer's curl only, **not checked by me or 04** |
| **PRIV-5** no personal data in logs or console | **Met** | No `console.*`, `log_error` or `logger(` in added non-test lines (grep) | JS console spy |

## 2. Findings

| # | Rank / urgency | Finding |
|---|---|---|
| F1 | Minor · P3 | **The escaping test does not cover two states that show another person's typed text.** The "Marked by {0} (HR)" state (the marker's name, `m.by`) and the "Raised with HR" state are not in AC-41's states. The code escapes both (proven: `gcT` and `esc`), so there is no exposure today. But a later edit that swaps `gcT` for `drT` there would pass every test. Fix: add the evil name as `m.by` to the AC-41 test. Owner: test automation engineer. Temporary debt. |
| F2 | Minor · P4 | **The undo flash is safe only because it is written with `textContent`.** `gcUndo` puts a raw first name into `drT`; `gcPaint` writes `g.flash` with `textContent`. If someone later moves the flash into `innerHTML`, a name with markup runs. A one-line comment at `g.flash = ...` would warn the next person. Acceptable simplification. |

No Blocker, so no P0/P1.

## 3. The focus points asked for

- **Who sees the employee id now:** the same direct manager who already received the name for the same people. The id is not shown on screen. Proven (`grooming.py:1222-1254`).
- **`ignore_permissions` ceiling 0:** held (docstring only). Proven by grep; the gate test passed (from 04).
- **No name fallback:** proven (`gcFind`).
- **Employee persona sees nothing new:** the Find box shows only when there is a team; `today` is not called on load (JS test broken and restored by 04). The neutral nav-badge colour and the phone `.btn` wrap reach everyone but carry no data.

## 4. Compliance check

| Obligation | Slice effect | Checked |
|---|---|---|
| DPDP s.8(5), Rule 6 (safeguards) | No widening; the screen shows less than before (Whole team list gone) | Source dates as in 01c (15 Dec 2026); not re-checked today (under 90 days) |
| DPDP s.8(3) (accuracy for a decision) | Mark by id only: SEC-3, SEC-4 met | as above |
| Code on Wages s.18 | No rule changed (`_decide` untouched) | Baseline row 4 Dec 2026 |

## 5. What I could not verify

- I ran nothing. All test results are from `04-test-report.md`.
- The `Cache-Control` header on `grooming.today` (needs a logged-in session on a bench).
- Whether a real screen reader, or an old tab against the new server (EC-15), behaves as the DOM tests say.
- Whether production's `security.log` now records refusals (ALV-391; needs a read-only look at the live file, Surbhi's word).

## 6. Residual risk

| Risk | Kind | Owner | Accepted |
|---|---|---|---|
| The whole team's grooming state reaches the browser to draw one card | Intentional trade-off | Surbhi | **Accepted 15 Dec 2026** (02, OQ-3) |
| No alert when one manager marks many people in a day | Acceptable simplification | Surbhi (01c Q3) | Open |
| Production security log not confirmed working | Temporary debt (ALV-391) | Surbhi / DevOps | Open |
| F1 test gap | Temporary debt (removed by one more AC-41 case) | Test automation engineer | Open |

## Subtract pass

Removed from my draft: a finding about rupee figures for an HR viewer kept in page memory (HR is entitled to them, and the card never draws them, so it is not a finding), and a note about a scorecard race that exists before this slice and shows no grooming data. Nothing else to remove.
