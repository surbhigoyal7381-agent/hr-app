> **SCRUBBED 16 Dec 2026.** This file used to contain the shared starting password as
> plain text. The repository is PUBLIC. The value has been replaced everywhere with
> `«the shared starting value — withheld, and no longer the design»`. It was never committed: `git log --all -S` found it in no
> commit on any branch. It is also no longer the design — counsel required a unique
> random password per worker and Surbhi agreed on 16 Dec 2026. See
> `00-counsel-answers-2026-12-16.md`.

# Slice 182 — joiner to employee handover: UX opportunities scan

**Mode:** opportunities scan (no design, no prototype). **Written:** 16 Dec 2026 by `hrms-ux-designer`.
**Risk tier (usage-discipline §1):** **Tier 1.** It sets a shared password on real logins, widens who can sign in, and sends credentials over WhatsApp. I went one tier up on purpose.
**Read for this scan (worktree `.claude/worktrees/slice-104`, branch `slice/104-held-days-month-end`):**
`00-requirements-as-given.md`; `public/js/alvoraa_joiner_submission.js` (all 375 lines); `joiner_to_employee.py` (`details_for_a_new_employee`, `link_the_employee`); `joiner_invite.py` (`make_sign_in`, `_login_id`, `_new_credential`, `_plain_url`, `end_the_sign_in`); `auth.py` (landing redirect, `_still_on_an_issued_password`); `field_app_pwa.py` and `www/field-checkin.html` (the install steps already written in Hindi and English).
**Not looked at:** the running screen. I did not open the local bench or sign in as anybody, so everything below about "today" is **read in code, not seen on screen**. Competitor claims come from help pages found on 16 Dec 2026, not from trial accounts.

---

## 0. The answer first

1. **Where the message belongs: in the dialog that already appears when HR links the employee** (`linkItNow`, "{name} is now an employee"). No new portal screen. Desk can do it, because the pattern for "show credentials in a box HR copies" already exists in `makeSignIn`. Rung: **customisation of an existing Desk dialog**.
2. **Bad news, in bold: a shared password plus a guessable login id is the weak point, and the message makes it worse.** Everyone who ever receives the message learns `«the shared starting value — withheld, and no longer the design»`. Logins are name plus numbers. So until a person first signs in, anyone who has seen one message can try other people's logins. This sits above looks and speed on the priority ladder (privacy and security). It is a **⚠ DECISION for `hrms-security-privacy-engineer`**, section 6. It does not reverse Surbhi's choice. It asks for the smallest limit on how long the shared password stays valid.
3. **The "force change" she chose is, as built today, a redirect, not a lock.** `auth.py` (`_still_on_an_issued_password`) sends such a user to `/update-password` after sign-in, and its own docstring says: "This is a landing page, not a lock." Someone who types another address still gets in. That is not the "the shared password stops working once used" she was told. **P1 against that promise** until either the lock exists (the docstring points at slice 072) or she is told the truth.
4. **The "force change" page is Frappe's own** (English only, Frappe logo), recorded earlier as PF14. The first screen a Hindi-first joiner sees after typing a password is in a language they may not read. **P2.**
5. **The slice reverses a rule written in code.** `end_the_sign_in` says the joiner account is "closed, never promoted", and that carrying the joiner role onto a staff login "would lock the new employee out of their own record". Slice 182 wants the opposite. The design must say exactly what happens to the old joiner login, and the message must not tell a person that login still works.

---

## 1. Frame

**Who, when, where, to do what.** An HR Manager at a desk, after a joiner has sent their details, wants to turn them into an employee with a working login, then get one block of text to WhatsApp to them. The joiner, often on a cheap Android phone, may be nervous and may read Hindi more easily than English, has to type a login id and a password correctly the first time.

**In scope:** HR Manager, Employee (the joiner). **CXO:** one line only (section 5). **Left out on purpose:** line manager (not part of this moment); security reviewer (their needs are in section 6).

---

## 2. The screens as they are now (read in code)

| # | Step today | What HR does | Evidence | Where HR works twice or guesses |
|---|---|---|---|---|
| 1 | Joiner has sent details; status "Submitted" | Sees a blue banner: "It will not fill in the joining date. Type the real first working day — a date in the past marks them absent for every day since." Buttons: **Make their employee record**, **Link the employee record** | `alvoraa_joiner_submission.js:41-57` | The banner is the only warning, and it sits on the **submission** form, not on the Employee form where the date is typed. |
| 2 | Presses "Make their employee record" | Gets a new, **unsaved** Employee form with ten values filled and **no date** | `joiner_to_employee.py` `details_for_a_new_employee` | Types the joining date by hand. Slice 182 fixes this by prefilling today. |
| 3 | Saves the Employee on the Employee form | Nothing connects it to the joiner yet | `link_the_employee` doc: "Nothing here saves an Employee" | **Leaves the Employee form, goes back to the submission.** Nothing on the Employee form says "now go and link it". |
| 4 | Back on the submission: "Link the employee record" | Picks the Employee they just made from a Link box, reads a warning ("this cannot be undone"), presses "Link it" | `linkEmployeeRecord`, `linkItNow` | **Types or picks the same person a second time.** The box is not prefilled with the record they just saved. |
| 5 | Result dialog: "{name} is now an employee" | Reads counts of details and documents copied | `linkItNow` | **No sign-in details anywhere.** Today the joiner's login is *closed* here (`end_the_sign_in`: disabled, role stripped, credential destroyed, mobile number released). The employee has no login until HR sorts it out another way. That is the gap this slice fills. |
| 6 | (Earlier, step 0) "Make the sign-in" | Credentials shown once in a message box: address, "Sign in with", password, finish-by date, contact | `makeSignIn` | The pattern to reuse. It is **one language**, English only, and **tells HR to copy with Ctrl+C**, which does not work on a phone and is awkward on a laptop. There is no Copy button. |

**Fact (read in code):** the login id the joiner types today is **the mobile number or email HR typed in "Signs in with"**, not the opaque `joiner-…@domain` address (`make_sign_in` returns `"username": typed`). So the joiner has already learned one login id. The new name-plus-numbers username is a **second** login id for the same person. That is a source of confusion the message must deal with in one line.

**Fact (read in code):** the portal app is installed as **"Alvora"** from `/hrms-employee` (`field_app_pwa.py`: `PORTAL_APP_NAME = "Alvora"`, scope `/hrms-employee`). A separate field check-in page at `/checkin` has its own install steps, already written in Hindi and English (`www/field-checkin.html:864-885`). Those steps are for Safari on iPhone and Chrome on Android. **They are the wording to reuse**, after native review, not to rewrite.

**Not checked:** what the Employee form looks like when HR saves it (does Save create the login, or does the linking button?). The requirement does not say when the conversion happens. That is the first thing the design has to pin down, because it decides where the message can first appear.

---

## 3. Where HR does work twice, and what to remove

Ordered by what it saves. All are Desk changes.

| ID | Idea | Size | Rung and why cheaper rungs fail |
|---|---|---|---|
| **J1** | **Put the message in the existing "is now an employee" dialog**, with one **Copy message** button and the message in a read-only box. | S | Customisation of `linkItNow`. A new page is not needed: HR is already on this dialog at the moment the login exists. |
| **J2** | **Prefill "Their employee record" in the link dialog** with the Employee HR just saved, or link automatically when the saved Employee came from this submission. Today HR picks the same person twice. | S–M | Needs a decision, because auto-linking removes the "name the person before it cannot be undone" check (082-SEC-6). Prefill keeps the check and removes the retyping. **Recommend prefill, not auto-link.** `⚠ DECISION` for PM/BA. |
| **J3** | **Say on the Employee form that the joining date is today and why it matters**, next to the date, as one line of help text. The blue banner stays on the submission form as agreed. | S | Configuration (field description). The warning is currently on a different form from the field it warns about. |
| **J4** | **Replace "Ctrl+C" with a Copy button** and keep the textarea for people who want to read before sending. | S | Frappe has `frappe.utils.copy_to_clipboard`. [recall — verify the exact name in v16.33.1 before design.] |
| **J5** | **One block, two languages, no setting**: English first or Hindi first? Section 4 argues Hindi first for the frontline majority. | S | There is no language setting to read (Hindi is not live; all 585 users are `en`, memory note `portal-hindi-nobody-set`). |
| **J6** | **After the dialog closes, keep a way back to the message** while the person has not yet changed their password. | M | Because the password is now **the same for everyone**, "shown once" no longer protects anything per person, and losing the dialog costs HR a cancel-and-redo that does not exist for an Employee. Needs the security answer in section 6. |

---

## 4. The hardest problem, stated plainly

**A login id and a password have to cross WhatsApp and be typed correctly on a cheap phone by someone nervous.** Four things break it.

1. **WhatsApp and the phone keyboard change what you typed.** Chrome on Android may capitalise the first letter of a login field. Frappe's login field may or may not lower-case a username. **Not checked.** If `Hemant.bhandari1` is refused where `hemant.bhandari1` works, a nervous person fails on step one. This is a **test the design must include** on a real Android phone.
2. **`@` and `.` are hard on a Hindi or numbers-first keyboard.** `«the shared starting value — withheld, and no longer the design»` has an `@`. A person who reads Hindi more easily may not know where `@` is. The message should say it in words ("the @ sign is on the second keyboard page, press 123 or ?123") only if a test shows people need it. **Experiment, not assumption.**
3. **Look-alike characters.** Name plus numbers can produce `l` and `1`, `O` and `0`. A Hindi reader cannot guess by context. Numbers should be appended in a way that avoids `0`, `1`, `l`, `o`. This is a rule for whoever builds the username, so I am handing it to the BA as an acceptance criterion.
4. **Nervous and non-technical means short, ordered, and forgiving.** Numbered steps. The login id and password on their own lines, with the label in words. A last line that says what to do if it does not work and **who to ring**, with a number.

### The shape of the message (a sketch, not final wording; Hindi is machine-drafted and needs native review)

```
Alvora — आपका लॉगिन / Your login

हिंदी
1. यह लिंक खोलें: <address>
2. यूज़रनेम: hemant.bhandari47
3. पासवर्ड: «the shared starting value — withheld, and no longer the design»
4. पहली बार लॉगिन के बाद नया पासवर्ड चुनें। पुराना पासवर्ड काम करना बंद हो जाएगा।
5. फ़ोन पर रखने के लिए: Chrome में ऊपर तीन बिंदु दबाएँ, फिर “Add to Home screen”
   या “Install app” दबाएँ। होम स्क्रीन पर “Alvora” आइकन मिलेगा।
किसी भी सहायता के लिए फ़ोन करें: <HR name, number>

English
1. Open this link: <address>
2. Username: hemant.bhandari47
3. Password: «the shared starting value — withheld, and no longer the design»
4. After you sign in the first time, choose a new password. The old one stops working.
5. To keep it on your phone: in Chrome press the three dots at the top right, then “Add to Home screen” or “Install app”. You will find an “Alvora” icon.
For any help, call: <HR name, number>
```

What this sketch does on purpose:
- **Hindi first.** Frontline joiners are the harder audience, and the person who reads Hindi first should not have to scroll past English. A joiner who reads English finds it second, under a clear heading. `[ASSUMPTION]` — this is the thing to test.
- **Labels in words, values on their own lines** so the value is easy to long-press and copy.
- **It does not mention the old joining login.** If the person used that, the message needs one extra sentence: "Your earlier joining password no longer works." `⚠ DECISION`: does the person still have anything to remember from the earlier stage? Section 7.
- **No emoji, no bold markers.** WhatsApp's own `*bold*` and triple-backtick monospace could help [recall — verify], but they show up as stray symbols when pasted into SMS. Plain text is the safe default.
- **No warnings in the message that sound like blame** ("do not share your password"). A reminder after the change is the right moment.

**Install wording must match what the person sees.** Chrome on Android shows either "Install app" or "Add to Home screen", depending on version and on whether the page passed Chrome's install check. The existing field page already says both. **Not checked on a real phone this run.** `⚠` The design run must look at the live menu on the cheapest Android phone available and fix the words to what is there. iPhone users get "Add to Home Screen" through the Share button in Safari, and Chrome on iPhone behaves differently. The requirement says Chrome. **Question to ask HR/Surbhi:** do any DTC or PPJ joiners use an iPhone? If yes, one extra Hindi-and-English line is needed.

---

## 5. Competitors' whole products

**Read, 16 Dec 2026, from vendor help pages. No trial accounts. Nothing here is "seen".** I found nothing on BambooHR and Darwinbox in this run: those two are **not checked**.

| Product | What they do at "candidate becomes an employee" | Label |
|---|---|---|
| **Keka** | Admin ticks "Invite employee to login" while creating the employee. It only appears if a **work email** was entered. The employee gets an email and sets their own password. If the invite was skipped, an Invite button is on the profile later. Admin can **Resend Invite**, singly or in bulk filtered by login status. **With no work email, the admin uses "Generate Password"** (auto or typed) and **shares the username and password with the employee by hand.** Login by mobile OTP exists. | read, [Keka help: inviting employees](https://help.keka.com/admin/invite-employees-to-keka), [resend invite](https://help.keka.com/hc/en-us/articles/39946524081297-How-to-resend-invite-to-an-employee-on-Keka), [login guide](https://keka.freshdesk.com/support/solutions/articles/84000381677) |
| **greytHR** | Admin sends credentials from an **Invite Employees** page, by email or **SMS**, and can filter "Not yet sent". The username is the **Employee ID**. First sign-in with the given password, then change it. The mobile app logs in by OTP, or by web address, or SSO. If a password is lost, the admin **generates a temporary password and the employee sets a new one at next sign-in**. | read, [first login](https://greythr.freshdesk.com/support/solutions/articles/1060000051304-how-can-employees-log-into-their-greythr-ess-portals-for-the-first-time-), [mobile app methods](https://greythr.freshdesk.com/support/solutions/articles/1060000059684-what-are-the-various-authentication-methods-for-logging-into-the-greythr-mobile-app-) |
| **Zoho People** | Two ways to create an employee: an **invitation** by email, or a direct method. Admins can add people without inviting them yet. Zoho's own pages did not make the password step clear. | read, [Zoho People API: adding employees](https://zoho.com/people/api/adding-employees.html); password step **not confirmed** |
| **Darwinbox, BambooHR** | **Not checked.** | — |

**What they do well, that we can use**
- **Login status you can filter on** (Keka, greytHR: "Not yet sent"). HR can see who has not got a login yet or not signed in. We can start with one line on the submission form ("Login not used yet") rather than a list. `[ASSUMPTION]` that HR needs more than this at slice size.
- **A lost password is a re-issue, not a support ticket** (greytHR). The employee sets a new one at next sign-in. This is what J6 is for.
- **Admin hands over credentials by hand when there is no work email** (Keka). Our whole audience is in this case, so our default is their fallback.

**What we deliberately do not copy**
- **Email-first invites.** The first client tenant has no mailbox on the login domain (memory: `tenant-login-domain-has-no-mailbox`, a password can never be emailed there), and frontline staff rarely check email. WhatsApp copy-and-send is correct for us.
- **Employee ID as the login** (greytHR). We do not know the employee ID on the joiner's first day and it is not a name they carry. Surbhi chose a name plus numbers.
- **OTP-only login** (Keka, greytHR mobile). It needs reliable SMS and a working number. Not in this slice's scope.
- **A "send all pending" bulk button.** It sends the same shared password to many people in one click, which raises the risk in section 6 and is not asked for.

---

## 6. ⚠ DECISION (security) — the shared-password window

**Decision needed:** how long the shared password `«the shared starting value — withheld, and no longer the design»` may stay valid for a person who has not yet signed in.
**Context:** Surbhi decided on a fixed password with a forced change at first sign-in. I do not challenge that. This is about the gap *before* that first sign-in.
**Conflict:** Privacy and security (top of the ladder) against the simple message she asked for.
**Who is affected:** every joiner between "HR links them" and "they sign in", and the tenant (the account type carries Employee data, including pay).
**Why it matters:** the message **teaches everyone who receives it the password** (every joiner, forever). The login id is name plus numbers, so it is partly guessable. A joiner who gets their own message can try other people's usernames. Frappe's own failed-login lockout slows this but it does not remove it. **I could not check what lockout this site has.**
**Options:**
1. **Accept as asked.** Simplest. Leaves the window open until each person signs in.
2. **Time-limit it:** if the person has not signed in within N days, the password stops working and HR re-issues. Closes the window. Costs one rule and one sentence in the message ("Sign in before 23 Dec").
3. **Hold the login disabled until HR presses a "Send login" step.** Narrows the window to the time between sending and first use. More clicks.
**Recommendation:** option 2, with N matching the joining window the tenant already uses (`alvoraa_joiner_link_days`, default 7, read in `make_sign_in`). It reuses an existing number and needs no new setting. **Not my call.**
**Risk if it waits:** shipped as asked, the "forced change" protects the first user of a login and leaves everyone else's unclaimed account exposed.
**Owner:** `hrms-security-privacy-engineer`, then the user.

**Related, `⚠ COMPLIANCE`:** name-plus-numbers puts names in logs and user lists. Surbhi accepted this by name (requirements doc). The UX consequence is only that **no screen, export or error should show a username next to a reason or a status that identifies a person more than the name already does.** Nothing here asks for that.

---

## 7. Persona by persona

| Persona | Idea | Job it serves | Evidence | Size |
|---|---|---|---|---|
| **HR Manager** | **J1** the message in the existing "is now an employee" dialog, with a Copy button | "Give me one block to send; do not make me assemble it" | `makeSignIn` is the pattern; no Copy button today | S |
| HR Manager | **J2** prefill the Employee in the link dialog | Stop picking the same person twice | `linkEmployeeRecord`: the Link field is empty | S–M |
| HR Manager | **J3** one line of help on the joining-date field itself | The warning is on the wrong form | Banner at `alvoraa_joiner_submission.js:41-57` | S |
| HR Manager | **J6** a way back to the message until first sign-in, and a state line on the submission ("Login not used yet" / "Signed in on 22 Dec") | A lost message must not mean starting again | greytHR re-issue; Keka resend | M |
| HR Manager | **Name the failure in words**: if the username switch is off at this tenant, the block says so and says who turns it on (as the mobile-number case already does in `make_sign_in`) | No button that fails on click | `make_sign_in` has this exact pattern | S |
| **Employee / joiner** | **Message, Hindi first, then English, one block** (section 4) | Types the right thing first time, on a cheap phone | Field page already has Hindi install steps | S |
| Employee / joiner | **The change-password page in the portal's own look and words** instead of Frappe's `/update-password` | The first screen after typing the password must not be English-only | PF14, recorded 31 Oct 2026 | M — `⚠ DECISION` for PM: this is the one place a new screen could be argued, and the case is **real**, but it grows the slice. I recommend asking Surbhi whether to do it in 181 or log it as a follow-up, rather than quietly doing either. |
| Employee / joiner | **First sign-in lands somewhere that says what happened**: a line saying the password is now theirs and where to find "Alvora" on the home screen | Confirms it worked | `_portal_home_for` after `/update-password` (code path, not seen) | S |
| **CXO** | **No new screen, nothing to see.** One consequence: the tenant is told in words that turning on username sign-in lets **every** user sign in with a username, and which tenants have it on. That is a decision made once, per site, not a feature | One trustworthy fact about how people can sign in | Requirement 5 and 6 | — |

**One-way rule:** nothing here makes HR's job easier by hiding something from the employee. The message **is** what the employee sees first, so it is written for them, not for HR.

---

## 8. Things not to build here (the "not in this slice" list, for Surbhi to choose from)

- A new portal screen for HR to manage logins. Desk dialog is enough.
- A bulk "send logins" action.
- Email or SMS delivery of the message (she chose WhatsApp copy).
- A language setting per person (Hindi is not live; the message carries both).
- A list of "who has not signed in yet" across people. Start with one line per row.
- The username backfill for live sites (requirement 6) has **no UX at all**. It is a data change with a dry-run report. The only UX point: the report must show the number it would set, the number that would collide, and the number already set, **before** any write, in plain words for Surbhi.

## 9. Open questions, with a default

| # | Question | Why it changes the design | My default |
|---|---|---|---|
| Q1 | When is the login converted: when HR saves the Employee, or when they press Link? | Decides where the message can first appear | Press Link (the dialog already exists, and "Nothing here saves an Employee"). |
| Q2 | Is `«the shared starting value — withheld, and no longer the design»` accepted by this site's minimum password score? | If refused, the plan fails at first save | Not checked; the requirements doc flags it too. |
| Q3 | Does the login field accept a mixed-case username a phone keyboard has capitalised? | A fail on step one | Not checked. Test on a real Android phone. |
| Q4 | Do any joiners use an iPhone? | One more install line | Ask. Android Chrome only until told. |
| Q5 | What does the joiner still hold from stage one (the old login), and what does the message say about it? | Two logins for one person confuses | One sentence: the earlier joining password no longer works. |
| Q6 | Is the message re-openable after the dialog closes? | J6; depends on section 6 | Yes while the person has not signed in; no after. |
| Q7 | Who is the named contact in the message? | A nervous person needs a real number | `hr_contact()`, as `make_sign_in` already does. |

## 10. Subtract pass

Removed from this document: a competitor table row for Zoho's temporary-password claim (not confirmed), a "login status list across the company" idea, and a CXO dashboard idea. Kept J1–J6 because each answers a step HR does twice or a risk to the joiner. Nothing here is a prototype, and none of it is approved.
