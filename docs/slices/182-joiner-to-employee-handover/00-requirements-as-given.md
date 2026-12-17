> **SCRUBBED 16 Dec 2026.** This file used to contain the shared starting password as
> plain text. The repository is PUBLIC. The value has been replaced everywhere with
> `«the shared starting value — withheld, and no longer the design»`. It was never committed: `git log --all -S` found it in no
> commit on any branch. It is also no longer the design — counsel required a unique
> random password per worker and Surbhi agreed on 16 Dec 2026. See
> `00-counsel-answers-2026-12-16.md`.

# Slice 182 — joiner to employee handover

Requirements as Surbhi gave them, 16 Dec 2026, with the decisions she made the
same day. Written down before any design, so the brief cannot drift from what
was asked.

## What she asked for

When HR presses **"Make their employee record"** on an Alvoraa Joiner Submission:

1. **Prefill the joining date with today's date.**
2. **Turn the temporary joiner login into a real employee login** — the
   permissions of *Employee* and *Employee Self Service*, and the password set
   by the system to `«the shared starting value — withheld, and no longer the design»`.
3. **Reset the login id** to the person's name plus some numbers, made unique.
4. **Generate a message** HR can share, carrying the login details, the
   application's address, and how to install it from the Chrome browser —
   **in Hindi and in English**.

## Her decisions, 16 Dec 2026

| Question | Her answer |
|---|---|
| What happens on first sign-in with `«the shared starting value — withheld, and no longer the design»` | **Force a change at first sign-in.** The shared password stops working once used. |
| How the message reaches the joiner | **HR copies it and sends it on WhatsApp.** Generated on screen with a copy button. No mailbox needed. |
| Login id | **Name plus numbers, as asked** — she accepted that this puts the name in user lists and logs. |

## What this undoes, and she was told

Three of these reverse decisions taken on purpose. None is a reason to refuse;
each is a trade she has now made knowingly.

1. **The joining date is deliberately left empty.**
   `alvoraa_joiner_submission.js` says so at the top: *"WHAT IS DELIBERATELY NOT
   HERE … nothing fills in a date."* Slice 082 narrowed this rather than
   dropping it, after a real DTC fault: a back-dated joining date makes Frappe
   mark the person Absent for every day since, and deleting those rows does not
   help.
   **Why today's date is still safe:** today creates no past days, so it cannot
   trigger the backfill. The softer risk remains — HR accepting today when the
   real first working day is not today. **The blue warning on the form must
   stay.**

2. **The login id is deliberately opaque.**
   `joiner_invite.py:403` — *"An opaque, non-routable address. Nothing HR typed
   is in it."* Today it is `joiner-<18-char hash>@<LOGIN_DOMAIN>`. A name-based
   id puts the person's name into user lists, logs and audit rows.

3. **A fixed password is a weak control by itself.**
   One known password across the tenant. The force-change-at-first-sign-in
   decision is what makes it acceptable, and it is not optional.

## Facts established in the code, 16 Dec 2026

- **"Employee Self Service" is a Frappe HR *User Type*, not a role** —
  `hrms/setup.py:606` and `:639`. It carries its own role and permissions as a
  bundle. The Frappe-first move is to put the user on that user type rather
  than hand-assembling a role list.
- The temporary joiner login is created in `joiner_invite.py` around line 591
  as a **`Website User`**, `send_welcome_email: 0`, with a single joiner role
  and a generated random password.
- **Changing an existing login id is a Frappe rename**, not an edit. It
  cascades through `Employee.user_id`, User Permissions and ownership rows, and
  ends any live session for that user.
- **Frappe requires the login id to be a valid email address**, so a bare
  `hemant123` will not do — it must be of the form
  `hemant.bhandari1@<login domain>`.
- The button calls `joiner_to_employee.details_for_a_new_employee`, which opens
  an **unsaved** Employee form. Nothing here saves an Employee; HR's own Save
  does.

## Open questions for the brief

- **Does `«the shared starting value — withheld, and no longer the design»` survive Frappe's password-strength check?** System
  Settings carries a minimum password score. **Not checked.** If it is
  rejected, either the score or the password has to give.
- **Hindi is not live.** All users are set to English and the decision is still
  open on ALV-462. So the message should carry **both languages in one block**,
  not depend on the reader's language setting.
- **The app is a PWA, not a store app** — "install from Chrome" means Add to
  Home screen. The wording must match what the person actually sees.
- What happens to the **old opaque login** after the rename, and to anything
  that already points at it.
- Whether the password is shown **once** on screen, as the joiner sign-in
  password already is, or stays readable in the message HR can re-open.

## Requirement 5, added 16 Dec 2026

> "if it is possible to login with user id instead of email id, then also set
> the user id in the same pattern as email id"

**It is possible, and it changes the shape of requirement 3.** Verified in
Frappe's source on 16 Dec 2026:

- `User.find_by_credentials` (`frappe/core/doctype/user/user.py:825-845`)
  accepts the **username** as a login id when System Settings
  `allow_login_using_user_name` is on. Same mechanism as
  `allow_login_using_mobile_number`, already used by this feature.
- The `username` field on User is plain `Data` with **`unique: 1`** — Frappe
  enforces uniqueness site-wide by itself.
- A username needs **no domain and no email format**. `hemant.bhandari1` works.

### Why username-only is better than renaming the email

| | Rename the email (requirement 3 as asked) | Set the username instead |
|---|---|---|
| Readable login | yes | yes |
| Frappe rename needed | **yes** — cascades through `Employee.user_id`, User Permissions, ownership rows | **no** |
| Live session survives | **no, it ends** | yes |
| Name in audit and ownership rows | **yes** — those store `user.name`, the email | **no**, the opaque email stays |
| Name visible in user lists | yes | yes (`username` has `in_global_search: 1`) |

So setting the username gives the readable login she asked for, keeps the
opaque-address privacy decision mostly intact, and avoids the rename entirely.

### The catch, and it is the same catch as before

`allow_login_using_user_name` is a **site-wide** switch. Turning it on lets
**every** user at that tenant sign in with a username, not only new joiners.
That is the identical trade already recorded in `joiner_invite.py` for mobile
-number login, which a System Manager turns on deliberately and which Surbhi
accepted by name. It must be switched on per tenant, consciously — not patched
on from this feature's code.

**Still to decide:** whether to set the username *instead of* renaming the
email (recommended), or to do both.

## Requirement 6, added 16 Dec 2026 — usernames on every live site

> "set the username instead for all the live sites because the email id gets
> too big and also create the user names same as their email id's id part (the
> part before @ symbol)"

Decided: **username instead of renaming the email.** Plus a new, much larger
ask — give **existing** users on **every live site** a username equal to the
part of their email before the `@`.

### Two problems the brief must answer

**1. The local part is not unique, but `username` is.**
`username` carries `unique: 1`. Two users on one site can easily share a local
part with different domains — `vikas.garg@dtc.alvoraa.co` and
`vikas.garg@gmail.com` both reduce to `vikas.garg`. The second write fails.
The brief needs a stated tie-break (a number suffix, or leave the later one
alone and report it), and the backfill must **count the collisions before it
writes anything**.

**2. For a joiner, the local part is a hash, not a name.**
The joiner login is `joiner-<18-char hash>@<domain>`, so its local part is
`joiner-3f9a...` — unreadable, and the opposite of the readable login
requirement 3 asked for. So the two rules are not the same rule:

| Who | Username from |
|---|---|
| Existing users on live sites | the email's local part (requirement 6) |
| A joiner becoming an employee | their **name plus numbers** (requirement 3) |

These must stay separate, or new joiners end up with a hash as their login.

### This is a production change on live tenants

Setting usernames across every live site is a bulk write on production data,
and `allow_login_using_user_name` is a **site-wide** switch per tenant. Neither
is covered by building this slice. Both need Surbhi's explicit go-ahead **per
site**, after a dry run that reports how many users would be set, how many
would collide, and how many already have a username.

## Open question answered, 16 Dec 2026 — the password passes

Measured on the local bench (`a104t-bench`, site `test_site`) with Frappe's own
`frappe.utils.password_strength.test_password_strength`:

| Password | Score | Minimum required |
|---|---|---|
| `«the shared starting value — withheld, and no longer the design»` | **4 of 4** | 2 |
| `Alvoraa@123` | 4 of 4 | 2 |
| `alvoraa123` | 3 of 4 | 2 |

Site settings: `enable_password_policy = 1`, `minimum_password_score = 2`.
The policy check at `frappe/core/doctype/user/user.py:1009-1012` passes when the
score is non-zero and at least the minimum, so **`«the shared starting value — withheld, and no longer the design»` is accepted**.
Neither the password nor the policy has to change.

**The score is not the reassurance it looks like.** Frappe measures how hard a
password is to *guess*. It cannot know this one is written down and handed to
every new joiner, which is the real exposure. The forced change at first
sign-in remains the control that matters, and is not optional.

**Not checked:** whether the live tenants carry the same `enable_password_policy`
and `minimum_password_score` values as the local bench.

## CORRECTION, 16 Dec 2026 — "forced change at first sign-in" does not exist today

**The earlier claim:** that choosing "force a change at first sign-in" means the
shared password stops working the moment it is used once. **That was wrong**,
and the decision Surbhi made on 16 Dec was made on it.

**What is actually there.** `alvoraa_portal/auth.py`, `_still_on_an_issued_password`:

- It reads `User.last_password_reset_date`. Empty means nobody but HR has ever
  set this password, so the person is sent to `/update-password` when they land.
- Frappe stamps that field in exactly one place, the whitelisted
  `update_password`, so the signal clears itself once they choose their own.
- **But its own docstring says:** *"This is a landing page, not a lock. Someone
  who types another address still gets there. If the portal must be unusable
  until the password changes, that is the server-side gate in slice 072, not
  this."*

So `«the shared starting value — withheld, and no longer the design»` keeps working until the person changes it. Today's mechanism
is a nudge, not a stop.

### A silent failure in the same mechanism

If an admin ever ticks **"Force user to reset password"** in System Settings,
Frappe's `update_last_reset_password_date()` stamps today onto **every** user
whose date is empty. On that tenant everyone then looks like they chose their
own password and the redirect **quietly stops**. There is no error to see.

### The choice this forces, and it is Surbhi's

| | What it costs | What it gives |
|---|---|---|
| **Keep the landing page** | nothing, it exists | a nudge; the shared password still works until changed |
| **Build the server-side gate** | real work, the slice 072 route | the portal is unusable until the password is changed |

Until this is decided, **no document may say the shared password stops working
after one use.**

### Her decision, 16 Dec 2026, on the corrected choice

**Block them until they change it.** The portal is unusable until the person
sets their own password. The existing landing-page redirect in
`_still_on_an_issued_password` is NOT enough on its own; the slice builds the
server-side gate (the route the docstring points at as slice 072).

This is now a build item, not a configuration one, and the brief must size it.

## Requirement 7, added 16 Dec 2026 — iPhone too

> "in addition to Chrome for Android also tell how to Add to home screen from
> Safari in iphone."

**This answers open question 6 in the brief: iPhones ARE in scope.** The message
must carry Add to Home Screen steps for **both** Safari on iPhone and Chrome on
Android.

### Reuse, do not rewrite — the wording already exists

`alvoraa_portal/alvoraa_portal/www/field-checkin.html` (`renderA2HS`, around
lines 864-885) already holds all four sets, Hindi and English, iPhone and
Android, in production use on the field check-in page:

- **iPhone / Safari:** share button at the bottom → scroll to "Add to Home
  Screen" → "Add".
- **Android / Chrome:** three dots at the top right → "Add to Home screen" or
  "Install app" → "Add".

The spec should take this wording rather than invent new copy. It has already
been read by real frontline staff.

### The design point that follows

The field check-in page shows **one** phone's steps, because it can read the
phone (`platform()`). **A WhatsApp message cannot detect the phone**, so it must
carry **both** sets. That makes the message noticeably longer in a medium where
people stop reading.

**For the designer to solve, not to assume away:** how to carry four blocks
(Hindi iPhone, Hindi Android, English iPhone, English Android) without the
login details being pushed out of sight at the top of the message. The login
name and password are what the person actually needs first.

## Decision, 16 Dec 2026 — who reviews the Hindi

**Surbhi reviews the Hindi herself**, before it reaches any real person.

So the Hindi in the prototype and the spec is a **draft for her to correct**,
not finished copy. No Hindi text ships until she has read it. The build must
not treat the designer's or the engineer's Hindi as approved.

## Decision, 16 Dec 2026 — unused logins do NOT expire

**Surbhi's answer: leave it working.** A login that is never used stays usable
with the shared password, for as long as it takes.

**Nothing in this slice builds an expiry.** The designer, the engineer and the
test engineer must not add one.

### The risk she accepted, written down so nobody re-raises it as a surprise

Everyone starts on `«the shared starting value — withheld, and no longer the design»`, and logins are a name plus a few digits. So
between HR pressing the button and the person first signing in, **anyone who
guesses the login can open the account and set its password**, locking the real
joiner out. With no expiry, **that window has no end**.

This was explained in plain words and she chose it knowingly. Treat it as
settled. The security engineer should still record it as a residual risk with a
named owner, as the process requires — but **not** re-propose an expiry.

### What still reduces it, and stays in scope

- The random digits on the username, so one joiner's login cannot be guessed
  from the last one's.
- The "login not used yet" line on HR's form, so HR can see who is still open.
- Frappe's own sign-in lockout after repeated failures (**not checked** on any
  live tenant — the engineer should confirm it is on).

## Design gate — approved 16 Dec 2026

Surbhi said "go with this design". No changes asked for. Prototype v1 stands as drawn:
https://claude.ai/artifact/Cyv7Bs1tmSxETZe7XRdGhY

What she was shown before she said yes, so the record is honest about it:

- The slice itself adds no page weight. The message is about 2 KB of text. No new Hindi
  font. Installing the app downloads nothing extra.
- The joiner's FIRST sign-in is about 860 KB and roughly 4 seconds on 3G. That is the
  employee portal's own JavaScript, not this slice. Recorded as a named exception, owned
  by the product manager. She accepted it.
- The "Show login message" endpoint must take only the joiner submission name, never a
  user id, or it becomes an oracle that tells any caller which accounts are still on the
  starting password.
- The silent failure at auth.py:121-129 — ticking "Force user to reset password" in
  System Settings stamps today's date on every user with an empty
  last_password_reset_date, which quietly switches the forced-change redirect off for
  everybody, with nothing visibly broken.
- A wording fix is in scope: the install steps must say "do this AFTER you have signed
  in", because the login page carries no manifest and Chrome there offers only a plain
  shortcut.
- Two things she could have cut and did not: the amber "signed in but has not chosen a
  password yet" state line, and the language switch in the prototype (the switch is
  review scaffolding and does not ship).

### Still open, and it is hers

Frappe's own change-password page is in English with Frappe's logo, and it is the first
screen every promoted joiner sees. The default being carried forward is to name it as a
FOLLOW-UP slice, not to fix it here. She has not said otherwise.

### Prototype parity

Per her standing rule, the build matches the prototype. Any difference needs her yes
before it is written.

## Tickets

- **ALV-711** — this slice. https://alvoraa.youtrack.cloud/issue/ALV-711
- **ALV-712** — the backfill, split out on her instruction.
  https://alvoraa.youtrack.cloud/issue/ALV-712

## Decisions, 16 Dec 2026 — after the security and DevOps requirements

### The starting password is NEVER a value in the code

**This was not put to her. The public repository settles it.**

Checked today in this worktree: `gh repo view` returns
`{"isPrivate":false,"nameWithOwner":"surbhigoyal7381-agent/hr-app","visibility":"PUBLIC"}`.
A value written into the app would be published on the internet for ever, history
included, beside the login-id pattern and the tenant addresses. With unused logins never
expiring (her decision, same day), the random digits would be the only secret left for
every new employee on every tenant.

**Nothing is burned.** Both checks run today in this worktree, and both came back empty:

- `git log --all -S'<the value>' --oneline` — no commit, on any branch, ever contains it.
- `grep -rl '<the value>' --include='*.py' --include='*.js' --include='*.json'
  --include='*.html' .` — not in the working tree.

So: one configured value per tenant, read through the mechanism the feature already uses
for its other settings keys. When it is unset the button refuses in plain words and names
who sets it. Rung 2 of the cost ladder — configuration, not new code.

### Login id suffix: SIX digits, not four

Her choice. Four digits is about 4,096 tries per name; six is about 262,000. Because the
starting password is shared, the suffix is what stands between a known name and a working
login, so it carries more weight than it looks like it should.

### Counsel is asked now, in parallel

Her choice. Two questions, written up in `00-counsel-questions-2026-12-16.md`. The build
carries on. The answers must be in before any LIVE tenant is switched on.

### Settled without troubling her

- **All three state lines stay on HR's form.** DevOps (OPS-19) proposed deleting the
  middle one, "signed in but has not chosen a password yet". Security is right that it is
  the only way a human ever notices a login used before its owner got to it. Delete it and
  the slice's only detection goes with it. She was also offered this as a cut at the design
  gate and did not take it.
- **The old joiner login id already fails closed after promotion.** `"Made an employee"`
  is in `JOINER_TERMINAL` (`auth.py:32`), so the mobile number HR used does not become a
  second working way in.

### CORRECTION — what I told her about the username switch was wrong

**Earlier claim:** the site-wide username switch "adds nothing for a person who has no
username", so until a backfill ran only new joiners could use it.

**Correction:** wrong. Frappe auto-sets a username on every NEW user, scrubbed from the
first name — `frappe/core/doctype/user/user.py:742-744`, read today in container
`a104t-bench`. Counted today on `test_site` in that container: **176 of 181 users already
carry one.** Flipping the switch on a tenant therefore makes existing staff accounts — HR
and System Managers included — signable-in by a short name straight away, with no backfill.

NOT CHECKED: what those usernames look like on a live tenant. On `test_site` they are
email local parts, because that is how the fixtures were built. On a tenant whose users
came from Employee records the auto-set value would be the scrubbed FIRST NAME — shorter,
easier to guess, more likely to clash. Read from the code, not measured.

This is corrected in `07-devops-inputs.md` §1 and OPS-20. It also reframes slice 182
(ALV-712): the switch is the dangerous half, not the backfill.

### A trap the build must handle — 181-SEC-4

On a username clash Frappe BLANKS the username silently — no error, no message — for any
user who is not a "System User", and Employee Self Service is not one
(`user.py:753-757`, read today). So the promotion must read `User.username` back from the
database and build HR's message from the STORED value, refusing when it is empty.
Otherwise HR copies a login id that does not exist.
