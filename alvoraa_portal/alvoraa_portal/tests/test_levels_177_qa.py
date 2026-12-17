"""Slice 177, test step: the cases the build tests did not name.

Each test is named after the AC / SEC / PRIV / OPS item it proves. Every refusal also asserts that nothing was written
(`LevelCase.refused`). Fixtures are the build tests' own (slice 103's people, built through the real inserts).
"""

import ast
import inspect
import json

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import attendance_proof, held_team, inbox_api
from alvoraa_portal.tests.test_levels_177 import (
	HRONLY,
	ONLY,
	REQUEST,
	THEN,
	LevelCase,
	setUpModule,  # noqa: F401  (unittest runs it)
)


class Doors(LevelCase):
	"""AC-14, AC-15, AC-100, AC-94: who raised it decides the route."""

	def make_boss_real(self):
		# Saving the Employee is what grants a manager their User Permission, as `raise_for_report` expects.
		doc = frappe.get_doc("Employee", self.emp)
		doc.reports_to = self.mgr
		doc.save(ignore_permissions=True)

	def as_manager_raise(self, day):
		self.make_boss_real()
		frappe.set_user(self.mgr_user)
		try:
			return ac.raise_for_report(employee=self.emp, from_date=day, to_date=day, reason="Work From Home",
			                           explanation="He was on site")
		finally:
			frappe.set_user("Administrator")

	def test_ac14_a_managers_request_for_a_report_is_stamped_hr_only_under_both_manager_rules(self):
		for rule in ("manager_then_hr", "manager_only"):
			self.rule(rule)
			day = self.ord_day()
			out = self.as_manager_raise(day)
			name = out["name"] if isinstance(out, dict) else out
			self.assertEqual(self.db(name, lv.F_RULE), HRONLY, rule)
			# and the manager has nothing to clear on it, and HR may decide at once
			self.refused(self.mgr_user, lv.clear, name, name=name)
			self.decide(name, 1, by=self.hr)
			self.assertEqual(self.db(name, "docstatus"), 1)

	def test_ac14_a_held_day_sent_by_the_manager_is_stamped_hr_only(self):
		self.rule("manager_then_hr")
		self.make_boss_real()
		row = dict(employee=self.emp, date=self.day, time="18:30", in_or_out="OUT", reason="He forgot to scan out")
		frappe.set_user(self.mgr_user)
		try:
			held_team.send_held(rows=[row])
		finally:
			frappe.set_user("Administrator")
		names = frappe.get_all(REQUEST, filters={"employee": self.emp, "from_date": self.day, "owner": self.mgr_user}, pluck="name")
		self.assertEqual(len(names), 1, "the manager's send filed one request, so the assertion below is about it")
		self.assertEqual(self.db(names[0], lv.F_RULE), HRONLY)

	def test_ac100_the_three_kinds_an_employee_raises_under_manager_only(self):
		self.rule("manager_only")
		ordinary = self.raise_as_employee_ordinary()
		self.assertEqual(self.db(ordinary, lv.F_RULE), ONLY)
		frappe.set_user(self.emp_user)
		try:
			held = ac.raise_correction(self.day, reason="Forgot to Punch Out", explanation="x", missing_time="18:05",
			                           missing_log="OUT")
		finally:
			frappe.set_user("Administrator")
		held_name = held["name"] if isinstance(held, dict) else held
		self.assertEqual(self.db(held_name, lv.F_RULE), THEN, "a held day with a missing time follows Manager then HR")
		self.refused(self.mgr_user, lv.approve, held_name, name=held_name)
		self.as_user(self.mgr_user, lv.clear, held_name)

	def raise_as_employee_ordinary(self):
		day = self.ord_day()
		frappe.set_user(self.emp_user)
		try:
			out = ac.raise_correction(day, reason="Work From Home", explanation="x")
		finally:
			frappe.set_user("Administrator")
		return out["name"] if isinstance(out, dict) else out

	def test_ac94_a_manager_cannot_raise_for_a_day_the_employee_already_has_waiting(self):
		self.rule("manager_then_hr")
		name = self.raise_req()
		day = self.db(name, "from_date")
		with self.assertRaises(frappe.ValidationError):
			self.as_manager_raise(day)
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "from_date": day}), 1)


class RuleAtRaiseTime(LevelCase):
	"""SEC-1, AC-90 (Q-E): the rule on a waiting request is the rule it was raised under."""

	def test_a_waiting_request_keeps_its_rule_when_the_tenant_rule_is_switched_and_the_manager_may_still_clear(self):
		name = self.raise_req("manager_then_hr")
		before = self.db(name, "modified", lv.F_RULE)
		for later in ("hr_only", "unchanged", "manager_only"):
			self.rule(later)
			self.assertEqual(self.db(name, lv.F_RULE), THEN)
			self.assertEqual(self.db(name, "modified"), before.modified, "switching the setting wrote nothing to the request")
		self.rule("unchanged")
		self.as_user(self.mgr_user, lv.clear, name)
		self.assertEqual(self.db(name, lv.STEP), "Cleared")
		# and the HR turn rules were read from the stamp, not from the setting that is on now
		self.decide(name, 1, by=self.hr)
		self.assertEqual(self.db(name, "docstatus"), 1)

	def test_a_request_raised_with_the_rule_off_stays_unstamped_when_it_is_switched_on_later(self):
		name = self.raise_req(None)
		self.rule("manager_then_hr")
		self.refused(self.mgr_user, lv.clear, name, name=name)
		self.assertFalse(self.db(name, lv.F_RULE))


class RaiseAgain(LevelCase):
	"""AC-26, AC-75, AC-76. The build test raised "again" on a different day, which proves nothing."""

	def raise_on(self, day, user=None):
		frappe.set_user(user or self.emp_user)
		try:
			return frappe.get_doc({"doctype": REQUEST, "employee": self.emp, "from_date": day, "to_date": day,
			                       "reason": "Work From Home", "explanation": "x", "alvoraa_review_status": "Waiting"}).insert().name
		finally:
			frappe.set_user("Administrator")

	def test_ac75_the_same_day_can_be_raised_again_after_a_manager_decline_and_the_old_one_keeps_its_reason(self):
		self.rule("manager_then_hr")
		first = self.raise_req()
		day = self.db(first, "from_date")
		self.as_user(self.mgr_user, lv.decline, first, "Not on site.")
		second = self.raise_on(day)
		self.assertNotEqual(second, first)
		self.assertEqual(self.db(first, "alvoraa_review_status"), "Declined")
		self.assertEqual(self.db(first, "alvoraa_review_note"), "Not on site.")
		self.assertEqual(self.db(second, lv.F_RULE), THEN)
		# while the new one waits, a third for the same day is refused again
		with self.assertRaises(frappe.ValidationError):
			self.raise_on(day)

	def test_ac75_an_hr_decline_still_blocks_the_same_day(self):
		self.rule("manager_then_hr")
		first = self.raise_req()
		day = self.db(first, "from_date")
		self.make_old(first)
		self.decide(first, 0, by=self.hr, note="no")
		with self.assertRaises(frappe.ValidationError):
			self.raise_on(day)

	def test_ac75_a_manager_decline_does_not_let_a_second_request_in_while_another_is_waiting(self):
		self.rule("manager_then_hr")
		first = self.raise_req()
		day = self.db(first, "from_date")
		self.as_user(self.mgr_user, lv.decline, first, "No.")
		self.raise_on(day)
		self.assertEqual(frappe.db.count(REQUEST, {"employee": self.emp, "from_date": day, "alvoraa_review_status": "Waiting"}), 1)

	def test_ac76_a_raise_again_outside_the_filing_window_is_refused(self):
		self.rule("manager_then_hr")
		first = self.raise_req()
		day = self.db(first, "from_date")
		self.as_user(self.mgr_user, lv.decline, first, "No.")
		days_ago = (frappe.utils.getdate(nowdate()) - frappe.utils.getdate(day)).days
		self.assertGreaterEqual(days_ago, 1, "the fixture day is in the past, or the window cannot be shorter than it")
		frappe.db.set_default(ac.EMPLOYEE_FILING_WINDOW_KEY, str(max(days_ago - 1, 1)) if days_ago > 1 else "")
		if days_ago == 1:
			self.skipTest("the fixture day is only one day old; the window cannot be set below one day")
		with self.assertRaises(frappe.ValidationError) as cm:
			self.raise_on(day)
		self.assertIn("HR can still fix it", str(cm.exception))


class Refusals(LevelCase):
	"""SEC-2, SEC-3, AC-19, AC-34, AC-80, PRIV-5: what the log and the outbox hold after a refusal."""

	def log_start(self):
		from hrms.alvoraa_hr_core import access

		handler = next(h for h in access.security_logger().handlers if hasattr(h, "baseFilename"))
		handler.doRollover()
		with open(handler.baseFilename, "a+") as f:
			f.seek(0, 2)
			return handler.baseFilename, f.tell()

	def log_lines(self, path, start):
		with open(path) as f:
			f.seek(start)
			return [json.loads(ln[ln.index("{"):]) for ln in f.read().splitlines() if '"event": "refused"' in ln]

	def test_ac34_every_refused_caller_leaves_one_line_with_the_rule_endpoint_request_and_login_and_nothing_else(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Private reason text")
		other = self.raise_req()
		path, start = self.log_start()
		callers = (self.col_user, self.emp_user, self.h.hr2, self.hr)
		for user in callers:
			self.refused(user, lv.clear, other, name=other)
			self.refused(user, lv.decline, other, "Private reason text", name=other)
		lines = self.log_lines(path, start)
		self.assertEqual(len(lines), 2 * len(callers), "one line per refused call")
		self.assertEqual({ln["user"] for ln in lines}, set(callers))
		for ln in lines:
			self.assertEqual((ln["rule"], ln["doctype"], ln["name"]), ("SEC-3", REQUEST, other))
			self.assertIn(ln["endpoint"], ("attendance_levels.clear", "attendance_levels.decline"))
			self.assertEqual(set(ln), {"event", "at", "user", "endpoint", "doctype", "name", "rule"})
			blob = json.dumps(ln)
			for secret in ("Private reason text", frappe.db.get_value("Employee", self.emp, "employee_name")):
				self.assertNotIn(secret, blob)

	def test_ac34_a_name_that_does_not_exist_gets_the_same_sentence_as_one_that_is_not_yours(self):
		name = self.raise_req()
		sentences = []
		for target in ("NOPE-0001", name):
			with self.assertRaises(frappe.PermissionError) as cm:
				self.as_user(self.col_user, lv.clear, target)
			sentences.append(str(cm.exception))
		self.assertEqual(sentences[0], sentences[1])

	def test_ac19_a_hand_edit_of_the_fields_is_ignored_and_logged_once_per_attempt(self):
		name = self.raise_req()
		path, start = self.log_start()
		for user in (self.emp_user, self.mgr_user, self.hr):
			frappe.set_user(user)
			try:
				doc = frappe.get_doc(REQUEST, name)
				doc.set(lv.STEP, "Cleared")
				doc.save(ignore_permissions=True)     # ALV-699: not refused; the stored value is put back
			finally:
				frappe.set_user("Administrator")
		lines = [ln for ln in self.log_lines(path, start) if ln["rule"] == "SEC-2"]
		self.assertEqual(sorted(ln["user"] for ln in lines), sorted((self.emp_user, self.mgr_user, self.hr)))
		self.assertFalse(self.db(name, lv.STEP))

	def test_ac19_r2_a_stale_form_that_differs_in_four_fields_leaves_one_line(self):
		name = self.raise_req()
		lv.write_step(frappe.get_doc(REQUEST, name), "Not acted", self.hr, 2)
		frappe.set_user(self.hr)
		try:
			stale = frappe.get_doc(REQUEST, name)
		finally:
			frappe.set_user("Administrator")
		lv.write_step(frappe.get_doc(REQUEST, name), "Cleared", self.mgr_user)
		path, start = self.log_start()
		frappe.set_user(self.hr)
		try:
			stale.explanation = "edited"
			stale.save(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(len([ln for ln in self.log_lines(path, start) if ln["rule"] == "SEC-2"]), 1)

	def test_ac80_clear_decline_and_verify_send_no_email_and_make_no_notification(self):
		self.switches(1, 1)
		a = self.raise_req(file=True)
		b = self.raise_req()
		def counts():
			return frappe.db.count("Email Queue"), frappe.db.count("Notification Log")

		before = counts()
		self.open_proof(self.mgr_user, a)
		self.as_user(self.mgr_user, lv.verify_manager_proof, a)
		self.as_user(self.mgr_user, lv.clear, a)
		self.as_user(self.mgr_user, lv.decline, b, "No.")
		self.assertEqual(counts(), before)

	def test_sec12_the_manager_endpoints_take_the_row_lock_before_they_read(self):
		"""AC-35 / AC-57: two callers at once cannot both write. A true two-connection race is not run here;
		this proves the request is read FOR UPDATE on every manager endpoint."""
		a = self.raise_req()
		seen = []
		real = frappe.get_doc

		def spy(*args, **kw):
			if args and args[0] == REQUEST and len(args) > 1:
				seen.append(bool(kw.get("for_update")))
			return real(*args, **kw)

		from unittest import mock

		with mock.patch("frappe.get_doc", spy):
			self.as_user(self.mgr_user, lv.clear, a)
		self.assertTrue(seen and seen[0], "the first read of the request in `clear` locks the row")


class Payloads(LevelCase):
	"""AC-79, AC-78, PRIV-4: no file name, URL or verifier where it does not belong."""

	def test_ac79_no_list_carries_a_file_name_a_private_path_or_the_employees_view_of_a_verifier(self):
		self.switches(1, 1)
		name = self.raise_req(file=True)
		fname = frappe.db.get_value("File", {"attached_to_name": name}, "file_name")
		self.open_proof(self.mgr_user, name)
		self.as_user(self.mgr_user, lv.verify_manager_proof, name)
		# the manager's list while the request is still theirs: a cleared one leaves it, and an empty list proves nothing
		mgr_list = self.as_user(self.mgr_user, lv.manager_queue)
		self.assertIn(name, [r["name"] for r in mgr_list["rows"]])
		bell = self.as_user(self.mgr_user, lambda: inbox_api._part_attendance_fixes(inbox_api._Who(self.mgr_user))[0].rows(limit=None))
		self.assertIn(name, [r["name"] for r in bell])
		self.as_user(self.mgr_user, lv.clear, name)
		self.open_proof(self.hr, name)
		self.as_user(self.hr, attendance_proof.verify_proof, name)
		blobs = {
			"manager list": repr(mgr_list),
			"hr queue": repr(self.as_user(self.hr, ac.to_review, limit=100000)),
			"hr groups": repr(self.as_user(self.hr, lv.hr_groups)),
			"my requests": repr(self.as_user(self.emp_user, ac.my_requests)),
			"bell": repr(bell),
		}
		for where, blob in blobs.items():
			self.assertNotIn(fname, blob, where)
			self.assertNotIn("/private/", blob, where)
			self.assertNotIn("file_url", blob, where)
		for where in ("my requests",):
			for login in (self.mgr_user, self.hr):
				self.assertNotIn(login, blobs[where], f"{where}: the employee is not told who verified")

	def test_ac78_nobody_outside_the_four_people_reads_a_decline_reason_in_any_list(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Private reason text")
		outsiders = (self.col_user, self.h._login("skip2", ()), self.h._login("sup2", ("Employee",)))
		for user in outsiders:
			for fn in (lv.manager_queue, lv.hr_groups, ac.my_requests, ac.to_review):
				try:
					got = repr(self.as_user(user, fn))
				except frappe.PermissionError:
					continue          # refused outright: nothing was sent
				self.assertNotIn("Private reason text", got, f"{user} {fn.__name__}")
		for user, fn in ((self.emp_user, ac.my_requests), (self.hr, lv.hr_groups)):
			self.assertIn("Private reason text", repr(self.as_user(user, fn)), f"{user} should read it")


class Release(LevelCase):
	"""AC-82, AC-89, AC-90, AC-92, OPS-12, OPS-27: nothing changes until the rule is switched on, and nothing breaks if the
	columns are not there yet."""

	def test_ac82_the_eight_fields_exist_on_attendance_request_and_none_has_a_default(self):
		meta = frappe.get_meta(REQUEST)
		for f in lv.FIELDS:
			field = meta.get_field(f)
			self.assertIsNotNone(field, f)
			self.assertFalse(field.default, f"{f} has a default, so an old row would read as a stamped one")

	def test_ops27_with_the_columns_missing_every_reader_answers_and_none_raises(self):
		from unittest import mock

		name = self.raise_req()
		with mock.patch.object(lv, "has_fields", return_value=False):
			self.assertEqual(self.as_user(self.mgr_user, lv.manager_queue)["rows"], [])
			self.assertEqual(self.as_user(self.hr, lv.hr_groups)["with_managers"]["count"], 0)
			self.as_user(self.hr, ac.to_review, limit=100000)
			self.as_user(self.mgr_user, lambda: inbox_api._part_attendance_fixes(inbox_api._Who(self.mgr_user))[0].count())
			self.as_user(self.emp_user, ac.my_requests)
		self.assertTrue(self.db(name, lv.F_RULE), "the stored stamp is untouched")

	def test_ac90_switching_the_rule_off_changes_no_request_row(self):
		from unittest import mock

		from alvoraa_portal import hr_api

		names = [self.raise_req("manager_then_hr"), self.raise_req("manager_only")]
		before = {n: self.db(n, "modified", *lv.FIELDS) for n in names}
		# through the settings save HR uses, not a bare set_default, so any code the save runs is reached
		with mock.patch("frappe.db.commit"):
			self.as_user(self.hr, hr_api.set_org_setting, lv.RULE_KEY, "unchanged")
		self.assertEqual(frappe.db.get_default(lv.RULE_KEY), "unchanged")
		self.assertEqual({n: self.db(n, "modified", *lv.FIELDS) for n in names}, before)

	def test_ac89_ac92_the_only_writer_of_the_two_keys_is_the_settings_save_and_leave_approver_is_never_read(self):
		def code_only(module):
			"""Every name, attribute and string in the code, minus docstrings."""
			tree = ast.parse(inspect.getsource(module))
			doc_nodes = {id(n.body[0].value) for n in ast.walk(tree)
			             if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
			             and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
			out = []
			for n in ast.walk(tree):
				if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc_nodes:
					out.append(n.value)
				elif isinstance(n, ast.Attribute):
					out.append(n.attr)
				elif isinstance(n, ast.Name):
					out.append(n.id)
			return out

		for module in (lv, ac, attendance_proof):
			self.assertNotIn("leave_approver", code_only(module), module.__name__)
		from alvoraa_portal import hr_api

		setters = [t for t in ast.walk(ast.parse(inspect.getsource(lv)))
		           if isinstance(t, ast.Attribute) and t.attr in ("set_default",)]
		self.assertEqual(setters, [], "attendance_levels never writes a setting itself")
		self.assertIn(lv.RULE_KEY, hr_api.ALLOWED_ORG_SETTINGS)
		self.assertIn(lv.WAIT_KEY, hr_api.ALLOWED_ORG_SETTINGS)


class NoGuest(LevelCase):
	def test_sec12_no_endpoint_of_this_slice_is_open_to_a_guest(self):
		for fn in (lv.clear, lv.decline, lv.approve, lv.verify_manager_proof, lv.manager_queue, lv.hr_groups):
			self.assertNotIn(fn, frappe.guest_methods, fn.__name__)
		for fn, args in ((lv.clear, ("X",)), (lv.manager_queue, ()), (lv.hr_groups, ())):
			frappe.set_user("Guest")
			try:
				try:
					out = fn(*args)
				except (frappe.PermissionError, frappe.ValidationError):
					continue
				self.assertFalse(out.get("rows") or out.get("with_managers", {}).get("rows"), fn.__name__)
			finally:
				frappe.set_user("Administrator")


class SamePerson(LevelCase):
	"""SEC-6, AC-61: one person never does both steps while another HR person exists."""

	def test_the_clearer_is_refused_the_hr_step_in_bulk_and_from_the_desk_while_another_hr_person_exists(self):
		name = self.raise_req()
		frappe.db.set_value("Employee", self.emp, "reports_to", self.h.hr_emp)
		self.as_user(self.hr, lv.clear, name)

		def desk():
			frappe.get_doc(REQUEST, name).submit()
		self.refused(self.hr, desk, name=name)
		self.refused(self.hr, ac.decide, name, 1, name=name)
		# and the other HR person may
		self.decide(name, 1, by=self.h.hr2)
		self.assertEqual(self.db(name, "docstatus"), 1)


class CostWithManyPeople(LevelCase):
	"""AC-85, OPS-28: the statement count is equal with 5 and with 60 waiting requests. The people are all different and
	half are past the wait, because that is the case that costs a read each; the build test used one employee 15 times,
	which would pass even if the code asked once per person. (The spec's 200 and 400 are not run: 5 against 60 shows the
	count is flat, and 400 users would take minutes on a shared machine.)"""

	def add_people(self, start, count):
		made = []
		for i in range(start, start + count):
			login = self.h._login(f"q{i}", ())
			emp = self.h._employee(f"Q{i}", login)
			frappe.db.set_value("Employee", emp, "reports_to", self.mgr)
			frappe.set_user(login)
			try:
				doc = frappe.get_doc({"doctype": REQUEST, "employee": emp, "from_date": add_days(nowdate(), -3), "to_date": add_days(nowdate(), -3),
				                      "reason": "Work From Home", "explanation": "x", "alvoraa_review_status": "Waiting"})
				doc.flags.ignore_validate = True       # the day's attendance is not what is measured
				doc.insert(ignore_permissions=True)
			finally:
				frappe.set_user("Administrator")
			if i % 2:
				self.make_old(doc.name)
			made.append(doc.name)
		return made

	def measure(self):
		from alvoraa_portal.tests.test_levels_177_views import count_queries

		def bell():
			def build():
				part = inbox_api._part_attendance_fixes(inbox_api._Who(self.mgr_user))[0]
				return part.count(), part.rows(limit=None)
			return self.as_user(self.mgr_user, build)

		return {
			"manager list": count_queries(lambda: self.as_user(self.mgr_user, lv.manager_queue))[0],
			"hr groups": count_queries(lambda: self.as_user(self.hr, lv.hr_groups))[0],
			"hr queue": count_queries(lambda: self.as_user(self.hr, ac.to_review, limit=100000))[0],
			"bell": count_queries(bell)[0],
		}

	def test_ac85_ops28_the_statement_count_is_equal_with_5_and_with_60_different_people_waiting(self):
		self.rule("manager_then_hr")
		first = self.add_people(0, 5)
		small = self.measure()
		self.add_people(5, 55)
		big = self.measure()
		self.assertTrue(all(v > 0 for v in small.values()), small)
		self.assertEqual(big, small)
		rows = self.as_user(self.mgr_user, lv.manager_queue)["rows"]
		self.assertGreaterEqual(len(rows), 30, "the manager list really holds the people the count was taken over")
		self.assertIn(first[0], [r["name"] for r in rows])
		print("OPS-28 statements, 5 people then 60:", small, big)


class ManyFiles(LevelCase):
	def test_ac42_a_second_file_after_the_managers_check_stops_the_clear_and_a_fresh_check(self):
		"""The manager opened and verified the one file; then a second is attached. The clear must be refused for
		the two-file reason: the check on the first file would otherwise still look valid."""
		self.switches(1, 1)
		name = self.raise_req(file=True)
		self.open_proof(self.mgr_user, name)
		self.as_user(self.mgr_user, lv.verify_manager_proof, name)
		self.assertTrue(self.db(name, lv.P_BY))
		self.attach(name)
		self.assertEqual(len(frappe.get_all("File", filters={"attached_to_name": name, "is_private": 1})), 2)
		with self.assertRaises(frappe.ValidationError) as cm:
			self.as_user(self.mgr_user, lv.clear, name)
		self.assertIn("more than one file", str(cm.exception))
		with self.assertRaises(frappe.ValidationError) as cm:
			self.as_user(self.mgr_user, lv.verify_manager_proof, name)
		self.assertIn("more than one file", str(cm.exception))
		self.assertFalse(self.db(name, lv.STEP))
		self.as_user(self.mgr_user, lv.decline, name, "Two files.")           # decline stays open


class Words99(LevelCase):
	def test_ac99_the_notice_line_has_its_hindi_row(self):
		import csv
		import os

		path = os.path.join(frappe.get_app_path("alvoraa_portal"), "translations", "hi.csv")
		with open(path, newline="", encoding="utf-8") as f:
			rows = {r[0]: r[1] for r in csv.reader(f) if len(r) > 1}
		self.assertTrue(rows.get("Cleared by {0} · {1}"))
