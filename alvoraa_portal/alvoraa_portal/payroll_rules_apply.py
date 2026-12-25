"""Reads a day out of Frappe, asks the engine, writes the verdict back.

This is the only part of the rules that knows what a DocType is. The judgment
itself lives in `payroll_rules.evaluate_day`, which touches no database and is
tested against the client's own worked examples. Keeping the two apart is what
lets the rules be tested at all.

TWO THINGS THIS FILE IS CAREFUL ABOUT.

  It does nothing unless a rule set exists for the company and is switched on.
  Every other tenant on this image has no rule set, so for them these functions
  return without a single write. That is how one engine serves every tenant
  without a branch per client, and it is worth stating plainly because the
  failure mode - a tenant silently acquiring DTC's slab table - would be found
  in a payslip rather than in a test.

  It fetches per day, but accepts what a caller already has. A month of 312
  employees is 9,000 days; looking up the rule set, the special-day list and
  the shift once per day would be 27,000 queries. `prepare` builds that once
  and every call takes it as an argument.

Nothing here decides pay. It records what the rules say about a day, on the day.
The monthly roll-up and the salary slip read these figures later.
"""

import frappe
from frappe.utils import add_days, get_datetime, getdate, now

from alvoraa_portal.payroll_rules import break_gaps, evaluate_day, minutes_on_break, punch_minutes, shift_span

# Values of a tenant's double-deduction field that mean "yes, double it".
# Frappe Select fields store the label, so a tenant may have Yes/No, 1/0 or
# YES/NO. Anything else is read as no, which is the safer default: failing to
# double is an underpayment the employee will not complain about, while
# doubling by mistake takes money from somebody who was not expected to work.
DOUBLE_YES = {"yes", "1", "true", "y"}

# Green eligibility, as the tenant's Select field spells it.
GREEN_MORNING = {"", "morning green", "both"}
GREEN_NIGHT = {"night green", "both"}

# Slice 094: the rule set's Green Rule For Overtime. "Stack" (or blank) is what
# slice 091 built and what is live on main, so only this one word changes pay.
OVERTIME_REPLACES_NIGHT_GREEN = "Replace night green"

# An employee eligibility field reads as NO when it is blank (Surbhi, 29 Nov 2026).
# These are the other ways a Check, a Select or a Data field says the same thing.
NOT_ELIGIBLE_WORDS = {"", "0", "no", "false", "n", "none"}

# The fields the engine owns on Attendance. Listed once so a reprocess can
# clear them and nothing drifts out of step with the writer.
VERDICT_FIELDS = (
	"alvoraa_held",
	"alvoraa_attendance_percent",
	"alvoraa_slab_quarters",
	"alvoraa_extra_quarters",
	"alvoraa_special_day_doubled",
	"alvoraa_reds",
	"alvoraa_greens",
	"alvoraa_late_arrival",
	"alvoraa_early_departure",
	"alvoraa_rules_why",
	"alvoraa_evaluated_on",
)

# The Attendance fields `judge` needs to tell a half-day LEAVE from a short
# shift, and to see an approved half-day correction (slice 063). Every reader
# that hands rows to `judge` asks for these, so none can drift.
LEAVE_FIELDS = ("leave_type", "leave_application", "attendance_request")

# The leave type whose days are drawn from the month's credits (slice 063, D1).
# Found by its exact name, created by hand at DTC only.
PAID_LEAVES = "Paid Leaves"


def rule_set_for(company):
	"""The enabled rule set for a company, or None.

	None is the normal answer on every tenant that is not DTC, and it means
	every function here does nothing. Not an error.
	"""
	if not company:
		return None
	name = frappe.db.get_value("Alvoraa Payroll Rule Set",
	                           {"company": company, "enabled": 1}, "name")
	return frappe.get_cached_doc("Alvoraa Payroll Rule Set", name) if name else None


def _minutes(value):
	"""A Time field as minutes from midnight.

	Frappe hands a Time back as a timedelta from the database and as a string
	from a form, and both reach here.
	"""
	if value is None:
		return None
	if hasattr(value, "total_seconds"):
		return int(value.total_seconds() // 60)
	parts = str(value).split(":")
	return int(parts[0]) * 60 + int(parts[1])


def overtime_next_band_percent(rule_set):
	"""ALV-478: the rule set's "Pay The Next Overtime Band After (%)" as a whole number
	1 to 100. Blank is 100 (paid at the band time only). Raises ValueError for anything
	else, which the rule set's save turns into a plain-words refusal."""
	value = rule_set.get("overtime_next_band_percent")
	text = "" if value is None else str(value).strip()
	if not text:
		return 100
	if not text.isdigit() or not 1 <= int(text) <= 100:
		raise ValueError(text)
	return int(text)


def overtime_band_basis(rule_set):
	"""Slice 094: which column of the overtime table is the threshold.

	Blank is `Clock time`, which is what slice 091 built and what is live on main,
	so a rule set nobody has touched behaves exactly as it does today.
	"""
	from alvoraa_portal.payroll_rules import OVERTIME_BASES, OVERTIME_BASIS_CLOCK

	value = (rule_set.get("overtime_band_basis") or "").strip()
	if not value:
		return OVERTIME_BASIS_CLOCK
	if value not in OVERTIME_BASES:
		raise ValueError(value)
	return value


def overtime_bands(rule_set):
	"""The rule set's overtime table as [(value, total_quarters)], smallest first.

	What `value` means is the rule set's `overtime_band_basis` (slice 094), and
	`payroll_rules.overtime_band_edges` turns it into a clock time per employee:

	* `Clock time` - minutes from the SHIFT DAY's midnight, so 01:00 the next
	  morning (Next Day ticked) is 1500 - the same clock `punch_minutes` puts the
	  last punch on (ALV-402).
	* `Minutes after shift end` - `after_shift_minutes`, minutes past the shift end.
	* `Percent of shift` - `percent_of_shift`, a percent of the shift's length.

	Empty when the table is empty: no overtime.
	"""
	from alvoraa_portal.payroll_rules import (OVERTIME_BASIS_AFTER_SHIFT,
	                                          OVERTIME_BASIS_PERCENT_OF_SHIFT)

	basis = overtime_band_basis(rule_set)

	def value(row):
		if basis == OVERTIME_BASIS_AFTER_SHIFT:
			return int(row.get("after_shift_minutes") or 0)
		if basis == OVERTIME_BASIS_PERCENT_OF_SHIFT:
			return float(row.get("percent_of_shift") or 0)
		return _minutes(row.last_punch_at) + (1440 if row.next_day else 0)

	return sorted(
		((value(r), int(r.total_quarters or 0))
		 for r in (rule_set.get("overtime_bands") or [])),
		key=lambda band: band[0])


# The ONLY table-and-column pairs `_dated_windows` will put in a statement.
# `nfr-budget.md`: "String-built SQL is a defect, not a style preference." Both
# callers below pass literals, so nothing from a request can reach it today -
# this is here so that stays true when somebody adds a third caller.
DATED_TABLES = (("Alvoraa Green Eligibility", "eligibility"),
                ("Alvoraa Overtime Eligibility", "eligible"))


def _dated_windows(doctype, value_field, from_date=None, to_date=None, employee=None):
	"""Every dated row of `doctype` that could touch this period, by employee.

	Loaded once. Resolving per day would be a query per employee per day -
	9,000 of them for a month of 312 people - and these tables are small enough
	to hold whole.

	Two tables have this exact shape, for the same reason: the green grants
	(ALV-163) and the overtime rows (ALV-516). `doctype` and `value_field` are
	literals named inside this module and never reach here from a request, so
	putting them in the SQL is safe; the dates and the employee are bound.

	Returns {employee: [(from, to-or-None, value folded to lower case), ...]}.
	"""
	# ONE person, for the home banner. These tables have a row per employee, so
	# the unfiltered load is the whole headcount - 363 rows on DTC - fetched
	# to answer a question about one of them, on the page every employee
	# opens. A batch still asks for all of them by leaving it out.
	if (doctype, value_field) not in DATED_TABLES:
		raise ValueError(
			"{0}.{1} is not a dated eligibility table".format(doctype, value_field))
	one = " AND employee = %(employee)s" if employee else ""
	if from_date and to_date:
		# A row overlaps the window if it starts before the window ends and
		# ends after the window starts. An open-ended row has no to_date, so
		# it is caught by the OR below rather than by a filter.
		rows = frappe.db.sql("""
			SELECT employee, from_date, to_date, `{value}` AS `value`
			FROM `tab{doctype}`
			WHERE from_date <= %(to_date)s
			  AND (to_date IS NULL OR to_date >= %(from_date)s){one}
			ORDER BY employee, from_date""".format(
				value=value_field, doctype=doctype, one=one),
			{"to_date": to_date, "from_date": from_date,
			 "employee": employee}, as_dict=True)
	else:
		rows = [
			{"employee": r["employee"], "from_date": r["from_date"],
			 "to_date": r["to_date"], "value": r[value_field]}
			for r in frappe.get_all(
				doctype,
				filters={"employee": employee} if employee else None,
				fields=["employee", "from_date", "to_date", value_field],
				order_by="employee asc, from_date asc", limit_page_length=0)]

	windows = {}
	for r in rows:
		windows.setdefault(r["employee"], []).append(
			(getdate(r["from_date"]),
			 getdate(r["to_date"]) if r["to_date"] else None,
			 (r["value"] or "").strip().lower()))
	return windows


def _green_windows(from_date=None, to_date=None, employee=None):
	"""Every dated green grant that could touch this period, by employee."""
	return _dated_windows("Alvoraa Green Eligibility", "eligibility",
	                      from_date, to_date, employee)


def _overtime_windows(from_date=None, to_date=None, employee=None):
	"""Every dated overtime row that could touch this period, by employee.

	ALV-516. Slice 094 read a tick on the Employee record, which says what is
	true today and loses what was true in October. These rows say what was true
	on the day being judged, so a reprocess of October uses October's answer.
	"""
	return _dated_windows("Alvoraa Overtime Eligibility", "eligible",
	                      from_date, to_date, employee)


def prepare(rule_set, from_date=None, to_date=None, employee=None):
	"""Everything the per-day calls would otherwise look up 9,000 times.

	`employee` narrows the dated green grants to one person. Leave it out
	for a batch; pass it where the caller only ever asks about one, so a
	per-employee table is not read whole on a page every employee loads.
	"""
	special = set()
	if rule_set.special_day_holiday_list:
		special = {
			getdate(d) for d in frappe.get_all(
				"Holiday",
				filters={"parent": rule_set.special_day_holiday_list},
				pluck="holiday_date")
		}

	# (start, end, grace) per shift. Grace is None when the shift has nothing
	# to say about it.
	#
	# `enable_late_entry_marking` is what separates "this shift allows no
	# grace" from "nobody set this shift up". Both leave the minutes at 0 and
	# Frappe has no other way to tell them apart, so without reading the tick
	# every unconfigured shift would silently mean zero grace - a red mark for
	# arriving one minute late, for everybody on that shift.
	shifts = {}
	# ALV-823: how far each side of a shift a punch may be added, in the same
	# minutes. The guard on a held-day confirmed time.
	punch_windows = {}
	for s in frappe.get_all("Shift Type",
	                        fields=["name", "start_time", "end_time",
	                                "enable_late_entry_marking",
	                                "late_entry_grace_period",
	                                "begin_check_in_before_shift_start_time",
	                                "allow_check_out_after_shift_end_time"]):
		# ALV-679. A night shift ends on the NEXT day, so its end runs past 1440 -
		# the clock `punch_minutes` already puts the punches on. `shift_span` is
		# that rule, and it lives beside `punch_minutes` because the two have to
		# agree. ALV-690 moved it there: the employee's check-in banner needs the
		# same wrap and used to do without it, so the banner and the payslip
		# disagreed about this one shift.
		#
		# Applied HERE, where every consumer IN THIS ENGINE takes its shift numbers
		# from - `breaks_by_day`, `judge`, and through them the Daily Attendance
		# Workings report - and not at the subtraction that reported the fault.
		# Repairing the span alone would leave `shift_end` at 450 for every OTHER
		# test on this tuple, which compare it against a punch clock running to
		# 1890: nobody would ever be early, and the night green and overtime would
		# be earned every night-shift day. A held day would have become a wrongly
		# paid one.
		span = shift_span(_minutes(s.start_time), _minutes(s.end_time))
		if span is not None:
			shifts[s.name] = (span[0], span[1], shift_grace_of(s))
			punch_windows[s.name] = (
				span[0] - int(s.begin_check_in_before_shift_start_time or 0),
				span[1] + int(s.allow_check_out_after_shift_end_time or 0))

	return {
		"rule_set": rule_set,
		# Slice 188: what `judge` needs to read the waive-offs of this window, once and only if asked.
		"window": (from_date, to_date, employee),
		"slabs": list(rule_set.slabs),
		"special_days": special,
		"shifts": shifts,
		"punch_windows": punch_windows,
		# ALV-823. Off unless the rule set ticks it (also off on a site not yet migrated).
		"typed_times_count": bool(rule_set.get("judge_typed_times_like_punches")),
		"grace": int(rule_set.grace_minutes or 0),
		"multiplier": int(rule_set.special_day_multiplier or 1),
		"window_from": _minutes(rule_set.late_window_from),
		"window_to": _minutes(rule_set.late_window_to),
		"window_quarters": int(rule_set.late_window_extra_quarters or 0),
		# ALV-326. Off unless the rule set says; the last two can be overridden
		# per category, in `_employee_flags`.
		"shift_hours_only": bool(rule_set.get("count_shift_hours_only")),
		"late_quarter_after": int(rule_set.get("late_quarter_after_minutes") or 0),
		"break_allowance": int(rule_set.get("break_allowance_minutes") or 0),
		# ALV-768. 0 (a site not yet migrated) means no limit: judged exactly as before.
		"longest_break": int(rule_set.get("longest_break_minutes") or 0),
		"overtime_bands": overtime_bands(rule_set),
		"overtime_next_percent": overtime_next_band_percent(rule_set),
		# Slice 094. The basis decides what the band numbers mean; the rule decides
		# whether overtime sits on top of the night green or instead of it.
		"overtime_basis": overtime_band_basis(rule_set),
		"overtime_replaces_night": (rule_set.get("overtime_green_rule") or "")
		.strip() == OVERTIME_REPLACES_NIGHT_GREEN,
		"overtime_field": (rule_set.get("overtime_eligibility_field") or "").strip(),
		"night_for_all": bool(rule_set.get("night_green_for_everyone")),
		"window_field": (rule_set.late_window_employee_field or "").strip(),
		"double_field": (rule_set.double_deduction_field or "").strip(),
		"green_field": (rule_set.green_eligibility_field or "").strip(),
		"green_windows": _green_windows(from_date, to_date, employee),
		# ALV-516: who earned overtime ON THE DAYS BEING JUDGED, not today.
		"overtime_windows": _overtime_windows(from_date, to_date, employee),
		"class_field": (rule_set.leave_class_field or "").strip(),
		"category_field": (rule_set.category_field or "").strip(),
		"leave_threshold": int(rule_set.leave_threshold_days or 0),
		"class_credits": {
			(r.leave_class or "").strip(): float(r.monthly_credits or 0)
			for r in rule_set.leave_classes
		},
		# A category not listed takes the defaults: the standard grace, marks
		# on, leave on. So adding a category is how an exception is made, and
		# forgetting to add one cannot quietly strip somebody's marks.
		"categories": {
			(r.category or "").strip().lower(): {
				"grace_minutes": int(r.grace_minutes or 0),
				"earns_marks": bool(r.earns_marks),
				"earns_leave_credits": bool(r.earns_leave_credits),
				"doubles_deduction": bool(r.doubles_deduction),
				"late_quarter_after": int(r.get("late_quarter_after_minutes") or 0),
				"break_allowance": int(r.get("break_allowance_minutes") or 0),
			}
			for r in rule_set.categories
		},
	}


def shift_grace_of(shift_row):
	"""The grace a Shift Type allows on arrival, or None where it sets none.

	None means "this shift has nothing to say": Enable Late Entry Marking is not
	ticked, so the number beside it is not in use. A ticked shift with 0 means
	"no grace". Every screen and the pay engine read a shift through this one
	function (ALV-502).
	"""
	if not shift_row or not shift_row.get("enable_late_entry_marking"):
		return None
	return int(shift_row.get("late_entry_grace_period") or 0)


def _pick_grace(category_grace, shift_grace, default_grace, default_source="rule set"):
	"""THE grace rule: (minutes, where it came from). The pay engine and every
	screen decide through this one function (ALV-502), so they cannot drift.

	Category first (0 means "no override"), then the shift when it sets one,
	then the default: the rule set's number, or the organisation's where the
	company has no rule set.
	"""
	if category_grace:
		return int(category_grace), "category"
	if shift_grace is not None:
		return int(shift_grace), "shift"
	return int(default_grace or 0), default_source


def grace_for(employee, shift_row, rule_set, ctx=None, category=None):
	"""Minutes of grace on arrival for this employee, and where it came from
	("category", "shift", "rule set" or "organisation").

	`shift_row` is the day's Shift Type row (or None). `rule_set` is
	the company's enabled rule set, or None. With one, the answer is the engine's
	own (`ctx` is its `prepare` output, built once by a caller that asks many
	times). Without one, the organisation's default stands in for the rule set's
	number. The date is not an input: the engine reads the employee's current
	category and the shift's current grace, never a dated one. `category` is the
	employee's category value where the caller has already read it for a batch
	(`grace_resolver`); None means read it here.
	"""
	if not rule_set:
		# Surbhi, 30 Nov 2026: with NO rule set a shift's grace number counts on
		# screens even when Late Entry Marking is unticked (today's display, kept
		# on purpose). Screens only: the pay engine, which runs only with a rule
		# set, still ignores an unticked shift (`shift_grace_of`).
		from alvoraa_portal.attendance_analytics import org_late_grace
		own = int((shift_row or {}).get("late_entry_grace_period") or 0)
		return _pick_grace(None, own if own > 0 else None, org_late_grace(), "organisation")
	shift_grace = shift_grace_of(shift_row)
	ctx = ctx or prepare(rule_set, employee=employee)
	if category is None:
		category = _category_values([employee], ctx).get(employee, "")
	override = ctx["categories"].get(category, {})
	return _pick_grace(override.get("grace_minutes"), shift_grace, ctx["grace"])


def _category_values(employees, ctx):
	"""{employee: category, folded as the engine folds it}, one query for all of
	them. Empty where the rule set names no category field or it does not exist."""
	field = ctx["category_field"]
	if not (field and employees and frappe.get_meta("Employee").has_field(field)):
		return {}
	return {e.name: str(e.get(field) or "").strip().lower() for e in frappe.get_all(
		"Employee", filters={"name": ("in", list(employees))},
		fields=["name", field], limit_page_length=0)}


def grace_resolver(employees):
	"""`resolve(employee, shift_row) -> (minutes, source)` for a batch, with one
	rule set and one `prepare` per company and one answer per employee and shift.
	For the screens that decide "late" over a month or a team."""
	employees = list(employees)
	company_of = {e.name: e.company for e in frappe.get_all(
		"Employee", filters={"name": ("in", employees or [""])},
		fields=["name", "company"], limit_page_length=0)}
	by_company, memo = {}, {}
	# The count of queries is the number of companies, never the number of people.

	def resolve(employee, shift_row):
		key = (employee, bool((shift_row or {}).get("enable_late_entry_marking")),
		       int((shift_row or {}).get("late_entry_grace_period") or 0))
		if key not in memo:
			company = company_of.get(employee)
			if company not in by_company:
				rule_set = rule_set_for(company)
				ctx = prepare(rule_set, employee=employees[0] if len(employees) == 1 else None) \
					if rule_set else None
				members = [e for e, c in company_of.items() if c == company]
				by_company[company] = (rule_set, ctx,
				                       _category_values(members, ctx) if ctx else {})
			rule_set, ctx, categories = by_company[company]
			memo[key] = grace_for(employee, shift_row, rule_set, ctx,
			                      category=categories.get(employee, ""))
		return memo[key]

	return resolve


def _employee_flags(employee, date, ctx, shift_grace=None):
	"""The per-employee switches, read through the field names the rule set
	names rather than field names written into this file.

	A field the tenant has not created yet reads as absent, and the rule that
	depends on it simply does not fire. That is deliberate: DTC have not sent
	the employee-category mapping, so the CAT-06 exemption cannot be applied
	yet, and guessing it would be worse than leaving it off.

	`shift_grace` is the grace the employee's shift allows on arrival, or None
	where that shift does not set one. See the grace note below.
	"""
	wanted = [f for f in (ctx["window_field"], ctx["double_field"],
	                      ctx["green_field"], ctx["category_field"],
	                      ctx.get("overtime_field")) if f]
	meta = frappe.get_meta("Employee")
	present = [f for f in wanted if meta.has_field(f)]
	values = frappe.db.get_value("Employee", employee, present, as_dict=True) or {} \
		if present else {}

	def raw(fieldname):
		return str(values.get(fieldname) or "").strip().lower() if fieldname else ""

	# A dated grant wins over the Employee field. The field is what was true
	# the day somebody last edited it; the grant is what was true on THIS day,
	# which is the only thing a reprocess may use. Without this, re-running
	# October in December would apply December's eligibility to October.
	green = _green_on(employee, date, ctx) or raw(ctx["green_field"])
	# ALV-516: the same thing for overtime. None means no dated row covers this
	# day, so the Employee tick decides - see `overtime_eligible` below.
	overtime_said = _overtime_on(employee, date, ctx)
	# The category override, if this tenant has any and this employee matches
	# one. Falling through to the defaults is the safe direction: an unlisted
	# category keeps its marks rather than silently losing them.
	override = ctx["categories"].get(raw(ctx["category_field"]), {})

	# ── grace comes from the most specific place that has an answer ──────────
	#
	# 1. The employee's CATEGORY. Contract staff get a longer grace because of
	#    their contract, not because of their shift - they work the same shifts
	#    as everybody else, so letting a shift overrule it would quietly take
	#    the concession away the first time somebody edited that shift. A
	#    category grace of 0 means "no override", which is how an ordinary
	#    category leaves the decision to the shift.
	# 2. The employee's SHIFT, where it sets one. This is the number HR
	#    actually maintains, and the same number Frappe uses for its own Late
	#    Entry tick - so the two can no longer drift apart.
	# 3. The rule set's own number, as the fallback for a shift that sets none
	#    and for any tenant not using shift-level grace at all.
	#
	# Only arrival. Leaving early carries no grace in these rules (GBL-04
	# grants it on arrival only), so Shift Type's early exit grace is read
	# nowhere - using it would change DTC's rules rather than tidy them.
	grace = _pick_grace(override.get("grace_minutes"), shift_grace, ctx["grace"])[0]

	# ── WSD-05/06: whose quarters are doubled on a special day ───────────────
	#
	# The CATEGORY decides first. Settled 15 October 2026: nobody is exempt
	# except contract staff, and that follows from their employment type, which
	# every employee already carries. A yes/no box on each of 363 records would
	# be a second copy of a fact we hold correctly once.
	#
	# A category that says no means no, whatever any per-employee field says.
	# Otherwise the field decides, and a tenant that names no field doubles for
	# everybody.
	doubles = override.get("doubles_deduction", True)
	if doubles and ctx["double_field"]:
		doubles = raw(ctx["double_field"]) in DOUBLE_YES

	return {
		"grace_minutes": grace,
		# ALV-326: a category figure wins; 0 there means "use the rule set's",
		# the same convention as grace above.
		"late_quarter_after_minutes": override.get("late_quarter_after") or ctx["late_quarter_after"],
		"break_allowance_minutes": override.get("break_allowance") or ctx["break_allowance"],
		"earns_marks": override.get("earns_marks", True),
		# ── ATT-04: who the late window applies to ───────────────────────────
		#
		# No field named means EVERYBODY, which is how the doubling above has
		# always behaved. These two read the same blank and used to answer it
		# oppositely - the window fired for nobody - so a tenant who set a
		# window and no field got a rule that silently did nothing.
		#
		# Surbhi, 15 October 2026: it applies to everyone, and the employee's
		# shift timing is what decides whether it bites. That gate is
		# `_window_applies`, which skips any shift starting at or after the
		# window. Naming a field still narrows it, if a tenant ever wants to.
		"late_window_flagged": bool(values.get(ctx["window_field"]))
		if ctx["window_field"] else True,
		"double_deduction_applies": doubles,
		"morning_green_eligible": (green in GREEN_MORNING)
		if ctx["green_field"] else True,
		# 091 (D1, option C): a rule set may open the NIGHT green to everyone while
		# the morning green stays nominated and the dated grants keep counting.
		"night_green_eligible": True if ctx["night_for_all"]
		else ((green in GREEN_NIGHT) if ctx["green_field"] else True),
		# 094 (Surbhi, 29 Nov 2026): BLANK MEANS NOT ELIGIBLE. That is the opposite
		# of every other flag here, and deliberate - overtime is new money, so it
		# is paid only to the people HR has named. Naming no field at all still
		# means everybody, because then there is no tick to be blank: that keeps a
		# tenant who set up bands and nothing else working exactly as today.
		# ALV-516 (Surbhi, 2 December 2026): A DATED ROW WINS OVER THE TICK.
		# The tick is what was true the day somebody last edited it; the row is
		# what was true on THIS day, which is the only thing a reprocess may
		# use. Without this, re-running October in December paid October on
		# December's tick. Same cure, and the same precedence, as the greens
		# above. Where no row covers the day the tick is still all there is.
		"overtime_eligible": overtime_said if overtime_said is not None
		else ((raw(ctx.get("overtime_field")) not in NOT_ELIGIBLE_WORDS)
		      if ctx.get("overtime_field") else True),
		"overtime_replaces_night_green": bool(ctx.get("overtime_replaces_night")),
	}


def _green_on(employee, date, ctx):
	"""The dated grant covering this day, or "" if there is none.

	Where more than one grant covers a day, THE ONE THAT STARTS LATEST WINS.

	That rule exists so a festive season can be a single row. DTC keep a
	standing, open-ended grant per employee and then widen it for Diwali. If
	the standing grant simply won, the festive row would do nothing; if
	overlaps were banned, granting Diwali would mean ending the standing
	period, adding the season, and starting a new standing period afterwards -
	three edits each, for two hundred and fifty people.

	"The most recent decision applies" is how a person reads it anyway, and it
	is deterministic: two grants cannot share a start date, because the record
	is named after the employee and that date.
	"""
	return _latest_window_value(ctx["green_windows"], employee, date)


def _latest_window_value(windows, employee, date):
	"""The value of the dated row covering this day whose start date is latest.

	"" when no row covers it. Shared by the green grants and the overtime rows
	(ALV-516), because both answer the same question the same way.
	"""
	best, best_start = "", None
	for start, end, value in (windows or {}).get(employee, ()):
		if start <= date and (end is None or date <= end):
			if best_start is None or start > best_start:
				best, best_start = value, start
	return best


def _overtime_on(employee, date, ctx):
	"""Whether a dated row says this person earns overtime on this day.

	True, False, or None where no row covers the day - and None is what sends
	the caller back to the Employee tick. A bare False would be wrong there:
	"nobody has said" and "somebody said no" have to stay different, or a
	tenant with no rows at all would lose everybody's overtime.

	Same latest-start-wins rule as the greens, so a standing row can be
	narrowed by a later one without ending it first.
	"""
	said = _latest_window_value(ctx.get("overtime_windows"), employee, date)
	return (said == "yes") if said else None


def day_rules_on(employee: str, date, rule_set, shift_grace=None) -> dict:
	"""Which green marks this person can earn on this day (morning, night, both
	or neither), and the rest of what the engine will judge them by: the grace
	in force (category first, then `shift_grace`, then the rule set - exactly
	as `judge` works it out), whether they earn marks at all, and the ALV-326
	settings with any category override. Named `green_eligibility_on` until
	ALV-326; the review (P2-1) found the banner using a different grace.

	THE HOME BANNER ASKS THIS. It tells somebody what is still worth doing
	today, so it has to be the same answer the engine will pay on - and that is
	why it is answered here instead of worked out again beside the banner. Four
	rules decide it, and a second copy got all four wrong: a blank field earns a
	morning green but NOT a night one, a rule set naming no field earns both,
	the stored values are compared folded to lower case, and a dated grant beats
	the Employee field. Somebody told "no green marks" who could in fact have
	earned one by arriving early loses money on the strength of our screen.

	Four queries for one person on one day - the fourth is the dated overtime
	table (ALV-516), which this function does not read: `prepare` loads it for
	every caller. Narrowed to one employee, so it is one indexed row, not the
	headcount. The caller is a page every employee loads, so this must never
	grow a loop over people - `prepare` exists to be built once and reused for
	a batch.
	"""
	ctx = prepare(rule_set, date, date, employee=employee)
	flags = _employee_flags(employee, date, ctx, shift_grace=shift_grace)
	return {"morning": bool(flags["morning_green_eligible"]),
	        "night": bool(flags["night_green_eligible"]),
	        "grace_minutes": flags["grace_minutes"],
	        "earns_marks": bool(flags["earns_marks"]),
	        "shift_hours_only": ctx["shift_hours_only"],
	        "late_quarter_after_minutes": flags["late_quarter_after_minutes"],
	        "break_allowance_minutes": flags["break_allowance_minutes"],
	        "longest_break_minutes": ctx["longest_break"]}


def shift_day(punch):
	"""The working day a punch belongs to, as "YYYY-MM-DD" (ALV-402).

	The date of its `shift_start` where Frappe matched it to a shift, so leaving
	at 00:00 after a 20:30 shift end belongs to the day before. A punch with no
	shift keeps its calendar date. Every reader that groups punches by day uses
	this, so the engine, the reports and the screens put a punch on one day.
	"""
	return str(getdate(punch.get("shift_start") or punch.get("time")))


def aside_filter():
	"""The ONE test of whether a punch counts, as a get_all filter (ALV-355).

	A punch counts unless HR set it aside (`alvoraa_fix_aside_request` is set). Nothing else.
	`skip_auto_attendance` and `offshift` are NOT read: skip_auto_attendance is set for four
	different reasons (Frappe: the day was already marked; a repeat scan; an out-of-range machine
	date; HR set aside), three of them for punches that are real, and offshift marked 735 real DTC
	punches. Repeat scans are folded by time instead (`fold_repeat_scans`).

	Before the migrate that adds the column (an image deployed first) this returns {}, so every
	punch counts - exactly how the engine judged days before slice 087."""
	if frappe.db.has_column("Employee Checkin", "alvoraa_fix_aside_request"):
		return {"alvoraa_fix_aside_request": ("is", "not set")}
	return {}


def fold_repeat_scans(rows, day):
	"""`rows` (dicts with a `time`, earliest first, all on working day `day`) without the repeat
	scans the engine folds: the same `punch_minutes` the engine counts with, so a screen and the
	engine keep the same punches (ALV-355). Keeps the first row of each fold."""
	rows = list(rows)
	if not rows:
		return rows
	day = getdate(day)
	kept = punch_minutes([get_datetime(r["time"]) for r in rows], day=day)
	out, i = [], 0
	for r in rows:
		t = get_datetime(r["time"])
		if i < len(kept) and (t.date() - day).days * 1440 + t.hour * 60 + t.minute == kept[i]:
			out.append(r)
			i += 1
	return out


# The Employee Checkin field that names the request which added a punch.
#
# WHY THE STRING AND NOT THE IMPORT. It is `punch_fix.ADDED`, but `punch_fix`
# imports `fold_repeat_scans` and `shift_day` from THIS module, so importing it
# back here is a cycle. One string in two places, on purpose; if you rename it,
# both move. The reader below is guarded on the column, so this module keeps
# working on a site where punch_fix's own fields have never been migrated.
ADDED_BY_REQUEST = "alvoraa_fix_added_request"


def _punches(employee, date):
	"""First and last punch of the day, how many there were, the gaps between
	them that may be breaks (`break_gaps`), and whether each END of the day was
	typed by a person rather than recorded by a machine.

	Whole minutes (ALV-326, Surbhi's D3, 2026-11-11): DTC's sheet and the home
	banner both read 10:36:40 as 10:36, so the engine does too. Without it a
	punch inside the grace minute could be late by seconds.

	Read from Employee Checkin, never from Attendance.working_hours. On DTC all
	22 shifts compute working hours by alternating in/out pairs, and 1,023
	present days record zero hours while only 186 genuinely lack a check-out.
	Trusting that field would hold five times as many days as it should.

	The last two values are ALV-492. A punch an approved missing-punch request
	inserted is a REAL `Employee Checkin` row - the only thing that marks it is
	`alvoraa_fix_added_request`. Without reading it the engine paid green and
	overtime on a time somebody typed. Only the first and last kept punch are
	reported, because no pay decision reads any punch in between.
	"""
	# ALV-402: a punch belongs to the day its shift started, as Frappe matched it
	# (`shift_start`), not to its calendar date. Leaving at 00:00:42 after a
	# 20:30 shift end is the last punch of the day before; filed by the calendar
	# it made both days odd and held them both. A punch with no shift keeps its
	# calendar date. So read this day and the next, and keep what is this day's.
	date = getdate(date)
	filters = {"employee": employee, "time": ("between", [
		"{0} 00:00:00".format(date), "{0} 23:59:59".format(add_days(date, 1))])}
	# Slice 087: a punch HR has set aside no longer counts. Read on this one field only
	# (not `skip_auto_attendance`, which also marks repeat scans and filed-away punches),
	# and only where the column exists, so an image that is deployed before its migrate
	# judges every day exactly as it did.
	filters.update(aside_filter())
	# ALV-492: ask for the "added by a request" mark only where its column exists.
	# Same reason as `aside_filter` above - an image can be deployed before its
	# migrate has run, and then this module must judge days exactly as it did.
	fields = ["time", "shift_start"]
	if frappe.db.has_column("Employee Checkin", ADDED_BY_REQUEST):
		fields.append(ADDED_BY_REQUEST)
	rows = frappe.get_all("Employee Checkin", filters=filters,
	                      fields=fields, order_by="time asc")
	today_rows = [r for r in rows if shift_day(r) == str(date)]
	times = [get_datetime(r.time) for r in today_rows]
	if not times:
		return None, None, 0, [], False, False
	# A reader that scans twice in a second has not recorded a working day of
	# one second. Collapse before counting, or ATT-06 never sees the day as the
	# single punch it really is.
	distinct = punch_minutes(times, day=date)
	if not distinct:
		return None, None, 0, [], False, False
	# The numbers above are computed exactly as before ALV-492, so no day's
	# judgment can move because of this read. The flags below are the only new
	# thing, and they need the ROWS the engine counts, not the minutes: the last
	# counted punch is the first row of the last fold, which is not the last row
	# of the day when a reader scanned twice. `fold_repeat_scans` already answers
	# that, and is the same rule the screens use, so a screen and the engine
	# cannot disagree about which punch was last.
	kept = fold_repeat_scans(today_rows, date)
	typed_in = bool(kept and kept[0].get(ADDED_BY_REQUEST))
	typed_out = bool(kept and kept[-1].get(ADDED_BY_REQUEST))
	return distinct[0], distinct[-1], len(distinct), break_gaps(distinct), typed_in, typed_out


def breaks_by_day(employee: str, company: str | None, days: dict, times_by_date: dict) -> tuple:
	"""The break the engine would count on each day, for one person (ALV-328).

	`days` maps "YYYY-MM-DD" to (status, shift) for the person's submitted
	Attendance rows; `times_by_date` maps the same dates to that calendar day's
	punch datetimes (grouped with `shift_day`), already read by the caller with `get_list` - so a caller
	who may not read this person's punches passes none and gets no break.

	Returns (allowance, {date: values}). Values hold only keys that have one:
	`break_state` "measured" or "not_measured", `break_minutes`, `break_over`.
	(0, {}) when there is nothing to show: no punches, no enabled rule set, or
	no break rule for this person. A constant handful of queries, never one a day.
	"""
	if not any(times_by_date.values()):
		return 0, {}
	rule_set = rule_set_for(company)
	if not rule_set:
		return 0, {}
	dates = sorted(days)
	ctx = prepare(rule_set, dates[0], dates[-1], employee=employee) if dates else None
	if not ctx:
		return 0, {}
	allowance = int(_employee_flags(employee, getdate(dates[0]), ctx)["break_allowance_minutes"] or 0)
	if allowance <= 0:
		return 0, {}

	out = {}
	for date in dates:
		status, shift_name = days[date]
		shift = ctx["shifts"].get(shift_name)
		# The engine holds a day with no shift, or a shift with no length, and
		# deducts nothing for an approved leave.
		#
		# ALV-679: a night shift is NO LONGER one of those. `prepare()` now runs
		# its end past 1440, so it has a real length and its breaks are measured
		# here like any other shift's. Before that it fell out at this line, and
		# the Daily Attendance Workings report showed a night shift's length blank.
		if status == "On Leave" or not shift or shift[1] <= shift[0]:
			continue
		distinct = punch_minutes(times_by_date.get(date) or (), day=getdate(date))
		if len(distinct) <= 2:
			continue
		if len(distinct) % 2:
			out[date] = {"break_state": "not_measured"}
			continue
		# The engine's window, as far as a break can tell: every break starts after
		# the first punch, so with shift hours only it is the shift start up to the
		# earlier of the last punch and the shift end, whatever the grace.
		if ctx["shift_hours_only"]:
			start, end = shift[0], min(distinct[-1], shift[1])
		else:
			start, end = distinct[0], distinct[-1]
		minutes = int(round(minutes_on_break(break_gaps(distinct, ctx["longest_break"]), start, end)))
		values = {"break_state": "measured", "break_minutes": minutes}
		if minutes > allowance:
			values["break_over"] = minutes - allowance
		out[date] = values
	return (allowance, out) if out else (0, {})


def judge(attendance, ctx):
	"""The verdict for one Attendance record. No writes.

	`attendance` is a dict or doc with name, employee, attendance_date, status
	and shift.
	"""
	date = getdate(attendance.attendance_date)
	shift_name = attendance.shift or frappe.db.get_value(
		"Employee", attendance.employee, "default_shift")
	shift = ctx["shifts"].get(shift_name)

	if not shift:
		from alvoraa_portal.payroll_rules import DayVerdict
		v = DayVerdict()
		v.held = True
		v.reasons.append(
			"Held: no shift on this day and none on the employee, so there is no "
			"shift length to measure against.")
		return v

	first_in, last_out, count, gaps, typed_in, typed_out = _punches(attendance.employee, date)

	# Slice 063. A half-day LEAVE is Frappe's "Half Day" with a leave
	# application behind it. A "Half Day" with nothing behind it is a short
	# shift marked by Frappe itself, and keeps today's treatment (01d).
	half_day_leave = (attendance.status == "Half Day"
	                  and bool(attendance.get("leave_application")))
	# OD-1 remedy (iv): HR approved a half-day correction for the other half.
	# Frappe links the request to the day only when it is submitted; the
	# docstatus is read to be sure it still stands. Asked only on the rare day
	# that needs it - a half-day leave with a punch missing.
	regularised = bool(
		half_day_leave and count < 2 and attendance.get("attendance_request")
		and frappe.db.get_value("Attendance Request",
		                        attendance.get("attendance_request"), "docstatus") == 1)

	# ATT-06: a confirmation supplies the time the employee left. Only a
	# CONFIRMED record counts - a time typed in and not yet confirmed is a
	# proposal, and the day stays held until somebody stands behind it.
	confirmed_out = None
	confirmed_out_can_earn = True
	# ALV-679. `is not None`, not truthiness: the database hands a Time back as a
	# `timedelta`, and midnight is `timedelta(0)`, which is FALSE. Tested plainly
	# truthy since 15 Oct 2026 (5684d114cc), so a day HR confirmed as leaving at
	# exactly 00:00 was read as never confirmed at all and stayed held. On a night
	# shift "left at midnight" is an ordinary thing to type. Found while testing
	# this slice; it is older than the slice and hits any shift.
	if (attendance.get("alvoraa_held_confirmed")
			and attendance.get("alvoraa_confirmed_out_time") is not None):
		confirmed_out = _minutes(attendance.get("alvoraa_confirmed_out_time"))
		# ALV-679. The confirmed time is a plain Time field, so 07:30 reads as 450
		# while a night shift's end now runs to 1890. Left as it was, a night day
		# HR confirmed would be judged as leaving 1440 minutes early: 0% of the
		# shift, the full slab charged, and on a special day a whole extra day of
		# pay removed. It reaches the payslip, because `month_summary` judges live.
		#
		# The bare `end < start` shape used in `prepare()` must NOT be reused here:
		# on a 09:30 day shift it would turn a mistaken 08:00 into 1920 and read as
		# twelve hours of overtime.
		#
		# `>=`, not `>`: a shift ending exactly at midnight (16:00-00:00, the usual
		# evening shape) is wrapped by `prepare()` from 0 to exactly 1440, and it
		# crosses midnight like any other. With `>` it slipped this guard and a
		# confirmed 00:00 stayed at minute 0 - the same fault one shift type away.
		# 1440 cannot be reached without crossing: that needs `end_time = 24:00:00`,
		# which Frappe's Time control cannot store.
		#
		# `or confirmed_out == 0` carries midnight on a shift that does NOT cross,
		# a 09:30-18:30 office day. Nobody types midnight meaning "before my shift
		# began": on a mandatory field it means the end of the day. Without this
		# the day is charged a full day's quarters at 0%, where before it stayed
		# visibly held - so reading it plainly would be worse than reading it late.
		#
		# While the rule set's tick is off a confirmed time never pays: `evaluate_day`
		# sets `typed_out` in both of its confirmed-time branches, and both the green
		# and the overtime branch refuse a typed time. So this can only raise the
		# percentage, to a cap of 100. With the tick on (ALV-823) it can pay, and
		# the guard below is what keeps the two cases above from paying by mistake.
		#
		# `confirmed_out` cannot be None here: the branch above only runs when the
		# field is not None, and `_minutes` returns None for None alone.
		# ALV-823, the guard. A confirmed time is typed in Desk with no approval and
		# no date, so it pays only inside the window a correction request is held
		# to. Midnight on a shift that does not cross midnight never pays: there
		# 00:00 is what a slip of the hand looks like, and only the line below
		# turns it into the end of the day.
		midnight_on_a_day_shift = confirmed_out == 0 and shift[1] < 1440
		if confirmed_out < shift[0] and (shift[1] >= 1440 or confirmed_out == 0):
			confirmed_out += 1440
		lo, hi = ctx["punch_windows"][shift_name]
		confirmed_out_can_earn = lo <= confirmed_out <= hi and not midnight_on_a_day_shift
	flags = _employee_flags(attendance.employee, date, ctx,
	                        shift_grace=shift[2])

	verdict = evaluate_day(
		shift_start=shift[0],
		shift_end=shift[1],
		first_in=first_in,
		last_out=last_out,
		punch_count=count,
		marked_absent=(attendance.status == "Absent"),
		marked_on_leave=(attendance.status == "On Leave"),
		confirmed_out=confirmed_out,
		slabs=ctx["slabs"],
		is_special_day=(date in ctx["special_days"]),
		special_day_multiplier=ctx["multiplier"],
		late_window_from=ctx["window_from"],
		late_window_to=ctx["window_to"],
		late_window_extra_quarters=ctx["window_quarters"],
		half_day_leave=half_day_leave,
		other_half_regularised=regularised,
		shift_hours_only=ctx["shift_hours_only"],
		break_gaps=gaps,
		longest_break_minutes=ctx["longest_break"],
		overtime_bands=ctx["overtime_bands"],
		overtime_next_band_percent=ctx["overtime_next_percent"],
		overtime_band_basis=ctx["overtime_basis"],
		# ALV-492: which end of the day, if either, was typed into a request
		# rather than punched. Green and overtime stop; nothing else does.
		typed_first_in=typed_in,
		typed_last_out=typed_out,
		# ALV-823: whether those times may earn, by this company's choice.
		typed_times_count=ctx["typed_times_count"],
		confirmed_out_can_earn=confirmed_out_can_earn,
		**flags)
	return _apply_waiver(verdict, attendance, ctx, date)


# Slice 188 (ALV-730). A waive-off is read HERE, inside `judge`, so every caller of `judge` (the
# payslip, the salary report, the reprocess, the day-fix, the submit hook) agrees on the figure. The
# day's own marks are removed, never more than the request was approved for, and nothing else moves:
# not the greens, not the overtime, not the status.
WAIVER = "Alvoraa Attendance Waiver"


def _waivers(ctx):
	"""{(employee, "YYYY-MM-DD"): the Waived request} for this `prepare` window. One query, the first
	time a day is judged, and none on a path that never judges a day (the Home banner, grace)."""
	if "waivers" in ctx:
		return ctx["waivers"]
	from_date, to_date, employee = ctx.get("window") or (None, None, None)
	filters = {"status": "Waived"}
	if employee:
		filters["employee"] = employee
	if from_date and to_date:
		filters["attendance_date"] = ("between", [from_date, to_date])
	try:
		rows = frappe.get_all(WAIVER, filters=filters, limit_page_length=0,
		                      fields=["name", "employee", "attendance_date", "charged_reds",
		                              "charged_quarters", "decided_by", "decided_on"])
	except Exception as e:
		# Code deployed, migrate not finished: no table means no waive-offs, not a failed payslip.
		if not frappe.db.is_table_missing(e):
			raise
		rows = []
	ctx["waivers"] = {(r.employee, str(getdate(r.attendance_date))): r for r in rows}
	return ctx["waivers"]


def _apply_waiver(v, attendance, ctx, date):
	if v.held:
		return v
	w = _waivers(ctx).get((attendance.employee, str(date)))
	if not w:
		return v
	reds = min(v.reds, int(w.charged_reds or 0))
	left = int(w.charged_quarters or 0)
	slab = min(v.slab_quarters, left)
	extra = min(v.extra_quarters, left - slab)
	v.reds -= reds
	v.slab_quarters -= slab
	v.extra_quarters -= extra
	# ALV-752: the doubled part is inside slab_quarters, so it cannot outlive them.
	v.doubled_quarters = min(v.doubled_quarters, v.slab_quarters)
	if reds + slab + extra:
		# No reason text and no file name: this sentence is stored on the Attendance row.
		v.reasons.append("Waived by {0} on {1}: removed {2} and {3}.".format(
			frappe.get_cached_value("User", w.decided_by, "full_name") or w.decided_by,
			getdate(w.decided_on).strftime("%d %b %Y"),
			"%d red%s" % (reds, "" if reds == 1 else "s"),
			"%d quarter%s" % (slab + extra, "" if slab + extra == 1 else "s")))
	return v


def write_verdict(attendance_name, verdict):
	"""Store the verdict on the Attendance record.

	Written straight to the table rather than through the document, because
	these are read-only computed fields on records that are already submitted.
	`update_modified=False` keeps another session's conflict detection out of
	it - the engine has not changed what a person entered, only what it worked
	out about it.
	"""
	frappe.db.set_value("Attendance", attendance_name, {
		"alvoraa_held": 1 if verdict.held else 0,
		"alvoraa_attendance_percent": round(verdict.attendance_percent, 2),
		"alvoraa_slab_quarters": verdict.slab_quarters,
		"alvoraa_extra_quarters": verdict.extra_quarters,
		"alvoraa_special_day_doubled": 1 if verdict.doubled else 0,
		"alvoraa_reds": verdict.reds,
		"alvoraa_greens": verdict.greens,
		"alvoraa_late_arrival": 1 if verdict.late_arrival else 0,
		"alvoraa_early_departure": 1 if verdict.early_departure else 0,
		"alvoraa_rules_why": " ".join(verdict.reasons),
		"alvoraa_evaluated_on": now(),
	}, update_modified=False)


def evaluate_attendance(attendance_name):
	"""Judge one Attendance record and store the result.

	Returns the verdict, or None if the company has no rule set switched on -
	which is the case for every tenant but DTC, and is not an error.
	"""
	att = frappe.db.get_value(
		"Attendance", attendance_name,
		["name", "employee", "attendance_date", "status", "shift", "company"]
		+ list(LEAVE_FIELDS),
		as_dict=True)
	if not att:
		return None
	rule_set = rule_set_for(att.company)
	if not rule_set:
		return None
	# `employee=` matters: without it, judging ONE attendance record loads
	# every employee's dated green AND overtime rows for that date. At DTC that
	# is two full-table reads per submit, ~363 submits a day (ALV-516 review).
	verdict = judge(att, prepare(rule_set, att.attendance_date,
	                             att.attendance_date, employee=att.employee))
	write_verdict(att.name, verdict)
	return verdict


def attendance_onload(doc, method=None):
	"""doc_events hook. Tells the Attendance form when a day is missing a punch.

	ALV-351, Surbhi 17 Nov 2026 (choice A). The two fields HR uses to release a
	held day ("Out Time Confirmed", "Confirmed Out Time") used to appear only
	once the engine had written `alvoraa_held` - which it does only with the
	rule set switched ON. DTC's set is saved but OFF, and its salary workings
	report holds these days all the same, so HR was shown a held day and given
	nothing to release it with.

	So the form is told directly: an odd punch count, on a company that HAS a
	rule set (on or off). Nothing is written - this is what the form shows.
	Companies without a rule set never see the fields, exactly as before.
	Read-only and wrapped, like the submit hook: it must never stop a form
	from opening.
	"""
	try:
		if doc.docstatus != 1 or doc.status == "On Leave":
			return
		# A half-day LEAVE day is never held (Surbhi, 17 Nov): its worked half is
		# measured as it stands, so there is nothing to confirm.
		if doc.status == "Half Day" and doc.get("leave_application"):
			return
		if not frappe.db.exists("Alvoraa Payroll Rule Set", {"company": doc.company}):
			return
		count = _punches(doc.employee, getdate(doc.attendance_date))[2]
		if count % 2 == 1:
			doc.set_onload("alvoraa_missing_punch", 1)
	except Exception:
		frappe.log_error(
			title="Could not check punches for {0}".format(doc.name),
			message=frappe.get_traceback())


def on_attendance_submit(doc, method=None):
	"""doc_events hook. Judges the day as it is submitted.

	Wrapped so a rules problem can never block an attendance record being
	saved. Attendance is the input to payroll, and a day that cannot be judged
	still has to be recorded - the reprocess (ATT-07) will pick it up once the
	rule set is fixed.
	"""
	try:
		rule_set = rule_set_for(doc.company)
		if not rule_set:
			return
		# `employee=` for the same reason as `evaluate_attendance` above: one
		# record judged must not read the whole dated tables.
		write_verdict(doc.name, judge(doc, prepare(
			rule_set, doc.attendance_date, doc.attendance_date,
			employee=doc.employee)))
	except Exception:
		frappe.log_error(
			title="Payroll rules could not judge {0}".format(doc.name),
			message=frappe.get_traceback())
