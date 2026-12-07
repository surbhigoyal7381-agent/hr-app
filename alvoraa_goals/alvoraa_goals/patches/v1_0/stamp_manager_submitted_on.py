"""Stamp when each review's manager last submitted (ALV-589).

manager_submitted_on is what keeps the manager's entries in the employee's view
after a send-back. A review in Employee Final Review, HR Review or Completed has
been submitted, by definition. A review now back in Employee Review is told from
one never submitted by its version history: the first row that moved it to
Employee Final Review. If there is none (history switched off, purged, or the
review never reached that stage) it stays empty, and the employee keeps reading
none of the manager's entries, as before. A review now in Manager Review is never
stamped: the manager may already have changed things in round two, and nothing
remembers what the employee last saw, so it stays hidden until the next submit. It also ticks the action
items of every stamped review as shown to the employee. Safe to run twice: it only
fills reviews that are still empty.
"""

import json

import frappe


def execute():
    frappe.reload_doc("alvoraa_goals", "doctype", "alvoraa_appraisal_extension")
    frappe.reload_doc("alvoraa_goals", "doctype", "alvoraa_review_item")
    frappe.reload_doc("alvoraa_goals", "doctype", "appraisal_action_item")

    ext = frappe.qb.DocType("Alvoraa Appraisal Extension")
    (
        frappe.qb.update(ext)
        .set(ext.manager_submitted_on, ext.modified)
        .where(ext.manager_submitted_on.isnull())
        .where(ext.review_status.isin(["Employee Final Review", "HR Review", "Completed"]))
    ).run()

    sent_back = frappe.get_all(
        "Alvoraa Appraisal Extension",
        filters={"manager_submitted_on": ["is", "not set"], "review_status": "Employee Review"},
        pluck="name",
    )
    _stamp_from_history(sent_back)

    # What the manager had added by their last submit is what the employee may read.
    submitted = frappe.get_all("Alvoraa Appraisal Extension", filters={"manager_submitted_on": ["is", "set"]},
                               pluck="name")
    if submitted:
        item = frappe.qb.DocType("Appraisal Action Item")
        (
            frappe.qb.update(item)
            .set(item.shown_to_employee, 1)
            .where(item.parenttype == "Alvoraa Appraisal Extension")
            .where(item.parent.isin(submitted))
        ).run()


def _stamp_from_history(sent_back):
    if not sent_back:
        return
    versions = frappe.get_all(
        "Version",
        filters={
            "ref_doctype": "Alvoraa Appraisal Extension",
            "docname": ["in", sent_back],
            "data": ["like", '%"Employee Final Review"%'],
        },
        fields=["docname", "creation", "data"],
        order_by="creation asc",
    )
    stamped = set()
    for v in versions:
        if v.docname in stamped:
            continue
        try:
            changed = json.loads(v.data or "{}").get("changed") or []
        except ValueError:
            continue
        if any(len(c) == 3 and c[0] == "review_status" and c[2] == "Employee Final Review" for c in changed):
            frappe.db.set_value("Alvoraa Appraisal Extension", v.docname, "manager_submitted_on", v.creation,
                                update_modified=False)
            stamped.add(v.docname)
