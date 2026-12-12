# Demo data for the ALV-659 videos. Site demo659.localhost on the alv659 stack ONLY. Made-up people, Sample Retail Pvt Ltd.
# Safe to run again: it first removes the demo loan and deduction rows, then builds them fresh (that is the reset).
# docker exec -i -e DEMO_PW=... alv659-bench bash -lc 'cd /home/frappe/frappe-bench/sites && ../env/bin/python -' < setup659.py
import os, json, frappe
from unittest.mock import patch
frappe.init(site="demo659.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
from alvoraa_portal.tests import fixtures_043 as f43
from frappe.utils.password import update_password
from frappe.utils import nowdate, add_months, get_first_day, get_last_day
from alvoraa_portal import advance_loans as al
CO = "Sample Retail Pvt Ltd"
f43.ensure_company(CO, "SRP"); al.after_migrate()
if not frappe.db.exists("Account", "Employee Advances - SRP"):
    parent = frappe.db.get_value("Account", {"company": CO, "account_type": "Receivable", "is_group": 1}) or frappe.db.get_value("Account", {"company": CO, "root_type": "Asset", "is_group": 1})
    frappe.get_doc({"doctype": "Account", "account_name": "Employee Advances", "company": CO, "parent_account": parent, "account_type": "Receivable", "is_group": 0}).insert(ignore_permissions=True)
frappe.db.set_value("Company", CO, {"default_employee_advance_account": "Employee Advances - SRP",
    al.P_REASONS: "Medical\nAccident\nDeath in family", al.P_DOCS: "", al.P_CAP: 30, al.P_PER_MONTH: 1, al.P_WHILE_LOAN: 0,
    al.P_INTEREST: 12, al.P_METHOD: al.REDUCING, al.P_MAX_MONTHS: 12, al.P_ACCEPT_DAYS: 0}, update_modified=False)
frappe.clear_cache(doctype="Company")
for n, k in (("Basic Pay", "Earning"), ("Loss Recovery", "Deduction")):
    if not frappe.db.exists("Salary Component", n):
        frappe.get_doc({"doctype": "Salary Component", "salary_component": n, "type": k, "salary_component_abbr": n.replace(" ", "")[:6].upper(), "depends_on_payment_days": 0}).insert(ignore_permissions=True)
if not frappe.db.exists("Salary Structure", "Retail Standard"):
    d = frappe.get_doc({"doctype": "Salary Structure", "company": CO, "currency": "INR", "payroll_frequency": "Monthly", "earnings": [{"salary_component": "Basic Pay", "amount": 20000}], "docstatus": 0})
    d.name = "Retail Standard"; d.flags.ignore_permissions = True; d.insert(ignore_permissions=True, ignore_mandatory=True); d.db_set("docstatus", 1, update_modified=False)
pw = os.environ["DEMO_PW"]
def user(email, first, last, roles):
    if not frappe.db.exists("User", email):
        frappe.get_doc({"doctype": "User", "email": email, "first_name": first, "last_name": last, "send_welcome_email": 0, "user_type": "System User", "roles": [{"role": r} for r in roles]}).insert(ignore_permissions=True)
    update_password(email, pw); frappe.db.set_value("User", email, {"last_password_reset_date": nowdate(), "reset_password_key": ""})
def emp(first, last, login=None):
    name = frappe.db.get_value("Employee", {"first_name": first, "last_name": last, "company": CO})
    doc = frappe.get_doc("Employee", name) if name else frappe.get_doc({"doctype": "Employee", "first_name": first, "last_name": last, "gender": f43.ensure_gender(), "date_of_birth": "1990-01-01"})
    doc.company = CO; doc.date_of_joining = "2024-01-01"; doc.status = "Active"; doc.user_id = login; doc.create_user_permission = 0
    doc.save(ignore_permissions=True)
    if not frappe.db.exists("Salary Structure Assignment", {"employee": doc.name, "docstatus": 1}):
        a = frappe.get_doc({"doctype": "Salary Structure Assignment", "employee": doc.name, "salary_structure": "Retail Standard", "from_date": "2020-01-01", "company": CO, "currency": "INR", "base": 20000})
        a.flags.ignore_permissions = True; a.flags.ignore_validate = True; a.insert(ignore_permissions=True, ignore_mandatory=True); a.db_set("docstatus", 1, update_modified=False)
    return doc.name
user("kavita.hr@sample.test", "Kavita", "Rao", ["Employee", "HR Manager"])
user("anil.approver@sample.test", "Anil", "Mehta", ["Employee", "Loan Approver"])
user("ravi.sharma@sample.test", "Ravi", "Sharma", ["Employee"])
ids = {"kavita": emp("Kavita", "Rao", "kavita.hr@sample.test"), "anil": emp("Anil", "Mehta", "anil.approver@sample.test"),
       "ravi": emp("Ravi", "Sharma", "ravi.sharma@sample.test"), "pooja": emp("Pooja", "Singh")}
if not frappe.db.exists("User Permission", {"user": "anil.approver@sample.test", "allow": "Company", "for_value": CO}):
    frappe.get_doc({"doctype": "User Permission", "user": "anil.approver@sample.test", "allow": "Company", "for_value": CO, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
frappe.db.commit()
# ---- reset: remove earlier demo loans and deductions
for n in frappe.get_all("Additional Salary", filters={"employee": ["in", [ids["ravi"], ids["pooja"]]]}, pluck="name"):
    d = frappe.get_doc("Additional Salary", n)
    if d.docstatus == 1: d.flags.ignore_permissions = True; d.cancel()
    frappe.delete_doc("Additional Salary", n, force=1, ignore_permissions=True)
for n in frappe.get_all("Employee Advance", filters={"employee": ids["ravi"]}, pluck="name"):
    d = frappe.get_doc("Employee Advance", n)
    if d.docstatus == 1: d.flags.ignore_permissions = True; d.cancel()
    frappe.delete_doc("Employee Advance", n, force=1, ignore_permissions=True)
frappe.db.delete("Notification Log", {}); frappe.db.commit()
# ---- Ravi: Rs 30,000 over 6 months, 12% reducing balance, EMI 5,176, 2 months already paid
frappe.set_user("ravi.sharma@sample.test")
name = al.send_request("Loan", "Medical", 30000, 6)["name"]
frappe.set_user("anil.approver@sample.test")
doc = frappe.get_doc("Employee Advance", name); doc.save(); doc.submit()
frappe.set_user("ravi.sharma@sample.test")
with patch.object(al, "_deduct_at_accept"):
    al.accept_request(name)
frappe.set_user("kavita.hr@sample.test")
frappe.db.set_value("Employee Advance", name, {al.DOCS: 1, al.DOCS_ON: "2026-09-22", al.ACCEPTED_ON: "2026-09-22"})
al.create_deduction(name, str(get_first_day(nowdate()))[:7])
row = frappe.db.get_value("Employee Advance", name, al.DEDUCTION)
first = add_months(get_first_day(nowdate()), -2)
frappe.db.set_value("Additional Salary", row, {"from_date": first, "to_date": get_last_day(add_months(first, 5))})
al.record_payment(name, "2026-09-25", "Bank transfer")   # paid out in September, so Oct and Nov are real EMI months
# ---- Pooja: a loss recovery of Rs 3,000 a month, 6 months, 2 gone
frappe.set_user("Administrator")
r = frappe.get_doc({"doctype": "Additional Salary", "employee": ids["pooja"], "company": CO, "salary_component": "Loss Recovery", "amount": 3000,
    "is_recurring": 1, "from_date": first, "to_date": get_last_day(add_months(first, 5)), "overwrite_salary_structure_amount": 0}).insert()
r.submit()
frappe.db.commit()
print("IDS", json.dumps(dict(ids, loan=name, loan_row=row, loss_row=r.name)))
