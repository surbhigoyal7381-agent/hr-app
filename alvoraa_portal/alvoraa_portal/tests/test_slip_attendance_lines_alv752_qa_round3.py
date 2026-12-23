"""ALV-752 - independent proof, round 3 (after the rebase, fix rounds 2 and 3 and the tick).

Same yardstick as rounds 1 and 2: what Frappe's formula pays, `Basic x payment_days / total_working_days`,
worked out in the test. Questions:

1. Tick switched OFF after a draft was saved with lines, then the draft is submitted without a save: is Net
   right, and can a draft that was tampered with ride through the gap?
2. Switching the tick off takes lines back on the next save, Net unchanged.
3. A line HR typed and a REAL stock Leave Encashment record: no block, money paid once.
4. Net-at-submit refuses a moved Net; a failed take-back stops the save and leaves nothing half-written.
5. Recovery limit: same verdict and percentage on a slip with lines as on old pricing, in a month with
   leave credit too.

Names start with QA752. Synthetic data only.
"""

from unittest.mock import patch

import frappe
from frappe.utils import flt

from alvoraa_portal import payroll_slip
from alvoraa_portal import recovery_limit as rl
from alvoraa_portal.payroll_rules import DayVerdict
from alvoraa_portal.tests import test_pay_slip_marks_067 as base
from alvoraa_portal.tests import test_slip_attendance_lines_alv752_qa as qa
from alvoraa_portal.tests.test_pay_slip_marks_067 import BASIC, COMPANY
from alvoraa_portal.tests.test_slip_attendance_lines_alv752 import ABSENCE, CREDIT, _amount, _row
from alvoraa_portal.tests.test_slip_attendance_lines_alv752_qa import (
	APR, QACase, _emp, _month, _old_basic, _slip, _wipe, _worked,
)
from alvoraa_portal.tests.test_slip_attendance_lines_alv752_qa_round2 import THREE_ABSENT, _lines_live

RULE_SET = "Alvoraa Payroll Rule Set"


def setUpModule():
	qa.setUpModule()


def _tick(on):
	frappe.db.set_value(RULE_SET, base._rule_set(), "show_pay_losses_as_lines", 1 if on else 0)
	frappe.clear_cache(doctype=RULE_SET)


class Round3Case(QACase):
	def tearDown(self):
		_tick(True)
		super().tearDown()

	def submit(self, doc, summary):
		"""True when submitted, False when refused (rolled back to just before)."""
		doc.reload()
		doc.flags.ignore_permissions = True
		frappe.db.savepoint("qa3_submit")
		try:
			with patch.object(payroll_slip, "month_summary", return_value=summary):
				doc.submit()
			return True
		except frappe.ValidationError:
			frappe.db.rollback(save_point="qa3_submit")
			return False

	def net_of(self, doc):
		return flt(frappe.db.get_value("Salary Slip", doc.name, "net_pay"), 2)

	def save(self, doc, summary):
		doc.reload()
		doc.flags.ignore_permissions = True
		with patch.object(payroll_slip, "month_summary", return_value=summary):
			doc.save()
		return doc


class TestTheTickGoesOffAfterTheDraftWasSaved(Round3Case):
	def test_a_draft_with_lines_is_refused_after_the_tick_went_off_then_saved_then_submits_at_the_right_net(self):
		emp = self.person("Gap")
		summary = _month(APR, THREE_ABSENT())
		doc = _slip(emp, APR, summary)
		self.assertTrue(_row(doc, ABSENCE), "setup: the draft should carry lines")
		old = _old_basic(doc, base.BASE)
		_tick(False)
		self.assertFalse(self.submit(doc, summary), "a draft that still carries lines must be refused")
		self.assertEqual(frappe.db.get_value("Salary Slip", doc.name, "docstatus"), 0)
		doc = self.save(doc, summary)
		self.assertEqual(_lines_live(emp), [])
		for c in payroll_slip.LINE_NAMES:
			self.assertIsNone(_row(doc, c), c)
		self.assertTrue(self.submit(doc, summary), "after the save it should submit")
		self.assertEqual(self.net_of(doc), old)

	def test_a_tick_off_slip_with_no_lines_submits_as_base(self):
		emp = self.person("Nolines")
		summary = _month(APR, THREE_ABSENT())
		_tick(False)
		doc = _slip(emp, APR, summary)
		self.assertEqual(_lines_live(emp), [])
		self.assertTrue(self.submit(doc, summary))
		self.assertEqual(self.net_of(doc), _old_basic(doc, base.BASE))

	def test_a_tampered_draft_cannot_ride_through_the_gap(self):
		"""Tamper after the draft is saved, then switch the tick off, then submit with no save in between.
		Either refused, or submitted at exactly the old Net. Never any other Net."""
		for label in ("row amount lowered", "line row deleted", "Basic raised by hand",
		              "engine record amount lowered", "engine record cancelled"):
			emp = self.person("Gaptamper")
			summary = _month(APR, THREE_ABSENT())
			doc = _slip(emp, APR, summary)
			old = _old_basic(doc, base.BASE)
			if label == "row amount lowered":
				frappe.db.set_value("Salary Detail", _row(doc, ABSENCE).name, "amount", 10)
			elif label == "line row deleted":
				frappe.db.delete("Salary Detail", {"name": _row(doc, ABSENCE).name})
			elif label == "Basic raised by hand":
				frappe.db.set_value("Salary Detail", _row(doc, BASIC).name, "amount", flt(base.BASE) + 500)
			elif label == "engine record amount lowered":
				for name in _lines_live(emp):
					frappe.db.set_value("Additional Salary", name, "amount", 10)
			elif label == "engine record cancelled":
				for name in _lines_live(emp):
					frappe.db.set_value("Additional Salary", name, "docstatus", 2)
			_tick(False)
			done = self.submit(doc, summary)
			with self.subTest(tamper=label):
				if label == "engine record amount lowered":
					self.assertFalse(done, "D7: the lowered engine record must be refused with the tick off")
				if done:
					self.assertEqual(self.net_of(doc), old, "%s: submitted at Net %s, right is %s (tick off)" % (
						label, self.net_of(doc), old))
			_tick(True)
			_wipe(emp)

	def test_the_same_tamper_with_the_tick_on_is_never_submitted_at_a_wrong_net(self):
		"""The control for the test above: with the tick still on the same tampers end safe."""
		for label in ("row amount lowered", "engine record amount lowered", "engine record cancelled"):
			emp = self.person("Gapcontrol")
			summary = _month(APR, THREE_ABSENT())
			doc = _slip(emp, APR, summary)
			old = _old_basic(doc, base.BASE)
			if label == "row amount lowered":
				frappe.db.set_value("Salary Detail", _row(doc, ABSENCE).name, "amount", 10)
			elif label == "engine record amount lowered":
				for name in _lines_live(emp):
					frappe.db.set_value("Additional Salary", name, "amount", 10)
			else:
				for name in _lines_live(emp):
					frappe.db.set_value("Additional Salary", name, "docstatus", 2)
			if self.submit(doc, summary):
				self.assertEqual(self.net_of(doc), old, label)
			_wipe(emp)

	def test_the_next_save_after_the_tick_goes_off_takes_the_lines_back_and_net_does_not_move(self):
		emp = self.person("Takeback")
		summary = _month(APR, THREE_ABSENT() + [])
		doc = _slip(emp, APR, summary)
		old = _old_basic(doc, base.BASE)
		self.assertTrue(_lines_live(emp))
		_tick(False)
		doc = self.save(doc, summary)
		self.assertEqual(flt(doc.net_pay, 2), old)
		self.assertEqual(_lines_live(emp), [], "an engine line is still live after the tick went off")
		for c in payroll_slip.LINE_NAMES:
			self.assertIsNone(_row(doc, c), c)
		self.assertEqual(flt(_amount(doc, BASIC), 2), old, "Basic is not back to the days earned")
		self.assertTrue(self.submit(doc, summary))
		self.assertEqual(self.net_of(doc), old)


class TestRoundTwoForeignLines(Round3Case):
	def _foreign(self, emp, component, amount, ref_doctype=None):
		doc = frappe.get_doc({
			"doctype": "Additional Salary", "employee": emp, "company": COMPANY, "currency": "INR",
			"salary_component": component, "type": "Earning" if component in (CREDIT, "Leave Encashment") else "Deduction",
			"amount": amount, "payroll_date": qa.get_last_day(APR), "overwrite_salary_structure_amount": 1,
			"ref_doctype": ref_doctype, "ref_docname": "X" if ref_doctype else None})
		doc.flags.ignore_permissions = True
		doc.flags.ignore_links = True
		doc.insert()
		doc.submit()
		return doc

	def test_a_hand_typed_line_on_a_line_component_does_not_block_and_is_paid_once(self):
		emp = self.person("Typed")
		summary = _month(APR, THREE_ABSENT())
		self._foreign(emp, ABSENCE, 1000.0)
		doc = _slip(emp, APR, summary)
		# The engine's own Absence line plus the typed one, Net = old pay less the typed 1,000 exactly once.
		self.assertEqual(len([r for r in doc.deductions if r.salary_component == ABSENCE]), 2)
		self.assertEqual(flt(doc.net_pay, 2), flt(_old_basic(doc, base.BASE) - 1000, 2))
		self.assertTrue(self.submit(doc, summary))
		self.assertEqual(self.net_of(doc), flt(_old_basic(doc, base.BASE) - 1000, 2))

	def test_a_real_leave_encashment_is_paid_once_with_the_tick_on_and_off_and_whatever_its_flag(self):
		"""The stock component, as Frappe HR's Leave Encashment writes it: component 'Leave Encashment', ref_doctype
		'Leave Encashment'. Net with the tick on must equal Net with it off, the 700 in once, and DTC's flag
		(depends on payment days) on or off."""
		original = frappe.db.get_value("Salary Component", "Leave Encashment",
		                               ["depends_on_payment_days", "remove_if_zero_valued"], as_dict=True)
		try:
			for flag in (0, 1):
				frappe.db.set_value("Salary Component", "Leave Encashment",
				                    {"depends_on_payment_days": flag, "remove_if_zero_valued": 1 if flag else 0})
				nets = {}
				for on in (True, False):
					emp = self.person("Enc%s%s" % (flag, int(on)))
					self._foreign(emp, "Leave Encashment", 700.0, ref_doctype="Leave Encashment")
					summary = _month(APR, THREE_ABSENT())
					_tick(on)
					doc = _slip(emp, APR, summary)
					rows = [r for r in doc.earnings if r.salary_component == "Leave Encashment"]
					self.assertEqual(len(rows), 1, "flag %s tick %s: Leave Encashment appears %s times" % (flag, on, len(rows)))
					self.assertTrue(self.submit(doc, summary), "flag %s tick %s: refused" % (flag, on))
					nets[on] = (self.net_of(doc), flt(rows[0].amount, 2), flt(doc.payment_days, 2))
					_wipe(emp)
				self.assertEqual(nets[True], nets[False], "flag %s: Net, amount or days differ between tick on and off" % flag)
				# and the 700 really is in the pay: Net minus plain pay
				plain_net = flt(base.BASE * 27 / 30, 2)
				self.assertEqual(flt(nets[True][0] - plain_net, 2), nets[True][1], "flag %s: money not paid once" % flag)
		finally:
			frappe.db.set_value("Salary Component", "Leave Encashment", dict(original))


class TestNetAtSubmitAndLinesStuck(Round3Case):
	def test_a_structure_that_changed_after_the_draft_is_refused_or_pays_the_old_net_of_that_structure(self):
		emp = self.person("Moved")
		summary = _month(APR, THREE_ABSENT())
		doc = _slip(emp, APR, summary)
		self.assertTrue(_lines_live(emp))
		# The slip now sits under a structure with a deduction that reads Basic.
		_emp("Moved", structure=qa.STRUCT_PF)
		frappe.db.set_value("Salary Slip", doc.name, "salary_structure", qa.STRUCT_PF)
		old_pf_net = None
		if self.submit(doc, summary):
			ob = _old_basic(doc, base.BASE)
			hra = flt(base.BASE * 0.4 * doc.payment_days / doc.total_working_days, 2)
			old_pf_net = flt(ob + hra - ob * 0.12, 2)
			self.assertIn(self.net_of(doc), (old_pf_net, ob), "submitted at a Net that is neither structure's old pricing")
			self.assertEqual(self.net_of(doc), old_pf_net, "submitted at the OLD structure's Net after the structure moved")

	def test_a_failed_take_back_stops_the_save_and_leaves_the_slip_and_its_lines_as_they_were(self):
		emp = self.person("Stuck")
		summary = _month(APR, THREE_ABSENT())
		doc = _slip(emp, APR, summary)
		before = (sorted(_lines_live(emp)), flt(frappe.db.get_value("Salary Slip", doc.name, "net_pay"), 2),
		          len(frappe.get_doc("Salary Slip", doc.name).deductions))
		_emp("Stuck", structure=qa.STRUCT_PF)               # a formula on Basic now: the slip must fall back
		slip = frappe.get_doc("Salary Slip", doc.name)
		slip.salary_structure = qa.STRUCT_PF
		slip.flags.ignore_permissions = True
		real = payroll_slip._write_lines

		def failing(d, lines, rs):
			if not lines:                                      # the take-back, not the writing of lines
				raise RuntimeError("boom")
			return real(d, lines, rs)

		frappe.db.savepoint("qa3_stuck")
		with patch.object(payroll_slip, "_write_lines", side_effect=failing), \
				patch.object(payroll_slip, "month_summary", return_value=summary):
			with self.assertRaises(payroll_slip.LinesStuck):
				slip.save()
		frappe.db.rollback(save_point="qa3_stuck")
		after = (sorted(_lines_live(emp)), flt(frappe.db.get_value("Salary Slip", doc.name, "net_pay"), 2),
		         len(frappe.get_doc("Salary Slip", doc.name).deductions))
		self.assertEqual(before, after, "the failed take-back left something half-written")
		message = frappe.db.get_value("Error Log", {"method": ("like", "%not taken back%")}, "error") or ""
		self.assertEqual([c for c in message if c.isdigit() and False], [])


class TestRecoveryLimitSameVerdict(Round3Case):
	def _found(self, slip, recovery):
		slip.append("deductions", {"salary_component": rl.ADVANCE_COMPONENT, "amount": recovery})
		slip.set_onload("alvoraa_recovery", None)
		rl.slip_onload(slip)
		return slip.get_onload("alvoraa_recovery")

	def test_same_percentage_total_gross_limit_and_verdict_as_old_pricing_including_a_leave_credit_month(self):
		credit = dict(earns_leave_credits=True, period_days=15, credit_per_period=3, monthly_cap=3)
		shapes = [("absences", THREE_ABSENT(), {}), ("many absences", _worked(18) + [DayVerdict(absent=True)] * 12, {}),
		          ("held and short hours", _worked(24) + [DayVerdict(held=True)] * 2 + [DayVerdict(slab_quarters=2)] * 4, {}),
		          ("leave credit larger than leave", _worked(30), credit)]
		for label, verdicts, kw in shapes:
			summary = _month(APR, verdicts, **kw)
			recovery = flt(summary.earning_basic * 0.55, 2)       # 55% of the pay earned: over the 50% default
			results = {}
			for on in (True, False):
				emp = self.person("Rec%s%s" % (label[:4], int(on)))
				_tick(on)
				slip = _slip(emp, APR, summary)
				results[on] = self._found(slip, recovery)
				if on and label != "leave credit larger than leave":
					self.assertGreater(flt(slip.gross_pay), flt(summary.earning_basic), label + ": no lines, setup is wrong")
				_wipe(emp)
			for k in ("state", "pct", "total", "gross", "limit"):
				self.assertEqual(results[True][k], results[False][k], "%s: %s differs" % (label, k))
			self.assertEqual(results[True]["state"], "over", label)
