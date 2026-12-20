"""Slice 188 round 3 QA: B1b attacked again over real HTTP, with every spelling and route. Made-up people only."""
import base64

import frappe

from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal.tests import test_attendance_waiver_188 as W
from alvoraa_portal.tests.test_attendance_waiver_188_qa import DT, Qa, _http, _res

setUpModule = W.setUpModule

WIDE = "".join(chr(ord(c) + 0xFEE0) if c.isalpha() else c for c in DT)      # full-width letters
SPELLINGS = {
	"lower": DT.lower(), "upper": DT.upper(), "mixed": "alvoraa" + DT[7:-6] + "waiver",
	"trailing space": DT + " ", "leading space": " " + DT, "doubled inner space": DT.replace(" ", "  "),
	"tab": DT.replace(" ", "\t"), "newline": DT.replace(" ", "\n"), "no-break space": DT.replace(" ", "\u00a0"),
	"full-width letters": WIDE, "zero-width space": DT[:7] + "\u200b" + DT[7:], "trailing newline": DT + "\n",
}


class TestB1bEverySpellingEveryRoute(Qa):
	def _own_files(self, who, n):
		return [W._upload(self.p[who]["user"]) for _ in range(n)]

	def test_a_colleague_cannot_attach_a_file_to_a_request_by_any_spelling_on_any_route(self):
		name = self.raised()
		first = frappe.db.get_value("File", {"attached_to_doctype": DT, "attached_to_name": name}, "name")
		tara = self.p["Tara"]["user"]
		calls, label = [], []

		def add(lbl, c):
			calls.append(c)
			label.append(lbl)
		for sp, v in SPELLINGS.items():
			for target in (name, "WVR-99999"):
				f = W._upload(tara)
				add("PUT %s -> %s" % (sp, target), self.send("Tara", "PUT", _res("File/" + f), attached_to_doctype=v,
				    attached_to_name=target, attached_to_field="reason", is_private=len(label) % 2))
				f = W._upload(tara)
				add("set_value %s -> %s" % (sp, target), self.send("Tara", "POST", "/api/method/frappe.client.set_value", doctype="File",
				    name=f, fieldname={"attached_to_doctype": v, "attached_to_name": target, "file_name": "renamed.jpg"}))
				add("insert %s -> %s" % (sp, target), self.send("Tara", "POST", "/api/method/frappe.client.insert", doc={
					"doctype": "File", "file_name": "i.jpg", "attached_to_doctype": v, "attached_to_name": target,
					"attached_to_field": "reason", "is_private": len(label) % 2, "content": W._b64(W._jpeg(40, 30)), "decode": 1}))
				add("upload_file %s -> %s" % (sp, target), {"token": self.token("Tara"), "method": "POST",
				    "path": "/api/method/upload_file", "form": {"doctype": v, "docname": target, "is_private": str(len(label) % 2),
				    "file_name": "u.jpg"}, "file": W._b64(W._jpeg(40, 30))})
		got = _http(calls)
		frappe.db.commit()
		rows = frappe.get_all("File", filters={"owner": tara}, fields=["name", "attached_to_doctype", "attached_to_name"])
		on_waivers = [r for r in rows if (r.attached_to_doctype or "").strip().lower() == DT.lower()]
		accepted = [(l, g["status"]) for l, g in zip(label, got) if g["status"] < 400]
		print("\nroutes tried: %d; answered below 400: %d; Tara's files now on a waiver request: %d" % (len(calls), len(accepted), len(on_waivers)))
		for l, s in accepted:
			print("   accepted:", l, s)
		self.assertEqual(on_waivers, [], "Tara's files ended up on a waiver request: %s" % on_waivers)
		self.assertEqual(frappe.db.count("File", {"attached_to_doctype": DT, "attached_to_name": name}), 1)
		self.assertEqual(frappe.db.get_value("File", first, "owner"), self.meena["user"])
		# the approver still sees Meena's file and can approve
		card = W._as(self.p["Kavita"]["user"], aw.waivers, name=name)
		self.assertTrue(card.get("has_file"))
		W._open(self.p["Kavita"]["user"], name)
		self.assertEqual(W._decide(self.p["Kavita"]["user"], name).get("status"), "Waived")


class TestSkipLevelSeesNothingAboutAWaiver(Qa):
	"""Owner decision 20 Dec: only the person, the direct manager, HR and the approver get any waive-off state."""

	def setUp(self):
		super().setUp()
		# The fixture sets reports_to without the User Permission a real Employee save gives the direct manager, so
		# Anil could not read the Attendance row and the control below failed on a clean site (QA, 20 Dec).
		self.up = frappe.get_doc({"doctype": "User Permission", "user": self.p["Anil"]["user"], "allow": "Employee",
		                          "for_value": self.meena["emp"], "apply_to_all_doctypes": 1}).insert(ignore_permissions=True).name
		frappe.clear_cache(user=self.p["Anil"]["user"])

	def tearDown(self):
		frappe.delete_doc("User Permission", self.up, ignore_permissions=True, force=True)
		super().tearDown()

	def _month(self, who):
		from alvoraa_portal import attendance_correction as ac
		return W._as(self.p[who]["user"], ac.month, year=W.DAY.year, month=W.DAY.month, employee=self.meena["emp"])

	def test_the_payload_for_a_skip_level_manager_carries_no_waived_count_and_no_waived_by_sentence(self):
		name = self.raised()
		W._approve(name)
		day = str(W.DAY)
		# control: the four who may know do get the count and the sentence
		for who in ("Anil", "Sakshi"):      # the approver opens the card, not the month
			m = self._month(who)
			self.assertEqual(m["waivers"]["totals"]["waived_days"], 1, who)
			row = [d for d in m["days"] if d["date"] == day][0]
			self.assertIn("Waived by", row.get("rules_why", ""), who)
		from alvoraa_portal import attendance_correction as ac
		own = W._as(self.p["Meena"]["user"], ac.month, year=W.DAY.year, month=W.DAY.month)
		self.assertEqual(own["waivers"]["totals"]["waived_days"], 1)
		self.assertIn("Waived by", [d for d in own["days"] if d["date"] == day][0].get("rules_why", ""))
		# the skip-level manager: marks stay, nothing else
		m = self._month("Nisha")
		self.assertEqual(m["waivers"]["totals"]["waived_days"], 0)
		self.assertNotIn("Waived by", str(m))
		self.assertNotIn("request", m["waivers"]["days"][day])
		self.assertIn("reds", m["waivers"]["days"][day])          # the marks themselves are still there

	def test_the_stored_waived_by_sentence_is_taken_out_for_a_viewer_who_can_read_the_row_but_is_not_told(self):
		"""In this fixture the skip-level manager cannot read Attendance rows at all. A tenant that lets some role read
		them would show her the stored sentence, so the read is opened here to prove the sentence is cut."""
		from unittest import mock
		name = self.raised()
		W._approve(name)
		day = str(W.DAY)
		real = frappe.get_list
		with mock.patch("frappe.get_list", lambda *a, **k: real(*a, **{**k, "ignore_permissions": True})):
			row = [d for d in self._month("Nisha")["days"] if d["date"] == day][0]
			control = [d for d in self._month("Anil")["days"] if d["date"] == day][0]
		self.assertIn("Waived by", control.get("rules_why", ""))
		self.assertNotIn("Waived by", row.get("rules_why", ""))
		self.assertEqual(aw.without_waiver_note("Late by 40 minutes. Waived by Kavita I. on 14 Dec 2026: removed 1 red and 2 quarters."),
		                 "Late by 40 minutes.")

	def test_the_stored_sentence_on_the_attendance_row_is_not_changed(self):
		name = self.raised()
		W._approve(name)
		self.assertIn("Waived by", frappe.db.get_value("Attendance", self.att, "alvoraa_rules_why"))
