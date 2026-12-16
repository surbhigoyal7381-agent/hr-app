"""Goal check-ins (ALV-662, ALV-663 and the check-in slice).

One site, two companies, a reporting chain, HR of each company, a branch HR, a CXO with no HR role, a leaver.
A test site with none of these proves nothing about who may read a note, so setUpClass builds them all.
"""

import ast
import io
import os
import re
import tokenize
import uuid
from unittest import mock

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, add_months, getdate, nowdate

from alvoraa_portal import goal_checkins as gc
from alvoraa_portal import inbox_api, notices
from alvoraa_portal.tests.test_portal_security_010 import _employee, _user
from alvoraa_portal.tests.test_role_card_097a import _company

DT = "Goal Check-In"
SENTINEL = "ZZ-CHECKIN-SENTINEL"
HERE = os.path.dirname(os.path.abspath(__file__))


def _goal(employee, name, docstatus=1, status="Active"):
	frappe.set_user("Administrator")
	doc = frappe.get_doc(
		{
			"doctype": "Individual Goal",
			"employee": employee,
			"goal_name": name,
			"target_value": 10,
			"start_date": add_days(nowdate(), -30),
			"end_date": add_days(nowdate(), 300),
		}
	)
	doc.insert(ignore_permissions=True)
	frappe.db.set_value(
		"Individual Goal", doc.name, {"docstatus": docstatus, "status": status}, update_modified=False
	)
	return doc.name


def _key():
	return uuid.uuid4().hex[:16]


def _rows(goals, pct=40, outlook="On Track", note=""):
	return [{"goal": g, "completion_pct": pct, "trajectory": outlook, "note": note} for g in goals]


class Base(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.co_a = _company("GCI Company A", "GCIA")
		cls.co_b = _company("GCI Company B", "GCIB")

		def mk(local, roles):
			return _user("gci." + local, roles)

		cls.u = {
			n: mk(n, r)
			for n, r in {
				"skip": ("Employee",),
				"ravi": ("Employee",),
				"sunil": ("Employee",),
				"asha": ("Employee",),
				"imran": ("Employee",),
				"hra": ("Employee", "HR Manager"),
				"hrb": ("Employee", "HR Manager"),
				"hru": ("Employee", "HR User"),
				"sm": ("System Manager",),
				"leaver": ("Employee",),
				"bnoman": ("Employee",),
			}.items()
		}

		def E(first, user, co=None, mgr=None):
			return _employee(first, company=co or cls.co_a, reports_to=mgr, user=user)

		cls.e = {}
		cls.e["skip"] = E("GciSkip", cls.u["skip"])
		cls.e["ravi"] = E("GciRavi", cls.u["ravi"], mgr=cls.e["skip"])
		cls.e["sunil"] = E("GciSunil", cls.u["sunil"], mgr=cls.e["skip"])
		cls.e["asha"] = E("GciAsha", cls.u["asha"], mgr=cls.e["ravi"])
		cls.e["imran"] = E("GciImran", cls.u["imran"], mgr=cls.e["ravi"])
		cls.e["hra"] = E("GciHra", cls.u["hra"])
		cls.e["hru"] = E("GciHru", cls.u["hru"])
		cls.e["hrb"] = E("GciHrb", cls.u["hrb"], co=cls.co_b)
		cls.e["bnoman"] = E("GciBnoman", cls.u["bnoman"], co=cls.co_b)
		cls.e["leaver"] = E("GciLeaver", cls.u["leaver"], mgr=cls.e["ravi"])
		frappe.db.set_value("Employee", cls.e["leaver"], "status", "Left")
		frappe.db.commit()

	def setUp(self):
		frappe.set_user("Administrator")
		self.addCleanup(frappe.set_user, "Administrator")
		self.goals = [_goal(self.e["asha"], "GCI goal one"), _goal(self.e["asha"], "GCI goal two")]
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["ravi"])
		frappe.db.set_value("Company", self.co_a, gc.RHYTHM, "Monthly")
		frappe.db.commit()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.db.delete(DT, {"employee": ["in", list(self.e.values())]})
		frappe.db.delete(
			"Individual Goal", {"employee": ["in", list(self.e.values())], "goal_name": ["like", "GCI %"]}
		)
		frappe.db.delete("Notification Log", {"document_type": DT})
		frappe.db.delete(gc.LOG, {"source": gc.LOG_SOURCE})
		frappe.db.commit()

	def as_(self, who):
		frappe.set_user(self.u[who])

	def send(self, who="asha", goals=None, **kw):
		self.as_(who)
		goals = goals if goals is not None else self.goals
		res = gc.send_checkin(
			rows=kw.pop("rows", None) or _rows(goals, **kw), client_key=kw.pop("key", None) or _key()
		)
		frappe.db.commit()
		frappe.set_user("Administrator")
		return res

	def rows(self, **f):
		return frappe.get_all(
			DT,
			filters=dict({"employee": self.e["asha"]}, **f),
			fields=[
				"name",
				"completion_pct",
				"trajectory",
				"note",
				"reply_owed",
				"client_key",
				"manager_at_write",
				"employee",
				"owner",
				"checkin_date",
				"replied_on",
			],
		)

	def refusal(self, fn, *a, **kw):
		with self.assertRaises((frappe.PermissionError, frappe.ValidationError)):
			fn(*a, **kw)


class TestSend(Base):
	def test_ac1_percent_and_outlook_are_kept(self):
		"""ALV-662: the two columns exist and read back exactly as sent."""
		self.send(note="x")
		r = self.rows()
		self.assertEqual(sorted(x.completion_pct for x in r), [40, 40])
		self.assertEqual({x.trajectory for x in r}, {"On Track"})

	def test_ac3_a_gap_saves_nothing_and_names_the_goal(self):
		res = self.send(rows=[{"goal": self.goals[0], "completion_pct": 40, "trajectory": "On Track"}])
		self.assertFalse(res["ok"])
		self.assertEqual([p["goal"] for p in res["problems"]], [self.goals[1], self.goals[1]])
		self.assertEqual(self.rows(), [])

	def test_ac4_needs_help_wants_a_note_on_track_does_not(self):
		res = self.send(outlook="Needs Help", note="   ")
		self.assertFalse(res["ok"])
		self.assertIn("Ravi", res["problems"][0]["message"])
		self.assertEqual(self.rows(), [])
		self.assertTrue(self.send(outlook="On Track", note="")["ok"])
		self.assertTrue(self.send(outlook="On Track", note="ok")["ok"])

	def test_ac5_all_or_none_with_one_bad_row(self):
		rows = _rows(self.goals)
		rows[1]["completion_pct"] = 101
		self.assertFalse(self.send(rows=rows)["ok"])
		self.assertEqual(self.rows(), [])

	def test_ac6_a_forged_owner_or_date_or_reply_flag_is_ignored(self):
		rows = _rows(self.goals)
		for r in rows:
			r.update(
				{
					"employee": self.e["imran"],
					"checkin_date": "2020-01-01",
					"owner": "x@y.z",
					"reply_owed": 1,
					"replied_by": self.u["ravi"],
				}
			)
		self.send(rows=rows)
		for r in self.rows():
			self.assertEqual(
				(r.employee, str(r.checkin_date), r.reply_owed, r.replied_on),
				(self.e["asha"], nowdate(), 0, None),
			)
			self.assertEqual(r.owner, self.u["asha"])

	def test_ac7_percent_and_length_limits(self):
		for bad in (101, -1, 40.5, "abc", True, None):
			self.assertFalse(self.send(pct=bad)["ok"], bad)
		self.assertFalse(self.send(outlook="At Risk")["ok"])
		self.assertFalse(self.send(note="a" * 501)["ok"])
		self.assertTrue(self.send(note="a" * 500)["ok"])
		self.assertTrue(self.send(note="न" * 500)["ok"])  # Hindi: 500 characters, not 500 bytes

	def test_ac8_refusals_and_each_is_logged_in_the_file(self):
		other = _goal(self.e["imran"], "GCI imran goal")
		self.as_("asha")
		log = frappe.get_site_path("logs", "security.log")
		before = os.path.getsize(log) if os.path.exists(log) else 0
		with self.assertRaises(frappe.PermissionError):
			gc.send_checkin(rows=_rows([*self.goals, other]), client_key=_key())
		for who in ("leaver", "sm"):
			self.as_(who)
			with self.assertRaises(frappe.PermissionError):
				gc.send_checkin(rows=_rows(self.goals), client_key=_key())
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			gc.send_checkin(rows=_rows(self.goals), client_key=_key())
		self.assertEqual(self.rows(), [])
		with open(log) as fh:
			fh.seek(before)
			text = fh.read()
		self.assertGreaterEqual(text.count("goal_checkins.send_checkin"), 3)

	def test_ac9_ac10_the_same_key_saves_once_and_only_its_owner_can_ask(self):
		key = _key()
		self.as_("asha")
		gc.send_checkin(rows=_rows(self.goals), client_key=key)
		b = gc.send_checkin(rows=_rows(self.goals), client_key=key)
		frappe.db.commit()
		self.assertTrue(b["already"])
		self.assertEqual(len(self.rows(client_key=key)), 2)
		self.assertTrue(gc.checkin_sent(key)["saved"])
		self.as_("imran")
		self.assertFalse(gc.checkin_sent(key)["saved"])

	def test_ac11_ac12_reply_owed_and_manager_at_write(self):
		self.send(rows=[dict(r, note=("words" if i == 0 else "")) for i, r in enumerate(_rows(self.goals))])
		r = {x.note: x for x in self.rows()}
		self.assertEqual(r["words"].reply_owed, 1)
		self.assertEqual(r[""].reply_owed, 0)
		self.assertEqual(r["words"].manager_at_write, self.e["ravi"])

	def test_ac13_a_goal_added_after_the_form_opened(self):
		seen = list(self.goals)
		_goal(self.e["asha"], "GCI goal three")
		self.as_("asha")
		res = gc.send_checkin(rows=_rows(seen), client_key=_key(), goals_seen=seen)
		self.assertTrue(res.get("changed"))
		self.assertEqual(self.rows(), [])

	def test_ac91_a_cancelled_goal_is_ignored_the_rest_save(self):
		cancelled = _goal(self.e["asha"], "GCI goal gone", docstatus=2)
		res = self.send(rows=_rows([*self.goals, cancelled]))
		self.assertTrue(res["ok"])
		self.assertEqual(len(self.rows()), 2)

	def test_ac14_open_goal_means_submitted_active_in_cycle(self):
		_goal(self.e["asha"], "GCI draft", docstatus=0)
		_goal(self.e["asha"], "GCI done", status="Completed")
		self.assertEqual({g.name for g in gc.open_goals(self.e["asha"])}, set(self.goals))

	def test_ac84_a_check_in_never_touches_the_goal(self):
		frappe.db.set_value("Individual Goal", self.goals[0], {"progress_pct": 30, "trajectory": "On Track"})
		frappe.db.commit()
		before = frappe.db.get_value(
			"Individual Goal", self.goals[0], ["progress_pct", "trajectory", "actual_progress", "modified"]
		)
		self.send(pct=90, outlook="Needs Help", note="help")
		self.assertEqual(
			frappe.db.get_value(
				"Individual Goal",
				self.goals[0],
				["progress_pct", "trajectory", "actual_progress", "modified"],
			),
			before,
		)


class TestRead(Base):
	def setUp(self):
		super().setUp()
		self.send(note="private words")

	def who(self, name):
		return gc.who_may_read(self.e["asha"], self.u[name])

	def test_ac71_the_actor_matrix(self):
		expect = {
			"asha": "self",
			"ravi": "manager",
			"skip": None,
			"imran": None,
			"sunil": None,
			"hra": "hr",
			"hru": "hr",
			"hrb": None,
			"sm": None,
			"leaver": None,
			"bnoman": None,
		}
		for name, want in expect.items():
			self.assertEqual(self.who(name), want, name)
		self.assertIsNone(gc.who_may_read(self.e["asha"], "Guest"))
		self.assertIsNone(gc.who_may_read(self.e["asha"], "nobody@example.com"))

	def test_a_previous_manager_loses_everything_a_new_one_gains_everything(self):
		self.assertEqual(self.who("ravi"), "manager")
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["sunil"])
		self.assertEqual(self.who("ravi"), None)
		self.assertEqual(self.who("sunil"), "manager")
		self.as_("sunil")
		self.assertEqual(len(gc.get_history(self.e["asha"])["rows"]), 2)
		self.as_("ravi")
		self.refusal(gc.get_history, self.e["asha"])
		self.assertEqual(gc.get_waiting()["notes"], 0)

	def test_a_leaver_is_not_readable_by_their_manager_but_is_by_hr(self):
		frappe.db.set_value("Employee", self.e["asha"], "status", "Left")
		self.assertIsNone(self.who("ravi"))
		self.assertEqual(self.who("hra"), "hr")
		frappe.db.set_value("Employee", self.e["asha"], "status", "Active")

	def test_history_payload_for_each_reader(self):
		for name, ok in (
			("asha", True),
			("ravi", True),
			("hra", True),
			("hrb", False),
			("sm", False),
			("skip", False),
		):
			self.as_(name)
			if ok:
				h = gc.get_history(self.e["asha"])
				self.assertEqual({r["note"] for r in h["rows"]}, {"private words"}, name)
			else:
				self.refusal(gc.get_history, self.e["asha"])

	def test_prive1_an_hr_read_is_logged_first_once_a_day_and_never_with_words(self):
		self.as_("hra")
		gc.get_history(self.e["asha"])
		gc.get_history(self.e["asha"])
		rows = frappe.get_all(gc.LOG, filters={"source": gc.LOG_SOURCE}, fields=["*"])
		self.assertEqual(len(rows), 1)
		self.assertEqual(
			(rows[0].employee, rows[0].viewed_by, rows[0].company), (self.e["asha"], self.u["hra"], self.co_a)
		)
		self.assertNotIn("private words", str(rows[0]))
		self.as_("asha")
		gc.get_history(self.e["asha"])
		self.as_("ravi")
		gc.get_history(self.e["asha"])
		self.assertEqual(frappe.db.count(gc.LOG, {"source": gc.LOG_SOURCE}), 1)

	def test_prive1_when_the_log_cannot_be_written_no_words_are_shown(self):
		self.as_("hra")
		with mock.patch.object(gc, "LOG", "A Doctype That Is Not There"):
			with self.assertRaises(frappe.ValidationError):
				gc.get_history(self.e["asha"])

	def test_both_photo_log_options_exist(self):
		"""OPS-31: two sessions edit this Select; a bad rebase would drop one."""
		import json

		path = os.path.join(
			HERE,
			"..",
			"alvoraa_portal",
			"doctype",
			"alvoraa_photo_access_log",
			"alvoraa_photo_access_log.json",
		)
		with open(path) as f:
			field = next(x for x in json.load(f)["fields"] if x["fieldname"] == "source")
		self.assertIn("Check-in history", field["options"].split("\n"))
		self.assertIn("Attendance export", field["options"].split("\n"))
		self.assertIn("Check-in history", frappe.get_meta(gc.LOG).get_field("source").options.split("\n"))


class TestReply(Base):
	def setUp(self):
		super().setUp()
		self.send(rows=[dict(r, note="words " + str(i)) for i, r in enumerate(_rows(self.goals))])
		self.note = self.rows()[0].name

	def reply(self, who, **kw):
		self.as_(who)
		res = gc.send_reply(self.note, **kw)
		frappe.db.commit()
		return res

	def test_ac44_ac49_the_manager_replies_once_and_the_server_stamps_it(self):
		self.reply("ravi", text="  Well done  ")
		row = frappe.db.get_value(
			DT, self.note, ["reply_text", "replied_by", "replied_on", "reply_seen"], as_dict=True
		)
		self.assertEqual((row.reply_text, row.replied_by, row.reply_seen), ("Well done", self.u["ravi"], 0))
		self.assertTrue(row.replied_on)

	def test_ac46_seen(self):
		self.reply("ravi", seen=1)
		row = frappe.db.get_value(DT, self.note, ["reply_text", "reply_seen"], as_dict=True)
		self.assertEqual((row.reply_text, row.reply_seen), ("", 1))

	def test_ac47_a_second_reply_is_refused_and_the_first_stands(self):
		self.reply("ravi", text="first")
		with self.assertRaises(frappe.ValidationError):
			self.reply("ravi", text="second")
		self.assertEqual(frappe.db.get_value(DT, self.note, "reply_text"), "first")

	def test_ac47_the_re_read_is_under_a_lock(self):
		src = open(os.path.join(HERE, "..", "goal_checkins.py")).read()
		fn = src[src.index("def send_reply") : src.index("# ── HR: names only")]
		self.assertIn("for_update=True", fn)
		self.assertLess(fn.index("for_update=True"), fn.index("frappe.db.set_value"))

	def test_ac48_nobody_else_may_reply(self):
		for who in ("asha", "hra", "hru", "skip", "imran", "sunil", "sm", "leaver"):
			with self.assertRaises(frappe.PermissionError, msg=who):
				self.reply(who, text="no")
		self.assertIsNone(frappe.db.get_value(DT, self.note, "replied_on"))

	def test_ac45_length_and_empty(self):
		with self.assertRaises(frappe.ValidationError):
			self.reply("ravi", text="")
		with self.assertRaises(frappe.ValidationError):
			self.reply("ravi", text="a" * 501)
		self.reply("ravi", text="a" * 500)

	def test_ac50_nothing_to_reply_to_when_no_reply_is_owed(self):
		frappe.db.set_value(DT, self.note, "reply_owed", 0)
		with self.assertRaises(frappe.ValidationError):
			self.reply("ravi", text="x")

	def test_ac96_a_manager_change_before_send_refuses_the_old_manager(self):
		frappe.db.set_value("Employee", self.e["asha"], "reports_to", self.e["sunil"])
		with self.assertRaises(frappe.PermissionError):
			self.reply("ravi", text="x")
		self.reply("sunil", text="mine")

	def test_ac55_the_employee_sees_the_reply_and_opening_clears_the_card(self):
		self.reply("ravi", text="Nice")
		self.as_("asha")
		home = gc.get_checkin_home()
		self.assertEqual(
			[r["by"] for r in home["replies"]],
			[frappe.db.get_value("Employee", self.e["ravi"], "employee_name")],
		)
		gc.mark_replies_read(frappe.db.get_value(DT, self.note, "goal"))
		self.assertEqual(gc.get_checkin_home()["replies"], [])

	def test_ac51_there_is_no_edit_or_delete_endpoint(self):
		tree = ast.parse(open(os.path.join(HERE, "..", "goal_checkins.py")).read())
		names = [
			n.name
			for n in ast.walk(tree)
			if isinstance(n, ast.FunctionDef) and any("whitelist" in ast.dump(d) for d in n.decorator_list)
		]
		self.assertFalse([n for n in names if re.search(r"edit|delete|update|remove", n)], names)
		self.assertTrue(
			all(
				"allow_guest" not in ast.dump(d)
				for n in ast.walk(tree)
				if isinstance(n, ast.FunctionDef)
				for d in n.decorator_list
			)
		)


class TestWaiting(Base):
	def test_ac39_ac40_only_notes_with_words_wait_and_old_rows_never_do(self):
		self.send(rows=[dict(_rows(self.goals)[0], note="needs a look"), _rows(self.goals)[1]])
		frappe.db.sql(
			"update `tabGoal Check-In` set checkin_date = %s where employee = %s",
			(add_days(nowdate(), -15), self.e["asha"]),
		)
		# an old-style row: written before the columns, no flag, no reply
		old = frappe.get_doc(
			{
				"doctype": DT,
				"goal": self.goals[0],
				"employee": self.e["imran"],
				"checkin_date": nowdate(),
				"note": "old",
			}
		)
		old.insert(ignore_permissions=True)
		frappe.db.set_value(DT, old.name, "reply_owed", 0)
		frappe.db.commit()
		self.as_("ravi")
		w = gc.get_waiting()
		self.assertEqual((w["notes"], w["people"], w["oldest_days"]), (1, 1, 15))
		self.assertEqual(w["list"][0]["covered"], 1)
		self.assertEqual(gc.waiting_count(self.e["ravi"]), 1)
		for who in ("skip", "imran", "hra"):
			self.as_(who)
			self.assertEqual(gc.get_waiting()["notes"], 0, who)

	def test_ac41_the_same_number_of_queries_for_a_few_reports_and_many(self):
		def run():
			calls = []
			real = frappe.db.sql
			self.as_("ravi")
			with mock.patch.object(
				frappe.db, "sql", side_effect=lambda *a, **k: (calls.append(1), real(*a, **k))[1]
			):
				gc.get_waiting()
				gc.waiting_count(self.e["ravi"])
			return len(calls)

		self.send(note="a note")
		few = run()
		extra = [
			_employee("GciExtra%02d" % i, company=self.co_a, reports_to=self.e["ravi"]) for i in range(25)
		]
		for i, e in enumerate(extra):
			g = _goal(e, "GCI extra goal %d" % i)
			frappe.get_doc(
				{
					"doctype": DT,
					"goal": g,
					"employee": e,
					"checkin_date": nowdate(),
					"note": "n",
					"completion_pct": 10,
					"trajectory": "On Track",
					"manager_at_write": self.e["ravi"],
				}
			).insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			self.assertEqual(run(), few)
			self.assertEqual(gc.waiting_count(self.e["ravi"]), 25 + 2)
		finally:
			frappe.db.delete(DT, {"employee": ["in", extra]})
			frappe.db.delete("Individual Goal", {"employee": ["in", extra]})
			frappe.db.delete("Employee", {"name": ["in", extra]})
			frappe.db.commit()

	def test_ac42_the_inbox_part_counts_with_one_query_and_falls_after_a_reply(self):
		self.send(note="x")
		self.as_("ravi")
		part = next(p for p in inbox_api.parts(self.u["ravi"])[0] if p.key == "checkin_replies")
		self.assertEqual(part.count(), 2)
		self.assertEqual(set(part.rows()[0]), {"name", "title", "action", "waiting_since"})
		gc.send_reply(frappe.get_all(DT, filters={"employee": self.e["asha"]}, pluck="name")[0], seen=1)
		self.assertEqual(part.count(), 1)
		self.as_("asha")
		self.assertEqual(
			next(p for p in inbox_api.parts(self.u["asha"])[0] if p.key == "checkin_replies").count(), 0
		)


class TestDueAndJob(Base):
	def test_ac25_period_starts_and_next_due(self):
		d = getdate("2026-12-17")
		self.assertEqual(str(gc.period_start("Weekly", d)), "2026-12-14")
		self.assertEqual(str(gc.period_start("Monthly", d)), "2026-12-01")
		self.assertEqual(str(gc.period_start("Quarterly", d)), "2026-10-01")
		s = getdate("2026-12-13")
		self.assertEqual(str(gc.period_start("Weekly", s)), "2026-12-07")
		self.assertEqual(str(gc.next_due("Weekly", s)), "2026-12-14")
		self.assertEqual(str(gc.next_due("Monthly", s)), "2027-01-01")
		self.assertEqual(str(gc.next_due("Quarterly", s)), "2027-01-01")

	def test_ac26_a_blank_company_reads_as_monthly(self):
		frappe.db.set_value("Company", self.co_a, gc.RHYTHM, "")
		self.assertEqual(gc.rhythm_of(self.co_a), "Monthly")

	def test_ac30_ac31_ac32_bells_once_per_due_date_on_day_zero_to_two_only(self):
		due = getdate(add_days(nowdate(), 0)).replace(day=1)
		frappe.db.set_value("Employee", self.e["imran"], "reports_to", self.e["ravi"])
		_goal(self.e["imran"], "GCI imran open")
		# not due: checked in already, a leaver, no open goal (hra has none)
		self.send(who="imran", goals=[g.name for g in gc.open_goals(self.e["imran"])], note="")
		frappe.db.set_value(DT, {"employee": self.e["imran"]}, "checkin_date", due)
		frappe.db.commit()
		before_mail = frappe.db.count("Email Queue")
		r1 = gc.run_company(self.co_a, today=due)
		self.assertGreaterEqual(r1["belled"], 1)
		bells = frappe.get_all(
			"Notification Log",
			filters={"document_type": DT, "document_name": gc.MARK_DUE + str(due)},
			fields=["for_user", "subject", "description", "type", "link"],
		)
		who = {b.for_user for b in bells}
		self.assertIn(self.u["asha"], who)
		self.assertNotIn(self.u["imran"], who)
		self.assertNotIn(self.u["leaver"], who)
		self.assertNotIn(self.u["hra"], who)
		self.assertTrue(
			all(b.type == "Alert" and b.link.startswith("/hrms-employee?checkin=") for b in bells)
		)
		n = len(bells)
		gc.run_company(self.co_a, today=due)
		self.assertEqual(
			frappe.db.count(
				"Notification Log", {"document_type": DT, "document_name": gc.MARK_DUE + str(due)}
			),
			n,
		)
		gc.run_company(self.co_a, today=add_days(due, 2))
		self.assertEqual(
			frappe.db.count(
				"Notification Log", {"document_type": DT, "document_name": gc.MARK_DUE + str(due)}
			),
			n,
		)
		frappe.db.delete("Notification Log", {"document_type": DT})
		r3 = gc.run_company(self.co_a, today=add_days(due, 3))
		self.assertEqual(r3["belled"], 0)
		self.assertEqual(frappe.db.count("Email Queue"), before_mail)

	def test_ac33_one_company_failing_does_not_stop_the_next(self):
		first = getdate(nowdate()).replace(day=1)
		with mock.patch.object(gc, "_bell_due", side_effect=RuntimeError("boom")):
			self.assertEqual(gc.run_company(self.co_a, today=first)["belled"], 0)
		self.assertTrue(
			frappe.db.exists(
				"Error Log", {"method": ["like", "Goal check-in job failed for " + self.co_a + "%"]}
			)
		)
		self.assertGreaterEqual(gc.run_company(self.co_a, today=first)["belled"], 1)

	def test_ac68_one_nudge_bell_with_a_count_and_never_twice(self):
		self.send(rows=[dict(r, note="w") for r in _rows(self.goals)])
		frappe.db.sql(
			"update `tabGoal Check-In` set checkin_date = %s where employee = %s",
			(add_days(nowdate(), -8), self.e["asha"]),
		)
		frappe.db.commit()
		gc.run_company(self.co_a, today=getdate(nowdate()))
		bells = frappe.get_all(
			"Notification Log",
			filters={"for_user": self.u["ravi"], "document_name": ["like", gc.MARK_NUDGE + "%"]},
			pluck="subject",
		)
		self.assertEqual(bells, ["2 notes have waited 7 days for your reply"])
		gc.run_company(self.co_a, today=getdate(nowdate()))
		self.assertEqual(
			frappe.db.count(
				"Notification Log",
				{"for_user": self.u["ravi"], "document_name": ["like", gc.MARK_NUDGE + "%"]},
			),
			1,
		)
		self.assertFalse(
			frappe.get_all(DT, filters={"employee": self.e["asha"], "nudged_on": ["is", "not set"]})
		)

	def test_ac69_the_no_manager_notice_goes_to_hr_in_scope_only(self):
		g = _goal(self.e["bnoman"], "GCI b goal")
		frappe.db.set_value("Employee", self.e["bnoman"], "reports_to", None)
		frappe.get_doc(
			{
				"doctype": DT,
				"goal": g,
				"employee": self.e["bnoman"],
				"checkin_date": nowdate(),
				"note": "hi",
				"completion_pct": 5,
				"trajectory": "On Track",
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()
		try:
			gc.run_company(self.co_b, today=getdate(nowdate()))
			told = set(
				frappe.get_all(
					"Notification Log",
					filters={"document_name": ["like", gc.MARK_NOMANAGER + "%"]},
					pluck="for_user",
				)
			)
			self.assertIn(self.u["hrb"], told)
			self.assertNotIn(self.u["hra"], told)
			self.assertNotIn(self.u["sm"], told)
		finally:
			frappe.db.delete(DT, {"employee": self.e["bnoman"]})
			frappe.db.delete("Individual Goal", {"employee": self.e["bnoman"]})
			frappe.db.commit()

	def test_ac76_the_words_never_leave_the_row(self):
		self.send(rows=[dict(r, note=SENTINEL) for r in _rows(self.goals)])
		frappe.db.sql(
			"update `tabGoal Check-In` set checkin_date = %s where employee = %s",
			(add_days(nowdate(), -8), self.e["asha"]),
		)
		frappe.db.commit()
		self.as_("ravi")
		gc.send_reply(
			frappe.get_all(DT, filters={"employee": self.e["asha"]}, pluck="name")[0], text=SENTINEL
		)
		frappe.set_user("Administrator")
		with mock.patch("frappe.enqueue") as enq:
			gc.enqueue_daily()
			gc.run_company(self.co_a, today=getdate(nowdate()).replace(day=1))
			gc.run_company(self.co_a, today=getdate(nowdate()))
		self.assertNotIn(SENTINEL, str(enq.call_args_list))
		for doctype in ("Notification Log", "Email Queue", "Error Log", "Version", "Comment"):
			self.assertFalse(
				frappe.db.sql(
					"select name from `tab{}` where {} like %s limit 1".format(
						doctype,
						{
							"Notification Log": "concat(ifnull(subject,''), ifnull(email_content,''))",
							"Email Queue": "message",
							"Error Log": "ifnull(error,'')",
							"Version": "data",
							"Comment": "ifnull(content,'')",
						}[doctype],
					),
					"%" + SENTINEL + "%",
				),
				doctype,
			)

	def test_cron_job_is_registered_once_on_the_long_queue(self):
		hooks = frappe.get_hooks("scheduler_events")
		self.assertIn("alvoraa_portal.goal_checkins.enqueue_daily", str(hooks))
		with mock.patch("frappe.enqueue") as enq:
			gc.enqueue_daily()
		kw = enq.call_args_list[0].kwargs
		self.assertEqual((kw["queue"], kw["timeout"], kw["deduplicate"]), ("long", 900, True))
		self.assertTrue(kw["job_id"].startswith("goal-checkins::"))

	def test_ac83_a_plan_without_goals_gets_nothing(self):
		with mock.patch.object(gc, "feature_on", return_value=False):
			self.as_("asha")
			with self.assertRaises(frappe.PermissionError):
				gc.get_checkin_form()
			self.assertEqual(gc.run_company(self.co_a)["belled"], 0)
			# AC-83 (m1): the rhythm card has nothing to show and a save is refused, so a plan without goals cannot set one
			self.as_("hra")
			self.assertEqual(gc.checkin_settings(), [])
			self.refusal(gc.save_checkin_settings, self.co_a, "Weekly")
		self.assertEqual(gc.rhythm_of(self.co_a), "Monthly", "the refused save changed nothing")

	def test_the_notice_feed_shows_the_managers_bell(self):
		"""The bell feed lists only its own marker classes and gates other rows by read rights, which ALV-663 removed."""
		self.send(note="x")
		self.as_("ravi")
		feed = notices.notices_feed(see_all=1)
		self.assertTrue([i for i in feed["items"] if "sent a check-in" in i["text"]])
		self.assertTrue(all(i["link"] for i in feed["items"] if "sent a check-in" in i["text"]))
		self.assertGreaterEqual(feed["unread"], 1)


class TestHr(Base):
	def setUp(self):
		super().setUp()
		self.send(rows=[dict(r, note="private") for r in _rows(self.goals)])

	def test_ac60_ac61_ac62_names_only_scoped_to_the_hr_persons_companies(self):
		self.as_("hra")
		res = gc.hr_checkins(company=self.co_a, filter="waiting")
		self.assertEqual([c["company"] for c in res["cards"]], [self.co_a])
		row = res["list"]["rows"][0]
		self.assertEqual(set(row), {"employee", "employee_name", "notes", "days"})
		self.assertEqual(res["cards"][0]["counts"]["waiting"], 2)
		self.assertNotIn("private", str(res))
		self.as_("hrb")
		self.assertEqual(gc.hr_checkins()["cards"][0]["counts"]["waiting"], 0)
		self.as_("hrb")
		self.refusal(gc.hr_checkins, company=self.co_a, filter="waiting")

	def test_ac67_a_system_manager_alone_and_a_plain_employee_are_refused(self):
		for who in ("sm", "asha", "ravi"):
			self.as_(who)
			self.refusal(gc.hr_checkins)
		frappe.set_user("Guest")
		self.refusal(gc.hr_checkins)

	def test_ac63_there_is_no_export_or_remind_in_the_module(self):
		src = open(os.path.join(HERE, "..", "goal_checkins.py")).read()
		self.assertNotRegex(src, r"def (export|remind|download)")

	def test_ac36_only_the_hr_manager_of_that_company_changes_the_rhythm(self):
		self.as_("hra")
		self.assertEqual(gc.save_checkin_settings(self.co_a, "Weekly")["rhythm"], "Weekly")
		self.refusal(gc.save_checkin_settings, self.co_b, "Weekly")
		self.as_("hru")
		self.refusal(gc.save_checkin_settings, self.co_a, "Quarterly")
		self.as_("asha")
		self.refusal(gc.save_checkin_settings, self.co_a, "Quarterly")
		self.as_(
			"sm"
		)  # a System Manager with no Company permission has no company on this card (M-1, m2 decisions)
		self.refusal(gc.save_checkin_settings, self.co_a, "Quarterly")
		# Desk and REST doors share the same Company validate hook
		self.as_("hra")
		doc = frappe.get_doc("Company", self.co_b)
		doc.set(gc.RHYTHM, "Weekly")
		with self.assertRaises(frappe.PermissionError):
			doc.save()

	def test_ac37_a_save_creates_no_bell_and_changes_no_row(self):
		before = (frappe.db.count("Notification Log", {"document_type": DT}), frappe.db.count(DT))
		self.as_("hra")
		gc.save_checkin_settings(self.co_a, "Weekly")
		self.assertEqual(
			(frappe.db.count("Notification Log", {"document_type": DT}), frappe.db.count(DT)), before
		)

	def test_ac38_the_card_says_who_may_edit(self):
		self.as_("hru")
		self.assertEqual([r["can_edit"] for r in gc.checkin_settings() if r["company"] == self.co_a], [False])
		self.as_("hra")
		self.assertEqual([r["can_edit"] for r in gc.checkin_settings() if r["company"] == self.co_a], [True])


class TestStatic(FrappeTestCase):
	def _src(self, rel):
		return open(os.path.join(HERE, "..", rel)).read()

	def _code(self, rel):
		"""The file with comments and docstrings stripped, so a comment naming a helper is not a hit."""
		tree = ast.parse(self._src(rel))
		for node in ast.walk(tree):
			if (
				isinstance(node, ast.FunctionDef | ast.Module | ast.ClassDef)
				and node.body
				and isinstance(node.body[0], ast.Expr)
				and isinstance(getattr(node.body[0], "value", None), ast.Constant)
			):
				node.body[0].value.value = ""
		return ast.unparse(tree)

	def test_ac73_the_readers_never_use_the_chain_helpers(self):
		code = self._code("goal_checkins.py")
		for bad in ("get_effective_manager", "get_hr_manager_employee", "manager_chain", "descendants"):
			self.assertNotIn(bad, code)

	def test_ac78_track_changes_stays_off(self):
		self.assertFalse(frappe.get_meta(DT).track_changes)

	def test_ac80_the_old_door_is_gone(self):
		self.assertNotIn("def create_checkin", self._src("goals_api.py"))
		self.assertNotIn("def get_checkins", self._src("goals_api.py"))
		js = self._src("public/js/ess/portal.js")
		for gone in ("gpSubmitCheckin", "goals_api.create_checkin", "gp-checkin-modal"):
			self.assertNotIn(gone, js)
		self.assertNotIn("gp-checkin", self._src("templates/includes/ess/growth-modals.html"))

	def test_ac74_the_desk_sidebar_link_is_gone_and_the_row_stays_system_manager_only(self):
		p = os.path.join(
			HERE,
			"..",
			"..",
			"..",
			"alvoraa_goals",
			"alvoraa_goals",
			"workspace_sidebar",
			"goals_&_performance.json",
		)
		self.assertNotIn("Goal Check-In", open(p).read())
		perms = frappe.get_meta(DT).permissions
		self.assertEqual({p.role for p in perms}, {"System Manager"})

	def test_ac85_no_score_code_reads_the_check_in_table(self):
		for rel in ("performance_api.py",):
			self.assertNotIn("Goal Check-In", self._src(rel))
		self.assertNotIn(
			"Goal Check-In",
			self._src("goals_api.py").replace(
				"# Check-ins live in goal_checkins.py. The old one-goal note and its history call were removed with the new form.",
				"",
			),
		)

	def test_the_rhythm_field_exists_on_company_with_three_options(self):
		f = frappe.get_meta("Company").get_field(gc.RHYTHM)
		self.assertEqual([o for o in f.options.split("\n") if o], ["Weekly", "Monthly", "Quarterly"])
