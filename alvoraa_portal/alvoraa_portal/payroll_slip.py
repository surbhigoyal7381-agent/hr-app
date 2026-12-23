"""Feeding the monthly roll-up into Frappe's own Salary Slip.

`payroll_month.summarise_month` works out paid days, red and green money. This
is what puts those figures where a payslip can see them.

TWO ROUTES IN, chosen for different reasons.

  PAID DAYS go straight onto the slip, because Frappe already has the field.
  Basic is `base` with depends_on_payment_days set, so Frappe computes it as
  base x payment_days / total_working_days. That is the same arithmetic as
  ours - paid days x (Basic / days in month) - so overriding payment_days is
  enough to make Basic correct, and nothing else needs touching.

  Leave credits are folded INTO paid days rather than shown as a separate
  earning. That matches DTC's own salary sheet, where PAID DAYS = P + WO - LOP
  and EARNING BASIC is prorated from the total. It also avoids adding rows to
  the salary structure, which is a change to every employee rather than to one
  month.

  RED AND GREEN MONEY go in as `Additional Salary` records, not by writing
  amounts onto the slip. Frappe recomputes slip rows from the STRUCTURE on
  every validate, so an amount written onto a row is erased the next time
  somebody opens it. An Additional Salary survives, is a record HR can see and
  question, carries a link back to what produced it, and is how Frappe itself
  expects a per-employee per-month figure to arrive.

  The slip's own save writes them (slice 067, ALV-208), in the same transaction
  as the slip, just before the calculation is re-run. So a late attendance fix,
  a reprocess or a re-run Payroll Entry changes paid days and marks together,
  the moment the draft slip is saved again. One record per person, line and
  month: an unchanged figure writes nothing, a changed one cancels the old
  record and makes a new one amended from it, so the trail of every change
  stays. A paid (submitted) slip is never touched.

WHY THE HOOK RE-RUNS THE CALCULATION.

Frappe's `validate` does three things in order: work out the working days,
attach the structure, then calculate net pay. A `validate` doc_event runs after
all of it, so by the time we see the slip the pay has already been worked out
from Frappe's own payment_days. Setting ours and calling `calculate_net_pay()`
again is what makes it take. Frappe also works out the year-to-date figures in
its validate, from ITS net pay, so those are worked out again afterwards too.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, formatdate, get_first_day, get_last_day, getdate

import alvoraa_portal.grooming as grooming
from alvoraa_portal.payroll_month import days_in_month, summarise_month
from alvoraa_portal.payroll_rules_apply import (
	LEAVE_FIELDS,
	PAID_LEAVES,
	judge,
	prepare,
	rule_set_for,
)

RED_COMPONENT = "Red Value"
GREEN_COMPONENT = "Green Value"
GROOMING_COMPONENT = "Grooming Red Value"
# ALV-521: overtime earned, as its own earning line, so the slip's Gross and Net
# match the salary report. The component is made by hand in the desk, like the
# other three, and until it exists the line is skipped and HR is told on the slip.
OVERTIME_COMPONENT = "Overtime Pay"

# The pay lines the engine owns, and the month-summary figure each one carries.
ENGINE_LINES = (
	(RED_COMPONENT, "red_deduction"),
	(GREEN_COMPONENT, "green_earning"),
	# Slice 066: the month's grooming reds, one line whatever the number of marks.
	(GROOMING_COMPONENT, "grooming_deduction"),
	(OVERTIME_COMPONENT, "overtime_earning"),
)


def _overtime_line_is_on():
	"""The Salary Component exists and is not disabled. Without it an Additional Salary
	for it is refused, and that refusal would undo the red, green and grooming lines too."""
	disabled = frappe.db.get_value("Salary Component", OVERTIME_COMPONENT, "disabled")
	return disabled is not None and not cint(disabled)

# ALV-752 (option B): the slip shows Basic for the whole month and takes each way pay was lost
# off as its own line. One Salary Component each, "Depends on Payment Days" off so Frappe never
# scales an amount we have already priced. Each line's figure is a field of the month summary,
# the same one the salary report shows.
ABSENCE_COMPONENT = "Absence"
SHORT_HOURS_COMPONENT = "Short Hours Deduction"
LATE_WINDOW_COMPONENT = "Late Window Deduction"
DOUBLE_COMPONENT = "Double Deduction"
HELD_COMPONENT = "Held Days (Not Paid Yet)"
UNPAID_LEAVE_COMPONENT = "Unpaid Leave"
NOT_ON_PAYROLL_COMPONENT = "Days Not On Payroll"
# The one earning: leave credits worth more than the leave days taken.
LEAVE_CREDIT_COMPONENT = "Leave Credit Pay"

# (component, abbreviation, month-summary figure). All deductions but the last.
ATTENDANCE_LINES = (
	(ABSENCE_COMPONENT, "ATABS", "absence_deduction"),
	(SHORT_HOURS_COMPONENT, "ATSHD", "short_hours_deduction"),
	(LATE_WINDOW_COMPONENT, "ATLWD", "late_window_deduction"),
	(DOUBLE_COMPONENT, "ATDBL", "double_deduction"),
	(HELD_COMPONENT, "ATHLD", "held_deduction"),
	(UNPAID_LEAVE_COMPONENT, "ATUPL", "unpaid_leave_deduction"),
	(NOT_ON_PAYROLL_COMPONENT, "ATNOP", "not_on_payroll_deduction"),
	(LEAVE_CREDIT_COMPONENT, "ATLCP", "leave_credit_earning"),
)
LINE_NAMES = tuple(c for c, _a, _f in ATTENDANCE_LINES)

# How the engine knows its own Additional Salary records: a standard field
# pointing at the rule set. Frappe HR only acts on ref_doctype for Gratuity and
# Leave Encashment, so this is safe, and a record HR typed by hand (no
# reference) is never touched.
ENGINE_REF = "Alvoraa Payroll Rule Set"


def credit_rows_for(rule_set, designation, cat, cls, month_days):
	"""Slice 063 (SEC-18): this month's rows of the days-present table for one
	person, as [(from, to, credits)], or None for everybody the table does not reach.

	All four must hold: the category earns no leave credit (Contract at DTC; a
	Permanent person keeps the office rule), the rule set has rows for the
	designation, the class gives credit, and the period is a 28 to 31 day month.
	No company or designation name is in code - the rows name their own.
	"""
	if not (designation and cat and not cat.earns_leave_credits and cls
	        and flt(cls.monthly_credits) > 0 and 28 <= month_days <= 31):
		return None
	length = "28-29" if month_days <= 29 else "30-31"
	rows = sorted((r.days_from, r.days_to, flt(r.credits)) for r in rule_set.leave_credit_rows
	              if r.designation == designation and r.month_length == length)
	return rows or None


def month_summary(employee, company, from_date, to_date, rule_set=None, ctx=None):
	"""Judge every day in the period for one employee, then add them up.

	Returns None where the company has no rule set switched on, which is every
	tenant but DTC and is not an error.
	"""
	rule_set = rule_set or rule_set_for(company)
	if not rule_set:
		return None
	ctx = ctx or prepare(rule_set, from_date, to_date)

	rows = frappe.get_all(
		"Attendance",
		filters={"docstatus": 1, "employee": employee,
		         "attendance_date": ("between", [from_date, to_date])},
		# ALV-351: the two confirm fields too, or `judge` never sees HR's
		# confirmed leaving time and a held day stays held on the report and
		# the slip for ever. Reprocess already reads them.
		fields=["name", "employee", "attendance_date", "status", "shift", "company",
		        "alvoraa_held_confirmed", "alvoraa_confirmed_out_time"]
		+ list(LEAVE_FIELDS),
		order_by="attendance_date asc", limit_page_length=0)
	verdicts = [judge(r, ctx) for r in rows]

	# Approved Paid Leaves days, from the same rows (slice 063). They are what
	# the credits are "used" for (U1 - a Leave Without Pay day is simply
	# unpaid) and they count toward the 15-day gate (E6). A half-day leave is
	# 0.5. Read here, once, so the slip, the desk report and the Leave page card
	# all get the same figure from the one call they share.
	paid_leave_days = sum(
		1.0 if r.status == "On Leave" else 0.5
		for r in rows
		if r.get("leave_type") == PAID_LEAVES
		and (r.status == "On Leave"
		     or (r.status == "Half Day" and r.get("leave_application"))))

	emp = frappe.db.get_value(
		"Employee", employee,
		["designation"] + [f for f in (rule_set.leave_class_field, rule_set.category_field,
		                               rule_set.grade_field) if f], as_dict=True) or {}

	leave_class = str(emp.get(rule_set.leave_class_field) or "").strip() \
		if rule_set.leave_class_field else ""
	category = str(emp.get(rule_set.category_field) or "").strip().lower() \
		if rule_set.category_field else ""
	grade = str(emp.get(rule_set.grade_field) or "").strip() \
		if rule_set.grade_field else ""

	cls = next((c for c in rule_set.leave_classes
	            if (c.leave_class or "").strip() == leave_class), None)
	cat = next((c for c in rule_set.categories
	            if (c.category or "").strip().lower() == category), None)
	rate = next((r for r in rule_set.mark_rates
	             if (r.grade or "").strip() == grade), None)

	basic = flt(frappe.db.get_value(
		"Salary Structure Assignment",
		{"employee": employee, "docstatus": 1, "from_date": ("<=", to_date)},
		"base", order_by="from_date desc"))

	# month_days is the length of the PERIOD. It only feeds the leave-credit table and its
	# 28-31 day gate; the daily rate is priced per calendar month inside summarise_month
	# (GBL-02, ALV-518).
	month_days = date_diff(to_date, from_date) + 1

	# Slice 066 (SEC-2, SEC-9): grooming reds are charged by DISTINCT day, so two
	# marks on one date are one day, and never on a day the attendance says was a
	# full-day leave or absence (a leave approved after the mark). Half Day is
	# charged. Only the slip's own employee is read.
	# With grooming switched off (grooming.is_on) there is no grooming line.
	not_charged = {str(r.attendance_date) for r in rows if r.status in ("On Leave", "Absent", "Held")}
	grooming_days = min(len({str(d) for d in frappe.get_all(
		"Grooming Mark",
		filters={"employee": employee, "docstatus": 1,
		         "mark_date": ("between", [from_date, to_date])},
		pluck="mark_date")} - not_charged), grooming.MONTH_MAX) if grooming.is_on() else 0

	designation = emp.get("designation") or ""
	table = credit_rows_for(rule_set, designation, cat, cls, month_days)
	summary = summarise_month(
		verdicts,
		basic=basic,
		month_days=month_days,
		day_dates=[getdate(r.attendance_date) for r in rows],
		pay_date=getdate(to_date),
		approved_leave_days=paid_leave_days,
		earns_leave_credits=(cat.earns_leave_credits if cat else True),
		period_days=(cls.period_days if cls else 0),
		credit_per_period=(cls.credit_per_period if cls else 0),
		monthly_cap=(cls.monthly_credits if cls else 0),
		threshold_days=int(rule_set.leave_threshold_days or 0),
		accrual_month_days=int(rule_set.accrual_month_days or 30),
		credit_rows=table,
		credit_designation=designation,
		earns_marks=(cat.earns_marks if cat else True),
		free_reds=int(rule_set.free_reds_per_month or 0),
		mark_rate=(rate.amount_per_mark if rate else 0),
		grooming_days=grooming_days,
	)
	# [ASSUMPTION: DTC's payroll periods are calendar months] A period of another
	# length for a person the table would reach gives no leave, and says so.
	if designation and not 28 <= month_days <= 31 and any(
			r.designation == designation for r in rule_set.leave_credit_rows):
		summary.notes.append("The days-present table covers months of 28 to 31 days; this "
		                     "period is {0} days, so it gave no leave.".format(month_days))
	return summary


def _set_additional_salary(slip, component, amount, payroll_date, rule_set):
	"""One engine-made Additional Salary per person, line and month. Replaced, never added.

	Replaced matters more than it looks. A reprocess re-runs the same period,
	and a second record would stack on the first: two saves, twice the red
	deduction. So:

	  the same amount already there   -> nothing is written (safe to save twice)
	  a different amount             -> the old record is cancelled and a new
	                                    one is made, amended from it, so the
	                                    change leaves a trail
	  nothing owed any more          -> the old record is cancelled

	Only records the engine made are looked at (ENGINE_REF). A line HR typed by
	hand is not the engine's to change.
	"""
	amount = flt(amount, 2)
	existing = frappe.get_all(
		"Additional Salary",
		filters={"employee": slip.employee, "salary_component": component,
		         "payroll_date": ("between", [slip.start_date, slip.end_date]),
		         "docstatus": 1, "disabled": 0, "ref_doctype": ENGINE_REF},
		fields=["name", "amount", "payroll_date"],
		order_by="creation desc")

	keep, old = None, None
	for row in existing:
		if (keep is None and amount and flt(row.amount, 2) == amount
				and getdate(row.payroll_date) == getdate(payroll_date)):
			keep = row.name
			continue
		doc = frappe.get_doc("Additional Salary", row.name)
		doc.flags.ignore_permissions = True
		doc.cancel()
		old = old or row.name

	if keep or not amount:
		return keep

	doc = frappe.get_doc({
		"doctype": "Additional Salary",
		"employee": slip.employee,
		"company": slip.company,
		"currency": slip.currency,
		"salary_component": component,
		"type": frappe.db.get_value("Salary Component", component, "type"),
		"amount": amount,
		"payroll_date": payroll_date,
		"overwrite_salary_structure_amount": 1,
		"ref_doctype": ENGINE_REF,
		"ref_docname": rule_set.name,
		"amended_from": old,
	})
	doc.flags.ignore_permissions = True
	doc.insert()
	doc.submit()
	return doc.name


def _payroll_date(slip):
	"""The slip's last day, or the relieving date when that comes first."""
	payroll_date = getdate(slip.end_date)
	relieving = frappe.db.get_value("Employee", slip.employee, "relieving_date")
	if relieving and getdate(relieving) < payroll_date:
		payroll_date = getdate(relieving)
	return payroll_date


def _engine_line_rows(doc, components=None):
	"""The slip rows that are the engine's own attendance lines: on one of the line components and
	pointing at an Additional Salary this engine wrote (cancelled ones too, a row can outlive its
	record). A line HR typed, or one Frappe HR wrote (Leave Encashment), is not ours: it is
	neither taken out of Net as ours nor allowed to stop the slip (Frappe puts its row back on every
	calculation, so the slip keeps it either way)."""
	components = components or LINE_NAMES
	rows = [r for r in list(doc.get("earnings")) + list(doc.get("deductions"))
	        if r.salary_component in components and r.additional_salary]
	if not rows:
		return []
	ours = set(frappe.get_all("Additional Salary", filters={
		"name": ("in", [r.additional_salary for r in rows]), "ref_doctype": ENGINE_REF}, pluck="name"))
	return [r for r in rows if r.additional_salary in ours]


def _drop_stale_rows(doc, live):
	"""Frappe keeps a slip row that points at an Additional Salary even after that record is
	cancelled, so the old figure would stay beside the new one. Drop every engine-line row
	that is not the live record's. `live` is {component: live record name or None}."""
	stale = {id(r) for r in _engine_line_rows(doc, set(live)) if r.additional_salary != live[r.salary_component]}
	for table in ("earnings", "deductions"):
		doc.set(table, [r for r in doc.get(table) if id(r) not in stale])


def push_marks_to_additional_salary(slip, summary, rule_set):
	"""Put this month's engine lines (red, green) where the slip will find them.

	Dated on the slip's last day, or on the relieving date when that comes
	first: Frappe refuses a payroll date after somebody has left.
	"""
	payroll_date = _payroll_date(slip)
	overtime_on = _overtime_line_is_on()
	return {component: _set_additional_salary(slip, component, getattr(summary, figure),
	                                          payroll_date, rule_set)
	        for component, figure in ENGINE_LINES
	        if component != OVERTIME_COMPONENT or overtime_on}


def _apply_engine_lines(doc, summary, rule_set):
	"""Write the lines, or write none of them.

	A savepoint, because a failure half way (the old red cancelled, the new one
	refused) would leave the slip with no red line at all and say nothing. The
	slip is still saved with its paid days, as before, but with a comment HR
	can see, and the Error Log names the slip only.
	"""
	frappe.db.savepoint("alvoraa_engine_lines")
	if summary.overtime_earning and not _overtime_line_is_on():
		_note(doc, _(
			"This slip has overtime, but the Salary Component '{0}' does not exist or is "
			"disabled, so the overtime is not on it. Create it as an earning, then save "
			"this slip again.").format(OVERTIME_COMPONENT))
	try:
		live = push_marks_to_additional_salary(doc, summary, rule_set)
	except Exception:
		frappe.db.rollback(save_point="alvoraa_engine_lines")
		frappe.log_error(
			title="Red and green lines not applied to {0}".format(doc.name or "a slip"),
			message=frappe.get_traceback())
		_note(doc, _(
			"The red and green lines and the grooming line could not be updated on this slip, so they "
			"may be missing or out of date. Paid days are correct. See the Error "
			"Log, fix the cause, then save this slip again."))
		return

	_drop_stale_rows(doc, live)


# ── ALV-752: Basic for the whole month, every loss as its own line ───────────

def make_line_components():
	"""Create the eight Salary Components if missing. Never changes one that exists: a wrong one
	is named at the slip, which will not be submitted until it is fixed. Safe to run twice."""
	if not frappe.db.exists("DocType", "Salary Component"):
		return
	for name, abbr, figure in ATTENDANCE_LINES:
		if not frappe.db.exists("Salary Component", name):
			frappe.get_doc({"doctype": "Salary Component", "salary_component": name,
			                "salary_component_abbr": abbr,
			                "type": "Earning" if name == LEAVE_CREDIT_COMPONENT else "Deduction",
			                "depends_on_payment_days": 0}).insert()      # install and migrate run as Administrator


def _lines_owed(summary):
	"""The line components this month actually needs, by name."""
	return [name for name, _abbr, figure in ATTENDANCE_LINES if flt(getattr(summary, figure), 2)]


def _line_problems(summary):
	"""One sentence per owed line component that is missing, disabled, the wrong kind, scaled by
	payment days (which would shrink an amount we already priced), or left out of the totals. A component this month does not
	use is not looked at, so one that is wrong on a site never blocks a slip that does not need it."""
	owed = _lines_owed(summary)
	rows = {r.name: r for r in frappe.get_all(
		"Salary Component", filters={"name": ("in", owed)},
		fields=["name", "type", "disabled", "depends_on_payment_days",
		        "do_not_include_in_total", "statistical_component"])}
	problems = []
	for name in owed:
		want = "Earning" if name == LEAVE_CREDIT_COMPONENT else "Deduction"
		r = rows.get(name)
		if not r:
			problems.append(_("the Salary Component '{0}' does not exist. Create it as a {1}").format(name, _(want)))
		elif (r.disabled or r.type != want or cint(r.depends_on_payment_days)
				or cint(r.do_not_include_in_total) or cint(r.statistical_component)):
			problems.append(_("the Salary Component '{0}' must be an enabled {1} with 'Depends on Payment Days', "
			                  "'Do Not Include in Total' and 'Statistical Component' all switched off").format(
				name, _(want)))
	return problems


def _whole_month_basic_row(doc, summary):
	"""The earnings row that is Basic, when this slip can show Basic for the whole month, else None.

	Only a slip for exactly one calendar month (a part month has no 'whole month'), and only
	the one earnings row, not made by an Additional Salary, whose full amount is the monthly
	Basic the engine priced the days at. Anything else keeps today's pay, which is already right."""
	if not (_is_whole_month(doc) and summary.daily_rate):
		return None
	end = getdate(doc.end_date)
	basic = flt(summary.daily_rate * days_in_month(end), 2)
	rows = [r for r in doc.get("earnings") if not r.additional_salary and flt(r.default_amount, 2) == basic]
	return rows[0] if len(rows) == 1 else None


def _split_shortfall(summary, shortfall, tolerance):
	"""{component: rupees} for each line, taking `shortfall` (Basic for the month less the Basic
	this slip paid today) exactly. A deduction is positive; the leave credit is negative.

	Each figure is rounded to the paisa, so they differ from the shortfall by a few paise. The
	largest line carries that difference, so Net stays exactly what it is today. A difference
	over `tolerance` means the lines do not explain the loss: stop rather than guess. The messages
	carry no rupee figure: they reach the Error Log, which a role with no right to the slip can read."""
	lines = {}
	for name, _abbr, figure in ATTENDANCE_LINES:
		value = flt(getattr(summary, figure), 2)
		if value:
			lines[name] = -value if name == LEAVE_CREDIT_COMPONENT else value
	diff = flt(shortfall - sum(lines.values()), 2)
	if abs(diff) > tolerance:
		raise ValueError("The attendance lines do not add up to the Basic this slip lost.")
	if diff:
		if not lines:
			raise ValueError("Basic was lost but no attendance line explains it.")
		biggest = max(lines, key=lambda k: abs(lines[k]))
		new = flt(lines[biggest] + diff, 2)
		if new * lines[biggest] <= 0:
			raise ValueError("The rounding difference is larger than the line '{0}'.".format(biggest))
		lines[biggest] = new
	return lines


def _write_lines(doc, lines, rule_set):
	"""Write each line as one engine Additional Salary (replaced, never added), cancel the ones
	no longer owed, and drop the slip rows of cancelled records. Returns whether any of our
	lines was live before, so a caller that wrote none knows the slip may need pricing again."""
	payroll_date = _payroll_date(doc)
	owed = {c for c in LINE_NAMES if c in lines}
	existing = set(frappe.get_all(
		"Additional Salary",
		filters={"employee": doc.employee, "salary_component": ("in", LINE_NAMES),
		         "payroll_date": ("between", [doc.start_date, doc.end_date]),
		         "docstatus": 1, "disabled": 0, "ref_doctype": ENGINE_REF},
		pluck="salary_component"))
	live = {c: _set_additional_salary(doc, c, abs(lines.get(c, 0)), payroll_date, rule_set)
	        for c in LINE_NAMES if c in owed | existing}
	live.update({c: None for c in LINE_NAMES if c not in live})
	_drop_stale_rows(doc, live)
	return bool(existing)


def _tolerance(summary):
	"""How far the lines may be from the engine's Basic: today's own rounding of paid days
	(2 places, so up to half a hundredth of a day) and a few paise."""
	return flt(0.005 * summary.daily_rate + 0.05, 2)


def _net_without_lines(doc):
	"""Net pay as the slip's old pricing gives it: the slip's Net with any attendance line left
	from an earlier save taken back out, since the old pricing has none."""
	return flt(flt(doc.net_pay) + sum(
		(-1 if r.salary_component == LEAVE_CREDIT_COMPONENT else 1) * flt(r.amount)
		for r in _engine_line_rows(doc)), 2)


def _is_whole_month(doc):
	start, end = getdate(doc.start_date), getdate(doc.end_date)
	return start == get_first_day(start) and end == get_last_day(start)


def lines_on(rule_set):
	"""Whether this company's rule set shows pay losses as lines on the slip. Off is the default
	and means the slip is priced exactly as before ALV-752."""
	return bool(rule_set and cint(rule_set.get("show_pay_losses_as_lines")))


class LinesStuck(frappe.ValidationError):
	"""The fallback itself failed. Raised so the save stops: a draft must never be saved with a
	Net pay the guard has refused."""


def _take_lines_back(doc, rule_set):
	"""Cancel the engine's lines on this slip, inside a savepoint. If that fails the half-writes are
	undone and the save stops (LinesStuck): a draft is never saved with lines it could not take back."""
	frappe.db.savepoint("alvoraa_old_pricing")
	try:
		_write_lines(doc, {}, rule_set)
	except Exception:
		frappe.db.rollback(save_point="alvoraa_old_pricing")
		frappe.log_error(title="Attendance lines not taken back on {0}".format(doc.name or "a slip"),
		                 message=frappe.get_traceback())
		frappe.throw(_("{0}: this slip's attendance deduction lines could not be taken back, so it was not "
		               "saved with a Net pay that is not checked. Nothing was changed. Save it again; if it "
		               "repeats, ask your administrator to read the Error Log entry 'Attendance lines not "
		               "taken back on {1}'.").format(doc.employee_name or doc.employee, doc.name or _("(new)")),
		         exc=LinesStuck)


def _keep_old_pricing(doc, rule_set, basic_row, why):
	"""Leave this slip priced as before the change: none of our lines, Basic scaled by payment days.
	Pay is right; HR is told in plain words why the lines are not there."""
	_take_lines_back(doc, rule_set)
	if basic_row and basic_row in doc.get("earnings"):
		basic_row.depends_on_payment_days = 1
	doc.calculate_net_pay()
	_note(doc, why)


def _show_whole_basic(doc, summary, rule_set, basic_row, old_net):
	"""Basic for the whole month, and each loss as its own line, with Net exactly as it was.

	Runs after the slip has been priced as before (`basic_row` is then Basic as paid for the
	days counted, `old_net` that pricing's Net). Net pay must come out to the paisa the same:
	if the lines cannot be written, or Net moves for ANY reason (another pay line worked out
	from Basic, a rounding the lines cannot carry), the slip stays priced as before, with no
	lines, and HR is told why. Pay is therefore never different from the old pricing."""
	if basic_row and basic_row not in doc.get("earnings"):
		# Frappe drops a Basic worth nothing (nobody present all month). Put it back: the whole
		# month's Basic is what is shown, and the loss is all of it.
		basic_row = doc.append("earnings", {
			f: basic_row.get(f) for f in ("salary_component", "abbr", "default_amount", "do_not_include_in_total",
			                              "is_tax_applicable", "exempted_from_income_tax", "statistical_component")
			if basic_row.get(f) is not None})
		basic_row.depends_on_payment_days = 1
		basic_row.amount = 0
	if not basic_row:
		if _write_lines(doc, {}, rule_set):
			doc.calculate_net_pay()
		if summary.daily_rate and _is_whole_month(doc):
			_note(doc, _("This slip has no Basic row equal to the monthly Basic, so the attendance "
			             "deductions are not shown as separate lines. Pay is as before."))
		return
	problems = _line_problems(summary)
	if problems:
		_keep_old_pricing(doc, rule_set, basic_row, _(
			"This slip could not show Basic for the whole month with its deductions as lines, because "
			"{0}. Pay is as before. Fix it, then save this slip again; it cannot be submitted until "
			"then.").format("; ".join(problems)))
		return
	frappe.db.savepoint("alvoraa_attendance_lines")
	try:
		lines = _split_shortfall(summary, flt(basic_row.default_amount, 2) - flt(basic_row.amount, 2),
		                         _tolerance(summary))
		_write_lines(doc, lines, rule_set)
	except Exception:
		frappe.db.rollback(save_point="alvoraa_attendance_lines")
		frappe.log_error(
			title="Attendance lines not applied to {0}".format(doc.name or "a slip"),
			message=frappe.get_traceback())
		_keep_old_pricing(doc, rule_set, basic_row, _(
			"The attendance deduction lines could not be worked out for this slip, so Basic is not "
			"shown for the whole month. Pay is as before. See the Error Log, fix the cause, then save "
			"this slip again."))
		return
	basic_row.depends_on_payment_days = 0
	doc.calculate_net_pay()
	if flt(doc.net_pay, 2) != old_net:
		_keep_old_pricing(doc, rule_set, basic_row, _(
			"Another pay line on this slip is worked out from Basic, so showing Basic for the whole "
			"month would have changed Net pay. The slip keeps the old pricing (Basic for the days "
			"counted) and has no attendance deduction lines. Pay is as before."))


def check_attendance_lines_before_submit(doc, method=None):
	"""doc_events before_submit (ALV-752). Fails closed: a slip that shows Basic for the whole month
	is submitted only if the lines beside it take back exactly what Basic lost.

	Checked from the engine's own figure, not from the draft: Basic as shown, less the deduction
	rows, plus the leave credit row, must equal the month's Basic earned. A slip that can show
	Basic whole but does not (a line missing, a figure changed since it was saved) would pay too
	much or too little, so it is refused with what to do. A slip kept on the old pricing, with no
	lines and Basic as the days earned it, is right as it stands and is let through - unless a
	component it needed is wrong, which is refused so HR fixes it."""
	rule_set = rule_set_for(doc.company)
	if not rule_set:
		return
	if not lines_on(rule_set):
		# Switched off after this draft was saved with lines: its figures were checked with the lines
		# on, so it is not submitted as it stands. Saving takes the lines back and prices it as before.
		if _engine_line_rows(doc):
			frappe.throw(_("{0}: this slip still carries attendance deduction lines, but the company has "
			               "switched them off. Save the slip again first, then submit.").format(
				doc.employee_name or doc.employee))
		return
	summary = month_summary(doc.employee, doc.company, doc.start_date, doc.end_date, rule_set)
	if summary is None:
		return
	who = doc.employee_name or doc.employee
	row = _whole_month_basic_row(doc, summary)
	carried = _engine_line_rows(doc)
	if not row:
		if carried:
			frappe.throw(_("{0}: this slip still carries attendance deduction lines, but its Basic is not shown "
			               "for the whole month. Save the slip again, then submit.").format(who))
		return
	problems = _line_problems(summary)
	if problems:
		frappe.throw(_("{0}: Basic is for the whole month, so each deduction must be its own line, but {1}. "
		               "Fix it, save the slip again, then submit.").format(who, "; ".join(problems)))
	engine = set(frappe.get_all(
		"Additional Salary",
		filters={"employee": doc.employee, "salary_component": ("in", LINE_NAMES), "docstatus": 1,
		         "disabled": 0, "ref_doctype": ENGINE_REF, "payroll_date": ("between", [doc.start_date, doc.end_date])},
		pluck="name"))
	if (not carried and not engine and cint(row.depends_on_payment_days)
			and abs(flt(row.amount, 2) - flt(summary.earning_basic, 2)) <= _tolerance(summary)):
		return                      # kept on the old pricing (see _show_whole_basic): Basic is what the days earned
	signed = sum((-1 if r.salary_component == LEAVE_CREDIT_COMPONENT else 1) * flt(r.amount, 2) for r in carried)
	effective = flt(row.amount, 2) - signed
	if (cint(row.depends_on_payment_days) or {r.additional_salary for r in carried} != engine
			or abs(effective - flt(summary.earning_basic, 2)) > _tolerance(summary)):
		frappe.throw(_("{0}: the attendance deduction lines on this slip do not match the month's attendance, so "
		               "it was not submitted. Save the slip again so they are worked out afresh, then "
		               "submit.").format(who))
	# Net must still be what the old pricing pays, worked out now from the structure as it stands now
	# (not from the saved draft, which a structure changed since could have left behind). On a copy,
	# so the slip being submitted is not touched: same steps as at save, Basic by payment days with
	# our lines taken back out. Frappe drops a Basic worth nothing, so the copy's row is not needed after.
	probe = frappe.get_doc(doc.as_dict())
	_whole_month_basic_row(probe, summary).depends_on_payment_days = 1
	probe.calculate_net_pay()
	if flt(doc.net_pay, 2) != _net_without_lines(probe):
		frappe.throw(_("{0}: showing Basic for the whole month would change this slip's Net pay now, so it was "
		               "not submitted. Save the slip again so the pay is worked out afresh, then "
		               "submit.").format(who))


def _slip_working_days(summary, end_date):
	"""The divisor Frappe's own Basic uses (base x payment_days / total_working_days),
	chosen so the slip's Basic equals the engine's `earning_basic` (ALV-518).

	A slip inside one calendar month: that month's length, as the report uses. A
	slip over two months prices each day at its own month, so the divisor is the one
	that gives the same Basic (rounded to 3 places, the slip's float precision: under
	a rupee out on a Basic of 22,000)."""
	month = days_in_month(getdate(end_date))
	if not (summary.earning_basic and summary.paid_days and summary.daily_rate):
		return month
	effective = summary.paid_days * summary.daily_rate * month / summary.earning_basic
	return month if abs(effective - month) < 1e-6 else flt(effective, 3)


def on_salary_slip_validate(doc, method=None):
	"""doc_events hook. Replace Frappe's paid days with the rules engine's.

	Runs after Frappe has already worked the slip out, so the figures are set
	and then the calculation is re-run over them.

	Wrapped, because a rules problem must never stop a payslip being saved. A
	slip that cannot be produced is a person who cannot be paid; a slip with
	Frappe's own figures is at least a slip somebody can look at. The failure
	goes to the Error Log and the reprocess picks it up once the rule set is
	fixed.
	"""
	try:
		# Right for a slip being SUBMITTED, too: Frappe validates again after it has set
		# docstatus to 1 (it never validates an already-paid slip), so a docstatus other
		# than 0 here only means "being submitted now". Its paid days are put back by
		# restore_draft_pay_before_submit, not repriced here.
		if doc.docstatus != 0:
			return
		rule_set = rule_set_for(doc.company)
		if not rule_set:
			return

		summary = month_summary(doc.employee, doc.company,
		                        doc.start_date, doc.end_date, rule_set)
		if not summary:
			return

		doc.total_working_days = _slip_working_days(summary, doc.end_date)
		doc.payment_days = flt(summary.paid_days, 2)
		doc.absent_days = summary.days_absent
		# Before the calculation, so it picks the lines up in this same save.
		_apply_engine_lines(doc, summary, rule_set)
		# ALV-752: price the slip as before first (its Basic is what the person is paid for the
		# days counted), then show Basic for the whole month with the losses as their own lines.
		basic_row = _whole_month_basic_row(doc, summary)
		if basic_row:
			basic_row.depends_on_payment_days = 1
		doc.calculate_net_pay()
		if lines_on(rule_set):
			_show_whole_basic(doc, summary, rule_set, basic_row, _net_without_lines(doc))
		elif _engine_line_rows(doc):
			# The tick was switched off after this draft was saved with lines: take them back, so
			# the slip is priced exactly as it was before the lines existed.
			_take_lines_back(doc, rule_set)
			doc.calculate_net_pay()
		# Frappe worked these out in its own validate, from ITS net pay. The
		# portal shows year_to_date straight off the slip.
		doc.compute_year_to_date()
		doc.compute_month_to_date()
		doc.compute_component_wise_year_to_date()

		if summary.days_held:
			_note(doc, _held_note(summary, lines_on(rule_set)))
	except LinesStuck:
		raise
	except Exception:
		frappe.log_error(
			title="Payroll rules could not price {0}".format(doc.name or "a slip"),
			message=frappe.get_traceback())


def _refuse_a_draft_older_than_a_waiver(doc, draft, label):
	"""ALV-730. The draft's paid days are what gets paid. If a waive-off for a day in this slip was approved after
	the draft was last saved (the refresh at approval failed), the draft still carries the charge: refuse it,
	and say how to get it right. One query, and only for a company with a rule set (the caller has returned
	before this for any other)."""
	try:
		hit = frappe.db.get_value(
			"Alvoraa Attendance Waiver",
			{"employee": doc.employee, "status": "Waived", "attendance_date": ("between", [doc.start_date, doc.end_date]),
			 "decided_on": (">", draft.modified)},
			["name", "attendance_date"], as_dict=True)
	except Exception as e:
		if not frappe.db.is_table_missing(e):         # code deployed, migrate not finished: there is no waiver
			raise
		return
	if hit:
		frappe.throw(_("{0} was not submitted: a waive-off for {1} was approved after this slip was last saved, so "
		               "its pay is out of date. Open the slip, save it again so it is priced afresh, then submit.").format(
			label, formatdate(hit.attendance_date)))


def restore_draft_pay_before_submit(doc, method=None):
	"""doc_events before_submit, FIRST in the list (ALV-734). Pay what HR saw.

	Frappe validates a slip again as it is submitted and works the paid days out afresh
	by its own plain count. The validate hook above prices a draft only, so the engine's
	figure was lost at submit and the person was overpaid. Here the saved draft's paid
	days are put back and the pay is worked out again from them. Nothing is repriced.

	A company with no enabled rule set returns at the first statement. Every refusal is
	a ValidationError, so Payroll Entry skips that one slip and submits the rest. An
	unexpected error also refuses the slip: letting it through would pay Frappe's figure.
	"""
	rule_set = rule_set_for(doc.company)
	if not rule_set:
		return
	label = _("Salary Slip {0} for {1} ({2})").format(
		doc.name or _("(new)"), doc.employee_name or doc.employee, doc.employee)
	try:
		draft = doc.get_doc_before_save()
		if not draft:
			frappe.throw(_("{0}, {1} to {2}, was not saved as a draft, so the pay rules have not "
			               "priced it. Save it as a draft, check the figures, then submit.").format(
				label, doc.start_date, doc.end_date))
		if (draft.employee, str(draft.start_date), str(draft.end_date)) != (
				doc.employee, str(doc.start_date), str(doc.end_date)):
			frappe.throw(_("{0}: the dates are now {1} to {2} but the saved draft was priced for "
			               "{3} to {4}, so the pay rules have not priced these dates. Save the slip, "
			               "check the figures, then submit.").format(
				label, doc.start_date, doc.end_date, draft.start_date, draft.end_date))
		_refuse_a_draft_older_than_a_waiver(doc, draft, label)
		fields = ("payment_days", "total_working_days", "absent_days")
		if all(flt(doc.get(f), 3) == flt(draft.get(f), 3) for f in fields):
			return
		for f in fields:
			doc.set(f, draft.get(f))
		doc.calculate_net_pay()
		doc.compute_year_to_date()
		doc.compute_month_to_date()
		doc.compute_component_wise_year_to_date()
	except frappe.ValidationError:
		raise
	except Exception:
		frappe.log_error(
			title="Pay could not be restored on {0}".format(doc.name or "a slip"),
			message=frappe.get_traceback(),
			# Kept through the rollback: the throw below undoes this request's
			# writes, and the message tells HR to read this very entry.
			defer_insert=True)
		frappe.throw(_("{0} was not submitted: its saved pay could not be checked. Nothing was "
		               "changed. Try again; if it repeats, ask your administrator to read the "
		               "Error Log entry 'Pay could not be restored on {1}'.").format(
			label, doc.name or _("(new)")))


def check_grooming_before_submit(doc, method=None):
	"""doc_events before_submit (slice 066, SEC-9 and D2). Fails closed.

	The validate hook prices a slip only while it is a draft. A mark made or
	removed after the last save would otherwise be submitted at the old figure.
	So the month is priced again - the same `month_summary`, one definition of
	the price - and the submit is refused if the slip's grooming line differs.
	Payroll Entry submits slips one by one and carries on past a refused one.
	"""
	rule_set = rule_set_for(doc.company)
	if not rule_set:
		return
	if not grooming.is_on():
		# Off: no grooming line is priced, so an open "Ask HR" holds nothing. But
		# a draft saved while grooming was on still carries the engine's line,
		# and nobody can contest that fine now (switch review S-1). Saving the
		# slip again drops it.
		lines = [r.additional_salary for r in doc.get("deductions") or []
		         if r.salary_component == GROOMING_COMPONENT and r.additional_salary]
		if lines and frappe.db.exists("Additional Salary", {"name": ("in", lines),
		                                                   "ref_doctype": ENGINE_REF}):
			frappe.throw(_("Grooming reds are switched off. Save this slip again to drop the "
			               "grooming line."))
		return
	# A fine deducted with the person's question unread is the show-cause risk
	# (brief, Decisions (3)). A manager's raise adds no money and holds nothing.
	asked = frappe.get_all("Grooming Mark", filters={
		"employee": doc.employee, "docstatus": 1, "asked_on": ("is", "set"),
		"kept_on": ("is", "not set"), "mark_date": ("between", [doc.start_date, doc.end_date])},
		fields=["mark_date"], order_by="mark_date asc", limit_page_length=1)
	if asked:
		first = (doc.employee_name or "").split(" ")[0] or doc.employee
		frappe.throw(_("{0} asked HR to look at the grooming red on {1}. Keep or remove it "
		               "first.").format(first, getdate(asked[0].mark_date).strftime("%-d %b")))
	summary = month_summary(doc.employee, doc.company, doc.start_date, doc.end_date, rule_set)
	if summary is None:
		return
	# Compare the ENGINE'S RECORD with the marks, not the slip row (architect
	# review M-1). Frappe HR scales an Additional Salary row by payment days when
	# the component "depends on payment days", and rounds it when the component
	# rounds - so the row can rightly differ from the marks' price, and comparing
	# the row would refuse the slip for ever. What must agree is the engine-made
	# Additional Salary (the price of the marks) and the slip must carry that
	# record's row.
	engine = frappe.get_all("Additional Salary", filters={
		"employee": doc.employee, "salary_component": GROOMING_COMPONENT, "docstatus": 1,
		"ref_doctype": ENGINE_REF, "payroll_date": ("between", [doc.start_date, doc.end_date])},
		fields=["name", "amount"])
	priced = sum(flt(a.amount) for a in engine)
	carried = {r.additional_salary for r in doc.get("deductions") or []
	           if r.salary_component == GROOMING_COMPONENT}
	if (flt(priced, 2) != flt(summary.grooming_deduction, 2)
			or any(a.name not in carried for a in engine)):
		frappe.throw(_("Grooming marks changed since this slip was saved. Save it again."))


def _note(doc, text):
	"""Keep a note for HR until the slip is saved (see post_slip_notes)."""
	doc.flags.alvoraa_notes = (doc.flags.alvoraa_notes or []) + [text]


def post_slip_notes(doc, method=None):
	"""doc_events on_update. Post the notes the validate hook kept.

	During validate a NEW slip is not in the database, and a comment pointing
	at it is refused ("Could not find Reference Name"). So notes wait here.
	"""
	for text in doc.flags.alvoraa_notes or []:
		doc.add_comment("Comment", text)
	doc.flags.alvoraa_notes = None


def _held_note(summary, with_lines=False):
	note = (
		"{0} day(s) are held for a missing check-out and are NOT in these paid "
		"days. Each is neither paid nor deducted until the missing time is supplied "
		"and HR approves it. A day approved after this slip is final is paid by hand "
		"today: nothing adds it to a later slip."
	).format(summary.days_held)
	if with_lines:
		note += (" Where Basic is shown for the whole month, the held days are held back as the "
		         "line 'Held Days (Not Paid Yet)'; it is not a fine.")
	return note
