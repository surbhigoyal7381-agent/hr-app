# Slice 094 — browser test cases

**For whoever tests this on dev.** Written 29 November 2026, to be run on
`dev.alvoraa.co` after the slice lands there. Every field name below was read in
the code, so it is what you will see on screen.

Automated tests already cover the maths and the refusals (44 tests, all passing —
see `04-test-report.md`). **These cases cover only what a browser can see and a
test cannot: the form, the columns, the wording, who may change what, and the two
reports.**

## Before you start

1. Sign in to dev as a **System Manager**.
2. Pick a **test company that is not DTC and not Grace**. Everything below changes
   real pay rules, so do not use a live tenant.
3. Open **Alvoraa Payroll Rule Set** for that company.
4. Have one employee on a **10:30 am – 8:30 pm shift** (a 600-minute shift — the
   examples are built on it) with a **basic pay of Rs 27,000**, so a day is Rs 900
   and a quarter of a day is Rs 225.
5. You will need to punch, or enter, times for that employee on a few days.

A note on where the money appears: overtime is paid as **quarters of a day**.
One quarter = basic ÷ days in the month ÷ 4. It is added on top; it never changes
the paid days on the payslip.

---

## A. The form

### A1 — the three new settings are there, and set to today's behaviour
**Do:** open the rule set and find the Overtime section.
**Expect:** three new fields, with these starting values on a rule set nobody has touched:

| Field | Starting value |
|---|---|
| Overtime Band Basis | `Clock time` |
| Green Rule For Overtime | `Stack` |
| Overtime Eligibility Field On Employee | *blank* |

Those three together mean "behave exactly as the system does today". If any of them
starts on something else, stop and report it.

### A2 — changing the basis changes which column the band table asks for
**Do:** in **Overtime Bands**, watch the columns while you switch **Overtime Band Basis**
through all three values.
**Expect:**

| Basis | Columns you can type in |
|---|---|
| `Clock time` | **Last Punch At Or After**, **Next Day**, Quarters Earned |
| `Minutes after shift end` | **Minutes After Shift End**, Quarters Earned |
| `Percent of shift` | **Percent Of Shift After Shift End**, Quarters Earned |

**Quarters Earned** is always there. The other columns appear and disappear. If two
threshold columns are visible at once, that is a bug — somebody could fill the wrong one.

### A3 — the column the basis needs is required
**Do:** set the basis to `Minutes after shift end`, add one row, fill **only**
Quarters Earned = 1, and Save.
**Expect:** it refuses, and the message tells you to fill **Minutes After Shift End**
and says *150 is two and a half hours*. Read the message — it should make sense to
somebody who has never seen the code.

### A4 — a minutes row under an hour is refused *(this is the important one)*
**Do:** basis `Minutes after shift end`. Add a row: Minutes After Shift End = **2**,
Quarters Earned = 1. Save.
**Expect:** it refuses. The message must say the column is in **MINUTES**, that
overtime does not start counting until 60 minutes after the shift ends, and that
*two and a half hours is 150*.
**Why this matters:** somebody typing `2` meaning "two hours" would otherwise pay a
quarter of a day to everyone who stayed one hour. The refusal is the whole guard.

### A5 — a percent outside the allowed range is refused
**Do:** basis `Percent of shift`. Try **0**, then **-5**, then **250** in
Percent Of Shift After Shift End. Save each time.
**Expect:** all three refused. Then try **25** — it saves.

### A6 — two rows at the same threshold are refused
**Do:** two rows with the same Minutes After Shift End, different Quarters Earned. Save.
**Expect:** refused.

### A7 — a later row that pays no more is refused
**Do:** row 1 = 150 minutes, 2 quarters. Row 2 = 270 minutes, **1** quarter. Save.
**Expect:** refused. A person who stays longer can never earn less.
**Then:** swap them to 150 → 1 and 270 → 2 and save. It should accept.
**Also try** typing the rows out of order (270 first, then 150) with sensible
quarters — it should still accept, because the system sorts them.

### A8 — an HR Manager cannot change these settings
**Do:** sign in as an **HR Manager** (not a System Manager) and open the same rule set.
**Expect:** the overtime settings are **read-only**. HR can see the rules; only a
System Manager sets them. Overtime is money, so this is deliberate.

### A9 — the Employee field that grants overtime locks itself
**Do:** as System Manager, put a real Employee fieldname in **Overtime Eligibility
Field On Employee** — for a first test use `employment_type`, which exists on every
site. Save. Then sign in as an **ordinary employee** and open your own profile.
**Expect:** you cannot edit that field. Naming a field in this setting is supposed to
lock it so nobody can award themselves overtime.
**If it is still editable:** that is a real finding — report it, do not work around it.
(A migration has to have run on dev for this to take effect.)

---

## B. The money, on a real day

Set up the rule set like this for section B: **Enabled** ticked, basis
`Minutes after shift end`, and three rows — **150 → 1**, **270 → 2**, **390 → 4**.
That is the ladder DTC described: two and a half hours past your shift earns a
quarter of a day, four and a half hours earns half a day, six and a half hours
earns a full extra day.

### B1 — an untouched rule set behaves exactly as before
**Do:** first, with the basis left on `Clock time` and the old-style rows
(11:00 pm → 1, 1:00 am → 2, 3:00 am → 4), run a day where the employee punches out at
**11:30 pm**.
**Expect:** 1 quarter of overtime **and** the night green mark — both, as today.
This is the "nothing changed" case. If this one is wrong, nothing else matters.

### B2 — the minutes basis pays the same on this shift
**Do:** now switch to the minutes basis with 150 / 270 / 390. Same day, punch out
**11:30 pm** again.
**Expect:** the same answer as B1 — 1 quarter. On a 10:30–8:30 shift, 150 minutes
past 8:30 pm *is* 11:00 pm, so the two ways of writing the rule mean the same thing.

### B3 — and it pays earlier for an earlier shift *(the reason DTC wanted this)*
**Do:** move the employee to a shift ending at **7:00 pm**. Leave the rows at
150 / 270 / 390. Punch out at **9:40 pm**.
**Expect:** 1 quarter. He has worked 2 hours 40 minutes past his own shift end.
**Then check the contrast:** under the old clock-time rule (11:00 pm) the same man
would have earned **nothing** at 9:40 pm — he would have had to stay until 11:00 pm,
four hours past his shift. That difference is the whole point of the change.

### B4 — replace the night green
**Do:** set **Green Rule For Overtime** to `Replace night green`. Run a day that
earns overtime and would also earn the night green (punch out 11:30 pm on the
10:30–8:30 shift).
**Expect:**
- the overtime quarter is still paid;
- the **night green is gone**;
- the day's remark says so in plain words — something close to *"No night green:
  this company pays the overtime instead of it."*

**Then check the morning green is untouched:** on the same day, have the employee
punch **in early** as well. The morning green must still be there. Replace drops the
night green only.

### B5 — somebody not marked eligible earns nothing, and keeps their green
**Do:** with **Overtime Eligibility Field On Employee** set to a field, blank that
field on one employee. Run a long day for them.
**Expect:**
- **no overtime**;
- the **night green is still paid** (they are not being punished, they are just not
  on overtime);
- the remark says they are not marked eligible for overtime.

**Then** clear the setting back to blank, so no field is named at all, and re-run.
**Expect:** everybody earns overtime again, as they do today.

### B6 — the 75% rule, if you choose to use it
**Do:** put **75** in **Pay The Next Overtime Band After (%)**. Punch out at a time
that is three-quarters of the way from one step to the next — on the 150/270/390
ladder with a 8:30 pm shift end, the second step lands at 1:00 am and the third at
3:00 am, so punch out at **2:45 am**.
**Expect:** 4 quarters, not 2. Without the 75% setting that same day pays 2.
**In money:** Rs 900 instead of Rs 450 for a man on Rs 27,000 basic.

---

## C. What HR sees afterwards

### C1 — Daily Attendance Workings
**Do:** run the report for the employee and the days above.
**Expect:** an **overtime** column showing the quarters, and the **remarks** column
carrying the explanation in full — the overtime line, and on a B4 or B5 day the
reason the green was dropped or the overtime refused. HR should be able to answer a
"why was I paid this" question from this report alone, without asking anyone.

### C2 — Salary components and workings
**Do:** run that report for the same month.
**Expect:** the overtime quarters and the overtime amount in rupees, and the figure
should match quarters ÷ 4 × (basic ÷ days in the month).

### C3 — the payslip's paid days must not move
**Do:** compare the paid days on the payslip before and after the overtime days.
**Expect:** **unchanged.** Overtime adds money; it must never add a day. If paid days
moved, stop and report it — that would affect every other calculation.

---

## D. The company that did nothing

### D1 — a tenant with no overtime set up
**Do:** pick a company whose rule set has **no overtime bands at all** and where
nobody has touched the three new settings. Run a normal month.
**Expect:** absolutely no change — same marks, same greens, same pay, no overtime
anywhere, no new remarks. Every default was chosen so this is true. This is the case
that protects the tenants who are not asking for overtime.

---

## Known gaps, so nobody tests for them

- **Reprocessing an old month is not covered here.** DTC has the odd-punch hold
  switched on, 321 November days have an odd number of punches and only 3 are held
  today, so re-running November would newly hold days. That must be tried on a copy
  of DTC's data, not on dev and not as part of this script.
- ~~Eligibility is read as of today~~ — **fixed, ALV-516.** She ruled on 2 December
  2026 that it must be read as of the month being judged, and the dated
  `Alvoraa Overtime Eligibility` table now does that. Test it with section E below.

---

## E. Eligibility as of the month being judged (ALV-516)

Added 2 December 2026. These four prove that re-running an old month uses that month's
answer, not today's.

### E1 — one row, and the money appears
**Do:** pick somebody on a company with the overtime ladder set up, who is **not**
marked eligible on their Employee record and who stayed late on a day you can re-run.
Confirm they earn no overtime. Then create an **Alvoraa Overtime Eligibility** row:
that employee, From = a date before that day, To = blank, Earns Overtime = **Yes**.
Re-run the day.
**Expect:** the quarters the ladder owes now appear, and the Remarks line reads
"Overtime: last punch ...". No change to their marks, greens or paid days.

### E2 — a No row overrules a tick that says yes
**Do:** somebody who **is** marked eligible on their Employee record. Add a row for the
same period with Earns Overtime = **No**. Re-run.
**Expect:** no overtime, and the Remarks line says "not marked eligible for overtime".
The row wins over the tick.

### E3 — the one that matters: a month already paid stays paid
**Do:** give somebody an open-ended **Yes** row starting well before last month. Run
last month and note the overtime. Now add a **second** row starting today saying **No**
— they have been moved off overtime from now on. Re-run **last month** again.
**Expect:** **last month's overtime is exactly the same as before.** If it drops to
zero, this fix is not working and it must not go to main. Then run this month and
confirm they now earn nothing.

### E4 — the tenant that has created no rows
**Do:** a company with overtime set up and **no rows at all** in the new table.
Run a normal month.
**Expect:** identical to before this change — whoever is ticked earns, whoever is not
earns nothing. A missing row must never mean "no".

### Also worth one look
When you save a row that overlaps an existing one for the same person, the form says in
plain words which of the two wins. Two rows for the same person with the **same** From
date are refused — one decision per start date.
