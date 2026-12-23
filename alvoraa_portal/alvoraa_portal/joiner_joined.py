"""The "Joined" hand-over (slice 189, ALV-733).

HR gives a new joiner an agreed joining date, a reporting manager, a designation, a branch,
and a CV and an offer letter. On the day, the reporting manager taps **Joined** on their Home
screen. That one tap makes the `Employee`, copies the files onto it, makes the starting
password and hands the manager the message to send. Payroll and HR get a task.

Everything that changes anything lives in this one file, so the places that skip the normal
permission check are all here, counted, and each one says why (`CEILINGS` in
`test_portal_security_010.py`).

## Who may press

**The caller, read fresh from the database, is the row's reporting manager right now**:
an Active Employee of the row's company, with an enabled login. Anything else - another
manager, a manager of another company, a manager who has since left, a stranger, a made-up
row - gets the same one sentence (`REFUSAL`) and one line in the security log, so the
answer is not a way to find out which rows exist. HR does not press (Surbhi, 19 Dec 2026):
where the manager cannot, HR makes the record from the joiner form as it always did.

## What the press writes

Nothing the browser sends. The only argument is the row's name. Every value on the new
`Employee` comes from the joiner's row or from the server (`date_of_joining` is the site's
own today, never a date from a request), so a back-dated joining date, which marks a person
Absent for every day since, cannot be typed into this endpoint.

One transaction, in this order: lock the row, check, make the `Employee`, copy the joiner's
photograph and the files (a savepoint per file, so one bad file is counted and the rest go on),
make the login, stamp the row, write the audit rows, then the one commit (inside
`clear_sessions`, the last step, as in `joiner_login.link`). A failure before that leaves
nothing behind.

**If the joiner never sent the form (or sent one with no gender or date of birth), or this
site's own rules refuse the `Employee`, the press records the arrival only**: `joined_on` and
`joined_by` and an audit row. HR's card then says why, and HR finishes the record from the
joiner form.

## What it never does

No e-mail, no `Notification Log`, no stored notice (PRIV-5): people are told by rows drawn
live on Home. No queue and no cache. No `frappe.set_user`.
"""

import time

import frappe
from frappe import _
from frappe.utils import add_days, cstr, date_diff, format_datetime, get_datetime, getdate, now, now_datetime, today

from alvoraa_portal import joiner_invite, joiner_login, joiner_public, joiner_to_employee
from alvoraa_portal.employee_document_retention import KEPT_BY_UNDO, delete_the_copies_of
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	COLUMN_FOR_TICK,
	LIVE,
)
from alvoraa_portal.field_app_limits import SELF_KEY, _limited
from alvoraa_portal.joiner_invite import HR_ROLES_WIDE, _require_hr, _write_joiner_row

DOCTYPE = "Alvoraa Joiner Submission"
EMPLOYEE = "Employee"
ACCESS_LOG = "Alvoraa Photo Access Log"
DOC_TYPE = "Employee Document Type"
ENDPOINT = "joiner_joined"

# The three files HR attaches. Created by `make_the_hr_only_types`, marked HR only, and never on the
# joiner's own form. CV and offer letter are required before the sign-in is made; the third is optional.
HR_FILE_TYPES = joiner_public.HR_FILE_TYPES
REQUIRED_HR_FILES = ("Joiner CV", "Joiner offer letter")
PERSON_MAY_SEE = ("Joiner CV", "Joiner offer letter")   # counsel C8a; the interview documents are not on it

# One sentence for every refusal of a press, so the answer is not an oracle (SEC-1).
def REFUSAL():
	return _("You cannot mark this person as joined.")


# The audit sources (`Alvoraa Photo Access Log.source`).
S_JOINED = "Joiner marked joined"
S_NOT_HERE = "Joiner not here yet"
S_NEW_DATE = "Joiner new date set"
S_DID_NOT_JOIN = "Joiner did not join"
S_RETRIED = "Joiner file copy retried"
S_PAYROLL = "Joiner payroll task done"
S_MISTAKE = "Joiner pressed by mistake reported"
S_UNDONE = "Joiner press undone"

SOON_DAYS = 14          # "Joining soon" shows people up to this many days ahead
WELCOME_DAYS = 7        # the joiner's welcome card
LEAD_DAYS = 7           # the Leadership line: "joined this week"
TASK_DAYS = 90          # an open HR task for a joiner is read for this many days after the joining day
MISTAKE_DAYS = 7        # a "pressed by mistake" row stays on HR's card this long
UNDO_DAYS = 7           # HR may undo a press this many days after the joining day (counsel C8b; her decision 6)
HIDE_KEY = "alvoraa_welcome_hidden"
# The only values `not_here_reason` may hold (counsel C6). Stored in English, shown translated.
REASONS = ("Running late", "Unreachable", "Asked to postpone", "Declined", "Other - call manager")

ROW_FIELDS = ["name", "full_name", "company", "status", "user", "reporting_manager",
              "agreed_joining_date", "designation", "branch", "gender", "date_of_birth", "mobile",
              "employee", "joined_on", "joined_by", "not_here_on", "not_here_reason", "mistake_told_on",
              "erased_on", "cancel_reason", "invited_by", "files_not_copied", "payroll_done_on",
              "expires_on", "password_cancelled_on", "undone_on"]


def _refuse(submission, endpoint):
	from hrms.alvoraa_hr_core.access import refuse

	refuse(REFUSAL(), "189-SEC-1", f"{ENDPOINT}.{endpoint}", DOCTYPE,
	       submission if isinstance(submission, str) else None)


# ── the HR-only document types ─────────────────────────────────────────────

def make_the_hr_only_types():
	"""Create Joiner CV, Joiner offer letter and Joiner interview documents on this site, marked HR only.

	Safe to run twice, and it NEVER changes a type that already exists. A tenant that already
	has its own type with one of these names keeps it exactly as it is, and each such clash is
	returned and logged by name, so Surbhi can decide (her Q5). `after_migrate` and
	`after_install` both run it (a new tenant must have them too). It sets NO retention clock:
	deletion ships off, and a System Manager switches it on per site (`employee_document_retention`)."""
	if not frappe.db.exists("DocType", DOC_TYPE) or not frappe.get_meta(DOC_TYPE).has_field("person_may_see"):
		return []
	clashes = []
	for name in HR_FILE_TYPES:
		if frappe.db.exists(DOC_TYPE, name):
			if not frappe.db.get_value(DOC_TYPE, name, "hr_only"):
				clashes.append(name)
			continue
		frappe.get_doc({
			"doctype": DOC_TYPE, "document_type_name": name, "category": "Employment",
			"collect_from": "HR", "hr_only": 1, "has_expiry": 0,
			# Counsel C8a: the person sees their own CV and offer letter after the press; the interview
			# notes stay with HR.
			"person_may_see": 1 if name in PERSON_MAY_SEE else 0,
			"description": _("HR's own file. Never shown to a manager or to the joiner. The person sees their own copy only where this is marked."),
		}).insert(ignore_permissions=True)
	if clashes:
		frappe.logger("alvoraa").warning(
			f"joiner hr-only types: this site already has its own type(s) {clashes}; left as they are, "
			"so HR cannot attach a file under that name until a System Manager decides")
	return clashes


def _hr_type_is_safe(type_name):
	"""HR may attach a file only under a type that is marked HR only. Fails closed: a tenant's own
	"Joiner CV" that is not marked would show the file to whoever its settings show that type to."""
	return type_name in HR_FILE_TYPES and bool(frappe.db.get_value(DOC_TYPE, type_name, "hr_only"))


# ── who is asking ──────────────────────────────────────────────────────────

def _me(user=None):
	"""The caller's own Active employee: `name`, `company`, `employee_name`, and the three the welcome card
	needs (so it costs no read of its own). None if there is none."""
	return frappe.db.get_value(EMPLOYEE, {"user_id": user or frappe.session.user, "status": "Active"},
	                           ["name", "company", "employee_name", "date_of_joining", "first_name", "reports_to"],
	                           as_dict=True)


def _row_for_the_manager(submission, endpoint):
	"""The joiner's row, locked, and only if the caller is NOW its reporting manager. Every other
	case is the one refusal sentence (SEC-1). Read fresh each time: the manager may have left,
	or HR may have named another manager, since the screen was drawn."""
	if not isinstance(submission, str) or not submission.strip():
		_refuse(submission, endpoint)
	submission = submission.strip()
	me = _me()
	if not me or not frappe.db.get_value("User", frappe.session.user, "enabled"):
		_refuse(submission, endpoint)
	row = frappe.db.get_value(DOCTYPE, submission, ROW_FIELDS, as_dict=True, for_update=True)
	if (not row or not row.user or row.erased_on or not me.company or row.company != me.company
			or row.reporting_manager != me.name):
		_refuse(submission, endpoint)
	return me, row


def manager_can_press(row):
	"""Can this row's reporting manager still press Joined? Used to keep HR from making the same
	Employee by hand while the manager can (SEC-4)."""
	if (not row.get("agreed_joining_date") or not row.get("reporting_manager") or not row.get("user")
			or row.get("joined_on") or row.get("employee") or row.get("status") not in LIVE):
		return False
	if _duplicate(row):
		return False  # the press would refuse this person, so HR's own path has to be open (a rehire, say)
	boss = frappe.db.get_value(EMPLOYEE, row.get("reporting_manager"),
	                           ["status", "company", "user_id"], as_dict=True)
	return bool(boss and boss.status == "Active" and boss.company == row.get("company") and boss.user_id
	            and frappe.db.get_value("User", boss.user_id, "enabled"))


def refuse_while_the_manager_can_press(doc):
	if manager_can_press(doc):
		boss = frappe.db.get_value(EMPLOYEE, doc.reporting_manager, "employee_name")
		frappe.throw(
			_("{0} marks this person as joined on the day, and that makes the employee record. "
			  "Please wait for them. If they cannot, mark this person as did not join, or set "
			  "another reporting manager, and then make the record here.").format(boss),
			frappe.ValidationError)


def _audit(source, name):
	"""One row in the access log, inside the caller's transaction: a rolled-back action leaves none."""
	_write_joiner_row(source, name, commit=False)


def _log(what, name, **counts):
	"""A reference, counts and an outcome. Never a name, a file name, a reason or a password."""
	bits = ", ".join(f"{k} {v}" for k, v in counts.items())
	frappe.logger("alvoraa").info(f"joiner {what}: {name} by {frappe.session.user}{', ' + bits if bits else ''}")


# ── the press ──────────────────────────────────────────────────────────────

def _already(row):
	"""The second press, or a press on a row HR already made an employee for."""
	mine = bool(row.joined_by) and row.joined_by == frappe.session.user
	who = frappe.db.get_value("User", row.joined_by, "full_name") if row.joined_by else None
	at = frappe.db.get_value("Alvoraa Photo Access Log",
	                         {"reference_name": row.name, "source": S_JOINED}, "viewed_at",
	                         order_by="creation desc") if row.joined_by else None
	return {"outcome": "already", "you": mine, "who": who, "on": cstr(row.joined_on or ""),
	        "at": format_datetime(at, "h:mm a") if at else ""}


def _duplicate(row):
	"""Is there already an Employee for this person? By login, then by company and mobile number
	(the last ten digits, so "+91 98100 10079" and "9810010079" are the same number)."""
	if row.user and frappe.db.exists(EMPLOYEE, {"user_id": row.user}):
		return True
	digits = "".join(ch for ch in cstr(row.mobile) if ch.isdigit())[-10:]
	if len(digits) < 10:
		return False
	return bool(frappe.db.sql(
		"""select name from `tabEmployee` where company = %s and cell_number is not null
		   and right(regexp_replace(cell_number, '[^0-9]', ''), 10) = %s limit 1""",
		(row.company, digits)))


def _form_is_complete(row):
	return bool(row.status == "Submitted" and cstr(row.full_name).strip()
	            and row.gender and row.date_of_birth)


def _make_the_employee(row):
	"""Insert the Employee from the row and the server, or return None when this site's own rules
	refuse it (a tenant's own mandatory field, say). A savepoint, so a refusal leaves nothing."""
	values = {
		"doctype": EMPLOYEE,
		"first_name": cstr(row.full_name).strip(),
		"company": row.company,
		"status": "Active",
		"gender": row.gender,
		"date_of_birth": row.date_of_birth,
		# The site's own today. Never a date from the request: a back-dated one marks the person
		# Absent for every day since, and deleting those rows does not help (a logged DTC fault).
		"date_of_joining": today(),
		"reports_to": row.reporting_manager,
		"designation": row.designation,
		"branch": row.branch,
	}
	held = frappe.db.get_value(DOCTYPE, row.name, list(COLUMN_FOR_TICK.values()), as_dict=True)
	for employee_column, our_column in COLUMN_FOR_TICK.items():
		values[employee_column] = held.get(our_column)
	frappe.db.savepoint("joined_employee")
	try:
		person = frappe.get_doc(values)
		# The manager holds no right to create an Employee, and no setting gives one. The caller
		# has proved above that they are this row's reporting manager (189-SEC-3).
		person.insert(ignore_permissions=True)
		return person.name
	except Exception as e:
		frappe.db.rollback(save_point="joined_employee")
		frappe.clear_messages()
		# The row and the kind of error. Never the message: it can name a field's value.
		frappe.log_error(title="Joiner press", message=f"The employee record for {row.name} could not be "
		                 f"made: {type(e).__name__}. The arrival was noted instead.")
		return None


def _the_files_that_did_not_copy(doc, copied):
	"""Type names only. A required file that is not on the invite any more (the clocks took it)
	is listed as "<type>:gone", so HR is told to add it by hand rather than offered a retry."""
	held = joiner_public._all_files(doc.name)
	out = list(copied["failed_types"])
	for type_name in REQUIRED_HR_FILES:
		if not any(joiner_public._is_the_file_for(f.file_name, doc.name, type_name) for f in held):
			out.append(f"{type_name}:gone")
	return out


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
def joined(submission=None):
	"""The press. Returns `{"outcome": ...}`: made, arrived or already (never anything else).

	The reply holds the sign-in message, and so the starting password, so it is never cached
	(`no-store`), and the only argument is the row's name."""
	frappe.local.response_headers.set("Cache-Control", "no-store")
	started = time.monotonic()
	joiner_invite.require_form_on()
	me, row = _row_for_the_manager(submission, "joined")

	if row.employee or row.joined_on:
		return _already(row)
	if row.status == "Cancelled" and row.cancel_reason == "The joiner is not coming":
		return {"outcome": "cancelled"}
	if row.status not in LIVE or not row.agreed_joining_date:
		_refuse(submission, "joined")
	if getdate(row.agreed_joining_date) > getdate(today()):
		frappe.throw(_("This person is not due yet."), frappe.ValidationError)

	if not _form_is_complete(row):
		return _arrival_only(row, started)

	if _duplicate(row):
		frappe.throw(_("A person with this mobile number or this sign-in already has an employee "
		               "record. Tell HR: they can link this joiner to that record with Link the employee "
		               "record on the joiner form."), frappe.ValidationError)

	employee = _make_the_employee(row)
	if not employee:
		return _arrival_only(row, started)

	code = frappe.generate_hash(length=4).upper()
	failed = None
	frappe.flags.alvoraa_copies_made = []
	try:
		made = _finish(row, employee)
	except (frappe.ValidationError, frappe.PermissionError):
		_remove_the_bytes_of_a_rolled_back_press()
		raise
	except Exception as e:
		failed = type(e).__name__
	if not failed:
		frappe.flags.pop("alvoraa_copies_made", None)
	if failed:
		_remove_the_bytes_of_a_rolled_back_press()
		# A fresh error, raised from a frame that holds no password (see `joiner_login._fresh_error`).
		frappe.logger("alvoraa").error(f"joiner press failed: {row.name} JN-{code} {failed}")
		frappe.throw(_("Could not save. Nothing was changed. Check your signal and try again. If it "
		               "keeps happening, tell HR this code: JN-{0}.").format(code), frappe.ValidationError)

	_log("joined", row.name, copied=made["copied"], not_copied=made["not_copied"],
	     login="made" if made.get("message") else "not made",
	     ms=int((time.monotonic() - started) * 1000))
	return made["reply"]


def _remove_the_bytes_of_a_rolled_back_press():
	"""OPS-38. A press that fails rolls its File rows back, but the bytes are already on disk. Roll back
	first, then remove each file this press wrote that no File row points at now (a copy that reused an
	identical file's address is left alone: another row holds it)."""
	import os

	urls = frappe.flags.pop("alvoraa_copies_made", None) or []
	frappe.db.rollback()
	for url in set(urls):
		parts = cstr(url).strip("/").split("/")
		if parts[:2] != ["private", "files"] or ".." in parts or frappe.db.exists("File", {"file_url": url}):
			continue
		try:
			os.remove(frappe.get_site_path(*parts))
		except OSError:
			frappe.logger("alvoraa").warning("joiner press: could not remove a leftover private file")


def _finish(row, employee):
	"""Everything after the Employee exists. One transaction; the one commit is the last line."""
	doc = frappe.get_doc(DOCTYPE, row.name)
	person = frappe.get_doc(EMPLOYEE, employee)

	photograph = joiner_to_employee._copy_the_photograph(doc, person)
	copied = joiner_to_employee._copy_the_documents(doc, person)
	not_copied = _the_files_that_did_not_copy(doc, copied)

	help_name = frappe.db.get_value("User", row.invited_by, "full_name") if row.invited_by else None
	login = joiner_login.make_the_login(doc, employee, press=True, help_name=help_name)

	doc.flags[joiner_login.LINK_FLAG] = True
	doc.flags.by_joiner_joined = True
	doc.employee = employee
	doc.joined_on = today()
	doc.joined_by = frappe.session.user
	doc.files_not_copied = ",".join(not_copied) or None
	# One bypass: the manager holds no write on a joiner row (189-SEC-3). `ignore_version` is PASSED,
	# not set as a flag (`Document._save` overwrites the flag), so the row's history carries no copy.
	doc.save(ignore_permissions=True, ignore_version=True)

	_audit(S_JOINED, doc.name)
	made_login = not login.get("reason")
	if made_login:
		_write_joiner_row(joiner_login.HANDED, doc.name, reason=login["old"], commit=False)
		from frappe.sessions import clear_sessions

		clear_sessions(user=doc.user, force=True)       # commits: the transaction ends here
		joiner_login._forget_what_was_cached(doc.user)
	else:
		frappe.db.commit()

	reply = {"outcome": "made", "first_name": joiner_login._first_name(person),
	         "files_not_copied": len(not_copied)}
	if made_login:
		reply["message"] = login["message"]
	else:
		reply["login_reason"] = login["reason"]
		reply["words"] = _("{0} is in your team's records, but the sign-in could not be made. "
		                   "Tell HR, and HR will make it.").format(reply["first_name"])
	return {"copied": copied["copied"], "not_copied": len(not_copied), "message": reply.get("message"),
	        "reply": reply, "photograph": photograph}


def _arrival_only(row, started):
	"""Note that the person started. No Employee; HR finishes the record from the joiner form."""
	doc_name = row.name
	frappe.db.set_value(DOCTYPE, doc_name, {"joined_on": today(), "joined_by": frappe.session.user})
	_audit(S_JOINED, doc_name)
	frappe.db.commit()
	_log("arrival noted", doc_name, ms=int((time.monotonic() - started) * 1000))
	return {"outcome": "arrived", "first_name": cstr(row.full_name).split(" ")[0]}


# ── "Not here yet", "Pressed by mistake", "Hide" ───────────────────────────

def _clean_reason(reason):
	"""One of the five fixed choices, or nothing (counsel, 20 Dec 2026: a typed reason can end up holding
	health or family details). The server decides: anything else is refused, not trimmed."""
	text = cstr(reason).strip()
	if not text:
		return None
	if text not in REASONS:
		frappe.throw(_("Please choose one of the reasons on the list."), frappe.ValidationError)
	return text


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
def not_here_yet(submission=None, reason=None):
	"""Tell HR the person is not here yet. **Single use** and it cancels nothing."""
	me, row = _row_for_the_manager(submission, "not_here_yet")
	if row.employee or row.joined_on:
		return _already(row)
	if row.status == "Cancelled" and row.cancel_reason == "The joiner is not coming":
		return {"outcome": "cancelled"}
	if row.status not in LIVE or not row.agreed_joining_date:
		_refuse(submission, "not_here_yet")
	if getdate(row.agreed_joining_date) > getdate(today()):
		frappe.throw(_("This person is not due yet."), frappe.ValidationError)
	if row.not_here_on:
		frappe.throw(_("You have already told HR."), frappe.ValidationError)
	text = _clean_reason(reason)
	frappe.db.set_value(DOCTYPE, row.name, {"not_here_on": now(), "not_here_reason": text})
	_audit(S_NOT_HERE, row.name)
	frappe.db.commit()
	_log("not here yet", row.name, reason_given=int(bool(text)))
	return {"outcome": "told"}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
def tell_hr_mistake(submission=None):
	"""After Joined: "Pressed by mistake? Tell HR". **Single use**, and only for the person who
	pressed. It undoes nothing: HR gets a row on its card and checks the record."""
	if not isinstance(submission, str) or not submission.strip():
		_refuse(submission, "tell_hr_mistake")
	row = frappe.db.get_value(DOCTYPE, submission.strip(),
	                          ["name", "joined_by", "joined_on", "mistake_told_on", "erased_on"],
	                          as_dict=True, for_update=True)
	if not row or row.joined_by != frappe.session.user or not row.joined_on or row.erased_on:
		_refuse(submission, "tell_hr_mistake")
	if row.mistake_told_on:
		frappe.throw(_("You have already told HR."), frappe.ValidationError)
	frappe.db.set_value(DOCTYPE, row.name, "mistake_told_on", now())
	_audit(S_MISTAKE, row.name)
	frappe.db.commit()
	_log("pressed by mistake reported", row.name)
	return {"outcome": "told"}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
def cancel_password_now(submission=None):
	"""Counsel C2. "Sent it to the wrong person? Cancel password now." Only the person who pressed Joined,
	only while the password they were given is the live one (not chosen over, not expired, not cancelled).
	Makes NO new password: HR makes it. The cancel and the one breach-report record are written together by
	`joiner_login.cancel_and_record`, the same code HR's own button runs, in one transaction."""
	if not isinstance(submission, str) or not submission.strip():
		_refuse(submission, "cancel_password_now")
	row = frappe.db.get_value(DOCTYPE, submission.strip(),
	                          ["name", "joined_by", "joined_on", "employee", "user", "status", "expires_on",
	                           "erased_on"], as_dict=True, for_update=True)
	if (not row or row.joined_by != frappe.session.user or not row.joined_on or row.erased_on
			or not joiner_login._promoted(row)):
		_refuse(submission, "cancel_password_now")
	chosen = frappe.db.get_value("User", row.user, "last_password_reset_date")
	# A cancel sets `expires_on` to now, so a second press finds the password no longer live.
	if chosen or not row.expires_on or get_datetime(row.expires_on) <= now_datetime():
		return {"outcome": "nothing_to_cancel",
		        "words": _("There is no live password to cancel. Tell HR if the message went to the wrong person.")}
	first = cstr(frappe.db.get_value(EMPLOYEE, row.employee, "first_name"))
	found = joiner_login.what_we_found(row)
	lead, detail = joiner_login._the_finding_words(found, first)
	joiner_login.cancel_and_record(row, f"{lead} {detail} Cancelled by the manager at {now()}.")
	frappe.db.set_value(DOCTYPE, row.name, {"password_cancelled_on": now(), "expires_on": now()},
	                    update_modified=False)
	joiner_login._end_the_sessions_last(row)
	frappe.db.commit()
	_log("password cancelled by the manager", row.name, finding=found["kind"])
	return {"outcome": "cancelled", "lead": lead, "detail": detail}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
def hide_welcome():
	"""The joiner's own Hide. Stores one flag against their own login and nothing else."""
	frappe.defaults.set_user_default(HIDE_KEY, "1")
	return {"hidden": True}


# ── HR's side ──────────────────────────────────────────────────────────────

def _in_scope(company):
	"""May the caller act as HR for this company? A row with no company is for a System Manager."""
	from hrms.alvoraa_hr_core.access import permitted_companies

	if not company:
		return "System Manager" in frappe.get_roles()
	return company in permitted_companies()


def _hr_row(submission, endpoint, ptype="write"):
	"""An HR role, and the caller's company scope on THIS row. Same sentence for no such row and not yours."""
	_require_hr(endpoint, HR_ROLES_WIDE)
	try:
		doc = joiner_to_employee._the_submission(submission, ptype)
	except (frappe.PermissionError, frappe.DoesNotExistError, frappe.ValidationError):
		frappe.clear_messages()
		_refuse(submission, endpoint)
	if not _in_scope(doc.company):
		_refuse(submission, endpoint)
	return doc


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=60)
def upload_hr_file(submission=None, document_type=None, data=None):
	"""HR attaches the CV, the offer letter or the interview file to a joiner's row. Private, checked
	the same way as a joiner's own upload (one function, `joiner_public.store_a_file`)."""
	doc = _hr_row(submission, "upload_hr_file")
	if doc.status not in LIVE or doc.erased_on:
		frappe.throw(_("This invite is already {0}, so a file cannot be added to it.").format(_(doc.status)),
		             frappe.ValidationError)
	document_type = cstr(document_type)
	if document_type not in HR_FILE_TYPES:
		frappe.throw(_("Choose the CV, the offer letter or the other interview documents."),
		             frappe.ValidationError)
	if not _hr_type_is_safe(document_type):
		frappe.throw(_("This site has its own document type called {0}, and it is not marked HR only, so "
		               "HR's file would be shown to whoever that type is shown to. Ask a System Manager "
		               "to mark it HR only, or to rename it.").format(document_type), frappe.ValidationError)
	return joiner_public.store_a_file(doc, document_type, data, list(HR_FILE_TYPES), as_hr=True)


def joining_files(doc_name):
	"""Which of HR's three files are on the row: type names only (the Desk form says "added" or
	"not added", and never a file name or a byte)."""
	files = joiner_public._all_files(doc_name)
	return [t for t in HR_FILE_TYPES
	        if any(joiner_public._is_the_file_for(f.file_name, doc_name, t) for f in files)]


def what_is_missing_to_make_the_sign_in(doc):
	"""The six things the manager's row needs, in plain words. Empty when all are there (AC-2)."""
	missing = []
	if not doc.company:
		missing.append(_("Company"))
	if not doc.agreed_joining_date:
		missing.append(_("Agreed joining date"))
	if not doc.reporting_manager:
		missing.append(_("Reporting manager"))
	if not doc.designation:
		missing.append(_("Designation"))
	if not doc.branch:
		missing.append(_("Branch"))
	have = joining_files(doc.name)
	missing += [_(t) for t in REQUIRED_HR_FILES if t not in have]
	return missing


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def set_new_date(submission=None, date=None):
	"""A new joining day. The manager's row waits for it, and the single "Not here yet" is allowed again."""
	doc = _hr_row(submission, "set_new_date")
	if doc.status not in LIVE or doc.employee or doc.joined_on or doc.erased_on:
		frappe.throw(_("The joining day cannot be changed now: this person is already marked as joined, "
		               "or the invite has ended."), frappe.ValidationError)
	doc.agreed_joining_date = date          # the controller refuses a past day or one beyond 120 days
	doc.flags.by_joiner_joined = True
	doc.not_here_on = None
	doc.not_here_reason = None
	doc.save(ignore_version=True)
	_audit(S_NEW_DATE, doc.name)
	frappe.db.commit()
	_log("new date set", doc.name)
	return {"agreed_joining_date": cstr(doc.agreed_joining_date)}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def did_not_join(submission=None):
	"""HR marks the person as did not join. The existing cancel, with its own reason, plus the audit row."""
	doc = _hr_row(submission, "did_not_join")
	if doc.status not in LIVE or doc.employee:
		frappe.throw(_("This invite is already {0}.").format(_(doc.status)), frappe.ValidationError)
	doc.status = "Cancelled"
	doc.cancel_reason = "The joiner is not coming"
	doc.save(ignore_version=True)
	_audit(S_DID_NOT_JOIN, doc.name)
	frappe.db.commit()
	_log("did not join", doc.name)
	return {"status": doc.status}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
def undo_the_press(submission=None):
	"""Counsel C8b. HR Manager (or System Manager) undoes a mistaken Joined press, within 7 days of the
	joining day. One transaction: the Employee is deleted ONLY if nothing else links to it (a person with
	attendance or pay records is refused, and marked as left on the Employee form instead), the sign-in is
	closed and its password destroyed, and the row is a waiting row again, due today. Payroll and Leadership
	see one line each (`_undone_lines`). Run twice, the second finds nothing to undo."""
	if not set(frappe.get_roles()) & {"HR Manager", "System Manager"}:
		_refuse(submission, "undo_the_press")
	doc = _hr_row(submission, "undo_the_press")
	row = frappe.db.get_value(DOCTYPE, doc.name, ["name", "user", "employee", "joined_on", "status",
	                          "payroll_done_on", "erased_on"], as_dict=True, for_update=True)
	if row.erased_on or not row.joined_on:
		return {"outcome": "nothing_to_undo", "words": _("This press was already undone, or there is nothing to undo.")}
	if date_diff(today(), row.joined_on) > UNDO_DAYS:
		frappe.throw(_("A press can be undone for {0} days after the joining day, and that time has passed. "
		               "If the person did not stay, mark them as left on their Employee form.").format(UNDO_DAYS),
		             frappe.ValidationError)
	payroll_had_acted = bool(row.payroll_done_on)
	employee = row.employee
	frappe.db.savepoint("undo_the_press")
	try:
		frappe.db.set_value(DOCTYPE, row.name, "employee", None, update_modified=False)
		if employee:
			frappe.db.set_value(EMPLOYEE, employee, "user_id", None, update_modified=False)
			frappe.db.delete("User Permission", {"allow": EMPLOYEE, "for_value": employee})
			# Audit rows about opening this person's CV or photo link the Employee. They are kept (they are the
			# record of who looked) but no longer point at a person who is being deleted: they lose the
			# Employee link, keep the company (so HR of that company can still read them), point at the joiner
			# row, and are marked, so the five-year pass (5 years after this joiner row closes) finds them.
			company = frappe.db.get_value(DOCTYPE, row.name, "company")
			for kept in frappe.get_all(ACCESS_LOG, filters={"employee": employee},
			                           fields=["name", "reference_name", "reason"], limit_page_length=0):
				frappe.db.set_value(ACCESS_LOG, kept.name, {
					"employee": None, "company": company, "reference_name": kept.reference_name or row.name,
					"reason": f"{kept.reason} | {KEPT_BY_UNDO}" if kept.reason else KEPT_BY_UNDO}, update_modified=False)
			# permanently: a Deleted Document copy would keep the gender, date of birth and mobile for ever
			frappe.delete_doc(EMPLOYEE, employee, ignore_permissions=True, delete_permanently=True)
	except frappe.LinkExistsError:
		frappe.db.rollback(save_point="undo_the_press")
		frappe.clear_messages()
		frappe.throw(_("The employee record cannot be deleted because other records still link to it, such as "
		               "attendance, leave or pay records. Mark them as left on their Employee form instead."),
		             frappe.ValidationError)
	if row.user and frappe.db.exists("User", row.user):
		frappe.db.set_value("User", row.user, "user_type", "Website User", update_modified=False)
		frappe.get_doc({"doctype": "Has Role", "parent": row.user, "parenttype": "User", "parentfield": "roles",
		                "role": joiner_invite.JOINER_ROLE}).db_insert()
	back = {"joined_on": None, "joined_by": None, "files_not_copied": None, "payroll_done_by": None,
	        "payroll_done_on": None, "mistake_told_on": None, "password_cancelled_on": None, "not_here_on": None,
	        "not_here_reason": None, "expires_on": None, "closed_on": None, "undone_on": now()}
	if employee:
		back["status"] = "Submitted"
	frappe.db.set_value(DOCTYPE, row.name, back, update_modified=False)
	_write_joiner_row(S_UNDONE, row.name, reason="payroll had already ticked Done" if payroll_had_acted else None,
	                  commit=False)
	if not joiner_invite.end_the_sign_in(frappe._dict(name=row.name, user=row.user), why="HR undid the press"):
		frappe.db.rollback()
		frappe.throw(_("Could not close the sign-in, so nothing was changed. Try again, and tell a System "
		               "Manager if it keeps happening."), frappe.ValidationError)
	if employee:
		# The copies of the joiner's files, by name. Frappe's own delete removes only files attached to the
		# Employee, and these hang off nothing. After the commit above, so a refused undo never touches a byte.
		delete_the_copies_of(employee)
		frappe.db.commit()
	_log("press undone", row.name, payroll_had_acted=int(payroll_had_acted))
	return {"outcome": "undone", "payroll_had_acted": payroll_had_acted}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def retry_copy(submission=None):
	"""HR's "Try again" for the files that did not copy. Only the failed types are tried again."""
	doc = _hr_row(submission, "retry_copy")
	todo = [t for t in cstr(doc.files_not_copied).split(",") if t and not t.endswith(":gone")]
	if not doc.employee or not todo:
		frappe.throw(_("There is nothing to copy again."), frappe.ValidationError)
	person = frappe.get_doc(EMPLOYEE, doc.employee)
	person.check_permission("write")
	out = joiner_to_employee._copy_the_documents(doc, person, only=todo)
	left = [t for t in cstr(doc.files_not_copied).split(",") if t.endswith(":gone")] + out["failed_types"]
	doc.flags.by_joiner_joined = True
	doc.files_not_copied = ",".join(left) or None
	doc.save(ignore_version=True)
	_audit(S_RETRIED, doc.name)
	frappe.db.commit()
	_log("copy retried", doc.name, copied=out["copied"], failed=out["failed"])
	return {"copied": out["copied"], "still_failed": out["failed_types"]}


def _may_do_the_task(company):
	"""The payroll task: a System Manager; or the holder of the site's payroll role, for their own company
	(or one they look after as HR); or, when no payroll role is set, an HR Manager of that company."""
	from hrms.alvoraa_hr_core.access import permitted_companies
	from hrms.alvoraa_org_structure import settings as org_settings

	roles = set(frappe.get_roles())
	if "System Manager" in roles:
		return True
	role = org_settings.payroll_role()
	if role:
		if role not in roles:
			return False
		me = _me()
		return company in (permitted_companies() + ([me.company] if me else []))
	return "HR Manager" in roles and company in permitted_companies()


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def payroll_done(submission=None):
	"""Tick the payroll task. It closes for everyone who has it; who and when are kept."""
	if not isinstance(submission, str) or not submission.strip():
		_refuse(submission, "payroll_done")
	row = frappe.db.get_value(DOCTYPE, submission.strip(), ["name", "company", "employee", "joined_on",
	                          "payroll_done_on", "erased_on"], as_dict=True, for_update=True)
	if not row or not row.employee or not row.joined_on or not _may_do_the_task(row.company):
		_refuse(submission, "payroll_done")
	if row.payroll_done_on:
		return {"outcome": "already"}
	frappe.db.set_value(DOCTYPE, row.name, {"payroll_done_by": frappe.session.user,
	                                        "payroll_done_on": now()})
	_audit(S_PAYROLL, row.name)
	frappe.db.commit()
	_log("payroll task done", row.name)
	return {"outcome": "done"}


# ── what the Desk form shows HR ────────────────────────────────────────────

def joining_status(doc):
	"""For `onload` on the joiner form: HR's three files (names of types only), what is missing to make
	the sign-in, and the lines of the Joining status block. Reads only."""
	have = joining_files(doc.name) if not doc.erased_on else []
	out = {
		"files": have,
		"missing": what_is_missing_to_make_the_sign_in(doc) if doc.status == "Invited" and not doc.user else [],
		"manager_name": frappe.db.get_value(EMPLOYEE, doc.reporting_manager, "employee_name") if doc.reporting_manager else None,
		"manager_can_press": manager_can_press(doc),
		"joined_by_name": frappe.db.get_value("User", doc.joined_by, "full_name") if doc.joined_by else None,
		"not_here_by": None,
		"payroll_done_by_name": frappe.db.get_value("User", doc.payroll_done_by, "full_name") if doc.payroll_done_by else None,
		"details_missing": bool(doc.joined_on and not doc.employee and not _form_is_complete(frappe._dict(
			status=doc.status, full_name=doc.full_name, gender=doc.gender, date_of_birth=doc.date_of_birth))),
		"slip_warning": False,
	}
	if doc.not_here_on and doc.reporting_manager:
		out["not_here_by"] = out["manager_name"]
	if doc.joined_on and doc.company:
		out["slip_warning"] = bool(_slips_cover(doc.company, [doc.joined_on]).get(cstr(doc.joined_on)))
	return out


def _slips_cover(company, days):
	"""For each date in `days`, is there a salary slip (Draft or Submitted) of this company that already
	covers it? One read, however many days."""
	if not days or not frappe.db.exists("DocType", "Salary Slip"):
		return {}
	days = sorted({cstr(d) for d in days})
	slips = frappe.get_all("Salary Slip", filters={
		"company": company, "docstatus": ("<", 2),
		"start_date": ("<=", days[-1]), "end_date": (">=", days[0])},
		fields=["start_date", "end_date"], group_by="start_date, end_date",
		limit_page_length=50, ignore_permissions=True)
	return {d: any(getdate(s.start_date) <= getdate(d) <= getdate(s.end_date) for s in slips) for d in days}


# ── the rows on Home (the "joiners" part of the inbox) ─────────────────────

def _manager_rows(who_employee, company, user=None):
	"""Rows for a reporting manager: before the day (not counted), from the day (counted).

	With no `company` (the bell and Home, which already hold the caller's Employee id) the first read is
	by reporting manager alone, and the caller's Employee row is read only when that finds a joiner. Most
	people manage nobody, so most calls cost one statement, not two."""
	if not who_employee or not (company or user):
		return [], []
	where = {"company": company} if company else {}
	rows = frappe.get_all(DOCTYPE, filters={
		"reporting_manager": who_employee, **where, "status": ("in", LIVE),
		"employee": ("is", "not set"), "joined_on": ("is", "not set"), "erased_on": ("is", "not set"),
		"user": ("is", "set"), "agreed_joining_date": ("is", "set")},
		fields=["name", "full_name", "designation", "branch", "agreed_joining_date", "not_here_on",
		        "status", "gender", "date_of_birth", "company"],
		order_by="agreed_joining_date asc", limit_page_length=50, ignore_permissions=True)
	if rows and not company:
		mine = _me(user)
		rows = [r for r in rows if mine and r.company == mine.company]
	now_day = getdate(today())
	due, soon = [], []
	for r in rows:
		days = date_diff(r.agreed_joining_date, now_day)       # negative: late
		base = {"name": r.name, "full_name": r.full_name, "designation": r.designation,
		        "branch": r.branch, "agreed_joining_date": cstr(r.agreed_joining_date),
		        "days": days, "waiting_since": cstr(r.agreed_joining_date)}
		if days > 0:
			if days <= SOON_DAYS:
				soon.append({**base, "kind": "soon"})
		else:
			due.append({**base, "kind": "told" if r.not_here_on else "due",
			            "form_sent": _form_is_complete(r), "not_here_on": cstr(r.not_here_on or "")[:10] or None})
	return due, soon


def _hr_scope():
	"""(is_hr, companies, is_task_holder) for the caller. Reads roles once."""
	from hrms.alvoraa_hr_core.access import permitted_companies
	from hrms.alvoraa_org_structure import settings as org_settings

	roles = set(frappe.get_roles())
	is_hr = bool(roles & set(HR_ROLES_WIDE))
	companies = set(permitted_companies()) if is_hr else set()
	role = org_settings.payroll_role()
	holder = bool(role and role in roles)
	if holder:
		me = _me()
		if me and me.company:
			companies.add(me.company)
	return is_hr, sorted(companies), holder, roles, role


def _branches_for(user):
	"""The branches a location HR person is limited to, or None. The one existing definition (`permitted_branches`);
	a System Manager is never limited, and the callers say so before they ask."""
	from hrms.alvoraa_hr_core.access import permitted_branches

	return permitted_branches(user)


def _hr_rows(user):
	"""HR's and payroll's rows. Counted: every one of them is something to do."""
	if user == "Guest":
		return []
	is_hr, companies, holder, roles, role = _hr_scope()
	if not companies and "System Manager" not in roles:
		return []
	since = add_days(today(), -TASK_DAYS)
	filters = {"erased_on": ("is", "not set")}
	if "System Manager" not in roles:
		filters["company"] = ("in", companies)
		branches = _branches_for(user)
		if branches:
			# Store HR sees their own branches only. A row with no branch is outside (the DEF-6 rule).
			filters["branch"] = ("in", branches)
	rows = frappe.get_all(DOCTYPE, filters=filters, or_filters=[
		["joined_on", ">=", since],
		["not_here_on", "is", "set"],
		["mistake_told_on", ">=", add_days(today(), -MISTAKE_DAYS)],
		["password_cancelled_on", "is", "set"]],
		fields=ROW_FIELDS, order_by="modified desc", limit_page_length=200, ignore_permissions=True)
	if not rows:
		return []

	by_employee = {r.employee for r in rows if r.employee}
	people = {e.name: e for e in frappe.get_all(
		EMPLOYEE, filters={"name": ("in", list(by_employee) or [""])},
		fields=["name", "designation", "branch", "employee_name"], limit_page_length=200)} if by_employee else {}
	managers = {m.name: m.employee_name for m in frappe.get_all(
		EMPLOYEE, filters={"name": ("in", list({r.reporting_manager for r in rows if r.reporting_manager}) or [""])},
		fields=["name", "employee_name"], limit_page_length=200)}
	pressers = {u.name: u.full_name for u in frappe.get_all(
		"User", filters={"name": ("in", list({r.joined_by for r in rows if r.joined_by}) or [""])},
		fields=["name", "full_name"], limit_page_length=200)}
	slip_days = {}
	for r in rows:
		if r.joined_on and r.employee and not r.payroll_done_on:
			slip_days.setdefault(r.company, set()).add(cstr(r.joined_on))
	covered = {c: _slips_cover(c, d) for c, d in slip_days.items()}

	out = []
	for r in rows:
		who = {"name": r.name, "full_name": r.full_name, "company": r.company}
		person = people.get(r.employee) or {}
		job = {"designation": person.get("designation") or r.designation,
		       "branch": person.get("branch") or r.branch}
		task_ok = r.employee and r.joined_on and not r.payroll_done_on and (
			"System Manager" in roles or (holder and r.company in companies) or (
				not role and "HR Manager" in roles and r.company in companies))
		hr_ok = is_hr and (r.company in companies or "System Manager" in roles)
		if task_ok:
			out.append({**who, **job, "kind": "task", "joined_on": cstr(r.joined_on),
			            "waiting_since": cstr(r.joined_on),
			            "slip_warning": bool(covered.get(r.company, {}).get(cstr(r.joined_on)))})
		if not hr_ok:
			continue
		if r.employee and r.files_not_copied:
			tries = [t for t in r.files_not_copied.split(",") if t and not t.endswith(":gone")]
			gone = [t[:-5] for t in r.files_not_copied.split(",") if t.endswith(":gone")]
			out.append({**who, **job, "kind": "files", "joined_on": cstr(r.joined_on),
			            "waiting_since": cstr(r.joined_on), "types": tries + gone, "can_retry": bool(tries),
			            "copied_n": len(HR_FILE_TYPES) - len(tries) - len(gone)})
		if r.joined_on and not r.employee and r.status in LIVE:
			out.append({**who, **job, "kind": "arrived", "joined_on": cstr(r.joined_on),
			            "waiting_since": cstr(r.joined_on), "by": pressers.get(r.joined_by)})
		if r.not_here_on and not r.joined_on and r.status in LIVE:
			out.append({**who, **job, "kind": "not_here", "when": cstr(r.not_here_on)[:10],
			            "waiting_since": cstr(r.not_here_on)[:10], "by": managers.get(r.reporting_manager),
			            "reason": r.not_here_reason})
		if r.password_cancelled_on and r.employee:
			out.append({**who, **job, "kind": "cancelled", "when": cstr(r.password_cancelled_on)[:10],
			            "waiting_since": cstr(r.password_cancelled_on)[:10],
			            "by": pressers.get(r.joined_by)})
		if r.mistake_told_on:
			out.append({**who, **job, "kind": "mistake", "when": cstr(r.mistake_told_on)[:10],
			            "waiting_since": cstr(r.mistake_told_on)[:10],
			            "by": pressers.get(r.joined_by)})
	return out


def rows_at_build(user, employee=None):
	"""What `inbox_api` holds for this caller: `(to_act_on, soon)`. `to_act_on` is counted (the manager's
	due rows, then HR's and payroll's); `soon` is "Joining soon" and is not. One read for both of a
	manager's lists. A person who manages nobody and holds no HR role costs one read."""
	if employee:
		due, soon = _manager_rows(employee, None, user)
	else:
		me = _me(user)
		due, soon = _manager_rows(me.name, me.company) if me else ([], [])
	return due + _hr_rows(user), soon


def rows_to_draw(user, to_act_on, soon, limit):
	"""Everything Home draws in the "New joiners" card. The Leadership line and the welcome card are
	worked out here, so the bell's count (which never calls this) does not pay for them."""
	rows = list(to_act_on) + list(soon)
	rows = rows[:limit] if limit else rows
	me = _me(user)
	for extra in (_leadership_line(me), _welcome(me)):
		if extra:
			rows.append(extra)
	return rows + _undone_lines(user, me)


def _leadership_line(me):
	"""A Leadership user's "N joined this week": four facts per person, own company only. Not counted."""
	from alvoraa_portal.people_trends import ROLE

	if not me or ROLE not in frappe.get_roles():
		return None
	since = add_days(today(), -(LEAD_DAYS - 1))
	people = frappe.get_all(EMPLOYEE, filters={"company": me.company, "status": "Active",
	                                           "date_of_joining": ("between", [since, today()])},
	                        fields=["employee_name", "designation", "branch", "date_of_joining"],
	                        order_by="date_of_joining desc, employee_name asc", limit_page_length=50)
	if not people:
		return None
	counts = {}
	for p in people:
		counts[p.branch or ""] = counts.get(p.branch or "", 0) + 1
	return {"kind": "lead", "count": len(people),
	        "branches": [{"branch": b, "n": n} for b, n in sorted(counts.items(), key=lambda x: (-x[1], x[0]))],
	        "people": [{"full_name": p.employee_name, "designation": p.designation, "branch": p.branch,
	                    "agreed_joining_date": cstr(p.date_of_joining)} for p in people]}


def _undone_lines(user, me):
	"""Counsel C8b, her decision 6: Payroll AND Leadership each get one line, for 7 days, saying a Joined
	press was undone. Not counted (nothing to do), and no sign-in, mobile number or document: name, job,
	branch and the date. Payroll is the site's payroll role (or an HR scope), Leadership the people-trends
	role, each for their own company."""
	from alvoraa_portal.people_trends import ROLE

	if not me or not me.company:
		return []
	is_hr, companies, holder, roles, role = _hr_scope()
	# Payroll is the site's payroll role; with none set, the HR Managers are payroll (the same rule as the task).
	is_payroll = holder or (not role and "HR Manager" in roles)
	companies = {me.company} if ROLE in roles else (set(companies) if is_payroll else set())
	if not companies:
		return []
	rows = frappe.get_all(DOCTYPE, filters={"company": ("in", list(companies)), "erased_on": ("is", "not set"),
	                                        "undone_on": (">=", add_days(today(), -UNDO_DAYS))},
	                      fields=["name", "full_name", "designation", "branch", "undone_on"],
	                      order_by="undone_on desc", limit_page_length=20, ignore_permissions=True)
	return [{"kind": "undone", "name": r.name, "full_name": r.full_name, "designation": r.designation,
	         "branch": r.branch, "when": cstr(r.undone_on)[:10], "waiting_since": cstr(r.undone_on)[:10]}
	        for r in rows]


def _welcome(me):
	"""The joiner's welcome card: for 7 days from the first day, until they press Hide. No read of its own for the record: `_me` already holds it."""
	if not me or not me.date_of_joining:
		return None
	person = me
	age = date_diff(today(), person.date_of_joining)
	if age < 0 or age >= WELCOME_DAYS or frappe.defaults.get_user_default(HIDE_KEY):
		return None
	boss = frappe.db.get_value(EMPLOYEE, person.reports_to, "employee_name") if person.reports_to else None
	invited = frappe.db.get_value(DOCTYPE, {"employee": me.name}, "invited_by")
	contact = joiner_invite.hr_contact()
	return {"kind": "welcome", "full_name": person.first_name or me.employee_name, "by": boss,
	        "help_by": frappe.db.get_value("User", invited, "full_name") if invited else None,
	        "phone": contact.get("phone"), "email": contact.get("email"),
	        "agreed_joining_date": cstr(person.date_of_joining)}


# ── who may list or open a joiner row (189-SEC-5, her Q7) ──────────────────

def _hr_only_user(user):
	"""True for someone whose reach is HR's company scope: holds an HR role and is not a System Manager.
	Everyone else keeps exactly what the role table already gave them (the joiner's own row, say)."""
	roles = set(frappe.get_roles(user))
	return bool(roles & {"HR Manager", "HR User"}) and "System Manager" not in roles and user != "Administrator"


def row_query_conditions(user=None):
	"""List scope: an HR person lists the joiner rows of the companies they look after, and the rows they
	created themselves (a row with no company stays with whoever made it, until a System Manager sets one).
	Fails closed: HR with no company at all lists nothing."""
	from hrms.alvoraa_hr_core.access import permitted_companies

	user = user or frappe.session.user
	if not _hr_only_user(user):
		return ""
	table = "`tabAlvoraa Joiner Submission`"
	mine = f"{table}.`owner` = {frappe.db.escape(user)}"
	companies = permitted_companies(user)
	if not companies:
		return f"({mine})"
	allowed = ", ".join(frappe.db.escape(c) for c in companies)
	branches = _branches_for(user)
	if branches:
		only = ", ".join(frappe.db.escape(b) for b in branches)
		return f"(({table}.`company` in ({allowed}) and {table}.`branch` in ({only})) or {mine})"
	return f"({table}.`company` in ({allowed}) or {mine})"


def row_has_permission(doc, user=None, permission_type=None):
	"""One row opened by name or through the API gets the same rule as the list. A new row passes: the
	controller fills the company in on save. Frappe reads any falsy answer, None included, as "refused", so
	everyone the rule is not for gets True: a hook can only take permission away, never add it."""
	from hrms.alvoraa_hr_core.access import permitted_companies

	user = user or frappe.session.user
	if not _hr_only_user(user) or doc.is_new():
		return True
	if doc.get("owner") == user:
		return True
	if not (doc.get("company") and doc.company in permitted_companies(user)):
		return False
	branches = _branches_for(user)
	return not branches or doc.get("branch") in branches
