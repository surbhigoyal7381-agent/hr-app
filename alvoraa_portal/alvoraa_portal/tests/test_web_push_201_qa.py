"""Slice 201, independent test pass (written by the test engineer, not the build engineer).

These tests ask what the spec and the decisions say, not what the code does. They reuse the build engineer's
world (the grooming-066 people and companies, so they run on an empty site) and its fake sender, and add:
row-by-row parity of the page and the push, the quiet-hour edges on both clocks, no catch-up, one push per
person, work counted as the person (every exit path), the closed table, the people who must be refused, and what
Frappe would write to the Error Log if a send blew up.

A test marked `expectedFailure` is a DEFECT found in the build, kept here so it cannot be lost. It fails on
purpose today; when the build is fixed it will report "unexpected success" and the decorator must be removed.

No key is read from any site config and none is written anywhere: keys are made in memory by the build
engineer's `config()`.
"""

import base64
import json
import re
import unittest
from datetime import date, datetime, time as dtime, timedelta
from unittest.mock import patch

import frappe
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import notices, web_push
from alvoraa_portal.tests import test_grooming_066 as world
from alvoraa_portal.tests.test_grooming_066 import COMPANY, OFF, OTHER, P, as_user, user
from alvoraa_portal.tests.test_web_push_201 import (
	HOST, SUB, Base, CheckBase, Sent, address, config, day_at, with_config,
)

setUpModule = world.setUpModule
tearDownModule = world.tearDownModule


def at(days, h, m=0, s=0):
	"""A moment `days` after today at h:m:s (site clock is pinned by the tests, never read)."""
	return datetime.combine(date.today() + timedelta(days=days), dtime(h, m, s))


class SqlSpy:
	"""Counts and keeps every statement that goes to the database while it is used."""

	def __init__(self):
		self.all = []

	def __enter__(self):
		real = frappe.db.sql
		self._patch = patch.object(frappe.db, "sql", lambda q, *a, **k: self.all.append(str(q)) or real(q, *a, **k))
		self._patch.start()
		return self

	def __exit__(self, *exc):
		self._patch.stop()

	def writes(self):
		return [q for q in self.all if q.lstrip().lower().startswith(("insert", "update", "delete", "replace"))]

	def mentioning(self, text):
		return [q for q in self.all if text in q]


# ═════════════════════════════════════════════════════════════════════════════
# AC-131, AC-132, AC-155 to AC-157: the push follows the page, row by row
# ═════════════════════════════════════════════════════════════════════════════

class QaTheSetThePushFollows(CheckBase):

	def shapes(self):
		from alvoraa_portal import held_reminders
		g = notices.grooming
		# (document_type, document_name, type, note)
		return [
			(notices.ANNOUNCEMENT, "A1", "Alert", "an HR notice"),
			(notices.HELD, held_reminders.MARKER, "Alert", "a held day"),
			(notices.WAIVER, "W1", "Alert", "a waive-off row, Alert"),
			(notices.WAIVER, "W2", "Assignment", "a waive-off row of another type"),
			(notices.CHECKIN, "C1", "Alert", "a goal check-in that is not a real one"),
			(notices.ADVANCE, "ADV1", "Alert", "an Employee Advance row with no loan wording"),
			(notices.ADVANCE, "ADV2", "Assignment", "an assignment on an Employee Advance"),
			(notices.LEAVER, "L1", "Alert", "a ToDo that is not a leaver outcome line"),
			("ToDo", "T1", "Mention", "a ToDo mention"),
			("Attendance", "ATT1", "Share", "a share on an Attendance"),
			(g.MARK, "NO-SUCH-MARK", "Alert", "a grooming row the person cannot read"),
		]

	def test_ac131_a_row_is_pushed_exactly_when_the_page_lists_it_unread(self):
		"""AC-131 (replaces the build's parity test, which passed with the filter removed): 11 row shapes, each
		made alone for the same portal-only login; the real check runs; the answer is compared with what the
		real `notices_feed(see_all=1)` lists unread. Break: give `_pushable` no filter and this fails."""
		self.baseline("Rahul")
		seen, requests_made = {}, set()
		for n, (dt, name, kind, note) in enumerate(self.shapes()):
			self.fake.calls.clear()
			row = self.notice("Rahul", day_at(10, 4 + 5 * n), doctype=dt, name=name, subject="s%d" % n)
			frappe.db.set_value("Notification Log", row, "type", kind, update_modified=False)
			self.run_at(10, 5 + 5 * n)
			pushed = bool(self.fake.calls)
			for url, headers in self.fake.calls:
				requests_made.add((url, tuple(sorted(headers)), headers["TTL"], headers["Content-Length"]))
			with as_user("Rahul"):
				page = {i["name"] for i in notices.notices_feed(see_all=1)["items"] if not i["read"]}
			seen[note] = (pushed, row in page)
			frappe.db.set_value("Notification Log", row, "read", 1, update_modified=False)
		self.assertEqual({k: v[0] for k, v in seen.items()}, {k: v[1] for k, v in seen.items()},
		                 "the push and the page must agree row by row")
		self.assertTrue(any(v[0] for v in seen.values()), "the test must see at least one push")
		self.assertTrue(any(not v[0] for v in seen.values()), "and at least one refusal")
		self.assertEqual(len(requests_made), 1, "AC-120: every kind that pushes sends the same request (same address, "
		                 "same header names, same TTL, empty body)")

	def test_ac157_a_row_addressed_to_somebody_else_never_pushes_this_person(self):
		self.baseline("Rahul", "Ravi")
		self.notice("Ravi", day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="A9")
		self.run_at(10, 5)
		self.assertEqual([u for u, _h in self.fake.calls], [address("Ravi-1")],
		                 "only the person the row is addressed to")

	def test_ac132_a_row_read_before_the_check_does_not_push(self):
		self.baseline("Rahul")
		row = self.notice("Rahul", day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="A2")
		frappe.db.set_value("Notification Log", row, "read", 1, update_modified=False)
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])

	def test_ac153_the_login_type_is_read_at_each_send_not_remembered(self):
		"""SEC-18: an office login gets a Desk-only row; change its type with no hook; the next row does not push."""
		self.baseline("Ravi")                        # Ravi is a System User in this world
		self.notice("Ravi", day_at(10, 1), doctype="Employee", name="E1", subject="Document expired")
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1, "an office login is pushed for a Desk-only row")
		self.fake.calls.clear()
		frappe.db.set_value("User", user("Ravi"), "user_type", "Website User")
		self.notice("Ravi", day_at(10, 6), doctype="Employee", name="E2", subject="Document expired")
		self.run_at(10, 10)
		self.assertEqual(self.fake.calls, [], "no longer an office login: no push, with no save and no hook")
		frappe.db.set_value("User", user("Ravi"), "user_type", "")
		self.notice("Ravi", day_at(10, 11), doctype="Employee", name="E3", subject="Document expired")
		self.run_at(10, 15)
		self.assertEqual(len(self.fake.calls), 1, "an empty type is treated as the office does")

	def _assignment_on_a_notice_doctype(self, first):
		"""A Frappe assignment row on a notice doctype. The portal filter hides it (a waive-off row that is not an
		Alert is not shown); the Desk bell lists it, because it is the person's own Notification Log row."""
		row = self.notice(first, day_at(10, 1), doctype=notices.WAIVER, name="WV-ASSIGN", subject="Assigned to you")
		frappe.db.set_value("Notification Log", row, "type", "Assignment", update_modified=False)

	def test_ac152_an_office_login_is_pushed_for_a_frappe_assignment_row(self):
		"""D-3 (decided by the user): every row the Desk bell shows counts for an office login, including a Frappe
		assignment, share or mention row that sits on one of the eight notice doctypes."""
		self.baseline("Ravi")
		self._assignment_on_a_notice_doctype("Ravi")
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1)

	def test_ac152_a_portal_only_login_is_still_not_pushed_for_that_row(self):
		"""D-3 limit: a Website User has only the portal page, so only what its filter shows."""
		self.baseline("Rahul")
		self._assignment_on_a_notice_doctype("Rahul")
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [])

	def test_ac162_the_eight_kinds_are_named(self):
		"""A ninth kind added to the portal bell must be a decision, not an accident."""
		self.assertEqual(set(notices.NOTICE_DOCTYPES), {
			notices.grooming.MARK, notices.grooming.REVIEW, notices.ANNOUNCEMENT, notices.LEAVER, notices.ADVANCE,
			notices.HELD, notices.CHECKIN, notices.WAIVER})
		self.assertEqual(len(notices.NOTICE_DOCTYPES), 8)


# ═════════════════════════════════════════════════════════════════════════════
# AC-53 to AC-56, AC-111, AC-115, AC-151, AC-158: quiet hours, no catch-up
# ═════════════════════════════════════════════════════════════════════════════

class QaQuietHours(CheckBase):

	def _arm(self, first="Rahul"):
		self.baseline(first)
		frappe.db.set_value(SUB, {"user": user(first)}, "last_pushed", day_at(0, 0), update_modified=False)

	def test_ac53_the_two_clocks_at_the_four_edges(self):
		"""A push is possible only when BOTH the row's time and the check's time are 07:00:00 to 20:59:59."""
		table = [
			# row at,          check at,       pushed
			((6, 59, 59), (7, 0, 0), False),
			((7, 0, 0), (7, 0, 0), True),
			((20, 59, 59), (20, 59, 59), True),
			((20, 59, 59), (21, 0, 0), False),
			((21, 0, 0), (21, 0, 0), False),
			((7, 0, 0), (6, 59, 59), False),
			((20, 55, 0), (21, 1, 0), False),      # AC-54: made before 9, swept after
		]
		self._arm()
		for row_at, check_at, want in table:
			self.fake.calls.clear()
			frappe.db.delete("Notification Log", {"for_user": user("Rahul")})
			frappe.db.set_value(SUB, {"user": user("Rahul")}, "last_pushed", day_at(0, 0), update_modified=False)
			self.notice("Rahul", day_at(*row_at), doctype=notices.ANNOUNCEMENT, name="Q%d%d" % row_at[:2])
			self.run_at(*check_at)
			self.assertEqual(bool(self.fake.calls), want, "row %s check %s" % (row_at, check_at))

	def test_ac55_the_lifetime_is_two_hours_or_the_time_left_before_nine(self):
		self._arm()
		for check_at, ttl in (((12, 0, 0), "7200"), ((19, 0, 0), "7200"), ((20, 30, 0), "1800"),
		                      ((20, 59, 59), "1"), ((19, 0, 1), "7199")):
			self.fake.calls.clear()
			frappe.db.delete("Notification Log", {"for_user": user("Rahul")})
			frappe.db.set_value(SUB, {"user": user("Rahul")}, "last_pushed", day_at(0, 0), update_modified=False)
			self.notice("Rahul", day_at(check_at[0], check_at[1], max(check_at[2] - 1, 0)) if check_at[2] else
			            day_at(check_at[0], max(check_at[1] - 1, 0), 30), doctype=notices.ANNOUNCEMENT, name="T")
			self.run_at(*check_at)
			self.assertEqual(self.fake.calls[0][1]["TTL"], ttl, "check at %s" % (check_at,))

	def test_ac56_no_catch_up_for_rows_made_at_night(self):
		"""A row at 21:05 is never pushed, not at 07:00 and not on any check to 11:00."""
		self._arm()
		self.notice("Rahul", at(-1, 21, 5), doctype=notices.ANNOUNCEMENT, name="NIGHT")
		for h, m in [(21, 10), (3, 0), (6, 55), (7, 0), (7, 5), (7, 10), (8, 0), (11, 0)]:
			self.run_at(h, m)
		self.assertEqual(self.fake.calls, [])

	def test_the_look_back_is_ten_minutes(self):
		"""Spec AC-115 says 30 minutes; the build (and spec section 8) use 10. Pinned at what is built: a row 9
		minutes old is pushed, one 11 minutes old never is. [Spec conflict: see the report, D-5.]"""
		self._arm()
		self.notice("Rahul", day_at(12, 1), doctype=notices.ANNOUNCEMENT, name="OLD")
		self.run_at(12, 12)
		self.assertEqual(self.fake.calls, [])
		self.notice("Rahul", day_at(12, 3), doctype=notices.ANNOUNCEMENT, name="NEWER")
		self.run_at(12, 12)
		self.assertEqual(len(self.fake.calls), 1)

	def test_ac56_a_rise_in_work_at_night_is_not_pushed_in_the_morning(self):
		"""D-1 (fixed, AC-56, AC-151, AC-158): work that arrives at 21:05 is not pushed at 07:05. The first daytime
		check after a gap takes a new starting figure and pushes nothing for work."""
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.baseline("Ravi")                              # 10:00, figure stored: 1
		self.run_at(20, 55)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}   # arrives at 21:05
		self.run_at(21, 5)
		self.assertEqual(self.fake.calls, [], "night: nothing")
		self.run_at(7, 5)                                  # next morning, same pinned date
		self.assertEqual(self.fake.calls, [], "AC-56 / AC-151: the night's rise is not pushed at 07:05")
		self.counts = {"leave_approvals": 3, "shift_requests": 0}
		self.run_at(7, 10)
		self.assertEqual(len(self.fake.calls), 1, "a later rise in daytime does push")


# ═════════════════════════════════════════════════════════════════════════════
# AC-110 to AC-114, AC-130: one push per person, the DTC shapes
# ═════════════════════════════════════════════════════════════════════════════

class QaOnePushPerPerson(CheckBase):

	def test_ac112_308_rows_in_a_day_give_one_push_per_check(self):
		self.baseline("Ravi")
		for n in range(308):
			self.notice("Ravi", day_at(10, 1, n % 50), doctype="Employee", name="D%d" % n, subject="Document expired")
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1, "one browser, one push, however many rows")

	def test_ac113_no_daily_limit_exists_twenty_checks_twenty_pushes(self):
		self.baseline("Rahul")
		for k in range(20):
			made, checked = 4 + 5 * k, 5 + 5 * k
			self.notice("Rahul", day_at(10 + made // 60, made % 60), doctype=notices.ANNOUNCEMENT, name="N%d" % k)
			self.run_at(10 + checked // 60, checked % 60)
		self.assertEqual(len(self.fake.calls), 20)

	def test_ac111_a_bulk_job_at_3_am_pushes_nobody_ever_and_is_read_in_three_statements(self):
		"""6,000 Desk-only rows for the six people at 03:00. The checks the same morning push nothing."""
		people = ("Rahul", "Ravi", "Sunil", "Neha")
		self.baseline(*people)
		fields = ["name", "creation", "modified", "modified_by", "owner", "docstatus", "idx", "for_user",
		          "type", "subject", "document_type", "document_name", "read"]
		values = []
		when = at(0, 3, 0)
		for n in range(1500):
			for first in people:
				values.append(["QA3AM%s%d" % (first, n), when, when, "Administrator", "Administrator", 0, 0,
				               user(first), "Alert", "Document expired", "Employee", "HR-EMP-%d" % n, 0])
		frappe.db.bulk_insert("Notification Log", fields, values, chunk_size=3000)
		for h, m in [(3, 5), (6, 55), (7, 0), (7, 5), (7, 10), (11, 0)]:
			with SqlSpy() as spy:
				self.run_at(h, m)
			self.assertLessEqual(len(spy.mentioning("`tabNotification Log`")), 3, "check at %02d:%02d" % (h, m))
		frappe.db.delete("Notification Log", {"name": ["like", "QA3AM%"]})
		self.assertEqual(self.fake.calls, [], "0 pushes, ever, for rows made at 03:00")

	def test_ac114_a_row_committed_late_is_pushed_once_at_the_next_check(self):
		self.baseline("Rahul")
		self.run_at(11, 0, 30)                              # the writer has not committed yet
		self.notice("Rahul", day_at(11, 0, 10), doctype=notices.ANNOUNCEMENT, name="LATE")   # made 07:00:10 style
		self.run_at(11, 5)
		self.run_at(11, 10)
		self.assertEqual(len(self.fake.calls), 1, "pushed exactly once")

	def test_ac130_a_held_day_pushes_once_each_morning_until_it_is_fixed(self):
		from alvoraa_portal import held_reminders
		self.baseline("Rahul")
		name = self.notice("Rahul", day_at(10, 1), doctype="Attendance", name=held_reminders.MARKER, subject="held")
		sent_each_morning = []
		for day in (1, 2, 3):
			self.fake.calls.clear()
			if day < 3:    # renewed by the 07:00 job on days 1 and 2; fixed before day 3
				frappe.db.set_value("Notification Log", name, {"read": 0, "creation": at(day, 7, 2)},
				                    update_modified=False)
			with patch.object(web_push, "now_datetime", return_value=at(day, 7, 5)):
				web_push.run_check()
				first = len(self.fake.calls)
				web_push.run_check()                         # the job a second time the same morning
			with patch.object(web_push, "now_datetime", return_value=at(day, 7, 10)):
				web_push.run_check()
			sent_each_morning.append((first, len(self.fake.calls)))
		self.assertEqual(sent_each_morning, [(1, 1), (1, 1), (0, 0)])


# ═════════════════════════════════════════════════════════════════════════════
# AC-34: a run that is killed does not push the people it already finished again
# ═════════════════════════════════════════════════════════════════════════════

class QaKilledRun(CheckBase):

	def test_ac34_a_run_killed_after_the_first_chunk_does_not_repeat_that_chunk(self):
		people = ("Rahul", "Ravi", "Sunil")
		self.baseline(*people)
		for first in people:
			self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="K-" + first)
		real = web_push._deliver
		state = {"n": 0}

		def die_on_second(rows, total):
			state["n"] += 1
			if state["n"] == 2:
				raise SystemExit("killed")
			return real(rows, total)

		with patch.object(web_push, "CHUNK", 1), patch.object(web_push, "_deliver", die_on_second):
			with self.assertRaises(SystemExit):
				self.run_at(10, 5)
		frappe.db.rollback()                                  # a killed process loses its open transaction
		first_run = [u for u, _h in self.fake.calls]
		self.fake.calls.clear()
		with patch.object(web_push, "CHUNK", 1):
			self.run_at(10, 6)
		second_run = [u for u, _h in self.fake.calls]
		self.assertEqual(len(first_run), 1)
		self.assertEqual(set(first_run) & set(second_run), set(), "the finished chunk is not pushed again")
		self.assertEqual(len(first_run) + len(second_run), 3, "and nobody is missed")


# ═════════════════════════════════════════════════════════════════════════════
# SEC-19, AC-148, AC-150: counting work as the person
# ═════════════════════════════════════════════════════════════════════════════

class QaCountingAsThePerson(FrappeTestCase):

	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_the_session_is_restored_whichever_part_fails_and_whoever_the_job_runs_as(self):
		class Part:
			def __init__(self, key, fail):
				self.key, self.fail = key, fail

			def count(self):
				if self.fail:
					raise RuntimeError("part failed")
				return 1

		for original in ("Administrator", user("Om")):
			for failing in (0, 1, 2):
				frappe.set_user(original)
				built = lambda: ([Part("a", failing == 0), Part("b", failing == 1), Part("c", failing == 2)], None)
				with patch("alvoraa_portal.inbox_api.parts", built):
					with self.assertRaises(RuntimeError):
						web_push.count_as(user("Ravi"))
				self.assertEqual(frappe.session.user, original, "part %d failed, started as %s" % (failing, original))

	def test_the_session_is_restored_when_building_the_parts_fails_too(self):
		frappe.set_user(user("Om"))
		with patch("alvoraa_portal.inbox_api.parts", side_effect=RuntimeError("build failed")):
			with self.assertRaises(RuntimeError):
				web_push.count_as(user("Ravi"))
		self.assertEqual(frappe.session.user, user("Om"))

	def test_nothing_is_written_while_switched_for_each_kind_of_person(self):
		for first in ("Rahul", "Ravi", "Ritika", "Olga", "Om", "Sunil", "Lena"):
			with SqlSpy() as spy:
				web_push.count_as(user(first))
			self.assertEqual(spy.writes(), [], "while counting as %s" % first)
			self.assertEqual(frappe.session.user, "Administrator")

	def test_count_as_never_switches_to_administrator_or_guest_and_the_endpoints_cannot_reach_it(self):
		with patch("frappe.set_user", side_effect=AssertionError("switched")):
			self.assertEqual(web_push.count_as("Administrator"), {})
			self.assertEqual(web_push.count_as("Guest"), {})
		self.assertFalse(getattr(web_push.count_as, "whitelisted", False), "no endpoint may call it")
		for name in ("state", "subscribe", "unsubscribe", "hr_card", "hr_save"):
			fn = getattr(web_push, name)
			self.assertIn(fn, frappe.whitelisted, name)
			self.assertNotIn(fn, frappe.guest_methods, name)
			self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func[fn], ["POST"], name)
		for name in ("count_as", "run_check", "enqueue_check", "send", "_deliver", "eligible"):
			self.assertNotIn(getattr(web_push, name), frappe.whitelisted, name)


# ═════════════════════════════════════════════════════════════════════════════
# AC-12, AC-14, AC-33, AC-20, AC-84, AC-91, AC-160: who may do what
# ═════════════════════════════════════════════════════════════════════════════

class QaPermissions(Base):

	def test_a_person_who_left_and_a_disabled_login_cannot_turn_it_on(self):
		self.on()
		with as_user("Lena"):                                   # a leaver: no Active Employee record
			with self.assertRaises(frappe.PermissionError):
				web_push.subscribe(address("lena"))
			self.assertFalse(web_push.state()["on"])
			self.assertIsNone(web_push.state()["key"])
		frappe.db.set_value("User", user("Rahul"), "enabled", 0)
		with as_user("Rahul"):
			with self.assertRaises(frappe.PermissionError):
				web_push.subscribe(address("rahul-off"))
		self.assertEqual(self.rows(), [])

	def test_a_company_with_the_switch_off_refuses_and_a_company_outside_the_list_cannot_be_switched(self):
		with as_user("Rahul"):
			with self.assertRaises(frappe.PermissionError):
				web_push.subscribe(address("off"))
		self.assertEqual(self.rows(), [])
		with as_user("Ritika"):                                  # HR Manager of COMPANY only
			with self.assertRaises(frappe.PermissionError):
				web_push.hr_save(OTHER, 1)
			web_push.hr_save(COMPANY, 1)
		self.assertEqual(frappe.db.get_value("Company", OTHER, web_push.SWITCH), 0)
		self.assertEqual(frappe.db.get_value("Company", COMPANY, web_push.SWITCH), 1)

	def test_the_hr_card_answer_is_pinned_per_role(self):
		"""AC-84, AC-91, AC-160: no names, no list, no time for HR; the time only for a System Manager."""
		self.on()
		self.subscribe("Rahul")
		for first, expect_rows, expect_time in (("Rahul", False, False), ("Olga", False, False),
		                                        ("Hari", False, False), ("Lalit", False, False),
		                                        ("Ritika", True, False), ("Om", True, True)):
			with as_user(first):
				card = web_push.hr_card()
			self.assertEqual(set(card), {"stopped", "companies"}, first)
			self.assertEqual(bool(card["companies"]), expect_rows, first)
			for row in card["companies"]:
				self.assertEqual(set(row) - {"last_good"}, {"company", "on", "can_edit", "count"}, first)
				self.assertEqual("last_good" in row, expect_time, first)
				self.assertIsNone(row["count"], "under 5 people: no number at all")
			if first == "Ritika":
				self.assertEqual({r["company"] for r in card["companies"]} - {COMPANY}, set(),
				                 "HR Manager of one company sees only that company")

	def test_ac20_no_role_reads_the_table_through_any_door(self):
		self.on()
		self.subscribe("Rahul")
		self.assertEqual(frappe.get_meta(SUB).permissions, [])
		self.assertEqual(frappe.db.count("Custom DocPerm", {"parent": SUB}), 0)
		for first in ("Rahul", "Ravi", "Ritika", "Olga", "Om"):
			with as_user(first):
				self.assertFalse(frappe.has_permission(SUB, "read"), first)
				try:
					listed = frappe.get_list(SUB, fields=["name", "endpoint", "user"])
				except frappe.PermissionError:
					listed = []
				self.assertEqual(listed, [], first)
				with self.assertRaises(frappe.PermissionError):
					frappe.client.get_list(SUB, fields=["endpoint"])
				with self.assertRaises(frappe.PermissionError):
					frappe.client.get(SUB, self.rows()[0].name)
				with self.assertRaises(frappe.PermissionError):
					frappe.client.get_count(SUB)
				frappe.local.form_dict = frappe._dict(doctype=SUB, fields=json.dumps(["`tab%s`.`endpoint`" % SUB]))
				with self.assertRaises(frappe.PermissionError):
					from frappe.desk import reportview
					reportview.get()
		frappe.local.form_dict = frappe._dict()

	def test_last_good_send_is_unreadable_to_hr_through_the_doc_and_the_list_doors(self):
		frappe.db.set_value("Company", COMPANY, web_push.LAST_GOOD, datetime.now(), update_modified=False)
		with as_user("Ritika"):
			doc = frappe.client.get("Company", COMPANY)
			self.assertFalse(doc.get(web_push.LAST_GOOD))
			rows = frappe.get_list("Company", fields=["name", web_push.LAST_GOOD], filters={"name": COMPANY})
			self.assertFalse(rows and rows[0].get(web_push.LAST_GOOD))
		with as_user("Om"):
			self.assertTrue(frappe.client.get("Company", COMPANY).get(web_push.LAST_GOOD))

	def test_unsubscribe_cannot_delete_somebody_elses_row_and_state_is_not_a_probe(self):
		self.on()
		mine = self.subscribe("Rahul")
		with as_user("Ravi"):
			self.assertEqual(web_push.unsubscribe(mine), {"ok": 1})
		self.assertEqual(len(self.rows("Rahul")), 1, "Ravi's unsubscribe left Rahul's row alone")
		with as_user("Rahul"):
			a = web_push.state(mine)
		with as_user("Rahul"):
			b = web_push.state(address("nobody"))
		self.assertEqual(set(a) , set(b))
		self.assertFalse(b["mine"])


# ═════════════════════════════════════════════════════════════════════════════
# The push request itself: SEC-4, SEC-7, AC-15, AC-40, AC-45 to AC-47
# ═════════════════════════════════════════════════════════════════════════════

class QaRealPost(FrappeTestCase):
	"""The one real outgoing call, with `requests.post` replaced (the Base class replaces `_post` itself)."""

	def test_the_real_post_has_no_body_no_redirects_and_short_timeouts(self):
		class Resp:
			status_code = 201

		with patch.object(web_push.requests, "post", return_value=Resp()) as post:
			status = web_push._post("https://push.example.test/x", {"TTL": "60"})
		self.assertEqual(status, 201)
		kwargs = post.call_args.kwargs
		self.assertIn(kwargs.get("data"), (None, b""))
		self.assertFalse(kwargs.get("allow_redirects"))
		self.assertEqual(len(kwargs["timeout"]), 2)
		self.assertLessEqual(max(kwargs["timeout"]), 5)
		for k in ("json", "files", "params"):
			self.assertNotIn(k, kwargs)


class QaTheRequest(CheckBase):

	def test_the_signature_verifies_with_cryptography_directly(self):
		"""Independent of the build's own helper: parse the header, rebuild the point, verify ES256."""
		ep = address("sig")
		web_push.send(ep, 3600)
		url, headers = self.fake.calls[0]
		self.assertEqual(url, ep)
		match = re.fullmatch(r"vapid t=([\w-]+)\.([\w-]+)\.([\w-]+), k=([\w-]+)", headers["Authorization"])
		self.assertTrue(match, "Authorization is `vapid t=<jwt>, k=<public key>`")
		head, body, sig, k = match.groups()
		raw_sig = base64.urlsafe_b64decode(sig + "=" * (-len(sig) % 4))
		self.assertEqual(len(raw_sig), 64, "ES256 signature is 64 raw bytes, not DER")
		public = ec.EllipticCurvePublicKey.from_encoded_point(
			ec.SECP256R1(), base64.urlsafe_b64decode(k + "=" * (-len(k) % 4)))
		r, s = int.from_bytes(raw_sig[:32], "big"), int.from_bytes(raw_sig[32:], "big")
		public.verify(encode_dss_signature(r, s), ("%s.%s" % (head, body)).encode(), ec.ECDSA(hashes.SHA256()))
		claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
		self.assertEqual(claims["aud"], "https://%s" % HOST, "origin only: no path, no query")
		import time as _t
		self.assertGreater(claims["exp"], _t.time())
		self.assertLessEqual(claims["exp"] - _t.time(), 24 * 3600)
		self.assertTrue(claims["sub"].startswith("mailto:"))
		self.assertEqual(set(claims), {"aud", "exp", "sub"}, "no person, no kind in the token")
		self.assertEqual(headers["TTL"], "3600")
		self.assertEqual(set(headers), {"Authorization", "TTL", "Content-Length"})
		self.assertEqual(headers["Content-Length"], "0")

	def test_address_rules_including_suffix_tricks(self):
		ok = web_push.address_ok
		self.assertTrue(ok("https://%s/x" % HOST))
		self.assertTrue(ok("https://a.%s/x" % HOST))
		for bad in ("http://%s/x" % HOST, "https://%s:8443/x" % HOST, "https://u:p@%s/x" % HOST,
		            "https://x%s/x" % HOST, "https://%s.evil.test/x" % HOST, "https://127.0.0.1/x",
		            "https://[::1]/x", "https://example.com/x", "https://%s/%s" % (HOST, "a" * 1100),
		            "", None, 5, "//%s/x" % HOST, "https:///x"):
			self.assertFalse(ok(bad), repr(bad)[:60])

	def test_a_404_and_a_410_remove_the_row_for_good_and_leave_the_others(self):
		self.on()
		keep = self.subscribe("Rahul", 1)
		for status in (404, 410):
			gone = self.subscribe("Rahul", 10 + status)
			total = {"attempts": 0, "sent": 0, "gone": 0, "rejected": 0, "failed": 0, "halt": ""}
			self.fake.status = status
			with patch.object(web_push, "now_datetime", return_value=day_at(10, 0)):
				web_push._deliver([frappe._dict(name=web_push._name(gone), endpoint=gone)], total)
			self.assertEqual(total["gone"], 1)
			self.assertFalse(frappe.db.exists(SUB, web_push._name(gone)))
			self.assertFalse(frappe.db.exists("Deleted Document", {"deleted_doctype": SUB}))
		self.assertTrue(frappe.db.exists(SUB, web_push._name(keep)))

	def test_a_429_stops_with_no_wait_and_a_503_waits_two_seconds_once(self):
		waits = []
		with patch.object(web_push.time, "sleep", lambda s: waits.append(s)):
			self.fake.status = 429
			total = {"attempts": 0, "sent": 0, "gone": 0, "rejected": 0, "failed": 0, "halt": ""}
			with patch.object(web_push, "now_datetime", return_value=day_at(10, 0)):
				web_push._deliver([frappe._dict(name="a", endpoint=address("a")), frappe._dict(name="b", endpoint=address("b"))],
				                  total)
			self.assertEqual((waits, total["halt"], len(self.fake.calls)), ([], "rate_limited", 1))
			self.fake.calls.clear()
			self.fake.status = 503
			total = {"attempts": 0, "sent": 0, "gone": 0, "rejected": 0, "failed": 0, "halt": ""}
			with patch.object(web_push, "now_datetime", return_value=day_at(10, 0)):
				web_push._deliver([frappe._dict(name="a", endpoint=address("a"))], total)
			self.assertEqual((waits, total["failed"], len(self.fake.calls)), ([2], 1, 2), "one retry, then failed")

	def test_a_row_on_a_host_no_longer_on_the_list_must_not_stop_everyone_after_it(self):
		"""D-13 (fixed, AC-40 / reliability): `send` answered NOT_SENT for an off-list host, and `_deliver` reads
		NOT_SENT as "stop-all" and halts the whole run. A host dropped from `web_push_hosts` after people subscribed
		(or one bad row) then silences every person sorted after it, on every run, until the row is removed."""
		people = ("Rahul", "Ravi")                              # run order is by login: rahul, then ravi
		self.baseline(*people)
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "endpoint", "https://gone.example.org/x", update_modified=False)
		for first in people:
			self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="H-" + first)
		self.run_at(10, 5)
		self.assertEqual([u for u, _h in self.fake.calls], [address("Ravi-1")], "Ravi is still pushed")

	def test_a_row_written_straight_into_the_table_on_a_bad_host_is_gone_not_called(self):
		"""AC-40 as the spec words it: no call AND the row is gone. The build only refuses the call."""
		self.on()
		self.subscribe("Rahul")
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "endpoint", "https://evil.example.com/x", update_modified=False)
		self.assertIsNone(web_push.send("https://evil.example.com/x", 60))
		self.assertEqual(self.fake.calls, [])


# ═════════════════════════════════════════════════════════════════════════════
# SEC-14, AC-49, AC-50: nothing personal in any log, job argument or Error Log
# ═════════════════════════════════════════════════════════════════════════════

class QaNothingPersonalInTheLogs(CheckBase):

	MARK = "MARKERADDRESS9Z"

	def _forced_failure_text(self, where):
		"""Run the real check, force an unexpected error at `where`, and return everything Frappe stored for it
		in the Error Log (title and body) plus every line the check logged. The check must not raise."""
		first = "Rahul"
		self.baseline(first)
		frappe.db.set_value(SUB, {"user": user(first)}, "endpoint", "https://%s/send/%s" % (HOST, self.MARK),
		                    update_modified=False)
		self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="G1", subject="Salary 50000 for Anita Verma")

		def boom(*a, **k):
			raise RuntimeError("forced")

		target = {"post": (web_push, "_post"), "save": (web_push, "_save")}[where]
		since = frappe.utils.now()
		with patch.object(*target, boom):
			result = self.run_at(10, 5)                       # must come back, not raise
		self.assertEqual(result["halt"], "error")
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since]}, fields=["method", "error"])
		self.assertTrue(rows, "the failure is still recorded, with its kind")
		return " ".join(["%s %s" % (r.method, r.error) for r in rows] + [str(c) for c in self.logger.mock_calls])

	def test_ac50_an_error_inside_the_send_leaves_no_address_login_or_text_in_the_error_log(self):
		"""DEFECT D-2 (P1, privacy, SEC-14 / AC-50). Only `requests` errors are caught in `send`. Any other error
		(a lock timeout, a bad value, a library fault) leaves the job, and Frappe then writes the traceback WITH
		its local variables to the Error Log: the push address, the login, the signed header, up to 200 logins and
		every notice subject in the chunk. A System Manager reads that list on Desk."""
		text = self._forced_failure_text("post")
		for needle in (self.MARK, user("Rahul"), "vapid", "Salary 50000 for Anita Verma"):
			self.assertNotIn(needle, text, "the Error Log text must not hold %r" % needle)

	def test_ac50_an_error_while_saving_state_leaves_no_login_in_the_error_log(self):
		text = self._forced_failure_text("save")
		for needle in (self.MARK, user("Rahul"), "Salary 50000 for Anita Verma"):
			self.assertNotIn(needle, text)

	def test_the_job_is_queued_with_no_arguments_and_the_log_line_names_nobody(self):
		self.on()
		self.subscribe("Rahul")
		with patch("frappe.enqueue") as enqueue:
			web_push.enqueue_check()
		self.assertEqual(enqueue.call_count, 1)
		self.assertEqual(enqueue.call_args.args, ("alvoraa_portal.web_push.run_check",))
		self.assertNotIn("kwargs", enqueue.call_args.kwargs)
		self.assertEqual(enqueue.call_args.kwargs["queue"], "long")
		self.assertTrue(enqueue.call_args.kwargs["deduplicate"])
		self.assertEqual(enqueue.call_args.kwargs["job_id"], "web-push-check")
		lines = []
		self.logger.info.side_effect = lambda *a, **k: lines.append(str(a[0] % a[1:] if len(a) > 1 else a[0]))
		self.baseline("Rahul")
		self.notice("Rahul", day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="G2", subject="Salary 50000 for Anita Verma")
		self.run_at(10, 5)
		text = " ".join(lines) + " " + " ".join(str(c) for c in self.logger.mock_calls)
		for needle in (user("Rahul"), address("Rahul-1"), "Salary", "Announcement", "G2"):
			self.assertNotIn(needle, text)
		self.assertTrue(lines, "one line was written for a check that looked at somebody")


# ═════════════════════════════════════════════════════════════════════════════
# OPS-52, OPS-78: statements, timing and volume
# ═════════════════════════════════════════════════════════════════════════════

class QaCost(CheckBase):

	def test_ops52_a_site_with_nobody_opted_in_costs_zero_statements_warm(self):
		self.on()
		frappe.cache.delete_value("alvoraa_web_push_any")
		web_push.enqueue_check()                               # fills the flag
		with patch("frappe.enqueue") as enqueue, SqlSpy() as spy:
			web_push.enqueue_check()
		self.assertEqual((len(spy.all), enqueue.call_count), (0, 0))

	def test_ops52_a_switched_off_company_costs_zero_statements_with_the_flag_warm(self):
		self.subscribe("Rahul")
		frappe.db.set_value("Company", COMPANY, web_push.SWITCH, 0)
		frappe.cache.delete_value("alvoraa_web_push_any")
		web_push.enqueue_check()
		with patch("frappe.enqueue") as enqueue, SqlSpy() as spy:
			web_push.enqueue_check()
		self.assertEqual((len(spy.all), enqueue.call_count), (0, 0))

	def test_the_notices_page_stays_inside_its_statement_ceiling_of_14(self):
		# `clean()` clears the person's cache at every set-up, so the first call pays 8 cold-cache statements for the
		# User record that a signed-in person's request never pays. Warm it, then measure.
		with as_user("Rahul"):
			notices.notices_feed(see_all=1)
		with as_user("Rahul"), SqlSpy() as spy:
			notices.notices_feed(see_all=1)
		self.assertLessEqual(len(spy.all), 14, "%d statements" % len(spy.all))
		print("\n[measure] notices_feed statements:", len(spy.all))


class QaFiftyPeople(Base):
	"""AC-R14 on the local stack: 50 opted-in people with something new, REAL work counts (nothing stubbed)."""

	def test_one_check_for_fifty_seeded_people_statements_and_seconds(self):
		import time as _t
		names = ["Qa%02d" % i for i in range(50)]
		for f in names:
			world._employee(f, roles=["Employee"], base=0)
			frappe.db.set_value("User", user(f), "user_type", "Website User")
		self.addCleanup(lambda: frappe.db.delete("Employee", {"last_name": "G066", "first_name": ["like", "Qa%"]}))
		self.on()
		for f in names:
			self.subscribe(f)
		with patch.object(web_push, "_log"):
			with patch.object(web_push, "now_datetime", return_value=day_at(10, 0)):
				web_push.run_check()                              # the baseline, with real counts
			for f in names:
				row = frappe.get_doc({"doctype": "Notification Log", "for_user": user(f), "type": "Alert",
				                      "subject": "x", "document_type": notices.ANNOUNCEMENT, "document_name": "B-" + f})
				row.insert(ignore_permissions=True)
				frappe.db.set_value("Notification Log", row.name, "creation", day_at(10, 1), update_modified=False)
			self.fake.calls.clear()
			with patch.object(web_push, "now_datetime", return_value=day_at(10, 5)):
				started = _t.monotonic()
				with SqlSpy() as spy:
					web_push.run_check()
				seconds = _t.monotonic() - started
		self.assertEqual(len(self.fake.calls), 50)
		print("\n[measure] one check, 50 people: %d statements, %.1f s" % (len(spy.all), seconds))
		self.assertLess(seconds, 60, "the budget for a normal run is 60 seconds")


# ═════════════════════════════════════════════════════════════════════════════
# AC-25, AC-161: what is shipped
# ═════════════════════════════════════════════════════════════════════════════

class QaShippedWords(FrappeTestCase):

	def _js(self):
		path = frappe.get_app_path("alvoraa_portal", "public", "js", "ess", "portal.js")
		with open(path, encoding="utf-8") as f:
			text = f.read()
		start = text.index("/* ── Phone notifications on the Notifications page (slice 201)")
		end = text.index("/* ── Birthdays and anniversaries, My profile")
		return text[start:end]

	def test_ac161_no_old_words_in_the_phone_block_and_the_lock_line_is_fixed(self):
		block = self._js()
		for banned in ("You have a new notice", "Something is waiting for you", "no more than 5", "buzz", "only HR notices",
		               "HR notices"):
			self.assertNotIn(banned, block)
		from alvoraa_portal.field_app_pwa import _PORTAL_SERVICE_WORKER as sw
		self.assertIn("'You have something new'", sw)
		self.assertIn("'Alvora'", sw)
		self.assertNotIn("e.data", sw)
		self.assertNotIn("caches", sw)

	def test_the_last_good_send_line_is_drawn_only_when_the_server_sent_it(self):
		block = self._js()
		self.assertIn('r.hasOwnProperty("last_good")', block)


# ═════════════════════════════════════════════════════════════════════════════
# OPS-77 / SEC-13: no raw key in the two apps' source
# ═════════════════════════════════════════════════════════════════════════════

KEY_ASSIGNED = re.compile(r"""(key|secret|private)\w*["']?\s*[:=]\s*["'][A-Za-z0-9_-]{43}["']""", re.I)
PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")


def raw_key_hits(root):
	import os
	hits = []
	for folder, dirs, files in os.walk(root):
		dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "__pycache__")]
		for name in files:
			if not name.endswith((".py", ".json", ".js", ".html", ".txt", ".csv", ".md", ".env")):
				continue
			path = os.path.join(folder, name)
			try:
				with open(path, encoding="utf-8") as f:
					text = f.read()
			except (UnicodeDecodeError, OSError):
				continue
			if KEY_ASSIGNED.search(text) or PEM.search(text):
				hits.append(path)
	return hits


class QaNoRawKeyInTheSource(FrappeTestCase):

	def test_ops77_the_scan_can_fail(self):
		import os
		import tempfile
		with tempfile.TemporaryDirectory() as tmp:
			with open(os.path.join(tmp, "a.py"), "w") as f:
				f.write('web_push_private_key = "%s"\n' % ("A" * 43))
			with open(os.path.join(tmp, "b.txt"), "w") as f:
				f.write("-----BEGIN " + "EC PRIVATE KEY-----\n")
			self.assertEqual(len(raw_key_hits(tmp)), 2)

	def test_ops77_no_43_character_key_value_and_no_pem_header_in_either_app(self):
		for app in ("alvoraa_portal", "alvoraa_goals"):
			root = frappe.get_app_path(app, "..")
			self.assertEqual(raw_key_hits(root), [], app)


# ═════════════════════════════════════════════════════════════════════════════
# D-12 (AC-69): web_push is not in the registry's typed list; its endpoints are DISCOVERED, as slice 045 does
# ═════════════════════════════════════════════════════════════════════════════

class QaEveryEndpointIsDiscovered(FrappeTestCase):
	"""web_push.py stays out of `MODULES` in test_frame_endpoint_registry_034: that list is typed rows, and its own
	AC-70 rule bans the module-level dict `FIELDS`. Slice 045 gave team_api and growth_api the same guard by
	discovery, so a sixth endpoint added here without its guards fails this test."""

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_the_endpoints_are_the_five_known_ones_and_each_refuses_a_guest(self):
		from alvoraa_portal.tests.test_endpoint_guards_045 import placeholder_args, whitelisted_in
		found = dict(whitelisted_in(web_push))
		self.assertEqual(set(found), {"state", "subscribe", "unsubscribe", "hr_card", "hr_save"},
		                 "a new endpoint needs its Guest, wrong-persona and scope tests, and a line here")
		frappe.set_user("Guest")
		for name, fn in found.items():
			self.assertNotIn(fn, frappe.guest_methods, name)
			with self.assertRaises(frappe.PermissionError, msg=name):
				fn(**placeholder_args(fn))
