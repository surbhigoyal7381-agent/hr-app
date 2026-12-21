# ALV-729 - PM final review (post-release)

**This review ran after the release.** The code (afb28a20) went live on production in main 2012118b on 20 Dec 2026, before this review. So the verdict cannot gate the release. It lists what to watch and fix next.

Read: docs 03, 05, 06 in this folder; code in this worktree (`data_review.py`, `hr_api.py`, `portal.js`, tests by grep). No brief or spec exists, so I judged it against Surbhi's six decisions. I ran no tests. Labels: proven (read in code or docs), inferred, not checked.

## 1. Persona needs

| Persona | Need | Status | Evidence |
|---|---|---|---|
| System Manager | Opens the page, sees counts, confirms items | **met** (proven in code; DTC row set by hand 20 Dec, per brief) | DocType JSON write right, `may_open_data_review` (`data_review.py:89`) |
| System Manager | Gets the morning email | **partly met** | Goes to every System Manager (`_system_managers`, `:967`). On DTC and Grace that may be an unwatched login (inferred) |
| HR Manager | Cannot open page or confirm, no menu entry | **met** | Server refuses with SEC-7 log; menu rule in both frames (05 persona matrix, proven) |
| HR Manager | Still knows a figure is incomplete | **met** | One yes/no line, no count, no button (`hr_api.py:962`, `portal.js:18118`; tests exist, not run) |
| HR Manager | Can fix what they find | **not met, by decision** | Only a System Manager can clear doubtful days |
| CXO | Sees the same lines as a System Manager | **inferred met** | Only if the CXO holds System Manager. CXO has no rule of its own in 03 or 05; **not checked** |
| Employee | Never sees it | **met** | Menu hidden, server refuses (proven) |

## 2. Spec followed

| Decision | Followed? | Note |
|---|---|---|
| 1 Hide from HR in four places, no setting, nothing deleted | **Yes** (proven, 05 acceptance table) | |
| 2 Option B: write in DocType JSON, no code bypass | **Yes** | No new `ignore_permissions` (proven in 05/06) |
| 3 One warning line, exact words, no count or button | **Yes** | Wording matches 03 line 55 |
| 4 HR Desk access unchanged | **Yes** | HR keeps read and write in Desk |
| 5 DTC custom rule gets write | **Yes** (proven: production read on 20 Dec 2026 shows System Manager read 1 / write 1; HR Manager, HR User and Payroll team rows unchanged) | |
| 6 Grace: nobody for now | **Accepted gap**, not re-proposed | |

Built but not specced: the Desk refusal text change (m1). Small, in line with decision 1. No difference needs her approval.

## 3. Scenarios not covered

**Cross-functional impact**
- HR's old bell alerts stay in HR's bell and link to Desk records HR can still open. Small, fades with time. Accept. (proven, 03)
- HR can still reach and read the records in Desk and in `/api/resource`. The menu ban is a menu ban, not a data ban. Her call; say so when explaining "removed from HR". Accept. (proven)
- A leaver who held System Manager, or a manager who changes, silently removes the only person who gets the alert and can confirm. Nothing warns. Log a ticket. (inferred)
- Payroll and attendance figures leave out doubtful days. If no System Manager acts, HR's figures stay "left out" and held days stay held (inferred). Medium. Log a ticket.

**Persona usage bias**
- **aahr:** 3 System Managers, 2 real people, 3 HR Managers (proven by her 19 Dec read). The alert works. HR must now ask them in person, and nothing in the product tells HR who. Fix: name the System Manager in the warning line, or accept.
- **DTC:** one HR person is the only real System Manager. One person on leave halts all confirmations for 8 HR Managers. High chance of backlog. (inferred)
- **Grace:** nobody sees the page, so doubtful days pile up unseen. Accepted gap. HR there still sees the warning line but cannot act on it.
- The line says "until a System Manager checks them" but does not say who that is. Most HR users do not know the role name. Medium. Log a ticket.

**Persona psychology**
- HR may feel something was taken away without a reason, and may think the figures are being hidden from them. The warning line helps, since it admits a gap. Add one sentence of explanation in the release note. (inferred)
- A System Manager from Alvora staff or an admin login who confirms days they cannot judge could mark data "fine" without knowing the shop floor. The risk is rubber-stamping. Medium. (inferred)
- The one HR person on DTC who holds System Manager now carries sole blame for any wrong confirmation. Mention to the customer. (inferred)

## 4. Verdict

**Ready with listed gaps.** The gate and the persona rules are right and match her decisions. Real people can act on aahr and DTC. Grace is an accepted gap.

Recommendations (you decide):
1. Ticket: name the System Manager in the HR warning line, or add one sentence on who to ask.
2. Ticket: warn when a tenant has no enabled System Manager with a real mailbox. The log line does not fire today for an unwatched login (06 finding 1).
3. Add a line on this to DTC's and aahr's release notes: who now confirms, and that HR still reads records in Desk.
4. Open item from 05: the CXO case (not checked). Custom DocPerm rows on aahr and Grace: none on this DocType (proven, production read 19 Dec 2026).

## Open questions
- Does a CXO hold System Manager on each tenant? Owner: Surbhi. Blocks: whether leaders see "Needs review" lines.
- Who covers DTC's single System Manager when absent? Owner: Surbhi. Blocks: any backlog guarantee.

## Assumptions
- ~~[ASSUMPTION] The DTC write change on 20 Dec was done as stated.~~ Checked on production 20 Dec 2026, see decision 5.
- [ASSUMPTION] Python tests pass as 03 reports; I did not run them.

## Subtract pass
Removed a repeat of the security review's endpoint table. Nothing else.

## What Surbhi decided, 20 Dec 2026
"Yes to all recommendations":
1. Name the System Manager in HR's warning line: **ALV-741** (not built).
2. Warn when a site has no real System Manager: **ALV-742** (not built).
3. Release note for DTC and aahr: `08-release-note-dtc-aahr.md` in this folder.
