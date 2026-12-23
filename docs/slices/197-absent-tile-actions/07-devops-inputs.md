# 07 - DevOps inputs, slice 197 (ALV-756), "mark as left" from the absent tile

Sections 1 (brief), 2 (design) and 3 (requirements) together, 21 Dec 2026. Read only: this worktree, branch `slice/197-absent-tile-actions`, plus `git diff` against branch `slice/191-acting-for-a-report` (read from git, no checkout). Nothing was run on any bench, dev or production. No container was started. Labels: **proven** = I read the file named; **inferred** = follows from what I read; **not checked**.

## Bad news first

**P2 - Every "Mark left" still clears the whole site cache once, for everyone.** ALV-724 moved the clear to after the commit. It did not remove it (`alvoraa_portal/overrides/employee.py:41-48, 66-72`, proven). HR's press itself is fast. The next page each user opens right after it rebuilds its DocType metas. One press is fine. Several in a row, or a press while the site is busy, is not (OPS-1).

**P2 - The ERPNext half of the save was not read.** ERPNext's Employee code is not in this worktree (searched). I cannot say what its `validate` demands for Left (a relieving date?), or whether `update_user_status` disables the login. OPS-2 makes the engineer read it.

## What saving an Employee as Left runs (proven, by reading hooks)

| Step | What it does for a Left save | Source |
|---|---|---|
| ERPNext `on_update` (our copy) | NSM tree update, one deferred whole-site cache clear, then user update steps if the person has a login | `overrides/employee.py:66-76`, wired at `hooks.py:1293` |
| `hrms` Employee `validate` x2, `on_update` x3 | onboarding checks, document checks; approver roles (only if leave or expense approver set); a realtime refresh; onboarding summary copy (returns at once without documents) | `hrms/hrms/hooks.py:254-262`; `employee_master.py:48-98`; `employee_documents.py:299-308` |
| Portal `on_update` x8 | portal context cache for the person and their manager; **phones and invite codes blocked** (`field_checkin.py:1239`); manager permissions revoked (`manager_scope.py:168-189`); own-record rule; **open leaver reports closed, and each reporter told once in the bell** (`leaver_report.py:308-329`); photo handler (returns unless image changed) | `alvoraa_portal/hooks.py:403-436` |
| Emails | **None found** in these handlers. `_tell` at `leaver_report.py:72` I did not read to the end, so a bell-only claim is **not checked** | |
| Queued jobs | **None found** in the handlers I read. Not checked for ERPNext's own code | |

Failure half way: it is one request and one database transaction, so a thrown refusal rolls back everything, including the cache-clear queue (`employee.py:21-24`, inferred from the ALV-724 note, which cites Frappe at `database.py:1200`, not re-read here). The leaver-report and photo handlers swallow their own errors and log them (`leaver_report.py:328-329`). So **a Left save can succeed while the reporters' bell line failed**. That is acceptable; OPS-5 says to log it without a name.

## Time on a phone

- **Measured by the ALV-724 author, not by me:** one joiner press 937 ms after the fix, 2,210 ms before (three presses each, that branch's bench). It is a different save, so it is only a guide. **Mark left has no timing yet.**
- The 3G budget is 2.5 s for a page load (`nfr-budget.md`). A press is not a page load, but HR is on a laptop. The manager's "Left?" button only opens the 089 form and saves nothing here. It uses `send_leaver_report`, already limited to 10 per user (`leaver_report.py:109`), with no queue.

## Does it need a migrate?

**Expected: no, with one thing to prove.** The switch is slice 194's per-company Custom Field, added by 194's own `after_migrate` (194 spec, `02-functional-spec.md:840`). Slice 197 adds no field, no DocType, no patch, no hook, no setting. The "note on the record" (her decision 5) should be a stock Comment on the Employee, which needs no migrate. **If the engineer adds anything that needs one, say so before the strategy gate.**

## Release order and collisions

1. **194 must be on dev and on main before 197.** Without 194's field the buttons have no switch and no list to sit on. **Not checked:** 194 has no code on its branch yet (docs only, tip `ef7147ba`).
2. 197 and 191 both change `ess/portal.js`. 191's hunks are at lines 6875-8651 and 20717-21295 (Attendance and trend forms, read from `git diff`). The 089 form 197 changes (D2, D3) is at `portal.js:17603-17850`. **No overlap today, same file, so a rebase is needed.** The 194 tile's file is not yet known; if it is also `portal.js`, expect a text conflict. Rebase on `origin/dev` after each of 194 and 191 land, and read the incoming diff (CLAUDE.md section 1).
3. 197 and 191 both touch `hooks.py`; 191 adds lines in the Attendance Correction blocks (`hooks.py:306, 325, 346`). 197 should add **no** hook line (OPS-4).

## Rollback (be plain about it)

**Rolling the code back does not bring anyone back.** A person marked Left stays Left, their relieving date stays, their phones and codes stay blocked, the reports stay closed (the hook writes real rows). Redeploying the previous image tag with migrations off only removes the buttons. To turn the buttons off fast, untick 194's company box (it gates the server too, per the design, `01b-ux-design.md` section 10 item 2). A wrong person is fixed in Desk (status Active, clear relieving date) and their phone must be re-invited; that is her decision 4. **The backup restore path is broken (ALV-720, memory, 18 Dec): do not count a restore as a rollback.** Whether the rollback tag exists in the package I would pull from: not checked.

## OPS rows (Decision column is for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Time one real Mark left on the local bench with a login-holding employee and print the milliseconds. Run it twice in a row and read how long the next Home load takes. Fail the slice if the press is over 2.5 s on the local bench, or the next Home load is over 2.5 s. | Only the joiner press was ever measured, and the whole-site clear still happens. | HR presses on a busy morning and everyone's next page is slow, with no number to compare. | P2 Recommend | |
| OPS-2 | Engineer reads ERPNext Employee `validate` and `on_update` for status Left on the bench, and writes down: is a relieving date required, is the login disabled, anything queued. Put the answer in the impact analysis. | That code is not in this worktree. | The sheet's date rule, or the "login still works" surprise, is found after release. | P2 Recommend | |
| OPS-3 | One test: HR with a company box off is refused by the server, and the same call on with the box on saves status Left and the date the HR user gave. Also test the date in the past by 20 days: **nothing is recalculated** (count Attendance and Salary Slip rows for the person before and after, expect equal). | A past relieving date is the whole point of the slice. I found no handler that rewrites Attendance or slips (inferred from the hook list above, not run). | Someone assumes old months are corrected, or they silently change. | P2 Recommend | |
| OPS-4 | The slice adds no hook, no scheduled job, no queue, no Custom Field, no DocType. Write that as a footprint test, as 194 does (AC-71 pattern). | Matches "reuse 194's field". Keeps a migrate out of the release. | A "small" slice quietly gains a migrate and needs a rehearsal. | P3 Recommend | |
| OPS-5 | When the reporter's bell line fails, the log line names the case id and company, **never a person's name**. Grep the failure text. After release, watch the Error Log count for "089 leaver report" per day on dev, not names. | `leaver_report.py:329` logs the employee id, not the name (proven); the note comment must do the same. | Names in logs. | P2 Recommend | |
| OPS-6 | The note on the record (decision 5) is written inside the same save transaction, as a stock Comment, after the status change. Test: a refused save leaves no note. Test: the note carries the HR user, the tick wording and the time, and no reason text. | Otherwise a note can exist for a save that did not happen. | A false audit line. | P1 Recommend (counsel needs it) | |
| OPS-7 | Double press: two requests within a second for one person must end with one note and one Left. The 089 code already locks the row for reports (`leaver_report.py:152`); the HR path should read the status inside the save and answer "already left" for the second. | Phones double-tap on slow answers. | Two notes; an HR user sees an error on a success. | P2 Recommend | |
| OPS-8 | Give the HR call a 10-second client limit like 194's OPS-9, and make the sheet show "Could not save, check the list before trying again". Disable the button while it is in flight. | `send()`/`gpFetch` have no time limit today (194 §2). On a hang HR presses again. | Repeat presses; per-IP limit 120 a minute (`nginx.conf:347`, from 194's note). | P2 Recommend | |
| OPS-9 | After release, check on dev only: status counts of Left per company before and after one test press (count, not names), the phones for that test person show blocked, the open report closed. Release gate: dev's Deploy log lists the same image tag on every app container (lesson 2). | Proves landing three ways, not "green". | A green deploy of the wrong tag. | P2 Recommend | |

## Not checked

- ERPNext Employee code (OPS-2). `_tell` full body. Whether Employee or Company keeps change history (194 spec says check). 194's code (not written). Production state, dev state, container tags, disk. Message-queue effect on Redis size from one press: expected zero (no job found).

## Subtract pass

Removed from my draft: a rate limit on the HR call (the 10 a user limit exists on the manager path and HR is a few people), a nightly job to catch missing notes, a separate dashboard for Left counts, and a rehearsal on a copy (no migrate, so `REHEARSAL.md` does not apply unless OPS-4 fails). Kept nothing for "later".

**Correction (21 Dec 2026, checked in git):** slice 194's branch already carries its code, not only documents. The tile is in `absent_without_leave.py`, `home.html` and the `aw` block of `portal.js`. Slice 197 edits that same block, so it is built on top of 194's branch, after 194 is finished.

**Correction (21 Dec 2026): OPS-6 and the "one transaction" claim are replaced by SEC-6 in `01c`.** Read in the pinned Frappe source, not run: marking a signed-in person Left signs them out, and Frappe commits at that point, before the save has finished. So a later failure does not undo the Left. The note on the employee's record is written before the save, not after, and the screen must not say "Nothing was changed" after a crash.

---

# Section 4 - Strategy (22 Dec 2026)

Read: worktree `.claude/worktrees/197-absent-tile-actions`, branch `slice/197-absent-tile-actions`, HEAD 88cc7d35, after `git fetch`. `git merge-base HEAD origin/dev` = 15dffc80 (proven), so 194's tip is in this branch and in `origin/dev` (0e94eca4, one commit ahead: ALV-766, joiner document types). Also read: `00-impact-analysis.md`, `02-functional-spec.md` (her N1-N3 yes), `absent_without_leave.py:36-56`, `scripts/run_dom_tests.js:279`. Nothing was run. No bench, dev, production or container was touched. Labels: **proven** = read the file named; **inferred**; **not checked**.

## Bad news first

**P1 - A code rollback cannot undo a Left.** Redeploying the old tag removes the buttons only. People already marked Left stay Left. Treat the first dev press as one-way, and use a made-up person.

**P2 - Not measured: the press time and the migrate effect.** The 2.5 s figure is the engineer's count of statements, not a timing (his section 9). OPS-1 stays open until the build is timed.

## Install order

1. Ship **194 first or together** (it already is on `origin/dev`, proven by `merge-base`). 197 sits on 194's tile and its Company switch. Nothing else must go before it.
2. 197 adds no hook, DocType, patch or field (engineer's section 6; I will test it as a footprint, OPS-4). One deploy to dev, then one to main. No new service, queue or image change.
3. Before the first dev press: rebase on `origin/dev`, read the incoming diff aloud (ALV-766 touches no file 197 touches except two comment lines in `hooks.py`, per the engineer, **not re-checked by me**).

## Migrate risk

- The new help sentence lives in `HELP` (`absent_without_leave.py:38`) and reaches tenants through `after_migrate` -> `create_custom_fields` (`:44-55`, proven). **Not checked:** that `create_custom_fields` overwrites the description of a field that already exists (engineer's A3). The Frappe source is not in this repo and I will not open a container.
- Cost of that gap is small: the old help text stays on the Company form, nothing breaks. The sentence is a counsel-visible warning, so check it.
- **Check, on dev after the migrate:** read the Company field's description back (Customize Form or a read-only query) and confirm it holds the new sentence. If not, one extra line in `after_migrate` fixes it, as A3 already says.
- Does every deploy migrate? Dev: the plan step writes `migrate=true` (`deploy.yml:167`, proven for that line; **not checked** for each branch case). So the help text lands on dev's deploy. For main, confirm the run's `migrate` output when the user approves it.
- No rehearsal (`REHEARSAL.md`) needed while the footprint test holds: no schema change.

## CI gates and the pinned lists that move

| Pinned item | Moves | Note |
|---|---|---|
| `EXPECTED_BROWSER_TESTS` (`run_dom_tests.js:279`, proven = 76) | 76 -> 77 only if a new DOM file is added | One file add = +1. Update the number **and** the file list and its comment, in the same commit. If two DOM files, 78. |
| Endpoint registry (`test_frame_endpoint_registry_034.py`) | New row for `mark_left_from_absent_list`; the declared-reads tuple for `absent_without_leave.py` grows | Take the counts from the AST scan the test prints, not from the engineer's "roughly +4/+1/+1". `ignore_permissions` stays 0. |
| `test_absent_194_access.py::test_keys_are_the_allow_list` (`:207-220`) | Top-level and row key sets grow | Break it on purpose after the edit (CLAUDE.md 0.5): remove a key, watch it fail, restore. A test that still passes after a new key leaks is the risk (names, who reported). |
| `test_absent_194_own_line_and_budget.py` | Does not move | Agree with the engineer: it counts only inside `lists_for`. Add the flat whole-call test he proposes. |
| `portal_leaver_report_089_test.js:105-106` | Edited (empty date default, N1) | Also `portal_absent_194_test.js` (row shape). |
| `test_portal_call_paths` | Must pass | New call must be whitelisted POST. |

Run **every CI group on an empty site** before the dev push (memory, 21 Dec). Dev's deploy is not gated on CI, so a red CI after push still deploys.

## After 194, and the ordering with others

- 194 is already on dev, so 197 is a normal second slice on the same tile. Same files (`absent_without_leave.py`, `aw` block of `portal.js`, `panels.css`). Fetch and rebase before building and again before every commit. One push to dev for the whole 197, not revisions (CLAUDE.md section 1).
- Do not push to dev while 194's own deploy run is still going (a new push cancels it, lesson from 10 Sep).
- 197 must not go to main without 194 on main, or the buttons have no switch. Check `main` for 194 before release readiness; the engineer says he did not check `main` (A5).

## Rollback

| Want | Do | Does it undo a Left? |
|---|---|---|
| Stop more presses fast | Untick the company's Absence Follow-up box (gates the server too, per 01b section 10, **not re-read by me**) | No |
| Remove the buttons | Redeploy previous image tag, migrations off. For main: the tag must exist in the package the server pulls from (lesson 20), and a deploy takes about 7 min (lesson 22) | No |
| Fix a wrong person | Desk: status Active, clear the relieving date, re-invite the phone (her decision 4). The login switches back on only if someone re-enables it | Only by hand, one person at a time |

Plan for it: before the first dev press, write down the person's Employee id so the undo is ready. On production, the database backup restore is still broken (ALV-720), so there is no restore to lean on. Do not promise one.

## Where I agree and disagree with the engineer

| | Engineer | Me |
|---|---|---|
| D1: catch ERPNext's HTML "still reporting" message | Add a four-line catch | **Agree.** The names leave the building otherwise, and the count check covers only the normal case. Condition: the catch must not swallow other refusals, and the test must feed it the real HTML shape. |
| D2: Left saved, login back on after a failed later hook | Accept, log one line, note in release notes | **Agree to accept, disagree that the release note is enough.** A leaver who can still sign in is a security matter, and a note nobody re-reads will not find them. Add two cheap things, no new code path: (a) the log line is written at error level with employee id and company, never a name, so it shows in the existing Error Log (OPS-10); (b) the dev and production test list gets one read-only check: Left people with a login still enabled, as a count. That uses the "check 3 ways" habit and is a query, not a job. Do not build a scheduler or a second write. |
| D3: 2.5 s exception for this call | Name it | **Agree, with a measured gate.** The 500 ms budget is for stock reads (`nfr-budget.md`, not re-read today). One press that clears the whole site cache and saves two Users cannot meet it. Written exception only counts if OPS-1 prints a real number on the local bench and it is under 2.5 s; if it is not, the slice fails, not the number. |
| Every User save queues stock `create_contact` | Corrected (his finding 4a) | **Agree.** One or two jobs per press, no own job. `default` queue; not checked that a worker listens on it today. Month-end: still one press at a time, so fine. |
| Empty date refused on the server (D4) | Include | Agree. |

## New and changed OPS rows (Decision column is for the user)

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-10 | The D2 log line is error level, employee id and company only. Test greps it for a name. | An Error Log entry is the only existing place HR or the user would look. | A leaver with a live login and no trace. | P2 Recommend | |
| OPS-11 | After the dev deploy, run one count: employees with status Left and an enabled user, per company (count only). Expect 0 for the test press. | D2 is "rare", but nobody has measured it. A count proves it. | Silent login left on. | P2 Recommend | |
| OPS-12 | After the dev migrate, read back the Company field description and say the value you read. | A3 is not checked. | Old privacy wording stays on the Company form. | P3 Recommend | |
| OPS-13 | Update `EXPECTED_BROWSER_TESTS` and the file list together; say the new number in the commit. | Pin is exact (`run_dom_tests.js:290`). | CI red for a count. | P3 Recommend | |
| OPS-1 | Still open: time the press and the next Home load on the local bench. | Not measured. | See D3. | P2 Recommend | |

OPS-1 to OPS-9 from sections 1-3 stand; OPS-6 and the "one transaction" claim stay replaced by SEC-6.

## Not checked

`create_custom_fields` update behaviour. `main` having 194. Whether each deploy path migrates. Disk headroom, container tags and production state. Whether a worker listens on the queue `create_contact` uses. `nfr-budget.md` figures re-read today (quoted from earlier sections). The engineer's ERPNext reads (made in container a194, I did not repeat them).

## Subtract pass

Removed from my draft: a second DOM-test file, a nightly job for the D2 count (a one-time dev query instead), a rehearsal on a copy, an alert rule for Left counts, a separate rollback runbook. Removed nothing else; the OPS rows above are all checks, no new moving parts.

---

# Section 5 - Release readiness (22 Dec 2026)

Read: worktree `.claude/worktrees/197-absent-tile-actions`, branch `slice/197-absent-tile-actions`, HEAD 599e7857 (proven, `git rev-parse`). After `git fetch`: `origin/dev` = e6b5af8e (the base, dev has not moved), `origin/main` = 17e66780 (proven). Files read: `deploy.yml` (plan step, lines 106-167), `scripts/run_dom_tests.js`, `absent_without_leave.py` (the new call, lines 544-625), `04-test-report.md`, `00-impact-analysis.md`. **Nothing was run on any bench, dev or production. No container was started or touched.** Labels: **proven** = read or counted in this session; **inferred**; **not checked**.

## Bad news first

**P1 - 194 is NOT on `main`.** `git ls-tree -r origin/main` finds no `absent_without_leave.py` (count 0, proven). Section 4 said "check main for 194"; this is the answer. So the main release is not "197 alone". It brings the absent tile (194, off by default) **and** 197 **and** everything else on `dev`: **67 commits** are on `dev` and not on `main` (`git rev-list --count origin/main..origin/dev`, proven). Two DocType `.json` files differ between main and dev (`alvoraa_payroll_rule_set.json`, `employee_document_type.json`, proven by name), so that release has a real schema migrate that is not 197's. **Do not describe the main release as "a small change". Run the migrate rehearsal for the whole dev-to-main step (see 3).**

**P1 - The press time is not measured and cannot be, here.** The only press timed so far ran past 10 s on a Mac at load average about 30 (`04-test-report.md`, section 5). That number says nothing about dev. Her rule stands: slower than 2.5 s does not go to main. Main waits for the dev numbers in section 6.

**P2 - Full CI is the only proof for about 400 test files.** The tester ran every touched module by name, not the six CI parts (part 1 alone ran 25 minutes and was not finished). Parts 5 and 6 hold none of the touched modules (the tester's claim, not re-checked by me). Dev's deploy is not gated on CI (memory, 21 Dec), so a red CI after the push still deploys.

## 1. What a deploy of 197 adds (proven unless marked)

| Question | Answer | Source |
|---|---|---|
| New field, DocType, patch, hook, fixture? | **None.** `git diff origin/dev...HEAD --name-only` shows no `hooks.py`, no `patches`, no `fixtures`, no `.json`. | git diff, run today |
| New endpoint | One: `mark_left_from_absent_list`, `@frappe.whitelist(methods=["POST"])` | `absent_without_leave.py:124` of the diff |
| Migrate effect | The Company help text (the new privacy sentence) is the only thing migrate touches. It rides 194's existing `after_migrate` field list. | Section 4; tester read it back on a **fresh** install, `04-test-report.md` row 53 |
| Help text on a tenant that **already** has the field | **Inferred, not checked:** `create_custom_fields` may leave an existing field's description alone. Read it back on dev (OPS-12). | Section 4 A3 |
| New queue, job, container, volume, image change | None | footprint test (4 OK, tester) |
| Image tag | `dev-<7 sha>` of the pushed dev commit (`deploy.yml:156-165`, proven) | |

Every deploy sets `migrate=true` on the workflow_run path (`deploy.yml:167`, proven for that line). So dev's deploy migrates by itself. **Not checked:** the production run's migrate output; read it in the run log.

## 2. Rollout, shortest safe path

1. **Local (done).** Branch tip 599e7857. Nothing else is owed locally except the commit of this file.
2. **Before the dev push (user's word).** `git fetch origin dev`; if dev moved, `git rebase origin/dev` and read the incoming diff aloud (CLAUDE.md section 1). Then **one** push of the whole slice (CLAUDE.md: never several revisions).
3. **CI after the push: watch it with one `gh run watch`, never two** (memory: secondary limit). Do not push again while it runs (a new push cancels it).
4. **Dev deploy** runs by itself after "Build Image" succeeds. Read the section 4 post-deploy checks and the section 6 re-time.
5. **Main only after** (a) CI green on the dev commit, (b) the dev numbers in section 6 are all under 2.5 s, (c) she says "push to main", (d) the migrate rehearsal of dev-to-main has passed (section 3), (e) the night window (memory: main pushes at midnight or early morning IST, still her word).

## 3. Migration dry run (for the main step, because it is 67 commits, not one)

197 alone needs no rehearsal. The main step does, because of the two `.json` changes and 194's Custom Field (all proven above to differ; their effect on migrate: **not checked**). Use `REHEARSAL.md` as written: a throwaway stack that cannot reach production, a **copy** of a live database, then `bench --site <copy> migrate`, then read back: (1) migrate exits 0 and prints no traceback, (2) the Company `alvoraa_absence_follow_up_on` field exists and its description ends with the new sentence, (3) the tick is **0 / unticked** on every company of the copy (switch off by default, per 194), (4) wall-clock time of the migrate, written down. **I have not run it. Not checked: that REHEARSAL.md still matches the current stack names; read it before the run.** Needs the user's word and a copy of a database (a data-handling step, hers to approve).

## 4. Deploy commands

**None for the user to run by hand.** The deploy is the workflow (`deploy.yml`); I know no command that replaces it, and CLAUDE.md section 2 makes every one of the following **need her approval**. Marked clearly:

| Step | Command | Who | Status |
|---|---|---|---|
| Push to dev | `git push origin slice/197-absent-tile-actions:dev` after the rebase check (or the fast-forward route she uses) | **For the user to approve** | not run |
| Watch CI | `gh run watch <id>` (one only) | user or session | not run |
| Dev deploy | automatic. If it must be started by hand to exercise dev's copy of the workflow: `gh workflow run Deploy --ref dev` (lesson 14) | **For the user to approve** | not run |
| Main | merge/push `main`, her explicit word, night window | **For the user to approve** | not run |

Note on reading the run: **Deploy is a `workflow_run` from main's copy, so the run list shows main's SHA as `headSha`.** Read the real image tag `dev-<7sha>` in the logs ("Migrations" echo near `deploy.yml:207`, and the pin step), not the run's headSha. For the main release the tag is `prod-<7sha>`.

## 5. Post-deploy checks (read-only; **for the user to approve on dev**, and none on production by me)

Prove the landing three ways, not "green" (lesson 2, `deploy-pipeline-traps`): **(a) the pin file**, **(b) the container**, **(c) the file itself**.

| # | Check | What to read | Pass |
|---|---|---|---|
| 1 | Pin file | `.image.dev.env` on the dev stack names `dev-<7sha>` of the pushed commit | same tag |
| 2 | Containers | every app container of project `devstack` (`backend`, workers, scheduler, socketio) reports that same tag (`docker ps --format ...`; **`docker top` too**, lesson 15, not `Up` alone) | all equal |
| 3 | The file | in the backend container, `grep -c mark_left_from_absent_list` on `absent_without_leave.py` | 1 or more |
| 4 | Assets (the classic lie) | compare `assets.json` in the **sites volume** with the image's own; the new JS lives in `portal.js` | same hash names |
| 5 | **OPS-12** Company help text | read the field's description on dev (Customize Form or a read-only query) and **write the string you read** | ends with the new sentence; else one extra line in `after_migrate` (A3) |
| 6 | **OPS-13** DOM count | in the CI log: "DOM tests: 77 run, 0 not run, 0 failed" (tester saw this locally, proven in the test report; CI is the proof) | 77 |
| 7 | **OPS-5 / OPS-10** Error Log | after the scheduler has flushed (wait one tick, about 4 min, memory), count Error Log rows titled `absent_without_leave: Mark left did not finish` and `... could not be built`, and **grep their text for a person's name** | 0 rows; any row names an id and a company only |
| 8 | **OPS-9** Left counts | count (not names) of Left per company before and after the test presses in section 6 | rises by exactly the presses made |
| 9 | **OPS-11** read-only count of Left employees whose login is back on | One query, count per company. **Not run;** I wrote it from standard Frappe names (`tabEmployee.status`, `.user_id`, `tabUser.enabled`) and **have not checked them on dev**: `SELECT e.company, COUNT(*) FROM tabEmployee e JOIN tabUser u ON u.name = e.user_id WHERE e.status='Left' AND u.enabled=1 GROUP BY e.company` | expect no row for the test people. **Old Left people on dev may show up; compare with the "before" count taken before the deploy, do not read a non-zero as 197's fault** |
| 10 | Switch still off elsewhere | the Company tick is unticked on every tenant except where she turned it on | unchanged |

Take the "before" counts (checks 8 and 9) **before** the deploy, from the same query, and write the date and time.

## 6. Dev re-time of the press (**needs her word: it changes dev data**)

Her rule: a press slower than 2.5 s does not go to main. Each press makes that person **Left**, so every timing is a one-way change to a dev tenant. Use made-up people only. She said yes to "re-time it on dev after release"; **the data change itself (making people, ticking the Company box) is still a dev data change, so ask once, at the time, in these words.**

**Needs, and what I do not know:**
- A company on dev with `alvoraa_absence_follow_up_on` ticked (tick = a dev config change). **[ASSUMPTION]** PPJ on `dev.alvoraa.co` (memory: dev tests use PPJ). **Not checked:** that it exists or is already ticked.
- 4 made-up employees, names starting `ZZ Timing`, each showing on the absent list. **Not checked: what makes someone appear on the tile** (194's absence rule). The engineer must name the minimum rows (Absent days, no leave) before this starts. If it needs Attendance rows, those are dev data too and are covered by the same word.
- Two with a **live session** (a User linked to the Employee, signed in once in a private window and left open: this is the slow path, the sign-out commit and a second save), two **without a login** (the fast path). Four presses is enough: it gives two of each kind, matching the tester's plan.
- An HR user who passes `_is_confirmer` (the confirm role) and is not one of the four.

**Steps (all for the user to approve; I did not run any):**
1. Write the "before" counts (section 5 checks 8 and 9). Write the 4 Employee ids on paper first: **that list is the undo.**
2. Create `ZZ Timing 1..4` (Desk, Employee, status Active). For 1 and 2 create a User, enable it, sign in once in a private window, leave the tab open.
3. As the HR confirmer, open Home on a phone-sized window (or the real phone on mobile data, which is the honest test) with DevTools **Network** open, "Preserve log" on. Throttling: leave it off for the first run, then repeat the last press set with "Fast 3G" if she wants the 3G number.
4. Press **Mark left** on `ZZ Timing 3` (no login). Read the **Time** of the `mark_left_from_absent_list` request in Network (total ms, not "Waiting"). Write it down.
5. Press the same on `ZZ Timing 4`. Write it down.
6. Press on `ZZ Timing 1` (live session). Write it down. Then **at once reload Home** and write the ms of the Home page's own load (the whole-site cache clear makes the next page the slow one; this is the OPS-1 "next load" number).
7. Press on `ZZ Timing 2`. Write it down and reload Home once more.
8. Repeat step 6's Home reload **one more time** to see the cache is warm again.

**Pass/fail (the 2.5 s rule):** every one of the four press times, and the first Home load after a press, are **under 2.5 s**. If any is over: **it does not go to main**; stop, report the four numbers and the load average of the dev server, and hand it back to the engineer. **Do not average.** One slow press fails. If the browser's 10 s limit fires (the Mac case), that is a fail, and the P3 in the test report (list is not refreshed afterwards) becomes real.

**Read back after each press** (write the value read): status `Left`, relieving date equals the date typed, one Comment on the Employee, the User `enabled = 0` for 1 and 2 (this is OPS-11), an Error Log row count of 0 (section 5 check 7).

**Undo (per person, by hand, from the paper list):**
1. Desk, Employee: status `Active`, clear the relieving date, Save.
2. For 1 and 2: Desk, User: tick `Enabled`. (Left disables it; Active does not switch it back, proven in the impact analysis.)
3. Phone blocks and open reports: only if a test made them; there were none. Re-invite not needed for made-up people.
4. The Comment on the Employee stays (an honest record). Delete the four made-up people later only if she wants; leaving them as Left is simpler and removes the one-way worry.
5. Untick the Company box if it was ticked just for this test, and read it back.
**This undo is by hand and one person at a time, and I have not run it.**

## 7. Rollback

| Want | Do | Does it bring anyone back? | Proven? |
|---|---|---|---|
| Stop more presses at once | Untick the Company's Absence Follow-up box; read it back | **No** | Server gate per `01b` section 10, **not re-read** |
| Remove the buttons | Redeploy the previous tag with migrations off (`workflow_dispatch`, `run_migrations=false`, `deploy.yml:47`) | **No** | **Not checked** that the previous tag exists in `alvoraa-app` (lesson 20); it takes about 7 min (lesson 22) |
| Fix a wrong person | the undo in section 6 | Only by hand, one person | |

**There is no restore to lean on:** production still has the broken backup path (ALV-720, memory 21 Dec, production on MariaDB 10.8.8). Do not offer a restore as a rollback. For main, the previous tag is **`prod-<sha>` of the run before this one**; read it from `.image.env` **before** the deploy and write it in the plan. **I could not check it** (no production access, by rule).

## 8. Monitoring and alerts

Nothing new is built (subtract pass). The existing signals are enough:
- Error Log title `absent_without_leave: Mark left did not finish` is the only new failure mode; one row means a leaver may still sign in. Check it **once a day for a week** after main (not an alert, a look).
- The OPS-11 count above, run once after dev and once a week after main.
- `worker-health.yml` already exists for dead workers (lesson 15); `create_contact` jobs come from stock User saves and use the `default` queue (**not checked** that a worker listens on it today; check `rq:workers` before month-end presses).
- Capacity: one press at a time by HR, so month-end load is a handful of presses (estimate, not measured). The whole-site cache clear is the cost, not a worker.

## OPS rows added or moved

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-14 | Do not release 197 to main alone. Plan the main step as "67 commits, migrate with two DocType changes", rehearse it on a copy. | 194 is not on main (proven). | A schema migrate nobody rehearsed, on the live tenant. | **P1 Recommend** | |
| OPS-15 | Write the previous `prod-<sha>` tag and confirm it exists in the package before the main deploy. | Rollback is "redeploy that tag" (lesson 20). | A rollback to a tag that cannot be pulled. | P1 Recommend | |
| OPS-16 | Take the "before" Left and Left-with-login counts on dev before the deploy. | Without them a later count cannot be read. | A false alarm or a false all-clear. | P2 Recommend | |
| OPS-1 | **Open until section 6 prints four numbers.** | Not measured. | See top. | P1 (blocks main) | |
| OPS-5, 9, 10, 11, 12, 13 | Are the rows 7, 8, 9, 5, 6 in section 5; **unrun**. | | | as in section 4 | |

## Not checked

The REHEARSAL.md match to the current stack. The previous production tag and its presence in the package. Whether each deploy path migrates (read only the dev/test/main automatic line). Disk headroom, container tags, worker registrations on dev or production. What puts a made-up person on the absent list. That the standard table and field names in the check-9 query are right. Whether `create_custom_fields` updates an old description. `nfr-budget.md` figures re-read today (quoted from earlier sections).

## Subtract pass

Removed from this draft: a second rehearsal for 197 alone, an alert rule or scheduled job for the OPS-11 count (a look once a day for a week instead), a 3G throttle as a required step (kept as optional), a separate rollback runbook. **Kept** the 4-person timing: fewer than two live-session presses would not test the slow path.

---

## 7. Results, 23 Dec 2026 (run by the session, not the DevOps agent)

**Post-deploy checks on dev (read-only, dev image `dev-99cfc7e`, which holds 194 and 197).** Proven by a query on each dev tenant:

| Check | dev.alvoraa.co | ppj.dev | amata.dev |
|---|---|---|---|
| OPS-12 Company help text ends with "HR must confirm every case and tick that the written notices were sent." | yes | yes | yes |
| Tick on (should be 0) | 0 of 1 | 0 of 2 | 0 of 1 |
| OPS-5 / OPS-10 Error Log rows from absent_without_leave | 0 | 0 | 0 |
| OPS-11 baseline: Left employees with an enabled login | 0 | 0 | 0 |

OPS-13: the dev CI log for ba9ba4ad says "DOM tests: 78 run, 0 not run, 0 failed" (proven).

**Migrate rehearsal, main to dev (OPS-14), on a copy.** My own Mac stack `a194-bench`, site `rehmig.localhost`, from the DTC backup of 21 Dec 2026 07:38 (the one already approved for 194's Step 0). Emails muted and scheduler paused on the copy.
1. Restore needed the known dump fix: drop the `NOTE_VERBOSITY` lines (a newer dump tool than the database). Exit 0, 81 s.
2. Migrate with **main** code (55aff4c2), to stand where production stands: exit 0, 74 s.
3. Migrate with **dev** code (99cfc7eb, 125 commits ahead of main): **exit 0, 51 s, no traceback, no orphaned DocType of ours.**
4. Read back after step 3: Employee 654, Attendance 62,567, Employee Checkin 82,597, User 560, Company 1, rule set 1 — all unchanged. Employee Document Type 9 → 12 (the joiner types). Custom Field 367 → 369. The Company tick `alvoraa_absence_follow_up_on` exists, ends with the new sentence, and is 0. Rule set child rows intact (12 slabs, 4 rates, 3 leave classes, 4 categories, 3 overtime bands).
**Not covered:** this is a 21 Dec copy, so changes made on live DTC after that are not in it (for example ALV-775's new category row). The other five production sites were not rehearsed.

**OPS-15 rollback tag.** Production runs `prod-55aff4c`. The image is on the server's disk (`docker image ls`, proven), so a rollback can use it without a pull. The package itself was not checked: the gh token lacks `read:packages`.

**194 re-time of HR's list on DTC-size data** (rehmig, dev code, tick switched on for the copy only, then off; an HR Manager login; machine load about 9): Home view median 1,204 ms, first call 2,779 ms; list A median 1,190 ms; list B median 813 ms. **Still over the 500 ms budget.** 20 queries, 839 ms in the database. The two biggest: the machine-down day check reused from Data review (462 ms) and the attendance read (352 ms). No code changed.

**Dev re-time of the press (section 6), 23 Dec 2026, her yes the same day. FAILED.** Four made-up "ZZ Timing" people on dev.alvoraa.co (company AllaboutHR, tick switched on for the test and off afterwards, read back 0), plus a made-up HR login. Real HTTPS requests from a Mac, dev load about 2.4. Press, no login: 1,360 ms and 3,480 ms. Press, live session: 9,084 ms and 3,909 ms. Home load after a live-session press: 3,527 ms and 3,175 ms. Read back: all four Left, relieving date 12 Dec, one Comment each, logins disabled, sessions 0, Error Log 0. **Per her rule this does not go to main.** Speed-fix strategy: `08-speed-fix-strategy.md`.

**Dev re-time after the speed fix (dev-9c4ceb5), 23 Dec 2026, her word "push to dev and re-time it".** Dev load about 2.0-2.5. Read back for all 12 made-up people: Left, 12 Dec, one Comment, login off, sessions 0; 0 Error Log rows from the new code (25 rows in the hour were one deferred batch: 8 refusals from the morning's first attempt, before the made-up logins had a chosen password, and 17 "Session Stopped"). Tile switched off again, read back 0.

Run 1, presses back to back (people 5-8, the same method as the morning):

| Press | Morning (dev-99cfc7e) | After fix (dev-9c4ceb5) |
|---|---|---|
| no login, first press | 1,360 ms | 1,698 ms |
| no login | 3,480 | 3,018 |
| live session | 9,084 | 4,462 |
| live session | 3,909 | 2,869 |
| Home after a live-session press | 3,527 / 3,175 | 3,155 / 4,081 |

Run 2, Home loaded twice before each press, as an HR person does (people 9-12): **1,782 / 2,017 / 2,489 / 2,220 ms, all under 2.5 s.** Home after a live-session press: **3,244 / 3,054 ms, over 2.5 s.**

Reading: a press right after another press pays to rebuild the site cache the earlier press cleared (ALV-724 queues a whole-site clear on every Employee save). A single press from a warm Home passes. **The first Home load after a press still fails the rule** (about 3.1 s), and so do back-to-back presses. Decision is hers.

**Her decision, 23 Dec 2026: "accept the 3 second wait, ticket the bigger fix".** The 3-second first page after a press is accepted for main. Narrowing the whole-site cache clear on every Employee save is its own ticket, ALV-782, not started. Main still needs her word in the night window, plus the open 194 items (Back after logout on a real phone, her phone-layout decision).
