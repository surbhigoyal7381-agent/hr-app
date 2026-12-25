---
slice: 208-leaver-empty-seat
ticket: ALV-791
artifact: 06b-security-review
author: hrms-security-privacy-engineer
date: 2026-12-25
reviewed: branch alv-791-nightly-job, head c7ea4251, `git diff 7a6d84a5 HEAD`
status: review only; no source changed
---

# Security and privacy review: the nightly seat job (ALV-791)

**Verdict: no Blocker, no Major. Security does not hold this back from `dev`.** Four Minor findings. Fix F1 before the DTC release: it is an older hole, but this switch now sits behind it. F2 needs a sentence on the switch or the owner's acceptance.

I read the code and ran nothing. All results below come from reading, unless a test is named. The test results are the engineer's (`03b`), not mine.

## One example (made-up people)

Zoya in HR marks Anil as Left. His last day is Friday.

1. She saves. Nothing about Friday is written on the seat.
2. Friday's run skips him, because it is still his last day.
3. Saturday's run, soon after midnight, ends his seat, dated Friday. The seat's history says "Administrator" and "ALV-791 nightly job: ended".
4. To find out **who marked Anil as Left**, HR opens Anil's own Employee history. The seat's history does not say.

| Who | Switch off (as shipped) | Switch on |
|---|---|---|
| HR Manager | sees Anil in the seat | sees an ended seat and the note, no name in the note |
| System Manager | the same | also sees the switch history, error rows and Deleted Documents |
| Employee | no access to seat records | the same; a leaver is no longer drawn on the chart |
| A person still Active | untouched | untouched |

## Requirements and conditions

| Item | Result | Evidence |
|---|---|---|
| Not callable from a browser (SEC-1 extended) | **met** | No `@frappe.whitelist` on `register.py:1088` or `:1116`. Frappe refuses anything not on its list (`frappe/__init__.py:479-487`). `test_it_cannot_be_called_from_the_client` |
| Only a System Manager changes the switch (791-SEC-1) | **met**, with F1 | Key is in `ACCESS_GRANTING` (`settings.py:317`). Both doors lead to `_set_access_setting`, which refuses at `may_change_access_key` (`:498-504`, `:523-535`). `test_it_ships_off_and_only_a_system_manager_may_change_it` proves the HR Manager refusal. Employee and HR User are refused by the same line; no test names them (F4) |
| A switch change is recorded | **met** | A Version row holds who, when, old and new value, written before the value (`settings.py:733-741`). Only a System Manager can read it. The shared path is tested on another key (`test_people_settings_078.py`, `test_a_system_manager_change_writes_exactly_one_version_row`); not on this key (F4) |
| SEC-4: who, when, which route | **met**, rare gap F3 | Version row from `_end` (`register.py:985`) plus the note (`:1133-1137`). `test_the_history_says_who_when_and_that_it_was_the_nightly_job`, `test_a_link_it_removes_is_noted_on_the_seat_with_no_name_or_date` |
| "Choose people carefully" | **met** | Status `Left` is in the query (`register.py:1108-1109`). `test_a_person_who_is_not_left_is_never_touched` covers Active and Inactive with a past last day |
| SEC-3: no wider permission bypass | **met** | The new block adds no `ignore_permissions`. It uses `add_comment`, which bypasses permissions inside Frappe, and writes only on the seat or link the job just changed |
| PRIV-1: a last day of today or later is written nowhere | **met** | `free_seats` returns before any write (`register.py:1062`). `test_a_future_last_day_waits_and_is_ended_once_the_day_has_passed` checks link, Version, note and Error Log |
| PRIV-2: logs carry the id only | **met** | Two log calls, `register.py:1112` and `:1141`: id and error class only. `test_it_rolls_back_that_person_only_and_logs_the_id_only`, `test_nothing_escapes_when_the_whole_check_fails` |

## The questions asked

**1. Who can run it.** A System Manager can press "Execute" on the Scheduled Job Type (`execute_event`, `only_for("System Manager")`). It still does nothing while the switch is off. The history then shows that person's login instead of Administrator, with the same "nightly job" note.

**2. What a person can read.**
- Shipped rights on both seat DocTypes are HR Manager and System Manager only. A tenant's own permission rows can differ; not checked.
- Someone who can open a link sees its Version rows and notes on the form. They could already see the holder's name and end date on the link itself. The date there is always past.
- The Version list needs System Manager. The Comment list needs System Manager or Website Manager. The notes carry a random link id, no name and no date.
- **A removed link leaves:** the note on the seat; a full copy in Deleted Documents, with name and dates (System Manager only); and Frappe's own "Deleted" comment, which names the login that created the link, not the leaver. Its Version rows and comments are erased by Frappe.

**3. Logs.** Frappe adds a traceback with variables only when the message is empty (`utils/error.py:68`); it never is here. The stored job details hold the job's name only. Every error raised inside the function is caught (`register.py:1099`, `:1111`). What is left: the error logging itself failing, or the final database commit failing. A commit failure's traceback holds the job runner's variables, not people (inferred). If Frappe telemetry and a Sentry address were both set, Frappe would also send the exception, with its text, outside. I found no "sentry" in the repository's yml, sh, example or Docker files; the servers' own settings are not checked.

**4. Administrator scope.** The work is limited to open links of Left people. It reads ids, status, last day and link rows. The only Employee fields it can change are leave and expense approvers, when it hands back borrowed approvals, exactly as slice 208 does.

**5. Abuse.**
- *A rival marked as Left.* HR User, HR Manager and System Manager can set that status. With a past last day, slice 208 already empties the seat at the save. With a coming last day, the job now does it later. **It gives no new power**, and HR can correct the status before the night. The seat history blames Administrator, so look at the Employee history. ERPNext tracks changes on Employee; a status set by SQL or `db_set` leaves no such row.
- *Tenants.* The job uses the current site's database only. It cannot reach another tenant.
- *Companies on one site.* One switch covers **every** company on that site. A System Manager who thinks only of company A also switches on company B. This needs saying, not code (residual risk 1).

## Findings

### Blocker
None.

### Major
None.

### Minor

**F1 (P2, older code, now guards this switch). A link can flip the switch.** `settings.py:479-480`: `set_cover_setting` accepts GET, and `:742` commits by itself. Frappe checks its anti-forgery token on POST, PUT, DELETE and PATCH only (`auth.py:84`), and its login cookie is sent when a person follows a link (`samesite="Lax"`, `auth.py:403`).
- *Scenario:* Meera is a System Manager and is signed in. She clicks a link in an email that points at `set_cover_setting` with this key and value 1. The switch goes on, under her name. The next night leavers' seats are emptied, before the one-time DTC sheets are read.
- *Fix:* `@frappe.whitelist(methods=["POST"])` on line 479, plus one test. The same decision was made for organisation settings in ALV-513 (`hr_api.py:3698`). I found no caller in the two apps' Python, JavaScript or HTML other than `set_people_setting`, which calls it in Python. The older settings behind the same door gain too, including the joiner form switch.
- Read in the code. I did not send the request.

**F2 (P2: a sentence, or accept). A returning person's new seat can be removed every night.** `register.py:1108-1110` with `:1069-1074`.
- *Scenario:* Ravi left in March and is coming back on 1 February. HR gives him a seat from 1 February but leaves his record as Left until he arrives. That night the job deletes the new seat link, because it starts after his March last day. If HR adds it again, it goes again. Slice 208 did this only at a save that changed his status or last day.
- The seat picker offers Active people only (`candidates_for`), so this needs the Desk form or a direct call. Neither `assign_person` nor the DocType refuses a Left person.
- *Fix:* add to the switch's help text (`settings.py:438`): "If someone is coming back, make them Active before giving them a seat." No new rule: the code cannot tell a returning person from one who never arrived.

**F3 (P3, rare). An undone removal can still lose its history.** `register.py:1139`.
- *Scenario:* Anil has two seat links. The job deletes one, then fails on the other. The rollback brings the link back. Frappe has already queued "erase this link's history and comments" for after the commit, and a rollback to a savepoint does not cancel it (`database.py:1196-1200`). The link stays and its earlier history goes.
- Slice 208's save hook has the same gap. *Fix:* none proposed; a clean one means changing how the deletion works. Accept it.

**F4 (P3). Two small test gaps.** No test shows that switching **this** key writes a history row, or that an HR User or plain Employee is refused. The shared code covers both. *Fix:* a few lines in `TestTheSwitch`: change the key as a System Manager and check one new Version row with that owner; add the two roles to the refusal test.

## Residual risk: the owner to accept

| # | Risk | Label | Accepted |
|---|---|---|---|
| 1 | One switch covers all companies on a site | acceptable simplification | **not yet** |
| 2 | Nobody is told when the job fails or does not run. Failures sit in the Error Log, which Frappe clears after 14 days by default, and only a System Manager sees them. A leaver would simply stay on the chart | intentional trade-off | **not yet** |
| 3 | The seat history says Administrator, not the person who marked the leaver. That name is in the Employee history | acceptable simplification | **not yet** |
| 4 | F2, if the sentence is not added; F3 | temporary debt | **not yet** |
| 5 | The copy in Deleted Documents keeps a name and dates, and is not in Frappe's default clean-up list. No deletion date is set. Same as slice 208 | needs a retention decision | **not yet** |

Already decided by the owner (25 Dec 2026): Left only, and the switch stays off on DTC until she has read the sheets.

## Proven, inferred, not checked

- **Read in code:** this worktree at `c7ea4251`; Frappe 16.35.0, ERPNext and the stock HR transfer code from the image `alvoraa-app:dev-52f54cf`, copied out of throwaway containers with no network.
- **Inferred:** F1 and F3 follow from the lines quoted; I did not reproduce them.
- **Not checked:** the tests (the `alv791n` stack was running somebody else's migration, so I left it alone); a real overnight run; tenant permission rows; server telemetry and scheduler settings; whether any tenant uses a person's full name as the Employee id, which would put a name in the log.

**A note, not a finding:** the setter accepts " 1 " with spaces and stores it so. The settings list then reads 1 while the job stays off. It fails safe.

## Subtract pass

Removed: a request for a per-company switch, a run summary, a failure email, and a rule refusing seats for Left people. None is needed for a stated requirement.
