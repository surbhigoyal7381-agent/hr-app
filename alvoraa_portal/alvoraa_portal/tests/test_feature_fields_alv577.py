"""ALV-577: a feature that is off hides its tab on another app's form.

Employee Documents off -> wave 4 denies Employee Document Type, so the
Documents tab on Employee must not show, or HR gets "Insufficient Permission"
the moment they pick a document type. Turning the feature back on must show
the tab again.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import module_access as ma

FIELDS = [("Employee", "documents_tab"), ("Employee Onboarding", "documents_section")]


def _hidden(doctype, fieldname):
	frappe.clear_cache(doctype=doctype)
	return frappe.get_meta(doctype).get_field(fieldname).hidden


def _drop_setters():
	for doctype, fieldname in FIELDS:
		frappe.db.delete("Property Setter", {"doc_type": doctype, "field_name": fieldname,
		                                     "property": "hidden"})
		frappe.clear_cache(doctype=doctype)


class TestFeatureFields(FrappeTestCase):
	def setUp(self):
		# The fields come from hrms' after_install, so an empty site has them.
		# Fail loudly if not: a missing field would make every check below pass.
		for doctype, fieldname in FIELDS:
			self.assertTrue(frappe.get_meta(doctype).has_field(fieldname),
			                f"{doctype}.{fieldname} is not on this site")
		_drop_setters()

	def tearDown(self):
		_drop_setters()

	def test_off_hides_both_fields(self):
		changed = ma.sync_feature_fields(["hrms", "tenure"])
		self.assertEqual(len(changed["hidden"]), 2)
		for doctype, fieldname in FIELDS:
			self.assertEqual(_hidden(doctype, fieldname), 1, f"{doctype}.{fieldname}")

	def test_on_shows_them_again(self):
		ma.sync_feature_fields(["hrms", "tenure"])
		changed = ma.sync_feature_fields(["hrms", "tenure", "employee_documents"])
		self.assertEqual(len(changed["shown"]), 2)
		for doctype, fieldname in FIELDS:
			self.assertEqual(_hidden(doctype, fieldname), 0, f"{doctype}.{fieldname}")

	def test_second_run_changes_nothing(self):
		ma.sync_feature_fields(["hrms"])
		self.assertEqual(ma.sync_feature_fields(["hrms"]), {"hidden": [], "shown": []})

	def test_on_with_no_setter_writes_nothing(self):
		ma.sync_feature_fields(["hrms", "tenure", "employee_documents"])
		self.assertFalse(frappe.db.exists("Property Setter", {"field_name": "documents_tab",
		                                                      "property": "hidden"}))

	def test_sync_site_runs_the_step(self):
		# The tenant console reaches this only through sync_site.
		self.assertIn("sync_feature_fields", ma.sync_site.__code__.co_names)
