"""Slice 100: one row of the photo access log, opened by name, follows the same company scope as the list.

Before this the log had a row filter for lists and no has_permission hook, so an HR Manager of one
company could fetch another company's row by its name. The refusal half is also asserted by
test_slice_100_round2; this file owns the half the `None` means refusal trap breaks: in-scope HR and a
System Manager must still be able to read the row by name, by every one of the three routes.
"""
import json
import urllib.parse

import frappe
from frappe.utils import now, nowdate, today
from frappe.utils.password import update_password

from alvoraa_portal.tests import fixtures_078 as fx
from alvoraa_portal.tests.fixtures_045 import STORE_A, own_employee, own_user, second_company
from alvoraa_portal.tests.test_slice_100_documents import TYPE
from alvoraa_portal.tests.test_slice_100_proof import _Http

LOG = "Alvoraa Photo Access Log"
MARK = "s100logscopemarker"


class TestOneLogRowByName(_Http):
	def setUp(self):
		super().setUp()
		self.far = own_employee("S100lsFar", branch=STORE_A, company=second_company())
		self.sm = own_user("s100lssm", ("Employee", "System Manager", "HR Manager"))
		update_password(self.sm, self.pw)
		frappe.db.set_value("User", self.sm, "last_password_reset_date", nowdate())
		self.near_log = self._row(self.subject, "near")
		self.far_log = self._row(self.far, "far")
		self.addCleanup(self._clean)
		frappe.db.commit()

	def _clean(self):
		frappe.set_user("Administrator")
		frappe.db.delete(LOG, {"reason": ["like", f"%{MARK}%"]})
		frappe.db.commit()

	def _row(self, employee, tag):
		return frappe.get_doc({"doctype": LOG, "employee": employee, "document_type": TYPE,
		                       "source": "Employee document removed", "reason": f"{MARK}{tag}",
		                       "viewed_by": "Administrator", "viewed_at": now(), "viewed_on_date": today()}
		                      ).insert(ignore_permissions=True).name

	def _by_name(self, name):
		dt = urllib.parse.quote(LOG)
		return [(f"/api/resource/{dt}/{name}", {}),
		        ("/api/method/frappe.client.get", {"doctype": LOG, "name": name}),
		        ("/api/method/frappe.desk.form.load.getdoc", {"doctype": LOG, "name": name})]

	def test_slice100_loghook_in_scope_hr_and_a_system_manager_still_read_the_row_by_name(self):
		# The out-of-scope HR Manager is refused (the leak). The same three routes, for the readers who must
		# still get in, must return the row: a hook that returns None would refuse them too.
		hr, sm = self.signed_in(self.hr), self.signed_in(self.sm)
		for label, client, log, must_read in (("in-scope HR", hr, self.near_log, True), ("System Manager", sm, self.far_log, True),
		                                       ("System Manager near", sm, self.near_log, True),
		                                       ("out-of-scope HR", hr, self.far_log, False)):
			for url, q in self._by_name(log):
				r = self.get(client, url, **q)
				body = r.get_data(as_text=True)
				self.assertEqual(f"{MARK}" in body, must_read, f"{label} by {url.split('?')[0]}: {r.status_code}")
				if not must_read:
					self.assertNotEqual(r.status_code, 200, url)
					self.assertNotIn(self.far, body, "the refusal names the employee")

	def test_slice100_loghook_the_list_stays_scoped_and_still_works(self):
		hr, sm = self.signed_in(self.hr), self.signed_in(self.sm)
		q = dict(fields='["reason"]', limit_page_length=0)
		seen_hr = self.get(hr, "/api/resource/" + urllib.parse.quote(LOG), **q).get_data(as_text=True)
		seen_sm = self.get(sm, "/api/resource/" + urllib.parse.quote(LOG), **q).get_data(as_text=True)
		self.assertIn(f"{MARK}near", seen_hr)
		self.assertNotIn(f"{MARK}far", seen_hr)
		self.assertIn(f"{MARK}near", seen_sm)
		self.assertIn(f"{MARK}far", seen_sm)
