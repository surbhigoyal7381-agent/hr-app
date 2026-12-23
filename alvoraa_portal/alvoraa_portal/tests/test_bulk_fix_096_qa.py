"""Slice 096 · test round: the acceptance criteria the build's own file did not hold.

What this file adds, and why (each class names the spec items it proves):

* TestTheDoorsOverHttp      SEC-6, AC-51, AC-52, AC-32: the send over real HTTP (method, guest, CSRF, rate limit).
* TestWhoIsAskingAndWhere   AC-23, AC-55, AC-96, AC-97: no team, switch off, a leaver, a manager who has left.
* TestEveryRowIsHeldToTheRules  AC-53, AC-57, AC-58, Q3: one send, eight bad rows, one good one.
* TestATwentyRowSendWithAFault  AC-60, AC-62 (Q8), AC-64: a fault in the middle keeps the good rows, even after a rollback.
* TestTheFilingWindow       AC-15: the window holds for a run and for a row of the send.
* TestApprovingARange       AC-19, AC-74, AC-105: what HR's approval writes, day by day, and what cancelling does.
* TestTheQueryStaysWithHr   Q13, AC-95, AC-118: a peer and an HR login out of scope read nothing; the manager cannot edit.
* TestWhatConfirmStillAsks  D-2 / SEC-8 / AC-75: the roles and reasons that keep the Confirm.

Fixtures are the build file's (`test_bulk_fix_096.BulkCase`, which is 086's): people are made the way the app makes them.
"""

import json
import re
from unittest.mock import patch

import frappe
from frappe.app import application
from frappe.utils import add_days, nowdate
from frappe.utils.password import update_password
from werkzeug.test import Client

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import held_day, held_team, punch_fix
from alvoraa_portal.field_app_limits import _hash
from alvoraa_portal.tests import test_bulk_fix_096 as b

REQUEST, ATT, FIX = b.REQUEST, b.ATT, b.FIX


def setUpModule():
	b.setUpModule()


def keep_default(case, key):
	"""Put a site default back after the test. The send commits, and the case's own cleanup rolls back, so a plain
	restore is lost and the value stays on the site (it did, once: a window of 5 days failed every later test)."""
	saved = frappe.db.get_default(key)

	def put_back():
		frappe.db.rollback()
		frappe.db.set_default(key, saved or "")
		frappe.db.commit()
	case.addCleanup(put_back)


class TestTheDoorsOverHttp(b.BulkCase):
	"""Calling the function in process skips Frappe's own request checks. These go through the WSGI application."""

	SEND = "/api/method/alvoraa_portal.held_team.send_bulk"
	LIST = "/api/method/alvoraa_portal.held_team.bulk_days"

	def setUp(self):
		super().setUp()
		self.site = frappe.local.site
		self.host = {"Host": self.site}
		self.emp, _ = self.staff("Http")
		self.absent_run(self.emp)
		self.password = frappe.generate_hash(length=16)
		update_password(self.boss_email, self.password)
		# A new login is sent to /update-password at its first page; a person who has already set one is not.
		frappe.db.set_value("User", self.boss_email, {"reset_password_key": "", "last_password_reset_date": nowdate()})
		frappe.db.commit()
		self.client = Client(application)
		self.addCleanup(self._clear_limit)

	def tearDown(self):
		self.reconnect()
		super().tearDown()

	def reconnect(self):
		"""The WSGI application tears the request down; put this test's own state back."""
		frappe.init(site=self.site)
		frappe.connect()
		frappe.set_user("Administrator")

	def _clear_limit(self):
		self.reconnect()
		key = frappe.cache.make_key("rl:alvoraa_portal.held_team.send_bulk:%s:3600" % _hash(self.boss_email))
		frappe.cache.delete(key)

	def login(self):
		r = self.client.post("/api/method/login", headers=self.host, data={"usr": self.boss_email, "pwd": self.password})
		self.assertEqual(r.status_code, 200)

	def token(self):
		"""Frappe saves a CSRF token only when it is not under test, and without one its check passes. Save it the
		live way, or the check these tests are about never runs (the same trick as test_people_trends_http_090)."""
		def live_token():
			frappe.local.session.data.csrf_token = frappe.generate_hash()
			frappe.local.session_obj.update(force=True)

		with patch("frappe.sessions.generate_csrf_token", live_token):
			resp = self.client.get("/hrms-employee", headers=self.host)
			html = resp.get_data(as_text=True)
		found = re.search(r'csrf_token\s*=\s*"([^"]+)"', html)
		self.assertTrue(found and found.group(1) not in ("None", "fetch"),
		                "the page carries a real token (status %s, %s)" % (resp.status_code, html[:200]))
		return found.group(1)

	def rows(self):
		return json.dumps(b._rows([self.emp], base=self))

	def filed(self):
		self.reconnect()
		return self.count(self.emp)

	def test_a_guest_a_get_and_a_post_without_the_token_are_refused_and_file_nothing(self):
		# a guest
		r = self.client.post(self.SEND, headers=self.host, data={"rows": self.rows()})
		self.assertNotEqual(r.status_code, 200)
		self.assertEqual(self.filed(), 0)
		# a signed-in GET
		self.login()
		token = self.token()
		r = self.client.get(self.SEND, headers={**self.host, "X-Frappe-CSRF-Token": token}, query_string={"rows": self.rows()})
		self.assertNotEqual(r.status_code, 200)
		self.assertEqual(self.filed(), 0)
		# a signed-in POST with no token
		r = self.client.post(self.SEND, headers=self.host, data={"rows": self.rows()})
		self.assertNotEqual(r.status_code, 200)
		self.assertEqual(self.filed(), 0)
		# control: the same POST with the token is served and files the one request
		r = self.client.post(self.SEND, headers={**self.host, "X-Frappe-CSRF-Token": token}, data={"rows": self.rows()})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertEqual(json.loads(r.get_data(as_text=True))["message"]["sent"], 1)
		self.assertEqual(self.filed(), 1)

	def test_the_eleventh_send_in_an_hour_is_refused_and_files_nothing(self):
		self.login()
		token = self.token()
		head = {**self.host, "X-Frappe-CSRF-Token": token}
		for n in range(10):
			r = self.client.post(self.SEND, headers=head, data={"rows": "[]"})
			self.assertNotIn("Too many sends", r.get_data(as_text=True), "send %d" % (n + 1))
		r = self.client.post(self.SEND, headers=head, data={"rows": self.rows()})
		self.assertNotEqual(r.status_code, 200)
		self.assertIn("Too many sends. Please wait a while.", r.get_data(as_text=True))
		self.assertEqual(self.filed(), 0)

	def test_the_list_read_is_a_get_that_is_never_public(self):
		self.login()
		token = self.token()
		r = self.client.get(self.LIST, headers={**self.host, "X-Frappe-CSRF-Token": token},
		                    query_string={"from_date": str(self.first), "to_date": str(self.last)})
		self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
		self.assertNotIn("public", (r.headers.get("Cache-Control") or "").lower())
		self.assertEqual([x["employee"] for x in json.loads(r.get_data(as_text=True))["message"]["rows"]], [self.emp])


class TestWhoIsAskingAndWhere(b.BulkCase):
	def send(self, rows, user=None):
		frappe.set_user(user or self.boss_email)
		try:
			return held_team.send_bulk(rows=rows)
		finally:
			frappe.set_user("Administrator")

	def test_the_send_is_post_only_and_not_open_to_guests(self):
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[held_team.send_bulk], ["POST"])
		self.assertNotIn(held_team.send_bulk, frappe.guest_methods)
		self.assertNotIn(held_team.bulk_days, frappe.guest_methods)
		self.assertIn(held_team.bulk_days, frappe.whitelisted)

	def test_a_login_with_no_reports_files_nothing_and_every_row_is_logged(self):
		emp, _ = self.staff("Target")
		self.absent_run(emp)
		colleague, colleague_login = self.staff("Colleague")      # reports to the boss too, but has no team of their own
		with patch.object(held_team.access, "log_refusal") as logged:
			out = self.send(b._rows([emp], base=self), user=colleague_login)
		self.assertEqual((out["sent"], out["not_sent"]), (0, 1))
		self.assertEqual(out["results"][0]["sentence"], held_team.NOT_YOURS)
		self.assertEqual(logged.call_count, 1)
		self.assertEqual(self.count(emp), 0)
		self.assertEqual(self.send(b._rows([emp], base=self))["sent"], 1)        # control: the boss may

	def test_the_manager_switch_off_closes_the_list_and_the_send(self):
		emp, _ = self.staff("Sw")
		self.absent_run(emp)
		keep_default(self, ac.MANAGER_ON_BEHALF_KEY)
		frappe.db.set_default(ac.MANAGER_ON_BEHALF_KEY, "0")
		self.refused(lambda: self.send(b._rows([emp], base=self)), "cannot send for anybody")
		self.assertEqual(self.count(emp), 0)
		frappe.set_user(self.boss_email)
		try:
			self.assertEqual(held_team.bulk_days(from_date=str(self.first), to_date=str(self.last))["rows"], [])
		finally:
			frappe.set_user("Administrator")
		frappe.db.set_default(ac.MANAGER_ON_BEHALF_KEY, "")      # control: unset means on
		self.assertEqual(self.send(b._rows([emp], base=self))["sent"], 1)

	def test_a_leaver_among_the_direct_reports_is_not_filed_for_and_not_listed(self):
		gone, _ = self.staff("Gone")
		stays, _ = self.staff("Stays")
		for e in (gone, stays):
			self.absent_run(e)
		frappe.db.set_value("Employee", gone, {"status": "Left", "relieving_date": add_days(nowdate(), -20)})
		out = self.send(b._rows([gone, stays], base=self))
		by = {r["employee"]: r for r in out["results"]}
		self.assertTrue(by[stays]["ok"])
		self.assertFalse(by[gone]["ok"], "a person who has left was filed for")
		self.assertEqual(self.count(gone), 0)
		frappe.set_user(self.boss_email)
		try:
			listed = {r["employee"] for r in held_team.bulk_days(from_date=str(self.first), to_date=str(self.last))["rows"]}
		finally:
			frappe.set_user("Administrator")
		self.assertNotIn(gone, listed)

	def test_a_manager_who_has_left_files_nothing(self):
		emp, _ = self.staff("OrphanOfBoss")
		self.absent_run(emp)
		frappe.db.set_value("Employee", self.boss, {"status": "Left", "relieving_date": add_days(nowdate(), -3)})
		out = None
		try:
			out = self.send(b._rows([emp], base=self))
		except (frappe.ValidationError, frappe.PermissionError):
			pass
		self.assertEqual(self.count(emp), 0, "a manager who has left filed a request: %s" % (out,))


class TestEveryRowIsHeldToTheRules(b.BulkCase):
	"""AC-58: one send, one good row and a bad row of each kind. Each bad one is refused alone, with its own sentence."""

	def send(self, rows):
		frappe.set_user(self.boss_email)
		try:
			return held_team.send_bulk(rows=rows)
		finally:
			frappe.set_user("Administrator")

	def made(self, name, run=True):
		e, _ = self.staff(name)
		if run:
			self.absent_run(e)
		return e

	def test_each_kind_of_bad_row_is_refused_alone_and_the_good_row_goes(self):
		good = self.made("Good")
		eight = self.made("Eight")
		future = self.made("Future")
		held = self.made("HeldOne", run=False)
		self.absent_run(held, self.first, add_days(self.last, -1))
		self.hold(held, day=self.last)
		declined = self.made("Declined")
		paid = self.made("Paid")
		_ = b._raw_slip(paid, self.h.company, self.first, self.last)
		first_req = self.file(declined, self.first, self.first)["name"]
		frappe.db.set_value(REQUEST, first_req, "alvoraa_review_status", "Declined")
		lunch = self.made("Lunch")
		long_words = self.made("Long")
		rows = (b._rows([good], base=self)
		        + b._rows([eight], first=add_days(nowdate(), -12), last=add_days(nowdate(), -5), base=self)
		        + b._rows([future], last=add_days(nowdate(), 1), base=self)
		        + b._rows([held], base=self)
		        + b._rows([declined], base=self)
		        + b._rows([paid], base=self)
		        + b._rows([lunch], reason="Lunch", base=self)
		        + b._rows([long_words], text="x" * 501, base=self))
		out = self.send(rows)
		by = {r["employee"]: r for r in out["results"]}
		self.assertEqual((out["sent"], out["not_sent"]), (1, 7), json.dumps(out["results"], default=str))
		self.assertTrue(by[good]["ok"])
		for who, needle in ((eight, "7 days at most"), (future, "has not happened yet"), (held, "is held"),
		                    (declined, "already declined"), (paid, "final salary slip"),
		                    (lunch, "Not sent."), (long_words, "500 characters")):
			self.assertFalse(by[who]["ok"], who)
			self.assertIn(needle, by[who]["sentence"], who)
		for who in (eight, future, held, paid, lunch, long_words):
			self.assertEqual(self.count(who), 0, who)
		self.assertEqual(self.count(declined), 1)       # only the old Declined draft; nothing new
		self.assertEqual(self.count(good), 1)

	def test_a_reason_of_exactly_five_hundred_characters_goes_and_still_carries_the_batch_line(self):
		a = self.made("Edge")
		c = self.made("Edge2")
		out = self.send(b._rows([a, c], text="y" * 500, base=self))
		self.assertEqual(out["sent"], 2)
		text = frappe.db.get_value(REQUEST, {"employee": a}, "explanation")
		self.assertIn("One of 2 sent together.", text)
		self.assertIn("their reporting manager, on behalf of the employee.", text)


class TestATwentyRowSendWithAFault(b.BulkCase):
	def test_a_fault_in_the_middle_keeps_the_good_rows_even_after_a_rollback(self):
		real = []
		for n in ("Fa", "Fb", "Fc", "Fd", "Fe"):
			e, login = self.staff(n)
			self.absent_run(e)
			real.append(e)
		order = sorted(real)
		strangers = ["ZZ-NOT-REAL-%02d" % i for i in range(15)]
		rows = b._rows(real + strangers, text="MARKERFIFTY", base=self)
		self.assertEqual(len(rows), 20)       # this test's own size: 5 real people and 15 who do not exist, inside the cap
		true = ac.raise_for_report

		def breaks_on_the_third(**kw):
			if kw["employee"] == order[2]:
				raise RuntimeError("MARKERFIFTY boom")
			return true(**kw)
		frappe.set_user(self.boss_email)
		try:
			with patch.object(ac, "raise_for_report", breaks_on_the_third):
				out = held_team.send_bulk(rows=rows)
		finally:
			frappe.set_user("Administrator")
		by = {r["employee"]: r for r in out["results"]}
		self.assertEqual(len(out["results"]), 20)
		self.assertEqual([by[e]["ok"] for e in order], [True, True, False, True, True])
		self.assertIn("Could not send this one", by[order[2]]["sentence"])
		self.assertEqual({by[s]["sentence"] for s in strangers}, {held_team.NOT_YOURS})
		self.assertEqual((out["sent"], out["not_sent"]), (4, 16))
		frappe.db.rollback()        # a whole-send rollback would take the earlier rows with it
		for e in order:
			self.assertEqual(self.count(e), 0 if e == order[2] else 1, e)
		text = frappe.db.get_value(REQUEST, {"employee": order[0]}, "explanation")
		self.assertIn("One of 20 sent together.", text)           # Q8: the number of rows sent
		self.assertNotIn("MARKERFIFTY boom", json.dumps(out))
		logs = frappe.get_all("Error Log", filters={"method": ["like", "%Bulk attendance fix send%"],
		                                            "error": ["like", "manager %s,%%" % self.boss]}, fields=["error"])
		self.assertEqual(len(logs), 1)
		self.assertIn("20 rows, 4 sent, 16 not sent, first fault RuntimeError", logs[0].error)
		self.assertNotIn("MARKERFIFTY", logs[0].error)

	def test_the_employee_never_sees_how_many_were_sent_together(self):
		emp, login = self.staff("Hidden")
		self.absent_run(emp)
		mate, _ = self.staff("HiddenMate")
		self.absent_run(mate)
		frappe.set_user(self.boss_email)
		try:
			held_team.send_bulk(rows=b._rows([emp, mate], base=self))
		finally:
			frappe.set_user("Administrator")
		frappe.set_user(login)
		try:
			seen = json.dumps(ac.my_requests(), default=str) + json.dumps(
				punch_fix.day_sheet(str(self.first)), default=str)
		finally:
			frappe.set_user("Administrator")
		self.assertNotRegex(seen, r"sent together|One of \d")
		self.assertIn("The reader was down", seen)


class TestTheFilingWindow(b.BulkCase):
	def window(self, days):
		keep_default(self, ac.MANAGER_FILING_WINDOW_KEY)
		frappe.db.set_default(ac.MANAGER_FILING_WINDOW_KEY, str(days))

	def test_the_window_holds_for_a_run_and_for_a_row_of_the_send(self):
		old, _ = self.staff("Old")
		fresh, _ = self.staff("Fresh")
		for e in (old, fresh):
			self.absent_run(e, add_days(nowdate(), -16), add_days(nowdate(), -1))
		self.window(5)
		self.refused(lambda: self.file(old, add_days(nowdate(), -16), add_days(nowdate(), -10)), "working days old")
		self.assertEqual(self.count(old), 0)
		self.file(fresh, add_days(nowdate(), -3), add_days(nowdate(), -1))      # control: inside the window
		self.assertEqual(self.count(fresh), 1)
		again, _ = self.staff("Again")
		self.absent_run(again, add_days(nowdate(), -16), add_days(nowdate(), -1))
		frappe.set_user(self.boss_email)
		try:
			out = held_team.send_bulk(rows=b._rows([again], first=add_days(nowdate(), -16),
			                                       last=add_days(nowdate(), -10), base=self))
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(out["sent"], 0)
		self.assertIn("working days old", out["results"][0]["sentence"])
		self.assertEqual(self.count(again), 0)


class TestApprovingARange(b.BulkCase):
	"""AC-19, AC-74, AC-105. HR approves the range; every day is read before and after. Confirm is ON at this company,
	as at DTC, so this also proves a manager's range needs no employee Confirm to be approved."""

	LEAVE_TYPE = "ALV096 Test LWP"

	def setUp(self):
		super().setUp()
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 1)
		frappe.clear_cache(doctype="Company")
		self.emp, _ = self.staff("Range")
		self.d = [str(add_days(nowdate(), -9 + i)) for i in range(7)]
		self.holiday_list = "ALV096 Range Holidays " + self.h.tag

	def day_off(self, day):
		"""A holiday the way the app reads one: a list assigned to the employee (v16), not the old Employee field."""
		if not frappe.db.exists("Holiday List", self.holiday_list):
			frappe.get_doc({"doctype": "Holiday List", "holiday_list_name": self.holiday_list,
			                "from_date": add_days(nowdate(), -400), "to_date": add_days(nowdate(), 400),
			                "holidays": [{"holiday_date": day, "description": "096 holiday"}]}).insert(ignore_permissions=True)
			frappe.get_doc({"doctype": "Holiday List Assignment", "applicable_for": "Employee", "assigned_to": self.emp,
			                "holiday_list": self.holiday_list,
			                "from_date": add_days(nowdate(), -300)}).insert(ignore_permissions=True).submit()
		else:
			lst = frappe.get_doc("Holiday List", self.holiday_list)
			lst.append("holidays", {"holiday_date": day, "description": "096 holiday"})
			lst.save(ignore_permissions=True)

	def on_leave(self, day):
		if not frappe.db.exists("Leave Type", self.LEAVE_TYPE):
			frappe.get_doc({"doctype": "Leave Type", "leave_type_name": self.LEAVE_TYPE, "is_lwp": 1}).insert(ignore_permissions=True)
		la = frappe.get_doc({"doctype": "Leave Application", "employee": self.emp, "leave_type": self.LEAVE_TYPE,
		                     "from_date": day, "to_date": day, "company": self.h.company, "status": "Approved",
		                     "posting_date": nowdate()})
		la.insert(ignore_permissions=True)
		la.submit()

	def status(self, day):
		return frappe.db.get_value(ATT, {"employee": self.emp, "attendance_date": day, "docstatus": 1}, "status")

	def approve(self, name):
		frappe.set_user(self.hr)
		try:
			ac.decide(name, 1, None, punch_fix.seen_token(frappe.get_doc(REQUEST, name)))
		finally:
			frappe.set_user("Administrator")

	def test_hr_approval_writes_only_what_it_should_and_never_a_day_off_or_a_leave_day(self):
		d = self.d
		self.absent(self.emp, d[0])                                                    # Absent
		pres = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company, "attendance_date": d[1],
		                       "status": "Present", "shift": b.hd.SHIFT}).insert(ignore_permissions=True)
		pres.submit()
		half = frappe.get_doc({"doctype": ATT, "employee": self.emp, "company": self.h.company, "attendance_date": d[2],
		                       "status": "Half Day", "half_day_status": "Present", "shift": b.hd.SHIFT}).insert(ignore_permissions=True)
		half.submit()
		self.day_off(d[3])                                                             # a holiday, no row
		self.on_leave(d[4])                                                            # approved leave: an On Leave row
		# d[5] has no record at all
		self.absent(self.emp, d[6])                                                    # Absent
		before = {x: self.status(x) for x in d}
		self.assertEqual(before[d[4]], "On Leave")
		self.assertIsNone(before[d[3]])
		req = self.file(self.emp, d[0], d[6])
		self.assertEqual(frappe.db.get_value(REQUEST, req["name"], ["alvoraa_needs_confirm", "alvoraa_review_status", "docstatus"]),
		                 (0, "Waiting", 0))
		self.assertEqual({x: self.status(x) for x in d}, before, "filing alone changed a day")      # HR has not decided yet
		self.approve(req["name"])
		after = {x: self.status(x) for x in d}
		self.assertEqual(after[d[0]], "Present")
		self.assertEqual(after[d[6]], "Present")
		self.assertEqual(after[d[5]], "Present", "a day with no record is created as Present")
		self.assertEqual(after[d[1]], "Present")
		self.assertEqual(after[d[2]], "Present", "no day goes down: a Half Day goes up or stays")
		self.assertIsNone(after[d[3]], "a holiday was written")
		self.assertEqual(after[d[4]], "On Leave", "a leave day was overwritten")
		# AC-105: cancel. Record what happens to each day.
		frappe.set_user(self.hr)
		try:
			frappe.get_doc(REQUEST, req["name"]).cancel()
		finally:
			frappe.set_user("Administrator")
		cancelled = {x: self.status(x) for x in d}
		self.assertEqual(cancelled[d[4]], "On Leave", "cancelling touched a leave day")
		self.assertIsNone(cancelled[d[3]])
		self.assertEqual(cancelled[d[1]], "Present", "cancelling touched a day the request never changed")
		self.cancel_result = cancelled      # read by the report: what each day became

	def test_a_range_where_every_day_is_a_day_off_is_refused_in_words(self):
		d = self.d[:2]
		for day in d:
			self.day_off(day)
		said, stage = None, "filing"
		try:
			req = self.file(self.emp, d[0], d[1])
			stage = "approval"
			self.approve(req["name"])
		except (frappe.ValidationError, frappe.PermissionError) as e:
			said = str(e)
		self.assertIsNotNone(said, "a range of days off was approved")
		self.assertIn("is a day off or leave, so there is nothing to fix", said, "refused at %s with the stock table" % stage)


class TestTheOverrideOnEveryOtherPath(b.BulkCase):
	"""Round 2. The override of Attendance Request runs on EVERY request. After the fix round it asks stock only once, so
	these pin what must not have changed: one day keeps stock's own table, a run that is not all days off is not refused,
	and the same holds for an employee's own filing and for HR's Desk insert."""

	day_off = TestApprovingARange.day_off
	on_leave = TestApprovingARange.on_leave
	LEAVE_TYPE = TestApprovingARange.LEAVE_TYPE

	def setUp(self):
		super().setUp()
		self.emp, self.login = self.staff("Ovr")
		self.d = [str(add_days(nowdate(), -9 + i)) for i in range(6)]
		self.holiday_list = "ALV096 Override Holidays " + self.h.tag

	def hr_insert(self, first, last):
		frappe.set_user(self.hr)
		try:
			return frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": first, "to_date": last,
			                       "reason": FIX, "explanation": "HR filed", "alvoraa_review_status": "Waiting"}).insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")

	def test_one_day_off_keeps_stocks_own_table_for_a_manager_the_employee_and_hr(self):
		self.day_off(self.d[0])
		for who, call in (("manager", lambda: self.file(self.emp, self.d[0], self.d[0])),
		                  ("HR Desk", lambda: self.hr_insert(self.d[0], self.d[0])),
		                  ("employee", lambda: self.as_employee(self.d[0]))):
			said = self.refused(call)
			self.assertIn("'Date', 'Reason', 'Action'", said, who)
			self.assertIn("Holiday", said, who)
			self.assertNotIn("Every day from", said, who)
		self.assertEqual(self.count(self.emp), 0)

	def as_employee(self, day):
		frappe.set_user(self.login)
		try:
			return ac.raise_correction(day, day, FIX, "mine")
		finally:
			frappe.set_user("Administrator")

	def test_two_days_off_say_it_in_words_for_every_door_and_a_run_with_a_working_day_is_not_refused(self):
		self.day_off(self.d[0])
		self.day_off(self.d[1])
		for who, call in (("manager", lambda: self.file(self.emp, self.d[0], self.d[1])),
		                  ("HR Desk", lambda: self.hr_insert(self.d[0], self.d[1]))):
			said = self.refused(call, "is a day off or leave, so there is nothing to fix")
			self.assertNotIn("'Date', 'Reason', 'Action'", said, who)
		self.assertEqual(self.count(self.emp), 0)
		# a holiday and a working day: filed, not refused
		self.file(self.emp, self.d[1], self.d[2])
		# a holiday and a leave day (two different skip reasons): words, not the table
		self.day_off(self.d[4])
		self.on_leave(self.d[5])
		self.refused(lambda: self.hr_insert(self.d[4], self.d[5]), "is a day off or leave, so there is nothing to fix")
		self.assertEqual(self.count(self.emp), 1)


class TestTheQueryStaysWithHr(b.BulkCase):
	MARK = "MARKERQ13PEER"

	def test_only_the_hr_login_in_scope_can_read_it(self):
		emp, login = self.staff("Quiet")
		self.absent_run(emp)
		req = self.file(emp)["name"]
		peer, peer_login = self.staff("Peer")
		hr_out = self.h._login("hrout", ("HR Manager",))
		self.h._employee("Hrout", hr_out, company=self.h.other_company)
		frappe.set_user(login)
		punch_fix.ask_hr(req, self.MARK + " words")
		frappe.set_user("Administrator")

		def reads(user):
			frappe.set_user(user)
			try:
				return json.dumps(frappe.get_list("ToDo", fields=["name", "description"], limit_page_length=0))
			finally:
				frappe.set_user("Administrator")
		self.assertIn(self.MARK, reads(self.hr))              # control: HR in scope reads it
		for who in (self.boss_email, peer_login, hr_out):
			self.assertNotIn(self.MARK, reads(who), who)
		# and it sits nowhere else the manager or a peer could look
		for dt, field in (("Comment", "content"), ("Version", "data"), ("Error Log", "error"),
		                  ("Notification Log", "subject"), ("Notification Log", "email_content"),
		                  ("Email Queue", "message")):
			self.assertEqual(frappe.db.count(dt, {field: ["like", "%" + self.MARK + "%"]}), 0, dt + "." + field)

	def test_the_filing_manager_cannot_edit_or_delete_the_request_he_filed(self):
		emp, _ = self.staff("Edit")
		self.absent_run(emp)
		req = self.file(emp)["name"]
		frappe.set_user(self.boss_email)
		try:
			for field, value in (("to_date", str(self.first)), ("from_date", str(self.last)), ("reason", "Work From Home"),
			                     ("explanation", "changed")):
				with self.assertRaises((frappe.ValidationError, frappe.PermissionError), msg=field):
					frappe.client.set_value(REQUEST, req, field, value)
			with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
				frappe.client.delete(REQUEST, req)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, req, ["from_date", "to_date", "reason"]),
		                 (frappe.utils.getdate(self.first), frappe.utils.getdate(self.last), FIX))


class TestWhatConfirmStillAsks(b.BulkCase):
	def setUp(self):
		super().setUp()
		frappe.db.set_value("Company", self.h.company, punch_fix.CONFIRM_SWITCH, 1)
		frappe.clear_cache(doctype="Company")

	def test_a_manager_who_also_holds_any_hr_or_admin_role_still_marks_the_request(self):
		people = []
		for n in ("Rp1", "Rp2", "Rp3", "Rp4"):
			e, _ = self.staff(n)
			self.absent_run(e)
			people.append(e)
		control = self.file(people[0])["name"]
		self.assertEqual(frappe.db.get_value(REQUEST, control, "alvoraa_needs_confirm"), 0)     # no HR role: not marked
		user = frappe.get_doc("User", self.boss_email)
		for role, e in zip(("HR User", "HR Manager", "System Manager"), people[1:]):
			user.add_roles(role)
			self.assertEqual(frappe.db.get_value(REQUEST, self.file(e)["name"], "alvoraa_needs_confirm"), 1, role)
			user.remove_roles(role)

	def test_one_day_for_a_reason_outside_the_six_is_marked(self):
		for reason in ("Forgot to Punch In", "Forgot to Punch Out", "Other"):
			e, _ = self.staff("Rs" + reason.split()[-1])
			self.absent_run(e)
			with self.predated():
				name = self.file(e, self.first, self.first, reason=reason, text="He was in")["name"]
			self.assertEqual(frappe.db.get_value(REQUEST, name, "alvoraa_needs_confirm"), 1, reason)
