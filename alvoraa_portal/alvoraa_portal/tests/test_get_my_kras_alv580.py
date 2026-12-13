"""ALV-580: `kra_api.get_my_kras` answers for the caller only.

It used to take an `employee` argument from the browser and answer for ANY
employee, so a signed-in colleague could read another person's template name and
KRAs. There is no argument now, and the caller must be an ACTIVE employee.

Self-contained on purpose (own people, own helpers) so this commit can be
reverted without touching any other test.
"""

import json

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from alvoraa_portal import kra_api
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_goals.tests.utils import ensure_company
from alvoraa_portal.tests.utils import ensure_warehouse_type

COMPANY = "S580 Company"
URL = "/api/method/alvoraa_portal.kra_api.get_my_kras"
ROLE = "S580 Role"


class TestGetMyKras580(FrappeTestCase):
	PASSWORD = "S580-" + __import__("secrets").token_hex(8)

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("Company", COMPANY):
			ensure_company()   # an ordinary company must exist first, or ours would be the newest
			ensure_warehouse_type()
			frappe.get_doc({"doctype": "Company", "company_name": COMPANY, "abbr": "S580",
			                "default_currency": "INR", "country": "India"}).insert()
		# ensure_company() hands every other test the newest company; keep ours the oldest.
		frappe.db.set_value("Company", COMPANY, "creation", "2000-01-01 00:00:00", update_modified=False)
		frappe.db.commit()
		cls.a_user = _user("580.a", ("Employee",))
		cls.b_user = _user("580.b", ("Employee",))
		cls.a = _employee("S580A", company=COMPANY, user=cls.a_user)
		cls.b = _employee("S580B", company=COMPANY, user=cls.b_user)
		for k in ("S580 Alpha",):
			if not frappe.db.exists("KRA", k):
				frappe.get_doc({"doctype": "KRA", "title": k}).insert(ignore_permissions=True)
		# Since ALV-666 the KRA list uses the role card's rule: a template counts only from a record made for the
		# person's CURRENT role. So B holds a role, and B's appraisal below is for that same role.
		if not frappe.db.exists("Designation", ROLE):
			frappe.get_doc({"doctype": "Designation", "designation_name": ROLE}).insert(ignore_permissions=True)
		frappe.db.set_value("Employee", cls.b, "designation", ROLE, update_modified=False)
		if not frappe.db.exists("Appraisal Template", "S580 Template"):
			t = frappe.get_doc({"doctype": "Appraisal Template", "template_title": "S580 Template",
			                    "goals": [{"key_result_area": "S580 Alpha", "per_weightage": 100}]})
			t.insert(ignore_permissions=True)
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self._features = frappe.conf.get("features")
		frappe.conf["features"] = ["goals"]
		# B has an appraisal on the template; A has nothing. So an answer that
		# names the template for A can only have come from B's record.
		frappe.db.delete("Appraisal", {"name": ["like", "S580-%"]})
		frappe.get_doc({"doctype": "Appraisal", "name": "S580-APR-B", "employee": self.b,
		                "designation": ROLE, "appraisal_template": "S580 Template", "docstatus": 0}).db_insert()
		frappe.db.set_value("Employee", self.a, "status", "Active", update_modified=False)

	def tearDown(self):
		frappe.set_user("Administrator")
		if self._features is None:
			frappe.conf.pop("features", None)
		else:
			frappe.conf["features"] = self._features
		frappe.db.delete("Appraisal", {"name": ["like", "S580-%"]})
		frappe.db.set_value("Employee", self.a, "status", "Active", update_modified=False)
		super().tearDown()

	def test_580_there_is_no_employee_argument(self):
		import inspect

		self.assertEqual(list(inspect.signature(kra_api.get_my_kras).parameters), [])

	def test_580_the_caller_gets_their_own_answer_as_a_plain_employee_id(self):
		"""Also proves the no-argument path works: it used to hand a whole dict on."""
		frappe.set_user(self.b_user)
		r = kra_api.get_my_kras()
		self.assertEqual(r["employee"], self.b)
		self.assertEqual(r["template"], "S580 Template")
		self.assertEqual([k["title"] for k in r["kras"]], ["S580 Alpha"])

	def test_580_a_left_employee_with_a_live_login_gets_nothing(self):
		frappe.db.set_value("Employee", self.a, "status", "Left", update_modified=False)
		frappe.set_user(self.a_user)
		with self.assertRaises(frappe.ValidationError):
			kra_api.get_my_kras()

	def test_580_over_http_a_posted_employee_id_is_ignored(self):
		"""A signed in as A asks for B: the answer is A's (no template), never B's."""
		from werkzeug.test import Client

		from frappe.app import application
		from frappe.utils.password import update_password

		site = frappe.local.site
		update_password(self.a_user, self.PASSWORD)
		frappe.db.set_value("User", self.a_user, "last_password_reset_date", nowdate())
		frappe.cache.hdel("alvoraa_password_chosen", self.a_user)
		frappe.db.commit()
		client = Client(application)
		try:
			r = client.post("/api/method/login", json={"usr": self.a_user, "pwd": self.PASSWORD},
			                headers={"Host": site})
			self.assertEqual(r.status_code, 200)
			r = client.get(URL, query_string={"employee": self.b}, headers={"Host": site})
			body = r.get_data(as_text=True)
		finally:
			frappe.destroy()
			frappe.init(site=site)
			frappe.connect()
			frappe.set_user("Administrator")
		self.assertEqual(r.status_code, 200, body[:300])
		msg = json.loads(body)["message"]
		self.assertEqual(msg["employee"], self.a)
		self.assertIsNone(msg["template"])
		self.assertNotIn("S580 Template", body)
		self.assertNotIn("S580 Alpha", body)
