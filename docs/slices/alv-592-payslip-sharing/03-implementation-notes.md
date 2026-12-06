# ALV-592 — a company can stop showing salary slips to its employees

Built 6 December 2026. Local only. Not pushed.

## What was asked

Surbhi, 6 Dec 2026: "Make the My Finance tab configurable to hide at the company level,
if the organisation doesn't want to share salary slips with their employees. It is by
default enabled. However an organisation can switch it off per company."

Her two decisions the same day, after being shown what the tab holds:

1. **Only the salary slips go, not the whole tab.** My Finances keeps Expenses and Leave
   Encashment. An employee who cannot see a payslip still has money to claim back.
2. **An HR Manager of that company may change it**, or a System Manager any company —
   the same rule as the held-day settings.

## What was built

| Piece | Where |
|---|---|
| The switch | `payslip_sharing.py` — a Custom Field on Company, `alvoraa_hide_salary_slips` |
| Created by | `after_migrate` and the install list in `hooks.py`, both, like held days |
| Who may change it | `payslip_sharing.guard_company_settings`, on `Company` validate |
| HR's screen | A card in Organisation Settings with a company picker, `org-settings.html` |
| Its endpoints | `payslip_sharing.sharing_settings` / `save_sharing` |
| The portal | `portal.js` hides the Salary Slips button and body, and opens Expenses instead when the panel is opened |
| The gate | `payslip_sharing.endpoint(...)` on all five payslip endpoints |

## Three decisions inside the build

**The field stores "do not show" while the screen says "show".** A new Custom Field is
blank on every Company row that already exists, and blank is 0. So the stored value has
to be the one that means "carry on as before". The screen and the endpoints flip it.

**It fails open on exactly one cause: the field cannot be read at all.** A deploy that
has not migrated has no column, so no company can have switched sharing off, so there is
nothing to protect. Failing closed would hide every payslip on every tenant the moment a
migrate was late.

**Hiding is not the gate.** All five endpoints that hand a payslip to an employee refuse
for a company that has switched sharing off — `hr_api.get_payslips`, `get_payslip`,
`download_payslip`, `pay_api.get_pay`, `get_deduction_explanation`. ALV-114 was this
mistake one floor down: `get_payslips` was taken out of the menu on a tenant without
payroll while the endpoint still answered anybody who called it by hand.

The refusal uses the same sentence the other four causes use
(`PAYSLIP_UNAVAILABLE`, "That payslip is not available."). A fifth cause with its own
wording would let a caller tell a company that switched sharing off from a slip that
belongs to somebody else.

## What was deliberately not built

- **The whole tab is never hidden.** Her decision 1.
- **No change to the preview portal's menu** (`/hrms-employee-next`, 404 on production).
  Its Pay group holds Expenses too, so hiding the group would break her decision; its
  screens get the truth from the server, because the gate is on the endpoints.
- **Nothing in payroll, and nothing in the Desk for HR.** HR still sees every slip.
- No patch for existing sites. There is nothing to backfill: blank already means share.

## Tests

`alvoraa_portal/alvoraa_portal/tests/test_payslip_sharing_alv592.py` — 15 tests, all
passing on an isolated stack (`alv592-*`, `test_site`).

They change the switch the way the product does — the field on Company — and never patch
`shared`, `shared_for_employee` or `endpoint`. `test_no_test_in_this_file_patches_the_gate`
reads this file and fails the build if any of that changes.

`test_the_sharing_gate_sits_on_exactly_the_payslip_endpoints` reads `hr_api.py` and
`pay_api.py` and fails if the payroll plan gate and the sharing gate are ever on
different endpoints. That is the test that catches the next payslip endpoint somebody
adds. Two gates kept in step by a human reading two files is how ALV-114 happened.

### They were made to fail, on purpose

| Break | What failed |
|---|---|
| `shared()` always returns True | 4 tests — the list, the pay screen, the per-company proof, and the HR Manager's own save |
| One `@payslip_sharing.endpoint` removed from `get_pay` | the AST invariant, naming `get_pay` |

One honest limit, written into that test: the three endpoints that take a slip name
refuse an unknown name with the same sentence whether sharing is on or off — that is the
point of one sentence, and it also means those three cannot be told apart by behaviour.
So that test asserts what it can see, that the sentence does not change, and the
decorators are proven by the AST test instead.

### Neighbouring suites

| Suite | Result |
|---|---|
| `test_payslips_gate_043` | 15 pass |
| `test_pay_screen_043` | 27 pass |
| `test_held_day_085` | 39 pass, 6 fail |

**Those 6 are the test stack, not this change.** `backfill_script_path()` looks four
folders above the test file, which inside a bind-mounted app is the bench root; this
stack mounts only the three app folders, so `scripts/` is not there. CI sets
`GITHUB_WORKSPACE` and has it. Every Company-guard test in that file passes.

## Non-functional, before and after

| | Verdict |
|---|---|
| Performance | Neutral. One extra cached Company read per portal load and per payslip call. The flag is read live, never from the site-wide feature cache, which would serve one company's answer to another |
| Security | **Improves.** A real server refusal on all five doors, not a hidden button. A scan of every whitelisted endpoint in the app that touches Salary Slip found no ungated door |
| Reliability | Neutral. One cause fails open, stated above, and it is today's behaviour |
| Scalability | Neutral. Per company, cached read, no new query per row |
| Maintainability | Slightly better. Copies the held-day shape; one new module, no new store |
| Data integrity | Neutral. Nothing in payroll is written or changed |
| Compliance / privacy | **Improves.** A company can stop sharing pay data in the portal, and the claim is now true at the door as well as on the screen |

## Clicked in a browser, 6 Dec 2026

On the isolated stack, signed in as an HR Manager of one company:

1. The card appears under "Days with a missing punch", ticked, with the Save button
   naming the company. The company picker is hidden because this person looks after one
   company — `rows.length > 1` decides that, as the held-day card does.
2. Unticking and saving says so in plain words, and the employee's My Finances then opens
   on Expenses with no Salary Slips tab, Leave Encashment still there.
3. `fetch("/api/method/alvoraa_portal.hr_api.get_payslips")` by hand from that signed-in
   browser answered **403, "That payslip is not available."** The door is shut, not
   just the button.
4. Switching it back on brought the Salary Slips tab back.

**One defect found by looking, which no test would have caught.** The line under the
title still read "Salary slips, expenses & leave encashment" while the tab for them was
gone. Fixed: it reads "Expenses & leave encashment" for those employees.

**Two traps in the way, both already in the notes elsewhere.** The site's
`assets/alvoraa_portal` is a stale COPY, not a link to the app, so the browser was
running three-day-old JS; and `ess_part` caches each piece of markup in redis under a
key built from `get_build_version()`, the mtime of `assets.json`. Touching `assets.json`
fixes both at once. Neither is a defect in this change, and both will bite the next
person testing portal markup on a bench.

## Still open

- No automated check guards the subtitle wording. It is one line of JS; a test harness
  for it would cost more than it is worth, so it is written down here instead.
- A Company created from scratch with the box already ticked is refused unless the person
  is a System Manager, because the company does not exist yet so it is in nobody's scope.
  In practice only System Managers create companies. It fails safe.
