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

import hrms.alvoraa_hr_core.access as access

# Open-ended periods are stored with a NULL to_date. Comparing against a date
# far in the future keeps the overlap test one expression instead of four cases.
FOREVER = "9999-12-31"

DOCTYPE = "Alvoraa Overtime Eligibility"


class AlvoraaOvertimeEligibility(Document):
	def validate(self):
		self._check_dates()
		self._refuse_my_own_row()
		self._refuse_another_companys_employee()
		self._refuse_a_second_row_on_the_same_day()
		self._warn_if_it_shadows_another()

	def _check_dates(self):
		if self.to_date and getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(
				_("This period ends on {0} but starts on {1}.")
				.format(self.to_date, self.from_date))

	def _refuse_my_own_row(self):
		"""Nobody grants themselves overtime. No role is exempt (ALV-516).

		THIS IS NOT NEW CAUTION - it is the guard this row replaced. The thing
		this table supersedes is a field on Employee, and that field sits at
		permlevel 2 through `rule_set_fields()`, so `refuse_own_locked_change`
		already refused an HR person ticking it on their own record (ALV-266
		rule R4). Without this line the new table would be an unguarded route
		to the same money, which is exactly the shape `attendance_doors` exists
		to close: a person who looks after attendance must not be able to pay
		themselves.

		Found by the architect review of this commit, not by the first draft.
		"""
		access.refuse_own_decision(self.employee, DOCTYPE, self.name,
		                           "overtime_eligibility.save")

	def _refuse_another_companys_employee(self):
		"""An HR Manager scoped to one company may not pay another's staff.

		Frappe's own Company User Permission does NOT stop this on create.
		`check_permission("create")` runs before the links are filled, so
		`company` is still empty when the user-permission test looks at it, and
		an empty link field is skipped unless `apply_strict_user_permissions` is
		on - which it is not. Proven on a test site by the security review of
		this commit: a company-A HR Manager inserted a row for a company-B
		employee, changed their pay, and could not then read the row back.

		So the company is read from the EMPLOYEE, not from `self.company`,
		which is a fetched field and may not be filled yet at this point.

		IT ONLY BITES WHERE THE TENANT ACTUALLY SCOPES BY COMPANY. An empty
		list means this user is not set up for company scoping at all - an HR
		person with no Company permission and no Employee record of their own -
		and refusing every save for them would be a live-tenant regression this
		could not be tested against. `Alvoraa Green Eligibility` has the same
		hole and is deliberately left alone: fixing it there is a change to a
		live money path and belongs in its own slice.
		"""
		mine = frappe.db.get_value("Employee", self.employee, "company")
		allowed = access.permitted_companies()
		if mine and allowed and mine not in allowed:
			frappe.throw(
				_("{0} belongs to {1}, which you do not look after.")
				.format(self.employee, mine), frappe.PermissionError)

	def _refuse_a_second_row_on_the_same_day(self):
		"""One decision per employee per start date.

		The whole latest-start-wins rule rests on this, and the record name
		alone does NOT enforce it. Naming runs only at insert, so editing
		`from_date` on a saved row leaves it under its old name and frees the
		new date for a second row. Two rows then share a start date,
		`_latest_window_value` breaks the tie with a strict `>`, and which one
		pays is whatever order the database happened to return - undefined pay
		on a money table.
		"""
		clash = frappe.db.exists(DOCTYPE, {
			"employee": self.employee, "from_date": self.from_date,
			"name": ("!=", self.name or "")})
		if clash:
			frappe.throw(
				_("{0} already decides this employee's overtime from {1}. "
				  "Change that row, or start this one on a different day - two "
				  "rows starting on the same day have no order, so neither "
				  "could be said to win.").format(frappe.bold(clash), self.from_date),
				title=_("One decision per start date"))

	def _warn_if_it_shadows_another(self):
		"""Not a refusal - a note, so nobody is surprised later.

		A row starting later than an existing one takes precedence over it for
		the days they share. That is the intended behaviour for narrowing or
		widening, and a mistake if somebody meant to replace the old row.

		It only has to cover unequal start dates. The equal case - the one
		genuinely ambiguous overlap - is refused outright above, which is why
		the comparison below has no third branch.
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


def eligibility_query_conditions(user=None):
	"""Row filter for these records in Desk, the API and reports.

	Company only - this table has no branch field. Values are escaped rather
	than bound because `permission_query_conditions` must hand back a finished
	string, exactly as `data_review._scope_sql` does.

	An empty list returns no restriction, not `1=0`. See
	`_refuse_another_companys_employee` for why: it means the user is not set up
	for company scoping, and blinding them would be a regression nobody could
	test against a live tenant. Everyone who can read this table at all already
	holds an HR role, because that is all the DocPerm rows allow.
	"""
	companies = access.permitted_companies(user)
	if not companies:
		return ""
	names = ", ".join(frappe.db.escape(c) for c in companies)
	# An IN list never matches NULL, so a row whose employee has no company is
	# invisible to a scoped user. That is the safe direction and the same line
	# `data_review` draws.
	return "`tab{0}`.company in ({1})".format(DOCTYPE, names)


def eligibility_has_permission(doc, user=None, ptype=None):
	"""The same rule for one record opened by name or through the API - READS.

	**The third parameter must be called `ptype`.** Frappe calls this with
	`ptype=` and silently drops any keyword the function does not declare, so
	under any other name it is always None and every operation looks like a
	read. That mistake once made a read-scope test apply to writes too and
	broke a save the controller was happy with (see
	`data_review.item_has_permission`).

	Writes are judged in `validate` instead, where the employee's company can
	be read. Doing it here would not work: at create time Frappe has not filled
	the fetched `company` yet.
	"""
	if ptype not in (None, "read", "report", "select"):
		return True                      # not ours to judge - see the docstring
	companies = access.permitted_companies(user)
	if not companies:
		return True
	mine = doc.get("company") or frappe.db.get_value(
		"Employee", doc.get("employee"), "company")
	return not mine or mine in companies
