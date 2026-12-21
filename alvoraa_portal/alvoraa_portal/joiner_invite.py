"""The joiner's sign-in: who makes one, what it can reach, and how it ends.

Slice 079. HR's side of pre-onboarding. US-1, US-2, US-14, US-15, US-22.

## What replaced what, and why this file got smaller

Slice 078 handed the joiner a **bearer link**: a token in a URL fragment, stored
in clear in Frappe's own `Web Form Request`, against an unpublished `Web Form`
record that existed only so the request row had something to point at. Counsel's
advice of 31 October and Surbhi's decision of 1 November replaced it with a
**restricted login**, because a login identifies the person rather than trusting
whoever holds a URL.

So all of this is **gone**, not replaced: the token, the fragment handling, the
`Web Form` anchor, `_web_form()`, `_drop_request()`, the clear-text key and
078-SEC-19's recorded deviation about it. **The public write surface of this
product goes from one page and three guest endpoints to zero of each.** That is
the largest subtraction in the slice and it is what pays for the gate in
`auth.py`.

## The account is a door we are deliberately not opening (079-SEC-1)

| Clause | Why |
|---|---|
| **`Website User`**, never a System User | Frappe sends a System User to the desk and refuses a Website User at `/app` by construction, and **`usage.py` counts enabled System Users as seats** - so a System User joiner would be a billable seat, which decision 1 exists to avoid |
| **One role**, `desk_access = 0`, **in no doctype's permission rows anywhere** | `announcements.make_role` already carries the warning this obeys: Frappe creates a role *with* desk access the first time it meets it in a permission JSON. The joiner's own row is reached by server code bound to their session, never by their own permissions |
| **An opaque, non-routable login id** | Frappe's guest-allowed `reset_password` then has no mailbox to mail; the login page stops being an oracle for whether a real person's address exists; and a future staff login on their real email cannot collide with a leftover joiner account |
| **`send_welcome_email = 0`** | Frappe's welcome mail carries a password link, and that does not belong in a stranger's inbox by accident |
| **No `Employee` row** | No seat, no headcount, no org chart - and no `Attendance`, which is the trap this project has already paid for once at DTC |

**While the invite is live, the number the joiner types is `User.mobile_no`**,
which Frappe resolves through `System Settings.allow_login_using_mobile_number`
(`User.find_by_credentials` - named rather than cited by line, because the line
had already drifted and a line number in prose stops being checkable the moment
anybody edits the file). That setting is **site-wide**: turning it on lets every
employee at that tenant sign in with their mobile number too.

**Once the invite is closed the number is not there any more** (ALV-399 - see
`end_the_sign_in`), so Frappe's own lookup finds nothing and resolution rests
entirely on ALV-394's `before_login` hook, which keys on `login_id` on the
submission row instead. Either way the joiner is then refused, because closing
also destroys the password; which of the two refusals they read is ALV-397. Surbhi accepted that with the side effect named
(decision 6b), and **we do not patch it** - `make_sign_in` refuses a mobile login
id while it is off and says which setting to change.

## The credential

Three words and two numbers, from `secrets`, generated here and returned **once**.
It is never stored in clear, never logged, and there is no endpoint to read it
back. If it is lost, HR cancels and makes a new one, which leaves a cleaner trail
than a reissue (OQ-10).

**Why words and not a hash.** It is typed once, from a text message, on a cracked
screen, and sometimes read down a telephone or off a printed slip - which is the
whole reason the design chose a password over a set-password link, because a link
cannot be dictated. Every string on the sign-in page promises that format, so a
random hash would make the page lie. The trade is entropy: 96 words cubed times
100 is about 88 million, against Frappe's 10-attempt lockout and a seven-day
life. **That trade is `01b` ⚠ D3 and it is the security engineer's to confirm.**
"""

import secrets

import frappe
import hrms.alvoraa_org_structure.settings as org_settings
from frappe import _
from frappe.utils import add_to_date, cint, cstr, now, today

from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	JOINER_FIELDS,
	TERMINAL,
	erase,
)
from alvoraa_portal.field_app_limits import HR_KEY, _limited

DOCTYPE = "Alvoraa Joiner Submission"
ACCESS_LOG = "Alvoraa Photo Access Log"
HR_ROLES = ("HR Manager", "System Manager")
# Slice 098. HR User may invite, cancel and count, and NOTHING else: the export
# and the purge stay on `HR_ROLES`. A second tuple rather than a wider first
# one, because `HR_ROLES` gates five endpoints and widening it would open the
# two that hand a person's details out or erase them.
HR_ROLES_WIDE = ("HR Manager", "HR User", "System Manager")
ENDPOINT = "joiner_invite"

# The one role. It appears in NO doctype's permission rows, anywhere, in any app
# - which `test_joiner_079` asserts statically, because Frappe creates a role
# WITH desk access the first time it meets it in a permission JSON.
JOINER_ROLE = "Alvoraa Joiner"

# A reserved TLD (RFC 2606), so nothing can ever be delivered to it. The
# requirement is "not routable", not this exact string.
LOGIN_DOMAIN = "joiner.invalid"

# ALV-318. What the role is for, written on the role's own record, so that
# somebody scrolling a role list does not tick this one out of curiosity. The
# `Role` doctype ships no description field (field list read on v16.33.1:
# role_name, disabled, desk_access, two_factor_auth, restrict_to_domain,
# home_page, column_break_4, is_custom), so a Custom Field is the only way to
# put words there. Read-only, because the words are ours and not a tenant's.
ROLE_PURPOSE_FIELD = {
	"fieldname": "alvoraa_role_purpose",
	"label": "What this role is for",
	"fieldtype": "Small Text",
	"insert_after": "desk_access",
	"read_only": 1,
	"no_copy": 1,
}

ROLE_PURPOSE = (
	"One invited joiner at a time. HR's “Make sign-in” button adds it, and it is "
	"removed when the sign-in ends. Whoever holds it can reach the joining form "
	"and no other page, so it must never go on a role profile and must never be "
	"given to a member of staff: it would lock them out of everything."
)

# Words for the credential: short, unambiguous when read aloud, no homophones,
# nothing that could be misheard down a phone line, and no word that spells
# anything unfortunate next to another. 96 of them.
_WORDS = (
	"amber", "anchor", "apple", "arrow", "basket", "bridge", "bucket", "button",
	"cactus", "candle", "canvas", "carpet", "castle", "cherry", "cloud", "cobra",
	"copper", "cotton", "cricket", "crystal", "dolphin", "dragon", "eagle",
	"engine", "falcon", "feather", "forest", "garden", "ginger", "glacier",
	"granite", "guitar", "hammer", "harbour", "helmet", "honey", "island",
	"jacket", "jasmine", "jungle", "kettle", "ladder", "lantern", "lemon",
	"lotus", "magnet", "mango", "maple", "marble", "meadow", "melon", "mirror",
	"monsoon", "mustard", "nutmeg", "olive", "orbit", "orchid", "otter",
	"palace", "pepper", "pigeon", "pillar", "pocket", "pumpkin", "rabbit",
	"ribbon", "river", "rocket", "saddle", "saffron", "sandal", "shadow",
	"silver", "socket", "sparrow", "spinach", "statue", "summit", "sunset",
	"tailor", "temple", "thunder", "ticket", "tiger", "timber", "tulip",
	"tunnel", "turtle", "valley", "velvet", "violet", "walnut", "willow",
	"window", "yellow", "zebra",
)


# ── the switch, and the one gate left on it ─────────────────────────────────

def form_is_on():
	"""Is pre-onboarding switched on at this tenant? **Off unless ticked.**"""
	try:
		return bool(cint(org_settings.get("alvoraa_joiner_form_on")))
	except Exception:
		return False


def require_form_on():
	if not form_is_on():
		frappe.throw(
			_("Asking new joiners for their details before day one is switched "
			  "off. A System Manager turns it on in Organisation Settings."),
			frappe.ValidationError)


def _require_hr(endpoint, roles=HR_ROLES):
	"""`endpoint` is the name of the caller, so a refusal is logged as the
	endpoint it really was. `roles` is `HR_ROLES` unless the endpoint is one of
	the three that HR User may use."""
	if frappe.session.user in ("Guest", ""):
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if not set(roles) & set(frappe.get_roles()):
		from hrms.alvoraa_hr_core.access import refuse

		# The export and the purge are for an HR Manager alone, so the sentence
		# about inviting would be wrong for them.
		said = (_("Only HR can invite a joiner.") if roles == HR_ROLES_WIDE
		        else _("Only an HR Manager can do this."))
		refuse(said, "079-SEC-1", f"{ENDPOINT}.{endpoint}")


# ── the employer's own values, which have to be there first (US-2) ──────────

def what_the_employer_has_not_set():
	"""The values a joiner has to be told before they hand anything over.

	Read **raw**, not through `org_settings.get()`, and that is the point: our
	default is the Processor's suggestion, not the Fiduciary's decision. A clock
	nobody chose is exactly the number 078-PRIV-7 existed to refuse, and counsel
	(ruling 1) put the choice with the employer.

	Returns a list of (label, key) still missing, in the order HR's screen draws
	them. Empty means HR may invite.

	**Four rows, where `01b` §6.3 and AC-11 name three.** The notice text is the
	fourth, because 079-PRIV-3 makes it a hard precondition - no text, no form -
	and listing it beside the other three puts all four on the one screen that
	can fix them, rather than letting HR make a sign-in that then refuses to
	open. Recorded as a departure in `03-implementation-notes.md`.
	"""
	missing = []
	for label, key in (
		(_("how long you keep the details of somebody who does not join"),
		 "alvoraa_joiner_not_hired_days"),
		(_("how long you keep a photograph of an identity card"),
		 "alvoraa_joiner_document_days"),
		(_("what you tell a joiner before the first question"),
		 "alvoraa_joiner_notice_text"),
	):
		if not cstr(frappe.db.get_default(key) or "").strip():
			missing.append({"what": label, "key": key})
	if not hr_contact():
		missing.append({
			"what": _("a phone number or email a joiner can reach you on"),
			"key": "alvoraa_hr_contact_phone",
		})
	return missing


def hr_contact():
	"""A REAL way to reach a person, from the tenant's own settings.

	Never ours. The joiner's business is with the employer, and counsel was
	explicit that the rights footer carries the employer's details.
	"""
	out = {}
	for key, field in (("phone", "alvoraa_hr_contact_phone"),
	                   ("email", "alvoraa_hr_contact_email")):
		try:
			value = frappe.db.get_default(field)
		except Exception:
			value = None
		if value:
			out[key] = cstr(value)
	if not out.get("email"):
		# The company's own email, if the tenant set one. Still the employer's,
		# never ours.
		try:
			company = frappe.db.get_default("company")
			if company:
				email = frappe.db.get_value("Company", company, "email")
				if email:
					out["email"] = cstr(email)
		except Exception:
			pass
	return out


# ── the role, made once ─────────────────────────────────────────────────────

def _role():
	"""The one role, with the desk shut. **Read here, created by the patch.**

	`announcements.make_role` does the same thing for notice holders and carries
	the warning this obeys in its own comment: **Frappe creates a role with desk
	access the first time it meets the name in a doctype's permission rows.** So
	this name must never appear in a permission JSON - a static test asserts it.

	It is not created here, and that is 079-SEC-7: making it needed a bypass on
	a request path, and a role is a schema-shaped object that belongs in a patch
	(`patches/v1_0/joiner_sign_in_replaces_the_link.py`) rather than in HR's
	button. A missing role is a site that has not been migrated, and it says so
	in words rather than quietly making one.
	"""
	if not frappe.db.exists("Role", JOINER_ROLE):
		frappe.throw(
			_("This site has not finished setting up pre-onboarding. Ask your "
			  "system administrator to run the update, and try again."),
			frappe.ValidationError)
	return JOINER_ROLE


def make_role():
	"""Make the role, with the desk shut. **The only place it is created.**

	Called from two places and for the reason `announcements.make_role` already
	records: a patch reaches a site that already exists, `after_install` reaches
	one being born. **Frappe marks every patch as done when a site is built from
	scratch**, so the patch alone left every new site without this role - and
	`_role()` above then refuses every invite with "this site has not finished
	setting up pre-onboarding". That was CI's 79 errors, and it would have been a
	tenant provisioned after 079 the day the form was switched on.

	The existing-role branch forces `desk_access` back to 0 rather than returning:
	Frappe creates a role WITH desk access the first time it meets the name in a
	permission row, and this role must never carry it. No `ignore_permissions` -
	both callers run as Administrator, and the 010 ceiling for this file stays 3.

	It also writes the sentence that says what the role is for (ALV-318), which is
	why it is in `after_migrate` as well: a patch never runs twice, so a site that
	already ran 079's patch would otherwise never get it.
	"""
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	# Safe to run twice: `create_custom_fields` writes only what is missing and
	# updates in place.
	create_custom_fields({"Role": [ROLE_PURPOSE_FIELD]})

	if frappe.db.exists("Role", JOINER_ROLE):
		frappe.db.set_value("Role", JOINER_ROLE, {
			"desk_access": 0,
			ROLE_PURPOSE_FIELD["fieldname"]: ROLE_PURPOSE,
		})
		return
	frappe.get_doc({
		"doctype": "Role",
		"role_name": JOINER_ROLE,
		"desk_access": 0,
		"is_custom": 1,
		ROLE_PURPOSE_FIELD["fieldname"]: ROLE_PURPOSE,
	}).insert()


# ── the role cannot be handed out anywhere else (ALV-318) ───────────────────
#
# **A real lockout, amata.dev, 5 November 2026.** The role was added to the CFO
# Role Profile at 08:56; a user inherited it a minute later; from then on every
# page they opened redirected to the joining form with code `JOIN-ONEPAGE`, and
# Desk was unreachable. The gate in `auth.py` did exactly what it was built to
# do. The fault is that the role reached somebody it was never meant to reach.
#
# A Role Profile is the opposite of what this role is for. It is applied to many
# people at once and **re-applied to every one of them on every save**
# (`RoleProfile.on_update` -> `update_all_users` -> `user.save()` per user), so
# one edit to a profile with fifty staff on it is fifty lockouts.
#
# Both guards hang off `validate`, which is the one place every door passes
# through - checked in the installed source on v16.33.1: the Desk user form,
# `PUT /api/resource/User`, a `Has Role` row written through `frappe.client`
# (`insert_doc` and `set_value` both save the PARENT), a Data Import,
# `user.add_roles()` from code, and Frappe's own Role Profile re-apply.
#
# The one door they do not close is `POST /api/resource/Has Role`, which inserts
# the child row on its own without re-saving the parent. It needs `write` on
# `User` - System Manager - and that same person is caught at the user form, so
# it is a deliberate act by somebody who already holds full rights rather than
# the accident ALV-318 describes. Recorded as a known gap in the slice notes
# instead of closed.

INVITE_FLAG = "alvoraa_joiner_invite"


def keep_the_joiner_role_out_of_profiles(doc, method=None) -> None:
	"""`Role Profile.validate`. This role is for one person, never for a group."""
	if JOINER_ROLE not in {cstr(row.role) for row in (doc.get("roles") or [])}:
		return
	frappe.throw(
		_("“{0}” cannot be part of a role profile. Whoever holds it can reach "
		  "the joining form and no other page, and a profile hands it to "
		  "everybody on the profile at once - which locks all of them out. Take "
		  "it out of the roles below and save again. A joiner gets it from HR's "
		  "“Make sign-in” button instead.").format(JOINER_ROLE),
		frappe.ValidationError)


def keep_the_joiner_role_to_the_invite(doc, method=None) -> None:
	"""`User.validate`. Only `make_sign_in` may hand this role to an account.

	It refuses **gaining** the role, never holding it. An account that already
	has the row saves normally, and it has to: Frappe's own Role Profile sync,
	our `module_access` and `field_app_device` hooks, and HR disabling the login
	all re-save a live joiner, and refusing those would swap one lockout for
	another.

	`make_sign_in` is let through by a flag on the document, which no caller can
	reach: `"flags"` is in Frappe's `RESERVED_KEYWORDS`
	(`frappe/model/base_document.py`), so `BaseDocument.update` skips it, and
	`frappe/api/v1.py: update_doc` deletes it from the payload as well.
	"""
	if JOINER_ROLE not in {cstr(row.role) for row in (doc.get("roles") or [])}:
		return
	if doc.flags.get(INVITE_FLAG):
		return
	if frappe.flags.in_setup_wizard:
		# Frappe's setup wizard gives the first admin EVERY role, this one
		# included. Refusing it stopped every new tenant's company setup
		# (ALV-345). Nobody chose it, so it is dropped, not refused.
		doc.set("roles", [r for r in doc.get("roles") if cstr(r.role) != JOINER_ROLE])
		return
	if not doc.is_new() and frappe.db.exists("Has Role", {
			"parent": doc.name, "parenttype": "User", "role": JOINER_ROLE}):
		return
	frappe.throw(
		_("“{0}” cannot be given to an account here. It is made for one invited "
		  "joiner at a time by HR's “Make sign-in” button, and whoever holds it "
		  "can reach the joining form and no other page - so adding it would "
		  "lock this person out of their own portal. Remove it from the roles "
		  "below and save again. If it keeps coming back, it is on a role "
		  "profile: take it out of the profile first, then off this account - "
		  "that order matters, because the profile's roles are re-applied every "
		  "time the account is saved.").format(JOINER_ROLE),
		frappe.ValidationError)


def _new_credential():
	"""Three words and two numbers. From `secrets`, on the server, never chosen
	by HR and never reused (079-SEC-2, and J4 - which is ALV-242 again).

	**Three words, not two.** `01b` §4.2's copy says "three words and two
	numbers" and then gives `tiger-lamp-74`, which is two. The copy is right and
	the example was wrong: two words and two digits is 96² × 100 ≈ 920,000,
	which a 10-tries-a-minute lockout exhausts inside the credential's own
	seven-day life. Three words is ≈ 88 million. Our worked example everywhere
	is therefore `tiger-lamp-maple-74`, and the change is recorded in
	`03-implementation-notes.md`.
	"""
	return "%s-%s-%s-%02d" % (
		secrets.choice(_WORDS), secrets.choice(_WORDS), secrets.choice(_WORDS),
		secrets.randbelow(100),
	)


def _login_id():
	"""An opaque, non-routable address. Nothing HR typed is in it."""
	return f"joiner-{frappe.generate_hash(length=18)}@{LOGIN_DOMAIN}"


def _plain_url():
	"""This site's address, without a port number that means nothing. ALV-428.

	`frappe.utils.get_url()` builds the address from the `Host` header
	(`get_host_name_from_request`), so whatever the proxy in front of us put
	there is what a joiner is told to type. On 21 Nov 2026 the invite box at
	ppj.dev read `https://ppj.dev.alvoraa.co:443/joining`.

	**The `:443` is correct and still wrong.** It is the default port for https,
	so the link works - but this address goes into a message a joiner is told to
	keep and may retype by hand onto a phone, and an address with a port on it
	reads like something has gone wrong. This slice exists to serve frontline
	staff on their first contact with an employer; that is the worst audience
	for a URL that looks malformed.

	**Fixed here rather than in nginx, deliberately.** The repository's own
	config already forwards `Host $host`, which carries no port, so the port is
	being added by the proxy actually in front of the site - and one nginx
	serves both dev and production, so changing it to tidy a string would put a
	live site's front door at risk for a cosmetic gain. Trimming the default
	port where we build the message costs nothing and is right whatever sits in
	front of us tomorrow.

	Only `:443` on https and `:80` on http are removed. Any other port is real -
	a bench on `:8010` has to keep it or the address stops working.
	"""
	url = cstr(frappe.utils.get_url()).rstrip("/")
	for scheme, default in (("https://", ":443"), ("http://", ":80")):
		if url.startswith(scheme) and url.endswith(default):
			return url[: -len(default)]
	return url


def _looks_like_a_number(value):
	"""Is what HR typed a telephone number rather than an email address?

	Deliberately crude: it decides which refusal to show, not who gets in.
	"""
	return "@" not in cstr(value)


def _already_a_login(typed):
	"""Does that number or email already belong to a LIVE sign-in here?

	AC-9, and it is ALV-242's lesson: one credential per person, never a batch.
	It covers a member of staff's real login, a re-hire's old account and
	another joiner's.

	**ALV-396.** It could not see an email invite at all, so two live invites
	could share one address: the second silently took the account and the first
	joiner was told, for ever, that their correct password was wrong. Nothing
	reached HR. The second query below is that fix.

	**ALV-399 is NOT fixed here, and the attempt to fix it here was wrong.**
	HR could not re-invite somebody whose invite had been cancelled. It looked
	like this guard counting dead accounts, so the first fix taught it to ignore
	them - and the tests showed that merely moved the refusal: `mobile_no` is a
	UNIQUE column, so the database threw a duplicate-key error at HR instead.
	The cause was never the question being asked here. It was that closing an
	invite never gave the number back, and it is fixed in `end_the_sign_in`.
	A closed account now carries no number, so it matches nothing below and
	needs no special case. (Its `username` is Frappe's to deal with, and it
	already does - see the note in `end_the_sign_in`.)

	**The row HR is inviting cannot match, and needs no exclusion.**
	`make_sign_in` refuses a row that already has a sign-in before it reaches
	here, and the second query requires `user` to be set - which Frappe compiles
	to `!= ""`, excluding NULL too. An earlier version of this took an
	`ignore_submission` argument to be safe; it could never fire, so it is gone.
	"""
	typed = cstr(typed).strip()
	if not typed:
		return False
	# `ignore_permissions` on both queries because the guard has to see rows the
	# caller may not: Frappe ships `User` read to System Manager, so an HR
	# Manager's own query would be narrowed to their own row and the duplicate
	# check would pass silently every time. It returns a boolean, never a name.
	#
	# **Any match blocks, with no exception for a switched-off account.** The
	# unique index on `mobile_no` means a number that is still on ANY `User` row
	# cannot be given to a second one, so waving HR past such a row would only
	# move the refusal from a sentence they can act on to a duplicate-key error.
	# A properly closed invite holds no number at all (`end_the_sign_in`), so
	# the only row left here with a number on it is one that genuinely still
	# holds it - including an account a close failed to reach, which is a
	# defect worth its own refusal rather than a quiet pass.
	if frappe.get_all("User", or_filters=[
		{"name": typed}, {"email": typed}, {"mobile_no": typed},
	], pluck="name", limit_page_length=1, ignore_permissions=True):
		return True

	# ALV-396. An email invite writes what HR typed to NO `User` column -
	# `make_sign_in` fills `mobile_no` only for a number - so the loop above is
	# blind to it and AC-9 was unenforceable for email. HR's own entry is on the
	# row itself, in `login_id`, so ask there too.
	#
	# **Only a row that is live AND already has a sign-in counts.** Two rows HR
	# has typed but not invited yet are not two sign-ins; counting them would
	# refuse the first invite as well as the second, and HR could invite nobody
	# on that address at all.
	return bool(frappe.get_all(DOCTYPE, filters={
		"login_id": typed,
		"status": ["not in", TERMINAL],
		"user": ["is", "set"],
	}, pluck="name", limit_page_length=1, ignore_permissions=True))


# ── making one (US-1) ───────────────────────────────────────────────────────

@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def make_sign_in(submission=None):
	"""One sign-in for one person HR has already written down.

	HR types the joiner's name and the number or email they already reached them
	on, saves the row, and presses this. The password comes back **once** and is
	stored nowhere readable: Frappe's own password store is the only copy.
	"""
	_require_hr("make_sign_in", HR_ROLES_WIDE)
	require_form_on()

	missing = what_the_employer_has_not_set()
	if missing:
		# **The block lands on the person who can fix it.** The alternative was a
		# joiner-facing "we do not know how long they keep this" screen, shown to
		# the only person who cannot do anything about it.
		frappe.throw(
			_("You cannot invite anybody yet. A joiner has to be told these "
			  "things before they hand anything over, and they come from your "
			  "settings, not from us: {0}. A System Manager sets them in "
			  "Organisation Settings.")
			.format(", ".join(m["what"] for m in missing)),
			frappe.ValidationError)

	# Slice 189 (security F2): the row is read through the company and branch rule, not by name alone.
	from alvoraa_portal.joiner_to_employee import _the_submission

	doc = _the_submission(submission, 'write')
	if doc.status != "Invited":
		frappe.throw(_("This invite is already {0}.").format(_(doc.status)),
		             frappe.ValidationError)
	if doc.user:
		frappe.throw(
			_("This person already has a sign-in. Cancel it and make a new one "
			  "if they have lost their password."), frappe.ValidationError)
	if not cstr(doc.full_name or "").strip():
		frappe.throw(_("Give the joiner's name."), frappe.ValidationError)

	# Slice 189 (AC-2): the joining block and HR's two files come first, because the manager's
	# Joined row is built from them. Nothing is made when anything is missing.
	from alvoraa_portal.joiner_joined import what_is_missing_to_make_the_sign_in

	not_yet = what_is_missing_to_make_the_sign_in(doc)
	if not_yet:
		frappe.throw(
			_("Cannot make the sign-in yet. Still needed: {0}. Nothing was made.")
			.format(", ".join(not_yet)), frappe.ValidationError)

	# **HR's own entry, in its own field, and NOT in the joiner's `mobile`
	# column.** Reading `doc.mobile` here was a real defect, found by the 078
	# suite being re-keyed: `cell_number` maps to `mobile`, so HR typing the
	# number before pressing this button answered *"has this joiner sent us
	# anything yet?"* on every row - which let an empty form be sent, and made
	# marking the mobile number compulsory do nothing at all.
	typed = cstr(doc.login_id or "").strip()
	if not typed:
		frappe.throw(
			_("Give the mobile number or the email you reached this person on, "
			  "in “Signs in with”. It is what they type to sign in."),
			frappe.ValidationError)

	if _already_a_login(typed):
		frappe.throw(
			_("That number or email already belongs to a sign-in here. Use the "
			  "other one - a mobile number if you typed an email, or an email if "
			  "you typed a number. Two people can never share one sign-in."),
			frappe.ValidationError)

	if _looks_like_a_number(typed) and not cint(
			frappe.get_system_settings("allow_login_using_mobile_number")):
		# **Not patched from here.** It is site-wide: turning it on lets every
		# employee at this tenant sign in with their mobile number as well.
		# Surbhi accepted that side effect by name, so a System Manager turns it
		# on deliberately.
		frappe.throw(
			_("Signing in with a mobile number is switched off at this "
			  "organisation. A System Manager turns on “Allow Login using "
			  "Mobile Number” in System Settings - which also lets every "
			  "employee here sign in with their mobile number. Or use the "
			  "joiner's email address instead."), frappe.ValidationError)

	days = max(1, cint(org_settings.get("alvoraa_joiner_link_days")) or 7)
	expires = add_to_date(now(), days=days)
	password = _new_credential()

	user = frappe.get_doc({
		"doctype": "User",
		"email": _login_id(),
		# Their name, so HR's own user list is readable. No email, no
		# photograph, no address: the joiner's personal email stays a field on
		# the submission, where erasure already reaches it.
		"first_name": cstr(doc.full_name).strip()[:140],
		"mobile_no": typed if _looks_like_a_number(typed) else None,
		"user_type": "Website User",
		"enabled": 1,
		"send_welcome_email": 0,
		"new_password": password,
		"roles": [{"role": _role()}],
	})
	# ALV-318. This is the ONE path that may hand out the role, and this flag is
	# how `keep_the_joiner_role_to_the_invite` knows it. A flag, not a field,
	# because `"flags"` is reserved in Frappe and so cannot be set from a request.
	user.flags[INVITE_FLAG] = True

	# The one bypass here, and the permission system genuinely cannot do it: an
	# HR Manager holds no `create` on `User` - Frappe ships that to System
	# Manager - and the whole point of decision 1 is that HR, not an
	# administrator, invites a joiner. It runs after `_require_hr()`, after the
	# employer's own values are checked, and after the duplicate guard.
	user.insert(ignore_permissions=True)

	doc.db_set("user", user.name, update_modified=False)
	doc.db_set("expires_on", expires, update_modified=False)
	frappe.db.commit()
	# Slice 098, PRIV-3: a durable record that this sign-in was made, kept like
	# the export and purge rows. After the commit, so the account is never held
	# up by its own bookkeeping.
	_record_joiner_event("Joiner sign-in made", doc.name)

	# The row and who made it. **Never the credential**, and never the name.
	frappe.logger("alvoraa").info(
		f"joiner sign-in made: {doc.name} by {frappe.session.user} at {now()}, "
		f"{days} day access")

	return {
		"submission": doc.name,
		# The ONE time these come back. There is no endpoint that reads them
		# again, and the password is in no log line, no Version row and no field.
		"username": typed,
		"password": password,
		"expires_on": str(expires),
		"access_days": days,
		"address": f"{_plain_url()}/joining",
		"contact": hr_contact(),
	}


@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def cancel_invite(submission=None, reason=None):
	"""Take a sign-in back. Terminal, like every other move out of Invited.

	The account itself is ended by the controller, in the same transaction as
	the status change - see `alvoraa_joiner_submission.on_update`, which is the
	one place all five endings meet.
	"""
	_require_hr("cancel_invite", HR_ROLES_WIDE)
	# Slice 189 (security F2): the row is read through the company and branch rule, not by name alone.
	from alvoraa_portal.joiner_to_employee import _the_submission

	doc = _the_submission(submission, 'write')
	if doc.status not in ("Invited", "Submitted"):
		frappe.throw(_("This invite is already {0}.").format(_(doc.status)),
		             frappe.ValidationError)
	doc.status = "Cancelled"
	doc.cancel_reason = reason or "By HR"
	doc.save()
	frappe.db.commit()
	frappe.logger("alvoraa").info(
		f"joiner invite cancelled: {doc.name} by {frappe.session.user} at {now()}")
	return {"status": doc.status}


# ── the five endings, in one place (US-14, 079-SEC-5) ──────────────────────

def end_the_sign_in(doc, why):
	"""Close a joiner's account. Four things, in one transaction.

	`enabled = 0`, the role removed, **every session cleared explicitly**, and
	the credential destroyed.

	The sessions are cleared by hand because whether Frappe kills a live session
	the moment `enabled` goes to 0 is **not stated anywhere we could read**, and
	`System Settings.session_expiry` is not touched - it is site-wide and would
	change every member of staff's day.

	The credential is destroyed rather than rotated: there is nothing to rotate
	to, and `__Auth` holding a dead hash is one more copy of a secret.

	**The account is closed, never promoted.** On the day the person is hired
	their staff login is a separate account on their real address: carrying this
	role onto it would lock the new employee out of their own record through the
	very gate in `auth.py`.
	"""
	name = doc.get("user")
	if not name or not frappe.db.exists("User", name):
		return False
	# Slice 189. A row that waits for its joining day has its account closed on day 7 and ends
	# much later (cancelled by HR, or erased). A closed account has nothing left to close, and
	# the ALV-590 refusal below would log it as somebody else's account every time.
	if not frappe.db.get_value("User", name, "enabled") and not frappe.db.exists(
			"Has Role", {"parent": name, "parenttype": "User", "role": JOINER_ROLE}):
		return True
	# ALV-590. `user` is `read_only` on the form, which Frappe does not enforce
	# on a save, so anybody who can write a submission can name ANY account
	# there. Closing it would disable it, strip every role and destroy its
	# password. Only an account that holds the joiner role is ever closed here.
	# The constant, not `_role()`, which throws on a site that has no such role.
	# **The account is left alone and the status move still completes.** This
	# runs on all four terminal moves, the link to an Employee among them, so
	# throwing here would stop HR hiring someone because of an account problem
	# that closing nothing already solves.
	if not frappe.db.exists("Has Role", {"parent": name, "parenttype": "User",
	                                     "role": JOINER_ROLE}):
		from hrms.alvoraa_hr_core.access import log_refusal

		log_refusal("ALV-590", f"{ENDPOINT}.end_the_sign_in", DOCTYPE, doc.name)
		# The security log is empty on every site (ALV-391), so also leave a row
		# where somebody will look. The invite's name only, never the account.
		frappe.log_error(f"Did not close the sign-in on {doc.name}: the account it "
		                 "names is not a joiner's. Check the invite.", "Joiner sign-in")
		return False
	try:
		from frappe.sessions import clear_sessions
		from frappe.utils.password import delete_all_passwords_for

		# **The number is GIVEN BACK, not just switched off - ALV-399.**
		# `mobile_no` is a UNIQUE column on `User`. Leaving it on a closed
		# account meant the database itself refused the re-invite, before any
		# check of ours was reached, with a duplicate-key error on the screen.
		# Switching an account off is not the same as giving the person their
		# number back, and the second is what HR needs in order to invite them
		# again. Frappe stores it as NULL rather than "", so any number of
		# closed accounts coexist under the unique index.
		#
		# **Does releasing it cost the joiner a worse message? No - measured.**
		# Frappe's only login lookup finds a typed number through `mobile_no`
		# alone (`User.find_by_credentials`), so with the number gone the lookup
		# finds nothing and `authenticate` answers "Invalid login credentials"
		# rather than "User disabled or missing". That looked like a regression
		# and was written up here as one, with a release-ordering constraint
		# against ALV-394 attached to it. **Both were wrong**, and the measured
		# answer is that this write changes nothing anybody reads:
		#
		#   closed invite, correct old password, number KEPT
		#     -> found, is_authenticated=False, enabled=0
		#     -> "Invalid login credentials"
		#   closed invite, correct old password, number RELEASED
		#     -> not found
		#     -> "Invalid login credentials"
		#
		# Identical, because closing also destroys the password and
		# `authenticate` tests `is_authenticated` BEFORE `enabled`. There never
		# was a correct password to type, so the "disabled or missing" branch
		# was unreachable for a properly closed invite with or without this
		# write. That is ALV-397, and it dissolves the concern rather than
		# answering it. A live invite is untouched: it keeps its number.
		#
		# What remains true, and is smaller than it was claimed to be: the
		# number is no longer what RESOLVES a closed invite, so that job rests
		# on ALV-394's `before_login` hook keying on `login_id`.
		# `test_a_closed_MOBILE_invite_still_resolves_to_its_own_account` pins
		# it. Resolution is worth keeping - it decides which account an attempt
		# is attributed to - but it is not what the joiner reads.
		#
		# **`username` is unique too and is deliberately left alone.** Frappe
		# blanks a duplicate itself - `User.validate_username` sets it to ""
		# for a Website User, and `get_valid_dict` stores "" on a unique field
		# as NULL - so re-inviting the same person under the same name already
		# works. Releasing it was code that bought nothing, and a test run with
		# it removed proved that.
		frappe.db.set_value("User", name, {
			"enabled": 0,
			"mobile_no": None,
		}, update_modified=False)
		frappe.db.delete("Has Role", {"parent": name, "parenttype": "User"})
		clear_sessions(user=name, force=True)
		delete_all_passwords_for("User", name)
		# Frappe's own per-user cache, which holds the roles we have just taken
		# away. The gate's own answer in `auth._JOINER_CACHE` is deliberately NOT
		# cleared here, and the reason stands on its own rather than on the
		# argument ALV-319 disproved: this account is being CLOSED, not released.
		# It is disabled, its sessions are gone and its password is destroyed, so
		# a cached "yes" can only ever refuse an account that must be refused.
		# **A role taken away from an account that stays open is the other case,
		# and that one is cleared** - by `auth.forget_whether_they_are_a_joiner`
		# on `User.on_update`. This path writes with `frappe.db.delete` and saves
		# no document, so no hook fires here.
		frappe.clear_cache(user=name)
		frappe.db.commit()
	except Exception:
		# Worth knowing about: an account we meant to close may still be open.
		# The row, never the person.
		frappe.log_error(f"Could not close the sign-in on {doc.name}",
		                 "Joiner sign-in")
		return False
	frappe.logger("alvoraa").info(
		f"joiner sign-in closed: {doc.name}, reason {why}, at {now()}")
	return True


# ── counsel's two actions for a candidate's own request (US-22) ─────────────

@frappe.whitelist()
def export_submission(submission=None):
	"""Everything held about one joiner, as a file HR can send them.

	Counsel, ruling 8: a candidate who never joined cannot see or export
	anything themselves, so HR has to be able to answer "what do you hold about
	me" in one click, without a developer.

	**Masked by default, and it is not a choice** (counsel 9). It lists the files
	by name and date and does **not** include their bytes: the request is "what
	do you hold", the documents are the person's own and HR can send them
	separately, and putting identity scans into a JSON attachment is a second
	copy nobody asked for. There is no bytes-included export at any permission
	level - `test_joiner_079` asserts that there is none.
	"""
	_require_hr("export_submission")
	# Slice 189 (security F2): the row is read through the company and branch rule, not by name alone.
	from alvoraa_portal.joiner_to_employee import _the_submission

	doc = _the_submission(submission, 'read')
	# Row FIRST: if it cannot be written this refuses and no file is produced.
	log_an_export(doc.name, masked=True)
	files = frappe.get_all("File", filters={
		"attached_to_doctype": DOCTYPE, "attached_to_name": doc.name,
	}, fields=["file_name", "creation"], limit_page_length=0, ignore_permissions=True)

	body = {
		"what_this_is": "Everything held about one person who was invited to "
		                "send their details before their first day.",
		"reference": doc.name,
		"status": doc.status,
		"invited_on": str(doc.creation),
		"sent_on": str(doc.submitted_at) if doc.submitted_at else None,
		"erased_on": str(doc.erased_on) if doc.erased_on else None,
		"details": {f: doc.get(f) for f in JOINER_FIELDS},
		"bringing_on_the_first_day": doc.bring_on_day_one or None,
		"files": [{"name": f.file_name, "given_on": str(f.creation)} for f in files],
	}
	frappe.local.response.filename = f"what-we-hold-{doc.name}.json"
	frappe.local.response.filecontent = frappe.as_json(body, indent=2).encode("utf-8")
	frappe.local.response.type = "download"


def log_an_export(submission, masked):
	"""Record one export of a joiner's details, and **whether it was masked**
	(counsel's ruling 9). **It refuses the export if it cannot.**

	**The control is the row in `Alvoraa Photo Access Log`, not the log line.**
	The row says who, when, which submission (`reference_name`) and, in the
	`source` option, masked or not. `employee` stays empty: a joiner has no
	Employee. Never a field value, never a file.

	**Row first, and a failed write stops the export** (Surbhi, 19 Nov 2026):
	"no export through the product without a record" is true by structure, not
	by hope. A missing DocType or an un-migrated option list refuses too. This
	is DELIBERATELY the opposite of `purge_submission`, which swallows a failed
	write, because an erasure must never be blocked by its own bookkeeping. Do
	not align the two.

	A named function with one job, so a fourth export cannot be added without
	one: `test_joiner_079` runs a table test over every export endpoint and
	asserts exactly one row and one line per call.

	The honest claim is "each export THROUGH THE PRODUCT writes a row naming the
	user, the time, the record and whether it was masked". A System Manager can
	still export the list from Desk, which leaves only Frappe's own `Access Log`
	row with no masked flag; that gap is ticketed, not closed here.

	The `info` line below is a developer trace and nothing more. It reaches no
	file at any tenant: `frappe/utils/logger.py:12` sets the default level to
	`WARNING` on a dev server and `ERROR` elsewhere. **Setting `log_level` does
	not fix that**: nothing in the installed frappe or bench reads `log_level`
	from `site_config.json` or `common_site_config.json`, so there is no
	supported setting for it. And the file would be the wrong place anyway,
	because `RotatingFileHandler` keeps about 2 MB and then overwrites the oldest
	records. Do not re-derive that fix. The row is the fix.
	"""
	frappe.logger("alvoraa").info(
		f"joiner submission exported: {submission} by {frappe.session.user} "
		f"at {now()}, masked={bool(masked)}")
	source = "Joiner export (masked)" if masked else "Joiner export (not masked)"
	try:
		_write_joiner_row(source, submission)
	except Exception:
		# `clear_messages`: drop Frappe's own validation text, so HR reads one
		# plain sentence. Title only to `log_error`: a second argument would
		# replace the real traceback.
		frappe.clear_messages()
		frappe.log_error(f"Joiner access log: could not record {source} on {submission}")
		frappe.throw(_("We could not record this export, so it was not produced. "
		               "Try again, and if it happens again ask your administrator."))


def _write_joiner_row(source, submission, reason=None, commit=True):
	"""The one insert, and it RAISES. The export lets that refuse it; the purge
	swallows it (see `_record_joiner_event`).

	Rows were kept indefinitely by Surbhi's decision of 19 Nov 2026. That ended on 20 Dec 2026 (slice 189,
	counsel C9, her decision): the daily `employee_document_retention` job deletes the rows whose source
	starts "Joiner", 5 years after the person left, or 5 years after the row closed for someone who never
	joined. Nothing else deletes them.

	No per-day dedupe, on purpose: the sibling writers skip a repeat view by the
	same person on the same day, but every export or purge here is its own event
	that counsel may ask about. Do not "align" it with them."""
	frappe.get_doc({
		"doctype": ACCESS_LOG,
		"reference_name": submission,
		# D37. This row names no employee, so its own company is what lets an HR Manager
		# of that company (and nobody from another) open it.
		"company": frappe.db.get_value(DOCTYPE, submission, "company"),
		"source": source,
		"viewed_by": frappe.session.user,
		"viewed_at": now(),
		"viewed_on_date": today(),
		"reason": reason,
	}).insert(ignore_permissions=True)
	# Slice 182: the login hand-over writes this row INSIDE its own transaction, so
	# a failed hand-over leaves no row and a row cannot exist for a hand-over that
	# rolled back. Every older caller keeps the commit.
	if commit:
		frappe.db.commit()


def _record_joiner_event(source, submission):
	"""Row for an erasure, or for a sign-in being made. A failure is logged and
	SWALLOWED, on purpose: the erasure has already happened and the account
	already exists, and neither must be blocked or reported as failed by its own
	bookkeeping. An erasure is independently evidenced on the surviving shell
	(`erased_on`, `erased_why`). The export does the opposite; do not align them.

	The row names the submission and the HR user. Never the credential, never
	the joiner's name or account."""
	if not frappe.db.exists("DocType", ACCESS_LOG):
		return
	try:
		_write_joiner_row(source, submission)
	except Exception:
		# `clear_messages`: on a site not yet migrated the Select check adds a
		# message the browser would show, and HR would read that an erasure
		# that DID happen had failed.
		frappe.clear_messages()
		frappe.log_error(f"Joiner access log: could not record {source} on {submission}")


@frappe.whitelist(methods=["POST"])
def purge_submission(submission=None):
	"""Erase one joiner's details and files now, on their own request.

	`force=True`: the one case where a legal hold does not stop an erasure,
	because the person has asked and HR has decided. The hold exists to stop a
	CLOCK deleting something somebody wants preserved, not to override a human
	acting on a request.
	"""
	_require_hr("purge_submission")
	# Slice 189 (security F2): the row is read through the company and branch rule, not by name alone.
	from alvoraa_portal.joiner_to_employee import _the_submission

	doc = _the_submission(submission, 'write')
	done = erase(doc.name, why="HR purged it on request", force=True)
	frappe.logger("alvoraa").info(
		f"joiner submission purged: {doc.name} by {frappe.session.user} at {now()}")
	_record_joiner_event("Joiner purge", doc.name)
	return {"erased": bool(done)}
