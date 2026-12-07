"""ALV-590: the joiner's `user` field moves to permlevel 2.

`read_only` is not enforced on a save, so anybody who could write a submission
could aim `user` at any account. At permlevel 2 only a System Manager may write
it (HR Manager and HR User may read it), and Frappe resets a change from anyone
else to the stored value.

**The DocType JSON carries this** for every site that reads the shipped rows
(`bench migrate` imports it; the JSON's `modified` was bumped for that). This
patch exists for one kind of site only: one whose DocType already has
`Custom DocPerm` rows. Frappe reads those INSTEAD of the shipped rows
(`frappe/model/meta.py` `set_custom_permissions`), so such a site never sees the
JSON's new rows. On a site with NO custom row this patch inserts nothing,
because a first custom row would hide every shipped row and lock HR Manager
out. Safe to run twice.

`reverse()` is not listed in `patches.txt` and is run by hand, with
Surbhi's word, together with an image rollback (a rollback does not undo
permission rows). It undoes both tables and the field's level.
"""

import json

import frappe

DOCTYPE = "Alvoraa Joiner Submission"
TRACE = "alvoraa_joiner_alv590_rows"
LEVEL = 2
ROWS = (("System Manager", 1, 1), ("HR Manager", 1, 0), ("HR User", 1, 0))


def execute():
	if not frappe.db.exists("DocType", "Custom DocPerm"):
		return
	if not frappe.db.exists("Custom DocPerm", {"parent": DOCTYPE}):
		return
	made = json.loads(frappe.db.get_default(TRACE) or "[]")
	for role, read, write in ROWS:
		if frappe.db.exists("Custom DocPerm", {"parent": DOCTYPE, "role": role,
		                                       "permlevel": LEVEL}):
			continue
		row = frappe.get_doc({
			"doctype": "Custom DocPerm", "parent": DOCTYPE, "role": role,
			"permlevel": LEVEL, "read": read, "write": write, "export": 0,
		}).insert(ignore_permissions=True)
		made.append(row.name)
	frappe.db.set_default(TRACE, json.dumps(made))
	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)


def reverse():
	"""Both tables, and the field back to level 0. Touches no other row."""
	for name in json.loads(frappe.db.get_default(TRACE) or "[]"):
		if frappe.db.exists("Custom DocPerm", name):
			frappe.delete_doc("Custom DocPerm", name, force=True,
			                  ignore_permissions=True)
	frappe.db.delete("DocPerm", {"parent": DOCTYPE, "permlevel": LEVEL,
	                             "role": ("in", [r[0] for r in ROWS])})
	frappe.db.set_value("DocField", {"parent": DOCTYPE, "fieldname": "user"},
	                    "permlevel", 0, update_modified=False)
	frappe.db.set_default(TRACE, "[]")
	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)
