"""Slice 176: a made-up world on the local a176 stack, for looking at the screens and making the how-to videos.

Run inside the a176 bench container (site test_site), never on dev or production:
    docker cp demo/seed_176_browser.py a176-bench:/tmp/seed_176_browser.py
    docker exec a176-bench sh -c 'cd /home/frappe/frappe-bench && env/bin/python /tmp/seed_176_browser.py'

It reuses the test fixtures (the made-up company "A095 Company" and its people), builds four states and gives the
people a random password, written to /tmp/a176_logins.txt inside the container. No password is stored in the repo.
"""
import os
import secrets
import sys

os.chdir("/home/frappe/frappe-bench/sites")
sys.path.insert(0, "/home/frappe/frappe-bench/apps/frappe")
import frappe

frappe.init(site="test_site", sites_path=".")
frappe.connect()

from frappe.utils.password import update_password

from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_095 as fx
from alvoraa_portal.tests.test_advance_opening_174 import DT, row
from alvoraa_portal.tests.test_loan_hold_176 import HoldCase


class Seed(HoldCase):
	def runTest(self):
		w = self.w
		fx.clear_advances(w.mgr, w.acc)
		for emp in (w.e1, w.e2, w.mgr, w.acc):
			fx.pay(emp, fx.COMPANY_A, 20000)
		# 1 Ramesh: an advance, approved and accepted, payment NOT recorded (accepted, unpaid)
		frappe.set_user(w.e1_user)
		unpaid = al.send_request("Advance", "Medical", 5000, None)["name"]
		self.approve_and_accept(unpaid, w.e1_user)
		# 2 Meena: a loan, approved, accepted and PAID by bank transfer (deduction made)
		frappe.set_user(w.e2_user)
		paid = al.send_request("Loan", "Medical", 30000, 6)["name"]
		self.approve_and_accept(paid, w.e2_user)
		frappe.set_user(w.hr_user)
		al.set_documents(paid, received=1)
		al.record_payment(paid, paid_on=frappe.utils.nowdate(), paid_by="Bank transfer", bank_ref="ICIC0098761")
		# 3 Sunil: an old loan, signed sheet No: ON HOLD
		self.held(w.mgr)
		# 4 Asha: an old loan, signed sheet No, then the signed slip confirmed: RELEASED
		name, _b = self.held(w.acc)
		self.release(name)
		frappe.db.commit()
		print({"unpaid": unpaid, "paid": paid})

	def approve_and_accept(self, name, user):
		frappe.set_user(self.w.la_user)
		doc = frappe.get_doc("Employee Advance", name)
		doc.save()
		doc.submit()
		frappe.set_user(user)
		al.accept_request(name)


Seed.setUpClass()
case = Seed()
case.setUp()
case.runTest()
lines = []
for user in (case.w.hr_user, case.w.e1_user, case.w.e2_user, case.w.mgr_user, case.w.acc_user):
	pwd = secrets.token_urlsafe(10)
	update_password(user, pwd)
	lines.append("%s %s" % (user, pwd))
frappe.db.commit()
with open("/tmp/a176_logins.txt", "w") as f:
	f.write("\n".join(lines) + "\n")
print("logins written to /tmp/a176_logins.txt (container)")
