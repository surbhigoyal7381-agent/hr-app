"""Slice 186 (ALV-708): a refused automatic follow must not fail the Salary Slip save.

With "Auto follow documents that you create" on, Frappe's `Document.insert` follows the new slip as its last
step. `slip_notes.refuse_follow` refuses the follow for a login that may not read the slip's notes (a payroll
role, or an HR Manager on their own slip), and the refusal used to take the whole slip insert down with it.
The slip is already written by then and `insert` returns right after the follow, so this subclass catches
that one refusal (`FollowRefused`, raised by nothing else) and returns the slip. A manual follow, and any
direct save of a follow row, still get the refusal and its message. It catches only after Frappe has
finished writing the slip (`__islocal` gone); a refusal from earlier in the insert is raised as before.
"""

import frappe
from hrms.payroll.doctype.salary_slip.salary_slip import SalarySlip

from alvoraa_portal.slip_notes import FollowRefused


class AlvoraSalarySlip(SalarySlip):
	def insert(self, *args, **kwargs):
		before = len(frappe.local.message_log)
		try:
			return super().insert(*args, **kwargs)
		except FollowRefused:
			# Frappe removes `__islocal` just before the automatic follow. If it is still there, the refusal came
			# from earlier in the insert (an assignment or share made by an on_update hook), the slip is only
			# part-written, and swallowing it would skip the rest of the insert with no error. Let it through.
			if hasattr(self, "__islocal"):
				raise
			# the refusal was shown as a message; this is a quiet skip, so take that message back
			frappe.local.message_log = frappe.local.message_log[:before]
			return self
