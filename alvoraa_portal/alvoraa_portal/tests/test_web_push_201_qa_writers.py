"""Slice 201 (ALV-764), test round 2, closing D-8: the push follows what the product's OWN writers produce.

Round 1 proved the per-kind rules with Notification Log rows made by hand. Here an HR announcement is sent through
`announcements.create_notice` (the real send, which writes the real rows), and two kinds of waiting work are made
as real documents (a Leave Application and a Shift Request, inserted the way the portal inserts them) and counted by
the REAL counter as the approver. Only the clock is pinned, and the rows' `creation` is moved to a daytime moment
so the test does not depend on the hour it runs (the same single timestamp move the other 201 tests make).
The held-day reminder is in `test_web_push_201_qa_held.py` (it needs the 086 world).
"""

import json
from datetime import timedelta
from unittest.mock import patch

import frappe

from alvoraa_portal import announcements, notices, web_push
from alvoraa_portal.tests.test_grooming_066 import COMPANY, P, as_user, user
from alvoraa_portal.tests.test_grooming_066 import setUpModule, tearDownModule  # noqa: F401 (the world)
from alvoraa_portal.tests.test_web_push_201 import CheckBase, SUB, day_at

REAL_COUNT_AS = web_push.count_as
LT = "G066 Writers Paid"
SHIFTS = ("G066 Writers Early", "G066 Writers Late")


class WritersBase(CheckBase):

	def setUp(self):
		super().setUp()
		patcher = patch.object(web_push, "count_as", side_effect=REAL_COUNT_AS)       # the real counter
		patcher.start()
		self.addCleanup(patcher.stop)
		for first in ("Rahul", "Ravi"):
			frappe.db.set_value("User", user(first), "user_type", "Website User" if first == "Rahul" else "System User")
		self.addCleanup(self._wipe)

	def _wipe(self):
		frappe.db.rollback()
		for dt in ("Leave Application", "Shift Request", "Announcement"):
			frappe.db.delete(dt, {"employee": P["Rahul"]} if dt != "Announcement" else {"owner": user("Ritika")})
		frappe.db.delete("Notification Log", {"for_user": ["like", "%g066.test"]})
		frappe.db.set_value("Employee", P["Rahul"], {"leave_approver": None, "shift_request_approver": None})
		frappe.db.commit()

	def at_daytime(self, row_name, minute=2):
		frappe.db.set_value("Notification Log", row_name, "creation", day_at(10, minute), update_modified=False)


class QaAnnouncementThroughTheRealSend(WritersBase):

	def setUp(self):
		super().setUp()
		announcements.make_role()
		user_doc = frappe.get_doc("User", user("Ritika"))
		user_doc.add_roles(announcements.ROLE)
		self.addCleanup(lambda: (frappe.get_doc("User", user("Ritika")).remove_roles(announcements.ROLE), frappe.db.commit()))

	def test_an_hr_notice_sent_through_create_notice_pushes_its_reader_once_and_the_request_has_no_words(self):
		self.baseline("Rahul")
		with as_user("Ritika"):
			answer = announcements.create_notice(message="Salary 50000 for Anita Verma is ready", audience_kind="people",
			                                     people=json.dumps([P["Rahul"]]), when="now", confirmed=1)
		frappe.db.commit()
		rows = frappe.get_all("Notification Log", filters={"for_user": user("Rahul"), "document_type": announcements.DOCTYPE},
		                      fields=["name", "type", "document_type", "link", "from_user"])
		self.assertEqual(len(rows), 1, "the real send wrote one row (%s)" % (answer,))
		self.assertEqual((rows[0].type, rows[0].link), ("Alert", announcements.PORTAL))
		self.at_daytime(rows[0].name)
		self.run_at(10, 5)
		self.assertEqual([u for u, _h in self.fake.calls], [self.rows("Rahul")[0].endpoint])
		for url, headers in self.fake.calls:
			self.assertNotIn("Salary", json.dumps([url, dict(headers, Authorization="")]))
		self.run_at(10, 10)
		self.assertEqual(len(self.fake.calls), 1, "the same notice never pushes twice")

	def test_a_notice_to_somebody_else_does_not_push_a_person_it_did_not_reach(self):
		self.baseline("Rahul", "Ravi")
		with as_user("Ritika"):
			announcements.create_notice(message="Only for Ravi", audience_kind="people", people=json.dumps([P["Ravi"]]),
			                            when="now", confirmed=1)
		frappe.db.commit()
		for r in frappe.get_all("Notification Log", filters={"document_type": announcements.DOCTYPE}, pluck="name"):
			self.at_daytime(r)
		self.run_at(10, 5)
		pushed = {frappe.db.get_value(SUB, web_push._name(u), "user") for u, _h in self.fake.calls}
		self.assertEqual(pushed, {user("Ravi")})


class QaWorkPartsThroughRealDocuments(WritersBase):

	def _shift_types(self):
		for name in SHIFTS:
			if not frappe.db.exists("Shift Type", name):
				frappe.get_doc({"doctype": "Shift Type", "name": name, "start_time": "09:00:00", "end_time": "18:00:00"}).insert(
					ignore_permissions=True)

	def _leave_type(self):
		if not frappe.db.exists("Leave Type", LT):
			frappe.get_doc({"doctype": "Leave Type", "leave_type_name": LT, "allow_negative": 1, "max_leaves_allowed": 0}).insert(
				ignore_permissions=True)

	def _file_shift_request(self):
		self._shift_types()
		frappe.db.set_value("Employee", P["Rahul"], "shift_request_approver", user("Ravi"))
		doc = frappe.get_doc({"doctype": "Shift Request", "employee": P["Rahul"], "company": COMPANY,
		                      "shift_type": SHIFTS[0], "from_date": frappe.utils.add_days(frappe.utils.nowdate(), 3),
		                      "to_date": frappe.utils.add_days(frappe.utils.nowdate(), 3), "approver": user("Ravi")})
		doc.insert(ignore_permissions=True)
		return doc

	def _file_leave(self):
		self._leave_type()
		frappe.db.set_value("Employee", P["Rahul"], "leave_approver", user("Ravi"))
		day = frappe.utils.add_days(frappe.utils.nowdate(), 5)
		doc = frappe.get_doc({"doctype": "Leave Application", "employee": P["Rahul"], "company": COMPANY, "leave_type": LT,
		                      "from_date": day, "to_date": day, "leave_approver": user("Ravi"), "status": "Open"})
		doc.insert(ignore_permissions=True)
		return doc

	def test_a_shift_request_filed_for_ravi_to_approve_raises_his_count_and_pushes_him_once(self):
		self.baseline("Ravi")
		before = web_push.count_as(user("Ravi"))
		self._file_shift_request()
		after = web_push.count_as(user("Ravi"))
		self.assertEqual(after["shift_requests"], before["shift_requests"] + 1, "the real counter sees the real document")
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1)
		self.run_at(10, 10)
		self.assertEqual(len(self.fake.calls), 1, "no second push for the same work")

	def test_a_leave_application_filed_for_ravi_to_approve_raises_his_count_and_pushes_him_once(self):
		self.baseline("Ravi")
		before = web_push.count_as(user("Ravi"))
		self._file_leave()
		after = web_push.count_as(user("Ravi"))
		self.assertEqual(after["leave_approvals"], before["leave_approvals"] + 1)
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1)

	def test_the_person_who_filed_the_request_is_not_pushed_for_it(self):
		self.baseline("Ravi", "Rahul")
		self._file_leave()
		self._file_shift_request()
		self.run_at(10, 5)
		pushed = {frappe.db.get_value(SUB, web_push._name(u), "user") for u, _h in self.fake.calls}
		self.assertEqual(pushed, {user("Ravi")}, "only the approver; the filer's own request is not 'waiting for' them")
