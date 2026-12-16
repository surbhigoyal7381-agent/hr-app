"""ALV-659 with ALV-657: pressing Change monthly amount on a loss recovery that came in through the old-balances workbook.

ALV-657 keeps such a row as a Draft Additional Salary (with a batch id, hidden from everyone) until the second person
confirms, and `guard_batch_row` refuses a save of a batch row unless an import flag is set. This module records what
659's button really does with a CONFIRMED row, and what it shows of a row still waiting.
"""

import frappe
from frappe.utils import add_months, get_last_day, getdate

from alvoraa_portal import advance_change as ac
from alvoraa_portal import advance_loans as al
from alvoraa_portal import advance_opening as ao
from alvoraa_portal.tests import test_advance_opening_174 as m
from alvoraa_portal.tests import test_old_balances_657 as ob

AS = "Additional Salary"
NOTE = "Agreed by Mr Rao on 5 Dec"


class TestChangeOnAnImportedLossRecovery(ob.OldBalancesCase):
	def live_loss_row(self):
		batch, _res = self.sent_batch(loss=[self.loss(1, monthly=1500, left=4)])
		res = self.confirm(batch, 6000)
		self.assertTrue(res["ok"], res)
		frappe.db.commit()
		row = frappe.get_doc(AS, {"employee": self.w.pool[1], "salary_component": ao.LOSS_COMPONENT})
		self.assertEqual((row.docstatus, row.get(al.O_BATCH), row.get(al.O_STATE)), (1, batch, "Live"))
		return batch, row

	def test_a_confirmed_loss_recovery_can_be_changed_and_the_new_rows_carry_no_batch(self):
		batch, row = self.live_loss_row()
		frappe.set_user(self.w.hr_user)
		out = ac.change(AS, row.name, NOTE, months=6)                      # 6,000 over 6 months: 1,000 a month (lower)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(AS, row.name, "disabled"), 1)
		new = frappe.get_doc(AS, out["new_row"])
		self.assertEqual((new.docstatus, new.amount, new.is_recurring, new.disabled), (1, 1000, 1, 0))
		self.assertFalse(new.get(al.O_BATCH) or new.get(al.O_STATE) or new.get(al.O_NOTE))
		# the old row keeps its batch id: 657's own records still point at it
		self.assertEqual(frappe.db.get_value(AS, row.name, al.O_BATCH), batch)
		live = frappe.get_all(AS, filters={"employee": self.w.pool[1], "salary_component": ao.LOSS_COMPONENT, "docstatus": 1, "disabled": 0})
		self.assertEqual([r.name for r in live], [new.name])

	def test_a_loss_recovery_still_waiting_for_its_second_person_gets_the_same_sentence_as_a_missing_name(self):
		"""F8: HR cannot see a pending row, so it must not learn from 659 that one exists."""
		batch, _res = self.sent_batch(loss=[self.loss(1, monthly=1500, left=4)])
		(pending,) = self.drafts(batch)
		frappe.set_user(self.w.hr_user)
		for call in (lambda: ac.preview(AS, pending.name, months=6), lambda: ac.change(AS, pending.name, NOTE, months=6)):
			with self.assertRaises(frappe.PermissionError) as cm:
				call()
			self.assertEqual(str(cm.exception), ac.NOT_YOURS)
		with self.assertRaises(frappe.PermissionError) as cm:
			ac.preview(AS, "HR-ADS-NOPE", months=6)
		self.assertEqual(str(cm.exception), ac.NOT_YOURS)            # the same words as a name that does not exist
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(AS, pending.name, "docstatus"), 0)
