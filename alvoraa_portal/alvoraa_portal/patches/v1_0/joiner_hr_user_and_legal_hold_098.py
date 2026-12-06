"""Slice 098: HR User may write and create a joiner submission, and
`legal_hold` moves to permlevel 1.

**The DocType JSON carries both** for every site that reads the shipped rows
(`bench migrate` imports it). This patch exists for one kind of site only: one
whose DocType already has `Custom DocPerm` rows. Frappe reads those INSTEAD of
the shipped rows (`frappe/model/meta.py` `set_custom_permissions`), so such a
site would never see the JSON's new rows, and once `legal_hold` is at level 1
its HR Manager would lose the right to set it. On a site with NO custom row this
patch inserts nothing, because a first custom row would hide every shipped row
and lock HR Manager out. Safe to run twice.

What it does, only on such a site:
- HR User's level-0 row gets `write` and `create`. It is never given export,
  report, delete, import or share, and a hand-made `export` on that row is put
  back to 0. What it changed is recorded so the reverse can put it back.
- HR Manager and System Manager get a level-1 row (read, write) for `legal_hold`.
  HR User gets none: HR User cannot set or clear a hold.

The record of what it did is ONE `DefaultValue` key, merged on every run and
never overwritten, so a second run adds nothing.

`reverse()` is not listed in `patches.txt` and is run by hand, with Surbhi's
word, together with an image rollback (a rollback does not undo permission
rows). It is deliberately SMALLER than the forward step: HR User goes back to
read-only in both tables, and `legal_hold` is left at level 1 with its rows,
because putting it back to level 0 would let a lower role flip a hold the old
code still honours. Prove any landing by reading the live meta, never the
`modified` stamp.
"""

import json

import frappe

DOCTYPE = "Alvoraa Joiner Submission"
TRACE = "alvoraa_joiner_098_rows"
HOLD_ROLES = ("HR Manager", "System Manager")


def _trace():
	t = json.loads(frappe.db.get_default(TRACE) or "{}")
	t.setdefault("made", [])
	t.setdefault("changed", {})
	return t


def execute():
	if not frappe.db.exists("DocType", "Custom DocPerm"):
		return
	if not frappe.db.exists("Custom DocPerm", {"parent": DOCTYPE}):
		return
	t = _trace()

	row = frappe.db.get_value("Custom DocPerm", {"parent": DOCTYPE, "role": "HR User",
	                                             "permlevel": 0},
	                          ["name", "write", "create", "export"], as_dict=True)
	if row is None:
		made = frappe.get_doc({
			"doctype": "Custom DocPerm", "parent": DOCTYPE, "role": "HR User",
			"permlevel": 0, "read": 1, "write": 1, "create": 1, "export": 0,
		}).insert(ignore_permissions=True)
		t["made"].append(made.name)
	elif not (row.write and row.create) or row.export:
		# Remember the first state only: a second run must not overwrite it.
		t["changed"].setdefault(row.name, {"write": row.write, "create": row.create,
		                                   "export": row.export})
		frappe.db.set_value("Custom DocPerm", row.name,
		                    {"write": 1, "create": 1, "export": 0})

	for role in HOLD_ROLES:
		if frappe.db.exists("Custom DocPerm", {"parent": DOCTYPE, "role": role,
		                                       "permlevel": 1}):
			continue
		made = frappe.get_doc({
			"doctype": "Custom DocPerm", "parent": DOCTYPE, "role": role,
			"permlevel": 1, "read": 1, "write": 1, "export": 0,
		}).insert(ignore_permissions=True)
		t["made"].append(made.name)

	frappe.db.set_default(TRACE, json.dumps(t))
	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)


def reverse():
	"""HR User back to read-only in both tables. The level-1 rows and the
	field's level stay. Touches no other row."""
	t = _trace()
	rows = frappe.get_all("Custom DocPerm", filters={
		"parent": DOCTYPE, "role": "HR User", "permlevel": 0}, pluck="name")
	for name in rows:
		if name in t["made"]:
			frappe.delete_doc("Custom DocPerm", name, force=True,
			                  ignore_permissions=True)
			t["made"].remove(name)
		elif name in t["changed"]:
			# Only a row this patch changed. A row that already had write and
			# create before it ran is not ours to take them from.
			frappe.db.set_value("Custom DocPerm", name, t["changed"].pop(name))
	frappe.db.set_value("DocPerm", {"parent": DOCTYPE, "role": "HR User",
	                                "permlevel": 0}, {"write": 0, "create": 0})
	frappe.db.set_default(TRACE, json.dumps(t))
	frappe.db.commit()
	frappe.clear_cache(doctype=DOCTYPE)
