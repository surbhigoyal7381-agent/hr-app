"""Slice alv-punchfix-simplify, test round 2: the edit refusal tried from every login, and the
take-back-and-resend path. Same fixtures as the QA module. Synthetic people only."""

import unittest

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import punch_fix
from alvoraa_portal.tests import test_punch_fix_087 as base
from alvoraa_portal.tests import test_punch_fix_simplify as _simp

REQUEST = "Attendance Request"


def setUpModule():
	base.setUpModule()


class Round2(base.PunchFixCase):
	short_day = _simp.SimplifyCase.short_day
	send_as_employee = _simp.SimplifyCase.send_as_employee

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def test_a_manager_cannot_change_the_time_the_employee_sent(self):
		self.held_three()
		name = self.send_as_employee("12:40")["name"]
		mgr = self.h._login("mgrr2", ())
		self.h._employee("Mgrr2", mgr)

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_missing_time = "12:50:00"
			doc.save(ignore_permissions=True)
		self.refused(lambda: self.as_user(mgr, edit), "cannot be changed here")
		self.assertEqual(str(frappe.db.get_value(REQUEST, name, "alvoraa_missing_time"))[:5], "12:40")

	def test_hr_cannot_add_a_set_aside_to_the_employees_waiting_request(self):
		att, names = self.held_three()
		name = self.send_as_employee("12:40")["name"]

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.alvoraa_set_aside = names[1]
			doc.save(ignore_permissions=True)
		self.refused(lambda: self.as_user(self.hr, edit), "cannot be changed here")
		self.assertFalse(frappe.db.get_value(REQUEST, name, "alvoraa_set_aside"))

	# KNOWN DEFECT (round 2, P2): the edit rule does not look at the day, so the employee can move a waiting
	# request to another marked day and skip SEC-7, SEC-8 and R1 for that day. Remove this line when fixed.
	@unittest.expectedFailure
	def test_the_employee_cannot_move_a_waiting_request_to_another_day(self):
		self.short_day()
		name = self.send_as_employee(["13:30", "17:30"])["name"]
		first_day, other = self.day, frappe.utils.add_days(self.day, -1)
		self.day = self.h.day = other
		self.short_day()  # the day before is marked and short too, so only the edit rule can stop the move
		self.day = self.h.day = first_day

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.from_date = doc.to_date = other
			doc.save()
		self.refused(lambda: self.as_user(self.emp_user, edit))
		self.assertEqual(str(frappe.db.get_value(REQUEST, name, "from_date")), str(first_day))

	def test_take_back_then_resend_meets_sec7_and_sec1_and_one_waiting_request_per_day(self):
		att, names = self.short_day()
		first = self.send_as_employee(["13:30", "17:30"])["name"]
		self.as_user(self.emp_user, lambda: ac.withdraw(first))
		# SEC-1: the employee still cannot set a scan aside on the new request
		self.refused(lambda: self.send_as_employee(["14:00", "17:00"], set_aside=[names[1]]), "cannot set a punch aside")
		# SEC-7: a time outside the shift (09:00-18:00) is refused on the new request
		self.refused(lambda: self.send_as_employee(["13:30", "21:30"]))
		# R1-style: still creates fine inside the shift (control; this is the resend)
		second = self.send_as_employee(["14:00", "17:00"])["name"]
		self.assertTrue(second)
		# one waiting request per day: a third is refused while the second waits
		self.refused(lambda: self.send_as_employee(["14:30", "16:30"]), "already have a request for this day")
