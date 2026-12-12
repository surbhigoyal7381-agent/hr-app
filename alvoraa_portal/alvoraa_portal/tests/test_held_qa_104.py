"""Slice 104, test step: the gaps the build left open, and the proofs the first suite did not have.

Every refusal has a control beside it that proves the same call works for the person who may make it.
Synthetic people only (the 085 / 086 fixtures). Dates come from the 085 clock; nothing is hard-coded."""
import json
import os
import re
from contextlib import contextmanager
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.utils import add_days, getdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, held_reminders, notices
from alvoraa_portal.tests import test_held_reminders_104 as t
from hrms.alvoraa_hr_core.access import security_logger

LOG = t.LOG


def setUpModule():
	t.setUpModule()


# ── small helpers ────────────────────────────────────────────────────────────

class _Sql:
	"""Every statement `frappe.db.sql` is asked to run, in order."""
	def __enter__(self):
		self.q = []
		self._real = frappe.db.sql

		def spy(query, *a, **k):
			self.q.append(str(query))
			return self._real(query, *a, **k)
		frappe.db.sql = spy
		return self

	def __exit__(self, *exc):
		frappe.db.sql = self._real
		return False


def _security_lines(call):
	"""(whether `call` raised PermissionError, the lines the security log file gained meanwhile). Reads the
	bytes of the file the handler writes to, never 'log_refusal was called' (ALV-391)."""
	path = next(h.baseFilename for h in security_logger().handlers if getattr(h, "baseFilename", None))
	start = os.path.getsize(path) if os.path.exists(path) else 0
	refused = False
	try:
		call()
	except frappe.PermissionError:
		refused = True
	for h in security_logger().handlers:
		h.flush()
	with open(path, "rb") as fh:
		fh.seek(start)
		return refused, fh.read().decode("utf-8", "replace").splitlines()


@contextmanager
def email_on():
	"""Mail not muted and a mail server to send through (the same switch the 076 suite uses)."""
	with patch.dict(frappe.local.conf, {"mute_emails": 0, "mail_server": "smtp.n104.test"}), \
	     patch.dict(frappe.local.flags, {"mute_emails": False}):
		yield


def as_user(user, fn, *a, **k):
	frappe.set_user(user)
	try:
		return fn(*a, **k)
	finally:
		frappe.set_user("Administrator")


# ── who may see what: AC-3, AC-4, AC-5, AC-47 ────────────────────────────────

class WhoMaySee(t.ReminderBase):
	def _other_company_hr(self):
		login = self.h._login("ohr", ("HR Manager",))
		self.h._employee("Ohr", login, company=self.other_company)
		return login

	def _held_in_other_company(self):
		self.h.set_switch(1, company=self.other_company)
		self.addCleanup(self.h.set_switch, 0, company=self.other_company)
		login = self.h._login("oth", ("Employee",))
		emp = self.h._employee("Oth", login, company=self.other_company)
		self.addCleanup(frappe.db.delete, LOG, {"for_user": login})
		att = self.hold(emp)
		frappe.db.set_value("Attendance", att, "company", self.other_company)    # the day belongs to the other company
		return emp

	@property
	def other_company(self):
		return self.h.other_company

	def close(self, user):
		return as_user(user, ac.held_close)

	def test_hr_with_no_company_and_no_branch_sees_nothing_in_the_close_line_AC5_AC47(self):
		before = self.close(self.hr)["days"]                     # whatever the site already holds is not this test's
		self.hold(self.emp)
		self.assertEqual(self.close(self.hr)["days"] - before, 1, "control: HR with a company sees the day this test added")
		nobody = self.h._login("noscope", ("HR Manager",))       # no Employee record, no User Permission
		got = self.close(nobody)
		self.assertEqual((got["days"], got["people"], got["with_hr"], got["with_supervisor"], got["not_sent"]), (0, 0, 0, 0, 0))
		self.assertEqual(got["line"], "At close: 0 days, 0 people. 0 with HR, 0 with a supervisor, 0 not sent.")

	def test_hr_of_one_company_never_counts_the_other_companys_days_AC47(self):
		ohr = self._other_company_hr()
		x0, y0 = self.close(self.hr), self.close(ohr)            # the site's own held days are not this test's
		self.hold(self.emp)
		self._held_in_other_company()
		x1, y1 = self.close(self.hr), self.close(ohr)
		self.assertEqual((x1["days"] - x0["days"], x1["people"] - x0["people"]), (1, 1), "company X gained only its own day")
		self.assertEqual((y1["days"] - y0["days"], y1["people"] - y0["people"]), (1, 1), "company Y gained only its own day")

	def test_hr_with_no_scope_is_refused_a_named_employee_and_it_is_logged_AC5(self):
		self.hold(self.emp)
		self.assertEqual(len(as_user(self.hr, ac.held_months, employee=self.emp)["months"]), 1, "control")
		nobody = self.h._login("noscope", ("HR Manager",))
		refused, lines = _security_lines(lambda: as_user(nobody, ac.held_months, employee=self.emp))
		self.assertTrue(refused)
		self.assertEqual(len([l for l in lines if "attendance_correction._subject" in l and "SEC-17" in l]), 1, lines)

	def test_hr_of_company_y_is_refused_company_x_and_it_is_logged_AC5(self):
		self.hold(self.emp)
		ohr = self._other_company_hr()
		other = self._held_in_other_company()
		self.assertEqual(len(as_user(ohr, ac.held_months, employee=other)["months"]), 1, "control: their own company's person")
		refused, lines = _security_lines(lambda: as_user(ohr, ac.held_months, employee=self.emp))
		self.assertTrue(refused)
		self.assertEqual(len([l for l in lines if "SEC-17" in l]), 1, lines)

	def test_a_colleague_asking_for_another_employee_is_refused_and_one_line_is_logged_AC3(self):
		self.hold(self.emp)
		colleague = self.h._login("col", ("Employee",))
		self.h._employee("Col", colleague)
		self.assertEqual(len(as_user(self.login, ac.held_months)["months"]), 1, "control: asking for yourself works")
		refused, lines = _security_lines(lambda: as_user(colleague, ac.held_months, employee=self.emp))
		self.assertTrue(refused)
		self.assertEqual(len([l for l in lines if "SEC-17" in l]), 1, "AC-3 wants one SEC-17 line; got %r" % lines)

	def test_a_manager_asking_for_a_non_report_is_refused_and_one_line_is_logged_AC4(self):
		stranger_login = self.h._login("str", ("Employee",))
		stranger = self.h._employee("Str", stranger_login)
		self.hold(stranger)
		self.hold(self.a)
		self.assertEqual(len(as_user(self.boss_email, ac.held_months, employee=self.a)["months"]), 1, "control: their own report")
		refused, lines = _security_lines(lambda: as_user(self.boss_email, ac.held_months, employee=stranger))
		self.assertTrue(refused)
		self.assertEqual(len([l for l in lines if "SEC-17" in l]), 1, "AC-4 wants one SEC-17 line; got %r" % lines)


# ── the supervisor's row, read the way the supervisor reads it: AC-16 ─────────

class PartTwoBase(t.ReminderBase):
	"""The 104 part-two setUp (a payroll day, one boss), copied so the 40 tests of `ThePartTwo` do not run twice."""

	def setUp(self):
		super().setUp()
		self.older = add_days(self.day, -31)
		frappe.db.set_value("Company", self.company, held_day.REMIND_FROM, add_days(self.older, -3))
		frappe.db.set_value("Company", self.company, held_day.PAYROLL_DAY, 8)
		self.addCleanup(frappe.db.set_value, "Company", self.company, held_day.PAYROLL_DAY, 0)
		self.boss_user = self.boss_email
		self.addCleanup(frappe.db.delete, LOG, {"for_user": self.boss_user})
		frappe.db.delete(LOG, {"for_user": self.boss_user})


class TheSupervisorsFeed(PartTwoBase):
	def test_the_supervisor_reads_their_row_through_the_feed_and_nobody_else_does_AC16(self):
		self.hold(self.emp, day=self.older)
		held_reminders.run_company(self.company)
		feed = as_user(self.boss_email, notices.notices_feed)
		held = [i for i in feed["items"] if i["kind"] == "held"]
		self.assertEqual(len(held), 1, feed)
		paid = held_reminders.pay_date(self.older, 8)
		self.assertEqual(held[0]["text"], "Pay ran %d %s. 1 person, 1 day still need a time from you." % (paid.day, paid.strftime("%b")))
		self.assertEqual(held[0]["link"], "/hrms-employee?held=team")
		self.assertGreaterEqual(feed["unread"], 1)
		self.assertNotIn("Rem", json.dumps(feed))                                  # no name, however it is read
		# negative control: HR (no reports) and the employee do not get the supervisor's sentence
		for user in (self.hr, self.login):
			texts = [i["text"] for i in as_user(user, notices.notices_feed)["items"]]
			self.assertFalse([x for x in texts if x.startswith("Pay ")], (user, texts))


# ── AC-35: HR's list row says there is no supervisor on the portal ───────────

class NoSupervisorMark(t.ReminderBase):
	def test_hr_list_row_carries_the_words_no_supervisor_on_the_portal_AC35(self):
		"""AC-35 is NOT built (the engineer's own note, section 7). This fails until it is. It reads the
		shipped page for the words inside a `drT(...)` call, not for a comment that merely mentions them."""
		page = os.path.join(frappe.get_app_path("alvoraa_portal"), "public", "js", "ess", "portal.js")
		with open(page, encoding="utf-8") as fh:
			src = fh.read()
		self.assertTrue(re.search(r"""drT\(\s*["']No supervisor on the portal["']""", src),
		                "HR's Held list never says 'No supervisor on the portal' (AC-35)")


# ── AC-28, OPS-37: no email, and the counter can rise ────────────────────────

class NoEmail(PartTwoBase):
	def _queue(self):
		return set(frappe.get_all("Email Queue", pluck="name"))

	def test_the_counter_rises_for_a_real_mail_and_stays_still_for_every_path_this_slice_adds_AC28(self):
		self.hold(self.emp, day=self.older)
		self.hold(self.emp)
		with email_on():
			seen = self._queue()
			frappe.sendmail(recipients=[self.login], subject="n104 positive control", message="control")
			made = self._queue() - seen
			self.addCleanup(self._drop, made)
			self.assertEqual(len(made), 1, "VOID: a real frappe.sendmail did not raise the Email Queue count, so 'it stayed still' proves nothing")
			frozen = self._queue()
			held_reminders.run_company(self.company)                 # the reminder, the supervisor row, the repair pass
			self.send([self.row(self.emp)])                          # the supervisor files a time: the employee is told (D3)
			req = self.requests(self.emp)[0].name
			self.h._approve(req, self.hr)                            # HR approves it
			self.assertEqual(frappe.db.count(LOG, {"for_user": self.login, "subject": ["like", "Your supervisor added%"]}), 1,
			                 "the paths ran: D3 notice exists")
			self.assertEqual(len(frappe.get_all(LOG, filters={"for_user": self.boss_user, "document_name": held_reminders.SUP_MARKER})), 1)
			self.assertEqual(self._queue(), frozen, "a path this slice adds put a mail on the queue")

	def _drop(self, names):
		frappe.db.delete("Email Queue Recipient", {"parent": ["in", list(names)]})
		frappe.db.delete("Email Queue", {"name": ["in", list(names)]})
		frappe.db.commit()


# ── AC-29, AC-30: switch first; safe to kill; the switch is read before every chunk ──

class Chunks(t.ReminderBase):
	def setUp(self):
		super().setUp()
		self.crowd = [self.emp]
		for i in range(4):
			login = self.h._login("c%d" % i, ("Employee",))
			emp = self.h._employee("Cr%d" % i, login)
			self.addCleanup(frappe.db.delete, LOG, {"for_user": login})
			self.hold(emp)
			self.crowd.append(emp)
		self.hold(self.emp)
		self.users = [frappe.db.get_value("Employee", e, "user_id") for e in self.crowd]

	def snapshot(self):
		return sorted((r.for_user, r.subject, r.description) for r in frappe.get_all(
			LOG, filters={"for_user": ["in", self.users], "document_name": held_reminders.MARKER},
			fields=["for_user", "subject", "description"]))

	def wipe(self):
		frappe.db.delete(LOG, {"for_user": ["in", self.users], "document_name": held_reminders.MARKER})
		frappe.db.commit()

	def test_a_run_killed_in_the_second_chunk_ends_where_a_clean_run_ends_AC30(self):
		with patch.object(held_reminders, "CHUNK", 2):
			held_reminders.run_company(self.company)
			clean = self.snapshot()
			self.assertEqual(len(clean), 5, "control: the clean run reminds all five")
			self.wipe()
			real = held_reminders.fixable_days
			calls = []

			def dies_in_chunk_two(*a, **k):
				calls.append(1)
				if len(calls) == 2:
					raise RuntimeError("killed in chunk 2")
				return real(*a, **k)
			with patch.object(held_reminders, "fixable_days", dies_in_chunk_two):
				with self.assertRaises(RuntimeError):
					held_reminders.run_company(self.company)
			frappe.db.rollback()          # what a killed worker leaves is what was committed
			held_reminders.run_company(self.company)
			self.assertEqual(self.snapshot(), clean)
			before = {r.name: r.modified for r in frappe.get_all(LOG, filters={"for_user": ["in", self.users]}, fields=["name", "modified"])}
			held_reminders.run_company(self.company)
			after = {r.name: r.modified for r in frappe.get_all(LOG, filters={"for_user": ["in", self.users]}, fields=["name", "modified"])}
			self.assertEqual(after, before, "the run after recovery wrote nothing")

	def test_switching_off_between_chunk_one_and_two_makes_chunk_two_do_nothing_AC29(self):
		real = held_reminders.fixable_days
		calls = []

		def flips_the_switch_after_chunk_one(*a, **k):
			calls.append(1)
			out = real(*a, **k)
			if len(calls) == 1:
				frappe.db.set_value("Company", self.company, held_day.REMIND, 0)
			return out
		with patch.object(held_reminders, "CHUNK", 2), patch.object(held_reminders, "fixable_days", flips_the_switch_after_chunk_one):
			held_reminders.run_company(self.company)
		self.assertEqual(len(calls), 1, "chunk 2 must not even read the days")
		self.assertLess(len(self.snapshot()), 5, "chunk 2's people were not reminded")

	def test_a_switched_off_company_costs_one_delete_and_reads_no_attendance_AC29(self):
		held_reminders.run_company(self.company)
		self.assertEqual(len(self.snapshot()), 5, "control: rows exist before the switch goes off")
		frappe.db.set_value("Company", self.company, held_day.REMIND, 0)
		with _Sql() as off:
			held_reminders.run_company(self.company)
		self.assertEqual(self.snapshot(), [], "AC-26: the rows are deleted once")
		blob = " ".join(off.q)
		for table in ("tabAttendance`", "tabAttendance Request", "tabEmployee Checkin", "tabLeave Application",
		              "tabHoliday", "tabSalary Slip"):
			self.assertNotIn(table, blob, "a switched-off company must not read " + table)
		self.assertEqual(len([q for q in off.q if q.lstrip().lower().startswith("delete")]), 1)
		with _Sql() as again:
			held_reminders.run_company(self.company)
		# "Silent" is "writes nothing new" (spec AC-29, 12 Dec): the delete runs on every run and matches
		# nothing from the second run on. Skipping it would need a read, which costs the same one statement.
		writes = [q for q in again.q if q.lstrip().lower().startswith(("delete", "insert", "update"))]
		self.assertEqual(len(writes), 1, "one delete per run: %r" % writes)
		self.assertTrue(writes[0].lstrip().lower().startswith("delete"), writes)
		self.assertEqual(self.snapshot(), [], "and it deleted nothing: no row came back")
		blob = " ".join(again.q)
		for table in ("tabAttendance`", "tabAttendance Request", "tabEmployee Checkin", "tabLeave Application",
		              "tabHoliday", "tabSalary Slip"):
			self.assertNotIn(table, blob, "the second run must not read " + table)


# ── AC-42, AC-39: the day-one start date and the patch ───────────────────────

class TheStartDate(t.ReminderBase):
	def test_only_days_on_or_after_the_start_date_are_reminded_AC42(self):
		start = getdate(self.day)
		frappe.db.set_value("Company", self.company, held_day.REMIND_FROM, start)
		people, emps = {}, [self.emp]
		for key, days in (("on", [start]), ("before", [add_days(start, -1)]), ("both", [add_days(start, -2), start])):
			login = self.h._login("sd" + key, ("Employee",))
			emp = self.h._employee("Sd" + key, login)
			self.addCleanup(frappe.db.delete, LOG, {"for_user": login})
			for day in days:
				self.hold(emp, day=day)
			people[key] = login
			emps.append(emp)
		held_reminders.run_company(self.company)
		got = {k: frappe.get_all(LOG, filters={"for_user": u, "document_name": held_reminders.MARKER}, pluck="subject")
		       for k, u in people.items()}
		self.assertEqual(len(got["on"]), 1, "a day ON the start date is reminded")
		self.assertEqual(got["before"], [], "a day before it is not")
		self.assertEqual(len(got["both"]), 1)
		self.assertTrue(got["both"][0].startswith("1 day not paid yet:"), "only the day on or after the start is named: %s" % got["both"])
		# the number of reminded people is what the data says, read from the data
		owed = {p for (p,) in frappe.db.sql("""select employee from `tabAttendance` where docstatus = 1 and status = 'Held'
		        and company = %s and attendance_date >= %s and employee in %s""", (self.company, start, tuple(emps)))}
		mine = {e for e in owed if frappe.db.get_value("Employee", e, "user_id")}
		self.assertEqual(len(mine), len([u for u in [self.login] + list(people.values())
		                                 if frappe.db.count(LOG, {"for_user": u, "document_name": held_reminders.MARKER})]))

	def test_the_patch_turns_the_reminder_on_from_the_first_of_december_only_where_held_days_are_on_AC39_AC42(self):
		from alvoraa_portal.patches.v1_0 import held_reminders_start_104 as patch104
		other = self.h.other_company
		frappe.db.set_value("Company", self.company, {held_day.SWITCH: 1, held_day.REMIND: 0, held_day.REMIND_FROM: None})
		frappe.db.set_value("Company", other, {held_day.SWITCH: 0, held_day.REMIND: 0, held_day.REMIND_FROM: None})
		self.addCleanup(frappe.db.set_value, "Company", other, {held_day.REMIND: 0, held_day.REMIND_FROM: None})
		patch104.execute()
		self.assertEqual(frappe.db.get_value("Company", self.company, [held_day.REMIND, held_day.REMIND_FROM]),
		                 (1, getdate("2026-12-01")))
		self.assertEqual(frappe.db.get_value("Company", other, [held_day.REMIND, held_day.REMIND_FROM]), (0, None),
		                 "a company that does not hold days is left alone")
		# a company that switched the reminder off keeps it off and keeps its date through a second migrate
		frappe.db.set_value("Company", self.company, {held_day.REMIND: 0, held_day.REMIND_FROM: "2026-12-03"})
		patch104.execute()
		held_day.after_migrate()
		self.assertEqual(frappe.db.get_value("Company", self.company, [held_day.REMIND, held_day.REMIND_FROM]),
		                 (0, getdate("2026-12-03")))


# ── AC-6, AC-3, AC-12: over a real HTTP request ──────────────────────────────

class HeldMonthsOverHttp(t.ReminderBase):
	URL = "/api/method/alvoraa_portal.attendance_correction.held_months"

	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.pw = frappe.generate_hash(length=16)
		update_password(self.login, self.pw)
		frappe.db.set_value("User", self.login, "last_password_reset_date", frappe.utils.nowdate())
		self.hold(self.emp)
		frappe.db.commit()

	def tearDown(self):
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")
		super().tearDown()

	def signed_in(self):
		client = Client(application)
		r = client.post("/api/method/login", headers=self.host, data={"usr": self.login, "pwd": self.pw})
		self.assertEqual(r.status_code, 200, "the test login must work or every refusal below is meaningless")
		return client

	def token(self, client):
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)
		with patch("frappe.sessions.generate_csrf_token", live_token):
			html = client.get("/hrms-employee", headers=self.host).get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(found and found.group(1) not in ("None", "fetch"), "the portal page carries a real token")
		return found.group(1)

	def post(self, client, token=None, **data):
		headers = dict(self.host)
		if token:
			headers["X-Frappe-CSRF-Token"] = token
		return client.post(self.URL, headers=headers, data=data)

	def test_control_a_signed_in_post_is_answered_and_is_not_cacheable_AC12(self):
		client = self.signed_in()
		r = self.post(client, self.token(client))
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(len(json.loads(r.get_data(as_text=True))["message"]["months"]), 1)
		cache = (r.headers.get("Cache-Control") or "").lower()
		self.assertNotIn("public", cache)
		self.assertNotRegex(cache, r"max-age=[1-9]")

	def test_a_guest_a_get_and_a_person_who_has_left_get_no_count_AC6(self):
		client = self.signed_in()
		token = self.token(client)
		guest = Client(application).post(self.URL, headers=self.host)
		self.assertIn(guest.status_code, (401, 403))
		self.assertNotIn("message", json.loads(guest.get_data(as_text=True)))
		got = client.get(self.URL, headers=self.host)
		self.assertIn(got.status_code, (403, 405))
		self.assertNotIn("message", json.loads(got.get_data(as_text=True)))
		frappe.init(site=self.site)
		frappe.connect()
		frappe.db.set_value("Employee", self.emp, "status", "Left")
		frappe.db.commit()
		left = self.post(client, token)
		self.assertEqual(left.status_code, 403, left.get_data(as_text=True)[:300])
		self.assertNotIn("message", json.loads(left.get_data(as_text=True)))
