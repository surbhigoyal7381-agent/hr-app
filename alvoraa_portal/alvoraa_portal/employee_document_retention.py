"""Counsel C3 and C9 (20 Dec 2026, slice 189): the first date-based deletion of an employee's documents,
and a defined end for the joiner audit trail. Once a day, a batch at a time, counts only in the log.

C3 keeps the documents of a person whose joiner row is on legal hold (that is the app's only hold).

C3, per document type, from two fields on `Employee Document Type` (`keep_months`, `counted_from`):
  Offer letter 60 months and CV 6 months, both from the exit date; Other interview documents 12 months from
  the joining date. A type with no `keep_months` is never touched, so a tenant's own types stay as they are.
  "Exit date" is `Employee.relieving_date`. A person marked Left with NO relieving date is kept and counted
  here, never deleted on a guess. An Active person's CV and offer letter are never deleted.

C9, the audit rows in `Alvoraa Photo Access Log` whose source starts "Joiner": 5 years after the person left,
or, for someone who never joined, 5 years after the joiner row closed. A joiner row on legal hold keeps its
rows. Rows of every other source are never touched.

Both are irreversible and backups cannot be restored yet (ALV-720), so `scripts/employee_document_clock_count.py`
prints what would go, and running it on a tenant is a switch-on blocker. Deleting goes straight at the child
rows: saving an Employee wipes the whole site's cache (ALV-724).
"""
import json

import frappe
from frappe.query_builder import DocType
from frappe.utils import add_months, getdate, today

ACCESS_LOG = "Alvoraa Photo Access Log"
DOC_TYPE = "Employee Document Type"
ROW = "Employee Document"
JOINER = "Alvoraa Joiner Submission"
SOURCE = "Employee document deleted by retention"
BATCH = 200                 # rows a night, so the first run on an old tenant cannot run for hours
AUDIT_YEARS = 5             # counsel's number for the joiner audit rows, not the employer's choice
CLOCKS = {"Offer letter": (60, "Exit date"), "CV": (6, "Exit date"),
          "Other interview documents": (12, "Joining date")}


def set_the_clocks():
	"""At migrate: put the three numbers on the three types this slice made, and only on a type that is
	HR only and has no clock yet. A tenant's own type of the same name is not HR only and is not touched."""
	if not frappe.db.exists("DocType", DOC_TYPE) or not frappe.get_meta(DOC_TYPE).has_field("keep_months"):
		return
	for name, (months, start) in CLOCKS.items():
		row = frappe.db.get_value(DOC_TYPE, name, ["hr_only", "keep_months"], as_dict=True)
		if row and row.hr_only and not row.keep_months:
			frappe.db.set_value(DOC_TYPE, name, {"keep_months": months, "counted_from": start}, update_modified=False)


def _types():
	return frappe.get_all(DOC_TYPE, filters={"keep_months": (">", 0)},
	                      fields=["name", "keep_months", "counted_from"], limit_page_length=0)


def _due_rows(limit):
	"""Employee Document rows with a file whose clock has run out. `limit` None means all (the count script)."""
	row, emp, j = DocType(ROW), DocType("Employee"), DocType(JOINER)
	# Legal hold (the definition used, for her to confirm): the joiner row that made this Employee is on hold.
	held = frappe.qb.from_(j).select(j.employee).where((j.legal_hold == 1) & j.employee.isnotnull())
	out = []
	for t in _types():
		cutoff = add_months(getdate(today()), -t.keep_months)
		q = (frappe.qb.from_(row).join(emp).on(emp.name == row.parent)
		     .select(row.name, row.parent, row.attachment, row.earlier_copies, emp.company)
		     .where((row.parenttype == "Employee") & (row.document_type == t.name)
		            & (row.attachment.isnotnull()) & (row.attachment != "") & emp.name.notin(held)))
		if t.counted_from == "Exit date":
			q = q.where((emp.status == "Left") & emp.relieving_date.isnotnull() & (emp.relieving_date < cutoff))
		else:
			q = q.where(emp.date_of_joining.isnotnull() & (emp.date_of_joining < cutoff))
		if limit:
			q = q.limit(limit - len(out))
		out += [dict(r, document_type=t.name) for r in q.run(as_dict=True)]
		if limit and len(out) >= limit:
			break
	return out


def left_with_no_date():
	"""Left employees holding a file of an exit-date type, with no relieving date: kept, and counted so HR
	can fill the date in."""
	row, emp = DocType(ROW), DocType("Employee")
	names = [t.name for t in _types() if t.counted_from == "Exit date"]
	if not names:
		return 0
	q = (frappe.qb.from_(row).join(emp).on(emp.name == row.parent).select(row.name)
	     .where((row.parenttype == "Employee") & row.document_type.isin(names) & (row.attachment != "")
	            & row.attachment.isnotnull() & (emp.status == "Left") & emp.relieving_date.isnull()))
	return len(q.run())


def _delete_a_file(url=None, name=None):
	"""One File row and its bytes (Frappe keeps the bytes while another row shares the same content)."""
	filters = {"name": name} if name else {"file_url": url}
	for f in frappe.get_all("File", filters=filters, pluck="name", limit_page_length=5):
		frappe.delete_doc("File", f, force=True, ignore_permissions=True, delete_permanently=True)


def delete_the_documents():
	"""C3. Returns {"deleted": n, "kept_no_exit_date": n}. Each row in its own savepoint: one bad row does not
	stop the batch. A second run finds nothing more to do."""
	done = 0
	for r in _due_rows(BATCH):
		frappe.db.savepoint("retention_row")
		try:
			for copy in json.loads(r["earlier_copies"] or "[]"):
				if isinstance(copy, dict) and copy.get("file"):
					_delete_a_file(name=copy["file"])
			_delete_a_file(url=r["attachment"])
			frappe.db.delete(ROW, {"name": r["name"]})
			frappe.get_doc({"doctype": ACCESS_LOG, "source": SOURCE, "employee": r["parent"], "company": r["company"],
			                "document_type": r["document_type"], "viewed_by": frappe.session.user,
			                "viewed_at": frappe.utils.now(), "viewed_on_date": today(),
			                "reason": "The file's keep period passed."}).insert(ignore_permissions=True)
			from hrms.alvoraa_employee_documents.employee_documents import refresh_summary

			refresh_summary(r["parent"])
			done += 1
		except Exception:
			frappe.db.rollback(save_point="retention_row")
			frappe.log_error(f"Could not delete a document by its clock on {r['parent']}", "Employee document retention")
	frappe.db.commit()
	return {"deleted": done, "kept_no_exit_date": left_with_no_date()}


def joiner_sources():
	"""Every source of the audit log that belongs to the joiner feature: the ones whose name starts 'Joiner'."""
	options = frappe.get_meta(ACCESS_LOG).get_field("source").options or ""
	return [o for o in options.split("\n") if o.startswith("Joiner")]


def _due_audit_rows(limit):
	"""Joiner rows (by name) that still hold audit rows and whose 5 years have passed. Two routes: the person
	joined and left; the person never joined and the row closed. Legal hold keeps both."""
	j, emp, log = DocType(JOINER), DocType("Employee"), DocType(ACCESS_LOG)
	sources = joiner_sources()
	if not sources:
		return []
	cutoff = add_months(getdate(today()), -12 * AUDIT_YEARS)
	has_rows = (frappe.qb.from_(log).select(log.reference_name).where(log.source.isin(sources)))
	left = (frappe.qb.from_(j).join(emp).on(emp.name == j.employee).select(j.name)
	        .where((j.legal_hold == 0) & (emp.status == "Left") & emp.relieving_date.isnotnull()
	               & (emp.relieving_date < cutoff) & j.name.isin(has_rows)).limit(limit))
	never = (frappe.qb.from_(j).select(j.name)
	         .where((j.legal_hold == 0) & (j.employee.isnull() | (j.employee == "")) & j.closed_on.isnotnull()
	                & (j.closed_on < cutoff) & j.name.isin(has_rows)).limit(limit))
	names = [r[0] for r in left.run()] + [r[0] for r in never.run()]
	return names[:limit]


def delete_the_audit_rows():
	"""C9. Returns the number of joiner rows whose audit rows were deleted (not the number of audit rows)."""
	sources = joiner_sources()
	names = _due_audit_rows(BATCH)
	for name in names:
		frappe.db.delete(ACCESS_LOG, {"reference_name": name, "source": ("in", sources)})
	if names:
		frappe.db.commit()
	return len(names)


def daily():
	"""The scheduled entry. Counts only in the log: no name, no file, no number of a person."""
	docs = delete_the_documents()
	audit = delete_the_audit_rows()
	if docs["deleted"] or audit or docs["kept_no_exit_date"]:
		frappe.logger("alvoraa").info(f"employee document retention: {docs['deleted']} file row(s) deleted, "
		                              f"{docs['kept_no_exit_date']} kept for no exit date, {audit} joiner audit trail(s) ended")
	return {**docs, "audit": audit}
