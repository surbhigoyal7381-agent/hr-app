import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

MAX_WORDS = 500
OUTLOOKS = ("On Track", "Needs Help")


class GoalCheckIn(Document):
    def validate(self):
        """The row rules every insert path obeys, so a rule cannot be skipped by calling a different door.
        Only a NEW row is checked: an older row (no percent, no outlook) must stay readable."""
        if not self.is_new():
            return
        self.note = (self.note or "").strip()
        if len(self.note) > MAX_WORDS:
            frappe.throw(_("A note can be at most {0} characters. This one has {1}. Shorten it and send again.")
                         .format(MAX_WORDS, len(self.note)))
        if self.trajectory and self.trajectory not in OUTLOOKS:
            frappe.throw(_("The outlook must be On track or Needs help."))
        if self.trajectory == "Needs Help" and not self.note:
            frappe.throw(_("Tell your manager what help you need. A note is needed when the outlook is Needs help."))
        if self.completion_pct is not None and self.completion_pct != "":
            if cint(self.completion_pct) != self.completion_pct or not 0 <= cint(self.completion_pct) <= 100:
                frappe.throw(_("The percent must be a whole number from 0 to 100."))
        # One flag read by the waiting list, the badge, the nudge and the HR count (OPS-14).
        self.reply_owed = 1 if self.note else 0
