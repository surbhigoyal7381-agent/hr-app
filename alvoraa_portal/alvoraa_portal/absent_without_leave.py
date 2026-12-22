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

Slice 197 (ALV-756) adds the buttons. A manager's "Left?" reuses slice 089's report (`leaver_report`), which
only asks HR. HR who confirm leavers get "Mark left": `mark_left_from_absent_list`, the one place here that
writes. It writes a note on the Employee FIRST, then does the normal `doc.save()` (status Left, relieving
date), so a Left never exists without its note. It adds no field, hook, job or setting.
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
        "none of this appears. Doubtful days are never counted. It also adds a \"Left?\" button for managers and a "
        "\"Mark left\" button for HR on each name. HR must confirm every case and tick that the written notices "
        "were sent.")


def after_migrate():
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

	create_custom_fields({
		"Company": [
			{"fieldname": "alvoraa_absence_follow_up_section", "fieldtype": "Section Break",
			 "label": "Absence Follow-up", "insert_after": "default_holiday_list", "collapsible": 1},
			{"fieldname": SWITCH, "fieldtype": "Check", "default": "0", "label": "Absence Follow-up",
			 "insert_after": "alvoraa_absence_follow_up_section", "description": HELP},
		],
	})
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


def _is_confirmer(user=None):
	"""True when the caller is one of the people who confirm leavers: the setting's role, held by an enabled
	user who can also save Left (`eligible_confirmers`). The cheap role test comes first, so the three reads
	of `eligible_confirmers` are paid only by a holder of that role."""
	import hrms.alvoraa_org_structure.settings as org_settings

	user = user or frappe.session.user
	role = org_settings.confirm_role()
	return role in frappe.get_roles(user) and user in org_settings.eligible_confirmers(role)


def _add_actions(answer, who):
	"""Slice 197: what the buttons need, for the rows being returned only (never an id from the browser).

	A manager's row says `reported: true` when the manager has an open report on that person, and nothing
	more: no name and no date. HR who confirm leavers get `can_mark_left` and, on a reported row, who
	reported, when, and the day they gave. Anybody else in HR gets `can_mark_left: false` and no names."""
	from alvoraa_portal import leaver_report

	rows = [r for w in ("a", "b") if w in answer for r in answer[w]["rows"]]
	ids = [r["employee"] for r in rows]
	if who == "hr":
		answer["can_mark_left"] = bool(_is_confirmer())
		if answer["can_mark_left"]:
			about = leaver_report.open_reports_about(ids)
			for r in rows:
				if r["employee"] in about:
					r["reported_by"], r["reported_on"] = about[r["employee"]]["by"], about[r["employee"]]["on"]
					r["reported_day"] = about[r["employee"]]["day"]
	else:
		mine = leaver_report.open_reports_by(ids)
		for r in rows:
			if r["employee"] in mine:
				r["reported"] = True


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
	_add_actions(answer, who)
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


# ── "Mark left" (slice 197) ──────────────────────────────────────────────────

TICK = "I confirm the written notices were sent and the waiting time is over."
_NOTE_DATE = "dd MMM yyyy"
_ENDPOINT = "absent_without_leave.mark_left_from_absent_list"


def _no(message, rule, employee=None):
	"""One refusal: the rule and the employee id go to the security log, never a name (OPS-5)."""
	from hrms.alvoraa_hr_core.access import refuse

	refuse(message, rule, _ENDPOINT, "Employee", employee)


def _worked_after(employee, last_day, site_today):
	"""A reason the date cannot be the last day worked, or None. Nothing here names anybody but the person."""
	from alvoraa_portal.attendance_correction import DONE_STATES, REQUEST

	# A punch belongs to its shift day, as `_read` counts it. HR's set-aside punches count too.
	if frappe.db.sql("""select 1 from `tabEmployee Checkin` where employee = %(e)s and time >= %(a)s
		and date(coalesce(shift_start, time)) > %(d)s limit 1""", {"e": employee, "a": last_day, "d": last_day}):
		return "punch"
	if frappe.get_all("Attendance", filters={
			"employee": employee, "docstatus": 1, "status": ["in", ["Present", "Half Day", "Work From Home"]],
			"attendance_date": ["between", [add_days(last_day, 1), site_today]]}, limit=1):
		return "worked"
	# Open sorts after Approved, so "status desc" shows an open leave first: that one still needs an answer.
	leave = frappe.get_all("Leave Application", filters={
		"employee": employee, "status": ["in", ["Open", "Approved"]], "docstatus": ["<", 2],
		"to_date": [">", last_day]}, fields=["status"], order_by="status desc", limit=1)
	if (leave and leave[0].status == "Open") or frappe.get_all(REQUEST, filters={
			"employee": employee, "docstatus": 0, "alvoraa_review_status": ["not in", list(DONE_STATES)],
			"to_date": [">", last_day]}, limit=1):
		return "request"
	if leave:
		return "leave"
	return None


@frappe.whitelist(methods=["POST"])   # POST only: this ends a person's employment record
def mark_left_from_absent_list(employee=None, last_working_day=None, confirmed=None):
	"""HR who confirm leavers set one person on the list to Left, with the last day they worked.

	The server decides everything: the caller's scope comes from `_who` (a database condition, never a value
	from the browser), the person must still be on the list, and every refusal is a plain sentence that names
	nobody outside the caller's scope. Order matters (SEC-6): all checks, then the note, then the normal save.
	The save is the document's own `save()`, so ERPNext's checks and every Left hook run, and the login is
	switched off by ERPNext. No permission bypass, no direct write to the Employee row, no commit of our own."""
	from frappe.utils import formatdate
	from erpnext.setup.doctype.employee.employee import InactiveEmployeeStatusError
	from frappe.utils.messages import clear_messages

	from alvoraa_portal.leaver_report import _first_word, open_reports_by

	_me, conds, who, _companies = _who()
	if who != "hr" or not _is_confirmer():
		_no(_("Only the HR people who confirm leavers can mark someone as left from this list. "
		      "Nothing was changed."), "197-SEC-1")
	employee = employee.strip() if isinstance(employee, str) else ""
	not_here = _("This person cannot be marked as left from this list. Nothing was changed.")
	if not employee:
		_no(not_here, "197-SEC-2")
	if str(confirmed).strip().lower() not in ("1", "true"):
		_no(_("Tick the box to confirm the written notices were sent and the waiting time is over. "
		      "Nothing was changed."), "197-SEC-5", employee)

	# In scope or not, with NO status filter: a second press on a person who is already Left must reach
	# "already marked as left" and not the sentence for "not yours".
	row = frappe.get_all("Employee", filters=list(conds) + [["name", "=", employee]],
	                     fields=["name", "employee_name", "company", "date_of_joining"], limit=1)
	if not row:
		_no(not_here, "197-SEC-2", employee)
	row = row[0]
	first = _first_word(row.employee_name)

	try:
		last_day = getdate(last_working_day) if str(last_working_day or "").strip() else None
	except Exception:
		last_day = None
	if not last_day:
		_no(_("Choose the last day {0} actually worked. Nothing was changed.").format(first), "197-SEC-5", employee)

	doc = frappe.get_doc("Employee", employee, for_update=True)   # lock the row, then look (SEC-7)
	if doc.status == "Left":
		_no(_("{0} is already marked as left.").format(first), "197-SEC-7", employee)
	if open_reports_by([employee]):
		_no(_("You reported that {0} left, so another HR person must confirm it. Nothing was changed.")
		    .format(first), "197-SEC-3", employee)

	site_today = getdate(today())
	if last_day > site_today:
		_no(_("The last working day cannot be in the future. Nothing was changed."), "197-SEC-5", employee)
	if row.date_of_joining and last_day < getdate(row.date_of_joining):
		_no(_("The last working day cannot be before {0} joined on {1}. Nothing was changed.")
		    .format(first, formatdate(row.date_of_joining, _NOTE_DATE)), "197-SEC-5", employee)

	# Still on the list now, and a list that could not be built is a refusal, never "fine" (SEC-4).
	_up, a, b, _bundle = lists_for(list(conds) + [["name", "=", employee]])
	if a is None or b is None:
		_no(_("The list could not be checked. Nothing was changed. Try again."), "197-SEC-4", employee)
	if employee not in {r["employee"] for r in a + b}:
		_no(_("{0} is no longer on this list. Nothing was changed. Refresh to see why.").format(first),
		    "197-SEC-4", employee)

	later = _worked_after(employee, last_day, site_today)
	day = formatdate(last_day, "d MMM")
	if later == "punch":
		_no(_("{0} has a check-in after {1}. Choose the last day {0} actually worked. Nothing was changed.")
		    .format(first, day), "197-SEC-5", employee)
	if later == "worked":
		_no(_("{0} has a day marked as worked after {1}. Choose the last day {0} actually worked. "
		      "Nothing was changed.").format(first, day), "197-SEC-5", employee)
	if later == "request":
		_no(_("{0} has a leave or attendance request waiting for a day after {1}. Answer it first, "
		      "then try again. Nothing was changed.").format(first, day), "197-SEC-5", employee)

	if later == "leave":
		_no(_("{0} has leave approved for a day after {1}, so {0} is not absent without leave for those days. "
		      "Cancel that leave first, or check the last day {0} worked. Nothing was changed.")
		    .format(first, day), "197-SEC-5", employee)

	def still_report():
		n = frappe.db.count("Employee", {"reports_to": employee, "status": "Active"})
		if n:
			# A count and never the names: ERPNext's own message lists the people, in HTML.
			_no(_("1 person still reports to {0}. Move them to another manager first, then try again. "
			      "Nothing was changed.").format(first) if n == 1 else
			    _("{0} people still report to {1}. Move them to another manager first, then try again. "
			      "Nothing was changed.").format(n, first), "197-PRIV-3", employee)

	still_report()
	if not frappe.has_permission("Employee", "write", doc=doc):
		_no(not_here, "197-SEC-1", employee)

	# The note first (SEC-6): when the save signs the person out, Frappe commits what is written so far, and
	# a note written after that could be lost. Frappe's own add_comment is the one allowed bypass.
	doc.add_comment("Info", 'Marked as left from the Absent without leave list. Last working day: {0}. '
	                'Confirmed by HR: "{1}"'.format(formatdate(last_day, _NOTE_DATE), TICK))
	doc.status, doc.relieving_date = "Left", last_day
	moved_under = False
	try:
		doc.save()
	except InactiveEmployeeStatusError:
		# Someone was moved under the person after the count above. ERPNext's sentence names them.
		moved_under = True
	except Exception as e:
		# Not hidden: the error goes on. The line is for the case that matters: the person reads Left after the
		# failed save. We cannot tell here whether the login is still on (Frappe may have committed the Left and
		# switched the login off in a step that is rolled back next), so the words say "if" (OPS-10).
		# The id and company only, never a name. `defer_insert` so the row survives the rollback.
		if doc.user_id and frappe.db.get_value("Employee", employee, "status") == "Left":
			frappe.log_error(
				title="absent_without_leave: Mark left did not finish",
				message="Employee %s of %s: marked Left but the save stopped (%s). If the person is Left but can "
				        "still sign in, open the employee in Desk and save it again."
				        % (employee, row.company, e.__class__.__name__),
				reference_doctype="Employee", reference_name=employee, defer_insert=True)
		if isinstance(e, frappe.PermissionError):
			# A later step said no after the person may already have been signed out. It is not one of our
			# "Nothing was changed" refusals, so it must not come back as the same kind of error.
			raise frappe.ValidationError(str(e)) from e
		raise
	if moved_under:
		clear_messages()
		still_report()
		# Not reached unless the count and ERPNext disagree. Its own sentence lists names, so it is not passed on.
		frappe.throw(_("{0} could not be marked as left because someone still reports to {0}. "
		               "Check the list before trying again.").format(first), frappe.ValidationError)

	# Frappe quietly puts back a locked field the caller's role may not write, so read it back (SEC-8).
	saved = frappe.db.get_value("Employee", employee, ["status", "relieving_date"], as_dict=True)
	if saved.status != "Left" or str(saved.relieving_date) != str(last_day):
		frappe.throw(_("{0} could not be marked as left: your role cannot change the status or the last "
		               "working day. Nothing was changed.").format(first), frappe.PermissionError)
	return {"ok": True, "last_working_day": str(last_day), "marked_on": str(site_today)}
