"""ALV-490 release 2, QA: who may file what, on the manager's month door (`raise_for_report`).

Each refusal has a control beside it: the same call, from the person who may make it, works. Synthetic people only.
Fixtures come from the 086 suite (a boss with two direct reports, a held day each).
"""

import frappe
from frappe.utils import add_days

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import hr_api, punch_fix
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests.test_held_team_086 import HeldTeamCase, REQUEST, ATT, CHECKIN, NOT_YOURS  # noqa: F401
from alvoraa_portal.tests.test_punch_fix_087 import security_lines_from_a_fresh_process


def setUpModule():
	hd.setUpModule()
	punch_fix.after_migrate()
	frappe.clear_cache()


class ManagerMonthDoor(HeldTeamCase):
	def call(self, user, **kw):
		frappe.set_user(user)
		try:
			return ac.raise_for_report(**kw)
		finally:
			frappe.set_user("Administrator")

	def body(self, employee, time="18:30", log="OUT"):
		"""What the manager's panel sends (AC-49): the five keys, and nothing about a second time."""
		return dict(employee=employee, from_date=self.day, missing_time=time, missing_log=log,
		            explanation="He forgot to scan out")

	def count(self, employee):
		return frappe.db.count(REQUEST, {"employee": employee})

	def test_ac49_a_manager_sends_for_a_direct_report_and_the_request_is_what_was_sent(self):
		self.hold(self.a)
		out = self.call(self.boss_email, **self.body(self.a))
		doc = frappe.get_doc(REQUEST, out["name"])
		self.assertEqual((doc.employee, doc.docstatus, doc.alvoraa_review_status), (self.a, 0, "Waiting"))
		self.assertEqual((str(doc.alvoraa_missing_time)[:5], doc.alvoraa_missing_log), ("18:30", "OUT"))
		self.assertEqual(doc.get(punch_fix.SECOND) or None, None)
		self.assertIn("Raised by", doc.explanation)

	def test_priv1_each_held_row_says_whether_the_company_notice_switch_is_on(self):
		"""The manager's list draws the "printed on the monthly notice" line only for a row with notice_on true."""
		from alvoraa_portal import held_team, register_notice
		self.hold(self.a)
		was = frappe.db.get_value("Company", self.h.company, register_notice.NOTICE_SWITCH)
		self.addCleanup(lambda: frappe.db.set_value("Company", self.h.company, register_notice.NOTICE_SWITCH, was or 0, update_modified=False))
		def flags():
			frappe.set_user(self.boss_email)
			try:
				rows = held_team.held_days()["rows"]
			finally:
				frappe.set_user("Administrator")
			return [r["notice_on"] for r in rows if r["employee"] == self.a]
		frappe.db.set_value("Company", self.h.company, register_notice.NOTICE_SWITCH, 0, update_modified=False)
		self.assertEqual(flags(), [False])
		frappe.db.set_value("Company", self.h.company, register_notice.NOTICE_SWITCH, 1, update_modified=False)
		self.assertEqual(flags(), [True])

	def test_sec1_a_manager_cannot_send_for_somebody_two_levels_down(self):
		deep = self.person("Deep", boss=self.a)
		self.hold(deep)
		text = self.refused(lambda: self.call(self.boss_email, **self.body(deep)), "does not report directly")
		self.assertEqual(self.count(deep), 0, text)
		# control: that person's own manager may
		self.hold(self.a)
		self.assertTrue(self.call(self.boss_email, **self.body(self.a))["name"])

	def test_sec1_another_manager_and_a_stranger_cannot_send_for_this_team(self):
		self.hold(self.a)
		other_user = self.h._login("boss2", ("Employee",))
		self.h._employee("Boss2", other_user)
		self.refused(lambda: self.call(other_user, **self.body(self.a)), "You can only open the attendance of people who report to you.")
		stranger = self.h._login("nobody", ("Employee",))
		self.refused(lambda: self.call(stranger, **self.body(self.a)), "Your user is not linked to an employee record, so there is nobody you can open.")
		self.assertEqual(self.count(self.a), 0)

	def test_sec1_an_employee_cannot_send_for_a_colleague_and_the_ordinary_endpoint_takes_no_name(self):
		self.hold(self.b)
		login = self.h._login("rep", ("Employee",))
		doc = frappe.get_doc("Employee", self.a)
		doc.user_id, doc.create_user_permission = login, 0
		doc.save(ignore_permissions=True)
		self.refused(lambda: self.call(login, **self.body(self.b)), "You can only open the attendance of people who report to you.")
		self.assertEqual(self.count(self.b), 0)
		import inspect
		self.assertNotIn("employee", inspect.signature(ac.raise_correction).parameters)

	def test_hr_filing_for_somebody_outside_their_own_line_is_refused_too(self):
		self.hold(self.a)
		self.refused(lambda: self.call(self.hr, **self.body(self.a)), "does not report directly")
		self.assertEqual(self.count(self.a), 0)

	def test_db_a_manager_cannot_file_two_times_for_a_direct_report(self):
		"""D-B. A held day (one scan), so the 'ordinary day' refusal is not the one that fires; the manager really
		is this person's manager (control: test_ac49), so the refusal is the D-B one."""
		self.hold(self.a)
		frappe.set_user(self.boss_email)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.a, "from_date": self.day, "to_date": self.day,
			                      "reason": "Forgot to Punch In", "explanation": "x", "alvoraa_missing_time": "12:00",
			                      punch_fix.SECOND: "18:00", "alvoraa_review_status": "Waiting"})
			self.refused(doc.insert, "Only the employee can ask to add two times")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.count(self.a), 0)


class TimeSwitchKey(HeldTeamCase):
	"""AC-39 / SEC-4 at the HTTP-shaped call: a refusal reads as a refusal and changes nothing."""

	def setUp(self):
		super().setUp()
		self.addCleanup(lambda: (frappe.db.set_default(hr_api.TIME_24H_KEY, ""), frappe.db.commit()))
		frappe.db.set_default(hr_api.TIME_24H_KEY, "")

	def set_as(self, user, value="1"):
		frappe.set_user(user)
		try:
			return hr_api.set_org_setting(hr_api.TIME_24H_KEY, value)
		finally:
			frappe.set_user("Administrator")

	def test_a_manager_who_is_not_hr_cannot_change_it_and_the_log_line_has_no_value_or_name(self):
		lines = security_lines_from_a_fresh_process(
			lambda: self.refused(lambda: self.set_as(self.boss_email, "1")))
		self.assertTrue(any("SEC-18" in m for m in lines), lines)
		for m in lines:
			self.assertNotIn(hr_api.TIME_24H_KEY, m)
			self.assertNotIn('"1"', m)
		self.assertIs(hr_api.get_available_features()["time_24h"], False)

	def test_the_hr_manager_can_and_the_next_read_follows(self):
		self.assertTrue(self.set_as(self.hr, "1"))
		self.assertIs(hr_api.get_available_features()["time_24h"], True)
