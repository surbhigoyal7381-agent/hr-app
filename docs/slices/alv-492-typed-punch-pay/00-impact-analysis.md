# ALV-492: a typed punch must not earn green or overtime — impact analysis and strategy

**Read for this analysis, 1 Dec 2026.** `origin/dev` at `162dca40`. Files read with
`git show origin/dev:<path>`, not from the working tree, which is **26 commits behind**.
Production measured read-only on `compose-backend-1` (`prod-05d63f0`).

Labels: **proven** = I read it or ran it today · **inferred** = reasoned, not run ·
**not checked** = nobody looked.

---

## 0 · The short version

**The money is live now.** DTC's pay rule set is **enabled** (`modified` 1 Dec 2026 10:50,
proven). ALV-492 was written on the premise "no money is affected while DTC's rule set is
off" and said "fix before any rule set is switched on". That gate has already been passed.

**The exposure so far is three requests.** Typed-time Attendance Requests on DTC, all
time: **3**, all approved, **none** with a second time, **none** raised since release 1
landed on 30 Nov (proven). So this is a forward risk, not a backlog to repair.

**The fix is small, because the information already exists.** Every punch an approval
inserts is stamped with the request that made it — `alvoraa_fix_added_request`
(`punch_fix.py:1506`, proven). Three places read that field today. **The pay engine is
not one of them** (proven: no match in `payroll_rules.py` or `payroll_rules_apply.py`).

**A second gap found while reading, not in the ticket.** The **morning green has no typed
guard at all** (`payroll_rules.py:944`). Today's rule only guards the night green and
overtime, through `typed_out`. So a typed early IN pays a morning green even on the
existing held-day path. Same rule, same money, wider hole.

---

## 1 · What is wrong, exactly

`evaluate_day` carries one flag, `typed_out` (`payroll_rules.py:704`), set **only** when
`last_out` came from `confirmed_out` — the held-day "confirmed out time" path
(`payroll_rules_apply.py:633-636`). When set it blocks:

| Guarded today | Where | Guarded? |
|---|---|---|
| Night green | `:962-966` | yes, by `typed_out` |
| Overtime | `:958` | yes, by `typed_out` |
| **Morning green** | `:944` | **no guard of any kind** |

A punch added by an approved request becomes a **real `Employee Checkin`**. The engine
reads punches through `_punches` (`payroll_rules_apply.py:506`), which returns four plain
values — `first_in, last_out, count, gaps` — and **carries no origin information at all**.
So `typed_out` stays False and the day is paid as if a machine had recorded it.

Surbhi's rule (25 Nov 2026, quoted in the code at `:965`): *"a time a person typed pays
neither the night green nor overtime. Only a real punch supports a payment."* The code
keeps that promise for one path and breaks it for the other.

---

## 2 · Functional impact

**Cross-module.** `alvoraa_portal` only. `payroll_rules.py` (the judgment),
`payroll_rules_apply.py` (the punch read). No change to `hrms`, `erpnext` or
`alvoraa_goals`. No DocType, no field, no migrate, no patch.

**Callers of `_punches`, grepped (proven, 2 of them):**
- `payroll_rules_apply.py:614`, inside `judge`
- `alvoraa_portal/report/daily_attendance_workings/daily_attendance_workings.py:111`

Both unpack exactly four values, so changing the arity touches both. Test call sites:
**not checked** (several test files match the string, most of them on different names
such as `_distinct_punches` and `_wrong_punches`).

**Personas.**
- **Employee** — a genuine forgotten punch still counts the day as worked. Only green
  and overtime stop. Worth saying plainly to HR, because an employee who typed a late
  OUT will ask why no green appeared.
- **HR Manager** — the reason lines already explain a withheld green in words
  (`:966`). The same sentence covers the new case, so HR's screen needs no change.
- **CXO** — pay stops drifting upward on typed times. No report changes shape.

**HRMS domain.** Attendance and payroll marks. Leaves, appraisals and org structure are
untouched.

---

## 3 · The two options in the ticket

| | Option (a) the engine ignores typed punches for pay | Option (b) approval refuses a time outside the shift |
|---|---|---|
| Where | `payroll_rules.py`, `payroll_rules_apply.py` | `punch_fix.py` (approval) |
| What it fixes | the money, whatever time was typed | only times outside the shift's own hours |
| Leaves open | nothing about pay | a time **inside** the shift still pays nothing extra, so (b) alone does not close the hole for a typed OUT at the shift end |
| Touches the live feature | no | **yes** — changes what HR may approve, on a feature released to main on 30 Nov |
| Owned by another session | `judge` and the greens block are claimed by slice 094 | `punch_fix.py` is claimed by the punch-fix slice, which pushed to dev **today** |

**Recommendation: (a) only, now. Not (b).** (a) removes the money regardless of the time
typed, which is the whole of the harm. (b) narrows what HR can approve, which is a
behaviour change to a feature that went live three days ago and is still being revised by
another session — and it would still leave a typed in-shift OUT paying nothing extra, so
it is not a substitute. (b) is already written up as SEC-7 in the punch-fix slice's `01c`
addendum; it belongs to that slice's owner, not here.

---

## 4 · Proposed change

**One idea: the engine must know which end of the day was typed, not just whether a
confirmation supplied it.**

1. `_punches` also reports whether the **first** and the **last** kept punch carry
   `alvoraa_fix_added_request`. It already fetches rows from `Employee Checkin`; this adds
   one field to the `fields` list and two booleans to the return.
   **Guard it the way `aside_filter` is guarded** (`payroll_rules_apply.py:474`): read the
   column only where it exists, so an image deployed before its migrate judges days
   exactly as it does today. This is a real case — the same pattern exists because of it.
2. `judge` passes the two booleans into `evaluate_day`.
3. `evaluate_day`:
   - `typed_out` becomes True when the last OUT was typed **or** came from `confirmed_out`
     (so the existing rule is unchanged, not replaced).
   - a new `typed_in` blocks the **morning green** at `:944`.

**What deliberately does NOT change:**

- **The late-arrival charge, the worked percentage, and whether the day is held, Absent
  or Present.** A fix exists so that a genuinely forgotten punch still counts as a worked
  day. Taking that away would punish honest people, and her rule names green and overtime
  only. **This is the one place where I would want your word either way** — it is the
  difference between "a typed time earns nothing extra" and "a typed time is worth less
  than a real one".
- `punch_fix.py`, the screens, the notice, the reports, the rule-set settings.

**Smallest thing that fully works.** No new field, no new DocType, no setting, no patch,
no backfill. Two booleans through one existing call. Subtract pass: I considered a
per-punch "typed" list rather than two booleans, and dropped it — only the first and last
punch feed any pay decision, so a list would be unused precision.

---

## 5 · Non-functional, dimension by dimension

| Dimension | Effect | Why |
|---|---|---|
| **Performance** | **neutral** | No new query. One more column on a `get_all` the engine already runs. No N+1: `_punches` is already once per employee-day. |
| **Security** | **improves** | Closes a path where an approved request moves money. The field is `read_only` (`punch_fix.py:72`) and written only by the approval. |
| **Reliability** | **improves** | Fails soft before the migrate (the `has_column` guard), exactly as slice 087 did. |
| **Scalability** | **neutral** | Same query count at any employee count. |
| **Maintainability** | **improves slightly** | One flag becomes two, both named for what they mean, and the existing rule is extended rather than duplicated. |
| **Data integrity** | **neutral** | Nothing is written. No cache. Judgments are recomputed, not stored by this code. |
| **Compliance / privacy** | **neutral** | No new personal data, no new exposure. The reason line already tells the employee why a green was withheld, which is the honest behaviour. |

---

## 6 · Risks, and the one that matters

1. **Collision, and it is live.** Slice 094 (`094-overtime-settings`, built and reviewed,
   **not pushed**) claims `payroll_rules.py` *"evaluate_day greens/overtime block"* and
   `payroll_rules_apply.py` *"judge"* on the work board — **the exact lines this change
   touches**. ALV-326 and ALV-328 also claim `_punches` and `judge`, from 11-12 Nov.
   **This must be settled before any code is written**, or one of the two changes will be
   rebased on top of the other blind. Options: fold this into slice 094 before it is
   pushed, or wait for 094 to land and rebase on it. **Your call, and it needs the other
   session's owner.**
2. **Re-judging old days.** The engine recomputes, so a day already judged with a green
   from a typed punch will lose it the next time it is run. On DTC that is **3 historic
   approved requests** (proven). Whether any of them actually earned a green is **not
   checked** — worth measuring before the change, so nobody is surprised by a number
   moving.
3. **Arity change** to `_punches` breaks the two call sites loudly, which is the safe
   failure. The report must be updated in the same commit.
4. **Not checked:** whether DTC's enabled rule set awards a green for a typed punch end
   to end. I read the switch, not a pay run. One typed time through on a copy would prove
   it.

---

## 7 · Tests I would write

- A typed last OUT after the night-green threshold earns **no** night green and **no**
  overtime; the reason line says so.
- A typed first IN two hours early earns **no** morning green.
- A **real** punch at the same times still earns both — so the test can fail for the
  right reason, and the guard is not simply switching greens off.
- The existing `confirmed_out` path still behaves exactly as before.
- Before the migrate (column absent) every day is judged as it is today.
- A typed punch still counts the day as worked: the late charge and the worked percentage
  do not move. (This pins the decision in §4, whichever way it goes.)

Each one broken once and watched to fail, then restored.

---

## 8 · What I am NOT doing without your word

- Writing any code (this is step 1 of the change process; step 3 is yours).
- Touching `punch_fix.py` or option (b).
- Anything on `dev` or `main`.
- Deciding the late-charge question in §4.
