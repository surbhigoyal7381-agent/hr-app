"""ALV-490 release 2: the 12/24-hour switch (AC-27 to AC-29, AC-39), the manager's rows on the server side
(AC-41, AC-48, AC-50 to AC-52) and ALV-511 (a taken-back request hiding a newer one in the month list).
Synthetic people only."""

import json
from unittest.mock import patch

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import hr_api, held_team
from alvoraa_portal.tests import test_punch_fix_087 as base
from alvoraa_portal.tests import test_punch_fix_simplify as _simp

REQUEST = "Attendance Request"
KEY = hr_api.TIME_24H_KEY


def setUpModule():
	base.setUpModule()


class Release2(base.PunchFixCase):
	send_as_employee = _simp.SimplifyCase.send_as_employee
	as_emp = _simp.SimplifyCase.as_emp

	def setUp(self):
		super().setUp()
		self.addCleanup(lambda: (frappe.db.set_default(KEY, ""), frappe.db.commit()))
		frappe.db.set_default(KEY, "")

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	# ── US-11: the switch ───────────────────────────────────────────────
	def test_ac27_unset_means_twelve_hour_so_the_flag_is_false(self):
		self.assertIs(hr_api.get_available_features()["time_24h"], False)

	def test_ac28_an_hr_manager_switches_it_and_the_very_next_read_sees_it_with_no_cache_clear(self):
		self.as_user(self.hr, lambda: hr_api.set_org_setting(KEY, "1"))
		self.assertIs(hr_api.get_available_features()["time_24h"], True)
		self.as_user(self.hr, lambda: hr_api.set_org_setting(KEY, "0"))
		self.assertIs(hr_api.get_available_features()["time_24h"], False)

	def test_ac28_any_value_but_0_and_1_is_refused(self):
		for bad in ("2", "yes", "", "01", "1 "):
			self.refused(lambda b=bad: self.as_user(self.hr, lambda: hr_api.set_org_setting(KEY, b)))
		self.assertIs(hr_api.get_available_features()["time_24h"], False)

	def test_ac29_switching_changes_no_stored_time(self):
		self.held_three()
		def snap():
			return (frappe.db.sql("select count(*), coalesce(sum(crc32(time)),0) from `tabEmployee Checkin` where employee=%s", self.emp),
			        frappe.db.sql("select count(*) from `tabAttendance Request` where employee=%s", self.emp))
		before = snap()
		self.as_user(self.hr, lambda: hr_api.set_org_setting(KEY, "1"))
		self.assertEqual(snap(), before)

	def test_ac39_an_hr_user_an_employee_and_a_stores_hr_are_refused_and_the_refusal_is_logged(self):
		hr_user = self.h._login("hruser", ("HR User",))
		def attempt(user):
			self.refused(lambda: self.as_user(user, lambda: hr_api.set_org_setting(KEY, "1")))
		for user in (hr_user, self.emp_user):
			lines = base.security_lines_from_a_fresh_process(lambda u=user: attempt(u))
			self.assertTrue(any("SEC-18" in m for m in lines), lines)
		with patch("hrms.alvoraa_hr_core.access.permitted_branches", return_value=["One Store"]):
			lines = base.security_lines_from_a_fresh_process(lambda: attempt(self.hr))
		self.assertTrue(any("030-D4" in m for m in lines), lines)
		self.assertIs(hr_api.get_available_features()["time_24h"], False)
		self.assertTrue(self.as_user("Administrator", lambda: hr_api.set_org_setting(KEY, "1"))["ok"])

	# ── ALV-511: a taken-back request must not hide a newer one ─────────
	def test_alv511_the_month_list_shows_the_newest_request_not_the_taken_back_one(self):
		self.held_three()
		first = self.send_as_employee("12:40")["name"]
		self.as_emp(lambda: ac.withdraw(first))
		second = self.send_as_employee("12:50")["name"]
		days = self.as_emp(lambda: ac.month(int(self.day[:4]), int(self.day[5:7])))["days"]
		day = [d for d in days if d["date"] == self.day][0]
		self.assertEqual(day["request"]["name"], second)
		self.assertEqual(day["request"]["state"], "waiting")

	# ── PRIV-1: the page is told whether the monthly notice is on for the company ──
	def test_priv1_the_month_says_whether_the_notice_switch_is_on(self):
		from alvoraa_portal import register_notice
		company = frappe.db.get_value("Employee", self.emp, "company")
		was = frappe.db.get_value("Company", company, register_notice.NOTICE_SWITCH)
		self.addCleanup(lambda: frappe.db.set_value("Company", company, register_notice.NOTICE_SWITCH, was or 0, update_modified=False))
		def month_flag():
			return self.as_emp(lambda: ac.month(int(self.day[:4]), int(self.day[5:7])))["notice_on"]
		frappe.db.set_value("Company", company, register_notice.NOTICE_SWITCH, 0, update_modified=False)
		self.assertIs(month_flag(), False)
		frappe.db.set_value("Company", company, register_notice.NOTICE_SWITCH, 1, update_modified=False)
		self.assertIs(month_flag(), True)

	# ── ALV-513: a setting changes only on a POST ──
	def test_alv513_set_org_setting_refuses_a_get_and_takes_a_post(self):
		from frappe.handler import is_valid_http_method
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[hr_api.set_org_setting], ["POST"])
		request = getattr(frappe.local, "request", None)
		class _Req:
			method = "GET"
		frappe.local.request = _Req()
		try:
			with self.assertRaises(frappe.PermissionError):
				is_valid_http_method(hr_api.set_org_setting)
			_Req.method = "POST"
			is_valid_http_method(hr_api.set_org_setting)   # control: a POST passes
		finally:
			if request is None:
				del frappe.local.request
			else:
				frappe.local.request = request
