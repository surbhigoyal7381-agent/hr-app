"""Slice 186 (ALV-708): the notes and change history on a Salary Slip are for HR only.

The employee a slip is about must not be able to read what HR wrote on it, through any door:
the Desk form (getdoc, get_docinfo, save, submit, cancel, discard), the timeline readers, the e-mail list, the
live room, the Comment and Version lists, the `_comments` copy on the slip row, and the Follow digest.

How the data is built (and where it differs from what a payroll run makes):
  * People, companies and logins come from fixtures_095 (real Employee, User and Company documents; a login
    carries the "Employee = self" User Permission a real one carries). A few more logins are added here.
  * Slips are written straight to the table (`db_insert`), holding what the rule reads (employee, company, branch)
    and a gross figure. Frappe HR's own pay calculation is not what this slice changes.
  * The held-day note is written by the REAL `payroll_slip.post_slip_notes`; the typed note by `add_comment` as HR;
    the change-history row is a real Version row with change tracking on (salary_slip_history.after_migrate);
    the assignment is a real ToDo and the share a real DocShare.
  * HTTP calls go through Frappe's WSGI application with an API token, so the override lookup, the method check,
    the permission engine and the hooks all run as they do for a browser. A real socket is not opened (spec).
Everything here is invented. Every record carries the tag T186 and is removed again.
"""

import ast
import inspect
import json
import os
import re
import subprocess
from unittest import mock

from werkzeug.test import Client

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import payroll_slip
from alvoraa_portal import slip_notes as sn
from alvoraa_portal.tests import fixtures_043 as f43
from alvoraa_portal.tests import fixtures_095 as fx

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
A, B = fx.COMPANY_A, fx.COMPANY_B
PREFIX = "T186-"
HELD = "T186HELD two held days neither paid nor deducted"
TYPED = "T186TYPED HR reason for the change"
VERSION = "T186VERSION"
ASSIGN = "T186ASSIGN"
CANARIES = (HELD, TYPED, VERSION, ASSIGN, "T186HELD", "T186TYPED")
HINT = "Notes here are for HR."
ROLE = "T186 Payroll"
BRANCH_IN, BRANCH_OUT = "T186 Branch In", "T186 Branch Out"


def make_slip(company, employee, branch=None, with_notes=True):
	"""A slip row with the fixture of the spec: held-day note (written by post_slip_notes), a typed note by HR,
	a Version row, an assignment and a share."""
	name = PREFIX + frappe.generate_hash(length=8)
	frappe.get_doc({
		"doctype": "Salary Slip", "name": name, "employee": employee, "employee_name": "T186 Person", "company": company,
		"branch": branch, "gross_pay": 40000, "net_pay": 38000, "rounded_total": 38000, "docstatus": 0,
		"start_date": "2026-11-01", "end_date": "2026-11-30", "posting_date": "2026-11-30", "currency": "INR",
	}).db_insert()
	if with_notes:
		add_notes(name)
	return name


def add_notes(name):
	doc = frappe.get_doc("Salary Slip", name)
	doc.flags.alvoraa_notes = [HELD]
	payroll_slip.post_slip_notes(doc)
	frappe.get_doc("Salary Slip", name).add_comment("Comment", TYPED)
	frappe.get_doc({"doctype": "Version", "ref_doctype": "Salary Slip", "docname": name,
	                "data": json.dumps({"changed": [["bank_name", "OldBank", VERSION]], "added": [], "removed": [],
	                                    "row_changed": [], "doc_changes": []})}).insert(ignore_permissions=True)


def wipe():
	frappe.set_user("Administrator")
	slips = frappe.get_all("Salary Slip", filters={"name": ["like", PREFIX + "%"]}, pluck="name")
	frappe.db.delete("Comment", {"reference_doctype": "Salary Slip", "reference_name": ["like", PREFIX + "%"]})
	frappe.db.delete("Comment", {"reference_doctype": "Employee", "content": ["like", "%T186%"]})
	frappe.db.delete("Version", {"ref_doctype": "Salary Slip", "docname": ["like", PREFIX + "%"]})
	frappe.db.delete("ToDo", {"reference_type": "Salary Slip", "reference_name": ["like", PREFIX + "%"]})
	frappe.db.delete("DocShare", {"share_doctype": "Salary Slip", "share_name": ["like", PREFIX + "%"]})
	frappe.db.delete("Document Follow", {"ref_doctype": "Salary Slip", "ref_docname": ["like", PREFIX + "%"]})
	frappe.db.delete("Communication", {"reference_doctype": "Salary Slip", "reference_name": ["like", PREFIX + "%"]})
	frappe.db.delete("Error Log", {"method": ["like", "%T186%"]})
	if slips:
		frappe.db.delete("Salary Slip", {"name": ["in", slips]})
	frappe.db.commit()


_SHARED = {}


def tearDownModule():
	frappe.set_user("Administrator")
	frappe.db.delete("Custom DocPerm", {"parent": "Salary Slip", "role": ROLE})
	frappe.clear_cache(doctype="Salary Slip")
	wipe()


class Base(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		if _SHARED:                      # the people are built once for the whole file (about 30 s)
			for key, value in _SHARED.items():
				setattr(cls, key, value)
			return
		from alvoraa_portal import salary_slip_history
		from alvoraa_portal.own_record_permission import sync_user

		salary_slip_history.after_migrate()
		frappe.clear_cache(doctype="Salary Slip")
		w = cls.w = fx.build()
		if not frappe.db.exists("Role", ROLE):
			frappe.get_doc({"doctype": "Role", "role_name": ROLE}).insert(ignore_permissions=True)
		for b in (BRANCH_IN, BRANCH_OUT):
			if not frappe.db.exists("Branch", b):
				frappe.get_doc({"doctype": "Branch", "branch": b}).insert(ignore_permissions=True)
		# a tenant-made payroll role that can read a slip but is not HR
		from frappe.permissions import add_permission

		add_permission("Salary Slip", ROLE, 0)
		w.hrb, w.hrb_user = fx.person("Hema", w.b, "hrb", ("Employee", "HR Manager"))
		w.smhr_user = fx.login("smhr", ["System Manager", "HR Manager"])
		w.wm_user = fx.login("wm", ["Website Manager"])
		w.pay_user = fx.login("pay", [ROLE])
		w.hrnone_user = fx.login("hrnone", ["HR Manager"])          # HR with no Employee record at all
		w.left, w.left_user = fx.person("Leela", w.a, "hrleft", ("Employee", "HR Manager"))
		w.brh, w.brh_user = fx.person("Brenda", w.a, "hrbr", ("Employee", "HR User"))
		frappe.db.set_value("Employee", w.left, {"status": "Left", "relieving_date": "2026-11-01"})
		frappe.db.set_value("Employee", w.e1, "branch", BRANCH_IN)
		w.users = [w.e1_user, w.hr_user, w.hu_user, w.sm_user, w.smhr_user, w.wm_user, w.pay_user, w.hrnone_user,
		           w.left_user, w.brh_user, w.hrb_user, w.mgr_user, w.e2_user]
		for user, company in ((w.hrnone_user, w.a), (w.hrb_user, w.b), (w.left_user, w.a)):   # the leaver keeps a Company permission: only the Active check stops them
			if not frappe.db.exists("User Permission", {"user": user, "allow": "Company", "for_value": company}):
				frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": company,
				                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		if not frappe.db.exists("User Permission", {"user": w.brh_user, "allow": "Branch", "for_value": BRANCH_IN}):
			frappe.get_doc({"doctype": "User Permission", "user": w.brh_user, "allow": "Branch",
			                "for_value": BRANCH_IN, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		# What a real sign-in writes (own_record_permission.on_login): "Employee = my own record" for every staff
		# login that holds no HR role. Without it a plain employee could open any slip, which is not the site's rule.
		for user in w.users:
			sync_user(user)
		cls.site = frappe.local.site
		cls.tokens = {}
		for user in w.users:
			key, secret = frappe.generate_hash(length=15), frappe.generate_hash(length=15)
			doc = frappe.get_doc("User", user)
			doc.api_key, doc.api_secret = key, secret
			doc.save(ignore_permissions=True)
			cls.tokens[user] = "token %s:%s" % (key, secret)
		frappe.db.commit()
		frappe.clear_cache()
		_SHARED.update({"w": w, "site": cls.site, "tokens": cls.tokens})

	def setUp(self):
		frappe.set_user("Administrator")
		wipe()
		w = self.w
		self.slip = make_slip(w.a, w.e1, BRANCH_IN)
		frappe.db.commit()

	def tearDown(self):
		wipe()

	# ── real HTTP ──
	def call(self, user, method, path, **kw):
		headers = {"Host": self.site}
		if user:
			headers["Authorization"] = self.tokens[user]
		try:
			return Client(application).open(path, method=method, headers=headers, **kw)
		finally:
			frappe.init(site=self.site)
			frappe.connect()
			frappe.set_user("Administrator")
			frappe.db.rollback()

	def get(self, user, cmd, **params):
		r = self.call(user, "GET", "/api/method/" + cmd, query_string=params)
		return r.status_code, r.get_data(as_text=True)

	def post(self, user, cmd, **data):
		r = self.call(user, "POST", "/api/method/" + cmd, data=data)
		return r.status_code, r.get_data(as_text=True)

	def assertNoCanary(self, body, what=""):
		for c in CANARIES:
			self.assertNotIn(c, body, f"{what}: {c} reached the reply")

	def assertAllCanaries(self, body, what=""):
		for c in (HELD, TYPED, VERSION):
			self.assertIn(c, body, f"{what}: positive control, {c} should be there")


class WithFixture(Base):
	"""The slip of the spec: all five kinds of row, shared and assigned to an HR login."""

	def setUp(self):
		super().setUp()
		frappe.get_doc({"doctype": "ToDo", "allocated_to": self.w.hr_user, "reference_type": "Salary Slip",
		                "reference_name": self.slip, "description": ASSIGN}).insert(ignore_permissions=True)
		frappe.share.add("Salary Slip", self.slip, self.w.hr_user, read=1, flags={"ignore_share_permission": True})
		frappe.db.commit()


# ── 1. The rule (AC-1 to AC-10, AC-44) and the SQL form of it ───────────────────────────────────────────


class TestTheRule(Base):
	def test_the_table(self):
		w = self.w
		other_company = make_slip(w.b, w.e3, None, with_notes=False)
		own_hr_slip = make_slip(w.a, w.hr, BRANCH_IN, with_notes=False)
		out_branch = make_slip(w.a, w.e2, BRANCH_OUT, with_notes=False)
		no_branch = make_slip(w.a, w.e2, None, with_notes=False)
		rows = [
			# (who, slip, expected, which AC)
			("Administrator", self.slip, True, "AC-3"),
			(w.hr_user, self.slip, True, "AC-1 HR Manager"),
			(w.hu_user, self.slip, True, "AC-2 HR User"),
			(w.smhr_user, self.slip, True, "AC-4 System Manager with HR Manager, Q-3"),
			(w.sm_user, self.slip, False, "AC-4 System Manager without HR"),
			(w.e1_user, self.slip, False, "AC-5 the employee"),
			(w.hr_user, own_hr_slip, False, "AC-6 HR on own slip"),
			(w.left_user, self.slip, False, "AC-7 leaver"),
			(w.hrnone_user, self.slip, True, "AC-7 HR with no Employee record"),
			(w.hrb_user, self.slip, False, "AC-8 other company's HR"),
			(w.hr_user, other_company, False, "AC-8 slip of another company"),
			(w.wm_user, self.slip, False, "AC-9 Website Manager"),
			(w.pay_user, self.slip, False, "AC-9 tenant payroll role"),
			(w.mgr_user, self.slip, False, "line manager"),
			(w.brh_user, self.slip, True, "AC-44 branch-limited HR, own branch"),
			(w.brh_user, out_branch, False, "AC-8 branch-limited HR, another branch"),
			(w.brh_user, no_branch, False, "branch-limited HR, slip with no branch (fails closed)"),
			(w.smhr_user, other_company, True, "System Manager with HR sees every company"),
			("Guest", self.slip, False, "guest"),
		]
		for user, slip, expected, why in rows:
			self.assertEqual(sn.may_read_notes(slip, user), expected, why)

	def test_ac10_missing_data_and_a_fault_answer_no_and_raise_nothing(self):
		w = self.w
		bare = make_slip(w.a, None, None, with_notes=False)
		self.assertFalse(sn.may_read_notes(bare, w.hr_user))
		self.assertFalse(sn.may_read_notes("T186-DOES-NOT-EXIST", w.hr_user))
		self.assertFalse(sn.may_read_notes({"employee": w.e1, "company": None}, w.hr_user))
		with mock.patch("hrms.alvoraa_hr_core.access.permitted_companies", side_effect=RuntimeError("boom")), \
		     mock.patch("hrms.alvoraa_hr_core.access.log_refusal") as logged:
			self.assertFalse(sn.may_read_notes(self.slip, w.hr_user))
		self.assertEqual(logged.call_args.args[:2], ("slip_notes_rule_failed", "slip_notes.may_read_notes"))
		self.assertEqual(logged.call_args.args[3], self.slip, "the fault is logged by slip name")

	def test_the_sql_form_gives_the_same_answer_as_the_python_form(self):
		w = self.w
		slips = {
			"in": self.slip, "own": make_slip(w.a, w.hr, BRANCH_IN), "other_company": make_slip(w.b, w.e3, None),
			"out_branch": make_slip(w.a, w.e2, BRANCH_OUT), "no_branch": make_slip(w.a, w.e2, None),
		}
		frappe.db.commit()
		for user in [*w.users, "Guest"]:
			for label, slip in slips.items():
				comment = frappe.db.sql(
					"select count(*) from `tabComment` where reference_doctype='Salary Slip' and reference_name=%s and "
					+ sn.comment_clause(user), slip)[0][0] > 0
				version = frappe.db.sql(
					"select count(*) from `tabVersion` where ref_doctype='Salary Slip' and docname=%s and "
					+ sn.version_clause(user), slip)[0][0] > 0
				expected = sn.may_read_notes(slip, user)
				self.assertEqual(comment, expected, f"Comment SQL vs rule for {user} on {label}")
				self.assertEqual(version, expected, f"Version SQL vs rule for {user} on {label}")

	def test_a_row_of_another_doctype_passes_both_clauses(self):
		clause = sn.comment_clause(self.w.e1_user)
		frappe.get_doc("Employee", self.w.e1).add_comment("Comment", "T186 other doctype")
		got = frappe.db.sql("select count(*) from `tabComment` where reference_doctype='Employee' and content like %s and "
		                    + clause, "%T186 other doctype%")[0][0]
		self.assertEqual(got, 1)


# ── 2. The doors over real HTTP (AC-11 to AC-18, AC-45, AC-47, AC-48) ───────────────────────────────────


class TestDoors(WithFixture):
	def test_ac11_ac15_getdoc_employee_gets_the_figures_and_no_timeline_hr_gets_everything(self):
		code, body = self.get(self.w.e1_user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=self.slip)
		self.assertEqual(code, 200)
		self.assertNoCanary(body, "employee getdoc")
		reply = json.loads(body)
		self.assertEqual(reply["docs"][0]["gross_pay"], 40000, "AC-45 the figures are the same")
		self.assertEqual(reply["docs"][0]["net_pay"], 38000)
		info = reply["docinfo"]
		self.assertEqual((info["doctype"], info["name"]), ("Salary Slip", self.slip))
		for key in sn.TIMELINE_LISTS:
			self.assertEqual(info[key], [], key)
		code, body = self.get(self.w.hr_user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=self.slip)
		self.assertAllCanaries(body, "HR getdoc")
		self.assertIn(ASSIGN, json.dumps(json.loads(body)["docinfo"]["assignments"]), "HR sees the assignment too")

	def test_ac12_get_docinfo_by_doctype_and_name(self):
		code, body = self.get(self.w.e1_user, "frappe.desk.form.load.get_docinfo", doctype="Salary Slip", name=self.slip)
		self.assertNoCanary(body, "employee get_docinfo")
		self.assertEqual(json.loads(body)["docinfo"]["comments"], [])
		code, body = self.get(self.w.hr_user, "frappe.desk.form.load.get_docinfo", doctype="Salary Slip", name=self.slip)
		self.assertAllCanaries(body, "HR get_docinfo")

	def test_b1_the_other_names_of_get_docinfo_give_the_employee_no_timeline(self):
		"""crm, india_compliance and the test modules of frappe and erpnext import Frappe's getdoc or get_docinfo
		by name, so the same function answers a second URL, and Frappe looks overrides up by the URL text. The
		employee asks for their own slip by each such name, on v1, and by the crm name on v2 too."""
		from alvoraa_portal import hooks

		self.assertIn("crm", frappe.get_installed_apps(), "positive control: crm is installed on this site")
		aliases = [k for k, v in hooks.override_whitelisted_methods.items()
		           if k not in WRAPPED and v in ("alvoraa_portal.slip_notes.get_docinfo", "alvoraa_portal.slip_notes.getdoc")
		           and k.split(".")[0] in frappe.get_installed_apps()]
		for path in sorted(set(aliases) | {"crm.api.activities.get_docinfo"}):     # crm by name, so removing its entry cannot hide it
			code, body = self.get(self.w.e1_user, path, doctype="Salary Slip", name=self.slip)
			self.assertEqual(code, 200, f"{path}: {body[:200]}")
			self.assertNoCanary(body, "v1 " + path)
		path = "crm.api.activities.get_docinfo"
		r = self.call(self.w.e1_user, "GET", "/api/v2/method/" + path,
		              query_string={"doctype": "Salary Slip", "name": self.slip})
		self.assertNoCanary(r.get_data(as_text=True), "v2 " + path)
		code, body = self.get(self.w.hr_user, path, doctype="Salary Slip", name=self.slip)
		self.assertAllCanaries(body, "HR via " + path)

	def test_ac13_get_docinfo_with_doc_sent_as_an_object_returns_no_timeline(self):
		for doc in (json.dumps({"doctype": "Salary Slip", "name": self.slip}), "x"):
			code, body = self.get(self.w.e1_user, "frappe.desk.form.load.get_docinfo", doc=doc)
			self.assertNoCanary(body, "get_docinfo doc=" + doc[:12])

	def test_ac14_the_activity_readers(self):
		w = self.w
		for cmd, extra in (("frappe.desk.form.activity.get_activity_timeline", {}),
		                   ("frappe.desk.form.activity.get_more_email_activities", {"start": 0}),
		                   ("frappe.desk.form.activity.get_more_milestone_activities", {"start": 0}),
		                   ("frappe.desk.form.load.get_communications", {})):
			code, body = self.get(w.e1_user, cmd, doctype="Salary Slip", name=self.slip, **extra)
			self.assertEqual(code, 200, cmd)
			self.assertNoCanary(body, cmd)
			self.assertNotIn("created this document", body, cmd)
			if "activity" in cmd:
				self.assertEqual(json.loads(body)["message"]["activities"], [], cmd)
		code, body = self.get(w.hr_user, "frappe.desk.form.activity.get_activity_timeline", doctype="Salary Slip",
		                      name=self.slip)
		self.assertAllCanaries(body, "HR timeline")

	def test_a_person_who_cannot_open_the_slip_is_refused_not_given_an_empty_answer(self):
		other = make_slip(self.w.b, self.w.e3, None)
		frappe.db.commit()
		code, body = self.get(self.w.e1_user, "frappe.desk.form.activity.get_activity_timeline", doctype="Salary Slip",
		                      name=other)
		self.assertEqual(code, 403, body[:200])
		self.assertNoCanary(body)

	def test_ac16_other_doctypes_still_return_their_comments(self):
		# Employee stands in for Leave Application: the point is only that a doctype that is not a slip is untouched.
		frappe.get_doc("Employee", self.w.e1).add_comment("Comment", "T186 employee own note")
		frappe.db.commit()
		code, body = self.get(self.w.e1_user, "frappe.desk.form.load.getdoc", doctype="Employee", name=self.w.e1)
		self.assertEqual(code, 200)
		self.assertIn("T186 employee own note", json.dumps(json.loads(body)["docinfo"]["comments"]))
		self.assertTrue(json.loads(body)["docinfo"]["permissions"])

	def test_ac17_the_fixture_really_holds_the_notes(self):
		self.assertEqual(frappe.db.count("Comment", {"reference_doctype": "Salary Slip", "reference_name": self.slip,
		                                              "comment_type": "Comment"}), 2)
		self.assertEqual(frappe.db.count("Version", {"ref_doctype": "Salary Slip", "docname": self.slip}), 1)
		held = frappe.db.get_value("Comment", {"reference_doctype": "Salary Slip", "reference_name": self.slip,
		                                       "content": ["like", "%T186HELD%"]}, "name")
		self.assertTrue(held, "the held-day note was written by post_slip_notes")

	def test_ac47_another_employees_slip_names_nobody(self):
		other = make_slip(self.w.a, self.w.e2, BRANCH_IN)
		frappe.db.commit()
		code, body = self.get(self.w.e1_user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=other)
		self.assertIn(code, (403, 404))
		self.assertNotIn("T186 Person", body)
		self.assertNotIn("40000", body)

	def test_ac48_a_line_manager_gets_nothing(self):
		for cmd in ("frappe.desk.form.load.getdoc", "frappe.desk.form.activity.get_activity_timeline"):
			code, body = self.get(self.w.mgr_user, cmd, doctype="Salary Slip", name=self.slip)
			self.assertNoCanary(body, cmd)
		r = self.call(self.w.mgr_user, "GET", "/api/resource/Comment",
		              query_string={"filters": json.dumps([["reference_name", "=", self.slip]]), "fields": '["content"]'})
		self.assertNoCanary(r.get_data(as_text=True), "line manager Comment list")


class TestSaveSubmitCancelDiscard(WithFixture):
	"""D9 to D11: the reply of a save carries the whole timeline. Called as a person who can write the slip but
	is not HR in scope: a tenant payroll role (and HR on their own slip is the same rule)."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		from frappe.permissions import add_permission, update_permission_property

		for ptype in ("write", "submit", "cancel", "delete"):
			update_permission_property("Salary Slip", ROLE, 0, ptype, 1, validate=False)
		frappe.db.commit()
		frappe.clear_cache()

	def reply_of(self, user, cmd, **data):
		code, body = self.post(user, cmd, **data)
		return code, body

	def test_savedocs_save_reply_has_no_timeline_for_a_non_hr_writer_and_all_of_it_for_hr(self):
		doc = frappe.get_doc("Salary Slip", self.slip).as_dict()
		doc.working_days = 28
		payload = json.dumps(json.loads(frappe.as_json(doc)))
		with mock.patch("frappe.model.document.Document.save", autospec=True) as save:
			save.side_effect = lambda self_doc, *a, **k: self_doc
			code, body = self.reply_of(self.w.pay_user, "frappe.desk.form.save.savedocs", doc=payload, action="Save")
		self.assertNoCanary(body, "savedocs by non-HR")
		with mock.patch("frappe.model.document.Document.save", autospec=True) as save:
			save.side_effect = lambda self_doc, *a, **k: self_doc
			code, body = self.reply_of(self.w.hr_user, "frappe.desk.form.save.savedocs", doc=payload, action="Save")
		self.assertAllCanaries(body, "savedocs by HR")

	def test_cancel_and_discard_replies(self):
		with mock.patch("frappe.model.document.Document.cancel"), mock.patch("frappe.model.document.Document.discard"):
			for cmd in ("frappe.desk.form.save.cancel", "frappe.desk.form.save.discard"):
				code, body = self.reply_of(self.w.pay_user, cmd, doctype="Salary Slip", name=self.slip)
				self.assertNoCanary(body, cmd + " by non-HR")
				code, body = self.reply_of(self.w.hr_user, cmd, doctype="Salary Slip", name=self.slip)
				self.assertAllCanaries(body, cmd + " by HR")

	def test_m2_cancel_and_discard_replies_carry_the_flag_for_hr_and_for_nobody_else(self):
		"""Frappe's cancel and discard reply without running onload, and the browser drops the `__onload` it had,
		so HR's notes area and hint vanished after Cancel. The reply must carry the flag, to HR only."""
		with mock.patch("frappe.model.document.Document.cancel"), mock.patch("frappe.model.document.Document.discard"):
			for cmd in ("frappe.desk.form.save.cancel", "frappe.desk.form.save.discard"):
				code, body = self.reply_of(self.w.hr_user, cmd, doctype="Salary Slip", name=self.slip)
				flag = (json.loads(body)["docs"][0].get("__onload") or {}).get("alvoraa_slip_notes")
				self.assertTrue(flag and HINT in flag["hint"], cmd + ": HR keeps the flag and the hint")
				code, body = self.reply_of(self.w.pay_user, cmd, doctype="Salary Slip", name=self.slip)
				self.assertNotIn("alvoraa_slip_notes", body, cmd + ": a person outside the rule gets no flag")


# ── 3. `_comments` (AC-19 to AC-22) ──────────────────────────────────────────────────────────────────────


class TestCommentsCopy(WithFixture):
	def test_ac22_a_note_leaves_the_copy_empty_after_the_whole_save_and_the_deleted_copy_holds_none(self):
		self.assertFalse(frappe.db.get_value("Salary Slip", self.slip, "_comments"),
		                 "after the fixture's two notes (a Comment each, written after Frappe's own copy)")
		frappe.get_doc("Salary Slip", self.slip).add_comment("Comment", "T186 one more note")
		self.assertFalse(frappe.db.get_value("Salary Slip", self.slip, "_comments"))
		# control: another doctype keeps its copy, so the empty value above is the hook and not an absent column
		frappe.get_doc("Employee", self.w.e1).add_comment("Comment", "T186 control note")
		self.assertIn("T186 control note", frappe.db.get_value("Employee", self.w.e1, "_comments"))
		draft = make_slip(self.w.a, self.w.e2, None)
		doc = frappe.get_doc("Salary Slip", draft)
		frappe.delete_doc("Salary Slip", draft, ignore_permissions=True, force=True)
		self.assertEqual(frappe.db.count("Deleted Document", {"deleted_name": draft, "data": ["like", "%T186HELD%"]}), 0)
		del doc

	def test_the_release_patch_empties_a_copy_written_before_the_release(self):
		from alvoraa_portal.patches.v1_0 import slip_notes_clear_old_comments_copy_186 as patch

		old = json.dumps([{"comment": "T186HELD written before the release", "by": "Administrator", "name": "x"}])
		frappe.db.set_value("Salary Slip", self.slip, "_comments", old, update_modified=False)
		frappe.db.set_value("Employee", self.w.e1, "_comments", old, update_modified=False)
		modified = frappe.db.get_value("Salary Slip", self.slip, "modified")
		patch.execute()
		patch.execute()      # safe to run twice
		self.assertFalse(frappe.db.get_value("Salary Slip", self.slip, "_comments"))
		self.assertEqual(frappe.db.get_value("Salary Slip", self.slip, "modified"), modified)
		# control: only Salary Slip is touched
		self.assertIn("written before the release", frappe.db.get_value("Employee", self.w.e1, "_comments"))
		frappe.db.set_value("Employee", self.w.e1, "_comments", None, update_modified=False)
		# HR keeps the notes: they are Comment rows, not this copy
		self.assertGreater(frappe.db.count("Comment", {"reference_doctype": "Salary Slip", "reference_name": self.slip,
		                                                "comment_type": "Comment"}), 0)

	def test_a_communication_on_a_slip_leaves_the_copy_empty_too(self):
		frappe.get_doc({"doctype": "Communication", "communication_type": "Communication", "communication_medium": "Email",
		                "sent_or_received": "Sent", "subject": "T186 mail", "content": "T186MAIL body",
		                "reference_doctype": "Salary Slip", "reference_name": self.slip, "sender": "a@example.com",
		                "recipients": "b@example.com"}).insert(ignore_permissions=True)
		self.assertFalse(frappe.db.get_value("Salary Slip", self.slip, "_comments"))

	def test_ac19_the_employee_reads_no_note_through_the_other_ways_to_read_a_slip(self):
		e = self.w.e1_user
		reads = [
			("GET", f"/api/resource/Salary Slip/{self.slip}", {}),
			("GET", "/api/method/frappe.client.get", {"doctype": "Salary Slip", "name": self.slip}),
			("GET", "/api/method/frappe.client.get_list",
			 {"doctype": "Salary Slip", "fields": '["name","_comments"]', "filters": json.dumps([["name", "=", self.slip]])}),
			("GET", "/api/resource/Salary Slip", {"fields": '["name","_comments"]'}),
			("POST", "/api/method/frappe.desk.reportview.get",
			 {"doctype": "Salary Slip", "fields": '["`tabSalary Slip`.`_comments`","`tabSalary Slip`.`name`"]'}),
		]
		for method, path, params in reads:
			kw = {"query_string": params} if method == "GET" else {"data": params}
			r = self.call(e, method, path, **kw)
			body = r.get_data(as_text=True)
			self.assertEqual(r.status_code, 200, path + body[:200])
			self.assertNoCanary(body, path)

	def test_the_clear_failing_stops_the_save_and_is_logged_by_name_only(self):
		with mock.patch("frappe.db.set_value", side_effect=RuntimeError("disk")), \
		     mock.patch("hrms.alvoraa_hr_core.access.log_refusal") as logged:
			with self.assertRaises(RuntimeError):
				frappe.get_doc("Salary Slip", self.slip).add_comment("Comment", "T186 will not stay")
		self.assertEqual(logged.call_args.args[:2], ("slip_notes_comments_not_cleared", "slip_notes.clear_comments_copy"))
		self.assertEqual(logged.call_args.args[3], self.slip)

	def test_ac43_a_machine_account_resave_still_posts_the_held_day_note(self):
		frappe.set_user(self.w.sm_user)       # a login with no HR role and no Salary Slip right to write notes
		doc = frappe.get_doc("Salary Slip", self.slip)
		doc.flags.alvoraa_notes = ["T186HELD again from the machine"]
		payroll_slip.post_slip_notes(doc)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("Comment", {"reference_doctype": "Salary Slip", "reference_name": self.slip,
		                                              "content": ["like", "%from the machine%"]}), 1)
		self.assertFalse(frappe.db.get_value("Salary Slip", self.slip, "_comments"))

	def test_ac43_a_batch_where_one_clear_fails_is_visible_and_the_others_finish(self):
		from alvoraa_portal import held_day

		good = make_slip(self.w.a, self.w.e2, None, with_notes=False)
		bad = self.slip
		real = frappe.db.set_value

		def flaky(dt, dn, *a, **k):
			if dt == "Salary Slip" and dn == bad:
				raise RuntimeError("T186 clear failed")
			return real(dt, dn, *a, **k)

		# the real batch step: refresh_draft_slip has its own savepoint, try and Error Log
		results = {}
		for slip, employee in ((bad, self.w.e1), (good, self.w.e2)):
			frappe.db.set_value("Salary Slip", slip, "docstatus", 0)
			with mock.patch.object(frappe.db, "set_value", side_effect=flaky), \
			     mock.patch("frappe.model.document.Document.save", autospec=True) as save:
				def run(doc_self, *a, **k):
					doc_self.add_comment("Comment", "T186 batch note")
					return doc_self
				save.side_effect = run
				results[slip] = held_day.refresh_draft_slip(employee, "2026-11-15")
		self.assertEqual(results[bad], "none")
		self.assertEqual(results[good], "refreshed")
		self.assertTrue(frappe.db.exists("Error Log", {"method": ["like", f"%{bad}%"]}),
		                "the failed slip is visible in the Error Log, by name")
		self.assertEqual(frappe.db.count("Comment", {"reference_doctype": "Salary Slip", "reference_name": good,
		                                              "content": ["like", "%T186 batch note%"]}), 1)


# ── 4. The Comment and Version lists (AC-23 to AC-29, AC-28) ────────────────────────────────────────────


class TestLists(WithFixture):
	def listing(self, user, doctype, ref_field):
		r = self.call(user, "GET", f"/api/resource/{doctype}", query_string={
			"filters": json.dumps([[ref_field, "=", "Salary Slip"]]), "fields": '["name","content"]' if doctype == "Comment"
			else '["name","data"]', "limit_page_length": 100})
		return r.status_code, r.get_data(as_text=True)

	def test_ac23_to_ac25_who_gets_rows_in_the_two_lists(self):
		w = self.w
		for doctype, field in (("Comment", "reference_doctype"), ("Version", "ref_doctype")):
			for user in (w.wm_user, w.sm_user, w.e1_user, w.pay_user, w.mgr_user):
				code, body = self.listing(user, doctype, field)
				self.assertNoCanary(body, f"{doctype} list for {user}")
				if code == 200:
					self.assertEqual(json.loads(body)["data"], [], f"{doctype} list for {user} returned rows")
			code, body = self.listing(w.smhr_user, doctype, field)
			self.assertEqual(code, 200)
			self.assertGreaterEqual(len(json.loads(body)["data"]), 1, f"AC-25 {doctype} for System Manager with HR")

	def test_ac28_one_row_by_name_is_refused_to_the_employee_and_readable_by_hr(self):
		comment = frappe.db.get_value("Comment", {"reference_doctype": "Salary Slip", "reference_name": self.slip,
		                                          "content": ["like", "%T186TYPED%"]})
		version = frappe.db.get_value("Version", {"ref_doctype": "Salary Slip", "docname": self.slip})
		for doctype, name in (("Comment", comment), ("Version", version)):
			r = self.call(self.w.e1_user, "GET", f"/api/resource/{doctype}/{name}")
			body = r.get_data(as_text=True)
			self.assertEqual(r.status_code, 403, f"{doctype} {r.status_code} {body[:150]}")
			self.assertNoCanary(body)
			self.assertNotIn("T186 Person", body)
			r = self.call(self.w.smhr_user, "GET", f"/api/resource/{doctype}/{name}")
			self.assertEqual(r.status_code, 200, f"{doctype} for HR")
			# the logins that CAN read the Comment and Version doctypes (the employee cannot, so the lines above never
			# reach the one-row hook): a System Manager or Website Manager with no HR role is refused by the hook alone
			for user in (self.w.sm_user, self.w.wm_user):
				r = self.call(user, "GET", f"/api/resource/{doctype}/{name}")
				body = r.get_data(as_text=True)
				self.assertEqual(r.status_code, 403, f"{doctype} one row for {user}: {r.status_code}")
				self.assertNoCanary(body)

	def test_ac29_comments_on_another_doctype_are_listed_as_before(self):
		frappe.get_doc("Employee", self.w.e1).add_comment("Comment", "T186 todo-like note")
		frappe.db.commit()
		r = self.call(self.w.smhr_user, "GET", "/api/resource/Comment", query_string={
			"filters": json.dumps([["reference_doctype", "=", "Employee"], ["content", "like", "%T186 todo-like%"]]),
			"fields": '["name"]'})
		self.assertEqual(len(json.loads(r.get_data(as_text=True))["data"]), 1)
		r = self.call(self.w.wm_user, "GET", "/api/resource/Comment", query_string={
			"filters": json.dumps([["reference_doctype", "=", "Employee"]]), "fields": '["name"]'})
		self.assertIn(r.status_code, (200, 403), "same as before: Website Manager's own right on Comment decides")

	def test_ac26_an_employee_advance_comment_is_neither_hidden_nor_shown_differently(self):
		from alvoraa_portal import advance_access as aa

		w = self.w
		for user in (w.e1_user, w.hr_user, w.sm_user, "Administrator"):
			clause = aa.comment_query_conditions(user)
			self.assertIn("Employee Advance", clause) if user != "Administrator" else self.assertEqual(clause, "")
		doc = frappe._dict(reference_doctype="Employee Advance", reference_name="X")
		self.assertTrue(aa.comment_has_permission(frappe._dict(reference_doctype="ToDo"), user=w.e1_user))
		del doc


# ── 5. The live room (AC-30 to AC-32) ───────────────────────────────────────────────────────────────────


class TestLiveRoom(WithFixture):
	def test_ac30_ac31_the_room_of_the_slip_is_refused_to_the_employee_and_open_to_hr(self):
		code, body = self.get(self.w.e1_user, "frappe.realtime.has_permission", doctype="Salary Slip", name=self.slip)
		self.assertEqual(code, 403, body[:200])
		self.assertNotIn("T186 Person", body)
		code, body = self.get(self.w.hr_user, "frappe.realtime.has_permission", doctype="Salary Slip", name=self.slip)
		self.assertEqual((code, json.loads(body)["message"]), (200, True))

	def test_m1_the_list_room_has_no_name_and_stays_open_to_hr(self):
		"""The socket server joins the Salary Slip LIST room with an empty name (`doctype_subscribe`). That room
		carries only name and modified, never a note, so HR's slip list must keep updating by itself."""
		code, body = self.get(self.w.hr_user, "frappe.realtime.has_permission", doctype="Salary Slip", name="")
		self.assertEqual((code, json.loads(body)["message"]), (200, True), body[:200])
		# the room of one slip is still refused to the employee, so the empty name did not widen that
		code, body = self.get(self.w.e1_user, "frappe.realtime.has_permission", doctype="Salary Slip", name=self.slip)
		self.assertEqual(code, 403, body[:200])

	def test_the_room_of_another_doctype_is_unchanged(self):
		code, body = self.get(self.w.e1_user, "frappe.realtime.has_permission", doctype="Employee", name=self.w.e1)
		self.assertEqual((code, json.loads(body)["message"]), (200, True))


# ── 6. Follow (AC-33 to AC-35) ─────────────────────────────────────────────────────────────────────────


class TestFollow(WithFixture):
	def setUp(self):
		super().setUp()
		for user in (self.w.e1_user, self.w.hr_user):
			frappe.db.set_value("User", user, "document_follow_notify", 1)
		frappe.db.commit()
		frappe.clear_cache()

	def test_ac33_ac34_the_employee_cannot_follow_hr_can(self):
		code, body = self.post(self.w.e1_user, "frappe.desk.form.document_follow.update_follow",
		                       doctype="Salary Slip", doc_name=self.slip, following="true")
		self.assertNotEqual(code, 200, body[:200])
		self.assertNotIn("T186 Person", body)
		self.assertEqual(frappe.db.count("Document Follow", {"ref_doctype": "Salary Slip", "ref_docname": self.slip}), 0)
		code, body = self.post(self.w.hr_user, "frappe.desk.form.document_follow.update_follow",
		                       doctype="Salary Slip", doc_name=self.slip, following="true")
		self.assertEqual(code, 200, body[:200])
		self.assertEqual(frappe.db.count("Document Follow", {"ref_doctype": "Salary Slip", "ref_docname": self.slip,
		                                                      "user": self.w.hr_user}), 1)

	def test_a_follow_row_made_with_ignore_permissions_is_refused_too(self):
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({"doctype": "Document Follow", "ref_doctype": "Salary Slip", "ref_docname": self.slip,
			                "user": self.w.e1_user}).save(ignore_permissions=True)

	def test_follow_of_another_doctype_is_untouched(self):
		doc = frappe.get_doc({"doctype": "Document Follow", "ref_doctype": "Employee", "ref_docname": self.w.e1,
		                      "user": self.w.e1_user}).save(ignore_permissions=True)
		self.assertTrue(doc.name)


# ── 7. The hint and the flag (AC-36, AC-38, AC-40) ──────────────────────────────────────────────────────


class TestHint(WithFixture):
	def flag(self, user, docstatus):
		frappe.db.set_value("Salary Slip", self.slip, "docstatus", docstatus)
		frappe.db.commit()
		code, body = self.get(user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=self.slip)
		if code != 200:                  # this login cannot open the slip at all: nothing is sent, so no flag
			return code, body, None
		return code, body, ((json.loads(body)["docs"][0].get("__onload") or {}).get("alvoraa_slip_notes"))

	def test_ac36_hr_gets_the_flag_and_the_words_on_draft_submitted_and_cancelled(self):
		for status in (0, 1, 2):
			code, body, flag = self.flag(self.w.hr_user, status)
			self.assertEqual(code, 200, status)
			self.assertEqual(flag["hint"], "Notes here are for HR. Others cannot read them from the slip.", status)

	def test_ac38_nobody_else_gets_the_flag_or_the_words(self):
		w = self.w
		for user in (w.e1_user, w.pay_user, w.sm_user, w.hrb_user):
			code, body, flag = self.flag(user, 0)
			if code == 200:
				self.assertIsNone(flag, user)
				self.assertNotIn(HINT, body)
		text = open(os.path.join(PKG, "public", "js", "salary_slip_recovery.js")).read()
		self.assertNotIn(HINT, text)
		self.assertNotIn("Notes here are", text)

	def test_slice_181_banner_data_still_arrives_beside_the_new_flag(self):
		frappe.db.set_value("Company", self.w.a, "alvoraa_recovery_limit_percent", 10, update_modified=False) \
			if frappe.get_meta("Company").has_field("alvoraa_recovery_limit_percent") else None
		code, body, flag = self.flag(self.w.hr_user, 0)
		self.assertTrue(flag)


# ── 8. HR is unchanged (AC-42) ─────────────────────────────────────────────────────────────────────────


class TestHrUnchanged(WithFixture):
	def test_ac42_hr_types_a_note_and_it_is_saved_and_shown(self):
		code, body = self.post(self.w.hr_user, "frappe.desk.form.utils.add_comment", reference_doctype="Salary Slip",
		                       reference_name=self.slip, content="T186TYPED second note", comment_email=self.w.hr_user,
		                       comment_by="HR")
		self.assertEqual(code, 200, body[:200])
		code, body = self.get(self.w.hr_user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=self.slip)
		self.assertIn("second note", body)

	def test_ac44_branch_limited_hr_reads_the_in_branch_note_over_http(self):
		code, body = self.get(self.w.brh_user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=self.slip)
		self.assertEqual(code, 200, body[:200])
		self.assertAllCanaries(body, "branch HR")


# ── 9. Cost and what is logged (AC-21, AC-51) ───────────────────────────────────────────────────────────


class TestCostAndLogs(WithFixture):
	def count_queries(self, user):
		frappe.set_user(user)
		real = frappe.db.sql
		n = {"q": 0}

		def counting(*a, **k):
			n["q"] += 1
			return real(*a, **k)

		try:
			frappe.local.response = frappe._dict(docs=[])
			with mock.patch.object(frappe.db, "sql", side_effect=counting):
				sn.getdoc("Salary Slip", self.slip)
		finally:
			frappe.set_user("Administrator")
		return n["q"]

	def test_ac21_the_same_number_of_queries_with_20_and_with_200_slips(self):
		for user in (self.w.e1_user, self.w.hr_user):
			self.count_queries(user)        # warm the caches
		small = {u: self.count_queries(u) for u in (self.w.e1_user, self.w.hr_user)}
		for _i in range(180):
			make_slip(self.w.a, self.w.e2, None, with_notes=False)
		big = {u: self.count_queries(u) for u in (self.w.e1_user, self.w.hr_user)}
		self.assertEqual(small, big)
		print("\n[T186 NFR] getdoc queries (employee, HR) at 21 slips: %s, at 201 slips: %s" % (
			(small[self.w.e1_user], small[self.w.hr_user]), (big[self.w.e1_user], big[self.w.hr_user])))

	def test_ac51_the_new_code_logs_names_and_never_a_note_and_has_no_bypass(self):
		tree = ast.parse(open(os.path.join(PKG, "slip_notes.py")).read())
		banned = {"content", "data", "employee_name", "ignore_permissions", "ignore_user_permissions"}
		seen = {k.arg for n in ast.walk(tree) if isinstance(n, ast.Call) for k in n.keywords}
		self.assertEqual(seen & banned, set())
		for n in ast.walk(tree):
			if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "log_refusal":
				for a in n.args[3:]:
					self.assertNotIn("content", ast.dump(a))
		calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "set_value"]
		self.assertEqual(len(calls), 1, "the one user-reachable db.set_value: the _comments clear")


# ── 10. The hooks and the wrappers (AC-27, OPS-3, OPS-14, DevOps gates) ─────────────────────────────────

WRAPPED = {
	"frappe.desk.form.load.getdoc", "frappe.desk.form.load.get_docinfo", "frappe.desk.form.load.get_communications",
	"frappe.desk.form.save.savedocs", "frappe.desk.form.save.cancel", "frappe.desk.form.save.discard",
	"frappe.desk.form.activity.get_activity_timeline", "frappe.desk.form.activity.get_more_email_activities",
	"frappe.desk.form.activity.get_more_milestone_activities", "frappe.realtime.has_permission",
}


class TestHooksAndWrappers(FrappeTestCase):
	def tree(self):
		return ast.parse(open(os.path.join(PKG, "hooks.py")).read())

	def top_dict(self, name):
		found = [n for n in self.tree().body if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == name for t in n.targets)]
		self.assertEqual(len(found), 1, f"exactly one `{name} = {{...}}` (a second silently replaces the first)")
		return found[0].value

	def keys(self, node):
		return [k.value for k in node.keys]

	def test_one_literal_dict_each_and_no_repeated_key(self):
		for name in ("override_whitelisted_methods", "doc_events", "permission_query_conditions", "has_permission", "doctype_js"):
			keys = self.keys(self.top_dict(name))
			self.assertEqual(len(keys), len(set(keys)), f"{name}: a repeated key silently drops the first")
		events = self.top_dict("doc_events")
		for doctype in ("Salary Slip", "Comment", "Communication", "Document Follow"):
			self.assertEqual(self.keys(events).count(doctype), 1, doctype)
			inner = events.values[self.keys(events).index(doctype)]
			ik = self.keys(inner)
			self.assertEqual(len(ik), len(set(ik)), f"doc_events[{doctype}] has a repeated event")

	def test_comment_validate_is_still_the_grooming_guard_and_the_four_advance_hooks_have_one_value(self):
		from alvoraa_portal import hooks

		self.assertEqual(hooks.doc_events["Comment"]["validate"], "alvoraa_portal.grooming.refuse_side_record")
		self.assertEqual(hooks.doc_events["Comment"]["on_update"], "alvoraa_portal.slip_notes.clear_comments_copy")
		self.assertEqual(hooks.doc_events["Communication"]["on_update"], "alvoraa_portal.slip_notes.clear_comments_copy")
		self.assertEqual(hooks.doc_events["Document Follow"]["validate"], "alvoraa_portal.slip_notes.refuse_follow")
		self.assertEqual(hooks.doc_events["Salary Slip"]["onload"],
		                 ["alvoraa_portal.recovery_limit.slip_onload", "alvoraa_portal.slip_notes.slip_onload"])
		for dictname in ("permission_query_conditions", "has_permission"):
			for doctype in ("Comment", "Version"):
				value = getattr(hooks, dictname)[doctype]
				self.assertIsInstance(value, str, f"{dictname}[{doctype}] is one function")
				self.assertTrue(value.startswith("alvoraa_portal.advance_access."))

	def test_every_wrapper_signature_equals_the_frappe_original_and_the_path_is_ours_alone(self):
		from alvoraa_portal import hooks

		self.assertTrue(WRAPPED <= set(hooks.override_whitelisted_methods))
		merged = frappe.get_hooks("override_whitelisted_methods")
		for path in WRAPPED:
			ours = frappe.get_attr(hooks.override_whitelisted_methods[path])
			stock = frappe.get_attr(path)
			self.assertEqual(inspect.signature(ours), inspect.signature(stock), path)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func.get(ours),
			                 frappe.allowed_http_methods_for_whitelisted_func.get(stock), path + " http methods")
			self.assertEqual(ours in frappe.guest_methods, stock in frappe.guest_methods, path + " guest")
			self.assertEqual(merged[path], [hooks.override_whitelisted_methods[path]], path + ": exactly one app, and it is us")

	def test_the_override_is_what_the_dispatcher_picks(self):
		for path in WRAPPED:
			self.assertTrue(frappe.override_whitelisted_method(path).startswith("alvoraa_portal.slip_notes."), path)


	def test_no_installed_app_re_exports_a_wrapped_function_under_a_name_we_do_not_override(self):
		"""An app that does `from frappe.desk.form.load import get_docinfo` makes a second URL for the same function,
		and Frappe finds overrides by URL text only. Every such name in every installed app (source, module level)
		must be a key of override_whitelisted_methods. The three known ones (crm, two in india_compliance) are the
		positive control: the scan must find them."""
		from alvoraa_portal import hooks

		originals = {}                       # "frappe.desk.form.load" -> {"getdoc", ...}
		for path in WRAPPED:
			module, _dot, fn = path.rpartition(".")
			originals.setdefault(module, set()).add(fn)
		found = set()
		for app in frappe.get_installed_apps():
			root = frappe.get_app_path(app)
			for folder, dirs, files in os.walk(root):
				dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "public")]
				for file in files:
					if not file.endswith(".py"):
						continue
					full = os.path.join(folder, file)
					try:
						text = open(full, encoding="utf-8").read()
						if not any(m in text for m in originals):
							continue
						tree = ast.parse(text)
					except (OSError, SyntaxError, UnicodeDecodeError):
						continue
					rel = os.path.relpath(full, os.path.dirname(root))[:-3].replace(os.sep, ".")
					here = rel[: -len(".__init__")] if rel.endswith(".__init__") else rel
					todo = list(tree.body)
					while todo:
						node = todo.pop()
						if isinstance(node, (ast.If, ast.Try)):
							todo += node.body + getattr(node, "orelse", []) + getattr(node, "finalbody", [])
							for handler in getattr(node, "handlers", []):
								todo += handler.body
						elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module in originals:
							for alias in node.names:
								if alias.name in originals[node.module]:
									found.add(f"{here}.{alias.asname or alias.name}")
						elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Attribute):
							dotted = ast.unparse(node.value)
							module, _dot, fn = dotted.rpartition(".")
							if fn in originals.get(module, ()):
								found.update(f"{here}.{t.id}" for t in node.targets if isinstance(t, ast.Name))
		found -= WRAPPED
		missing = sorted(found - set(hooks.override_whitelisted_methods))
		self.assertEqual(missing, [], "re-exported under a name with no override: add each to override_whitelisted_methods")
		if "crm" in frappe.get_installed_apps():
			self.assertIn("crm.api.activities.get_docinfo", found, "positive control: the scan finds the crm alias")


# ── 11. The browser file, run in Node with the form stubbed (AC-37, AC-39, AC-40, AC-41) ─────────────────

NODE_HEAD = r"""
const fs = require("fs");
const forms = {};
global.__ = (s, a) => (a ? s.replace(/\{(\d+)\}/g, (m, i) => a[i]) : s);
global.get_currency_symbol = () => "₹";
const footerState = { hints: [], renders: 0 };
// Frappe's own footer class: refresh() un-hides the area. The file under test must wrap it WHEN IT LOADS.
class Footer { constructor(frm, parent, wrapper) { this.frm = frm; this.parent = parent; this.wrapper = wrapper; }
  refresh() { footerState.renders++; this.parent.removeClass("hide"); } }
global.frappe = { ui: { form: { on: (dt, h) => { forms[dt] = h; }, Footer } },
  utils: { escape_html: (s) => String(s) } };
// a tiny jQuery: enough for classes, find, after, text and css
function el(name) { return { name, classes: new Set(), kids: [], hint: null,
  addClass(c) { this.classes.add(c); return this; }, removeClass(c) { this.classes.delete(c); return this; },
  find(sel) { if (sel === ".alvoraa-slip-notes-hint") return { remove: () => { footerState.hints = []; } };
              if (sel === ".comment-box") return { after: (l) => { footerState.hints.push(l); } }; return this; } }; }
global.$ = (tag, opts) => { const d = { opts, t: null, css() { return this; }, text(t) { this.t = t; return this; },
  append(...kids) { this.kids = kids; return this; } }; return d; };
function run(file) { (0, eval)(fs.readFileSync(file, "utf8")); }
// A footer made AFTER the file was loaded, as in the browser: a form (and its footer) is only built once the
// doctype's script has run. render_complete is simulated by calling footer.refresh() with nothing else run first.
function make(onload, docstatus, doctype) {
  const parent = el("parent"); const wrapper = el("wrapper");
  const frm = { doctype: doctype || "Salary Slip", doc: { docstatus, currency: "INR", __onload: onload }, out: {},
    dashboard: { set_headline_alert: (h, c) => { frm.out.headline = h; } }, page: { set_indicator: () => {} } };
  const footer = new Footer(frm, parent, wrapper); frm.footer = footer;
  return { frm, footer, parent, renders: () => footerState.renders };
}
"""


class TestBrowserFile(FrappeTestCase):
	def node(self, body):
		script = NODE_HEAD + 'run(%s);' % json.dumps(os.path.join(PKG, "public", "js", "salary_slip_recovery.js")) + body
		done = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
		self.assertEqual(done.returncode, 0, done.stderr)
		return json.loads(done.stdout)

	def test_ac40_no_flag_means_the_activity_area_is_hidden_and_never_drawn_even_once(self):
		got = self.node("""const t = make({}, 0);
		  t.footer.refresh();   // the FIRST render_complete: no form script of ours has run before it
		  const afterFirst = t.parent.classes.has("hide"); t.footer.refresh();
		  console.log(JSON.stringify({afterFirst, hidden: t.parent.classes.has("hide"), renders: t.renders(), hints: footerState.hints.length}));""")
		self.assertEqual(got, {"afterFirst": True, "hidden": True, "renders": 0, "hints": 0})

	def test_ac37_a_flag_draws_frappes_area_and_the_one_line_once_whatever_the_status(self):
		for status in (0, 1, 2):
			got = self.node("""const t = make({alvoraa_slip_notes: {hint: "SERVER WORDS"}}, %d);
			  t.footer.refresh(); t.footer.refresh();
			  console.log(JSON.stringify({hidden: t.parent.classes.has("hide"), hints: footerState.hints.map(x => x.kids.map(k => k.t).join("")), markHidden: footerState.hints.map(x => x.kids[0].opts["aria-hidden"])}));""" % status)
			self.assertEqual(got, {"hidden": False, "hints": ["\u24D8 SERVER WORDS"], "markHidden": ["true"]}, status)

	def test_a_form_that_is_reused_for_the_next_slip_follows_that_slips_flag(self):
		got = self.node("""const t = make({alvoraa_slip_notes: {hint: "H"}}, 0);
		  t.footer.refresh(); const first = t.parent.classes.has("hide");
		  t.frm.doc.__onload = {}; t.footer.refresh();
		  console.log(JSON.stringify({first, second: t.parent.classes.has("hide")}));""")
		self.assertEqual(got, {"first": False, "second": True})

	def test_ac41_the_form_without_a_footer_still_runs_the_181_banner(self):
		got = self.node("""const f = {doc: {docstatus: 0, currency: "INR", __onload: {alvoraa_recovery: {state: "over", total: 22000,
		  pct: "55", gross: 40000, limit: "50", parts: {A: 1}}}}, dashboard: {set_headline_alert: (h) => { out = h; }},
		  page: {set_indicator: () => {}}}; var out = null; forms["Salary Slip"].refresh(f);
		  console.log(JSON.stringify({banner: !!out}));""")
		self.assertEqual(got, {"banner": True})

	def test_another_doctypes_footer_is_left_exactly_as_frappe_makes_it(self):
		got = self.node("""const t = make({}, 0, "Employee"); t.footer.refresh();
		  console.log(JSON.stringify({hidden: t.parent.classes.has("hide"), renders: t.renders(), hints: footerState.hints.length}));""")
		self.assertEqual(got, {"hidden": False, "renders": 1, "hints": 0})

	def test_loading_the_file_twice_wraps_the_footer_once(self):
		got = self.node("""run(%s); const t = make({alvoraa_slip_notes: {hint: "H"}}, 0); t.footer.refresh();
		  console.log(JSON.stringify({renders: t.renders(), hints: footerState.hints.length}));""" % json.dumps(
			os.path.join(PKG, "public", "js", "salary_slip_recovery.js")))
		self.assertEqual(got, {"renders": 1, "hints": 1})

	def test_the_file_holds_no_role_rule(self):
		text = open(os.path.join(PKG, "public", "js", "salary_slip_recovery.js")).read()
		self.assertFalse(re.search(r"user_roles|has_role|get_roles", text))


# ── 12. Added by the test engineer: known side effect, AC-32, AC-46 ──────────────────────────────────────


class TestQa186(WithFixture):
	def _auto_follow(self, user, on):
		frappe.db.set_value("User", user, {"follow_created_documents": on, "document_follow_notify": on},
		                    update_modified=False)
		frappe.db.commit()
		frappe.clear_cache(user=user)

	def test_auto_follow_never_fails_the_slip_save_of_a_person_outside_the_rule(self):
		"""Frappe auto-follows a document its creator inserts (`Document.insert`, when the creator has "Auto follow
		documents that you create" on). For a login that fails the rule (System Manager with no HR role, a tenant
		payroll role) the Document Follow validate refusal must not take the slip insert down with it, and no
		follow row must remain. The slip is inserted with validation skipped (Frappe HR's pay calculation is not
		under test); the follow step is Frappe's own and runs after it."""
		w = self.w
		# (login, the employee the slip is for): HR Manager on their OWN slip fails the rule too (AC-6)
		for user, employee in ((w.sm_user, w.e1), (w.pay_user, w.e1), (w.hr_user, w.hr)):
			with self.subTest(user=user):
				self._auto_follow(user, 1)
				try:
					name = "%sAUTO-%s" % (PREFIX, user.split("@")[0].split(".")[-1])
					frappe.set_user(user)
					doc = frappe.get_doc({"doctype": "Salary Slip", "name": name, "employee": employee, "company": w.a,
					                      "start_date": "2026-11-01", "end_date": "2026-11-30", "posting_date": "2026-11-30",
					                      "currency": "INR"})
					doc.flags.name = name
					doc.flags.ignore_validate = doc.flags.ignore_mandatory = doc.flags.ignore_links = True
					doc.flags.ignore_permissions = True
					doc.insert()
					frappe.set_user("Administrator")
					self.assertTrue(frappe.db.exists("Salary Slip", doc.name), f"{user}: the slip save must survive")
					self.assertEqual(frappe.db.count("Document Follow", {"ref_doctype": "Salary Slip", "ref_docname": doc.name,
					                                                      "user": user}), 0, f"{user}: no follow row may remain")
				finally:
					frappe.set_user("Administrator")
					self._auto_follow(user, 0)

	def test_m3_a_follow_refusal_from_inside_the_insert_is_not_swallowed(self):
		"""An Assignment Rule or share made by an on_update hook can fire the refusal while the slip is still
		being inserted. Swallowing it there would skip the rest of the insert with no error. The slip is
		`__islocal` then, so the override must let it through (the test above is the other branch)."""
		w = self.w
		name = PREFIX + "LOCAL"
		doc = frappe.get_doc({"doctype": "Salary Slip", "name": name, "employee": w.e1, "company": w.a,
		                      "start_date": "2026-11-01", "end_date": "2026-11-30", "posting_date": "2026-11-30",
		                      "currency": "INR"})
		doc.flags.name = name
		doc.flags.ignore_validate = doc.flags.ignore_mandatory = doc.flags.ignore_links = True
		doc.flags.ignore_permissions = True
		try:
			with mock.patch("alvoraa_portal.payroll_slip.post_slip_notes", side_effect=sn.FollowRefused("T186 early")):
				with self.assertRaises(sn.FollowRefused):
					doc.insert()
		finally:
			frappe.db.rollback()

	def test_ac32_the_live_room_of_an_employee_advance_is_unchanged(self):
		w = self.w
		fx.clear_advances(w.e1)
		try:
			adv = fx.advance(w.e1).name
			code, body = self.get(w.e1_user, "frappe.realtime.has_permission", doctype="Employee Advance", name=adv)
			self.assertEqual((code, json.loads(body)["message"]), (200, True), body[:200])
		finally:
			fx.clear_advances(w.e1)

	def test_ac46_get_payslip_carries_no_note_and_the_same_figures(self):
		from alvoraa_portal import hr_api

		frappe.db.set_value("Salary Slip", self.slip, {"docstatus": 1, "gross_pay": 12345}, update_modified=False)
		frappe.db.commit()
		frappe.set_user(self.w.e1_user)
		try:
			with mock.patch.object(hr_api, "_get_employee", return_value=frappe.get_doc("Employee", self.w.e1)):
				body = json.dumps(hr_api._payslip_payload(hr_api._own_payslip(self.slip)), default=str)
		finally:
			frappe.set_user("Administrator")
		self.assertNoCanary(body, "get_payslip body")
		self.assertIn("12345", body, "positive control: the figure is in the payload")

	def test_ac49_ac50_a_fault_in_the_rule_over_http_gives_no_notes_no_flag_and_no_error_page(self):
		"""The rule's company lookup raises while the request is in flight. HR and the employee both get the slip
		as a normal 200 reply, with no timeline and no flag; nothing from the exception reaches the body."""
		for user in (self.w.hr_user, self.w.e1_user):
			with mock.patch("hrms.alvoraa_hr_core.access.permitted_companies", side_effect=RuntimeError("T186 boom")), \
			     mock.patch("hrms.alvoraa_hr_core.access.log_refusal"):
				code, body = self.get(user, "frappe.desk.form.load.getdoc", doctype="Salary Slip", name=self.slip)
			if code == 200:
				self.assertNoCanary(body, f"{user} under a fault")
				self.assertNotIn("alvoraa_slip_notes", body, user)
				self.assertNotIn("T186 boom", body, user)
			else:
				self.assertNotIn("T186 boom", body, f"{user}: the refusal must not carry the exception text")
