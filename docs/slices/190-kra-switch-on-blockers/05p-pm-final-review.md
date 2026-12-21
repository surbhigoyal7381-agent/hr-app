# Slice 190 - PM final review (step 5c)

**Reviewer:** `hrms-product-manager`, 21 Dec 2026. Risk tier 1. I recommend; Surbhi decides. I am not a lawyer.
**What I read:** worktree `/Users/mac/hr-app/.claude/worktrees/190-kra-switch-on-blockers`, branch `slice/190-kra-switch-on-blockers`. The session snapshot names `4eb9e5e1` as the newest commit; **I could not run git** (no shell), so I did not check the head, nor `dev...origin/dev`. Files read in full: 00, 03 (with Round 2), 04, 05 (with re-review), 06 (with re-review), 07 §5, the 178 memory note. Code read: `kra_scoring.py` 560-695, `hr_api.update_goal_status` 3881-3905. **I ran no test and no probe.** Where I say "proven" below it means: I read the line, or a reviewer says they ran it and I found no contradiction. Labels: **proven** (read by me) · **reported** (a reviewer's run, not repeated by me) · **inferred** · **not checked**.

## Bad news first

1. **By KRA is not ready to switch on, even if this slice is pushed.** ALV-719 item 5 (the fresh, independent security review of the whole By KRA design) is **still owed** (06 says so itself, line 6). Your own 17 Dec rule is "no By KRA switch-on before ALV-719 is closed". The two tenant reads (item 4) and the access re-count are also still to run, on your word, per site.
2. **Two documents say you decided something you did not.** 06 line 72 says a new objective or measure after generation is allowed: "her decision, pinned by a test". 03 Round 2, "Known gaps", says "(she asked for this)". 03 round 1 says the opposite, "Say if she wants either closed". Your 20 and 21 Dec decisions do not mention it. **Treat it as open (D1 below).** Both lines should be corrected.
3. **Four decisions are open** and are listed at the end. None is written as decided.

## 1 · Persona needs

| Persona | Need or promise | Status | Evidence |
|---|---|---|---|
| **Employee** | After HR generates her appraisal, she cannot cancel, restore, delete, retype or move her own objective or measure (decision 1) | **Met** | `review_started` (`kra_scoring.py` 563) feeds `_after_approval` (592-602); saved owner used (621-624); 04 and 05 report the lock tests and break-tests (reported) |
| Employee | The three ways round it are shut: move an item in, cancel a measure filed under another cycle, re-parent a measure | **Met** | `_by_kra_cycles` (580-589), `refuse_membership_change` with `target_cycle` (664-682) proven; architect re-ran probes (reported) |
| Employee | Before generation she can still tidy up | **Partly met** | True without a reading. **Not true** for an item with an approved reading moved *into* a By KRA cycle (Architect R2-1, reported by probe; follows from line 676) |
| Employee | The refusal tells her what happened and what to do | **Partly met** | Texts name the cause and the next step ("Ask your manager or HR", lines 635-682) - proven. They reach her through the existing error path; **not traced on a phone** (03, 04 both say so). Wording problems in section 3 |
| **Manager** | Can still cancel, delete, move for a direct report | **Met** | `may_change_after_approval` unchanged (05, 06); `update_goal_status` allows a direct report (hr_api 3889-3896) - proven |
| Manager | A manager two or more levels up can do it from the portal | **Not met, not new** | The portal call lets only the direct manager or HR through (3889-3896); Desk lets the whole subtree. Proven by reading; existed before this slice |
| **HR of one company** | Reads and acts inside its own companies only: audit log, goal history, goal comments, goal lists | **Met** for plain HR | ALV-713 hooks (05: 713a-c Met, reported); ALV-746 three portal calls via `_hr_target_employee` (05, 06 re-review: proven by reading, 7 tests reported) |
| HR of one company | Generates the appraisals on DTC and Grace | **Partly met** | Decision 3 is a switch-on step, not code. The login must be **named and its Company rows shown** (07 check 7). Not done yet |
| **HR + System Manager** | Held to its own companies, same as plain HR | **Not met on the portal** | Desk and REST are scoped (Version, Comment, audit log: reported). The three portal calls still return other companies (Security R2-1: `permitted_employee_filters` gives every employee to System Manager; reported, from code) |
| **CXO** | Still sees all companies' goals and audit rows | **Not checked** | No CXO role exists in code. The tests use "HR with Company rows for both companies" as a stand-in (04). Real DTC and Grace CXO rows not read |
| **Administrator** | Sees all in Desk; gets no Company permission; does not generate appraisals | **Met as decided; open to confirm on the site** | Hooks return open for Administrator (05, reported). That Administrator has no Company row and so cannot open the ready list rests on the 18 Dec count in 178 doc 09 (inferred, not re-read). Administrator has no Employee record, so portal calls stop for it (06, reported) |

## 2 · Decisions and spec followed

| Decision / criterion | Built? | Difference, and was it approved? |
|---|---|---|
| 20 Dec 1: lock starts when the Appraisal exists (not cancelled) | Yes | None |
| 20 Dec 2: skip R16 in By KRA | Yes (`review_items.py`, two tests, reported) | None |
| 20 Dec 3: HR login with Company permissions, Administrator none | Not code | Switch-on step, still to do |
| 20 Dec 4: reads and re-count just before each switch-on | Not run | Correct: on your word, per site |
| 21 Dec: architect's lock fix (F1) | Yes (re-review SHIP, probes reported) | **Built differently from the wording of decision 1:** see D3 |
| 21 Dec: ALV-746 inside this slice | Yes | HR + System Manager gap left open: see D2 |
| ALV-713 audit log + Version | Yes | Version rows of a deleted goal are hidden from HR; engineer proposed it; **not accepted by name** (06 table) |
| 190 rule: no new field, setting, flag, patch | Yes | Stated proven by diff stat in 03, 05, 07 (reported). No contradiction found |
| Built, not specced: Comment scope on goals; three portal calls | Yes | Approved 21 Dec (ALV-746) |
| Specced, not built: nothing found | - | Items 3, 4, 5 are steps by design |

## 3 · Scenarios no test, spec line or review covers

### Cross-functional impact
| # | Scenario | Effect and size | Recommendation | Label |
|---|---|---|---|---|
| X1 | HR generates for some people, not all. Same team, two rules: one person locked, the next free | Looks unfair. Small, a few days | Accept. Put one line in the HR switch-on note: generate for the whole cycle at once | inferred |
| X2 | HR cancels an appraisal to fix it. The lock opens for that person until it is regenerated | An honest window; also a gaming window. Small | Accept; tell HR | proven (tests: a cancelled Appraisal opens the lock) |
| X3 | Manager changes or the employee transfers company mid-flow. The lock keys on the saved owner and the Appraisal; the manager exemption follows the *current* line manager and HR scope | The old manager or old company's HR loses the power to fix; the new one gains it. Medium if it happens in the cycle | Log a ticket; test one transfer | inferred |
| X4 | A leaver. `update_goal_status` needs an Active report (hr_api 3890), so a manager cannot clean a leaver's objective from the portal; HR can | Small | Accept | proven by reading |
| X5 | Measure under a manager's objective is locked for the employee though it does not count in her score (architect R2-2) | Over-locks; fails closed; manager can act | Backlog (already P4) | reported |
| X6 | Anything that reads the Appraisal later (reports, exports, the DTC reserve and incentive work, ALV-693) | Not looked at. No payroll link seen in the diff | Not checked | not checked |
| X7 | Release: OPS-12 (dev carries slice 188's three DocTypes and ALV-720's deploy files) | A first migrate of new DocTypes inside a "small" release | Your decision, D4 | reported (07) |
| X8 | Grace adds a company later: the admin login cannot see it until a permission is added | Known from 18 Dec | Keep in switch-on checklist | memory |

### Persona usage bias
| # | Scenario | Effect and size | Recommendation | Label |
|---|---|---|---|---|
| U1 | **Phone-only employee** hits the refusal. The text goes through Frappe's error box | May show as a small dialog or a raw error title. Could not check | Do the phone trace before dev proof | not checked |
| U2 | The refusal names fields with Desk labels, e.g. "its Linked Individual Goal cannot be changed" (line 637, 643, labels from `meta.get_label`; the architect's probe shows this wording) | The portal says "objective" and "measure"; this says a Desk word. Confusing | Log a ticket: plain words per verb. Wording only | proven (code); phone not seen |
| U3 | Hindi-first user. All 585 users are `en` and no Hindi text was added (memory) | Gets English. Same as everywhere today | Accept | inferred |
| U4 | "Ask your manager or HR" has no way to ask. No request button. Manager with 40 reports gets asks by word of mouth, then cancels one by one | Real work for managers; slow for the employee. Medium | Accept for this slice (slice 191 is the "manager acts for a report" work). Say so in the release note | inferred |
| U5 | Employee with no manager set, or a manager on leave | The message sends her to a person who may not exist; HR is the fallback | Accept | inferred |
| U6 | The lock starts silently on the day HR generates. Yesterday she could cancel; today she cannot, with no notice | Surprise and a support ticket. Small | Put one line in the generate confirmation or HR note. No new feature | inferred |
| U7 | HR who works in bulk and generates in a batch | Fine: lock follows generation | None | inferred |

### Persona psychology
| # | Scenario | Effect and size | Recommendation | Label |
|---|---|---|---|---|
| P1 | **A refused employee who made an honest mistake** (a duplicate objective). The text is neutral and blames nobody, which is good. It does not say *why*. "You cannot" with no reason can read as "they think I will cheat" | Feels distrusted. Medium, and it lands on the first people to try the feature | Ask you: add one short reason, e.g. "so your review stays fair"? Wording only | inferred |
| P2 | **Adding a stretch objective after generation lowers her own area** (plain average, an unread objective counts 0, per 05 F2, inferred) while cancelling is blocked | The honest, ambitious employee is the one who loses; she learns not to add. This is the live meaning of D1 | Decide D1 knowing this | inferred |
| P3 | **Manager asked to cancel for the employee** feels policed, or quietly helps a favourite (the lock stops only the owner) | Fairness gap that the lock cannot close; the audit log shows who changed what to HR in the company | Accept; say it in the release note | inferred |
| P4 | **HR blamed**: "you pressed Generate and locked me" | Support load on HR in week one | Pair with U6 | inferred |
| P5 | Gaming before generation: she cancels weak objectives early; they are not copied into her review (your decision 1) | Known trade-off; tidying and gaming look the same | Accept (already your decision) | proven (03 says so) |
| P6 | HR + System Manager in company A can still read B's goal comments on the portal | A manager's written words about a named person in another company. Few people hold both roles; **not checked** whether the DTC or Grace admin logins hold HR | D2 | reported |

## Verdict

**Ready with listed gaps** for the push to dev on your word (the code, the tests and both reviews support it), and **not ready for By KRA switch-on** until ALV-719 item 5, the tenant reads and the re-count are done and D1 to D4 are answered.

## Open decisions (none of these is decided)

| ID | Question | My recommendation | Owner | Blocks |
|---|---|---|---|---|
| **D1** | After generation, may an employee **create** a new objective or measure? It is allowed in code (`is_new` returns early). 06 line 72 and 03 Round 2 wrongly say you decided it | Keep allowed: it can only lower her score and needs a manager to approve a reading. Tell her about P2 first. Then fix both documents | You; `hrms-business-analyst` for rule text | Spec wording; switch-on |
| **D2** | **Security R2-1:** HR + System Manager still sees other companies' goals and comments through three portal calls. (A) use the 178 rule there (3 lines, 1 test); (B) accept "System Manager means every company" and keep HR logins free of System Manager | A, since the slice's own rule is the 178 one. First read whether the DTC and Grace admin logins hold both roles | You | Switch-on |
| **D3** | **Architect R2-1:** before generation, an employee cannot move an item that has an approved reading into a By KRA cycle (fails closed; manager can do it) | Accept, and tell her in one sentence that "tidy up" now excludes this | You | Nothing hard |
| **D4** | **DevOps OPS-12:** release all of dev to main with a 188 migrate rehearsal, or cherry-pick 190 only | 190 alone is safe; the full merge is not. Her call before any main word | You | Main |

Smaller, not yet accepted: Version rows of a deleted goal hidden from HR; security m1 (audit rows creatable by System Manager), m2 (Audit Trail page); a pin that a *new* objective is allowed when inserted **as the employee** (05 nit: the test inserts as Administrator).

**Subtract pass:** I dropped four scenarios I could only guess at (Document Follow emails, notification of a manager's cancel, export columns, Hindi strings beyond one line). I deleted nothing from the build; the slice has nothing left to cut.

## Open questions
- Do the DTC and Grace admin logins hold an HR role as well as System Manager? Owner: you, per site, read-only. Blocks: D2.
- Which named HR login generates on each site, and does it hold Company rows? Owner: you. Blocks: switch-on check 7.
- Does a manager's cancel of an employee's objective notify her? Owner: not checked. Blocks: nothing.

## Assumptions
- [ASSUMPTION] The reviewers' reported probe and test results are accurate; I read the code lines named above but ran nothing.
- [ASSUMPTION] No CXO login holds fewer Company rows than the site has; unread.

## Kill criteria
Stop the switch-on if, on the dev proof or the first generated appraisal, a refused employee cannot understand the message on a phone, or the access re-count shows any HR login losing a record it needs.

**Not done:** I could not commit this file. I had no shell. Stage and commit it by path: `git add docs/slices/190-kra-switch-on-blockers/05p-pm-final-review.md`.

---

## What Surbhi decided, 21 Dec 2026

Her words: "yes to all recommendations for 190 and 191".

- **D1:** an employee may still create a new objective or measure after the appraisal is generated. It stays allowed.
- **D2, security R2-1:** close the gap now. In the three portal calls (`get_employee_goals_for_manager`, `get_goal_comments`, `add_goal_comment`), HR who also hold System Manager are held to their Company permissions, using the same check as slice 178 (option A).
- **D3, architect R2-1:** accepted. Before generation, an employee cannot move an item that already has an approved reading into a By KRA cycle. Their manager can.
- **D4, what goes to main:** not decided. I made no recommendation on it, so "yes to all recommendations" does not cover it.

This approves the local build only. It does not approve pushing or deploying.
