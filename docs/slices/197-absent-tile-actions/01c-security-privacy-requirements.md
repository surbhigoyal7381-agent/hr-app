---
slice: 197-absent-tile-actions
ticket: ALV-756
artifact: 01c-security-privacy-requirements
author: hrms-security-privacy-engineer
date: 2026-12-21
status: draft, for the business analyst; three questions for Surbhi (section 7)
risk tier: 1 (ends pay, login and phone attendance; personal data)
---

# 01c · Security and privacy: "Mark left" from the absent tile

**Bad news first.**

1. **The obvious way to write the note can lose it.** If the person is signed in anywhere, marking them Left signs them out, and Frappe **saves everything written so far, halfway through** (chain in SEC-6). If the note comes after that and fails, the person is Left with no note. So the note is written **first**. `07-devops-inputs.md` OPS-6 says "after the status change"; SEC-6 replaces that word. (proven by reading; not run)
2. **Correction: marking Left does switch off the login.** Slice 194's `01c` (line 166) and the brief here say it does not. That is wrong: ERPNext `employee.py:300-309` disables it. Good for security, but **the agreed sheet does not tell HR** (Q2).
3. **The manager can probably read the note, and so could the employee if their login came back.** Frappe shows a record's notes to anyone who can open the record. So the wording must be fair to both (PRIV-1).
4. **Desk stays a second door.** HR can still set Left on the Desk form with no tick and no note (Q3).

**Labels.** *Proven* = read in this worktree, or in the public source of the versions our build pins (`deploy/Dockerfile:74-75`: Frappe v16.35.0, ERPNext v16.36.0). *Inferred* = worked out. *Not checked* = said so. **Nothing was run.** Slice 194's switch was read as **uncommitted** code in its own worktree. Its line numbers may move. I am not a lawyer.

## 1. Threat model in four lines

1. **Who would misuse it?** Not an outsider. A manager who wants someone gone, an HR person acting on their own report, or HR in a hurry pressing the wrong row.
2. **One mistake hits one person:** login off, phone attendance off, pay cut at the leaving date, and the clock for deleting their documents starts from that date (`employee_document_retention.py:15`).
3. **What is new?** Ending someone's employment record in one sheet from Home, from a list built on attendance data that has been wrong before (ALV-573).
4. **How would we find out?** The note and the record's change history. The person can no longer sign in to see or dispute it, so checks must come **before** the press (SEC-4, SEC-5).

## 2. Who may do what

| Who | Manager's "Left?" (a report, changes nothing) | "Mark left" |
|---|---|---|
| Manager | Own active direct reports, as today (`leaver_report.py:132`) | **Never** |
| HR who holds the "who confirms a leaver" role (default HR Manager) | Not on the tile; HR's view wins (`absent_without_leave.py:45-65`) | Yes: own companies, and own branches for a store's HR |
| HR User without that role | No | No button, and refused (Q1) |
| System Manager / Administrator | No tile | Refused here. Desk as today |
| HR on their own record | No | Refused |
| Leaver, plain employee, Guest | No | Refused |

## 3. Data

| Item | Class | Purpose | Kept | Who sees it |
|---|---|---|---|---|
| Status Left and last working day | Confidential | End employment, final pay | With the employee record (existing) | As today |
| Note: last day, tick sentence, HR user, time | Confidential | Proof the notice steps were confirmed (counsel, part B) | With the employee record; goes when it is deleted (inferred) | Anyone who can open that record |
| "Reported left by Ritu on 18 Dec · last day" | Confidential | Help HR decide | Existing ToDo, no copy | HR on rows in their scope |

**Obligations.** Counsel part B, 21 Dec 2026: HR confirms every case; a "mandatory prompt that the notice steps were completed"; "log the HR user, the tick and the time"; last working day is the "last day actually worked". Counsel part C item 10: a way "to see and dispute a wrong day with HR **before any pay deduction or exit step**". Slice 194 had no exit step. This slice does, so that condition now bites (SEC-5).

## 4. Security requirements

"Seen to fail" = break the rule, watch the test go red, put it back.

**SEC-1 · Only confirming HR can mark left; a manager never can.** One new POST-only call. It asks slice 194's `_who()` who the caller is and continues only for `"hr"`. `_who()` already refuses System Manager, Administrator, Guest, and anyone with no Active employee record. The caller must also be in `eligible_confirmers(confirm_role())` (`hrms/alvoraa_org_structure/settings.py:889-922`), the setting whose screen already says "Only they set a person to Left" (`portal.js:17847`). The manager's button calls only `send_leaver_report`, which never writes status. A manager's own save of someone else's record is already refused (`employee_field_rights.py:403`).
*Test:* as manager, HR User without the role, System Manager, a leaver who was HR, plain employee and Guest: refused, status still Active. As HR Manager: works. As a manager, also save `status = Left` over REST: refused. Seen to fail with the `"hr"` check removed.

**SEC-2 · The server decides whose record it is.** The call takes three things: employee, last working day, tick. The person must match the conditions `_who()` returns: caller's companies, store HR's branches, **and only companies with "Absence Follow-up" on**. The caller's id is joined as one more condition, never merged into the filters. No such person, out of scope and switched off all get **one** sentence that names nobody.
*Test:* HR of company X (on) tries X, Y (not theirs), Z (theirs, switched off), another branch as store HR, and a made-up id: only X works, the other four answers are identical. Seen to fail with the switch condition removed.

**SEC-3 · Not yourself, and not your own report.** (a) Nobody marks themselves left. `_who()` drops the caller, and `refuse_own_locked_change` (`employee_field_rights.py:299`) is the second lock. (b) If the caller sent the **open** leaver report on this person, refuse: "You reported that Anil left, so another HR person must confirm it."
**A company with one HR person is not stuck** (proven): their own report is refused at sending when nobody else can confirm it (`leaver_report.py:164-166, 201`), so they hold no open one. They mark left directly, which she approved. Two rare cases go to a System Manager in Desk: that one HR person leaves, or the only other HR person left after the report was sent.
*Test:* HR reports, then marks: refused. A second HR marks: works. Lone HR marks directly: works. HR on their own id: refused.

**SEC-4 · The person must be on the list at that moment.** The server works the list out again for that one person with `lists_for()`, never trusting the screen. Not on it: "Anil is no longer on this list. Nothing was changed. Refresh to see why." If either list could not be worked out (`None`), refuse; never treat it as "fine".
*Test:* open the sheet, approve leave for the absent days, then press: refused. Force one list to fail: refused. Seen to fail with the re-check removed.

**SEC-5 · The date and the tick are checked on the server.** Refuse, each with its own plain sentence, when:
- the tick is missing or not true, or the date is empty or not a date;
- the date is in the future, or before joining;
- there is **any punch, or a submitted day marked as worked (Present, Half Day, Work From Home), after that date, up to and including today**. The list stops at yesterday (`absent_without_leave.py:78-81`), so without this someone who came back **this morning** can be marked left;
- the person has an **open leave request or attendance fix request** for a day after that date. HR answers it first (counsel item 10).

There is no 31-day limit for HR. *Test:* one case per bullet, including a punch today; each refused and nothing written. A date 40 days back works.

**SEC-6 · No "Left" without the note.** Order: lock the row, all checks, **write the note, then the normal save**. No `try` around either that hides a failure, no savepoint, no commit of our own.
Why this order (proven, pinned source): Employee `on_update` → `update_user_status` → User save → `check_enable_disable` (`user.py:379-380`) → `logout` (`auth.py:378`) → `delete_session` → `frappe.db.commit` (`sessions.py:98`). By then the Left row is written, so a note written earlier is saved with it. A refusal in `validate` happens before that commit and rolls both back.
*Tests, on a person with a live session (without one the test proves nothing):* (a) the note fails to write: still Active; (b) ERPNext refuses, someone reports to them: still Active, no note; (c) a later hook fails after the sign-out: Left **and** note both exist. Run (c) as a real web request, because the sign-out is skipped without a login manager. Seen to fail with the note moved after the save.

**SEC-7 · Double press and two HR people.** Load the Employee with `for_update=True`, so the second press waits and then reads the newest row. Already Left: "Anil is already marked as left." and nothing written.
*Test:* two calls at once on two connections: one Left, one note.

**SEC-8 · A normal save, and check it worked.** Use the document's own `save()`: no `ignore_permissions`, no `db.set_value`, so every existing hook runs (phones stop, reports close, access rows go). The only bypass is inside Frappe's own `add_comment`. After the save, read status and date back, and fail if they are not what was asked. Reason: where a role may not write a locked field, Frappe **quietly puts the old value back** and the save looks fine. DTC has hand-made permission rows (memory note, not re-read).
*Test:* remove the role's level-2 write: the call fails, no note, status Active. A normal case: phone blocked, open report closed, login disabled, sessions gone.

## 5. Privacy requirements

**PRIV-1 · The note's exact words, and nothing more.** A stock "Info" comment on the employee's record:
> Marked as left from the Absent without leave list. Last working day: 09 Dec 2026. Confirmed by HR: "I confirm the written notices were sent and the waiting time is over."

The HR user and the time are already on the comment row, so they are not typed again. No reason, no day count, no reporter's name, no "absconded". The change history also records status and date with user and time (`employee.json:926`, `track_changes` 1; whether a tenant turned it off is not checked).
**Who can read it:** HR and System Managers; the person's manager, if they can open the record (inferred); the person themselves only if their login is switched back on. No portal screen shows it.
*Test:* one note, exact text, owner is the HR user, creation time is set.

**PRIV-2 · The reporter line goes to HR only, for people on their list.** Name, report date and day given come with the row, never from a separate lookup by employee id. A manager gets only "Waiting for HR", with no name even when someone else reported.
*Test:* the manager's answer has no reporter key; HR of company Y never gets company X's reporter.

**PRIV-3 · No personal data in logs or stray messages.** Refusals go through `access.refuse` (ids and rule only, `access.py:71`). Our code logs no name, date or tick. ERPNext's "still reporting to" message lists other people's names as HTML links, so count them first and say it plainly: "2 people still report to Meena. Move them to another manager first." Show any other server sentence as text, not HTML. No new email, bell or push; the existing "Confirmed" line to the reporter stays.
*Test:* force each refusal and one crash; search the security log and our Error Log titles for the made-up name: none. A person named `<img onerror=…>` shows as text.

**PRIV-4 · Tell HR the truth after a failure.** A plain refusal says "Nothing was changed". A crash or lost connection must **not**, because the Left may already be saved (SEC-6): "It may already have been saved. Check the list before trying again."
*Test:* a refusal shows the first sentence; a 500 and a timeout show the second.

## 6. Notes for the business analyst

- The 31-day refusal (`leaver_report.py:142-145`) also covers "before joining". Her new "ask HR" sentence is wrong for that case, so split them.
- Undo must clear the relieving date as well as set Active: some clocks read only that date (`joiner_housekeeping.py:108`). Our pinned ERPNext switches the login back on with Active; the newer version does so only in some cases.

## 7. Questions for her

| # | Question | My recommendation | Until she answers |
|---|---|---|---|
| **Q1** | Who gets "Mark left": only the people in the existing "who confirms a leaver" setting (HR Manager unless changed), or every HR User too? | **Only that setting.** Its screen already promises "Only they set a person to Left". Nothing new to build. An HR User still sees the list, without the button | That setting |
| **Q2** | Add the login to the sheet? "Anil can no longer sign in, and phone check-in stops." | **Yes.** It is true and HR should know before pressing. HR should also hand over the last payslips, since Anil cannot open them | Not added; it changes an agreed screen |
| **Q3** | Desk can still set Left with no tick and no note. Leave it? | **Yes, for now.** Desk is also used for normal resignations, where no notices are needed. Tell HR to use the tile for people who stopped coming. The gap: counsel asked for the prompt on every case, and Desk will not ask | Left as is |

## 8. Residual risk

| Risk | Owner | Accepted |
|---|---|---|
| HR ticks without sending the notices. We record the claim, not the letters | Employer (counsel: HR confirms every case) | The company owns it, her decision 23 Dec 2026 |
| One HR person can mark left alone | Surbhi | Yes, 21 Dec 2026 ("HR marks left directly") |
| Desk has no tick or note | Surbhi | Not yet: Q3 |
| Wrong person marked: login, phone and pay stop until HR fixes it in Desk | Surbhi | Yes, 21 Dec 2026 (no Undo button) |

**Not checked:** anything on a running site; which roles each tenant holds; tenant-level permission rows; whether production runs exactly the pinned versions. **Subtract pass:** removed a rate limit (HR can do the same in Desk), a second approver, storing the letters, a separate log, hiding the note from the manager, and a block for HR who are also the person's direct manager (HR marking alone is already accepted).

## 9. Her decisions, 22 Dec 2026

Her words: "yes to all three, go with your recommendations".

- **Q1:** only the people in the existing "who confirms a leaver" setting get "Mark left" (HR Manager unless changed). An HR User sees the list without the button.
- **Q2:** HR's sheet adds "Anil can no longer sign in, and phone check-in stops." This is a change to the agreed screen, approved.
- **Q3:** Desk is left as is for now. She accepts the gap: Desk can set Left with no notices tick and no note. Residual risk "Desk has no tick or note" is accepted by Surbhi, 22 Dec 2026.
