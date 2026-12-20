"""A person who has told us about themselves and is not yet an employee.

Slice 078, step 6. The controller holds three rules and nothing else; the token,
the public page and the erase job live in their own modules.

**It never becomes an Employee by itself.** No code anywhere creates an
`Employee` from one of these: HR presses Save on a form in front of them, and
**no code writes `Employee.date_of_joining`** - because a back-dated joining
date makes Frappe mark the person Absent for every day since and deleting those
rows does not help. That is a logged DTC fault, not a theory.

Slice 082 narrowed 078-SEC-12, which banned every copy in order to protect that
one date, into three rules that protect the date by name: **082-SEC-1** no code
writes a date and no date is in the prefill payload; **082-SEC-2** nothing a
joiner can reach reads, creates or writes an `Employee`, and the one prefill
endpoint is HR-only; **082-SEC-3** no `ignore_permissions` on the `Employee`
side. The six details that may cross are `COLUMN_FOR_TICK` below, plus
`full_name` into `first_name`, and nothing else (082-SEC-4). The copying lives
in `alvoraa_portal/joiner_to_employee.py`.

**Every move out of Invited or Submitted is terminal.** A link cannot be
revived, which `Alvoraa App Invite` already established for the field app.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now

LIVE = ("Invited", "Submitted")
TERMINAL = ("Made an employee", "Expired", "Cancelled")

# What the joiner is asked for - 078-PRIV-9's closed allow-list, the seven the
# design promises and not one more.
#
# **No bank account, no salary, no CTC and no statutory identifier as a typed
# field.** Where an identity number is genuinely needed it arrives as one of the
# ticked document types - a file under HR's existing verification flow rather
# than a searchable column on a table a stranger can write to.
# **ALV-495 added the second emergency contact, and this list is what ERASES
# it.** `strip_personal_fields` loops over exactly these names, so a column
# added to the form and left out here would survive an erasure we have already
# told the person happened. Anything the joiner can type belongs here.
JOINER_FIELDS = (
	"full_name",
	"mobile",
	"personal_email",
	"current_address",
	"emergency_contact_name",
	"emergency_relation",
	"emergency_phone",
	"second_emergency_contact_name",
	"second_emergency_relation",
	"second_emergency_phone",
	# Slice 189. The joiner gives these two on their own form (Surbhi, 19 Dec 2026,
	# her Q1), and the manager's "not here yet" reason is a sentence HR reads and
	# the person never sees. All three go with everything else on an erase.
	"gender",
	"date_of_birth",
	"not_here_reason",
)

# Slice 079. The six details HR ticks are named after `Employee`'s own columns -
# `people_fields.MY_PROFILE_WRITE_FIELDS`, the same six an employee may correct
# about themselves, by identity so a third list cannot appear and drift. This
# doctype's columns were named differently in 078, so the map is fixed here, in
# one place, and tested.
#
# `full_name` is deliberately NOT in it: it is HR's own entry at invite,
# pre-filled on the form, correctable by the joiner, and never made compulsory
# by a tick (AC-104).
#
# **Nine since ALV-495.** The last three are the second emergency contact, which
# Surbhi asked for on 28 November 2026. Their Employee side are Custom Fields
# made by `alvoraa_portal/second_emergency_contact.py`, not ERPNext columns, so
# a site that has not migrated since ALV-495 has no home for them - which is why
# that module runs on `after_install` as well as `after_migrate`.
#
# Adding a pair here is not enough on its own: the column must also be in
# `JOINER_FIELDS` above, or it is never erased.
COLUMN_FOR_TICK = {
	"cell_number": "mobile",
	"personal_email": "personal_email",
	"current_address": "current_address",
	"person_to_be_contacted": "emergency_contact_name",
	"relation": "emergency_relation",
	"emergency_phone_number": "emergency_phone",
	"alvoraa_second_person_to_be_contacted": "second_emergency_contact_name",
	"alvoraa_second_relation": "second_emergency_relation",
	"alvoraa_second_emergency_phone_number": "second_emergency_phone",
}


# Slice 189. Set only by `joiner_joined` (the press and its sister buttons), never by a
# form save. `read_only` is not enforced on an API save, so `_keep_the_audit_fields_ours`
# refuses it.
PRESS_FIELDS = ("joined_on", "joined_by", "not_here_on", "not_here_reason", "payroll_done_by",
                "payroll_done_on", "files_not_copied", "mistake_told_on", "password_cancelled_on", "undone_on")
# How far ahead HR may set a joining date: the longest notice period anyone can have
# (Surbhi, 19 Dec 2026).
MAX_DAYS_AHEAD = 120


class AlvoraaJoinerSubmission(Document):
	def validate(self):
		self._set_the_company()
		self._keep_the_audit_fields_ours()
		self._check_the_joining_block()
		self._refuse_a_revival()
		self._follow_the_employee()
		self._stamp_the_closing()

	def _set_the_company(self):
		"""D37, D41. The company decides which HR Managers may open this joiner's rows in the
		access log. Filled from the HR person's own company when they look after exactly
		one. A person who looks after several may leave it blank (D41): that joiner's log rows
		are then visible to a System Manager only, until someone opens the invite, sets the
		company and saves. Nothing refuses a blank company. Once set, only a System Manager
		may change it, so one company's HR cannot take over another company's joiner, and a
		person may only name a company they look after."""
		from hrms.alvoraa_hr_core import access

		companies = access.permitted_companies()
		roles = frappe.get_roles()
		if self.is_new() and not self.company and len(companies) == 1:
			self.company = companies[0]
		if not self.company or not self.has_value_changed("company"):
			return
		if "System Manager" in roles:
			return
		before = self.get_doc_before_save()
		if before and before.company:
			frappe.throw(_("The company on an invite can only be changed by a System Manager."))
		if self.company not in companies:
			frappe.throw(_("You can only choose a company you look after as HR. "
			               "Choose one of yours, or ask a System Manager."))

	def _keep_the_audit_fields_ours(self):
		"""Slice 189 (AC-23). Who pressed Joined, when, and the manager's reason are
		written by `joiner_joined` straight to the row. A save that carries a NEW
		value for one of them is refused; clearing one (an erase, a new date) is
		allowed."""
		if self.flags.get("by_joiner_joined"):
			return
		for field in PRESS_FIELDS:
			if self.get(field) and self.has_value_changed(field):
				frappe.throw(
					_("{0} is filled in by the system when the manager presses a button. "
					  "It cannot be typed here.").format(self.meta.get_label(field)),
					frappe.ValidationError)

	def _check_the_joining_block(self):
		"""Slice 189 (AC-3, AC-4, AC-5). The date and the manager, checked on the server
		whenever they change - a form, an API call or a script all come through here."""
		from frappe.utils import add_days, getdate, today

		if self.agreed_joining_date and self.has_value_changed("agreed_joining_date"):
			day = getdate(self.agreed_joining_date)
			if day < getdate(today()):
				frappe.throw(_("Pick today or a later day."), frappe.ValidationError)
			if day > getdate(add_days(today(), MAX_DAYS_AHEAD)):
				frappe.throw(
					_("The joining day can be at most {0} days from today. Pick an "
					  "earlier day.").format(MAX_DAYS_AHEAD), frappe.ValidationError)
		if self.reporting_manager and self.has_value_changed("reporting_manager"):
			who = frappe.db.get_value("Employee", self.reporting_manager,
			                          ["employee_name", "status", "company", "user_id"], as_dict=True)
			if not who or who.status != "Active" or (self.company and who.company != self.company):
				frappe.throw(
					_("The reporting manager must be an Active employee of this company. "
					  "Pick someone else."), frappe.ValidationError)
			if not who.user_id or not frappe.db.get_value("User", who.user_id, "enabled"):
				frappe.throw(
					_("{0} has no sign-in, so the Joined row cannot reach them. Pick "
					  "someone with a sign-in.").format(who.employee_name),
					frappe.ValidationError)

	def onload(self):
		"""What the form says about the login (slice 182). Computed here, at load,
		never stored. Same permission as opening the form."""
		from alvoraa_portal.joiner_login import the_state

		self.set_onload("login_state", the_state(self))
		from alvoraa_portal.joiner_joined import joining_status

		self.set_onload("joining", joining_status(self))

	def on_update(self):
		self._close_the_sign_in()

	def _close_the_sign_in(self):
		"""Slice 079, 079-SEC-5. **The one place all the endings meet.**

		Four of the five ways a joiner's access ends are a move into a terminal
		state - cancelled, expired, hired, and turned down (which HR records as
		a cancellation with that reason). Putting the closing here rather than
		at four call sites means no caller can forget it, and it happens in the
		same transaction as the status change.

		**The fifth ending is not here, and that is decision 4a:** pressing Send
		ends the FORM, not the sign-in. Somebody who finds their PAN card the
		next evening should not have to ring HR, so the account lives until its
		expiry date or until HR ends it.
		"""
		if self.status not in TERMINAL or not self.get("user"):
			return
		# Slice 182. The Employee link is the one ending that does NOT close the
		# account: the account is now the employee's login, or (when no login could
		# be made yet) is kept so HR can press Issue a new password later. Set only
		# by `joiner_login.link`; the other three endings and any Desk edit still
		# close it, exactly as before.
		if self.flags.get("keep_the_sign_in"):
			return
		before = self.get_doc_before_save()
		if before and before.status == self.status:
			return
		from alvoraa_portal.joiner_invite import end_the_sign_in

		end_the_sign_in(self, why=self.status)

	def _stamp_the_closing(self):
		"""When it stopped being live, recorded ONCE.

		The not-hired retention window runs from this and not from `modified`,
		because `modified` moves on any later edit - so ticking legal hold and
		unticking it again would restart a 180-day clock. Found by a test that
		aged a row and watched it survive.
		"""
		if self.status in TERMINAL and not self.closed_on:
			self.closed_on = now()

	def _refuse_a_revival(self):
		before = self.get_doc_before_save()
		if not before:
			return
		if before.status in TERMINAL and self.status != before.status:
			frappe.throw(
				_("This invite is already {0} and cannot be changed back.").format(
					_(before.status)),
				frappe.ValidationError)

	def _follow_the_employee(self):
		"""HR linking the personnel record is what moves it on.

		Declarative on purpose: the status follows the link rather than being set
		by whoever remembered to. HR makes the Employee, then links it.

		**Slice 082 made this reachable for the first time.** The field is
		`read_only: 1` and nothing wrote it until `joiner_to_employee.
		link_the_employee`, which checks write on this row and write on the
		target `Employee`, names the person to HR before it writes, and re-reads
		the link under a row lock so two people cannot both win. It is not a
		button that can be pressed by accident and it takes nobody else's id.

		It accepts `Invited` as well as `Submitted` because a person can be
		hired without ever sending the form back; the endpoint is narrower and
		allows only `Submitted`, since an `Invited` row holds nothing to copy.
		"""
		if self.employee and self.status in ("Invited", "Submitted"):
			self.status = "Made an employee"


def strip_personal_fields(doc):
	"""Clear every field the joiner typed, in place. Does not save.

	Shared by the erase job and by HR's Purge so there is one list, and so
	neither can forget a field the other remembers.
	"""
	for field in JOINER_FIELDS:
		doc.set(field, None)
	doc.set("bring_on_day_one", None)
	# HR's own entry, and still this person's telephone number or email - so it
	# goes with everything else. It is not in `JOINER_FIELDS` because the joiner
	# is never asked for it and it is never one of HR's ticks.
	doc.set("login_id", None)


def erase(name, why, force=False):
	"""Real deletion of what the joiner sent. Not a flag, not a soft delete.

	Counsel's 18 September 2026 policy prohibits indefinite soft deletion, so
	this clears the fields and **deletes the uploaded files, bytes included** -
	a parent that keeps its `File` rows is the obvious way to get this wrong,
	and those files are identity documents.

	**What survives is a shell with no personal data in it**: the status, who
	issued the link, the dates, and the Employee link where there is one. That
	is what answers "who invited somebody on 3 November" a year later, which
	§15 of the spec promises, and it holds nothing about the person. Said out
	loud because it is a judgement: counsel said there is no reason to hold the
	data, and this holds none of it.

	**Legal hold wins**, however old the row is, unless the caller is HR acting
	on a person's own request (`force`), which is the one case where erasing is
	the obligation rather than the risk.

	Returns True when something was erased.
	"""
	doc = frappe.get_doc("Alvoraa Joiner Submission", name)
	if doc.legal_hold and not force:
		return False
	if doc.erased_on:
		return False

	deleted = delete_the_documents(name)
	account = _delete_the_sign_in(doc)

	strip_personal_fields(doc)
	doc.erased_on = now()
	doc.erased_why = why
	# A row erased while still live (the 90-day backstop, say) is finished too. Without a close date its audit
	# rows would never reach their five-year end (counsel C9, her rule: 5 years after the record closes).
	if not doc.closed_on:
		doc.closed_on = doc.erased_on
	# `ignore_permissions` is passed to `save` below; setting the flag as well
	# was a second copy of the same decision.
	doc.flags.ignore_validate_update_after_submit = True
	# Slice 079, 079-PRIV-2. **Without this the erasure is theatre.** The doctype
	# carries `track_changes: 1`, so a save that clears a field writes the OLD
	# value into `tabVersion` - the mobile number, the home address and the
	# emergency contact we have just told somebody we deleted.
	#
	# **PASSED to `save`, not set as a flag.** `Document._save` overwrites
	# `flags.ignore_version` from its own argument
	# (`frappe/model/document.py:576`), defaulting to `frappe.in_test` - so the
	# flag version of this line worked in every test and did nothing in
	# production. `_sweep_the_history` below is what reaches the rows HR's own
	# editing wrote, which is a different job.
	doc.save(ignore_permissions=True, ignore_version=True)
	_sweep_the_history(name)
	frappe.db.commit()

	# A count and a reason. Never a name, never a number, never a file.
	frappe.logger("alvoraa").info(
		f"joiner submission erased: {name}, {deleted} file(s), "
		f"sign-in gone: {account}, reason {why}")
	return True


def delete_the_documents(name):
	"""Every uploaded file on one row, bytes included. Returns the count.

	Shared by `erase` and by the **document clock**, which deletes the files and
	nothing else (counsel's ruling 4 - an identity document goes much sooner
	than a candidate record). One function, so the two cannot drift apart and
	one of them quietly stop deleting the bytes.
	"""
	deleted = 0
	for file_name in frappe.get_all("File", filters={
		"attached_to_doctype": "Alvoraa Joiner Submission",
		"attached_to_name": name,
	}, pluck="name", ignore_permissions=True):
		try:
			frappe.delete_doc("File", file_name, force=True, ignore_permissions=True,
			                  delete_permanently=True)
			deleted += 1
		except Exception:
			# Say which row, never what was in it.
			frappe.log_error(f"Could not delete a joiner file on {name}",
			                 "Joiner retention")
	return deleted


def _sweep_the_history(name):
	"""Delete every `Version` row for this submission (079-PRIV-2 clause 3).

	**This is the clause that made both retention clocks real.** The joiner's own
	submit and this erase both pass `ignore_version`, so no new history row
	carries their values - but HR's own edits DO write history, deliberately
	(AC-96: §14 of the spec promises that "who changed this row, and to what" is
	answerable a year later), and an HR edit to the mobile number puts the
	mobile number in `tabVersion`.

	So the sweep is not belt and braces on the `ignore_version` flags. It is the
	only thing that reaches what HR's editing wrote. An audit trail of *who
	issued and closed an invite* survives in the row's own shell - `status`,
	`invited_by`, the dates, `erased_on`, `erased_why` - and holds nothing about
	the person.
	"""
	try:
		frappe.db.delete("Version", {
			"ref_doctype": "Alvoraa Joiner Submission", "docname": name,
		})
	except Exception:
		frappe.log_error(f"Could not clear the history on {name}",
		                 "Joiner retention")


def _delete_the_sign_in(doc):
	"""The joiner's `User` row, gone (079-PRIV-2 clause 4).

	`delete_permanently=True` so Frappe's own `Deleted Document` does not keep a
	JSON copy of their name - which would make the erasure a move rather than a
	deletion.

	**If a linked row makes the delete impossible, the fallback is explicit**:
	strip the name, strip the roles, disable, and record on the row that the
	account could not go. Never leave a named user row behind silently.
	"""
	name = doc.get("user")
	if not name or not frappe.db.exists("User", name):
		return "none"
	# Slice 182. **An account that is some Employee's login is that person's
	# real login, not a joiner's temporary one - touch nothing.** No delete, no
	# strip, no role removal, no disable. This one early return covers all four
	# callers of `erase`: the nightly pass, the 90-day backstop, the document
	# clock and HR's Purge button.
	#
	# The look-up sits OUTSIDE the `try` below on purpose. If it fails, the
	# error stops this row, and the account is not deleted. A guard that
	# swallowed its own error would turn "cannot tell" into "delete it".
	if frappe.db.exists("Employee", {"user_id": name}):
		return "kept"
	try:
		frappe.delete_doc("User", name, force=True, ignore_permissions=True,
		                  delete_permanently=True)
		doc.set("user", None)
		return "deleted"
	except Exception:
		try:
			frappe.db.set_value("User", name, {
				"enabled": 0, "first_name": "Erased", "full_name": "Erased",
				"mobile_no": None, "phone": None,
			}, update_modified=False)
			frappe.db.delete("Has Role", {"parent": name, "parenttype": "User"})
		except Exception:
			pass
		frappe.log_error(
			f"The sign-in on {doc.name} could not be deleted, so it was stripped "
			f"and disabled instead", "Joiner retention")
		return "stripped"
