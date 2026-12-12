"""Attendance export, slice 100: the independent proof (step 4 of /slice-build).

The engineer's own file (`test_attendance_export`) leaves four things unproved, and
this file proves them:

1. A set LARGER THAN ONE PAGE comes out whole (AC-2, AC-3, AC-61, SEC-1 test 2). The
   engineer's file only checks which numbers are passed to `team_days`. Here 2,116
   real submitted days are seeded, so the screen's page (50) and its safety net
   (2,000) are both too small, and the file must still hold every one.
2. EVERY FILTER the screen can send gives the screen's set (AC-2): branch, department,
   one person, each chip, a narrower period, and the Group by. Every expected number
   is worked out from the seeding arithmetic and NOT read from the code under test,
   so the check is not circular; it is also compared with `team_days` itself.
3. SCOPE edges the engineer's file does not reach: a branch name shared by two
   companies, a role revoked between two calls, a manager's own line, an employee with
   nobody reporting to them.
4. The formula guard on every text column of the writer, and the raw bytes (one BOM,
   CRLF only).

Built on the engineer's fixture (`build`, `clear`, `state`) so there is one definition of
"the five people and the callers"; each class here seeds only what it adds, registers it
in `state` so `clear()` removes it, and the endpoint's audit rows are deleted after each
test.
"""

import os
import re
import time
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_export as export
from alvoraa_portal.tests import test_attendance_export as base
from alvoraa_portal.tests.test_attendance_export import (COMPANY_A, COMPANY_B, LOG, NO_ROLE, STORE_1,
														 STORE_2, ExportBase, _attendance, _employee, _permit,
														 _user, parse, state)

BIG = {"from_date": "2026-06-01", "to_date": "2026-08-31"}      # 92 days counted, 91 apart
BIG_DAYS = [add_days("2026-06-01", i) for i in range(92)]
PEOPLE = 23                                                      # 23 x 92 = 2,116 > 2,000
DEPT_NAME = "ALV100 Verify Dept"
EVERYTHING = 10_000_000


def screen(user, **flt):
	"""What the screen itself would show, every row requested: (pairs, total)."""
	frappe.set_user(user)
	frappe.clear_cache(user=user)
	try:
		out = ac.team_days(page_length=EVERYTHING, limit=EVERYTHING, **flt)
	finally:
		frappe.set_user("Administrator")
	return {(r["employee"], r["date"]) for r in out["rows"]}, out["total"]


class TestTheWholeFilteredSet(ExportBase):
	"""2,116 days for 23 people; person 0-2 Absent all period, person 3 Half Day,
	people 0-9 in a department. Every figure below comes from that arithmetic."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.dept = frappe.get_doc({"doctype": "Department", "department_name": DEPT_NAME,
								   "company": COMPANY_A, "parent_department": "All Departments"}
								  ).insert(ignore_permissions=True).name
		cls.bulk = []
		for i in range(PEOPLE):
			extra = {"department": cls.dept} if i < 10 else {}
			cls.bulk.append(_employee("A100Bulk%02d" % i, COMPANY_A, STORE_1, "B%02d" % i, **extra))
		state["emps"] += cls.bulk
		started = time.monotonic()
		for i, emp in enumerate(cls.bulk):
			for day in BIG_DAYS:
				if i < 3:
					_attendance(emp, day, status="Absent", in_time=None, out_time=None, working_hours=0)
				elif i == 3:
					_attendance(emp, day, status="Half Day")
				else:
					_attendance(emp, day)
		frappe.db.commit()
		print("\n[verify] seeded %d Attendance rows in %.0f s" % (PEOPLE * 92, time.monotonic() - started))
		cls.ids = set(cls.bulk)

	@classmethod
	def tearDownClass(cls):
		super().tearDownClass()
		frappe.db.delete("Department", {"name": cls.dept})
		frappe.db.commit()

	def mine(self, reply):
		return [r for r in parse(reply)[1] if r["Record ID"] in self.ids]

	def test_the_fixture_is_bigger_than_the_screens_page_and_its_safety_net(self):
		"""The control: if the page or the safety net were the limit, this is where it would show."""
		frappe.set_user(state["sysman"])
		try:
			page = ac.team_days(**BIG)                       # the screen's own call: 50 a page
			net = ac.team_days(page_length=EVERYTHING, **BIG)  # still held by limit=2000
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(len(page["rows"]), 50)
		self.assertGreaterEqual(page["total"], PEOPLE * 92)
		self.assertEqual(len(net["rows"]), 2000, "the safety net is real: it is what the export must get past")

	def test_a_set_larger_than_one_page_and_the_safety_net_comes_out_whole_AC3_AC61(self):
		began = time.monotonic()
		out = self.call(state["sysman"], **BIG)
		seconds = time.monotonic() - began
		print("\n[verify] export of %d rows took %.1f s (budget: under 30 s)" % (out["rows"], seconds))
		pairs, total = screen(state["sysman"], **BIG)
		rows = parse(out)[1]
		self.assertEqual(out["rows"], total, "reply says the screen's total")
		self.assertEqual(len(rows), out["rows"], "and the file holds that many data lines")
		self.assertGreater(len(rows), 2000, "past the page and the safety net")
		mine = self.mine(out)
		self.assertEqual(len(mine), PEOPLE * 92)                      # worked out, not read from code
		self.assertEqual({(r["Record ID"], r["Date"]) for r in mine},
						 {(e, d) for e in self.ids for d in BIG_DAYS}, "no day dropped, none twice")
		self.assertEqual({(r["Record ID"], r["Date"]) for r in rows}, pairs)
		self.assertEqual(out["csv"].count("\r\n"), out["rows"] + 1, "the client's own check (AC-60)")
		self.assertLess(seconds, 30, "NFR: an export finishes in under 30 s")
		self.assertIn("; %d rows; " % out["rows"], self.audit()[-1].reference_name)

	def test_every_filter_the_screen_can_send_gives_the_screens_set_AC2_SEC1(self):
		july = {"from_date": "2026-07-01", "to_date": "2026-07-31"}
		cases = [   # name, filters, how many of OUR days the file must hold
			("no filter", {}, PEOPLE * 92),
			("one branch", {"branch": STORE_1}, PEOPLE * 92),
			("the other branch", {"branch": STORE_2}, 0),
			("one department", {"department": self.dept}, 10 * 92),
			("one person", {"employee": self.bulk[0]}, 92),
			("chip Absent", {"only": "absent"}, 3 * 92),
			("chip Short hours", {"only": "short"}, 92),
			("one month", july, PEOPLE * 31),
			("department and chip", {"department": self.dept, "only": "absent"}, 3 * 92),
			("branch, department, chip, month",
			 {"branch": STORE_1, "department": self.dept, "only": "short", **july}, 31),
		]
		for name, flt, expected in cases:
			for group in ("person", "date"):
				with self.subTest(case=name, group=group):
					window = {**BIG, **{k: v for k, v in flt.items() if k in ("from_date", "to_date")}}
					rest = {k: v for k, v in flt.items() if k not in ("from_date", "to_date")}
					out = self.call(state["sysman"], group=group, **window, **rest)
					pairs, total = screen(state["sysman"], **window, **rest)
					self.assertEqual(len(self.mine(out)), expected)
					self.assertEqual({(r["Record ID"], r["Date"]) for r in parse(out)[1]}, pairs)
					self.assertEqual(out["rows"], total)
					keys = [(r["Date"], r["Name"].casefold()) if group == "date"
							else (r["Name"].casefold(), r["Record ID"], r["Date"]) for r in parse(out)[1]]
					self.assertEqual(keys, sorted(keys), "Group by only orders the rows (AC-5)")

	def test_a_branch_hr_login_gets_a_big_set_only_for_their_branch_and_the_other_store_is_empty_AC9(self):
		"""Control for the big fixture: all 23 are in STORE_1, so the store HR login gets them all
		and a person in STORE_2 for the same days would be absent."""
		out = self.call(state["store"], **BIG)
		self.assertEqual(len(self.mine(out)), PEOPLE * 92)
		elsewhere = _employee("A100Elsewhere", COMPANY_A, STORE_2, "EL1")
		state["emps"].append(elsewhere)
		_attendance(elsewhere, BIG_DAYS[0])
		frappe.db.commit()
		self.assertNotIn(elsewhere, {r["Record ID"] for r in parse(self.call(state["store"], **BIG))[1]})
		self.assertIn(elsewhere, {r["Record ID"] for r in parse(self.call(state["sysman"], **BIG))[1]})


class TestScopeEdges(ExportBase):
	def test_a_branch_name_shared_by_two_companies_does_not_cross_the_company_fence(self):
		"""`in_b` is in COMPANY_B at STORE_2. An HR login of company A with a Branch permission on
		STORE_2 must get `in_theirs` (company A, STORE_2) and never `in_b`."""
		login = _user("A100Twobranch", ("HR User",))
		emp = _employee("A100Twobranch", COMPANY_A, STORE_1, "TB1", user_id=login)
		state["users"].append(login)
		state["emps"].append(emp)
		frappe.db.delete("User Permission", {"user": login})
		_permit(login, "Company", COMPANY_A)
		_permit(login, "Branch", STORE_2)
		frappe.db.commit()
		got = base.ids(self.call(login))
		self.assertEqual(got, {state["in_theirs"]}, "own company AND own branch, nothing else")
		self.assertIn(state["in_b"], base.ids(self.call(state["sysman"])), "the control: in_b has days")

	def test_a_named_person_with_no_branch_is_refused_to_a_branch_login_and_allowed_to_company_hr_SEC3_SEC4(self):
		self.refused(state["store"], employee=state["no_branch"])
		self.assertEqual(base.count(self.call(state["company_hr"], employee=state["no_branch"])), 3)

	def test_a_branch_the_caller_does_not_hold_gives_a_file_with_nobody_in_it_SEC2(self):
		out = self.call(state["store"], branch=STORE_2)
		self.assertEqual(parse(out)[1], [])
		self.assertEqual(out["rows"], 0)
		self.assertEqual(base.ids(self.call(state["sysman"], branch=STORE_2)), {state["in_theirs"], state["in_b"]})

	def test_a_role_revoked_between_two_calls_ends_the_download_at_once(self):
		self.assertTrue(base.ids(self.call(state["store"])))
		frappe.get_doc("User", state["store"]).remove_roles("HR User")
		frappe.db.commit()
		try:
			self.refused(state["store"], NO_ROLE)
		finally:
			frappe.get_doc("User", state["store"]).add_roles("HR User")
			frappe.db.commit()
		self.assertTrue(base.ids(self.call(state["store"])), "the control: the role is back")

	def test_a_manager_sees_only_their_own_line_and_cannot_download_it(self):
		frappe.set_user(state["boss"])
		frappe.clear_cache(user=state["boss"])
		try:
			view = ac.team_days(**base.WINDOW)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual({r["employee"] for r in view["rows"]}, {state["in_mine"]})
		self.assertEqual(len(view["rows"]), 3)
		self.assertFalse(view["can_export"])
		self.refused(state["boss"], NO_ROLE)

	def test_an_employee_with_nobody_reporting_to_them_gets_nothing_and_no_file(self):
		frappe.set_user(state["plain"])
		frappe.clear_cache(user=state["plain"])
		try:
			view = ac.team_days(**base.WINDOW)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(view["rows"], [])
		self.assertTrue(view["nobody"])
		self.assertNotIn("can_export", view)
		self.refused(state["plain"], NO_ROLE)

	def test_a_login_holding_the_review_right_but_no_hr_role_is_refused_by_the_role_gate_alone_AC16(self):
		"""A customer's own role that holds `submit` on Attendance Request passes `_may_review()`. The
		HR-role test must refuse it on its own, so the second gate is not the only thing in the way."""
		with patch.object(ac, "_may_review", return_value=True):
			for who in ("boss", "plain"):
				self.refused(state[who], NO_ROLE)
			self.assertTrue(base.ids(self.call(state["store"])), "the control: an HR login still passes")

	def test_an_hr_role_without_the_review_right_is_refused_by_the_second_gate_alone_AC23(self):
		"""The mirror of the test above: the HR role is there, the right to review is not (a customer who
		took `submit` off Attendance Request from HR). `team_days` would send that login down the
		manager path, so the export must refuse before it runs, and the screen must show no button."""
		with patch.object(ac, "_may_review", return_value=False), patch.object(export, "team_days") as td:
			self.refused(state["store"], NO_ROLE)
			td.assert_not_called()
		with patch.object(ac, "_may_review", return_value=False):
			self.assertEqual(self._standing(state["store"]), "no")
		self.assertEqual(self._standing(state["store"]), "yes", "the control: with the right, the same login is a yes")

	def _standing(self, user):
		frappe.set_user(user)
		frappe.clear_cache(user=user)
		try:
			return ac._export_standing()
		finally:
			frappe.set_user("Administrator")

	def test_a_crash_while_reading_leaves_no_file_and_no_made_row(self):
		with patch.object(export, "team_days", side_effect=RuntimeError("boom")):
			with self.assertRaises(RuntimeError):
				self.call(state["sysman"])
		self.assertEqual([a for a in self.audit() if a.reference_name.startswith("made")], [])


class TestNothingIsKept(ExportBase):
	def test_no_file_on_disk_and_no_row_in_the_cache_afterwards_AC75_SEC7(self):
		"""The File table is checked by the engineer's file. This checks the disk itself and Redis: the
		file's content is in the reply and nowhere else."""
		roots = [frappe.get_site_path("public", "files"), frappe.get_site_path("private", "files")]

		def on_disk():
			return {os.path.join(d, f) for r in roots for d, _dirs, fs in os.walk(r) for f in fs}

		def in_cache():
			found = []
			for key in frappe.cache.scan_iter(match="*"):
				if frappe.cache.type(key) != b"string":     # job queues and hashes are other kinds of key
					continue
				value = frappe.cache.get(key)
				if isinstance(value, bytes) and (b"A100Mine" in value or state["in_mine"].encode() in value):
					found.append(key)
			return found

		before = on_disk()
		out = self.call(state["sysman"])
		self.assertIn(state["in_mine"], out["csv"], "the control: the file really holds the person")
		self.assertEqual(on_disk(), before)
		self.assertEqual(in_cache(), [], "no attendance row in the cache")


class TestTheFileBytes(FrappeTestCase):
	"""Pure writer tests: no database. Every source the writer reads is a trigger character."""

	def sample(self, **over):
		row = {"employee": "-E1", "employee_name": "=N", "branch": "+B", "department": "@D",
			   "date": "-d", "status": "=S", "shift": "+SH", "in_time": "@in", "out_time": "\tout",
			   "hours": 8, "punches": 2, "counted": 2, "late": True, "early": True, "flag": "absent"}
		row.update(over)
		return {"people": [{"name": "-E1", "employee_number": "=1+1", "company": "@C"}],
				"from_date": "a", "to_date": "b", "rows": [row]}

	def test_every_text_column_is_guarded_and_every_other_is_generated_SEC11(self):
		import csv
		import io
		text = export._csv(self.sample(), "person")
		header, line = list(csv.reader(io.StringIO(text[1:], newline="")))
		self.assertEqual(len(header), 17)  # ALV-649 added "Counted"
		text_columns = ["Record ID", "Employee number", "Name", "Company", "Branch", "Department", "Date",
						"Status", "Shift", "First in", "Last out"]
		for name in text_columns:
			cell = line[header.index(name)]
			self.assertTrue(cell.startswith("'"), "%s was %r" % (name, cell))
		for name in ("Hours", "Punches", "Counted", "Late in", "Left early", "Needs a look"):
			self.assertFalse(line[header.index(name)][:1] in "=+-@\t\r", name)

	def test_one_bom_crlf_and_no_bare_line_break_AC38_AC41(self):
		text = export._csv(self.sample(employee_name="two\nlines\r\nhere"), "person")
		data = text.encode("utf-8")
		self.assertEqual(data[:3], b"\xef\xbb\xbf")
		self.assertNotIn(b"\xef\xbb\xbf", data[3:])
		self.assertIsNone(re.search(r"(?<!\r)\n", text), "a bare LF")
		self.assertIsNone(re.search(r"\r(?!\n)", text), "a bare CR")
		self.assertEqual(text.count("\r\n"), 2, "header and one row: nothing inside a cell")


class TestHttpProof(FrappeTestCase):
	"""Real requests: the limiter and the method check only act on one."""

	URL = base.TestOverRealHttp.URL
	signed_in = base.TestOverRealHttp.signed_in
	post = base.TestOverRealHttp.post
	rows = base.TestOverRealHttp.rows

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		base.clear()
		base.build()
		cls.pw = frappe.generate_hash(length=16)
		for login in (state["store"], state["sysman"], state["plain"]):
			update_password(login, cls.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		base.clear()
		super().tearDownClass()

	setUp = base.TestOverRealHttp.setUp
	tearDown = base.TestOverRealHttp.tearDown

	def test_the_limit_is_per_user_and_the_refused_call_carries_no_file_AC20(self):
		store, token = self.signed_in(state["store"])
		for _i in range(10):
			self.assertEqual(self.post(store, token).status_code, 200)
		refused = self.post(store, token)
		self.assertEqual(refused.status_code, 429)
		self.assertNotIn("\ufeff", refused.get_data(as_text=True))
		self.assertNotIn("Record ID", refused.get_data(as_text=True))
		sysman, token2 = self.signed_in(state["sysman"])
		self.assertEqual(self.post(sysman, token2).status_code, 200, "another person's limit is their own")

	def test_a_chip_that_is_not_a_chip_is_refused_over_http_and_builds_nothing(self):
		client, token = self.signed_in(state["sysman"])
		for bad in ("bulk", "x' OR '1'='1", "ok"):   # "held" is a real chip since slice 102
			r = self.post(client, token, only=bad)
			self.assertGreaterEqual(r.status_code, 400, bad)
			self.assertNotIn("Record ID", r.get_data(as_text=True))
		self.assertEqual(self.rows(), 0)

	def test_a_plain_employee_gets_the_same_sentence_over_http_as_any_refusal(self):
		client, token = self.signed_in(state["plain"])
		r = self.post(client, token)
		self.assertEqual(r.status_code, 403)
		self.assertIn(NO_ROLE, r.get_data(as_text=True))
		self.assertNotIn("Record ID", r.get_data(as_text=True))
		self.assertEqual(self.rows(), 1)
