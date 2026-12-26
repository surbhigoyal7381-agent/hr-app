"""The payroll rules engine: one day of attendance in, a verdict out.

Written once, for every tenant. The rules themselves are data, held in an
`Alvoraa Payroll Rule Set` record per company, so a client with a different slab
table needs a new record and not a new branch of this code.

`evaluate_day` is a pure function. It takes numbers and flags, touches no
database, and returns a `DayVerdict`. That is deliberate: every rule below came
from a client document with worked examples, and a pure function is the only
way to hold those examples as tests that still pass a year from now.

THE RULES, and where each comes from (PP Jewellers rule-by-rule, 7 Oct 2026,
plus the addendum of 8 Oct 2026):

  GBL-03/ATT-01  The denominator is the employee's own gross shift length. The
                 40-minute break is NOT subtracted. Shifts run 510 to 660
                 minutes, so a flat 600 would mis-rate most of the company.

  GBL-04         Six minutes' grace on arrival.

  ATT-02/ATT-03  The slab table turns the percentage into quarters off and a
                 red. A quarter is a quarter of a day's pay.

  ATT-03 + the   At most two reds in a day: one for arriving late, one for
  8 Oct ruling   leaving early. The band supplies the first. The second appears
                 only when both happened AND the band deducted no quarters -
                 because a quarter already charges for the missing minutes, and
                 charging them again as a red is the double penalty GBL-09
                 forbids. In practice two reds are reachable only in the
                 90-98.9% band, which is the one red band with zero quarters.

  ATT-04         An employee checking in inside the late window loses an extra
                 quarter. It applies to everybody (15 Oct 2026); whether it
                 bites depends on their own shift, below. GBL-09 says plainly this is NOT an overlap: it
                 charges the window of arrival, not the minutes missed, so it
                 stacks on the slab quarter and suppresses no red. It is never
                 doubled on a special day (confirmed 8 Oct 2026).

                 The window is a clock time, not an offset, exactly as the
                 client wrote it. That breaks on shifts starting at or after
                 the window: arriving 11:00 on an 11:00 shift is on time, and
                 the rule as written would still charge it. `_window_applies`
                 refuses to fire in that case. A punctual employee is never
                 charged.

  ATT-06         A present day with one punch is HELD - not paid, not
                 penalised - until somebody supplies the missing time. 0% is
                 not a measurement here, it is the absence of one, and feeding
                 it to the slab table would deduct a full day for a missed
                 button press.

                 Confirming does NOT pay the day in full. It supplies the
                 check-out time, and the day is then measured from that like
                 any other (settled 9 October 2026). Paying in full would make
                 a forgotten punch better than an honest early departure.

  WSD-01/02      On a special day the SLAB quarters are multiplied. Reds are
                 never multiplied, and neither is the ATT-04 quarter.

  WSD-05/06      Doubling applies to everybody except contract staff, who take
                 the single deduction (15 Oct 2026). It is read from the
                 employee's CATEGORY, so it follows employment type rather than
                 a box kept in step by hand.

  GRN-02/03      Morning green: in two hours or more early, open to everyone.
                 Night green: out an hour or more late, flagged staff only.

THREE SETTINGS FROM DTC'S ANSWERS OF 6 AND 11 NOVEMBER 2026 (ALV-326). Each is
on the rule set and off by default, so a tenant that sets none of them is judged
exactly as before. Surbhi, 2026-11-11: nothing company-specific in code.

  count_shift_hours_only  Only time inside the shift counts. Staying late does
                 not make up for arriving late, arriving early buys nothing, and
                 arriving within grace counts from the shift start. Off: first
                 punch to last, capped at 100%, as ever. (DTC: on.)

  break_allowance_minutes  A break is the gap between punch 2 and 3, 4 and 5,
                 and so on. Up to this many minutes a day are free; beyond is
                 deducted. A day with an odd number of punches has one missing,
                 so nobody can say which gap was a break: none is deducted, and
                 the reasons say so. A two-punch day (a muster-roll day, first
                 and last only) has no gap at all. 0: no break rule. (DTC: 40.)

  longest_break_minutes  ALV-768. A gap longer than this is not a break: it is
                 left out of the break total, with a reason line. A phone tap beside a machine scan makes four
                 punches and read as a ten-hour break. Default 180.

  late_quarter_after_minutes  From the shift start, in whole minutes. Past
                 grace and up to this many minutes late: 1 red. Later: the
                 larger of 1 quarter and the band's quarters, and the lateness adds
                 no red. The band's own red stays only if the band itself took
                 quarters (ALV-815, 2026-12-25). A late red and a band red on
                 one day are one red, not two - except the two-red rule above,
                 which still stands (DTC, 2026-11-11). 0: no late rule, the
                 band alone decides. (DTC: 30.)

  The last two can be overridden per employee category (0 = the rule set's).
  Greens and the late window still read the real first and last punch.
"""

import math
from dataclasses import dataclass, field
from datetime import datetime

# A day is four quarters. Used to cap a doubled deduction description, never to
# cap the deduction itself - a fully absent employee on a special day really
# does lose two days (WSD-04).
QUARTERS_PER_DAY = 4

# Half a day is two quarters. A half-day leave's worked half can never lose more
# than that before any special-day doubling (slice 063, 01d D1 and E-a).
HALF_DAY_QUARTERS = 2

# GRN-02 and GRN-03 thresholds, in minutes. Not configurable yet: no tenant has
# asked for a different figure, and a knob nobody turns is a knob to maintain.
MORNING_GREEN_EARLY_MINUTES = 120
NIGHT_GREEN_LATE_MINUTES = 60

# Slice 091: overtime starts to count one hour after the person's own shift end,
# the same gate as the night green. Kept as its own name because it is its own rule.
OVERTIME_AFTER_SHIFT_MINUTES = 60

# Slice 094: how a band row's number becomes a time for THIS employee.
#
# A band pinned to the clock pays the same quarter to a person who stayed two
# and a half hours and a person who stayed four, because their shifts end at
# different times. The other two bases pay the same money for the same extra
# effort. CLOCK is what slice 091 built and stays the default, because it is
# what is live on main (Surbhi, 29 Nov 2026).
OVERTIME_BASIS_CLOCK = "Clock time"
OVERTIME_BASIS_AFTER_SHIFT = "Minutes after shift end"
OVERTIME_BASIS_PERCENT_OF_SHIFT = "Percent of shift"
OVERTIME_BASES = (OVERTIME_BASIS_CLOCK, OVERTIME_BASIS_AFTER_SHIFT,
                  OVERTIME_BASIS_PERCENT_OF_SHIFT)

# Punches closer together than this are the same event, not an in and an out.
# Readers double-read: HR-EMP-00031 on 1 October 2026 has punches at 10:09:00
# and 10:09:01. Read literally that is a one-second working day, 0% attendance
# and a whole day's pay gone - the ATT-06 problem wearing a different hat. Two
# minutes is comfortably longer than any double-read and shorter than any real
# shift anybody would work, so collapsing inside it cannot hide a genuine day.
DUPLICATE_PUNCH_MINUTES = 2


def collapse_duplicate_punches(times, window_minutes=DUPLICATE_PUNCH_MINUTES):
	"""Fold a reader's repeat scans into one punch each.

	`times` is minutes from midnight, in order. Returns the distinct punches.
	A day that collapses to a single punch is then held by ATT-06, which is the
	right answer: somebody arrived and no departure was ever recorded.
	"""
	distinct = []
	for t in sorted(times):
		if distinct and t - distinct[-1] <= window_minutes:
			continue
		distinct.append(t)
	return distinct


def label_punches(rows) -> list:
	"""A day's punches with every missing In/Out filled in from their order.

	Some readers send no direction at all - DTC's machines send a time and
	nothing else - so a screen that asked "is the last punch an IN?" said
	"Check in" to somebody who had badged in that morning. This answers it the
	way the shift and the engine already read the day: in order, first In, next
	Out. A punch that carries a label keeps it and sets the state; a repeat scan
	(within DUPLICATE_PUNCH_MINUTES of the punch before it) takes that punch's
	label instead of flipping the day - in whole minutes, exactly as
	collapse_duplicate_punches folds them, so the button and the engine always
	count the same punches.

	`rows` are dicts (or frappe._dicts) with `time` and `log_type`, earliest
	first, all from one calendar day. Returns copies, of the same type, with
	`log_type` filled in. Nothing is written anywhere: this is for what a screen
	shows, never for what is stored.

	Known limit: the lists start at midnight, so a shift that crosses midnight
	would read the wrong way round. No DTC shift does (latest ends 10 PM).
	"""
	out, inside, last = [], False, None
	for r in rows:
		r = type(r)(r)
		t = r.get("time")
		t = t if isinstance(t, datetime) else datetime.fromisoformat(str(t)[:19])
		t = t.hour * 60 + t.minute
		repeat = last is not None and t - last <= DUPLICATE_PUNCH_MINUTES
		if r.get("log_type") in ("IN", "OUT"):
			inside, last = r["log_type"] == "IN", t
		elif repeat and out:
			r["log_type"] = out[-1]["log_type"]
		else:
			r["log_type"] = "OUT" if inside else "IN"
			inside, last = not inside, t
		out.append(r)
	return out


def break_gaps(times: list, longest: int = 0) -> list:
	"""The gaps between punch 2 and 3, 4 and 5, and so on, as (out, back) pairs.

	`times` is the day's distinct punches in order. The first punch is the
	arrival and, on a finished day, the last is the departure; every pair in
	between is a break. The home banner asks this during the day too, when only
	the breaks already over have a pair.

	`longest` (ALV-768, the rule set's "Longest Break"): a gap longer than this
	many minutes is left out - it is not a break. 0 leaves every gap in, as
	before. Why: an app tap three minutes after a machine scan makes four
	punches, and the gap between the second and the third read as a ten-hour
	break and took four quarters.
	"""
	return split_breaks([(times[k], times[k + 1]) for k in range(1, len(times) - 1, 2)], longest)[0]


def split_breaks(gaps, longest: int = 0) -> tuple:
	"""(gaps that are breaks, gaps too long to be one). `longest` 0 keeps all."""
	if not longest:
		return list(gaps), []
	return ([g for g in gaps if g[1] - g[0] <= longest],
	        [g for g in gaps if g[1] - g[0] > longest])


def punch_minutes(times, day=None) -> list:
	"""A day's punch times as whole minutes from midnight, repeat scans folded.

	Seconds are dropped (ALV-326, D3: 10:36:40 reads as 10:36). The engine and
	the break shown on screen (ALV-328) both start here, so the two cannot count
	one day differently. `times` are datetimes, in any order.

	`day` is the working day the punches belong to. A punch on a later calendar
	date runs on past 1440: leaving at 00:00:42 after a 20:30 shift end is
	minute 1440, the last punch out, not the first punch in (ALV-402).
	"""
	def minute(t):
		late = (t.date() - day).days * 1440 if day else 0
		return late + t.hour * 60 + t.minute

	return collapse_duplicate_punches([minute(t) for t in times])


def shift_span(start, end):
	"""A shift's start and end on ONE clock: minutes from midnight of the day the
	shift STARTED. That is the clock `punch_minutes` above puts the punches on.

	A night shift ends on the next day, so its end runs past 1440. DTC's
	`NOIDA - 8:30 PM - 7:30 AM` is (1230, 1890), not (1230, 450). Without this the
	length comes out negative and every consumer that subtracts gives up: the pay
	engine used to (ALV-679), and the employee's own check-in banner did
	(ALV-690).

	Returns None when either time is missing - the same answer both callers
	already give for a shift they cannot measure.

	It does NOT answer "has this shift a length". Each caller keeps its own
	guard, because they want different things: the engine stores a zero-length
	shift and lets its "no length" guard catch it later. Hence `<` and never
	`<=` - a shift that starts and ends at the same minute must stay zero rather
	than silently becoming 24 hours.
	"""
	if start is None or end is None:
		return None
	start, end = int(start), int(end)
	if end < start:
		end += 1440
	return start, end


def minutes_on_break(gaps, start: float, end: float) -> float:
	"""Minutes of the (out, back) gaps that fall between `start` and `end`.

	The one break sum: the engine, the home banner and the break shown on screen
	(ALV-328) all call it, so a day's break is the same number everywhere.
	"""
	return sum(max(0, min(back, end) - max(out, start)) for out, back in gaps)


def late_charge(late_by: float, grace_minutes: float, quarter_after: int) -> str:
	"""What arriving `late_by` minutes after the shift start costs (ALV-326).

	"" within grace, or when the rule is off (`quarter_after` 0). "red" up to
	`quarter_after` minutes after the start, "quarter" beyond.
	"""
	if not quarter_after or quarter_after <= 0 or late_by <= grace_minutes:
		return ""
	if late_by <= quarter_after:
		return "red"
	return "quarter"


def charge_for(late: str, band_quarters: int, band_red: bool) -> tuple:
	"""Quarters and reds for a day, from its arrival charge and its band.

	The one place the two meet, so the payslip and the home banner cannot
	disagree. `band_quarters` is whatever the caller charges for the band - the
	engine passes it after special-day doubling, the banner (which shows no
	doubling) before.

	  "" (in grace, or rule off)  the band decides alone
	  "red"      the band's quarters and 1 red; a band red is that same red
	  "quarter"  the larger of 1 quarter and the band's quarters.
	                "Larger", not "added": DTC took 2 quarters, not 3, from a
	                99-minute-late day whose band said 2. The band's red stays
	                only if the band itself took quarters (ALV-815): where the
	                quarter is for the lateness alone, a red on top would charge
	                the lateness twice.

	The two-red rule needs the early departure as well, so the engine adds it.
	"""
	if late == "quarter":
		return max(1, band_quarters), 1 if band_red and band_quarters > 0 else 0
	if late == "red":
		return band_quarters, 1
	return band_quarters, 1 if band_red else 0


def _clock(minutes: float | None) -> str | None:
	"""A minute count on the engine's clock, written the way a person reads it.

	ALV-682. The clock starts at midnight of the day the shift began and runs
	straight on, so a night shift's 07:30 is 1890 and printed raw it read
	"31:30" - an hour no clock has. The reader of these lines is an employee
	querying their own pay, or the HR person answering them, so give the time
	they would recognise and say which day it falls on.

	`minutes` can exceed 1440 only since ALV-679 put the shift end and the
	confirmed leaving time on this same clock; before that every caller passed
	a time inside one day, and for those this returns exactly what it always
	did.

	None in, None out, so the Daily Attendance Workings report can call this in
	place of the unwrapped copy it used to carry (a day with no check-out has no
	out time to print).
	"""
	if minutes is None:
		return None
	whole = int(minutes)
	day, rest = divmod(whole, 1440)
	text = "{0:02d}:{1:02d}".format(*divmod(rest, 60))
	if not day:
		return text
	# A shift may be configured to end at any hour of the next day, so do not
	# promise "morning" for a time that is not one.
	return text + (" next morning" if rest < 12 * 60 else " next day")


def _worked_percent(counted_from: float, last_out: float, shift_start: int, shift_end: int,
                    length: float, shift_hours_only: bool, gaps, odd_count: bool,
                    break_allowance: int, reasons: list, longest_break: int = 0) -> float:
	"""The share of `length` worked, less breaks over the allowance.

	With `shift_hours_only` the span is clipped to the shift; without it, it
	runs from `counted_from` to the last punch and is capped at 100%, as it
	always was. `break_allowance` 0 means no break rule. Writes its working
	into `reasons`.
	"""
	start, end = counted_from, last_out
	if shift_hours_only:
		start, end = max(start, shift_start), min(end, shift_end)
	span = max(0, end - start)
	over = 0
	if break_allowance > 0:
		if odd_count:
			reasons.append(
				"A punch is missing from the middle of the day, so breaks could not "
				"be measured and none is deducted.")
		else:
			gaps, too_long = split_breaks(gaps, longest_break)
			for out, back in too_long:
				reasons.append(
					f"A gap of {back - out:.0f} minutes between punches ({_clock(out)} to {_clock(back)}) "
					f"is longer than the {longest_break} minute limit, so it is not counted as a break.")
			on_break = minutes_on_break(gaps, start, end)
			over = max(0, on_break - break_allowance)
			if on_break:
				reasons.append(
					"Breaks: {0:.0f} minutes. The first {1} are allowed, so {2:.0f} "
					"deducted.".format(on_break, break_allowance, over))
	worked = max(0, span - over)
	percent = min(100.0, worked / length * 100.0)
	if shift_hours_only:
		reasons.append(
			"Counted {0:.0f} of {1:.0f} minutes, {2:.1f}%. Only time inside the shift "
			"counts, from {3} to {4}.".format(
				worked, length, percent, _clock(start), _clock(end)))
	else:
		reasons.append(
			"Present {0:.0f} of {1:.0f} shift minutes, {2:.1f}% of the shift."
			.format(worked, length, percent))
	return percent


@dataclass
class DayVerdict:
	"""What the engine decided about one employee on one day, and why.

	`reasons` is not decoration. A disputed payslip is answered by reading this
	back to the employee, so every number that moved has a line explaining it.
	"""

	held: bool = False
	absent: bool = False
	on_leave: bool = False
	attendance_percent: float = 0.0
	slab_quarters: int = 0
	extra_quarters: int = 0
	doubled: bool = False
	# ALV-752: the part of slab_quarters the special-day doubling ADDED. A split-out for
	# the salary report only: it is already inside slab_quarters, so nothing else reads it.
	doubled_quarters: int = 0
	reds: int = 0
	greens: int = 0
	late_arrival: bool = False
	early_departure: bool = False
	late_window_hit: bool = False
	# Slice 063: half of this day is approved leave (Frappe's "Half Day" with a
	# leave application behind it). Everything else on the verdict then
	# describes the OTHER half only.
	half_leave: bool = False
	# Slice 091: quarters of a day EARNED by staying late. Deliberately not part of
	# total_quarters (which is quarters LOST) and not read by day_credit, so no
	# existing total moves. The month adds it as its own money line.
	overtime_quarters: int = 0
	reasons: list = field(default_factory=list)

	@property
	def total_quarters(self) -> int:
		"""Every quarter lost on the day, doubling already applied."""
		return self.slab_quarters + self.extra_quarters

	@property
	def days_deducted(self) -> float:
		return self.total_quarters / QUARTERS_PER_DAY

	@property
	def day_credit(self) -> float:
		"""What this one day is worth in paid days.

		Three shapes, and the difference between them is the whole of ATT-06
		and correction C-1:

		  HELD      0. Neither paid nor deducted. Paid only once HR approves the
		            missing time, so it must not be netted off here.

		  ABSENT    0, and only the quarters ABOVE four are deducted. The day is
		            already unpaid by not being worked; charging four quarters
		            as well would dock the same day twice. On a special day the
		            doubling gives eight quarters, four are 'above', and one
		            extra day comes off - which is exactly the two-day penalty
		            WSD-04 asks for, and nothing more.

		  WORKED    1, less a quarter of a day for each quarter lost. A 70% day
		            carrying one quarter pays 0.75. That is correction C-1:
		            every day an employee is owed salary for, they get.
		"""
		return self._credit_for(self.total_quarters)

	@property
	def quarters_cost_days(self) -> float:
		"""What the quarters lost on this day cost, in paid days (ALV-752): the day's credit with
		no quarters lost, less its credit as it is. On an absent day only the quarters above its
		own four cost anything, so this is not always quarters / 4."""
		return self._credit_for(0) - self.day_credit

	@property
	def doubled_days(self) -> float:
		"""What the special-day doubling cost this day, in paid days (ALV-752).

		The day's credit without the doubled quarters, less its credit with them. Asked of
		the same rule as `day_credit` and not worked out as quarters / 4, because an absent
		day charges only the quarters ABOVE its own four: where a rule set's lowest band
		takes 2, doubling it to 4 adds two quarters and removes no pay at all.
		"""
		if not self.doubled_quarters:
			return 0.0
		return self._credit_for(self.total_quarters - self.doubled_quarters) - self.day_credit

	@property
	def late_days(self) -> float:
		"""What the 11 AM quarter cost this day, in paid days (ALV-752): asked of the same rule as
		`day_credit`, after the doubled part is taken out, so the doubling and the 11 AM quarter never
		count the same quarter twice. On an absent day only the quarters above its own four cost
		money, so an 11 AM quarter there can cost nothing."""
		if not self.extra_quarters:
			return 0.0
		without_doubling = self.total_quarters - self.doubled_quarters
		return self._credit_for(without_doubling - self.extra_quarters) - self._credit_for(without_doubling)

	def _credit_for(self, total_quarters) -> float:
		if self.held:
			return 0.0
		if self.half_leave:
			# Half the day is leave, funded at month level like a full leave
			# day, so it adds nothing here. The other half is worth 0.5, less a
			# quarter-day per quarter lost; absent, it is unpaid and only the
			# quarters above its own two are charged (the full-day rule, halved).
			if self.absent:
				return -max(0, total_quarters - HALF_DAY_QUARTERS) / QUARTERS_PER_DAY
			return 0.5 - total_quarters / QUARTERS_PER_DAY
		if self.on_leave:
			# Approved leave. The day itself is funded by a leave credit at
			# month level (LB-02), so it contributes nothing here - and it is
			# certainly not an absence to be charged for.
			return 0.0
		if self.absent:
			return -max(0, total_quarters - QUARTERS_PER_DAY) / QUARTERS_PER_DAY
		return 1.0 - total_quarters / QUARTERS_PER_DAY


# How many days a regular employee must attend before the month's leave class
# is credited at all. Below it they are paid for the days they worked and
# nothing else (LB-01, as settled on 9 October 2026).
LEAVE_THRESHOLD_DAYS = 15


# The accrual calendar is 30 days by policy, whatever the real month holds, so
# a 31-day month grants no extra period.
ACCRUAL_MONTH_DAYS = 30

# Period lengths are typed by a person, and a figure like 7.33 would not divide
# cleanly in binary. A period counts as closed if it is within this of closing,
# so nobody loses a credit to a rounding error.
PERIOD_EPSILON = 1e-9


def leave_credits_for_month(days_present, period_days, credit_per_period,
							monthly_cap, threshold_days=LEAVE_THRESHOLD_DAYS,
							month_days=ACCRUAL_MONTH_DAYS):
	"""Compensatory leave: a gate, then an accrual on days actually attended.

	Settled by Surbhi, 9 October 2026, after seeing what a flat credit did at
	the boundary.

		Below `threshold_days` present  ->  nothing. Paid for the days worked.
		At or above it                  ->  one credit per completed period of
											attendance, capped at the class.

	The cadence as first set for DTC on 9 October 2026:

		A - 1 day every 7.5 days attended, up to 4
		B - 1 day every 10 days attended,  up to 3
		C - half a day every 7.5 days,     up to 2

	SUPERSEDED for DTC on 21 October 2026 (slice 063, 01e): the whole class
	figure is given on the 1st and counts once 15 days are attended. That is
	settings, not code - one 15-day period worth the whole class (A 15/4/4,
	B 15/3/3, C 15/2/2, `accrual_month_days` 15). The function is unchanged.

	THE INPUT IS DAYS PRESENT, NOT DAYS ELAPSED. An earlier version accrued on
	calendar time, which would credit an absent employee for a month they never
	worked. Here the periods are periods of attendance, so the credit tracks
	what somebody actually did.

	WHY BOTH A GATE AND A SLOPE.

	A flat class credit made the threshold brutally sharp: on a 25,000 basic the
	fifteenth day of attendance was worth 4,167 rupees - five days' pay for one
	day's work, on a predictable date. Accruing above the gate halves that to
	three days while leaving the principle intact: come only a few days and you
	are paid for those days only. Dropping the gate entirely would smooth it
	further but would start paying credit at eight days attended, which is the
	principle DTC did not want.

	LB-05 is why a credit behaves like pay rather than leave: nothing carries
	forward and every credit is encashed in the same month.

	Full attendance still earns the full class - four periods of 7.5 days close
	inside 30. The cap is belt and braces for a cadence and class total that
	disagree; the rule set refuses to save such a pair anyway.

	A NEW JOINER CANNOT REACH THE GATE in their first part-month, so they earn
	nothing and are paid for the days they worked. That follows from the rule as
	stated, and is flagged for DTC rather than quietly worked around.
	"""
	if not period_days or period_days <= 0:
		return 0.0
	if not credit_per_period or credit_per_period <= 0:
		return 0.0
	if days_present < threshold_days:
		return 0.0
	attended = max(0.0, min(float(days_present), float(month_days)))
	periods = int((attended + PERIOD_EPSILON) // float(period_days))
	earned = periods * float(credit_per_period)
	cap = float(monthly_cap or 0)
	return min(earned, cap) if cap > 0 else earned


def overtime_band_edges(bands, shift_end, shift_minutes, basis=OVERTIME_BASIS_CLOCK):
	"""Band rows turned into clock edges for ONE employee (slice 094).

	`bands` is [(value, total_quarters)], and what `value` means is the basis:

	* `Clock time` - minutes from the shift day's midnight. The value IS the edge.
	  This is slice 091's only behaviour and the default.
	* `Minutes after shift end` - minutes after this person's own shift end.
	* `Percent of shift` - that percent of this person's own shift length, counted
	  from their shift end. 25% of a 10-hour shift is 2.5 hours after it ends.

	Edges land on a whole minute, because a payslip question is answered with a
	time somebody can read off a punch list, not with 2.5 minutes of a minute.

	Ordering is preserved: for every basis the edge rises with the value, so the
	rule set's "a later row must earn more" check still holds for every shift.
	"""
	rows = sorted(bands)
	if basis == OVERTIME_BASIS_AFTER_SHIFT:
		return [(shift_end + int(round(float(v))), q) for v, q in rows]
	if basis == OVERTIME_BASIS_PERCENT_OF_SHIFT:
		return [(shift_end + int(round(shift_minutes * float(v) / 100.0)), q)
		        for v, q in rows]
	return [(v, q) for v, q in rows]


def overtime_quarters_for(last_out, shift_end, bands, next_band_percent=100,
                          basis=OVERTIME_BASIS_CLOCK, shift_minutes=0) -> int:
	"""Quarters earned by the last punch of the day (slice 091).

	`last_out` is minutes from the SHIFT DAY's midnight, so 01:00 the next morning
	is 1500, not 60 (`punch_minutes`, ALV-402). `bands` is [(value, total_quarters)];
	`basis` and `shift_minutes` turn each value into an edge on that same clock -
	see `overtime_band_edges`. With the default basis the value IS the edge, which
	is what slice 091 built. A band counts once the punch is AT OR AFTER its edge
	(Surbhi, 24 Nov 2026: a milestone passed), and the largest one reached wins
	(the rule set refuses a table where later pays less). Nothing counts before
	shift end + 60 minutes, whatever the basis.

	`next_band_percent` (ALV-478, Surbhi, 26 Nov 2026; 100 or blank = off): once a band is
	reached, a last punch that is at or past this percent of the way from that band's edge
	to the NEXT band's edge is paid the next band. At or past, so 75% of 23:00 to 01:00
	(120 minutes) is exactly 00:30 and 00:30 pays. Whole-number arithmetic, no rounding:
	(last_out - edge) * 100 >= percent * window. Nothing before the first band, and the
	last band is the cap.
	"""
	if last_out is None or last_out < shift_end + OVERTIME_AFTER_SHIFT_MINUTES:
		return 0
	ordered = overtime_band_edges(bands, shift_end, shift_minutes, basis)
	reached = [i for i, (edge, _q) in enumerate(ordered) if last_out >= edge]
	if not reached:
		return 0
	i = reached[-1]
	percent = next_band_percent or 100
	if percent < 100 and i + 1 < len(ordered):
		edge, next_edge = ordered[i][0], ordered[i + 1][0]
		if (last_out - edge) * 100 >= percent * (next_edge - edge):
			return ordered[i + 1][1]
	return max(quarters for edge, quarters in ordered if last_out >= edge)


def round_percent(percent) -> float:
	"""A day's percentage as the band lookup reads it: one decimal, .05 upwards
	(ALV-401). The portal's ladder uses this too, so the two cannot disagree."""
	return math.floor(float(percent) * 10 + 0.5) / 10


def find_slab(slabs, percent):
	"""The one row covering this percentage.

	`slabs` is a list of objects with percent_from, percent_to, quarters_off and
	raises_red - the child rows of a rule set, or anything shaped like them.

	percent_to is exclusive so the rows meet without overlapping, with one
	exception: the last row has to include 100 itself, or a full day's
	attendance would match nothing. The rule set controller has already
	refused to save a table with a gap or an overlap, so exactly one row
	matches and returning the first is not a tie-break.

	The percentage is rounded to one decimal, .05 upwards, before the lookup
	(ALV-401, Surbhi, 20 Nov 2026): DTC reads 534 of 540 minutes (98.89%) as
	98.9, which is the no-red band. Only the lookup rounds; callers keep the
	exact figure. Not Python's round(), which sends some .x5 values down.
	"""
	percent = round_percent(percent)
	ordered = sorted(slabs, key=lambda r: float(r.percent_from))
	for row in ordered:
		lo, hi = float(row.percent_from), float(row.percent_to)
		if lo <= percent < hi:
			return row
	# The top of the table, inclusive.
	if ordered and percent >= float(ordered[-1].percent_from):
		return ordered[-1]
	return None


def _window_applies(window_from, window_to, shift_start, grace_minutes):
	"""Whether the late window can honestly be called late for this shift.

	ATT-04 is written as a clock time (11:00-11:30), which only means "late" on
	a shift starting before it. DTC run shifts starting 08:30 to 12:00. On the
	11:00 shift, arriving 11:00 is on time; on the 11:30 and 12:00 shifts it is
	early. The rule as written would charge all three.

	Returning False leaves those employees alone rather than quietly inventing
	a different rule for them. If DTC want the window to follow the shift, that
	is a change to the rule, not something to guess at here.

	CONFIRMED by Surbhi on 15 October 2026, shift by shift: on an 08:30 shift
	arriving 11:00 is late and charges; on an 11:00 shift it is on time and the
	rule is skipped; on an 11:30 or 12:00 shift it is early and the rule is
	skipped. So this is a settled decision, not an open question.

	All times are minutes from midnight.
	"""
	if window_from is None or window_to is None:
		return False
	return window_from > shift_start + grace_minutes


def _judge_other_half(v, shift_start, shift_end, first_in, last_out, punch_count, regularised,
                      slabs, doubles, multiplier, earns_marks, shift_hours_only=False,
                      gaps=(), break_allowance=0, longest_break=0):
	"""The worked half of a half-day leave day (slice 063; 01d D1-D5, OD-1 iv).

	Surbhi, 21 Oct 2026. Frappe does not record WHICH half was the leave, so
	arriving "late" or leaving "early" may be the leave itself: no late, early or
	late-window charge, and no green mark (D4). The other half is measured
	against HALF the shift on the same slab table, losing at most two quarters
	before any special-day doubling. Reds come only from the slab.

	Fewer than two punches: absent (doubled on a special day), unless HR has
	approved a half-day correction for that half - then it counts as worked in
	full, with no punch needed (OD-1 remedy iv). A full day corrected with no
	punches is still HELD by the rules above; this difference is hers, by name.
	"""
	v.half_leave = True
	v.reasons.append("Half-day leave: half the day is approved leave, funded at month level.")

	if punch_count >= 2 and first_in is not None and last_out is not None:
		# ALV-326: the same shift-hours and break settings as a full day. There
		# is no late charge on this day (D4), so the count starts at the real
		# first punch.
		v.reasons.append("Other half, measured against half the shift:")
		percent = _worked_percent(first_in, last_out, shift_start, shift_end,
		                          (shift_end - shift_start) / 2.0, shift_hours_only, gaps,
		                          punch_count % 2 == 1, break_allowance, v.reasons, longest_break)
		v.attendance_percent = percent
		row = find_slab(slabs, percent)
		if row is None:
			v.held = True
			v.reasons.append(
				"Held: no slab row covers {0:.1f}%. The rule set has a gap and cannot "
				"judge this half.".format(percent))
			return v
		quarters = min(HALF_DAY_QUARTERS, int(row.quarters_off or 0))
		v.reds = 1 if (row.raises_red and earns_marks) else 0
		v.reasons.append("Slab {0}-{1}%: {2} quarter(s) off, at most 2 on a half day{3}."
		                 .format(row.percent_from, row.percent_to, quarters,
		                         ", 1 red" if v.reds else ", no red"))
	elif regularised:
		v.attendance_percent = 100.0
		v.reasons.append(
			"Other half: a punch is missing, and HR approved a half-day correction, so "
			"the half counts as worked in full.")
		return v
	else:
		v.absent = True
		quarters = HALF_DAY_QUARTERS
		v.reasons.append(
			"Other half: no complete pair of punches and no approved correction, so it "
			"counts as absent.")

	if doubles and quarters:
		v.reasons.append("Special day: {0} quarter(s) multiplied by {1} to {2}."
		                 .format(quarters, multiplier, quarters * multiplier))
		v.doubled_quarters = quarters * multiplier - quarters
		quarters = quarters * multiplier
		v.doubled = True
	v.slab_quarters = quarters
	v.reasons.append("No late, early or late-window charge and no green mark on a "
	                 "half-day leave day.")
	return v


def evaluate_day(
	*,
	shift_start,
	shift_end,
	first_in,
	last_out,
	punch_count,
	marked_absent=False,
	marked_on_leave=False,
	confirmed_out=None,
	grace_minutes=0,
	slabs=None,
	is_special_day=False,
	special_day_multiplier=1,
	double_deduction_applies=False,
	late_window_from=None,
	late_window_to=None,
	late_window_extra_quarters=0,
	late_window_flagged=False,
	night_green_eligible=False,
	morning_green_eligible=True,
	earns_marks=True,
	half_day_leave=False,
	other_half_regularised=False,
	shift_hours_only=False,
	late_quarter_after_minutes=0,
	break_allowance_minutes=0,
	longest_break_minutes=0,
	break_gaps=(),
	overtime_bands=(),
	overtime_next_band_percent=100,
	overtime_band_basis=OVERTIME_BASIS_CLOCK,
	overtime_eligible=True,
	overtime_replaces_night_green=False,
	typed_first_in=False,
	typed_last_out=False,
	typed_times_count=False,
	confirmed_out_can_earn=True,
) -> DayVerdict:
	"""Judge one employee on one day.

	Every time is minutes from midnight. `first_in` and `last_out` may be None
	on a day with no usable punches. `break_gaps` is the day's (out, back)
	pairs from `break_gaps()`; it is ignored on a day with an odd punch count.
	The three ALV-326 settings default to off, which is the old behaviour.

	`half_day_leave` (slice 063): half of the day is approved leave. The other
	half is judged by `_judge_other_half`. `other_half_regularised` says HR
	approved a half-day correction for that half (OD-1 remedy iv).

	The three slice 094 overtime settings all default to slice 091's behaviour:
	bands read as clock times, everybody eligible, and overtime on top of the
	night green rather than instead of it.

	`typed_first_in` / `typed_last_out` (ALV-492): that end of the day was typed
	by a person into a missing-punch request and approved, not recorded by a
	machine. They default to False, which is how every day was judged before.

	`typed_times_count` (ALV-823): the company's rule set says a time entered by
	a person counts like a punch, so it can earn greens and overtime. Off by
	default. `confirmed_out_can_earn` is the guard on it: False means the
	held-day time is outside the shift's punch window, so it still measures the
	day but pays nothing. It does nothing while the tick is off.
	"""
	v = DayVerdict()
	slabs = slabs or []
	# True when `last_out` was typed by a person, not punched. A typed time never
	# pays overtime (091, Q7): HR typing a time must not move money.
	#
	# ALV-492: there are TWO ways a time gets typed, and until 2026-12 only one
	# of them was seen here. `confirmed_out` below is the held-day confirmation.
	# `typed_last_out` is a punch an approved missing-punch request inserted - a
	# real Employee Checkin row, indistinguishable from a machine scan unless its
	# `alvoraa_fix_added_request` is read. The engine never read it, so a typed
	# late OUT earned the night green and overtime: Surbhi's 25 Nov rule broken
	# by the other door. Either way in, the money stops the same way.
	typed_out = bool(typed_last_out)
	# True once the day is measured from the held-day confirmed time.
	used_confirmed = False

	shift_minutes = shift_end - shift_start
	if shift_minutes <= 0:
		v.held = True
		v.reasons.append(
			"Held: the shift has no length, so attendance cannot be measured as a "
			"percentage of it. Fix the shift before this day can be judged.")
		return v

	if half_day_leave:
		return _judge_other_half(
			v, shift_start, shift_end, first_in, last_out, punch_count, other_half_regularised,
			slabs, is_special_day and double_deduction_applies and special_day_multiplier > 1,
			special_day_multiplier, earns_marks, shift_hours_only, break_gaps,
			break_allowance_minutes, longest_break_minutes)

	# ── A genuine absence, versus a day nobody can measure ───────────────────
	# Three cases look alike from a distance and must not be treated alike.
	#
	#   No punches, marked absent. A real absence. 0% is a measurement here,
	#   the slab charges the full day, and a special day doubles it (WSD-04).
	#
	#   One punch (ATT-06). Somebody came in and the check-out is missing. 0%
	#   would be the absence of a measurement, not a measurement of absence,
	#   and feeding it to the slab would dock a day's pay for a missed button.
	#
	#   No punches at all, yet marked present. Somebody marked this by hand.
	#   Deducting would contradict the person who marked it; paying it in full
	#   would make a hand-marked day the cheapest way to skip one. Held, so a
	#   human decides.
	# ── Approved leave is not an absence, and not a mystery ─────────────────
	# Without this a leave day falls into the no-punch branch below and is
	# HELD - which reads as "nobody can say what happened" when in fact
	# somebody approved it. It would then sit waiting for a manager to confirm
	# a day that was never in doubt.
	if marked_on_leave:
		v.on_leave = True
		v.reasons.append(
			"Approved leave. No quarters, no marks; the day is funded by a "
			"leave credit in the monthly total.")
		return v

	if punch_count == 1:
		# ATT-06, as settled on 9 October 2026. A confirmation does NOT pay the
		# day in full - it supplies the missing time. Whoever confirms it says
		# when the employee actually left, and the day is then measured from
		# that like any other.
		#
		# That is the stricter reading and the right one. Paying in full would
		# make a forgotten punch better than an honest early departure, and
		# people learn rules like that.
		if confirmed_out is None:
			v.held = True
			v.reasons.append(
				"Held: only one punch, so there is no way to tell when the "
				"employee left. Neither paid nor deducted until somebody "
				"confirms the time.")
			return v
		last_out = confirmed_out
		typed_out = used_confirmed = True
		punch_count = 2
		v.reasons.append(
			"Check-out missing and confirmed afterwards as {0}. "
			"The day is measured from that time, not paid in full."
			.format(_clock(confirmed_out)))

	if punch_count >= 3 and punch_count % 2 == 1:
		# ALV-351, Surbhi, 17 Nov 2026. Three or five punches means one is
		# missing, exactly as one punch does: punches come in pairs, and the
		# last one has no partner. DTC's own software pairs them the same way.
		# Counting first to last would pay a day whose real end nobody knows.
		#
		# The confirmation is the same one a one-punch day takes: it supplies
		# the time the employee left. The count stays odd, so no break is
		# measured - which punch is missing is still unknown.
		if confirmed_out is None:
			v.held = True
			v.reasons.append(
				"Held: {0} punches, an odd number, so one is missing and there is "
				"no way to tell when the employee left. Neither paid nor deducted "
				"until somebody confirms the time.".format(punch_count))
			return v
		last_out = confirmed_out
		typed_out = used_confirmed = True
		v.reasons.append(
			"A punch is missing; check-out confirmed afterwards as {0}. "
			"The day is measured from the first punch to that time."
			.format(_clock(confirmed_out)))

	late = ""
	if first_in is None or last_out is None:
		if marked_absent:
			percent = 0.0
			v.absent = True
			v.reasons.append("Marked absent with no punches: 0% of the shift.")
		else:
			v.held = True
			v.reasons.append(
				"Held: no punches at all, yet the day is not marked absent. "
				"Somebody marked this day by hand and only they can say what it "
				"should pay.")
			return v
	else:
		# ── GBL-04: the two infractions ──────────────────────────────────────
		v.late_arrival = first_in > shift_start + grace_minutes
		v.early_departure = last_out < shift_end
		# ALV-326: what the arrival itself costs, where the rule set says.
		late = late_charge(first_in - shift_start, grace_minutes, late_quarter_after_minutes)
		if late == "red":
			v.reasons.append(
				"Arrived {0:.0f} minutes after shift start, past the {1} minute grace "
				"and within {2}: 1 red.".format(
					first_in - shift_start, grace_minutes, late_quarter_after_minutes))
		elif late == "quarter":
			v.reasons.append(
				"Arrived {0:.0f} minutes after shift start, more than {1}: at least a "
				"quarter of a day. Being late adds no red of its own.".format(
					first_in - shift_start, late_quarter_after_minutes))
		elif v.late_arrival:
			v.reasons.append(
				"Arrived {0:.0f} minutes after shift start, past the {1} minute grace."
				.format(first_in - shift_start, grace_minutes))

		# ── ATT-01: the employee's own gross shift is the denominator ────────
		# ALV-326: with shift hours only, an arrival within grace counts from
		# the shift start.
		counted_from = shift_start if (shift_hours_only and not v.late_arrival) else first_in
		percent = _worked_percent(counted_from, last_out, shift_start, shift_end,
		                          shift_minutes, shift_hours_only, break_gaps,
		                          punch_count % 2 == 1, break_allowance_minutes, v.reasons,
		                          longest_break_minutes)
		if v.early_departure:
			v.reasons.append(
				"Left {0:.0f} minutes before shift end.".format(shift_end - last_out))

	v.attendance_percent = percent

	# ── ATT-03: the slab ─────────────────────────────────────────────────────
	row = find_slab(slabs, percent)
	if row is None:
		# The controller refuses to save a table with a hole, so this means the
		# rule set was written round it - by a fixture, a patch or a direct
		# database edit. Holding is the only safe answer: paying the day in
		# full is a silent gift and deducting it is a silent theft.
		v.held = True
		v.reasons.append(
			"Held: no slab row covers {0:.1f}%. The rule set has a gap and cannot "
			"judge this day.".format(percent))
		return v

	slab_quarters = int(row.quarters_off or 0)
	band_quarters = slab_quarters      # before any doubling (ALV-752)
	slab_red = bool(row.raises_red)
	v.reasons.append(
		"Slab {0}-{1}%: {2} quarter(s) off{3}."
		.format(row.percent_from, row.percent_to, slab_quarters,
		        ", 1 red" if slab_red else ", no red"))

	# ── WSD-01/02: the special day multiplier, on slab quarters only ─────────
	if is_special_day and double_deduction_applies and special_day_multiplier > 1:
		doubled = slab_quarters * special_day_multiplier
		if doubled != slab_quarters:
			v.reasons.append(
				"Special day: {0} quarter(s) multiplied by {1} to {2}. Reds are not "
				"multiplied.".format(slab_quarters, special_day_multiplier, doubled))
		slab_quarters = doubled
		v.doubled = True
	elif is_special_day and not double_deduction_applies:
		v.reasons.append(
			"Special day, but this employee takes the single deduction, so the "
			"quarters are not multiplied.")
	# ── DTC 2026-11-11: the arrival charge meets the band ────────────────────────
	# The late quarter is never doubled, like the ATT-04 quarter: it charges the
	# act of arriving, not minutes missed. Doubled band quarters can still exceed it.
	v.slab_quarters, v.reds = charge_for(late, slab_quarters, slab_red)
	if v.doubled:
		# ALV-752: what the doubling added, measured AFTER the arrival charge met the band. A
		# late quarter can lift a 0-quarter band to 1 with or without the doubling, and that
		# quarter is not the doubling's.
		v.doubled_quarters = v.slab_quarters - charge_for(late, band_quarters, slab_red)[0]
	if v.slab_quarters != slab_quarters:
		v.reasons.append(
			"More than {0} minutes late: 1 quarter, as the band charged less."
			.format(late_quarter_after_minutes))
	# Security review M2: the words must never show a red that was not charged.
	if late == "quarter" and slab_red and not int(row.quarters_off or 0):
		v.reasons.append("No red: the late quarter replaces the band's red.")
	elif late == "quarter" and slab_red and earns_marks:
		v.reasons.append(
			"1 red: it is for the missing time the slab charged for, not for arriving late.")
	elif late == "red" and slab_red and not (
			v.early_departure and not int(row.quarters_off or 0)):
		# (Late, early and a no-quarter band is the two-red rule, below.)
		v.reasons.append("The band's red and the late red are the same red: 1 red.")

	# ── ATT-03 + the 8 Oct ruling: how many reds ─────────────────────────────
	# The first red comes from the band or the late arrival (one red, not two).
	# The second needs both infractions AND no slab quarter - a quarter already
	# charges the missing minutes, so a second red for the same minutes is the
	# double penalty GBL-09 forbids. The comparison is against the slab
	# quarters BEFORE doubling, because doubling changes the size of a
	# deduction, not whether one happened. Kept as it was (DTC, 2026-11-11).
	# A day charged the ALV-326 late quarter never gets a second red here. It keeps
	# the band's one red only where the band took quarters (ALV-815, charge_for).
	if slab_red and v.late_arrival and v.early_departure and late != "quarter":
		if int(row.quarters_off or 0) == 0:
			v.reds = 2
			v.reasons.append(
				"Two reds: late in and early out, and the band deducted no quarters, "
				"so neither infraction has been charged for yet.")
		else:
			v.reasons.append(
				"One red, not two: late in and early out, but the band already "
				"deducted {0} quarter(s) for the missing time. Charging a second red "
				"for the same minutes would be a double penalty."
				.format(int(row.quarters_off or 0)))

	# ── ATT-04: the late window ──────────────────────────────────────────────
	# A separate dimension from the slab (GBL-09), so it stacks on the quarters
	# and suppresses no red. Never multiplied on a special day.
	if first_in is not None and late_window_flagged and _window_applies(
			late_window_from, late_window_to, shift_start, grace_minutes):
		if late_window_from <= first_in <= late_window_to:
			v.late_window_hit = True
			v.extra_quarters = int(late_window_extra_quarters or 0)
			v.reasons.append(
				"Late window: checked in inside the window, so {0} extra quarter(s). "
				"This charges the window of arrival, not the minutes missed, so it "
				"stands alongside the slab and is never doubled."
				.format(v.extra_quarters))

	# ── Contract staff carry no marks ────────────────────────────────────────
	# Settled 9 October 2026: pantry, driver, housekeeping and the like lose
	# quarters for time missed exactly as anyone else does - half days and
	# quarters apply - but they neither lose reds nor earn greens. Their grace
	# period is longer too, and that arrives as `grace_minutes`, so by this
	# point lateness has already been judged on their own terms.
	if not earns_marks:
		if v.reds:
			v.reasons.append(
				"No red: this category carries no marks. The quarters above still "
				"charge the time that was missed.")
		v.reds = 0
		return v

	# ── GRN-02/03: greens ────────────────────────────────────────────────────
	# Nobody earns a green on a day they did not turn up for.
	if first_in is None or last_out is None:
		return v

	# ── ALV-823: a time a person entered may count like a punch ──────────────
	# Only where the company ticked it. From here on only greens and overtime
	# are decided, so clearing the two typed flags is the whole rule.
	refused = False
	if typed_times_count and (typed_first_in or typed_out):
		refused = used_confirmed and not confirmed_out_can_earn
		came, left = typed_first_in, typed_out and not refused
		typed_first_in, typed_out = False, refused
		if came and left:
			v.reasons.append(
				"The arrival and leaving times were entered by a person, not "
				"punched. They count like punches.")
		elif came or left:
			v.reasons.append(
				"The {0} time was entered by a person, not punched. It counts "
				"like a punch.".format("arrival" if came else "leaving"))
		if refused:
			v.reasons.append(
				"No night green and no overtime from the confirmed leaving time "
				"{0}: it is outside the shift's punch window. If it is a typing "
				"mistake, HR should correct Confirmed Out Time."
				.format(_clock(last_out)))

	if morning_green_eligible and first_in <= shift_start - MORNING_GREEN_EARLY_MINUTES:
		if typed_first_in:
			# ALV-492. The same rule as the night green below, which this block
			# never had: only a real punch supports a payment. Before 2026-12 the
			# morning green had NO typed-time guard of any kind, so a typed early
			# IN paid a green even by the held-day route that the night green has
			# always refused. Reported as missing money, not as a silent nothing,
			# so HR can see why the green is absent.
			v.reasons.append(
				"No morning green: the arrival time was typed by a person, not punched.")
		else:
			v.greens += 1
			v.reasons.append(
				"Morning green: in {0:.0f} minutes early.".format(shift_start - first_in))

	# ── 091: overtime, from the last real punch ──────────────────────────────
	# After the marks block on purpose: a category that earns no marks (Contract)
	# has already returned above, so it earns no overtime either.
	#
	# Worked out BEFORE the night green, because slice 094 lets a rule set say
	# the overtime replaces that green. Nothing is written to the verdict until
	# the green has been settled, so the reasons still read in clock order:
	# morning green, night green, overtime.
	overtime = 0
	if not typed_out and overtime_eligible:
		overtime = overtime_quarters_for(
			last_out, shift_end, overtime_bands, overtime_next_band_percent,
			overtime_band_basis, shift_minutes)

	if night_green_eligible and last_out >= shift_end + NIGHT_GREEN_LATE_MINUTES:
		if refused:
			pass   # said above, once
		elif typed_out:
			# 091 (Surbhi, 25 Nov 2026): a time a person typed pays neither the night
			# green nor overtime. Only a real punch supports a payment. ALV-823 lets a
			# company tick that off; then `typed_out` is already False here.
			v.reasons.append(
				"No night green: the leaving time was confirmed by a person, not punched.")
		elif overtime and overtime_replaces_night_green:
			# 094 (Surbhi, 29 Nov 2026): the company may pay the overtime INSTEAD of
			# the night green. The morning green is a different end of the day and is
			# never touched by this.
			v.reasons.append(
				"No night green: this company pays the overtime instead of it, and "
				"this day earned {0} quarter(s).".format(overtime))
		else:
			v.greens += 1
			v.reasons.append(
				"Night green: out {0:.0f} minutes late.".format(last_out - shift_end))

	v.overtime_quarters = overtime
	if overtime:
		v.reasons.append(
			"Overtime: last punch {0:02d}:{1:02d}, {2} quarter(s) of a day on top."
			.format(int(last_out) // 60 % 24, int(last_out) % 60, overtime))
	elif (not typed_out and not overtime_eligible and overtime_bands
	      and last_out >= shift_end + OVERTIME_AFTER_SHIFT_MINUTES):
		# Say it out loud. Without this line HR reads the missing money as a bug
		# in the engine rather than a tick nobody has set on the employee.
		#
		# ALV-516 added a SECOND cause: a dated Overtime Eligibility row saying
		# No, which beats the tick. The engine is handed one boolean and cannot
		# tell the two apart, so the sentence names both places to look rather
		# than pointing at the tick alone, as it did when the tick was the only
		# cause. "on this day" is the hint that the answer can now be dated.
		v.reasons.append(
			"No overtime: this employee is not marked eligible for overtime on "
			"this day. HR sets this in Overtime Eligibility, or on the Employee "
			"record for days no dated row covers.")

	return v
