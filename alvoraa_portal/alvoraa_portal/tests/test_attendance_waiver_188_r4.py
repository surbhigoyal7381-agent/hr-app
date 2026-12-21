"""Slice 188 round 4 QA: the skip-level manager with the access a real one has, over real HTTP. Made-up people only."""
import json
import re

import frappe

from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal.tests import test_attendance_waiver_188 as W
from alvoraa_portal.tests.test_attendance_waiver_188_qa import DT, Qa, _http

setUpModule = W.setUpModule


class TestSkipLevelWithRealAccess(Qa):
	"""The test site's skip-level manager (Nisha) cannot read Attendance rows: an Employee user permission
	restricts, and the stock one goes to the DIRECT manager only. A tenant gives a skip-level manager a User Permission
	on her reports. Here she gets one on Meena, so she really can open Meena's month, then we read what she is sent."""

	def setUp(self):
		super().setUp()
		self.up = frappe.get_doc({"doctype": "User Permission", "user": self.p["Nisha"]["user"], "allow": "Employee",
		                          "for_value": self.meena["emp"], "apply_to_all_doctypes": 1}).insert(ignore_permissions=True).name
		frappe.clear_cache(user=self.p["Nisha"]["user"])
		frappe.db.commit()

	def tearDown(self):
		frappe.delete_doc("User Permission", self.up, ignore_permissions=True, force=True)
		frappe.clear_cache(user=self.p["Nisha"]["user"])
		frappe.db.commit()
		super().tearDown()

	def _month(self, who):
		got = _http([self.get(who, "/api/method/alvoraa_portal.attendance_correction.month", year=W.DAY.year, month=W.DAY.month,
		                       employee=self.meena["emp"])])[0]
		return got["status"], got["body"] if got["status"] != 200 else None, got

	def test_a_skip_level_manager_with_real_access_reads_the_month_and_is_told_nothing_about_a_waive_off(self):
		waived = self.raised()
		W._approve(waived)
		W._charged_day(self.meena["emp"], W.DAY2)
		waiting = W._raise(self.meena["user"], self.meena["emp"], day=W.DAY2, reason="Gate was shut again")["name"]
		approver_name = frappe.db.get_value("User", self.p["Kavita"]["user"], "full_name")
		self.assertIn("Waived by", frappe.db.get_value("Attendance", self.att, "alvoraa_rules_why"), "control: the sentence is stored")
		calls = [self.get(w, "/api/method/alvoraa_portal.attendance_correction.month", year=W.DAY.year, month=W.DAY.month,
		                  employee=self.meena["emp"]) for w in ("Nisha", "Anil", "Sakshi", "Meena")]
		got = dict(zip(("Nisha", "Anil", "Sakshi", "Meena"), _http(calls)))
		for w, g in got.items():
			self.assertEqual(g["status"], 200, "%s: %s" % (w, g["body"][:150]))
		body = {w: json.loads(g["body"])["message"] for w, g in got.items()}
		nisha_text = got["Nisha"]["body"]
		# her access is real: the day rows are there, with the engine's own judgement of an ordinary day
		days = {d["date"]: d for d in body["Nisha"]["days"]}
		self.assertTrue(days[str(W.DAY)]["attendance"], "she cannot read the attendance row, so this proves nothing")
		self.assertIn("rules_why", days[str(W.DAY2)])
		# ... and nothing of the waive-off in any key or value
		stripped = nisha_text.replace('"waivers"', '"w"').replace('"waived_days":0', '"n":0')      # the key names, and the zero count
		print("\nskip-level body: %d bytes; waivers.days keys per day: %s; totals: %s" % (
			len(nisha_text), sorted({k for v in body["Nisha"]["waivers"]["days"].values() for k in v}), body["Nisha"]["waivers"].get("totals")))
		for needle in (approver_name, waived, waiting, "Waived by", "Gate was shut", "Declined", "Withdrawn"):
			self.assertNotIn(needle, nisha_text, "skip-level body carries %r" % needle)
		self.assertIsNone(re.search(r"waive", stripped, re.I), re.findall(r".{30}waive.{30}", stripped, re.I)[:3])
		self.assertEqual(body["Nisha"]["waivers"]["totals"].get("waived_days", 0), 0)
		self.assertFalse([d for d, v in body["Nisha"]["waivers"]["days"].items() if "request" in v or "ask" in v])
		# the people who ARE told still are
		for w in ("Anil", "Sakshi", "Meena"):
			self.assertIn(waived, got[w]["body"], "%s lost the request" % w)
		self.assertIn("Waived by", got["Sakshi"]["body"])
		self.assertIn("Waived by", got["Meena"]["body"])
		self.assertEqual(body["Anil"]["waivers"]["totals"]["waived_days"], 1)

	def test_the_other_doors_a_skip_level_manager_has_carry_nothing_either(self):
		waived = self.raised()
		W._approve(waived)
		calls = [self.get("Nisha", "/api/method/alvoraa_portal.inbox_api.get_inbox"),
		         self.get("Nisha", "/api/method/alvoraa_portal.attendance_waiver.waivers", name=waived),
		         self.get("Nisha", "/api/method/alvoraa_portal.attendance_waiver.waivers"),
		         self.get("Nisha", "/api/resource/" + DT),
		         self.get("Nisha", "/api/resource/Notification Log", fields=json.dumps(["subject", "email_content"]), limit_page_length=50),
		         self.get("Nisha", "/api/resource/Attendance/" + self.att)]
		got = _http(calls)
		approver_name = frappe.db.get_value("User", self.p["Kavita"]["user"], "full_name")
		names = ("inbox", "waivers(name)", "waivers()", "REST waiver list", "REST notification log", "REST attendance row")
		for n, g in zip(names, got):
			print("\n   %-22s status=%s bytes=%d waive-mentions=%d" % (n, g["status"], len(g["body"]), len(re.findall(r"waive", g["body"], re.I))))
		for n, g in zip(names[:5], got[:5]):
			self.assertNotIn(waived, g["body"], n)
			self.assertNotIn("Gate was shut", g["body"], n)
		self.assertNotEqual(got[1]["status"], 200, "she opened the request card by name")
		# what the stored sentence says, read straight off the row by REST: reported, not asserted
		row = json.loads(got[5]["body"]).get("data", {}) if got[5]["status"] == 200 else {}
		print("   REST attendance row readable by her: %s; alvoraa_rules_why mentions approver: %s" % (
			got[5]["status"], approver_name in str(row.get("alvoraa_rules_why"))))


class SeedR4(Qa):
	"""Browser data (skipped unless W188_SEED is set): a waived day where a mark came back, a decidable request, one the
	approver raised herself for Meena, one about the approver. It does not clean up; the next 188 run does."""

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.commit()

	def test_seed_r4(self):
		import os

		from frappe.utils import add_days, now_datetime
		from frappe.utils.password import update_password

		path = os.environ.get("W188_SEED")
		if not path:
			self.skipTest("seed only on request")
		kav, meena = self.p["Kavita"], self.meena
		d_ret, d_ask, d_raised = (add_days(W.DAY, -1), add_days(W.DAY, -2), add_days(W.DAY, -3))
		for d in (d_ret, d_ask, d_raised):
			W._charged_day(meena["emp"], d)
		W._stored_request(employee=meena["emp"], attendance_date=d_ret, status="Waived", raised_by=self.p["Anil"]["user"],
		                  raised_as="Manager", charged_reds=0, charged_quarters=1, decided_by=kav["user"], decided_on=now_datetime())
		from alvoraa_portal.payroll_rules_apply import evaluate_attendance
		evaluate_attendance(frappe.db.get_value("Attendance", {"employee": meena["emp"], "attendance_date": d_ret}))
		W._raise(meena["user"], meena["emp"], day=d_ask, reason="Gate was shut")
		W._stored_request(employee=meena["emp"], attendance_date=d_raised, status="Waiting", raised_by=kav["user"], raised_as="HR")
		W._charged_day(kav["emp"], W.DAY)
		W._raise(kav["user"], kav["emp"], day=W.DAY, reason="Power cut at home")
		pw = frappe.generate_hash(length=14)
		for p in self.p.values():
			update_password(p["user"], pw)
		frappe.db.commit()
		frappe.cache.delete_keys("*")
		with open(path, "w") as f:
			json.dump({"pw": pw, "days": {"ret": str(d_ret), "ask": str(d_ask), "raised": str(d_raised), "own": str(W.DAY)}}, f)


class TestNoEligibleApprover(Qa):
	def test_with_nobody_to_decide_the_person_is_told_to_ask_hr_and_the_api_still_refuses(self):
		from alvoraa_portal import attendance_correction as ac
		holders = [self.p["Kavita"]["user"], self.p["Sunil"]["user"]]
		for u in holders:
			frappe.get_doc("User", u).remove_roles(aw.ROLE)
			frappe.clear_cache(user=u)
		try:
			mine = W._as(self.meena["user"], ac.month, year=W.DAY.year, month=W.DAY.month)["waivers"]["days"][str(W.DAY)]
			self.assertEqual(mine.get("ask"), {"why": "no_approver"})
			for who in ("Anil", "Sakshi"):
				theirs = W._as(self.p[who]["user"], ac.month, year=W.DAY.year, month=W.DAY.month,
				               employee=self.meena["emp"])["waivers"]["days"][str(W.DAY)]
				self.assertNotEqual((theirs.get("ask") or {}).get("why"), "no_approver", who + " got the employee's line")
			fid = W._upload(self.meena["user"])
			frappe.db.commit()
			got = _http([self.send("Meena", "POST", "/api/method/alvoraa_portal.attendance_waiver.raise_waiver", employee=self.meena["emp"],
			                       date=str(W.DAY), reason="Gate was shut", file_id=fid)])[0]
			said = re.sub(r"<[^>]+>", "", json.loads(got["body"]).get("_server_messages", got["body"]))[:200]
			print("\nraise with nobody to decide: status=%s said=%s" % (got["status"], said))
			self.assertGreaterEqual(got["status"], 400)
			self.assertEqual(frappe.db.count(DT, {"employee": self.meena["emp"]}), 0)
		finally:
			for u in holders:
				frappe.get_doc("User", u).add_roles(aw.ROLE)
				frappe.clear_cache(user=u)
