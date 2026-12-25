"""Proof on attendance fixes (slice 103, ALV-635).

A company can ask an employee to attach proof (a photo or PDF) to a fix they raise
for themselves. The rule lives on the Attendance Request document, so Desk, REST,
an import and the portal all meet it:

* `stamp_proof_required` (before_insert) writes whether THIS request needed proof,
  from what the company's switch said when it was raised. A caller's own value is
  ignored. Any doubt stamps 1 (fail closed).
* `guard_proof_fields` (validate) refuses a hand change to the stamp or to the
  "verified" fields. `read_only` protects nothing on save in Frappe.
* `require_proof_before_approval` (before_submit) refuses to approve a stamped
  request that has no private file. Declining never reaches it.

Part B: `verify_proof` (an approver marks the file as looked at) and `approve_verified`
(up to 20 verified rows, each one decided by `decide()` itself, in its own savepoint).

Everything else (the forms, the Approvals row) only draws what these decide.
"""

import frappe
from frappe import _
from frappe.utils import cint, get_datetime

REQUEST = "Attendance Request"
ACCESS_LOG = "Alvoraa Photo Access Log"
MAX_BULK = 20
STAMP = "alvoraa_proof_required"
VERIFIED = ("alvoraa_proof_verified_by", "alvoraa_proof_verified_on", "alvoraa_proof_file")
PROOF_COLUMNS = (STAMP,) + VERIFIED


def missing_sentence():
	"""What an employee is told when they send a fix without the proof their company asks for."""
	return (_("Your company needs proof for this fix.") + " "
	        + _("Attach proof above, or ask your manager to raise it for you."))


def needs_sentence():
	return _("This request needs proof and has none. Decline it, or attach proof to it in Desk first.")


def proof_needed(company, held, away=False):
	"""Does this company ask for proof on this kind of fix? One fresh read, never the cache.
	An unreadable switch means yes. `away` is a timed On Duty, Work From Home, Field Work or Training request
	(ALV-789, owner, 24 Dec 2026): proof is asked when EITHER the ordinary switch or the held-day one is on."""
	from alvoraa_portal import held_day

	if not company:
		return True
	try:
		if away:
			return any(cint(v) for v in frappe.db.get_value("Company", company, [held_day.PROOF_FIX, held_day.PROOF_HELD]))
		return bool(cint(frappe.db.get_value(
			"Company", company, held_day.PROOF_HELD if held else held_day.PROOF_FIX)))
	except Exception:
		return True


def _needs_proof(doc):
	"""True when the employee raised this themselves and their company asks for proof for this kind of fix."""
	from alvoraa_portal import punch_fix

	user_id, company = frappe.db.get_value("Employee", doc.employee, ["user_id", "company"])
	own = bool(user_id) and (doc.get("owner") or frappe.session.user) == user_id
	timed = punch_fix.is_punch_fix(doc)
	return own and proof_needed(company, timed, away=bool(timed and doc.reason in punch_fix.AWAY_REASONS))


def stamp_proof_required(doc, method=None):
	"""before_insert. 1 only when the employee raises it themselves and their company's switch
	for this kind of fix is on. A manager's or HR's request, and the employee's replacement of
	a time they dispute (no screen can attach a file to it), are 0."""
	# ALV-789 (security N3): first hook of the insert, before any rule reads the reason. Frappe trims it later, and
	# "On Duty " would otherwise be judged as something that is not an away reason.
	if isinstance(doc.get("reason"), str):
		doc.reason = doc.reason.strip()
	doc.set(STAMP, 0)
	for field in VERIFIED:
		doc.set(field, None)
	if frappe.flags.get("punch_fix_replaces"):
		return
	try:
		if _needs_proof(doc):
			doc.set(STAMP, 1)
	except Exception:
		doc.set(STAMP, 1)


def _same(a, b):
	if a in (None, "") and b in (None, ""):
		return True
	try:
		return get_datetime(a) == get_datetime(b)
	except Exception:
		return str(a) == str(b)


def _kind_changed(doc, before):
	from alvoraa_portal import punch_fix

	return bool(punch_fix.is_punch_fix(doc)) != bool(punch_fix.is_punch_fix(before))


def guard_proof_fields(doc, method=None):
	"""validate. Only `stamp_proof_required` writes the stamp and only `verify_proof` writes
	the verified fields (with db_set, which skips validate)."""
	if doc.is_new():
		return
	before = doc.get_doc_before_save()
	if not before:
		return
	if cint(doc.get(STAMP)) != cint(before.get(STAMP)) or any(
			not _same(doc.get(f), before.get(f)) for f in VERIFIED):
		from hrms.alvoraa_hr_core.access import refuse
		refuse(_("The proof fields on a request cannot be changed by hand. Nothing was saved."),
		       "SEC-2", "Attendance Request save", REQUEST, doc.name)
	if not cint(before.get(STAMP)) and _kind_changed(doc, before):
		# A held-day fix turned into an ordinary one (the employee may): the ordinary rule now applies.
		# Raise only, never lower, so a stamp of 1 stays 1.
		try:
			doc.set(STAMP, 1 if _needs_proof(doc) else 0)
		except Exception:
			doc.set(STAMP, 1)


def private_files(names):
	"""name -> list of {name, creation} for the private files on these requests.
	One query, whatever the number of requests."""
	out = {n: [] for n in names}
	if not names:
		return out
	for f in frappe.get_all("File", filters={
			"attached_to_doctype": REQUEST, "attached_to_name": ("in", list(names)), "is_private": 1},
			fields=["name", "attached_to_name", "creation"], order_by="creation asc",
			limit_page_length=0):
		out[f.attached_to_name].append(f)
	return out


def require_proof_before_approval(doc, method=None):
	"""before_submit. Submitting is approving."""
	if cint(doc.get(STAMP)) and not private_files([doc.name])[doc.name]:
		frappe.throw(needs_sentence())


def proof_columns():
	"""The proof columns this site has (a deploy without a migrate lacks them)."""
	try:
		return [c for c in PROOF_COLUMNS if frappe.db.has_column(REQUEST, c)]
	except Exception:
		return []


def _views(names):
	"""name -> when the CALLER last opened that request's file. One query."""
	from alvoraa_portal import expense_evidence

	out = {}
	if not names or not frappe.db.exists("DocType", ACCESS_LOG):
		return out
	for v in frappe.get_all(ACCESS_LOG, filters={
			"reference_name": ("in", list(names)), "viewed_by": frappe.session.user,
			"source": expense_evidence.SOURCE[REQUEST]},
			fields=["reference_name", "viewed_at"], limit_page_length=0):
		if v.reference_name not in out or get_datetime(v.viewed_at) > get_datetime(out[v.reference_name]):
			out[v.reference_name] = v.viewed_at
	return out


def _still_verified(row, files):
	""""Verified" is derived: the three fields are set and the request still has exactly the one
	private file that was verified. A second or a swapped file voids it, and nobody has to remember
	to clear anything."""
	return bool(row.get("alvoraa_proof_verified_by") and row.get("alvoraa_proof_verified_on")
	            and len(files) == 1 and files[0].name == row.get("alvoraa_proof_file"))


def _opened(files, seen):
	"""Has the caller opened the file as it is now? The log has one row per viewer per file per
	day, so a file replaced after today's first look cannot be told apart from the old one: a safe
	"no" (spec AC-53)."""
	return bool(files and seen and get_datetime(seen) >= get_datetime(files[-1].creation))


def proof_rows(rows):
	"""The proof line of every Approvals row, by request name: at most four queries (files, the
	caller's views, and only when something is verified: names and roles of the verifiers), the
	same for 5 rows or 100.
	State: verified, attached (a private file), needs (stamped, no file), none (not required)."""
	names = [r["name"] for r in rows]
	files, views = private_files(names), _views(names)
	valid = {r["name"] for r in rows if _still_verified(r, files[r["name"]])}
	verifiers = {r["alvoraa_proof_verified_by"] for r in rows if r["name"] in valid}
	full_name, hr = {}, set()
	if verifiers:
		full_name = {u.name: u.full_name for u in frappe.get_all(
			"User", filters={"name": ("in", list(verifiers))}, fields=["name", "full_name"])}
		hr = set(frappe.get_all("Has Role", filters={
			"parenttype": "User", "parent": ("in", list(verifiers)),
			"role": ("in", ["HR Manager", "HR User", "System Manager"])}, pluck="parent"))
	out = {}
	for r in rows:
		f = files[r["name"]]
		state = "verified" if r["name"] in valid else "attached" if f else "needs" if cint(r.get(STAMP)) else "none"
		out[r["name"]] = {"state": state, "one_file": len(f) == 1, "viewed": _opened(f, views.get(r["name"]))}
		if state == "verified":
			by = r["alvoraa_proof_verified_by"]
			out[r["name"]]["verified"] = {
				"you": by == frappe.session.user, "name": full_name.get(by) or by,
				"manager": by not in hr, "on": str(r["alvoraa_proof_verified_on"])}
	return out


@frappe.whitelist(methods=["POST"])
def verify_proof(name):
	"""Mark the one file on this request as looked at. It never approves.

	The gates are `decide`'s own (`decide_gates`), then: exactly one private file, and the SERVER's
	view log says the caller opened it. Nothing about the file comes from the client. `db_set`
	with update_modified=False, so a held day's approval token (read from `modified`) stays good."""
	import alvoraa_portal.attendance_correction as ac
	from hrms.alvoraa_hr_core.access import refuse

	if not ac._may_review():
		frappe.throw(_("You do not review attendance corrections."), frappe.PermissionError)
	try:
		doc = frappe.get_doc(REQUEST, name, for_update=True)
	except frappe.DoesNotExistError:
		frappe.clear_messages()
		refuse(_("That employee is outside the companies and branches you look after."), "SEC-17",
		       "attendance_proof.verify_proof", REQUEST, None)
	ac.decide_gates(doc, name, "attendance_proof.verify_proof")
	files = private_files([name])[name]
	if not files:
		frappe.throw(_("This request has no proof to verify."))
	if len(files) > 1:
		frappe.throw(_("This request has more than one file, so it cannot be marked verified. "
		               "Open it and approve it one at a time."))
	seen = _views([name]).get(name)
	if not seen:
		frappe.throw(_("Open the proof first, then mark it verified."))
	if not _opened(files, seen):
		frappe.throw(_("Open the proof again tomorrow, or approve this one at a time."))
	doc.db_set({"alvoraa_proof_verified_by": frappe.session.user,
	            "alvoraa_proof_verified_on": frappe.utils.now(),
	            "alvoraa_proof_file": files[0].name}, update_modified=False)
	frappe.logger("alvoraa").info("proof verified: %s by %s" % (name, frappe.session.user))
	return proof_rows([frappe.db.get_value(REQUEST, name, ["name"] + proof_columns(), as_dict=True)])[name]


def _bulk_sentences():
	return {
		"not_yours": _("you cannot approve this one (it is yours, or not yours yet)."),
		"decided": _("this request was already decided."),
		"changed": _("the proof was changed after you marked it verified. Open it and check it again."),
		"gone": _("this person's file is no longer there."),
		"token": _("it changed after the page loaded; open it and look again."),
		"not_verified": _("it is not marked verified. Open it and look."),
		"other": _("it could not be approved. Open it and look again."),
	}


def _undo_row():
	"""After a deadlock the savepoint is gone (error 1305): fall back to a plain rollback. Earlier rows
	were committed, so only this row is lost (the `held_team` pattern)."""
	try:
		frappe.db.rollback(save_point="proof_row")
	except Exception:
		frappe.db.rollback()


@frappe.whitelist(methods=["POST"])
def approve_verified(rows=None):
	"""Approve up to 20 rows the caller has marked verified. No approval logic of its own: each
	row is a `decide()` call, in its own savepoint, so every gate and the proof guard run again.
	`rows` is a list of {name, seen}; `seen` is the held-day token the card carried. Anything
	else on a row is not read. The answer has request names and sentences only."""
	import alvoraa_portal.attendance_correction as ac
	from alvoraa_portal import punch_fix
	from alvoraa_portal.held_team import _refusal_of

	try:
		rows = frappe.parse_json(rows) if isinstance(rows, str) else rows
	except Exception:
		frappe.throw(_("The rows could not be read. Reload the page and try again."))
	if not isinstance(rows, list) or not rows:
		frappe.throw(_("Tick at least one verified row first."))
	if len(rows) > MAX_BULK:
		frappe.throw(_("You can approve up to 20 at a time. Untick some and press again."))
	clean, seen_names = [], set()
	for r in rows:
		r = r if isinstance(r, dict) else {}
		name = r.get("name") if isinstance(r.get("name"), str) else ""
		if name and name not in seen_names:
			seen_names.add(name)
			clean.append({"name": name, "seen": r.get("seen") if isinstance(r.get("seen"), str) else ""})
	if not ac._may_review():
		frappe.throw(_("You do not review attendance corrections."), frappe.PermissionError)
	clean.sort(key=lambda r: r["name"])    # two callers take their locks in the same order
	say, results, reasons = _bulk_sentences(), [], {}

	def left_out(name, why, sentence=None):
		reasons[why] = reasons.get(why, 0) + 1
		results.append({"name": name, "ok": False, "sentence": sentence or say[why]})

	for row in clean:
		name = row["name"]
		frappe.db.commit()    # a savepoint alone is not enough: other code in the path commits
		frappe.db.savepoint("proof_row")
		try:
			doc = frappe.get_doc(REQUEST, name, for_update=True)
			ac.decide_gates(doc, name, "attendance_proof.approve_verified")
			files = private_files([name])[name]
			if not doc.get("alvoraa_proof_verified_by") or not doc.get("alvoraa_proof_verified_on"):
				_undo_row()
				left_out(name, "not_verified")
				continue
			if not files:
				_undo_row()
				left_out(name, "gone")
				continue
			if not _still_verified(doc.as_dict(), files):
				_undo_row()
				left_out(name, "changed")
				continue
			if punch_fix.is_punch_fix(doc) and (not row["seen"] or row["seen"] != punch_fix.seen_token(doc)):
				_undo_row()
				left_out(name, "token")
				continue
			ac.decide(name, 1, seen=row["seen"] or None)
			frappe.db.commit()
			results.append({"name": name, "ok": True})
		except frappe.PermissionError:
			_undo_row()
			frappe.clear_messages()
			left_out(name, "not_yours")    # one sentence for a name outside the caller's scope too
		except frappe.DoesNotExistError:
			_undo_row()
			frappe.clear_messages()
			left_out(name, "not_yours")
		except frappe.ValidationError as e:
			_undo_row()
			# from the gates: already decided. from decide(): the server's own plain sentence.
			if frappe.db.get_value(REQUEST, name, "docstatus") != 0 or frappe.db.get_value(
					REQUEST, name, "alvoraa_review_status") in ("Approved", "Declined", "Withdrawn"):
				frappe.clear_messages()
				left_out(name, "decided")
			else:
				left_out(name, "other", _refusal_of(e))
		except Exception:
			_undo_row()
			frappe.clear_messages()
			left_out(name, "other")
	approved = sum(1 for r in results if r["ok"])
	frappe.logger("alvoraa").info(
		"proof bulk approve: role=%s asked=%d approved=%d left_out=%d reasons=%s" % (
			"HR" if {"HR Manager", "HR User", "System Manager"} & set(frappe.get_roles()) else "manager",
			len(clean), approved, len(clean) - approved, reasons))
	return {"results": results, "approved": approved, "left_out": len(clean) - approved}
