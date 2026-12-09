# Slice 100 — Product brief: download the Attendance report

**Date:** 8 Dec 2026 · **Author:** `hrms-product-manager` · **Risk tier:** **1** (a file of staff attendance leaves our controls; who may download it is a permission question). I went one tier up on purpose.
**Status:** recommendation for the brief gate. Surbhi decides.

**What I read.** The three slice documents (`00-idea.md`, `01a-ux-opportunities.md`, `07-devops-inputs.md` §1), `product-context.md`, the handoff contract, and two memory notes (DTC's own roles, the held feature). **I opened no code.** Every statement about code below is the UX or DevOps agent's reading, which I have not re-checked. **I could not run `git rev-list --left-right --count dev...origin/dev`** (no shell in this session). The idea file says the shared checkout is about 70 commits behind dev, so this brief cites function names only.

## Bad news first

1. **The promise "the file is the screen" is false today in 14 places** (UX scan §5). The slice is mostly about making it true, not about writing a file.
2. **A branch group-by on screen would be misleading.** Group by only rearranges the 50 rows on the page (AR2). "Ambala · 3 days" would be true of the page, not of Ambala.
3. **The manager's Held chip is not a report filter.** It is a to-do list for a manager's direct reports, and it ignores From, To, Person, Department and Branch. Central HR almost never sees it.
4. **A likely P1 bug sits next to this:** once HR picks a Branch or Department, that box vanishes and cannot be cleared (AR1). Code-read only, **not seen in a browser**.

## 1. Job to be done

*"As the HR person at month end, when I am checking who was short or held before I lock payroll, I want to download exactly the days I am looking at, so I can sort them by store in Excel and send each store head their own list."*

Persona: **HR Manager** (and System Manager). **CXO:** no change; they want one number, not a file. **Employee:** no change to their screen. Their record is the thing that ends up in a Downloads folder, so notice and retention are security questions (D7), not screens.

## 2. Current pain

No data. A story: DTC's HR clerk filters the team view to one branch, wants the month in Excel, and today has to copy rows by hand, or ask someone with Desk access. Two people at DTC (the Payroll team role) can already export Attendance from Desk (memory note, 7 Dec 2026, proven). That path ignores this page's flags, its filters and its branch rules. `baseline unknown — measure first`.

## 3. How others do it (whole products)

From UX scan §3. Search-result reading on 8 Dec 2026; no trial accounts. Darwinbox not found, BambooHR, Rippling, Workday not checked.

| Capability | Zoho People | Keka | greytHR | Frappe HR standard | Us |
|---|---|---|---|---|---|
| Export from the report | Yes, "..." menu; XLS, XLSX, CSV (read) | Yes, Excel or PDF after running with filters (read, summaries) | Yes, Excel on the muster (read, partly; "criteria shown in file" is `[recall — verify]`) | Desk Report View export, by role | None on this page |
| Filtered or everything | Filtered by default, tick-box widens | What was run | Filtered | By Desk filters | The screen, whole, no widening |
| Group by | Not stated | Not stated | On screen, not in file | Report View group-by | Person, Date today |
| Scheduled or emailed | Not stated | Yes (report builder) | Not stated | Auto Email Report | No |

**What we will deliberately NOT do that they do:** a "widen to everyone" tick-box, a column picker, a format menu, PDF, scheduled or emailed files. Each is either a way for the file to stop matching the screen, or a new place for personal data to leak. Fewer choices is what makes this easy to defend to a security reviewer, which is our sales gate.

## 3a. Three ways to solve it

| | What | Verdict |
|---|---|---|
| **Conventional** | Background job, `.xlsx`, saved as a File, emailed link | **No.** A saved File is public by default and nginx serves `/files/` with no login (DevOps OPS-5, P1). Four new moving parts. |
| **Better** | One call returns the file in the response, nothing stored, no queue, built from the same row list the screen uses, on the pattern of `export_cycle_kpis_csv` | **Recommended.** Rung 4 (new code, one endpoint). |
| **Reimagined** | Answer the questions the file exists for on screen: "held days by branch", "short days by store" as a small aggregate table | Not now. It is the real fix for the analytics gap, and it is bigger. Noted so the file is seen as a stopgap, not the destination. |

**Could we not build it?** Partly. Desk Report View already exports Attendance for some roles (rung 1). **Rejected for this ask**, not for all time: it is Desk, not the portal, and it cannot carry this page's flags, its filters or the "as on screen" promise. **Not checked:** whether Desk's export honours a store HR person's branch limits.

## 4. Thin slice — my answer to "which of three belong here?"

**The export is the slice.** The other two wait, for reasons that are not about effort.

| Ask | Recommendation | Why |
|---|---|---|
| **Export** | **In.** HR Manager and System Manager only | The only genuinely new capability. |
| **Fix AR1** (a chosen Branch or Department cannot be cleared) | **In. Needed before it can ship** | The file is made by filters; one the person cannot see or clear is a trap. |
| **Held filter** | **Later (slice 101).** The file's Status column already carries "Held", so HR filters it in Excel today | It needs D2 (what "held filter" means for HR), a server change and its own tests. The manager's chip must not be widened. |
| **Branch group-by** | **Later (slice 101), together with true whole-set grouping on screen** | On screen it is page-only (AR2). In the file it is "sort by the Branch column", one Excel click. Branch already exists as a **filter**, which is what a per-store file needs. |
| "On this page" wording on group headings | **In** (wording, Tier 3) | Stops "3 days" on screen against 11 in the file. |

If Surbhi wants all three now, the cost is small in code but D2 is a decision she must make first. I still recommend splitting: the export can ship without her answering D2.

**Not doing:** download for line managers, scheduled or emailed files, a column picker, PDF, a tab per group, section rows or subtotals, a download-history screen, whole-set grouping on screen.

## 5. The conflict between the agents: CSV or Excel

**Recommendation: CSV with a UTF-8 BOM (the 3-byte mark that makes Excel read Hindi and Punjabi correctly). `.xlsx` only if Surbhi says she needs it.** DevOps is right on cost. UX is right on the problem but the BOM removes it.

| | CSV + BOM | `.xlsx` via `make_xlsx` |
|---|---|---|
| Hindi, Punjabi names in Excel | Fine with BOM. UX's objection was that no export here writes one. That is a 3-byte fix, not a reason to change format | Fine |
| Memory per row (DevOps estimate, **not measured**) | about 100-150 B file, 1-2 KB working | 5-15 KB per row; at 46,000 rows 230-700 MB in one request, no container memory limit |
| Request limit (dies silently at 120 s) | Comfortable | The main thing that would push us to a background job and a stored file, which is the P1 trap |
| "How this file was made" second sheet | **We lose it** | Yes |
| Opens in Excel by double-click | Yes | Yes |
| Imported by payroll (DTC runs payroll in Excel) | Yes | Yes |

**What we give up, plainly:** the second sheet explaining filters, "as at" time and "Active only". I replace it with three cheaper things: the **file name** carries period, branch and a timestamp (`attendance_2026-11-01_to_2026-11-30_Ambala_2026-12-08-1142.csv`), the **screen** says "Active employees only" beside the count, and the **log line** records every filter. **Trigger to switch to `.xlsx`:** DevOps' timing run (OPS-8) shows `.xlsx` at the cap stays under about 100 MB and 30 s, **and** Surbhi wants the second sheet. Then it is a swap, not a rebuild.

Both CSV guards are required: formula-injection (`=`, `+`, `-`, `@`) and the BOM.

## 6. The promise problem

Her words: "as per the currently applied filters and group by."

**What the slice must guarantee (version one):**
1. **Every row the filters match, never clipped.** The button says how many ("Download 1,243 days"). If the range is too big, the button says why in words ("That is 140 days. Pick 92 or fewer to download.") and does not produce a short file. The 2,000-row clip in `team_days` must never reach the file.
2. **Button count = rows in file = pager total**, for every combination of filter, chip and group by (acceptance test, including "Absent 12 downloads 12" and a result over 2,000).
3. **One list, cut two ways:** the screen's page and the file come from the same row-building function, so they cannot drift.
4. **Built fresh at the click**, from the screen's chosen filters, not from a stale copy.
5. **Group by is honoured as sort order** (group column first, then Person, then Date). One flat table, one header row.
6. **A Branch or Department choice can always be seen and cleared** (AR1).
7. **Scope is the server's:** a store HR person gets only their branches and no person without a branch; a System Manager's file labels "No branch set"; a caller outside the rule gets a refusal at the endpoint, not only a hidden button.
8. **Nothing but attendance facts:** no pay, leave type, reason, GPS or photo. No per-person totals or rankings.
9. **Never written to disk. Every download logged**, with no names in the log line.

**What we openly do NOT guarantee in version one:**
- A leaver is missing (the page is Active only). Said on screen.
- Branch is the person's branch **today**, not on the day.
- The file is a snapshot; a punch arriving later is not in it.
- No provenance sheet (CSV).
- The manager's Held to-do view and "Fix for several people" have **no** Download. They are action lists, not the report.
- On-screen group headings count the page, not the whole set, and say so.
- What happens to the file after it is downloaded.
- It will not equal Frappe's Monthly Attendance Sheet (different scope and the Active-only rule). Expect a question about it.

## 7. Kano class and demand

- **Export: Must-be, proxy.** Zoho, Keka and greytHR all ship an export (read, 8 Dec 2026). Its absence in the complaints or lost deals: **not seen**. Demand evidence is two messages from Surbhi on 8 Dec; I do not know who raised it. **No survey. Do not call it Must-be with confidence.** A proxy.
- **Held filter: Performance for HR, proxy.** No competitor has our "Held" status (not checked beyond the three). HR needs it before payroll, which is why it matters here and not elsewhere.
- **Branch group-by: Indifferent to Performance, proxy.** Branch filter exists already; greytHR groups by location on screen (read, summary).
- **Evidence that would change it:** DTC HR saying whether they do this by hand today and how often; the first month of the download log. DTC is the real customer; Minda and Grace are also tenants; none has been asked. `Evidence required`.

## 8. Persona enhancements through the portal

| Persona | How the portal helps | In this slice? | Why |
|---|---|---|---|
| **HR Manager, single company** | Download the filtered days | **Yes** | The ask |
| **HR Manager, multi-company** | Same, with a **Company** column (always present, so the file's shape never changes), and the file name says which | **Yes** | Cheap, avoids two entities mixed up |
| **Store / location HR** | Same button, narrower file by the server's branch limits | **Yes**, free | No extra work |
| **System Manager** | Widest file, "No branch set" labelled | **Yes** | Her ask |
| **CXO** | None. Wants one number, not a file | No | product-context §2 |
| **Line manager** | Nothing asked. Download deliberately not given | **No** | A manager's phone and 18 people is its own privacy question. Later only if asked |
| **Employee, frontline** | Nothing changes | **No** | One-way rule: no manager convenience bought from the employee |

## 9. The WOW

On the Attendance page, HR picks November and Ambala. At the right end of the chips row, a quiet outline button reads **"Download 412 days"**. One click: the file opens in Excel, Hindi and Punjabi names read correctly, there is one header row, a Branch column, a **Status column where "Held" can be filtered**, and 412 rows. The screen's pager said 412. Under the button, one line: *"Holds attendance for 363 people. Downloads are logged. Share it only with people who need it."*
The moment HR remembers: *the number on the button was the number of rows.* Every other tool they have used makes them check.

## 10. Run side, success measures

**Run (DevOps §1):** no new container, storage or dependency. CPU for a few seconds per export on 4 x 2 gunicorn. **Recommendations I carry forward:** cap the date range (DevOps suggests 92 days; **the number is Surbhi's**), rate-limit per user, never store the file, log every export, **time `team_days` at about 15,000 and 45,000 rows before the cap is fixed** (OPS-8). No nginx or compose change should be part of this slice.

| Measure | Type | Baseline | Target | How |
|---|---|---|---|---|
| Rows in file differ from button count | Quality | Unknown | **0**, every combination tested | Acceptance test; plus the log records both numbers |
| HR users who download in month 1, and again in month 2 | Adoption, leading | 0 | Most active HR logins at DTC download twice | The export log |
| Time for HR to produce a per-store list at month end | Efficiency, lagging | Unknown; ask DTC HR | Minutes, by their own word | One question to DTC HR before and after |
| Support questions "file does not match screen" | Quality, lagging | 0 | 0 | YouTrack |

## 11. Thriving-workplace lens

- **Engagement:** no effect on employees. For HR, a month-end chore gets shorter.
- **Collaboration:** HR can send a store head their own list; that is the use.
- **Inclusiveness:** Hindi and Punjabi names must read correctly in the file (BOM). Button and notes translate through `drT`; machine-drafted strings flagged for native review. A phone-only HR person gets a CSV they may not be able to open (D7).
- **Transparency:** attendance facts only, never reasons. The employee's record goes where we cannot follow, so downloads are logged and the note says so. No per-person totals, no ranking: a file sorted by group, person and date, not by "worst".

## 12. Regulatory read ⚠ COMPLIANCE (I am not a lawyer)

1. **Regime:** DPDP Act 2023 and Rules 2025 (personal data leaves a controlled system); counsel's standing rule "log every export". CERT-In logging duty.
2. **Whose obligation:** the customer's, as employer. **[ASSUMPTION]** we are the processor; counsel to confirm. A feature that gives HR a logged, scoped download helps them more than the Desk export they have today, which our log does not see.
3. **New:** the first time a portal user can take bulk attendance, up to about 500 people for up to 92 days, out of our controls. New visibility: Employee ID in the file (D6).
4. **Honest downside:** "Any HR login can download everyone's attendance." We defend it with: role limit, store-branch limits, a log, nothing stored, a plain note. **Owner: `hrms-security-privacy-engineer`, then counsel.** Blocks: the spec's retention and notice lines.

## 13. Persona scenarios

**Cross-functional impact**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| HR compares the file with Frappe's Monthly Attendance Sheet and the totals differ (Active only, scope) | HR | Trust in the file drops; M | **In**: "Active employees only" on screen; expect the question |
| A leaver, a transfer or a manager change mid-month: leaver absent, transferred person's old days under the new branch | HR, payroll clerk | A wrong store list; M | **In**: say it, do not fix (listed in section 6) |
| Held days in the file, with the company's hold switch later turned off (held days stay Held) | HR | "Held" read as a pay cut; M | **In**: status word only, no money. "Held is not a pay cut" |
| Two doors to the same data: Desk export (DTC Payroll team, 2 accounts, not logged by us) and the new portal button | Security | One logged, one not; M | **Ask**: leave Desk as is (her 7 Dec decision), or revisit |
| A punch arrives after the file is built | HR | Snapshot is stale; S | **In**: timestamp in the file name |
| Branch with no people, or hold switch off | HR | A zero-row file | **In**: button disabled, "Nothing to download" |

**Persona usage bias**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| Seven stores means seven downloads in a row; a limit of 5 in 10 minutes blocks the real job | HR (bulk) | Locked out at month end; **M** | **Ask**: the rate number (suggest 10 in 10 minutes) |
| HR opens the CSV, saves as `.xlsx`, emails it on WhatsApp | HR | File outside our controls; L | **Accept**; the note and the log are what we can do. ⚠ |
| One HR person who is also the accountant asks for a full quarter | HR | Request refused at the cap | **In**: refusal in words; four downloads |
| HR on a phone with no spreadsheet app | HR | Useless file, and a copy on a shared handset; M | **Ask** (D7) |
| CXO or System Manager looks once a month | CXO | Downloads the widest file | **In**, logged |
| Hindi-first HR reads English column headings | HR | S | **Out**: headers stay English; names are right |
| Double-click or click while loading | Anyone | Two files, wrong count; S | **In**: disable while running; count from the same call |

**Persona psychology**

| Scenario | Persona | Effect, size | Call |
|---|---|---|---|
| Employee learns their attendance sits in spreadsheets on HR laptops | Employee | Feels watched; M | **Ask** security: a line in the notice |
| A store head gets a list with "Held" or "No clock-out" and reads it as blame | Manager, employee | Pressure on people who may only have missed a scan; M | **In**: the screen's neutral words, no totals, no ranking, no colour |
| HR fears being blamed for a leak | HR | Avoidance or quiet workarounds (screenshots, Desk); M | **In**: say "downloads are logged", plainly |
| The file taken as the legal register | HR | Disputes over a snapshot; M | **Accept**: file name carries the time |
| Gaming: filter, download, edit, forward as "the record" | HR | Cannot prevent; S | **Accept** |

## 14. The UX scan's decisions D1-D7

| ID | My recommendation | Goes to Surbhi |
|---|---|---|
| D1 format | **CSV + BOM** (**differs from UX**, section 5) | Yes, decides |
| D2 held filter | UX's version (read-only report filter for HR; manager's chip unchanged), **in slice 101** | Untouched in this slice |
| D3 shape | Agree: flat, sorted, no tabs, no section rows | Confirm |
| D4 group by | Agree: wording "on this page" now, true grouping with 101 | Confirm |
| D5 who | **Differs from UX.** HR Manager and System Manager, by role, **plus** the server's scope, because it is a Tier 1 widening and those are her words. UX wants the existing "may submit an Attendance Request" permission instead, which also fits DTC's own roles (HR User, Data Officer, Payroll team) that I have not checked | **Yes, untouched.** Needs security's view |
| D6 Employee ID, Company | Yes to both; Company always present | Confirm |
| D7 compliance (phone, durable log row, retention line) | **No recommendation.** Not mine to decide | **Yes, untouched**, security then counsel |

## 15. Does the P1 bug (AR1) block the slice?

**It blocks shipping, not the brief.** It is in the slice as the first task, because without it the file is made by a filter nobody can see or clear. **Run it in a browser first.** If it is not real, drop it and say so. It exists today, independently of the export; if it is real, it is worth a YouTrack ticket now.

## 16. Subtract pass

Removed from the three asks: branch group-by and the held filter (to 101); from UX: the provenance sheet (cost of CSV), conditional Company column (always present), Download on the manager's views. Removed nothing from the 14-place list. Kept the date cap, rate limit and log line, each guarding a failure I can name.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | CSV + BOM, or `.xlsx`? | Surbhi | Design, spec |
| 2 | Export alone in 100, held filter and branch group-by in 101? | Surbhi | Slice scope |
| 3 | Who gets the button: HR Manager + System Manager only, or anyone with the Attendance Request permission? Do DTC's own roles need it? | Surbhi, security | Spec permission matrix |
| 4 | Date cap number (92 days?) and rate limit (5 or 10 in 10 minutes?) | Surbhi, after DevOps timing run | Spec |
| 5 | D7: phone visibility, durable log row, retention and notice line | Security, counsel | Spec |
| 6 | Does DTC HR do this by hand today, and how often? | Surbhi, to DTC HR | Success baseline |

## Assumptions

- `[ASSUMPTION]` UX and DevOps code readings are correct; I re-checked none.
- `[ASSUMPTION]` Held days come back in `team_days` with status "Held", so the Status column suffices for v1. The analyst must confirm, including that held rows are submitted.
- `[ASSUMPTION]` Estimates of 5,000 rows a fortnight and 46,000 at 92 days are arithmetic from "363 people", not DTC data.
- `[ASSUMPTION]` We are the data processor, not the fiduciary.
- `[ASSUMPTION]` The `.xlsx` memory figure is an estimate and may be too high.

## Kill criteria

Stop and rethink if: (1) DevOps' timing shows even a CSV at the cap takes over 30 s on a seeded DTC-size site, so we shrink the cap, we do **not** build a queue and stored file; (2) security says a bulk download cannot ship without a retention mechanism we do not have; (3) any test finds the button count and file rows disagree and the cause is not one function; (4) four weeks after release no HR user has downloaded twice, which tells us the export was Indifferent; (5) a single downloaded file appears at a URL, or a download is missing from the log.
