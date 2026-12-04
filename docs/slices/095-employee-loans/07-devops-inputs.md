# 095 Employee loans - DevOps inputs

## §1 Brief - 4 Dec 2026

Labels: **proven** = I read the file or ran the command. **inferred** = drawn from what I read. **not checked** = I did not look.
Files read: `deploy/Dockerfile` (app list and pins), `hrms/.github/workflows/patch.yml`, `hrms/hrms/payroll/doctype/salary_slip/salary_slip_loan_utils.py`, `hrms/hrms/payroll/doctype/salary_slip/salary_slip.py`, `.claude/context/new-frappe-app-checklist.md`, `.claude/context/usage-discipline.md`. Remote: `frappe/lending` `pyproject.toml` on `version-16` and the GitHub front page (fetched 4 Dec 2026). I ran no deploy command and touched no `hrlocal-*` container, dev or production.

### Bad news first

**Route (a) is not a small install. Lending is a full loan-accounting system, and nothing in our image runs it today.** Proven: it is not in the Dockerfile `get-app` list (frappe, erpnext, india_compliance, crm, frappe_whatsapp, payments, lms, telephony, helpdesk, hrms, our two apps).

### Why hrms removes lending in patch.yml (proven)

`patch.yml` line 113 runs `bench remove-app lending --force`, right after `remove-app payments`. Inferred reason: that CI job restores an old v14 database dump to test upgrade patches, and a newer Lending app would not match that old data. It is not a warning about Lending itself. It does show hrms treats Lending as optional.

How hrms uses it (proven): `salary_slip_loan_utils.py` has a decorator `if_lending_app_installed`. With Lending absent, every loan step in the salary slip does nothing. With Lending present, the slip reads loans, creates **Loan Repayment** entries on submit, and cancels them on cancel (`salary_slip.py` lines 285, 337, 939). So installing Lending changes the pay run for every tenant that has it installed.

### Route (a) - install Frappe Lending

| Item | Finding | Label |
|---|---|---|
| Supports Frappe v16 | `version-16` branch says frappe and erpnext `>=16.0.0,<17.0.0`. `develop` is v17 only, so never use `develop` | proven |
| Releases | The GitHub page shows no releases. We would have to pin a **commit** on `version-16`, as we do for WhatsApp | proven (page) |
| Needs | ERPNext (already in image). hrms not listed | proven |
| Image / build | One more `get-app`, yarn and asset build. Size and build time not measured. Estimate: small (tens of MB), the build adds a few minutes | not checked |
| Migrate | Many doctypes (loan product, application, repayment, interest accrual, write-off, security...). Count and migrate time not measured; must be timed on a copy of real data (`REHEARSAL.md`) | not checked |
| Workers | Uses the normal queues. Not checked whether a long queue is needed. Per `07-devops-inputs` lesson 1, `worker-long` must exist and be listening | not checked |
| Scheduled jobs | Lending runs daily interest accrual, demand and penalty jobs. Not read in code. Scheduler ticks every 4 minutes today and production still needs that fix (memory) | inferred |
| Run cost | No new container. Extra tables and daily jobs per tenant. Estimate: small money, large effort | estimate |
| Upgrade risk on v16 | Medium-high. Small team (Frappe's own), no tagged releases, so each Frappe bump needs a rehearsal. Our pins move on purpose, and this one would need a commit pin and a check in `scripts/check_version_pins.py` | inferred |

Red flags for (a):
1. **Accounting pulled into tenants that do not use ERPNext accounts.** Lending's page lists "automated accounting entries". Loan disbursement and repayment post to the ledger, which needs accounts, a chart and a company set up. Whether we can run it without them was not checked. **P1 until answered.**
2. **DTC pays outside Frappe** (payroll in Excel). Lending's repayment deduction only works through a Frappe Salary Slip, so for DTC it would not deduct anything. Same for any tenant that pays outside.
3. **Overlap:** Lending brings its own look, roles and permissions. The checklist says an installed app is a data-model and permission decision, not just an install. Lending also brings interest, penalties and security, which the requirement does not ask for. This is the over-building the `no-over-engineering.md` ladder warns about.
4. **Do not uninstall on a live tenant.** It drops tables (checklist).
5. Install only for tenants whose plan includes it (checklist), which means a new feature entry in `subscription.py`.

### Route (b) - small DocType in alvoraa_portal plus an EMI line

Ladder note: this is "new DocType" (rung 5). The rung below, "configuration", is already ruled out because hrms has no loan doctype without Lending. Employee Advance exists in hrms (proven: `hrms/hrms/hr/doctype/employee_advance`), but it is a one-off advance with no EMI, so I judge it a poor fit. Not read in detail.

| Item | Finding | Label |
|---|---|---|
| Image / build | None. Code lives in our own app already in the image | proven |
| Migrate | One DocType, maybe one Single settings DocType or fields on an existing settings record. Seconds | estimate |
| Workers / jobs | None needed. EMI is a line on a slip, not a job. No new queue | inferred |
| Run cost | Near zero | estimate |
| Upgrade risk on v16 | Low. We own the code. Uses Additional Salary, a stable hrms doctype | inferred |
| Registrations | A new DocType needs the en.csv brand row and the `subscription.py` class, or CI goes red (memory `new-doctype-needs-two-registrations`) | proven (memory) |

Red flags for (b):
1. **Money correctness is ours.** EMI amount, count, stop date and early closure are all our code. Needs tests that can fail (Tier 1: pay or money).
2. **Additional Salary trap:** setting one to "disabled" does not clear a row already on a draft slip (memory `frappe-additional-salary-disabled-trap`). Cancelling a loan mid-way must rebuild the slip.
3. **DTC and payroll-outside tenants:** no slip means no deduction. The loan record would still be useful as a request and approval record, but the deduction must be done by hand. Say this to Surbhi up front.
4. Never redefine a Frappe or ERPNext doctype (lesson 7). Run `scripts/check_app_integrity.py`.

### New requirement: maximum limit (fixed amount or % of annual salary)

- **Run cost:** nearly nothing. One read at apply time and at approve time. Not a new job or a cache. Do not cache the salary figure.
- **Red flag (P2):** "annual salary" comes from the Salary Structure Assignment `base`. That is **pay data**, so it must be read on the server only and never sent to the browser. The employee should see only the resulting limit ("you can ask up to Rs X"), not the salary. Even that figure reveals salary when the limit is a percentage, so Surbhi/security should decide whether to show the limit or only refuse above it. Needs the security engineer.
- **Data quality red flag:** if an employee has no assignment, or the latest one is future-dated, the limit is wrong. The rule must say what happens (recommend: refuse with a clear message, never fall back to a default or to "no limit"). `base` may be monthly or yearly depending on the structure; the engineer must confirm which. Not checked.
- **DTC:** 25 people there have no salary on file (memory `dtc-overtime-real-numbers`). A percentage limit gives them Rs 0. A fixed amount works for them. Worth stating in the brief.
- **Logging:** log the limit result, not the salary, in any log line or error message (lesson 9).
- **The approver cap** (never above the requested amount) and the **fixed EMI count** are server-side checks. Neither changes cost.

### Feasibility and priority

Recommend route (b). Route (a) costs an image, a migration, daily jobs, accounting setup and a Frappe-bump risk, to deliver interest and security features nobody asked for, and it does not work for tenants paying outside Frappe. Reopen (a) only if Surbhi wants interest-bearing loans, ledger posting or loan statements.

### Rows (Decision column left for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Prefer route (b); do not add Lending to the Dockerfile | Smallest rung that meets the ask; no new image, jobs or accounting | Image, migrate and upgrade cost forever; ledger needs set up per tenant | Recommend | |
| OPS-2 | If (a) is chosen, first answer on a throwaway site: can Lending run without ERPNext accounts, and what is its migrate time | Decides whether it is possible at all for our tenants | A release that breaks payroll or setup on a new tenant | P1 if (a) | |
| OPS-3 | If (a): pin a commit on `version-16`, never `develop`; add to `scripts/check_version_pins.py` | `develop` is v17; no release tags | Build that changes by itself | P2 if (a) | |
| OPS-4 | Read annual salary on the server only; show the employee the limit, not the pay | Salary Structure Assignment is pay data | Pay leak through the loan form | P2 | |
| OPS-5 | Refuse, never default, when no salary is found; state this for DTC's 25 no-salary staff | Wrong limit means wrong money | Silent over-lending | P2 | |
| OPS-6 | Tell Surbhi plainly: tenants that pay outside Frappe get a record but no automatic deduction | Else the feature looks broken at DTC | Wrong expectations at go-live | Recommend | |
| OPS-7 | Fix the Additional Salary cancel path with a test (cancel a loan, slip rebuilt) | Known trap | Pay deducted for a closed loan | P2 | |

### Subtract pass

Removed: an image-size table in numbers (I have no measured figure), and a worker-count recommendation (no new job exists on route b). Kept nothing I could not label.

### Not checked

Lending's migrate time, image size, job list and whether it runs without accounts; whether `base` is monthly or yearly in our structures; the exact Lending commit to pin. Remote reads were of GitHub on 4 Dec 2026; the `gh` token on this machine is expired (401), so I used raw file fetches instead.

Left behind: this file only.

## §2 Design - 4 Dec 2026

Labels: **proven** = I read the file or ran the command. **inferred** = drawn from what I read. **not checked** = I did not look.
Read: `01b-ux-design.md`, `01-product-brief.md` (founder decisions, 4 Dec), `prototype-v1.html` (size only), `deploy/nginx.conf`, `hr_api.py` (grep), `nfr-budget.md` lines 54-57. Checkout `/Users/mac/hr-app`. No container, dev or production touched. No deploy command here.

### Bad news first

**I could not time the real screens, because none are built. Every load-time line below is a budget to meet, not a result.** The prototype is 28,647 bytes (proven, `wc -c`), but it is a drawing, not the portal, so it says nothing about real weight.

### Page weight and load time (3G phone, budget <= 2.5 s p95, skeleton in 300 ms; nfr-budget.md)

- **Inferred: new weight is small.** The screens reuse the Request Advance card (two boxes, one button) and the Inbox. No image, no chart library, one progress bar made of plain markup. Expect a few KB of HTML and JS on top of the portal page that is already loaded. Not measured.
- **The real 3G cost is the API round trip, not bytes.** One call should return everything the limit screen needs: limit, monthly cost lines, open-loan state, owner name. Recommend one call per screen, not three. Budget: whitelisted call p95 <= 500 ms (nfr-budget.md). Cost per call is one salary-assignment read and one open-loan lookup: no new index is needed on suspicion (rule: measure first).
- **The live "what you will pay" line must be worked out in the browser** from the limit and EMI count already fetched, or the phone makes a call per keystroke. The server re-checks on send and on approve anyway. Risk: the browser and server rounding must agree (UX L6). Recommend one shared rule and a test that feeds both the same amounts.
- **HR open-loans list:** page it (UX red-team says so). Inferred: at 440 staff and one open loan each, it is small today.
- **Measure before sign-off:** time the built screens on the 3G profile on a local site, and record the number here as a dated follow-up.

### Media

None. Proven from the design: no upload, no photo, no document. No new volume growth, no backup growth beyond a few rows per loan. Nothing for nginx upload limits to do.

### Caching: the limit must never be cached

The limit comes from pay. Rule: **no browser, shared-cache or app-cache copy of any loan response.**

| Item | Recommendation | Label |
|---|---|---|
| Browser | Every loan endpoint is a POST or a whitelisted call that returns `Cache-Control: no-store`. Test the header on the real response | not checked (nothing built) |
| nginx | `/assets/` is cached 30 days as public and immutable (proven, `nginx.conf` line 214-215). That is right for JS and CSS and wrong for data. Loan data must never be served from `/assets/` or `/files/`. `/api/` has no `proxy_cache` in the lines I grepped; I did not read the whole `/api/` block | partly proven |
| Server cache | Do not put the limit, the salary base or the open-loan state in `frappe.cache()`. Read fresh each time. Reason: an HR pay change or a cancel must show at once, and approve must re-check (UX L2) | recommend |
| Service worker / offline | I found no service worker in `alvoraa_portal` public or templates (grep, 0 hits; not a full-repo search). Recommend none is added for loans. The PWA must not cache these calls | partly proven |
| On the device | Nothing stored in localStorage or a draft (UX L4 agrees). A shared handset must show nothing after sign-out | design says so; not checked in code |
| Notifications | No amount in a notification preview. One-line check in the build | recommend |

### What must never be public

| Item | Rule | Cost if wrong |
|---|---|---|
| Every loan endpoint | **Not `allow_guest`.** Proven that the file does use `allow_guest=True` for some calls (hr_api.py line 315), so the build must show every loan call lacks it. Test: a no-login call returns a refusal, not an empty result | Loan data open to the internet |
| Reason and amount asked | Owner only. Refused to HR, manager and any other employee, by role check on the server, not by hiding on screen | Private debt reasons exposed |
| Salary base | Server only. Never in a response body, an error message, a log line or a page template (OPS-4 stands) | Pay leak. Under a % limit "up to Rs X" already reveals pay to the person themselves only |
| Another person's loan | A call takes no employee id from the browser. The server uses the logged-in person. Test: change the id in a request and read a refusal | Employee A reads B's loan |
| Website routes / list pages | No `/loan` public page; the Desk list of the new DocType shows only to the owner and HR roles. Count the roles on it | Frappe default list access |
| Search / sitemap | Loan pages sit behind login, so not indexed. Not checked in code | |
| Logs | Log the outcome (limit result, ok or refused), never the pay, reason or amount asked (lesson 9) | Pay data in log files |

### Rows (Decision column left for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | One API call per screen; live monthly line computed in the browser; server re-checks on send and approve; one shared rounding rule with a test on both | 3G budget is round trips, not bytes | Slow screen, or screen and server showing different EMIs | P2 | |
| OPS-9 | `Cache-Control: no-store` on every loan response; test the header; no `frappe.cache()` for limit, base or open-loan state | Limit derives from pay and must be fresh | Stale or shared copy of pay-derived figure | P1 (money and pay) | |
| OPS-10 | No loan call is `allow_guest`; a test calls each without login and expects a refusal | The file already has guest calls | Open endpoint | P1 | |
| OPS-11 | Reason and amount asked: server-side role check, owner only; no employee id taken from the browser | Brief privacy rule | Cross-employee read | P1 | |
| OPS-12 | Measure the built screens on the 3G profile and record the number as a dated follow-up | I have no number today | Budget unproven | P2 | |
| OPS-13 | No service worker caching of loan calls; nothing stored on the device | Shared handsets | Pay figure left on a phone | Consider | |

### Subtract pass

Removed: any CDN, object storage, new cache layer and new worker advice (no media, no new job, no measured miss). Kept only what a test can prove.

Left behind: this file only. Not checked: the full `/api/` nginx block, the portal's real page weight, the built endpoints (none exist).

## §3 Requirements - 4 Dec 2026

Labels: **proven** = I read the file or ran the command. **inferred** = drawn from what I read. **not checked** = I did not look.
Read: `01b-ux-design.md` (v1), `01-product-brief.md` (grep only), `deploy/nginx.conf` lines 69-76 and 285-296, `deploy/compose/docker-compose.app.yml` comments, `deploy/Dockerfile` (WhatsApp lines), `DEPLOYMENT_RUNBOOK.md` (backup lines), `expense_evidence.py` lines 638-640 (grep), memory note ALV-391. Checkout `/Users/mac/hr-app`. No container, dev, production or deploy command touched.

### Bad news first

1. **The design does not yet say which channels notify, or what any message says.** 01b lists "notification wording" as not in this slice and gives only one rule (no loan figure in a preview). So OPS-14 to OPS-17 are written for any channel and must be re-read once the designer fixes the channels. Not blocking.
2. **A failed EMI line or failed notification will not be noticed today.** Proven (memory ALV-391, read on production 20 Nov): `security.log` is 0 bytes everywhere, so a refusal on a loan call leaves no trace. Inferred: nothing else raises an alarm for a slip that is missing its EMI. The rows below give a way to notice that does not rely on that log.
3. **nginx rate-limits by IP, and an office shares one IP.** Proven: `/api/` allows 120 a minute per address, burst 30 (`kinexus_api`). That is far too loose to protect one person's loan call and may be too tight for a whole office behind one router. A per-user limit in the app is the right fix.

### Queues and workers

- **Proven:** production runs the default and long workers; `worker-long` once went missing from a hand-listed `up` (lesson 1); a dead worker queued 700 jobs unseen (lesson 15). `scripts/check_workers.sh` runs on deploy and every 15 minutes in `worker-health.yml`.
- **Rule:** the request and approve endpoints write the record, then **enqueue** the notification and return. They never send mail or call WhatsApp inside the request. Reason: a slow mail or Meta API call would hold a web worker and break the 500 ms call budget (nfr-budget). Use `frappe.enqueue(..., queue="short", enqueue_after_commit=True)` so a rolled-back approval sends nothing. Queue name `short` is **inferred** (Frappe default); engineer to confirm a worker listens on it in our compose file (not checked).
- **Bell:** a Notification Log row is a database write, not a send. It may be written in the request. Email and WhatsApp go to the queue.
- **WhatsApp:** `frappe_whatsapp` is in the image (proven, Dockerfile line 270) and sold as the `whatsapp` feature in `subscription.py` (proven, Dockerfile comment). So WhatsApp may only fire for a tenant whose plan has it, and needs Meta credentials and approved message templates per tenant. Whether any tenant has them set up is **not checked**. Recommend email and bell first; add WhatsApp only for a tenant that already has it working. This is cheaper and removes a Meta approval wait.
- **Mail is muted on production** (memory `production-no-live-customers`, read as a note, not re-checked); email goes through Brevo with an IP allow-list (memory). A mail send can therefore fail on a tenant without anyone noticing: see monitoring.
- **No new queue, worker or container.** Volume is a handful of messages per loan (request, decision, perhaps one per EMI). Not measured; no number is needed to say no extra worker is warranted.

### Rate limits

- **Proven:** the app already has a per-user limiter pattern. `expense_evidence.py` wraps Frappe's `rate_limit` and notes that it **skips any request that is not a POST** (`frappe/rate_limiter.py:133-134`). So a loan endpoint declared as a GET gets no limit.
- **Rule:** the request-a-loan and approve/reject endpoints are POST and carry `rate_limit`. Starting values (**estimates**, nothing measured): request, 5 per hour per user; decide, 30 per hour per user; the read call that returns the limit, 60 per minute (the screen calls it once). Reason: a person has one loan at a time, so 5 sends an hour already covers a retry after a failed send (UX L4). Refusal returns a plain "Try again later".
- **nginx:** no new `limit_req` zone. The existing `/api/` block already covers the route. Adding a zone means editing the one nginx file that serves production and dev (lesson 13), a large risk for little gain. Recommend leaving nginx alone.
- A rate-limit hit must be counted somewhere a human can see it: see monitoring.

### Route rules (nginx)

- **Proven:** `location /api/` has no `proxy_cache`; `/assets/` is cached 30 days public (OPS-9 stands).
- **Rule:** no new nginx location. Loan calls travel the normal `/api/` path behind login. No file upload, so no body-size rule. No public page.
- **Not checked:** the portal page address the "Loan" screen will use, and whether the BREACH compression list in `nginx.conf` (line ~296 on) needs to know it. The list names pages that may be compressed; a page not on the list stays uncompressed, which is the safe default (**inferred** from the comment). So nothing to add.

### Backups and retention

- **Proven:** the runbook backs up with `bench --site <site> backup --with-files` before a release and says to verify each dump exists with a sane size. New DocType rows live in the same MariaDB database, so they are in the same dump. No new volume, no new file.
- **Not checked:** how often production backs up outside a release, and whether a restore was ever tried on a copy. **A backup you have not proved you can restore is not a backup** (priority 1). I could not check that and need server access I will not use.
- **Rule:** loan rows are money records. Never delete them to "tidy" and never include them in a demo or cleanup script. Stopping a loan changes its status; it does not delete the row.
- **Retention length is not ours.** Brief section 12 and 01b hand DPDP retention to counsel. Until counsel answers, recommend keep for ever and say so in the release note, as joiner audit rows are kept (memory `joiner-audit-decisions-nov19`, a note, not re-read).
- **Tenant isolation:** each tenant is its own site with its own database, so one tenant's loans are in that tenant's dump only (**inferred** from the bench site model).
- **Before the first migrate on production:** `REHEARSAL.md` dry run on a copy, and a fresh backup taken and sized. This is §5 work and is noted here so it is not forgotten.

### Monitoring: how a failure is noticed

Today nothing notices (bad news 2). The smallest additions that meet the need, all inside existing tools:

1. **Failed notification.** Wrap the queued send so a failure writes to Frappe's **Error Log** (it exists today and needs no setup) with the loan id and channel only, never amount, reason or pay. Frappe also records failed email in the **Email Queue** with status Error, which HR can read. Proven only that both are standard Frappe; their use for loans is **inferred**.
2. **Missing EMI on a slip.** A loan with status Running whose current month has no Additional Salary row (or whose draft slip has no "Loan EMI" line) is the failure. Recommend one daily scheduled check that **lists** such loans for HR in the open-loans screen as "EMI not on slip yet". It reads and flags; it never writes. This is a small new job, so it must be justified by the money rule: a missed deduction is pay lost or wrongly paid. Alternative with no job: compute the same flag when HR opens the list. Recommend the alternative (no job, nothing to break at 2am).
3. **Refusals and rate-limit hits.** Do **not** depend on `security.log`. Proven it is empty on production. ALV-391's fix is on dev only (memory, 20 Nov; not re-checked since). Recommend the loan code writes its refusals to Error Log at a level that is kept, or waits for ALV-391 to land on main before release. Owner: `hrms-security-privacy-engineer`.
4. **Worker alive.** Existing `worker-health.yml` (every 15 minutes) covers a dead worker, so queued notifications will not wait unseen for days.
5. **Log content rule (lesson 9).** Outcome only. No pay, no amount asked, no reason, no phone number, no WhatsApp token in a log, an error or a job argument. Pass the loan id to the job, never the message body or a secret.

### Secrets

- **None new expected.** Email uses the existing Brevo account (memory). Bell uses no secret.
- **WhatsApp only:** a Meta token is a secret per tenant, held in WhatsApp Settings. It must not appear in a job argument, a log or a commit, and the build must not add a fallback default (lessons 9, 11). If a tenant lacks it, the send fails into Error Log and the loan flow still completes.
- **Rule:** a failed notification must never roll back or block an approval. The decision is the money record; the message is a courtesy.

### Rows (Decision column left for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-14 | Send email and WhatsApp from a queued job, enqueued after commit; the request returns without waiting. The bell row may be written in the request | A slow mail or Meta call would break the 500 ms call budget and a rolled-back approval must not message anyone | Slow screen; a message about a decision that did not happen | P2 | |
| OPS-15 | Request, approve and reject endpoints are POST with Frappe `rate_limit` per user (start: 5 an hour request, 30 an hour decide; estimates). Test that a GET declaration gets no limit | Existing helper skips non-POST; nginx limit is per IP and too loose | No brake on a repeated call or a guessing script | P2 | |
| OPS-16 | No new nginx zone or location. Leave `nginx.conf` alone for this slice | One file serves production and dev; a change there is the larger risk | A live-proxy change for no gain | Recommend | |
| OPS-17 | Notification content: no amount, reason or pay in the message preview or subject; send the loan id to the job, never a body or secret | Shared phones; Redis stores job arguments | Pay or debt reason in Redis and on a lock screen | P1 (money, personal data) | |
| OPS-18 | Notification failure never blocks or rolls back approve; failure writes Error Log with loan id and channel only | The decision is the record | A stuck approval because a mail server is down | P2 | |
| OPS-19 | Email and bell first; WhatsApp only for a tenant that has the `whatsapp` feature and working Meta setup. Ask the designer for the channel list before the engineer starts | Cheaper; avoids a Meta template wait; plan gating already exists | A feature that silently sends nothing at tenants without it | Consider | |
| OPS-20 | Do not rely on `security.log` (empty on production, ALV-391). Either ALV-391 reaches main first, or loan refusals go to Error Log | Known gap; refusals on a money endpoint must leave a trace | A refused or abused loan call with no record | P2 | |
| OPS-21 | Flag "EMI not on slip yet" when HR opens the open-loans list (no new scheduled job); never write from the check | A missed deduction is lost or wrong pay and nothing else would notice | Silent missed deduction | P2 | |
| OPS-22 | Backup: fresh `--with-files` dump, size read, and a `REHEARSAL.md` migrate on a copy before production. Prove a restore on a copy at least once | Loan rows are money records; unproven backup is not a backup | No way back from a bad migrate | P1 before main | |
| OPS-23 | Never delete loan rows; "Stop" changes status. Retention length waits for counsel; until then keep | DPDP retention is counsel's call | Lost money record or an unlawful delete | Recommend | |
| OPS-24 | No new secret expected. If WhatsApp is used, the Meta token lives only in WhatsApp Settings, no fallback default | Lessons 9 and 11 | A leaked or hidden-missing credential | Recommend | |

### Subtract pass

Removed: a new nginx rate zone, a new notification queue and worker, a daily EMI-check job (replaced by a flag computed on open), a dashboard or alert stack, a retention number I do not own. Kept only what a test or an existing tool can show.

### Not checked

Which channels the designer picks; that a worker listens on queue `short` in our compose file; whether any tenant has WhatsApp set up; production backup frequency and a proven restore; whether ALV-391 has since reached main; the real nginx `/api/` block beyond lines 285-296; the portal page address for the Loan screen. Leave-behind: this file only.

### §3 follow-up - 4 Dec 2026 (later): approver is now an organisation setting

Change from the founder: the approver is a setting (owner by default; a named person, a role, or the reports-to manager). 01b D-1 (one named person) is superseded. I have not re-read 01b after any redraw (**not checked**). Labels as above.

**Bad news first: "a role" makes the request fan out, and it widens who can read the reason.**
- **Fan-out (inferred):** one request would notify every user holding the role. A role such as HR Manager could be 5 to 50 people at a tenant. Each gets a bell row, an email and perhaps a WhatsApp message. Cost is small (rows and queued mails), not measured.
- **Privacy is the bigger cost (P1):** the brief's rule is that the reason and amount asked are seen only by the approver. With a role, **everyone in it reads a colleague's private reason**. With "reports-to manager", the line manager now reads it, which 01b said must never happen. The server check must be "you are an approver for this request", not "you hold the role", and the settings card must warn HR of this when they pick a role or manager.
- **Reports-to (inferred, not checked in code):** the approver differs per person. An employee with no Reports To has nobody to approve; a manager who left leaves requests stuck. The setting must refuse to save "reports-to" without a fallback, or the request screen must say "no approver" as 01b does today for the missing owner. Never fall back silently to HR or to "anyone" (lesson 11).
- **Own request:** with a role or reports-to, the requester can be in the approver set. The server must refuse self-approval (the raiser-cannot-approve rule) whatever the setting.
- **Claim race:** if five people can decide, two may decide at once. The decide call must lock the row and accept only the first decision; the second sees "already decided".

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-25 | Role-based approver: resolve the people at send time, cap the fan-out (recommend: refuse to save a role with more than a small number of users, say 5; estimate), send one queued job per person, never one job with all addresses | Bounds the fan-out and keeps arguments small | Mail flood; a mass message about a private debt | P2 | |
| OPS-26 | Server checks "is an approver of this request" on every read and decide; reason and amount shown to approvers only; settings card warns when a role or the reports-to manager is chosen | Brief privacy rule; a role widens the readers | Colleagues and line managers read private debt reasons | P1 (personal data) | |
| OPS-27 | Reports-to with no manager, or a manager no longer active: show "no approver", do not send, do not fall back silently | A wrong silent fallback sends money requests nowhere or everywhere | Stuck or mis-routed requests | P2 | |
| OPS-28 | Decide call locks the request and takes the first decision only; self-approval refused for every setting value | Several approvers can click together | Double decision; own loan approved | P1 (money) | |
| OPS-29 | Changing the approver setting moves waiting requests to the new rule and logs the change (who, when, old value, new value), not the loan contents | Same as 01b "waiting requests move" | Requests orphaned after a setting change | P3 | |

OPS-14 to OPS-24 stand. OPS-20 (refusals not relying on `security.log`) matters more now: more people can be refused or can decide. Subtract pass: I added no new job, queue or table. Left behind: this file only.
