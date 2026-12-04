"""ALV-573: the flag-drift detector and its rule in the 06:30 morning check.

A flagged, unlinked punch is invisible to Frappe's marking job and counted by our day card and
pay engine, so the stored row can be wrong. The detector compares the stored row to
`punch_fix.outcome` and reports; it writes nothing.

Six employees on one day (shift 09:00-18:00, Held switch ON from the 085 fixture):

  a  two real punches, flagged, no link; stored Absent        -> Absent -> Present
  b  two real punches linked; a repeat scan flagged by ALV-337 -> same, not reported
  c  one real punch, flagged; stored Present                   -> Present -> Held
  d  two real punches, flagged; stored Held                    -> Held -> Present
  e  as `a`, but the person has left                           -> cannot judge: left
  f  as `a`, but the day was never marked                      -> cannot judge: unmarked
"""

import json
from unittest.mock import ANY, patch

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal import data_review as dr
from alvoraa_portal import flag_drift, punch_fix
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_data_review_item.alvoraa_data_review_item import item_name
from alvoraa_portal.tests import test_punch_fix_087 as base

CHECKIN = "Employee Checkin"
ATTENDANCE = "Attendance"


def setUpModule():
	base.setUpModule()


class DriftCase(base.PunchFixCase):
	def setUp(self):
		super().setUp()
		# Frappe does not roll back between tests, and these counts are for the whole company
		# and day: each test starts from the rows it builds and no others.
		self.addCleanup(frappe.db.rollback)
		h = self.h
		self.a, self.b, self.c, self.d, self.e, self.f = (
			h._employee(n) for n in ("A", "B", "C", "D", "E", "F"))
		self.stranger = h._employee("Stranger", company=h.other_company)

		self.flagged(self.a, [("09:00", "IN"), ("18:00", "OUT")])
		self.stored(self.a, "Absent", in_time=False)

		# b: the real punches are linked by the day's own row; only the repeat scan is flagged,
		# by the ALV-337 hook, exactly as in production.
		self.punches(self.b, [("09:00", "IN"), ("09:01", "IN"), ("18:00", "OUT")])
		row = self.stored(self.b, "Present")
		now = punch_fix.outcome(punch_fix.day_row(self.b, self.day))
		frappe.db.set_value(ATTENDANCE, row, {"status": now["status"], "working_hours": now["hours"],
		                                      "late_entry": now["late"], "early_exit": now["early"]})

		self.flagged(self.c, [("09:00", "IN")])
		# Our own validate hook holds an odd-count day on save, flag or no flag; the row this
		# test needs is one stored BEFORE that rule saw the punch, so it is set back by hand.
		held = self.stored(self.c, "Present")
		frappe.db.set_value(ATTENDANCE, held, "status", "Present")

		self.flagged(self.d, [("09:00", "IN"), ("18:00", "OUT")])
		held = self.stored(self.d, "Present")
		frappe.db.set_value(ATTENDANCE, held, "status", "Held")

		self.flagged(self.e, [("09:00", "IN"), ("18:00", "OUT")])
		self.stored(self.e, "Absent", in_time=False)
		frappe.db.set_value("Employee", self.e, "status", "Left")

		self.flagged(self.f, [("09:00", "IN"), ("18:00", "OUT")])

		# Another company's flagged punches: never read for this company.
		self.flagged(self.stranger, [("09:00", "IN"), ("18:00", "OUT")])

	# ── fixtures ────────────────────────────────────────────────────────
	def punches(self, employee, times):
		out = []
		for hhmm, log_type in times:
			doc = frappe.get_doc({"doctype": CHECKIN, "employee": employee, "log_type": log_type,
			                      "time": f"{self.day} {hhmm}:00"}).insert(ignore_permissions=True)
			out.append(doc.name)
		return out

	def flagged(self, employee, times):
		"""Real punches with Frappe's flag set and no link: what its handler leaves behind."""
		names = self.punches(employee, times)
		for n in names:
			frappe.db.set_value(CHECKIN, n, "skip_auto_attendance", 1)
		return names

	def stored(self, employee, status, in_time=True):
		att = self.h._attendance(employee, status=status, in_time=in_time)
		att.submit()
		return att.name

	def run_it(self):
		return flag_drift.preview(self.h.company, self.day, self.day)

	def everything(self):
		"""Every row the detector could be tempted to change, plus the audit tables."""
		return json.dumps({
			"checkin": frappe.get_all(CHECKIN, fields=["*"], order_by="name"),
			"attendance": frappe.get_all(ATTENDANCE, fields=["*"], order_by="name"),
			"comments": frappe.db.count("Comment"), "versions": frappe.db.count("Version"),
			"items": frappe.db.count(dr.DOCTYPE)}, default=str, sort_keys=True)


class TestThePreview(DriftCase):
	def test_it_reports_the_divergent_days_with_counts_in_both_directions(self):
		out = self.run_it()
		self.assertEqual(out["candidate_days"], 6)
		self.assertEqual(sorted((r["employee"], r["stored"], r["would_be"]) for r in out["differ"]),
		                 sorted([(self.a, "Absent", "Present"), (self.c, "Present", "Held"),
		                         (self.d, "Held", "Present")]))
		self.assertEqual(out["transitions"], {"Absent -> Present": 1, "Present -> Held": 1,
		                                      "Held -> Present": 1})
		self.assertEqual((out["to_held"], out["from_held"], out["people"]), (1, 1, 3))
		# a and c change status; d too. Hours-or-marks-only is the other kind (next test).
		self.assertEqual(out["status_changes"], 3)

	def test_a_day_that_differs_only_in_hours_is_not_a_status_change(self):
		g = self.h._employee("HoursOnly")
		self.flagged(g, [("09:00", "IN"), ("18:00", "OUT")])
		row = self.stored(g, "Present")
		now = punch_fix.outcome(punch_fix.day_row(g, self.day))
		frappe.db.set_value(ATTENDANCE, row, {"status": now["status"], "working_hours": now["hours"] + 2,
		                                      "late_entry": now["late"], "early_exit": now["early"]})
		out = self.run_it()
		self.assertEqual(out["transitions"].get(f"{now['status']}, hours or marks only"), 1)
		self.assertEqual((out["status_changes"], len(out["differ"])), (3, 4))

	def test_a_day_an_attendance_request_set_is_counted_apart_and_never_reported(self):
		g = self.h._employee("Requested")
		self.flagged(g, [("09:00", "IN"), ("18:00", "OUT")])
		row = self.stored(g, "Absent", in_time=False)
		frappe.db.set_value(ATTENDANCE, row, "attendance_request", "AR-NOT-REAL")
		out = self.run_it()
		self.assertEqual(out["cannot_judge"], {"left": 1, "unmarked": 1, "request": 1})
		self.assertNotIn(g, [r["employee"] for r in out["differ"]])

	def test_a_day_stored_under_another_company_is_not_judged_here(self):
		g = self.h._employee("Mover")
		self.flagged(g, [("09:00", "IN"), ("18:00", "OUT")])
		row = self.stored(g, "Absent", in_time=False)
		frappe.db.set_value(ATTENDANCE, row, "company", self.h.other_company)
		out = self.run_it()
		self.assertEqual(out["cannot_judge"], {"left": 1, "unmarked": 2})
		self.assertNotIn(g, [r["employee"] for r in out["differ"]])

	def test_a_repeat_scan_on_its_own_is_left_alone(self):
		"""The ALV-337 guard: the repeat is flagged and unlinked, yet the day is the same."""
		repeat = frappe.get_all(CHECKIN, filters={"employee": self.b, "skip_auto_attendance": 1,
		                                          "attendance": ("is", "not set")}, pluck="name")
		self.assertEqual(len(repeat), 1, "the premise: ALV-337 flagged the 09:01 scan")
		out = self.run_it()
		self.assertNotIn(self.b, [r["employee"] for r in out["differ"]])
		self.assertEqual(out["same"], 1)

	def test_days_it_cannot_judge_are_counted_and_never_reported(self):
		out = self.run_it()
		self.assertEqual(out["cannot_judge"], {"left": 1, "unmarked": 1})
		self.assertFalse({self.e, self.f} & {r["employee"] for r in out["differ"]})

	def test_another_company_is_not_read(self):
		out = self.run_it()
		self.assertNotIn(self.stranger, json.dumps(out))
		self.assertEqual(out["candidate_days"], 6)

	def test_a_set_aside_punch_is_not_a_candidate(self):
		g = self.h._employee("Aside")
		for n in self.flagged(g, [("09:00", "IN"), ("18:00", "OUT")]):
			frappe.db.set_value(CHECKIN, n, punch_fix.ASIDE, "PFS-NOT-A-REQUEST")
		self.assertEqual(self.run_it()["candidate_days"], 6)

	def test_it_writes_nothing(self):
		before = self.everything()
		self.run_it()
		self.assertEqual(before, self.everything())

	def test_a_second_run_gives_the_same_answer(self):
		first = json.dumps(self.run_it(), sort_keys=True)
		self.assertEqual(first, json.dumps(self.run_it(), sort_keys=True))

	def test_the_query_count_does_not_grow_with_the_headcount(self):
		"""NFR gate: the same number of queries however many people the company has. People with
		no flagged punch must cost nothing. (Cost does grow with the DAYS that need judging.)"""
		def queries():
			with patch.object(frappe.db, "sql", wraps=frappe.db.sql) as sql:
				self.run_it()
			return sql.call_count

		self.run_it()                      # warm the cached Shift Type, so both counts are alike
		before = queries()
		for i in range(20):
			emp = self.h._employee(f"Idle{i}")
			self.punches(emp, [("09:00", "IN"), ("18:00", "OUT")])
			self.stored(emp, "Present")
		self.run_it()                      # creating people clears Frappe's caches; warm them again
		self.assertEqual(before, queries())
		self.assertGreater(before, 0)

	def test_the_range_is_bounded(self):
		for args in ((self.day, add_days(self.day, -1)),
		             (add_days(nowdate(), -70), nowdate())):
			with self.assertRaises(frappe.ValidationError):
				flag_drift.preview(self.h.company, *args)
		with self.assertRaises(frappe.ValidationError):
			flag_drift.preview("No such company", self.day, self.day)


class TestTheMorningRule(DriftCase):
	def setUp(self):
		super().setUp()
		# The job commits and rolls back; a test must do neither.
		self.addCleanup(patch.stopall)
		patch("alvoraa_portal.subscription.has_feature", return_value=True).start()
		patch.object(frappe.db, "commit").start()
		patch.object(frappe.db, "rollback").start()
		self.told = patch.object(dr, "tell_hr_about").start()
		self.name = item_name(dr.DRIFT_RULE, self.h.company)

	def record(self):
		return frappe.db.get_value(dr.DOCTYPE, self.name, ["status", "item_type", "alvoraa_branch",
		                                                    "check_date", "affected_count",
		                                                    "people_count", "expected_count",
		                                                    "absent_count", "checked_in_count",
		                                                    "modified"], as_dict=True)

	def test_one_finding_per_company_with_counts_and_no_person(self):
		dr.run_morning_checks([self.h.company])
		rec = self.record()
		self.assertEqual((rec.status, rec.item_type, rec.alvoraa_branch, rec.check_date),
		                 ("Open", "Flag drift", None, None))
		self.assertEqual((rec.affected_count, rec.people_count, rec.expected_count), (3, 3, 1))
		self.assertEqual((rec.absent_count, rec.checked_in_count), (3, 1))
		self.told.assert_called_once()
		self.assertIn(self.name, self.told.call_args[0][0])

	def test_a_second_run_changes_nothing_and_tells_nobody_again(self):
		dr.run_morning_checks([self.h.company])
		first = (self.record(), frappe.db.count(dr.DOCTYPE, {"rule": dr.DRIFT_RULE}))
		dr.run_morning_checks([self.h.company])
		self.assertEqual(first, (self.record(), frappe.db.count(dr.DOCTYPE, {"rule": dr.DRIFT_RULE})))
		self.told.assert_called_once()

	def test_the_run_writes_no_attendance_and_no_punch(self):
		before = json.loads(self.everything())
		dr.run_morning_checks([self.h.company])
		# The detector must have RUN: run_morning_checks swallows a failure in this step, so
		# without this a dead detector would pass as "wrote nothing" (M1).
		self.assertTrue(self.record())
		after = json.loads(self.everything())
		self.assertEqual((before["checkin"], before["attendance"]), (after["checkin"], after["attendance"]))

	def test_it_clears_by_itself_when_nothing_differs_any_more(self):
		dr.run_morning_checks([self.h.company])
		for n in frappe.get_all(CHECKIN, filters={"skip_auto_attendance": 1}, pluck="name"):
			frappe.db.set_value(CHECKIN, n, "skip_auto_attendance", 0)
		dr.run_morning_checks([self.h.company])
		self.assertEqual(self.record().status, "Cleared")

	def test_the_mail_sentence_is_its_own(self):
		dr.run_morning_checks([self.h.company])
		row = frappe.get_doc(dr.DOCTYPE, self.name)
		line = dr._line(row)
		self.assertIn("differ from their flagged punches", line)
		self.assertIn("3 attendance days for 3 people", line)
		self.assertIn("3 would change status: 1 would go to Held and 1 are Held now", line)
		self.assertNotIn("missing", line)
		self.assertNotIn("leaving date", line)
		for emp in (self.a, self.c, self.d):
			self.assertNotIn(emp, line)

	def test_a_fault_in_the_check_never_stops_the_other_rules(self):
		with patch.object(flag_drift, "preview", side_effect=RuntimeError("boom")), \
		     patch.object(dr, "_log_failure") as logged, \
		     patch.object(frappe.db, "set_single_value") as stamped:
			dr.run_morning_checks([self.h.company])
		logged.assert_called_once_with(self.h.company, "flag drift", ANY)
		stamped.assert_not_called()          # "last checked" is not stamped over a failure
		self.assertFalse(self.record())
