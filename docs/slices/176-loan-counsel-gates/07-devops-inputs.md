# 176 loan counsel gates - DevOps inputs

## §1 Brief (13 Dec 2026) - read: worktree 176, SHA 7d31e061a (origin/dev), files only. No bench, dev or production touched.

**Red flag first (P1): this changes when pay is deducted. Rows already on production, accepted with a deduction but unpaid, would be in the unlawful state counsel described. Count them before release.**

**What it adds to run (labels in brackets)**
- Deduction at payment: `accept_request` calls `_deduct_at_accept` today (advance_loans.py line 914) [proven, read]. `record_payment` today *refuses* unless a deduction already exists (line ~1522) [proven]. So the order flips: move the deduction call into `record_payment`, same request, same savepoint idea. No new hook, job or queue [inference]. "Payroll closed, so next month" is one date rule inside that call; the existing salary-month logic in `create_deduction` should be reused, not copied [not checked in detail].
- Signed slip: a Frappe Print Format on Employee Advance, opened from Desk. PDF is made by wkhtmltopdf inside the web request [proven: compose file mentions it]. One slip per click is trivial. **Do not build "print 412 at once" as one request**: a single combined PDF of 412 pages in a web worker risks a timeout and blocks the worker. Cheapest rung: HR prints in batches (Desk list, select up to about 50, Print), or one HTML page with 412 slips printed from the browser, which costs the server nothing. Needs one timed test on the local bench before choosing [not measured].
- Pending-acknowledgment state and the "signed slip received" tick: new fields plus a change to the import and release step. No job.

**Run cost (estimate):** near zero. A few hundred rows, one-off. One print is a second or two of one worker. No new container, volume, app or dependency.

**Existing live rows (not checked, command for you, read-only, for production, to be run by you)**
Count advances and loans that are submitted, accepted, have a deduction, and no Payment Entry or payment date. I did not read the payment field names (they are constants in advance_loans.py), so the engineer must give the exact query. Shape: list `tabEmployee Advance` where `docstatus=1`, accepted = 1, deduction link not empty, payment date empty, per company. DTC and Grace had 0 submitted advances on 13 Dec [from your brief, not re-checked]. Loans are different: they start only after HR ticks documents, so loans are unlikely to be affected [inference].
- If the count is 0 on release day: no patch, no data change. Say "0 on <date>, <time>" in the release note.
- If above 0: do not auto-cancel deductions in a migrate. Give HR the list and let them decide row by row (one-way step, needs your word).

**Imported "No" rows from slice 174:** are any already on production? [not checked]. Same query by the opening flag, with signed = No. If rows exist they are being deducted now with no signature, which counsel said is not acceptable. Ask: does 174 have a live import yet, or only the code?

**Red flags**
| Risk | Level |
|---|---|
| Pending rows on production deducted since 12 Dec: count before release; a release-day count is **needed** | P1 |
| Deduction made at payment: a failed save must not leave a payment record without a deduction, or a deduction without a payment (one transaction) | P1 |
| Double click on Record payment: guards exist ("payment already exists", line ~1527) [proven] but the new deduction step needs its own "already exists" check | P1 |
| 412 PDFs in one request | P2 |
| Counsel's override and "allow before payment" setting: do not build (contradict answers 1 and 2) | Recommend |
| Retention and the 50% cap: out of scope here | FYI |

**Rollout:** local, dev, main, each on your word. Migrate adds fields; no nginx change, no new env setting. Rollback: redeploy previous tag [lesson 20: confirm the tag exists in the package]. Rows written by the new code (pending state) would stay; the old code would ignore the new fields and deduct, so a rollback after rows are in needs a hand check.

**Subtract pass:** removed a batch PDF job and a reminder job. Nothing else.

| ID | Recommendation | Decision |
|---|---|---|
| OPS-1 | Move the deduction into `record_payment`; no new hook or job | |
| OPS-2 | Slip = Print Format; batch printing by HR, no 412-page server PDF; time one print locally first | |
| OPS-3 | Read-only count on production before release (rows with deduction and no payment; imported No rows), written in the release note | |
| OPS-4 | If the count is above 0, no automatic fix in migrate; HR decides per row | |

## §2 Design (13 Dec 2026) - read: worktree 176, branch slice/176-loan-counsel-gates, files only (prototype-v1/index.html is 32 KB; deploy/nginx.conf; nfr-budget.md). No bench, dev or production touched. Nothing timed.

**Bad news first: none is a blocker, but three things are not measured and one rule must be written into the build.**

- **Employee card on a 3G phone (budget: <= 2.5 s p95, nfr-budget.md line 56).** No new page, no new library, no image on the card [proven from the design: 01b says "No new page, tab, dashboard"]. The change is a few sentences and one date per card, from fields the card already loads [inference]. Expected effect on weight: a few hundred bytes [estimate]. **The card must not load the signed scan or the bank reference** (01b says they are HR-only) [proven in 01b]. Not measured: the real card's weight today. Recommend one before/after Network-tab reading on the local bench.
- **Print slip (Print Format to PDF, in the web request).** The PDF is made by wkhtmltopdf in the web worker [proven: compose file mentions it, line 206]. One A4 page, text only, no images [proven from 01b 5.4], so I expect 1 to 3 seconds and a modest memory bump for one slip [estimate, **not measured**]. The Hindi needs a font that wkhtmltopdf can find in the image; **if it is missing the slip prints boxes instead of Hindi** [inference, not checked]. Recommend one local test print with Hindi and the "Read out in ___" line before anyone calls the slip done. Batch advice stays: no combined 412-page PDF in one request (timeout in nginx is 120 s, line 177 [proven]). HR prints from the Desk list, up to about 50 at a time, after one timed test on 10 and 50 [not measured]. Deferred in the design, so no work now.
- **Signed scan / photo upload.**
  - **Size.** nginx lets a request body up to 50 MB (deploy/nginx.conf line 176; the same file serves production and dev, lesson 13) [proven]. A phone photo is 3 to 8 MB [estimate]. The nginx ceiling is fine; Frappe has its own limit (`max_file_size`), which I did not read [not checked]. Recommend a limit of 5 MB and a file type of PDF, JPG or PNG only, checked on the server, not just in the dialog. A 30 to 40 slip batch is about 200 MB of volume a year at most [estimate]. No CDN or bucket needed.
  - **Private only (P1 for the build).** The File must be created with `is_private = 1`, set by the server code, not trusted from the browser. A public File is served at `/files/...` to anyone with the link, no login (Frappe behaviour, from the platform's design [inference, not re-tested here]). The scan holds a signature or thumbprint and a name, so a public one is a privacy breach. Test: save, then read `is_private` back, and fetch the URL without logging in and expect a refusal. **That test is for the test engineer; I ran nothing.**
  - **Who can open it.** Per 01b D4: HR Manager of that company only. A private File follows its parent document's permission in Frappe [inference]; the security engineer should confirm that a Manager of another company, the employee, and the person who prepared the row are refused. Also **the scan must not appear in the employee's own attachment list or in a Desk "Attachments" sidebar they can reach** [not checked].
  - **Backups.** Private files sit in the sites volume and go in the existing backup [inference, backup scope not checked]. Retention for the scan follows counsel (open, brief Q3/Q4) - FYI.
- **Caching.** None new. Do not cache the card, the slip or any file URL. A private file URL needs a login each time; that is the point.
- **Must never be public.** The scan (File, private); the bank reference and cash-receipt proof; the printed slip PDF (do not save a copy as a File - print and download only, so no copy lingers); logs: no file name that contains the person's name or the loan balance, no UTR in a log line (lesson 9).

**Subtract pass:** removed a CDN, an image-resize step, a virus-scan service, a batch-print job and a cache. Removed nothing else.

| ID | Recommendation | Why | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-5 | Server sets `is_private = 1` on the scan; limit 5 MB; PDF/JPG/PNG only; test an anonymous fetch is refused | A signed slip is personal data | A public link to a thumbprint and a name | Recommend, P1 | |
| OPS-6 | Local test print of one slip with Hindi; check the Hindi font exists in the image; time it | Boxes instead of Hindi would invalidate the consent | Slip printed unreadable, found at DTC | Recommend, P2 | |
| OPS-7 | Time 10 and 50 slips printed from the list before promising batch printing | 120 s nginx limit; worker blocked | Timeout mid-batch | Consider, P3 | |
| OPS-8 | Before/after Network-tab reading of the card on the local bench | Prove the 2.5 s budget is untouched | Silent weight growth | Consider, P3 | |

## §3 Requirements (13 Dec 2026) - read: worktree 176, branch slice/176-loan-counsel-gates, files only (01, 01b with the user's D1-D4, deploy/nginx.conf, deploy/Dockerfile, DEPLOYMENT_RUNBOOK.md). No bench, dev or production touched. Nothing run or timed. Decisions OPS-1 to OPS-8 above stay open; the numbers below continue them.

**Bad news first: no blocker, but two things are not in the image or the code today.**
1. **No Hindi font is installed by `deploy/Dockerfile`** (grep for "font" returned nothing in that file) [proven, read]. Whether the base image already carries one: **not checked**. Without it the slip prints boxes, which would void the consent. This is OPS-6 made concrete (OPS-12).
2. **Counsel's answers are still needed for the English sentence and a native reader for the Hindi (D3)** before any real slip is printed. That is a business gate, not an ops one; listed so it is not forgotten.

All rows: P-level, Recommend / Consider / FYI, Decision blank for the user.

| ID | Requirement (what the build must meet) | Why | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-9 | **Rate limits: none new.** Record payment and Confirm signed slip are two button clicks by a few HR Managers, a few hundred rows once. Keep the existing site-wide limits. Instead make both actions safe to click twice: a second click finds "deduction already exists" and does nothing, in one transaction (see §1 red flags) | A limit guards abuse; the real risk here is a double click, which a guard on the row solves | A double deduction | Recommend, P1 | |
| OPS-10 | **Route rules: no nginx change.** The new actions are ordinary `/api/method/...` calls and the scan uses Frappe's normal upload. `client_max_body_size 50m` (deploy/nginx.conf line 176) already covers it [proven]. Do not add a location block for the slice. The same file serves production and dev, so leaving it untouched removes lesson 13 risk. If the engineer needs a change, run `scripts/check_nginx_parses.sh` first | One file serves live and dev | A bad reload takes the live site down | Recommend, P2 | |
| OPS-11 | **Upload limits, server side (builds on OPS-5):** the scan handler refuses over 5 MB and anything not PDF, JPG or PNG, checks the type from the file's content as well as its name, and sets `is_private = 1` itself. Read the value back in the test. Frappe's own `max_file_size` was not read [not checked]; the engineer says whether it is lower than 5 MB, because then 5 MB is not reachable | A phone photo is 3-8 MB [estimate] | Rejected valid scans, or a public file | Recommend, P1 | |
| OPS-12 | **Hindi font in the image.** Engineer checks first whether a Devanagari font (for example Noto Sans Devanagari) is already in the running image; if yes, no change. If not, add one font package line to `deploy/Dockerfile` and nothing else. Proof is a local test print showing real Hindi, not a package name. Same test confirms the "Read out in ___" line | Boxes instead of Hindi | Unreadable slip at DTC | Recommend, P2 | |
| OPS-13 | **Logging: who, when, outcome, for the two actions.** Each write (record payment, confirm signed slip, change payment record) leaves one row the HR Manager can read: user, timestamp, employee reference, action, result (done / refused and the plain reason). Use Frappe's Version/Comment on the request itself, which already records who and when [inference, not read]; add a line only for the refusals, since a refusal leaves no version. **Never log** the bank reference, the thumbprint, witness name, file name or amounts in a log file (lesson 9). Per the security baseline, security.log is 0 bytes everywhere today (ALV-391), so do not rely on it [from memory notes, not re-checked] | Counsel wants a timestamp as proof; HR needs to answer "who did this" | No audit trail for a pay deduction | Recommend, P1 | |
| OPS-14 | **Monitoring: no new alert or service.** One check after release: the Home rows "Accepted, payment not recorded" and "N old loans on hold" show sensible counts on the first day, and the error log has no new entry from the two actions. The existing worker and disk checks (lessons 15, 16) are unchanged | Proportionate: a few hundred rows | Silent failure unseen for days | Consider, P3 | |
| OPS-15 | **Backup before release.** On production, immediately before the deploy: `bench --site all backup --with-files` as in DEPLOYMENT_RUNBOOK.md lines 41 and 176 [proven, read], then look that each dump exists and has a sane size. A restore on a copy is not needed for a field-adding change; **state that choice in the release note** | Rollback with data needs a dump taken before new rows exist | No way back from a bad data write | Recommend, P1. Command is for the user to approve; I did not run it | |
| OPS-16 | **Release-day read-only count (you run it; engineer confirms the fields).** Per company, three numbers, each with date and time in the release note: **(a)** advances and loans with docstatus 1, accepted, a deduction linked, and no payment recorded; **(b)** old loans imported with "signed sheet held = No" that have a live deduction; **(c)** old loans with "No" in total (these become On hold). Engineer writes the exact query using the real fieldnames (payment date, deduction link, signed flag, company) from `advance_loans.py` and `advance_opening.py`; I have not read them. Run as a SELECT through the bench shell or the Desk list view with filters, never an UPDATE. If (a) or (b) is above 0: no automatic fix in migrate; HR cancels the deduction row by row before the next payroll, on your word (OPS-4) | Counsel called these deductions unlawful | Pay taken without consent | Recommend, P1 | |
| OPS-17 | **Rollback with rows on hold.** Two cases. **Before any new rows exist** (deploy, find a fault, redeploy the previous tag with migrations off; confirm the tag exists in the package first; lesson 20; allow about 7 minutes, last measured 22 Sep). **After rows exist:** the old code ignores the new fields and would deduct at accept again, so before rolling back HR must be told to stop accepting, and every row On hold or "accepted, payment not recorded" must be listed first (count them, save the list). Old code would deduct those; so rolling back after real use is a hand decision with you, not a command. Cheaper than rollback: fix forward, because the new rule only ever delays a deduction [inference] | A delay is safe; an early deduction is not | Rolling back re-opens the unlawful behaviour | Recommend, P1 | |
| OPS-18 | **Release timing.** Ship before the next payroll is submitted, and not during a payroll run or on the last days of the month, when the "first open salary month" rule (D1) is tested hardest. Check DTC and Grace have no submitted salary slips this month on release day [last known 11 Dec 2026, memory note, not re-checked] | The date rule decides who is paid what | A deduction in a closed month | Recommend, P2 | |

**Deploy reminders that apply (lessons 1-4, 14, 19):** bare `docker compose up -d`; every app container on the same tag; restart nginx after the backend; deploy from `dev` with `gh workflow run Deploy --ref dev` if the workflow itself changed. Commands will be written in §5 for you to approve.

**Subtract pass:** I removed a rate-limit zone, an nginx location, an alert, a restore rehearsal and a log-shipping idea. Kept: one font check, one backup, one count, one written rollback.

**OPS-12 checked (Claude, 13 Dec 2026), proven on the local a175-bench container, image `alvoraa-app:dev-52f54cf` (built on `frappe/bench:latest`):** `fc-list` shows only Cantarell and DejaVu Sans, Sans Mono and Serif. None of these has Devanagari letters. PDFs are made by `/usr/local/bin/wkhtmltopdf`. So Hindi on the slip would print as boxes today. Two ways to fix it, for the strategy step:
- one apt line in deploy/Dockerfile (for example a Noto Devanagari or Lohit font package);
- or ship a Devanagari font file in the app's public folder and load it with @font-face in the Print Format.
Production uses the same base, so it is very likely missing there too (inferred; not checked on production).
