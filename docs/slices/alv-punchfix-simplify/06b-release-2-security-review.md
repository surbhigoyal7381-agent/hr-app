# Missing-scan fix, simpler · Security and privacy review, RELEASE 2

Written 1 Dec 2026 by `hrms-security-privacy-engineer`. Risk tier **1** (who can change a setting, who can file for whom).

**Read this first: I wrote the requirements I am checking** (`01c`, main checkout, untracked). Lesson 6: a second pair of eyes should read the SEC-4 and PRIV-1 rows below.

## 0 · What I read and ran

- Worktree `/Users/mac/hr-app/.claude/worktrees/alv-punchfix-r2`, branch `slice/alv-punchfix-r2` at `9707876f`. Diff `bb9918dc..HEAD` (24 files). Server files changed: `hr_api.py`, `held_team.py` (one sentence), `attendance_correction.py` (one `order_by`), `org-settings.html`.
- `01c` and `02-functional-spec.md` decision D5 from the main checkout `/Users/mac/hr-app/docs/slices/alv-punchfix-simplify/`.
- Frappe source for `frappe.whitelist` (`frappe/__init__.py:439-456`) and the `sid` cookie (`frappe/auth.py:403`), read in `hrlocal-bench`. **That bench mounts older code; I did not check it is the same Frappe version as `pfr2-bench`.**
- **Ran:** `test_punch_fix_release2_qa` on `pfr2-bench`, site `test_site`, with this worktree mounted (I checked `hr_api.py` in the container has the 4 `TIME_24H_KEY` lines). **8 run, OK.** I did not break-test it, because the brief said not to edit source. My "can it fail" verdicts in section 3 come from reading the code.
- Not run: the JS suites, the other Python modules (the engineer's results are in `03b` section 7).

## 1 · Verdict

**No stop-the-line (P0) finding. No Blocker.**

| Count (01c items release 2 touches) | Items |
|---|---|
| **Met: 4** | SEC-2, SEC-3, SEC-5, PRIV-2 |
| **Partial: 2** | SEC-4 (no change history, by decision D5), PRIV-1 (the manager's "printed on the notice" line is not tied to the notice switch) |
| **Not met: 0** | |
| Not touched by release 2 | SEC-1, SEC-6, SEC-7, SEC-8, SEC-9, SEC-10 |
| Decision outside 01c | D-B (only the employee files two times): **met** |

## 2 · Requirements

| Item | Status | Mechanism (code) | Test |
|---|---|---|---|
| **SEC-4** 12/24 setting: right writers, a history, display only | **Partial** | **Writers, met.** `set_org_setting` refuses anyone without HR Manager or System Manager. The new check `hr_api.py:3440-3442` logs `SEC-18` through `access.refuse`. `_require_hr` (`:3510-3515`) would refuse them anyway, but writes no log. A store's HR is refused and logged by `_refuse_store_hr` (`:3518-3532`, rule `030-D4`). Values other than "0" and "1" are refused (`:3363` plus `:3463-3464`). **Display only, met.** The server reads the key in one place only: `get_available_features` (`hr_api.py:1759`). The portal reads it in `portal.js:25916` and writes it in `:26133`. **History, not met.** It is saved with `frappe.db.set_default` (`:3479`), which keeps no Version row. `02` decision D5 chose this on purpose and says what it gives up | QA `test_a_manager_who_is_not_hr_cannot_change_it_...` and engineer `test_ac39_...` (HR User, Employee, store HR). `test_ac28_any_value_but_0_and_1_is_refused`. `test_ac29_switching_changes_no_stored_time` |
| **SEC-4 log line** (the brief's "must not leak key or value") | **Met** | `log_refusal` (`hrms/hrms/alvoraa_hr_core/access.py:71-93`) writes exactly these keys: event, at, user, endpoint, doctype, name, rule. It carries no key and no value. `_refuse_org_setting` passes only the rule and the endpoint (`hr_api.py:3423-3427`). The user id is in the line. That is needed to find misuse, and it is the same as every other refusal | QA test asserts `SEC-18` is present and the key name is absent. Caveat: it reads a handler added to the logger, not the `security.log` file. This is the same P3 gap as release 1 |
| **SEC-2** the server decides IN or OUT | **Met** | The manager's panel sends its guess. On the `raise_for_report` path the server overwrites it: `punch_fix.py:550` `doc.alvoraa_missing_log = types[0][0]`. On the bulk send, `held_team.py:273-277` refuses a mismatch | `test_an_in_or_out_that_disagrees_with_the_time_is_refused` (086), `03b` AC-48 |
| **SEC-3** a 24-hour time is sent, whatever the display | **Met** | `pfxPayload` and the 086 rows send `pfHH` minutes, not the displayed text | `portal_held_team_086_test.js:174` (12:05 AM sends 00:05, 12:05 PM sends 12:05). `portal_punchfix_release2_qa_test.js:102` (body keys and 00:05). `portal_punchfix_release2_test.js:227-230` (manager panel sends 20:30, OUT). The engineer break-tested "manager time sent in display form" (`03b` section 7) |
| **SEC-5** HR's card keeps what HR needs | **Met** | Release 2 moved the day to the top of the card. The card still draws `after` (`portal.js:7601`), `filed` (`:7603`), the set-aside line (`:7626`) and sends `seen` (`:7646`) | Release 1 SEC-5 tests, re-run in `03b` (simplify JS 61 checks) |
| **PRIV-1** no promise the notice does not keep | **Partial** | The employee's own panel draws no "printed on" line. The manager's new panel (`portal.js`, diff line `+352`) and list row (`+971`) say "This reason is printed on the employee's monthly notice." **That is true only when the company's notice switch is on** (`register_notice.notices_are_on`). The line does not check it. The wording was already in release 1's manager screens, and this release carries it into the new panel. Release 1 marked it met, and missed the switch | None that ties the line to the switch |
| **PRIV-2** small free text, honest choices | **Met** | Manager panel: "HR and {first name} can read this. No health or family details." (diff `+351`, `+970`). Reason is required by the server (`attendance_correction.py:2553-2554`) | `portal_held_team_086_test.js` (three reasons, Other with 500) |
| **D-B** only the employee files two times | **Met** | `punch_fix.py:546-547`: two times from anyone but the employee's login are refused, on insert and on a changed second time. `raise_for_report` takes no second time at all (`attendance_correction.py:2445-2447`). The manager panel always asks for one time (`acHeldForm` sets `held: true`) | QA `test_db_a_manager_cannot_file_two_times_...`, with the exact sentence as the needle |

## 3 · The brief's four questions

1. **Filing outside the direct line.** **Proven in code, and the tests pass.** `raise_for_report` refuses for every caller, HR included, unless the person is a direct report: `attendance_correction.py:2508-2515` (the check is at `:2510`) (`_reports_to(..., deep=False)`). `_employee_for` filters on `status = "Active"` (`:285`), so a leaver's login has no reports (lesson 3). The bulk `send_held` is not changed (`held_team.py:144`, POST only).
2. **Reading another person's punches through the new month panel.** **No new read.** `acHeldForm` (`portal.js:7693-7706`) builds the panel from the month list the page already holds: date, status, shift, and each punch's time and In/Out. It makes no new call. `day_sheet` (`punch_fix.py:834`) takes only `date` and reads `ac._me()`, so there is no id to change. A manager asking for it gets their own day.
3. **Monthly-limit bypass.** **No change in this release.** No limit code is in the diff. Held-day requests are outside the monthly limit by design (085). `alvoraa_for_held_day` is set by the server, not the client (`punch_fix.py:479`, `:495-500`).
4. **PII in client logs or URLs.** **None found.** The added lines contain no `console.*`, `location`, `history`, `localStorage` or query string (I grepped the diff). Every call goes through `gpFetch`, which POSTs with the CSRF token. **Not checked:** what the browser shows in its developer tools for the POST bodies. That is normal and out of scope.

**Are the QA tests real?** Six of eight have a specific refusal sentence as the needle, or a control beside them. Weaker cases:
- `test_sec1_another_manager_and_a_stranger...` and `test_sec1_an_employee_cannot_send_for_a_colleague...` accept any ValidationError or PermissionError, with no needle. They would also pass if a fixture threw. The count assertion still holds. Minor.
- The `'"1"'` check in the log test cannot fail today, because `log_refusal` has no value field. The `SEC-18` assertion can fail: if `hr_api.py:3440-3442` is removed, `_require_hr` refuses with no log line. Inference, from reading the code; not break-tested by me. The engineer reports a "refusal logging off" break test (`03b` section 7).

## 4 · Findings

| # | Rank | Finding |
|---|---|---|
| **M1** | **Major, P2. Not new in release 2** | **`set_org_setting` accepts GET, so it can be triggered without a CSRF token.** Code: `hr_api.py:3438-3439`, `@frappe.whitelist()` with no `methods`. Frappe's default is GET, POST, PUT and DELETE (`frappe/__init__.py:454-455`). Frappe checks CSRF on POST only [inference, from release 1 and ALV-411; not re-read]. The session cookie is `SameSite=Lax` (`frappe/auth.py:403`), so the browser sends it when someone follows a link to another site. **Scenario:** an HR Manager clicks a link that opens `/api/method/alvoraa_portal.hr_api.set_org_setting?key=...&value=...`. Any key in the allow-list changes as them. That includes this release's `alvoraa_time_24h`, the filing windows and the manager-on-behalf switch. **Not demonstrated:** I did not run it over HTTP. The same pattern was fixed for attendance writes under ALV-411 (`methods=["POST"]`). Fix: one decorator argument. It is not a Blocker for release 2, because the new key only changes how times are drawn. It needs a ticket and an owner |
| m1 | Minor, P3 | PRIV-1 above. The manager's "printed on the employee's monthly notice" line is shown even when the company's notice switch is off. On production that switch is off everywhere (memory `slice-088-notice-scope-decisions`; not re-checked). The error points the safe way: it tells a manager that more people will see the text than really will. Fix: draw the line only when the notice switch is on. Or leave it until D3 comes back from counsel, as `03b` section 9 says |
| m2 | Minor, P3 | The two QA tests with no needle (section 3) |
| m3 | Minor, P4 | SEC-4 history was dropped under D5. `02` line 471 says "D5 awaits her yes". `03b` quotes only a general "go ahead". Accepted debt with no named date |

**Worries (not findings):** none new.

## 5 · What must exist to see each control work

- SEC-18 line: a non-HR login calls `set_org_setting` with the key. On a real site, `logs/security.log` must grow (ALV-391 fixed the level; the file was not read in this review).
- Direct line: a manager, one direct report and one report two levels down, each with a held day.
- PRIV-1: a company with the notice switch **off**, to see m1.

## 6 · What I could not check

- Whether the `security.log` file gets the SEC-18 line. Needs a run over HTTP on a bench with file logging.
- M1 over real HTTP. Needs a request against a local site as an HR Manager. Not production.
- Whether Surbhi approved D5 by name.

## 7 · Residual risk (proposed. Owner: Surbhi. Nothing is accepted until she says so)

| Risk | Label | Removed by |
|---|---|---|
| The 12/24 setting has no change history (D5) | Intentional trade-off, needs her yes and a date | The HR Settings field option in `02` D5 |
| `set_org_setting` reachable by GET (M1) | Temporary debt, before release 2 | `methods=["POST"]` on `set_org_setting` (and `get_org_setting` is a read, so it can stay) |
| Manager's notice line ignores the switch (m1) | Temporary debt | Counsel's D3 answer, or a switch check |

## 8 · Subtract pass

Removed: a row for every untouched SEC item, and a separate threat model. Release 2 adds no new data and no new endpoint. The four questions in the brief cover it.
