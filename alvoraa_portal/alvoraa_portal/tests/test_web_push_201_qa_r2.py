"""Slice 201 (ALV-764), test round 2: the fix round probed from outside.

Written by the test engineer, not the build engineer. Fixtures are the same invented G066 world as the other two
files; every key is made in memory and none is printed or written.

A test marked `expectedFailure` is a DEFECT kept here so it cannot be lost: it fails on purpose today and will report
"unexpected success" when the build is fixed, and then the decorator must go.
"""

import json
import os
import unittest
from datetime import timedelta
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase

from alvoraa_portal import notices, web_push
from alvoraa_portal.tests.test_grooming_066 import COMPANY, OTHER, as_user, user
from alvoraa_portal.tests.test_grooming_066 import setUpModule, tearDownModule  # noqa: F401 (the world)
from alvoraa_portal.tests.test_web_push_201 import HOST, SUB, Base, CheckBase, address, day_at
from alvoraa_portal.tests.test_web_push_201_qa import SqlSpy

# The real counter, saved before any test class stubs it (CheckBase replaces `count_as` in setUp).
REAL_COUNT_AS = web_push.count_as


class OnDays(CheckBase):
	"""CheckBase with a way to say WHICH DAY a check runs on. The round-1 night test ran its "morning" check on the
	same pinned date as the night one, so the clock went backwards and the test passed through the clock-backwards
	branch, never through the overnight gap."""

	def run_on(self, days, h, m=0, s=0):
		with patch.object(web_push, "now_datetime", return_value=day_at(h, m, s) + timedelta(days=days)):
			return web_push.run_check()

	def arm_ravi(self, figure=1):
		"""Ravi (an office login) has a stored work figure from a check at 10:00 on day 0."""
		self.counts = {"leave_approvals": figure, "shift_requests": 0}
		self.baseline("Ravi")


# ═════════════════════════════════════════════════════════════════════════════
# D-1: the gap rule, at its edges
# ═════════════════════════════════════════════════════════════════════════════

class QaTheGapRule(OnDays):

	def test_ac56_ac151_a_rise_at_night_is_not_pushed_next_morning_across_a_real_overnight_gap(self):
		"""The round-1 test could not tell the gap rule from the clock-backwards rule (see OnDays). This one runs the
		morning check on the NEXT day, so only the gap rule can keep the push away."""
		self.arm_ravi(1)
		self.run_on(0, 20, 55)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}        # arrives at 21:05
		self.run_on(0, 21, 5)
		self.run_on(1, 3, 0)
		self.run_on(1, 7, 5)
		self.assertEqual(self.fake.calls, [], "the night's rise is not news at 07:05")
		self.counts = {"leave_approvals": 3, "shift_requests": 0}
		self.run_on(1, 7, 10)
		self.assertEqual(len(self.fake.calls), 1, "a later rise in daytime still pushes")

	def test_the_first_check_at_exactly_0700_00_after_a_night_takes_a_figure_and_pushes_nothing(self):
		self.arm_ravi(1)
		self.run_on(0, 20, 55)
		self.counts = {"leave_approvals": 5, "shift_requests": 0}
		result = self.run_on(1, 7, 0, 0)
		self.assertEqual(self.fake.calls, [])
		self.assertTrue(result["rebase"])
		self.assertEqual(json.loads(self.rows("Ravi")[0].work_counts)["leave_approvals"], 5, "the figure was taken")

	def test_a_gap_of_exactly_fifteen_minutes_is_still_one_run_and_a_rise_pushes(self):
		self.arm_ravi(1)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		result = self.run_on(0, 10, 15, 0)
		self.assertFalse(result["rebase"])
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_gap_of_fifteen_minutes_and_a_second_starts_the_figures_again(self):
		self.arm_ravi(1)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		result = self.run_on(0, 10, 15, 1)
		self.assertTrue(result["rebase"])
		self.assertEqual(self.fake.calls, [])

	def test_a_daytime_outage_of_twenty_minutes_drops_the_work_that_came_in_during_it(self):
		"""CHARACTERISATION, not a requirement. AC-151 only speaks of the first check after a night. A 20-minute stop in
		the middle of a working day (a worker restart, a deploy) swallows the rise in that window for good: the figure
		is reset to the new level and nobody is told. Rows are not affected (they have their own 10-minute rule).
		Reported as P3 with a decision for her; if she wants the work half to catch up in the day, this changes."""
		self.arm_ravi(1)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}     # came in at 10:10, nobody was checking
		self.run_on(0, 10, 20)
		self.assertEqual(self.fake.calls, [], "the rise is dropped silently")
		self.counts = {"leave_approvals": 3, "shift_requests": 0}
		self.run_on(0, 10, 25)
		self.assertEqual(len(self.fake.calls), 1, "the next rise is pushed again")

	def test_a_flushed_cache_in_the_middle_of_the_day_loses_one_work_rise_but_never_a_row(self):
		"""The marker is one cache key. Clearing Redis removes it: the next check starts the work figures again (a
		rise of work in the last five minutes is lost once) but a fresh row is still pushed, because rows are kept out
		by their own time. Nothing is ever pushed twice."""
		self.arm_ravi(1)
		frappe.cache.delete_value(web_push.LAST_CHECK)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		self.notice("Ravi", day_at(10, 3), doctype=notices.ANNOUNCEMENT, name="FLUSH")
		result = self.run_on(0, 10, 5)
		self.assertTrue(result["rebase"])
		self.assertEqual(len(self.fake.calls), 1, "the row is pushed; the work rise is not a second reason")
		self.run_on(0, 10, 10)
		self.assertEqual(len(self.fake.calls), 1, "and nothing is pushed twice")

	def test_a_clock_that_went_backwards_starts_the_figures_again(self):
		self.arm_ravi(1)
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		result = self.run_on(0, 9, 50)         # the marker says 10:00
		self.assertTrue(result["rebase"])
		self.assertEqual(self.fake.calls, [])

	def test_the_gap_rule_does_not_hide_a_new_row_pushed_after_a_night(self):
		"""A row made at 07:03 and swept at 07:05 is a row, not work: it pushes even on the first check of the day."""
		self.arm_ravi(1)
		self.run_on(0, 20, 55)
		self.notice("Ravi", day_at(7, 3) + timedelta(days=1), doctype=notices.ANNOUNCEMENT, name="MORNING")
		result = self.run_on(1, 7, 5)
		self.assertTrue(result["rebase"])
		self.assertEqual(len(self.fake.calls), 1)


# ═════════════════════════════════════════════════════════════════════════════
# D-13: the allow-list and the delete
# ═════════════════════════════════════════════════════════════════════════════

class QaTheAllowListDelete(CheckBase):

	def _news(self, people):
		self.baseline(*people)
		for first in people:
			self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="D13-" + first)

	def test_an_empty_host_list_deletes_nothing_and_sends_nothing(self):
		people = ("Rahul", "Ravi", "Sunil")
		self._news(people)
		self.cfg[web_push.HOSTS] = []
		deleted_before = frappe.db.count("Deleted Document")
		result = self.run_at(10, 5)
		self.assertEqual(len(self.rows()), 3, "an empty list is 'not set up', never 'delete every address'")
		self.assertEqual((self.fake.calls, result["halt"]), ([], "stopped"))
		self.assertEqual(frappe.db.count("Deleted Document"), deleted_before)

	def test_a_missing_host_key_deletes_nothing(self):
		self._news(("Rahul", "Ravi"))
		del self.cfg[web_push.HOSTS]
		self.run_at(10, 5)
		self.assertEqual(len(self.rows()), 2)

	def test_a_mistyped_non_empty_list_deletes_the_rows_of_everyone_who_gets_news_for_good(self):
		"""CHARACTERISATION of a hazard the spec asks for (AC-40: an off-list row is gone) and the build keeps. The
		list is a hand-typed site-config value. One wrong host, or the list typed as a plain string instead of a list,
		and every person who has news at the next check loses their subscription: a HARD delete (no Deleted Document,
		so no undo), they are never told, and they must open the portal and turn it on again. Rows of people with no
		news at that check stay until they have some. Reported as P3 with a suggested guard (skip, do not delete, when
		NO row in the run is on the list)."""
		people = ("Rahul", "Ravi", "Sunil")
		self._news(people)
		self.cfg[web_push.HOSTS] = "push.example.test"        # a string, not a list: every address now looks off-list
		deleted_before = frappe.db.count("Deleted Document")
		result = self.run_at(10, 5)
		self.assertEqual(self.rows(), [], "all three subscriptions are gone")
		self.assertEqual(result["gone"], 3)
		self.assertEqual(frappe.db.count("Deleted Document"), deleted_before, "hard delete: no copy to restore from")
		self.assertEqual(self.fake.calls, [])

	def test_one_row_on_a_dropped_host_goes_and_the_others_are_still_pushed(self):
		self._news(("Rahul", "Ravi", "Sunil"))
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "endpoint", "https://dropped.example.test/send/x",
		                    update_modified=False)
		self.run_at(10, 5)
		self.assertEqual(self.rows("Rahul"), [])
		self.assertEqual(len(self.rows("Ravi")) + len(self.rows("Sunil")), 2)
		self.assertEqual(len(self.fake.calls), 2)


# ═════════════════════════════════════════════════════════════════════════════
# D-2, harder: errors in the sender, the count, the commit; Error Log rows and the real log file
# ═════════════════════════════════════════════════════════════════════════════

class QaHardErrorProbes(CheckBase):

	MARK = "PROBEADDR7Q"
	LOGIN_IN_MESSAGE = "owes 50000 to anita.verma@g066.test"

	def setUp(self):
		super().setUp()
		self.log.stop()                          # the REAL logger, so the real log file is written
		self.log_path = frappe.get_site_path("logs", "web_push.log")
		self.log_from = os.path.getsize(self.log_path) if os.path.exists(self.log_path) else 0

	def _arm(self):
		self.baseline("Rahul", "Ravi")
		for first in ("Rahul", "Ravi"):
			frappe.db.set_value(SUB, {"user": user(first)}, "endpoint", "https://%s/send/%s-%s" % (HOST, self.MARK, first),
			                    update_modified=False)
			self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="G-" + first,
			            subject="Salary 50000 for Anita Verma")
		self.since = frappe.utils.now()

	def _everything_stored(self):
		"""Every Error Log row since the run (title, body, reference) and every new line in the real log file."""
		rows = frappe.get_all("Error Log", filters={"creation": [">=", self.since]},
		                      fields=["method", "error", "reference_doctype", "reference_name"])
		text = " ".join("%s %s %s %s" % (r.method, r.error, r.reference_doctype, r.reference_name) for r in rows)
		if os.path.exists(self.log_path):
			with open(self.log_path) as f:
				f.seek(self.log_from)
				text += " " + f.read()
		return rows, text

	def _assert_clean(self, text):
		for needle in (self.MARK, user("Rahul"), user("Ravi"), "vapid", "Salary 50000", "Anita Verma",
		               "anita.verma", "50000", self.cfg[web_push.PUBLIC_KEY], self.cfg[web_push.PRIVATE_KEY],
		               "BEGIN", "g066.test"):
			self.assertNotIn(needle, text, "stored text must not hold %r" % needle)

	def test_an_error_in_the_signing_step_stores_the_error_kind_only(self):
		self._arm()
		boom = RuntimeError("bad %s for %s" % (self.MARK, user("Rahul")))
		with patch("jwt.encode", side_effect=boom):
			result = self.run_at(10, 5)
		self.assertEqual(result["halt"], "error")
		rows, text = self._everything_stored()
		self.assertEqual(len(rows), 1)
		self.assertIn("RuntimeError", text)
		self._assert_clean(text)

	def test_an_error_in_the_per_person_count_stores_the_error_kind_only(self):
		self._arm()
		with patch.object(web_push, "count_as", side_effect=ValueError(self.LOGIN_IN_MESSAGE + self.MARK)):
			self.run_at(10, 5)
		rows, text = self._everything_stored()
		self.assertTrue(rows, "recorded")
		self.assertIn("ValueError", text)
		self._assert_clean(text)

	def test_an_error_in_the_commit_after_a_push_stores_the_error_kind_only(self):
		self._arm()
		real = frappe.db.commit
		calls = {"n": 0}

		def failing_commit(*a, **k):
			calls["n"] += 1
			if calls["n"] == 1:
				raise RuntimeError("commit failed for %s %s" % (user("Rahul"), self.MARK))
			return real(*a, **k)

		with patch.object(frappe.db, "commit", failing_commit):
			result = self.run_at(10, 5)
		self.assertEqual(result["halt"], "error")
		rows, text = self._everything_stored()
		self.assertTrue(rows)
		self._assert_clean(text)

	def test_an_error_inside_a_notice_filter_stores_the_error_kind_only(self):
		self._arm()
		with patch.object(notices, "bell_rows", side_effect=KeyError("Salary 50000 for Anita Verma")):
			self.run_at(10, 5)
		rows, text = self._everything_stored()
		self.assertTrue(rows)
		self._assert_clean(text)

	def test_the_worker_script_never_reads_the_push_data_and_has_no_address_or_login(self):
		"""The browser-side worker in field_app_pwa.py cannot write the Error Log; what can go wrong there is that it
		reads `e.data` or carries something personal. Asserted on the served text of the route itself."""
		from alvoraa_portal.field_app_pwa import _PORTAL_SERVICE_WORKER as body
		start = body.index("addEventListener('push'")
		push_handler = body[start:start + 900]
		for banned in ("e.data", "event.data", ".json(", ".text(", "fetch(", "localStorage", "g066", "@"):
			self.assertNotIn(banned, push_handler, banned)

	def test_the_job_is_not_failed_by_a_double_fault_with_variables_in_the_error_log(self):
		"""If writing the one Error Log row ALSO fails (the database is the likely reason), the error leaves the
		function and Frappe's job wrapper writes the default row, which holds every local variable of every frame in
		the chain. Here the first `log_error` fails and the second works, as it would after a brief lock wait."""
		self._arm()
		real = frappe.log_error
		calls = {"n": 0}

		def flaky(*a, **k):
			calls["n"] += 1
			if calls["n"] == 1:
				raise RuntimeError("could not write the row")
			return real(*a, **k)

		with patch("jwt.encode", side_effect=RuntimeError("forced")), patch.object(frappe, "log_error", flaky):
			try:
				self.run_at(10, 5)
				escaped = None
			except Exception as e:                  # what Frappe's execute_job would catch and log with variables
				escaped = e
				frappe.log_error(title="alvoraa_portal.web_push.run_check")      # what execute_job does, verbatim
		if escaped is not None:
			rows, text = self._everything_stored()
			self._assert_clean(text)


# ═════════════════════════════════════════════════════════════════════════════
# The engineer's admission: a person whose own data throws every time stops the run for everyone after them
# ═════════════════════════════════════════════════════════════════════════════

class QaOneBadPerson(CheckBase):

	def _news_for_three(self):
		for first in ("Deepa", "Rahul", "Ravi"):
			frappe.db.set_value("User", user(first), "user_type", "Website User")
		self.baseline("Deepa", "Rahul", "Ravi")
		for first in ("Deepa", "Rahul", "Ravi"):
			self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="BAD-" + first)

	def _pushed_people(self):
		return {frappe.db.get_value(SUB, hashlib_sha(url), "user") for url, _h in self.fake.calls}

	def test_control_with_nobody_throwing_all_three_are_pushed(self):
		self._news_for_three()
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 3)

	@unittest.expectedFailure
	def test_defect_one_person_whose_notice_filter_throws_must_not_silence_the_people_after_them(self):
		"""DEFECT D-14 (P2, reliability). `_chunk` has no per-person catch, so one person whose own data makes the
		notice filter raise ends the whole run at that person, on every run, every five minutes. Everyone sorted after
		them (here Ravi) is never pushed until the data is mended; only one Error Log row per run says so (kind only).
		Suggested fix: catch around the one person's decision, log the kind, carry on, and count it for OPS-69."""
		self._news_for_three()
		real = notices.bell_rows

		def picky(person, *a, **k):
			if person == user("Rahul"):
				raise ValueError("this one person's data is odd")
			return real(person, *a, **k)

		with patch.object(notices, "bell_rows", picky):
			self.run_at(10, 5)
			self.run_at(10, 6)       # and the next run, and the next
		pushed = {u for u in self._pushed_people()}
		self.assertIn(user("Ravi"), pushed, "Ravi is not pushed because Rahul's data throws")


def hashlib_sha(url):
	import hashlib
	return hashlib.sha256(url.encode()).hexdigest()


# ═════════════════════════════════════════════════════════════════════════════
# D-4: the "Not now" default and who can touch it
# ═════════════════════════════════════════════════════════════════════════════

class QaQuietDefault(Base):

	def setUp(self):
		super().setUp()
		self.on()

	def test_guest_cannot_read_or_set_it(self):
		before = frappe.db.count("DefaultValue", {"defkey": web_push.QUIET})
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				web_push.state(None, 1)
			with self.assertRaises(frappe.PermissionError):
				web_push.state(None, 0)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("DefaultValue", {"defkey": web_push.QUIET}), before)

	def test_it_belongs_to_the_login_that_set_it_and_no_other_login_can_set_or_clear_it(self):
		with as_user("Rahul"):
			self.assertTrue(web_push.state(None, 1)["quiet"])
		with as_user("Ravi"):
			self.assertFalse(web_push.state(None)["quiet"], "another person's Not now is not mine")
			self.assertFalse(web_push.state(None, 0)["quiet"])
		with as_user("Rahul"):
			self.assertTrue(web_push.state(None)["quiet"], "Ravi clearing his own did not touch Rahul's")
			self.assertFalse(web_push.state(None, 0)["quiet"])

	def test_the_endpoint_has_no_way_to_name_another_login(self):
		import inspect
		params = list(inspect.signature(web_push.state.__wrapped__).parameters)
		self.assertEqual(params, ["endpoint", "quiet"])

	def test_the_value_is_a_yes_or_nothing_and_junk_clears_it(self):
		with as_user("Rahul"):
			web_push.state(None, 1)
			self.assertTrue(web_push.state(None)["quiet"])
			web_push.state(None, "junk' OR 1=1 --")
			self.assertFalse(web_push.state(None)["quiet"])
		self.assertIsNone(frappe.db.get_value("DefaultValue", {"parent": user("Rahul"), "defkey": web_push.QUIET}, "defvalue"))

	def test_the_answer_for_a_person_who_may_not_turn_it_on_still_carries_no_key_and_no_name(self):
		with as_user("Om"):                      # a System Manager with no Employee record
			answer = web_push.state(address("none"), 1)
		self.assertEqual((answer["on"], answer["key"], answer["name"], answer["mine"]), (False, None, None, False))


# ═════════════════════════════════════════════════════════════════════════════
# D-10 / SEC-19: no commit while the session is another person
# ═════════════════════════════════════════════════════════════════════════════

class QaNoCommitWhileSwitched(CheckBase):

	def setUp(self):
		super().setUp()
		patcher = patch.object(web_push, "count_as", side_effect=REAL_COUNT_AS)       # the REAL counter
		patcher.start()
		self.addCleanup(patcher.stop)

	def test_every_commit_of_a_real_check_runs_as_the_original_session_user(self):
		self.baseline("Rahul", "Ravi", "Sunil")
		for first in ("Rahul", "Ravi", "Sunil"):
			self.notice(first, day_at(10, 1), doctype=notices.ANNOUNCEMENT, name="SW-" + first)
		seen = []
		real = frappe.db.commit

		def spy(*a, **k):
			seen.append(frappe.session.user)
			return real(*a, **k)

		with patch.object(frappe.db, "commit", spy):
			result = self.run_at(10, 5)
		self.assertEqual(result["pushed"], 3)
		self.assertGreaterEqual(len(seen), 4, "one commit per pushed person and one for the chunk")
		self.assertEqual(set(seen), {"Administrator"}, "no commit ran while switched to a person")
		self.assertEqual(frappe.session.user, "Administrator")

	def test_the_detector_can_fail_a_commit_made_inside_the_switched_part_is_seen(self):
		"""A control for the test above: if the counter committed while switched, the spy would see the person."""
		self.baseline("Ravi")
		seen = []
		real = frappe.db.commit

		def spy(*a, **k):
			seen.append(frappe.session.user)
			return real(*a, **k)

		def counter_that_commits(person):
			frappe.set_user(person)
			try:
				frappe.db.commit()
				return {}
			finally:
				frappe.set_user("Administrator")

		with patch.object(frappe.db, "commit", spy), patch.object(web_push, "count_as", counter_that_commits):
			self.run_at(10, 5)
		self.assertIn(user("Ravi"), seen)


# ═════════════════════════════════════════════════════════════════════════════
# D-6 / OPS-69 as written
# ═════════════════════════════════════════════════════════════════════════════

class QaOps69AsWritten(CheckBase):

	def test_the_stop_acts_after_a_chunk_so_one_run_can_still_write_a_whole_chunk_of_rows(self):
		"""OPS-69 says: after each chunk, count the rows since the run began; above about 20, stop counting. The build
		does exactly that. The consequence, measured here: with 8 people whose count fails (ERROR_STOP set to 3), ONE run writes 8 rows
		(one chunk is 200 people), because the first look is after the chunk. At 200 people that is 200 rows a run,
		about 34,000 a day on a 14-hour day. OPS-69's own cost line talked about 'tens of thousands a day': the cap
		works per chunk, not per 20. P3, a decision for her: check inside the chunk if she wants a hard 20."""
		people = ("Rahul", "Ravi", "Sunil", "Deepa", "Neha", "Ritika", "Hari", "Anil")
		self.baseline(*people)
		with patch.object(web_push, "count_as", side_effect=RuntimeError("part broke")), \
				patch.object(web_push, "ERROR_STOP", 3):
			since = frappe.utils.now()
			self.run_at(10, 5)
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since]}, pluck="name")
		self.assertEqual(len(rows), len(people), "every person's failure wrote a row in the one chunk")
		with patch.object(web_push, "count_as", side_effect=RuntimeError("part broke")), \
				patch.object(web_push, "ERROR_STOP", 3):
			since = frappe.utils.now()
			self.run_at(10, 10)
		again = frappe.get_all("Error Log", filters={"creation": [">=", since]}, pluck="name")
		self.assertEqual(len(again), len(people), "and the next run writes the same again: no memory between runs")


# ═════════════════════════════════════════════════════════════════════════════
# D-3: an office login is pushed for exactly what its Desk bell counts as unread
# ═════════════════════════════════════════════════════════════════════════════

class QaDeskBellMatch(CheckBase):

	TYPES = ("Alert", "Mention", "Assignment", "Share", "Energy Point")

	def _bell_unread(self, first):
		"""What Frappe's own Desk code says: the badge count (frappe/boot.py) and the list the bell loads
		(`get_notification_logs`), both as the signed-in person."""
		count = frappe.db.count("Notification Log", {"read": 0, "for_user": user(first)})
		with as_user(first):
			from frappe.desk.doctype.notification_log.notification_log import get_notification_logs
			listed = [r for r in get_notification_logs.__wrapped__()["notification_logs"] if not r.read] \
				if hasattr(get_notification_logs, "__wrapped__") else []
		return count, listed

	def test_every_type_and_document_the_bell_lists_unread_makes_one_push_for_an_office_login(self):
		self.baseline("Ravi")
		shapes = [(t, dt) for t in self.TYPES for dt in ("ToDo", "Attendance", "Employee", notices.ANNOUNCEMENT, "Report")]
		for n, (kind, dt) in enumerate(shapes):
			self.fake.calls.clear()
			row = self.notice("Ravi", day_at(10, 4 + 5 * (n % 10)) + timedelta(hours=n // 10), doctype=dt,
			                  name="BELL%d" % n, subject="s%d" % n)
			frappe.db.set_value("Notification Log", row, "type", kind, update_modified=False)
			count, listed = self._bell_unread("Ravi")
			when = day_at(10, 5 + 5 * (n % 10)) + timedelta(hours=n // 10)
			with patch.object(web_push, "now_datetime", return_value=when):
				web_push.run_check()
			self.assertEqual(count, 1, "Frappe's badge counts the row")
			self.assertEqual(len(self.fake.calls), 1, "push for %s on %s" % (kind, dt))
			frappe.db.set_value("Notification Log", row, "read", 1, update_modified=False)

	def test_a_row_already_read_or_for_somebody_else_makes_no_push_and_is_not_in_the_bell_count(self):
		self.baseline("Ravi", "Rahul")
		read = self.notice("Ravi", day_at(10, 3), doctype="ToDo", name="READ1")
		frappe.db.set_value("Notification Log", read, "read", 1, update_modified=False)
		self.notice("Rahul", day_at(10, 3), doctype="ToDo", name="OTHER1")       # Rahul is portal-only
		self.run_at(10, 5)
		self.assertEqual(frappe.db.count("Notification Log", {"read": 0, "for_user": user("Ravi")}), 0)
		self.assertEqual(self.fake.calls, [])

	def test_statements_for_an_office_login_with_fresh_rows_are_not_higher_than_before_the_change(self):
		"""Measured, before (the round-1 rule, put back in memory) and after, for three mixes of eight fresh rows.
		The two runs of each mix start from the same stored state and a warm cache (one throw-away run first)."""
		def old_rule(person, office, fresh):
			ours = [r for r in fresh if r.document_type in notices.NOTICE_DOCTYPES]
			others = [r for r in fresh if r.document_type not in notices.NOTICE_DOCTYPES]
			shown = notices.bell_rows(person, ours, [])[0] if ours else []
			return shown or (others if office else [])

		def measure(rule, doctypes):
			frappe.db.delete("Notification Log", {"for_user": user("Ravi")})
			frappe.db.set_value(SUB, {"user": user("Ravi")}, "last_pushed", day_at(10, 0), update_modified=False)
			for n in range(8):
				dt = doctypes[n % len(doctypes)]
				row = self.notice("Ravi", day_at(10, 1, n), doctype=dt, name="M%d" % n)
				frappe.db.set_value("Notification Log", row, "type", "Alert" if dt == notices.ANNOUNCEMENT else "Assignment",
				                    update_modified=False)
			with patch.object(web_push, "_pushable", rule), SqlSpy() as spy:
				self.run_at(10, 5)
			return len(spy.all)

		self.baseline("Ravi")
		# ToDo and Attendance are notice document types (the leaver outcome line, the held-day line), so the old rule hid a
		# Frappe assignment on them from an office login and sent NOTHING; the new rule pushes it. That run is longer by exactly the
		# cost of one push (company "last good" write, the person's commit), so it is measured but not compared.
		mixes = {"8 notices": [notices.ANNOUNCEMENT], "8 Employee rows": ["Employee"],
		         "4 notices + 4 Employee": [notices.ANNOUNCEMENT, "Employee"], "8 ToDo rows": ["ToDo"]}
		for label, doctypes in mixes.items():
			measure(old_rule, doctypes)                       # warm up
			before = measure(old_rule, doctypes)
			after = measure(web_push._pushable, doctypes)
			print("\n[measure] office login, %s: statements before=%d after=%d" % (label, before, after))
			if label != "8 ToDo rows":
				self.assertLessEqual(after, before, label)

	def test_a_portal_only_login_still_follows_the_page_filter_for_a_frappe_assignment(self):
		self.baseline("Rahul")
		row = self.notice("Rahul", day_at(10, 3), doctype="ToDo", name="PORTAL1")
		frappe.db.set_value("Notification Log", row, "type", "Assignment", update_modified=False)
		self.run_at(10, 5)
		self.assertEqual(self.fake.calls, [], "the portal page does not list it, so no push")
