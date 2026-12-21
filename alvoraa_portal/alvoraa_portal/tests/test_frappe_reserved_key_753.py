"""ALV-753: a document keeps its internal attributes to itself.

The line comes from scripts/patch_frappe_reserved_key.py, which runs in deploy/Dockerfile and ci.yml. If this
fails, the bench is running a Frappe that was not patched.
"""

import frappe
from frappe.tests.utils import FrappeTestCase


class TestInternalAttributesAreNotTakenFromData(FrappeTestCase):
	KEYS = ("_action", "_doc_before_save", "flags")

	def test_a_new_document_does_not_take_them(self):
		doc = frappe.get_doc({"doctype": "ToDo", "description": "ALV-753", **{k: "from data" for k in self.KEYS}})
		for key in self.KEYS:
			self.assertNotEqual(getattr(doc, key, None), "from data", key)
		self.assertEqual(doc.description, "ALV-753", "control: an ordinary field is taken")

	def test_an_update_does_not_take_them(self):
		doc = frappe.new_doc("ToDo")
		doc.update({"description": "ALV-753", **{k: "from data" for k in self.KEYS}})
		for key in self.KEYS:
			self.assertNotEqual(getattr(doc, key, None), "from data", key)
		self.assertEqual(doc.description, "ALV-753", "control: an ordinary field is taken")
