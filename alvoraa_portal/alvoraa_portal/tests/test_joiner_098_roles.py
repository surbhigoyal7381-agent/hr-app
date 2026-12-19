"""Slice 098, wave A: HR User on the joiner invite, the role split, the legal
hold level, the Access Log row and the permission patch.

What would make this slice dishonest if it were wrong:

  * HR User may invite, cancel and count - and may NOT export or purge. One
    tuple used to gate all five endpoints, so widening it would have opened the
    two that hand a person's details out or erase them.
  * `legal_hold` is at level 1. Frappe does not throw when a lower role saves a
    protected field: it silently puts the stored value back, so the oracle is
    the stored value.
  * The patch writes `Custom DocPerm` ONLY on a site that already has custom
    rows for the DocType, because a first custom row hides every shipped row.
"""

import json
from unittest import mock

import frappe

from alvoraa_portal import joiner_housekeeping, joiner_invite
from alvoraa_portal.patches.v1_0 import joiner_hr_user_and_legal_hold_098 as patch
from alvoraa_portal.tests import fixtures_189
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_company, own_employee, own_user, second_company

DOCTYPE = "Alvoraa Joiner Submission"
LOG = "Alvoraa Photo Access Log"
NEVER_FOR_HR_USER = ("export", "report", "delete", "import", "share", "submit",
                     "cancel", "amend", "email", "print")


class _Base(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.hu = own_user("s098hu", ("Employee", "HR User"))
		# Slice 189 (her Q7), ON PURPOSE: an HR person now opens only the joiner rows of their own companies,
		# so this HR User must be an employee of the company the rows are made in.
		own_employee("S098hu", user=cls.hu)
		cls.hm = own_user("s098hm", ("Employee", "HR Manager"))
		# D37: an HR Manager is scoped by company, so this one needs a company to be in.
		own_employee("S098hm", user=cls.hm)

	def setUp(self):
		super().setUp()
		frappe.set_user("Administrator")
		fx.clear_the_rows()
		fx.switch_the_form_on()
		fx.allow_sign_in_by_mobile(True)

	def tearDown(self):
		frappe.set_user("Administrator")
		fx.clear_the_rows()
		fx.switch_the_form_off()
		super().tearDown()

	def _row(self, name="S098 Row", mobile="+91 98100 09801", company=None):
		frappe.set_user("Administrator")
		return fx.a_row(full_name=name, login_id=mobile, company=company or own_company())


class TestRoleSplit(_Base):
	def test_hr_roles_was_not_widened(self):
		"""AC-10. The first tuple still gates export and purge."""
		self.assertEqual(joiner_invite.HR_ROLES, ("HR Manager", "System Manager"))
		self.assertIn("HR User", joiner_invite.HR_ROLES_WIDE)

	def test_hr_user_can_invite_count_and_cancel(self):
		row = self._row()
		frappe.set_user(self.hu)
		out = joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))
		self.assertTrue(out["password"])
		self.assertIn("links_issued", joiner_housekeeping.joiner_counts())
		joiner_invite.cancel_invite(submission=row.name, reason="By HR")
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "status"), "Cancelled")

	def test_hr_user_is_refused_export_and_purge_and_the_log_names_each(self):
		"""AC-9, AC-11. A table over the five endpoint names, and each refusal is
		logged as the endpoint it really was (it used to say `make_sign_in`)."""
		row = self._row()
		frappe.set_user("Administrator")
		for name, call in (
			("export_submission", lambda: joiner_invite.export_submission(submission=row.name)),
			("purge_submission", lambda: joiner_invite.purge_submission(submission=row.name)),
		):
			with self.subTest(endpoint=name):
				frappe.set_user(self.hu)
				with mock.patch("hrms.alvoraa_hr_core.access.log_refusal") as logged:
					with self.assertRaises(frappe.PermissionError) as refused:
						call()
				frappe.set_user("Administrator")
				self.assertIn("HR Manager", str(refused.exception))
				self.assertNotIn("invite a joiner", str(refused.exception))
				self.assertEqual(logged.call_args.args[1], f"{joiner_invite.ENDPOINT}.{name}")
		self.assertFalse(frappe.db.get_value(DOCTYPE, row.name, "erased_on"),
		                 "an HR User's purge went through")

	def test_a_plain_employee_is_refused_all_five(self):
		emp = own_user("s098emp", ("Employee",))
		row = self._row()
		frappe.set_user(emp)
		for call in (
			lambda: joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name)),
			lambda: joiner_invite.cancel_invite(submission=row.name),
			lambda: joiner_invite.export_submission(submission=row.name),
			lambda: joiner_invite.purge_submission(submission=row.name),
			lambda: joiner_housekeeping.joiner_counts(),
		):
			with self.assertRaises(frappe.PermissionError):
				call()


class TestPermissionsAndLegalHold(_Base):
	def test_hr_user_row_is_read_write_create_and_nothing_else(self):
		"""AC-1. The live meta, which is what Frappe actually enforces."""
		rows = [p for p in frappe.get_meta(DOCTYPE).permissions
		        if p.role == "HR User" and not p.permlevel]
		self.assertEqual(len(rows), 1)
		for flag in ("read", "write", "create"):
			self.assertTrue(rows[0].get(flag), flag)
		for flag in NEVER_FOR_HR_USER:
			self.assertFalse(rows[0].get(flag), flag)

	def test_legal_hold_is_level_1_and_only_hr_manager_and_system_manager_set_it(self):
		self.assertEqual(frappe.get_meta(DOCTYPE).get_field("legal_hold").permlevel, 1)
		level1 = {p.role for p in frappe.get_meta(DOCTYPE).permissions
		          if p.permlevel == 1 and p.write}
		self.assertEqual(level1, {"HR Manager", "System Manager"})

	def test_an_hr_user_cannot_set_a_hold_and_an_hr_manager_can(self):
		"""AC-17 to AC-20. Frappe resets the value without an error, so the
		stored value is the oracle."""
		row = self._row()
		frappe.set_user(self.hu)
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.legal_hold = 1
		doc.full_name = "S098 Edited By HR User"
		doc.save()
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "legal_hold"), 0,
		                 "an HR User set a legal hold")
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "full_name"),
		                 "S098 Edited By HR User", "the HR User's ordinary edit was lost")
		frappe.set_user(self.hm)
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.legal_hold = 1
		doc.save()
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "legal_hold"), 1)


class TestAccessLogRow(_Base):
	def _rows(self, submission):
		return frappe.get_all(LOG, filters={"source": "Joiner sign-in made",
		                                    "reference_name": submission},
		                      fields=["viewed_by", "reference_name", "employee"])

	def test_making_a_sign_in_writes_one_row_with_no_secret_in_it(self):
		row = self._row()
		frappe.set_user(self.hu)
		out = joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))
		frappe.set_user("Administrator")
		rows = self._rows(row.name)
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0]["viewed_by"], self.hu)
		self.assertNotIn(out["password"], json.dumps(rows, default=str))
		self.assertNotIn("S098", json.dumps(rows, default=str))

	def test_a_failed_row_does_not_stop_the_sign_in(self):
		row = self._row(mobile="+91 98100 09802")
		frappe.set_user(self.hu)
		with mock.patch.object(joiner_invite, "_write_joiner_row",
		                       side_effect=RuntimeError("log is down")):
			out = joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))
		self.assertTrue(out["password"])
		self.assertTrue(frappe.db.get_value(DOCTYPE, row.name, "user"))


class TestAccessLogIsNotForHrUser(_Base):
	def test_an_hr_user_cannot_read_the_access_log_and_an_hr_manager_can(self):
		"""AC-34. The rows name who minted a login and who exported a person's
		details. The control is read on the DocType, so it is asserted on a real
		row and on the list, with an HR Manager as the check that the question is
		answerable at all."""
		row = self._row(company=own_company())
		frappe.set_user(self.hm)
		joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))   # writes one Access Log row
		frappe.set_user("Administrator")
		log = frappe.get_all(LOG, filters={"reference_name": row.name}, pluck="name")
		self.assertEqual(len(log), 1)
		self.assertTrue(frappe.has_permission(LOG, "read", doc=log[0], user=self.hm),
		                "an HR Manager cannot read it, so this test proves nothing")
		self.assertFalse(frappe.has_permission(LOG, "read", user=self.hu))
		self.assertFalse(frappe.has_permission(LOG, "read", doc=log[0], user=self.hu))
		frappe.set_user(self.hu)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_list(LOG, filters={"reference_name": row.name})


class TestJoinerLogRowsFollowTheirCompany(_Base):
	"""D37. A joiner row of the access log names no employee, so its own `company` decides who
	may open it. The middle test is the point: it is the cross-company read the scope rule
	exists to close."""

	def setUp(self):
		super().setUp()
		self.other_hm = own_user("s098otherhm", ("Employee", "HR Manager"))
		own_employee("S098otherhm", user=self.other_hm, company=second_company())
		self.sm = own_user("s098sm", ("Employee", "System Manager"))
		row = self._row(company=own_company())
		frappe.set_user(self.hm)
		joiner_invite.make_sign_in(submission=fixtures_189.ready(row.name))
		frappe.set_user("Administrator")
		self.log = frappe.get_all(LOG, filters={"reference_name": row.name}, pluck="name")[0]

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete(LOG, {"name": self.log})
		super().tearDown()

	def _can_open(self, user, name=None):
		return frappe.has_permission(LOG, "read", doc=name or self.log, user=user)

	def _lists(self, user, name=None):
		frappe.set_user(user)
		try:
			return (name or self.log) in frappe.get_list(LOG, pluck="name", limit_page_length=0)
		finally:
			frappe.set_user("Administrator")

	def test_the_row_carries_the_invites_company(self):
		self.assertEqual(frappe.db.get_value(LOG, self.log, "company"), own_company())

	def test_an_hr_manager_of_that_company_opens_it_by_name_and_sees_it_listed(self):
		self.assertTrue(self._can_open(self.hm))
		self.assertTrue(self._lists(self.hm))

	def test_an_hr_manager_of_another_company_is_refused_by_name_and_in_the_list(self):
		self.assertFalse(self._can_open(self.other_hm), "another company's HR Manager opened it")
		self.assertFalse(self._lists(self.other_hm), "another company's HR Manager listed it")

	def test_a_system_manager_opens_it_by_name(self):
		self.assertTrue(self._can_open(self.sm))
		self.assertTrue(self._can_open("Administrator"))
		self.assertTrue(self._lists(self.sm))

	def test_a_row_with_no_company_is_for_a_system_manager_only(self):
		frappe.db.set_value(LOG, self.log, "company", None)
		self.assertFalse(self._can_open(self.hm))
		self.assertFalse(self._lists(self.hm))
		self.assertTrue(self._can_open(self.sm))

	def test_the_patch_fills_old_rows_from_the_linked_employee_and_never_from_the_sender(self):
		from alvoraa_portal.patches.v1_0 import joiner_rows_get_a_company_d37 as d37

		emp = own_employee("S098linked")
		linked = fx.a_row(full_name="S098 Linked", login_id="+91 98100 09809", invited_by=self.hm,
		                  company=own_company())
		sent = fx.a_row(full_name="S098 Sent", login_id="+91 98100 09806", invited_by=self.hm,
		                company=own_company())
		for r in (linked, sent):
			joiner_invite._write_joiner_row("Joiner sign-in made", r.name)
			frappe.db.set_value(DOCTYPE, r.name, "company", None)
			frappe.db.set_value(LOG, {"reference_name": r.name}, "company", None)
		frappe.db.set_value(DOCTYPE, linked.name, "employee", emp)
		d37.execute()
		self.assertEqual(frappe.db.get_value(DOCTYPE, linked.name, "company"), own_company())
		self.assertEqual(frappe.db.get_value(LOG, {"reference_name": linked.name}, "company"), own_company())
		# The sender covers one company today, but that says nothing about the invite's company.
		self.assertFalse(frappe.db.get_value(DOCTYPE, sent.name, "company"))
		self.assertFalse(frappe.db.get_value(LOG, {"reference_name": sent.name}, "company"))
		frappe.db.delete(LOG, {"reference_name": ["in", [linked.name, sent.name]]})

	def test_a_new_invite_by_an_hr_manager_of_one_company_gets_that_company(self):
		frappe.set_user(self.hm)
		doc = frappe.get_doc({"doctype": DOCTYPE, "status": "Invited", "full_name": "S098 New",
		                      "login_id": "+91 98100 09808"}).insert()
		self.assertEqual(doc.company, own_company())
		frappe.set_user("Administrator")

	def test_an_hr_manager_cannot_name_a_company_they_do_not_look_after(self):
		frappe.set_user(self.hm)
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({"doctype": DOCTYPE, "status": "Invited", "full_name": "S098 Bad",
			                "login_id": "+91 98100 09807", "company": second_company()}).insert()
		frappe.set_user("Administrator")

	def test_a_company_that_is_set_can_only_be_changed_by_a_system_manager(self):
		row = self._row(company=own_company())
		frappe.set_user(self.other_hm)
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.company = second_company()
		with self.assertRaises(frappe.ValidationError):
			doc.save()
		frappe.set_user(self.sm)
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.company = second_company()
		doc.save(ignore_permissions=True)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "company"), second_company())

	def test_a_new_invite_with_no_company_still_saves_where_the_saver_covers_several(self):
		"""D41: the hard refusal is gone. A blank company saves; its log rows are System Manager only."""
		frappe.set_user(self.sm)
		blank = frappe.get_doc({"doctype": DOCTYPE, "status": "Invited", "full_name": "S098 NoCo",
		                        "login_id": "+91 98100 09805"}).insert()
		self.assertFalse(blank.company)
		doc = frappe.get_doc({"doctype": DOCTYPE, "status": "Invited", "full_name": "S098 WithCo",
		                      "login_id": "+91 98100 09804", "company": own_company()}).insert()
		self.assertEqual(doc.company, own_company())
		frappe.set_user("Administrator")


class TestExportOverRealHttp(_Base):
	"""AC-13. `export_submission` is `@frappe.whitelist()` with no `methods=`, so
	Frappe serves it on GET as well as POST. The refusal has to hold on both, and
	the test has to be able to tell a refusal from a broken URL, so an HR Manager
	is asked first and must get the file."""

	CMD = "/api/method/alvoraa_portal.joiner_invite.export_submission"

	def _key(self, user):
		frappe.set_user("Administrator")
		doc = frappe.get_doc("User", user)
		secret = frappe.generate_hash(length=15)
		doc.api_key = doc.api_key or frappe.generate_hash(length=15)
		doc.api_secret = secret
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		return {"Authorization": f"token {doc.api_key}:{secret}"}

	def _call(self, method, user, submission):
		from frappe.tests.test_api import make_request
		from frappe.utils import get_test_client

		frappe.db.commit()
		kwargs = {"headers": self._key(user)}
		kwargs["query_string" if method == "get" else "data"] = {"submission": submission}
		response = make_request(target=getattr(get_test_client(), method),
		                        args=(self.CMD,), kwargs=kwargs, site=frappe.local.site)
		frappe.db.commit()
		return response

	def _exports(self, submission):
		return frappe.db.count(LOG, {"reference_name": submission,
		                             "source": ("like", "Joiner export%")})

	def test_an_hr_manager_gets_the_file_on_both_methods(self):
		row = self._row(name="S098 Http Control")
		for method in ("get", "post"):
			with self.subTest(method=method):
				response = self._call(method, self.hm, row.name)
				self.assertEqual(response.status_code, 200)
				self.assertIn("S098 Http Control", response.get_data(as_text=True))
		self.assertEqual(self._exports(row.name), 2)

	def test_an_hr_user_is_refused_on_get_and_on_post_and_gets_no_file(self):
		row = self._row(name="S098 Http Refused")
		for method in ("get", "post"):
			with self.subTest(method=method):
				response = self._call(method, self.hu, row.name)
				self.assertEqual(response.status_code, 403)
				self.assertNotIn("S098 Http Refused", response.get_data(as_text=True))
				self.assertNotIn("attachment", response.headers.get("Content-Disposition", ""))
		self.assertEqual(self._exports(row.name), 0, "a refused export left an Access Log row")


class TestThePatch(_Base):
	"""Both ways, on this site. Frappe tests commit, so everything it makes is
	removed again in the cleanup."""

	def setUp(self):
		super().setUp()
		self._hr_user_docperm = frappe.db.get_value(
			"DocPerm", {"parent": DOCTYPE, "role": "HR User", "permlevel": 0},
			["write", "create"], as_dict=True)
		self.addCleanup(self._clean)

	def _clean(self):
		frappe.set_user("Administrator")
		frappe.db.delete("Custom DocPerm", {"parent": DOCTYPE})
		frappe.db.delete("DefaultValue", {"defkey": patch.TRACE})
		# `set_default`, not a delete: a delete leaves Frappe's cached copy of the key.
		frappe.db.set_default("alvoraa_joiner_alv590_rows", "[]")
		frappe.db.set_value("DocPerm", {"parent": DOCTYPE, "role": "HR User",
		                                "permlevel": 0}, dict(self._hr_user_docperm))
		frappe.db.commit()
		frappe.clear_cache(doctype=DOCTYPE)

	def _custom(self, **where):
		return frappe.get_all("Custom DocPerm", filters={"parent": DOCTYPE, **where},
		                      fields=["name", "role", "permlevel", "read", "write",
		                              "create", "export"])

	def test_a_site_with_no_custom_rows_gets_nothing_inserted(self):
		frappe.db.delete("Custom DocPerm", {"parent": DOCTYPE})
		patch.execute()
		self.assertEqual(self._custom(), [])
		self.assertFalse(frappe.db.get_default(patch.TRACE))

	def _the_rows_the_patch_made(self):
		"""Every row the patch inserted, read whole, so no right is left unread."""
		made = json.loads(frappe.db.get_default(patch.TRACE))["made"]
		return {n: frappe.get_doc("Custom DocPerm", n) for n in made}

	def _seed_one_custom_row(self):
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DOCTYPE,
		                "role": "HR Manager", "permlevel": 0, "read": 1,
		                "write": 1, "create": 1}).insert(ignore_permissions=True)

	def test_one_run_on_a_site_with_custom_rows_gives_hr_user_exactly_read_write_create(self):
		"""AC-1, AC-2. A real site runs the patch ONCE, so this asserts the state after
		one run. (It used to run twice, and the second run cleaned up a stray `export`
		the first run had left, so the test could not see the fault.)"""
		self._seed_one_custom_row()
		patch.execute()
		rows = self._the_rows_the_patch_made().values()
		self.assertEqual(sorted((r.role, r.permlevel) for r in rows),
		                 [("HR Manager", 1), ("HR User", 0), ("System Manager", 1)])
		hu = [r for r in rows if r.role == "HR User"][0]
		self.assertEqual((hu.read, hu.write, hu.create), (1, 1, 1))
		for right in NEVER_FOR_HR_USER:
			self.assertEqual(hu.get(right), 0, f"HR User was given `{right}` by one run")
		# The level-1 rows grant nothing at document level today, but no row the
		# patch writes may carry a stray right.
		for r in rows:
			for right in NEVER_FOR_HR_USER:
				self.assertEqual(r.get(right), 0, f"{r.role} level {r.permlevel}: `{right}`")

	def test_a_second_run_changes_nothing(self):
		"""AC-3, on its own: the repeat check, after a first run that is already right."""
		self._seed_one_custom_row()
		patch.execute()
		first = (sorted((r.name, r.role, r.permlevel, r.read, r.write, r.create, r.export)
		                for r in self._custom()), frappe.db.get_default(patch.TRACE))
		patch.execute()
		second = (sorted((r.name, r.role, r.permlevel, r.read, r.write, r.create, r.export)
		                 for r in self._custom()), frappe.db.get_default(patch.TRACE))
		self.assertEqual(second, first)
		self.assertEqual(len(json.loads(second[1])["made"]), 3)

	def test_the_alv590_patch_also_writes_no_stray_right(self):
		from alvoraa_portal.patches.v1_0 import joiner_sign_in_field_level_alv590 as p590
		self._seed_one_custom_row()
		frappe.db.set_default(p590.TRACE, "[]")   # a clean trace
		p590.execute()
		made = json.loads(frappe.db.get_default(p590.TRACE))
		self.assertEqual(len(made), 3)
		for n in made:
			row = frappe.get_doc("Custom DocPerm", n)
			for right in NEVER_FOR_HR_USER:
				self.assertEqual(row.get(right), 0, f"{row.role}: `{right}`")

	def test_a_hand_made_export_is_put_back_and_the_reverse_restores_it(self):
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DOCTYPE,
		                "role": "HR User", "permlevel": 0, "read": 1, "export": 1}
		               ).insert(ignore_permissions=True)
		patch.execute()
		hu = self._custom(role="HR User")[0]
		self.assertEqual((hu.write, hu.create, hu.export), (1, 1, 0))
		patch.reverse()
		hu = self._custom(role="HR User")[0]
		self.assertEqual((hu.write, hu.create, hu.export), (0, 0, 1),
		                 "the reverse did not put back what the patch changed")

	def test_reverse_makes_hr_user_read_only_in_both_tables_and_leaves_the_hold_rows(self):
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DOCTYPE,
		                "role": "HR Manager", "permlevel": 0, "read": 1,
		                "write": 1, "create": 1}).insert(ignore_permissions=True)
		patch.execute()
		patch.reverse()
		self.assertEqual(self._custom(role="HR User", permlevel=0), [],
		                 "the row the patch made was not removed")
		shipped = frappe.db.get_value("DocPerm", {"parent": DOCTYPE, "role": "HR User",
		                                          "permlevel": 0}, ["write", "create"])
		self.assertEqual(tuple(shipped), (0, 0))
		self.assertEqual(sorted(r.role for r in self._custom(permlevel=1)),
		                 ["HR Manager", "System Manager"],
		                 "the reverse took the legal-hold rows away")
		# HR Manager can still set a hold afterwards.
		row = self._row()
		frappe.set_user(self.hm)
		doc = frappe.get_doc(DOCTYPE, row.name)
		doc.legal_hold = 1
		doc.save()
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value(DOCTYPE, row.name, "legal_hold"), 1)

	def test_the_trace_is_merged_not_overwritten(self):
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DOCTYPE,
		                "role": "HR Manager", "permlevel": 0, "read": 1}
		               ).insert(ignore_permissions=True)
		frappe.db.set_default(patch.TRACE, json.dumps({"made": ["earlier"], "changed": {}}))
		patch.execute()
		made = json.loads(frappe.db.get_default(patch.TRACE))["made"]
		self.assertIn("earlier", made)
		self.assertEqual(len(made), 4)

	def test_it_touches_no_employee_permission_row(self):
		"""AC-30, as this slice promises it: 098 changes no permission and no
		permlevel on `Employee`. (That HR User can export Employee today is a
		separate defect, ALV-588, and is deliberately not asserted here.)"""
		def snapshot():
			return (
				frappe.get_all("DocPerm", filters={"parent": "Employee"}, fields=["*"],
				               order_by="name"),
				frappe.get_all("Custom DocPerm", filters={"parent": "Employee"},
				               fields=["*"], order_by="name"),
				frappe.get_all("Property Setter", filters={"doc_type": "Employee",
				               "property": "permlevel"}, fields=["name", "value"],
				               order_by="name"),
			)
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DOCTYPE,
		                "role": "HR Manager", "permlevel": 0, "read": 1,
		                "write": 1, "create": 1}).insert(ignore_permissions=True)
		before = snapshot()
		patch.execute()
		# The patch must have DONE something, or "touched no Employee row" is
		# true of a patch that never ran. Asserted, not assumed.
		self.assertTrue(json.loads(frappe.db.get_default(patch.TRACE) or "{}").get("made"),
		                "the patch made nothing, so this test proves nothing")
		self.assertEqual(snapshot(), before, "the patch touched an Employee permission")
		patch.reverse()
		self.assertEqual(snapshot(), before)
