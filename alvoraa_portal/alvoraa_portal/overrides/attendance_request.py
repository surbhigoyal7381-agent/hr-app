"""Slice 087: Frappe HR's Attendance Request blocks a punch fix in three places.

All three are methods of the stock class and run before any hook of ours, so a
`doc_events` hook cannot stop them. This subclass changes them for a **punch fix**
(a request with a missing time or punches to set aside) and calls the stock method
for every other request, so an ordinary request behaves as it always did.

- `validate_request_overlap` refuses a second request for a day while ANY request that is
  not cancelled exists, a Declined draft included. A punch fix is refused only while
  another request for the day is waiting, or one that is not a punch fix is approved.
- `validate_no_attendance_to_create` refuses a day that already has the status the request would
  write ("status unchanged"). A punch fix does not write a status; `punch_fix.apply` does.
  Since ALV-476 no request is refused for "status unchanged"; Holiday and On Leave still are.
  A run of several days that are all Holiday or On Leave is refused in words (slice 096, AC-19);
  one day keeps stock's table.
- `get_attendance_warnings` and `should_mark_attendance` read "is this a day off" from the employee's own
  Holiday List Assignment only. hrms's own `ShiftType.get_holiday_list` puts the SHIFT's list first, so a weekly
  off named only on a shift's list was written as Present on approval (slice 096, AC-19). Both methods here
  mirror stock's (hrms attendance_request.py `get_attendance_warnings`, `should_mark_attendance`) with that one
  question changed to `_is_day_off`. If a later hrms changes either stock method, this copy does not follow it.
- `create_attendance_records` writes Present with no history. A punch fix writes the day
  once, in `punch_fix.apply`.

`override_doctype_class` takes the last app's class and needs a subclass of the stock
one (frappe/model/base_document.py); `tests/test_punch_fix_087.py` pins that this is
the only override of this DocType.
"""

from datetime import datetime, time

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, format_date, getdate
from erpnext.setup.doctype.employee.employee import is_holiday
from erpnext.setup.doctype.holiday_list.holiday_list import is_holiday as list_has_holiday
from hrms.hr.doctype.attendance_request.attendance_request import AttendanceRequest
from hrms.hr.doctype.shift_assignment.shift_assignment import get_employee_shift

from alvoraa_portal.punch_fix import is_punch_fix


class AlvoraAttendanceRequest(AttendanceRequest):
	def _is_day_off(self, date):
		"""The holiday list that applies to the day: the shift's own list when the day's shift has one (as
		hrms `ShiftType.get_holiday_list`), otherwise the employee's, exactly as stock reads it."""
		shift = get_employee_shift(self.employee, datetime.combine(getdate(date), time(12, 0)),
		                           consider_default_shift=True)
		shift_list = shift and frappe.get_cached_value("Shift Type", shift.shift_type.name, "holiday_list")
		return list_has_holiday(shift_list, date) if shift_list else is_holiday(self.employee, date)

	@frappe.whitelist()      # stock's is whitelisted (the form calls it); the copy must be too
	def get_attendance_warnings(self) -> list:
		warnings = []
		for day in range(date_diff(self.to_date, self.from_date) + 1):
			attendance_date = add_days(self.from_date, day)
			if not self.include_holidays and self._is_day_off(attendance_date):
				warnings.append({"date": attendance_date, "reason": "Holiday", "action": "Skip"})
			elif self.has_leave_record(attendance_date):
				warnings.append({"date": attendance_date, "reason": "On Leave", "action": "Skip"})
			elif self.status_unchanged(attendance_date):
				warnings.append({"date": attendance_date, "reason": "Attendance status unchanged", "action": "Skip"})
			else:
				attendance = self.get_attendance_doc(attendance_date)
				if attendance:
					warnings.append({"date": attendance_date, "reason": "Attendance already marked",
					                 "record": attendance.name, "action": "Overwrite"})
		return warnings

	def should_mark_attendance(self, attendance_date: str) -> bool:
		if not self.include_holidays and self._is_day_off(attendance_date):
			frappe.msgprint(_("Attendance not submitted for {0} as it is a Holiday.").format(
				frappe.bold(format_date(attendance_date))))
			return False
		if self.has_leave_record(attendance_date):
			frappe.msgprint(_("Attendance not submitted for {0} as {1} is on leave.").format(
				frappe.bold(format_date(attendance_date)), frappe.bold(self.employee)))
			return False
		return True

	def validate_request_overlap(self):
		if not is_punch_fix(self):
			return self._overlap_ignoring_taken_back()
		others = frappe.get_all(
			"Attendance Request",
			filters={"employee": self.employee, "docstatus": ("<", 2),
			         "name": ("!=", self.name or ""),
			         "from_date": ("<=", self.to_date), "to_date": (">=", self.from_date)},
			fields=["docstatus", "alvoraa_review_status", "alvoraa_missing_time", "alvoraa_set_aside"])
		for other in others:
			waiting = other.docstatus == 0 and other.alvoraa_review_status not in ("Declined", "Withdrawn")
			other_ordinary = other.docstatus == 1 and not (other.alvoraa_missing_time or other.alvoraa_set_aside)
			if waiting or other_ordinary:
				frappe.throw(_("You already have a request for this day that HR has not decided. "
				               "Withdraw it or wait for HR."))

	def _overlap_ignoring_taken_back(self):
		"""Slice 177 (raise again): stock refuses a new request while ANY request that is not cancelled
		overlaps, and a declined or withdrawn request is still a draft. A request the employee withdrew, or
		that their MANAGER declined, no longer blocks the day. One HR declined still does (slice 096)."""
		from alvoraa_portal import attendance_levels

		fields = ["name", "docstatus", "alvoraa_review_status"]
		if attendance_levels.has_fields():
			fields.append(attendance_levels.STEP)
		filters = {"employee": self.employee, "docstatus": ("<", 2), "name": ("!=", self.name or ""),
		           "from_date": ("<=", self.to_date), "to_date": (">=", self.from_date)}
		if self.shift:
			filters["shift"] = self.shift
		for other in frappe.get_all("Attendance Request", filters=filters, fields=fields):
			taken_back = other.docstatus == 0 and (
				other.alvoraa_review_status == "Withdrawn"
				or (other.alvoraa_review_status == "Declined" and other.get(attendance_levels.STEP) == "Declined"))
			if not taken_back:
				return self.throw_overlap_error(other.name)

	def validate_no_attendance_to_create(self):
		"""ALV-476 (Surbhi, 26 Nov 2026): a day whose status would not change is still
		worth a request - HR sees it with the employee's reason. Stock refused it before
		HR ever saw it. Approving it changes nothing (stock updates a day only when the
		status differs, and links no row, so cancelling it later cannot touch the day);
		declining it changes nothing. Holiday and On Leave days are still refused."""
		if is_punch_fix(self):
			return
		warnings = self.get_attendance_warnings()
		if any(w["reason"] == "Attendance status unchanged" for w in warnings):
			return
		days = date_diff(self.to_date, self.from_date) + 1
		if len(warnings) != days or any(w["action"] == "Overwrite" for w in warnings):
			return      # stock would not refuse either; skipping its second pass over every day saves about half the reads
		if days == 1:
			return super().validate_no_attendance_to_create()      # one day: stock's own table, as before
		# Slice 096, AC-19: a run of days where every day is a day off or leave. Same test stock uses
		# (get_attendance_warnings), so filing and approval agree; said in words, not as stock's table.
		first, last = getdate(self.from_date), getdate(self.to_date)
		span = ("%d to %d %s" % (first.day, last.day, last.strftime("%b"))
		        if (first.year, first.month) == (last.year, last.month)
		        else "%d %s to %d %s" % (first.day, first.strftime("%b"), last.day, last.strftime("%b")))
		frappe.throw(_("Every day from {0} is a day off or leave, so there is nothing to fix.").format(span))

	def create_attendance_records(self):
		if not is_punch_fix(self):
			return super().create_attendance_records()
