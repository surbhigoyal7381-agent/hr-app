"""AC-14 step 1: build made-up old-cycle data (Item weights) on a LOCAL site. Run once, on the branch code.

    python3 ac14_seed.py <site>      (inside the bench container, with the bench's own python)

Synthetic people only (the S178 test fixtures). One Item-weights cycle with two goals, three KPIs, readings
approved and waiting, and one extra goal tagged to no area. No tenant data.
"""
import sys

import frappe

site = sys.argv[1]
frappe.init(site=site, sites_path="/home/frappe/frappe-bench/sites")
frappe.connect()
frappe.set_user("Administrator")

from frappe.utils import add_days, nowdate

from alvoraa_goals import kra_scoring
from alvoraa_portal import performance_api
from alvoraa_portal.tests.test_kra_scoring_178 import Base178, make_cycle

Base178.setUpClass()   # the S178 company, users, employees, areas and role template
cycle = make_cycle("AC14 Old Cycle", switch_on=False)
assert frappe.db.get_value("Appraisal Cycle", cycle, kra_scoring.FIELD) in ("Item weights", None, ""), "not an old cycle"
emp, mgr = Base178.emp, Base178.mgr


def goal(title, weight, employee):
    d = frappe.get_doc({"doctype": "Individual Goal", "employee": employee, "goal_name": f"AC14 {title}", "target_value": 100,
                        "start_date": add_days(nowdate(), -30), "end_date": add_days(nowdate(), 30), "appraisal_cycle": cycle,
                        "weightage": weight, "goal_type": "Business"})
    d.insert(ignore_permissions=True)
    return d


def kpi(title, target, weight, g, employee, direction="Higher is Better"):
    d = frappe.get_doc({"doctype": "KPI", "kpi_name": f"AC14 {title}", "employee": employee, "target_value": target,
                        "direction": direction, "individual_goal": g.name, "appraisal_cycle": cycle, "weightage": weight})
    d.insert(ignore_permissions=True)
    return d


g1, g2 = goal("Win accounts", 0, emp), goal("Grow orders", 0, emp)   # item weights sit on the KPIs, 40+10+50 = 100
k1, k2, k3 = kpi("Accounts", 10, 40, g1, emp), kpi("Demos", 40, 10, g1, emp), kpi("Complaints", 10, 50, g2, emp, "Lower is Better")
frappe.db.commit()

# readings: two approved, one waiting
frappe.set_user(Base178.emp_user)
r1 = performance_api.log_kpi_progress(k1.name, 8)["row_name"]
r2 = performance_api.log_kpi_progress(k2.name, 30)["row_name"]
performance_api.log_kpi_progress(k3.name, 2)
frappe.set_user(Base178.mgr_user)
performance_api.approve_kpi_update(k1.name, r1, "Approved")
performance_api.approve_kpi_update(k2.name, r2, "Approved")
frappe.set_user("Administrator")
frappe.db.commit()
print("seeded cycle", cycle, "employee", emp, "manager", mgr, "users", Base178.emp_user, Base178.mgr_user, Base178.hr_user)
