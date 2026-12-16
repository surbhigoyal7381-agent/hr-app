# 07 - DevOps inputs, slice 181-deduction-limit (ALV-704)

## §1 Brief - 16 Dec 2026

**Read:** worktree `.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, SHA `9df083e16` (source files only). Not checked: any bench, dev or production site, any container. Advice only.
**Tier (usage-discipline):** 1 (pay and money, plus a migrate). Not set by me; stated for the brief.

**Bottom line:** no new container, queue, job or dependency. It is one Company field and one extra check in the Salary Slip validate hook. **Feasible and cheap.** Two things must be designed in, not added later: one summary message for a bulk run (not one per slip), and the field's default.

### What it adds to run

| Item | Reading | Label |
|---|---|---|
| New moving parts | None. No worker, queue, scheduler job, volume or package. Rung: configuration plus a few lines in an existing hook | inferred (from the files below) |
| Existing Salary Slip hooks | `validate`: `payroll_slip.on_salary_slip_validate`, then `held_day.deduct_held_days`. `on_update`: `post_slip_notes`. `before_submit`: grooming check, `punch_fix.refuse_slip_while_unconfirmed`, `advance_loans.check_slip_matches_report` (`hooks.py` lines 165-185) | proven (read) |
| The slip already carries a similar check | `check_slip_matches_report` already sums `Advance Recovery` + `Loan EMI` rows from `doc.deductions` (`COMPONENTS`, `advance_loans.py` 1830, 1896). The new check can reuse that sum idea with `Loss Recovery` added | proven (read) |
| Loss Recovery is a real component | `LOSS_COMPONENT = "Loss Recovery"` (`advance_opening.py` 56). It is NOT in `COMPONENTS`, so the existing sum would miss it | proven (read) |
| `alvoraa_adv_cap_pct` | A Company Float, label "Advance limit (% of monthly pay)" (`advance_loans.py` 130, 274). It is a different limit: it caps a new advance request against pay, and it is empty by default. **Do not reuse it.** Two settings with near-identical labels will be confused by HR. Give the new one a label that says "payslip deduction warning" | proven (read); the confusion risk is inferred |

### Rough run cost

- **Per slip:** the check needs deductions (already in memory on `doc`), gross pay (already on `doc`) and the company percentage. Company values can be read with `frappe.get_cached_value`, so **0 extra queries per slip** if done that way. Written with a plain `frappe.db.get_value` it is 1 small indexed query per slip. Either way it is tiny beside Frappe's own slip work. Estimate; not measured. Label: inferred.
- **Bulk run of a few hundred slips (Grace):** at most a few hundred extra primary-key reads, i.e. well under a second in total. Estimate. Not timed. Budget to hold: NFR report/dashboard <= 3 s or background (`nfr-budget.md` §2); slip creation by Payroll Entry already runs in the background.
- **Money:** nil. No new infrastructure.
- **Do not** call `rule_set_for` first as a gate: it does a `get_value` per call. DTC has no payroll in Alvora yet, so the warning must work for companies without a rule set (Grace). Not checked: how Grace's slips are created in practice.

### Red flags

1. **msgprint flood (P2).** Frappe raises a popup per `msgprint`. Payroll Entry creates slips in a background job, so messages go to a user's realtime channel, not a screen. Hundreds of "limit exceeded" messages would be noise, and could slow the browser. **Recommend:** on the slip form, one `msgprint` (or a form banner) only when a user opens or saves one slip by hand. In bulk creation, add nothing per slip. Keep the warning as a note on the slip (the same way `post_slip_notes` posts a comment in `on_update`, because a new slip is not in the database during validate) and give HR one count on the Payroll Entry ("12 slips are over the limit"). Label: inferred from how `post_slip_notes` works; the flood itself is not tested.
2. **A comment per slip is also a write per slip.** `doc.add_comment` inserts a Comment row. Fine for hundreds, but on every re-save it can repeat. **Recommend:** write the note only when the over-limit state changes, or do not write a comment at all and show it from a computed value. Not measured.
3. **The warning must never raise.** Existing code is careful here ("a slip that cannot be produced is a person who cannot be paid", `payroll_slip.py` 349). Wrap the new check the same way, and log only the slip name, never amounts or the employee. Label: proven (the pattern is in the file); the new code does not exist yet.
4. **Validate runs twice** (on save, and again on submit, per `held_day.py` 699). The check will run on submit too. It must be safe to repeat and must not block submit. Label: proven (read).
5. **Gross pay can be 0 or empty** (new joiner, all-absent month). Divide-by-zero would break a slip save. Recommend: skip the check when gross is 0 or less. Inferred.
6. **Payroll Entry warning:** the user decided it shows there too. Payroll Entry has no deductions of its own, so the count has to come from the slips it made. That is a query over those slips. Do it once at the end of the entry, not per slip. Not checked: how Payroll Entry exposes its slips in this hrms version.

### Migrate risk, new Company custom field

- **Pattern exists:** Company fields are created by a `Custom Field` list in `advance_loans.py` (the `"Company"` block, line 266 on), run from `after_migrate`/`after_install`. Add the new field to that same list. Proven (read); that it runs on every migrate is stated in the file's own header, not run by me.
- **Risk is low for the column:** adding one Float column to `tabCompany` is a quick schema change on a table of a few rows per tenant. Inferred; not timed. It is not a table-lock concern at this size.
- **The real risk is the default.** The user wants 50% by default. A Custom Field `default` only fills a new Company form. **Existing companies get an empty value**, which reads as 0 or "off", unless code treats empty as 50. Recommend: the code reads empty as 50 (the same way `DEFAULT_ACCEPT_DAYS = 7` works at `advance_loans.py` 143), so no data patch is needed. A patch that writes rows is a one-way step and would need a dry run on a copy. Choose one in the strategy; my recommendation is "empty means 50", no patch.
- **Do NOT add it to `POLICY_FIELDS`** (`advance_loans.py` 148). That tuple decides which companies "have a policy" at all; the file's own comment on `PAYOUT_MODE` says a default there must not put every company in scope (SEC-9). Putting the new field there could switch the loans policy on for every company. Proven (read).
- **Deploy path is the usual one:** local, then dev, then main, each only on the user's word. A migrate on dev goes through `REHEARSAL.md` first. Not read by me in this section; to be done in §5.
- Setting a "0" to turn it off: say in the field's description what empty and 0 mean. Inferred.

### Questions for the user (smallest set)

| ID | Question | My default |
|---|---|---|
| Q1 | Does "empty" mean 50, or should a patch write 50 into every company? | Empty means 50. No patch. |
| Q2 | In bulk creation, is one count on the Payroll Entry enough, or does HR need the names of each person over? | Count plus a list on the slip itself. |

### Decisions table

| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | Add the field to the existing Company custom field list; do not touch `POLICY_FIELDS`; do not reuse `alvoraa_adv_cap_pct` | A look-alike setting and a policy tuple both have silent side effects | HR confuses two limits; loans policy switches on for every company | P2, Recommend | |
| OPS-2 | Code reads empty as 50; no data patch | No one-way row writes; no dry run needed for data | Existing companies get no warning at all | P2, Recommend | |
| OPS-3 | No per-slip popup in bulk; one summary on the Payroll Entry | Avoids a message flood and a Comment write per slip | Noise for hundreds of slips; slower runs | P2, Recommend | |
| OPS-4 | Read the company percentage with the cached getter; skip when gross <= 0; wrap so it never raises | 0 extra queries per slip; no failed slips | Slow bulk runs; a slip that cannot be saved | P2, Recommend | |
| OPS-5 | Include `Loss Recovery` explicitly; `COMPONENTS` does not hold it | The existing sum would silently miss it | Warning under-counts | P2, Recommend | |
| OPS-6 | Measure query count on a bulk run of ~300 slips on the local bench before and after, at §5 | The NFR needs a number, not a guess | Unproven cost claim | P3, Consider | |

### Subtract pass

Removed from my draft: any suggestion of a background job, a cache layer, an index and a new report. None is justified without a measured miss. Nothing else removed.

### Left behind

Nothing. I read files only: no container, bench, commit or push. Only this file was written.

---

## §2 Design - 16 Dec 2026

Read: worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, SHA 9df083e16 (files only; no bench, container, site or image touched). Tier 1 (pay).

**No blocker found. Two things must be settled before build (OPS-9, OPS-11).**

| ID | Recommendation | Why (label) | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-7 | Banner needs a new `"Salary Slip"` entry in the **one** `doctype_js` dict in `alvoraa_portal/hooks.py` (line 127). Do not add a second dict. | Proven (read): no Salary Slip entry today; the file warns a second dict silently drops every entry. | Joiner, Employee, Payroll Entry buttons vanish. | P1, Recommend | |
| OPS-8 | Page weight: one small JS file (a few KB, estimate: the existing `payroll_entry_reprocess.js` is 6,806 bytes, proven by `wc`). It loads only when HR opens a Salary Slip, as Desk does for any doctype script. No new request on the employee portal. | Proven for size of the neighbour; the "loads per form" behaviour is inferred (Frappe's usual way), not timed. HR is on a laptop, so 3G does not apply. | None meaningful. | P4, FYI | |
| OPS-9 | Draw the banner from the slip's own figures on every form load (`refresh`), in the browser from the loaded doc, or from one server value on load. Store no flag and no cached percentage. The company limit is the only thing read from elsewhere (cached getter, OPS-4). | Inferred from design: a stored value goes stale when HR edits an amount or the limit. The design already says "worked out each time". | A banner that says 55% after HR fixed it to 45%. | P2, Recommend | |
| OPS-10 | Payroll Entry line: one query over the entry's slips (one `get_all` with company, gross, the three amounts), sum in Python, once per form load. Not one query per slip, no background job. | Inferred. 500 rows of five small fields is a single indexed read, a few thousand bytes. Not measured; measure at §5 with the OPS-6 run. | Slow Payroll Entry load, only if done per slip (500 queries). | P3, Consider | |
| OPS-11 | Slip Comment readers: **not checked end to end.** Read: core Comment DocPerm lists only System Manager and Website Manager (read from a different checkout's frappe, not our bench). Our hook guards Comments only for Employee Advance (`advance_access.py` 182, 194); Salary Slip comments are not specially guarded. Inferred: a form timeline shows comments to anyone who can open the slip. Check on the local bench: sign in as an employee with a slip, open it, look for the note. If the employee sees it, drop the note and keep the banner (UX design warning 1). | A pay note on a record the employee can open is a leak of the percentage. Employees read their own slips in the portal. | Employee sees "55% over limit" on their own slip. | P1, Recommend | |
| OPS-12 | Payroll Entry line: send it only inside the Payroll Entry form for users who pass Payroll Entry read permission. Show names and a count only, never amounts. | Inferred from design (names and count, no figures). The names are pay-adjacent, so they must not go through a guest or portal route. | Names of people over the limit visible to the wrong role. | P2, Recommend | |
| OPS-13 | Banner and note must not appear on the payslip print format or the employee's slip view. Build the banner in Desk JS only; write the note only if OPS-11 clears it. | Inferred: print formats do not run form JS. Not checked. | Employee sees HR's warning on a printed slip. | P2, Recommend | |
| OPS-14 | Note written once per state change: compare the previous saved state to the new one, never "every save". Submit runs validate again, so a repeat note is the likely bug. | Proven (read §1 item 4): validate runs on save and on submit. | A note every save, a Comment row per slip per save. | P2, Recommend | |

Caching: the page cache is not involved (Desk form, logged-in). The only cached item is the company limit; if HR edits the limit, the next slip save uses it. Inferred, since the cached getter was not re-read in this section.

Not checked: Desk JS timing on a real slip; whether the headline alert can carry the names; how the Payroll Entry exposes its slips in this hrms version.

Subtract pass: removed my own idea of a per-slip stored flag and any cache layer. Nothing else.

Left behind: nothing. Only this file was written; nothing committed or pushed. A background `find` of the machine started by me may still be running; it only reads.


---

## §3 Requirements - 16 Dec 2026

**Read:** worktree `.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, SHA `9df083e16`, files only: `01-product-brief.md`, `01b-ux-design.md` (prototype-v1 and "Design check decisions"), this file §1-§2, `nfr-budget.md`, and `advance_loans.py` lines 130-148 and 393-398 (`P_CAP`, `POLICY_FIELDS`, the policy read). **Not checked:** any bench, dev or production site, any container; no number below was measured (they are budgets to test against, not results). Advice only. Tier 1 (pay).

**No blocker. Nothing here needs a new container, queue, job or package.** I add OPS-15 to OPS-30 below. OPS-1 to OPS-14 stand; where a new item tightens an old one it says so. Decisions made at the design check are respected: slips with gross 0 stay silent, a submitted slip keeps the banner, the note is dropped if an employee can read it (OPS-11).

**Budget rule used (`nfr-budget.md` line 64):** the gate is that the query count is the SAME for 20 slips as for 500. Tests assert that sameness. The numbers I quote are notes that make drift visible.

### Performance

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| OPS-15 | **Per-slip query budget.** The check adds **0 queries per slip** once the company value is cached. It may add **at most 1** (the company read, on a cache miss) per process, not per slip. No query inside a loop. Tightens OPS-4. | Test: count queries for one slip validate with the check off (limit 0) and on; difference is at most 1. Then validate 20 slips of one company and 200 slips: the extra queries are the same number in both runs. A rise with slip count fails the test. | P2, Recommend | Recommended, no decision needed |
| OPS-16 | **Knowing "was it over before" costs no query.** Work out the earlier state from the slip's own saved copy (`get_doc_before_save`, already loaded on an existing slip), using the same sum. Do not read the last Comment, and store no flag. Tightens OPS-9 and OPS-14. | Test: on a re-save where nothing changed, query count equals the count with the check off, and no Comment row is added. | P2, Recommend | Recommended, no decision needed |
| OPS-17 | **Writes.** The only write the check may make is one Comment, and only when the over/within state changes (OPS-14). A slip saved or submitted ten times with no change writes 0 Comments. First save of a new slip that is already over writes 1. | Test: create over-limit slip, save 3 times, submit: exactly 1 Comment from this check. Lower the amount, save: exactly 1 more ("within the limit now"). Raise it again: 1 more. | P2, Recommend | Recommended, no decision needed |
| OPS-18 | **Payroll Entry line: one query for 500 slips.** One `get_all` over the entry's slips returning company, gross, the three components' amounts and the slip name and employee name; sum in Python; once per form load. The result is **the same query count for 40 slips and for 500**. The company limit is read once for the entry, not per slip. The scope stays in the database (the entry's slips are selected by a filter on the entry, never a list of ids read out and sent back). Tightens OPS-10. | Test: seed an entry with 40 slips, then 500. Count queries made by the line's server call. The count must be equal, and must be 2 or fewer for the data (slips, plus the company limit if not cached). Record the number in the test as a note. | P2, Recommend | Recommended, no decision needed |
| OPS-19 | **Where the three amounts come from in that one query.** The components sit in the slip's deduction rows (a child table), so "one query" is a join or a grouped read on the child table filtered by the entry's slips, not a read of each slip. The engineer picks the shape; the test in OPS-18 is what counts. [ASSUMPTION: the entry's slips can be selected by a field on the slip that points to the entry. I did not read this in hrms; the engineer confirms at impact analysis.] | Covered by OPS-18. | P3, Consider | Recommended, no decision needed |
| OPS-20 | **Time on a real size.** At the first local run, time (a) saving one slip with the check on and off and (b) loading a Payroll Entry of ~500 slips, and write the numbers in §5. Budget: the entry load stays within 3 s (`nfr-budget.md` line 59). **If it misses, say so; do not add a cache or index on suspicion.** Replaces OPS-6's loose wording. | Timed on the local bench, date and bench named in §5. | P3, Consider | Recommended, no decision needed |

### The check never raises, never floods

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| OPS-21 | **The check never raises.** The whole check, the banner data and the note write sit inside one guard. Any error is caught, logged, and the slip saves and submits as if there were no check. Not even `frappe.ValidationError` or a database error may leave the check. Divide by zero is avoided by skipping when gross is 0 or less (design: silent). | Test (must be seen to fail first): make the company read raise, make a deduction row hold `None` for amount, make gross `None`, make gross `0` and negative; in each case the slip saves, no exception, no banner, no Comment. Then remove the guard, watch the test fail, restore it. | P1, Recommend | Recommended, no decision needed |
| OPS-22 | **What is logged on an error.** One Error Log entry through Frappe's own logger, with a fixed title ("Recovery limit check failed") and **the slip name only**. No amounts, no employee name, no company name, no percentage. The log is the only trace, because the user sees nothing (silent miss). | Test: force an error, read the log row: it holds the slip name and the traceback of the code, and none of the figures used in the test. | P1, Recommend | Recommended, no decision needed |
| OPS-23 | **The error log must not itself flood or fail.** If the logging call raises, swallow that too. A bulk run where the check fails for every slip may write one log row per slip (500 rows); accept that, since a total failure should be loud. Do not add de-duplication. | Test: patch the log call to raise; the slip still saves. | P3, Consider | Recommended, no decision needed |
| OPS-24 | **No `msgprint` flood.** The check calls `msgprint`, `throw`, `frappe.publish_realtime` and `show_alert` **0 times** from the server. The banner is drawn in the browser from the form (OPS-9); nothing is sent per slip. A bulk run of 500 slips shows the user 0 messages from this check and the entry shows 1 line. Tightens OPS-3. | Test: patch `frappe.msgprint` and `publish_realtime`, create 20 over-limit slips by the Payroll Entry route, assert 0 calls from this module. Also search the new code for the five words. | P2, Recommend | Recommended, no decision needed |
| OPS-25 | **Safe to repeat.** Validate runs on save and again on submit. Running the check twice on the same slip gives the same result, writes no second Comment, and never blocks submit. Submit must stay enabled in every state (design rule 4). | Test: submit an over-limit slip; it submits; Comment count unchanged by the submit. | P2, Recommend | Recommended, no decision needed |

### Migrate of the Company field

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| OPS-26 | **The new Company field is added to the existing Custom Field list that `advance_loans.py` already runs on migrate, and NOT to `POLICY_FIELDS`** (line 148). The new fieldname is not in that tuple, and nothing that reads `POLICY_FIELDS` (lines 393-398, 1265) can see it. Reason: `has_policy` at line 398 turns on if any listed field is set, so a listed 50 would switch the loan policy on for every company. Tightens OPS-1. | Test 1: the fieldname is absent from `POLICY_FIELDS`. Test 2 (the one that can fail): on a company with no loan policy, set the new field to 60 and call the policy check at line 393-398; it must still say "no policy". Break it by adding the field to the tuple, watch Test 2 fail, remove it. | P1, Recommend | Recommended, no decision needed |
| OPS-27 | **No data patch; empty reads as 50; 0 is off.** The field has no `default` value that matters (a default only fills new forms). Code treats empty and `None` as 50, and `0` as off. Values below 0 or above 100 are refused on the Company form with the design's words. No `patches.txt` line. Settles Q1/OPS-2. | Test: company with the field empty is checked at 50; a slip at exactly 50% is within, one at 50.1% is over; value 0 gives no banner and no note; -1 and 101 are refused on save. | P1, Recommend | Recommended, no decision needed |
| OPS-28 | **Migrate proof on a copy, then read-back.** Before dev: run migrate on a throwaway copy of the dev database as `REHEARSAL.md` sets out (read it at §5), and read back: the Custom Field row exists once, type Float, on Company; a second migrate leaves exactly one row; existing companies keep their other values; **the new field is empty on every existing company after migrate** (no row written). The migrate must not touch Company rows. | Read back from the copy: `Custom Field` count for the fieldname is 1 after two migrates; `tabCompany` rows changed by the migrate is 0. Say the values read. | P1, Recommend | Recommended, no decision needed |
| OPS-29 | **Do not reuse `alvoraa_adv_cap_pct` (`P_CAP`).** The new fieldname must not be that name or a rename of it. Label is "Recovery limit (% of gross pay)", and Advance limit gets the added help sentence. Existing OPS-1. | Test: the two fieldnames differ and both exist; help text matches the design word for word. | P2, Recommend | Recommended, no decision needed |

### Release, monitoring and rollback

| ID | Requirement | How it is tested | Level | Decision |
|---|---|---|---|---|
| OPS-30 | **The Salary Slip script is registered in the one `doctype_js` dict** (`alvoraa_portal/hooks.py`), no second dict. After build, every existing entry in that dict is still there. Existing OPS-7. | Test: the hooks file has one `doctype_js`; the keys before and after differ only by `Salary Slip`. | P1, Recommend | Recommended, no decision needed |
| OPS-31 | **Monitoring after release (no new tool).** Three checks, by a person, read-only, for the first real Grace run and the one after: (a) the Error Log for the title "Recovery limit check failed": **target 0** (this is the safety measure in the brief, §9); (b) the count of slips that failed to save in that run: **target 0**; (c) the count of Comments from this check against the count of over-limit slips found by a hand count on 5 slips. Write down who looks and when. One owner and a date are needed in §5. If (a) or (b) is above 0, that is brief kill criterion (c): stop and rethink. No alert rule, no dashboard, no new job. | At §5, give the three exact read-only queries. The user runs or approves them on dev, then on production. | P2, Recommend | **Needs her decision:** who looks at the Error Log after the first Grace run, and on what day. |
| OPS-32 | **Rollback.** The feature is a warning; it never changes pay. Order of cheapest to last: (1) **Turn it off per company:** set the field to 0. Takes one save, no deploy, undone the same way. (2) **Turn it off for all:** redeploy the previous image tag with migrations off (lesson 20). That tag must exist in the package pulled from; §5 checks it. (3) The Custom Field and any Comments written stay behind; they are harmless and are not deleted (deleting is one-way). Measured rollback time is not known; lesson 22 says a deploy and a rollback each waste about 7 minutes on the version wait. State that in §5, do not promise a faster rollback. | At §5: read the previous tag exists in the package; on dev, set a company to 0 and see the banner vanish on the next save. | P2, Recommend | Recommended, no decision needed |
| OPS-33 | **A change to the limit is not retroactive and is not alerted.** Slips already saved are not re-checked until saved again (design). The Company field's change shows in Version history only; no note, no alert (brief Q4 removed it). The save toast in the design says so. | Test: change the limit, open an old saved slip without saving: its Comments are unchanged. | P4, FYI | Recommended, no decision needed |
| OPS-34 | **Privacy of the logs and the page.** Logs hold slip names only (OPS-22). Payroll Entry names go through Desk only and only to those who may read that entry (OPS-12). The words "blocked", "refused", "violation", "compliant", "lawful" appear in none of the new strings. Existing OPS-11, 12, 13. | Test: search the new files and the translation rows for the five words; read the response of the Payroll Entry call as a user without Payroll Entry read: refused by Frappe. | P2, Recommend | Recommended, no decision needed |
| OPS-35 | **Deploy path unchanged.** Local, then dev on her word, then main on her word. The migrate runs on dev first. I write the exact commands at §5; none of them is run by me. No change to `nginx.conf`, compose files, the Dockerfile or the app list is needed, so `check_nginx_parses.sh` is not in play. After the deploy, the pin file, the container and the file itself are all read (the three proofs in `deploy-pipeline-traps.md`), and the new JS is found in the built assets in the volume, not only in the image. | At §5. | P2, Recommend | Recommended, no decision needed |

### Questions

None block the stage. One decision is open (OPS-31, who watches the Error Log). My default if she does not choose: the engineer who ships it reads the log after the first Grace run and reports in the slice's review file.

### Subtract pass

Removed from my draft: an alert rule for the Error Log, a de-duplication of the log, a stored "last state" flag, a metrics counter, and a separate rollback script. Kept: the guard, the log with a name only, three read-only checks. I merged my earlier loose OPS-6 into OPS-20 (it is now a timed budget, not a wish).

### Left behind

Nothing. I read files only: no container, bench, site, commit or push. Only this file was edited (appended).


---

## §4 Strategy - 16 Dec 2026

**Read:** worktree `.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `668419987`, on `origin/dev` `de0744676`. Files only. Engineer's strategy: `00-impact-analysis.md` (all of it, including sections 9 to 13). **Not touched:** any bench, container, dev site or production site. I ran two read-only things on this checkout: `scripts/check_version_pins.py` (exit 0) and `git` queries. I fetched one upstream Frappe file over the web (`desk/form/meta.py` at tag `v16.35.0`). Advice only. Tier 1 (pay, plus a migrate).

**No blocker. I agree with all five proposals. Two of my own earlier claims were wrong and are corrected below (OPS-35 and the OPS-13 wording). One decision is still hers: C2 and C3 (drop the note, drop the validate hook), which the engineer already put to her as Q-C.**

### 1. Where I agree and where I disagree

| Engineer proposes | My view | Why |
|---|---|---|
| Data field, not Float | **Agree.** Changes OPS-28 | The engineer proved the column rule on `test_site`: Float is `NOT NULL DEFAULT 0`, Data stays NULL. I did not re-run it. I did not test a Float with a default of 50, and I would not: Data is proven, works, and writes no row. |
| No Salary Slip note | **Agree.** Removes OPS-14, 16, 17 | The engineer ran the gate over real HTTP and an Employee-only user read the Comment. My own OPS-11 said "drop the note if an employee can read it". It is the same rule. |
| Warning in `onload`, not `validate` | **Agree.** Removes OPS-15, 16, 17, 25 and shrinks OPS-3, 4, 21 to 24 | It is the safest part of the plan: nothing of ours runs while a payroll run saves slips, so this slice cannot make a run fail. This is the change that lowers release risk the most. |
| Three small Desk scripts | **Agree, with one note** | The Company script (placeholder, live line, toast) is the one a lean build could drop; the guard is the real control. It is in the approved prototype, so I leave it in (P4, FYI). |
| New module `recovery_limit.py` | **Agree** | One rule in one place. Putting it in `advance_loans.py` would add lines to the file other sessions edit most. |

**One thing I disagree with: the impact analysis section 10 treats the four other worktrees as a live collision risk. I measured it and it is small (section 6).**

### 2. Install order (for the user to approve; I run none of it)

| Step | What | Gate before the next step |
|---|---|---|
| 1 | Local bench, own stack (not the shared bench, which mounts stale main): build in the build order of impact analysis section 13 | Tests in section 5 below pass, and each guard is seen to fail once |
| 2 | Local migrate rehearsal on a copy of dev data, as `REHEARSAL.md` sections 3 to 4 set out, with `COMPOSE_PROJECT_NAME=rehearsal` and a site name no live site uses | Read-backs in OPS-28 (revised) |
| 3 | Push to `dev`, **only on her word**. CI builds the image; the deploy runs `bench --site all migrate` | Three proofs after deploy (OPS-35, revised) |
| 4 | A person opens one slip and one Payroll Entry on dev, as HR Manager, then as an Employee-only user | Banner shows for HR, absent for the employee |
| 5 | Push to `main`, **only on her word**, after she has tested on dev | Same three proofs on production, read-only |

Inside the migrate, the order is already right: `after_migrate` (`advance_loans.py` 342) runs `create_custom_fields(FIELDS)`, so the field exists before anything reads it. **Inference:** the new `onload` code reads the field through the cached getter, which returns `None` for a missing field rather than raising, and the code is wrapped, so even a code-before-field window (new web container up, migrate not finished) shows no banner and breaks nothing. Not run.

### 3. Image and Compose changes

**None. Fact (read):** the slice adds Python files and `public/js` files inside `alvoraa_portal`, which the Dockerfile already copies (step 2) and installs (step 3). No new app, package, apt line, build arg, volume, queue, worker, scheduler job or nginx route. `deploy/compose/*.yml`, `deploy/Dockerfile`, `deploy/nginx.conf` and `build-image.yml` stay as they are, so `check_nginx_parses.sh` is not in play. No `bench build` is needed or should be run.

**Correction to my OPS-35.** I wrote that the new JS must be found "in the built assets in the volume". **That is wrong for this slice.** Fact (read, Frappe `v16.35.0` `desk/form/meta.py` lines 111, 284 to 303): scripts registered in `doctype_js` are read from the app's source folder (`frappe.get_app_path`) when the form's definition is built, and that definition is cached. They are not in `assets.json`. So the `assets.json` comparison does not apply here; the proof is the file in the container plus a fresh form definition. Revised OPS-35 below.

### 4. Migration risk

| Risk | Reading | Label |
|---|---|---|
| Column change | One `ADD COLUMN varchar(140) NULL` on `tabCompany`, which holds a few rows per site. No rewrite of existing rows is expected | inference (column type proven by the engineer on `test_site`; speed not timed) |
| Existing companies | Blank stays blank. Code reads blank as 50. No `patches.txt` line, no data patch, so no one-way step | proven for Data (engineer); migrate itself not yet run on a copy |
| The re-anchor of `alvoraa_adv_per_month` | `create_custom_fields` updates that existing row's `insert_after` and the help text of `alvoraa_adv_cap_pct`. No column change; form order and text change on every tenant | inference. Read back in OPS-28 that those two rows kept their type |
| **New: the guard runs on every Company save, including a brand-new tenant** | `guard_company_settings` goes into `doc_events["Company"]["validate"]` (`hooks.py` 551-562). That list also runs while a new site's setup wizard creates its Company, where there is no "before save" copy and the user may be Administrator or a system user. A guard that raises there stops tenant provisioning, which is the 13-stub-doctypes failure shape (lesson 7, lesson 6). | inference; **P1** (OPS-37) |
| Scope of the migrate | `bench --site all migrate` (`deploy.yml` 570). Count the sites and say "N of N", never "all". Lesson on 1,780 queued deletes stopping a migrate halfway applies. How many sites dev and production hold: **not checked** | OPS-28 |
| Rollback after migrate | The column and Custom Field stay behind; old code ignores them; harmless. Not deleted (one-way) | inference |

### 5. CI gates

**Existing gates, run unchanged:** `check_app_integrity.py` (ci.yml 115, 674), `check_version_pins.py` (nothing to change), `check_api_paths.py --max 0` (no new `@frappe.whitelist`, so it should stay at 0; the slice adds none), `check_nginx_conf.py` (untouched).

**Tests to add** (each carries the slice name, so a bad merge that drops the feature fails CI). These need no new script:

| Test | Why it matters |
|---|---|
| After `after_migrate`, `Custom Field` for the fieldname has `fieldtype == "Data"`, **and** the column on `tabCompany` is nullable | The only thing that stops someone "tidying" it back to Float, which turns the warning off everywhere at migrate. Must be seen failing with Float (AC-10) |
| After `after_migrate` on a site with several companies, every company's value is still NULL, and a second `after_migrate` leaves one Custom Field row | Proves "no row written" |
| **Company insert as Administrator, with the field blank and with it set, succeeds on a fresh site built the way CI builds one** | OPS-37 |
| `ALV-704` field name absent from `POLICY_FIELDS`; a company with the field set to 60 and no loan policy still reads "no policy" (OPS-26 test 2) | Stops a silent switch-on of loans |
| `hooks.py` has one `doctype_js` dict and every key present before is present after, plus `Salary Slip` and `Company` | OPS-30 |
| The new module contains none of `msgprint`, `throw`, `publish_realtime`, `show_alert`, and the slice writes 0 Comments, 0 Email Queue, 0 Notification Log, 0 ToDo (AC-45, PRIV-4) | Replaces my OPS-24's bulk-run test; there is no bulk-run path any more |

**Not needed (subtract):** a bulk-run query-count test per slip (OPS-15), because nothing runs per slip; keep only the Payroll Entry same-count-for-40-and-500 test (OPS-18).

### 6. Version pinning

| Question | Answer | Label |
|---|---|---|
| What does the repo pin? | `deploy/Dockerfile` lines 50 to 58: `FRAPPE_TAG=v16.35.0`, `ERPNEXT_TAG=v16.36.0`, `INDIA_COMPLIANCE_TAG=v16.10.0`. `ci.yml` 475 to 476 pins the same Frappe and ERPNext. | proven (read) |
| Do `origin/dev` and `origin/main` agree? | Yes. `git show origin/dev:deploy/Dockerfile` and `origin/main:deploy/Dockerfile` both give `v16.35.0` / `v16.36.0` (main tip `b1ba19e42`, dev tip `de0744676`). | proven (ran it) |
| Do the pin files agree? | `python3 scripts/check_version_pins.py` exits 0 in this worktree. | proven (ran it) |
| Has the pin moved? | `git log -S'ARG FRAPPE_TAG='` on the Dockerfile finds one commit only, `3153eb9c8` (28 Sep 2026, ALV-156). `build-image.yml` passes no build args, so nothing overrides the Dockerfile. | proven (read) |
| What do dev and production run right now? | The Dockerfile comment records that on 28 Sep production ran exactly these tags, checked on the server then. **Today's running tag on either stack: I could not check that** (no server access, by rule). The pin says what a new build gets; it does not say what is running. | not checked |
| The engineer's 16.35.0 against the brief's 16.33.1 | The engineer is right and the brief and spec are wrong: 16.33.1 appears in no pin. The repo has said 16.35.0 since 28 Sep. | proven (read) |

**Recommend** the spec and brief be corrected to 16.35.0 (P3). The slice needs no framework change and raises no pin. Frappe `v16.35.0` is what the engineer's gates ran on, so the gate results hold for what the next image ships.

### 7. Parallel work: hooks.py and advance_loans.py

**The risk is smaller than section 10 of the impact analysis feared.** What I measured, today, after `git fetch origin dev` (dev tip `de0744676`):

- **130 worktrees** listed by `git worktree list`; **127 commits** across them are not on `origin/dev` by patch-id (`git cherry`). **None of those 127 touches `hooks.py`, `advance_loans.py` or any `recovery_limit` file.** (Checked per commit with `git show --name-only`.)
- **None of the 130 has an uncommitted edit** to `alvoraa_portal/hooks.py` or `alvoraa_portal/advance_loans.py` (`git status --porcelain` in each).
- The four named worktrees: `095-loans` 0 of 10 commits unlanded (all already on dev under other SHAs); `103-proof-setting` 1 of 28 (docs and scripts); `alv585-employee-documents` 2 of 11 (test-plan files); `release-088-alv436` 4 of 46 (a revert and reapply pair of one release, a demo stub, one HR Setup change; stale since 24 Nov).
- **Why the first look was misleading:** `git diff origin/dev...HEAD` compares against the merge base, so it shows landed work as if it were new. 095-loans shows 292 added lines in `advance_loans.py` for that reason, and they are on dev already.

**What is still true:** anyone could start editing these files tomorrow, and my edits sit in the busiest spots (`FIELDS["Company"]`, the `doc_events` dict, the end of the Company `validate` list). **Recommend** (OPS-38): fetch `origin/dev` before each commit and before the push; if either file moved, read the incoming diff, and prove with a test that my lines survived. The tests carry the slice name, so a bad merge fails CI. No other mechanism is needed.

### 8. Rollout, rollback and monitoring (headlines only; exact commands come in §5)

- **Rollback, cheapest first:** (1) set the company field to `0`: one save, no deploy. (2) redeploy the previous image tag with migrations off (lesson 20). **I did not check that the previous tag exists in the package; that is a §5 job.** Expect about 7 minutes for the deploy wait (lesson 22). (3) Column and Custom Field stay; harmless.
- **Nothing here can touch pay.** The warning never changes a slip. With the validate hook gone, a failure shows as a missing banner and one Error Log row, never a slip that will not save.
- **Monitoring:** one person reads Error Log for "Recovery limit check failed" after the first real Grace payroll run; target 0 (OPS-31, still open for her).

### 9. Updated and new OPS items

"Changed" means the wording of the earlier row is replaced by this one. Earlier rows stay in §1 to §3 as written; this table wins where they differ. Decision column left blank for her.

| ID | Status | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|---|
| OPS-28 | **CHANGED** (was "type Float") | Field type is **Data**, fieldname `alvoraa_recovery_limit_pct`. Migrate rehearsal on a copy per `REHEARSAL.md`; read back and say the values: Custom Field row count 1 after two migrates, fieldtype Data, column nullable, `tabCompany` rows changed by migrate 0, every company's value NULL, `alvoraa_adv_per_month` and `alvoraa_adv_cap_pct` still Float, and the number of sites migrated "N of N" | A Float is `NOT NULL DEFAULT 0` (engineer, proven on `test_site`), so migrate alone would turn the warning off in every company | The warning is silently off everywhere | P1, Recommend | |
| OPS-27 | **CHANGED (wording only)** | Reader is `str(value or "").strip()`: blank means 50, a number 0 to 100 is used, 0 is off. Guard accepts blank or a plain number only. No patch | "No patch" stands; a Float cannot hold blank | As OPS-28 | P1, Recommend | |
| OPS-14, 16, 17 | **REMOVED** | Not built. No note, so no state-change note, no "was it over before" read, no Comment write | Gate 1: an Employee-only user read the Comment. Also removes the repeated-note bug | None; this is the safer path | P2 closed | |
| OPS-11 | **CLOSED** | Answered by Gate 1 (an employee can read it). Keep the banner. **FYI for her list, outside this slice:** the existing held-day note is also a Comment on the slip (engineer, inferred, not run on that note) | PRIV-2 | Employee reads a pay note | P1 closed | |
| OPS-13 | **CHANGED** | Banner is Desk JS only, and is not computed at all for non-HR roles (server-side role test). Test: print HTML and the portal PDF payload hold none of the words | Print formats do not run form JS (engineer's test showed the print HTML has no note; banner untested) | HR's warning on an employee's view | P2, Recommend | |
| OPS-3, 4, 15, 24 | **CHANGED, now small** | No validate hook, so nothing runs per slip and nothing is sent per slip. Keep only: cached getter, skip when gross is 0 or less, no `msgprint`/`throw`/`publish_realtime`/`show_alert` in the module (static test) | Met by the design, not by extra tests | Noise or slow runs, only if someone re-adds a validate hook | P3, Consider | |
| OPS-25 | **REMOVED** | Nothing runs on submit | No validate hook | None | closed | |
| OPS-21, 22, 23 | **CHANGED (scope)** | Guards stay, on the two `onload` bodies only. Error Log title "Recovery limit check failed", slip name only; the log call sits in its own `try`. Break each guard once and watch the test fail | A failed banner must never stop a form from opening | An HR form that will not open | P1 (21, 22), P3 (23), Recommend | |
| OPS-18 | STANDS | Payroll Entry load: same query count for 40 and 500 slips. The engineer confirmed the join (`Salary Slip.payroll_entry` is indexed). Time at ~500 slips against the 3 s budget; say so if it misses | `nfr-budget.md` | A slow entry form | P2, Recommend | |
| OPS-30 | **CHANGED** | One `doctype_js` dict; keys added are `Salary Slip` and `Company` (two, not one). Test that no earlier key was lost | A second dict silently drops every entry | Joiner, Employee, Payroll Entry buttons vanish | P1, Recommend | |
| OPS-35 | **CHANGED** (my earlier "assets in the volume" was wrong) | After deploy, read three things on each stack: (a) the pin file (`.image.dev.env` for dev, `.image.env` for production) names the new tag; (b) every app container in that stack reports that same tag; (c) the file itself is in the container: `recovery_limit.py`, `salary_slip_recovery.js`, `company_recovery_limit.js` under the app folder, **and** the form definition carries it (`frappe.get_meta("Salary Slip").get("__js")` contains the new script, run with `bench execute`, stdout and stderr both captured). No `assets.json` step for this slice. Because doctype_js is cached, `migrate` clears it; if (c) shows the old script, name that, do not run `bench build` | Fact: `doctype_js` is read from the app folder and cached (Frappe `v16.35.0`); a green deploy of an old tag hides everything | A "landed" report on an old image | P2, Recommend | |
| OPS-26 | STANDS | Not in `POLICY_FIELDS`; the test that a set value does not switch on a loan policy | `has_policy` turns on if any listed field is set | Loan policy on for every company | P1, Recommend | |
| OPS-29 | STANDS | Different fieldname and label from `alvoraa_adv_cap_pct`; help sentence on the Advance limit field | Two look-alike limits get confused | HR sets the wrong one | P2, Recommend | |
| OPS-31 | STANDS, **still open** | One person reads Error Log after the first real Grace run. Default: the engineer who ships reads it and writes the count in the review file | Kill criterion (c) of the brief | A broken banner nobody sees | P2, Recommend | **Needs her decision: who, and on which day** |
| OPS-32 | STANDS | Rollback order as in section 8; confirm the previous tag exists in the package in §5 | Lesson 20 | A rollback that cannot pull | P2, Recommend | |
| OPS-36 | **NEW** | Spec and brief say Frappe 16.33.1; correct to 16.35.0 (what `deploy/Dockerfile`, `ci.yml` and both branches pin) | Section 6 | A wrong version quoted into a decision | P3, Consider | |
| OPS-37 | **NEW** | The Company guard must pass on a Company **insert** by Administrator or a system user with no earlier copy (setup wizard, tenant provisioning). Test on a fresh site as CI builds one; copy the way `goal_checkins.guard_company_settings` handles it, and read it before copying | A raising guard here breaks every new tenant's setup, as the stub doctypes once did | New tenants cannot be provisioned | P1, Recommend | |
| OPS-38 | **NEW** | Fetch `origin/dev` before each commit and push; if `hooks.py` or `advance_loans.py` moved, read the incoming diff and prove my lines survived | Section 7: no collision today, but these are the busiest files | A dropped hook or field after a bad rebase | P3, Consider | |
| OPS-39 | **NEW** | Spec Q-C (C1 to C5) needs her yes before code. C2 (no note) and C3 (no validate hook) change the spec; C1 (Data), C4 (our own `onload`, no edit to `hrms/`) and C5 (escape names) are safe to accept | The engineer asks; I support all five | Build starts on an unapproved spec | P2, Recommend | **Needs her decision** |

### 10. Subtract pass

Removed from my own earlier items: OPS-14, 16, 17 and 25 (no note, no validate hook), the bulk-run query-count test (OPS-15), the `assets.json` step in OPS-35, and any wish for a new script or CI step. Added only one test that is not in the spec: Company insert as Administrator (OPS-37). Nothing else added: no job, alert, dashboard, cache or index.

### 11. Left behind

Nothing. Only this file was appended. No commit, push, container, bench, site or setting changed. The engineer's scratch files in `/tmp` inside `a176-bench` are theirs; I did not touch them.

---

## §5 Release readiness - 16 Dec 2026

**Verdict: ready-with-fixes. No P0. Three things before the push to dev (OPS-40, 41, 42). Nothing here was deployed; every deploy command is marked for the user to approve and I ran none.**
Read: worktree `/Users/mac/hr-app/.claude/worktrees/181-deduction-limit`, branch `slice/181-deduction-limit`, HEAD `b033e0575`; `origin/dev` read as `123183205` (fact: `git log origin/dev -1`; **I did not run `git fetch`**, so it may have moved). Bench `a176-bench` (image `alvoraa-app:dev-52f54cf`), site `test_site`. I did not touch dev, production or any other stack.

### 1. What the change adds (fact: `git diff --stat origin/dev..HEAD`)
8 files, 1,216 lines: `recovery_limit.py`, three JS files, small edits to `hooks.py` and `advance_loans.py`, the test file, and one line set in `.claude/context/ux-learnings.md` (not part of this slice's code; the user may want it left out of the dev push, see OPS-43). No compose, Dockerfile, nginx, workflow or `patches.txt` change, so `check_nginx_parses.sh` is not in play. **Rung: configuration plus a small amount of new code. No new job, queue, cache, index or container.**

### 2. Migration dry run
**A copy of dev data is not available to me.** What I found (fact, `ls ~/hrlocal-data`): old local backups `allabouthr-dev-20261121` and `sargam-dev-20261121` (25 days old; I did not open them) and a `test_site` backup. Taking a fresh dev dump needs the server, which I may not touch. So I did the nearest honest thing on my own stack, and give the full rehearsal below.

**Done today on `a176-bench`, site `test_site` (measured, read back from the database):**
| Step | Result |
|---|---|
| Read before: Custom Field rows for `alvoraa_recovery_limit_pct` on Company | 1; fieldtype Data; `insert_after` `alvoraa_adv_cap_pct` |
| Column | `varchar(140)`, nullable |
| `alvoraa_adv_cap_pct` | Float, unchanged |
| `alvoraa_adv_per_month` | **Int**, `insert_after` now the new field. OPS-28 said "still Float"; it was never Float. Correct the OPS-28 wording only |
| Companies with a value in the new column | 0 of 27 |
| Ran `bench --site test_site migrate` once more (exit 0, no "Orphaned DocType" line, only the normal "Removing orphan" lines) | |
| Read after: Custom Field rows | still 1; `modified` times unchanged to the microsecond; newest Company `modified` unchanged (`2026-12-16 15:50:31`); value-filled companies still 0 of 27; column unchanged |
**This proves a second migrate on a site that already has the field changes nothing. It does not prove the first migrate on a site without the field**: the engineer saw that on `test_site` (field created, 25 companies NULL), and I did not re-run it. It is also **not real dev data**, and I did not count how many sites dev holds.

**Exact rehearsal for a real copy (for the user to approve; a person with dev access takes the dump):**
1. Take a dump of one dev tenant with `bench --site <tenant> backup --with-files=false` on dev. This is read-only on dev but touches dev, so it is **FOR THE USER TO APPROVE**.
2. Copy it to the Mac. Start the throwaway stack as `REHEARSAL.md` §4 says, with `COMPOSE_PROJECT_NAME=rehearsal` (check the variable before every command), `KINEXUS_IMAGE` set to the new `dev-<sha>` tag once CI has built it, and a site name no live site uses.
3. **Warning: `REHEARSAL.md` is out of date.** Its text still says `alvox_goals`, `alvox_portal`, "21 and 22 doctypes" and `premigrate_rename`. Use only §1 (the three separations), §4, §5 and §8 as they are. For the migrate step use plain `bench --site <rehearsal-site> migrate`, run **twice**, and skip the rename step unless the dump still carries the old app names. Read the output for `Orphaned DocType(s) found:`; any name of ours in that list is a stop.
4. Read back, and write down the values: Custom Field count for the fieldname (expect 1 after each migrate), fieldtype Data, column nullable, count of Companies with a value (expect 0), newest `tabCompany.modified` before and after (expect equal), and `alvoraa_adv_cap_pct` still Float. Then open the Company form and one draft Salary Slip.
5. Tear down with the `REHEARSAL.md` §8 commands, after re-checking the project name is `rehearsal`.
**Recommend (OPS-40, P2):** do this rehearsal before the **main** push, which is the first place real tenant data meets the migrate. For the push to **dev**, dev itself is the rehearsal (the migrate on dev is the first run on real data and is reversible by setting the limit to 0). The user decides.

### 3. Rollout, local to dev to main
| Step | Needs | What happens |
|---|---|---|
| 0. Fetch and rebase | now | `git fetch origin dev`, read any incoming diff to `hooks.py` and `advance_loans.py`; the test `Pins ops38` proves the hooks survived |
| 1. Local | done | 74 new tests pass, five breaks fail for the right reason (04-test-report). **Open before dev:** payslip PDF check (AC-58, 5 minutes) and the browser look at the grey "limit off" and "and N more" lines |
| 2. Push to `dev` | **her explicit word** | CI builds `dev-<sha>`, the automatic Deploy runs from `main`'s workflow file (lesson 14) and migrates |
| 3. Dev checks | after deploy | Section 5 below, then her H1 to H3 cases from the test report |
| 4. Push to `main` | **her explicit word**, night window | Same, tag `prod-<sha>` |
**Wait for CI to finish before any second push** (a new push cancels the running CI, 10 Sep lesson). Batch any fix into one push.

### 4. Deploy commands - ALL FOR THE USER TO APPROVE. I ran none.
| # | Command | Marked |
|---|---|---|
| D1 | `git fetch origin dev && git rebase origin/dev` in the worktree | approve (local) |
| D2 | `git push origin slice/181-deduction-limit:dev`, **after** her "push to dev" and after the shared-checkout `--ff-only` route in `CLAUDE.md` §1. I give the form, the user's session decides how it lands | **FOR THE USER TO APPROVE** |
| D3 | Watch: `gh run list --branch dev --limit 3`, then the Deploy run. If the automatic run fails the same way twice, `gh workflow run Deploy --ref dev -f environment=dev -f image_tag=dev-<sha> -f run_migrations=true` | **FOR THE USER TO APPROVE** |
| D4 | Production, later: push to `main` on her word; the automatic run deploys `prod-<sha>` with migrate on | **FOR THE USER TO APPROVE** |
Do not hand-list services on `docker compose up`, and do not disable the Deploy workflow as a hold (lesson 1, and the nginx file is still written on a failed deploy).
**Before D2, read the disk on dev** (the gate in lesson 16 is in the workflow; I only name it, I did not read dev's disk).

### 5. Checks after the deploy (read-only; run on dev first, then main; each one **FOR THE USER TO APPROVE** as it touches the server)
1. **Pin file:** dev reads `.image.dev.env`, production reads `.image.env`; both show the new tag.
2. **Container:** every app container in the stack (backend, scheduler, worker-*, socketio) reports that one tag, read with `docker ps` **and** `docker top` on one worker (lesson 15).
3. **The file itself:** `recovery_limit.py`, `salary_slip_recovery.js`, `company_recovery_limit.js` exist in the container's app folder. **Not `assets.json`**: `doctype_js` is read from the app folder (§4 correction). Then read the form definition: `bench --site <site> execute` printing whether `frappe.get_meta("Salary Slip").get("__js")` contains "Over limit". Capture stdout and stderr. If it shows the old script, say so; do not run `bench build`.
4. **Migrate:** the Deploy log says "N of N sites migrated". Read N and compare with the site list. Never write "all".
5. **Field:** on one site, Custom Field count for `alvoraa_recovery_limit_pct` is 1, and the count of Companies with a value is 0.
6. **Health:** `HEALTH_HOST` names a site that exists in that stack (lesson 5). nginx restarted after the backend (lesson 4).
7. **The behaviour:** her cases H1 to H3 (04-test-report section 8). Plus: set one test company to 0 and watch the banner vanish on the next save (rollback step 1).
8. **Error Log:** zero rows titled "Recovery limit check failed" (see monitoring).

### 6. Rollback (cheapest first; the feature is a warning and never changes pay)
| Step | What | Undo | Facts |
|---|---|---|---|
| 1 | **Switch off per company:** set "Recovery limit (% of gross pay)" to 0 on the Company form. One save, no deploy | set it back to blank | Tested: limit 0 draws nothing (AC-17) |
| 2 | **Switch off for all:** redeploy the previous tag with `run_migrations=false`. Previous dev and prod tags: **I could not check that they exist in the package**, and I will not name one. Read the pin file before the deploy to get the exact tag, then check it in `ghcr.io/surbhigoyal7381-agent/alvoraa-app` (a tag from `hr-app` is the old public package; avoid it) | redeploy the new tag | Lesson 20. **Measured rollback time not known;** lesson 22 says about 7 minutes of the deploy is the `bench version` wait |
| 3 | **Dropping the Data custom field.** Do this only after step 2, never before | The next migrate with this code puts it back | See below |
What dropping the field does (inference from Frappe source, `custom_field.py` `on_trash`, read in `a176-bench`; **I did not delete one**):
- The row is owned by Administrator, so **only the Administrator account can delete it** (read in `on_trash`).
- Whether the database column is also dropped: **not checked.** Read `show columns` after a drop on `test_site` first.
- **If the field is dropped while this code is still deployed**, `limit_of` reads a missing field, the try/except in `slip_onload` catches it, and (inference) it writes one Error Log row "Recovery limit check failed" per slip form opened. That is a flood, not a crash. So: roll the image back first, then drop the field, or leave it.
- **After step 2 (old code, field left in place) nothing breaks:** the old image ignores the field, and any values stay as plain text. The old image has no guard, so a stranger with Company write could change that text; it is read by nothing. Harmless.
What reverting the three commits (`git revert`) leaves behind: the Custom Field row and column, every value HR typed, and Version rows for those changes. No Comment, no ToDo, no email row (tested: `nothing_is_stored`). **Nothing to clean up for correctness.** Deleting values is one-way; do not, unless counsel asks.
The re-anchored `alvoraa_adv_per_month` row also stays moved (`insert_after` the new field): a form-order change only; the type is unchanged.

### 7. Monitoring (OPS-31, still open for her; default applied)
**Default, not a decision:** the engineer who ships reads the Error Log after Grace's first run and writes the count into the slice review file. **OPS-31 Decision column: blank for the user** (who, and on which day). If she names someone else, that person gets the query below.
Read-only checks, **each FOR THE USER TO APPROVE on a live tenant** (they read production data; they print titles and counts only, never message bodies, which hold slip names):
- (a) `select count(*) from `tabError Log` where method like 'Recovery limit check failed%'` (the title field in v16 is `method`; **I did not check that column name in this session, so read it with `show columns` first**), for the day of the run. **Target 0.**
- (b) Count of slips in that run that failed to save. **Target 0.** Nothing in this slice can fail a save (no validate hook), so any failure is not from this slice but must still be read.
- (c) Hand count on 5 slips against what the banner says (AC-29's wording). No Comment is written (C2), so the old "count of Comments" check in OPS-31 is gone.
If (a) is above 0: brief kill criterion (c). Stop and say so; do not re-run payroll. No alert, no dashboard, no job added.
**Capacity:** nothing runs on save or in a payroll run. Measured 1 query and 0.022 s (server part) for 500 slips; budget 2 queries, 3 s. Browser draw is **not timed**. Month-end is not a risk to the worker queues because no job is added.

### 8. CI shard impact (fact: read `scripts/ci_test_part.py`, `scripts/ci_test_timings.json`, `ci.yml` lines 426 and 689 to 699)
- **No timing entry is needed.** The splitter's own docstring says a file missing from the timings counts as the median and "needs no edit". The new file is picked up by name (`test_recovery_limit_181`).
- **But the median is 7.5 s and this file took about 222 s** (219.9 s + 2.5 s on `a176-bench`, the test report). The six-part split totals 6,741 s over 259 files, so about 1,120 s a part; the new file is about 3% of one part and the splitter will think it is 7.5 s. Inference: one part runs about 3.5 minutes longer than planned, which is inside the current spread. **Consider (OPS-41, P3):** add `"test_recovery_limit_181": 222.0` to `ci_test_timings.json` in the same push. One line, no logic. It is optional; skipping it costs a slightly longer part, not a failure. The CI timing may differ from the bench figure; the real number is in the first CI log.
- Neighbour errors in the test report (`test_advance_opening_174_qa`, `test_advance_change_659_qa`) are Holiday List / Fiscal Year leftovers on `test_site`. Inference only; a fresh CI site should not carry them. Watch those two modules in the first CI run.

### 9. New and changed OPS items
| ID | Recommendation | Why | Cost of ignoring | Level | Decision |
|---|---|---|---|---|---|
| OPS-40 | Rehearse migrate on a real copy (steps above) before `main`; dev is the first real-data run | I only had `test_site`; a second migrate there changes nothing | First real-data migrate happens on production | P2, Recommend | |
| OPS-41 | Add one timing line for the new test module | Median 7.5 s vs about 222 s | One CI part about 3.5 min longer | P3, Consider | |
| OPS-42 | Before dev: run the payslip print and PDF check (AC-58, 59) and look at the grey "limit off" and "and N more" lines in the browser | Test report: not run; both draw only in Node | A pay word shown to an employee, or a broken line, found on dev | P2, Recommend | |
| OPS-43 | Leave `.claude/context/ux-learnings.md` out of this push, or push it knowingly | It is in the diff but not part of the code | A context file lands on `dev` unreviewed with the code | P4, FYI | |
| OPS-44 | Correct OPS-28 wording: `alvoraa_adv_per_month` is Int, not Float | Read from `test_site` today | A wrong read-back check in the rehearsal | P4, FYI | |
| OPS-45 | Do not drop the Custom Field while this code is live; roll back the image first | Inference: a flood of Error Log rows | Noise that hides a real failure | P3, Recommend | |
| OPS-31 | Who reads the Error Log after Grace's first run, and on which day | Default applied: shipping engineer | Silent failure | P2, Recommend | |
| OPS-32 | Rollback as in section 6; the previous tag must be confirmed in `alvoraa-app` at deploy time | I could not check it | A rollback that cannot pull | P2, Recommend | |

### Lessons checked
Lesson 1 (no hand-listed services): commands above use none. 4, 5, 15: in the post-deploy checks. 14: D3 names the `--ref dev` route. 20, 22: stated, tag not named. 17 to 19: not touched. 23 and 24: I started no container and ran no prune. 7: `check_app_integrity.py` OK per the engineer (1,248 checks); I did not re-run it.

### Subtract pass
Removed from my plan: a Comment-count check (no Comment exists), a bulk-run test, an `assets.json` step, any alert or dashboard. Nothing else could go.

### Left behind
`a176-bench`: I ran one more `bench migrate` on `test_site` (exit 0, no data change by my read-back). No container started or stopped. No repo file touched except this one. Scratch files only in the session scratchpad (`rb.py`, `mig.out`). No secret read.
