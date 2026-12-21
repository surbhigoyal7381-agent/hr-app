"""Slice 194 (ALV-750): "Absent without leave" on Home.

Who has been marked Absent for 7 or more working days with no leave application on record.
Two lists: A is a run that is still going at yesterday, B is 7 or more such days this month.

Read only, and nothing is stored: the answer is worked out from the records on every call, so a fixed
day, a filed leave or a return to work shows on the next call with no cache to go stale.

Who may ask: a manager with at least one Active direct report (sees those reports and nobody else), or
HR by `permitted_companies()` (sees their companies, and a store's HR person their branches). A System
Manager, the Administrator, a leaver, a Guest and anybody else is refused with a PermissionError. The
browser sends no scope: the only arguments are `which` and `start`.

Why not `home_api._scope_filters`: its third branch returns the caller's peers. Why not
`held_team._team`: it returns nobody when a tenant's "manager on behalf" switch is off.

A failure raises. There is no `try` here that turns an error into an empty list: "could not check"
must never read as "no one". The page draws an error card for a failure and nothing for a refusal.
Nothing that names a person is ever logged.
"""

import frappe
from frappe import _
from frappe.query_builder.functions import Count
from frappe.utils import add_days, add_months, cint, get_first_day, getdate, today

MIN_DAYS = 7        # the line: 7 counted working days
PAGE = 25           # rows in a sheet page, fixed here and never read from the caller
HOME_ROWS = 3       # rows per list on Home
IDS_PER_READ = 1000  # one read for every real tenant; only a bigger group is cut into more

SKIP, BREAK, COUNTED = "skip", "break", "counted"

AGENCY_FIELD = "employment_agency"

# Amendment 1: one tick box on Company. Stored positive, so every existing company reads OFF.
SWITCH = "alvoraa_absence_follow_up_on"
HELP = ("Turn this on to show managers and HR who has been absent for 7 or more working days with no leave "
        "application, and to tell each of those people on their own Home. Before you turn it on, add a line "
        "to your employee privacy notice. Sample line: 'Unapproved absence counts (7 or more days) are "
        "visible to the employee, their direct manager and HR, for attendance follow-up.' Leave it off and "
        "none of this appears. Doubtful days are never counted.")
FIELDS = {
	"Company": [
		{"fieldname": "alvoraa_absence_follow_up_section", "fieldtype": "Section Break",
		 "label": "Absence Follow-up", "insert_after": "default_holiday_list", "collapsible": 1},
		{"fieldname": SWITCH, "fieldtype": "Check", "default": "0", "label": "Absence Follow-up",
		 "insert_after": "alvoraa_absence_follow_up_section", "description": HELP},
	],
}


def after_migrate():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields(FIELDS)
	return True


def _switch_on(company):
	"""False when the column is missing (a deploy before its migrate) or unreadable: off, never an error."""
	try:
		return bool(cint(frappe.get_cached_value("Company", company, SWITCH)))
	except Exception:
		return False


def _companies_on():
	try:
		return frappe.get_all("Company", filters={SWITCH: 1}, pluck="name")
	except Exception:
		return []


def guard_company_settings(doc, method=None):
	"""Company validate. Only an HR Manager of this company, a System Manager or the Administrator changes
	the tick, on every door (Desk, REST, import). A hook, because it reads company scope."""
	before = doc.get_doc_before_save()
	if cint(doc.get(SWITCH)) == (cint(before.get(SWITCH)) if before else 0):
		return
	from alvoraa_portal.payslip_sharing import _may_change

	if not _may_change(doc.name):
		from hrms.alvoraa_hr_core.access import refuse

		refuse(_("Only an HR Manager of this company or a System Manager can change whether the "
		         "Absence Follow-up list is shown."), "SEC-6", "Company save", "Company", doc.name)


# ── who may ask ──────────────────────────────────────────────────────────────

def _refuse():
	frappe.throw(
		_("The Absent without leave list is for a manager with a team and for HR. Your login is neither."),
		frappe.PermissionError)


def _who(user=None):
	"""(employee row, conditions on Employee, 'hr' or 'team', the HR companies). Refuses everybody else."""
	user = user or frappe.session.user
	if user in ("Guest", "Administrator") or "System Manager" in frappe.get_roles(user):
		_refuse()
	me = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"},
	                         ["name", "company"], as_dict=True)
	if not me:
		_refuse()

	from alvoraa_portal.home_api import _filter_list
	from hrms.alvoraa_hr_core.access import permitted_companies, permitted_employee_filters

	companies = permitted_companies(user)
	on = _companies_on()
	if companies:
		# HR's scope wins over a team: a person who is both sees what HR sees, not both groups.
		companies = [c for c in companies if c in on]
		if not companies:
			frappe.throw(_("The Absent without leave list is switched off for your company."), frappe.PermissionError)
		conds = _filter_list(permitted_employee_filters(user)) + [["name", "!=", me.name], ["company", "in", companies]]
		return me, conds, "hr", companies
	if frappe.db.exists("Employee", {"reports_to": me.name, "status": "Active"}):
		# Only reports at a company that has it on; none, and the answer is empty.
		return me, [["reports_to", "=", me.name], ["company", "in", on or [""]]], "team", []
	_refuse()


def _only_active_staff(conds):
	"""Active people, and never agency staff (their punches are not ours to judge)."""
	conds = list(conds) + [["status", "=", "Active"]]
	if frappe.get_meta("Employee").has_field(AGENCY_FIELD):
		conds.append([AGENCY_FIELD, "is", "not set"])
	return conds


# ── the days ─────────────────────────────────────────────────────────────────

def _site_days():
	"""(first day of last month, first day of this month, yesterday). Today never counts."""
	td = getdate(today())
	return get_first_day(add_months(td, -1)), get_first_day(td), add_days(td, -1)


def _each_day(first, last):
	out, d = [], getdate(first)
	while d <= getdate(last):
		out.append(d)
		d = add_days(d, 1)
	return out


def _cut(ids):
	return [ids[i:i + IDS_PER_READ] for i in range(0, len(ids), IDS_PER_READ)]


def _candidates(conds, window_start, up_to):
	"""People in scope with 7 or more submitted Absent rows in the window, narrowed in the database.

	A safe superset: every counted day is one of these rows, so nobody who belongs on a list is lost.
	For the person's own line this is the first and often the only statement."""
	att = frappe.qb.DocType("Attendance")
	who = frappe.qb.get_query("Employee", fields=["name"], filters=conds)
	rows = (
		frappe.qb.from_(att)
		.where((att.docstatus == 1) & (att.status == "Absent")
		       & (att.attendance_date >= window_start) & (att.attendance_date <= up_to)
		       & att.employee.isin(who))
		.select(att.employee)
		.groupby(att.employee)
		.having(Count("*") >= MIN_DAYS)
	).run()
	return [r[0] for r in rows]


def _spans(rows, window_start, up_to):
	"""{employee: set of dates} for rows holding from_date and to_date, cut to the window."""
	out = {}
	for r in rows:
		first, last = max(getdate(r.from_date), window_start), min(getdate(r.to_date), up_to)
		out.setdefault(r.employee, set()).update(_each_day(first, last))
	return out


def _off_days(people, window_start, up_to):
	"""{employee: dates that are a weekly off or holiday on the person's own list}.

	The list comes from Holiday List Assignment, the person's own and then the company's, in one query
	- the same source payroll uses. A person with none has no off days."""
	from hrms.utils.holiday_list import (
		fill_employee_holiday_list_date_gaps_with_company_holiday_list as fill,
		get_assigned_holiday_lists_to_employee_and_company as assigned,
	)

	who = sorted(people) + sorted({p.company for p in people.values() if p.company})
	ranges = assigned(who, window_start, up_to)
	lists = set()
	per_person = {}
	for name, p in people.items():
		rs = fill(ranges.get(name, []), ranges.get(p.company, []), window_start, up_to)
		per_person[name] = rs
		lists.update(r["holiday_list"] for r in rs)

	days = {}
	if lists:
		for r in frappe.db.sql("""select parent, holiday_date from `tabHoliday`
			where parent in %(lists)s and holiday_date between %(a)s and %(b)s""",
		                       {"lists": sorted(lists), "a": window_start, "b": up_to}, as_dict=True):
			days.setdefault(r.parent, set()).add(getdate(r.holiday_date))
	out = {}
	for name, rs in per_person.items():
		out[name] = {d for r in rs for d in days.get(r["holiday_list"], ()) if r["from_date"] <= d <= r["to_date"]}
	return out


def _read(ids, window_start, up_to):
	"""Every bulk read, one statement per source for up to IDS_PER_READ people."""
	from alvoraa_portal.attendance_correction import DONE_STATES, REQUEST

	emp, att, punches, leave, ask = {}, {}, {}, [], []
	for chunk in _cut(ids):
		for r in frappe.get_all("Employee", filters={"name": ["in", chunk]},
		                        fields=["name", "employee_name", "company", "branch",
		                                "date_of_joining", "relieving_date"], limit_page_length=0):
			emp[r.name] = r
		for r in frappe.get_all("Attendance", filters={"employee": ["in", chunk], "docstatus": 1,
		                                               "attendance_date": ["between", [window_start, up_to]]},
		                        fields=["employee", "attendance_date", "status", "alvoraa_branch"],
		                        limit_page_length=0):
			att.setdefault((r.employee, getdate(r.attendance_date)), []).append(r)
		# A punch belongs to its shift day (`payroll_rules_apply.shift_day`); a night shift's punch can
		# be a day later than its shift, so the read is a day wider each way. HR's set-aside punches
		# count: a day with any punch is left out (her Q-S2).
		for r in frappe.db.sql("""select employee, date(coalesce(shift_start, time)) as d
			from `tabEmployee Checkin`
			where employee in %(ids)s and time >= %(a)s and time < %(b)s
			group by employee, date(coalesce(shift_start, time))""",
		                       {"ids": chunk, "a": add_days(window_start, -1), "b": add_days(up_to, 2)}):
			punches.setdefault(r[0], set()).add(getdate(r[1]))
		leave += frappe.get_all("Leave Application", filters={
			"employee": ["in", chunk], "status": ["in", ["Open", "Approved"]], "docstatus": ["<", 2],
			"from_date": ["<=", up_to], "to_date": [">=", window_start]},
			fields=["employee", "from_date", "to_date"], limit_page_length=0)
		ask += frappe.get_all(REQUEST, filters={
			"employee": ["in", chunk], "docstatus": 0, "alvoraa_review_status": ["not in", list(DONE_STATES)],
			"from_date": ["<=", up_to], "to_date": [">=", window_start]},
			fields=["employee", "from_date", "to_date"], limit_page_length=0)

	return {"emp": emp, "att": att, "punch": punches, "leave": _spans(leave, window_start, up_to),
	        "ask": _spans(ask, window_start, up_to), "off": _off_days(emp, window_start, up_to),
	        "doubtful": _doubtful(emp, att, window_start)}


def _doubtful(emp, att, window_start):
	"""{(company, branch, day)}: a branch day when almost nobody was checked in and almost everybody was
	marked absent (a machine down). The same rule the data review uses, asked for the whole window."""
	from alvoraa_portal.alvoraa_portal.doctype.alvoraa_leader_view_settings.alvoraa_leader_view_settings import (
		min_group_size,
	)
	from alvoraa_portal.data_review import _doubtful_days

	out = set()
	# Only the branches these people were marked at: the rule groups a whole company's rows otherwise.
	branches = {r.alvoraa_branch for rows in att.values() for r in rows if r.alvoraa_branch}
	companies = sorted({e.company for e in emp.values() if e.company})
	if companies:
		minimum = min_group_size()
		for company in companies:
			for f in _doubtful_days(company, minimum, getdate(today()), start=window_start,
			                              only_branches=branches).values():
				out.add((company, f["alvoraa_branch"], getdate(f["check_date"])))
	return out


def _classify(name, d, b):
	"""What one day is for one person: SKIP, BREAK or COUNTED. The first rule that fits wins.
	The order is the spec's section 8."""
	e = b["emp"][name]
	if d in b["off"].get(name, ()):
		return SKIP
	if (e.date_of_joining and d < getdate(e.date_of_joining)) or (e.relieving_date and d > getdate(e.relieving_date)):
		return SKIP
	rows = b["att"].get((name, d), [])
	branch = next((r.alvoraa_branch for r in rows if r.alvoraa_branch), None)
	if branch and (e.company, branch, d) in b["doubtful"]:
		return SKIP
	statuses = {r.status for r in rows}
	if "Held" in statuses:
		return SKIP
	if d in b["punch"].get(name, ()) or d in b["leave"].get(name, ()) or d in b["ask"].get(name, ()):
		return BREAK
	if not statuses or statuses - {"Absent"}:
		return BREAK   # no submitted row, or a present-type day
	return COUNTED


def _run(name, days, b):
	"""The counted days of the run that is still going at yesterday, latest first."""
	run = []
	for d in reversed(days):
		kind = _classify(name, d, b)
		if kind == SKIP:
			continue
		if kind == BREAK:
			break
		run.append(d)
	return run


def _list_a(people, days, b):
	out = []
	for name in people:
		run = _run(name, days, b)
		if len(run) >= MIN_DAYS:
			out.append({"employee": name, "days": len(run), "first": min(run), "last": max(run)})
	return out


def _list_b(people, days, b, month_start, on_a):
	out = []
	for name in people:
		if name in on_a:
			continue
		n = sum(1 for d in days if d >= month_start and _classify(name, d, b) == COUNTED)
		if n >= MIN_DAYS:
			out.append({"employee": name, "days": n})
	return out


def lists_for(conds):
	"""The whole answer for a group of people, as plain lists, before paging. Used for the manager's
	and HR's tile and for one person's own line, so the two can never disagree (PRIV-2).

	Returns (up_to, a, b, bundle). `a` and `b` are lists of dicts, or None when that one list failed."""
	window_start, month_start, up_to = _site_days()
	ids = _candidates(_only_active_staff(conds), window_start, up_to)
	if not ids:
		return up_to, [], [], {"emp": {}}
	b = _read(ids, window_start, up_to)
	days = _each_day(window_start, up_to)

	a = _safely("list A", lambda: _list_a(ids, days, b))
	on_a = {r["employee"] for r in a or []}
	bb = _safely("list B", lambda: _list_b(ids, days, b, month_start, on_a))
	return up_to, a, bb, b


def _safely(title, fn):
	"""One list failing does not take the other down. The log row holds the list's name and the
	traceback only - never a person (AC-54)."""
	try:
		return fn()
	except Exception:
		frappe.log_error(title="absent_without_leave: %s could not be built" % title,
		                 message=frappe.get_traceback())
		return None


# ── what leaves the server ───────────────────────────────────────────────────

def _page(rows, b, with_a_dates, who, companies, start, size):
	"""One list as the browser sees it. Fixed keys only (PRIV-1); a reason, a leave type, a punch time,
	a department, a manager or a contact detail is never among them."""
	if rows is None:
		return {"total": 0, "rows": [], "error": True}
	rows = sorted(rows, key=lambda r: (-r["days"], b["emp"][r["employee"]].employee_name or "", r["employee"]))
	out = []
	for r in rows[start:start + size]:
		e = b["emp"][r["employee"]]
		row = {"employee": r["employee"], "employee_name": e.employee_name, "days": r["days"]}
		if with_a_dates:
			row["first"], row["last"] = str(r["first"]), str(r["last"])
		if who == "hr":
			row["branch"] = e.branch or ""
			if len(companies) > 1:
				row["company"] = e.company
		out.append(row)
	return {"total": len(rows), "rows": out, "error": False}


def _start(value):
	try:
		return max(int(value), 0)
	except (TypeError, ValueError):
		return 0


@frappe.whitelist(methods=["POST"])   # the browser posts; nothing about a person goes in a URL
def absent_without_leave(which=None, start=0):
	"""Both lists with their first rows (which not given), or one list `a` or `b`, 25 rows from `start`."""
	if which not in (None, "", "a", "b"):
		_refuse()
	me, conds, who, companies = _who()
	up_to, a, b, bundle = lists_for(conds)

	first, size = (0, HOME_ROWS) if not which else (_start(start), PAGE)
	answer = {"checked_up_to": str(up_to)}
	if which in (None, "", "a"):
		answer["a"] = _page(a, bundle, True, who, companies, first, size)
	if which in (None, "", "b"):
		answer["b"] = _page(b, bundle, False, who, companies, first, size)
	if getattr(frappe.local, "response_headers", None) is not None:
		frappe.local.response_headers.set("Cache-Control", "no-store")
	return answer


# ── the person's own line ────────────────────────────────────────────────────

def own_line(employee):
	"""The caller's own line for Home, or None. The same work as the tile, for one person, so the person
	reads exactly what their manager reads. Under 7 Absent rows it stops after the first statement."""
	if not _switch_on(frappe.get_cached_value("Employee", employee, "company")):
		return None
	_window_start, month_start, _up_to = _site_days()
	_up, a, b, bundle = lists_for([["name", "=", employee]])
	for kind, rows in (("a", a), ("b", b)):
		for r in rows or []:
			line = {"kind": kind, "days": r["days"]}
			if kind == "a":
				line["first"], line["last"] = str(r["first"]), str(r["last"])
			line["can_apply"] = _can_apply(bundle["emp"][employee].company, kind, r, month_start)
			return line
	return None


def _can_apply(company, kind, row, month_start):
	"""At a company with payroll rules, an employee cannot file for a day before this month or for more
	than 5 unpaid days (her Q2, spec Q-B1). Anywhere else they can."""
	from alvoraa_portal.leave_rules import LWP_MONTH_LIMIT
	from alvoraa_portal.payroll_rules_apply import rule_set_for

	if not rule_set_for(company):
		return True
	before_this_month = kind == "a" and row["first"] < month_start
	return not (before_this_month or row["days"] > LWP_MONTH_LIMIT)
