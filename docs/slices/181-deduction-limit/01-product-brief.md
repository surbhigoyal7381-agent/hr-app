# 181 Deduction limit: product brief (ALV-704)

**Date:** 16 Dec 2026. **Tier:** 1 (it touches pay). **Mode:** slice.
**What I read:** worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, from `origin/dev` 9df083e16; `01a-ux-opportunities.md`; `07-devops-inputs.md` §1; `payroll_slip.py` (`post_slip_notes`, line 448); the counsel note of 13 Dec.
**What I did not check:** I have no shell here, so I did not run `git rev-list --left-right --count dev...origin/dev`. The worktree was cut from `origin/dev` today, so I treat it as current. **Not checked.** I did not open any live site.
Labels: **proven** (read in code or a document today), **inferred**, **not checked**.

**Recommendation:** build it. It is a warning, not a feature. Rung on the ladder: **configuration plus a few lines in an existing hook** (one Company field, one check in the Salary Slip validate path). A new screen, report or app was rejected: HR already works on the slip and the Payroll Entry.

**Decisions already made by Surbhi on 16 Dec 2026 (not reopened):** a Company setting, 50% by default; base is slip GROSS; only Loan EMI, Advance Recovery and Loss Recovery count; over the limit WARNS HR, never refuses, slip can still be submitted.

## 1. Job to be done
**Persona: HR Manager** (payroll person). In her words, as I read the request: "When I make the month's slips, I want to be told which ones take back more than half of someone's pay, so I do not check every slip by hand and I do not break the 50% rule by mistake."
- Employee: sees nothing new. Their pay is not changed by this slice.
- Line manager: sees nothing. Pay is HR-only.
- CXO: nothing new in this slice.

## 2. Current pain
No number to quote. The story, from the request: payroll checks this by hand each month (playbook gap G12). **Proven:** nothing in the code adds Loan EMI, Advance Recovery and Loss Recovery together against pay. The only limit today, `alvoraa_adv_cap_pct` ("Advance limit (% of monthly pay)"), caps one advance request, not the total off a slip (`01a` §2, `07` §1).
**Honest limit:** this helps only where payroll runs in Alvora. Grace does. DTC runs none yet (memory note, 11 Dec), so for DTC it does nothing today.

## 3. Competitors (whole products; sources and dates are in `01a` §3)
| Capability | What others do | Label | What we do |
|---|---|---|---|
| Cap on loan size | Keka caps the loan amount as a % of annual salary | read, 16 Dec 2026 (help.keka.com) | We already have this (`alvoraa_adv_cap_pct`) |
| Total monthly deduction check | Zoho Payroll: none seen. Keka: none seen. greytHR, Darwinbox, SuccessFactors | read for Zoho and Keka, absence not proven; others **not checked** | Warn HR on the slip |
| US wage garnishment caps | Dayforce, Microsoft cap and warn | read; **not comparable**, these are court orders | Not copied |

**Headline:** I did not find a total-deduction warning in the products I could read. That is "I did not find one", not "none has one". Our reason to build is counsel's advice, not a competitor.
**What we will NOT copy:** a block or auto-cut (their garnishment tools stop deductions; we warn, by decision), an employee-facing banner, a dashboard, per-person overrides, a sign-off flow.

## 3a. Three ways, and could we skip it
- **Conventional:** a new report of deductions against pay, plus a block on submit. Rejected: refusing is out by decision.
- **Better (proposed):** one setting, a note on the slip, one count on the Payroll Entry.
- **Reimagined:** auto-lower the EMI and carry the excess forward, as counsel described. Out of scope by decision.
- **Not building at all?** HR keeps checking by hand. That is the cost today, and a hand check at hundreds of slips is the thing that gets skipped. Build.

## 4. Kano class and demand
- **Must-be, proxy.** Reason: it is a legal duty on the employer (counsel, 13 Dec: s.18(3) of the Code on Wages), and a payroll that ignores it is a fault, not a gap. Nobody gets delighted by it.
- **Demand evidence, seen:** counsel advice 13 Dec 2026 and Surbhi's request of 16 Dec. **No customer or demo request seen.** Competitors: not found (above).
- **What would change the class:** a customer who says they never run these deductions near half of pay would make it Indifferent for them.

## 5. Persona enhancements
| Persona | Idea (from `01a`) | In this slice? | Why |
|---|---|---|---|
| HR Manager | Warning on the slip (note, plus the line when HR opens it) | **Yes** | The core job |
| HR Manager | One line on the Payroll Entry: how many slips are over | **Yes** | Hundreds of slips; act on the exceptions |
| HR Manager | Setting next to "Advance limit", help text saying how the two differ | **Yes** | Two limits will be confused |
| CXO | A count of over-limit slips | Later | One trusted number, but a tile is not needed to pass the job |
| Employee | Anything on My Finances | **No** | A warning to HR could read as an accusation; nothing HR gains may cost the employee |
| Employee | One sentence when HR lowers a monthly amount | Later (wording only) | Already told by "Change monthly amount" |
| Line manager | Anything | **No** | Pay is HR-only |
| Frontline, phone-only employee | Anything | **No** | No employee screen in this slice |

## 6. The WOW
HR opens a slip for Meera Nair and sees, under the title, in amber: **"Over limit: Loan and advance recovery is ₹22,000, which is 55% of gross pay ₹40,000. Your company limit is 50%. Loan EMI ₹12,000 · Advance Recovery ₹6,000 · Loss Recovery ₹4,000. You can still submit this slip."**
On the Payroll Entry, one line: **"3 of 40 slips are over the recovery limit."**
The moment: the problem finds HR, and HR never opens a slip they did not need to.
Words rule: never "blocked", "refused" or "violation". Amber with "Over limit", not red alone (`01a` §5).
*How the banner is drawn (a form banner needs a small Salary Slip screen script, which does not exist today; a note alone does not) is for the design step. Cheaper rung to try first: the note alone, since it already exists for HR.* [inferred]

## 7. Thin slice
| Pile | Item |
|---|---|
| **Needed to validate and to ship** | Company setting "Recovery limit (% of gross pay)", empty means 50. Check on the slip: sum of the three components over gross, from the slip's own figures each time (not stored). Warning on the slip. One count on the Payroll Entry. Never raises; skips a slip whose gross is 0 or less. Counts **Loss Recovery** explicitly: the existing `COMPONENTS` list has no entry for it (`07` §1, proven there). |
| **Worth doing later** | CXO count. Employee wording. Hindi text (not drafted). |
| **Not doing** | Refusing slips. Lowering the EMI automatically. Carrying the excess to next month. Other deduction components. A net-pay base. A new report or dashboard. An HR acknowledgement step. Per-person overrides. A data patch for existing companies. |

Out of scope, said once: the four "Not doing" items on refusing, lowering, other components and net base are Surbhi's decisions of 16 Dec.

## 8. Run-side reality (from `07` §1)
No new container, worker, job or package. About 0 extra queries per slip if the company value is read through the cached getter (estimate, not measured). Do not put the field in `POLICY_FIELDS` (it would switch the loan policy on for every company) and do not reuse `alvoraa_adv_cap_pct`. It does not change the size of the slice. One Float column on Company; low migrate risk (inferred).

## 9. Success measures
| Measure | Baseline | Target | How |
|---|---|---|---|
| **Quality:** over-limit slips HR learns about before submit, as a share of those found at month end | baseline unknown, measure first | all of them (the check is deterministic, so under-count would be a bug, not a trend) | Test with known slips, then count of notes after the first real Grace run |
| **Efficiency:** time payroll spends checking this by hand each month | baseline unknown, ask Grace payroll | none needed | One question to payroll after the first month |
| **Safety:** slips that failed to save because of the check | 0 | 0 | Error log on the first real run |
| **Leading, adoption:** setting reviewed by HR in Grace | not set | HR has seen it once | Ask; the 50% default is fine if they leave it |
Warnings acknowledged by HR are not a measure: we are not building an acknowledgement.

## 10. Thriving-workplace check
- **Engagement:** no effect.
- **Collaboration:** no effect.
- **Inclusiveness:** no one is excluded; nothing is shown to employees. Hindi text is not drafted: not a gap for an HR-only warning.
- **Transparency:** makes a pay-protection rule visible to HR only. Safe for the least powerful person: it only protects pay and shows no one's pay to a new reader.

## 11. Regulatory read (I am not a lawyer)
1. **Regime:** employment law, the Code on Wages s.18(3) (50% cap), as advised by counsel 13 Dec. Pay data is personal data (DPDP), but no new data is collected.
2. **Whose duty:** the employer's. We help our customer discharge it. We do not discharge it for them.
3. **New:** a computed warning on slips, visible to those who already see slips. No new data collected, no automated decision.
4. **Honest downside:** counsel advised **enforcing** the cap and carrying the excess forward. We warn only, by decision. If HR ignores a warning, the employer is still over the cap and the product had told them. We would defend that, but the front-page line is "the software knew and let it through". ⚠ COMPLIANCE: Surbhi to confirm with counsel that warn-only is acceptable, and which "wages" the 50% is measured on. Counsel said "Code-defined wages"; the decision is slip gross. They may differ. This blocks the claim "we help you meet s.18(3)", not the build.

## 12. Persona scenarios
**Cross-functional impact**
| Scenario | Persona | Effect, size | In / out / ask |
|---|---|---|---|
| Loss Recovery is a recurring Additional Salary and is missed by the existing sum | HR | Under-count, so a real over-limit slip is missed. Medium | **In** (explicit in the thin slice) |
| Slip is rebuilt on every save | HR | A stored flag would go stale | **In**: worked out each time from the slip's own figures |
| Slip with held days or part-period pay: gross is lower, so the percentage looks high | HR | False alarm, small to medium | **Ask** (Q1) |
| Leaver's final slip: gross is small, recovery of the whole balance looks huge | HR | Warns, correctly, and HR may still lawfully act. Small | **In**: warn only; no special rule |
| Loan slices 174 to 176: the EMI changes through "Change monthly amount" | HR | Next slip is rechecked, nothing to do | **In** (nothing to build) |
| Payroll Entry makes slips in the background | HR | No pop-up per slip; one count at the end | **In** |
| Reports and exports of slips, or the employee's own payslip print | HR, Employee | The note must not print on the payslip or show in employee payslip views | **Ask** (Q3): who can read a slip Comment? Not checked |
| Company has no loan policy (DTC) | HR | Check runs but finds nothing; harmless | **In** |
| Manager change or transfer mid-flow | HR | None; the check reads only the slip | **In** |

**Persona usage bias**
| Scenario | Persona | Effect, size | In / out / ask |
|---|---|---|---|
| HR works in bulk and will not open 40 slips | HR | Needs the Payroll Entry count, or the warning is never seen | **In**; **Ask** whether the count should list names (Q2) |
| HR opens a slip, saves, opens again | HR | A note written every save would repeat | **In**: write the note only when the over/under state changes |
| HR fixes it by lowering the EMI, then wonders if it is clear | HR | Needs a note "now within limit" | **In** (same state-change note) |
| Never opens Desk: employee, manager, CXO | Others | They see nothing, by design | **In** |
| Hindi-first HR user | HR | English only | **Out**, later |
| Setting left empty on existing companies | HR | Reads as 50 (no data patch) | **In** |

**Persona psychology**
| Scenario | Persona | Effect, size | In / out / ask |
|---|---|---|---|
| Employee sees "over limit" beside their own name | Employee | Feels accused of owing too much | **In**: employee never sees it |
| Warning read as an order | HR | HR feels blamed, or ignores it because it never blocks | **In**: wording says "You can still submit"; honest about being a warning |
| Line manager learns who is heavily in debt | Manager | Privacy harm | **In**: HR-only |
| HR sets the limit to 100 to silence it | HR | The guardrail is turned off | **Ask** (Q4): should 0 or a very high number show a note "limit switched off"? Recommend no, log the setting change in Version history |
| Warning shows where it can leak: slip note on a shared screen | HR | Small | **Out** |

## 13. Flowchart (plain words, functional only)

**Worked example.** Meera Nair's gross pay this month is ₹40,000. Three things come off for loans and advances: Loan EMI ₹12,000, Advance Recovery ₹6,000, Loss Recovery ₹4,000. Total ₹22,000, which is 55% of ₹40,000. The company limit is 50%, so ₹20,000. She is ₹2,000 over.
1. Payroll makes Meera's slip.
2. Alvora adds the three recoveries: ₹22,000.
3. It compares with 50% of gross: ₹20,000.
4. She is over. HR sees an amber "Over limit" with the three amounts.
5. HR may lower her monthly amount, or submit as it is. Either is allowed.
6. If HR lowers it and saves, the warning goes and a note says "within the limit now".

```mermaid
flowchart TD
    A[HR makes the month's slips] --> B{Is the slip's gross pay above zero?}
    B -- No --> Z[No warning. The slip goes on as normal]
    B -- Yes --> C[Add Loan EMI, Advance Recovery and Loss Recovery]
    C --> D{Is the total more than the company limit of gross pay? Empty setting means 50%}
    D -- No --> E[Nothing shown. If it was over before, a note says it is within the limit now]
    D -- Yes --> F[HR sees Over limit with the three amounts and the percentage]
    F --> G[A note is kept on the slip once, not on every save]
    F --> H[The Payroll Entry shows: N slips are over the limit]
    H --> I{What does HR do?}
    G --> I
    I -- Submits the slip as it is --> J[Slip is submitted. Nothing is refused]
    I -- Lowers the monthly amount --> K[The slip is checked again and may now be within the limit]
    I -- Does nothing --> L[Slip stays draft. Nothing changes and nobody is blamed by the screen]
    K --> D
    M[Employee, line manager, CXO] --> N[See nothing new]
```

**Other cases, as a list:**
- HR changes the company limit: the next time a slip is saved, it is checked against the new limit. Slips already saved are not re-checked until saved again.
- A slip with held days or part-period pay: uses the slip's own gross, so the percentage can look high (Q1).
- A leaver's final slip: same rule, warning only.
- Gross is zero or negative: no warning, no error.
- The check cannot work out the figure for any reason: the slip still saves; HR gets no warning. (Risk: a silent miss.)
- A company that has no loans: nothing to add up, nothing shown.

## 14. Risks and the honest downside
- **Silent miss (inferred):** the check never raises, so a failure in it looks like "no warning". That is the right trade (a slip that cannot be saved is a person who cannot be paid), but the build should log the slip name when it fails, never amounts.
- **Two limits confused** (advance size vs total). Mitigated by the label and help text.
- **False comfort:** HR thinks "no warning" means "lawful". It means only that three components are within a % of gross. The label must not say "compliant".
- **10x data:** one cached read per slip; fine (estimate, not measured).
- **Cheapest way to find out first:** run it on the local bench with Grace-like figures for 300 slips (DevOps OPS-6).

## 15. Kill criteria
Stop and rethink if: (a) Grace payroll says they do not run payroll in Alvora or do not use these three components, so there is nothing to warn about; (b) counsel says warn-only is not acceptable; (c) the first real run shows a slip that failed to save because of the check; (d) HR sets the limit off in the first month, which says the warning is noise.

## Open questions
| # | Question | Owner | Blocks | My recommendation |
|---|---|---|---|---|
| Q1 | For a slip with held days or part-period pay, which gross counts? | Surbhi | Spec | Use the gross shown on that slip, and say so in the warning text ("gross pay ₹X on this slip") |
| Q2 | On the Payroll Entry, a count only, or the count with up to ten names? | Surbhi | Design | Count with names (HR-only screen; cuts hunting through slips). DevOps default is count only |
| Q3 | Can an employee, or the payslip print, show a slip Comment? | Engineer, at impact analysis | Whether the note is safe to write | Check before building; if yes, drop the note and show the warning from the computed figure only |
| Q4 | What do 0 and empty mean? | Surbhi | Spec | Empty = 50 (no patch). 0 = warning off, said in the field's help text |
| Q5 | ⚠ COMPLIANCE: counsel to confirm warn-only is acceptable, and whether "wages" in s.18(3) equals slip gross | Surbhi to counsel | The claim of compliance, not the build | Raise at the next counsel batch |
| Q6 | Which Grace slips are in scope for the first run and who from Grace reviews the count? | Surbhi | Success measures | Ask Grace payroll |

## Assumptions
- [ASSUMPTION] Grace is the only tenant that runs payroll in Alvora today (from the request; I did not check).
- [ASSUMPTION] A note on a slip is not visible to the employee (see Q3).
- [ASSUMPTION] The existing `post_slip_notes` route can carry the note; I read it, but I did not test it with a state-change rule.
- [ASSUMPTION] Gross on the slip is the right base for held and part-period slips (Q1).
- [ASSUMPTION] The Kano class is a proxy; no survey was run.

## Subtract pass
Removed from my own draft: a CXO tile, an employee line, an acknowledgement step, a Payroll Entry report page, and a setting-change alert for a switched-off limit. Kept: setting, slip warning, state-change note, one Payroll Entry line.

## Decisions at the brief gate (16 Dec 2026)
Surbhi: "build it with your recommendations". Recorded as:
- Q1: the limit uses the slip's own gross pay, and the warning names that gross.
- Q2: the Payroll Entry line shows the count plus up to 10 names (HR only); "and N more" past 10.
- Q4: empty setting = 50%; 0 = off.
- Q5: ask counsel whether warn-only is acceptable and whether "wages" means slip gross. Asked in parallel; it does not block the build.
- Q6: Grace's first run and its reviewer stay open; they are needed before switch-on, not before the build.
- Q3: the engineer checks at impact analysis whether an employee or the payslip print can see a slip Comment.
