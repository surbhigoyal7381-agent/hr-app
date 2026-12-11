# ALV-637 + ALV-638 — security review

Reviewer: hrms-security-privacy-engineer, 9 Dec 2026. Tier 1.
Read: worktree `/Users/mac/hr-app/.claude/worktrees/alv-637`, branch `slice/alv-637-held-link`, diff `df458a6fc..cc383969e`.
Ran: bench `alv637-bench` (mounts this worktree — checked with `docker inspect`), site `t637.localhost`, `env/bin/python`, read-only (`frappe.set_user`, then rollback). I did not write, specify or build any part of this slice.

**Verdict: SHIP.** No Blocker, no Major. ALV-638 (the admin open redirect) is closed, and I proved it by running it. Two P4 notes below.

## What was tested, and as whom

| Who (site t637.localhost) | Their home | What was honoured from 45 crafted `redirect_to` values |
|---|---|---|
| Employee on a first-use password (`s045.sandeep@…`) | `/update-password` | nothing — always home |
| Same employee, password check patched to "settled" in memory | `/hrms-employee` | only `/hrms-employee`, `/hrms-employee?held=team`, `?seat=X&advance=A.B-1`, `?` + 200 chars |
| Account with no Employee and no desk role (`s045.s079hr@…`) | `/hrms-employee` | the same four portal forms only |
| Administrator (desk) | none | the portal forms plus `/app`, `/app/user`, `/app?x=1`, `/alvoraa-admin`, `/vendor-portal`, `/update-password`, `/joining`, `/api/method/logout` |
| Joiner | — | **not run: this site has no user with the joiner role.** Verified in code instead: `home_page_for` returns `JOINING_PAGE` (auth.py:82-83), which is not `/hrms-employee`, so `get_portal_redirect` returns home (auth.py:1016-1019). |
| Vendor / driver | — | **not run: no such users.** Verified in code: `_portal_home_for` returns `/vendor-portal` or `/driver-portal` (auth.py:952-956), so the same line returns home. |

Refused for every role (each printed nothing): `//evil.com`, `///evil.com`, `/\evil.com`, `\\evil.com`, `/%2Fevil.com`, `/%252Fevil.com`, `https://evil.com`, `javascript:` (both cases), leading space, trailing `\n`, `\r\n` header text, `%0d%0a`, `/hrms-employee/../app`, `..%2f`, `@evil.com` in path and in query, `?u=//evil.com`, `#//evil.com`, `"><script>`, fullwidth `／` and `∕` slashes, Cyrillic `е` in `hrms`, NUL, tab, 201-char query, empty, `None`, a list.

## Verdict per point

| Point | Result | Evidence |
|---|---|---|
| Open redirect, all bypass forms | **Met** | Verified by running it (table above). Verified in code: both patterns use `fullmatch` with ASCII-only classes and no `%`, `:`, `\`, `@`, `#` or whitespace (auth.py:986, 993). The path class has no `.`, so `..` cannot be written. Double encoding: the browser's `URLSearchParams` decodes once and `encodeURIComponent` re-encodes, so the server sees a literal `%`, which is refused. |
| Login page no longer follows `?redirect-to=` itself (ALV-638) | **Met** | Verified in code: alvoraa-login.html:752-760. The asked value goes only into `encodeURIComponent` for the fetch; the page goes to `message.url` or falls back to `/hrms-employee`. |
| Reflected XSS via the query | **Met** | Verified in code: the login page never writes `redirect-to` into the DOM or the template (no Jinja use in alvoraa_login.py). portal.js:18123-18133 only compares `held` with the exact string `team`; nothing from the query is drawn. |
| Header injection on the guest redirect | **Met** | Verified by running `hrms_employee.get_context` as Guest with `\r\n` and `%0d%0a` in the query: `quote(..., safe="")` turns both into `%0D%0A` / `%250d%250a`. Not checked over real HTTP: no web server was running in the bench. |
| Phishing via a crafted login link | **Met** | The link can only land on this site's own pages, and for staff only on the portal. A look-alike domain needs its own login page and gains nothing from ours. |
| Portal user steered into Desk | **Met** | Verified by running: portal users never got `/app`. Only `home_page_for(user) is None` (no Employee and a desk role, or Administrator) reaches the desk branch. |
| Data leak via link or referrer | **Met** | `?held=team` carries no name, ID or date. portal.js removes it from the address with `history.replaceState` before the panel opens. Who appears is decided by the server: `held_team.held_days` → `_team()` → direct reports of an **Active** employee (attendance_correction.py:288). |
| Joiner / first-use password / vendor / driver bypass | **Met** | Their home is not `/hrms-employee`, so `redirect_to` is ignored (run for first-use; code read for the others). The server-side gates (auth.py:383, 635) still lock these people whatever URL they reach. |

No `01c` exists for this slice, so there are no SEC or PRIV items to trace. The points above are the brief given to me.

## Findings

No Blocker, Major or Minor.

- **P4 — note.** A desk user can be sent after sign-in to a path-only GET endpoint, for example `/api/method/logout`. The worst result is being signed out again. A plain link does the same thing today, so this adds nothing new. No action.
- **P4 — note.** If `home_page_for` throws, it returns `None` (auth.py:88-92), so an employee would get the desk rules for one sign-in (any same-site page). Those are still pages on this site, each with its own permission check. No action.
- The old deep links (`?seat=`, `?advance=`, `?grooming=&who=`) now also survive sign-in. Each one only opens a view, and the server still checks every read. No change in exposure.

## What I could not verify

- A real sign-in over HTTP in a browser: the bench web server was not running. A test with Playwright or a browser on the bench would close this.
- A real joiner, vendor or driver account: none on `t637.localhost`.

## Residual risk

None above P4. Nothing accepted on anyone's behalf.

## Subtract pass

I removed a planned CSRF-on-GET section. The endpoint is read-only and it was not a finding.
