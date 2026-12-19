"""Read-only. Slice 189, counsel C7: does this site's Gender list have "Prefer not to say"?

Run it once per tenant, on the local bench only until she says otherwise:

    cd /home/frappe/frappe-bench/sites && ../env/bin/python - <SITE> < scripts/gender_list_check_189.py

It writes nothing and prints the names on the Gender list and one yes or no. It never creates the record:
adding it to a tenant's master data waits for her word at release (her decision 4 on the counsel delta).
"""
import sys

import frappe

site = sys.argv[1] if len(sys.argv) > 1 else None
if not site:
    sys.exit("Give the site name, for example: ... python - test_site < scripts/gender_list_check_189.py")
frappe.init(site=site)
frappe.connect()
try:
    names = frappe.get_all("Gender", pluck="name", order_by="name", limit_page_length=0)
    print("Gender list on", site, ":", names)
    print("Prefer not to say present:", "Prefer not to say" in names)
finally:
    frappe.destroy()
