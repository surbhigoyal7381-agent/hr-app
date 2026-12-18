"""Slice 095 (advances and loans): its own companies, people and pay records.

Its own, on purpose (the lesson in fixtures_043): test data is shared state on one site.
Everything carries the tag A095 and lives in companies of its own. No Employee here gets
Frappe HR's automatic "Employee = self" User Permission is NOT removed any more (D1, 7 Dec 2026): the
old step that deleted it hid a real defect, a Loan Approver who signs in for real saw no requests.
People here carry the row exactly as a real login does (own_record_permission).

The people:

    e1     Ramesh, plain employee, company A, base pay 20,000. The person every screen is drawn for.
    e2     Meena, plain employee, company A. A colleague: she must learn nothing about e1.
    e3     Tarun, employee of company B.
    mgr    Sunil, e1's line manager, holds Expense Approver. He must NOT read or approve.
    la     Anil Mehta, Loan Approver, Company permission A, an employee of A.
    la2    A second Loan Approver of A (so the own-request case has another approver).
    hr     Kavita, HR Manager of A.
    hu     HR User of A (a store's HR person): reads no request.
    sm     System Manager only, no employee record (a CXO who holds nothing else).
    sal    Salary Approver of A (DTC has a hand-made row for this role).
"""

import frappe
from frappe.utils import add_days, nowdate

from alvoraa_portal import advance_loans as al
from alvoraa_portal.tests import fixtures_043 as f43

TAG = f43.TAG
COMPANY_A = "A095 Company"
COMPANY_B = "A095 Other"
BASE = 20000
EARNING = "A095 Basic"
STRUCTURE_A = "A095 Structure A"
STRUCTURE_B = "A095 Structure B"
FROM_DATE = "2020-01-01"


def _advance_account(company, abbr):
	name = "A095 Employee Advances - %s" % abbr
	if frappe.db.exists("Account", name):
		return name
	parent = frappe.db.get_value("Account", {"company": company, "account_type": "Receivable", "is_group": 1}) \
		or frappe.db.get_value("Account", {"company": company, "root_type": "Asset", "is_group": 1})
	doc = frappe.get_doc({"doctype": "Account", "account_name": "A095 Employee Advances", "company": company,
	                      "parent_account": parent, "account_type": "Receivable", "is_group": 0})
	doc.flags.ignore_permissions = True
	doc.insert(ignore_permissions=True)
	return doc.name


def _structure(company, name):
	if not frappe.db.exists("Salary Structure", name):
		doc = frappe.get_doc({"doctype": "Salary Structure", "__newname": name, "company": company,
		                      "currency": "INR", "payroll_frequency": "Monthly",
		                      "earnings": [{"salary_component": EARNING, "amount": BASE}], "docstatus": 0})
		doc.name = name
		doc.flags.ignore_permissions = True
		doc.insert(ignore_permissions=True, ignore_mandatory=True)
		doc.db_set("docstatus", 1, update_modified=False)


def pay(employee, company, base=BASE, from_date=FROM_DATE):
	"""A submitted Salary Structure Assignment: the base the limit is worked out from."""
	frappe.db.delete("Salary Structure Assignment", {"employee": employee})
	structure = STRUCTURE_A if company == COMPANY_A else STRUCTURE_B
	a = frappe.get_doc({"doctype": "Salary Structure Assignment", "employee": employee,
	                    "salary_structure": structure, "from_date": from_date, "company": company,
	                    "currency": "INR", "base": base})
	a.flags.ignore_permissions = True
	a.flags.ignore_validate = True
	a.insert(ignore_permissions=True, ignore_mandatory=True)
	a.db_set("docstatus", 1, update_modified=False)
	return a.name


def policy(company=COMPANY_A, **values):
	"""Set the company's numbers directly (the guard has its own tests)."""
	base = {al.P_REASONS: "", al.P_DOCS: "", al.P_CAP: 0, al.P_PER_MONTH: 0, al.P_WHILE_LOAN: 0,
	        al.P_INTEREST: 0, al.P_METHOD: "", al.P_MAX_MONTHS: 0, al.P_ACCEPT_DAYS: 0}
	base.update(values)
	frappe.db.set_value("Company", company, base, update_modified=False)
	frappe.clear_cache(doctype="Company")


def dtc_policy(company=COMPANY_A, **over):
	v = {al.P_REASONS: "Medical\nAccident\nDeath in family", al.P_DOCS: "Security cheques and signed bond",
	     al.P_CAP: 30, al.P_PER_MONTH: 1, al.P_INTEREST: 12, al.P_METHOD: al.FLAT, al.P_MAX_MONTHS: 12}
	v.update(over)
	policy(company, **v)


def login(local, roles):
	email = "a095.%s@example.com" % local
	try:
		name = f43.ensure_user(email, roles=roles)
	except frappe.TimestampMismatchError:
		# Another process saved this User between our read and our save (a second run on the same
		# site, or a worker touching the row). Read it fresh and save once more; a second miss is real.
		frappe.db.rollback()
		name = f43.ensure_user(email, roles=roles)
	frappe.db.set_value("User", name, "module_profile", None, update_modified=False)
	frappe.db.delete("Block Module", {"parent": name, "parenttype": "User"})
	frappe.clear_cache(user=name)
	return name


def person(first, company, user=None, roles=("Employee",)):
	user_id = login(user or first.lower(), list(roles)) if user is not False else None
	if user_id:
		# A used site (CI runs many modules in one shard) may already link this login to another
		# Employee under a different first name. One login, one Employee: free it first.
		frappe.db.set_value("Employee", {"user_id": user_id, "first_name": ["!=", first]}, "user_id", None,
		                    update_modified=False)
	emp = f43.employee(first, company=company, login=user_id)
	return emp, user_id


def build():
	"""Idempotent. Returns a dict of names. Commits, like every other fixture here."""
	f43.ensure_gender() if hasattr(f43, "ensure_gender") else None
	a = f43.ensure_company(COMPANY_A, "A95A")
	b = f43.ensure_company(COMPANY_B, "A95B")
	for company, abbr in ((a, "A95A"), (b, "A95B")):
		account = _advance_account(company, abbr)
		frappe.db.set_value("Company", company, "default_employee_advance_account", account, update_modified=False)
	f43.salary_component(EARNING, "Earning")
	_structure(a, STRUCTURE_A)
	_structure(b, STRUCTURE_B)
	al.after_migrate()
	w = frappe._dict(a=a, b=b)
	w.e1, w.e1_user = person("Ramesh", a, "e1")
	w.e2, w.e2_user = person("Meena", a, "e2")
	w.e3, w.e3_user = person("Tarun", b, "e3")
	w.mgr, w.mgr_user = person("Sunil", a, "mgr", ("Employee", "Expense Approver"))
	frappe.db.set_value("Employee", w.e1, "reports_to", w.mgr)
	w.la, w.la_user = person("Anil", a, "la", ("Employee", al.ROLE))
	w.la2, w.la2_user = person("Bhavna", a, "la2", ("Employee", al.ROLE))
	w.hr, w.hr_user = person("Kavita", a, "hr", ("Employee", "HR Manager"))
	w.hu, w.hu_user = person("Hari", a, "hu", ("Employee", "HR User"))
	w.sal, w.sal_user = person("Sanjay", a, "sal", ("Employee", "Salary Approver"))
	w.sm_user = login("sm", ["System Manager"])
	for emp in (w.e1, w.e2, w.mgr, w.la, w.la2, w.hr, w.hu, w.sal):
		pay(emp, a)
	pay(w.e3, b)
	for user in (w.la_user, w.la2_user):
		frappe.get_doc({"doctype": "User Permission", "user": user, "allow": "Company", "for_value": a,
		                "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
	frappe.db.commit()
	frappe.clear_cache()
	return w


def clear_advances(*employees):
	frappe.set_user("Administrator")
	names = frappe.get_all("Employee Advance", filters={"employee": ["in", [e for e in employees if e]]}, pluck="name") \
		or []
	for n in names:
		doc = frappe.get_doc("Employee Advance", n)
		if doc.docstatus == 1:
			frappe.db.sql("update `tabEmployee Advance` set docstatus=2 where name=%s", n)
		for d in frappe.get_all("Additional Salary", filters={"ref_doctype": "Employee Advance", "ref_docname": n}, pluck="name"):
			frappe.db.delete("Additional Salary", {"name": d})
		frappe.delete_doc("Employee Advance", n, force=True, ignore_permissions=True)
	frappe.db.delete("Additional Salary", {"employee": ["in", [e for e in employees if e]],
	                                       "salary_component": ["in", list(al.COMPONENTS)]})
	frappe.db.commit()


def advance(employee, company=COMPANY_A, amount=5000, reason="PURPLEKITE", kind="Advance", months=0, **extra):
	"""A request inserted by Administrator, as the system would, in a given state."""
	frappe.set_user("Administrator")
	doc = frappe.get_doc({"doctype": "Employee Advance", "employee": employee, "company": company,
	                      "posting_date": nowdate(), "purpose": reason, "advance_amount": amount,
	                      al.KIND: kind, al.MONTHS: months, **extra})
	doc.insert(ignore_permissions=True)
	frappe.db.commit()
	return doc
