"""A month of days, added up into the figures a salary slip needs.

`payroll_rules.evaluate_day` judges one day. This adds a month of those
judgments together, applies the rules that only exist at month level - the
leave gate, the free red allowance, encashment against approved leave - and
hands back paid days and money.

Pure, like the daily engine: numbers in, numbers out, no database. The month's
arithmetic is where a payslip is either right or wrong, so it has to be
testable without a site.

THE SALARY FORMULA, as the client states it (SAL):

    daily rate   = Basic / actual days in the day's own month (GBL-02, ALV-518)
    paid days    = day credits + leave credits
    earning basic= paid days x daily rate
    gross        = earning basic + greens + incentive
    red deduction= max(0, reds - free allowance) x mark rate
    net          = gross - deductions

TWO PLACES THIS DEPARTS FROM THE DOCUMENT'S WORKED EXAMPLES, both following
corrections the client has already made:

  A held day is excluded from everything (ATT-06). It is not a present day, it
  is not an absence, and it must not be netted off - it is paid
  only once HR approves the missing time (nothing adds it to a later slip once a slip is final). Counting it either way would settle a question nobody has answered.

  An approved leave day is PAID, funded by a credit (LB-02). The document's
  Anil example leaves such a day out of present days and also out of the
  encashment, so the day falls through the floor unpaid. Under correction C-1 -
  "every day an employee is owed salary for, they get" - a day covered by a
  credit is owed. So paid days come to day credits plus the whole credit
  entitlement, and the split between "used for leave" and "encashed" is
  reporting, not arithmetic. FLAGGED FOR DTC: it is worth one day's pay per
  leave day taken.

  Leave taken beyond the credits is simply unpaid. There is no credit left to
  fund it, and nothing here invents one.
"""

import calendar
from dataclasses import dataclass, field

from alvoraa_portal.payroll_rules import QUARTERS_PER_DAY, leave_credits_for_month


# ALV-752: what each month's group of days adds up, by position: [credits, 11 AM quarters,
# overtime quarters, doubled days] as before, then the quarters lost, and the days absent,
# held and on leave, and what the 11 AM quarter cost in days.
G_QLOSS, G_ABSENT, G_HELD, G_LEAVE, G_LATE = 4, 5, 6, 7, 8


def _new_group():
	return [0.0, 0, 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]


def days_in_month(day):
	"""How many days the calendar month of `day` has (30 for Nov, 31 for Dec)."""
	return calendar.monthrange(day.year, day.month)[1]


@dataclass
class MonthSummary:
	"""Everything a salary slip needs, and the workings behind it."""

	# attendance
	days_with_record: int = 0
	# Decimals since slice 063: a half-day leave day is half worked (or half
	# absent, or half held) and half on leave.
	days_worked: float = 0
	days_held: float = 0
	days_absent: float = 0
	days_on_leave: float = 0
	# Days worked plus approved Paid Leaves days: what the 15-day gate reads (E6).
	days_for_gate: float = 0
	total_quarters: int = 0
	# The part of total_quarters the 11 AM late window added (ATT-04), and its
	# rupee value. A split-out for the report only: it is already inside
	# total_quarters, so paid days and Basic carry it and Net must not subtract
	# it again.
	late_window_quarters: int = 0
	late_window_deduction: float = 0.0
	# ALV-752: the part of total_quarters the special-day doubling added, and its rupee
	# value. The same kind of split-out as the 11 AM pair: already inside total_quarters,
	# so Basic carries it and Net must not subtract it again. The rupees are what Basic
	# actually lost to the doubling, which on an absent day is not always quarters / 4.
	double_quarters: int = 0
	double_deduction: float = 0.0
	# ALV-752 (option B): where the rest of the pay shortfall went, in rupees, so a slip can
	# show Basic for the whole month and take each loss off as its own line. Every one is
	# already inside Basic earned (they are what it lost); Net must not subtract them again.
	# With the two above they add up to: Basic for the month - Basic earned
	# + leave_credit_earning. `short_hours_deduction` is the quarters lost on a day that are
	# neither the 11 AM quarter nor the doubled part.
	absence_deduction: float = 0.0
	short_hours_deduction: float = 0.0
	held_deduction: float = 0.0
	unpaid_leave_deduction: float = 0.0
	not_on_payroll_deduction: float = 0.0
	# Leave credits worth more than the leave days taken: pay that Basic does not carry.
	leave_credit_earning: float = 0.0
	# Slice 091: quarters EARNED by staying late, and their money. Separate from
	# total_quarters (lost), and added to Gross once, as its own line.
	overtime_quarters: int = 0
	overtime_earning: float = 0.0

	# leave
	leave_credits_earned: float = 0.0
	leave_used_for_approved: float = 0.0
	leave_encashed: float = 0.0
	approved_leave_unpaid: float = 0.0
	# Slice 063: set only when the days-present table gave the credit. The credit
	# is reported to the agency, never added to paid days (SEC-20).
	credit_table: bool = False
	next_credit_at: int = None

	# days and money
	day_credits: float = 0.0
	paid_days: float = 0.0
	daily_rate: float = 0.0
	earning_basic: float = 0.0

	# marks
	reds: int = 0
	greens: int = 0
	free_reds: int = 0
	deductible_reds: int = 0
	mark_rate: float = 0.0
	red_deduction: float = 0.0
	green_earning: float = 0.0

	# grooming reds (slice 066): days marked, the money, and whether the legal
	# limit cut it
	grooming_days: int = 0
	grooming_deduction: float = 0.0
	grooming_capped: bool = False

	incentive: float = 0.0
	gross: float = 0.0
	other_deductions: float = 0.0
	net: float = 0.0

	notes: list = field(default_factory=list)

	@property
	def quarter_days(self) -> float:
		return self.total_quarters / 4.0


def summarise_month(
	verdicts,
	*,
	basic=0.0,
	month_days=30,
	# ALV-518: the date of each verdict (same order) and the last day of the
	# period. With them every day is priced at Basic / the days in ITS OWN
	# month, and paid-out leave credits at the month the period ends in. Without
	# them everything is priced at Basic / month_days, as before.
	day_dates=None,
	pay_date=None,
	approved_leave_days=None,
	# leave class, as the rule set holds it
	earns_leave_credits=True,
	period_days=0.0,
	credit_per_period=0.0,
	monthly_cap=0.0,
	threshold_days=15,
	accrual_month_days=30,
	# Slice 063: this month's rows of the days-present table, [(from, to, credits)],
	# and the designation they are for. Given only for agency-paid staff.
	credit_rows=None,
	credit_designation="",
	# marks
	earns_marks=True,
	free_reds=0,
	mark_rate=0.0,
	grooming_days=0,
	# things that arrive from outside the attendance system
	incentive=0.0,
	other_deductions=0.0,
) -> MonthSummary:
	"""Add a month of daily verdicts together.

	`verdicts` is a list of `DayVerdict`, one per attendance record in the
	period. Days with no attendance record at all are not represented and are
	not paid - which is correct, because the client works a seven-day week and
	an unrecorded day is an unworked one.
	"""
	m = MonthSummary()
	m.days_with_record = len(verdicts)

	# ALV-518: day credit, late-window and overtime quarters, grouped by the
	# divisor of the day's own month: {divisor: [credits, late quarters, overtime quarters]}.
	by_divisor = {}
	months = set()
	dates = list(day_dates) if day_dates is not None else [None] * len(verdicts)

	for v, day in zip(verdicts, dates):
		divisor = days_in_month(day) if day else month_days
		if day:
			months.add((day.year, day.month))
		group = by_divisor.setdefault(divisor, _new_group())
		m.total_quarters += v.total_quarters
		if not v.held:
			# A held day is neither paid nor deducted, so it charges nothing.
			m.late_window_quarters += v.extra_quarters
			group[1] += v.extra_quarters
			group[G_LATE] += v.late_days
			m.double_quarters += v.doubled_quarters
			group[3] += v.doubled_days
		m.day_credits += v.day_credit
		group[0] += v.day_credit
		group[G_QLOSS] += v.quarters_cost_days
		m.overtime_quarters += v.overtime_quarters
		group[2] += v.overtime_quarters
		if v.half_leave:
			m.days_on_leave += 0.5
			group[G_LEAVE] += 0.5
			if v.held:
				m.days_held += 0.5
				group[G_HELD] += 0.5
			elif v.absent:
				m.days_absent += 0.5
				group[G_ABSENT] += 0.5
			else:
				m.days_worked += 0.5
				m.reds += v.reds
			continue
		if v.held:
			m.days_held += 1
			group[G_HELD] += 1
			continue
		if v.on_leave:
			m.days_on_leave += 1
			group[G_LEAVE] += 1
			continue
		if v.absent:
			m.days_absent += 1
			group[G_ABSENT] += 1
			continue
		m.days_worked += 1
		m.reds += v.reds
		m.greens += v.greens

	if m.days_held:
		m.notes.append(
			"{0} day(s) held for a missing check-out. Each is neither paid nor deducted "
			"until the missing time is supplied and HR approves it. A day approved after the slip is final is paid by hand "
			"today."
			.format(m.days_held))

	# ── the leave gate, then the credit, on days attended ────────────────────
	# E6 (Surbhi, 21 Oct 2026): approved Paid Leaves days count toward the gate,
	# so taking your own leave properly never costs you all of it. They arrive
	# as `approved_leave_days` - the caller counts them from the attendance
	# (payroll_slip.month_summary). A caller that passes nothing gets the
	# gate on days worked alone, as before.
	m.days_for_gate = m.days_worked + max(0.0, float(approved_leave_days or 0))
	if credit_rows is not None:
		# Slice 063 (spec 7.3): whole days present pick the row; the class figure
		# caps it; no 15-day minimum. Next-at reads the same rows.
		m.credit_table = True
		whole = int(m.days_for_gate)
		cap = float(monthly_cap or 0)
		m.leave_credits_earned = min(
			next((c for a, b, c in credit_rows if a <= whole <= b), 0.0), cap)
		if m.leave_credits_earned < cap:
			m.next_credit_at = next(
				(a for a, b, c in credit_rows if min(c, cap) > m.leave_credits_earned), None)
		m.notes.append(
			"{0} table: {1:g} days present in a {2}-day month gives {3:g}. Reported to the "
			"agency; not paid by DTC.".format(
				credit_designation, round(m.days_for_gate, 2), month_days, m.leave_credits_earned))
	elif earns_leave_credits:
		m.leave_credits_earned = leave_credits_for_month(
			m.days_for_gate, period_days, credit_per_period, monthly_cap,
			threshold_days=threshold_days, month_days=accrual_month_days)
		if m.days_for_gate < threshold_days and period_days:
			m.notes.append(
				"{0} days attended is under the {1}-day gate, so no leave credit. "
				"Paid for the days worked and nothing else."
				.format(m.days_for_gate, threshold_days))
	else:
		m.notes.append("This category earns no leave class.")

	# ── LB-02: credits cover approved leave first, the surplus is cash ───────
	# Leave days come from the attendance itself unless the caller overrides.
	# Deriving it is the safer default: a figure passed in by hand can disagree
	# with the records it is meant to describe. Since slice 063 the caller
	# passes approved Paid Leaves days only (U1): a Leave Without Pay day is not
	# "used" from the credits, it is simply unpaid.
	approved = (float(approved_leave_days) if approved_leave_days is not None
	            else float(m.days_on_leave))
	approved = max(0.0, approved)
	covered_approved = min(m.leave_credits_earned, approved)
	m.leave_used_for_approved = covered_approved
	if not m.credit_table:
		# ALV-519 (Surbhi, 2 Dec 2026): the month's credits are used FIRST for
		# every day the person did not work - approved leave AND the quarters off
		# (absent days and late or short quarters) - applied for or not. Only the
		# rest is encashed. A day on leave carries no quarters and a half-leave
		# day's quarters belong to its other half, so no day is counted twice.
		# This is a split for the report only: paid_days above already holds the
		# WHOLE credit, so no rupee figure moves.
		m.leave_used_for_approved = min(m.leave_credits_earned, approved + m.quarter_days)
		m.leave_encashed = m.leave_credits_earned - m.leave_used_for_approved
		# Still judged on approved leave alone, as before.
		m.approved_leave_unpaid = approved - covered_approved
		if m.approved_leave_unpaid:
			m.notes.append(
				"{0} approved leave day(s) had no credit left to fund them and are "
				"unpaid.".format(m.approved_leave_unpaid))

	# A day covered by a credit is paid, and a surplus credit adds a day. Both
	# are worth one day, so paid days need the WHOLE entitlement, not just the
	# encashed part. The split above is for the payslip to show, not to
	# subtract twice. A table credit is reported, never paid: Leave encashed
	# stays 0 and paid days are the days worked alone (SEC-20).
	m.paid_days = m.day_credits + (0.0 if m.credit_table else m.leave_credits_earned)

	# ── money ────────────────────────────────────────────────────────────────
	# ALV-518 (Surbhi, 2 Dec 2026): GBL-02 stands - Basic over the REAL days in
	# the month - but each day uses its own month, so a part-month range is not
	# priced at Basic / 2 and a range over two months is Nov days / 30, Dec days
	# / 31. Leave credits belong to no single date, so they take the rate of the
	# month the period ends in. A whole single month gives the same figures as
	# before: one group, one divisor, the same sums in the same order.
	pay_divisor = days_in_month(pay_date) if pay_date else month_days
	by_divisor.setdefault(pay_divisor, _new_group())
	leave_paid = 0.0 if m.credit_table else m.leave_credits_earned
	leave_money = 0.0
	for divisor, group in by_divisor.items():
		credits, overtime_quarters, doubled_days = group[0], group[2], group[3]
		rate = (float(basic) / divisor) if divisor else 0.0
		leave_credit = leave_paid if divisor == pay_divisor else 0.0
		paid = credits + leave_credit
		m.earning_basic += paid * rate
		# What the 11 AM quarter cost in pay (DayVerdict.late_days): a quarter on a worked day, nothing
		# on an absent day that was already losing more than its own four.
		m.late_window_deduction += group[G_LATE] * rate
		# In paid days, from the day's own credit rule: on an absent day only the quarters
		# above its own four cost money (DayVerdict.doubled_days).
		m.double_deduction += doubled_days * rate
		# ALV-752: the rest of the shortfall. Quarters lost that are not the 11 AM quarter and
		# not the doubled part are plain short hours. Leave days are paid by the month's credits,
		# so what is left of them (days on leave less the credits) is unpaid, or surplus pay.
		m.absence_deduction += group[G_ABSENT] * rate
		m.held_deduction += group[G_HELD] * rate
		m.short_hours_deduction += (group[G_QLOSS] - group[G_LATE] - doubled_days) * rate
		leave_money += (group[G_LEAVE] - leave_credit) * rate
		m.overtime_earning += overtime_quarters / QUARTERS_PER_DAY * rate
	# The report's "Daily rate" is the pay month's rate.
	m.daily_rate = (float(basic) / pay_divisor) if pay_divisor else 0.0
	m.unpaid_leave_deduction = max(0.0, leave_money)
	m.leave_credit_earning = max(0.0, -leave_money)
	# Days of the period with no attendance record are not paid (seven-day week). For a joiner
	# or leaver they are the days outside their employment.
	m.not_on_payroll_deduction = max(0, month_days - m.days_with_record) * m.daily_rate
	if pay_date:
		months.add((pay_date.year, pay_date.month))
	if len(months) > 1:
		m.notes.append(
			"This period crosses months, so each day is priced at its own month's rate "
			"(Basic divided by the days in that month). The Daily rate shown is the rate "
			"of the month the period ends in{0}.".format(
				", and any leave paid out is priced at that rate" if leave_paid else ""))

	m.free_reds = int(free_reds or 0)
	m.mark_rate = float(mark_rate or 0)
	if not earns_marks:
		m.reds = 0
		m.greens = 0
	m.deductible_reds = max(0, m.reds - m.free_reds)
	m.red_deduction = m.deductible_reds * m.mark_rate
	m.green_earning = m.greens * m.mark_rate

	# ── grooming reds (slice 066): every marked day at the grade's rate, no
	# free allowance, and never above 3% of the month's earned Basic - the
	# back-stop behind the stop at marking (SEC-10, D2). Pending counsel on
	# what "wages payable" is; the earned Basic is the smaller figure, so it
	# errs toward the employee.
	m.grooming_days = int(grooming_days or 0) if earns_marks else 0
	full = m.grooming_days * m.mark_rate
	limit = round(0.03 * m.earning_basic, 2)
	m.grooming_deduction = min(full, limit)
	m.grooming_capped = full > limit
	if m.grooming_capped:
		m.notes.append("{0} grooming reds at ₹{1:,.0f}, capped at ₹{2:,.0f} by the legal "
		               "limit.".format(m.grooming_days, m.mark_rate, limit))
	elif m.grooming_days:
		m.notes.append("{0} grooming reds at ₹{1:,.0f}.".format(m.grooming_days, m.mark_rate))

	m.incentive = float(incentive or 0)
	m.other_deductions = float(other_deductions or 0)
	m.gross = m.earning_basic + m.green_earning + m.overtime_earning + m.incentive
	m.net = m.gross - m.red_deduction - m.grooming_deduction - m.other_deductions
	return m
