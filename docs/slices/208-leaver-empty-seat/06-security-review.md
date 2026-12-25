# Round 3 (25 Dec 2026), head dec023cc

**Read:** worktree `/Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat`, head `dec023cc` (confirmed), `git diff 8a8c6000..dec023cc`: the script, its two test files and `03`. `hiring.py`, `register.py` and `api.py` are not in that diff. I ran no tests, started no container and read no container. One untracked file (`05p-pm-final-review.md`) is someone else's; I only scanned it for personal data.

**Verdict: SHIP WITH ONE SMALL FIX (P3). No blocker.** R2-1 is closed: the owner decided it, and the script applies one rule to both kinds of manager seat. **Being seated in a manager's seat gives one thing and one thing only: the org chart.** It gives the whole chart if "managers see all" is on, and a wider window around the seat otherwise. It gives no approvals and no view of anyone's leave, attendance or pay. The owner cannot see on the sheets who gains that chart view. That is the one fix (R3-1).

## The outcome, in one example (made-up people)

**The example:** Quenby Ravel is a Clerk with no seat. The only Clerk seat at her branch has 2 places, 1 held, and another seat reports to it.

1. **Before (round 2):** Quenby went on sheet 7. HR seated her by hand.
2. **Now:** the run seats her, because the seat has a free place.
3. If 4 more Clerks also wait, the seat is short by 4. The run seats none of the 5. All go on sheet 7 with "HR must raise the seat by 4".
4. Once seated, Quenby holds a manager's seat. If her company has "managers see all" on, she can browse the whole org chart (names, photos, job titles). She cannot approve anything. She cannot see her "team's" leave, attendance or pay. Those follow the manager field on each Employee record and HR's own scope, not seats.

| Who | Round 2 | Now |
|---|---|---|
| Quenby (seated into a manager's seat) | waits for HR | seated by the run; gains the chart view only |
| A joiner who fits only a manager's or dotted-line seat | waits for HR | the same (`hiring.py` unchanged) |
| Someone who fits a dotted-line seat, in the script | sheet 7 | sheet 7 (unchanged) |
| The people in the seats under hers | - | nothing changes for them |

## The five questions

**1. Is R2-1 closed, with the same rule for both kinds of manager seat? Yes. Proven by reading.**
- `script:234-235`: a manager's seat is one that another existing position reports to, **or** one that a position made by this run reports to.
- The check runs after the new positions' parents are worked out (`:216-230`).
- One rule for both, judged once per seat for the whole run (`:236-245`): short by 3 or fewer, the seat is raised and everyone waiting is seated; short by more than 3, nobody is seated and all go to sheet 7. The limit is `MANAGER_SEAT_TOP_UP = 3` (`:49`).
- A **new** position the run makes is sized to the people it is made for (`:267`, `seats = len(group)`), so it is never short. It is filled whether or not other new positions report to it. That fits the same rule (short by 0).
- Owner's words (25 Dec 2026, relayed): "yes, the script seats existing people into manager seats" and "yes, add places when short by 3 or fewer". **R2-1 is closed as accepted, owner-decided behaviour.**

**2. Does a manager's seat hand out manager powers? Only the org-chart view. Proven by reading, except where marked.**
- **What it gives:** `api.reach()` counts a person as "manages people" when their seat has seats under it (`api.py:962-968`). With "managers see all" on, that means the whole chart (`api.py:930-931`). Otherwise they get the normal window around their seat (`api.py:980-1027`). Whether DTC has "managers see all" on: **not checked**.
- **Approvals: none.** The script makes Permanent links with no `delegate_authority` (`script:455-459`; the doctype default is empty, read in `alvoraa_position_assignment.json`). Only cover links move approvals (`alvoraa_position_assignment.py:61-64`, `:275`).
- **Reports' data: none.**
  - HR scope (`register._scope`, `register.py:40-65`) comes from roles, user permissions and the person's own company.
  - The team walk in `register.py:212-235` follows `Employee.reports_to`.
  - Plans readers come from roles (`plans.py:60-95`).
  - grep of `alvoraa_portal`, `alvoraa_goals` and `hrms/alvoraa_hr_core` (not tests): nothing reads seat links or `reports_to_position` for access. The only non-org-structure hit is `portal.js`, which draws the chart.
- **Dotted-line feedback duty:** still by hand in the script (`script:88-91`) and in the joiner door.

**3. Can the top-up run away? No. Proven by reading.**
- A raise is exactly the number of people waiting (`need = filled + people`). A manager's seat is never raised by more than 3 in one run. Ordinary seats are raised to fit with no cap, but that was already approved (decision 4) and is unchanged.
- **One run per folder is enforced:** apply is refused when the folder already holds an undo file (`script:591-593`).
- A second run in a new folder only finds people who are still unseated. The engineer's test says a second dry run finds nothing (named in `03`; not run by me).
- No count of DTC seats short by 1 to 3 has been made. It needs a dry run on a copy. **Not checked.**

**4. Undo, history and file modes for the new raises: same path as every raise. Proven by reading.**
- A manager-seat raise goes on `plan["raises"]` like any other. So:
  - the old count is kept in the undo file (`script:403`, `:411`);
  - a tagged note "seat count raised" is written (`:432`);
  - undo puts the count back (`:516`).
- Round-2 items, now fixed:
  - R2-2: undo marks the notes "Undone:" instead of deleting them (`:537-539`).
  - R2-3: notes have their own prefix.
  - R2-5: the old umask is restored (`:566`, `:616`).
- A seat-count change still writes no Version row (`db.set_value`). The note and the undo file are the record, which I accept.
- Files: still umask 077 and chmod 0600/0700 (`:566-616`). Sheet 7 is made the same way.

**5. Real people's data in the diff: none found. Proven by my scan.** I checked the added lines of `8a8c6000..dec023cc` plus `05p` (288 lines) against the 24 Dec extract:
- 0 employee or link ids, 0 full names;
- 0 `HR-EMP-` ids, 0 phone numbers, 0 emails.
- 2 capitalised words are also real first names, with no matching branch or designation nearby. The example in `03` uses "Asha" and "Ben". They are made up, but Asha is a common Indian first name. P4: use a clearly invented one.

## Findings, round 3

**Blocker:** none.

**R3-1 (P3, should fix): the owner cannot see who will gain the chart view.**
- Where: sheet 4 (`4-people-to-seat.csv`) has no column saying the seat is a manager's seat.
- Scenario: the owner approves 151 rows. A few people land in manager seats. If "managers see all" is on, they can browse the whole chart from the next day, and nobody saw that on the sheet.
- Smallest fix: one column on sheet 4, "Manager's seat: yes" (from `manager_seats`), and one count line in `summary.txt`. No logic change.

**P4:** the example names in `03`; the two dotted-line rules (joiner door and script) still judge reporting lines with any date. That is the safe side.

## Risks for the owner to accept

| Risk | Accepted |
|---|---|
| The script seats people into manager seats. They may gain the whole org chart if "managers see all" is on | owner, 25 Dec 2026 ("yes, the script seats existing people into manager seats") |
| A manager's seat short by 3 or fewer places is raised by up to 3 places without HR | owner, 25 Dec 2026 ("yes, add places when short by 3 or fewer") |
| Deleting the sheets, plan and extract 30 days after the run | **still open: owner to decide** (round 2, section 6) |

**Not checked:** tests (none run by me this round); whether DTC has "managers see all" on; how many DTC seats are short by 1 to 3 places (needs a dry run on a copy).

---

---
slice: 208-leaver-empty-seat
ticket: ALV-793
artifact: 06-security-review (round 2, re-review)
reviewer: hrms-security-privacy-engineer
date: 2026-12-25 (round 1 was 2026-12-24)
read: worktree /Users/mac/hr-app/.claude/worktrees/alv-793-leaver-empty-seat, branch slice/alv-793-leaver-empty-seat, head 0af936a0 (confirmed), origin/dev f8ad2925 is an ancestor, 22 commits ahead
frappe source: not re-read this round (no Docker: another agent is using the machine). Facts about Frappe's Version, Deleted Document and Error Log come from my round-1 read in a194-bench on 24 Dec.
risk tier: 1
builder conflict: none. I wrote 01c's table in round 1 (the engineer copied it). I did not write any code. Marking my own requirements is fine. Marking the code against them is the independent part.
---

# 208 security and privacy re-review: a leaver's seat shows as empty

**Verdict: SHIP WITH FIXES. No blocker and nothing at P0.** All five round-1 fixes (SF1 to SF5) are in the code. The joiner door now leaves manager and dotted-line seats to HR, on the server. **One door does not follow the owner's rule fully: the one-time script can still put a person into a seat that becomes a manager's seat in the same run (R2-1).** That is P2. It gives nobody new reach (see R2-1), but it is not what the owner decided. Two smaller audit items (R2-2, R2-3).

**Not checked:** I ran no tests. **No test run is recorded on this head**: `03` and `04` record the round-2 failures (D5 to D7), and commit `97e6c013` fixes them, but no run after that commit is written down. Who can read a Comment in Desk is not re-checked in Frappe's source (no Docker).

## The outcome, in one example (made-up people)

**The example:** the one-time script runs on DTC. Halvard Pense manages a branch team. He is in no seat, and nor are his 5 reports. Halvard's job matches one seat that has nothing under it yet.

**Today, on this head:**
1. The script makes a new position for the 5 reports. Its parent is Halvard's matching seat, because he is their manager.
2. The script puts Halvard in that seat. Now a position reports to it, so it has just become a manager's seat. Nobody in HR placed him there by hand.
3. Halvard gets nothing he did not have already. His reports point at him as their manager, and that already counts as "manages people" for the chart (`api.py:956-958`).

**After the smallest fix (R2-1):** step 2 changes. Halvard goes on sheet 7 ("HR to seat by hand"), and HR places him. His team's new position still reports to his seat.

| Who | Today | After the fix |
|---|---|---|
| Halvard (manager, unseated) | put in the seat by the script | on sheet 7; HR places him |
| His 5 reports | seated in the new position | the same |
| A joiner whose only fitting seat is a manager's seat | waits for HR (built, tested) | the same |
| A joiner whose only fitting seat has a dotted line pointing at it | waits for HR (built, tested) | the same |

From the 24 Dec extract (counted by me, no names read): 151 Active people have no seat. **4 of them are managers whose own reports also have no seat.** That is the most it can affect. The exact number needs a dry run.

---

## 1. Round-1 findings: are they fixed?

| Item | Fix in the code (verified by reading) | Test (name found; not run by me) | Result |
|---|---|---|---|
| SF1 private files | `script` `run()`: `os.umask(0o077)`, then `chmod 0700` on the folder and `0600` on every file already in it | `test_the_files_are_readable_by_their_owner_only`, `test_the_files_are_private_even_when_the_folder_already_had_them`, `test_every_new_file_including_undo_is_private` | fixed |
| SF2 who ran it | `operator` and `started` in the undo file (`script:381-382`), `operator` in `plan.json`; a tagged note on every record the run changes (`script:358-363`, `:402`, `:411`, `:426`) | `test_the_run_id_and_the_operator_are_kept` | fixed |
| SF3 no copy kept of deletes | `delete_permanently` removed (`script:407`) | `test_a_deleted_link_is_kept_in_deleted_documents` | fixed |
| SF4 approvals hand-back has no history | `a.save_version()` now runs after the hand-back (`register.py`, `_end`, the line after `restore_delegation`) | `test_handing_approvals_back_is_in_the_version_row` | fixed |
| SF5 undo on a copy of the site | undo needs a real mark of the run on this site (`script:450-460`, `:476-481`) | `test_undo_is_refused_on_a_copy_the_run_never_touched` and the QA copy test | fixed, with one gap (R2-4, P4) |
| Q1 condition (manager and dotted-line seats) | owner decided 24 Dec: "yes, HR seats manager and dotted-line seats by hand" (`03` section "Decided"). Joiner door: `hiring.py:308-310` | `test_a_manager_seat_waits_for_hr_even_when_it_is_the_only_fit`, `test_a_seat_with_a_dotted_line_pointing_at_it_waits_for_hr`, and a control test with the line going out | joiner door met; script partial (R2-1) |

## 2. Is "HR seats manager and dotted-line seats by hand" enforced on every door?

Every place in the code that creates a seat link (grep of `hrms`, `alvoraa_portal` and `scripts` for an insert of `Alvoraa Position Assignment`):

| Door | Who can use it | Can it place into a manager or dotted-line seat without HR choosing? | Verified |
|---|---|---|---|
| Joiner with no opening (`hiring._place_by_designation`, new) | anyone who saves a new Employee: Desk, Data Import, the API, the slice-182 hand-over | **no.** `hiring.py:308-310` returns when any position reports to the seat, or any reporting line points at it. Any status and any date counts, which is the safe side. It runs on the server inside the `after_insert` hook, so every way of creating an Employee goes through it | code |
| Hire from a job opening (`hiring._place`, older) | the same savers | only into the seat the opening was linked to. Linking an opening to a seat needs Write on Alvoraa Position (`hiring.guard_seat_link`, `may_edit()` at `hiring.py:49`). That is HR choosing the seat | code |
| `register.assign_person`, whitelisted | `_position_in_scope` → `may_edit()` (`register.py:697`) | by hand, by design | code |
| `api.create_proposed_positions`, whitelisted | `may_edit()` (`api.py:356-358`) | HR confirms a proposal: by hand | code |
| Desk or REST insert of a seat link | Create on Alvoraa Position Assignment: HR Manager and System Manager in the shipped file (read 24 Dec) | by hand, by design | code |
| One-time script | the operator, as Administrator, after the owner reads the sheets | **partly.** Existing manager and dotted-line seats go to sheet 7 (`script:81-89`, `:174-181`). But "manager's seat" is judged on the tree **before** the run (`script:80`). A seat that only becomes a manager's seat because this run points a new position at it is still filled (`script:216-230` gives parents, and `:249-254` seats people). That is R2-1 | code; DTC count inferred from the extract |

**What a direct Desk or API call can still do:** only what the caller's own Frappe rights allow. An HR User with no right on positions cannot create, end or delete a seat link directly. They can do all three **only** through saving an Employee: ending and deleting for a Left person, and seating a joiner into an ordinary seat. Both were accepted in round 1.

## 3. The script's new parts

**The tagged notes (Comments).**
- **Content (verified, `script:358-363`):** the fixed tag, the run id, and one of "ended", "seat count raised" or "position made". There is no name, no employee id, and no date. Personal data: none.
- **Owner:** Administrator, because the script runs as Administrator. The operator's name is in `plan.json` and the undo file, not in the note.
- **Who sees them in Desk (inferred):** a Comment shows on the timeline of its record. So the notes on seat links show to HR Manager and System Manager. The notes on positions show to anyone with Read on Alvoraa Position, which a tenant can widen. With no personal data in them, a wider audience does not matter. I did not re-read Frappe's Comment permissions this round.
- **Wording (P4):** a note on an ended link reads "Seated from the reporting structure (ALV-793 run x) ended". "Seated" is wrong there. A separate prefix for notes would read better.
- **Removed on undo: yes** (`script:513`). **That is R2-2.** After an undo, nothing records that the run was undone.

**Per-run undo files and the older-run refusal (verified):**
- A second apply in the same folder writes `undo-<run id>.json` and never overwrites `undo.json` (`script:388-391`).
- Undo picks the newest run, or the one given with `--run`. It refuses an older run while a later run's marks are still on the site (`script:485-489`).
- Both files are made under umask 077, so they are 0600.

**Sheet 7, `7-hr-to-seat-by-hand.csv`:**
- It holds name, employee id, seat, reason and seat counts (`script:329-333`). It has no last day.
- It is written by the same `_csv` into the same private folder, so it gets the same 0600 handling as sheets 1 to 6. On a real run it holds real names.
- `summary.txt` carries the retention line ("Proposed, awaiting the owner's decision: delete them 30 days after the run").

## 4. Requirements in 01c, on this head

| Id | Result | Mechanism (verified by reading) | Test (exists; not run by me) |
|---|---|---|---|
| SEC-1 never callable from the client | **met** | no `@frappe.whitelist()` on `free_seats`, `free_seats_of_leaver` or `_end`; only the hook and the script call them | `test_the_seat_functions_cannot_be_called_from_the_client` (`test_leaver_seat_208.py:262-266`) |
| SEC-2 joiner seat: own company, one exact fit with room, no approvals | **met** | `hiring.py:276-311`; room now counts links that start later; `delegate_authority: 0` | the joiner tests, plus the asserts named in 01c |
| SEC-3 no new bypass beyond the one delete | **met** | `ignore_permissions` count: `register.py` 5, `hiring.py` 1 (grep, with the comment lines read); the new one is at `register.py:1073` | `test_sec16_ignore_permissions_does_not_grow` at 5 |
| PRIV-1 a last day of today or later is written nowhere | **met** | `free_seats` returns before any write; the script sends such people to sheet 6 | `test_a_future_last_day_writes_nothing` now counts Version, Comment and Error Log rows (`:143-145`) |
| PRIV-2 logs carry ids only | **met** | `register.py` hook: `Employee <id>: <ErrorClass>`; `hiring.py:248` id, seat and code line | `test_a_fault_in_the_hook_never_stops_the_employee_save` |
| PRIV-3 script output outside the repo, private, bound to site and company, deleted on a set date | **partial** | everything is in code **except the deletion date**, which the owner has not decided (section 6) | the tests in section 1. The 01c row names `test_undo_is_refused_when_nothing_of_the_run_is_on_this_site`, but that test is really called `test_undo_is_refused_on_a_copy_the_run_never_touched` (P4: fix the name in 01c) |
| SEC-4 every seat change says who, when and which route | **partial** | the hook: Version rows owned by the saver; the script: operator and run id in its files, tagged notes. Gaps: an undo erases its own trail (R2-2); the nightly job (ALV-791) is not built | `test_ending_a_link_leaves_a_version_row`, `test_handing_approvals_back_is_in_the_version_row`, `test_the_run_id_and_the_operator_are_kept`, `test_a_deleted_link_is_kept_in_deleted_documents` |

## 5. Findings, round 2

### Blocker
None.

### Should fix

**R2-1 (P2, owner's rule not fully followed): the script fills seats that become managers' seats in the same run.**
- Where: `script:80-89` decides which seats are "by hand" before the run's new positions exist. `script:216-230` can then point a new position at an existing ordinary seat, or at another new position. `script:249-254` seats people in both.
- Scenario: the Halvard example above. At most 4 such managers in the 24 Dec DTC extract (inferred).
- No new reach: those managers already count as managing people through `reports_to` (`api.py:956-958`). So this is about following the decision, not about a leak.
- Smallest fix: after the parents are worked out (`script:230`), move every seating row whose seat is the parent of a new position onto `by_hand`, with the reason "a manager's seat: a position made by this run reports to it". About 6 lines, plus one test. Alternatively, the owner accepts in writing that sheets 3 and 4, which she reads, count as "by hand" for these rows.

**R2-2 (P3, audit): an undo leaves no record that it happened.**
- Where: `script:513` deletes the run's notes. `script:509` re-opens ended links with `db.set_value`, which writes no Version row. `script:506` puts seat counts back the same way.
- Scenario: a run is undone. A year later, a seat link's history shows "to_date set" by Administrator and nothing after it, but the link is open. Nobody can tell whether it was ended or undone.
- Smallest fix: do not delete the notes. Rewrite their text to start "Undone:" (one update). The tag then no longer matches, so the later-run check is unaffected, and the history keeps both events.

### Accept (P4, note only)
- **R2-3:** the ended-link note says "Seated from the reporting structure ... ended". Use a separate note prefix.
- **R2-4:** the run id is now made at the dry run (`script:559`) and reused at apply (`:574`). Two applies of one plan file, for example on a copy and then on production with the same site name, share one run id. Then the copy's undo file would pass the mark check on production. The harm is small: the plan fingerprint makes the two lists nearly the same. Making the id at apply time, as before, closes it.
- **R2-5:** `os.umask(0o077)` stays set for the rest of the process. In a test run it also covers files that later tests write. Restore the old umask in `finally`.
- **R2-6:** the forced `chmod 0600` acts on every file in whatever folder the operator names (QA note in `04`). Harmless with a dedicated folder; the docstring should say "use an empty folder".
- **D8 (owner question, already in `03`):** with two fitting seats, the script picks the roomiest. If that one is a manager's seat, the person goes to sheet 7 even when a plain seat has room. This is fail-closed, so I accept it.

## 6. Owner decisions needed

1. **Retention of the script's files (my proposal; not counsel's).** Delete sheets 1 to 7, `plan.json`, `summary.txt` and the 24 Dec extract folder `/Users/mac/hrlocal-data/dtc-positions-2026-12-24/` (it holds 659 DTC and 23 Grace people) **30 days after you accept the DTC run**. For the undo files, choose: delete them at the same 30 days, or keep them for one year as the record of the run. Keeping them is the stronger audit trail. Whether one year is required is a question for counsel (DPDP Rule 6(1)(e), "for a period of one year", as read on a mirror on 6 Dec 2026 per the baseline). **Until you decide, the sheets stay, private to their owner, and are never emailed or uploaded.**
2. **R2-1:** fix it (recommended), or accept that your reading of sheets 3 and 4 counts as "by hand" for managers whose seat becomes a manager's seat in the run.

## 7. Residual risk

| Risk | Label | Owner | Accepted on |
|---|---|---|---|
| A future last day keeps the leaver in the seat until the ALV-791 nightly job runs. Not for DTC production without that job (`03`, known gaps) | intentional trade-off | the owner | 24 Dec 2026 ("store nothing now, the nightly check empties the seat") |
| Saving a new Employee fills a single matching **ordinary** seat with no positions right | intentional trade-off | the owner | 24 Dec 2026 (manager and dotted-line seats excluded by her decision) |
| Employee Transfer marks Left without a save, so no seat ends | temporary debt; the ALV-791 nightly job removes it | ALV-791 owner | the owner chose no detector (decision 10) |
| The job-opening route and the doctype's own over-full check still count the joining day and today only (`03`, open item 4) | temporary debt; older code; affects seat counts, not who sees what | engineer | not accepted; log a ticket |
| The nightly job must leave its own mark, and must choose people carefully: `free_seats` ends seats for Active people too, and 2 Active DTC people have a past last day | condition on ALV-791 | ALV-791 owner | open |
| R2-1, R2-2 | temporary debt; the fixes above remove them | engineer | not accepted |

## 8. Not checked

- No test run by me, and none recorded on head `0af936a0` after the round-2 fixes.
- Frappe's Comment permissions (no Docker this round).
- Tenant permission rows (Custom DocPerm), DTC's "managers see all" setting, and whether DTC has reporting lines.
- The exact R2-1 count. It needs a dry run on a DTC copy.

## Subtract pass

I dropped a finding that the notes on positions can be read by a wider audience (they hold no personal data), a note that undo matches comments by text (the random run id makes a clash practically impossible), and a re-check of the round-1 joiner-reach analysis, which this round does not change.
