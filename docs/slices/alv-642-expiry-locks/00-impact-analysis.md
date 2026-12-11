# ALV-642 — two locks on expiry

## What went wrong

On 10 Dec 2026 at 03:06 IST the daily job
`hrms.alvoraa_employee_documents.employee_documents.expire_documents` moved
**1,166** of DTC's employee documents to **Expired**, left **zero** Verified
documents, and sent 2,756 bell notices and 308 emails. It undid repairs made on
7 Dec and again on 9 Dec.

It was the job's **first ever run on DTC**: the employee documents feature
reached `main` on 9 Dec (`c2ed0be66`, 07:04 IST).

## What is proven

Read on production, 11 Dec 2026, DTC (`dtc.alvoraa.co`, db `_3e6ff33d82d52e8e`):

| Fact | Evidence |
|---|---|
| All 4,150 document rows have an **empty** expiry date | `SELECT expiry_date, COUNT(*) … GROUP BY 1` → one row, `(NULL) 4150` |
| The dates were **never** set | 1,149 `tabVersion` rows carry a full child-row snapshot; every one reads `"expiry_date":null` |
| All 8 document types have expiry **switched off** | `has_expiry = 0` for all 8 |
| The job's own filter matches **nothing** today | `expiry_date < CURDATE() AND status IN ('Received','Verified')` → 0 |
| The job did it | all 1,166 rows `modified_by = Administrator` at `03:06:15`; job `last_execution 2026-12-10 03:08:06`; the notice wording is unique to this job |
| The code that ran was the released code | production image was `prod-b5d0ccc`; its copy of this file is identical to `origin/dev` for this function |

## The cause — found, and proved

**Frappe wraps the column in `IFNULL` before comparing it.** The filter
`{"expiry_date": ["<", today_]}` does not become `expiry_date < '2026-12-11'`.
It becomes, printed from `frappe.get_all(..., run=False)` on a clean site
(frappe 16.35.0):

```sql
SELECT `name` FROM `tabEmployee Document`
WHERE `parenttype`='Employee'
  AND IFNULL(`expiry_date`,'0001-01-01')<'2026-12-11'
  AND `status` IN ('Received','Verified')
```

An empty date becomes **1 January 0001**, which is before every today. So the
date condition was not a condition at all: the query reduced to *every Received
or Verified row*. On DTC that was 1,166 rows. This is also why hand-written SQL
(`expiry_date < CURDATE()`) returned 0 while the job found 1,166 — the two
queries are not the same query.

Reproduced on a clean site: with every type's expiry switched off and every date
empty, the old code expired the rows; the four new tests all fail on it.

## Other tenants — checked, 11 Dec 2026

Seven production sites. Only DTC (4,150 rows) and teemac (10 rows) hold any
employee documents. **No site has a single row with an expiry date, and no site
has a document type with expiry switched on.** The job ran at 03:03-03:06 on
11 Dec on the other six sites and expired nothing. Nothing is at risk tonight —
but teemac already has 10 document types, so the day they verify a document the
same fault would reach them.

## The fix — two locks

Both locks sit in `employee_documents.py`, on **both** paths that can write
`Expired` (the daily job and the Employee save):

- **Lock 1 — the document type decides.** A row whose type has `has_expiry = 0`
  can never expire, whatever date the row carries. New helper `type_expires()`,
  a cached read.
- **Lock 2 — an empty date means "no expiry recorded"**, never "expired long
  ago". Re-checked in Python on the row the database actually returned, so a
  filter that does not hold cannot expire anything on its own.

The job now also selects only types with `has_expiry = 1`, so the wrong rows are
never fetched in the first place.

## Impact

**Functional.** Touches one module, `hrms/alvoraa_employee_documents`. Two
writers of `Expired`; both changed. No DocType, field or permission change. No
other app calls `expire_documents` (grepped: `hooks.py` cron, two test files).
Personas: HR sees correct statuses; the employee stops being told a document
expired when it did not; CXO unaffected.

**Non-functional.**

| Dimension | Verdict |
|---|---|
| Performance | **Improves.** The job's query is narrowed to types that can expire — on DTC that is zero types, so zero rows read instead of 1,166 writes, 308 emails and 2,756 notices. `type_expires()` uses `get_cached_value`. |
| Security | Neutral. No permission or scope change. |
| Reliability | **Improves.** This is the reliability fix: a loose filter can no longer destroy data on its own. |
| Scalability | **Improves.** Fewer rows, fewer notifications, per tenant. |
| Maintainability | **Improves.** One named helper replaces a repeated inline condition; the comment records why. |
| Data integrity | **Improves.** The whole point. |
| Compliance / privacy | **Improves.** Fewer wrong notices naming a person's documents. The existing log line stays counts-only. |

## Not in this change

- **Switching the job back on for DTC.** The job is still `stopped = 1`. Turning
  it back on is a production change and is the user's decision, after this fix
  is live.
- **The same `IFNULL` trap elsewhere.** Any `frappe.get_all` filter that
  compares a nullable date or number with `<`, `<=`, `>` or `>=` has the same
  behaviour: an empty value is treated as `0001-01-01` or `0`. There are **90**
  such filters in `hrms` and `alvoraa_portal` outside tests (grepped 11 Dec).
  Most sit on columns that are never empty (`docstatus`, `lft`, `rgt`), but the
  ones on nullable dates need reading. Worth its own ticket; not done here.
- ALV-640, the job emailing employees about documents HR collects.
