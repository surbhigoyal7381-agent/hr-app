"""Every salary component for a month, with the workings behind each one.

WHAT THIS IS FOR. The client checks the pay rules against a spreadsheet. The
spreadsheet is a model of what the engine ought to do; this is what the engine
actually did. Put side by side, a disagreement is a bug in one of them, and
until both exist there is nothing to compare.

IT RECALCULATES NOTHING. Every figure comes from `payroll_slip.month_summary`,
the same call the salary slip itself makes. A report with its own arithmetic
would eventually disagree with the payslip, and the one place that must never
happen is the document somebody is checking the payslip against.

IT READS; IT WRITES NOTHING. Running it on a closed month is safe.

WHY IT IS EMPTY ON EVERY OTHER TENANT. The engine is driven by one
`Alvoraa Payroll Rule Set` per company, and `month_summary` returns None where
there is none. That is not an error - it is every company but the one this was
built for - so the report says so in words rather than showing a blank grid.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_first_day, get_last_day, getdate, nowdate

import hrms.alvoraa_hr_core.access as access

from alvoraa_portal.payroll_rules_apply import prepare, rule_set_for
from alvoraa_portal.payroll_month import days_in_month
from alvoraa_portal.payroll_slip import ATTENDANCE_LINES, _split_shortfall, _tolerance, month_summary


def execute(filters=None):
	filters = frappe._dict(filters or {})
	company = filters.get("company")
	if not company:
		frappe.throw(_("Choose a company."))

	from_date = filters.get("from_date") or get_first_day(nowdate())
	to_date = filters.get("to_date") or get_last_day(from_date)

	rule_set, live = _rules_for_reading(company)
	if not rule_set:
		return _columns(), [], _no_rules(company)

	# Built ONCE and handed to every employee. `month_summary` would otherwise
	# rebuild the slab table, the holiday list, the green windows and the shift
	# hours for each of 363 people - the same work, 363 times, in a report
	# somebody is waiting on.
	ctx = prepare(rule_set, from_date, to_date)

	# ALV-752: a salary slip shows Basic for the whole month only for exactly one calendar month.
	# The rule set's tick must be on too: with it off no slip shows them.
	whole_month = (getdate(from_date) == get_first_day(getdate(from_date))
	               and getdate(to_date) == get_last_day(getdate(from_date))
	               and bool(rule_set.get("show_pay_losses_as_lines")))
	rows, skipped = [], []
	employees = _employees(company, filters, from_date, to_date)
	loans = _loans_for([e.name for e in employees], from_date, to_date)
	for emp in employees:
		summary = month_summary(emp.name, company, from_date, to_date,
		                        rule_set=rule_set, ctx=ctx)
		if summary is None:
			continue
		if not summary.days_with_record and not flt(emp.base):
			# Nothing to show and nothing to pay. Named at the end rather than
			# given a row of noughts that reads like a finding.
			skipped.append(emp.employee_name or emp.name)
			continue
		_feed_loans(emp.name, summary, from_date, to_date, loans)
		rows.append(_row(emp, summary, whole_month, days_in_month(getdate(to_date))))

	# Slice 087 (V5): DTC pays outside the portal, so the changes still waiting for the employee's
	# confirmation show here too, one flag per person, in the same words as HR's list before payroll.
	from alvoraa_portal.punch_fix import unconfirmed_text_by_employee

	flags = unconfirmed_text_by_employee([r["employee"] for r in rows], from_date, to_date)
	for r in rows:
		r["unconfirmed"] = flags.get(r["employee"], "")
	return (_columns(), rows,
	        _message(rule_set, from_date, to_date, skipped, live,
	                 _leavers_without_date(company, filters, to_date)), None)


def _loans_for(employees, from_date, to_date):
	"""Everybody's loan deductions in one read (D6). None when it fails: each person is then read
	alone by `_feed_loans`, which flags that one person and does not blank the report (OPS-31)."""
	from alvoraa_portal.advance_loans import loan_amounts

	try:
		return loan_amounts(employees, from_date, to_date)
	except Exception:
		frappe.log_error(title="Advances and loans: report batch read failed", message=str(len(employees)))
		return None


def _feed_loans(employee, summary, from_date, to_date, loans=None):
	"""Slice 095 R-SYNC: the month's advance and loan deductions, from the SAME function the
	slip check calls (`advance_loans.loan_amount`). `month_summary` is not changed, so its other
	callers keep their figures; the cell and Net are set on this one object. One person's bad
	row flags that person and does not blank the report (OPS-31)."""
	from alvoraa_portal.advance_loans import loan_amount

	try:
		loan = loans[employee] if loans is not None else loan_amount(employee, from_date, to_date)
	except Exception:
		frappe.log_error(title="Advances and loans: report read failed", message=employee)
		summary.notes.append(_("Advance and loan deductions could not be read for this person."))
		return
	summary.other_deductions = flt(summary.other_deductions) + loan
	summary.net = flt(summary.net) - loan


def _rules_for_reading(company):
	"""The rule set to show, and whether it is actually live.

	READING IS NOT THE SAME ACT AS SWITCHING ON, and the report used to make it
	so. `rule_set_for` finds only a set with `enabled = 1` - the same flag the
	hooks wake up on - so the only way to see these figures was to start the
	engine judging attendance and changing payslips for real.

	That is backwards. This report exists so somebody can check the rules
	BEFORE committing to them, against a spreadsheet, with nothing at stake.
	Making them commit first to look is how a wrong figure reaches a payslip
	before anybody has seen it.

	So a rule set that is SAVED BUT SWITCHED OFF is read here, and the message
	says plainly that it is not live. Nothing else in the product does this:
	every other path still goes through `rule_set_for` and still does nothing
	without an enabled set. The engine stays asleep.
	"""
	live = rule_set_for(company)
	if live:
		return live, True
	name = frappe.db.get_value("Alvoraa Payroll Rule Set", {"company": company},
	                           "name")
	if not name:
		return None, False
	return frappe.get_cached_doc("Alvoraa Payroll Rule Set", name), False


def _may_read_days_of(employee):
	"""Whether the user may read this person's Attendance and punches.

	Reading the Employee is not enough (ALV-359). DTC scopes some HR users with
	User Permissions that apply only to Attendance or Employee Checkin (Surbhi,
	18 Nov 2026): those rows do not narrow the Employee list, but they do hide
	the person's days in Frappe's own Attendance list. This report and Daily
	Attendance Workings both show figures built from those days, so both apply
	them the way Frappe does - a row with no applicable_for, or one naming the
	doctype, restricts that doctype to the employees it lists.
	"""
	return _days_scope()(employee)


def _days_scope():
	"""The test above, worked out once for the user: a function of one employee.

	Built once per report run, so a company of 470 people costs two permission
	checks and one cached read, not two per person.
	"""
	from frappe.core.doctype.user_permission.user_permission import get_user_permissions

	if not all(frappe.has_permission(dt, "read") for dt in ("Attendance", "Employee Checkin")):
		return lambda employee: False
	rows = get_user_permissions().get("Employee") or []
	limits = [{p.doc for p in rows if not p.get("applicable_for") or p.get("applicable_for") == dt}
	          for dt in ("Employee", "Attendance", "Employee Checkin")]
	limits = [allowed for allowed in limits if allowed]

	# ALV-385 (Surbhi, 19 Nov 2026): Alvora's own HR scope as well - the rule
	# grooming, reviews and the portal already use. An HR login with no Company
	# User Permission and no Employee record of its own is HR for nobody, so it
	# sees nobody's days here either; Frappe's permissions alone would let it
	# see everybody. System Manager and Administrator keep everyone. One query.
	scope = access.permitted_employee_filters()
	if scope == access.NO_EMPLOYEES:
		return lambda employee: False
	if scope != access.ALL_EMPLOYEES:
		limits.append(set(frappe.get_all(
			"Employee", filters=[["Employee", k, v[0], v[1]] for k, v in scope.items()],
			pluck="name", limit_page_length=0)))
	return lambda employee: all(employee in allowed for allowed in limits)


def _where(company, filters, to_date):
	"""The filters every employee query here shares."""
	where = {"company": company, "date_of_joining": ("<=", to_date)}
	if filters.get("branch"):
		where["branch"] = filters.get("branch")
	if filters.get("department"):
		where["department"] = filters.get("department")
	if filters.get("employee"):
		where["name"] = filters.get("employee")
	return where


def _leavers_without_date(company, filters, to_date):
	"""How many people marked Left have no relieving date, so cannot be listed.
	A count only, no names. Same scoping as the list."""
	return len(frappe.get_list(
		"Employee", filters=dict(_where(company, filters, to_date), status="Left",
		                         relieving_date=("is", "not set")),
		pluck="name", limit_page_length=0))


def _employees(company, filters, from_date, to_date):
	"""Employees to pay, with the three fields the rules are keyed on.

	Active people, and anyone relieved on or after the start of the period
	whatever their status now (ALV-520: a person marked Left before HR ran this
	lost their final pay from the sheet). Days after the relieving date have no
	Attendance record, so they are not paid.

	Read through `frappe.get_list`, so a store's HR person gets their store and
	nothing else - the same scoping every other reader on this app obeys.
	"""
	fields = ["name", "employee_name", "branch", "department", "designation",
	          "employment_type"]
	rows = frappe.get_list("Employee", filters=_where(company, filters, to_date), fields=fields,
	                       or_filters={"status": "Active", "relieving_date": (">=", from_date)},
	                       order_by="branch asc, employee_name asc",
	                       limit_page_length=0)

	# The monthly figure every money column hangs off. One query, not one each.
	#
	# DATED THE SAME WAY THE ENGINE DATES IT: the assignment that applies is
	# the newest one starting ON OR BEFORE the period end. Without that
	# condition a raise dated next month wins here, and this figure is both
	# the "Monthly salary" column and the test below for who has nothing to
	# pay - so the column would show a raise beside a Basic earned that does
	# not include it, in the one report whose purpose is to be checked against
	# the payslip. `payroll_slip.month_summary` reads it with the same filter.
	bases = {}
	if rows:
		for a in frappe.get_all(
				"Salary Structure Assignment",
				filters={"employee": ("in", [r.name for r in rows]),
				         "docstatus": 1, "from_date": ("<=", to_date)},
				fields=["employee", "base", "from_date"],
				order_by="from_date asc", limit_page_length=0):
			bases[a.employee] = a.base          # last one wins: the newest
	for r in rows:
		r.base = bases.get(r.name, 0)
	# ALV-359: the Employee list ignores User Permissions that apply only to
	# Attendance or Employee Checkin, and every figure here is built from those.
	may_read = _days_scope()
	return [r for r in rows if may_read(r.name)]


def _slip_lines(s, month_days):
	"""{figure name: rupees} as the salary slip shows each line, or None when the slip could not
	carry them. The slip puts the paise left over from rounding on its largest line; the same
	split is used here so the report and the slip show the same figure for each line."""
	try:
		lines = _split_shortfall(s, flt(s.daily_rate * month_days, 2) - flt(s.earning_basic, 2), _tolerance(s))
	except ValueError:
		return None
	return {figure: abs(lines[name]) for name, _abbr, figure in ATTENDANCE_LINES if name in lines}


def _row(emp, s, whole_month=True, month_days=None):
	slip = _slip_lines(s, month_days) if whole_month and month_days else None

	def line(figure):
		raw = flt(getattr(s, figure), 2)
		return flt(slip.get(figure, raw), 2) if slip is not None and raw else raw
	return {
		"employee": emp.name,
		"employee_name": emp.employee_name,
		"branch": emp.branch,
		"department": emp.department,
		"employment_type": emp.employment_type,

		"days_with_record": s.days_with_record,
		"days_worked": s.days_worked,
		"days_on_leave": s.days_on_leave,
		"days_absent": s.days_absent,
		"days_held": s.days_held,

		"quarters": s.total_quarters,
		"quarter_days": flt(s.quarter_days, 2),
		"late_window_quarters": s.late_window_quarters,
		"late_window_deduction": line("late_window_deduction"),
		"double_quarters": s.double_quarters,
		"double_deduction": line("double_deduction"),

		"leave_earned": flt(s.leave_credits_earned, 2),
		"leave_used": flt(s.leave_used_for_approved, 2),
		"leave_encashed": flt(s.leave_encashed, 2),

		# The salary as agreed. Read in `_employees` with the engine's own
		# date condition, so it cannot disagree with Basic earned beside it.
		"monthly_salary": flt(emp.base, 2),
		"paid_days": flt(s.paid_days, 2),
		"daily_rate": flt(s.daily_rate, 2),
		"basic": flt(s.earning_basic, 2),
		# ALV-752: the same Basic with nothing lost, and the lines that take it down to Basic
		# earned. A slip for a whole month shows exactly these.
		# Blank for a range that is not one whole calendar month: no slip shows them then.
		"absence_deduction": line("absence_deduction") if whole_month else None,
		"short_hours_deduction": line("short_hours_deduction") if whole_month else None,
		"held_deduction": line("held_deduction") if whole_month else None,
		"unpaid_leave_deduction": line("unpaid_leave_deduction") if whole_month else None,
		"not_on_payroll_deduction": line("not_on_payroll_deduction") if whole_month else None,
		"leave_credit_earning": line("leave_credit_earning") if whole_month else None,
		"basic_shown": (flt(s.daily_rate * month_days, 2) if slip is not None else flt(
			s.earning_basic + s.absence_deduction + s.short_hours_deduction + s.late_window_deduction
			+ s.double_deduction + s.held_deduction + s.unpaid_leave_deduction
			+ s.not_on_payroll_deduction - s.leave_credit_earning, 2)) if whole_month else None,

		"overtime_quarters": s.overtime_quarters,
		"overtime_earning": flt(s.overtime_earning, 2),

		"greens": s.greens,
		"green_earning": flt(s.green_earning, 2),
		"reds": s.reds,
		"free_reds": s.free_reds,
		"deductible_reds": s.deductible_reds,
		"red_deduction": flt(s.red_deduction, 2),
		"grooming_days": s.grooming_days,
		"grooming_deduction": flt(s.grooming_deduction, 2),

		"incentive": flt(s.incentive, 2),
		"gross": flt(s.gross, 2),
		"other_deductions": flt(s.other_deductions, 2),
		"net": flt(s.net, 2),

		# Why this person's figures are what they are, in the engine's own
		# words. The column that turns a disagreement into a conversation.
		"why": " ".join(s.notes) if s.notes else "",
	}


def _no_rules(company):
	return _(
		"<b>{0} has no payroll rule set switched on</b>, so there is nothing "
		"to work out. This report shows what the pay-rule engine did, and the "
		"engine does nothing for a company without a rule set - which is every "
		"company except the one these rules were written for."
	).format(frappe.bold(company))


def _message(rule_set, from_date, to_date, skipped, live=True, undated_leavers=0):
	bits = []
	if not live:
		# FIRST, and said plainly. A reader who assumes these figures are
		# already being applied will not chase a wrong one, because they will
		# think it is somebody else's job now.
		bits.append(_(
			"<b>These rules are not switched on.</b> The figures below are what "
			"they WOULD produce. No attendance has been judged and no salary "
			"slip carries any of it. Tick <b>Enabled</b> on the rule set when "
			"the numbers are right."))
	bits += [
		_("Every figure here comes from the same calculation the salary slip "
		  "uses, so the two cannot disagree. Nothing is written by running it."),
		_("Net already takes off both new columns. <b>11 AM deduction</b> is "
		  "part of Quarters off, so it is already inside Basic earned and is "
		  "shown only to split it out. <b>Grooming red deduction</b> is taken "
		  "off Net as a separate line, and is 0 while grooming is switched off."),
		_("<b>Double deduction</b> is the extra part charged on a special day: the quarters "
		  "the doubling added, at the daily rate. It is part of Quarters off, so it is already "
		  "inside Basic earned and Net, and is shown only to split it out. An approved leave is "
		  "never doubled."),
		_("<b>Basic shown</b> and the deduction columns beside it are filled only when the dates are one whole "
		  "calendar month and the rule set has <b>Show pay losses as lines on the salary slip</b> ticked, because "
		  "only then does a salary slip show them. Otherwise they are blank. "
		  "<b>Basic shown</b> is the Basic the salary slip prints for a whole month. The slip then takes "
		  "off Absence, Short hours, 11 AM, Double deduction, Held days, Unpaid leave and Days not on "
		  "payroll as lines, and adds Leave credit pay, to reach <b>Basic earned</b>. Net is the same "
		  "either way. Held days are not a fine: they are taken off until the missing time is approved. A slip "
		  "that could not show these lines (its note says why) is priced as before: its Net is the same as here, "
		  "but it has no lines and its Basic is the days counted."),
		_("<b>Overtime pay</b> is quarters of a day earned by staying late, at the daily "
		  "rate. It is separate from Quarters off, and Gross and Net include it once."),
		_("Period: {0} to {1}. Rule set: {2}{3}.").format(
			from_date, to_date, frappe.bold(rule_set.name),
			"" if live else _(" (not live)")),
	]
	if skipped:
		bits.append(_(
			"{0} active employee(s) have neither an attendance record in this "
			"period nor a salary structure, so they have no row: {1}"
		).format(len(skipped), ", ".join(sorted(skipped)[:12])
		         + ("..." if len(skipped) > 12 else "")))
	if undated_leavers:
		bits.append(_(
			"{0} employee(s) are marked Left with no relieving date, so they have no row. "
			"Set the relieving date on their record to include them.").format(undated_leavers))
	return "<br>".join(bits)


def _columns():
	def c(key, label, width=110, kind="Float", opts=None):
		col = {"fieldname": key, "label": _(label), "fieldtype": kind,
		       "width": width}
		if opts:
			col["options"] = opts
		return col

	return [
		c("employee", "Employee", 110, "Link", "Employee"),
		c("employee_name", "Name", 170, "Data"),
		c("branch", "Branch", 130, "Data"),
		c("department", "Department", 130, "Data"),
		c("employment_type", "Type", 90, "Data"),

		c("days_with_record", "Days recorded", 110, "Int"),
		# Float since slice 063: a half-day leave is half worked, half on leave.
		c("days_worked", "Worked", 80, "Float"),
		c("days_on_leave", "On leave", 85, "Float"),
		c("days_absent", "Absent", 80, "Float"),
		c("days_held", "Held", 70, "Float"),

		c("quarters", "Quarters off", 100, "Int"),
		c("quarter_days", "= days", 80),
		# Inside "Quarters off" and so inside Basic earned already; shown apart
		# so HR can see the part the 11 AM rule charged. Net does not change.
		c("late_window_quarters", "11 AM quarters", 105, "Int"),
		c("late_window_deduction", "11 AM deduction", 120, "Currency"),
		# ALV-752: the part of "Quarters off" that special-day doubling added. Inside Basic
		# earned already, like the 11 AM pair; shown apart. Net does not change.
		c("double_quarters", "Double deduction quarters", 175, "Int"),
		c("double_deduction", "Double deduction", 130, "Currency"),

		c("leave_earned", "Leave earned", 105),
		c("leave_used", "Leave used (absences and leave)", 95),
		c("leave_encashed", "Leave encashed", 115),

		# The salary as agreed, with nothing taken off and nothing added. The
		# chain reads left to right from here: monthly salary, the days paid
		# for, the rate a day is worth, and what that came to.
		c("monthly_salary", "Monthly salary", 125, "Currency"),
		c("paid_days", "Paid days", 90),
		c("daily_rate", "Daily rate", 100, "Currency"),
		c("basic", "Basic earned", 110, "Currency"),
		# ALV-752: what the salary slip shows as Basic for a whole month, and the lines that take
		# it down to Basic earned. Each is inside Basic earned already; Net does not change.
		c("absence_deduction", "Absence", 100, "Currency"),
		c("short_hours_deduction", "Short hours deduction", 150, "Currency"),
		c("held_deduction", "Held days (not paid yet)", 170, "Currency"),
		c("unpaid_leave_deduction", "Unpaid leave", 100, "Currency"),
		c("not_on_payroll_deduction", "Days not on payroll", 150, "Currency"),
		c("leave_credit_earning", "Leave credit pay", 130, "Currency"),
		c("basic_shown", "Basic shown", 115, "Currency"),

		# Slice 091: quarters of a day earned by the last punch, and their money.
		# Added to Gross once, on top of Basic earned; not part of Quarters off.
		c("overtime_quarters", "Overtime quarters", 120, "Int"),
		c("overtime_earning", "Overtime pay", 110, "Currency"),

		c("greens", "Greens", 75, "Int"),
		c("green_earning", "Green pay", 100, "Currency"),
		c("reds", "Reds", 65, "Int"),
		c("free_reds", "Free reds", 85, "Int"),
		c("deductible_reds", "Reds charged", 110, "Int"),
		c("red_deduction", "Red deduction", 115, "Currency"),
		# Slice 066: the month's grooming reds and what they cost, after the cap.
		c("grooming_days", "Grooming reds", 110, "Int"),
		c("grooming_deduction", "Grooming red deduction", 160, "Currency"),

		c("incentive", "Incentive", 95, "Currency"),
		c("gross", "Gross", 110, "Currency"),
		c("other_deductions", "Other deductions", 130, "Currency"),
		c("net", "Net", 115, "Currency"),

		c("why", "Why", 420, "Small Text"),
		c("unconfirmed", "Unconfirmed change", 280, "Data"),
	]
