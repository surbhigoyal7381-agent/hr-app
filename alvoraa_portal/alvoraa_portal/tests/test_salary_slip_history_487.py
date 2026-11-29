"""ALV-487: a payslip keeps a record of changes made after it is signed off.

WHAT WAS MEASURED BEFORE THIS EXISTED, on 28 Nov 2026 against real PPJ payroll
data: a submitted payslip's `formula` was rewritten through the ordinary save
route, the change was accepted, the amount did not move, and NO history row was
written anywhere. The control in the same run - changing `amount` on the same
row - was refused. Working in ALV-487's comment.

THE TRAP THESE TESTS EXIST FOR. `formula` and `condition` are the `Code`
fieldtype, and `frappe/core/doctype/version/version.py` carries a list it calls
`blacklisted_fields` that names `Code`. Read quickly, that list looks like it
drops Code fields from the history and would make this whole change pointless.
It does not - it only skips the *formatting* step and still records the change.
That is one `if` away from being the other thing, in upstream code we do not
own, so `test_a_rewrite_after_payment_is_recorded_with_who_and_when` reads the
recorded old and new text back rather than only counting rows. If a future
Frappe really does drop Code fields, that test goes red and tells us this
feature is dead, instead of us finding out from an auditor in 2031.
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from alvoraa_portal import salary_slip_history as hist
from alvoraa_portal.hooks import after_install, after_migrate

SLIP = "Salary Slip"
HOOK = "alvoraa_portal.salary_slip_history.after_migrate"


def _forget_it_ever_ran():
	"""Put the site back to how it looks before this release landed.

	Without this the tests measure what some earlier run left behind rather
	than what the code does - which is exactly how ALV-495's real bug slipped
	past its own test.

	CALL IT INSIDE THE TEST, NEVER FROM setUp. Measured 29 Nov 2026 on Frappe
	16.35.0: a Property Setter deleted in `setUp` is gone at the end of `setUp`
	and present again at the start of the test body, on the same connection.
	Whatever restores it, the effect is that a cleanup in `setUp` here silently
	does nothing, and the tests then pass on install leftovers instead of on
	the code.
	"""
	for name in frappe.get_all("Property Setter",
	                           filters={"doc_type": SLIP,
	                                    "property": "track_changes"},
	                           pluck="name"):
		frappe.delete_doc("Property Setter", name, force=True,
		                  ignore_permissions=True)
	frappe.clear_cache(doctype=SLIP)


def _setters():
	return frappe.get_all("Property Setter",
	                      filters={"doc_type": SLIP, "property": "track_changes"},
	                      fields=["name", "value", "doctype_or_field"])


class TestSalarySlipHistory487(IntegrationTestCase):
	def tearDown(self):
		frappe.clear_cache(doctype=SLIP)

	# ---- the hook wiring. ALV-495's lesson: a module in one list and not the
	# other leaves a brand new tenant without it, silently, for ever.

	def test_it_runs_after_every_migrate(self):
		self.assertIn(HOOK, after_migrate)

	def test_it_also_runs_on_a_fresh_install(self):
		self.assertIn(HOOK, after_install, (
			"a site built with `bench install-app` never runs a migrate, so "
			"without this entry a new tenant's payslips keep no history and "
			"nobody ever finds out"))

	# ---- what it actually does

	def test_before_it_runs_a_payslip_keeps_no_history(self):
		"""The negative control. If this ever passes for the wrong reason -
		because something else switched tracking on - every test below proves
		nothing.

		Read from the tables, not from `frappe.get_meta`. Deleting a Property
		Setter does not refresh the cached meta inside the same process, so a
		meta read here reports the value from before the delete. Measured
		29 Nov 2026; it is also why the module's own guard reads the table.
		"""
		_forget_it_ever_ran()
		self.assertEqual(_setters(), [])
		self.assertFalse(frappe.db.get_value("DocType", SLIP, "track_changes"),
		                 "Frappe HR now ships payslip history switched on, so "
		                 "this module may no longer be needed")

	def test_it_switches_change_tracking_on_for_the_whole_doctype(self):
		_forget_it_ever_ran()
		self.assertTrue(hist.after_migrate())
		rows = _setters()
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].value, "1")
		self.assertEqual(rows[0].doctype_or_field, "DocType")
		# The insert path DOES refresh the cached meta, so this is the one
		# place a meta read here means what it says.
		self.assertTrue(frappe.get_meta(SLIP).track_changes,
		                "live meta still says a payslip keeps no history")

	def test_a_stale_setting_saying_off_is_replaced_not_obeyed(self):
		"""Found at review. The guard used to ask only whether a row existed,
		so a setting saying "0" counted as done - tracking stayed off for ever
		on that site, with nothing to say so."""
		from frappe.custom.doctype.property_setter.property_setter import (
			make_property_setter,
		)

		_forget_it_ever_ran()
		make_property_setter(SLIP, None, "track_changes", "0", "Check",
		                     for_doctype=True, validate_fields_for_doctype=False)
		self.assertEqual([r.value for r in _setters()], ["0"])

		self.assertTrue(hist.after_migrate(), "it treated 'off' as already done")
		self.assertEqual([r.value for r in _setters()], ["1"])
		self.assertTrue(frappe.get_meta(SLIP).track_changes)

	def test_running_it_again_writes_nothing(self):
		_forget_it_ever_ran()
		self.assertTrue(hist.after_migrate())
		before = _setters()
		self.assertFalse(hist.after_migrate(), "it wrote a second time")
		self.assertEqual(_setters(), before)
		self.assertTrue(frappe.get_meta(SLIP).track_changes)

	def test_it_is_a_no_op_on_a_site_without_frappe_hr(self):
		"""Install order is not ours to choose."""
		_forget_it_ever_ran()
		real = frappe.db.exists

		def pretend_no_payroll(*args, **kwargs):
			if args[:2] == ("DocType", SLIP):
				return None
			return real(*args, **kwargs)

		frappe.db.exists = pretend_no_payroll
		try:
			self.assertFalse(hist.after_migrate())
		finally:
			frappe.db.exists = real
		self.assertEqual(_setters(), [])

	# ---- the upstream pin

	def test_formula_and_condition_are_still_the_code_fieldtype(self):
		"""If upstream changes these, the end-to-end test below is measuring
		the wrong thing."""
		meta = frappe.get_meta("Salary Detail")
		for field in ("formula", "condition"):
			with self.subTest(field=field):
				df = meta.get_field(field)
				self.assertEqual(df.fieldtype, "Code")
				self.assertTrue(df.allow_on_submit, (
					f"{field} is no longer editable after submission, so the "
					"problem ALV-487 describes has gone away and this module "
					"may no longer be needed"))


class TestSalarySlipHistoryEndToEnd487(IntegrationTestCase):
	"""The one that proves the requirement, on a submitted payslip.

	Everything in the class above proves the setting is applied. This edits a
	paid line on a payslip that is already signed off, and reads the history
	row back.

	WHY `ignore_version=False` IS PASSED. `frappe/model/document.py` sets
	`flags.ignore_version = frappe.in_test` on every save, so INSIDE a test run
	Frappe deliberately writes no history at all. Without that argument this
	test fails for a reason that has nothing to do with us - and it did, which
	is how the reason was found. Production is not in test mode, so passing
	False reproduces exactly what a real save does.
	"""

	def tearDown(self):
		frappe.clear_cache(doctype=SLIP)

	def _a_paid_payslip(self):
		"""One submitted payslip with one paid line, built by hand.

		The same reasoning `fixtures_043.salary_slip` gives: Salary Slip's own
		`validate()` exists to CALCULATE a payslip, and pulls a salary
		structure, an assignment and a payroll period to do it. Nothing here
		tests how a payslip is calculated - what is under test is what happens
		when a line on an already-paid one is edited. `validate` is not run on
		the after-submit save path either, so nothing below depends on it.

		IT MUST NOT USE hrms's OR erpnext's TEST HELPERS. Importing
		`erpnext.setup.doctype.employee.test_employee` runs
		`erpnext/tests/utils.py` at import time, which creates master data
		including a Fiscal Year. In a CI shard where another test has already
		made one, that import throws before this test runs at all - which is
		exactly how this test went red on dev on 29 Nov 2026 after passing on
		its own. No other test in this app imports those modules.
		"""
		component = "ALV487 Provident Fund"
		if not frappe.db.exists("Salary Component", component):
			frappe.get_doc({"doctype": "Salary Component",
			                "salary_component": component,
			                "type": "Deduction",
			                "salary_component_abbr": "A487PF"}).insert(
				ignore_permissions=True)

		slip = frappe.get_doc({
			"doctype": SLIP,
			"start_date": add_days(nowdate(), -60),
			"end_date": add_days(nowdate(), -31),
			"posting_date": add_days(nowdate(), -31),
			"currency": "INR",
			"payroll_frequency": "Monthly",
			"deductions": [{
				"salary_component": component,
				"abbr": "A487PF",
				"amount": 750.0,
				"amount_based_on_formula": 1,
				"formula": "base * 0.12",
				"condition": "base > 0",
			}],
		})
		slip.flags.ignore_validate = True
		slip.insert(ignore_permissions=True, ignore_mandatory=True)
		slip.db_set("docstatus", 1)
		slip.reload()
		self.assertEqual(slip.docstatus, 1)
		return slip

	def test_a_rewrite_after_payment_is_recorded_with_who_and_when(self):
		import json

		# Clear it out FIRST, then let the module apply it. Without this the
		# setting left behind by this app's install is what makes the history
		# appear, and the test passes with the module itself broken - which it
		# did, on the first run.
		_forget_it_ever_ran()
		self.assertEqual(_setters(), [], "the setting was not cleared")
		self.assertTrue(hist.after_migrate(), "the module did not apply it")
		self.assertTrue(frappe.get_meta(SLIP).track_changes)

		slip = self._a_paid_payslip()
		self.assertFalse(
			frappe.get_all("Version", filters={"ref_doctype": SLIP,
			                                   "docname": slip.name}, pluck="name"),
			"this payslip already had history before anything was changed")

		def paid_line(doc):
			return doc.deductions[0]

		paid = paid_line(slip).amount

		# THE CONTROL. The money must still be refused, or anything that goes
		# through below went through for some reason other than allow_on_submit.
		paid_line(slip).amount = 1.0
		with self.assertRaises(frappe.ValidationError):
			slip.save(ignore_version=False)
		slip.reload()
		self.assertEqual(paid_line(slip).amount, paid)

		# THE CLAIM. The working is accepted, the money does not move, and now
		# it is written down.
		for field, was, now in (
			("formula", "base * 0.12", "base * 0.99  # rewritten after payment"),
			("condition", "base > 0", "base > 1  # rewritten after payment"),
		):
			with self.subTest(field=field):
				before = len(frappe.get_all("Version",
				                            filters={"ref_doctype": SLIP,
				                                     "docname": slip.name}))
				row = paid_line(slip)
				self.assertEqual(row.get(field), was)
				row.set(field, now)
				slip.save(ignore_version=False)
				slip.reload()

				self.assertEqual(paid_line(slip).get(field), now)
				self.assertEqual(paid_line(slip).amount, paid,
				                 "the money moved - that is a bigger bug")

				history = frappe.get_all("Version",
				                         filters={"ref_doctype": SLIP,
				                                  "docname": slip.name},
				                         fields=["owner", "data"],
				                         order_by="creation desc")
				self.assertEqual(len(history), before + 1, (
					f"the rewrite of a paid line's {field} was not recorded. "
					"Switching change tracking on is the whole of ALV-487's "
					"fix, so if nothing is written the fix does nothing."))
				self.assertEqual(history[0].owner, frappe.session.user,
				                 "recorded, but not against who did it")

				changes = [c for entry in json.loads(history[0].data).get("row_changed") or []
				           for c in entry[3]]
				self.assertIn([field, was, now], changes,
				              f"history exists but does not hold the old {field}: {changes}")
