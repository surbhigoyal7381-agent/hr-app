# ALV-637 - one link that opens a manager's held days: impact analysis and strategy

Worktree: `/Users/mac/hr-app/.claude/worktrees/alv-637`, branch `slice/alv-637-held-link`, built on `origin/dev` SHA `df458a6fc`.
Risk tier: **1** (a sign-in redirect is a security surface; the screen shows attendance of named people). Analysis only. No source file changed.
Labels: **proven** = I read it in this worktree this session. **inferred** = reasoned from what I read. **not checked** = not looked at.

## 1. The need
Managers get held days as downloads and fix them outside the system. They should review and fix them in the portal, from one shared URL that opens their team's held days.

## 2. What the code does today (all proven, file:line on this SHA)
`P` = `alvoraa_portal/alvoraa_portal/public/js/ess/portal.js`.

- The Held view exists. `hdlLoad` (P:19412) calls `alvoraa_portal.held_team.held_days`; `trSet("only","held")` (P:18931-18934) calls `hdlLoad`; `hdlRender` (P:19431) draws it, and shows "Nobody reports to you..." when `d.nobody` (P:19436). `bkHeld` (P:19927) is slice 096's second way in.
- "Whole team" is `acState.team = true` (`acPick`, P:5688-5690). `acLoad` (P:5714-5731) takes the team branch, shows `#ac-team` and calls `trOpen`. `acOpen` (P:5665) sets year/month and calls `acLoad`.
- The panel address `#att-record` is restored by `routeFromAddress` (P:4806), gated by `mayOpenPanel` (P:4798) which asks whether the nav item is shown. Person and filter are not in the address, on purpose.
- Query-string deep links already exist and run on `window.load`, then call `switchPanel` directly (no `mayOpenPanel`): `?advance=` (P:18096-18101) and `?grooming=&who=` (P:18107-18118). The new link copies this shape.
- **The server already decides whose days.** `held_team.held_days` (held_team.py:59) uses `_team()` (held_team.py:42): the caller's own Employee and their *direct* reports only, and only if `ac.manager_on_behalf_on()` is on (unset means on, attendance_correction.py:1573). No Employee, or no reports: it returns `nobody: true` with `rows: []`. It returns `hold_on` from the company switch `held_day._switch_on` (held_day.py:102, fails to False).

### The sign-in finding (this is the real work)
- `www/hrms_employee.py:11`: a signed-out visitor is redirected to the fixed string `/alvoraa-login?redirect-to=/hrms-employee`. **The query string (`?held=team`) is thrown away here**, before login even starts.
- `www/alvoraa-login.html:757-762`: `redirect-to` is honoured only when `get_portal_redirect` says `role === 'admin'` (a user with no Employee record). Everyone else goes to `dest`, the portal home. So even a good `redirect-to` is ignored for managers.
- Net: a signed-out manager who taps the shared link lands on Home. Nothing today carries any deep link (grooming, advance, held) through a sign-in. Bell links work only because the person is already signed in.
- **Existing hole, not mine, found while reading:** for an admin the login page does `window.location.href = redir` with no check at all (alvoraa-login.html:762). `?redirect-to=https://other-site` would be followed for admin accounts. Open question Q3.
- Other routing facts (proven): `www/alvoraa_login.py:8-25` sends an already-signed-in visitor of the login page to `_portal_home_for` (or `/app`, or the joining page); `auth.get_portal_redirect` (auth.py:981) returns `/alvoraa-login` for Guest, `home_page_for` for staff, else `/app`. `home_page_for` can return `/update-password` (password not yet chosen) or the joining page. `before_request` hooks lock those users out of everything else (hooks.py before_request list).

## 3. Recommended approach (rungs of the cost ladder)
Rung: **small new code in two existing places, no new DocType, no new endpoint, no setting, no cache.** Configuration was rejected because there is no setting that carries a query string through sign-in. A new page or a new route was rejected because `/hrms-employee?held=team` already reaches the right screen with a dozen lines.

**Change A. The deep link (client).** One more `window.load` handler beside the grooming one in portal.js, about 12 lines:
- If `?held=team` exactly (anything else, including `?held=xyz`, is ignored and Home opens, silently): set `acState.team = true`, `acState.employee = null`, `hdl.day = null`, `hdl.start = 0`, call `switchPanel("att-record")`, then `trSet("only","held")` once the team page has drawn (so `trState.from/to` exist: `trOpen` sets them, P:18808). The exact ordering and the wait are the one fiddly part (Risk R1).
- Then `history.replaceState` to drop `?held=team` so a refresh does not re-run it and so the address becomes `#att-record`. Recommended (small, plain) - Q4.
- No server change for the screen. The server's own scope decides the days.

**Change B. Sign-in keeps the address (server + login page).**
1. `www/hrms_employee.py`: build `redirect-to` from the request: `/hrms-employee` plus the query string, URL-encoded. (Today: fixed string.)
2. `auth.get_portal_redirect(redirect_to=None)`: new optional argument. It returns the asked-for address instead of `dest` **only when** all of: the user is a normal portal user whose own `dest` is exactly `/hrms-employee` (so a joiner, a first-use password, a vendor, a driver all still go where they must), and `redirect_to` matches a strict allow-list: the path is exactly `/hrms-employee`, then optionally `?` and only `[A-Za-z0-9=&._-]`, max about 200 characters. No `//`, no scheme, no host, no backslash, no `%`, no `..`, no `/app`. Anything else is dropped and the person gets `dest`, silently.
3. `alvoraa-login.html`: pass `redirect-to` to that call (one query parameter). The admin line is left as it is unless Q3 is answered yes.
   Why the check lives on the server and not in the page: the client does the navigation, but a Python function is the one place a test can prove the allow-list and the one place that also covers the next page that wants the same thing. The page still only navigates to what the server returned.

**Who gains from B (mention only, no scope added):** the grooming bell link and `?advance=` links work for a signed-out recipient too, since both are `/hrms-employee?...`. Nobody has to change those.

**C. A bell or Home pointer (mention only):** a pointer to `/hrms-employee?held=team` is a one-line change later; the held banner (`hdlBanner`) or the 096 "Open Held view" button (P:19880) are candidates. Not built here. Q5.

### What each person sees (proven from code unless marked)
| Case | Result |
|---|---|
| Signed in, manager with held days | Attendance, Whole team, Held chosen, first day with held days (held_days picks `days[0]`) |
| Signed in, manager, zero held days | Held view empty state (hdlRender draws "Show", chips and list even when nothing is left, P:19450-19455) |
| Signed in, not a manager (no direct reports) | "Nobody reports to you, so there is nothing to review here." (existing text, P:19436) |
| Signed in, HR/CXO with no direct reports | Same "Nobody reports" message. The held view is the *direct-report* list by design (held_team.py:42-48). HR's company-wide held list is the separate "heldall" chip (slice 102), not this link. Q2 |
| Company's held feature off (`hold_on` false) | The chip is hidden (`trMgrHeldChip`, P:19019) but the view still opens and shows whatever rows exist; normally none. **Inferred**: it shows the empty state, not an error. Recommend leave it. Q1 |
| Signed out | Login keeps the link (Change B), then lands on the held view |
| Signed out, then password not yet chosen / joiner | Goes to `/update-password` or the joining page as today; the link is dropped (guards by design) |
| `?held=xyz` or `?held=` | Ignored, Home opens, nothing said |
| `?redirect-to=https://evil` / `//evil` / `/app` / `/hrms-employee/../app` | Dropped; person gets their normal home |
| Employee with the Attendance nav item hidden | The load handler bypasses `mayOpenPanel`, like grooming. Server still refuses data. Inferred fine, noted in R2 |

## 4. Every caller grepped
Functions I would change: `auth.get_portal_redirect` (adds an optional argument), `www/hrms_employee.get_context` (changes the redirect string). `held_days`, `hdlLoad`, `trSet`, `acLoad`, `switchPanel` are **not** changed (the new handler only calls them).

`grep -rn "get_portal_redirect\|_portal_home_for\|redirect-to\|redirect_to="` across both apps (non-.claude), trimmed to the relevant rows:
```
auth.py:483     "/api/method/alvoraa_portal.auth.get_portal_redirect",   (a path allow-list, not a call)
www/alvoraa-login.html:751   fetch('/api/method/alvoraa_portal.auth.get_portal_redirect', ...)   <- the only live caller
tests/test_home_page_024.py:166, 267, 280   auth.get_portal_redirect()   (three calls, no argument)
tests/test_joiner_079.py:342  path string "/api/method/alvoraa_portal.auth.get_portal_redirect"
auth.py:63, 86  home_page_for -> _portal_home_for   (not changed)
www/alvoraa_login.py:11,25  _portal_home_for         (not changed)
www/hrms_employee.py:11     "/alvoraa-login?redirect-to=/hrms-employee"   <- changed
```
Count: `get_portal_redirect` has **1 live caller** (the login page), **3 direct test calls**, 1 allow-list path (auth.py:483), 1 path string in a test. A new optional argument with default `None` changes none of them. Other pages that send guests to login with a fixed `redirect-to` (driver, vendor, goals, alvoraa-admin, hrms-employee-next) are **not** changed. `hrms-employee-next` (a second frame) is **not checked** and out of scope: if `?held=team` should work there too, say so (Q6).
`auth.py:483` is a list of paths a user may reach while locked (first-use / joiner); I read the row, not the whole list. **Not checked:** whether `/alvoraa-login` loading with an extra query changes anything in `lock_to_the_joining_page` (inferred no: it matches path, not query).

## 5. Persona and tenant impact
| Who | Effect |
|---|---|
| Manager (employee with direct reports) | The point of the slice. One link, any device, reviews and fixes in the portal. Same rights as pressing Whole team then Held today |
| HR / CXO | Neutral. The link opens the direct-report list only; their company-wide Held chip is unchanged. Sign-in now keeps grooming/advance links they tap while signed out |
| Employee, no reports | Gets the existing "Nobody reports to you" message. No other person's data (server scope) |
| Admin / no Employee record | Unchanged. (Existing admin `redirect-to` hole is Q3) |
| DTC (live, dtc.alvoraa.co) | Real use: managers with many reports. The held feature is on there (memory note: live since 22 Nov, switched off per company - **not checked** on the live site, I did not touch it). Link is read-only until a manager sends a fix, which is the existing 086 path |
| Grace, PPJ | Held switch is per company. Behaviour above for "off". PPJ is a demo tenant |
HRMS domain: attendance and the 087 punch-fix flow only. Cross-module: no change to `alvoraa_goals`, `alvox_compensation`, `hrms` or `erpnext`.

## 6. The seven NFRs
| NFR | Verdict | One line |
|---|---|---|
| Performance | neutral | No new call: the same `held_days` and `team_days` the screen already makes. One extra page load for a signed-out person is the login redirect they already get. Risk: `team_days` loads first, then `held_days` (two calls instead of one) - see R1 |
| Security | **improves one thing, adds one surface** | Sign-in redirect is a new open-redirect surface, closed by a strict server allow-list that fails closed. Data access is unchanged (server scope). Also lets Q3 be closed |
| Reliability | neutral | A bad or odd link opens Home, never an error. Race between load handler and routing handled in R1 |
| Scalability | neutral | No new query. Same bounded four-query `held_days` (held_team.py:59-63) |
| Maintainability | neutral to slightly better | Copies an existing handler shape; the allow-list is one tested function. Slightly worse: one more `load` handler in a 29,750-line file |
| Data integrity | neutral | Read-only to open. Sending a fix is the unchanged 086 path with its own server checks |
| Compliance / privacy | neutral | Link carries no personal data: only the word `team`. No name or id in the URL, so nothing lands in browser history, a chat or access logs. The URL is shareable precisely because it names nobody. The login redirect string carries no personal data either |

## 7. Parallel-work check
Files I would touch: `portal.js` (hot, shared), `www/alvoraa-login.html`, `www/hrms_employee.py`, `auth.py`, plus new tests. `git log` of the last commits (ALV-628/633/634, ALV-592) touch other areas; I did not read incoming diffs beyond the tip because I built a fresh worktree from `origin/dev` `df458a6fc`. **Not checked:** the work board `.claude/work-in-progress.md` and whether slice 096/095 sessions are editing `portal.js` near P:18096-18120 or P:19900. Plan: re-fetch before the build, put my handler as a new block after the grooming block, ask the user if another session is in `auth.py`.

## 8. Diagrams

### Technical architecture
```mermaid
flowchart LR
  subgraph Browser
    L["Shared link<br/>/hrms-employee?held=team"]
    LG["alvoraa-login.html<br/>CHANGED: pass redirect-to to the server call"]
    H["portal.js load handler<br/>NEW: ?held=team only"]
    SP["switchPanel / acLoad / trOpen / trSet<br/>unchanged"]
    V["hdlLoad + hdlRender<br/>unchanged"]
  end
  subgraph Server["alvoraa_portal server"]
    W["www/hrms_employee.py get_context<br/>CHANGED: keep the query in redirect-to<br/>GUARD 1: Guest to login"]
    GP["auth.get_portal_redirect<br/>CHANGED: optional redirect_to<br/>GUARD 2: allow-list, dest must be /hrms-employee"]
    LK["before_request locks<br/>first-use + joiner (unchanged)<br/>GUARD 3"]
    HT["held_team.held_days<br/>unchanged<br/>GUARD 4: _team() = caller's own direct reports<br/>GUARD 5: hold_on company switch"]
    TD["attendance_correction.team_days<br/>unchanged; own scope"]
  end
  L -->|signed out| W --> LG -->|after password| GP
  GP -->|safe| L
  GP -->|unsafe or not a portal user| D["normal home / update-password / joining"]
  L -->|signed in| H --> SP --> TD
  SP --> V --> HT
  LK -.-> GP
```
Legend: NEW = the portal.js handler. CHANGED = login page, `hrms_employee.py`, `get_portal_redirect`. Everything else unchanged. Every data guard (4, 5) is the server's existing one; the new guard is 2.

### User journey
```mermaid
flowchart TD
  A["Tap /hrms-employee?held=team"] --> B{Signed in?}
  B -- no --> C["Login page, link kept in redirect-to"]
  C --> C2{Password right?}
  C2 -- no --> C3["Error, stay on login"]
  C2 -- yes --> C4{Normal portal user?<br/>not joiner, not first-use,<br/>not vendor/driver/admin}
  C4 -- no --> C5["Goes where they must today<br/>link dropped"]
  C4 -- yes --> C6{redirect-to passes allow-list?<br/>path is exactly /hrms-employee,<br/>safe characters, no // or host}
  C6 -- no --> C7["Portal Home, nothing said<br/>e.g. redirect-to=https://other-site"]
  C6 -- yes --> D
  B -- yes --> D{held value is exactly 'team'?}
  D -- no, e.g. held=xyz --> E["Home, nothing said"]
  D -- yes --> F["Attendance, Whole team, Held"]
  F --> G{Server: has direct reports?}
  G -- no --> H["Nobody reports to you message"]
  G -- yes --> I{Held feature on for company?}
  I -- off --> J["Empty view; no chip; no rows normally"]
  I -- on --> K{Any held days?}
  K -- none --> L["Empty state"]
  K -- some --> M["Review and fix as in slice 086"]
```

## 9. Test plan (every test must be able to fail; I would commit, then break each one)
Python (new `alvoraa_portal/alvoraa_portal/tests/test_held_link_637.py`, run `bench run-tests --app alvoraa_portal --module ...` on the local bench only):
1. `get_portal_redirect(redirect_to="/hrms-employee?held=team")` for a staff user returns that address. Break: remove the branch, it returns `/hrms-employee`, test fails.
2. A table of bad inputs each returns plain `dest`: `//evil.com`, `https://evil.com`, `/\\evil.com`, `/app`, `/hrms-employee/../app`, `/hrms-employeeX`, `/hrms-employee?x=<script>`, `/hrms-employee?held=%2f%2fevil`, over-long string, empty, non-string. Break: loosen the regex to `startswith("/hrms")`, the `/hrms-employeeX` or `//` row fails.
3. `dest` of `/update-password`, joining page, `/vendor-portal`, `/app` is never overridden even with a good `redirect-to`. Break: drop the dest check, the first-use case fails.
4. `hrms_employee.get_context` as Guest with `?held=team` redirects to a location that contains the encoded query. Break: restore the fixed string.
5. The existing 3 calls in `test_home_page_024.py` and `test_joiner_079.py` still pass (neighbour run).
DOM (new `alvoraa_portal/tests/portal_held_link_637_test.js`, same jsdom shape as `portal_routing_288_test.js` and `portal_grooming_066_test.js`; run with `node scripts/run_dom_tests.js` style as in ci.yml):
6. Manager stub, URL `?held=team`: att-record is active, `held_days` called once, Held chip selected. Break: remove the handler.
7. Stub answers `nobody:true`: the "Nobody reports to you" text is shown, no list.
8. `?held=xyz`, `?held=`, `?held=team&held=x`: Home, `held_days` never called, no thrown error.
9. Stub answers `hold_on:false`, zero rows: empty state, no error.
10. Pin test that `?grooming=` and `?advance=` still open their screens (the neighbours) so a bad merge fails by name.
11. A source check that the login page passes `redirect-to` to the server call (a string assertion on the page, as other tests do) - weaker, labelled as such. The real proof is the Python test 2.
Manual before hand-off: sign out, tap the link on a phone-width window, sign in as a test manager on the local bench; then as a joiner and a first-use account. **Not run yet.**

## 10. Effort and risks
Effort: about 1 day for one engineer, including tests (handler 0.25, login/server 0.25, tests 0.5), plus the review step. Tier 1 so independent review plus a security read of the allow-list.
- **R1 ordering.** `trSet("only","held")` needs `trState.from` set by `trOpen`, and `acLoad` is async. Simplest safe order: await `acOpen()` path then call `trSet`. If the first `team_days` call is wasted that is one extra read; acceptable. Proven only by reading; the DOM test is what proves it.
- **R2 `window.load` vs the router.** The grooming handler does the same and works, but I did not trace the interaction with `routeFromAddress` when the hash is empty (`want === _panelNow` guard, P:4811). Inferred safe because `switchPanel` writes `#att-record` first. The DOM test covers it.
- **R3 managers on a tenant where `manager_on_behalf_on` is off** see "Nobody reports to you", which is misleading. Existing behaviour of the screen, not new.
- **R4 the fragment** (`#att-record`) is never sent to a server, so a deep link with a `#panel` that goes through sign-in loses it. Out of scope.
- **R5 large file, hot file** (portal.js): rebase right before the build.

## 11. Open questions for the user
1. Company with the held feature off: keep "opens the empty view", or show one plain sentence "Held days are not switched on for your company"?
2. Should HR/CXO with no direct reports see their company-wide held list from this link instead of "Nobody reports to you"? (Cheap: pick `heldall`.) Recommend no for now: the need is a manager's team.
3. The login page already follows `?redirect-to=` for admin accounts with no check. Close it with the same allow-list (admin links like `/alvoraa-admin`, `/app` would need to be on it)? I did not change it. Recommend yes, as a separate small step.
4. Drop `?held=team` from the address after it opens (refresh keeps the view via `#att-record` only)? Recommend yes.
5. Want one pointer (the held banner or the 096 button) to use the link now, or later?
6. Should the link also work on `hrms-employee-next`? Recommend no.

## 12. Subtract pass
Removed from the plan: a new endpoint, a setting for the link, a link generator screen, `?held=` values other than `team`, a general "carry any query through sign-in" feature, any cache. Kept: one handler, one allow-list function, two small edits.
