"""Slice 197 (ALV-756): the Mark left call. Who may, whose, which state, which date (AC-30 to 47, 54, 55, 59, 62, 63).

Every refusal has a positive control beside it. Each case runs as a real login with the site date pinned."""

from unittest import mock

import frappe
from frappe.utils import add_days, getdate

from alvoraa_portal import absent_without_leave as aw
from alvoraa_portal.tests.fixtures_194 import Kit, day
from alvoraa_portal.tests.fixtures_197 import LAST_WORKED, NOT_HERE, Base197


class MarkLeftCall197(Base197):
	def own_confirmers(self, *users):
		"""The test site may hold more HR Managers than 089's cap, which makes `_recipients` empty. A role
		of our own, held by these users only, makes a report reach exactly them."""
		import hrms.alvoraa_org_structure.settings as org

		if not frappe.db.exists("Role", "S197 Confirmer"):
			frappe.get_doc({"doctype": "Role", "role_name": "S197 Confirmer"}).insert(ignore_permissions=True)
		for u in users:
			frappe.get_doc("User", u).add_roles("S197 Confirmer")
		patcher = mock.patch.object(org, "confirm_role", return_value="S197 Confirmer")
		patcher.start()
		self.addCleanup(patcher.stop)

	# AC-30, AC-55 (the login and the open report; the phone block is slice 013's own test)
	def test_happy_path_and_what_a_left_save_does(self):
		self.own_confirmers(self.conf_user)
		p = self.listed("Anil")
		login = frappe.db.get_value("Employee", p, "user_id")
		# a manager's open report, so there is something for the Left to close and a reporter to tell
		frappe.set_user(self.mgr_user)
		from alvoraa_portal.leaver_report import send_leaver_report
		send_leaver_report(employee=p, last_working_day=str(add_days(frappe.utils.nowdate(), -3)))
		frappe.set_user("Administrator")
		self.assertTrue(frappe.get_all("ToDo", filters={"alv_leaver_employee": p, "status": "Open"}), "control")

		a = self.call(self.conf_user, p)

		self.assertEqual(a, {"ok": True, "last_working_day": LAST_WORKED, "marked_on": "2026-12-16"})
		s = self.status(p)
		self.assertEqual((s.status, str(s.relieving_date)), ("Left", LAST_WORKED))
		self.assertEqual(frappe.db.get_value("User", login, "enabled"), 0, "ERPNext switches the login off")
		self.assertFalse(frappe.get_all("ToDo", filters={"alv_leaver_employee": p, "status": "Open"}))
		bell = frappe.get_all("Notification Log", filters={"for_user": self.mgr_user, "subject": ["like", "Confirmed:%"]})
		self.assertEqual(len(bell), 1, "the existing 089 hook told the reporter once")

	# AC-30
	def test_box_off_refused(self):
		p = self.listed()
		Kit.switch(self.kit.company, False)
		with self.assertRaises(frappe.PermissionError):
			self.call(self.conf_user, p)
		Kit.switch(self.kit.company, True)
		self.assert_untouched(p)
		self.assertTrue(self.call(self.conf_user, p)["ok"], "control: on again, it works")

	# AC-31
	def test_scope_matrix(self):
		other = self.second_company()
		off = "A197 Off %s" % self.kit.tag
		if not frappe.db.exists("Company", off):
			frappe.get_doc({"doctype": "Company", "company_name": off, "abbr": "Z%s" % self.kit.tag[-2:].upper(),
			                "default_currency": "INR", "country": "India"}).insert(ignore_permissions=True)
		Kit.switch(other, True)
		Kit.switch(off, False)
		br1, br2 = self.kit.branch("Br1"), self.kit.branch("Br2")
		mine = self.listed("Mine", branch=br1)
		in_y = self.kit.employee("InY", company=other)
		in_z = self.kit.employee("InZ", company=off)
		in_br2 = self.listed("InBr2", branch=br2)
		for p in (in_y, in_z):
			self.kit.absent(p, [0, 1, 3, 4, 5, 6, 7])
		store_user, _ = self.hr("store", companies=[self.kit.company, off], branches=[br1])
		for p in (in_y, in_z, in_br2):
			self.refused(store_user, p, NOT_HERE)
			self.assert_untouched(p)
		self.refused(store_user, "HR-EMP-NOPE-197", NOT_HERE)
		self.assertTrue(self.call(store_user, mine)["ok"], "control: the one in scope works")

	# AC-32
	def test_nobody_marks_themselves(self):
		hr2_user, hr2 = self.hr("selfhr")
		self.kit.absent(hr2, [0, 1, 3, 4, 5, 6, 7])
		self.refused(hr2_user, hr2, NOT_HERE)
		self.assertEqual(self.status(hr2).status, "Active")

	# AC-33
	def test_raiser_cannot_confirm(self):
		h_user, h = self.hr("raiser")
		second_user, _ = self.hr("second")
		self.own_confirmers(h_user, second_user, self.conf_user)
		p = self.listed("Anil", reports_to=h)
		frappe.set_user(h_user)
		from alvoraa_portal.leaver_report import send_leaver_report
		send_leaver_report(employee=p, last_working_day=str(add_days(frappe.utils.nowdate(), -3)))
		frappe.set_user("Administrator")
		self.refused(h_user, p, "You reported that %s left, so another HR person must confirm it. "
		             "Nothing was changed." % frappe.db.get_value("Employee", p, "first_name"))
		self.assert_untouched(p)
		self.assertTrue(self.call(second_user, p)["ok"], "control: a second confirmer can")

	# AC-34 (test round): a lone confirmer's own report is refused at sending, so they hold no open report
	# and the direct mark works. The refusal is the control: without it the raiser rule would block them.
	def test_lone_hr_marks_directly(self):
		self.own_confirmers(self.conf_user)
		# earlier tests in this class gave the role to their own HR users, who share the company; "lone" means
		# the only holder, so take it from everyone else (rolled back with the class)
		frappe.db.delete("Has Role", {"role": "S197 Confirmer", "parent": ["!=", self.conf_user]})
		p = self.listed("Anil", reports_to=self.conf)
		from alvoraa_portal.leaver_report import send_leaver_report
		frappe.set_user(self.conf_user)
		with self.assertRaises(frappe.PermissionError) as c:
			send_leaver_report(employee=p, last_working_day=str(add_days(frappe.utils.nowdate(), -3)))
		frappe.set_user("Administrator")
		self.assertIn("Nobody can confirm this yet", str(c.exception))
		self.assertFalse(frappe.get_all("ToDo", filters={"alv_leaver_employee": p}), "no open report exists")
		self.assertTrue(self.call(self.conf_user, p)["ok"])
		self.assertEqual(self.status(p).status, "Left")

	# AC-35
	def test_on_list_recheck_and_a_failed_list(self):
		p = self.listed("Anil")
		self.kit.punch(p, "2026-12-15 09:00:00")      # came back yesterday: the run is broken
		self.assertIn("is no longer on this list", self.refused(self.conf_user, p))
		self.assert_untouched(p)
		q = self.listed("Bina")
		with mock.patch.object(aw, "lists_for", return_value=(None, None, [], {})):
			self.refused(self.conf_user, q, "The list could not be checked. Nothing was changed. Try again.")
		self.assert_untouched(q)
		self.assertTrue(self.call(self.conf_user, q)["ok"], "control")

	# AC-36
	def test_tick_and_date_required(self):
		p = self.listed("Anil")
		tick = "Tick the box to confirm the written notices were sent and the waiting time is over. Nothing was changed."
		for bad in (None, 0, "0", "no", False, ""):
			self.refused(self.conf_user, p, tick, confirmed=bad)
		for bad in (None, "", "  ", "not a date"):
			self.refused(self.conf_user, p, "Choose the last day Anil actually worked. Nothing was changed.".replace(
				"Anil", frappe.db.get_value("Employee", p, "first_name")), day_=bad)
		self.assert_untouched(p)
		self.assertTrue(self.call(self.conf_user, p, confirmed="true")["ok"])

	# AC-37
	def test_date_rules(self):
		p = self.listed("Anil")
		first = frappe.db.get_value("Employee", p, "first_name")
		self.refused(self.conf_user, p, "The last working day cannot be in the future. Nothing was changed.",
		             day_="2026-12-17")
		self.refused(self.conf_user, p, "The last working day cannot be before %s joined on 01 Jan 2020. "
		             "Nothing was changed." % first, day_="2019-12-31")
		self.assert_untouched(p)
		# 40 days back works: HR has no 31-day limit
		self.assertTrue(self.call(self.conf_user, p, day_="2026-11-06")["ok"])

	# AC-38
	def test_punch_after_date(self):
		p = self.listed("Anil")
		first = frappe.db.get_value("Employee", p, "first_name")
		self.kit.punch(p, "2026-12-16 09:00:00")      # this morning: the list stops at yesterday, so he is still listed
		self.refused(self.conf_user, p, "%s has a check-in after 7 Dec. Choose the last day %s actually worked. "
		             "Nothing was changed." % (first, first))
		self.assert_untouched(p)
		# a punch ON the last day is allowed
		q = self.listed("Bina")
		self.kit.punch(q, "2026-12-07 09:00:00")
		self.assertTrue(self.call(self.conf_user, q)["ok"])

	# AC-39
	def test_worked_day_after_date(self):
		p = self.listed("Anil")
		self.kit.mark(p, "2026-12-16", "Present")
		self.assertIn("has a day marked as worked after 7 Dec", self.refused(self.conf_user, p))
		q = self.listed("Bina")
		self.kit.mark(q, "2026-12-16", "Present", submit=False)      # a draft does not count
		self.assertTrue(self.call(self.conf_user, q)["ok"])

	# AC-40
	def test_open_request_after_date(self):
		p = self.listed("Anil")
		self.kit.leave(p, "2026-12-17", "2026-12-18")
		self.assertIn("leave or attendance request waiting for a day after 7 Dec", self.refused(self.conf_user, p))
		q = self.listed("Bina")
		req = frappe.get_doc({"doctype": "Attendance Request", "employee": q, "company": self.kit.company,
		                      "from_date": "2026-12-17", "to_date": "2026-12-17", "reason": "Work From Home"})
		req.flags.ignore_validate = True
		req.flags.ignore_mandatory = True
		req.insert(ignore_permissions=True)
		self.assertIn("waiting for a day after 7 Dec", self.refused(self.conf_user, q))
		frappe.db.set_value("Attendance Request", req.name, "alvoraa_review_status", "Declined")
		self.assertTrue(self.call(self.conf_user, q)["ok"], "control: a declined request does not block")

	# Review finding 4: approved leave is not "waiting"; it has its own sentence and names nobody else
	def test_approved_leave_after_date_has_its_own_words(self):
		p = self.listed("Anil")
		self.kit.leave(p, "2026-12-17", "2026-12-18", status="Approved", docstatus=1)
		msg = self.refused(self.conf_user, p)
		self.assertIn("has leave approved for a day after 7 Dec", msg)
		self.assertIn("Cancel that leave first", msg)
		self.assertNotIn("waiting", msg)
		self.assertNotIn("Answer it first", msg)
		self.assert_untouched(p)
		self.kit.leave(p, "2026-12-21", "2026-12-22")    # an open one as well: that one still needs an answer
		self.assertIn("waiting for a day after 7 Dec", self.refused(self.conf_user, p))

	# Review P4 + security M2: what a failed save does with the error and the log
	def _fail_save(self, p, hook, **patch_kw):
		Employee = type(frappe.new_doc("Employee"))   # the class the site really uses, not the parent
		with mock.patch.object(Employee, hook, side_effect=patch_kw["exc"]), \
				mock.patch.object(frappe, "log_error") as logged:
			with self.assertRaises(Exception) as c:
				self.call(self.conf_user, p)
		return c.exception, logged

	def test_failed_save_before_anything_is_written_logs_nothing(self):
		p = self.listed("Anil")
		err, logged = self._fail_save(p, "validate", exc=frappe.ValidationError("a hook said no"))
		self.assertEqual(logged.call_count, 0, "an ordinary refusal that saved nothing is not logged as an error")

	def test_left_but_login_still_on_is_logged_once_without_a_name(self):
		p = self.listed("Anil")
		user = frappe.db.get_value("Employee", p, "user_id")
		err, logged = self._fail_save(p, "on_update", exc=frappe.ValidationError("a late hook said no"))
		self.assertEqual(logged.call_count, 1)
		kw = logged.call_args.kwargs
		self.assertEqual(kw["title"], "absent_without_leave: Mark left did not finish")
		self.assertIn("If the person is Left but can still sign in", kw["message"])
		self.assertIn(p, kw["message"])
		self.assertNotIn("Anil", kw["message"])
		self.assertTrue(frappe.db.get_value("User", user, "enabled"))

	def test_the_line_is_written_even_when_the_login_already_reads_off(self):
		# Review R1: in a real request Frappe switches the login off in the same transaction, then a later hook
		# fails and everything after the last commit is rolled back. At the moment of the catch the login reads
		# "off" although the rollback will turn it back on, so the line must not depend on it.
		p = self.listed("Anil")
		user = frappe.db.get_value("Employee", p, "user_id")

		def switch_off_then_fail(*a, **k):
			frappe.db.set_value("User", user, "enabled", 0)
			raise frappe.ValidationError("a late hook said no")

		err, logged = self._fail_save(p, "on_update", exc=switch_off_then_fail)
		self.assertEqual(logged.call_count, 1)
		self.assertNotIn("Anil", logged.call_args.kwargs["message"])

	def test_late_permission_error_is_not_one_of_our_refusals(self):
		p = self.listed("Anil")
		err, _logged = self._fail_save(p, "on_update", exc=frappe.PermissionError("late hook"))
		self.assertIsInstance(err, frappe.ValidationError)
		self.assertNotIsInstance(err, frappe.PermissionError,
		                         "the sheet adds 'It may already have been saved' to anything that is not a PermissionError")

	def test_erpnext_html_with_names_never_reaches_the_response(self):
		p = self.listed("Bina")
		self.kit.employee("R3", reports_to=p)
		real = frappe.db.count
		seen = []

		def count(doctype, *a, **k):
			f = a[0] if a else k.get("filters")
			if doctype == "Employee" and isinstance(f, dict) and "reports_to" in f and not seen:
				seen.append(1)
				return 0
			return real(doctype, *a, **k)

		import traceback
		with mock.patch.object(frappe.db, "count", side_effect=count):
			with self.assertRaises(frappe.PermissionError) as c:
				self.call(self.conf_user, p)
		text = "".join(traceback.format_exception(c.exception))
		self.assertNotIn("R3", text, "the traceback Frappe may send to the browser names nobody")
		self.assertNotIn("<", text)

	# AC-41, D1
	def test_still_reporting_count_and_the_race(self):
		p = self.listed("Meena")
		self.kit.employee("R1", reports_to=p)
		self.assertIn("1 person still reports to", self.refused(self.conf_user, p))
		self.kit.employee("R2", reports_to=p)
		msg = self.refused(self.conf_user, p)
		self.assertIn("2 people still report to", msg)
		self.assertNotIn("R1", msg)
		self.assert_untouched(p)
		# The race: nobody under the person at the count, then somebody is moved in before the save.
		q = self.listed("Bina")
		self.kit.employee("R3", reports_to=q)
		real = frappe.db.count
		seen = []

		def count(doctype, *a, **k):
			f = a[0] if a else k.get("filters")
			if doctype == "Employee" and isinstance(f, dict) and "reports_to" in f and not seen:
				seen.append(1)
				return 0
			return real(doctype, *a, **k)

		with mock.patch.object(frappe.db, "count", side_effect=count):
			msg = self.refused(self.conf_user, q)
		self.assertIn("1 person still reports to", msg)
		self.assertNotIn("<", msg)
		self.assertNotIn("R3", msg)
		for m in frappe.local.message_log:
			self.assertNotIn("<", m["message"], "ERPNext's HTML message, with names, was dropped")
			self.assertNotIn("R3", m["message"])

	# AC-43
	def test_post_only(self):
		fn = aw.mark_left_from_absent_list
		self.assertIn(fn, frappe.whitelisted)
		self.assertNotIn(fn, frappe.guest_methods)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"])

	# AC-45
	def test_past_date_recalculates_nothing(self):
		p = self.listed("Anil")
		count = lambda: (frappe.db.count("Attendance", {"employee": p}), frappe.db.count("Salary Slip", {"employee": p}))
		before = count()
		self.assertTrue(self.call(self.conf_user, p, day_="2026-11-26")["ok"])
		self.assertEqual(count(), before)

	# AC-46
	def test_person_without_login(self):
		p = self.listed("Anil", login=False)
		self.assertTrue(self.call(self.conf_user, p)["ok"])
		self.assertEqual(self.status(p).status, "Left")

	# AC-47 (the sentence a second press reaches; two real connections at once are NOT exercised here)
	def test_second_press_says_already_left(self):
		p = self.listed("Anil")
		self.call(self.conf_user, p)
		other, _ = self.hr("other")
		first = frappe.db.get_value("Employee", p, "first_name")
		self.refused(other, p, "%s is already marked as left." % first)
		self.assertEqual(len(self.notes(p)), 1)

	# AC-54
	def test_silent_revert_is_caught(self):
		p = self.listed("Anil")
		real = frappe.db.get_value

		def get_value(*a, **k):
			if a[:1] == ("Employee",) and (a[2] if len(a) > 2 else k.get("fieldname")) == ["status", "relieving_date"]:
				return frappe._dict(status="Active", relieving_date=None)
			return real(*a, **k)

		frappe.db.savepoint("t197")
		with mock.patch.object(frappe.db, "get_value", side_effect=get_value):
			self.assertIn("your role cannot change", self.refused(self.conf_user, p))
		frappe.db.rollback(save_point="t197")     # what a failed request does
		self.assert_untouched(p)

	# AC-59
	def test_who_may_not(self):
		p = self.listed("Anil")
		plain = self.kit.user("plain")
		self.kit.employee("Plain", user=plain, reports_to=self.mgr)
		hr_user, _ = self.hr("hruser", roles=("HR User",))
		sm = self.kit.user("sm", ("System Manager", "HR Manager"))
		self.kit.employee("Sm", user=sm)
		left_user, left = self.hr("lefthr")
		frappe.db.set_value("Employee", left, "status", "Left")
		for who in (self.mgr_user, hr_user, sm, "Administrator", left_user, plain, "Guest"):
			with self.assertRaises(frappe.PermissionError, msg=who):
				self.call(who, p)
		self.assert_untouched(p)
		self.assertTrue(self.call(self.conf_user, p)["ok"], "control")

	# AC-62, AC-63
	def test_confirm_role_is_read_each_time(self):
		import hrms.alvoraa_org_structure.settings as org

		if not frappe.db.exists("Role", "S197 Confirmer"):
			frappe.get_doc({"doctype": "Role", "role_name": "S197 Confirmer"}).insert(ignore_permissions=True)
		p = self.listed("Anil")
		user, _ = self.hr("rolehr", roles=("HR User", "S197 Confirmer"))
		with mock.patch.object(org, "confirm_role", return_value="S197 Confirmer"):
			self.assertTrue(self.tile(user)["can_mark_left"])
			frappe.get_doc("User", user).remove_roles("S197 Confirmer")
			frappe.clear_document_cache("User", user)
			with self.assertRaises(frappe.PermissionError):
				self.call(user, p)
			self.assertFalse(self.tile(user)["can_mark_left"])
		with mock.patch.object(org, "confirm_role", return_value="Employee"):
			with self.assertRaises(frappe.PermissionError):
				self.call(self.conf_user, p)
			self.assertFalse(self.tile(self.conf_user)["can_mark_left"])
		self.assert_untouched(p)
