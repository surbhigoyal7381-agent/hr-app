"""Attendance export (folder `100-attendance-report-export-and-filters`): download the
team's days as a CSV.

NAMED `test_attendance_export`, NOT `test_slice_100_*`: the employee-documents slice
already owns that prefix.

**The fixture rule, stated once because it is where this goes wrong.** A test that
asserts "the other store is not in the file" against an EMPTY file passes for ever.
So the fixture inserts submitted `Attendance` rows (three per person, at fixed past
dates, so a month-end cannot empty the window), every scope test says the exact ids
and the exact row count it expects, and every "absent" check is paired with a caller
who does have that person.

The fixture is built once, COMMITTED, and removed in `tearDownClass`: the endpoint
commits (the audit row is committed on purpose), so nothing here could be rolled
back by the test framework.

Every assertion on a file is made on the fixture's own people (`MINE`), because the
site may hold other suites' people.
"""

import ast
import csv
import io
import json
import os
import re
from contextlib import nullcontext
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_goals.tests.utils import ensure_gender
from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_export as export
from alvoraa_portal.tests.fixtures_043 import ensure_company

LOG = "Alvoraa Photo Access Log"
SHIFT = "ALV100 Export Day"
TRACKED = "ALV100 Export Tracked"   # a shift that ticks "enable early exit marking"
COMPANY_A, ABBR_A = "ALV100 Export Co A", "A1EA"
COMPANY_B, ABBR_B = "ALV100 Export Co B", "A1EB"
STORE_1, STORE_2 = "ALV100 Store One", "ALV100 Store Two"
DAYS = ("2026-10-05", "2026-10-06", "2026-10-07")
WINDOW = {"from_date": DAYS[0], "to_date": DAYS[-1]}
NO_ROLE = ("You cannot download the attendance list. If you think you should be able to, "
           "ask your administrator.")
CENTRAL = ("Downloading is not available for a login that is not limited to a company. "
           "Ask your administrator.")
TOO_MANY = ("You have made 10 downloads in the last 10 minutes. Please wait a few minutes and "
            "try again. Your filters are kept.")
HEADER = ("Record ID,Employee number,Name,Company,Branch,Department,Date,Status,Shift,First in,"
          "Last out,Hours,Punches,Counted,Late in,Left early,Needs a look")
DESIG = "ALV100-DESIGNATION-MARKER"

state = {}


def parse(reply):
	"""The reply's CSV as (header, list of dict rows), after checking the BOM."""
	text = reply["csv"]
	assert text[0] == "﻿" and text[1] != "﻿", "one BOM, once"
	lines = list(csv.reader(io.StringIO(text[1:], newline="")))
	header, data = lines[0], lines[1:]
	return header, [dict(zip(header, r)) for r in data]


def ids(reply):
	return {r["Record ID"] for r in parse(reply)[1] if r["Record ID"] in state["mine"]}


def count(reply):
	return len([r for r in parse(reply)[1] if r["Record ID"] in state["mine"]])


def _user(first, roles=()):
	email = "%s.a100x@example.com" % first.lower()
	if not frappe.db.exists("User", email):
		u = frappe.get_doc({"doctype": "User", "email": email, "first_name": first,
		                    "send_welcome_email": 0}).insert(ignore_permissions=True)
		for r in roles:
			u.add_roles(r)
	return email


def _branch(name):
	if not frappe.db.exists("Branch", name):
		frappe.get_doc({"doctype": "Branch", "branch": name}).insert(ignore_permissions=True)
	return name


def _employee(first, company, branch, number, user_id=None, status="Active", designation=None, **more):
	doc = {"doctype": "Employee", "first_name": first, "company": company,
	       "date_of_birth": "1970-01-01", "date_of_joining": "2000-01-01",
	       "gender": ensure_gender(), "status": status, "default_shift": SHIFT,
	       "employee_number": number}
	if branch:
		doc["branch"] = branch
	if user_id:
		doc["user_id"] = user_id
	if designation:
		doc["designation"] = designation
	doc.update(more)
	return frappe.get_doc(doc).insert(ignore_permissions=True).name


def _attendance(emp, date, **more):
	doc = {"doctype": "Attendance", "employee": emp, "attendance_date": date,
	       "status": "Present", "shift": SHIFT,
	       "in_time": date + " 09:07:00", "out_time": date + " 18:02:00",
	       "working_hours": 8.92}
	doc.update(more)
	d = frappe.get_doc(doc)
	d.insert(ignore_permissions=True)
	d.submit()


def _permit(user, allow, value):
	frappe.get_doc({"doctype": "User Permission", "user": user, "allow": allow,
	                "for_value": value, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)


def build():
	"""Five people across two companies, three submitted days each, and the callers."""
	frappe.set_user("Administrator")
	if not frappe.db.exists("Shift Type", SHIFT):
		frappe.get_doc({"doctype": "Shift Type", "name": SHIFT, "start_time": "09:00:00",
		                "end_time": "18:00:00"}).insert(ignore_permissions=True)
	for name, abbr in ((COMPANY_A, ABBR_A), (COMPANY_B, ABBR_B)):
		ensure_company(name, abbr)
		frappe.db.set_value("Company", name, "creation", "2000-01-01 00:00:00", update_modified=False)
	s = state
	if not frappe.db.exists("Designation", DESIG):
		frappe.get_doc({"doctype": "Designation", "designation_name": DESIG}).insert(ignore_permissions=True)
	_branch(STORE_1)
	_branch(STORE_2)
	# `in_mine` and `in_b` SHARE an Employee number on purpose (AC-85); `no_branch`'s is blank (AC-84).
	s["in_mine"] = _employee("A100Mine", COMPANY_A, STORE_1, "1043", designation=DESIG)
	s["in_theirs"] = _employee("A100Theirs", COMPANY_A, STORE_2, "A-77")
	s["no_branch"] = _employee("A100Nobranch", COMPANY_A, None, "")
	s["in_b"] = _employee("A100Otherco", COMPANY_B, STORE_2, "1043")
	s["gone"] = _employee("A100Gone", COMPANY_A, STORE_1, "9", status="Left", relieving_date="2026-09-01")
	s["mine"] = {s["in_mine"], s["in_theirs"], s["no_branch"], s["in_b"], s["gone"]}
	for who in ("in_mine", "in_theirs", "no_branch", "in_b", "gone"):
		for day in DAYS:
			_attendance(s[who], day)

	# Callers.
	s["store"] = _user("A100Storehr", ("HR User",))
	s["store_emp"] = _employee("A100Storehr", COMPANY_A, STORE_1, "5", user_id=s["store"])
	_permit(s["store"], "Branch", STORE_1)
	s["company_hr"] = _user("A100Companyhr", ("HR Manager",))
	_permit(s["company_hr"], "Company", COMPANY_A)
	s["central"] = _user("A100Centralhr", ("HR Manager", "HR User"))
	s["sysman"] = _user("A100Sysman", ("System Manager",))
	s["boss"] = _user("A100Boss")
	s["boss_emp"] = _employee("A100Boss", COMPANY_A, STORE_1, "6", user_id=s["boss"])
	frappe.db.set_value("Employee", s["in_mine"], "reports_to", s["boss_emp"])
	s["plain"] = _user("A100Plain")
	s["plain_emp"] = _employee("A100Plain", COMPANY_A, STORE_1, "7", user_id=s["plain"])
	s["users"] = [s[k] for k in ("store", "company_hr", "central", "sysman", "boss", "plain")]
	s["emps"] = list(s["mine"]) + [s["store_emp"], s["boss_emp"], s["plain_emp"]]
	frappe.db.commit()


def clear():
	"""Remove this module's fixtures, including ones an earlier PROCESS left behind.

	`state` only knows what this process built. A run that died part-way (or an earlier run
	whose set-up failed) leaves users and employees on the site that `state` has never heard
	of, and the next run then fails in set-up with a duplicate-user error before any test
	body runs. So the leftovers are found by their names: every employee here starts with
	"A100" or "A101" and every login ends ".a100x@example.com"."""
	frappe.set_user("Administrator")
	s = state
	s["emps"] = sorted(set(s.get("emps", [])) | set(frappe.get_all(
		"Employee", or_filters=[["first_name", "like", "A100%"], ["first_name", "like", "A101%"]],
		pluck="name")))
	s["users"] = sorted(set(s.get("users", [])) | set(frappe.get_all(
		"User", filters={"name": ["like", "%.a100x@example.com"]}, pluck="name")))
	frappe.db.delete(LOG, {"source": "Attendance export"})
	frappe.db.delete("Attendance", {"employee": ("in", s.get("emps", []))})
	frappe.db.delete("Employee Checkin", {"employee": ("in", s.get("emps", []))})
	frappe.db.delete("User Permission", {"user": ("in", s.get("users", []))})
	for e in s.get("emps", []):
		frappe.delete_doc("Employee", e, force=1, ignore_permissions=True)
	for u in s.get("users", []):
		frappe.delete_doc("User", u, force=1, ignore_permissions=True)
	for b in (STORE_1, STORE_2):
		frappe.db.delete("Branch", {"name": b})
	frappe.db.delete("Designation", {"name": DESIG})
	frappe.db.delete("Shift Type", {"name": TRACKED})
	frappe.db.commit()


class ExportBase(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		clear()
		build()

	@classmethod
	def tearDownClass(cls):
		clear()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.delete(LOG, {"source": "Attendance export"})
		frappe.db.commit()

	def call(self, user, **kw):
		frappe.set_user(user)
		frappe.clear_cache(user=user)
		try:
			return export.export_team_days_csv(**{**WINDOW, **kw})
		finally:
			frappe.set_user("Administrator")

	def audit(self):
		frappe.db.rollback()    # only what was committed
		return frappe.get_all(LOG, filters={"source": "Attendance export"},
		                      fields=["name", "reference_name", "viewed_by", "employee", "company"],
		                      order_by="creation asc")

	def refused(self, user, sentence=None, **kw):
		with self.assertRaises(frappe.PermissionError) as cm:
			self.call(user, **kw)
		if sentence:
			self.assertEqual(str(cm.exception), sentence)


class TestWhoGetsWhat(ExportBase):
	def test_the_fixture_can_fail_AC8(self):
		"""System Manager: every ACTIVE person of the fixture, three days each, and not `gone`."""
		out = self.call(state["sysman"])
		self.assertEqual(ids(out), state["mine"] - {state["gone"]})
		self.assertEqual(count(out), 12)
		self.assertNotIn(state["gone"], {r["Record ID"] for r in parse(out)[1]})   # AC-7

	def test_administrator_gets_the_same_AC12(self):
		out = self.call("Administrator")
		self.assertEqual(ids(out), state["mine"] - {state["gone"]})

	def test_a_store_hr_login_gets_their_own_store_only_AC9_AC10(self):
		out = self.call(state["store"])
		self.assertEqual(ids(out), {state["in_mine"]})
		self.assertEqual(count(out), 3)
		# the control: the same people ARE in a wider caller's file
		wide = self.call(state["sysman"])
		self.assertTrue({state["in_theirs"], state["no_branch"]} <= ids(wide))
		self.assertEqual({r["Branch"] for r in parse(wide)[1] if r["Record ID"] == state["no_branch"]},
		                 {"No branch set"})

	def test_a_company_hr_login_gets_their_company_only_AC11(self):
		out = self.call(state["company_hr"])
		self.assertEqual(ids(out), {state["in_mine"], state["in_theirs"], state["no_branch"]})
		self.assertEqual(count(out), 9)
		self.assertIn(state["in_b"], ids(self.call(state["sysman"])))

	def test_the_company_column_names_two_companies_AC15(self):
		rows = {r["Record ID"]: r["Company"] for r in parse(self.call(state["sysman"]))[1]}
		self.assertEqual(rows[state["in_mine"]], COMPANY_A)
		self.assertEqual(rows[state["in_b"]], COMPANY_B)

	def test_a_named_person_outside_the_scope_is_refused_AC14(self):
		self.refused(state["store"], employee=state["in_theirs"])
		self.assertEqual([a.reference_name.split(";")[0] for a in self.audit()], ["refused: no permission"])
		out = self.call(state["store"], employee=state["in_mine"])
		self.assertEqual(count(out), 3)

	def test_the_leaver_fence_holds_with_a_company_permission_and_a_leaver_is_refused_without_one_AC6(self):
		"""Store HR whose own record is Left. HRMS gave them a Company permission when the
		record was made, so (a) they are still fenced to their branch; (b) with the Company
		permissions deleted they are central, and refused (Q-15)."""
		frappe.db.set_value("Employee", state["store_emp"], "status", "Left")
		frappe.db.commit()
		try:
			out = self.call(state["store"])
			self.assertEqual(ids(out), {state["in_mine"]})
			self.assertEqual(count(out), 3)
			self.assertEqual(count(self.call(state["sysman"])), 12, "the control")
			frappe.db.delete("User Permission", {"user": state["store"], "allow": "Company"})
			frappe.db.commit()
			self.refused(state["store"], CENTRAL)
		finally:
			frappe.db.set_value("Employee", state["store_emp"], "status", "Active")
			if not frappe.db.exists("User Permission", {"user": state["store"], "allow": "Company"}):
				_permit(state["store"], "Company", COMPANY_A)
			frappe.db.commit()

	def test_the_flags_and_the_gate_agree_for_every_caller_AC24_AC81(self):
		expect = {"sysman": (True, False), "company_hr": (True, False), "store": (True, False),
		          "central": (False, True), "boss": (False, False), "plain": (False, False)}
		for who, (can, blocked) in expect.items():
			frappe.set_user(state[who])
			frappe.clear_cache(user=state[who])
			try:
				try:
					flags = ac.team_days(**WINDOW)
				except frappe.PermissionError:
					flags = {}
			finally:
				frappe.set_user("Administrator")
			self.assertEqual(bool(flags.get("can_export")), can, who)
			self.assertEqual(bool(flags.get("export_blocked")), blocked, who)
			if can:
				self.call(state[who])      # the server lets exactly these through
			else:
				self.refused(state[who])

	def test_the_two_new_columns_go_to_exporters_only_D4(self):
		"""A line manager looking at their reports must not be sent payroll numbers."""
		frappe.set_user(state["boss"])
		frappe.clear_cache(user=state["boss"])
		try:
			boss_view = ac.team_days(**WINDOW)
		finally:
			frappe.set_user("Administrator")
		mine = [p for p in boss_view["people"] if p["name"] == state["in_mine"]]
		self.assertTrue(mine, "the control: the manager does see their report")
		self.assertNotIn("employee_number", mine[0])
		self.assertNotIn("company", mine[0])
		self.assertIsNone(boss_view["branches_limited_to"])
		frappe.set_user(state["store"])
		frappe.clear_cache(user=state["store"])
		try:
			store_view = ac.team_days(**WINDOW)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(store_view["branches_limited_to"], [STORE_1])
		self.assertTrue(store_view["people"] and all("employee_number" in p and "company" in p
		                                             for p in store_view["people"]))


	def test_a_branch_permission_under_a_role_that_ignores_it_is_not_reported_M1(self):
		"""A System Manager who also holds a Branch permission gets the WHOLE site, so neither the
		screen nor the audit row may say they are limited to a branch."""
		_permit(state["sysman"], "Branch", STORE_1)
		frappe.db.commit()
		try:
			frappe.set_user(state["sysman"])
			frappe.clear_cache(user=state["sysman"])
			try:
				view = ac.team_days(**WINDOW)
			finally:
				frappe.set_user("Administrator")
			out = self.call(state["sysman"])
			self.assertTrue({state["in_theirs"], state["no_branch"]} <= ids(out),
			                "the control: the file really is the whole site")
			self.assertIsNone(view["branches_limited_to"])
			self.assertNotIn("branches", self.audit()[-1].reference_name.split("scope=")[-1])
		finally:
			frappe.db.delete("User Permission", {"user": state["sysman"]})
			frappe.db.commit()


class TestTheGates(ExportBase):
	def test_no_role_no_file_and_team_days_never_runs_AC16_AC19(self):
		for who in ("boss", "plain"):
			with patch.object(export, "team_days") as td:
				self.refused(state[who], NO_ROLE)
			td.assert_not_called()
		self.assertEqual([a.reference_name.split(";")[0] for a in self.audit()],
		                 ["refused: no permission"] * 2)

	def test_a_refusal_lands_in_the_security_file_AC19(self):
		path = next(h.baseFilename for h in export.refuse.__globals__["security_logger"]().handlers
		            if getattr(h, "baseFilename", None))
		for h in export.refuse.__globals__["security_logger"]().handlers:
			if hasattr(h, "doRollover"):
				h.doRollover()      # # a rotation in the middle of the test would move the file under the saved position (ALV-658)
		before = os.path.getsize(path) if os.path.exists(path) else 0
		self.refused(state["plain"])
		for h in export.refuse.__globals__["security_logger"]().handlers:
			h.flush()
		self.assertGreater(os.path.getsize(path), before, "the refusal must be in the file's bytes")

	def test_central_hr_is_refused_before_team_days_with_its_own_sentence_AC78(self):
		with patch.object(export, "team_days") as td:
			self.refused(state["central"], CENTRAL)
		td.assert_not_called()
		rows = self.audit()
		self.assertEqual(len(rows), 1)
		self.assertTrue(rows[0].reference_name.startswith("refused: not company-limited"))

	def test_the_refusal_is_a_pair_with_a_control_AC79(self):
		"""The same HR Manager succeeds once they hold a Company permission, and is refused again after."""
		self.refused(state["central"])
		_permit(state["central"], "Company", COMPANY_A)
		frappe.db.commit()
		try:
			out = self.call(state["central"])
			self.assertEqual(ids(out), {state["in_mine"], state["in_theirs"], state["no_branch"]})
			self.assertTrue(self.audit()[-1].reference_name.startswith("made"))
		finally:
			frappe.db.delete("User Permission", {"user": state["central"]})
			frappe.db.commit()
		self.refused(state["central"], CENTRAL)
		self.assertEqual(count(self.call(state["sysman"])), 12)

	def test_the_employee_record_fallback_counts_as_limited_AC80(self):
		"""An HR User with no Company permission but an ACTIVE Employee record is limited to
		that company. When the record goes Left they are central, and refused."""
		hr = _user("A100Fallback", ("HR User",))
		emp = _employee("A100Fallback", COMPANY_A, STORE_1, "8", user_id=hr)
		state["users"].append(hr)
		state["emps"].append(emp)
		frappe.db.delete("User Permission", {"user": hr})
		frappe.db.commit()
		out = self.call(hr)
		self.assertTrue(ids(out) <= {state["in_mine"], state["in_theirs"], state["no_branch"]})
		self.assertTrue(ids(out))
		frappe.db.set_value("Employee", emp, "status", "Left")
		frappe.db.commit()
		self.refused(hr, CENTRAL)

	def test_only_five_real_chips_AC22(self):
		"""Slice 102 lifted ONE refusal on purpose: "held" is now a real chip (see
		test_attendance_held_filter_102). The manager's other view, "bulk", and the rest stay refused."""
		for bad in ("bulk", "ok", "nonsense"):
			with self.assertRaises(frappe.ValidationError):
				self.call(state["sysman"], only=bad)

	def test_ninety_two_days_pass_and_ninety_three_do_not_AC21(self):
		self.call(state["sysman"], from_date="2026-09-01", to_date="2026-12-02")
		with self.assertRaises(frappe.ValidationError) as cm:
			self.call(state["sysman"], from_date="2026-09-01", to_date="2026-12-03")
		self.assertEqual(str(cm.exception), "Please choose a period of three months or less.")
		self.assertTrue(self.audit()[-1].reference_name.startswith("refused: too long"))

	def test_a_filter_that_is_not_text_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self.call(state["sysman"], branch=["x"])

	def test_the_rate_limit_is_ten_in_ten_minutes_AC20(self):
		self.assertEqual(export.export_team_days_csv.__alvoraa_limit__, ("self_user_key", "user", 10, 600))
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[export.export_team_days_csv], ["POST"])


class TestTheAuditRow(ExportBase):
	def test_one_committed_row_per_file_and_it_names_nobody_AC27_AC30(self):
		self.call(state["company_hr"], employee=state["in_mine"], branch=STORE_1)
		rows = self.audit()       # rolled back first: only a committed row can be here
		self.assertEqual(len(rows), 1)
		row = rows[0]
		self.assertEqual(row.viewed_by, state["company_hr"])
		self.assertTrue(row.reference_name.startswith("made; 2026-10-05..2026-10-07; 3 rows; read="))
		for part in ("chip=-", "person=yes", "scope=1 companies", "branch=" + STORE_1):
			self.assertIn(part, row.reference_name)
		for secret in (state["in_mine"], "A100Mine", "1043"):
			self.assertNotIn(secret, row.reference_name)
		self.assertFalse(row.employee)
		self.assertFalse(row.company, "a company on the row would let that company's HR Manager list it")

	def test_a_long_branch_name_cannot_refuse_the_export_AC31(self):
		long_name = "ALV100 " + "x" * 113           # 120 characters
		_branch(long_name)
		frappe.db.commit()
		try:
			self.call(state["sysman"], branch=long_name)
		finally:
			frappe.db.delete("Branch", {"name": long_name})
			frappe.db.commit()
		ref = self.audit()[-1].reference_name
		self.assertLessEqual(len(ref), 140)
		self.assertTrue(ref.startswith("made; 2026-10-05..2026-10-07; 0 rows; read="), ref)

	def test_the_row_is_written_before_the_file_is_built_and_a_failed_write_refuses_AC28(self):
		seen = {}
		real = export._csv

		def spy(out, group):
			seen["rows_when_built"] = frappe.db.count(LOG, {"source": "Attendance export"})
			return real(out, group)

		with patch.object(export, "_csv", spy):
			self.call(state["sysman"])
		self.assertEqual(seen["rows_when_built"], 1)

		frappe.db.delete(LOG, {"source": "Attendance export"})
		frappe.db.commit()
		with patch.object(export, "_insert", side_effect=Exception("boom")), \
				patch.object(export.frappe, "log_error") as log, \
				patch.object(export, "_csv") as built:
			with self.assertRaises(frappe.ValidationError) as cm:
				self.call(state["sysman"])
		built.assert_not_called()
		self.assertIn("could not be recorded", str(cm.exception))
		self.assertEqual(self.audit(), [])
		self.assertEqual(log.call_args.kwargs["message"], "Exception", "the name only, never a traceback")

	def test_only_system_manager_can_read_the_rows_AC32(self):
		self.call(state["sysman"])
		frappe.db.commit()
		self.assertEqual(len(frappe.get_list(LOG, filters={"source": "Attendance export"},
		                                     user=state["sysman"])), 1)
		for who in ("store", "company_hr", "central", "plain"):
			try:
				listed = frappe.get_list(LOG, filters={"source": "Attendance export"}, user=state[who])
			except frappe.PermissionError:
				listed = []
			self.assertEqual(listed, [], who)
			frappe.set_user(state[who])
			try:
				with self.assertRaises(frappe.PermissionError):
					frappe.get_doc(LOG, self.audit()[0].name).check_permission("read")
			finally:
				frappe.set_user("Administrator")

	def test_the_option_is_installed_not_just_written_AC26(self):
		self.assertIn("Attendance export", frappe.get_meta(LOG).get_field("source").options.split("\n"))

	def test_no_job_deletes_the_rows_AC33(self):
		hooks = frappe.get_hooks("scheduler_events")
		self.assertNotIn("attendance_export", json.dumps(hooks))


class TestTheFile(ExportBase):
	def test_the_header_and_the_structure_AC35_AC38(self):
		out = self.call(state["sysman"])
		self.assertEqual(out["csv"][1:].split("\r\n")[0], HEADER)
		self.assertEqual(len(parse(out)[0]), 17)  # ALV-649 added "Counted"
		self.assertTrue(out["csv"].endswith("\r\n"))
		self.assertEqual(out["csv"].count("\r\n"), out["rows"] + 1)
		self.assertEqual(out["rows"], len(parse(out)[1]))
		self.assertEqual(out["csv"].count("﻿"), 1)

	def test_two_identifiers_and_a_blank_and_a_duplicate_AC83_AC84_AC85(self):
		rows = parse(self.call(state["sysman"]))[1]
		by = lambda emp: [r for r in rows if r["Record ID"] == emp]
		self.assertEqual({(r["Record ID"], r["Employee number"]) for r in by(state["in_mine"])},
		                 {(state["in_mine"], "1043")})
		self.assertEqual({r["Employee number"] for r in by(state["no_branch"])}, {""})
		self.assertEqual(len(by(state["no_branch"])), 3, "a blank number never drops a person")
		# the same number on two people: six rows, two different Record IDs
		both = by(state["in_mine"]) + by(state["in_b"])
		self.assertEqual(len(both), 6)
		self.assertEqual({r["Employee number"] for r in both}, {"1043"})
		self.assertEqual(len({r["Record ID"] for r in both}), 2)

	def test_cell_forms_AC40(self):
		row = next(r for r in parse(self.call(state["sysman"]))[1] if r["Record ID"] == state["in_mine"])
		self.assertEqual((row["Date"], row["Status"], row["Shift"], row["First in"], row["Last out"]),
		                 ("2026-10-05", "Present", SHIFT, "09:07", "18:02"))
		self.assertEqual(row["Hours"], "8.92")
		self.assertEqual(row["Branch"], STORE_1)
		self.assertEqual((row["Punches"], row["Late in"], row["Left early"]), ("0", "", ""),
		                 "no check-ins in this fixture, so neither flag can be known")

	def test_nothing_it_must_not_carry_AC37(self):
		"""The designation IS in `team_days`' rows, so only the writer keeps it out."""
		out = self.call(state["sysman"])
		self.assertIn(state["in_mine"], out["csv"], "the file is not empty")
		self.assertNotIn(DESIG, out["csv"])
		self.assertNotIn("designation", out["csv"].lower())

	def test_group_by_changes_the_order_only_AC5(self):
		people = parse(self.call(state["sysman"], group="person"))
		dates = parse(self.call(state["sysman"], group="date"))
		self.assertEqual(people[0], dates[0])
		key = lambda r: (r["Name"].casefold(), r["Record ID"], r["Date"])
		mine = [r for r in people[1] if r["Record ID"] in state["mine"]]
		self.assertEqual(mine, sorted(mine, key=key))
		mine_d = [r for r in dates[1] if r["Record ID"] in state["mine"]]
		self.assertEqual(mine_d, sorted(mine_d, key=lambda r: (r["Date"], r["Name"].casefold(), r["Record ID"])))
		self.assertEqual(sorted(map(tuple, map(dict.items, mine))), sorted(map(tuple, map(dict.items, mine_d))))

	def test_the_file_is_the_screens_set_AC2(self):
		frappe.set_user(state["company_hr"])
		frappe.clear_cache(user=state["company_hr"])
		try:
			screen = ac.team_days(page_length=500, limit=500, **WINDOW)
		finally:
			frappe.set_user("Administrator")
		wanted = {(r["employee"], r["date"]) for r in screen["rows"]}
		got = {(r["Record ID"], r["Date"]) for r in parse(self.call(state["company_hr"]))[1]}
		self.assertTrue(got)
		self.assertEqual(got, wanted)

	def test_hindi_and_punjabi_names_and_the_formula_guard_AC39_AC41(self):
		hindi = _employee("सुनील कुमार", COMPANY_A, STORE_1, "=2+2")
		punjabi = _employee("ਹਰਪ੍ਰੀਤ ਸਿੰਘ", COMPANY_A, STORE_1, "00123")
		formula = _employee('=HYPERLINK("http://x","ok")', COMPANY_A, STORE_1, "+1")
		tabbed = _employee("\tTabbed", COMPANY_A, STORE_1, "@x")
		made = [hindi, punjabi, formula, tabbed]
		state["emps"] += made
		for e in made:
			_attendance(e, DAYS[0])
		frappe.db.commit()
		rows = {r["Record ID"]: r for r in parse(self.call(state["sysman"], from_date=DAYS[0], to_date=DAYS[0]))[1]}
		self.assertEqual(rows[hindi]["Name"], "सुनील कुमार")
		self.assertEqual(rows[punjabi]["Name"], "ਹਰਪ੍ਰੀਤ ਸਿੰਘ")
		self.assertEqual(rows[punjabi]["Employee number"], "00123", "leading zeros kept exactly as stored")
		for e, col in ((hindi, "Employee number"), (formula, "Name"), (formula, "Employee number"),
		               (tabbed, "Employee number")):
			self.assertTrue(rows[e][col].startswith("'"), (col, rows[e][col]))

	def test_a_line_break_in_a_cell_becomes_a_space_AC38(self):
		self.assertEqual(export._cell("a\r\nb\nc"), "a  b c")
		for lead in "=+-@\t":
			self.assertTrue(export._cell(lead + "x").startswith("'"), repr(lead))

	def test_the_file_name_names_nobody_AC42(self):
		out = self.call(state["sysman"], employee=state["in_mine"], only="short", branch=STORE_1)
		name = out["filename"]
		self.assertRegex(name, r"^attendance_2026-10-05_to_2026-10-07_ALV100-Store-One_Short-hours_1-person_"
		                       r"\d{4}-\d{2}-\d{2}-\d{4}\.csv$")
		self.assertNotIn(state["in_mine"], name)
		self.assertTrue(name.isascii())
		self.assertRegex(self.call(state["sysman"])["filename"],
		                 r"^attendance_2026-10-05_to_2026-10-07_\d{4}-\d{2}-\d{2}-\d{4}\.csv$")

	def test_late_in_follows_the_grace_rule_and_left_early_the_records_flag_AC43(self):
		emp = _employee("A100Late", COMPANY_A, STORE_1, "L1")
		state["emps"].append(emp)
		_attendance(emp, DAYS[0], in_time=DAYS[0] + " 09:05:00", out_time=DAYS[0] + " 17:58:00",
		            late_entry=1, early_exit=1)
		for log, at in (("IN", " 09:05:00"), ("OUT", " 17:58:00")):
			frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "log_type": log,
			                "time": DAYS[0] + at}).insert(ignore_permissions=True)
		frappe.db.commit()
		row = next(r for r in parse(self.call(state["sysman"], employee=emp))[1])
		self.assertEqual(row["Punches"], "2")
		self.assertEqual(row["Left early"], "Yes", "Frappe's own flag decides")
		self.assertIn(row["Late in"], ("Yes", "No"), "late_entry was set by hand; the company's grace rule decides")

	def test_alv649_the_file_shows_the_scans_saved_and_the_scans_counted(self):
		"""ALV-649. A reader read one card twice on the way out, four seconds apart.
		Four scans are saved; three are counted; three is odd, which is why such a day
		is held. Before this the file printed 4 alone and a correct hold looked wrong."""
		emp = _employee("A100Double", COMPANY_A, STORE_1, "D1")
		state["emps"].append(emp)
		_attendance(emp, DAYS[0], in_time=DAYS[0] + " 11:20:00", out_time=DAYS[0] + " 21:56:04")
		for log, at in (("IN", " 11:20:00"), ("OUT", " 21:01:48"),
		                ("IN", " 21:01:52"), ("OUT", " 21:56:04")):
			frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "log_type": log,
			                "time": DAYS[0] + at}).insert(ignore_permissions=True)
		frappe.db.commit()
		row = next(r for r in parse(self.call(state["sysman"], employee=emp))[1])
		self.assertEqual(row["Punches"], "4", "every scan the machine saved")
		self.assertEqual(row["Counted"], "3", "the two four seconds apart are one walk-out")

	def test_alv649_an_ordinary_day_shows_the_same_number_twice(self):
		"""The control: with no double-read the two columns agree, so the new column
		cannot be read as "the system is dropping scans"."""
		emp = _employee("A100Single", COMPANY_A, STORE_1, "S9")
		state["emps"].append(emp)
		_attendance(emp, DAYS[0], in_time=DAYS[0] + " 09:00:00", out_time=DAYS[0] + " 18:00:00")
		for log, at in (("IN", " 09:00:00"), ("OUT", " 18:00:00")):
			frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "log_type": log,
			                "time": DAYS[0] + at}).insert(ignore_permissions=True)
		frappe.db.commit()
		row = next(r for r in parse(self.call(state["sysman"], employee=emp))[1])
		self.assertEqual((row["Punches"], row["Counted"]), ("2", "2"))

	def test_a_day_with_no_punch_leaves_late_and_early_empty_AC40(self):
		emp = _employee("A100Nopunch", COMPANY_A, STORE_1, "N1")
		state["emps"].append(emp)
		_attendance(emp, DAYS[0], status="Absent", in_time=None, out_time=None, working_hours=0)
		frappe.db.commit()
		row = next(r for r in parse(self.call(state["sysman"], employee=emp))[1])
		self.assertEqual((row["Punches"], row["Late in"], row["Left early"], row["Hours"]), ("0", "", "", ""))
		self.assertEqual(row["Needs a look"], "Absent")

	def _day_on(self, label, shift, early_exit, out="17:58"):
		"""One person, one day on `shift`, two punches, the record's early_exit set by hand."""
		if shift == TRACKED and not frappe.db.exists("Shift Type", TRACKED):
			frappe.get_doc({"doctype": "Shift Type", "name": TRACKED, "start_time": "09:00:00",
			                "end_time": "18:00:00", "enable_early_exit_marking": 1}).insert(ignore_permissions=True)
		emp = _employee("A101" + label, COMPANY_A, STORE_1, label)
		state["emps"].append(emp)
		_attendance(emp, DAYS[0], shift=shift, in_time=DAYS[0] + " 09:00:00", out_time=DAYS[0] + " " + out + ":00",
		            early_exit=early_exit)
		for log, at in (("IN", " 09:00:00"), ("OUT", " " + out + ":00")):
			frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "log_type": log,
			                "time": DAYS[0] + at}).insert(ignore_permissions=True)
		frappe.db.commit()
		return next(r for r in parse(self.call(state["sysman"], employee=emp))[1])

	def test_left_early_on_a_shift_that_tracks_it_says_yes_or_no_E1(self):
		self.assertEqual(self._day_on("T1", TRACKED, 1, "16:00")["Left early"], "Yes")
		self.assertEqual(self._day_on("T2", TRACKED, 0, "18:00")["Left early"], "No",
		                 "a real No survives where early exit is tracked")

	def test_left_early_is_empty_where_the_shift_does_not_track_it_E1(self):
		"""The point of the change. Someone who left two hours early on a shift that never marks
		early exit used to read "No"; the file can travel without the screen's sentence."""
		row = self._day_on("U1", SHIFT, 0, "16:00")
		self.assertEqual((row["Punches"], row["Last out"]), ("2", "16:00"), "the control: they did leave at 16:00")
		self.assertEqual(row["Left early"], "")
		self.assertIn(row["Late in"], ("Yes", "No"), "Late in is not blanked with it")

	def test_a_recorded_yes_on_a_now_untracked_shift_is_not_hidden_E1(self):
		self.assertEqual(self._day_on("U2", SHIFT, 1, "16:00")["Left early"], "Yes")

	def test_a_real_held_day_reaches_the_file_as_held_with_no_flag_word(self):
		"""Seed a one-punch day through the real hold rule, then follow it through team_days into the file."""
		from alvoraa_portal import held_day
		frappe.db.set_value("Company", COMPANY_A, {held_day.SWITCH: 1})
		frappe.clear_cache(doctype="Company")
		emp = _employee("A101Held", COMPANY_A, STORE_1, "H1")
		state["emps"].append(emp)
		frappe.get_doc({"doctype": "Employee Checkin", "employee": emp, "log_type": "IN",
		                "time": DAYS[0] + " 09:00:00"}).insert(ignore_permissions=True)
		att = frappe.get_doc({"doctype": "Attendance", "employee": emp, "attendance_date": DAYS[0],
		                      "status": "Present", "shift": SHIFT, "in_time": DAYS[0] + " 09:00:00"})
		att.insert(ignore_permissions=True)
		att.submit()
		frappe.db.commit()
		try:
			self.assertEqual(frappe.db.get_value("Attendance", att.name, "status"), "Held",
			                 "the control: the day really is Held in the database")
			row = next(r for r in parse(self.call(state["sysman"], employee=emp))[1])
			self.assertEqual((row["Status"], row["Punches"], row["Needs a look"]), ("Held", "1", ""))
		finally:
			frappe.db.set_value("Company", COMPANY_A, {held_day.SWITCH: 0})
			frappe.db.commit()
			frappe.clear_cache(doctype="Company")

	def test_a_held_status_has_no_flag_AC40(self):
		out = {"people": [{"name": "E", "employee_number": "", "company": "C"}], "from_date": "a", "to_date": "b",
		       "rows": [{"employee": "E", "employee_name": "N", "branch": "", "department": "", "date": "d",
		                 "status": "Held", "shift": "", "in_time": None, "out_time": None, "hours": 0,
		                 "punches": 1, "counted": 1,   # ALV-649: a real `team_days` row carries both
		                 "late": False, "early": False, "flag": "no_clock_out"}]}
		self.assertEqual(parse({"csv": export._csv(out, "person")})[1][0]["Needs a look"], "")
		out["rows"][0]["status"] = "Present"
		self.assertEqual(parse({"csv": export._csv(out, "person")})[1][0]["Needs a look"], "No clock-out")

	def test_more_than_the_pages_two_thousand_are_never_clipped_AC3(self):
		with patch.object(export, "team_days", wraps=ac.team_days) as td:
			self.call(state["sysman"])
		frappe.db.delete(LOG, {"source": "Attendance export"})
		frappe.db.commit()
		kw = td.call_args.kwargs
		self.assertEqual((kw["page_length"], kw["limit"]), (10_000_000, 10_000_000))
		real = ac.team_days(**{**WINDOW, "page_length": 10, "limit": 10})
		short = dict(real, total=real["total"] + 1)
		with patch.object(export, "team_days", return_value=short):
			with self.assertRaises(frappe.ValidationError):
				self.call(state["sysman"])
		self.assertEqual(self.audit(), [], "no row for a file that was never made")

	def test_nothing_is_written_to_disk_or_kept_AC75(self):
		before = set(frappe.get_all("File", pluck="name"))
		self.call(state["sysman"])
		self.assertEqual(set(frappe.get_all("File", pluck="name")), before)


class TestWhatTheScreenPaysForIt(ExportBase):
	"""The button must not make the page slow. The extra cost is the three tests of
	`_export_standing` and one `permitted_branches` read, so the screen's own query
	count is compared with the same call when the helper is stubbed out."""

	def queries(self, user, standing=None):
		frappe.set_user(user)
		frappe.clear_cache(user=user)
		seen = []
		real = frappe.local.db.sql
		frappe.local.db.sql = lambda *a, **k: (seen.append(1), real(*a, **k))[1]
		try:
			with (patch.object(ac, "_export_standing", return_value=standing) if standing else nullcontext()):
				ac.team_days(**WINDOW)
				seen.clear()
				ac.team_days(**WINDOW)
		finally:
			frappe.local.db.sql = real
			frappe.set_user("Administrator")
		return len(seen)

	def test_the_extra_queries_on_the_team_page_are_few(self):
		for who, allowed in (("sysman", 3), ("store", 3), ("boss", 0)):
			before = self.queries(state[who], standing="no")
			after = self.queries(state[who])
			self.assertLessEqual(after - before, allowed, "%s: %d queries before, %d after" % (who, before, after))


class TestTheModuleIsBuiltRight(FrappeTestCase):
	"""AC-1, AC-21, AC-25, AC-36, AC-44, AC-75, AC-86: read the source, not the behaviour."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.path = export.__file__.replace(".pyc", ".py")
		cls.source = open(cls.path, encoding="utf-8").read()
		cls.tree = ast.parse(cls.source)

	def calls(self):
		for n in ast.walk(self.tree):
			if isinstance(n, ast.Call):
				f = n.func
				yield (f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")), n

	def test_the_module_reads_no_table_of_its_own_AC1(self):
		banned = {"get_all", "get_list", "get_value", "get_cached_value", "get_cached_doc", "get_last_doc",
		          "sql", "exists", "count", "get_single_value", "qb", "get_row", "run"}
		found = [name for name, _ in self.calls() if name in banned]
		self.assertEqual(found, [])
		self.assertNotIn("frappe.qb", self.source)
		self.assertEqual([n for n, _ in self.calls() if n == "get_doc"], ["get_doc"], "only the audit insert")
		self.assertEqual(len([n for n, _ in self.calls() if n == "team_days"]), 1, "one source of rows")

	def test_the_one_get_doc_is_the_audit_insert_AC1(self):
		inserts = [n for n in ast.walk(self.tree) if isinstance(n, ast.FunctionDef) and n.name == "_insert"]
		in_insert = [x for x in ast.walk(inserts[0]) if isinstance(x, ast.Call)
		             and getattr(x.func, "attr", "") == "get_doc"]
		self.assertEqual(len(in_insert), 1)

	def test_ignore_permissions_only_on_the_insert_AC25(self):
		lines = [l for l in self.source.splitlines() if "ignore_permissions" in l and not l.strip().startswith(("#", '"'))]
		self.assertEqual(len(lines), 1)
		self.assertIn(".insert(ignore_permissions=True)", lines[0])

	def test_the_writer_names_every_column_AC36(self):
		csvfn = [n for n in ast.walk(self.tree) if isinstance(n, ast.FunctionDef) and n.name == "_csv"][0]
		names = {getattr(c.func, "attr", "") for c in ast.walk(csvfn) if isinstance(c, ast.Call)}
		self.assertFalse({"values", "items", "keys"} & names, "never iterate a row")
		self.assertFalse([k for k in ast.walk(csvfn) if isinstance(k, ast.Starred)])
		self.assertEqual(len([e for e in ast.walk(csvfn) if isinstance(e, ast.Tuple) and len(e.elts) == 17]), 1)  # ALV-649 added "Counted"

	def test_no_disk_no_cap_of_its_own_AC75_AC21(self):
		for token in ("is_private", "save_file", "attach", "open(", "tempfile", "get_site_path", "File("):
			self.assertNotIn(token, self.source.replace("opened", ""), token)
		numbers = {n.value for n in ast.walk(self.tree) if isinstance(n, ast.Constant) and isinstance(n.value, int)}
		self.assertFalse(numbers & {28, 30, 31, 60, 62, 90, 92, 93}, "the 92-day limit is team_days' own")

	def test_formula_guard_is_frappes_AC39(self):
		self.assertIn("from frappe.utils.csvutils import escape_formula_injection", self.source)
		self.assertNotIn("performance_api", self.source)

	def _portal(self):
		return open(frappe.get_app_path("alvoraa_portal", "public", "js", "ess", "portal.js"),
		            encoding="utf-8").read()

	def test_the_files_words_are_the_screens_words_AC44(self):
		js = self._portal()
		block = js[js.index("var TR_FLAGS = ["):]
		block = block[:block.index("];")]
		screen = dict(re.findall(r'\["(\w+)", "([^"]+)", "\w+"\]', block))
		screen.pop("ok")
		self.assertEqual(screen, export.FLAG_WORDS)

	def test_the_header_is_the_same_on_both_sides_AC86(self):
		js = self._portal()
		block = js[js.index("var TR_DL_HEADER = ["):]
		block = block[:block.index("].join")]
		self.assertEqual(",".join(re.findall(r'"([^"]+)"', block)), ",".join(export.HEADER))
		self.assertEqual(",".join(export.HEADER), HEADER)


class TestOverRealHttp(FrappeTestCase):
	"""AC-17, AC-18, AC-20, AC-76, AC-78 (as a call): calling the function in process skips
	the method check, the CSRF check and the rate limiter, which only acts on a real request."""

	URL = "/api/method/alvoraa_portal.attendance_export.export_team_days_csv"

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		clear()
		build()
		cls.pw = frappe.generate_hash(length=16)
		for login in (state["store"], state["central"], state["sysman"]):
			update_password(login, cls.pw)
			frappe.db.set_value("User", login, "last_password_reset_date", nowdate())
		frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		clear()
		super().tearDownClass()

	def setUp(self):
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		frappe.cache.delete_keys("rl:*")

	def tearDown(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		frappe.db.delete(LOG, {"source": "Attendance export"})
		frappe.db.commit()

	def signed_in(self, login):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the login must work or every refusal here is meaningless")
		frappe.local.session_obj = getattr(frappe.local, "session_obj", None)

		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with patch("frappe.sessions.generate_csrf_token", live_token):
			html = client.get("/hrms-employee", headers=self.host).get_data(as_text=True)
		token = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(token and token.group(1) not in ("None", "fetch"))
		return client, token.group(1)

	def post(self, client, token, **data):
		return client.post(self.URL, headers={**self.host, "X-Frappe-CSRF-Token": token},
		                   data={**WINDOW, **data})

	def rows(self):
		frappe.db.rollback()
		return frappe.db.count(LOG, {"source": "Attendance export"})

	def test_control_a_post_succeeds_and_is_never_cached_AC18_AC76(self):
		client, token = self.signed_in(state["sysman"])
		r = self.post(client, token)
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		body = json.loads(r.get_data(as_text=True))["message"]
		self.assertTrue(body["csv"].startswith("﻿" + HEADER))
		self.assertIn("no-store", r.headers.get("Cache-Control", ""))
		self.assertNotIn("public", r.headers.get("Cache-Control", ""))
		self.assertEqual(self.rows(), 1)

	def test_a_get_is_refused_and_builds_nothing_AC18(self):
		client, _token = self.signed_in(state["sysman"])
		r = client.get(self.URL, headers=self.host, query_string=WINDOW)
		self.assertIn(r.status_code, (403, 405))
		self.assertEqual(self.rows(), 0)

	def test_a_guest_gets_nothing_and_leaves_no_row_AC17(self):
		r = Client(application).post(self.URL, headers=self.host, data=WINDOW)
		self.assertIn(r.status_code, (401, 403))
		self.assertNotIn('"csv"', r.get_data(as_text=True), "no file in the reply")
		self.assertEqual(self.rows(), 0)

	def test_central_hr_is_refused_by_a_real_call_not_a_hidden_button_AC78(self):
		client, token = self.signed_in(state["central"])
		r = self.post(client, token)
		self.assertEqual(r.status_code, 403)
		self.assertIn(CENTRAL, r.get_data(as_text=True))
		self.assertNotIn("csv", json.loads(r.get_data(as_text=True)).get("message", ""))
		self.assertEqual(self.rows(), 1)

	def test_the_eleventh_call_is_refused_and_writes_no_row_AC20_D3(self):
		client, token = self.signed_in(state["store"])
		for i in range(10):
			self.assertEqual(self.post(client, token).status_code, 200, "call %d" % (i + 1))
		r = self.post(client, token)
		self.assertEqual(r.status_code, 429)
		self.assertIn(TOO_MANY, r.get_data(as_text=True))
		self.assertEqual(self.rows(), 10, "the refusal wrote no row: the limiter acts before the body (Surbhi, D-3)")
