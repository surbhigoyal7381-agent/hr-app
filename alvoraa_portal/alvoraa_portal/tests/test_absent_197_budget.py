"""Slice 197 (ALV-756): the tile call runs the same statements for 2 people as for 6 (AC-18)."""

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal.tests.fixtures_197 import Base197


class Budget197(Base197):
	def statements(self, user):
		# Saving an Employee clears the whole site cache, so the first call after it re-reads caches. That
		# is the cache's cost, not the tile's: warm it, then count.
		self.tile(user, which="a")
		real, n = frappe.db.sql, [0]

		def counted(*a, **k):
			n[0] += 1
			return real(*a, **k)

		frappe.db.sql = counted
		try:
			self.tile(user, which="a")
		finally:
			frappe.db.sql = real
		return n[0]

	def test_flat(self):
		import hrms.alvoraa_org_structure.settings as org
		from unittest import mock

		if not frappe.db.exists("Role", "S197 Confirmer"):
			frappe.get_doc({"doctype": "Role", "role_name": "S197 Confirmer"}).insert(ignore_permissions=True)
		frappe.get_doc("User", self.conf_user).add_roles("S197 Confirmer")
		with mock.patch.object(org, "confirm_role", return_value="S197 Confirmer"):
			from alvoraa_portal.leaver_report import send_leaver_report

			def add(n):
				for i in range(n):
					p = self.listed("P%d%d" % (n, i), login=False)
					frappe.set_user(self.mgr_user)
					send_leaver_report(employee=p, last_working_day=str(add_days(nowdate(), -3)))
					frappe.set_user("Administrator")

			add(2)
			small = (self.statements(self.conf_user), self.statements(self.mgr_user))
			add(4)
			big = (self.statements(self.conf_user), self.statements(self.mgr_user))
		self.assertEqual(small, big, "HR and manager: the same statements for 2 and for 6 people")
		print("\n  tile statements, 2 people vs 6: HR %d / %d, manager %d / %d" % (small[0], big[0], small[1], big[1]))
