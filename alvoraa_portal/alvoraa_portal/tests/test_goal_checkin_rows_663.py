"""ALV-663: nobody but Administrator reads, edits or creates a Goal Check-In through Desk or REST.

Before: the Employee role had read, write and create on every check-in in the tenant, with no own-rows rule, so any
signed-in employee could list colleagues' notes over /api/resource and change them. The portal's own endpoints
(goal_checkins.send_checkin and the readers beside it) are now the only door, and they keep working.

DTC's case is tested too: a tenant's own Custom DocPerm rows granting Employee read must not reopen the door.
"""

from frappe.utils import add_days, nowdate

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import goal_checkins
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_portal.tests.test_role_card_097a import _company

DT = "Goal Check-In"
SECRET = "S663 private note about my work"


class TestNoDeskOrRestDoor663(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company = _company("S663 Company", "S663")
		cls.owner_user = _user("663.owner", ("Employee",))
		cls.col_user = _user("663.col", ("Employee",))
		cls.hrm_user = _user("663.hrm", ("Employee", "HR Manager"))
		cls.hru_user = _user("663.hru", ("Employee", "HR User"))
		cls.sm_user = _user("663.sm", ("System Manager",))
		cls.owner = _employee("S663Owner", company=cls.company, user=cls.owner_user)
		cls.col = _employee("S663Col", company=cls.company, user=cls.col_user)
		_employee("S663Hrm", company=cls.company, user=cls.hrm_user)
		_employee("S663Hru", company=cls.company, user=cls.hru_user)
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		goal = frappe.get_doc({"doctype": "Individual Goal", "employee": self.owner, "goal_name": "S663 goal",
		                       "target_value": 10, "start_date": add_days(nowdate(), -30),
		                       "end_date": add_days(nowdate(), 30)})
		goal.flags.ignore_permissions = True
		goal.insert(ignore_permissions=True)
		self.goal = goal.name
		# The check-in form covers open goals only: submitted and Active.
		frappe.db.set_value("Individual Goal", self.goal, {"docstatus": 1, "status": "Active"}, update_modified=False)
		row = frappe.get_doc({"doctype": DT, "goal": self.goal, "employee": self.owner,
		                      "checkin_date": nowdate(), "note": SECRET})
		row.insert(ignore_permissions=True)
		self.row = row.name

	def tearDown(self):
		# A test may commit, so a rollback is not enough: remove this test's own rows by name.
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.delete(DT, {"employee": ["in", [self.owner, self.col]]})
		frappe.db.delete("Individual Goal", {"employee": ["in", [self.owner, self.col]], "goal_name": "S663 goal"})
		frappe.db.commit()

	def _listed(self, user):
		"""What this user can list. Refused outright counts as nothing listed: a fresh site (CI) has only the
		System Manager row, so Frappe refuses the list; a site with older permission rows reaches the query hook,
		which returns no rows. Either way the note is not readable, and a listed row still fails the test."""
		frappe.set_user(user)
		try:
			return frappe.get_list(DT, fields=["name", "note"], filters={"name": self.row})
		except frappe.PermissionError:
			return []

	def test_a_colleague_cannot_list_read_or_change_my_check_in(self):
		self.assertEqual(self._listed(self.col_user), [])
		frappe.set_user("Administrator")
		doc = frappe.get_doc(DT, self.row)
		for ptype in ("read", "write", "delete"):
			self.assertFalse(frappe.has_permission(DT, ptype, doc, user=self.col_user), ptype)
		frappe.set_user(self.col_user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(DT, self.row).check_permission("read")

	def test_nobody_creates_one_through_desk_or_rest_not_even_for_themselves(self):
		frappe.set_user(self.col_user)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({"doctype": DT, "goal": self.goal, "employee": self.col,
			                "checkin_date": nowdate(), "note": "forged"}).insert()

	def test_hr_and_a_system_manager_read_none_in_desk(self):
		for user in (self.hrm_user, self.hru_user, self.sm_user):
			self.assertEqual(self._listed(user), [], user)
			frappe.set_user("Administrator")
			self.assertFalse(frappe.has_permission(DT, "read", frappe.get_doc(DT, self.row), user=user), user)

	def test_even_the_owner_has_no_desk_door_only_the_portal(self):
		self.assertEqual(self._listed(self.owner_user), [])

	def test_a_tenants_own_custom_rows_cannot_reopen_the_door(self):
		frappe.set_user("Administrator")
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DT, "parenttype": "DocType", "parentfield": "permissions",
		                "role": "Employee", "permlevel": 0, "read": 1, "write": 1, "create": 1}).insert(
			ignore_permissions=True)
		frappe.clear_cache(doctype=DT)
		self.addCleanup(lambda: (frappe.db.delete("Custom DocPerm", {"parent": DT, "role": "Employee"}),
		                         frappe.db.commit(), frappe.clear_cache(doctype=DT)))
		self.assertEqual(self._listed(self.col_user), [])
		frappe.set_user("Administrator")
		self.assertFalse(frappe.has_permission(DT, "read", frappe.get_doc(DT, self.row), user=self.col_user))

	def test_the_portal_door_still_works_for_the_owner(self):
		frappe.set_user(self.owner_user)
		res = goal_checkins.send_checkin(
			rows=[{"goal": self.goal, "completion_pct": 20, "trajectory": "On Track", "note": "S663 a second note"}],
			client_key="s663key00000001")
		self.assertTrue(res["ok"])
		frappe.set_user("Administrator")
		notes = frappe.get_all(DT, filters={"goal": self.goal}, pluck="note")
		self.assertIn("S663 a second note", notes)

	def test_the_portal_door_still_refuses_a_colleague(self):
		frappe.set_user(self.col_user)
		with self.assertRaises(frappe.PermissionError):
			goal_checkins.send_checkin(
				rows=[{"goal": self.goal, "completion_pct": 20, "trajectory": "On Track", "note": "forged"}],
				client_key="s663key00000002")
