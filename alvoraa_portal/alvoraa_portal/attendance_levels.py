"""Slice 177: approval levels for attendance requests.

Two tenant settings say who approves a request an employee raises. The rule in force is
STAMPED on each request when it is raised, and a stamped request keeps it. An empty stamp
means today's behaviour, for ever.

Built so far: the settings readers, the eight fields, the live-manager reader, the stamp
(before_insert) and the hand-edit guard (validate). Imports of other portal modules are
inside functions, as `attendance_proof` does, so there is no import loop.
"""

import frappe
from frappe import _
from frappe.utils import cint

from alvoraa_portal.call_cache import once

REQUEST = "Attendance Request"
RULE_KEY = "alvoraa_attendance_approval_rule"
WAIT_KEY = "alvoraa_attendance_hr_wait_days"
RULES = ("unchanged", "hr_only", "manager_then_hr", "manager_only")
STAMP_WORDS = {"hr_only": "HR only", "manager_then_hr": "Manager then HR", "manager_only": "Manager only"}
MANAGER_STAMPS = ("Manager then HR", "Manager only")
DEFAULT_WAIT = 2

F_RULE = "alvoraa_approval_rule"
FIELDS = (F_RULE, "alvoraa_mgr_step", "alvoraa_mgr_step_by", "alvoraa_mgr_step_on", "alvoraa_mgr_wait_days",
          "alvoraa_mgr_proof_by", "alvoraa_mgr_proof_on", "alvoraa_mgr_proof_file")


def field_defs():
	"""The eight custom fields: no default, no backfill, read only, never copied."""
	def f(name, ftype, label, after, **kw):
		return {"fieldname": name, "fieldtype": ftype, "label": label, "insert_after": after,
		        "read_only": 1, "no_copy": 1, **kw}
	return [
		f(F_RULE, "Select", "Approval Rule When Raised", "alvoraa_decided_as",
		  options="\nHR only\nManager then HR\nManager only"),
		f("alvoraa_mgr_step", "Select", "Manager Step", F_RULE,
		  options="\nCleared\nDeclined\nSkipped\nNot acted\nNo manager"),
		f("alvoraa_mgr_step_by", "Link", "Manager Step By", "alvoraa_mgr_step", options="User"),
		f("alvoraa_mgr_step_on", "Datetime", "Manager Step On", "alvoraa_mgr_step_by"),
		f("alvoraa_mgr_wait_days", "Int", "Manager Wait Days", "alvoraa_mgr_step_on"),
		f("alvoraa_mgr_proof_by", "Link", "Manager Proof Checked By", "alvoraa_mgr_wait_days", options="User"),
		f("alvoraa_mgr_proof_on", "Datetime", "Manager Proof Checked On", "alvoraa_mgr_proof_by"),
		f("alvoraa_mgr_proof_file", "Data", "Manager Proof File", "alvoraa_mgr_proof_on"),
	]


def install_fields():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({REQUEST: field_defs()}, ignore_validate=True)


def has_fields():
	try:
		return bool(frappe.db.has_column(REQUEST, F_RULE))
	except Exception:
		return False


def approval_rule():
	"""The tenant rule. Unset or blank reads as `unchanged`; a stored value that is none of the four
	reads as the stricter `manager_then_hr` and writes one security-log line."""
	raw = frappe.db.get_default(RULE_KEY)
	if raw is None or str(raw).strip() == "":
		return "unchanged"
	if raw in RULES:
		return raw
	from hrms.alvoraa_hr_core.access import log_refusal

	log_refusal("SEC-1", "attendance_levels.approval_rule", "DefaultValue", RULE_KEY)
	return "manager_then_hr"


def hr_wait_days():
	"""Working days before HR may step in. Unset, blank or out of 1..10 reads as 2. Tests `is None`
	first, so a stored value can never be mistaken for unset."""
	raw = frappe.db.get_default(WAIT_KEY)
	if raw is None or str(raw).strip() == "":
		return DEFAULT_WAIT
	n = cint(raw)
	return n if 1 <= n <= 10 else DEFAULT_WAIT


def live_manager(employee):
	"""(login, name) of this employee's CURRENT `reports_to`, or None.

	Read from the database each time (one memo per call). The manager's Employee must be Active with a
	login, the User enabled, and the manager must not be the employee. Not `_manager_of`, which checks
	none of that and keeps its meaning for old requests."""
	def read():
		own = frappe.db.get_value("Employee", employee, ["reports_to", "user_id"], as_dict=True)
		if not own or not own.reports_to or own.reports_to == employee:
			return None
		m = frappe.db.get_value("Employee", own.reports_to, ["status", "user_id", "employee_name"], as_dict=True)
		if not m or m.status != "Active" or not m.user_id or m.user_id == own.user_id:
			return None
		if not cint(frappe.db.get_value("User", m.user_id, "enabled")):
			return None
		return (m.user_id, m.employee_name or m.user_id)

	return once(("lv_manager", employee), read)


def is_manager_of_request(request, user=None):
	"""Is `user` the live direct manager of the employee on this Attendance Request, and does the
	request carry a manager-rule stamp? The one test `open_evidence` asks."""
	user = user or frappe.session.user
	if not has_fields():
		return False
	row = frappe.db.get_value(REQUEST, request, ["employee", F_RULE], as_dict=True)
	if not row or row[F_RULE] not in MANAGER_STAMPS:
		return False
	mgr = live_manager(row.employee)
	return bool(mgr and mgr[0] == user)


def stamp_rule(doc, method=None):
	"""before_insert. Whatever the caller sent in the eight fields is thrown away; then the stamp is
	written from the tenant rule and who raised it. Rule `unchanged` stamps nothing."""
	if not has_fields():
		return
	for f in FIELDS:
		doc.set(f, None)
	rule = approval_rule()
	if rule == "unchanged":
		return
	if rule == "hr_only":
		doc.set(F_RULE, STAMP_WORDS["hr_only"])
		return
	from alvoraa_portal import punch_fix

	user_id = frappe.db.get_value("Employee", doc.employee, "user_id")
	by_employee = bool(user_id) and (doc.get("owner") or frappe.session.user) == user_id
	if not by_employee or frappe.flags.get("punch_fix_replaces"):
		doc.set(F_RULE, STAMP_WORDS["hr_only"])
	elif rule == "manager_only" and punch_fix.is_punch_fix(doc):
		doc.set(F_RULE, STAMP_WORDS["manager_then_hr"])
	else:
		doc.set(F_RULE, STAMP_WORDS[rule])


def guard_fields(doc, method=None):
	"""validate. Nobody writes the eight fields by hand, from any door. The server writes them with
	`db_set`, which skips validate."""
	if doc.is_new() or not has_fields():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	from alvoraa_portal.attendance_proof import _same

	if any(not _same(doc.get(f), before.get(f)) for f in FIELDS):
		from hrms.alvoraa_hr_core.access import refuse

		refuse(_("The approval-level fields on a request cannot be changed by hand. Nothing was saved."),
		       "SEC-2", "Attendance Request save", REQUEST, doc.name)
