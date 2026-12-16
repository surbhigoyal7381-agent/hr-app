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
