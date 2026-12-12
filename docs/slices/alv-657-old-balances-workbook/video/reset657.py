# Puts the demo site back to "no old loans brought in". demo657.localhost only.
import frappe
frappe.init(site="demo657.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
for dt in ("Additional Salary", "Employee Advance"):
    names = frappe.get_all(dt, filters={"alvoraa_open_batch": ["is", "set"]}, pluck="name") if dt == "Additional Salary" else frappe.get_all(dt, filters={"alvoraa_opening": 1}, pluck="name")
    for n in names:
        d = frappe.get_doc(dt, n)
        if d.docstatus == 1: d.flags.ignore_permissions = True; d.cancel()
        frappe.delete_doc(dt, n, force=1, ignore_permissions=True)
# the deduction rows a confirmed batch made (Loan EMI / Advance Recovery), and the demo's own rows
for n in frappe.get_all("Additional Salary", filters={"salary_component": ["in", ["Loan EMI", "Advance Recovery", "Loss Recovery", "Incentive"]]}, pluck="name"):
    d = frappe.get_doc("Additional Salary", n)
    if d.docstatus == 1: d.cancel()
    frappe.delete_doc("Additional Salary", n, force=1, ignore_permissions=True)
frappe.db.delete("Access Log", {"export_from": "Employee Advance"})
frappe.db.commit(); print("reset ok", frappe.db.count("Employee Advance"), frappe.db.count("Additional Salary"))
