"""Slice 100 (ALV-585), round 5: the review's F5 (an orphan copy keeps the invite's bytes alive), F4 (a
replacement keeps who verified the earlier copy) and the off-state count of the document chase (AC-113).
Synthetic people only. Written by the engineer, not the test engineer."""
import json
from unittest import mock

import frappe
from frappe.utils import today

from alvoraa_portal.tests.test_slice_100_documents import TYPE, _Slice100, ed


class TestSlice100Round5(_Slice100):
	def test_slice100_f5_a_type_already_verified_stores_no_file_at_all(self):
		self._a_row(status="Verified", attachment="/private/files/already-there.pdf")
		sub, _inv = self._invite_with_file()
		self._link(sub)
		self.assertEqual(self._copy_row(), [], "F5: a File was stored for a row that was already held; "
		                 "it shares the invite's bytes and no row holds it, so the invite's delete frees nothing")

	def test_slice100_f5_a_type_already_received_stores_no_file_at_all(self):
		self._a_row(status="Received", attachment="/private/files/already-there.pdf")
		sub, _inv = self._invite_with_file()
		self._link(sub)
		self.assertEqual(self._copy_row(), [])

	def test_slice100_f5_an_open_row_still_gets_its_copy(self):
		"""Control: the order change must not stop the ordinary copy."""
		self._a_row(status="Pending")
		sub, _inv = self._invite_with_file()
		self._link(sub)
		self.assertEqual(len(self._copy_row()), 1)

	def test_slice100_f4_a_replacement_keeps_who_verified_the_earlier_copy(self):
		name = self._a_row(status="Expired", attachment="/private/files/old.pdf")
		frappe.db.set_value("Employee Document", name, {"verified_by": "Administrator", "verified_on": "2026-01-05"})
		ed.attach_document(name, "/private/files/new.pdf", self.employee, previous={"file": "F-1", "replaced_on": today()})
		row = frappe.db.get_value("Employee Document", name, ["earlier_copies", "verified_by", "status"], as_dict=True)
		kept = json.loads(row.earlier_copies)[0]
		self.assertEqual((kept["verified_by"], kept["verified_on"]), ("Administrator", "2026-01-05"))
		self.assertEqual((row.verified_by, row.status), (None, "Received"), "the live row is still cleared")

	def test_slice100_ac113_the_switched_off_chase_counts_and_sends_nothing(self):
		self._a_row(status="Pending")
		frappe.db.set_default(ed.CHASE_KEY, "0")
		with mock.patch.object(ed, "feature_enabled", return_value=True), \
				mock.patch("frappe.sendmail") as mail:
			out = ed.chase_documents()
		mail.assert_not_called()
		self.assertIn("skipped", out)
		self.assertIsInstance(out["documents"], int)
		self.assertIsInstance(out["people"], int)
