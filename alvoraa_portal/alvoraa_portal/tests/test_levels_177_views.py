"""Slice 177, part two: what each person is shown, and what it costs to show it.

The words come from one server function each (`words`, `trail`, `record_lines`, `route_words`); the
manager's list, HR's two groups, the bell and the notice line are read here as the person they are for.
"""

from unittest import mock

import frappe
from frappe.utils import add_days, getdate, nowdate

from alvoraa_portal import attendance_correction as ac
from alvoraa_portal import attendance_levels as lv
from alvoraa_portal import inbox_api, register_notice
from alvoraa_portal.tests.test_levels_177 import (
	HRONLY,
	ONLY,
	REQUEST,
	THEN,
	LevelCase,
	setUpModule,
)


def count_queries(fn):
	"""How many SQL statements `fn` ran, after one warm-up call (as test_held_team_086 does it)."""
	fn()
	real, n = frappe.db.sql, [0]

	def counting(*a, **kw):
		n[0] += 1
		return real(*a, **kw)

	with mock.patch.object(frappe.db, "sql", counting):
		out = fn()
	return n[0], out


class ViewCase(LevelCase):
	def bell(self, user):
		"""The bell, built the way a request builds it: signed in as that person (`_may_review` reads the session)."""
		def build():
			part = inbox_api._part_attendance_fixes(inbox_api._Who(user))[0]
			return part.count(), [r["name"] for r in part.rows(limit=None)]
		return self.as_user(user, build)


class Words(ViewCase):
	def doc(self, name):
		return frappe.get_doc(REQUEST, name).as_dict()

	def test_the_employee_reads_the_prototype_words_in_each_state(self):
		name = self.raise_req()
		said = lv.words(self.doc(name))
		self.assertEqual((said["pill"], said["kind"]), ("With your manager, then HR", "wait"))
		self.assertTrue(said["line"].endswith("clears it first. Then HR decides."))
		self.as_user(self.mgr_user, lv.clear, name)
		said = lv.words(self.doc(name))
		self.assertEqual(said["pill"], "With HR")
		self.assertIn("Your manager cleared it on", said["line"])
		self.decide(name, 1, by=self.hr)
		said = lv.words(self.doc(name))
		self.assertEqual(said["pill"], "Approved")
		self.assertIn("HR approved it on", said["line"])

	def test_manager_only_pill_and_decline_words(self):
		name = self.raise_req(ONLY.lower().replace(" ", "_"))
		self.assertEqual(lv.words(self.doc(name))["pill"], "With your manager")
		self.as_user(self.mgr_user, lv.decline, name, "You were on the early shift.")
		said = lv.words(self.doc(name))
		self.assertEqual((said["pill"], said["kind"], said["reason"]), ("Not approved by your manager", "no", True))
		self.assertIn("You were on the early shift.", said["line"])

	def test_then_hr_decline_word_and_unstamped_and_hr_only_have_no_words(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "No")
		self.assertEqual(lv.words(self.doc(name))["pill"], "Not cleared by your manager")
		self.assertIsNone(lv.words(self.doc(self.raise_req("hr_only"))))
		self.assertIsNone(lv.words(self.doc(self.raise_req("unchanged"))))

	def test_no_manager_and_a_silent_manager_say_so(self):
		name = self.raise_req()
		self.make_old(name)
		self.assertIn("has not acted in 2 working days", lv.words(self.doc(name))["line"])
		frappe.db.set_value("Employee", self.emp, "reports_to", None)
		self.assertEqual(lv.words(self.doc(name))["line"], "No manager is set for you, so this goes straight to HR.")

	def test_the_shape_an_employee_receives_has_no_stored_step_fields(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		shaped = ac._shape(self.doc(name))
		self.assertEqual(shaped["says"], "With HR")
		for k in (*lv.FIELDS[2:], "modified"):
			self.assertNotIn(k, shaped)


class Record(ViewCase):
	def labels(self, name):
		return [l[0] for l in ac._shape(frappe.get_doc(REQUEST, name).as_dict())["record"]]

	def test_a_decided_request_reads_in_the_prototype_order_and_has_no_proof_line_for_the_employee(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		self.decide(name, 1, by=self.hr)
		self.assertEqual(self.labels(name), ["Raised by", "Rule when it was raised", "Manager step", "HR step", "Result"])
		rec = dict(ac._shape(frappe.get_doc(REQUEST, name).as_dict())["record"])
		self.assertEqual(rec["Rule when it was raised"], "Manager, then HR")
		self.assertTrue(rec["Manager step"].startswith("Cleared by "))
		self.assertEqual(rec["Result"], "Approved. Day corrected.")

	def test_a_manager_decline_ends_at_the_manager(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Machine logged you out.")
		rec = dict(ac._shape(frappe.get_doc(REQUEST, name).as_dict())["record"])
		self.assertIn("Reason: “Machine logged you out.”", rec["Manager step"])
		self.assertEqual(rec["HR step"], "Not needed. A manager’s decline is final.")
		self.assertEqual(rec["Result"], "Not approved.")

	def test_a_request_from_before_the_release_says_not_recorded_and_has_no_manager_line(self):
		name = self.raise_req("unchanged")
		self.decide(name, 1, by=self.hr)
		rec = ac._shape(frappe.get_doc(REQUEST, name).as_dict())["record"]
		self.assertEqual(dict(rec)["Rule when it was raised"], "Not recorded")
		self.assertNotIn("Manager step", [l[0] for l in rec])

	def test_a_skip_and_a_silent_manager_are_worded(self):
		skip = self.raise_req()
		self.as_user(self.hr, lambda: frappe.get_doc(REQUEST, skip).submit())
		self.assertIn("Skipped. HR approved it from the Desk", dict(ac._shape(frappe.get_doc(REQUEST, skip).as_dict())["record"])["Manager step"])
		quiet = self.raise_req()
		self.make_old(quiet)
		self.decide(quiet, 1, by=self.hr)
		self.assertIn("did not act in 2 working days", dict(ac._shape(frappe.get_doc(REQUEST, quiet).as_dict())["record"])["Manager step"])

	def test_the_record_does_not_move_when_reports_to_or_the_rule_changes_later(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.clear, name)
		self.decide(name, 1, by=self.hr)
		before = ac._shape(frappe.get_doc(REQUEST, name).as_dict())["record"]
		frappe.db.set_value("Employee", self.emp, "reports_to", self.col)
		self.rule("hr_only")
		frappe.db.set_default(lv.WAIT_KEY, "7")
		self.assertEqual(ac._shape(frappe.get_doc(REQUEST, name).as_dict())["record"], before)


class Route(ViewCase):
	def test_the_form_names_the_manager_or_keeps_todays_words(self):
		self.rule("unchanged")
		self.assertIsNone(lv.route_words(self.emp))
		self.rule("hr_only")
		self.assertIsNone(lv.route_words(self.emp))
		self.rule("manager_then_hr")
		said = lv.route_words(self.emp)
		self.assertTrue(said["button"].startswith("Send to "))
		self.assertNotEqual(said["button"], "Send to HR")
		self.assertIn("clears it first, then HR decides", said["say"])
		self.rule("manager_only")
		self.assertIn("says yes.", lv.route_words(self.emp)["say"])
		self.assertIn("clears it first", lv.route_words(self.emp, punch_fix=True)["say"])

	def test_no_manager_sends_to_hr(self):
		self.rule("manager_then_hr")
		frappe.db.set_value("Employee", self.emp, "reports_to", None)
		said = lv.route_words(self.emp)
		self.assertEqual((said["button"], said["sent"]), ("Send to HR", "Sent. It is with HR."))
		self.assertIn("No manager is set for you", said["say"])

	def test_the_month_carries_the_route_for_the_employee_only(self):
		self.rule("manager_then_hr")
		own = self.as_user(self.emp_user, ac.month)
		self.assertIsNotNone(own["route"])
		other = self.as_user(self.hr, ac.month, employee=self.emp)
		self.assertIsNone(other["route"])


class Lists(ViewCase):
	def test_the_manager_list_scope_and_modes(self):
		name = self.raise_req()
		rows = self.as_user(self.mgr_user, lv.manager_queue)
		self.assertIn((name, "clear"), [(r["name"], r["mode"]) for r in rows["rows"]])
		self.assertEqual(self.as_user(self.col_user, lv.manager_queue)["rows"], [])
		self.assertEqual(self.as_user(self.hr, lv.manager_queue)["rows"], [])
		self.as_user(self.mgr_user, lv.clear, name)
		self.assertNotIn(name, [r["name"] for r in self.as_user(self.mgr_user, lv.manager_queue)["rows"]])

	def test_a_manager_own_request_is_in_the_quiet_group_and_not_in_the_number(self):
		self.rule("manager_then_hr")
		day = self.ord_day_for(self.mgr)
		frappe.set_user(self.mgr_user)
		try:
			doc = frappe.get_doc({"doctype": REQUEST, "employee": self.mgr, "from_date": day, "to_date": day,
			                      "reason": "Work From Home", "explanation": "x",
			                      "alvoraa_review_status": "Waiting"}).insert()
		finally:
			frappe.set_user("Administrator")
		out = self.as_user(self.mgr_user, lv.manager_queue)
		self.assertNotIn(doc.name, [r["name"] for r in out["rows"]])
		self.assertIn(doc.name, [q["name"] for q in out["quiet"]])
		mine = next(q for q in out["quiet"] if q["name"] == doc.name)
		self.assertEqual(mine["employee_name"], frappe.db.get_value("Employee", self.mgr, "employee_name"))

	def ord_day_for(self, employee):
		day = add_days(self.day, -50)
		att = frappe.get_doc({"doctype": "Attendance", "employee": employee, "company": self.h.company,
		                      "attendance_date": day, "status": "Absent", "shift": self.h_shift()})
		att.insert(ignore_permissions=True)
		att.submit()
		return day

	def h_shift(self):
		from alvoraa_portal.tests import test_held_day_085 as hd

		return hd.SHIFT

	def test_hr_sees_what_is_still_with_managers_and_what_a_manager_declined(self):
		waiting = self.raise_req()
		declined = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, declined, "Not on site.")
		# The two groups show the oldest 20 each (the agreed cap). A site that earlier runs left stamped drafts on
		# (a used test_site: 141 were seen) would push this test's two rows past the cap for the wrong reason, so
		# set every other draft aside for this test. The test's transaction is rolled back, which puts them back.
		frappe.db.delete(REQUEST, {"docstatus": 0, "name": ["not in", [waiting, declined]]})
		out = self.as_user(self.hr, lv.hr_groups)
		self.assertEqual(out["wait_days"], 2)
		self.assertIn(waiting, [r["name"] for r in out["with_managers"]["rows"]])
		self.assertNotIn(declined, [r["name"] for r in out["with_managers"]["rows"]])
		mine = next(r for r in out["with_managers"]["rows"] if r["name"] == waiting)
		self.assertEqual(mine["manager"], frappe.db.get_value("Employee", self.mgr, "employee_name"))
		self.assertIn(declined, [r["name"] for r in out["declined"]["rows"]])
		self.assertNotIn(waiting, [r["name"] for r in out["declined"]["rows"]])
		self.assertEqual([r["note"] for r in out["declined"]["rows"] if r["name"] == declined], ["Not on site."])
		# no per-manager figure anywhere (AC-81)
		self.assertEqual(set(out["with_managers"]), {"count", "rows"})
		for denied in (self.emp_user, self.mgr_user, self.col_user):
			got = self.as_user(denied, lv.hr_groups)
			self.assertEqual((got["with_managers"]["count"], got["declined"]["count"]), (0, 0))

	def test_a_decline_older_than_14_days_leaves_hr_group(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "No")
		old = f"{add_days(nowdate(), -15)} 10:00:00"
		frappe.db.set_value(REQUEST, name, lv.STEP_ON, old, update_modified=False)
		self.assertNotIn(name, [r["name"] for r in self.as_user(self.hr, lv.hr_groups)["declined"]["rows"]])

	def test_the_bell_counts_the_managers_rows_and_nobody_elses(self):
		name = self.raise_req()
		first, names = self.bell(self.mgr_user)
		self.assertIn(name, names)
		for other in (self.col_user, self.emp_user):
			self.assertNotIn(name, self.bell(other)[1])
		self.as_user(self.mgr_user, lv.clear, name)
		after, names = self.bell(self.mgr_user)
		self.assertEqual(after, first - 1)
		self.assertNotIn(name, names)

	def test_hr_queue_hides_a_request_still_with_the_manager_and_shows_the_trail_when_cleared(self):
		name = self.raise_req()
		# The HR list shows the oldest 50; a site with older drafts left by other test files would hide this row
		# for the wrong reason, so ask for the whole list.
		self.assertNotIn(name, [r["name"] for r in self.as_user(self.hr, ac.to_review, limit=100000)])
		self.as_user(self.mgr_user, lv.clear, name)
		row = next(r for r in self.as_user(self.hr, ac.to_review, limit=100000) if r["name"] == name)
		self.assertEqual(row["trail"]["kind"], "ok")
		self.assertTrue(row["trail"]["text"].startswith("Cleared by "))
		for k in (*lv.FIELDS[2:], "modified", "with_manager"):
			self.assertNotIn(k, row)

	def test_a_colleague_or_other_manager_gets_nothing_of_the_decline_reason(self):
		name = self.raise_req()
		self.as_user(self.mgr_user, lv.decline, name, "Private reason text")
		for user in (self.col_user, self.hr):
			blob = repr(self.as_user(user, lv.manager_queue))
			self.assertNotIn("Private reason text", blob)
		self.assertNotIn(name, [r["name"] for r in self.as_user(self.col_user, ac.my_requests)])


class Notice(ViewCase):
	def test_the_sheet_line_prints_only_for_a_row_that_carries_a_clear(self):
		base = frappe._dict(name="X", from_date=nowdate(), owner="Administrator", employee=self.emp,
		                    alvoraa_missing_time="09:30:00", creation=f"{nowdate()} 09:00:00", explanation="x")
		plain = register_notice.sheet_rows(base, self.emp_user)
		self.assertNotIn("cleared_by", plain)
		cleared = frappe._dict(base, **{lv.STEP: "Cleared", lv.STEP_BY: self.mgr_user, lv.STEP_ON: f"{nowdate()} 11:00:00"})
		row = register_notice.sheet_rows(cleared, self.emp_user)
		self.assertEqual(row["cleared_by"], frappe.db.get_value("User", self.mgr_user, "full_name") or self.mgr_user)
		self.assertEqual(row["cleared_on"], str(getdate(nowdate())))
		for k in ("filed_role", "filed_by", "filed_on", "why", "what", "day", "counts", "blocks_pay"):
			self.assertEqual(row[k], plain[k])
		self.assertEqual(set(row) - set(plain), {"cleared_by", "cleared_on"})

	def test_the_fingerprint_does_not_read_the_clear(self):
		from alvoraa_portal import punch_fix

		for f in lv.FIELDS:
			self.assertNotIn(f, punch_fix.CONFIRMED_CONTENT)


class Cost(ViewCase):
	"""AC-85: the count of statements does not grow with the number of requests."""

	def raise_many(self, n):
		for _ in range(n):
			self.raise_req()

	def test_the_manager_list_and_hr_groups_and_hr_queue_do_not_grow_with_the_rows(self):
		self.raise_many(3)
		small = {
			"manager": count_queries(lambda: self.as_user(self.mgr_user, lv.manager_queue))[0],
			"groups": count_queries(lambda: self.as_user(self.hr, lv.hr_groups))[0],
			"queue": count_queries(lambda: self.as_user(self.hr, ac.to_review))[0],
			"bell": count_queries(lambda: self.bell(self.mgr_user))[0],
		}
		self.raise_many(12)
		big = {
			"manager": count_queries(lambda: self.as_user(self.mgr_user, lv.manager_queue))[0],
			"groups": count_queries(lambda: self.as_user(self.hr, lv.hr_groups))[0],
			"queue": count_queries(lambda: self.as_user(self.hr, ac.to_review))[0],
			"bell": count_queries(lambda: self.bell(self.mgr_user))[0],
		}
		self.assertTrue(all(v > 0 for v in small.values()), small)    # the counter really counts
		self.assertEqual(big, small)
		print("OPS-28 queries, 3 rows then 15 rows:", small, big)


class Boundary(ViewCase):
	def test_the_batch_boundary_equals_the_single_row_walk(self):
		from alvoraa_portal.call_cache import close_cache, open_cache

		names = [self.raise_req() for _ in range(4)]
		for i, n in enumerate(names):
			self.make_old(n, 3 + i * 4)
		rows = [frappe.get_doc(REQUEST, n).as_dict() for n in names]
		single = [lv.may_act_from(r) for r in rows]
		open_cache()
		try:
			lv.preload(rows)
			batch = [lv.may_act_from(r) for r in rows]
		finally:
			close_cache()
		self.assertEqual(batch, single)
