# Demo data for the ALV-657 videos. Site demo657.localhost on the alv657 stack ONLY. Made-up people, company Sample Retail Pvt Ltd.
# docker exec -i -e DEMO_PW=... alv657-bench bash -lc 'cd /home/frappe/frappe-bench/sites && ../env/bin/python -' < setup657.py
import os, json, frappe
frappe.init(site="demo657.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
from alvoraa_portal.tests import fixtures_043 as f43
from frappe.utils.password import update_password
from frappe.utils import nowdate
from alvoraa_portal import advance_loans as al
CO = "Sample Retail Pvt Ltd"
f43.ensure_company(CO, "SRP"); al.after_migrate()
if not frappe.db.exists("Account", "Employee Advances - SRP"):
    parent = frappe.db.get_value("Account", {"company": CO, "account_type": "Receivable", "is_group": 1}) or frappe.db.get_value("Account", {"company": CO, "root_type": "Asset", "is_group": 1})
    frappe.get_doc({"doctype": "Account", "account_name": "Employee Advances", "company": CO, "parent_account": parent, "account_type": "Receivable", "is_group": 0}).insert(ignore_permissions=True)
frappe.db.set_value("Company", CO, "default_employee_advance_account", "Employee Advances - SRP")
for n, k in (("Basic Pay", "Earning"), ("Loss Recovery", "Deduction"), ("Incentive", "Earning")):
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
def emp(first, last, dev=None, login=None):
    name = frappe.db.get_value("Employee", {"first_name": first, "last_name": last, "company": CO})
    doc = frappe.get_doc("Employee", name) if name else frappe.get_doc({"doctype": "Employee", "first_name": first, "last_name": last, "gender": f43.ensure_gender(), "date_of_birth": "1990-01-01"})
    doc.company = CO; doc.date_of_joining = "2024-01-01"; doc.status = "Active"; doc.attendance_device_id = dev; doc.user_id = login; doc.create_user_permission = 0
    doc.save(ignore_permissions=True)
    if not frappe.db.exists("Salary Structure Assignment", {"employee": doc.name, "docstatus": 1}):
        a = frappe.get_doc({"doctype": "Salary Structure Assignment", "employee": doc.name, "salary_structure": "Retail Standard", "from_date": "2020-01-01", "company": CO, "currency": "INR", "base": 20000})
        a.flags.ignore_permissions = True; a.flags.ignore_validate = True; a.insert(ignore_permissions=True, ignore_mandatory=True); a.db_set("docstatus", 1, update_modified=False)
    return doc.name
user("kavita.hr@sample.test", "Kavita", "Rao", ["Employee", "HR Manager"])
user("anil.approver@sample.test", "Anil", "Mehta", ["Employee", "Loan Approver"])
out = {"kavita": emp("Kavita", "Rao", None, "kavita.hr@sample.test"), "anil": emp("Anil", "Mehta", None, "anil.approver@sample.test")}
for key, (f, l, dev) in {"ramesh": ("Ramesh", "Kumar", "1021"), "meena": ("Meena", "Joshi", "1022"), "tarun": ("Tarun", "Nair", "1023"),
                         "pooja": ("Pooja", "Singh", "1024"), "amit": ("Amit", "Verma", "1025"), "sunita": ("Sunita", "Das", None)}.items():
    out[key] = emp(f, l, dev)
if not frappe.db.exists("User Permission", {"user": "anil.approver@sample.test", "allow": "Company", "for_value": CO}):
    frappe.get_doc({"doctype": "User Permission", "user": "anil.approver@sample.test", "allow": "Company", "for_value": CO, "apply_to_all_doctypes": 1}).insert(ignore_permissions=True)
frappe.db.commit()
print("IDS", json.dumps(out))
