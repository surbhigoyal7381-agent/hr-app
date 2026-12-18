# Slice 184 — pilot checklist

**Nothing switches on until every box in sections 1 to 4 is ticked, with a name and a date
beside it.** A tick with no name is not a tick.

Last updated 18 December 2026. The authority for every line is `00-decisions.md` (Surbhi's own
words), `01d-counsel-answer.md` (counsel), `01c-security-privacy-requirements.md` (SEC/PRIV) or
`07-devops-inputs.md` (OPS). Where a line says **not decided**, nobody has decided it — do not
fill it in to make the page look finished.

---

## 1. Before anyone is asked to say yes — the legal gate

| # | What must be true | Source | Done by | Date |
|---|---|---|---|---|
| 1.1 | The plain-language notice exists in the local language | counsel 17 Dec | | |
| 1.2 | The in-person briefing has been delivered, from `01f-briefing-script.md` | counsel 17 Dec | | |
| 1.3 | The briefing was **not** delivered by the worker's own supervisor, and no supervisor stood in the group | decision, `01f` | | |
| 1.4 | Signed or thumb-printed acknowledgments collected | counsel 17 Dec | | |
| 1.5 | Joiners get a **separate, clearly labelled, bilingual sheet** in the joining packet — never a clause in a contract | counsel 18 Dec | | |
| 1.6 | The Hindi has been reviewed by a native speaker | AC-11 | **Surbhi Goyal** | **18 Dec 2026** — passed unchanged |
| 1.7 | **Counsel question 5 answered** — do the zero-coordinate rules reach back to coordinates already stored? | `01e` §5 | **open** | |
| 1.8 | **Counsel question 6 answered** — may we hold a scan of a signed sheet, or only a reference? | `01e` §6 | **open** | |
| 1.9 | Counsel told that the "why the hours are so wide" block moved off the screen into the briefing, and did not object | `01e` §1b | **open** | |

**A "no" anywhere in section 1 stops the pilot.** 1.7 and 1.8 have fail-closed defaults written
into the letter (keep coordinates as they are; hold a reference only, never an image), so silence
does not block — but silence must be recorded as silence, not as approval.

## 2. Before the switch can be turned on — what the product must do

| # | What must be true | Source | Done | Date |
|---|---|---|---|---|
| 2.1 | The per-Company setting **refuses to switch on** until the sheets are recorded | decision 3 | not built | |
| 2.2 | "Sheets recorded" at company level: a reference, a count and a date | decision 9 | not built | |
| 2.3 | Arriving writes the morning IN **only if the day has no punch yet** | brief | not built | |
| 2.4 | Leaving **never** writes a punch — it pre-fills the existing fix sheet | brief, decision 1 | not built | |
| 2.5 | The watch **stops for the day** once "Left" is sent | decision 2 | not built | |
| 2.6 | **Zero raw coordinates** sent or stored — all three fields, including the map copy | counsel, PRIV-1 | not built | |
| 2.7 | An unconfirmed departure note is deleted after **1 year**; a confirmed one keeps 5 years | decision 12 | not built | |
| 2.8 | **A person reviews before any pay impact.** No automatic wage change, ever | counsel, PRIV-11 | not built | |
| 2.9 | The worker can **see and dispute** the time | counsel 18 Dec | not built | |
| 2.10 | **"Log who edits what and why"** — an auditable record of who changed a time and their reason | counsel 18 Dec | **partly met, not proven** — corrections store owner, reason and explanation, and Frappe keeps version rows, but there is no dedicated audit record and the approver's reason was not verified to survive | |
| 2.11 | The notice changes **per company**, not globally | decision 8 | not built | |
| 2.12 | Declining looks as ordinary as accepting, and nobody is ever asked twice | counsel 18 Dec, design | not built | |

## 3. Before an app reaches a phone — the release gate

| # | What must be true | Source | Done | Date |
|---|---|---|---|---|
| 3.1 | Release route decided | OPS-1/2 | **yes — signed APK** | 17 Dec 2026 |
| 3.2 | Signing key created, held outside the repo, owner-only | OPS-35 | **yes — Surbhi holds it** | 17 Dec 2026 |
| 3.3 | Key and passwords backed up **off this Mac** — if lost, every phone must reinstall | OPS-35 | **not confirmed** | |
| 3.4 | Two key holders, as `build.gradle:40` recommends | build.gradle | **not decided** | |
| 3.5 | `mobile-pilot` environment exists, with a reviewer gate and a branch policy | OPS-36 | **yes** | 17 Dec 2026 |
| 3.6 | A signed pilot APK actually builds through that gate | OPS-1 | **yes — run 50200220845, 5.50 MB, SHA-256 `323466f0…441f`** | 18 Dec 2026 |
| 3.7 | Built-package checks run on every APK: no permission off the allow-list, not debuggable, under 10 MB | OPS-45 | **yes — `scripts/check_built_apk.mjs`, seen to fail for the right reasons** | 18 Dec 2026 |
| 3.8 | The CI allow-list change for `ACCESS_BACKGROUND_LOCATION` + `RECEIVE_BOOT_COMPLETED`, and nothing wider | OPS-25/44 | **not decided, not built** | |
| 3.9 | The promise "Nothing between punches. You are not tracked while you work." changed deliberately in all five places | `field_app_notice.py:56,79` | not done | |
| 3.10 | The phone arms and disarms the fence **by the clock**, so it never watches outside the window | counsel, OPS-25 | **not built — and the window is the legal basis** | |
| 3.11 | The artifact is **public** because the repo is public. Anyone with the link can install the pilot app | accepted 17 Dec | **accepted, not fixed** | |

## 4. The pilot cohort

| # | What must be true | Source | Done | Date |
|---|---|---|---|---|
| 4.1 | 10–15 phones, two weeks | brief | | |
| 4.2 | **Only staff who have no reader where they start.** Otherwise a phone IN plus a machine scan four minutes later makes three punches and **holds the day** — this feature would cause the problem it exists to solve | OQ-6, `payroll_rules.py:136` | **yes — Surbhi, 18 Dec 2026**, decision 16. Note: if a site *with* a reader ever joins, OQ-6 is live again and must be decided then | 18 Dec 2026 |
| 4.3 | The pilot site has **two HR users**. One person cannot both file a time and approve it (`attendance_correction.py:1946`) | OQ-7, decision 1 | **yes — Surbhi, 18 Dec 2026** | 18 Dec 2026 |
| 4.4 | Every pilot worker said yes in person, after the briefing, with no supervisor present | §1 | | |
| 4.5 | Phone makes and Android versions recorded at the start, so the per-brand number means something | OPS-41 | **not checked** | |
| 4.6 | The **Confirm switch is OFF** at the pilot company (`alvoraa_needs_confirm`, read by `punch_fix.confirms_are_on()`). If it is on, an HR-filed departure time waits for a confirm a worker with no login **cannot give**, and stalls silently. Her standing decision (ALV-661) is that it is never on anywhere | decision 17, `punch_fix.py:134,675` | **not checked at the site** | |

## 5. What to measure, and where each number comes from

| Metric | Kill line | Source of the number |
|---|---|---|
| Person-days with no morning IN at all | **above 0.5%** | server query, OPS-40. Counts only days where the feature was on and the person had a shift |
| Same, per phone maker | **any brand above 2%** | server query, OPS-41. A group under ~10 phones reports "not enough data", never a pass |
| Battery cost | **above 5% a day** | **not a server number.** Whole-phone drain, one control week off and one week on, read on the pilot phones. Recorded by hand |
| Events accepted vs refused, by reason | a spike in refusals | existing outcome log, OPS-43 |

## 6. Stop the pilot immediately if

- Any pay is reduced by an automatic mark, anywhere, for anyone.
- A raw coordinate is found stored by this feature.
- A worker says they were pressured to accept, or that declining cost them something.
- The phone reports a departure outside the shift window — the window is counsel's condition,
  not a preference.
- A permission outside the reviewed allow-list reaches a phone.

## 7. Sign-off

| Role | Name | Date | Signing for |
|---|---|---|---|
| Product owner | | | sections 1–6 complete and true |
| Client (controller) | | | the notice, briefing and sheets at their site |

**Alvoraa is the processor; the client is the controller** (counsel, 17 Dec). The client reports
a breach, not us. They cannot sign section 1 on our word — they have to have done it.
