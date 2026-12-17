"""Slice 185 (ALV-700): a refusal by `hr_api._require_hr` writes a security-log line.

Read from the log FILE, not from a patched logger (as test_advance_payout_175 does). Synthetic people only.
"""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import hr_api
from hrms.alvoraa_hr_core import access

BRANCH = "S185 Store"
KEY = "kra_link_mandatory"
FIVE = (
	("hr_api.get_org_setting", lambda: hr_api.get_org_setting(KEY)),
	("hr_api.set_org_setting", lambda: hr_api.set_org_setting(KEY, "1")),
	("hr_api.get_attendance_rule_switches", lambda: hr_api.get_attendance_rule_switches()),
	("hr_api.hr_document_compliance", lambda: hr_api.hr_document_compliance()),
	("hr_api.get_policy_compliance", lambda: hr_api.get_policy_compliance()),
)


def _user(first, *roles):
	email = f"{first.lower()}.s185@example.com"
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": first,
		                "send_welcome_email": 0}).insert(ignore_permissions=True)
	frappe.get_doc("User", email).add_roles(*roles)
	return email


class TestRequireHrLog(FrappeTestCase):
	def setUp(self):
		self.caller = frappe.session.user
		frappe.set_user("Administrator")
		if not frappe.db.exists("Branch", BRANCH):
			frappe.get_doc({"doctype": "Branch", "branch": BRANCH}).insert(ignore_permissions=True)
		self.hr_user = _user("HrUser", "HR User")
		self.hr_mgr = _user("HrMgr", "HR Manager")
		self.store = _user("StoreMgr", "HR Manager")
		if not frappe.db.exists("User Permission", {"user": self.store, "allow": "Branch", "for_value": BRANCH}):
			frappe.get_doc({"doctype": "User Permission", "user": self.store, "allow": "Branch",
			                "for_value": BRANCH, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		self.before = {k: frappe.db.get_default(k) for k in (KEY, lv.RULE_KEY, lv.WAIT_KEY)}
		frappe.db.commit()
		for u in (self.hr_user, self.hr_mgr, self.store):
			frappe.clear_cache(user=u)

	def tearDown(self):
		frappe.set_user("Administrator")
		for k, v in self.before.items():
			frappe.db.set_default(k, v) if v is not None else frappe.db.delete("DefaultValue", {"defkey": k, "parent": "__default"})
		frappe.db.delete("User Permission", {"user": self.store, "allow": "Branch"})
		frappe.db.commit()
		frappe.set_user(self.caller)

	def log_start(self):
		handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
		handler.doRollover()
		with open(handler.baseFilename, "a+") as f:
			f.seek(0, 2)
			return handler.baseFilename, f.tell()

	def lines(self, path, start):
		with open(path) as f:
			f.seek(start)
			return [json.loads(ln[ln.index("{"):]) for ln in f.read().splitlines() if '"event": "refused"' in ln]

	def test_an_hr_user_is_refused_on_all_five_but_only_the_write_is_logged(self):
		"""Opening Organisation Settings calls the read endpoints (m1 of the review): refused, silent. The write
		is the refusal worth a line."""
		path, start = self.log_start()
		frappe.set_user(self.hr_user)
		for endpoint, call in FIVE:
			with self.assertRaises(frappe.PermissionError, msg=endpoint):
				call()
		frappe.set_user("Administrator")
		got = self.lines(path, start)
		self.assertEqual([(ln["user"], ln["rule"], ln["endpoint"], ln["event"]) for ln in got],
		                 [(self.hr_user, "185-SEC-10", "hr_api.set_org_setting", "refused")])
		self.assertEqual(set(got[0]), {"event", "at", "user", "endpoint", "doctype", "name", "rule"})

	def test_an_hr_manager_passes_the_guard_and_leaves_no_line(self):
		path, start = self.log_start()
		frappe.set_user(self.hr_mgr)
		for endpoint, call in FIVE:
			if endpoint != "hr_api.set_org_setting":      # the write commits; its guard is tested above
				call()
		frappe.set_user("Administrator")
		self.assertEqual([ln for ln in self.lines(path, start) if ln["rule"] == "185-SEC-10"], [])

	def test_a_store_hr_manager_is_refused_and_logged_on_both_slice_177_keys(self):
		for key, value in ((lv.RULE_KEY, "hr_only"), (lv.WAIT_KEY, "3")):
			path, start = self.log_start()
			stored = frappe.db.get_default(key)
			frappe.set_user(self.store)
			with self.assertRaises(frappe.PermissionError, msg=key):
				hr_api.set_org_setting(key, value)
			frappe.set_user("Administrator")
			got = self.lines(path, start)
			self.assertEqual([(ln["user"], ln["rule"], ln["endpoint"]) for ln in got],
			                 [(self.store, "030-D4", "hr_api.set_org_setting")], key)
			self.assertEqual(frappe.db.get_default(key), stored, key)
