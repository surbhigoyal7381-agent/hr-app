"""Read-only. Slice 189, counsel C3 and C9: what would the daily retention job delete on this site?

Run it once per tenant BEFORE the job reaches that tenant, and look at the numbers with her. The job is
irreversible and backups cannot be restored yet (ALV-720), so this count is a switch-on blocker. Use it on
the local bench `a189-bench` only until she says otherwise:

    cd /home/frappe/frappe-bench/sites && ../env/bin/python - <SITE> < scripts/employee_document_clock_count.py

It writes nothing. It prints COUNTS only (per document type and company, and the joiner audit rows), never a
name, a file name or a number of a person, so the output can be pasted into a ticket.
"""
import sys

import frappe

site = sys.argv[1] if len(sys.argv) > 1 else None
if not site:
    sys.exit("Give the site name, for example: ... python - test_site < scripts/employee_document_clock_count.py")
frappe.init(site=site)
frappe.connect()
try:
    from alvoraa_portal import employee_document_retention as r

    clocks = r._types()
    print("Clocks on this site:", [(t.name, t.keep_months, t.counted_from) for t in clocks] or "none set: deletion is OFF here")
    # With no clock set the job deletes nothing, so the count below is "what the recommended numbers WOULD delete":
    # this is the dry run to read before a System Manager types them in. Nothing is written either way.
    pretend = None if clocks else [frappe._dict(name=n, keep_months=m, counted_from=c) for n, (m, c) in r.CLOCKS.items()]
    if pretend:
        print("Counting with the recommended numbers:", r.CLOCKS)
    due = r._due_rows(None, pretend)
    by = {}
    for row in due:
        by[(row["document_type"], row["company"])] = by.get((row["document_type"], row["company"]), 0) + 1
    print("Document rows that would be deleted, with their files (all of them, not one night's batch):", len(due))
    for (kind, company), n in sorted(by.items()):
        print("  ", kind, "|", company, "|", n)
    print("Nights at the batch size of", r.BATCH, ":", -(-len(due) // r.BATCH))
    print("Left with no relieving date, kept and counted:", r.left_with_no_date())
    names = r._due_audit_rows(10 ** 6, pretend)
    log = frappe.qb.DocType(r.ACCESS_LOG)
    n_rows = 0
    if names:
        n_rows = frappe.qb.from_(log).select(frappe.query_builder.functions.Count("*")).where(
            log.reference_name.isin(names) & r._is_the_joiners(log)).run()[0][0]
    print("Joiner rows whose audit trail would end:", len(names), "| audit rows that would go:", n_rows)
finally:
    frappe.destroy()
