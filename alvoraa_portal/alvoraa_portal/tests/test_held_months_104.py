"""Slice 104, Part 0b: the earlier-month check `attendance_correction.held_months`.

Every refusal has a control beside it that proves the same call works for the person who may make it."""
import frappe
from frappe.utils import add_days, getdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal.tests.test_held_team_086 import HeldTeamCase, setUpModule as _setup_086
from alvoraa_portal.tests.test_notices_076 import _Spy


def setUpModule():
	_setup_086()


class TheCheck(HeldTeamCase):
	def setUp(self):
		super().setUp()
		self.login = self.h._login("hm", ("Employee",))
		self.me = self.h._employee("Hm", self.login)
		self.older = add_days(self.day, -31)     # a day in the month before the test day's month

	def ask(self, user, employee=None):
		frappe.set_user(user)
		try:
			return ac.held_months(employee=employee)
		finally:
			frappe.set_user("Administrator")

	def test_it_counts_each_month_and_names_the_oldest(self):
		self.hold(self.me)
		self.hold(self.me, day=self.older)
		self.hold(self.me, day=add_days(self.older, 1), hhmm="09:05")
		got = self.ask(self.login)
		d, o = getdate(self.day), getdate(self.older)
		self.assertEqual(got["months"], [{"year": o.year, "month": o.month, "unpaid": 2},
		                                 {"year": d.year, "month": d.month, "unpaid": 1}])
		self.assertEqual(got["oldest"], got["months"][0])

	def test_nothing_held_is_an_empty_answer_not_an_error(self):
		self.assertEqual(self.ask(self.login), {"months": [], "oldest": None})

	def test_the_keys_are_exactly_the_declared_tuple_and_hold_no_day_or_money(self):
		self.hold(self.me)
		got = self.ask(self.login)
		self.assertEqual(tuple(got), ac.HELD_MONTHS_KEYS)
		self.assertEqual(set(got["months"][0]), {"year", "month", "unpaid"})
		self.assertNotIn(str(self.day), repr(got))

	def test_a_colleague_cannot_ask_for_another_employee(self):
		other_login = self.h._login("hm2", ("Employee",))
		other = self.h._employee("Hm2", other_login)
		self.hold(other)
		self.assertEqual(len(self.ask(other_login)["months"]), 1)               # control: they may ask for themselves
		with self.assertRaises(frappe.PermissionError):
			self.ask(self.login, employee=other)

	def test_a_manager_may_ask_for_a_report_and_not_for_a_stranger(self):
		self.hold(self.a)
		self.assertEqual(len(self.ask(self.boss_email, employee=self.a)["months"]), 1)      # control
		with self.assertRaises(frappe.PermissionError):
			self.ask(self.boss_email, employee=self.me)

	def test_a_person_who_has_left_gets_no_answer(self):
		self.hold(self.me)
		self.assertEqual(len(self.ask(self.login)["months"]), 1)                # control
		frappe.db.set_value("Employee", self.me, "status", "Left")
		with self.assertRaises(frappe.PermissionError):
			self.ask(self.login)

	def test_it_is_post_only_and_closed_to_guests(self):
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[ac.held_months], ["POST"])
		self.assertNotIn(ac.held_months, frappe.guest_methods)

	def test_the_cost_is_the_same_for_one_month_and_three(self):
		self.hold(self.me)
		self.ask(self.login)
		with _Spy() as one:
			self.ask(self.login)
		self.hold(self.me, day=self.older)
		self.hold(self.me, day=add_days(self.older, -31))
		self.ask(self.login)
		with _Spy() as three:
			self.ask(self.login)
		self.assertEqual(one.n, three.n)

	def test_a_failed_read_raises_and_never_answers_zero(self):
		from unittest.mock import patch
		with patch.object(frappe, "get_list", side_effect=RuntimeError("down")):
			with self.assertRaises(RuntimeError):
				self.ask(self.login)
