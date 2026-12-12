# 175 Loan one-click payout: security review (release 1)

Date 12 Dec 2026. Reviewer: security and privacy agent. Risk tier 1 (money, who may change what).
Read: worktree `175-loan-one-click-payout`, branch `slice/175-loan-one-click-payout`, HEAD `3ddfae26a`, diff `git diff origin/dev...HEAD`. Spec `02`, notes `03`, test report `04`.
Ran (read-only): the `a175-bench` container. I read Frappe's `app.py` there (Frappe commit `012667b`) and the stack's `logs/security.log`. No other stack touched. No source file edited. Nothing pushed.

**Same author warning (lesson 6).** I (this agent role) wrote `01c`. So I am checking my own requirements. A second pair of eyes should check whether the requirements themselves were right, mainly SEC-3 and PRIV-3. The techno-functional reviewer is the natural person.

Labels: **proven** = read in code this session (file:line) · **run** = I ran something and read the output · **inferred** · **not checked**.

## Verdict: SHIP WITH FIXES

- **No Blocker, no P0, no P1 from security.** Every release-1 SEC and PRIV item is met or partly met. Nothing is "not met".
- **Release to DTC stays on hold until counsel answers Q1.** No code enforces this hold. A push to dev or main deploys to every tenant. So the user has to hold it.
- Three P3 gaps remain (findings F1 to F3). Each one is a missing test or a missing gate entry. None is a hole in a control.

## 1. Requirement by requirement

| Req | Result | Mechanism (file:line) | Test / evidence |
|---|---|---|---|
| SEC-1 HR actions go through `_hr_checked` | **Met** | `record_payment` calls `_hr_checked` first, at `advance_loans.py:1460`, before any check or write. `set_documents` uses `_fresh(_hr_checked(name))`. `create_deduction` uses `_hr_checked` at L1449. `_hr_checked` (L1219-1233) runs in this order: row lock, `_is_hr_for(company)` (HR Manager role first, `advance_access.py:103-107`), opening refusal, own-record refusal. The only elevated write, `_write` (L1236-1241), runs after it. **Proven.** | `test_ac25` (six wrong callers, plus a borrower who is also HR). HTTP door script: 403 for every wrong caller (`04`) |
| SEC-2 opening rows untouched | **Met** | `_hr_checked` refuses opening rows. So does `_locked` (L825-836). `hr_home_rows` filters `OPENING: 0` (L1523). `_payout` returns "none" for an opening row. **Proven.** | `TestRealOpeningRows` (4 tests, on real 174 rows). `test_ac55` was break-tested (B8) |
| SEC-3 Paid on / Paid by server-only | **Met** | Both fields are in `SERVER_FIELDS` (L98-100). Three hooks enforce that list: `_born_clean` refuses on a new request (L616-620); `validate_advance` → `_facts_do_not_move` → `guard_server_fields` covers a draft; `before_update_after_submit` → `guard_after_submit` covers a submitted request (`hooks.py:194-196`). **`guard_server_fields` (L667-677) has no exemption for any user or role.** The only way past it is an in-process `flags` key, which no browser, REST call or import can send. So the Administrator test leg proves the guard for HR and System Manager too. **Proven in code. This closes the first gap in `04`.** One edge is left: the guard does not run on a request that has no Kind and no company policy (worry W1) | `test_ac23` (break-tested by both the engineer and QA). HTTP: HR and SM got 403 (that 403 comes from role permission, before the guard is reached). Data Import "update" was not run. **Inferred** covered, because Data Import saves through the same `doc.save` |
| SEC-4 accept takes no input | **Met** | `accept_my_advance(name)` takes one argument (`hr_api.py:3107-3109`). Order of steps: `accept_request` → `_locked` (own record, in scope, not opening) → `_open_for_answer` → `_deduct_at_accept` → `_start_deduction`. Every value comes from the stored request (L1400-1416). The one new `ignore_permissions` (L1422) is set only when `how == "accept"`, and only after all of those checks. **Proven** | `test_ac14`, `test_ac15`. HTTP: extra `amount=999999` etc. were ignored, and the row was ₹3,000 |
| SEC-5 HR gets no accounts rights | **Met for release 1** | The diff contains no DocPerm, Custom DocPerm, fixture or role change (`git diff --name-only`). It makes no Payment Entry. **Proven** | Draft half is release 2 (n/a) |
| SEC-6 account checks | **n/a** | Release 2 | |
| SEC-7 all or nothing, one deduction | **Met** | The tick does one save with no commit and no catch. On accept, a savepoint (L878-899) catches only `ValidationError` and `PermissionError`. `_fresh` re-reads with a lock (L1251-1258). **Proven** | `test_ac6`, `test_ac7`, `test_ac8` (two connections), `test_ac12b`. Break tests B2, B3, B5 |
| SEC-8 payout setting System Manager only | **Met** | `guard_company_settings` L1201-1205 refuses through `access.refuse`, rule SEC-11. It is wired in Company `validate` (`hooks.py:542`), so it covers Desk, REST and import. It only counts a value different from the default as a change, so a new company is not refused. **Proven** | `test_ac32` (break-tested, B6). HTTP: HR got 403 with the right words. **Run:** the a175 `security.log` holds 29 `"rule": "SEC-11"` lines with endpoint "Company save". The System Manager's positive change cannot be shown until release 2 (only one option exists) |
| SEC-9 the setting does not switch the rules on | **Met** | `PAYOUT_MODE` is not in `POLICY_FIELDS` (L121-126). **Proven** | `test_ac33` |
| SEC-10 rebuild who and when | **Met** | Record and Change both save through `_write`, which makes a Version row. Accept adds the comment "Deduction made when {name} accepted" (L898) or "...was not made..." (L896). **Proven** | `test_ac18`/`test_ac22` (Version rows with `in_test` switched off). Comment asserted at `test_advance_payout_175.py:198`, `:232` |
| SEC-11 a mid-loan setting change changes nothing | **Met** | `record_payment` refuses while a live Payment Entry exists (L1474-1477). There is one mode only. **Proven** | `test_ac20`, `test_ac27` |
| SEC-12 endpoint pattern | **Partial** | POST only, plus `_limited` (`hr_api.py:3129-3133`). Permission refusals go through `access.refuse`. **Proven** | `test_ac24` patches `security_logger`, so it proves a line is sent, not that one is written (F3). **Run:** the a175 `security.log` does have real lines with rules SEC-1, 4, 7, 11 and ALV-626. So the sink works on this stack. Not checked on DTC, Grace or production |
| PRIV-1 card shows own figures only | **Met** | `page()` reads only the caller's own Active Employee (L1088) and leaves out Draft and Sent opening rows (L1105). `_payout` (L1065-1080) sends only `payout_state`, `paid_on` and `paid_by`. `paid_by` is HR's Cash / Bank transfer, or the Payment Entry's `mode_of_payment` name. It never sends the entry name or an account. `next_month_on` and `this_month_on` are calendar dates, not personal data. **Proven** | `test_ac48`, `test_ac62`. Browser text check (`04`) |
| PRIV-2 purpose stays on the request | **Partial** | **Proven in code:** no new 175 code path reads `purpose`, the decision note or the not-accepted note. `grep` finds `purpose` only in the old send and page code (L556, L1039, L1107, L1125). The Additional Salary row sets employee, company, component, amount, dates and ref only (L1400-1416). Home rows carry a name and an amount (L1544-1562). Comments and the Error Log carry the request name and the error text. **This closes the second gap in `04` by reading the code.** It stays partial because 01c asked for a test that plants a purpose string and checks it appears nowhere. That test does not exist (F2) | none |
| PRIV-3 Home rows only to HR of that company | **Met** | `hr_home_rows(frappe.session.user)` is always called with the session user (`home_api.py:657`). It goes through `_hr_companies`: no HR Manager role gives nothing, and no User Permission and no Active Employee gives nothing (`access.py:238-260`). It leaves out the viewer's own requests, opening rows and leavers. No bell, email or job was added (diff grep). The title is escaped on screen (`next-home.js` `esc(item.title)`). **Proven** | `test_ac49`, `test_ac49b`, `test_ac49c` (break-tested, B11), `test_ac50`, `test_ac52` |
| PRIV-4 no new visibility | **Met** | `_ro` sets no `in_list_view` and no `in_standard_filter` (L156-162). Outside tests, only `advance_loans.py` and the Desk form script read the two fields (repo grep). Version rows follow the request's readers (`advance_access.py:158-169`). **Proven. This closes the third gap in `04` by reading the code** | `test_ac57` asserts `(in_list_view, in_standard_filter, read_only, allow_on_submit) == (0,0,1,1)` |

## 2. The checks the brief asked for

- **`record_payment` / `record_advance_payment`.** POST, rate-limited, whitelisted for logged-in users. The role and company are checked (`_hr_checked`, L1460) before the only `ignore_permissions` (`_write`). **Proven.**
- **Payout guard through every door.** It runs in Company `validate`, which every save path runs (Desk, `frappe.client.set_value`, REST, Data Import). `frappe.db.set_value` skips it, but only server code can call that. **Proven.**
- **The paid fields cannot be set from the client.** See SEC-3. The Desk script only calls `record_advance_payment`. It never calls `frm.set_value` on the two fields (diff grep). **Proven.**
- **Home rows scope.** See PRIV-3. One thing to know: an HR Manager who is **also** a System Manager gets every company, because `permitted_companies` treats a System Manager as a CXO (`access.py:249-250`). That is the same scope the Desk list already gives that person (`advance_query_conditions`), so it is not wider. **Proven.**
- **Card payload.** See PRIV-1.
- **Logs and error text.** On accept, the Error Log text has the full employee name replaced (L893). It keeps the request name and the error. A stock hrms error can still carry the **employee ID** (for example "no Salary Structure assigned to HR-EMP-…"). That is a work ID, not a name, and only System Managers read the Error Log (P4). Security log lines carry the user id, endpoint, doctype, record name and rule, and nothing else (**run**, a175 log). The comment on the request names the employee; it is only seen by people who can already read the request.
- **Cache-Control.** The page and the HR calls set `no-store` themselves (`_no_store`, L327-329, called from `page`, `_locked` and `_hr_checked`). `get_home` sets nothing itself, but Frappe adds `no-store,no-cache,must-revalidate,max-age=0` to every response that sets no header (`frappe/app.py:283-291`, commit `012667b`, **proven**). `04` shows `get_advance_page` sending `no-store` over curl (**run** by QA).
- **Slice 174 owner-only rule for Draft and Sent rows still holds.** `advance_access.py` is not in the diff (**proven**, `--name-only`). The new readers either leave out every opening row (`hr_home_rows`, `_payout`), or only use what they read inside the server (`_payments_of`, which sends no names). The page's Draft and Sent filter (L1105) is unchanged. **Proven.**

## 3. Findings

| # | Sev / urgency | Finding | Label |
|---|---|---|---|
| F1 | Minor · **P3** | **The `ignore_permissions` ceiling test does not cover `advance_loans.py`.** `test_portal_security_010.CEILINGS` lists files one by one. `advance_loans.py` is not in the list. So this slice's new elevated insert (L1422) passed with no gate. Raw count in the file: 7 → 8. The notes register it (`03`), but nothing stops a ninth from going in quietly. Fix: add `("alvoraa_portal", "advance_loans.py"): <AST count>`. Owner: test engineer | temporary debt; removed by the one-line ceiling entry |
| F2 | Minor · **P3** | **PRIV-2 has no test.** The code meets it today. But nothing would catch a later change that puts `purpose` into a comment or into a release-2 Payment Entry remark. Fix: plant `SAMPLE-PURPOSE-XYZ`, run the tick, the accept (both the success and the refusal path) and Home, then assert the string is in no Comment, Error Log, Additional Salary or Home payload. Owner: test engineer. **Needed before release 2**, because the release-2 draft adds a remark | temporary debt |
| F3 | Minor · **P3** | **SEC-12's test patches `security_logger`.** So it proves that the refusal is sent, not that it is written. On a175 the log file is written (**run**), but no test fails if a site's logger goes silent again (the ALV-391 lesson). Fix: one test that reads the real handler's output, or keep it as a release check ("security.log grows on DTC and Grace"). Owner: DevOps | acceptable simplification if the release check is written down |
| F4 | P4 | `record_payment` echoes up to 20 characters of the typed date into an HTML message (L1486). Only the caller sees it, it needs POST plus CSRF, and the input is truncated. So it is self-only. Escaping it would cost nothing | note |
| F5 | P4 | The accept Error Log can carry a stock employee ID (see §2) | note |

## 4. Worries (I cannot yet write these as actor, state, path, data)

- **W1.** `guard_server_fields` returns early when a request has no Kind and its company has no policy (L670-671, `in_scope` L362-367). A user with write-after-submit rights on such a request could set Paid on and the Deduction link. Then the employee's card might show "paid". Whether any role on DTC or Grace has that right through Custom DocPerm: **not checked**. `record_payment` itself refuses requests with no Kind. This is the same, pre-existing edge for every server field, and it is not new in 175.
- **W2 (lesson 3).** A departed HR Manager who still has Company User Permissions keeps `permitted_companies`, and so would see Home rows. This is pre-existing and shared by every HR surface. Not new in 175.
- **W3.** A leaver can still accept their own request (`_locked` checks the user id, not the status). In 175 the deduction is then refused by `check_borrower_active` and caught, so no money moves. This is the safe outcome.

## 5. Counsel questions (I am not a lawyer)

- **Q1** (open). May an advance come off this month's salary before the money is paid? **It blocks release to DTC.** It does not block the code or a push to dev. Until counsel answers, the user should keep DTC off the new buttons and say so in the release note. DevOps OPS-27 asks the same.
- **Q-6** (open). Does counsel's 24 Nov retention answer cover loan payout records? **It blocks nothing technical in release 1.** Paid on and Paid by live and die with the request, and I found no purge job for Employee Advance. It does mean these pay facts have no retention period yet. The spec lists it as blocking nothing; DevOps lists it as a DTC hold. The user decides. My advice: hold DTC on Q1 alone, and track Q-6 as an open retention item for all Employee Advance data.

## 6. What I could not check

- Custom DocPerm on Employee Advance, Company and Payment Entry on DTC and Grace. I would need read access to those sites.
- Whether security.log is written on DTC, Grace or production. I would need server log access, which I must not use.
- Real-browser Desk and phone pages: I relied on QA's run in `04`.

## 7. Residual risk

| Risk | Kind | Accepted by, date |
|---|---|---|
| HR can write a false Paid on. The Version row shows who did it | intentional trade-off | Surbhi, 11 Dec 2026 |
| A deduction can run before the money is paid | **open until Q1**: not accepted on legal grounds | unowned; Surbhi with counsel |
| Loan Approvers see Paid on / Paid by | acceptable simplification | the user, 11 Dec 2026 (01c decisions) |
| F1 to F3 test and gate gaps | temporary debt | **needs an owner and a date from the user** |
| W1 out-of-scope edge | security debt, pre-existing | needs a DocPerm check on DTC and Grace; not accepted by anyone yet |

## 8. Subtract pass

Removed from my draft: a finding that `get_home` lacks `no-store` (Frappe's default covers it, proven); a finding about the HR+System Manager Home scope (it matches the Desk list); a finding on `record_payment` allowing leavers (recording a payment that was made before someone left is legitimate). Kept: three P3s and two P4s, each tied to a line.
