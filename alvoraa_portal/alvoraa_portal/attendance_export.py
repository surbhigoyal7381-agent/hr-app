"""Download the Attendance team view as a CSV file (slice 100, "attendance export").

ONE SOURCE OF ROWS. The rows come from `attendance_correction.team_days` and
from nowhere else: this module reads no table, so the file can never be wider
than the screen. A second reader would reopen the leaver trap (ALV-259) - a store
HR person marked `Left` whose login still works has no companies, and a
company-keyed guard written here would hand them the whole site. A test parses
this file and fails on any read of its own.

THE ORDER OF THINGS, and why it is this order:

1. The rate limit (10 in 10 minutes per user) runs before the function body.
2. `_export_standing()` runs BEFORE `team_days`. For a caller with no company,
   `team_days` returns every active employee, so that caller is refused first.
3. A durable row is written and committed BEFORE the file is built. If it cannot
   be written, nothing is returned (Surbhi, 19 Nov 2026: no export without a
   record). `made` means "prepared", not "proven delivered".
4. The file is built in memory and returned in the reply. Nothing is written to
   disk, kept in a cache or put in a log. The audit row names no employee.
"""

import csv
import io
import re
import time

import frappe
from frappe import _
from frappe.utils import flt, now, now_datetime, today
from frappe.utils.csvutils import escape_formula_injection
from hrms.alvoraa_hr_core.access import refuse

from alvoraa_portal.attendance_correction import _export_standing, team_days
from alvoraa_portal.field_app_limits import SELF_KEY, _limited

ACCESS_LOG = "Alvoraa Photo Access Log"
SOURCE = "Attendance export"
ENDPOINT = "alvoraa_portal.attendance_export.export_team_days_csv"
# The audit row's one Data field holds 140 characters at most.
REFERENCE_WIDTH = 140

# The file's words. Fixed by the spec (SEC-12); they are not translated.
# ALV-649 adds "Counted" beside "Punches", so the column numbers after it MOVE ON BY ONE.
# Surbhi's decision, 12 Dec 2026: side by side beats leaving the positions alone, because the
# whole point is to read the two numbers together. Anything outside this system that reads the
# file by column position has to be told.
HEADER = ["Record ID", "Employee number", "Name", "Company", "Branch", "Department",
          "Date", "Status", "Shift", "First in", "Last out", "Hours", "Punches", "Counted",
          "Late in", "Left early", "Needs a look"]
# The screen's own words (`TR_FLAGS` in portal.js). A test makes the two agree.
FLAG_WORDS = {
	"no_clock_out": "No clock-out",
	"absent_not_counted": "Absent: check-out not counted",
	"absent_short": "Absent: too few hours",
	"absent": "Absent",
	"short": "Short hours",
}
# Slice 102: the Held chip. A status, not a flag, so it is not in FLAG_WORDS; `team_days` selects it.
HELD_CHIP = "held"


# The limit sentence below is read once, when this module loads, so it is never in the
# caller's language. `_limited` takes a plain string; held_team (twice) and hr_api do the same.
@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10, window=600,
          message=_("You have made 10 downloads in the last 10 minutes. Please wait a few minutes "
                    "and try again. Your filters are kept."))
def export_team_days_csv(from_date=None, to_date=None, employee=None, only=None,
                         department=None, branch=None, group="person"):
	"""The team's days for these filters as one CSV, in the reply and nowhere else.

	Returns `{"csv": text, "rows": n, "filename": name}`. The filters are the
	ones the screen sends to `team_days`, plus `group`, which only orders rows.
	"""
	for value in (from_date, to_date, employee, only, department, branch, group):
		if value is not None and not isinstance(value, str):
			frappe.throw(_("The download could not start because a filter was not text. "
			               "Reload the page and try again."))
	only = (only or "").strip()
	if only and only not in FLAG_WORDS and only != HELD_CHIP:
		frappe.throw(_("Choose Everything or one of the day types shown, then press Download again."))
	filters = {"from": from_date, "to": to_date, "branch": branch, "department": department,
	           "chip": only, "person": bool(employee)}

	standing = _export_standing()
	if standing == "central":
		_refused("refused: not company-limited", filters, "not_company_limited",
		         _("Downloading is not available for a login that is not limited to a company. "
		           "Ask your administrator."))
	if standing != "yes":
		_refused("refused: no permission", filters, "no_role",
		         _("You cannot download the attendance list. If you think you should be able to, "
		           "ask your administrator."))

	began = time.monotonic()
	try:
		out = team_days(from_date=from_date or None, to_date=to_date or None,
		                employee=employee or None, only=only or None,
		                department=department or None, branch=branch or None,
		                start=0, page_length=10_000_000, limit=10_000_000)
	except frappe.PermissionError:
		_record(_reference("refused: no permission", filters))
		raise
	except frappe.ValidationError as e:
		_record(_reference("refused: too long" if str(e) == _("Please choose a period of three months or less.")
		                   else "refused: invalid request", filters))
		raise
	read_ms = int((time.monotonic() - began) * 1000)

	rows = out["rows"]
	if len(rows) != out["total"]:
		frappe.throw(_("The list changed while the file was being made. Press Download again."))
	# What `team_days` itself reported, so the record needs no read of its own.
	if out.get("branches_limited_to"):
		scope = "%d branches" % len(out["branches_limited_to"])
	else:
		scope = "%d companies" % len({p.get("company") for p in out["people"]})
	filters.update({"from": out["from_date"], "to": out["to_date"], "rows": len(rows),
	                "read_ms": read_ms, "scope": scope})

	_write_audit_first(_reference("made", filters))

	text = _csv(out, group)
	return {"csv": text, "rows": len(rows), "filename": _filename(out, filters)}


def _refused(outcome, filters, rule, sentence):
	"""One row, one security-log line, one plain sentence. Nothing is built."""
	_record(_reference(outcome, filters))
	refuse(sentence, rule, ENDPOINT)


def _reference(outcome, f):
	"""The one compact string in `reference_name`: never longer than 140 characters.

	The fixed parts come first and the two free-text names (a branch, a
	department) are cut to what is left, so a 120-character branch name cannot
	turn the button into a refusal. Never a person's name or id: a named person
	is `person=yes`.
	"""
	# Clipped: before the call has been read, these are the caller's own words.
	period = "%s..%s" % ((f["from"] or "-")[:10], (f["to"] or "-")[:10])
	parts = [outcome, period]
	if "rows" in f:
		parts += ["%d rows" % f["rows"], "read=%dms" % f["read_ms"]]
	parts += ["chip=%s" % (f["chip"] or "-"), "person=%s" % ("yes" if f["person"] else "no")]
	if "scope" in f:
		parts.append("scope=%s" % f["scope"])
	text = "; ".join(parts)[:REFERENCE_WIDTH]
	for label, value in (("branch", f.get("branch")), ("dept", f.get("department"))):
		value = " ".join(str(value or "").split())
		room = REFERENCE_WIDTH - len(text) - len("; %s=" % label)
		if value and room > 0:
			text += "; %s=%s" % (label, value[:room])
	return text


def _insert(reference):
	"""The one insert, and it RAISES. `company` and `employee` stay empty on
	purpose: a row with neither is readable by System Manager and Administrator
	only, so a company HR Manager cannot list who exported what.

	`company` is set to "" and NOT left out. Frappe fills a missing Link from the
	caller's default Company, which put the site's own company on the row and
	made it readable by that company's HR Manager (found by the test)."""
	frappe.get_doc({
		"doctype": ACCESS_LOG,
		"source": SOURCE,
		"company": "",
		"reference_name": reference,
		"viewed_by": frappe.session.user,
		"viewed_at": now(),
		"viewed_on_date": today(),
	}).insert(ignore_permissions=True)
	frappe.db.commit()


def _record(reference):
	"""A refusal's row. If it cannot be written the refusal still stands: nothing left."""
	try:
		_insert(reference)
	except Exception as e:
		frappe.log_error(title="Attendance export: a refusal could not be recorded",
		                 message=type(e).__name__)


def _write_audit_first(reference):
	"""Row first. If it cannot be written, no file (the control, not the row)."""
	try:
		_insert(reference)
	except Exception as e:
		# The exception's name only, never the traceback or what the call held
		# in its locals: an Error Log row must not copy the attendance rows.
		frappe.log_error(title="Attendance export: the audit row could not be written",
		                 message=type(e).__name__)
		frappe.throw(_("The file was not made because the download could not be recorded. "
		               "Nothing was downloaded. Try again, and if it keeps failing tell your "
		               "administrator the time."))


def _csv(out, group):
	"""The file: a BOM once, the header, one line per person per day, CRLF throughout.

	Each column is named below. Nothing iterates a row, so a field `team_days`
	adds later (designation is already in its rows) cannot reach the file.
	"""
	people = {p["name"]: p for p in out["people"]}
	by_date = group == "date"
	days = sorted(out["rows"], key=lambda r: (
		(r["date"], (r["employee_name"] or "").casefold(), r["employee"]) if by_date
		else ((r["employee_name"] or "").casefold(), r["employee"], r["date"])))
	buffer = io.StringIO()
	writer = csv.writer(buffer, lineterminator="\r\n")
	writer.writerow(HEADER)
	for r in days:
		who = people.get(r["employee"]) or {}
		punches = int(r["punches"] or 0)
		writer.writerow([_cell(c) for c in (
			r["employee"],
			who.get("employee_number"),
			r["employee_name"],
			who.get("company"),
			r["branch"] or "No branch set",
			r["department"],
			r["date"],
			r["status"],
			r["shift"],
			r["in_time"],
			r["out_time"],
			_hours(r["hours"]),
			punches,
			# ALV-649. `punches` is what the machine saved; this is what the system
			# counted, repeat scans folded. They differ when a reader read one card
			# twice, and the difference is why an apparently even day reads as held.
			# `r["counted"]`, not `.get`: these rows come straight from `team_days` and
			# nowhere else ("ONE SOURCE OF ROWS", top of this module), so a missing field
			# is a fault worth hearing about. A silent 0 beside "Punches 4" would read as
			# "every scan was thrown away" - more alarming than the bug being fixed.
			int(r["counted"] or 0),
			("Yes" if r["late"] else "No") if punches else "",
			# "No" only where the shift marks early exits; elsewhere a person who left
			# early would read "No", so the cell is empty, as it is with no punch.
			("Yes" if r["early"] else "No" if r.get("early_tracked") else "") if punches else "",
			"" if r["status"] == "Held" else FLAG_WORDS.get(r["flag"], ""),
		)])
	return "﻿" + buffer.getvalue()


def _cell(value):
	"""Frappe's own formula guard first, then a line break becomes a space."""
	text = escape_formula_injection("" if value is None else str(value))
	return text.replace("\r", " ").replace("\n", " ")


def _hours(value):
	"""A number with at most two decimals and no unit; empty when 0."""
	hours = flt(value, 2)
	return ("%.2f" % hours).rstrip("0").rstrip(".") if hours else ""


def _filename(out, f):
	"""Built here, so the Done line and the saved file cannot disagree. Never a
	person's name or id: one chosen person is the token `1-person`."""
	def slug(text):
		return re.sub(r"[^A-Za-z0-9]+", "-", text or "").strip("-")

	parts = [slug(f["branch"]), slug(f["department"]), slug("Held" if f["chip"] == HELD_CHIP else FLAG_WORDS.get(f["chip"], "")),
	         "1-person" if f["person"] else ""]
	stamp = now_datetime().strftime("%Y-%m-%d-%H%M")
	return "_".join(["attendance", out["from_date"], "to", out["to_date"]]
	                + [p for p in parts if p] + [stamp]) + ".csv"
