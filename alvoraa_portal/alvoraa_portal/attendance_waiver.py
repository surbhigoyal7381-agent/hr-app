"""Slice 188 (ALV-730): a person, their manager or HR asks to waive the red and the lost quarters of one
day, with a reason and one proof file, and a holder of the role "Attendance Waiver Approver" decides.

The rules live in the DocType's controller (`alvoraa_attendance_waiver.py`), so Desk, REST and the portal
meet the same ones. This module holds what they share: who may read, who may raise, who may decide, the
notices, the four endpoints, and the two permission hooks. The pay effect itself is read inside `judge`
(`payroll_rules_apply._apply_waiver`), so every reader of a day's marks agrees.

Nothing here is a scheduled job. A request that nobody answered closes by the calendar: it is told to the
person the next time they open the app (`tell_closed`).

No reason text, decline reason or file name is ever written to a log or a notice (PRIV-3, PRIV-4).
"""

import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, get_datetime, getdate, today

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal import expense_evidence, held_day
from alvoraa_portal.field_app_limits import SELF_KEY, _limited

DOCTYPE = "Alvoraa Attendance Waiver"
ROLE = "Attendance Waiver Approver"
DEFAULT_DAYS = 10
REASON_MAX = 500

WAITING, WAIVED, DECLINED, WITHDRAWN, PAY_WORKED_OUT = "Waiting", "Waived", "Declined", "Withdrawn", "Pay Worked Out"
# A request in one of these states blocks a second one for the same day. A withdrawn one does not.
LIVE = (WAITING, WAIVED, DECLINED, PAY_WORKED_OUT)

# The same people the other attendance screens call HR (`punch_fix.HR_ROLES`).
HR_ROLES = {"HR User", "HR Manager", "System Manager"}

GENERIC = "That day cannot be waived."
NO_APPROVER = "Nobody has been set up to decide waive-offs at your company yet. Ask HR about this day."      # also the screen's words


# ── words ────────────────────────────────────────────────────────────────────

def day_text(day):
	"""Sat 12 Dec"""
	d = getdate(day)
	return "{0} {1} {2}".format(d.strftime("%a"), d.day, d.strftime("%b"))


def short_name(full):
	"""Meena Rawat -> Meena R."""
	parts = (full or "").split()
	return "{0} {1}.".format(parts[0], parts[-1][0]) if len(parts) > 1 else (full or "")


def charge_text(reds, quarters):
	"""1 red and 1 quarter lost"""
	bits = []
	if reds:
		bits.append(_("{0} red").format(reds) if reds == 1 else _("{0} reds").format(reds))
	if quarters:
		bits.append(_("{0} quarter lost").format(quarters) if quarters == 1 else _("{0} quarters lost").format(quarters))
	return _(" and ").join(bits)


def _full_name(user):
	return frappe.get_cached_value("User", user, "full_name") or user


# ── who is who ───────────────────────────────────────────────────────────────

def approver_companies(user):
	"""The companies this user decides for: the role, their Company User Permissions, else their own Employee's
	company (the `advance_access._approver_companies` rule, for this role). Empty for Administrator (a shared
	login names no person) and for a holder whose Employee record is not Active."""
	if user in ("Administrator", "Guest", "") or ROLE not in frappe.get_roles(user):
		return []
	records = frappe.get_all("Employee", filters={"user_id": user}, pluck="status")
	if records and "Active" not in records:
		return []
	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	companies = sorted({d.get("doc") for d in get_user_permissions(user).get("Company", [])
	                    if d.get("doc") and d.get("applicable_for") in (None, "", DOCTYPE)})
	if companies:
		return companies
	own = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "company")
	return [own] if own else []


def _holder_users():
	"""Enabled users who hold the approver role, in two reads."""
	users = frappe.get_all("Has Role", filters={"role": ROLE, "parenttype": "User"}, pluck="parent")
	return frappe.get_all("User", filters={"name": ("in", users), "enabled": 1}, pluck="name") if users else []


def eligible_approvers(company, person_user, raiser, limit=None):
	"""Holders who are neither the person nor the one who raised it. `limit` stops the search once that many are
	found: the month only needs to know "none", "one" (and who) or "more than one" (the screen does not name them),
	so its cost does not grow with the number of role holders."""
	out = []
	for user in _holder_users():
		if user in (person_user, raiser) or company not in approver_companies(user):
			continue
		out.append(user)
		if limit and len(out) >= limit:
			break
	return out


def hr_users(company):
	"""HR Managers whose company scope includes this company. Who is told about HR matters."""
	users = frappe.get_all("Has Role", filters={"role": "HR Manager", "parenttype": "User"}, pluck="parent")
	enabled = frappe.get_all("User", filters={"name": ("in", users), "enabled": 1}, pluck="name") if users else []
	return [u for u in enabled if company in access.permitted_companies(u)]


def _hr_scope(user, employee):
	"""Is this employee inside what this HR login looks after?"""
	from alvoraa_portal.attendance_correction import _scope_conditions

	conditions = _scope_conditions(user)
	return conditions is not None and bool(frappe.db.exists("Employee", conditions + [["name", "=", employee]]))


def capacity(user, employee):
	"""In what capacity may `user` raise for `employee`: "Employee" (own day), "HR", "Manager" (the direct
	manager of an Active report), or None. The person must be Active. HR beats manager (slice 186, 3a)."""
	emp = frappe.db.get_value("Employee", employee, ["user_id", "status", "reports_to"], as_dict=True)
	if not emp or emp.status != "Active" or user in ("Administrator", "Guest", ""):
		return None
	if emp.user_id and emp.user_id == user:
		return "Employee"
	if HR_ROLES & set(frappe.get_roles(user)) and _hr_scope(user, employee):
		return "HR"
	mine = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	if mine and emp.reports_to == mine:
		return "Manager"
	return None


def has_left(user):
	"""True when this user has an Employee record and none of them is Active: a leaver reads nothing here."""
	states = frappe.get_all("Employee", filters={"user_id": user}, pluck="status", limit=20)
	return bool(states) and "Active" not in states


def _once(memo, key, fn):
	"""Work a fact out once per call. `memo` is a plain dict a caller keeps for ONE user; None means no memory."""
	if memo is None:
		return fn()
	if key not in memo:
		memo[key] = fn()
	return memo[key]


def may_read(user, doc, memo=None):
	"""The one rule for reading a request or its file (SEC-9): the person (Active), the one who raised it,
	an approver of its company, HR in scope. Nobody else, the person's manager included.
	The month passes a `memo` so twenty requests of one person cost the same as one."""
	if user in ("Guest", "") or _once(memo, "left", lambda: has_left(user)):
		return False
	if doc.get("raised_by") == user:
		return True
	if _once(memo, "mine", lambda: frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")) == doc.get("employee"):
		return True
	if doc.get("company") in _once(memo, "companies", lambda: approver_companies(user)):
		return True
	return bool(HR_ROLES & set(_once(memo, "roles", lambda: frappe.get_roles(user)))) and _once(
		memo, ("hr", doc.get("employee")), lambda: _hr_scope(user, doc.get("employee")))


def waiver_has_permission(doc, ptype=None, user=None, debug=False):
	"""`has_permission` hook. Fail closed: a hook can only refuse, and this refuses everyone outside
	`may_read`. A new request has no one to check yet; the controller's `validate` decides. No delete, ever."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	if ptype == "delete":
		return False
	if not doc.get("name"):
		return ptype == "create"
	return may_read(user, doc)


def waiver_query_conditions(user=None, doctype=None):
	"""`permission_query_conditions`: the list, the count and the export follow the same rule as one record.
	Never empty for anyone but Administrator, so it fails closed."""
	from alvoraa_portal.attendance_correction import _scope_conditions

	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	if has_left(user):
		return "(1=0)"
	table = "`tab%s`" % DOCTYPE
	esc = frappe.db.escape
	bits = ["%s.`raised_by` = %s" % (table, esc(user))]
	mine = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	if mine:
		bits.append("%s.`employee` = %s" % (table, esc(mine)))
	companies = approver_companies(user)
	if companies:
		bits.append("%s.`company` in (%s)" % (table, ", ".join(esc(c) for c in companies)))
	if HR_ROLES & set(frappe.get_roles(user)):
		scope = _scope_conditions(user)
		if scope is not None:
			bits.append("(%s)" % expense_evidence._scope_sql(scope, table))
	return "(%s)" % " or ".join(bits)


def _is_waiver_parent(value):
	"""Does this File parent name the waive-off DocType? Frappe tidies a Link value (case, trailing space) only
	AFTER it asks permission, so the sent text is compared the way the database will match it (B1b)."""
	return str(value or "").strip().lower() == DOCTYPE.lower()


def file_has_permission(doc, ptype=None, user=None, **kwargs):
	"""`has_permission` hook on File (SEC-8). A proof file bound to a request stays exactly as it was filed:
	nobody deletes it, moves it, makes it public, or adds a second one, by moving another file in. The one bind
	`raise_waiver` makes is allowed: the stored row has no parent yet and the flag names that file. A hook cannot reach Administrator, which Frappe lets through before any hook.
	This runs BEFORE Frappe tidies the name, so a different spelling is caught here too; `file_refuse_second`
	below is the second net, after the tidy (an accent or other spelling the database also matches)."""
	if ptype not in ("write", "delete", "create"):
		return True
	if ptype == "create":
		return not _is_waiver_parent(doc.get("attached_to_doctype"))
	parent = frappe.db.get_value("File", doc.get("name"), ["attached_to_doctype", "attached_to_name"])
	if parent and parent[0] == DOCTYPE and parent[1]:
		return False
	# Moving a file IN is refused too: the one bind `raise_waiver` makes sets this flag for that one file.
	return not _is_waiver_parent(doc.get("attached_to_doctype")) or frappe.flags.get("waiver_bind") == doc.get("name")


def file_refuse_second(doc, method=None):
	"""`validate` on File, which runs after Frappe has tidied the parent name to its stored spelling: a file may
	reach a waive-off request only through `raise_waiver`. Administrator is left alone (owner decision, 19 Dec)."""
	if doc.get("attached_to_doctype") != DOCTYPE or frappe.session.user == "Administrator":
		return
	before = doc.get_doc_before_save()
	moved_in = doc.is_new() or not before or (before.attached_to_doctype, before.attached_to_name) != (
		doc.attached_to_doctype, doc.attached_to_name)
	if moved_in and frappe.flags.get("waiver_bind") != doc.get("name"):
		frappe.throw(_("A file cannot be added to a waive-off request this way. Send the request from the attendance page."),
		             frappe.PermissionError)


# ── the day, the setting, the money ──────────────────────────────────────────

def waive_days(company):
	"""Days after a day that it may still be asked for. Empty or 0 is 10. A stored value outside 1 to 31
	(an import) refuses the raise rather than being quietly changed (SEC-17)."""
	try:
		value = frappe.db.get_value("Company", company, held_day.WAIVE_DAYS)
	except Exception:
		value = -1
	if value in (None, "", 0):
		return DEFAULT_DAYS
	if not 1 <= cint(value) <= 31:
		frappe.throw(_("The Waive-off Days To Ask setting for this company is not valid, so a waive-off cannot be "
		               "asked now. Ask HR to correct it."))
	return cint(value)


def is_paid(employee, day, company):
	"""Has the pay for this day been worked out? A SUBMITTED Salary Slip overlapping the day: the same test
	the reprocess uses (`payroll_reprocess._paid_employees`)."""
	return bool(frappe.db.exists("Salary Slip", {
		"docstatus": 1, "employee": employee, "company": company,
		"start_date": ("<=", day), "end_date": (">=", day)}))


def closed_reason(row, memo=None):
	"""Why a Waiting request is closed by the calendar, or None. Derived on read, never stored (OPS-24)."""
	emp = _once(memo, ("emp", row.employee), lambda: frappe.db.get_value(
		"Employee", row.employee, ["status", "company"], as_dict=True))
	if not emp or emp.status != "Active" or emp.company != row.company:
		return "left"
	if getdate(today()) > getdate(row.cutoff_date):
		return "no_answer"
	return None


def log_line(operation, name, outcome="ok"):
	"""One greppable line. The request id and who: never the reason, the file name or a person's name."""
	frappe.logger("alvoraa").info("waiver %s: %s by %s outcome=%s", operation, name, frappe.session.user, outcome)


# ── notices ──────────────────────────────────────────────────────────────────

def tell(user, text, name):
	"""One Notification Log row, type Alert so Frappe never emails it. No reason, decline reason or file name
	ever goes in. The one new `ignore_permissions` of this slice: no role may create a Notification Log, so the
	system writes it for the person (as `goal_checkins._tell` and `held_reminders._insert` do)."""
	if not user:
		return
	frappe.get_doc({"doctype": "Notification Log", "type": "Alert", "for_user": user, "subject": text,
	                "title": text, "description": text, "document_type": DOCTYPE,
	                "document_name": name}).insert(ignore_permissions=True)


def _people(doc):
	"""Names and users the notices need, in two reads."""
	emp = frappe.db.get_value("Employee", doc.employee, ["employee_name", "user_id", "reports_to"], as_dict=True)
	manager = frappe.db.get_value("Employee", emp.reports_to, "user_id") if emp.reports_to else None
	return emp, short_name(emp.employee_name), manager


def tell_raised(doc):
	"""N1, N3, N5: after a request is saved."""
	emp, name, manager = _people(doc)
	day, charge = day_text(doc.attendance_date), charge_text(doc.charged_reds, doc.charged_quarters)
	raiser = _full_name(doc.raised_by)
	hr_label = _("{0} (HR)").format(raiser)
	for user in eligible_approvers(doc.company, emp.user_id, doc.raised_by):
		if doc.raised_as == "Employee":
			tell(user, _("{0} asked to waive: {1} on {2}. Open it to see the reason and the file.").format(name, charge, day), doc.name)
		else:
			tell(user, _("{0} raised a waive-off for {1}: {2} on {3}. Open it to see the reason and the file.").format(
				raiser, name, charge, day), doc.name)
	if manager and manager != doc.raised_by:
		if doc.raised_as == "Employee":
			tell(manager, _("{0} asked to waive a mark for {1}. You do not need to do anything.").format(name, day), doc.name)
		else:
			tell(manager, _("{0} raised a waive-off for {1} for {2}. You do not need to do anything.").format(
				hr_label, name, day), doc.name)
	if doc.raised_as != "Employee":
		tell(emp.user_id, _("{0} raised a waive-off for you for {1}. You can follow it on that day, or withdraw it.").format(
			hr_label if doc.raised_as == "HR" else raiser, day), doc.name)


def tell_changed(doc):
	"""N2, N4 to N9, N11, N12: after a request leaves Waiting."""
	emp, name, manager = _people(doc)
	day, charge = day_text(doc.attendance_date), charge_text(doc.charged_reds, doc.charged_quarters)
	if doc.status == WAIVED:
		who = _full_name(doc.decided_by)
		tell(emp.user_id, _("Waived. {0} removed for {1}. Approved by {2}.").format(charge, day, who), doc.name)
		if manager:
			tell(manager, _("Waived: {0}, {1}. Pay for the month is worked out without these marks.").format(name, day), doc.name)
		for user in hr_users(doc.company):
			if user not in (emp.user_id, manager):
				tell(user, _("Waived for {0}, {1}, by {2}.").format(name, day, who), doc.name)
	elif doc.status == DECLINED:
		tell(emp.user_id, _("Not waived. The request for {0} was declined. Open the app to see why. You cannot ask again for {0}.").format(day), doc.name)
		if doc.raised_by != emp.user_id:
			tell(doc.raised_by, _("Not waived: {0}, {1}. It was declined. Open the app to see why.").format(name, day), doc.name)
	elif doc.status == WITHDRAWN:
		by_person = doc.withdrawn_by == emp.user_id
		text = _("{0} withdrew the request for {1}. Nothing for you to do.").format(name, day) if by_person else \
			_("{0} withdrew the request for {1}, {2}. Nothing for you to do.").format(_full_name(doc.withdrawn_by), name, day)
		for user in eligible_approvers(doc.company, emp.user_id, doc.raised_by):
			tell(user, text, doc.name)
	elif doc.status == PAY_WORKED_OUT:
		tell(emp.user_id, _("{0} approved the request for {1}, but pay for the month was worked out first, so nothing changed. "
		                    "Ask HR about this day.").format(_full_name(doc.decided_by), day), doc.name)
		for user in hr_users(doc.company):
			tell(user, _("A waive-off could not be applied because pay was already worked out: {0}, {1}. HR needs to look at it.").format(name, day), doc.name)


def tell_closed(user):
	"""P3: a request nobody answered closes by the calendar, and nothing runs at the cut-off. The next time its
	person, its raiser or HR of the company opens the app, each is told once (the existence check below is the
	"once"). Bounded: at most 100 requests a call."""
	hr = bool(HR_ROLES & set(frappe.get_roles(user)))
	mine = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "name")
	# `get_list`, not `get_all`: the read rule above (`waiver_query_conditions`) narrows it to what this user may open.
	rows = frappe.get_list(DOCTYPE, filters={"status": WAITING}, limit_page_length=100, order_by="cutoff_date asc",
	                       fields=["name", "employee", "company", "attendance_date", "raised_by", "cutoff_date"])
	rows = [r for r in rows if r.employee == mine or r.raised_by == user or hr]
	closed = [(r, closed_reason(r)) for r in rows]
	closed = [(r, why) for r, why in closed if why]
	if not closed:
		return 0
	told = set(frappe.get_all("Notification Log", filters={
		"for_user": user, "document_type": DOCTYPE, "document_name": ("in", [r.name for r, _w in closed]),
		"subject": ("like", "%closed%")}, pluck="document_name"))
	made = 0
	for r, why in closed:
		if r.name in told:
			continue
		name = short_name(frappe.db.get_value("Employee", r.employee, "employee_name"))
		day = day_text(r.attendance_date)
		if r.employee == mine:
			text = _("Closed with no answer. Nobody decided the request for {0} by {1}, so nothing was waived. "
			         "Ask HR if you still think it was not fair.").format(day, day_text(r.cutoff_date))
		elif r.raised_by == user:
			text = _("Closed with no answer: the waive-off raised for {0}, {1}. Nothing was waived.").format(name, day)
		elif why == "left":
			text = _("A waive-off request closed because the person left or moved: {0}, {1}.").format(name, day)
		else:
			text = _("A waive-off request closed with no answer: {0}, {1}. Nothing was waived.").format(name, day)
		tell(user, text, r.name)
		made += 1
	return made


# ── the month screen ────────────────────────────────────────────────────────

def month_waivers(me, start, end, user=None):
	"""What the attendance month needs to draw the marks and the waive-off state of each day (slice 188).
	None where the company has no enabled pay rule set: such a tenant sees no marks and no waive-off at all.
	A day the engine never judged, and a held day, carry nothing (P7). The server still refuses what it does
	not allow: `ask` is only what to draw. Four reads for a month, none per day."""
	from alvoraa_portal.payroll_rules_apply import rule_set_for

	user = user or frappe.session.user
	rule_set = rule_set_for(me.company)
	if not rule_set:
		return None
	rows = frappe.get_all(
		"Attendance", filters={"employee": me.name, "docstatus": 1, "attendance_date": ("between", [start, end])},
		fields=["attendance_date", "status", "alvoraa_held", "alvoraa_reds", "alvoraa_greens", "alvoraa_slab_quarters",
		        "alvoraa_extra_quarters", "alvoraa_special_day_doubled", "alvoraa_evaluated_on"], limit_page_length=0)
	asks = {str(r.attendance_date): r for r in frappe.get_all(
		DOCTYPE, filters={"employee": me.name, "attendance_date": ("between", [start, end]), "status": ("in", LIVE)},
		fields=["name", "attendance_date", "status", "raised_by", "raised_as", "employee", "company", "charged_reds",
		        "charged_quarters", "charged_why", "cutoff_date", "creation", "reason", "decided_by", "decided_on", "decline_reason"],
		limit_page_length=0)}
	cap = capacity(user, me.name)
	# `me` comes from `_subject`, which does not read `user_id`; the person is never their own approver.
	person_user = me.get("user_id") or frappe.db.get_value("Employee", me.name, "user_id")
	approvers = eligible_approvers(me.company, person_user, user, limit=2) if cap else []
	slips = frappe.get_all("Salary Slip", filters={"docstatus": 1, "employee": me.name, "company": me.company,
	                                               "start_date": ("<=", end), "end_date": (">=", start)},
	                       fields=["start_date", "end_date"], limit_page_length=0)
	days_to_ask = waive_days(me.company) if cap and approvers else 0
	now = getdate(today())
	days, totals = {}, {"reds": 0, "quarters": 0, "greens": 0, "waived_days": 0}
	memo = {}            # the viewer and the person are the same for every day, so each fact is read once
	for r in rows:
		if r.alvoraa_held or not r.alvoraa_evaluated_on:
			continue
		date = str(r.attendance_date)
		quarters = int(r.alvoraa_slab_quarters or 0) + int(r.alvoraa_extra_quarters or 0)
		day = {"reds": int(r.alvoraa_reds or 0), "quarters": quarters, "greens": int(r.alvoraa_greens or 0)}
		ask = asks.get(date)
		if ask:
			day["request"] = _request_of(ask, user, cap, now, memo)
			if day["request"] is None:
				del day["request"]
			elif ask.status == WAIVED:      # only for a viewer who is told about the request (owner decision, 20 Dec)
				totals["waived_days"] += 1
		elif cap and approvers and (day["reds"] or day["quarters"]) and (r.status != "Absent" or r.alvoraa_special_day_doubled):
			last = add_days(date, days_to_ask)
			if any(getdate(s.start_date) <= getdate(date) <= getdate(s.end_date) for s in slips):
				day["ask"] = {"why": "paid"}
			elif now > getdate(last):
				day["ask"] = {"why": "late", "last_day": str(last)}
			else:
				day["ask"] = {"ok": True, "last_day": str(last), "as": cap,
				              "approver": _full_name(approvers[0]) if len(approvers) == 1 else None}
		elif cap == "Employee" and not approvers and (day["reds"] or day["quarters"]) and (r.status != "Absent" or r.alvoraa_special_day_doubled):
			day["ask"] = {"why": "no_approver"}       # nobody can decide yet (owner decision, 20 Dec): the person is told to ask HR
		elif cap == "Employee" and approvers and day["greens"] and not day["reds"] and not day["quarters"]:
			day["ask"] = {"why": "green"}
		for k in ("reds", "quarters", "greens"):
			totals[k] += day[k]
		days[date] = day
	return {"days": days, "totals": totals, "free_reds": int(rule_set.free_reds_per_month or 0),
	        "can_raise": bool(cap and approvers), "as": cap,
	        "approver": _full_name(approvers[0]) if len(approvers) == 1 else None}


def without_waiver_note(text):
	"""Take the engine's stored "Waived by ..." sentence out of a day's rule text, for a viewer who is not told
	about the request. The stored text on the Attendance row is not changed."""
	return re.sub(r"Waived by .*? on \d\d \w{3} \d{4}: removed \d+ reds? and \d+ quarters?\.\s*", "", text or "").strip()


def _request_of(r, user, cap, now, memo=None):
	"""One day's request as the viewer may see it. Whoever may read it gets the words; anyone else (the person's
	manager, for an employee's own request) is told only that one was asked, and later only that it was waived."""
	readable = may_read(user, r, memo)
	closed = closed_reason(r, memo) if r.status == WAITING else None
	out = {"name": r.name, "status": r.status, "charged_reds": r.charged_reds, "charged_quarters": r.charged_quarters,
	       "cutoff": str(r.cutoff_date), "asked_on": str(getdate(r.creation)), "closed": closed,
	       "readable": readable, "raised_as": r.raised_as, "mine": r.raised_by == user}
	if not readable:
		# Only the person's DIRECT manager is told that one was asked (owner decision, 20 Dec): a manager two or
		# more levels up, or anyone else who may open the month, is told nothing about the request.
		if cap != "Manager" or r.status not in (WAITING, WAIVED) or closed:
			return None
		return out
	out["by_name"] = _full_name(r.raised_by)
	out["reason"] = r.reason
	out["charged_why"] = r.charged_why
	out["can_withdraw"] = bool(r.status == WAITING and not closed and (
		cap == "Employee" or (r.raised_by == user and cap)))
	if r.status in (WAIVED, DECLINED, PAY_WORKED_OUT):
		out["decided_by_name"] = _full_name(r.decided_by)
		out["decided_on"] = str(getdate(r.decided_on))
	if r.status == DECLINED:
		out["decline_reason"] = r.decline_reason
	return out


# ── endpoints ────────────────────────────────────────────────────────────────

def _int(value):
	return 1 if str(value).strip().lower() in ("1", "true", "yes") else 0


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def raise_waiver(employee=None, date=None, reason=None, file_id=None):
	"""Ask to waive one day. The person, their direct manager or HR in scope may ask. The server decides who
	asked, in what capacity, what was charged and the last day to decide; whatever the browser says about those
	is ignored (SEC-3, SEC-6). One file, one reason, both required."""
	row = expense_evidence.reserve(file_id, DOCTYPE)
	if not row:
		frappe.throw(_("Proof is needed. Attach one photo or PDF, or ask HR to raise it for you."))
	doc = frappe.get_doc({"doctype": DOCTYPE, "employee": str(employee or "").strip(),
	                      "attendance_date": str(date or "").strip(), "reason": reason})
	doc.flags.proof_file = row
	doc.insert()
	frappe.flags.waiver_bind = row
	try:
		expense_evidence.attach(row, DOCTYPE, doc.name)
	finally:
		frappe.flags.waiver_bind = None
	log_line("raised", doc.name)
	return {"name": doc.name, "status": doc.status, "cutoff_date": str(doc.cutoff_date)}


def _locked(name):
	"""The request, locked, and readable by the caller. One refusal for "not there" and "not yours"."""
	if not name or not frappe.db.exists(DOCTYPE, str(name)):
		access.refuse(_("That request was not found."), "SEC-9", "attendance_waiver", DOCTYPE, None)
	doc = frappe.get_doc(DOCTYPE, str(name), for_update=True)
	if not frappe.has_permission(DOCTYPE, "read", doc=doc):
		access.refuse(_("That request was not found."), "SEC-9", "attendance_waiver", DOCTYPE, doc.name)
	return doc


@frappe.whitelist(methods=["POST"])
def withdraw_waiver(name=None):
	"""The person, or the one who raised it, withdraws a request that is still waiting."""
	doc = _locked(name)
	doc.status = WITHDRAWN
	doc.save()
	log_line("withdrawn", doc.name)
	return {"name": doc.name, "status": doc.status}


@frappe.whitelist(methods=["POST"])
def decide_waiver(name=None, approve=0, decline_reason=None):
	"""An approver approves or declines. All the rules are in the controller, so a REST save meets them too.
	When a submitted salary slip already covers the day, an approval is written down as "Pay Worked Out" and
	nothing is waived: that is an answer, not an error, so it is returned and not thrown (the write must stay)."""
	doc = _locked(name)
	from alvoraa_portal.alvoraa_portal.doctype.alvoraa_attendance_waiver.alvoraa_attendance_waiver import refuse_if_closed

	refuse_if_closed(doc)
	if _int(approve):
		paid = is_paid(doc.employee, doc.attendance_date, doc.company)
		doc.status = PAY_WORKED_OUT if paid else WAIVED
	else:
		doc.status = DECLINED
		doc.decline_reason = decline_reason
	doc.save()
	log_line(doc.status.lower().replace(" ", "-"), doc.name)
	if doc.status == PAY_WORKED_OUT:
		return {"name": doc.name, "status": doc.status, "message": _(
			"Could not approve: pay for the month was worked out before you decided. Nothing was changed. "
			"{0} and HR have been told.").format(short_name(frappe.db.get_value("Employee", doc.employee, "employee_name")))}
	return {"name": doc.name, "status": doc.status}


@frappe.whitelist()
def waivers(name=None):
	"""One request, for whoever may read it. No file address is ever returned (SEC-10). The approver's list is the
	Inbox part `waiver_requests`; nothing else calls this without a name."""
	user = frappe.session.user
	tell_closed(user)
	card = _card(_locked_read(name))
	# The request is open on this screen now, so the bell's line about it is read: the Inbox already counts the
	# request as work, and one request must not count twice.
	frappe.db.set_value("Notification Log", {"for_user": user, "document_type": DOCTYPE, "document_name": card["name"],
	                                         "read": 0}, "read", 1, update_modified=False)
	return card


def _locked_read(name):
	doc = frappe.get_doc(DOCTYPE, str(name)) if name and frappe.db.exists(DOCTYPE, str(name)) else None
	if not doc or not frappe.has_permission(DOCTYPE, "read", doc=doc):
		access.refuse(_("That request was not found."), "SEC-9", "attendance_waiver.waivers", DOCTYPE, None)
	return doc


def _card(doc):
	user = frappe.session.user
	person = frappe.db.get_value("Employee", doc.employee, "user_id")
	files = frappe.get_all("File", filters={"attached_to_doctype": DOCTYPE, "attached_to_name": doc.name},
	                       fields=["creation", "is_private"], order_by="creation desc")
	if len(files) != 1 or not files[0].is_private:
		files = []          # B1b: the proof is exactly one private file; anything else shows as "no file"
	card = {
		"name": doc.name, "status": doc.status, "employee_name": doc.employee_name,
		"attendance_date": str(doc.attendance_date), "charged_reds": doc.charged_reds,
		"charged_quarters": doc.charged_quarters, "charged_why": doc.charged_why,
		"raised_as": doc.raised_as, "raised_by_name": _full_name(doc.raised_by),
		"asked_on": str(getdate(doc.creation)), "cutoff_date": str(doc.cutoff_date),
		"closed": closed_reason(doc) if doc.status == WAITING else None,
		"reason": doc.reason, "has_file": bool(files),
		"opened": bool(files and viewed_since(user, doc.name, files[0].creation)),
		"can_decide": bool(doc.status == WAITING and doc.company in approver_companies(user)
		                   and person != user and doc.raised_by != user),
	}
	if doc.status in (WAIVED, DECLINED, PAY_WORKED_OUT):
		card["decided_by_name"] = _full_name(doc.decided_by)
		card["decided_on"] = str(doc.decided_on)
	if doc.status == DECLINED:
		card["decline_reason"] = doc.decline_reason
	return card


def viewed_since(user, name, since):
	"""Did this user open the request's file at or after it was attached? The server's own view log, not a tick
	on a screen (SEC-11). One row per viewer per file per day, so a file replaced after today's first look cannot
	be told apart from the old one: a safe "no"."""
	rows = frappe.get_all(expense_evidence.ACCESS_LOG, filters={
		"reference_name": name, "viewed_by": user, "source": expense_evidence.SOURCE[DOCTYPE]},
		fields=["viewed_at"], limit_page_length=0)
	return any(get_datetime(r.viewed_at) >= get_datetime(since) for r in rows)


# ── role ─────────────────────────────────────────────────────────────────────

def make_role():
	"""The approver role, with no Desk access. Held by nobody after this runs: it is given by hand, one person
	at a time, by a System Manager. Safe to run twice. Last in the migrate lists, so nothing that names the role
	runs after it and gives Desk access back."""
	if frappe.db.exists("Role", ROLE):
		frappe.db.set_value("Role", ROLE, "desk_access", 0)
	else:
		frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 0}).insert()
