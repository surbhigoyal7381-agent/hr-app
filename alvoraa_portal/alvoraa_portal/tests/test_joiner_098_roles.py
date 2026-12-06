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
from alvoraa_portal.tests import fixtures_079 as fx
from alvoraa_portal.tests.fixtures_045 import Wave4Base, own_user

DOCTYPE = "Alvoraa Joiner Submission"
LOG = "Alvoraa Photo Access Log"
NEVER_FOR_HR_USER = ("export", "report", "delete", "import", "share", "submit",
                     "cancel", "amend", "email", "print")


class _Base(Wave4Base):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.hu = own_user("s098hu", ("Employee", "HR User"))
		cls.hm = own_user("s098hm", ("Employee", "HR Manager"))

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

	def _row(self, name="S098 Row", mobile="+91 98100 09801"):
		frappe.set_user("Administrator")
		return fx.a_row(full_name=name, login_id=mobile)


class TestRoleSplit(_Base):
	def test_hr_roles_was_not_widened(self):
		"""AC-10. The first tuple still gates export and purge."""
		self.assertEqual(joiner_invite.HR_ROLES, ("HR Manager", "System Manager"))
		self.assertIn("HR User", joiner_invite.HR_ROLES_WIDE)

	def test_hr_user_can_invite_count_and_cancel(self):
		row = self._row()
		frappe.set_user(self.hu)
		out = joiner_invite.make_sign_in(submission=row.name)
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
					with self.assertRaises(frappe.PermissionError):
						call()
				frappe.set_user("Administrator")
				self.assertEqual(logged.call_args.args[1], f"{joiner_invite.ENDPOINT}.{name}")
		self.assertFalse(frappe.db.get_value(DOCTYPE, row.name, "erased_on"),
		                 "an HR User's purge went through")

	def test_a_plain_employee_is_refused_all_five(self):
		emp = own_user("s098emp", ("Employee",))
		row = self._row()
		frappe.set_user(emp)
		for call in (
			lambda: joiner_invite.make_sign_in(submission=row.name),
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
		out = joiner_invite.make_sign_in(submission=row.name)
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
			out = joiner_invite.make_sign_in(submission=row.name)
		self.assertTrue(out["password"])
		self.assertTrue(frappe.db.get_value(DOCTYPE, row.name, "user"))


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

	def test_a_site_with_custom_rows_gets_exactly_three_and_a_second_run_adds_none(self):
		frappe.get_doc({"doctype": "Custom DocPerm", "parent": DOCTYPE,
		                "role": "HR Manager", "permlevel": 0, "read": 1,
		                "write": 1, "create": 1}).insert(ignore_permissions=True)
		patch.execute()
		patch.execute()
		added = [r for r in self._custom() if r.role != "HR Manager" or r.permlevel]
		self.assertEqual(sorted((r.role, r.permlevel) for r in added),
		                 [("HR Manager", 1), ("HR User", 0), ("System Manager", 1)])
		hu = [r for r in added if r.role == "HR User"][0]
		self.assertTrue(hu.write and hu.create and hu.read)
		self.assertFalse(hu.export)
		self.assertEqual(len(json.loads(frappe.db.get_default(patch.TRACE))["made"]), 3)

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
		patch.reverse()
		self.assertEqual(snapshot(), before)
