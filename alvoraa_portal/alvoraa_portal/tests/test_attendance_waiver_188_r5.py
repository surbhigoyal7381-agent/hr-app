"""Slice 188 round 5 QA: who gets Approvals rows and the menu flag now, over real HTTP. Made-up people only."""
import json
import re

import frappe

from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal.tests import test_attendance_waiver_188 as W
from alvoraa_portal.tests.test_attendance_waiver_188_qa import DT, Qa, _http
from alvoraa_portal.tests.test_pay_slip_marks_067 import _switch

setUpModule = W.setUpModule

INBOX = "/api/method/alvoraa_portal.inbox_api.get_inbox"
NAV = "/api/method/alvoraa_portal.inbox_api.get_nav_counts"
DECIDE = "/api/method/alvoraa_portal.attendance_waiver.decide_waiver"


def _part(body, key="waiver_requests"):
	return [p for p in json.loads(body)["message"]["parts"] if p["key"] == key]


class TestWhoGetsWaiveOffRows(Qa):
	"""may_review is now true while an open waive-off request is in the approver's scope, and the inbox sends its rows at
	a count of 0. Everyone else must get exactly what they got before."""

	WHO = ("Meena", "Anil", "Nisha", "Sakshi", "Tara", "Kavita", "Sunil", "Olga", "Rohit", "Lena")

	def setUp(self):
		super().setUp()
		# a leaver: a login whose employee has left
		self.lena = W._person("Lena")
		frappe.db.set_value("Employee", self.lena["emp"], {"status": "Left", "relieving_date": "2026-01-01"})
		# ... who still holds the approver role (the hard case: a leaver nobody took the role away from)
		frappe.get_doc("User", self.lena["user"]).add_roles(aw.ROLE)
		frappe.clear_cache(user=self.lena["user"])
		frappe.db.commit()

	def tearDown(self):
		frappe.get_doc("User", self.lena["user"]).remove_roles(aw.ROLE)
		frappe.db.set_value("Employee", self.lena["emp"], {"status": "Active", "relieving_date": None})
		super().tearDown()

	def _read(self):
		calls = []
		for w in self.WHO:
			calls += [self.get(w, INBOX, rows_per_part=50), self.get(w, NAV)]
		got = _http(calls)
		out = {}
		for i, w in enumerate(self.WHO):
			ib, nv = got[2 * i], got[2 * i + 1]
			out[w] = {"inbox": ib, "nav": nv}
		return out

	def _flags(self, out):
		return {w: (json.loads(o["inbox"]["body"])["message"]["may_review"] if o["inbox"]["status"] == 200 else "HTTP%s" % o["inbox"]["status"],
		            json.loads(o["nav"]["body"])["message"]["may_review"] if o["nav"]["status"] == 200 else "HTTP%s" % o["nav"]["status"])
		        for w, o in out.items()}

	def test_only_the_people_who_decide_or_are_named_get_a_row_or_a_flag(self):
		before = self._read()
		flags_before = self._flags(before)
		# an ordinary request, decidable by Kavita and Sunil
		decidable = self.raised()
		# a request about Kavita, raised by her, and one she raised for Meena: not hers to decide
		W._charged_day(self.p["Kavita"]["emp"], W.DAY)
		about_kav = W._raise(self.p["Kavita"]["user"], self.p["Kavita"]["emp"], day=W.DAY, reason="Power cut at home")["name"]
		after = self._read()
		flags_after = self._flags(after)
		print("\nmay_review (inbox, nav) before -> after")
		for w in self.WHO:
			print("   %-7s %s -> %s" % (w, flags_before[w], flags_after[w]))
		names = [frappe.db.get_value("User", self.p[w]["user"], "full_name") for w in ("Meena", "Kavita")]
		for w in self.WHO:
			body = after[w]["inbox"]["body"] + after[w]["nav"]["body"]
			part = _part(after[w]["inbox"]["body"]) if after[w]["inbox"]["status"] == 200 else []
			rows = [r for p in part for r in (p.get("rows") or [])]
			if w in ("Kavita", "Sunil"):
				continue
			# nobody else is sent a row, a count, the id or a name from a waive-off request
			self.assertEqual(rows, [], "%s was sent waive-off rows" % w)
			for needle in (decidable, about_kav):
				self.assertNotIn(needle, body, "%s: request id in the body" % w)
			self.assertEqual(flags_after[w], flags_before[w], "%s: the menu flag changed" % w)
		# the approvers: Sunil decides Meena's and Kavita's, Kavita sees hers with the reason and cannot decide them
		sun = [r for p in _part(after["Sunil"]["inbox"]["body"]) for r in p["rows"]]
		self.assertEqual({r["name"]: r["can_decide"] for r in sun}, {decidable: True, about_kav: True})
		kav = {r["name"]: r for p in _part(after["Kavita"]["inbox"]["body"]) for r in p["rows"]}
		self.assertEqual(kav[about_kav]["can_decide"], False)
		self.assertIn("about you", kav[about_kav]["why"])
		self.assertEqual(kav[decidable]["can_decide"], True)
		# and the other company's approver and HR-of-the-other-company get nothing of it
		self.assertNotIn(decidable, after["Olga"]["inbox"]["body"] + after["Rohit"]["inbox"]["body"])

	# round 5 (engineer): the menu flag is now `waiver_open`; `may_review` keeps meaning "may call to_review"
	def test_an_approver_whose_only_open_requests_are_about_her_or_raised_by_her_keeps_the_menu_until_they_close(self):
		kav = self.p["Kavita"]
		k_inbox = lambda: _http([self.get("Kavita", INBOX, rows_per_part=50), self.get("Kavita", NAV)])
		ib, nv = k_inbox()
		control = (json.loads(ib["body"])["message"]["waiver_open"], json.loads(nv["body"])["message"]["waiver_open"])
		self.assertEqual(_part(ib["body"])[0]["rows"], [], "control: nothing open, no rows")
		W._charged_day(kav["emp"], W.DAY)
		about = W._raise(kav["user"], kav["emp"], day=W.DAY, reason="Power cut at home")["name"]
		raised = W._stored_request(employee=self.meena["emp"], attendance_date=W.DAY, status="Waiting",
		                           raised_by=kav["user"], raised_as="HR")
		frappe.db.commit()
		# Sunil is not in the picture: look only at Kavita
		ib, nv = k_inbox()
		part = _part(ib["body"])[0]
		rows = {r["name"]: r for r in part["rows"]}
		flags = (json.loads(ib["body"])["message"]["waiver_open"], json.loads(nv["body"])["message"]["waiver_open"])
		print("\nKavita: control flags %s, now %s; count %s; rows %s" % (control, flags, part["count"], [(r["can_decide"], r["why"][:40]) for r in rows.values()]))
		self.assertEqual(part["count"], 0)
		self.assertEqual(set(rows), {about, raised})
		self.assertTrue(all(r["can_decide"] is False for r in rows.values()))
		self.assertIn("This request is about you. You cannot decide it.", rows[about]["why"])
		self.assertIn("You raised this request yourself.", rows[raised]["why"])
		self.assertEqual(flags, (True, True))
		# deciding either, directly through the API, is refused and changes nothing
		for name in (about, raised):
			for approve in (1, 0):
				got = _http([self.send("Kavita", "POST", DECIDE, name=name, approve=approve, decline_reason="no")])[0]
				self.assertGreaterEqual(got["status"], 400, "%s approve=%s: %s" % (name, approve, got["body"][:200]))
				self.assertEqual(frappe.db.get_value(DT, name, "status"), "Waiting")
		# the request closes: the row and the menu go again
		frappe.db.set_value(DT, about, "status", "Withdrawn")
		frappe.db.set_value(DT, raised, "status", "Declined")
		frappe.db.commit()
		ib, nv = k_inbox()
		self.assertEqual(_part(ib["body"])[0]["rows"], [])
		self.assertEqual((json.loads(ib["body"])["message"]["waiver_open"], json.loads(nv["body"])["message"]["waiver_open"]), control)


class TestNoApproverMessage(Qa):
	def _raise_over_http(self):
		fid = W._upload(self.meena["user"])
		frappe.db.commit()
		got = _http([self.send("Meena", "POST", "/api/method/alvoraa_portal.attendance_waiver.raise_waiver", employee=self.meena["emp"],
		                       date=str(W.DAY), reason="Gate was shut", file_id=fid)])[0]
		msgs = json.loads(got["body"]).get("_server_messages") or "[]"
		said = " ".join(re.sub(r"<[^>]+>", "", json.loads(m).get("message", "")) for m in json.loads(msgs))
		return got["status"], said

	def test_nobody_to_decide_gives_the_plain_message_and_a_company_with_no_rule_set_gives_the_generic_one(self):
		holders = [self.p["Kavita"]["user"], self.p["Sunil"]["user"]]
		for u in holders:
			frappe.get_doc("User", u).remove_roles(aw.ROLE)
			frappe.clear_cache(user=u)
		try:
			status, said = self._raise_over_http()
			print("\nno approver: %s %r" % (status, said))
			self.assertGreaterEqual(status, 400)
			self.assertEqual(said.strip(), aw.NO_APPROVER)
			self.assertEqual(frappe.db.count(DT, {"employee": self.meena["emp"]}), 0)
			# no rule set at all: still the generic sentence, and it does not hint at approvers
			_switch(False)
			frappe.clear_cache()
			status, said = self._raise_over_http()
			print("no rule set: %s %r" % (status, said))
			self.assertGreaterEqual(status, 400)
			self.assertEqual(said.strip(), aw.GENERIC)
			self.assertEqual(frappe.db.count(DT, {"employee": self.meena["emp"]}), 0)
		finally:
			_switch(True)
			for u in holders:
				frappe.get_doc("User", u).add_roles(aw.ROLE)
				frappe.clear_cache(user=u)


class TestTheApprovalsPageStillLoads(Qa):
	"""The page reads may_review and, when true, also calls to_review and hr_groups for the whole page at once
	(portal.js apLoad, Promise.all). One refused call and the page says "Could not load this page". So a person told
	may_review = true must be allowed to call to_review."""

	TO_REVIEW = "/api/method/alvoraa_portal.attendance_correction.to_review"

	def _check(self, who):
		got = _http([self.get(who, INBOX, rows_per_part=5), self.get(who, self.TO_REVIEW, limit=100)])
		flag = json.loads(got[0]["body"])["message"]["may_review"]
		print("\n   %-7s may_review=%s  to_review -> HTTP %s" % (who, flag, got[1]["status"]))
		if flag:
			self.assertEqual(got[1]["status"], 200, "%s is told she may review, but to_review refuses her, so the Approvals page cannot load" % who)

	def test_the_approver_with_a_request_to_decide_can_load_the_approvals_page(self):
		self.raised()
		self._check("Kavita")

	def test_the_approver_with_only_her_own_request_can_load_the_approvals_page(self):
		kav = self.p["Kavita"]
		W._charged_day(kav["emp"], W.DAY)
		W._raise(kav["user"], kav["emp"], day=W.DAY, reason="Power cut at home")
		self._check("Kavita")


class TestWaiverOpenAndTheApprovalsPageForEveryone(Qa):
	"""Round 6. `waiver_open` drives the Approvals menu item; `may_review` is only "may call to_review". Over real
	HTTP, for every kind of person: who is told waiver_open, and whoever is told may_review can really call to_review."""

	WHO = ("Meena", "Anil", "Nisha", "Sakshi", "Tara", "Kavita", "Sunil", "Olga", "Rohit", "Lena")

	def setUp(self):
		super().setUp()
		self.lena = W._person("Lena")
		frappe.db.set_value("Employee", self.lena["emp"], {"status": "Left", "relieving_date": "2026-01-01"})
		frappe.get_doc("User", self.lena["user"]).add_roles(aw.ROLE)       # a leaver nobody took the role from
		frappe.clear_cache(user=self.lena["user"])
		frappe.db.commit()

	def tearDown(self):
		frappe.get_doc("User", self.lena["user"]).remove_roles(aw.ROLE)
		frappe.db.set_value("Employee", self.lena["emp"], {"status": "Active", "relieving_date": None})
		super().tearDown()

	def _read(self):
		calls = []
		for w in self.WHO:
			calls += [self.get(w, INBOX, rows_per_part=5), self.get(w, NAV),
			          self.get(w, "/api/method/alvoraa_portal.attendance_correction.to_review", limit=100)]
		got = _http(calls)
		out = {}
		for i, w in enumerate(self.WHO):
			ib, nv, tr = got[3 * i: 3 * i + 3]
			a, b = json.loads(ib["body"])["message"], json.loads(nv["body"])["message"]
			out[w] = {"inbox": (a["may_review"], a["waiver_open"]), "nav": (b["may_review"], b["waiver_open"]), "to_review": tr["status"]}
		return out

	def test_waiver_open_is_true_only_for_a_person_with_an_open_row_that_is_theirs_and_may_review_always_means_to_review_works(self):
		before = self._read()
		self.raised()                               # Meena's request, for Kavita and Sunil to decide
		W._charged_day(self.p["Kavita"]["emp"], W.DAY)
		W._raise(self.p["Kavita"]["user"], self.p["Kavita"]["emp"], day=W.DAY, reason="Power cut at home")
		after = self._read()
		print("\n   who      may_review,waiver_open (inbox)  nav        to_review  before-waiver_open")
		for w in self.WHO:
			print("   %-7s %-26s %-10s %-9s %s" % (w, after[w]["inbox"], after[w]["nav"], after[w]["to_review"], before[w]["inbox"][1]))
		for w in self.WHO:
			opens = after[w]["inbox"][1]
			self.assertEqual(after[w]["inbox"][1], after[w]["nav"][1], w + ": inbox and nav disagree on waiver_open")
			self.assertEqual(after[w]["inbox"][0], before[w]["inbox"][0], w + ": may_review changed")
			self.assertIs(before[w]["inbox"][1], False, w + ": waiver_open before any request")
			self.assertEqual(opens, w in ("Kavita", "Sunil"), "%s waiver_open=%s" % (w, opens))
			if after[w]["inbox"][0]:      # the page calls to_review for this flag: it must not be refused
				self.assertEqual(after[w]["to_review"], 200, "%s: may_review but to_review refuses" % w)
		# HR and other-company HR do review corrections, are not approvers, and are not told waiver_open
		self.assertEqual((after["Sakshi"]["inbox"], after["Sakshi"]["to_review"]), ((True, False), 200))
