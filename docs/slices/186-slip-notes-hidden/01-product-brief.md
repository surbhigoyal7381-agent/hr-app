---
slice: 186-slip-notes-hidden
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-17
status: draft
inputs: [01a-ux-opportunities.md, 07-devops-inputs.md §1, facts given by the main session (ALV-708)]
---

# Slice 186 — HR notes on a Salary Slip stay HR-only (ALV-708)

**Risk tier: 1** (who can see what, pay data, personal data). Strong engineer, independent review, separate security check.

**What I read:** worktree `.claude/worktrees/186-slip-notes-hidden`, branch `slice/186-slip-notes-hidden`, SHA `a4fca9c82` (said to be from `origin/dev`). **Not checked:** `git rev-list` against `origin/dev` — I had no shell this run. The slice depends on files that exist at this SHA, so the risk is small, but the engineer should run it. Labels: **given** = stated by the main session, not rechecked by me. **proven** = I read it in this checkout. **inferred** / **not checked** as stated.

## 1. The answer first

**Bad news first.** An employee can read HR's private notes on their own Salary Slip today. Four server paths return them (given: proven over real HTTP on a local bench). **No note exists yet on any production slip** (given: 7 of 7 sites, 17 Dec). So nothing has leaked. **The first note will be written the day DTC runs its first payroll, or Grace turns held days on.** After that day, the leak is live.

**Second bad news.** The existing Employee Advance comment guard will probably not stop the main path. Frappe's form loader reads comments in a way that skips permission hooks (given: Frappe v16.35.0 source, `frappe/desk/form/load.py`, `add_comments` ~149 and `get_comments` ~278 use `frappe.get_all`). Copying the Advance guard alone would leave the leak open. The same doubt then applies to Employee Advance itself (inferred, not tested; see Open question 4).

**Recommendation:** build it. It is a small, back-end, hide-on-read guard. Do it **before** the first held-day note is written. No new screen. No data change.

## 2. Job to be done

> "As the HR person who writes a candid note on a held day, I want to know the employee cannot read it, so I can write what is true without worrying about how it reads on their phone."

- **Persona:** HR Manager (the writer). **Employee:** nothing changes except they are never shown HR's working words. **CXO:** no change.
- **Why the note is dangerous to an employee (proven, `_held_note` in `payroll_slip.py`):** it says days are "neither paid nor deducted until HR approves". That is HR language. An employee would read it as a pay cut or an accusation.

## 3. Current pain

No data, so a story. Priya, a housekeeping worker at DTC, opens her own payslip in Desk or through an API call from a curious relative's laptop. On the slip's timeline she sees "3 days held, neither paid nor deducted until HR approves." No one explained it to her. She asks her supervisor, who cannot answer. The note was meant for HR. It reached her first, without context. No survey number here; I will not invent one.

## 4. Competitors (all `[recall — verify]`; the UX scan did no research, and I did none)

| Product | Inference from recall | Label |
|---|---|---|
| Keka, Darwinbox, greytHR, Zoho People | Employee gets a published payslip; payroll remarks sit in admin screens | `[recall — verify]` |
| Workday, SuccessFactors | Field and note permissions are separate per role | `[recall — verify]` |
| Frappe HR standard | Notes are Comments on the slip, so they follow the slip's read right. That is the gap we are closing. | proven (given facts: Employee has read on the slip) |

**What we will deliberately not do that they do:** publish remarks to the employee, or build a separate HR payroll console. They split the notes into another screen. We keep HR's notes on the slip's timeline, where HR already looks, and hide them on the server. That is fewer screens for HR and no second record to keep in step. (Inference, weak, because the table is recall.)

## 5. Three ways to solve it

| Way | What | Verdict |
|---|---|---|
| Conventional | Copy the Advance guard for Salary Slip | **Rejected.** Probably leaves the form path open (given). |
| Better | Extend the existing Comment rules **and** guard the form loader and the `_comments` column, in one rule for non-HR readers | **Proposed.** |
| Reimagined | Stop writing HR notes as Comments. Store them in an HR-only field (permlevel) | Rejected. It changes the write path, and existing notes and any customer tooling lean on Comments. A bigger change for the same outcome. |
| Do not build | Stop writing notes | Rejected. HR needs the record (the held-day note exists for HR). |

Rung on the cost ladder: **customisation of existing hooks** (extend the Comment functions, add one form-load override, blank `_comments` for non-HR). No new DocType, no new app. Cheaper rungs rejected: configuration cannot hide a Comment from someone who can read the slip (nothing in DocPerm does that, inferred); "already there" fails because the Advance guard does not cover the form path (given).

## 6. Kano class and demand (proxy)

- **Must-be (M), proxy.** An employee seeing HR's private notes breaks trust. Nobody gives credit for hiding them. Everyone is angry if they leak.
- **Demand evidence:** no customer asked (**seen: none**). The trigger is our own audit of ALV-708. Not a customer-requested feature.
- **What would change my mind:** a customer who wants the employee to see HR's note. That would be a different slice ("notes for the employee", written in plain words).

## 7. Persona enhancements

| Persona | Enhancement | In this slice? | Why |
|---|---|---|---|
| Employee | Notes never returned; own slip and ESS Pay screen unchanged | **Yes** | The whole fix |
| Employee | Plain-words held-day message on their payslip | **No** (out of scope as given) | Separate design; HR's wording cannot be reused |
| Frontline employee (phone only) | Nothing new. They never open Desk, so they were least at risk, but API paths work from a phone browser | Covered by the guard | The guard is server-side |
| Line manager | None. No slip read today (`manager_scope.py` docstring, proven). Acceptance line only | **Yes (test line)** | Make it explicit |
| HR Manager | Reads and writes notes exactly as now | **Yes** | Main regression risk |
| HR Manager | One-line hint: "Notes here are visible to HR only. The employee cannot see them." | **Ask Surbhi** (see 12) | About one line in `salary_slip_recovery.js` (proven loaded for Salary Slip, `hooks.py` line 141) |
| CXO | None; behaves as HR if they have HR scope | **Confirm only** | |

## 8. The WOW

Small, because this is a guard. The moment is HR's, and the employee never sees it.

- **Screen:** Desk, Salary Slip, the box where HR types a note.
- **Micro-copy under the box (if Surbhi says yes):** **"Notes here are visible to HR only. The employee cannot see them."**
- **Why it counts:** HR writes the honest note, and what they read on screen is true.
- If Surbhi says no to the hint, there is **no visible WOW**. The slice is a protection, and I will not invent one.

## 9. Thin slice

**Needed to validate now:**
1. A person without HR access gets no note text from any of: the form loader (`getdoc`, `get_docinfo`), the `_comments` column (form, list, reportview, export), `/api/resource/Comment`, `frappe.client.get`.
2. An HR person in scope still sees and writes notes.
3. The Employee Advance rule works exactly as before (one function per hook key, so the two rules must be joined, proven in `01a` and `07`).

**Needed before it ships:** one real-HTTP test per path, each shown to fail before the guard exists. A test that a fresh slip really gets the held-day note (so the guard is not hiding an empty set).

**Worth doing later:** plain-words employee message on held days; Employee Advance form-path fix if the doubt is confirmed (its own ticket).

**Not doing:** clearing patch for `_comments` (0 notes today; hiding on read needs none); new HR notes screen; a "no comment leaks on any doctype" scanner; changing the employee's payslip; realtime-event filtering (not checked; flagged).

## 10. Run-side reality (`07` §1)

No migrate, no new container, no job, no money. Per-request cost is one lookup (estimate, not measured). Avoid a query per row on the payroll register (about 2,000 slips on a large tenant, estimate). Rollback is redeploy the old tag; there is no data step to undo. Rollout: local, dev, main, each on Surbhi's word. After deploy, read it back **as an employee on dev**, do not trust a green run.

## 11. Success criteria

| Measure | Baseline | Target | How |
|---|---|---|---|
| Paths that return a note to an employee | 4 (given) | 0 | One real-request test per path, run in CI |
| HR can still read and write a note | works today | still works | Test as HR in scope |
| Employee reads own slip and ESS Pay screen | works today | unchanged | Test, plus a read-back on dev as an employee |
| Support tickets "employee saw an HR note" | baseline unknown, measure first | 0 | Ticket tag |

No vanity measures. No AI in this slice.

## 12. Two decisions for Surbhi (from the UX scan)

| # | Question | My recommendation | If you say no |
|---|---|---|---|
| D1 | Include the slip's **Version history** (ALV-487 change tracking) in the guard? | **Yes if the engineer finds it is the same small rule; otherwise a separate ticket.** Employee Advance's guard already covers Version. The history may show HR's after-submit edits to the employee (**not checked**). | Employee may see who edited the slip after submit and what changed. |
| D2 | Add the one-line HR hint above the note box? | **Yes**, only if it fits in the existing `salary_slip_recovery.js`. Drop it if it needs more. | No visible change at all. |

## 13. Regulatory read

1. **Regime:** data protection (DPDP). Pay-related personal data. Our own SEC 391 note says security refusals have never been logged, so a refusal here must not rely on a log (not checked in this slice).
2. **Whose duty:** the employer's (our customer's) duty to restrict access to personal data. This slice **helps the customer discharge it**, which also helps in security reviews. ⚠ **Not a lawyer; not claiming a legal ruling.**
3. **What it makes possible:** no new data, no new visibility. It **removes** visibility. The stored note is unchanged.
4. **Honest downside:** if the front page said "employees could read HR's pay notes and we knew", we could not defend it. Today it is defensible only because the note count is zero. Ship before that changes.

## 14. Persona scenarios

**Cross-functional impact**

| Scenario | Effect | Size | In / out |
|---|---|---|---|
| Employee Advance comments share the same hook | Joining the two rules wrongly drops the Advance guard silently | M | **In** (test) |
| Other Comment rules: `grooming.refuse_side_record` validate hook | Must keep working | S | **In** (test) |
| Payroll report / register and Excel export include `_comments` | HR export must still show notes if it did; non-HR gets blank | M | **In** |
| Employee moves to a new manager, or leaves, mid-month | Guard must follow "own slip" or "HR scope", not manager; leaver's old slips stay hidden | M | **In** |
| Slip print view, PDF, email | Notes not in the print (given); custom print formats not checked | S | **Ask** (engineer to check) |
| A person who is a manager and also HR | HR scope wins; sees notes | S | **In** |
| Realtime "doc changed" ping to an employee's open slip | May cause a refetch, which the guard then answers safely; payload not checked | S | **Out**, flagged |
| Held-day note wording | Moot once hidden; reuse for employees would need rewriting | S | **Out** |

**Persona usage bias**

| Scenario | Effect | Size | In / out |
|---|---|---|---|
| HR works in bulk (payroll register, 2,000 slips) | Slow if the guard asks one query per row | M | **In** (no per-row query) |
| Employee on a phone only, never Desk | Safe for the screen, but a curious user can hit the API | S | **In** (server guard) |
| HR writes the note, then the employee refreshes the slip | Employee sees nothing, not even an empty box that looks odd | S | **Ask**: should the timeline be absent, or empty, for the employee? (Open question 3) |
| CXO looks once a month | No change | S | **In** |

**Persona psychology**

| Scenario | Effect | Size | In / out |
|---|---|---|---|
| Employee sees "neither paid nor deducted" with no context | Fear of a pay cut; trust drops | High | **In** (this is the point) |
| HR does not know notes are private, and writes carefully or not at all | Weaker record | S | **Ask** (D2) |
| A refusal message that names a person or amount | Leaks the very thing hidden | M | **In**: refuse as "not found", name nothing |
| Employee thinks HR hides something about their pay | Possible, once they know notes exist. This is the price of privacy | S | **Out**; the fix is a plain-words employee message later |
| HR gets blamed if a note ever leaked | Real; a test that fails on a leak protects them | M | **In** |

## 15. Workflow flowchart (plain words)

```mermaid
flowchart TD
  A[HR opens an employee's payslip] --> B[HR writes a note on a held day]
  B --> C[The note is saved on the slip]
  C --> D{Who opens the slip?}
  D -->|HR person in scope| E[Sees the note and can add more]
  D -->|The employee| F[Sees their own payslip, deductions and pay as before]
  F --> G[Sees no HR notes on screen, in a list or in a download]
  D -->|The employee's manager, not HR| H[Cannot open the slip, sees no note]
  D -->|Another employee| I[Told the slip was not found]
  D -->|An advance request instead of a slip| J[Works exactly as before]
  E --> K[HR leaves, or the employee moves manager]
  K --> D
```

## 16. Risks and honest downside (red-team)

- **Guard misses one path.** Highest risk. Mitigation: one real-request test per path, each shown to fail first.
- **10x data:** a per-row lookup on the payroll register would slow it. Mitigation above.
- **Missing or bad data:** a slip with no employee link must default to hide, not show.
- **Employee leaves or manager changes mid-flow:** covered above.
- **Customer configures it wrong:** they cannot; there is no setting. That is on purpose.
- **Support tickets expected:** "HR cannot see the note" if the HR scope check is too narrow. Test HR with a branch-scoped role.
- **Cheapest check before building:** the engineer proves, with a failing test, that the Advance guard does not stop the form path. If it does stop it, the slice shrinks to the `_comments` column only.

## 17. Thriving-workplace lens

- **Engagement:** no effect.
- **Collaboration:** no effect. HR's record stays useful to HR.
- **Inclusiveness:** protects the phone-only and low-literacy worker, who would be least able to read HR language.
- **Transparency:** this slice **reduces** what is visible, on purpose. HR's working notes are not the employee's record. The fair answer for the employee is a plain-words explanation later, not HR's raw note. No surveillance risk added.

## 18. Subtract pass

Removed from my own draft: a separate competitor deep dive (no evidence available), a notification when a note is added, a realtime filter, a new settings switch. Kept: two Surbhi decisions. Removed nothing from the thin slice itself, because each of its three items fails the goal if dropped.

## Kill criteria

Stop and re-brief if any of these is seen:
- The engineer shows Employee does **not** hold read on Salary Slip on production, and the leak is only on the local bench. Then this becomes a smaller fix.
- Closing the form path needs a change to Frappe core, a new app, or a data migration.
- The guard slows the payroll register past the budget in `nfr-budget.md` (not read this run).
- HR in scope cannot read a note in any test.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | D1: include Version history? | Surbhi | The spec's scope |
| 2 | D2: add the HR hint? | Surbhi | Design (none) and spec |
| 3 | For the employee, should the timeline be absent or just empty of notes? Info/Edit timeline entries (assignments, shares) follow the same rule or not? (`07` OPS-5) | Surbhi, with UX | Spec |
| 4 | Does the same form-path gap exist on Employee Advance today? If yes, raise a separate ticket. | Security engineer | Whether a second slice is needed (not this one) |
| 5 | Do custom print formats or the portal slip view ever pull comments? | Engineer | Test list |
| 6 | The comment in `hr_api.py` says Employee no longer reads Salary Slip; production says otherwise (given). Should the comment be corrected, or the permission removed? Removing permission is a **different, bigger** change and not in this slice. | Surbhi | Whether a follow-up slice exists |

## Assumptions

- `[ASSUMPTION]` The "given" production facts of 17 Dec (7 sites, 0 notes, Employee read on all) are correct. I did not recheck them.
- `[ASSUMPTION]` The Frappe v16.35.0 behaviour the main session read applies to the version running on every tenant.
- `[ASSUMPTION]` Line managers have no Salary Slip read (from the `manager_scope.py` docstring; not tested). A manager who is also HR counts as HR.
- `[ASSUMPTION]` "HR access" means the existing HR roles and branch scope; no new role.
- `[ASSUMPTION]` Version rows may expose edits; **not checked**.

## Handoff note

Next agents (design is skipped except for the optional hint wording; security requirements next): do not copy the Employee Advance guard as is. It uses a Comment permission hook, and the form loader reads comments with `get_all`, which ignores that hook. Prove it with a failing test first. Cover the `_comments` column too, which is a separate leak outside the Comment table. Join the Advance rule and the slip rule in one function; never add a second hook entry. No clearing patch. Refusals must look like "not found" and name no person or amount. I did not run `git rev-list` against `origin/dev`; please do before coding.

## Her decisions on §12 (17 Dec 2026)
Her answer: "yes, yes".
- **D1, Version history:** yes. The guard also hides the slip's change history (Version rows) from anyone without HR access. If that turns out not to be a small rule like the Comment one, the engineer says so at the strategy gate before building it.
- **D2, the HR hint:** yes. HR sees "Notes here are visible to HR only. The employee cannot see them." on the slip, in the existing `salary_slip_recovery.js`, with no new file.

## Brief gate (18 Dec 2026)
Her answer: "build this".
- Open question 3 (timeline absent or empty for the employee) was not answered. Default used: **absent** (my recommendation), marked as a default she can change at the design check.
