# Slice 100 (ALV-585) — PM final review

**Verdict: ready with listed gaps for dev (where it already is). Not ready for `main`.** Six items below must close first.
Risk tier 1 (access, personal data). I recommend; the product owner decides.

**What I read.** Worktree `/Users/mac/hr-app/.claude/worktrees/alv585-employee-documents`, branch `alv585-employee-documents`: `00-decisions.md` (D1–D38, whole), `01-product-brief.md`, `02-functional-spec.md` (headings, §20.7), `03`, `04`, `05`, `06`, and the code lines named below. **I had no shell in this run.** So I could not run `git`, could not confirm the HEAD SHA, and could not commit this file. I ran no test. Every "proven" below means "I read that line in the worktree". Every test figure is the test engineer's or the engineer's, not mine. D1–D5 live in the counsel letter, which I did not re-read.

---

## 0. NOT MET, partly met, or still open — read this first

| # | What | Label | Why it matters |
|---|---|---|---|
| N1 | **The employee is not chased today (D13).** The daily reminder and the "Pending for you" inbox row both ship OFF. The inbox part returns 0 while off (`03`, "Part D"). | proven (`employee_documents.py:437-441`) | D13's promise to Priya is "if you can act, we ask you." Today nobody asks. This was approved (D14 DEC-5, D33.5), so it is a known gap, not a defect. Say it out loud to DTC. |
| N2 | **D26's "same warning for every private tick" holds only for names matching `aadhaar\|aadhar\|pan`.** | proven (`settings.py:744`, still the regex) | A System Manager who ticks a type called "Identity Card" gets no warning, no `warning_version`, no `private_added` in the record. This is your open question (a). Reviewer B3 and security F3 both rank it P2. **Nobody has read DTC's type names.** |
| N3 | **"Kept for N years after you leave. Then deleted." is shown to every employee and nothing deletes (AC-85, review B1).** | proven (`portal.js:5243`; D18 dropped the delete branch) | `00-decisions.md` D1–D38 has no entry accepting it or supplying the three backup facts. The spec set this as the gate for `main`. |
| N4 | **AC-123 never run:** five non-HR people read the warning panel. This is the brief's own kill criterion for Part B ("two of five cannot say how many people a tick reaches → do not ship B"). | proven (`05` table; `04` human checklist) | Part B is live on dev with the kill test unrun. |
| N5 | **AC-107 (the chase email's words) is not met.** The subject is still "Documents waiting for you", types only, no state in words. | proven (`employee_documents.py:451-452`) | Off, so no customer meets it. Must be fixed before the switch. |
| N6 | **A new gap in D37a (mine, not in any review): an HR Manager with no company scope cannot create a joiner invite at all.** `_set_the_company` counts their companies as 0, so `len == 1` is false, the company stays blank, and the new refusal fires: "Choose the company…" with nothing to choose. | proven by reading (`alvoraa_joiner_submission.py:105-111`) | Consequence 3 of D37a said such a person "can no longer open these rows". It is wider: they cannot invite. ALV-226 shows this state is real. |

Also open and not the slice's fault: ALV-611, ALV-612, ALV-613 (see §3).

---

## 1. Persona needs

Personas from the brief: HR Manager (main), System Manager, employee, store manager, HR User. CXO: the brief promised "nothing" on purpose.

| Persona | Promised need | Status | Evidence |
|---|---|---|---|
| **HR Manager (Meera)** | Papers copy at hire, one line per file, "not masked" said | **met** | Reviewer ran `joiner_dialog_100_test.js` 18/18 (`05`); D28 lines built |
| | Knows which file failed ("Nothing is lost yet…") | **met** on screen; **partly** after she closes it (§3, UB1) | `alvoraa_joiner_submission.js:352-353`; D31 |
| | Only HR can open; every open logged | **met** | `06` SEC-1, SEC-10. One honest exception: until the invite's own files are deleted, HR User can fetch the bytes by address (`06` §0.3) |
| | Remove an unneeded paper, with a reason only HR can read | **met** | `06` PRIV-12; reason on the HR-only log row |
| | Reaches the two visibility cards (D25) and the Positions "See who" is not a dead button | **met** | `portal.js:10138` and `:10335` both test `visibility_only`; reviewer's B4 is fixed |
| | Joiner log rows readable by her own company only | **met on dev**, **partly** in practice | D37 proven by break-tests (`04`); N6 above |
| **System Manager (Neha)** | Ticks a detail, sees a warning with a real count, record kept | **met for named fields**, **partly** for document types | N2. Count is the server's (`06` PRIV-3, PRIV-4) |
| **Employee (Priya)** | Sees her papers, years kept, who can open them | **met** | `portal_visibility_100_test.js` 76 checks (`05`) |
| | Can replace a paper only while Pending/Rejected/Expired; never delete | **met** | `employee_can_act` + 20-row truth table (`06` SEC-11) |
| | Is chased and has a task | **not met today** | N1 |
| | Her uploaded file is safe from managers | **partly** | Bytes refused (`06` §0.3). But the row's metadata and file address are readable up the reporting chain (ALV-611, §3) |
| **Store manager (Arjun)** | Sees only what was ticked; each private open is recorded; Ask-HR line | **met** | `06` SEC-5; withheld if the log cannot be written |
| **HR User (Rama Pandey)** | D20: cannot open copied papers | **met as decided; her day gets harder** | `05` m8: she cannot delete a wrongly attached file and cannot use Remove |
| **CXO** | Nothing | **met** (nothing promised) | brief §1 |

**Success criteria in the brief** (§11): read-back after day 46, five-tester understanding check, 3 held invites cleared before 19 Jan 2027, first 10 hires with 0 "Could not copy" — **none measured yet** (not checked; they need DTC data).

---

## 2. Spec and decisions followed

**Spec.** Followed, with these differences, none of them new to the owner except where marked:

- AC-14 does not yet carry D31's legal-hold wording (code is ahead of the spec; `04`). Spec fix only.
- AC-44 superseded by D25; spec §9's matrix still says HR Manager may not change the cards (`05` m7). I did not re-check whether the BA fixed it. **Not checked.**
- AC-106: inbox key is `documents`, not `my_documents`; no `status` key (`05` m1). Not approved by the owner as far as I can find.
- AC-107, AC-109 and AC-113: AC-109/113 fixed (the off-state now counts and logs, `employee_documents.py:437-441`). AC-107 still not met (N5).
- AC-37 (who holds `export` at DTC) and AC-102: release checks, D33.3 allowed the read; no result recorded. **Owed.**
- D33.1 (the 0.8–1.2 s cold first call, "fix it if possible"): I found no written answer back to the owner. **Not closed as far as I can see.**

**Decisions D1–D38.**

| Decision | Honoured? |
|---|---|
| D1–D5 (counsel letter, not re-read), D6 (Aadhaar as sent, "not masked") | D6 yes. Hold stays on until counsel's written EPFO answer (letter written, not sent). |
| D7 (every field tickable) | **Not in letter.** D14's default and D21 both refuse salary, PAN and bank by name. The owner confirmed D21, so the later decision wins. DOB, personal email and address are tickable. |
| D8 (record that the warning was shown) | Yes, plus audience counted on the server. Gap: N2. |
| D9 (two settings) | Yes: two keys, two warnings, two records (`06` SEC-4). |
| D10, D12 (employee upload, lock at Received) | Yes, enforced on the server. |
| D11 (images on Positions card only) | Positions group built (D26). That the team card offers no images: **not checked**. |
| D13 (chase) | Built, ships off. N1. |
| D14 (fail-closed defaults) | Yes. |
| D15–D17 | Followed. D17 counts recorded. |
| D18 (counting half only) | Yes. Output is two log lines the production logger discards (`06` §0.4, F1). I did not check whether F1 was fixed. Part C therefore shows nothing on a customer site. |
| D19 (CTC word), D20, D21 | Yes. |
| D22–D24 | Yes. |
| D25, D32 (cards and docs key open to HR Manager, image names only) | Yes, proven in tests. |
| D26 (Private documents on Positions dialog) | **Partly**: N2. |
| D27 (W4 sentence) | Yes. Counsel did not approve the wording, by decision. |
| D28, D29, D31 | Yes. |
| D30 (ALV-611 not blocking) | Honoured. **One thing for the owner:** D30 was decided on two fields (`remarks`, `document_number`). This slice added `earlier_copies` and `last_chased_on` at the same open level, plus type, status and file address are readable (`05` B5, `06` §0.2). The exposure is wider than what D30 weighed. |
| D33 | 2 and 4 yes. 1 not closed. 3 owed. 5 yes. |
| D34 | Followed: this review runs after the push. **Both videos (Swara, Neerja) are still owed before `main`.** |
| D35 | Done in code (6px, SVG). **No one has looked at it in a browser (H1).** |
| D36 | Followed. Full suite not run locally. `gh` was unauthenticated, so CI has not been read by any agent. **Not checked.** |
| D37, D38 | Code present: company on both doctypes, R13 (only a System Manager changes a set company), R14 (company required unless exactly one) — proven by reading `alvoraa_joiner_submission.py:95-121`. The test report names `070cb23f` and does not mention R13/R14; the engineer's notes claim `test_joiner_098_roles` 30 OK with break-tests. **I could not confirm an independent run at the pushed SHA.** |

**D37a deviation: the three consequences.**

| Consequence | Handled? |
|---|---|
| 1. Deploy and migrate together | **Handled on dev** (columns exist, patch logged on three sites). Must be one step in the `main` release plan. `07` still said "never run on dev" at one point (`07:611`); update it. |
| 2. Branch-limited HR not narrowed | **Accepted, not tested.** Documented in `03`. Low risk: rows carry no branch. |
| 3. HR Manager with no company scope loses the rows | **Not enough.** The loss is wider (N6). D38 left the three DTC counts undone: companies, invites with no company, HR Managers with no scope. **Owed before `main`.** |

Side effects of D37a to be aware of: once set, a wrong company can only be fixed by a System Manager (R13). At DTC that is IT, not HR. And `Administrator`-created invites stay blank, so their rows are System-Manager-only (`:109`).

---

## 3. Scenarios nothing covers

Labels: **proven** = I read the line; **inferred** = follows from what I read.

### Cross-functional impact

| Scenario | Effect, size | Label | Recommend |
|---|---|---|---|
| **Payroll staff at DTC hold HR Manager** (memory note, A3, unverified in source). They can open every copied Aadhaar and PAN image and use Remove. The spec never promised payroll PAN-only, and nothing may say it does. | Medium; counsel's rule 5 not met (`06` R4) | inferred | Accept in writing; ban the claim |
| **ALV-613.** The copy shares a content hash with the joiner's invite file. A removed or purged copy can leave bytes on disk. Reorder fix closed the "already there" path (`employee_documents.py:80`); the post-commit delete failure still leaves bytes. | High. Joiner page promises deletion after N days. You raised it to release-blocking. | proven for the path, inferred for the reach | **Fix before `main`** |
| **Rehire.** A returning leaver's old copy is Received, so `copy_has_a_place` skips storing the new one. | Low; the old paper may be stale | inferred | Ticket |
| **Employee transfers, manager changes.** Ticked fields follow the new manager at once (no cache). AC-67 has no test. The standing line says "grown since chosen" but nobody is told. | Medium | proven that AC-67 untested | Test, ticket |
| **Email gets switched on (owner is setting it up).** The old expiry mail then starts naming the person and expiry date to the employee and each in-scope HR Manager (`:480`). Security F6, P3. A disabled login is mailed by the chase (`:434` has no `enabled` filter). | Low now, real later | proven | Ticket before the chase switch |
| **Counsel's EPFO answer arrives "no".** Unmasked Aadhaar is already copied on dev for any new invite. | High | inferred | Hold stays; confirm no real Aadhaar invites on dev |
| **Chase first night.** The brief's expected figure was 226 documents, 9 people; dev's separate "joiner documents" change predates it (`05` B6). | Medium | inferred | Read the off-state count first; it now exists |

### Persona usage bias

| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| **Meera closes the hire dialog.** The "Nothing is lost yet" note names the failed file only while open. 45 days later the invite file is purged; nothing reminds her. | Medium: a papers loss at DTC's one-person HR | inferred (I did not find a later reminder; not checked) | Ticket: a reminder or bell on day ~35 |
| **Frontline Priya on a phone.** The upload caps at 5 MB and JPEG/PNG/PDF. A modern phone photo, or an iPhone HEIC, may exceed or fail. Whether the browser shrinks it: not checked. | Medium: the "Replace" button fails quietly for retail staff | inferred | Test with a real phone photo before DTC sees it |
| **Neha (IT) ticks a type with a non-matching name.** N2. | High for that one tick | proven | Fix now (see §4) |
| **Rama Pandey (HR User)** attaches a wrong file in Desk; can't delete or remove. She asks an HR Manager every time. | Low, one person | proven (`05` m8) | Accept; watch |
| **Multi-company HR Manager picks the wrong company on an invite.** Only IT can fix it (R13). | Medium for that joiner's audit trail | proven | Accept or let the HR Manager fix, owner's call |
| **HR bulk-links ten joiners.** Not covered by any test I found. | Unknown | not checked | Test |
| **Hindi-first Priya.** Every user is `en` today; 113 machine-drafted rows, none reviewed. | None today | proven (ALV-462) | Accept |
| **CXO** looks once a month. Nothing to see, by design. | None | — | Accept |

### Persona psychology

| Scenario | Effect | Label | Recommend |
|---|---|---|---|
| **Priya reads "Then deleted."** and believes her Aadhaar is destroyed in five years. No code does it. | Trust damage if she asks in 2032 | proven | N3: change the words or write the facts |
| **A manager two levels up can read HR's rejection note and a typed Aadhaar number** (ALV-611, accepted by D30). Priya has been told only managers the customer chose see anything. | The promise on her card and the truth differ | proven (`04`) | The warning panel and her card must never say "no other manager". Keep the ticket high |
| **Meera and Neha learn to click through.** The record proves "shown", never "understood". | Medium over time | inferred | AC-123, then re-test at 3 months |
| **Arjun reads "Opening private details is recorded."** A manager who thinks he is watched may stop using the page, or ask HR for exports instead. | Low | inferred | Watch |
| **A regional head asks HR to "just tick date of birth for birthday wishes".** HR Manager complies; her name is on the record; no second approver (D8). | Medium | inferred | Accept; D8 was decided |
| **D21's refusal sentence** ("does not yet respect your own pay locks") tells a customer we have a gap. Owner's choice. | Low | proven | Accept |
| **Priya's wrong upload is locked at Received.** She cannot swap it; she must ask HR, and there is no "tell HR this is wrong" button (Q5 was overridden by D10). | Low–medium | proven (D12) | Accept; watch support tickets |

---

## 4. Verdict and what I recommend

**Ready with listed gaps for dev. Not ready for `main`.** The reason in one sentence: the privacy build is strong, but one sentence promises a deletion nothing does, one warning depends on a document's name, and the D37 company rule has an unmeasured edge.

**Your two open questions.**

- **(a) Warn for every document-type tick: I recommend yes.** It is one condition. It removes the dependency on a name nobody has read, and every identity image is sensitive anyway. Keep the name rule only for what an HR Manager may change (D32). Also run the read-only count of DTC's type names.
- **(b) Earlier copies: I recommend keep, and record it as a decision.** Without it a replacement destroys the copy that was filed on the register, and the security fix F4 now keeps the "who verified it" stamps there too (`employee_documents.py:301-302`). If you drop it, delete the field, `open_earlier_copy` and the drawer button together. Your call.

**Fix before `main`:**
1. N3 / AC-85: write the three backup facts, or change both sentences to the policy form.
2. ALV-613, as you set it.
3. N2: warn on every document-type tick.
4. N6: let an HR Manager with no company scope be refused with a plain sentence that says why, or let them pick; decide which.
5. The three D38 counts, the AC-37 count and DTC's document-type names, all read-only (need your go).
6. AC-123 with five real people; one look at the warning dialog in a browser (H1); both videos.

**Ticket, not blocking:** AC-107 wording and the disabled-login filter (before the chase switch); AC-14 and spec §9 text; AC-67 test; the phone-photo size test; a day-35 reminder for a failed copy; F1 (Part C's output is a discarded log line); D30 widened to the four-field set on ALV-611; D33.1 answer.

**Accept:** HR User cost (one person), Hindi, payroll gap (never claimed), D8's "shown not understood".

I approve nothing. I did not commit this file.

---

## Open questions

| Question | Owner | Blocks |
|---|---|---|
| Does "Then deleted." stay as policy, or do you supply the backup facts? | Product owner | `main` |
| Warn on every document-type tick (a)? Keep earlier copies (b)? | Product owner | `main` |
| May the read-only DTC counts run (type names, companies, blank invites, HR Managers without scope, `export` holders)? | Product owner | `main` |
| Who may change a set company: IT only, or the HR Manager too? | Product owner | N6 |
| Is the D30 acceptance still right now four fields and row metadata are included? | Product owner | `main` |

## Assumptions

- `[ASSUMPTION]` DTC payroll still holds HR Manager (memory note, not re-read in source).
- `[ASSUMPTION]` The phone-photo risk (size or HEIC) is real; I did not test an upload.
- `[ASSUMPTION]` No later reminder exists for a failed copy; I did not search for one.
