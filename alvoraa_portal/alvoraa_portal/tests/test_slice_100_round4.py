"""Slice 100 (ALV-585), round 4: what `link_the_employee` now returns for the hire dialog (D28).

The JavaScript test reads a stub reply. This reads the real one. Synthetic people only.
Written by the test engineer, not the builder.
"""
import unittest
from unittest import mock

import frappe
from frappe.utils import add_days, formatdate, nowdate

from alvoraa_portal.joiner_housekeeping import _days
from alvoraa_portal.tests.test_slice_100_documents import TYPE, _Slice100, ed


class TestTheHireReplyCarriesWhatTheDialogNeeds(_Slice100):
	def _aged(self, sub, days):
		frappe.db.sql("update `tabAlvoraa Joiner Submission` set creation = %s where name = %s",
		              (frappe.utils.add_to_date(frappe.utils.now(), days=-days), sub))
		frappe.db.commit()

	def test_slice100_d28_a_failed_copy_names_its_type_and_the_date_follows_the_nightly_job(self):
		sub, _f = self._invite_with_file()
		with mock.patch.object(ed, "store_a_copy", side_effect=RuntimeError("boom")):
			out = self._link(sub)
		self.assertEqual(out["documents_copied"], 0)
		self.assertEqual(out["documents_not_copied_types"], [TYPE])
		self.assertFalse(out["legal_hold"])
		days = _days("alvoraa_joiner_document_days", 45)   # this site holds its own value; never assume 45
		self.assertEqual(out["document_days"], days)
		self.assertEqual(out["delete_on"], formatdate(add_days(nowdate(), days)))
		self.assertFalse(out["invite_older_than_document_days"])

	def test_slice100_d28_the_date_is_read_through_the_nightly_jobs_own_function_not_typed(self):
		"""Pin the clock to 7 through `_days` itself. A typed 45 in the reply would ignore this."""
		sub, _f = self._invite_with_file()
		with mock.patch("alvoraa_portal.joiner_housekeeping._days", return_value=7):
			out = self._link(sub)
		self.assertEqual(out["document_days"], 7)
		self.assertEqual(out["delete_on"], formatdate(add_days(nowdate(), 7)))

	def test_slice100_d28_an_old_invite_says_so(self):
		sub, _f = self._invite_with_file()
		self._aged(sub, 60)
		self.assertTrue(self._link(sub)["invite_older_than_document_days"])

	def test_slice100_d28_a_held_invite_has_no_date(self):
		sub, _f = self._invite_with_file()
		frappe.db.set_value("Alvoraa Joiner Submission", sub, "legal_hold", 1)
		frappe.db.commit()
		out = self._link(sub)
		self.assertTrue(out["legal_hold"])
		self.assertEqual(out["delete_on"], "")

	def test_slice100_d28_all_copied_has_an_empty_failed_list(self):
		sub, _f = self._invite_with_file()
		out = self._link(sub)
		self.assertEqual((out["documents_copied"], out["documents_not_copied_types"]), (1, []))


# ---- ALV-611, widened: can a colleague (not a manager) read HR's note and the document number? -------------------
import json
import urllib.parse

from alvoraa_portal.tests.test_slice_100_proof import _Http


class TestAColleagueReadsWhatHrWrote(_Http):
	"""Measures, not asserts-a-hope. The colleague is `peer_user`: the plain Employee role only, same manager as the
	subject but not the subject's manager, no reports of her own. Run once with no User Permission and once with the
	DTC pattern (a User Permission on Employee that restricts her to her own record)."""
	NOTE = "S100R4REMARKMARKER"
	NUM = "S100R4NUMBER"

	def _ups(self, login):
		return [(u.allow, u.for_value) for u in frappe.get_all("User Permission", filters={"user": login}, fields=["allow", "for_value"])]

	def _read_matrix(self, login, before_read=None):
		dt = urllib.parse.quote("Employee")
		routes = [(f"/api/resource/{dt}/{self.employee}", {}),
		          ("/api/method/frappe.client.get", {"doctype": "Employee", "name": self.employee}),
		          ("/api/method/frappe.desk.form.load.getdoc", {"doctype": "Employee", "name": self.employee})]
		c = self.signed_in(login)
		if before_read:
			before_read()
		out = {"_user_permissions_at_read": self._ups(login)}
		for u, q in routes:
			r = self.get(c, u, **q)
			body = r.get_data(as_text=True)
			out[u.split("/")[-1]] = (r.status_code, self.NOTE in body, self.NUM in body)
		return out

	def _add_up(self):
		if not self._ups(self.peer_user):
			frappe.get_doc({"doctype": "User Permission", "user": self.peer_user, "allow": "Employee",
			                "for_value": self.peer, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.clear_cache(user=self.peer_user)

	def _seed(self):
		self._a_row("Pending")
		row = frappe.db.get_value("Employee Document", {"parent": self.employee, "document_type": TYPE}, "name")
		frappe.db.set_value("Employee Document", row, {"status": "Rejected", "remarks": self.NOTE, "document_number": self.NUM})
		frappe.db.commit()

	def _matrix(self):
		self._seed()
		filt = {"user": self.peer_user, "allow": "Employee"}
		held = frappe.get_all("User Permission", filters=filt, fields=["*"])
		print("\nALV611_UP_HELD_BEFORE", [(h.for_value, h.apply_to_all_doctypes) for h in held])

		def put_back():
			frappe.db.delete("User Permission", filt)
			for h in held:
				frappe.get_doc({"doctype": "User Permission", "user": h.user, "allow": h.allow, "for_value": h.for_value,
				                "apply_to_all_doctypes": h.apply_to_all_doctypes}).insert(ignore_permissions=True)
			frappe.db.commit()
			frappe.clear_cache(user=self.peer_user)
		self.addCleanup(put_back)
		got = {"control_subject_reads_own": self._read_matrix(self.subject_user),
		       "manager": self._read_matrix(self.boss_user)}
		frappe.db.delete("User Permission", filt)
		frappe.db.commit()
		frappe.clear_cache(user=self.peer_user)
		def drop():
			frappe.db.delete("User Permission", filt)
			frappe.db.commit()
			frappe.clear_cache(user=self.peer_user)
		got["colleague_no_user_permission"] = self._read_matrix(self.peer_user, before_read=drop)
		def add():
			self._add_up()
		got["colleague_with_user_permission_on_own_employee"] = self._read_matrix(self.peer_user, before_read=add)
		self.assertTrue(any(v[1] for k, v in got["control_subject_reads_own"].items() if k[0] != "_"),
		                "control cannot read its own note")
		return got

	@unittest.expectedFailure
	def test_slice100_alv611_an_ordinary_colleague_with_no_user_permission_cannot_read_remarks_or_document_number(self):
		"""ALV-611, widened. Expected failure until it is fixed: measured open on a default build, 8 Dec 2026."""
		got = self._matrix()["colleague_no_user_permission"]
		self.assertEqual({k: v for k, v in got.items() if k[0] != "_" and (v[1] or v[2])}, {})

	def test_slice100_alv611_a_user_permission_on_employee_closes_the_colleague_on_all_three_routes(self):
		"""What actually narrows it: the User Permission (DTC's pattern), and the refusal is a real 403."""
		got = self._matrix()["colleague_with_user_permission_on_own_employee"]
		reads = {k: v for k, v in got.items() if k[0] != "_"}
		self.assertEqual(got["_user_permissions_at_read"], [("Employee", self.peer)], "the restriction must be in force at read time")
		self.assertEqual(len(reads), 3)
		self.assertTrue(all(v == (403, False, False) for v in reads.values()), reads)


class TestTheTreeReachesTwoLevelsUp(_Http):
	_seed = TestAColleagueReadsWhatHrWrote._seed
	_ups = TestAColleagueReadsWhatHrWrote._ups
	_read_matrix = TestAColleagueReadsWhatHrWrote._read_matrix
	NOTE = TestAColleagueReadsWhatHrWrote.NOTE
	NUM = TestAColleagueReadsWhatHrWrote.NUM

	"""A grandparent manager (the target's manager's manager), holding the auto-created own-record User Permission,
	reads the target's note and number. Proves the User Permission does not close the chain above the target."""
	def test_slice100_alv611_a_manager_two_levels_up_reads_it_too(self):
		from frappe.utils.password import update_password
		from alvoraa_portal.tests.fixtures_045 import own_user
		from alvoraa_portal.tests import fixtures_078 as fx
		self._seed()
		gu = own_user("s100r4gboss", ("Employee",))
		update_password(gu, self.pw)
		frappe.db.set_value("User", gu, "last_password_reset_date", frappe.utils.nowdate())
		g = fx.own_employee("S100R4GBoss", user=gu)
		# ERPNext strips the Employee role from a User saved while no Employee is linked to it
		# (employee.validate_employee_role, a User validate hook). On a new site the first own_user above
		# lost the role that way, and with no read right at all every route said 403 - the tree was never asked.
		# The employee is linked now, so the role can be given back and it stays.
		own_user("s100r4gboss", ("Employee",))
		self.assertIn("Employee", frappe.get_roles(gu), "without the role the 403 would say nothing about the tree")
		boss = frappe.db.get_value("Employee", self.employee, "reports_to")
		doc = frappe.get_doc("Employee", boss)
		doc.reports_to = g
		doc.save(ignore_permissions=True)
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value("Employee", self.employee, "reports_to"), boss)
		frappe.db.delete("User Permission", {"user": gu, "for_value": ["!=", g]})   # leave only her own-record row
		frappe.db.commit()
		frappe.clear_cache(user=gu)
		frappe.cache.delete_key("user_permissions")
		print("GBOSS_TREE", frappe.get_all("Employee", filters={"name": ["in", [g, boss, self.employee]]}, fields=["name", "reports_to", "lft", "rgt"]))
		got = self._read_matrix(gu)
		print("GBOSS", got)
		self.assertEqual({r for r in got["_user_permissions_at_read"] if r[0] == "Employee"}, {("Employee", g)}, "she holds only her own-record row")
		self.assertTrue(all(v[0] == 200 and v[1] and v[2] for k, v in got.items() if k[0] != "_"), got)


class TestTheSwitchedOffChaseGivesTheRightFigures(_Slice100):
	"""AC-113. The engineer's test only checks the figures are integers. This one checks they are the right ones, by
	difference, because the site holds other people's open documents: one more open document for a person with a
	login is exactly +1 document and (when she owed nothing else) +1 person; nothing is sent."""

	def test_slice100_ac113_one_more_open_document_adds_one_to_the_off_count_and_nothing_is_sent(self):
		from alvoraa_portal.tests.fixtures_045 import own_user
		user = own_user("s100r4chase", ("Employee",))
		was = frappe.db.get_value("Employee", self.employee, ["user_id", "status"], as_dict=True)
		was_switch = frappe.db.get_default(ed.CHASE_KEY)
		self.addCleanup(lambda: (frappe.db.set_value("Employee", self.employee, dict(was)),
		                         frappe.db.set_default(ed.CHASE_KEY, was_switch or ""), frappe.db.commit()))
		frappe.db.set_value("Employee", self.employee, {"user_id": user, "status": "Active"})
		frappe.db.set_default(ed.CHASE_KEY, "0")
		frappe.db.commit()
		collected = frappe.get_all("Employee Document Type", filters={"collect_from": "Employee"}, pluck="name")
		owed_already = frappe.db.exists("Employee Document", {
			"parent": self.employee, "parenttype": "Employee", "document_type": ["in", collected],
			"status": ["in", list(ed.OPEN_STATUSES)]})
		with mock.patch.object(ed, "feature_enabled", return_value=True), mock.patch("frappe.sendmail") as mail:
			before = ed.chase_documents()
			self._a_row("Pending")
			after = ed.chase_documents()
		mail.assert_not_called()
		self.assertEqual(after["documents"] - before["documents"], 1)
		self.assertEqual(after["people"] - before["people"], 0 if owed_already else 1)

