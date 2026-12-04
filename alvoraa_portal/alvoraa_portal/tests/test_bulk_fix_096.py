"""Slice 096: a manager asks HR to fix a run of days, or the same days for several people.

The fixtures are 086's (a boss with direct reports on shift 09:00-18:00). Every refusal test has a control
beside it that proves the same act works for the person who may do it, so a green test cannot be a test of a
wrong door.
"""

import json
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, held_team, punch_fix
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests.test_held_team_086 import HeldTeamCase, setUpModule as _setup_086

REQUEST = "Attendance Request"
ATT = "Attendance"
FIX = "Marked Absent by Mistake"


def setUpModule():
	_setup_086()


class BulkCase(HeldTeamCase):
	"""One boss, reports A and B, an HR Manager (self.hr). Days are Absent unless a test says otherwise."""

	def setUp(self):
		super().setUp()
		# Absent days are the five days ending the day before `self.day` plus `self.day` itself.
		self.first = add_days(nowdate(), -9)
		self.last = add_days(nowdate(), -5)

	def staff(self, first, boss=None, login=True):
		"""An employee with a login of their own (so they can ask HR), reporting to `boss`."""
		emp = self.person(first, boss or self.boss)
		if login:
			user = self.h._login("own" + first.lower(), ("Employee",))
			frappe.db.set_value("Employee", emp, "user_id", user)
			return emp, user
		return emp, None

	def absent(self, employee, day):
		att = frappe.get_doc({"doctype": ATT, "employee": employee, "company": self.h.company,
		                      "attendance_date": day, "status": "Absent", "shift": hd.SHIFT})
		att.insert(ignore_permissions=True)
		att.submit()
		return att.name

	def absent_run(self, employee, first=None, last=None):
		d = first or self.first
		while d <= (last or self.last):
			self.absent(employee, d)
			d = str(frappe.utils.add_days(d, 1))

	def file(self, employee, first=None, last=None, reason=FIX, text="The reader was down", user=None, **kw):
		frappe.set_user(user or self.boss_email)
		try:
			return ac.raise_for_report(employee=employee, from_date=str(first or self.first),
			                           to_date=str(last or self.last), reason=reason, explanation=text, **kw)
		finally:
			frappe.set_user("Administrator")

	def count(self, employee=None):
		return frappe.db.count(REQUEST, {"employee": employee} if employee else {})


class TestQ13QueryIsPrivate(BulkCase):
	"""Surbhi, 4 Dec, Q13 option B: the employee's words go to HR as a ToDo, and the filing manager reads
	none of them, through the form load, REST or the timeline."""

	MARK = "MARKERQ13WORDS"

	def test_manager_reads_none_of_it(self):
		emp, login = self.staff("Ravi")
		self.absent_run(emp)
		req = self.file(emp)["name"]
		frappe.set_user(login)
		punch_fix.ask_hr(req, self.MARK + " this is not right")
		frappe.set_user("Administrator")
		# HR reads it (control).
		todos = frappe.get_all("ToDo", filters={"allocated_to": self.hr}, fields=["description"])
		self.assertTrue(any(self.MARK in t.description for t in todos))
		# The manager reads none of it: Desk list, REST get_list, the form load of the request, its timeline.
		frappe.set_user(self.boss_email)
		try:
			self.assertEqual(frappe.get_list("ToDo", fields=["name"], limit_page_length=0), [])
			from frappe.desk.form.load import getdoc
			getdoc(REQUEST, req)
			blob = json.dumps(frappe.response.get("docs") or [], default=str) + json.dumps(
				frappe.response.get("docinfo") or {}, default=str)
			self.assertNotIn(self.MARK, blob)
			from frappe.client import get as rest_get
			self.assertNotIn(self.MARK, json.dumps(rest_get(REQUEST, req), default=str))
			self.assertEqual(frappe.get_list("Notification Log", limit_page_length=0), [])
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Comment", {"reference_doctype": REQUEST, "reference_name": req,
		                                              "content": ["like", "%" + self.MARK + "%"]}), 0)
