# Copyright (c) 2026, Alvoraa and contributors
# For license information, please see license.txt

"""Slice 174: old loans and advances brought in with a balance. ALV-657: the file is now a workbook with three sheets.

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

ALV-657. The workbook has three sheets: Loans and advances (as above), Loss recovery and Incentives. The two new
sheets are kept as Draft Additional Salary rows (a Custom Field carries the batch id, the state, the first month
and a note; there is no new DocType). They are part of the SAME batch: one Check, one Send, two totals typed by the
second person (money owed: loan, advance and loss recovery balances; incentives paid out: amount x months), one transaction at Confirm.
A person is found by the attendance device ID, and the name must agree (`_resolve_people`); the name alone never
finds anybody. The Draft rows are guarded by `guard_batch_row`, the same door as the Employee Advance rows.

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
NOTE_MAX = al.NOTE_MAX
S_LOANS, S_LOSS, S_INC = "Loans and advances", "Loss recovery", "Incentives"
SHEETS = (S_LOANS, S_LOSS, S_INC)
LOSS_COMPONENT, INC_COMPONENT = "Loss Recovery", "Incentive"
PERSON = ("Employee name", "Attendance device ID", "Employee ID (only if no device ID)")
#: The headers of each sheet, as the template writes them (a line break inside a header is allowed: headers are
#: compared with all white space collapsed and the case ignored). The last two of the first two sheets, and the last
#: one of Incentives, are for the person filling the file only and are never read.
COLUMNS = {
	S_LOANS: PERSON + ("Kind\n(Loan / Advance)", "Started on\n(YYYY-MM-DD)", "Original amount", "Monthly amount", "Months paid",
	                   "Months left", "Balance now", "Signed sheet held\n(Yes / No)", "Notes", "Check"),
	S_LOSS: PERSON + ("What for", "Date of loss\n(YYYY-MM-DD)", "Total loss", "Already recovered", "Monthly amount",
	                  "Months left", "Balance now", "Notes", "Check"),
	S_INC: PERSON + ("Incentive for", "Type\n(Monthly / One-time)", "Amount each month", "From month\n(YYYY-MM)",
	                 "To month\n(YYYY-MM)", "Notes"),
}
IGNORED = {S_LOANS: 2, S_LOSS: 2, S_INC: 1}     # how many columns at the end are never read
READ_ME = (
	("Old loans, advances, loss recovery and incentives", True), ("", False),
	("How to fill this file", True),
	("Fill the three sheets: Loans and advances, Loss recovery and Incentives. Leave a sheet empty if it has nothing. At least one sheet needs a row.", False),
	("Do not add, remove or rename a sheet or a column. The Notes and Check columns are for you only. Alvora does not read them.", False),
	("Pick the first deduction month on the Alvora screen when you upload. It is not written in this file.", False), ("", False),
	("How each person is found", True),
	("1. Attendance device ID: the number the person uses on the punch machine. It is checked first.", False),
	("2. Employee name: exactly as it is in Alvora, with any number after it (for example Rohit Sharma 2). It double-checks the device ID.", False),
	("3. Employee ID (only if no device ID): fill this only for a person who has no device ID, for example HR-EMP-00012.", False),
	("If the name is not the name of the person the device ID points to, that row is sent back to you. Nothing is guessed. A name alone never finds a person.", False), ("", False),
	("The sheets", True),
	("Loans and advances: one row for each loan or advance still running. Balance now must equal Monthly amount x Months left.", False),
	("Loss recovery: one row for each shortage or damage still being recovered. Balance now = Monthly amount x Months left, and Total loss - Already recovered = Balance now.", False),
	("Incentives: one row for each incentive to be paid through the salary slip. Monthly runs from the From month to the To month. One-time is paid in one month, so From and To are the same month.", False),
	("Amounts are whole rupees, no commas and no Rs sign. Dates are YYYY-MM-DD, for example 2026-08-01. Months are YYYY-MM, for example 2027-01.", False),
	("Take every figure from your old books as it is. Do not work out interest again. The green Check column shows OK or FIX.", False), ("", False),
	("The totals the second person types", True),
	("A second person confirms the file. They type TWO totals. Money owed: the Balance now of every loan and advance, plus the Balance now of every loss recovery. "
	 "Incentives paid out: the Amount each month x the number of months of every incentive (a One-time incentive counts as one month). "
	 "Type 0 for incentives if the file has none. A wrong figure in either total changes nothing.", False),
	("Everything goes live together, or nothing does. If one row is refused, nothing is saved.", False),
)
MAX_MONTHS = 120                                  # a loss recovery or an incentive is never longer than ten years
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
	"system_manager": "a System Manager tried to confirm the batch",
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
	first = frappe.db.get_value(DT, {al.O_BATCH: batch, al.OPENING: 1}, al.O_FIRST) or frappe.db.get_value(AS, {al.O_BATCH: batch}, al.O_FIRST)
	out = []
	for lg in logs:
		c = json.loads(lg.filters or "{}")
		at, who = _stamp(lg.creation), _who(lg.user)
		if lg.method == A_CHECK:
			line = _("{0} · {1} uploaded the file. {2} rows checked, {3} accepted, {4} refused. Saved as a draft: nobody is deducted yet.").format(
				at, who, c.get("rows", 0), c.get("saved", 0), c.get("refused", 0)) + " " + _sheet_words(c)
		elif lg.method == A_SEND:
			line = _("{0} · {1} sent the batch ({2} rows) to a second person to confirm.").format(at, who, c.get("rows", 0)) + " " + _sheet_words(c)
		elif lg.method == A_DELETE:
			line = _("{0} · {1} deleted the batch ({2} rows). Nothing else changed.").format(at, who, c.get("rows", 0)) + " " + _sheet_words(c)
		elif lg.method == A_WRONG:
			line = _("{0} · {1} typed a total that did not match. Nothing went live.").format(at, who)
		elif lg.method == A_CONFIRM:
			line = _("{0} · {1} confirmed the batch. {2} rows went live, {3} plain deductions were removed, the first deduction month is {4}.").format(
				at, who, c.get("rows", 0), c.get("removed", 0), _month(first) if first else "-") + " " + _sheet_words(c)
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


def _months(start, end):
	"""How many calendar months a run of dates covers, the first and the last month both counted."""
	return (end.year - start.year) * 12 + end.month - start.month + 1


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


def _head(v):
	"""A header with all white space collapsed (the template's headers hold line breaks) and the case ignored."""
	return " ".join(_text(v).lower().split())


def _read_file():
	"""The uploaded workbook, read in this request and never saved (no File row, SEC-8). Returns ({sheet: [(row number,
	cells)]}, error). A row whose data columns are all empty is skipped; Notes and Check are never read."""
	f = frappe.request.files.get("file") if getattr(frappe, "request", None) else None
	if not f:
		return None, _("Choose a file first.")
	content = f.stream.read(MAX_BYTES + 1)
	if len(content) > MAX_BYTES:
		return None, _("This file is bigger than 2 MB. The template with up to {0} rows is much smaller. "
		               "Copy your rows into the template and try again.").format(MAX_ROWS)
	if content[:2] != b"PK":
		return None, _not_template()
	out = {}
	try:
		z = zipfile.ZipFile(io.BytesIO(content))
		names = z.namelist()
		if "[Content_Types].xml" not in names or "xl/workbook.xml" not in names:
			return None, _not_template()
		if sum(i.file_size for i in z.infolist()) > MAX_UNZIPPED:
			return None, _not_template()
		from openpyxl import load_workbook

		wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
		by_name = {_head(ws.title): ws for ws in wb.worksheets}
		for sheet in SHEETS:
			ws, want = by_name.get(_head(sheet)), COLUMNS[sheet]
			if ws is None:
				return None, _not_template()
			width, data_width = len(want), len(want) - IGNORED[sheet]
			rows, header = [], False
			for n, r in enumerate(ws.iter_rows(min_row=1, max_col=width + 2, values_only=True), 1):
				r = list(r) + [None] * (width + 2 - len(r))
				if n == 1:
					if [_head(c) for c in r[:width]] != [_head(c) for c in want] or any(_text(c) for c in r[width:]):
						return None, _not_template()
					header = True
					continue
				if any(_text(c) for c in r[width:]):
					return None, _not_template()
				if any(_text(c) for c in r[:data_width]):
					rows.append((n, r[:width]))
				if len(rows) > MAX_ROWS or n > MAX_ROWS * 20:
					return None, _("The sheet {0} has more than {1} rows. Split it into smaller files and bring them in one after the other.").format(sheet, MAX_ROWS)
			if not header:
				return None, _not_template()
			out[sheet] = rows
		wb.close()
	except Exception:
		return None, _not_template()
	return out, None


def _person(raw):
	"""The three person cells of a row: ({name, device, empid}, reason). A cell that starts like a formula is refused."""
	name, device, empid = _text(raw[0]), _text(raw[1]), _text(raw[2])      # a device cell 1027 or 1027.0 reads as "1027"
	for col, v in zip(PERSON, (name, device, empid)):
		if v.startswith(FORMULA_START):
			return None, _("The {0} column starts with {1}, which a spreadsheet reads as a formula. Type plain text, then upload again.").format(col, v[0])
	if not name:
		return None, _("The Employee name is empty. Fill it in, or remove the row, then upload again.")
	if len(name) > NOTE_MAX or len(device) > NOTE_MAX or len(empid) > NOTE_MAX:
		return None, _("The name or an ID in this row is longer than {0} characters. Correct it, then upload again.").format(NOTE_MAX)
	return {"name": name, "device": device, "empid": empid}, None


def _need_text(col, v):
	"""A required free-text cell (What for, Incentive for): not empty, not a formula, not too long. (text, reason)."""
	t = _text(v)
	if t.startswith(FORMULA_START):
		return None, _("The {0} column starts with {1}, which a spreadsheet reads as a formula. Type plain text, then upload again.").format(col, t[0])
	if not t or len(t) > NOTE_MAX:
		return None, _("{0} must be filled in, in {1} characters or fewer, but the file has {2}. Correct it, then upload again.").format(col, NOTE_MAX, _shown(v))
	return t, None


def _amounts(cells):
	"""cells: [(column, value, lowest)]. ({column: whole number}, reason). Each reason names its column."""
	nums = {}
	for col, v, low in cells:
		n = _whole(v)
		if n is None or n < low:
			return None, (_("{0} must be a whole number of rupees above 0, but the file has {1}. Correct it, then upload again.").format(col, _shown(v))
			              if low == 1 and ("amount" in col.lower() or col in ("Balance now", "Total loss"))
			              else _("{0} must be a whole number, {1} or more, but the file has {2}. Correct it, then upload again.").format(col, low, _shown(v)))
		nums[col] = n
	return nums, None


def _parse(raw):
	"""One Loans and advances row to values, or (None, reason). Each reason names its column."""
	person, why = _person(raw)
	if why:
		return None, why
	kind, started, original, emi, paid, left, balance, signed = raw[3:11]
	kind, signed = _text(kind), _text(signed)
	for col, v in (("Kind", kind), ("Signed sheet held", signed)):
		if v.startswith(FORMULA_START):
			return None, _("The {0} column starts with {1}, which a spreadsheet reads as a formula. Type plain text, then upload again.").format(col, v[0])
	k = {"loan": "Loan", "advance": "Advance"}.get(kind.lower())
	if not k:
		return None, _("Kind must be Loan or Advance, but the file has {0}. Correct it, then upload again.").format(_shown(kind))
	d = _date(started)
	if not d:
		return None, _("Started on must be a date cell or text like 2026-08-01, but the file has {0}. Correct it, then upload again.").format(_shown(started))
	if d > getdate(nowdate()):
		return None, _("Started on {0} is in the future. Use the date the loan or advance really started, then upload again.").format(d.strftime("%-d %b %Y"))
	nums, why = _amounts((("Original amount", original, 1), ("Monthly amount", emi, 1), ("Balance now", balance, 1),
	                      ("Months paid", paid, 0), ("Months left", left, 1)))
	if why:
		return None, why
	s = {"yes": 1, "no": 0}.get(signed.lower())
	if s is None:
		return None, _("Signed sheet held must be Yes or No, but the file has {0}. Correct it, then upload again.").format(_shown(signed))
	if nums["Months left"] > MAX_MONTHS:
		return None, _("Months left is {0}, which is more than {1}. Check the figure, then upload again.").format(nums["Months left"], MAX_MONTHS)
	if nums["Balance now"] != nums["Monthly amount"] * nums["Months left"]:
		return None, _("{0} months × {1} = {2}, but the balance says {3}. Correct the balance or the months left, then upload again.").format(
			nums["Months left"], al.rupees(nums["Monthly amount"]), al.rupees(nums["Monthly amount"] * nums["Months left"]), al.rupees(nums["Balance now"]))
	return dict(person, employee=None, kind=k, started=d, original=nums["Original amount"], emi=nums["Monthly amount"],
	            paid=nums["Months paid"], left=nums["Months left"], balance=nums["Balance now"], signed=s), None


def _parse_loss(raw, first):
	"""One Loss recovery row. Its deduction runs for Months left, from the first deduction month."""
	person, why = _person(raw)
	if why:
		return None, why
	what, why = _need_text("What for", raw[3])
	if why:
		return None, why
	lost = _date(raw[4])
	if not lost:
		return None, _("Date of loss must be a date cell or text like 2026-10-15, but the file has {0}. Correct it, then upload again.").format(_shown(raw[4]))
	if lost > getdate(nowdate()):
		return None, _("Date of loss {0} is in the future. Use the date the loss happened, then upload again.").format(lost.strftime("%-d %b %Y"))
	nums, why = _amounts((("Total loss", raw[5], 1), ("Already recovered", raw[6], 0), ("Monthly amount", raw[7], 1),
	                      ("Months left", raw[8], 1), ("Balance now", raw[9], 1)))
	if why:
		return None, why
	if nums["Months left"] > MAX_MONTHS:
		return None, _("Months left is {0}, which is more than {1}. Check the figure, then upload again.").format(nums["Months left"], MAX_MONTHS)
	monthly, left, balance = nums["Monthly amount"], nums["Months left"], nums["Balance now"]
	if balance != monthly * left:
		return None, _("{0} months × {1} = {2}, but the balance says {3}. Correct the balance or the months left, then upload again.").format(
			left, al.rupees(monthly), al.rupees(monthly * left), al.rupees(balance))
	if nums["Total loss"] - nums["Already recovered"] != balance:
		return None, _("Total loss {0} − already recovered {1} = {2}, but the balance says {3}. Correct one of them, then upload again.").format(
			al.rupees(nums["Total loss"]), al.rupees(nums["Already recovered"]), al.rupees(nums["Total loss"] - nums["Already recovered"]), al.rupees(balance))
	note = _("Loss recovery: {0}. Lost on {1}. Total {2}, recovered {3}.").format(
		what, lost.strftime("%-d %b %Y"), al.rupees(nums["Total loss"]), al.rupees(nums["Already recovered"]))
	return dict(person, employee=None, kind="Loss", amount=monthly, months=left, total=balance, note=note[:NOTE_MAX],
	            start=first, end=get_last_day(add_months(first, left - 1)), recurring=1), None


def _month_cell(v):
	"""The first day of the month in a From or To month cell: text 2027-01, or a date cell (Excel turns 2027-01 into a date). None if neither."""
	if isinstance(v, (datetime, date)):
		return get_first_day(v.date() if isinstance(v, datetime) else v)
	t = _text(v)
	if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", t):
		return getdate(t + "-01")
	return None


def _parse_incentive(raw, first):
	person, why = _person(raw)
	if why:
		return None, why
	what, why = _need_text("Incentive for", raw[3])
	if why:
		return None, why
	kind = _text(raw[4])
	if kind.startswith(FORMULA_START):
		return None, _("The Type column starts with {0}, which a spreadsheet reads as a formula. Type plain text, then upload again.").format(kind[0])
	k = {"monthly": "Monthly", "one-time": "One-time", "one time": "One-time", "onetime": "One-time"}.get(kind.lower())
	if not k:
		return None, _("Type must be Monthly or One-time, but the file has {0}. Correct it, then upload again.").format(_shown(kind))
	nums, why = _amounts((("Amount each month", raw[5], 1),))
	if why:
		return None, why
	frm, to = _month_cell(raw[6]), _month_cell(raw[7])
	for col, m, v in (("From month", frm, raw[6]), ("To month", to, raw[7])):
		if not m:
			return None, _("{0} must be a month like 2027-01, but the file has {1}. Correct it, then upload again.").format(col, _shown(v))
	if frm > to:
		return None, _("From month {0} is after To month {1}. Correct them, then upload again.").format(_month(frm), _month(to))
	if k == "One-time" and frm != to:
		return None, _("A One-time incentive is paid in one month, so From month and To month must be the same ({0} to {1} is not). Correct them, then upload again.").format(_month(frm), _month(to))
	if frm < first:
		return None, _("From month {0} is before the first deduction month ({1}). Start in {1} or later, then upload again.").format(_month(frm), _month(first))
	months = _months(frm, to)
	if months > MAX_MONTHS:
		return None, _("The incentive runs for {0} months, which is more than {1}. Check the months, then upload again.").format(months, MAX_MONTHS)
	note = _("Incentive: {0}. {1}.").format(what, k)
	return dict(person, employee=None, kind="Incentive", amount=nums["Amount each month"], months=months,
	            total=nums["Amount each month"] * months, note=note[:NOTE_MAX], start=frm, end=get_last_day(to),
	            recurring=1 if k == "Monthly" else 0), None


# ── who the person is (one helper for all three sheets) ─────────────────────

def _norm_name(v):
	"""Lowercase, letters a-z and digits only, so 'Rohit Sharma 2' is 'rohitsharma2' and a trailing number still tells two
	people with one name apart. A name with none of those (written in another script) is compared as lowercase words."""
	t = str(v or "").lower()
	return re.sub(r"[^a-z0-9]", "", t) or " ".join(t.split())


def _pick_person(p, by_device, by_id):
	"""(Employee row, None) or (None, the reason) for one row. The attendance device ID decides who the person is, the
	name must then agree, and the name alone never finds anybody. `by_device` {device: [rows]} and `by_id` {id: row} hold
	only people in the HR Manager's own companies, so a person of another company is simply 'not found'."""
	name, dev, eid = p["name"], p["device"], p["empid"]
	if dev:
		held = by_device.get(dev, [])
		if not held:
			return None, _("No employee in your companies has the attendance device ID {0}. Check the device ID against the Employee record, "
			               "or clear it and give the Employee ID, then upload again.").format(dev)
		if len(held) > 1:
			return None, _("{0} employees have the attendance device ID {1}, so it cannot say who this is. Ask HR to correct the device IDs "
			               "on the Employee records, then upload again.").format(len(held), dev)
		emp = held[0]
		if eid:
			other = by_id.get(eid)
			if not other:
				return None, _("The Employee ID {0} was not found in the companies you manage. Correct it, or clear it and keep the device ID, then upload again.").format(eid)
			if other.name != emp.name:
				return None, _("The device ID {0} belongs to {1}, but the Employee ID {2} belongs to {3}. Keep the right one and clear the other, then upload again.").format(
					dev, emp.employee_name, eid, other.employee_name)
		reason = _("That device belongs to {0}. Check the device ID or the name, then upload again.").format(emp.employee_name)
	elif eid:
		emp = by_id.get(eid)
		if not emp:
			return None, _("This Employee ID was not found in the companies you manage. Check the ID against the Employee list, then upload again.")
		reason = _("That Employee ID belongs to {0}. Check the Employee ID or the name, then upload again.").format(emp.employee_name)
	else:
		return None, _("Add the attendance device ID, or the Employee ID if the person has no device, then upload again.")
	return (emp, None) if _norm_name(emp.employee_name) == _norm_name(name) else (None, reason)


def _resolve_people(people, scope):
	"""{(name, device, empid): (Employee row or None, reason or None)} for the person cells of every row of every sheet:
	ONE query, however many rows."""
	devices = sorted({p["device"] for p in people if p["device"]})
	ids = sorted({p["empid"] for p in people if p["empid"]})
	by_device, by_id = {}, {}
	if devices or ids:
		def conds(t):
			c = [t.attendance_device_id.isin(devices)] if devices else []
			c += [t.name.isin(ids)] if ids else []
			return [c[0] | c[1]] if len(c) == 2 else c

		for e in _select("Employee", ["name", "employee_name", "attendance_device_id", "company"], conds):
			if e.company in scope:
				by_id[e.name] = e
				if e.attendance_device_id:
					by_device.setdefault(e.attendance_device_id, []).append(e)
		by_id = {k: v for k, v in by_id.items() if k in ids}
		by_device = {k: v for k, v in by_device.items() if k in devices}
	return {(p["name"], p["device"], p["empid"]): _pick_person(p, by_device, by_id) for p in people}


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


LOAN_KINDS = ("Loan", "Advance")


def _group(kind):
	"""The rules a row meets: 'loan' for a loan or an advance, else its own kind (Loss or Incentive)."""
	return "loan" if kind in LOAN_KINDS else kind


def _assess(items, first, scope, exclude_batch=None, lock=False, caller=None):
	"""The per-row rules of spec 6 that read the database. `items` are dicts with employee, kind (and, for a Loss or an
	Incentive, start and end). Returns ({(employee, group): reason or None}, {employee: [plain rows]}, ["company with no
	advance account"], {employee: Employee row}). Set-based: a handful of queries however many rows. `lock` makes every
	read a locking read (Confirm). The loan rules (one open loan, the plain deductions) meet loans and advances only."""
	ids = sorted({i["employee"] for i in items})
	loan_ids = {i["employee"] for i in items if i["kind"] in LOAN_KINDS}
	emps = {e.name: e for e in _select("Employee", ["name", "employee_name", "status", "company", "relieving_date",
	                                                  "date_of_joining", "user_id", "salary_currency"],
	                                   lambda t: [t.name.isin(ids)], lock, order="name")}
	defaults = {c.name: c.default_currency for c in _select("Company", ["name", "default_currency"],
	                                                       lambda t: [t.name.isin(sorted({e.company for e in emps.values()}))], False)}
	for e in emps.values():
		e.salary_currency = e.salary_currency or defaults.get(e.company)
	assigned = {}                                   # {employee: the earliest start of a submitted salary structure}
	for r in _select("Salary Structure Assignment", ["employee", "from_date"], lambda t: [t.employee.isin(ids), t.docstatus == 1], lock):
		assigned[r.employee] = min(assigned.get(r.employee, getdate(r.from_date)), getdate(r.from_date))
	span = {}                                       # {(employee, group): (first day, last day) the rows of that group cover}
	for i in items:
		k = (i["employee"], _group(i["kind"]))
		span[k] = (min(span.get(k, (i["start"], i["end"]))[0], i["start"]), max(span.get(k, (i["start"], i["end"]))[1], i["end"]))
	covered = {r.employee for r in _select("Salary Slip", ["employee"],
	                                       lambda t: [t.employee.isin(ids), t.docstatus == 1,
	                                                  t.start_date <= get_last_day(first), t.end_date >= first], lock)}
	existing = _select(DT, ["name", "employee", al.KIND, al.DECLINED, al.NA, al.MONTHS, al.EMI, al.DEDUCTION, al.OPENING,
	                        al.O_BATCH, al.O_STATE, al.O_PAID, al.O_LEFT, al.FINAL, "docstatus", "creation", "posting_date"],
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
	plain = _plain_deductions(lambda t: [t.employee.isin(sorted(loan_ids))], first, lock) if loan_ids else {}
	problems = {}
	for emp_id, group in sorted({(i["employee"], _group(i["kind"])) for i in items}):
		e = emps.get(emp_id)
		reason = None
		if not e or e.company not in scope:
			reason = _("This Employee ID was not found in the companies you manage. Check the ID against the Employee list, then upload again.")
		elif caller and e.user_id == caller:
			reason = (_("This is your own loan, so another HR Manager must bring it in. Remove the row and ask a colleague.") if group == "loan"
			          else _("This is your own record, so another HR Manager must bring it in. Remove the row and ask a colleague."))
		elif e.status != "Active":
			reason = (_("Left on {0}. People who have left are not brought in. Remove the row.").format(
				getdate(e.relieving_date).strftime("%-d %b %Y")) if e.status == "Left" and e.relieving_date
				else _("This person is not an active employee. Remove the row."))
		elif not e.salary_currency:
			reason = _("This person has no salary currency on the employee record. Ask HR to set it, then upload the file again.")
		elif emp_id not in assigned:
			reason = _("This person has no salary structure on file, so a deduction cannot be made. Ask payroll to add it, then upload the file again.")
		elif assigned[emp_id] > (max(span[(emp_id, group)][0], getdate(e.date_of_joining)) if e.date_of_joining else span[(emp_id, group)][0]):
			reason = _("The salary structure of this person starts on {0}, after this row starts ({1}), so Payroll cannot take it. "
			           "Ask payroll to add one that starts earlier, or pick a later first month, then upload the file again.").format(
				assigned[emp_id].strftime("%-d %b %Y"), _month(span[(emp_id, group)][0]))
		elif e.relieving_date and span[(emp_id, group)][1] > getdate(e.relieving_date):
			reason = _("This person leaves on {0}, but this row runs to {1}. Shorten the months, or recover the rest in the full and final "
			           "settlement, then upload the file again.").format(getdate(e.relieving_date).strftime("%-d %b %Y"), _month(span[(emp_id, group)][1]))
		elif e.date_of_joining and getdate(e.date_of_joining) > get_last_day(first):
			reason = _("This person joined on {0}, after the first deduction month. Remove the row.").format(
				getdate(e.date_of_joining).strftime("%-d %b %Y"))
		elif group == "loan" and emp_id in blocking:
			reason = _("{0} already has {1}. One open loan at a time. Remove the row, or delete that draft or end that loan first, "
			           "then upload again.").format(e.employee_name, blocking[emp_id])
		elif emp_id in covered:
			reason = _("A salary slip for {0} is already submitted for {1}, so the deduction cannot start then. "
			           "Pick a later first month, then upload again.").format(first.strftime("%B %Y"), e.employee_name)
		elif group == "loan":
			for r in plain.get(emp_id, []):
				if r.slip:
					reason = _("The {0} deduction {1} was already taken in the {2} slip, so it cannot be removed here. "
					           "End it by hand on its own page, then upload the file again.").format(
						r.salary_component, r.name, _month(r.slip))
					break
		problems[(emp_id, group)] = reason
	problems.update(_overlaps([i for i in items if i["kind"] not in LOAN_KINDS], emps, problems, exclude_batch, lock))
	accounts = {c: frappe.db.get_value("Company", c, "default_employee_advance_account")
	            for c in sorted({e.company for e in emps.values() if e.company in scope and e.name in loan_ids})}
	no_account = [c for c, a in accounts.items() if not a]
	return problems, plain, no_account, emps


def _overlaps(extras, emps, problems, exclude_batch=None, lock=False):
	"""{(employee, kind): reason} for a Loss or Incentive row that overlaps a LIVE one (not cancelled, not disabled; a Draft of
	another batch counts too) of the same component for the same person. Nothing is removed for the person: the sentence says what to
	do. A row that already has another reason keeps that one."""
	if not extras:
		return {}
	ids = sorted({i["employee"] for i in extras})
	rows = _select("Additional Salary", ["name", "employee", "salary_component", "is_recurring", "from_date", "to_date", "payroll_date", al.O_BATCH],
	               lambda t: [t.employee.isin(ids), t.salary_component.isin([LOSS_COMPONENT, INC_COMPONENT]), t.docstatus < 2, t.disabled == 0], lock)
	out = {}
	for i in extras:
		key = (i["employee"], i["kind"])
		if problems.get(key):
			continue
		comp = LOSS_COMPONENT if i["kind"] == "Loss" else INC_COMPONENT
		for r in rows:
			if r.employee != i["employee"] or r.salary_component != comp or (exclude_batch and r.get(al.O_BATCH) == exclude_batch):
				continue
			start, end = (r.from_date, r.to_date) if cint(r.is_recurring) else (r.payroll_date, r.payroll_date)
			if start and end and getdate(start) <= i["end"] and getdate(end) >= i["start"]:
				out[key] = _("{0} already has a {1} row, {2}, for {3} to {4}, and two cannot run in the same months. Cancel that one on its own page "
				             "(Additional Salary), or change the months in the file, then upload again.").format(
					emps[i["employee"]].employee_name, comp, r.name, _month(start), _month(end))
				break
	return out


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

def _template_bytes():
	"""The blank workbook: a Read me sheet, then the three sheets with their headers, drop-down lists, date checks and the
	Check column, and no sample rows (PRIV-1). Built here with openpyxl, which Frappe already ships."""
	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
	from openpyxl.utils import get_column_letter
	from openpyxl.worksheet.datavalidation import DataValidation

	head, key, calc = PatternFill("solid", fgColor="1F4E79"), PatternFill("solid", fgColor="2E75B6"), PatternFill("solid", fgColor="E2EFDA")
	white, side = Font(bold=True, color="FFFFFF"), Side(style="thin", color="BFBFBF")
	box, last = Border(left=side, right=side, top=side, bottom=side), MAX_ROWS + 1
	wb = Workbook()
	rm = wb.active
	rm.title = "Read me"
	for i, (text, bold) in enumerate(READ_ME, 1):
		rm.cell(row=i, column=1, value=text).font = Font(bold=bold, size=13 if i == 1 else 11)
	rm.column_dimensions["A"].width = 120
	spec = {
		S_LOANS: {"widths": [24, 14, 18, 14, 16, 14, 14, 11, 11, 14, 16, 34, 10], "lists": {"D": ("Loan", "Advance"), "K": ("Yes", "No")},
		          "dates": ("E",), "check": (13, '=IF(A{r}="","",IF(G{r}*I{r}=J{r},"OK","FIX"))')},
		S_LOSS: {"widths": [24, 14, 18, 22, 16, 12, 14, 14, 11, 13, 30, 10], "lists": {}, "dates": ("E",),
		         "check": (12, '=IF(A{r}="","",IF(AND(H{r}*I{r}=J{r},F{r}-G{r}=J{r}),"OK","FIX"))')},
		S_INC: {"widths": [24, 14, 18, 24, 16, 16, 14, 14, 30], "lists": {"E": ("Monthly", "One-time")}, "dates": (), "check": None},
	}
	for sheet in SHEETS:
		ws, cfg = wb.create_sheet(sheet), spec[sheet]
		for j, name in enumerate(COLUMNS[sheet], 1):
			c = ws.cell(row=1, column=j, value=name)
			c.font, c.fill, c.border = white, key if j <= 2 else head, box
			c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
			ws.column_dimensions[get_column_letter(j)].width = cfg["widths"][j - 1]
		ws.row_dimensions[1].height = 48
		if cfg["check"]:
			col, formula = cfg["check"]
			for i in range(2, last + 1):
				c = ws.cell(row=i, column=col, value=formula.format(r=i))
				c.fill, c.border = calc, box
		for col, values in cfg["lists"].items():
			dv = DataValidation(type="list", formula1='"' + ",".join(values) + '"', allow_blank=True, showErrorMessage=True,
			                    errorTitle=_("Pick from the list"), error=_("Choose one of: {0}").format(", ".join(values)))
			ws.add_data_validation(dv)
			dv.add("{0}2:{0}{1}".format(col, last))
		for col in cfg["dates"]:
			dv = DataValidation(type="date", operator="greaterThan", formula1="DATE(2000,1,1)", allow_blank=True, showErrorMessage=True,
			                    error=_("Type a date like 2026-08-01"))
			ws.add_data_validation(dv)
			dv.add("{0}2:{0}{1}".format(col, last))
			for i in range(2, last + 1):
				ws["{0}{1}".format(col, i)].number_format = "yyyy-mm-dd"
		dv = DataValidation(type="whole", operator="greaterThan", formula1="0", allow_blank=True, showErrorMessage=True,
		                    error=_("The attendance device ID is a whole number"))
		ws.add_data_validation(dv)
		dv.add("B2:B{0}".format(last))
		ws.freeze_panes = "C2"
	out = io.BytesIO()
	wb.save(out)
	return out.getvalue()


@frappe.whitelist(methods=["POST"])
def template():
	"""The blank template (PRIV-1). Not kept anywhere; one Access Log row."""
	al._no_store()
	_hr_scope("old_loans_template")
	_audit(A_TEMPLATE)
	from frappe.desk.utils import provide_binary_file

	provide_binary_file("old-balances-template", "xlsx", _template_bytes())


def _row_message(sheet, n, name, device, reason):
	"""'Loans and advances · Row 7 · Ravi Kumar · device 1027: that device belongs to ...': the sheet, the row, the person, the
	device ID, then what is wrong and what to do."""
	return _("{0} · Row {1} · {2} · device {3}: {4}").format(sheet, n, name or _("no name"), device or _("none"), reason)


@frappe.whitelist(methods=["POST"])
def check_file(first_month=None):
	"""Read the uploaded workbook (in this request, never saved) and test every row of every sheet. ANY refused row:
	nothing is saved and every refused row is listed with its reason. Every row passes: the rows are saved as invisible
	Drafts under one batch id. Returns a value, never throws for a bad file, so the audit row of the attempt stays."""
	al._no_store()
	scope = _hr_scope("old_loans_check")
	user = frappe.session.user
	first = _first_month(first_month)
	sheets, err = _read_file()
	if err:
		_audit(A_CHECK, refused_file=1)
		return {"ok": False, "file_error": err}
	if not first or first < get_first_day(nowdate()):
		return {"ok": False, "file_error": _("Pick the first deduction month. It can be this month or a later one.")}
	if not any(sheets.values()):
		_audit(A_CHECK, refused_file=1)
		return {"ok": False, "file_error": _("There is nothing to bring in: all three sheets are empty. Fill at least one row, then upload again.")}
	if (sheets[S_LOSS] or sheets[S_INC]) and not _fields_ready():
		_audit(A_CHECK, refused_file=1)
		return {"ok": False, "file_error": _("This site is not ready for loss recovery and incentive rows yet: the system update that adds their fields has not been run. "
		                                     "Nothing was saved. Ask the Alvora team to finish the update, then upload the file again.")}
	parsers = {S_LOANS: lambda raw: _parse(raw), S_LOSS: lambda raw: _parse_loss(raw, first), S_INC: lambda raw: _parse_incentive(raw, first)}
	rows, parsed = [], []
	for sheet in SHEETS:
		for n, raw in sheets[sheet]:
			vals, reason = parsers[sheet](raw)
			row = {"n": n, "sheet": sheet, "id": "", "device": _text(raw[1]), "reason": reason, "plain": [], "signed": 0, "name": _text(raw[0])}
			if vals:
				row["kind"] = vals["kind"]
				parsed.append((row, vals))
			rows.append(row)
	people = _resolve_people([v for r, v in parsed if not r["reason"]], scope)
	seen_loan, ranges = {}, {}
	for row, vals in parsed:
		if row["reason"]:
			continue
		emp, reason = people[(vals["name"], vals["device"], vals["empid"])]
		if reason:
			row["reason"] = reason
			continue
		vals["employee"] = emp.name
		row["id"] = emp.name
		if vals["kind"] in LOAN_KINDS:
			if emp.name in seen_loan:
				row["reason"] = _("This Employee ID is already in this file at row {0}. One open loan at a time. Remove one of the two rows, then upload again.").format(seen_loan[emp.name])
			else:
				seen_loan[emp.name] = row["n"]
		else:
			clash = next((n0 for n0, s0, e0 in ranges.get((emp.name, vals["kind"]), []) if s0 <= vals["end"] and e0 >= vals["start"]), None)
			if clash:
				row["reason"] = _("{0} is already in this file at row {1} for the same months, and two cannot run in the same months. "
				                  "Remove one of the two rows, or change the months, then upload again.").format(emp.employee_name, clash)
			else:
				ranges.setdefault((emp.name, vals["kind"]), []).append((row["n"], vals["start"], vals["end"]))
	good = [(r, v) for r, v in parsed if not r["reason"]]
	problem = _component_error({v["kind"] for _r, v in good})
	if problem:
		_audit(A_CHECK, rows=len(rows), refused_file=1)
		return {"ok": False, "file_error": problem}
	items = [{"employee": v["employee"], "kind": v["kind"], "start": v.get("start") or first,
	          "end": v.get("end") or get_last_day(add_months(first, v["left"] - 1))} for _r, v in good]
	problems, plain, no_account, emps = _assess(items, first, scope, caller=user) if items else ({}, {}, [], {})
	for row, vals in good:
		e = emps.get(vals["employee"])
		row["reason"] = problems.get((vals["employee"], _group(vals["kind"])))
		if e:
			row["name"] = e.employee_name
			if not row["reason"] and vals["kind"] in LOAN_KINDS:
				row["plain"] = [_plain_sentence(p, e.employee_name or e.name) for p in plain.get(e.name, [])]
	for row, vals in parsed:
		if vals["kind"] in LOAN_KINDS:
			row.update(emi=vals["emi"], paid=vals["paid"], left=vals["left"], signed=vals["signed"], owed=vals["emi"] * vals["left"],
			           last=_month(add_months(first, vals["left"] - 1)), after=_("Deducted") if vals["signed"] else _("On hold"))
		else:
			row.update(emi=vals["amount"], paid=0, left=vals["months"], owed=vals["total"], last=_month(vals["end"]))
	for r in rows:
		if r["reason"]:
			r["message"] = _row_message(r["sheet"], r["n"], r["name"], r["device"], r["reason"])
	ready = [r for r in rows if not r["reason"]]
	refused = [r for r in rows if r["reason"]]
	counts = {s: {"rows": sum(1 for r in rows if r["sheet"] == s), "ready": sum(1 for r in ready if r["sheet"] == s),
	              "refused": sum(1 for r in refused if r["sheet"] == s)} for s in SHEETS}
	loans = [r for r in ready if r["sheet"] == S_LOANS]
	loss = [r for r in ready if r["sheet"] == S_LOSS]
	inc = [r for r in ready if r["sheet"] == S_INC]
	out = {"ok": True, "batch": None, "rows": rows, "ready": len(ready), "refused": len(refused), "sheets": counts,
	       "plain_count": sum(len(r["plain"]) for r in ready), "signed": sum(r["signed"] for r in loans), "loans_ready": len(loans),
	       "on_hold": sum(1 for r in loans if not r["signed"]),
	       "owed": sum(r["owed"] for r in loans), "loss_total": sum(r["owed"] for r in loss), "incentive_total": sum(r["owed"] for r in inc),
	       "monthly": sum(r["emi"] for r in loans + loss), "first": str(first), "first_label": first.strftime("%b %Y")}
	out["money_total"] = out["owed"] + out["loss_total"]
	out["not_in_file"] = _not_in_file(scope, {v["employee"] for _r, v in parsed if v["kind"] in LOAN_KINDS and v["employee"]}, first)
	said = {"loans": counts[S_LOANS]["rows"], "loss": counts[S_LOSS]["rows"], "incentives": counts[S_INC]["rows"]}
	if no_account and not refused:
		_audit(A_CHECK, rows=len(rows), refused_file=1)
		return {"ok": False, "file_error": _no_account_text(no_account)}
	if refused:
		_audit(A_CHECK, rows=len(rows), refused=len(refused), saved=0, **said)
		out["log"] = [_("{0} · {1} uploaded the file. {2} rows checked, {3} accepted, {4} refused. Nothing was saved, "
		                "because the whole file goes in together. Fix the refused rows and upload again.").format(
			_stamp(now_datetime()), _who(user), len(rows), len(ready), len(refused)) + " " + _sheet_words(said)]
		return out
	out["batch"] = _save_draft(good, emps, plain, first)
	_audit(A_CHECK, out["batch"], rows=len(rows), refused=0, saved=len(rows), **said)   # no totals here: a reader of this row could copy them before confirming (ALV-657 R2-1)
	out["log"] = _batch_log(out["batch"])
	return out


def _sheet_words(c):
	"""'Loans and advances 2, loss recovery 1, incentives 0.' for the batch history."""
	return _("Loans and advances {0}, loss recovery {1}, incentives {2}.").format(c.get("loans", 0), c.get("loss", 0), c.get("incentives", 0))


def _component_error(kinds):
	"""A sentence when a salary component the file needs is missing or the wrong kind, else None. Only the components of the
	sheets that have rows are tested. The loan components are the 095 ones and are tested by Confirm as before."""
	for kind, comp, type_ in (("Loss", LOSS_COMPONENT, "Deduction"), ("Incentive", INC_COMPONENT, "Earning")):
		if kind in kinds:
			problem = al.component_problem(comp, type_)
			if problem or not frappe.db.exists("Salary Component", comp):
				return problem or _("The salary component {0} is missing. Ask payroll to add it, then upload the file again.").format(comp)
	return None


def _not_in_file(scope, names, first):
	rows = _plain_deductions(lambda t: [t.company.isin(list(scope))], first)
	ids = sorted(e for e in rows if e not in names)
	return {"count": len(ids), "ids": ids[:20]}


def _save_draft(parsed, emps, plain, first):
	"""Allocate the batch id only now that every row passed, then one Draft row each: an Employee Advance for a loan or
	an advance, an Additional Salary for a loss recovery or an incentive. Inserted with the caller's own create right; the
	flag lets the guard know it is this method."""
	key = "OB-{0}-".format(nowdate()[:7])
	batch = key + getseries(key, 3)
	for row, v in sorted(parsed, key=lambda p: (p[1]["kind"] not in LOAN_KINDS, p[1]["employee"], p[1]["kind"])):
		e = emps[v["employee"]]
		if v["kind"] in LOAN_KINDS:
			doc = frappe.get_doc({
				"doctype": DT, "employee": e.name, "company": e.company, "posting_date": v["started"], "purpose": PURPOSE,
				"advance_amount": v["original"], "currency": e.salary_currency, "repay_unclaimed_amount_from_salary": 0,
				al.KIND: v["kind"], al.EMI: v["emi"], al.MONTHS: v["paid"] + v["left"], al.OPENING: 1, al.O_BATCH: batch,
				al.O_STATE: al.DRAFT, al.O_PAID: v["paid"], al.O_LEFT: v["left"], al.O_FIRST: first, al.O_SIGNED: v["signed"],
				al.O_REMOVED: "\n".join(plain_line(p) for p in plain.get(e.name, [])),
			})
		else:
			start = max(v["start"], getdate(e.date_of_joining)) if e.date_of_joining else v["start"]
			dates = {"from_date": start, "to_date": v["end"]} if v["recurring"] else {"payroll_date": v["end"]}
			doc = frappe.get_doc(dict({
				"doctype": "Additional Salary", "employee": e.name, "company": e.company, "currency": e.salary_currency,
				"salary_component": LOSS_COMPONENT if v["kind"] == "Loss" else INC_COMPONENT, "amount": v["amount"],
				"overwrite_salary_structure_amount": 0, "is_recurring": v["recurring"], al.O_BATCH: batch, al.O_STATE: al.DRAFT,
				al.O_FIRST: first, al.O_NOTE: v["note"]}, **dates))
		doc.flags.alvoraa_opening_import = True
		doc.insert()
	return batch


AS = "Additional Salary"
AS_FIELDS = ["name", "employee", "company", "owner", "docstatus", "amount", "salary_component", "is_recurring", "from_date", "to_date",
             "payroll_date", al.O_STATE, al.O_FIRST, al.O_SENT_ON, al.O_BATCH, "employee_name"]
EA_FIELDS = ["name", "employee", "company", "owner", "docstatus", "posting_date", "advance_amount", al.KIND, al.EMI, al.O_PAID, al.O_LEFT,
             al.O_STATE, al.O_FIRST, al.O_SIGNED, al.O_REMOVED, al.O_SENT_ON, al.O_BATCH, "employee_name"]


def _as_row(r):
	"""A Loss or Incentive Draft (an Additional Salary) in the shape of a loan row, so the send, delete, view and confirm steps
	read every row of a batch the same way: Kind, a monthly figure, the months it runs, the dates it covers."""
	r = frappe._dict(r)
	r.doctype = AS
	recurring = cint(r.is_recurring)
	r.start, r.end = (getdate(r.from_date), getdate(r.to_date)) if recurring else (get_first_day(r.payroll_date), getdate(r.payroll_date))
	r[al.KIND] = "Loss" if r.salary_component == LOSS_COMPONENT else "Incentive"
	r[al.EMI], r[al.O_LEFT], r[al.O_REMOVED], r[al.O_SIGNED] = flt(r.amount), _months(r.start, r.end), "", 0
	return r


def _batch_rows(batch, lock=False):
	"""Every row of a batch, loans and advances first: Employee Advance rows, then the Additional Salary Drafts or live rows."""
	loans = _select(DT, EA_FIELDS, lambda t: [t[al.O_BATCH] == batch, t[al.OPENING] == 1], lock, order="name")
	for r in loans:
		r.doctype = DT
	return loans + [_as_row(r) for r in _select(AS, AS_FIELDS, lambda t: [t[al.O_BATCH] == batch], lock, order="name")]


def _counts(rows):
	"""How many rows of each sheet a batch holds: counts only, so the Access Log carries no name and no amount."""
	return {"loans": sum(1 for r in rows if r.get(al.KIND) in LOAN_KINDS), "loss": sum(1 for r in rows if r.get(al.KIND) == "Loss"),
	        "incentives": sum(1 for r in rows if r.get(al.KIND) == "Incentive")}


def _items(rows):
	return [{"employee": r.employee, "kind": r.get(al.KIND), "start": r.start if r.doctype == AS else getdate(r.get(al.O_FIRST)),
	         "end": r.end if r.doctype == AS else get_last_day(add_months(getdate(r.get(al.O_FIRST)), cint(r.get(al.O_LEFT)) - 1))} for r in rows]


def _totals(rows):
	"""(money owed, incentives paid out): the two totals the second person types. Money owed is the Balance now of every loan,
	advance and loss recovery; incentives paid out is the amount x months of every incentive. Each row's figure is its monthly
	amount times the months it runs."""
	money = sum(flt(r.get(al.EMI)) * cint(r.get(al.O_LEFT)) for r in rows if r.get(al.KIND) != "Incentive")
	pay = sum(flt(r.get(al.EMI)) * cint(r.get(al.O_LEFT)) for r in rows if r.get(al.KIND) == "Incentive")
	return money, pay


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
	bad = next(((r, problems.get((r.employee, _group(r.get(al.KIND))))) for r in rows if problems.get((r.employee, _group(r.get(al.KIND))))), None)
	if bad:
		_audit(A_REFUSED, batch, why="send_recheck")
		return {"ok": False, "log": _batch_log(batch),
		        "reason": _("{0} {1}: {2} Nothing was sent. Delete this draft and upload the file again.").format(
			bad[0].employee, bad[0].employee_name, bad[1])}
	if no_account:
		return {"ok": False, "reason": _no_account_text(no_account)}
	sent = {al.O_STATE: al.SENT, al.O_SENT_ON: now_datetime()}
	frappe.db.set_value(DT, {al.O_BATCH: batch, al.OPENING: 1}, sent)
	frappe.db.set_value(AS, {al.O_BATCH: batch}, sent)
	_audit(A_SEND, batch, rows=len(rows), **_counts(rows))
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
		frappe.delete_doc(r.doctype, r.name, flags={"alvoraa_draft_delete": True, "alvoraa_opening_import": True},
		                  ignore_permissions=True, delete_permanently=True)
	_audit(A_DELETE, batch, rows=len(rows), **_counts(rows))
	return {"ok": True, "deleted": len(rows), "log": _batch_log(batch)}


# ── the second person ───────────────────────────────────────────────────────

def _my_and_waiting(user, hr, approver):
	"""{batch: [rows]} the caller may see on this screen: their own Draft or Sent batches (they made the file, so they
	may see its figures) and the Sent batches of the companies they are a Loan Approver for. A batch has Employee Advance rows,
	Additional Salary rows, or both."""
	rows = []
	for table, fields, base in ((DT, EA_FIELDS, lambda t: [t[al.OPENING] == 1, t.docstatus == 0]), (AS, AS_FIELDS, lambda t: [t.docstatus == 0])):
		found = []
		if hr:
			found += _select(table, fields, lambda t: base(t) + [t.owner == user, t[al.O_STATE].isin([al.DRAFT, al.SENT]),
			                                                     t.company.isin(hr)], order="name")
		if approver:
			# Every row of a batch that has at least one company of theirs, so a batch with a company they do not cover can be told apart.
			ids = {r.get(al.O_BATCH) for r in _select(table, [al.O_BATCH], lambda t: base(t) + [t[al.O_STATE] == al.SENT, t.company.isin(approver)])}
			found += _select(table, fields, lambda t: base(t) + [t[al.O_STATE] == al.SENT, t[al.O_BATCH].isin(list(ids))], order="name") if ids else []
		for r in found:
			r.doctype = table
		rows += [r if table == DT else _as_row(r) for r in found]
	out, listed = {}, set()
	for r in rows:
		if r.name not in listed:
			listed.add(r.name)
			out.setdefault(r.get(al.O_BATCH), []).append(r)
	return out


@frappe.whitelist()
def confirm_view(batch=None, page=0):
	"""What the page needs: the caller's own Draft or Sent batches, and the Sent batches waiting for them to confirm.
	Count of each sheet, monthly total, first month, who sent it, how many plain deductions will be removed. A batch that is NOT the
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
		b = {"batch": bid, "state": rows[0].get(al.O_STATE), "count": len(rows), "counts": _counts(rows),
		     "monthly": sum(flt(r.get(al.EMI)) for r in rows if r.get(al.KIND) != "Incentive"),
		     "first": str(rows[0].get(al.O_FIRST)), "first_label": _month(rows[0].get(al.O_FIRST)),
		     "sent_by": frappe.db.get_value("User", rows[0].owner, "full_name") or rows[0].owner,
		     "sent_on": str(rows[0].get(al.O_SENT_ON) or ""), "mine": mine,
		     "plain_count": sum(len([x for x in (r.get(al.O_REMOVED) or "").splitlines() if x.strip()]) for r in rows),
		     "in_it": bool(own & {r.employee for r in rows})}
		if mine:
			b["owed"], b["incentive_total"] = _totals(rows)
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
def confirm_batch(batch, total=None, incentive_total=None):
	"""The second person types TWO totals and the batch goes live, all of it or none (one transaction, no commit here): the money
	owed (Balance now of every loan, advance and loss recovery) and the incentives paid out (amount x months). A wrong figure in
	either changes nothing and counts as one wrong total."""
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
	if "System Manager" in frappe.get_roles(user):
		# A System Manager can read past every hide (roles, raw tables), so the second check would not be a real one (ALV-657, the user's decision 12 Dec 2026).
		return _denied(_("A System Manager cannot confirm old balances, so nothing went live. Ask a Loan Approver who is not a System Manager to confirm."),
		               "SEC-4", batch, "system_manager")
	if set(aa._own_employees(user)) & {r.employee for r in peek}:
		return _denied(_("You are in this batch, so you cannot confirm it, and nothing went live. Another Loan Approver must confirm."), "SEC-4", batch, "in_batch")
	since = add_to_date(now_datetime(), hours=-1)
	if frappe.db.count("Access Log", {"user": user, "method": A_WRONG, "creation": [">", since]}) >= WRONG_LIMIT:
		return _denied(_("Confirming is locked for you for an hour, after three totals that did not match. Nothing went live. "
		                 "Try again later, or ask another Loan Approver."), "SEC-4", batch, "locked")
	typed, typed_pay = _whole(total), _whole(incentive_total)
	if typed is None or typed < 0 or typed_pay is None or typed_pay < 0:
		return {"ok": False, "reason": _("Type the total as a whole number of rupees, digits only, in both boxes (type 0 if the file has no incentives), "
		                                 "then press Confirm. Nothing went live.")}
	rows = _batch_rows(batch, lock=True)                           # the locking read decides everything below
	if not rows or any(r.docstatus != 0 or r.get(al.O_STATE) != al.SENT for r in rows):
		return _denied(_("This batch is already confirmed or is no longer waiting, so nothing was changed. Ask HR to check the batch list."), "SEC-5", batch, "not_waiting")
	if _totals(rows) != (typed, typed_pay):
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
	_audit(A_CONFIRM, batch, rows=len(rows), total=typed, incentive_total=typed_pay, removed=result["removed"], **_counts(rows))
	result["log"] = _batch_log(batch)
	return result


def _fields_ready():
	"""True when the Custom Fields that carry a pending row's batch exist (the site has been migrated)."""
	return frappe.get_meta(AS).has_field(al.O_BATCH)


def pending_row_conditions(user=None):
	"""Additional Salary permission_query_conditions (ALV-657). A row with a batch id that is not Live yet is read by nobody but the
	Administrator, whatever their roles: a Loan Approver who also holds an HR role could otherwise add up the Drafts and read the
	totals off, which is the check the second person is there for. This module reads them through its own queries."""
	if (user or frappe.session.user) == "Administrator" or not _fields_ready():
		return ""
	return "(ifnull(`tabAdditional Salary`.`{0}`, '') = '' or `tabAdditional Salary`.`{1}` = 'Live')".format(al.O_BATCH, al.O_STATE)


def pending_row_has_permission(doc, ptype=None, user=None, debug=False):
	"""The one-record half of `pending_row_conditions`: opened by name, over REST, by report or by link. This module's own writes
	carry an in-process flag (a flag is not a field, so no request can send it). True means "not refused here"."""
	if (user or frappe.session.user) == "Administrator":
		return True
	flags = getattr(doc, "flags", None) or {}
	if any(flags.get(f) for f in ("alvoraa_opening_import", "alvoraa_opening_confirm", "alvoraa_draft_delete")):
		return True
	return not doc.get(al.O_BATCH) or doc.get(al.O_STATE) == al.LIVE


def guard_batch_row(doc, method=None):
	"""Additional Salary validate and on_trash (a doc_events entry). A loss recovery or an incentive kept for a batch is made, changed,
	submitted and deleted only by this module, which sets an in-process flag after its own role checks. A flag is not a field,
	so no browser, REST call or Data Import can send it. The row before the save is read too, so a request that clears the batch
	id cannot turn a pending row into an ordinary one that one person could submit alone."""
	before = None if doc.is_new() or method == "on_trash" else doc.get_doc_before_save()
	if not (doc.get(al.O_BATCH) or (before and before.get(al.O_BATCH))):
		return
	if any(doc.flags.get(f) for f in ("alvoraa_opening_import", "alvoraa_opening_confirm")) or (method == "on_trash" and frappe.session.user == "Administrator"):
		return
	access.refuse(_("This was brought in from earlier records. It is made and changed only by the import page, with a second person "
	                "confirming it. Nothing was changed."), "SEC-2", "additional_salary_batch_row", AS, doc.name)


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
	for comp in (set(al.COMPONENTS) if any(r.doctype == DT for r in rows) else ()):
		problem = al.component_problem(comp)
		if problem or not frappe.db.exists("Salary Component", comp):
			return {"ok": False, "reason": problem or _("The salary component {0} is missing.").format(comp)}
	problem = _component_error({r.get(al.KIND) for r in rows})
	if problem:
		return {"ok": False, "reason": problem}
	problems, plain, no_account, emps = _assess(_items(rows), first, scope, exclude_batch=batch, lock=True)
	if no_account:
		return {"ok": False, "reason": _no_account_text(no_account)}
	listed = {r.employee: [x.split(" | ")[0] for x in (r.get(al.O_REMOVED) or "").splitlines() if x.strip()] for r in rows if r.doctype == DT}
	for r in rows:
		now = sorted(p.name for p in plain.get(r.employee, []))
		bad = problems.get((r.employee, _group(r.get(al.KIND)))) or (
			None if r.doctype == AS or now == sorted(listed[r.employee]) else
			_("A plain Loan EMI or Advance Recovery deduction for this person was added, changed or removed since the file was checked."))
		if bad:
			return {"ok": False, "reason": _("{0} {1}: {2} Nothing went live. Ask HR to delete the draft and bring the file in again.").format(
				r.employee, r.employee_name, bad)}
	removed = 0
	for r in rows:                                                  # sorted by name: the same order for every request
		e = emps[r.employee]
		try:
			if r.doctype == AS:                                     # a loss recovery or an incentive: the Draft becomes live
				doc = frappe.get_doc(AS, r.name)
				doc.flags.alvoraa_opening_confirm = True
				doc.flags.ignore_permissions = True             # the Loan Approver has no right on Additional Salary; every confirm check has passed
				doc.set(al.O_STATE, al.LIVE)
				doc.submit()
				continue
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
			deduction = None
			if cint(r.get(al.O_SIGNED)):
				row = frappe.new_doc("Additional Salary")
				row.employee, row.company, row.currency = e.name, e.company, e.salary_currency
				row.salary_component = al.LOAN_COMPONENT if r.get(al.KIND) == "Loan" else al.ADVANCE_COMPONENT
				row.overwrite_salary_structure_amount = 0
				row.amount, row.is_recurring = flt(r.get(al.EMI)), 1
				row.from_date = max(first, getdate(e.date_of_joining)) if e.date_of_joining else first
				row.to_date = get_last_day(add_months(first, cint(r.get(al.O_LEFT)) - 1))
				row.insert(ignore_permissions=True)
				row.submit()
				deduction = row.name
			# Slice 176 (counsel, 13 Dec 2026): a loan whose signed sheet is NOT held goes live ON HOLD, with no deduction, until
			# HR confirms a signed slip (`release_hold`). Both kinds, Loan and Advance (Q-H).
			doc = frappe.get_doc(DT, r.name)
			doc.flags.alvoraa_opening_confirm = True
			doc.set(al.DEDUCTION, deduction)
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
	return {"ok": True, "count": len(rows), "removed": removed, "batch": batch, "counts": _counts(rows)}


# ── the owed list ───────────────────────────────────────────────────────────

def _owed_rows(companies):
	"""Every old loan or advance (and every 095 loan) that is being paid back and not over, in these companies: ONE query,
	then the card's own `_loan_row` working, so the list and the card cannot disagree."""
	today = getdate(nowdate())
	ea, ad, emp = frappe.qb.DocType(DT), frappe.qb.DocType("Additional Salary"), frappe.qb.DocType("Employee")
	q = (frappe.qb.from_(ea).left_join(ad).on(ad.name == ea[al.DEDUCTION]).join(emp).on(emp.name == ea.employee)
	     .select(emp.status.as_("e_status"), emp.relieving_date.as_("e_relieved"), ea.name, ea.employee, ea.employee_name, ea.company, ea[al.KIND], ea[al.EMI], ea[al.MONTHS], ea[al.O_PAID],
	             ea[al.FINAL], ea[al.O_LEFT], ea[al.OPENING], ea[al.DEDUCTION], ea[al.O_STATE], ea[al.O_SIGNED], ea[al.SLIP_ON], ea.docstatus.as_("r_status"),
	             ad.from_date, ad.to_date, ad.docstatus.as_("d_status"))
	     .where((ea.docstatus == 1) & ea.company.isin(list(companies)) & (ea[al.DECLINED] == 0) & (ea[al.NA] == 0)
	            & ((ea[al.OPENING] == 1) | (ea[al.KIND] == "Loan") | ea[al.CHANGED_ON].isnotnull()) & (
	                # a loan on hold has no deduction yet (slice 176): it is still owed, so it is listed, marked "On hold"
	                ((ad.docstatus == 1) & ((ad.to_date >= get_first_day(add_months(today, -1))) | (emp.status == "Left")))
	                | ad.name.isnull())))   # ALV-659: a changed loan's last month can fall one month after To date
	out = []
	for r in q.run(as_dict=True):
		row = frappe._dict(r)
		row.docstatus = 1
		row.relieved = r.e_relieved if r.e_status == "Left" else None
		d = frappe._dict(docstatus=r.d_status, from_date=r.from_date, to_date=r.to_date)
		loan = al._loan_row(row, {r[al.DEDUCTION]: d}, today)
		held = al.is_on_hold(dict(r, docstatus=r.r_status))
		if not held and (not r.to_date or getdate(r.to_date) < today) and not flt(loan["owed"]):
			continue                                   # a leaver's row stays after its end month only while something is still owed
		if not held and r[al.DEDUCTION] is None:
			continue                                   # no deduction and not on hold: a plain loan HR has not paid yet is not owed
		out.append(frappe._dict(r, loan=loan, on_hold=held))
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
	                  "last": _month(r.loan["last_month"]) if r.loan["last_month"] else None, "opening": al.is_opening(r), "on_hold": r.on_hold, "left": status.get(r.employee) != "Active",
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
