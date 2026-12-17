# Slice 185 - senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The code is correct and small, and I found no leak or data risk. Before it goes to `dev`, run the test modules that call the five endpoints or check permission rows. Nobody has run them against this change.

`SHIP WITH FIXES` means the slice can go to Surbhi for the push decision once the fixes below are done. It is not permission to push or migrate.

**I did not run any tests.** The brief said not to change anything in `a185`, and running a test suite there writes to `test_site` and rotates its security log. Every test figure below comes from `03-implementation-notes.md` unless I say otherwise. I did re-check one claimed figure myself, with a read-only query (see section 8).

## Where I looked

- Worktree `/Users/mac/hr-app/.claude/worktrees/185-request-field-lock`, branch `slice/185-request-field-lock`, HEAD `e1749c8f4`. Diff `193f1c26f..HEAD`: 7 commits, all by the slice's own author. There are no merge commits.
- `origin/dev`, fetched during this review, is still `193f1c26f`. Nothing came in from anyone else.
- Frappe source: container `a185-bench`, `apps/frappe` at `v16.35.0`. I only read it.
- Data: read-only `SELECT`s on `a185-db` (`test_site`) and on `hrlocal-mariadb` (3 local site databases).
- Upstream artifacts: only `00-impact-analysis.md` and `03-implementation-notes.md` exist. There is no brief, design, `01c` or `02` spec. The slice is a follow-up to two findings from the slice 177 security review (R1 and R3). So I used the impact analysis's test plan (T1-T12) and Surbhi's decisions D1-D4 as the acceptance criteria. **There is no spec, so there is no compliance sub-analysis.** On that axis I can only check the two obligations the tickets name (PRIV-4 for the HR verifier, and SEC-10 recording).

## 0. The brief's main worry is based on a wrong premise

**The brief says** the migrate freezes Attendance Request permissions on "every tenant except DTC: alvoraa.co, aahr, demo, grace, teemac, tft", because those sites have no Custom DocPerm rows.

**The source says otherwise.** Every site with Frappe HR installed is already frozen on Attendance Request, from the day it was installed.

- `hrms/hrms/setup.py:637-658`: the "Employee Self Service" user type lists `Attendance Request`. **Proven.**
- `frappe/core/doctype/user_type/user_type.py:47-51` and `:161`: saving that non-standard user type calls `add_permission(doctype, role, 0)`. That calls `setup_custom_perms`, which calls `copy_perms` (`frappe/permissions.py:686-690`). **Proven** (read in `a185-bench`).
- `alvoraa_portal/permission_health.py:78-97` already records this. It was measured on a freshly built site on 25 Sep 2026: "THREE OF THE FOUR WATCHED DOCTYPES ARE BORN FROZEN ON EVERY SITE WE BUILD". `test_permission_health_048.py:138-162` pins it.
- I checked 4 local databases: `test_site` in `a185-db`, and `_33a7090c6c978fc6`, `_72678b90beb43937` and `alv353db` in `hrlocal-mariadb`. All 4 had 5 Custom DocPerm rows on Attendance Request, one of them for `Employee Self Service`. **Proven** (read-only query).
- The engineer's "unfrozen" rehearsal deleted the custom rows by script to create that state. It shows what would happen on such a site. It does not show that any such site exists.

**What this means:** on any normally built tenant, the slice adds 3 rows to a doctype that is already frozen. It does not freeze anything new. Upstream permission changes to Attendance Request already do not reach these sites, so this slice does not make that worse. **Inferred** from the code and the 4 databases. **Not checked** on the six real tenants, because I have no access to them from here.

**How to confirm it before migrate (already built, read-only):** run `bench --site <site> execute alvoraa_portal.permission_health.check_permission_freeze` on each tenant. "frozen_at_install" for Attendance Request settles it.

**Is there a better Frappe-native way?** No.
- A Property Setter cannot target a permission row. Its `doctype_or_field` options are DocField, DocType, DocType Link, DocType Action and DocType State (`property_setter.json`). **Proven.**
- A level-1 row can only live in two places: the standard `attendance_request.json`, which means editing hrms source and is banned, or Custom DocPerm. `add_permission` is the same route Desk's Role Permissions Manager uses.
- No Frappe hook removes fields from `get_list` or `/api/resource` reads. Only the permlevel does that.

So the chosen route is the right one (rung 2, configuration).

## 1. Blockers

None.

## 2. Majors

**M1 - P2 - Test modules that call the changed code were not run.** *(Proven: compared the notes' run list with a grep of the test folder.)*
- These modules call one of the five `_require_hr` endpoints directly: `test_org_attendance_switches`, `test_org_settings_allowlist_012`, `test_admin_call_paths`, `test_portal_call_paths`, `test_personas_012` and `test_late_minutes_017` (found by grep). The notes list the last four as "not run". The first two are not in the notes at all.
- `test_permission_health_048` checks the Custom DocPerm rows on Attendance Request (`:158-162` expects `roles_added_against_standard == ["Employee Self Service"]`). It was not run either. My reading is that it still passes, because the new level-1 rows are for HR Manager, HR User and System Manager, and those roles are already in the standard rows. **Inferred, not run.**
- `test_attendance_proof_103_b` was not run as a whole module after the old queue rows were cleared.
- **Why it matters:** this is a permission change. "Probably passes" is not evidence.
- **Fix:** run those 8 modules on `a185` (or on a fresh copy) and add the results to `03`.

## 3. Minors

**m1 - P3 - An HR User now writes refusal lines to the security log just by opening pages the portal shows them.** *(Inferred from the code. Not run in a browser.)*
- **Inputs / state:** a user with the HR User role but not HR Manager. The portal's `is_hr` includes HR User (`hr_api.py:336`). So that user sees the Org Settings menu item (`portal.js:14967-14968`) and the Policies "compliance" tab (`portal.js:5027`).
- **What happens:** opening Org Settings runs `orgLoad`, `orgLoadDocuments` and `orgLoadAttendanceRules` (`portal.js:4921`). Those call `get_org_setting` (`:29405`), `hr_document_compliance` (`:5315`, only on tenants with the documents plan) and `get_attendance_rule_switches` (`:29486`). Each one now writes one `SEC-10` line, so that is 2-3 lines every time the page opens. Before this slice, the same calls failed without writing anything.
- **Why it is wrong:** `SEC-10` lines are meant to point at misuse. Here they record ordinary page visits. The codebase already has this rule: `frame_api.py:170-174` says "a store HR person simply opening the portal is not a refusal worth recording". The refusal itself is older than this slice. The HR User was already seeing failed panels. What is new is the log noise.
- **Smallest fix:** in a later slice, stop showing those panels and calls to an HR User. Or accept the noise and write that down. This does not block the slice. Owner: `hrms-product-manager`.

**m2 - P3 - Two rules decide "who is HR", and they can disagree on a tenant.** *(Proven by reading. Not checked against DTC's rows.)*
- The level-1 read rows follow `submit` at level 0 (`held_day.py` `_open_proof_level`).
- The HR "Proof" line asks for the fields whenever the caller holds HR User, HR Manager or System Manager (`attendance_levels.py:172,181,613`).
- **Scenario:** a tenant has taken `submit` away from HR User → no level-1 row is added for HR User → `get_list` silently drops `alvoraa_proof_verified_by` → `"alvoraa_proof_verified_by" in row` is False (`:613`) → that HR User's Proof line disappears, with no error.
- On standard rows all three HR roles have `submit` (`attendance_request.json`), so there is no problem there. **Proven.**
- The DTC audit from the main session (17 Dec) names Location Manager and Payroll team. It does not say whether DTC's HR User row has `submit`. **Not checked.**
- **Question (should know):** does every HR role on DTC have `submit` on Attendance Request at level 0? If yes, there is nothing to do. If no, add those roles by name in `_open_proof_level`.

**m3 - P3 - The rollback is a plan in words, not a script, and nobody has tested it.** *(Proven by reading.)*
- The analysis is right that reverting the commit does not undo the lock. `create_custom_fields` only updates the keys present in the definition (`custom_field.py:368-372`). **Proven.**
- The written rollback ("set permlevel 0, then delete the level-1 rows") is correct only if done in that order. If the rows are deleted first, HR loses the three fields until permlevel 0 lands.
- It also does not undo the freeze. That does not matter in practice, because of section 0.
- **Fix:** add the order to `03`, and the read-only check "these are the only level-1 rows on Attendance Request" before deleting.

**m4 - P4 - Module plan changes can drop the level-1 rows until the next migrate.** *(Inferred from reading. An edge case.)*
- `module_access.release_permissions` (`module_access.py:519-523`) deletes every Custom DocPerm row on a doctype, then restores a snapshot.
- On a tenant that never bought attendance, and whose snapshot was taken before this slice, the restored rows have no level 1. HR would then see "attached" instead of "verified" until the next migrate. It fails closed and shows no error.
- **Action:** none. Written down only.

## 4. Nits (P4)

- The rule id `SEC-10` is a substring of the existing `099-SEC-10` (`hr_api.py:1117,3022`), which is a different rule. Searching the log for "SEC-10" will return both. Surbhi approved `SEC-10` (D4), so this is noted, not reopened.
- The planned test T5 (not-frozen site keeps Employee's level-0 read) only exists as the rehearsal script, not as a test. Section 0 shows such sites are rare, so this is acceptable.
- The planned "`to_review` still says verified for a submit role" check is covered only indirectly. `test_t5` proves `get_list` returns the field, and `to_review` uses the same `get_list` (`attendance_correction.py:2206-2208`).
- The test numbering in the test file is one lower than the plan's (file T5 = plan T6). The notes follow the file numbering, so nothing is wrong, but it is confusing.

## 5. Focus questions, answered

| # | Question | Answer | Label |
|---|---|---|---|
| 1 | Frozen permissions | Not a new freeze on normally built sites. They are frozen at hrms install (section 0). The route is the only Frappe-native one. Confirm with `check_permission_freeze` before migrate. | Proven in code and on 4 local DBs. Real tenants not checked. |
| 2 | Silent resets | No. The only writer is `attendance_proof.py:237-239`, which uses `db_set` and skips validation. Grep of all `.py/.js/.html/.json/.vue` files (outside tests and docs) finds 1 writer, readers and 1 `pop` (`attendance_correction.py:1248`). No JS sets them. Frappe's reset (`document.py:1021-1033`, `base_document.py:1484+`) restores the **stored** value. A stale document saved by HR can no longer overwrite a newer verify. That is a small improvement. New documents get the default value (None). The fields are `no_copy`, so this changes nothing. | Proven |
| 3 | Readers that lose the field | Employee `get_list`/REST/Desk: lose it (intended). HR roles and submit roles: keep it. `proof_rows` reads `r[...]` only for rows in `valid`, and `valid` uses `.get` (`attendance_proof.py:163-203`), so a missing column gives "attached", not a KeyError. Document-based readers (`attendance_levels.py:338`, `attendance_proof.py:241,307`) use `get_doc`/`db.get_value`, which do not filter fields. The proof download path does not read these fields (no other match in the grep). The HR Proof line: see m2. | Proven by reading. Not run in a browser. |
| 4 | Rollback | Real, but only as words. Order matters (m3). ALV-700 rolls back by reverting the commit. | Proven by reading |
| 5 | ALV-700 log line | Correct. `refuse` logs, then throws the same `PermissionError` with the same "Not permitted" words (`access.py:71-101`). It logs user id, endpoint, rule, doctype=None, name=None, and no personal content. There are exactly 5 callers in `hr_api.py` (`:3652,3663,3718,4389,4581`) plus 2 test calls. The other `_require_hr` functions (`data_review`, `performance_api`, `joiner_invite`) are separate and not touched. Making `endpoint` required means a future caller cannot forget it. See m1 for the noise. | Proven |
| 6 | Can the tests fail? | Yes, see section 8. | Proven by reading. Red/green runs are as the notes report them; I did not re-run them. |

## 6. Acceptance check (from the plan and D1-D4)

| Item | Result | Evidence |
|---|---|---|
| Employee list read drops the 3 fields (T1) | Met | `test_t1`. Field level 1 confirmed in the DB (section 8). |
| Single-document REST read drops them (T2) | Partial | `test_t2` calls `apply_fieldlevel_read_permissions` directly. The plan asked for real HTTP. The path matches `api/v1.py`, as the analysis cites. |
| Filter oracle closed (T3) | Met | `test_t3` accepts a refusal or an empty list. It failed on the old code, according to the notes. |
| Migrate sets level 1 and adds rows once; level-0 rows unchanged (T4) | Met on a frozen site | `test_t4`, and my DB read in section 8 |
| HR roles and a submit-granted role keep the fields (T6, D-confirm) | Met | `test_t5`, with break-test (a) in the notes |
| Hand edit put back silently (T7, D3) | Met | `test_t6`. `test_ac27` keeps the stamp case. |
| Manager proof fields not locked (D1) | Met | `test_t7`, with break-test (b) |
| One log line per refused call on each of the 5 endpoints (T9) | Met | Test reads the real log file and checks the key set (T12) |
| HR Manager leaves no line (T10) | Met | Skips `set_org_setting` (it would commit). The `set_org_setting` guard is covered by T9. |
| Store HR Manager on both slice 177 keys, rule `030-D4` (T11) | Met | Test also checks that the stored value did not change |

## 7. NFR - before vs after

| Dimension | Impact analysis said | I found | Label |
|---|---|---|---|
| Performance | Neutral | Neutral. No new query on a request path. The migrate does up to 3 inserts, once. | Proven by reading |
| Security | Improves | Improves. The HR verifier's login and file name are no longer readable by the employee, and the filter oracle is closed. | Proven by reading. Test results as reported. |
| Reliability | Slight degrade | Agree. A role given `submit` later sees "attached" until the next migrate. Also m2 and m4. | Inferred |
| Scalability | Neutral | Neutral | Inferred |
| Maintainability | Neutral | Neutral. One loop and one constant. | Proven |
| Data integrity | Neutral | Neutral to slightly better (stale-save protection, see focus question 2) | Proven by reading |
| Compliance / privacy | Improves | Improves (PRIV-4 for the HR verifier). Observability: better for ALV-700, but noisy for HR User (m1). The employee hand-edit is now silent (D3, accepted). | Proven / inferred |

The impact analysis rated the freeze risk as "low to medium", with "which tenants are not frozen" left not checked. Section 0 answers that from the code. It is not a degradation.

## 8. Evidence I produced myself

- **Read-only query on `a185-db` `test_site`:** Custom DocPerm on Attendance Request has 5 rows at level 0 (Employee, Employee Self Service, HR Manager, HR User, System Manager; `submit` only for the three HR roles). It has 3 rows at level 1 (HR Manager, HR User, System Manager), all read=1 and write=0. Custom Field `permlevel` is 1 for `alvoraa_proof_verified_by`, `_on` and `_file`, and 0 for `alvoraa_proof_required`. This matches the notes' frozen-site rehearsal. **Proven.**
- **Read-only query on 3 `hrlocal-mariadb` databases:** each has 5 Custom DocPerm rows on Attendance Request, including Employee Self Service. **Proven.**
- **Could each test ever fail?**
  - T1, T2, T3: set the three fields first with `db.set_value`, so the leak can actually show up.
  - T4: checks the permlevel and the rows.
  - T5: creates a real non-HR role with submit.
  - T6: checks the stored value.
  - T7: has a break-test.
  - The log test reads the file after a rollover, not a mocked logger. It failed on the old code (`got = []`), according to the notes.
  - None of them is hollow, as far as I can tell by reading. **Proven by reading.** I did not re-run the red/green results.

## 9. What to delete

Nothing. I checked whether the `have` pre-filter repeats `add_permission`'s own duplicate check. It does, but without it `add_permission` puts up a `msgprint` alert during every migrate. The fallback to standard `DocPerm` is needed for any unfrozen site. `PROOF_LEVEL` is used by both the field definitions and the loop.

## 10. What was done well

- **Rows follow `submit`, not a hand-written list of roles.** Approvers a tenant has granted (DTC's Location Manager) get the field without any DTC-specific code.
- **`add_permission`, not a bare insert.** It avoids the lock-out trap that `permission_health.py` documents.
- **`endpoint` is a required argument.** A future caller cannot add a silent refusal path.
- **D1 was a careful call.** Locking the manager proof fields would have quietly given the employee the wrong state through `clear_is_valid`. The slice did not do it, and `test_t7` pins it.
- **The notes are honest.** They list what was not run and why, and the three unrelated failures caused by old queue rows.

## 11. Confidence and open questions

- **Not checked:** the six real tenants' Custom DocPerm rows (section 0). DTC's HR role `submit` flags (m2). How the portal behaves in a browser for an HR User (m1). Every test run.
- **Should know:** m2's question for DTC.
- **Must know:** none. Nothing open changes the verdict.

### Subtract pass

I removed a draft finding about the `after_install` path. `add_permission` works under `in_install`, and the rehearsal covered it. I also removed a finding about Desk forms for HR. Level-1 read shows the fields as read-only, which is the intended result.
