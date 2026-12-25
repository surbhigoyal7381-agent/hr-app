# ALV-815 — security and privacy review

25 Dec 2026. Risk tier 1 (changes pay). Reviewed: worktree
`/Users/mac/hr-app/.claude/worktrees/alv-815-slab-red-survives-late-quarter`, branch
`slice/alv-815-slab-red-survives`, local commit `6dd09ea3`, base `origin/dev` `f8ad2925`.
Not pushed. Nothing was written to dev or production, and production was not probed.

Labels on every claim: **proven in code** (I read the file and the line) · **proven by running it**
(I ran it and read the output) · **inferred** · **not checked** · **obligation** (law, with the
source and the date I checked).

---

## P0 — report this first, and it is not this slice

**Seven real DTC employees' names, employee IDs, dates and punch times are sitting in the public
GitHub repository right now.**

**Proven by running it.** The repository `surbhigoyal7381-agent/hr-app` is **PUBLIC**
(`gh repo view --json visibility` → `"visibility":"PUBLIC"`, run 25 Dec 2026). The file
`docs/slices/alv-648-held-day-dead-end/00-impact-analysis.md`, lines 238-247, holds a table of
8 rows: employee ID, full name, the date, both punch times and the hours, taken from
`dtc.alvoraa.co` on 11 Dec 2026. The file is present on **both** `origin/dev` and `origin/main`
(`git cat-file -e` on each, proven).

Wider count, tracked tree at `6dd09ea3`: **65 doc files** contain at least one `HR-EMP-#####`
identifier and **59 distinct identifiers** appear. Only that one file pairs an identifier with a
name (8 rows). An identifier on its own, next to attendance and punch data, is still personal data
about an identifiable person once DTC's own system is the key.

This is not introduced by ALV-815. It must not wait for ALV-815.

- **Who is hurt:** 7 named people, plus up to 59 identified by ID, all of them DTC's staff, not ours.
- **Obligation.** DPDP Act 2023: DTC is the Data Fiduciary, we are the Data Processor. Publishing
  their employees' attendance records to the world is a processing we were never instructed to do,
  and it is a personal data breach that DTC would have to notify. (Baseline §2, last verified
  23 Nov 2026 — within 90 days.)
- **What to do:** treat it as an incident today. Remove the name column and the IDs from that file,
  push the fix, and then accept that **history is burned**: `main` and `dev` carry it, anyone may
  have cloned it, and GitHub keeps unreachable objects reachable by SHA. Going private does not
  retrieve what is out. Tell DTC.
- **Why our guards did not catch it:** there is **no personal-data scanner in this repository**
  (proven: `ls scripts/ | grep -iE "pii|person|redact|privacy"` returns nothing; `.gitleaks.toml`
  does not exist, so gitleaks runs stock rules for secrets only). I own that gate and it does not
  exist. The cheapest version is a text check that refuses `HR-EMP-[0-9]{5}` and a short name list
  anywhere outside `demo/`.

**Correction to what I was told.** The brief says a `git grep` for the name and the employee ID
"returns nothing" in the tracked tree. That is wrong. A case-insensitive `git grep` for that first
name against `6dd09ea3` returns three lines, all in the ALV-648 document. The ALV-815 search was
right; the search was scoped to this slice, not the repository. (I am not repeating the name here,
for the same reason.)

---

## Read this first — the change, through one person

**The example.** Shift 10:30 to 20:30. Grace ends 10:36. Past 11:00 the arrival costs a quarter
of a day instead of a red.

**Meena** (made up) scans in at 13:55 and leaves at 22:10.

1. She is 205 minutes late. The arrival costs a quarter of a day.
2. Counting only shift time, she worked 395 of 600 minutes: 65.8%.
3. That lands in the 65-68% band. **That band takes a quarter of its own, and carries a red.**
4. Quarters: the bigger of 1 and 1 is 1. They are never added.
5. **Today she is charged 1 quarter and no red. After this change: 1 quarter and 1 red.**

**Ravi** (made up) scans in at 11:01 and stays to 20:30: 94.8%, the 90-98.9% band. That band takes
no quarter. He is charged 1 quarter and no red — **before and after, nothing changes for him.**

| Who | Today | After |
|---|---|---|
| Over 30 min late, band takes no quarter (Ravi) | quarter, no red | same |
| Over 30 min late, band takes quarters and has a red (Meena) | quarter, no red | quarter + **1 red** |
| 7 to 30 minutes late | 1 red | same |
| On time | the band decides | same |
| Late in and early out (the two-red rule) | as now | same, untouched |
| Contract and other no-marks staff | 0 reds | same |
| Any tenant with no pay rule set | nothing | same |

**The part that worries me is not the rule. It is the date.** There is no effective-date field, so
the salary report re-judges days already lived: **18 days across 15 people on DTC in November and
December**. And **13 of those 18 days can no longer be contested in the product**, because the
10-day waive-off window has closed on them.

---

## Verdict

**Ship with fixes for the code. Block the retroactive part.**

In one sentence: the rule is correctly built and genuinely provable, but applying it to days
already lived takes money for an act the person was told cost nothing, and for 13 of the 18 days
the product refuses them the only appeal it has.

Split precisely, so nobody has to guess:

| What | Verdict | Why |
|---|---|---|
| The code, onto `dev` | **Ship with fixes** (F1, F2 below) | Correct, no new bypass, no new data, no new surface |
| Re-working the 18 past days (the reprocess) | **Block (P1)** | No appeal route for 13 of them. Needs F3. |
| Turning this into money on DTC | **Block (P1)** | The deduction questions C1/C2 with counsel are still open, and C1 is exactly about fines |

Nothing in this diff takes money by itself. **DTC has never produced a salary slip from Alvora**
(0 rows in `tabSalary Slip` — the coordinator's count, **not checked by me**, consistent with the
team's standing note that DTC runs no payroll from the product). So no bank transfer is reversed.
What changes today is a **report HR reads**, which is why this is a block on an operation, not on a
commit.

---

## 1 · Is this a fair thing to do to a person — and does it need counsel?

**Yes, it needs counsel, and the question is already half-asked.**

**Obligation, checked 25 Dec 2026.** A red mark is a flat money charge (Rs 100 or Rs 200 on DTC's
grades) for an act — being late, leaving early — not a pro-rata cut for time not worked. That makes
it a **fine**, not an absence deduction. The governing statute is the **Code on Wages, 2019**, which
the Ministry of Labour brought into force on **21 November 2025**, repealing the Payment of Wages
Act 1936 ([DLA Piper](https://knowledge.dlapiper.com/dlapiperknowledge/globalemploymentlatestdevelopments/2025/government-of-india-notifies-the-labour-codes-ushers-a-new-era-of-compliances),
[KPMG India](https://kpmg.com/in/en/blogs/2025/12/implementation-of-labour-codes-what-changes-and-road-ahead.html);
state rules are still uneven, so which rules apply to DTC's states is **not checked**).

**Code on Wages s.19 (Fines)** carries the same eight subsections as the old Payment of Wages Act
s.8. I read **s.8 verbatim** from a government-hosted copy of the 1936 Act
([High Court, thc.nic.in](https://www.thc.nic.in/Central%20Governmental%20Acts/Payment%20of%20Wages%20Act,%201936..pdf),
text extracted 25 Dec 2026) and matched it against s.19 of the Code from a bare-act site
([advocatekhoj](https://www.advocatekhoj.com/library/bareacts/codeonwages/19.php),
[aaptaxlaw](https://aaptaxlaw.com/code-on-wages-2019/section-19-fines-code-on-wages-2019.html)).
**I could not retrieve an official gazette copy of s.19 itself** — indiacode.nic.in now redirects to
a landing page and its PDF link returns HTML. So the subsection numbers are from a secondary source
and the wording below is the 1936 Act's, which the secondary sources say s.19 reproduces. Counsel
must confirm the wording before anyone relies on it.

The words that decide this, quoted from the 1936 Act s.8:

> **(3)** No fine shall be imposed on any employed person until he has been given an opportunity of
> showing cause against the fine, or otherwise than in accordance with such procedure as may be
> prescribed for the imposition of fines.

> **(4)** The total amount of fine which may be imposed in any one wage-period on any employed
> person shall not exceed an amount equal to three per cent. of the wages payable to him in respect
> of that wage-period.

> **(6)** No fine imposed on any employed person shall be recovered from him by instalments or
> after the expiry of ninety days from the day on which it was imposed.

> **(7)** Every fine shall be deemed to have been imposed on the day of the act or omission in
> respect of which it was imposed.

> **(1)/(2)** A fine may only be for acts specified in a notice approved by the appropriate
> Government or the prescribed authority, and that notice must be exhibited on the premises.

> **(8)** All fines and all realisations thereof shall be recorded in a register … and applied only
> to such purposes beneficial to the persons employed as are approved by the prescribed authority.

**I am not a lawyer.** Reading those words against what this change does, five things line up badly,
and one lines up fine:

1. **Show cause (s.19(3)) — the real problem.** The product's only show-cause route is the waive-off
   request. **Proven in code:** `alvoraa_portal/alvoraa_portal/doctype/alvoraa_attendance_waiver/alvoraa_attendance_waiver.py:114-116`
   sets `cutoff_date = attendance_date + waive_days(company)` and then
   `frappe.throw("The last day to ask for this day was {0}. Ask HR.")`. `waive_days` returns **10**
   when the company setting is empty or 0 (`attendance_waiver.py:249-262`, `DEFAULT_DAYS = 10` at
   `:27`); DTC's setting is 0, so DTC is on 10 (from the impact analysis, **not re-checked by me**).
   I read the whole `validate` from `:80` to `:126`: **there is no HR bypass of that cutoff.** The
   employee, their manager and HR all hit the same `throw`. So for the 13 days dated before 15 Dec,
   the product tells the person a red is now charged and refuses to accept their objection. The
   message says "Ask HR", and HR's only route is the same refused form or a direct data edit.
2. **Deemed imposed on the day of the act (s.19(7)).** The fine for a 1 November day counts as
   imposed on 1 November, not on the day we change the rule.
3. **Ninety days (s.19(6)).** Running from (2): the 1 November days fall out of reach around
   **30 January 2027**; the mid-December days around mid-March. **The window is open now and closes
   soon.** If DTC's first-ever Alvora payroll run is after those dates, the earliest days cannot
   lawfully be recovered at all. Nobody has written that date down anywhere.
4. **Three per cent of the wage period (s.19(4)).** Already open as counsel question **C1** in
   `docs/slices/alv-752-slip-deduction-lines/06-security-review.md`. Unmet. This change makes 16
   more charged reds, so it pushes toward the cap rather than away from it.
5. **Approved and exhibited notice of fineable acts (s.19(1)/(2))** and **the register of fines
   (s.19(8))**: **not checked** for DTC. We hold neither in the product.
6. **What lines up fine:** this is not a new purpose, a new recipient or a new outbound flow. The
   data was already processed for pay. DPDP purpose limitation is unaffected (inference, consistent
   with the ALV-752 review's reading of s.7(i), baseline §2 checked 23 Nov 2026).

There is also a DPDP angle separate from wages. **DPDP s.8(3)** obliges a Data Fiduciary to keep
personal data accurate and complete where it is used to make a decision about the person. A red
count that says 0 on the person's phone and 1 in HR's report fails that on its face. See finding
B2. (Baseline §2, checked 23 Nov 2026 — within 90 days.)

### What I would recommend DTC do

Smallest thing that fixes the fairness problem, in order:

1. **Do not reprocess the 18 days until the people can object.** Reopen the window for exactly those
   days. The cheapest way is already in the product: set **Waive-off Days To Ask** on the DTC Company
   record to a number that covers 1 November — about 60 — for a stated period, then put it back to
   blank. Configuration, not code: `held_day.py:38` (`alvoraa_waiver_days`), validated to 1-31 at
   `held_day.py:263-265`. **Caution: the ceiling is 31**, so 60 is refused. That means
   configuration alone cannot reach 1 November, and either the ceiling is raised or HR contacts the
   15 people directly. Either is a decision, not a build.
2. **Tell the 15 people before the number changes**, in plain words: what changed, which days,
   how much, and how to object. One message, HR's words, not ours.
3. **Ask counsel the three questions in §7 before any money moves.** They are narrow and they gate a
   production write, not the build.
4. **Write the 90-day date on the ticket.** Around 30 January 2027 for the November days.

If Surbhi decides the fairness cost is not worth Rs 2,300, the clean answer is the one the impact
analysis originally recommended: apply the new rule from the release day forward. That needs one
date field and a migrate, and it removes findings B1, B2 and B3 entirely.

---

## 2 · Honest words — does the product ever show a red it did not charge, or hide one it did?

This was the standing rule from an earlier review, and the code still carries its marker:
`payroll_rules.py:1026` — `# Security review M2: the words must never show a red that was not charged.`

I traced every branch. **Verified in code**, file and line, for each.

| Case | Reds actually charged | What the person is told | Honest? |
|---|---|---|---|
| Over 30 late, band takes no quarter, band has a red (Ravi) | **0** (`charge_for`, `payroll_rules.py:310-311`) | "…at least a quarter of a day. Being late adds no red of its own." (`:956-959`) + "Slab 90-98.9%: 0 quarter(s) off, 1 red." (`:996-999`) + "More than 30 minutes late: 1 quarter, as the band charged less." (`:1022-1024`) + **"No red: the late quarter replaces the band's red."** (`:1027-1028`) | **Yes.** The slab line names a red the band has; the next line says plainly it was dropped. |
| Over 30 late, band takes quarters, band has a red (Meena) | **1** | "…Being late adds no red of its own." + "Slab 65-68%: 1 quarter(s) off, **1 red**." No "No red" line — the new `and not int(row.quarters_off or 0)` at `:1027` suppresses it. | **Yes, but thin.** See m1. |
| Over 30 late, band takes quarters, band has no red | **0** | "…no red of its own." + "Slab …: 2 quarter(s) off, no red." | Yes |
| 7-30 minutes late | 1 | `:951-954` and `:1029-1032`, both unchanged | Yes |
| Late in **and** early out, no-quarter red band, arrival red | 2 | "Two reds: late in and early out…" (`:1043-1048`) | Yes — `late != "quarter"` kept at `:1043`, untouched |
| Contract / no-marks | 0 | reds zeroed after this block (`:1064` onward) | Yes |
| Half-day leave | unchanged | `_judge_other_half` reads `v.reds` directly at `:747` and never calls `charge_for` | Yes, unaffected |

**`charge_for` itself: verified by running it.** I copied the three lines verbatim out of the diff
and ran all ten input shapes (`/tmp/claude-501/s/666196354205/scratchpad/cf_check.py`). Every one
matched the intended answer: quarters are never added (the larger wins), reds never reach 2, the
arrival red is untouched, and the new red appears only when the band charged quarters **and** the
band carries a red. 0 failures.

**One arithmetic trap I checked and it is clean.** `charge_for` is called at `:1016` with
`slab_quarters` — the quarters **after** weekend doubling — but the "No red" sentence at `:1027`
tests `row.quarters_off`, the quarters **before** doubling. Those two could disagree. They cannot:
doubling only runs when `special_day_multiplier > 1` (`:1005`), so 0 doubled is still 0 and a
positive number stays positive. `slab_quarters > 0` and `row.quarters_off > 0` are the same test.
**Verified in code**, `:1004-1016`.

**The sentence on the phone.** `public/js/ess/portal.js:13967-13970` changes
"costs a quarter of a day and no red" to "costs a quarter of a day, with no red mark for being
late". Accurate — the quarter is for the lateness and carries no red of its own; the band's red is
a different charge. **Verified in code.** The JS only draws what the server computed
(`red_from`/`red_to` from `_ladder`); it does not re-derive the rule anywhere
(`grep -nE "late_charge|red_from|raises_red|quarters_off" portal.js` → 6 hits, all rendering).
`node scripts/check_undefined_js.js` passes (**proven by running it**, "undefined identifiers: none").

### F1 — fix before release (P2): one HR-facing sentence is now false

**Finding.** `alvoraa_portal/alvoraa_portal/alvoraa_portal/doctype/alvoraa_payroll_rule_set/alvoraa_payroll_rule_set.json:128`,
the help text under **Late Quarter After Minutes**, still reads: "Later: at least a quarter of a day
**and no red**." After this change that is wrong whenever the band takes quarters.

**Who sees it, concretely.** An HR Manager or System Manager on `dtc.alvoraa.co`, opening the
Alvoraa Payroll Rule Set form in Desk, reads a rule that the engine no longer follows. They set the
number that decides the charge from that sentence.

**Why it is not a Blocker.** No employee sees it, and the engine is right. But this is the field
that configures a fine, and the person configuring it is reading a false description. The engineer
already spotted it and left it because a field description needs a migrate — which is true, and the
next migrate runs on every deploy anyway (`deploy.yml` runs `bench --site all migrate` on every
automatic deploy, per the DevOps note in this slice folder). So the cost is one line, not a migrate
of its own.

Suggested text, matching the module docstring at `payroll_rules.py:88-93`: "Later: at least a
quarter of a day. Being late adds no red of its own; the band's own red stands only where the band
itself took quarters."

### m1 — Minor (P2): the one sentence that explains the charge is missing

**Finding.** For Meena the stored reasons say "Being late adds no red of its own" and then
"Slab 65-68%: 1 quarter(s) off, 1 red". Nowhere do the words say **why** that red stands when
Ravi's does not. The explaining branch exists for every other shape: there is a "No red: …" line
(`:1027`), a "The band's red and the late red are the same red" line (`:1029-1032`), a "Two reds: …"
line and a "One red, not two: …" line (`:1043-1056`). The new case is the only one with no sentence
of its own, because the two-red block at `:1043` is skipped when `late == "quarter"`.

**Why it matters more than wording.** These reasons are what a grievance reads, and they are frozen
onto the waive-off request at raise time (`alvoraa_attendance_waiver.py:126`,
`doc.charged_why = " ".join(verdict.reasons)`). Under s.19(3) the person has to be able to
understand the charge in order to show cause against it.

**Fix:** one `v.reasons.append` in the `late == "quarter" and slab_red and row.quarters_off` case,
saying in plain words that the band's own red stands because the band deducted quarters of its own.
Not a Blocker: the red itself is shown, so the M2 rule is still met.

### m2 — Minor (P4): a docstring now overstates what it covers

`day_marks.py:252-257` says "Each band's cost goes through the engine's own `charge_for`". After
this change that is true of the quarters and of the late-quarter red, but the **late-red** case is
still worked out locally at `:267` (`bool(r.raises_red) and not int(r.quarters_off or 0)`), because
`charge_for` cannot see the early departure. Correct code, slightly wrong sentence above it. The
same edit left line 256 running far past the file's wrap. Cosmetic.

---

## 3 · The number on her phone and the number in HR's report will disagree

### B2 — Blocker (P1): two different red counts for the same day, both live

**The scenario, named.** Meena, on `dtc.alvoraa.co`, with the Employee role and her own login, opens
her attendance month on her phone on 26 December. Her 19 December day shows **0 reds**. The same
afternoon the HR Manager opens the salary components and workings report for December. Meena's
19 December shows **1 red**, and the month total is Rs 100 or Rs 200 higher. Neither screen is
broken. They read different things.

**Proven in code, both sides:**

- The employee's month reads **stored** fields:
  `attendance_waiver.py:411-413` selects `alvoraa_reds` off Attendance, and `:435` builds the day as
  `{"reds": int(r.alvoraa_reds or 0), …}`.
- The slip and the report **re-judge live**: `payroll_slip.py:135` `month_summary`, and `:157`
  `verdicts = [judge(r, ctx) for r in rows]`. `judge` reaches `evaluate_day`, which reaches the
  changed `charge_for`. Called again from `:616`, `:697` and `:845`.
- Only three places outside tests read the stored count
  (`git grep alvoraa_reds` → `payroll_rules_apply.py:58/1011` write it, `attendance_waiver.py:412/435`
  read it, `payroll_reprocess.py:142` compares it). I checked for unscoped siblings and found none:
  no report, no JS and no other API re-derives the red itself.

**Why P1, not P2.** The number that moves money is the live one. The number the person can see, and
therefore the only one they could object to, is the stored one. A charge a person cannot see is a
charge they cannot contest, and that is the same s.19(3) problem again, arriving through a
different door. It also fails DPDP s.8(3) accuracy on its face.

**Fix.** Either (a) reprocess the affected days so the two agree — but **only after** the appeal
window is dealt with (B1), because reprocessing first is exactly the order that charges people
before they can object; or (b) drop the retroactive part and apply from the release day, after
which the stored and live numbers agree for every future day and no reprocess is needed.

**A trap in the reprocess, worth knowing before it is run.** `payroll_reprocess.apply` rewrites
**every** verdict field on those days, so any other drift on those days lands at the same time
(**not checked** — nobody has looked at what else would move). And its money preview shows **Rs 0**
for this change because the preview counts quarters only: read the red columns, not the total.
Both of these are the engineer's own notes and I confirmed the first by reading
`payroll_reprocess.py:142` reads and writes `alvoraa_reds`.

### m3 — Minor (P3): an already-approved waive-off would not cover the new red

**Proven in code.** `payroll_rules_apply.py:977` caps the removal at the reds recorded when the
request was raised: `reds = min(v.reds, int(w.charged_reds or 0))`. A waive-off approved before this
change carries `charged_reds = 0` for a day that now scores 1, so the new red survives the waiver
and the person is charged despite having won their appeal.

**Why only P3 today:** DTC has **0** waive-off records (impact analysis, **not re-checked by me** —
it needs a production read I will not do). So there is no live case. **Re-check the count
immediately before release**: if even one approved waiver now exists on an affected day, this
becomes a P1.

---

## 4 · Real people in the repository, in this slice's own work

**Confirmed independently, and the answer splits in two.**

**This slice's committed tree is clean.** A case-insensitive `git grep` for the real first name
against commit `6dd09ea3` returns **no hit in any ALV-815 file** — code, tests or documents. The two slice documents and the
test diff carry only **Ravi**, **Meena** and **Surbhi**. I also swept this slice's documents for
employee-ID shapes, long digit strings, email addresses and device identifiers: the only matches are
ticket ids (`ALV-752`, `ALV-789`, `ALV-815`) and, in the untracked `07-devops-inputs.md` another
agent is writing alongside me, one GitHub Actions run id (`51636949183`). None of that is personal
data. **Proven by running it.**

**But the sanitisation only happened at the last minute, and the old version is still on this
machine.** Three commits sit unreachable in this worktree's reflog: `45d72f71`, `25de6d4b`,
`d58e217d`, all from 25 Dec, with `f8ad2925` reset over them at 13:48. `git diff 45d72f71 6dd09ea3`
shows the replacement: a **real DTC employee's first name, a real date (19 December), and real punch
times (13:49 in, 22:01 out)** in `00-impact-analysis.md` and in two tests, swapped for Meena at
13:55/22:10. **Proven by running it.** No employee ID appears in that diff — the brief mentioned
one, and I could not find it in these three commits.

**Does the reflog matter?** My view: **not much, and it should still be cleared.**

- It is local to this Mac, in this worktree's `.git`. Unreachable commits are **not** sent by
  `git push`, and a clone does not receive them.
- They die on their own when git garbage-collects (the default is 90 days for unreachable objects,
  30 for the reflog). So "not much".
- "Still clear it" because an unreachable commit can be revived by SHA by anyone with the SHA and
  the disk, and because a later `git reset --hard` onto one of them, or a careless `git push <sha>`,
  puts it back on a branch. One line clears it:
  `git reflog expire --expire-unreachable=now --all && git gc --prune=now`, run **in this worktree
  only**, and only once the branch is merged. Do not run it while other sessions are working in the
  shared checkout.
- **The real lesson is the near miss, not the reflog.** The name reached a committed test file.
  The only thing that stopped it reaching GitHub was that the engineer noticed. The P0 above is the
  same mistake on a day when nobody noticed.

**YouTrack ALV-815: my view is yes, scrub it.** The ticket is internal, so the risk is far lower
than the public repository — but:

- It is DTC's employee, not ours. Under DPDP we are the Processor; keeping a named person's
  attendance in our own project tracker, for our own convenience, is processing beyond the
  instruction. The only reason the name is there is that it was easier to paste.
- The ticket does not need the name. "One person, 19 Dec, 65-68% band" carries every fact the ticket
  needs. The employee ID is enough to find the record again if DTC ever asks, and even that is not
  needed for a rule change.
- It is cheap. One edit, today, by whoever owns the ticket.
- Keep the YouTrack copy no longer than the public one. If the repository must be scrubbed, the
  ticket should be scrubbed in the same pass, or the next person will paste it back from there.

**What I could not check.** Whether the name also sits in a YouTrack comment, an attachment or a
screenshot — I did not open YouTrack. To check, I would need read access to the ALV-815 issue and
its attachments.

---

## 5 · The repository's own guards

All run from this worktree at `6dd09ea3`, 25 Dec 2026. **Proven by running it.**

| Guard | Result |
|---|---|
| `python3 scripts/check_app_integrity.py` | **Pass.** 1375 checks, "OK - all consistent". Note: "no bench found - skipping the doctype-shadowing check" — that part did **not** run here; CI runs it. |
| `python3 scripts/check_no_demo_passwords.py --self-test` | **Pass.** 10 must-fail and 12 must-pass rules all behaved. The guard can still fail. |
| `python3 scripts/check_no_demo_passwords.py` | **Pass.** 53 files scanned, nothing found. |
| `python3 scripts/check_tracked_keys.py` | **Pass.** 4623 tracked files, none looks like a key or app secret. |
| `node scripts/check_undefined_js.js` | **Pass.** "undefined identifiers: none". |

**Note against the brief:** I was told the password scan already fails locally on git-ignored
`hrms/docker/backups/**`. It did **not** fail here — it reported 53 files and a clean result. Either
that condition has been cleared or it does not reach this worktree. Nothing in this slice is
affected either way.

**My four CI gates, against this diff:**

| Gate | State |
|---|---|
| `ignore_permissions` counter can only go down | **Held.** 2436 at base `f8ad2925`, 2436 at `6dd09ea3` (`git grep -c` on `alvoraa_portal/`, proven). |
| Permission suite | Not run by me (needs a bench). The diff adds no permission, role or endpoint. |
| Cross-tenant isolation | Not run by me. The diff is pure arithmetic inside one company's rule set; no query, no scope, no cross-company read. |
| PII / secret-in-logs scanner | **Does not exist for repository documents.** That is the P0's root cause. Inside the app it is partly covered — no new log line is added here. |

**New attack surface added by this diff: none.** `git diff f8ad2925 6dd09ea3 | grep "^+" | grep -cE
"whitelist\|allow_guest\|db\.sql\|ignore_permissions\|frappe\.flags"` → **0** (proven by running it).
No new endpoint, no new field, no new DocType, no new query, no new cache, no new export, no new
outbound flow, no personal data in a log, no personal data near a model.

---

## 6 · Requirements — met / partial / not met

**First, the honest part: this slice has no `01c`.** It is a Tier 1 change to how a fine is
calculated, and no security and privacy requirements were written before it was built. That is the
one step of the change process this slice skipped, and it is why the retroactive and appeal
questions arrive at review instead of at design. I am reviewing a rule I did not specify, so there
is no self-approval problem here — but there is nothing of mine to mark met.

The nearest numbered requirements that touch this area are the ones from the slip-deduction slice,
`docs/slices/alv-752-slip-deduction-lines/06-security-review.md`. Marked against **this** diff:

| Requirement | Marked | Mechanism, and the test that holds it |
|---|---|---|
| **SEC-1** A company with no enabled rule set is untouched | **Met** | `rule_set_for` needs `company` and `enabled: 1`; a tenant with no rule set never reaches `charge_for`. 7 of 8 sites have no rule set (impact analysis, not re-checked). Test: `test_alv815_a_day_with_no_late_quarter_is_unchanged` covers the rule-off shape with `late=""`. |
| **SEC-2** No new permission bypass | **Met** | `ignore_permissions` 2436 → 2436; 0 new `whitelist`/`allow_guest`/`db.sql`/`frappe.flags` lines. **Proven by running it.** |
| **SEC-3** The change cannot move anyone's Net | **Not applicable, and that is the point** | This change is *meant* to move Net, by Rs 2,300 on past months. The ALV-752 Net guard protects a slip against the *pricing* changing; it does not protect against the *rule* changing. Nothing in this diff trips it. |
| **SEC-4** Submit fails closed | **Met, unchanged** | `check_attendance_lines_before_submit` is untouched. A submitted slip is already excluded from reprocess and from a waive-off (`attendance_waiver.is_paid`, `:264-270`). DTC has 0 submitted slips, so this control is **not observable** on DTC today. |
| **SEC-6** The guards cannot be skipped by a user | **Met, unchanged** | Document hooks, and the ALV-753 fix is in this branch's base. |
| **PRIV-1** Seen only by people who could already see it | **Met** | No reader changed. The employee's own month and HR's report have the same audiences as before; only the number inside differs. |
| **PRIV-2** No pay figure or statutory ID in a log or an error | **Met** | The diff adds no log line and no message containing a figure. (Separate standing issue, not this slice: the 16 `frappe.logger("alvoraa")` calls, including `attendance_waiver.log_line` at `:285`, write nowhere while `log_level` is unset — so "the waive-off is logged" is true in code and false in fact. That is how we would **fail** to find out about a dispute.) |
| **PRIV-3** HR messages are plain and carry no trace | **Met, unchanged** | |
| **PRIV-4** Minimum data | **Met** | No new field, no new record, no new collection. The subtract test passes: this slice stores nothing it did not store before. |
| **PRIV-5** Every new kind of personal record has a retention answer | **Met by not applying** | No new record. Counsel question C3 stays open for the ALV-752 line records, unchanged by this. |
| **PRIV-6** Labelling a loss as a deduction is lawful (deduction heads, 50% cap, fines) | **Open, and this change makes it heavier** | Counsel C1 asks exactly the fine question. 16 more charged reds push toward the 3% cap. **Gates DTC switch-on, not this commit.** |
| **SEC-17** The waive-off window setting refuses a bad value rather than guessing | **Met, and now in the way** | `waive_days` throws on a stored value outside 1-31 (`attendance_waiver.py:258-261`). Correct — and the 1-31 ceiling is what stops configuration from reopening November. |

New requirements this slice should have carried, and did not. I am stating them, not padding:

- **SEC-815-1 — A person must be able to contest any charge the product applies to their day.**
  *How to test:* for each of the 18 affected days, raise a waive-off as that employee and assert it
  is accepted, not thrown at `alvoraa_attendance_waiver.py:115`. **Not met today** for 13 of 18.
- **PRIV-815-1 — The red count the person sees and the red count that prices the month must be the
  same number.** *How to test:* for one affected day, read `alvoraa_reds` off Attendance and
  `month_summary(...).reds` for the same day and assert they are equal. **Not met** until reprocess
  or until the rule applies forward only.

---

## 7 · Questions for counsel

Each is narrow and each gates a production action, not the build. Owner: Surbhi to send.

| # | Question | What it blocks |
|---|---|---|
| **C-815-1** | A red mark is a flat charge for an act (lateness, early departure), not a pro-rata cut. Is it a **fine** under Code on Wages s.19? If it is: does DTC hold an approved and exhibited notice of the fineable acts (s.19(1)/(2)) and the register of fines (s.19(8))? | Charging **any** red on DTC, not just the new ones |
| **C-815-2** | We are about to apply a fine to days in November and December that the employee was told carried no fine, and for 13 of those days our only objection route has closed. s.19(3) requires an opportunity of showing cause. What must DTC give these 15 people before the charge may stand — and must the charge be dropped rather than back-dated? | Reprocessing the 18 past days (finding B1), and B2 |
| **C-815-3** | s.19(7) deems a fine imposed on the day of the act, and s.19(6) bars recovery after 90 days from imposition. The November days therefore fall out of reach around 30 January 2027. Confirm the reading, and confirm whether a fine that can no longer be recovered may still be shown on a report. | Any first DTC payroll run that includes November |

Also for counsel, separately and more urgently: **the P0** — DTC employees' names, IDs and punch
times in a public repository. That is a notification question, not a design question.

---

## 8 · What must exist for these controls to be seen working

The lesson from slice 028 applies directly: a rule can pass every test and never fire on real data.

- **The new red is only observable** on a day where (a) the arrival is past the late-quarter line
  **and** (b) the worked percentage lands in a band that charges quarters **and** carries a red. On
  DTC's 12-row table that is 65-68%, 40-44% and 20-24% only. 18 such days exist across November and
  December. On any other shape of table it may be unreachable, and "0 new reds" would mean nothing.
- **The suppression (Ravi's case) is only observable** on a table that keeps a no-quarter red band
  alive after a late arrival. The engineer found this the hard way: with DTC's own 12-row table the
  90-98.9% and 65-68% bands merge into one card step and the lower window hides the upper one, so a
  wrong red had nowhere to show. `test_alv815_the_card_shows_no_red_on_a_band_with_no_quarters`
  uses a deliberate 3-row table for exactly that reason. **This is the most valuable test in the
  diff.**
- **Every slip-side control is unobservable on DTC today**, because DTC has produced no salary slip.
  "No problems on DTC" means nothing has run yet.
- **The waive-off controls are unobservable on DTC today**, because DTC has 0 waive-off records.
- **7 of 8 sites have no pay rule set**, so nothing in this change is observable there at all.

On the tests themselves: the engineer broke each new assertion on purpose and recorded the failure
message for each (`03-implementation-notes.md`, nine rows). I did not re-run them — no Python 3.10+
exists on this Mac outside a container (`python3` is 3.9 and cannot parse `float | None` at
`payroll_rules.py:317`), and the engineer's `a815-*` containers are gone. What I **did** do is run
the decisive function's truth table standalone, which is the single thing the whole change turns on.

---

## 9 · Worries — not findings, because I cannot yet write the full sentence

- DTC may have given Location Managers or other roles rights that let them read a salary report for
  people outside their branch. I cannot check without a read-only look at production.
- Nobody is alerted when the stored and live red counts diverge. There is no detector. If this ships
  and the reprocess is forgotten, the first person to notice is an employee comparing her phone with
  her payslip — "a customer would tell us" is the detection, which means the detection is the gap.
- The 2 submitted "Red Value" Additional Salary records on DTC dated 30 Nov (Rs 200 and Rs 400) are
  not rewritten by this change, and where they came from is **not checked**. If they were produced
  from this engine, something has already charged reds outside the payroll run.

---

## 10 · Subtract pass

I read this back once asking only what I could delete.

**Removed:** a threat-model section (the four questions answer themselves here — the attacker is
nobody; the risk is us, the blast radius is 15 people in one tenant, the new thing is a charge not a
visibility, and we would find out from an employee); a STRIDE table; a data-inventory table (no new
field, so every row would have read "unchanged"); and a proposed new CI gate for stored-versus-live
drift, because one reprocess or one date field closes it and a gate for a one-off is over-building.

**I deliberately did not shrink:** the legal quotes. Paraphrasing s.19 into "you need to let them
appeal" is exactly the paraphrase this role is forbidden to make.

---

## 11 · Residual risk

Nothing below is accepted yet. Each needs a named person and a date, or it is an accident waiting
for an owner.

| # | Risk | Rank | Kind | Owner | Accepted on |
|---|---|---|---|---|---|
| **P0** | 7 named DTC employees and 59 employee IDs in a public repository, on `dev` and `main`; history cannot be retrieved | **P0** | **Dangerous debt — escalate now** | Surbhi | — |
| **B1** | 13 of 18 retroactively charged days have no appeal route in the product (s.19(3)) | **P1** | Dangerous debt | Surbhi, with counsel (C-815-2) | — |
| **B2** | The person's screen says 0 reds while the report charges 1, on the same day | **P1** | Temporary debt — removed by the reprocess **after** B1, or by applying the rule forward only | Surbhi | — |
| **B3** | Fines may exceed the 3% wage-period cap (s.19(4)); no approved notice, no fines register | **P1** | Dangerous debt, pre-existing, now heavier | Surbhi, with counsel (C-815-1) | — |
| **F1** | The HR-facing help text on the field that configures the fine is now false | **P2** | Intentional trade-off (migrate), should be taken at the next deploy anyway | Engineer | — |
| **m1** | No sentence explains why the band's red stands, in the record a grievance reads | **P2** | Acceptable simplification today; one `append` closes it | Engineer | — |
| **m3** | An approved waive-off from before the change would not remove the new red | **P3** | Temporary debt — re-check the waiver count immediately before release | Engineer | — |
| **m2** | A docstring overstates what now goes through `charge_for`, and one line runs long | **P4** | Security debt, cosmetic | Engineer | — |
| **R1** | No repository guard refuses a personal name or employee ID in a document | **P1** | Dangerous debt — this is the P0's cause | me (`hrms-security-privacy-engineer`) | — |
| **R2** | The 90-day recovery clock on the November days runs out around 30 Jan 2027 and is written nowhere | **P2** | Temporary debt — put the date on the ticket | Surbhi | — |

---

## 12 · What I could not verify, and what I would need

Stated plainly, because each is a finding in its own right.

| What | Why not | Access I would need |
|---|---|---|
| The 18 days, the 15 people and the Rs 2,300 | I will not probe production, and the figures come from stored fields that the new rule re-judges | A read-only query on `dtc.alvoraa.co`, run by someone authorised, against the **live** judgement rather than the stored one |
| DTC has 0 salary slips and 0 waive-offs | Same | Same, and it must be re-checked immediately before release, not now |
| The DTC bands really do set `raises_red` on 65-68%, 40-44% and 20-24% | Same. Everything in §1 rests on it | Same |
| That the new tests pass | No Python 3.10+ on this Mac and no ALV-815 container survives; I will not use another session's bench | A container on this worktree, or CI |
| The exact gazette wording of Code on Wages s.19 | indiacode.nic.in redirects to a landing page; its PDF link returns HTML. I verified the identical 1936 Act s.8 from a government host and matched s.19 against two bare-act sites | An official gazette copy, or counsel's own text |
| Whether DTC's states have notified their Code on Wages rules | Not checked | Counsel |
| Whether ALV-815 in YouTrack holds the name in comments, attachments or screenshots | I did not open YouTrack | Read access to the issue and its attachments |
| Whether a browser actually draws the new card correctly | No screen was traced, by the engineer or by me | A dev site and a phone |
