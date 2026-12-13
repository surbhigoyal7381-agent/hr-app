"""Slice 095, pieces 1 and 2: the rules of an advance or a loan, in the document.

Every rule here is tested through the DOCUMENT (a plain `insert` or `submit` as a given
login, which is what Desk, REST and Data Import all do) and, for the send, through the
portal's own call. A rule that only the portal call meets is a door that lets Desk skip it.

Numbers (spec section 11): Ramesh, base 20,000, limit 30% = 6,000; a 30,000 loan over 6
months at 12%; Anil Mehta approves.
"""


import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_months, cint, flt, get_first_day, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_095 as fx


class RuleCase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.w = fx.build()

	def setUp(self):
		frappe.set_user("Administrator")
		fx.clear_advances(self.w.e1, self.w.e2, self.w.e3, self.w.la)
		fx.pay(self.w.e1, fx.COMPANY_A, 20000)
		fx.dtc_policy()
		fx.policy(fx.COMPANY_B)

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.clear_advances(self.w.e1, self.w.e2, self.w.e3, self.w.la)

	def send(self, user, kind="Advance", reason="Medical", amount=5000, months=None):
		frappe.set_user(user)
		return al.send_request(kind, reason, amount, months)

	def refused(self, fn, text=None, exc=frappe.ValidationError):
		with self.assertRaises(exc) as cm:
			fn()
		if text:
			self.assertIn(text, str(cm.exception))
		return str(cm.exception)

	def stored(self, name, *fields):
		return frappe.db.get_value("Employee Advance", name, list(fields), as_dict=len(fields) > 1) \
			if len(fields) > 1 else frappe.db.get_value("Employee Advance", name, fields[0])

	def approve(self, name, user=None, amount=None, months=None):
		frappe.set_user(user or self.w.la_user)
		doc = frappe.get_doc("Employee Advance", name)
		if amount is not None:
			doc.advance_amount = amount
		if months is not None:
			doc.alvoraa_months = months
		doc.save()
		doc.submit()
		return doc

	def accept(self, name):
		"""The borrower's own Accept (9 Dec 2026): until then HR can do nothing on an approved request.
		Slice 176: accepting starts NO deduction, so there is nothing to switch off here any more."""
		user = frappe.db.get_value("Employee", frappe.db.get_value("Employee Advance", name, "employee"), "user_id")
		frappe.set_user(user)
		return al.accept_request(name)
