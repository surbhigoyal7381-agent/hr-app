# Browser gate fixture for slice 186 (made-up people, test_site only). Prints nothing secret; writes creds to /tmp/gate186.json inside the container.
import os, json
os.chdir("/home/frappe/frappe-bench/sites")
import frappe
frappe.init(site="test_site"); frappe.connect(); frappe.set_user("Administrator")
from frappe.utils.password import update_password
from alvoraa_portal.tests import test_slip_notes_186 as T, fixtures_095 as fx
from alvoraa_portal.own_record_permission import sync_user
w = fx.build()
pw = frappe.generate_hash(length=14)
for u in (w.e1_user, w.hr_user):
    sync_user(u)
    update_password(u, pw)
    frappe.db.set_value("User", u, {"enabled": 1, "user_type": "System User"})
slips = {}
for status in (0, 1, 2):
    n = T.make_slip(w.a, w.e1, None, with_notes=True)
    frappe.db.set_value("Salary Slip", n, "docstatus", status, update_modified=False)
    slips[status] = n
frappe.db.commit()
json.dump({"employee": w.e1_user, "hr": w.hr_user, "pw": pw, "slips": slips}, open("/tmp/gate186.json", "w"))
print("fixture ok", slips)
