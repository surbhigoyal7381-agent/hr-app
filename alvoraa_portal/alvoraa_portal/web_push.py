"""Slice 201: a phone notification for everything that reaches the bell (Chrome push, no body).

The push carries NOTHING. The phone's worker shows one fixed line, "You have something new", so no name,
pay, reason or kind ever leaves the server. A tap opens the Notifications page.

How it runs (see the slice's impact analysis):
  * One scheduled check, every five minutes, on the `long` queue, never inside a web request. It reads the
    bell's own rows (the same `notices.bell_rows` the page uses) and counts waiting work as the person.
  * Quiet hours 7 am to 9 pm site time. Nothing is sent, counted or caught up at night.
  * At most one push per person per check, to each of that person's browsers.
  * The stop-all key and the per-company switch are read fresh, before every batch.
"""

import base64
import bisect
import functools
import hashlib
import ipaddress
import json
import logging
import time
from urllib.parse import urlparse

import frappe
import requests
from frappe import _
from frappe.utils import add_to_date, get_datetime, now_datetime

from alvoraa_portal.field_app_limits import SELF_KEY, _limited

# Site config keys (site_config.json or common_site_config.json). Read with `get_site_config()`, which re-reads
# the files, because `frappe.conf` is fixed when a job starts and could not see a stop-all set mid-run.
STOP_ALL = "web_push_stop_all"
PRIVATE_KEY = "web_push_private_key"
PUBLIC_KEY = "web_push_public_key"
CONTACT = "web_push_contact"
# The push services' host names, written by hand from the first real dev subscriptions (never typed from
# memory). Empty means "refuse every address": sending and subscribing are off until it is set.
HOSTS = "web_push_hosts"

JWT_SECONDS = 12 * 60 * 60     # the signed header lives 12 hours (RFC 8292 allows 24)
CONNECT_TIMEOUT, READ_TIMEOUT = 3, 5

# What the people-facing code gets back from `send`.
NOT_SENT = None                # stopped, or no key: nothing left the server
NO_ANSWER = 0                  # timeout or connection error


def _config():
	return frappe.config.get_site_config()


def _log():
	"""The check's logger, turned up to INFO so its one line is written (Frappe starts loggers at ERROR here)."""
	logger = frappe.logger("web_push", allow_site=True)
	if logger.getEffectiveLevel() > logging.INFO:
		logger.setLevel(logging.INFO)
	return logger


# ── the stop-all key and the signing key ─────────────────────────────────────

def stopped():
	"""True when stop-all is set. Anything that is not clearly "off" counts as on: a typo stops the channel."""
	return _config().get(STOP_ALL) not in (None, "", 0, False, "0")


def _b64e(raw):
	return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _b64d(text):
	return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def signing_key():
	"""(private key object, public key text, key id) or None when sending is not set up.

	The public text must be the one the private key makes, so a key pasted half-changed is "not set up", not a
	channel that fails for every phone. The key id is a few characters of a hash of the public text: stored on
	each subscription, it stops a row made under another environment's key being sent with this one."""
	from cryptography.hazmat.primitives import serialization
	from cryptography.hazmat.primitives.asymmetric import ec

	c = _config()
	private, public, contact = c.get(PRIVATE_KEY), c.get(PUBLIC_KEY), c.get(CONTACT)
	if not (private and public and contact):
		return None
	try:
		key = ec.derive_private_key(int.from_bytes(_b64d(private), "big"), ec.SECP256R1())
		point = key.public_key().public_bytes(serialization.Encoding.X962,
		                                       serialization.PublicFormat.UncompressedPoint)
	except (ValueError, TypeError):
		return None
	if _b64e(point) != public:
		return None
	return key, public, hashlib.sha256(public.encode()).hexdigest()[:8]


def public_key():
	"""The public half, for a browser to subscribe with. None while sending is not set up."""
	ready = signing_key()
	return ready[1] if ready else None


# ── the one place a push leaves the server ───────────────────────────────────

def _hosts():
	"""The allow-list when it is a real, non-empty list; otherwise None, which means "not set up". A value typed as
	a plain string (`bench set-config` without -p) is not a list: read letter by letter it would match nothing."""
	hosts = _config().get(HOSTS)
	return hosts if isinstance(hosts, (list, tuple)) and hosts else None


def address_ok(endpoint):
	"""An address is acceptable only if it is https, a name (not an IP), no port, no user and password, not
	long, and on the allow-list. Used when a browser subscribes and again at every send."""
	if not isinstance(endpoint, str) or len(endpoint) > 1000:
		return False
	try:
		parts = urlparse(endpoint)
		host, port = parts.hostname, parts.port    # a port such as 99999 or "abc" raises; ":0" is a port too
	except ValueError:
		return False
	if parts.scheme != "https" or not host or port is not None or parts.username or parts.password:
		return False
	try:
		ipaddress.ip_address(host)
		return False
	except ValueError:
		pass
	allowed = _hosts() or []
	return any(host == h or host.endswith("." + h) for h in allowed)


def _post(url, headers):
	"""The single outgoing request. No body, no redirects, short timeouts. Tests replace this one function and
	read what it was given; nothing else in the app makes a push request."""
	return requests.post(url, headers=headers, data=b"", timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
	                     allow_redirects=False).status_code


def send(endpoint, ttl_seconds):
	"""Send ONE push with no body. Returns the HTTP status, NO_ANSWER (0) for a timeout or connection error,
	or NOT_SENT (None) when nothing left the server (stop-all is on, no key, or the address is not acceptable).

	Stop-all and the key are read here, at the last step, so no caller can forget them."""
	import jwt

	if stopped():
		return NOT_SENT
	ready = signing_key()
	if not ready or not address_ok(endpoint):
		return NOT_SENT
	key, public, _key_id = ready
	parts = urlparse(endpoint)
	token = jwt.encode({"aud": "%s://%s" % (parts.scheme, parts.netloc),
	                    "exp": int(time.time()) + JWT_SECONDS,
	                    "sub": _config().get(CONTACT)}, key, algorithm="ES256")
	headers = {"Authorization": "vapid t=%s, k=%s" % (token, public),
	           "TTL": str(max(int(ttl_seconds), 0)),
	           "Content-Length": "0"}
	try:
		return _post(endpoint, headers)
	except requests.RequestException:
		return NO_ANSWER


# ── who may be pushed, and the store ─────────────────────────────────────────

SUB = "Alvoraa Push Subscription"
COMPANY = "Company"
SWITCH = "alvoraa_web_push_on"
MAX_BROWSERS = 5
QUIET = "alvoraa_web_push_quiet"    # a per-login default: set when the person pressed Not now or turned it off


def _signed_in():
	if frappe.session.user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	return frappe.session.user


def _name(endpoint):
	"""One address, one row, whoever holds it: the row's name is a hash of the address."""
	return hashlib.sha256(endpoint.encode()).hexdigest()


def switched_on_companies():
	"""Read from the table every time, never from a cached Company document, so a switch turned off is off
	at the next check (AC-9)."""
	return set(frappe.get_all(COMPANY, filters={SWITCH: 1}, pluck="name"))


def eligible(users, companies=None):
	"""{login: user_type} of those in `users` who may be pushed: login enabled, at least one Active Employee
	record, and EVERY Active Employee record of the login in a switched-on company. Anything unclear is
	"not eligible". Two statements whatever the number of people."""
	on = switched_on_companies() if companies is None else companies
	users = list(users)
	if not users or not on:
		return {}
	accounts = {a.name: a.user_type for a in frappe.get_all(
		"User", filters={"name": ["in", users], "enabled": 1}, fields=["name", "user_type"])}
	if not accounts:
		return {}
	seen = {}
	for e in frappe.get_all("Employee", filters={"user_id": ["in", list(accounts)], "status": "Active"},
	                        fields=["user_id", "company"]):
		seen.setdefault(e.user_id, set()).add(e.company)
	return {u: accounts[u] for u, companies_of in seen.items() if companies_of <= on}


# The one cached value: "is anyone subscribed on a switched-on company?" It only decides whether the check
# runs at all. It is deleted on subscribe, unsubscribe, sign-out and a switch change; a flush costs one query
# and sends nothing.
_FLAG = "alvoraa_web_push_any"


def forget_flag():
	frappe.cache.delete_value(_FLAG)


def anyone_opted_in():
	"""One cheap yes/no with no personal data, kept 10 minutes."""
	known = frappe.cache.get_value(_FLAG)
	if known is None:
		known = 1 if (switched_on_companies() and frappe.db.exists(SUB, {"user": ["is", "set"]})) else 0
		frappe.cache.set_value(_FLAG, known, expires_in_sec=600)
	return bool(known)


def _refuse_subscribe():
	frappe.throw(_("Could not turn on. Nothing changed."), frappe.PermissionError)


def _no_trace(fn):
	"""A server error inside a browser-facing endpoint must not reach Frappe's own error record: that keeps the
	request data and the local variables, which here are the push address and the login (SEC-14). Anything that is
	not Frappe's own refusal is withheld (the error name only) and the person gets the usual sentence."""
	@functools.wraps(fn)
	def wrapper(*args, **kwargs):
		try:
			return fn(*args, **kwargs)
		except (frappe.PermissionError, frappe.ValidationError):
			raise
		except Exception as e:
			# Frappe's error row also keeps the request's form data (the address is called "endpoint", which its own
			# hide-list for words like "token" and "key" does not cover), so take it out before the row is made.
			frappe.form_dict.pop("endpoint", None)
			_withhold("web_push: an endpoint failed", e)
			_refuse_subscribe()
	return wrapper


def _delete_rows(filters):
	"""Hard delete: no Deleted Document copy of an address."""
	frappe.db.delete(SUB, filters)
	forget_flag()


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=120)
@_no_trace
def state(endpoint=None, quiet=None):
	"""What the strip needs to draw itself. Everything is about the caller; the body never names a person.

	`quiet` is the caller's "Not now" (1 sets it, 0 clears it). It is kept on the server, under the caller's own
	login, so nothing about it is written in the browser (the Notifications page writes nothing to client storage).

	`mine` is true only for an address the caller holds. An address held by somebody else is removed here
	(a second person signed in on a browser that still holds the first person's, AC-80) and the answer is the
	same as for an address nobody holds. The public key goes only to a person who may turn this on."""
	user = _signed_in()
	if quiet is not None:
		frappe.defaults.set_user_default(QUIET, "1" if str(quiet) in ("1", "true") else None, user)
	ok = bool(eligible([user])) and signing_key() is not None
	mine = False
	if isinstance(endpoint, str) and endpoint:
		name = _name(endpoint)
		owner = frappe.db.get_value(SUB, name, "user")
		if owner == user:
			mine = True
		elif owner:
			_delete_rows({"name": name})
	return {
		"on": ok,
		"mine": mine,
		"name": (frappe.db.get_value("User", user, "first_name") or "") if mine else None,
		"key": public_key() if ok else None,
		"quiet": bool(frappe.defaults.get_user_default(QUIET, user)),
	}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
@_no_trace
def subscribe(endpoint):
	"""Store the caller's browser address. The login is always the session's: nothing in the body picks it."""
	user = _signed_in()
	ready = signing_key()
	if not (ready and eligible([user]) and address_ok(endpoint)):
		_refuse_subscribe()
	name = _name(endpoint)
	owner = frappe.db.get_value(SUB, name, "user")
	if owner == user:
		return {"ok": 1}
	if owner:
		# Somebody else held this browser; it is the caller's now (AC-16).
		_delete_rows({"name": name})
	# A new browser starts from what the person's other browsers know, so a second phone pushes nothing old.
	inherit = frappe.get_all(SUB, filters={"user": user, "last_pushed": ["is", "set"]},
	                         fields=["last_pushed", "work_counts"], limit_page_length=1)
	row = frappe.get_doc({"doctype": SUB, "name": name, "user": user, "endpoint": endpoint,
	                      "key_id": ready[2],
	                      "last_pushed": inherit[0].last_pushed if inherit else None,
	                      "work_counts": inherit[0].work_counts if inherit else None})
	row.set_user_and_timestamp()
	row.db_insert()
	# At most five browsers: the oldest go.
	mine = frappe.get_all(SUB, filters={"user": user}, order_by="creation asc, name asc", pluck="name")
	if len(mine) > MAX_BROWSERS:
		_delete_rows({"name": ["in", mine[:len(mine) - MAX_BROWSERS]]})
	forget_flag()
	return {"ok": 1}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=10)
@_no_trace
def unsubscribe(endpoint=None):
	"""Remove the caller's row for this address. The answer is the same whether it existed or not."""
	user = _signed_in()
	if isinstance(endpoint, str) and endpoint:
		_delete_rows({"name": _name(endpoint), "user": user})
	return {"ok": 1}


# ── the Company switch and "last good send" ──────────────────────────────────

LAST_GOOD = "alvoraa_web_push_last_good"
LAST_GOOD_LEVEL = 1    # permlevel: only a role given level-1 read on Company sees it (System Manager)

FIELDS = {
	COMPANY: [
		{"fieldname": "alvoraa_web_push_section", "fieldtype": "Section Break", "label": "Phone Notifications",
		 "insert_after": "default_holiday_list", "collapsible": 1},
		{"fieldname": SWITCH, "fieldtype": "Check", "default": "0", "label": "Phone Notifications On",
		 "insert_after": "alvoraa_web_push_section",
		 "description": "Lets people in this company choose to get a notification on their phone."},
		# Written by the server only, with a direct update (no save, no guard). At permlevel 1 so HR's reads of
		# the company do not carry it (decision d): the same method as the held-day proof fields (slice 185).
		{"fieldname": LAST_GOOD, "fieldtype": "Datetime", "label": "Last Good Phone Notification", "read_only": 1,
		 "no_copy": 1, "permlevel": LAST_GOOD_LEVEL, "insert_after": SWITCH},
	],
}


def after_migrate():
	"""The two Company fields, and level-1 read on them for System Manager. Wired to after_migrate AND
	after_install: a site built with `install-app` never runs a migrate (the same reason
	`goal_checkins.after_migrate` is listed twice). Safe to run twice."""
	if not frappe.db.exists("DocType", COMPANY):
		return False
	from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
	from frappe.permissions import add_permission

	create_custom_fields(FIELDS)
	# `add_permission` copies the standard rows into Custom DocPerm first when none exist; a bare insert of one
	# row would make it the only row and lock everybody else out.
	if not frappe.db.exists("Custom DocPerm", {"parent": COMPANY, "role": "System Manager",
	                                           "permlevel": LAST_GOOD_LEVEL, "if_owner": 0}):
		add_permission(COMPANY, "System Manager", LAST_GOOD_LEVEL)
	return True


def guard_company_settings(doc, method=None):
	"""Company validate. Only an HR Manager of THIS company, a System Manager or Administrator changes the
	switch, on every door (Desk, REST, import). Same rule as the held-day settings, by the same helper."""
	before = doc.get_doc_before_save()
	old = bool(before.get(SWITCH)) if before else False
	new = bool(doc.get(SWITCH))
	if old == new:
		return
	from hrms.alvoraa_hr_core import access

	from alvoraa_portal.held_day import _may_change_settings

	if not _may_change_settings(doc.name):
		access.refuse(_("Only an HR Manager of this company or a System Manager can change phone notifications."),
		              "SEC-6", "Company save", COMPANY, doc.name)
	forget_flag()


def _is_system_manager():
	return frappe.session.user == "Administrator" or "System Manager" in frappe.get_roles()


def _people_count(company):
	"""Distinct people (not browsers) with a row, who are Active in this company. None under 5: too few for a
	fair picture, and the number is never returned (PRIV-4)."""
	users = frappe.get_all(SUB, pluck="user", distinct=True)
	if not users:
		return None
	n = len(set(frappe.get_all("Employee", filters={"user_id": ["in", users], "status": "Active",
	                                                "company": company}, pluck="user_id")))
	return n if n >= 5 else None


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=120)
def hr_card():
	"""The Org Settings card: only the companies the caller may change the switch for, and nothing else about
	people. An HR User or an employee gets an empty list, so the page draws nothing."""
	_signed_in()
	from hrms.alvoraa_hr_core.access import permitted_companies

	from alvoraa_portal.held_day import _may_change_settings

	companies = [c for c in permitted_companies() if _may_change_settings(c)]
	if not companies:
		return {"stopped": False, "companies": []}
	rows = {r.name: r for r in frappe.get_all(COMPANY, filters={"name": ["in", companies]},
	                                          fields=["name", SWITCH, LAST_GOOD], order_by="name asc")}
	see_time = _is_system_manager()
	out = []
	for name in sorted(rows):
		row = {"company": name, "on": 1 if rows[name].get(SWITCH) else 0, "can_edit": 1,
		       "count": _people_count(name)}
		if see_time:
			row["last_good"] = str(rows[name].get(LAST_GOOD)) if rows[name].get(LAST_GOOD) else None
		out.append(row)
	return {"stopped": stopped(), "companies": out}


@frappe.whitelist(methods=["POST"])
@_limited(SELF_KEY, "user", limit=30)
def hr_save(company, on):
	"""The card's Save. The Company validate hook above is the rule; this only turns the tick into one save."""
	from hrms.alvoraa_hr_core.access import permitted_companies, refuse

	_signed_in()
	if company not in permitted_companies():
		refuse(_("That company is outside the companies you look after."), "SEC-4",
		       "web_push.hr_save", COMPANY, company)
	doc = frappe.get_doc(COMPANY, company)
	doc.set(SWITCH, 1 if str(on).lower() in ("1", "true") else 0)
	doc.save()
	return {"ok": 1}


# ── counting waiting work as the person (SEC-19) ─────────────────────────────

def count_as(person):
	"""{part: how many} of the work waiting for `person`, counted with THEIR rights.

	`inbox_api.parts(user)` names the person in its filters, but its counters ask Frappe what the SESSION may
	read, so the session is switched to the person for this one call and put back in a `finally`. Nothing else
	runs switched: no write, no log line, no queue call. Never for Administrator or Guest. `my_requests`
	(the person's own open requests) is left out (decision c)."""
	if person in ("Administrator", "Guest"):
		return {}
	from alvoraa_portal import inbox_api

	original = frappe.session.user
	frappe.set_user(person)
	try:
		built, _hr_scope = inbox_api.parts()
		return {p.key: p.count() for p in built if p.key != "my_requests"}
	finally:
		frappe.set_user(original)


# ── the check ────────────────────────────────────────────────────────────────

OPEN_HOUR, CLOSE_HOUR = 7, 21    # a push is possible from 07:00:00 to 20:59:59 site time
LOOK_BACK_MINUTES = 10           # a row older than this is never pushed (no catch-up, no flush surprise)
STORED_CAP = 30                  # rows read per person per check
CHUNK = 200                      # people per chunk; state is saved after each chunk
BATCH = 50                       # sends between two looks at the stop-all key and the clock
RUN_SECONDS = 240                # the job's own hard stop (its timeout is 300)
MAX_TTL = 2 * 60 * 60
RETRY_WAIT = 2                   # seconds before the one retry of a timeout or a 5xx
BREAKER = 10                     # this many attempts with no success ends the run
LAST_GOOD_EVERY = 30             # minutes between two writes of a company's "last good send"
GAP_MINUTES = 15                 # no check for this long (a night, a stop, a flushed cache): start the work figures again
ERROR_STOP = 20                  # Error Log rows made since the run began; above this the run stops counting work
ERROR_LOOK = 20                  # look for those rows after every this many people
ERROR_TITLES = [                 # the rows this check can make: its own, and the two inbox parts it counts through
	"web_push: a check failed", "web_push: counting waiting work failed", "web_push: one person skipped",
	"Loan reminders could not be read for Home", "New joiners could not be read for Home"]
LAST_CHECK = "alvoraa_web_push_last_check"
RESUME = "alvoraa_web_push_resume"    # the login a stopped run had reached; the next run starts there


def daytime(moment):
	"""07:00:00 inclusive to 21:00:00 exclusive, site time."""
	return OPEN_HOUR <= moment.hour < CLOSE_HOUR


def ttl_for(now):
	"""At most 2 hours, and never past 21:00, so a phone that comes online next morning is not told about last
	night (AC-55)."""
	closes = get_datetime(now).replace(hour=CLOSE_HOUR, minute=0, second=0, microsecond=0)
	return max(0, min(MAX_TTL, int((closes - get_datetime(now)).total_seconds())))


def enqueue_check():
	"""The cron entry (every five minutes). Only queues one job. The first question is "is anyone opted in?",
	so a site with nobody opted in costs no query once the flag is warm and writes no log line (OPS-78)."""
	if not anyone_opted_in():
		return
	if stopped() or signing_key() is None:
		_log().info("web_push check skipped: stopped or not set up")
		return
	frappe.enqueue("alvoraa_portal.web_push.run_check", queue="long", timeout=300,
				job_id="web-push-check", deduplicate=True)


def run_check():
	"""One check, as a background job. Counts only in the log: no address, login, text, kind or per-kind count.

	An unexpected error never leaves this function. Frappe would otherwise write the traceback WITH its local
	variables (push address, login, signed header, notice subjects) to the Error Log (SEC-14, AC-50)."""
	started = time.monotonic()
	total = {"people": 0, "pushed": 0, "sent": 0, "gone": 0, "failed": 0, "rejected": 0, "skipped_key": 0,
			"attempts": 0, "halt": "", "error_rows_from": frappe.utils.now()}
	try:
		_run(started, total)
	except Exception as e:
		total["halt"] = "error"
		_withhold("web_push: a check failed", e)
		try:
			frappe.db.commit()    # what was finished stays finished, so the next check does not push it again
		except Exception:
			pass
	finally:
		if total["people"] or total["halt"]:
			_log().info("web_push check people=%(people)d pushed=%(pushed)d sent=%(sent)d gone=%(gone)d "
						"failed=%(failed)d rejected=%(rejected)d skipped_key=%(skipped_key)d halt=%(halt)s "
						"seconds=%(seconds).1f" % dict(total, seconds=time.monotonic() - started))
	return total


def _withhold(title, error):
	"""One Error Log row that names the kind of error and nothing else. The default row holds the traceback with
	every local variable, and in this file those are push addresses and logins."""
	frappe.log_error(title=title, message="%s. Details withheld: they would hold personal data. "
	                 "Find the cause with the error name and the time." % type(error).__name__)


def _halted(started, total):
	"""Re-read stop-all and the clock; True (and why) when the run must end."""
	if stopped() or signing_key() is None:
		total["halt"] = "stopped"
	elif not daytime(now_datetime()):
		total["halt"] = "night"
	elif time.monotonic() - started > RUN_SECONDS:
		total["halt"] = "out_of_time"
	return bool(total["halt"])


def _run(started, total):
	companies = switched_on_companies()
	if not companies or _halted(started, total):
		return
	# A check after a gap (a night, a stop, a flushed cache) starts the work figures again and pushes nothing for
	# them: work that came in while nobody was looking is not news at 07:05 (AC-56, AC-151, AC-158). Rows are
	# kept out by their own time, so they need nothing here.
	now = now_datetime()
	last = frappe.cache.get_value(LAST_CHECK)
	total["rebase"] = not last or not 0 <= (now - get_datetime(last)).total_seconds() <= GAP_MINUTES * 60
	frappe.cache.set_value(LAST_CHECK, str(now))
	people = sorted(frappe.get_all(SUB, pluck="user", distinct=True))
	# A run that was stopped (out of time, a slow push service) starts the next run where it stopped, so the same
	# logins at the end of the list are not starved run after run (OPS-25).
	start = frappe.cache.get_value(RESUME)
	if start:
		k = bisect.bisect_left(people, start)
		people = people[k:] + people[:k]
	# `total` is a local of `run_check`, so it holds positions, never logins: Frappe's error record keeps locals.
	for i in range(0, len(people), CHUNK):
		total["base"] = total["next"] = i
		if _halted(started, total):
			break
		_chunk(people[i:i + CHUNK], companies, started, total)
		frappe.db.commit()    # state is saved per chunk, never while switched to a person: a kill repeats at most one chunk
		if total["halt"]:
			break
	if total["halt"] and total.get("next") is not None:
		frappe.cache.set_value(RESUME, people[total["next"]], expires_in_sec=24 * 60 * 60)
	elif not total["halt"]:
		frappe.cache.delete_value(RESUME)


def _watch_errors(total):
	"""OPS-69: a broken part writes an Error Log row for each person. Past a few rows made by this check, stop
	counting work for this run. Only this check's own titles are counted, so another job's errors cannot switch
	it off."""
	if not total.get("no_counts") and frappe.db.count(
			"Error Log", {"creation": [">=", total["error_rows_from"]], "method": ["in", ERROR_TITLES]}) > ERROR_STOP:
		total["no_counts"] = True
		_log().warning("web_push stopped counting waiting work for this run: more than %d error rows", ERROR_STOP)


def _chunk(chunk, companies, started, total):
	now = now_datetime()
	kind_of = eligible(chunk, companies)
	_drop_unqualified([u for u in chunk if u not in kind_of])
	if not kind_of:
		return
	key_id = signing_key()[2]
	browsers = {}
	for r in frappe.get_all(SUB, filters={"user": ["in", list(kind_of)]},
							fields=["name", "user", "endpoint", "key_id", "last_pushed", "work_counts"],
							order_by="creation asc, name asc"):
		browsers.setdefault(r.user, []).append(r)
	recent = {}
	for r in frappe.get_all("Notification Log",
							filters={"for_user": ["in", list(kind_of)], "read": 0,
									"creation": [">=", add_to_date(now, minutes=-LOOK_BACK_MINUTES)]},
							fields=["name", "for_user", "subject", "link", "creation", "read", "document_type",
									"document_name", "type", "description"],
							order_by="creation asc", limit_page_length=len(kind_of) * STORED_CAP):
		recent.setdefault(r.for_user, []).append(r)
	reached = []
	since_look = 0       # browsers sent to since the last look at stop-all and the clock
	for place, person in enumerate(chunk):    # in the chunk's own order, so a resumed run keeps its place
		if person not in kind_of:
			continue
		total["next"] = total["base"] + place
		rows = [r for r in browsers.get(person, []) if r.key_id == key_id]
		old = [r.name for r in browsers.get(person, []) if r.key_id != key_id]
		if old:
			# Made under another key (a rotation, or a copy of another site): it can never be sent to, so it goes.
			total["skipped_key"] += len(old)
			_delete_rows({"name": ["in", old]})
		if not rows:
			continue
		total["people"] += 1
		if total["people"] % ERROR_LOOK == 0:
			_watch_errors(total)
		try:
			decision = _decide(person, kind_of[person] != "Website User", rows, recent.get(person, []), now,
								total)
		except Exception as e:
			# One person's own data must not stop the run for everybody after them (OPS-25). The error kind only:
			# no login, address or subject goes into the record.
			_withhold("web_push: one person skipped", e)
			continue
		ok = False
		if decision["push"]:
			if since_look >= BATCH:
				since_look = 0
				if _halted(started, total):
					return
			total["pushed"] += 1
			ok = _deliver(rows, total)
			since_look += len(rows)
			if ok:
				reached.append(person)
		if total["halt"] and not ok:
			break    # nothing reached this person: their state stays as it was, so the next check tries again
		_save(person, rows, decision)    # saved BEFORE the stop, so a person with two browsers is not pushed twice
		if decision["push"]:
			frappe.db.commit()    # a push just left: its state is saved now, so a kill repeats at most this one person
		if total["halt"]:
			break
	_note_last_good(reached, now)


def _drop_unqualified(people):
	"""People in this chunk who are not eligible: delete the rows of those whose login is off or deleted, or who
	have no Active Employee record any more (a leaver saved by a direct write, a record deleted or moved to
	another login). Rows of people who still have an Active record in a company whose switch is merely OFF are
	kept: the HR card promises they come back when it is switched on (PRIV-7)."""
	if not people:
		return
	enabled = frappe.get_all("User", filters={"name": ["in", people], "enabled": 1}, pluck="name")
	active = set(frappe.get_all("Employee", filters={"user_id": ["in", enabled], "status": "Active"},
	                            pluck="user_id")) if enabled else set()
	gone = [u for u in people if u not in active]
	if gone:
		_delete_rows({"user": ["in", gone]})


def _decide(person, office, rows, recent, now, total):
	"""What this check learned about one person: whether to push, and the state to store afterwards."""
	stored_last = next((r.last_pushed for r in rows if r.last_pushed), None)
	stored_counts = next((r.work_counts for r in rows if r.work_counts), None)
	out = {"push": False, "last": stored_last, "counts": stored_counts}
	counting = not total.get("no_counts")
	if stored_last is None:
		# A new subscriber (or an empty state after a restore): start from now and push nothing old (AC-109).
		out["last"] = now
		out["counts"] = _counts_text(person) if counting else None
		return out
	fresh = [r for r in recent if r.creation > stored_last and daytime(r.creation)]
	if fresh:
		out["last"] = max(r.creation for r in fresh)
		out["push"] = bool(_pushable(person, office, fresh))
	now_counts = _try_counts(person) if counting else None
	if now_counts is not None:
		before = _loads(stored_counts)
		if not total.get("rebase"):
			out["push"] = out["push"] or any(n > before[k] for k, n in now_counts.items() if k in before)
		out["counts"] = json.dumps(now_counts, sort_keys=True)
	return out


def _pushable(person, office, fresh):
	"""The rows that count for a push. A login that can open the office screens has the Desk bell, which lists
	every row made for it (a Notification Log is readable by its own `for_user` and nobody else), so every fresh row
	counts, notice kinds and Frappe assignment, share and mention rows alike (AC-152, SEC-18). A portal-only login
	has only the portal page, so only the rows its own filter shows."""
	if office:
		return fresh
	from alvoraa_portal import notices

	ours = [r for r in fresh if r.document_type in notices.NOTICE_DOCTYPES]
	return notices.bell_rows(person, ours, [])[0] if ours else []


def _try_counts(person):
	"""The person's work counts, or None when counting failed (one broken part must not stop the others)."""
	try:
		return count_as(person)
	except Exception as e:
		_log().warning("web_push could not count work for one person; see the Error Log for the part")
		_withhold("web_push: counting waiting work failed", e)
		return None


def _counts_text(person):
	counts = _try_counts(person)
	return json.dumps(counts, sort_keys=True) if counts is not None else None


def _loads(text):
	try:
		data = json.loads(text) if text else {}
	except ValueError:
		return {}
	return data if isinstance(data, dict) else {}


def _save(person, rows, decision):
	"""Write the person's state, once for all their browsers, and only when it changed."""
	if decision["last"] == rows[0].last_pushed and decision["counts"] == rows[0].work_counts \
			and all(r.last_pushed == rows[0].last_pushed and r.work_counts == rows[0].work_counts for r in rows):
		return
	frappe.db.set_value(SUB, {"user": person}, {"last_pushed": decision["last"], "work_counts": decision["counts"]},
						update_modified=False)


def _deliver(rows, total):
	"""One push to each of the person's browsers. True when at least one was accepted."""
	reached = False
	for r in rows:
		if not address_ok(r.endpoint):
			# Not on the list (a host taken off it since): this one row goes, the others carry on (AC-40). An
			# empty list is "not set up", not "every address is bad": nothing is deleted and the run stops.
			if not _hosts():
				total["halt"] = total["halt"] or "stopped"
				return reached
			total["gone"] += 1
			_delete_rows({"name": r.name})
			continue
		status = _attempt(r.endpoint, total)
		if status is NOT_SENT:
			total["halt"] = total["halt"] or "stopped"
			return reached
		if 200 <= status < 300:
			total["sent"] += 1
			reached = True
		elif status in (404, 410):
			total["gone"] += 1
			_delete_rows({"name": r.name})
		elif status == 429:
			total["halt"] = "rate_limited"
			return reached
		elif status in (400, 401, 403):
			total["rejected"] += 1
		else:
			total["failed"] += 1
		if total["attempts"] >= BREAKER and not total["sent"]:
			total["halt"] = "failing"
			_log().warning("web_push stopped: %d attempts and none accepted", total["attempts"])
			return reached
	return reached


def _ttl_now(total):
	"""The time left until 21:00, read at the moment of the send (a slow push service can carry a batch past
	closing time). 0 ends the run: nothing is sent at night (PRIV-6)."""
	now = now_datetime()
	ttl = ttl_for(now)
	if ttl <= 0 or not daytime(now):
		total["halt"] = total["halt"] or "night"
		return 0
	return ttl


def _attempt(endpoint, total):
	"""One send, and one retry after a short wait for a timeout or a 5xx. The TTL is worked out again for each."""
	ttl = _ttl_now(total)
	if not ttl:
		return NOT_SENT
	total["attempts"] += 1
	status = send(endpoint, ttl)
	if status is not NOT_SENT and (status == NO_ANSWER or status >= 500):
		time.sleep(RETRY_WAIT)
		ttl = _ttl_now(total)
		if not ttl:
			return NOT_SENT
		total["attempts"] += 1
		status = send(endpoint, ttl)
	return status


def _note_last_good(people, now):
	"""The company's "last good send", at most once per 30 minutes per company, by a direct update (no save,
	no hook, and the Desk's "last modified" does not move)."""
	if not people:
		return
	for company in set(frappe.get_all("Employee", filters={"user_id": ["in", people], "status": "Active"},
									pluck="company")):
		last = frappe.db.get_value(COMPANY, company, LAST_GOOD)
		if not last or (now - get_datetime(last)).total_seconds() >= LAST_GOOD_EVERY * 60:
			frappe.db.set_value(COMPANY, company, LAST_GOOD, now, update_modified=False)


# ── a leaver or a disabled login loses its rows ──────────────────────────────

def drop_for_disabled_user(doc, method=None):
	"""User on_update: a login that is switched off keeps no push address. A failing delete never stops the save."""
	try:
		if not doc.enabled:
			_delete_rows({"user": doc.name})
			frappe.defaults.clear_user_default(QUIET, doc.name)
	except Exception:
		_log().warning("web_push could not remove the rows of a disabled login")


def drop_for_leaver(doc, method=None):
	"""Employee on_update: when the person's last Active record goes (Left and so on), their rows go. Two
	records, one still Active: the rows stay. A failing delete never stops the save."""
	try:
		if doc.user_id and doc.status != "Active" and not frappe.db.exists(
				"Employee", {"user_id": doc.user_id, "status": "Active", "name": ["!=", doc.name]}):
			_delete_rows({"user": doc.user_id})
			frappe.defaults.clear_user_default(QUIET, doc.user_id)
	except Exception:
		_log().warning("web_push could not remove the rows of a leaver")
