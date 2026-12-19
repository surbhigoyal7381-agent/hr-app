"""My HR inside the phone app, already signed in (slice 187).

The app proves the PHONE with a secret it keeps. The portal needs a website
SESSION. This module turns the first into the second, once per tap, and nothing
else:

  * `start_my_hr`  the phone sends its secret; if every gate passes it is handed a
                   60-second, single-use ticket. No session exists yet.
  * `open_my_hr`   the in-app browser opens a GET with the ticket. The ticket is
                   spent, the gates are asked again, and a Frappe session that ends
                   after 60 minutes is made. The answer is ALWAYS a 302.
  * `end_my_hr`    "Sign out of My HR": the phone's own bridge sessions are deleted.

Four things here exist because someone found them on paper before any code ran:

  * A GET is rolled back at the end of the request unless we commit. So every
    path of `open_my_hr` commits on purpose.
  * Frappe checks a session's end only on its cached read path. The check in
    `end_a_session_that_is_over` covers the database path too.
  * Switching a login off does not end its sessions in Frappe. `end_bridge_sessions`
    does, and is called from every event that must stop a phone.
  * The ticket fields are written with `frappe.db.set_value`, because the phone
    record has `track_changes` on and a `save()` would write a Version row per tap.

Nothing about the phone's screen lock is ever sent here (PRIV-7).
"""

import hmac
import json
import re
import secrets
import types
from datetime import UTC, datetime, timedelta

import frappe
from frappe import _
from frappe.utils import add_to_date, get_datetime, now_datetime

from alvoraa_portal import field_app_errors as errors
from alvoraa_portal import field_app_housekeeping as housekeeping
from alvoraa_portal import field_app_settings as settings
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_field_device.alvoraa_field_device import (
	NO_LIVE_SECRET,
)
from alvoraa_portal.field_app_errors import refuse, requires_field_app_plan
from alvoraa_portal.field_app_join import _employee, _phone_locked
from alvoraa_portal.field_app_limits import PHONE_KEY, _hash, _limited
from alvoraa_portal.field_checkin import (
	DEVICE,
	_code_places,
	_device_from_token,
	_private_request,
	_refuse_unless_app_phone_is_eligible,
	_refuse_unless_notice_is_current,
)

TICKET_SECONDS = 60
SESSION_MINUTES = 60
# The one key this slice adds inside Frappe's session data: the phone's record name.
TAG = "alvoraa_bridge_device"
HOME = "/hrms-employee?from=app"
SIGN_IN = "/login"
# secrets.token_urlsafe(32) is 43 URL-safe characters. Anything else is not ours.
_TICKET_SHAPE = re.compile(r"^[A-Za-z0-9_-]{43}$")


def _sign_in_in_portal():
	"""G7 to G13: one code, one sentence, byte for byte, whichever gate failed,
	so this endpoint cannot be used to ask whether somebody has a login or what
	it is set to (SEC-9)."""
	refuse("SIGN_IN_IN_PORTAL",
	       _("My HR could not sign you in on this phone. Ask HR to help you open My HR."))


def _gates(device):
	"""G3 to G13 for a phone record that is already in hand. Returns the login's name.

	Asked at the mint AND again at the redeem, so something that changed in
	between (a block, a leaver, a switch turned off) wins. Reuses the punch's own
	checks for G4 to G6 rather than copying them.
	"""
	if device.status != "Active":
		refuse("DEVICE_BLOCKED", _("This phone has been blocked. Please speak to HR."))
	emp = frappe.db.get_value("Employee", device.employee,
	                          ["name", "status", "designation", "user_id"], as_dict=True)
	if not emp or emp.status != "Active":
		refuse("EMPLOYEE_NOT_ACTIVE",
		       _("This employee record is no longer active. Please speak to HR."))
	_refuse_unless_app_phone_is_eligible(device, emp.designation)
	_refuse_unless_notice_is_current(device)

	if not settings.my_hr_is_on():
		_sign_in_in_portal()
	user = emp.user_id
	if not user or not frappe.db.get_value("User", user, "enabled"):
		_sign_in_in_portal()

	from frappe.auth import LoginManager
	from frappe.twofactor import should_run_2fa

	from alvoraa_portal import auth

	if auth._is_a_joiner(user) or not auth._has_chosen_own_password(user):
		_sign_in_in_portal()
	if should_run_2fa(user):
		_sign_in_in_portal()
	# Frappe's own "password is due for a reset" test reads only `self.user`.
	if LoginManager.force_user_to_reset_password(types.SimpleNamespace(user=user)):
		_sign_in_in_portal()
	return user


def _users_of(device_name):
	"""The logins a phone's bridge sessions could belong to: the login its
	employee record names, and the one that signed a password phone in."""
	row = frappe.db.get_value(DEVICE, device_name, ["employee", "activated_by"], as_dict=True)
	if not row:
		return []
	linked = frappe.db.get_value("Employee", row.employee, "user_id")
	return [u for u in (linked, row.activated_by) if u]


# ── the three endpoints ──────────────────────────────────────────────────────

@frappe.whitelist(allow_guest=True, methods=["POST"])
@_private_request("token")
@requires_field_app_plan
@_limited(PHONE_KEY, "token", limit=10)
def start_my_hr(token):
	"""Hand the phone a 60-second ticket, or refuse. Creates NO session.

	Fixed lock order (the employee, then the phone), and the phone is read again
	under the lock, so a block made a moment earlier wins. A second call
	overwrites the first ticket, so only the newest one works.
	"""
	errors.check_app_version()
	device = _device_from_token(token)
	_employee(device.employee, lock=True)
	_phone_locked(device.name)
	device = _device_from_token(token)
	_gates(device)

	ticket = secrets.token_urlsafe(32)
	frappe.db.set_value(DEVICE, device.name, {
		"bridge_ticket_hash": _hash(ticket),
		"bridge_ticket_expires": add_to_date(now_datetime(), seconds=TICKET_SECONDS),
	}, update_modified=False)
	frappe.db.commit()
	return {"ticket": ticket}


@frappe.whitelist(allow_guest=True, methods=["POST"])
@_private_request("token")
@requires_field_app_plan
@_limited(PHONE_KEY, "token", limit=10)
def end_my_hr(token):
	"""Sign out of My HR: this phone's own bridge sessions end, on the server.
	An icon session of the same person is not ours and is left alone. Safe to
	call twice."""
	errors.check_app_version()
	device = _device_from_token(token)
	end_bridge_sessions(_users_of(device.name), device.name)
	frappe.db.commit()
	return {}


@frappe.whitelist(allow_guest=True, methods=["GET"])
def open_my_hr(t=None):
	"""Redeem a ticket. ALWAYS answers 302: `/hrms-employee?from=app` on success,
	`/login` on anything else. Never a body, never the ticket in an address.

	Every path commits on purpose: a GET is rolled back at the end of the request
	otherwise, which would silently undo the spent ticket, the refusal's audit
	row and the "left alone" outcome.
	"""
	frappe.form_dict.pop("t", None)
	frappe.local.response_headers["Cache-Control"] = "no-store, private"
	outcome, where = "REFUSED", SIGN_IN
	try:
		outcome, where = _redeem(t)
	except Exception as exc:
		code = getattr(exc, "alvoraa_code", None)
		if code is None:
			frappe.db.rollback()
			# Our own bug: class and places in the code, never a value.
			outcome = "SERVER_ERROR"
			try:
				frappe.log_error(title="My HR: unexpected error", message=_code_places(exc))
			except Exception:
				pass
		else:
			outcome = code
		where = SIGN_IN
	try:
		frappe.db.commit()
	except Exception:
		pass
	housekeeping.record_outcome("open_my_hr", outcome, None)
	frappe.local.response["type"] = "redirect"
	frappe.local.response["location"] = where


def _redeem(ticket):
	"""The redeem, step by step. Returns (outcome, where to send the browser)."""
	if not isinstance(ticket, str) or not _TICKET_SHAPE.match(ticket):
		return "BAD_TICKET", SIGN_IN
	hashed = _hash(ticket)
	name = frappe.db.get_value(DEVICE, {"bridge_ticket_hash": hashed}, "name")
	if not name:
		return "NO_TICKET", SIGN_IN

	employee = frappe.db.get_value(DEVICE, name, "employee")
	_employee(employee, lock=True)
	_phone_locked(name)
	row = frappe.db.get_value(DEVICE, name, ["bridge_ticket_hash", "bridge_ticket_expires"],
	                          as_dict=True)
	if not row or not row.bridge_ticket_hash or not hmac.compare_digest(row.bridge_ticket_hash, hashed):
		return "NO_TICKET", SIGN_IN
	live = bool(row.bridge_ticket_expires) and get_datetime(row.bridge_ticket_expires) > now_datetime()
	# Spent whether it was in time or not: a ticket is never tried twice.
	frappe.db.set_value(DEVICE, name, {"bridge_ticket_hash": None, "bridge_ticket_expires": None},
	                    update_modified=False)
	frappe.db.commit()
	if not live:
		return "EXPIRED", SIGN_IN

	# Back under the locks, with the gates asked again on today's facts.
	_employee(employee, lock=True)
	_phone_locked(name)
	device = frappe.get_doc(DEVICE, name)
	try:
		user = _gates(device)
	except Exception as exc:
		if getattr(exc, "alvoraa_code", None) is None:
			raise
		# A refusal at a phone we know: keep one audit row of it (AC-50). The
		# rollback drops what the gates half-did; the row is written after it.
		frappe.db.rollback()
		_audit(frappe.db.get_value("Employee", employee, "user_id") or "Guest", device, _("refused"))
		raise

	if frappe.session.user == user:
		# The worker already has a portal session of their own (the Home Screen
		# icon, say). Leave it exactly as it is, and do not extend it.
		_audit(user, device, _("kept existing session"))
		return "kept_session", HOME

	end = (datetime.now(tz=UTC) + timedelta(minutes=SESSION_MINUTES)).isoformat()
	frappe.local.login_manager.login_as(user, session_end=end)
	try:
		# Session.start gives no hook before it inserts the row, so the tag goes in
		# straight after. If it cannot be written, no untagged session may survive.
		frappe.local.session_obj.data.data[TAG] = device.name
		frappe.local.session_obj.update(force=True)
	except Exception:
		_delete_sessions([frappe.local.session_obj.sid])
		frappe.db.commit()
		frappe.cache.hdel("session", frappe.local.session_obj.sid)
		raise
	_audit(user, device, _("signed in"))
	return "ok", HOME


def _audit(user, device, what):
	"""One Activity Log row: who, which phone, when, what happened. Frappe fills
	in the time and the address. No ticket, no secret, no place, and nothing about
	the phone's lock (SEC-12, PRIV-3, PRIV-7)."""
	from frappe.core.doctype.activity_log.activity_log import add_authentication_log

	add_authentication_log(_("Phone app My HR sign-in ({0}, {1})").format(what, device.name), user,
	                       operation="Login", status="Success")


# ── ending sessions ──────────────────────────────────────────────────────────

def _delete_sessions(sids):
	if not sids:
		return
	frappe.db.delete("Sessions", {"sid": ["in", list(sids)]})


def end_bridge_sessions(users, device=None):
	"""Delete the My HR sessions of these logins, in the CALLER's transaction.

	`device` limits it to one phone's sessions; without it every bridge session of
	these logins goes. A session of the worker's own (no tag) is never touched.

	Deliberately not Frappe's `delete_session`, which commits mid-save (so a save
	that fails afterwards could not take the kill back). The cached copy is dropped
	only AFTER the commit, so a rolled-back save leaves it alone and a request in
	flight cannot re-cache a row we deleted before we committed.

	The read is a locking read: a plain read inside a transaction that already
	started would see an older snapshot and miss a session made a moment ago.
	"""
	users = sorted({u for u in users if u})
	if not users:
		return 0
	Sessions = frappe.qb.DocType("Sessions")
	rows = (frappe.qb.from_(Sessions).select(Sessions.sid, Sessions.sessiondata)
	        .where(Sessions.user.isin(users)).for_update()).run(as_dict=True)
	sids = []
	for row in rows:
		try:
			tag = (json.loads(row.sessiondata or "{}") or {}).get(TAG)
		except ValueError:
			continue
		if tag and (device is None or tag == device):
			sids.append(row.sid)
	_delete_sessions(sids)
	for sid in sids:
		frappe.db.after_commit.add(lambda sid=sid: frappe.cache.hdel("session", sid))
	return len(sids)


def end_bridge_sessions_for_phone(device_doc):
	"""The phone record's own `on_update`: a phone that has just stopped (blocked,
	removed, replaced, signed out, left) takes its My HR sessions with it."""
	if device_doc.has_value_changed("status") and device_doc.status in NO_LIVE_SECRET:
		end_bridge_sessions(_users_of(device_doc.name), device_doc.name)


def end_a_session_that_is_over():
	"""Frappe `before_request` hook, FIRST in the list: the 60-minute end.

	Frappe checks `session_end` only when it reads the session from Redis. When
	Redis has lost the entry, the database read checks the site-wide window alone
	(`session_expiry`, about 7 days here), so a bridge session would live on. This
	checks it on every path, and also treats a session whose row has been deleted
	as over (a request in flight can write a killed session back into Redis).

	An ordinary session has no `session_end`, so it costs one dict lookup and
	nothing else. This runs on every request on every tenant: the branch that
	touches anything else is reached only by a session that carries an end. An
	unreadable end time ends that session (fail closed); any other error lets the
	request through, as the hooks beside it do.
	"""
	try:
		if frappe.session.user in (None, "Guest"):
			return
		session_end = (frappe.session.data or {}).get("session_end")
		if not session_end:
			return
		try:
			over = datetime.now(tz=UTC) > datetime.fromisoformat(session_end)
		except (TypeError, ValueError):
			over = True
		if not over:
			Sessions = frappe.qb.DocType("Sessions")
			over = not (frappe.qb.from_(Sessions).select(Sessions.sid)
			            .where(Sessions.sid == frappe.session.sid).limit(1)).run()
		if not over:
			return
		sid = frappe.session.sid
		frappe.db.delete("Sessions", {"sid": sid})
		frappe.cache.hdel("session", sid)
		frappe.db.commit()
		from frappe.auth import clear_cookies

		frappe.response["session_expired"] = 1
		clear_cookies()
		frappe.local.session_obj.data.data = frappe._dict({})
		frappe.local.session_obj.start_as_guest()
	except Exception:
		frappe.logger("alvoraa_portal.field_app").warning(
			"my hr: could not check whether a session is over")
