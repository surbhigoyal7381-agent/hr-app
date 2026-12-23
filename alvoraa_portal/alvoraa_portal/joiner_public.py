"""The joiner's side: four endpoints, all behind their own sign-in.

Slice 079. US-7 to US-10, US-13, US-21. It replaces slice 078's guest path.

## There is no `allow_guest` here any more, and that is the headline

078 made this the **first public write path in this product's history**. 079
removes it. Every endpoint below requires a session, and **the row is resolved
from `frappe.session.user`** through the submission's own `user` field.

The property that made the guest version safe survives the rewrite word for
word, and it is the only reason this module can be read quickly: **there is no
submission, row, name or id argument anywhere in this module**, so there is
nothing a caller can post that reaches a row other than their own. A static test
asserts it (079-SEC-4).

What that bought: the token, the URL fragment, the `Web Form` anchor, the
clear-text key in `Web Form Request`, and **two of the five
`ignore_permissions` bypasses this file used to need** - 079-SEC-7 asked for the
number to go down rather than sideways, because a ceiling that moves sideways
means the rewrite kept a Guest-shaped design behind a login. The three that
remain are one write of the caller's own row (`_keep`), one read of the files on
it, and one insert of a new one; each carries its own sentence saying why a
permission cannot do that job here.

## One answer for every ending

A joiner whose work is finished - sent and expired, cancelled, hired, turned
down - gets `_gone()`, **byte for byte the same wording whichever ending it
was**. A different answer for "turned down" would tell a candidate the outcome
of their application through a web page instead of from their employer.

**Pressing Send is not one of those endings** (decision 4a). It ends the form:
the typed answers become read-only, and the sign-in goes on working until its
date so somebody who finds their PAN card the next evening can still send it.

## Nothing is stored before the session is checked

OPS-29. And **no document bytes ever go into `localStorage`**: a joiner may be
on a borrowed phone, and an image in `localStorage` also blows the quota and
fails silently. Since 079 the typed answers are not in the browser either -
they are on the employer's own row, which is what makes "nothing was lost" true
on a different phone and what leaves a borrowed handset clean.

## Uploads are ours, because `upload_file` is token-blind and session-blind

`frappe/handler.py`'s `upload_file` is gated only by
`allow_guests_to_upload_files` plus `allowed_doctypes_for_guest_uploads`. So
**that switch stays OFF and the allow-list stays empty** (OPS-40) - and after
this slice there are zero guest endpoints that would ever need it.
"""

import base64
import binascii
import re

import frappe
import hrms.alvoraa_org_structure.people_fields as people_fields
import hrms.alvoraa_org_structure.settings as org_settings
from frappe import _
from frappe.utils import cint, cstr, now

from alvoraa_portal import joiner_invite
from alvoraa_portal.alvoraa_portal.doctype.alvoraa_joiner_submission.alvoraa_joiner_submission import (
	COLUMN_FOR_TICK,
)
from alvoraa_portal.field_app_errors import desk_request
from alvoraa_portal.field_app_limits import JOINER_KEY, _limited

DOCTYPE = "Alvoraa Joiner Submission"

ASKED_KEY = "alvoraa_joiner_fields"
REQUIRED_KEY = "alvoraa_joiner_required_fields"
REQUIRED_DOCS_KEY = "alvoraa_joiner_required_documents"
# The list of document types a JOINER is asked to upload. It is the joiner's
# own tick (ALV-353) and is NOT the staff one, `alvoraa_positions_document_types`,
# which decides whose existing documents are readable on the staff profile.
# Ticking a type here must not widen who can read current employees' files.
# The compulsory list is intersected with this one, so marking a type
# compulsory can never ADD one to the form.
TICKED_DOCS_KEY = "alvoraa_joiner_document_types"

# JPEG, PNG and PDF. Nothing else, and checked on MAGIC BYTES - not the
# extension, not the browser's content type. An `.exe` renamed `.pdf` is
# refused here.
MAGIC = {
	b"\xff\xd8\xff": ("jpg", "image"),
	b"\x89PNG\r\n\x1a\n": ("png", "image"),
	b"%PDF": ("pdf", "pdf"),
}

# Per file, and per joiner in total. The per-joiner byte ceiling is the one that
# matters: without it, nginx's 120 requests a minute per address allows about
# 3 GB a minute at the site's default file size.
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_FILE_B64 = int(MAX_FILE_BYTES * 4 / 3) + 128
# 12: the longest tick list a tenant has sent (ten identity and certificate
# documents) plus the photograph, with room for one more. It is capacity, not
# security: the per-joiner byte ceiling below is the one that bounds storage.
MAX_FILES_PER_JOINER = 12
MAX_BYTES_PER_JOINER = 20 * 1024 * 1024

# The joiner's own photograph travels under this one reserved name, through the
# same endpoint as the documents - the same session check, the same ceilings, the
# same magic bytes, the same private `File`.
#
# It cannot collide with a real type: an `Employee Document Type` is named by its
# own title, and `__photo__` is not a title anybody can type into Desk.
PHOTO_TYPE = "__photo__"


# ── one answer for every ending ─────────────────────────────────────────────

def _gone():
	"""The SAME answer for sent-and-expired, cancelled, hired and turned down.

	079-SEC-5. It names no person, no reason and no employer detail beyond the
	state, and the sign-in page says the same thing in its own words
	(`JOIN-ENDED`).
	"""
	frappe.throw(
		_("This sign-in has finished its job. Either you have already sent your "
		  "form, or your employer has closed it. Nothing is wrong, and nothing "
		  "you sent is lost. What to do: if you still need to send something, "
		  "ring the person who sent you the message."),
		frappe.PermissionError)


def _mine():
	"""The signed-in joiner's one row, or a refusal that tells you nothing.

	**Every endpoint starts here, and there is no other way in.** No argument
	reaches this function, so there is nothing a caller can post that selects a
	different row.
	"""
	user = frappe.session.user
	if not user or user == "Guest":
		frappe.throw(_("Please sign in."), frappe.PermissionError)
	if not joiner_invite.form_is_on():
		# Off at this tenant: the same answer as an ended sign-in, because
		# whether a feature is switched on is nobody else's business either.
		_gone()

	name = frappe.db.get_value(DOCTYPE, {"user": user}, "name")
	if not name:
		_gone()

	doc = frappe.get_doc(DOCTYPE, name)
	if doc.status not in ("Invited", "Submitted"):
		# Cancelled, Expired, already an employee: one answer.
		_gone()
	if doc.erased_on:
		_gone()
	if doc.expires_on and cstr(doc.expires_on) < now():
		# The daily job closes the account on its date; this covers the hours in
		# between, and a session captured before it ran.
		_gone()
	return doc


# ── what the page asks for, and what it cannot be sent without ─────────────

# Gender and date of birth, asked of every joiner and compulsory (slice 189, her Q1).
ALWAYS_ASKED = ("gender", "date_of_birth")


def the_genders():
	"""The names on the site's Gender list, for the form's select. `get_all` because a joiner
	holds no read right on anything (see `_document_types`)."""
	return frappe.get_all("Gender", pluck="name", order_by="name", limit_page_length=20)


def _asked_and_required():
	"""The ticked details and which of them are compulsory.

	HR ticks `Employee`'s own column names - the SAME SIX an employee may
	correct about themselves - and this doctype's columns were named differently
	in 078, so `COLUMN_FOR_TICK` maps them. Both lists are intersected with the
	allow-list at this end as well as at the setter, so a name written straight
	into `DefaultValue` by any other route produces nothing.

	`full_name` is always asked and is never compulsory: it is HR's own entry at
	invite, pre-filled here, correctable by the joiner (AC-104).
	"""
	asked, required = people_fields.asked_and_required(ASKED_KEY, REQUIRED_KEY)
	return asked, set(required)


def _fields_for_the_page(doc):
	asked, required = _asked_and_required()
	out = [{
		"name": "full_name",
		"value": cstr(doc.full_name or ""),
		# Never required by a tick. Said in the payload rather than only in a
		# comment, so the page cannot decide otherwise.
		"required": False,
	}]
	for tick in asked:
		column = COLUMN_FOR_TICK[tick]
		out.append({
			"name": tick,
			"value": cstr(doc.get(column) or ""),
			"required": tick in required,
		})
	# Slice 189 (her Q1): `Employee` cannot be saved without them, so the form asks every
	# joiner. They are not in `COLUMN_FOR_TICK`: that map is HR's list of ticks, and these
	# two are not a choice.
	for name in ALWAYS_ASKED:
		out.append({"name": name, "value": cstr(doc.get(name) or ""), "required": True})
	return out


def _document_types():
	"""The ticked types, by name, with which of them must be sent.

	Read from the joiner's own tick (`TICKED_DOCS_KEY`), so a type nobody chose
	for joiners is never asked for. The required list is intersected with it, so
	marking a type compulsory can never add a type to the form.
	"""
	must = {v.strip() for v in
	        cstr(frappe.db.get_default(REQUIRED_DOCS_KEY) or "").split(",")
	        if v.strip()}
	ticked = [v.strip() for v in
	          cstr(frappe.db.get_default(TICKED_DOCS_KEY) or "").split(",")
	          if v.strip()]
	out = []
	for name in ticked:
		# `frappe.db.get_value` by NAME, deliberately, and not
		# `employee_documents_read.ticked_types()` - which is the same setting
		# read through `frappe.get_all`. **A joiner holds read on
		# `Employee Document Type` nowhere**, by design: their role appears in no
		# permission row at all. So a `get_all` here would return an empty list
		# to the one caller that needs it, and the form would silently never ask
		# for a document. A `get_value` by primary key asks no permission and
		# needs no bypass, and a name whose type has since been deleted comes
		# back as `None` - which is the intersection, for free.
		row = frappe.db.get_value("Employee Document Type", name,
		                          ["name", "category", "description", "hr_only"], as_dict=True)
		# Slice 189: CV, offer letter and interview notes are HR's own. A tenant that
		# ticked one by hand still does not get it on the joiner's form - and a joiner's
		# upload under that name would REPLACE HR's file of the same stem.
		if row and not row.hr_only:
			out.append({"name": row.name, "category": row.category or "",
			            "description": row.description or "",
			            "required": row.name in must})
	return out


# Slice 189: HR attaches these to the row. They are HR's, not the joiner's: they never count toward the joiner's
# 12 files or their byte total, never make an empty send look like it carried a document, and are never
# listed on the joiner's own page. `joiner_joined` and `joiner_to_employee` ask for all of them.
HR_FILE_TYPES = ("Joiner CV", "Joiner offer letter", "Joiner interview documents")


def _all_files(submission):
	"""Every file on the row, HR's three included: names, sizes and where each is stored, never bytes.
	Server-side only: no endpoint returns these rows."""
	return frappe.get_all("File", filters={
		"attached_to_doctype": DOCTYPE, "attached_to_name": submission,
	}, fields=["name", "file_name", "file_size", "file_url", "creation"],
		limit_page_length=0,
		ignore_permissions=True)


def _my_files(submission):
	"""The files the JOINER sent: the count, the running byte total and the "2 of 4 documents sent" strip,
	in one read. HR's three files are left out (slice 189)."""
	return [f for f in _all_files(submission)
	        if not any(_is_the_file_for(f.file_name, submission, t) for t in HR_FILE_TYPES)]


# A stored name is `joiner-<row>-<type>.<ext>`. Frappe may put six lowercase hex
# characters straight after the type when a file of that name already exists
# (`file.py` `generate_file_name`, `utils.py` `get_file_name`: `token_hex`, no
# separator), so "the type, then nothing or exactly six hex characters, then the
# extension" is the whole of one type's names. Matching on `in` let "PAN" claim
# "PAN card".
TYPE_MAX = 40
_AFTER_THE_TYPE = r"(?:[0-9a-f]{6})?\.(?:jpg|png|pdf)"


def _is_the_file_for(file_name, submission, type_name):
	"""Is this stored name one of `type_name`'s on this row? Exact, never `in`."""
	if not type_name or len(type_name) > TYPE_MAX:
		return False
	return re.fullmatch(
		re.escape(f"joiner-{submission}-{type_name}") + _AFTER_THE_TYPE,
		file_name or "") is not None


def _is_the_photo(file_name, submission, asked):
	"""The photograph is stored under the reserved `__photo__`. A file saved as
	`...-photo.jpg` before this slice is read as a photograph only when no asked
	type is itself called "photo", so the two can never be confused."""
	if _is_the_file_for(file_name, submission, PHOTO_TYPE):
		return True
	if any(cstr(n).lower() == "photo" for n in asked):
		return False
	return _is_the_file_for(file_name, submission, "photo")


def _is_ambiguous(type_name, asked):
	"""A type that is another asked type plus six hex characters: a file for
	the shorter one, once Frappe adds its tail, would be named exactly like a
	file for this one. Fail closed - it cannot be sent through the form."""
	return any(a != type_name and type_name.startswith(a)
	           and re.fullmatch(r"[0-9a-f]{6}", type_name[len(a):])
	           for a in asked)


def _sent_types(submission, files, documents):
	"""Which document types already have a file on this row.

	Worked out from the stored file names, which are ours, so this needs no
	second field, no second query and no second trip to the server.

	**It is worked out here and not in the browser.** The page needs it to draw
	"Sent" against a document on a second visit rather than "nothing yet", and
	the server is the only side that knows how the file was named.
	"""
	asked = [d["name"] for d in documents]
	names = [f.file_name or "" for f in files]
	return sorted(d["name"] for d in documents
	              if not _is_ambiguous(d["name"], asked)
	              and any(_is_the_file_for(n, submission, d["name"]) for n in names))


# ── what the joiner is told before the first question (US-21) ──────────────

@frappe.whitelist(methods=["POST"])
@desk_request   # puts the 429 wait in the body, where the page reads it
@_limited(JOINER_KEY, "user", limit=40)
def open_invite():
	"""Everything the form draws, including the notice. **The notice comes first.**

	078-PRIV-8's shape, with counsel's ruling 6 on top: the words are the
	**employer's own**, every period in it is **the configured number**, and the
	page refuses to render without either. A notice carrying a number we invented
	is worse than no notice, because the joiner relies on it.
	"""
	doc = _mine()
	contact = joiner_invite.hr_contact()
	notice = cstr(frappe.db.get_default("alvoraa_joiner_notice_text") or "").strip()
	if not contact or not notice:
		# **The screen refuses to render without the employer's words and a real
		# contact.** A notice that tells somebody to get in touch, with nobody to
		# get in touch with, is the notice failing at the only thing it is for -
		# and words we wrote would not be the Fiduciary's notice at all.
		frappe.throw(
			_("This form is not ready yet. Please ring the person who sent you "
			  "the message."), frappe.ValidationError)

	files = _my_files(doc.name)
	documents = _document_types()
	promised = {v.strip() for v in cstr(doc.bring_on_day_one or "").split(",")
	            if v.strip()}
	sent = _sent_types(doc.name, files, documents)
	fields = _fields_for_the_page(doc)
	return {
		"fields": fields,
		"genders": the_genders(),
		"documents": documents,
		"promised": sorted(promised),
		"sent": sent,
		"submitted": bool(doc.submitted_at),
		"expires_on": str(doc.expires_on) if doc.expires_on else None,
		"contact": contact,
		"help_line": help_line(),
		"brand": _brand(),
		# The employer's own words, and the real numbers read now, so the screen
		# cannot drift from the setting. Named in plain words because "retention"
		# and "expiry" have already been read as the same thing once.
		"notice": notice,
		"not_hired_days": cint(org_settings.get("alvoraa_joiner_not_hired_days")),
		"document_days": cint(org_settings.get("alvoraa_joiner_document_days")),
		# Slice 100: how long HR keeps the copy on the staff record. Raw read, so
		# a bad stored value shows the default instead of breaking this page.
		"employee_document_years": cint(frappe.db.get_default("alvoraa_employee_document_years") or 5) or 5,
		# The counts for "You are back, and nothing was lost" - computed, never
		# stored. "4 of 7" is a fact; "nothing was lost" is a claim.
		"answers_done": sum(1 for f in fields if cstr(f["value"]).strip()),
		"answers_total": len(fields),
		"documents_done": len({d["name"] for d in documents if d["name"] in sent}),
		"documents_total": len(documents),
	}


def _brand():
	"""The tenant's name only. It is already on its login page, so it is not a
	disclosure; nothing else about the tenant goes out."""
	try:
		return {"name": cstr(frappe.db.get_default("company") or "")}
	except Exception:
		return {"name": ""}


# ── stopping and coming back (US-7) ────────────────────────────────────────

@frappe.whitelist(methods=["POST"])
# 120 an hour: one save per field on a long form is about 20, and the old page
# saved as it went. It is a capacity number, not a defence against a guesser
# (the session already is one).
@desk_request   # puts the 429 wait in the body, where the page reads it
@_limited(JOINER_KEY, "user", limit=120)
def save_draft(values=None):
	"""Keep what has been typed so far, on the employer's own row.

	**A fourth endpoint, where the spec counts three, and this is the one place
	I departed from it.** 079-PRIV-5 asked for the draft to stay in the browser;
	the spec resolved that against the design (its §2, C2) and put the draft on
	the server, which is what makes *"nothing was lost"* true on a different
	phone and what leaves a borrowed handset with nothing on it. A server draft
	has to be written by something, and that something is this.

	It is **four session endpoints and zero guest endpoints** - the number that
	mattered was the public one, and it went from three to none.

	The row already existed from the moment HR invited, with the joiner's name
	on it, so this adds no new object for either clock to learn about. It writes
	only the closed allow-list and leaves `status` at `Invited`.
	"""
	doc = _mine()
	if doc.submitted_at:
		# After Send the typed answers are read-only to them (AC-74). Documents
		# are not - that is the whole point of decision 4a.
		frappe.throw(
			_("You have already sent your details, so they cannot be changed "
			  "here. Ring the person who sent you the message if something is "
			  "wrong."), frappe.ValidationError)
	written = _write_the_allow_list(doc, values)
	_keep(doc)
	# The row and a count. Never a value: a mobile number and a home address are
	# exactly what must not reach a log line.
	frappe.logger("alvoraa").info(
		f"joiner draft kept: {doc.name}, {written} answer(s), at {now()}")
	return {"kept": written}


def _keep(doc):
	"""Write the caller's own row. **The one bypass both writes share.**

	Why the permission system cannot do this job here: a joiner holds no write
	right on `Alvoraa Joiner Submission` at any level, and deliberately so - the
	role appears in no doctype's permission rows anywhere, which is what makes
	"a joiner can list nothing" a property of the account rather than a property
	of our queries. So the authority for this write is established above, by
	`_mine()`, which resolves the row from `frappe.session.user` and takes no
	argument at all.

	`ignore_version` is 079-PRIV-2 clause 3: without it the joiner's own values
	go into `tabVersion`, where the erasure we promise them does not reach.

	**It is PASSED, not set as a flag, and that distinction is a defect I had to
	be shown.** `Document._save` does
	`self.flags.ignore_version = frappe.in_test if ignore_version is None else
	ignore_version` (`frappe/model/document.py:576`), so setting the flag and
	then calling `save()` with no argument sets it straight back to `False` in
	production - and to `True` inside a test, which is why no test could have
	caught it by watching for rows. The joiner's own answers would have gone into
	`tabVersion` on every draft save.
	"""
	doc.save(ignore_permissions=True, ignore_version=True)
	frappe.db.commit()


def _write_the_allow_list(doc, values):
	"""**THE CLOSED ALLOW-LIST (078-PRIV-9).** Anything not on it is not stored.

	Dropped silently rather than refused, deliberately and unlike the employee's
	own save: an error naming a field somebody guessed at tells them the field
	exists.
	"""
	if isinstance(values, str):
		try:
			values = frappe.parse_json(values)
		except Exception:
			values = None
	if not isinstance(values, dict):
		frappe.throw(_("Nothing to save."), frappe.ValidationError)

	asked, _required = _asked_and_required()
	written = 0
	if "full_name" in values:
		doc.set("full_name", cstr(values.get("full_name") or "").strip()[:140] or None)
		written += 1
	for tick in asked:
		if tick in values:
			doc.set(COLUMN_FOR_TICK[tick],
			        cstr(values.get(tick) or "").strip()[:500] or None)
			written += 1
	for name in ALWAYS_ASKED:
		if name in values:
			doc.set(name, cstr(values.get(name) or "").strip()[:20] or None)
			written += 1
	return written


# ── is what they typed plausible? (US-10, spec 6.5) ────────────────────────
# Checked at Send only (SEC-9): a draft stores anything. Digits are ASCII 0-9 in
# Python and in the page, because Python's \d also matches Devanagari digits.

_PHONE_TICKS = ("emergency_phone_number", "alvoraa_second_emergency_phone_number")
_NAME_TICKS = ("person_to_be_contacted", "alvoraa_second_person_to_be_contacted")
_DIGITS = re.compile(r"[0-9]+")
_INDIAN_MOBILE = re.compile(r"[6-9][0-9]{9}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s.]+(\.[^@\s.]+)+")


def _mobile_ok(value):
	v = re.sub(r"[ \-.()]", "", value)
	if v.startswith("+"):
		rest = v[1:]
		if not _DIGITS.fullmatch(rest):
			return False
		if rest.startswith("91"):
			return bool(_INDIAN_MOBILE.fullmatch(rest[2:]))
		return 8 <= len(rest) <= 15
	if not _DIGITS.fullmatch(v):
		return False
	if len(v) == 12 and v.startswith("91"):
		v = v[2:]
	elif len(v) == 11 and v.startswith("0"):
		v = v[1:]
	return bool(_INDIAN_MOBILE.fullmatch(v))


def _emergency_phone_ok(value):
	v = re.sub(r"[ \-.()]", "", value)
	v = v[1:] if v.startswith("+") else v
	return bool(_DIGITS.fullmatch(v)) and 8 <= len(v) <= 15


def _looks_right(tick, value):
	"""True when a non-empty typed value passes the rule for its field."""
	value = cstr(value).strip()
	if tick == "cell_number":
		return _mobile_ok(value)
	if tick in _PHONE_TICKS:
		return _emergency_phone_ok(value)
	if tick == "personal_email":
		return bool(_EMAIL.fullmatch(value))
	if tick == "current_address":
		return len(value) >= 5
	if tick == "full_name" or tick in _NAME_TICKS:
		return len(value) >= 2
	return True


def _wrong_looking(doc):
	"""Labels of the asked fields that hold a value which fails its rule. An
	empty value is "missing", not "wrong"; a field nobody asked for is never
	looked at."""
	asked, _required = _asked_and_required()
	out = []
	for tick in ["full_name"] + list(asked):
		column = "full_name" if tick == "full_name" else COLUMN_FOR_TICK[tick]
		value = cstr(doc.get(column) or "").strip()
		if value and not _looks_right(tick, value):
			out.append(_label_for(tick))
	# Slice 189: a gender the site does not have, or a birth date that is not a real past day.
	if cstr(doc.gender).strip() and cstr(doc.gender).strip() not in the_genders():
		out.append(_label_for("gender"))
	if cstr(doc.date_of_birth).strip() and not _birth_date_ok(doc.date_of_birth):
		out.append(_label_for("date_of_birth"))
	return out


def _birth_date_ok(value):
	from frappe.utils import getdate, today

	try:
		day = getdate(value)
	except Exception:
		return False
	return 1900 <= day.year and day < getdate(today())


# ── sending it (US-8, US-13) ───────────────────────────────────────────────

@frappe.whitelist(methods=["POST"])
@desk_request   # puts the 429 wait in the body, where the page reads it
@_limited(JOINER_KEY, "user", limit=10)
def submit_invite(values=None):
	"""Send the form. **Send ends the FORM, not the sign-in** (decision 4a).

	**A refusal costs the joiner nothing** (AC-38): `status` stays `Invited`,
	`submitted_at` stays empty, everything typed stays on the row, the session is
	untouched and no attempt is consumed. Both of those happen after the check
	below.

	**The only required list is the one HR ticked.** We add no mandatory field
	of our own on top of it (decision 2), and 078's rule survives underneath:
	with nothing marked required, one ticked field with a value or one document
	is enough.
	"""
	doc = _mine()
	# **Lock, then read again.** A save from the field the joiner just left can
	# commit between `_mine()` and our save, and Frappe would refuse ours with
	# "has been modified after you have opened it". Same lock as the upload.
	frappe.db.get_value(DOCTYPE, doc.name, "name", for_update=True)
	doc.reload()
	if doc.submitted_at:
		frappe.throw(
			_("You have already sent your details. There is nothing else to do."),
			frappe.ValidationError)

	_write_the_allow_list(doc, values)

	short = what_is_still_needed(doc)
	wrong = _wrong_looking(doc)
	if short or wrong:
		# Each item by its label, never a field name and never the value
		# (SEC-11). Nothing is written: the throw rolls the request back.
		parts = []
		if short:
			parts.append(_("These still need an answer: {0}.").format(", ".join(short)))
		if wrong:
			parts.append(_("These do not look right: {0}.").format(", ".join(wrong)))
		message = _("Not sent yet.") + " " + " ".join(parts) + " " + _(
			"Nothing has been sent and you are still signed in - fix them and "
			"press Send again.")
		if set(short) & {d["name"] for d in _document_types()}:
			message += " " + help_line()
		frappe.throw(message, frappe.ValidationError)

	doc.status = "Submitted"
	doc.submitted_at = now()
	_keep(doc)

	# The row and the time. Never a field, never a name.
	frappe.logger("alvoraa").info(
		f"joiner submission received: {doc.name} at {now()}")

	return {
		"sent": True,
		"contact": joiner_invite.hr_contact(),
		"expires_on": str(doc.expires_on) if doc.expires_on else None,
	}


def what_is_still_needed(doc):
	"""Every compulsory thing without an answer, in plain words.

	A required document is answered by a file and by nothing else. "I will bring
	it on my first day" used to count and does not any more (SEC-6): the form
	cannot be sent without the document.
	"""
	asked, required = _asked_and_required()
	short = []
	for tick in asked:
		if tick in required and not cstr(doc.get(COLUMN_FOR_TICK[tick]) or "").strip():
			short.append(_label_for(tick))

	for name in ALWAYS_ASKED:
		if not cstr(doc.get(name) or "").strip():
			short.append(_label_for(name))

	offered = _document_types()
	documents = [d for d in offered if d["required"]]
	if documents:
		sent = set(_sent_types(doc.name, _my_files(doc.name), offered))
		for d in documents:
			# Only a file answers a required document. A promise to bring it
			# is not an answer (SEC-6); an old promise on the row is history.
			if d["name"] not in sent:
				short.append(d["name"])

	if not required and not documents:
		# 078's AC-110c, unchanged: **with nothing marked compulsory**, an empty
		# send is still refused. Tapping Next, Next, Send without typing used to
		# be accepted, and HR got a blank row.
		#
		# It reads `required`, not `asked`. Reading `asked` was a defect: it
		# meant the rule only ever fired at a tenant that asked for nothing at
		# all, so a tenant that ticked three fields and marked none of them
		# compulsory could be sent an entirely blank form.
		if not any(cstr(doc.get(c) or "").strip() for c in COLUMN_FOR_TICK.values()) \
				and not _my_files(doc.name):
			short.append(_("at least one answer, or one document"))
	return short


# The words for each ticked detail, so a refusal names something a joiner can
# act on rather than a column name. The same vocabulary My Profile uses, because
# the same person meets both screens inside a week.
_LABELS = {
	"full_name": "Your full name",
	"cell_number": "Your mobile number",
	"personal_email": "Your email",
	"current_address": "Where you live now",
	"person_to_be_contacted": "Who to ring in an emergency",
	"relation": "How they are related to you",
	"emergency_phone_number": "Their phone number",
	# The same words as `joining.html`'s LABELS, which a test holds equal. The
	# refusal used to name `alvoraa_second_relation` for a missing second contact.
	"alvoraa_second_person_to_be_contacted": "Second emergency contact",
	"alvoraa_second_relation": "Second contact: how they are related to you",
	"alvoraa_second_emergency_phone_number": "Second contact: their phone number",
	"gender": "Your gender",
	"date_of_birth": "Your date of birth",
}


def _label_for(tick):
	return _(_LABELS.get(tick, tick))


# ── the uploads (US-9, US-10) ──────────────────────────────────────────────

@frappe.whitelist(methods=["POST"])
@desk_request   # puts the 429 wait in the body, where the page reads it
@_limited(JOINER_KEY, "user", limit=40)
def upload_invite_file(document_type=None, filename=None, data=None):
	"""One file, checked in this order, and the order is the point.

	  1. the session, through `_mine` - **nothing is stored before this**;
	  2. the type is one the organisation actually asked for;
	  3. the count and the running total for this joiner;
	  4. the length of the **string**, before anything is decoded;
	  5. base64, strictly;
	  6. **magic bytes** - not the extension, not the content type;
	  7. an image is re-encoded, which strips its metadata. A photograph of a
	     document taken at home carries the location of somebody's home.

	None of that was ever about the token, so none of it changes.

	**A PDF is NOT re-encoded**, because we cannot. So it gets the narrower
	treatment: stored private, served only through our own endpoint, and never
	rendered inline. **We do not scan for malware and no product copy or
	questionnaire answer may say we do.**

	**Documents stay open after Send** (decision 4a): somebody who finds their
	PAN card the next evening sends it here rather than ringing HR.
	"""
	doc = _mine()

	is_photo = cstr(document_type) == PHOTO_TYPE
	asked = [t["name"] for t in _document_types()]
	if not is_photo and cstr(document_type) not in asked:
		frappe.throw(_("That document is not one we asked for."),
		             frappe.ValidationError)
	if not is_photo and (len(cstr(document_type)) > TYPE_MAX
	                     or _is_ambiguous(cstr(document_type), asked)):
		# Fail closed: its stored name could not be told from another type's.
		frappe.throw(
			_("We cannot take this document through the form. {0}").format(
				help_line()), frappe.ValidationError)

	return store_a_file(doc, document_type, data, asked, is_photo)


def store_a_file(doc, document_type, data, asked, is_photo=False, as_hr=False):
	"""The checking and storing half of an upload, used by the joiner's own endpoint
	above and by HR's (`joiner_joined.upload_hr_file`, slice 189). One copy of the size,
	count, magic-byte and re-encode checks, so the two doors cannot drift apart.

	The CALLER has already proved who is asking and that `document_type` is allowed:
	the joiner through `_mine()` and the asked list, HR through its role and the row's
	company. `as_hr` only changes who may delete the file this one replaces.
	"""
	# Kept lazy, as it always was here, so this module loads without Pillow.
	from alvoraa_portal import employee_photo

	# **The row is locked before anything is counted**, so two uploads for one
	# type cannot both see "nothing held" and both store a file. Same pattern as
	# `link_the_employee`.
	frappe.db.get_value(DOCTYPE, doc.name, "name", for_update=True)
	existing = _all_files(doc.name) if as_hr else _my_files(doc.name)
	# **A retake REPLACES.** The files this upload will replace are left out of
	# the count and of the byte total, so retaking at 12 files, or near 20 MB,
	# is accepted. A file HR attached by hand in Desk matches no stem, so it is
	# never touched.
	same = [f for f in existing
	        if (_is_the_photo(f.file_name, doc.name, asked) if is_photo
	            else _is_the_file_for(f.file_name, doc.name, cstr(document_type)))]
	kept = [f for f in existing if f not in same]
	if len(kept) >= MAX_FILES_PER_JOINER:
		frappe.throw(
			_("You have already sent {0} files, which is as many as we can "
			  "take. {1}").format(MAX_FILES_PER_JOINER, help_line()),
			frappe.ValidationError)
	used = sum(cint(f.file_size) for f in kept)

	if not isinstance(data, str) or len(data) > MAX_FILE_B64:
		# Before any decode. A 200 MB payload must not be expanded in a worker's
		# memory before we say we did not want it.
		_too_big()
	try:
		raw = data.split(",", 1)[1] if data.startswith("data:") else data
		blob = base64.b64decode(raw, validate=True)
	except (binascii.Error, ValueError, IndexError):
		_bad_type()

	if len(blob) > MAX_FILE_BYTES:
		_too_big()
	if used + len(blob) > MAX_BYTES_PER_JOINER:
		frappe.throw(
			_("That would be more than we can take from one person. {0}").format(
				help_line()), frappe.ValidationError)

	kind = next((v for sig, v in MAGIC.items() if blob.startswith(sig)), None)
	if not kind:
		_bad_type()
	ext, family = kind

	if is_photo and family != "image":
		# A PDF is not a photograph of a face, in the employee's own words, from
		# the employee's own module so the two cannot drift apart.
		frappe.throw(employee_photo._refused_type_message(),
		             frappe.ValidationError)

	if family == "image":
		try:
			# 1600 px is a readable photograph of an A4 page; quality 82 is the
			# usual floor. The re-encode is what strips the metadata, and it is
			# why an image is safer here than a PDF.
			#
			# The joiner's own picture gets the employee's own numbers, 512 px at
			# 82, read off the employee's own constants - so a joiner's face and
			# a member of staff's face are one treatment, not two.
			blob = (employee_photo._reencode(blob, employee_photo.STORED_EDGE,
			                                 employee_photo.STORED_QUALITY)
			        if is_photo else employee_photo._reencode(blob, 1600, 82))
			ext = "jpg"
		except Exception:
			if is_photo:
				frappe.throw(employee_photo._refused_type_message(),
				             frappe.ValidationError)
			_bad_type()

	f = frappe.get_doc({
		"doctype": "File",
		"file_name": f"joiner-{doc.name}-{cstr(document_type)}.{ext}",
		"attached_to_doctype": DOCTYPE,
		"attached_to_name": doc.name,
		"is_private": 1,
		"content": blob,
	}).insert(ignore_permissions=True)
	# The new file first, then the old: a failure in between leaves the earlier
	# file, never none. `delete_permanently` is what takes the bytes as well, and
	# Frappe keeps them while another row still points at the same content.
	#
	# No bypass: the joiner's session wrote these rows, and Frappe lets the owner
	# of a File delete it (`file.py` `has_permission`, `doc.owner == user`).
	try:
		for old in same:
			frappe.delete_doc("File", old.name, force=True, delete_permanently=True,
			                  ignore_permissions=as_hr)
	except frappe.PermissionError:
		# A file with this joiner's name that another login owns. Refusing is
		# right; the request rolls back, so the new file is not kept either.
		frappe.throw(
			_("We could not replace that file, because it was added by somebody "
			  "else. Nothing has been changed and what you sent before is safe. "
			  "{0}").format(help_line()), frappe.ValidationError)
	frappe.db.commit()

	# The row, the type and the size. Never the bytes, never the file's address.
	frappe.logger("alvoraa").info(
		f"joiner file received: {doc.name}, type {cstr(document_type)}, "
		f"{len(blob)} bytes, at {now()}")
	return {"stored": True, "files": len(kept) + 1,
	        "file_name": f.file_name}


def help_line():
	"""The one sentence that tells a stuck joiner who to ring (spec 13.3).

	Four cases, built here once so the page and every refusal say the same words.
	It carries the **employer's** phone or email, never ours, and never a
	person's name: `hr_contact()` returns none.
	"""
	contact = joiner_invite.hr_contact()
	phone, email = contact.get("phone"), contact.get("email")
	if phone and email:
		return _("Cannot find it, or cannot upload it? Ring {0} or write to {1}.").format(phone, email)
	if phone:
		return _("Cannot find it, or cannot upload it? Ring {0}.").format(phone)
	if email:
		return _("Cannot find it, or cannot upload it? Write to {0}.").format(email)
	return _("Cannot find it, or cannot upload it? Ask the person who sent you the message.")


def _bad_type():
	"""J-E2's wording: it always offers a way forward that is not "try again"."""
	frappe.throw(
		_("That did not reach us. We can take a photo or a PDF. Everything else "
		  "you have filled in is safe - nothing is lost. Try taking a "
		  "photograph of it with your camera, or choose a PDF. {0}").format(
			help_line()),
		frappe.ValidationError)


def _too_big():
	frappe.throw(
		_("That file is too large. A photograph taken with your camera is "
		  "usually fine. Everything else you have filled in is safe. {0}").format(
			help_line()),
		frappe.ValidationError)
