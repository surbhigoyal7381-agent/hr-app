"""Slice 188, front end: what the attendance month hands the screen (`month()["waivers"]`), and the Inbox part.

The screen draws from these answers and sends only what the server already guards, so what matters here is that
the answer is right for each person and never carries more than that person may read.

Run: bench --site <site> run-tests --app alvoraa_portal --module alvoraa_portal.tests.test_attendance_waiver_188_screen
"""

import frappe
from frappe.utils import add_days, getdate

from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal import held_day
from alvoraa_portal.tests import test_attendance_waiver_188 as W
from alvoraa_portal.tests.test_attendance_waiver_188 import (  # noqa: F401  (setUpModule runs the fixtures)
	COMPANY, DT, setUpModule,
)
from alvoraa_portal.tests.test_pay_slip_marks_067 import _switch


def _month(user, who):
	from alvoraa_portal import attendance_correction as ac

	d = W.DAY
	return W._as(user, ac.month, year=d.year, month=d.month, employee=W.PEOPLE[who]["emp"])


def _day(m):
	return (m.get("waivers") or {}).get("days", {}).get(str(W.DAY))


class TestTheMonthCarriesTheMarks(W.Case):
	def test_the_person_sees_the_marks_and_may_ask(self):
		m = _month(self.meena["user"], "Meena")
		day = _day(m)
		self.assertEqual((day["reds"], day["quarters"], day["greens"]), (1, 2, 0))
		self.assertTrue(day["ask"]["ok"])
		self.assertEqual(day["ask"]["approver"] is not None, False)      # two approvers: no single name
		self.assertEqual(day["ask"]["as"], "Employee")
		self.assertEqual(m["waivers"]["totals"]["reds"], 1)

	def test_a_company_with_no_enabled_rule_set_gets_no_key_at_all(self):
		_switch(False)
		self.assertNotIn("waivers", _month(self.meena["user"], "Meena"))

	def test_an_unjudged_day_carries_nothing(self):
		frappe.db.set_value("Attendance", self.att, "alvoraa_evaluated_on", None)
		self.assertIsNone(_day(_month(self.meena["user"], "Meena")))

	def test_a_held_day_carries_nothing(self):
		frappe.db.set_value("Attendance", self.att, "alvoraa_held", 1)
		self.assertIsNone(_day(_month(self.meena["user"], "Meena")))

	def test_an_ordinary_absent_day_keeps_its_red_and_has_no_ask(self):
		frappe.db.set_value("Attendance", self.att, {"status": "Absent", "alvoraa_special_day_doubled": 0})
		day = _day(_month(self.meena["user"], "Meena"))
		self.assertEqual(day["reds"], 1)
		self.assertNotIn("ask", day)

	def test_an_absent_special_day_may_be_asked_for(self):
		frappe.db.set_value("Attendance", self.att, {"status": "Absent", "alvoraa_special_day_doubled": 1})
		self.assertTrue(_day(_month(self.meena["user"], "Meena"))["ask"]["ok"])

	def test_a_green_only_day_says_nothing_to_waive_to_the_person_and_nothing_to_anyone_else(self):
		frappe.db.set_value("Attendance", self.att, {"alvoraa_reds": 0, "alvoraa_slab_quarters": 0,
		                                              "alvoraa_extra_quarters": 0, "alvoraa_greens": 1})
		self.assertEqual(_day(_month(self.meena["user"], "Meena"))["ask"], {"why": "green"})
		self.assertNotIn("ask", _day(_month(self.p["Anil"]["user"], "Meena")))

	def test_past_the_last_day_and_in_a_paid_month_the_ask_says_why(self):
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 1)
		late = _day(_month(self.meena["user"], "Meena"))["ask"]
		self.assertEqual(late["why"], "late")
		self.assertEqual(late["last_day"], str(add_days(W.DAY, 1)))
		frappe.db.set_value("Company", COMPANY, held_day.WAIVE_DAYS, 31)
		slip = W._slip(self.meena["emp"])
		slip.flags.ignore_permissions = True
		slip.submit()
		self.assertEqual(_day(_month(self.meena["user"], "Meena"))["ask"], {"why": "paid"})

	def test_no_approver_other_than_the_person_means_no_request_and_the_person_is_told_to_ask_hr(self):
		for who in ("Kavita", "Sunil"):
			frappe.get_doc("User", self.p[who]["user"]).remove_roles(aw.ROLE)
			frappe.clear_cache(user=self.p[who]["user"])
		try:
			day = _day(_month(self.meena["user"], "Meena"))
			# owner decision 20 Dec: marks show while nobody holds the role; the person is told to ask HR, with no button
			self.assertEqual((day["reds"], day.get("ask")), (1, {"why": "no_approver"}))
			self.assertFalse(_month(self.meena["user"], "Meena")["waivers"]["can_raise"])
			# a manager or HR on her month gets no such line: it is the person's to be told
			self.assertNotIn("ask", _day(_month(self.p["Anil"]["user"], "Meena")))
			self.assertNotIn("ask", _day(_month(self.p["Sakshi"]["user"], "Meena")))
		finally:
			for who in ("Kavita", "Sunil"):
				frappe.get_doc("User", self.p[who]["user"]).add_roles(aw.ROLE)
				frappe.clear_cache(user=self.p[who]["user"])

	def test_the_manager_and_hr_may_raise_a_stranger_may_not_open_the_month(self):
		self.assertEqual(_day(_month(self.p["Anil"]["user"], "Meena"))["ask"]["as"], "Manager")
		self.assertEqual(_day(_month(self.p["Sakshi"]["user"], "Meena"))["ask"]["as"], "HR")
		with self.assertRaises(frappe.PermissionError):
			_month(self.p["Tara"]["user"], "Meena")

	def test_a_request_shows_its_state_to_the_person_and_only_the_fact_to_the_manager(self):
		name = self.raised()
		person = _day(_month(self.meena["user"], "Meena"))["request"]
		self.assertEqual((person["status"], person["can_withdraw"], person["reason"]), ("Waiting", True, W.PEOPLE and "The road was shut"))
		boss = _day(_month(self.p["Anil"]["user"], "Meena"))["request"]
		self.assertEqual(boss["status"], "Waiting")
		self.assertFalse(boss["readable"])
		self.assertNotIn("reason", boss)
		self.assertNotIn("ask", _day(_month(self.p["Anil"]["user"], "Meena")))
		# declined: the person reads it with the reason; the manager is told nothing
		W._open(self.p["Kavita"]["user"], name)
		W._decide(self.p["Kavita"]["user"], name, 0, "The photo does not show the road")
		self.assertEqual(_day(_month(self.meena["user"], "Meena"))["request"]["decline_reason"], "The photo does not show the road")
		self.assertNotIn("request", _day(_month(self.p["Anil"]["user"], "Meena")))

	def test_a_waived_day_shows_what_was_charged_and_who_approved_and_counts_in_the_totals(self):
		name = self.raised()
		W._approve(name)
		m = _month(self.meena["user"], "Meena")
		day = _day(m)
		self.assertEqual((day["reds"], day["quarters"]), (0, 0))
		self.assertEqual((day["request"]["status"], day["request"]["charged_reds"], day["request"]["charged_quarters"]), ("Waived", 1, 2))
		self.assertEqual(m["waivers"]["totals"]["waived_days"], 1)
		boss = _day(_month(self.p["Anil"]["user"], "Meena"))["request"]
		self.assertEqual((boss["status"], boss["readable"]), ("Waived", False))

	def test_a_request_nobody_answered_is_closed_and_the_manager_hears_nothing(self):
		name = self.raised()
		frappe.db.set_value(DT, name, "cutoff_date", add_days(getdate(), -1))
		self.assertEqual(_day(_month(self.meena["user"], "Meena"))["request"]["closed"], "no_answer")
		self.assertNotIn("request", _day(_month(self.p["Anil"]["user"], "Meena")))

	def test_the_queries_for_a_month_do_not_grow_with_its_days(self):
		from alvoraa_portal.tests import test_pay_slip_marks_067 as base
		from alvoraa_portal.tests.test_attendance_waiver_188_qa import _Queries

		me = frappe.get_doc("Employee", self.meena["emp"])

		def run():
			with _Queries() as q:
				aw.month_waivers(me, str(add_days(W.DAY, -30)), str(W.DAY), user=self.meena["user"])
			return q

		run()                       # the first call of a session pays for roles and meta
		one = run()
		frappe.db.delete("Attendance", {"employee": self.meena["emp"], "attendance_date": W.DAY})
		frappe.db.delete("Employee Checkin", {"employee": self.meena["emp"], "time": ("between", [W.DAY, add_days(W.DAY, 1)])})
		base._work(self.meena["emp"], red_days=3, normal_days=base.DAYS - 4)
		frappe.db.delete("Attendance", {"employee": self.meena["emp"], "attendance_date": W.DAY})
		frappe.db.delete("Employee Checkin", {"employee": self.meena["emp"], "time": ("between", [W.DAY, add_days(W.DAY, 1)])})
		W._charged_day(self.meena["emp"])
		run()
		many = run()
		print("\nmonth_waivers: 1 judged day: %d queries; a full month: %d queries; waiver-table queries %d" % (one.n, many.n, many.waiver))
		self.assertEqual(one.n, many.n)
		self.assertEqual(many.waiver, 1)


class TestTheApproversInboxPart(W.Case):
	def _part(self, user):
		from alvoraa_portal import inbox_api

		frappe.set_user(user)
		try:
			box = inbox_api.get_inbox()
			counts = inbox_api.get_nav_counts()
		finally:
			frappe.set_user("Administrator")
		part = [p for p in box["parts"] if p["key"] == "waiver_requests"][0]
		return part, box, counts

	def test_an_approver_counts_and_lists_a_waiting_request_without_the_reason_or_a_file(self):
		name = self.raised()
		part, box, counts = self._part(self.p["Kavita"]["user"])
		self.assertEqual((part["count"], [r["name"] for r in part["rows"]]), (1, [name]))
		row = part["rows"][0]
		self.assertEqual(row["action"], "waiver")
		self.assertEqual(row["charge"], "1 red and 2 quarters lost")
		self.assertFalse({"reason", "file", "file_url", "raised_by"} & set(row))
		self.assertEqual(counts["approvals_total"], box["approvals_total"])
		self.assertGreaterEqual(counts["approvals_total"], 1)

	def test_nobody_else_has_the_part(self):
		self.raised()
		for who in ("Meena", "Anil", "Sakshi", "Tara", "Olga"):
			part, _b, _c = self._part(self.p[who]["user"])
			self.assertEqual((who, part["count"], part["rows"]), (who, 0, []))

	def test_a_request_about_the_approver_or_raised_by_her_is_not_hers_to_decide(self):
		kav = self.p["Kavita"]
		W._charged_day(kav["emp"])
		W._raise(self.p["Sakshi"]["user"], kav["emp"])                 # about her, raised by HR
		self.raised()
		W._stored_request(employee=self.meena["emp"], attendance_date=W.DAY2, raised_by=kav["user"])
		part, _b, _c = self._part(kav["user"])
		self.assertEqual(part["count"], 1)
		# AC-42 / 01b 6.7: the rows she cannot decide are listed, each with the reason, and are not counted.
		self.assertEqual(sorted((r["can_decide"], bool(r["why"])) for r in part["rows"]), [(False, True), (False, True), (True, False)])
		sunil, _b, _c = self._part(self.p["Sunil"]["user"])
		self.assertEqual(sunil["count"], 3)
		self.assertTrue(all(r["can_decide"] and not r["why"] for r in sunil["rows"]))

	def test_a_closed_one_is_not_counted_and_opening_the_card_reads_its_bell_line(self):
		name = self.raised()
		kav = self.p["Kavita"]["user"]
		unread = lambda: frappe.db.count("Notification Log", {"for_user": kav, "document_name": name, "read": 0})
		self.assertEqual(unread(), 1)
		W._as(kav, aw.waivers, name=name)
		self.assertEqual(unread(), 0)
		frappe.db.set_value(DT, name, "cutoff_date", add_days(getdate(), -1))
		part, _b, _c = self._part(kav)
		self.assertEqual(part["count"], 0)

	def test_a_request_closed_because_the_person_left_is_neither_listed_nor_counted(self):
		name = self.raised()
		kav = self.p["Kavita"]["user"]
		self.assertEqual(self._part(kav)[0]["count"], 1)
		frappe.db.set_value("Employee", self.meena["emp"], "status", "Left")
		try:
			part, _b, _c = self._part(kav)
			self.assertEqual((part["count"], [r["name"] for r in part["rows"]]), (0, []))
		finally:
			frappe.db.set_value("Employee", self.meena["emp"], "status", "Active")

	def test_the_inbox_is_one_query_more_not_one_per_request(self):
		from alvoraa_portal.tests.test_attendance_waiver_188_qa import _Queries

		self.raised()
		self._part(self.p["Kavita"]["user"])
		with _Queries() as one:
			self._part(self.p["Kavita"]["user"])
		for i in range(1, 4):
			W._stored_request(employee=self.p["Tara"]["emp"], attendance_date=add_days(W.DAY, -i), raised_by=self.p["Sakshi"]["user"])
		self._part(self.p["Kavita"]["user"])
		with _Queries() as four:
			self._part(self.p["Kavita"]["user"])
		print("\ninbox with 1 and 4 waiting waive-offs: %d and %d queries" % (one.n, four.n))
		self.assertEqual(one.n, four.n)


class TestFixRound2(W.Case):
	"""Slice 188, fix round 2: the proof is exactly one private file, who is offered what, and the headers."""

	def test_the_first_net_reads_the_doctype_name_the_way_the_database_does(self):
		for spelling in (aw.DOCTYPE, aw.DOCTYPE.lower(), aw.DOCTYPE.upper(), aw.DOCTYPE + " ", "  " + aw.DOCTYPE.title()):
			doc = frappe._dict(attached_to_doctype=spelling, name=None)
			self.assertFalse(aw.file_has_permission(doc, "create"), repr(spelling))
		self.assertTrue(aw.file_has_permission(frappe._dict(attached_to_doctype="ToDo", name=None), "create"))

	def test_a_stray_second_file_means_no_file_on_the_card_and_nothing_to_open(self):
		name = self.raised()
		kav = self.p["Kavita"]["user"]
		self.assertTrue(W._as(kav, aw.waivers, name=name)["has_file"])           # control: one private file
		extra = W._upload(self.p["Tara"]["user"])
		frappe.db.set_value("File", extra, {"attached_to_doctype": DT, "attached_to_name": name, "is_private": 1})
		self.assertFalse(W._as(kav, aw.waivers, name=name)["has_file"])
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			W._open(kav, name)

	def test_a_public_file_is_not_a_proof(self):
		name = self.raised()
		frappe.db.set_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "is_private", 0)
		with self.assertRaises((frappe.ValidationError, frappe.PermissionError)):
			W._open(self.p["Kavita"]["user"], name)

	def test_the_second_net_after_the_name_is_tidied_refuses_a_file_even_when_permissions_are_skipped(self):
		name = self.raised()
		frappe.set_user(self.p["Tara"]["user"])
		try:
			doc = frappe.get_doc({"doctype": "File", "file_name": "x.txt", "content": "x", "attached_to_doctype": DT.lower() + " ",
			                      "attached_to_name": name, "is_private": 1})
			with self.assertRaises(frappe.PermissionError):
				doc.insert(ignore_permissions=True)
		finally:
			frappe.set_user("Administrator")
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": DT, "attached_to_name": name}), 1)

	def test_the_person_is_not_offered_as_her_own_approver_on_someone_elses_month(self):
		from alvoraa_portal import attendance_correction as ac

		sunil = frappe.get_doc("User", self.p["Sunil"]["user"])
		meena = frappe.get_doc("User", self.meena["user"])
		sunil.remove_roles(aw.ROLE)
		meena.add_roles(aw.ROLE)
		try:
			for u in (sunil.name, meena.name):
				frappe.clear_cache(user=u)
			m = W._as(self.p["Anil"]["user"], ac.month, year=W.DAY.year, month=W.DAY.month, employee=self.meena["emp"])
			ask = m["waivers"]["days"][str(W.DAY)]["ask"]
			self.assertEqual(ask["approver"], frappe.db.get_value("User", self.p["Kavita"]["user"], "full_name"))
		finally:
			meena.remove_roles(aw.ROLE)
			sunil.add_roles(aw.ROLE)
			for u in (sunil.name, meena.name):
				frappe.clear_cache(user=u)

	def test_the_proof_open_says_private_and_no_store(self):
		name = self.raised()
		frappe.set_user(self.p["Kavita"]["user"])
		try:
			frappe.local.response_headers = __import__("werkzeug.datastructures", fromlist=["Headers"]).Headers()
			from alvoraa_portal import expense_evidence
			expense_evidence.open_evidence(kind="waiver", parent=name)
			self.assertEqual(frappe.local.response_headers.get("Cache-Control"), "private, no-store")
		finally:
			frappe.set_user("Administrator")


class TestTheMonthDoesNotGrowWithRequestsOrApprovers(W.Case):
	"""Fix round 2, item 15: the queries of the month's waive-off part with 1 and 20 requests, and with 1 and 5 holders."""

	def _requests(self, n):
		frappe.db.delete(DT, {"employee": self.meena["emp"]})
		for i in range(n):
			W._stored_request(employee=self.meena["emp"], attendance_date=add_days(W.DAY, -i), raised_by=self.p["Anil"]["user"],
			                  raised_as="Manager")
		return frappe.get_all(DT, filters={"employee": self.meena["emp"]}, limit_page_length=0,
		                      fields=["name", "attendance_date", "status", "raised_by", "raised_as", "employee", "company",
		                              "charged_reds", "charged_quarters", "cutoff_date", "creation", "reason", "decided_by",
		                              "decided_on", "decline_reason"])

	def test_one_request_costs_the_same_as_twenty_for_each_viewer(self):
		from alvoraa_portal.tests.test_attendance_waiver_188_qa import _Queries

		out = {}
		for who in ("Meena", "Kavita", "Anil"):
			user = self.p[who]["user"]
			cap = aw.capacity(user, self.meena["emp"])
			now = getdate()
			memo = {}              # the month's call keeps one per viewer
			for n in (1, 20):
				rows = self._requests(n)
				frappe.set_user(user)
				try:
					for r in rows[:1]:
						aw._request_of(r, user, cap, now, {})        # warm the caches
					memo.clear()
					with _Queries() as q:
						for r in rows:
							aw._request_of(r, user, cap, now, memo)
				finally:
					frappe.set_user("Administrator")
				out[(who, n)] = q.n
		print("\n_request_of queries (viewer, requests):", out)
		for who in ("Meena", "Kavita", "Anil"):
			self.assertLessEqual(out[(who, 20)], out[(who, 1)] + 4, "%s: %s" % (who, out))

	def test_the_approver_holders_cost_a_fixed_number_of_queries(self):
		from alvoraa_portal.tests.test_attendance_waiver_188_qa import _Queries

		extra = [self.p[w]["user"] for w in ("Tara", "Anil", "Sakshi", "Sam")]
		for u in extra:
			frappe.get_doc("User", u).add_roles(aw.ROLE)
			frappe.clear_cache(user=u)
		out = {}
		try:
			for holders in (2, 6):
				if holders == 2:
					for u in extra:
						frappe.get_doc("User", u).remove_roles(aw.ROLE)
						frappe.clear_cache(user=u)
				else:
					for u in extra:
						frappe.get_doc("User", u).add_roles(aw.ROLE)
						frappe.clear_cache(user=u)
				aw.eligible_approvers(W.COMPANY, self.meena["user"], self.p["Anil"]["user"], limit=2)
				with _Queries() as q:
					aw.eligible_approvers(W.COMPANY, self.meena["user"], self.p["Anil"]["user"], limit=2)
				out[holders] = q.n
		finally:
			for u in extra:
				frappe.get_doc("User", u).remove_roles(aw.ROLE)
				frappe.clear_cache(user=u)
		print("\neligible_approvers queries (holders):", out)
		self.assertLessEqual(out[6], out[2] + 2, str(out))
