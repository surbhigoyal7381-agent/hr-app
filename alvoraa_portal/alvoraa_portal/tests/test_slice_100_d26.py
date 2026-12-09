"""Slice 100, D26: the Aadhaar and PAN images as a private tick on the Positions door.

One stored value (the document-types key) holds the tick whether it is made in the Positions
dialog or in the document picker, so the two controls cannot disagree. These tests prove the
server half: the warning, the recount, the audit row, the standing line, and who is refused.
The dialog and the picker are proved in portal_visibility_100_test.js. Synthetic data only.
"""
import json

import frappe
from frappe.app import application
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal import people_settings
from alvoraa_portal.tests.fixtures_045 import own_user
from alvoraa_portal.tests.test_slice_100_documents import _Slice100

DOCS = "alvoraa_positions_document_types"
POS = "alvoraa_positions_profile_fields"
AADHAAR = "S100d26 Aadhaar card"
PASSPORT = "S100d26 Passport"
SET = "/api/method/alvoraa_portal.people_settings.set_people_setting"
WARN = "/api/method/hrms.alvoraa_org_structure.settings.get_visibility_warning"


class TestD26PrivateDocuments(_Slice100):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.approver = own_user("s100d26appr", ("Employee", "Leave Approver", "Expense Approver"))
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		self._org = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])
		for name in (AADHAAR, PASSPORT):
			if not frappe.db.exists("Employee Document Type", name):
				frappe.get_doc({"doctype": "Employee Document Type", "document_type_name": name,
				                "category": "Identity", "collect_from": "Employee"}).insert(ignore_permissions=True)
		self._were = {k: frappe.db.get_default(k) for k in (DOCS, POS)}
		frappe.db.set_default(DOCS, "")
		frappe.db.set_default(POS, "")
		self.addCleanup(self._put_back)
		frappe.db.commit()

	def _put_back(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		for k, v in self._were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "docname": ["in", [DOCS, POS]], "owner": ["in", ["Administrator", self.hr]]})
		for name in (AADHAAR, PASSPORT):
			frappe.delete_doc("Employee Document Type", name, force=True, ignore_permissions=True)
		frappe.db.commit()

	def _tick(self, value, version=None, shown="live"):
		if shown == "live":
			shown = self._org.audience_count(DOCS)
		return self._org.set_cover_setting(DOCS, value, version, shown)

	def test_slice100_d26_the_server_knows_which_types_are_aadhaar_or_pan(self):
		got = self._org.private_document_types()
		self.assertIn(AADHAAR, got)
		self.assertNotIn(PASSPORT, got, "only Aadhaar and PAN, nothing else, is a private image")
		self.assertIn(AADHAAR, people_settings.get_people_settings()["private_document_types"])

	def test_slice100_d26_check1_a_private_image_tick_needs_the_warning_the_recount_and_writes_the_audit_row(self):
		with self.assertRaises(frappe.PermissionError):
			self._tick(AADHAAR)
		self.assertFalse(frappe.db.get_default(DOCS), "saved without the warning")
		with self.assertRaises(frappe.PermissionError):
			self._tick(AADHAAR, self._org.WARNING_VERSION, shown="999")
		self.assertFalse(frappe.db.get_default(DOCS), "saved with a wrong count")
		with self.assertRaises(frappe.PermissionError):
			self._tick(AADHAAR, self._org.WARNING_VERSION, shown=None)
		self._tick(AADHAAR, self._org.WARNING_VERSION)
		self.assertEqual(frappe.db.get_default(DOCS), AADHAAR)
		v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": DOCS},
		                   fields=["owner", "data"], order_by="creation desc", limit=1)[0]
		rec = json.loads(v.data)
		self.assertEqual(rec["private_added"], [AADHAAR])
		self.assertEqual(rec["warning_version"], self._org.WARNING_VERSION)
		self.assertIn("audience", rec)
		self.assertEqual(v.owner, "Administrator", "the row names who widened access")

	def _last_record(self):
		v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": DOCS},
		                   fields=["data"], order_by="creation desc", limit=1)[0]
		return json.loads(v.data)

	def test_slice100_d39_every_new_document_type_needs_the_generic_warning_and_lands_in_the_record(self):
		"""D39: a type we do not recognise (not Aadhaar, not PAN) is no longer ticked for free."""
		with self.assertRaises(frappe.PermissionError):
			self._tick(PASSPORT)
		with self.assertRaises(frappe.PermissionError):
			self._tick(PASSPORT, "100-1")  # the old wording's version is not the card's wording now
		with self.assertRaises(frappe.PermissionError):
			self._tick(PASSPORT, self._org.WARNING_VERSION, shown="999")
		self.assertFalse(frappe.db.get_default(DOCS), "saved without the warning")
		self._tick(PASSPORT, self._org.WARNING_VERSION)
		self.assertEqual(frappe.db.get_default(DOCS), PASSPORT)
		rec = self._last_record()
		self.assertEqual(rec["other_added"], [PASSPORT])
		self.assertEqual(rec["private_added"], [], "nothing recognised, so the standing line has no new chooser")
		self.assertEqual(rec["warning_version"], self._org.WARNING_VERSION)
		self.assertIn("audience", rec)

	def test_slice100_d39_a_mixed_tick_records_the_recognised_and_the_rest_apart(self):
		self._tick(f"{PASSPORT},{AADHAAR}", self._org.WARNING_VERSION)
		rec = self._last_record()
		self.assertEqual(rec["private_added"], [AADHAAR])
		self.assertEqual(rec["other_added"], [PASSPORT])

	def test_slice100_d39_only_a_new_tick_warns_an_untick_or_a_kept_type_does_not(self):
		self._tick(PASSPORT, self._org.WARNING_VERSION)
		self._tick("")  # un-tick: nothing is newly shown
		self.assertEqual(frappe.db.get_default(DOCS), "")
		self._tick(PASSPORT, self._org.WARNING_VERSION)
		self._tick(f"{PASSPORT},{AADHAAR}", self._org.WARNING_VERSION)
		self.assertEqual(self._last_record()["other_added"], [], "Passport was already ticked, so it is not new")

	def test_slice100_d26_check3_both_controls_read_one_value_so_they_cannot_disagree(self):
		self._tick(f"{PASSPORT},{AADHAAR}", self._org.WARNING_VERSION)
		card = people_settings.get_people_settings()
		self.assertEqual({d["name"] for d in card["document_types"]}, {PASSPORT, AADHAAR},
		                 "the picker reads this list")
		stand = card["visibility_standing"][POS]
		self.assertEqual(stand["private"], [AADHAAR], "the Positions card standing line reads the same list")
		self.assertTrue(stand["by"])
		# Un-tick it in the picker: the Positions card loses the line too. No second value to forget.
		self._tick(PASSPORT)
		card = people_settings.get_people_settings()
		self.assertIsNone(card["visibility_standing"][POS], "the standing line went with the tick")
		self.assertNotIn(AADHAAR, {d["name"] for d in card["document_types"]})

	def test_slice100_d26_the_standing_line_also_counts_a_private_field_ticked_beside_it(self):
		self._org.set_cover_setting(POS, "date_of_birth", self._org.WARNING_VERSION, self._org.audience_count(POS))
		self._tick(AADHAAR, self._org.WARNING_VERSION)
		stand = people_settings.get_people_settings()["visibility_standing"][POS]
		self.assertEqual(stand["private"], ["date_of_birth", AADHAAR])

	def _http(self, user, method, url, **data):
		pw = frappe.generate_hash(length=16)
		update_password(user, pw)
		frappe.db.set_value("User", user, "last_password_reset_date", nowdate())
		frappe.db.commit()
		host = {"Host": frappe.local.site}
		c = Client(application)
		self.assertEqual(c.post("/api/method/login", headers=host, data={"usr": user, "pwd": pw}).status_code, 200)
		if method == "get":
			r = c.get(url, headers=host, query_string=data)
		else:
			from alvoraa_portal.tests.test_slice_100_http import TestTheDoorOverHttp as H
			self.host = host
			r = c.post(url, headers={**host, "X-Frappe-CSRF-Token": H.token(self, c)}, data=data)
		frappe.db.rollback()
		return r

	def test_slice100_d26_check4_the_hr_manager_ticks_the_images_only_and_nobody_else_below_her_reaches_them_over_http(self):
		"""Her later answer: the HR Manager may tick the Aadhaar and PAN images, with the same warning, version, recount and
		audit row. She may not add any other document type. An HR User, an employee and an approver-role user reach neither."""
		ok = dict(warning_version=self._org.WARNING_VERSION, audience_shown=self._org.audience_count(DOCS))
		r = self._http(self.hr, "post", SET, key=DOCS, value=AADHAAR)
		self.assertEqual(r.status_code, 403, "no warning version: refused")
		self.assertFalse(frappe.db.get_default(DOCS))
		r = self._http(self.hr, "post", SET, key=DOCS, value=PASSPORT, **ok)
		self.assertEqual(r.status_code, 403, "an everyday type is not hers to add")
		self.assertFalse(frappe.db.get_default(DOCS))
		r = self._http(self.hr, "post", SET, key=DOCS, value=AADHAAR, **ok)
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:200])
		self.assertEqual(frappe.db.get_default(DOCS), AADHAAR)
		v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": DOCS},
		                   fields=["owner", "data"], order_by="creation desc", limit=1)[0]
		self.assertEqual(v.owner, self.hr, "the record carries the HR Manager's own login")
		self.assertIn("private_added", v.data)
		frappe.db.set_default(DOCS, f"{PASSPORT},{AADHAAR}")
		frappe.db.commit()
		r = self._http(self.hr, "post", SET, key=DOCS, value=AADHAAR, **ok)
		self.assertEqual(r.status_code, 403, "dropping an everyday type is not hers either")
		self.assertEqual(self._http(self.hr, "get", WARN, key=DOCS).status_code, 200)
		for label, user in (("HR User", self.hr_user_role), ("employee", self.staff), ("approver-manager", self.approver)):
			frappe.db.set_default(DOCS, "")
			frappe.db.commit()
			r = self._http(user, "post", SET, key=DOCS, value=AADHAAR, **ok)
			self.assertEqual(r.status_code, 403, f"{label}: {r.status_code} {r.get_data(as_text=True)[:120]}")
			self.assertFalse(frappe.db.get_default(DOCS), f"{label} changed the images")
			self.assertEqual(self._http(user, "get", WARN, key=DOCS).status_code, 403, label)
