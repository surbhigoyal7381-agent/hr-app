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
