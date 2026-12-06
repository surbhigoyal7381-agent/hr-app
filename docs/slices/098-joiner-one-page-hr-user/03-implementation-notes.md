# 098 - implementation notes, part 1: the ALV-590 guard and permlevel

Worktree `/Users/mac/hr-app/.claude/worktrees/098-joiner-one-page-hr-user`,
branch `slice/098-joiner-one-page-hr-user`, built on `b15b81d2`, commits
`41eb01d7` and `5bf66cd4`. Own stack: containers `alv098-bench/db/redis`,
site `test_site`. Nothing pushed. **Wave A beyond this is NOT started.**

## What was built (rung: customisation of our own app, no new DocType)

| File | Change | Why this rung |
|---|---|---|
| `alvoraa_portal/alvoraa_portal/joiner_invite.py` `end_the_sign_in` (line ~673) | Refuses (`refuse(..., "ALV-590", ...)`) unless the account holds the joiner role | Config cannot stop a save that names any account; a guard in the one function that closes accounts can |
| `.../doctype/alvoraa_joiner_submission/alvoraa_joiner_submission.json` | `user` field permlevel 2; permission rows at level 2 for System Manager (r/w), HR Manager (r), HR User (r) | Frappe resets a field the user cannot write at its level, with no error |
| `.../patches/v1_0/joiner_sign_in_field_level_alv590.py` + `patches.txt` | Mirrors the level-2 rows into `Custom DocPerm` only on sites that already hold custom rows for this DocType; `reverse()` undoes it | A Custom DocPerm set replaces shipped rows (`meta.py:640-651`), so without this such a site would lose the level-2 read and HR could not see the field |
| `tests/test_joiner_end_sign_in_alv590.py` (new) | 4 tests | |
| `tests/test_joiner_079.py` | permission assertion reads level-0 rows only | New level-2 rows would overwrite the role dict |

## Why level 2, not level 1

Permlevel is not a scale: a higher number is not "more private" by rule, it is
just a separate group that needs its own permission rows. Level 1 is already
used on this DocType for `legal_hold` (HR Manager sets it, wave A adds HR User
read). Putting `user` at 1 would hand it to everyone who can edit `legal_hold`
and tie two unrelated protections together. A level of its own lets us give
read to HR and write to System Manager only, and change either without moving
the legal-hold rule. (Proven: Frappe code `document.py:1021-1033`,
`base_document.py:1484-1509`. Inferred: the "already used" point is from the
current JSON, read this session.)

## Why `employee` and `erased_on` stay at level 0

- `employee`: our own `link_the_employee` writes it with `doc.save()`. At a
  protected level, a caller without that level (HR Manager) would have the write
  silently reset and joiners would never link to their Employee. I proved the
  same trap on `status` (below): protecting a field that our own code saves
  breaks that flow without an error. It is also not an account-closing risk:
  the guard sits behind `user` only.
- `erased_on`: recommendation is leave at level 0. It is stamped by our purge
  code, not set by a person, and the purge runs as the system. Moving it needs
  a level-1 or level-2 row for HR to still read it for the erasure report, which
  is the same work for no attack closed (an HR user who forges it changes a
  date, not an account). Revisit if the purge is ever done by an HR session.
- `status`: left at level 0 for the same reason as `employee`; proven below.

## Failing-first evidence (real output, `test_site`)

| Run | State | Result |
|---|---|---|
| A | guard removed | `PermissionError not raised` |
| B | permlevel removed | `'...' is not false : a direct save aimed user at another account` and `0 != 2` |
| C | `status` put at level 2 (the trap) | `'Invited' != 'Cancelled'` - cancel silently did nothing |
| restored | shipped code | `Ran 4 tests in 62.921s  OK` (re-run after the site reset, below) |

The four tests (all pass at shipped state):
`test_cancel_refuses_an_account_that_is_not_a_joiners`,
`test_cancel_still_cancels_and_closes_a_real_joiners_sign_in` (the regression
guard: a real joiner is still cancelled and closed),
`test_hr_manager_cannot_aim_the_field_by_a_save_or_set_value`,
`test_the_field_is_at_level_2_and_a_system_manager_can_still_write_it`.

Tests run as HR Manager, because an HR User has no write yet (wave A).

## Patch both ways (own site; real output summarised)

- No custom rows: `execute()` inserted nothing.
- Custom rows present: `execute()` inserted three level-2 rows.
- `execute()` run twice: trace intact, no duplicate rows.
- `reverse()`: both tables back, `user` permlevel 0, trace `"[]"`; an HR Manager
  could still set `legal_hold` afterwards (value read back `1`).

**Found, unexpected:** after `reverse()` the field goes back to level 0 with
`update_modified=False`, so the stored `modified` equals the JSON's and
`reload-doc` sees nothing to do. The reverse is therefore not re-appliable
without a content change. On my site I restored with
`frappe.reload_doc(..., force=True)` (read back: `user` permlevel 2, six
permission rows). For a real rollback this is the intended direction (back to
level 0); a later migrate re-applies the level only if the JSON hash differs.
**Prove the landing by reading live meta, not the stamp.**

## Seven dimensions, against the code written

| Dimension | Verdict | Why (checked) |
|---|---|---|
| Performance | neutral | one `exists` query on a disabled-rare path; patch runs once |
| Security | improves | the account-closing hole is shut twice (guard and field level); refusal is logged under ALV-590 |
| Reliability | neutral | `cancel_invite` still cancels (test C-guard); the patch is a no-op on sites without custom rows |
| Scalability | neutral | no loops over headcount |
| Maintainability | degrades slightly | one more patch and a level-2 convention to remember; the 079 test now filters by level |
| Data integrity | improves | an invite can no longer repoint to a staff account and destroy its password |
| Compliance / privacy | neutral | no new data shown; HR User read is read of an account name HR already sees |

## Gaps, labelled

- Reverse not re-appliable by reload without a content change: **acceptable simplification**, documented above.
- Tests assume HR Manager: **temporary debt**, removed when HR User write lands in wave A.
- DTC's hand-made rows are `Employee` Property Setters (pay/bank fields), not on this DocType: **checked by coordinator, not by me**.

## Regression run

`alvoraa_portal.tests.test_joiner_079`, alone, on `test_site` with the shipped
state: `Ran 92 tests in 1439.460s  OK`. This covers the edited permissions
assertion. Not run: the other joiner modules and the full suite (not asked).

## Evidence caveat and rollback rule (added at coordinator's request)

- **Recorded, not waived:** failing-first runs (a) to (c) and the patch demo above came from my notes taken before a session break, not from fresh output. The shipped-state run (4 OK) and `test_joiner_079` (92 OK) are fresh. The three failing-first checks are re-run at the end of wave A and the fresh output goes here.
- **Rollback:** prove any landing by reading the live meta, never the `modified` stamp. A reverse that leaves `modified` untouched is skipped by `reload-doc`, so the field does not come back without `force=True`. (For DevOps release steps.)
- **Rule:** never protect a field our own code saves with `doc.save()`.
- **`erased_on`:** left at level 0. Revisit if the purge ever runs as an HR session.
- **DTC rows:** the 18 hand-made rows are Employee Property Setters (`property = "permlevel"`, `is_system_generated = 0`, 18 of DTC's 89, all level 1; salary, CTC, PAN, ESI, PF, bank, IFSC), measured on production 30 Nov 2026 by the coordinator. None is in `COLUMN_FOR_TICK`. Cited as the coordinator's measurement, not mine.
