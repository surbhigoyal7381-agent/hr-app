"""Slice 100 AC-86: one rule says whether an employee may send a document."""
import itertools
import os
import re
import unittest

from hrms.alvoraa_employee_documents import employee_documents as ed


class TestTheOneRuleForSendingADocument(unittest.TestCase):
	def test_slice100_ac86_the_twenty_row_truth_table(self):
		for emp, status, who in itertools.product(("Active", "Left"), ed.STATUSES, ("Employee", "HR")):
			want = emp == "Active" and who == "Employee" and status in ("Pending", "Rejected", "Expired")
			self.assertEqual(ed.employee_can_act(emp, status, who), want, (emp, status, who))

	def test_slice100_ac86_no_other_file_keeps_its_own_list_of_open_statuses(self):
		here = os.path.dirname(os.path.dirname(__file__))
		pattern = re.compile(r"""\(\s*["']Pending["']\s*,\s*["']Rejected["']""")
		for name in ("hr_api.py", "inbox_api.py", "employee_documents_read.py"):
			with open(os.path.join(here, name), encoding="utf-8") as f:
				self.assertIsNone(pattern.search(f.read()), f"{name} has its own tuple of statuses")
