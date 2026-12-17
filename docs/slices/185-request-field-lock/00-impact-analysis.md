# Slice 185 - Lock the HR proof-checker fields, and log HR-only refusals

Impact analysis and strategy. **No code has been written.**

- Worktree: `/Users/mac/hr-app/.claude/worktrees/185-request-field-lock`
- Branch: `slice/185-request-field-lock`, cut from `origin/dev` at `193f1c26f` (re-fetched during this work: `origin/dev` is still `193f1c26f`, nothing came in).
- Frappe on the local stack I read: **v16.35.0** (`git describe` inside `a182-bench`). Not v15. Every Frappe fact below was read there.
- Labels: **Proven** = I read the line or ran it. **Inferred** = follows from what I read. **Not checked** = I did not look.

## 1. What this slice is

Two small gaps from the slice 177 security review (findings R3 and R1). Both are older than 177.

| Ticket | Gap | Fix | Ladder rung |
|---|---|---|---|
| ALV-701 | An employee reads the HR proof-checker fields on their own Attendance Requests through `frappe.get_list` and `/api/resource` | A field permission level (permlevel) on those fields, plus a read row at that level for the roles that need it | Rung 2, configuration (Custom Field property and Custom DocPerm rows). No new DocType. |
| ALV-700 | `hr_api._require_hr` refuses a non-HR person and writes no security-log line | One call to the existing `refuse` (which calls `log_refusal`) inside it | Rung 4, one changed function. |

Rungs I rejected: "do nothing" (Surbhi approved the fix). A hook that strips fields on read: Frappe has no read hook that covers `get_list` and `/api/resource`; the permlevel is the only framework control that does (**proven**: `db_query.py` filters fields through `get_permitted_fields`; `api/v1.py:81` and `handler.py:319` call `apply_fieldlevel_read_permissions`).

## 2. ALV-701 - what is proven

1. **Where the fields come from.** They are Custom Fields made in code, not in a DocType file.
   - HR proof fields: `held_day.py:129-139` (`alvoraa_proof_verified_by`, `_on`, `alvoraa_proof_file`; also `alvoraa_proof_required`). Created by `held_day.after_migrate` (`held_day.py:151,163`). **Proven.**
   - Manager proof fields and the other slice 177 fields: `attendance_levels.py:32-54`. **Proven.**
   - None has a permlevel today (**proven**: no `permlevel` key in either list).
2. **Who can read the doctype.** Standard rows (`attendance_request.json`): System Manager, HR Manager, HR User and Employee all have `read`. The Employee row has no `if_owner`. **Proven.** What narrows an employee to their own rows is a User Permission on Employee, not the DocPerm. **Inferred** from the JSON and from your test-stack result (own rows only).
3. **A tenant may have its own rows.** `permission_health.py` notes DTC had 5 Custom DocPerm rows on Attendance Request on 25 Sep 2026, and that sites we build are born with them. When any Custom DocPerm row exists, Frappe ignores every standard row (`permissions.py` `setup_custom_perms`, **proven**). So the new read rows must be added as **Custom DocPerm through Frappe's own `add_permission`**, which copies the standard rows first. A bare insert would leave only that one row and lock everybody else out (the "direct insert" trap that `permission_health.py` describes). **Proven.**
4. **What the permlevel does on a read.** A user with no read at that level does not get the field from `get_list` (the field is dropped, no error) or from a single-document GET. **Proven** in the source above. A filter on the field is also hidden from them (**inferred** from the `_get_filterable_fields` note in `model/__init__.py`; a test will settle it).
5. **What the permlevel does on a save.** `validate_higher_perm_levels` (`document.py:1021`) puts the stored value back for any field the user cannot write. It runs at `document.py:592`, **before** `run_before_save_methods` at `:594`. It is skipped for `Administrator` and when `ignore_permissions` is set. **Proven.** Two effects:
   - Our code writes these fields with `db_set` (`attendance_proof.py:237`, `attendance_levels.py:289,404,432`), which skips validate. A permlevel cannot wipe those writes. **Proven by reading all the writers** (grep below).
   - The existing hand-edit guard `guard_proof_fields` (`attendance_proof.py:97`) runs in validate, **after** the reset. For a person without level-1 write, a hand edit is now put back silently and the guard sees nothing: no `PermissionError`, no SEC-2 log line. See "NFR that degrades".

### Every writer of the three HR proof fields (grep, repo at `193f1c26f`)

| Where | How | Effect of the lock |
|---|---|---|
| `attendance_proof.py:237` | `db_set` in `verify_proof` | None. `db_set` skips validate and permissions. |
| `attendance_proof.py:97-106` | the hand-edit guard (a reader/refuser) | See above: silent reset for non-HR before it runs. |
| `held_day.py:129-139` | field definitions | This is where `permlevel` goes. |
| `attendance_correction.py:1248` | `row.pop` of the keys from the employee's answer | None. |
| Any `insert`/`save` that sets them | none found | None. |

Count: **1** writer, **1** guard, **1** definition, **1** pop. **Proven** by `grep -rn "alvoraa_proof_verified\|alvoraa_proof_file"` over `alvoraa_portal` and `hrms` (non-test files).

### Every reader that goes through the permission filter

`get_all` and `db.get_value` ignore permissions, so only `get_list`, REST, Desk and reports are affected.

| Reader | As whom | Needs the fields? | Plan |
|---|---|---|---|
| `attendance_correction.py:2206` (`to_review`, via `attendance_proof.proof_columns()`) | anyone with `submit`: HR roles, and a tenant-granted approver such as a Shift Supervisor (`_may_review`, line 306) | Yes: "verified" state | Give level-1 read to every role that holds `submit` at level 0, not a hand-written list. |
| `attendance_correction.py:1280` (`_my_requests_between`) | employee, manager, HR | Only HR, via `hr_view_fields()` (`attendance_levels.py:181`), which already returns `[]` for non-HR | None. |
| `attendance_correction.py:1308` (`my_requests`) | employee | No (`request_fields()` has no HR proof field) | None. |
| `attendance_levels.py:795,811` (`hr_groups`) | HR only (gate at the top) | Yes | Covered by the HR read rows. |
| `proof_rows` (`attendance_proof.py:186,200`) | rows from `to_review` | If the column is dropped, `_still_verified` uses `.get`, so the state becomes "attached", not an error | Proven by reading. A test will pin it. |

## 3. ALV-701 - the part I am NOT recommending, and why

The **manager** proof fields (`alvoraa_mgr_proof_by`, `_on`, `_file`) should also be hidden from the employee under PRIV-4 ("no verifier at either level"). **I recommend not locking them in this slice.**

- The employee's own month and request lists read them with `get_list` (`request_fields()` ends with `attendance_levels.level_fields()`, `attendance_correction.py:1145-1165`).
- `clear_is_valid` (`attendance_levels.py:205-227`) decides "is this clear still good" from those columns. It is used on the employee's screens (`:541`, `:655`).
- If the employee's `get_list` silently drops them, `clear_is_valid` returns False for a request with a file, and the employee sees a **wrong state** with no error. **Proven by reading; not run.**
- Safe fix needs those readers changed (read the columns with `get_all` on the names `get_list` already allowed). That is more code in a hot file for a smaller leak (the employee sees their own manager's login). It is a separate slice. Surbhi to decide (D1).

## 4. ALV-701 - the decline reasons (the "any non-HR role" question)

- `alvoraa_review_note` holds both HR's note and a manager's decline reason (`attendance_levels.py:432`). The employee **must** read it on their own request (the portal shows it). So a field lock is the wrong tool.
- A role with `read` and **no** User Permission would read every request's note through REST. The standard roles that have `read` are the three HR roles and Employee (**proven**). HR roles are scoped by `scope_has_permission` (`expense_evidence.py:717`, **proven**). Employee is scoped only by its User Permission (**inferred**).
- So the risk is: (a) a user with the Employee role but no Employee User Permission, or (b) a role a tenant added with `read`. Whether DTC has either is **not checked** (no access from here).
- **Recommendation:** do not build for it now. Run one read-only query on each tenant (a script I will write, run only when Surbhi says): Custom DocPerm roles with `read` on Attendance Request, and users with the Employee role and no Employee User Permission. Build a row rule only if it finds someone. (D2)

## 5. ALV-701 - proposed approach

1. In `held_day.py` `FIELDS`, add `"permlevel": 1` to the three HR proof fields (`alvoraa_proof_verified_by`, `alvoraa_proof_verified_on`, `alvoraa_proof_file`). `create_custom_fields` updates an existing field when the definition differs (**proven**, `custom_field.py:370-380`), so one migrate fixes new and old tenants. This is a Custom Field update, **not** a Property Setter, so the "property setters only insert" trap does not apply. **Inferred**; the migrate test (T6) proves it.
2. In `held_day.after_migrate`, for each role that has `submit` at level 0 on Attendance Request (read from the current rows: Custom DocPerm if any, else standard), call `frappe.permissions.add_permission(REQUEST, role, 1)` unless a level-1 row already exists. **Read only.** No write at level 1. On today's standard rows that is HR User, HR Manager, System Manager.
   - Not `if_owner`, no new role, nothing for Employee. Employee gets nothing at level 1, so it loses the field. That is the fix.
   - Roles a tenant adds later with `submit` get no level-1 row until the next migrate. They then see "attached" instead of "verified". Fails closed (**inferred**).
3. No change to `guard_proof_fields`. Update `test_attendance_proof_103.py::test_ac27` (see Tests).
4. No JS, no portal page, no new DocType, no hook, no setting, no flag.

Files: `held_day.py` (2 small edits), one test file changed, one test file added. **Not touched:** `attendance_levels.py`, `attendance_proof.py`, `attendance_correction.py`.

## 6. ALV-700 - what is proven

- `_require_hr` is at `hr_api.py:3733-3738`. It throws `frappe.throw("Not permitted", frappe.PermissionError)` for anyone without HR Manager or System Manager. No log. **Proven.**
- `log_refusal` and `refuse` are in `hrms/hrms/alvoraa_hr_core/access.py:71` and `:99`. `refuse(message, rule, endpoint, doctype=None, name=None)` logs one line (event, user, endpoint, rule, doctype, name) and throws `frappe.PermissionError`. **Proven.** `hr_api.py` already uses it (`_refuse_org_setting`, `_refuse_store_hr`).
- **Five callers, five endpoints** (grep `_require_hr()` in `hr_api.py`, count = 5; the 6th hit is the `def`):

| Line | Endpoint |
|---|---|
| 3652 | `get_org_setting` |
| 3663 | `set_org_setting` |
| 3718 | `get_attendance_rule_switches` |
| 4386 | `hr_document_compliance` |
| 4578 | `get_policy_compliance` |

- The other `_require_hr` functions are different (`data_review.py:1147` already logs; `performance_api.py:174`; `joiner_invite.py:156`). Not touched.
- Tests that call it directly: `tests/test_frappe_api_calls.py:162` (2 calls, no argument). **Proven.**
- A store HR Manager already passes `_require_hr` and is refused later in `set_org_setting` by `_refuse_store_hr`, which already logs rule `030-D4` (`hr_api.py:3663-3668`, test `test_org_setting_scope_030.py:65`). **Proven.** What is missing is a test for the two slice 177 keys (`alvoraa_attendance_approval_rule`, `alvoraa_attendance_hr_wait_days`, in `ALLOWED_ORG_SETTINGS` at `hr_api.py:3604-3605`), and the HR User refusal line.

## 7. ALV-700 - proposed approach

- Change `_require_hr()` to `_require_hr(endpoint)` and make the refusal `refuse(_("Not permitted"), "SEC-10", endpoint)`. Same exception class (`frappe.PermissionError`), same words. Each of the 5 callers passes its own endpoint string, written like the existing ones (`"hr_api.get_org_setting"`).
- Callers to change: 5 in `hr_api.py`, plus the 2 calls in `test_frappe_api_calls.py:162`. Total **7** call sites. No other file imports it (**proven** by the grep above).
- `[ASSUMPTION]` Rule id `SEC-10` (the id slice 177 gave the settings guard). The log field is a free string. If Surbhi prefers another, one word changes.
- I keep the message "Not permitted". A clearer sentence would be better under the error-message rule, but R1 says "changes no answer", and the portal may match on it. Not checked. Flag as optional.
- Why not a default argument `endpoint=None`: that keeps a silent path. Required argument means a future caller cannot forget.

## 8. Tests - each must fail on today's code

Written first, run red on `193f1c26f`, then fixed. Each also gets a break-test after the fix (undo, watch it fail, restore). New files: `tests/test_request_field_lock_185.py` and `tests/test_require_hr_log_185.py`.

| # | Test | Fails today because |
|---|---|---|
| T1 | Employee `get_list` on own request with the 3 fields set (non-empty, via `db_set`): none of the 3 keys come back | They come back |
| T2 | Same over real HTTP, `GET /api/resource/Attendance Request/<name>` as the employee (pattern: `test_levels_177_http.py`) | The fields are in the JSON |
| T3 | Employee `get_list` filtered on `alvoraa_proof_verified_by = <hr>` returns no row or is refused | Today it returns the row (an oracle) |
| T4 | After `after_migrate` runs **twice**: the 3 Custom Fields have permlevel 1; one level-1 read row per role, no duplicates; the number of level-0 rows before and after is equal | permlevel is 0 and no rows exist |
| T5 | Frozen doctype (custom rows exist) and not-frozen doctype (none): after migrate, HR Manager and Employee still have their level-0 read | Guards the "direct insert" trap. This one passes today and must keep passing. |
| T6 | HR Manager, HR User, System Manager, and a role given `submit` get the 3 fields from `get_list`; `to_review` still says "verified" for them | Guard against over-locking. Passes today; it is the regression net. |
| T7 | An employee hand-edit of `alvoraa_proof_verified_by` / `_on` through `save()`: the stored value is unchanged | Today it raises `PermissionError`. **This replaces the verified_by and verified_on cases in `test_ac27`; its STAMP case still raises.** |
| T8 | Employee month and `my_requests` answers for a manager-cleared request are identical before and after the lock (manager proof fields untouched) | Guard for section 3 |
| T9 | HR User calls each of the 5 endpoints: `PermissionError`, and **one** line in `security.log` per call, with endpoint, rule, user (read from the log file, as `test_advance_payout_175.py:149` does, not a patched logger) | No line is written |
| T10 | HR Manager (not a store) calls each: allowed, **no** line | Guard |
| T11 | Store HR Manager calls `set_org_setting` with each of the two slice 177 keys: refused, one line, rule `030-D4`, value not moved | The path works but has no test for these keys |
| T12 | No personal content in the new log lines: only user id, endpoint, rule | Guard |

## 9. Persona reach

| Persona | Effect |
|---|---|
| CXO (all companies) | Holds HR Manager/System Manager in practice. Keeps level-1 read. **Not checked:** a CXO login that has neither role. None expected. |
| HR Manager (incl. store) | Keeps the fields. A store HR Manager still scoped by `scope_has_permission`. Refusals on org settings now logged. |
| HR User | Keeps the fields (has `submit`). Refused on the 5 settings/compliance endpoints, now logged. |
| Manager | No change. Manager proof fields stay readable (section 3). |
| Employee | Loses the 3 HR proof fields in lists and REST. Portal answers already hid them. A hand edit of those fields is now put back silently. |
| Cross-module | `alvoraa_goals`, `alvox_compensation`: no reference to these fields (**proven**: grep of `alvoraa_goals` and `hrms` for the HR and manager proof field names found no hit; `alvox_compensation` is not in this checkout, **not checked**). `hrms` and `erpnext`: only the standard DocPerm rows are read, nothing edited. Domain: attendance corrections only. |

## 10. The seven NFR dimensions

| Dimension | Verdict | Why |
|---|---|---|
| Performance | Neutral | No new query on a request path. One permission lookup is already cached with the meta. Migrate adds ~3 Custom Field saves and up to 3 DocPerm rows once. |
| Security | **Improves** | The HR checker's login is no longer readable by the employee through the list API. The filter oracle closes (T3). |
| Reliability | **Degrades slightly** | A role with `submit` that is added later has no level-1 row until the next migrate, so it sees "attached" not "verified" (fails closed, no error). One more thing to re-run. |
| Scalability | Neutral | No per-row work. |
| Maintainability | Neutral | Three property values and one loop in an `after_migrate` that already exists. A permlevel on a field our code writes is a known trap; this note and T7 are the guard. |
| Data integrity | Neutral | All writes are `db_set`; a permlevel cannot touch them. A stale in-memory save by a low-level user now restores the stored value (an improvement, not relied on). |
| Compliance / privacy | **Improves** | PRIV-4 for the HR verifier on the list API; SEC-10 refusal logging (breach-readiness: refused attempts become findable). |

**NFR that degrades, in plain words:** observability for one case. Today an employee who hand-edits `alvoraa_proof_verified_by` gets a refusal and a SEC-2 log line. After the lock, Frappe silently puts the old value back **before** our guard runs (`document.py:592` vs `:594`), so there is no error and no log line for that person. The data stays safe. The attempt becomes invisible. Giving every role level-1 write would keep the line but widen the write right, which is worse. I recommend accepting it (D3).

## 11. Migration and rollback

- **How it reaches every tenant:** `held_day.after_migrate` (wired to `after_migrate` and `after_install`, `hooks.py:976`). No patch, no fixture. A tenant gets it on its next `bench migrate`. Frappe's own `bench migrate` is a deploy action: **needs Surbhi's word, not run here.**
- **Migrate risk (low to medium):**
  1. A non-frozen tenant becomes frozen on Attendance Request (`add_permission` copies the standard rows, `permissions.py:686`). Upstream permission fixes then stop reaching it. `permission_health.py` already reports this state and notes that sites we build are born frozen, so I expect few or none (**inferred**; which tenants are not frozen is **not checked**).
  2. DTC's hand-made rows are kept (nothing is deleted or tidied; we only add level-1 rows). A DTC row at permlevel 1 for some other role, if one exists, is left alone (**not checked** whether one exists).
  3. If a tenant deliberately removes a level-1 row, the next migrate puts it back. Same as our other `install_*` steps.
- **Rehearsal before dev:** run the migrate on a copy of a frozen site and a copy of a non-frozen site on the local stack (never on dev or production), compare the Custom DocPerm rows before and after, run T4-T6. I will do this on Surbhi's word.
- **Rollback:** reverting the code is **not enough**: `create_custom_fields` only writes keys present in the definition, so removing `permlevel` from the list leaves permlevel 1 in place. Rollback = ship a one-migrate change that sets `"permlevel": 0` on the three fields, then delete the level-1 rows we added (they are the only level-1 rows on this doctype; check first). Nothing is lost in either direction: no data is changed.
- **ALV-700 rollback:** revert the commit. No data, no migrate.

## 12. Risks

| Risk | Likelihood | Handling |
|---|---|---|
| A reader we missed uses `get_list` on the 3 fields as a non-HR role | Low. 5 readers listed above, all HR/approver or `get_all`. | T6, plus grep again at build time |
| A tenant role with `submit` that reads proof state is left without level 1 | Low | Rows follow `submit`, not a name list; T6 covers a tenant-granted role |
| Existing tests that edit these fields as the employee break | Certain for 2 cases in `test_ac27` | T7 replaces them. Run every test file that names the HR proof fields (5 files by grep) and the slice 177 files. |
| Slice 177 (in flight, worktree `177-approval-levels` at `16b6348e8`) edits `hr_api.py` or `held_day.py` | Possible | See section 13 |
| `bench migrate` on a tenant with unusual rows | Low | Rehearsal on a copy |

## 13. Parallel-work check

- Files I will change: `alvoraa_portal/alvoraa_portal/held_day.py`, `alvoraa_portal/alvoraa_portal/hr_api.py`, `tests/test_frappe_api_calls.py`, `tests/test_attendance_proof_103.py`, two new test files, `docs/slices/185-request-field-lock/`.
- Who else: `git worktree list` shows 134 worktrees. The ones that matter are `177-approval-levels` (`16b6348e8`) and `181-deduction-limit` (`193f1c26f`, same base as mine). Both last touched `hr_api.py` and `held_day.py` in commits already in my base (`b3784405e`, `edc835be9`, `5f14a8d63`). `.claude/work-in-progress.md` **does not exist** in this worktree, so the work board is **not checked**.
- Plan: `hr_api.py` is a hot file. My edit is 5 one-line call changes and the guard body. I will `git fetch` and rebase right before build and again before any commit, read every incoming diff, and say what came in. If 177 changes the same lines, stop and ask.

## 14. What I need from Surbhi

- **D1.** Lock the manager proof fields too? I say not now: it needs the employee's own readers changed or the employee screens show a wrong state (section 3). Say yes and it becomes a second, bigger slice.
- **D2.** Decline reasons: OK to run one read-only role audit on DTC (and others) before deciding if a row rule is needed? I say yes, and build nothing until it finds someone.
- **D3.** Accept that an employee's hand edit of a locked field is now put back silently, with no log line (section 10)?
- **D4 (small).** Rule id `SEC-10` for the new log lines, and keep the "Not permitted" words. Defaults are fine unless you say otherwise.
- Approval to build locally. No push, no migrate, no deploy until you say so.

## 15. Subtract pass (on this plan)

Removed before writing it down: a per-field permlevel helper, a new setting for the role list, a repair patch file (the existing `after_migrate` already does the job), a log line for the silent-reset case (cannot be built without widening write rights), and a change to `guard_proof_fields`. Nothing else can go and still meet both tickets.
