"""Slice 097a: the read-only "Your role" card (My profile) and the same role on the scorecard.

What these tests protect, said plainly:

* **The subject comes from the login, never from the request** (SEC-1). Over real
  HTTP, extra `employee` and `designation` fields change nothing.
* **A change of role shows at once and an old role's KRAs are never shown as
  current** (SEC-4, OPS-11). The reader is live and uncached.
* **Goals off drops the KRAs on the server, but the job description stays** (D1).
  `get_my_role` must never carry the Goals gate.
* **Nothing widened**: an Employee Self Service user can read their role through
  this endpoint and still cannot read a Designation through the REST API.
* **The query count is fixed** whatever the number of KRAs or staff (OPS-9).

Synthetic people only, tagged S097. Every test name carries 097a so a bad merge
that drops one is noticed.
"""

import json
import logging
import re
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from hrms.alvoraa_hr_core.role import role_for_employee

from alvoraa_portal import hr_api, my_profile
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_goals.tests.utils import ensure_company
from alvoraa_portal.tests.utils import ensure_warehouse_type

TAG = "S097"
R1, R2 = "S097 Sales Associate", "S097 Store Clerk"
TEMPLATE = "S097 Template"
KRAS = ("S097 Revenue", "S097 Service", "S097 Stock")
SECRET = "S097-SECRET-DESC"


def _company(name, abbr):
	if not frappe.db.exists("Company", name):
		ensure_company()   # an ordinary company must exist first, or ours would be the newest
		ensure_warehouse_type()
		frappe.get_doc({"doctype": "Company", "company_name": name, "abbr": abbr,
		                "default_currency": "INR", "country": "India"}).insert()
	# ensure_company() hands every other test the newest company; keep ours the oldest.
	frappe.db.set_value("Company", name, "creation", "2000-01-01 00:00:00", update_modified=False)
	frappe.db.commit()
	return name


def _kra(title, description=""):
	if not frappe.db.exists("KRA", title):
		frappe.get_doc({"doctype": "KRA", "title": title, "description": description}
		               ).insert(ignore_permissions=True)
	return title


def _template(name, weights, kras=KRAS):
	"""An Appraisal Template with these KRAs and weights, rebuilt each time."""
	for k in kras:
		_kra(k, "About " + k)
	exists = frappe.db.exists("Appraisal Template", name)
	doc = (frappe.get_doc("Appraisal Template", name) if exists
	       else frappe.get_doc({"doctype": "Appraisal Template", "template_title": name}))
	doc.set("goals", [])
	for k, w in zip(kras, weights, strict=False):
		doc.append("goals", {"key_result_area": k, "per_weightage": w})
	doc.flags.ignore_permissions = True
	doc.flags.ignore_mandatory = True
	# Desk refuses a template whose weights are not 100; a wrong total can still
	# reach the portal (older data, a direct write), which is what AC-12 is about.
	doc.flags.ignore_validate = True
	doc.save() if exists else doc.insert()
	return doc.name


def _designation(name, description="", template=None):
	if not frappe.db.exists("Designation", name):
		frappe.get_doc({"doctype": "Designation", "designation_name": name}).insert(ignore_permissions=True)
	frappe.db.set_value("Designation", name, {"description": description,
	                                          "appraisal_template": template}, update_modified=False)
	return name


def _reader_source():
	"""The whole file of the shared reader, so a banned word anywhere in it is seen."""
	import inspect
	import sys

	return inspect.getsource(sys.modules[role_for_employee.__module__])


class _Log:
	"""Reads the security log from its handler, not from a mock of `refuse`."""

	def __enter__(self):
		from hrms.alvoraa_hr_core.access import security_logger
		self.lines = []
		outer = self

		class H(logging.Handler):
			def emit(self, record):
				outer.lines.append(record.getMessage())

		self.h = H(level=logging.DEBUG)
		self.logger = security_logger()
		self.logger.addHandler(self.h)
		return self

	def __exit__(self, *a):
		self.logger.removeHandler(self.h)


class _Base(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company_a = _company("S097 Company A", "S97A")
		cls.company_b = _company("S097 Company B", "S97B")
		cls.emp_user = _user("097.emp", ("Employee",))
		cls.mgr_user = _user("097.mgr", ("Employee",))
		cls.skip_user = _user("097.skip", ("Employee",))
		cls.col_user = _user("097.col", ("Employee",))
		cls.hr_a_user = _user("097.hra", ("HR User", "Employee"))
		cls.hr_b_user = _user("097.hrb", ("HR User", "Employee"))
		cls.skip = _employee("S097Skip", company=cls.company_a, user=cls.skip_user)
		cls.mgr = _employee("S097Mgr", company=cls.company_a, reports_to=cls.skip, user=cls.mgr_user)
		cls.emp = _employee("S097Emp", company=cls.company_a, reports_to=cls.mgr, user=cls.emp_user)
		cls.col = _employee("S097Col", company=cls.company_a, user=cls.col_user)
		cls.hr_a = _employee("S097HrA", company=cls.company_a, user=cls.hr_a_user)
		cls.hr_b = _employee("S097HrB", company=cls.company_b, user=cls.hr_b_user)
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self._features = frappe.conf.get("features")
		frappe.conf["features"] = ["goals"]
		self._template = _template(TEMPLATE, (40, 30, 30))
		self.r1 = _designation(R1, "Greet customers.\nKeep the counter tidy. " + SECRET, self._template)
		self.r2 = _designation(R2, "Look after the stock room.", None)
		self._set_role(self.emp, R1)
		self._clean()

	def tearDown(self):
		frappe.set_user("Administrator")
		if self._features is None:
			frappe.conf.pop("features", None)
		else:
			frappe.conf["features"] = self._features
		self._clean()
		frappe.db.set_value("Employee", self.emp, {"status": "Active", "designation": None},
		                    update_modified=False)
		super().tearDown()

	def _clean(self):
		frappe.db.delete("Appraisal", {"name": ["like", "S097-%"]})
		frappe.db.delete("Appraisee", {"parent": ["like", "S097-%"]})

	def _set_role(self, employee, designation):
		frappe.db.set_value("Employee", employee, "designation", designation, update_modified=False)

	def _appraisal(self, designation, template=TEMPLATE, docstatus=0, name="S097-APR-1"):
		doc = frappe.get_doc({"doctype": "Appraisal", "name": name, "employee": self.emp,
		                      "designation": designation, "appraisal_template": template,
		                      "docstatus": docstatus})
		doc.db_insert()

	def _appraisee(self, designation, template=TEMPLATE, name="S097-CYC-1"):
		frappe.get_doc({"doctype": "Appraisee", "name": "S097-APE-" + name, "parent": name,
		                "parenttype": "Appraisal Cycle", "parentfield": "appraisees",
		                "employee": self.emp, "designation": designation,
		                "appraisal_template": template}).db_insert()

	def _mine(self, user=None):
		frappe.set_user(user or self.emp_user)
		return my_profile.get_my_role()


class TestTheRoleReader097a(_Base):
	def test_097a_the_answer_has_exactly_these_keys_and_nothing_private(self):
		"""AC-1, SEC-3, PRIV-1: four keys, three per-KRA keys, no template name."""
		r = self._mine()
		self.assertEqual(set(r), {"designation", "description", "kras", "weights_ok"})
		self.assertEqual(len(r["kras"]), 3)
		self.assertEqual({tuple(sorted(k)) for k in r["kras"]}, {("description", "title", "weightage")})
		self.assertEqual([k["weightage"] for k in r["kras"]], [40, 30, 30])
		self.assertTrue(r["weights_ok"])
		self.assertNotIn(TEMPLATE, json.dumps(r))

	def test_097a_the_designations_own_template_is_used_when_there_is_no_appraisal(self):
		"""AC-3: the case `kras_for_employee` shows nothing for today."""
		self.assertFalse(frappe.db.exists("Appraisal", {"employee": self.emp}))
		self.assertEqual([k["title"] for k in self._mine()["kras"]], list(KRAS))

	def test_097a_a_same_role_appraisal_supplies_the_template_when_the_designation_has_none(self):
		"""AC-4 and AC-6: Appraisal, then Appraisee."""
		self._set_role(self.emp, R2)
		self._appraisal(R2)
		self.assertEqual(len(self._mine()["kras"]), 3)
		self._clean()
		self._appraisee(R2)
		self.assertEqual(len(self._mine()["kras"]), 3)

	def test_097a_another_roles_or_an_empty_designation_never_supplies_kras(self):
		"""AC-5, SEC-4 (fail closed): the old role's template is not this role's."""
		self._set_role(self.emp, R2)
		for make in (self._appraisal, self._appraisee):
			for other in (R1, "", None):
				with self.subTest(make=make.__name__, other=other):
					self._clean()
					make(other)
					r = self._mine()
					self.assertEqual(r["kras"], [])
					for title in KRAS:
						self.assertNotIn(title, json.dumps(r))

	def test_097a_a_cancelled_appraisal_does_not_supply_kras(self):
		"""D-3: Appraisal is submittable; a cancelled one is not the person's template."""
		self._set_role(self.emp, R2)
		self._appraisal(R2, docstatus=2)
		self.assertEqual(self._mine()["kras"], [])

	def test_097a_no_designation_means_no_role_and_no_template_is_looked_for(self):
		"""AC-8 (D5): an appraisal that exists is not consulted."""
		self._appraisal(R1)
		self._set_role(self.emp, None)
		r = self._mine()
		self.assertEqual((r["designation"], r["description"], r["kras"]), ("", "", []))

	def test_097a_weights_must_add_up_to_100_after_rounding_to_two_places(self):
		"""AC-12 and D-5."""
		for weights, expected in (((40, 30, 20), False), ((40, 30, 30.0), True),
		                          ((33.34, 33.33, 33.33), True), ((33.33, 33.33, 33.33), False)):
			with self.subTest(weights=weights):
				_template(TEMPLATE, weights)
				self.assertEqual(self._mine()["weights_ok"], expected)

	def test_097a_a_template_with_no_kras_gives_an_empty_list(self):
		"""AC-10."""
		_template(TEMPLATE, (), kras=())
		r = self._mine()
		self.assertEqual((r["kras"], r["weights_ok"]), ([], False))
		self.assertIn("Greet customers", r["description"])

	def test_097a_a_changed_role_shows_at_once_and_the_old_roles_kras_are_gone(self):
		"""AC-17, AC-18, SEC-4, OPS-11. Live read, no cache anywhere."""
		self._appraisal(R1)
		first = self._mine()
		self.assertEqual(len(first["kras"]), 3)
		# HR moves the person to R2: JD set, no template of its own.
		self._set_role(self.emp, R2)
		moved = self._mine()
		self.assertEqual(moved["designation"], R2)
		self.assertEqual(moved["description"], "Look after the stock room.")
		self.assertEqual(moved["kras"], [])
		for title in KRAS:
			self.assertNotIn(title, json.dumps(moved))
		# R2 gets a template of its own: it shows at once.
		_designation(R2, "Look after the stock room.", _template("S097 Template 2", (50, 50), KRAS[:2]))
		self.assertEqual(len(self._mine()["kras"]), 2)
		# Back to R1, and an edit of its description in Desk shows on the next call.
		self._set_role(self.emp, R1)
		frappe.db.set_value("Designation", R1, "description", "A new line.", update_modified=False)
		back = self._mine()
		self.assertEqual((back["designation"], back["description"]), (R1, "A new line."))
		self.assertEqual(len(back["kras"]), 3)

	def test_097a_there_is_no_cache_in_the_reader_or_the_endpoint(self):
		"""AC-31, OPS-11."""
		import inspect

		for src in (_reader_source(), inspect.getsource(my_profile.get_my_role)):
			for banned in ("frappe.cache", "redis_cache", "Cache-Control", "cache_for"):
				self.assertNotIn(banned, src)

	def test_097a_it_reads_without_a_read_right_on_the_three_doctypes(self):
		"""SEC-3: the Employee role cannot read these in Desk, and this still works."""
		frappe.set_user(self.emp_user)
		# Stock Appraisal Template is readable by Employee, so it is left out;
		# Designation and KRA are the two an ordinary employee cannot read. If a
		# site ever opens them this fails loudly rather than skipping.
		for dt in ("Designation", "KRA"):
			self.assertFalse(frappe.has_permission(dt, "read"), f"{dt} is now readable by Employee")
		r = my_profile.get_my_role()
		self.assertEqual(r["designation"], R1)
		self.assertEqual(len(r["kras"]), 3)


class TestTheGoalsGate097a(_Base):
	def test_097a_goals_off_drops_the_kras_on_the_server_but_keeps_the_description(self):
		"""AC-7, SEC-5, D1: both the card and the scorecard."""
		frappe.conf["features"] = []
		r = self._mine()
		self.assertNotIn("kras", r)
		self.assertIn("Greet customers", r["description"])
		frappe.set_user(self.mgr_user)
		sc = hr_api.get_employee_scorecard(self.emp)
		self.assertNotIn("kras", sc["role"])
		self.assertIn("Greet customers", sc["role"]["description"])
		self.assertNotIn(KRAS[0], json.dumps(sc["role"]))

	def test_097a_get_my_role_carries_no_feature_gate(self):
		"""D-2 pin. Every function in kra_api is gated and a test pins that; this
		one must NOT be, or a tenant without Goals loses the job description."""
		self.assertIsNone(getattr(my_profile.get_my_role, "__alvoraa_feature__", None))


class TestWhoIsTheSubject097a(_Base):
	def test_097a_a_login_with_no_active_employee_gets_no_employee_not_an_error(self):
		"""AC-15, AC-25, SEC-1, SEC-16."""
		frappe.set_user("Administrator")
		self.assertEqual(my_profile.get_my_role(), {"no_employee": True})
		frappe.db.set_value("Employee", self.emp, "status", "Left", update_modified=False)
		self.assertEqual(self._mine(), {"no_employee": True})

	def test_097a_it_takes_no_arguments(self):
		"""SEC-1: nothing a caller passes can name another person."""
		import inspect

		self.assertEqual(list(inspect.signature(my_profile.get_my_role).parameters), [])
		self._set_role(self.col, R2)
		self.assertEqual(self._mine(self.col_user)["designation"], R2)
		self.assertEqual(self._mine(self.emp_user)["designation"], R1)


class TestARealRequest097a(_Base):
	"""AC-24, AC-26, AC-27 over real HTTP, through `frappe.app.application`.

	A direct Python call cannot show that extra form fields are ignored or that a
	guest is turned away. The request tears down the connection this test holds,
	so the context is rebuilt afterwards.
	"""

	PASSWORD = "S097-" + __import__("secrets").token_hex(8)

	def _get(self, url, user=None, params=None):
		from werkzeug.test import Client

		from frappe.app import application
		from frappe.utils.password import update_password

		site = frappe.local.site
		client = Client(application)
		# A request opens its own database connection, and it would wait for ever
		# on a row this test has changed but not committed.
		frappe.db.commit()
		if user:
			update_password(user, self.PASSWORD)
			frappe.db.set_value("User", user, "last_password_reset_date", nowdate())
			frappe.cache.hdel("alvoraa_password_chosen", user)
			frappe.db.commit()
			r = client.post("/api/method/login", json={"usr": user, "pwd": self.PASSWORD},
			                headers={"Host": site})
			self.assertEqual(r.status_code, 200, "the test login must work or nothing below means anything")
		try:
			r = client.get(url, query_string=params or {}, headers={"Host": site})
			return r.status_code, r.get_data(as_text=True)
		finally:
			frappe.destroy()
			frappe.init(site=site)
			frappe.connect()
			frappe.set_user("Administrator")

	URL = "/api/method/alvoraa_portal.my_profile.get_my_role"

	def test_097a_extra_employee_and_designation_fields_change_nothing(self):
		self._set_role(self.col, R2)
		frappe.db.commit()
		code, body = self._get(self.URL, self.emp_user,
		                       {"employee": self.col, "designation": R2, "employee_id": self.col})
		self.assertEqual(code, 200, body[:200])
		msg = json.loads(body)["message"]
		self.assertEqual(msg["designation"], R1)
		self.assertNotIn("Look after the stock room", body)

	def test_097a_a_guest_gets_a_refusal_and_no_data(self):
		code, body = self._get(self.URL)
		self.assertIn(code, (401, 403))
		self.assertNotIn(SECRET, body)
		self.assertNotIn("message", json.loads(body) if body.startswith("{") else {})

	def test_097a_an_employee_still_cannot_read_a_designation_through_rest(self):
		"""AC-27: the card does not open the three doctypes to the REST API."""
		code, body = self._get("/api/resource/Designation/" + R1, self.emp_user)
		self.assertIn(code, (403, 404), body[:200])
		self.assertNotIn(SECRET, body)


class TestTheScorecard097a(_Base):
	def _both(self, user):
		frappe.set_user(user)
		return hr_api.get_employee_scorecard(self.emp)

	def test_097a_the_direct_manager_and_hr_in_scope_get_the_role(self):
		"""AC-19, AC-20: same shape as the card; existing keys still present."""
		for user in (self.mgr_user, self.hr_a_user):
			with self.subTest(user=user):
				sc = self._both(user)
				self.assertEqual(set(sc["role"]), {"designation", "description", "kras", "weights_ok"})
				self.assertEqual(sc["role"]["designation"], R1)
				for key in ("employee", "goals", "appraisal_history", "monthly_att", "leave_balances"):
					self.assertIn(key, sc)

	def test_097a_everyone_else_is_refused_with_no_role_and_a_line_in_the_security_log(self):
		"""AC-21, SEC-2. The log is read from its handler, not from a mock."""
		for user, rule in ((self.col_user, "089-SEC-5"), (self.skip_user, "089-SEC-5"),
		                   (self.hr_b_user, "SEC-13")):
			with self.subTest(user=user):
				frappe.set_user(user)
				with _Log() as log, self.assertRaises(frappe.PermissionError):
					hr_api.get_employee_scorecard(self.emp)
				self.assertTrue(any(rule in ln for ln in log.lines), (user, log.lines))

	def test_097a_a_left_employee_is_returned_as_before(self):
		"""AC-23: the gate never checked status, and still does not."""
		frappe.db.set_value("Employee", self.emp, "status", "Left", update_modified=False)
		sc = self._both(self.mgr_user)
		self.assertEqual(sc["role"]["designation"], R1)

	def test_097a_a_leaver_or_a_login_with_no_employee_is_refused_and_logged(self):
		"""SEC-16 (security m1): the scorecard's first gate wrote no log line. Read from the handler."""
		frappe.db.set_value("Employee", self.col, "status", "Left", update_modified=False)
		self.addCleanup(frappe.db.set_value, "Employee", self.col, "status", "Active", update_modified=False)
		for user in (self.col_user, _user("097.noemp", ("Employee",))):
			with self.subTest(user=user):
				frappe.set_user(user)
				with _Log() as log, self.assertRaises(frappe.PermissionError):
					hr_api.get_employee_scorecard(self.emp)
				self.assertTrue(any("SEC-16" in ln for ln in log.lines), (user, log.lines))


class TestTheQueryCount097a(_Base):
	def _count(self, fn):
		fn()   # the first call after a write refills Frappe's own caches
		with patch.object(frappe.db, "sql", wraps=frappe.db.sql) as spy:
			fn()
		return spy.call_count

	def test_097a_the_count_is_fixed_for_3_or_12_kras_and_for_a_bigger_company(self):
		"""AC-30, OPS-9. The number is printed so the implementation notes can quote it."""
		frappe.set_user(self.emp_user)
		three = self._count(my_profile.get_my_role)
		many = tuple(f"S097 Extra KRA {i}" for i in range(12))
		_template("S097 Template 12", (10,) * 6 + (5,) * 4 + (10, 10), many)
		_designation(R1, "Greet customers.", "S097 Template 12")
		twelve = self._count(my_profile.get_my_role)
		extra = [_employee(f"S097More{i}", company=self.company_a) for i in range(5)]
		frappe.set_user(self.emp_user)
		bigger = self._count(my_profile.get_my_role)
		for e in extra:
			frappe.db.set_value("Employee", e, "status", "Left", update_modified=False)
		print(f"\n097a get_my_role queries: 3 KRAs={three}, 12 KRAs={twelve}, 5 more staff={bigger}")
		self.assertEqual(three, twelve)
		self.assertEqual(three, bigger)


class TestTheSourceIsHonest097a(FrappeTestCase):
	def test_097a_no_new_ignore_permissions_and_no_real_names_in_shipped_code(self):
		"""SEC-3 (ignore_permissions keyword count) and AC-28 (no prototype sample names)."""
		import inspect

		self.assertNotIn("ignore_permissions", _reader_source())
		self.assertNotIn("ignore_permissions", inspect.getsource(my_profile.get_my_role))
		import os

		here = os.path.dirname(os.path.dirname(__file__))
		for rel in ("public/js/ess/portal.js", "templates/includes/ess/parts/home.html",
		            "translations/en.csv"):
			with open(os.path.join(here, rel), encoding="utf-8") as f:
				text = f.read()
			for name in ("Ravi Kumar", "Sakshi Verma"):
				self.assertNotIn(name, text, rel)
		self.assertIsNone(re.search(r"allow_guest", inspect.getsource(my_profile.get_my_role)))
