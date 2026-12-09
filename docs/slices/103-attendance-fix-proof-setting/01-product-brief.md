---
slice: 103-attendance-fix-proof-setting
ticket: ALV-635
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-09
tier: 1 (a file of personal data is collected; a rule decides who may approve a day that moves pay; Part B adds a bulk decision path)
status: APPROVED to continue by Surbhi, 9 Dec 2026 ("Simplify if there is anything that needs my inputs, else continue to build it"). Open questions 1-8, 10, 11 taken as recommended. Q9 (file clean-up before switch-on) stays hers with counsel; it blocks switch-on, not the build.
read_from: shared checkout /Users/mac/hr-app (STALE: it has no 099 to 102 slice folders) for the code; worktree .claude/worktrees/release-2026-12-09b for 099. I had NO shell, so I could not run git fetch, rev-list, ls-tree or git worktree add. Line numbers are from the shared checkout and may differ on origin/dev.
---

# 103 · A setting that makes proof mandatory on attendance fixes and held-day fixes

**Bad news first (four things).**
1. **The slice number is not fully checked.** 103 is free in `docs/slices/` and in every `.claude/worktrees/*/docs/slices/` I could list (102 is taken: `102-attendance-held-filter-and-branch-grouping`). I could not read `origin/dev`. Someone must run `git ls-tree --name-only origin/dev docs/slices/` before the folder is made.
2. **This file is in the scratchpad, not in a worktree.** I had no way to run `git worktree add`, and writing into a half-made worktree folder would break it. Move it to `docs/slices/103-attendance-fix-proof-setting/01-product-brief.md` once the worktree exists.
3. **The "validate evidence" step the coordinator pointed at is not for attendance or bills.** `can_validate_evidence` and `EVIDENCE_HR_ROLES` (`hr_api.py:3238`, `alvoraa_goals/.../evidence.py:46`) belong to **goal** evidence (`Goal Evidence.validation_status`). Nothing like "Verified" exists for a bill or an attendance request. Part B is new.
4. **There is no bulk approve anywhere.** The 099 brief lists "decide several at once" under *Not doing*. 086 `send_held` and 096 `send_bulk` bulk-**raise** requests for a manager's team; they never approve. `attendance_correction.decide(name, approve, note, seen)` takes one request.

## 1 · Job to be done
Surbhi, 9 Dec 2026 (seen): *"make it a setting for an organisation to choose whether the proof is mandatory or not for the attendance request. i think it wasn't implemented in the held days case. similarly for regularizing the held day also have a document attachment as a proof to validate for the approver before approving. Make it a setting to make it mandatory."* And later: *"allow the approver to first review the attached proof and mark verified and then bulk approve verified on the Approval page."*

One sentence: **"When I approve a day that decides someone's pay, I want to see what the employee said happened, so I am not approving on their word alone, and I want to clear the ones I have checked in one go."**

- **Approver (HR Manager, line manager)**: the person this is for.
- **Employee**: gets one more thing to do, only where their company chooses it. Frontline worker wins any trade-off (product-context §2).
- **HR**: owns the switch.
- **CXO**: no change.

## 2 · What already exists (verified, with where I looked)
| Item | Finding | Evidence |
|---|---|---|
| Day-fix file, ordinary request | Built, **optional**. Employee only. | `portal.js` ~5994 `evInit("ac-file","dayfix",{required:false})`; `raise_correction(..., file_id=None)` `attendance_correction.py:1225` |
| Day-fix file, **held day** | **Not built.** Held-day panel sends `punch_fix.send(date,time,set_aside,note)`: no file argument, no file control. Surbhi's hunch is right. | `punch_fix.py:769`; `portal.js` 6843 `acPfSend`, 6666 `pfxPayload` |
| File on a request, shown to the approver | "Evidence attached · View" on the request card; one file per request; every view logged once per viewer per file per day | `portal.js` 7854; `expense_evidence.py` `open_evidence`, `log_view` |
| Mandatory file, server-side | Exists for **bills only**: `require_bill_before_submit` on `Expense Claim` `before_submit`, with a cutoff so older claims stay decidable. This is the pattern to copy. | `expense_evidence.py:576` |
| Per-company switches | `alvoraa_hold_odd_punch_days`, `alvoraa_monthly_request_limit`, `alvoraa_employee_confirms_changes` are **Custom Fields on Company**, in a "Held Days" section; a Company `validate` hook (`guard_company_settings`) limits who may change them. | `held_day.py:25-50, 113`; `punch_fix.py:37, 121` |
| Tenant-wide switches | Org Settings page (`set_org_setting`), e.g. manager-on-behalf. Switch is **one per site**, not per company. | `org-attendance-switches/03-implementation-notes.md`, `attendance_correction.py:1534` |
| File clean-up | A day-fix file is deleted six months after the person leaves, but that pass is **OFF** until site config sets `alvoraa_dayfix_erase_enabled`. | `expense_evidence.py:206, 895` |
| Approvals page (099) | One page, attendance cards on top, other kinds below. Decides one at a time. | 099 brief §4 |

## 3 · Every way a fix is raised, and my recommendation
"Own" = the employee raised it themselves. "Other" = a manager or HR raised it for them.

| # | Path | Who | File today | Should "proof required" apply? | Recommendation |
|---|---|---|---|---|---|
| 1 | Day-fix form → `raise_correction` | Own | Optional | **Yes** (switch 1) | Make mandatory when switch 1 is on |
| 2 | Held-day panel on the day sheet → `punch_fix.send` | Own | **None, no control** | **Yes** (switch 2) | Add the file control and a `file_id` argument; mandatory when switch 2 is on |
| 3 | `raise_correction` with `missing_time` by API (a held day through the old door) | Own | Server accepts a file; no screen uses it | **Yes** (switch 2) | Same check as 2. Held = `is_punch_fix(doc)` |
| 4 | `raise_for_report` from the day-fix form (manager or HR, one report) | Other | None | **No** | Exempt. The manager's written reason, name on the request and the employee's Confirm (ALV-418/419/430) are the proof of accountability |
| 5 | Held-day panel in someone's month → `raise_for_report` | Other | None | **No** | Exempt, same reason |
| 6 | Team table "Fix" → `raise_for_report` | Other | None | **No** | Exempt |
| 7 | 086 `send_held` (many held days) | Other | None | **No** | Exempt. Asking a manager for 20 photos is not workable |
| 8 | 096 `send_bulk` (many people, up to 7 days) | Other | None | **No** | Exempt, same |
| 9 | `raise_for_report` on your own name | Own | Falls through to #1 | **Yes** | Nothing to build; it calls `raise_correction` |
| 10 | Desk, `/api/resource/Attendance Request`, Data Import | Own or Other | Whatever Desk allows | **Yes if the creator is the employee** | A server rule on the document (section 5), because a screen is not a rule |

**One rule that covers all ten: proof is required only on a request the employee raised for themselves.** A request raised for someone is a manager's word, and the safeguard is already the reason plus the Confirm. This also gives the frontline worker with no smartphone photo a way out that needs **no code**: ask the manager to raise it (path 4 to 8). That is a click or two, so I recommend that over a "no proof possible" box (a box on the form is a nudge to skip proof).

## 4 · Where the setting lives, and one or two
**Decision (Surbhi, 9 Dec 2026): "make the default setting of both proof mandatory" — both switches default to ON (Check, default 1).** Consequence: on release every company on every tenant (DTC included) requires proof at once unless HR unticks it; requests already waiting stay exempt. The compliance item in section 7 (file clean-up off) applies from release day, not from a later switch-on.

**Original recommendation: two switches, both Custom Fields (Check, default 0) on Company, in the existing "Held Days" section.** Add both names to the tuple `COMPANY_SETTINGS` so the existing guard (HR Manager of that company, System Manager) covers them. Rung: **customisation**. Rejected below it: no standard Frappe field does this. Rejected above it: no new DocType, page or app.

- Switch 1, "Require proof on attendance fix requests".
- Switch 2, "Require proof on held-day fixes".

**Why two, not one:** Surbhi's 3 Nov word was *"leave it non mandatory for attendance request"*. A company may want proof for held days (a missing punch, the commonest case) and not for a "Work from home" fix. Two fields cost the same as one.
**Why per company, not the tenant-wide Org Settings page:** a group with a store and a plant will want different answers. The three sibling switches are already per company. **Cost:** HR sets it on the Company form in Desk, as for the hold switch today (I found no portal screen for the hold switch). If Surbhi wants it on the portal, that is extra work (open question 3).

## 5 · Thin slice
**Part A, the setting (needed to ship; stands alone):**
1. The two Company switches.
2. Held-day panel gets the same file control (`evInit(..., "dayfix", ...)`) and `punch_fix.send` accepts `file_id` the way `raise_correction` does (`reserve` before insert, `attach` after).
3. **The rule sits on the document, not in the endpoints** (copy of `require_bill_before_submit`; the bill rule's own docstring explains why a rule inside an endpoint is not a rule). One Custom Field on Attendance Request, `alvoraa_proof_required` (Check, read-only, server-written). A `before_insert` hook sets it to 1 when: the employee raised it themselves, and the company's switch for that kind (held or ordinary) is on. A `before_submit` hook refuses **approval** (not decline) when it is 1 and there is no file. This covers Desk, the REST API and import.
4. **Old requests are exempt without a date.** A request raised before the switch has the stamp at 0, so it stays fully decidable. This is the lesson of 3 Nov (081): the first day of the rule must not freeze the queue. No cutoff setting needed.
5. The two raise endpoints also refuse a missing file at filing time, in plain words, so the employee hears it before they send, not after.
6. Words on the form change when the file is required: the grey hint says what proof is wanted and still says who sees it (section 7).

**Part B, Verified and bulk approve (separate cut; I recommend it ships after 099 is on main and after Part A):**
1. On a request card with a file, the approver taps **View**, then **Mark proof verified**. The server records who, when, and **which file** (three Custom Fields on Attendance Request: verified by, verified on, verified file id). The button appears only where there is a file.
2. On the Approvals page, a **"Approve N verified"** button acts on the ticked verified rows the person can decide **today** (`not_yours_yet`, the raiser rule and company scope unchanged). Up to 20 at a time (the same ceiling Surbhi set for 096 on 4 Dec).
3. Each row calls the existing `decide()` in its own savepoint, as `send_held` does. A held-day (punch fix) row carries its own `seen` token from the page, so it is approved "on exactly what the card showed" (SEC-1 in 087). A row that changed since the page loaded is skipped with a sentence, the rest go.
4. Verified is **void if the file is no longer the verified one** (the stored file id is compared at approval).

**Out of scope (not doing):** proof on leave, shift or other requests; a list of accepted proof types; proof by reason; routing a file to someone other than the manager (081 §3.4 says reopen this question; I answer it in section 7); a "send back to add proof" state; adding a file to a request already sent (withdraw and raise again does it); proof for manager or HR on-behalf requests; any AI or image check of the proof; a new report; a new settings page.

**Cheaper than Part B:** with Part A alone the approver already opens the file and presses Approve per request: one open and one tap each. If a manager has 5 a week, that is fine. **Evidence required:** how many waiting fixes does one approver clear per month at DTC? I do not have that number. If it is small, drop Part B. I did not mark B "recommended to build now" for this reason.

**Subtract pass.** I removed: a cutoff-date setting (the stamp does it), a "no proof possible" checkbox (the on-behalf path does it), a "send back" state, a third switch for Part B, a separate Verified check field (verified-by being set is the flag), proof for on-behalf bulk sends. I kept two switches on purpose.

## 6 · Workflow flowchart (functional, plain words)
Redrawn 9 Dec 2026 on Surbhi's feedback: the brief's flowchart shows only what people do and see, in simple words, so no scenario is missed. Technical detail goes in the impact analysis. Published: https://claude.ai/artifact/KEjo6xvUfxDes7oVUWS5gD

```mermaid
flowchart TD
  S([Someone asks to fix a day]) --> W{Who is asking?}
  W -->|Manager or HR, for an employee| M[No proof needed. Sent for approval]
  W -->|The employee, for their own day| C{Does the company need proof for this kind of fix?}
  C -->|No| O[Proof is optional. Sent for approval]
  C -->|Yes| P{Proof attached?}
  P -->|No| N[Not sent. Message: attach proof, or ask your manager to raise it]
  P -->|Yes| Q[Waiting for approval]
  M --> Q
  O --> Q
  Q --> WHO{Who can approve it?}
  WHO -->|The person who raised it| X[Cannot approve it]
  WHO -->|Normal fix: manager first, HR after 2 working days. Held day: HR only| A{The approver looks at the proof, then...}
  A -->|Rejects| R[Rejected with a reason. Employee can ask again]
  A -->|Does nothing| H[Stays waiting. Held pay stays held, not cut]
  A -->|Approves| G{Proof needed but not attached? Only possible from Desk}
  G -->|Yes| NA[Not approved. Attach proof, or reject]
  G -->|No| OK([Approved: day corrected, held pay released])
  A -->|Marks proof Verified| V[On the Approvals page, ticks the verified ones and presses Approve verified, up to 20]
  V --> CH{Did anything change since it was marked verified?}
  CH -->|Yes| L[Left out, with a note. The rest go ahead]
  CH -->|No| OK
```

**Other cases checked**
- Employee leaves before it is approved: HR can still approve or reject.
- Company switches proof on after a request was sent: that request does not need proof.
- Company switches proof off while a request is waiting: it still needs its proof, or can be rejected.
- Employee has no camera or phone: asks the manager to raise it; no proof needed then.
- Manager fixes many days at once for the team: no proof needed.
- No proof attached (optional case): cannot be marked verified; approved one at a time.
- Proof changed after it was marked verified: "Verified" is cleared; it must be checked again.
- Employee moves to another company while waiting: the first company's rule applies.

## 7 · Privacy: who sees the file, and what the form must say
- **Who sees it today (confirmed):** anyone with read permission on that request: the employee, their manager, HR in scope. Every view by someone else is logged (`log_view`). No one else.
- **081 §3.4 said: making the file mandatory reopens the routing question.** My answer: **no routing, and a different line.** For a held day the proof is a gate slip, a supervisor note or a photo of the register, not medical. For an ordinary fix the natural proof for a sick day is a doctor's note, and the manager will see it.
- **Recommendation for the words** (designer settles the exact text): replace "Attaching one is your choice" with: *"Your company needs proof for this. Attach a photo of a gate slip, register or supervisor's note. Do not attach medical papers here. Your manager and HR will see it."* Put it before the file button (081's rule: position is the requirement).
- **⚠ COMPLIANCE (I am not a lawyer):** a mandatory upload collects more personal data than an optional one, and the six-month clean-up is **off** by default. Counsel (or Surbhi) should say whether switch 2 may be turned on for DTC before the erase pass is switched on. Blocks: switching on at any tenant. Owner: Surbhi, with counsel.

## 8 · Competitive note (labels: read = search summary on 9 Dec 2026, not a trial)
| Product | Proof on regularisation | Label |
|---|---|---|
| Zoho People | Admin option "supporting documents mandatory" under Settings > Attendance > Configuration > Regularization (exact label not confirmed) | read, [Zoho help](https://help.zoho.com/portal/en/kb/people/administrator-guide/attendance-management/settings/articles/attendance-regularization-zp) |
| Keka | Mandatory-attachment setting found for **leave** over X days; **none found** for regularisation (absence not confirmed) | read, [Keka help](https://help.keka.com/admin/knowledge/how-to-make-attachments-mandatory-while-applying-for-leave) |
| greytHR | Admin setting makes a **reason** mandatory; no attachment setting found | read, [greytHR help](https://www.greythr.com/help-admin/attendance-settings/configure-attendance-settings/) |
| Darwinbox | No source found | not checked |
| Frappe HR standard | No proof setting; Attendance Request has no required file | not checked in this pass |

None of these is shown to have "mark verified, then bulk approve". I did not find it; I did not prove no one has it. **What we will deliberately not do:** a per-reason proof matrix and a document-type picker. One HR person who also does the accounts needs one switch, not a rules table.

## 9 · Kano, demand, thriving lens
- **Part A: Performance for HR that opts in; Indifferent for the rest** (proxy). Zoho ships a similar option. Demand: **one request, Surbhi, 9 Dec 2026 (seen)**; no customer quote, no ticket. Evidence required: did DTC say held days are approved on an employee's word?
- **Part B: Attractive (proxy)**, because I found no competitor doing it, with a **Reverse** risk if it turns into rubber-stamping.
- **Engagement:** no effect. **Collaboration:** the approver sees what happened, at the moment of deciding. **Inclusiveness:** risk for a phone-only or no-camera worker; the on-behalf route is the answer. **Transparency:** more visible to managers, bounded by the form line above.

## 10 · Persona scenarios
**Cross-functional**
| Scenario | Effect | Size | In / out |
|---|---|---|---|
| Held-day fix is blocked, pay stays held longer | Pay held for days; payroll cut-off hit | Medium | In: the on-behalf path and a decline are open. Held is not a pay cut |
| Employee transfers company mid-wait | The stamp was set by the old company's switch; the new company may differ | Low | In: the stamp wins, written at raise time |
| Manager changes mid-wait | `decided_as` is derived at decision time | Low | Out, unchanged |
| Employee leaves with a pending request | HR can still decide; file lives until the (off) erase | Low | In |
| 099 Approvals page and bulk approve | Part B touches the page 099 just built; both in flight | Medium | Ask Surbhi |
| Monthly request limit | A declined-then-re-raised fix counts again for ordinary fixes (held days do not count) | Low | Ask |
| Payroll Final slip already made | Releasing a held day after slip is final already warns HR (`slip_final`) | Low | Out |
| Export of requests | Add proof-required and verified columns only if HR asks | Low | Out |

**Usage bias**
| Scenario | Effect | Size | In / out |
|---|---|---|---|
| Frontline worker, cheap phone, 1 MB limit, bad signal | Cannot attach, cannot send, cannot be paid | **High** | In: manager raises it for them; server messages are plain |
| Hindi-first worker | The new hint is English | Medium | Ask: Hindi does nothing today (ALV-462) |
| HR approves 40 at month end | Part A: 40 opens and 40 taps | Medium | Part B is the answer if volume is real |
| A manager who never opens Desk | Cannot see the switch | Low | In: it is HR's |
| Employee photographs anything to get past the form | Proof is a photo of nothing | **High** | Accept. The server cannot judge a picture and must not try (no AI) |

**Psychology**
| Scenario | Effect | Size | In / out |
|---|---|---|---|
| "My word is not enough" | Feels distrusted | Medium | In: wording says "your company needs", not "prove it" |
| Approver ticks Verified without looking | Verified becomes a stamp. The bulk button becomes a rubber stamp | **High** | In: button only after View; who, when, file id stored; Surbhi can ask for a weekly sample |
| Manager sees a doctor's note | Health data shown to a line manager | High | In: line of words; no medical papers |
| Employee asks the manager to raise it to avoid the upload | Quiet loophole | Medium | Accept; count it (section 11) |
| HR blamed for held pay | Held days wait for proof | Medium | In: pay stays held, not cut |

## 11 · Success measures
| Measure | Baseline | Target | How |
|---|---|---|---|
| Approved held-day and fix requests that carry a file, in companies with the switch on | 0 held; ordinary: baseline unknown, measure first | 100% of own-raised, by construction; **also** watch the next row | Count `alvoraa_proof_required = 1` with a File row |
| Share of fixes raised by a manager for someone, before vs after switch-on (the "blocked frontline" signal) | baseline unknown, measure first | Does not jump | Count by raiser |
| Approver time from opening to deciding, held-day requests | baseline unknown, measure first | Not worse; Part B: lower | Existing `creation` and `alvoraa_reviewed_on` |
| Upload failure rate | baseline unknown | Under 5% of tries | The existing "evidence upload" log lines |

Banned: page views of the Approvals page.

## 12 · Risks
- **A server guard so Desk and the API obey:** done by the `before_insert` stamp and `before_submit` refusal on the document, not by the endpoints. A test must fail without it (Desk create by the employee, then approve with no file; `data-doors.md` door 1, 3 and 10).
- **Old requests:** exempt by the stamp. Fails safe: no stamp means no rule.
- **Switch flipped off mid-wait:** a stamped request stays required. HR can still decline.
- **Bulk approve moves pay:** per-row permission, the raiser rule, company scope and `seen` tokens are acceptance criteria, not options. The 20-row cap stays.
- **File deleted by HR after Verified:** stored file id no longer matches, so the row is skipped.
- **Disk growth:** more files. Image cap 1 MB, PDF 3 MB, 60 uploads per user per hour (`expense_evidence.py`). Erase is off. DevOps §1 of `07-devops-inputs.md` must be read before build.
- **10x data:** the Approvals count already loads the whole queue (OPS-3, 099); Part B adds one `has_evidence` query per page (it is one query per page, not per row).
- **Support tickets:** "I cannot send my fix". The refusal sentence must say what to do: ask your manager to raise it.
- **Cheapest way to find out first:** ask HR at DTC how many fixes per month they clear and whether they would use the switch.

## 13 · Regulatory read
1. **Regime:** DPDP (more personal data collected), employment law on pay (held pay). Not CERT-In, not AI regulation.
2. **Whose duty:** the customer's, as employer. We give them a control they may use or not.
3. **New:** a new file collected on held days, new visibility to the manager, and (Part B) bulk approval of pay-moving days.
4. **Honest downside:** on the front page: "company forces a worker to photograph proof of a missed punch or lose a day's pay." We defend it only as a **setting the employer chooses, off by default, with the on-behalf escape and pay held, not cut.**

## Open questions (each with my recommendation)
| # | Question | Owner | Blocks | My recommendation |
|---|---|---|---|---|
| 1 | Does Verified stay on the record for audit (who, when)? | Surbhi | Part B design | **Yes**, three fields: verified by, on, file id. Cheap; it is what makes a bulk approve defensible |
| 2 | May the approver mark Verified on a request that has **no file** because proof was optional? | Surbhi | Part B | **No.** Verified means "I looked at a file". No file, no button; approve those one at a time |
| 3 | One switch or two, per company or per tenant, Desk or portal screen? | Surbhi | Part A | **Two, per company, on the Company form.** A portal toggle only if HR asks |
| 4 | Does "proof required" apply to manager and HR on-behalf requests? | Surbhi | Part A | **No.** Their reason and the employee Confirm stand in; it is also the frontline escape |
| 5 | Who may Verify: manager, HR or both? | Surbhi | Part B | **Whoever may decide it today** (`not_yours_yet`). A manager's mark stays and HR sees "Verified by <name>", but HR still approves under HR's own rules |
| 6 | Proof replaced after Verified: what happens? | Surbhi | Part B | **Verified is void;** the file id is compared at approval. A portal request cannot get a second file today, so this is a Desk case |
| 7 | Can a request with no proof be bulk-approved when proof is optional? | Surbhi | Part B | **No.** Bulk covers Verified rows only, as you asked. Optional-no-proof and pre-switch requests are approved one at a time |
| 8 | Part B now or after A and 099 are live? | Surbhi | Order | **After.** A stands alone; B needs real volume numbers and the Approvals page on main |
| 9 | Turn on `alvoraa_dayfix_erase_enabled` before switching proof on? | Surbhi + counsel | Switch-on | **Yes, decide first.** Otherwise mandatory files pile up without a retention clock |
| 10 | Wording: may the form say "no medical papers"? | Surbhi | Part A | **Yes** (section 7) |
| 11 | Does the Hindi hint ship now? | Surbhi | Part A | Same as today: English only until ALV-462 is decided |

## Assumptions
- `[ASSUMPTION]` The shared checkout's code matches origin/dev closely enough for the paths cited. It is known to be behind (no 099 to 102 folders); line numbers may move.
- `[ASSUMPTION]` Held-day approval is HR-only on origin/dev as in this checkout (`attendance_correction.py:1948`).
- `[ASSUMPTION]` No `before_insert` hook on Attendance Request exists today (I read only the `doc_events` block at `hooks.py:232`).
- `[ASSUMPTION]` DTC, not PPJ, is the first tenant that would turn the switches on.
- Not checked: whether the held-day approval card (punch-fix card) already shows "Evidence attached · View"; the request-row shape does (`has_evidence`, `attendance_correction.py:1128`). Not checked in a browser. Competitor claims are search summaries, not trials.

## Kill criteria
- Stop if, in the first month of a switch being on, the share of fixes raised by managers for staff jumps (a signal that workers are blocked or are dodging the upload).
- Stop Part B if a check shows approvers tick Verified without opening the file (view-log has no matching row).
- Stop Part A if counsel says a mandatory upload on held days cannot be collected without a notice we cannot give.
