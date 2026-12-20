"""Slice 188 (ALV-730): ask to waive the red and the lost quarters of one day.

Built on the fixtures of slice 067 (made-up people, a company with an enabled rule set, real attendance and
punches, real salary slips). Every name here starts with W188 or is a slice 067 name, so nothing else on the
test site collides. The charged day is the LAST DAY OF LAST MONTH, with the company's days-to-ask at 31, so
the last day to ask is always still ahead whatever day the suite runs.

A test that proves a refusal sits next to one that proves the same act works for the person who may do it.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, flt, getdate, now_datetime, nowdate

from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal import expense_evidence, held_day, payroll_reprocess, payroll_slip
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_attendance_waiver import alvoraa_attendance_waiver as ctl
from alvoraa_portal.payroll_rules_apply import evaluate_attendance, judge, prepare, rule_set_for
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests.test_expense_evidence_081 import _b64, _jpeg
from alvoraa_portal.tests.test_pay_slip_marks_067 import COMPANY, END, JUNIOR, SHIFT, START, _employee, _slip, _switch

DT = aw.DOCTYPE
OTHER_COMPANY = "W188 Other Co"
DAY = END                     # the charged day
DAY2 = add_days(END, -1)      # a second one, for tests that need two
TAG = "w188"
PEOPLE = {}                   # first name -> {"user": email, "emp": employee id}


def _user(first, roles=()):
	email = "%s.%s@example.com" % (TAG, first.lower())
	if not frappe.db.exists("User", email):
		u = frappe.get_doc({"doctype": "User", "email": email, "first_name": "W188" + first,
		                    "send_welcome_email": 0}).insert(ignore_permissions=True)
		u.reload()
	else:
		u = frappe.get_doc("User", email)
	for r in roles:
		if r not in [x.role for x in u.roles]:
			u.add_roles(r)
	frappe.clear_cache(user=email)
	return email


def _person(first, roles=(), company=COMPANY, boss=None):
	"""A user and an Active employee, made once."""
	if first in PEOPLE:
		return PEOPLE[first]
	user = _user(first, ("Employee",) + tuple(roles))
	if company == COMPANY:
		emp = _employee(first + "W188", grade=JUNIOR)
	else:
		emp = frappe.get_doc({"doctype": "Employee", "first_name": first + "W188", "last_name": "L188", "company": company,
		                      "date_of_birth": "1970-01-01", "date_of_joining": "2000-01-01",
		                      "gender": base._gender(), "status": "Active",
		                      "create_user_permission": 0}).insert(ignore_permissions=True).name
	frappe.db.set_value("Employee", emp, {"user_id": user, "reports_to": boss})
	# On a fresh site the roles given at creation are not on the user yet (QA, 19 Dec: 48 of 59 tests failed on a
	# CI-built site and passed on the second run). Give them after the link, the way the Employee save would.
	frappe.get_doc("User", user).add_roles("Employee", *roles)
	frappe.clear_cache(user=user)
	PEOPLE[first] = {"user": user, "emp": emp}
	return PEOPLE[first]


def setUpModule():
	base.setUpModule()
	frappe.set_user("Administrator")
	if not frappe.db.exists("Company", OTHER_COMPANY):
		frappe.get_doc({"doctype": "Company", "company_name": OTHER_COMPANY, "abbr": "W188O",
		                "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
	frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 31)
	nisha = _person("Nisha")
	anil = _person("Anil", boss=nisha["emp"])
	_person("Meena", boss=anil["emp"])
	_person("Tara")
	_person("Kavita", ("Attendance Waiver Approver",))
	_person("Sunil", ("Attendance Waiver Approver",))
	_person("Sakshi", ("HR Manager",))
	_person("Rohit", ("HR Manager",), company=OTHER_COMPANY)
	_person("Olga", ("Attendance Waiver Approver",), company=OTHER_COMPANY)
	_person("Sam", ("System Manager",))
	frappe.db.commit()


def _wipe_all():
	people = [p["emp"] for p in PEOPLE.values()]
	# Proof files whose request is gone (a run that died, a request wiped by hand) share their address with the
	# next run's identical test picture, and a person who owns one of them can then fetch the next one (D-R2-1).
	frappe.db.delete("File", {"attached_to_doctype": DT, "attached_to_name": ("not in", frappe.get_all(DT, pluck="name") or ["-"])})
	names = frappe.get_all(DT, filters={"employee": ("in", people)}, pluck="name")
	if names:
		frappe.db.delete("File", {"attached_to_doctype": DT, "attached_to_name": ("in", names)})
		frappe.db.delete("Version", {"ref_doctype": DT, "docname": ("in", names)})
	frappe.db.delete("Notification Log", {"document_type": DT})
	frappe.db.delete(expense_evidence.ACCESS_LOG, {"source": expense_evidence.SOURCE[DT]})
	frappe.db.delete(DT, {"employee": ("in", people)})
	base._wipe(*people)
	# Uploads that were never bound.
	frappe.db.delete("File", {"file_name": ("like", "waiver-%"), "attached_to_name": ("is", "not set")})


def _charged_day(emp, day=DAY, out="13:00:00", status="Present"):
	"""A day at 3 of 8 hours (37.5%): the slab takes 2 quarters off and raises 1 red. Judged and stored."""
	att = base._insert({"doctype": "Attendance", "employee": emp, "company": COMPANY, "attendance_date": day,
	                    "status": status, "shift": SHIFT}, submit=True)
	if status == "Present":
		for t in ("10:00:00", out):
			base._insert({"doctype": "Employee Checkin", "employee": emp, "time": "%s %s" % (day, t), "shift": SHIFT})
	evaluate_attendance(att.name)
	return att.name


def _stored_request(**k):
	"""A request in any state, written straight to the table (no validate): for the tests that need a state the
	endpoints would not hand out, such as one asked by an approver."""
	from frappe.model.naming import set_new_name

	row = {"doctype": DT, "company": COMPANY, "status": "Waiting", "raised_as": "HR", "reason": "r", "charged_reds": 1,
	       "charged_quarters": 2, "charged_why": "x", "cutoff_date": add_days(DAY, 31)}
	row.update(k)
	doc = frappe.get_doc(row)
	set_new_name(doc)
	doc.db_insert()
	return doc.name


def _marks(att):
	return frappe.db.get_value("Attendance", att, ["alvoraa_reds", "alvoraa_slab_quarters", "alvoraa_extra_quarters"])


def _as(user, fn, *a, **k):
	frappe.set_user(user)
	try:
		return fn(*a, **k)
	finally:
		frappe.set_user("Administrator")


def _upload(user):
	return _as(user, lambda: expense_evidence.upload_evidence(file=_b64(_jpeg(400, 300)), kind="waiver")["file_id"])


def _raise(user, emp, day=DAY, reason="The road was shut", file_id=None):
	file_id = file_id or _upload(user)
	return _as(user, aw.raise_waiver, employee=emp, date=str(day), reason=reason, file_id=file_id)


def _open(user, name):
	"""The approver opens the file the way the screen does."""
	return _as(user, expense_evidence.open_evidence, kind="waiver", parent=name)


def _decide(user, name, approve=1, reason=None):
	return _as(user, aw.decide_waiver, name=name, approve=approve, decline_reason=reason)


def _approve(name, user=None):
	user = user or PEOPLE["Kavita"]["user"]
	_open(user, name)
	return _decide(user, name)


class Case(FrappeTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		_switch(True)
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 31)
		self.p = PEOPLE
		self.meena = PEOPLE["Meena"]
		_wipe_all()
		for who in ("Kavita", "Sunil"):
			frappe.clear_cache(user=PEOPLE[who]["user"])
		self.att = _charged_day(self.meena["emp"])

	def tearDown(self):
		frappe.set_user("Administrator")
		_wipe_all()
		_switch(True)
		frappe.db.commit()

	def raised(self, **k):
		return _raise(self.meena["user"], self.meena["emp"], **k)["name"]

	def refused(self, fn, *a, **k):
		"""Run it, insist it was refused, and return the sentence the person would read."""
		import json

		from frappe.utils import strip_html

		frappe.local.message_log = []
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)) as cm:
			fn(*a, **k)
		said = [m if isinstance(m, dict) else json.loads(m) for m in frappe.local.message_log]
		return strip_html(str(cm.exception) or " ".join(str(m.get("message")) for m in said)).strip()

	def rows(self):
		return frappe.get_all(DT, filters={"employee": self.meena["emp"]}, pluck="name")


# ── the engine: one place, every reader agrees ───────────────────────────────

class TestTheEngineReadsTheWaiver(Case):
	def test_an_approved_waiver_takes_the_marks_off_the_row_and_pays_the_day(self):
		self.assertEqual(_marks(self.att), (1, 2, 0))
		before = payroll_slip.month_summary(self.meena["emp"], COMPANY, START, END)
		name = self.raised()
		_approve(name)
		self.assertEqual(_marks(self.att), (0, 0, 0))
		self.assertIn("Waived by", frappe.db.get_value("Attendance", self.att, "alvoraa_rules_why"))
		after = payroll_slip.month_summary(self.meena["emp"], COMPANY, START, END)
		# two quarters of a day come back
		self.assertEqual(flt(after.paid_days - before.paid_days, 3), 0.5)
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waived")

	def test_without_a_waiver_the_verdict_is_what_it_was(self):
		ctx = prepare(rule_set_for(COMPANY), DAY, DAY, employee=self.meena["emp"])
		att = frappe.get_doc("Attendance", self.att)
		v = judge(att, ctx)
		self.assertEqual((v.reds, v.total_quarters), (1, 2))

	def test_a_reprocess_keeps_a_waived_day_and_the_preview_says_so(self):
		name = self.raised()
		_approve(name)
		prev = payroll_reprocess.preview(COMPANY, str(DAY), str(DAY), [self.meena["emp"]])
		self.assertEqual(prev["totals"]["changed"], 0)
		self.assertEqual([k["date"] for k in prev["waivers_kept"]], [str(DAY)])
		# AC-87: the screen line names the person, so the preview carries the name.
		self.assertEqual(prev["waivers_kept"][0]["employee_name"],
			frappe.db.get_value("Employee", self.meena["emp"], "employee_name"))
		payroll_reprocess.apply(COMPANY, str(DAY), str(DAY), [self.meena["emp"]], confirmed=1)
		self.assertEqual(_marks(self.att), (0, 0, 0))

	def test_the_waiver_never_removes_more_than_was_approved(self):
		# Approved for 1 red and 1 quarter; the day is worse than that now (2 quarters). One quarter stays.
		_stored_request(employee=self.meena["emp"], attendance_date=DAY, status="Waived", raised_by=self.p["Anil"]["user"],
		                raised_as="Manager", charged_quarters=1, decided_by=self.p["Kavita"]["user"],
		                decided_on=now_datetime())
		ctx = prepare(rule_set_for(COMPANY), DAY, DAY, employee=self.meena["emp"])
		v = judge(frappe.get_doc("Attendance", self.att), ctx)
		self.assertEqual((v.reds, v.total_quarters), (0, 1))

	def test_a_waiting_or_declined_request_changes_nothing(self):
		name = self.raised()
		ctx = prepare(rule_set_for(COMPANY), DAY, DAY, employee=self.meena["emp"])
		v = judge(frappe.get_doc("Attendance", self.att), ctx)
		self.assertEqual((v.reds, v.total_quarters), (1, 2))
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")

	def test_greens_are_not_touched(self):
		from alvoraa_portal.payroll_rules import DayVerdict

		v = DayVerdict()
		v.reds, v.slab_quarters, v.greens = 1, 2, 1
		w = frappe._dict(name="W", employee="E", attendance_date=DAY, charged_reds=1, charged_quarters=2,
		                 decided_by="Administrator", decided_on=now_datetime())
		from alvoraa_portal.payroll_rules_apply import _apply_waiver

		_apply_waiver(v, frappe._dict(employee="E"), {"waivers": {("E", str(DAY)): w}}, DAY)
		self.assertEqual((v.reds, v.slab_quarters, v.greens), (0, 0, 1))

	def test_a_missing_table_is_no_waiver_not_a_failed_payslip(self):
		from unittest.mock import patch

		from alvoraa_portal.payroll_rules_apply import _waivers

		def gone(*a, **k):
			raise frappe.db.TableMissingError(1146, "Table 'tabAlvoraa Attendance Waiver' doesn't exist")

		with patch.object(frappe, "get_all", gone):
			self.assertEqual(_waivers({"window": (DAY, DAY, "E")}), {})

	def test_no_job_is_scheduled_for_waivers(self):
		import json

		events = json.dumps(frappe.get_hooks("scheduler_events"))
		self.assertNotIn("waiver", events.lower())


# ── raising ──────────────────────────────────────────────────────────────────

class TestRaising(Case):
	def test_the_employee_asks_and_the_server_writes_who_what_and_when(self):
		r = _raise(self.meena["user"], self.meena["emp"])
		d = frappe.get_doc(DT, r["name"])
		self.assertTrue(d.name.startswith("WVR-"))
		self.assertEqual((d.status, d.raised_by, d.raised_as, d.company), ("Waiting", self.meena["user"], "Employee", COMPANY))
		self.assertEqual((d.charged_reds, d.charged_quarters), (1, 2))
		self.assertEqual(d.cutoff_date, add_days(DAY, 31))
		self.assertIn("quarter", d.charged_why)
		f = frappe.get_all("File", filters={"attached_to_doctype": DT, "attached_to_name": d.name},
		                   fields=["is_private"])
		self.assertEqual([x.is_private for x in f], [1])

	def test_what_the_browser_says_about_who_and_how_much_is_ignored(self):
		file_id = _upload(self.meena["user"])
		frappe.set_user(self.meena["user"])
		doc = frappe.get_doc({"doctype": DT, "employee": self.meena["emp"], "attendance_date": str(DAY),
		                      "reason": "r", "raised_by": self.p["Anil"]["user"], "raised_as": "HR",
		                      "charged_reds": 9, "charged_quarters": 9, "status": "Waived"})
		doc.flags.proof_file = file_id
		doc.insert()
		frappe.set_user("Administrator")
		d = frappe.get_doc(DT, doc.name)
		self.assertEqual((d.raised_by, d.raised_as, d.charged_reds, d.status),
		                 (self.meena["user"], "Employee", 1, "Waiting"))

	def test_a_rest_insert_with_no_file_is_refused_and_leaves_no_row(self):
		frappe.set_user(self.meena["user"])
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({"doctype": DT, "employee": self.meena["emp"], "attendance_date": str(DAY),
			                "reason": "r"}).insert()
		frappe.set_user("Administrator")
		self.assertEqual(self.rows(), [])

	def test_no_reason_no_file_and_two_files_are_refused(self):
		self.assertIn("Say in a line", self.refused(_raise, self.meena["user"], self.meena["emp"], reason="   "))
		self.assertIn("Proof is needed", self.refused(
			_as, self.meena["user"], aw.raise_waiver, employee=self.meena["emp"], date=str(DAY), reason="r", file_id=""))
		self.assertEqual(self.rows(), [])
		# the second file of a request is refused by the File hook
		name = self.raised()
		f = frappe.get_doc({"doctype": "File", "file_name": "x.jpg", "is_private": 1, "content": b"x",
		                    "attached_to_doctype": DT, "attached_to_name": name})
		frappe.set_user(self.meena["user"])
		with self.assertRaises(frappe.PermissionError):
			f.insert()
		frappe.set_user("Administrator")

	def test_a_file_that_is_not_yours_or_is_already_bound_is_refused(self):
		tara_file = _upload(self.p["Tara"]["user"])
		self.refused(_raise, self.meena["user"], self.meena["emp"], file_id=tara_file)
		self.assertEqual(self.rows(), [])
		name = self.raised()
		bound = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		self.refused(_raise, self.meena["user"], self.meena["emp"], day=DAY2, file_id=bound)

	def test_a_day_with_nothing_to_waive_is_refused(self):
		green = _charged_day(self.meena["emp"], DAY2, out="18:00:00")        # a full day: no marks
		self.assertEqual(_marks(green)[0], 0)
		self.assertEqual(self.refused(_raise, self.meena["user"], self.meena["emp"], day=DAY2), aw.GENERIC)

	def test_a_day_the_engine_never_judged_cannot_be_waived(self):
		frappe.db.set_value("Attendance", self.att, "alvoraa_evaluated_on", None)
		self.assertEqual(self.refused(_raise, self.meena["user"], self.meena["emp"]), aw.GENERIC)

	def test_an_ordinary_absent_day_cannot_be_waived(self):
		absent = _charged_day(self.meena["emp"], DAY2, status="Absent")
		self.assertGreater(sum(_marks(absent)), 0, "fixture: an absent day carries a charge")
		self.assertEqual(self.refused(_raise, self.meena["user"], self.meena["emp"], day=DAY2), aw.GENERIC)

	def test_past_the_last_day_to_ask_is_refused_and_the_sentence_names_the_day(self):
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 1)
		msg = self.refused(_raise, self.meena["user"], self.meena["emp"])
		self.assertIn("The last day to ask for this day was", msg)
		self.assertEqual(self.rows(), [])

	def test_the_number_of_days_is_the_company_setting_and_empty_is_ten(self):
		self.assertEqual(aw.waive_days(COMPANY), 31)
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 0)
		self.assertEqual(aw.waive_days(COMPANY), 10)
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 400)
		self.assertIn("not valid", self.refused(aw.waive_days, COMPANY))

	def test_a_paid_month_takes_no_request(self):
		slip = _slip(self.meena["emp"])
		slip.flags.ignore_permissions = True
		slip.submit()
		self.assertIn("already worked out", self.refused(_raise, self.meena["user"], self.meena["emp"]))
		self.assertEqual(self.rows(), [])

	def test_one_request_per_day_a_decline_blocks_a_withdrawal_does_not(self):
		name = self.raised()
		self.assertIn("already open", self.refused(_raise, self.meena["user"], self.meena["emp"]))
		_as(self.meena["user"], aw.withdraw_waiver, name=name)
		again = self.raised()                                  # a withdrawn one allows a new request
		_open(self.p["Kavita"]["user"], again)
		_decide(self.p["Kavita"]["user"], again, approve=0, reason="The photo does not show the road")
		self.assertIn("cannot ask again", self.refused(_raise, self.meena["user"], self.meena["emp"]))

	def test_no_approver_other_than_the_person_and_the_raiser_means_no_request(self):
		for who in ("Kavita", "Sunil"):
			frappe.get_doc("User", self.p[who]["user"]).remove_roles(aw.ROLE)
			frappe.clear_cache(user=self.p[who]["user"])
		try:
			# the real reason, in the screen's own words: no names, no counts (round 4)
			self.assertEqual(self.refused(_raise, self.meena["user"], self.meena["emp"]), aw.NO_APPROVER)
			self.assertIn("Ask HR", aw.NO_APPROVER)
		finally:
			for who in ("Kavita", "Sunil"):
				frappe.get_doc("User", self.p[who]["user"]).add_roles(aw.ROLE)
				frappe.clear_cache(user=self.p[who]["user"])

	def test_the_direct_manager_hr_in_scope_may_raise_nobody_else(self):
		r = _raise(self.p["Anil"]["user"], self.meena["emp"])
		self.assertEqual(frappe.db.get_value(DT, r["name"], "raised_as"), "Manager")
		_as(self.meena["user"], aw.withdraw_waiver, name=r["name"])
		r2 = _raise(self.p["Sakshi"]["user"], self.meena["emp"])
		self.assertEqual(frappe.db.get_value(DT, r2["name"], "raised_as"), "HR")
		_as(self.meena["user"], aw.withdraw_waiver, name=r2["name"])
		for who in ("Nisha", "Tara", "Rohit", "Kavita"):          # skip-level, colleague, other company's HR, an approver
			self.refused(_raise, self.p[who]["user"], self.meena["emp"], day=DAY)
		self.assertEqual(frappe.db.get_value(DT, {"employee": self.meena["emp"], "status": "Waiting"}, "name"), None)

	def test_a_manager_is_not_the_manager_of_a_colleague(self):
		self.refused(_raise, self.p["Anil"]["user"], self.p["Tara"]["emp"])

	def test_a_leaver_cannot_raise(self):
		frappe.db.set_value("Employee", self.meena["emp"], "status", "Left")
		try:
			self.refused(_raise, self.meena["user"], self.meena["emp"])
		finally:
			frappe.db.set_value("Employee", self.meena["emp"], "status", "Active")


# ── deciding ─────────────────────────────────────────────────────────────────

class TestDeciding(Case):
	def test_only_a_holder_of_the_role_in_the_company_decides(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		for who in ("Sakshi", "Sam", "Olga", "Tara", "Anil"):
			_open_ok = who in ("Sakshi", "Sam", "Olga")
			self.refused(_decide, self.p[who]["user"], name)
			self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting", who)
		# control: the holder in scope
		self.assertEqual(_decide(self.p["Kavita"]["user"], name)["status"], "Waived")

	def test_administrator_is_refused(self):
		name = self.raised()
		self.refused(aw.decide_waiver, name=name, approve=1)
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")

	def test_the_person_and_the_raiser_never_decide(self):
		# an approver who is the person
		kav = self.p["Kavita"]
		att = _charged_day(kav["emp"], DAY)
		r = _raise(self.p["Sakshi"]["user"], kav["emp"])             # HR raises for an approver
		_open(kav["user"], r["name"])
		self.refused(_decide, kav["user"], r["name"])
		self.assertEqual(frappe.db.get_value(DT, r["name"], "status"), "Waiting")
		self.assertTrue(att)
		# the raiser is an approver: she raised it as HR/manager would, so she cannot decide it
		mine = _stored_request(employee=self.meena["emp"], attendance_date=DAY2, raised_by=self.p["Kavita"]["user"])
		self.refused(_decide, self.p["Kavita"]["user"], mine)
		self.assertEqual(frappe.db.get_value(DT, mine, "status"), "Waiting")

	def test_approval_needs_the_file_opened_by_the_caller_not_a_tick(self):
		name = self.raised()
		self.assertIn("Open the file first", self.refused(_decide, self.p["Kavita"]["user"], name))
		_open(self.p["Sunil"]["user"], name)                         # somebody else opening it does not count
		self.assertIn("Open the file first", self.refused(_decide, self.p["Kavita"]["user"], name))
		self.assertEqual(_marks(self.att), (1, 2, 0))
		_open(self.p["Kavita"]["user"], name)
		self.assertEqual(_decide(self.p["Kavita"]["user"], name)["status"], "Waived")

	def test_the_open_is_logged_with_the_new_source_and_no_file_name(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		rows = frappe.get_all(expense_evidence.ACCESS_LOG, filters={"reference_name": name},
		                      fields=["source", "viewed_by", "employee"])
		self.assertEqual([(r.source, r.viewed_by) for r in rows], [("Waiver evidence", self.p["Kavita"]["user"])])

	def test_a_decline_needs_a_reason_and_the_charge_stays(self):
		name = self.raised()
		for bad in (None, "   ", "x" * 501):
			self.refused(_decide, self.p["Kavita"]["user"], name, 0, bad)
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")
		_decide(self.p["Kavita"]["user"], name, 0, "The photo does not show the road")
		d = frappe.get_doc(DT, name)
		self.assertEqual((d.status, d.decided_by, d.decline_reason),
		                 ("Declined", self.p["Kavita"]["user"], "The photo does not show the road"))
		self.assertEqual(_marks(self.att), (1, 2, 0))

	def test_the_first_decision_wins(self):
		name = self.raised()
		_approve(name)
		_open(self.p["Sunil"]["user"], name)
		msg = self.refused(_decide, self.p["Sunil"]["user"], name)
		self.assertIn("Already decided", msg)
		self.assertEqual(frappe.db.get_value(DT, name, "decided_by"), self.p["Kavita"]["user"])

	def test_an_approve_after_a_withdrawal_is_refused(self):
		name = self.raised()
		_as(self.meena["user"], aw.withdraw_waiver, name=name)
		self.assertIn("withdrawn", self.refused(_decide, self.p["Kavita"]["user"], name))

	def test_past_the_last_day_nothing_is_decided(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		frappe.db.set_value(DT, name, "cutoff_date", add_days(nowdate(), -1))
		self.assertIn("closed on", self.refused(_decide, self.p["Kavita"]["user"], name))
		self.assertIn("closed on", self.refused(_decide, self.p["Kavita"]["user"], name, 0, "why"))

	def test_a_person_who_left_closes_the_request(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		frappe.db.set_value("Employee", self.meena["emp"], "status", "Left")
		try:
			self.assertIn("closed on", self.refused(_decide, self.p["Kavita"]["user"], name))
		finally:
			frappe.db.set_value("Employee", self.meena["emp"], "status", "Active")

	def test_if_the_day_was_worked_out_again_and_the_marks_changed_the_approval_is_refused(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		out = frappe.get_all("Employee Checkin", filters={"employee": self.meena["emp"]}, order_by="time desc",
		                     pluck="name", limit=1)
		self.assertEqual(len(out), 1)
		frappe.db.set_value("Employee Checkin", out[0], "time", "%s 18:00:00" % DAY)   # a later punch fix: a full day
		evaluate_attendance(self.att)
		msg = self.refused(_decide, self.p["Kavita"]["user"], name)
		self.assertIn("worked out again", msg)
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")

	def test_the_rule_set_switched_off_still_allows_a_decline_but_not_an_approval(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		_switch(False)
		self.assertIn("cannot be waived now", self.refused(_decide, self.p["Kavita"]["user"], name))
		self.assertEqual(_decide(self.p["Kavita"]["user"], name, 0, "Not this month")["status"], "Declined")

	def test_a_rest_save_of_the_status_meets_the_same_rules(self):
		name = self.raised()
		frappe.set_user(self.p["Kavita"]["user"])
		d = frappe.get_doc(DT, name)
		d.status = "Waived"                                              # no file opened
		with self.assertRaises(frappe.ValidationError):
			d.save()
		frappe.set_user(self.meena["user"])
		d = frappe.get_doc(DT, name)
		d.status = "Waived"                                              # the person herself
		with self.assertRaises(frappe.PermissionError):
			d.save()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")

	def test_every_stored_field_is_frozen_for_everyone(self):
		name = self.raised()
		for who, field, value in (("Sakshi", "decided_by", "Administrator"), ("Meena", "reason", "changed"),
		                          ("Sam", "charged_reds", 0), ("Kavita", "raised_by", self.p["Kavita"]["user"])):
			frappe.set_user(self.p[who]["user"])
			d = frappe.get_doc(DT, name)
			d.set(field, value)
			with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
				d.save()
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(DT, name, ["reason", "charged_reds"]), ("The road was shut", 1))

	def test_nobody_deletes_a_request(self):
		name = self.raised()
		for who in ("Sam", "Sakshi", "Meena"):
			frappe.set_user(self.p[who]["user"])
			with self.assertRaises(frappe.PermissionError):
				frappe.delete_doc(DT, name)
			frappe.set_user("Administrator")
		with self.assertRaises(frappe.ValidationError):
			frappe.delete_doc(DT, name)                                 # even Administrator: the controller refuses
		self.assertTrue(frappe.db.exists(DT, name))


class TestWithdrawing(Case):
	def test_the_person_and_the_raiser_may_others_may_not(self):
		name = _raise(self.p["Anil"]["user"], self.meena["emp"])["name"]
		for who in ("Kavita", "Sakshi", "Tara"):
			self.refused(_as, self.p[who]["user"], aw.withdraw_waiver, name=name)
		_as(self.meena["user"], aw.withdraw_waiver, name=name)            # the person withdraws a manager's request
		d = frappe.get_doc(DT, name)
		self.assertEqual((d.status, d.withdrawn_by), ("Withdrawn", self.meena["user"]))
		again = _raise(self.p["Anil"]["user"], self.meena["emp"])["name"]
		_as(self.p["Anil"]["user"], aw.withdraw_waiver, name=again)       # the raiser
		self.assertEqual(frappe.db.get_value(DT, again, "withdrawn_by"), self.p["Anil"]["user"])

	def test_a_decided_request_cannot_be_withdrawn(self):
		name = self.raised()
		_approve(name)
		self.refused(_as, self.meena["user"], aw.withdraw_waiver, name=name)


# ── who can read ─────────────────────────────────────────────────────────────

class TestWhoCanRead(Case):
	def readable(self, who, name):
		frappe.set_user(self.p[who]["user"])
		try:
			return frappe.has_permission(DT, "read", doc=name)
		finally:
			frappe.set_user("Administrator")

	def listed(self, who):
		frappe.set_user(self.p[who]["user"])
		try:
			return frappe.get_list(DT, pluck="name", limit_page_length=0)
		finally:
			frappe.set_user("Administrator")

	def test_the_person_the_raiser_an_approver_and_hr_read_nobody_else_does(self):
		name = self.raised()
		for who in ("Meena", "Kavita", "Sunil", "Sakshi", "Sam"):
			self.assertTrue(self.readable(who, name), who)
			self.assertIn(name, self.listed(who), who)
		# the person's manager did not raise it: no reason, no file, no row
		for who in ("Anil", "Nisha", "Tara", "Rohit", "Olga"):
			self.assertFalse(self.readable(who, name), who)
			self.assertNotIn(name, self.listed(who), who)

	def test_a_manager_who_raised_it_reads_it(self):
		name = _raise(self.p["Anil"]["user"], self.meena["emp"])["name"]
		self.assertTrue(self.readable("Anil", name))
		self.assertNotIn(name, self.listed("Nisha"))

	def inbox_rows(self, who):
		from alvoraa_portal import inbox_api
		frappe.set_user(self.p[who]["user"])
		try:
			return [r for p in inbox_api.get_inbox()["parts"] if p["key"] == "waiver_requests" for r in p["rows"]]
		finally:
			frappe.set_user("Administrator")

	def test_the_card_carries_no_file_address_and_the_list_no_reason(self):
		name = self.raised()
		card = _as(self.p["Kavita"]["user"], aw.waivers, name=name)
		self.assertNotIn("/private/files", str(card))
		self.assertTrue(card["has_file"])
		rows = self.inbox_rows("Kavita")
		self.assertEqual([r["name"] for r in rows], [name])
		self.assertNotIn("The road was shut", str(rows))
		self.refused(_as, self.p["Anil"]["user"], aw.waivers, name=name)
		self.assertEqual(self.inbox_rows("Tara"), [])              # not an approver: nothing listed

	def test_an_approver_of_another_company_sees_nothing(self):
		name = self.raised()
		self.assertEqual(self.inbox_rows("Olga"), [])
		self.refused(_as, self.p["Olga"]["user"], aw.waivers, name=name)

	def test_the_proof_file_row_follows_the_request(self):
		name = self.raised()
		fid = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		for who, listed in (("Meena", True), ("Kavita", True), ("Sakshi", True), ("Anil", False), ("Olga", False)):
			frappe.set_user(self.p[who]["user"])
			got = frappe.get_list("File", filters={"name": fid}, pluck="name")
			frappe.set_user("Administrator")
			self.assertEqual(bool(got), listed, who)

	def test_a_stranger_cannot_open_the_file_and_an_approver_can(self):
		name = self.raised()
		for who in ("Anil", "Tara", "Olga", "Rohit"):
			self.refused(_open, self.p[who]["user"], name)
		self.assertEqual(frappe.get_all(expense_evidence.ACCESS_LOG, filters={"reference_name": name}), [])
		_open(self.p["Kavita"]["user"], name)
		self.assertEqual(len(frappe.get_all(expense_evidence.ACCESS_LOG, filters={"reference_name": name})), 1)

	def test_the_open_carries_no_address_of_the_file(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		self.assertEqual(frappe.local.response.get("type"), "download")


class TestTheProofIsFrozen(Case):
	def test_the_uploader_cannot_delete_move_or_publish_a_bound_proof(self):
		name = self.raised()
		fid = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		frappe.set_user(self.meena["user"])
		with self.assertRaises(frappe.PermissionError):
			frappe.delete_doc("File", fid)
		doc = frappe.get_doc("File", fid)
		doc.is_private = 0
		with self.assertRaises(frappe.PermissionError):
			doc.save()
		doc = frappe.get_doc("File", fid)
		doc.attached_to_name = "somewhere-else"
		with self.assertRaises(frappe.PermissionError):
			doc.save()
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("File", fid, ["is_private", "attached_to_name"]), (1, name))

	def test_before_it_is_bound_the_uploader_still_owns_the_upload(self):
		fid = _upload(self.meena["user"])
		frappe.set_user(self.meena["user"])
		frappe.delete_doc("File", fid)                       # control: an unbound upload may still be deleted
		frappe.set_user("Administrator")
		self.assertFalse(frappe.db.exists("File", fid))


# ── pay: the draft slip and the submit ───────────────────────────────────────

class TestThePayslip(Case):
	def setUp(self):
		super().setUp()
		# a plain month round the charged day, so a slip has attendance to price
		base._work(self.meena["emp"], red_days=0, normal_days=base.DAYS - 1)

	def _slip_numbers(self, slip):
		d = frappe.db.get_value("Salary Slip", slip, ["payment_days", "net_pay", "docstatus"], as_dict=True)
		return {k: flt(v, 3) for k, v in d.items()}

	def test_a_draft_slip_is_saved_again_at_once_and_a_submitted_slip_pays_the_waived_day(self):
		# the charged day is the last day of the month: it sits beside base._work's other days
		self.assertTrue(frappe.db.exists("Attendance", self.att))
		slip = _slip(self.meena["emp"]).name
		before = self._slip_numbers(slip)
		name = self.raised()
		_approve(name)
		after = self._slip_numbers(slip)
		self.assertEqual(flt(after["payment_days"] - before["payment_days"], 3), 0.5)
		self.assertGreater(after["net_pay"], before["net_pay"])
		# the summary the slip is made from agrees to the paid day
		summary = payroll_slip.month_summary(self.meena["emp"], COMPANY, START, END)
		self.assertEqual(flt(summary.paid_days, 3), after["payment_days"])
		# and the slip is submitted at that figure, never at the old one (ALV-734)
		doc = frappe.get_doc("Salary Slip", slip)
		doc.flags.ignore_permissions = True
		doc.submit()
		self.assertEqual(self._slip_numbers(slip)["payment_days"], after["payment_days"])
		self.assertEqual(self._slip_numbers(slip)["net_pay"], after["net_pay"])

	def test_an_approval_into_a_paid_month_is_written_down_and_changes_nothing(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		slip = _slip(self.meena["emp"])
		slip.flags.ignore_permissions = True
		slip.submit()
		out = _decide(self.p["Kavita"]["user"], name)
		self.assertEqual(out["status"], "Pay Worked Out")
		self.assertIn("worked out before you decided", out["message"])
		self.assertEqual(_marks(self.att), (1, 2, 0))
		d = frappe.get_doc(DT, name)
		self.assertEqual((d.status, d.decided_by), ("Pay Worked Out", self.p["Kavita"]["user"]))
		told = frappe.get_all("Notification Log", filters={"document_name": name, "for_user": self.meena["user"]},
		                      pluck="subject")
		self.assertTrue(any("worked out first" in t for t in told))

	def test_a_pay_worked_out_status_cannot_be_set_by_hand_when_nothing_is_paid(self):
		name = self.raised()
		frappe.set_user(self.p["Kavita"]["user"])
		d = frappe.get_doc(DT, name)
		d.status = "Pay Worked Out"
		with self.assertRaises(frappe.PermissionError):
			d.save()
		frappe.set_user("Administrator")


# ── notices ──────────────────────────────────────────────────────────────────

class TestNotices(Case):
	def told(self, who, name=None):
		f = {"for_user": self.p[who]["user"], "document_type": DT}
		if name:
			f["document_name"] = name
		return frappe.get_all("Notification Log", filters=f, fields=["subject", "type"])

	def test_who_is_told_when_the_person_asks(self):
		name = self.raised()
		for who in ("Kavita", "Sunil"):
			self.assertEqual([t.subject for t in self.told(who, name)], [
				"%s asked to waive: 1 red and 2 quarters lost on %s. Open it to see the reason and the file." % (
					aw.short_name(frappe.db.get_value("Employee", self.meena["emp"], "employee_name")), aw.day_text(DAY))])
		self.assertEqual(len(self.told("Anil", name)), 1)             # the manager: told, no detail
		self.assertEqual(self.told("Meena", name), [])
		self.assertEqual(self.told("Tara", name), [])

	def test_notices_are_type_alert_and_never_carry_the_reason_or_the_file_name(self):
		name = self.raised()
		_approve(name)
		rows = frappe.get_all("Notification Log", filters={"document_type": DT},
		                      fields=["subject", "email_content", "description", "type"])
		self.assertGreaterEqual(len(rows), 4)
		fname = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "file_name")
		for r in rows:
			self.assertEqual(r.type, "Alert")
			blob = " ".join(str(r[k] or "") for k in ("subject", "email_content", "description"))
			self.assertNotIn("The road was shut", blob)
			self.assertNotIn(fname, blob)

	def test_a_decline_tells_the_person_to_open_the_app_and_does_not_say_why(self):
		name = self.raised()
		_open(self.p["Kavita"]["user"], name)
		_decide(self.p["Kavita"]["user"], name, 0, "Secret decline words")
		texts = [t.subject for t in self.told("Meena", name)]
		self.assertTrue(any("was declined. Open the app to see why" in t for t in texts))
		self.assertFalse(any("Secret decline words" in t for t in texts))
		self.assertEqual([t for t in self.told("Anil", name) if "declined" in t.subject], [])

	def test_waived_tells_the_person_the_manager_and_hr(self):
		name = self.raised()
		_approve(name)
		self.assertTrue(any(t.subject.startswith("Waived.") for t in self.told("Meena", name)))
		self.assertTrue(any(t.subject.startswith("Waived:") for t in self.told("Anil", name)))
		self.assertTrue(any(t.subject.startswith("Waived for") for t in self.told("Sakshi", name)))

	def test_a_request_nobody_answered_is_told_once_on_the_next_visit(self):
		name = self.raised()
		frappe.db.set_value(DT, name, "cutoff_date", add_days(nowdate(), -1))
		self.assertEqual(aw.tell_closed(self.meena["user"]), 1)
		self.assertEqual(aw.tell_closed(self.meena["user"]), 0)         # never twice
		closing = [t for t in self.told("Meena", name) if "Closed with no answer" in t.subject]
		self.assertEqual(len(closing), 1)
		self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")   # nothing is rewritten
		self.assertEqual(aw.tell_closed(self.p["Tara"]["user"]), 0)

	def test_a_waiting_request_still_open_is_not_told_as_closed(self):
		self.raised()
		self.assertEqual(aw.tell_closed(self.meena["user"]), 0)


# ── the role and the setting ─────────────────────────────────────────────────

class TestTheRoleAndTheSetting(FrappeTestCase):
	def test_the_role_exists_with_no_desk_access_and_nobody_holds_it_by_default(self):
		self.assertEqual(frappe.db.get_value("Role", aw.ROLE, "desk_access"), 0)
		aw.make_role()
		self.assertEqual(frappe.db.get_value("Role", aw.ROLE, "desk_access"), 0)
		# last of OUR hooks (CI installs crm after us, and its hook is then the very last)
		ours = [h for h in frappe.get_hooks("after_migrate") if h.startswith("alvoraa_portal.")]
		self.assertEqual(ours[-1], "alvoraa_portal.attendance_waiver.make_role")

	def test_the_days_setting_is_refused_outside_one_to_thirty_one_and_only_hr_of_the_company_changes_it(self):
		frappe.set_user("Administrator")
		company = frappe.get_doc("Company", COMPANY)
		for bad in (-1, 32, 400):
			company.set(held_day.WAIVE_DAYS, bad)
			with self.assertRaises(frappe.ValidationError):
				company.save()
		company.reload()
		company.set(held_day.WAIVE_DAYS, 5)
		company.save()                                                   # control: a good value saves
		frappe.set_user(PEOPLE["Meena"]["user"])
		c = frappe.get_doc("Company", COMPANY)
		c.set(held_day.WAIVE_DAYS, 7)
		with self.assertRaises(frappe.PermissionError):
			c.save()
		frappe.set_user("Administrator")
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 31)

	def test_the_waiver_name_appears_only_where_the_spec_allows(self):
		import pathlib, re

		root = pathlib.Path(ctl.__file__).resolve().parents[3]
		allowed = {"attendance_waiver.py", "alvoraa_attendance_waiver.py", "alvoraa_attendance_waiver.json", "expense_evidence.py",
		           "payroll_rules_apply.py", "payroll_reprocess.py", "notices.py", "hooks.py", "subscription.py", "en.csv",
		           "test_attendance_waiver_188.py", "test_notices_076.py", "alvoraa_photo_access_log.json", "held_day.py",
		           "payroll_slip.py",      # owner, 19 Dec: the slip refuses a draft older than an approved waive-off
           "test_attendance_waiver_188_screen.py",      # front end: its own test names the doctype
           "alvora.json"}           # the Desk menu: ALV-480 asks that every DocType we build is reachable
                                    # from a tile, and a link grants nobody anything on its own
		bad = []
		for p in root.rglob("*"):
			if p.suffix not in (".py", ".json", ".js", ".csv", ".html") or "node_modules" in p.parts or p.name in allowed:
				continue
			try:
				if re.search(r"Alvoraa Attendance Waiver", p.read_text(errors="ignore")):
					bad.append(str(p.relative_to(root)))
			except OSError:
				pass
		self.assertEqual(bad, [])
