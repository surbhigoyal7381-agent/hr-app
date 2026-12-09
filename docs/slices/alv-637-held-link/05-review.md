# ALV-637 / ALV-638 - senior review (step 5)

**Verdict: SHIP** - ready to present for the push-to-dev decision. No blocker or major. The redirect check sits on the server, rejects every hostile form I tried, and every existing sign-in path lands where it did before. This is not permission to push.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv-637`, branch `slice/alv-637-held-link`. Diff `df458a6fc..cc383969e` (4 commits). While I was reviewing, `0afa1cdfd` arrived on top: the security review (`06-security-review.md`). It is docs only; I read its file list, not its content, so as not to repeat its work. Tests ran on the engineer's own stack `alv637-bench`, site `t637.localhost`. I checked that it mounts this worktree (`docker inspect`; `_SAME_SITE_PAGE` found in the mounted `auth.py`).

**What I ran myself (proven)**
- `bench run-tests --module alvoraa_portal.tests.test_held_link_637` gave **9 tests OK** in 15.5 s.
- `node alvoraa_portal/tests/portal_held_link_637_test.js .../hrms-employee.html` gave **14 passed, 0 failed**. The Jinja `SyntaxError` in its output is the page template, which jsdom cannot read. It is not a failure.
- A Python probe of both patterns with 34 crafted strings. Results are in the table below.

**Not run by me:** `test_home_page_024`, `test_joiner_079`, the full DOM runner, a real browser, the live DTC site. The engineer reports 30 OK for 024 and one 079 test OK. **I have not checked those figures.**

## Blockers / Majors
None.

## Minors
1. **P3. A desk user's link back after sign-in is now narrower than before.** This is an **acceptable simplification**.
   - *What happens:* a desk user (no Employee record) arrives at `/alvoraa-login?redirect-to=` with a path that contains `.`, `%`, a space, `@` or `:`. One example is `/app/query-report/Monthly Attendance Sheet` after decoding. `_SAME_SITE_PAGE` (`auth.py:994`) rejects it, so they land on `/app`. Before ALV-638 they went to that page.
   - *Why it does not matter much:* every page of ours that sends people to sign in sends a plain path. These are `/alvoraa-admin`, `/vendor-portal`, `/driver-portal`, `/goals-portal` and `/hrms-employee-next`; I grepped them and all pass or are not affected. Frappe's own `/login` redirect drops the query anyway: in `path_resolver.resolve_redirect`, a string target has no `forward_query_parameters`. So only a hand-typed link is affected, and the check fails safe.
   - *Fix:* none needed now. Widen it only if an operator asks.
2. **P4. The link skips `mayOpenPanel`.** The handler is at `portal.js:18123-18133`.
   - *What happens:* a person whose Attendance nav item is hidden still gets the Attendance panel opened by `?held=team`.
   - *Why it is minor:* the `?grooming=` and `?advance=` handlers already do the same, and the panel HTML is in the page for everybody anyway (`portal.js:4786`). The data is still the server's to give: `held_days` uses `_team()`, which returns direct reports only (`held_team.py:64-68`). Proven by reading.
   - *Fix:* none needed. Recorded for consistency.

## Open-redirect check (proven by my own probe, and by reading `auth.py:1015-1022`)
**Who decides the destination: the server.**
- The login page sends `redirect-to` to `get_portal_redirect` and goes only to the `url` that comes back (`alvoraa-login.html:752-760`).
- The old line `(isAdmin && redir) ? redir : dest` is gone.

| Input | Portal user | Desk user |
|---|---|---|
| `//evil.com`, `/\evil.com`, `javascript:alert(1)` | refused | refused |
| `/hrms-employee@evil.com`, `/hrms-employee/../app`, `/app/..`, `/x/../..` | refused | refused |
| `%2F%2Fevil.com`, `/%2F%2Fevil.com`, `%5Cevil.com` (and the decoded forms) | refused | refused |
| `/hrms-employee\n`, `\r\nSet-Cookie:` | refused (`fullmatch`) | refused |
| 200-char query / 201-char query | allowed / refused | allowed / refused |
| `/hrms-employee?x=<script>` | refused | refused |
| `/app` | refused, so home | allowed (same site) |
| a non-Latin digit, a NUL byte, `#fragment` | refused | refused |
| `/api/method/logout` | refused | allowed: same site, a GET with no harm. No dotted method name can pass, because `.` is not allowed in the path part |

`hrms_employee.py:16-18` quotes the query with `safe=""`, so a CR or LF cannot reach the `Location` header. Proven by reading.

## Callers and sign-in paths (proven by reading `auth.py:35-88,1008-1022` and grep)
- `get_portal_redirect` has one live caller, the login page. There are 3 test calls with no argument, which behave as before.
- The joiner lock matches `request.path` (`auth.py:635`), so the new query string does not break the joiner's or the first-use person's sign-in.

| Who | Before | After |
|---|---|---|
| Joiner | `/joining` | same (home ≠ `/hrms-employee`) |
| First-use password | `/update-password` | same (test `test_a_good_link_never_overrides_first_use`) |
| Vendor / driver | their portal | same |
| Staff, no or a bad `redirect-to` | `/hrms-employee` | same |
| Staff with the held link | `/hrms-employee` (link lost) | `/hrms-employee?held=team` |
| Desk user | wherever `redirect-to` said, with no check | the same page on this site only, else `/app` |

## The portal.js handler (proven by reading, plus the DOM run)
- **ALV-288 routing race.** `switchPanel` sets `_panelNow` and writes `#att-record`. That covers both orders:
  - If the start-up route check (`routeWhenReady`) runs after the load handler, `want === _panelNow` and it does nothing (`portal.js:4808`).
  - If it runs first, the address has no hash, so it shows Home, and then the load handler opens the Held view.
  - The `hashchange` caused by our own address write is also a no-op.
- **`?grooming=`** is a separate handler; the DOM pin passes. **Slice 096:** `trState.only` is set to `"held"`, not `"bulk"`, so `bkLoad` is not reached.
- **Back:** `replaceState` turns the entry into `/hrms-employee`, and then the hash write adds `#att-record`. Back goes to Home, not to the link again.
- **Non-manager or HR with no reports:** `team_days` returns `nobody` (`attendance_correction.py:2414`) and `held_days` returns `nobody`. The person sees "Nobody reports to you". That is the agreed decision.
- **Zero held days, or the feature off:** the ordinary empty view (DOM test "off").

## Tests: do they fail for the right reason? (spot-checked by reading)
- `test_a_signed_out_visit_keeps_its_query_through_sign_in`: with the old fixed string, `redirect-to` would be `/hrms-employee`, not `GOOD`, so the test fails. This is real.
- `test_a_good_link_never_overrides_first_use`: it asserts `/update-password` by name. If the home check were dropped, the regex would pass `GOOD` and the test would fail. It cannot pass hollow, because a broken fixture would also fail it.
- The login-page text test is weak, and it says so itself. The server tests are the real proof.
- I did not break and restore anything myself (no source edits allowed). I accept the engineer's table of 11 breaks as consistent with what I read.

## AC / decision verification
| Decision (user, 9 Dec) | Status | Evidence |
|---|---|---|
| One link opens the team's held days | met | DOM: att-record, `held_days` called once, row drawn |
| Works when signed out | met (server half) | Python test + `hrms_employee.py`. Not checked in a real browser |
| Feature off: normal empty view | met | DOM "off" |
| HR/CXO with no reports: no company-wide list | met | `held_team.py:64-68` |
| ALV-638 admin open redirect closed, separate commit | met | `2fe1c863e` |
| `?held=team` stripped from the address | met | DOM address check |
| No bell notice; `hrms-employee-next` untouched | met | diff touches neither |

## NFRs, analysis vs code
The 7 dimensions match the impact analysis: performance neutral (one wasted `team_days` read, already declared), security improves, the others neutral. I found no dimension that degraded.
**Compliance:** the URL carries the word `team` only, and there is no new log line. Discharged by structure.

## What to delete
Nothing. The small query part allowed in `_SAME_SITE_PAGE` is not needed by any of our producers today. It is too small to be worth a change.

## Done well
- The destination is decided on the server and tested there, not in the page.
- The portal user's own home must be `/hrms-employee` before a link is honoured, so the joiner and first-use guards cannot be skipped.
- `fullmatch` instead of `match`/`$` closes the trailing-newline trick.

## Confidence
- **Proven:** the redirect logic, the 9 Python tests, the 14 DOM checks.
- **Not checked:**
  - a real phone browser doing sign-out, tap, sign-in. This is the first thing to try on dev.
  - the live DTC held switch.
  - the 024 and 079 neighbour figures.
  - whether the local `check_scope_traps.py` failure exists on clean `origin/dev`. *Inferred* unrelated, because the diff does not touch `permitted_employee_filters`.

Subtract pass: I removed a nit about combined `?advance=…&held=team` links, which nothing sends.
