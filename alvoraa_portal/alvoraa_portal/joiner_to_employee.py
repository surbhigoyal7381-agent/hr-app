"""HR turning a joiner's own words into their personnel record (slice 082).

Two actions, and both of them are deliberately small. (The second also copies
the joiner's photograph to the new employee, once - see `link_the_employee`.)

**The prefill reads. It never writes.** It hands HR the nine details and the name
the person typed, and HR's own Save on a form they are looking at is the only
thing that creates an `Employee`. There is no endpoint here that creates one.

**No date of any kind is in the payload (082-SEC-1).** Not the joining date, not
the date of birth, not a default and not a null placeholder. `date_of_joining`
is `reqd: 1` on `Employee` (read in `erpnext/.../employee.json`), so Frappe's own
mandatory check refuses a save without one, and the date HR types is the date HR
chose. The reason is a logged DTC fault, not a theory: a back-dated joining date
makes Frappe mark the person Absent for every day since, and deleting those rows
does not help.

**The field map lives in one place and is inverted here at runtime** -
`COLUMN_FOR_TICK` in the controller, which is also what HR's ticks are named
after. A second copy of that map, in this file or in the browser, would be two
lists that drift.

## What is deliberately NOT here

* **The document move.** The documents the joiner uploaded stay on the invite.
  The one exception is the photograph, which is COPIED, not moved, and is a
  staff picture rather than an identity document (Surbhi, 6 Dec 2026). Moving
  them onto `Employee` puts an identity document behind the parent `Employee`'s
  read permission, which is a disclosure question nobody has counted yet
  (082-PRIV-1) and a retention question counsel has not answered in writing
  (082-PRIV-2). Out of scope on Surbhi's word, 4 November 2026.
* **Any `ignore_permissions`.** 082-SEC-3. Both endpoints run with the caller's
  own rights and refuse loudly when those rights are not enough.
* **An undo.** *Made an employee* is terminal (`_refuse_a_revival`), which is why
  the link step names the person before it writes anything.
"""

import sys

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, date_diff, formatdate, getdate, nowdate, today

from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	COLUMN_FOR_TICK,
)
from alvoraa_portal.field_app_limits import HR_KEY, _limited

DOCTYPE = "Alvoraa Joiner Submission"
EMPLOYEE = "Employee"

# The only state a submission can be turned into an employee from. The
# controller's `_follow_the_employee` would also accept `Invited`; this is
# narrower on purpose, because an `Invited` row holds nothing to copy.
READY = "Submitted"


def _the_submission(submission: str | None, ptype: str) -> Document:
	"""One joiner's row, with the caller's own rights checked on THAT row.

	`check_permission` goes through `frappe.permissions.has_permission` with the
	document, so a User Permission narrowing the caller applies. A role check
	alone would not.
	"""
	if not submission or not isinstance(submission, str):
		frappe.throw(_("No joiner record was named."), frappe.ValidationError)
	# **The doctype right first, before the row is looked for at all.** Otherwise
	# "there is no joiner record called X" is an existence oracle: a caller with
	# no business here would learn which references exist from the difference
	# between that message and a refusal. 078's own lesson, in its own words -
	# an error naming something somebody guessed at tells them it is there.
	frappe.has_permission(DOCTYPE, ptype, throw=True)
	if not frappe.db.exists(DOCTYPE, submission):
		# Past that door the caller is HR, and a wrong reference is a typing
		# mistake they must be told about plainly.
		frappe.throw(_("There is no joiner record called {0}.").format(submission),
		             frappe.DoesNotExistError)
	doc = frappe.get_doc(DOCTYPE, submission)
	# Again, now with the document, so a User Permission narrowing the caller to
	# some rows and not others applies.
	doc.check_permission(ptype)
	return doc


def _must_be_ready(state, name: str) -> None:
	"""Refuse every state this cannot be done from, naming the state.

	`state` carries `erased_on`, `employee` and `status`. The read-only prefill
	passes the loaded document; **the link passes three values read from the
	database under a row lock**, so a second HR user pressing at the same moment
	is refused rather than overwriting, and an erase landing in the same instant
	cannot be worked on as if it had not happened.
	"""
	if state.erased_on:
		frappe.throw(
			_("The details on {0} were erased, so there is nothing to copy. "
			  "Ask the person again.").format(name),
			frappe.ValidationError)
	if state.employee:
		frappe.throw(
			_("{0} is already the employee record for this person. A joiner "
			  "record can only be linked once.").format(state.employee),
			frappe.ValidationError)
	if state.status != READY:
		frappe.throw(
			_("This invite is {0}. Only an invite the person has sent back can "
			  "be made into an employee record.").format(_(state.status)),
			frappe.ValidationError)


def _leave_it_to_the_manager(doc):
	"""Slice 189 (SEC-4, AC-26). While the reporting manager can still press Joined for this
	person, HR does not make the record by hand: two people making one Employee is how a
	person gets two. Once the manager cannot (Left, no sign-in, another company) or has
	already pressed, this does nothing and HR's form works as it always did."""
	from alvoraa_portal import joiner_joined

	joiner_joined.refuse_while_the_manager_can_press(doc)


def types_to_copy():
	"""The document types whose files are copied onto the employee: the ones the joiner was
	asked for, plus HR's own three (slice 189). Each name once."""
	from alvoraa_portal import joiner_joined, joiner_public

	asked = [t["name"] for t in joiner_public._document_types()]
	return list(dict.fromkeys([*asked, *joiner_joined.HR_FILE_TYPES]))


@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def details_for_a_new_employee(submission: str | None = None) -> dict[str, str | None]:
	"""The ten values that go on a new, unsaved `Employee` form. Nothing else.

	**POST, so the rate limit is real.** `field_app_limits._limited` runs
	Frappe's own limiter with `methods=["POST"]`, so a GET would skip it
	entirely. The call is still read-only: it inserts nothing and saves nothing.

	**Two doors before a single field is returned (082-SEC-2):** `create` on
	`Employee`, because somebody who cannot make an employee record has no
	reason to read a candidate's address; and `read` on **this** submission row,
	with the document passed so User Permissions apply.

	The returned keys are exactly `COLUMN_FOR_TICK`'s keys plus `first_name`:
	ten (`first_name` plus nine), always, even where the joiner left one blank - a key that appears
	and disappears would make the browser's behaviour depend on the data.
	"""
	# `create` first: it needs no row, so a caller with no business here is
	# refused before anybody's details are read off the disk.
	frappe.has_permission(EMPLOYEE, "create", throw=True)
	doc = _the_submission(submission, "read")
	_must_be_ready(doc, doc.name)
	_leave_it_to_the_manager(doc)

	# `full_name` goes whole into `first_name`, exactly as Frappe HR's own
	# `make_employee` maps `employee_name` (`employee_onboarding.py:110`). We do
	# not split a name in code: splitting a name is a guess, and HR can split it
	# on the form in front of them.
	out: dict[str, str | None] = {"first_name": doc.get("full_name")}
	# Slice 182. The ONE date in the payload: today, so the form opens with the
	# date of joining set. Without it HR has to type one, and a typo is a
	# back-dated joining date, which marks the person Absent for every day since.
	# HR changes it if the first working day is another day. It is the site's own
	# today, never a date the joiner typed, so no joiner-supplied date crosses.
	out["date_of_joining"] = today()
	for employee_column, our_column in COLUMN_FOR_TICK.items():
		out[employee_column] = doc.get(our_column)
	return out


@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def what_will_be_copied(submission: str | None = None,
                        employee: str | None = None) -> dict[str, object]:
	"""The confirm dialog's read: WHO HR is about to link and WHICH files will be
	copied to them (slice 100, AC-10). It writes nothing and returns no file
	address, no bytes and no file name: only the person's own name, designation,
	branch and joining date from the Employee row, and the document types held.

	The same rights as the link itself: write on the invite and on that Employee."""
	if not employee or not isinstance(employee, str):
		frappe.throw(_("Pick the employee record this person became."), frappe.ValidationError)
	doc = _the_submission(submission, "write")
	if not frappe.db.exists(EMPLOYEE, employee):
		frappe.throw(_("There is no employee record called {0}.").format(employee), frappe.DoesNotExistError)
	person = frappe.get_doc(EMPLOYEE, employee)
	person.check_permission("write")
	from alvoraa_portal import joiner_public

	asked = types_to_copy()
	files = joiner_public._all_files(doc.name)
	held = [t for t in asked
	        if any(joiner_public._is_the_file_for(f.file_name, doc.name, t) for f in files)]
	return {
		"employee_name": person.employee_name,
		"designation": person.designation or "",
		"branch": person.branch or "",
		"date_of_joining": str(person.date_of_joining or ""),
		"documents": held,
	}


@frappe.whitelist(methods=["POST"])
@_limited(HR_KEY, "user", limit=30)
def link_the_employee(submission: str | None = None,
                      employee: str | None = None) -> dict[str, object]:
	"""Record which `Employee` this joiner became. **The step that did not exist.**

	`Alvoraa Joiner Submission.employee` is `read_only: 1` and nothing in the
	product wrote it, so *Made an employee* was unreachable. Writing it here is
	what moves the status on (`_follow_the_employee`). Since slice 182 it also turns
	the joiner's sign-in into the employee's login (`joiner_login.link`); the other
	three endings (cancelled, expired, turned down) still close it
	(`_close_the_sign_in`, 079-SEC-5).

	**Why an endpoint rather than making the field editable.** A plain editable
	Link loses the one guard that matters: HR is shown the name of the person
	they are about to merge into before anything is written (082-SEC-6). Linking
	the wrong Employee is the worst outcome in this slice and it cannot be
	undone - *Made an employee* is terminal.

	**The link is re-read from the database under a row lock** (`for_update`),
	not taken from the form the browser loaded. Two HR users pressing at the
	same moment would both have seen it empty; the second one blocks here, reads
	what the first wrote, and is refused by name.

	**This function commits nothing of its own**, so a failure before or during
	the save leaves the row exactly as it was - no link, no status change - and
	the status therefore never becomes *Made an employee*, so the nightly erase
	never picks the row up. That is FR-ORDER, safe by construction.

	**Said exactly:** the whole link is one transaction, and the ONLY commit is
	the one inside `clear_sessions`, the very last step of `joiner_login.link`.
	Nothing earlier commits (a test counts them), so a failure before that leaves
	the Employee, the account, the password and the status exactly as they were.

	**It copies one photograph, and moves nothing.** See the module docstring.
	The copy is a new private `File` on the Employee, so the joiner's own file
	keeps its own clock (45 days) and the staff picture lives as long as the
	employee does. It never overwrites a picture the employee already has, and
	a failure to copy never stops the link: a photograph must not block a hire.
	"""
	if not employee or not isinstance(employee, str):
		frappe.throw(_("Pick the employee record this person became."),
		             frappe.ValidationError)
	doc = _the_submission(submission, "write")

	if not frappe.db.exists(EMPLOYEE, employee):
		frappe.throw(_("There is no employee record called {0}.").format(employee),
		             frappe.DoesNotExistError)
	person = frappe.get_doc(EMPLOYEE, employee)
	# Write, not read: this is the record the joiner's details have just been
	# saved onto, and the caller is claiming it. An HR login narrowed to another
	# company by a User Permission is refused here.
	person.check_permission("write")

	# One query, a row lock, and all three conditions read fresh - not taken
	# from the form the browser loaded minutes ago.
	_must_be_ready(frappe.db.get_value(DOCTYPE, doc.name,
	                                   ["employee", "status", "erased_on"],
	                                   as_dict=True, for_update=True), doc.name)
	_leave_it_to_the_manager(doc)

	# Counted BEFORE the save, because the save closes the sign-in and stamps
	# the row, and the counts are what HR is told.
	details = sum(1 for column in COLUMN_FOR_TICK.values() if doc.get(column))
	documents = frappe.db.count("File", {"attached_to_doctype": DOCTYPE,
	                                     "attached_to_name": doc.name})

	# BEFORE the save, because the save closes the sign-in and commits inside
	# `on_update`: done first, the picture and the link land in that one commit,
	# and if the save raises, nothing is committed.
	photograph = _copy_the_photograph(doc, person)
	copied = _copy_the_documents(doc, person)

	# Slice 182. Link, make the employee's login, write the audit row, end the old
	# sessions. One transaction; the session clear at the very end is the only
	# commit. If no login can be made now the link still completes and `login`
	# says why in words.
	from alvoraa_portal import joiner_login

	password_login = joiner_login.link(doc, employee)

	from alvoraa_portal.joiner_housekeeping import _days
	days = _days("alvoraa_joiner_document_days", 45)

	# A reference, a count and an outcome. Never a name, never a field value,
	# never a file name.
	frappe.logger("alvoraa").info(
		f"joiner linked to an employee: {doc.name} by {frappe.session.user}, "
		f"{details} detail(s), {documents} document(s) left on the invite, "
		f"documents: {copied['copied']} copied, {copied['already']} already there, {copied['failed']} failed")

	return {
		"employee": employee,
		# HR asked for this person by name on the confirmation; echoing it back
		# is how they can see the link landed on the one they named.
		"employee_name": person.employee_name,
		"details": details,
		# The joiner's photograph is the one thing that is copied, so it is not
		# counted among the documents left behind.
		# The documents are now COPIED to the employee (slice 100). The invite
		# keeps its own files for its own 45 days. This is the old number, so
		# the 25 existing callers keep their key.
		"documents_left_behind": documents - (photograph == "copied"),
		"documents_copied": copied["copied"],
		"documents_not_copied": copied["failed"],
		# Which types could not be copied, so HR is told which one to add by
		# hand (AC-14). Names of document types only.
		"documents_not_copied_types": copied["failed_types"],
		# AC-14 / AC-15: the date the invite's copies go, from the same
		# function the nightly job uses. Empty under a legal hold, which the
		# job skips.
		"legal_hold": bool(doc.legal_hold),
		"delete_on": "" if doc.legal_hold else formatdate(add_days(nowdate(), days)),
		"invite_older_than_document_days": date_diff(nowdate(), getdate(doc.creation)) > days,
		"document_days": days,
		# "copied", "none_held", "already_has_one" or "could_not_copy". Said on
		# the confirmation.
		"photograph": photograph,
		"login": password_login,
	}


def _copy_the_documents(doc, person, only=None) -> dict[str, object]:
	"""Copy each document the joiner sent onto the new employee (slice 100).

	One private file per document, owned by Administrator and attached to
	nothing, so only the portal's own readers can open it (see
	`employee_documents.store_a_copy`). The checklist row, if there is one, is
	set to Received; never Verified, because a person has not looked at it.

	A savepoint per file: one that fails is counted and the rest go on. **No
	cleanup after a failure** (OPS-46): a rollback leaves any bytes written, and
	deleting by path could remove the invite's own bytes when the two rows share
	one address. The link never fails because a document did.

	The source is read by its File NAME, undecoded (`encodings=[]`), never by
	address: two rows can share an address."""
	from alvoraa_portal import joiner_public
	from hrms.alvoraa_employee_documents import employee_documents as ed

	out = {"copied": 0, "already": 0, "failed": 0, "failed_types": []}
	try:
		# Slice 189: `only` is HR's "Try again" for the types that did not copy.
		asked = [t for t in types_to_copy() if only is None or t in only]
		files = joiner_public._all_files(doc.name)
	except Exception:
		frappe.log_error(title="Joiner documents", message=f"Could not list the joiner documents for {doc.name}")
		return out
	for type_name in asked:
		held = [f for f in files if joiner_public._is_the_file_for(f.file_name, doc.name, type_name)]
		if not held:
			continue
		latest = max(held, key=lambda f: f.creation)
		point = f"empdoc_{out['copied'] + out['already'] + out['failed']}"
		frappe.db.savepoint(point)
		try:
			source = frappe.get_doc("File", latest.name)
			blob = source.get_content(encodings=[])
			if not blob:
				raise ValueError("empty")
			if not ed.copy_has_a_place(person.name, type_name):
				# Already Received or Verified: store nothing. A file made here would be held by no row
				# and would keep the invite's bytes alive after its delete.
				out["already"] += 1
				continue
			ext = (latest.file_name or "").rsplit(".", 1)[-1]
			new = ed.store_a_copy(blob, f"{type_name}.{ext}", person.name)
			url = frappe.db.get_value("File", new, "file_url")
			if ed.record_received_copy(person.name, type_name, url):
				out["copied"] += 1
			else:
				out["already"] += 1
		except Exception:
			frappe.db.rollback(save_point=point)
			out["failed"] += 1
			out["failed_types"].append(type_name)
			# The row and the kind of failure. Never the traceback: Frappe's carries
			# local variables, and one of them is the document's bytes.
			frappe.log_error(title="Joiner documents",
			                 message=f"Could not copy a joiner document for {doc.name}, type {type_name}: {sys.exc_info()[0].__name__}")
	if out["copied"]:
		ed.refresh_summary(person.name)
	return out


def _copy_the_photograph(doc, person) -> str:
	"""Give the new employee the joiner's photograph as their staff picture.

	All four steps `employee_photo.upload_my_photo` takes, in its order: the
	new file, `Employee.image`, the login's `user_image`, the 48 px copy.
	Writing three of the four is the bug: `Employee.update_user()` would then
	raise on the next Desk save (`employee_photo._keep_the_login_in_step`).

	The bytes are read undecoded and stored as they are: the joiner's photograph
	already went through `employee_photo._reencode` at 512 px with its metadata
	stripped, so no image processing is added here.

	**"Copy" means a new `File` row, not new bytes.** The Employee gets its own
	row, owned by the Employee. Frappe's content-hash check (`file.py`
	`save_file`) may point that row at the same file on disk as the joiner's, so
	`Employee.image` can equal the joiner's own `file_url`. That is safe because
	`File._delete_file_on_disk` keeps the bytes while another row shares the
	hash, and the joiner's purge goes through `frappe.delete_doc`, so the staff
	picture outlives the joiner's file (AC-145).

	`ignore_permissions` appears only inside `employee_photo._store`, on the new
	File, after the caller's `write` on this Employee was checked. Never on the
	Employee.
	"""
	from alvoraa_portal import employee_photo, joiner_public

	try:
		if person.get(employee_photo.IMAGE_FIELD):
			return "already_has_one"
		asked = [t["name"] for t in joiner_public._document_types()]
		held = [f for f in joiner_public._all_files(doc.name)
		        if joiner_public._is_the_photo(f.file_name, doc.name, asked)]
		if not held:
			return "none_held"
		latest = max(held, key=lambda f: f.creation)
		blob = employee_photo._raw_bytes(latest.file_url)
		url = employee_photo._store(person.name, employee_photo.IMAGE_FIELD, blob, "photo")
		frappe.db.set_value(EMPLOYEE, person.name, employee_photo.IMAGE_FIELD, url)
		employee_photo._keep_the_login_in_step(person.name, url)
		employee_photo.derive_thumbnail(person.name, url)
		return "copied"
	except Exception:
		# The document names the employee and the row, never the picture.
		frappe.log_error(f"Could not copy the joiner photograph for {doc.name}",
		                 "Joiner photograph")
		return "could_not_copy"
