"""ALV-636 and ALV-641: who may open a request, a claim and its proof file, and who may take the
proof away after the decision.

Fixtures are slice 103's: company A has an HR Manager and an employee with a login; company B has
its own HR Manager. Every refusal has a control beside it that proves the same act works for the
person who may do it.
"""

import frappe

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import expense_evidence, hr_api
from hrms.api import get_attachments as _ga
from alvoraa_portal.tests import test_attendance_proof_103 as p103
from alvoraa_portal.tests.test_expense_and_scoping import ensure_expense_type
from alvoraa_portal.tests.test_expense_evidence_081 import _jpeg
from alvoraa_portal.tests.utils import ensure_fiscal_years

REQUEST, CLAIM = "Attendance Request", "Expense Claim"


def setUpModule():
	p103.setUpModule()
	# Submitting a claim posts to the ledger, which needs a year. Never count on another file having made it.
	ensure_fiscal_years()


class GuardCase(p103.ProofCase):
	def setUp(self):
		super().setUp()
		self.switches(1, 1)
		self.hr_b = self.h._login("hrb", ("HR Manager",))
		self.h._employee("Hrb", self.hr_b, company=self.h.other_company)

	# ── fixtures ────────────────────────────────────────────────────────
	def submitted_request(self):
		"""A request of company A's employee, proof attached and owned by them, approved."""
		name = self.own()
		fid = self.attach(name)
		frappe.db.set_value("File", fid, "owner", self.emp_user, update_modified=False)
		frappe.set_user(self.hr)
		try:
			ac.decide(name, 1)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1)
		return name, fid

	def claim(self, submit=False):
		from alvoraa_portal.hr_api import _expense_claim_accounts

		company = self.h.company
		etype = ensure_expense_type(company=company)
		accounts = _expense_claim_accounts(company, etype)
		doc = frappe.get_doc({
			"doctype": CLAIM, "employee": self.emp, "company": company,
			"posting_date": frappe.utils.today(), "approval_status": "Draft",
			"currency": frappe.db.get_value("Company", company, "default_currency"), "exchange_rate": 1,
			"payable_account": accounts["payable_account"], "cost_center": accounts["cost_center"],
			"expenses": [{"expense_date": frappe.utils.today(), "expense_type": etype, "amount": 100,
			              "sanctioned_amount": 100, "cost_center": accounts["cost_center"]}]})
		doc.insert(ignore_permissions=True)
		f = frappe.get_doc({"doctype": "File", "file_name": "bill-%s.jpg" % frappe.generate_hash(length=6),
		                    "is_private": 1, "content": _jpeg(120, 90),
		                    "attached_to_doctype": CLAIM, "attached_to_name": doc.name}).insert(ignore_permissions=True)
		frappe.db.set_value("File", f.name, "owner", self.emp_user, update_modified=False)
		if submit:
			doc.reload()
			doc.approval_status = "Approved"
			doc.submit()
		return doc.name, f.name

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def can(self, user, doctype, name, ptype="read"):
		return self.as_user(user, lambda: frappe.has_permission(doctype, ptype, doc=name))

	def listed(self, user, doctype, name):
		return name in self.as_user(user, lambda: frappe.get_list(
			doctype, filters={"name": name}, pluck="name", limit_page_length=0))


class Reading(GuardCase):
	def test_alv636_hr_of_another_company_is_refused_the_request_the_list_and_the_file(self):
		name = self.own()
		fid = self.attach(name)
		self.assertFalse(self.can(self.hr_b, REQUEST, name))
		self.assertFalse(self.listed(self.hr_b, REQUEST, name))
		self.assertFalse(self.can(self.hr_b, "File", fid))
		f = frappe.get_doc("File", fid)
		self.assertFalse(self.as_user(self.hr_b, f.is_downloadable))       # what /private/files asks
		# control: HR of this company
		self.assertTrue(self.can(self.hr, REQUEST, name))
		self.assertTrue(self.listed(self.hr, REQUEST, name))
		self.assertTrue(self.can(self.hr, "File", fid))
		self.assertTrue(self.as_user(self.hr, f.is_downloadable))

	def test_alv636_hr_of_another_company_is_refused_the_claim_its_list_and_its_bill(self):
		name, fid = self.claim()
		self.assertFalse(self.can(self.hr_b, CLAIM, name))
		self.assertFalse(self.listed(self.hr_b, CLAIM, name))
		self.assertFalse(self.can(self.hr_b, "File", fid))
		self.as_user(self.hr_b, lambda: self.refused(
			lambda: expense_evidence.open_evidence(kind="bill", parent=name), "You cannot open that file."))
		# control
		self.assertTrue(self.can(self.hr, CLAIM, name))
		self.assertTrue(self.listed(self.hr, CLAIM, name))
		self.as_user(self.hr, lambda: expense_evidence.open_evidence(kind="bill", parent=name))
		self.assertTrue(frappe.local.response.get("filecontent"))

	def test_a_system_manager_and_a_multi_company_hr_still_see_both_companies(self):
		a, _ = self.claim()
		b_emp = self.h._employee("Bemp", None, company=self.h.other_company)
		b = frappe.get_doc({"doctype": REQUEST, "employee": b_emp, "from_date": self.ord_day(),
		                    "to_date": self.ord_day(), "reason": "Work From Home", "explanation": "x"})
		b.from_date = b.to_date = frappe.utils.add_days(self.day, -9)
		b.insert(ignore_permissions=True)
		own = self.own()
		cxo = self.h._login("cxo", ("System Manager", "HR Manager"))
		multi = self.h._login("multi", ("HR Manager",))
		self.h._employee("Multi", multi)       # a real HR login is an employee too, which is what reads claims
		for company in (self.h.company, self.h.other_company):
			frappe.get_doc({"doctype": "User Permission", "user": multi, "allow": "Company",
			                "for_value": company, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		frappe.clear_cache(user=multi)
		for user in (cxo, multi):
			self.assertTrue(self.can(user, REQUEST, own), user)
			self.assertTrue(self.can(user, REQUEST, b.name), user)
			self.assertTrue(self.listed(user, REQUEST, b.name), user)
			self.assertTrue(self.listed(user, CLAIM, a), user)

	def test_alv636_the_claims_own_approver_outside_their_scope_still_reads_lists_and_decides_it(self):
		"""Architect F1. hr_b looks after company B only; the claim is company A's and names hr_b."""
		frappe.get_doc("User", self.hr_b).add_roles("Expense Approver")
		mine, _ = self.claim()
		other, _ = self.claim()
		frappe.db.set_value(CLAIM, mine, "expense_approver", self.hr_b, update_modified=False)
		self.assertTrue(self.can(self.hr_b, CLAIM, mine))
		self.assertTrue(self.listed(self.hr_b, CLAIM, mine))
		# control: a claim of A that names somebody else stays refused
		self.assertFalse(self.can(self.hr_b, CLAIM, other))
		self.assertFalse(self.listed(self.hr_b, CLAIM, other))
		out = self.as_user(self.hr_b, lambda: hr_api.decide_expense(mine, "approve"))
		self.assertEqual(out["approval_status"], "Approved")
		self.assertEqual(frappe.db.get_value(CLAIM, mine, "docstatus"), 1)

	def test_alv636_round2_hr_cannot_name_itself_approver_to_get_past_the_scope(self):
		"""Reviewer's Blocker: a PUT arrives with the new approver already on the document. The pass
		must read the STORED approver."""
		claim, _ = self.claim()
		doc = frappe.get_doc(CLAIM, claim)
		doc.expense_approver = self.hr_b                       # what the PUT body does
		self.assertFalse(self.as_user(self.hr_b, lambda: doc.has_permission("write")))
		self.assertFalse(self.as_user(self.hr_b, lambda: frappe.has_permission(CLAIM, "write", doc=doc)))
		self.assertNotEqual(frappe.db.get_value(CLAIM, claim, "expense_approver"), self.hr_b)
		self.assertFalse(self.can(self.hr_b, CLAIM, claim))
		self.as_user(self.hr_b, lambda: self.refused(
			lambda: expense_evidence.open_evidence(kind="bill", parent=claim), "You cannot open that file."))
		# a claim that is not saved yet gets no pass either
		fresh = frappe.get_doc({"doctype": CLAIM, "employee": self.emp, "expense_approver": self.hr_b})
		self.assertFalse(expense_evidence.scope_has_permission(fresh, "create", self.hr_b))

	def test_alv636_n1_hr_of_another_company_does_not_list_the_proof_file_rows(self):
		name = self.own()
		fid = self.attach(name)
		claim, bill = self.claim()
		mine = frappe.get_doc({"doctype": "File", "file_name": "own-%s.jpg" % frappe.generate_hash(length=6),
		                       "is_private": 1, "content": _jpeg(50, 40)}).insert(ignore_permissions=True)
		frappe.db.set_value("File", mine.name, "owner", self.hr_b, update_modified=False)

		def rows(user, dt, dn):
			return self.as_user(user, lambda: [r.name for r in _ga(dt, dn)])

		def listed_files(user):
			return self.as_user(user, lambda: frappe.get_list("File", pluck="name", limit_page_length=0))

		self.assertEqual(rows(self.hr_b, REQUEST, name), [])
		self.assertEqual(rows(self.hr_b, CLAIM, claim), [])
		self.assertNotIn(fid, listed_files(self.hr_b))
		self.assertNotIn(bill, listed_files(self.hr_b))
		# control: HR of this company lists them
		self.assertEqual(rows(self.hr, REQUEST, name), [fid])
		self.assertEqual(rows(self.hr, CLAIM, claim), [bill])
		self.assertIn(fid, listed_files(self.hr))
		# every other File is as it was: hr_b's own file is still listed to hr_b
		self.assertIn(mine.name, listed_files(self.hr_b))
		# not narrowed at all: Administrator's clause is empty
		self.assertEqual(expense_evidence.file_query_conditions("Administrator"), "")

	def test_an_hr_login_with_no_company_reads_nothing(self):
		"""Pins decision 2 of the strategy: no Company permission and no active Employee, no rows."""
		name = self.own()
		nobody = self.h._login("nobody", ("HR Manager",))
		self.assertFalse(self.can(nobody, REQUEST, name))
		self.assertFalse(self.listed(nobody, REQUEST, name))

	def test_people_who_are_not_hr_are_not_narrowed_and_administrator_never_is(self):
		name, _ = self.claim()
		doc = frappe.get_doc(CLAIM, name)
		accounts = self.h._login("acc", ("Accounts User",))
		self.assertTrue(expense_evidence.scope_has_permission(doc, "read", accounts))
		self.assertEqual(expense_evidence.scope_query_conditions(accounts, CLAIM), "")
		self.assertTrue(expense_evidence.scope_has_permission(doc, "read", "Administrator"))
		self.assertEqual(expense_evidence.scope_query_conditions("Administrator", CLAIM), "")
		# the employee reads their own request
		own = self.own()
		self.assertTrue(self.can(self.emp_user, REQUEST, own))

	def test_the_decide_door_still_works_for_hr_of_the_company_and_refuses_the_other(self):
		name = self.own()
		self.attach(name)
		frappe.set_user(self.hr_b)
		with self.assertRaises(frappe.PermissionError):
			ac.decide(name, 1)
		frappe.set_user(self.hr)
		self.assertEqual(ac.decide(name, 1)["state"], "approved")
		frappe.set_user("Administrator")


class Keeping(GuardCase):
	def test_alv641_the_employee_cannot_delete_or_move_proof_after_approval(self):
		name, fid = self.submitted_request()
		self.assertFalse(self.can(self.emp_user, "File", fid, "delete"))
		self.assertFalse(self.can(self.emp_user, "File", fid, "write"))
		f = frappe.get_doc("File", fid)
		f.attached_to_name = "somewhere-else"            # what a PUT sends: the new parent is on the doc
		self.assertFalse(self.as_user(self.emp_user, lambda: f.has_permission("write")))
		self.assertTrue(frappe.db.exists("File", fid))

	def test_alv641_the_employee_cannot_delete_or_move_a_bill_after_submit(self):
		name, fid = self.claim(submit=True)
		self.assertEqual(frappe.db.get_value(CLAIM, name, "docstatus"), 1)
		self.assertFalse(self.can(self.emp_user, "File", fid, "delete"))
		self.assertFalse(self.can(self.emp_user, "File", fid, "write"))

	def test_alv641_on_a_draft_the_employee_may_still_delete_and_move(self):
		name = self.own()
		fid = self.attach(name)
		frappe.db.set_value("File", fid, "owner", self.emp_user, update_modified=False)
		self.assertTrue(self.can(self.emp_user, "File", fid, "delete"))
		self.assertTrue(self.can(self.emp_user, "File", fid, "write"))
		bill, bfid = self.claim()
		self.assertTrue(self.can(self.emp_user, "File", bfid, "delete"))

	def test_alv641_n2_the_employee_cannot_add_a_file_to_a_submitted_request_or_claim_but_can_to_a_draft(self):
		name, _ = self.submitted_request()
		claim, _ = self.claim(submit=True)
		draft = self.own()
		draft_claim, _ = self.claim()

		def new_file(dt, dn):
			return frappe.get_doc({"doctype": "File", "file_name": "late.jpg", "is_private": 1,
			                       "attached_to_doctype": dt, "attached_to_name": dn})

		self.assertFalse(self.as_user(self.emp_user, lambda: new_file(REQUEST, name).has_permission("create")))
		self.assertFalse(self.as_user(self.emp_user, lambda: new_file(CLAIM, claim).has_permission("create")))
		# controls: a draft, and HR on the submitted one
		self.assertTrue(self.as_user(self.emp_user, lambda: new_file(REQUEST, draft).has_permission("create")))
		self.assertTrue(self.as_user(self.emp_user, lambda: new_file(CLAIM, draft_claim).has_permission("create")))
		self.assertTrue(self.as_user(self.hr, lambda: new_file(REQUEST, name).has_permission("create")))
		# a file with no parent is untouched (Frappe lets its owner create it)
		own = new_file(None, None)
		own.owner = self.emp_user
		self.assertTrue(self.as_user(self.emp_user, lambda: own.has_permission("create")))

	def test_alv641_hr_may_still_delete_and_the_retention_job_still_deletes(self):
		name, fid = self.submitted_request()
		self.assertTrue(self.can(self.hr, "File", fid, "delete"))
		# Not asserted for Administrator through has_permission: Frappe never asks a hook about
		# Administrator (a break-test showed it), so the real proof is the job's own delete below.
		deleted, failed = expense_evidence._delete_files_of(REQUEST, [name])
		self.assertEqual((deleted, failed), (1, 0))
		self.assertFalse(frappe.db.exists("File", fid))

	def test_alv641_other_files_are_not_touched(self):
		"""A file of the employee's own, on something else, is still theirs to delete."""
		f = frappe.get_doc({"doctype": "File", "file_name": "mine-%s.jpg" % frappe.generate_hash(length=6),
		                    "is_private": 1, "content": _jpeg(60, 40)}).insert(ignore_permissions=True)
		frappe.db.set_value("File", f.name, "owner", self.emp_user, update_modified=False)
		self.assertTrue(self.can(self.emp_user, "File", f.name, "delete"))
		self.assertTrue(self.can(self.emp_user, "File", f.name, "write"))
