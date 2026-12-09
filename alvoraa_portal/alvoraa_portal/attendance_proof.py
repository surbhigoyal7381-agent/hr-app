"""Proof on attendance fixes (slice 103, ALV-635).

A company can ask an employee to attach proof (a photo or PDF) to a fix they raise
for themselves. The rule lives on the Attendance Request document, so Desk, REST,
an import and the portal all meet it:

* `stamp_proof_required` (before_insert) writes whether THIS request needed proof,
  from what the company's switch said when it was raised. A caller's own value is
  ignored. Any doubt stamps 1 (fail closed).
* `guard_proof_fields` (validate) refuses a hand change to the stamp or to the
  "verified" fields. `read_only` protects nothing on save in Frappe.
* `require_proof_before_approval` (before_submit) refuses to approve a stamped
  request that has no private file. Declining never reaches it.

Everything else (the forms, the Approvals row) only draws what these decide.
"""

import frappe
from frappe import _
from frappe.utils import cint, get_datetime

REQUEST = "Attendance Request"
STAMP = "alvoraa_proof_required"
VERIFIED = ("alvoraa_proof_verified_by", "alvoraa_proof_verified_on", "alvoraa_proof_file")
PROOF_COLUMNS = (STAMP,) + VERIFIED


def missing_sentence():
	"""What an employee is told when they send a fix without the proof their company asks for."""
	return (_("Your company needs proof for this fix.") + " "
	        + _("Attach proof above, or ask your manager to raise it for you."))


def needs_sentence():
	return _("This request needs proof and has none. Decline it, or attach proof to it in Desk first.")


def proof_needed(company, held):
	"""Does this company ask for proof on this kind of fix? One fresh read, never the cache.
	An unreadable switch means yes."""
	from alvoraa_portal import held_day

	if not company:
		return True
	try:
		return bool(cint(frappe.db.get_value(
			"Company", company, held_day.PROOF_HELD if held else held_day.PROOF_FIX)))
	except Exception:
		return True


def stamp_proof_required(doc, method=None):
	"""before_insert. 1 only when the employee raises it themselves and their company's switch
	for this kind of fix is on. A manager's or HR's request, and the employee's replacement of
	a time they dispute (no screen can attach a file to it), are 0."""
	from alvoraa_portal import punch_fix

	doc.set(STAMP, 0)
	for field in VERIFIED:
		doc.set(field, None)
	if frappe.flags.get("punch_fix_replaces"):
		return
	try:
		user_id, company = frappe.db.get_value("Employee", doc.employee, ["user_id", "company"])
		own = bool(user_id) and (doc.get("owner") or frappe.session.user) == user_id
		if own and proof_needed(company, punch_fix.is_punch_fix(doc)):
			doc.set(STAMP, 1)
	except Exception:
		doc.set(STAMP, 1)


def _same(a, b):
	if a in (None, "") and b in (None, ""):
		return True
	try:
		return get_datetime(a) == get_datetime(b)
	except Exception:
		return str(a) == str(b)


def guard_proof_fields(doc, method=None):
	"""validate. Only `stamp_proof_required` writes the stamp and only `verify_proof` writes
	the verified fields (with db_set, which skips validate)."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	if cint(doc.get(STAMP)) != cint(before.get(STAMP)) or any(
			not _same(doc.get(f), before.get(f)) for f in VERIFIED):
		from hrms.alvoraa_hr_core.access import refuse
		refuse(_("The proof fields on a request cannot be changed by hand. Nothing was saved."),
		       "SEC-2", "Attendance Request save", REQUEST, doc.name)


def private_files(names):
	"""name -> list of {name, creation} for the private files on these requests.
	One query, whatever the number of requests."""
	out = {n: [] for n in names}
	if not names:
		return out
	for f in frappe.get_all("File", filters={
			"attached_to_doctype": REQUEST, "attached_to_name": ("in", list(names)), "is_private": 1},
			fields=["name", "attached_to_name", "creation"], order_by="creation asc",
			limit_page_length=0):
		out[f.attached_to_name].append(f)
	return out


def require_proof_before_approval(doc, method=None):
	"""before_submit. Submitting is approving."""
	if cint(doc.get(STAMP)) and not private_files([doc.name])[doc.name]:
		frappe.throw(needs_sentence())


def proof_columns():
	"""The proof columns this site has (a deploy without a migrate lacks them)."""
	try:
		return [c for c in PROOF_COLUMNS if frappe.db.has_column(REQUEST, c)]
	except Exception:
		return []


def proof_rows(rows):
	"""The proof line of every Approvals row, by request name. One query for the whole page.
	States: attached (a private file), needs (stamped, no file), none (not required, no file)."""
	files = private_files([r["name"] for r in rows])
	return {r["name"]: {
		"state": "attached" if files[r["name"]] else "needs" if cint(r.get(STAMP)) else "none",
	} for r in rows}
