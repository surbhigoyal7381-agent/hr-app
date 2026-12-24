"""Slice 201 (ALV-764), fix round 4 (23 Dec 2026, the user's seven decisions).

What each test pins:
  decision 2   the work figures live in the cache only: never a column, a row, a log line or an Error Log row
  decision 5   work is dropped only across the night, never after a daytime stop
  decision 4   the look-back is 30 minutes, and nobody is pushed twice for the same row
  decision 3   F1 the endpoint failure is a log line with the error type only, written at production's log level
               F2 a skip counts toward the stop only when a push already left; F3 the stop reason is kept
Every key is made in memory; every person is invented (G066).
"""

import logging
import os
from datetime import timedelta
from unittest.mock import patch

import frappe

from alvoraa_portal import notices, web_push
from alvoraa_portal.tests import test_grooming_066 as world
from alvoraa_portal.tests.test_grooming_066 import as_user, user
from alvoraa_portal.tests.test_grooming_066 import setUpModule, tearDownModule  # noqa: F401 (the world)
from alvoraa_portal.tests.test_web_push_201 import SUB, Base, CheckBase, address, day_at


class TestTheFiguresLiveInTheCacheOnly(CheckBase):
	"""Decision 2 (security M2, PRIV-3)."""

	FIGURE = 7771

	def test_the_figures_are_in_the_cache_with_a_life_that_ends_at_quiet_hours_and_nowhere_else(self):
		self.counts = {"leave_approvals": self.FIGURE, "shift_requests": 0}
		self.baseline("Ravi")
		self.assertEqual(self.kept("Ravi")["counts"], self.counts)
		self.assertNotIn("work_counts", frappe.db.get_table_columns(SUB), "no column in the table")
		with open(frappe.get_app_path("alvoraa_portal", "alvoraa_portal", "doctype", "alvoraa_push_subscription",
		                              "alvoraa_push_subscription.json")) as f:
			self.assertNotIn("work_counts", f.read(), "and none in the DocType file, so a migrate cannot bring it back")
		whole = str(frappe.db.sql("select * from `tabAlvoraa Push Subscription`", as_dict=True))
		self.assertNotIn(str(self.FIGURE), whole, "no figure in any row")
		self.assertNotIn("leave_approvals", whole)
		for at, seconds in (((10, 0), 11 * 3600), ((20, 59, 30), 30), ((7, 0), 14 * 3600)):
			web_push._remember(user("Ravi"), self.counts, day_at(*at))
			ttl = frappe.cache.ttl(frappe.cache.make_key(web_push.COUNTS, user=user("Ravi")))
			self.assertTrue(0 < ttl <= seconds, "kept until 21:00 and no longer: ttl %s for a check at %s" % (ttl, at))
			self.assertLessEqual(ttl, 24 * 3600, "and never longer than a day")

	def test_a_check_writes_no_figure_to_the_log_file_or_the_error_log(self):
		"""Run with the REAL logger (CheckBase replaces it), then read the file and the Error Log rows."""
		self.log.stop()
		path = frappe.get_site_path("logs", "web_push.log")
		start = os.path.getsize(path) if os.path.exists(path) else 0
		since = frappe.utils.now()
		self.counts = {"leave_approvals": self.FIGURE, "shift_requests": 0}
		self.baseline("Ravi")
		self.counts = {"leave_approvals": self.FIGURE + 1, "shift_requests": 0}
		self.notice("Ravi", day_at(10, 1))
		self.run_at(10, 5)
		self.assertEqual(len(self.fake.calls), 1, "control: the check really ran and pushed")
		text = ""
		if os.path.exists(path):
			with open(path) as f:
				f.seek(start)
				text = f.read()
		self.assertIn("web_push check", text, "control: the check wrote its one line")
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since]}, fields=["method", "error", "metadata"])
		for needle in (str(self.FIGURE), "leave_approvals", "shift_requests"):
			self.assertNotIn(needle, text)
			self.assertNotIn(needle, str(rows))


class TestWorkIsDroppedOnlyAcrossTheNight(CheckBase):
	"""Decision 5 (D-17). The gap tests of the older files are rewritten in test_web_push_201_qa_r2."""

	def test_a_baseline_from_another_day_is_no_baseline(self):
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.baseline("Ravi")
		self.assertIsNotNone(web_push._baseline(user("Ravi"), day_at(10, 30)))
		self.assertIsNone(web_push._baseline(user("Ravi"), day_at(10, 30) + timedelta(days=1)), "next day")
		self.assertIsNone(web_push._baseline(user("Ravi"), day_at(9, 59)), "the clock went back")
		frappe.cache.delete_value(web_push.COUNTS, user=user("Ravi"))
		self.assertIsNone(web_push._baseline(user("Ravi"), day_at(10, 30)), "a flushed cache")

	def test_the_first_check_of_the_day_pushes_nothing_for_work_and_the_next_rise_does(self):
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.baseline("Ravi")
		self.counts = {"leave_approvals": 4, "shift_requests": 0}          # came in overnight
		with patch.object(web_push, "now_datetime", return_value=day_at(7, 5) + timedelta(days=1)):
			web_push.run_check()
		self.assertEqual(self.fake.calls, [], "night work is not news at 07:05")
		self.counts = {"leave_approvals": 5, "shift_requests": 0}
		with patch.object(web_push, "now_datetime", return_value=day_at(7, 10) + timedelta(days=1)):
			web_push.run_check()
		self.assertEqual(len(self.fake.calls), 1)


class TestTheLookBack(CheckBase):
	"""Decision 4 (review M1, AC-115)."""

	def test_it_is_thirty_minutes(self):
		self.assertEqual(web_push.LOOK_BACK_MINUTES, 30)

	def test_nobody_is_pushed_twice_for_the_same_row_across_checks_inside_the_thirty_minutes(self):
		self.baseline("Rahul", "Ravi")
		for first in ("Rahul", "Ravi"):
			self.notice(first, day_at(10, 2), name="TWICE-" + first)
		for minute in (5, 10, 15, 20, 25, 30, 34):                      # the row stays inside the 30 minutes until 10:32
			self.run_at(10, minute)
		self.assertEqual(len(self.fake.calls), 2, "one push each, however many checks saw the row")

	def test_a_row_made_in_the_night_never_pushes_at_seven_even_though_it_is_inside_the_thirty_minutes(self):
		self.baseline("Rahul")
		frappe.db.set_value(SUB, {"user": user("Rahul")}, "last_pushed", day_at(6, 0), update_modified=False)
		self.notice("Rahul", day_at(6, 45), name="N1")
		self.notice("Rahul", day_at(6, 59, 59), name="N2")
		self.run_at(7, 0)
		self.run_at(7, 5)
		self.assertEqual(self.fake.calls, [])
		self.notice("Rahul", day_at(7, 0), name="N3")
		self.run_at(7, 5)
		self.assertEqual(len(self.fake.calls), 1, "control: a row made at 07:00 does push")


class TestEndpointFailureLog(Base):
	"""F1: the line is really written at production's log level (ERROR, no log_level set)."""

	def test_the_real_file_gets_one_line_with_the_error_type_and_nothing_else(self):
		class EndpointBoom201(Exception):
			pass

		self.on()
		addr = address("Rahul-1")
		path = frappe.get_site_path("logs", "web_push.log")
		start = os.path.getsize(path) if os.path.exists(path) else 0
		old_level, old_loggers = frappe.log_level, dict(frappe.loggers)
		frappe.log_level, frappe.loggers = logging.ERROR, {}        # a site that sets no log level: Frappe's own ERROR
		# Emptying Frappe's list makes it build the logger again, and Frappe adds a file handler each time it builds one.
		# Python keeps the logger itself, so an earlier test in the same run that wrote to this log leaves its handler
		# on it and the line is written twice (CI, 24 Dec 2026). A fresh server process starts with none: so do we.
		for name, old in list(logging.Logger.manager.loggerDict.items()):
			if name.startswith("web_push-") and isinstance(old, logging.Logger):
				for handler in list(old.handlers):
					old.removeHandler(handler)
					handler.close()
		self.addCleanup(lambda: (setattr(frappe, "log_level", old_level), frappe.loggers.update(old_loggers)))
		since = frappe.utils.now()
		with as_user("Rahul"), patch.object(web_push, "_name", side_effect=EndpointBoom201("db said no " + addr)):
			frappe.form_dict["endpoint"] = addr
			with self.assertRaises(frappe.PermissionError):
				web_push.subscribe(addr)
		frappe.form_dict.pop("endpoint", None)
		with open(path) as f:
			f.seek(start)
			text = f.read()
		lines = [ln for ln in text.splitlines() if "an endpoint failed" in ln]
		self.assertEqual(len(lines), 1, text)
		self.assertTrue(lines[0].endswith("web_push: an endpoint failed: EndpointBoom201"), lines[0])
		for needle in (addr, user("Rahul"), "db said no", "Rahul"):
			self.assertNotIn(needle, text)
		self.assertEqual(frappe.get_all("Error Log", filters={"creation": [">=", since]}, pluck="name"), [])


class TestSkipsAndTheStop(CheckBase):
	"""F2 and F3, the review's cases (a), (b) and (c). Fifty-odd real logins, made once: the test world only has a
	handful, and the point is that EVERY good person is reached on EVERY run."""

	GOOD = 56

	def _people(self, bad):
		names = ["Qa%02d" % i for i in range(bad + self.GOOD)]
		for f in names:
			world._employee(f, roles=["Employee"], base=0)
			frappe.db.set_value("User", user(f), "user_type", "Website User")
		self.addCleanup(lambda: frappe.db.delete("Employee", {"last_name": "G066", "first_name": ["like", "Qa%"]}))
		self.on()
		self.at(10, 0)
		for f in names:
			self.subscribe(f)
		web_push.run_check()
		ordered = sorted(user(f) for f in names)
		for f in names:
			row = frappe.get_doc({"doctype": "Notification Log", "for_user": user(f), "type": "Alert",
			                      "subject": "x", "document_type": notices.ANNOUNCEMENT, "document_name": "S-" + f})
			row.insert(ignore_permissions=True)
			frappe.db.set_value("Notification Log", row.name, "creation", day_at(10, 1), update_modified=False)
		return ordered

	def _pushed(self):
		return {frappe.db.get_value(SUB, web_push._name(u), "user") for u, _h in self.fake.calls}

	def _reset(self, ordered):
		self.fake.calls.clear()
		frappe.db.set_value(SUB, {"user": ["in", ordered]}, "last_pushed", day_at(10, 0), update_modified=False)
		frappe.cache.delete_value(web_push.RESUME)

	def _bad_then_good(self, bad):
		ordered = self._people(bad)
		bad_ones = set(ordered[:bad])
		real = web_push._decide

		def picky(person, *a, **k):
			if person in bad_ones:
				raise ValueError("odd data")
			return real(person, *a, **k)

		for run in (1, 2, 3):
			self._reset(ordered)
			with patch.object(web_push, "_decide", picky):
				result = self.run_at(10, 5)
			self.assertEqual(self._pushed(), set(ordered[bad:]), "run %d: every good person is reached" % run)
			self.assertEqual((result["skipped"], result["halt"]), (bad, ""), "run %d" % run)
			self.assertIsNone(frappe.cache.get_value(web_push.RESUME), "run %d: the run finished, no place kept" % run)

	def test_a_three_bad_people_then_everybody_else_is_reached_on_every_run(self):
		self._bad_then_good(3)

	def test_b_four_bad_people_then_everybody_else_is_reached_on_every_run(self):
		"""The old rule stopped the run at the fourth bad person, so one run in four reached nobody."""
		self._bad_then_good(4)

	def test_c_a_fault_that_hits_everyone_after_the_send_stops_the_run_after_the_limit_and_keeps_its_place(self):
		ordered = self._people(0)

		def boom(*a, **k):
			raise ValueError("every save breaks")

		with patch.object(web_push, "_save", boom):
			result = self.run_at(10, 5)
		self.assertEqual((result["halt"], result["skipped"], len(self.fake.calls)), ("error", web_push.SKIP_STOP + 1,
		                                                                              web_push.SKIP_STOP + 1))
		self.assertEqual(frappe.cache.get_value(web_push.RESUME), ordered[web_push.SKIP_STOP],
		                 "the next run starts at the person where this one stopped")

	def test_f3_a_failed_save_after_a_stop_reason_is_set_pushes_nobody_else_and_keeps_the_reason(self):
		"""Ravi has two browsers: the first is accepted, the second is told to slow down (429). Then his save fails.
		Before: the loop went on and pushed the next person after the push service said stop, and a fourth skip
		replaced the reason with "error"."""
		self.baseline("Ravi", "Sunil")
		self.subscribe("Ravi", 2)
		frappe.db.set_value(SUB, {"user": user("Ravi")}, "last_pushed", day_at(10, 0), update_modified=False)
		for first in ("Ravi", "Sunil"):
			self.notice(first, day_at(10, 1))
		answers = iter([201, 429, 201, 201])

		def call(url, headers):
			self.fake.calls.append((url, dict(headers)))
			return next(answers)

		real = web_push._save

		def failing(person, *a, **k):
			if person == user("Ravi"):
				raise ValueError("the save broke")
			return real(person, *a, **k)

		with patch.object(web_push, "_post", call), patch.object(web_push, "_save", failing), \
				patch.object(web_push, "SKIP_STOP", 0):
			result = self.run_at(10, 5)
		self.assertEqual(result["halt"], "rate_limited", "the stop reason is kept, not replaced by 'error'")
		self.assertEqual(len(self.fake.calls), 2, "Sunil was not pushed after the push service said stop")
