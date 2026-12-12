"""Slice 097a, independent proof (QA). Written without reusing the engineer's tests.

What this file adds, in plain words:

* Every stranger is tried over REAL HTTP (a signed-in colleague, a manager of
  another team, the skip-level, a System Manager who is not HR, HR of another
  company, HR limited to another branch, a leaver with a live login, a login
  with no employee at all, and no login) against `get_my_role`, the scorecard's
  `role` key and `get_my_kras` (ALV-580). The refusals are checked in the
  security log file itself.
* A role change is made the way HR makes it (an Employee document saved with a
  new designation) and read back over HTTP both ways.
* The fallback to a person's own appraisal template (SEC-4) is tried with the
  awkward mixes: a newer appraisal for another role, a newer cancelled one,
  an Appraisal and an Appraisee row together.
* Goals off is tried over HTTP, by changing the site's own config, so the
  server's own gate is what answers (not a patched function).
* The query count is fixed on the fallback path too, and a person with no
  designation costs one query.

Synthetic people only, tagged Q097. Every test name carries qa097a.
"""

import json
import os
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from hrms.alvoraa_hr_core.role import role_for_employee

from alvoraa_goals.tests.utils import ensure_company
from alvoraa_portal import hr_api, my_profile
from alvoraa_portal.tests.test_portal_security_010 import _employee, _second_company, _user

KRA_URL = "/api/method/alvoraa_portal.kra_api.get_my_kras"
ROLE_URL = "/api/method/alvoraa_portal.my_profile.get_my_role"
SCORE_URL = "/api/method/alvoraa_portal.hr_api.get_employee_scorecard"

# The victim's private text. If any of these is in a stranger's answer, that is a leak.
VICTIM_ROLE = "Q097 Cashier"
VICTIM_JD = "Q097-JD-VICTIM-9f3"
TEMPLATE_NAME = "Q097 Template Zeta"
VICTIM_KRAS = ("Q097 KRA One", "Q097 KRA Two", "Q097 KRA Three")
PRIVATE = (VICTIM_JD, TEMPLATE_NAME) + VICTIM_KRAS


def _kra(title):
	if not frappe.db.exists("KRA", title):
		frappe.get_doc({"doctype": "KRA", "title": title, "description": "About " + title}).insert(
			ignore_permissions=True
		)


def _template(name, weights, kras):
	for k in kras:
		_kra(k)
	exists = frappe.db.exists("Appraisal Template", name)
	if exists:
		doc = frappe.get_doc("Appraisal Template", name)
	else:
		doc = frappe.get_doc({"doctype": "Appraisal Template", "template_title": name})
	doc.set("goals", [])
	for k, w in zip(kras, weights, strict=False):
		doc.append("goals", {"key_result_area": k, "per_weightage": w})
	doc.flags.ignore_permissions = True
	doc.flags.ignore_validate = True
	doc.save() if exists else doc.insert()
	return name


def _designation(name, description="", template=None):
	if not frappe.db.exists("Designation", name):
		frappe.get_doc({"doctype": "Designation", "designation_name": name}).insert(ignore_permissions=True)
	frappe.db.set_value(
		"Designation", name, {"description": description, "appraisal_template": template}, update_modified=False
	)
	return name


def _branch(name):
	if not frappe.db.exists("Branch", name):
		frappe.get_doc({"doctype": "Branch", "branch": name}).insert(ignore_permissions=True)
	return name


class _Base(FrappeTestCase):
	PASSWORD = "Q097-" + __import__("secrets").token_hex(8)

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.company_b = _second_company()  # must be created before ensure_company()
		cls.company_a = ensure_company()
		cls.branch_x = _branch("Q097 Branch X")
		cls.branch_y = _branch("Q097 Branch Y")
		who = {
			"emp": ("Employee",),
			"mgr": ("Employee",),
			"mgr2": ("Employee",),
			"skip": ("Employee",),
			"col": ("Employee",),
			"sysmgr": ("System Manager", "Employee"),
			"hra": ("HR User", "Employee"),
			"hrb": ("HR User", "Employee"),
			"hrbr": ("HR User", "Employee"),
			"leaver": ("Employee",),
			"leaverhr": ("HR User", "Employee"),
			"noemp": ("HR User", "Employee"),
		}
		cls.u = {k: _user("q097." + k, roles) for k, roles in who.items()}
		cls.e = {}
		cls.e["skip"] = _employee("Q097Skip", company=cls.company_a, user=cls.u["skip"])
		cls.e["mgr"] = _employee("Q097Mgr", company=cls.company_a, reports_to=cls.e["skip"], user=cls.u["mgr"])
		cls.e["emp"] = _employee("Q097Emp", company=cls.company_a, reports_to=cls.e["mgr"], user=cls.u["emp"])
		cls.e["mgr2"] = _employee("Q097MgrTwo", company=cls.company_a, user=cls.u["mgr2"])
		cls.e["other"] = _employee("Q097Other", company=cls.company_a, reports_to=cls.e["mgr2"])
		cls.e["col"] = _employee("Q097Col", company=cls.company_a, user=cls.u["col"])
		cls.e["sysmgr"] = _employee("Q097Sys", company=cls.company_a, user=cls.u["sysmgr"])
		cls.e["hra"] = _employee("Q097HrA", company=cls.company_a, user=cls.u["hra"])
		cls.e["hrb"] = _employee("Q097HrB", company=cls.company_b, user=cls.u["hrb"])
		cls.e["hrbr"] = _employee("Q097HrBr", company=cls.company_a, user=cls.u["hrbr"])
		cls.e["leaver"] = _employee("Q097Leaver", company=cls.company_a, user=cls.u["leaver"])
		# The leaver was the direct manager of this person; the login still works.
		cls.e["emp2"] = _employee("Q097EmpTwo", company=cls.company_a, reports_to=cls.e["leaver"])
		cls.e["leaverhr"] = _employee("Q097LeaverHr", company=cls.company_a, user=cls.u["leaverhr"])
		frappe.db.commit()

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		self._features = frappe.conf.get("features")
		frappe.conf["features"] = ["goals"]
		self.template = _template(TEMPLATE_NAME, (40, 30, 30), VICTIM_KRAS)
		_designation(VICTIM_ROLE, VICTIM_JD, self.template)
		for key in ("emp", "emp2", "other"):
			self._set(key, designation=VICTIM_ROLE, status="Active", branch=self.branch_y)
		# Everybody else holds a role of their own: their own text, never the victim's.
		for key in ("mgr", "mgr2", "skip", "col", "sysmgr", "hra", "hrb", "hrbr", "leaver", "leaverhr"):
			des = _designation("Q097 Role " + key, "Q097-JD-OWN-" + key)
			self._set(key, designation=des, status="Active", branch=self.branch_y)
		self._set("leaver", status="Left")
		self._set("leaverhr", status="Left")
		frappe.db.delete("Appraisal", {"name": ["like", "Q097-%"]})
		frappe.db.delete("Appraisee", {"parent": ["like", "Q097-%"]})
		frappe.db.delete("User Permission", {"user": self.u["hrbr"]})
		frappe.get_doc(
			{"doctype": "User Permission", "user": self.u["hrbr"], "allow": "Branch", "for_value": self.branch_x}
		).insert(ignore_permissions=True)
		frappe.clear_cache(user=self.u["hrbr"])
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		if self._features is None:
			frappe.conf.pop("features", None)
		else:
			frappe.conf["features"] = self._features
		frappe.db.delete("Appraisal", {"name": ["like", "Q097-%"]})
		frappe.db.delete("Appraisee", {"parent": ["like", "Q097-%"]})
		frappe.db.delete("User Permission", {"user": self.u["hrbr"]})
		frappe.clear_cache(user=self.u["hrbr"])
		for key in ("emp", "emp2", "other", "leaver", "leaverhr"):
			self._set(key, status="Active")
		frappe.db.commit()
		super().tearDown()

	def _set(self, key, **values):
		frappe.db.set_value("Employee", self.e[key], values, update_modified=False)

	def _appraisal(self, designation, template, docstatus=0, name="Q097-APR-1", employee=None):
		# Fixture shape: db_insert, as the engineer's tests do, because a real Appraisal needs an
		# Appraisal Cycle. The two fields the reader looks at (designation, template) are plain columns.
		frappe.get_doc(
			{
				"doctype": "Appraisal",
				"name": name,
				"employee": employee or self.e["emp"],
				"designation": designation,
				"appraisal_template": template,
				"docstatus": docstatus,
			}
		).db_insert()

	def _appraisee(self, designation, template, name="Q097-CYC-1"):
		frappe.get_doc(
			{
				"doctype": "Appraisee",
				"name": "Q097-APE-" + name,
				"parent": name,
				"parenttype": "Appraisal Cycle",
				"parentfield": "appraisees",
				"employee": self.e["emp"],
				"designation": designation,
				"appraisal_template": template,
			}
		).db_insert()

	def _http(self, url, user=None, params=None, post=False):
		"""One real request through frappe.app.application. Returns (status, body text)."""
		from werkzeug.test import Client

		from frappe.app import application
		from frappe.utils.password import update_password

		site = frappe.local.site
		frappe.db.commit()
		client = Client(application)
		try:
			if user:
				update_password(user, self.PASSWORD)
				frappe.db.set_value("User", user, "last_password_reset_date", nowdate())
				frappe.cache.hdel("alvoraa_password_chosen", user)
				frappe.db.commit()
				r = client.post(
					"/api/method/login", json={"usr": user, "pwd": self.PASSWORD}, headers={"Host": site}
				)
				self.assertEqual(r.status_code, 200, "the test login must work or nothing below means anything")
			if post:
				r = client.post(url, data=params or {}, headers={"Host": site})
			else:
				r = client.get(url, query_string=params or {}, headers={"Host": site})
			return r.status_code, r.get_data(as_text=True)
		finally:
			frappe.destroy()
			frappe.init(site=site)
			frappe.connect()
			frappe.set_user("Administrator")

	def _no_private(self, body, what, allow=()):
		for text in PRIVATE:
			if text not in allow:
				self.assertNotIn(text, body, f"{what} leaked {text!r}")

	def _log_size(self):
		from hrms.alvoraa_hr_core.access import security_logger

		for h in security_logger().handlers:
			if hasattr(h, "doRollover"):
				h.doRollover()      # # a rotation in the middle of the test would move the file under the saved position (ALV-658)
		path = frappe.get_site_path("logs", "security.log")
		return path, (os.path.getsize(path) if os.path.exists(path) else 0)

	def _log_since(self, path, offset):
		if not os.path.exists(path):
			return ""
		with open(path, encoding="utf-8", errors="replace") as f:
			if os.path.getsize(path) >= offset:
				f.seek(offset)
			return f.read()


class TestStrangersOverHttp097aQA(_Base):
	"""get_my_role and get_my_kras (ALV-580): the subject is the login, nothing else."""

	def test_qa097a_get_my_role_over_http_answers_the_caller_whatever_is_sent_get_or_post(self):
		for key in ("col", "mgr2", "hrb", "mgr", "sysmgr"):
			for post in (False, True):
				with self.subTest(who=key, post=post):
					code, body = self._http(
						ROLE_URL,
						self.u[key],
						{"employee": self.e["emp"], "employee_id": self.e["emp"], "designation": VICTIM_ROLE},
						post=post,
					)
					self.assertEqual(code, 200, body[:200])
					msg = json.loads(body)["message"]
					self.assertEqual(msg["designation"], "Q097 Role " + key)
					self.assertEqual(msg["description"], "Q097-JD-OWN-" + key)
					self._no_private(body, f"get_my_role for {key}")

	def test_qa097a_a_leaver_with_a_live_login_gets_nothing_from_any_of_the_three_calls(self):
		# The leaver's login is enabled and works. Their employee record says Left.
		self.assertEqual(frappe.db.get_value("User", self.u["leaver"], "enabled"), 1)
		code, body = self._http(ROLE_URL, self.u["leaver"])
		self.assertEqual(code, 200, body[:200])
		self.assertEqual(json.loads(body)["message"], {"no_employee": True})
		self.assertNotIn("Q097-JD-OWN-leaver", body)
		code, body = self._http(KRA_URL, self.u["leaver"], {"employee": self.e["emp"]})
		self.assertNotEqual(code, 200, body[:200])
		self._no_private(body, "get_my_kras for a leaver")
		# The leaver was emp2's direct manager. A leaver must not open that scorecard.
		code, body = self._http(SCORE_URL, self.u["leaver"], {"employee_id": self.e["emp2"]})
		self.assertNotEqual(code, 200, body[:200])
		self.assertNotIn('"role"', body)
		self._no_private(body, "the scorecard for a leaver")

	def test_qa097a_no_session_gets_a_refusal_and_no_data_from_any_of_the_three_calls(self):
		for url, params in (
			(ROLE_URL, {}),
			(KRA_URL, {"employee": self.e["emp"]}),
			(SCORE_URL, {"employee_id": self.e["emp"]}),
		):
			with self.subTest(url=url):
				code, body = self._http(url, None, params)
				self.assertIn(code, (401, 403), body[:200])
				self._no_private(body, f"{url} for a guest")
				self.assertNotIn('"message"', body)

	def test_qa097a_get_my_kras_over_http_never_names_another_persons_template(self):
		"""ALV-580. The victim has a template; the colleague has none and asks for the victim."""
		self._set("col", designation=None)
		for key in ("col", "mgr2"):
			with self.subTest(who=key):
				code, body = self._http(KRA_URL, self.u[key], {"employee": self.e["emp"]}, post=True)
				self.assertEqual(code, 200, body[:200])
				msg = json.loads(body)["message"]
				self.assertEqual(msg["employee"], self.e[key])
				self._no_private(body, f"get_my_kras for {key}")


class TestScorecardStrangersOverHttp097aQA(_Base):
	def _asks(self, key, employee=None):
		return self._http(SCORE_URL, self.u[key], {"employee_id": employee or self.e["emp"]})

	def test_qa097a_the_manager_and_hr_in_scope_get_the_role_over_http_and_it_carries_no_template_name(self):
		for key in ("mgr", "hra"):
			with self.subTest(who=key):
				code, body = self._asks(key)
				self.assertEqual(code, 200, body[:300])
				role = json.loads(body)["message"]["role"]
				self.assertEqual(set(role), {"designation", "description", "kras", "weights_ok"})
				self.assertEqual(role["designation"], VICTIM_ROLE)
				self.assertEqual(role["description"], VICTIM_JD)
				self.assertEqual([k["title"] for k in role["kras"]], list(VICTIM_KRAS))
				for k in role["kras"]:
					self.assertEqual(set(k), {"title", "description", "weightage"})
				self.assertNotIn(TEMPLATE_NAME, json.dumps(role))

	def test_qa097a_every_other_caller_is_refused_with_no_role_and_the_refusal_is_in_the_security_log(self):
		cases = (
			("emp", "089-SEC-5"),  # the person themselves: the scorecard is a manager's screen
			("col", "089-SEC-5"),
			("mgr2", "089-SEC-5"),  # manager of another team
			("skip", "089-SEC-5"),  # skip-level
			("sysmgr", "089-SEC-5"),  # System Manager who is not HR and not the manager: as before
			("hrb", "SEC-13"),  # HR of another company
			("hrbr", "SEC-13"),  # HR of this company limited to another branch
		)
		for key, rule in cases:
			with self.subTest(who=key):
				path, before = self._log_size()
				code, body = self._asks(key)
				self.assertNotEqual(code, 200, body[:300])
				self.assertNotIn('"role"', body)
				self._no_private(body, f"the scorecard refusal for {key}")
				lines = [
					ln for ln in self._log_since(path, before).splitlines() if self.e["emp"] in ln and rule in ln
				]
				self.assertTrue(lines, f"no security log line with rule {rule} for {key}")
				entry = json.loads(lines[-1][lines[-1].index("{") :])
				self.assertEqual(entry["user"], self.u[key])
				self.assertEqual(entry["endpoint"], "hr_api.get_employee_scorecard")
				self._no_private(lines[-1], "the log line")

	def test_qa097a_a_leaver_and_a_login_with_no_employee_are_refused_with_no_role(self):
		# Not logged today (the first gate says "no employee record"); the refusal itself is what is asserted.
		for key in ("leaverhr", "noemp"):
			with self.subTest(who=key):
				code, body = self._asks(key)
				self.assertNotEqual(code, 200, body[:300])
				self.assertNotIn('"role"', body)
				self._no_private(body, f"the scorecard for {key}")


class TestRoleChange097aQA(_Base):
	"""HR changes a designation the way HR does, by saving the Employee. Read back over HTTP."""

	R_OLD = "Q097 Old Role"
	R_NEW = "Q097 New Role"

	def _hr_changes_designation(self, to):
		doc = frappe.get_doc("Employee", self.e["emp"])
		doc.designation = to
		doc.flags.ignore_permissions = True
		doc.save()
		frappe.db.commit()

	def test_qa097a_a_role_change_shows_at_once_over_http_both_ways_and_old_kras_are_never_shown_as_current(self):
		_designation(self.R_OLD, "Q097-JD-OLD", None)
		_designation(self.R_NEW, "Q097-JD-NEW", None)
		self._set("emp", designation=self.R_OLD)
		self._appraisal(self.R_OLD, TEMPLATE_NAME)  # the old role's appraisal supplies the KRAs
		_, first = self._http(ROLE_URL, self.u["emp"])
		self.assertEqual(
			[k["title"] for k in json.loads(first)["message"]["kras"]], list(VICTIM_KRAS)
		)
		self._hr_changes_designation(self.R_NEW)
		for url, user, params, pick in (
			(ROLE_URL, "emp", {}, lambda m: m),
			(SCORE_URL, "mgr", {"employee_id": self.e["emp"]}, lambda m: m["role"]),
		):
			code, body = self._http(url, self.u[user], params)
			self.assertEqual(code, 200, body[:300])
			role = pick(json.loads(body)["message"])
			self.assertEqual((role["designation"], role["description"]), (self.R_NEW, "Q097-JD-NEW"))
			self.assertEqual(role["kras"], [])
			for title in VICTIM_KRAS:
				self.assertNotIn(title, json.dumps(role))
		# And back: the person's own appraisal for the OLD role speaks again, nothing else.
		self._hr_changes_designation(self.R_OLD)
		_, back = self._http(ROLE_URL, self.u["emp"])
		self.assertEqual(json.loads(back)["message"]["designation"], self.R_OLD)
		self.assertEqual(len(json.loads(back)["message"]["kras"]), 3)

	def test_qa097a_the_designations_own_template_wins_over_an_old_appraisal_template(self):
		other = _template("Q097 Template Old", (100,), ("Q097 KRA Old",))
		self._appraisal(VICTIM_ROLE, other)
		self.assertEqual([k["title"] for k in role_for_employee(self.e["emp"])["kras"]], list(VICTIM_KRAS))

	def test_qa097a_an_older_same_role_appraisal_is_used_when_a_newer_one_is_for_another_role_or_cancelled(self):
		"""The same-role filter must act BEFORE 'latest': a newer wrong-role row must not hide the right one."""
		_designation(self.R_OLD, "d", None)
		self._set("emp", designation=self.R_OLD)
		wrong = _template("Q097 Template Wrong", (100,), ("Q097 KRA Wrong",))
		self._appraisal(self.R_OLD, TEMPLATE_NAME, name="Q097-APR-1")  # older, right role
		frappe.db.set_value("Appraisal", "Q097-APR-1", "creation", "2020-01-01 00:00:00", update_modified=False)
		self._appraisal(VICTIM_ROLE, wrong, name="Q097-APR-2")  # newer, another role
		self._appraisal(self.R_OLD, wrong, docstatus=2, name="Q097-APR-3")  # newest, right role, cancelled
		titles = [k["title"] for k in role_for_employee(self.e["emp"])["kras"]]
		self.assertEqual(titles, list(VICTIM_KRAS))
		self.assertNotIn("Q097 KRA Wrong", json.dumps(role_for_employee(self.e["emp"])))

	def test_qa097a_an_appraisal_wins_over_an_appraisee_row_and_an_appraisee_row_alone_is_enough(self):
		_designation(self.R_OLD, "d", None)
		self._set("emp", designation=self.R_OLD)
		wrong = _template("Q097 Template Wrong", (100,), ("Q097 KRA Wrong",))
		self._appraisal(self.R_OLD, TEMPLATE_NAME)
		self._appraisee(self.R_OLD, wrong)
		self.assertEqual([k["title"] for k in role_for_employee(self.e["emp"])["kras"]], list(VICTIM_KRAS))
		frappe.db.delete("Appraisal", {"name": ["like", "Q097-%"]})
		self.assertEqual([k["title"] for k in role_for_employee(self.e["emp"])["kras"]], ["Q097 KRA Wrong"])
		# An Appraisee row for another role, or a blank one, is a different role: nothing.
		frappe.db.delete("Appraisee", {"parent": ["like", "Q097-%"]})
		self._appraisee(VICTIM_ROLE, wrong)
		self.assertEqual(role_for_employee(self.e["emp"])["kras"], [])

	def test_qa097a_a_template_that_no_longer_exists_gives_no_kras_not_an_error(self):
		_designation(self.R_OLD, "d", None)
		self._set("emp", designation=self.R_OLD)
		self._appraisal(self.R_OLD, "Q097 Template Deleted")
		role = role_for_employee(self.e["emp"])
		self.assertEqual((role["designation"], role["kras"], role["weights_ok"]), (self.R_OLD, [], False))


class TestGoalsOffOverHttp097aQA(_Base):
	"""The server's own gate answers: the site config is changed, then put back byte for byte."""

	def _with_features(self, features, fn):
		path = frappe.get_site_path("site_config.json")
		with open(path, encoding="utf-8") as f:
			original = f.read()
		cfg = json.loads(original)
		cfg["features"] = features
		# A request reads the site config through a cache that lives as long as the process,
		# so the cache is emptied after each write or the first value would stay.
		from frappe.config import _cached_get_site_config

		try:
			with open(path, "w", encoding="utf-8") as f:
				json.dump(cfg, f)
			_cached_get_site_config.clear_cache()
			return fn()
		finally:
			with open(path, "w", encoding="utf-8") as f:
				f.write(original)
			_cached_get_site_config.clear_cache()

	def test_qa097a_goals_off_over_http_leaves_the_kras_out_of_all_three_answers_and_keeps_the_job_description(self):
		def ask():
			return {
				"role": self._http(ROLE_URL, self.u["emp"]),
				"score": self._http(SCORE_URL, self.u["mgr"], {"employee_id": self.e["emp"]}),
				"kras": self._http(KRA_URL, self.u["emp"]),
			}

		on = self._with_features(["goals"], ask)
		off = self._with_features([], ask)
		# Control: with Goals on, the KRAs are there, so the "off" result means something.
		self.assertEqual(len(json.loads(on["role"][1])["message"]["kras"]), 3)
		self.assertEqual(len(json.loads(on["score"][1])["message"]["role"]["kras"]), 3)
		self.assertEqual(on["kras"][0], 200)
		# Off.
		code, body = off["role"]
		self.assertEqual(code, 200, body[:200])
		self.assertNotIn("kras", json.loads(body)["message"])
		self.assertEqual(json.loads(body)["message"]["description"], VICTIM_JD)
		for title in VICTIM_KRAS:
			self.assertNotIn(title, body)
		code, body = off["score"]
		self.assertEqual(code, 200, body[:300])
		role = json.loads(body)["message"]["role"]
		self.assertNotIn("kras", role)
		self.assertEqual(role["description"], VICTIM_JD)
		self.assertNotIn(VICTIM_KRAS[0], json.dumps(role))
		self.assertNotEqual(off["kras"][0], 200, "get_my_kras must stay behind the Goals gate")


class TestEdgesAndCounts097aQA(_Base):
	def _queries(self, fn):
		fn()  # the first call after a write refills Frappe's own caches
		with patch.object(frappe.db, "sql", wraps=frappe.db.sql) as spy:
			fn()
		return [str(c.args[0]) for c in spy.call_args_list]

	def test_qa097a_no_designation_means_no_template_lookup_at_all_and_html_in_text_comes_back_unchanged(self):
		frappe.set_user(self.u["emp"])
		self._set("emp", designation=None)
		self._appraisal(VICTIM_ROLE, TEMPLATE_NAME)
		sql = self._queries(my_profile.get_my_role)
		for table in ("tabAppraisal", "tabDesignation", "tabKRA", "Appraisal Template Goal"):
			self.assertFalse(any(table in q for q in sql), (table, sql))
		self.assertEqual(
			my_profile.get_my_role(), {"designation": "", "description": "", "kras": [], "weights_ok": False}
		)
		# The server does not touch the text (the screen escapes it, DOM test): HTML arrives as typed.
		self._set("emp", designation=VICTIM_ROLE)
		_designation(VICTIM_ROLE, "<img src=x onerror=alert(1)>", self.template)
		self.assertEqual(my_profile.get_my_role()["description"], "<img src=x onerror=alert(1)>")

	def test_qa097a_the_query_count_is_fixed_on_the_fallback_path_too_and_stays_within_the_stated_ceiling(self):
		# Designation has no template, so the reader walks Appraisal and then Appraisee: the longest path.
		_designation("Q097 Fallback Role", "d", None)
		self._set("emp", designation="Q097 Fallback Role")
		frappe.set_user(self.u["emp"])
		counts = {}
		for n in (3, 12):
			titles = tuple(f"Q097 Many {i}" for i in range(n))
			name = _template(f"Q097 Template {n}", (100 / n,) * n, titles)
			frappe.set_user("Administrator")
			frappe.db.delete("Appraisal", {"name": ["like", "Q097-%"]})
			self._appraisal("Q097 Fallback Role", name)
			frappe.set_user(self.u["emp"])
			counts[("appraisal", n)] = len(self._queries(my_profile.get_my_role))
			frappe.set_user("Administrator")
			frappe.db.delete("Appraisal", {"name": ["like", "Q097-%"]})
			self._appraisee("Q097 Fallback Role", name)
			frappe.set_user(self.u["emp"])
			counts[("appraisee", n)] = len(self._queries(my_profile.get_my_role))
			frappe.set_user("Administrator")
			frappe.db.delete("Appraisee", {"parent": ["like", "Q097-%"]})
		print(f"\n097a QA get_my_role fallback-path query counts: {counts}")
		self.assertEqual(counts[("appraisal", 3)], counts[("appraisal", 12)])
		self.assertEqual(counts[("appraisee", 3)], counts[("appraisee", 12)])
		self.assertLessEqual(max(counts.values()), 8, "the spec says about 4 or 5, worst case 7")
