# 07 DevOps inputs, slice 098 (joiner form on one page, plain HR User)

## §1 Brief, first look (2026-12-06)

**Read:** local checkout `/Users/mac/hr-app`, branch `dev`, SHA 54218858. `alvoraa_portal/alvoraa_portal/` files `joiner_public.py`, `joiner_invite.py`, `joiner_to_employee.py`, `joiner_housekeeping.py`, `www/joining.html`, the submission DocType `.json` and `.py`, the 079 patch, `second_emergency_contact.py`; `deploy/nginx.conf`; `DEPLOYMENT_RUNBOOK.md`. Frappe v16.35.0 read from the container `alv097a-bench` (image `alvoraa-app:dev-52f54cf`) - a throwaway slice bench, **not** production and not `hrlocal-bench`. Nothing was changed, started or deployed. I did not touch production, dev or the server.

**Answer first.** No new container, queue, job or volume is needed. Asks 1, 3, 4, 5 are code and permission changes with no run cost. **Two things need a decision before the brief is final: ask 7 reverses a decision already on record, and ask 6 appears to be built already.**

**There is no production load to measure.** Production has had zero invites, so there is no joiner traffic, no uploaded file and no joiner disk figure on production. Every number below is a limit read from code, or an estimate I label as one.

### Red flags first

| ID | Flag | Label | Level | Recommend | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Ask 7 undoes a ruling.** `joiner_to_employee.py` (module docstring) says the document move is out of scope "on Surbhi's word, 4 November 2026", pending 082-PRIV-1 (who can read an Employee) and 082-PRIV-2 (counsel's written answer on retention). Nothing I read shows either closed. Moving identity documents onto Employee also moves them out of the joiner's own 45-day delete clock (`alvoraa_joiner_document_days`, `delete_the_documents` selects by "attached to the joiner row"). They would then live as long as the Employee. | Proven (read) | P1 until PM + security confirm | Do not size this as a DevOps task. Route to `hrms-product-manager` and `hrms-security-privacy-engineer`. If she still wants it, see OPS-3 for the least-risk mechanics. | |
| OPS-2 | **Ask 6 looks already built.** ALV-495, commit 3ac90381 (28 Nov 2026) adds the three Custom Fields on Employee (`second_emergency_contact.py`), puts them in `COLUMN_FOR_TICK` (nine entries) and in `JOINER_FIELDS` (so erase covers them). `git merge-base --is-ancestor` says 3ac90381 is in `dev` and in `origin/main`. **Not checked:** whether main has been deployed to production since, or the live column list. | Proven in git; deployed state not checked | P2 | Ask Surbhi what is missing from ask 6. If nothing, drop it from the slice. Then there is **no new ALTER TABLE on Employee in this slice at all**. | |
| OPS-3 | **Permission change by JSON alone will not reach every site.** The DocType `.json` gives HR Manager read/write/create and HR User read only. The 079 patch's own docstring says a site that has ever opened Role Permissions Manager has `Custom DocPerm` rows, and Frappe then ignores the shipped rows. So editing the `.json` can silently do nothing on a site, which is the 27 October lesson. | Proven (patch docstring) | P2 | Plan a patch that writes both tables, as the 079 patch does, and read the result back per site after release (count of rows for role HR User on this DocType, in both tables). | |

### Ask 7: uploaded documents become Employee attachments

**What a joiner uploads (proven, `joiner_public.py` lines 93-96):** JPEG, PNG or PDF only, **5 MB per file, 6 files, 20 MB per joiner**, checked on magic bytes. Images are re-encoded to a 1600 px JPEG at quality 82 on the server; PDFs are stored as sent. Files are stored private.

**Typical size: unknown.** No production joiner ever uploaded. Estimate only: a 1600 px, quality 82 photograph of a card is commonly a few hundred KB, so a joiner with 4-6 documents is on the order of 1-3 MB. That is a guess about camera photos, not a measurement. The proven worst case is 20 MB each.

**Does Frappe copy bytes or re-point the row? It depends on which one we write (proven, `frappe/core/doctype/file/file.py` v16.35.0, lines ~835-873 and 610-630):**

- **Re-point the existing File row** (change `attached_to_doctype` / `attached_to_name`): **zero new bytes**. But the joiner's retention clock no longer finds it (see OPS-1).
- **Insert a second File row with the same content**: Frappe hashes the content and, if a File with the same hash and the same private flag exists on disk, **reuses its `file_url` and writes no new bytes**. Deleting one of the two rows deletes the bytes only when no other row shares the hash. So the joiner copy can still be erased at 45 days and the Employee copy keeps the file. Disk cost: **no extra bytes**; one extra database row per document. This is the safer option for retention. The copy must be built from the stored file, not by re-uploading base64 through the web request.
- Nothing here is touched by the "deploys never refresh sites/assets" trap. Uploads live in the site's `private/files` folder in the sites volume, not in `assets`, and a deploy leaves them alone. A page change to `www/joining.html` ships inside the image (it is app code, not an asset), so that file does land with the image tag. **Inference**, not tested; prove it the three ways on release.

**A year of DTC hiring, disk.** DTC has 442 people on payroll (memory note). Hires per year are **unknown to me**. `[ASSUMPTION]` as a bracket: 100-250 joiners a year. At 1-3 MB each that is **about 0.1-0.75 GB a year**. At the proven ceiling of 20 MB each it is **2-5 GB a year**, and that ceiling is not realistic. With the same-content copy there is no doubling. With real byte copies it doubles only until the 45-day clock deletes the joiner copy. **Not checked:** free disk on the production server. I would not call disk a risk from this alone; the lesson-15/16 disk gate still applies to every deploy.

**Backups.** The deploy backs up with `bench --site all backup --with-files` (`.github/workflows/deploy.yml` line 312; `DEPLOYMENT_RUNBOOK.md`), so these files will be in every backup. At the figures above that is small. **Consequence for privacy, not size:** once documents sit on Employee, backups hold them for the backup retention period, not 45 days. Security should note it.

**One retention trap in the code.** `_erase_the_redundant_copies` skips a hired row that "still holds its files" and says the guard "retires itself" when the move ships. If the move re-points the rows, the guard stops and the hired row is erased on the first nightly run after it. That is correct only if the move and the link happen in the **same transaction**; if the move fails after the link, the files must stay on the joiner row. Recommend the engineer says which order and proves it with a test that fails when the order is wrong.

### Ask 5: one page

- **Fact (read and measured today, local file):** `www/joining.html` is already **one document**. The "pages" j0 to j5 are hidden cards in the same file, shown and hidden by script. It is **35,339 bytes**, with inline CSS and two inline scripts, **no external CSS, JS or image request**. `gzip -c` gives 11,763 bytes.
- **So collapsing to one page changes the number of page requests by zero.** It changes how many fields are drawn at once and removes the per-step script. The weight stays at roughly 35 KB.
- **Compression: probably none today.** `deploy/nginx.conf` compresses HTML only for pages listed in a BREACH allow-list (lines ~321-372). `grep joining deploy/nginx.conf` finds nothing, so `/joining` falls to `location /`, **inferred uncompressed**, not tested on a live host. At 35 KB on a 3G line that is a fraction of a second (estimate, ~0.2-0.4 s with round trips), well inside the 2.5 s budget. **Recommend not adding `/joining` to the compress list.** It saves about 23 KB, and it is an edit to the one nginx file that serves dev and production. Cost of ignoring: nothing measurable.
- **The 3G cost is uploads, not the page.** One document can be up to 5 MB, sent as base64 text (about 6.7 MB on the wire), one request per file (`upload_invite_file`). On a slow 3G line that is a minute or more per large file (estimate). Whether the browser shrinks a photo before sending: **not checked.** Recommend the one page keeps one request per file and shows a per-file result, so a dropped signal loses one file, not the whole form.
- **Rate limit worth knowing (proven, nginx.conf `location /api/`):** 120 requests a minute per address, burst 30. Joiner calls go through it. Several joiners on one office Wi-Fi sharing one address, each sending up to 6 uploads plus saves, could meet it. Not a problem for one joiner. Ask 5 does not make it worse.

### Asks 3 and 4 (no run cost, two things to say)

- Removing "bring it on my first day" removes the only way forward for a joiner whose camera or file is refused. The refusal wording (`_bad_type`, `joiner_public.py` ~line 650) and the screen text (`joining.html`, `bring:` string, `j5-bring`) both offer it today. **Flag for the PM:** a joiner on a bad phone with a 5 MB limit is stuck with no way past the button. Who unblocks them, and how, needs an answer.
- A disabled button with the blocking errors beside it means the browser must know the same rules as the server. Recommend the server stays the only judge; the page only displays what the server says, so there are not two rule lists to drift.

### Ask 1: HR User instead of HR Manager

- **Role is the gate in two places only.** `HR_ROLES = ("HR Manager", "System Manager")` is used in `joiner_invite.py` line 154 (`_require_hr`) and `joiner_housekeeping.py` line 376 (`joiner_counts`). I found **no route, rate limit or cache key keyed on role** in those four files and in `field_app_limits.py`: the limiter keys on the signed-in user (hashed), nginx limits key on the address. **Not checked:** the rest of the repository; I did not grep every file for role-keyed caches.
- **No performance effect.** More people may call the same endpoints. The 30-per-hour per-user limit (`details_for_a_new_employee`, `link_the_employee`) is per user, so widening the role does not widen anyone's allowance.
- **Not yet proven:** that a plain HR User can create an Employee on a live tenant. `details_for_a_new_employee` requires `create` on Employee. Frappe HR ships that to HR User, but a tenant that has edited permissions may differ. **Check on the dev tenant**, as HR User, before saying "works".
- The invite makes a User with `ignore_permissions=True` (`joiner_invite.py` line ~603) because HR Manager holds no `create` on User. That path does not depend on the caller's role beyond `_require_hr`, so widening the role widens who can create joiner login accounts. Security owns that call (`hrms-security-privacy-engineer`).

### Ask 6: second emergency contact

See OPS-2. If anything remains: Custom Field creation runs `ALTER TABLE` on `tabEmployee`, and that commits mid-transaction (the known trap). At DTC's size (442 employees, a table of a few hundred rows) **I expect the ALTER to be fast and the lock short** - an estimate, **not measured**. Recommend measuring it once on a copy per `REHEARSAL.md` if any new Employee column is added; do not measure it if nothing new is added.

### Rough run cost

Estimate, not measured: **no new infrastructure, so no new monthly cost.** Disk is the one thing that moves, and only if ask 7 goes ahead: roughly 0.1-0.75 GB a year at DTC's size (assumption above). The release itself is one image, one migrate; the deploy still wastes about 7 minutes in the `bench version` wait (lesson 22).

### What would change the priority

- If ask 7 stays, it needs two answers (OPS-1) before any build. Everything else (asks 1-5) is independent and can go ahead without it. **Recommend splitting ask 7 into its own slice** so the permission and one-page changes are not held by a privacy ruling.
- Release shape: one image, one patch (OPS-3), no nginx change, no new setting. That keeps it out of the "one nginx serves dev and production" risk.

### What I did not check

Production disk and backup size; any live joiner file; whether production has been deployed since ALV-495 (28 Nov); the HR User Employee `create` right on a real tenant; the rest of the repository for role-keyed caches; the browser's image shrinking before upload.

### Subtract pass

Removed from my own draft: a suggested index and a cache for the joiner list (no measured slow query, and zero production rows); a suggestion to compress `/joining` (kept only as "do not do it"); a per-joiner upload dashboard (the existing `joiner_counts` is enough). Kept nothing that adds a moving part.

---

## §2 Design (2026-12-06)

**Read:** `/Users/mac/hr-app`, branch `dev`, SHA 54218858. Files: `www/joining.html`, `www/joining.py`, `joiner_public.py`, `joiner_invite.py`, `field_app_limits.py`, `deploy/nginx.conf`, `deploy/compose/docker-compose.app.yml`, the design `01b-ux-design.md`, the prototype file. Frappe's own `rate_limiter.py` and `make_key` were read from the throwaway container `alv097a-bench` (image `alvoraa-app:dev-52f54cf`), **not** production. Nothing was changed, run, started or deployed. I did not touch dev or production.

### Bad news first

1. **The designer's retry plan makes a rate-limit lock-out worse, not better (P2).** After the cap, every call is refused until the one-hour window ends, and the 5 s / 15 s / 30 s retries cannot succeed. See OPS-4.
2. **The design asks for a photo plus 5 documents. The server's cap is 6 files per joiner, counted as File rows, with no replace (P1 for the hard stop).** One retry whose first try actually landed, or one "replace a blurry photo", fills the cap. The joiner is then told "Bring the rest on your first day", the very escape the design removes. See OPS-7.
3. **The design says nothing is lost on a failed upload. That is not always true.** The file is stored and committed *before* the answer is sent. If the answer is lost on a bad signal, the file is there and the page says it failed. See OPS-7.
4. **The release is not quite "clean".** The settings words (B1) and HR form changes (B2, B3) live in `public/js/` files, which are assets. Assets need the assets-volume check on release. See OPS-12.

### Page weight and load (ask 1)

| Thing | Raw bytes | gzip -9 | Label |
|---|---|---|---|
| Today's `www/joining.html` | **35,339** | 11,752 | **Measured** today, local file (`wc -c`, `gzip -9c`) |
| Prototype `prototype-v1.html` | 45,412 | 14,236 | **Measured** today. It also draws the HR screens and sample data, so it **overstates** the joiner page |
| Real one-page `joining.html` | not built | not built | **Estimate** 36-40 KB raw: today's file plus one bar, a few strings, a script for the bar |

- **Confirmed: one page changes the number of requests by zero.** Measured: `grep` for `<link>`, `<script src>`, `<img>`, `@import`, `url(http` in `joining.html` returns nothing. It is one document with inline CSS and JS. The prototype has no `http://` or `https://` at all. (The page then makes one `open_invite` POST to draw itself; that is today's behaviour and stays.)
- **Compression: none on this route, on purpose.** Read in `www/joining.py` docstring and `deploy/nginx.conf`: `location /` does not gzip HTML (BREACH rule: a compressed page with secrets can leak them). The page carries personal data and a CSRF token, so that is still right. nginx has `gzip on` for other types and **no brotli** (grep of `nginx.conf` found no `brotli`). **Recommend: leave it.** The saving would be about 24 KB, and it means editing the one nginx file that serves dev and production.
- **First paint on cheap Android on 3G: estimate, not measured.** `[ASSUMPTION]` a Slow-3G-class line, about 400 kbps and 400 ms round trip. Transfer of 36-40 KB is about 0.8 s. Add the connection set-up and the `open_invite` call and the first real content is about **2-2.5 s**. That is **inside but close to** the 2.5 s budget (`nfr-budget.md` section 2), so there is no room to add weight. **Recommend a real measurement** on the built page with Chrome's throttling before the release gate. I did not run one.
- `Cache-Control: no-store` is set in `joining.py` line 98 (read), so repeat visits pay the full cost every time. Fine at this size.

### ⚠ DECISION for Surbhi: the autosave limit (ask 2)

**What the code does at the cap (proven, read):**

1. `save_draft` is `@_limited(JOINER_KEY, "user", limit=40)`, one-hour window (`joiner_public.py` line 321, `field_app_limits.py` `WINDOW_SECONDS`). The bucket is the signed-in joiner's login, hashed.
2. Frappe's `rate_limit` counts **every call**, including the one that is refused, and counts a call whose answer never reached the phone. The window is **fixed**, not sliding: it starts at the first call and the counter dies one hour later.
3. At call 41 the server refuses with code `TOO_MANY_TRIES`, HTTP **429**, sentence "Too many tries. Please wait a while and try again.", plus `retry_after_s` (the seconds left).
4. **The page ignores the wait.** `post()` in `joining.html` reads only `_server_messages` and sets `err.refused` only for 403. So the joiner would see the generic sentence, with no time. The design's "Trying again... 5 s, 15 s, 30 s" would **burn three more refused calls and fail each time**, then show Try again, which also fails. The lock lasts **up to 60 minutes** with nothing saved.
5. **Typed answers are not lost by the refusal itself.** A refused call writes nothing, and the earlier saves stay on the row. The page keeps what is typed, on screen. **They are lost if the joiner closes the page, or the phone sleeps and the browser drops the tab.** The page keeps nothing in the browser by design (`joining.html` has `localStorage` only in comments; grep count 2, both comments). The design's "leave this page?" prompt only protects against the joiner leaving on purpose.

**Where the counter lives (proven in code, inferred for production):** Frappe's cache (Redis), key `rl:<method>:<hash>:3600`, prefixed with the site's `db_name` (`make_key`, read), so it is **per site, and per joiner within a site**. Each endpoint has its own bucket (the key includes the method), so saves, uploads, `open_invite` and `submit_invite` do not eat each other's allowance. It is in Redis, not in the worker, so **a worker restart does not reset it**. In `docker-compose.app.yml` the one `redis` runs `--appendonly yes` (read), so a Redis restart probably keeps it too. **Inference**: I did not check how production sets `redis_cache`.

**Worst case worked out (estimate, my arithmetic, not measured):**

| Step | Calls |
|---|---|
| 10 fields, first fill, one save per changed field | 10 |
| The joiner corrects 10 answers on a bad signal | 10 |
| The save before Send | 1 |
| **Base** | **21** |
| Bad signal: say half of those reach the server, the answer is lost, and a retry repeats them (up to 3 retries each, 1-2 used) | +15 to +30 |
| **Realistic worst** | **about 35-50** |
| Nobody-corrects-anything typical | 11 |

**So 40 would be crossed by a hesitant person on a bad line.** The people most likely to hit it are the ones with the worst phones.

**Recommend (advice, not a decision): raise to 120 an hour, and send ONE save at a time.**

- **120 is about 2.5x my realistic worst** and still far below nginx's own 120 requests a minute per address. The cap is a safety net against a stuck loop or abuse, not a rule a normal person should ever meet.
- **Cost at DTC's scale (estimate):** one save is one `UPDATE` plus a commit on one row. Even if 20 joiners hit 120 an hour at once, that is 2,400 writes an hour, about 0.7 a second. Normal use is about 11-50 writes per joiner for the whole form. A hostile joiner with a stolen session is held to 120 writes of at most 500 characters per field (the closed allow-list), about 60 KB an hour. **No measurable load, no disk concern.** DTC has had zero invites; this is a future-capacity question.
- **Do this too, it costs less than any cap change:** the page already sends **all** field values on every save (`typed()` builds every field). So one save in flight at a time, with the latest values, covers every field that changed. A retry then re-sends everything, once, not once per field. That keeps the real count near 11-20 whatever the signal does. It is a rule about the page, not a new component.
- **Stop retrying on 429.** Show the wait from `retry_after_s` instead of "Trying again". Without that the retries are pure waste during a lock-out. This needs the engineer to read the code from the body, because `post()` does not today.
- It is one number in one decorator (`limit=40` to `limit=120`). The test that pins the whole limit table (`__alvoraa_limit__`, `field_app_limits.py`) must be updated with it.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-4** ⚠ | `save_draft` cap 40 to **120** an hour; one save in flight carrying all values; no retry on 429, show the wait | Realistic worst is 35-50; retries during a lock-out cannot succeed | A joiner on a bad line is locked out of saving for up to an hour, and loses answers if the page closes | **Recommend** · P2 | |

### Write volume and database impact (ask 3)

- **Today:** `save_draft` is called from one place, the "Next" at the end of the answers card (`joining.html` line 682). **1 write per form** (all fields in one call), plus one per file upload.
- **Design:** about **11-20 writes** per form with the one-in-flight rule; about 35-50 on a bad line without it. The same row is updated in place each time. **No new rows. No new table.**
- **No Version row from a draft save (proven, read):** `_keep()` passes `ignore_version=True` and its comment explains why it is passed and not set as a flag. The DocType has `track_changes: 1` in its JSON, so **HR's own Desk edits do write Version rows**; the joiner's do not. So there is **no row or version churn** from autosave. What does change: `modified` moves on every save.
- **Per call work (proven, read):** `_mine()` reads the row, `_asked_and_required()` reads the settings, `doc.save()` runs `validate` and `on_update` (`_close_the_sign_in`), then `frappe.db.commit()`, then one log line holding a count and never a value. **I did not time it.** The 500 ms API budget is **unmeasured** for this endpoint. Recommend one timing on dev when the build exists.
- **Capacity:** 442 people at DTC, `[ASSUMPTION]` 100-250 joiners a year (from §1). Production has **zero** invites. This is headroom, not load.

### Uploads (ask 4)

| Thing | Value | Label |
|---|---|---|
| Per file | **5 MB** (`MAX_FILE_BYTES`) | Proven, read |
| Files per joiner | **6** (`MAX_FILES_PER_JOINER`) | Proven |
| Total per joiner | **20 MB** (`MAX_BYTES_PER_JOINER`) | Proven |
| Types | JPEG, PNG, PDF, by magic bytes | Proven |
| Where they land | private `File` rows attached to the submission, site's `private/files` in the sites volume | Proven (read); not in `assets`, so a deploy leaves them alone |
| Photo | stored as 512 px JPEG; other images 1600 px at quality 82 | Proven |
| Upload rate limit | **20 an hour** per joiner on `upload_invite_file`; nginx 50 MB body cap, 120 s read timeout, 120 requests a minute per address with burst 30 on `/api/` | Proven (read) |
| Sent as | base64 text in one JSON request per file (about 6.7 MB on the wire for 5 MB) | Proven |
| Shrunk in the browser first | **Not checked** (no canvas or resize code seen in the parts I read; not grepped end to end) | Not checked |

- **On 3G (estimate):** at about 400 kbps a 6.7 MB request is **about 2 minutes**, which is the nginx 120 s read timeout. `[ASSUMPTION]` that is borderline. A 12 MP phone photo is commonly 2-5 MB, so it fits the 5 MB cap; a 48 MP photo (8-15 MB, estimate) is refused as too big, and today the "bring it on my first day" button is the way out. **With that button gone, a joiner with a big-photo phone has no route.** Recommend the engineer shrinks the photo in the browser before sending, or the PM names who unblocks them. I have not measured either.
- **"Nothing is lost, try again" is not always true (proven in code).** `upload_invite_file` inserts the File and commits (`joiner_public.py` ~lines 618-625) **before** it returns. If the answer is lost, the file is stored and the page says it failed. A retry stores a **second** File row. There is **no replace and no de-duplication**: `_my_files` counts rows, and `_sent_types` matches by file name. So a lost answer, a retake, or a replaced blurry photo each use one of the **6 slots**. The design draws a photo plus 5 documents, which is **6**. There is **no spare slot**.
- **Cost of ignoring (P1 for the hard stop):** a joiner who does everything right but has one retry hits "You have already sent 6 files... Bring the rest on your first day", with the one escape gone and the Send button refusing.
- **Recommend:** (a) raise `MAX_FILES_PER_JOINER` to cover photo + documents + a retry margin, **or** make an upload of a type already held replace the earlier file (delete the old File row in the same transaction); (b) keep the 20 MB total; (c) change the failure sentence to "Check below whether it shows as sent, then try again if not." Replace is the safer for storage and for retention (fewer identity files held); it is a code change, not a new component. The engineer should choose, with the retention clock in mind (the 45-day delete selects by "attached to the joiner row", so a replace must leave no orphan).

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-7** | Make a re-sent document replace the old one (or lift the 6-file cap above photo + 5 + margin). Reword the failure line | Photo + 5 = 6 = the cap, and a lost answer still stores the file | A correct joiner is told to bring documents on day one, or sees "failed" for a file that arrived | **Recommend** · P1 | |
| **OPS-8** | Shrink photos in the browser, or name who unblocks a joiner whose file is refused | The only 3G cost is uploads; the bring-it button is the only way out today | A joiner with a 10 MB camera has no route past the hard stop | **Consider** · P2 | |

### What must never be public (ask 5)

- **Correction to the question: the joiner route is not "unauthenticated by token" any more.** `www/joining.py` says the token is gone and the page needs a signed-in session. The module docstring of `joiner_public.py` says "four session endpoints and zero guest endpoints". `_mine()` throws for Guest. So the endpoints are `open_invite`, `save_draft`, `submit_invite`, `upload_invite_file`, all `POST`, all session-bound, none selects a row by argument.
- **Does the design widen the public surface? No (proven against the design text).** It adds no endpoint, no guest route, no new argument that picks a row, and no new asset host. The only new client work is the bar, the autosave and the leave-page prompt, all inside the existing inline script. HR-side changes (B2, B3) are Desk scripts behind login.
- **ALV-343 is not undone by the design.** The CSRF token comes from `get_csrf_token()` in `joining.py` and `post()` sends `X-Frappe-CSRF-Token` on every call. The design adds calls through that same `post()`. **Condition:** the new autosave and "Try again" must go through `post()`, not a new `fetch` or `sendBeacon`, or they would bypass the token. `navigator.sendBeacon` on page leave would do exactly that and send no CSRF header; **do not use it** for the last-chance save. I did not re-run the ALV-343 test.
- **Do not** put an answer in a URL, a query string or a log line. The save's log line holds a count (proven).
- `lock_to_the_joining_page` (hooks, `before_request`) keeps a joiner's session to this page; I did not re-read it.

### Caching and the "Saved" indicator (ask 6)

- **Nothing in the design would be wrong if a response were cached.** The page is `no-store` and `noindex`. Every call is a `POST`, which is never cached by a browser or by nginx's default. The page has no service worker (grep of `joining.html`: no `serviceWorker`).
- **The "Saved" tick is drawn from the resolved call, not from a stored value** (inference from the design and `post()`). Keep it that way: **never show "Saved" before the server's success answer**. Cost of showing it early: a joiner believes an answer is on file when the save was refused.
- A reply that comes back as a login page (a lapsed session) is read by `post()` as `res.json()` failing, which it turns into `{}` and a **success**. `post()` returns `body.message || {}` when `res.ok` is true. A 200 HTML page would pass `res.ok` and read as saved. **Not tested**; recommend the engineer tests that a session that ended shows "Not saved", not "Saved". (Inference from reading `post()`.)

### The permission widening (ask 7), platform view only

- **Rate limit on creating logins:** `make_sign_in` is `@_limited(HR_KEY, "user", limit=30)` per HR user per hour (read, `joiner_invite.py` line 507). `cancel_invite` is also 30. Per **user**, so more HR Users **raise the total** but not anyone's own allowance.
- **Does a burst hurt?** No (estimate). Each is one `User` insert with a password hash and one row update. Thirty an hour is far below anything the database notices. Not timed.
- **Audit trail (proven, read):** the call logs "joiner sign-in made: <row> by <user> at <time>, <days> day access", never the password or name. `User.owner` and `creation` record the HR user, and `Alvoraa Joiner Submission` has `track_changes: 1`, so HR's edits to the row are in Version. **Not checked:** whether anyone reads `alvoraa` logger output on production, and `security.log` has been empty on production (ALV-391, memory note), so a refusal there is invisible. FYI for security.
- `user.insert(ignore_permissions=True)` is a bypass behind a wider role. The permission model is the security agent's, not mine.

### Red flags and release shape (ask 8)

**Mostly confirmed, with two corrections.**

- **Confirmed (proven by reading):** no new container, queue, scheduled job, volume, setting or run cost. No nginx change. No new request on the page. No new table.
- **Correction 1: assets.** The settings words (B1, in `public/js/ess/portal.js`) and the HR form changes (B2, B3, in `public/js/alvoraa_joiner_submission.js`) are **assets**, not app code like `www/joining.html`. The sites volume hides the image's assets (memory: deploys never refresh `sites/assets`), so a green deploy can leave the old JS in place and HR would still see "bring it on my first day" wording. **The release proof must compare `assets.json` in the volume with the image, and read the changed string from the served file.** `.github/workflows/deploy.yml` was not re-read for this section; I am relying on the memory note and §1.
- **Correction 2: the patch.** The brief says one patch. I agree, and it must do this (the HR User permission on `Alvoraa Joiner Submission`; see OPS-3 in §1):
  1. **Write both tables**, `DocPerm` and `Custom DocPerm`, as the 079 patch does, because Frappe ignores the shipped rows on a site that has any custom row.
  2. **Run by itself safely a second time:** look for an existing row for role HR User, permlevel 0, on this DocType in each table before inserting. Set only the flags Decision 1 needs. **Never add `export` or `delete`.** Leave every other role's row alone, and every site's own hand-made rows alone (DTC has 18 hand-made permlevel rows on other doctypes; do not generalise from those).
  3. **Skip a table that does not exist** (the 079 patch already does), and make no change when the row already holds the wanted flags.
  4. **Clear the permission cache after**, and read back per site: count of HR User rows for this DocType in both tables, and the flags in each. Say the values read.
- **Not a patch:** the hard stop (B6) is server code. DTC has zero invites, so there are **no old "bring it" rows to repair**. `[ASSUMPTION]` the same holds on every tenant where the feature is on; the engineer should count rows read-only on each (design open question 8).
- **Migrate time:** no new field, so **no `ALTER TABLE`** (second emergency contact is already shipped, §1 OPS-2). I expect a fast migrate. Not measured; no dry run is needed for a permission-row patch, but the `REHEARSAL.md` copy is still the right place to run the patch twice and prove the second run changes nothing.
- **Deploy waste stands:** about 7 minutes in the `bench version` wait on every deploy and rollback (lesson 22). Not this slice's job.

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-9 | Page weight: do not add `/joining` to the gzip list; measure first paint with throttling on the built page | 35-40 KB is fine; budget is close; BREACH rule is deliberate | Editing the shared nginx file for a 24 KB gain | **FYI** · P4 | |
| OPS-10 | New saves and "Try again" go through `post()` only; no `sendBeacon` | `post()` carries the CSRF token (ALV-343) | ALV-343 quietly undone | **Recommend** · P2 | |
| OPS-11 | "Saved" only on the server's success; test that a lapsed session shows "Not saved" | `post()` treats a 200 non-JSON reply as success | A joiner believes answers are on file | **Recommend** · P2 | |
| OPS-12 | Release proof for assets: `assets.json` in volume vs image, plus the changed string read from the served file | B1-B3 are asset files | HR sees the old words after a green deploy | **Recommend** · P2 | |
| OPS-13 | One idempotent patch writing both permission tables, read back per site | See above | Permission change silently ignored on a site | **Recommend** · P2 | |

### What I did not check

Real 3G timing (none run); the time one `save_draft` takes; production Redis config for `redis_cache`; whether the browser shrinks photos (not read end to end); `deploy.yml` asset handling in this pass; `lock_to_the_joining_page`; DTC's real field and document list; what the built page weighs; the prototype's retry and counter behaviour (I read its size only, not its script).

### Left behind

Nothing. I read files and ran `wc`, `gzip` and read-only `cat` in the container `alv097a-bench`. I wrote only this section.

### Subtract pass

Removed from my own draft: a suggestion to add a server-side rate-limit dashboard (no measured need); a CDN or object-storage idea for uploads (zero production uploads); a Redis persistence check on production (not needed to give the number). Kept: one-save-in-flight, which is a rule on the existing page and costs nothing to run. Removed nothing that the requirement needs.

---

## §3 Requirements (2026-12-06)

**Read:** `/Users/mac/hr-app`, branch `dev`, SHA 54218858 (still HEAD when I read). Files: `01b-ux-design.md` sections 14 and 15, `joiner_public.py`, `joiner_invite.py`, `joiner_housekeeping.py`, `field_app_limits.py`, `deploy/nginx.conf`, `prototype-v2.html`. Nothing changed, run or deployed; nothing touched on dev or production. Numbers marked **Measured** were taken today on local files.

**What changed in the design since §2:** validation only at `submit_invite`; strict mobile; address minimum 6; the file cap 6 to 12 with replace-on-retake. Her answers on the cap (40 to 120) and on upload limits are **not** given yet; where I need one it is marked `⚠ DECISION`.

### Bad news first

1. **Replace-by-type is dangerous as the code is built today (P1).** The server finds "which type has a file" by checking whether the type's name appears **anywhere inside** a stored file name (`_sent_types`, `joiner_public.py` lines 238-252). Two document types where one name contains the other (for example "Aadhaar" and "Aadhaar Card"), or two that share their first 40 characters (file names cut the type at 40), would let a retake of one **delete the other's file**. The photo is stored as `joiner-<row>-photo.jpg`, so a document type called "photo" would collide with it. OPS-19 closes this.
2. **Nothing alarms, and I cannot make something alarm without new infrastructure.** See OPS-28 to OPS-30. Plainly: **no mechanism exists today that tells anyone a joiner is stuck.** A refusal (429, a validation error, a refused file) writes nothing anybody reads.
3. **First paint on slow 3G is at or past the 2.5 s budget by estimate.** The extra words and the bar add little; the round trips dominate. See OPS-26.
4. **The design's "Sent: {file name}" line may make the page longer.** The server's stored name is `joiner-<random row id>-<type>.jpg`, long enough to wrap. Show the joiner's own file name or just the document name, or the 4.0-screen worst case gets worse. See OPS-24.

### A. The `save_draft` cap and autosave behaviour

Facts carried from §2 (proven, read): the counter is Frappe's Redis cache key `rl:<method>:<hash>:3600`, per site and per joiner login, one bucket per endpoint, fixed one-hour window, **every call counts including refused ones and calls whose reply never reached the phone**. At the cap the server answers HTTP 429, code `TOO_MANY_TRIES`, with `retry_after_s`. `post()` in `joining.html` does not read that code or that wait.

| ID | Requirement | How it is tested (must be able to fail) | Level | Decision |
|---|---|---|---|---|
| **OPS-14** ⚠ | `save_draft` is limited to **120 calls per joiner per hour**, in `@_limited(JOINER_KEY, "user", limit=120)`. No new setting. | Read `save_draft.__alvoraa_limit__`: it must equal `("joiner_token_key", "user", 120, 3600)`. Over real HTTP call 120 times, all succeed; the 121st returns 429 `TOO_MANY_TRIES` with `retry_after_s` above 0. Run the same script against the old value and watch the 41st call fail, so the test is shown able to fail. Update the table-of-limits test. | **Recommend** · P2 | |
| **OPS-15** | The page keeps **one save in flight**. A change made while a save is in flight sets a "dirty" flag and **one** follow-up save is sent with the latest values of **all** fields. Never one request per field. | Page test with a stubbed `fetch`: change 10 fields in one second, count calls: at most 2. With the stub failing every call, count calls over 3 minutes: at most 4 per dirty cycle (1 + 3 retries), never 4 per field. | **Recommend** · P2 | |
| **OPS-16** | **A 429 is never retried.** On `TOO_MANY_TRIES` the page stops auto-retry, reads `retry_after_s`, and says in the alert slot **and the screen-reader status region**: "Not saved yet. Too many saves in a short time. Wait {n} minutes, then press Try again. Your answers are still on this page, so keep it open." **Try again** stays disabled until the wait has passed (a press before then would be a refused call that still counts). The leave-page prompt stays on. All other failures keep the designed 5 s, 15 s, 30 s, then stop. | Stub a 429 with `retry_after_s: 1800`: exactly one call is made, no retry timers exist afterwards, the sentence shows "30 minutes", the button is disabled, typed text is unchanged, the leave prompt fires. Stub a network error: exactly 3 retries. | **Recommend** · P2 | |

**Why 120 and not a bigger number (estimate, my arithmetic, from §2):** realistic worst case 35-50 calls without OPS-15; about 11-20 with it. 120 leaves headroom of 2.4x over the worst and is about 6x the realistic. **Cost at DTC's scale:** 20 joiners at the cap at once is 2,400 `UPDATE`s an hour, about 0.7 a second; not measurable. A stolen session is held to 120 writes of at most 500 characters per field an hour.

### B. Files: the cap, the bytes and the replace

Facts (proven, read): 5 MB per file; `MAX_FILES_PER_JOINER = 6`; `MAX_BYTES_PER_JOINER = 20 MB`; the 20 MB is the sum of the **stored** sizes, and images are re-encoded to 1600 px at quality 82 (photo 512 px) **before** they are stored, so the stored size of a photograph is far below what the phone sent. Files are private `File` rows on the submission. Frappe re-uses the bytes when two `File` rows have the same content, and removes the bytes only when no other row shares them (read in §1 from `file.py`).

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| **OPS-17** | `MAX_FILES_PER_JOINER` is **12**. The 13th file is refused with a sentence that does **not** say "Bring the rest on your first day" (both refusals, `joiner_public.py` ~571-575 and ~589-592), and that gives the HR contact line from `hr_contact()`. | Upload 12 distinct types: all stored. The 13th: refused, sentence read back, grep it for "first day": no match. | **Recommend** · P1 (it is her decision, now a requirement) | |
| **OPS-18** | `MAX_BYTES_PER_JOINER` **stays 20 MB** and is **not** moved up with the count. The total check **excludes the file being replaced**, so swapping a 4 MB PDF for a 4 MB PDF at 18 MB used is accepted. | (a) Fill to 18 MB of stored bytes, replace one 4 MB file with another 4 MB file: accepted. (b) Same total with a **new** type: refused. Prove (b) fails before the fix and passes after. | **Recommend** · P2 | |
| **OPS-19** | **A replace matches the old file by the exact stored-name pattern for that type, never by "name appears inside".** The same exact match is used by `_sent_types`, so the page and the server agree. The photo's reserved name cannot be matched by a document type. | Fixtures: types "Aadhaar" and "Aadhaar Card"; two types that share their first 40 characters; a type named "photo". For each, retake one and assert **only that one** file changed and the other still exists. These tests must fail on today's substring code (run them first against it). | **Recommend** · **P1** | |
| **OPS-20** | **A replace is all or nothing.** Order: validate the new file, **store the new one**, then delete the old one, **one commit at the end**. A failure at any point leaves the old file's `File` row **and its bytes on disk** exactly as before, and leaves exactly one file for that type. This is what makes "Your earlier file is still held" true. | Inject a failure (a) in the new file's insert, (b) in the old file's delete. After each: the old `File` row exists, `os.path.exists` on its bytes is true, the count for that type is 1, and the joiner can read the file name back from `open_invite`. Show each test fails if the order is reversed (delete first). | **Recommend** · **P1** | |
| **OPS-21** | **What a replace does with the old bytes:** the old `File` row is deleted; its bytes are removed from disk **unless another `File` row points at the same content**. A replace with identical content leaves one row and the bytes in place. A replaced file never survives as an orphan row or file. | Replace with different content: old row gone, old path gone from `private/files`. Replace with identical content: one row, path present. Count `File` rows and files on disk for the submission before and after: equal. | **Recommend** · P2 | |
| **OPS-22** | **Two uploads of the same type at the same moment give one file.** The upload takes a row lock on the joiner's submission (`for_update`) before it counts and before it stores. | Fire two simultaneous uploads of one type (two threads or two processes against a test site). Afterwards: exactly one file for the type. Remove the lock and watch the test fail. | **Recommend** · P2 | |
| **OPS-23** ⚠ | `upload_invite_file` is limited to **40 per joiner per hour** (today 20). | `__alvoraa_limit__` equals `("joiner_token_key","user",40,3600)`. 12 documents with one retake and one retry each is 36; the 41st call is refused 429. | **Recommend** · P2 | |

**Why 40 for uploads (estimate):** 12 files × (the first send + one retake + one retry) = 36. The 20 an hour that exists now would lock a joiner with 12 documents out after the 20th call, the same trap as the drafts. **Disk bound (estimate):** 20 MB × `[ASSUMPTION]` 250 joiners a year is at most 5 GB a year **if everyone sent the ceiling**; a photo is a few hundred KB after re-encoding, so expect well under 1 GB. **Not measured.** The disk gate before every deploy (lessons 15 and 16) is the only guard I would rely on.

### C. The 3G upload path at 12 files

Facts (proven, read): each file is **one JSON request** with the file as base64 text, about 6.7 MB on the wire for a 5 MB file. nginx allows 50 MB bodies and `proxy_read_timeout 120s`, `proxy_send_timeout 60s` (`deploy/nginx.conf` lines 176-179). `client_body_timeout` is **not set** in `nginx.conf` (grep returned nothing), so nginx's default applies.

- **Does anything time out at the proxy before the app sees it? Inferred: no, for a line that keeps moving.** nginx's default `client_body_timeout` (60 s) is the gap between two reads of the body, not the total time; and `proxy_read_timeout` starts once nginx has forwarded the body and waits for the app's reply, which is a re-encode, not a transfer. A stall of more than 60 s mid-upload would end it with a 408. **Not tested.** **Not checked:** whether production sits behind anything else (a CDN or load balancer) with its own limit. I could not check that without touching the server.
- **Time (estimate, `[ASSUMPTION]` Chrome's "Slow 3G" 400 kbps, "Fast 3G" 1.6 Mbps):**

| One file | Slow 3G | Fast 3G |
|---|---|---|
| Raw 12 MP camera photo, 3 MB, sent as 4 MB of text | about 80 s | about 20 s |
| The maximum, 5 MB file, 6.7 MB sent | about 134 s | about 33 s |
| 11 documents + photo, **no shrink**, 3 MB each | **about 16 minutes** | about 4 minutes |
| Same, **shrunk in the browser** to 1600 px at 82 (about 0.3-0.8 MB, `[ASSUMPTION]`) | about 2-3 minutes | about 30-60 s |

- **Not measured:** the 12-file total, the shrink size, any real phone. These are my arithmetic.

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| **OPS-24** | **One upload in flight at a time**, in the order the joiner chose. **No automatic retry** of an upload (a silent retry spends a joiner's mobile data and a rate-limit call). Each file shows its own result. **When the page gets no answer at all** it says: "We could not tell whether this arrived. Press the button again. It will replace the file, not add another." **Only when the server answered with a refusal** may it say "Your earlier file is still held." The line under a held file shows the **joiner's own file name or the document's name**, not the server's stored name. | Stub: server answers 417: the "earlier file is still held" sentence shows and an earlier file really is held (join with OPS-20). Stub: no answer (abort): the "could not tell" sentence shows. Two files chosen quickly: calls are made one after the other, never together. Page check: no stored name `joiner-` appears in the DOM. | **Recommend** · P1 for the wording (a claim the page cannot always know) | |
| **OPS-25** ⚠ | **The page shrinks a photograph to 1600 px, quality 82, in the browser before sending it** (the same numbers the server uses, for photos only, PDFs untouched). If the browser cannot shrink it, send as is. | A fixture 8 MB JPEG: the request body is under 1.5 MB, and the server still stores a valid image. A fixture PDF: sent byte for byte. A fixture the browser cannot decode: sent as is, no error. | **Recommend** · P2 | |

**Correction to OPS-25, by the lead session, 6 Dec 2026 (read in source, `joiner_public.py:615-617`):**
this treatment **already exists on the server.** Every uploaded document is re-encoded with
`employee_photo._reencode(blob, 1600, 82)`, and the joiner's own photograph with
`employee_photo.STORED_EDGE` / `STORED_QUALITY` (512 at 82). So OPS-25 is **not new behaviour and
not a new number** - the 1600/82 pair is lifted from the code that already runs, which is why it is
the right pair to use.

What OPS-25 actually asks for is to **do the same shrink in the browser as well**, and the reason
stands: the server shrinks the file **after** it has arrived, so today the joiner still pushes the
full-size original over 3G and still meets the 5 MB cap, which is checked before anything is
decoded (`joiner_public.py:578` and `:587`). Moving the shrink forward is what saves the upload
time and what stops a 48 MP photograph being refused outright. Stated this way it reuses an
existing treatment rather than inventing one, which is what `.claude/context/no-over-engineering.md`
asks for.

**Why OPS-25 (and what it costs):** the server's 5 MB cap refuses a 48 MP photo (about 8-15 MB, estimate), and with "bring it on my first day" gone that joiner is stuck; and upload time is the only real 3G cost in this slice. It is about 20 lines of page code, no new request, no new dependency, about 0.5 KB. If Surbhi says no, the alternative is OPS-8 in §2 (name who unblocks them).

### D. Page weight, re-measured

| What | Raw | gzip -9 | Label |
|---|---|---|---|
| Today's `www/joining.html` | 35,339 | 11,752 | **Measured** today (§2) |
| `prototype-v1.html` | 45,412 | 14,236 | **Measured** today (§2) |
| `prototype-v2.html` | **50,354** | **15,851** | **Measured** today, local file, `wc -c` and `gzip -9c` |

- **v2 is 4,942 bytes bigger than v1.** The prototype also holds HR screens, sample data and a "Signal" switch, so it **overstates** the real page. **Estimate for the real joiner page: 42-46 KB raw** (today's 35.3 KB plus 7-11 KB for the bar, about 20 validation sentences, the `inputmode`/`autocomplete` attributes, the autosave states, the replace states, the retry code, the browser shrink). **Not built, not measured.**
- **Does the extra pass 2.5 s on slow 3G? Probably not by itself, but the whole page is at the edge.** On Slow 3G the extra 7-11 KB costs about 0.15-0.25 s. The page's total first content is **about 2.3-2.8 s** (estimate: 0.9 s to send 46 KB, about 1.2 s of connection set-up at 400 ms round trips, about 0.4 s for `open_invite`). On Fast 3G it is about 1.1 s. **The nfr budget says "3G phone profile" and does not say which one.** That choice decides whether this passes.
- This page is **not** compressed on purpose (BREACH rule, read in `www/joining.py`). Compression would save about 30 KB, about 0.6 s on Slow 3G. I still do not recommend touching the shared nginx file for it, but the option exists if the measurement fails.

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| **OPS-26** ⚠ | The **built** `joining.html` is **at most 48 KB raw**, and first content on the built page is measured with Chrome throttling on dev. **Pass line: 2.5 s on Fast 3G.** The Slow 3G figure is recorded as a stress number, not a gate. If the built page is over 48 KB or Fast 3G is over 2.5 s, stop and escalate (options in order: shorten strings; then discuss compression with security). | `wc -c` of the built file; one throttled run, the time and the profile written down. | **Recommend** · P2 | Confirm the profile |

**Length (the four-screen criterion): does anything I see make it worse?** Yes, two small things, both avoidable: the server's stored file name under each held file (OPS-24 keeps it out), and the 429 sentence in OPS-16, which is long. It goes in the bar's alert slot, which is already counted in the 195 px, and in the status region, which takes no height. **I measured no phone screen height; I did not run the prototype.** Nothing else I read changes the 4.0.

### E. Sending

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| **OPS-27** | **The page does not call `submit_invite` while its own check says something is outstanding.** `submit_invite` keeps `limit=10` an hour per joiner. A server refusal for a wrong value is therefore a rare event (page and server share the 14.8 table), not a routine one. | Page test with a stubbed `fetch`: press muted Send with two wrong values: zero `submit_invite` calls. Send with everything right: one call. | **Recommend** · P3 | |

### F. Monitoring: what we can see, and where nothing exists

**What exists today (proven by reading code, except where marked):**

| Signal | Where it lives | Who reads it | Good enough? |
|---|---|---|---|
| Unhandled server errors (HTTP 500) | Frappe's Error Log table, in Desk | Nobody on a schedule | **Inferred** (Frappe's normal behaviour); not checked on production |
| Refusals: rate limit 429, validation 417, file refused | **Nowhere.** They are answers, not errors | Nobody | **No signal at all** |
| `joiner draft kept`, `joiner file received`, `joiner sign-in made` lines (count and row, never a value) | `frappe.logger("alvoraa")`, a file in the bench's logs | Nobody | **Not checked** that the file is written on production |
| `security.log` | 0 bytes on every site, production too (**ALV-391**) | - | **Worthless. Nothing in this slice may depend on it.** |
| `joiner_counts(days)`: sign-ins made, submissions received, "submissions never exceed sign-ins" | An API call only; **no screen** shows it (design section 0, item 4) | Nobody | A count, not an alarm |
| A warning to HR before retention erases data | `Notification Log`, `joiner_housekeeping._warn_hr_before_the_backstop` | HR | About retention, not about a stuck joiner |
| Any push alarm, pager, uptime check or email on failure | **Not found in this repo. Not checked on the server.** | - | **No mechanism exists.** ALV-583 (five days of a punch loop, nothing alarmed) is the same gap |

**Plain answer to "how would we know it broke without a joiner ringing HR?": today, we would not.** Nothing in the joiner flow sends anyone a message when it fails. The only people who would find out are the joiner and whoever they ring. I am not recommending a new alarm stack for this slice (no measured need, zero invites so far, and `no-over-engineering.md`). I am recommending three cheap things that need no new code except the one marked.

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| **OPS-28** | **Before the first real invite, prove the signals on dev.** On a dev copy, run one joiner start to finish (invite, open, a draft save, a file, a replace, Send). Read back, and write down the value read: the three `alvoraa` log lines exist in the log **file**, the row's `modified` moved, `joiner_counts(7)` shows 1 issued, 1 submitted, `invariant_holds` true, and the Error Log has no new row. Then force one failure (for example a 429) and write down where it shows: **expected: nowhere**, and the release notes say so. | The read-backs in the release notes, with dates. A line that is missing is a finding, not a pass. | **Recommend** · P1 for "first real use" | |
| **OPS-29** ⚠ | **The first DTC joiner is a watched pilot, and for the first 14 days one named person runs three read-only checks once a day.** (1) `joiner_counts(7)`. (2) Error Log rows since yesterday whose text names the four joiner endpoints. (3) Every row in status Invited older than 2 days with no `modified` change since creation (a joiner who never started). Five minutes a day. The person says in one line "nothing found" or what they found. | Does the owner exist and has the owner done day 1: a named person and a dated note. | **Recommend** · P2 | **Surbhi to name the owner.** My suggested value: whoever at Alvoraa runs DTC onboarding, with HR at DTC told to ring that person on the first stuck joiner. |
| **OPS-30** ⚠ | **No new alarm is built for this slice.** The gap is written into the release notes and logged as one ticket: "no alarm on any joiner or punch failure path (ALV-391, ALV-583, 098)". Not built: a scheduled "stuck joiner" notification (about 15 lines in the existing `joiner_housekeeping.daily`, using the existing `_tell`). | The release notes contain the gap sentence and a ticket number. | **Consider** · P3 | **Recommended value: do not build now.** Revisit after the first 5 real joiners, when there is a measured number of stuck ones. If she wants it built, say so: it is a code change in an existing job, no new job. |

**What does NOT need to exist (nothing needed here):** no new queue or worker (the joiner flow is synchronous, read in `joiner_public.py`); no scheduled job beyond the existing daily one; no log shipping; no dashboard.

### G. The release and the patch

Facts: the settings words (B1) are in `public/js/ess/portal.js`; HR form changes (B2, B3) are in `public/js/alvoraa_joiner_submission.js`; both are **assets**. `www/joining.html` and the Python files ship **inside the image**. The sites volume hides the image's assets (memory: deploys never refresh `sites/assets`). The **joiner form is already ON at DTC** (`form_is_on()`, read; DTC state is from memory, **not re-checked**), so this release changes a live tenant's page, with zero invites to disturb.

| ID | Requirement | How it is proven (commands are for the user to approve; I ran none) | Level | Decision |
|---|---|---|---|---|
| **OPS-31** | **A landing is proved four ways, on each stack, and the notes say the value read.** (1) The pin file for that stack names the new tag (dev `.image.dev.env`; production's `.image.env`). (2) **Every** app container of that stack reports that tag (count them; the count is in the note). (3) `www/joining.html` **inside the container** contains a new string (for example the "Not saved yet." text) and does **not** contain the "bring" string. (4) **Assets:** `assets.json` in the **sites volume** names the same bundle file names as `assets.json` in the **image**; and the **served** `portal.js` and `alvoraa_joiner_submission.js`, fetched from outside over HTTPS, contain "Must send" and do **not** contain "first day" or "Must answer for". If (4) differs, the release has **not** landed, whatever the green run says. | The four read-backs, with the stack, tag and SHA named. A green run is not a pass. | **Recommend** · **P1** | |
| **OPS-32** | **The permission patch is safe to run twice.** It writes **both** `DocPerm` and `Custom DocPerm` for `Alvoraa Joiner Submission` (a site with any custom row ignores the shipped ones). It (a) skips a table that does not exist; (b) adds a role row for HR User, permlevel 0, **only if none exists**, and otherwise sets only the flags that are missing; (c) **never sets `export` or `delete`** on that row, in either table; (d) leaves every other role's row, and every hand-made row on other doctypes, alone; (e) grants only the flags a test shows are needed (read stays; add only what the "make employee record" and "link" calls need); (f) clears the permission cache at the end. | Run it twice on a copy (`REHEARSAL.md`): row counts and flags are identical after run 2. A script reads both tables and fails if any HR User row for this DocType has `export=1` or `delete=1`. Fail the test on purpose by giving the patch an `export` flag first. Run it on a site with and without a `Custom DocPerm` row. | **Recommend** · P1 | |
| **OPS-33** | **"Every site is patched" is counted, not claimed.** After migrate, list the sites on the stack, and list the sites with the patch's `Patch Log` row. The two numbers are in the notes and are equal. A migrate that stopped part-way (a big queue of permission deletes once stopped one in the middle, memory) is named if the numbers differ. Then read back, **per site**, the HR User rows for this DocType in both tables and their flags. | The two counts and the per-site read. | **Recommend** · P1 | |
| **OPS-37** | **The release changes no nginx file.** `git diff <previous main>..<release> -- deploy/nginx.conf` is empty. If it is not, `scripts/check_nginx_parses.sh` runs first (lesson 13). | The empty diff, pasted. | **Recommend** · P2 | |

**Migrate time:** the slice adds no column, so no `ALTER TABLE`. I expect a fast migrate. **Not measured.** A dry run on a copy is still the place to run the patch twice.

### H. Rollback

**Plain answer:** an image rollback is "redeploy the previous tag with migrations off" (lesson 20; production pulls only during a deploy). It undoes the **code**. It does **not** undo the **permission rows** or any **data written under the new rules**.

| What happens on rollback | Effect | Proven? |
|---|---|---|
| The old page returns: "bring it on my first day" is back; the old server accepts a promise as an answer | A joiner can send without a document again | Inferred (the old code does that today) |
| **HR User keeps the rows the patch added** | With the old code, `_require_hr` (HR Manager and System Manager only, read in `joiner_invite.py`) still refuses an HR User at the API, but **Desk permissions on the DocType stay wider**: an HR User can open, edit and create a submission row directly. **That is the dangerous half.** | Inferred from `DocPerm` semantics and the code; not tested |
| Rows already submitted under the hard stop | Complete rows. The old code reads them as complete. Nothing to repair | Inferred |
| Files held under the 12 cap (7 to 12 files) | The old code refuses **new** uploads (6 or more held); it does not delete anything. Send is not blocked by file count (not re-read) | Inferred |
| A file replaced by a retake | The old file is gone, as designed. Not restored by a rollback | By design |
| DTC has **zero** invites on production | So today there are no rows in any of these states on production. **Not checked** on other tenants | From memory; **not checked** |

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| **OPS-34** | **The rollback is written before the release, and the previous tag exists in the package production pulls from.** The notes name the previous main tag and prove it is present in `alvoraa-app` (not the old public package). Likely previous main is `e33c8790` (5 Dec release, **from memory, not verified**). The deploy waits about 7 minutes in the `bench version` loop on a rollback too (lesson 22; measured on dev 6 min 54 s and production 7 min 09 s on 22 Sep). | The tag listed from the package, and the measured time of a **dev** rollback in the notes. | **Recommend** · P1 | |
| **OPS-35** | **A reverse step for the permission rows is written with the patch, for the user to approve.** It removes only the HR User rows **this patch added** on this DocType, in both tables, and it is idempotent. It needs the patch to leave a trace that says what it added (the first run records which rows it created; a row that already existed before the patch is **not** removed on reverse). Reverse is run **with** an image rollback, not instead of it. | On a copy: run patch, run reverse, read both tables: identical to the start. A pre-existing hand-made HR User row survives the reverse. | **Recommend** · P1 | |
| **OPS-36** | **HR User capabilities: nothing new needed for rate limits.** `make_sign_in` (30 an hour), `cancel_invite` (30), `details_for_a_new_employee` and `link_the_employee` (30) are keyed on the signed-in user, so widening the role raises the total allowed, not any person's allowance. Thirty logins an hour is one `User` insert each (a password hash and a row update); no burst of that size will be noticed by the database (estimate, not timed). The test only pins the four numbers. | `__alvoraa_limit__` for the four endpoints equals `(hr_user_key, "user", 30, 3600)`; a test of a 31st call refused already exists in spirit; add it for an HR User login. | **FYI** · P4 | |

### What I did not check

Real 3G timing and the built page's size; whether any CDN or second proxy sits in front of production; `client_body_timeout` behaviour on the live nginx; whether `alvoraa.log` is written on production; whether any uptime or alarm service watches the server; the previous main tag's presence in the package; DTC's real list of fields and documents; how many sites production has; the time a `save_draft` takes; prototype behaviour (I read only its size).

### Left behind

Nothing. I ran `wc`, `gzip` and read-only `grep`/`sed` on local files. I wrote only this section.

### Subtract pass

Removed from my first draft: a stuck-joiner alarm job (kept as OPS-30, "do not build now"); a Redis-persistence check for the rate counter; an `nginx` compression change; a per-upload progress bar; a separate "file cap" setting (it stays a constant); a new rate limit on user creation (the existing 30 an hour is enough). Kept: the exact-name match (a real data-loss risk), the all-or-nothing replace, and the four-way landing proof. **Count: 24 requirements, OPS-14 to OPS-37.**


---

## §4 Strategy (2026-12-06)

Written in answer to `00-impact-analysis.md` (the engineer's strategy, 344 lines, read in full) and the spec. Read: shared checkout `/Users/mac/hr-app`, branch `dev`, local HEAD `542188586a63`. Frappe source read read-only in container `alv097a-bench` (v16.35.0, the same tag `deploy/Dockerfile:50` pins as `FRAPPE_TAG`). **I ran no deploy command and changed nothing on the bench, dev or production.** Every command below is **for Surbhi to approve**; none was run. Risk tier: 1 (permissions, personal data, a patch, a deploy).

### Bad news first

1. **P1 - The engineer's "bump `modified` or migrate skips the DocType" is the wrong mechanism on our Frappe.** I read `frappe/modules/import_file.py` lines 96-150 (v16.35.0). For a **DocType**, the skip test is a stored content hash (`migration_hash` against `calculate_hash(path)`); the `modified` comparison applies only to **non-DocType** documents (`... and doc["doctype"] != "DocType"`). **Proven by reading, not run.** So an edited JSON is re-imported whether or not `modified` moves. Bumping it is harmless and the engineer should still do it, but **it is not the gate and I will not accept "modified bumped" as proof.** The proof is the live meta read back after migrate (OPS-39). The engineer's real risks stand: a **Property Setter** on `legal_hold` would override the JSON (not checked on any live site), and `migrate` can stop part-way.
2. **P1 - I was wrong in my own §3 (`OPS-32`).** I wrote that the patch must write "both `DocPerm` and `Custom DocPerm`". The engineer is right and I withdraw it. I read `frappe/model/meta.py:640-651`: `set_custom_permissions` replaces the shipped rows with `Custom DocPerm` rows as soon as **one** exists for the DocType. A blind insert would hide every shipped role's rights on a site that had none. **Correction to OPS-32 is OPS-38 below.** It also means the 085 rehearsal numbers I could see (grace 617 custom rows, dtc 1,394, measured 21 Nov on production copies, from `~/hrlocal-data/085-rehearsal/before-migrate.txt`) are counts for **all** DocTypes. They do **not** tell us whether *this* DocType has any custom row at either tenant. **Unknown.**
3. **P1 - The reverse step can destroy its own memory.** The engineer keeps a trace in one `DefaultValue` key. If the patch is run a second time ("safe to run twice") and writes "I changed nothing" over the key, the reverse then has nothing to undo and HR User keeps `write` after a rollback. The trace must be **merged, never overwritten.** One test (OPS-40).
4. **P2 - AC-29 is aimed at the wrong object.** The 18 hand-made DTC rows are **Property Setters on `Employee`** (all `permlevel` 1, `is_system_generated = 0`, written 25 Oct 14:43; my memory note, measured by an earlier session on production 30 Nov), **not** `DocPerm` rows. I read `COLUMN_FOR_TICK` in `joiner_to_employee.py:75-82`: the prefilled Employee columns are `cell_number`, `personal_email`, `current_address`, `person_to_be_contacted`, `relation`, `emergency_phone_number` and the second contact. **None of the 18 locked fields (salary, PAN, bank, ESI, PF) is among them.** *Inferred:* the 18 will not block the prefill. What **can** block it is DTC's own `Custom DocPerm` rows on `Employee` for the role DTC calls HR User (and which role that is, Q5/Q7). **Not checked.** See A0 below.
5. **P2 - Nothing in CI reads `joining.html`.** I grepped `scripts/*.py`, `scripts/*.js`, `scripts/*.sh` and `.github/workflows/*.yml` for `joining`: **0 hits.** The tag-balance check reads the employee portal pages; the DOM-test and undefined-identifier checks read portal pages. So today a JavaScript error inside the joiner page's inline script, or a page over 48 KB, passes every CI gate. The engineer's jsdom page test (AC-73) must be the gate (OPS-44).
6. **P2 - Rolling back wave A leaves four things behind** that an image rollback cannot undo: the permission rows, copied staff photos on Employee, replaced (deleted) joiner files, and "Joiner sign-in made" Access Log rows (kept for ever by her decision). Only the first is dangerous. See Rollback.

### Where I agree and disagree with the engineer

| # | Topic | Engineer says | Me | Reason |
|---|---|---|---|---|
| 1 | Two waves, engineer's line (US-10 enforcement to B, US-23 staff photo to A) | A about 36, B about 43 | **Agree.** | Section "The two waves" below. |
| 2 | Forward patch writes `Custom DocPerm` only where the DocType already has custom rows | yes | **Agree. My OPS-32 is withdrawn.** | `meta.py:640-651`. Detail added in OPS-38: on a custom-row site with **no** HR User row, the patch must **insert** one (the shipped row is ignored there), and it must insert the two level-1 rows too, or nobody can edit `legal_hold` on that site. |
| 3 | Reverse restores `DocPerm` and `Custom DocPerm`, puts `legal_hold` back to level 0, removes the level-1 rows | yes | **Disagree on size. Smaller reverse (OPS-40).** | Reverse only takes HR User back to read-only. **Leave `legal_hold` at level 1 and the two level-1 rows in place.** After a rollback that is the *safer* state (HR User cannot flip it; HR Manager and System Manager still can). Fewer edits means fewer ways for the reverse itself to go wrong at 2am. *Inferred* that old code needs nothing from level 0; the test must prove an HR Manager can still set `legal_hold` after the reverse. |
| 4 | "Bump `modified` or migrate skips" | yes | **Disagree on mechanism, agree on action.** | Hash, not stamp, for a DocType (bad news 1). |
| 5 | A0: run AC-29 on a copy before any code | yes | **Agree, with a smaller way to get the copy.** | See A0. |
| 6 | `end_the_sign_in` guard | add it | **Agree; I add a release consequence.** | Without it an HR User can close any account. It is the one change nobody asked for, so it goes in the wave A notes in one plain line. |
| 7 | Replace window (6.4): accept | accept | **Agree** (acceptable simplification) | One disk delete to one commit, recovered by the joiner's next retake. Needs her one-line yes. |
| 8 | "Browser shrink moves CPU off the server" (OPS-25, as the brief word it) | wave B | **Correct the claim.** | See "Browser shrink". |
| 9 | Fast 3G, 2.5 s | confirm | **Confirm, with a definition.** | See "Page speed". |

I did not find a place to disagree with: exact file identity (6.1), the second tuple for three endpoints, `options` unset on the four Data fields, no new DocType/endpoint/setting/job, the `help_line` string, the 12-file cap with the byte cap excluding the replaced file.

### The permission patch: install order and read-back (wave A)

**Install order** (one image, one deploy; the workflow does steps 3-5 itself, the rest are my gate):

1. **Before the push:** the patch exists, is listed **last** in `alvoraa_portal/alvoraa_portal/patches.txt` (I read it: it has **no** `[pre_model_sync]` / `[post_model_sync]` headers, so every line runs **before** the model sync, which matches the engineer's reading of `patch_handler.py`), and its reverse is written, named and tested on a copy (OPS-40). **No reverse, no push.**
2. **Rehearsal on a copy** (see A0 and `REHEARSAL.md`): forward twice, reverse, forward again; read both tables each time, with and without a custom row for this DocType.
3. **Deploy to dev** (Surbhi's word): `bench --site all migrate` runs every patch, then the model sync imports the new DocType JSON, then the workflow runs `bench --site all clear-cache` (read in `deploy.yml` around line 570). The cache clear is already part of the deploy, so **no separate `clear-cache` is needed for the permission change.**
4. Patch order inside one site: patch first (custom rows only), sync second (shipped rows and `legal_hold` permlevel from the JSON), cache clear third. A site with **no** custom rows for this DocType is fixed by the JSON alone.
5. **Read back on every site of the stack** (OPS-39), then the page and the HR role test.

**What is read back, per site, with the value written in the notes** (the dev container name and site list are read at the time; I have not read them this session):

| Read | Expected after wave A | Why this and not "migrate exited 0" |
|---|---|---|
| `Patch Log` has the patch's row; count of sites with the row = count of sites on the stack | equal numbers | A migrate that stops mid-way leaves later sites unpatched (1,780 queued deletes did this once) |
| `tabCustom DocPerm` rows for `parent = Alvoraa Joiner Submission`: **count first**, then role, permlevel, read, write, create, export, delete, report, share, import | If count was 0: still 0 (the JSON carries it). If > 0: HR User at level 0 is read+write+create and **export 0, report 0, delete 0**; HR Manager and System Manager have a level-1 row | Proves the case DTC is *probably* in without assuming it |
| `tabDocPerm` rows for the same DocType | same flags as above (from the JSON) | The sync, not the patch, writes this table |
| `tabDocField` `permlevel` for `legal_hold`; and any `tabProperty Setter` for that field | `1`; no Property Setter | A Property Setter silently beats the JSON |
| `tabDocType.modified` for both the Submission and the Access Log DocType | equals or later than the JSON's stamp | A cheap second witness, **not** the gate |
| The Access Log's `Select` options, read from the live meta | contains "Joiner sign-in made" | Proves the second DocType landed |
| **Behaviour:** an HR User (test account, never a real person) opens a Submission, saves an edit, flips `legal_hold` (value must **not** change), calls export (refused, and the refusal names `export_submission`) | as listed | Frappe *silently resets* a level-1 field for a user without that level (engineer, `document.py:1021-1033`), so the oracle is the stored value | 

Command shape for the table reads (**for Surbhi to approve, not run; column and table names are standard Frappe names I have not run on this bench; confirm them on the first dev run, and always capture both streams, lesson 8**):

```bash
# <dev backend container> and <site> are read from `docker ps` and the stack's site list at the time
docker exec <dev backend container> bash -lc \
  "cd /home/frappe/frappe-bench && bench --site <site> execute frappe.db.sql \
   --args '[\"select role, permlevel, \`read\`, \`write\`, \`create\`, export, \`delete\`, report from \`tabCustom DocPerm\` where parent=%s\", [\"Alvoraa Joiner Submission\"]]' 2>&1"
```

### The reverse step (named, tested, owned)

- **What:** a function in the patch module (the engineer's `reverse()`, **not** in `patches.txt`). Its name does not exist yet; I have not typed one. **Who runs it:** Surbhi gives the word; the engineer's session or Surbhi runs it, per site, from the list of sites. **When:** with the image rollback, not instead of it, and only if wave A is rolled back.
- **Smaller than the engineer's (OPS-40):** HR User back to read-only in whichever table the trace says was changed; a row the patch *created* is removed; a row that existed before is only trimmed back to the flags the trace recorded. **`legal_hold` and the level-1 rows stay.**
- **Proof it works, before the forward patch ships:** on a copy, patch, reverse, read both tables; the state equals the starting state for HR User; a pre-existing hand-made HR User row survives; an HR Manager can still set `legal_hold`; the reverse run twice changes nothing.
- **Order on a rollback** (production pulls only in a deploy, lesson 20): (1) redeploy the previous tag with migrations **off**; (2) run the reverse on each site; (3) read the tables back. Between (1) and (2) HR User still holds `write` through Desk (the dangerous half, Desk only, because the old `_require_hr` still refuses HR User at the API). Keep that gap short; do (2) straight after the deploy is green **and** proven landed.

### Asset staleness: how a release is proved to be serving the new page

What changes where (read from the engineer's file list): `www/joining.html` and the Python files ship **inside the image**; `public/js/ess/portal.js` (settings words) and `public/js/alvoraa_joiner_submission.js` (Desk buttons) are **assets**. The sites volume hides the image's assets; since 24 Sep a deploy runs `scripts/refresh_bench_files.sh` (dev, memory note; production got it with a later release, **not re-checked this session**) and `materialise_assets.sh` (named in `deploy.yml`). **A green deploy proves neither.** Proof, per stack, with the stack, tag and SHA named (OPS-31 stands; this is how it is applied here):

| # | Read | Expect | Where |
|---|---|---|---|
| 1 | The stack's pin file (dev `.image.dev.env`, production `.image.env`) | the new tag | on the server, read-only |
| 2 | Image tag of **every** app container of that stack, counted | all the same, count written | `docker ps` plus `docker inspect` |
| 3 | `www/joining.html` **inside the backend container** | contains the wave's new string (wave A: the new photo sentence; wave B: "Not saved yet." and no "bring" string) | `docker exec ... grep -c` |
| 4 | `assets.json` in the sites **volume** against `assets.json` in the **image** | same bundle names; the volume file's mtime is after the deploy | `docker run --rm --entrypoint bash <image> -c 'cat .../sites/assets/assets.json'` against the volume copy |
| 5 | The **served** `alvoraa_joiner_submission.js` and `portal.js`, fetched from outside over HTTPS | contain the new strings; wave A: the role check around the "Their rights" buttons; wave B: "Must send"; **not** "Must answer for" | `curl` on the public URL, **dev only** until main is approved |
| 6 | **The joiner page as the joiner gets it** (dev only): a test invite, sign in, fetch `/joining` and compare with the container's file | same string | needs a throwaway invite on dev; never create one on production |

`?v=` is one number: the mtime of `assets.json` (memory note). If step 4 shows the volume stale, the release has **not** landed, whatever the run says. A hand `touch` of `assets.json` plus `clear-cache` is a deploy-class action and needs her word.

### CI: what must be green before any push

The full suite cannot run on this Mac (7.75 GB Docker VM, 137 = out of memory). CI runs it as seven shards (`part: 1-6, payroll`, `ci.yml:443`). **Run locally**, one module at a time, only the modules the slice touches and their neighbours; and the static checks, which are cheap and need no bench. Of the Lint job's steps (not counted one by one), these bite this slice:

| Check (`ci.yml`) | Why it matters here |
|---|---|
| `scripts/check_app_integrity.py` (lint job, and again **with a bench** at ci.yml:671-674) | No Frappe/ERPNext doctype redefined; the second run needs `BENCH_APPS_PATH` |
| `check_api_paths.py --max 0` | The page and Desk JS call `submit_invite`, `save_draft`, `upload_invite_file`, `make_sign_in`; a renamed argument must still resolve |
| `check_undefined_js.js`, `check_portal_handlers.js` | Read `portal.js` (settings words); **not** `joining.html` |
| `check_design_system.py` | Colours and fonts; **whether it scans `www/joining.html`: not checked** |
| `check_brand_spelling.py` | New page words must say "Alvora" |
| `check_scope_traps.py`, Semgrep (Frappe rules), `check_no_demo_passwords.py` | New code in `joiner_*.py` |
| `check_version_pins.py` | A pin file did not drift (this slice changes no pin; the check should stay green by doing nothing) |
| `ruff check` / `ruff format --check` on the alvoraa apps | the ordinary lint gate |
| `node scripts/run_dom_tests.js` (jsdom, ci.yml:257-260) | Where the page test (AC-73) lives, per the engineer |
| Python tests, shards 1-6 | New test files fall into shards by name; `ci_test_part.py` decides (not read) |

**The one new gate this slice needs (OPS-44):** a test that loads the real `www/joining.html` in jsdom, **fails on any script error**, and asserts the file is at most 48 KB raw. Without it, the 48 KB line and a broken inline script have no gate at all (bad news 5). Show it failing first by adding 2 KB of junk and by adding a syntax error, then restore. **No new CI step and no new tool**, it is one test in a runner that already exists.

**The two CI traps, both still live:**
- **MariaDB SSL.** The workflow writes `printf '[client]\nskip-ssl\n' > ~/.my.cnf` (ci.yml:573-582). A DB step that fails after about 3 minutes with an SSL error is the runner, not code.
- **Runner pin.** `ci.yml` and `build-image.yml` are pinned to `ubuntu-24.04` (ALV-441). **`mobile.yml:37` still says `ubuntu-latest`** (read). It does not build the server image, so it does not block this release, but it is the same trap waiting. FYI, not this slice.
- **A step-less failure in about 2 seconds** on a private repository is Actions billing, not code (memory note). Do not "fix" the code.
- **Wait for the last CI to finish before the next push to dev**: `ci.yml:16-18` has `cancel-in-progress: true`, so a second push cancels the first run and the shards never report. **A green run on a later commit is the only thing that counts**, and CI's "Decide" step runs the heavy tests unless the whole diff is docs-only.

**New DocType needs two registrations (`en.csv` brand row and the `subscription.py` class).** The engineer's plan adds **no** DocType (one Select option on an existing Access Log, a Submission JSON edit, a patch). **Confirmed as a plan, not as a diff.** At review, `git diff --name-only <base>..<head> | grep 'doctype/'` must list only the two existing DocType folders. A third folder means both registrations are owed.

### The two waves: do I agree?

**Yes. Recommend the engineer's line (A about 36 points, B about 43), shipped as two releases in that order.** From a release and rollback point of view:

| | Wave A | Wave B |
|---|---|---|
| What it carries | The one-way things: the permission patch, `legal_hold` permlevel, role split, Access Log row, delete-on-replace, staff-photo copy | The big page, the hard stop (server and page together), format checks, both kill criteria (AC-41 four screens, AC-139 48 KB / 2.5 s) |
| Rollback | **Image rollback plus the named reverse** (small, OPS-40) | **Image rollback only.** No data rule changes with it that an old page cannot read |
| Joiner sees | Nothing different except the photo sentence (AC-149) | Everything |
| If it fails | HR has a wider role; joiners are untouched | The old page still works because A did not touch it |

Reasons I add to the engineer's: (1) **A is where rollback is hard, B is where the user-visible risk is.** Keeping them apart means a failed page test never holds the permission change, and a bad permission change never rides with a page nobody has seen on a phone. (2) **A can be proved without a joiner**, using test accounts on dev; B cannot be proved without a real phone (AC-41) and a throttled load. (3) The engineer's reason that **server format checks without the new page make things worse** (the last card has no way back) is correct and I had not caught it; it is the deciding reason to move US-10 enforcement into B.
- **One thing to watch in A:** the old page still reads `what_is_still_needed` and `_sent_types`, which A changes (exact identity). The old page's behaviour on **an already-held file named in the old way** must not change; the engineer's test for AC-96 (old substring code first) covers it. A promise (`bringing`) still works in A on purpose, and B removes it.
- **Do not ship the hard stop's server half in A** (the engineer agrees). A half-removed promise is a joiner who is stuck and told to ring HR.

### Two releases, two deploys: what it costs here

| Cost | Per deploy | Source |
|---|---|---|
| The deploy waits through `bench version`, which crashes on our image, so the loop runs its full 60 turns | about 7 minutes on every deploy and rollback (6 min 54 s dev, 7 min 09 s production, read from run logs 22 Sep; **not re-measured**) | lesson 22 |
| Sites are in maintenance mode during `bench --site all migrate` | **every tenant on the stack is offline for the migrate**, not only DTC | `deploy.yml` lines 419-461 (maint on/off), **inferred** for length |
| nginx is restarted after the swap | about 2 seconds on a proxy that serves dev **and** production | `deploy.yml` comment near line 580 |
| A CI cycle per release, and no second push to dev until the first CI is done | tens of minutes (the cold bench build alone can be 30-50) | `ci.yml` comments |
| Main pushes only midnight or early morning IST, on her word | two night windows instead of one | memory note, 18 Nov |

**Net:** the second deploy costs one more night window and about 7 minutes of waiting. Against that, one release that carries the permission patch, the deleting replace and a 48 KB page together cannot be rolled back in one step without also removing a page that may be fine. **I judge the extra deploy worth it. Estimate, not measured.** The way to keep it cheap: batch each wave into one push to dev (the 10 Sep lesson: six pushes in an hour cancelled each other), and let wave A sit on dev through Surbhi's test before wave B starts, because they touch different files (A: `joiner_invite.py`, JSON, patch; B: `joining.html` and the page tests) and need no common rebase.

### Rate limits (OPS-14, OPS-23)

**Nothing needs doing at the Redis or Compose level.** I read `field_app_limits._limited`: the counter is `frappe.cache` key `rl:<cmd>:<hash>:<window>` with a TTL equal to the window, per endpoint, per joiner (or per user). The numbers are constants in the decorator (`save_draft` 40 to 120, `upload_invite_file` 20 to 40). A restart of Redis forgets the counters (harmless, it only resets an hour). `docker-compose.app.yml` redis runs `--appendonly yes` (line 71 comment); no setting changes. The only work is the table test pinning `__alvoraa_limit__` (`test_joiner_078.py:1187-1206` per the engineer), which must be updated in the same commit or CI goes red on purpose. *Inferred:* the deploy's `clear-cache` also resets counters; harmless.

### Browser photo shrink (OPS-25)

**It saves the server nothing worth measuring, and the engineer's phrase "moves CPU off the server" should not be repeated.** The server still decodes and re-encodes every image (that is the security step, `joiner_public.py:615-617`, to 512 px, no EXIF) and must keep doing it, because the browser is not trusted. So server CPU is unchanged. At DTC's scale (442 staff, tens of joiners a month, a handful of photos each) the server cost of a re-encode is not a concern in any case; not timed. **The shrink's whole value is the joiner's upload time and mobile data, and it avoids the 5 MB per-file refusal for a 48 MP phone photo** (my §3 estimate, 8-15 MB, not measured). Keep it small (about 20 lines, OPS-25) and keep the "send as is if the browser cannot shrink" fallback. If the page misses its 48 KB line, this is a cut candidate **before** the rights footer, because the server cap already protects the system.

### Monitoring (restated as release steps with an owner)

Position unchanged from §3: **no new alarm stack, a dev rehearsal, a watched first DTC joiner, a named daily check for 14 days.** And **nothing may depend on `security.log`, which is 0 bytes everywhere including production (ALV-391)**: no step below reads it.

| Step | When | Owner | What |
|---|---|---|---|
| M1 Dev rehearsal | before the dev sign-off, each wave | **the engineer's session**, shown to Surbhi | One joiner on dev from invite to Send; read back the three `alvoraa` log lines, one Error Log row search, one `joiner_counts(7)` and write the values (OPS-28) |
| M2 Watched first DTC joiner | first real invite after wave B reaches main | **Surbhi names a person** (open decision, Q12) and that person watches it; the engineer is on call | HR User makes the sign-in, the joiner sends, HR links; confirm the Access Log row, the staff photo, the Employee saves |
| M3 Daily check, 14 days from first live use | once a day | **Surbhi names the owner. Until she does, nobody owns it and this section is not met.** | (1) `joiner_counts(7)`; (2) Error Log rows since yesterday naming the four joiner endpoints; (3) the "submissions never exceed sign-ins" line (OPS-29) |
| M4 Ticket for the gap | with wave A's notes | engineer | One ticket: no alarm on any joiner or punch failure path (ALV-391, ALV-583, 098) (OPS-30) |

Wave A adds one thing to M3: read the Access Log for "Joiner sign-in made" (count must equal sign-ins made) and, once, the stored `legal_hold` value of any row HR User saved (must be unchanged).

### A0: AC-29 before any code

**Agree, with a cheaper way to get the data.** The question is whether a real HR User can save the prefilled Employee against DTC's permission rows. I found (bad news 4) that what can block it is `Custom DocPerm` on `Employee`, not the 18 Property Setters. Two layers:

| Layer | What | Where the data comes from | Cost | Who |
|---|---|---|---|---|
| **A0a, start now** | Build the 18 Property Setters from the list in the memory note (names, level 1, hand-made) on the engineer's **own** test site; give an HR User the shipped Employee rights; save an Employee with the nine prefilled columns | **No copy at all.** The list is already written down from the earlier measurement | about half an hour (estimate) | engineer |
| **A0b, decides it** | The same save against DTC's **real** `Custom DocPerm` rows on `Employee` and the role DTC's HR actually holds | **Never a database copy of production.** Surbhi (or her session) runs **one read-only query on the production site for the permission rows for `Employee` and this DocType only** (a few dozen rows, estimate; no person's data) and sends the output; I write the exact query for her to approve. I run nothing on production. The rows are loaded into the engineer's own test site | 10 minutes of her time, plus the engineer's half hour (estimate) | Surbhi |

**Fallback if she prefers no production read at all:** A0a only, and AC-29 is recorded as **"proved on a rebuilt copy of the 18 hand-made rows, not on DTC's own permission table"**, with the first watched DTC joiner (M2) as the real test and "an HR Manager makes the employee record" as the written fallback. **My recommendation: A0b, one query, permission rows only.** Reason: it is the kill criterion; a wrong answer is found by DTC's HR in front of a joiner. Existing local dumps (`~/hrlocal-data/backups/`: `allabouthr-dev`, `sargam-dev`, `ppj.localhost`, `test_site`, dated 15 and 21 Nov) are dev tenants; **I have not checked whether any carries DTC-like Employee rows** and I assume none does.

### Page speed (Fast 3G, 2.5 s)

**Confirm Fast 3G as the pass line, and write it down, because `nfr-budget.md` line 56 says only "3G phone profile, p95 <= 2.5 s" and does not say Fast or Slow.** Picking Fast 3G is a reading of the NFR, not a quote of it; **Surbhi should accept that reading explicitly** (a literal "3G" could mean Slow 3G, and my §2 estimate for Slow 3G was 2.3-2.8 s, so it is not a safe assumption that Slow passes).

Definition, so the result repeats:
1. **Where:** the built page on the **dev** server over HTTPS, through the real nginx, never localhost. A real joiner sign-in (a test invite).
2. **Profile (Chrome DevTools preset, as I remember its values; check on the day):** Fast 3G, about 1.6 Mbit/s down, 750 kbit/s up, 150 ms latency; CPU slowdown 4x (a cheap Android); cache disabled, cold load, `Cache-Control: no-store` anyway (`joining.py:98`).
3. **What stops the clock:** **the first form question visible and the `open_invite` answer drawn**, not the HTML arriving. The page draws itself after one POST (my §2), so "DOMContentLoaded" would flatter it.
4. **Runs and result:** 5 cold runs; record the **median and the worst**; the line passes if the **median is at most 2.5 s and the worst at most 3.0 s** (the NFR says p95; with 5 runs the worst is the honest proxy). Write the profile name, run times and the page's raw bytes in the release notes. Record Slow 3G once as a stress figure, **not a gate**.
5. **The 48 KB size line** is the CI test in OPS-44; **the time line** is this run on dev. Neither is measured yet. **Not measured:** all of it.

### New rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| **OPS-38** | **Correction to OPS-32.** The forward patch writes `Custom DocPerm` **only where a row for this DocType already exists**. On such a site with no HR User row it **inserts** one (read, write, create; export, report, delete, import, share all 0) and inserts the two level-1 rows for HR Manager and System Manager. On other sites it does nothing and the JSON is the whole change. It never touches another role's row. | `meta.py:640-651` (read, v16.35.0) | A blind insert hides every shipped role's right on a site with no custom row; or `legal_hold` becomes uneditable on a site with | **Recommend** · **P1** | |
| **OPS-39** | The release proof for the permission and DocType change is the **per-site read-back table above**, with values written down, not "migrate exited 0" and not "`modified` bumped". Counts of sites and of Patch Log rows are equal. | `migration_hash` decides the DocType import in v16.35.0 (bad news 1); a Property Setter or a part-way migrate defeats it silently | Wave A is called landed on a site where it did not land | **Recommend** · **P1** | |
| **OPS-40** | **Reverse step, smaller than the engineer's.** HR User back to read-only; leave `legal_hold` at level 1 and the level-1 rows. The trace is **merged**: a second forward run never overwrites it. Tests: forward, forward again, reverse, reverse again; a pre-existing hand-made HR User row survives; an HR Manager can still set `legal_hold` after; the trace after run 2 equals the trace after run 1. Written, named and passing on a copy **before the forward patch is pushed**. Run on each site by hand, only on Surbhi's word, **with** the image rollback. | Rollback does not undo `DocPerm` rows; the dangerous half is Desk write for HR User on old code | HR User keeps `write` and `create` after a rollback with nobody remembering to remove it | **Recommend** · **P1** | |
| **OPS-41** | Wave A is one push to dev, one CI, one dev deploy; wave B is a later, separate push. **Two releases, engineer's line.** No second push to dev while the first CI is running. | Different rollbacks; a push cancels the running CI | Cancelled shards and a release nobody can call green | **Recommend** · P2 | |
| **OPS-42** | Property Setter check: before the first dev deploy, on the copy, list Property Setters for `Alvoraa Joiner Submission` and `Alvoraa Joiner Access Log`... (the second DocType's exact name to be read from its JSON by the engineer; I have not typed it). Expect none for `legal_hold`. | A Property Setter overrides the JSON silently | The `legal_hold` move does nothing on that site and every test reading the JSON still passes | **Recommend** · P2 | |
| **OPS-43** | A0a now (rebuilt 18 Property Setters, own test site), A0b (one read-only permission-row query by Surbhi on DTC, no person data) before any code. If Surbhi declines A0b, record AC-29 as proved on a rebuilt copy only and make M2 the real test. | The kill criterion; the data that decides it is the `Custom DocPerm` table on `Employee`, not the 18 Property Setters | DTC's HR cannot make the employee record in front of a joiner | **Recommend** · **P1** | |
| **OPS-44** | One jsdom test loads the **real** `www/joining.html`, fails on any script error, and asserts raw size at most 48 KB. Shown failing first (2 KB of junk; a syntax error). | 0 CI scripts or workflow steps name `joining` (grep, bad news 5) | A broken joiner page passes CI | **Recommend** · P2 | |
| **OPS-45** | **Say "Fast 3G, median at most 2.5 s, worst at most 3.0 s, first question drawn after `open_invite`, 5 cold runs on dev, CPU 4x"** in the release notes and have Surbhi accept it as the reading of `nfr-budget.md` line 56. | The NFR does not name Fast or Slow | A page that passes on Fast and is unusable on a real Slow line, or a gate that cannot be repeated | **Recommend** · P2 | |
| **OPS-46** | Release notes say that a rollback of wave A leaves four residues (rows, staff photos, deleted joiner files, Access Log rows) and that only the permission rows need action. | Honest scope; the dangerous one is named | Someone assumes an image rollback undid HR User's write | **Recommend** · P3 | |
| **OPS-47** | `mobile.yml:37` is still `ubuntu-latest`. | Same trap as ALV-441, not this slice | A mobile build fails one day with exit 100 | **FYI** · P4 | |

### Release commands (for Surbhi to approve; I ran none)

Names in angle brackets are read at the time; I have not read this session which dev container or site is current.

```bash
# Wave A, dev (hand deploy needs all four inputs, from the memory note on deploy traps):
gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<sha> -f image_package=alvoraa-app -f run_migrations=true
# Prove it landed: the four-way proof and the read-back table above, written into the notes.
# Rollback (dev or main): redeploy the previous tag, migrations OFF, then the reverse on each site.
gh workflow run Deploy --ref <branch> -f environment=<env> -f image_tag=<previous tag> -f image_package=alvoraa-app -f run_migrations=false
# then, per site, on Surbhi's word:  bench --site <site> execute <patch module>.reverse 2>&1
```

Production's previous main tag is **likely `e33c8790`-based (5 Dec release); from memory, not verified** that it exists in `alvoraa-app`. List the package's tags before the push (OPS-34 stands). Time a **dev** rollback once, with the reverse, and write the number (about 7 minutes of it is the `bench version` loop). The release changes no nginx file: `git diff <previous main>..<release> -- deploy/nginx.conf` must be empty (OPS-37); I read that the engineer's diff list names no `deploy/`, `Dockerfile` or compose file: **the 19 commits on `origin/dev` (HEAD `542188586a63` to `b15b81d2`): 18 changed files by `git diff --name-only`, none a joiner file, none `patches.txt`, none under `deploy/`; the one file both touch is `portal.js`** (verified). No image, Dockerfile, compose or pin change is needed: **zero**.

### What I did not check

Whether this DocType has any `Custom DocPerm` row on any live site; any Property Setter on `legal_hold` on any site; DTC's roles and Employee permission rows; the real dev container and site names; whether `design_system` scans `joining.html`; `ci_test_part.py` shard rules; the 3G numbers (not run); the Chrome profile values (from memory); whether production has had `refresh_bench_files.sh` since 24 Sep; the previous main tag's presence in `alvoraa-app`; whether `clear-cache` wipes rate-limit keys (inferred only); the 19 incoming commits beyond the file list.

### Left behind

Nothing. I read files, ran read-only `grep`/`sed` on this checkout and on Frappe source in `alv097a-bench` (another session's container), and appended this section. No file in the app changed.

### Subtract pass

Removed from my first draft: a separate Redis check (nothing to do); a new CI step for the 48 KB line (it is one test in an existing runner); a nginx or Compose change (none needed); a monitoring job (M4 is a ticket); the idea of a full DTC database copy (one query of permission rows replaces it); and a request for a `modified`-stamp gate (it is not the gate). **Withdrawn from §3: OPS-32's "write both tables".** Rows added: OPS-38 to OPS-47 (10).


---

## 5. Release readiness (2026-12-06), wave A only

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/098-joiner-one-page-hr-user`, branch `slice/098-joiner-one-page-hr-user`, HEAD `12e5f2cb`, base `b15b81d2`; `00-impact-analysis.md` section 14 first, then the spec and `03-implementation-notes.md`; the two patch files, `patches.txt`, `deploy.yml`, `build-image.yml`, `deploy/Dockerfile` lines 160-168, `scripts/refresh_bench_files.sh`, `DEPLOYMENT_RUNBOOK.md` 5.7, `docs/runbooks/permission-freeze-check.md`. **I ran no deploy command, touched no dev or production container, and pushed nothing.** I ran `git`, `grep`, `sed` and `python3 -m py_compile` here, and nothing else. Risk tier: 1. Every command below is **for Surbhi to approve and run. None was run by me.**

### Bad news first

No P0. **Wave A is not ready for `main`.** Four P1 items stand between it and production (OPS-50, 51, 52, 53). It is ready to go to `dev` once OPS-48 is done.

1. **P1 - Production wave A cannot be called ready: three read-backs are still empty.** (a) AC-29, whether a plain HR User can save the prefilled Employee at DTC (OPS-53). (b) Whether the live containers carry `ALVORAA PATCH 078` (OPS-52). (c) Nobody has run the per-site read-back, because nothing has been deployed (OPS-50).
2. **P2 - A push to `dev` IS the dev deploy, and CI does not hold it back.** `build-image.yml` fires on the push by itself. `deploy.yml` then runs on the Build Image result, not on CI, with `migrate=true` (read at `deploy.yml:157`). So dev will be migrated while the full suite is still running. This is acceptable for dev. It is not acceptable for `main` (OPS-48, 49).
3. **P2 - A push to `main` releases everything on `dev`, not only 098.** My local ref `origin/dev` is `3a2fb816`, and 12 commits sit between `b15b81d2` and it (097b-1 appraisal work, a 096 test document, ALV-579). Two of them edit `portal.js`, the file wave A also edits. **That ref may itself be stale; I did not fetch.** Main's last release is `e33c8790` (local ref). Read `git log e33c8790..origin/dev` after fetching before anyone says "wave A release" (OPS-49).
4. **P2 - The 14-day daily check has no owner.** Open since my Q12. **Recorded as NOT MET.** I have not assigned it to myself or to Claude (OPS-54).
5. **P2 - The written reverse is adequate for a wave A rollback, with three limits.** Details in OPS-51. The one that bites: after a reverse, a later migrate of the same JSON will **not** bring HR User's write back, so a roll-forward needs a forced reload.

### Rollout, in order

| Step | Must be true before it | Proof I would accept | Rollback |
|---|---|---|---|
| **R0 Local** (done) | Nine modules green, one at a time on `test_site` (as given: roles 15, files 16, photo 7, pins 7, ALV-590 4, words_305 2, 078 55, 082 33, 079 92). Full suite **not** run, on purpose (Docker VM 7.75 GB). | The summary lines, read from whole logs | Nothing is pushed. Delete the branch. |
| **R1 Before the dev push** | Fetch, then `git rebase origin/dev`. **Say out loud which commits and files came in** (CLAUDE.md section 1). Re-run `git diff --name-only <old base>..HEAD` and confirm **no** file under `deploy/`, `.github/`, `Dockerfile` or any nginx file (today, on `b15b81d2..HEAD`: **0 such files, counted**). Re-run 078, 079 and 098_roles once after the rebase, because `portal.js` changed on both sides. Run every static check in `ci.yml` locally (`check_app_integrity.py` first). Surbhi's one-line yes on the replace window (my section 4, row 7) is **not written anywhere I read**; ask. | The three summary lines; an empty deploy-file list | `git rebase --abort` |
| **R2 Push to `dev`** (Surbhi's word) | R1 done. **One** push (a second push cancels the running CI). | Four-way proof of the landing: pin file `.image.dev.env` shows `dev-<short sha>`; every dev app container reports that tag; `bench` read-back (OPS-50) on **every** dev site; assets (OPS-55) | Redeploy the previous dev tag, migrations **off**, then `reverse()` per site (OPS-51) |
| **R3 Dev rehearsal and sign-off** | R2 proven. Run M1 (below). Time one dev rollback **with** the reverse and write the number (last measured: 6 min 54 s dev, 7 min 09 s production, 22 Sep; **not re-measured**). Run the reverse once on dev and read the tables back, then force-reload and read them again, so the whole loop is proven on a real tenant database. | Values written in the notes | as R2 |
| **R4 AC-29 and file.py reads on production** (Surbhi runs, read-only) | Both queries below have been run and the output seen | Output pasted into the notes | none (read-only) |
| **R5 Push to `main`** (Surbhi's explicit word; night window per her rule) | R3 and R4 done. Full CI green **on the exact SHA**, every shard PASSED, not merely ended. `git diff e33c8790..<release> -- deploy/nginx.conf` empty. The previous tag `prod-e33c879` (inferred from the pattern at `deploy.yml:151`; **I did not check it exists**) listed in the `alvoraa-app` package. The scope list in OPS-49 read. A named owner for M3 (OPS-54), or her written acceptance that it is not met. | Four-way proof again, on `compose-*` containers | Redeploy the previous tag, migrations **off**, then `reverse()` on every production site |

Wave B is not commissioned. If it is built and rolled back, **the image alone is enough** (it adds no permission row, as the engineer's wave split has it). I did not re-read wave B's design for this section.

### Migration dry run: the read-only proof

**Why not the stamp.** For a DocType, `bench migrate` skips on a stored content hash (`migration_hash`, `frappe/modules/import_file.py`, read earlier this session). The JSON's `modified` is now `2026-12-06 21:00:00`; bumping it is harmless and it is not the gate. **So a landing is proved by reading the live meta back.** Reading `modified` back is a witness, nothing more.

One script, read-only (no insert, update, delete or commit; I checked by `grep`; it compiles; **I did not run it**). It reads the tables and the field levels, not the stamp. Save it as `readback.py`; the text is below, so nobody has to copy a file from this machine.

```python
import os, json, frappe
frappe.init(site=os.environ["SITE"], sites_path="sites")
frappe.connect()
D = "Alvoraa Joiner Submission"
A = "Alvoraa Photo Access Log"
cols = "role, permlevel, `read`, `write`, `create`, `export`, `delete`, `report`"
q = lambda s, *a: frappe.db.sql(s, a, as_dict=True)
out = {
 "site": frappe.local.site,
 "patch_log": q("select patch from `tabPatch Log` where patch like %s or patch like %s",
                "%joiner_sign_in_field_level_alv590%", "%joiner_hr_user_and_legal_hold_098%"),
 "trace_keys": q("select defkey, defvalue from `tabDefaultValue` where defkey like %s", "alvoraa_joiner_%"),
 "custom_docperm": q("select " + cols + " from `tabCustom DocPerm` where parent=%s order by permlevel, role", D),
 "docperm": q("select " + cols + " from `tabDocPerm` where parent=%s order by permlevel, role", D),
 "field_levels": q("select fieldname, permlevel from `tabDocField` where parent=%s and fieldname in ('user','legal_hold','status','employee','erased_on')", D),
 "property_setters_on_submission": q("select field_name, property, value from `tabProperty Setter` where doc_type=%s", D),
 "access_log_source_options": q("select options from `tabDocField` where parent=%s and fieldname='source'", A),
 "doctype_modified_witness_only": q("select name, modified from `tabDocType` where name in (%s, %s)", D, A),
}
print(json.dumps(out, indent=1, default=str))
frappe.destroy()
```

**FOR THE USER TO APPROVE, per site and per stack** (`devstack-backend-1` for dev, `compose-backend-1` for production, as `DEPLOYMENT_RUNBOOK.md` 5.7 names them; `<site>` is read from `ls /home/frappe/frappe-bench/sites/*/site_config.json` at the time; I have not read the real site list):

```bash
# AWAITING APPROVAL. Read-only. Run it BEFORE the deploy and save the output (the "before" picture the reverse is judged against), and AFTER.
docker exec -i devstack-backend-1 bash -lc 'cd /home/frappe/frappe-bench && SITE=<site> env/bin/python -I -' < readback.py 2>&1
```

**What the "after" output must show, and what would be wrong:**

| Key | Expected after wave A | If different |
|---|---|---|
| `patch_log` | Two rows (both patch names) on **every** site. Count of sites with two rows equals count of sites on the stack. | A migrate that stopped part-way (1,780 queued deletes once did this). Re-run migrate; do not call it landed. |
| `field_levels` | `user` 2, `legal_hold` 1, `status` 0, `employee` 0, `erased_on` 0 | The JSON did not import (or a Property Setter beats it). Not landed. |
| `docperm` | Level 0: HR User read, write, create; export, delete, report 0. Level 1: HR Manager and System Manager read, write. Level 2: System Manager read, write; HR Manager and HR User read. | Not landed. |
| `custom_docperm` | **Empty on a site that had none before.** If it had rows before: HR User level 0 with write and create, export 0; level-1 rows for HR Manager and System Manager; level-2 rows for the three roles. | A non-empty list on a site that had none = someone saved in the Role Permissions Manager, which freezes the DocType. Read it, do not "fix" it. |
| `trace_keys` | `alvoraa_joiner_098_rows` and `alvoraa_joiner_alv590_rows` present **only where the patch wrote rows**; the 590 key is `[]` or a list of three names | |
| `property_setters_on_submission` | none for `legal_hold` or `user` | A Property Setter silently beats the JSON (OPS-42). |
| `access_log_source_options` | contains `Joiner sign-in made` | The second DocType did not land. |

Then the permission freeze check, **read-only, an existing function, I did not run it**: `bench --site <site> execute alvoraa_portal.permission_health.check_permission_freeze 2>&1` (`docs/runbooks/permission-freeze-check.md`). It tells which sites hold custom rows for any DocType.

**Behaviour read-back on dev only** (a test HR User, never a real person): save an edit to a submission; try to flip `legal_hold` (the stored value must **not** change, because Frappe resets a field above your level without an error); call export (refused and the refusal names `export_submission`); a plain Employee user is refused on `make_sign_in`. **Nothing here may rely on `security.log`: it is 0 bytes everywhere (ALV-391).** The oracle is the stored value and the Error Log / Access Log rows.

**The rehearsal on a copy** (`REHEARSAL.md`) is already largely covered by the engineer's own site proof (forward twice, reverse, both table states, the patch's `execute()` and `reverse()` under snapshot in `test_joiner_098_pins`). **What it has not done is run on a database with DTC-shaped data.** The dev rehearsal in R3 is the nearest I can ask for without copying production, and I do not recommend copying production.

### The reverse step: is it adequate?

**Verdict: adequate for rolling wave A back. Not adequate as a way to roll forward again. Three limits.** I read both `reverse()` functions and the old and new JSON (`git show b15b81d2:...json`).

What `joiner_hr_user_and_legal_hold_098.reverse()` does (read, plus the tests the engineer lists):
- Deletes only the HR User level-0 `Custom DocPerm` row **this patch made**; restores the three flags (`write`, `create`, `export`) on a row **this patch changed**; leaves any row that already had write and create untouched.
- Sets the shipped `DocPerm` HR User level-0 row to `write 0, create 0`. **That matches the old JSON exactly** (old: HR User `read` only; verified by reading `b15b81d2`).
- Leaves `legal_hold` at level 1 and the two level-1 rows. After a rollback that is the safer state. Proved by test (`test_reverse_makes_hr_user_read_only_in_both_tables_and_leaves_the_hold_rows`).
- Safe to run twice (the second run finds nothing in the trace and sets the same two flags to 0 again).

The three limits:
1. **A site that became "custom" after wave A is not covered.** If anyone opens the Role Permissions Manager after the deploy, Frappe copies every shipped row (HR User with write and create) into `Custom DocPerm`. The patch's trace does not know those rows, so the reverse leaves them and **HR User keeps write on that site.** That is why the read-back after the reverse is not optional.
2. **Roll-forward after a reverse is silently skipped.** The reverse edits `DocPerm` rows but not the DocType's stored `migration_hash`. Re-deploying the same JSON then skips the import, and HR User stays read-only. To bring wave A back: `frappe.reload_doc("alvoraa_portal", "doctype", "alvoraa_joiner_submission", force=True)` per site, then the read-back. (The engineer saw the same effect on the field level: note in `03-implementation-notes.md`.)
3. **Do not run ALV-590's `reverse()` as part of a wave A rollback.** It puts `user` back to level 0, which on the old image (no `end_the_sign_in` guard) re-opens the account-closing hole for HR Manager. Leaving `user` at level 2 is harmless to the old code (the old code writes `user` only as the system). **Inferred, not proved on an old image.** Run it only if the field level itself is the fault, and then with the same force-reload caveat.

**How to run it (FOR THE USER TO APPROVE; run only with her word, and only together with the image rollback, never instead of it):**

```bash
# AWAITING APPROVAL. Step 1 of a rollback: redeploy the previous tag with migrations OFF (see Deploy commands).
# Step 2, per site, AFTER step 1 is green and proven landed. Capture both streams: bench execute swallows the real error (lesson 8).
docker exec devstack-backend-1 bash -lc 'cd /home/frappe/frappe-bench && bench --site <site> execute alvoraa_portal.patches.v1_0.joiner_hr_user_and_legal_hold_098.reverse 2>&1'
# Step 3: run readback.py on the same site. Expect: HR User level 0 = read only in docperm; custom_docperm has no HR User write; legal_hold still level 1; user still level 2.
# To bring wave A back later (only on her word): forced reload, then readback.py again.
docker exec devstack-backend-1 bash -lc 'cd /home/frappe/frappe-bench && bench --site <site> execute frappe.reload_doc --args "[\"alvoraa_portal\",\"doctype\",\"alvoraa_joiner_submission\"]" --kwargs "{\"force\": True}" 2>&1'
```

(Use `compose-backend-1` for production. The module path is the same dotted form as the `patches.txt` lines; **I did not run `execute` against it**, so on the first dev run read the output rather than trusting a blank. The forced-reload line passes the `force` keyword; if `bench execute` mis-parses it on the first dev run, the engineer's `frappe.reload_doc(..., force=True)` from `bench console` is the proven form.)

Between the image rollback and the reverse, HR User holds write on a Desk form for the length of the gap. Keep it short: do the reverse straight after the deploy is proven.

### Deploy commands (every one awaits the user's explicit approval; Surbhi approves and runs; I ran none)

Per CLAUDE.md section 2, the approval is needed for each of these.

| # | Command | Stack and pin file | Needs approval because |
|---|---|---|---|
| D1 | `git fetch origin dev && git rebase origin/dev` in the worktree | local | rebase brings in others' work (say what came in) |
| D2 | `git push origin slice/098-joiner-one-page-hr-user:dev` (or `ff-only` into `dev` then push, per `parallel-work.md`) | dev; Build Image makes `dev-<sha7>`, Deploy runs from `main`'s copy of `deploy.yml` (lesson 14), `migrate=true`, **pin file `.image.dev.env`** | any `git push` |
| D3 | Inside D2's run, the workflow itself runs `bench --site all migrate` then `bench --site all clear-cache` (`deploy.yml:570-571`) and `refresh_bench_files.sh`. **I list them because the push triggers them; nobody types them.** No separate `clear-cache` and no `docker cp` and no `bench build` is needed. | dev | `migrate`, `clear-cache` |
| D4 | `git push origin dev:main` **only on her explicit word** (night window) | production, **pin file `.image.env`**, tag `prod-<sha7>`, same workflow, same `migrate=true` | any push to main |
| D5 | Hand re-run if the automatic one fails: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<sha7> -f image_package=alvoraa-app -f run_migrations=true` (all four inputs, `deploy.yml:20-50`) | dev | starts a deploy |
| D6 | Rollback: `gh workflow run Deploy --ref <branch> -f environment=<dev or production> -f image_tag=<previous tag> -f image_package=alvoraa-app -f run_migrations=false`, then the reverse per site (above) | as environment | starts a deploy; the reverse writes rows |
| D7 | The read-only reads in this section (`readback.py`, `check_permission_freeze`, the `grep` for the marker, the AC-29 script) | dev and production | production reads are hers alone; **I never run them** |

**Not needed for wave A, and I would refuse them if asked:** `docker cp`, a hand `bench build` (the runbook says never on the server), `nginx -s reload`. **The release changes no nginx file** (0 files under `deploy/`, `.github/`, `Dockerfile` or nginx in `b15b81d2..HEAD`, counted by `git diff --name-only`), so the shared nginx is not touched, but a normal deploy still recreates it; read lessons 4 and 13 on the first dev run. Re-count after the rebase.

If the automatic run fails, **a failed deploy can still have rewritten and restarted nginx** (lesson, memory note). Check the proxy before assuming dev and production are untouched.

### Release-day read-back owed: `ALVORAA PATCH 078` in the live containers

**Known (proven by reading the repo):** `deploy/Dockerfile:164-166` applies `scripts/patch_frappe_binary_file_content.py` and then runs it with `--check`, so **any image built from this Dockerfile has the patch**, and the build fails if Frappe's `file.py` changed under it. **Not checked:** the containers running today on dev and production. They were built before this release and may or may not carry the patch (slice 078's notes say a tenant on an older image is covered only by a separate workaround).

**FOR THE USER TO APPROVE; read-only** (`compose-*` is production; run it yourself, I will not):

```bash
# AWAITING APPROVAL. Read-only. Expect a count of 3 (the marker sits on three lines on the engineer's stack); any non-zero count means present.
for c in devstack-backend-1 compose-backend-1; do
  echo "== $c"; docker inspect --format '{{.Config.Image}}' "$c"
  docker exec "$c" grep -c 'ALVORAA PATCH 078' /home/frappe/frappe-bench/apps/frappe/frappe/core/doctype/file/file.py
done
# Then the same grep in each worker container of the same stack (docker ps lists them); they run the same image and must agree.
```

**What changes if the answer is no:**
- **Before the deploy:** nothing new for the old code. It tells us the live tenant was only ever covered by the 078 workaround.
- **After the deploy (this is the real gate):** the new image is built from the same Dockerfile, so the answer **must** be yes on every app container of the stack. A no after deploy means the build step did not apply it, and that is **P1: do not open the HR User link flow, roll the image back.**
- **What the missing patch would do (engineer's reading, inferred, not run on an unpatched Frappe):** ERPNext's `Employee.update_user()` inserts a `File` with only a `file_url`; upstream `get_content()` then returns a corrupted string and `strip_exif_data` raises `TypeError: a bytes-like object is required, not 'str'`. If `_keep_the_login_in_step` is not holding that off, **the Desk save of the linked Employee fails** rather than merely leaving a stray `File` row and a login picture that does not match. With the patch, the failure shows as one extra `File` on the User and a mismatched picture, a quiet inconsistency.

### AC-29: the production read Surbhi owes (she runs it; I run nothing)

**What it settles:** whether a plain HR User can save the prefilled Employee at DTC. The rows that decide it are `Custom DocPerm` on `Employee` (and whether DTC's HR holds `HR User` alone). The 18 hand-made rows are `Employee` Property Setters on pay and bank fields at level 1, **not** DocPerm rows on this DocType (section 14). The script reads **permission rows, field names, and counts of role holders and of user permissions. It reads no employee, no name, no email, no pay figure.** It writes nothing (checked by `grep`; it compiles; **not run**). Use the DTC site on `compose-backend-1`.

```python
import os, json, frappe
frappe.init(site=os.environ["SITE"], sites_path="sites")
frappe.connect()
cols = "parent, role, permlevel, `read`, `write`, `create`, `submit`, `export`"
q = lambda s, *a: frappe.db.sql(s, a, as_dict=True)
out = {
 "site": frappe.local.site,
 "employee_custom_docperm": q("select " + cols + " from `tabCustom DocPerm` where parent=%s order by permlevel, role", "Employee"),
 "employee_docperm": q("select " + cols + " from `tabDocPerm` where parent=%s order by permlevel, role", "Employee"),
 "submission_custom_docperm": q("select " + cols + " from `tabCustom DocPerm` where parent=%s order by permlevel, role", "Alvoraa Joiner Submission"),
 "employee_field_property_setters": q("select field_name, property, value, is_system_generated from `tabProperty Setter` where doc_type=%s and property in ('permlevel','read_only','hidden')", "Employee"),
 "role_holder_counts_only": q("select role, count(*) as holders from `tabHas Role` where parenttype='User' and role in ('HR User','HR Manager','System Manager') group by role"),
 "user_permission_counts_only": q("select allow, count(*) as n from `tabUser Permission` where allow in ('Employee','Company','Branch') group by allow"),
}
print(json.dumps(out, indent=1, default=str))
frappe.destroy()
```

```bash
# AWAITING APPROVAL. Read-only, production. Surbhi runs it over Tailscale (100.127.29.62), never the public IP. Save the output; do not paste anything else with it.
docker exec -i compose-backend-1 bash -lc 'cd /home/frappe/frappe-bench && SITE=<dtc site> env/bin/python -I -' < ac29.py 2>&1
```

(Column names are standard Frappe names I have not run. If it errors, she can try it first on a local bench site; a database error from a wrong name changes nothing.)

**What happens if she declines.** AC-29 is then recorded as **"proved on a rebuilt copy of the 18 hand-made rows, not on DTC's own permission table"**, as I wrote in section 4 (A0). Nobody will have seen whether DTC's own `Employee` rows let a plain HR User save the prefilled record. **The first watched DTC joiner (M2) becomes the real test**, and the written fallback is "an HR Manager makes the employee record". The risk is that DTC's HR meets the refusal in front of a joiner. It is not a data risk: a refusal saves nothing. I mark OPS-53 accepted-risk only if she says so in writing.

### Assets

**Wave A changes two JS files and no CSS.** `public/js/ess/portal.js` (two label strings: "Second contact: ...") and `public/js/alvoraa_joiner_submission.js` (Desk form: export and purge buttons, a photograph line). `www/joining.html` also changed (template text), and a template is rendered from the image, not from the volume. **Inferred:** the Desk form script is delivered with the DocType meta, so it follows `clear-cache`, not `sites/assets`; `portal.js` is a real asset.

Two standing traps apply to `portal.js`:
1. **A deploy never refreshed the `sites` volume until 23 Sep 2026.** Since then `refresh_bench_files.sh` does it inside the deploy (bundles first, the manifest `assets.json` last, `deploy.yml:496-503`; and `materialise_assets.sh` turns links into real files). **So an automatic or `gh workflow run Deploy` deploy needs nothing by hand.** A hand `docker cp` would need both.
2. **The `?v=` on asset URLs is one shared timestamp from `assets.json`.** After a hand copy it must be bumped there or browsers keep the old file. A normal deploy replaces `assets.json` and so moves it.

**Proof, read-only, FOR THE USER TO APPROVE** (do not say "assets landed" without it):

```bash
# AWAITING APPROVAL. Read-only. The two hashes must be equal, and assets.json must carry today's date.
docker exec devstack-backend-1 sha256sum \
  /home/frappe/frappe-bench/sites/assets/alvoraa_portal/js/ess/portal.js \
  /home/frappe/frappe-bench/apps/alvoraa_portal/alvoraa_portal/public/js/ess/portal.js
docker exec devstack-backend-1 stat -c '%y %n' /home/frappe/frappe-bench/sites/assets/assets.json
curl -s https://<dev site>/assets/alvoraa_portal/js/ess/portal.js | grep -c 'Second contact'    # expect 2 or more
```

The label change is cosmetic. If it is stale the cost is the old wording, so **P4**. The `Portal assets must be served` step in the deploy already fails a missing file.

### Where the full suite runs

**Not on the Mac.** The Docker VM is 7.75 GB; a full run OOM-kills other sessions (exit 137). It runs **in GitHub Actions `ci.yml`, sharded, on the dev push**. Read each shard's final line and say PASSED, not "finished" (a 3-minute DB-step failure is the runner, not code). Because Build Image and Deploy do not wait for CI, **the dev deploy will land while CI runs**; that is fine for dev. **Nothing goes to `main` until CI is green on that same SHA.** Confirm which spec says what CI covers: `ci.yml` has no filter on app pushes (`build-image.yml:22`). **I did not read the shard rules** (`ci_test_part.py`).

### Post-deploy checks (each one a value written down, not "looks fine")

1. Four-way proof of the landing: **pin file** (`.image.dev.env` or `.image.env`) shows the new tag; **every** app container of the stack reports the same tag (`docker inspect`); `docker top` on a worker and the `rq:workers` registration show it alive (lesson 15), never `docker ps` alone; the file itself (`readback.py` and the asset hash).
2. `readback.py` on **every** site; counts of sites equal counts of Patch Log rows.
3. Marker grep on every app container (above).
4. HR User behaviour test on dev (above).
5. Joiner page on dev through the real nginx: cold load, first question drawn (my Fast 3G definition in section 4; **not measured**; wave A changes two labels and a sentence, so I expect no change, **estimate**).
6. Disk: `df -h` on the host before the pull (lesson 16). Not read this session.

### Monitoring

Standing facts: **`security.log` is 0 bytes everywhere, production included (ALV-391). Nothing below reads it.** No alarm exists on any joiner failure path (my M4 and OPS-30 ticket; not built).

| Item | What | Owner | Status |
|---|---|---|---|
| M1 Dev rehearsal | One joiner invite to Send on dev; the three `alvoraa` log lines; one Error Log search; `bench --site <site> execute alvoraa_portal.joiner_housekeeping.joiner_counts --args "[7]" 2>&1`; Access Log row `Joiner sign-in made` count equals sign-ins made | engineer's session, shown to Surbhi | **Open** until R3 |
| M2 Watched first DTC joiner | First real invite after the page work reaches main | **a person Surbhi names** | **Not met (no name)** |
| M3 Daily check, 14 days from first live use after wave A | `joiner_counts(7)`; Error Log rows naming the four joiner endpoints; Access Log count; once, the stored `legal_hold` of any row HR User saved (must be unchanged) | **Surbhi has not named an owner** | **NOT MET.** Not assigned to me or Claude. |
| M4 Ticket for the gap | one ticket: no alarm on any joiner or punch failure path | engineer, with wave A's notes | Not seen filed |

### New rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| **OPS-48** | Before D2: fetch, rebase onto `origin/dev`, **name the incoming commits and files**, re-count deploy-file changes (expect 0), re-run 078, 079 and 098_roles once, run the `ci.yml` static checks locally. **One** push. Remember the push *is* the dev deploy and CI does not hold it. | `build-image.yml` triggers on push; `deploy.yml:157` sets `migrate=true`; 12 commits (two touching `portal.js`) are already on my local `origin/dev` | A silent merge of someone's change, or a cancelled CI | **Recommend** · P2 | |
| **OPS-49** | Before D4, list `git log e33c8790..origin/dev` (after fetching) and tell Surbhi it is **the whole of dev**, not wave A. | `main` push builds and deploys everything on it | Production gets work she did not think she was releasing | **Recommend** · P2 | |
| **OPS-50** | Run `readback.py` on every site of a stack **before** and **after**; written values; site count equals Patch Log row count; judge by the table above, not by `modified` and not by the exit code of migrate. | `migration_hash` is the gate; a part-way migrate leaves sites behind | Wave A called landed where it did not | **Recommend** · **P1** | |
| **OPS-51** | Keep `reverse()` as written. Add to the release notes: (1) read the tables after it, because a site made custom after the deploy is not covered; (2) roll-forward needs `reload_doc(force=True)`; (3) **do not** run ALV-590's `reverse()` in a wave A rollback. Prove the whole loop once on dev (R3). | Section above | HR User keeps write on a rolled-back site, or wave A silently does not come back | **Recommend** · **P1** | |
| **OPS-52** | Surbhi runs the marker read on live dev and production; and every app container must show the marker **after** the deploy. | Dockerfile proves new images only | A TypeError on the Employee save at the first real link | **Recommend** · **P1** (after-deploy half is the gate) | |
| **OPS-53** | Surbhi runs the AC-29 read on production, or writes that she declines and accepts the watched-first-joiner as the test. | The kill criterion; only DTC's own rows answer it | DTC's HR is refused in front of a joiner | **Recommend** · **P1** until answered | |
| **OPS-54** | **M3 is NOT MET until Surbhi names an owner** and confirms no alarm is built (OPS-30). Do not hand it to me or Claude. | Q12 open since section 4 | A fault in the first fortnight is seen by nobody | **Recommend** · P2 | |
| **OPS-55** | Assets: after the deploy, compare the `portal.js` hash in the volume with the image's and read `assets.json`'s date. No hand `docker cp`, no hand `bench build`. If a hand copy is ever used, bump `assets.json`. | Two standing traps | Old wording on the portal | **Consider** · P4 | |
| **OPS-56** | The full suite runs in `ci.yml` on the dev push, not on the Mac; main waits for it green on the same SHA. | VM 7.75 GB; OOM kills other sessions | A red shard missed, or another session's run killed | **Recommend** · P2 | |
| **OPS-57** | After each deploy run `check_permission_freeze` on every site, read-only. | It names custom-row sites, the only sites where the patch acts | A site we did not know was frozen keeps the old rights | **Consider** · P3 | |

### Readiness verdict

**Wave A is NOT ready for production. It is ready for the dev push once OPS-48 is done.** No P0. **Blockers to `main`, in order:**
1. **OPS-53 (P1):** AC-29 unanswered, or not accepted in writing.
2. **OPS-52 (P1):** live `ALVORAA PATCH 078` read not done; after-deploy read required.
3. **OPS-50 and OPS-51 (P1):** no read-back yet (nothing is deployed), and the reverse has not been run end to end on a dev tenant.
4. **OPS-54 (P2):** the 14-day owner is **not met**.
5. **OPS-49 (P2):** scope of the `main` push not yet listed.

### What I did not check

The real dev and production site lists and container names (only the names the runbook gives); whether `prod-e33c879` exists in `alvoraa-app`; the live `file.py` on any container; any Custom DocPerm or Property Setter on any live site; DTC's `Employee` rows; whether `origin/dev` was current (I did not fetch; the 12 commits are by my local ref); the 12 incoming commits beyond their subject lines and the fact that two touch `portal.js`; `ci_test_part.py` shard rules; disk headroom on the server; the current rollback time; the column names in the two scripts on a live schema; `bench execute` on the reverse's dotted path; the Desk buttons and the old joining page in a browser (engineer's own gap).

### Left behind

Nothing. I wrote two scripts to `/private/tmp/claude-501/s/855406635193/scratchpad/readback.py` and `.../ac29.py` to check they compile; the full text is in this section, so the files are disposable. No change in the worktree, the bench, dev or production.

### Subtract pass

Removed from my first draft: a separate cache-clear command (the workflow does it); a `docker cp` and `bench build` path (not needed); a new alert (OPS-30 stays a ticket); a copy of production data for the rehearsal; a re-run of ALV-590's reverse in the rollback (it makes it worse). Rows added: OPS-48 to OPS-57 (10).

## §4 Strategy - wave B (2026-12-07)

Read: `origin/dev` at 0d420080 (fetched today): 098 files `07-devops-inputs.md`, `00-impact-analysis.md` §8 and §14, `02-functional-spec.md` §9.1, `03-implementation-notes.md`; `alvoraa_portal/alvoraa_portal/joiner_public.py` and `www/joining.py` and `www/joining.html` on `origin/dev` (read-only, `git show`). The engineer's `00b` was not read. I ran no deploy command and touched no stack. Labels: **proven** = I read the file or ran the command today; **inferred** = follows from something I read; **not checked**.

### Bad news first

1. **An open old page breaks at the moment of Send.** A joiner who loaded the old page before the deploy still holds the old JavaScript in the tab. Its third button sends `bringing=[...]`. After wave B the server counts a promise as nothing, so Send is refused with named labels, and the old tab has no upload path for the "promised" document (it believes it is done). **Inferred** from `joiner_public.py` lines 464-495 and 523-545 (the promise counts today) and spec §9.1 rows 3 and 5. The refusal is clean; it is not a crash.
2. **The `bringing` argument is dropped, not refused, only if Frappe filters unknown arguments.** The spec marks this UNVERIFIED. I found `frappe.call` filtering by `get_newargs` in a Frappe checkout on this Mac (`/Users/mac/Recruitment-ai-app/.../frappe/__init__.py` line 1129), **which is not our pinned Frappe**. **Not proven for our image.** Old tabs are the only senders, so it matters. A test must POST a `bringing` over real HTTP to the built image and read the status.
3. **The 48 KB gate is not a near thing.** Today's page is **35,381 bytes** (**proven**, `git show ... | wc -c`). My §3 estimate for the built page was 42-46 KB (**estimate**, still unbuilt). Headroom is 2-6 KB. Treat 48 KB as a real risk.

### 1. Release order (one release, one push to dev)

- **One release, one dev push, one CI.** Page, `submit_invite` signature, `what_is_still_needed`, `open_invite` `documents_done`, the format checks, the five settings strings (`portal.js` x4 and `settings.py:400`) and the Desk label tweaks all go together. **Proven reason:** spec §9.1 and impact analysis §8.1; a half-removed promise leaves a joiner with no way forward.
- Nothing else in wave B changes data rules, so no ordering inside the release matters beyond "same image tag".
- No second push to dev while the first CI runs (OPS-41, memory note).
- Main only on her word, night window IST. Run the dev proof (section 4) before she is asked.

### 2. Migration risk

- **Expected: none.** The column `bring_on_day_one` stays, no DocType JSON changes are planned for B, no new patch. **Inferred** from spec §9.1 row 4 and OPS "no new DocType". Not built, so **not checked** against the real diff.
- **Check at review:** `git diff --name-only <base>..<head> | grep -E 'doctype/|patches'` must be empty or explained. Any DocType JSON change brings back the `migration_hash` trap (read the live meta, not `modified`) and the two-registrations rule.
- Maintenance mode during migrate still takes every tenant on the stack offline for the migrate; that is the same cost as any deploy (**inferred** from `deploy.yml`, not re-measured).
- No nginx change: `git diff <previous main>..<release> -- deploy/nginx.conf` must be empty (OPS-37). Do not turn on compression for this page without security (BREACH rule in `www/joining.py`, **proven** by header comment).

### 3. The 48 KB gate and the 2.5 s line

| Check | How | Where | Status |
|---|---|---|---|
| Size | `wc -c` of the built `www/joining.html` at most **49,152** bytes (48 KB, spec OPS-26). CI test OPS-44 loads the real file in jsdom, fails on any script error, asserts size | CI, and once by hand on the built image file | Not built, **not measured** |
| Measure the right file | Read it **inside the backend container** on dev (`docker exec ... wc -c`), not the worktree copy | dev | Not checked |
| Time | Chrome DevTools Fast 3G, CPU 4x, cache disabled, 5 cold runs, dev over HTTPS through real nginx, test invite. Clock stops when the **first question is drawn after `open_invite`**, not at HTML arrival. Pass: median at most 2.5 s, worst at most 3.0 s. Slow 3G once, recorded, not a gate | dev, a real browser | Not measured. **Surbhi must accept Fast 3G** as her reading of `nfr-budget.md` line 56 (OPS-45) |
| If over | Order from OPS-26: shorten strings; then talk to security about compression. Never touch shared `nginx.conf` quietly | | |

Strings are the lever: the 20 validation sentences and the settings words are where 3-5 KB hide. Tell the engineer to keep them as one object, with no per-field duplicates.

### 4. Caching and asset traps for a www page

- **The page itself is not an asset.** `www/joining.html` lives in the image and is served by Frappe with `Cache-Control: no-store` (**proven**, `www/joining.py` line 98). It cannot be stale in the browser and needs no `assets.json` touch. A green deploy of an old tag still serves the old page, so prove the tag.
- **The assets are the trap.** Wave B changes `public/js/ess/portal.js` (four settings strings) and likely `public/js/alvoraa_joiner_submission.js` (Desk labels). The sites volume hides the image's assets, and `?v=` is one number (the mtime of `assets.json`). If the volume copy is stale, HR sees "Must answer for" while the page says "Must send". This is a **false-promise** risk, the very thing wave B removes.
- **Proof on each stack (OPS-31, restated for B), values written down:**
  1. The stack's pin file (dev `.image.dev.env`; production `.image.env`) names the new tag.
  2. Every app container reports that tag; the count is written.
  3. `www/joining.html` in the container contains "Not saved yet." (OPS-31 string) and **no** `data-bring`; `joiner_public.py` has no `bringing` parameter.
  4. `assets.json` in the sites **volume** equals the one in the **image**, and its mtime is after the deploy.
  5. The served `portal.js`, fetched over HTTPS, has no "Must answer for", "first day", "Both are answers" (AC-121).
  6. Dev only: a test invite, sign in, fetch `/joining`, compare to the container's file.
- If step 4 differs, the release has **not** landed. Fixing it is a deploy-class action on her word.
- **Browser cache of the JS:** an HR user with a Desk tab open keeps the old `alvoraa_joiner_submission.js` until reload. Harmless (labels only). **Inferred.**

### 5. Joiners part-way through the old page

- **Drafts survive.** `save_draft` is kept; the column set is unchanged by B. A returning joiner opens `/joining`, gets the new page, and `open_invite` returns their saved values. **Inferred**, not tested; the engineer's tests should open an old-shape draft in the new page.
- **Open tab at deploy time:** see bad news 1. Sent from an old tab: a joiner whose only "answer" for a mandatory document was a promise is refused. Reloading gets the new page and all saved text.
- **Cheapest mitigation (no new code):** deploy at the night window, when no joiner is likely to be sending. DTC had zero invites on production (memory, **not checked today**).
- **Optional, only if the tests show the refusal is unclear:** make the refusal text say "reload this page" once. That is one sentence in a string already being rewritten. I do not recommend a version flag, a banner or a forced reload (over-building).
- **Check before deploy, per tenant with the form on:** count open invites (status not Submitted or Cancelled) at that moment. A read-only count, **for Surbhi to approve and run; I ran none.** Not checked.

### 6. Old "bring it" promise rows

- **Submitted rows:** unchanged. Export still carries `bringing_on_the_first_day`, erase still clears it (spec §9.1 row 8). The thank-you shows the legacy line only when `promised` is non-empty. **Proven from spec**, not from a build.
- **Open rows that hold a promise** (Invited, or a draft with `bring_on_day_one` non-empty): from the release they are **no longer complete**. The joiner must send a file. **Inferred** from spec row 5. This is her decided rule, but someone should tell HR.
- **Recommend:** before the release, one read-only count per tenant with the feature on, of open rows with `bring_on_day_one` non-empty. If the count is zero (expected at DTC), nothing to do. If not zero, HR hears the names before deploy. **Not checked.**
- No data patch. The column and its values stay (history). A repair that blanks them would be one-way and is not needed.

### 7. CI gates (what must be green before the push)

1. OPS-44 jsdom test on the **real** `joining.html`: no script error, at most 49,152 bytes; shown failing first (junk padding; a syntax error). **Proven gap today:** no CI step names `joining` (OPS-44 grep, not re-run).
2. A test that no file in `www/`, `portal.js`, `settings.py` contains "I will bring it on my first day", "Must answer for", "Both are answers" (AC-87, AC-121).
3. A real-HTTP test: `submit_invite` with a crafted `bringing` and no document is refused, with no row stored (spec AC-86, bad news 2).
4. A test that a draft with every wrong value still saves (AC-64) and that `options` is unset on the four fields.
5. Full suite in CI, not on the 7.75 GB Docker VM (memory note, 137 means memory).
6. All static checks in `ci.yml` run locally before the push; `scripts/check_app_integrity.py` with a bench; `scripts/check_nginx_parses.sh` only if nginx changed (it should not).
7. CI green means the last run PASSED, not merely ended.

### 8. Rollback

- **Plain:** an image rollback, **migrations off**, and nothing else (impact analysis §8.1, OPS-H). No permission rows, no data rules change in B. **Inferred.**
- Previous tag is wave A's: main `5ddf832c`, 7 Dec 2026. **Not verified in `alvoraa-app`**; OPS-34 asks that the tag be listed from the package before the release, and that a dev rollback is timed (lesson 22: about 7 minutes in the `bench version` loop; not re-measured).
- **After rollback:** the old page returns and "bring it" works again, because the old server also accepts it (wave A kept it on purpose). Drafts saved under B read fine in the old page (same columns). Rows submitted under B are complete and are read as complete. **Inferred.**
- **Not undone:** a joiner's draft values; any mandatory document they uploaded. No cleanup needed.
- A rollback leaves the assets volume as it was. Prove the tag with the same six reads as section 4, now expecting the **old** strings back, including in the served `portal.js`.
- Rollback needs the user's word. I write it; she runs it.

### 9. Where I expect to disagree with the engineer

| Likely engineer position | My view | Why |
|---|---|---|
| Frappe drops the unknown `bringing`, so no test needed | Test it over HTTP on the built image | The spec says UNVERIFIED; old tabs are the only senders |
| Measure size on the worktree file | Measure the file inside the dev container, plus CI | The built file is the one that counts |
| The jsdom gate can pass on a 48 KB page that is slow | Keep the size line in CI and the time line on dev | CI cannot see a 3G phone |
| Add a "please reload" banner or version check for open tabs | Do not. A night deploy plus one sentence in the refusal is enough | Smallest thing that meets the requirement |
| Compress the page if it is near the limit | Shorten strings first, then ask security | BREACH rule in `joining.py` |
| Settings strings can follow later | Same release | A wrong word at HR is the same false promise |
| Treat open promise rows as nobody's problem | Count them first, tell HR | Rule change lands on real joiners |

### What I did not check

The wave-B diff (it does not exist yet); the engineer's `00b`; `deploy.yml` in this session; whether `5ddf832c` is in `alvoraa-app`; DTC's open invite count; whether our pinned Frappe drops unknown arguments; any page timing.

### Left behind

Nothing on any stack. One new file, this one, in the scratchpad.

### Subtract pass

Removed from this section: a Slow 3G gate, a reload banner, a version flag, a data patch for old promises, and a separate wave-B migration dry run. Nothing is left of those. New OPS rows: none; this section restates OPS-26, 31, 34, 37, 41, 44 and 45.

## §5 Release readiness - wave B (2026-12-08)

Read: worktree `.claude/worktrees/098b-joiner-page`, branch `slice/098b-joiner-page`, HEAD `c6b5231b`; `origin/dev` fetched today = `1ac56954`, which is also the merge base (0 commits behind, **proven**). `git diff origin/dev...HEAD` (16 files), 02 end, 04 verdict, `deploy.yml` not re-read (wave A §5 stands). I ran no deploy command, touched no stack, pushed nothing. Labels: **proven** = read or ran today; **inferred**; **not checked**.

### Verdict: READY TO PUSH TO DEV. NOT READY FOR MAIN (four things must come first, below)

### Bad news first

1. **The 48 KB gate has 45 bytes of room if it means 48,000.** The built page is **47,955 bytes** (`wc -c`, worktree, **proven**). The test gate is `48 * 1024` = **49,152** (`joiner_page_098b_test.js` line 43, **proven**), headroom 1,197. Spec AC-139 says only "48 KB". **Surbhi to say which.** On 48,000 it passes by 45 bytes; one more sentence breaks it. This is the file in the worktree; the file that counts is the one inside the dev container (read it there).
2. **The old-tab `bringing` argument is tested only in a bench** (`test_joiner_098b.py` lines 145-175, over a real-HTTP helper `_http`, **proven by reading**; **not run by me**). That is our pinned Frappe, in CI. Good enough for dev; read the status on dev once (check 8).
3. **No doctype JSON, no patch, no nginx, no Dockerfile, no workflow change** (`git diff origin/dev...HEAD --name-only | grep`: only `tests/joiner_098b_format_fixture.json`, a test file, **proven**). So **no migrate risk and no migration_hash trap.** The deploy still runs `migrate` (maintenance mode, same cost as any deploy, **inferred**).
4. **QA verdict is PASS WITH GAPS** (04, line 132). D5, D6, D7 are now decided by Surbhi (02 end). **D4** (a 403 mid-form gets wrong advice, P3) is listed closed in the 04 header; I did not re-run it. **Not checked.**

### Migration dry run

None needed. Nothing to dry-run: no schema change, no patch (counted above). The column `bring_on_day_one` stays. A dry run on a copy would test nothing wave B changes.

### Rollout

1. **Local:** done by engineer and QA. Before the push: `git fetch origin dev && git rebase origin/dev` (0 behind today); all `ci.yml` static checks locally; `scripts/check_app_integrity.py` with a bench.
2. **Dev:** one push, one CI; no second push while it runs (memory note). Then the checks below.
3. **Main:** only on her word, **night window IST**, after the dev checks, the AC-41 re-check, and the per-tenant count (below) are written down.

### Deploy commands (all FOR SURBHI TO APPROVE; I ran none)

| # | Command | Stack, pin file |
|---|---|---|
| D1 | `git fetch origin dev && git rebase origin/dev` in the worktree | local |
| D2 | `git push origin slice/098b-joiner-page:dev` (or ff-only into `dev`, per `parallel-work.md`) | dev, `.image.dev.env`, tag `dev-<sha7>`; Deploy runs `main`'s copy of `deploy.yml` (lesson 14) |
| D3 | The workflow itself runs `bench --site all migrate`, `clear-cache`, `refresh_bench_files.sh`. Nobody types them. No `docker cp`, no `bench build`, no `nginx -s reload`. | dev |
| D4 | If the automatic run fails: `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<sha7> -f image_package=alvoraa-app -f run_migrations=true` | dev |
| D5 | `git push origin dev:main`, **only on her explicit word** | production, `.image.env`, `prod-<sha7>` |

If a deploy fails, nginx may still have been rewritten and restarted (lesson). Check the proxy before saying dev and production are untouched. The diff touches no `deploy/` file (**proven**, count above), so the nginx file is unchanged.

### Checks after the dev deploy (each one a value written down; read-only; Surbhi approves)

1. **Landed, three ways.** (a) `.image.dev.env` names `dev-<sha7>`; (b) every app container reports that tag (write the count); (c) in the backend container, `grep -c 'data-bring' .../www/joining.html` = 0, `grep -c bringing .../joiner_public.py` = 0, `grep -c 'Must answer for' .../settings.py` = 0.
2. **Assets.** `sha256sum` of `sites/assets/alvoraa_portal/js/ess/portal.js` in the volume and the image copy under `apps/alvoraa_portal/.../public/js/ess/portal.js` must be equal; `stat` of `sites/assets/assets.json` must be dated today; `curl -s https://<dev site>/assets/alvoraa_portal/js/ess/portal.js | grep -c 'Must answer for\|Both are answers'` must be 0. (Same commands as wave A §5, container `devstack-backend-1`.) A stale volume means HR still sees "Must answer for" while the page says "Must send": a false promise, so **P2**, not landed.
3. **Page size served.** `docker exec devstack-backend-1 wc -c .../www/joining.html` (expect 47,955), and the HTTPS body length with `curl -s -o /dev/null -w '%{size_download}'` on an authenticated request (expect no more than the file; no compression, BREACH rule in `www/joining.py`). Compare to **her chosen number**: 48,000 or 49,152.
4. **Fast 3G first content.** Chrome DevTools, Fast 3G, CPU 4x, cache off, 5 cold runs, dev over HTTPS, a made-up joiner. Clock stops when the first question is drawn after `open_invite`. Pass: median at most 2.5 s, worst at most 3.0 s (`nfr-budget.md`; Fast 3G is my reading, **Surbhi to accept it**, OPS-45). Not measured; the headless jsdom test cannot see a phone.
5. **AC-41 re-check (QA's H1).** Setup on dev: tick DTC's fields and documents (10 fields, 3 Needed, 2 Optional documents, the photo; Q6 gave approximate counts). Made-up joiner on a real phone, scroll to the foot. Accepted: about five screens; fail: over six. Her measure so far was 5.0 fresh, 5.6 with every line showing, on a stub, **not dev** (02 end). Changing a dev tenant's settings is a dev-stage action; do it only after she says push to dev.
6. **AC-44 bar.** With a Needed document outstanding the Send bar is at most 244 px (her relaxed limit).
7. **H2 shrink.** 8 MB JPEG, a PDF, an unreadable file: "Sent." each time; HR's JPEG under 1.5 MB.
8. **Old tab.** Open the old page before the dev deploy (needs one open tab, so do this *before* D2), then Send after: expect a clean refusal naming the document and no 500; no row stored.
9. **Every worker alive** (not `docker ps` alone): `docker top` and `rq:workers` heartbeats, per lesson 15; free disk before the pull (lesson 16).

### The night release and joiners mid-form (inferred; not tested on a live tenant)

- **Saved text survives.** Columns are unchanged, so a returning joiner gets the new page with their draft (**inferred**; 04 item 4 covers an old "bring it" row, **proven by QA's report**, not by me).
- **An open old tab at the moment of the deploy** can fail on Send: the old script sends `bringing`, the new server refuses with named labels. Reloading fixes it. Night window is the cheapest cure. No banner, no version flag.
- Migrate puts the stack in maintenance mode for its duration: a joiner who saves in that window sees an error, and may lose the unsaved last edit. Brief, and the same as any deploy (**inferred**).
- **Open "bring it" rows stop counting.** These people must now send a file. HR should be told the names first.

### Read-only count Surbhi runs before main (production, over Tailscale 100.127.29.62, never the public IP; I ran none)

For each tenant with the joiner feature on, in `compose-backend-1`: count rows of `Alvoraa Joiner Submission` where `status` = "Invited" (open) and `bring_on_day_one` is not blank, and list the names. **Capture stdout and stderr** (lesson 8). Expect zero at DTC (memory: zero invites on production; **not checked today**). If it is not zero, HR hears the names before the deploy. The exact `bench execute` or `frappe.db.count` script is not written here because I have not read the live site list; I will write it on request after reading `ls sites/*/site_config.json` is approved. I have not verified that "Invited" is the only open status beyond `joiner_public.py` lines 148 and 567 (**proven**: values "Invited" and "Submitted" appear there).

### Before main, four things

1. Dev checks 1 to 9 written down and green.
2. Her number for the gate (48,000 or 49,152).
3. The count above, back, and HR told.
4. Last CI run on the exact pushed SHA passed (not merely ended).

### Rollback

- **Redeploy the previous tag with `run_migrations=false`** (D4's command with `image_tag=<previous>`, `-f run_migrations=false`). Nothing else: no data or permission rows change in wave B (**inferred**, from the no-migration count).
- **Previous production tag: wave A, main `5ddf832c`, so `prod-5ddf832`.** `5ddf832c` is on `origin/main` (**proven**, `git branch -r --contains`). **Whether that tag exists in the `alvoraa-app` package: not checked.** Ask her to list it before the night. The old page returns and "bring it" works again, because the old server still accepts it (**inferred**).
- Time it on dev first (lesson 22: about 7 minutes in the `bench version` loop; not re-measured). Prove the old strings are back by the same three reads, including the served `portal.js`.
- **Not undone:** drafts and uploaded documents. Harmless.

### Monitoring: the 14-day check (owners: Surbhi and one DTC HR person; no alarm is built, her decision)

Read-only, three times (day 1, day 7, day 14), same query each time, per DTC:
- Rows by status (Invited, Submitted), and how many Submitted since release.
- Invited rows older than 7 days (stuck joiners).
- Error Log rows with `joiner` in the title, and 429 or 5xx on `/joining` or `submit_invite` in the nginx access log (the log file path is not read; **not checked**).
- Any joiner HR reports as "cannot send": record who, when, which document.
- A person-written note beside each count, so a rise is read by someone.

### Left behind and not checked

Nothing created on any stack. Not checked: `deploy.yml` this session; the live `alvoraa-app` tags; any production read; DTC's real settings; the CI result on HEAD; QA's D4 closure by my own run; page timing.

### Subtract pass

Removed from my own list: a Slow 3G gate, a reload banner, a version flag, a data patch for old promises, a dry run on a copy (nothing to migrate). New OPS rows: none; this section restates OPS-26, 31, 34, 41, 44 and 45.
