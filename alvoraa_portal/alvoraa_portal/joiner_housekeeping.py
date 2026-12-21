"""Deleting what a joiner sent, on counsel's rules, once a day.

Slice 078, step 6. 078-PRIV-6, and counsel's answer of 29 October 2026 with
Surbhi's four defaults of 31 October.

## The rules, and which clock each one runs on

| Case | Rule | Setting, default |
|---|---|---|
| **Their identity documents** | **A second clock, and counsel's ruling 4 is why it exists.** A photograph of an identity card goes much sooner than a candidate record: 30 to 60 days against 180 to 365. It deletes the `File` rows only, bytes included, and leaves every typed field alone - **including on a row nobody ever actioned**, counted from when it arrived, or an ignored submission would keep an identity document until the 90-day backstop took the whole row | `alvoraa_joiner_document_days`, **45**, range 30-60 |
| They became an employee | the details are already their personnel record, so the copy is redundant. Erased on the next run - **unless the row still holds the files the person uploaded, in which case it is skipped** (slice 082: nothing moves those files to the `Employee` yet, so erasing them would destroy the only copy). Their files stay on the document clock above | — |
| They did not join (Cancelled or Expired) | **not erased the moment HR gives up on them** - counsel reversed that, because the employer has its own candidate record-keeping duties. A window from when the invite closed | `alvoraa_joiner_not_hired_days`, **180**, range 180-365 |
| Nobody ever actioned it | erased anyway, from when it arrived, **whatever state it is in** - because the 18 September 2026 policy prohibits indefinite retention in so many words | `alvoraa_joiner_backstop_days`, **90** |
| Before that happens | HR is **told**, so the backstop is a safety net rather than a surprise | `alvoraa_joiner_warn_days`, **75** |

Every number is a setting because **our customers are the Data Controllers and
we are a Data Processor**: our job is the tools and the settings, not the
periods. The defaults are Surbhi's, recorded with her name and date in
`03-implementation-notes.md`, and they are the Processor supplying a sensible
starting point rather than the Controller having chosen.

## Three things this deliberately does

* **Real deletion.** The fields are cleared and the uploaded files are deleted,
  bytes included. Counsel's September policy prohibits indefinite soft
  deletion, so there is no "deleted" flag anywhere and no value of any setting
  means "keep for ever".
* **Legal hold wins.** A flagged row is skipped however old it is. Deleting
  something somebody has asked you to preserve is worse than keeping it too
  long. HR's own Purge is the one exception, because there the erasure is the
  obligation.
* **It says what it did.** A count to the log, so "are these actually being
  deleted" has an answer that is not "look in the files folder and guess".
  Counts only - never a name, never a field, never a file.
"""

import frappe
import hrms.alvoraa_org_structure.settings as org_settings
from frappe import _
from frappe.utils import add_to_date, cint, getdate, now

from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	LIVE,
	TERMINAL,
	delete_the_documents,
	erase,
)

DOCTYPE = "Alvoraa Joiner Submission"
BATCH = 500


def _days(key, fallback):
	try:
		value = cint(org_settings.get(key))
	except Exception:
		value = 0
	return value if value > 0 else fallback


def run_daily():
	"""The one scheduled job in this slice. Nothing else here goes on a queue.

	Safe to run twice: `erase` skips a row it has already erased, and the
	warning is recorded on the row so a second run does not send it again.
	"""
	if not frappe.db.exists("DocType", DOCTYPE):
		return {"skipped": "pre-onboarding is not installed on this site"}

	out = {
		"hired": _erase_the_redundant_copies(),
		# Counsel's SECOND clock (ruling 4), and it runs FIRST among the
		# erasures so that a row crossing both clocks on the same night loses
		# its documents under the rule that names them. It keeps its OWN
		# count, because without one "did the documents actually go" has no
		# answer (AC-89).
		"documents": _delete_the_documents_sooner(),
		"not_hired": _erase_the_ones_who_did_not_join(),
		"backstop": _erase_the_untouched(),
		"warned": _warn_hr_before_the_backstop(),
		"reminded": _remind_hr_to_finish_the_arrived(),
	}
	# Slice 100, D18: COUNT ONLY, and last, with its own guard so a fault here can
	# never stop the erasures above. It deletes nothing and holds nothing.
	out["past_retention"] = _count_documents_past_retention()
	if any(out.values()):
		frappe.logger("alvoraa").info(f"joiner retention: {out}")
	return out


EMPLOYEE_DOCUMENT_YEARS_KEY = "alvoraa_employee_document_years"


def _count_documents_past_retention():
	"""How many people left more than N years ago and still hold a document row.

	N is read from the raw setting, NOT through `org_settings.get`, which raises
	on a value that is not a number. A missing or unreadable value means "do
	nothing" and says so (fails closed), the opposite of `_days`, which falls
	back to 45 - right for 45, wrong for a retention period. Counts only; no
	names, no ids. Returns 0 when it did nothing."""
	try:
		raw = frappe.db.get_default(EMPLOYEE_DOCUMENT_YEARS_KEY)
		years = int(float(raw)) if raw not in (None, "") else 5
		if years < 1 or years > 50:
			raise ValueError("out of range")
		cutoff = frappe.utils.add_years(frappe.utils.today(), -years)
		leavers = frappe.get_all("Employee", filters={"relieving_date": ["<", cutoff]},
		                         pluck="name", limit_page_length=0)
		if not leavers:
			return 0
		n = len({r for r in frappe.get_all(
			"Employee Document", filters={"parenttype": "Employee", "parent": ["in", leavers],
			                              "attachment": ["is", "set"]},
			pluck="parent", limit_page_length=0)})
		frappe.logger("alvoraa").info(f"employee documents past retention: {n} employee(s), nothing deleted")
		return n
	except Exception:
		frappe.logger("alvoraa").warning("employee documents retention count skipped: the setting could not be read")
		return 0


def _since_it_arrived(days):
	"""The two ways a "since it arrived" clock starts (slice 189). A row HR has given a joining
	date waits up to four months for it, so its clock starts on THAT day, not on the day the
	row was made (Surbhi, 19 Dec 2026). Every other row counts from `creation`, as before.
	Returns two filter sets; a row matches one of them or neither, never both."""
	cutoff = add_to_date(now(), days=-days)
	# `between`, not `<`: Frappe reads an empty date as 0001-01-01 in a `<` test, so a plain `<` would match
	# every row that has no joining date at all. A joining date is never earlier than 2000.
	return ({"agreed_joining_date": ("is", "not set"), "creation": ("<", cutoff)},
	        {"agreed_joining_date": ("between", ("2000-01-01", add_to_date(getdate(cutoff), days=-1)))})


def _read(filters, fields=None):
	"""The one place the daily job reads joiner rows. It runs with no session, so it ignores permissions here
	and nowhere else: `fields=None` gives the names, otherwise the rows with those fields."""
	return frappe.get_all(DOCTYPE, filters=filters, fields=fields, pluck=None if fields else "name",
	                      limit_page_length=BATCH, ignore_permissions=True)


def _todo(filters):
	filters = dict(filters)
	filters["erased_on"] = ("is", "not set")
	filters["legal_hold"] = 0
	return _read(filters)


def _erase_the_redundant_copies():
	"""They joined, so the details are already their Employee record.

	**Slice 082 put a guard in front of this, and without it the slice would
	destroy the customer's own records.** Linking the Employee is new: before
	082 nothing in the product wrote `Alvoraa Joiner Submission.employee`, so
	*Made an employee* was unreachable and this pass never fired on a real row.
	The moment HR can link, it fires - and `erase` calls
	`delete_the_documents`, which deletes the uploaded identity documents
	permanently, bytes included. This pass runs FIRST in `run_daily`, so it
	would happen the first night.

	The typed details really are redundant once HR has saved them onto the
	`Employee`. **The uploaded files are not, because nothing copies them
	anywhere yet** - the document move waits on a count of who can read an
	`Employee` (082-PRIV-1) and on counsel's answer in writing (082-PRIV-2).

	So: **a hired row that still holds its uploaded files is skipped.** Its files
	stay on the 30-day document clock they are already on
	(`_delete_the_documents_sooner`, counsel's ruling 4), which is unchanged -
	nothing is kept longer than before and nothing is deleted sooner.

	**The guard retires itself.** When the move ships, a moved row has no files
	attached to it any more, so this pass resumes on its own. There is no switch
	to remember and no flag to clear.
	"""
	done = kept = 0
	for name in _todo({"status": "Made an employee"}):
		if _still_holds_its_documents(name):
			kept += 1
			continue
		if erase(name, why="They became an employee, so the copy was redundant"):
			done += 1
	if kept:
		# A count and a reason. Never a name, never a file.
		frappe.logger("alvoraa").info(
			f"joiner retention: {kept} hired row(s) kept, because the documents "
			f"the person uploaded are still on the invite and nothing has moved "
			f"them to the employee record yet")
	return done


def _still_holds_its_documents(name):
	"""True while the uploaded files are still attached to the invite.

	**Fail closed: if it cannot tell, it says yes and the documents are kept.**
	A false yes costs one row an extra erase cycle; a false no destroys a
	person's identity documents for good.
	"""
	try:
		return bool(frappe.db.count("File", {
			"attached_to_doctype": DOCTYPE, "attached_to_name": name,
		}))
	except Exception:
		frappe.log_error(f"Could not count the files on {name}, so they were kept",
		                 "Joiner retention")
		return True


def _erase_the_ones_who_did_not_join():
	"""Counsel's window, from when the invite CLOSED rather than from when it
	arrived - the employer's candidate record-keeping runs from the decision.

	From `closed_on`, NOT from `modified`. `modified` moves on any later edit,
	so ticking legal hold and unticking it again would restart the clock. A row
	with no `closed_on` is one the controller never stamped, so the backstop
	below catches it instead of this leaving it for ever.
	"""
	days = _days("alvoraa_joiner_not_hired_days", 180)
	cutoff = add_to_date(now(), days=-days)
	done = 0
	for name in _todo({"status": ("in", ("Cancelled", "Expired")),
	                   "closed_on": ("<", cutoff)}):
		if erase(name, why=f"They did not join, and the {days}-day window has passed"):
			done += 1
	return done


def _erase_the_untouched():
	"""The backstop. From when it ARRIVED, whatever state it is in.

	This is the one that makes "nothing is kept indefinitely" true: a submission
	nobody ever actioned would otherwise sit for ever, and no setting here has a
	value that means never.
	"""
	days = _days("alvoraa_joiner_backstop_days", 90)
	done = 0
	for clock in _since_it_arrived(days):
		for filters in _not_arrived_unfinished(clock):
			for name in _todo(filters):
				if erase(name, why=f"Nobody actioned it within {days} days"):
					done += 1
	return done


def _not_arrived_unfinished(clock):
	"""Slice 189, her decision (20 Dec 2026): a row where the manager pressed Joined but no Employee
	exists yet is never erased by this clock. HR is reminded instead (`_remind_hr_to_finish_the_arrived`).
	Two filter sets, because "no first day, or an Employee exists" is an OR. A row matching both is
	erased once: `erase` skips a row already erased."""
	return ({**clock, "joined_on": ("is", "not set")}, {**clock, "employee": ("is", "set")})


def _delete_the_documents_sooner():
	"""Counsel's ruling 4: a photograph of an identity card goes much sooner than
	the record it was sent with.

	**It deletes the `File` rows only, bytes included. The typed fields are not
	touched.** 30 to 60 days against 180 to 365 - one setting could not say both,
	which is why `alvoraa_joiner_document_days` exists at all.

	Two reads, not one, because the clock starts in two different places and both
	are deliberate:

	  * a **closed** row counts from `closed_on`, never from `modified`, for the
	    reason already learned and written on the field itself - ticking legal
	    hold and unticking it again would restart the clock;
	  * a row **nobody ever actioned** counts from `creation`, whatever state it
	    is in. Without that half, an ignored submission would keep an identity
	    document until the 90-day backstop took the whole row - against counsel's
	    30 to 60 (AC-87).

	Legal hold wins, as it does for the record clock. HR is told AT the deletion
	rather than before it (OQ-6): a pre-warning needs a second setting and a
	second stamp field, and HR already has legal hold and a visible row.

	No stamp field is needed to stop it running twice. The second run finds no
	files, deletes nothing, and says nothing.
	"""
	days = _days("alvoraa_joiner_document_days", 45)
	cutoff = add_to_date(now(), days=-days)
	done = 0
	for filters in ({"status": ("in", TERMINAL), "closed_on": ("<", cutoff)},
	                # A person who ARRIVED (the manager pressed Joined) but whose record HR has not finished is not a
	                # no-show: their papers wait for HR, not for this clock (security review F3).
	                *({"status": ("in", LIVE), "joined_on": ("is", "not set"), **f} for f in _since_it_arrived(days))):
		for name in _todo(filters):
			deleted = delete_the_documents(name)
			cleared = _clear_the_early_fields(name)
			if deleted:
				done += deleted
				_tell_hr_the_documents_went(name, deleted, days)
			elif cleared and frappe.db.get_value(DOCTYPE, name, "invited_by"):
				_tell(frappe.db.get_value(DOCTYPE, name, "invited_by"), name,
				      _("Details on a joiner invite were deleted"),
				      _("The gender, date of birth and not-here reason on invite {0} were deleted after {1} days, "
				        "because the person did not join. The rest of the record stays for now.").format(name, days),
				      f"Could not say the early details on {name} had gone")
	if done:
		frappe.db.commit()
	return done


EARLY_FIELDS = ("gender", "date_of_birth", "not_here_reason")


def _clear_the_early_fields(name):
	"""Counsel C4 and C7 (20 Dec 2026): at 45 days a person who did not join loses the three details that
	were only needed to get them started, with the documents. The rest of the typed record stays on its own
	180-day clock (her decision 1). A person who joined is not touched. No status changes (her decision 2):
	a machine does not decide that somebody did not join. Returns True when something was cleared."""
	row = frappe.db.get_value(DOCTYPE, name, ("status", *EARLY_FIELDS), as_dict=True)
	if not row or row.status == "Made an employee" or not any(row[f] for f in EARLY_FIELDS):
		return False
	frappe.db.set_value(DOCTYPE, name, {f: None for f in EARLY_FIELDS}, update_modified=False)
	# HR's own earlier edits wrote the values into the row's history; the wipe is not real while they stay.
	from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import _sweep_the_history

	_sweep_the_history(name)
	frappe.db.commit()
	return True


def _tell_hr_the_documents_went(name, deleted, days):
	"""M16, through the `Notification Log` the job already uses.

	It names the REFERENCE and the count, never the person, never the type and
	never the file. An email would be a copy we cannot erase.
	"""
	invited_by, employee = frappe.db.get_value(DOCTYPE, name, ["invited_by", "employee"]) or (None, None)
	if not invited_by:
		return
	# Slice 100 (AC-121): when the person was hired and a copy is on the employee
	# record, say so. With no copy there, the old words stand.
	if employee and frappe.db.exists("Employee Document", {
			"parent": employee, "parenttype": "Employee", "attachment": ["is", "set"]}):
		_tell(invited_by, name,
		      _("Joiner invite copies deleted"),
		      _("The copies on invite {0} were deleted after {1} days. The copy "
		        "on the employee record is safe.").format(name, days),
		      f"Could not say the documents on {name} had gone")
		return
	_tell(invited_by, name,
	      _("Identity documents on a joiner invite were deleted"),
	      _("The {0} identity document(s) on invite {1} were deleted after {2} "
	        "days, which is how long your organisation keeps a photograph of an "
	        "identity card. Ask again if you still need them. The rest of the "
	        "invite is untouched.").format(cint(deleted), name, days),
	      f"Could not say the documents on {name} had gone")


def _tell(user, reference, subject, body, if_it_fails):
	"""One `Notification Log` row, and **the one bypass this module needs for
	both of its messages.**

	Nobody holds `create` on `Notification Log` - Frappe writes its own the same
	way - and this runs from the scheduler, with no session at all. Funnelled
	into one function rather than two so that the bypass is counted once and
	argued once (079-SEC-7).

	It names the REFERENCE, never the person. Whoever opens the row can see the
	name; a notification does not need to carry it. And it is a notification
	rather than an email, because an email is a copy we cannot erase.
	"""
	try:
		frappe.get_doc({
			"doctype": "Notification Log",
			"for_user": user,
			"type": "Alert",
			"document_type": DOCTYPE,
			"document_name": reference,
			"subject": subject,
			"email_content": body,
		}).insert(ignore_permissions=True)
		return True
	except Exception:
		frappe.log_error(if_it_fails, "Joiner retention")
		return False


def _warn_hr_before_the_backstop():
	"""Tell whoever issued the link, once, before the backstop takes it.

	Uses Frappe's own `Notification Log`, which is what the bell in the portal
	already reads - not a new mechanism and not an email, because an email
	naming a joiner is one more place a non-employee's data travels.

	It names the REFERENCE, never the person. Whoever opens the row can see the
	name; a notification does not need to carry it.
	"""
	warn = _days("alvoraa_joiner_warn_days", 75)
	stop = _days("alvoraa_joiner_backstop_days", 90)
	if warn >= stop:
		# Mis-set. The setter refuses this, so it can only arrive by a direct
		# write - and a warning after the deletion is not a warning.
		return 0
	rows = {}
	for clock in _since_it_arrived(warn):
		# An arrived row is not going to be deleted, so it must not be told it will be (slice 189).
		for each in _not_arrived_unfinished(clock):
			for row in _read({"status": ("in", ("Invited", "Submitted")), **each,
			                  "erased_on": ("is", "not set"), "warned_on": ("is", "not set")},
			                 ["name", "invited_by"]):
				rows[row.name] = row
	sent = 0
	for row in rows.values():
		if not _tell(row.invited_by, row.name,
		             _("A joiner's details will be deleted in {0} days")
		             .format(stop - warn),
		             _("Nobody has turned invite {0} into a staff record. It is "
		               "deleted {1} days after it arrived, which is how we keep "
		               "nothing indefinitely. Open it to act on it, or tick legal "
		               "hold if it must be kept.").format(row.name, stop),
		             f"Could not warn about {row.name}"):
			continue
		frappe.db.set_value(DOCTYPE, row.name, "warned_on", now(),
		                    update_modified=False)
		sent += 1
	if sent:
		frappe.db.commit()
	return sent


def _remind_hr_to_finish_the_arrived():
	"""Slice 189, her decision (20 Dec 2026). The manager pressed Joined, and 90 days later HR still has
	not finished the Employee. The backstop leaves such a row alone, so this tells whoever issued the
	invite to finish it (or cancel it), through the same `Notification Log` as the other two messages.
	It names the REFERENCE, never the person.

	**Once per row, not every night:** it stamps `warned_on`, the field the pre-deletion warning uses.
	The two never meet, because that warning skips arrived rows. A `warned_on` older than the arrival is
	a warning sent before the person came, so it does not count and the reminder still goes. A failed
	message leaves no stamp, so tomorrow tries again."""
	stop = _days("alvoraa_joiner_backstop_days", 90)
	rows = {}
	for clock in _since_it_arrived(stop):
		for row in _read({"status": ("in", LIVE), **clock, "joined_on": ("is", "set"), "employee": ("is", "not set"),
		                  "erased_on": ("is", "not set")},
		                 ["name", "invited_by", "joined_on", "warned_on"]):
			rows[row.name] = row
	sent = 0
	for row in rows.values():
		if not row.invited_by or (row.warned_on and getdate(row.warned_on) >= getdate(row.joined_on)):
			continue
		if not _tell(row.invited_by, row.name,
		             _("A joiner arrived, and the record is not finished"),
		             _("The manager marked the person on invite {0} as joined, and {1} days have passed without an "
		               "employee record. Open it and finish the record, or cancel it. It is not deleted while it "
		               "waits.").format(row.name, stop),
		             f"Could not remind HR to finish {row.name}"):
			continue
		frappe.db.set_value(DOCTYPE, row.name, "warned_on", now(), update_modified=False)
		sent += 1
	if sent:
		frappe.db.commit()
	return sent


def expire_the_dead_sign_ins():
	"""Move a sign-in past its date to `Expired`, which closes the account.

	The status change is what does the work: the controller's `on_update`
	disables the account, strips its role, clears its sessions and destroys its
	credential, in the same transaction (079-SEC-5). **So this is no longer
	cosmetic.** Under the bearer link it only changed what HR SAW, because the
	framework already refused an expired key.

	**Both live states, not only `Invited`.** Decision 4a means a joiner who has
	already sent their form still has a working sign-in, so a `Submitted` row
	reaching its date has an account to close too. Under 078 this read `Invited`
	only, because sending burned the link.
	"""
	rows = frappe.get_all(DOCTYPE,
	                      filters={"status": ("in", LIVE),
	                               "expires_on": ("<", now())},
	                      fields=["name", "status", "agreed_joining_date", "user"],
	                      limit_page_length=BATCH,
	                      ignore_permissions=True)
	done = 0
	for row in rows:
		name = row.name
		if row.status == "Submitted" and row.agreed_joining_date:
			# Slice 189 (her decision 3, 19 Dec 2026). A form that was SENT and has a joining
			# date waits for that day. Day 7 closes the joiner's sign-in, not the row.
			_close_a_waiting_sign_in(name)
			continue
		try:
			doc = frappe.get_doc(DOCTYPE, name)
			doc.status = "Expired"
			doc.flags.ignore_permissions = True
			doc.save(ignore_permissions=True)
			done += 1
		except Exception:
			frappe.log_error(f"Could not expire {name}", "Joiner retention")
	if done:
		frappe.db.commit()
		frappe.logger("alvoraa").info(f"joiner sign-ins expired: {done}")
	return done


def _close_a_waiting_sign_in(name):
	"""Close the account of a row that is waiting for its joining day, and leave the row alone.
	The sign-in date is emptied afterwards, so tomorrow's read does not find the row again (a
	few hundred waiting rows would otherwise be read every night for four months). The press
	opens the account again and sets a new date (`joiner_login.make_the_login`)."""
	try:
		doc = frappe.get_doc(DOCTYPE, name)
		from alvoraa_portal.joiner_invite import end_the_sign_in

		if end_the_sign_in(doc, why="The sign-in's 7 days passed; the row waits for the joining day"):
			frappe.db.set_value(DOCTYPE, name, "expires_on", None, update_modified=False)
			frappe.db.commit()
			frappe.logger("alvoraa").info(f"joiner sign-in closed, row kept waiting: {name}")
	except Exception:
		frappe.log_error(f"Could not close the waiting sign-in on {name}", "Joiner retention")


def daily():
	"""What `hooks.py` names. Expire first, then erase, so a sign-in that died
	today is in the right state before the clocks are read."""
	return {"expired": expire_the_dead_sign_ins(), **run_daily()}


# ── OPS-28: the one invariant worth watching ────────────────────────────────

@frappe.whitelist()
def joiner_counts(days=7):
	"""Sign-ins made, submissions received, and the one invariant HR glances at.

	**The alert is the invariant: submissions must never exceed links issued.**
	More submissions than sign-ins means one credential is being used by
	several people, which is visible here before HR notices records for people
	they never invited. No new tool: two numbers we already have.
	"""
	from alvoraa_portal.joiner_invite import HR_ROLES_WIDE

	if not set(HR_ROLES_WIDE) & set(frappe.get_roles()):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
	since = add_to_date(now(), days=-max(1, cint(days)))
	issued = frappe.db.count(DOCTYPE, {"creation": (">", since)})
	sent = frappe.db.count(DOCTYPE, {"submitted_at": (">", since)})
	return {
		"days": cint(days),
		"links_issued": issued,
		"submissions": sent,
		# True is the normal state. False is the thing to look at.
		"invariant_holds": sent <= issued,
	}
