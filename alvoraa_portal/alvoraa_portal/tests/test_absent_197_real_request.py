"""Slice 197 (ALV-756): Mark left as a REAL web request, on a person with a live session.

Pays the debt in 06-security-review.md section 6: SEC-6 (c), SEC-7 and the session part of SEC-8 had no lasting
test, because the sign-out only happens, and only commits, when the person is signed in and the call comes
through the web handler. Here HR signs in with a password, the person signs in with a password, and HR presses
Mark left through Frappe's own web app (werkzeug test client, same process, so the site date can be pinned).

This test COMMITS (a web request runs on its own connection and cannot see uncommitted rows), so it deletes
everything it made in `addCleanup`, and puts the company switch back."""

import json
from unittest import mock

import frappe
from frappe.utils.password import update_password
from werkzeug.test import Client
from werkzeug.wrappers import Response

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal.tests.fixtures_194 import pin_today
from alvoraa_portal.tests.fixtures_197 import LAST_WORKED, Base197

PWD = "Rq7!realRequest-197x"   # made up, only ever on a throwaway test user
CALL = "/api/method/alvoraa_portal.absent_without_leave.mark_left_from_absent_list"


class RealRequest197(Base197):
	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.was_on = frappe.db.get_value("Company", self.kit.company, aw.SWITCH)
		self.addCleanup(self.clean)
		# a role of our own so the 089 cap on HR Managers cannot empty the confirmer list
		import hrms.alvoraa_org_structure.settings as org
		if not frappe.db.exists("Role", "S197 Confirmer"):
			frappe.get_doc({"doctype": "Role", "role_name": "S197 Confirmer"}).insert(ignore_permissions=True)
		frappe.get_doc("User", self.conf_user).add_roles("S197 Confirmer")
		p = mock.patch.object(org, "confirm_role", return_value="S197 Confirmer")
		p.start()
		self.addCleanup(p.stop)

	def clean(self):
		"""Delete what this test committed. Table by table: the people are made up and nothing else points at them."""
		frappe.set_user("Administrator")
		frappe.db.rollback()
		emps = frappe.get_all("Employee", filters={"first_name": ["like", self.kit.tag + "%"]}, pluck="name")
		users = frappe.get_all("User", filters={"email": ["like", self.kit.tag.lower() + ".%.a194@example.com"]}, pluck="name")
		for dt, f in (("Attendance", "employee"), ("Holiday List Assignment", "assigned_to"),
		              ("Employee Checkin", "employee")):
			frappe.db.delete(dt, {f: ["in", emps or [""]]})
		frappe.db.delete("Comment", {"reference_doctype": "Employee", "reference_name": ["in", emps or [""]]})
		frappe.db.delete("Version", {"ref_doctype": "Employee", "docname": ["in", emps or [""]]})
		frappe.db.delete("Employee", {"name": ["in", emps or [""]]})
		for dt, f in (("User Permission", "user"), ("Has Role", "parent"), ("Sessions", "user"),
		              ("Notification Log", "for_user"), ("ToDo", "allocated_to")):
			frappe.db.delete(dt, {f: ["in", users or [""]]})
		frappe.db.delete("__Auth", {"doctype": "User", "name": ["in", users or [""]]})
		frappe.db.delete("User", {"name": ["in", users or [""]]})
		frappe.db.delete("Holiday List", {"holiday_list_name": ["like", "A194 %s %%" % self.kit.tag]})
		frappe.db.set_value("Company", self.kit.company, aw.SWITCH, self.was_on or 0)
		frappe.db.commit()
		frappe.clear_document_cache("Company", self.kit.company)

	# -- a real web request ------------------------------------------------------------------------------
	def back_in_process(self):
		"""The web app destroys `frappe.local` when it ends a request; give the test its connection back."""
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")

	def send(self, client, path, data, csrf=None, pinned=True):
		from frappe.app import application
		headers = {"X-Frappe-Site-Name": self.site}
		if csrf:
			headers["X-Frappe-CSRF-Token"] = csrf
		c = client or Client(application, Response)
		with pin_today() if pinned else mock.MagicMock():
			r = c.post(path, data=data, headers=headers)
		body = r.get_data(as_text=True)
		self.back_in_process()
		return c, r, body

	def sign_in(self, user):
		c, r, body = self.send(None, "/api/method/login", {"usr": user, "pwd": PWD})
		self.assertEqual(r.status_code, 200, body)
		rows = frappe.db.sql("select sessiondata from tabSessions where user=%s", user)
		self.assertTrue(rows, "control: a live session row exists for %s after the login" % user)
		return c, json.loads(rows[0][0]).get("csrf_token")

	def sessions(self, user):
		return frappe.db.sql("select count(*) from tabSessions where user=%s", user)[0][0]

	def make_people(self):
		p = self.listed("Anil")
		login = frappe.db.get_value("Employee", p, "user_id")
		for u in (self.conf_user, login):
			update_password(u, PWD)
			# staff on a starting password are locked out of every call; a real person has chosen their own
			frappe.db.set_value("User", u, "last_password_reset_date", frappe.utils.today())
		frappe.db.commit()
		return p, login

	def press(self, hr_client, csrf, emp):
		return self.send(hr_client, CALL, {"employee": emp, "last_working_day": LAST_WORKED, "confirmed": 1}, csrf)

	# SEC-6 (c), SEC-8 session part, SEC-7 (second press), all through the web handler
	def test_sec6c_sec7_sec8_real_request_with_live_session(self):
		p, login = self.make_people()
		hr, csrf = self.sign_in(self.conf_user)
		self.sign_in(login)
		self.assertEqual(self.sessions(login), 1, "control: the person is signed in")

		_c, r, body = self.press(hr, csrf, p)

		self.assertEqual(r.status_code, 200, body)
		s = self.status(p)
		self.assertEqual((s.status, str(s.relieving_date)), ("Left", LAST_WORKED))
		self.assertEqual(len(self.notes(p)), 1, "the note is there")
		self.assertEqual(frappe.db.get_value("User", login, "enabled"), 0, "SEC-8: ERPNext switched the login off")
		self.assertEqual(self.sessions(login), 0, "SEC-8: the person's live session is gone")

		# SEC-7: the same press again does nothing a second time
		_c, r2, body2 = self.press(hr, csrf, p)
		self.assertEqual(r2.status_code, 403, body2)
		self.assertEqual(len(self.notes(p)), 1, "SEC-7: still one note")
		self.assertEqual(self.status(p).status, "Left")

	def test_sec6c_a_later_hook_fails_after_the_sign_out_note_and_left_both_stay(self):
		from erpnext.setup.doctype.employee.employee import Employee

		p, login = self.make_people()
		hr, csrf = self.sign_in(self.conf_user)
		self.sign_in(login)

		# `reset_employee_emails_cache` is the step after the sign-out in Employee.on_update
		with mock.patch.object(Employee, "reset_employee_emails_cache", side_effect=RuntimeError("late hook")):
			_c, r, body = self.press(hr, csrf, p)

		self.assertEqual(r.status_code, 500, body)
		self.assertEqual(self.sessions(login), 0, "control: the sign-out ran, so it committed")
		s = self.status(p)
		self.assertEqual((s.status, str(s.relieving_date)), ("Left", LAST_WORKED), "Left was kept by that commit")
		self.assertEqual(len(self.notes(p)), 1, "SEC-6 (c): the note was kept with it, never Left without a note")

	# SEC-7: two HR people press at the same moment. The sequential repeat above is stopped by the list check
	# (a Left person is off the list), so it cannot prove the row lock; only a true race reaches "already marked".
	def test_sec7_two_hr_people_at_once_one_left_one_note(self):
		import threading
		from frappe.app import application

		p, login = self.make_people()
		second_user, _second = self.hr("second")
		frappe.get_doc("User", second_user).add_roles("S197 Confirmer")
		update_password(second_user, PWD)
		frappe.db.set_value("User", second_user, "last_password_reset_date", frappe.utils.today())
		frappe.db.commit()
		hr1, csrf1 = self.sign_in(self.conf_user)
		hr2, csrf2 = self.sign_in(second_user)
		self.sign_in(login)

		go, out = threading.Barrier(2), {}

		def press(key, client, csrf):
			go.wait(timeout=30)
			r = client.post(CALL, data={"employee": p, "last_working_day": LAST_WORKED, "confirmed": 1},
			                headers={"X-Frappe-Site-Name": self.site, "X-Frappe-CSRF-Token": csrf})
			out[key] = (r.status_code, r.get_data(as_text=True))

		with pin_today():
			threads = [threading.Thread(target=press, args=a) for a in (("a", hr1, csrf1), ("b", hr2, csrf2))]
			for t in threads:
				t.start()
			for t in threads:
				t.join(timeout=120)
		self.back_in_process()

		codes = sorted(c for c, _ in out.values())
		self.assertEqual(codes, [200, 403], out)
		self.assertTrue(any("already marked as left" in b for c, b in out.values() if c == 403), out)
		self.assertEqual(len(self.notes(p)), 1, "SEC-7: one Left, one note")
		self.assertEqual(self.status(p).status, "Left")
