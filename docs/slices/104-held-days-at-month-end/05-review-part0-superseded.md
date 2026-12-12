# 104 Part 0 (ALV-653): senior techno-functional review — SUPERSEDED

> Superseded 12 Dec 2026: this reviewed only Part 0 at commit `15f230196`, before the rest of
> the slice was built and before the branch was rebased onto `origin/dev` `28ccf62e1`. The
> full-slice review is `05-review.md`. Kept because its F1 finding (the banner wording) is
> still the record of why Part 0 says what it says.

**Verdict: SHIP WITH FIXES.** The one-line code change is correct, minimal and proven by a
test I watched fail for the right reason; nothing in the code blocks a release. What needs
fixing before this goes out is a **record**, not code: the brief and the UX scan both say
Part 0 must *never* print "No held days" while an earlier month still holds some, and the
shipped line does print it. That narrowing is written down nowhere in the slice folder.

**Where I looked.** Worktree `/Users/mac/hr-app/.claude/worktrees/slice-104`, branch
`slice/104-held-days-month-end`, `15f230196`. Parent `9bca6f694` = `origin/dev`, confirmed
with `git rev-parse`; `git log origin/dev..HEAD` is this one commit, so no other person's
work came in with it. I did not read the shared checkout, any bench, or production.

---

## 1. Findings, worst first

### F1 · Major · P2 — the shipped line does not meet Part 0 as it is written, and the narrowing is unrecorded

*Proven.* `01-product-brief.md` §6 Part 0: "Attendance banner counts held days from **every**
month still open. **Never says 'No held days' while an earlier month holds some.** Tapping
opens the oldest held month." `01a-ux-opportunities.md` says the same twice (the Employee row
of the opportunity table, and recommendation **D3**: "so it never says 'No held days' while an
earlier month holds them"). The brief's worked example spells out the intended words: *"1 day
not paid from November: 4 Nov."*

What shipped (`portal.js:6560-6562`) is a different, smaller change: the sentence now names the
month and drops the pay claim.

**Scenario.** 1 December. A DTC helper with one unfixed 4 November held day — one of the 92
people, 214 days in the brief's own figures — opens Attendance. The panel opens on December.
She reads a green tick and "No held days in December 2026". Every word is true. Nothing on the
screen tells her a November day is unpaid, and she has no reason to open the month picker. Her
day stays unpaid.

So the diff **removes a false statement** (clear improvement, and the defect in the Kano
"must-be" row is gone) but **does not meet the requirement as approved**. The engineer's
handoff says Surbhi instructed the simplification. I cannot verify that from anything in the
repository: the slice folder holds only `01`, `01a` and `07`, and both `01` and `01a` still
state the bigger requirement.

**Smallest fix — no code.**
1. Surbhi confirms in writing that Part 0 is split: the honest sentence now, the cross-month
   line later in the same slice and **before DTC's first payroll run**.
2. Update the `01-product-brief.md` §6 Part 0 row and the `01a` Employee row, so the open half
   is not silently lost. A requirement that only survives in a chat message is a requirement
   that disappears.

**If she did not agree to the narrowing, this is a Block** and the cross-month count must ship
with it.

### F2 · Major · P2 — the green tick still carries the reassurance the words gave up

*Proven.* `panels.css:2095` — `.ac-banner.ok{border-color:var(--green);background:var(--green-lt);color:var(--green)}`
— and the banner still opens with `&#10003;` (a tick, `portal.js:6562`).

A frontline worker reads colour before text. On 1 December the person in F1 sees a green,
ticked box at the top of her attendance screen while three weeks' pay decisions are still open
against her name. The sentence is now honest; the signal is not. The brief's own psychology row
P6 already promised "one honest line" for this moment.

I am **not** proposing a redesign here and I would reject one in this commit. This belongs to
whoever builds the cross-month line, and it should be decided with it. Ranked P2 because it is
the same user harm as F1, not a separate one.

### F3 · Minor · P3 — the new comment, and the new test comment, both cite the wrong function

*Proven.* `portal.js:6554` and `portal_correction_test.js:884` both say the count comes from
`time_api._totals`. It does not. The banner's payload comes from
`attendance_correction.month` (`attendance_correction.py:530`), which builds `"totals":
_totals(days)` (`:726`) from `attendance_correction._totals` (`:1063`). The browser only ever
calls it through `acApi`, which prefixes `alvoraa_portal.attendance_correction.`
(`portal.js:5655`), and `acLoad` asks for `month` (`portal.js:5745`).
`time_api._totals` (`time_api.py:571`) is a *wrapper* around that same base function for the
"Your time" page — a different screen, which shows no held figure at all (see §3).

**The substance of the comment is right, and I proved it myself:** `month()` filters Attendance
on `attendance_date ("between", [start, end])` for the one year and month
(`attendance_correction.py:548-558`), and `_totals` counts only those days. So `held` really is
the open month's count and cannot support a claim about pay.

Only the pointer is wrong — and a wrong pointer in a comment this careful will send the next
reader to the wrong module. The mis-citation came in from `01a` line 74, so fix it there too.

**Smallest fix:** `time_api._totals` → `attendance_correction._totals` in both comments and in
`01a`.

### F4 · Minor · P4 — the fallback branch cannot run; delete it

*Proven.* `portal.js:6561` guards with `d.month && AC_MONTHS[d.month - 1] ? ... : "the month
shown"`. `month()` sets `month = cint(month) or today.month` and throws unless it is 1 to 12
(`attendance_correction.py:543-547`), so `d.month` on this payload is always an integer 1-12.
Two lines away in the same file, `acPaint` indexes `AC_MONTHS[d.month - 1]` with **no** guard
(`portal.js:6032` and `:6067`), so a payload that could break the banner would already have put
"undefined undefined" in the sub-heading.

"the month shown" is therefore wording nobody will ever read, and it is inconsistent with its
own neighbours. The subtract-pass answer is to delete the ternary and write
`AC_MONTHS[d.month - 1] + " " + d.year`. It is one line and not worth a push of its own — fold
it in if anything else in this file is touched.

### Nits (P4, no action asked)

- The warning branch names the person for a manager (`portal.js:6565-6566`); the clean branch
  does not. The sub-heading does name them (`:6078`), so nothing is misleading.
- `acNav` has no forward stop (`portal.js:5673-5679`), so a person can walk to January 2027 and
  read "No held days in January 2027" about a month that has not happened; a month before they
  joined reads the same. Both pre-existing, and both far better than the old wording.

---

## 2. The untranslated string — I agree with the engineer

*Proven.* The warning branch of the same banner (`portal.js:6564-6566`) and the six tile labels
above it (`:6015-6021`) are raw English too. I searched every `.csv` and `.json` in the worktree
(node_modules excluded) for "Every day this month is paid" and "No held days": **no rows**, so
the old string was never translated and nothing stale is left behind.

Wrapping this one line in `drT()` would translate a third of one banner and leave the amber half
— the half that matters for pay — in English. That is worse than consistent English. *Not
checked this session:* that every portal user is `en` (memory ALV-462 / the brief's Hindi cut
row say so; I did not read the site). Carried-forward defect, **P4**, belongs with the Hindi
decision, not with this commit.

---

## 3. Did the diff miss a consumer? — checked independently, no

| Reader of this `totals.held` | Where | Affected? |
|---|---|---|
| "Held days" tile | `portal.js:6019` (`tt.held`, `tt = d.totals`) | no — the month's count is the right meaning there, correctly left alone |
| `acHeldOn` — whether the banner shows at all | `portal.js:6547` | no change |
| `acHeldBanner` | `portal.js:6552` | the one line changed |

Searches run: `grep -rn "totals.held"` over the whole worktree for `*.js *.py *.html *.json`
(node_modules excluded), and `grep "held" portal.js` filtered to `totals`/`.held`. Everything
else that mentions `held` reads a **different** payload: the per-day flag `x.held`, the team and
bulk page's own `counts.held` (`portal.js:19262`), and the payslip's `held_dates`
(`portal.js:14518`). No Desk code, report or export reads this payload — `month` is reachable
only through `acApi` (`portal.js:5655`).

Two more things I checked because they were asked:

- **`hold_on`.** `attendance_correction.py:730` sets it from `_switch_on(me.company)`.
  `acHeldOn` is `hold_on || totals.held > 0` (`:6547`), so a company that switched holding off
  while days are still held still gets the amber warning. Unchanged by this diff. Behaviour for
  `hold_on=1, held=0` is exactly the branch that changed — which is the DTC case.
- **The preview frame.** `next-time.js` renders `month.totals` but only present / absent /
  weekly offs / named holidays (`next-time.js:226-232`). A case-insensitive grep for
  `held|paid` over all 802 lines of that file returns one unrelated hit. So the new frame's Time
  page says **nothing** about held days or pay. No false claim there — but on the day the frame
  replaces the portal, this fix and the whole held banner disappear with it. Pre-existing gap in
  another file, named here so it is not discovered later. **P4, context only.**
- **`time_api._get_time` line 468.** The `is_self == False` branch was correctly left alone. It
  is also not this screen's payload, so the restraint cost nothing.

---

## 4. The honest answer on whether the fix is too small

It is small and it is right to ship small. It removes a false statement about someone's pay with
one line, no new payload key, no new endpoint, no new surface to maintain.

But it will not move the 3%, and I would not let anyone expect it to:

- The person still has no way to learn about November from the December screen (F1), and the
  green tick works against her finding out (F2).
- The brief's own bad-news item 1 says 219 of 496 DTC people have signed in since 1 November.
  So at best this reaches fewer than half the affected staff, and only those who open Attendance.
- The brief's hope that "Part 0 may do most of the work" was written about the **cross-month**
  Part 0, not about this sentence. Do not carry that expectation over to this commit.

So: ship it, and keep the cross-month line and the supervisor hand-over as the real fix. If only
this ships and the slice stops, 456 days stay unpaid and the screen is merely no longer lying
about it.

---

## 5. Requirement check

There is no `02-functional-spec.md` in this slice, so there are no ACs to walk. I checked
against the two documents that do exist. *This table is the whole of F1.*

| Requirement | Source | Met? | Evidence |
|---|---|---|---|
| The banner must not claim the month is paid | `01` §7 Kano "a screen saying 'all paid' when it is not is a defect" | **met** | `portal.js:6560-6562`; test asserts `!/paid/i` on the banner text, and I watched it fail on the old line |
| Say which month the figures are about | implied by the fix; `01a` cause 1 | **met** | "No held days in December 2026", `portal.js:6562` |
| Count held days from every month still open | `01` §6 Part 0; `01a` D3 | **not met** | `totals.held` is still one month (`attendance_correction.py:548-558`), deliberately and correctly left alone by this commit |
| Never print "No held days" while an earlier month holds some | `01` §6 Part 0; `01a` D3 | **not met** | `portal.js:6562` prints exactly that on 1 December |
| Tapping opens the oldest held month | `01` §6 Part 0 | **not met** | no such handler in the diff |
| The amber warning is unchanged | engineer's intent | **met** | `portal.js:6564-6566` untouched in the diff; third new assertion pins it and stayed green when I reverted the other line |

---

## 6. Tests — I re-ran them, and I broke them myself

| What | Result | Who saw it |
|---|---|---|
| `npm run test:dom` | **DOM tests: 54 run, 0 not run, 0 failed**, exit 0 | me, in this worktree |
| `portal_correction_test.js` at HEAD | **93 passed, 0 failed** | me |
| Same test against a copy of the page with the one line reverted | **2 failed, 91 passed** — both new assertions failed, quoting `"✓ No held days. Every day this month is paid."`; the third (the amber case) stayed green | me |
| `check_app_integrity.py` | `1199 checks · OK - all consistent` (its doctype-shadowing check **skipped**: no bench) | me |
| `check_brand_spelling.py` | `OK - every screen says Alvora` | me |
| `check_api_paths.py` | `OK: every front-end API path resolves` | me |

How I proved failability without touching a source file: a script in the scratchpad called
`readPortalSource()`, swapped the new banner string for the old one in memory, wrote the result
to a temporary HTML file, and ran the test file against that path (the test already takes a page
path as `process.argv[2]`). Nothing in the repository was modified.

**Could these assertions ever have shown the behaviour?** Yes, and I checked the three ways they
could have been hollow:
- the fixture sets `hold_on: 1` with `held: 0`, which is the only state that reaches the changed
  branch (`acHeldOn`, `portal.js:6547`) — a fixture without `hold_on` would have rendered no
  banner at all and passed on an empty string;
- `window.acState.data` is replaced whole, so the held day painted by the block above does not
  leak in;
- `doc.querySelector(".ac-banner")` can only pick this banner: `grep -rn "ac-banner"` over
  `templates/includes/ess/` returns nothing, so there is no static banner markup, and the only
  other `.ac-banner` in the code (`portal.js:14518`) is drawn by the payslip panel, which this
  test never calls.

`EXPECTED_BROWSER_TESTS = 54` (`scripts/run_dom_tests.js:227`) is unchanged, which is right:
assertions were added to a file the runner already knew about.

---

## 7. The seven dimensions, against the code that was written

There is **no `00-impact-analysis.md`** for this slice, so there is no claim to compare against.
Everything below is my own reading of the diff.

| Dimension | Before → after | Finding |
|---|---|---|
| **Performance** | neutral | No new call, no new payload key. Two array reads and a string join inside a function that already ran on every paint. *Proven* from the diff. |
| **Security** | neutral | No new endpoint, no new field, nothing newly exposed. The interpolated `when` is a constant month name plus `d.year`, and the server makes `year` an integer with `cint` (`attendance_correction.py:543`), so no caller-supplied text reaches the HTML. The one escaped value in the function, `employee_name`, still goes through `gpEsc`. *Proven.* |
| **Reliability** | very slightly better | No new throw path. The new guard cannot fire (F4) but cannot hurt either. |
| **Scalability** | neutral | Nothing per-employee, per-day or per-row. |
| **Maintainability** | better, minus one | The comment explains *why* the old sentence was wrong, which is the kind of comment that stops the bug coming back — but it names the wrong module (F3). |
| **Data integrity** | neutral | Nothing stored, nothing cached, no transaction. |
| **Compliance / privacy** | **better** | The screen no longer makes a false statement to a person about their own pay. For a manager viewing a report, it no longer states a conclusion about another person's pay at all. Against `security-compliance-baseline.md` this is an accuracy improvement, not a new obligation; nothing in the diff touches retention, logging or export. **Unreviewable** against a compliance sub-analysis: the slice has no `01c` and no `02`, so there is no obligation list to discharge row by row. I am not writing one here. |

NFR budget (`nfr-budget.md`): nothing in this diff has a measurable budget. No new query, no new
payload, no render loop. *Reasoned, not measured.*

---

## 8. Process gaps (P3)

The slice folder holds `01-product-brief.md`, `01a-ux-opportunities.md` and `07-devops-inputs.md`
and nothing else. Missing: `00-impact-analysis.md`, `01b` design with the clickable prototype,
`01c` security and privacy requirements, `02-functional-spec.md`, `03-implementation-notes.md`,
`04-test-report.md`. The brief marks the slice **Tier 1**.

For *this* one string on *this* one screen I do not believe a written seven-dimension analysis
would have changed a character of the code, and I am not going to ask for paperwork for its own
sake. Two consequences are real, though:

1. With no `02` there are no ACs, so the requirement check in §5 had to be made against the
   brief — and that is how F1 surfaced.
2. With no `01b`, there is no approved wording or prototype for the new sentence. "Prototype
   parity" cannot be checked because there is no prototype. The words are the engineer's, and
   they are good words — but they are unapproved words on a pay-related screen. Surbhi should
   read the exact sentence before it ships: **"✓ No held days in December 2026."**

---

## 9. What to delete

- The `d.month && AC_MONTHS[...]` fallback (F4). It is unreachable.

Nothing else. No new DocType, no setting, no flag, no payload key, no abstraction, no new test
file — the engineer added assertions to the file that already covered this screen and left
`EXPECTED_BROWSER_TESTS` alone. On the cost ladder this is the "customisation of one existing
line" rung, and no cheaper rung existed: the sentence is in code, not configuration.

**Subtract pass on this review:** I cut two findings I had written — one about the banner having
no `role="status"` for a screen reader (pre-existing, and `acPaint` replaces the whole of
`#ac-body`, so no announcement happens either way), and one suggesting the clean banner name the
person for a manager (that would be adding words to fix nothing). Both were noise.

---

## 10. What was done well

- **The sentence was narrowed to what the data can support**, instead of widening the data to
  support the sentence. That instinct — say only what is on screen — is the right one for every
  pay-related string in this product, and it cost one line instead of a server change.
- **`totals.held` was deliberately not touched.** The tile's meaning is the month's count and
  changing the shared figure to fix one sentence would have broken the tile silently. The
  decision was made explicitly rather than by accident.
- **The test was proven able to fail, and the proof held up when I repeated it.** Both new
  assertions failed on the old line, quoting it, and the amber-case assertion stayed green —
  which is exactly the shape that catches a careless "fix" to the warning branch later.
- **The amber branch was left alone.** There, "Not paid until fixed" is true and is the point of
  the banner. Resisting a tidy-up of the neighbouring line is why this diff is 12 lines.

---

## 11. Confidence

**Proven** (I read the code, or ran the command and saw the output): everything in §3, §5, §6,
§7 and findings F1 to F4.

**Not checked:**
- The screen itself. I ran no browser and no bench. The banner is proven in JSDOM, not on a
  phone. *What I would need:* the local bench at `hrlocal-bench` with a company that has holding
  on and a person with zero held days this month.
- Production figures. The 456 days / 196 people / 92 November people numbers are the brief's,
  read by Surbhi on 11 December. I did not query any site, and I did not re-verify the "214
  November days" split.
- That every portal user is `en` (§2). Memory and the brief say so.
- `check_app_integrity.py`'s doctype-shadowing check — it skipped itself for want of a bench.

**Unreviewable:** the compliance axis, for want of `01c` and `02` (§7, §8).

**Assumption, marked:** `[ASSUMPTION]` that the engineer's account of Surbhi narrowing Part 0 is
accurate. If it is, F1 is a documentation fix. If it is not, F1 is a Block. I have ranked it P2
on the assumption that she did narrow it — that ranking is **provisional until she says**.

**The question that settles it, in one line:** *"Did you agree that Part 0 is only the wording
change for now, with the cross-month line to follow in this same slice?"*
