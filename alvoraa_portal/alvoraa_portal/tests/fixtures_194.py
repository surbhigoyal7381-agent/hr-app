"""Slice 194 (ALV-750): made-up people for the Absent without leave tests.

The site date is pinned to Wed 16 Dec 2026 (the spec's worked example): yesterday is Tue 15 Dec, the
window is 1 Nov to 15 Dec, Sunday 13 Dec is the weekly off. Every person, user and record here is invented
and rolled back with the test.

Records are made through the ORM (`insert`, `submit`) with validation on, as the normal flow makes them.
Two places bend, each because the normal flow would hide the thing being tested:
  * a Leave Application is made as Open and its status/docstatus set afterwards, because submitting a real
    one rewrites the Absent rows to On Leave and the test is about a leave on record while a row still
    says Absent;
  * a punch's `shift_start` and "set aside" mark are set afterwards, because no shift is assigned here.
"""

import datetime
from unittest import mock

import frappe
from frappe.utils import add_days

from alvoraa_portal.tests.utils import ensure_gender

SITE_DATE = "2026-12-16"
UP_TO = datetime.date(2026, 12, 15)
D = datetime.date


def day(n):
	"""n days before yesterday: day(0) is Tue 15 Dec, day(7) is Tue 8 Dec."""
	return UP_TO - datetime.timedelta(days=n)


def pin_today():
	return mock.patch("alvoraa_portal.absent_without_leave.today", return_value=SITE_DATE)


def _weekday_dates(year, weekday):
	d = D(year, 1, 1)
	while d.weekday() != weekday:
		d += datetime.timedelta(days=1)
	while d.year == year:
		yield d
		d += datetime.timedelta(days=7)


class Kit:
	"""One test's people. `tag` keeps names unique inside one rolled-back class."""

	def __init__(self, tag):
		self.tag = tag
		from alvoraa_goals.tests.utils import ensure_company

		# Not `frappe.db.get_value("Company", {}, "name")`: on an empty site (CI's) that is None.
		self.company = ensure_company()
		self.switch(self.company, True)   # the tile is off by default; these tests are about a company that has it on
		self.sunday = self._holiday_list("Sun", 6)
		self.monday = self._holiday_list("Mon", 0)

	@staticmethod
	def switch(company, on):
		from alvoraa_portal.absent_without_leave import SWITCH

		frappe.db.set_value("Company", company, SWITCH, 1 if on else 0)
		frappe.clear_document_cache("Company", company)

	def _holiday_list(self, label, weekday):
		name = "A194 %s %s" % (self.tag, label)
		if not frappe.db.exists("Holiday List", name):
			frappe.get_doc({
				"doctype": "Holiday List", "holiday_list_name": name,
				"from_date": "2026-01-01", "to_date": "2026-12-31",
				"holidays": [{"holiday_date": d, "description": label, "weekly_off": 1}
				             for d in _weekday_dates(2026, weekday)],
			}).insert(ignore_permissions=True)
		return name

	def user(self, local, roles=("Employee",)):
		email = "%s.%s.a194@example.com" % (self.tag.lower(), local)
		u = frappe.get_doc({"doctype": "User", "email": email, "first_name": self.tag + local,
		                    "send_welcome_email": 0}).insert(ignore_permissions=True)
		for r in roles:
			u.add_roles(r)
		return email

	def branch(self, name):
		name = "%s %s" % (self.tag, name)
		if not frappe.db.exists("Branch", name):
			frappe.get_doc({"doctype": "Branch", "branch": name}).insert(ignore_permissions=True)
		return name

	def employee(self, first, user=None, reports_to=None, branch=None, off=None, company=None, **extra):
		"""`off`: the holiday list the person is on (default Sunday off)."""
		company = company or self.company
		doc = {"doctype": "Employee", "first_name": self.tag + first, "last_name": "Test", "company": company,
		       "date_of_birth": "1970-01-01", "date_of_joining": "2020-01-01", "gender": ensure_gender(),
		       "status": "Active", "reports_to": reports_to, "branch": branch}
		doc.update(extra)
		if user:
			doc.update(user_id=user, create_user_permission=0)
		name = frappe.get_doc(doc).insert(ignore_permissions=True).name
		frappe.get_doc({
			"doctype": "Holiday List Assignment", "holiday_list": off or self.sunday,
			"applicable_for": "Employee", "assigned_to": name, "from_date": "2026-01-01",
		}).insert(ignore_permissions=True).submit()
		return name

	def mark(self, employee, when, status="Absent", submit=True, **extra):
		doc = frappe.get_doc({"doctype": "Attendance", "employee": employee, "attendance_date": when,
		                      "status": status, "company": self.company, **extra})
		doc.insert(ignore_permissions=True)
		if submit:
			doc.submit()
		return doc

	def absent(self, employee, offsets):
		"""Absent rows on day(n) for each n. Sundays are marked too, on purpose: the tile must skip them."""
		for n in offsets:
			self.mark(employee, day(n))

	def punch(self, employee, when_dt, shift_start=None, aside=False):
		doc = frappe.get_doc({"doctype": "Employee Checkin", "employee": employee,
		                      "time": when_dt, "log_type": "IN"}).insert(ignore_permissions=True)
		if shift_start:
			frappe.db.set_value("Employee Checkin", doc.name, "shift_start", shift_start)
		if aside:
			frappe.db.set_value("Employee Checkin", doc.name, "alvoraa_fix_aside_request", "SET-ASIDE-TEST")
		return doc

	def leave(self, employee, first, last, status="Open", docstatus=0):
		lt = "Leave Without Pay"
		doc = frappe.get_doc({"doctype": "Leave Application", "employee": employee, "leave_type": lt,
		                      "from_date": first, "to_date": last, "company": self.company,
		                      "posting_date": SITE_DATE, "status": "Open"})
		doc.flags.ignore_validate = True
		doc.flags.ignore_mandatory = True
		doc.insert(ignore_permissions=True)
		frappe.db.set_value("Leave Application", doc.name, {"status": status, "docstatus": docstatus})
		return doc.name


def names_of(answer, which):
	return [r["employee_name"] for r in answer[which]["rows"]]
