---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635
artifact: 07-devops-inputs
author: hrms-devops-engineer
tier: 1
read_from: worktree .claude/worktrees/103-proof-setting, branch slice/103-proof-setting, SHA e51690c2. Files only. No bench, container, dev or production was touched. Nothing run.
---

# 103 DevOps inputs (advice only; Decision column is Surbhi's)

## §1 Brief (9 Dec 2026)

**Bad news first.** Switch 2 (held-day proof) adds a mandatory upload on the commonest fix, and the six-month clean-up that would delete these files is **OFF**. Files then stay for ever. This is brief Q9, not a build blocker, but it is a switch-on blocker.

| ID | Recommendation | Why (label) | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Do not switch proof on at any tenant until a retention answer exists: either set `alvoraa_dayfix_erase_enabled` for that site (after counsel) or write down that files are kept. | **Proven** (read `expense_evidence.py:206, 906`): the pass returns `switched_on: 0` unless the site config holds the key. **Proven** (`hooks.py:824`): the daily job exists and is one entry already scheduled. | Files pile up with no clock. Legal and disk problem together. | Recommend, P2 | |
| OPS-2 | Disk is not a worry from this slice alone. Measure free disk and the `File` table size on dev before switch-on, to give the real baseline. | **Proven** caps (`expense_evidence.py:118-126`): stored image max 1 MB, stored PDF max 3 MB, accepted raw image 12 MB, then shrunk. **Estimate**: 495 staff x about 4 fixes a month x about 0.5 MB = about 1 GB a year. Basis: DTC headcount from memory notes, my own guess at fixes per month and photo size. **Not checked**: real fix volume, real average file size, free disk. | Low risk. The danger is a surprise, not the size. A full disk once took production down for nine days (10 Sep). | Recommend, P3 | |
| OPS-3 | Backups: expect growth equal to the file growth, about 1 GB a year (estimate, same basis). Do not change backup plans. | **Not checked**: I did not read the backup job, its size or whether it includes private files. | Only matters if private files are left out of backups; then proof would be lost with a restore. | Consider, P3 | |
| OPS-4 | The 60 uploads per hour per user limit is shared with bills. Keep it. | **Proven** (`expense_evidence.py:386`, `limit=60`, POST only). One person raising a fix needs 1 upload, so 60 is far above real use. | None. Do not add a new limit. | FYI | |
| OPS-5 | Bulk approve: keep the 20-row cap; do not raise it. | **Inferred** from the brief: each row is its own `decide()` in its own savepoint, so it is 20 sequential single approvals in one web request. **Not checked**: how long one `decide()` takes (it may rebuild a day's attendance). Not measured on any bench. | A slow request near the web timeout; a failure partway leaves earlier rows done (that is the intended design). | Recommend, P2: time one `decide()` on the local bench, then say the 20-row figure | |
| OPS-6 | Run the bulk approve in the web request, not a background job. | **Inferred**: 20 rows is small, and a background job needs a worker listening and a progress screen (new moving parts). Rung: reuse what exists. | Needless complexity. | Recommend, P3 | |
| OPS-7 | No new container, queue, volume, app or dependency. | **Proven** from the brief: two Custom Fields on Company, a few on Attendance Request, one JS control reused. | None. | FYI | |

**Red flags**
1. Switch-on before the erase decision (OPS-1).
2. Bulk approve timing is unmeasured (OPS-5). Over-run on a slow site is the one new runtime risk.
3. The new Custom Fields reach every tenant on migrate (tenants run the same app). Fields default to 0, so nothing changes until HR ticks a box. **Inferred**, not checked on a copy; the migration dry run in §5 must confirm.

Subtract pass: I removed a proposed "disk alert" and a proposed bulk queue. Nothing else.

## §2 Design (9 Dec 2026)

| ID | Recommendation | Why (label) | If ignored | Level | Decision |
|---|---|---|---|---|---|
| OPS-8 | Add the file control to the held-day panel by calling the existing `evInit` and `upload_evidence`. No new script or library. | **Proven** (`portal.js:13552`): `evInit` is already in the shared portal file, so extra JS weight is about zero. The control is one small block of HTML. | Copying the control creates a second code path to keep right. | Recommend, P3 | |
| OPS-9 | The real 3G cost is the photo, not the page. Test one real 4 MB phone photo over a throttled link on the local bench before sign-off. | **Estimate**: a 4 MB photo on a slow 3G link (about 0.5 to 1 Mbit/s, my assumption) takes about 30 to 60 seconds, longer if the client does not shrink before sending. **Not checked**: whether the browser shrinks first, and the 2.5 s page budget applies to the page, not the upload. | A worker on a weak signal gives up; their fix is never sent. The brief already offers "ask your manager to raise it". | Recommend, P2 | |
| OPS-10 | The error message when the upload fails must say what to do: try again, or ask the manager to raise it. | **Proven** (brief §12): this is the named support-ticket risk. | Tickets. | Recommend, P3 | |
| OPS-11 | Files must stay private files. Held-day files go through `upload_evidence` unchanged, so `is_private = 1`, the name is generated, and the file has no parent until the request exists. Add one test: after raising a held-day fix, the File row has `is_private = 1`, and an unrelated employee gets a refusal on the URL. | **Proven** (`expense_evidence.py:422, 517, 834, 958` all use or check `is_private`). **Not checked**: that the held-day path binds the file the same way; it does not exist yet. | A public `/files/` URL would expose a worker's pay evidence to anyone with the link. | Recommend, P1 for the release | |
| OPS-12 | Never log or return a file's URL in a list endpoint, error line or bulk-approve result. Return the request name and a sentence only. | **Inferred**: bulk approve is a new endpoint that will carry row results. | Leaks to logs. | Recommend, P2 | |
| OPS-13 | nginx needs no change. | **Proven** (`deploy/nginx.conf:176, 405`): the general limit is 50 MB, higher than the 12 MB accepted raw image. The 1 MB limits are on the webhook and field check-in routes only. | Touching nginx.conf has a live-site restart risk (lesson 13). | FYI | |
| OPS-14 | Never make a file public, a CDN or object store is not needed. | **Inferred** at about 1 GB a year (OPS-2). | New cost and a new public-path risk. | FYI | |

Not done in §1 or §2: no timing, no disk reading, no read of backups, no container or site checked. All numbers marked estimate are mine, not measured.
