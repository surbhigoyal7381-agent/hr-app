"""Slice 100, D25: the HR Manager gets the two visibility cards, and nothing else on Org Setup.

Over real HTTP, as each role, through the endpoints the screen itself calls
(`get_people_settings`, `set_people_setting`). A card that is merely not drawn is not a
permission. Synthetic people only.
"""
import json

import frappe
from frappe.app import application
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal.tests.test_slice_100_documents import _Slice100

API = "/api/method/alvoraa_portal.people_settings."
WARN = "/api/method/hrms.alvoraa_org_structure.settings.get_visibility_warning"
MGR = "alvoraa_manager_sees_team_details"
POS = "alvoraa_positions_profile_fields"
# MOVED ON PURPOSE by her later answer: the document-types key is no longer in this list. An HR Manager may tick
# the Aadhaar and PAN images in it (test_slice_100_d26 proves that, and that she cannot add any other type).
OTHERS = ("alvoraa_my_profile_fields", "alvoraa_photo_in_emails", "alvoraa_joiner_link_days",
          "alvoraa_leaver_confirm_role")


class TestD25OverHttp(_Slice100):
	def setUp(self):
		super().setUp()
		self.host = {"Host": frappe.local.site}
		self.site = frappe.local.site
		self.pw = frappe.generate_hash(length=16)
		self.logins = (self.hr, self.hr_user_role, self.staff)
		for login in self.logins:
			update_password(login, self.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		self._were = {k: frappe.db.get_default(k) for k in (MGR, POS) + OTHERS}
		self.addCleanup(self._put_back)
		frappe.db.commit()

	def _put_back(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		for k, v in self._were.items():
			frappe.db.set_default(k, v or "")
		frappe.db.delete("Version", {"ref_doctype": "DefaultValue", "docname": ["in", list(self._were)],
		                             "owner": ["in", list(self.logins)]})
		frappe.db.commit()

	def _client(self, login):
		c = Client(application)
		r = c.post("/api/method/login", headers=self.host, data={"usr": login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the test login must work or every refusal here means nothing")
		return c

	def _post(self, login, name, **data):
		from alvoraa_portal.tests.test_slice_100_http import TestTheDoorOverHttp as H
		c = self._client(login)
		tok = H.token(self, c)
		r = c.post(API + name, headers={**self.host, "X-Frappe-CSRF-Token": tok}, data=data)
		frappe.db.rollback()
		return r

	def _get(self, login, url, **q):
		r = self._client(login).get(url, headers=self.host, query_string=q)
		frappe.db.rollback()
		return r

	def test_slice100_d25_hr_manager_reads_only_the_two_cards_and_saves_with_her_own_name(self):
		r = self._get(self.hr, API + "get_people_settings")
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:200])
		card = json.loads(r.get_data(as_text=True))["message"]
		self.assertEqual(card["visibility_only"], 1)
		# "document_types" is in her reply on purpose since the D26 answer: the Aadhaar and PAN group needs the saved list.
		for gone in ("notice_text", "hr_contact_phone", "leaver_confirm_role", "link_days"):
			self.assertNotIn(gone, card)
		self.assertEqual(self._get(self.hr, WARN, key=MGR).status_code, 200)
		org = __import__("hrms.alvoraa_org_structure.settings", fromlist=["x"])
		for key in (MGR, POS):
			frappe.db.set_default(key, "")
			frappe.db.commit()
			r = self._post(self.hr, "set_people_setting", key=key, value="date_of_birth",
			               warning_version=org.WARNING_VERSION, audience_shown=org.audience_count(key))
			self.assertEqual(r.status_code, 200, f"{key}: {r.get_data(as_text=True)[:200]}")
			self.assertEqual(frappe.db.get_default(key), "date_of_birth")
			v = frappe.get_all("Version", filters={"ref_doctype": "DefaultValue", "docname": key},
			                   fields=["owner", "data"], order_by="creation desc", limit=1)[0]
			self.assertEqual(v.owner, self.hr, "the record must carry her own login")
			self.assertIn("private_added", v.data)

	def test_slice100_d25_hr_manager_is_still_refused_every_other_key_and_nothing_changes(self):
		for key in OTHERS:
			before = frappe.db.get_default(key)
			r = self._post(self.hr, "set_people_setting", key=key, value="1")
			self.assertEqual(r.status_code, 403, f"{key}: {r.status_code} {r.get_data(as_text=True)[:150]}")
			self.assertEqual(frappe.db.get_default(key), before, f"{key} changed")

	def test_slice100_d25_hr_user_without_hr_manager_is_refused_both_cards(self):
		for key in (MGR, POS):
			r = self._post(self.hr_user_role, "set_people_setting", key=key, value="cell_number")
			self.assertEqual(r.status_code, 403, f"{key}: {r.status_code}")
			self.assertNotEqual(frappe.db.get_default(key), "cell_number")
		self.assertEqual(self._get(self.hr_user_role, API + "get_people_settings").status_code, 403)
		self.assertEqual(self._get(self.hr_user_role, WARN, key=MGR).status_code, 403)

	def test_slice100_d25_an_ordinary_employee_reaches_neither_card(self):
		for key in (MGR, POS):
			r = self._post(self.staff, "set_people_setting", key=key, value="cell_number")
			self.assertEqual(r.status_code, 403, f"{key}: {r.status_code}")
			self.assertNotEqual(frappe.db.get_default(key), "cell_number")
		self.assertEqual(self._get(self.staff, API + "get_people_settings").status_code, 403)
		self.assertEqual(self._get(self.staff, WARN, key=MGR).status_code, 403)
