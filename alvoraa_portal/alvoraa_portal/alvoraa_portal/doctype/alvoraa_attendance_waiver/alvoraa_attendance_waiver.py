"""Slice 188 (ALV-730): one request to waive the red and the lost quarters of one day.

Every rule lives HERE, in `validate`, so the portal, Desk and REST meet the same one (SEC-2, SEC-3, SEC-12,
SEC-16). The endpoints in `attendance_waiver.py` only set a status and save. Hiding a button is not a rule.

  insert   only through `raise_waiver` (it sets `flags.proof_file`); the server writes who, in what capacity, what
           was charged and the last day to decide. Whatever else the caller sent is overwritten.
  change   only one move, Waiting to Withdrawn, Waived, Declined or Pay Worked Out. Every other field is frozen.
  delete   never.

After a move, `on_update` does what follows from it: the day is judged again with the waive-off read (so the
Attendance row, the payslip and the reports agree), the person's DRAFT salary slip for that month is saved again
(a submitted slip keeps what its draft showed, ALV-734), and the notices go out. All in the one transaction, so
an error anywhere rolls the status back too.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, getdate, now_datetime, today

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal import attendance_waiver as aw
from alvoraa_portal import held_day
from alvoraa_portal.payroll_rules_apply import LEAVE_FIELDS, judge, prepare, rule_set_for, write_verdict

# Set by the server when a request is raised; nothing a caller sends can change them afterwards.
FROZEN = ("employee", "company", "attendance_date", "raised_by", "raised_as", "reason", "charged_reds",
          "charged_quarters", "charged_why", "cutoff_date")
STAMPS = ("decided_by", "decided_on", "decline_reason", "withdrawn_by", "withdrawn_on")


class AlvoraaAttendanceWaiver(Document):
	def validate(self):
		if self.is_new():
			_check_raise(self)
		else:
			_check_change(self)

	def after_insert(self):
		aw.tell_raised(self)

	def on_update(self):
		before = self.get_doc_before_save()
		if before and before.status == aw.WAITING and self.status != aw.WAITING:
			_after_move(self)

	def on_trash(self):
		frappe.throw(_("A waive-off request is kept as a record and cannot be deleted."))


def _refuse(message, rule, doc=None):
	access.refuse(message, rule, "waiver save", aw.DOCTYPE, getattr(doc, "name", None))


def _same(a, b):
	if a in (None, "") and b in (None, ""):
		return True
	a, b = str(a).strip(), str(b).strip()
	if len(a) == len(b) == 10 and a.count("-") == b.count("-") == 2:      # a date, as stored: 2026-12-12
		try:
			return getdate(a) == getdate(b)
		except Exception:
			pass
	return a == b


# ── raising ──────────────────────────────────────────────────────────────────

def _check_raise(doc):
	user = frappe.session.user
	if not doc.flags.get("proof_file"):
		_refuse(_("A waive-off is asked from the Attendance screen, with one file as proof. Nothing was saved."), "SEC-7", doc)
	try:
		date = getdate(doc.attendance_date)
	except Exception:
		frappe.throw(_(aw.GENERIC))
	cap = aw.capacity(user, doc.employee)
	if not cap:
		_refuse(_(aw.GENERIC), "SEC-4", doc)
	emp = frappe.db.get_value("Employee", doc.employee, ["company", "user_id"], as_dict=True)
	# The server's values, whatever was sent (SEC-3).
	doc.raised_by, doc.raised_as, doc.company, doc.status = user, cap, emp.company, aw.WAITING
	for f in STAMPS:
		doc.set(f, None)

	doc.reason = (doc.reason or "").strip()
	if not doc.reason:
		frappe.throw(_("Say in a line what happened."))
	if len(doc.reason) > aw.REASON_MAX:
		frappe.throw(_("The reason can be up to {0} characters. Yours is {1}. Shorten it and send again.").format(
			aw.REASON_MAX, len(doc.reason)))

	rule_set = rule_set_for(emp.company)
	if not rule_set:
		frappe.throw(_(aw.GENERIC))
	if not aw.eligible_approvers(emp.company, emp.user_id, user, limit=1):
		frappe.throw(_(aw.NO_APPROVER))        # the real reason, as the screen says it: nobody to decide, ask HR

	# Lock the day first, then check again: two raises at one moment must leave one request (SEC-6).
	fields = ["name", "employee", "attendance_date", "status", "shift", "company", "alvoraa_held_confirmed",
	          "alvoraa_confirmed_out_time", "alvoraa_evaluated_on"] + list(LEAVE_FIELDS)
	att = frappe.db.get_value("Attendance", {"employee": doc.employee, "attendance_date": date,
	                                         "docstatus": 1}, fields, as_dict=True, for_update=True)
	if not att or not att.alvoraa_evaluated_on:
		frappe.throw(_(aw.GENERIC))        # a day the engine never judged shows no marks (P7)
	doc.attendance_date = date
	verdict = judge(att, prepare(rule_set, date, date, employee=doc.employee))
	if verdict.held or (verdict.reds <= 0 and verdict.total_quarters <= 0):
		frappe.throw(_(aw.GENERIC))        # greens are never waived; a held or uncharged day has nothing to waive
	if att.status == "Absent" and not verdict.doubled:
		frappe.throw(_(aw.GENERIC))        # an ordinary absent day: a waive-off would change nothing in pay (Q-2)

	doc.cutoff_date = add_days(date, aw.waive_days(emp.company))
	if getdate(today()) > doc.cutoff_date:
		frappe.throw(_("The last day to ask for this day was {0}. Ask HR.").format(aw.day_text(doc.cutoff_date)))
	if aw.is_paid(doc.employee, date, emp.company):
		frappe.throw(_("Pay for this month is already worked out, so a waive-off cannot be asked here. Ask HR about this day."))
	# A locking read, or REPEATABLE READ hands the second raiser a snapshot from before the first one committed.
	other = frappe.db.get_value(aw.DOCTYPE, {"employee": doc.employee, "attendance_date": date,
	                                         "status": ("in", aw.LIVE)}, ["name", "status"], as_dict=True, for_update=True)
	if other:
		frappe.throw(_("You cannot ask again for this day. If you think this is wrong, talk to HR.")
		             if other.status == aw.DECLINED else _("A request for this day is already open."))
	doc.charged_reds, doc.charged_quarters = verdict.reds, verdict.total_quarters
	doc.charged_why = " ".join(verdict.reasons)


# ── changing ─────────────────────────────────────────────────────────────────

def _check_change(doc):
	before = doc.get_doc_before_save()
	if not before:
		return
	if any(not _same(doc.get(f), before.get(f)) for f in FROZEN):
		_refuse(_("These details cannot be changed by hand. Nothing was saved."), "SEC-16", doc)
	if doc.status == before.status:
		if any(not _same(doc.get(f), before.get(f)) for f in STAMPS):
			_refuse(_("These details cannot be changed by hand. Nothing was saved."), "SEC-16", doc)
		return
	refuse_if_closed(before)
	# The server writes who and when. The decline reason is the one thing a caller supplies, and only a decline keeps it.
	for f in STAMPS:
		if f != "decline_reason" or doc.status != aw.DECLINED:
			doc.set(f, None)
	if doc.status == aw.WITHDRAWN:
		_check_withdraw(doc, before)
	elif doc.status in (aw.WAIVED, aw.DECLINED, aw.PAY_WORKED_OUT):
		_check_decide(doc, before)
	else:
		_refuse(_("These details cannot be changed by hand. Nothing was saved."), "SEC-16", doc)


def _check_open(before):
	"""A request closes by the calendar: past its last day, or its person left or moved."""
	if aw.closed_reason(before):
		frappe.throw(_("This request closed on {0}. Nothing was changed.").format(aw.day_text(before.cutoff_date)))


def _check_withdraw(doc, before):
	"""SEC-13: the person (Active), or the one who raised it while they may still raise for that person."""
	user = frappe.session.user
	person = frappe.db.get_value("Employee", {"name": before.employee, "status": "Active"}, "user_id")
	if not (person == user or (before.raised_by == user and aw.capacity(user, before.employee))):
		_refuse(_("You cannot withdraw this request."), "SEC-13", doc)
	_check_open(before)
	doc.withdrawn_by, doc.withdrawn_on = user, now_datetime()


def _check_decide(doc, before):
	user = frappe.session.user
	if before.company not in aw.approver_companies(user):
		_refuse(_("You cannot decide this request."), "SEC-1", doc)
	access.refuse_own_decision(before.employee, aw.DOCTYPE, doc.name, "waiver save")
	if before.raised_by == user:
		_refuse(_("You raised this request yourself, so you cannot decide it. Someone else must decide it."), "SEC-2", doc)
	_check_open(before)

	if doc.status == aw.DECLINED:
		doc.decline_reason = (doc.decline_reason or "").strip()
		if not 0 < len(doc.decline_reason) <= aw.REASON_MAX:
			frappe.throw(_("Say why, in a line. Without a reason the person cannot understand the answer."))
		doc.decided_by, doc.decided_on = user, now_datetime()
		return

	paid = aw.is_paid(before.employee, before.attendance_date, before.company)
	if doc.status == aw.PAY_WORKED_OUT:
		if not paid:
			_refuse(_("These details cannot be changed by hand. Nothing was saved."), "SEC-16", doc)
		doc.decided_by, doc.decided_on = user, now_datetime()
		return
	if paid:
		frappe.throw(_("Could not approve: pay for the month was worked out before you decided. Nothing was changed."))

	rule_set = rule_set_for(before.company)
	if not rule_set:
		frappe.throw(_("This day cannot be waived now. Nothing was waived."))
	# SEC-11: the server saw the file opened, after it was attached. A tick on a screen is only a prompt.
	files = frappe.get_all("File", filters={"attached_to_doctype": aw.DOCTYPE, "attached_to_name": doc.name,
	                                        "is_private": 1}, fields=["creation"], limit_page_length=2)
	if len(files) != 1:
		frappe.throw(_("This request does not have exactly one private file, so it cannot be approved."))
	if not aw.viewed_since(user, doc.name, files[0].creation):
		frappe.throw(_("Open the file first (View full size), then tick the box."))
	# The charge has not moved since it was asked. The request is still Waiting in the database, so a judge now
	# does not yet read it: this is the engine's own, unwaived figure.
	date = getdate(before.attendance_date)
	att = frappe.db.get_value("Attendance", {"employee": before.employee, "attendance_date": date, "docstatus": 1},
	                          ["name", "employee", "attendance_date", "status", "shift", "company",
	                           "alvoraa_held_confirmed", "alvoraa_confirmed_out_time"] + list(LEAVE_FIELDS),
	                          as_dict=True, for_update=True)
	verdict = judge(att, prepare(rule_set, date, date, employee=before.employee)) if att else None
	if not verdict or (verdict.reds, verdict.total_quarters) != (before.charged_reds, before.charged_quarters):
		frappe.throw(_("This day was worked out again after it was asked, and the marks changed. Ask again."))
	doc.decided_by, doc.decided_on = user, now_datetime()


# ── after a move ─────────────────────────────────────────────────────────────

def _after_move(doc):
	if doc.status == aw.WAIVED:
		att = frappe.db.get_value("Attendance", {"employee": doc.employee, "attendance_date": doc.attendance_date,
		                                         "docstatus": 1}, ["name", "employee", "attendance_date", "status", "shift",
		                                                           "company", "alvoraa_held_confirmed",
		                                                           "alvoraa_confirmed_out_time"] + list(LEAVE_FIELDS), as_dict=True)
		# Judged again, now that the request reads Waived: the row, the slip and every report take the new figure.
		# Read with the two "Out Time Confirmed" fields, so a day HR confirmed does not go back to Held.
		date = getdate(doc.attendance_date)
		write_verdict(att.name, judge(att, prepare(rule_set_for(att.company), date, date, employee=doc.employee)))
		# A saved draft slip is paid as it stands when it is submitted (ALV-734), so it is saved again now.
		held_day.refresh_draft_slip(doc.employee, doc.attendance_date)
	aw.tell_changed(doc)


def refuse_if_closed(doc):
	"""Only a request that is still waiting can be moved. The first decision wins; the next caller is told so."""
	if doc.status != aw.WAITING:
		frappe.throw(_("This request was withdrawn. Nothing is left for you to do.") if doc.status == aw.WITHDRAWN
		             else _("Already decided: {0} decided this request a moment ago. Nothing is left for you to do.").format(
			             aw._full_name(doc.decided_by)))
