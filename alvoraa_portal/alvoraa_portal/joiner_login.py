"""A joiner's temporary sign-in becomes the employee's real login (slice 182, ALV-711).

HR links the Employee record to the joiner's form. In the same step the joiner's
Website User account is turned into an ordinary employee login: it holds the
Employee role, gets a username like `hemant.bhandari482917`, and gets a starting
password made for that one person. HR copies the message and sends it on
WhatsApp.

**Why it is built the way it is**, so the next person does not undo it:

* **Counsel's rule: one password per person, used once, gone after 7 days.**
  The password is made here, handed to HR in ONE response, and is never stored
  by us. It is not in a log, a Version row, a document field, a job argument, a
  URL or an email. Frappe keeps the salted hash in `__Auth`, and that is the
  only copy.
* **The password is never put on a User document.** `new_password` on a document
  stays on it while it saves, and `User.on_update` enqueues a job that carries the
  whole document. So the hash is written with the low-level
  `frappe.utils.password.update_password`, which makes no document, no job and no
  email.
* **One transaction.** Everything from the Employee link to the audit row is
  uncommitted until Frappe commits the request. A failure rolls the lot back. The
  only commit is inside `clear_sessions`, which is why it is the LAST step.
* **The 7 days are judged at sign-in** (`refuse_an_expired_starting_password`),
  not by a nightly job: one indexed read, exact to the second, nothing to stall.
* **No bypass except one.** HR cannot write `User`, so removing the joiner role
  from the account is the one place that uses `ignore_permissions`. Everything
  else runs with HR's own rights.
"""

import re
import secrets

import frappe
from frappe import _
from frappe.utils import (
	add_to_date,
	cint,
	cstr,
	format_datetime,
	formatdate,
	get_datetime,
	get_fullname,
	now,
	now_datetime,
)

from alvoraa_portal.field_app_limits import HR_KEY, _limited
from alvoraa_portal.joiner_invite import (
	HR_ROLES_WIDE,
	JOINER_ROLE,
	LOGIN_DOMAIN,
	_new_credential,
	_plain_url,
	_require_hr,
	_write_joiner_row,
	hr_contact,
	require_form_on,
)
from alvoraa_portal.joiner_to_employee import _the_submission

DOCTYPE = "Alvoraa Joiner Submission"
EMPLOYEE = "Employee"

# Fixed, not a setting (Surbhi, 17 Dec 2026). Counsel asked for 7.
DAYS = 7

HANDED = "Joiner login handed over"
SHOWN = "Joiner login message shown"
WRONG = "Joiner login sent to wrong number"

# The two Redis hashes that hold a stale answer for an account that has just
# changed. Names are the ones `auth.py` reads.
_CHOSEN_CACHE = "alvoraa_password_chosen"
_JOINER_CACHE = "alvoraa_is_a_joiner"

LINK_FLAG = "keep_the_sign_in"


# ── the reasons a login cannot be made now ─────────────────────────────────

def _words(reason, company="", first="", employee=""):
	"""What HR reads for each reason. One place, so the form and the link box say
	the same thing."""
	return {
		"switch_off": _(
			"The login is not ready. Signing in with a username is switched off for "
			"{0}, so the username would not work. Ask a System Manager to switch it "
			"on. Then press Issue a new password on the joining form. Do it today: if no "
			"documents were uploaded, this joining form can be cleared tonight, and "
			"then there is nothing left to press.").format(company),
		"no_account": _(
			"No login was made. {0} never signed in to the joining form, so there is "
			"no login to hand over. The employee record is saved. A login for them "
			"has to be made another way.").format(first),
		"has_a_login": _(
			"No login was made. {0} already has a login of its own, so the joining "
			"sign-in was not turned into one. The employee record is saved and "
			"linked.").format(employee),
		"not_active": _(
			"The login is not ready. {0} is not marked Active, so a login would be "
			"switched off straight away. Make the employee Active, then press Issue "
			"a new password on the joining form.").format(employee),
		"weak": _(
			"The login is not ready. We could not make a starting password that "
			"passes this site's password rule. Ask a System Manager to check the "
			"rule, then press Issue a new password on the joining form."),
		"no_scope": _(
			"The login is not ready. The employee record does not limit this login to "
			"its own records, so a login now would see everyone's. The employee record "
			"is saved and linked. Ask a System Manager to check that Create User "
			"Permission is switched on for it, save it, then press Issue a new password "
			"on the joining form."),
		"not_linked": _(
			"The login is not ready. The employee record would not take the login. "
			"Ask a System Manager to check who may change the login on an employee "
			"record. The employee record is saved and linked. Then press Issue a new "
			"password on the joining form."),
	}[reason]


# Reasons that Issue a new password can fix once the cause is gone.
FIXABLE = ("switch_off", "not_active", "weak", "not_linked", "no_scope")


def _first_name(person):
	return cstr(person.get("first_name") or cstr(person.get("employee_name")).split(" ")[0])


def username_sign_in_on():
	return bool(cint(frappe.get_system_settings("allow_login_using_user_name")))


def why_not(account, person, press=False):
	"""Step 0. Reads only. The reason the login cannot be made now, or None.

	`press` (slice 189): the manager's Joined press. It does not stop at "username sign-in
	is off", because the message then carries the account's own id instead (Surbhi, 19 Dec
	2026). And it accepts an account the nightly job has already closed (a form sent early
	waits up to four months): such an account has no joiner role any more, so the proof it
	is a joiner's is its own made-up address instead."""
	if not press and not username_sign_in_on():
		return "switch_off"
	if press:
		if not account or not frappe.db.exists("User", account) or not account.endswith("@" + LOGIN_DOMAIN):
			return "no_account"
	elif not account or not frappe.db.exists("User", account) or not frappe.db.exists(
			"Has Role", {"parent": account, "parenttype": "User", "role": JOINER_ROLE}):
		return "no_account"
	if person.status != "Active":
		return "not_active"
	if person.user_id and person.user_id != account:
		return "has_a_login"
	return None


# ── the username ───────────────────────────────────────────────────────────

def _stem(name):
	"""First and last word of the name, letters a to z only, 20 characters at most."""
	words = [re.sub("[^a-z]", "", w.lower()) for w in cstr(name).split()]
	words = [w for w in words if w]
	if not words:
		return "user"
	stem = words[0] if len(words) == 1 else f"{words[0]}.{words[-1]}"
	return stem[:20]


def _six_digits():
	"""Each digit 2 to 9, from `secrets`: 262,144 per stem."""
	return "".join(str(2 + secrets.randbelow(8)) for _ in range(6))


def _write_the_username(account, stem):
	"""Write it straight to the row so the database's unique key decides a clash.

	Saving it on the document is not safe here: for an account that is not a
	System User, Frappe blanks a clashing username with no error. So this writes
	with `set_value` inside a savepoint, redraws on a clash, and READS IT BACK.
	Returns the stored value, or None after five draws.
	"""
	for _try in range(5):
		candidate = stem + _six_digits()
		frappe.db.savepoint("alvoraa_username")
		try:
			frappe.db.set_value("User", account, "username", candidate,
			                    update_modified=False)
		except Exception as e:
			frappe.db.rollback(save_point="alvoraa_username")
			if frappe.db.is_duplicate_entry(e) or isinstance(e, frappe.UniqueValidationError):
				continue
			raise
		if frappe.db.get_value("User", account, "username") == candidate:
			return candidate
	return None


# ── the password ───────────────────────────────────────────────────────────

def _a_password(first_name):
	"""A password made for one person, that passes this site's own rule.

	**The rule is called directly.** A User save skips it in a test run
	(`user.py:218-219`), and the hash-only write below never runs it, so without
	this call a weak password would pass for the wrong reason. Up to five draws.
	"""
	from frappe.core.doctype.user.user import test_password_strength

	for _try in range(5):
		password = _new_credential()
		result = test_password_strength(password, user_data=(first_name, "", "", "", ""))
		if not result or result.get("feedback", {}).get("password_policy_validation_passed"):
			return password
	return None


def _set_the_password(account, password):
	"""The hash into `__Auth`, and the two stamps that say "nobody chose this one"."""
	from frappe.utils.password import update_password

	update_password(account, password)
	frappe.db.set_value("User", account, {
		"last_login": None, "last_password_reset_date": None,
	}, update_modified=False)
	expires = add_to_date(now(), days=DAYS)
	return expires


def _forget_what_was_cached(account):
	"""Both caches hold a stale answer for this account. Run inside the
	transaction AND after the commit, so a request in between cannot re-cache."""
	cache = frappe.cache()
	cache.hdel(_CHOSEN_CACHE, account)
	cache.hdel(_JOINER_CACHE, account)
	frappe.clear_cache(user=account)


# ── the message HR copies ──────────────────────────────────────────────────

def _the_message(first, username, password, who=None):
	"""Hindi first, English second, in every pair. Both always: no language switch.

	The Hindi is a DRAFT until Surbhi has read it (AC-56). Nothing here treats it
	as approved. Three strings are copies of `www/field-checkin.html`
	`renderA2HS` and a test compares them, so the two cannot drift.
	"""
	def pair(hi, en):
		return f"{hi}\n{en}"

	def both(hi, en):
		return f"{hi} / {en}"

	contact = hr_contact()
	reach = contact.get("phone") or contact.get("email")
	password_lines = [
		"Alvora — " + both("आपका नया लॉगिन", "Your new login"),
		f"नमस्ते / Hello {first}",
		"",
		both("यूज़रनेम", "Username"), username, "",
		both("पासवर्ड", "Password"), password, "",
		both("खोलें", "Open"), f"{_plain_url()}/hrms-employee", "",
		pair("जैसा ऊपर लिखा है, ठीक वैसा ही लिखें।", "Type them exactly as shown above."),
		"",
		pair("पहली बार एक पेज (अंग्रेज़ी में) खुलेगा। “Old Password” में ऊपर वाला पासवर्ड लिखें। "
		     "“New Password” और “Confirm New Password” में अपना नया पासवर्ड लिखें। उसके बाद ऐप खुलेगा।",
		     "The first time, a page in English will open. In “Old Password” type the password "
		     "above. In “New Password” and “Confirm New Password” type your own new password. "
		     "The app opens after that."),
		"",
		pair("अपना पासवर्ड बनाने के बाद कृपया यह मैसेज डिलीट कर दें।",
		     "After you have set your own password, please delete this message."),
		# Surbhi, 17 Dec 2026. HR's number is at the foot of this very message, so the
		# delete line above would leave the worker with nobody to call. Only said when
		# there IS a phone number. The Hindi is a DRAFT until she has read it (AC-56).
		*(["", pair("डिलीट करने से पहले, इस मैसेज के आख़िर में लिखा HR का नंबर अपने फ़ोन में सेव कर लें।",
		            "Before you delete it, save the HR number at the end of this message in your phone.")]
		  if contact.get("phone") else []),
		"", "— — —", "",
		both("फ़ोन पर Alvora रखें", "Keep Alvora on your phone"),
		pair("यह तभी करें जब आप साइन इन करके ऐप खोल चुके हों।",
		     "Do this AFTER you have signed in and the app is open."),
		"",
		"ANDROID (Chrome)",
		"1. " + pair("Chrome में ऊपर दाईं ओर के तीन बिंदु दबाएँ।",
		             "In Chrome, press the three dots at the top right."), "",
		"2. " + pair("“Add to Home screen” या “Install app” दबाएँ।",
		             "Press “Add to Home screen” or “Install app”."), "",
		"3. " + pair("“Add” दबाएँ। अब ऐप होम स्क्रीन पर है।",
		             "Press “Add”. The app is now on your home screen."), "",
		"iPHONE (Safari)",
		"1. " + pair("Safari में नीचे शेयर बटन दबाएँ (तीर वाला बक्सा)।",
		             "In Safari, press the Share button at the bottom (a box with an arrow)."), "",
		"2. " + pair("नीचे स्क्रॉल करके “Add to Home Screen” दबाएँ।",
		             "Scroll down and press “Add to Home Screen”."), "",
		"3. " + pair("“Add” दबाएँ। अब ऐप होम स्क्रीन पर है।",
		             "Press “Add”. The app is now on your home screen."), "",
		"— — —",
	]
	if reach:
		# Slice 189: when the manager presses Joined the session user is the manager, so the
		# caller names the HR person who made the invite. HR's own buttons pass nothing.
		who = f"{who if who is not None else get_fullname()}, {reach}"
		password_lines += ["", pair(f"किसी भी सहायता के लिए फ़ोन करें: {who}", f"For any help, call: {who}")]
	return "\n".join(password_lines)


# ── making the login ───────────────────────────────────────────────────────

def make_the_login(doc, employee, press=False, help_name=None):
	"""Steps 1 to 7. Returns `{"message", "username", "old"}` or `{"reason": code}`.

	Nothing is committed. A reason that is returned (not raised) changed nothing
	that matters: the Employee link, if it was made, is HR's own saved record.
	Anything unexpected raises, and the whole request rolls back.

	`press` is the manager's Joined press (slice 189, `joiner_joined.joined`). The caller has
	already proved the manager may make this Employee, so the write right on it is not asked
	again (the manager has none); the Employee is saved with that one bypass. A closed account
	is opened again here, and `help_name` is the HR person the message names.
	"""
	person = frappe.get_doc(EMPLOYEE, employee)
	if not press:
		person.check_permission("write")
	account = doc.user
	reason = why_not(account, person, press=press)
	if reason:
		return {"reason": reason}
	if press and not frappe.db.get_value("User", account, "enabled"):
		# Closed by the nightly job on day 7 of a long wait. Enabled again for this one hand-over;
		# the password was destroyed at the close, so nothing can sign in until step 5 below.
		frappe.db.set_value("User", account, "enabled", 1, update_modified=False)

	first = _first_name(person)
	password = _a_password(first)
	if not password:
		return {"reason": "weak"}

	# What the account was, for the by-hand undo. Roles by name only.
	was_type = frappe.db.get_value("User", account, "user_type")
	was_roles = sorted(frappe.get_all("Has Role", {"parent": account, "parenttype": "User"},
	                                  pluck="role"))

	# 2. The Employee holds the login BEFORE the account changes. Frappe's own
	# `Employee.update_user` then gives the account the Employee role. READ BACK:
	# `user_id` is a locked field, and a save by a role without the right to change
	# it is quietly put back, with no error.
	if person.user_id != account:
		person.user_id = account
		person.save(ignore_permissions=press)
		if frappe.db.get_value(EMPLOYEE, person.name, "user_id") != account:
			return {"reason": "not_linked"}
	# READ BACK the permission row too. It carries the whole row scope: without it
	# the Employee role reads every employee and every payslip.
	# Who writes this row: OUR OWN `own_record_permission.on_employee_update`, wired on
	# Employee.on_update (hooks.py:409). It writes on any change of user_id, whatever
	# ERPNext's "Create User Permission" box says. ERPNext writes it only when that box
	# is ticked, which is why our hook exists at all (ALV-249 / ALV-261: no login at DTC
	# had one). So this read-back guards against OUR hook going missing or failing, not
	# against the box. The security review's F2 first said the opposite; that was wrong
	# and is corrected in 06-security-review.md and 01c, 17 Dec 2026.
	if not frappe.db.exists("User Permission", {"allow": EMPLOYEE, "for_value": person.name,
	                                            "user": account}):
		return {"reason": "no_scope"}

	# 3. The joiner role goes; the Employee role stays and Frappe makes the account
	# a System User from it. The one bypass: HR holds no write on User.
	user = frappe.get_doc("User", account)
	user.flags.ignore_permissions = True
	user.set("roles", [r for r in user.get("roles") if r.role != JOINER_ROLE])
	user.save()

	# 4. The username, written so a clash is a real error, then read back.
	# Five clashes: RAISE, never return. Steps 2 and 3 have already changed the
	# account, and only a rollback puts it back (slice 182 review R5).
	username = _write_the_username(account, _stem(person.employee_name))
	if not username:
		raise RuntimeError("no free username after five draws")

	# 5, 6, 7. The password, the stamps, the clock.
	expires = _set_the_password(account, password)
	frappe.db.set_value(DOCTYPE, doc.name, "expires_on", expires, update_modified=False)
	doc.expires_on = expires
	_forget_what_was_cached(account)

	return {
		# Username sign-in switched off (the press allows it): the account's own id is what works.
		"message": _the_message(first, username if username_sign_in_on() else account, password,
		                        who=help_name),
		"first_name": first,
		"old": f"was {was_type}; roles: {', '.join(was_roles)}",
	}


def _failed_words():
	return _("We could not finish this just now, and nothing has been sent. Try again. "
	         "If it keeps happening, ask a System Manager.")


def _finish_failed_words():
	return _("Something went wrong at the last step, so check before you press again. "
	         "Reload this form. If it shows the login line, press Issue a new password. "
	         "If it still shows the Link button, nothing was changed and you can link again.")


def _fresh_error(step_failed, words):
	"""Raise a plain sentence from OUTSIDE any `except` block.

	An unexpected error carries the frames it passed through, and Frappe's error
	snapshot records their local variables - which is where the starting password
	lives. So the unexpected error is caught, forgotten, and a new one raised from
	a frame that holds nothing. One line says which step and which kind, never a
	value.
	"""
	frappe.logger("alvoraa").error(f"joiner login: {step_failed}")
	frappe.throw(words, frappe.ValidationError)


def link(doc, employee):
	"""The whole link, called by `link_the_employee` after the copies are made.

	Saves the submission (status becomes "Made an employee"), makes the login if
	it can, writes the audit row, ends the old sessions. Returns what the browser
	needs: `{"login": {...}}`.
	"""
	failed = None
	password_made = None
	try:
		password_made = make_the_login(doc, employee)
		doc.flags[LINK_FLAG] = True
		doc.employee = employee
		doc.save()
		if not password_made.get("reason"):
			_write_joiner_row(HANDED, doc.name, reason=password_made["old"], commit=False)
	except (frappe.ValidationError, frappe.PermissionError):
		raise
	except Exception as e:
		failed = type(e).__name__
	if failed:
		_fresh_error(f"link failed before the sessions step: {failed}", _failed_words())

	if password_made.get("reason"):
		person = frappe.db.get_value(EMPLOYEE, employee, ["company", "employee_name", "first_name"],
		                             as_dict=True)
		return {"outcome": "not_made", "reason": password_made["reason"],
		        "fixable": password_made["reason"] in FIXABLE,
		        "words": _words(password_made["reason"], company=person.company,
		                        first=cstr(person.first_name), employee=employee)}

	try:
		from frappe.sessions import clear_sessions

		clear_sessions(user=doc.user, force=True)
		_forget_what_was_cached(doc.user)
	except (frappe.ValidationError, frappe.PermissionError):
		raise
	except Exception as e:
		failed = type(e).__name__
	if failed:
		_fresh_error(f"link failed at the sessions step: {failed}", _finish_failed_words())

	return {"outcome": "made", "message": password_made["message"], "first_name": password_made["first_name"]}


# ── the two buttons on the joiner form ─────────────────────────────────────

def _the_row_for_a_login_button(submission, endpoint, needs_the_feature_on=True):
	"""Every door of both buttons, then the row read under a lock.

	The submission name is the ONLY thing taken from the caller, never a user id.
	One sentence for "no such row" and "not yours", so the answer is not a way to
	find out which rows exist.

	Only the wrong-number button passes needs_the_feature_on=False: it contains a
	leak, and the duty to report a leak outlives the feature switch (Surbhi, 17 Dec).
	"""
	frappe.local.response_headers.set("Cache-Control", "no-store")
	_require_hr(endpoint, HR_ROLES_WIDE)
	if needs_the_feature_on:
		require_form_on()
	try:
		doc = _the_submission(submission, "write")
	except (frappe.PermissionError, frappe.DoesNotExistError):
		frappe.clear_messages()
		frappe.throw(_("You cannot open this login message."), frappe.PermissionError)
	frappe.db.get_value(DOCTYPE, doc.name, "name", for_update=True)
	doc.reload()
	return doc


def _promoted(doc):
	"""Is this row's account the Employee's login? Derived, never stored."""
	if doc.status != "Made an employee" or not doc.employee or not doc.user:
		return False
	return frappe.db.get_value(EMPLOYEE, doc.employee, "user_id") == doc.user


def _a_joiner_account_waiting(doc):
	return bool(doc.status == "Made an employee" and doc.employee and doc.user
	            and frappe.db.exists("Has Role", {"parent": doc.user, "parenttype": "User",
	                                              "role": JOINER_ROLE}))


def _not_a_login_words(doc):
	return {"outcome": "none", "words": _("There is no login message for this person.")}


@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def issue_a_new_password(submission: str | None = None) -> dict:
	"""A new password for one person, shown once. The earlier one stops working.

	Also the way to make a login that could not be made at the link (the username
	switch was off, for example): the same function runs again.
	"""
	doc = _the_row_for_a_login_button(submission, "issue_a_new_password")
	failed = None
	password_out = None
	try:
		password_out = _issue(doc)
	except (frappe.ValidationError, frappe.PermissionError):
		raise
	except Exception as e:
		failed = type(e).__name__
	if failed:
		_fresh_error(f"issue failed: {failed}", _failed_words())
	return password_out


def _issue(doc):
	"""Returns the answer for the browser. Raises on anything unexpected."""
	if _a_joiner_account_waiting(doc) and not _promoted(doc):
		# The link could not make the login. Try again by the same function.
		password_made = make_the_login(doc, doc.employee)
		if password_made.get("reason"):
			person = frappe.db.get_value(EMPLOYEE, doc.employee,
			                             ["company", "first_name"], as_dict=True)
			return {"outcome": "not_made", "reason": password_made["reason"],
			        "words": _words(password_made["reason"], company=person.company,
			                        first=cstr(person.first_name), employee=doc.employee)}
		_write_joiner_row(HANDED, doc.name, reason=password_made["old"], commit=False)
		_end_the_sessions_last(doc)
		return {"outcome": "made", "message": password_made["message"], "first_name": password_made["first_name"]}

	if not _promoted(doc) or not frappe.db.exists("User", doc.user):
		return _not_a_login_words(doc)

	person = frappe.get_doc(EMPLOYEE, doc.employee)
	first = _first_name(person)
	if frappe.db.get_value("User", doc.user, "last_password_reset_date"):
		return {"outcome": "stale", "first_name": first}
	if person.status != "Active":
		return {"outcome": "not_made", "reason": "not_active",
		        "words": _words("not_active", employee=person.name)}

	password_message = _new_message(doc, person, first)
	if not password_message:
		return {"outcome": "not_made", "reason": "weak", "words": _words("weak")}
	_write_joiner_row(SHOWN, doc.name, commit=False)
	_end_the_sessions_last(doc)
	return {"outcome": "made", "message": password_message, "first_name": first}


def _new_message(doc, person, first):
	"""A new password for a promoted account, and the message that carries it."""
	password = _a_password(first)
	if not password:
		return None
	expires = _set_the_password(doc.user, password)
	# A new password also answers the manager's "Cancel password now" (counsel C2): HR's row for it goes.
	frappe.db.set_value(DOCTYPE, doc.name, {"expires_on": expires, "password_cancelled_on": None},
	                    update_modified=False)
	username = frappe.db.get_value("User", doc.user, "username")
	return _the_message(first, username if username_sign_in_on() else doc.user, password)


def _end_the_sessions_last(doc):
	from frappe.sessions import clear_sessions

	_forget_what_was_cached(doc.user)
	clear_sessions(user=doc.user, force=True)
	_forget_what_was_cached(doc.user)


def what_we_found(doc):
	"""The evidence, read BEFORE anything is cancelled. Never raises.

	Three sources: the account's own `last_login` (cleared at every issue, so a
	value means a sign-in since then), `last_password_reset_date`, and Frappe's
	Activity Log rows for this user since the latest issue. "Since the latest
	issue" is the expiry minus 7 days, so no second table is read.

	**"Nobody signed in" is only ever said when every read worked.** If any read
	fails, or there is no expiry to count from, the answer is "unknown", which
	HR is told to treat as if someone did.
	"""
	try:
		if not doc.expires_on:
			return {"kind": "unknown"}
		since = add_to_date(get_datetime(doc.expires_on), days=-DAYS)
		row = frappe.db.get_value("User", doc.user, ["last_login", "last_password_reset_date"],
		                          as_dict=True)
		chose = row.last_password_reset_date
		signed = frappe.get_all("Activity Log", filters={
			"user": doc.user, "operation": "Login", "status": "Success",
			"creation": (">=", since)}, pluck="creation", order_by="creation asc",
			limit_page_length=1)
		first_sign_in = row.last_login or (signed[0] if signed else None)
	except Exception:
		return {"kind": "unknown"}
	if chose:
		return {"kind": "chose", "when": formatdate(chose)}
	if first_sign_in:
		return {"kind": "signed", "when": format_datetime(first_sign_in)}
	return {"kind": "none"}


def _the_finding_words(found, first):
	lead = _("The old password is cancelled.")
	kind = found["kind"]
	if kind == "none":
		return lead, _("We found no sign-in with it before you pressed this.")
	if kind == "signed":
		return lead, _("A sign-in was recorded on {0} before you pressed this. We cannot tell "
		               "whether it was {1}. Your company needs to report this.").format(
			found["when"], first)
	if kind == "chose":
		return lead, _("A password was chosen on {0} before you pressed this. We cannot tell "
		               "whether it was {1}. If it was not, {1} could not sign in. The new "
		               "password below fixes that.").format(found["when"], first)
	return lead, _("We could not tell whether anyone signed in. Treat it as if someone did, "
	               "and report it.")


def _the_second_deadline(found):
	"""The fourth item of "What your company needs to do now" (counsel, 17 Dec 2026;
	wording approved by Surbhi the same day, word for word).

	Three things about it are deliberate and must not be "improved": it NAMES six
	hours; it does NOT name 72 hours anywhere on this screen; and it avoids the
	terms "CERT-In", "Data Fiduciary" and "unauthorised access". English only: this
	is an HR screen in Desk, and the Hindi rule covers the worker's message.
	Shown in every state; `strong` marks the states where a sign-in was recorded or
	could not be checked, so the screen gives it extra prominence there.
	"""
	return {
		"lead": _("Tell your IT or legal contact now — before you leave this screen."),
		"detail": _("Two different laws can apply when a password goes astray. One of them "
		            "can allow as little as six hours from the moment you found out. The "
		            "notice to the worker and to the Board allows longer. Your IT or legal "
		            "contact decides which applies to you. Do not wait to find out."),
		"strong": found["kind"] in ("signed", "unknown"),
	}


def cancel_and_record(doc, words):
	"""The first two steps of both cancel buttons (HR's `sent_to_wrong_number`, the manager's
	`joiner_joined.cancel_password_now`, counsel C2): the old password is replaced by one nobody is told,
	and ONE record is written for the breach report. No commit: the caller's transaction holds both."""
	_set_the_password(doc.user, secrets.token_urlsafe(32))
	_write_joiner_row(WRONG, doc.name, reason=words, commit=False)


@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def sent_to_wrong_number(submission: str | None = None) -> dict:
	"""The message went to the wrong number. Counsel: that is a reportable breach
	the moment it is found, whether or not anyone signed in.

	In this order: READ what happened, then cancel the old password, write ONE
	record for the breach report, then try for a new password - all in one
	transaction, so a cancel with no record and a record with no cancel cannot
	happen. The record does not depend on the new password. If any write fails
	nothing changed, and HR is told so.
	"""
	doc = _the_row_for_a_login_button(submission, "sent_to_wrong_number",
	                                 needs_the_feature_on=False)
	if not _promoted(doc) or not frappe.db.exists("User", doc.user):
		return _not_a_login_words(doc)
	person = frappe.get_doc(EMPLOYEE, doc.employee)
	first = _first_name(person)

	found = what_we_found(doc)
	lead, detail = _the_finding_words(found, first)

	failed = None
	password_message = None
	try:
		# CANCEL AND RECORD FIRST. The breach exists from the moment HR found it,
		# so neither the cancel nor the record may wait on a new password being
		# made (security review F3). The old password is replaced by one nobody
		# is told, then the record is written, then a new one is tried.
		cancel_and_record(doc, f"{lead} {detail} Cancelled at {now()}.")
		password_message = _new_message(doc, person, first)
		_end_the_sessions_last(doc)
	except (frappe.ValidationError, frappe.PermissionError):
		raise
	except Exception as e:
		failed = type(e).__name__
	if failed:
		_fresh_error(f"wrong number failed: {failed}",
		             _("Nothing was changed. The old password still works. Press Sent to wrong "
		               "number again. Do not wait for the button: write down when you found "
		               "out and tell your company's data protection contact now."))
	return {
		"outcome": "cancelled", "finding": found["kind"], "lead": lead, "detail": detail,
		"message": password_message, "first_name": first,
		# Said only when no new password could be made: the old one is dead and
		# the record is written, and HR must press Issue a new password.
		"words": "" if password_message else _(
			"We could not make a new password just now. The old password no longer "
			"works and the record is saved. Press Issue a new password on the joining "
			"form to make one."),
		"second_deadline": _the_second_deadline(found),
		"recorded_at": format_datetime(now()), "recorded_by": get_fullname(),
	}


# ── what the form shows ────────────────────────────────────────────────────

def the_state(doc):
	"""What the joiner form says about the login. Read at form load, never stored.

	`kind` is one of unused, stuck, expired, chose, not_ready, no_login, or None
	when this row has no login story (not yet made an employee, or an older row
	from before this slice).
	"""
	if doc.status != "Made an employee" or not doc.employee:
		return None
	person = frappe.db.get_value(EMPLOYEE, doc.employee,
	                             ["name", "company", "first_name", "employee_name", "user_id", "status"],
	                             as_dict=True)
	if not person:
		return None
	first = cstr(person.first_name) or cstr(person.employee_name).split(" ")[0]
	account = doc.user
	if account and frappe.db.exists("User", account) and person.user_id == account:
		user = frappe.db.get_value("User", account, ["last_login", "last_password_reset_date"],
		                           as_dict=True)
		out = {"first_name": first, "days": DAYS}
		if user.last_password_reset_date:
			return {**out, "kind": "chose", "date": formatdate(user.last_password_reset_date)}
		if doc.expires_on and get_datetime(doc.expires_on) < now_datetime():
			return {**out, "kind": "expired", "date": formatdate(doc.expires_on)}
		if user.last_login:
			return {**out, "kind": "stuck", "date": formatdate(user.last_login)}
		made = add_to_date(get_datetime(doc.expires_on), days=-DAYS) if doc.expires_on else None
		return {**out, "kind": "unused", "date": formatdate(made) if made else ""}
	if _a_joiner_account_waiting(doc):
		reason = why_not(account, frappe._dict(person))
		if reason in FIXABLE or reason == "has_a_login":
			return {"first_name": first, "kind": "not_ready" if reason in FIXABLE else "no_login",
			        "fixable": reason in FIXABLE,
			        "words": _words(reason, company=person.company, first=first,
			                        employee=person.name)}
	return None


# ── the one setting that would switch the lock off by accident ─────────────

def keep_the_reset_setting_locked(doc, method=None):
	"""`System Settings.validate`. Refuse changing "Force user to reset password"
	from empty or 0 to a number.

	Frappe then stamps today's date on every user with no date, and the first-sign-in
	lock reads that date as "they chose their own password" - so it quietly stops
	catching anybody. The lock stops an accident; a patch or a direct database write
	can still go round it.
	"""
	if cint(doc.get("force_user_to_reset_password")) <= 0:
		return
	if cint(frappe.db.get_single_value("System Settings", "force_user_to_reset_password")) > 0:
		return
	frappe.throw(
		_("This setting cannot be switched on from here. Switching it on would make the "
		  "first-sign-in password check stop working for new joiners, with no warning. "
		  "Ask your Alvora administrator."), frappe.ValidationError)
