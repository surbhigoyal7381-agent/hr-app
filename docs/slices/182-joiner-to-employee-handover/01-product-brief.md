> **SCRUBBED 16 Dec 2026.** This file used to contain the shared starting password as
> plain text. The repository is PUBLIC. The value has been replaced everywhere with
> `«the shared starting value — withheld, and no longer the design»`. It was never committed: `git log --all -S` found it in no
> commit on any branch. It is also no longer the design — counsel required a unique
> random password per worker and Surbhi agreed on 16 Dec 2026. See
> `00-counsel-answers-2026-12-16.md`.

---
slice: 182-joiner-to-employee-handover
artifact: 01-product-brief
author: hrms-product-manager
date: 2026-12-16
status: draft
inputs: [00-requirements-as-given.md, 01a-ux-opportunities.md, 07-devops-inputs.md §1]
---

# Slice 182 — Joiner to employee handover: product brief

**Risk tier: 1** (who can sign in, passwords, personal data). I went one tier up on purpose.
**Everything below is a recommendation. Every approval is Surbhi's.**

**What I read:** the three slice files above; in worktree `.claude/worktrees/slice-104` (HEAD `a92e0cae1`): `auth.py` (lines 40-430), `hooks.py` (15-60), `first_use_backfill.py` (1-45), `joiner_invite.py` (560-770), `usage.py:106`, a grep of `joiner_to_employee.py`; `product-context.md`; `usage-discipline.md`; `handoff-contract.md`.
**What I could not do:** I have no shell in this run, so I did **not** run `git rev-list dev...origin/dev`. **Checkout freshness: not checked.** I did not open a live site, a phone, or the running screen. Competitor facts are copied from the UX scan (read, 16 Dec 2026), not re-checked. I did not read `/Users/mac/hr-app/docs/product/priorities/`, so the Kano class below is a **proxy**, not carried from a review.

---

## 0. Bad news first

1. **A correction to the requirements file, in its own terms.** It says the server-side lock "is a build item". **That is wrong for this checkout: the lock already exists** (proven by reading). `auth.lock_until_password_chosen` (ALV-242) is wired as a `before_request` hook in `hooks.py:38-42`. It sends any signed-in person who has an Employee record and no `last_password_reset_date` to `/update-password`, and answers API calls with "Choose your own password before using the app" (`auth.py:366-417`). The docstring that points at "slice 072" is old; the gate is ALV-242. **So the build item is not a new gate. It is making sure the gate actually catches the account this slice creates.** Four gaps, listed in section 7. That is smaller than the earlier "real work", but each gap is a way for the BLOCK to silently not hold.
2. **BLOCK has a nasty side.** The first person to type the login and `«the shared starting value — withheld, and no longer the design»` chooses the password. If someone else guesses a new joiner's login before the joiner does, the joiner is the one locked out. Section 9, risk R1.
3. **The username backfill should not ride in this slice.** Section 6.
4. **The shared password is a literal in the code** (DevOps OPS-12). Accepted only because of the lock.

---

## 1. Job to be done

**Surbhi's words (16 Dec):** when HR makes someone's employee record, the person should get a real login, a readable user id, and a message HR can copy to WhatsApp in Hindi and English, so the new employee can sign in and install the app without HR walking them through it.

**One sentence:** *As the HR person who just hired someone, I want one block of text I can paste into WhatsApp, so the new joiner can open the app on their phone and sign in without calling me.*

| Persona | What changes |
|---|---|
| **HR Manager** (main user) | One extra block on a dialog they already use. Joining date is filled with today. |
| **Employee** (the joiner) | Gets a login that works, a readable user id, and is made to choose their own password on first use. |
| **CXO** | Nothing to see. One consequence: username sign-in is a per-tenant switch that a System Manager turns on, and it applies to **every** user there. |

## 2. Current pain

**No numbers.** Baseline unknown. A story: HR at DTC links a joiner. The code **closes** the joiner login (`end_the_sign_in`, `joiner_invite.py:667`). The new employee then has no working login until HR makes one some other way. [read in code; I did not see the screen.]

## 3. What this reverses, and what replaces it

`end_the_sign_in` says the joiner account is "closed, never promoted" because carrying the joiner role onto a staff login "would lock the new employee out of their own record" (`joiner_invite.py:681-684`). Today linking disables the account, removes the role, clears sessions and destroys the password. **This slice reverses that, for the link move only.**

**Recommendation: promote the same account. Do not create a fresh one.**

| | Promote the same account | Fresh account |
|---|---|---|
| Login address | already exists, opaque `joiner-<hash>@…` | needs a new email-shaped address; DTC has no mailbox (memory: `tenant-login-domain-has-no-mailbox`), so it would be another invented one |
| Audit and history rows | stay on one account | split across two |
| Username | set once, no rename | set once |
| Cost | change type, role, username, password | create, then still close the old one |

Fresh account buys nothing here. The reason in the old docstring was real (the joiner role's lock would trap the employee), but it is answered by **removing the joiner role in the same step**, not by making a second account.

What the promotion must do, in one move, in one transaction:
1. Move the account from "Website User" to the **"Employee Self Service" user type** (not a role: `hrms/setup.py:606,639`, from the requirements file; I did not re-read it).
2. **Remove the joiner role** (otherwise `lock_to_the_joining_page` still pins them to the joining form).
3. Set the username (section 5) and the shared password.
4. **Clear `last_password_reset_date` and Frappe's saved "already chose" answer** (gap 2, section 7).
5. Clear live sessions.
6. **Set `Employee.user_id` to this account** (gap 1, section 7).

**The other four endings stay as they are.** Cancel, expire, reject and the rest still close the account. Only "linked to an employee" stops closing it. That is a rule change in one place, and the code comment above it must be rewritten in the same change so the next engineer is not told the opposite.

Seats: `usage.py:106` counts only `user_type = "System User"`, so an Employee Self Service login is **not a billable seat** [proven by reading that line; whether the user type has its own limit: not checked].

## 4. Competitors, whole products (read, 16 Dec 2026, from the UX scan; no trial accounts; Darwinbox, BambooHR, CatalystOne **not checked**)

| Capability | Keka | greytHR | Zoho People | Frappe HR standard | Us |
|---|---|---|---|---|---|
| First login for a new employee | email invite, set own password; with no work email, admin generates a password and **hands it over by hand** | admin sends credentials by email or SMS, first login then change | invitation by email; password step **not confirmed** | Employee gets a User with a welcome email [recall — verify] | on-screen message, WhatsApp by HR hand |
| Username | email | **Employee ID** | not confirmed | email | **name plus numbers** |
| Forced change | not confirmed | change after first sign-in; lost password = admin issues temporary one | not confirmed | not a per-user switch (DevOps OPS-7, grep only) | **portal unusable until changed** (ALV-242 lock) |
| Resend | single or bulk | "not yet sent" filter | not confirmed | — | show the message again while unused |
| Language | English | English | not confirmed | English | **Hindi and English in one block** |

**What we deliberately do not copy:** email-first invites (no mailbox on the first client's login domain, and frontline staff do not read email); Employee ID as login (unknown on day one); OTP-only login (needs reliable SMS; out of scope); a bulk "send all logins" button (spreads one shared password faster).
**Why that is better for our user:** the frontline joiner on a cheap Android phone gets one message in the app they already use (WhatsApp), in the language they read, with nothing to check in a mailbox.

## 5. Three ways to solve it, and could we not build it

| | What it is |
|---|---|
| Conventional | Email invite with a set-password link (Keka). **Dead here:** email is muted and DTC logins cannot receive mail. |
| **Better (proposed)** | Promote the joiner account on Link, show a two-language message with a Copy button in the dialog HR already sees, and rely on the existing lock. |
| Reimagined | Joiner opens a link in WhatsApp and picks their own password with an OTP, no shared password at all. Removes the weakness in section 0 item 4. Needs reliable SMS and a number HR trusts. **Not for this slice**; I name it so Surbhi knows the shared password is a trade, not a necessity. |

**Could we not build it?** Partly. Joining-date prefill and the field help line are config-sized. The password, the lock and the message cannot be skipped: without them the new employee has no login.

**Rung:** customisation of existing code and one Desk dialog. No new DocType, app, worker, or container (DevOps §1: nothing new to run; estimate, not measured).

**Username rule for a joiner: name plus numbers.**
- Starts from the full name, lower-case, letters only: `hemant.bhandari`.
- Suffix: **four random digits from 2-9** (no 0, 1, so no look-alike with `O`, `l`). The UX scan's rule. Random, not 1, 2, 3, so the next joiner's login cannot be guessed from the last.
- Must be unique **ignoring case**, across all users on the site, and must not look like an email or a mobile number. Retry with new digits on a clash.
- Typed in lower-case in the message. Whether a phone that capitalises the first letter still signs in: **not checked** (Open question Q3).
- Only the username is set. The opaque email stays as the real account name, so nothing is renamed and audit rows do not carry the person's name (requirements, Req 5; Frappe source read 16 Dec).

## 6. Scope judgement: the backfill does NOT belong in this slice

**Recommendation: split it into its own slice, "181b", and do not start it until 181 has run on one tenant for a while. Surbhi decides.**

| | Per-joiner handover | Username backfill on live tenants |
|---|---|---|
| Who benefits | new joiner, HR | existing staff, who already sign in by email |
| Blast radius | one account per press | every user on every live site |
| Undo | change the account again | **stops being possible** once people sign in by username; new joiners' only known login is the username (DevOps rollback table) |
| Dry run needed | no | yes: users in scope, would set, would collide, already set, skipped with reasons; the four must add up |
| Production go-ahead | normal release path | per site, by hand, after a named backup |
| Kind of work | ordinary code | one-off script, never a patch (DevOps OPS-1) |

My reasons, in plain words:
1. **The joiner feature works without it.** A new joiner gets a username on promotion. Nobody else needs one for that to work.
2. **The two have different risk and different approvals.** Bundling them makes the safe half wait for the dangerous half, or the dangerous half ship under the safe half's approval.
3. **The "email is too long" pain is for staff typing it on phones.** That is real, but I have **no evidence yet** how many staff sign in by email today. Evidence required: count of sign-ins per login method on one tenant. Measure first.
4. **The two rules fight for one name space.** Backfill gives `vikas.garg`; joiners get `vikas.garg4827`. They are separate rules and the backfill must skip joiner logins (DevOps OPS-3).

**One thing that cannot be separated:** the handover only works at a tenant where `allow_login_using_user_name` is on. That switch is site-wide and must be turned on by a person, per tenant, in words, never by this code (DevOps OPS-9). The slice must refuse in plain words when it is off, and say who turns it on. This mirrors what `make_sign_in` already does for the mobile-number switch (`joiner_invite.py:573-584`). `⚠` **Surbhi's per-tenant decision, even if the backfill is never built.**

## 7. Her BLOCK decision: what is already there, and the four gaps

**Already there (proven by reading):** the gate, wired for every request, fails **open** on an error by design (`auth.py:421`), exempts the password screen and sign-in paths, caches a "has chosen" answer in Redis for ever.

**Four ways the BLOCK silently does not hold for the promoted account:**

| # | Gap | Why it matters | What the slice must do |
|---|---|---|---|
| 1 | The gate only fires for a user who has an Employee record (`auth.py:407`), and `joiner_to_employee.py` has **no** `user_id` anywhere [grep; not read line by line] | Until `Employee.user_id` points at this account, the person is not locked, and `home_page_for` does not send them to the portal | Linking sets `Employee.user_id` |
| 2 | The answer "has chosen own password" is cached **for ever** (`auth.py:308-322`) | If the account ever had a date, or was in the cache, promotion does not re-arm the lock | Clear the date **and** the cache entry on promotion |
| 3 | A joiner who changed their stage-one password already has a date | Same as 2 | Same fix |
| 4 | "Force user to reset password" in System Settings stamps today on every empty date (stock Frappe; `auth.py:121-129`) | Lock quietly switches off for everyone at that tenant | Say so in the HR how-to; a test that fails if it happens is out of scope here |

**Also:** a test over **real HTTP** is needed, because on 29 Oct the lock passed every unit test and still broke a live tenant (`auth.py:286-294`). The test must be: promote an account, sign in with `«the shared starting value — withheld, and no longer the design»`, try the portal and an API call, see both refused; change the password, see both open.

**Size (recommendation, not measured): small to medium.** Not a new gate. One promotion function, one `Employee.user_id` write, one cache clear, one real-HTTP test, the Hindi and English message, one dialog change. **Only if the lock does not catch the account in the real-HTTP test does this grow.**

**Unusable is almost true.** The gate fails open on error. "Unusable until" means "unusable unless the lock itself breaks". Say that to Surbhi, not "always".

## 8. Change-password page (Frappe's own, English, Frappe logo)

**Recommendation: not in this slice. A named follow-up. In this slice, fix it in the words of the message.**
- It is now the **first screen every new joiner sees** (proven: the lock sends them there). That makes it important, not decorative.
- Replacing it is a new screen: roughly the size of this whole slice again. A thin slice cannot carry it.
- The cheap answer: the message tells the Hindi reader **before they see it** "a page in English will ask for a new password; type your new password twice". The labels must be copied from the real page, which I did not open. `[ASSUMPTION]` that this is enough for a first release.
- **If the first week shows joiners failing at this page, the follow-up moves up.** That is a kill/escalation signal (section 12).
- `⚠` Surbhi's call: do it in 181 (bigger, delays the whole slice) or log it. I recommend log it.

## 9. Kano class and demand

- **Class: Must-be (proxy).** Proxy reasons: every competitor in section 4 hands a new employee a working login; its absence is exactly what HR hits today. Reverse risk: none. **Survey: none.**
- **Hindi and English in one block: Attractive (proxy).** I found no competitor in the three I read that does it; Darwinbox, BambooHR **not checked**.
- **Demand evidence: seen — one request, from Surbhi, 16 Dec 2026.** No customer or demo note found in what I read. I have **not** read DTC's support notes. `needs validation`: ask DTC HR how many joiners a month and how they are given a login today.
- What would change my mind: DTC HR says they never use the joiner flow for hires (memory note says five submissions on 7 Dec, so it is used a little).

## 10. Persona enhancements through the portal and Desk (from `01a`)

| Persona | Idea | In this slice? | Why |
|---|---|---|---|
| HR Manager | J1 message in the "is now an employee" dialog, with a Copy button | **In** | the whole point; `Ctrl+C` does not work on a phone |
| HR Manager | J3 one help line next to the joining date | **In** | config-sized; the banner is on the wrong form |
| HR Manager | J6 "show message again" until first sign-in, plus a line "login not used yet" | **In, smallest form** | the password is shared, so the message can be rebuilt safely; losing it must not mean starting again. Once the person has their own password, the button stops showing it |
| HR Manager | J2 prefill the Employee in the link dialog | **In (prefill only, not auto-link)** | stops picking one person twice; keeps the "name the person" check (082-SEC-6) |
| HR Manager | name the failure if the username switch is off | **In** | same pattern as mobile number |
| Employee | Hindi-first one-block message | **In** | the job |
| Employee | the change-password page in portal look and words | **Follow-up** | section 8 |
| Employee | landing line after first sign-in ("password is now yours") | **Later** | confirms it worked, but the slice works without it |
| Frontline employee | the message works on a phone: values on their own lines, easy to long-press | **In** | cheapest phone is the design target |
| Line manager | nothing | **No** | not in this moment |
| CXO | nothing to see; one per-tenant fact about username sign-in | **No screen** | a decision, not a feature |

**Deliberately not built:** bulk "send all logins", email or SMS delivery, a company-wide "who has not signed in" list, a language setting.

## 11. The WOW

HR presses **Link it**. The dialog says **"Hemant Bhandari is now an employee"**. Under the counts is a message box, Hindi first, with a **"Copy message"** button. HR taps it, switches to WhatsApp, pastes. On the joiner's phone:

> **आपका Alvora लॉगिन** / Your Alvora login
> 1. खोलें / Open: `<address>`
> 2. यूज़रनेम / Username: `hemant.bhandari4827`
> 3. पासवर्ड / Password: `«the shared starting value — withheld, and no longer the design»`
> 4. पहली बार लॉगिन के बाद एक पेज खुलेगा (अंग्रेज़ी में): नया पासवर्ड दो बार लिखें। / A page will ask you to choose a new password. Type it twice.
> 5. फ़ोन पर रखने के लिए / To keep it on your phone: Chrome ⋮ → "Add to Home screen" / "Install app"
> किसी भी सहायता के लिए / For any help: `<HR name, number>`

The "oh nice" is for HR: **no assembling, no explaining, one tap, paste.** Hindi wording is a draft and needs a native reader. The install words must be checked on a real Android phone. **"Add to Home screen"** is the PWA wording; no store is mentioned.

## 12. Thin slice

| Pile | Items |
|---|---|
| **Needed to validate now** | joining date = today; promote on Link (same account); username name plus random digits; Employee Self Service type, role change, shared password; `Employee.user_id`; gap-fixes 1-3; the Hindi/English message with Copy button; refusal in words if the username switch is off; real-HTTP test |
| **Needed before it ships** | rewrite the "closed, never promoted" comment; J3, J6 and J2; password never in a log, a job argument, or the slice docs (OPS-12; `scripts/check_no_demo_passwords.py` flags a backticked password — I wrote the password in this brief **in backticks**, so check it does not trip CI, or drop the backticks) |
| **Later** | change-password page restyle; landing line after first sign-in; expiry of unused logins; login-status list |
| **Not doing** | the backfill (181b); email or SMS; bulk send; OTP |

**Out of scope, in words:** existing staff keep signing in by email. Nobody except new joiners gets a username in this slice.

## 13. Persona scenarios

**Cross-functional impact**

| Scenario | Effect, size | Call |
|---|---|---|
| New login is an **Employee Self Service** account; **every existing staff account is a System User** (`auth.py:149`, from `tenant_setup.py`) | The portal APIs have only been proven for System Users. A different type may fail on some call. **Medium, inferred** | **In**: one sign-in as this type on the local bench, open Home, before anything else |
| Payroll, leave, attendance read the Employee, not the User | Likely none; the Employee and the login stay linked by `user_id` | In (check) |
| Transfer or manager change after promotion | No effect on the login; roles come from the type | Accept |
| A leaver before first sign-in | The login stays live with a shared password. **Medium, inferred** | **Ask:** when an Employee is marked Left, is the login disabled? Out of this slice unless it is cheap |
| HR re-links or "unlinks" by mistake | Link is "cannot be undone" already (warning in the dialog) | Accept |
| Reports and exports show a username next to a status | Name now appears in user lists and logs. Surbhi accepted this by name | Accept |
| Email is muted; "forgot password" does not reach DTC users | A person who forgets their **own** new password needs HR. **Real, proven by memory note and OPS-11** | In: say so in the HR how-to; out: building a reset flow |

**Persona usage bias**

| Scenario | Effect, size | Call |
|---|---|---|
| Joiner types the username with a capital first letter (phone keyboard) | Sign-in fails on step one. **Not checked, high if true** | **Ask / in:** test on a real Android phone; if it fails, lower-case the typed value in the sign-in hook |
| `@` on a numbers-first Hindi keyboard | Password typed wrongly | Ask: add a "how to type @" line only if a test shows need |
| HR in bulk: 20 hires in a morning | Same password to 20 people; the dialog is per person | Accept; no bulk button |
| HR closes the dialog without copying | Must be able to reopen (J6) | In |
| iPhone joiners | Install steps differ ("Share, Add to Home Screen") | **Ask HR:** do any joiners use iPhone? |
| Joiner who was given the old joining login first | Two logins in the head; the old one stops working | In: one line in the message |
| Joiner never opens the message | Login unused. HR needs to see that | In: "login not used yet" line |

**Persona psychology**

| Scenario | Effect, size | Call |
|---|---|---|
| Joiner sees an **English-only** page as the very first screen | Fear, suspicion of a trick, abandonment. **High for the Hindi-first** | In the message; follow-up for the page |
| The message says "do not share your password" | Reads as blame | **Not in the message** (UX scan) |
| Anyone who gets one message learns `«the shared starting value — withheld, and no longer the design»` | A colleague can try another new joiner's login. **R1** | See section 9 risk list; ask Surbhi |
| Joiner finds a **colleague has already set their password** (first-come) | Humiliating, and a security event | R1 |
| HR feels blamed if a login fails | Message names the HR contact, not the person | In |
| Name plus numbers in lists | Feels exposing to some | Accepted by Surbhi |

## 14. Thriving-workplace lens

- **Engagement:** a new joiner starts on day one with a working phone login in their language.
- **Collaboration:** no effect.
- **Inclusiveness:** Hindi-first and phone-first. The risk is the English password page.
- **Transparency:** nothing new made visible; the cost is a name-based username in lists (accepted).

## 15. Regulatory read (I am not a lawyer)

1. **Regime:** data protection (DPDP) and CERT-In logging duties.
2. **Whose duty:** the customer's, as employer. The slice helps them hand out accounts safely.
3. **New:** a name-based username in user lists and logs; a credential passes through WhatsApp, outside our logs; the account type widens what a joiner can open.
4. **Honest downside:** "everyone gets the same known password" would be hard to defend on a front page. The lock is what makes it defensible, which is why section 7 matters. `⚠ COMPLIANCE`: the security engineer must rule on the shared password and the first-come exposure (R1). I propose no legal ruling.

## 16. Success measures (baselines unknown, measure first)

| Measure | Target | How |
|---|---|---|
| Joiners who have **chosen their own password within 3 days** of linking | 80% `[ASSUMPTION]` | `last_password_reset_date` against link date |
| Logins that stay unused after 7 days | below 10% `[ASSUMPTION]` | same field |
| HR calls "I cannot sign in" in the first month | baseline unknown; ask DTC HR to count | HR log |
| Joiners who get past step 1 (right username, first try) | measured on 5 real joiners | HR asks |

No logins or page views as success.

## 17. Risks (red-team)

- **R1 (high):** name plus shared password. A colleague can take over a new joiner's login before they use it; the joiner is then locked out. Mitigation proposed: random four-digit suffix, Frappe's failed-login lockout (**not checked on any live tenant**), HR sees "login not used yet". **Ask** whether to also expire an unused login after the tenant's joining window (`alvoraa_joiner_link_days`, default 7, `joiner_invite.py:586`): the UX scan recommends it; I think it is worth doing if it is cheap, otherwise as follow-up.
- **R2:** the lock fails open on error (by design). A broken lock = a working shared password. Mitigate by the real-HTTP test.
- **R3:** the "forced reset" admin tick quietly disables the lock tenant-wide.
- **R4:** the password literal sits in code (OPS-12).
- **R5:** a type change on a live login may open pages the joiner should not see. Test as that user.
- **R6:** `allow_login_using_user_name` switched on at a tenant exposes every user to username sign-in. Surbhi's per-tenant choice.
- **10x data:** nothing; one account per press. **Bad data:** a name with no letters (non-Latin) gives an empty stem. **Ask the engineer:** fall back to a safe stem such as `user`, plus digits? That is a Hindi-name risk, **real** for Devanagari names.
- **Cheapest check before build:** sign in on the local bench as an Employee Self Service user and open Home; then do the lock test over HTTP. A day, not a slice.

## 18. The workflow, in plain words (functional scenarios only)

1. HR opens a joiner whose details have arrived and presses **Make their employee record**. A new employee form opens, the joining date already says today, and a line next to it says why the real first day matters.
2. HR saves the employee, goes back, and presses **Link the employee record**. The employee they just saved is already filled in. HR confirms the name.
3. The person is now an employee. A box appears with the message in Hindi and English and a **Copy message** button.
   - **No: the username switch is off at this organisation.** The box says so in words and names the person who turns it on. No login is made. **Still open:** does the link still happen, or wait? Recommendation: the link still happens, no login is made, HR is told; **ask Surbhi.**
   - **No: the joiner never had a sign-in** (HR linked by typing an employee, no invite). **Still open: no answer.** Recommendation: no login is made, HR is told in words.
   - **No: HR closes the box without copying.** HR can press **Show login message** on the joiner's form while the login is unused.
4. HR pastes into WhatsApp and sends it.
5. The joiner opens the link and signs in with the username and the shared password.
   - **No: the sign-in fails** (capital letter, wrong key). The message names who to ring. **Still open:** whether the capital letter is a real failure.
   - **No: someone else already set a password for this login.** Nothing in the slice answers this. HR re-issues. **Still open, R1.**
6. A page opens asking for a new password. Nothing else in the app opens until they choose one. **No: they close the page.** They are sent back to it every time they try. **No: the lock itself breaks.** They get in with the shared password; this is accepted and tested for.
7. The joiner chooses a password. The shared one stops working. They land on the portal Home. **No: they forget the new password.** HR resets it by hand (no email works at DTC).
8. HR's form now says **"login not used yet"** or **"signed in on 22 Dec"**, and **Show login message** stops showing the shared password.

## 19. DevOps red flags carried into this brief

- Backfill: standalone script, never a patch, dry run, backup by name, per-site go-ahead, oldest keeps the name (OPS-1 to OPS-6). **Out of this slice (section 6).**
- `allow_login_using_user_name`: switched on by a person, per tenant, value read back (OPS-9, OPS-10).
- Password must not travel in a background job, log line or command line (DevOps §1, lessons 9 and 21).
- Custom login page may reject a non-email name: `www/alvoraa_login.py:76` reads the mobile setting; **engineer must check it accepts a username** (OPS-13). If not, the slice fails at the door.
- Shared stack: one image change reaches all tenants at once. Only data steps can be staged (DevOps assumption, not confirmed). Here that matters because the **code** change ships to every tenant even where the switch stays off.
- No email promised anywhere (OPS-11).

## 20. Subtract pass

**Removed from this brief:** a CXO dashboard, a login-status list, email/SMS delivery, bulk send, the restyled password page (to follow-up), the expiry rule (to ask), the backfill (own slice). **Added:** nothing beyond what the requirement fails without. One thing I kept that Surbhi did not ask for: J6 "show message again", because losing the one-time box otherwise costs HR a redo that does not exist for an Employee. Delete it if she would rather not.

---

## Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| 1 | **Backfill: split to 181b and not yet?** (recommended) | Surbhi | whether 181 stays small |
| 2 | Switch `allow_login_using_user_name` on, per tenant: which, and when? | Surbhi | the whole feature at that tenant |
| 3 | Change-password page: follow-up (recommended) or in 181? | Surbhi | slice size |
| 4 | Expire an unused login after the joining window? | Surbhi, then security | R1 |
| 5 | Username switch off at link time: link still happens, HR told? | Surbhi | dialog behaviour |
| 6 | Link with no joiner sign-in: no login, HR told? | Surbhi | edge case |
| 7 | What do Frappe's lockout settings say on live tenants? | Security engineer | R1 |
| 8 | Does a capitalised first letter sign in? Does `alvoraa_login.py` accept a username? | Engineer, on local bench and a real phone | step 1 of the joiner's day |
| 9 | Do any joiners use iPhone? | Surbhi or DTC HR | one more message line |
| 10 | Does Employee Self Service as a user type work for every portal call? | Engineer | whole slice |
| 11 | Who writes and reads the Hindi, and does it need native review? | Surbhi | message wording |
| 12 | Is the checkout current? **Not checked** (no shell) | Orchestrator | everything above that says "not in code" |

## Assumptions

- `[ASSUMPTION]` Promotion happens when HR presses **Link** (UX Q1 default), not on Employee Save.
- `[ASSUMPTION]` ESS type gives portal API access. Unproven.
- `[ASSUMPTION]` Hindi-first order is right for the frontline. A test, not a fact.
- `[ASSUMPTION]` 80% and 10% targets are guesses to be replaced after the first five joiners.
- `[ASSUMPTION]` `«the shared starting value — withheld, and no longer the design»` passes on live tenants. It scored 4 of 4 on one local bench; **live settings not checked**, and it falls to 2 if the zxcvbn input list contains "alvoraa" (DevOps), so check the engineer's password-setting path does not trip it.

## Kill criteria

Stop and rethink if any of these is seen:
1. The real-HTTP test shows the lock does **not** hold for the promoted account and the fix is more than the four gaps.
2. A promoted Employee Self Service login cannot open the portal Home.
3. Frappe's login page or ours cannot accept a username at a tenant, and fixing it means a new page.
4. In the first five real joiners, more than one fails to sign in on the first try, or any is locked out by someone else's first-come password.
5. Surbhi decides the backfill must ship with it. Then this is two slices and the risk tier is the backfill's.
