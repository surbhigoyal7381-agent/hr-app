"""Slice 177: approval levels for attendance requests.

Two tenant settings say who approves a request an employee raises. The rule in force is
STAMPED on each request when it is raised, and a stamped request keeps it. An empty stamp
means today's behaviour, for ever.

The settings readers, the eight fields, the live-manager reader, the stamp (before_insert), the hand-edit
guard (validate), the HR turn (before_submit), the manager's four steps, and the words, trail and lists
the screens read. Imports of other portal modules are inside functions, as `attendance_proof` does, so
there is no import loop.
"""

import frappe
from frappe import _
from frappe.utils import cint, getdate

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
	"""validate and before_cancel (a REST cancel runs only the second). Nobody writes the eight fields by hand, from any door. The server writes them with
	`db_set`, which skips validate (and, for the manager's steps, keeps `modified`), so a document held in
	memory can be older than the stored row: an Int that reads None until reloaded, or a form HR opened
	before the manager acted. The server cannot tell such a form from a hand edit, so it does not try: the
	STORED value is always put back and the save goes on (ALV-699, decided 17 Dec 2026). A hand edit
	therefore changes nothing. A save that sent a non-empty value that differs leaves ONE SEC-2 line in the security log."""
	if doc.is_new() or not has_fields():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	from alvoraa_portal.attendance_proof import _same

	sent = False
	for f in FIELDS:
		if _same(doc.get(f), before.get(f)):
			continue
		sent = sent or doc.get(f) not in (None, "", 0)
		doc.set(f, before.get(f))
	if sent:
		from hrms.alvoraa_hr_core.access import log_refusal

		log_refusal("SEC-2", "Attendance Request save", REQUEST, doc.name)       # one line per save, not per field


# ── the HR turn ──────────────────────────────────────────────────────────────

HR_ROLES = {"HR User", "HR Manager", "System Manager"}
STEP, STEP_BY, STEP_ON, STEP_N = FIELDS[1], FIELDS[2], FIELDS[3], FIELDS[4]
P_BY, P_ON, P_FILE = FIELDS[5], FIELDS[6], FIELDS[7]


HR_PROOF = ("alvoraa_proof_verified_by", "alvoraa_proof_verified_on")


def hr_view_fields():
	"""HR's proof columns, added to a month read only for an HR caller, so the record's Proof line is for HR
	and an employee's own answers never carry it (AC-67)."""
	return list(HR_PROOF) if has_fields() and _is_hr(frappe.session.user) else []


def level_fields():
	"""The columns a list must read for the level code to work: the eight, plus `modified` (a clear
	goes stale when the request is saved after it). Only those this site has."""
	return [*FIELDS, "modified"] if has_fields() else []


def rule_of(doc):
	"""The stamp on this request ("HR only", "Manager then HR", "Manager only"), or None."""
	return (doc.get(F_RULE) or None) if has_fields() else None


def _is_hr(user):
	return bool(HR_ROLES & set(frappe.get_roles(user)))


def files_of(name):
	from alvoraa_portal import attendance_proof

	return once(("lv_files", name), lambda: attendance_proof.private_files([name])[name])


def clear_is_valid(row, files=None):
	"""A clear is valid while it is set, the request has not been saved since, and the file set is the
	one the manager checked. Derived on every read, never reset by hand."""
	from frappe.utils import get_datetime

	if row.get(STEP) != "Cleared" or not row.get(STEP_BY) or not row.get(STEP_ON):
		return False
	modified = row.get("modified")
	from frappe.model.document import Document

	if isinstance(row, Document) and row.get("name"):
		# A document being saved already carries the NEW `modified`; the clear is judged against the stored one.
		modified = frappe.db.get_value(REQUEST, row.get("name"), "modified")
	if modified and get_datetime(modified) > get_datetime(row.get(STEP_ON)):
		return False
	files = files_of(row.get("name")) if files is None else files
	if files:
		return bool(len(files) == 1 and files[0].get("name") == row.get(P_FILE)
		            and row.get(P_BY) and row.get(P_ON))
	return not row.get(P_FILE)


def may_act_from(doc):
	"""(date, basis) from which HR may decide a request still with its manager: N working days after it
	was raised, on the employee's own holiday list. Read live: nothing about it is stored."""
	import alvoraa_portal.attendance_correction as ac

	n = hr_wait_days()
	created = str(doc.get("creation") or frappe.utils.nowdate())[:10]
	return once(("lv_from", doc.get("employee"), created, n),
	            lambda: ac._working_days_away(doc.get("employee"), created, n, 1))


def with_manager(doc):
	"""Is this a levelled request that is still the manager's (so HR must wait)?"""
	if rule_of(doc) not in MANAGER_STAMPS:
		return False
	if clear_is_valid(doc) or not live_manager(doc.get("employee")):
		return False
	return frappe.utils.getdate(frappe.utils.nowdate()) < frappe.utils.getdate(may_act_from(doc)[0])


def other_hr_exists(employee, user):
	"""Is there an enabled HR Manager or HR User, other than `user` and the employee, whose scope includes
	this employee?"""
	from hrms.alvoraa_hr_core.access import employee_in_scope

	def read():
		own = frappe.db.get_value("Employee", employee, "user_id")
		users = set(frappe.get_all("Has Role", filters={"parenttype": "User", "role": ("in", ["HR Manager", "HR User"])},
		                           pluck="parent"))
		users = {u for u in users if u not in (user, own, "Administrator")
		         and cint(frappe.db.get_value("User", u, "enabled"))}
		return any(employee_in_scope(employee, u) for u in sorted(users))

	return once(("lv_other_hr", employee, user), read)


def turn_sentence(doc, stamp, user):
	"""Why this caller may not take the HR step on a stamped request today, in words, or None."""
	if not _is_hr(user):
		return _("Only HR decides this request. Ask HR if it should be yours to decide.")
	if stamp not in MANAGER_STAMPS:
		return None
	if clear_is_valid(doc):
		if doc.get(STEP_BY) == user and other_hr_exists(doc.get("employee"), user):
			return _("You cleared this as the manager. Another HR person decides it.")
		return None
	mgr = live_manager(doc.get("employee"))
	if not mgr:
		return None
	frm, basis = may_act_from(doc)
	if frappe.utils.getdate(frappe.utils.nowdate()) >= frappe.utils.getdate(frm):
		return None
	return _("This is still with {0} until {1}. You can decide it as HR from then, counted as {2} {3}.").format(
		mgr[1], frappe.utils.formatdate(frm), hr_wait_days(), basis)


def write_step(doc, outcome, by, n=None):
	"""The ONLY writer of the manager-step fields. `db_set` skips validate, so the hand-edit guard is not
	tripped, and `update_modified=False` keeps a clear from voiding itself and HR's held-day token."""
	doc.db_set({STEP: outcome, STEP_BY: by, STEP_ON: frappe.utils.now(), STEP_N: n or 0},
	           update_modified=False)


def stamp_outcome(doc, user):
	"""When HR decides a request stamped with a manager rule and there is no valid clear, record why HR
	was allowed to: no manager, the manager did not act in N days, or (Desk, REST, import) skipped."""
	if rule_of(doc) not in MANAGER_STAMPS or clear_is_valid(doc):
		return
	if not live_manager(doc.employee):
		write_step(doc, "No manager", user)
	elif frappe.utils.getdate(frappe.utils.nowdate()) >= frappe.utils.getdate(may_act_from(doc)[0]):
		write_step(doc, "Not acted", user, hr_wait_days())
	else:
		write_step(doc, "Skipped", user)


def before_submit(doc, method=None):
	"""before_submit, on every door (portal, bulk, Desk, REST, import, and the manager's own approval)."""
	from hrms.alvoraa_hr_core.access import refuse

	stamp = rule_of(doc)
	if not stamp or doc.flags.get("level_one_approval"):
		return
	user = frappe.session.user
	if not _is_hr(user):
		refuse(_("Only HR approves this request here. Nothing was changed."), "SEC-5",
		       "Attendance Request submit", REQUEST, doc.name)
	if stamp not in MANAGER_STAMPS:
		return
	# A decline or a take-back is final. Without this, the next line would overwrite a manager's "Declined"
	# step with "Skipped" and the record would say the manager never acted.
	status = doc.get("alvoraa_review_status")
	if doc.get(STEP) == "Declined":
		frappe.throw(_("A manager declined this, and that is final. The employee can raise the day again."))
	if status == "Declined":
		frappe.throw(_("This was declined, and that is final. The employee can raise the day again."))
	if status == "Withdrawn":
		frappe.throw(_("The employee took this back, so it cannot be approved. They can raise the day again."))
	if not clear_is_valid(doc):
		stamp_outcome(doc, user)
		return
	if doc.get(STEP_BY) == user and other_hr_exists(doc.employee, user):
		refuse(_("You cleared this as the manager. Another HR person decides it."), "SEC-6",
		       "Attendance Request submit", REQUEST, doc.name)
	files = files_of(doc.name)
	if files:
		from alvoraa_portal.attendance_proof import _still_verified

		if doc.get("alvoraa_proof_verified_by") != user or not _still_verified(doc.as_dict(), files):
			refuse(_("Open the proof and mark it verified yourself before you approve this one."), "SEC-8",
			       "Attendance Request submit", REQUEST, doc.name)


# ── the two monitoring counts (AC-91, OPS-22) ────────────────────────────────
# Read-only. No endpoint, no list, no manager or request name in the answer. Run by hand, once per tenant site:
#   bench --site <site> execute alvoraa_portal.attendance_levels.monitor_waiting
#   bench --site <site> execute alvoraa_portal.attendance_levels.monitor_hr_without_manager_step

def monitor_waiting():
	"""Requests still with the manager after the HR wait, and the age in CALENDAR days of the oldest one.
	Calendar days, not the working days `may_act_from` uses: it can flag a request a day or two early over a
	weekend, and it costs two queries. Drafts, stamped for a manager, not declined or withdrawn, no manager step."""
	if not has_fields():
		return {"waiting_past_wait": 0, "oldest_days": 0}
	cutoff = frappe.utils.add_days(frappe.utils.nowdate(), -hr_wait_days())
	filters = {"docstatus": 0, "alvoraa_review_status": ["not in", ["Declined", "Withdrawn"]],
	           F_RULE: ["in", list(MANAGER_STAMPS)], STEP: ["is", "not set"], "creation": ["<", f"{cutoff} 00:00:00"]}
	oldest = frappe.get_all(REQUEST, filters=filters, pluck="creation", order_by="creation asc", limit_page_length=1)
	days = (getdate(frappe.utils.nowdate()) - getdate(oldest[0])).days if oldest else 0
	return {"waiting_past_wait": frappe.db.count(REQUEST, filters), "oldest_days": days}


def monitor_hr_without_manager_step():
	"""HR decisions in the last 14 days where the manager step was not done, counted by the stored word:
	"Skipped" (Desk, before the manager acted), "Not acted" (the wait ran out), "No manager". Never by person."""
	out = {"Skipped": 0, "Not acted": 0, "No manager": 0}
	if not has_fields():
		return out
	since = f"{frappe.utils.add_days(frappe.utils.nowdate(), -14)} 00:00:00"
	for word in out:
		out[word] = frappe.db.count(REQUEST, {"docstatus": 1, STEP: word, STEP_ON: [">=", since]})
	return out


# ── the manager's own steps ──────────────────────────────────────────────────

def _deny(endpoint, name):
	from hrms.alvoraa_hr_core.access import refuse

	refuse(_("You cannot act on that request."), "SEC-3", endpoint, REQUEST, name)


def _gate(name, endpoint):
	"""Every gate on the manager's step, then the locked request. One refusal sentence for a name that
	does not exist and for a request that is not the caller's, so names cannot be walked."""
	import alvoraa_portal.attendance_correction as ac

	name = name if isinstance(name, str) else ""
	ac._refuse_if_workflow_governs()
	try:
		doc = frappe.get_doc(REQUEST, name, for_update=True)
	except frappe.DoesNotExistError:
		frappe.clear_messages()
		_deny(endpoint, None)
	user = frappe.session.user
	mgr = live_manager(doc.employee) if has_fields() else None
	own_login = frappe.db.get_value("Employee", doc.employee, "user_id")
	if (doc.get(F_RULE) not in MANAGER_STAMPS or not mgr or mgr[0] != user
			or doc.owner == user or own_login == user or doc.owner != own_login):
		_deny(endpoint, name)
	if doc.docstatus != 0 or doc.get("alvoraa_review_status") in ("Approved", "Declined", "Withdrawn"):
		frappe.throw(_("This one has already been decided."))
	return doc


def _proof_gate(doc):
	"""The manager's check on the one file, in the manager's own fields, before a clear or approval."""
	from alvoraa_portal import attendance_proof

	files = files_of(doc.name)
	if len(files) > 1:
		frappe.throw(_("This request has more than one file, so it cannot be cleared here. Decline it, or ask HR."))
	if files:
		if not (doc.get(P_BY) == frappe.session.user and doc.get(P_ON) and doc.get(P_FILE) == files[0].name):
			frappe.throw(_("Open the proof and mark it verified first."))
	elif cint(doc.get(attendance_proof.STAMP)):
		frappe.throw(_("This request needs proof and has none. Decline it, or ask HR to attach proof first."))


@frappe.whitelist(methods=["POST"])
def verify_manager_proof(name):
	"""The manager marks the one file as looked at, in their own three fields. Never slice 103's."""
	from alvoraa_portal import attendance_proof

	doc = _gate(name, "attendance_levels.verify_manager_proof")
	files = files_of(name)
	if not files:
		frappe.throw(_("This request has no proof to verify."))
	if len(files) > 1:
		frappe.throw(_("This request has more than one file, so it cannot be marked verified. Decline it, or ask HR."))
	seen = attendance_proof._views([name]).get(name)
	if not seen:
		frappe.throw(_("Open the proof first, then mark it verified."))
	if not attendance_proof._opened(files, seen):
		frappe.throw(_("Open the proof again tomorrow, or ask HR."))
	doc.db_set({P_BY: frappe.session.user, P_ON: frappe.utils.now(), P_FILE: files[0].name},
	           update_modified=False)
	return {"ok": True}


@frappe.whitelist(methods=["POST"])
def clear(name):
	"""Manager then HR: the manager vouches for the day. HR decides next. Nothing on the day changes."""
	doc = _gate(name, "attendance_levels.clear")
	if doc.get(F_RULE) != STAMP_WORDS["manager_then_hr"]:
		frappe.throw(_("This request is approved by you, not cleared. Use Approve."))
	if clear_is_valid(doc):
		frappe.throw(_("You have already cleared this one."))
	_proof_gate(doc)
	write_step(doc, "Cleared", frappe.session.user)
	return {"ok": True, "message": _("Cleared. It is now with HR.")}


@frappe.whitelist(methods=["POST"])
def decline(name, reason=None):
	"""The manager declines, with a reason the employee reads. Final; the request stays a draft."""
	doc = _gate(name, "attendance_levels.decline")
	if clear_is_valid(doc):
		frappe.throw(_("You have already cleared this one."))
	reason = (reason if isinstance(reason, str) else "").strip()
	if not reason or len(reason) > 140:
		frappe.throw(_("Write a short reason first."))
	user, when = frappe.session.user, frappe.utils.now()
	doc.db_set({"alvoraa_review_status": "Declined", "alvoraa_review_note": reason,
	            "alvoraa_reviewed_by": user, "alvoraa_reviewed_on": when, "alvoraa_decided_as": "Manager",
	            STEP: "Declined", STEP_BY: user, STEP_ON: when}, update_modified=False)
	return {"ok": True, "message": _("Declined. They will see your reason. HR can read it too.")}


def _approve_as_manager(doc):
	"""The manager's one use of `ignore_permissions` (SEC-13, G-6); the other is `record_change`'s Version row. Reached only after `_gate` has
	proved the caller is the live direct manager and `_proof_gate` the proof. The session user stays the
	manager, so `on_submit` records them as the decider; every `before_submit` hook still runs."""
	import alvoraa_portal.attendance_correction as ac

	user, when = frappe.session.user, frappe.utils.now()
	write_step(doc, "Cleared", user)
	doc.update({"alvoraa_review_status": "Approved", "alvoraa_reviewed_by": user,
	            "alvoraa_reviewed_on": when, "alvoraa_decided_as": "Manager"})
	doc.flags.level_one_approval = True
	doc.flags.ignore_permissions = True
	ac._submit_or_say_why(doc)


@frappe.whitelist(methods=["POST"])
def approve(name):
	"""Manager only: the manager's approval corrects the day."""
	doc = _gate(name, "attendance_levels.approve")
	if doc.get(F_RULE) != STAMP_WORDS["manager_only"]:
		frappe.throw(_("HR makes the final call on this one. Use Clear for HR."))
	_proof_gate(doc)
	_approve_as_manager(doc)
	return {"ok": True, "message": _("Approved. The day is corrected.")}


# ── the two settings: cross-checks (SEC-10) ──────────────────────────────────

def check_settings(key, value):
	"""Refuse a save that would leave the HR wait longer than the number of days an employee may look back,
	or leave that window at 0 under a manager rule. Called by `set_org_setting` before anything is stored.
	The window is `None` for blank (no limit) and 0 for "today only": tested with `is not None`, never
	by truthiness."""
	from alvoraa_portal.attendance_correction import EMPLOYEE_FILING_WINDOW_KEY, employee_filing_window_days

	value = str(value or "").strip()
	rule = value if key == RULE_KEY else approval_rule()
	if key not in (RULE_KEY, WAIT_KEY, EMPLOYEE_FILING_WINDOW_KEY) or rule not in ("manager_then_hr", "manager_only"):
		return
	window = (None if value == "" else cint(value)) if key == EMPLOYEE_FILING_WINDOW_KEY else employee_filing_window_days()
	wait = cint(value) if key == WAIT_KEY else hr_wait_days()
	if window is None:
		return
	if window == 0:
		if key == RULE_KEY:
			frappe.throw(_("Manager approval needs this to be at least 1, so HR’s wait can exist. "
			               "Raise it first, then choose this setting."), frappe.ValidationError)
		frappe.throw(_("With this approval setting, this must be at least 1, so HR’s wait can exist. "
		               "Use 1 or more."), frappe.ValidationError)
	if key == EMPLOYEE_FILING_WINDOW_KEY and window < wait:
		frappe.throw(_("This cannot be lower than the HR wait, {0} working days. Lower “Working days before "
		               "HR can step in” first, or choose {0} or more.").format(wait), frappe.ValidationError)
	if key in (WAIT_KEY, RULE_KEY) and wait > window:
		frappe.throw(_("This can be at most {0}, the number of days an employee can ask about their own day. "
		               "Raise that first, or choose {0} or fewer.").format(window), frappe.ValidationError)


def record_change(key, value):
	"""One Version row per real change of either new setting: who, when, which key, old and new."""
	old, new = frappe.db.get_default(key) or "", str(value)
	if old != new:
		frappe.get_doc({"doctype": "Version", "ref_doctype": "DefaultValue", "docname": key,
		                "data": frappe.as_json({"changed": [[key, old, new]]}, indent=None, separators=(",", ":")),
		                }).insert(ignore_permissions=True)  # Version has no create right for anyone; Frappe writes its own the same way


# ── the words, the trail and the lists ───────────────────────────────────────

def _day(value):
	return frappe.utils.formatdate(str(value)[:10], "EEE d MMM") if value else ""


def _name_of_user(user):
	if not user:
		return ""
	return once(("lv_name", user), lambda: frappe.db.get_value("User", user, "full_name") or user)


def words(row):
	"""What the EMPLOYEE reads for a stamped request: {pill, line, kind}, from stored facts, or None when
	today's words apply (unstamped, or HR only). The prototype's `empStatus`, word for word."""
	stamp = rule_of(row)
	if stamp not in MANAGER_STAMPS:
		return None
	two = stamp == STAMP_WORDS["manager_then_hr"]
	step, by_name = row.get(STEP), None
	if step in ("Cleared", "Declined"):
		by_name = _name_of_user(row.get(STEP_BY))
	if row.get("docstatus") == 1:
		if step == "Cleared" and two:
			return {"pill": _("Approved"), "kind": "ok", "line": _(
				"Your manager cleared it on {0}. HR approved it on {1}. Your attendance has been corrected.").format(
				_day(row.get(STEP_ON)), _day(row.get("alvoraa_reviewed_on")))}
		if step == "Cleared":
			return {"pill": _("Approved"), "kind": "ok", "line": _(
				"Your manager approved it on {0}. Your attendance has been corrected.").format(_day(row.get(STEP_ON)))}
		return None
	if step == "Declined":
		return {"pill": _("Not cleared by your manager") if two else _("Not approved by your manager"), "kind": "no",
		        "line": "{}, {}: “{}”.".format(by_name, _day(row.get(STEP_ON)), row.get("alvoraa_review_note") or ""),
		        "reason": True}
	if row.get("alvoraa_review_status") in ("Withdrawn", "Declined") or row.get("docstatus") == 2:
		return None
	if clear_is_valid(row):
		return {"pill": _("With HR"), "kind": "wait",
		        "line": _("Your manager cleared it on {0}. HR decides next.").format(_day(row.get(STEP_ON)))}
	mgr = live_manager(row.get("employee"))
	if not mgr:
		return {"pill": _("With HR"), "kind": "wait", "line": _("No manager is set for you, so this goes straight to HR.")}
	if not with_manager(row):
		return {"pill": _("With HR"), "kind": "wait", "line": _(
			"Your manager has not acted in {0} working days. HR can decide it now.").format(hr_wait_days())}
	if two:
		return {"pill": _("With your manager, then HR"), "kind": "wait",
		        "line": _("{0} clears it first. Then HR decides.").format(mgr[1])}
	return {"pill": _("With your manager"), "kind": "wait", "line": _("{0} decides this one.").format(mgr[1])}


def route_words(employee, punch_fix=False):
	"""The button, the grey line above it and the toast after sending, on the employee's own form (the
	prototype's `routeSay`), or None when the form keeps today's words (Unchanged, HR only). A typed-time
	punch fix under Manager only takes the Manager then HR route."""
	rule = approval_rule()
	if rule not in ("manager_then_hr", "manager_only"):
		return None
	mgr = live_manager(employee)
	if not mgr:
		return {"button": _("Send to HR"), "sent": _("Sent. It is with HR."),
		        "say": _("No manager is set for you, so this goes straight to HR.") + " " + _("Nothing changes until HR says yes.")}
	say = (_("{0} clears it first, then HR decides. Nothing changes until HR says yes.")
	       if rule == "manager_then_hr" or punch_fix else _("Nothing changes until {0} says yes.")).format(mgr[1])
	return {"button": _("Send to {0}").format(mgr[1]), "say": say, "sent": _("Sent. It is with {0}.").format(mgr[1])}


RULE_SAY = {"HR only": "HR only", "Manager then HR": "Manager, then HR", "Manager only": "Manager only"}


def record_lines(row):
	"""The audit answer on a DECIDED request, built from stored fields only (so changing `reports_to`, the rule,
	the wait or somebody's role later changes nothing here): [label, text] pairs in the prototype's order.
	The Proof line is there only when the row carries HR's proof fields, which an employee's own answers never do."""
	if not has_fields() or not (row.get("docstatus") == 1 or row.get("alvoraa_review_status") == "Declined"):
		return None
	stamp, step = rule_of(row), row.get(STEP)
	approved = row.get("docstatus") == 1
	hr_name, hr_day = _name_of_user(row.get("alvoraa_reviewed_by")), _day(row.get("alvoraa_reviewed_on"))
	mgr_name, mgr_day = _name_of_user(row.get(STEP_BY)), _day(row.get(STEP_ON))
	same = bool(row.get(STEP_BY)) and row.get(STEP_BY) == row.get("alvoraa_reviewed_by")
	out = [[_("Raised by"), "{}, {}".format(row.get("employee_name") or "", _day(row.get("creation")))],
	       [_("Rule when it was raised"), _(RULE_SAY[stamp]) if stamp else _("Not recorded")]]
	if stamp in MANAGER_STAMPS and step:
		by_mgr = stamp == STAMP_WORDS["manager_only"]
		said = {"Cleared": (_("Approved by {0}, {1}") if by_mgr else _("Cleared by {0}, {1}")).format(mgr_name, mgr_day),
		        "Declined": _("Declined by {0}, {1}. Reason: “{2}”").format(mgr_name, mgr_day, row.get("alvoraa_review_note") or ""),
		        "Skipped": _("Skipped. HR approved it from the Desk before the manager acted."),
		        "Not acted": _("Not done. The manager did not act in {0} working days.").format(row.get(STEP_N) or hr_wait_days()),
		        "No manager": _("None. No manager was recorded for the employee.")}[step]
		if step == "Cleared" and same and not by_mgr:
			said = _("Cleared by {0}, who is also HR, {1}").format(mgr_name, mgr_day)
		out.append([_("Manager step"), said])
	proof, hr_seen = [], row.get("alvoraa_proof_verified_by")
	if row.get(P_BY) and step == "Cleared" and hr_seen and row.get(P_BY) == hr_seen:
		proof.append(_("Verified by {0} as manager, {1}, and again as HR, {2}.").format(
			mgr_name, _day(row.get(P_ON)), _day(row.get("alvoraa_proof_verified_on"))))
	else:
		if row.get(P_BY) and step == "Cleared":
			proof.append(_("Verified by {0} (manager), {1}.").format(_name_of_user(row.get(P_BY)), _day(row.get(P_ON))))
		if hr_seen:
			proof.append((_("Verified again by {0}, {1}.") if proof else _("Verified by {0}, {1}.")).format(
				_name_of_user(hr_seen), _day(row.get("alvoraa_proof_verified_on"))))
	if step == "Skipped" and proof:
		proof[-1] = proof[-1][:-1] + " " + _("(the manager step was skipped, so HR looked).")
	if step == "Declined":
		proof = [_("Not looked at. The request ended at the manager.")]
	# HR's proof columns are for HR (AC-67, PRIV-4): an employee's reply built from a whole document must not carry them.
	if proof and "alvoraa_proof_verified_by" in row and _is_hr(frappe.session.user):
		out.append([_("Proof"), " ".join(proof)])
	if step == "Declined" and stamp in MANAGER_STAMPS:
		out.append([_("HR step"), _("Not needed. A manager’s decline is final.")])
	elif stamp == STAMP_WORDS["manager_only"] and step == "Cleared":
		out.append([_("HR step"), _("Not needed. The manager’s approval is final.")])
	else:
		out.append([_("HR step"), (_("Approved by {0}, {1}") if approved else _("Declined by {0}, {1}")).format(hr_name, hr_day)
		            + (". " + _("No other HR person was set, so the same person did both steps.")
		               if same and step == "Cleared" and approved and stamp == STAMP_WORDS["manager_then_hr"] else "")])
	result = _("Approved. Day corrected.") if approved else _("Not approved.")
	again = raised_again(row) if step == "Declined" and not approved and stamp in MANAGER_STAMPS else None
	if again:
		result += " " + _("The employee raised the day again on {0} as a new request.").format(_day(again))
	out.append([_("Result"), result])
	return out


def raised_again(row):
	"""When the employee raised the same day again after this request, or None. Read for a manager-declined
	record only; `preload` answers it for a whole list at once."""
	def read():
		return frappe.db.get_value(
			REQUEST, {"employee": row.get("employee"), "name": ("!=", row.get("name")), "docstatus": ("<", 2),
			          "alvoraa_review_status": ("!=", "Withdrawn"), "from_date": ("<=", row.get("to_date")),
			          "to_date": (">=", row.get("from_date")), "creation": (">", row.get("creation"))},
			"creation", order_by="creation asc")

	return once(("lv_again", row.get("name")), read)


def trail(row, user):
	"""The one line under an HR row, from stored facts: {text, kind}, or None for an unstamped request and for
	an "HR only" one with nothing to explain."""
	stamp = rule_of(row)
	if stamp == STAMP_WORDS["hr_only"]:
		mgr = live_manager(row.get("employee"))
		if mgr and row.get("owner") == mgr[0]:
			return {"text": _("Raised by this person’s manager. No manager step."), "kind": "plain"}
		return None
	if stamp not in MANAGER_STAMPS:
		return None
	if clear_is_valid(row):
		checked = (_("Manager checked: {0}, {1}").format(_name_of_user(row.get(P_BY)), _day(row.get(P_ON)))
		           if row.get(P_BY) and row.get(P_ON) else "")
		if row.get(STEP_BY) == user:
			return {"text": _("You cleared this as the manager. No other HR person is set, so you can decide it. "
			                  "The record will say so."), "kind": "warn", "checked": checked}
		return {"text": _("Cleared by {0}, {1}").format(_name_of_user(row.get(STEP_BY)), _day(row.get(STEP_ON))),
		        "kind": "ok", "checked": checked}
	if not live_manager(row.get("employee")):
		return {"text": _("No manager is recorded for this person."), "kind": "plain"}
	return {"text": _("This person's manager has not acted in {0} working days. You can decide it now.").format(
		hr_wait_days()), "kind": "warn"}


def _direct_report_rows(me_name):
	return frappe.get_all("Employee", filters={"reports_to": me_name, "status": "Active"}, pluck="name",
	                      limit_page_length=0)


def _proof_line(rows_files, row, user):
	"""State of the proof for the manager: none, needs, attached, verified; plus whether they opened it."""
	from alvoraa_portal import attendance_proof

	files = rows_files.get(row["name"], [])
	state = ("verified" if files and len(files) == 1 and row.get(P_BY) == user and row.get(P_FILE) == files[0]["name"]
	         else "attached" if files else "needs" if cint(row.get(attendance_proof.STAMP)) else "none")
	return {"state": state, "one_file": len(files) == 1, "on": str(row.get(P_ON) or "")}


def _hr_will_see(user, rows):
	"""For a caller who is both HR and the manager: the names of waiting rows whose wait has passed and that
	HR's own list already shows, so the same row is not listed or counted twice. Empty for anyone else."""
	import alvoraa_portal.attendance_correction as ac
	from alvoraa_portal.call_cache import close_cache, is_open, open_cache

	if not rows or not _is_hr(user):
		return set()
	filters, is_hr = ac.review_queue_filters(user)
	if not is_hr:
		return set()
	mine = not is_open()
	if mine:
		open_cache()
	try:
		preload(rows)
		past = [r.name for r in rows if not clear_is_valid(r) and not with_manager(r)]
	finally:
		if mine:
			close_cache()
	if not past:
		return set()
	return set(frappe.get_list(REQUEST, filters={**filters, "name": ["in", past]}, pluck="name",
	                           limit_page_length=0))


def may_read_reason(employee):
	"""May the caller read a manager's decline reason on this employee's requests? The employee (asked by the
	caller), HR, and that employee's live manager. Nobody else (PRIV-2)."""
	user = frappe.session.user
	mgr = live_manager(employee)
	return _is_hr(user) or bool(mgr and mgr[0] == user)


def hide_reason(row):
	"""Take a manager's decline reason out of a shaped month row (the pill stays)."""
	if row.get(STEP) != "Declined":
		return
	row["note"] = row["alvoraa_review_note"] = row["record"] = None
	if row.get("level"):
		row["level"] = {**row["level"], "line": "", "reason": False}


@frappe.whitelist()
def manager_queue():
	"""The manager's own list: direct reports' levelled, waiting requests, plus their own waiting ones in a
	quiet group. Scope is the database's (`reports_to` equals the caller's Employee), never the browser's.
	Query count does not grow with the number of requests."""
	return manager_rows(frappe.session.user)


def manager_rows(user, with_quiet=True, hide_hr_seen=True, employee=None):
	"""`with_quiet=False` is for the bell, which counts only the reports' rows: it skips the caller's own list.
	`employee` is the caller's Active Employee name when the bell already holds it, so it is not read again.
	`hide_hr_seen=False` is for the bell too: it already holds HR's own list and takes those rows out itself,
	so the boundary is not read twice (r-1)."""
	from alvoraa_portal import attendance_proof
	from alvoraa_portal.attendance_correction import _employee_for

	rule = approval_rule()
	empty = {"rule": rule, "rows": [], "quiet": []}
	me = frappe._dict(name=employee) if employee else _employee_for(user)
	if not me or not has_fields():
		return empty
	fields = ["name", "employee", "employee_name", "from_date", "to_date", "reason", "explanation", "half_day",
	          "owner", "alvoraa_missing_time", "alvoraa_missing_log", F_RULE, "alvoraa_proof_required", "modified",
	          "creation", STEP, STEP_BY, STEP_ON, P_BY, P_ON, P_FILE]
	waiting = {"docstatus": 0, "alvoraa_review_status": ["not in", ["Declined", "Withdrawn"]],
	           F_RULE: ["in", list(MANAGER_STAMPS)]}
	reports = _direct_report_rows(me.name)
	rows = frappe.get_all(REQUEST, filters={**waiting, "employee": ["in", reports or [""]]}, fields=fields,
	                      order_by="creation asc", limit_page_length=0) if reports else []
	own_login = dict(frappe.get_all("Employee", filters={"name": ["in", reports or [""]]},
	                                fields=["name", "user_id"], as_list=True)) if reports else {}
	rows = [r for r in rows if r.owner == own_login.get(r.employee) and r.owner != user]
	quiet = frappe.get_all(REQUEST, filters={**waiting, "employee": me.name}, fields=fields,
	                       order_by="creation asc", limit_page_length=0) if with_quiet else []
	files = attendance_proof.private_files([r.name for r in rows])
	seen_by_hr = _hr_will_see(user, rows) if hide_hr_seen else set()
	rows = [r for r in rows if r.name not in seen_by_hr]
	out = []
	for r in rows:
		if clear_is_valid(r, files[r.name]):
			continue
		out.append(frappe._dict({"name": r.name, "employee_name": r.employee_name, "from_date": str(r.from_date),
		            "to_date": str(r.to_date), "reason": r.reason, "note": r.explanation, "creation": str(r.creation), "half_day": r.half_day,
		            "asks": r.alvoraa_missing_time and str(r.alvoraa_missing_time)[:5], "log": r.alvoraa_missing_log,
		            "mode": "clear" if r[F_RULE] == STAMP_WORDS["manager_then_hr"] else "approve",
		            "proof": _proof_line(files, r, user)}))
	return {"rule": rule, "rows": out,
	        "quiet": [{"name": r.name, "employee_name": r.employee_name, "from_date": str(r.from_date),
	                   "reason": r.reason} for r in quiet]}


@frappe.whitelist()
def hr_groups():
	"""HR's two read-only groups: requests still with managers (count plus the oldest 20, with the day each
	becomes HR's) and declines by a manager in the last 14 days (count plus 20, with the reason). HR scope
	only. Rows follow request date; nothing is counted or sorted by manager (PRIV-3)."""
	from frappe.utils import add_days, now

	import alvoraa_portal.attendance_correction as ac

	user = frappe.session.user
	if not _is_hr(user) or not has_fields():
		return {"with_managers": {"count": 0, "rows": []}, "declined": {"count": 0, "rows": []}}
	filters, is_hr = ac.review_queue_filters(user)
	if not is_hr:
		return {"with_managers": {"count": 0, "rows": []}, "declined": {"count": 0, "rows": []}}
	cols = ["name", "employee", "employee_name", "from_date", "reason", "creation", "modified",
	        "alvoraa_review_note", *FIELDS]
	waiting = frappe.get_list(REQUEST, filters={**filters, F_RULE: ["in", list(MANAGER_STAMPS)]}, fields=cols,
	                          order_by="creation asc", limit_page_length=0)
	from alvoraa_portal.call_cache import close_cache, is_open, open_cache

	mine = not is_open()
	if mine:
		open_cache()
	try:
		preload(waiting)
		held = [r for r in waiting if with_manager(r)]
		first = [{"name": r.name, "employee_name": r.employee_name, "from_date": str(r.from_date), "reason": r.reason,
		          "manager": (live_manager(r.employee) or ("", ""))[1], "from": may_act_from(r)[0]} for r in held[:20]]
	finally:
		if mine:
			close_cache()
	dfilters = {**filters, "alvoraa_review_status": "Declined", STEP: "Declined", STEP_ON: [">=", add_days(now(), -14)]}
	declined = frappe.get_list(REQUEST, filters=dfilters, fields=cols, order_by="creation asc", limit_page_length=0)
	shown = declined[:20]
	logins = sorted({r.get(STEP_BY) for r in shown if r.get(STEP_BY)})
	full = dict(frappe.get_all("User", filters={"name": ["in", logins]}, fields=["name", "full_name"],
	                           as_list=True)) if logins else {}
	return {"wait_days": hr_wait_days(), "with_managers": {"count": len(held), "rows": first},
	        "declined": {"count": len(declined), "rows": [
		        {"name": r.name, "employee_name": r.employee_name, "from_date": str(r.from_date), "reason": r.reason,
		         "by": full.get(r.get(STEP_BY)) or r.get(STEP_BY), "on": str(r.get(STEP_ON)), "note": r.alvoraa_review_note}
		        for r in shown]}}


# ── one preload per list, so the query count does not grow with the rows ─────

def _fill_boundaries(rows):
	"""The day HR may step in, for every row at once: the employees' companies, every holiday-list
	assignment, and the holiday rows in range are three reads whatever the number of rows. The walk itself
	is `attendance_correction._walk`, shared with the single-row path, and a test pins the two together."""
	import alvoraa_portal.attendance_correction as ac

	if not rows:
		return
	n = hr_wait_days()
	emps = {r.get("employee") for r in rows}
	company = dict(frappe.get_all("Employee", filters={"name": ["in", sorted(emps)]},
	                              fields=["name", "company"], as_list=True))
	owners = sorted(emps | {c for c in company.values() if c})
	assigned = frappe.get_all("Holiday List Assignment", filters={"assigned_to": ["in", owners], "docstatus": 1},
	                          fields=["assigned_to", "holiday_list", "from_date"], order_by="from_date desc",
	                          limit_page_length=0)

	def list_for(who, as_on):
		for a in assigned:
			if a.assigned_to == who and frappe.utils.getdate(a.from_date) <= as_on:
				return a.holiday_list
		return None

	starts = {r.get("name"): frappe.utils.getdate(str(r.get("creation") or frappe.utils.nowdate())[:10]) for r in rows}
	lists = {r.get("name"): list_for(r.get("employee"), starts[r.get("name")])
	         or list_for(company.get(r.get("employee")), starts[r.get("name")]) for r in rows}
	wanted = sorted({v for v in lists.values() if v})
	holidays = {}
	if wanted:
		low, high = min(starts.values()), frappe.utils.add_days(max(starts.values()), n * 2 + 30)
		for h in frappe.get_all("Holiday", filters={"parent": ["in", wanted], "parenttype": "Holiday List",
		                                            "holiday_date": ["between", [low, high]]},
		                        fields=["parent", "holiday_date"], limit_page_length=0):
			holidays.setdefault(h.parent, set()).add(str(frappe.utils.getdate(h.holiday_date)))
	for r in rows:
		lst = lists[r.get("name")]
		basis = (_("working days on this person's own holiday list") if lst
		         else _("calendar days, because this person has no holiday list"))
		answer = (ac._walk(holidays.get(lst, set()), starts[r.get("name")], n, 1), basis)
		once(("lv_from", r.get("employee"), str(starts[r.get("name")]), n), lambda a=answer: a)


def preload(rows):
	"""Fill this call's memo for a whole list of requests: private files (one read), live managers (three
	reads) and the HR boundary (three reads). With no memo open it does nothing."""
	from alvoraa_portal import attendance_proof
	from alvoraa_portal.call_cache import is_open

	stamped = [r for r in rows if rule_of(r)]
	rows = [r for r in stamped if rule_of(r) in MANAGER_STAMPS]
	if not stamped or not is_open():
		return
	for name, files in attendance_proof.private_files([r.get("name") for r in rows]).items():
		once(("lv_files", name), lambda f=files: f)
	people = sorted({u for r in rows for u in (r.get(STEP_BY), r.get(P_BY)) if u})
	for u, full in (frappe.get_all("User", filters={"name": ["in", people]}, fields=["name", "full_name"],
	                               as_list=True) if people else []):
		once(("lv_name", u), lambda f=full, u=u: f or u)
	_fill_raised_again([r for r in rows if r.get(STEP) == "Declined"])
	emps = sorted({r.get("employee") for r in stamped})
	own = {e.name: e for e in frappe.get_all("Employee", filters={"name": ["in", emps]},
	                                         fields=["name", "reports_to", "user_id"], limit_page_length=0)}
	boss_ids = sorted({o.reports_to for o in own.values() if o.reports_to})
	boss = {m.name: m for m in frappe.get_all("Employee", filters={"name": ["in", boss_ids]},
	                                          fields=["name", "status", "user_id", "employee_name"],
	                                          limit_page_length=0)} if boss_ids else {}
	logins = sorted({m.user_id for m in boss.values() if m.user_id})
	enabled = set(frappe.get_all("User", filters={"name": ["in", logins], "enabled": 1}, pluck="name",
	                             limit_page_length=0)) if logins else set()
	for e in emps:
		o = own.get(e)
		m = boss.get(o.reports_to) if o and o.reports_to and o.reports_to != e else None
		answer = ((m.user_id, m.employee_name or m.user_id)
		          if m and m.status == "Active" and m.user_id and m.user_id != o.user_id and m.user_id in enabled
		          else None)
		once(("lv_manager", e), lambda a=answer: a)
	_fill_boundaries([r for r in rows if not clear_is_valid(r) and live_manager(r.get("employee"))])


def _fill_raised_again(declined):
	"""`raised_again` for every manager-declined row of a list: one read of the employees' later requests."""
	if not declined:
		return
	from frappe.utils import get_datetime

	emps = sorted({r.get("employee") for r in declined})
	later = frappe.get_all(REQUEST, filters={"employee": ["in", emps], "docstatus": ["<", 2],
	                                         "alvoraa_review_status": ["!=", "Withdrawn"],
	                                         "creation": [">", min(get_datetime(r.get("creation")) for r in declined)]},
	                       fields=["name", "employee", "from_date", "to_date", "creation"], order_by="creation asc",
	                       limit_page_length=0)
	for r in declined:
		first = next((x.creation for x in later
		              if x.employee == r.get("employee") and x.name != r.get("name")
		              and get_datetime(x.creation) > get_datetime(r.get("creation"))
		              and getdate(x.from_date) <= getdate(r.get("to_date"))
		              and getdate(x.to_date) >= getdate(r.get("from_date"))), None)
		once(("lv_again", r.get("name")), lambda a=first: a)
