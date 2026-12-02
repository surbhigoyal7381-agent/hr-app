"""Who earns overtime, and between which dates.

Slice 094 shipped overtime eligibility as a tick on the Employee record. A tick
says what is true TODAY and loses what was true in October. That is the wrong
question for money: re-running October in December would pay October's overtime
on the strength of a tick somebody set in November, or withhold it because
somebody cleared one.

Surbhi, 2 December 2026: eligibility must be read AS OF THE MONTH BEING JUDGED.

So this follows the shape `Alvoraa Green Eligibility` already uses for exactly
the same problem, which is in turn Frappe HR's own shape for an attribute that
changes over time - Shift Assignment, Salary Structure Assignment: a dated row
per employee.

OVERLAPS ARE ALLOWED, AND THE LATEST START WINS. The same rule as the green
grants, for the same reason: a standing open-ended row per person, narrowed or
widened by a later row, is one edit rather than three. It is unambiguous
because two rows cannot share a start date - the record is named after the
employee and that date.

WHY THIS IS A SEPARATE TABLE FROM THE GREEN GRANT. Sharing the green row was
considered and rejected (ALV-516). One row is named after the employee and its
start date, so an overtime window with different dates needs a second row - and
that row would have to fill in `eligibility`, which is required and defaults to
"None". Because the latest start wins, saving an overtime row would silently
cancel that person's green marks.

Written by HR Manager (Surbhi, 2 December 2026). HR maintains who is eligible;
the overtime ladder itself stays System Manager only.

Rows are created in bulk through Data Import, or one at a time for an
individual. There is no tool screen, because Data Import already is one.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

# Open-ended periods are stored with a NULL to_date. Comparing against a date
# far in the future keeps the overlap test one expression instead of four cases.
FOREVER = "9999-12-31"

DOCTYPE = "Alvoraa Overtime Eligibility"


class AlvoraaOvertimeEligibility(Document):
	def validate(self):
		self._check_dates()
		self._warn_if_it_shadows_another()

	def _check_dates(self):
		if self.to_date and getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(
				_("This period ends on {0} but starts on {1}.")
				.format(self.to_date, self.from_date))

	def _warn_if_it_shadows_another(self):
		"""Not a refusal - a note, so nobody is surprised later.

		A row starting later than an existing one takes precedence over it for
		the days they share. That is the intended behaviour for narrowing or
		widening, and a mistake if somebody meant to replace the old row.
		"""
		mine_to = self.to_date or FOREVER
		for other in frappe.get_all(
				DOCTYPE,
				filters={"employee": self.employee, "name": ("!=", self.name or "")},
				fields=["name", "from_date", "to_date", "eligible"]):
			other_to = other.to_date or FOREVER
			overlaps = (getdate(self.from_date) <= getdate(other_to)
			            and getdate(other.from_date) <= getdate(mine_to))
			if not overlaps:
				continue
			if getdate(self.from_date) > getdate(other.from_date):
				frappe.msgprint(
					_("This overrides {0} ({1}) for the days they share, because it "
					  "starts later.")
					.format(frappe.bold(other.name), other.eligible),
					indicator="blue", alert=True)
			elif getdate(self.from_date) < getdate(other.from_date):
				frappe.msgprint(
					_("{0} ({1}) starts later than this one, so it will win on the "
					  "days they share.")
					.format(frappe.bold(other.name), other.eligible),
					indicator="orange", alert=True)


# NO `eligible_on()` AND NO `grant_window()` HERE, ON PURPOSE.
#
# `Alvoraa Green Eligibility` has both, and nothing in the product calls either
# one - only their own tests do (checked 2 December 2026). The engine never asks
# about a single day: `prepare()` loads the whole window once, because asking
# per day is a query per employee per day. And bulk granting is Data Import,
# which already exists and needs no code.
#
# So both were written here, then deleted: about seventy lines and one
# whitelisted endpoint that would have had to be kept working for ever. If you
# need a single-day answer, `_overtime_on()` in payroll_rules_apply.py is it.
