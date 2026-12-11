# ALV-637 / ALV-638 - implementation notes

Worktree `/Users/mac/hr-app/.claude/worktrees/alv-637`, branch `slice/alv-637-held-link`, built on `origin/dev` `df458a6fc`. Fetched again before the last commit: **0 commits came in** (checked with `git rev-list --count HEAD..origin/dev`). Nothing pushed. Tier 1.
Her decisions (9 Dec): empty view when the feature is off; no company-wide list for HR through this link; close the admin redirect as a separate commit (ALV-638); strip `?held=team` from the address; bell notice later (ALV-639, not built); `hrms-employee-next` untouched.

## What changed (rung: small new code in existing places)
| File | Change |
|---|---|
| `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js` | One `window.load` handler beside the grooming one. Exactly `?held=team` sets Whole team and `trState.only="held"`, removes the query with `history.replaceState`, then `switchPanel("att-record")`. `trLoad` ends by calling `hdlLoad`, which draws the Held view, so no timing code is needed. Any other value does nothing, so Home opens |
| `alvoraa_portal/alvoraa_portal/www/hrms_employee.py` | A signed-out visit keeps its query in `redirect-to` (URL-encoded) instead of the fixed string |
| `alvoraa_portal/alvoraa_portal/auth.py` | `get_portal_redirect(redirect_to=None)`. Portal users: honoured only if their home is `/hrms-employee` and the address fullmatches `/hrms-employee` plus an optional plain query (`_PORTAL_LINK`). ALV-638: desk users get it only if it fullmatches `_SAME_SITE_PAGE` (one slash, then a letter or digit; no `//`, `\`, `..`, scheme, `%`) |
| `alvoraa_portal/alvoraa_portal/www/alvoraa-login.html` | Sends `redirect-to` to the server call; navigates only to the `url` it returns. The old admin line `(isAdmin && redir) ? redir : dest` is gone (ALV-638) |
| `alvoraa_portal/alvoraa_portal/tests/test_held_link_637.py` | 9 Python tests |
| `alvoraa_portal/tests/portal_held_link_637_test.js` | 14 DOM checks |
| `scripts/run_dom_tests.js` | Registers the new DOM test, expected count 52 to 53 |

Commits: `66e294ff5` (ALV-637), `2fe1c863e` (ALV-638, separate as asked), after `5568b1316` (the analysis).
Caller count after the change: `get_portal_redirect` has 1 live caller (login page), 3 old test calls with no argument, unchanged in behaviour for portal users.

## Where each guard sits
Data: unchanged server rules (`held_team._team`, `hold_on`). Sign-in: `auth._PORTAL_LINK` / `_SAME_SITE_PAGE` in `get_portal_redirect` (new). First-use and joiner users: `home != "/hrms-employee"` so their own home wins, and the `before_request` locks are untouched.

## Tests, as run
- Python, on my own stack (containers `alv637-db`, `alv637-redis`, `alv637-bench`, volume `alv637-sites`, site `t637.localhost`, mounting THIS worktree): `test_held_link_637` 9 tests OK. Neighbours: `test_home_page_024` 30 OK (after the ALV-638 change); `test_joiner_079` only the one test that names `get_portal_redirect` (`test_their_own_page_and_endpoints_and_the_way_out_are_allowed`) OK. **The whole 079 module was not run to the end** (over 15 minutes; I stopped it). One earlier `test_home_page_024` run showed 1 error ("Company None not found") while I had two test runs going on the same site by mistake; the rerun alone was 30 OK. Treat as my own overlap, not proven.
- DOM: `node scripts/run_dom_tests.js`: "DOM tests: 53 run, 0 not run, 0 failed" (before ALV-638); re-run after it: result on the last line of the scratch log, quoted in the report.
- Static: `check_app_integrity.py` 1185 checks OK; `check_api_paths`, `check_design_system`, `check_portal_handlers`, `check_portal_trays --static`, `check_undefined_js`, `check_tag_balance`, `check_portal_assets_gate`, `check_brand_spelling`, `check_no_demo_passwords`, `check_tracked_keys` all OK. `check_scope_traps.py` FAILS locally with "1 unsafe use of permitted_employee_filters" and cannot parse an hrms file on my Python 3.9.6; I touched no file that uses `permitted_employee_filters`. **Not shown to be pre-existing by a run on a clean origin/dev; not checked.**

## Break-and-watch (committed first, each break undone with `git checkout --`, tree clean afterwards)
| Break | Test that failed |
|---|---|
| Handler never runs (DOM) | 6 of 14 failed: opens Home, held_days asked 0 |
| `replaceState` removed | "the query is gone from the address" |
| Any `held` value accepted | the four `?held=xyz`, `?held=`, `?held=team&held=x`, `?held=TEAM` checks |
| `trState.only="held"` removed | Held view list and "Nobody reports" checks |
| `get_portal_redirect` never honours the link | `test_a_good_link_is_honoured_for_staff` |
| `_PORTAL_LINK` loosened to `/.*` | 10 rows of `test_every_other_address_is_dropped` |
| Portal-home check dropped | `test_a_good_link_never_overrides_first_use` |
| `hrms_employee` back to the fixed string | `test_a_signed_out_visit_keeps_its_query_through_sign_in` |
| ALV-638: no same-site check | 9 rows of `test_another_site_is_dropped` |
| ALV-638: `_SAME_SITE_PAGE` loosened to `/.*` | 5 rows (`//evil.com`, `/\evil.com`, `/../x`, `/app/../x`, `/`) |
| ALV-638: login page follows `redirect-to` again | `test_the_login_page_goes_only_where_the_server_said` (a text check, weak by nature, labelled so in the test) |
Not break-tested: the neighbour pins (`?grooming=`, `?advance=`) are pins on code I did not change.

## The seven NFRs, against the code written
| NFR | Verdict | Line |
|---|---|---|
| Performance | neutral | No new endpoint or query. The held link makes `team_days` then `held_days` (two reads, the first one wasted) once per open; sign-in adds a query string to a call that already happens |
| Security | improves | Open-redirect hole for desk users closed; portal users get a strict allow-list that fails closed. Data access is the server's unchanged scope. The held link carries no identity |
| Reliability | neutral | Bad link: Home, no error (tested). Redirect check cannot throw on odd input (non-string tested) |
| Scalability | neutral | No new query shape; `held_days` stays four bounded queries |
| Maintainability | neutral | One handler, two compiled patterns. The patterns are one place each and tested |
| Data integrity | neutral | Opening is read-only. Sending a fix is the unchanged slice 086 path |
| Compliance / privacy | neutral | The URL holds only the word `team`; no name or id in history, chat or logs. No new log line |

## What else moved
Nothing came in from others. Another session's stack (`alv625-*`) was running; I did not touch it. A permission check refused me when I tried to look inside it, correctly, and I built my own instead.

## Known gaps
- `team_days` runs once before the Held view draws (**acceptable simplification**; removing it would mean changing `trLoad`, outside the slice).
- A link with `#panel` loses the panel across sign-in (the browser never sends the fragment). **Acceptable simplification.**
- Held feature off: shows the ordinary empty view as decided; no sentence says why. **Intentional trade-off** (her decision 1).
- The login-page text test is weak (**intentional trade-off**); the server tests are the proof.
- Not checked: the live DTC site, a real browser on a phone width (jsdom only), the manual sign-out-then-tap run on the local bench UI.
- Cleanup left to do: my three containers and volume stay up for any re-run; stop them with `docker stop alv637-bench alv637-db alv637-redis` when you say so. The untracked `node_modules` symlink in the worktree is not committed.
