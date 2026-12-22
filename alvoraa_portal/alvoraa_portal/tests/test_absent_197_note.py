"""Slice 197 (ALV-756): the note comes first, the normal save second, and nothing personal is logged
(AC-48 to 52, 56; SEC-6, PRIV-1, OPS-5, OPS-10)."""

from unittest import mock

import frappe
from frappe.model.document import Document

from alvoraa_portal.tests.fixtures_197 import LAST_WORKED, Base197

EXACT = ('Marked as left from the Absent without leave list. Last working day: 07 Dec 2026. '
         'Confirmed by HR: "I confirm the written notices were sent and the waiting time is over."')


class Note197(Base197):
	# AC-48
	def test_exact_text_and_who(self):
		p = self.listed("Anil")
		self.call(self.conf_user, p)
		rows = self.notes(p)
		self.assertEqual(len(rows), 1)
		self.assertEqual(rows[0].content, EXACT)
		self.assertEqual(rows[0].owner, self.conf_user)
		for banned in ("absconded", "reason", "days"):
			self.assertNotIn(banned, rows[0].content.lower().replace("working day", ""))

	# AC-49
	def test_note_fails_nothing_saved(self):
		p = self.listed("Anil")
		with mock.patch.object(Document, "add_comment", side_effect=RuntimeError("note broke")):
			with self.assertRaises(RuntimeError):
				self.call(self.conf_user, p)
		s = self.status(p)
		self.assertEqual((s.status, s.relieving_date), ("Active", None))

	# AC-50
	def test_refused_save_leaves_no_note(self):
		p = self.listed("Meena")
		self.kit.employee("R1", reports_to=p)
		real = frappe.db.count
		seen = []

		def count(doctype, *a, **k):
			if doctype == "Employee" and not seen and "reports_to" in (a[0] if a else k.get("filters") or {}):
				seen.append(1)
				return 0
			return real(doctype, *a, **k)

		frappe.db.savepoint("n197")
		with mock.patch.object(frappe.db, "count", side_effect=count):
			self.refused(self.conf_user, p)
		frappe.db.rollback(save_point="n197")      # what a failed request does
		self.assert_untouched(p)

	# AC-51, as a proxy: the real chain commits INSIDE `doc.save()` when a signed-in person is signed out.
	# What that commit would keep is what the row holds at that moment: so at the moment ERPNext switches
	# the login off, the note and the Left status must both already be written.
	def test_note_and_left_are_written_before_the_login_step(self):
		from erpnext.setup.doctype.employee.employee import Employee

		p = self.listed("Anil")
		seen = {}
		real = Employee.update_user_status

		def spy(doc):
			seen["note"] = len(self.notes(p))
			seen["status"] = frappe.db.get_value("Employee", p, "status")
			return real(doc)

		with mock.patch.object(Employee, "update_user_status", spy):
			self.call(self.conf_user, p)
		self.assertEqual(seen, {"note": 1, "status": "Left"})

	# AC-56, OPS-5, OPS-10
	def test_nothing_personal_in_logs(self):
		p = self.listed("Zorbaz")
		name = frappe.db.get_value("Employee", p, "employee_name")
		lines = []
		with mock.patch("hrms.alvoraa_hr_core.access.security_logger") as lg:
			lg.return_value.warning.side_effect = lambda m: lines.append(m)
			self.refused(self.conf_user, p, confirmed=0)
			self.refused(self.conf_user, "HR-EMP-NOPE-197")
			self.refused(self.conf_user, p, day_="2027-01-01")
		self.assertEqual(len(lines), 3)
		self.assertFalse([m for m in lines if name in m or "Zorbaz" in m])
		self.assertTrue(all(p in m or "NOPE" in m for m in lines), "the id is in the line")
		# a crash after Left was written, with the login still on: the error log names the id and the company,
		# never the person
		def save_then_crash(*a, **k):
			frappe.db.set_value("Employee", p, "status", "Left")
			raise RuntimeError("save broke for Zorbaz")

		with mock.patch.object(frappe, "log_error") as log:
			with mock.patch.object(Document, "save", side_effect=save_then_crash):
				with self.assertRaises(RuntimeError):
					self.call(self.conf_user, p)
		title, message = log.call_args.kwargs["title"], log.call_args.kwargs["message"]
		self.assertIn(p, message)
		self.assertIn(self.kit.company, message)
		self.assertNotIn("Zorbaz", title + message)
		self.assertTrue(log.call_args.kwargs.get("defer_insert"), "the row must survive the rollback")
