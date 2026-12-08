# 07 - DevOps inputs - slice 100, employee documents and visibility

## §1 Brief first look - 7 December 2026

**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, off `origin/dev` at `0d420080`. Frappe code read from the **local bench `hrlocal-bench`** (image `dev-3830ed3`), which runs **Frappe v16.33.1**. The Dockerfile pins production to **v16.35.0** (`deploy/Dockerfile:50`). I did not diff the two `file.py` versions. Nothing was run against dev or production. Nothing was changed.

Labels: **proven** = I read the line or ran the command. **inferred** = follows from something I read. **not checked** = I could not or did not.

### Read this first

**1. The copy is free, but only while one condition holds, and the 45-day job is where it turns into data loss.**
The copy shares bytes with the joiner's file through `content_hash`. If the new Employee `File` row ever has no `content_hash`, the 45-day delete removes the bytes and the Employee copy points at a file that no longer exists. Details in OPS-1.

**2. Backups are an existing gap, not a new one, and I could not check production's retention.** Details in OPS-4.

**3. D3/D4 remove the only control that is hard to bypass.** That is not a DevOps call, but it is why the audit row (OPS-5) must exist before the tick can be saved.

### Storage - the question that matters most

| # | Claim | Label | Evidence |
|---|---|---|---|
| S1 | A `File` insert that carries `content` sets `content_hash = get_content_hash(content)`, then looks for another File row with the **same hash and same `is_private`**. If one exists and its file is on disk, the new row reuses that row's `file_url`. **No new bytes are written.** | proven | `frappe/core/doctype/file/file.py` `save_file`, lines 822-842 in `hrlocal-bench` (v16.33.1) |
| S2 | `File.before_insert` calls `save_file(content=...)` for any non-remote file, then `validate_duplicate_entry()`. That second call generates a hash from disk when one is missing, **unless** `flags.ignore_duplicate_entry_error` is set. | proven | `file.py` lines 138-142, 474-484 |
| S3 | `File.create_attachment_copy` (Frappe's own "copy an attachment to another document") copies the row with `frappe.copy_doc`, sets `copy_from_existing_file`, **skips `save_file`**, and reuses `file_url`. The hash then comes from the copied field or from S2. | proven (code); that `copy_doc` carries `content_hash` is inferred | `file.py` lines 148-170, 126-136 |
| S4 | Deleting a File row runs `on_trash` -> `_delete_file_on_disk`. The bytes go **only if `content_hash` is set on the row being deleted AND no other File row has the same hash**. Otherwise only the thumbnail goes. The check ignores which record the other row is attached to, and ignores `is_private`. | proven | `file.py` lines 246-252, 609-622, 881-894 |
| S5 | The joiner purge deletes through `frappe.delete_doc("File", ..., force=True, delete_permanently=True)`, so it goes through `on_trash` and S4. | proven | `alvoraa_joiner_submission.py:235-256` |
| S6 | The photograph copy already relies on S1/S4 and says so. It stores through `employee_photo._store`, a `File` insert with `content=`. | proven | `joiner_to_employee.py:250-259`, `employee_photo.py:231-245` |
| S7 | Joiner uploads are also `File` inserts with `content=`, private, so they carry a hash. | proven | `joiner_public.py:699-706` |

**Plain answer.**

- **Bytes added:** none, if the copy is a `File` insert with `content=` or `create_attachment_copy`, and the joiner file is private (both are). Only one extra `File` row (a database row, well under 1 KB) per document. Proven by S1, S3, S7. **Caveat:** S1 matches on hash plus `is_private`. A copy made public would write a second set of bytes. Ours would be private.
- **What the 45-day job does to the bytes:** they **survive** as long as the Employee copy row has a `content_hash` equal to the joiner row's. The delete then sees another row with that hash (S4) and removes only the thumbnail. Proven by S4.
- **Where it breaks:** if the Employee row's `content_hash` is empty, S4 finds no other row sharing the joiner's hash and **deletes the file the Employee row points at**. A silent loss, with no error. This is the one condition. The two safe ways to copy both set the hash (S1, S2). A third way is unsafe: a copy built with `ignore_duplicate_entry_error` or by writing the `File` row straight to the database.
- **Legacy joiner rows:** if a joiner `File` row has an empty hash, its delete keeps the bytes (the check starts with `self.content_hash and ...`). That fails safe, but it means the 45-day job would not free that file. **Not checked** whether any production joiner file has an empty hash; I cannot probe production. The five DTC rows were created after `joiner_public` was written, so I **infer** they have hashes. Recommend the engineer's test prove it on a copy (OPS-1).

**Side effect to know about, both directions.** Because sharing is by hash across the whole site, **erasing a document can silently fail to free its bytes** if any other File row on the site holds identical content (the same scan uploaded twice, or a row on a legal-hold invite). The File row goes; the bytes stay. For the 5-year job that is the safe direction for data loss but the wrong direction for an erasure promise. **Inferred** from S4. Cheap to measure on dev: count File rows grouped by `content_hash` having more than one.

**Two more deletion facts to build to.**

- Use `delete_permanently=True` on the 5-year delete as `delete_the_documents` does. Without it Frappe keeps a `Deleted Document` row with the File's data (**inferred** from the argument's name and the existing code's reason; not read in `delete_doc`). **Not checked.**
- Frappe's file delete is on the filesystem. The `delete_file_data_content` hook can swap it. Our app does not define that hook (**not checked** beyond the files above).

### The 5-year retention job

| Question | Answer | Label |
|---|---|---|
| Where it hangs | **Add it to `joiner_housekeeping.run_daily`**, as a sixth key. It reuses `_days()`, the batch size and the count log. `hooks.py:750` already schedules `daily` once. No new scheduler entry, no new queue. The name `joiner_housekeeping` is wrong for it, but renaming is tidiness, not a requirement. | recommendation; the existing hook is proven |
| Setting | One new settings key, default 5 years from exit, a tenant may raise it but not lower it below 5. Settings keys live in `hrms/hrms/alvoraa_org_structure/settings.py` (default at line 223 is the pattern). I have not chosen the key name; the engineer should. | proven pattern |
| "Exit" | The only exit field I found in use is `Employee.relieving_date` (`employee_field_rights.py:56, 374`). **Unknown:** whether DTC fills it for leavers, and what happens when it is cleared on a rehire. An Employee with no `relieving_date` must never be touched. | inferred / not checked on data |
| Query cost | One query: Employee where `relieving_date < today - 5 years`, `limit BATCH`, then File rows for each by `attached_to_name`. At a few thousand employees the Employee read is trivially small. The File lookup is by `attached_to_doctype` + `attached_to_name`; whether `tabFile` has an index on that pair I **did not check**. Frappe ships one on `attached_to_doctype, attached_to_name`, **inferred, not read**. Not a measured number: **I have no timing**. For a job that does nothing for five years the cost is the one Employee query per day. | estimate |
| Five-year-old tenant with documents nobody expected to lose | **The first run is the dangerous one.** The first night after it ships, it deletes every document of everyone who left more than 5 years ago, in batches of 500. That is the "1,780 queued deletes" shape from the lessons. DTC went live in October 2026 (memory, "live Oct 2026"), so **no DTC employee can be 5 years past exit before 2031**. Any other tenant with old leavers is exposed on night one. | inferred from dates |
| Recommendation | **Ship it dry first.** First run on each tenant logs only the count and names nothing; deleting is a second switch the HR Manager turns on after seeing the count. That is a small addition (one flag) and it is the cheapest protection against a mass delete. This is the one place I recommend a switch. | recommendation |
| Legal-hold equivalent on Employee | **None.** I searched for `legal_hold` in `alvoraa_portal` and `hrms/hrms` JSON: it exists only on `Alvoraa Joiner Submission`. An Employee with an open dispute can have documents deleted by the job. **P2.** Smallest fix: one checkbox field on Employee, filtered in the job exactly as `_todo()` does at `joiner_housekeeping.py:88-91`. Counsel's 5-year rule has the same duty to preserve for a claim. | proven (absence in those two trees); fix is a recommendation |
| Runs twice | Same property as the existing jobs: a second run finds nothing. | inferred |
| Month-end load | None expected. A scheduler tick is a single daily job; at 500 per batch it is not near the payroll window. | inferred |

### Backups and erasure

- **Production backup retention: I could not check that.** Backups are produced by `bench --site all backup --with-files` before each deploy (`.github/workflows/deploy.yml:304-312`) and by the runbook. They are copied offsite **only if `BACKUP_BUCKET` is set** (`deploy.yml:326`); otherwise "backups exist only on the server". **Not checked** whether it is set on production, how long they are kept, or whether Frappe's own scheduled backup runs. I found **no retention number anywhere in the repo** (searched for `number_of_backups`, `backup_limit`, `keep_backups`, `lifecycle` in md, yml, sh, example).
- **A document deleted by the product stays in every backup until that backup rotates out.** Proven for the mechanism (the dump is a full copy). The length of the tail is unknown for the reason above.
- **Compatibility with the 5-year clock:** the tail only adds to a time that is already far longer than the backup's. Whatever the retention is, it cannot make a 5-year hold worse. It can break the **erasure** side: if backups are kept longer than the deletion promise, the person's document is still held.
- **Compatibility with DPDP erasure:** counsel says erasure is not available while the statutory purpose stands (counsel answer §1 row 4), so erasure requests for these documents are refused anyway. The unnecessary extra document is the case that matters.
- **New gap or existing:** **existing.** Slice 066 already listed it as R-1 "copies in backups outlive the erase", status *not yet accepted* (`docs/slices/066-grooming-red-mark/06b-security-verification-retention.md:285`). The runbook has the same problem for replacement plans and answers it with a re-erase after any restore (`DEPLOYMENT_RUNBOOK.md` §5.12). **Slice 100 adds a second kind of document to the same exposure; it does not create a new one.**
- Restoring an old backup brings back deleted joiner files and Employee documents. The re-erase pattern in §5.12 only exists for plans. **Recommend** the same line be added for the two retention jobs, written in the slice's release readiness (§5), not built now.

### The audit row

**What `log_document_view` writes to (proven):** `Alvoraa Photo Access Log` (`employee_documents_read.py:51`, `:213-232`). Fields: `checkin`, `employee`, `employee_name`, `document_type`, `reference_name`, `source`, `viewed_by`, `viewed_at`, `viewed_on_date`. Read from the doctype JSON. Permissions: read/report/export for System Manager and HR Manager only. It has `search_index` on several fields (JSON lines 28-103; which ones I did not map).

- **Manager and HR reads: fits.** One row per viewer per document per day; never a person's own. The `source` field already separates "Employee document" from check-in photos. The same function can take the manager-side reader.
- **The settings choice: does not fit.** It is "who ticked what and when", not a view. The log's fields are about a viewer and an employee; a tick has neither an employee nor a document type that is an item viewed. Forcing it in would store field names in `document_type`. **Recommendation: use Frappe's own version history on the settings record if the setting is a DocType, or one small child/append-only row of its own.** Where the setting is stored matters and I have not read it: today it is a **site default** (`frappe.db.get_default(DOCS_KEY)`, `employee_documents_read.py:67`), and a default has no history. `Version` rows exist only for tracked DocTypes. **Decision needed from the engineer:** which store. If it stays a default, a new table is unavoidable. The own table is justified by that; not by "cleaner".
- **Rows must not be purged by the retention jobs.** They are the proof under D5. I searched `field_app_photos.py` and `field_app_access.py` for a purge of this log and found none (not an exhaustive search of the repo). **Inferred: it is never deleted today.** The privacy side of that (it holds employee names) is for the security engineer.
- **Gap restated from counsel:** the log covers the portal endpoint only. A Desk user or a direct file URL leaves no row (counsel answer §3, `employee_documents_read.py:25-38`). Not a DevOps fix; it limits what the audit row proves.

**Row growth (estimates, not measured; I did not query any table).**

| Source | Assumption | Rows |
|---|---|---|
| Settings choices | a handful of HR Manager changes per year | under 50 a year |
| HR and Payroll reads | `[ASSUMPTION]` 5 viewers x 20 documents x 250 working days | about 25,000 a year |
| Manager reads, if a tenant ticks the box | `[ASSUMPTION]` 50 managers x 40 staff x 2 documents opened per day, upper bound | about 4,000 a day, **about 1 million a year** |

At roughly 300 bytes a row (estimate) the manager case is about 300 MB a year in the worst case. This does not need an index or a new job to be fine at DTC's size; **the first thing to measure is real row counts on dev after a week**. I recommend not adding anything on suspicion. The dedupe (one row per viewer per document per day) is what keeps this bounded, so keep it for the manager path too.

### Red flags

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Copy with `File` insert using `content=` or `create_attachment_copy`. Never write the row straight to the database or set `ignore_duplicate_entry_error`.** Add a test that copies a joiner file, runs `delete_the_documents` on the invite, and checks the bytes are still on disk and `get_content()` on the Employee row works. Add a one-time check that every file you copy has a `content_hash` (a count query on dev). | The whole "copy is free" rests on the hash. S4 is a silent delete. | Employee copy of an Aadhaar scan disappears at day 45 after hire, with no error. The five DTC joiners are the first to hit it. | **P1** | |
| OPS-2 | **Make the 5-year job log-only on its first run per tenant**, with the delete behind a second switch the HR Manager turns on. | A job that sleeps for five years and then deletes in batches is untested at scale by design. | Mass delete on first night for any tenant with old leavers. | P2 | |
| OPS-3 | **Add a hold for the Employee side.** One checkbox on Employee, filtered in the job. | No equivalent exists. | A dispute document can be deleted on schedule. | P2 | |
| OPS-4 | **Find out production's backup retention and whether `BACKUP_BUCKET` is set, before the privacy notice says how long backups last.** Needs the user to check or approve a read-only look; I have not touched production. | Retention promise is unprovable without it. | Notice states a period the infrastructure does not keep. | P2 | |
| OPS-5 | **The settings audit row is in the same transaction as the setting**, and is created before the tick takes effect. Read it back in the test (a tick with no row must not take effect). | D5 only holds if the record exists. | A tick the customer made with no proof. | **P1** | |
| OPS-6 | **Do not purge the access log and the audit row** with the retention jobs. | They are the evidence. | The proof is gone when needed. | P3 | |
| OPS-7 | **Count the "hired but kept" rows after release.** `_erase_the_redundant_copies` skips a hired row while files remain on it (`joiner_housekeeping.py:143-158`). Once the copy runs, that guard stops skipping, so the invite's typed fields are erased the night after. **That is the intended result**, but it changes behaviour on the same release; the release notes should say so. | The guard "retires itself" by design (docstring). | HR is surprised by an invite shell appearing erased. | P3 | |
| OPS-8 | **Local bench is Frappe v16.33.1; production pins v16.35.0.** Re-read `file.py` `_delete_file_on_disk` and `save_file` on the pinned version (a throwaway container of the production image) before sign-off. | I read the older version. | The hash logic could differ. I have no evidence it does. | P3 | |

### Rough run cost

- **New containers, queues, volumes, third-party apps: none.** Everything fits on the existing daily scheduler tick and existing tables.
- **Disk:** a few `File` rows per hired person; the bytes are shared (S1). A 5-year hold is the real growth: one scan set per employee for the life of the tenant plus five years, and nothing deletes until then. Scan size is **not measured**; `[ASSUMPTION]` 1-3 MB a set, so 1,000 employees is about 1-3 GB, plus the same again in each retained backup. Deploy needs about 25 GB free (`deploy.yml:283`), so check headroom, but this is not close to that.
- **Run time:** one extra query a day. No timing taken.
- **Priority:** nothing here argues for delaying the slice. OPS-1 and OPS-5 must be in its acceptance criteria.

### Facts the lead gave me, recorded

`alvoraa_joiner_document_days` reads **45** on live DTC, read by the lead on 7 December 2026; I did not re-read it. Code default 45 proven at `hrms/hrms/alvoraa_org_structure/settings.py:223` and the `_days(..., 45)` call at `joiner_housekeeping.py:215` (file read in this worktree). The "30" in the module docstring (`joiner_housekeeping.py:7-9`) and in the older ticket is stale; a docstring fix is P4.

### Subtract pass

Removed from my first draft: a proposal for an Employee-side scheduler entry of its own, a separate access-log purge job, and an index on the access log. None is needed on a measured number. Kept: one dry-run switch (OPS-2) and one hold checkbox (OPS-3), both justified above. Nothing else removed.

### Left behind

No containers started; I only read `hrlocal-bench` with `docker exec` (read-only). No files changed except this one. The two untracked legal docs in the worktree were already there.

---

## §2 Design - what the design costs to run - 7 December 2026

**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, at `c0b5f017`. Timings from the **local bench `hrlocal-bench`, site `ppj.localhost`**, read-only. Nothing run on dev or production. The `alvoraa_portal` code the bench runs may not be this branch's (the bench mounts its own checkout; not checked), so the timings are for the same functions in a possibly older copy.

### First, a correction to my own §1

**§1 said a setting kept as a site default "has no history" and a new table is "unavoidable". That was wrong.** The setter already writes a `Version` row, in the same transaction as the change, naming the key, the old value and the new one (`hrms/hrms/alvoraa_org_structure/settings.py:628-640`; both settings keys are in `ACCESS_GRANTING`, line 256, proven). OPS-5 is half-met today. What it does not hold is the audience count and the warning wording version. Fix is in OPS-9. **No new table is needed.**

### The live counts: what they cost and whether to cache

| Count | How it is read today | Measured (local, 411 enabled users, 410 active employees, 1,837 `Has Role` rows, 7 Dec 2026) |
|---|---|---|
| "7 people on the Positions page" | `position_readers()` in `people_settings.py:241-269`: three queries (roles, `Has Role`, `User`), run on **every** load of `get_people_settings` (System Manager only) | **845 ms on the first (cold) call, 6 ms on the next two.** Proven by running it. |
| "people who report to a manager" | `frappe.db.count("Employee", status Active, reports_to set)`, `people_settings.py` in `get_people_settings` | 1.2 to 13.8 ms |
| "41 managers" (the new one) | **Does not exist.** R2 is open. The cheapest reading is `count(distinct reports_to)` over active employees | **1.1 ms** (45 on local). Proven for that query only; the analyst owns the definition. |

- **Verdict: do not cache.** The first call is cold database pages, not the query. The card is opened by a System Manager a few times a year, not by employees. At 2,000 employees the queries scan a few thousand rows. `reports_to` has no index on this site (`show index` returned empty, proven), and that is still fine at this size. **Inferred** for 2,000; **not measured** above 411.
- **A cached count is worse than a slow one**, because the warning is the legal record (D8). A count that is an hour old says "7" when 9 people can open it.
- **The number that gets stored must be read again on the server at the moment of Save**, not taken from the page. See OPS-9.
- **Both panels show their count at dialog open, and Save recounts.** That is at most 3 reads of about 10 ms per save. No new endpoint is needed for "See who": `who_can_open_positions` exists (`people_settings.py:272`).

### The employee document card on a 3G phone

- **The card itself is light.** It lists rows from `get_my_documents` (`hr_api.py:4157`): names, status, dates. A few KB of JSON. **Estimate**, not measured. This is inside the 2.5 s budget (`nfr-budget.md:56`), because no image is in the card.
- **The weight is in opening a document.** `open_employee_document` streams the full original bytes: no thumbnail, no resize (`employee_documents_read.py:137-190`, proven). A phone scan is `[ASSUMPTION]` 1 to 3 MB and up to 25 MB allowed today (OPS-12). At about 1 Mbps (assumed 3G), **3 MB is about 24 s**. This is on tap, after the card has drawn, so it does not break the 2.5 s page budget, but the sheet must show "opening" and not a frozen screen. **Recommend: no change to the bytes, and the 5 MB cap in OPS-12 is the control.** I did not measure on a phone.
- **Do not add a thumbnail.** It would be a second copy of an identity document. Nothing needs one.

### What must never be public

1. **Every copied document stays `is_private = 1`.** Frappe shares bytes by hash **and `is_private`** (S1). A public copy would write a second set of bytes into `/files/`, which needs no login. Test it (OPS-1 test extended).
2. **No `/private/files/...` address is handed to a browser.** Stream through `open_employee_document` only, as the module already does.
3. **The employee's own upload must be private.** It is (`portal.js:5233`, proven: `is_private=1`). Our own endpoint must set it, not read it from the request (OPS-12).
4. **Guest upload stays off.** Local `allow_guests_to_upload_files` = 0 (proven). Dev and production **not checked.**
5. **The two audit tables hold employee names and are not for the portal.** Keep read limited to System Manager and HR Manager (proven for the access log in §1).

---

## §3 Requirements - 7 December 2026

**Labels:** proven (file and line, or a command I ran), inferred, not checked. `⚠ DECISION` = needs the product owner. Numbering continues from §1 (OPS-1 to OPS-8). **OPS-1 and OPS-5 stand.** OPS-5 is narrowed by OPS-9.

### Dangerous items first

1. **P1. The employee upload can fill the disk even when the server "refuses" it.** The portal sends the file to Frappe's own `/api/method/upload_file` first (`portal.js:5229-5243`), and only afterwards calls `attach_my_document`. Frappe has already written the bytes by then. A status check inside `attach_my_document` therefore stops the swap but **not the bytes**. Under D12 the refusal is the common case, so a refused upload is the main source of orphan files. See OPS-12.
2. **P1. `attach_my_document` has no status check at all today.** `attach_document` checks the row belongs to the caller and that the type is collected from the Employee, **nothing about status** (`employee_documents.py:160-178`, proven). The "can_upload" test is only in the page (`hr_api.py` `get_my_documents`, `can_upload`). **The button is hidden; the endpoint is open.** It also clears `verified_on` and `verified_by` (lines 174-175). So today an employee who calls the endpoint directly can un-verify a verified document. D12 only holds if this is enforced on the server.
3. **P1. `attach_my_document` takes any `file_url` from the caller** and does not check the File is theirs (`hr_api.py:4199-4210`, proven). **Inferred, not run:** a caller who knows another person's private file address can point their own row at it. Route to `hrms-security-privacy-engineer`.
4. **P1. Lifting a legal hold is a delete command with a timer** (OPS-18).

### D9: two settings, two records (OPS-9)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-9** | **Two keys, one record format, no new table, no data migration.** (a) The two keys already exist and stay separate: `alvoraa_manager_sees_team_details` and `alvoraa_positions_profile_fields` (`settings.py:112, 92`; both in `ACCESS_GRANTING`). Their stored value is a comma list of field names. D7 widens the allow-list, so **every value already stored stays valid**; nothing is converted. (b) The row already names the setting: `Version.docname` is the key (`settings.py:633`). So **a row for one setting can never stand for the other.** (c) Extend the same `Version.data` JSON with two extra entries, written in the same `insert` and **before** `set_default`: the **audience count read on the server at Save** and the **warning wording version**. Today it holds only `changed: [[key, old, new]]`. (d) **Recount on the server at Save.** If the figure differs from the one the page showed, refuse once and redraw with the new number. (e) Test: a Save in one card writes one row, with that key, and leaves the other key unchanged (both directions). A Save where the row insert throws leaves the setting unchanged. | D8 says the record is enough; so the record must be complete and true. Today it lacks the count and the wording. Recounting makes "7 people" in the record the number at the moment of the click. | A tick with no proof of what the customer was told; a record that says 7 when 9 could open it. | **P1** | |
| **OPS-10** | **Do not purge `Version` rows for these keys, and check `Log Settings` on each stack.** The code comment says Log Settings does not clear them (`people_settings.py` `_last_changed` docstring), **which I did not verify in Frappe's Log Settings list.** Not checked. | This is the only proof under D5. | Proof lost to a routine log clean-up. | P2 | |
| **OPS-11** | **A stale-wording trap: the "has grown" lines (was 41, today 44) need the count stored at the last Save, per setting.** They read it from the same row (OPS-9c). Nothing else new. | Without the stored count there is nothing to compare "today" against. | The standing line cannot say it has grown. | P3 | |

**Existing sentence that goes false:** the refusal at `settings.py:492` ("Pay, bank details, identity numbers, date of birth ... are never shown") must change in the same release (brief §5 Part B2). Release gate, not DevOps work. Proven line; wording change is the engineer's.

**Rollback of D9 is safe by design (inferred):** the setter's own comment says "the reader intersects again regardless" with the closed list (`settings.py:483-487`). Redeploying the old image after a wider tick therefore shows **less**, not more. The stored value stays; nothing breaks.

### D10 and D12: the employee's own upload

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-12** | **Take the bytes in our own endpoint, and check the status first.** One whitelisted POST that receives the file, and in this order: (1) the row belongs to the caller; (2) `status` is `Pending`, `Rejected` or `Expired` (D12; `OPEN_STATUSES` already is exactly that, `employee_documents.py:18`); (3) the file is within the size and type limits; (4) only then write the `File` row. This is the pattern `expense_evidence.py:10-40` already uses (own endpoint, magic-byte check, no `upload_file`). **Why not keep `upload_file`:** it writes before any status is known (above). **Cheaper rungs rejected:** configuration cannot gate an upload by the status of a child row; `upload_file` has no hook that sees the row. Cost: one endpoint, reusing existing helpers. | Closes dangerous items 1, 2 and 3 in one place. | A refused upload that still fills the disk; an un-verified document. | **P1** | |
| **OPS-13** | **Size and type.** **Size: 5 MB per file**, enforced in our endpoint. **Today the site ceiling is 25 MB**: local System Settings `max_file_size` is `0` and Frappe falls back to 25 MB (`core/api/file.py:85-88`, read on the local bench; proven). nginx allows 50 MB per request (`deploy/nginx.conf:176` and `:405`, proven). **Do not set it site-wide from this slice**: slice 081 recorded that a site value of 1 or 5 refuses other uploads (081 OPS-6, OPS-22). **Dev and production values: not checked**, and 078 OPS-24 and 081 OPS-22 asked for them and I found no record of an answer. **Type:** JPEG, PNG and PDF only, read from the **first bytes**, not the file name. Frappe's own check guesses from the name and **allows mp4, mov, Word, Excel, CSV and text** for portal users (`handler.py:28-43, 195-198`, proven). | Documents are scans and photos. The wider list is a way to park a video in a customer's database. | A 25 MB video stored as an "Aadhaar". | **P1** | |
| **OPS-14** | **Rate limit per signed-in user, on our endpoint:** reuse `field_app_limits._limited` (`field_app_limits.py:59`, which wraps Frappe's `rate_limit` and hashes the key). Suggested, adjustable: **10 uploads per hour and 30 per day per user**, counted whether or not they are accepted. Refusals must also count, so hammering a locked row costs the caller. **Why the existing 120 r/m nginx zone is not enough:** `/api/` allows 120 requests a minute with burst 30 per address (`nginx.conf:81-82, 310-312`). At 25 MB that is about 3 GB a minute. At 5 MB, still 600 MB a minute from one address. | The status check stops the swap; only a rate limit stops the hammering. | Disk pressure from one login. | **P1** | |
| **OPS-15** | **Where the file lands and what stops the disk filling.** Lands: a private `File` row attached to the **Employee**, `Home/Attachments` (`portal.js:5233-5237`, proven). Same place HR's file would be attached (the HR copy is not built; **inferred**). So **the designer's exposure objection stands or falls with D7**, which already accepted manager read on Employee. Disk stops filling because of, in order: OPS-12 (no bytes without an open status), OPS-13 (5 MB), OPS-14 (rate), the daily 5-year job (OPS-20), and the hourly disk alarm that already exists (`scripts/check_workers.sh`, 20 GB fail and 40 GB warn per the 078 §07 text; **I did not re-read the script**). **Add: a per-employee cap of 10 files on the Employee**, counted in OPS-12. Test at 11. | A cap per person is the cheapest answer to "what stops an employee filling the disk". | Unbounded rows per employee. | **P2** | |
| **OPS-16** | **Virus or content scanning: none is recommended.** No scanner exists in the repo that I found (searched `clamav`, `clamd`, `virus` in `deploy`, `*.py`: **not an exhaustive search**). The files are never executed and never served to a browser with a guessed type: type is fixed by first bytes (OPS-13) and the portal shows them in an `<img>` or an iframe. PDFs are not re-encoded (`employee_documents_read.py` docstring, proven), so a hostile PDF reaches the HR reader's browser. That risk already exists for HR uploads. A scanner is a new container to run and patch forever, and I will not recommend one on suspicion. **FYI to the security engineer;** reopen if a customer asks. | No measured problem. | — | FYI | |
| **OPS-17** | **Disk growth, both ways, as you asked.** Assumptions, none measured: `[ASSUMPTION]` 3 MB a file, 1,000 employees, 10% of employees send one replacement in a year (documents with an expiry). **Straight swap that frees the old file: about 0 net.** **D12 as decided (employee never deletes) and the "keep the old file once it reached Received or Verified" recommendation: both add 3 MB per replacement, so about 100 documents x 3 MB = 300 MB a year per 1,000 employees, plus the same in every retained backup.** I assumed the add-alongside case for the figure, because with D12 no deletion by the employee exists in either option. The extra cost of "keep the old" is therefore close to nothing over D12 alone; its real cost is the screen. Existing check: today `attach_document` already leaves the old `File` row and bytes behind (it overwrites only the pointer, `employee_documents.py:169`), so **bytes already only grow**. Not on any growth chart. | Sizes the disk and the backups. | Surprise growth. | P3 | |

### The `Expired` job (D12 point 4)

**Yes, a job moves a locked document into a replaceable state overnight.** `expire_documents` runs **daily at 03:00** (`hrms/hrms/hooks.py:353`, proven) and sets `Expired` for every row in `Received` or `Verified` whose `expiry_date` has passed (`employee_documents.py:225-237`). `validate_documents` does the same on every Employee save (line 114). Both are only active when the feature is on (`feature_enabled`).

- **Cost:** one query for expired rows plus one `set_value` per row, then a reminder per employee. **Not measured**; a few rows a day at DTC's size (inferred). No new queue. It stays in the default scheduler queue.
- **What it means for the slice:** the 03:00 run is **the thing that unlocks replace**. A document the employee could not touch at 02:59 can be replaced at 03:01. It is also the only route by which a **filed, statutory** copy becomes replaceable (the gap in D12). **That is why the keep-the-old-file recommendation matters.** ⚠ DECISION (it is the product owner's; recorded as "not yet decided" in `00-decisions.md`).
- **Watch:** one log line per run with the count expired (it returns `{"expired", "reminded"}` but I found no log call: **not checked**; add one). A sudden large count on a day (an expiry date entered wrongly, or a bulk edit) means many locked documents became replaceable at once.
- **Order trap:** the 03:00 job sets `Expired` with `update_modified=False` (line 236), so the Employee's `modified` does not move. Anything that watches `modified` will not see the unlock.

### The retention job, firmer (OPS-2, OPS-3 restated)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-18** | **Legal-hold equivalent on `Employee`** (was OPS-3, P2): one checkbox at permlevel 1 for HR Manager and System Manager, like the invite's (`alvoraa_joiner_submission.json:180-185`, proven), filtered in the job as `_todo` does (`joiner_housekeeping.py:88-90`). **Raise to P1 for release**: counsel's 5-year rule carries a duty to preserve, and this is the only brake. | Without it a dispute document can be deleted on schedule. | Deleted evidence. | **P1** | ⚠ DECISION |
| **OPS-19** | **Two switches, both off on release.** Switch 1: the job counts only and logs a number (no names, no files). Switch 2: delete. Switch 2 is a separate System Manager setting in `ACCESS_GRANTING` (so it gets a `Version` row for free) and **cannot be turned on while no count has ever been logged**. Brief §5 Part C already ships delete off; **the recommendation is that this release does not enable it.** | The job has never run at scale; DTC cannot reach five years before 2031. | Mass delete on first night. | **P1** | ⚠ DECISION (who turns on switch 2, and when) |
| **OPS-20** | **Fail closed on the period.** The existing `_days(key, fallback)` returns a **default when the value is unreadable or zero** (`joiner_housekeeping.py:53-58`). That is right for 45 days and **wrong here**: a missing or garbage value must mean "do nothing", never "use 5 years", and never a shorter number. Floor 5 years from `relieving_date`; never touch an employee with no `relieving_date`; **`relieving_date` filled for DTC leavers: not checked.** A **rehire** must clear the clock (clearing `relieving_date` does it; **inferred**; test it). | Lesson 11: no fallback secrets or limits that hide a missing setting. | A tenant with a blank value deletes early. | **P1** | |
| **OPS-21** | **Place the new pass last in `run_daily` and give it its own try/except.** `run_daily` has no per-pass guard (`joiner_housekeeping.py:61-84`): an exception in one pass stops the rest of that run. A bug in the new pass must not stop the 45-day deletion, and the reverse. Batch of **100, not 500**, for the new pass, because each File delete does a hash query and a disk delete (S4). **Not timed**; default-queue scheduled jobs have a time limit (value **not checked** on this image). Test with 500 on dev before choosing. Delete with `delete_permanently=True` (OPS-2 of §1, inferred reason). The run writes **one line**: counts per switch, held, skipped. | Bound the blast radius. | A partial run that hides behind a green deploy. | P2 | |
| **OPS-22** | **What the job must never touch:** the audit rows and `Version` rows (OPS-6 stands); an Employee on hold (OPS-18); an Employee with no `relieving_date`; a File attached to anything other than the Employee. Delete only File rows by `attached_to_doctype = Employee` and `attached_to_name`. `File` has an index on those two columns (`file.py:991`, proven in the bench's `file.py`). | Scope words are claims. | Collateral deletion. | P1 | |

### Backups (OPS-4 restated, with an owner)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-23** | **The product owner must find out, and write down, three numbers for production before the privacy notice states a retention period:** (1) how long backups are kept on the server; (2) whether `BACKUP_BUCKET` is set; (3) whether anything rotates them. **What I know:** `deploy.yml:326-332` copies backups offsite only if `BACKUP_BUCKET` is set, otherwise warns "backups exist only on the server" (proven). On **31 October 2026** the 078 notes recorded it as **not set** (names only, from `gh secret list`; I did not re-run it today). **Retention length: not checked. No number in the repo.** I can run the read-only `gh secret list` and a directory listing **only if you tell me to**. | The notice cannot honestly say "deleted after 5 years" while a backup still holds it. DPDP and counsel's rule both turn on it. | A notice that promises what the infrastructure does not do. | **P2 for release, P1 for the notice** | ⚠ DECISION (owner: **the product owner**) |
| **OPS-24** | **Restore re-erase.** After any restore, re-run the two jobs' deletes for everything already past its clock. `DEPLOYMENT_RUNBOOK.md` §5.12 does this for replacement plans only (as in §1). Write the line for the two jobs in §5. | A restore brings deleted documents back. | Erased identity documents reappear silently. | P2 | |

### Export routes (counsel rule 6)

**Checked on the local bench `hrlocal-bench`, `ppj.localhost`, Frappe v16.33.1, read-only.** Dev and production permissions **not checked**; DTC has its own custom rows (memory note, not re-read).

| Route | Finding | Label |
|---|---|---|
| **`frappe.core.api.file.zip_files`** (bulk download) | Whitelisted. Takes a list of File names and zips every one the caller may read. Read permission on a private file comes from **read on the parent Employee** (`File.has_permission`, `file.py:994-1022`). No export permission is checked. **Anyone with Employee read can zip documents of every Employee they can read**, if they know the File names. File names are listable: `get_permission_query_conditions` allows File rows whose parent doctype the user can read (`file.py:1029-1040`). | proven (code); **not exercised** |
| `/api/resource/File`, `get_files_in_folder`, `get_files_by_search_text`, `get_attached_images` | List File names and URLs by the same rule. They give the names `zip_files` needs. | proven (code) |
| Report view and `export_query` (`frappe.desk.reportview.export_query`, `desk/query_report.py`) | Gated by the **`export` permission** on the doctype. Local shipped rows: `File` has export only for System Manager (role All has read and create but **no** export); `Employee` has export for HR User and HR Manager, **not** for the plain `Employee` role. | proven for local shipped rows; **DTC custom rows not checked** |
| Data Export (`core.doctype.data_export.exporter.export_data`) | Whitelisted. Exports a doctype and, I **infer**, its child table `Employee Document` including the `attachment` column, which is a file address. Not run. | inferred |
| Direct `/private/files/<name>` address | A user with Employee read can fetch it. The module already says so (`employee_documents_read.py:25-38`, proven). **A list of addresses from an export plus a loop of fetches is a bulk download** that blocking `zip_files` alone does not stop. | proven (the fetch rule); the loop is inferred |

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-25** | **Block `zip_files` for every role except System Manager, using the pattern already in the repo:** an entry in `override_whitelisted_methods` that refuses (`alvoraa_portal/hooks.py:1046-1057`, proven; `day_change.mark_bulk_attendance` is the example of "refuse up front"). One function, one line in hooks. Log the refusal as the module already does (`refuse(...)`). | Smallest rung that closes the one named bulk route. | A manager or HR user downloads every identity document in one click. | **P1** | ⚠ DECISION: is System Manager exempt? |
| **OPS-26** | **Check export on the real DTC permission rows, read-only, before sign-off:** who holds `export` on `Employee`, and whether any custom row grants `export` on `File`. Needs your go to query DTC (this is the same query as open question OQ-2). **Not run.** | The local result is only the shipped rows. | A false "export is blocked". | P1 for sign-off | ⚠ DECISION (query on DTC) |
| **OPS-27** | **Say plainly what "blocked" means.** After OPS-25, **bulk zip is blocked and File export is blocked for everyone but System Manager. A user with Employee read can still open one file at a time by its address, and the product still cannot stop that.** Counsel's wording "bulk download and export blocked" should be met with this exact sentence, and no screen may say "protected". I did not find a cheap way to close the address route (an nginx rule on `/private/files/` would sit in the file that serves production, lesson 13, and would break HR's own streaming). **Not recommended.** | The honest limit, as in the product's own docstring. | A claim to counsel and customers the code cannot keep. | P2 | ⚠ DECISION (counsel to accept the limit) |

### Rollout: three kinds of risk on a live customer

**Recommend four separate stages, in this order. Each push is on the product owner's word, one stage at a time, and not within the week of payroll or month-end** (nothing in the repo marks DTC's payroll dates; **not checked**).

| Stage | What ships | Dangerous half | Watch after (the same day, then the next morning) | Rollback |
|---|---|---|---|---|
| **0. Dev proof, on a copy** | Nothing to DTC. Run the three open proofs: content hash on a copy then run `delete_the_documents`, and the field-lock question, and the OPS-8 re-read of `file.py` on **v16.35.0** | none | The test fails for the right reason (break the hash, watch it fail) | n/a |
| **1. Part A: the copy at hire** | Copy (OPS-1), the confirm screen, the joiner-page sentence | HR clicks; nothing automatic. The 03:00 and nightly jobs now find hired invites with no files and **erase their typed fields the night after** (OPS-7) | `docker top` and `rq:workers` (lesson 15), disk free, one `File` count with and without `content_hash`, then **open each copy** | Redeploy the previous tag, migrations off, **about 7 minutes (measured 22 September)**. The copied files **stay**, they are not undone |
| **1b. Copy the DTC invites** | The three held invites, **one at a time** (OPS-28) | The hold coming off | See OPS-28 | None for deleted bytes. **This is why the read-back comes first** |
| **2. D10 and D12: employee upload** | OPS-12 to OPS-15 | A new write path | Files per employee, bytes added per day, refusals and 429s, disk. First week: any employee with more than 5 files | Redeploy previous tag. Uploaded files stay (they are only adds) |
| **3. Part B: manager and Positions settings** | The two cards. **Nothing ticked** | Exposure when somebody ticks. **No technical undo for what a person already saw** | Each `Version` row has the key, the count and the wording version; **access log row growth** (§1 estimate: up to about 4,000 a day only if managers are ticked); the DTC field-lock proof | Un-tick (the setting undoes in one save); old code shows less (D9 note above) |
| **4. Part C: the 5-year job, count only** | Switch 1 on, switch 2 off | None in this release | The one daily log line; it must say a number. **Do not turn on switch 2** | Switch off; redeploy |

**Why this order:** A is load-bearing for the 19 January deadline (brief §5). B exposes data, so it comes after A and after the proofs. C comes last because it has no effect for years. Upload (stage 2) is split off so that a fault in the new write path does not hide a fault in the copy. **Deploy checks after every stage, all three:** the pin file read, every app container reporting the same image tag, and the file itself in the container (lesson 2 and `deploy-pipeline-traps.md`; not re-read by me for this section). A green run is not a landing.

### The legal hold already set (three DTC invites)

**Given by the coordinator, not re-read by me: `0btdcdu5dc`, `k6jgna8d5q`, `3cqilp198f`, 13 files, held on 7 December 2026.** I did not query DTC.

**What lifting a hold does, from the code (proven):** the clocks do not restart. `_delete_the_documents_sooner` counts from `closed_on`, or from `creation` for an invite nobody actioned (`joiner_housekeeping.py:195-225`), and the docstring says an untick does not reset it. These invites are older than 45 days **if** created before late October **(not checked)**. If so, **the next nightly run deletes their files, in the same night**, in the hired case also the typed fields (`_erase_the_redundant_copies`).

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-28** | **Lift one invite at a time, and only after that invite's copy has been opened and read back.** For each invite: (1) the Employee copy exists for **every one of its files** (count the invite's File rows, count the Employee's); (2) each Employee copy's `content_hash` equals the invite file's and is **not empty**; (3) one copy per file **opened through `open_employee_document`**, not from the invite, and its size read back against the original; (4) a Comment on the invite recording who, when and the file count (a standard Frappe comment; **no new field**); (5) only then untick `legal_hold`. **Do not lift the next until the next nightly run has been read**: the one log line (`joiner retention: {...}`, `joiner_housekeeping.py:81-83`) and a count of the Employee copies again. | Untick = deletion that night. | The only copy of a joiner's Aadhaar gone. | **P1** | ⚠ DECISION (who unticks and who signs the read-back) |
| **OPS-29** | **Any of the three that holds an Aadhaar stays held until counsel's written confirmation that the EPFO/UAN exception covers DTC is on file** (D6, `00-decisions.md`). Not a DevOps judgement; recorded here so the lift checklist includes it. | The product owner's own condition. | Lifting early. | P1 | ⚠ DECISION (counsel) |
| **OPS-30** | **Never leave a hold on without a date.** The three holds are "for the build". Write the date they are reviewed. A hold nobody reviews is the same as keeping an identity document for ever, against the joiner's own notice. | Counsel's retention answer. | A forgotten hold. | P3 | |

### Open questions (smallest set)

1. **Product owner:** can you find production's backup retention and whether the offsite bucket is set (OPS-23)? Default: I keep the privacy-notice line open.
2. **Product owner:** may I run a read-only query on DTC for export rows and Employee read counts (OPS-26)? Default: no, and sign-off waits.
3. **Product owner:** System Manager exempt from the zip block (OPS-25)? Default: exempt.
4. **Engineer:** is the keep-the-old-file rule taken (OPS-17)? Default: yes, as it costs one field check.

### Subtract pass

Removed from my draft: a cache for the two counts, a separate upload service, a virus scanner (kept only as FYI), a new audit table, a second scheduler entry, an nginx rule on `/private/files/`, a "documents due" report. Kept because a measured or proven fact demands it: own upload endpoint (OPS-12), per-user rate limit (OPS-14), `zip_files` block (OPS-25), the two-switch job (OPS-19), the Employee hold (OPS-18).

### Left behind

On `hrlocal-bench` I created `alvoraa_portal/_tmp_probe.py` for one timing run and **removed it; `ls` then showed it gone**. I ran only reads (`SELECT`, `show index`, a `position_readers()` call). No container started, nothing deployed, nothing pushed. Only this file changed in the worktree.

---

## §3 addendum - D13, the daily chaser - 7 December 2026

**Read:** same worktree, now at `a744d2a1`. Hooks, `employee_documents.py`, `portal.js` and the Employee Document JSON read in this worktree. Nothing run against dev or production. Headcount used below is `[ASSUMPTION]` **about 585 logins at DTC** (from a memory note, not re-read; not employees counted).

### Read this first

1. **P1. Turning D13 on can start a mass email on one night, with no way to recall it.** Two things create rows in a chased state all at once: `fill_checklist` gives every new Employee **one `Pending` row per applicable document type** (`employee_documents.py:44-53`, proven), and `backfill_checklists` does the same for every active employee (line 56). So on the first run, **everyone who has any unfilled applicable type is chased**, including types HR collects and the employee cannot upload (`attach_document` refuses those, `employee_documents.py:166-168`). D13's own rule ("if they can act, we ask") is only true if the chaser filters on `collect_from = Employee`, an active employee, and a login (`user_id`). **Inferred from D13's wording; the filter is not written anywhere yet.**
2. **P1. Do not reuse `_notify` for the chaser.** It addresses **the employee and every enabled HR Manager** on each mail (`employee_documents.py`, `recipients = [emp.user_id, *hr_users]`, proven). Used daily, every HR Manager gets one mail per chased employee per day: up to about 585 a day each.
3. **P2. The expiry job is a scheduled dependency, and it now starts the chasing by itself.** See "Who sets Expired".
4. **P2. Email at DTC may not leave at all.** Production was muted on 19 Sep 2026 and DTC was left muted (memory note, 19 Sep; **current value on production not checked**). Muted mail is not queued or sent. The portal task still shows. Read `mute_emails` back per site before anyone expects a reminder (lesson 3 of "read a setting back").

### 1. Cost of the daily chaser

| Case | Emails per day (DTC, about 585 logins) | Per year | Label |
|---|---|---|---|
| **One digest per employee per day** (all open documents in one mail) | at most **585** | at most 213,000 if all 585 stay chased all year | estimate (585 is assumed; the open-document count is **unknown** and needs a read-only count on DTC) |
| One mail **per document** (as the brief words it), `[ASSUMPTION]` 3 open each | at most **1,755** | at most about 640,000 | estimate |

- **Recommend the digest.** One mail per employee per day, listing every document they can act on. It is a quarter to a third of the volume and reads as one nudge, not three. Cheaper in sending, in the Email Queue and in annoyance. ⚠ DECISION: the brief's "per qualifying document" wording becomes "per employee".
- **Email path:** `frappe.sendmail` writes an Email Queue row; the scheduler's `frappe.email.queue.flush` sends it (`hooks.py:254` of Frappe, in the `all` event, proven on the local bench). Outbound goes through the bench-wide Brevo relay (**memory note of 18-19 Sep, not re-read in the source**; the Email Account record beats the server settings). **Brevo's plan limits: not checked.** I will not state a daily cap.
- **Queue effect:** 585 rows a day is small. At an assumed 1 s per mail, about **10 minutes of sending** across a few scheduler ticks (**estimate; not timed**). It shares the queue with invites and password resets. **No separate queue and no batching code is needed at this size.** Re-measure if a tenant has over about 5,000 chased people.
- **The cost that matters is sender reputation, not volume.** Invites and password resets leave from the same sender (`support@alvoraa.co`, memory note). A daily mail about a document nobody will send trains people to mark it spam, and that can hurt delivery of the mail that lets people sign in. **Inferred, not measured.** This is the real argument in section 5.
- **Share the existing job or not.** Yes, in code: add the chaser as a second step in `employee_documents.py` next to `expire_documents`, **no new queue**. For the scheduler line: the existing one is `0 3 * * *` (`hrms/hooks.py:353`, proven), so mail would arrive at about 03:00 server time. **Server timezone: not checked.** If that is not a sensible hour for the tenant, give the chaser **its own cron line** (`0 9 * * *`, one line in the same dict, no new moving part). Recommend the second line. Level P3.
- **Switch, because sent mail cannot be undone (rung: configuration).** First run counts only and logs one number (no names). Sending starts when a System Manager turns on a second setting, in `ACCESS_GRANTING` so the change leaves a `Version` row (`settings.py:256`, the same route as OPS-19). Same reasoning as the deletion switch. **P2.**

### 2. When it goes wrong

- **A throw halfway.** Frappe's scheduler does not retry a failed cron run (**inferred; not read**). What a failure leaves depends on commits: `expire_documents` commits **once at the end** (`employee_documents.py`, `frappe.db.commit()` last line). With one commit at the end, a throw rolls back the Email Queue rows too, so **nobody is emailed**. With a commit per employee, **those done stay queued and the rest are not sent.** Neither is silent if the job logs.
- **A re-run double-emails today's recipients unless something records "sent today".** Nothing does: the child row has no such field (fields read: `document_type, status, attachment, document_number, dates, received_on/by, verified_on/by, remarks`, proven from the JSON). **Recommend one Date field on `Employee Document`, `last_chased_on`**, set in the same transaction as the queue row, with the digest picking rows where it is not today. Rung: **a new field on a doctype we own**; rejected rungs: reusing `Notification Log` as the stamp (a query per employee, and muted sites queue nothing, so it cannot prove anything), and a new DocType. P2.
- **Make the step safe to fail:** a `try/except` per employee that logs one line and goes on, a commit per employee, and the stamp. Then a re-run sends only to those not yet done. Test: kill it after 10 of 30, re-run, count 30 and no duplicates.
- **Do not let a chaser fault stop expiry.** Put it **after** the expiry step and guard it separately, as in OPS-21. `expire_documents` has no per-row guard today.

### 3. The pending-tasks surface

- **Recommend: derive it, do not store it.** `get_my_documents` already returns every row with `status` and `can_upload` (`hr_api.py:4157-4196`). The portal already calls it once per **home load** (`portal.js:11375`, inside the home init; not on every page, proven). A task list is a **filter of that same response**: `status in (Pending, Rejected, Expired)` and `can_upload`. No new query, no new table, no `ToDo`, no `Notification Log` row.
- **Cost:** the same two reads it does now: the employee's own rows, and all document types (no row limit; one small table). **Estimate, not timed:** milliseconds at tens of rows.
- **Caching: none, so nothing to invalidate.** A derived task **cannot** linger after the document arrives, because there is nothing stored to clear. A stored task (a `ToDo`, a bell row) lingers if any path that changes the status forgets to close it: and there are four (`attach_document`, HR save through `validate_documents`, the 03:00 expiry, direct edit). **That is the reason to derive.**
- **If a badge must show on every page:** use one count query on the child table by parent and status, not the whole list. Estimate: 585 logins x about 20 page views = about 12,000 counts a day, trivial. Still no cache. **Not measured; no cached figure is acceptable here**, as with the warning counts in §2.
- **The bell on the portal:** the daily mail should **not** also write a `Notification Log` row. That doubles the surfaces and creates the stored task problem. One mail, one derived task. ⚠ DECISION if the product owner wants a bell as well.

### 4. Who sets `Expired`

- **Found. It is scheduled.** `expire_documents` runs **daily at 03:00** (`hrms/hrms/hooks.py:353`, proven), only when the documents feature is on. It sets `Expired` for every row in `Received` or `Verified` whose `expiry_date` is before today (`employee_documents.py:225-237`, proven). A second path: `validate_documents` does the same on **every Employee save** (line 114). So a document **turns Expired and starts being chased by itself, on a date years after it was filed**, whether or not anyone is at work.
- **What it triggers today, on the same morning:** one bell row and one email to the employee **and to all HR Managers** (`_notify`). **Under D13 the daily chaser starts the next day.** So the first day is two mails, and HR Managers receive the one-off notice only (they must not be copied on the chaser, point 2 above).
- **First-night trap.** On the first run after release the job expires **every** Received or Verified row whose expiry already passed (a document filed with an old expiry date, an expiry typed wrongly). All of those turn chased in one night. **Count them first, read-only, on DTC** (needs your go, the same permission as the earlier DTC counts): `Employee Document` rows with `expiry_date < today` and status `Received` or `Verified`. **Not run.**
- **Watch:** the job returns `{"expired", "reminded"}` but I **found no log line** for it (**not checked beyond this file**). Add one line per run; a sudden jump means a wrong date or a bulk edit, and it will unlock Replace for those rows at 03:01 as well (D12).
- **This is a dependency of the slice**, so its test belongs in the slice: a Verified row with a past expiry becomes Expired, appears in the employee's tasks, and is chased once on the next run, and not before.

### 5. The undecided bit: should the chaser ever stop?

| | **Runs for ever (D13 as written)** | **Stops or changes after a cap** (example: daily for 30 days, then weekly) |
|---|---|---|
| Mails for one dead document (nobody will send it) | **365 a year** | **30 + 48 = about 78 a year** (a stop after 30 days gives **30**) |
| At 585 people, one dead document each | up to **213,000** a year | about **46,000** weekly-after-30; **17,550** if it stops |
| Extra build | none | needs a start date for the chase. Derivable for `Pending` (row `creation`) and `Expired` (`expiry_date`); **not for `Rejected`**, which has no date. So **one more field**, `chase_started_on`, reset whenever the status moves into a chased state. P3 |
| Risk to other mail | **highest**, a daily mail nobody can act on (reputation point above; inferred) | lower |
| Person who left, or whose type is optional | chased for ever **unless** the filter in point 1 excludes them | same; the filter is still needed |
| What it hides | nothing | a document nobody sends becomes **silent**; HR must see "still missing after 30 days" somewhere |

**My reading, for her decision:** the cap's real cost is one field and one HR view; the no-cap cost is mail that cannot be acted on and a possible harm to sign-in mail. **Recommend a cap with a change of wording**, and a line on the HR side. Whether a document **nobody is going to send** exists at all is the question underneath, and I could not check how many DTC rows are like that (**unknown**). ⚠ DECISION.

### New OPS rows

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-31** | **Filter the chaser:** `collect_from = Employee`, active employee, has a login, status in `OPEN_STATUSES` (`employee_documents.py:18`, proven = Pending, Rejected, Expired). Never copy HR Managers. | D13's own rule | Mass wrong mail | **P1** | |
| **OPS-32** | **One digest per employee per day,** not one per document. | Volume and annoyance | 3x the mail | P2 | ⚠ DECISION |
| **OPS-33** | **Count-only first run, then a System Manager switch.** Read the counts on DTC (rows chased, employees mailed, Expired due at the first 03:00 run) before turning on. Read `mute_emails` back per site. | Mail cannot be recalled | One-night mass send | **P2** | |
| **OPS-34** | **`last_chased_on` stamp, per-employee try/commit, chaser after the expiry step.** Test with a kill at 10 of 30. | Re-run must not double-send | Duplicate mail, or a half-done run | P2 | |
| **OPS-35** | **Derive the task from `get_my_documents`. No stored task, no cache, no bell row.** | Nothing to invalidate | A lingering task | P2 | |
| **OPS-36** | **Add one log line to the 03:00 job** with expired and chased counts, and watch for a jump. Optionally move the chaser to its own `0 9 * * *` line. | The job unlocks and chases by itself | A silent mass unlock | P3 | |
| **OPS-37** | **Decide the cap** (table above). | Reputation and silence trade-off | Mail nobody can act on | P2 | ⚠ DECISION |

**Rollout:** the chaser goes with **stage 2** (the employee upload) and ships with its switch **off**; turn it on only after the counts are read and `mute_emails` is read back on that site. **Watch the next morning:** Email Queue rows by status, bounces, and the one log line.

### Subtract pass (D13)

Removed: a separate email queue, a batching layer, a cache for the task count, a stored `ToDo` per document, a bell row beside the mail, an unsubscribe link (not decided; **not recommended** without counsel since these mails are operational). Kept: one stamp field, one switch, one filter. Nothing else.

### Left behind (D13 round)

Nothing new. Read-only reads of this worktree and one `docker exec` grep on `hrlocal-bench`. `07-devops-inputs.md` is the only changed file.

---

## §4 Strategy - the DevOps view of the engineer's plan - 7 December 2026

**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, at `7122de9a`, and the engineer's `00-impact-analysis.md` (untracked, 500 lines, read whole). **Frappe source read inside the local image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf` (image id `112e8e11d146`, run with `docker run --rm`) and inside `hrlocal-bench`.** Nothing run on dev or production. Nothing deployed.

**Labels:** **proven** = I read the line or ran the command named. **inferred** = follows from something proven. **not checked** = I did not look. Numbering continues from OPS-37. Decision columns are blank for the product owner.

### Read this first

1. **The engineer's version claim is proven, with one correction to the label.** The image `alvoraa-app:dev-52f54cf` prints `__version__ = "16.35.0"` and carries three `ALVORAA PATCH 078` lines in `file.py` (lines 140, 810, 961, each followed by `encodings=[]`). `hrlocal-bench` prints `16.33.1`. **But `dev-52f54cf` is a dev tag, built 21 November.** I cannot say which tag production runs today: that needs a read of production, which the wall forbids. What I can prove is that **anything built from this repo's Dockerfile is 16.35.0 plus the patch** (`deploy/Dockerfile:50` `ARG FRAPPE_TAG=v16.35.0`, `:164` copies the patch script, `scripts/check_version_pins.py` printed `OK (FRAPPE_TAG=v16.35.0 ...)`). So the next release image will be 16.35.0 and patched, and that is the thing to test.
2. **The engineer's plan to use `hrlocal-bench` "for quick feedback" does not work for this branch.** I read its mounts: it mounts `/Users/mac/hr-app/{hrms,alvoraa_portal,alvoraa_goals}`, the **shared checkout**, which is on branch `dev` at `9ab39cee`, not this worktree. It would run other code, on Frappe 16.33.1. **Use the private stack for every run of this slice's File tests, and nothing on `hrlocal-bench`.**
3. **The engineer's section 15, item 5 says the release needs "`bench build` for `portal.js`". Do not run it.** `frappe-conventions.md:162-176`: `bench build` on a server replaces every asset with a symlink nginx cannot follow, and every portal page loses its CSS and JS. `portal.js` ships through the image build and the deploy's own asset copy (`scripts/refresh_bench_files.sh`, per the same file). **Correct the plan before it is approved** (OPS-43).
4. **One trap in the proposed `File` hook would break every file on the site** (OPS-41). Frappe treats a hook that returns nothing as a refusal. Read below.
5. **My own earlier row OPS-28 step 2 is wrong in one detail.** It asked that each copy's hash *equal* the invite file's. The engineer found a copy can have a different hash if the image's EXIF is stripped on insert, and then the copy is safe but has its own bytes. See OPS-40. This is a dated follow-up; OPS-28 is not rewritten.

### Where I agree and where I differ - side by side

| Topic | Engineer | DevOps | Same? |
|---|---|---|---|
| Image, Compose, nginx, Dockerfile, new container, new dependency | none touched (the files named in his sections 7 to 10 include none of them) | Agree. I checked: no row of his tables names `deploy/`, `Dockerfile` or `nginx.conf`. So lesson 13 (nginx gate) does not apply | **Agree** |
| Order: Stage 0, A, D, B, C | as written | Same as my §3 table (0, 1, 1b, 2, 3, 4) | **Agree** |
| Copy by `content=`, owner reset, savepoint per file | settled | **Agree it is the right call.** Proof needs three more assertions (OPS-39) | **Agree, proof widened** |
| Run Stage 0 on the 16.35.0 image | yes, then "`hrlocal-bench` for quick feedback" | Yes to the image. **No to `hrlocal-bench` at all** (point 2 above) | **Differ** |
| `File` `has_permission` hook | one hook, deny only on delete | **Agree, with three rules** (OPS-41) | **Agree, conditions** |
| HR User can fetch bytes by address while the invite's file exists | not a defect; door test runs twice | **Agree it does not block Part A.** I add that held invites make the window longer than 45 days (OPS-42) | **Agree, one fact added** |
| `bench build` | listed as a release step | **Remove it** (OPS-43) | **Differ** |
| Savepoint failure path | "Could not copy", the link completes | Agree. **A savepoint does not undo written bytes** (Frappe's own docstring). Leave it, count it, do not add cleanup (OPS-46) | **Agree, one gap named** |
| Drop the 30-a-day upload limit | recommends dropping | **No ops objection either way.** One decorator is cheaper to run; both are cheap. It is the product owner's call | **Neutral** |
| Part C delete branch: drop | recommends dropping | **Agree.** Same as my OPS-19: nothing in this release should enable it | **Agree** |
| Keep Priya's expiry bell (his Q3) | recommends keeping | No ops objection: one `Notification Log` row per expiry, a handful a day | **Agree** |
| Counts move into `hrms`, not cached | agree | Agree: matches my §2 verdict (do not cache) | **Agree** |

### 1. The version split: what it means

**Proven.**
- `hrlocal-bench`: Frappe `16.33.1`, unpatched `file.py`. Image behind it: `hr-app:dev-3830ed3` (a different package name from `alvoraa-app`).
- Dockerfile pin: v16.35.0. CI pin: `ci.yml:475` `FRAPPE_TAG: v16.35.0`; `ci.yml:596` builds the bench from that tag; `ci.yml:611-614` applies the three-line patch and runs `--check` on it. **So CI already runs the same `File` code as the image.** That is the second place the proof runs, and it needs nothing added.
- On the 16.35.0 image, the three methods the copy depends on read the same as the engineer says: `has_permission` (`file.py:1011-1048`: Administrator, then public read, then owner, then share, then "write the parent" for write/create/delete, else `return False`), `validate_duplicate_entry` (`:494-522`), `save_file` (`:799-872`), `_delete_file_on_disk` (`:622-637`: bytes go only if no other row holds the same hash). **I read these in the image, not from the engineer's account.**

**What it means.**
1. **A green run on `hrlocal-bench` proves nothing about the release.** Different Frappe, different code, different checkout.
2. **Stage 0 must run on the 16.35.0 image.** **CI is the repeat of it**, on every push, in every shard that holds the new test files.
3. **Pin nothing new.** The Frappe pin, the patch and their CI check already exist. What is missing is a record: the Stage 0 notes must name the image tag, the image id and the `__version__` printed, so the proof cannot later be read as a proof on another version.
4. **Two things make the proof worth less than it looks, both about the data, not the code.** The fresh Stage 0 site has default settings; DTC's site may not (OPS-44). And Stage 0 uses made-up files; the real proof is the read-back on the real three invites (OPS-28, OPS-40).
5. **A future Frappe bump is the thing to guard.** The door and copy tests are the alarm for it. They must stay named, and stay in CI. Not a new gate, only a rule: **no one deletes or skips them to get a bump green.**

### 2. The private Docker stack for Stage 0 (the engineer's Q8)

**Recommend: yes.** It is the pattern the repo already uses (`.claude/context/parallel-work.md` section 9, `shared-bench-cannot-test-a-branch` recipe). Another session's stack (`alv596-bench`) is already built on this very image, so the image is reused.

**What it costs (measured today on this Mac, 7 Dec 2026).**

| Item | Figure | Source |
|---|---|---|
| Docker's memory | 7.75 GB total; **about 1.3 GB in use** now (summed `docker stats`, 14 containers running) | `docker info`, `docker stats --no-stream` |
| One stack | **about 975 MB** (bench + db + redis) | `parallel-work.md` section 9, measured 19 Nov; not re-measured |
| Disk | 659 GB free of 932 GB. Image `112e8e11d146` is 13.4 GB and **already on disk, not pulled again** | `df -h`, `docker images` |
| Disk the stack adds | a sites volume and a database: **estimate** a few hundred MB, not measured | |
| Time to build the site | about 12 minutes | recipe note, not re-timed |
| Ports | **none published.** Tests run in-process, as `test_joining_csrf_343.py` and `test_leaver_report_089.py` already do (grep found `werkzeug` in 5 test files). So no collision with `8010` (`hrlocal-proxy`) or `8080` (`recruitment-ai-automation-frontend-1`), the only two listeners I found | `docker ps`, `lsof` |
| Names | `alv585-db`, `alv585-redis`, `alv585-bench`, network `alv585net`, volume `alv585-sites`. **I checked: none of these exists today.** 55 `alv*` containers are on this Mac already; 14 run | `docker ps -a`, `docker network ls`, `docker volume ls` |

**What it must not collide with.**
- **Never the shared `hrlocal-redis-cache` or `hrlocal-mariadb`.** Its own redis (about 21 MB): the hook cache lives in redis and the last code to run rebuilds it (`parallel-work.md` section 9, point 2).
- **No other session's stack.** Do not reuse `alv596-*` even though it has the same image.
- **No port mapping.** If the engineer later wants a browser on it, ask first.

**One honest limit.** The stack runs the 16.35.0 *image* with this branch's three apps mounted over it. It does not go through nginx. That is fine for the door test: `deploy/nginx.conf` has no line mentioning `private` (my grep printed nothing), so nginx forwards `/private/files/...` to the backend like any other path.

**Torn down.** **103 of the 159 volumes on this Mac are dangling today** (measured, `docker volume ls -qf dangling=true`). The cause is almost certainly `docker rm` without `-v`: the `mariadb:10.8` image declares `/var/lib/mysql` as a volume (`docker image inspect`). So the teardown must use `-v`.

**Commands - FOR THE PRODUCT OWNER TO APPROVE. Not run by me.** One shell session, so the generated password lives in a variable and never in a file (lesson 21).

```bash
# 1. Create (one script, one shell). Image already local; nothing is pulled.
set -e
N=alv585
W=/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents
IMG=ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf
DBPW=$(openssl rand -hex 16)
docker network create ${N}net
docker run -d --name ${N}-db --network ${N}net -e MYSQL_ROOT_PASSWORD="$DBPW" mariadb:10.8 \
  --character-set-server=utf8mb4 --collation-server=utf8mb4_unicode_ci --skip-character-set-client-handshake
docker run -d --name ${N}-redis --network ${N}net redis:alpine
docker run -d --name ${N}-bench --network ${N}net -v ${N}-sites:/home/frappe/frappe-bench/sites \
  -v "$W/alvoraa_portal:/home/frappe/frappe-bench/apps/alvoraa_portal" \
  -v "$W/alvoraa_goals:/home/frappe/frappe-bench/apps/alvoraa_goals" \
  -v "$W/hrms:/home/frappe/frappe-bench/apps/hrms" \
  "$IMG" bash -lc "sleep infinity"
# then the recipe's bench set-config (db_host ${N}-db, three redis hosts ${N}-redis),
# bench new-site, allow_tests true, throttle_user_limit 1000 - as in the
# shared-bench-cannot-test-a-branch note. Read the site back with: ls sites/ (lesson 19).

# 2. Print what it really is, into the proof record
docker exec ${N}-bench python -c "import frappe; print(frappe.__version__)"      # expect 16.35.0
docker exec ${N}-bench grep -c "ALVORAA PATCH 078" /home/frappe/frappe-bench/apps/frappe/frappe/core/doctype/file/file.py   # expect 3

# 3. Stop the moment Stage 0 is green (keeps site and data; docker start brings it back)
docker stop ${N}-bench ${N}-db ${N}-redis

# 4. Tear down when the slice is on dev and CI is green
docker rm -f -v ${N}-bench ${N}-db ${N}-redis
docker volume rm ${N}-sites
docker network rm ${N}net
docker ps -a --format '{{.Names}}' | grep ${N} ; docker volume ls -q | grep ${N} ; docker network ls -q --format '{{.Name}}' | grep ${N}   # expect nothing
```

**Read the teardown back.** An empty grep is not proof that something is gone: run `docker ps -a` and `docker volume ls` before the teardown and see the names, so the empty result afterwards means something. **Run one stack, one test run at a time** (two runs on one site deadlock; `parallel-work.md` line 152).

### 3. The copy mechanism: is the engineer's proof enough?

**My answer: it proves the mechanism. It does not prove the release. Add three assertions, and treat the read-back on real files as the second half of the proof.**

**What I read that agrees with the engineer (all on the 16.35.0 image).**
- `save_file` computes `content_hash = get_content_hash(self._content)` on every path (`:840`), then looks for **any** private `File` with the same hash (`:843-850`; **no filter on who or what it is attached to**). If one exists and its file is on disk, the new row **reuses that row's address and writes no bytes** (`:851-860`). Otherwise it writes its own file (`:861-872`).
- `_delete_file_on_disk` (`:622-637`) deletes bytes only when no other row holds the same hash. **So the invite's 45-day delete keeps the bytes as long as the copy's row holds the hash.** A `content=` insert always sets one.
- The two unsafe shapes are exactly the two he named: an empty hash, and `ignore_duplicate_entry_error`.

**What the proof must also assert (OPS-39).**
1. **Both lanes, by name.** Lane 1: the bytes already exist, so the copy shares the invite's address; delete the invite; assert the copy's bytes are on disk and equal. Lane 2: no match (the invite row has a NULL hash, or the bytes differ after EXIF strip); the copy writes its own file with a different address; assert that, and that it has its own `file_url`. A proof that only meets lane 1 says nothing about lane 2.
2. **The invite's file is still there after the copy.** The copy must not move or rename anything. Assert the invite's row and bytes after `link_the_employee`, before the delete.
3. **A file whose bytes are missing on disk at copy time.** The read fails; the file reports "Could not copy"; **no copy row is left with an empty hash**; the link still completes. Assert the count of `File` rows for that file did not grow.
4. **The delete path is the production one.** Use `delete_the_documents`, which reaches `frappe.delete_doc("File", ..., delete_permanently=True)` (the engineer read it at `alvoraa_joiner_submission.py:249`; I did not re-read that file). Do not shortcut to `File.delete()`.
5. **Break it and watch it fail** (the engineer already has this: NULL the hash, before the delete, after a commit).

**The result is evidence on made-up files.** What can still go wrong on real files, and this is why OPS-28 stays: an old invite file with no hash (lane 2 covers it), an invite file whose bytes are not on disk (assertion 3 covers it), a file the 16.35.0 image reads differently from CI's bench (the Stage 0 run covers it). **Not covered by any test: a real DTC invite file with some history we have not seen.** Only the read-back on the real file covers that.

**What I would watch in production after Part A runs, the same day and the morning after (OPS-47).** All read-only counts, run for the product owner with approval:
- Copies with an empty `content_hash`: **expect 0.**
- Copies whose file is not on disk: **expect 0.** (Count them all; the volume is a handful at DTC.)
- Copies with an `attached_to_doctype`, a public flag (`is_private = 0`), or an owner other than `Administrator`: **expect 0 each.** Names of these fields are read from `file.py` (`attached_to_doctype`, `is_private`, `owner`, `content_hash`); the copy's name prefix `empdoc-` is **the engineer's proposal and does not exist yet.**
- Free disk, `docker top` of every worker, `rq:workers` (lesson 15), and every app container on the same image tag (lesson 2).
- **After the first nightly run that follows a hold lift:** the one log line the 45-day pass writes, and the copy count again. That is the only moment the invite's bytes go.
- **One real copy opened through the HR reader**, and its size compared with the original.

### 4. The new finding: HR User can fetch the bytes by address

**Proven, three parts.**
- `find_file_by_url` (read in `hrlocal-bench`, `file/utils.py:451-462`; the engineer says identical on 16.35.0, and the 16.35.0 `is_downloadable` is `has_permission(self, "read")`, read in the image `file.py:914-915`) returns the first of all rows with that address that the caller may read.
- `alvoraa_joiner_submission.json` gives `HR User` read at permlevel 0 and 2 (printed by a script I ran). So the invite's File row is readable by HR User.
- In lane 1 the copy and the invite share one address (`save_file` above). **In lane 2 they do not**, and then HR User is refused from day one.

**Verdict: Part A can ship before this is closed.** Reasons: (a) HR User can open these bytes today, so the copy adds no new reader; (b) the portal refuses HR User already (the engineer: `_require_hr`); (c) the window closes by itself when the invite's files go.

**Two things the engineer's text does not say, and the release notes must.**
1. **"Up to 45 days" is wrong for the three DTC invites.** They are on a legal hold. A hold keeps the invite's File rows, so **for them the address stays open to HR User until the hold is lifted.** That is the same moment the invite's bytes become deletable, so the window and the hold close together (OPS-28 order).
2. **No log can show who opened it.** The address route writes no access-log row (SEC-10 and the engineer's section 5 already record this). So **I cannot offer a monitor for "who".** The only monitor is time: after the invite's clock, the count of invite-attached files for hired invites, minus holds, should be 0.

**Say so on the card.** Any wording that says HR User "cannot open" a copy must say "in the portal" (the engineer already has this). **Not checked:** how many people at DTC hold `HR User` without `HR Manager`. It is on the read-only list (OPS-44).

### 5. The `has_permission` hook on `File`

**What it costs.** Frappe already registers one for `File`: `frappe/hooks.py:147` maps `File` to `frappe.core.doctype.file.file.has_permission`. Ours is a second entry. `has_controller_permissions` (`permissions.py:483-500`, read in the image) runs every entry, newest first, and **stops at the first one that returns something falsy.** So the cost is one extra Python function call on every `File` permission check that goes through `frappe.has_permission` on a document. **Not measured.** `[ASSUMPTION]` microseconds. The engineer's design makes the common case a string compare, and I agree. **Measure it at Stage 0:** time 1,000 `frappe.has_permission("File", "read", doc=...)` calls with and without the hook, and write the two numbers down. The NFR it could touch is "whitelisted call p95 under 500 ms" (`nfr-budget.md`, as the spec quotes it).

**The trap, proven by reading `permissions.py:494-500`:** `if not controller_permission: return bool(controller_permission)`. A function that falls off the end returns `None`, and **`None` is a refusal.** So a hook written as "if delete and referenced: return False" with no `return True` at the bottom **refuses every file operation by every user on the site.** Rule one.

**Would I do it differently? No. The hook is the cheapest correct rung.** The rungs below it I rejected: a Custom DocPerm removing `delete` from role `All` on `File` changes every app's behaviour and every Desk attachment on every tenant; `on_trash` fires after the bytes are deleted (`file.py:254-262`, read in the image: `_delete_file_on_disk()` runs on line 259, before any hook); a `doc_events` hook would also stop the system's own deletes (the joiner purge). A permission hook skips `ignore_permissions` and `force` deletes, which is what we want.

**Three rules (OPS-41).**
1. **Test the `ptype` first, and return `True` explicitly** for everything that is not `delete`. No database read for any other right.
2. **Use the `user` argument the hook is given, not `frappe.session.user`.**
3. **Do not wrap the delete branch in a broad `try/except` that returns `True`.** A failure on delete should refuse, not allow.
And: the child-table query (`Employee Document` rows whose `attachment` equals the address) has no index on that column as far as I know (**not checked**); it runs only on `delete`, which is rare, against about 1,000 rows at DTC (the lead's figure, not re-queried). That is fine.

**Smoke after the deploy that carries it (the thing the hook must not break):** as an ordinary employee, upload a profile photo; attach and then remove a **non-checklist** file on her own record in Desk (the legacy door stays as it is, by decision DEC-22); as HR, open a copy through the portal. Three actions, ten minutes, and they catch the "returns None" fault at once.

### 6. Rollout and CI, on the engineer's sequence

**What changes now that the engineer has sequenced it as he did.** My §3 stages hold. Three things move:
1. **Part A is bigger than my §3 described.** It now carries three things beyond the copy: the `File` delete hook, the `zip_files` block (two names) and the D12 server rule. The hook is the one change that touches every app's files. **It ships with A in one push** (CLAUDE.md memory: separate pushes cancel each other's deploys), with the smoke above as its gate. Until Part D, the old upload path (`upload_file`, then `attach_my_document`) stays; **the "refused upload still leaves bytes" fault is still live between A and D.** Same as today; not worse.
2. **Stage 0 now has an exit condition:** all twelve refusals green on the 16.35.0 image, then the same tests green in CI. If the door fails the engineer stops and asks (his section 15, item 1). I agree. The fallback is a new DocType and I would not build it without the product owner's word.
3. **Part B can be built locally before it may ship** (D14, the engineer's stage table). So **nothing in B or the wording gates (W1-W15, the named compliance owner) is a DevOps release condition.** They are the product owner's. I record only that **B's `Alvoraa Photo Access Log` source options and D's `Employee Document` fields each need `bench migrate`** (two JSON edits, additive). **Rollback of an additive column is "redeploy the previous tag, migrations off"** (`DEPLOYMENT_RUNBOOK.md:851`, 7 minutes measured on 22 September; **inferred** that the old code ignores an extra column and an extra Select option).

**Per stage - what to check, and the rollback (full commands go in §5).**

| Stage | Watch after | Rollback | What rollback does not undo |
|---|---|---|---|
| 0 | proof record names image tag, id, version, patch count | tear down the stack | n/a |
| A | OPS-47 counts; File smoke (section 5); `zip_files` refused by both names over HTTP | previous tag, migrations off (~7 min) | copies already made stay (only adds). The hook goes, so employees can again delete files on their own record: **today's state, not worse** |
| 1b | each hold read back before it is lifted (OPS-28 as amended, OPS-40) | **none for deleted bytes** | everything. Lifting a hold is one-way |
| D | files per employee, bytes added a day, 429s; first 03:00 run's one log line; Email Queue if the chase is on | previous tag | uploaded files stay |
| B | `Version` rows carry key, count, wording version; access-log row growth | un-tick | what a person already saw |
| C | the one log line says a number | switch off | n/a |

**CI gates that must pass.** All exist; **I name them so none is dropped.**
1. `scripts/check_app_integrity.py` (`ci.yml:115` and `:674`): no Frappe or ERPNext doctype redefined. Run once locally with a bench before the first commit (lesson 7).
2. `scripts/check_version_pins.py`: printed `OK` for me today. The change touches none of the pins; it must still be OK.
3. The patch check `scripts/patch_frappe_binary_file_content.py --check` (`ci.yml:614`): CI fails loud if the patch no longer applies.
4. The six `alvoraa_portal` test shards (`ci_test_part.py`). A new test file counts as the median file (`ci.yml:690-692`) and needs no edit. **The door test over HTTP runs in-process** with werkzeug, the pattern of `test_joining_csrf_343.py`. It does not need `bench serve`; only the separate payroll job starts a server (`ci.yml:735`).
5. **Two tests to name on purpose so a bad merge cannot drop them:** one that reads `frappe.get_hooks("has_permission")["File"]` and asserts **both** Frappe's entry and ours are present; one that calls `zip_files` under both names. Both are in the engineer's table already; I only ask that they stay.
6. **No new gate is recommended.** No nginx change, so `check_nginx_parses.sh` is not triggered (lesson 13).

**Pinning.** Nothing new. Frappe, ERPNext and the patch are pinned and checked (section 1). **Not a new dependency:** the engineer adds no package, container, queue, volume or third-party app. I checked his sections 7 and 10: none is named.

### New OPS rows

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-38** | **Run Stage 0 on a private stack built from the 16.35.0 image, not on `hrlocal-bench`.** Use the commands in section 2. Record the image tag, id, `__version__` and the patch count in the proof. Stop the containers when green; tear down with `rm -f -v`. | `hrlocal-bench` runs Frappe 16.33.1 from the shared checkout, not this branch (read its mounts). | A green result that tested other code. | **P1** | |
| **OPS-39** | **Widen the OPS-1 proof** to both lanes (shared address; own bytes), the invite's file still present after the copy, and a source file missing on disk. Delete through `delete_the_documents`. Break-it as the engineer has. | `save_file` has two outcomes (read in the image, `:843-872`). | A proof that covers half the mechanism. | **P1** | |
| **OPS-40** | **Amend OPS-28 step 2.** Read-back is: the copy's `content_hash` is **not empty**, its file is **on disk**, its bytes read with `get_content(encodings=[])` are **a valid file of the right type and about the right size**, and a person has **seen it open**. **Equality of hash is checked only if the invite's file had no EXIF.** | A copy may carry a different hash and still be right. | A correct copy refused, or worse, a wrong one passed on a rule that cannot be met. | **P1** (one-way step) | |
| **OPS-41** | **The `File` hook:** (1) test `ptype` first and **`return True` explicitly**; (2) use the `user` argument; (3) no broad `except` that allows. Add the two-entry hook test and the three-action smoke after deploy. Measure the hook's cost at Stage 0. | `permissions.py:494-500`: a `None` return refuses. | Every file operation by every user refused, site-wide. | **P1** | |
| **OPS-42** | **Ship Part A before the HR User address window closes, and say so.** For the three held DTC invites the window lasts until the hold is lifted. No monitor can show who opens by address. | The window is not new; a copy adds no reader. | Release notes that promise more than is true. | P2 | |
| **OPS-43** | **Remove "`bench build` for `portal.js`" from the plan** (engineer's section 15, item 5). Assets ship in the image; the deploy copies them. After the deploy, compare `assets.json` in the sites volume with the image's. | `frappe-conventions.md:162-176`: it makes nginx 404 every asset. | Every portal offline. | **P1** | |
| **OPS-44** | **Add to the product owner's read-only look at DTC (the engineer's Q6):** the System Settings values `strip_exif_metadata_from_uploaded_images`, `allowed_file_extensions` and `max_file_size`, and the count of users who hold `HR User` without `HR Manager`. | The Stage 0 site has defaults; DTC may not. The first changes whether a phone photo keeps GPS tags (engineer's section 15, item 9); the second can refuse our `.jpg`/`.png`/`.pdf` copy name; the third caps the copy. | Surprises in production that the proof could not show. | P2 | |
| **OPS-45** | **FYI: no image, Compose, nginx, Dockerfile, queue, worker, volume or dependency change.** The only runtime additions are a `has_permission` entry, two `override_whitelisted_methods` entries, one cron line (`0 9 * * *`, built **off**), two JSON edits needing `bench migrate`, and a sixth step in the daily housekeeping. | His sections 7, 8 and 10. | n/a | FYI | |
| **OPS-46** | **Do not add cleanup code for a failed copy.** A savepoint rollback does not run rollback watchers (`database.py:1219-1224`, Frappe's own docstring, read in the image), so a failure after the bytes were written leaves an unreferenced file in `private/files`. Rare. **A cleanup that deletes by path could delete the invite's bytes in lane 1**, where both rows share one address. Count such files on dev after a week instead. | The risk of the cleanup is bigger than the risk it removes. | A data-loss path added to prevent a small orphan. | P3 | |
| **OPS-47** | **After Part A runs on dev, then main: the read-only counts in section 3.** Expect 0 for empty hash, missing on disk, parented, public and wrong owner. Run them again the morning after the first nightly pass that follows a hold lift. | The one way these copies fail is silently. | A lost document found years later. | **P1** for the release | |

### Questions I need answered (smallest set)

1. **Product owner: do you approve the private stack and the commands in section 2?** Default: Stage 0 waits.
2. **Product owner: do you approve OPS-44's read-only look at DTC, together with the engineer's Q6?** Default: release waits.
3. **Engineer: do you accept OPS-43 (no `bench build`) and OPS-41 (explicit `return True`)?** Default: I treat both as conditions of §5 readiness.

### Subtract pass (§4)

Removed from my first draft: a proposed "pre-flight script" for the OPS-47 counts (the engineer can give the exact lines in the release notes; a script is a new file to maintain), a cleanup job for orphan bytes (OPS-46), a request for a timing budget for the hire-time copy on a Mac (a Docker-on-Mac number is not a production number; measure on dev when the product owner allows), and a recommendation to add a version-assertion test to the door test (CI's patch `--check` already does it). Kept: the amended OPS-28, the hook rules, the `bench build` correction and the teardown with `-v`, each argued above.

### Left behind

**On this Mac:** nothing running, nothing created. I ran `docker run --rm` of the image `alvoraa-app:dev-52f54cf` six times to read Frappe source (each removed on exit), `docker exec` reads on `hrlocal-bench`, `docker inspect` on `hrlocal-bench`, `alv596-bench` and `mariadb:10.8`, `docker images/ps/stats/system df/volume ls/network ls`, `df`, `lsof`, and `python3 scripts/check_version_pins.py`. **I also ran two read-only git commands in the shared checkout `/Users/mac/hr-app` (`git log -1`, `git rev-parse --abbrev-ref HEAD`) to learn its branch; I read no file there and changed nothing.** The only file I changed is this one. No secret read; I did not open `deploy/server.env`. Production and dev not touched.

---

## §5 Release readiness - 8 December 2026

**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`, **HEAD `34b6e71e500cbf903a21933503604b49fdf6962c`** (printed by `git rev-parse HEAD`). Diff base `0d420080` (the merge base with `origin/dev`, printed by `git merge-base`). I ran nothing in `alv585-bench` or any container. No production or dev read. **Labels:** **proven** = I read the line or ran the command named. **inferred** = follows from something proven. **not checked** = I did not look. Numbering continues from OPS-47. Every Decision cell is blank for the product owner. **I did not run any command in the plan below; all of it is quoted, for the product owner to approve.**

### Read this first

1. **The release is not ready to call green, P1.** `04-test-report.md` at HEAD still contains the literal placeholder `FULL_SUITE_LINE` where the full-suite and DOM-runner result belongs, and its verdict line says FAIL at `9ba7b306`. **Proven** (read at HEAD). Later commits (D28, D29, D31) may have fixed the red items; I have seen no newer verdict. I will not call the plan ready until the test engineer records a full-suite result at the SHA that is pushed.
2. **A push is a deploy.** `.github/workflows/deploy.yml` lines 148-159 map a finished build of `dev` to the dev stack and of `main` to **production**, with `migrate=true`. **Proven.** So "approve the push to dev" means "approve a dev migration and a restart of the shared nginx". "Push to main" means a production deploy with a migration. Whether the `production` GitHub environment has any approval prompt: **not checked** (lesson 18: on a private repository it probably does not). Treat the product owner's word as the only gate.
3. **The migration is three changes, not one.** Details below. The `reason` column is the one you named; the other two are on `Employee Document`.
4. **The branch is 51 commits behind `origin/dev`** (`git log HEAD..origin/dev`, after `git fetch`, 8 Dec). **Six files are touched on both sides**: `joiner_public.py`, `panels.css`, `ess/portal.js`, `www/joining.html`, `hrms/.../alvoraa_org_structure/settings.py`, `scripts/run_dom_tests.js` (from `comm -12` of the two file lists). `portal.js` is where this slice changed 610 lines. **Rebase first, say aloud which commits came in, then re-run the suites** on the rebased SHA. Tests proven at `9ba7b306` are not proof for a rebased tree.
5. **The migration dry run is NOT RUN.** See below. I will not substitute a guess.

### What `bench migrate` actually does here (proven from the doctype JSON diffs, `git diff 0d420080 HEAD`)

| Doctype (app) | Change | What the database does | Risk |
|---|---|---|---|
| `Alvoraa Photo Access Log` (`alvoraa_portal`) | new field `reason`, **Small Text**, read-only | adds one nullable text column to `tabAlvoraa Photo Access Log` | one `ALTER TABLE` on a table that gets one row per viewer per record per day. **Row count at DTC: not checked.** |
| same | `source` Select options gain "Employee document removed" and "Private detail" | **nothing in the database**: a Select is a plain varchar, the options are checked in Frappe, not by MariaDB | none |
| `Employee Document` (`hrms`, a **child table**, `istable: 1`) | two new hidden, read-only fields: `earlier_copies` (**Long Text**) and `last_chased_on` (**Date**) | adds a longtext and a date column to `tabEmployee Document` | one `ALTER TABLE`. Row count at DTC: **not checked** (one row per employee per document type; the checklist is on every Employee) |
| scheduler | new cron `0 9 * * *` -> `chase_documents` (`hrms/hrms/hooks.py`) | migrate syncs a new `Scheduled Job Type` row | none while the switch is off (below) |

- **Inference:** MariaDB 10.8 is pinned in `deploy/compose/docker-compose.app.yml` (`image: mariadb:10.8`, proven). Adding a nullable column at the end of an InnoDB table is an instant change from 10.3 onward, so I expect no long lock. **I did not test it. Not checked.**
- **No patch** (`patches.txt`) and no fixture is in the diff (`git diff --name-only 0d420080 HEAD | grep -i patch` printed nothing; **proven**). So no data is rewritten by migrate.
- **Where it has run:** only on fresh sites on the private stack `alv585-*` (test report: "the browser site lacks the new field and I did not migrate it"). **It has never run on a copy of DTC data, or on dev.** That is the gap.
- **The dry run: NOT RUN.** What it would take: `REHEARSAL.md` says a throwaway stack (`COMPOSE_PROJECT_NAME=rehearsal`, site `rehearsal.alvoraa.co`, no nginx) restored from a **copy of DTC's database**. That needs (a) a backup file from the server, which is the product owner's go (it moves personal data off the server), and (b) a stack that is not the one running the test suite now. Cheaper stand-in the product owner can allow: after the **dev** deploy, read back the three columns on dev (below). Dev is a real migrate on real dev data, though **not DTC's volume**.

### The restart: what is needed and in what order

- **Why a restart matters (proven):** the new `File` `has_permission` entry, the `Alvoraa Photo Access Log` entry and the two `zip_files` overrides are in `alvoraa_portal/hooks.py`; `hrms/hooks.py` carries the new cron. Hooks are read when a process starts. A running gunicorn or worker holds the old list.
- **In this pipeline the restart is the deploy itself (proven):** `docker compose ... up -d --remove-orphans` recreates every service on the new image. The services are `backend`, `socketio`, `scheduler`, `worker-default`, `worker-long` (and `configurator`, which exits) - read from the service names in `docker-compose.app.yml`. All share one image, so **all five new processes start with the new hooks**. Then `bench --site all migrate`, then `bench --site all clear-cache`, then `compose-nginx-1` is restarted (lesson 4).
- **Order that matters, and it is already the deploy's order:** (1) swap containers, (2) maintenance on, (3) migrate, (4) clear-cache, (5) maintenance off, (6) restart nginx. Clear-cache after migrate drops any cached copy of the hook list in Redis. **Inference:** I did not read Frappe's hook cache this session; the maintenance window covers the gap.
- **When a separate restart IS needed:** only if someone copies files into a running container (`docker cp`) instead of deploying an image. **Do not do that for this slice.** A copied hooks file plus `clear-cache` leaves old gunicorn workers holding the old hooks, and the cross-company read stays open.
- **Prove it landed, three ways (lesson, `deploy-pipeline-traps.md`), per stack, after the deploy:**
  1. Pin file: `cat deploy/compose/.image.dev.env` (dev) or `.image.env` (production) names the new tag.
  2. Container: every service in the project reports that same image tag, and `docker top` shows the process alive (not `docker ps` alone, lesson 15).
  3. The file itself: grep the new line inside the running backend (for example `notice_has_permission` in `alvoraa_portal/hooks.py` - **path inferred from the bench layout, confirm it**), **and compare `assets.json` in the sites volume against the image's** (the volume hides the image's assets). I changed `portal.js`, `panels.css` and two other front-end files, so this is where a silent miss would show.
  4. **Behaviour, not files:** as an HR Manager of one company, open the other company's access-log row by name (`/api/resource/Alvoraa Photo Access Log/<name>`). Expect a refusal. This is the one hole the restart closes. It needs a second company on the stack; **DTC has several companies per memory notes, but I did not check that dev has two**. If dev has one company, say so and rely on proofs 1 to 3.

### Rollout, one stage per approval (all commands: FOR THE PRODUCT OWNER TO APPROVE)

| Stage | What | Command (quoted, not run) | Exit check | If it goes wrong |
|---|---|---|---|---|
| **0. Local** | done on the private stack `alv585-*`, Frappe **16.35.0** (matches `ARG FRAPPE_TAG=v16.35.0`, `deploy/Dockerfile` line 50, **proven**). The shared `hrlocal-bench` runs 16.33.1 and mounts a stale checkout: **its result is not evidence** | none | full suite and DOM runner recorded at the SHA to push | stay local |
| **1. Rebase** | bring in the 51 commits, re-test | `git fetch origin dev && git rebase origin/dev` (in the worktree) | name the commits that came in; resolve the six overlapping files; full suite at the new SHA | abort the rebase (`git rebase --abort`) |
| **2. Dev** | push, which builds and deploys | `git push origin alv585-employee-documents:dev` **(approve: starts a build, then a dev deploy with `migrate=true`, and restarts the shared nginx, about 2 s for production too)**. Note lesson 14: the automatic Deploy runs the workflow file from `main`. To exercise `dev`'s copy: `gh workflow run Deploy --ref dev ...` | pin, containers, file, `assets.json` (above); `bench --site dev.alvoraa.co execute frappe.db.has_column --args '["Alvoraa Photo Access Log","reason"]'` and the same for `Employee Document` `earlier_copies` and `last_chased_on` **(quoted, not run; capture stdout and stderr, lesson 8)** | redeploy the previous dev tag, migrations off |
| **3. Product owner tests on dev** | HR removes a document with a reason; manager sees none; employee sheet; hire dialog | the test report's H1 and H2 | her written pass | as above |
| **4. Main** | only after she says so, in the night window per memory | `git push origin <SHA>:main` **(approve separately: production deploy, migrate, backup first)** | same four proofs against `compose-*` and `.image.env` | rollback below |

**Before the main push, write down the tag production runs now** (`cat deploy/compose/.image.env` on the server - read-only, the product owner's go). It is the rollback target, and it must exist where it will be pulled from.

**What the deploy already does for safety (proven in `deploy.yml`):** a disk gate before the image pull (lines 280-284: needs about 25 GB free), a full `bench --site all backup --with-files` before any container change (line 312), an offsite sync only if `BACKUP_BUCKET` is set (lines 326-332; whether it is set at DTC: **not checked**, OPS-23), maintenance mode around the migrate, a keep-the-last-two-prod-tags image clean-up.

### Rollback, and what cannot be undone

**Code and schema (reversible in about 7 minutes):** redeploy the previous tag with migrations off, from the `main` copy of the workflow: `gh workflow run Deploy --ref main -f environment=production -f image_tag=prod-<previous> -f run_migrations=false` **(for the product owner to approve; quoted, not run)**. Prior measurement: 7 min 09 s on production, 6 min 54 s on dev, from run logs on 22 Sep (lesson 22). **I did not re-measure.** The previous tag is kept on the server by the clean-up (it keeps the last two `prod-` tags, proven) and is in the `alvoraa-app` package; **confirm it is there before the push, not during an incident.**
- The three new columns stay. **Inference:** old code ignores columns it does not name, so they are harmless. The two `source` options stay too.
- The `File` delete veto, the access-log scope hook and the `zip_files` block **go away with the image**. Employees can again delete a file they own (the position before this slice); the cross-company read of the access log reopens; bulk zip reopens. Say so to the product owner before choosing rollback over a forward fix.
- The 09:00 cron line goes with the image; the stale `Scheduled Job Type` row is left and finds no code to call. **Inference; check the Scheduled Job Log for an error line after a rollback.**

**What is not reversible, and no rollback brings back:**
1. **File bytes.** Frappe deletes the bytes at once when a `File` row is deleted. HR removing a copy (`remove_employee_document`) and the invite's 45-day job both do this. The backup is the only source, and a restore also brings back everything deleted since (lesson: OPS-24, re-run the erase jobs after any restore).
2. **Lifting a legal hold** on one of the three DTC invites. Untick means deletion that night (OPS-28).
3. **Mail sent** if the daily chase is ever switched on.
4. **Rows written about people:** removal reasons, `Version` rows, `Comment` rows, and access-log rows. They are evidence and stay (OPS-6). The files made at hire stay too.
5. **A restore of the database** to the pre-deploy backup loses every change since. Use it only for corruption, never for a mistaken permission.

### What to watch after deploying (numbers from `.claude/context/nfr-budget.md`, read today)

| Watch | Budget | Measured so far (test report, `browser_site`, 1,000 active employees, 93 HR Manager readers, private stack, at `9ba7b306`) | After deploy, on dev, then production |
|---|---|---|---|
| Core HR/manager page, p95 | **<= 1.5 s** | `position_reach`: **0.8 to 1.2 s cold, 14 queries** (was 2.23 s and about 365); warm 0.03 to 0.05 s | open the Positions card as HR Manager, three times |
| Whitelisted API call, p95 | **<= 500 ms** | cold first call **over** (above); warm well under | time 20 warm calls; read the p95 |
| Employee surface on 3G, p95 | **<= 2.5 s** | the Positions warning: **0.04 s, about 18 queries, warm**. No 3G run of the new employee card or sheet; the 390 px real-page check is **not done** (implementation notes, test report) | one phone, throttled, the My profile page |
| Query count | the same for 20 people as for 1,000 | 14 and 18, asserted by the engineer's and tester's perf tests | no extra check |
| Workers alive | all registered, heartbeats fresh | `scripts/check_workers.sh` is a deploy gate (proven) | run it by hand after the deploy; `docker top`, not `docker ps` alone |
| 03:00 expiry run and the nightly joiner line (`joiner retention: {...}`) | counts that make sense | first sight needed | read the log line the morning after (OPS-47) |
| 09:00 `chase_documents` | does nothing while off | code returns `{"skipped": ...}` when the switch is not `1` (read at `employee_documents.py:400-401`, **proven**) | `Scheduled Job Log` shows a Complete row after 09:00; **no** mail sent |
| Disk | gate: 25 GB free before a deploy | n/a | `df -h /` after (the deploy prints it) |

**Is the cold first call acceptable? My view: yes, as a recorded trade-off, P4, and it is the product owner's to accept, not mine.** Reasons: (a) the budget is a **p95**, and the slow call is the first one in a fresh process; the backend runs `--workers 4` (`docker-compose.app.yml` line 262), so at most about four slow calls per deploy, before the day's thousands of warm ones (**inference**). (b) The tester shows the cost is process start-up, not the query: with every reader's cache cleared the call took 0.05 s (**measured by the test engineer, not by me**). (c) 1.2 s is inside the 1.5 s page budget. **What would make it a measured pass instead of an argument:** 20 warm calls on dev after the deploy, p95 read from them. **What I do not recommend:** a warm-up job or a cache. It would be a new moving part to save four slow calls a deploy. Also **not controlled:** another stack was running on the same Docker machine during the timing, and DTC's reader count is unknown (the code caps the per-reader count at 100 readers, so the worst case is bounded).

### ALV-613: orphaned `empdoc-` bytes

- **What it is (proven by the test engineer; code constant `COPY_PREFIX = "empdoc-"` at `employee_documents.py:26`, read by me):** a hire copy whose row was removed, or one made on the "already there" path, can leave bytes on disk with no `File` row. **Nothing in the repo removes them** (I searched `ALV-613` and `empdoc-`: only tests, the test report and the constant).
- **Why it is more than storage:** the 5-year retention job works from `File` rows. **It cannot see a file that has no row.** An orphan can be an identity document held past its clock. **Inference.**
- **Storage cost:** unmeasured. `--with-files` backups (deploy line 312) copy every orphan into every retained backup. **Estimate only:** if 100 orphans of 3 MB (my OPS-17 assumption) existed, that is 300 MB per backup copy. The expected number is small, because they come from a failed delete after commit or a rare path. **Real count at DTC: unknown.**
- **Step that covers it until the ticket is done (recommend, OPS-53):** a read-only count, before the first dev deploy and after each release that touches documents, on each stack: file count on disk versus `File` rows. Disk: `docker exec <backend> bash -c 'ls -1 sites/<site>/private/files | grep -c "^empdoc-"'` (**site and container names to be read off that stack first; path inferred; not run**). Rows: `bench --site <site> execute frappe.db.count --args '["File", {"file_name": ["like", "empdoc-%"]}]'`. **Different numbers mean orphans** (a rename on a name clash can add a suffix, so list the names before deciding anything). **Never delete by script on a guess: deletion is one-way (item 1 above).** Delete only after the product owner reads the list. This is the same drill as test report H3.
- **Disagreement, small:** the test report treats ALV-613 as "not fixed by this slice". I agree it does not block, **but** the D1 trade-off (delete after commit, so orphans rather than rows pointing at missing files) was chosen by the engineer. I agree with the choice: a missing file behind a row breaks a screen; an orphan breaks nothing a user sees. It only needs the sweep above.

### The two things we owe DTC regardless

- **File limits (not verified by me).** The values `max_file_size = 0` (so Frappe's 25 MB fallback applies) and `allowed_file_extensions` empty (Frappe's default list applies; strip-EXIF is on) are the **coordinator's read-only read of `dtc.alvoraa.co` on 7 December, recorded in `00-decisions.md`** ("The D17 counts"). **I did not query DTC myself.** The prod wall and D17's own scope make that a read for the product owner to allow; I could not check it. My own earlier read (§3, OPS-13) of Frappe's fallback is from the image on 7 Dec, not re-read today. **This slice's own upload endpoint caps at 5 MB and JPEG, PNG or PDF whatever the site setting says**, so the gap closes for employee uploads and stays open for every other attachment. Smallest fix: two System Settings values. It is **not** part of this release (OPS-13, Consider).
- **The email typo.** `docs/slices/083-ess-notifications/08-dtc-counts.md` (line 63 and 73, read) records `rama.pandey@dtc.avoraa.co`, "missing the `l`", with 96 unread notifications; the live domain is `alvoraa.co`. `00-decisions.md` names the same person as the **only** HR User without HR Manager (D17 table). **Inference:** one account, same person; I did not read the User record. If it is a typo, she gets no mail from this slice's HR notices or any other. Her bell still works. **Fix: correct the address in the User record - one data change on DTC, for the product owner to approve.** It matters more once the Brevo mail switch is on.

### DTC post-release steps for this slice (in order; each one the product owner's go, none run)

1. After the dev deploy and again after main: the **OPS-47 read-only counts** (empty hash, missing on disk, parented, public, wrong owner - expect 0 each), and the ALV-613 count above.
2. **Do not lift any of the three holds until step 3 is done for that invite.** Three invites, 13 files (`00-decisions.md`, D17 table). Read back each copy (OPS-28 as amended by OPS-40). **The HR User and HR Manager address window (finding 1 in the implementation notes) stays open on those three until their holds are lifted.**
3. Lift **one** hold; next morning re-run the counts; then the next. Any invite that holds an Aadhaar waits for counsel's written confirmation (OPS-29, D6).
4. **The daily chase stays off.** Do not set `alvoraa_document_chase_on` to 1 until a count-only look at the numbers (OPS-33) and the cap question (OPS-37) is answered. No cap was built: I grepped `chase_started_on` and a cap in `employee_documents.py` and found nothing.
5. **H5 / AC-37:** the read-only look at who holds `export` on `Employee` at DTC is **not done**. A dated note belongs in this folder before sign-off.
6. **Set a review date on each hold** (OPS-30). No date exists today.

### OPS recommendations from §3 and §4 still waiting for a decision (every Decision cell is blank)

| ID | Ask, in plain words | Why it matters now | Level |
|---|---|---|---|
| **OPS-23** (=OPS-4) | Find out DTC's backup retention, whether `BACKUP_BUCKET` is set, whether anything rotates backups | the joining-form promise "deleted after N years" is false while a backup holds the file. **Not answered anywhere in the repo or decisions** | **P2 for release, P1 for the notice** |
| **OPS-26** | Read who holds `export` on Employee and `File` at DTC | not done (H5) | P2 |
| **OPS-28, 29, 30** | Lift holds one at a time, only after read-back; Aadhaar ones wait for counsel; put a review date on each | one-way | P1 |
| **OPS-33, 37** | Chase: count first; decide a cap. D13 says daily with no stop; 213,000 mails a year at 585 people for dead documents is the no-cap worst case (§3 addendum, **estimate**) | needed before the switch, not before release | P2 |
| **OPS-10** | Check `Log Settings` on each stack does not purge the `Version` rows that hold the setting audit trail | never checked on any stack | P2 |
| **OPS-18, 19, 22** | Employee-side legal hold and the delete switches | **moot for this release**: D18 dropped the delete branch. They return the day the delete branch is built | P3, parked |
| **OPS-24** | After any restore, re-run the erase jobs | write into the runbook | P2 |

### New rows for this stage

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| **OPS-48** | **Do not call the release ready until `04-test-report.md` carries a full-suite and DOM-runner result at the SHA to be pushed.** | the file still holds `FULL_SUITE_LINE` | an untested tree reaches dev | **P1** | |
| **OPS-49** | **Rebase on `origin/dev` (51 commits, six shared files incl. `portal.js`), then re-test. Say which commits came in.** | tests proven at `9ba7b306` do not cover the merged tree | a conflict resolved wrongly in a 610-line file | **P1** | |
| **OPS-50** | **Dry run on a copy of DTC data: not run. Accept dev's migrate as the stand-in, or give the go for a `REHEARSAL.md` copy.** | three column changes, never run on real data | a long lock on a large `Employee Document` or access-log table, in maintenance mode, in the night window | P2 | |
| **OPS-51** | **Read back all three columns on dev and on production after the migrate, with stdout and stderr captured.** | a green deploy is not a landing | a migrate that skipped an app on one site | P2 | |
| **OPS-52** | **Do not copy files into a running container for this slice. Deploy an image only.** | the hook list loads at process start | the cross-company read stays open on a "fixed" site | P2 | |
| **OPS-53** | **Run the ALV-613 orphan count on each stack before and after each documents release; never delete by script.** | retention cannot see a file with no row; backups carry it | identity images kept past their clock | P2 | |
| **OPS-54** | **Accept in writing that the cold `position_reach` first call (0.8 to 1.2 s) is over the 500 ms API budget, or ask for a fix.** My view: accept; confirm with 20 warm calls on dev. | `nfr-budget.md` says say so rather than weaken the number quietly | silent budget drift | P4 | |
| **OPS-55** | **Write down the production tag before the main push and confirm it exists in `alvoraa-app`.** | production pulls only during a deploy (lesson 20) | a rollback to a tag nobody can pull | P1 | |
| **OPS-56** | **Correct the `dtc.avoraa.co` address on the one HR User; separately set the two file-limit values.** | owed to DTC regardless | mail lost to a dead domain; 25 MB mp4 and Excel uploads accepted | P3 | |

### Where I agree and disagree

- **Agree** with the engineer: no image, Compose, nginx, Dockerfile, queue, worker, volume or dependency change (OPS-45 stands: **proven again** from the file list - only the two JSON files, two `hooks.py` files, Python and front-end files changed). The new moving parts are the one cron line and the two columns.
- **Agree** with the reviewer's and tester's stance that ALV-611 is open and not hidden (D30). It is not a DevOps item; I add only that it is **not** closed by anything in the release plan.
- **Disagree (mildly) with the brief you gave me:** the migration is three schema changes, not one. And "an application restart" is not a separate step in this pipeline; it is the container swap. It would be a separate step only on a hand copy, which I advise against (OPS-52).
- **Disagree with nothing the engineer decided about delete-after-commit.** I agree it, with the sweep.

### Subtract pass

Removed from my first draft: a proposed warm-up call after every deploy (a new step to save four slow first calls), a script for the orphan count (two one-line commands are enough), and a full restore drill for this release (the quarterly drill in `nfr-budget.md` already exists; I only added the ALV-613 drill beside it). **Kept despite the pull to cut:** the three-way landing proof and the behavioural cross-company check, because a green deploy of an old tag has hidden a wrong release here before.

### Left behind

Nothing running, nothing created, no container touched, no file written outside this document. One `git fetch origin dev` in the worktree (updates remote-tracking refs only). Commit: this file only, by path.
