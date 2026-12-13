"""Slice 095, piece 0 (ALV-600): who can read and decide an Employee Advance.

A request for an advance is the most personal thing a payroll system holds: it says a
person is short of money, and the reason can be a hospital. Stock Employee Advance let
every employee read every other one. These tests are the door matrix of AC-1 to AC-9.

**The first test (OPS-30) was run on the unchanged code and failed there**, which proves
the hole was real before the fix. The break-on-purpose results are in
`03-implementation-notes.md`.

**No broad Employee User Permission on any user here**, otherwise Frappe's own narrowing
would hide the request and every test would pass without our hook.

**The Employee Self Service row at its STOCK values** (read, write, create, delete) is put
back in `test_the_locks_hold_with_the_ess_row_at_stock_values`, because hrms rewrites that
row every time its User Type is saved (OPS-51). The hook pair and the document rules must
carry the weight, not the rows.
"""

import json
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import advance_access as aa
from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_095 as fx

SECRET = "PURPLEKITE"


def setUpModule():
	frappe.set_user("Administrator")
	fx.build()


class AccessCase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.w = fx.build()
		fx.policy(fx.COMPANY_A)
		fx.policy(fx.COMPANY_B)

	def setUp(self):
		frappe.set_user("Administrator")
		w = self.w
		fx.clear_advances(w.e1, w.e3, w.la)
		self.req_a = fx.advance(w.e1, fx.COMPANY_A, 5000, SECRET).name
		self.req_b = fx.advance(w.e3, fx.COMPANY_B, 4000, "OTHERCO").name

	def tearDown(self):
		frappe.set_user("Administrator")
		w = self.w
		fx.clear_advances(w.e1, w.e3, w.la)

	# the doors, as one function: what a given login can learn
	def read_everything(self, user):
		"""What each door gives this login. A refusal counts as nothing."""
		frappe.set_user(user)
		from frappe.desk.reportview import execute
		from frappe.desk.search import search_link

		def attempt(fn, empty):
			try:
				return fn()
			except frappe.PermissionError:
				return empty

		def one():
			doc = frappe.get_doc("Employee Advance", self.req_a)
			doc.check_permission("read")
			return doc.as_dict()

		return {
			"get_list": attempt(lambda: frappe.get_list("Employee Advance", fields=["name", "purpose", "advance_amount"]), []),
			"get_doc": attempt(one, None),
			"has_permission": frappe.has_permission("Employee Advance", "read", doc=self.req_a),
			"client_list": attempt(lambda: frappe.client.get_list("Employee Advance", fields=["name", "purpose"]), []),
			"count": attempt(lambda: frappe.client.get_count("Employee Advance"), 0),
			"reportview": attempt(lambda: execute("Employee Advance", fields=["name", "purpose"]), []),
			"search_link": attempt(lambda: search_link("Employee Advance", ""), []),
		}

	def assert_sees_nothing(self, user, label):
		seen = self.read_everything(user)
		blob = json.dumps(seen, default=str)
		self.assertNotIn(SECRET, blob, label)
		self.assertNotIn(self.req_a, blob, label)
		self.assertEqual(seen["get_list"], [], label)
		self.assertIsNone(seen["get_doc"], label)
		self.assertFalse(seen["has_permission"], label)
		self.assertEqual(seen["count"], 0, label)

	def test_ac1_a_colleague_reads_nothing_on_any_door(self):
		self.assert_sees_nothing(self.w.e2_user, "colleague")

	def test_ac2_a_line_manager_with_expense_approver_reads_nothing(self):
		self.assert_sees_nothing(self.w.mgr_user, "line manager")

	def test_ac3_hr_user_system_manager_and_salary_approver_read_nothing(self):
		for user, label in ((self.w.hu_user, "HR User"), (self.w.sm_user, "System Manager alone"),
		                    (self.w.sal_user, "Salary Approver")):
			self.assert_sees_nothing(user, label)

	def test_ac3_the_owner_the_loan_approver_and_hr_read_their_own_company_only(self):
		for user, label in ((self.w.e1_user, "owner"), (self.w.la_user, "Loan Approver"),
		                    (self.w.hr_user, "HR Manager")):
			frappe.set_user(user)
			names = [r.name for r in frappe.get_list("Employee Advance")]
			self.assertIn(self.req_a, names, label)
			self.assertNotIn(self.req_b, names, label + " must not see company B")
			self.assertTrue(frappe.has_permission("Employee Advance", "read", doc=self.req_a), label)
			self.assertFalse(frappe.has_permission("Employee Advance", "read", doc=self.req_b), label)

	def _leave(self, employee):
		before = frappe.db.get_value("Employee", employee, "status")
		frappe.db.set_value("Employee", employee, "status", "Left")
		self.addCleanup(lambda: frappe.db.set_value("Employee", employee, "status", before))

	def test_m1_a_loan_approver_who_has_left_reads_no_request_on_any_door(self):
		"""Round 3 (M-1). ERPNext does not disable the login of a person marked Left. Active is the control."""
		frappe.set_user(self.w.la_user)
		self.assertIn(self.req_a, [r.name for r in frappe.get_list("Employee Advance")], "control: an active approver reads it")
		frappe.set_user("Administrator")
		self._leave(self.w.la)
		self.assert_sees_nothing(self.w.la_user, "Loan Approver who has left")

	def test_m1_a_loan_approver_with_no_employee_record_still_reads_their_company(self):
		"""Spec D3: an approver who is not on the payroll is allowed. Only a Left record removes the scope."""
		user = fx.login("la_noemp", ["Employee", al.ROLE])
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": fx.COMPANY_A,
		                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		self.addCleanup(lambda: frappe.db.delete("User Permission", {"user": user}))
		frappe.set_user(user)
		self.assertIn(self.req_a, [r.name for r in frappe.get_list("Employee Advance")])

	def _approver_with(self, local, company):
		"""An approver with no Employee record and one Company row that applies to everything."""
		user = fx.login(local, ["Employee", al.ROLE])
		self.addCleanup(lambda: (frappe.db.delete("User Permission", {"user": user}), frappe.db.commit()))
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
		                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		return user

	def _rows(self, user, employee):
		return frappe.db.count("User Permission", {"user": user, "allow": "Employee", "for_value": employee,
		                                           "applicable_for": "Employee Advance"})

	def _reads(self, user):
		frappe.set_user(user)
		try:
			return [r.name for r in frappe.get_list("Employee Advance")]
		finally:
			frappe.set_user("Administrator")

	def test_m2_a_company_row_meant_for_attendance_gives_no_request_and_no_staff_rows(self):
		"""Round 4 (m-2). An approver of company A is given company B "for Attendance only"."""
		user = self._approver_with("la_narrow", fx.COMPANY_A)
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": fx.COMPANY_B,
		                "apply_to_all_doctypes": 0, "applicable_for": "Attendance"}).insert(ignore_permissions=True)
		self.assertEqual(aa._approver_companies(user), [fx.COMPANY_A])
		self.assertEqual(self._reads(user), [self.req_a], "reads a company B request")
		self.assertEqual(self._rows(user, self.w.e3), 0, "got a company B staff row")
		self.assertGreater(self._rows(user, self.w.e1), 0, "control: company A staff rows exist")

	def test_m2_a_company_row_for_employee_advance_counts(self):
		user = fx.login("la_ea", ["Employee", al.ROLE])
		self.addCleanup(lambda: (frappe.db.delete("User Permission", {"user": user}), frappe.db.commit()))
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": fx.COMPANY_B,
		                "apply_to_all_doctypes": 0, "applicable_for": "Employee Advance"}).insert(ignore_permissions=True)
		self.assertEqual(self._reads(user), [self.req_b])

	def test_m4_a_company_row_added_after_the_cache_is_warm_is_synced(self):
		"""Round 4 (m-4). Frappe runs after_insert before on_update, which is what clears the cache. A warm
		cache made the sync read the old companies and write 0 rows."""
		from frappe.core.doctype.user_permission.user_permission import get_user_permissions
		user = self._approver_with("la_warm", fx.COMPANY_A)
		self.assertEqual(get_user_permissions(user).get("Company", [])[0]["doc"], fx.COMPANY_A)   # the cache is warm
		self.assertEqual(self._rows(user, self.w.e3), 0, "control: no company B rows yet")
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": fx.COMPANY_B,
		                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		self.assertGreater(self._rows(user, self.w.e3), 0, "the new company's staff were not synced")
		self.assertEqual(sorted(self._reads(user)), sorted([self.req_a, self.req_b]))

	def test_m4_an_edited_company_row_is_synced_too(self):
		from frappe.core.doctype.user_permission.user_permission import get_user_permissions
		user = self._approver_with("la_edit", fx.COMPANY_A)
		row = frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": fx.COMPANY_B,
		                      "apply_to_all_doctypes": 0, "applicable_for": "Attendance"}).insert(ignore_permissions=True)
		self.assertEqual(self._rows(user, self.w.e3), 0, "control: Attendance only gives nothing")
		get_user_permissions(user)                       # warm
		row.apply_to_all_doctypes, row.applicable_for = 1, None
		row.save(ignore_permissions=True)
		self.assertGreater(self._rows(user, self.w.e3), 0, "the edited row was not synced")

	def test_m1_a_borrower_who_has_left_still_reads_their_own_request(self):
		"""Their own data stays theirs (a DPDP access request)."""
		frappe.set_user("Administrator")
		self._leave(self.w.e1)
		frappe.set_user(self.w.e1_user)
		self.assertIn(self.req_a, [r.name for r in frappe.get_list("Employee Advance")])

	def _comment(self, doctype, name, text):
		doc = frappe.get_doc({"doctype": "Comment", "comment_type": "Comment", "reference_doctype": doctype,
		                      "reference_name": name, "content": text})
		doc.insert(ignore_permissions=True)
		self.addCleanup(lambda: (frappe.db.delete("Comment", {"name": doc.name}), frappe.db.commit()))
		return doc.name

	def test_m_comments_on_a_request_follow_the_requests_rule_and_other_comments_are_untouched(self):
		"""Round 3 (m-1), the twin of the Version rule. System Manager and Website Manager read every Comment row
		by their stock rows; on a request they must read none. Comments on other documents read as before."""
		frappe.set_user("Administrator")
		wm = fx.login("wm", ["Website Manager"])
		mine = self._comment("Employee Advance", self.req_a, "COMMENTSECRET")
		other_b = self._comment("Employee Advance", self.req_b, "OTHERCOMPANYNOTE")
		plain = self._comment("Employee", self.w.e1, "PLAINEMPLOYEE")
		frappe.db.commit()
		both = ["in", [mine, other_b]]

		def through_the_rule(user):
			rows = frappe.db.sql("select name from `tabComment` where name in %s and " + aa.comment_query_conditions(user),
			                     ((mine, other_b),))
			return [r[0] for r in rows]

		for user, label in ((self.w.sm_user, "System Manager alone"), (wm, "Website Manager")):
			frappe.set_user(user)       # the two roles whose stock rows read every Comment
			self.assertEqual(frappe.get_list("Comment", filters={"name": both}, pluck="name", limit_page_length=0), [], label)
			self.assertFalse(frappe.has_permission("Comment", "read", doc=frappe.get_doc("Comment", mine)), label)
		for user, label in ((self.w.e2_user, "colleague"), (self.w.mgr_user, "line manager"), (self.w.hu_user, "HR User")):
			self.assertEqual(through_the_rule(user), [], label)
		for user, label in ((self.w.e1_user, "owner"), (self.w.la_user, "Loan Approver"), (self.w.hr_user, "HR Manager")):
			self.assertEqual(through_the_rule(user), [mine], label)
			self.assertTrue(aa.comment_has_permission(frappe.get_doc("Comment", mine), user=user), label)
		frappe.set_user(self.w.sm_user)
		with_hook = frappe.get_list("Comment", filters={"name": plain}, pluck="name")
		with patch.object(aa, "comment_query_conditions", lambda user=None: ""):
			without = frappe.get_list("Comment", filters={"name": plain}, pluck="name")
		self.assertEqual((with_hook, len(with_hook)), (without, 1), "a comment on another doctype changed")
		self.assertTrue(aa.comment_has_permission(frappe.get_doc("Comment", plain), user=self.w.sm_user))

	def test_an_owner_reads_only_their_own_request_not_a_colleagues(self):
		fx.advance(self.w.e2, fx.COMPANY_A, 1000, "SECONDREQ")
		frappe.set_user(self.w.e1_user)
		self.assertEqual({r.purpose for r in frappe.get_list("Employee Advance", fields=["purpose"])}, {SECRET})
		fx.clear_advances(self.w.e2)

	def test_a_system_manager_who_is_also_hr_manager_is_an_hr_manager(self):
		"""The trap: permitted_companies() hands a System Manager every company. The role test
		comes first, so a CXO alone sees nothing and a CXO who holds HR Manager sees what HR does."""
		user = fx.login("smhr", ["System Manager", "HR Manager"])
		frappe.set_user(user)
		self.assertIn(self.req_a, [r.name for r in frappe.get_list("Employee Advance")])

	def test_export_share_and_report_rights_are_nobodys(self):
		for user in (self.w.e1_user, self.w.la_user, self.w.hr_user, self.w.e2_user):
			frappe.set_user(user)
			for right in ("export", "share", "report", "print", "email", "delete"):
				if right == "print" and user == self.w.hr_user:
					continue          # slice 176 (SEC-12): HR Manager alone prints the acknowledgment slip; AC-70 covers who else cannot
				self.assertFalse(frappe.has_permission("Employee Advance", right), (user, right))

	def test_sharing_a_request_with_a_colleague_is_refused(self):
		frappe.set_user(self.w.e1_user)
		with self.assertRaises(frappe.PermissionError):
			frappe.share.add("Employee Advance", self.req_a, self.w.e2_user, read=1)

	def test_ac4_the_summary_report_is_closed_to_every_role_but_administrator(self):
		from frappe.desk.query_report import get_report_doc
		for user in (self.w.e2_user, self.w.e1_user, self.w.mgr_user, self.w.hr_user, self.w.hu_user,
		             self.w.la_user, self.w.sm_user):
			frappe.set_user(user)
			with self.assertRaises(frappe.PermissionError, msg=user):
				get_report_doc(aa.SUMMARY_REPORT)
		frappe.set_user("Administrator")
		self.assertTrue(get_report_doc(aa.SUMMARY_REPORT))

	def test_the_summary_report_custom_role_is_never_empty(self):
		roles = frappe.get_all("Has Role", filters={"parenttype": "Custom Role", "parent": frappe.db.get_value(
			"Custom Role", {"report": aa.SUMMARY_REPORT})}, pluck="role")
		self.assertEqual(roles, ["System Manager"])

	def paid(self, name):
		frappe.set_user("Administrator")
		frappe.db.set_value("Employee Advance", name, {"docstatus": 1, "paid_amount": 5000, "status": "Paid"})
		if not frappe.db.exists("Advance Payment Ledger Entry", {"against_voucher_no": name}):
			frappe.get_doc({"doctype": "Advance Payment Ledger Entry", "company": fx.COMPANY_A,
			                "against_voucher_type": "Employee Advance", "against_voucher_no": name,
			                "event": "Submit", "delinked": 0, "voucher_type": "Payment Entry",
			                "voucher_no": "PAY-A095-" + name, "amount": 5000, "base_amount": 5000,
			                "currency": "INR", "exchange_rate": 1}).insert(ignore_permissions=True, ignore_links=True,
			                                                                  ignore_mandatory=True)

	def claim(self, employee):
		return json.dumps({"doctype": "Expense Claim", "employee": employee, "company": fx.COMPANY_A,
		                   "currency": "INR"})

	def test_ac5_get_advances_refuses_a_stranger_and_still_serves_expense_claim(self):
		self.paid(self.req_a)
		frappe.set_user(self.w.e2_user)
		with self.assertRaises(frappe.PermissionError):
			aa.get_advances(self.claim(self.w.e1))
		for user, label in ((self.w.e1_user, "the claim's own employee"), (self.w.hr_user, "HR in scope")):
			frappe.set_user(user)
			rows = aa.get_advances(self.claim(self.w.e1))
			self.assertEqual([r.get("employee_advance") for r in rows], [self.req_a], label)

	def test_get_advances_refuses_hr_of_another_company(self):
		self.paid(self.req_a)
		other_hr = fx.login("hrb", ["Employee", "HR Manager"])
		fx.person("Hema", fx.COMPANY_B, "hrb", ("Employee", "HR Manager"))
		frappe.set_user(other_hr)
		with self.assertRaises(frappe.PermissionError):
			aa.get_advances(self.claim(self.w.e1))

	def test_the_stock_payment_door_refuses_a_stranger(self):
		from hrms.overrides.employee_payment_entry import get_payment_entry_for_employee
		frappe.set_user(self.w.e2_user)
		with self.assertRaises(frappe.PermissionError):
			get_payment_entry_for_employee("Employee Advance", self.req_a)

	def test_ac7_only_the_loan_approver_can_submit(self):
		for user, label in ((self.w.mgr_user, "Expense Approver"), (self.w.sal_user, "Salary Approver"),
		                    (self.w.hr_user, "HR Manager"), (self.w.hu_user, "HR User"),
		                    (self.w.sm_user, "System Manager"), (self.w.e1_user, "Employee")):
			frappe.set_user(user)
			self.assertFalse(frappe.has_permission("Employee Advance", "submit", user=user), label)
			self.assertFalse(frappe.has_permission("Employee Advance", "submit", doc=self.req_a, user=user), label)
		frappe.set_user(self.w.la_user)
		self.assertTrue(frappe.has_permission("Employee Advance", "submit", doc=self.req_a))

	def test_ac8_an_expense_approver_cannot_submit_by_desk_or_rest(self):
		frappe.set_user(self.w.mgr_user)
		doc = frappe.get_doc("Employee Advance", self.req_a) if False else None
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc("Employee Advance", self.req_a).submit()
		self.assertEqual(frappe.db.get_value("Employee Advance", self.req_a, "docstatus"), 0)

	def test_ac9_the_stored_rights_are_what_the_spec_says_and_do_not_move_on_a_second_run(self):
		def rows():
			return {r.role: r for r in frappe.get_all("Custom DocPerm", filters={"parent": "Employee Advance"},
			                                          fields=["name", "role", "permlevel", "if_owner", *aa.PTYPES])}
		frappe.set_user("Administrator")
		before = rows()
		self.assertNotIn("Expense Approver", before)
		# Written out here, not read from advance_access.ROWS: a test that copies the code's
		# own table agrees with the code whatever the code says.
		expect = {"Employee": {"read", "create"}, "Employee Self Service": {"read", "create"},
		          "Loan Approver": {"read", "write", "submit"}, "HR Manager": {"read", "write", "create", "print"},   # slice 176: HR prints the acknowledgment slip
		          "Salary Approver": set()}
		for role, keep in expect.items():
			if role not in before:
				continue
			for ptype in aa.PTYPES:
				self.assertEqual(int(before[role][ptype]), 1 if ptype in keep else 0, (role, ptype))
		for r in before.values():
			self.assertEqual(int(r.export), 0, "export must be written explicitly as 0: %s" % r.role)
		aa.apply_rows()
		self.assertEqual(rows(), before)

	def test_the_locks_hold_with_the_ess_row_at_stock_values(self):
		"""hrms' User Type save rewrites the ESS row to read, write, create, delete. The read lock
		(the hook pair) and the document rules must not depend on the row (OPS-51)."""
		frappe.set_user("Administrator")
		row = frappe.db.get_value("Custom DocPerm", {"parent": "Employee Advance", "role": "Employee Self Service",
		                                             "permlevel": 0})
		self.assertTrue(row, "the ESS row exists on a fresh install")
		frappe.db.set_value("Custom DocPerm", row, {"read": 1, "write": 1, "create": 1, "delete": 1,
		                                            "export": 1, "report": 1, "share": 1})
		frappe.clear_cache(doctype="Employee Advance")
		try:
			ess = fx.login("ess", ["Employee Self Service"])
			fx.person("Esha", fx.COMPANY_A, "ess", ("Employee Self Service",))
			self.assert_sees_nothing(ess, "ESS colleague at stock rights")
			frappe.set_user(ess)
			with self.assertRaises(frappe.PermissionError):
				frappe.get_doc("Employee Advance", self.req_a).delete()
		finally:
			frappe.set_user("Administrator")
			aa.apply_rows()

	def test_a_user_type_save_and_a_plan_sync_do_not_undo_the_rows(self):
		"""OPS-51 and OPS-57: saving the Employee Self Service User Type rewrites its row; the next
		migrate puts ours back. And module_access.sync_site must not delete the rows."""
		frappe.set_user("Administrator")
		user_type = frappe.get_doc("User Type", "Employee Self Service")
		user_type.save(ignore_permissions=True)
		row = frappe.db.get_value("Custom DocPerm", {"parent": "Employee Advance", "role": "Employee Self Service"},
		                          ["write", "delete"], as_dict=True)
		self.assertTrue(row.write and row.delete, "hrms put its stock rights back, as OPS-51 says it does")
		aa.apply_rows()
		row = frappe.db.get_value("Custom DocPerm", {"parent": "Employee Advance", "role": "Employee Self Service"},
		                          ["write", "delete", "export"], as_dict=True)
		self.assertEqual((row.write, row.delete, row.export), (0, 0, 0))
		from alvoraa_portal import module_access
		self.addCleanup(module_access.release_permissions)
		module_access.sync_site()
		la = frappe.db.get_value("Custom DocPerm", {"parent": "Employee Advance", "role": al.ROLE},
		                         ["read", "write", "submit", "export"], as_dict=True)
		self.assertEqual((la.read, la.write, la.submit, la.export), (1, 1, 1, 0),
		                 "a plan sync must not delete the Loan Approver row")

	# DTC's own Custom DocPerm rows on Employee Advance, copied from the brief (7 Dec 2026).
	# Columns: permlevel, read, write, create, delete, submit, cancel, amend, report, export,
	# print, email, share, if_owner.
	DTC_ROWS = {
		"Employee": (0, 1, 1, 1, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0),
		"Employee Self Service": (0, 1, 1, 1, 1, 0, 0, 0, 0, 1, 1, 1, 1, 0),
		"Expense Approver": (0, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0),
		"HR Manager": (0, 1, 1, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0),
		"Salary Approver": (0, 1, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 0),
	}

	def test_dtcs_hand_made_rows_are_tightened_and_the_read_lock_holds(self):
		"""The five rows DTC has today are replaced by ours on migrate, twice over safely; the
		Expense Approver row is deleted (it has no undo, so the rows are written in the notes)."""
		frappe.set_user("Administrator")
		cols = ("permlevel", "read", "write", "create", "delete", "submit", "cancel", "amend",
		        "report", "export", "print", "email", "share", "if_owner")
		for role, vals in self.DTC_ROWS.items():
			if not frappe.db.exists("Role", role):
				frappe.get_doc({"doctype": "Role", "role_name": role}).insert(ignore_permissions=True)
			frappe.db.delete("Custom DocPerm", {"parent": "Employee Advance", "role": role, "permlevel": 0})
			frappe.get_doc({"doctype": "Custom DocPerm", "parent": "Employee Advance", "role": role,
			                **dict(zip(cols, vals))}).insert(ignore_permissions=True)
		frappe.clear_cache(doctype="Employee Advance")
		try:
			aa.apply_rows()
			aa.apply_rows()
			now = {r.role: r for r in frappe.get_all(
				"Custom DocPerm", filters={"parent": "Employee Advance"}, fields=["role", "export", "write", "delete",
				                                                                  "submit", "report", "share"])}
			self.assertNotIn("Expense Approver", now)
			self.assertEqual({int(r.export) for r in now.values()}, {0})
			self.assertEqual((int(now["Salary Approver"].write), int(now["Salary Approver"].submit)), (0, 0))
			self.assertEqual(int(now["Employee Self Service"].delete), 0)
			self.assert_sees_nothing(self.w.mgr_user, "an Expense Approver, after DTC's rows are tightened")
			self.assert_sees_nothing(self.w.sal_user, "a Salary Approver, after DTC's rows are tightened")
			self.assert_sees_nothing(self.w.e2_user, "a colleague, after DTC's rows are tightened")
		finally:
			frappe.set_user("Administrator")
			aa.apply_rows()
