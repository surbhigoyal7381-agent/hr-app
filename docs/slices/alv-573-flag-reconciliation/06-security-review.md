---
slice: alv-573-flag-reconciliation
artifact: 06-security-review
author: hrms-security-privacy-engineer
date: 2026-12-04
reviewed: worktree /Users/mac/hr-app/.claude/worktrees/alv-573-flag-detector, branch
  alv-573-flag-detector at 070a2958, two commits on origin/dev 4fa61064 (480 lines, 6 files)
verdict: SHIP WITH FIXES (no code change needed — the fixes are a file to delete and two notes)
---

# ALV-573 flag-drift detector — security and privacy review

## The short answer

**No stop-the-line finding in the code.** No cross-tenant leak, no permission bypass, no
personal data in a log, an email, the saved record or the HR screen. The detector writes
nothing and is not reachable over HTTP.

**One finding is outside the code and does need an owner today:** three CSV files of real
DTC people, with names, employee ids, device ids and designations, now sit on the
development Mac with no delete date, and the release runbook asks for them to be copied
somewhere more permanent. That is the only item I would not ship without a decision.

There was no `01c-security-privacy-requirements.md` for this slice, so I derived the
requirements below from `.claude/context/security-compliance-baseline.md` and checked each
one against the code. **I did not write any of this feature**, so this review is
independent.

Claim labels follow CLAUDE.md §0: **proven** (I read the line, or ran the read),
**inferred**, **not checked**.

---

## 1 · Top of the list — anything that looks like a leak, a bypass, or data in a log

Nothing in this category. Written out so the absence is on the record:

| Checked | Result | How |
|---|---|---|
| Is `preview` whitelisted or HTTP-reachable? | **No.** `flag_drift.py` has no `@frappe.whitelist`. Its only caller in the whole repo is `data_review._flag_drift`, which is only called from `run_morning_checks`, which is only reached from the cron (`JOB_METHOD`) and `bench execute`. No generic "run this method" endpoint in the app touches it. **Proven** — `grep -rn "flag_drift"` over `*.py`, `*.js`, `*.json`, `*.md` returns 11 hits, all of them the module itself, that one caller, a docstring and a JS comment. |
| Does one company's data reach another's screen or email? | **No.** See §3. **Proven** in code plus the slice's own tests. |
| Does an employee id, a name or a date reach the saved record, the email, the bell, the card or a log? | **No.** See §4. **Proven**, including the `frappe.log_error` source inside the container. |
| Raw SQL / injection surface? | **None.** Every read is `frappe.get_all` with parameterised filters. The two f-strings in `flag_drift.py` interpolate `date` objects produced by `getdate()`, not caller text. **Proven** — `flag_drift.py:72-77`. |
| Does it write anything? | **No.** The whole chain (`preview` → `punch_fix.day_state`, `punch_fix.outcome` → `held_day._day_logs`, `worked_out`) is reads only. A test diffs every check-in row, every attendance row, and the Comment / Version / finding counts before and after. **Proven** — `test_flag_drift_alv573.py:146` and `:214`. |

---

## 2 · Threat model in four lines

1. **Who wants this, and what is the cheapest route?** Not an outsider. The cheap route is
   an HR user of one store reading another store's figures, or a curious person opening the
   Desk list the new card links to. Both are governed by scope rules that already exist.
2. **Blast radius of one mistake.** One company's counts. The detector holds no new data of
   its own; the worst mistake would be a count attributed to the wrong company, or the
   `preview` output being pasted somewhere.
3. **What is newly possible?** Three things: a saved counts-only record per company; an
   email and a Desk bell to HR Managers; and an operator command that prints employee-level
   rows to a terminal. No new collection, no new outbound flow, no model prompt.
4. **How would we find out if it went wrong?** We would not, quickly. The only alarm is the
   HR email and the screen, and **production email is muted** (runbook §3.4). ALV-391 means
   nothing is in `security.log` either. I have proposed no control that depends on reading
   that file.

---

## 3 · Derived requirements and their verdicts

### Security

| # | What must be true | How it is tested | Verdict |
|---|---|---|---|
| **SEC-1** | `preview` is never reachable from a web request, because it returns employee-level rows | No `@frappe.whitelist` on it or on any wrapper; the only caller is the scheduled job | **Met** (proven, §1) |
| **SEC-2** | The company filter cannot be omitted or widened. An empty, missing or unknown company returns nothing rather than everything | `preview` throws on a company that does not exist (`flag_drift.py:66`), so `""` and `None` both fail closed; a test asserts the throw (`test_the_range_is_bounded`), and another asserts a second company's employee never appears in the output (`test_another_company_is_not_read`) | **Met** (proven) |
| **SEC-3** | The saved finding is readable only inside the company it is about, and a branch-scoped HR user cannot read a company-wide finding | Both hooks exist for `Alvoraa Data Review Item`: the row filter `data_review.item_query_conditions` and the single-record gate `item_has_permission` (`hooks.py:691`, `data_review.py:832-870`). A NULL branch never matches an `IN` list, so location HR is excluded. Tests: `test_a_plain_get_list_is_scoped`, `test_one_record_cannot_be_opened_by_name`, and this slice's `test_central_hr_sees_one_card_with_counts_and_store_hr_sees_none` | **Met** (proven) |
| **SEC-4** | The new card and count are shown only to HR | `data_review_items` is gated by `_require_hr` (HR Manager / HR User / Administrator only) plus a 120-reads-per-hour limiter, and the rows are read with `frappe.get_list` under the caller's own permissions | **Met** (proven) |
| **SEC-5** | The detector writes nothing — no attendance, no punch, no slip | The two before/after diff tests named in §1 | **Met** (proven) |
| **SEC-6** | A run cannot be used to sweep the whole history | `FIRST_DAY = 2026-10-31` and `MAX_DAYS = 62`, both enforced before any read, with a test over three bad ranges | **Met** (proven) |
| **SEC-7** | The new Desk link cannot show a user anything outside their own scope | `Employee Checkin` has both a row filter (`field_app_access.checkin_query_conditions`) and a record gate (`checkin_has_permission`), and the filter fails closed (`1=0`) for a user with no scope | **Met** for the leak question (proven). **Partial** for accuracy — see Finding 3 |
| **SEC-8** | A failure in the new rule cannot hold back or undo the other morning rules | Its own `try`, its own commit, its own rollback (`data_review.py:270-280`), with `test_a_fault_in_the_check_never_stops_the_other_rules` | **Met** (proven) |
| **SEC-9** | The card and its text cannot carry HTML from a tenant-typed value into the page | Every card line goes through `esc()` in `drCard`'s return, and the email body escapes `_line` output with `frappe.utils.escape_html` | **Met** (proven — `portal.js:16021-16024`, `data_review.py:1068`) |

### Privacy

| # | What must be true | How it is tested | Verdict |
|---|---|---|---|
| **PRIV-1** | The stored finding holds no employee, name or date | `_finding` sets `alvoraa_branch=None`, `check_date=None` and three counts; `test_one_finding_per_company_with_counts_and_no_person` asserts the saved row | **Met** (proven) |
| **PRIV-2** | The email and the Desk bell hold no employee | `_line` for D21 formats four integers and the company name; `test_the_mail_sentence_is_its_own` asserts each of the three affected employee ids is absent from the sentence | **Met** (proven) |
| **PRIV-3** | The email reaches only people entitled to that company's figures | `tell_hr_about` filters with `_readable_by`, the same rule as the page, and a company-wide finding (no branch) is excluded for location HR — `test_branch_hr_is_never_told_a_company_wide_finding` covers exactly this shape | **Met** (proven; the test uses a different rule id but the same branch-empty mechanism, so it is mechanism coverage, not D21 coverage) |
| **PRIV-4** | No personal data reaches a log or Error Log | `_log_failure` writes `{"company", "stage", "error type}` only. I read Frappe's `log_error` in the container: when `message` is given and `title` has no newline, the stored `error` field is exactly that message — **no Python traceback is attached**. The background-job metadata it adds is `job_id`, `job_name`, `queue`, `kwargs` (the company list) and `user` | **Met** (proven — `frappe/utils/error.py`, `log_error` and `get_error_metadata`) |
| **PRIV-5** | Data minimisation: the slice creates no new copy of personal data | **Not met** — see Finding 1. The code creates none; the slice's working files do |
| **PRIV-6** | The persisted record needs a lawful basis and a retention answer | See §6. A counts-only row about a company is not personal data, so no new retention rule is needed | **Met**, with a small note |
| **PRIV-7** | Employee-level output stays in the operator's terminal | True by construction today, and said twice in the module docstring. But it is a written rule, not a mechanism — see Finding 2 | **Partial** |

---

## 4 · Findings, ranked

### Finding 1 — Major, **P1**: a named-person export of DTC staff is sitting on the dev Mac with no delete date

**Where:** not in the diff — in the slice's working files, and referenced by
`08-release-runbook.md:51-53`.

**What I found (proven, by listing the directory and reading only the header rows):**

```
/Users/mac/hrlocal-data/alv573/alv573-dtc-days-to-verify-2026-12-04.csv   612 rows
  Branch, Date, Employee ID, Name, Device ID, Designation, Staff status, Shift, ...
/Users/mac/hrlocal-data/alv573/alv573-repaired-2026-12-04.csv             572 rows
/Users/mac/hrlocal-data/alv573/alv573-inactive-two-2026-12-04.csv          28 rows
  Employee ID, Name, Date, Attendance record, Was, Was hours, Now, Now hours, ...
```

I did not print any row of data.

**The scenario:** a person with a login on this Mac, or any process running as this user,
opens `/Users/mac/hrlocal-data/alv573/alv573-dtc-days-to-verify-2026-12-04.csv` and reads
612 rows naming DTC employees, their branch, designation, biometric device id, shift and
daily working hours. The files are mode `-rw-r--r--` in a world-executable directory
(`drwxr-xr-x`) inside a private home folder, so in practice it is this user's account, but
there is no encryption, no access record and no expiry.

**Why it matters, and why it is P1 rather than P2:** the runbook's own checklist asks for
this to be made *more* durable — *"The list of 600 repaired days is saved somewhere that
survives this machine."* That step, done casually (a personal cloud drive, an email to
oneself, a chat message), is a transfer of named employee attendance data to a processor
nobody has assessed. Doing it right costs nothing; doing it by reflex is a reportable event.
It engages DPDP's data-minimisation and reasonable-security duties
(baseline §2, verified 24 Aug 2026, phase dates re-checked 23 Nov 2026).

**The smallest fix, and nothing more:**

1. Keep **one** file, not three — the repaired list is the one that defends the 4 Dec repair.
   Delete the other two once the repair is signed off.
2. Drop the `Name`, `Device ID` and `Designation` columns from the kept file. `Employee ID`
   plus the date is enough to prove a day was not re-broken, and it is the minimum that does
   the job.
3. Write the delete date and the owner into the runbook, in one line.
4. If the list must outlive this machine, put it where tenant data already lives (an
   attachment on the DTC ticket, or a private note), not in a personal drive.

**Who decides:** Surbhi. This is her data-handling call, and it is reversible today.

### Finding 2 — Minor, **P3**: `preview`'s employee-level output is protected by a sentence, not a mechanism

**Where:** `alvoraa_portal/alvoraa_portal/flag_drift.py:43-77` (`preview`).

**Scenario:** `preview` uses `frappe.get_all`, which ignores permissions, and performs no
role check of its own. Today that is correct and safe — the only caller is the scheduled
job, and `bench execute` runs as Administrator anyway, so a check would refuse nobody. The
exposure is a future one: the day somebody adds `@frappe.whitelist` to it, or calls it from
a new endpoint, it returns named attendance rows to whoever asked, and nothing inside the
function would refuse.

**I am deliberately not asking for a guard now.** There is no actor who can reach it, and
adding a role check to a function nobody can call is the kind of control
`no-over-engineering.md` warns about. What I want instead costs one line: the module
docstring already says "the return value names employees, so it goes to the terminal only" —
add *"and it is not whitelisted; whitelisting it would need a role gate inside"*, so the
next person reads the condition, not just the habit. Labelled **intentional trade-off**.

### Finding 3 — Minor, **P4**: the card's Desk link is wider than the card's own claim

**Where:** `portal.js:15987-15988`.

```js
acts.push('<a ... href="' + esc(drDeskUrl("employee-checkin", {
  skip_auto_attendance: 1, attendance: ["is", "not set"] })) + '">'
```

**Scenario:** an HR Manager whose scope covers two companies clicks "Open the flagged
check-ins" on company A's card and gets the flagged, unlinked punches of **both** companies,
of every date including before `FIRST_DAY`, and including punches HR deliberately set aside.
This is **not a leak** — `checkin_query_conditions` row-filters that list to the caller's
own scope, and I read it to be sure. It is a mismatch between what the card says and what
the link shows, which makes the list harder to act on and invites the wrong conclusion.

**Fix, if you want it:** copy what the feed card two branches above already does — add
`company: c.company` and a `time: ["between", [...]]`. Needs the card to carry the window,
which it does not today, so it is not free. Acceptable to leave; labelled **acceptable
simplification**.

### Finding 4 — Minor, **P4**: the card states a cause the detector explicitly refuses to judge

**Where:** `portal.js:15985` — *"{3} of them would go to Held, **because a punch is
missing**."*

`flag_drift.py:12-17` is clear that the module does not guess why a punch is flagged, and
that seven different things set the flag. A day flips to Held on an odd punch count, which
is *usually* a missing punch but not always. On a screen HR acts from, an asserted cause
that the engine did not establish is how a wrong repair gets made. "…would go to Held,
because the punches do not pair up" says the same thing without the claim.

### Finding 5 — Minor, **P3**: a transferred employee's day can be counted against the wrong company

**Where:** `flag_drift.py:84-88`.

The candidate days are found through `employee.company`, but the Attendance read is filtered
only by `employee in people`, `docstatus = 1` and the date range — **not** by company. If a
person moved between two companies of the same tenant, an attendance row belonging to
company B can be counted in company A's finding.

**Blast radius:** a count of one, inside one tenant, attributed to the wrong company's card.
No identity is disclosed, and both companies' HR are inside the same tenant. This is a
counting-accuracy point more than a privacy one, which is why it is Minor. **Inferred** —
I did not find a transferred employee in real data to demonstrate it, and I was asked not to
query dev or production. The one-word fix is to add `"company": company` to the Attendance
filter.

### A correction to the brief, not a finding

The brief says the finding "counts in leaders' *needs review* total". **It does not.**
Leader figures react only to `item_type = 'Doubtful day'` (`org_figures.py:118-119` and
`:234-235`), so D21 never reaches a leader's screen or figure. The D21 count does raise
**HR's own** badge (`open_count_for_hr`) and the `review.open_count` in HR Analytics, both
scoped by `hr_scope`. The card's own "Leaders see: nothing yet" line is therefore accurate.
**Proven.**

### Worries — things I cannot yet state as a finding

- **Nobody may read the only alarm.** The email is the detection mechanism, production
  email is muted, and the runbook asks for a named reader but does not have one. If the
  named person is never filled in, this slice's output is a card nobody opens. It is a
  process gap, not a code finding, and it is already on Surbhi's checklist.
- **Cost grows with flagged days, not headcount.** `outcome` re-reads a day's punches per
  candidate day, so DTC's ~429 known days cost ~429 extra reads inside a job with a 900 s
  timeout. The test proves it does not grow with headcount, which was the right thing to
  prove. I have **not checked** the measured run time — the runbook already says so.

---

## 5 · What must exist for these controls to be observable

Lesson 1 of my own list: a rule can pass its tests and never fire on real data. For this one:

- The D21 card appears **only** if a company has a punch with `skip_auto_attendance = 1`,
  **no** `attendance` link, **no** `alvoraa_fix_aside_request`, on a day on or after
  2026-10-31, whose `punch_fix.outcome` differs from the stored row. On DTC that population
  existed on 4 Dec (429 days per the repair work); after the hand repairs, many of those are
  now "same" and will drop out by design.
- "Store HR sees nothing" is only observable on a tenant that actually has a Branch User
  Permission with `applicable_for = "Employee"`. The 012 fixture provides one, which is why
  that test means something.
- A tenant whose plan has no `analytics` feature runs no morning checks at all, so D21 never
  fires there. **Not checked:** which tenants have `analytics` on. The implementation notes
  flag the same gap.

**Unscoped-sibling check (lesson 2):** the readers of `Alvoraa Data Review Item` are
`open_count_for_hr` (:104), `review_summary` (:117), `data_review_items` (:1234), and the
morning job's own read at :272. The first three all pass `item_filters(scope, …)`; the
fourth runs in the job as Administrator and is per company by construction. Plus both
permission hooks cover anything else — a report, the API, or `/app/<doctype>/<name>`. I
found no unscoped sibling. **Proven** by grep over `item_filters` and `DOCTYPE` readers.

---

## 6 · DPDP, purpose limitation and retention

**Does the persisted record raise a retention question? No, and here is the reasoning
rather than just the answer.**

The D21 row holds: company, rule, item type, status, `first_found_on`, and three integers.
No branch, no date, no employee. Nothing in it identifies or singles out a person, so under
DPDP 2023 it is not personal data and the erasure and retention duties in baseline §2 do not
attach to it. **No new retention rule is needed, and I am not proposing one** — a purge job
for a counts table would be a control with no risk behind it.

Two honest caveats:

- **Small numbers.** A finding of "1 day for 1 person" tells central HR that exactly one
  person's day is wrong. That is a hint, not an identification, and central HR can already
  read that person's attendance directly. The same property is true of D6 and D18-1 today,
  and the implementation notes say so. No change recommended.
- **Unbounded growth, not a privacy issue.** These findings are never deleted, and
  `track_changes = 1` on the DocType means a Version row each morning the counts move. That
  is storage housekeeping for the whole DocType, predates this slice, and belongs in its own
  ticket if anyone cares. **P4, security debt, not dangerous.**

**Purpose limitation:** the purpose is "detect data that would mispay or misreport an
employee's day" — squarely inside DPDP s.7(i) legitimate uses as recorded in the baseline
(text read on dpdpa.com 23 Nov 2026). The detector collects nothing new to serve it.

**CERT-In:** nothing here changes logging, residency or time sync, so no new obligation is
engaged. Separately, and owned by me: **the CERT-In section of the baseline was last
verified 24 Aug 2026 — 102 days ago, so it is stale by my own 90-day rule.** It is not
load-bearing for this slice; I am recording it rather than re-verifying it mid-review, and it
needs a primary-source re-check in its own right.

**I am not a lawyer.** Nothing in this slice needs a question to counsel: it creates no new
processing, no new disclosure and no new deduction. The one judgement that could use her word
is Finding 1, and that is a data-handling decision for Surbhi, not a point of law.

---

## 7 · The opposite failure — did the slice build surface it did not need?

Checked deliberately, because unneeded surface is itself a finding.

- New DocType? **No.** New field? **No** — it reuses `affected_count`, `people_count`,
  `expected_count`, which is why the diff is 480 lines and not 1,500.
- New endpoint, route or public page? **No.**
- New job, queue or worker? **No** — one `try` block inside the existing 06:30 run.
- New cache or copy of personal data inside the product? **No.**
- New schema change? One Select option (`Flag drift`).
- The only new file is `flag_drift.py` at 125 lines, half of it docstring.

**Subtract pass on my own output:** I cut three items I had drafted — a proposed role gate
inside `preview` (no actor can reach it; it became the one-line docstring note in Finding 2),
a proposed retention rule for the findings table (it holds no personal data, so the rule
would have been theatre), and a proposed `security.log` entry for drift runs (ALV-391: every
such file on production is 0 bytes, so it would be a control nobody can operate). I also
deleted a long STRIDE table that said nothing the four lines in §2 do not.

---

## 8 · Verdict and residual risk

**SHIP WITH FIXES.** No change to the feature code is required. The two things I would do
before the push are both outside it:

1. **Finding 1** — decide what happens to the three CSVs: trim to one, drop the name, device
   id and designation columns, and write an owner and a delete date into the runbook.
   *Owner: Surbhi. Before the push.*
2. **Finding 2** — one line added to the `flag_drift` docstring saying it is not whitelisted
   and what whitelisting it would require. *Owner: engineer. Before the push, or with the
   next touch of the file.*

Findings 3, 4 and 5 are small enough to ship with, and are listed here as accepted rather
than fixed.

### Residual risk, named, owned, dated

| Risk | Rank | Owner | Accepted on |
|---|---|---|---|
| Named-person CSVs on the dev Mac with no delete date | P1 | Surbhi — **not yet accepted; decision needed** | — |
| `preview` has no role gate of its own; safe only while it stays un-whitelisted | P3 | engineer (intentional trade-off) | 4 Dec 2026 |
| The card's Desk link shows more than the card counts | P4 | engineer (acceptable simplification) | 4 Dec 2026 |
| The card asserts "because a punch is missing", a cause the detector does not judge | P4 | engineer | 4 Dec 2026 |
| A transferred employee's day may be counted against the wrong company | P3 | engineer | 4 Dec 2026 |
| The only alarm is an email that production has muted, and no reader is named | P2 | Surbhi (already on the runbook checklist) | — |
| CERT-In baseline section is 102 days old | P3 | me (security-privacy engineer) | — |

### What I could not verify, and what I would need

- **The real-data behaviour.** I ran nothing against dev or production, as instructed, so
  every statement about DTC's data comes from the slice documents and the repair CSV row
  counts, not from my own query. To verify I would need a read-only session on a **copy** of
  the DTC site.
- **The tests passing.** I did not run them — a full suite OOM-kills other sessions on the
  7.75 GB Docker VM, and I was asked not to. I read all 288 test lines and they assert the
  right things; **whether they pass, and whether each can fail for the right reason, is not
  checked by me.** The two I would most want seen failing deliberately are
  `test_it_writes_nothing` and `test_central_hr_sees_one_card_with_counts_and_store_hr_sees_none`.
- **Frappe's `IN`-never-matches-NULL behaviour** is SQL semantics plus two docstrings in this
  codebase that were written after the ALV-440 review found exactly that bug; I did not
  execute a query to see the NULL excluded. Inferred, with strong support.
