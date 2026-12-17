# Slice 182 — DevOps inputs

Advice only. The Decision column is for Surbhi. Nothing here was deployed, and no live site was probed.

## §1 Brief — first look (16 Dec 2026)

**Risk tier (usage-discipline.md): Tier 1.** It touches who can sign in, personal data, and a bulk write to production rows.

### What I read, and where

| Read | Where |
|---|---|
| Requirements | `docs/slices/182-joiner-to-employee-handover/00-requirements-as-given.md` (worktree `slice-104`, HEAD a92e0cae1) |
| Joiner login code | `alvoraa_portal/alvoraa_portal/joiner_invite.py` lines 93, 395-405, 560-600 |
| Frappe source | container **`a104t-bench`**, image `ghcr.io/surbhigoyal7381-agent/alvoraa-app:dev-52f54cf`, `apps/frappe/frappe/`: `core/doctype/user/user.py`, `auth.py`, `utils/password_strength.py`, `model/base_document.py`, `system_settings.json`. Read-only. A local dev stack, **not** a live site |
| Deploy | `.github/workflows/deploy.yml` (backup step), `REHEARSAL.md` §1 |

**Not checked:** any live site (alvoraa.co, dev, minda, dtc, champions), their user counts, their System Settings, which stack each site sits on. I also could not read the user table of the local test site (a logging-path error in the container stopped my script; I did not work around it). **Every number about live data below is therefore unknown, and the dry run is how you get it.**

### Headline

**1. The per-joiner part is small and ordinary. It needs no new app, worker, queue or container.** It is code in the existing app and ships on the normal path.

**2. The bulk username backfill is the dangerous part. It is not covered by building the slice, and I recommend it is NOT a patch.** Anything in `patches.txt` runs on every site at the next migrate, with no dry run and no per-site go-ahead. The 1,780-queued-deletes incident stopped a migrate halfway and left later sites behind. Recommend a one-off script, run by hand, one site at a time, after a backup.

**3. New risk the requirements do not mention: the sign-in name is guessable and the password is shared.** Names plus numbers are guessable, and every new employee gets the same password. Until a joiner first signs in, anyone who guesses their login name could sign in as them. The forced change fixes this only after first use. See OPS-8.

**4. The "forced change at first sign-in" is not something I could find in Frappe as a per-user switch.** See OPS-7. Surbhi's decision depends on it.

### OPS rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-1 | **Backfill is a standalone one-off script, never a patch.** Run per site, only on Surbhi's word for that site. Climbs rung 4 (new code) only because no standard Frappe tool derives a value from another field. Bulk Update in Desk sets one fixed value, so rung 2 fails | A patch hits all tenants at once at migrate. This is the exact "silently left behind" shape | One bad rule written to every tenant before anyone looks | **P1 · Recommend** | |
| OPS-2 | **Dry run first, read-only, per site.** Report: users in scope; **would be set**; **would collide**; **already have a username**; **skipped, with the reason for each skip** (see OPS-3). Total of the four buckets must equal users in scope; if it does not, stop | "Count the collisions before it writes" is already in the requirement. A total that does not add up is how a half-run hides | A write you cannot explain afterwards | **P1 · Recommend** | |
| OPS-3 | **Skip rules the dry run must apply.** (a) Administrator and Guest. (b) Joiner temporary logins (`joiner-<hash>@joiner.invalid`), or each gets a hash as its username. (c) **A local part that is all digits**: Frappe's login lookup matches email, mobile number and username in one query with `limit=1` and no ordering (`user.py:836-844`), so a username that equals someone's mobile number can make sign-in pick the wrong person. (d) Words like `admin`, `info`, `hr`, `support`. (e) Disabled users, unless Surbhi wants them to hold a name. **Compare case-insensitively**: MariaDB's default text matching ignores case, so `Vikas.Garg` collides with `vikas.garg` [ASSUMPTION: the site collation is the usual case-insensitive one; not checked] | Each is a real way for sign-in to go wrong | Wrong-account sign-in, or a mid-run crash | **P1 · Recommend** | |
| OPS-4 | **Collision rule: the oldest account keeps the name; later ones are left alone and listed for HR.** Not a number suffix | A suffix silently invents names that no longer match the email promise, and it competes with the new joiner names (name plus numbers) in the one shared namespace. A listed leftover is visible and can be set by hand | Surprise names; two rules fighting over `name1` | **Consider** | |
| OPS-5 | **Write with a per-row check, not a blind loop.** `username` has a unique index. A raw write that hits a duplicate raises and **stops the loop partway**. A normal `doc.save()` instead **silently blanks the username** on a clash (`validate_username`, `user.py:743-758`) and reports nothing. Either way you need a final re-count: set + skipped + already = in scope | Both failure modes look like success | A half-backfilled tenant that looks done | **P1 · Recommend** | |
| OPS-6 | **Backup before every site's write, by name.** The deploy job backs up all sites, but this is not a deploy. Run `bench --site <site> backup --with-files` for that site and keep the file name. Save the dry-run list (who gets which username) **outside the repo**, in `/Users/mac/hrlocal-data` or on the server. It is personal data. It is also your rollback list | Without the list you cannot tell which usernames the script set and which were there before | No clean undo | **P1 · Recommend** | |
| OPS-7 | **Ask the engineer to prove the "forced change" mechanism before the strategy gate.** In `auth.py:295-312` the only forced-reset I found is **site-wide**: `System Settings.force_user_to_reset_password` (a number of days), judged from each user's `last_password_reset_date`. Turning it on would also force **every existing user** with an old reset date. I grepped `auth.py`, `user.py`, `user.json` only, so "no per-user flag" is **not proven** | The whole safety of a shared password rests on this | A shared password that never expires, on a live tenant | **P1 · Recommend** | |
| OPS-8 | **Name the exposure window and shorten it.** From HR's button to the joiner's first sign-in, name plus shared password signs in as them. Ask the security agent whether Frappe's lockout (`allow_consecutive_login_attempts`, `allow_login_after_fail`) is on at these tenants [not checked], and whether HR should send the message promptly and see an "unused login" list | A guessable name plus a known password | Someone signs in as a new employee before they do | **P2 · Recommend** (owner: `hrms-security-privacy-engineer`) | |
| OPS-9 | **`allow_login_using_user_name` is switched on by a person, per tenant, never by this code.** The existing mobile-number switch is the precedent (`joiner_invite.py:572-585`: the code refuses and names the setting). Same pattern: code that cannot work without the switch should refuse in plain words and name it | See "What the switch exposes" below | Every user at the tenant can sign in with a name nobody chose | **P1 · Recommend** | |
| OPS-10 | **Read the setting back after each change, and say the value read.** Write it, re-read `System Settings` for that site, write the value in the log | Rule: a change you have not re-read is not reported | A switch you believe is on and is not | **P2 · Recommend** | |
| OPS-11 | **No email is sent, and none should be suggested.** Email is muted, and `dtc.alvoraa.co` has no MX record. Consequence: **Frappe's "forgot password" email does not work for DTC users.** Once a joiner changes the shared password and forgets the new one, only HR can reset it. Say so in the HR how-to. Any "we will email a notification" idea is dead here. Use the on-screen message, the WhatsApp copy, or the in-app Notification Log | Muted bench-wide; DTC logins cannot receive mail | A promised email that never arrives | **P2 · FYI** | |
| OPS-12 | **Do not hold the shared password as a fallback inside the code if it can be avoided.** It is a literal in the app, against lesson 11 (no fallback secrets). That is a trade Surbhi accepted only with the forced change. Also: `scripts/check_no_demo_passwords.py` flags a password written between backticks in a document. I did not check which folders it scans, so the slice docs **may** trip it. I wrote none here | The forced change is what makes this acceptable | A CI failure, or a password readable in the repo | **P3 · FYI** | |
| OPS-13 | **The custom login page may reject a non-email name.** `www/alvoraa_login.py:76` reads `allow_login_using_mobile_number` for its own form. I did not read the page's script. Engineer to check that it accepts a username and that its hint text matches | The page is custom, not Frappe's | The setting is on and the page still refuses | **P2 · Recommend** (owner: `hrms-fullstack-engineer`) | |

### What turning on `allow_login_using_user_name` exposes (Fact: `user.py:825-845`)

- **It is one switch per site, and it applies to every user at that tenant.** Today a user signs in by email (and by mobile number, where that switch is on). Afterwards a name works too.
- **CORRECTION, 16 Dec 2026. This file first said the switch "adds nothing for a person
  who has no username", so only new joiners could use it. That is wrong.** Frappe gives
  every NEW user a username automatically, scrubbed from their first name
  (`frappe/core/doctype/user/user.py:742-744`, read in container `a104t-bench`). Measured
  on `test_site` in that container: **176 of 181 users already carry one.** So flipping
  the switch on a tenant makes existing staff accounts — HR and System Managers included —
  signable-in by a short name **straight away**, with no backfill at all.
  NOT CHECKED: what the usernames actually look like on a live tenant. On `test_site` they
  are email local parts because that is how the fixtures were made. On a tenant whose users
  came from Employee records, the auto-set value would be the scrubbed FIRST NAME — shorter,
  easier to guess, and far more likely to collide. Inferred from the code, not measured.
- **It does not skip the password.** The risk is not a bypass. It is that the typed name is now a shorter, guessable key, which is what OPS-8 is about.
- **A username equal to an email, mobile number or another username is ambiguous** (one lookup, `limit=1`, no order). The skip rules in OPS-3 exist for this.
- **Why it must be deliberate:** it changes sign-in for every employee at that tenant, and Surbhi accepted this for mobile numbers by name. The same acceptance has to be given again, per tenant, in words.

### Does the shared password pass the strength check? (open question — flagged, not answered)

- **Measured, 16 Dec 2026, in `a104t-bench`, Frappe's own zxcvbn library:** the shared password scores **4 of 4**. With the joiner's own name and `joiner.invalid` address as inputs it also scores 4. **With "alvoraa" or "alvoraa.co" among the inputs it falls to 2**, because zxcvbn penalises a password that contains a word it was told about. A person whose name or email contains "alvoraa" is unlikely, but the test is not exhaustive.
- **Not checked: `minimum_password_score` on any live tenant.** Score 4 passes any setting from 0 to 4, so on this evidence it should pass everywhere. **That is an inference from one library run, not a tenant reading.**
- **The check only runs on one path.** `password_strength_test` (`user.py:760-768`) runs when the password is set through the User form field. It is skipped when `flags.ignore_password_policy` is set (line 762). If the code sets the password a different way, the check does not run at all, and a tenant's setting then tells you nothing. So the answer depends on the engineer's code path.
- **What I would still do:** read `minimum_password_score` on each tenant in the dry run. One value per site, no write.

### Rollback: what undoing a username backfill really means

| Undo | What happens | Honest cost |
|---|---|---|
| Clear usernames the script set | Anyone who has since signed in with one is locked out and falls back to their email | Fine for old staff who know their email. **Brutal for new joiners: their only known login is the name. Their email is `joiner-<hash>@joiner.invalid`, which nobody knows** |
| Turn the switch off, leave the names | Same lock-out, but no data lost | Same. A rollback strands new joiners |
| Restore the pre-write backup | Rolls back **everything** since: attendance, punches, leave | **Not an option on a live tenant after a day of use** |

- **So the real rollback has a time limit.** It is clean only before people start relying on the name. After that, "undo" means HR resets those joiners' sign-ins by hand.
- **Only clear rows the script set.** That is why OPS-6 keeps the list. Clearing "all usernames" would also wipe any that someone set by hand.
- **Fact:** a raw write leaves no Version (history) row. The list is the audit trail.

### Order across tenants, and what to watch (all of this is for Surbhi to decide)

1. **Local bench, then a throwaway copy** (`REHEARSAL.md` §1: its own `COMPOSE_PROJECT_NAME`, a site name no live site uses). Run the dry run and the write on a copy of real data, **not** on the shared live volume.
2. **`dev.alvoraa.co` first.** Lowest stake. Dry run, read it, then write, then switch on, then sign in by hand with a name and with an email.
3. **The smallest live tenants next, one at a time.** I do not know which of `alvoraa.co` and `minda.alvoraa.co` is smaller [not checked]. Memory says PPJ is a demo.
4. **`champions.alvoraa.co` (Grace), then `dtc.alvoraa.co` last.** DTC has the most users (about 585 users per the project notes, not re-counted today), phone-first staff, and no email recovery (OPS-11).
5. **A working day between tenants.** A single bad rule shows itself in a day of real sign-ins.

**Watch after each tenant:**
- A signed-in test with a name **and** with an email.
- Failed sign-ins in the Activity Log that day, against the day before.
- Any unique-key error in the Error Log.
- A re-count: with a username = set + already.
- The setting, read back.
- Whether HR reports anyone locked out.
- The disk figure before the backup (lesson 16).

[ASSUMPTION] I have not confirmed whether the live sites share one bench and one image. `REHEARSAL.md` says all four share one, but the repo also has a separate dev stack. If they do share, one image change reaches all of them at the same instant, so only the data steps above can be staged per tenant, not the code.

### Per joiner: what runs, and the cost

| Item | Reading |
|---|---|
| New to run | **Nothing.** No app, worker, queue, container, volume, nginx change or dependency [Inference: from the requirements; the code does not exist yet] |
| Work per press | One User update (user type, username, password), one unsaved Employee prefill, one text block built on screen. **Estimate: well under the 500 ms API budget in `nfr-budget.md`. Not measured.** Password hashing is the slowest step, around a tenth of a second [estimate] |
| Run cost | **Effectively nil.** About 100 joiners a month would add nothing you could see on a bill [estimate] |
| Backfill cost | One write per user, a few hundred per tenant. Seconds. The cost is attention, not compute |
| New table or file growth | None expected |
| Queue / job arguments | **The password must never ride in a background-job argument, a log line or a command line** (lessons 9 and 21). Keep it in the on-screen response only |
| Ships on | The normal image deploy. No migrate-time data change if the backfill is kept out of `patches.txt`. **Only if** the engineer adds a field or Property Setter does a migrate matter |

### Other red flags

- **The old opaque login stays as the real `User.name`.** Good. Audit rows keep the opaque address, and no rename is needed (requirement 6 chooses username instead of rename). If anyone later revives the "also rename the email" option, it ends the live session and cascades through Employee, User Permissions and ownership rows. Recommend keeping the "username instead" decision.
- **User type change on a live login.** Moving a Website User to "Employee Self Service" changes what they can open. Frappe HR's setup defines the type (`hrms/setup.py:606`, `:639`). I did not check whether the type has a user-count limit [not checked].
- **The message will carry a credential.** WhatsApp is outside our logs, which is fine. The forced change is what makes it so.

### Subtract pass

I removed: a recommended "unused login" report and an alert (not asked; left as a question inside OPS-8), a monitoring stack, any extra environment step and any new worker. I kept one script, one dry run and one list, since the requirement fails without them. Nothing else was removed.

### Questions only Surbhi or the engineer can answer

1. **(Must know, engineer)** How will the first-sign-in password change be forced? (OPS-7)
2. **(Must know, Surbhi)** Backfill scope: enabled users only, or disabled too? Oldest-keeps-the-name, with leftovers listed, acceptable? Default I would use: enabled users only, oldest keeps.
3. **(Should know)** `minimum_password_score` per tenant. I would read it in the dry run.
4. **(Should know)** Which of the five tenants share a stack. I would check `deploy/compose` and the server before the release plan, at §5.

Left behind: nothing. I wrote this one file. I ran read-only commands in `a104t-bench` (a Python import of zxcvbn, and file reads). I did not change a site, commit or push.

---

## §2 Design — page weight, Hindi text, caching, secrets (16 Dec 2026)

Advice only. Decision column is Surbhi's. Nothing deployed, no live site probed, no commit.
**Risk tier: 1** (a sign-in credential is shown on screen).

**Read:** worktree `slice-104`, HEAD `a92e0cae1`: `01b-ux-design.md`, `00-requirements-as-given.md` (the two 16 Dec decisions), `alvoraa_portal/alvoraa_portal/auth.py` lines 96-135 and 295-322, `joiner_invite.py` lines 76-84, 156-172, 385-410, 517-530, 601, `www/field-checkin.html`, `www/hrms-employee.html`, `field_app_pwa.py`, `deploy/nginx.conf` lines 96-125, 229, 458. Frappe source and asset sizes: container `a104t-bench` (image `dev-52f54cf`, a local stack, read-only). **Not checked:** the prototype file, any live site, any real phone, any timed network run.

### Headline

**1. This slice adds no weight for the joiner.** The message travels over WhatsApp. The only page the joiner loads is one that already exists. **2. The first sign-in is heavy anyway, because of the existing portal, not this slice.** Estimate: about 860 KB over the wire, about 4 s on 3G. That misses the 2.5 s budget (`nfr-budget.md` §2). Not caused by 181, so it is a named FYI, not a blocker. **3. The one real design risk is the "Show login message" gate.** It is safe if it reads the database. See OPS-16.

### Page weight on a 3G phone (estimate, not a timed run)

Method: `gzip -9` of the files in this worktree, and of the bundles in `a104t-bench`. nginx uses level 5 (`nginx.conf`), so real numbers are slightly higher. `.js`, `.css` and the manifest are on its `gzip_types` list (proven). 3G speed of about 200 KB/s is `[ASSUMPTION]`; `nfr-budget.md` names no figure.

| Step the joiner meets | Over the wire (gzip) | Source |
|---|---|---|
| Sign-in page `alvoraa-login` | about 11 KB, no outside CSS or JS | measured; file has no `<link>` or `<script src>` |
| Frappe `/update-password` page (first screen after sign-in) | about 3 KB page plus `frappe-web.bundle.js` 246 KB; CSS about 72 KB if it loads `website.bundle.css` | JS: proven in `base.html`. CSS: **inferred, not confirmed** |
| `/hrms-employee` (the portal) | about 525 KB: `portal.js` 450 KB, `panels.css` 56 KB, `frame.css` 7 KB, `people-trends.js` 8 KB, page 3 KB | measured |
| **First sign-in, cold phone** | **about 860 KB, about 4.3 s of transfer alone** | sum of the above |
| **Later opens** | Assets are `public, immutable` (`nginx.conf` 229, 458), so near zero | proven in config |

**Does the PWA install path change it? No.** `/hrms-employee` already has its own manifest and a service worker that caches nothing (`hrms-employee.html` lines 26, 87-108; `field_app_pwa.py`, scope `/hrms-employee`). Installing adds no download. It does not make the first load faster either, because the worker caches nothing (by design, "decision 2"). **The WhatsApp message adds nothing to any page.** At 1,423 characters it is about 2 KB of text.

**One wording point, inferred:** the install steps sit before the person has signed in. Chrome offers "Install app" only on a page with a manifest and a worker. The sign-in and password pages have neither (`alvoraa-login.html` has no `<link>`), so on those pages Chrome falls back to "Add to Home screen", a plain shortcut to whatever page is open. Recommend one line in the message: "Do this after you have signed in and the app has opened." Cost: one line.

### Devanagari

- **No new font is needed, and none should be added.** `field-checkin.html` declares `--font: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif` (line 46) and has **no** `@font-face` and no font file (grep found none). Its Hindi text relies on the phone's own Hindi font. **Inference:** it works because Android and iPhone ship one; real frontline staff have read it (requirements, "Reuse" section).
- **The message itself is plain text in WhatsApp**, so WhatsApp draws it. No font reaches us.
- **HR's Desk box** shows the Hindi in the browser's system font. On a Mac or a Windows laptop this is fine. **Not checked:** a very old Android with no Hindi font, which would show boxes. The field check-in page has the same exposure.
- **Cost of adding a webfont if anyone proposes one:** a Devanagari font file is typically 100 KB or more [estimate, not measured] on every cold load, for a text that already renders. Recommend: do not.

### Caching: where "Show login message" could keep working

**Fact (`auth.py` 296-322):** `_has_chosen_own_password` caches in Redis only a **yes**. A no is never stored. It reads `last_password_reset_date` from the database on a miss. **Fact (`auth.py` 135):** `_still_on_an_issued_password` reads the database directly, with no cache.

So there is no cached "still allowed" answer today. The gate is safe **if it is built on the database read, or on the cached yes in the refusing direction.** It goes wrong only if someone adds a cache of the allow answer.

| Where a stale answer could sit | Risk | What to do |
|---|---|---|
| Redis `alvoraa_password_chosen` | A stale **yes** refuses a person who has not chosen: wrong, but safe, and only if the date is later cleared. A stale **no** cannot exist | Nothing to invalidate. **Do not add a cache of "still on the starting password".** It has a flip, unlike the yes |
| The browser form (`frm.doc`, Desk's local copy) | HR keeps the joiner form open, the person changes password, the button stays | Server re-check on every press (the design already requires it). Compute button and state line in the form's load step, not from a field copied into the document |
| The HTTP answer | A GET could sit in a browser or proxy cache | **POST only**, same as `make_sign_in` (`methods=["POST"]`). Add `Cache-Control: no-store` explicitly, as `field_checkin._never_cache` does. Frappe already defaults to no-store, **not re-proved by me** |
| `last_password_reset_date` itself | Stamped **only** by the whitelisted `update_password` (`auth.py` 108-116). **If an admin ticks "Force user to reset password" at a tenant, Frappe stamps today on every user with an empty date** (`auth.py` 121-129) | Then every unused login looks chosen. The button disappears for all of them and the state line says green when it is not. **Fails closed, but silently.** Add to the HR how-to; test it |
| Another stamping path | Anything else that sets the date makes the person look finished | Test: set the password the way the code does, read the date back, assert it is empty |

**Recommend:** the endpoint reads the date from the database every time, ignores the Redis yes, and the test sets the date and asserts a refusal on the very next call. **P1 · Recommend.**

### What must never be public

First, plain fact: **the starting password is one shared constant in the code, not a secret per person.** The sensitive thing is the pair of username and password, which signs in as a named person until they change it.

It must never reach:

| Place | How to keep it out |
|---|---|
| A log line, `frappe.log_error`, an Error Log row | Never pass it, or the message, to any logging call. Never put it in a `frappe.throw` text (exception text lands in Error Log). Log "who, which submission, outcome" only |
| A background-job argument | Do not enqueue anything for this. Redis stores job arguments (lesson 9). The message is built in the request |
| A command line, `bench execute`, a script | Not used. Tests must assert on the response, not echo it |
| `frappe.msgprint` / `message_log` | Return it as the value of the call, not as a message. Messages are copied into `_server_messages` and held longer |
| A document field, a Comment, a Version row | Never store the message. It is rebuilt on each press from the saved username and the code constant. That is also what keeps the endpoint small |
| An error report or a screenshot | The Desk box shows it; HR must not paste it into a ticket. Say so in the how-to |
| The URL | The only argument is the submission name, sent in a POST body |
| A browser or proxy cache | See the table above |
| The repo and the slice docs | `scripts/check_no_demo_passwords.py` already flags it (OPS-12). Keep that clean |

**Scope of the endpoint (recommend, `joiner_invite.py` patterns):**
1. `methods=["POST"]` and the `_limited(HR_KEY, "user", limit=30)` limit used by `make_sign_in` (line 517-519).
2. `_require_hr(...)` with the **same role set that makes the login** (`HR_ROLES_WIDE`, line 83) and `require_form_on()`. A refusal is logged through the existing `refuse` call, as at lines 156-172.
3. **Takes the submission name only. Never a user id.** It finds the login from the saved row. If it took a user id it would become a way to ask "is this person still on the starting password" about anyone.
4. Refuses unless the submission is linked, the login is the one this slice made, the account is enabled, and `last_password_reset_date` is empty in the database.
5. **Scope by company or branch, not only by role.** I did not read how `make_sign_in` limits an HR User to their own company's rows. **Not checked.** The engineer must show that the new endpoint refuses an HR User from another company, with a test that fails first.
6. One audit row per view, without the password, in the same style as `log_an_export` (`joiner_invite.py` 829-851). **Whether to add it is the security engineer's call (UX open question 7)**; I only note a precedent exists and a new table is not needed.

**One honest change of promise:** `make_sign_in`'s docstring says the password "comes back once". "Show login message" makes it come back many times. That is consistent with a shared constant, but it should be written down, so a reviewer does not read it as a leak.

### The copy-to-clipboard path

Runs in Desk, so it is the browser's job. Constraints worth naming:
- **Needs a secure page (HTTPS) and a press.** The clipboard call is refused on plain HTTP and outside a click. The design's fallback (select the text, say what to press) is right, and also covers a phone. Local bench at port 8010 over HTTP **will** take the fallback path, so test both paths there [inference, not run].
- **Desk's helper is `frappe.utils.copy_to_clipboard`** (proven in `a104t-bench`, `utils.js:1087`). Prefer it over new code.
- **The copied text must be the text shown**, not a second build, so the two cannot drift (UX acceptance item 6).
- **Clipboard managers on HR's computer may keep it.** It is the accepted route. Nothing to build.

### What is expensive or fragile, and what I would delete

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-14 | **Add no webfont and no new asset for the Hindi.** Plain system text, as `field-checkin.html` already does | No font is shipped today and Hindi renders for real staff | About 100 KB or more per cold load for nothing [estimate] | **P3 · Recommend** | |
| OPS-15 | **Do not "fix" the heavy first sign-in inside this slice.** Record it as a separate item: `portal.js` is 1.67 MB raw, 450 KB gzipped, and loads before the person can do anything; with the password page, about 860 KB [estimate] against a 2.5 s budget | It is the existing portal, not 181. Fixing it is its own slice, and it needs a timed run on a throttled phone first (my numbers are bytes, not seconds) | A joiner on 3G may wait 4 s or more on their first day, with no way to know it is normal | **P2 · FYI, named exception for the NFR** (owner: `hrms-product-manager`) | |
| OPS-16 | **The "Show login message" gate reads the database on every call, never a cached allow answer** (table above). Test: set the date, the next call refuses | Only gate that fails the right way when a form is stale | A message that still works after the person chose their own password | **P1 · Recommend** (owner: `hrms-fullstack-engineer`) | |
| OPS-17 | **Endpoint scope and secrecy rules above**: POST, `no-store`, role set, submission name only, company scope, no log, no job, no `msgprint`, no stored copy | The credential is on screen and in a response | A credential in Error Log, Redis or a cache | **P1 · Recommend** (owner: engineer; test by `hrms-test-automation-engineer`; ask `hrms-security-privacy-engineer` on the audit row) | |
| OPS-18 | **Add one line to the message and the HR how-to: install after the app has opened.** And in the how-to: "if an admin ticks Force user to reset password, the button vanishes for everyone" | The install steps come first today; the site-wide force-reset silently ends the button | A shortcut to the wrong page; a state line that lies | **P3 · Consider** | |
| OPS-19 | **Delete: the amber middle state line, if "last sign-in" and "chose own password" cannot be told apart cheaply** (UX open question 4). Also delete any idea of a webfont, a language switch, or a saved copy of the message | Each adds a moving part. The state line needs a second field read on every form load | Added query and a lie when the signals disagree | **P3 · Consider** | |

### Test notes for later stages (do not run now)

Local bench over HTTP will exercise the copy fallback, not the clipboard. A phone test of the Hindi (UX E1 to E4) is the only real check of rendering and the WhatsApp fold. I could not do either.

### Subtract pass

Removed from this section: a CDN or font-hosting suggestion, a cache layer for the state line, an alert on unused logins, and any change to the service worker. Kept: one database read, two headers, one line of wording. Nothing else was removed.

### Leftovers

I wrote only this section. I ran read-only commands in `a104t-bench` (file sizes, `gzip`) and read files in the worktree. No site, file in the bench, commit or push was changed.

---

## §3 Requirements — operational requirements for the spec (16 Dec 2026)

Advice only. Decision column is Surbhi's. Nothing deployed, no live site probed, no commit, no site changed. **Risk tier: 1.**

**Read:** worktree `slice-104`, HEAD `a92e0cae1`: `00-requirements-as-given.md`, `01-product-brief.md` (headings, §6, §7, §17), `01b-ux-design.md` (§4, §7, §8), `deploy/nginx.conf` lines 81 and 192-208, `www/alvoraa-login.html:732`, `field_app_limits.py`, `joiner_invite.py` lines 74, 518, 643, 829. Frappe source in container **`a104t-bench`** (image `dev-52f54cf`, a local stack, read-only): `auth.py`, `core/doctype/user/user.py`, `core/doctype/system_settings/system_settings.{py,json}`. **Not checked:** any live site, any tenant's System Settings, any real phone, any timed run.

### Bad news first

**1. A username clash on promotion fails silently, with no error.** For any user who is not a "System User", Frappe's `validate_username` (`user.py:743-758`) blanks the username on a clash and shows nothing. Employee Self Service is not "System User". So a normal save can leave the joiner with **no username while the message HR copies still shows one.** OPS-22 covers it.

**2. Wrong guesses of a username are cheap for an attacker.** A wrong username is counted against the caller's IP only. It is not counted against any account, because no account is found (`auth.py` `authenticate`: the per-user lock is keyed on the account that was found). The suffix is four digits from 2-9, so 8 x 8 x 8 x 8 = **4,096 combinations** per name. At the nginx limit of 5 a minute per IP, one IP can try about 7,200 a day [estimate, simple arithmetic]. So a known name can be swept in about 14 hours from one address, and faster from several. The password is the same for everyone, so this is the real exposure. See OPS-23.

**3. The "forced change" has a silent off-switch** (the `auth.py` 121-129 case you named). I confirmed the cause in Frappe: `system_settings.py:148-152` and `:212-213` stamp a reset date on every user with an empty one when an admin ticks the setting. OPS-26.

### Requirements

Each row lands in the place named. "Test" is something that can fail.

| ID | Requirement | Lands in | Test, or how to read it | Level | Decision |
|---|---|---|---|---|---|
| OPS-20 | **`allow_login_using_user_name` is switched on by a named System Manager, per tenant, on Surbhi's word for that tenant, never by this code.** It is **one switch per site and it changes sign-in for every user there**: email still works, and a username now works too for whoever has one. **See the correction in §1: it does NOT only affect new joiners — 176 of 181 users on `test_site` already carry an auto-set username, so existing staff become signable-in by a short name the moment it is flipped.** **Fact:** Frappe's default is 0 (`system_settings.json`), and **no file in this repo writes it** (grep of `.py .js .json .html`, docs excluded, found no hit). When it is off, the code refuses in plain words and names who turns it on (as `joiner_invite.py:573-584` does for the mobile switch) | Spec (state C2); `joiner_invite.py` or the new promotion code; release plan §5 per-tenant checklist | Test: with the switch off, promotion returns the plain-words refusal and writes nothing. Reading: per tenant, one line in the log "tenant, value read, who, when" | **P1** | ⚠ DECISION: the go-ahead is per tenant, in words |
| OPS-21 | **A migrate must not change it, and we prove it, not assume it.** **Inference, not run:** the setting is a stored single value; no `after_migrate` in `hooks.py` writes it (the only System Settings write I found is `email_brand.py:191`, for a different field); and a field default applies only to a fresh install. **Verify:** in the rehearsal on a copy (`REHEARSAL.md` §1), set it to 1, run migrate, read it back, write the value read. After every real deploy, read it back on each tenant that has it on | Release plan §5; `REHEARSAL.md` checklist | "Value before migrate = value after migrate" in the rehearsal log. Post-deploy read of the setting per tenant (read-only) | **P2** | |
| OPS-22 | **A username write must not be able to fail silently.** (a) Write the username so the check cannot blank it, or read it back after the write and refuse if it is not the value intended. Do not rely on `doc.save()` alone (OPS-5 already named this trap). (b) **Uniqueness is a database rule:** `username` is `unique: 1`, so MariaDB itself rejects a second copy. Compare **ignoring case** [ASSUMPTION: the site collation is the usual case-insensitive one; not checked]. (c) **Concurrency:** two presses can pick the same name between "check" and "write". The unique index is the referee; the loser gets a duplicate-key error. For four digits and one name this is rare [estimate], but it must not become a stack trace or a blank. (d) **Retry: one small bounded loop is justified, no more.** Pick new digits, up to 5 draws, then stop and tell HR in plain words. No queue, no lock, no new table. (e) **A name with no Latin letters** (a Devanagari name) needs a safe stem: engineer's call (brief §17) | Promotion function in the app | Tests that must be able to fail: pre-create a user with the same username in a different case, and promote, then assert a different username or a refusal, never a blank. Force the duplicate-key path, assert the plain-words message and no half-written account (user type, password and Employee link all unchanged) | **P1** | |
| OPS-23 | **Login rate limiting: change nothing in nginx, and say what protects what.** **Fact:** `nginx.conf:81` allows 5 a minute per IP with burst 3 on `/api/method/login` (also under `/api/v1/` and `/api/v2/`), and our sign-in page posts to `/api/method/login` (`alvoraa-login.html:732`), so it is covered. **Fact (Frappe):** the per-account lock counts failures against the account found, whichever of email, mobile or username was typed; a wrong or unknown name counts against the IP only. **No nginx change is recommended**: it would raise lesson 13's risk (one nginx file serves production and dev) for no measured gain. What I do recommend: **read `allow_consecutive_login_attempts` and `allow_login_after_fail` on each tenant before the switch goes on** (still "not checked" anywhere; if the first is 0 there is no lock at all). **Honest limit:** a sweep of one known name across many IPs is not stopped by this. That is the residual risk Surbhi accepted on 16 Dec ("no expiry"), and the suffix length is the only lever left (OPS-24) | Release plan §5 pre-switch read; security requirements | Per tenant, two values read and written in the log. Local: 6 wrong sign-ins for a real account, then the right password, assert the account lock message (needs the bench's own lock settings on). The nginx 429 is **not** testable on the local bench unless nginx is in front; do not claim it from there | **P1** | |
| OPS-24 | **Suffix length is a security knob, and Surbhi should choose it knowing the number.** Four digits from 2-9 gives 4,096 per name (above). Six digits gives 262,144, which is about 36 days for one IP at the same rate [estimate]. The cost is a longer thing for a frontline worker to type once. No code cost either way | Spec: username rule | Test asserts the suffix length and the digit set (no 0 or 1) | **P2 · Consider** | ⚠ DECISION: keep 4, or move to 5 or 6 |
| OPS-25 | **"Show login message" is rate limited and permission checked on the server, by the rules in OPS-16 and OPS-17.** To make them testable: (1) `@frappe.whitelist(methods=["POST"])` plus `_limited(HR_KEY, "user", limit=30)`. **Fact:** that limit counts per signed-in user, **30 calls per hour** (`WINDOW_SECONDS = 60*60`, `field_app_limits.py:48`), the same as `make_sign_in` (`joiner_invite.py:518`). 30 an hour is enough for HR and too few for a script. (2) The role set is the one that makes the login, with `require_form_on()`; a refusal is logged through the existing `refuse` path. (3) The only argument is the submission name. (4) **Company scope:** an HR User from company B is refused company A's submission. I have **not** read how `make_sign_in` limits by company, so this is open, and it must be a test that fails first. (5) The refusal wording is the same for "not yours" and "not found", so the call cannot be used to list which submissions exist. (6) Response header `Cache-Control: no-store` | New endpoint in `joiner_invite.py` (or `joiner_to_employee.py`) | Tests: 31st call in an hour is refused; wrong role refused; other-company refused; GET refused; `no-store` present on the answer | **P1** | |
| OPS-26 | **What must not appear in logs: the starting password, and the message that contains it.** Never in: `frappe.log_error`, `logger`, a `frappe.throw` text, `msgprint`, a background-job argument, a command line, a Comment, a Version row, or a saved field. The message is rebuilt on each press from the username and the code constant; it is never stored. **Allowed in logs:** who pressed, which submission, outcome (done, refused for reason X), the username. The username is accepted as visible (Surbhi, 16 Dec). **Also:** the Frappe request log and nginx's access log hold the **URL**, not a POST body. The submission name goes in the body, never the URL | Promotion function and endpoint; `check_no_demo_passwords.py` | Test: run the promotion and the endpoint, then read Error Log, `frappe.logger` output and the Version table, and assert the starting password string is in none. **Break it once on purpose** (log it), watch the test fail, restore (verify-before-you-say-it, habit 5) | **P1** | |
| OPS-27 | **Monitoring: how we would notice the forced change quietly switching off.** The cause is one setting. **(a) Read `force_user_to_reset_password` on System Settings per tenant** at every release and every post-deploy check, and write the value. Expected: 0 or empty. If a tenant has it non-zero, tell Surbhi, because the redirect is already off for everyone there who had no date. **(b) A read-only count for the effect.** Promoted accounts with a `last_password_reset_date` set but **no `last_login`** (both fields exist on User, proven) are in an impossible state: they "chose" a password without ever signing in. The count should be 0. Identify the accounts through the joiner submission link, not by a guessed user type. **(c) No alert, no scheduled job.** A by-hand read at release is enough for a handful of tenants; a scheduler job would be a new moving part (lesson in `no-over-engineering.md`). Revisit only if (a) ever finds a non-zero value | Release plan §5 checks; the HR how-to (OPS-18, one line) | Test (the one that matters): in a test, tick the setting, save System Settings, then assert the gate **still** catches the account; if it cannot, the test documents that this is the failure and the how-to carries the warning. Note: test must run with `enable_password_policy` as on the bench | **P2** | ⚠ DECISION: by-hand read at each release, or a scheduled alert |
| OPS-28 | **Backups and the picture of a wrong promotion.** A wrong promotion is one of: wrong person linked; username blank or clashing; user type changed on the wrong account; password reset on the wrong account. **Data touched per press is small and local: one User row (type, username, password hash, role), the `Employee.user_id` link, one Redis cache key.** Therefore: (1) **No special backup per press.** The deploy's pre-deploy backup is the only rollback point and it is far too coarse for one person. (2) **Write one log line per promotion with the old user type and old roles**, so a by-hand undo knows what to put back. (3) **Undo is a by-hand runbook, not a button:** set the user type back to Website User, remove the Employee role, clear the username, set a new random password, clear `Employee.user_id`, clear the cache key. Write it in the how-to, and test it once on the local bench so it is known to work. (4) The dialog already says "This cannot be undone" (`01b` Screen 2). That wording is honest and should stay. (5) **Do not restore a database backup for one person.** It rolls back attendance, punches and leave for everyone since (OPS-6's table) | Spec; how-to; one log line in the promotion function | The by-hand undo is run once on the local bench and the account is read back as it was. Nothing is claimed otherwise | **P2** | ⚠ DECISION: accept by-hand undo, or ask for an Undo button (I do not recommend it) |
| OPS-29 | **Audit row for each view of the login message** (UX open question 7). A precedent exists: `log_an_export` writes one row in `Alvoraa Photo Access Log` with who, when, which submission, and no password (`joiner_invite.py:829-851`). **No new table is needed.** Without it, no one can say who opened a message that holds a live credential | Endpoint; decision belongs to `hrms-security-privacy-engineer` | If chosen: a test that one view makes one row and the row holds no password | **P2 · Consider** | ⚠ DECISION: log views, or not |
| OPS-30 | **Link while the username switch is off (brief Q5).** Operations needs the answer because it decides what state a half-done account can be left in. **My recommendation: the link still happens, no login is changed, HR is told in words.** That leaves the joiner's temporary login exactly as it was, which is the least to undo. The opposite (change type and password but no username) would leave an employee login nobody can use | Spec state C2 | Test: switch off, press, assert user type, password and username are all unchanged and the Employee link is made | **P1** | ⚠ DECISION: the link still happens when the switch is off, yes or no |
| OPS-31 | **Capital letters and the custom sign-in page.** The brief's open question 8 is an ops risk too: if a phone keyboard capitalises the first letter and sign-in fails, HR gets a call per joiner. Confirm before release: the page `alvoraa-login.html` accepts a username (OPS-13); a capitalised first letter signs in. **Not checked** on any phone. The page's hint text is read from `allow_login_using_mobile_number` only (`alvoraa_login.py:76`), and Frappe's own page reads the username setting at `www/login.py:109`, so **our page may not mention the username switch at all** | Engineer; `alvoraa-login.html` and `.py` | Real-HTTP test: sign in by username, by `Username` with a capital, by email; each must give the same account. Then once on a real Android phone | **P1** | |
| OPS-32 | **Run cost and weight: nothing new.** No worker, queue, container, volume, nginx or dependency (as §1). One User write, one Employee link, one text build per press; **estimate, not measured**, well under the 500 ms API budget in `nfr-budget.md`. Password hashing is the slow step [estimate] | n/a | Time the press once on the local bench and write the number | **P3 · FYI** | |

### Local bench: what it takes to test this at all

**Fact:** a stack named `a104t` is running now: `a104t-bench` (image `alvoraa-app:dev-52f54cf`), `a104t-db`, `a104t-redis`; the bench exposes no host port in `docker ps`. **Not checked:** which port a browser would use, or whether `dev-52f54cf` contains this slice's code. Both are the engineer's to confirm. What the tests need:

1. **A site with the switch on:** set `allow_login_using_user_name` to 1 on the local test site only, and read it back. Also test with it off (OPS-20, OPS-30). Restore it after.
2. **Real HTTP for sign-in.** A unit test that calls a Python function does not prove the hook and the lock work. The brief says the same (the real-HTTP test). Use the `before_request` hook through an actual request, as `field_app_join.py` tests already do for similar gates [not re-read by me].
3. **The lock settings on:** `allow_consecutive_login_attempts` greater than 0 for the lockout test (OPS-23). Set and restore.
4. **Password policy on, score 2:** the same values as the measured run (`enable_password_policy = 1`, `minimum_password_score = 2`). The password goes through the form-field path, so the check runs. If the code sets it by a path that skips the policy, say so.
5. **A throwaway second user** with the same stem in another case (OPS-22), and a Devanagari-only name (OPS-22e).
6. **Settings changed during a test are restored in the test's tear-down**, and the System Settings tick for OPS-27 must be undone, because a stamped reset date on the shared test site hides the failure from every later test. Use a fresh site built the way CI builds one (lesson 6).
7. **Not testable on the bench:** the nginx 429 (needs nginx in front), a clipboard call over plain HTTP (the fallback path runs instead), Hindi on a real phone, a capitalised keyboard. These are the only checks of those and are in the release readiness section, §5.
8. **Stop the containers you started** when the test run ends (usage-discipline §6). I started none.

### Questions only Surbhi or the engineer can answer

1. **(Must know, Surbhi)** Link while the switch is off: yes or no (OPS-30). Default I would use: yes, link and change nothing else.
2. **(Must know, Surbhi)** Keep four digits (OPS-24)? Default: keep, unless a longer one costs nothing to frontline staff.
3. **(Should know, engineer)** Does the engineer read back the username after the write, and does the company-scope rule exist on `make_sign_in` (OPS-22, OPS-25)? I did not read it.
4. **(Should know, engineer)** Does `alvoraa-login.html` accept a username today (OPS-31)? I read only the `fetch` line.
5. **(Should know, ops at §5)** Tenant values of the two lock settings and `force_user_to_reset_password`: read-only, per tenant, at the dry run. I could not check that.

### ⚠ DECISION: the items that need Surbhi's explicit word

| Item | The decision |
|---|---|
| ⚠ DECISION OPS-20 | Switch `allow_login_using_user_name` on, **tenant by tenant**, each in words, by a named person. Never by the code |
| ⚠ DECISION OPS-24 | Suffix: 4 digits (4,096 per name) or longer |
| ⚠ DECISION OPS-27 | Notice the silent switch-off by a by-hand read at each release, or build a scheduled alert (I recommend by hand) |
| ⚠ DECISION OPS-28 | Accept that undoing a wrong promotion is a by-hand runbook, not a button |
| ⚠ DECISION OPS-29 | Log who views the login message, or do not (the security engineer advises) |
| ⚠ DECISION OPS-30 | When the username switch is off: does the link still happen |

Everything else above is a requirement to trace into the spec, with no choice for Surbhi.

### Subtract pass

I removed: an nginx change, a scheduled job and alert for OPS-27, a lock or queue for the username race, an Undo button, a new audit table, and a per-press database backup. I kept one bounded 5-draw retry (OPS-22d), because with a unique index and a silent-blank trap a single failed write would otherwise reach a joiner as a wrong message. I removed nothing else.

### Leftovers

I wrote only this section (appended; §1 and §2 untouched). I ran read-only `docker exec` reads in `a104t-bench` and file reads in the worktree. No site, setting, commit, push or deploy was changed.

---

## §4 Strategy — where I agree and disagree with the engineer (16 Dec 2026)

Advice only. The Decision column is Surbhi's. I ran no deploy, push, migrate, build or clear-cache, and changed no site, setting or file outside this one. **Risk tier: 1.** Next free ID is OPS-33.

**What I read.** Worktree `slice-104`, branch `slice/104-held-days-month-end`, HEAD `a92e0cae1`. `origin/dev` fetched today: `6d026a6dc` (7 commits ahead of slice-104; 8 of slice-104's are not on dev). Files: `00-impact-analysis.md`, `00-counsel-answers-2026-12-16.md`, `joiner_housekeeping.py`, `alvoraa_joiner_submission.py` (erase, `_delete_the_sign_in`), `hooks.py`, `auth.py`, `own_record_permission.py`, `deploy.yml` (plan job), `deploy/Dockerfile` (pins), `ci.yml` (heading scan). Frappe source read in container **`a104t-bench`** (local, read-only): `auth.py`, `app.py`, `utils/error.py`. I also read the other 181 worktree's diff (below).

### Bad news first

1. **The rollback hazard is not in the engineer's plan (P1).** Once any login is promoted, **rolling back to an older image would let the old 03:00 job delete it**, because the old code has no guard. Production only pulls an image during a deploy (lesson 20), so "rollback" means exactly that. Fact: the retention job is the old code until the new image is back. See OPS-33.
2. **There is a second slice 182, active today (P2).** Worktree `181-deduction-limit`, branch `slice/181-deduction-limit`, last commit 17:35 today ("Slice 182: product manager's final review"). **Its committed diff against `origin/dev` touches `hooks.py` and `test_portal_security_010.py`**, the same two hot files this slice edits. The engineer's parallel check covered uncommitted changes only and named "unpushed commits" as not checked. I checked: proven. See OPS-38.
3. **The engineer's release check proves less than it says (P1).** It cannot test the guard. See OPS-34.
4. **A log line written inside the failing request will vanish (P2).** See OPS-36.

### Where I agree and disagree, in one table

| # | Engineer's choice | My view | Why, in one line |
|---|---|---|---|
| 1 | One early return in `_delete_the_sign_in`, keyed on "an Employee has `user_id` = this account" | **Agree** | One caller of `_delete_the_sign_in`, four of `erase`. Every deletion path goes through it (checked below) |
| 1b | Release check: count hired rows, enabled, Employee-linked, expect 0 | **Disagree: replace** | Wrong filter, and it cannot see the guard fail. OPS-34 |
| 2 | Ten steps, `clear_sessions` last, audit row with `commit=False`, closer skipped by a flag | **Agree, with two additions** | Rollback is real (proven). Add a commit-count test and a log that survives a rollback. OPS-35, OPS-36 |
| 3 | Expiry judged at sign-in, no job, reuse `expires_on` | **Agree** | One indexed read; nothing to stall. I would cut it further (below) |
| 4 | New `on_login` entry that raises `AuthenticationError` | **Agree it is needed; disagree with the shape** | Must read `login_manager.user`, must fail open on a lookup error, must log a refusal. OPS-37 |
| 4b | A5: add a login-page sentence because a worker "would retype and risk the lockout" | **Agree with the sentence, disagree with the reason** | A refusal here does not count as a failed attempt. It is a phone-call saver, not a lockout saver |
| 5 | The nightly expire job never touches a hired row | **Verified: true** | `LIVE = ("Invited", "Submitted")`, and the job filters on it |
| 6 | Own worktree from `origin/dev` | **Agree** | Name below. Not in slice-104 |
| 7 | No new container, queue, dependency, nginx change, image change | **Agree** | Nothing in `deploy/` needs to move |

### 1. The retention fix

**Verified (Fact, read this session in `joiner_housekeeping.py` and `alvoraa_joiner_submission.py`).** `erase(` has callers at `joiner_housekeeping.py:161` (hired), `:203` (did not join), `:219` (the 90-day backstop) and `joiner_invite.py:938` (Purge). `erase` calls `_delete_the_sign_in` once. So a guard inside it covers all four. **Worth saying out loud: the 90-day backstop at `:219` takes rows in ANY state** (`_todo({"creation": ("<", cutoff)})`), and the "keep rows that still hold files" guard (`_still_holds_its_documents`) is only in the hired pass. So the backstop would delete a promoted login on day 90 even if the hired pass skipped it. The one guard covers that too. This is why I prefer it to guarding at the call sites.

**Two small requirements on the guard:**
- **The Employee lookup must sit outside the `try` and must not be wrapped in the `except: pass` fallback.** If the lookup errors, the nightly pass should stop for that row and the scheduler log it, not carry on and delete. That is the safe direction.
- **After a "kept" return, `erase` still strips the shell and sets `erased_on`.** That is what the engineer wants (A3). Fine. But `erase` logs `sign-in gone: {account}`, so the value becomes `kept`. That string is what I use to prove the guard on a live night (below).

**The proposed release check, judged. Not right, and not enough.**
1. **"Enabled" is the wrong filter.** The guard does not look at `enabled`. A disabled leaver's login is protected too. Filter on the link only.
2. **It is only meaningful before the first promotion on a tenant.** After one real promotion it is non-zero on purpose. So it cannot be the post-deploy check.
3. **It cannot see the guard fail.** It counts rows that should not exist. It does not show that a promoted login survived a 03:00 run. The failure that matters is "a promoted account is gone", and the check does not look for that.
4. The engineer's statement "no row can be promoted before the fix ships" is **reasoned, not checked**. It holds because the guard is the first commit. It only stays true if the commits go out together (OPS-33 asks for one push).

**What I would run instead (quoted, NOT run by me; read-only; for Surbhi or the ops person to approve, per tenant, names the site each time).** Column and table names read from the doctype JSON: `user`, `status`, `employee`, `erased_on` on the submission; `source`, `employee` on `Alvoraa Photo Access Log`; `user_id` on Employee.

| When | What | Expected |
|---|---|---|
| **Before** the deploy | A. Any submission whose `user` is some Employee's `user_id`, any status, enabled or not | **0 rows.** If not 0, stop and look: the guard will now protect an account the old job would have deleted |
| **Before** the deploy | B. `force_user_to_reset_password` value, `session_expiry`, lockout settings, `allow_login_using_user_name` (OPS-20, 27) | Write each value read. Not checked on any live tenant |
| **Just after** the deploy | C. Rerun A. Nothing should have changed on a tenant with the username switch off | Same as before |
| **Next morning after the first real promotion on a tenant** | D. For every audit row `source = "Joiner login handed over"`: join its `employee` to `Employee.user_id` to `User`; list any where the Employee has no `user_id`, the User does not exist, or it is disabled | **0, or each one explained** (a leaver is explained). Also read the bench log for the `alvoraa` logger: the 03:00 line should show `sign-in gone: kept` for that row |
| **Same morning** | E. The half-promotion sweep in OPS-35 | **0 rows** |
| **Same morning** | F. Count of `Error Log` rows titled "Joiner retention" before and after | No new row |

**[ASSUMPTION] for D:** the engineer writes the Employee on the handover audit row. The analysis says the row carries the old type and roles but I did not see it say the `employee` field is filled. One question for the engineer below.

**Do not run `joiner_housekeeping.daily` on a tenant to "prove" the guard.** It erases every eligible real row on that site, not just the test one. The live proof is to wait for the real 03:00 run and read D. The guard is proved on a throwaway local site, and by breaking it on purpose first, as the engineer has already said.

### 2. Order of steps and the transaction boundary

**What I verified in Frappe v16.35.0, container `a104t-bench` (Fact).** `app.py:181-184` and `:468`: on any exception the request is rolled back; on a POST that does not fail it commits. So an unexpected error in steps 2 to 9 undoes the Employee link, the type, the roles, the username, the password, the status and the audit row. The engineer is right. **The Dockerfile pins `FRAPPE_TAG=v16.35.0` (line 50), the same version, so what the engineer read is what ships (Fact).**

**Operational risk of a half-completed promotion: low, but only if nothing between steps 2 and 9 commits.** There are two ways to a half state:
1. **A commit hidden in steps 2 to 9** (a hook on Employee or User save that commits). Then the rollback keeps the early steps. This is the real risk, and the engineer's only guard is reading. **Recommend a test that counts calls to `frappe.db.commit` during `promote` and expects exactly one, from `clear_sessions`.** Cheap, and it fails for the right reason if a later Frappe or HRMS update adds a commit. (OPS-35)
2. **Step 10 fails after its commit.** Everything is done and durable. Only "end the old sessions" and the cache clears are missing. **HR sees an error on a promotion that actually succeeded.** Pressing Link again is refused ("already linked"). HR must press **Issue a new password** instead. Recommend the error sentence for this one case say so. (OPS-35)

**What each looks like, and how an operator finds it.**
- *Clean rollback:* HR sees one plain sentence. **No audit row, no Employee link, nothing else changed.** The only trace is the log line (OPS-36).
- *Hidden commit (half state):* an Employee has `user_id` equal to a joiner account **but the submission is not "Made an employee"**. Sweep (quoted, not run): submissions joined to `Employee.user_id = submission.user` where `status <> "Made an employee"`. **Expect 0.** A second sweep: hired rows joined to an Employee link with **no** "Joiner login handed over" audit row. Non-zero only for promotions that started after deploy (run query A first for the baseline).
- *Step 10 failure:* audit row exists, Error Log has a traceback inside `clear_sessions`, account is promoted, old joiner sessions may still be alive (they remain locked to the password page by the lock, so the exposure is small).

### 3. Expiry at sign-in, no job: **agree**

It is the smaller thing. A job is one more moving part for a rule that must hold at the instant of sign-in. Verified: the existing job closes only `Invited` and `Submitted` rows (below), so reusing `expires_on` collides with nothing.

**Cost of the extra read on the busiest tenant. Estimate, not measured.** Basis: DTC has about 500 logins (project memory: 495 can upload, not re-counted today). A guess of 500 to 1,500 sign-ins a day gives one single-column read each, well under 5 ms [estimate; typical for a primary-key read on the same host]. About **7 s of database time a day at the high end**, against a password hash that already costs far more. No NFR in `nfr-budget.md` is threatened: the login is not a whitelisted API call, and I found no login budget in the file.

**One improvement, which also removes the cost for settled staff.** The engineer says settled staff "pay one field read that `home_page_for` already makes". **I read `home_page_for`: it checks `Employee` by `user_id`, not `last_password_reset_date`, so that read is new.** The existing `_has_chosen_own_password(user)` (`auth.py:315-322`) already reads that field **through Redis**. Recommend the hook call it. Then every settled login costs a Redis hit, no SQL. The unique-index read on the submission is only reached by accounts with no own password. (OPS-37)

**Two cautions the engineer already named, which I confirm:** it does not end an open session (`session_expiry` is `170:00` on `test_site`; live tenants not checked), and the expired sentence only helps if the page can show it.

### 4. The new `on_login` hook: login path for every user

**Correction to the framing first: `on_login` already has two entries** (`hooks.py:27-30`: `auth.on_login`, `own_record_permission.on_login`). This adds a third. It is not a new hook point. Everything the existing two do already runs on every sign-in.

**If the hook errors, does nobody sign in? Yes, unless it is written not to.** Fact, `auth.py:330-332` in Frappe: `run_trigger` is a plain loop with **no try/except**, so one unhandled exception stops that sign-in. And it is every user, because every sign-in runs the loop. The existing `own_record_permission.on_login` wraps its work for exactly this reason ("never blocks a sign-in"). `auth.on_login` does not.

**What I recommend the shape to be:**
1. Put the lookup in a `try`. On any error, log one line and **let the sign-in go on**. The only thing raised outside the `try` is the deliberate expiry refusal.
2. **Fail open on a lookup error, and tell Surbhi plainly what that means.** An expired starting password could then work on one sign-in during a database fault. The forced-change lock still confines that person to the password page, so the exposure is small and short. The opposite choice (fail closed) locks out every user whenever the lookup breaks. That is the trade slice 072 already made. Counsel's fail-closed ask was about the password screen, not this hook. **This is Surbhi's to accept.**
3. **Read `login_manager.user`, not `frappe.session.user`.** In Frappe's `login()`, `authenticate` sets `self.user`, and I found no place that sets `frappe.session.user` before `run_trigger` (INFERRED from reading `auth.py`; not run). `own_record_permission.on_login` uses `login_manager.user`. `auth.on_login` reads `frappe.session.user` and returns on "Guest". **If I am right, the new hook would silently do nothing for everybody.** The test must be over real HTTP: an expired account is refused at `/api/method/login`, and an unexpired twin is let in. A unit call that sets the user first would pass for the wrong reason.
4. **Put it first in the list,** so a refused sign-in does not also run the own-record write.
5. **Write one log line for each refusal** (`frappe.logger("alvoraa")`, the submission name, no name or login). Fact: this refusal does not go through Frappe's `fail()`, so **it leaves no failed-login row in Activity Log.** Without a line, an operator cannot tell "expired passwords are being refused" from "nothing is happening".

**Rate limiting.** Fact: nginx limits `/api/method/login` to 5 a minute per IP, burst 3 (`nginx.conf:81`, from §3), unchanged and not touched by this slice. Frappe's per-account lockout runs inside `authenticate`, **before** `on_login`. Read in `a104t-bench`, `auth.py:282-293`: a correct password calls `add_success_attempt()`; only then does `post_login` run our hook. So **a refusal at `on_login` is not counted as a failure.** Two consequences:
- **Disagreement with the engineer's A5 reason.** A worker with an expired password who retypes it is not heading for a lockout. The sentence on the sign-in page is still worth a few lines, because otherwise they see "Incorrect email or password", retype it, and phone HR confused. That is the reason, and it is small.
- **A minor oracle, accepted:** an expired-but-correct password is distinguishable from a wrong one. Only someone who already knows the password learns this. And a refused expired sign-in resets that IP's and account's failure counters like any success. Tiny and not a recommendation to change anything (P4).

**Existing login tests.** Fact: 10 test files already do a real sign-in (`LoginManager`, `/api/method/login` or `post_login`), including `test_joiner_sign_in_alv394.py`. All of them will now run this hook, almost all down the "no submission row" exit. `test_own_record_permission_alv249.py:359` asserts the old hook is in the list; it will not break when a third is added. Run those files as the neighbours, not the whole suite (usage-discipline §4). **Add one query-count assertion**: a settled account costs the same number of queries whether the tenant has 20 or 1,000 users (the NFR rule). Also add a test that a forced exception inside the lookup lets the sign-in through.

### 5. The nightly expire job and a hired row: verified

**Fact (read):** `LIVE = ("Invited", "Submitted")` at `alvoraa_joiner_submission.py:30`. `expire_the_dead_sign_ins` (`joiner_housekeeping.py:367-399`) filters `status in LIVE and expires_on < now()`. A "Made an employee" row is not in `LIVE`, so the job never closes it. `joiner_public.py:154` also reads `expires_on`, but only after it has refused any row whose status is not Invited or Submitted, so a hired row never reaches it. **`joiner_invite.py:617` is the only production write of `expires_on`**, so the engineer's new writes at issue time do not fight any other code. Not checked: tests that set `expires_on` on a hired row.

**One related fact that is easy to miss:** the other job in that file, `_erase_the_ones_who_did_not_join`, filters Cancelled and Expired. A promoted row is neither. Fine.

### 6. Branch and worktree: confirmed

**Fact:** `origin/dev` is `6d026a6dc`. slice-104 is 7 commits behind it and 8 ahead. **Fact:** `git diff HEAD origin/dev` filtered for `joiner`, `hooks.py`, `auth.py` and `photo_access` returned nothing, so the engineer's "none of the seven touch a joiner file" holds. (An empty result, but my filter was broad and matches the engineer's own count.) Building in slice-104 would put 8 held-days commits into a joiner release.

**Names I recommend:**
- **Worktree:** `/Users/mac/hr-app/.claude/worktrees/182-joiner-to-employee-handover`. It does not exist yet, and it does not collide with `181-deduction-limit`.
- **Branch:** `slice/182-joiner-to-employee-handover`, cut from fresh `origin/dev`.
- **Commit prefix: use `ALV-711`, not "Slice 182".** Two slices carry the number 181 today (`docs/slices/182-joiner-to-employee-handover` here, `181-deduction-limit` in another worktree; the second is not on `origin/dev` yet). A commit starting "Slice 182:" will be wrong half the time. Recommend Surbhi renumbers one of them before either reaches `dev`.

### Migration, install order, CI gates, pinning

| Topic | What I found |
|---|---|
| **Migrate** | Fact: an automatic push to `dev` or `main` sets `migrate=true` (`deploy.yml:159`) and runs `bench --site all migrate`. This slice's only schema change is three new options on one Select field (`Alvoraa Photo Access Log.source`). **No patch, no new table, no new field.** INFERRED: a Select option change does not alter the column, so the migrate is cheap. Not run. The username switch is not written by migrate (INFERRED, OPS-21). Do the dry run on a copy (`REHEARSAL.md`) and read the switch back before and after |
| **Install order** | There is no app to install. Order is: (1) guard + its test, (2) the rest, **all in ONE push to `dev`** (CLAUDE.md: several pushes cancel each other, and a push with the promotion but not the guard must never exist on its own). The spike (A or B user type) comes first, locally, before the promotion code. The code is inert on a tenant until a human turns the username switch on there (OPS-20) |
| **Image and Compose** | **No change.** No new container, volume, queue, worker, env var or nginx edit. `deploy/nginx.conf` is untouched, so lesson 13's risk does not apply. Not run: `scripts/check_nginx_parses.sh` |
| **Version pinning** | **No new dependency.** Frappe `v16.35.0` and ERPNext `v16.36.0` are pinned tags in `deploy/Dockerfile` (lines 50-51), not moving branches |
| **CI gates to add** | (1) The `ignore_permissions` ceiling row for the new file, in `test_portal_security_010.py` (the engineer has it; see OPS-38). (2) The `check_no_demo_passwords.py` extension the engineer already planned. (3) The commit-count test (OPS-35). (4) The real-HTTP expiry tests (section 4). (5) A static test that nothing in the diff writes `allow_login_using_user_name`. (6) **A guard test that has been seen to fail first:** remove the early return, watch the test fail, restore |
| **Docs** | Run `scripts/check_app_integrity.py`. It passes trivially: no new doctype, nothing redefined |

### OPS rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| OPS-33 | **Ship the guard and the promotion in one push, and write the rollback plan before the first real promotion.** Rollback after any promotion is not "redeploy the previous tag": the old image's nightly job deletes promoted logins. If a rollback is ever needed after a promotion, before it, **put `legal_hold` on the promoted rows** (Fact: `_todo` skips `legal_hold = 1` rows, and `erase` returns early unless HR's Purge forces it). That is a data change, so it is Surbhi's call at the time. Better: roll forward, not back | Without a guard in the running image, 03:00 deletes live logins | Real people lose their login at night. Silent | **P1 · Recommend** | |
| OPS-34 | **Replace the engineer's release check with the table in section 1:** before (A, B), just after (C), next morning after the first real promotion (D, E, F). Drop the "enabled" filter. Do not run the nightly job by hand on a real tenant | The old check cannot see the guard fail | A guard that is missing or broken goes unseen until someone's login is gone | **P1 · Recommend** | |
| OPS-35 | **Test the transaction, not just read it.** (a) Count `frappe.db.commit` calls during `promote`: exactly one. (b) Add the half-promotion sweep (an Employee linked to a submission's login while the status is not "Made an employee") to the release checks. (c) For a step 10 failure, the error text tells HR to press Issue a new password, not Link again | A hidden commit turns a clean rollback into a half state | An Employee linked, a login half changed, and HR told it failed | **P2 · Recommend** | |
| OPS-36 | **Do not rely on `frappe.log_error` inside the failing request.** Fact: Frappe rolls the request back after it logs (`app.py:181-184`), and `log_error_snapshot` only runs for HTTP 500 or above (`:448`). A plain `frappe.throw` is a 417, so **it logs nothing**. Write one line on `frappe.logger("alvoraa")` (file, survives rollback) with the submission name, the step number and the exception class, never a password or a name. Or call `frappe.log_error(..., defer_insert=True)`, which goes to Redis. The same rule for refusals in OPS-37 | An error inside the rolled-back transaction is erased with it | HR says "it failed", and nothing in any log says why | **P2 · Recommend** | |
| OPS-37 | **Shape the `on_login` entry as in section 4:** lookup inside a `try` that fails open; read `login_manager.user`; call `_has_chosen_own_password` first; first in the list; one log line per refusal; tested over real HTTP with an unexpired twin and with a forced error | An uncaught error blocks every sign-in on the tenant. A wrong user variable makes the hook do nothing | Either everyone is locked out, or expiry is silently off | **P1 · Recommend** | ⚠ DECISION: accept fail-open on a lookup error, for this hook only |
| OPS-38 | **Talk to the other slice 182 before either rebases.** Its committed diff changes `hooks.py` (adds `doc_events` for Company, Payroll Entry, Salary Slip) and the ceiling dict in `test_portal_security_010.py`. This slice adds a `doc_events["System Settings"]` entry, an `on_login` entry and a ceiling row. Probably different lines, but both rebase onto the same file. Rebase just before pushing; read the incoming diff; name the commits that came in. Renumber one slice | Two slices, one number, two hot files | A conflicted `hooks.py` is a silent break of every hook on the site | **P2 · Recommend** | |
| OPS-39 | **Take the rollback time from the log, not from memory.** Lesson 22: the deploy loop wastes about 7 minutes per deploy and rollback (6 min 54 s dev, 7 min 09 s production, 22 Sep). I did not re-measure | A rollback plan with a wrong time is not a plan | Surprise during an incident | **P3 · FYI** | |
| OPS-40 | **§3 is partly out of date after counsel's answers.** OPS-24's 4,096 figure assumed four digits; six digits give 262,144, and the password is now unique per worker, so the "shared password" risk in §1 and the OPS-2 style items are moot. OPS-26 (nothing in logs) is now stronger: the unique password must never reach the log, the Redis queue or a job argument (engineer's 2.6 covers this). Read the §3 rows with that in mind | Avoid a later agent quoting a stale number | Wrong advice quoted back | **P4 · FYI** | |

### Questions for the engineer (one each, with my default)

1. **Does the handover audit row fill the `employee` field?** My check D depends on it. Default: yes, fill it.
2. **Can the Employee lookup in the guard sit outside the `except`?** Default: yes.
3. **Is any code between steps 2 and 9 known to commit?** Default: I assume Employee and User saves in HRMS do not. Not checked; the commit-count test answers it.

### PROVEN, INFERRED, NOT CHECKED

**PROVEN (read or ran a read, this session):** `erase` callers and the single `_delete_the_sign_in` call; the 90-day backstop takes rows of any state; `LIVE = ("Invited", "Submitted")` and the expire job filters on it; `expires_on` is written only at `joiner_invite.py:617`; `on_login` already has two entries; Frappe `run_trigger` has no try/except; `authenticate` counts a success before `post_login` runs the hook; Frappe rolls back a failed request after taking the error snapshot, and snapshots only for HTTP 500+; `deploy.yml` sets `migrate=true` for automatic deploys and runs `bench --site all migrate`; Dockerfile pins Frappe v16.35.0 = the bench's v16.35.0; `origin/dev` = `6d026a6dc`; slice-104 is 7 behind and 8 ahead; no joiner/hooks/auth/photo-access file differs; the other 181 worktree's committed diff touches `hooks.py` and `test_portal_security_010.py`; 10 test files do a real sign-in; `home_page_for` does not read `last_password_reset_date`.

**INFERRED:** that `frappe.session.user` is still "Guest" during `on_login` (no assignment seen before `run_trigger`; not run, which is why the real-HTTP test is needed); that a Select option change does not alter a column; that `migrate` leaves the username switch alone; the login cost figure (estimate); that Employee and User saves in HRMS do not commit.

**NOT CHECKED:** any live tenant (every setting, every count); whether a rollback tag exists in the `alvoraa-app` package; the SQL in section 1 (quoted, not run); `check_nginx_parses.sh`; real login volume on DTC; Frappe behaviour on a real phone; unpushed commits on branches other than the one named; the 26 existing `link_the_employee` test call sites.

### Subtract pass

I removed from my own draft: a request for a scheduled alert on expiry refusals (a log line is enough); a request to move the retention guard to each call site (one guard is the smaller thing); a suggestion to run the nightly job by hand on dev (it is destructive on real rows); a per-tenant canary promotion plan (that belongs in §5). I kept the commit-count test, because it is the only thing that tells us the engineer's rollback story is true.

### Leftovers

I appended only this section to `07-devops-inputs.md`. §1 to §3 untouched. Only read-only commands: file reads, `git` reads, `git fetch origin dev` (updates the remote-tracking ref only), and `docker exec` reads in `a104t-bench`. No container started or stopped, no site changed, no file outside this one written.

---

## §5 Release readiness (17 Dec 2026)

Advice only. The Decision column is for Surbhi. I ran no deploy, push, migrate, build, clear-cache or restart, and changed no site, setting or file outside this one. **Risk tier: 1.** Next free ID was OPS-41.

### What I read

| Read | Where |
|---|---|
| Branch | worktree `/Users/mac/hr-app/.claude/worktrees/182-joiner-to-employee-handover`, `slice/182-joiner-to-employee-handover`, head **`d80954c85`**, 8 commits, all `ALV-711:`, merge base **`193f1c26f`** |
| `origin/dev` | `193f1c26f` (fetched today, nothing new since the branch was cut). `origin/main` is `b1ba19e42` |
| Diff of the branch | 15 files, `git diff origin/dev...HEAD`. **None** is a workflow, Dockerfile, compose file, `nginx.conf` or `patches.txt` (grep of the file list, empty) |
| Pipeline | `.github/workflows/deploy.yml`, `DEPLOYMENT_RUNBOOK.md` (§6 to §8 are from the August rename and partly stale), `docs/runbooks/2026-09-production-release.md`, `REHEARSAL.md` |
| Code | `auth.py`, `joiner_login.py`, `joiner_housekeeping.py`, `alvoraa_joiner_submission.py`, `joiner_invite.py`, `hooks.py`, the form JS |
| Not read | any live site, the server, the production image tag. I tried the package list: **403, my token lacks `read:packages`** |

### Bad news first

**1. I must correct my own §4 (OPS-34, check D).** I wrote that the morning-after check can read a `sign-in gone: kept` line in the `alvoraa` log. **That line is written at INFO** (`alvoraa_joiner_submission.py:270`), and Frappe's level on a server is ERROR. It is the same trap as defect 2 below. **Withdrawn.** The proof is now a database read (OPS-42). I also said the handover audit row would carry the `employee` field. **It does not**: `_write_joiner_row` sets only `reference_name` (the submission), `source`, `viewed_by`, `viewed_at`, `reason`. The queries below join through the submission instead.

**2. Rollback is the wrong tool and the plan must say so.** After a promotion, rolling back removes four things at once: the guard, the 7-day expiry, the lock on the reset setting, and **the "Sent to wrong number" button**. Counsel's duty to report a leaked password does not go away with the image. Roll forward. OPS-41.

**3. The deploy is NOT inert, even with every username switch off.** Four things go live on every tenant at once (OPS-48). The username switch only decides whether a *login gets made*.

**4. A promoted worker can sign in by username only.** `joiner_login.py` has no rename: the account keeps its `joiner-<hash>@joiner.invalid` name (line 93, grep found no `rename`). So **switching `allow_login_using_user_name` off later locks out every promoted worker.** It is not a safe "off switch" for a code fault.

**5. The guard is exercised when the row ages out, not always the first night.** The nightly "hired" pass skips a row that still holds uploaded files (`_still_holds_its_documents`). A promoted row with files is first tested by the guard when its files go (30-day clock) or on day 90 (backstop). OPS-42 says which morning to look.

### What PROVEN, INFERRED and NOT CHECKED mean in this section

- **PROVEN**: I read it or ran a read this session. Named where it matters.
- **INFERRED**: reasoned from something I read. Says from what.
- **NOT CHECKED**: I could not. A complete answer.
- Every SQL and shell command below is **quoted, not run** (no live site was probed, and the Mac stack is stopped). Run a new command on dev first and read what it prints. **A command that prints nothing did not necessarily run** (lesson 19): each batch starts with a line that must print a database name.

### The gates (open, not risks)

| Gate | What closes it | Who | Status |
|---|---|---|---|
| **G1 Hindi** | Surbhi reads the Hindi and says so in words. Nothing in Hindi reaches a real person before | Surbhi | Open |
| **G2 Desk screens** | A person opens H1 to H8 of `04-test-report.md` §9 **on the local stack first** (a182 on a port, made-up people), then repeats H1, H5, H6 on dev (OPS-47). No JavaScript has been opened in a browser (PROVEN: test report) | Surbhi or a named person | Open |
| **G3 Migrate rehearsal** | OPS-43, local, before any push | Engineer / DevOps | Open |
| **G4 Two P2 defects** | Each fixed, or Surbhi accepts it in writing (OPS-44, OPS-45) | Surbhi | Open |
| **G5 Rebase** | `git fetch origin dev`, rebase, read every incoming diff, name the commits that came in. `hooks.py` and `test_portal_security_010.py` are hot files (OPS-38). Today nothing has come in | Engineer | Open at push time |
| **G6 One push** | All 8 commits (and any fix commits) go in **one** push. A push with the promotion and without the guard must never exist | Surbhi pushes | Open |

### Rollout, local to dev to main

| Step | What | Who says yes |
|---|---|---|
| 0 Local | G1 to G5. `check_app_integrity.py`, `check_no_demo_passwords.py`, `check_nginx_parses.sh` not needed (nginx untouched) | Surbhi |
| 1 Dev push | **For Surbhi to approve.** Bring the branch into `dev` by rebase then `git merge --ff-only` (CLAUDE.md §1), then `git push origin dev`. Build Image runs, then Deploy runs by itself on `devstack`, pin file `.image.dev.env`, tag `dev-<first 7 of the new dev tip>` (PROVEN in `deploy.yml`). **The automatic Deploy uses `main`'s copy of the workflow (lesson 14).** This slice does not change the workflow, so that is fine | Surbhi, in words: "push to dev" |
| 2 Dev checks | OPS-42 "before" and "just after", then OPS-47 on dev | Surbhi |
| 3 Dev switch-on | Only if she wants it on dev: OPS-46, tenant `dev.alvoraa.co` first | Surbhi |
| 4 Main | **For Surbhi to approve, night window IST, her word** (memory: main pushes at night). `main` takes **everything on dev**, not only this slice: PROVEN 50 commits on dev not on main (and 42 on main not on dev, so the two have diverged). Of those 50: **no `patches.txt` change, no DocType JSON change** (my greps, empty). So the production migrate carries this slice's three options and nothing else schema-wise. Slice 181 (deduction limit) is in that 50. I did not check what it still needs | Surbhi |
| 5 Production switch-on | **Never in the same session as the release.** Tenant by tenant, OPS-46, DTC last | Surbhi, per tenant |

### OPS rows

| ID | Recommendation | Why | Cost of ignoring it | Level | Decision |
|---|---|---|---|---|---|
| **OPS-41** (closes OPS-33) | **Roll forward, never back. If a rollback is ever forced, set the brake first.** Plan below | Old image deletes promoted logins nightly and has no wrong-number button | Real workers lose their login silently, and HR cannot cancel a leaked password | **P1 · Recommend** | |
| **OPS-42** (closes OPS-34) | **Three-stage check, exact queries below.** Withdraws my "log line" proof | A guard that is missing goes unseen until a login is gone | Silent loss of a login | **P1 · Recommend** | |
| **OPS-43** | **Migrate rehearsal: local, break first, then migrate.** Steps below | One bad migrate on `--site all` can stop halfway (the 1,780 deletes case) | Later sites silently left behind | **P1 · Recommend** | |
| **OPS-44** | **AC-101 (2.0 s against 500 ms): Surbhi accepts it in writing, after one measurement on dev.** Not a blocker | Cost is inside Frappe's own `Employee.update_user`; once per hire; screen freezes during the call | See below | **P2 · Recommend** | ⚠ DECISION |
| **OPS-45** | **Refusal log line: fix before the dev push, one line.** Use the existing `security_logger()` | Line is at WARNING, never written on a server | HR and ops cannot see refusals. The 7-day rule still works | **P2 · Recommend** | ⚠ DECISION |
| **OPS-46** | **Per-tenant switch-on: counts first, her word per tenant, DTC last.** Below | Flipping the switch lets every existing staff account sign in by a short name | Guessable keys on privileged accounts | **P1 · Recommend** | ⚠ DECISION per tenant |
| **OPS-47** | **Three things a bench cannot test, checked by a human on dev.** Below | nginx, a real phone, a real https page | Found by the first worker | **P2 · Recommend** | |
| **OPS-48** | **Say out loud what the deploy changes with every switch off.** Below | "Inert" is false | A surprise on the day | **P2 · FYI** | |
| **OPS-49** | **Write the by-hand undo (OPS-28) before the first real promotion on production, not before dev.** Nothing exists today (test report §9) | The audit row holds the old type and roles, but no steps | A wrong person linked, and no written way back | **P2 · Recommend** | |
| **OPS-50** | **Do not lift a brake, flip a switch or press a first real promotion on a release night.** One change at a time | Two moving things hide each other | A fault with two suspects | **P3 · Recommend** | |

### OPS-41. Roll forward, and the brake

**The default.** A fault after release: fix on a slice branch from the dev tip, test on the own stack, then dev, then main, each on Surbhi's word. Expect about **24 to 34 minutes** for a Deploy run (MEASURED today with `gh run list`, last 8 runs 23.7 to 34.3 minutes, 16 Dec; I did not separate dev from production). Plus the build. Plan around **an hour**, not minutes.

**What to do while waiting, by fault** (all of these are choices for Surbhi at the time):

| Fault | Hold the line with | Cost |
|---|---|---|
| One wrong promotion | The by-hand undo (OPS-49), after it is written | A person is without a login for a while |
| A leaked starting password | **Sent to wrong number** (needs the new image) | None |
| The sign-in hook breaks sign-in for everyone | This is the one case where **rollback is right**. Set the brake first (below), then roll back | The expiry and the breach button are off until roll-forward |
| A promoted login is being deleted | Set the brake at once | Documents on held rows stay beyond 30 days (below) |

**Do NOT use `allow_login_using_user_name` = 0 as a brake.** It locks out every promoted worker (bad news 4).

**If a rollback is forced, in this order.** Marked **for Surbhi to approve, each one.**

1. **Write down the tag running now** from the pin file (production `.image.env`, dev `.image.dev.env`, in `/var/www/html/hr-app/deploy/compose/`; this is a read). This is the roll-forward tag.
2. **Prove the old tag exists where it will be pulled from.** NOT CHECKED: my token lacks `read:packages` (403). The Sept runbook says the previous tag "is still on the box", but the deploy's cleanup step can trim old tags. On the server: `docker images | grep alvoraa-app` and read it. A rollback to a tag that is gone fails at the pull (lesson 20) and the Deploy stops before touching containers.
3. **The brake. DATA CHANGE, needs Surbhi's word at the time.** Fact: the old code honours `legal_hold` (`joiner_housekeeping.py:125` and `alvoraa_joiner_submission.py:225` exist on both `origin/main` and `origin/dev`).
   First list what would be held, save the list **outside the repo**, and read it:
   ```sql
   SELECT DATABASE() AS db, COUNT(*) AS users FROM tabUser;
   SELECT s.name, s.status, s.legal_hold, s.erased_on
   FROM `tabAlvoraa Joiner Submission` s JOIN tabEmployee e ON e.user_id = s.user
   WHERE s.erased_on IS NULL;
   ```
   Then, only on her word, hold them:
   ```sql
   UPDATE `tabAlvoraa Joiner Submission` s JOIN tabEmployee e ON e.user_id = s.user
   SET s.legal_hold = 1 WHERE s.erased_on IS NULL AND s.legal_hold = 0;
   ```
   Read it back, and say the number you read. Expect **0**:
   ```sql
   SELECT COUNT(*) AS promoted_but_not_held FROM `tabAlvoraa Joiner Submission` s
   JOIN tabEmployee e ON e.user_id = s.user WHERE s.erased_on IS NULL AND s.legal_hold = 0;
   ```
   **Rows already erased (`erased_on` set) are only empty shells and are safe.** `legal_hold` is a permlevel-1 field, so a direct write writes no history row: write who, when and why in the incident note.
   **Two costs, said plainly:** (a) held rows keep the person's typed details and uploaded documents past the 180, 45 and 90-day clocks; **the 30-day document clock is paused too** (`_delete_the_documents_sooner` reads through `_todo`, `joiner_housekeeping.py` about line 255). That is a retention cost with a date on it, and counsel should hear about it. (b) HR's own **Purge still works** on a held row (`force`), by design.
4. Redeploy the old tag with migrations **off** (`run_migrations=false`, the three extra Select options stay and are harmless: INFERRED, old code only lists Select values):
   ```
   gh workflow run Deploy --ref main -f environment=production -f image_tag=<the old tag> -f run_migrations=false
   ```
   (dev: `-f environment=dev`.) Then prove it **three ways**: pin file shows the old tag; every `compose-*` (or `devstack-*`) app container reports it (`docker ps --format '{{.Names}}\t{{.Image}}'`); and `grep -c refuse_an_expired_starting_password` on `hooks.py` in the container gives **0**.
5. **Roll forward later, then lift the brake:** set `legal_hold = 0` on exactly the rows you saved in step 3 (not all rows: some may have been held by a person for a real reason), and read the count back.

The Sept runbook §3 says rollback is "restore a backup". **That is wrong for this slice**: a restore rewinds attendance and punches for everyone. A database restore is never the answer for one person.

### OPS-42. The three-stage check, exact commands

Run per site. **Production** container `compose-backend-1`, **dev** `devstack-backend-1`. List sites first: `docker exec <container> bash -lc 'ls /home/frappe/frappe-bench/sites'` and do not trust a list you typed from memory. How to run SQL (quoted, not run):

```bash
docker exec -i compose-backend-1 bash -lc \
  "cd /home/frappe/frappe-bench && bench --site <site> mariadb" < /path/outside/repo/check.sql 2>&1
```

Start every file with `SELECT DATABASE() AS db, COUNT(*) AS users FROM tabUser;`. It must print the site's database name and a user count. If it does not, nothing ran.

Settings are read with a call that applies Frappe's defaults (a missing row is not "0"):

```bash
for k in allow_login_using_user_name allow_login_using_mobile_number force_user_to_reset_password \
         allow_consecutive_login_attempts allow_login_after_fail enable_password_policy minimum_password_score; do
  printf '%s = ' $k
  docker exec compose-backend-1 bash -lc "cd /home/frappe/frappe-bench && bench --site <site> execute frappe.get_system_settings --args \"['$k']\"" 2>&1 | tail -1
done
```

(`bench execute` hides real errors on stdout: always keep `2>&1`, lesson 8. If a value prints as an error, say so; do not read it as 0.)

| Stage | Check | Expected | Stop if |
|---|---|---|---|
| **BEFORE the deploy** (read-only) | **B1** Pin file and tag you will roll back to (OPS-41 step 1, 2) | Written down | Tag not on the box |
| | **B2** Settings loop above | Write each value. `force_user_to_reset_password` must be 0 or empty. `allow_login_using_user_name` is whatever it is today | `force_user_to_reset_password` above 0: the first-sign-in lock is already off there. Tell Surbhi |
| | **B3** Baseline: `SELECT COUNT(*) AS logins_that_belong_to_an_employee FROM `tabAlvoraa Joiner Submission` s JOIN tabEmployee e ON e.user_id = s.user WHERE IFNULL(s.user,'') <> '';` | **0** | Not 0: the guard will now protect an account the old job would have deleted. Look first |
| | **B4** Baseline dangling logins: `SELECT COUNT(*) AS employees_whose_login_is_missing FROM tabEmployee e LEFT JOIN tabUser u ON u.name = e.user_id WHERE IFNULL(e.user_id,'') <> '' AND u.name IS NULL;` | Write the number. **It must not rise** | Rises after release |
| | **B5** Select options before: `SELECT COALESCE(SUM(options LIKE '%Joiner login handed over%'),0) AS has_new_options FROM tabDocField WHERE parent='Alvoraa Photo Access Log' AND fieldname='source';` | **0** | Not 0 means this has run before |
| | **B6** Row counts: `SELECT status, legal_hold, COUNT(*) FROM `tabAlvoraa Joiner Submission` GROUP BY status, legal_hold;` | Written down (this is also the list of who could be linked first) | |
| | **B7** Disk: `df -h /` on the server, and `bench --site all doctor` workers | Plenty free; workers listed with their queues (lesson 15, 16) | Low disk |
| **JUST AFTER the deploy** | **A1** Three ways: pin file tag; every app container in the stack reports the same tag; the file itself: `docker exec <backend> grep -c refuse_an_expired_starting_password /home/frappe/frappe-bench/apps/alvoraa_portal/alvoraa_portal/hooks.py` | Tag is the one you pushed; 5 containers agree; the grep prints **1** | Any worker on an old tag (lesson 2) |
| | **A2** Hook loaded: `bench --site <site> execute frappe.get_hooks --args "['on_login']" 2>&1` | Three entries, `refuse_an_expired_starting_password` **first** | Not first |
| | **A3** **Migrate landed on every site**, not just the first: rerun B5 on each site from `ls sites` | **1** on every site | Any 0: stop, that is the "left behind" shape. Run migrate by hand for that site only, on Surbhi's word |
| | **A4** Rerun B3 and B4 | B3 still **0** (nobody promoted yet). B4 same as before | |
| | **A5** Rerun the settings loop | Every value **equal** to B2 (a migrate must not change the switch; OPS-21) | Any change |
| | **A6** A real person signs in with an ordinary email account on each tenant | Signs in. This is the check that the new first hook has not broken sign-in | Cannot sign in: OPS-41 "hook breaks sign-in" |
| | **A7** Files: `docker exec <backend> find /home/frappe/frappe-bench -name alvoraa.log -o -name security.log` then read the last lines for `expiry look-up failed` | None. (This path is the ERROR line; nothing else of ours reaches the file, defect 2) | The ERROR line appears: sign-in is failing open, find why |
| | **A8** Nothing to compare in assets: this diff changes one JS file, delivered with the form (INFERRED: `doctype_js` goes out in the form's own response, not through `sites/assets`; not read in Frappe source this session). The H1 trace is the real test that the new JS arrived. If H1 shows the old screen, compare the file in the container with `git show <sha>:alvoraa_portal/alvoraa_portal/public/js/alvoraa_joiner_submission.js` | | Old screen |
| **MORNING AFTER the first real promotion on a tenant** | **D1** Every handover and what became of it (exceptions only): see SQL below | **0 rows**, or each explained (an Employee marked Left is explained; AC-20 has no test, so look) | A row with no login |
| | **D2** The positive control: the same query **without** the last `AND (...)` returns the promoted person, with `erased_on`, `legal_hold` and `files` columns | At least 1 row | 0 rows: the audit row was not written |
| | **D3** Half-promotion sweep: `SELECT s.name, s.status FROM `tabAlvoraa Joiner Submission` s JOIN tabEmployee e ON e.user_id = s.user WHERE s.status <> 'Made an employee';` | **0 rows** | Any row |
| | **D4** Impossible state: `SELECT COUNT(*) FROM `tabAlvoraa Joiner Submission` s JOIN tabEmployee e ON e.user_id = s.user JOIN tabUser u ON u.name = s.user WHERE u.last_password_reset_date IS NOT NULL AND u.last_login IS NULL;` | **0** | Not 0: someone "chose" a password without signing in; the lock may be off |
| | **D5** Rerun B4 | Same as before | Rose |
| | **D6** Error log: `SELECT COUNT(*) FROM `tabError Log` WHERE creation >= '<deploy time>' AND (method LIKE '%oiner%' OR error LIKE '%oiner%');` (column names are from memory of Frappe's Error Log, NOT CHECKED: run `SHOW COLUMNS FROM `tabError Log`;` first) | No new rows | New rows |
| | **D7** `bench --site <site> doctor` or the workers check | Workers listed, queues short. A promotion queues about 3 short Frappe jobs (MEASURED by the test engineer on the bench, none carrying the password) | A queue that grows (lesson 15) |
| **The guard's real day** | **G-day** If the promoted row held uploaded files: the morning after the 30-day document clock, and again after day 90. Rerun D1 and B4. **Do not run `joiner_housekeeping.daily` by hand on a tenant**: it erases every eligible real row | D1 still 0 rows, `erased_on` filled, login still there | Login gone: P0, set the brake, tell Surbhi |

**D1, the SQL:**

```sql
SELECT a.name AS audit_row, a.reference_name AS submission, s.status, s.erased_on, s.legal_hold,
       (SELECT COUNT(*) FROM tabFile f WHERE f.attached_to_doctype='Alvoraa Joiner Submission'
          AND f.attached_to_name = s.name) AS files,
       e.name AS employee, e.status AS employee_status,
       u.name AS login, u.enabled, u.user_type
FROM `tabAlvoraa Photo Access Log` a
JOIN `tabAlvoraa Joiner Submission` s ON s.name = a.reference_name
LEFT JOIN tabEmployee e ON e.user_id = s.user
LEFT JOIN tabUser u ON u.name = s.user
WHERE a.source = 'Joiner login handed over'
  AND (e.name IS NULL OR u.name IS NULL OR u.enabled = 0 OR u.user_type <> 'System User');
```

All table and column names above come from the DocType JSON I read (`user`, `status`, `employee`, `erased_on`, `legal_hold` on the submission; `source`, `reference_name`, `viewed_at` on the access log) or are Frappe's own (`tabUser`, `tabEmployee`, `tabFile`, `tabDocField`). `tabError Log` columns and `Activity Log` columns are NOT CHECKED.

### OPS-43. Migrate rehearsal

**What changes.** PROVEN by diff: three new options on one Select field. No patch, no new table, no new column. **INFERRED:** a Select option change does not alter the database column, so the migrate is quick. **What the rehearsal must settle:** that `bench migrate` writes the three options on a site whose schema is the old one, and leaves two settings alone. It is cheap, so do it. Do not build a server rehearsal stack for it (no-over-engineering): `REHEARSAL.md` is written for the August rename (steps 6a and 6b name Alvox doctypes) and the dev deploy that follows is itself the next rehearsal, with a backup taken first by the Deploy.

**Local, on the test engineer's stack `a182`** (site `test_site`, Frappe 16.35.0, which matches the Dockerfile pin per my §4). The site was built from this branch, so the options are already in. Put it back to the old state first. This changes **only** the own test site. Marked for the engineer to run, and to say what changed:

1. Start the stack: `docker start a182-db a182-redis a182-bench`. **Do not** run other agents' tests on it while this runs.
2. Old state, and prove it: set the field's options back to the 13 old values in `tabDocField` for `Alvoraa Photo Access Log.source` (copy the old string from `git show origin/dev:alvoraa_portal/alvoraa_portal/alvoraa_portal/doctype/alvoraa_photo_access_log/alvoraa_photo_access_log.json`), then `bench --site test_site clear-cache`, then **run B5**: expect **0**.
3. **Negative control:** try to write a handover audit row. It must **fail** with a Select-option refusal. This proves the order matters (migrate first, use second) and that the rehearsal can fail.
4. Set `allow_login_using_user_name` to 1 and read it back. Set `force_user_to_reset_password` to 0 and read it back.
5. `bench --site test_site migrate 2>&1 | tee <file outside the repo>; echo "exit=${PIPESTATUS[0]}"`. **Read the output**: exit 0; no `Orphaned DocType(s) found:` line naming any doctype of ours (`Mode of Payment` is pre-existing and expected; any of ours is a stop).
6. Read back: B5 prints **1**; the three options are in the field; the two settings from step 4 are unchanged (**write the values you read**); `frappe.get_hooks("on_login")` has our hook first.
7. The audit row from step 3 now writes. Delete nothing else.
8. Leave the stack stopped. Say what you changed on `test_site`.

**On dev**, the Deploy's own migrate is the second rehearsal. After it, run A3 on **every** site in the dev stack. **On production**, run A3 on every site: that is where a half-finished `--site all` shows.

### OPS-44. AC-101, the 2-second press

**What it means for the release.** The budget is p95 ≤ 500 ms for a whitelisted call (`nfr-budget.md` line 57, PROVEN). Measured by the test engineer: median **2,011 ms** over 7 runs (1.94 to 2.47 s), about 2.0 s of it inside Frappe's `Employee.update_user`; the hash is 24 ms; "Issue a new password" is about 160 ms and inside the budget. **Caveats, so nobody oversells it:** a Mac in Docker, run in-process and not over HTTP, 7 runs, cold-ish.

**Does it block? No.** It is once per hire, and the button freezes the screen while it runs (`freeze: true` on every call in the form JS, read; not seen in a browser), so a second press cannot start. It is a missed NFR, and the rule is to say so, not to move the number. **I recommend Surbhi accepts it in writing for dev and main, on two conditions:** (1) measure it once on dev, 5 presses on a made-up joiner, reading the call's time in the browser's network panel (not the Mac number); (2) if dev shows more than **2.5 s** at the middle, go back to the engineer. **A cheaper fix does not exist**: the cost is Frappe's own Employee save, and skipping it would mean not saving the Employee the way Frappe does. A transaction that runs 2 s holds the row lock on that one joiner for 2 s: harmless at one hire at a time (INFERRED).

### OPS-45. The refusal log line that never lands

**Fact (PROVEN by the test engineer, and by my reading of `auth.py:976`):** the refusal is `frappe.logger("alvoraa").warning(...)`. Frappe's default is ERROR on a server. The repo already hit this in ALV-391 and wrote `security_logger()` for it (`hrms/hrms/alvoraa_hr_core/access.py:29`, on both `origin/main` and `origin/dev`; its own docstring says every security line was thrown away until then). **I did not read any production `common_site_config.json`** (NOT CHECKED), so "no site sets `log_level`" is what the bench shows, not what the server shows.

**Recommend, smallest first.** (1) **A one-line change:** write the refusal through `security_logger()` (the same lazy import `auth.py` uses at line 924). **Wrap the logging line in its own `try`, so a logging failure can never stop the refusal itself.** The line stays free of names. (2) **The test must stop forcing the level**, or it will keep passing for the wrong reason: read the real `security.log` after a real refusal. (3) Rejected: setting `log_level` in each site's config. It turns up every logger, touches tenant config files (lesson 21), and needs a restart. (4) Rejected for now: a new table or alert for refusals.

**What it means if Surbhi leaves it.** The 7-day expiry still refuses people (PROVEN over real HTTP, with a break test). What is lost is **seeing** how often. HR would learn only from phone calls. The fail-open ERROR line does reach a file, so a broken look-up is still visible. **It does not block release; I recommend fixing it before the dev push**, because dev is where H6 would show the trace, and a one-line fix costs less than explaining the gap. **To settle what a refusal leaves behind today**, on dev after H6 read the last lines of `security.log`, `alvoraa.log` and the newest `Activity Log` rows (their column names NOT CHECKED).

The same trap sits in older lines I did not touch (`joiner_housekeeping.py` writes its counts at INFO). Pre-existing, P4.

### OPS-46. Per-tenant switch-on

**Tenants.** The list is from the Sept runbook (`alvoraa.co, demo, dtc, aahr, ppj, minda, dev, ppj.dev`) plus Grace at `champions.alvoraa.co` from memory. **NOT CHECKED against the server today. Confirm which are live clients.**

**Order (recommended):**
1. `dev.alvoraa.co` first (dev stack), once the OPS-47 checks pass.
2. Demo-only tenants (`demo`, `ppj`; memory says PPJ stays a demo).
3. Any other client tenant Surbhi names, one at a time, a day apart.
4. **DTC last.** Reasons, all from memory notes: the most staff (495), the most existing usernames, **no mailbox on its domain so a forgotten password can only be reset by HR**, and HR there is already carrying held days.

**Before Surbhi says yes to a tenant, run these read-only counts** (same `bench mariadb` way as OPS-42; write each number in the log: tenant, value, who read it, when):

```sql
SELECT DATABASE() AS db, COUNT(*) AS users FROM tabUser;
-- S1: who becomes signable-in by a short name the moment the switch goes on
SELECT COUNT(*) AS enabled_users,
       SUM(IFNULL(username,'') <> '') AS with_a_username,
       SUM(IFNULL(username,'') <> '' AND CHAR_LENGTH(username) <= 6) AS username_6_or_shorter,
       SUM(username REGEXP '^[0-9]+$') AS all_digits
FROM tabUser WHERE enabled = 1 AND name NOT IN ('Administrator','Guest');
-- S2: a username that equals somebody's mobile number can make Frappe pick the wrong person
SELECT COUNT(*) AS username_equals_a_mobile_number
FROM tabUser a JOIN tabUser b ON b.name <> a.name AND b.mobile_no = a.username
WHERE IFNULL(a.username,'') <> '';
-- S3: privileged accounts that would be signable-in by a short name
SELECT COUNT(DISTINCT u.name) AS privileged_with_a_username
FROM tabUser u JOIN `tabHas Role` r ON r.parent = u.name AND r.role IN ('System Manager','HR Manager')
WHERE u.enabled = 1 AND IFNULL(u.username,'') <> '';
```

And the settings loop from OPS-42, plus a look at how many people are waiting to be linked (B6).

| Read | Say yes only if |
|---|---|
| `allow_consecutive_login_attempts`, `allow_login_after_fail` | **Both above 0.** At 0 there is no lock, only nginx's 5 a minute per IP (PROVEN `nginx.conf:81`). A sweep across many addresses is then free |
| `force_user_to_reset_password` | **0 or empty.** Above 0 means the first-sign-in lock is already off there |
| S2 | **0**. Otherwise list them and fix by hand first |
| S3 | A number Surbhi has read. These accounts become short-name sign-ins. Short, common names are the risk. **I cannot say what the names look like on a live tenant (NOT CHECKED)** |
| `enable_password_policy` / `minimum_password_score` | Written down. **If the score is high, the generated password may be refused as "weak" and every promotion fails with that sentence.** Question for the engineer: the highest score the three-words-plus-two-digits password reliably passes (measure over 1,000 draws on the bench). Default: do not switch on a tenant until that is known |

**Then, per tenant, in this order:** (1) Surbhi says yes **in words, naming the tenant**; (2) a named System Manager ticks the box in System Settings (the label is "Allow Login using User Name" in Frappe; ask the System Manager for the exact page, I did not read it); (3) **read it back** with the loop and write the value; (4) re-run A6 (one ordinary sign-in); (5) the first promotion is one **real** hire, with HR and the ops person watching; (6) the next morning run D1 to D7; (7) the next tenant a day later.

**Undo for a switch-on that went wrong:** switching the box off stops new promotions but locks out anyone already promoted, so only do it while **nobody has been promoted** on that tenant (check B3 first). After promotions exist, see OPS-41.

### OPS-47. What the bench cannot test, so a human checks on dev

| What | Why the bench cannot | How to check on dev (NOT run) | Pass |
|---|---|---|---|
| **The nginx login limit** (5 a minute per IP, burst 3, 429) `nginx.conf:81, 202` | There is no nginx in front of the bench. PROVEN: test report says "not claimed" | Two people sign in with starting passwords from **one office network** within a minute (a joining day). Then on the server read `docker logs compose-nginx-1 2>&1 | grep -c ' 429 '` before and after | No 429 for ordinary joining-day use. **If a batch of new joiners at one site gets 429, tell Surbhi: the limit is per address, and the shared nginx file is lesson 13's file, so no change without `check_nginx_parses.sh`** |
| **Hindi on a real phone** | Text in a textarea on a laptop is not what WhatsApp shows | After G1, press Link on a made-up joiner on dev. On a real phone (HR's, one Android, one iPhone) copy the message and paste into WhatsApp **to yourself**. Check: the characters join correctly, the login name and password do not break across lines, nothing becomes a link, the "delete this message" line is there | Reads cleanly. Nothing in Hindi goes to a real person before Surbhi reads it |
| **Clipboard** | The bench is plain HTTP. `navigator.clipboard` exists only on a secure page | Dev is https, so the main path runs there. Press **Copy message**, read the word "Copied", paste. The fallback (`document.execCommand`, JS line 354 to 360) only runs on plain HTTP or an old browser; test it once on the bench by opening it from a phone by IP, **if** anyone will ever use http. Nobody should | "Copied" shown and the paste works |

Also on dev: the page weight and the sign-in page sentence are in G2.

### OPS-48. What the deploy changes with every switch off

PROVEN by reading the diff and the code:

1. **Every sign-in on every tenant** now runs a new first hook. It reads one cached value for a person past first use. It fails open on an error. Cost: one Redis read.
2. **System Settings cannot be saved with "Force user to reset password" going from 0 to a number.** A System Manager who tries gets the plain-words refusal. (A tenant already above 0 is not stopped.)
3. **Linking an Employee to a joiner row no longer closes the joiner's temporary login** on a tenant where the username switch is off (`keep_the_sign_in` flag). The login stays open until retention deletes it. This was Surbhi's default A9, not put to her as a question. **Say it out loud to her.** With the switch off nobody gets a login from the link, so the joiner account stays usable for up to its retention. Small, but it is a change in who can sign in.
4. **The guard** protects any account that is an Employee's login, and **the three new Select options** come with the migrate. Without the migrate, the first promotion fails on writing the audit row and rolls back cleanly (INFERRED from the code that the audit write refuses the press; the rehearsal's negative control shows it).

### OPS-49. The by-hand undo

Nothing is written (test report §9; the audit row carries the old user type and roles in `reason`). **Before the first real promotion on production**, write it and run it once on the local stack, reading the account back as it was (OPS-28). Not needed before dev. If it is not written, Surbhi should know that a wrong promotion on production has no documented way back, and the only brake is the `legal_hold` one above, which does not undo anything.

### Monitoring, capacity, cost

- **No new alert, job, container or dashboard is recommended.** A by-hand run of D1 to D7 each morning for the first week on a tenant with promotions, then at each release. The signals that would justify an alert: the ERROR line `expiry look-up failed` ever appearing, or a promoted login found missing.
- **Capacity:** no new container, volume, queue, worker, nginx edit or dependency (PROVEN: no such file in the diff). One press holds one web worker about 2 s (OPS-44) and queues about 3 short jobs (test report). Redis gets two small hash caches (`alvoraa_password_chosen`, `alvoraa_is_a_joiner`, read in `joiner_login.py`). Month-end adds nothing, because this is once per hire.
- **Run cost:** none beyond the 2 s of a web worker per hire.
- **Disk:** the Deploy's own gate already checks headroom before the pull (lesson 16). Read B7 anyway.

### PROVEN, INFERRED, NOT CHECKED

**PROVEN (read or ran a read this session):** the branch head, merge base and file list; `origin/dev` and `origin/main` SHAs; no workflow, Dockerfile, compose, nginx or `patches.txt` file in the diff; no `patches.txt` or DocType JSON difference between `origin/main` and `origin/dev`; the guard and `legal_hold` filter exist on both `origin/main` and `origin/dev`; `security_logger()` exists on both; the refusal is at WARNING and the "sign-in gone" line is at INFO; `_write_joiner_row` sets no `employee`; the promotion has no rename; the form JS freezes the screen on its calls; the new first hook, the System Settings hook and the `keep_the_sign_in` flag as listed; the last 8 Deploy runs took 23.7 to 34.3 minutes; my `read:packages` call got 403; the deploy and pin-file mapping in `deploy.yml`.

**INFERRED:** that a Select option change is a cheap migrate; that `doctype_js` is not served from the assets volume; that holding a row for 2 s is harmless; that old code ignores Select values it does not know; what the held rows cost in retention; that the Mac's 2 s will be smaller on a server.

**NOT CHECKED:** every live tenant (settings, user counts, usernames, workers, disk); which tag production runs and whether the old tag is on the box or in the package; production's log level; whether `bench mariadb` accepts the piped file as I wrote it (try on dev); the `Error Log` and `Activity Log` column names; the Frappe label of the switch; what is in the other 49 commits on dev beyond "no patch and no DocType JSON"; slice 181's own switch-on needs; any browser run of the screens; the server's real login traffic.

### Subtract pass

Removed from my draft: a server rehearsal stack (the local rehearsal plus the dev deploy cover it); an assets comparison (nothing bundled changed); an alert for refusals; a per-tenant canary employee; a scheduled job for the morning checks; a request to change nginx. Kept: the brake, because it is the only thing between a forced rollback and a night of deleted logins, and the exact queries, because the task asked for them.

### Leftovers

Appended this section only. Read-only commands run: file reads, `git` reads, `git fetch origin` (moves remote-tracking refs only), `gh run list` and one `gh api` package call (403). No container was started or stopped, no site touched, no file written outside this one.
