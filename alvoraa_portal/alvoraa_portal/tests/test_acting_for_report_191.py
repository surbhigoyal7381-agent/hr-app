"""Slice 191 (ALV-745): a manager asks HR to fix a day for a report, and the request records who raised it
and whether they said they told a person who has no login.

Fixtures come from the 086 suite (a boss, direct reports with no login, an HR Manager, shift 09:00-18:00).
Every refusal test sits beside a control that proves the same act works for the case that is allowed.
"""

from unittest.mock import patch

import frappe
from frappe.utils import add_days

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import grooming, held_team
from alvoraa_portal.tests import test_held_day_085 as hd
from alvoraa_portal.tests.test_held_team_086 import REQUEST, HeldTeamCase, setUpModule as _setup_086

BY, TOLD = ac.ACTING_BY, ac.ACTING_TOLD
NO_LOGIN = "has no login, so HR cannot show them this request. Tell"


def setUpModule():
	_setup_086()


class ActingCase(HeldTeamCase):
	def setUp(self):
		super().setUp()
		self.ravi = self.person("Ravi", self.boss, login=False)   # no user_id
		self.priya = self.login_report("Priya")              # enabled login
		self.dev = self.login_report("Dev", enabled=False)   # disabled login
		self.gita = self.report("Gita")                      # a user_id that points at no User
		frappe.db.set_value("Employee", self.gita, "user_id", "nobody.%s@example.com" % self.h.tag.lower())
		self.other_boss = self.person("Otherboss")
		self.sunil = self.person("Sunil", self.other_boss)   # not Meena's report
		self.tara = self.person("Tara", self.ravi)           # skip level
		self.anil = self.person("Anil", self.boss, login=False)
		frappe.db.set_value("Employee", self.anil, "status", "Left")
		frappe.set_user("Administrator")

	def login_report(self, first, enabled=True):
		"""A direct report with a login of their own. Linking the login when the Employee is created is what
		gives it the Employee role (add_roles alone does not), as `BulkCase.staff` does."""
		login = self.h._login("own" + first.lower(), ())
		emp = self.h._employee(first, login)
		doc = frappe.get_doc("Employee", emp)
		doc.reports_to = self.boss
		doc.save(ignore_permissions=True)
		if not enabled:
			frappe.db.set_value("User", login, "enabled", 0)
		self.logins = getattr(self, "logins", {})
		self.logins[emp] = login
		return emp

	def as_user(self, user, fn):
		frappe.set_user(user)
		try:
			return fn()
		finally:
			frappe.set_user("Administrator")

	def first(self, emp):
		return frappe.db.get_value("Employee", emp, "employee_name").split(" ")[0]

	def go(self, emp, told=0, user=None, **kw):
		frappe.set_user(user or self.boss_email)
		try:
			args = dict(reason="On Duty", explanation="Worked at the other site", told_in_person=told)
			args.update(kw)
			return ac.raise_for_report(emp, self.day, **args)
		finally:
			frappe.set_user("Administrator")

	def stored(self, emp):
		return frappe.db.get_value(REQUEST, {"employee": emp}, [BY, TOLD, "owner"], as_dict=True)

	def count(self, emp):
		return frappe.db.count(REQUEST, {"employee": emp})


class TestTheServerRecordsIt(ActingCase):
	def test_a_report_with_a_login_is_stored_as_not_needed_and_the_manager_is_the_session(self):
		"""AC-1. The manager id agrees with the request's owner."""
		self.go(self.priya)
		row = self.stored(self.priya)
		self.assertEqual(row[BY], self.boss)
		self.assertEqual(row[TOLD], "Not needed")
		self.assertEqual(frappe.db.get_value("Employee", row[BY], "user_id"), row.owner)

	def test_a_report_with_no_login_and_the_tick_is_stored_as_told(self):
		"""AC-2."""
		self.go(self.ravi, told=1)
		row = self.stored(self.ravi)
		self.assertEqual((row[BY], row[TOLD]), (self.boss, "Told in person"))

	def test_a_tick_sent_by_hand_for_a_report_with_a_login_is_stored_as_not_needed(self):
		"""AC-6. The server never stores a claim the form did not offer."""
		self.go(self.priya, told=1)
		self.assertEqual(self.stored(self.priya)[TOLD], "Not needed")

	def test_a_disabled_login_counts_as_no_login(self):
		"""AC-3 and AC-8."""
		with self.assertRaises(frappe.ValidationError) as cm:
			self.go(self.dev)
		self.assertIn(self.first(self.dev) + " " + NO_LOGIN, str(cm.exception))
		self.assertEqual(self.count(self.dev), 0)
		self.go(self.dev, told=1)
		self.assertEqual(self.stored(self.dev)[TOLD], "Told in person")

	def test_a_user_id_that_points_at_no_user_counts_as_no_login(self):
		"""AC-9, fail closed."""
		with self.assertRaises(frappe.ValidationError):
			self.go(self.gita)
		self.assertEqual(self.count(self.gita), 0)

	def test_no_tick_is_refused_in_the_exact_words_and_nothing_is_stored(self):
		"""AC-7. Anything but 1 is no tick."""
		for told in (0, "0", None, 2, "yes"):
			with self.assertRaises(frappe.ValidationError) as cm:
				self.go(self.ravi, told=told)
			self.assertEqual(str(cm.exception).strip(),
			                 "{0} has no login, so HR cannot show them this request. Tell {0} in person, "
			                 "then tick the box. Nothing was sent.".format(self.first(self.ravi)))
		self.assertEqual(self.count(self.ravi), 0)
		self.go(self.ravi, told=1)           # the control: the same act with the tick is filed
		self.assertEqual(self.count(self.ravi), 1)

	def test_the_older_refusals_still_come_first(self):
		"""AC-10 and AC-37, AC-38, AC-39."""
		with self.assertRaises(frappe.PermissionError):                 # not in her line at all
			self.go(self.sunil)
		with self.assertRaises(frappe.PermissionError) as cm:           # skip level: her sentence
			self.go(self.tara, told=1)
		self.assertIn("report directly", str(cm.exception))
		with self.assertRaises(frappe.PermissionError):
			self.go(self.anil, told=1)
		with self.assertRaises(frappe.ValidationError) as cm:
			self.go(self.ravi, explanation="")
		self.assertIn("Say why", str(cm.exception))
		self.assertEqual(sum(self.count(e) for e in (self.sunil, self.tara, self.anil, self.ravi)), 0)

	def test_the_switch_off_refusal_comes_before_the_tick_refusal(self):
		"""AC-10(b): with the manager switch off and no tick, the switch sentence is the one she reads."""
		with patch.object(ac, "manager_on_behalf_on", return_value=False):
			with self.assertRaises(frappe.PermissionError) as cm:
				self.go(self.ravi)
		self.assertIn("does not let a manager ask", str(cm.exception))
		self.assertNotIn(NO_LOGIN, str(cm.exception))
		self.assertEqual(self.count(self.ravi), 0)

	def test_a_manager_raising_for_themselves_records_nothing_extra(self):
		"""AC-4 and A2. Their own record goes down the ordinary own-request path."""
		frappe.db.set_value("Employee", self.boss, "user_id", self.boss_email)
		self.go(self.boss, told=1)
		row = self.stored(self.boss)
		self.assertIsNone(row[BY])
		self.assertIsNone(row[TOLD])


class TestNobodyForgesOrEditsIt(ActingCase):
	def doc(self, **extra):
		d = {"doctype": REQUEST, "employee": self.priya, "company": self.h.company, "from_date": self.day,
		     "to_date": self.day, "reason": "On Duty", "explanation": "x"}
		d.update(extra)
		return frappe.get_doc(d)

	def test_a_request_posted_straight_to_the_document_starts_empty(self):
		"""AC-31, as the report (Employee role) and as Administrator."""
		for user in (self.logins[self.priya], "Administrator"):
			frappe.set_user(user)
			try:
				doc = self.doc(**{BY: self.boss, TOLD: "Told in person"}).insert()
			finally:
				frappe.set_user("Administrator")
			row = frappe.db.get_value(REQUEST, doc.name, [BY, TOLD], as_dict=True)
			self.assertEqual((row[BY], row[TOLD]), (None, None), user)
			frappe.delete_doc(REQUEST, doc.name, force=True)

	def test_nobody_changes_either_field_afterwards_and_the_attempt_leaves_one_line(self):
		"""AC-32, AC-35."""
		name = self.go(self.ravi, told=1)["name"]
		for user in ("Administrator", self.hr, self.boss_email):
			for field, value in ((TOLD, "Not needed"), (BY, self.priya)):
				frappe.set_user(user)
				try:
					doc = frappe.get_doc(REQUEST, name)
					doc.set(field, value)
					with patch("hrms.alvoraa_hr_core.access.log_refusal") as logged:
						with self.assertRaises(frappe.PermissionError):
							doc.save(ignore_permissions=user == "Administrator")
				finally:
					frappe.set_user("Administrator")
				self.assertEqual(logged.call_count, 1, (user, field))
				self.assertEqual(logged.call_args[0][0], "SEC-2", (user, field))   # this guard's own rule, not another refusal
				self.assertNotIn("Ravi", str(logged.call_args))
		row = self.stored(self.ravi)
		self.assertEqual((row[BY], row[TOLD]), (self.boss, "Told in person"))
		doc = frappe.get_doc(REQUEST, name)       # a save that keeps the same values is not refused
		doc.explanation = (doc.explanation or "") + " "
		doc.save(ignore_permissions=True)

	def test_hr_can_still_decide_a_request_and_the_fields_stay(self):
		"""AC-36."""
		name = self.go(self.priya)["name"]
		frappe.set_user(self.hr)
		try:
			ac.decide(name, False, note="No")
		finally:
			frappe.set_user("Administrator")
		row = self.stored(self.priya)
		self.assertEqual((row[BY], row[TOLD]), (self.boss, "Not needed"))

	def test_a_desk_cancel_cannot_carry_a_change_to_either_field(self):
		"""AC-36 (the cancel path) and SEC-5. Frappe skips `validate` on a cancel, so the guard must also be on
		`before_cancel`. Sent the way Desk sends it: `savedocs` with the whole document and the action "Cancel"."""
		import json
		from frappe.desk.form.save import savedocs
		name = self.go(self.priya)["name"]
		frappe.set_user(self.hr)
		try:
			ac.decide(name, True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(REQUEST, name, "docstatus"), 1)
		doc = frappe.get_doc(REQUEST, name).as_dict()
		doc[TOLD] = "Told in person"
		doc[BY] = self.priya
		frappe.set_user(self.hr)
		try:
			with patch("hrms.alvoraa_hr_core.access.log_refusal") as logged:
				with self.assertRaises(frappe.PermissionError):
					savedocs(json.dumps(doc, default=str), "Cancel")
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(logged.call_args[0][0], "SEC-2")
		row = frappe.db.get_value(REQUEST, name, ["docstatus", BY, TOLD], as_dict=True)
		self.assertEqual((row.docstatus, row[BY], row[TOLD]), (1, self.boss, "Not needed"))

	def test_an_amended_copy_starts_empty(self):
		"""AC-33, a real amend: approve, cancel, then copy the cancelled request as Desk's Amend does and insert it."""
		name = self.go(self.ravi, told=1)["name"]
		frappe.set_user(self.hr)
		try:
			ac.decide(name, True)
		finally:
			frappe.set_user("Administrator")
		frappe.get_doc(REQUEST, name).cancel()
		self.assertEqual(tuple(frappe.db.get_value(REQUEST, name, [BY, TOLD])), (self.boss, "Told in person"))
		copy = frappe.copy_doc(frappe.get_doc(REQUEST, name))
		copy.docstatus = 0
		copy.amended_from = name
		copy.insert(ignore_permissions=True)
		row = frappe.db.get_value(REQUEST, copy.name, [BY, TOLD])
		self.assertEqual(tuple(row), (None, None))

	def test_nothing_in_the_app_writes_either_field_after_insert(self):
		"""AC-34. A static look at the source: no db_set or set_value naming them."""
		import os
		import re
		root = os.path.dirname(os.path.dirname(__file__))
		hits = []
		for d, _dirs, files in os.walk(root):
			if "tests" in d.split(os.sep) or "node_modules" in d:
				continue
			for f in files:
				if f.endswith(".py"):
					src = open(os.path.join(d, f)).read()
					for m in re.finditer(r"(db_set|set_value)\([^)]*(%s|%s)" % (BY, TOLD), src):
						hits.append((f, m.group(0)[:60]))
		self.assertEqual(hits, [])

	def test_the_two_hooks_are_wired(self):
		"""The pin test: a bad merge that drops either hook fails here."""
		hooks = frappe.get_hooks("doc_events")["Attendance Request"]
		self.assertIn("alvoraa_portal.attendance_correction.stamp_acting_fields", hooks["before_insert"])
		self.assertIn("alvoraa_portal.attendance_correction.guard_acting_fields", hooks["validate"])


class TestLinkFieldsAndUserPermissions(ActingCase):
	def test_the_field_ignores_user_permissions_and_the_report_can_still_read_the_request(self):
		"""3.1a. Without the flag a User Permission on the report's own Employee hides a request that links to
		the manager. This is the break-test target for `ignore_user_permissions`."""
		self.go(self.priya)
		login = self.logins[self.priya]
		if not frappe.db.exists("User Permission", {"user": login, "allow": "Employee", "for_value": self.priya}):
			frappe.get_doc({"doctype": "User Permission", "user": login, "allow": "Employee",
			                "for_value": self.priya}).insert(ignore_permissions=True)
		frappe.clear_cache(user=login)
		frappe.set_user(login)
		try:
			seen = frappe.get_list(REQUEST, filters={"employee": self.priya}, pluck="name")
			doc = frappe.get_doc(REQUEST, seen[0]) if seen else None
			readable = bool(doc) and frappe.has_permission(REQUEST, "read", doc)
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(seen, "the report cannot list their own request")
		self.assertTrue(readable)
		self.assertEqual(frappe.get_meta(REQUEST).get_field(BY).ignore_user_permissions, 1)


class TestWhatTheScreenIsTold(ActingCase):
	def test_month_says_whether_the_box_is_needed_only_to_the_direct_manager(self):
		"""AC-17 and AC-49."""
		frappe.set_user(self.boss_email)
		try:
			flags = {e: ac.month(employee=e).get("needs_tick") for e in (self.ravi, self.dev, self.gita, self.priya)}
			self.assertEqual(flags, {self.ravi: True, self.dev: True, self.gita: True, self.priya: False})
			self.assertEqual(ac.month(employee=self.ravi)["asker_name"], frappe.db.get_value("Employee", self.boss, "employee_name"))
			self.assertNotIn("needs_tick", ac.month(employee=self.tara))      # skip level: not a direct report
			frappe.db.set_value("Employee", self.boss, "user_id", self.boss_email)
			self.assertNotIn("needs_tick", ac.month())                        # her own month
		finally:
			frappe.set_user("Administrator")

	def test_team_days_flags_raisable_rows_with_the_same_two_reads_for_any_page(self):
		"""AC-21. The boolean agrees with the one-person rule."""
		for e in (self.ravi, self.priya, self.dev):
			self.hold(e)
		frappe.set_user(self.boss_email)
		try:
			out = ac.team_days(from_date=self.day, to_date=self.day)
			by = {r["employee"]: r.get("needs_tick") for r in out["rows"] if r["can_raise"]}
			self.assertEqual(by, {self.ravi: True, self.priya: False, self.dev: True})
			self.assertTrue(out["asker_name"])
			self.assertTrue(all("needs_tick" not in r for r in out["rows"] if not r["can_raise"]))
		finally:
			frappe.set_user("Administrator")

	def test_without_login_agrees_with_the_grooming_rule(self):
		"""One meaning of "no login": the batch form must answer as `grooming._subject_user` does."""
		people = [self.ravi, self.priya, self.dev, self.gita]
		bare = ac.without_login(people)
		for e in people:
			self.assertEqual(e in bare, grooming._subject_user(e) is None, e)
		self.assertEqual(ac.without_login([]), set())


class TestHrReadsIt(ActingCase):
	def test_hr_sees_who_raised_it_and_the_claim_and_an_own_request_shows_nothing(self):
		"""AC-26, AC-27, AC-54."""
		self.go(self.ravi, told=1)
		self.go(self.priya)
		frappe.set_user(self.hr)
		try:
			rows = {r["employee"]: r for r in ac.to_review()}
		finally:
			frappe.set_user("Administrator")
		boss_name = frappe.db.get_value("Employee", self.boss, "employee_name")
		self.assertEqual(rows[self.ravi]["acting"], {"by": boss_name, "told": "Told in person"})
		self.assertEqual(rows[self.priya]["acting"], {"by": boss_name, "told": "Not needed"})
		for r in rows.values():
			self.assertNotIn(BY, r)
			self.assertNotIn(TOLD, r)
		frappe.db.set_value("Employee", self.ravi, "reports_to", self.other_boss)   # AC-54
		frappe.set_user(self.hr)
		try:
			again = {r["employee"]: r for r in ac.to_review()}
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(again[self.ravi]["acting"]["by"], boss_name)

	def test_a_site_without_the_columns_still_lists_requests(self):
		"""AC-44."""
		self.go(self.priya)
		real = frappe.db.has_column

		def fake(doctype, col):
			return False if col in (BY, TOLD) else real(doctype, col)
		frappe.set_user(self.hr)
		try:
			with patch.object(frappe.db, "has_column", side_effect=fake):
				rows = ac.to_review()
		finally:
			frappe.set_user("Administrator")
		self.assertTrue(any(r["employee"] == self.priya for r in rows))
		self.assertTrue(all("acting" not in r for r in rows))

	def test_a_site_without_the_columns_never_asks_for_them_in_month_team_days_or_my_requests(self):
		"""AC-44, the other three calls: with `has_column` false for both, no statement names either column."""
		self.hold(self.ravi)
		real, seen = frappe.db.has_column, []
		real_sql = frappe.db.sql

		def fake(doctype, col):
			return False if col in (BY, TOLD) else real(doctype, col)

		def spying(query, *a, **k):
			seen.append(str(query))
			return real_sql(query, *a, **k)
		with patch.object(frappe.db, "has_column", side_effect=fake), patch.object(frappe.db, "sql", spying):
			self.as_user(self.boss_email, lambda: ac.month(employee=self.ravi))
			self.as_user(self.boss_email, lambda: ac.team_days(from_date=self.day, to_date=self.day))
			self.as_user(self.logins[self.priya], ac.my_requests)
		self.assertTrue(seen)
		self.assertEqual([q[:80] for q in seen if BY in q or TOLD in q], [])

	def test_the_employee_own_list_never_carries_the_two_columns(self):
		"""AC-50 side: `_shape` drops them."""
		row = ac._shape({"name": "X", "docstatus": 0, BY: self.boss, TOLD: "Told in person"})
		self.assertNotIn(BY, row)
		self.assertNotIn(TOLD, row)


class TestSeveralPeopleSends(ActingCase):
	def test_send_held_refuses_a_no_login_row_with_the_pointer_and_sends_the_rest(self):
		"""AC-23, AC-25."""
		for e in (self.ravi, self.priya, self.dev):
			self.hold(e)
		out = self.send([self.row(self.ravi), self.row(self.priya), self.row(self.dev)])
		ok = {r["employee"]: r for r in out["results"]}
		self.assertTrue(ok[self.priya]["ok"])
		for e, first in ((self.ravi, "Ravi"), (self.dev, "Dev")):   # `first` is unused: names carry the run's tag
			self.assertFalse(ok[e]["ok"])
			self.assertEqual(ok[e]["sentence"],
			                 "Not sent. %s has no login, so this one cannot be sent with others. Open %s's own "
			                 "day, tick that you told them, and send it from there." % (self.first(e), self.first(e)))
			self.assertEqual(self.count(e), 0)
		self.assertEqual((out["sent"], out["not_sent"]), (1, 2))

	def test_send_bulk_refuses_a_no_login_row_the_same_way(self):
		"""AC-24."""
		for e in (self.ravi, self.priya):
			att = frappe.get_doc({"doctype": "Attendance", "employee": e, "company": self.h.company,
			                      "attendance_date": self.day, "status": "Absent", "shift": hd.SHIFT})
			att.insert(ignore_permissions=True)
			att.submit()
		frappe.set_user(self.boss_email)
		try:
			out = held_team.send_bulk(rows=[
				{"employee": self.ravi, "from_date": self.day, "to_date": self.day, "reason": "On Duty",
				 "explanation": "Worked at the other site"},
				{"employee": self.priya, "from_date": self.day, "to_date": self.day, "reason": "On Duty",
				 "explanation": "Worked at the other site"}])
		finally:
			frappe.set_user("Administrator")
		ok = {r["employee"]: r for r in out["results"]}
		self.assertFalse(ok[self.ravi]["ok"])
		self.assertIn("cannot be sent with others", ok[self.ravi]["sentence"])
		self.assertTrue(ok[self.priya]["ok"])
		self.assertEqual(self.count(self.ravi), 0)


class TestWordsAndLeaks(ActingCase):
	def test_no_new_sentence_says_consent_or_describes_a_person(self):
		"""AC-30. The server-built sentences."""
		for told in (0,):
			with self.assertRaises(frappe.ValidationError) as cm:
				self.go(self.ravi, told=told)
		text = str(cm.exception).lower()
		for banned in ("consent", "agreed", "confirmed by employee", "illiterate", "uneducated"):
			self.assertNotIn(banned, text)

	def test_a_raise_leaves_neither_field_nor_the_reason_in_the_error_log(self):
		"""AC-50."""
		before = frappe.db.count("Error Log")
		self.go(self.ravi, told=1, explanation="private words 191")
		self.assertEqual(frappe.db.count("Error Log"), before)

	def test_no_new_rate_limit_and_no_ignore_permissions_on_the_door(self):
		"""AC-53."""
		import inspect
		src = "\n".join(l for l in inspect.getsource(ac.raise_for_report).splitlines() if not l.strip().startswith("#"))
		self.assertNotIn("ignore_permissions=True", src)
		self.assertNotIn("rate_limit", src)


class TestFixRound1(ActingCase):
	"""Fix round 1, after the independent test pass (D3, D4, D5): controls that had no committed test."""

	def spy(self, fn):
		"""How many SQL statements `fn` makes (the shape test_held_team_086 uses)."""
		real, n = frappe.db.sql, [0]

		def counting(*a, **k):
			n[0] += 1
			return real(*a, **k)
		with patch.object(frappe.db, "sql", counting):
			fn()
		return n[0]

	# D3 ------------------------------------------------------------------------------------------------
	def test_a_manager_who_holds_only_narrow_scope_rows_can_raise_it(self):
		"""The `manager_scope` rows name one doctype each. A manager with only those, and not the own-record
		row, still files it, because the Link field ignores User Permissions."""
		for name in frappe.get_all("User Permission", filters={"user": self.boss_email, "allow": "Employee",
		                           "for_value": self.boss}, pluck="name"):
			frappe.delete_doc("User Permission", name, ignore_permissions=True, force=True)
		left = frappe.get_all("User Permission", filters={"user": self.boss_email}, fields=["allow", "for_value", "applicable_for"])
		self.assertTrue(left and all(r.applicable_for for r in left), left)
		frappe.clear_cache(user=self.boss_email)
		self.go(self.priya)
		self.assertEqual(self.stored(self.priya)[BY], self.boss)

	# D5 ------------------------------------------------------------------------------------------------
	def test_AC5_an_extra_argument_naming_another_manager_is_dropped(self):
		"""AC-5. The stored manager is the session's, whatever the call carries."""
		frappe.set_user(self.boss_email)
		try:
			frappe.call(ac.raise_for_report, employee=self.priya, from_date=self.day, reason="On Duty",
			            explanation="Worked at the other site", **{BY: self.other_boss})
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(self.stored(self.priya)[BY], self.boss)

	def test_AC45_the_install_hook_makes_both_columns_and_running_it_twice_adds_nothing(self):
		"""AC-45 and AC-43. `bench install-app` never runs a migrate, so the hook must be on after_install too."""
		self.assertIn("alvoraa_portal.attendance_correction.after_migrate", frappe.get_hooks("after_install"))
		self.assertIn("alvoraa_portal.attendance_correction.after_migrate", frappe.get_hooks("after_migrate"))
		ac.after_migrate()
		ac.after_migrate()
		for col in (BY, TOLD):
			self.assertTrue(frappe.db.has_column(REQUEST, col), col)
			self.assertEqual(frappe.db.count("Custom Field", {"dt": REQUEST, "fieldname": col}), 1, col)

	def test_AC51_a_disabled_login_is_told_once_without_the_new_fields_and_no_login_is_told_nothing(self):
		"""AC-51: one Alert row, no email queued, and neither value in the words."""
		for e in (self.dev, self.ravi):
			self.hold(e)
		mails = frappe.db.count("Email Queue")
		for e in (self.dev, self.ravi):
			self.go(e, told=1, reason=None, missing_time="18:30", missing_log="OUT", explanation="Saw him leave")
		rows = frappe.get_all("Notification Log", filters={"document_name": ["in", frappe.get_all(
			REQUEST, filters={"employee": ["in", [self.dev, self.ravi]]}, pluck="name")]},
			fields=["for_user", "type", "document_type", "subject", "email_content"])
		self.assertEqual(len(rows), 1, rows)
		self.assertEqual((rows[0].for_user, rows[0].type, rows[0].document_type), (self.logins[self.dev], "Alert", "Attendance"))
		for word in ("Told in person", "Not needed"):
			self.assertNotIn(word, (rows[0].subject or "") + (rows[0].email_content or ""))
		self.assertEqual(frappe.db.count("Email Queue"), mails)

	def test_AC52_hr_of_another_company_cannot_read_it_or_list_it(self):
		"""AC-52. The control: HR of the same company lists it."""
		self.go(self.ravi, told=1)
		name = frappe.db.get_value(REQUEST, {"employee": self.ravi})
		other_hr = self.h._login("hrother191", ("HR Manager",))
		self.h._employee("Hrother", other_hr, company=self.h.other_company)
		self.assertIn(name, [r["name"] for r in self.as_user(self.hr, ac.to_review)])
		self.assertNotIn(name, [r["name"] for r in self.as_user(other_hr, ac.to_review)])
		with self.assertRaises(frappe.PermissionError):
			self.as_user(other_hr, lambda: frappe.get_doc(REQUEST, name).check_permission("read"))

	def test_AC55_the_name_is_still_shown_after_the_manager_has_left(self):
		"""AC-55."""
		self.go(self.ravi, told=1)
		boss_name = frappe.db.get_value("Employee", self.boss, "employee_name")
		frappe.db.set_value("Employee", self.boss, "status", "Left")
		rows = {r["employee"]: r for r in self.as_user(self.hr, ac.to_review)}
		self.assertEqual(rows[self.ravi]["acting"], {"by": boss_name, "told": "Told in person"})

	# D4 ------------------------------------------------------------------------------------------------
	def test_AC28_the_review_page_adds_one_read_for_the_manager_names_whatever_the_page(self):
		"""AC-28: with the columns on, one statement more than with them off, for 2 rows and for 8."""
		def reads(n_rows):
			while self.count_raised < n_rows:
				e = self.person("Q%d" % self.count_raised, self.boss)
				self.go(e, told=1)
				self.count_raised += 1
			real = frappe.db.has_column

			def off(doctype, col):
				return False if col in (BY, TOLD) else real(doctype, col)
			self.as_user(self.hr, ac.to_review)             # warm the caches
			with_cols = self.spy(lambda: self.as_user(self.hr, ac.to_review))
			with patch.object(frappe.db, "has_column", side_effect=off):
				self.as_user(self.hr, ac.to_review)
				without = self.spy(lambda: self.as_user(self.hr, ac.to_review))
			return with_cols - without
		self.count_raised = 0
		self.assertEqual((reads(2), reads(8)), (1, 1))

	def test_AC21_team_days_adds_at_most_two_reads_for_the_whole_page_whatever_its_size(self):
		"""AC-21: the cost of `without_login` is the same for a page of 1 and a page of 4 raisable rows."""
		people = [self.ravi, self.priya, self.dev, self.gita]
		for e in people:
			self.hold(e)

		def extra(page_length):
			def run():
				return self.as_user(self.boss_email, lambda: ac.team_days(
					from_date=self.day, to_date=self.day, page_length=page_length))
			run()                                              # warm
			real = self.spy(run)
			with patch.object(ac, "without_login", lambda names: set()):
				run()
				none = self.spy(run)
			return real - none
		small, big = extra(1), extra(4)
		self.assertEqual(small, big)
		self.assertTrue(0 < big <= 2, big)
