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

## §2 Design (redo for the 7 Dec route) - 7 Dec 2026

Labels: **proven** = I read the file or ran the command. **inferred** = drawn from what I read. **estimate** = a figure I did not measure. **not checked** = I did not look.
Read: `00-STATUS.md`, brief Revisions 4 to 1 (top), `01b-ux-design.md` v3, `prototype-v3/` (sizes only), `.claude/context/nfr-budget.md` lines 50-58, `deploy/nginx.conf` (grep), `hr_api.py` lines 830-842 and 2967-2982, `hooks.py` (grep), `branch_scope.py` lines 15-60, `salary_components_and_workings.py` lines 31-72 and 186-210, `payroll_slip.py` lines 387-440, commit `b8c47e9e`. For hrms I read the copy in worktree `.claude/worktrees/088-notice-scope` (HEAD `4a89f5df`): `additional_salary.py` lines 285-360, `employee_advance.json` lines 250-285, `payroll_entry.py` (grep). Checkout `/Users/mac/hr-app`, branch `dev`, SHA `9ab39cee`. No bench, container, dev or production touched. No deploy command.

### Bad news first

1. **P1, not checked on a site: any signed-in employee may be able to read every other employee's advance, including the reason.** Proven: the stock Employee Advance gives the role **Employee** read, with no "only their own" flag (`employee_advance.json` lines 253-263). Proven: I found no permission hook for Employee Advance in our `hooks.py` or in hrms `hooks.py` (grep, 0 hits). Inferred: unless a User Permission on Employee narrows it, `/api/resource/Employee Advance` returns other people's rows. The new route stores **"Medical"** in this record, so this is now a real exposure, not a theory. Needs a test as a second employee before any build. Owner: `hrms-security-privacy-engineer`.
2. **P2: the report can die for all 94 people because of one.** Proven: hrms `get_additional_salaries` raises an error when two "overwrite" rows exist for one component in a month (additional_salary.py lines 345-355). The report would call it once per person. One bad person would blank the whole report. Wrap each person's call and flag that row.
3. **I measured nothing.** The screens are not built. Every time figure below is a budget or an estimate.

### OPS-1 to OPS-29: what still stands

| ID | Status | Note |
|---|---|---|
| 1 | **Changed** | The "smallest rung" call stands. The rung is now: Employee Advance plus Custom Fields plus a recurring Additional Salary (rung 3). Lending stays out. |
| 2, 3 | **Dropped** | Only about installing Lending. |
| 4 | **Valid** | Salary base server-side only. New rule: never store the limit amount in a field on Employee Advance (see OPS-34). |
| 5 | **Valid** | Refuse when no salary is found. The drawn words are in 01b 4.2. The 25-versus-89 count is still open. |
| 6 | **Dropped** | Written for "DTC pays outside Frappe". Brief Revision 2 withdrew it. One plain line remains for go-live: until DTC runs slips in the system, nothing deducts by itself. |
| 7 | **Changed, still valid** | Stop a loan by setting the To date and saving the slip again, never "Disabled" (01b HR2). A test proves it. |
| 8 | **Valid, changed** | One server function for EMI and total. The phone still needs a live line, so the browser holds a copy of the formula. One shared test feeds both the same cases, to the rupee (flat 5,300; reducing 5,176, total 31,056). |
| 9 | **Valid, changed** | See Caching below. |
| 10 | **Valid** | No loan call is `allow_guest`. The existing `submit_advance_request` is not (proven, line 2967), and it will be extended. |
| 11 | **Changed** | "Owner only" is now owner, Loan Approver and HR Manager. See bad news 1 and OPS-30. |
| 12, 13 | **Valid** | |
| 14 | **Valid, simpler** | Notices carry no data (01b section 10). Bell row in the request; any email or WhatsApp from a queued job after commit. WhatsApp is out of this slice (01b section 11). |
| 15 | **Valid** | POST with `rate_limit`. The existing `submit_advance_request` has none (proven, `@frappe.whitelist()` only). |
| 16, 17, 18, 19, 20 | **Valid** | OPS-17 is met by the fixed notice text. |
| 21 | **Changed** | The "EMI not on slip yet" flag on an open-loans list is gone (no such list drawn). At DTC the slip-submit refusal replaces it. **At Grace nothing replaces it**, because Grace has no report. HR's step 4 "Deduction created" is the only evidence there. |
| 22 | **Valid, changed** | The migrate now adds Custom Fields and a role, not a DocType. A copy-of-real-data rehearsal and a proved restore still come first. |
| 23 | **Valid** | Never delete. Stock Employee Advance gives **Expense Approver** a Delete right; the brief already removes it. Re-read the right after the change. |
| 24 | **Valid** | No new secret. |
| 25 | **Changed** | There is no approver setting. Fan-out is now "every holder of Loan Approver". Size of DTC's Management profile: not checked (read-only count needed). |
| 26 | **Changed** | Now "Loan Approver and HR read the reason; line managers and colleagues do not". Must be proved by test. |
| 27 | **Dropped** | The reports-to setting is gone. The no-approver check (01b D8) replaces it. |
| 28 | **Valid** | Standard submit should refuse a second decision (inferred, not tested). Self-approval refusal needs its own test. |
| 29 | **Dropped** | No approver setting. See OPS-35 for settings changes. |

### Page weight and load time (3G phone; budget <= 2.5 s p95, skeleton in 300 ms; nfr-budget.md)

- **Proven:** the prototype is 39,453 bytes (`app.js`) plus 7,587 bytes (`index.html`). It holds all five roles, sample data and a calculator, so it says nothing about the real weight.
- **Proven:** `portal.js` is 1,480,878 bytes. nginx gzips (proven, `nginx.conf` line 101). **The new employee screens are small next to that.** Estimate: 10-15 KB of script and markup before gzip, from the employee part of the prototype. No image, no chart library.
- **Inferred:** a first visit to the portal is already dominated by `portal.js`. The loan page should add nothing to what a returning phone downloads beyond the changed file. Not measured.
- **The real 3G cost is round trips.** Recommend: **one call opens the page** and returns the limit, the policy numbers the page prints, open-loan state and the history. **One call sends.** The live "You ask for..." line is worked out on the phone. Budget: whitelisted call p95 <= 500 ms.
- **Server work in the opening call (inferred, not timed):** about five reads: Company policy fields, the latest Salary Structure Assignment, advances this month, open loan, "does anyone hold Loan Approver". Each is one indexed or small-table read. No cache is justified.
- **Measure before sign-off (OPS-12):** the built page on the 3G profile, on a local site with a fresh build, one dated number.

### Caching

| Item | Recommendation |
|---|---|
| Any loan or advance response | `Cache-Control: no-store`. Precedent in this repo: `hr_api.py` line 840. Test the header on the real response (not checked, nothing built). |
| The limit, the salary base, open-loan state | Never in `frappe.cache()`. Read fresh. An HR pay change must show at once. |
| Company policy numbers | They are not secret, but do not cache them either. One read of nine fields costs less than the stale-number risk. A change must reach the next request. |
| **The Pay menu label ("Advance or loan" or "Request Advance")** | **It depends on a Company field, so it is a new read on a hot path.** Slice 044 R1 forbids Home asking the same question twice, and `test_no_repeat_queries_044` enforces it (commit `b8c47e9e`, ALV-592 broke on exactly this). Put the label into a read the page already makes, or work it out when the Pay panel opens. Never add a new statement to `get_home`. |
| nginx | `/assets/` is cached 30 days (proven, earlier). Nothing about loans may be served from `/assets/` or `/files/`. No new location (OPS-16). |
| Service worker, device storage | None for loans. The design stores nothing on the phone (01b 4.2). |

### What must never be public

| Item | Rule |
|---|---|
| Every call | No `allow_guest`. A test calls each without login and expects a refusal, not an empty list. |
| **Reason and amount (medical)** | Owner, Loan Approver, HR Manager only. **Check the stock REST path, not just our portal calls (bad news 1).** Line manager and colleagues get a refusal. |
| **Salary figures** | Server only. Not in any response body, error text, log line, Version row or custom field. The approver sees the words "within" or "over" and nothing else (01b AP1). |
| The "limit" on the Desk form | **Do not save the limit as a number on Employee Advance.** A stored number loads with the form and shows in list view, reports, exports and the Version history. Work "within / over" out on open from a server call. |
| Employee read for Loan Approver | The brief says Loan Approver may read Employee (inferred there). Employee carries bank and pay fields. **I did not check which are readable by that role.** Ask security before granting. |
| Settings (Company) | Policy numbers only. Whoever can write Company can change them. Who that is at DTC and Grace: not checked. |
| Slip refusal text | Names one person's figures to payroll and HR only. Fine. Never in a log line or Error Log title. |
| Notices | Fixed text, no amount, reason or name (01b section 10). |
| Search engines | The page sits behind login. Not checked in code. |
| Logs | Outcome only (lesson 9). The refusal log is empty on production (ALV-391, OPS-20 stands). |

### The report now reading Additional Salary for every row

- **Proven how it works today:** the report builds shared data once (`prepare`) and then calls `month_summary` per person (lines 46-58). It already batches the salary lookup into one query for all people (lines 197-203). It was written to avoid repeating work per person.
- **What is added:** one `get_additional_salaries` call per person. Inside it: one query filtered on employee, submitted, type, not disabled, and dates (proven). **Proven in the hrms copy I read: `employee` and `payroll_date` both have `search_index: 1`.** The rest of the work is a short loop in memory.
- **Estimate, not measured:** about 94 queries at DTC. Each is an indexed read of a table with a handful of rows per person. I expect well under a second in total. I will not call that a measurement. Grace's headcount: not checked.
- **N+1 verdict: it is N+1 by shape, and still the right shape for now.** R-SYNC needs the report and the slip to use the **same function**. Batching it into one query would be a second copy of the rules, which can drift. The brief rejected exactly that. **Recommend: keep the per-person call, measure the report on a copy of DTC data, and only batch if it misses the 3 s report budget.** Show the number here as a dated follow-up.
- **Cheap guard, no new moving part:** a report rerun in the same minute reads the same rows. No cache.
- **Risk to the number:** the engine's own rows (red, grooming) must be excluded by both tests (`ref_doctype` and component), per the brief. A test that breaks on purpose proves it.

### The slip-submit check

- **Cost, inferred:** one `get_additional_salaries` call and a sum over the slip's own rows in memory. That is one indexed query per slip. It needs no `month_summary` call.
- **Do not copy the grooming check's full shape.** `check_grooming_before_submit` calls `month_summary` with no shared `prepare` (proven, line 424). That rebuilds the slab table, holiday list and shift hours for each slip. The report's own comment says this is slow at scale. A second `month_summary` per slip would double it. **Recommend: compare only the slip's non-engine deductions against the function's rows.**
- **Who waits:** Payroll Entry runs submits in the background when there are more than 30 slips, with a 3,000-second timeout (proven, `payroll_entry.py` lines 366-370). So 94 slips do not hold a screen. The 4-minute scheduler tick and worker health are unchanged.
- **Failure shape:** a refused slip is skipped and the run continues (comment in `payroll_slip.py`, read). A person's slip left unsubmitted is a silent miss. Recommend Payroll shows a count of "not submitted" after a run; whether Payroll Entry shows the refusal text per slip is **not checked** (01b leaves it to the BA).
- **Scope:** runs only where a rule set exists (DTC). Grace is untouched.
- **Measure:** time 94 submits on a copy with the check on and off. Dated follow-up.

### Rows (Decision column left for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-30 | Before any build, test as a second employee whether the stock Employee Advance list or `get_list` returns another person's rows. If it does, scope reads to the owner, Loan Approver and HR Manager with a permission hook | The record will now hold "Medical" and amounts | Every employee can read colleagues' debts and reasons | P1 | |
| OPS-31 | Keep the per-person `get_additional_salaries` call in the report. Wrap it per person so one bad row flags that person and does not blank the report. Measure on a copy of DTC data against the 3 s budget; batch only if it misses | Same-function rule (R-SYNC); no cache or index on suspicion | Report fails for everyone, or a drifting second copy of the rules | P2 | |
| OPS-32 | Slip-submit check compares the non-engine deduction rows to `get_additional_salaries` only. Do not call `month_summary` again. Time 94 submits with it on and off | One indexed query versus a full rebuild per slip | A slower payroll run for no gain | P2 | |
| OPS-33 | Take the Pay menu label from a read the page already makes. Do not add a statement to `get_home`. Run `test_no_repeat_queries_044` | ALV-592 broke on this exact rule | A red CI and a slower Home for everyone | P2 | |
| OPS-34 | Never save the limit as a number on Employee Advance. Server call returns "within / over". Ask security before giving Loan Approver read on Employee | A stored number shows in list, export and history | Approver, or anyone with read, sees pay | P1 (pay data) | |
| OPS-35 | Read each policy field back after HR saves Company, and check Company records changes (not checked). A change touches new requests only | Nine numbers move money | No record of who changed 30% to 90% | P3 | |
| OPS-12 | Stands from §2 of 4 Dec: time the built screens on the 3G profile; record one dated number | No measurement exists | Budget unproven | P2 | |

### Subtract pass

Removed from my first draft: a CDN, an image-size table, a new cache layer, a batched report query, a daily check job, and a second `month_summary` in the slip check. Removed OPS rows: 2, 3, 6, 25 (as written), 27, 29. Added nothing that needs a new container, queue, job or index.

### Not checked

Whether employees can read each other's advances (bad news 1); Loan Approver's real Employee read; the size of DTC's Management profile; Grace's headcount and whether Payroll Entry shows the refusal text; whether Company keeps change history; the real report time; the page weight of the built screens. Left behind: this file only. No worktree, container or setting changed.

## §3 Requirements (redo for the 7 Dec route, design v7) - 7 Dec 2026

Labels: **proven** = I read the file or ran the command. **inferred** = drawn from what I read. **estimate** = a figure I did not measure. **not checked** = I did not look. Tier 1 (pay, money, personal data, migrate).
Read: `01b-ux-design.md` sections 5, 9b, 9c, 9d, 10; `prototype-v7/` (listed only: `index.html`, `app.js`); `deploy/compose/docker-compose.app.yml` lines 303-313. From worktree `.claude/worktrees/099-approvals-page` (HEAD `0d420080`, not origin/dev): `portal.js` lines 8215-8250 and 8960-9000, `inbox_api.py` lines 1203-1247, `field_app_limits.py` line 59. I ran no bench, container, dev or production command. No deploy command here.

### Bad news first

1. **P1, a rule that can be skipped: the Desk form's Submit does not run our portal function.** Proven: both surfaces are meant to share "the same server rules" (9d). Inferred: Desk Submit and the stock `/api/resource` path call the stock document save, not our endpoint. If the rules live only in the portal's decide endpoint, an approver (or anyone holding the role) can approve above what was asked, over the limit, or their own request, from Desk. The rules must sit where **both** doors pass: the document's own validate/submit step, scoped to loan and advance records only. The portal endpoint then just calls submit. This is also the cheapest shape (one copy of the rules, no second endpoint logic).
2. **P2, a cost the drawing creates: "the chip re-checks on every keystroke" (01b section 5, D-over-limit).** The within/over answer needs the salary, which never leaves the server (OPS-34). So each keystroke would be a server call on a 3G phone, per approver. The browser cannot work it out alone. Options in OPS-37.
3. **P2, `get_nav_counts` runs on every page load for every user** (proven, `inbox_api.py` line 1203; the portal comment says the bell asks it on every load). A new part adds a count to that call for all 440 people, most of whom are not Loan Approvers. It must cost them nothing (OPS-36).
4. **I measured nothing.** Nothing is built. Every number below is an estimate and says so.

### Rate limits (per endpoint)

Proven pattern: `_limited(SELF_KEY, "user", limit, window)` in `field_app_limits.py`, keyed on the signed-in user, POST only (Frappe's limiter skips any other method; slice 083 OPS-22 and 086 SEC-4 proved it by calling past the limit). Per user, not per IP: depots share one address. All numbers are **estimates**.

| Call | Method | Limit per user | Why this number |
|---|---|---|---|
| Open Approvals page (list incl. "Advances and loans") | read | none | Already fired on page open; a limit would refuse ordinary navigation (083 reasoning) |
| `get_nav_counts` | read | none (unchanged) | Same |
| Open the employee loan page | read | none | One call per open |
| Send request (extend `submit_advance_request`; proven it has no limit today, `@frappe.whitelist()` only) | POST | 5 an hour | One request, plus a retry after a failed send |
| Decide (approve or decline) | POST | 60 an hour | Month-start batch at one approver; 440 staff. Raise if a real approver hits it |
| Within/over re-check (OPS-37) | POST | 120 an hour | One call per pause in typing, not per key |
| Not accepted, employee | POST | 5 an hour | One request at a time |
| Not accepted, HR | POST | 30 an hour | HR may act for several people on a phone-call day |
| Mark paid / create deduction (HR, stock Desk actions) | stock | none new | Stock Desk calls; not ours |

Test each by **calling past the limit**, and prove the call is a POST. A refused call returns a plain sentence ("Try again later"). nginx is left alone (OPS-16 stands).

### no-store and caching

Same rule as OPS-9: `Cache-Control: no-store` on every new response (precedent `hr_api.py` line 840, proven earlier). The "within/over" word is pay-derived: never in `frappe.cache()`. Note: the new Approvals rows and the decide result carry the amount, the reason and the person's name. Test the header on each real response, not by reading the source.

### Queue or no queue

- **Proven (new):** `worker-default` runs `bench worker --queue default,short` (compose file line 305), so a job on `short` has a listener. This closes the "not checked" in my earlier §3. `worker-long` runs `long` only.
- **Rule:** all notices go on `short`, enqueued **after commit**, one job per recipient, with the record id as the only argument (OPS-14, 17, 25 stand). Bell rows are plain database writes and may go in the request.
- **Fan-out, inferred:** a request tells every Loan Approver; a Not accepted tells every Loan Approver and every HR Manager (01b section 10). DTC's Management profile size: **not checked** (needs a read-only count). Cap by counting people, not by guessing.
- **No new queue, worker, container or scheduled job.** The decide call and the Not accepted call do their database work in the request and return.

### Monitoring, error logs

- **Proven earlier, still the position:** `security.log` is empty on production (ALV-391, read 20 Nov). Whether it has reached main: **not checked**. A refusal or a 429 on a loan call leaves no trace. **Intentional trade-off at 440 staff**: expected refusals (over the limit, already decided, own request) are normal sentences and need no log. Only an **unexpected error** matters, and Frappe writes that to Error Log (standard, no setup).
- **Rule:** every unexpected failure in these calls, and any failed queued notice, lands in Error Log with the record id and the call name only. No amount, reason, note, name or salary in the title or the body (lesson 9).
- `scripts/check_workers.sh` and `worker-health.yml` (every 15 minutes) already cover a dead worker, so queued notices are not left unseen (proven earlier).
- **Not caught by anything:** a decided request whose notice never went out, and an approved, unpaid request nobody collects. The second is the 9c/D4 "HR hears when a loan is approved" notice; if Surbhi cuts it, nothing replaces it.

### Backups and retention

- Records are Employee Advance rows in the tenant's own database, so they are in the existing `bench backup --with-files` dump (runbook, proven earlier). No new volume or file. Nothing for nginx upload limits.
- **New data that is personal:** the employee's Not accepted note and HR's note are free text, held for ever with the record. Same rule as OPS-23: never delete, never tidy in a demo or cleanup script; "Not accepted" and "Declined" are statuses. Retention length is counsel's. Until then: keep, and say so in the release note.
- **Stock trap, re-read after the change:** stock Employee Advance gives Expense Approver a Delete right (earlier read). Read it back **after the migrate** on each site.
- A restore was never proved on a copy (not checked). OPS-22 stands.

### What the migrate adds

All of it is configuration or customisation (rungs 2 and 3). No DocType, no app, no image change, no worker.

| Added | Where | Risk | Label |
|---|---|---|---|
| Custom Fields on **Employee Advance**: type (advance or loan), months, approved amount and months, decision note, Not accepted flag, by, when, who-for note, HR-marked flag | Employee Advance | `ALTER TABLE` on a small table: seconds (estimate). Custom Field creation commits mid-migrate (memory `custom-field-alter-table-commits`). **Never a Custom Field that redefines a stock hrms field name** (lesson 7); run `scripts/check_app_integrity.py` | inferred |
| Custom Fields on **Company**: the nine policy numbers and "HR may mark a request as not accepted" | Company | Company is read on many pages. A new column adds no query on its own, but anything that reads these on Home breaks slice 044 (OPS-33) | inferred |
| Role **Loan Approver** | Role | Harmless alone. Giving it to people is a **per-tenant data step**, not a migrate step. At DTC: the Management Role Profile. A role profile silently undoes a direct `add_roles` (memory), so add it to the profile and re-save the users | proven (memory, a note) |
| Custom DocPerm rows on Employee Advance (owner, Loan Approver, HR Manager; Delete removed from Expense Approver) | Employee Advance | Memory says one level-1 Employee permission is deleted on every migrate at DTC. **Read every permission row back after migrate on each site.** Whether ours survive: **not checked** | proven (memory), not checked here |
| Salary components for advance deduction and loan EMI | Salary Component | Creating a component is global; attaching it to a Salary Structure is per-tenant data. Must be safe to run on every migrate (skip if present, never overwrite a tenant's edit). Which structures at DTC and Grace get it: **not checked** | inferred |
| No new DocType | | So the two registrations (en.csv, `subscription.py`) are not needed. Whether the **feature** needs a `subscription.py` plan entry for these tenants: **not checked**, ask the engineer | inferred |

**"Done on all sites" is a claim to count** (lesson on scope words; 1,780 queued deletes once stopped a migrate halfway). Name the number of sites the migrate ran on and read the new fields on a site of each tenant. A migrate that fails on one site must be seen, not read as a green deploy.

### Rows (Decision column left for Surbhi)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-36 | Add `advance_loan_approvals` as one more part of `get_nav_counts` and the Home "Needs you" key, and make it return 0 **with no database read** for anyone who lacks Loan Approver (check the roles already loaded for the session). Add it to the `APPROVAL_PARTS` total so the badge does not undercount. Run `test_no_repeat_queries_044`: Home must not ask the same question twice and must not add a statement for non-approvers | 440 people load this call on every page; ALV-592 broke on exactly this | Slower start-up for everyone, or a red CI, or a wrong badge | P2 | |
| OPS-37 | The within/over chip: the **list call returns the chip for the amount as asked** (one salary read for the page, not per row). When the approver edits the amount, re-check with **one POST after a pause in typing (about 600 ms), limit 120 an hour**, never per key; or only when the approver leaves the box. The Approve press is re-checked on the server anyway. The figure itself never travels | Pay stays on the server; 3G budget is round trips | A call per keystroke; or a browser copy of the rule that leaks pay | P2 | |
| OPS-38 | Put the approve rules (not more than asked, within limit, months 2 to the maximum, no self-approval, no decision once Declined or Not accepted) in the document's own submit step, for loan and advance records only. The portal decide endpoint and the Desk Submit both go through it. One test per rule, run through **both** doors | A Desk or REST submit skips a portal-only check | Approve above the ask, over the limit, or own loan, from Desk | P1 (money) | |
| OPS-39 | Decide is a POST with `_limited(SELF_KEY, "user", 60)`; it takes the row lock and accepts the first decision only. The stale-row sentence must keep the words "already been decided" (the page's `apGone` matches on them) | Several approvers click together; the page drops a row only on those words | A double decision, or a stuck row on screen | P1 (money) | |
| OPS-40 | Not accepted: the server refuses it (a) after payment (checked under the same row lock, and the payment step must refuse a Not accepted record, so a payment and a Not accepted at the same moment cannot both win), (b) from HR when the Company tick is off, read on the server at the time of the call, (c) from anyone who is neither the owner nor HR. POST, `_limited` 5 an hour (employee), 30 an hour (HR) | A hidden button is not the gate (9c says so). A race between payment and Not accepted is the one place money could move after the employee said no | Money paid after "Not accepted"; HR overrides a company rule | P1 (money) | |
| OPS-41 | Read the Company tick **back after HR saves it** and say the value. Do not cache it. A change applies to the next call only. Check whether Company keeps a change history (not checked); if not, say so in the release note | One tick moves who can cancel a loan | No record of who changed it | P3 | |
| OPS-42 | Not accepted notices (4 rows in 01b section 10): `short` queue, after commit, one job per recipient, record id only, fixed text, no note in the message. A failed notice never rolls back the Not accepted | Notes are private free text; shared handsets; Redis keeps job arguments | A private note in Redis or on a lock screen; a failed mail undoing the employee's "no" | P1 (personal data) | |
| OPS-43 | Employee's and HR's Not accepted note: readable by the owner, Loan Approver and HR Manager only, through the portal **and** the stock REST path (OPS-30 stands and is now more urgent). Check that the Version history does not hand the note to anyone else (track-changes setting: not checked) | The note says why a person refused money | Colleagues read it | P1 | |
| OPS-44 | Rate limit by **user**, never by IP, on every row of the table above. Prove each by calling past the limit, and prove the call is a POST (a no-argument call goes out as a GET and is never limited) | Proven trap in this repo (083 OPS-22) | A limit that looks applied and is not | P2 | |
| OPS-45 | `Cache-Control: no-store` and no `allow_guest` on every new call (Approvals list, decide, Not accepted, re-check). Test the header and a no-login call on the real response (OPS-9, 10 stand) | Amounts, reasons and names are in these responses | Pay-derived or private data cached or open | P1 | |
| OPS-46 | Report: keep OPS-31 (per-person `get_additional_salaries`, wrapped per person, timed on a copy against 3 s; batch only if it misses). New here: the report shows deduction amounts per person, which is pay, so its role list is the same as the existing payroll reports and the export right is not wider (not checked which roles; ask security) | Pay data; one bad row must not blank it | Report open to the wrong people; one error hides everyone | P2 | |
| OPS-47 | Slip-submit match check: keep OPS-32 (compare non-engine deductions to `get_additional_salaries` only; time 94 submits on and off). New here: the refusal text names one person's figures, so it goes to the slip's error message only, **never** to Error Log or a log line; and Payroll must show a count of "not submitted" after a run, or a refused slip is a silent miss (background runs above 30 slips, proven earlier) | Money; silent misses | A person left unpaid or unreduced, unseen | P2 | |
| OPS-48 | Migrate: Custom Fields, Custom DocPerm, the Role and the salary components must each be safe to re-run (skip if present). After the migrate, read back on a site of each tenant: the new fields exist, every permission row on Employee Advance (Delete gone from Expense Approver), the Role exists, the components exist. Count the sites the migrate ran on. Rehearse on a copy of real data first (`REHEARSAL.md`) and take a fresh `--with-files` dump with its size (OPS-22 stands) | Memory shows migrate deletes a permission row; a green deploy is not a landing | A permission silently gone, a site left behind, no way back | P1 before main | |
| OPS-49 | Run `scripts/check_app_integrity.py` and the CI static checks. No Custom Field may reuse a stock field name | Lesson 7 | A broken setup wizard on every new tenant | P2 | |
| OPS-50 | Never delete loan or advance rows, notes or Version rows in any cleanup or demo script; retention waits for counsel (OPS-23 stands) | Money and personal records | A lost record or an unlawful delete | Recommend | |

OPS-14 to OPS-35 not listed above stand as written in the 7 Dec §2 table. OPS-36 to OPS-50 are the new set for design v7.

### Subtract pass

Removed from my first draft: a rate limit on the read calls (ordinary navigation would be refused), a new logging layer for refusals (normal sentences need no log; Error Log covers the unexpected), a scheduled job to chase unpaid approved loans, a nightly report cache, a batched report query, and an nginx rule. I added no container, queue, worker, job, DocType, index or cache. Nothing else cut.

### Not checked

Size of DTC's Management profile and the HR Manager count; whether ALV-391 is on main; whether our permission rows survive a migrate; whether Company keeps change history; whether Employee Advance tracks changes; which roles read the existing payroll reports; which Salary Structures take the new components; whether the feature needs a `subscription.py` entry; whether the worktree matches origin/dev. I did not read `prototype-v7/app.js` beyond its listing; I read the design text. Left behind: this file only. No container, worktree or setting changed.

**Decision, 7 Dec 2026, Surbhi:** "go with the DevOps recommendations". OPS-36 to OPS-50 are adopted as recommended, including the starting rate limits (request 5/h, decide 60/h, Not accepted 5/h employee and 30/h HR, limit re-check 120/h). Earlier OPS-30 to OPS-35 (§2) are also adopted as recommended.

## §4 Strategy - 7 Dec 2026

Labels: **proven** = I read the file or ran the command, named. **inferred** = drawn from what I read. **estimate** = not measured. **not checked** = I did not look. Tier 1 (permissions, pay, personal data, migrate).
Read: the engineer's `00-impact-analysis.md` (untracked in the shared checkout, written against `origin/dev` `0d420080`), `02-functional-spec.md` sections 4 and 9, my own §1-3 (OPS-1 to OPS-50, adopted 7 Dec). Code read with `git show origin/dev:<path>` (`0d420080`, fetched today): `hooks.py` (`after_migrate`, `after_install`), `module_access.py`, `employee_field_rights.py`, `subscription.py` (`blocked_doctypes`), `deploy.yml`, `ci.yml`, `REHEARSAL.md` headings, `scripts/ci_test_part.py`, `hrms/hrms/setup.py`, the Employee Advance Summary report files. Frappe source read **read-only** in `alv585-bench` (another session's container, image `dev-52f54cf`, Frappe v16.35.0; one `grep` and `sed`, nothing written). Worktree `alv585-employee-documents` read with `git diff origin/dev...HEAD`. Shared checkout `/Users/mac/hr-app`, branch `dev`. No dev, production or deploy command. No docker command that changes anything.

### Bad news first

1. **P1, a gap in both the spec and the engineer's plan: the role "Employee Self Service" is not named anywhere.** Proven: `hrms/setup.py` lines 637-668 give that User Type `Employee Advance: read, write, create, delete`. Proven (Frappe v16.35.0, `user_type.py`): saving that User Type **rewrites its Custom DocPerm rows** to exactly those flags (`on_update` calls `add_role_permissions_for_user_doctypes`). `hrms.install.after_install` creates it (`setup.py` line 21 calls `add_non_standard_user_types`). This is where your "Employee Self Service" row at DTC comes from. Two consequences:
   - **The employee can delete their own request today** (ESS has `delete`). Draft rows can be deleted, which breaks SEC-10 (rebuildable a year later) and OPS-50.
   - **Whatever 0b does to that row can be undone** the next time anyone saves the User Type, or an hrms upgrade re-runs `create_user_type`. Nothing in our code or logs would show it.
2. **P1: OQ-E1's default ("Summary report: System Manager only") cannot be true as written.** Proven: the report reads with a raw `frappe.qb` query (`employee_advance_summary.py` lines 106-141). No hook, no User Permission applies. Proven (`query_report.py`): opening it needs the report's role **and** the `report` right on Employee Advance. The spec keeps System Manager at no right on that doctype. So either System Manager cannot open it, or System Manager gets the right and then reads **every company's advances and reasons** through a door our hook cannot close. See my answer to OQ-E1.
3. **P2: "Custom DocPerm export defaults to 1."** Proven in memory (`dtc-own-roles-export-joiners`, checked in Frappe 16.33.1): any row written without an explicit `export: 0` silently grants export. Slice 098 hit this and the review caught it. Neither the spec nor 0b says it. Rows 0b writes must set export, and every right the table does not grant, explicitly, then be read back.
4. **P2: the slip check, as drawn, can stop DTC's payroll by its own bug.** Fails closed on mismatch is right. Failing closed on an **unexpected error** is not (OPS-52).
5. **P2: nobody has read the other nine tenants' rows.** T-4 is still open for every site except the DTC read you gave me. I am not assuming they match DTC.

### Where I agree with the engineer

| Point | Why |
|---|---|
| No image, Dockerfile, compose, nginx, new queue, worker, job or flag | **Proven:** the engineer's file list names none of `deploy/`, `Dockerfile`, `.github/` or `nginx.conf`. **Proven:** `worker-default` runs `--queue default,short` (compose line 305, read in §3), so notices on `short` have a listener. Everything ships as code in two apps already in the image. **Inferred, not tested: the pieces will not need a compose change. If a build step shows one, I will say so.** |
| Rung 3 (hooks, Custom Field, Custom DocPerm, Custom Role). No `hrms` source edit | Matches OPS-1 and the fork rule. |
| Registered in **both** `after_migrate` and `after_install`, never a patch | Proven: both lists exist in `hooks.py` and `employee_field_rights.apply` sits in both. A fresh CI site never runs a migrate. A patch runs once and is marked done on a fresh install. |
| Read the rows first, never blanket-delete; run twice and diff | Right. It is the step that matters most. |
| Hook must test the HR Manager role first because `permitted_companies` returns every company to a System Manager | Good catch. Needs its own test (a System Manager with no other role reads zero rows). |
| Per-person wrap in the report; no change to `month_summary` | OPS-31. |
| Own worktree `slice/095-loans` from a fresh `origin/dev`, own `alv095-*` stack | Proven today (read-only `docker stats`, 7 Dec): 9 other app containers on 3 slice stacks plus `hrlocal-*` and `recruitment-ai-*` use about **2.6 GB of the 7.75 GB** Docker has. A fourth slice stack at about 0.6 to 1 GB fits. Disk 657 GB free of 932 GB (`df`). I could not read `docker system df` (it timed out at 120 s; I stopped it). |
| Production and dev never touched from the build | Yes. |
| Nothing blocks piece 0 on the engineer's own stack | Yes. |

### Where I disagree, or add to the engineer

| # | Engineer says | I say | Why |
|---|---|---|---|
| D-1 | 0b lists Employee, Loan Approver, HR Manager, Expense Approver, Salary Approver | **Add Employee Self Service, and prove the rights hold when that row is at its stock values.** | Bad news 1. The controls that must carry the weight are the **hook pair and the document rules**, not the rows. Rows are the second lock. Test: save the User Type, re-read the row, run the full door matrix again, and watch it still pass. |
| D-2 | OQ-E1: System Manager only (Custom Role) | **Close it to everyone except Administrator.** | Bad news 2. Proven (`report.py` `is_permitted`): a Custom Role **replaces** the report's own roles, and **an empty list lets everyone in**. So name System Manager in the Custom Role, grant no `report` right on the doctype to anyone, and test that System Manager, HR Manager, Employee and Expense Approver are all refused, Administrator is not. 0 advances exist, nobody loses a report they use, and HR reads requests from the company-scoped Desk list. |
| D-3 | Copy stock rows first where a tenant has no Custom rows | **Use Frappe's own `add_permission` and `update_permission_property`, as `employee_field_rights.apply` does. Do not hand-write DocPerm rows. Do not build a copy-first branch.** | Frappe copies the stock rows itself when it adds the first custom row. **Inferred:** every site where hrms ran `after_install` already has Custom rows on Employee Advance, because creating the ESS User Type adds one (and copies the stock rows). If so the "no rows" case does not exist. One read on the engineer's fresh stack settles it. If it holds, the branch is dead code. |
| D-4 | `loan_deductions` check, fails closed | **Short-circuit when there is nothing to check, and fail open with an Error Log line on an unexpected exception.** | Nothing on the slip and no live row for the two components is the case for nearly every slip. Return at once. An error in new code must not stop a month's pay at DTC. The old behaviour was "no check", so opening is not a loss. A **mismatch** still refuses. Error Log line carries the slip name only (OPS-47). Engineer to confirm. |
| D-5 | Create the two Salary Components "if missing, never overwritten" | **If the name already exists, check its type and "Depends on Payment Days". If it is not a Deduction with payment days off, stop for that site and name it.** | A tenant could already hold a component with that name (not checked on any site). Silently adopting it would scale the EMI by attendance, which is the exact fault AC-90 prevents. |
| D-6 | `plan` gating not mentioned | **Run `module_access.sync_site` on the test site after 0b, and read the rows back.** | Proven: `sync_site` is **not** in `after_migrate`; it runs on a plan change and on provisioning. Proven: `blocked_doctypes` is deny-by-default and derived from modules, so Employee Advance can be denied on a tenant whose plan withholds that module. **Inferred:** `sync_permissions` then deletes every non-exempt row on it and snapshots them, which would delete ours until the next migrate. Not checked which tenant plans withhold the HR expenses module. |

### Migrate risk, row by row

| What the migrate writes | Risk | What I recommend |
|---|---|---|
| Custom Fields on Employee Advance (about 19) | Small table; `ALTER TABLE` in seconds (estimate). Custom Field creation commits mid-migrate (memory). A name clash with a stock field | Prefix `alvoraa_` (engineer agrees). `scripts/check_app_integrity.py` before every commit (OPS-49). Time it on the copy; do not trust my estimate |
| Custom Fields on Company (10) | Company is read on many pages. The column adds no query; a read of it on Home would (ALV-592) | `test_no_repeat_queries_044`, `test_scale_flatness_044`, `test_home_076`: read the statement counts, not only the green |
| Role Loan Approver | `desk_access` 1 is the exception to hooks lines 919 and 1036 that force Desk off for other roles (engineer, proven) | Re-run the later fix-up after the migrate on the test site and read `desk_access` (AC-15). Add the role to the "Management" Role Profile **after** release as a data step, then read one user back |
| Custom DocPerm on Employee Advance | See below. The one row that can really hurt | See below |
| Two Salary Components | D-5 | D-5 |
| Registration in `after_migrate` | Proven: `bench --site all migrate` runs under maintenance mode for every tenant (`deploy.yml` 561-572). **A function that throws on one site stops the migrate there and later sites are skipped** (the 1,780-deletes lesson) | Guard first (`if not frappe.db.exists("DocType", "Employee Advance"): return`, as `employee_field_rights.apply` does). **After the deploy, count the sites** the migrate reached and read the new fields on one site of each tenant. A green run is not a landing |

**The permission rows, the answer to your question.**
- **Proven (read today at `0d420080`): the `after_migrate` code that deletes permission rows is scoped to Employee only.** `employee_field_rights.apply` deletes Custom DocPerm rows for Employee at level 1 (not HR Manager) and level 3 (not an HR role). It touches no Employee Advance row. So "migrate has deleted permission rows" in memory is true of that routine and **does not by itself threaten ours**. I did not find another `after_migrate` entry that deletes Custom DocPerm rows (`module_access` deletes in `sync_permissions`, `repair_unrecorded_restrictions` and `release_permissions`, none of which is on `after_migrate`).
- **Three things can still undo our rows, and each needs a test:** (1) an ESS User Type save (D-1); (2) a plan change running `sync_site` (D-6); (3) a person in Desk's Role Permission Manager. Number 3 is the same as any rule on any doctype; I do not propose a guard, because every migrate re-applies ours.
- **Read the permission state twice, so the migrate cannot be blamed or blamed wrongly:** dump every Custom DocPerm row on the site, migrate, dump again, and diff by row name. **The expected diff names only Employee Advance rows.** An unexpected change anywhere else is the finding. This is cheap and answers the question for good.
- **One-way step:** deleting the Expense Approver row (and cutting flags on others) has no undo in Frappe. **Before the DTC migrate, write the five current rows, every flag, into the release note.** That is the undo, as with ALV-597.
- **Row-writing rules for the engineer:** set `export` explicitly (bad news 3); set `if_owner` and `permlevel` explicitly; never insert a row with a blank `parent` (it is silently inert, memory); never create a second row for the same role and level; read the row back from the database after saving.
- **Where a tenant has no loan activity at all** (0 Employee Advance rows on every one of the 10 sites, proven by the engineer's count of 7 Dec): nobody loses a feature they use by the tightening.

### Dry run on a copy of DTC and PPJ

**Bad news: I do not know that a DTC copy exists on this machine.** A DTC dump needs the production site's backup. Taking a fresh one on the server writes to production, so it is Surbhi's word. **Not checked:** what the deploy workflow's pre-deploy backup (`deploy.yml` line 304, to an S3 bucket) holds, or whether I can read it.

| Step | Where | What it proves | Needs |
|---|---|---|---|
| 0 | Engineer's own stack, on the CI-shaped empty site | After `install-app`, the rows on Employee Advance (the ESS row, plus copied stock rows). Settles D-3 | Nothing; the engineer |
| 1 | Same site, add the five DTC rows exactly (including a `Salary Approver` role), migrate **twice**, diff the full Custom DocPerm table | Idempotent. Only Employee Advance rows change. Flags read back one by one | Nothing |
| 2 | Same site, save the ESS User Type, `sync_site`, re-run the door matrix | D-1 and D-6 | Nothing |
| 3 | **PPJ copy** on the local bench (memory: `ppj.localhost` carries 625 Custom DocPerm rows across 351 doctypes; **not re-read**) | A busy tenant: the diff is still Employee Advance only; migrate time | Surbhi's word to use the shared `hrlocal-bench` read-only, or an engineer-owned restore |
| 4 | **DTC copy** from a dump, restored into a throwaway stack by the `REHEARSAL.md` steps (sections 3 to 7), run on the **same image tag the release will use** | Real rows, real data, migrate time with `--site` set, Role Profile push, report time on 94 people | **A dump. Surbhi decides where it comes from.** My recommended default: the newest pre-deploy backup already in the bucket, so production is not touched at all |

Step 4 is **P1 before main** (OPS-22, OPS-48 stand). Steps 0 to 3 are before dev. Time the migrate with and without the new code on the same copy and write both numbers here. **Nothing is measured yet.**

### CI gates

**Recommend adding no new script and no new workflow step.** Every gate the slice needs is a test in a module that CI already runs, or a check already in `ci.yml`.

| Gate | Exists today | What the slice adds |
|---|---|---|
| App integrity with and without a bench (`ci.yml` lines 114, 671) | Yes | Nothing. It catches a stock-name clash and a wrong import |
| Front-end API paths resolve (`check_api_paths.py --max 0`, line 108) and portal handler / undefined-identifier checks | Yes | Nothing. They will fail if `portal.js` calls the changed `submit_advance_request` wrongly |
| Inbox `PartDefinitionError` test, `test_frame_endpoint_registry_034` (no `ignore_permissions` in `inbox_api.py`) | Yes | The pins updated in the same commit |
| Fresh-site install on CI (`ci.yml` 628-657) | Yes | The migrate test reads the rows after `after_install` there, which is the only CI proof that registering in `after_install` worked |
| New Python test modules | Run automatically: `ci_test_part.py` gives a new file the median weight (proven, its docstring) | Nothing to edit. Refresh `ci_test_timings.json` only if a part runs long |
| Two-connection tests, break-on-purpose tests | n/a | Engineer's list stands. The ones I want named in the PR: door matrix with ESS row at stock values (D-1), Summary report refused to every role but Administrator (D-2), `export` on every row we wrote is 0 (bad news 3), a System Manager alone reads 0 rows, a **blank Company policy** shows the advance-only page, slip check short-circuit and fail-open (D-4) |
| A new "static" check script | No | **Not recommended.** The `export` trap is better caught by a test of the result than by a pattern match over source |

### Version pinning

**None.** No new app, no new package, no Frappe bump. `scripts/check_version_pins.py` is unchanged. One caution: the engineer's stack runs Frappe **16.35.0** (proven in `alv585-bench`); memory records **16.33.1** on `hrlocal-bench`. I did not read what production runs. The dry run must use the release's own image tag, and the code uses Frappe's own `add_permission`, `update_permission_property` and `get_valid_perms` behaviour, so a test should assert the result, not the source.

### The slice-100 clash, and OQ-E5

**Proven today:** slice 100 is not on `origin/dev`. Worktree `alv585-employee-documents`, branch `alv585-employee-documents`, has 10 commits ahead (head `1ec1f429`) and its diff adds a seventh inbox part, `documents`, to `PARTS`, `ROW_KEYS` and `parts()`, and a `documents` term in the bell total. It also edits `hrms/hrms/hooks.py` and an Employee Document doctype, so it carries a migrate of its own.

- **My answer: agree with the engineer: slice 100 lands first.** It is built and under review; 095 has no code. Landing second is the cheaper side because the second author owns the rebase.
- **A small change to the plan.** Do **not** make piece 3 wait with the engineer idle behind it. Build in this order: **0, 1, 2, 4, 5, then 3 and 6 together** (3 and 6 are the pieces that touch `inbox_api.py`). Piece 4 (HR steps) and 5 (DTC payroll) do not touch the inbox. By the time 3 starts, slice 100 has probably landed.
- **If it has not** by then, the engineer stops and asks Surbhi. The fallback is that 095 goes first and slice 100 rebases. The rebase is mechanical: one tuple in each of three lists and the pins.
- **Expect a second, plainer conflict.** Both sessions will append at the **end** of `hooks.py` lists (`after_migrate`, `after_install`, `doc_events`). Git will flag it where two appends meet. Fix by keeping both lines. Not a risk, a minute of work. Say out loud which commits came in (CLAUDE.md section 1).
- **Release effect:** both bring a migrate. They can ship in one deploy or two. I recommend **one dev push per group below**, not one per piece (CLAUDE.md section 1: six pushes in an hour once cancelled each other's deploys).

### Install and deploy order (all for Surbhi to decide, nothing runs from here)

| Push | Pieces | Why this boundary |
|---|---|---|
| **Local only** | 0a to 0e with the tests, on the engineer's stack | Piece 0 can start the day it is approved. It has no dependency |
| **Dev push 1** | 0 and 1 (lock, rows, role, Custom Fields, components, Company guard) | The only push whose migrate **changes permissions on live-shaped data**. Prove it alone on dev first. It adds no screen, so it cannot confuse a tester. **Gate: step 3 of the dry run, and the Custom DocPerm diff read on dev** |
| **Dev push 2** | 2, 4, 3, 6 (employee page, HR steps, approver surfaces, notices) | User-facing. After slice 100 has landed |
| **Dev push 3** | 5 (DTC report feed and slip check) | **The one piece that can stop a payroll.** After a measured run on a seeded 94-person copy (OPS-31, 32) |
| **Main** | One release, on Surbhi's word, in the night window, **not on a DTC payroll day** (the date: **not checked**, ask) | Gate: dry run step 4 done and its numbers written here, fresh `--with-files` dump taken and sized (OPS-22) |
| **Not part of any deploy** | Loan Approver into the "Management" Role Profile; the account on both components per company; DTC's four policy values; counsel C-1 to C-8 | Per-tenant data steps. Blank policy must leave the page advance-only (a test) |

Piece 0 is **not urgent for data safety**: 0 advances exist on all 10 sites (engineer's count), so no reason is being read today. It is urgent for **honesty**: the screen's promise "Your manager cannot see this" is only true after it. So do not ship the loan screen to anyone before piece 0 is on that environment.

### Rollback (written now, tested later)

- **Additive pieces** (fields, role, components, Company fields): leave in place. Harmless to the old image.
- **Code:** redeploy the previous image tag with migrations off (lesson 20). The tag must exist in the package the deploy pulls from: **not checked, §5.**
- **What does not come back by itself:** the Expense Approver row and any flags we removed. Undo is the five-row note above, applied by hand. After a code rollback the old hooks are gone, so **the read lock is gone but the tightened rows stay**: a safe direction (stricter than before), not an open door.
- **Time:** about 7 minutes (7 min 09 s on production, 6 min 54 s on dev, read from run logs on 22 September, **not re-measured**). The `bench version` loop is still in `deploy.yml` at lines 529-532 (proven, read at `0d420080`).

### Your two open questions

- **OQ-E1, Summary report:** **Closed to everyone except Administrator**, not "System Manager only" (D-2). Agree with the engineer's reason (no vendored edit; nobody uses it today) and disagree with the wording, which would give System Manager a right that exposes every company's advances. The report's workspace links will go dead; that is fine and should be said in the notes.
- **OQ-E5, land order:** **Slice 100 first**, build 3 and 6 last, ask Surbhi if 100 is not on `dev` by then.
- **Also, on OQ-E9 (T-4):** agree it is a hard gate on any live tenant. I would also add Employee Self Service and Role Permission Manager edits to what the read lists: the full row for every role on Employee Advance, flag by flag.

### Rows (Decision column left for Surbhi)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-51 | Add the **Employee Self Service** role to 0b. Remove its `delete`, `write`, `share`, `export`, `report` on Employee Advance. Prove the read lock and document rules hold with that row at its stock values, after a User Type save | Bad news 1; the stock User Type rewrites those rows | An employee deletes their own request; SEC-10 and OPS-50 broken; rows silently reverted | P1 | |
| OPS-52 | Slip-submit check: return at once when neither slip nor live rows hold the two components; on an unexpected error, write the slip name to Error Log and let the submit go; refuse only on a real mismatch | An error in new code must not stop DTC payroll | A bug halts a month's pay | P2 | |
| OPS-53 | Summary report: Custom Role naming System Manager, no `report` right to any role on the doctype, tested refused for every role but Administrator. Never leave the Custom Role empty | Bad news 2; empty means open | Company-wide advances and reasons readable through a raw query | P1 | |
| OPS-54 | Write every row with Frappe's own `add_permission` / `update_permission_property`; set `export`, `if_owner`, `permlevel` explicitly; read each row back from the database; test `export` = 0 on every row we wrote | Bad news 3 | Silent export right on loan data | P2 | |
| OPS-55 | Before any live migrate: write the five DTC rows (every flag) into the release note. After: diff the whole Custom DocPerm table by row name; the diff names only Employee Advance rows | Row delete has no undo; settles whether a migrate deleted anything else | A permission lost with no record | P1 before main | |
| OPS-56 | Name collision on the two Salary Components: check type and payment-days flag when the name exists; stop for that site if wrong | Silent adoption would scale an EMI by absence | Wrong deduction | P2 | |
| OPS-57 | After 0b, run `module_access.sync_site` on the test site and read the rows back. If our rows go, register the function with the plan-change path as well, or document the re-run command | `sync_site` is not on migrate | Rows vanish on a plan change | P2 | |
| OPS-58 | Deploy in the three dev groups above; one main release, in the night window, off DTC payroll days | Fewer cancelled deploys; the payroll piece last | A payroll run hit by an untested check | P2 | |
| OPS-59 | Dry run step 4 (DTC dump into a throwaway stack by `REHEARSAL.md`) before main. Source of the dump is Surbhi's call; default is the existing pre-deploy backup | Real rows and real timings | Migrate surprise on production | P1 before main | |
| OPS-60 | Build 0, 1, 2, 4, 5 first; the inbox pieces (3, 6) last, after slice 100 lands. If it has not, ask Surbhi | Avoids an idle build and a double fix of the pins | A rebase at the end | Recommend | |
| OPS-61 | Count the sites a migrate reached and read the new fields on a site of each tenant after any deploy. Do not trust a green run | Scope words are claims | A site left behind | P1 at release | |

### Subtract pass

**Removed from my first draft:** a "dedicated CI check for `export`" (a test of the result does it), a `permission_health` hook (not needed: migrate re-applies), a monitoring job for dead rows, a separate read of the other 9 tenants beyond what T-4 asks, and any deploy-file change. **Added nothing** that needs a container, queue, job, index, cache, flag or script. **Not removed:** OPS-55 and OPS-59, because they guard a one-way step.

### Not checked

Rows on the nine tenants other than DTC; which tenant plans withhold the HR expenses module; whether Salary Components with the two names exist anywhere; what the pre-deploy S3 backup holds and whether I can read it; DTC payroll dates; the Frappe version production runs; whether the previous image tag exists in the package; the migrate time; any measurement of the report or slip check. I did not re-run your 7 Dec count of DTC's five rows; I used it as given. Left behind: this file only; no container, setting, worktree or site changed. A read-only `find` in `alv585-bench` that I started too wide timed out and was stopped; I checked afterwards that no `find` process remained inside the container.


---

## §5 Release readiness - 8 Dec 2026

Labels: **proven** = I read the file or output, named. **inferred** = drawn from that. **not checked** = I did not look. Tier 1 (pay, permissions, migrate).
Read: worktree `/Users/mac/hr-app/.claude/worktrees/095-loans`, branch `slice/095-loans`, HEAD `d2ccf1ed`, scope `git log 389457d9..HEAD` (17 commits, 71 files). `git fetch origin dev` today: `origin/dev` is still `389457d9`, nothing incoming. Files read: `03-implementation-notes.md` (all rounds), `04-test-report.md` (R0, section 3, R6), my §1-§4, `hooks.py`, `advance_loans.py`, `advance_access.py`, `deploy.yml`, `REHEARSAL.md`. I ran no docker, server, dev or production command. **Every command below is quoted, not run.**

### Verdict: READY WITH CONDITIONS (to push to dev). NOT READY for main.

### Bad news first

1. **P1 before main: nothing has run on a copy of real data.** The migrate was run three times on one fresh CI-shaped site (`ci_site`, 1 m 33 s, 1 m 35 s, 1 m 29 s; proven, test report section 3.1). **Sites reached: 1.** DTC's rows, the other nine tenants and the Role Profile push are **not run** (OPS-55, OPS-59, OPS-61 are open).
2. **P1 before main: pieces 3 and 6 are not built.** Proven (notes, "Not built"): no approver page in the portal, no Approve/Decline buttons, no notices. A Loan Approver would decide only on the Desk form, and nobody is told a request is waiting. **Inferred:** if loans were switched on at DTC today, requests would sit unseen. The Company policy is blank by default and a blank policy leaves the page advance-only (a test, §4), so shipping the code does not switch loans on.
3. **P2: the migrate removes one DTC permission row for good** (Expense Approver on Employee Advance; the total went 479 to 478 on the test site; proven). Frappe has no undo. The five DTC rows must be written into the release note first (OPS-55).
4. **P2: base pay report at DTC size is not proven.** D6 was timed with **no Attendance rows** (proven, test report R6; notes say "no attendance"). The loan feed now costs about 0.01 s at 460 people. The base report is 2.0 to 2.3 s at 460 here and **costs about 3 queries a person (1,390 in all)**, which will be worse with real attendance. That is ALV-615 and it is not in this slice.

### 1. Rollout, local to dev to main

| Step | What | Gate | Needs Surbhi's word |
|---|---|---|---|
| Local | Done: the engineer's `alv095-*` stack. 46 DOM tests, 1133 integrity checks, Python modules green except the one red-on-purpose Desk test (ALV-614) | - | - |
| Dev | One push of the whole slice (not per piece). The Deploy workflow runs `bench --site all migrate` on dev (proven, `deploy.yml` 570) | Dry run steps 0-3 below read first; migrate sites counted; checks in section 4 | **Yes** |
| Main | One release, night window, **not on a DTC payroll day** (date **not checked**, ask) | Dev checks green for a day of real use; dry run step 4 (DTC copy) done and the two timings written here; five DTC rows in the release note; fresh `--with-files` backup taken and sized | **Yes, and only after she has tested on dev** |

**What the migrate does on each tenant** (proven: `advance_loans.after_migrate` registered in `after_migrate` and `after_install`, `hooks.py` 947 and 1066; it returns at once if the Employee Advance DocType is missing):

| Write | Detail | Safe to repeat | Harmful if left behind |
|---|---|---|---|
| Role **Loan Approver** | Desk access on; read, write, submit on Employee Advance only | Yes (3 migrates, same digest) | No. Nobody holds it until added |
| Custom Fields on Employee Advance and Company | Company holds the per-company policy (blank = advance-only page); Employee Advance holds the loan fields | Yes | No. Extra columns on small tables. Blank policy means nothing reads them |
| Property Setter `ignore_user_permissions = 1` on `Employee Advance.employee` | Fixes D1 | Yes (checked first) | No. Only Frappe's own narrowing on one field; the row filter still decides |
| Salary Components **Advance Recovery**, **Loan EMI** | Deductions, not scaled by payment days, in no structure. A same-named component of the wrong type stops that site and writes Error Log "salary component clash" | Yes | No. Not in any structure, so no slip uses them until HR adds a deduction |
| Custom DocPerm rows on Employee Advance | `export` 0 on every row; Employee, Employee Self Service, HR Manager, Loan Approver, Salary Approver; **Expense Approver row deleted** | Yes | The deleted row is the only one-way change |
| User Type rows (Employee Self Service) | Re-applied after any User Type save (tested after a real save) | Yes | No |
| Custom Role on the Summary report | System Manager only, no `report` right to anyone: closed to all but Administrator | Yes | No. Workspace link goes dead; says so in the notes |

**0 Employee Advance rows on all 10 sites** (read-only count by the engineer, 7 Dec; I used it as given and did **not** re-run it). So no existing request can be mis-read or lose a right. Re-run that count on the day of the release (OPS-61).

**DTC's five hand-made Custom DocPerm rows.** Proven (test report): a test carries the five rows through the migrate; only the Expense Approver row goes, Salary Approver ends with all rights off. **Not proven on DTC itself.** Before the DTC migrate, dump the five rows, every flag, into the release note. That note is the only undo.

**DTC "Management" Role Profile needs Loan Approver added by hand. Not part of any deploy.**
- **Who:** Surbhi, or whoever she names who holds System Manager. **When:** after main is deployed and the migrate has created the role, and **only when loans are to be switched on** (after pieces 3 and 6 and counsel's C-1 to C-8 are settled). Not on the dev push.
- **How:** Desk, Role Profile, "Management", add Loan Approver, Save. Then read one user's roles back. Memory: a Role Profile silently undoes `add_roles`, so edit the profile, not the user.
- **Known trap (notes E8/D9):** Management has 1 enabled user, with no Employee User Permission. Nobody else can approve that person's own request. **Not solved**; Surbhi should know before she names approvers.

### 2. Dry run on a copy (for Surbhi to approve; none run by me)

**Warning on `REHEARSAL.md` step 3:** it runs `bench backup` inside `compose-backend-1`. By my brief `compose-*` is **production**. That would write on the production volume. **Do not use that line.** (Not checked: whether `compose-backend-1` also serves dev; treat as production.) Ask Surbhi for the dump source. **My default:** the newest pre-deploy backup already in the bucket (`deploy.yml` 297-315; what it holds and whether I can read it is **not checked**).

Steps 0-3 need nothing from Surbhi except the word to run them on the engineer's own `alv095-*` stack (**needs Surbhi's approval**):

```bash
# 0-1  on alv095-bench, ci_site: record, migrate twice, diff (engineer runs; read-only for any other site)
docker exec alv095-bench bash -lc "cd /home/frappe/frappe-bench && bench --site ci_site mariadb -e \"select name,role,permlevel,\\\`read\\\`,write,\\\`create\\\`,submit,export from \\\`tabCustom DocPerm\\\` order by name\"" > /tmp/docperm_before.txt 2>&1
docker exec alv095-bench bash -lc "cd /home/frappe/frappe-bench && time bench --site ci_site migrate" 2>&1 | tee /tmp/migrate1.txt
# same select > docperm_after.txt ; diff the two. Expected: Employee Advance rows only.
```

Steps 3-4 (**needs Surbhi's approval; step 4 also needs the dump**): restore the DTC dump into a throwaway stack by `REHEARSAL.md` sections 4, 5 and 7 only, on the **same image tag the release will use** (`ghcr.io/<owner>/alvoraa-app:dev-<sha>` once dev has built it), `--no-mariadb-socket`, no scheduler, no workers. Then:

```bash
# time the migrate on the copy; capture stdout AND stderr (lesson 8)
docker exec rehearsal-backend-1 bash -lc "cd /home/frappe/frappe-bench && time bench --site rehearsal.alvoraa.co migrate" 2>&1 | tee migrate_dtc.txt
# the same select on Custom DocPerm before and after; the report on DTC's real size (section 4, item 7)
```

Write the two numbers here: migrate time with the old code and with this code on the same copy. **Not measured.** Tear down by `REHEARSAL.md` section 8, **naming the containers first; never prune.**

### 3. Deploy commands (all **needs Surbhi's approval**; none run)

```bash
# A. Before dev: confirm which branch and folder, then bring in anything new
cd /Users/mac/hr-app/.claude/worktrees/095-loans && git branch --show-current && git fetch origin dev && git rebase origin/dev   # needs Surbhi's approval to push, not to fetch

# B. Dev push, fast-forward only                                  # needs Surbhi's approval
git push origin slice/095-loans:dev
# CI, then Deploy (workflow_run) runs the workflow file from main (lesson 14). deploy.yml is not changed by this slice, so that is fine.
# Do not push again until CI and Deploy finish: a new push cancels the one running.

# C. Main release, only after she tests on dev                    # needs Surbhi's approval
# Merge dev into main in the night window; Deploy runs `migrate` for `main` -> production, tag prod-<sha>.

# D. Rollback (code only):                                        # needs Surbhi's approval
gh workflow run Deploy --ref main -f environment=production -f image_tag=<previous prod-sha> -f run_migrations=false -f image_package=alvoraa-app
# (use --ref dev and environment=dev on dev)
```

No change to Dockerfile, compose, nginx or `deploy.yml` in scope (proven by `git diff --stat`: none of `deploy/`, `.github/`, `Dockerfile`; I read the stat list's tail only, so **re-run `git diff --name-only 389457d9..HEAD | grep -E '^(deploy|\.github|Dockerfile)'` and expect no output** before pushing). So lessons 1, 4, 13 do not bite.

### 4. Checks after deploying (read-only; name the stack: dev is `devstack-*`, production is `compose-*`; confirm the real container names with `docker ps` first)

1. **A deploy that is green is not a landing (lessons 2, 15).** Pin file, every app container on the same tag, and the file itself (`grep -c get_open_count` in the container's `advance_access.py`). `docker top` plus the `rq:workers` heartbeat for both workers, not `docker ps` alone.
2. **Sites the migrate reached = sites that exist.** Count both and compare. One that threw would stop the rest (OPS-61).
3. **Property Setter exists on every site:** `bench --site <s> execute frappe.db.get_value --args '["Property Setter", {"doc_type":"Employee Advance","field_name":"employee","property":"ignore_user_permissions"}, "value"]'` - expect `1`.
4. **`get_open_count` override, and no clash.** Proven by reading: `alvoraa_portal/hooks.py` line 1074 is the **only** `override_whitelisted_methods` dict in this repo (a comment at 1072 says one dict only); `alvoraa_goals/hooks.py` has none (grep returned nothing); `hrms/hooks.py` has it commented out. The slice adds the key `frappe.desk.notifications.get_open_count`; no other key in the dict uses it, and the other five keys are different methods. **Not checked:** other apps in the image that I cannot see here (`crm`, `frappe`'s own hooks, anything in `apps.json`). Check in the running container: `bench --site <s> execute frappe.get_hooks --args '["override_whitelisted_methods"]'` and read that the `get_open_count` value lists **one** path, ours. If two paths show, the later app wins and ours may be dead.
5. **A Loan Approver who really signs in sees requests.** Needs a made-up test user on **dev** only (never real people), a real sign-in, then `/api/resource/Employee Advance`. **Not for production** until loans are switched on; there are 0 requests, so there is nothing to see there anyway.
6. **Permission diff:** dump Custom DocPerm before and after, diff by row name; **only Employee Advance rows may change**. Read the five DTC rows against the release note.
7. **Report time at DTC's real size** (94 to 458 people): time `Salary Components and Workings` for the month, three runs, median, **with the month's real Attendance rows present**. Budget 3 s (AC-101). Compare against the same report before the release (the dry run supplies it). Read-only. If it misses 3 s, that is ALV-615, not this slice.
8. **Error Log:** `select name,method,creation from \`tabError Log\` where method like 'Advances and loans%' or error like '%Advances and loans%'` - expect none. The two titles the code writes are "Advances and loans: slip check failed" and "Advances and loans: salary component clash" (proven, `advance_loans.py` 198 and 942). The slip name is all they hold.
9. **Disk headroom before the image pull (lesson 16)** and the `bench version` wait still costs about 7 minutes on every deploy and rollback (lesson 22, not re-measured).

### 5. Rollback and what it leaves behind

- **Code:** redeploy the previous tag with migrations off (about 7 min; 6 min 54 s dev, 7 min 09 s production, read from run logs on 22 Sep, **not re-measured**). **Not checked:** that the previous tag exists in `alvoraa-app`. Read it from the package page before the push.
- **Left behind and harmless:** the Custom Fields (empty columns), the Property Setter, the role (nobody holds it), the two components (in no structure), the Summary report's Custom Role, the Company fields.
- **Left behind, needs a thought:** (a) the **tightened** DocPerm rows. After a code rollback the read lock hook is gone but the rows stay stricter than before: a safe direction, but HR may find they cannot do something they could. (b) **The Expense Approver row stays deleted.** Undo by hand from the release note. (c) **The Property Setter stays**, so with the old code, Frappe's own narrowing on `Employee Advance.employee` is off while the old hooks do not filter. **Inferred, not tested:** the stock Employee Advance rights are then wider than before the release for the borrower's colleagues. Remove it in the same rollback: delete the Property Setter, read it back. Add it to the written rollback.
- If a migrate ran: the deploy summary says restore the pre-deploy backup for each affected site (proven, `deploy.yml` 859). A restore loses everything written after it. **I recommend against it for this slice** unless a payroll has been run, because the leftovers are harmless and 0 requests exist.

### 6. Monitoring the first payroll run with a loan deduction

Not before loans are on. When the first loan EMI exists for a month, for **that** month and company:
- The Workings report's Loan EMI and Advance Recovery figure for each person **equals** the Salary Slip line, to the rupee (R-SYNC). Read both from the database, not the screen. Count the slips checked.
- Error Log for "slip check failed" is empty, and the count of submitted slips equals the count expected. **Inferred from the design:** a bug in the check lets the slip through (fails open) and writes the log line; a real mismatch refuses the submit and HR sees the reason.
- First run, **one company**, HR present, not DTC's full run. Compare the total deduction to the sum of the recurring Additional Salary rows.
- The first EMI month: read the loan's schedule row marked paid (proven only on made-up data).

### 7. Known gaps and tickets

| Gap | Status | Harm if it ships |
|---|---|---|
| **ALV-614** Desk: two plain inserts at once save two requests | Accepted by Surbhi 8 Dec. Red test stays red on purpose. Portal door exact | Needs two inserts in the same moment, from Desk or REST; not the employee's own page. Low |
| **ALV-615** base pay report about 3 queries a person; D6 timed with **no attendance rows** | Separate ticket (touches `payroll_slip.py`) | Could miss 3 s at 458 people with real attendance. It is the same cost as today; this slice's feed adds about 0.01 s. **Measure it in dry run step 4 and check 7** |
| Pieces 3 and 6 wait for slice 100 | Slice 100 is **not on `origin/dev`** (proven: `git branch -r --contains` the `alv585-employee-documents` head returned nothing; `origin/dev` is `389457d9`) | Section 2 of the bad news |
| D5 six or seven screens vs v8: "Open" only on a waiting row | Surbhi to say | Declined/approved rows have no Open button |
| Not walked in a real browser; 3G timing (OPS-12); counsel C-1 to C-8; restore drill (OPS-22) | Not run | Needs a person |

**Should 095 ship before slice 100 or wait? Recommend: push to dev now, do not push to main until 3 and 6 are built.** Reasons: (1) the slice is additive, nothing on 10 sites holds a request, and its main safety fix (ALV-600, a stock rights hole) is worth landing; (2) dev needs to prove the migrate on real-shaped data first; (3) shipping to main without 3 and 6 gives a feature nobody can use safely (no approver page, no notice), and a second main deploy later. The 095 inbox rebase onto 100 is mechanical (my §4). **The one exception:** if ALV-600 must reach production before loans do, a main release with loans off is safe, because a blank policy leaves the page advance-only. That is Surbhi's call.

### 8. The redis `default` queue trap (600 jobs, User inserts broken)

**It is a local artefact in cause, and a real risk in kind.** Proven (test report): `alv095-redis` had 600 jobs in `default`, with no worker on that stack to take them; Frappe refused new jobs ("Too many queued background jobs") and any User insert failed. The code limit is 550 (`module_access.py` 478 names it). On dev and production `worker-default` runs `--queue default,short` (proven, compose line 305) with a health check on an rq heartbeat (lines 108-116), so a queue drains while a worker lives. **The risk appears only when the workers are dead** - which is what happened on 10 September, when 700 jobs piled up and nothing said so (lesson 15). So: **not a 095 fault, and 095 queues nothing** (§3: no queue, no job; proven by the notes, no `enqueue` in the file list I read; **not grepped**). Check once after deploy: `LLEN rq:queue:default` is small and a worker heartbeat is under 10 minutes. Not a new alert.

### Rows (Decision column left for Surbhi)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-62 | Push to dev now, one push; hold main until pieces 3 and 6, or until she chooses a loans-off release | Section 7 | A feature nobody is told about | Recommend | |
| OPS-63 | Do **not** run `REHEARSAL.md` step 3 as written (it backs up inside `compose-backend-1`, production). Use the existing pre-deploy backup or Surbhi's chosen source | By my brief `compose-*` is production | A write on production | P1 | |
| OPS-64 | Before the main migrate, write the five DTC rows (every flag) and the Property Setter into the release note and the rollback | Row delete has no undo; leftover Setter widens old code | Lost rights; rollback surprise | P1 before main | |
| OPS-65 | After deploy, read hooks for `get_open_count` on a running dev container and expect exactly one path | I read the repo, not the image's other apps | Dead override: the Connections count leaks again | P2 | |
| OPS-66 | Time the report with real Attendance rows on a DTC copy (dry run step 4) and write the number here | D6 had none | Report over 3 s on DTC's month | P2 | |
| OPS-67 | Add the Loan Approver role to DTC "Management" by hand, by Surbhi or her named System Manager, after main and only when loans go live. Read one user back. Settle the one-user Management gap first | Section 1 | Nobody can approve, or the wrong person | P2 | |
| OPS-68 | First loan payroll: one company, HR present, slip = report read from the database | Section 6 | A payroll with a wrong deduction | P2 at go-live | |
| OPS-69 | After each deploy, count sites the migrate reached against sites that exist | A site left behind | OPS-61 repeated | P1 at release | |

### Subtract pass

Removed: a monitoring job for the queue (workers' own health check does it), a script to diff DocPerm (a plain select does it), and a separate rollback script. **Added nothing** that needs a container, queue, job, flag, cache or CI step. Not removed: OPS-63 and OPS-64, because they guard one-way steps.

### Not checked

Rows on the nine tenants other than DTC; the Frappe and app set that production's image holds beyond this repo; whether the previous image tag exists in `alvoraa-app`; the pre-deploy backup's contents; the DTC payroll dates; the migrate time on any copy of real data; `grep enqueue` over the whole diff; the real container names on the server. Left behind: this section only. No container, site or setting was changed.

## §5 update after fix round 3 (8 Dec 2026)

Read: worktree `095-loans`, branch `slice/095-loans`, HEAD `488219f9`; `advance_access.py`, `advance_loans.py` (`after_migrate`, FIELDS), `hooks.py` diff since `e21bb851`; 03 round 3; 04 re-test; 06b. No container, site or setting touched. Nothing run; numbers below are quoted from 04 (the QA run on `ci_site`), not re-timed by me.

**Verdict. Dev: READY WITH CONDITIONS (unchanged). Main: NOT READY (unchanged, OPS-62: pieces 3 and 6 wait for slice 100).** Round 3 added no new reason to hold dev.

1. **Migrate cost.** Proven by reading: `after_migrate` creates the hidden field first (`create_custom_fields(FIELDS)`, which includes `User Permission.alvoraa_loan_sync`), then `sync_all()`. With 0 holders `sync_all` is two plain selects (Has Role, tagged User Permission rows) and a loop over nothing: it writes nothing. `free_employee_link` and the "open loans" field delete are one lookup each and do nothing where the thing is absent (inferred; the Property Setter exists on no site). Extra on each site: one new column on `tabUser Permission`, a small table (inferred, seconds at most). **Not timed on a real migrate**, so dry-run it on dev. Count sites reached against sites that exist (OPS-69). With holders later: 04 measured **3.4 to 4.3 s per approver for 460 employees** (median 4.2 s), so about 5 s at DTC's 600. 03 says 0.39 s: **that figure is wrong, 04 corrected it; the engineer should fix the note (P3).** Granting the role makes the User save wait that long, once.
2. **Per-Employee-save cost.** The hook returns at once on an update unless company or status changed; it runs on **every Employee insert**. Cost is about 0.25 s per approver per run (04, inferred linear). Bulk paths, grep of `alvoraa_portal` and `hrms` (non-test): biometric and field check-ins write Employee Checkin, not Employee; joiner conversion, transfer and promotion save one Employee at a time. **Only Data Import saves Employee in bulk.** Worst case, 460 joiners with 2 approvers: about 230 s, inside the import (inferred; Frappe runs large imports as a background job, not checked). Today 0 approvers, so 0 cost. **Recommend: no queue.** The numbers do not demand one, and a queue adds a failure mode. Cheap habit instead: do big imports before granting the role. If imports with approvers become real, the next rung is skipping the hook while `frappe.flags.in_import` is set, then one `sync_all`. Not checked: `alvoraa_goals`, one-off patches and scripts, and any scheduled job that sets status Left.
3. **Rollout, checks, rollback.** Rollout unchanged. Replace the old check 3 (Property Setter exists) with: Property Setter **absent**, tagged rows count is **0** on every site (`select count(*) from \`tabUser Permission\` where alvoraa_loan_sync=1`), `Has Role` rows for Loan Approver is **0**. Read hooks on a running dev container: `get_timeline_data` and `get_submitted_linked_docs` each list exactly **one** path (extends OPS-65). Open an Employee form as a made-up line manager on dev and read that Connections shows no Employee Advance. Rollback: the Property Setter is no longer in rollback or the release note (drop it from OPS-64; keep the five DTC rows). Leftover approver rows: with 0 holders there are none. If any holder exists, **remove the role first while the new code is live** (the User save deletes the rows), read the tagged count back as 0, then redeploy the previous tag with migrations off. The rows are harmless under old code but widen what an approver reads of Employee Advance. The hidden column stays, harmless. Rollback time still about 7 min, not re-measured.
4. **Redis queue.** Proven by grep: no `enqueue` in `advance_access.py` or `advance_loans.py`, and none added in the `e21bb851..HEAD` diff. The 600-job fill on the local stack is not caused by this code. It is cleared by running a worker or flushing that local queue (local, user's call). Same post-deploy check as §8.
5. **Before the dev push, Surbhi decides:** (a) accept the one-off ~5 s wait when a Loan Approver is granted, or ask for batching (my advice: accept, it is once); (b) whether main waits for slice 100 (OPS-62, unchanged). Videos and PM review after the push: noted, her call.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-70 | No queue for the approver sync; do big Data Imports before granting the role | 0.25 s per approver per insert; 0 approvers today | A slow import only if approvers exist | FYI | |
| OPS-71 | Fix the 0.39 s note to 3.4-4.3 s per 460 | 04 measured it | Wrong figure quoted later | P3 | |
| OPS-72 | Post-deploy: Property Setter absent, tagged rows 0, one hook path each for the two new overrides | Replaces old check 3 | A dead override or leftover rows unseen | P2 | |
| OPS-73 | Rollback: remove the role before redeploying the old tag if any holder exists | Rows are not removed by old code | Wider reads under old code | P2 | |

Subtract pass: removed the Property Setter from rollback and checks, and dropped the queue idea. Added nothing that runs.

## §5 update after fix round 4 (8 Dec 2026)

Release-note line (add to the dev and main checklists): **When an approver leaves: mark them Left, remove the Loan Approver role, or disable the login. Removing the login from the Employee record alone does not remove access.** Surbhi accepted the one-time 4 to 5 s wait when the role is granted, and main waits for slice 100 (8 Dec 2026).
