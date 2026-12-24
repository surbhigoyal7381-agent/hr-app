"""Slice 201 (ALV-764), QA round 4: the tester's own probes of the seven decisions, written without reading the
engineer's tests first. Every person is invented (G066); every key is made in memory.

  1  the work figures: no column, site-scoped key, life ends at 21:00 SITE time on a site that is not on server time
  2  work is dropped only across the night: the daytime stops, the 20:55/20:58/21:01 edges, 07:00:00, an opt-in at 14:00,
     a Redis flush at noon
  3  the 30-minute look-back: 29 yes, 31 no, every night minute 06:31-06:59 never pushes at 07:00
  4  a row skipped for a host or a key is kept; and the DEFECT the engineer found (an old-key row looks "On")
  6  a skip before any send never counts; an error-row flood probe
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import frappe

from alvoraa_portal import notices, web_push
from alvoraa_portal.tests import test_grooming_066 as world
from alvoraa_portal.tests.test_grooming_066 import as_user, user
from alvoraa_portal.tests.test_grooming_066 import setUpModule, tearDownModule  # noqa: F401 (the world)
from alvoraa_portal.tests.test_web_push_201 import HOST, SUB, Base, CheckBase, address, day_at, make_keys


class QaFigures(CheckBase):

	def test_the_meta_the_columns_and_every_row_hold_no_work_counts(self):
		self.counts = {"leave_approvals": 4242, "shift_requests": 0}
		self.baseline("Ravi")
		self.assertIsNone(frappe.get_meta(SUB).get_field("work_counts"), "no field in the DocType as the site loaded it")
		# straight from the database, not from Frappe's cached column list (a cached list hid a real column in my break-test)
		live = frappe.db.sql("select column_name from information_schema.columns where table_schema = database() "
		                     "and table_name = %s", ("tab" + SUB,), pluck=True)
		self.assertIn("last_pushed", live, "control: the query sees this table")
		self.assertNotIn("work_counts", live, "no column")
		rows = frappe.db.sql("select * from `tabAlvoraa Push Subscription`", as_dict=True)
		self.assertTrue(rows, "control: there is a row to look at")
		self.assertNotIn("4242", str(rows))

	def test_the_key_is_site_scoped_and_its_name_holds_the_login(self):
		"""Inference from Frappe's own key maker: '<db_name>|user:<login>:<key>'. Two sites have two db names."""
		self.counts = {"leave_approvals": 7, "shift_requests": 0}
		self.baseline("Ravi")
		here = frappe.cache.make_key(web_push.COUNTS, user=user("Ravi"))
		self.assertIn(user("Ravi").encode(), here, "NOTE: the login is in the key NAME (decided: per login)")
		self.assertTrue(here.startswith(frappe.local.conf.get("db_name").encode() + b"|"))
		self.assertIsNotNone(self.kept("Ravi"))
		with patch.dict(frappe.local.conf, {"db_name": "_other_site_db"}):
			self.assertNotEqual(frappe.cache.make_key(web_push.COUNTS, user=user("Ravi")), here)
			self.assertIsNone(frappe.cache.get_value(web_push.COUNTS, user=user("Ravi"), expires=True),
			                  "the same login on another site finds nothing")
		self.assertIsNotNone(self.kept("Ravi"), "and this site still has it")

	def test_the_life_ends_at_21_00_site_time_on_a_site_whose_zone_is_not_the_servers(self):
		"""A real clock (not patched), a site zone chosen so its local hour is 8-19 right now and its offset from UTC is
		not zero. The key must live until 21:00 in THAT zone."""
		from zoneinfo import ZoneInfo
		now_utc = datetime.now(timezone.utc)
		zone = next((z for z in ("Pacific/Auckland", "Asia/Tokyo", "Asia/Kolkata", "America/Los_Angeles",
		                         "Pacific/Honolulu", "Europe/Lisbon") if 8 <= now_utc.astimezone(ZoneInfo(z)).hour <= 19
		             and now_utc.astimezone(ZoneInfo(z)).utcoffset() != timedelta(0)), None)
		if not zone:
			self.skipTest("no candidate zone is between 08:00 and 19:59 right now")
		with patch("frappe.utils.data.get_system_timezone", return_value=zone):
			site_now = web_push.now_datetime()
			self.assertNotEqual(site_now.hour, now_utc.hour, "control: the site clock is not the server's UTC clock")
			web_push._remember(user("Ravi"), {"leave_approvals": 1}, site_now)
		ttl = frappe.cache.ttl(frappe.cache.make_key(web_push.COUNTS, user=user("Ravi")))
		want = (site_now.replace(hour=21, minute=0, second=0, microsecond=0) - site_now).total_seconds()
		self.assertAlmostEqual(ttl, want, delta=5, msg="zone %s: ttl %s, seconds to 21:00 site time %s" % (zone, ttl, want))


class QaWorkAcrossTheNight(CheckBase):

	def _daytime_stop(self, first_check, second_check):
		"""Baseline at `first_check` (figure 1), a rise to 2, and the next check at `second_check`."""
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.at(*first_check)
		self.subscribe("Ravi")
		web_push.run_check()
		self.assertEqual(self.fake.calls, [])
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		self.run_at(*second_check)

	def test_a_rise_pushes_after_a_daytime_stop_of_20_minutes(self):
		self._daytime_stop((10, 0), (10, 20))
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_rise_pushes_after_a_daytime_stop_of_2_hours(self):
		self._daytime_stop((10, 0), (12, 0))
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_rise_pushes_after_a_daytime_stop_of_10_hours(self):
		self._daytime_stop((10, 0), (20, 0))
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_rise_that_arrived_at_20_55_is_pushed_by_the_check_at_20_58(self):
		self._daytime_stop((20, 50), (20, 58))
		self.assertEqual(len(self.fake.calls), 1)
		ttl = int(self.fake.calls[0][1]["TTL"])
		self.assertTrue(0 < ttl <= 120, "and it is told to expire at 21:00 (ttl %s)" % ttl)

	def test_a_rise_that_arrived_at_20_55_but_is_first_looked_at_21_01_is_never_pushed_not_even_at_07_00(self):
		self._daytime_stop((20, 50), (21, 1))
		self.assertEqual(self.fake.calls, [], "night: no push")
		next_day = timedelta(days=1)
		for h, m, s in ((7, 0, 0), (7, 5, 0), (7, 10, 0)):
			with patch.object(web_push, "now_datetime", return_value=day_at(h, m, s) + next_day):
				web_push.run_check()
		self.assertEqual(self.fake.calls, [], "the rise of 20:55 is not news at 07:00 (the first check takes the figure)")

	def test_the_check_at_exactly_07_00_00_takes_the_figures_and_the_next_rise_pushes(self):
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.baseline("Ravi")                                          # figure 1 at 10:00 today
		self.counts = {"leave_approvals": 3, "shift_requests": 0}     # came in during the night
		with patch.object(web_push, "now_datetime", return_value=day_at(7, 0, 0) + timedelta(days=1)):
			web_push.run_check()
		self.assertEqual(self.fake.calls, [], "07:00:00 is open, and a first check of the day pushes nothing for work")
		self.assertEqual(self.kept("Ravi")["counts"]["leave_approvals"], 3, "but it took the figure")
		self.counts = {"leave_approvals": 4, "shift_requests": 0}
		with patch.object(web_push, "now_datetime", return_value=day_at(7, 5) + timedelta(days=1)):
			web_push.run_check()
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_person_who_opts_in_at_14_00_gets_nothing_for_work_already_waiting(self):
		self.counts = {"leave_approvals": 5, "shift_requests": 0}
		self.at(14, 0)
		self.subscribe("Ravi")
		web_push.run_check()
		self.assertEqual(self.fake.calls, [])
		self.assertEqual(self.kept("Ravi")["counts"]["leave_approvals"], 5, "the first check is the baseline")
		self.run_at(14, 5)
		self.assertEqual(self.fake.calls, [], "and the waiting 5 is still not news")
		self.counts = {"leave_approvals": 6, "shift_requests": 0}
		self.run_at(14, 10)
		self.assertEqual(len(self.fake.calls), 1, "the 6th is")

	def test_redis_flushed_at_noon_loses_one_work_rise_but_never_a_notice_row(self):
		self.counts = {"leave_approvals": 1, "shift_requests": 0}
		self.baseline("Ravi")
		frappe.cache.delete_value(web_push.COUNTS, user=user("Ravi"))        # the flush
		self.counts = {"leave_approvals": 2, "shift_requests": 0}
		self.run_at(12, 5)
		self.assertEqual(self.fake.calls, [], "the one rise is lost (decided)")
		self.notice("Ravi", day_at(12, 7))
		self.run_at(12, 10)
		self.assertEqual(len(self.fake.calls), 1, "a notice row made after the flush still pushes")
		self.counts = {"leave_approvals": 3, "shift_requests": 0}
		self.run_at(12, 15)
		self.assertEqual(len(self.fake.calls), 2, "and the next rise pushes again")


class QaLookBack(CheckBase):

	def _row_then_check(self, row_at, check_at):
		self.baseline("Ravi")
		frappe.db.set_value(SUB, {"user": user("Ravi")}, "last_pushed", day_at(9, 0), update_modified=False)
		self.notice("Ravi", row_at)
		self.run_at(*check_at)

	def test_a_row_seen_29_minutes_late_pushes(self):
		self._row_then_check(day_at(10, 1), (10, 30))
		self.assertEqual(len(self.fake.calls), 1)

	def test_a_row_seen_31_minutes_late_does_not_push(self):
		self._row_then_check(day_at(10, 1), (10, 32))
		self.assertEqual(self.fake.calls, [])

	def test_no_row_from_06_31_to_06_59_ever_pushes_at_07_00_or_in_the_checks_after_it(self):
		self.baseline("Ravi")
		frappe.db.set_value(SUB, {"user": user("Ravi")}, "last_pushed", day_at(6, 0), update_modified=False)
		for minute in range(31, 60):
			self.notice("Ravi", day_at(6, minute, 30), name="NIGHT-%02d" % minute)
		for h, m in ((7, 0), (7, 1), (7, 5), (7, 10), (7, 20), (7, 29)):
			self.run_at(h, m)
		self.assertEqual(self.fake.calls, [], "29 rows made in quiet hours, six checks: nothing")
		self.notice("Ravi", day_at(7, 0, 1), name="MORNING")
		self.run_at(7, 5)
		self.assertEqual(len(self.fake.calls), 1, "control: the first row of the day does push")


class QaRowsKeptNotDeleted(Base):

	def _row(self, first, endpoint, key_id=None, last=None):
		name = web_push._name(endpoint)
		doc = frappe.get_doc({"doctype": SUB, "name": name, "user": user(first), "endpoint": endpoint,
		                      "key_id": key_id or web_push.signing_key()[2], "last_pushed": last or day_at(9, 0)})
		doc.set_user_and_timestamp()
		doc.db_insert()
		return name

	def _check_with_a_notice_for_everyone(self, *firsts):
		for first in firsts:
			row = frappe.get_doc({"doctype": "Notification Log", "for_user": user(first), "type": "Alert",
			                      "subject": "x", "document_type": notices.ANNOUNCEMENT, "document_name": "K-" + first})
			row.insert(ignore_permissions=True)
			frappe.db.set_value("Notification Log", row.name, "creation", day_at(10, 1), update_modified=False)
		self.on()
		with patch.object(web_push, "now_datetime", return_value=day_at(10, 5)), \
				patch.object(web_push, "count_as", side_effect=lambda person: {"leave_approvals": 0, "shift_requests": 0}):
			return web_push.run_check()

	def _every_bad_shape_is_kept_and_the_good_neighbour_is_pushed(self, bad_endpoint=None, bad_key=None, hosts="keep"):
		if hosts != "keep":
			self.cfg[web_push.HOSTS] = hosts
		bad = self._row("Rahul", bad_endpoint or address("bad"), key_id=bad_key)
		good = self._row("Ravi", address("good"))
		result = self._check_with_a_notice_for_everyone("Rahul", "Ravi")
		self.assertTrue(frappe.db.exists(SUB, bad), "the bad row is still there")
		self.assertTrue(frappe.db.exists(SUB, good))
		return result

	def test_a_host_that_is_not_on_the_list_is_skipped_counted_and_kept(self):
		result = self._every_bad_shape_is_kept_and_the_good_neighbour_is_pushed(
			bad_endpoint="https://not-on-the-list.example.test/send/x")
		self.assertEqual(result["skipped_host"], 1)
		self.assertEqual(result["gone"], 0)
		self.assertEqual([u for u, _h in self.fake.calls], [address("good")], "only the good one was sent to")

	def test_a_list_with_a_typo_in_the_host_keeps_every_row_and_sends_nothing(self):
		result = self._every_bad_shape_is_kept_and_the_good_neighbour_is_pushed(hosts=["pusj.example.test"])
		self.assertEqual((result["skipped_host"], result["gone"], self.fake.calls), (2, 0, []))

	def test_a_list_holding_only_an_empty_name_keeps_every_row(self):
		result = self._every_bad_shape_is_kept_and_the_good_neighbour_is_pushed(hosts=[""])
		self.assertEqual((result["skipped_host"], result["gone"], self.fake.calls), (2, 0, []))

	def test_a_row_under_another_key_id_is_skipped_counted_and_kept(self):
		result = self._every_bad_shape_is_kept_and_the_good_neighbour_is_pushed(bad_key="deadbeef")
		self.assertEqual((result["skipped_key"], result["gone"]), (1, 0))
		self.assertEqual([u for u, _h in self.fake.calls], [address("good")])

	def test_a_row_with_a_bad_port_is_skipped_counted_and_kept(self):
		result = self._every_bad_shape_is_kept_and_the_good_neighbour_is_pushed(
			bad_endpoint="https://%s:99999/send/x" % HOST)
		self.assertEqual((result["skipped_host"], result["gone"]), (1, 0))
		self.assertEqual([u for u, _h in self.fake.calls], [address("good")])

	def test_404_and_410_and_a_disabled_login_still_delete_the_row(self):
		for status in (404, 410):
			frappe.db.delete(SUB)
			name = self._row("Ravi", address("dead-%s" % status))
			self.fake.status = status
			result = self._check_with_a_notice_for_everyone("Ravi")
			self.assertFalse(frappe.db.exists(SUB, name), "a %s is the push service saying the address is dead" % status)
			self.assertEqual(result["gone"], 1)
			frappe.db.delete("Notification Log", {"for_user": user("Ravi")})
		frappe.db.delete(SUB)
		name = self._row("Ravi", address("login-off"))
		frappe.db.set_value("User", user("Ravi"), "enabled", 0)
		self._check_with_a_notice_for_everyone("Ravi")
		self.assertFalse(frappe.db.exists(SUB, name), "a login switched off: the clean-up deletes it")

	def test_defect_d25_after_a_key_change_the_strip_says_on_and_nothing_can_ever_arrive(self):
		"""DEFECT (P2): pins today's behaviour. The person subscribed under key A; the operator changed the key pair to
		B. Their phone keeps its address, so the page asks `state` (says mine) and, if it asks `subscribe`, gets
		ok with nothing changed. The check skips the row for ever. Fix: `subscribe` refreshes key_id on a repeat."""
		self.on()
		addr = self.subscribe("Rahul")
		old_id = frappe.db.get_value(SUB, web_push._name(addr), "key_id")
		self.cfg[web_push.PRIVATE_KEY], self.cfg[web_push.PUBLIC_KEY] = make_keys()      # the operator rotates the key
		new_id = web_push.signing_key()[2]
		self.assertNotEqual(old_id, new_id, "control: the key really changed")
		with as_user("Rahul"):
			shown = web_push.state(endpoint=addr)
			again = web_push.subscribe(addr)
		self.assertTrue(shown["mine"], "the strip says On")
		self.assertEqual(again, {"ok": 1})
		self.assertEqual(frappe.db.get_value(SUB, web_push._name(addr), "key_id"), old_id,
		                 "and a fresh subscribe did NOT refresh the row's key (this is the defect)")
		result = self._check_with_a_notice_for_everyone("Rahul")
		self.assertEqual((result["skipped_key"], self.fake.calls), (1, []), "so nothing is ever sent")


class QaSkipsBeforeAnySend(CheckBase):

	def _people(self, n):
		names = ["Qb%02d" % i for i in range(n)]
		for f in names:
			world._employee(f, roles=["Employee"], base=0)
			frappe.db.set_value("User", user(f), "user_type", "Website User")
		self.addCleanup(lambda: frappe.db.delete("Employee", {"last_name": "G066", "first_name": ["like", "Qb%"]}))
		self.on()
		self.at(10, 0)
		for f in names:
			self.subscribe(f)
		web_push.run_check()
		for f in names:
			self.notice(f, day_at(10, 1), name="S-" + f)
		return sorted(user(f) for f in names)

	def test_every_bad_person_writes_one_error_row_per_check_even_when_nobody_is_pushed(self):
		"""Probe (P3): measure the Error Log rows one run makes when 20 people have bad data before any send. The new
		rule never stops the run for them, so the rows are only bounded by the number of bad people."""
		ordered = self._people(20)

		def odd(*a, **k):
			raise ValueError("odd data")

		since = frappe.utils.now()
		with patch.object(web_push, "_decide", odd):
			result = self.run_at(10, 5)
		rows = frappe.get_all("Error Log", filters={"creation": [">=", since], "method": "web_push: one person skipped"})
		self.assertEqual((result["skipped"], result["halt"], len(rows)), (20, "", 20),
		                 "one Error Log row per bad person per check: %s rows for %s people" % (len(rows), len(ordered)))
		frappe.db.delete("Error Log", {"method": "web_push: one person skipped"})

	def test_six_faults_before_any_send_inside_deliver_never_stop_the_run(self):
		"""Six people whose step breaks before any send (more than SKIP_STOP + 1): the run goes on to the good two."""
		ordered = self._people(8)
		bad = set(ordered[:6])                   # more than SKIP_STOP + 1
		def boom(rows, total):
			if rows[0].user in bad:
				raise ValueError("a bad row")
			return real_deliver(rows, total)

		real_deliver = web_push._deliver
		with patch.object(web_push, "_deliver", boom):
			result = self.run_at(10, 5)
		self.assertEqual(result["skipped"], 6)
		self.assertEqual(result["halt"], "", "6 skips with no send behind them: the run goes on")
		self.assertEqual(len(self.fake.calls), 2, "and the two good people were pushed")
