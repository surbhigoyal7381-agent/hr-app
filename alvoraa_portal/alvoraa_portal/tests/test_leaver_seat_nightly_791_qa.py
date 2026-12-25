"""ALV-791, the tester's extra cases for the nightly seat check.

The engineer's file proves the rules one link at a time. These cover what it does not: more than
one seat, approvals borrowed by a cover, the real scheduler path, who may switch it on or run it,
and whether the chart reads the seat empty afterwards.

`test_today_*` records what happens now; it is a note for a decision, not a promise.
"""

import frappe
from frappe.utils import add_days, nowdate

import hrms.alvoraa_org_structure.api as api
import hrms.alvoraa_org_structure.register as register
import hrms.alvoraa_org_structure.settings as org_settings
from hrms.alvoraa_org_structure.tests.test_org_structure import _company

from alvoraa_portal import people_settings
from alvoraa_portal.tests.test_leaver_seat_208 import ASSIGNMENT
from alvoraa_portal.tests.test_leaver_seat_nightly_791 import JOB, KEY, Nightly791

PAST = 5


class TestMoreThanOneSeat(Nightly791):
	def test_sixty_forty_and_cover_all_end_and_the_chart_reads_each_seat_empty(self):
		"""Warm the chart first, run the job, read it again in the same process."""
		a, b, c = (self.pos(f"QA791 {t}", seats=1) for t in ("Sixty", "Forty", "Cover"))
		anil = self.emp("AnilQA791")
		self.assign(anil, a.name, weight=60)
		self.assign(anil, b.name, weight=40, is_primary=0)
		self.assign(
			anil,
			c.name,
			weight=50,
			assignment_type="Acting",
			load_exception_reason="QA: covering",
			to_date=add_days(nowdate(), 30),
		)

		def node(seat):
			nodes = api.get_children(company=_company())
			return next(n for n in nodes if n["id"] == seat.name)

		self.assertEqual([node(s)["vacancy"] for s in (a, b, c)], [0.4, 0.6, 0.5])
		self.gone(anil, add_days(nowdate(), -PAST))
		self.run_job()
		frappe.db.commit()
		for seat in (a, b, c):
			after = node(seat)
			self.assertEqual((after["people"], after["vacancy"]), ([], 1.0), seat.name)
		self.assertEqual({str(r.to_date) for r in self.links(anil)}, {add_days(nowdate(), -PAST)})

	def test_a_link_that_starts_in_the_future_is_deleted_and_can_be_brought_back(self):
		anil, link = self.seated("FutureQA791", from_date=add_days(nowdate(), 10))
		self.gone(anil, add_days(nowdate(), -PAST))
		self.run_job()
		self.assertFalse(frappe.db.exists(ASSIGNMENT, link.name))
		self.assertTrue(
			frappe.db.exists("Deleted Document", {"deleted_doctype": ASSIGNMENT, "deleted_name": link.name})
		)

	def test_a_rehire_who_is_active_again_keeps_the_seat_despite_the_old_last_day(self):
		"""The old leaving date stays on the record. Status decides, not the date."""
		anil, old = self.seated("RehireQA791")
		self.leave(anil, add_days(nowdate(), -30))  # left, seat ended by the save
		self.gone(anil, add_days(nowdate(), -30), status="Active")
		seat = self.pos("QA791 Back", seats=1)
		new = self.assign(anil, seat.name, from_date=add_days(nowdate(), -3))
		before = self.traces(new)
		self.run_job()
		self.assertEqual(self.traces(new), before)
		self.assertTrue(frappe.db.exists(ASSIGNMENT, new.name))


class TestBorrowedApprovalsGoBack(Nightly791):
	def cover(self, from_date):
		"""A manager seat with one report under it, and a stand-in who borrows their approvals."""
		boss = self.pos("QA791 Boss", seats=1)
		under = self.pos("QA791 Report", parent=boss.name, seats=1)
		member = self.emp("MemberQA791")
		self.assign(member, under.name)
		usual = self.hr_user("scope194.usual791@example.com")
		stand_user = self.hr_user("scope194.stand791@example.com")
		standin = frappe.db.get_value("Employee", {"user_id": stand_user})
		frappe.db.set_value("Employee", member, {"leave_approver": usual, "expense_approver": usual})
		link = self.assign(
			standin,
			boss.name,
			assignment_type="Acting",
			delegate_authority=1,
			from_date=from_date,
			to_date=add_days(nowdate(), 30),
		)
		self.assertEqual(self.approvers(member), (stand_user, stand_user))
		return member, usual, standin, link

	def approvers(self, member):
		return frappe.db.get_value("Employee", member, ["leave_approver", "expense_approver"])

	def test_a_running_cover_ended_by_the_job_gives_the_approvals_back(self):
		member, usual, standin, link = self.cover(add_days(nowdate(), -20))
		self.gone(standin, add_days(nowdate(), -PAST))
		self.run_job()
		self.assertEqual(self.to_date(link), add_days(nowdate(), -PAST))
		self.assertEqual(self.approvers(member), (usual, usual))

	def test_a_future_cover_deleted_by_the_job_gives_the_approvals_back(self):
		member, usual, standin, link = self.cover(add_days(nowdate(), 7))
		self.gone(standin, add_days(nowdate(), -PAST))
		self.run_job()
		self.assertFalse(frappe.db.exists(ASSIGNMENT, link.name))
		self.assertEqual(self.approvers(member), (usual, usual))


class TestTheSchedulerRunsIt(Nightly791):
	def test_the_daily_scheduled_job_exists_and_running_it_frees_the_seat(self):
		"""The path the scheduler takes: the hook, the job row made at migrate, then execute()."""
		self.assertIn(JOB, frappe.get_hooks("scheduler_events")["daily"])
		name = frappe.db.get_value("Scheduled Job Type", {"method": JOB})
		self.assertTrue(name, "no Scheduled Job Type: migrate has not registered the job")
		job = frappe.get_doc("Scheduled Job Type", name)
		self.assertEqual((job.frequency, job.stopped), ("Daily", 0))
		anil, link = self.seated("SchedQA791")
		self.gone(anil, add_days(nowdate(), -PAST))
		frappe.db.commit()  # execute() rolls back first if the job fails
		job.execute()
		self.assertEqual(self.to_date(link), add_days(nowdate(), -PAST))


class TestTheStoredSwitchValue(Nightly791):
	def setUp(self):
		super().setUp()
		self.anil, self.link = self.seated("SwitchQA791")
		self.gone(self.anil, add_days(nowdate(), -PAST))

	def test_only_the_text_1_runs_it(self):
		for value in (" 1", "1 ", "true", "01", "1.0", "Yes"):
			self.switch(value)
			self.run_job()
			self.assertIsNone(self.to_date(self.link), repr(value))
		self.switch(1)  # a whole number is stored as the text "1"
		self.run_job()
		self.assertEqual(self.to_date(self.link), add_days(nowdate(), -PAST))

	def test_today_a_padded_1_is_saved_and_reads_as_on_but_the_job_stays_off(self):
		"""Defect QA-791-1 (P3). The check strips the value, the save does not."""
		self.switch("0")
		people_settings.set_people_setting(KEY, " 1")
		self.assertEqual(org_settings.get(KEY), 1)  # any screen reading it says "on"
		self.run_job()
		self.assertIsNone(self.to_date(self.link))

	def test_today_a_whole_number_0_cannot_switch_it_off(self):
		"""Defect QA-791-2 (P4). `value or ""` turns 0 into a blank, which is refused."""
		self.assertRaises(Exception, people_settings.set_people_setting, KEY, 0)
		self.assertEqual(frappe.db.get_default(KEY), "1")


class TestWhoMaySwitchItOnOrRunIt(Nightly791):
	def users(self):
		manager = self.hr_user("scope194.hrm791@example.com")
		frappe.get_doc("User", manager).add_roles("HR Manager", "HR User")
		employee = self.hr_user("scope194.emp791@example.com")
		frappe.get_doc("User", employee).add_roles("Employee")
		return manager, employee

	def test_hr_manager_and_employee_cannot_set_the_switch_by_any_route(self):
		self.switch("0")
		for user in self.users():
			frappe.set_user(user)
			for route in (people_settings.set_people_setting, org_settings.set_cover_setting):
				self.assertRaises(frappe.PermissionError, route, KEY, "1")
			# The generic write API on the row itself: whatever it raises, the value must not move.
			row = frappe.db.get_value("DefaultValue", {"defkey": KEY, "parent": "__default"})
			self.assertTrue(row)
			with self.assertRaises(Exception):
				frappe.client.set_value("DefaultValue", row, "defvalue", "1")
			frappe.set_user("Administrator")
			self.assertEqual(frappe.db.get_default(KEY), "0", user)

	def test_a_system_manager_who_is_not_administrator_can(self):
		self.switch("0")
		user = self.hr_user("scope194.sys791@example.com")
		frappe.get_doc("User", user).add_roles("System Manager")
		frappe.set_user(user)
		people_settings.set_people_setting(KEY, "1")
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_default(KEY), "1")

	def test_nobody_can_start_the_job_from_the_browser(self):
		from frappe.core.doctype.scheduled_job_type.scheduled_job_type import execute_event

		anil, link = self.seated("CallQA791")
		self.gone(anil, add_days(nowdate(), -PAST))
		job = frappe.get_doc("Scheduled Job Type", {"method": JOB})
		for user in (*self.users(), "Guest"):
			frappe.set_user(user)
			# The check /api/method makes before it calls anything.
			self.assertRaises(frappe.PermissionError, frappe.is_whitelisted, frappe.get_attr(JOB))
			self.assertRaises(frappe.PermissionError, execute_event, job.as_json())
		frappe.set_user("Administrator")
		self.assertIsNone(self.to_date(link))
