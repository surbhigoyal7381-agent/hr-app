# ALV-782 - Saving one employee should not throw away the stored data for the whole site

Impact analysis and strategy only. **No code changed. Nothing committed, pushed or run on a bench.**
Tier: 1 (touches who sees what on the portal, and every Employee save on every tenant). Not risk-reducible to tier 2.

Read: worktree `/Users/mac/hr-app/.claude/worktrees/207-mark-left-followups`, branch `slice/207-mark-left-followups`, HEAD `e6f77bf1` (= origin/dev at the start).
Frappe/ERPNext source read from a running container image (`a793-app`, read-only `cat`/`grep`, no bench command): frappe v16.35.0, erpnext v16.36.0, hrms in the same image. **That is not the bench the build will test on.** Labels: **proven** = read in source this session; **inferred** = follows from what I read; **not checked** = said so.

## 0. Bad news first

1. **The ticket's premise is slightly wrong.** ALV-724 did not add the whole-site clear. ERPNext has it (`erpnext/setup/doctype/employee/employee.py:174`, proven). ALV-724 only moved it to after the save is committed. So we are not removing our own safety net; we are removing ERPNext's, and we must prove nothing relied on it.
2. **Narrowing is not free.** Today the whole-site clear is also what clears a few things that only look like Employee data. One is real: the portal "who am I" page data of **other people** (a manager's staff list flag, a report's "my manager is ..." label, HR's "is there anyone without a manager" flag). Our own hook clears only 3 of those people. The rest rides on the whole-site clear, so narrowing needs 2 small additions (section 4).
3. **I cannot prove the other 7 installed apps (crm, helpdesk, lms, frappe_whatsapp, india_compliance, payments, telephony) keep no Employee-based cache.** I did not read them. The plan has a cheap check for this before any code ships (section 4, step 1).

## 1. Why the whole site is cleared today (verified)

The worked example. Neha in HR presses "Mark left" for Ravi.

| # | What happens | Time |
|---|---|---|
| 1 | The server checks Neha may do it and Ravi is on the list | about 0.5 s |
| 2 | Ravi is saved as Left. ERPNext's save handler asks for "throw away everything stored for this site" | the save, about 1 s |
| 3 | That throwing-away is queued to run **after** the save is committed (our ALV-724 fix, and slice 197 moved the queueing to the last step) | after the answer |
| 4 | Neha's page says "marked as left" | press about 2 s (measured on dev 23 Dec) |
| 5 | The next page anyone opens rebuilds all it needs from the database | about 3.1 s instead of 1.6-1.9 s |
| 6 | Press again for a second person straight away: it starts on an empty store | 3 to 4.5 s each |

What the commits say (proven, `git log --all --grep ALV-724`: `0d702d46e` the fix, `c347a0a7c`, `92c0d8210` measurements, `cc7a98350` the "accepted for now" note, `2012118b0` the production release 20 Dec):
- Before ALV-724 the clear ran **inside** the save, so the rest of the same save rebuilt 65 DocType layouts (1.76 s of a 3.0 s press).
- The fix kept the clear "in full" on purpose. The commit message and the file header give the reason: it is ERPNext's behaviour and nobody had proved what depended on it.
- **What showed stale before the clear existed: I found no record of any.** `git log` has no incident. Why ERPNext added the line is not in this repo and I did not look upstream. **Not checked.**

Memory note `employee-save-clears-whole-site-cache.md` checked against code:
- Correct: ERPNext line 174 (proven in the container: it is the second line of `on_update`, a bare `frappe.clear_cache()`); the deferral through `frappe.db.after_commit`; the once-per-request flag; the three safety facts.
- **Stale:** it says the clear is queued at the start. Slice 197 (`6437e4d8`, already in this base) moved `queue_the_site_cache_clear()` to a `finally` at the **end** of `on_update`. The file I read shows that. The note should say so when this ticket is done.

## 2. Every cached value (the enumeration)

Method: grep of `alvoraa_portal`, `alvoraa_goals`, `hrms/hrms` (non-test) for `frappe.cache()`, `frappe.cache.` (the v16 property form, which my first grep missed), `get_value/set_value/hget/hset`, `redis_cache`, `request_cache`, `site_cache`, `lru_cache`, `cached_property`, `frappe.local.*cache*`, `get_cached_doc/value`, `get_value(cache=True)`, plus `localStorage/sessionStorage` in the portal JS. Bare word `cache` read, not only quoted names. `alvoraa_goals` has **0** cache reads of its own (only 3 `frappe.clear_cache()` in patches/deploy utils, proven by grep). `mobile/` and the 7 other apps: client side listed below; other apps **not checked**.

### 2a. Stored in Redis, shared across requests: 18 families in our apps + 3 from Frappe/ERPNext

"Reads Employee" = the answer can change when an Employee is saved.

| # | Key shape | Where | Reads Employee? | Cleared today by | TTL |
|---|---|---|---|---|---|
| 1 | `portal_ctx_<user>` | `hr_api.py:324,399` | **YES.** The person's own record (name, designation, department, branch, company, reports_to, photo, phone), count of active direct reports, for HR a count of active people with no manager, the manager's name, the HR-manager fallback | Hook `invalidate_portal_context_cache` (`hooks.py:418`) clears the person's login, the new manager, the old manager. **Everything else is cleared only by the whole-site clear.** | 3600 s |
| 2 | `portal_features_global` | `hr_api.py:1761` | No (Shift Type count, Leave Type, DocType exists) | hooks on Shift Type / Leave Type (`hooks.py:533-540`) | 3600 s |
| 3 | `alvoraa_is_a_joiner` (hash by user) | `auth.py:553` | No (User roles) | User hook + `joiner_login.py:232` | none |
| 4 | `alvoraa_password_chosen` (hash by user) | `auth.py:312` | No (User field) | `joiner_login.py:232` | none |
| 5 | `inbox_api:doctype:<build>:<name>` | `inbox_api.py:259` | No (does a DocType exist) | build version in key | 24 h |
| 6 | `ess_part:<build>:<name>` | `ess_parts.py:52` | No (a file on disk) | build version in key | 24 h |
| 7 | `alvoraa_web_push_any` | `web_push.py:220` | No (subscriptions, company switch) | `forget_flag` on subscribe/leave | 600 s |
| 8 | web-push resume marker | `web_push.py:545` | No (a login name) | end of run | 24 h |
| 9 | web-push per-user counts (`COUNTS`) | `web_push.py:717` | **Indirectly** (waiting-work counts per person; a manager's count depends on who reports to them) | quiet hours | to 21:00 |
| 10 | `rl:<cmd>:<hash>:<window>` rate limits | `field_app_limits.py:142` | No | by expiry | window |
| 11 | `alvoraa:limit:<endpoint>:<user>:<bucket>` | `data_review.py:1188` | No | by expiry | 3600 s |
| 12 | field-app housekeeping counters | `field_app_housekeeping.py:123` | No | by expiry | set per counter |
| 13 | field-app join account throttle | `field_app_join.py:744` | No | by expiry | window |
| 14 | field-app join marker `<tmp_id>` | `field_app_join.py:961,1036` | No | deleted on use | `_MARKER_SECONDS` |
| 15 | second-step keys `<tmp_id>+suffix` | `field_app_join.py:972` | No | deleted on use | n/a |
| 16 | `pms_company_values` | `hrms/.../pms_company_value.py:22` | No (company values) | on save | 3600 s |
| 17 | `holidays_between_dates` (hash) | `hrms/.../salary_slip.py:751` | No (holiday list rows) | `holiday_list.py:302` | none |
| 18 | `LEAVE_TYPE_MAP` + `get_payroll_period` (`@redis_cache`, keyed by dates and company) | `leave_type.py:110`, `payroll_period.py:101` | No | Leave Type save; none for the payroll period (a patch/save clears it by the whole-site clear) | none |
| 19 | `document_cache::Employee::<name>` (Frappe's own) | `frappe/model/document.py:1465,2320` | **YES**, 25 reads in our apps | **Frappe clears it on every save of that Employee** (proven, `Document.run_post_save_methods` calls `self.clear_cache()` unless it is a brand-new row inside a data import) | none |
| 20 | `user_permissions` (hash by user) | `frappe/.../user_permission.py:38,42` | **YES** (manager_scope, own_record_permission, advance_access write User Permission rows from the Employee hook) | **Frappe clears it on every User Permission save/delete** (proven); `advance_access.py:373,420` also clear by hand | none |
| 21 | `employees_with_number` (hash by phone) | `erpnext/.../employee.py:345`, read in `call_log.py:141` | **YES** (phone, user) | ERPNext clears the old and new number itself inside `on_update` (proven) | none |

Counts: 21 rows. Employee-dependent: **rows 1, 9, 19, 20, 21 = 5**. Rows 10-15 are not Employee data at all but are **wiped today as a side effect** (see section 3).

Read-only note on row 18: the payroll-period cache has no clear of its own that I found. **Not checked**; unrelated to Employee.

### 2b. Process memory that outlives a request: 2 (no Employee data)

`field_app_pwa.py:244` `_mark_mask` and `:321` `_portal_icon_png` (`lru_cache`, icon drawing, keyed by size and colour). Cleared only by a restart. Not touched by a Redis clear either way.

### 2c. Dies with the request: 8 families (the clear matters only inside the same request)

`call_cache` (`open_cache`/`close_cache`, 5 callers: `attendance_levels`, `attendance_correction`, `home_api`, `time_api`); `frappe.local` `_alvoraa_org_cards` (Employee card fields), `_alvoraa_positions_kept`, `_alvoraa_leads` (Employee report count), `attendance_score_cache`, `policy_profiles` (Employee department/branch); `request_cache` on `grooming.is_on` (Salary Component); `db.get_value(..., cache=True)` on Employee `user_id`/`default_shift` (10 sites in hrms). **All are gone at request end. A whole-site clear never helped them across requests.** Local variable dicts (`shift_cache`, `mgr_cache`, `rule_cache`) are not caches in this sense.

### 2d. In the browser: 6 uses, none holds Employee data that a server clear could fix

`localStorage`: held-days-seen flag, sidebar pin, theme, check-in drafts (`CI_DRAFT`), field-check-in store. `sessionStorage`: `myDocStore` (portal.js:5349). The portal states in the file that photos and notices are never written to browser storage. **Not checked:** what `myDocStore` holds, line by line.

### 2e. Totals

Redis families found: **21** (18 ours + 3 upstream). Employee-dependent among them: **5**. Request-scoped: 8. Process-scoped: 2. Browser: 6 uses. Core Frappe caches the global clear also empties and that **cannot** depend on an Employee save in our code: bootinfo, roles, defaults, DocType metas (the 65 rebuilds), notification counts, website routes. **Inferred** (no Employee field is read by any of them in the code I read); not proven for notification counts (Desk "waiting for me" tiles for a changed `reports_to`); **not checked**.

## 3. What the whole-site clear does to everything else (the side effects)

Proven: `frappe.clear_cache()` with no argument deletes **every Redis key of the site** (`cache_manager.py`/`frappe/__init__`: `keys_to_delete = set(frappe.cache.get_keys(""))`, minus only the keys named in `persistent_cache_keys`, which are Frappe's changelog, insert queue, recorder and global search queue, none ours - hooks of the 3 apps declare none, grep).

So in the worked example, when Neha presses "Mark left":
- Every signed-in person's page data is rebuilt on their next click (the 3 s).
- **Every rate-limit counter resets** (rows 10-13). A person at the limit gets a fresh allowance after any HR save. **Inferred** (the counters are plain Redis keys under the site prefix). Narrowing is therefore a small **security improvement**: nobody can reset a throttle by triggering an Employee save.
- Web-push baselines (row 9) are dropped, so the next check starts fresh for everybody. After narrowing they stay. A behaviour change; **needs a decision whether it can cause a missed or a repeated push - not checked**; I read `_baseline` only.
- `get_keys("")` is a Redis key scan of the whole site. **Inferred** O(number of keys): it is part of the cost on a big tenant. Not measured.

## 4. Proposed approach

Ladder rung: **new code in two existing places** (`overrides/employee.py` and `hr_api.invalidate_portal_context_cache`). Rejected: configuration (no setting exists), a longer TTL only (does not clear anything), a new cache layer, a background job.

### Step 1 - a key census before any code (needs her word for dev, read-only)
On dev, sign in as one person of each kind (CXO, HR, manager, employee), open Home and the main pages, save one Employee, list the Redis keys that exist **before** the save and the ones that the whole-site clear removes. Any key family not in the table above gets classified before we proceed. This closes the "7 other apps" gap with a measurement instead of reading 7 apps.

### Step 2 - what replaces the whole-site clear
Remove `queue_the_site_cache_clear()` from `AlvoraEmployee.on_update`. Everything below runs **after the commit**, once per request (the same once-per-request flag and the same rollback reset that exist today), so a page in between cannot re-cache the old answer.

| Who is affected by the saved person (Ravi) | What is cleared | Why | Already done? |
|---|---|---|---|
| Ravi's own login (before and after if the login changed) | `portal_ctx_<his user>` | his record is inside it | yes (hook), but it runs **before** the commit; keep, and add after-commit |
| Ravi's new manager and old manager | their `portal_ctx_*` | "has reports" flag | yes (hook) |
| Ravi's direct reports | their `portal_ctx_*`, **only if Ravi's name or status changed** | their "my manager is ..." label | **new** |
| HR, CXO and System Manager logins | their `portal_ctx_*`, **only if Ravi is new, deleted, changed status, or his manager field went blank or filled** | HR's "is anyone without a manager" flag | **new** (one query on the role table, a handful of people) |
| Everything else | nothing | Frappe already clears Ravi's own document cache on every save; User Permission saves clear their own; ERPNext clears the phone map | proven |

What the targeted version does **not** catch, and what happens instead: a person with no manager sees the HR manager's name as theirs. If the HR manager's own name or status changes, those people keep the old label until the 1-hour limit on that cached value (row 1). A label, no permission. **Accepted staleness: up to 1 hour.** (Her question below.)

**Is a time limit a safer fallback?** Row 1 already has one (3600 s) and it is the safety net for the gap above. I do not recommend shortening it: it would bring back part of the 3 s cost for everybody every N minutes. Do not add a time limit to anything else; the other Employee-dependent values are cleared by Frappe itself (rows 19-21).

### Bulk import and many saves in one request
A data import of 500 employees does 500 saves. Today: one whole-site clear per commit (the flag resets after each clear). After: each save adds a few keys to a set kept for the request, and **one** after-commit callback deletes the set, so the work is bounded by the keys, not by 500 clears of the whole site. HR logins are looked up once per request, not per save. Whether Frappe's import commits once or per batch: **not checked** (affects only how many callbacks fire, not correctness). The import's own new rows skip Frappe's doc-cache clear (`frappe.flags.in_import and is_new`), which is the same today.

### Invalidation strategy (complete)
- Who clears: one function in `overrides/employee.py`, queued from `on_update` and `on_trash`, run after commit.
- When: after the commit; dropped on rollback (existing guard, `before_rollback`).
- Failure: a Redis blip cannot fail the save (the existing hook already swallows it); the 1-hour limit on row 1 is the worst case.
- Idempotent: deleting a missing key is a no-op; running twice is safe.

## 5. Impact

### Seven dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | **improves** | The next page after a press should be about the normal 1.6-1.9 s, not 3.1 s; back-to-back presses about 2 s each instead of 3-4.5 s (**expected, inferred from slice 197's numbers; not measured on this change**). The press itself is not slowed by the clear today, so it stays about 2 s. Saves also skip the full-site key scan. |
| Security | **improves, with one watch item** | Rate-limit counters stop being reset by an Employee save (inferred). Watch item: a missed key means a stale menu, never a stale permission: every endpoint checks permission itself (stated in `hr_api.py`; checked for the positions page, **not for every endpoint**). |
| Reliability | **neutral to improves** | Less work after commit; same guard and rollback behaviour. Risk is a missed key (section 7). |
| Scalability | **improves** | One person's save no longer makes every online user rebuild. Matters most at DTC size at month-end. |
| Maintainability | **degrades slightly** | A list of "who depends on Employee" now exists and must be kept true. The registry test (section 6) exists to carry that cost. |
| Data integrity | **neutral, with a named risk** | Doc cache is Frappe's own and proven. portal_ctx is the one place we own; the added rows close its gaps. Risk: a future cache of Employee data that nobody registers. The test below fails for that. |
| Compliance / privacy | **neutral** | No new data stored or logged. Keys hold user names/ids only as today. No log line gets a name. |

### Cross-module
`alvoraa_portal` (hr_api, overrides/employee, web_push read-only decision), `hrms` (reads Employee through Frappe's doc cache: unchanged), `alvoraa_goals` (0 caches; `get_effective_manager` reads the database live), `erpnext` (its `on_update` line is the one we already skip; the pin test fails if ERPNext changes the method). Callers: `queue_the_site_cache_clear` has 1 caller in the repo (`overrides/employee.py:81`, proven by grep in this worktree); `invalidate_portal_context_cache` is hooked 3 times (`hooks.py:418, 445, 498`).

### Personas
- **HR (Neha):** the page after "Mark left" is fast again. Same refusals, same note.
- **CXO:** sees the same; their "is_manager" flag updates when the no-manager count changes (new rule).
- **Manager (Asha):** her staff flag updates when someone moves in or out, as today.
- **Employee (Ravi / a report):** a rename or a Left of their manager updates their "my manager" label; the HR-fallback label can lag up to 1 hour.
- **Everyone else online:** stops paying 3 s after an unrelated HR save.

## 6. How the tests prove nothing goes stale (each is break-tested)

1. **Registry test (fails if a key is missed).** A table in the test names all 21 families above and says Employee-dependent: yes/no, and "cleared by". The test scans the three apps' source for `cache().set_value|hset|set_value|redis_cache|lru_cache|local.*cache` and **fails if it finds a cache site that is not in the table**. Break-test: add an unregistered `frappe.cache.set_value` line, watch it fail, remove.
2. **One behaviour test per Employee-dependent row (1, 9 if kept, 19, 20, 21):** prime the value as the reader would, make the change (rename, status Left, move manager, blank the manager, new employee, delete), assert the next read is fresh. Includes the **reports** and **HR login** cases that are new. Break-test: delete one clear line, that exact test fails.
3. **Whole-site clear is gone and a sentinel survives:** put a key not owned by Employee (a rate-limit counter) in Redis, save an Employee, assert it is still there and that `frappe.clear_cache` was not called. This is the pin that stops someone putting the whole-site clear back. Break-test: restore the line.
4. **Rollback and many saves:** the 4 existing tests in `test_employee_save_speed_724.py` (lines 88, 96, 105, 114) are rewritten for the new function (they assert the whole-site clear today). The "upstream method still has the shape we copied" test (line 50) stays untouched.
5. **Bulk:** 50 saves in one request run the delete once. The count is of the after-commit callbacks, not the clock.
6. **Not a test:** timing. Real timing is measured on dev only, after she says push to dev: press, then Home, three each, load noted.

## 7. Risks and what is not checked

| Risk | Size | Cover |
|---|---|---|
| An unread app (crm, helpdesk, lms, whatsapp, india_compliance, payments, telephony) caches Employee data and relied on the clear | unknown | Step 1 census on dev; those apps are not in the product's HR screens (**inferred**) |
| Desk "waiting for me" counts (notification counts) after a `reports_to` change | low, Desk only | Not checked; they are rebuilt by Frappe on the person's next action |
| Web-push baselines no longer reset | low | Decide after reading `web_push._baseline` and its caller; **not checked** |
| ERPNext changes `on_update` on upgrade and our copy drifts | exists today | pin test stays |
| Redis import timing: whether a bulk import commits per row | affects callback count only | not checked |

Not checked at all: production, dev state, the 7 other apps, a real timing after the change, `myDocStore` contents, `shift_assignment.py:663` (a multi-line Employee read I did not open, but it goes through the same Frappe doc cache), whether any code path writes an Employee with `db.set_value` and then relies on the whole-site clear (such a write fires no `on_update` today either, so no change).

## 8. Subtract pass
Removed from this plan: a new per-key registry class (a plain table in a test file does the job), a cache for the "no manager" count (the HR login list is a handful of rows), a shorter time limit on `portal_ctx`, a company-level clear (no cache in our apps is keyed by company and reads Employee: proven by the enumeration), a feature switch.

## 9. One question for her
Is it fine that a person with no manager may see the old HR-manager name for up to 1 hour after the HR manager's own name or status changes? (If not, the fix is to clear every `portal_ctx` when an HR-role person is saved: simple, but then saving one HR person costs everybody 3 s once.)

## Step 1 result: the key census on dev (25 Dec 2026, 06:20 IST, on her yes)

Where: dev, site `ppj.dev.alvoraa.co` (the made-up PPJ demo), container `devstack-backend-1`, code = main `8ac53d68`. The script was piped on stdin; nothing was copied. It printed counts only.

What it did: loaded Home (`get_portal_context`, `get_inbox`) as one System Manager, one HR Manager, one manager and one employee. Then, as Administrator, it saved the employee's own Employee record with no change and committed.

| | Keys |
|---|---|
| Before the save | 635 |
| Removed by the one save | **631** |
| Left after | 5 (1 of them new) |

The login stayed switched on (1 before, 1 after).

Removed, by family: document_cache 212 (191 of them Employee records), doctype_meta 202, table_columns 104, assignment_rule_map 17, notifications 14, lms_badge_map 13, masked_fields 10, estimate_count 10, milestone_tracker_map 8, inbox_api:doctype 8, document_naming_rule_map 6, portal_ctx 4 (the four people who loaded Home), and about 25 single keys (defaults, roles, user_permissions, webhooks, server_script_map, workflow, whatsapp_notification_map, alvoraa_web_push_any, translations, scheduler flags and others).

What it means:
- **Proven:** one Employee save throws away 99% of the site's cache. Every page after it rebuilds from the database.
- **From the 7 unread apps** only two families appear: lms_badge_map (13) and whatsapp_notification_map (1). Both are maps of settings keyed by DocType name, not by person (**inferred** from the key names; their code is not read). None holds Employee data, so the narrow clear does not need to touch them.
- The same families as the 24 Dec census on all of dev (comment 7-1204). No new family was found.
- **Not checked:** a site with real traffic (PPJ had almost no keys before this run); the web-push baseline question in section 7.
