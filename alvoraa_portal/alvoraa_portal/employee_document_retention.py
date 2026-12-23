"""Counsel C3 and C9 (20 Dec 2026, slice 189): the first date-based deletion of an employee's documents,
and a defined end for the joiner audit trail. Once a day, a batch at a time, counts only in the log.

C3 keeps the documents of a person whose joiner row is on legal hold (that is the app's only hold).

DELETION SHIPS OFF (her decision, 20 Dec 2026). Nothing sets a clock at migrate. A System Manager fills in
"Keep the file for (months)" and "Counted from" on the three types, per company's site, after its dry-run
count, and blanks them again to switch off. The C9 pass does nothing until at least one clock is set.

C3, per document type, from two fields on `Employee Document Type` (`keep_months`, `counted_from`):
  recommended: Joiner offer letter 60 months and Joiner CV 6 months, both from the exit date; Joiner interview documents
  12 months from the joining date. Only the three types named in `CLOCKS`, only while HR only, and only with
  a "Counted from" that is explicitly Joining date or Exit date. Any other type with a number typed on it is
  ignored, so a tenant's own types stay as they are.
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

from hrms.alvoraa_employee_documents.employee_documents import COPY_PREFIX

ACCESS_LOG = "Alvoraa Photo Access Log"
DOC_TYPE = "Employee Document Type"
ROW = "Employee Document"
JOINER = "Alvoraa Joiner Submission"
SOURCE = "Employee document deleted by retention"
BATCH = 200                 # rows a night, so the first run on an old tenant cannot run for hours
AUDIT_YEARS = 5             # counsel's number for the joiner audit rows, not the employer's choice
# The three types this slice makes, with counsel's numbers. These are what a System Manager types in to switch a
# site on; nothing writes them. Only these names can ever carry a clock.
CLOCKS = {"Joiner offer letter": (60, "Exit date"), "Joiner CV": (6, "Exit date"),
          "Joiner interview documents": (12, "Joining date")}
# Every access-log source that belongs to the joiner feature, written out. A source added later does NOT join the
# five-year deletion until someone adds it here (and the test that compares this with the list of options fails).
JOINER_SOURCES = (
	"Joiner export (masked)", "Joiner export (not masked)", "Joiner purge", "Joiner sign-in made",
	"Joiner login handed over", "Joiner login message shown", "Joiner login sent to wrong number",
	"Joiner marked joined", "Joiner not here yet", "Joiner new date set", "Joiner did not join",
	"Joiner file copy retried", "Joiner payroll task done", "Joiner pressed by mistake reported",
	"Joiner press undone",
)
# Set by the undo on the audit rows it keeps (who opened the person's files), so the five-year pass finds them.
KEPT_BY_UNDO = "Kept when the Joined press was undone"


def let_system_managers_set_the_clocks():
	"""`keep_months` and `counted_from` sit at permission level 1: System Manager reads and writes, HR Manager only
	reads. The DocType file says so, but a site that has ever customised this DocType's permissions keeps its own
	rows (Custom DocPerm) and ignores the file's. On such a site this adds the two level-1 rows, once. On a site
	with no custom rows it does nothing, because the file's rows apply. Safe to run twice."""
	if not frappe.db.exists("Custom DocPerm", {"parent": DOC_TYPE}):
		return
	from frappe.permissions import add_permission, update_permission_property

	for role, write in (("System Manager", 1), ("HR Manager", 0)):
		if not frappe.db.exists("Custom DocPerm", {"parent": DOC_TYPE, "role": role, "permlevel": 1}):
			add_permission(DOC_TYPE, role, 1)
			if write:
				update_permission_property(DOC_TYPE, role, 1, "write", 1)


def _types():
	"""The types that carry a clock right now: one of the three, HR only, a number, and an explicit start."""
	return frappe.get_all(DOC_TYPE, filters={"name": ("in", list(CLOCKS)), "hr_only": 1, "keep_months": (">", 0),
	                                         "counted_from": ("in", ["Joining date", "Exit date"])},
	                      fields=["name", "keep_months", "counted_from"], limit_page_length=0)


def _due_rows(limit, types=None):
	"""Employee Document rows with a file whose clock has run out. `limit` None means all (the count script).
	`types` is only for the count script, to ask "what WOULD the recommended numbers delete"; the job never passes it."""
	row, emp, j = DocType(ROW), DocType("Employee"), DocType(JOINER)
	# Legal hold (the definition used, for her to confirm): the joiner row that made this Employee is on hold.
	held = frappe.qb.from_(j).select(j.employee).where((j.legal_hold == 1) & j.employee.isnotnull())
	out = []
	for t in (_types() if types is None else types):
		cutoff = add_months(getdate(today()), -t.keep_months)
		q = (frappe.qb.from_(row).join(emp).on(emp.name == row.parent)
		     .select(row.name, row.parent, row.attachment, row.earlier_copies, emp.company)
		     .where((row.parenttype == "Employee") & (row.document_type == t.name)
		            & (row.attachment.isnotnull()) & (row.attachment != "") & emp.name.notin(held)))
		if t.counted_from == "Exit date":
			q = q.where((emp.status == "Left") & emp.relieving_date.isnotnull() & (emp.relieving_date < cutoff))
		elif t.counted_from == "Joining date":
			q = q.where(emp.date_of_joining.isnotnull() & (emp.date_of_joining < cutoff))
		else:
			continue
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


def _persons_own_files(parent, url=None, names=()):
	"""The File rows that are THIS person's own copy, found by name (and, for the main file, by address AND name).
	An address alone is never enough: Frappe gives two files with the same bytes one address, so a rehire's CV,
	another record's file or a joiner row on legal hold can share it. A file is this person's own when it is
	  - named `empdoc-<employee>-...`, private and attached to nothing (what the Joined press and HR's hand-over
	    store), or
	  - attached to this Employee itself.
	Anything else is somebody else's and is left alone."""
	found = {}
	if url:
		for f in frappe.get_all("File", filters={"file_url": url}, fields=_FILE_FIELDS, limit_page_length=20):
			found[f.name] = f
	if names:
		for f in frappe.get_all("File", filters={"name": ("in", list(names))}, fields=_FILE_FIELDS, limit_page_length=50):
			found[f.name] = f
	prefix = f"{COPY_PREFIX}{parent}-"
	own, foreign = [], 0
	for f in found.values():
		if f.is_private and (f.file_name or "").startswith(prefix) and not f.attached_to_name:
			own.append(f.name)
		elif f.attached_to_doctype == "Employee" and f.attached_to_name == parent:
			own.append(f.name)
		else:
			foreign += 1
	return own, foreign


_FILE_FIELDS = ["name", "file_name", "is_private", "attached_to_doctype", "attached_to_name"]


def _delete_files(names):
	"""By name. Frappe keeps the bytes on disk while another File row holds the same content."""
	for name in names:
		frappe.delete_doc("File", name, force=True, ignore_permissions=True, delete_permanently=True)


def delete_the_copies_of(employee):
	"""Every copy the Joined press stored for this employee (`empdoc-<employee>-...`, private, unattached), by
	name. Used when a press is undone, so no copy outlives the person and none is later read as the next
	person's file when Frappe gives the same Employee name to someone new."""
	names = frappe.get_all("File", filters={"file_name": ("like", f"{COPY_PREFIX}{employee}-%"), "is_private": 1,
	                                        "attached_to_name": ("is", "not set")},
	                       pluck="name", limit_page_length=0)
	_delete_files(names)
	return len(names)


def delete_the_documents():
	"""C3. Returns {"deleted": n, "kept_no_exit_date": n}. Each row in its own savepoint: one bad row does not
	stop the batch. A second run finds nothing more to do."""
	done = 0
	for r in _due_rows(BATCH):
		frappe.db.savepoint("retention_row")
		try:
			olds = [c["file"] for c in json.loads(r["earlier_copies"] or "[]") if isinstance(c, dict) and c.get("file")]
			own, foreign = _persons_own_files(r["parent"], url=r["attachment"], names=olds)
			_delete_files(own)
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
			frappe.log_error(title="Employee document retention",
			                 message=f"Document row {r['name']} could not be deleted.\n{frappe.get_traceback()}")
	frappe.db.commit()
	return {"deleted": done, "kept_no_exit_date": left_with_no_date()}


def joiner_sources():
	"""The access-log sources of the joiner feature, written out in `JOINER_SOURCES` (never found by a name prefix)."""
	return list(JOINER_SOURCES)


def _is_the_joiners(log):
	"""An audit row the five-year pass may delete: one of the joiner sources, or one the undo kept (the row of
	who opened the person's files; the undo cleared its Employee link, set its company, and marked its reason)."""
	return log.source.isin(joiner_sources()) | (log.reason.like(f"%{KEPT_BY_UNDO}%") & (log.employee.isnull() | (log.employee == "")))


def _due_audit_rows(limit, types=None):
	"""Joiner rows (by name) that still hold audit rows and whose 5 years have passed. Two routes: the person
	joined and left (5 years after the exit date); the person never joined (5 years after the row closed, which
	includes a row the 90-day backstop erased and a press that was undone, because both are given a close date).
	Legal hold keeps both. Nothing happens until a clock is set on some type (deletion ships off)."""
	if not (_types() if types is None else types):
		return []
	j, emp, log = DocType(JOINER), DocType("Employee"), DocType(ACCESS_LOG)
	cutoff = add_months(getdate(today()), -12 * AUDIT_YEARS)
	has_rows = frappe.qb.from_(log).select(log.reference_name).where(_is_the_joiners(log))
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
	names = _due_audit_rows(BATCH)
	log = frappe.qb.DocType(ACCESS_LOG)
	for name in names:
		frappe.qb.from_(log).delete().where((log.reference_name == name) & _is_the_joiners(log)).run()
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
