# ALV-729 - Senior architect review (step 5)

**Verdict: SHIP WITH FIXES.** The gate is correct in all four places Surbhi named, and nothing leaks. But one side effect needs her written yes: HR's attendance figure still leaves out the "doubtful" days. HR now loses the note that says so, and only a System Manager can clear those days.

`SHIP WITH FIXES` means ready to show Surbhi for a decision. It is not permission to push or deploy.

## Where I looked

- Worktree `.claude/worktrees/alv-729-data-review-sm`, branch `slice/alv-729-data-review-sm`.
- Change reviewed: `git diff 896c69d2..c8d51926` (4 commits, all by `surbhigoyal7381-agent`).
- During my review, a fifth commit landed on this branch: `297d9550`. It only adds `06-security-review.md` and changes no code. I did not repeat that review.
- `origin/dev` is now 6 commits past `896c69d2` (head `b0553902`). None of those commits touches a file this slice touches (proven: compared the two file lists). A rebase is still needed before the merge.
- I ran `alvoraa_portal/tests/next_frame_test.js` with Node and the jsdom copy from the main checkout's `node_modules`: **93 passed, 0 failed**. Then I switched the menu rule back to `f.is_hr`. Two ALV-729 assertions failed (91/2), so the test can fail. Then I restored the file, and `git status` is clean.
- **I did not run any Python test.** The engineer's stack for this worktree is not running, and the shared `hrlocal-bench` has only `ppj.localhost` and `test_site`. So every Python test result in `03` is **not checked** by me. I read the tests instead.
- The process artifacts are thin. There is no `00-impact-analysis.md`, no `01*` and no `02-functional-spec.md` for this ticket. I judged it against Surbhi's 19 Dec decision as quoted in the brief, plus `03`. The seven-dimension table in `03` stands in for the impact analysis. **This change skipped the written impact analysis.** It is small, so I am not blocking on it, but it is named here.

## Majors

**M1 (P2, needs her written acceptance): HR's attendance figure leaves out days without saying so, and only a System Manager can clear them.** Proven in code.
- **What the code does.** `org_figures.attendance_figures` (`org_figures.py:209`) still drops every Open "Doubtful day" from HR analytics, for HR too. The only explanation is the note in `portal.js:18112-18116`: "...These days are left out of the attendance figures below until HR fixes or confirms them". That note comes from `review.doubtful_dates`, and `hr_api.py:959` now sends `review: None` to HR.
- **What breaks.** Take an HR Manager without System Manager, at a branch whose punch reader died for a day. Their attendance % quietly excludes that day, and nothing on the screen says so. Leaders keep seeing "Needs review" (`portal.js:18122`, `:18207-18218`) until a System Manager confirms the day.
- **Why it matters.** This is rung 3: the number HR reads is right but unexplained. Surbhi approved hiding "the HR analytics lines". Hiding the doubtful-day warning is one of those lines. So this is approved behaviour, but its effect may not have been seen.
- **Smallest fix, if she wants one.** Keep sending `doubtful_dates` to HR (the warning only, with no count and no button), and change the words "until HR fixes" to "until your System Manager confirms". Otherwise, get her written acceptance.

**M2 (P2, must-know question): Who holds System Manager on each live site? This decides whether anybody acts on the morning alert.** Not checked.
- **What changed.** `_system_managers()` (`data_review.py:967-980`) now receives the ALV-440 alert, for example "a branch that sends far fewer punches ... will reach pay" (`data_review.py:1093-1095`). HR Managers no longer receive it.
- **What can go wrong.** On a site where System Manager is held only by Alvora staff, or by a service login (for example a sync user), the client's own HR is no longer told that a device has stopped.
- **The question.** On dtc, aahr and Grace, which enabled users with an email hold System Manager? I am ranking this as P2 until that list is read on each site.

## Minors

- **m1 (P3) The Desk refusal points HR to a page they can no longer open.** `alvoraa_data_review_item.py:96-97` tells a Desk user to "confirm them from Data to review in the portal". HR still has Desk write on this DocType (left as is on purpose), so HR are the people who will see this message. Suggested wording: "...or ask a System Manager to confirm them in Data to review."
- **m2 (P3) Confirming fails with a misleading message if a site has Custom DocPerm rows for this DocType.** System Manager's write comes only from the DocType JSON (`alvoraa_data_review_item.json:221-226`). A site with Custom DocPerm rows for "Alvoraa Data Review Item" ignores the JSON, so `has_permission(write)` fails at `data_review.py:1394`. The System Manager then reads "It may belong to another branch or company". This is inferred from how Frappe handles Custom DocPerm; I did not check the live sites. Before release, check each site for Custom DocPerm rows on this DocType.
- **m3 (P3) A System Manager limited by branch sees that branch in every company.** `hr_scope` gives a System Manager every company and narrows by branch only. So a Branch record shared by two companies shows both. `03` finding 1 says so honestly. The test `test_branch_hr_is_never_told_another_company` (`test_punch_feed_alv440.py:502`) now passes only because the two branch names differ. It no longer proves the company half. The older test of a same-named branch in another company was deleted.

## Nits

- `03` line 6 says "no DocType JSON change". Commit `8288b098` made one.
- The docstring of `test_alv729_a_plain_system_manager_sees_every_company_and_can_confirm` says "the DocType gives that role read only". That is no longer true.
- In `test_data_review_012.py` and `test_morning_checks_edges_012.py`, the Company permissions on the new System Manager fixtures do nothing: `hr_scope` ignores them for a System Manager.
- In `next_frame_test.js:300`, the fixture has `is_system_manager: true` with `is_hr: false`. That combination cannot happen in the app (`hr_api.py:336`).

## Persona matrix (proven by reading the code)

| Persona | Menu, both frames | Page and confirm | Analytics lines | Morning mail and desk bell | Badge |
|---|---|---|---|---|---|
| HR Manager or HR User only | hidden (`next-frame.js:131`, `portal.js:15215`) | refused, SEC-7 (`data_review.py:1168`) | `None` (`hr_api.py:959`) | not sent | none (`hr_api.py:412`, `frame_api.py:318`) |
| System Manager only | shown | allowed, all companies; confirm needs the migrated DocPerm | shown | sent | shown |
| HR + System Manager | shown | allowed | shown | sent | shown |
| Administrator | shown (has the Administrator role, `hr_api.py:335`) | allowed | shown | never mailed (as before) | shown |
| Employee, manager, Leadership | hidden | refused | n/a | not sent | none |

- A deep link to `#company/data` for HR shows the "refused" state (`next-frame.js:576`).
- In the old frame, `drLoad` calls the gated endpoint, so a cached page still meets the server refusal.
- The cached portal context is safe. The badge count is added outside the cache, and `is_system_manager` was already a key in that context, so a stale cache shows nothing wrong.
- I found no Data to review entry in `next-home.js`, `next-inbox.js`, the portal notices, `hrms/` or `alvoraa_goals/` (grep).
- Notification Log rows already sent to HR stay in place. `03` records this as known debt.

## The morning job

It runs as Administrator.
- The records are written by the morning check, which does not depend on anyone's roles.
- `tell_hr_about` loops over the System Managers and filters each person's findings through `hr_scope(user)`, not the session user (`data_review.py:983-1020`).
- Only the list of recipients changed. Proven by reading the code; no run.

## What a migrate does

- `modified` was bumped (`.json:202`), so `bench migrate` re-syncs the DocType. That gives System Manager `write` on each site.
- No data changes and no patch runs.
- Desk effect: a System Manager can now open the record form for editing. Every save without `via_rule_check` or `via_confirm` is refused (`alvoraa_data_review_item.py:57-75`). The DocType has no rename and no delete rights.
- Until the migrate runs, a plain System Manager can open the page but cannot confirm.

## Acceptance check

| Requirement | Status | Evidence |
|---|---|---|
| Menu hidden for HR in both frames | met | JS test ran and can fail; the old frame is covered by a source test (read only, not run) |
| Page and server gate | met | `test_personas_012` (read only) |
| Analytics lines and button hidden | met | `hr_api.py:959`; the button is drawn only when `open_count` is above 0 |
| Morning mail goes to System Managers | met | `test_alv729_the_mail_goes_...` asserts the HR-only person is not mailed (read only) |
| Same on every site, no setting, nothing deleted | met | no setting added; no delete code |
| System Manager write, normal Frappe confirm | met | `.json:225`; no new `ignore_permissions` |

## Seven dimensions: `03`'s claim against the code

| Dimension | `03` says | What I found |
|---|---|---|
| Performance | neutral or slightly better | Agree. The HR analytics call no longer runs the summary query. `get_roles` is cached. |
| Security | improves | Agree. The gate is server-side in all three endpoints and in the count. |
| Reliability | neutral | Agree, but see M2: the alert can now reach nobody who acts on it. |
| Scalability | neutral | Agree. |
| Maintainability | neutral | Agree. One rule, `may_open_data_review`, used in 5 places. The name `open_count_for_hr` is now wrong but harmless. |
| Data integrity | neutral | Agree. |
| Compliance and privacy | improves | Agree on fewer readers. Partial on honesty, see M1. |

## What to delete

Nothing in the code. It is the smallest route: an existing role, a one-line DocPerm change, and one rule function. `HR_ROLES` was already removed. The four Nits above are leftover text to tidy.

## What was done well

- One rule function (`may_open_data_review`) serves the menu, the page, the count, the analytics lines and the mail, so the five cannot drift apart.
- Write was given on the DocType instead of adding a code path that skips the role check. The `ignore_permissions` ceiling stays at 0.
- The frame drops the count for anybody who is not a System Manager, even if a count reaches it (`test_frame_api_034`).

## Confidence

- **Proven**: the gates, the persona matrix and the JS test (run, and broken on purpose).
- **Not checked**: every Python test result, the System Manager lists on the live sites (M2), and Custom DocPerm on the live sites (m2).
- **Subtract pass**: I removed a repeat of the security review's endpoint table. Nothing else.

---

## Round 2 (19 Dec 2026): re-review after the fix round

**Verdict: SHIP WITH FIXES.** No new code finding. What is still open is release work on the live sites, not code.

**What I read:**
- Branch `slice/alv-729-data-review-sm`, head `a05d587d`. It sits on top of `origin/dev` `b0553902` (proven with `git merge-base --is-ancestor`).
- The fix diff: `git diff 55782954..a05d587d`.
- The findings in `06-security-review.md`.

**What I ran:**
- `next_frame_test.js`: 92 passed, 0 failed. That is one fewer than round 1, because the impossible-fixture assertion was removed.
- I ran no Python test. Python results are still **not checked** by me.

### The new yes/no answer for HR

The server sends HR one yes/no field, `days_left_out`.
- **It leaks nothing (proven by reading).** `hr_api.py:960-962` replaces HR's whole `review` object with `{"days_left_out": bool(review["doubtful_dates"])}`. No count, no dates and no record names leave the server.
- **It respects HR's scope.** The yes/no is worked out by `review_summary(scope)` inside HR's own scope, through `get_list` and the row filter. So it can only say "yes" about HR's own branches and companies.
- **What the screen does for HR.** `portal.js:18118-18121` draws the one approved sentence. The dated note and the "Open Data to review" button do not appear, because `doubtful_dates` and `open_count` are missing for HR. The badge stays at 0.
- **System Managers** do not get the yes/no field, so they see only the full lines as before.
- **Cost:** HR's analytics call runs the summary query again. This is the same cost as before ALV-729, so neutral.

### Can the new tests fail?

| Test | Can it fail? | Why |
|---|---|---|
| `test_alv729_hr_gets_one_yes_or_no_...` (`test_personas_012`) | yes | It asserts the exact dict `{"days_left_out": True}`, then `False` with a patched summary. A count, a date or `None` would fail it. The `True` half needs the fixture's Lakeside doubtful days (inferred from the test's own message; not run). |
| `test_alv729_hr_gets_one_warning_line_and_no_button` (`test_data_review_page_012`) | yes | It checks the source text. Its four conditions hold on the current `portal.js` (I checked them with a Python snippet). Removing the line or its `if` breaks it. |
| `test_alv729_hr_refused_..._sec7_line` (`test_data_review_012`) | yes | `refuse()` calls the module-level `log_refusal` (`access.py:97`), which is what the test patches. Inferred; not run. |
| `test_alv729_a_branch_limited_system_manager_..._shared_branch...` (`test_punch_feed_alv440`) | yes | It pins the real behaviour: both companies are read. A change to company scoping would break it. |

### Each finding, closed or open

| Finding | Status |
|---|---|
| M1: HR loses the explanation | **closed**: one line, Surbhi's wording, yes/no only |
| M2 and SEC-1: does the alert reach a real person? | **open on aahr.** Grace was accepted by Surbhi ("nobody there for now"). DTC is covered by her save-rights decision. Neither brief names aahr's System Managers. SEC-1's other point also still holds: an unwatched `admin@`-style login counts as "sent", so the "nobody to tell" log line does not fire. Read aahr's System Manager list before main. |
| m1: Desk message | **closed**: `alvoraa_data_review_item.py:96-97` now says only a System Manager can confirm |
| m2: Custom DocPerm | **open, release step**: DTC's own System Manager row gets write=1 by hand after main (her decision). aahr and Grace were not checked for Custom DocPerm rows. |
| m3: branch-limited System Manager | **closed as accepted**: the real behaviour is now pinned by a test |
| SEC-2: no SEC-7 log test | **closed** |
| SEC-3: Administrator role vs login (P4) | open, backlog. Left alone on purpose. |
| SEC-4: stale words | **partly closed**. The docstring is fixed. `03-implementation-notes.md` line 6 **still** says "no DocType JSON change", even though the fix-round notes claim it was fixed. |
| SEC-5: old bell rows | open, temporary debt, as recorded |
| Nits | closed, except the `03` line 6 above. New nit: the System-Manager-only dated note (`portal.js:18115`) still says "until HR fixes or confirms them". |

**Subtract pass:** nothing to delete in the fix. The yes/no field is the smallest thing that keeps HR's figure honest.
