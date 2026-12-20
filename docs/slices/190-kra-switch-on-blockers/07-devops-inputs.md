# Slice 190 - DevOps inputs

## §4 Strategy - 20 Dec 2026

**Read:** worktree `.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`, base `origin/dev` fec82d63; `00-impact-analysis.md`; slice 178 `07-devops-inputs.md` (switch lines 461-465); `.github/workflows/` and `scripts/` names. **Not read:** any site, container, `deploy/server.env`. Nothing run. Advice only; Decision column is the user's.

**Correction to the engineer's analysis (line 57).** "Administrator without a Company permission is accepted (her 20 Dec word)" is wrong. Her 20 Dec word was about Grace's Data to review page, not KRA or appraisals. Under 178 Administrator cannot open the ready list or generate appraisals. **This is an open decision, not accepted.** Decision 3 in the analysis (who generates appraisals) stays open too.

### Rows

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Install order: nothing to install.** No new app, image, volume, Compose or nginx change. Ships as a normal dev-then-main deploy of the existing app image. [Fact: analysis names only `kra_scoring.py`, `permissions.py`, `hooks.py`, tests; I did not diff the tree.] | Smallest change | none | FYI | |
| OPS-2 | **Migration: agree "none", with one check.** No DocType JSON, no field, no `patches.txt`. Before dev push, run `git diff origin/dev --stat` and confirm no `.json` or `patches.txt` is in it. Migrate still runs in the deploy and that is fine. | Analysis says none [inferred from its file list] | A stray DocType change would migrate on production | Recommend, P2 | |
| OPS-3 | **hooks.py hot file.** Two added lines (audit log query and has_permission). Fetch and rebase on `origin/dev` right before commit and again before push; read the incoming `hooks.py` diff. A wrong dotted path is the real risk: it fails at import, on every request, on every site. So the CI gate must import both functions by their hook path. | A bad path in `permission_query_conditions` breaks list views everywhere, not only this feature | Site-wide permission errors after deploy | Recommend, P1 | |
| OPS-4 | **CI gates:** (a) the existing `ci.yml` static checks and `scripts/check_app_integrity.py` before commit; (b) the engineer's tests must be break-tested (relax the lock, watch the test fail, restore); (c) a test that the audit-log hook returns `1=0` for a user with no scope. Add no new workflow. | A green test is not evidence until it failed for the right reason | Lock that never locks | Recommend, P1 | |
| OPS-5 | **Performance.** The lock adds one `exists` per cancel, restore or delete; the audit-log filter adds a subquery. Both are rare writes or admin reads. **Not measured.** I ask for one timing of the audit-log list as HR with a scope, on the local bench, against the 2.5 s page budget before dev. Do not add an index unless it misses. | Rule: no index on suspicion | none | Consider, P3 | |
| OPS-6 | **Switch-on sequence, per site, only after this is on main and deployed (three-way proof of the tag: pin file, container, file).** For DTC, then Grace separately, each on her word: (1) re-run the access-loss count (the 178 doc 09 method) on that site; non-zero means stop. (2) Run Appendix A read-only reads; she says yes per site first. (3) Her word for that site. (4) Set `kra_scoring_new_cycles` to 1 with the command pattern from 178 (`bench --site <site> set-config -p kra_scoring_new_cycles 1`, **for the user to approve**). (5) Read the key back, printing that key only (the file holds the DB password). (6) Wait over 60 s (web config cache) and check from outside. Never both sites in one step. Other tenants stay unset. | Her 17 Dec rule and her choice of DTC and Grace | A site on before its count is re-read | Recommend, P1 | |
| OPS-7 | **Before switch-on: backup is not restorable (ALV-720).** The 18 Dec finding says MariaDB 11.8 client against 10.8 server breaks restore. So a data rollback is **not available**. The switch is a config key, so reverting is cheap, but anything written under it is not recoverable by restore. | Priority 1 and 3 | Believing a rollback exists | Recommend, P1 | |
| OPS-8 | **Rollback.** Code: redeploy the previous tag with migrations off; confirm that tag exists in the package pulled from (not checked). Plan on about 7 min of wasted wait (lesson 22). Switch: `set-config -p kra_scoring_new_cycles 0`, read back, wait 60 s. Setting 0 stops new By KRA cycles; it does not undo cycles already made. | Reversibility | | Recommend, P2 | |
| OPS-9 | **Watch after deploy (first day):** error log for permission and import errors; Audit Log list opens for an HR user in each company; a cancel by an employee in a By KRA cycle refuses with the clear message; HR and manager can still cancel. After switch-on: first generated appraisal on that site, by a named HR login. | Change you cannot see working is not finished | | Recommend, P2 | |
| OPS-10 | **Open decision for the user: Administrator has no Company permission.** Options: (a) leave it, and name who generates appraisals; (b) give Administrator a Company permission per site (config, no code); (c) accept that Administrator cannot generate. Recommend (a) with a named HR login checked per site in the OPS-6 count. | Her 20 Dec word does not cover it | Nobody can generate appraisals on the day | Recommend, P2 | |
| OPS-11 | **Version rows (ALV-713).** Agree with the "probe first, change only if it leaks" plan. Probe on the engineer's own stack, not the shared bench. | Rule: measure before building | | FYI | |

### Where I agree and disagree with the engineer
- **Agree:** rung 4, no flag, no patch, no new field; switch stays site config and a separate act on her word; no new helper.
- **Agree:** Appendix A is read-only and waits for her yes per site.
- **Disagree:** the "accepted" claim about Administrator (above). Also the analysis does not say how the HR-without-scope and CXO cases are counted before switch-on; OPS-6 step 1 covers it.
- **Add:** the hook-path import check (OPS-3) and the no-restore warning (OPS-7).

**Subtract pass:** I removed a proposed extra workflow, a migration rehearsal (none needed with no schema change) and a cache or index. Nothing else to delete.

**Left behind:** this file only. No container, no config change.
