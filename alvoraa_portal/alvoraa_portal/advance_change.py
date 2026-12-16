"""ALV-659: HR changes the monthly amount of a running loan, advance or loss recovery.

Two doors, one working-out:

  * a deduction row (Additional Salary) that no request owns: a Loss Recovery, or a plain Loan EMI / Advance Recovery
    row made by hand ("row");
  * an accepted Employee Advance, made on the portal (slice 095) or brought in from old records (slice 174, live)
    ("request"). Here the request is changed too, so the loan page, the one-loan rule, the owed-today list and the
    leaver balance read the new schedule.

What it does, in ONE transaction: disables the old row, makes a new recurring row from the start month, and, when the
balance does not divide evenly, a one-time row for the last month. Nothing is written until every check has passed.
The rules are the user's (assessment 00-assessment.md, D1 to D5): HR Manager only, a note is required, no new interest,
any number of months from 1, start next month (or this month when no slip covers it).
"""

import math

import frappe
from frappe import _
from frappe.utils import add_months, cint, flt, get_first_day, get_last_day, getdate, nowdate

import hrms.alvoraa_hr_core.access as access
from alvoraa_portal import advance_loans as al

ROW = "Additional Salary"
REQUEST = al.DT
MAX_MONTHS = 120      # the ceiling when the company has not set a maximum number of months


NOT_YOURS = "This deduction or request was not found, or you are not the HR Manager who can change it."


def _rule(message, name, doctype, endpoint):
	"""A refusal that leaves a line in the security log (SEC-12 style), for who-may and not-found."""
	access.refuse(message, "ALV-659", endpoint, doctype, name)


def _months_between(first, last):
	first, last = getdate(first), getdate(last)
	return (last.year - first.year) * 12 + last.month - first.month


def _split(owed, months, amount):
	"""(emi, k, final): `k` months at `emi`, then one more month of `final` (0 when it divides evenly).
	A number of months gives the EMI rounded UP to a whole rupee, so the last month is never bigger than the rest.
	An amount gives that amount for as many whole months as fit, and what is left in one last month."""
	if months:
		if months == 1:
			return owed, 1, 0
		emi = math.ceil(owed / months)
		final = round(owed - emi * (months - 1), 2)
		if final <= 0:
			frappe.throw(_("{0} months does not work for {1} still owed: the monthly amount would already clear it "
			               "before the last month. Choose fewer months, or type a monthly amount instead.").format(
				months, al.rupees(owed)))
		return (emi, months, 0) if final == emi else (emi, months - 1, final)
	if amount >= owed:
		return owed, 1, 0
	k = int(owed // amount)
	return amount, k, round(owed - amount * k, 2)


# ── who and what: the checks, in the order the user will meet them ────────────

def _locked(doctype, name, endpoint):
	"""The role check comes first, on the company alone, so a caller who is not HR for it cannot lock a row or tell a
	name that exists from one that does not (one message for both). Then the row lock, then a read taken UNDER the lock."""
	company = frappe.db.get_value(doctype, name, "company")
	if not company:
		frappe.throw(_(NOT_YOURS), frappe.PermissionError)
	if not al._is_hr_for(company):
		_rule(_(NOT_YOURS), name, doctype, endpoint)
	if doctype == ROW and frappe.get_meta(ROW).has_field(al.O_BATCH):
		# ALV-657: a row kept for a batch is hidden from everyone until the second person confirms. Say nothing about it.
		batch, state = frappe.db.get_value(ROW, name, [al.O_BATCH, al.O_STATE])
		if batch and state != al.LIVE:
			_rule(_(NOT_YOURS), name, doctype, endpoint)
	frappe.db.get_value(doctype, name, "name", for_update=True)
	doc = frappe.get_doc(doctype, name, for_update=True)
	if access.is_own_record(doc.employee):
		_rule(_("You cannot change the monthly amount of your own loan or deduction. Another HR Manager has to do it."),
		      doc.name, doctype, endpoint)
	return doc


def _need_note(note):
	note = (note or "").strip() if isinstance(note, str) else ""
	if not note or len(note) > al.NOTE_MAX:
		frappe.throw(_("Write who in management agreed, and the date, in a few words (up to {0} letters).").format(al.NOTE_MAX))
	return note


def _live_row(name):
	row = frappe.get_doc(ROW, name, for_update=True)
	if row.docstatus != 1 or cint(row.disabled):
		frappe.throw(_("{0} is not a running deduction: it is cancelled, still a draft or already switched off. "
		               "Nothing was changed. If it was changed a moment ago, open the new one.").format(row.name))
	if row.type != "Deduction":
		frappe.throw(_("{0} is not a deduction, so its amount is not changed here. Nothing was changed.").format(row.name))
	return row


def _tail_row(row, first_day_of_next):
	"""The one-time last-month row of an uneven schedule made by this button: same person and component, paid in
	the month right after the recurring row ends. It belongs to the loan, so it is switched off and counted with it."""
	rows = frappe.get_all(ROW, filters={
		"employee": row.employee, "salary_component": row.salary_component, "is_recurring": 0, "docstatus": 1,
		"disabled": 0, "payroll_date": ["between", [first_day_of_next, get_last_day(first_day_of_next)]]},
		fields=["name", "amount", "payroll_date"], limit=2)
	if len(rows) > 1:
		frappe.throw(_("{0} has more than one one-time row in {1}. Switch off the ones that do not belong, then try again. "
		               "Nothing was changed.").format(row.name, first_day_of_next.strftime("%B %Y")))
	return rows[0] if rows else None


def _schedule(doctype, doc, today):
	"""The running schedule as the loan page reads it. Returns a dict: row (the live deduction), request (or None),
	tail (the live last-month row or None), loan (`_loan_row`'s answer), left (months of the current rows), emi, final."""
	if doctype == ROW:
		row = _live_row(doc.name)
		if not cint(row.is_recurring):
			frappe.throw(_("{0} is a one-time deduction, so there is no monthly amount to change. Nothing was changed.").format(row.name))
		owner = frappe.db.get_value(REQUEST, {al.DEDUCTION: row.name, "docstatus": ["<", 2]}, "name")
		if owner:
			frappe.throw(_("{0} belongs to the request {1}. Change the monthly amount on that request, so the loan page "
			               "changes with it. Nothing was changed.").format(row.name, owner))
		request = None
	else:
		request = doc
		if request.docstatus != 1 or cint(request.get(al.DECLINED)) or cint(request.get(al.NA)):
			frappe.throw(_("This request is not an approved, accepted advance or loan, so there is nothing to change. Nothing was changed."))
		if request.get(al.KIND) not in ("Advance", "Loan"):
			frappe.throw(_("This request is not an advance or a loan. Nothing was changed."))
		if al.is_opening(request):
			if request.get(al.O_STATE) != al.LIVE:
				frappe.throw(_("This old loan is not live yet, so its amount is not changed here. Nothing was changed."))
		elif not cint(request.get(al.ACCEPTED)):
			frappe.throw(_("The employee has not accepted this request yet, so there is no deduction to change. Nothing was changed."))
		if not request.get(al.DEDUCTION):
			frappe.throw(_("This request has no running deduction yet. Use Create deduction first. Nothing was changed."))
		row = _live_row(request.get(al.DEDUCTION))
	if row.company != doc.company:
		frappe.throw(_("{0} belongs to another company. Nothing was changed.").format(row.name))
	recurring = cint(row.is_recurring)
	if recurring:
		first, last = getdate(row.from_date), getdate(row.to_date)
		months_of_row = _months_between(first, last) + 1
		tail = _tail_row(row, add_months(get_first_day(last), 1)) if request is None or flt(request.get(al.FINAL)) else None
	else:
		first = getdate(row.payroll_date)
		last = get_last_day(first)          # a one-time row is paid in its month: that month is over only when its last day is
		months_of_row, tail = 1, None
	if request is not None and flt(request.get(al.FINAL)) and not tail:
		frappe.throw(_("The last-month deduction of this loan could not be found. Nothing was changed. "
		               "Ask the Alvora team to look at {0}.").format(request.name))
	# What `_loan_row` reads: the request itself, or one made up from the row (a plain deduction, a one-time advance).
	if request is not None and recurring:
		req = request
	else:
		req = frappe._dict(name=row.name, docstatus=1, alvoraa_months=months_of_row + (1 if tail else 0),
		                   alvoraa_emi=flt(row.amount), alvoraa_final_emi=flt(tail.amount) if tail else 0,
		                   alvoraa_deduction=row.name, alvoraa_opening=0, alvoraa_open_paid=0)
	d = frappe._dict(name=row.name, docstatus=1, from_date=first, to_date=last)
	loan = al._loan_row(req, {row.name: d}, today)
	opening = al.is_opening(req)
	left = cint(req.get(al.O_LEFT)) if opening else cint(req.get(al.MONTHS)) - cint(req.get(al.O_PAID))
	return {"row": row, "request": request, "tail": tail, "loan": loan, "left": left, "first": first,
	        "emi": flt(req.get(al.EMI)), "final": flt(req.get(al.FINAL)), "opening": opening,
	        "months": cint(req.get(al.MONTHS)), "paid_before": cint(req.get(al.O_PAID))}


def _plan(doctype, doc, months, amount, start, today):
	"""Every check, then the numbers. Writes nothing."""
	months, amount = cint(months), flt(amount)
	top = cint(al.policy(doc.company).get(al.P_MAX_MONTHS)) or MAX_MONTHS
	if bool(months) == bool(amount):
		frappe.throw(_("Type the new number of months, or the new monthly amount, not both and not neither."))
	if amount and (not math.isfinite(amount) or amount < 1 or not al.is_whole(amount)):
		frappe.throw(_("The monthly amount must be a whole number of rupees, 1 or more."))
	if frappe.db.get_value("Employee", doc.employee, "status") != "Active":
		frappe.throw(_("{0} is no longer an active employee, so the monthly amount cannot be changed. Nothing was changed. "
		               "Any amount still owed goes in their Full and Final settlement.").format(doc.employee_name))
	s = _schedule(doctype, doc, today)
	loan, row = s["loan"], s["row"]
	this_month = get_first_day(today)
	# A row that already runs longer than the company maximum (an old loan, a long loss recovery) may still be changed,
	# as long as the new schedule is no longer than the months it has left.
	idx = _months_between(s["first"], this_month)
	top = max(top, s["left"] - max(idx, 0))
	if months and not 1 <= months <= top:
		frappe.throw(_("The number of months must be from 1 to {0}.").format(top))
	slip = frappe.db.exists("Salary Slip", {"employee": doc.employee, "docstatus": 1,
	                                         "start_date": ["<=", get_last_day(this_month)], "end_date": [">=", this_month]})
	month = getdate(start) if start else add_months(this_month, 1)
	month = get_first_day(month)
	if month not in (this_month, add_months(this_month, 1)):
		frappe.throw(_("The change can start this month or next month. Choose one of them."))
	# A draft slip keeps the old EMI when it is saved again, and the new schedule would collect that month as well.
	draft = frappe.db.exists("Salary Slip", {"employee": doc.employee, "docstatus": 0,
	                                          "start_date": ["<=", get_last_day(month)], "end_date": [">=", this_month]})
	if draft:
		frappe.throw(_("A draft salary slip for {0} exists for {1} ({2}). Submit it or delete it first, then change the "
		               "amount. Nothing was changed.").format(this_month.strftime("%B %Y"), doc.employee_name, draft))
	# Last month's EMI is only counted as paid by its slip. For a person who has had pay slips, a missing one for last
	# month means the run is not finished, and the new schedule would either collect that month again or lose it.
	last_month_start = add_months(this_month, -1)
	if 1 <= idx <= s["left"] and frappe.db.exists("Salary Slip", {"employee": doc.employee, "docstatus": 1}) \
			and not frappe.db.exists("Salary Slip", {"employee": doc.employee, "docstatus": 1,
			                                         "start_date": ["<=", get_last_day(last_month_start)], "end_date": [">=", last_month_start]}):
		frappe.throw(_("{0}'s salary slip for {1} is not submitted yet, so we cannot tell whether that month's amount was "
		               "taken. Submit last month's slips first, then change the amount. Nothing was changed.").format(
			doc.employee_name, last_month_start.strftime("%B %Y")))
	if month == this_month and slip:
		frappe.throw(_("A salary slip for {0} is already submitted ({1}), so the new amount cannot start in that month. "
		               "Choose next month, {2}. Nothing was changed.").format(
			this_month.strftime("%B %Y"), slip, add_months(this_month, 1).strftime("%B %Y")))
	paid, owed = loan["paid"], flt(loan["owed"])
	if slip and 0 <= idx < s["left"]:
		# This month's slip is made, so this month's amount is already taken: it counts as paid.
		last_one = s["final"] and idx == s["left"] - 1
		paid, owed = paid + 1, owed - (s["final"] if last_one else s["emi"])
	if loan["closed"] or owed <= 0:
		frappe.throw(_("Nothing is left to collect on {0}, so there is no amount to change. Nothing was changed.").format(row.name))
	emi, k, final = _split(owed, months, amount)
	total = k + (1 if final else 0)
	if total > top:
		frappe.throw(_("That would take {0} months to collect, and the most allowed here is {1}. Choose a bigger "
		               "monthly amount or fewer months. Nothing was changed.").format(total, top))
	if emi > s["emi"]:
		frappe.throw(_("The new monthly amount {0} is more than the {1} that was agreed, and a deduction above what was "
		               "agreed is not changed here. Choose more months or a smaller amount. Nothing was changed.").format(
			al.rupees(emi), al.rupees(s["emi"])))
	to_date = get_last_day(add_months(month, k - 1))
	final_on = add_months(month, k) if final else None
	relieving = frappe.db.get_value("Employee", doc.employee, "relieving_date")
	if relieving and getdate(relieving) < (final_on or to_date):
		frappe.throw(_("{0} leaves on {1}, but this schedule would run to {2}. Choose fewer months or a bigger amount "
		               "so it ends before then, or leave the rest for the Full and Final settlement. Nothing was changed.").format(
			doc.employee_name, getdate(relieving).strftime("%d %b %Y"), (final_on or to_date).strftime("%B %Y")))
	last_month = get_last_day(add_months(month, total - 1))
	rolled = (not slip) and 0 <= idx < s["left"] and month > this_month
	return {"row": row.name, "owed": owed, "paid": paid, "old_emi": s["emi"], "old_last_month": str(loan["last_month"]),
	        "old_months": s["months"], "old_paid": s["paid_before"], "old_final": s["final"],
	        "old_final_row": s["tail"]["name"] if s["tail"] else None,
	        "old_final_on": str(getdate(s["tail"]["payroll_date"])) if s["tail"] else None,
	        "emi": emi, "months": total, "final": final, "k": k, "first_month": str(month), "last_month": str(last_month),
	        "to_date": str(to_date), "final_on": str(final_on) if final_on else None, "slip": slip,
	        "this_month_rolled": bool(rolled), "_s": s}


def _public(plan):
	return {k: v for k, v in plan.items() if not k.startswith("_")}


def _closing(amount, on, name=None):
	"""'none', or '₹2,956 in Mar 2027 (AS-0001)': the one-time last-month row, as it was or as it will be."""
	if not amount:
		return _("none")
	text = _("{0} in {1}").format(al.rupees(amount), getdate(on).strftime("%b %Y"))
	return "{0} ({1})".format(text, name) if name else text


def _comment(note, plan):
	"""Everything that moved, old and new, so the old schedule can be read a year later (the request fields are
	written straight and leave no Version row)."""
	return _("Monthly amount changed by {0} on {1}. Agreed by management: {2}. "
	         "Before: {3} a month, {4} months in all, {5} already paid before this change, last month {6}, closing row {7}. "
	         "Now: still owed {8}; {9} a month from {10}, last month {11}, closing row {12}.").format(
		frappe.session.user, nowdate(), note,
		al.rupees(plan["old_emi"]), plan["old_months"], plan["old_paid"],
		getdate(plan["old_last_month"]).strftime("%b %Y"), _closing(plan["old_final"], plan["old_final_on"], plan["old_final_row"]),
		al.rupees(plan["owed"]), al.rupees(plan["emi"]), getdate(plan["first_month"]).strftime("%b %Y"),
		getdate(plan["last_month"]).strftime("%b %Y"), _closing(plan["final"], plan["final_on"]))


# ── the two calls HR's button makes ───────────────────────────────────────────

def _door(doctype, name, endpoint):
	if doctype not in (ROW, REQUEST):
		frappe.throw(_("This cannot be changed here."), frappe.PermissionError)
	al._no_store()
	return _locked(doctype, name, endpoint)


def preview(doctype, name, months=None, amount=None, start=None):
	"""What the change would do, worked out and checked exactly as the save will. Writes nothing."""
	doc = _door(doctype, name, "preview_monthly_amount")
	return _public(_plan(doctype, doc, months, amount, start, getdate(nowdate())))


def change(doctype, name, note, months=None, amount=None, start=None, shown=None):
	"""The change. One transaction: if any step fails, the old row is still running and nothing new exists.
	`shown` is the running deduction the dialog showed in its preview. When it is no longer the one the request points
	at, somebody changed the amount in between, and a second press would build a second schedule on top."""
	doc = _door(doctype, name, "change_monthly_amount")
	current = doc.name if doctype == ROW else doc.get(al.DEDUCTION)
	if shown and shown != current:
		frappe.throw(_("Someone changed this amount a moment ago. Open it again to see the new schedule. Nothing was changed."))
	note = _need_note(note)
	today = getdate(nowdate())
	plan = _plan(doctype, doc, months, amount, start, today)
	s = plan["_s"]
	frappe.db.savepoint("alv659")
	try:
		made = _write(doc, s, plan, note)
	except Exception:
		frappe.db.rollback(save_point="alv659")
		raise
	if s["request"] is not None:
		# English on purpose, like every 095 notice: the portal bell finds it by these words (al.is_notice_text).
		al._notice(doc, "{0}{1}, ending in {2}.".format(
			al.N_CHANGED_PREFIX, al.rupees(plan["emi"]), al._month_label(plan["last_month"])), to_employee=True)
	# The other HR Managers and the company's Loan Approvers hear of it too, without the amount: one person can change
	# a debt alone, so others must see it. Loan Approvers added on the user's decision, 13 Dec 2026.
	who = frappe.utils.get_fullname(frappe.session.user)
	what = _("the {0} deduction for {1}").format(s["row"].salary_component, doc.employee_name) if s["request"] is None \
		else _("{0}'s loan").format(doc.employee_name)
	text = _("{0} changed the monthly amount of {1}.").format(who, what)
	plain = s["request"] is None
	al._notice(doc, text, to_hr=True, to_approvers=not plain, not_user=frappe.session.user, doctype=doctype)
	if plain:
		# A Loan Approver may not open a deduction record, so their copy points at no record: clicking it in Desk
		# opens the notice itself, not a "not permitted" page. One who is also an HR Manager already has the
		# linked copy above, so is skipped here (one notice each).
		al._notice(doc, text, to_approvers=True, not_user=frappe.session.user, doctype=doctype,
		           skip=al.hr_managers_for(doc.company), link=False)
	frappe.logger("advance_change").info("monthly amount changed: %s %s", doctype, name)
	return dict(_public(plan), **made)


def _write(doc, s, plan, note):
	old, tail, request = s["row"], s["tail"], s["request"]
	text = _comment(note, plan)
	for r in (old, frappe.get_doc(ROW, tail["name"]) if tail else None):
		if r:
			r.disabled = 1
			r.save()
			r.add_comment("Info", text)
	first = getdate(plan["first_month"])
	joined = frappe.db.get_value("Employee", doc.employee, "date_of_joining")
	new = frappe.new_doc(ROW)
	new.employee, new.company, new.currency = old.employee, old.company, old.currency
	new.salary_component = old.salary_component
	new.overwrite_salary_structure_amount = old.overwrite_salary_structure_amount
	new.amount, new.is_recurring = plan["emi"], 1
	new.from_date, new.to_date = (max(first, getdate(joined)) if joined else first), getdate(plan["to_date"])
	new.insert()
	new.submit()
	new.add_comment("Info", text)
	extra = None
	if plan["final_on"]:
		extra = frappe.new_doc(ROW)
		extra.employee, extra.company, extra.currency = old.employee, old.company, old.currency
		extra.salary_component = old.salary_component
		extra.overwrite_salary_structure_amount = old.overwrite_salary_structure_amount
		extra.amount, extra.is_recurring, extra.payroll_date = plan["final"], 0, getdate(plan["final_on"])
		extra.insert()
		extra.submit()
		extra.add_comment("Info", text)
	if request is not None:
		_point_request(request, s, plan, new.name, text)
	return {"new_row": new.name, "last_month_row": extra.name if extra else None}


def _point_request(request, s, plan, new_row, text):
	"""The request now reads the new schedule. EMI, months and the paid count are not 'allow on submit' fields and a
	plain save would refuse them, so they are written straight; the link goes through a save (a Version row), and the
	comment says everything that moved."""
	paid_total = plan["paid"]
	values = {al.EMI: plan["emi"], al.MONTHS: paid_total + plan["months"], al.O_PAID: paid_total,
	          al.FINAL: plan["final"] or 0, al.CHANGED_ON: nowdate()}
	if s["opening"]:
		values[al.O_LEFT] = plan["months"]
	frappe.db.set_value(REQUEST, request.name, values)
	request.reload()
	request.set(al.DEDUCTION, new_row)
	al._write(request)
	request.add_comment("Info", text)
