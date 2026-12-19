"""The employee document checklist.

Every Employee carries a table of the documents HR expects from them, one row
per Employee Document Type that applies to their grade. A row moves from
Pending to Received when a file is attached, to Verified when someone with a
verifier role signs it off, and to Expired when its expiry date passes. The
counts are kept on the Employee and mirrored onto the Employee Onboarding.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, cstr, getdate, today

from hrms.alvoraa_hr_core import access
from hrms.alvoraa_hr_core.features import feature_enabled

FEATURE = "employee_documents"
STATUSES = ("Pending", "Received", "Verified", "Rejected", "Expired")
OPEN_STATUSES = ("Pending", "Rejected", "Expired")

# Slice 100. The one role set that may open, remove or delete a copy. Everyone
# else, the employee included, is refused (AC-25).
HR_ROLES = ("System Manager", "HR Manager")
# A copy of a joiner's or an employee's document is stored under this name.
# The sweeps in expense_evidence.py only touch bill-, dayfix- and register-.
COPY_PREFIX = "empdoc-"
# Files of these doctypes are proof for a decision (slice 081, 103).
DECIDED_PROOF_PARENTS = ("Attendance Request", "Expense Claim")


def employee_can_act(employee_status, row_status, collect_from):
	"""The ONE rule for whether an employee may send or replace a document
	(slice 100, D12). A Received or Verified document is locked: only HR can
	reopen it. A person who has left, or a document HR collects, is never
	open to the employee."""
	return (
		employee_status == "Active"
		and collect_from == "Employee"
		and row_status in OPEN_STATUSES
	)


def store_a_copy(content, file_name, employee):
	"""Store `content` as a private file that hangs off nothing, and return the
	new File's name.

	Not attached to the Employee on purpose: a file attached to a document is
	readable by whoever can read that document, which is every manager. An
	unattached private file is readable by its owner only, so the owner is set
	to Administrator and the portal's own readers are the only door.

	The owner is set AFTER the insert. Frappe overwrites `owner` with the
	logged-in user on every insert (`document.py` set_user_and_timestamp).
	`content=` makes Frappe hash the bytes and either reuse the address of an
	identical file or write its own, so the copy always holds a hash and the
	bytes outlive the joiner's own 45-day delete.
	"""
	f = frappe.get_doc(
		{
			"doctype": "File",
			"file_name": f"{COPY_PREFIX}{employee}-{file_name}",
			"is_private": 1,
			"content": content,
		}
	)
	f.insert(ignore_permissions=True)
	frappe.db.set_value("File", f.name, "owner", "Administrator", update_modified=False)
	# Slice 189 (OPS-38): the Joined press listens, so the bytes of a press that rolls back can be removed.
	listening = frappe.flags.get("alvoraa_copies_made")
	if listening is not None:
		listening.append(f.file_url)
	return f.name


def _copy_rows(employee, type_name):
	"""The employee's checklist rows, and the ones of this type."""
	rows = frappe.get_all(
		"Employee Document",
		filters={"parent": employee, "parenttype": "Employee"},
		fields=["name", "document_type", "status"],
		ignore_permissions=True,  # a child table's own permission is False for everyone
	)
	return rows, [r for r in rows if r.document_type == type_name]


def copy_has_a_place(employee, type_name):
	"""Would `record_received_copy` write a copy of this type? Ask this BEFORE `store_a_copy`: a file
	stored for a row that is already Received or Verified is held by nothing, and it shares the invite
	file's bytes, so the invite's own delete would not free them."""
	_, mine = _copy_rows(employee, type_name)
	return not mine or any(r.status in OPEN_STATUSES for r in mine)


def record_received_copy(employee, type_name, url):
	"""Put a copied file on the employee's checklist as Received (never Verified).

	An open row of that type is filled; a type not on the checklist gets a new row.
	A row already Received or Verified is left alone, and the call returns False ("already there");
	it returns True when it wrote the copy onto a row. `db_insert`, not `insert`:
	an insert runs Frappe's hook that ATTACHES a private file named in an Attach
	field to the document, which would put the copy back in front of every manager.
	The caller has already been checked for write on this Employee."""
	rows, mine = _copy_rows(employee, type_name)
	stamp = {"attachment": url, "status": "Received", "received_on": today(), "received_by": frappe.session.user}
	if any(r.status in OPEN_STATUSES for r in mine):
		row = next(r for r in mine if r.status in OPEN_STATUSES)
		frappe.db.set_value("Employee Document", row.name, stamp)
		return True
	elif not mine:
		extra = frappe.get_doc({"doctype": "Employee Document", "parent": employee, "parenttype": "Employee",
		                        "parentfield": "employee_documents", "document_type": type_name, **stamp})
		extra.set_user_and_timestamp()
		extra.name = frappe.generate_hash(length=10)
		extra.idx = len(rows) + 1
		extra.db_insert()
		return True
	return False


def _on_opening_advance(doc):
	return bool(doc.get("attached_to_doctype") == "Employee Advance" and doc.get("attached_to_name")
		and frappe.get_meta("Employee Advance").has_field("alvoraa_opening")
		and frappe.db.get_value("Employee Advance", doc.get("attached_to_name"), "alvoraa_opening"))


def refuse_attach_to_opening_advance(doc, method=None):
	"""File validate (slice 176, M4). `add_attachments` and `save_url` insert with ignore_permissions, so the
	has_permission hook above never runs for them. Validate runs either way."""
	if _on_opening_advance(doc):
		frappe.throw(_("A file cannot be attached to a loan that started before Alvora. The signed slip is added with Confirm signed slip."),
			frappe.PermissionError)


def file_has_permission(doc, ptype=None, user=None, **kwargs):
	"""`File` has_permission hook. It can only REFUSE, and only delete, write or create.

	Frappe treats a hook that returns nothing as a refusal
	(`permissions.py` has_controller_permissions), so every path ends in an
	explicit `return True`. Delete is refused for anyone outside HR when the file
	is a document copy or is the attachment of an Employee Document row. This is
	what stops an employee deleting a file she herself uploaded on her own
	record, because the standard rule lets the owner (and the writer of the
	parent) delete."""
	if ptype not in ("delete", "write", "create"):
		return True
	user = user or frappe.session.user
	# Slice 176 (SEC-7), BEFORE the HR early return below: HR Manager is in HR_ROLES, so after it this would never stop the
	# people it is meant for. The signed slip of an old loan is stored by the server as a File with no parent, and opened
	# only through `open_slip_scan`. A file attached to an old loan from the form's sidebar would be readable by the borrower. A write that moves an uploaded file onto an old loan
	# (REST, in two steps) is refused the same way.
	if ptype in ("create", "write") and _on_opening_advance(doc):
		return False
	if user == "Administrator" or set(frappe.get_roles(user)) & set(HR_ROLES):
		return True
	# ALV-636/641: once a request or claim is submitted its proof stays. The owner of the file may
	# otherwise delete it, move it to another parent, or add a newer file that the portal then shows.
	# A new file names its parent itself. For delete and write read the STORED row: a write arrives
	# with the new parent already on `doc`, and a person moving the file would name one that is not
	# submitted.
	if ptype == "create":
		parent = (doc.get("attached_to_doctype"), doc.get("attached_to_name"))
	else:
		parent = frappe.db.get_value("File", doc.get("name"), ["attached_to_doctype", "attached_to_name"])
	if parent and parent[0] in DECIDED_PROOF_PARENTS and parent[1] and frappe.db.get_value(
			parent[0], parent[1], "docstatus") == 1:
		return False
	if ptype != "delete":
		return True
	name = doc.get("file_name") or ""
	if name.startswith(COPY_PREFIX):
		return False
	url = doc.get("file_url")
	if url and frappe.db.exists(
		"Employee Document", {"attachment": url, "parenttype": "Employee"}
	):
		return False
	return True


def applicable_types(grade=None, designation=None):
	"""Document types that apply to an employee of this grade or designation.
	A type with no grades and no designations applies to everyone."""
	# Slice 189: an HR-only type (CV, offer letter) is not a checklist row every employee gets.
	# It appears on one person's record only when HR's file is copied there.
	types = frappe.get_all(
		"Employee Document Type",
		filters={"hr_only": 0},
		fields=["name", "mandatory_for_joining", "has_expiry"],
		order_by="category, name",
	)
	grades, designations = {}, {}
	for row in frappe.get_all("Employee Document Type Grade", fields=["parent", "employee_grade"]):
		grades.setdefault(row.parent, set()).add(row.employee_grade)
	for row in frappe.get_all("Employee Document Type Designation", fields=["parent", "designation"]):
		designations.setdefault(row.parent, set()).add(row.designation)
	out = []
	for t in types:
		if t.name not in grades and t.name not in designations:
			out.append(t)
		elif (grade and grade in grades.get(t.name, ())) or (designation and designation in designations.get(t.name, ())):
			out.append(t)
	return out


# ── Employee hooks ──────────────────────────────────────────────────────────
def fill_checklist(doc, method=None):
	"""Employee after_insert: one Pending row per applicable document type."""
	if not feature_enabled(FEATURE) or doc.get("employee_documents"):
		return
	for t in applicable_types(doc.get("grade"), doc.get("designation")):
		row = doc.append("employee_documents", {"document_type": t.name, "status": "Pending"})
		row.db_insert()
	if doc.get("employee_documents"):
		doc.documents_summary = summary_text(doc.employee_documents)
		doc.db_set("documents_summary", doc.documents_summary, update_modified=False)


@frappe.whitelist()
def backfill_checklists(employees=None):
	"""Give every active employee the rows they are missing. For a tenant that
	switches the feature on with staff already on the books, and for a new
	document type added later. Returns how many employees gained rows."""
	if frappe.session.user != "Administrator" and not (
		{"HR Manager", "System Manager"} & set(frappe.get_roles())
	):
		frappe.throw(_("Only HR Managers can fill document checklists."), frappe.PermissionError)
	if isinstance(employees, str):
		employees = frappe.parse_json(employees)
	filters = {"status": "Active"}
	if employees:
		filters["name"] = ["in", list(employees)]
	have = {}
	for r in frappe.get_all("Employee Document", filters={"parenttype": "Employee"}, fields=["parent", "document_type"]):
		have.setdefault(r.parent, set()).add(r.document_type)
	touched = 0
	for emp in frappe.get_all("Employee", filters=filters, fields=["name", "grade", "designation"]):
		missing = [t for t in applicable_types(emp.grade, emp.designation) if t.name not in have.get(emp.name, ())]
		if not missing:
			continue
		doc = frappe.get_doc("Employee", emp.name)
		for t in missing:
			doc.append("employee_documents", {"document_type": t.name, "status": "Pending"}).db_insert()
		refresh_summary(emp.name)
		touched += 1
	return touched


def validate_documents(doc, method=None):
	"""Employee validate: keep the row statuses honest and the summary current."""
	rows = doc.get("employee_documents") or []
	if not rows:
		if doc.get("documents_summary"):
			doc.documents_summary = ""
		return
	before = {}
	if not doc.is_new():
		old = doc.get_doc_before_save()
		if old:
			before = {r.name: r for r in (old.get("employee_documents") or [])}
	user = frappe.session.user
	for row in rows:
		old_row = before.get(row.name)
		if row.attachment and row.status == "Pending":
			row.status = "Received"
		if row.status == "Received" and not row.received_on:
			row.received_on = today()
			row.received_by = user
		if row.status == "Verified":
			if not old_row or old_row.status != "Verified":
				check_can_verify(row.document_type)
				row.verified_on = today()
				row.verified_by = user
		elif row.status != "Expired":
			# An Expired row keeps who verified it and when, so a renewal can
			# be told apart from a document nobody ever checked.
			row.verified_on = None
			row.verified_by = None
		# ALV-642, the same two locks as the daily job: a date must be there, and
		# the type must say this document expires at all.
		if (
			row.expiry_date
			and getdate(row.expiry_date) < getdate(today())
			and row.status in ("Received", "Verified")
			and type_expires(row.document_type)
		):
			row.status = "Expired"
	doc.documents_summary = summary_text(rows)


def type_expires(type_name):
	"""ALV-642 lock 1. True only when this document type has expiry switched on.
	A type that does not expire can never put a row into Expired, whatever date
	the row carries. Cached for the request, so a 500-row table is one read."""
	if not type_name:
		return False
	return bool(cint(frappe.get_cached_value("Employee Document Type", type_name, "has_expiry")))


def sync_onboarding_summary(doc, method=None):
	"""Employee on_update: mirror the counts onto the onboarding record."""
	if not doc.get("employee_documents") and not doc.get("documents_summary"):
		return
	for name in frappe.get_all(
		"Employee Onboarding", filters={"employee": doc.name, "docstatus": ["!=", 2]}, pluck="name"
	):
		frappe.db.set_value(
			"Employee Onboarding", name, "documents_summary", doc.get("documents_summary") or "", update_modified=False
		)


def check_can_verify(document_type):
	roles = frappe.get_all("Employee Document Verifier Role", filters={"parent": document_type}, pluck="role")
	if not roles or frappe.session.user == "Administrator":
		return
	if not set(roles) & set(frappe.get_roles()):
		frappe.throw(
			_("Only {0} can mark {1} as Verified.").format(", ".join(roles), document_type),
			frappe.PermissionError,
		)


def summary_text(rows):
	counts = {}
	for r in rows:
		counts[r.status] = counts.get(r.status, 0) + 1
	parts = [f"{counts[s]} {s.lower()}" for s in STATUSES if counts.get(s)]
	return " · ".join(parts)


def refresh_summary(employee):
	rows = frappe.get_all("Employee Document", filters={"parent": employee, "parenttype": "Employee"}, fields=["status"])
	text = summary_text(rows)
	frappe.db.set_value("Employee", employee, "documents_summary", text, update_modified=False)
	for name in frappe.get_all("Employee Onboarding", filters={"employee": employee, "docstatus": ["!=", 2]}, pluck="name"):
		frappe.db.set_value("Employee Onboarding", name, "documents_summary", text, update_modified=False)
	return text


# ── Portal helpers ──────────────────────────────────────────────────────────
def attach_document(row_name, file_url, employee, user=None, previous=None):
	"""Set the file on one of the employee's own rows and mark it Received.
	Only an open row (Pending, Rejected or Expired) of an active employee, for a
	document collected from the employee, can be filled this way (slice 100, D12).
	`previous` is the earlier copy being replaced, if any: it is kept for HR."""
	row = frappe.get_doc("Employee Document", row_name)
	if row.parenttype != "Employee" or row.parent != employee:
		frappe.throw(_("That document row does not belong to you."), frappe.PermissionError)
	collect_from = frappe.db.get_value("Employee Document Type", row.document_type, "collect_from")
	if collect_from != "Employee":
		frappe.throw(_("{0} is collected by {1}, not uploaded by the employee.").format(row.document_type, collect_from))
	if not employee_can_act(frappe.db.get_value("Employee", employee, "status"), row.status, collect_from):
		frappe.throw(
			_("{0} cannot be changed here now. Ask HR to reopen it if it needs to be replaced.").format(row.document_type),
			frappe.PermissionError,
		)
	if previous:
		import json

		# Who verified the earlier copy and when is read BEFORE it is cleared below (PRIV-8).
		kept = json.loads(row.earlier_copies or "[]")
		kept.append({**previous, "verified_on": str(row.verified_on or ""), "verified_by": row.verified_by or ""})
		row.earlier_copies = json.dumps(kept)
	row.attachment = file_url
	row.received_on = today()
	row.received_by = user or frappe.session.user
	row.status = "Received"
	row.verified_on = None
	row.verified_by = None
	# A renewal must not be flipped straight back to Expired by the 03:00 job.
	if row.expiry_date and getdate(row.expiry_date) < getdate(today()):
		row.expiry_date = None
	row.db_update()
	refresh_summary(employee)
	return row


def employees_missing_mandatory(branch=None):
	"""Active employees who need attention: a mandatory document not yet
	Verified, or any document that has Expired. Returns one entry per employee
	with the rows behind it."""
	mandatory = frappe.get_all("Employee Document Type", filters={"mandatory_for_joining": 1}, pluck="name")
	rows = frappe.get_all(
		"Employee Document",
		filters={"parenttype": "Employee", "status": ["!=", "Verified"]},
		fields=["parent", "document_type", "status", "expiry_date"],
	)
	rows = [r for r in rows if r.document_type in mandatory or r.status == "Expired"]
	if not rows:
		return []
	filters = {"name": ["in", list({r.parent for r in rows})], "status": "Active"}
	if branch:
		filters["branch"] = branch
	employees = {
		e.name: e
		for e in frappe.get_all(
			"Employee", filters=filters, fields=["name", "employee_name", "branch", "designation", "date_of_joining"]
		)
	}
	out = {}
	for r in rows:
		emp = employees.get(r.parent)
		if not emp:
			continue
		entry = out.setdefault(
			r.parent,
			{
				"employee": emp.name,
				"employee_name": emp.employee_name,
				"branch": emp.branch or "",
				"designation": emp.designation or "",
				"date_of_joining": str(emp.date_of_joining) if emp.date_of_joining else "",
				"missing": [],
			},
		)
		entry["missing"].append({"document_type": r.document_type, "status": r.status})
	return sorted(out.values(), key=lambda e: (e["branch"], e["employee_name"]))


# ── Daily job ───────────────────────────────────────────────────────────────
def expire_documents():
	"""Move rows past their expiry date to Expired and send the reminders that
	fall due today (reminder_days_before_expiry on the document type)."""
	if not feature_enabled(FEATURE):
		return
	today_ = getdate(today())
	# ALV-642. Two locks, because on 10 Dec 2026 this job moved 1,166 of DTC's
	# rows to Expired when not one of them carried an expiry date and not one of
	# their document types had expiry switched on. The date filter below did not
	# hold on its own, so neither lock trusts it alone.
	#
	#   Lock 1 - the document type decides. A row whose type has expiry switched
	#            off can never expire, whatever its own date says.
	#   Lock 2 - an empty date means "no expiry was ever recorded". It never
	#            means "expired long ago". It is re-checked in Python below, on
	#            the row the database actually returned.
	expiring_types = frappe.get_all("Employee Document Type", filters={"has_expiry": 1}, pluck="name")
	candidates = (
		frappe.get_all(
			"Employee Document",
			filters={
				"parenttype": "Employee",
				"document_type": ["in", expiring_types],
				"expiry_date": ["<", today_],
				"status": ["in", ["Received", "Verified"]],
			},
			fields=["name", "parent", "document_type", "expiry_date"],
		)
		if expiring_types
		else []
	)
	expired = [
		r
		for r in candidates
		if r.expiry_date and getdate(r.expiry_date) < today_ and type_expires(r.document_type)
	]
	for r in expired:
		# The row's own modified/modified_by now move, so "who unlocked this and
		# when" can be answered later; the job runs as Administrator.
		frappe.db.set_value("Employee Document", r.name, "status", "Expired")
	for parent in {r.parent for r in expired}:
		refresh_summary(parent)
	if expired:
		_notify(expired, _("Employee document expired"), _("These documents have passed their expiry date and need renewing:"))

	due = []
	for t in frappe.get_all("Employee Document Type", filters={"has_expiry": 1}, fields=["name", "reminder_days_before_expiry"]):
		days = cint(t.reminder_days_before_expiry) or 30
		due += frappe.get_all(
			"Employee Document",
			filters={
				"parenttype": "Employee",
				"document_type": t.name,
				"expiry_date": add_days(today_, days),
				"status": ["in", ["Received", "Verified"]],
			},
			fields=["name", "parent", "document_type", "expiry_date"],
		)
	if due:
		_notify(due, _("Employee document expiring soon"), _("These documents expire soon and need renewing:"))
	frappe.db.commit()
	# One line, counts only: never a name, a document type or a file.
	frappe.logger("alvoraa").info(f"employee documents job: {len(expired)} expired, {len(due)} reminded")
	return {"expired": len(expired), "reminded": len(due)}


CHASE_KEY = "alvoraa_document_chase_on"


def chase_documents():
	"""One reminder a day to each ACTIVE employee who still owes a document (D13).

	Ships OFF: it sends nothing unless a System Manager has set the switch to 1. Switched off, it still
	COUNTS and logs how many documents and people it would have reminded, so the number can be read
	before anybody turns it on (AC-113, OPS-33).
	An employee is told by name of the TYPE only, in one email, never the number,
	a date or a file. It uses the one rule (`employee_can_act`) and never touches
	HR. Safe to run twice and safe to stop half way: each employee's rows are
	stamped `last_chased_on` and committed before the next employee, so a second
	run the same day skips everybody already reminded."""
	if not feature_enabled(FEATURE):
		return {"skipped": "the daily document reminder is switched off"}
	collected = frappe.get_all("Employee Document Type", filters={"collect_from": "Employee"}, pluck="name")
	if not collected:
		return {"reminded": 0}
	rows = frappe.get_all(
		"Employee Document",
		filters={"parenttype": "Employee", "status": ["in", list(OPEN_STATUSES)], "document_type": ["in", collected]},
		fields=["name", "parent", "document_type", "last_chased_on"],
		limit_page_length=0,
	)
	by_employee = {}
	for r in rows:
		if r.last_chased_on and getdate(r.last_chased_on) == getdate(today()):
			continue
		by_employee.setdefault(r.parent, []).append(r)
	people = {
		e.name: e for e in frappe.get_all(
			"Employee", filters={"name": ["in", list(by_employee)], "status": "Active", "user_id": ["is", "set"]},
			fields=["name", "user_id"], limit_page_length=0)
	} if by_employee else {}
	if cstr(frappe.db.get_default(CHASE_KEY)) != "1":
		would = {"documents": sum(len(by_employee[e]) for e in people), "people": len(people)}
		frappe.logger("alvoraa").info(
			f"document reminder is off: would remind {would['people']} employee(s) about {would['documents']} document(s)")
		return {"skipped": "the daily document reminder is switched off", **would}
	sent = 0
	for employee, mine in by_employee.items():
		person = people.get(employee)
		if not person:
			continue
		try:
			types = "".join(f"<li>{frappe.utils.escape_html(r.document_type)}</li>" for r in mine)
			frappe.sendmail(
				recipients=[person.user_id],
				subject=_("Documents waiting for you"),
				message=f"<p>{_('Please send these documents from My profile:')}</p><ul>{types}</ul>",
				reference_doctype="Employee",
				reference_name=employee,
			)
			for r in mine:
				frappe.db.set_value("Employee Document", r.name, "last_chased_on", today(), update_modified=False)
			frappe.db.commit()
			sent += 1
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title="Document reminder", message=f"Could not remind on {employee}")
	frappe.logger("alvoraa").info(f"document reminder: {sent} employee(s) reminded")
	return {"reminded": sent}


def _notify(rows, subject, lead):
	by_employee = {}
	for r in rows:
		by_employee.setdefault(r.parent, []).append(r)
	hr_users = frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User"}, pluck="parent")
	hr_users = [u for u in set(hr_users) if u not in ("Administrator", "Guest") and frappe.db.get_value("User", u, "enabled")]
	# Each HR Manager hears only about people in their own scope (slice 100,
	# AC-104). One scope read per HR user, then a set test per employee.
	scope = {u: access.permitted_employees(u) for u in hr_users}
	for employee, emp_rows in by_employee.items():
		emp = frappe.db.get_value("Employee", employee, ["employee_name", "user_id"], as_dict=True) or frappe._dict()
		lines = "".join(
			f"<li>{frappe.utils.escape_html(r.document_type)}"
			+ (f" (expires {frappe.format(r.expiry_date, 'Date')})" if r.get("expiry_date") else "")
			+ "</li>"
			for r in emp_rows
		)
		# The employee's own bell stays (D14 call 1): it is what she gets today.
		recipients = [u for u in [emp.user_id, *(u for u in hr_users if employee in scope[u])] if u]
		if not recipients:
			continue
		for user in dict.fromkeys(recipients):   # the bell on the portal and the desk
			try:
				frappe.get_doc(
					{
						"doctype": "Notification Log",
						"for_user": user,
						"type": "Alert",
						"document_type": "Employee",
						"document_name": employee,
						"subject": f"{subject}: {emp.employee_name or employee}",
						"email_content": f"<p>{lead}</p><ul>{lines}</ul>",
					}
				).insert(ignore_permissions=True)
			except Exception:
				frappe.log_error(frappe.get_traceback(), "Employee document notification failed")
		try:
			frappe.sendmail(
				recipients=list(dict.fromkeys(recipients)),
				subject=f"{subject}: {emp.employee_name or employee}",
				message=f"<p>{lead}</p><ul>{lines}</ul>",
				reference_doctype="Employee",
				reference_name=employee,
			)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Employee document reminder failed")
