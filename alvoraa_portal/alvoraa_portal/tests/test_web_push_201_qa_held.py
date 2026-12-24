"""Slice 201 (ALV-764), test round 2, closing D-8 for the held-day reminder: the row is written by the REAL writer
(`held_reminders.run_company`, on a real Held attendance day) and then the real check decides. Only the clock of the
check is pinned and the row's `creation` is moved to a daytime moment (the same single timestamp move the other 201
tests make), so the test does not depend on the hour it runs.
"""

from datetime import timedelta
from unittest.mock import patch

import frappe

from alvoraa_portal import held_reminders, web_push
from alvoraa_portal.tests.test_held_reminders_104 import ReminderBase, setUpModule  # noqa: F401 (the 086 world)
from alvoraa_portal.tests.test_web_push_201 import HOST, SUB, Sent, config, day_at, with_config

REAL_COUNT_AS = web_push.count_as
LOG = "Notification Log"


class QaHeldReminderThroughTheRealWriter(ReminderBase):

	def setUp(self):
		super().setUp()
		self.cfg = config()
		for p in (with_config(self.cfg), patch.object(web_push, "_post", Sent()), patch.object(web_push.time, "sleep", lambda s: None)):
			p.start()
			self.addCleanup(p.stop)
		self.fake = web_push._post
		frappe.db.set_value("Company", self.company, web_push.SWITCH, 1)
		frappe.cache.delete_value("alvoraa_web_push_any")
		self.addCleanup(self._off)
		self.clean_subs()

	def _off(self):
		frappe.db.set_value("Company", self.company, web_push.SWITCH, 0)
		self.clean_subs()
		frappe.cache.delete_value("alvoraa_web_push_any")
		frappe.db.commit()

	def clean_subs(self):
		frappe.db.delete(SUB, {"user": self.login})

	def run_at(self, h, m=0):
		with patch.object(web_push, "now_datetime", return_value=day_at(h, m)):
			return web_push.run_check()

	def subscribe_and_baseline(self):
		frappe.set_user(self.login)
		try:
			web_push.subscribe("https://%s/send/held-1" % HOST)
		finally:
			frappe.set_user("Administrator")
		self.run_at(10, 0)
		self.assertEqual(self.fake.calls, [], "the first check is a baseline")

	def move_to_daytime(self, minute):
		(row,) = self.rows()
		frappe.db.set_value(LOG, row.name, "creation", day_at(10, minute), update_modified=False)

	def test_the_real_reminder_row_pushes_its_person_once_and_a_renewal_the_next_morning_pushes_again(self):
		self.hold(self.emp)                                            # a real Held attendance day, made once
		for kind in ("System User", "Website User"):
			with self.subTest(user_type=kind):
				frappe.db.set_value("User", self.login, "user_type", kind)
				frappe.db.delete(LOG, {"for_user": self.login})
				self.clean_subs()
				self.fake.calls.clear()
				self.subscribe_and_baseline()
				held_reminders.run_company(self.company)               # the real writer
				rows = self.rows()
				self.assertEqual(len(rows), 1, "the real writer wrote one reminder row")
				self.assertEqual(rows[0].type, "Alert")
				self.move_to_daytime(2)
				self.run_at(10, 5)
				self.assertEqual(len(self.fake.calls), 1, "one push for the reminder (%s)" % kind)
				url, headers = self.fake.calls[0]
				self.assertNotIn("day", url + str(headers["TTL"]))
				self.run_at(10, 10)
				self.assertEqual(len(self.fake.calls), 1, "not twice")
				# the next morning: the writer renews the SAME row (unread, dated now); the push comes again
				(row,) = self.rows()
				old = "2020-01-01 07:00:00"
				frappe.db.set_value(LOG, row.name, {"read": 1, "creation": old, "modified": old}, update_modified=False)
				held_reminders.run_company(self.company)
				(renewed,) = self.rows()
				self.assertEqual((renewed.name, renewed.read), (row.name, 0), "renewed in place, unread")
				frappe.db.set_value(LOG, renewed.name, "creation", day_at(10, 11), update_modified=False)
				self.run_at(10, 15)
				self.assertEqual(len(self.fake.calls), 2, "a renewed reminder pushes again (%s)" % kind)
