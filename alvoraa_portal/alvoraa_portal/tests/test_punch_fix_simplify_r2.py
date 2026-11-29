"""Slice alv-punchfix-simplify, test round 2: the edit refusal tried from every login, and the
take-back-and-resend path. Same fixtures as the QA module. Synthetic people only."""

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import punch_fix
from alvoraa_portal.tests import test_punch_fix_simplify_qa as _qa

REQUEST = "Attendance Request"


def setUpModule():
	_qa.setUpModule()


class Round2(_qa.QACase):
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

	def test_the_employee_cannot_move_a_waiting_request_to_another_day(self):
		self.short_day()
		name = self.send_as_employee(["13:30", "17:30"])["name"]
		other = frappe.utils.add_days(self.day, -1)

		def edit():
			doc = frappe.get_doc(REQUEST, name)
			doc.from_date = doc.to_date = other
			doc.save()
		self.as_user(self.emp_user, edit)
		# Reached here without a refusal: the day moved. Fail loudly if so.
		self.assertEqual(str(frappe.db.get_value(REQUEST, name, "from_date")), str(self.day))

	def test_take_back_then_resend_meets_sec7_sec8_sec1_and_the_limit(self):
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
		# SEC-8: a third two-time request while the second waits is refused
		self.refused(lambda: self.send_as_employee(["14:30", "16:30"]), "Two times were already sent")

	def test_a_resent_request_counts_toward_the_monthly_limit(self):
		self.short_day()
		self.h.set_switch(1, limit=1)
		first = self.send_as_employee(["13:30", "17:30"])["name"]
		self.as_user(self.emp_user, lambda: ac.withdraw(first))
		self.send_as_employee(["14:00", "17:00"])
		self.refused(self.ordinary_request_on_another_day, "You have used your 1 requests")
