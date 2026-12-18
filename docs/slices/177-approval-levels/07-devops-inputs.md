# 07 — DevOps inputs: slice 177, approval levels for attendance regularization

## §1 Brief (14 Dec 2026)

Read on worktree `177-approval-levels` at `bcc069d56` (origin/dev): `attendance_correction.py` (`install_review_fields`, `after_migrate`, `on_submit`) and greps. Nothing was run. No server query was made.

**Nothing blocks this slice. Run cost is low. The only real risk is the requests already waiting (in-flight rows).**

1. **What it adds to run** (proven): the app already adds Attendance Request custom fields in `install_review_fields()`, run from `after_migrate` and `after_install` through `create_custom_fields`. `alvoraa_decided_as` is one of them. The new fields (mode, manager-cleared mark, cleared by / on) go the same way: one `ALTER TABLE` on Attendance Request per tenant at migrate, plus one tenant setting. Row counts are small (inferred; DTC not counted).
2. **No new moving parts** (inferred): no patch, worker, queue or scheduler job. No `sendmail` or realtime call in `attendance_correction.py`, so level 1 reuses the existing manager notice; email stays muted on production. **Not checked:** how `inbox_api.py` and `to_review` build the approvals-page counts. Open question: do the page and its count key off "Waiting" only? If so, "manager cleared" must still count as waiting for HR.
3. **Migration risk on DTC's live rows:** a new Select field with a default writes that default onto every old row. Use **no default and no backfill**, the same rule `alvoraa_decided_as` follows. An empty mode is read as "today's rule". Never write a value into old rows by a patch. Then in-flight requests keep today's rule even after the setting is switched on.
4. **Rollout order** (recommended):
   - (a) Release with the setting at "unchanged", so the release changes nothing.
   - (b) Verify on a fresh site built the way CI builds it (`after_install` must create the fields).
   - (c) Rehearse migrate on a DTC copy.
   - (d) Dev first, then main.
   - (e) Only then switch DTC to "manager then HR". That is a separate step, on the founder's word.
5. **Red flags:**
   - **Level 1 must be checked by the server.** The new endpoint for Employee-role managers runs the scope check itself (`_refuse_outside_scope`) and sets the mark with `db_set`. It does not use a broad `ignore_permissions`.
   - **The Desk can still submit.** HR or a Shift Supervisor can submit from Desk and skip level 1. `on_submit` only handles status. Decide whether a Desk submit may skip level 1.
   - **The mode is stored at raise time.** Bulk and held-day sends must write "HR only" explicitly.
   - **Workflow conflict.** `_refuse_if_workflow_governs` (ALV-434): a tenant with its own Workflow stays excluded.
   - **The mark can go stale.** The manager can change after the mark is set, so store who cleared it as well as the fact.
6. **Rollback:** redeploy the previous tag with migrations off. The extra columns stay and are harmless. Not checked: that the previous tag exists in the registry production pulls from.

Priority: P3. Decision: _(founder)_

## §2 Design (14 Dec 2026)

Read on worktree `177-approval-levels` at `89ae729fa`: `01b-ux-design.md`, `attendance_proof.py`, `attendance_correction.py` (`to_review`, `_may_review`, `decide_gates`), `expense_evidence.py` (`open_evidence`, `scope_has_permission`), `scripts/check_portal_assets_gate.py`. No server, tenant or live portal was touched. No page was timed.

**Nothing blocks the design. Two things need a decision before the spec: who may open a proof file (OPS-4), and how the two new HR groups are counted (OPS-3).**

| ID | Recommendation | Why, with label | Level | Decision |
|---|---|---|---|---|
| OPS-1 | No new file or library. Put the new words and rows in `portal.js` and the server. Add no image. | **Measured today (local read):** `portal.js` is 1,614,680 bytes raw, 436,284 gzipped. This slice adds a few strings and row markup, so it is small beside that (inferred, not built). **Proven:** `check_portal_assets_gate.py` checks only that the three assets exist and are not empty. There is no size limit anywhere in `scripts/`. So nothing stops growth, and nothing will flag this slice. | FYI | |
| OPS-2 | Manager's Approvals list on a 3G phone: keep the 099 paging and one request per page load. Show only text and a "View" link. Never load the proof file into the list. | **Proven:** `to_review` reads 50 rows (the count is not capped). Proof rows come from one `File` query (`private_files`) and one view-log query (`_views`), whatever the number of rows. **Inferred:** the manager list adds rows, not queries. **Not checked:** the 2.5 s budget on a 3G profile for this page. The 436 KB script is cached 30 days, so it matters on first visit only. Recommend one timed run on a 3G profile at build. | Recommend | |
| OPS-3 | "With managers" and "Declined by manager": count with one grouped query each, with the 14-day filter and a row limit inside the query, not after it. No loop that asks per request. No cache. | **Not checked:** how the Inbox counts are built (`get_nav_counts` and the `count_fn` helpers exist; I did not read them). A cache is not justified until a number misses the budget. NFR rule: the query count must be the same for 20 people as for 1,000 (`nfr-budget.md`). DTC could have hundreds under managers. Ask the test engineer to assert a flat query count. Index not recommended: no measurement. | Recommend | |
| OPS-4 | Decide how a line manager may open a proof file. Use the existing `open_evidence` route only. No new route and no public URL. | **Proven:** files are private (`is_private=1`) and opened through `open_evidence`, which asks the parent's read permission and writes the view log. `scope_has_permission` lets anyone who is not HR pass, so a manager's scope rests on Frappe's own Attendance Request read rule. **Not checked:** whether an Employee-role manager can read a direct report's Attendance Request today. If not, they will be refused at "View" and can never verify. The fix must be a scope check for direct reports, not a wider role. Also: **the manager's view must land in the same view log**, because `verify_proof` trusts that log. | Recommend | |
| OPS-5 | Build risk 1: `verify_proof` starts with `_may_review()` (the submit permission), so an Employee-role manager is refused today. Add a level-1 path for direct reports that uses `decide_gates` or the same scope check as clearing. Do not loosen `_may_review()` for everyone. | **Proven** in `attendance_proof.py` line 208 onward. Cost of ignoring it: every manager screen shows a button the server refuses. | Recommend | |
| OPS-6 | Build risk 2: the manager's check needs its own fields. 103 stores one verifier in three fields (`alvoraa_proof_verified_by/_on/_file`). Add its own fields, set with no default and no backfill (same rule as OPS in §1). | **Proven:** `_still_verified` and `proof_rows` read those three fields, and HR's bulk "Approve N verified" trusts them. Reusing them would let HR's bulk approve rows HR never opened. Resetting them on clear is the alternative, but it loses the manager's trail. Engineer chooses; I advise the separate fields. | Recommend | |
| OPS-7 | The server must refuse "Clear for HR" when the manager's check is missing, and "Approve" on a manager-cleared row when HR's check is missing. Hiding the button is not the gate. | **Inferred** from the design (S5). Same reasoning as 103's `require_proof_before_approval`. | Recommend | |
| OPS-8 | Never expose: (a) a manager's decline reason to anyone but the employee, that manager and HR in scope. (b) Other managers' reasons or names. (c) A proof file name or URL in any list or in the notification. (d) A count or list of slow managers. | **Inferred** from brief §12 and the design. **Not checked:** what a decline sends the employee today (the designer flagged it too). If a bell notice or email carries the reason, it must not name the file and must go to the employee only. Email is muted on production (`MEMORY`), so a test there proves nothing. Recommend the test engineer assert it over real HTTP as a colleague. | Recommend | |
| OPS-9 | Keep the proof requirements unchanged: no new upload type, size or nginx rule. | **Proven:** this slice adds no upload. The proof cannot change from the portal (founder, 14 Dec). Storage growth: none new. | FYI | |

**Priority P2 for OPS-4 to OPS-6** (the Employee-role manager path is the one place a mistake becomes a permissions hole or a dead screen). The rest is P3 or FYI.

**Subtract pass:** I removed a recommended size gate for `portal.js`, a cache for the two counts, and an index. Each has no measurement behind it. Nothing else was removed.

## §3 Requirements (14 Dec 2026)

Read on worktree `177-approval-levels` (branch `slice/177-approval-levels`): `alvoraa_portal/alvoraa_portal/attendance_correction.py` (the two window readers, `install_review_fields`, `after_migrate`), `hr_api.py` (`ALLOWED_ORG_SETTINGS`, `set_org_setting`), `hooks.py`, and the design gate in `01b-ux-design.md`. Note: `hrms/hrms/alvoraa_org_structure/settings.py` is not where these settings live (it holds cover and org-chart defaults). The two window settings are in `alvoraa_portal`. Nothing was run. No server or tenant was touched.

**Numbering:** OPS-1 to OPS-9 from §2 stand as final. New rows start at OPS-10. Where §2 or §1 said "decide", this section decides the advice (the Decision column is still the founder's).

**Nothing blocks the spec. OPS-19 was already decided at the brief gate (see its row). Highest risk: OPS-11 and OPS-12 (the two settings and the old-row rule).**

| ID | Requirement | Why, with label | Level | Decision |
|---|---|---|---|---|
| OPS-10 | **Where the two settings live.** Two new keys in Global Defaults, like the two window keys. Add them to `ALLOWED_ORG_SETTINGS` in `hr_api.py`: the mode as a fixed list of values, the wait as `range(1, 11)`. Save only through `set_org_setting`. Add no new doctype and no new endpoint. | **Proven:** both window keys are stored with `frappe.db.set_default` and guarded by `ALLOWED_ORG_SETTINGS` (hr_api.py lines 3595 and 3599). Anything not in that list is refused and written to the security log. **Inferred:** the new keys inherit the HR-only and store-HR refusals for free. | Recommend | |
| OPS-11 | **Blank-versus-0 trap, written into the reader.** The wait reader must not be `get_default(KEY) or 2`. A stored "0" is falsy and would turn into the default. Write it the way `employee_filing_window_days` is written (`raw is None or blank`), then map blank to 2. The mode reader maps blank and any unknown value to "unchanged" (today's rule). `set_org_setting` has a special case that lets blank through for the two window keys only. The new wait must **refuse** blank and 0 (range 1 to 10). Its mode key must refuse blank only if the engineer chooses to store "unchanged" explicitly. Say which in the spec. | **Proven:** the trap and its fix are in `manager_filing_window_days` and `employee_filing_window_days`. The blank special case is in `set_org_setting` for those two keys only. **Cost of ignoring it:** a wait of 0 would silently become 2, or an unset mode would read as on. | Recommend, P2 | |
| OPS-12 | **Custom fields: no default, no backfill, no patch.** Mode, manager-cleared mark, cleared by and cleared on go in `install_review_fields()` through `create_custom_fields`. No `default`. No data patch. An empty mode on a row means today's rule, forever. The mode is stored on the request when it is raised, so switching the setting on or off never changes a request already waiting. | **Proven:** this is how `alvoraa_decided_as` and the other review fields are added. **Inferred:** a default on a new Select field would write onto every DTC row at migrate. | Recommend, P2 | |
| OPS-13 | **Fresh-site path.** Add nothing to `hooks.py`. The new fields ride on `attendance_correction.after_migrate`, which already calls `install_review_fields()`. | **Proven:** `attendance_correction.after_migrate` is in both `after_migrate` (hooks.py line 900) and `after_install` (line 1024). Its docstring records that `install-app` never runs a migrate and CI caught it once. **Inferred:** a new entry would be dead weight and could run twice. | Recommend | |
| OPS-14 | **CI gate: a fresh-site test.** A test, run on a site built the way CI builds it, that asserts the four new fields exist on Attendance Request, have no default, and that an old row reads as "today's rule". It must be seen to fail once (remove a field, watch it fail, put it back). | **Proven:** the app has had this failure before (the lesson 6 and `after_install` comment). **Not checked:** which existing test file already does this for `alvoraa_decided_as`. Ask the test engineer to extend it, not add a new file. | Recommend, P2 | |
| OPS-15 | **CI gate: settings cross-check on both saves.** Tests on the real `set_org_setting` path: (a) saving the wait above the employee window is refused, naming the wait; (b) lowering the employee window below the wait is refused, naming the wait field; (c) a window of 0 is refused while a manager mode is on; (d) 0 and 11 refused for the wait; (e) an HR person at a store is refused. Also assert the refusal changes nothing (re-read the stored value). Run over real HTTP at least once. | **Proven:** `set_org_setting` is the only writer of these keys (grepped: the only `set_default` on them is there). **Inferred:** the check must sit in this one function so it cannot be bypassed from a second path. Blank employee window means no limit, so no cap applies then. | Recommend, P2 | |
| OPS-16 | **CI gate: flat query count.** Count queries for the approvals page and the two HR groups ("With managers", "Declined by manager") with 5 requests and with 200. The two counts must be equal. This is OPS-3 made firm. No cache, no index. | **Inferred** from `nfr-budget.md` (same count for 20 people or 1,000). **Not checked:** how the current counts are built. | Recommend, P2 | |
| OPS-17 | **Moving the wait moves waiting dates.** Compute the date HR can step in at read time from the stored raise date and the current wait. Do not store a date on the request. Then saving the setting changes no rows, and there is nothing to migrate or undo. | **Inferred** from design decision 5. Cost of ignoring it: a stored date would need a bulk write on each save, which is a data patch with no undo. | Recommend, P2 | |
| OPS-18 | **Migration rehearsal on a DTC copy** (`REHEARSAL.md`). Restore a recent DTC backup into a throwaway site. Run migrate. Then check and write down: migrate time; the four columns exist and are empty on every old row; the count of Waiting requests is the same before and after; the approvals page counts match; with the setting at "unchanged", an old waiting request shows the same buttons. Delete the throwaway site afterwards. | **Not checked:** I have no access to a DTC copy, and no timing exists yet. The rehearsal needs the founder to say which backup. Row counts are small (inferred), so the ALTER should be fast, but that is a guess until timed. | Recommend, P2 | |
| OPS-19 | **Desk submit.** Today HR or a Shift Supervisor can submit from the Desk. Recommend: a Desk submit of a row in a manager mode with no manager mark is allowed for HR only, and `on_submit` records "HR decided without a manager step" (the number the monitor in OPS-22 counts). Alternative: refuse it. **Needs her word.** | **Proven (§1):** `on_submit` only keeps status true. **Inferred:** refusing would break HR's way out when a manager is away. Recording it keeps the way out and keeps the trail. | Consider, P2 | **Decided at the brief gate (14 Dec): HR may submit from Desk; the record says "manager step skipped". Nobody else may (a Shift Supervisor is refused).** |
| OPS-20 | **Rollout order.** (1) Release with both settings unset, so it behaves as today. (2) Fresh-site test green. (3) Rehearsal on a DTC copy. (4) Dev, read the fields back on the dev tenant. (5) Main, only on her word. (6) DTC switch-on is a separate step, on her word, on a quiet day (not payroll week), done by her in Org Settings. Never switched on in the same deploy. I write the deploy commands at §5, for her to approve. | **Proven:** the order follows `CLAUDE.md` section 1 and lessons 1 to 4 (bare `up -d`, same tag on every container, restart nginx). **Not checked:** the current dev image tag. | Recommend, P2 | |
| OPS-21 | **Rollback.** Switch-on is undone by setting the mode back to "unchanged": that is one setting, no deploy, no data change, and requests already stored with a mode keep their own rule (OPS-12). Release rollback is "redeploy the previous tag, migrations off"; the extra columns stay and are harmless. Time it. | **Inferred.** **Not checked:** that the previous tag is in the package production pulls from (lesson 20). The real redeploy time is unmeasured (lesson 22 gives about 7 minutes for earlier runs). | Recommend, P2 | |
| OPS-22 | **Monitoring after switch-on, with no new job.** Two read-only counts, run by hand or from a report the HR page already has: (a) requests waiting past the wait, with the oldest age; (b) HR decisions in the last 14 days with no manager step. Run (a) daily for the first week. Alert only if the oldest waiting request is more than the wait plus 2 working days. No dashboard, no scheduled job. | **Inferred.** Email is muted on production, so no notice proves anything. **Do not publish a list of slow managers** (OPS-8d); show counts only. | Recommend, P3 | |
| OPS-23 | **Server refusals and secrets (restating OPS-5 to OPS-7 as release gates).** Tests must show the server refuses: clearing without the manager's check; approving a manager-cleared row without HR's check; level 1 outside the manager's own direct reports; and a bulk or held-day send without an explicit "HR only". Nothing is passed in a job argument or logged beyond the rule id. | **Proven (§2):** these are the existing OPS rows. They are listed here so the spec traces them. | Recommend, P2 | |

**Open for her:** nothing; OPS-19 was decided at the brief gate. Everything else is advice she can accept in one go.

**Labels:** proven = read in the files above today. Not checked = dev image tag, DTC data and timing, how the page counts are built, whether the previous tag is in the registry.

**Subtract pass:** I did not add a patch, a scheduled job, a new hook entry, an index, a cache or a dashboard. I folded the "wait date" into a read-time calculation (OPS-17) so no bulk write is needed. Nothing else removed.

## §4 Strategy (14 Dec 2026)

Read on worktree `177-approval-levels`, branch `slice/177-approval-levels`: the engineer's `00-impact-analysis.md` (all of it), my §1 to §3, `tests/test_slice_100_perf.py` (the existing query-count pattern, lines 49-109), and `git diff --stat origin/dev...slice/176-goal-check-ins`. `git log HEAD..origin/dev` shows 0 commits. Nothing was run. No server, tenant, bench or container was touched. The `docker system df` I started to read the Mac's disk timed out; I did not use its result.

**Labels:** proven = read at the file today. Inferred = follows from what I read. Not checked = I did not look.

**Nothing blocks the strategy gate. I agree with the engineer on all but one point, and that one is a wording fix, not a design change.**

### Install order, image, Compose, pinning

| ID | Recommendation | Why, with label | Level | Decision |
|---|---|---|---|---|
| OPS-24 | **Install order: no change to hooks for the fields.** The 8 fields go into `install_review_fields`, which already runs from `after_migrate` and `after_install`. The 3 new `doc_events` lines are not migration hooks. | Proven (engineer 5, OPS-12/13; matches my OPS-13). No default, no patch. | Recommend, P2 | |
| OPS-25 | **No image, Compose, nginx, worker, queue or package change. No version pin.** Plain deploy, bare `up -d`, same tag on every container. | Proven in the engineer's plan: strings and row markup only, no new app or library. Not checked: the current dev and main image tags (that is §5). | FYI | |
| OPS-26 | **Migration risk on DTC's live rows is one `ALTER TABLE` adding 8 empty columns.** No row is written. Rows waiting today keep today's rule for ever. | Inferred from the no-default, no-backfill rule. Not checked: DTC's row count and the real migrate time (needs the copy rehearsal, OPS-18, and her backup). | Recommend, P2 | |
| OPS-27 | **A site that deploys without a migrate must not blank the lists.** Keep every read of the new columns behind `has_column`, as the engineer plans. Add one test: with a column missing, the HR page, the bell and `my_requests` still return their rows. | Proven that the plan names this (impact 4, Reliability). Inferred that no test exists yet for it. | Recommend, P2 | |

### CI gates

| ID | Recommendation | Why, with label | Level | Decision |
|---|---|---|---|---|
| OPS-28 | **Flat query count (AC-85): how to assert it.** The engineer is right that the spec's hint cannot work. Follow the existing pattern in `test_slice_100_perf.py` (wrap `frappe.db.sql`, count calls, restore in `finally`). Rules: (1) build the two cases so the **employees are all different and all past the wait**, because that is the case that costs 4 queries each; same person 200 times would pass by luck. (2) Use **5 rows and 60 rows**, not 200: the point is "equal", and 60 proves it with a smaller fixture (inferred; cheaper on the shared Mac). (3) **Clear the call memo and the site cache before each measure, and do one throw-away call first**, so a warm cache in one run does not hide a query in the other. (4) Assert **exactly equal**, not "within 1". (5) Run it for the three readers: HR page (`to_review`), the bell (`_part_attendance_fixes`), the manager list. (6) **Watch it fail first:** swap `may_act_from_many` for a per-row call and see 5 vs 60 differ. | Proven: the pattern exists and the engineer's batch is 3 queries. Inferred: `frappe.qb` goes through `frappe.db.sql`, so the wrapper sees it (**not checked**; confirm in the spike). | Recommend, P2 | |
| OPS-29 | **Parity test stays.** `may_act_from_many` must equal `hr_may_act_from` for a sample of employees, including one with a holiday list assignment, one on the company list, and one with neither. Without it the two can drift and nobody sees it, because the old path stays for single rows. | Proven that the engineer plans it (6.5). | Recommend, P2 | |
| OPS-30 | **Fresh-site test (OPS-14) is a gate before any other build step**, as the engineer's step 1. Extend the existing fields test; do not add a file. See it fail with one field removed. | Proven in the plan. | Recommend, P2 | |
| OPS-31 | **Add two grep gates to CI's static checks:** (a) `ignore_permissions` appears in the new module in exactly one function; (b) no patch or `after_migrate` writes the two new settings (AC-89). | Proven that the engineer lists both as tests. A grep fails loudly and costs nothing to run. | Consider, P3 | |

### Where I agree and disagree with the engineer

| Point | My view | Why, with label |
|---|---|---|
| **New module `attendance_levels.py` vs AC-88 "no new file"** | **Agree with the engineer.** Read AC-88 as "no new asset, upload, library or nginx rule". | Proven: AC-88's reason is the asset gate (my OPS-1, OPS-9), which a Python file does not touch. A module adds no container, job or dependency. The cost is one more file to read. The saving is real: `attendance_correction.py` is 2,943 lines and the old source test refuses `ignore_permissions` anywhere in it. **The spec should be corrected in writing** so a later reader does not think AC-88 was broken. |
| **Derive state on read vs store it** | **Agree.** Derive. | Same as my OPS-17. A stored wait date or "valid" flag needs a bulk write on every settings save, which is a data patch with no undo. |
| **+6 to +8 constant queries on the bell and Approvals page, only when a rule is on** | **Agree, with a condition.** Fine while it is constant and zero when the rule is `unchanged`. | Inferred, not measured (the engineer says so too). The bell runs on every page load, so **the number must be measured on the build stack and written down**, and the "rule off adds 0 queries" claim needs its own assertion (same wrapper, rule unset, compare with `origin/dev`). If the measured figure is above 8, tell her before building the groups. |
| **Batch wait-boundary step (3 queries, parity test)** | **Agree.** | Proven by the engineer's reading of `call_cache.py`/`holiday_list.py` (2 to 3 queries per employee, so about 800 for 200 people). It is about 30 lines and has an exit: if she relaxes AC-85, it goes. I do not see a cheaper route that keeps the count flat. |
| **Partition the whole-queue read in Python, not grouped SQL (OPS-3)** | **Agree. This corrects my §2 advice.** I said "one grouped query each". The engineer is right: "with a manager" depends on a derived clear and working days, which SQL cannot see. | Proven by the engineer's design (OPS-3 row). My §2 row was written before I knew that. Cost: the whole queue is read and held in memory on each load; fine at a few hundred rows (inferred; the bell already does it). |
| **Whole queue first, cap after (`to_review`)** | **Agree.** | Proven by the engineer's reading (`:2131-2145`). The bell already reads the whole queue. |
| **Own bench stack and `bench migrate` on its own test site** | **Agree it is needed, on three conditions.** (1) One stack, one engineer, not a stack per helper. (2) **Check free memory first** and the other stacks running (`docker stats`), because Docker has 7.75 GB and a stack is about 975 MB (lesson 24). (3) **Never run the full suite.** Run the modules touched plus their neighbours, one at a time; slow ones in the background; stop the containers when done. | Proven that the shared bench mounts stale main (memory `shared-bench-cannot-test-a-branch`). A migrate on a throwaway site on that stack is a local action, but CLAUDE.md §2 lists `bench migrate` as needing her word, so **the engineer asks her at that moment**. I could not read `docker system df` today. |
| **Q-B (unknown rule value stamps `manager_then_hr` and logs)** | **Agree with the stricter reading.** This **replaces my OPS-11**, which said unknown reads as `unchanged`. | Fail closed is safer, and a bad value cannot be written through the API anyway (inferred). One log line, no names. |
| **Q-E (manager still sees waiting stamped rows after the rule is switched off)** | **Agree.** | OPS-21 says switching off is a setting only. If the manager's group vanished, stamped rows would sit for the full wait. |
| **Q-H (overlap loosening shows on a tenant with the rule `unchanged`)** | **Flag for her.** It is the one change in this release that a tenant with the rule off can see. | Proven by the engineer (8.4). My advice: it is small and reversible, so ship, but she should know. My OPS-20 said "release changes nothing". With Q-H that is not strictly true: **change the sentence to "the release changes nothing except Raise again after a withdrawal".** |
| **`next-inbox.js` may draw an Approve button on a manager row** | **Agree with a DOM test.** Inferred, not run. | A button the server refuses is a dead control on Home. |

### Conflict risk with slice 176

**Proven today:** `slice/176-goal-check-ins` is **not** on `origin/dev`. Its diff against `origin/dev` changes `hooks.py` (+10), `inbox_api.py` (+25), `portal.js` (+469 lines), `org-settings.html` (+27) and the shared tests `test_home_076.py` and `test_approvals_099.py`. **`org-settings.html` is a fourth shared file: slice 177 adds its radios there too.** (I saw 22 files in the stat; I read the first 8 rows and the last 15, not every line.)

- Recommend: **the engineer rebases on `origin/dev` at the start of every sitting and again before every test run**, as already planned. Whichever slice lands on `dev` second rebases onto the first. Both slices add lines to `before_submit`/`validate` lists, so the order inside `hooks.py` must be checked after the rebase (the proof guard stays last).
- `test_home_076.py` pins the inbox key set. 176 edits it. 177 plans not to. If 176 lands first, **177 must re-read that test after the rebase**.
- **Do not both push in the same hour** (CLAUDE.md §1, 10 Sep: pushes cancel each other's deploy). That is her sequencing call.
- Not checked: whether 176 is on hold. Its PM note says "hold-until-live" (a commit message I saw); I did not read it.

**Her decisions needed (Decision column left for her):**

1. **Q-H** wording above: is she content that "Raise again after a withdrawal" shows on a tenant with the rule off?
2. **Order against slice 176.** Which lands on `dev` first.
3. **Permission to bring up one build stack and run `bench migrate` on its own test site** when the engineer reaches that step.
4. **Her DTC backup** for the rehearsal (OPS-18). Still open from §3.

**Subtract pass:** I dropped from my own draft a suggested size limit for `portal.js`, a CI check that the module imports no new library, and a request for a scheduled query-count job. None has a measurement behind it. I removed nothing from the engineer's plan. The one thing I would cut if she wants less: the grep gates (OPS-31).

## §5 Release readiness (15 Dec 2026)

Read: worktree `/Users/mac/hr-app/.claude/worktrees/177-approval-levels`, branch `slice/177-approval-levels` at `39a130e2f`, plus `git fetch origin dev` today. Also `00-impact-analysis.md`, `03-implementation-notes.md`, `04-test-report.md`, `git diff origin/dev...HEAD`, `.github/workflows/deploy.yml`, `DEPLOYMENT_RUNBOOK.md` §7, `scripts/ci_test_part.py`, `scripts/ci_test_timings.json`. **Nothing was run on any bench, dev, DTC or production. No deploy command was run.** Labels: **proven** = read in a file or command output today; **inferred** = follows from that; **not checked** = I did not look.

**Verdict: ready to push to dev, on the founder's word. NOT ready for main, and NOT ready for a DTC switch-on. Nothing is a P0 or P1.**

### Blockers, in order

1. **P2, open: AC-32 wording is still unmet** (the manager's empty Approvals page). Wording only. Owner `hrms-fullstack-engineer`. HEAD commit `39a130e2f` is named for AC-32; I did not re-read the test report after it, so **not checked whether it closed**. Confirm before the founder tests on dev.
2. **P2, for main only: the DTC-copy migration rehearsal has not been done** (AC-84, OPS-18). Needs the founder to name a backup. It is not needed for dev.
3. **P2, for main only: the real-browser checklist H1 to H6 is "Not run"** (`04-test-report.md`). It is meant to run on dev after the push.
4. **P2: three founder decisions are open** (no "Now: punches" on the manager row; settings hint wording; Manager-only record wording), plus **Q-H**: a withdrawn draft no longer blocks a new request on **any** tenant, even with the rule off (proven by the test report, defect 5).
5. **P2 environment: the CI-built fresh site has not been seen.** AC-82 and OPS-14 were proved on `test_site`, not on a new site. **The first dev CI run is that proof.** Do not call it landed until the CI part that runs the fields test is green.

### What migrate does (proven by reading the diff; not run)

- `attendance_correction.install_review_fields()` now calls `attendance_levels.install_fields()`, which runs `create_custom_fields` for **eight** fields on Attendance Request: `alvoraa_approval_rule`, `alvoraa_mgr_step`, `_step_by`, `_step_on`, `_mgr_wait_days`, `alvoraa_mgr_proof_by`, `_on`, `_file`. Every field is read-only and no-copy, **none has a `default`** (read in `field_defs()`). No patch is added (the diff touches no `patches.txt`). Result: one `ALTER TABLE` per tenant, **no row is written**. Inferred. The real migrate time is **not checked** (needs the rehearsal).
- It runs on both `after_migrate` and `after_install` through the existing hook (OPS-13/24). `hooks.py` gains only three `doc_events` lines (`guard_fields`, `before_submit`, `stamp_rule`), none of them a migrate hook.
- **Two Global Defaults keys**, `alvoraa_attendance_approval_rule` and `alvoraa_attendance_hr_wait_days`, are **never written by migrate**. They are written only by `set_org_setting`, through `ALLOWED_ORG_SETTINGS`. An unset rule reads as `unchanged` (`approval_rule()`); an unset wait reads as 2. A stored value outside the four rules reads as `manager_then_hr` and writes one `SEC-1` line.
- **With the rule unset, nothing changes for any tenant**, with **one exception** (Q-H, above): Raise again after a withdrawal. **Replace "the release changes nothing" in any note to the founder with "nothing, except Raise again after a withdrawal".** Also `to_review` reads the whole queue only when a manager-stamped draft exists (`levelled`), so with no stamps it is the old read of 50 (proven in the diff).
- Deploy workflow facts (proven, `deploy.yml`): a push to `dev` gives tag `dev-<7 chars>`, `migrate=true`; the plan step builds `ghcr.io/<owner>/alvoraa-app:<tag>`; every environment is its own compose project. Dev is backed up (`bench --site all backup --with-files`) before the migrate.

### Migration dry run on a copy (AC-84 / OPS-18). **For the founder to approve: needs her backup choice.**

Not run, no access. **Not checked:** `REHEARSAL.md` step list (I did not open it today); follow it, then add these five checks, each as a number written down: (1) migrate time; (2) the eight columns exist and are NULL on every old row (`SELECT COUNT(*) ... WHERE alvoraa_approval_rule IS NOT NULL` must be 0); (3) count of draft Attendance Requests before and after is equal; (4) the Approvals page and bell counts match before and after with the rule unset; (5) one old waiting request shows the same buttons. Delete the throwaway site afterwards.

### Commands. **EVERY ONE IS FOR THE FOUNDER TO APPROVE. I ran none.**

| # | Step | Command (quoted, not run) | Note |
|---|---|---|---|
| C1 | Re-fetch and rebase before the push | `git fetch origin dev && git rebase origin/dev` (in the 177 worktree) | **Proven today:** `origin/dev` is `847ed447f`, **2 commits ahead of this branch**: `847ed447f` (changes `tests/test_desk_tiles_alv480.py`) and `95d4a8db3` (changes `docs/slices/176-goal-check-ins/05p-pm-final-review.md`). `git diff --name-only HEAD...origin/dev` lists **only those two files**, none in 177's 34-file diff. Rebase will be clean (inferred). Say out loud that these two came in. Re-fetch once more at push time. |
| C2 | Bring into dev, nobody overwritten | `git checkout dev` in a clean checkout, then `git merge --ff-only slice/177-approval-levels` | Never in `/Users/mac/hr-app` with others' unsaved work (CLAUDE.md §1). |
| C3 | **Push to dev** | `git push origin dev` | Founder's explicit "push to dev". One push, no revisions in the hour (10 Sep rule). Do not push 176 and 177 in the same hour. |
| C4 | Wait for CI | `gh run watch` on the CI run for the pushed SHA | The automatic Deploy starts after CI succeeds. **It runs `deploy.yml` from `main`** (lesson 14). Dev's copy is not what runs. |
| C5 | Only if the automatic Deploy fails and a re-run is wanted | `gh workflow run Deploy --ref main -f environment=dev -f image_tag=dev-<sha7> -f run_migrations=true` | Input names read in `deploy.yml` lines 20-29. Do not hand-list services. |
| C6 | **Main** | `git merge --ff-only dev` into `main`, `git push origin main` | **Only after her dev tests and her explicit "push to main", in the night window.** Not part of this slice's approval. |

No nginx, Compose, image, package, worker or queue change (OPS-25, proven again: the diff touches none of `deploy/`). So no `nginx -t` gate and no pin-file change beyond the normal deploy.

### Checks after the dev deploy (read-only; the founder or an agent she names, on dev only)

Name the container and site in every line you report. **Not checked:** the dev container and site names (I did not read `deploy/compose` for them today); the server is reached over Tailscale.

1. **Landed three ways** (lesson, `deploy-pipeline-traps`): the pin file `.image.dev.env` reads `dev-<sha7>`; every app container in the dev stack reports that same tag; `attendance_levels.py` exists inside the container. A green run is not a landing.
2. **Fields exist and are empty:** on the dev site, `frappe.db.has_column("Attendance Request","alvoraa_approval_rule")` is true, and the count of non-NULL values in the eight columns is 0. Read it back, say the numbers.
3. **Rule reads blank:** `frappe.db.get_default("alvoraa_attendance_approval_rule")` is empty or None. Nothing is switched on by the deploy.
4. **Assets:** compare `assets.json` in the sites volume with the image's (the volume hides the image's). `portal.js` changed (+273 lines in the diff), so a stale volume means the new Approvals screen never loads.
5. **Workers alive** (lesson 15): `docker top`, `rq:workers`, heartbeats. This slice adds no job, but a deploy restarts them.
6. **The human checklist H1 to H6** in `04-test-report.md`, on `https://dev.alvoraa.co/hrms-employee`, made-up people only. Switching the rule on the dev tenant is a dev-stage action: the founder says so first. Set it back to `unchanged` afterwards and read it back.
7. **security.log:** see Monitoring.

### Rollback

- **Switch-off, no deploy:** set the rule back to `unchanged` in Org Settings. It is one setting and changes no row. **Proven in the diff:** the rule is stamped on each request when raised, and a manager still sees waiting stamped rows after the rule is off (Q-E), so nothing is stranded.
- **Code rollback = redeploy the previous tag, migrations off** (OPS-21, lesson 20). The previous tag is the one in the pin file **before** the deploy: **write it down before C3** (`DEPLOYMENT_RUNBOOK.md` §4.2 asks for this). **Not checked:** that tag exists in `alvoraa-app` (lesson 17/20). Real time: lesson 22 measured 6 min 54 s on dev and 7 min 09 s on production in September (read from run logs); **not re-measured for this release**. `DEPLOYMENT_RUNBOOK.md` §7 says a rollback is restore-from-backup. That is for a release that renamed doctypes; this one renames nothing, so **inferred: the redeploy is enough** and a restore is not needed. Say that to the founder as my reading, not a fact.
- **Leaving the eight fields in place is harmless** (inferred: nothing in the old code reads them, no default, nullable). Dropping them is a one-way data step. **Recommend: never drop them in a rollback.**
- **What old code does with requests already stamped.** This is the real risk. **Inferred, not run:** the old code does not know the stamp. A draft stamped `Manager then HR` or `Manager only` that is still with the manager would show to HR as an ordinary waiting request, and HR could approve it **without the manager step**. A manager-declined draft carries `alvoraa_review_status = Declined` (read in the `withdraw` guard in the diff), so the old code reads it as an HR decline. Cleared rows are as the founder meant. A manager would lose the screen to clear anything. **So: before any code rollback, count stamped drafts** (`COUNT(*) WHERE docstatus=0 AND alvoraa_approval_rule IN ('Manager then HR','Manager only')`), set the rule to `unchanged` first, and tell HR in plain words to hold those until the code is back. The count on a tenant where the rule was never switched on is 0, and then the rollback has no such exposure.

### Monitoring (no new job, dashboard or alert stack)

- **security.log** (`security_logger()`, ALV-391 made it write): lines are JSON with `rule` and `endpoint`. Look for `"rule": "SEC-1"` with `"endpoint": "attendance_levels.approval_rule"` (a bad stored rule value, expected **0**) and for refusals from the four manager endpoints. A single manager's refusal is normal (wrong person, wrong turn); a run of them from one user is the signal. **Not checked:** the live file size on dev today.
- **Query counts (proven by the test report, not measured on a server):** the Inbox read costs **+1 statement**; `test_approvals_099` `PAGE_BUDGET` moves **61 to 62** and the second limit **26 to 27**. Measured on `test_site` in the test report: manager list 6, HR groups 21, `to_review` 71, bell 7, each **equal** at 5 and 60 people. **Not measured:** 200 and 400 rows, and any response time against the 2.5 s / 1.5 s / 500 ms budgets. **Recommend one timed Approvals load on a 3G profile on dev (OPS-2 still open).**
- **After switch-on (OPS-22):** two read-only counts by hand, daily for the first week: requests waiting past the wait, with the oldest age; HR decisions in 14 days with no manager step. Counts only, never a list of slow managers (OPS-8d). Commands, per tenant site (17 Dec 2026): `bench --site <site> execute alvoraa_portal.attendance_levels.monitor_waiting` and `... .monitor_hr_without_manager_step`. Age is in calendar days, so a request can show a day or two early over a weekend. Alert when the oldest waiting request is more than the wait plus 2 working days. Setting changes leave a Version row (`record_change`): who, when, old, new.
- **Capacity:** the whole queue is read in Python when a stamped draft exists (engineer's choice, accepted in §4). Fine at hundreds (inferred). If DTC reaches thousands of waiting drafts, that is the first thing to measure. **No cache, index or worker is recommended.**

### CI shard impact (proven where stated; the order is an assumption)

- `scripts/ci_test_part.py` runs six parts split by seconds from `ci_test_timings.json` (261 entries, median 7.5 s, total about 6,741 s; read today). **A file missing from the timings counts as the median.** The five new files (`test_levels_177`, `_http`, `_qa`, `_spike`, `_views`) have **no entry**, so each counts as 7.5 s.
- **Simulated today** (my own script, files sorted by name, which is **an assumption** about Frappe's real order): the five land in part 4, and **no existing file changes part** (0 of 359 moved). Five files at 7.5 s are 0.6% of the total, so the cuts barely shift. Inferred only; **not checked:** Frappe's real `get_all_tests` order, so this is not proof.
- **But the real runtime is not 7.5 s per file.** The test report measured `test_levels_177_qa` at about 2.5 minutes alone, and the five run to well over the median. Part 4 will run longer than its neighbours (estimate, not measured). **Recommend: after the first dev CI run, read the per-file seconds from the log and add the five entries**, so the next cut is right. It is a P3 tidy, **not** a gate: a missing entry is safe by design.
- **The 14 Dec lesson (a moved boundary put a real-clock holiday-list test before a pinned-clock one).** The risk is a *moved* boundary, and this simulation moves none. But the five new files are the new neighbours of whatever sits at the part-3/4 and 4/5 edges. **Not checked:** which holiday-list tests those are. The new 177 tests derive their dates from the clock or pin it (test report, "the date moved" note), so they are not the leak. **Recommend:** if a part fails on dev with a holiday or date message and the same test passes alone, **read the part's file list with `ci_test_part.py --list` for that part** before suspecting the code; it is the same trap as 14 Dec. Do not re-run blind.
- **Also read `04-test-report.md` Results:** five tests outside the slice were red on the dirty `test_site` (103: 1, 081: 1, correction: 3). **Inferred, not proven on a clean site:** they pass in CI, which builds a fresh site. If they fail in CI, **that is a finding, not noise**.
- **OPS-31(a) grep gate needs one correction.** `attendance_levels.py` has **two** `ignore_permissions` uses (grep today: the decision at line 432, which the docstring calls "THE ONE use", and the `Version` insert in `record_change` at line 484, which has a comment). A gate that says "exactly one" would fail, or would be bent to pass. **Recommend: either say two, naming both functions, or drop the gate.** P3. Also the docstring "THE ONE use" is then slightly untrue; fix the sentence.

### The DTC switch-on: a separate, later step. Never in the same deploy (OPS-20)

Pre-conditions, all of them, each still open:

1. **Main has been released and has run, with the rule unset, on DTC**, and DTC's Approvals page behaves as before. (Founder's word for main.)
2. **DTC backup taken and migration rehearsed on a copy** (AC-84 / OPS-18, above), with the five numbers written down. The founder names the backup.
3. **Count `reports_to` against `leave_approver` mismatches** on DTC, read-only, before anyone chooses a rule. **Why it matters (proven in the diff):** the new rule reads only `reports_to` (`live_manager`); `leave_approver` is never read (a test asserts it). If DTC's managers are recorded as leave approvers but `reports_to` is empty or different, the wrong person, or nobody, becomes the manager step. **Not checked:** DTC's data. Memory notes say 16 cross-branch managers were fixed on 13 Dec (0 of 491 left); that was a different field check, so **do not reuse it as proof for this one.** Also count employees with `reports_to` empty or pointing at a Left or login-less manager, since `live_manager` returns nobody for those and the request is stamped "No manager".
4. **A native Hindi reader reads the 74 new `hi.csv` rows** (74 added lines in the diff, proven). Today nobody has Hindi set (memory, ALV-462), so this is about wording quality, not about breaking a screen. Founder's call whether it gates the switch-on.
5. **The founder's explicit yes**, on a quiet day (not payroll week), done by her in Org Settings: first choice **Manager, then HR** with the wait at 2, not Manager only. Read the stored value back. Note: **requests waiting before the switch keep today's rule for ever** (OPS-12), so the first effect shows on requests raised after it.
6. **Held-day and punch-fix paths:** the test report says an employee's punch fix goes to the manager first (OQ-1) while requests HR or a manager raises go to HR. The founder's open item 2 (hint wording) should be settled before DTC reads it.

### Subtract pass

I removed from my own draft: a suggested new alert on slow managers (OPS-8d forbids it), a size check on `portal.js`, and a request to time the migrate on dev (dev is small; only the DTC copy tells you anything). I added nothing that needs a new container, job, file or tool. I changed one earlier recommendation: OPS-20's "release changes nothing" now carries the Q-H exception, and OPS-31(a) needs a correction (two uses, not one).

### Left behind

Nothing: no container, no file outside this section, no setting changed. The one change is this appended section.

### Decision table

| ID | Recommendation | Level | Decision |
|---|---|---|---|
| OPS-32 | Push to dev only after confirming AC-32 closed and re-fetching `origin/dev` (C1 to C3). | Recommend, P2 | |
| OPS-33 | Write down the pin file's current tag **before** the dev deploy, and confirm it exists in `alvoraa-app`, so a rollback is a known value. | Recommend, P2 | |
| OPS-34 | Do the DTC-copy rehearsal before main, not before dev. She names the backup. | Recommend, P2 | |
| OPS-35 | Before any code rollback, set the rule to `unchanged`, count stamped drafts, tell HR to hold them. Never drop the eight fields. | Recommend, P2 | |
| OPS-36 | After the first dev CI run, add five timing entries to `ci_test_timings.json`. Not a gate. | Consider, P3 | |
| OPS-37 | Correct OPS-31(a): two `ignore_permissions` uses, or drop the gate. | Consider, P3 | |
| OPS-38 | Count `reports_to` against `leave_approver` mismatches and employees with no live manager on DTC, before the switch-on. | Recommend, P2 | |
| OPS-39 | One timed Approvals load on a 3G profile on dev (OPS-2 open). | Recommend, P2 | |
| OPS-40 | The DTC switch-on is its own step, on her yes, with Manager then HR first. | Recommend, P2 | |
