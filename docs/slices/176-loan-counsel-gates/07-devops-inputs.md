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

## §4 Strategy (13 Dec 2026) - read: worktree 176, branch slice/176-loan-counsel-gates, HEAD 093438bbc; `00-impact-analysis.md`, `02-functional-spec.md` (decisions), `deploy/Dockerfile`, `.github/workflows/ci.yml` and `build-image.yml`, `scripts/run_dom_tests.js`. Files only. Nothing run on any bench, dev or production. OPS-1 to OPS-18 stay open; new rows continue the numbers.

**Bad news first (one P2, nothing P0/P1 that the engineer has not already named).**
**OPS-19 (P2): the engineer's font line is in the wrong place in the Dockerfile.** The `USER root` block at L123-124 sits *before* the `get-app` steps (CRM, LMS, Helpdesk, India Compliance: L164 onward) [proven, read]. Docker rebuilds every layer after a changed line. The CI image cache is GitHub's (`type=gha`, `build-image.yml` L202-203) [proven, read], so a new line at L124 would very likely force a full rebuild of every app layer, not just add 187 KB. How long that takes: **not measured**; ALV-109 (23 Sep) records that a CRM build once filled the runner disk [proven, comment in the Dockerfile]. **Recommend:** put the apt line late, after the `COPY ... provision_tenant.sh` step (L329) and before `EXPOSE`, as its own `USER root` ... `USER frappe` pair (the last `USER` in the file is `frappe` at L126, proven by grep). Then only the last layer rebuilds. Same package, same size.

**Where I AGREE with the engineer**
- **Package `fonts-lohit-deva`, one apt line, not a shipped .ttf** [engineer proved a PDF embeds it; 78 KB download, 187 KB installed, per `apt-cache show`; I did not re-run]. Image-size effect is nil. Debian 13 base, so a package name can move on a base bump: **pin nothing** (a pinned apt version breaks the build when the mirror drops it), and instead keep AC-68 (a person who reads Hindi looks at a real printed slip) as the standing check after every base-image bump. The line needs `apt-get update`, `--no-install-recommends` and `rm -rf /var/lib/apt/lists/*` in one `RUN` [inference from "lists absent today"].
- **Migrate order is sound** [inference from reading 00 §8, §11]: (1) Custom Fields (`FIELDS` list, runs in `after_migrate`); (2) Print Format via module sync; (3) `ROWS` print right (`apply_rows` in `after_migrate`). The three steps do not depend on each other's data (the print right sits on the Employee Advance DocType, so it does not need the Print Format to exist first) [inference, not tried]. **No patch writes data (OPS-4): I agree and it is the single most important migration safety.**
- **Print Format fallback** (`insert()` inside `after_migrate`, safe to run twice) is right if module sync does not pick it up on a non-developer-mode site; the engineer says it is untried. Agree it is proved locally first; **I add one proof:** after the migrate on the local stack, read the format back (`frappe.db.get_value("Print Format", "<name>", "modified")`) and say the value, and run the migrate twice to see the second run changes nothing.
- **A new local stack `a176-*` on 8176**, not re-pointing `a175`: agree (a175's mounts belong to worktree 175; whether anyone uses it is not checked). Port 8176 free per engineer's `lsof`. One extra stack costs about 975 MB of memory (measured 19 Nov, lesson 24); Docker has 7.75 GB. Stop it when done.
- **No release-day auto-fix, counts a-d, stop if (d) > 0, backup before deploy:** agree with all, unchanged from OPS-15/16/17.
- **Rollback as written in 00 §13:** agree. One addition below (OPS-23).

**Where I DISAGREE or ask for more**
1. **OPS-19 above** (font line placement).
2. **Seed `a176` from "a read-only dump of a175's test_site":** agree on the idea, disagree on one word. A dump of a site on `a175-bench` is a *read* of someone else's stack but `mysqldump` from `a175-db` is fine only if it takes no lock that stalls a running test there (use `--single-transaction`). Say so in the command, and check no test run is in progress on a175 first [not checked]. Also: that site holds slice-175 fields and old test rows, so the counts in 00 §12 run against it prove only that the SQL *runs*, **not** the production numbers. Do not quote them as such.
3. **Release-day SQL (00 §12):** I read it, did not run it. It is sound in shape. Two cautions: (a) it counts `alvoraa_paid_on IS NULL` while spec §14 (a) also tests `IFNULL(paid_amount,0)=0`; the engineer replaced that with a Payment Entry test. Both are defensible; **the user should see one query, not two versions**: recommend the engineer's, and strike the spec's from `02`. (b) Run as a SELECT through the Desk list view or `bench mariadb` with a read-only user, never from `bench execute` (lesson 8: it swallows errors). Show the empty result is real: run the same filter once without `GROUP BY` to see rows, or confirm the table exists (lesson 19: a zero from a broken query looks like a clean zero).
4. **Edit inside the vendored hrms tree.** Consequence is small and I agree with one yes from the user (Q-I). What I read: the Dockerfile `COPY ... hrms apps/hrms` at L261 and CI `cp -r "$GITHUB_WORKSPACE/hrms" apps/hrms` at ci.yml L622 [proven, read], so the change lands by the normal build with no new step. CI runs ruff on `hrms/hrms`, but it is **non-blocking** by the file's own comment (ci.yml L63-84) [proven, read] so a style complaint will not stop the build. `semgrep ... hrms/hrms` runs at L186-187 and uses `--error`: it **can** fail the build if the new clause trips a rule [proven, read; whether it would: not checked]. `check_app_integrity.py` (L115, L674) guards doctype redefinitions only, not this. Whether the hrms fork's own test job (ci.yml L707+) covers `employee_documents`: **not checked**; the engineer must run `test_employee_documents_078.py` and `test_slice_100_documents.py` (00 §4 says so) and say the count that passed. A merge risk: the fork tracks upstream Frappe HR; this module is Alvora's own, so no upstream conflict [inference from 00 §3].
5. **CI gates** the build must keep green (all are existing, none new; I recommend adding none):
   - `EXPECTED_BROWSER_TESTS = 59` in `scripts/run_dom_tests.js` L238 [proven, read]. The engineer rewrites three existing JS files and adds none by the plan, so the number should stay 59. If a new DOM test file is added, the same commit changes the number and says why (the script fails by design, L249-252). **Say in 03 whether it stayed 59.**
   - `CEILINGS` in `test_portal_security_010.py`: `advance_loans.py` 4 to 3 (engineer's plan). It only holds if the File insert uses **no** `ignore_permissions` (00 §0.4). Break test: add `ignore_permissions=True`, see the ceiling test fail, remove it.
   - `scripts/check_app_integrity.py`, `check_api_paths.py --max 0` (new wrappers `release_advance_hold`, `open_advance_slip` must resolve from the JS), `check_portal_handlers.js`, `check_undefined_js.js`, `check_version_pins.py` (untouched). Run the first two locally before each commit, per memory "integrity check before commit".
   - One thing CI cannot see: a font. No CI step proves Hindi renders. AC-68 is human, and is a **release gate**, not a CI one.
6. **Do not rely on `bench build` anywhere.** The change adds JS to `portal.js`, `next-home.js`, `employee_advance_loans.js`. On the local stack that needs the assets handled the way `frappe-conventions.md` says (the `bench build` trap); on dev and production the image build does it. The post-deploy asset proof (volume `assets.json` against the image) applies (see OPS-21).

**Install / migrate order for dev and production (for §5 to turn into commands; none run)**
Deploy as usual (bare `docker compose up -d`, all app containers one tag, restart nginx). Migrate then does, in this order [inferred from the code paths in 00]: Custom Fields (eight, additive, `allow_on_submit`) → Print Format sync → `ROWS` print right. **All three are additive and re-runnable; none deletes or rewrites a row.** Time on a copy: **not measured** (eight fields on one table of a few thousand rows: expect seconds [estimate]). Per `REHEARSAL.md`, a copy run of the migrate is recommended for dev before main, but not required for a field-adding change if the user says so in the release note (OPS-15).

**Migration risk on live rows:** none from the migrate itself. The risk is the release-day counts (00 §12). **(d) above 0 stops the release** (agree). Counts are SELECTs the user runs; nothing here runs them. After deploy, the same queries (a)-(c) run again; (b) must be 0 and (a) must only fall.

**Rollback (agree with 00 §13; plus):** the tag you roll back to must exist in the package the deploy pulls from (lesson 20). Rows already released or paid keep valid deductions under the old code. **OPS-23:** after rows exist, old code would deduct at accept again, so the only hold is a message to HR and the sure fix is forward, not back [inference].

| ID | Recommendation | Why | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-19 | Put the `fonts-lohit-deva` apt line late in `deploy/Dockerfile` (after L329, own `USER root`/`USER frappe` pair), in one `RUN` with `update`, `--no-install-recommends`, list clean-up; do not pin the version | A line at L124 busts the cache for every app layer | Full rebuild on every deploy of this slice; runner disk risk (ALV-109) | Recommend, P2 | |
| OPS-20 | After the migrate on the local `a176` stack, read the Print Format back and run migrate twice; if module sync fails, use the `after_migrate` insert | The sync on a non-developer site is untried | Slip missing on dev | Recommend, P2 | |
| OPS-21 | After a dev deploy, prove it three ways (pin file, every app container same tag, file inside the container) and compare `assets.json` in the sites volume with the image; also run `fc-list` in the web container and print one Hindi slip | A green deploy is not a landing; a font or JS change can silently not arrive | Old JS, boxes for Hindi, nobody told | Recommend, P1 | |
| OPS-22 | Keep one release-day query text (the engineer's, with the Payment Entry test), remove the spec's second form; run as SELECT through Desk or `bench mariadb`, show a non-empty control | Two queries disagree; a failed query reads as zero | Wrong "0 rows" in the release note | Recommend, P2 | |
| OPS-23 | Rollback after rows exist is a hand decision; fix forward first. Message to HR to stop accepting before any rollback | Old code deducts at accept again | Re-opens the unlawful behaviour | Recommend, P1 | |
| OPS-24 | One yes from the user for the one-clause edit in `hrms/.../employee_documents.py` (Q-I) and one for the Dockerfile line (`deploy/` is outside a slice per parallel-work.md); run the two hrms document test files and report counts | Both are outside "our" app folders | An unapproved change in a shared area | Recommend, P3 | |
| OPS-25 | Seed `a176` with `mysqldump --single-transaction` from a175's db after checking no run is live there; never quote local counts as production numbers; stop `a176-*` when finished | A dump can stall a running test; local counts are not production | Broken test on someone's stack; a false release note | Consider, P3 | |

**Subtract pass:** I added no new CI gate, container, job, alert or setting. I removed from my own earlier advice: the idea of a restore rehearsal for this slice (OPS-15 already says state the choice) and the 50-slip batch timing (§2 OPS-7 stays Consider, P3). Kept: a late Dockerfile line, three existing CI gates, one stack.

## §5 Release readiness (13 Dec 2026) - read: worktree 176, branch slice/176-loan-counsel-gates, HEAD 6d7064594, 29 commits ahead and 0 behind origin/dev bba61277f (fetched today). Files, `git diff origin/dev...HEAD`, `gh run list --branch dev` (read-only). **No bench, container, dev or production touched. No command below was run by me except those marked "ran".** The a176 stack is in use for video recording; I did not touch it.

### Verdict: READY WITH CONDITIONS (nothing is P0)

**Bad news first.**
1. **P1 for production, not for dev: counsel's Hindi and English slip wording is not approved, and no native Hindi reader has looked at a real printed slip (AC-68, AC-114, D3).** The code can ship, but nobody may print a slip for signature on any real tenant until both are done. This is a business gate no CI step can see.
2. **P1: the release-day counts (a)-(d) have not been run on any real site.** The code that stops deducting at accept is only half the fix; production may already hold rows deducted without payment (00 §0.1). **(d) above 0 stops the release.**
3. **P2: three things were never run together on a real stack:** the image build with the font line, `bench migrate` on a copy, and a first-ever migrate on a non-developer-mode site picking up the Print Format. I cannot show any of them worked, only that the pieces were tried one by one (notes 03 §5, 04 §Task 5). Dev is the first honest test, and it is a live site.
4. **Correction of my own §4 (OPS item 5):** I wrote `EXPECTED_BROWSER_TESTS = 59`. **It is 60 on origin/dev** (`scripts/run_dom_tests.js` line 239, read today, and the branch diff touches no file in `scripts/` or `.github/`). The 03 notes say 60 run, 0 failed. So the count is unchanged and no number needs editing.

### What is in the release (Fact: read from the branch diff)
Changed outside tests and docs: `advance_access.py`, `advance_loans.py`, `advance_opening.py`, `hr_api.py`, `inbox_api.py`, three portal/desk JS files, the Old loans page JS, one new Print Format (`loan_acknowledgment_slip`, module file, `standard: Yes`, Jinja), one clause in hrms `employee_documents.py`, `deploy/Dockerfile` (+7 lines), `demo/seed_176_browser.py`. **Not changed: `deploy/nginx.conf`, `.github/`, `scripts/`, any compose file, any env file, `patches.txt`, `hooks.py`.** [Fact, `git diff --name-only`.]

### 1. The font line (OPS-19, OPS-21)
- **Placement: right.** Fact, read `deploy/Dockerfile` L331-336: the block `USER root` / `RUN apt-get update && apt-get install -y --no-install-recommends fonts-lohit-deva && rm -rf /var/lib/apt/lists/*` / `USER frappe` sits after `provision_tenant.sh` (L329) and before `EXPOSE` (L338). The last `USER` is `frappe`, so the containers still run as `frappe`. `update`, `--no-install-recommends` and the list clean-up are in one `RUN`. No version pin (as I advised).
- **Honest cost of "late" (I did not say this in §4).** Every push to dev changes the app code layers above, so the font layer is **re-run on every image build**, not cached: one `apt-get update` plus a 78 KB download. Time: **not measured; estimate 20 to 60 seconds per build** [estimate, based on a typical apt update on a CI runner]. The alternative (early) would be cached but would force one full rebuild of every app layer once. The user chose late; I still agree, because a one-off long build is worse than a small repeat. **New dependency to note:** every image build now needs the Debian mirror. If it is down, the build fails (inference). FYI, P4.
- **Will the build pick it up?** Inference, yes: nothing in `build-image.yml` filters the Dockerfile; it builds from it. **Not proven:** no one has built this Dockerfile with the line. The first real build is the dev push's own Build Image run. **Check:** that run must go green *and* `fc-list` in the running container must show `Lohit Devanagari` (a green build of an old tag proves nothing, lesson in `deploy-pipeline-traps.md`).
- **Image size effect:** about 187 KB installed [estimate, from `apt-cache show`, as proven earlier by the engineer]. Nil.
- **Rebuild-time impact on the rest:** none expected on layers above the line, which are unchanged by this slice's Dockerfile edit. Layers from the hrms `COPY` onward rebuild anyway because code changed.

### 2. Migration content and the dry run (OPS-15, OPS-20)
**What `bench migrate` does for this slice (Fact, read):** no patch; `patches.txt` is not in the diff. `alvoraa_portal.advance_loans.after_migrate` (hooks.py L1005, `advance_loans.py` L342-349) runs `create_custom_fields(FIELDS)` (the **eight new proof/hold fields**, additive, safe to re-run), then `aa.apply_rows()` (the `print` right for HR Manager on Employee Advance, one `ROWS` change) and `aa.sync_all()`. The Print Format arrives through Frappe's normal module sync of the `print_format/` folder in the app. **No row of data is written, changed or deleted.** [Inference for the module sync on a non-developer site: **not proven**; `after_migrate` has no fallback `insert` for the Print Format, so if sync skips it the slip does not exist.]

**Dry run plan (nothing run):**
| Step | Where | What | Status |
|---|---|---|---|
| D1 | A throwaway copy, **not a176 while it records video** | Restore a dump of a dev-like site, run `bench --site <copy> migrate` twice. Read the Print Format back (`frappe.db.get_value("Print Format","Loan acknowledgment slip","modified")`) and say the value; the second run must change nothing. Count the eight fields exist (`frappe.db.has_column`) | **Not done.** Needs the user's yes, and a stack that is free |
| D2 | a176, **after** the video work is finished and the user says so | Same read-back. a176 was seeded from a dump of a175 and its notes do not say whether `migrate` was run there (**not checked**) | **Not done** |
| D3 | Dev (the first real migrate) | The dev deploy runs `bench --site all migrate` itself (`deploy.yml` L570). Because every step is additive and re-runnable, **I recommend D3 stands in for a copy run, if the user says so in the release note** (as OPS-15 already allows). Dev has its own pre-deploy backup (`deploy.yml` L312) | Recommend |
Time on a copy: **not measured**; estimate seconds (eight fields on one table) [estimate].

**One gap to close before dev:** if module sync does not create the Print Format on dev, the post-deploy check in section 5 below fails and the fix is a one-line `after_migrate` insert (OPS-20). That is a fix-forward commit, not a rollback.

### 3. Release-day counts (OPS-16, OPS-22) - FOR THE USER TO RUN, read-only, I ran none
Style follows `/Users/mac/hrlocal-data/release-175/release_counts_175.py` (per-site, `has_column` guard first, prints a line per company). Proposed 176 queries, using the engineer's text from 00 §12 (one version, the Payment Entry test included; the spec's second form should be struck, OPS-22). Sites: `dtc.alvoraa.co`, `grace.alvoraa.co` [from the 175 script; confirm the list].

**Step 0 (lesson 19, so a broken query cannot read as a clean zero):** per site, confirm the columns exist and show a control number.
```sql
-- FOR THE USER TO RUN, SELECT only. Control: must be a real number, not an error
SELECT company, COUNT(*) AS submitted_advances FROM `tabEmployee Advance` WHERE docstatus = 1 GROUP BY company;
SELECT COUNT(*) AS cols FROM information_schema.columns
 WHERE table_schema = DATABASE() AND table_name = 'tabEmployee Advance'
   AND column_name IN ('alvoraa_accepted','alvoraa_declined','alvoraa_not_accepted','alvoraa_opening',
                       'alvoraa_deduction','alvoraa_paid_on','alvoraa_open_signed','alvoraa_open_state');
-- expect 8. Anything less: stop, the field is not on that site and the count below means nothing.
```
**Step 1 (a)-(d):** the four SELECTs in `00-impact-analysis.md` §12 verbatim (I read them against the fieldnames in the code; I did not run them). Where `<FILTER>` appears in (d), run it twice: once with the (a) filter, once with the (b) filter.

| Count | Meaning | If above 0 |
|---|---|---|
| (a) | accepted, deduction made, no payment recorded | no automatic fix; list to that company's HR Manager; HR cancels row by row before the next payroll, on the user's word |
| (b) | old loans with "No" that already have a live deduction | same |
| (c) | all live old loans with "No" (these become On hold) | expected; write the number down, it should equal the "On hold" rows after release |
| **(d)** | of (a) and (b), deductions a **submitted Salary Slip has already taken** | **STOP. Do not release.** Someone was paid less than counsel allows; repayment is the user's and counsel's decision |

Release note must say, per company: the four numbers, date and time, and "I ran SELECTs only". **After the deploy run (a)-(c) again: (b) must be 0 and (a) must not rise.** Never `bench execute` for these (it swallows the real error, lesson 8): use `bench --site <site> mariadb` or the Desk list view with filters. Row lists go only to that company's HR Manager (PRIV-4).

### 4. Rollout, each step on the user's word
**Order: local (done) -> dev -> main. Nothing below has been approved. Nothing is pushed.**

**Before pushing to dev (all of these, in this order):**
1. **Another session's CI must be finished.** Read at the time of writing (`gh run list --branch dev`): the newest dev runs, Build Image and CI at `bba61277f`, are both **completed, success**. The run before (`5f14a8d63`) CI failed and `76cdc5289` was cancelled by the next push, which is exactly the cancel-chain CLAUDE.md §1 describes. **Ask again right before the push; a new push cancels a running CI.** Fetch `origin/dev` first and rebase if it moved (today: 0 behind).
2. **Batch.** One push, not several. 29 commits go together.
3. Run locally before the push: `scripts/check_app_integrity.py`, `check_api_paths.py --max 0`, the DOM suite (expect 60 run, 0 failed). Two static checks (`check_scope_traps`, `check_event_refusals --self-test`) fail on this Mac and on origin/dev too (04 report, host Python 3.9, BSD `date`); **CI on Linux is where they are proven**, so a red CI on those two is a real signal, not Mac noise.
4. **The demo file (CLAUDE.md §5).** `demo/seed_176_browser.py` is on the branch (Fact). `git check-attr merge` says `merge: ours`, so the driver is registered for `demo/`. **Not on `origin/main`** (read: `git show origin/main:demo/seed_176_browser.py` fails). The rule says a matching empty stub goes to `main` in the same session. **Recommend: add an empty `demo/seed_176_browser.py` stub on `main` when (and only when) the user asks for the main push**, and run `git config merge.ours.driver true` before the merge. The seed writes random passwords to a file inside the container and stores none in the repo (read the file's header; not run). P3.

**Dev deploy - FOR THE USER TO APPROVE (I did not run it).**
- Trigger: the push to `dev` starts Build Image, then CI, then Deploy via `workflow_run`. **The automatic Deploy runs the workflow file from `main`, not from dev (lesson 14).** This slice does not edit `deploy.yml`, so the automatic run is fine. Pipeline facts, read in `deploy.yml`: pin file `.image.dev.env`, project `devstack`, smoke site `dev.alvoraa.co`, disk gate before the pull (L280), **a backup of every site before the swap** (L312, `bench --site all backup --with-files`), bare `up -d --remove-orphans` (L519), migrate (L570), `docker restart compose-nginx-1` (L582).
- No env setting, no nginx change, no compose change. `scripts/check_nginx_parses.sh` is not needed, because `deploy/nginx.conf` has an empty diff (04 report AC-115). Re-confirm with `git diff origin/dev...HEAD -- deploy/nginx.conf` before the push.
- Time: **about 7 minutes of wasted wait in the deploy loop** (lesson 22, last measured 22 Sep) on top of the build. Not re-measured.

**Main - FOR THE USER TO APPROVE, only after she has tested on dev and said so.**
- **Night window IST** (memory: main pushes at midnight or early morning), still her word.
- **Timing: not during a payroll run or the last days of the month (OPS-18).** Check DTC and Grace have no submitted Salary Slips for the current month on release day [last known 11 Dec, not re-checked]. Ship before the next payroll is submitted.
- Order on the night: (1) the user runs the section 3 counts; **(d) > 0 stops**; (2) backup (below); (3) merge and push `main`, with the demo stub; (4) wait for Build Image, CI and Deploy; (5) post-deploy checks; (6) the counts again.
- **Backup, FOR THE USER TO APPROVE:** the Deploy workflow already runs `bench --site all backup --with-files` itself, but a hand backup right before the push is the one you can look at. `DEPLOYMENT_RUNBOOK.md` L41 and L176 give the form. After it, look at the dump list and file sizes on the server (`ls -la` of each site's `private/backups`). **A backup you have not looked at is not a backup.** A restore drill is not recommended for a field-adding change; **say so in the release note.**

### 5. Post-deploy checks (dev first, then main). Each says what a pass looks like
Container names: dev `devstack-*`, production `compose-*`. Getting the stack wrong is not a typo.
| # | Check | Pass looks like |
|---|---|---|
| P1 | **Landed three ways (OPS-21).** (i) the pin file (`.image.dev.env` on dev, `.image.env` on production) names the new `dev-<sha>`; (ii) `docker ps` image for **every** app container (backend, socketio, queue-long, queue-short, scheduler) shows the same tag; (iii) the file itself inside the container: `grep -c _start_deduction .../advance_loans.py` is above 0 and `grep -c _deduct_at_accept` is 0 | all three agree |
| P2 | **Assets.** Compare `assets.json` in the sites volume with the one in the image; the JS bundle names must match. The sites volume hides the image's assets | same hashes. If different: the card, Desk and Home still run old words |
| P3 | **Workers are alive (lessons 15, 16).** `docker top` on each worker, `rq:workers` registered, heartbeats recent. Not `docker ps` alone. `df -h /` has headroom | processes exist, workers registered |
| P4 | **Font.** `docker exec <backend> fc-list \| grep -i lohit` | a line with `Lohit Devanagari` |
| P5 | **Fields and Print Format.** Eight new fields exist; the Print Format `Loan acknowledgment slip` exists; HR Manager has `print` on Employee Advance. Read each back and say the value | all present |
| P6 | **Print one slip on a test request** (made-up person, not a real employee) as HR Manager. Download the PDF | one A4 page, Hindi letters visible not boxes, `pdffonts` names Lohit-Devanagari. **Not for signature until counsel and a native reader approve (AC-68, AC-114)** |
| P7 | **Record payment on a test request.** Bank with a UTR, then cash with the tick | a deduction appears only after payment; the toast names the salary month; a second click does nothing |
| P8 | **A refusal reads right.** Record payment with no "Paid by" | only "Choose Cash or Bank transfer.", no "It may have gone through" line (fix round 1) |
| P9 | **Access Log scheduler.** Open one test slip scan; the audit row is queued and written later by the scheduler (04 report finding 5). Check the scheduler is running (`bench --site <site> doctor`, or the Scheduler Log) and that an Access Log row for that File appears after a few minutes (the tick is every 3-4 minutes, memory note) | one row appears. If the scheduler is off, no row until it runs: tell the user |
| P10 | **Card and Home.** An employee card with a request in "accepted, payment not recorded" says nothing is deducted yet; HR Home shows "payment is not recorded" and "N old loans on hold" with the same N as count (c) | N matches (c) |
| P11 | **Error log.** No new entry from `record_advance_payment`, `release_advance_hold`, `open_advance_slip` | none |
| P12 | **Counts again** (section 3, a-c) on main only | (b) = 0, (a) not higher |
| P13 | **Nginx not 502** after the restart (lesson 4): `curl -I` the site | 200/302, not 502 |

### 6. Rollback (OPS-17, OPS-23) - FOR THE USER TO APPROVE if ever used; **a rollback after rows exist is a hand decision, not a command**
**Fix forward first.** The new rule only ever delays a deduction, so a fault in it is safer than the old behaviour.
- **Before any real record or release has been made on the new code:** redeploy the previous image tag with migrations off. Lesson 20: **confirm the previous `dev-<sha>` tag exists in the package the deploy pulls from before you need it** (not checked; do it before the main push). Allow **about 7 minutes** [last measured 22 Sep, not re-measured]. The eight fields and the `print` right stay and are ignored.
- **After real rows exist:** the old code deducts at accept again. **Tell HR first, in writing: stop accepting.** List every On-hold and every "accepted, payment not recorded" row (counts and the per-row list, to that company's HR Manager) before touching anything. Held old loans are already Live and stay un-deducted under old code (00 §13); rows paid or released under the new code keep valid deductions.
- **Data:** nothing to undo in the database, because no patch writes data. The pre-deploy backup is the safety net, **but restoring it throws away every payment HR recorded since**, so it is the last resort and needs the user's word.
- **The font line** is harmless to roll back (boxes come back, so HR must not print slips then).

### 7. Monitoring and capacity
- **No new alert, container, job or queue. (OPS-14 stands.)** One look on day one: Home counts sensible, error log empty for the three new endpoints, Access Log rows arriving, workers alive.
- Capacity: few hundred rows once, a few advances a month [estimate, brief]. Measured on a176 warm, one call each (04 report Task 4): card 476 to 1,461 bytes and 26 to 34 queries; Home rows 505 bytes, 6 queries; 38 to 74 ms. Budget 2.5 s p95 on a phone [nfr-budget.md]. **Not measured:** the same states on origin/dev (so "growth under 1 KB" is inference) and a card with ten older requests. Slip render about half a second for one page [measured by the engineer on a176, not re-timed]. No batch printing is built (OPS-2, OPS-7): HR prints one at a time.
- Disk: a scan is up to 5 MB, a few dozen a year [estimate]; the deploy's own disk gate (L280) is unchanged.

### 8. CI gates (no new one recommended)
- `EXPECTED_BROWSER_TESTS = 60` (line 239): **unchanged, no file added**. Fact for line, branch diff for no change; 60 run, 0 failed per 03 §5 and 04.
- `CEILINGS` in `test_portal_security_010.py`: `advance_loans.py` `ignore_permissions` now 3 (04 report: 45 + 5 OK, ceiling included). The break test (add `ignore_permissions=True`, watch it fail) is in the engineer's evidence; I did not re-run it.
- Static checks: 16 of 18 exit 0 on the Mac, 2 fail on the Mac and on origin/dev for host reasons. `semgrep ... hrms/hrms --error` (ci.yml L186-187) can fail on the new hrms clause: **not checked** whether it does. The hrms `test_employee_documents` run printed nothing (04 report); the clause is covered by `test_ac63` in the hold module. **Gap, P3:** nothing in CI runs the hrms module's own test file for this clause; accept in writing or ask the engineer to run it once with output captured.
- **Nothing in CI proves the font renders.** P4 and P6 above are the gate.

### 9. Lessons checked against this release
1 bare `up -d` (pipeline does it, L519); 2 same tag on every container (P1); 3 pin files (P1); 4 nginx restart (pipeline L582, P13); 5 health host (unchanged, `HEALTH_HOST` in compose); 13 nginx.conf (empty diff); 14 workflow from `main` (deploy.yml untouched); 15, 16 workers and disk (P3, pipeline gate); 19 command ran (step 0 controls); 20 previous tag (section 6); 21 no secret written (the seed writes random passwords inside a container only); 22 wait time (section 4).

### Decision rows

| ID | Recommendation | Why | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-26 | Do not print any slip for signature on a real tenant until counsel approves both sentences and a native reader has looked at a printed page | A wrong or unreadable consent is worse than none | Void consent at DTC | Recommend, P1 | |
| OPS-27 | User runs counts Step 0 and (a)-(d) per site before the main release; **(d) above 0 stops it**; numbers with date and time go in the release note | Production may already deduct without payment | Release of a half-fix | Recommend, P1 | |
| OPS-28 | Treat the dev deploy as the migration dry run (every step additive and re-runnable) and say so in the release note; do D1 or D2 only if the user wants a copy run | A copy run costs a stack and time for no extra data risk | None meaningful | Consider, P2 | |
| OPS-29 | After dev: prove landing three ways (P1), assets (P2), `fc-list` (P4), print one test slip (P6), record payment on a test request (P7), Access Log row (P9) | A green deploy is not a landing | Old JS or boxes for Hindi unnoticed | Recommend, P1 | |
| OPS-30 | Fix forward, not back, once real rows exist; tell HR to stop accepting before any rollback | Old code deducts at accept | Unlawful deduction returns | Recommend, P1 | |
| OPS-31 | Confirm the previous `dev-<sha>` tag exists in the package before the main push | Rollback is a redeploy; no tag, no rollback | No way back | Recommend, P1 | |
| OPS-32 | Before each push: fetch origin/dev, confirm no other session's CI is running, one batched push | A new push cancels a running CI | Cancel chain, dev behind what was built | Recommend, P2 | |
| OPS-33 | Add an empty `demo/seed_176_browser.py` stub on main with the main push; register `merge.ours.driver` first | CLAUDE.md §5 | demo script lands on main | Recommend, P3 | |
| OPS-34 | Accept that the font layer re-runs on every build (est. 20-60 s, not measured); time one real build and note the number | "Late" trades a one-off rebuild for a small repeat | Surprise in CI minutes | FYI, P4 | |
| OPS-35 | Correct §4: `EXPECTED_BROWSER_TESTS` is 60, unchanged | My earlier number was wrong | A false "needs editing" | FYI, P4 | |

**Left behind:** nothing. I created no container, file outside this document, or setting. I fetched `origin/dev` and read GitHub run status only.

**Subtract pass:** removed from my draft a restore drill, a CI font check, a Dockerfile apt cache mount, a new alert and a separate nginx test run (file unchanged). I removed nothing from the decision rows I had already written in §1-4. Kept: one count script, one backup, one written rollback, three post-deploy proofs.
