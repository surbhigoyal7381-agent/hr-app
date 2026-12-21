"""Read-only. Slice 189, her Q7: who would lose sight of joiner rows when the company rule is switched on?

Run it once per tenant BEFORE the code that adds the rule reaches that tenant:

    cd /home/frappe/frappe-bench/sites && ../env/bin/python - <SITE> < scripts/joiner_scope_count_189.py

It writes nothing. It prints COUNTS only (no names, no logins), so the output can be pasted into a ticket.

For every enabled HR Manager or HR User who is not a System Manager it asks `permitted_companies` (the
function the rule uses) and compares what they see today (every joiner row) with what they would see after.
"""
import sys

import frappe

site = sys.argv[1] if len(sys.argv) > 1 else None
if not site:
    sys.exit("Give the site name, for example: ... python - test_site < scripts/joiner_scope_count_189.py")
frappe.init(site=site)
frappe.connect()
try:
    from hrms.alvoraa_hr_core.access import permitted_companies

    DOCTYPE = "Alvoraa Joiner Submission"
    rows = frappe.get_all(DOCTYPE, fields=["name", "company", "owner"], limit_page_length=0)
    holders = {}
    for r in frappe.get_all("Has Role", filters={"role": ("in", ["HR Manager", "HR User"]), "parenttype": "User"},
                            fields=["parent"], limit_page_length=0):
        holders[r.parent] = 1
    users = [u.name for u in frappe.get_all("User", filters={"name": ("in", list(holders) or [""]), "enabled": 1},
                                            fields=["name"], limit_page_length=0)
             if u.name != "Administrator" and "System Manager" not in frappe.get_roles(u.name)]
    no_company = 0
    would_lose_some = 0
    would_lose_all = 0
    for user in users:
        companies = set(permitted_companies(user))
        after = [r for r in rows if (r.company and r.company in companies) or r.owner == user]
        if not companies:
            no_company += 1
        if rows and not after:
            would_lose_all += 1
        elif len(after) < len(rows):
            would_lose_some += 1
    print(f"site: {site}")
    print(f"joiner rows: {len(rows)} ({sum(1 for r in rows if not r.company)} with no company)")
    print(f"HR Manager / HR User logins (not System Manager): {len(users)}")
    print(f"  with no company at all (permitted_companies is empty): {no_company}")
    print(f"  who would see fewer rows after the rule: {would_lose_some}")
    print(f"  who would see none of today's rows: {would_lose_all}")
finally:
    frappe.destroy()
