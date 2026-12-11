# Copyright (c) 2026, Alvoraa and contributors
# For license information, please see license.txt

"""Slice 174: old loans and advances brought in with a balance.

A running loan or advance from the old books comes in as an Employee Advance row with the marker
`alvoraa_opening` set (fields in `advance_loans.FIELDS`). There is no new DocType, job or app.

THE PATH. HR Manager checks a file (`check_file`): every row is tested, and only a file with NO refused
row is saved, as invisible Draft rows with a batch id. The importer sends it (`send_batch`, state Sent) or
deletes it (`delete_draft`). A different person, a Loan Approver of every company in the batch who is not in
it, types the total from the old books (`confirm_batch`). Only then, in ONE transaction, the plain
Loan EMI / Advance Recovery deductions listed at Check are removed, one recurring Additional Salary is made
for each row and the rows are submitted. No money is paid out. The employee is told nothing (PRIV-3).

THE DOOR. The rules of slice 095 (`advance_loans`) refuse any write to a marked row unless an in-process
flag is set (`alvoraa_opening_import`, `alvoraa_opening_confirm`). A flag is not a field, so no browser,
REST call or Data Import can send it. These methods set it only after their own role checks.

NO COMMIT in `confirm_batch`: the request commits once at its end, so a failure rolls everything back.
A refusal that must leave a record (wrong total, importer, failed confirm) RETURNS `{"ok": false}` after
writing its Access Log row, so the request commits the record; a throw would roll the record back.

`ignore_permissions` is raised only after a role check: in `confirm_batch`, for the writes a Loan Approver
cannot make by right (the Additional Salary rows made, cancelled or deleted, the submit of each row, and the
audit row), and in `delete_draft`, after `_own_waiting`, for the importer's own Draft or Sent rows.
"""

import io
import json
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import frappe
from frappe import _
from frappe.model.naming import getseries
from frappe.utils import add_months, add_to_date, cint, flt, get_first_day, get_last_day, getdate, now_datetime, nowdate

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal import advance_access as aa
from alvoraa_portal import advance_loans as al

DT = al.DT
COLUMNS = ("Employee ID", "Kind", "Started on", "Original amount", "Monthly amount", "Months paid",
           "Months left", "Balance now", "Signed sheet held")
MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000
MAX_UNZIPPED = 50 * 1024 * 1024
PAGE = 15
WRONG_LIMIT = 3
PURPOSE = "Brought in from earlier records"
FORMULA_START = ("=", "+", "-", "@")
NOT_AVAILABLE = "This page is not available to you."

# The Access Log "method" of each event: one row per event, never a name, an amount or a file (SEC-11).
A_TEMPLATE, A_CHECK, A_SEND, A_DELETE = "Old loans: template", "Old loans: check", "Old loans: send", "Old loans: delete"
A_WRONG, A_CONFIRM, A_REFUSED = "Old loans: wrong total", "Old loans: confirm", "Old loans: refused"


# ── small helpers ───────────────────────────────────────────────────────────

def _audit(action, batch=None, **counts):
	"""One Access Log row (user, time, batch id, counts, the batch SUM). In the request's own transaction, so
	a failed action leaves none, and a REFUSED one (which returns) leaves its row."""
	frappe.get_doc({"doctype": "Access Log", "user": frappe.session.user, "export_from": DT,
	                "reference_document": batch, "method": action,
	                "filters": json.dumps(counts, sort_keys=True, default=str) if counts else None}).insert(ignore_permissions=True)


WHY = {   # the refusal reasons an audit row can hold: fixed words, so no person's name is ever logged
	"not_found": "the batch was not found",
	"other_company": "the batch has people from a company the confirmer is not a Loan Approver for",
	"importer": "the person who sent the batch tried to confirm it",
	"in_batch": "a person in the batch tried to confirm it",
	"locked": "confirming was locked after three totals that did not match",
	"not_waiting": "the batch was already confirmed or was no longer waiting",
	"recheck": "a check made at confirm time found a row that can no longer be brought in",
	"failed": "writing the batch failed, so everything was rolled back",
	"send_recheck": "a row no longer passes its checks",
}


def _who(user):
	return frappe.db.get_value("User", user, "full_name") or user


def _stamp(when):
	return frappe.utils.get_datetime(when).strftime("%-d %b %Y %H:%M")


def _batch_log(batch):
	"""The batch history in plain words, built from its Access Log rows (counts only, SEC-11). Who uploaded, how many
	rows were accepted or refused, who sent, who confirmed or why a confirm was refused, how many went live. It never
	shows the batch total (D-A): the wrong-total line carries no figure and no direction."""
	logs = frappe.get_all("Access Log", filters={"export_from": DT, "reference_document": batch},
	                      fields=["user", "method", "filters", "creation"], order_by="creation asc, name asc")
	first = frappe.db.get_value(DT, {al.O_BATCH: batch, al.OPENING: 1}, al.O_FIRST)
	out = []
	for lg in logs:
		c = json.loads(lg.filters or "{}")
		at, who = _stamp(lg.creation), _who(lg.user)
		if lg.method == A_CHECK:
			line = _("{0} · {1} uploaded the file. {2} rows checked, {3} accepted, {4} refused. Saved as a draft: nobody is deducted yet.").format(
				at, who, c.get("rows", 0), c.get("saved", 0), c.get("refused", 0))
		elif lg.method == A_SEND:
			line = _("{0} · {1} sent the batch ({2} rows) to a second person to confirm.").format(at, who, c.get("rows", 0))
		elif lg.method == A_DELETE:
			line = _("{0} · {1} deleted the batch ({2} rows). Nothing else changed.").format(at, who, c.get("rows", 0))
		elif lg.method == A_WRONG:
			line = _("{0} · {1} typed a total that did not match. Nothing went live.").format(at, who)
		elif lg.method == A_CONFIRM:
			line = _("{0} · {1} confirmed the batch. {2} rows went live, {3} plain deductions were removed, the first deduction month is {4}.").format(
				at, who, c.get("rows", 0), c.get("removed", 0), _month(first) if first else "-")
		elif lg.method == A_REFUSED:
			line = _("{0} · {1}: the confirm or send was refused because {2}. Nothing went live.").format(
				at, who, _(WHY.get(c.get("why"), "of a rule that protects the batch")))
		else:
			continue
		out.append(line)
	return out


def _hr_scope(endpoint):
	"""The companies the caller may bring loans in for: HR Manager only. A System Manager with no HR Manager
	role gets nothing (D-B), because `_hr_companies` tests the role first."""
	companies = aa._hr_companies(frappe.session.user)
	if not companies:
		access.refuse(_("Only an HR Manager can bring in old loans and advances."), "SEC-1", endpoint, DT)
	return companies


def _approver_scope(endpoint):
	companies = aa._approver_companies(frappe.session.user)
	if not companies:
		access.refuse(_("Only a Loan Approver can confirm a batch of old loans and advances."), "SEC-4", endpoint, DT)
	return companies


TOTAL_WORDS = 15      # digits: more than any real total, and short enough that nothing slow is ever built from a cell


def _whole(v):
	"""A whole number, or None. Not a bool, not 500.5, not an exponent like 1e400000, not text that is not a number.
	Long or exponent text is refused before any number is built from it."""
	if isinstance(v, bool) or v is None:
		return None
	if isinstance(v, int):
		return v if abs(v) < 10 ** TOTAL_WORDS else None
	if isinstance(v, float):
		return int(v) if abs(v) < 10 ** TOTAL_WORDS and v == int(v) else None
	if isinstance(v, str):
		m = re.fullmatch(r"(-?\d{1,%d})(\.0*)?" % TOTAL_WORDS, v.strip().replace(",", ""))
		return int(m.group(1)) if m else None
	return None


def _date(v):
	if isinstance(v, datetime):
		return v.date()
	if isinstance(v, date):
		return v
	if isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v.strip()):
		try:
			return getdate(v.strip())
		except Exception:
			return None
	return None


def _text(v):
	return "" if v is None else (str(int(v)) if isinstance(v, float) and v == int(v) else str(v)).strip()


def _shown(v):
	"""A cell's value as the HR Manager typed it, for an error that says what was wrong."""
	t = _text(v.date() if isinstance(v, datetime) else v)
	return '"{0}"'.format(t[:40]) if t else _("nothing")


def _month(d):
	return getdate(d).strftime("%b %Y")


def _first_month(v):
	"""The first day of the month HR picked, or None. 'YYYY-MM' or a date."""
	try:
		s = str(v or "").strip()
		return get_first_day(getdate(s + "-01" if re.fullmatch(r"\d{4}-\d{2}", s) else s)) if s else None
	except Exception:
		return None


def _select(table, fields, conds, lock=False, order=None):
	"""One set-based read. `lock` makes it a locking read (FOR UPDATE): a plain read after a lock can see an
	old snapshot (095's own comment, SEC-5), and every re-check at Confirm must see the latest rows."""
	t = frappe.qb.DocType(table)
	q = frappe.qb.from_(t).select(*[t[f] for f in fields])
	for c in conds(t):
		q = q.where(c)
	if order:
		q = q.orderby(t[order])
	if lock:
		q = q.for_update()
	return q.run(as_dict=True)


# ── the file ────────────────────────────────────────────────────────────────

def _not_template():
	return _("This file is not the template. Download the template and copy your rows into it.")


def _read_file():
	"""The uploaded file, read in this request and never saved (no File row, SEC-8). Returns (rows, error)."""
	f = frappe.request.files.get("file") if getattr(frappe, "request", None) else None
	if not f:
		return None, _("Choose a file first.")
	content = f.stream.read(MAX_BYTES + 1)
	if len(content) > MAX_BYTES:
		return None, _("This file is bigger than 2 MB. The template with up to {0} rows is much smaller. "
		               "Copy your rows into the template and try again.").format(MAX_ROWS)
	if content[:2] == b"PK":
		try:
			z = zipfile.ZipFile(io.BytesIO(content))
			names = z.namelist()
			if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
				return None, _not_template()
			if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
				return None, _not_template()
			from openpyxl import load_workbook

			wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
			rows = [list(r) for r in wb.active.iter_rows(min_row=1, max_row=MAX_ROWS + 3, max_col=11, values_only=True)]
			wb.close()
		except Exception:
			return None, _not_template()
	else:
		if b"\x00" in content:
			return None, _not_template()
		from frappe.utils.csvutils import read_csv_content

		try:
			rows = [list(r) for r in read_csv_content(content)]
		except Exception:
			return None, _not_template()
	rows = [r for r in rows if any(_text(c) for c in r)]
	if not rows:
		return None, _not_template()
	header = [_text(c).lower() for c in rows[0]]
	if header[:9] != [c.lower() for c in COLUMNS] or any(header[9:]):
		return None, _not_template()
	data = rows[1:]
	if len(data) > MAX_ROWS:
		return None, _("This file has more than {0} rows. Split it into smaller files and bring them in one after the other.").format(MAX_ROWS)
	if any(_text(c) for r in data for c in r[9:]):
		return None, _not_template()
	return data, None


def _parse(raw):
	"""One data row to values, or (None, reason). Each reason names its column."""
	emp, kind, started, original, emi, paid, left, balance, signed = (list(raw) + [None] * 9)[:9]
	emp, kind, signed = _text(emp), _text(kind), _text(signed)
	for col, v in (("Employee ID", emp), ("Kind", kind), ("Signed sheet held", signed)):
		if v.startswith(FORMULA_START):
			return None, _("The {0} column starts with {1}, which a spreadsheet reads as a formula. Type plain text, then upload again.").format(col, v[0])
	if not emp:
		return None, _("The Employee ID is empty. Fill it in, or remove the row, then upload again.")
	k = {"loan": "Loan", "advance": "Advance"}.get(kind.lower())
	if not k:
		return None, _("Kind must be Loan or Advance, but the file has {0}. Correct it, then upload again.").format(_shown(kind))
	d = _date(started)
	if not d:
		return None, _("Started on must be a date cell or text like 2026-08-01, but the file has {0}. Correct it, then upload again.").format(_shown(started))
	if d > getdate(nowdate()):
		return None, _("Started on {0} is in the future. Use the date the loan or advance really started, then upload again.").format(d.strftime("%-d %b %Y"))
	nums = {}
	for col, v, low in (("Original amount", original, 1), ("Monthly amount", emi, 1), ("Balance now", balance, 1),
	                    ("Months paid", paid, 0), ("Months left", left, 1)):
		n = _whole(v)
		if n is None or n < low:
			return None, (_("{0} must be a whole number of rupees above 0, but the file has {1}. Correct it, then upload again.").format(col, _shown(v))
			              if "amount" in col.lower() or col == "Balance now"
			              else _("{0} must be a whole number, {1} or more, but the file has {2}. Correct it, then upload again.").format(col, low, _shown(v)))
		nums[col] = n
	s = {"yes": 1, "no": 0}.get(signed.lower())
	if s is None:
		return None, _("Signed sheet held must be Yes or No, but the file has {0}. Correct it, then upload again.").format(_shown(signed))
	return {"employee": emp, "kind": k, "started": d, "original": nums["Original amount"], "emi": nums["Monthly amount"],
	        "paid": nums["Months paid"], "left": nums["Months left"], "balance": nums["Balance now"], "signed": s}, None


# ── the checks both Check and Confirm run (one copy) ────────────────────────

def _plain_deductions(conds, first, lock=False):
	"""Loan EMI / Advance Recovery rows made by hand (or by Data Import): live, not tied to any Employee Advance, still
	running on or after the first month. {employee: [dict]}, each with the slip it was taken in (or None)."""
	rows = _select("Additional Salary", ["name", "employee", "salary_component", "amount", "from_date", "to_date",
	                                     "payroll_date", "is_recurring", "docstatus", "ref_doctype"],
	               lambda t: [t.salary_component.isin(list(al.COMPONENTS)), t.docstatus < 2, t.disabled == 0] + conds(t), lock)
	rows = [r for r in rows if r.ref_doctype != DT]
	names = [r.name for r in rows]
	if not names:
		return {}
	linked = set(frappe.get_all(DT, filters={al.DEDUCTION: ["in", names]}, pluck=al.DEDUCTION))
	used = {}
	for d in _select("Salary Detail", ["additional_salary", "parent"],
	                 lambda t: [t.additional_salary.isin(names), t.parenttype == "Salary Slip"], lock):
		used.setdefault(d.additional_salary, []).append(d.parent)
	slips = {s.name: s for s in _select("Salary Slip", ["name", "end_date"],
	                                    lambda t: [t.name.isin(sorted({p for v in used.values() for p in v})), t.docstatus == 1], lock)} \
		if used else {}
	out = {}
	for r in rows:
		if r.name in linked:
			continue
		if cint(r.is_recurring):
			if r.to_date and getdate(r.to_date) < first:
				continue
		elif not r.payroll_date or getdate(r.payroll_date) < first:
			continue
		taken = [slips[p] for p in used.get(r.name, []) if p in slips]
		r.slip = max((getdate(s.end_date) for s in taken), default=None)
		out.setdefault(r.employee, []).append(r)
	return out


def plain_line(r):
	"""One plain deduction as one line of text, kept on the draft row so Confirm knows what was listed."""
	frm = r.from_date if cint(r.is_recurring) else r.payroll_date
	return " | ".join([r.name, r.salary_component, str(int(flt(r.amount))), str(frm or "-"), str(r.to_date or "-")])


def _plain_sentence(r, first_name):
	frm = r.from_date if cint(r.is_recurring) else r.payroll_date
	span = _month(frm) if not r.to_date or not cint(r.is_recurring) else "{0} to {1}".format(_month(frm), _month(r.to_date))
	return _("Will remove: Additional Salary {0}, {1} {2} a month for {3}, {4}. It is removed when the second person confirms, "
	         "so {3} is not deducted twice.").format(r.name, r.salary_component, al.rupees(r.amount), first_name, span)


def _assess(items, first, scope, exclude_batch=None, lock=False, caller=None):
	"""The per-row rules of spec 6 that read the database. `items` are dicts with employee, kind. Returns
	({employee: reason or None}, {employee: [plain rows]}, ["company with no advance account"]). Set-based: a
	handful of queries however many rows. `lock` makes every read a locking read (Confirm)."""
	ids = sorted({i["employee"] for i in items})
	emps = {e.name: e for e in _select("Employee", ["name", "employee_name", "status", "company", "relieving_date",
	                                                  "date_of_joining", "user_id", "salary_currency"],
	                                   lambda t: [t.name.isin(ids)], lock, order="name")}
	defaults = {c.name: c.default_currency for c in _select("Company", ["name", "default_currency"],
	                                                       lambda t: [t.name.isin(sorted({e.company for e in emps.values()}))], False)}
	for e in emps.values():
		e.salary_currency = e.salary_currency or defaults.get(e.company)
	assigned = {r.employee for r in _select("Salary Structure Assignment", ["employee"],
	                                        lambda t: [t.employee.isin(ids), t.docstatus == 1], lock)}
	covered = {r.employee for r in _select("Salary Slip", ["employee"],
	                                       lambda t: [t.employee.isin(ids), t.docstatus == 1,
	                                                  t.start_date <= get_last_day(first), t.end_date >= first], lock)}
	existing = _select(DT, ["name", "employee", al.KIND, al.DECLINED, al.NA, al.MONTHS, al.EMI, al.DEDUCTION, al.OPENING,
	                        al.O_BATCH, al.O_STATE, al.O_PAID, al.O_LEFT, "docstatus", "creation", "posting_date"],
	                   lambda t: [t.employee.isin(ids), t.docstatus != 2], lock)
	dnames = [r.get(al.DEDUCTION) for r in existing if r.get(al.DEDUCTION)]
	deductions = {d.name: d for d in _select("Additional Salary", ["name", "docstatus", "from_date", "to_date"],
	                                         lambda t: [t.name.isin(dnames)], lock)} if dnames else {}
	today = getdate(nowdate())
	blocking = {}
	for r in existing:
		if exclude_batch and r.get(al.O_BATCH) == exclude_batch:
			continue
		if al.is_opening(r) or (r.get(al.KIND) == "Loan" and not cint(r.get(al.DECLINED)) and not cint(r.get(al.NA))):
			loan = al._loan_row(r, deductions, today)
			if not loan["closed"]:
				blocking.setdefault(r.employee, _blocking_text(r, loan))
	plain = _plain_deductions(lambda t: [t.employee.isin(ids)], first, lock)
	problems = {}
	for emp_id in ids:
		e = emps.get(emp_id)
		reason = None
		if not e or e.company not in scope:
			reason = _("This Employee ID was not found in the companies you manage. Check the ID against the Employee list, then upload again.")
		elif caller and e.user_id == caller:
			reason = _("This is your own loan, so another HR Manager must bring it in. Remove the row and ask a colleague.")
		elif e.status != "Active":
			reason = (_("Left on {0}. People who have left are not brought in. Remove the row.").format(
				getdate(e.relieving_date).strftime("%-d %b %Y")) if e.status == "Left" and e.relieving_date
				else _("This person is not an active employee. Remove the row."))
		elif not e.salary_currency:
			reason = _("This person has no salary currency on the employee record. Ask HR to set it, then upload the file again.")
		elif emp_id not in assigned:
			reason = _("This person has no salary structure on file, so a deduction cannot be made. Ask payroll to add it, then upload the file again.")
		elif e.date_of_joining and getdate(e.date_of_joining) > get_last_day(first):
			reason = _("This person joined on {0}, after the first deduction month. Remove the row.").format(
				getdate(e.date_of_joining).strftime("%-d %b %Y"))
		elif emp_id in blocking:
			reason = _("{0} already has {1}. One open loan at a time. Remove the row, or delete that draft or end that loan first, "
			           "then upload again.").format(e.employee_name, blocking[emp_id])
		elif emp_id in covered:
			reason = _("A salary slip for {0} is already submitted for {1}, so the deduction cannot start then. "
			           "Pick a later first month, then upload again.").format(first.strftime("%B %Y"), e.employee_name)
		else:
			for r in plain.get(emp_id, []):
				if r.slip:
					reason = _("The {0} deduction {1} was already taken in the {2} slip, so it cannot be removed here. "
					           "End it by hand on its own page, then upload the file again.").format(
						r.salary_component, r.name, _month(r.slip))
					break
		problems[emp_id] = reason
	accounts = {c: frappe.db.get_value("Company", c, "default_employee_advance_account")
	            for c in sorted({e.company for e in emps.values() if e.company in scope})}
	no_account = [c for c, a in accounts.items() if not a]
	return problems, plain, no_account, emps


def _blocking_text(r, loan):
	"""'an open loan in Alvora (brought in on 11 Dec 2026, Rs 27,500 still to pay)': what stands in the way of a new row."""
	kind = _("loan") if r.get(al.KIND) == "Loan" else _("advance")
	if al.is_opening(r) and r.get(al.O_STATE) != al.LIVE:
		what = _("a draft old {0} {1} in batch {2}, saved on {3}").format(kind, r.name, r.get(al.O_BATCH), getdate(r.creation).strftime("%-d %b %Y"))
	else:
		when = getdate(r.creation).strftime("%-d %b %Y")
		what = _("an open {0} in Alvora ({1}, {2} on {3}").format(kind, r.name, _("brought in") if al.is_opening(r) else _("requested"), when)
		what += (_(", {0} still to pay)").format(al.rupees(loan["owed"])) if loan.get("owed") else ")")
	return what


def _no_account_text(companies):
	return _("The company {0} has no default Employee Advance account, so nothing can be brought in for it. "
	         "Ask an accountant to set it, then upload the file again.").format(", ".join(companies))


# ── the HR Manager's methods ────────────────────────────────────────────────

@frappe.whitelist(methods=["POST"])
def template():
	"""The blank template: nine headers and nothing else (PRIV-1). Not kept anywhere; one Access Log row."""
	al._no_store()
	_hr_scope("old_loans_template")
	_audit(A_TEMPLATE)
	from frappe.utils.xlsxutils import build_xlsx_response

	build_xlsx_response([list(COLUMNS)], "old-loans-template")


@frappe.whitelist(methods=["POST"])
def check_file(first_month=None):
	"""Read the uploaded file (in this request, never saved) and test every row. ANY refused row: nothing is saved
	and every refused row is listed with its reason. Every row passes: the rows are saved as invisible Drafts under
	one batch id. Returns a value, never throws for a bad file, so the audit row of the attempt stays."""
	al._no_store()
	scope = _hr_scope("old_loans_check")
	user = frappe.session.user
	first = _first_month(first_month)
	data, err = _read_file()
	if err:
		_audit(A_CHECK, refused_file=1)
		return {"ok": False, "file_error": err}
	if not first or first < get_first_day(nowdate()):
		return {"ok": False, "file_error": _("Pick the first deduction month. It can be this month or a later one.")}
	parsed, seen, rows = [], {}, []
	for idx, raw in enumerate(data):
		n = idx + 2
		vals, reason = _parse(raw)
		if vals and vals["balance"] != vals["emi"] * vals["left"]:
			reason = _("{0} months × {1} = {2}, but the balance says {3}. Correct the balance or the months left, then upload again.").format(
				vals["left"], al.rupees(vals["emi"]), al.rupees(vals["emi"] * vals["left"]), al.rupees(vals["balance"]))
		if vals and not reason:
			if vals["employee"] in seen:
				reason = _("This Employee ID is already in this file at row {0}. One open loan at a time. Remove one of the two rows, then upload again.").format(seen[vals["employee"]])
			else:
				seen[vals["employee"]] = n
		row = {"n": n, "id": _text(raw[0]) if raw else "", "reason": reason, "plain": [], "signed": 0}
		if vals:
			row.update(kind=vals["kind"], emi=vals["emi"], paid=vals["paid"], left=vals["left"], signed=vals["signed"],
			           owed=vals["emi"] * vals["left"], last=_month(add_months(first, vals["left"] - 1)))
			parsed.append((row, vals))
		rows.append(row)
	items = [v for _r, v in parsed if not _r["reason"]]
	problems, plain, no_account, emps = _assess(items, first, scope, caller=user) if items else ({}, {}, [], {})
	for row, vals in parsed:
		if row["reason"]:
			continue
		e = emps.get(vals["employee"])
		row["reason"] = problems.get(vals["employee"])
		if e:
			row["name"] = e.employee_name
			if not row["reason"]:
				row["plain"] = [_plain_sentence(p, e.employee_name or e.name) for p in plain.get(e.name, [])]
	ids = sorted({r["id"] for r in rows if r["id"]})
	known = {e.name: e.employee_name for e in _select("Employee", ["name", "employee_name"],
	                                                  lambda t: [t.name.isin(ids), t.company.isin(sorted(scope))])} if ids else {}
	for r in rows:
		if r["reason"]:
			who = (r["id"] + " " + known[r["id"]]) if r["id"] in known else r["id"]
			r["message"] = _("Row {0} · {1}: {2}").format(r["n"], who, r["reason"]) if who else _("Row {0}: {1}").format(r["n"], r["reason"])
	ready = [r for r in rows if not r["reason"]]
	refused = [r for r in rows if r["reason"]]
	out = {"ok": True, "batch": None, "rows": rows, "ready": len(ready), "refused": len(refused),
	       "plain_count": sum(len(r["plain"]) for r in ready), "signed": sum(r["signed"] for r in ready),
	       "owed": sum(r["owed"] for r in ready), "monthly": sum(r["emi"] for r in ready), "first": str(first),
	       "first_label": first.strftime("%b %Y")}
	names = {v["employee"] for _r, v in parsed}
	out["not_in_file"] = _not_in_file(scope, names, first)
	if no_account and not refused:
		_audit(A_CHECK, rows=len(rows), refused_file=1)
		return {"ok": False, "file_error": _no_account_text(no_account)}
	if refused or not rows:
		_audit(A_CHECK, rows=len(rows), refused=len(refused), saved=0)
		out["log"] = [_("{0} · {1} uploaded the file. {2} rows checked, {3} accepted, {4} refused. Nothing was saved, "
		                "because the whole file goes in together. Fix the refused rows and upload again.").format(
			_stamp(now_datetime()), _who(user), len(rows), len(ready), len(refused))]
		return out
	out["batch"] = _save_draft(parsed, emps, plain, first)
	_audit(A_CHECK, out["batch"], rows=len(rows), refused=0, saved=len(rows), total=out["owed"])
	out["log"] = _batch_log(out["batch"])
	return out


def _not_in_file(scope, names, first):
	rows = _plain_deductions(lambda t: [t.company.isin(list(scope))], first)
	ids = sorted(e for e in rows if e not in names)
	return {"count": len(ids), "ids": ids[:20]}


def _save_draft(parsed, emps, plain, first):
	"""Allocate the batch id only now that every row passed, then one Draft row each. Inserted with the caller's own
	create right; the flag lets the 095 guard know it is this method."""
	key = "OB-{0}-".format(nowdate()[:7])
	batch = key + getseries(key, 3)
	for row, v in sorted(parsed, key=lambda p: p[1]["employee"]):
		e = emps[v["employee"]]
		doc = frappe.get_doc({
			"doctype": DT, "employee": e.name, "company": e.company, "posting_date": v["started"], "purpose": PURPOSE,
			"advance_amount": v["original"], "currency": e.salary_currency, "repay_unclaimed_amount_from_salary": 0,
			al.KIND: v["kind"], al.EMI: v["emi"], al.MONTHS: v["paid"] + v["left"], al.OPENING: 1, al.O_BATCH: batch,
			al.O_STATE: al.DRAFT, al.O_PAID: v["paid"], al.O_LEFT: v["left"], al.O_FIRST: first, al.O_SIGNED: v["signed"],
			al.O_REMOVED: "\n".join(plain_line(p) for p in plain.get(e.name, [])),
		})
		doc.flags.alvoraa_opening_import = True
		doc.insert()
	return batch


def _batch_rows(batch, lock=False):
	return _select(DT, ["name", "employee", "company", "owner", "docstatus", "posting_date", "advance_amount", al.KIND, al.EMI,
	                    al.O_PAID, al.O_LEFT, al.O_STATE, al.O_FIRST, al.O_SIGNED, al.O_REMOVED, al.O_SENT_ON, "employee_name"],
	               lambda t: [t[al.O_BATCH] == batch, t[al.OPENING] == 1], lock, order="name")


def _items(rows):
	return [{"employee": r.employee, "kind": r.get(al.KIND)} for r in rows]


@frappe.whitelist(methods=["POST"])
def send_batch(batch):
	"""The importer sends a Draft to a second person. Idempotent: a batch already Sent is a no-op, not an error."""
	al._no_store()
	scope = _hr_scope("old_loans_send")
	rows = _own_waiting(batch, scope, "old_loans_send")
	if all(r.get(al.O_STATE) == al.SENT for r in rows):
		return {"ok": True, "batch": batch, "state": al.SENT}
	first = getdate(rows[0].get(al.O_FIRST))
	problems, _p, no_account, _e = _assess(_items(rows), first, scope, exclude_batch=batch)
	bad = next(((r, problems.get(r.employee)) for r in rows if problems.get(r.employee)), None)
	if bad:
		_audit(A_REFUSED, batch, why="send_recheck")
		return {"ok": False, "log": _batch_log(batch),
		        "reason": _("{0} {1}: {2} Nothing was sent. Delete this draft and upload the file again.").format(
			bad[0].employee, bad[0].employee_name, bad[1])}
	if no_account:
		return {"ok": False, "reason": _no_account_text(no_account)}
	frappe.db.set_value(DT, {al.O_BATCH: batch, al.OPENING: 1}, {al.O_STATE: al.SENT, al.O_SENT_ON: now_datetime()})
	_audit(A_SEND, batch, rows=len(rows))
	return {"ok": True, "batch": batch, "state": al.SENT, "log": _batch_log(batch)}


def _own_waiting(batch, scope, endpoint):
	"""The caller's own Draft or Sent batch, locked. Anyone else's, a Live one, or none: refused."""
	if not isinstance(batch, str) or not batch:
		frappe.throw(_("Choose a batch."))
	rows = _batch_rows(batch, lock=True)
	user = frappe.session.user
	if (not rows or any(r.owner != user or r.company not in scope for r in rows)
	        or any(r.docstatus != 0 or r.get(al.O_STATE) not in (al.DRAFT, al.SENT) for r in rows)):
		access.refuse(_("This batch was not found, or it is not yours to change, or it is already live."),
		              "SEC-3", endpoint, DT, batch)
	return rows


@frappe.whitelist(methods=["POST"])
def delete_draft(batch):
	"""The importer deletes a Draft or Sent batch. Nothing else changes: the plain deductions stay. Deleted for good
	(no copy in Deleted Document, which would keep a readable debt balance)."""
	al._no_store()
	scope = _hr_scope("old_loans_delete")
	rows = _own_waiting(batch, scope, "old_loans_delete")
	for r in rows:
		frappe.delete_doc(DT, r.name, flags={"alvoraa_draft_delete": True}, ignore_permissions=True, delete_permanently=True)
	_audit(A_DELETE, batch, rows=len(rows))
	return {"ok": True, "deleted": len(rows), "log": _batch_log(batch)}


# ── the second person ───────────────────────────────────────────────────────

def _my_and_waiting(user, hr, approver):
	"""{batch: [rows]} the caller may see on this screen: their own Draft or Sent batches (they made the file, so they
	may see its figures) and the Sent batches of the companies they are a Loan Approver for."""
	fields = ["name", "employee", "company", "owner", "posting_date", al.EMI, al.O_LEFT, al.O_BATCH, al.O_FIRST,
	          al.O_SENT_ON, al.O_REMOVED, al.O_STATE, al.KIND]
	base = lambda t: [t[al.OPENING] == 1, t.docstatus == 0]  # noqa: E731
	rows = []
	if hr:
		rows += _select(DT, fields, lambda t: base(t) + [t.owner == user, t[al.O_STATE].isin([al.DRAFT, al.SENT]),
		                                                 t.company.isin(hr)], order="name")
	if approver:
		# Every row of a batch that has at least one company of theirs, so a batch with a company they do not cover can be told apart.
		ids = {r.get(al.O_BATCH) for r in _select(DT, [al.O_BATCH], lambda t: base(t) + [t[al.O_STATE] == al.SENT, t.company.isin(approver)])}
		rows += _select(DT, fields, lambda t: base(t) + [t[al.O_STATE] == al.SENT, t[al.O_BATCH].isin(list(ids))], order="name") if ids else []
	out = {}
	for r in rows:
		if r.name not in {x.name for x in out.get(r.get(al.O_BATCH), [])}:
			out.setdefault(r.get(al.O_BATCH), []).append(r)
	return out


@frappe.whitelist()
def confirm_view(batch=None, page=0):
	"""What the page needs: the caller's own Draft or Sent batches, and the Sent batches waiting for them to confirm.
	Count, monthly total, first month, who sent it, how many plain deductions will be removed. A batch that is NOT the
	caller's own carries NO key that holds the batch total, and its rows hold only employee ID, name and kind (D-A, SEC-4):
	typing the total from the old books is the check."""
	al._no_store()
	user = frappe.session.user
	hr, approver = aa._hr_companies(user), aa._approver_companies(user)
	if not hr and not approver:
		access.refuse(_(NOT_AVAILABLE), "SEC-10", "old_loans_confirm_view", DT)
	own = set(aa._own_employees(user))
	found = _my_and_waiting(user, hr, approver)
	batches = []
	for bid, rows in found.items():
		mine = rows[0].owner == user
		if not mine and {r.company for r in rows} - set(approver):
			# Nothing of this batch is shown (no count, no amount): only that the caller cannot confirm it.
			batches.append({"batch": bid, "state": rows[0].get(al.O_STATE), "mine": False, "blocked": True,
			                "sent_by": frappe.db.get_value("User", rows[0].owner, "full_name") or rows[0].owner,
			                "sent_on": str(rows[0].get(al.O_SENT_ON) or "")})
			continue
		b = {"batch": bid, "state": rows[0].get(al.O_STATE), "count": len(rows), "monthly": sum(flt(r.get(al.EMI)) for r in rows),
		     "first": str(rows[0].get(al.O_FIRST)), "first_label": _month(rows[0].get(al.O_FIRST)),
		     "sent_by": frappe.db.get_value("User", rows[0].owner, "full_name") or rows[0].owner,
		     "sent_on": str(rows[0].get(al.O_SENT_ON) or ""), "mine": mine,
		     "plain_count": sum(len([x for x in (r.get(al.O_REMOVED) or "").splitlines() if x.strip()]) for r in rows),
		     "in_it": bool(own & {r.employee for r in rows})}
		if mine:
			b["owed"] = sum(flt(r.get(al.EMI)) * cint(r.get(al.O_LEFT)) for r in rows)
		batches.append(b)
	out = {"batches": batches, "rows": []}
	if batch and any(b["batch"] == batch and not b.get("blocked") for b in batches):
		rows = found[batch]
		p = max(cint(page), 0)
		shown = rows[p * PAGE:(p + 1) * PAGE]
		names = {e.name: e.employee_name for e in frappe.get_all("Employee", filters={"name": ["in", [r.employee for r in shown]]},
		                                                           fields=["name", "employee_name"])}
		out["rows"] = [{"id": r.employee, "name": names.get(r.employee), "kind": r.get(al.KIND)} for r in shown]
		out["total_rows"] = len(rows)
		out["log"] = _batch_log(batch)
	return out


def _denied(reason, rule, batch, why, show_log=True):
	"""A refusal that must leave a record: logged, audit row written, a VALUE returned so the row is committed.
	`why` is a fixed word (see WHY), so the audit row holds no person's name."""
	access.log_refusal(rule, "old_loans_confirm", DT, batch)
	_audit(A_REFUSED, batch, rule=rule, why=why)
	return {"ok": False, "reason": reason, "log": _batch_log(batch) if show_log else []}


@frappe.whitelist(methods=["POST"])
def confirm_batch(batch, total=None):
	"""The second person types the total and the batch goes live, all of it or none (one transaction, no commit here)."""
	al._no_store()
	user = frappe.session.user
	scope = _approver_scope("old_loans_confirm")
	if not isinstance(batch, str) or not batch:
		frappe.throw(_("Choose a batch."))
	peek = _batch_rows(batch)
	if not peek or not ({r.company for r in peek} & set(scope)):
		# One sentence for a missing batch and for a batch with none of the caller's companies, so a batch id cannot be probed.
		return _denied(_("This batch was not found, or it is not one you can confirm, so nothing went live. "
		                 "Check the batch number, or ask HR."), "SEC-4", batch, "not_found" if not peek else "other_company",
		               show_log=False)
	if {r.company for r in peek} - set(scope):
		return _denied(_("This batch has people from a company you are not a Loan Approver for."), "SEC-4", batch, "other_company", show_log=False)
	if any(r.owner == user for r in peek):
		return _denied(_("You sent this batch, so you cannot confirm it, and nothing went live. A second person must confirm."), "SEC-4", batch, "importer")
	if set(aa._own_employees(user)) & {r.employee for r in peek}:
		return _denied(_("You are in this batch, so you cannot confirm it, and nothing went live. Another Loan Approver must confirm."), "SEC-4", batch, "in_batch")
	since = add_to_date(now_datetime(), hours=-1)
	if frappe.db.count("Access Log", {"user": user, "method": A_WRONG, "creation": [">", since]}) >= WRONG_LIMIT:
		return _denied(_("Confirming is locked for you for an hour, after three totals that did not match. Nothing went live. "
		                 "Try again later, or ask another Loan Approver."), "SEC-4", batch, "locked")
	typed = _whole(total)
	if typed is None or typed < 1:
		return {"ok": False, "reason": _("Type the total as a whole number of rupees, digits only, then press Confirm. Nothing went live.")}
	rows = _batch_rows(batch, lock=True)                           # the locking read decides everything below
	if not rows or any(r.docstatus != 0 or r.get(al.O_STATE) != al.SENT for r in rows):
		return _denied(_("This batch is already confirmed or is no longer waiting, so nothing was changed. Ask HR to check the batch list."), "SEC-5", batch, "not_waiting")
	if sum(flt(r.get(al.EMI)) * cint(r.get(al.O_LEFT)) for r in rows) != typed:
		_audit(A_WRONG, batch)
		return {"ok": False, "log": _batch_log(batch),
		        "reason": _("The total you typed does not match this batch, so nothing went live. Add up the old books again, "
		                    "or ask the HR Manager to check the file.")}
	try:
		result = _make_live(batch, rows, scope)
	except Exception as exc:
		frappe.db.rollback()
		frappe.clear_messages()
		frappe.log_error(title="Old loans: confirm failed", message="batch {0}: {1}".format(batch, getattr(exc, "technical", None) or type(exc).__name__))
		_audit(A_REFUSED, batch, rule="confirm failed", why="failed")
		return {"ok": False, "log": _batch_log(batch),
		        "reason": getattr(exc, "reason", None) or _("Nothing went live. Something went wrong while saving; no row was changed. "
		                                                     "Try again, or tell the Alvora team with batch {0}.").format(batch),
		        "failed": True}
	if not result.get("ok"):
		frappe.db.rollback()
		_audit(A_REFUSED, batch, rule="re-check", why="recheck")
		result["log"] = _batch_log(batch)
		return result
	_audit(A_CONFIRM, batch, rows=len(rows), total=typed, removed=result["removed"])
	result["log"] = _batch_log(batch)
	return result


class _Refuse(Exception):
	"""A re-check or a write failed for a named person. `reason` is the sentence the second person reads."""

	def __init__(self, reason, technical=None):
		super().__init__(reason)
		self.reason = reason
		self.technical = technical


def _make_live(batch, rows, scope):
	user = frappe.session.user
	first = getdate(rows[0].get(al.O_FIRST))
	if first < get_first_day(nowdate()):
		return {"ok": False, "reason": _("The first deduction month ({0}) has passed, so nothing went live. Ask HR to delete the draft and bring the file in again with a later first month.").format(_month(first))}
	for comp in set(al.COMPONENTS):
		problem = al.component_problem(comp)
		if problem or not frappe.db.exists("Salary Component", comp):
			return {"ok": False, "reason": problem or _("The salary component {0} is missing.").format(comp)}
	problems, plain, no_account, emps = _assess(_items(rows), first, scope, exclude_batch=batch, lock=True)
	if no_account:
		return {"ok": False, "reason": _no_account_text(no_account)}
	listed = {r.employee: [x.split(" | ")[0] for x in (r.get(al.O_REMOVED) or "").splitlines() if x.strip()] for r in rows}
	for r in rows:
		now = sorted(p.name for p in plain.get(r.employee, []))
		bad = problems.get(r.employee) or (None if now == sorted(listed[r.employee]) else
		                                   _("A plain Loan EMI or Advance Recovery deduction for this person was added, changed or removed since the file was checked."))
		if bad:
			return {"ok": False, "reason": _("{0} {1}: {2} Nothing went live. Ask HR to delete the draft and bring the file in again.").format(
				r.employee, r.employee_name, bad)}
	removed = 0
	for r in rows:                                                  # sorted by name: the same order for every request
		e = emps[r.employee]
		try:
			text = []
			for p in sorted(plain.get(r.employee, []), key=lambda x: x.name):
				doc = frappe.get_doc("Additional Salary", p.name)
				doc.flags.ignore_permissions = True
				if doc.docstatus == 1:
					doc.cancel()
					text.append(plain_line(p) + " | cancelled")
				else:
					frappe.delete_doc("Additional Salary", p.name, ignore_permissions=True, force=True)
					text.append(plain_line(p) + " | deleted")
				removed += 1
			row = frappe.new_doc("Additional Salary")
			row.employee, row.company, row.currency = e.name, e.company, e.salary_currency
			row.salary_component = al.LOAN_COMPONENT if r.get(al.KIND) == "Loan" else al.ADVANCE_COMPONENT
			row.overwrite_salary_structure_amount = 0
			row.amount, row.is_recurring = flt(r.get(al.EMI)), 1
			row.from_date = max(first, getdate(e.date_of_joining)) if e.date_of_joining else first
			row.to_date = get_last_day(add_months(first, cint(r.get(al.O_LEFT)) - 1))
			row.insert(ignore_permissions=True)
			row.submit()
			doc = frappe.get_doc(DT, r.name)
			doc.flags.alvoraa_opening_confirm = True
			doc.set(al.DEDUCTION, row.name)
			doc.set(al.O_STATE, al.LIVE)
			doc.set(al.O_CONF_BY, user)
			doc.set(al.O_CONF_ON, now_datetime())
			doc.set(al.O_REMOVED, "\n".join(text))
			doc.flags.ignore_permissions = True        # the Loan Approver cannot open a Sent row (SEC-4); every confirm check has passed
			doc.submit()
		except Exception as exc:
			frappe.clear_messages()
			raise _Refuse(_("{0} {1}: Nothing went live. Something went wrong while saving; no row was changed. "
			                "Try again, or tell the Alvora team with batch {2}.").format(r.employee, r.employee_name, batch),
			              technical="row {0}: {1}: {2}".format(r.name, type(exc).__name__, str(exc)[:300])) from exc
	return {"ok": True, "count": len(rows), "removed": removed, "batch": batch}


# ── the owed list ───────────────────────────────────────────────────────────

def _owed_rows(companies):
	"""Every old loan or advance (and every 095 loan) that is being paid back and not over, in these companies: ONE query,
	then the card's own `_loan_row` working, so the list and the card cannot disagree."""
	today = getdate(nowdate())
	ea, ad, emp = frappe.qb.DocType(DT), frappe.qb.DocType("Additional Salary"), frappe.qb.DocType("Employee")
	q = (frappe.qb.from_(ea).join(ad).on(ad.name == ea[al.DEDUCTION]).join(emp).on(emp.name == ea.employee)
	     .select(emp.status.as_("e_status"), emp.relieving_date.as_("e_relieved"), ea.name, ea.employee, ea.employee_name, ea.company, ea[al.KIND], ea[al.EMI], ea[al.MONTHS], ea[al.O_PAID],
	             ea[al.O_LEFT], ea[al.OPENING], ea[al.DEDUCTION], ad.from_date, ad.to_date, ad.docstatus.as_("d_status"))
	     .where((ea.docstatus == 1) & ea.company.isin(list(companies)) & (ea[al.DECLINED] == 0) & (ea[al.NA] == 0)
	            & ((ea[al.OPENING] == 1) | (ea[al.KIND] == "Loan")) & (ad.docstatus == 1)
	            & ((ad.to_date >= today) | (emp.status == "Left"))))
	out = []
	for r in q.run(as_dict=True):
		row = frappe._dict(r)
		row.docstatus = 1
		row.relieved = r.e_relieved if r.e_status == "Left" else None
		d = frappe._dict(docstatus=r.d_status, from_date=r.from_date, to_date=r.to_date)
		loan = al._loan_row(row, {r[al.DEDUCTION]: d}, today)
		if getdate(r.to_date) < today and not flt(loan["owed"]):
			continue                                   # a leaver's row stays after its end month only while something is still owed
		out.append(frappe._dict(r, loan=loan))
	return out


@frappe.whitelist()
def owed_today(page=0, company=None, q=None):
	"""'Loans and advances owed today'. The caller's ROLE picks the answer, on the server: names for an HR Manager or a
	Loan Approver (their companies), totals with small groups joined for a System Manager who is neither, nothing for
	anyone else. 15 a page, A to Z by name, never by amount."""
	al._no_store()
	user = frappe.session.user
	named = sorted(set(aa._hr_companies(user)) | set(aa._approver_companies(user)))
	if not named:
		if "System Manager" not in frappe.get_roles(user):
			access.refuse(_(NOT_AVAILABLE), "SEC-10", "old_loans_owed", DT)
		return _totals_view()
	rows = _owed_rows(named if not company or company not in named else [company])
	needle = (q or "").strip().casefold() if isinstance(q, str) else ""
	if needle:
		rows = [r for r in rows if needle in (r.employee_name or "").casefold() or needle in r.employee.casefold()]
	rows.sort(key=lambda r: ((r.employee_name or "").casefold(), r.name))
	p = max(cint(page), 0)
	shown = rows[p * PAGE:(p + 1) * PAGE]
	status = {e.name: e.status for e in frappe.get_all("Employee", filters={"name": ["in", [r.employee for r in shown]]},
	                                                   fields=["name", "status"])}
	return {"view": "names", "companies": named, "page": p, "per_page": PAGE, "count": len(rows),
	        "people": len({r.employee for r in rows}), "owed": sum(r.loan["owed"] for r in rows),
	        "monthly": sum(flt(r.get(al.EMI)) for r in rows), "as_on": nowdate(),
	        "rows": [{"id": r.employee, "name": r.employee_name, "kind": r.get(al.KIND), "emi": flt(r.get(al.EMI)),
	                  "paid": r.loan["paid"], "months": r.loan["months"], "owed": r.loan["owed"],
	                  "last": _month(r.loan["last_month"]), "opening": al.is_opening(r), "left": status.get(r.employee) != "Active",
	                  "record": r.name} for r in shown]}


def _totals_view():
	"""Totals for the CXO: no name, no per-person figure. Cells are (company, kind). A cell under the minimum group
	is joined with the next smallest until every cell shown has at least that many people; the grand total is the
	sum of what is shown, so no hidden figure equals the total minus the shown ones (PRIV-2)."""
	from alvoraa_portal.alvoraa_portal.doctype.alvoraa_leader_view_settings.alvoraa_leader_view_settings import min_group_size

	rows = _owed_rows(frappe.get_all("Company", pluck="name"))
	cells = {}
	for r in rows:
		c = cells.setdefault((r.company, r.get(al.KIND)), {"labels": ["{0} {1}".format(r.company, r.get(al.KIND).lower() + "s")],
		                                                   "people": set(), "owed": 0})
		c["people"].add(r.employee)
		c["owed"] += r.loan["owed"]
	groups = list(cells.values())
	least = min_group_size()
	merged = False
	while groups:
		groups.sort(key=lambda g: len(g["people"]))
		if len(groups[0]["people"]) >= least:
			break
		if len(groups) == 1:
			groups = []
			break
		a, b = groups[0], groups[1]
		groups = [{"labels": a["labels"] + b["labels"], "people": a["people"] | b["people"], "owed": a["owed"] + b["owed"]}] + groups[2:]
		merged = True
	groups.sort(key=lambda g: g["labels"])
	return {"view": "totals", "as_on": nowdate(), "minimum": least, "merged": merged,
	        "owed": sum(g["owed"] for g in groups) if groups else None,
	        "groups": [{"label": ", ".join(g["labels"]) if len(g["labels"]) > 1 else g["labels"][0],
	                    "together": len(g["labels"]) > 1, "people": len(g["people"]), "owed": g["owed"]} for g in groups]}
