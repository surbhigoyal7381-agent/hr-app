"""Slice 076, Part A: the one answer to "what notices have I not read?".

The Notices card on Home, the number on the bell and the "See all" sheet all
read this one function, so the card's "N unread" and the bell cannot disagree.
Nothing else in the portal counts notices.

A notice is a grooming alert (a Notification Log row about a grooming mark or
review) or, from Part B, an announcement a Notice Sender sent. Announcements come
first ("Pinned") with who sent them; their text is stored HTML-escaped for the
desk (SEC-9), so it is unescaped here and the page escapes it again on the way in.

**Own rows only.** The query names the caller as `for_user` and Frappe's own
permission condition for Notification Log says the same, so a colleague's row
cannot come back whatever the client sends. A row is shown only while its reader
may still read the document it is about (`grooming._readable`, the same gate the
old bell used).

**Fixed fields only.** A row carries its name, the sentence, the link, the time
and whether it is read. Nothing else leaves the server.

**Bounded.** One read of at most `READ_CAP` rows, then the grooming gate (a flat
handful of queries). The cost does not grow with headcount: it is this person's
own rows.

Marking ONE notice read is Frappe's own `mark_as_read(docname)`, which only ever
changes a row where `for_user` is the caller. There is no wrapper to get wrong.
Marking them ALL read is `mark_all_seen` below, which is a wrapper, and the two
filter terms in it are the whole of its security - see its docstring.
"""

import html
import re

import frappe
from frappe import _
from frappe.utils import add_days, cint, now_datetime

from alvoraa_portal import goal_checkins, grooming, held_reminders
from alvoraa_portal.field_app_limits import SELF_KEY, _limited

# The kinds of document a notice may be about.
ANNOUNCEMENT = "Announcement"
# Slice 089: the outcome line a manager gets about a leaver report. It is the
# person's own copy, like an announcement, so it needs no gate. It is written
# with document_type "ToDo" (see leaver_report._tell) because "Employee" is what
# Desk's own notices use (DTC has 902 unread) and must stay out of this feed.
LEAVER = "ToDo"
# Slice 095: the eight advance and loan notices (advance_loans.NOTICES). Like an announcement they are
# the person's own copy. Only OUR rows count: type Alert and one of those fixed sentences, so a
# Desk assignment or share on an Employee Advance stays out of this page.
ADVANCE = "Employee Advance"
# Slice 104: the daily held-day reminder (held_reminders). The person's own copy. Only OUR rows count:
# type Alert and the fixed marker, so a Desk assignment or share on an Attendance stays out.
HELD = "Attendance"
# Goal check-ins: the due bell, the manager's "sent a check-in" and 7-day nudge, HR's no-manager notice
# (goal_checkins). The person's own copy. Only OUR rows count: type Alert and a fixed "checkin-" marker.
# The document is a Goal Check-In, which nobody below Administrator may read (ALV-663), so these rows
# must be OWN_COPY: the reader gate below would refuse every one of them.
CHECKIN = "Goal Check-In"
# Slice 188: the waive-off notices (attendance_waiver.tell). The person's own copy. Only OUR rows count: type Alert, so a
# Desk assignment or share on a request stays out. A reader may not read the request itself (a manager is told that
# one was asked and may not open it), so these rows must be OWN_COPY: the reader gate below would refuse them.
WAIVER = "Alvoraa Attendance Waiver"
OWN_COPY = (ANNOUNCEMENT, LEAVER, ADVANCE, HELD, CHECKIN, WAIVER)
NOTICE_DOCTYPES = (grooming.MARK, grooming.REVIEW, ANNOUNCEMENT, LEAVER, ADVANCE, HELD, CHECKIN, WAIVER)

CARD_ROWS = 5        # what the Home card shows (design 4.2)
READ_CAP = 100       # the most rows one call reads
SEE_ALL_DAYS = 30    # read notices stay in "See all" this long


@frappe.whitelist()
def notices_feed(see_all=0):
	"""The caller's notices.

	`see_all=0`: the unread ones, newest first, at most `CARD_ROWS` (the card).
	`see_all=1`: the last 30 days, unread first (the sheet, and the bell).

	`unread` is the true count of unread notices the caller may still read.
	`any` is whether they have ever had one in the window, so an empty card can
	say "You are up to date" or "No notices". `can_send` is whether the caller
	holds Notice Sender, so the card shows "Send a notice" (the endpoints check
	again, AC-51).

	Slice 083 (AC-24 to AC-27): `unread` used to be counted from `shown`, which
	came from a read already cut off at `READ_CAP`. A person with 150 unread
	notices was told 100, the bell said "99+", and clearing every notice the
	screen offered left the bell at 99+ - the one failure the bell exists to
	prevent. It is now counted on its own, uncapped, and `capped` says when the
	LIST was cut so the page can say so in words.

	Two extra statements, and they are split by kind on purpose (OPS-13):

	  * an announcement row is the person's own copy, so a plain `COUNT` is
	    exact and needs no gate;
	  * a grooming row is only readable while its mark or review still is, so
	    its rows are folded into the SINGLE `_readable` call this function
	    already makes. A second `_readable` call would break the <= 14
	    statement ceiling, and a plain `COUNT(*)` would count notices about
	    marks the reader may no longer see (AC-26).
	"""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	see_all = cint(see_all)

	rows = frappe.get_list(
		"Notification Log",
		filters={"for_user": user, "document_type": ["in", list(NOTICE_DOCTYPES)]},
		# Unread stays whatever its age; read ones stay for 30 days.
		or_filters=[["read", "=", 0], ["creation", ">=", add_days(now_datetime(), -SEE_ALL_DAYS)]],
		fields=["name", "subject", "link", "creation", "read", "document_type", "document_name", "type", "description"],
		order_by="creation desc", limit_page_length=READ_CAP)

	# Every unread grooming notice, however old and however many - this is the
	# read the capped one above cannot stand in for. Three fields, no subject,
	# so a long backlog costs rows and not bytes. `for_user` is named here as
	# well as being pinned by Frappe's own condition: it is the term that makes
	# this the caller's own count and nothing else (SEC-1).
	open_alerts = frappe.get_list(
		"Notification Log",
		filters={"for_user": user, "read": 0,
		         "document_type": ["in", [grooming.MARK, grooming.REVIEW]]},
		fields=["name", "document_type", "document_name"], limit_page_length=0)

	# The filter and the gate live in `bell_rows`, shared with the phone push (slice 201).
	capped = len(rows) >= READ_CAP
	shown, leaver, allowed = bell_rows(user, rows, open_alerts)
	unread = [r for r in shown if not r.read]

	unread_total = (
		frappe.db.count("Notification Log",
		                {"for_user": user, "document_type": ANNOUNCEMENT, "read": 0})
		+ sum(1 for read in leaver.values() if not read)
		+ len(_unread_advance_notices(user))
		+ sum(1 for r in shown if r.document_type in (HELD, CHECKIN, WAIVER) and not r.read)
		+ sum(1 for r in open_alerts
		      if (r.document_type, r.document_name) in allowed))

	chosen = (sorted(shown, key=lambda r: bool(r.read)) if see_all else unread[:CARD_ROWS])
	# Grooming links open the day only while grooming is on (as the old bell did).
	on = grooming.is_on() if any(r.document_type not in OWN_COPY for r in chosen) else False
	sent = [r.document_name for r in chosen if r.document_type == ANNOUNCEMENT]
	senders = dict(frappe.get_all(ANNOUNCEMENT, filters={"name": ["in", sent]},
	                              fields=["name", "sender_label"], as_list=True)) if sent else {}
	return {
		"unread": unread_total,
		# The LIST was cut, not the count. `get_inbox` already returns `cap`,
		# `shown` and `capped` per part for exactly this reason, so this is the
		# same honesty on the sibling endpoint, not a new idea.
		"capped": capped,
		"any": bool(shown),
		"can_send": 1 if "Notice Sender" in frappe.get_roles(user) else 0,
		"items": [{
			"name": r.name,
			"kind": "announcement" if r.document_type == ANNOUNCEMENT else "held" if r.document_type == HELD else "alert",
			"from": senders.get(r.document_name) if r.document_type == ANNOUNCEMENT else None,
			"text": html.unescape(r.subject or "") if r.document_type in OWN_COPY else r.subject,
			"link": _advance_link(r) if r.document_type == ADVANCE
			        else _held_link(r) if r.document_type == HELD
			        else goal_checkins.link_for(r) if r.document_type == CHECKIN
			        else r.link if on and str(r.link or "").startswith("/hrms-employee?grooming=") else None,
			"when": str(r.creation),
			"read": 1 if r.read else 0,
			# Only the held-day reminder carries a second line (the sheet's body); no other item gains a key.
			**({"body": r.description} if r.document_type == HELD and r.description else {}),
		} for r in chosen],
	}


def bell_rows(user, rows, open_alerts):
	"""Which of `rows` the bell shows `user`, sorted pinned first: (shown, leaver, allowed).

	Slice 201: this was the middle of `notices_feed`, moved here unchanged so the page and the phone push
	ask ONE function "would your bell show this?" and can never drift apart. `rows` are the person's own
	Notification Log rows (the caller read them with `for_user` named); `open_alerts` are their unread
	grooming rows. Same calls in the same order as before the move.
	"""
	# A ToDo-typed row is listed only when it is a leaver outcome line (r2-3):
	# Frappe writes ToDo rows of its own (mentions, shares, rules) and those
	# are not this page's to show.
	leaver = _leaver_lines(user)
	rows = [r for r in rows if r.document_type != LEAVER or r.name in leaver]
	rows = [r for r in rows if r.document_type != ADVANCE or _is_advance_notice(r)]
	rows = [r for r in rows if r.document_type != HELD or _is_held_notice(r)]
	rows = [r for r in rows if r.document_type != CHECKIN or goal_checkins.is_checkin_notice(r)]
	rows = [r for r in rows if r.document_type != WAIVER or r.type == "Alert"]
	# An announcement row is the person's own copy: nothing more to gate.
	alerts = [r for r in rows if r.document_type not in OWN_COPY]
	# ONE gate call for both sets. `_readable` asks a fixed number of queries
	# whatever the row count - longer IN lists, not more queries - and it keys
	# on (doctype, name), so the overlap between the two sets costs nothing.
	gate = alerts + open_alerts
	allowed = grooming._readable(user, gate) if gate else set()
	shown = [r for r in rows if r.document_type in OWN_COPY
	         or (r.document_type, r.document_name) in allowed]
	# Pinned first (announcements, then the held-day reminder), then newest first (the sort keeps creation order inside each).
	shown.sort(key=lambda r: 0 if r.document_type == ANNOUNCEMENT else 1 if r.document_type == HELD else 2)
	return shown, leaver, allowed


def _held_link(r):
	"""A reminder's link is a constant; a supervisor's added-time notice carries a day, checked here as a day
	and nothing else, so no stored text can send the person anywhere else."""
	if r.document_name == held_reminders.SUP_MARKER:
		return held_reminders.SUP_LINK
	if r.document_name == held_reminders.MARKER:
		return held_reminders.LINK
	m = re.fullmatch(re.escape(held_reminders.GROOMING_LINK) + r"(\d{4}-\d{2}-\d{2})", str(r.link or ""))
	return m.group(0) if m else None


def _is_held_notice(r):
	return r.type == "Alert" and (r.document_name in held_reminders.MARKERS or held_reminders.is_told_text(r.subject))


def _is_advance_notice(r):
	from alvoraa_portal import advance_loans
	return r.type == "Alert" and advance_loans.is_notice_text(r.subject)


def _unread_advance_notices(user):
	"""[(row name, subject)] of the caller's unread rows that are ours. The sentence for an approval has a
	number of days in it, so ours are told by words in Python, not by one SQL list."""
	rows = frappe.get_list("Notification Log", filters={"for_user": user, "document_type": ADVANCE, "type": "Alert", "read": 0},
	                      fields=["name", "subject"], limit_page_length=0)
	from alvoraa_portal import advance_loans
	return [r.name for r in rows if advance_loans.is_notice_text(r.subject)]


def _unread_own_alerts(user):
	"""Names of the caller's unread advance notices and held-day reminders that are ours."""
	from alvoraa_portal import advance_loans
	rows = frappe.get_list("Notification Log", filters={"for_user": user, "document_type": ["in", [ADVANCE, HELD]],
	                       "type": "Alert", "read": 0}, fields=["name", "subject", "document_type", "document_name"],
	                       limit_page_length=0)
	return [r.name for r in rows if (r.document_type == ADVANCE and advance_loans.is_notice_text(r.subject))
	        or (r.document_type == HELD and (r.document_name in held_reminders.MARKERS or held_reminders.is_told_text(r.subject)))]


def _advance_link(r):
	"""The borrower's four notices open their request on the portal. The approvers' and HR's
	notices carry no link: they decide in Desk, and the portal page shows only the caller's own."""
	from alvoraa_portal import advance_loans
	return "/hrms-employee?advance=" + r.document_name if advance_loans.is_employee_notice(r.subject) else None


def _leaver_lines(user):
	"""{Notification Log name: read} for the caller's own leaver outcome lines:
	type "Alert" and pointing at a ToDo that carries the leaver marker."""
	from alvoraa_portal.leaver_report import FIELD

	mine = frappe.get_list("Notification Log",
	                      filters={"for_user": user, "document_type": LEAVER, "type": "Alert"},
	                      fields=["name", "document_name", "read"], limit_page_length=0)
	if not mine:
		return {}
	real = set(frappe.get_all("ToDo", filters={"name": ["in", [r.document_name for r in mine]],
	                                           FIELD: ["is", "set"]}, pluck="name"))
	return {r.name: r.read for r in mine if r.document_name in real}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def mark_all_seen():
	"""Mark every unread notice of the caller's own three kinds as read.

	Slice 083, US-9. Moved here from `grooming.my_notices_seen`, which had no
	live caller and cleared two of the three kinds from the wrong module. One
	name, one place, and `NOTICE_DOCTYPES` stays single-sourced - the filter
	IS the constant the feed above reads, so the two can never drift apart.

	**The two filter terms are the whole of the security here, and Frappe
	checks neither.** `frappe.db.set_value` with a dict filter issues one
	direct `UPDATE` through the query builder: no permission condition, no
	`has_permission` call, nothing. So:

	  * `for_user` is what stops this clearing every colleague's notices. A
	    wrong write here is silent and unlogged and nobody would report it,
	    which is why it has an assertion of its own (AC-32).
	  * `document_type` is what stops it clearing the caller's own Desk
	    notifications that this page never showed. DTC carries 902 unread
	    `Employee` rows and PPJ's heaviest user 406 (AC-31).

	Frappe's own `mark_all_as_read` filters on `for_user` ALONE, so it would
	clear rows this page has never shown. That is why this is not a call to it.

	It takes no arguments at all, so there is no doctype, field, user or filter
	a browser can post. One set-based statement, not a loop: 86 unread notices
	cost one `UPDATE`, not 86. `update_modified=False` keeps it to that one
	statement - the named cost is that nothing records WHEN a bulk clear
	happened, accepted in the spec (section 14) because no decision turns on it.

	Safe to run twice: it sets `read = 1` where `read = 0`, so a retry, a second
	tap or a second handset matches nothing and writes nothing.
	"""
	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	frappe.db.set_value(
		"Notification Log",
		{"for_user": user, "read": 0,
		 "document_type": ["in", [d for d in NOTICE_DOCTYPES if d not in (LEAVER, ADVANCE, HELD)]]},
		"read", 1, update_modified=False)

	# An Employee Advance or Attendance row is cleared only when it is one of ours (advance: by words and type;
	# held reminder: by its marker), never the rest. One read and one update for both, so no extra statement.
	mine = _unread_own_alerts(user)
	if mine:
		frappe.db.set_value("Notification Log", {"name": ["in", mine], "for_user": user}, "read", 1, update_modified=False)
	# ToDo rows are not all this page's: only the leaver outcome lines are shown
	# (r2-3), so only those are cleared, by name. A Desk Mention stays unread (r3-1).
	unread = [n for n, read in _leaver_lines(user).items() if not read]
	if unread:
		frappe.db.set_value("Notification Log", {"name": ["in", unread], "for_user": user},
		                    "read", 1, update_modified=False)
	return {"ok": 1}
