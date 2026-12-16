# 176 Goal check-ins: a recurring conversation. Product brief

**Mode:** slice. **Date:** 13 Dec 2026. **Author:** PM agent. **Status:** for Surbhi to approve, change or drop.
**Risk tier (usage-discipline.md): Tier 1.** The slice fixes who can read personal performance notes (ALV-663) and adds a second person's words to them. When unsure, go one up.
**Read this session:** shared checkout, branch `slice/alv-659-change-emi`. I could not run `git` (no shell), so I could **not** run the `dev...origin/dev` count. The UX scan read `origin/dev` at `7d31e061a` and DevOps read `dev` at `d009a17a6`. **Treat "not built" claims below as true for those two SHAs only.** Files read: `goal_check_in.json`, `goals_api.py` 1094-1170, `alvoraa_goals/hooks.py`, `hr_api.py` 3386-3508, `held_day.py`, the 097 brief, the UX scan, DevOps §1.

## 1. Job to be done

> "Every week I tell my manager how my goals are going, and I see that someone read it and answered."

- **Main persona: the employee** (frontline, on a phone). Second: **the line manager** (DTC store manager, 12 to 18 reports, on a phone).
- **HR Manager:** picks the rhythm once for the company, then reads who is waiting. **CXO:** nothing new in this slice (see §5).
- Nobody is made worse off. The employee's note was already visible to the manager and HR. The change is that it now gets an answer.

**Pain today (read in code, not run):** the check-in is a one-way note. There is no reply, no rhythm, and no screen shows past notes. The percent and outlook are lost on save (ALV-662). In a story: Asha writes "stock count blocked, no scanner". Nobody answers. Next month she writes nothing.

## 2. Bad news first

1. **ALV-663 is a privacy hole.** The Goal Check-In DocType gives the Employee role read, write and create, with no rule limiting rows to your own. `alvoraa_goals/hooks.py` has rules for Individual Goal, KPI and others, **none for Goal Check-In** (read). Inferred from config, not run: any employee can read and edit everyone's notes. **It is fixed first, before replies ship.**
2. **ALV-662:** the code writes `completion_pct` and `trajectory`, and the DocType has neither column. `get_checkins` also asks for them. Whether history throws or goes blank is **not run**. One read-only call settles it.
3. **No screen shows history.** The call exists; nothing uses it.

## 3. Competitors (whole product)

All "read" rows are from the UX scan, 13 Dec 2026, vendor help pages (marketing as much as documentation). I did not re-check them.

| Capability | 15Five | Lattice | Keka | SAP SuccessFactors | Us today |
|---|---|---|---|---|---|
| Employee writes a regular update | Weekly check-in | Talking points | 1:1 notes | Activities tied to goals | One-way note, no rhythm |
| Manager replies | Yes, plus flag | Shared agenda | Yes | Yes | **No** |
| Rhythm and nudge | Weekly | Weekly most common | Admin can prompt managers | Not found | **None** |
| History kept | Yes | Carried forward | Feeds appraisal summary | "Save and Finish" freezes it | **Stored, not shown** |
| Manager completion visible | Not found | Not found | Yes, by department | Not found | None |

Frappe HRMS standard: `[recall — verify]` no recurring check-in. Zoho, Darwinbox, Workday, Culture Amp: not checked.

**What we will NOT do, though they do:** meetings, calendar and agenda; AI notes or summaries; reactions and praise; mood or "how are you feeling" questions; manager leaderboards; manager-only private notes. Reason: our user needs a note and an answer, not a meeting tool. Mood questions and rankings are on our refusal list.

## 4. Three ways, and the smaller move

| | What | Verdict |
|---|---|---|
| Conventional | A new 1:1 meeting module (agenda, scheduling, notes) | Rejected. A new surface for one outcome |
| Better | One new "Check-in" parent DocType, one per person per period, a line per goal | Rejected for now. New DocType, new permission surface, migration of rows. The cheaper rung below meets the need |
| **Reimagined, proposed** | Keep the existing per-goal row. Add the missing columns and a reply. **One form** lists the person's goals; they write a line on the ones that moved; each line saves as a row. "Due" is judged **per person, once** | **Recommended.** Rung 3 (customisation) |
| Could we not build it? | Only fix ALV-662 and show history | Fixes the bug, but leaves the loop open (no reply, no rhythm). It does not meet her ask |

**Answer to DevOps (per goal or per person):** rows stay per goal, but a person is **due once**, not once per goal, and only goals they write on create rows. A person with 8 goals who writes on 2 makes 2 rows, not 8. That keeps weekly volume near 1,000 rows for 500 people `[ASSUMPTION: about 2 lines each; measure first]`.

## 5. The rung, and what we reuse

**Rung 3, customisation.** Rejected below it: nothing in Frappe HR ships a recurring check-in (`[recall — verify]`). Rejected above it: a new DocType buys nothing the existing row cannot hold.

| Piece | How | Existing thing reused |
|---|---|---|
| Fix columns | Add `completion_pct`, `trajectory` to the DocType (ALV-662) | `goal_check_in.json` |
| Reply | Three fields on the same row: reply text, who replied, when. **One reply per check-in**, no thread | Same row |
| Frequency, **per Company** | One Custom Field on **Company**: Weekly / Monthly / Quarterly. Default **Monthly** | Same pattern as the held-day switch (`held_day.py:25-40`, a Custom Field on Company, read with `get_cached_value`) |
| Reminder | Bell only, once per due date, a record of who was reminded, in the existing daily scheduler | `scheduler_events["daily"]` |
| Row privacy (ALV-663) | A permission rule for Goal Check-In: owner, their `reports_to` manager, HR | Pattern in `hooks.py` for Individual Goal |
| Link to role | The form shows each goal's KRA name beside it (`Individual Goal.kra` exists) | 097a "My role" |

**Why per Company, not `ALLOWED_ORG_SETTINGS`:** that mechanism stores a site-wide default (`frappe.db.set_default`, `hr_api.py:3503`). Her ask is per company. Whether DTC or PPJ hold more than one Company **I did not check on live data**. The held-day slice was built per Company because multi-company sites were expected (085 spec, "Multi-company site: switch is per company"). A Company field costs the same as a site default, so I recommend it without waiting for the check.

**HR sets it where?** The held-day switch has a Company card in the portal (085 design). Proposal: one extra line on that same card. **Not a new settings page.**

## 6. Kano class and demand

- **Class: Performance (O), proxy.** Basis: all four vendors I read ship a regular check-in with a reply, and buyers compare on it. Not Must-be: no complaint or lost deal is on record that I can name. `[proxy]`
- **Demand: seen, one source.** Surbhi, 13 Dec 2026, plus her earlier video request. No customer quote, no survey. **Evidence required:** two DTC store managers and two employees say whether they would use it (see Open questions).
- What would change it: managers saying they would never reply on a phone makes it Indifferent for them.

## 7. Persona enhancements through the portal

| Persona | Idea | In this slice? | Why |
|---|---|---|---|
| Employee | One "Check in" form with a line per goal, past notes and replies shown under each goal | **In** | The core loop |
| Employee | Hindi strings, checked at +30% length | In (wording only) | Cheap; but **nobody has Hindi set** today (ALV-462), so it reaches nobody yet |
| Frontline employee | A "Check in" button with a word, in the Needs-you strip when due | **In** | Without it the rhythm has no door |
| Line manager | "Waiting for your reply" exception list, oldest first; reply with one box, or one tap "Seen" | **In** | Without it there is no loop |
| Line manager | A running 1:1 agenda | No | A meetings product. Not asked for |
| HR Manager | Pick the rhythm (per Company); read one person's history on request | **In** | Her ask. HR reading is logged |
| HR Manager | Counts per branch of who has not checked in or been answered | **Later** | Not needed to prove the loop; small groups need hiding (min-n). Separate slice |
| CXO | One "answered within 7 days" number | **Later** | The user did not ask; unproven demand |
| Appraisal | Check-ins listed read-only under each goal at review time | **Later (its own slice)** | See Open question 3 |
| My role and development goals | Link both ways | **Later**, except the KRA name on the form | The video shows the chain; building the links is its own slice |

## 8. The WOW

**Screen:** employee Home, after the manager answers. Under Asha's note on "Stock count":

> "Stock count: blocked, no scanner." (Fri 5 Dec)
> **Ravi, your manager, replied Mon 8 Dec: "Scanner arrives Wed. Seen."**

On the manager's phone, the same moment from the other side: "**4 check-ins waiting for you.** Oldest: Asha, 6 days." **Reason for choosing it:** the first time someone's note gets an answer is when they stop thinking it goes nowhere. It needs only the reply field and one screen, so it fits this slice.

## 9. Thin slice

| Pile | Items |
|---|---|
| **Needed to validate now** | ALV-663 permission rule; ALV-662 columns; one check-in form (a line per goal, KRA name shown); history under each goal; manager reply (text or "Seen"); Company rhythm field; one bell reminder per due date; "waiting for you" list |
| **Needed before it ships** | Reminder to the manager when a reply is 7 days late (bell, once); HR read of one history is logged; retention rule traced (performance data: employment plus 6 months, memory note, not re-read in full); test on a fresh site and a migrate dry run |
| **Worth doing later** | HR counts per branch; CXO figure; appraisal list; development-goal links; 1:1 agenda |
| **Not doing** | Email as the reminder; editing or deleting a sent check-in (add a new one instead); skip-level reading; threads; templates; attachments; AI of any kind; streaks and rankings; per-person frequency; private manager notes |

**Out of scope:** the daily `send_progress_reminders` (it emails every day and keeps no record; I flag it, I do not touch it).

## 10. Persona scenarios

**Cross-functional impact**

| Scenario | Persona | Likely effect, size | Call |
|---|---|---|---|
| Employee transfers to a new manager mid-cycle. Old replies stay; the new manager sees history | Employee, manager | Medium. Today `get_checkins` uses `reports_to`; goal code elsewhere uses the effective manager. A gap if they differ | Ask (Q4) |
| Manager leaves; reports have no manager | Employee | Medium. Check-ins pile up unanswered; the 7-day nudge goes nowhere | In: nudge goes to HR when no manager is set |
| Employee leaves | HR | Low. History kept for employment plus 6 months, then retention applies | In (trace) |
| Goal cancelled or completed after a check-in | Employee | Low. Cancelled goals are refused; keep that | In |
| Company changes its rhythm (monthly to weekly) | HR, employee | Medium. Next due date is recomputed from the last check-in, so nobody is suddenly overdue | In |
| Check-in changes the goal's percent and outlook (already so) | Appraisal | Medium. The tree now shows a figure with a note behind it. **It sets no rating and no pay** | In |
| Payroll, leave, attendance | HR | None. No link | Confirmed not touched |
| Reports, exports | HR | Low. Goal Check-In appears in Desk lists; the new rule must cover Desk and API too | In |

**Persona usage bias**

| Scenario | Persona | Effect | Call |
|---|---|---|---|
| Manager with 18 reports taps "Seen" on all | Store manager | High. It becomes a rubber stamp. The employee sees only "Seen", so it is honest, not hidden | In. Label stays "Seen" and is never counted as a "real" reply |
| Employee writes "ok" every week | Frontline | Medium. Note is required, so a one-word note passes | Accept. Do not police length |
| Never opens Desk, only phone | All | High. The whole flow is the portal | In |
| Hindi-first user | Frontline | Medium. Nobody has Hindi set today | Ask (ALV-462 decision) |
| HR works in bulk | HR | Low. No bulk action here | Out |
| CXO looks once a month | CXO | Nothing to see | Out, by design |
| Employee with 8 goals writes on 1 | Employee | Fine. One line is enough to count as "checked in" | In |

**Persona psychology**

| Scenario | Persona | Effect | Call |
|---|---|---|---|
| "Overdue" in red feels like blame | Employee | High. Nagging is a refused pattern | In: plain "Due" and one bell. No red, no streak, no count shown to others |
| "Unlikely to Succeed" reads as a confession | Employee | High. An employee may avoid honesty. UX scan CI6: two names for one idea | In: use one name, "Needs help" vs "On track" `[ASSUMPTION wording]`. Ask to confirm |
| Manager reads the note as a performance record | Employee | High. People write less when watched | Ask Q1. Notes are readable only by self, manager, HR. Written on the form so it is not a surprise |
| A reply that is a rebuke in front of an employee | Employee | Medium. Cannot be taken back (no edit) | Accept. Manager sees a "this is sent now" confirm |
| HR reading an employee's notes | Employee | Medium. Trust | In: every HR read logged, and the employee told on the form |
| Gaming: all "On track" to avoid attention | Employee | Medium | Accept. Evidence, not a score |

## 11. Thriving-workplace lens

- **Engagement:** yes. A reply is recognition and momentum.
- **Collaboration:** yes. The blocker is visible to the person who can remove it.
- **Inclusiveness:** risk. Phone-first, one tap, short form help the shift worker. Contract staff without goals are left out. Hindi reaches nobody until ALV-462 is decided.
- **Transparency:** limited and safe. Only self, manager and HR read; nothing is aggregated or ranked; no sensitive attribute inferred.

## 12. Regulatory read (not a lawyer)

1. **Regime:** DPDP (personal data about performance); employment retention. No AI, no emotion analysis.
2. **Whose duty:** the employer's. HR reads are logged and retention is enforced, which helps our customer meet theirs.
3. **New:** a manager's written comments about a person; HR visibility of both. Both are compliance events for the security engineer.
4. **Honest downside:** if the notes are later used in a disciplinary case, counsel's view is needed. `⚠ COMPLIANCE:` owner Surbhi; it blocks only that later use, not this slice.

## 13. Success criteria

| Measure | Baseline | Target | How |
|---|---|---|---|
| Employees with a check-in in a due period (adoption) | Unknown, measure first | Set after the first cycle | Count of persons with a row in the period |
| Check-ins answered within 7 days (quality) | 0, no reply exists | Set after the first cycle | Reply date minus check-in date |
| Notes lost on save (ALV-662) | Unknown | 0 | Test on `completion_pct` and `trajectory` |
| Reads of another person's check-in by a plain employee (ALV-663) | Inferred: possible | 0 | A permission test that must fail first |

Page views and logins are not measures.

## 14. Risks

- **10x data:** one joined, paged query per screen; same query count for 20 or 1,000 (DevOps OPS-5). Index only after a measured miss.
- **Bad data:** a goal with no manager; handled above.
- **Wrong config:** an HR person sets Weekly for 500 people and floods bells. Default Monthly, and the setting shows "Next due 3 Jan, 214 people".
- **Migration:** adds columns only; dry run first.
- **Support tickets:** "why did I not get a reminder" (demo scheduler is off by decision; email is muted on some tenants, so bell only).
- **Cheapest way to find out first:** one read-only call to see whether `get_checkins` throws; show the form to two DTC store managers.

## 15. Flowchart in plain words (functional scenarios only)

**A worked example first.** DTC runs Monthly. On 1 Jan Asha, a store assistant, gets a bell: "Your monthly check-in is due." She opens it on her phone and sees her goals. She writes one line on "Stock count" and says "Needs help". Ravi, her manager, sees "1 waiting". He answers "Scanner arrives Wed." Asha sees it on her goal.

```
HR chooses Weekly, Monthly or Quarterly for the company
        |
   Is a rhythm chosen?
     No  -> Monthly is used.
     Yes -> that one is used.
        |
The due day arrives for a person
        |
   Does the person work in a company with goals, and have at least one open goal?
     No  -> Nothing is sent. Nobody is marked as late.
     Yes ->
        |
   Has the person already checked in this period?
     Yes -> Nothing is sent.
     No  -> One bell: "Your check-in is due." Sent once for this due date.
        |
Person opens the check-in form
        |
   Did they write on at least one goal?
     No  -> Nothing is saved. Form says "Write on at least one goal."
     Yes -> Each line is saved as a check-in. Their manager gets a bell.
        |
   Does the person have a manager on record?
     No  -> HR gets the "no manager" notice. The note waits, readable by the person and HR.
     Yes ->
        |
   Does the manager reply within 7 days?
     Yes -> The employee sees the reply under the note.
     No answer -> The manager gets one bell: "Asha's check-in is waiting."
                  Still no answer -> nothing more. No second reminder, no escalation, no mark on anyone's record.
        |
   Did the person miss the due day entirely?
     Yes -> Nothing happens to them. The next due day comes round.
        |
   Did the person's manager change, or did they leave?
     Manager changed -> The new manager sees the history. Old replies stay with the name of who wrote them.
     Left            -> History kept, then removed per the retention rule.
        |
   Does HR want to read one person's history?
     Yes -> Allowed, and the read is logged.
     No  -> Nothing happens.
```

## 16. Subtract pass

Removed from this brief on the final pass: a CXO figure, HR branch counts, appraisal list, 1:1 agenda, reply threads, edit and delete, email reminders, a settings page, a Hindi workstream. Kept: the ALV-663 rule (not optional), ALV-662 fix, one form, one reply, one company field, one bell.

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | **Manager's reply: visible at once, or hidden until sent as in ALV-589?** My view: visible when sent. A reply is an answer, not an assessment, and ALV-589 hides manager *ratings*. I would add a "Send" confirmation. Is that right? | Surbhi | Spec |
| 2 | **Per goal or per person?** I propose rows per goal, but a person is due once and writes on only the goals that moved. Agree? | Surbhi | Form design |
| 3 | **Must the appraisal show the check-ins for this slice to count as done?** I recommend no; a separate slice. Your video request ties them, so I want your word. | Surbhi | Slice size |
| 4 | **Which "manager" may reply:** the direct `reports_to`, or the effective manager used elsewhere in goals? Skip-level: no. | Security and BA | Permission rule |
| 5 | **Wording of the outlook:** "Needs help / On track" in place of "Likely / Unlikely to Succeed"? | Surbhi | Wording |
| 6 | **Do DTC and PPJ hold more than one Company?** Not checked on live data. Does not block (a Company field works either way). | Engineer | Nothing |
| 7 | **Two DTC store managers and two employees: would they use this on a phone?** (Kano evidence.) | Surbhi | Priority, not build |

## Assumptions

- `[ASSUMPTION]` Default rhythm is Monthly.
- `[ASSUMPTION]` About 2 lines per person per due date, so about 1,000 rows a week at 500 people on Weekly.
- `[ASSUMPTION]` "Needs help / On track" wording.
- `[ASSUMPTION]` Bell is the only reliable channel (DevOps inference, 19 Sep 2026 note; today's mute state not checked).
- `[ASSUMPTION]` A one-tap "Seen" counts as a reply.

## Kill criteria

Stop if (a) the permission test cannot be made to fail before the fix and pass after, so privacy is unproven; (b) after one full cycle fewer than a third of due employees checked in, or fewer than a third of check-ins got a reply, since the rhythm then adds work nobody values; (c) managers report "Seen" on everything, so replies carry no information; (d) counsel says manager comments of this kind cannot be shown to HR.

## Her decision at the brief gate (13 Dec 2026)

"build it, yes to all recommendations". So:
1. The manager's reply shows to the employee as soon as it is sent, with a "Send" confirm step. It is not hidden like appraisal ratings (ALV-589 covers ratings, not this reply).
2. Check-ins are stored as rows per goal. A person is due once per period and writes only on the goals that moved.
3. Showing check-ins inside the appraisal is a separate, later slice.
4. The outlook wording is "Needs help / On track".
5. She will ask two DTC store managers and two employees whether they would use it on a phone (Kano evidence; does not block the build).
Q4 (which manager may reply) stays with the security engineer and the business analyst. Flowchart published: https://claude.ai/artifact/AHzvTpYChUHgLHFhWdNeiZ
