"""How this organisation handles temporary cover.

Every one of these is a POLICY, not a fact, so none of them is hard-coded. A
company covering a shop two streets away and one covering a plant three hours
away should not be forced into the same rule.

Stored as Frappe Global Defaults, which is where organisation-level config
already lives in this product and what the portal's Org Setup page already reads
and writes. A settings doctype would have been a second place to look.

The defaults below are what a company gets before anybody thinks about it, and
they are set to the cautious answer in each case: cover must end, it does not
hide a vacancy, and 130% is as far as somebody is stretched without a reason
being written down.
"""

import re

import frappe
from frappe.utils import cint, cstr, flt

from hrms.alvoraa_org_structure import people_fields

# key, default, what it means
DEFAULTS = {
	# Time-box it, always. Cover that never ends is not cover - it is a second
	# job nobody agreed to, and it is the commonest way this goes wrong.
	"alvoraa_cover_require_end_date": 1,

	# After this many days somebody should decide: make it permanent, or
	# re-advertise. The alert is the point - the failure is not over-allocation
	# on day one, it is nobody noticing on day two hundred.
	"alvoraa_cover_max_days": 90,

	# Pay for it. Off by default because it costs money and that is the
	# customer's decision, not ours.
	"alvoraa_cover_pay": 0,
	"alvoraa_cover_allowance_percent": 15,
	"alvoraa_cover_allowance_component": "",

	# A covered seat is still an empty seat as far as hiring is concerned.
	# Once somebody is covering, urgency drops and the requisition quietly
	# stalls - which is how a three-month gap becomes a year.
	"alvoraa_cover_vacancy_stays_open": 1,

	# The ceiling on one person's total load, cover included.
	"alvoraa_cover_max_load": 130,

	# How far an ordinary employee may see on the org chart. Two levels up and
	# two down is enough to answer the questions they actually have - where am
	# I, who is my manager, who is on my team - without handing everybody a map
	# of the whole company. Structure is commercially sensitive, and a full org
	# chart is the first thing that walks out of the door with a leaver.
	"alvoraa_org_reach_up": 2,
	"alvoraa_org_reach_down": 2,

	# Who may roam the whole thing. HR needs it to do their job; leadership
	# needs it to run the place.
	"alvoraa_org_full_reach_roles": "HR Manager,HR User,System Manager",

	# Anybody with people reporting to them. On by default because a manager
	# who cannot see past their own team cannot plan around the one next door.
	"alvoraa_org_managers_see_all": 1,

	# Who may open or change the Positions page is not here. It is Frappe's own
	# permission on Alvoraa Position, set in Role Permissions Manager
	# (`register.may_view` / `may_edit`, Surbhi, 19 Oct 2026).

	# Span of control. Past about nine, a manager cannot give anybody real
	# attention - one-to-ones stop and appraisals become a form to fill in.
	# Usually the sign that a layer is missing rather than that anybody is lazy.
	"alvoraa_org_span_wide": 9,

	# One person managing one person is usually a title rather than a job.
	# Sometimes it is a deliberate deputy, so this is a low-severity note, not
	# an error. Set to 0 to stop flagging it at all.
	"alvoraa_org_span_narrow": 1,

	# Above the ceiling: refuse, or allow with a written reason. Allowing with a
	# reason is the default, because a flat refusal gets worked around by
	# recording the cover as permanent, which is worse than the thing it stops.
	"alvoraa_cover_allow_over_cap": 1,

	# ── slice 078: what people may see and change about each other ───────────
	#
	# All four ship EMPTY or UNSET, which is the safest value at every existing
	# tenant: nothing a tenant sees changes until a System Manager ticks
	# something. They are `DefaultValue` keys because a doctype per chosen field
	# buys a permission surface, a migration and a list view and does nothing a
	# key with a Version row does not.
	#
	# Which of the ten allow-listed work facts a Positions reader is shown.
	# Empty is safe: the mini profile still opens, with a name and a job role.
	"alvoraa_positions_profile_fields": "",

	# Which `Employee Document Type` names appear on a person's profile. Empty
	# means "nobody can open an employee's documents from the Positions page",
	# which is a statement of fact and not a gap to fill.
	#
	# NOT a Check on `Employee Document Type`: that doctype grants HR Manager
	# `write: 1`, so the tick would be editable in Desk by exactly the role this
	# setting excludes - and at DTC that role IS the Positions audience. The
	# reason is a permission row, not taste.
	"alvoraa_positions_document_types": "",

	# Which of the six permlevel-0 details an employee may correct about
	# themselves. The photograph is NOT in this list: it is always on, and the
	# employee is told who sees it before they add it.
	"alvoraa_my_profile_fields": "",

	# Slice 089. Nothing is visible to a manager until a System Manager ticks it,
	# and a manager's leaver report goes to HR Manager unless somebody says
	# otherwise.
	"alvoraa_manager_sees_team_details": "",
	"alvoraa_leaver_confirm_role": "HR Manager",
	# Slice 189. Who is given the "set up attendance and bank details" task when a manager
	# presses Joined. Blank means the HR Managers of the person's company. Set once per site
	# by a System Manager; there is no settings screen for it (Surbhi, 19 Dec 2026).
	"alvoraa_payroll_role": "",

	# ── How long a joiner's submission is kept (counsel, 29 Oct 2026) ───────
	#
	# Counsel's framing, which decides the shape of all of this: **our customers
	# are the Data Controllers and we are a Data Processor.** Our job is to give
	# the employer the settings, not to pick the periods. So every one of these
	# is configurable, and the numbers below are the defaults Surbhi approved on
	# 31 October 2026 - not a rule we invented.
	#
	# The single `alvoraa_joiner_retention_days` key that used to be here is
	# GONE. It existed to be a number nobody had chosen, which is why 078-PRIV-7
	# gated switching the form on until somebody set it deliberately. Counsel's
	# answer replaced that with two periods that mean different things, so one
	# key could not carry both and a key nothing reads is dead configuration.
	#
	# WHEN THEY DID NOT JOIN. Not erased the moment HR gives up on them -
	# counsel reversed that - because the employer has its own candidate
	# record-keeping duties. Counsel's range is 180 to 365 days; 180 is the
	# conservative end and is the default.
	"alvoraa_joiner_not_hired_days": 180,

	# WHEN NOBODY EVER ACTIONED IT. A submission that just sits there would
	# otherwise be held for ever, which the 18 September 2026 policy prohibits
	# in so many words. 90 days from when it arrived, whatever state it is in.
	"alvoraa_joiner_backstop_days": 90,

	# And HR is WARNED before that happens, so the backstop is a safety net
	# rather than a surprise. Day 75 of the 90.
	"alvoraa_joiner_warn_days": 75,

	# How many days an invite link works. **7 is the shipped default, and
	# unlike retention there is every reason to have one**: this is not a legal
	# question, and getting it wrong is an inconvenience rather than an
	# exposure. HR's real case for changing it is a joiner who starts next
	# month and needs longer than a week.
	#
	# It is written into Frappe's own `Web Form Request.expires_on` when a link
	# is issued. There is NO second expiry mechanism anywhere - the framework
	# already owns the expiry, the single-use burn and the row lock.
	#
	# Easy to confuse with the key above, which is why both labels say what
	# they mean in plain words rather than "retention" and "expiry".
	"alvoraa_joiner_link_days": 7,

	# Whether an employee's photograph is included in the company-wide birthday
	# and work anniversary emails. Counsel asked for this by name on 29 Oct
	# 2026: the employer must be able to stop photographs going out in mail
	# WITHOUT turning off the photograph feature, and without turning off the
	# reminders either.
	#
	# **OFF by default, and that is a deliberate change from what the product
	# does today.** `hrms` puts the photograph's URL straight into the mail body
	# (`controllers/employee_reminders.py`, rendered by
	# `templates/emails/{birthday,anniversary}_reminder.html`), and
	# `send_work_anniversary_reminders` is switched ON on dev. Mail is the one
	# surface the person in the photograph cannot see, cannot check and cannot
	# recall, so it is the one place the safe default is worth a changed
	# behaviour. Nothing visible changes on the day this ships, because no
	# employee at any tenant has a photograph yet - which is the whole premise
	# of slice 078.
	#
	# A tenant that wants faces in its birthday mail ticks it on.
	"alvoraa_photo_in_emails": 0,

	# The pre-onboarding form. OFF, because a tenant turns a feature on
	# deliberately. 078-PRIV-7's special precondition - that a retention period
	# had to be set on purpose first - is GONE: counsel answered the question it
	# existed for, so the periods above are no longer numbers we invented.
	"alvoraa_joiner_form_on": 0,

	# ── slice 079: what a joiner is asked, and what is compulsory ────────────
	#
	# FOUR tick keys, all shipping EMPTY, so nothing is asked of anybody until a
	# tenant deliberately ticks it (decision 5). They are four and not one
	# because the two surfaces mean different things: on the joiner form
	# `required` BLOCKS THE SEND; on My Profile it only ASKS AGAIN (decision 3).
	# One shared key would make a field compulsory on a screen HR never meant.
	#
	# The candidate list for all three field keys is the SAME SIX as My Profile
	# (`people_fields.MY_PROFILE_WRITE_FIELDS`), by identity rather than by
	# copy, so a third list cannot appear and drift.
	"alvoraa_joiner_fields": "",
	"alvoraa_joiner_required_fields": "",
	"alvoraa_my_profile_required_fields": "",

	# Document TYPES the joiner is asked to upload (ALV-353). The joiner's own
	# tick: it is NOT `alvoraa_positions_document_types`, so ticking "Aadhaar
	# card" so joiners can send one does not also make every current employee's
	# Aadhaar card readable on the staff profile. Empty asks for no documents,
	# which is a legitimate configuration.
	"alvoraa_joiner_document_types": "",

	# Document TYPES the joiner must send. A subset of the joiner's
	# ticked types above, intersected at the reader as well.
	"alvoraa_joiner_required_documents": "",

	# ── counsel's SECOND clock (ruling 4) ───────────────────────────────────
	#
	# A non-joiner's IDENTITY DOCUMENT goes much sooner than their record:
	# counsel's range is 30 to 60 days against 180 to 365 for the record. One
	# setting cannot say both, which is why this key exists at all.
	#
	# It deletes the `File` rows only, bytes included. The row survives minus
	# its attachments, so the shell that answers "who invited somebody on 3
	# November" is untouched.
	#
	# 45 is the default (Surbhi, 16 Nov 2026). There is no value that means
	# "for ever" and the setter refuses a blank, a 0 and anything outside the
	# range.
	"alvoraa_joiner_document_days": 45,

	# ── slice 100: employee documents ───────────────────────────────────────
	# Years HR keeps an employee's documents after they leave. Counsel's answer
	# is 5. The nightly job only COUNTS who is past it; nothing is deleted (D18).
	"alvoraa_employee_document_years": 5,
	# The daily nudge to an employee who owes a document. Ships OFF (D14, DEC-5):
	# a person switches it on after reading what it does.
	"alvoraa_document_chase_on": 0,

	# ── ALV-791: the nightly check that empties a leaver's seat ─────────────
	# Ships OFF: switched on per site, after any one-time seat clean-up is done.
	"alvoraa_leaver_seat_nightly_on": 0,

	# ── the employer's own notice (counsel 6, ruling 1) ─────────────────────
	#
	# The employer is the Data Fiduciary; we are the Processor. So the words a
	# joiner reads before the first question are the employer's, not ours, and
	# they ship EMPTY. **The joiner page refuses to render without them and HR
	# cannot make a sign-in without them** - which makes the notice a
	# precondition without inventing a new precondition mechanism.
	"alvoraa_joiner_notice_text": "",

	# ── the employer's own HR contact ───────────────────────────────────────
	#
	# These two have been READ by the joiner page since slice 078
	# (`joiner_public._hr_contact`) and written by NOTHING but tests - so at
	# every real tenant the page would have refused to render for ever. They
	# join the settings screen here.
	#
	# NOT access-granting: a phone number is HR's own detail, not a decision
	# about who sees whom, so HR Manager may set it like any other cover
	# setting.
	"alvoraa_hr_contact_phone": "",
	"alvoraa_hr_contact_email": "",
}

# Slice 012 F1 (SEC-18): the keys that hand out privilege on the org chart.
# Changing any of them can show people parts of the company they could not see
# before, or let them rewrite its structure, so only a System Manager changes
# them, and every change leaves a record.
# The reach levels are here too: raising them to 99 gives every employee close to
# the whole chart, just as adding "Employee" to the roles does.
# The cover and span keys stay with HR - they change alerts and pay rules, not
# who can see or change anybody.
ACCESS_GRANTING = frozenset({
	"alvoraa_org_full_reach_roles",
	"alvoraa_org_managers_see_all",
	"alvoraa_org_reach_up",
	"alvoraa_org_reach_down",
	# Slice 078 (078-SEC-5): the four lists decide what one person may see and
	# change about another, which is the same kind of decision as the reach
	# levels above - so it gets the same treatment, for free: System Manager
	# only, anybody else refused and logged, and a Version row in the same
	# transaction naming the key, the old value and the new one.
	"alvoraa_positions_profile_fields",
	"alvoraa_positions_document_types",
	"alvoraa_my_profile_fields",
	"alvoraa_joiner_not_hired_days",
	"alvoraa_joiner_backstop_days",
	"alvoraa_joiner_warn_days",
	"alvoraa_joiner_link_days",
	# Off by default. A tenant turns a feature on deliberately - which is the
	# ordinary reason, now that counsel's answer has removed the special one.
	"alvoraa_joiner_form_on",
	# It decides whether a face goes out to every colleague by email, which is
	# exactly the kind of decision this set exists for.
	"alvoraa_photo_in_emails",
	# Slice 079 (079-SEC-1, 079-PRIV-1, 079-PRIV-3). The four tick lists decide
	# what a stranger is asked for and what they cannot send the form without;
	# the document clock decides when an identity document is destroyed; the
	# notice text is what the joiner reads before the first question and is
	# legally the employer's own words. Every one of them is the same kind of
	# decision as the lists above, so each gets the same treatment for free:
	# System Manager only, anybody else refused and logged, and a Version row
	# in the same transaction.
	#
	# `alvoraa_hr_contact_phone` and `_email` are deliberately NOT here: a
	# phone number is HR's own detail, not a decision about who sees whom.
	"alvoraa_joiner_fields",
	"alvoraa_joiner_required_fields",
	"alvoraa_my_profile_required_fields",
	"alvoraa_joiner_document_types",
	"alvoraa_joiner_required_documents",
	"alvoraa_joiner_document_days",
	"alvoraa_employee_document_years",
	"alvoraa_document_chase_on",
	# ALV-791: it changes who is drawn on the chart, without anybody pressing anything.
	"alvoraa_leaver_seat_nightly_on",
	"alvoraa_joiner_notice_text",
	# Slice 089. What a direct manager may see of a team member's personal
	# details, and who confirms a leaver a manager reports. The first decides
	# who sees whom; the second decides who is told about a person's last day.
	# Same treatment as the lists above: System Manager only, a refusal is
	# logged, and a change writes a Version row. Both default to nothing / HR.
	"alvoraa_manager_sees_team_details",
	"alvoraa_leaver_confirm_role",
	# Slice 189: decides who is handed a new joiner's name, branch and joining date.
	"alvoraa_payroll_role",
})

# Which rule id a refusal and a change are logged under. Slice 012's four keys
# are SEC-18; slice 078's four are 078-SEC-5. One grep must not conflate them -
# plain `SEC-17` and `SEC-18` already mean field rights and org-chart access in
# this codebase, so the new ids are slice-qualified.
RULE_FOR_KEY = {
	"alvoraa_positions_profile_fields": "078-SEC-5",
	"alvoraa_positions_document_types": "078-SEC-5",
	"alvoraa_my_profile_fields": "078-SEC-5",
	"alvoraa_joiner_not_hired_days": "078-PRIV-6",
	"alvoraa_joiner_backstop_days": "078-PRIV-6",
	"alvoraa_joiner_warn_days": "078-PRIV-6",
	"alvoraa_joiner_form_on": "078-SEC-5",
	"alvoraa_joiner_link_days": "078-SEC-5",
	"alvoraa_photo_in_emails": "078-PRIV-1",
	"alvoraa_joiner_fields": "079-SEC-1",
	"alvoraa_joiner_required_fields": "079-SEC-1",
	"alvoraa_my_profile_required_fields": "079-SEC-1",
	"alvoraa_joiner_document_types": "079-SEC-1",
	"alvoraa_joiner_required_documents": "079-SEC-1",
	"alvoraa_joiner_document_days": "079-PRIV-1",
	"alvoraa_employee_document_years": "100-PRIV-5",
	"alvoraa_document_chase_on": "100-PRIV-10",
	"alvoraa_leaver_seat_nightly_on": "791-SEC-1",
	"alvoraa_joiner_notice_text": "079-PRIV-3",
	"alvoraa_manager_sees_team_details": "089-SEC-3",
	"alvoraa_leaver_confirm_role": "089-SEC-8",
	"alvoraa_payroll_role": "189-SEC-3",
}
DEFAULT_RULE = "SEC-18"

# Kept apart from the numbers so the Org Setup page can render a label and an
# explanation without either being duplicated in the front end.
LABELS = {
	"alvoraa_cover_require_end_date": ("Cover must have an end date",
		"Cover that never ends is a second job nobody agreed to."),
	"alvoraa_cover_max_days": ("Warn when cover runs longer than (days)",
		"After this, somebody decides: make it permanent, or re-advertise."),
	"alvoraa_cover_pay": ("Pay an allowance for cover",
		"Adds a salary component while the cover runs, and stops when it ends."),
	"alvoraa_cover_allowance_percent": ("Allowance, per cent of the cover weight",
		"15% of a 30% cover is roughly 4.5% of pay. Commonly 10 to 20."),
	"alvoraa_cover_allowance_component": ("Salary component to use",
		"Which line the allowance appears on."),
	"alvoraa_cover_vacancy_stays_open": ("A covered seat still counts as vacant",
		"So recruitment does not quietly stall once somebody is standing in."),
	"alvoraa_cover_max_load": ("Most one person may carry (per cent)",
		"Their own role plus everything they are covering."),
	"alvoraa_cover_allow_over_cap": ("Allow going over, with a written reason",
		"Off means refused outright. On means allowed once somebody says why."),
	"alvoraa_org_reach_up": ("Levels an employee may see above them", "Two is usually enough."),
	"alvoraa_org_reach_down": ("Levels an employee may see below them", "Two is usually enough."),
	"alvoraa_org_full_reach_roles": ("Roles that may see the whole chart",
		"Comma separated. HR and system administrators by default."),
	"alvoraa_org_managers_see_all": ("Anybody with direct reports sees the whole chart",
		"Off means a manager is bounded like everybody else."),
	"alvoraa_org_span_wide": ("Flag a manager with this many reports or more",
		"Past about nine, one-to-ones stop happening. Usually a missing layer."),
	"alvoraa_org_span_narrow": ("Flag a manager with this many reports",
		"One person managing one person. Set to 0 to stop flagging it."),
	# Slice 078. The card draws its own words from the design; these are the
	# fallback label and explanation, used wherever a key is rendered generically.
	"alvoraa_positions_profile_fields": ("Details a Positions reader may see",
		"Work facts, and three private details (date of birth, personal email, permanent address) that need a warning first. Pay, bank details and identity numbers cannot be chosen."),
	"alvoraa_positions_document_types": ("Document types shown on a person's profile",
		"Whoever can open the Positions page can open the file itself, for everyone in their own companies and branches."),
	"alvoraa_my_profile_fields": ("Details an employee may correct about themselves",
		"A photo is always on. These are the other details they may change."),
	"alvoraa_manager_sees_team_details": ("Personal details a manager may see about their team",
		"Phone, home address and emergency contact, and three private details that need a warning first. Only for people who report directly to them."),
	"alvoraa_leaver_confirm_role": ("Leaver notices are confirmed by",
		"Everyone with this role is told when a manager reports that someone left."),
	"alvoraa_payroll_role": ("New joiner payroll task goes to",
		"Everyone with this role, in the joiner's company, gets the task to set up attendance and bank details. Blank means the HR Managers of that company."),
	# PLAIN WORDS, not "retention" and "expiry". The two are easy to read as
	# the same thing - and were read that way once already - so each label says
	# what it actually decides.
	# PLAIN WORDS throughout. "Retention" and "expiry" were read as the same
	# thing once already, so each label says what it actually decides.
	"alvoraa_joiner_not_hired_days": ("How long we keep the details of someone who did not join",
		"In days, from when their invite was closed. Your own candidate record-keeping rules decide this. Between 180 and 365."),
	"alvoraa_joiner_backstop_days": ("How long an unactioned submission is kept at all",
		"In days, from when it arrived. Nothing is ever kept indefinitely, so this is the last word whatever state a submission is in."),
	"alvoraa_joiner_warn_days": ("Warn HR this many days after a submission arrives",
		"So the line above is a safety net rather than a surprise. Must be less than it."),
	"alvoraa_joiner_form_on": ("Ask new joiners for their details before day one",
		"Off by default. It opens the only page in this product a person without a login can write to."),
	"alvoraa_photo_in_emails": ("Include photographs in birthday and anniversary emails",
		"Off by default. Email is the one place a person cannot see, check or recall who received their picture."),
	"alvoraa_joiner_link_days": ("How long a joiner's sign-in works",
		"In days, counted from when HR makes it. Seven by default. Longer suits a joiner who starts next month."),
	# Slice 079. PLAIN WORDS again, and each says which surface it decides,
	# because "required" means two different things on the two screens.
	"alvoraa_joiner_fields": ("Details a new joiner is asked for",
		"Ships empty, so nothing is asked of anybody until you tick it. The same six details an employee may correct about themselves."),
	"alvoraa_joiner_required_fields": ("Details a joiner must fill in before they can send",
		"A subset of the line above. On the joiner's form, required stops the form being sent."),
	"alvoraa_my_profile_required_fields": ("Details you keep asking an employee for",
		"Marked Needed on their own page every visit. It never stops them saving - blocking would lock somebody out of correcting their own phone number."),
	"alvoraa_joiner_document_types": ("Documents a new joiner is asked to upload",
		"Ships empty, so no document is asked of anybody until you tick it. This does not change whose documents staff can open on a profile."),
	"alvoraa_joiner_required_documents": ("Documents a joiner must send",
		"A joiner cannot send the form without these. Anything ticked only as asked for is the joiner's choice."),
	"alvoraa_joiner_document_days": ("How long we keep a photograph of an identity card",
		"In days. Much shorter than the line above, because an identity document is not a candidate record. Between 30 and 60."),
	"alvoraa_employee_document_years": ("How long we keep an employee's documents after they leave",
		"In years, between 5 and 8. The system only counts who is past this. It deletes nothing."),
	"alvoraa_document_chase_on": ("Remind employees every day about documents they still owe",
		"0 is off, 1 is on. When on, each person who owes a document gets one reminder a day, naming the document type only. Starts off."),
	"alvoraa_leaver_seat_nightly_on": ("Empty the seats of people who have left, every night",
		"0 is off, 1 is on. When on, a person marked Left is taken out of their seats once their last day has passed (or if none is recorded), and the seats show as empty. A person who is still Active is never touched. Starts off. If someone is coming back, make them Active before giving them a seat."),
	"alvoraa_joiner_notice_text": ("What you tell a joiner before the first question",
		"Your own words: why you are asking, what you do with it, who to contact. A joiner cannot be asked anything until this is set."),
	"alvoraa_hr_contact_phone": ("A phone number a joiner can reach you on",
		"Yours, not ours. It is printed on every screen a joiner sees, and they cannot be asked anything until it is set."),
	"alvoraa_hr_contact_email": ("An email address a joiner can reach you on",
		"Yours, not ours. Either this or the phone number above is enough."),
}


def get(key):
	"""One setting, with its default when nobody has chosen."""
	if key not in DEFAULTS:
		frappe.throw(f"Unknown cover setting: {key}")
	raw = frappe.db.get_default(key)
	fallback = DEFAULTS[key]
	if raw in (None, ""):
		return fallback
	if isinstance(fallback, int) and not isinstance(fallback, bool):
		return cint(raw) if float(raw) == int(float(raw)) else flt(raw)
	return raw


def all_settings():
	return {k: get(k) for k in DEFAULTS}


@frappe.whitelist()
def get_cover_settings():
	"""What the Org Setup page renders: value, label and why it exists."""
	frappe.only_for(["HR Manager", "System Manager"])
	return [{
		"key": k,
		"value": get(k),
		"default": DEFAULTS[k],
		"label": LABELS[k][0],
		"help": LABELS[k][1],
	} for k in DEFAULTS]


@frappe.whitelist(methods=["POST"])  # ALV-513: a write; no GET link may change a setting
def set_cover_setting(key, value, warning_version=None, audience_shown=None):
	"""Change one. Refuses a key it does not know, so a typo in the front end
	cannot quietly create a setting nothing ever reads.

	`warning_version` is only read for the two visibility keys and the document-types key,
	when a tick adds a private detail or any new document type: it must equal `WARNING_VERSION`, which says
	the person saw the warning the panel shows now. `audience_shown` is the number
	the panel printed ("41 managers"); it must still be the true count, or nothing is saved."""
	if isinstance(key, str) and key in ACCESS_GRANTING:
		return _set_access_setting(key, value, warning_version, audience_shown)
	frappe.only_for(["HR Manager", "System Manager"])
	if key not in DEFAULTS:
		frappe.throw(f"Unknown cover setting: {key}")
	frappe.db.set_default(key, value)
	frappe.db.commit()
	return {"ok": True, "key": key, "value": get(key)}


def may_change_access_key(key):
	"""D25 and D26: the two visibility keys, and the document-types key for the Aadhaar and PAN
	images only (see `_set_access_setting`), also open to an HR Manager, so the person who decides
	what a reader may see is the one whose name the record carries. Every other access-granting
	key stays System Manager only."""
	roles = frappe.get_roles()
	return "System Manager" in roles or (key in VISIBILITY_KEYS + (POSITIONS_DOCS_KEY,) and "HR Manager" in roles)


def _set_access_setting(key, value, warning_version=None, audience_shown=None):
	"""A key that decides who sees whom (SEC-18).

	System Manager only, except the two visibility keys and the Positions
	document-types key, which an HR Manager may also change (D25, D32; see
	`may_change_access_key`). Anyone else is refused and logged. A real change writes a Version record in the same transaction as
	the change itself: who (owner), when (creation), which key, the old value and
	the new one. So there is never a change without its record. Version rows are
	not cleared by Log Settings, and only a System Manager can read them.
	"""
	from frappe import _
	from frappe.utils import cstr

	from hrms.alvoraa_hr_core.access import refuse

	endpoint = "alvoraa_org_structure.settings.set_cover_setting"
	rule = RULE_FOR_KEY.get(key, DEFAULT_RULE)
	if not may_change_access_key(key):
		refuse(
			_("Only an HR Manager or a System Manager can change who sees these details. "
			  "Ask your HR Manager to make this change.") if key in VISIBILITY_KEYS else
			_("Only a System Manager can switch the nightly emptying of leavers' seats on or off. "
			  "Ask your System Manager to make this change.") if key == "alvoraa_leaver_seat_nightly_on" else
			_("Only a System Manager can change who may see the org chart. "
			  "Ask your System Manager to make this change."),
			rule,
			endpoint,
			"DefaultValue",
			key,
		)

	# Slice 078 (078-SEC-1, 078-SEC-7): a list key may only ever name fields
	# from its own closed allow-list. REFUSED, not quietly dropped - "a setting
	# that silently does nothing is how a tenant comes to believe a field is
	# editable". The reader intersects again regardless, so a value written
	# straight into `DefaultValue` by some other route still produces nothing.
	if key in people_fields.LIST_KEYS:
		stray = people_fields.off_list(key, value)
		locked = [n for n in stray if n in people_fields.LOCKED_FIELDS]
		if locked:
			refuse(
				_("This cannot be shown yet. The page that would show it does not "
				  "yet respect your own pay locks. Nothing was saved."),
				rule, endpoint, "DefaultValue", key)
		if stray:
			refuse(
				_("These details cannot be chosen: {0}. Pay, bank details and "
				  "identity numbers are never shown or opened here. Nothing was "
				  "saved.").format(", ".join(stray)),
				rule,
				endpoint,
				"DefaultValue",
				key,
			)

	# The three retention numbers. Each is range-checked, and **there is no
	# "keep for ever" value to save** anywhere (078-PRIV-6, AC-131d): a blank is
	# refused rather than read as "never delete", which is the semantic the
	# check-in photo setting uses and the one thing counsel's September policy
	# rules out.
	# Slice 079 (079-SEC-1, AC-40). A "must fill in" list may only ever name a
	# detail that is actually ASKED FOR. Refused here, and intersected again at
	# every reader - the second half is the only one that survives a future UI,
	# and it is what makes AC-40's "that name is ignored" true however the value
	# reached `DefaultValue`.
	_REQUIRED_WITHIN = {
		"alvoraa_joiner_required_fields": "alvoraa_joiner_fields",
		"alvoraa_my_profile_required_fields": "alvoraa_my_profile_fields",
	}
	if key in _REQUIRED_WITHIN:
		asked = set(people_fields.allowed(
			_REQUIRED_WITHIN[key], frappe.db.get_default(_REQUIRED_WITHIN[key])))
		outside = tuple(sorted({v.strip() for v in cstr(value).split(",") if v.strip()}
		                       - asked))
		if outside:
			refuse(
				_("These cannot be compulsory, because they are not being asked "
				  "for at all: {0}. Add them to the list of details first.")
				.format(", ".join(outside)),
				rule,
				endpoint,
				"DefaultValue",
				key,
			)

	# Slice 089 (SEC-8, OPS-11). The role that is told when a manager reports a
	# leaver has to be one somebody holds, and few enough people hold it that
	# one tap writes a handful of rows. REFUSED with the reason, never saved.
	if key == "alvoraa_leaver_confirm_role":
		role = cstr(value).strip()
		holders = eligible_confirmers(role)
		if not holders:
			refuse(
				_("Nobody holds {0}, so nobody would be told. Pick a role that "
				  "someone holds. Nothing was saved.").format(role),
				rule, endpoint, "DefaultValue", key)
		if len(holders) > CONFIRMER_CAP:
			refuse(
				_("{0} is held by {1} people, and a leaver notice goes to each "
				  "of them. Pick a role held by {2} people or fewer. Nothing "
				  "was saved.").format(role, len(holders), CONFIRMER_CAP),
				rule, endpoint, "DefaultValue", key)

	_DAYS = {
		# counsel's own range
		"alvoraa_joiner_not_hired_days": (180, 365),
		"alvoraa_joiner_backstop_days": (1, 365),
		"alvoraa_joiner_warn_days": (1, 364),
		# Counsel's SECOND clock (ruling 4): an identity document goes much
		# sooner than the record. 30 to 60 days against 180 to 365, which is why
		# this is a second key and not a second reading of the first one.
		"alvoraa_joiner_document_days": (30, 60),
	}
	if key in _DAYS:
		low, high = _DAYS[key]
		raw = cstr(value).strip()
		if not raw.isdigit() or not (low <= int(raw) <= high):
			refuse(
				_("Give a number of days between {0} and {1}.").format(low, high),
				rule,
				endpoint,
				"DefaultValue",
				key,
			)
		# The warning has to come BEFORE the deletion it warns about, or it is
		# not a warning. Checked against what is stored, not against a default,
		# so changing either one in either order cannot leave them crossed.
		#
		# Only those two keys are in that relationship. The DOCUMENT clock has
		# no warning of its own: OQ-6 settled that HR is told AT the deletion,
		# because a pre-warning needs a second setting and a second stamp field
		# and HR already has legal hold and a visible row.
		if key in ("alvoraa_joiner_warn_days", "alvoraa_joiner_backstop_days"):
			warn = int(raw) if key == "alvoraa_joiner_warn_days" else cint(get("alvoraa_joiner_warn_days"))
			stop = int(raw) if key == "alvoraa_joiner_backstop_days" else cint(get("alvoraa_joiner_backstop_days"))
			if warn >= stop:
				refuse(
					_("The warning must come before the deletion: {0} days is not "
					  "less than {1}.").format(warn, stop),
					rule,
					endpoint,
					"DefaultValue",
					key,
				)

	if key == "alvoraa_employee_document_years":
		raw = cstr(value).strip()
		if not raw.isdigit() or not (5 <= int(raw) <= 8):
			refuse(_("Give a number of years between 5 and 8."), rule, endpoint, "DefaultValue", key)
	if key == "alvoraa_document_chase_on" and cstr(value).strip() not in ("0", "1"):
		refuse(_("Give 0 or 1 for whether the daily document reminder is switched on."),
		       rule, endpoint, "DefaultValue", key)
	if key == "alvoraa_leaver_seat_nightly_on":
		# Stored exactly as "0" or "1": the job runs only on "1", so what is saved must be what it reads.
		value = cstr(value).strip()
		if value not in ("0", "1"):
			refuse(_("Give 0 or 1 for whether leavers' seats are emptied every night."),
			       rule, endpoint, "DefaultValue", key)

	# The switch itself. 0 or 1, nothing else - a typo must not read as "on"
	# for the only page in this product a person without a login can write to.
	if key == "alvoraa_joiner_form_on" and cstr(value).strip() not in ("0", "1"):
		refuse(
			_("Give 0 or 1 for whether the joiner form is switched on."),
			rule,
			endpoint,
			"DefaultValue",
			key,
		)

	# A switch, so 0 or 1 and nothing else. A typo must not read as "on".
	if key == "alvoraa_photo_in_emails" and cstr(value).strip() not in ("0", "1"):
		refuse(
			_("Give 0 or 1 for whether photographs go into birthday and "
			  "anniversary emails."),
			rule,
			endpoint,
			"DefaultValue",
			key,
		)

	# How long an invite link works. A blank is refused rather than treated as
	# "for ever": a link with no expiry is the thing the whole token design is
	# there to avoid. 90 days is the ceiling - past that it is not an invite.
	if key == "alvoraa_joiner_link_days":
		raw = cstr(value).strip()
		if not raw.isdigit() or not (1 <= int(raw) <= 90):
			refuse(
				_("Give the number of days an invite link works, between 1 "
				  "and 90."),
				rule,
				endpoint,
				"DefaultValue",
				key,
			)

	old = cstr(frappe.db.get_default(key))
	new = cstr(value)
	# D26: an HR Manager who is not a System Manager may tick and un-tick the Aadhaar and PAN images
	# in the document-types key, and nothing else in it. Every other type stays as it was.
	if key == POSITIONS_DOCS_KEY and "System Manager" not in frappe.get_roles():
		mine = set(private_document_types())
		rest = lambda v: {x.strip() for x in cstr(v).split(",") if x.strip()} - mine
		if rest(old) != rest(new):
			refuse(
				_("You can tick or un-tick the Aadhaar and PAN images here. Other document types are "
				  "changed by a System Manager. Nothing was saved."),
				rule, endpoint, "DefaultValue", key)
	record = {"changed": [[key, old, new]]}
	if (key in VISIBILITY_KEYS or key == POSITIONS_DOCS_KEY) and old != new:
		added = private_added(key, old, new)
		# D39: every other newly ticked document type gets the generic warning too.
		others = other_documents_added(key, old, new)
		if added or others:
			if cstr(warning_version) != WARNING_VERSION:
				refuse(
					_("Read the warning on this card, then save again. Nothing was saved."),
					rule, endpoint, "DefaultValue", key)
			# AC-51: the person agreed to a number. If it moved while they read, they have not
			# agreed to this one. No number sent is refused too (fail closed).
			if cstr(audience_shown).strip() != cstr(audience_count(key)):
				refuse(
					_("The number of people who would see this changed while you were reading. "
					  "The warning now shows the new number. Nothing was saved."),
					rule, endpoint, "DefaultValue", key)
			# Counted HERE, now, and never taken from the browser: this is the legal
			# record of who could see what the day it was chosen.
			# private_added stays the recognised (named) ones, so the standing line keeps reading
			# who chose them; other_added is the rest, which got the generic warning (D39).
			record.update({"private_added": added, "other_added": others,
			               "warning_version": WARNING_VERSION, "audience": audience_for(key)})
	if old != new:
		frappe.get_doc({
			"doctype": "Version",
			"ref_doctype": "DefaultValue",
			"docname": key,
			"data": frappe.as_json(record, indent=None, separators=(",", ":")),
		}).insert(ignore_permissions=True)  # Version has no create permission for anyone; Frappe writes its own the same way
		frappe.db.set_default(key, new)
		_log_access_change(endpoint, key, rule)
	frappe.db.commit()
	return {"ok": True, "key": key, "value": get(key)}


# ── slice 089: who confirms a leaver a manager reports ───────────────────────

# The roles that can actually save an Employee as Left. A copy of
# `alvoraa_portal.employee_field_rights.LEVEL_2_WRITERS` on purpose: this app
# must not import the portal for a rule (a guarded import that fails open is
# not a control). A test pins the two together.
LEAVER_WRITERS = ("HR User", "HR Manager", "System Manager")
# Roles every login holds or that mean nobody in particular.
BROAD_ROLES = ("Guest", "All", "Administrator", "Desk User", "Employee",
               "Employee Self Service")
# One report writes one ToDo per confirmer, inside the one request (OPS-11).
CONFIRMER_CAP = 10
CONFIRM_ROLE_KEY = "alvoraa_leaver_confirm_role"


# ── slice 100: how many people a visibility tick reaches ───────────────────

VISIBILITY_KEYS = ("alvoraa_manager_sees_team_details", "alvoraa_positions_profile_fields")

# D26. The Aadhaar and PAN images are a private detail of the Positions door, ticked either in
# the Positions dialog or in the document picker. ONE stored value (the document-types key)
# holds both, so the two controls cannot disagree. A type counts as Aadhaar or PAN by its name.
POSITIONS_DOCS_KEY = "alvoraa_positions_document_types"
_PRIVATE_DOC_NAME = re.compile(r"aadhaar|aadhar|(?<![a-z])pan(?![a-z])", re.I)


def private_document_types():
	"""The tenant's own Employee Document Types that are an Aadhaar or a PAN image."""
	names = frappe.get_all("Employee Document Type", pluck="name", limit_page_length=0)
	return sorted(n for n in names if _PRIVATE_DOC_NAME.search(n))


def _split(v):
	return {x.strip() for x in cstr(v).split(",") if x.strip()}


def other_documents_added(key, old, new):
	"""D39: document types a save would newly show that we do NOT recognise as Aadhaar or PAN.
	They get the generic warning, because we do not know what they hold."""
	if key != POSITIONS_DOCS_KEY:
		return []
	return sorted((_split(new) - _split(old)) - set(private_document_types()))


def private_added(key, old, new):
	"""The private details a save would newly show. The same sentence for every door."""
	if key == POSITIONS_DOCS_KEY:
		return sorted((_split(new) - _split(old)) & set(private_document_types()))
	return sorted((set(people_fields.allowed(key, new)) - set(people_fields.allowed(key, old)))
	              & set(people_fields.PRIVATE_FIELDS))
# Bump when the warning on the card changes, so the record says which wording
# the person agreed to. Only the panel knows the wording; the server knows the version.
WARNING_VERSION = "100-2"
POSITION = "Alvoraa Position"


def position_readers(with_users=False):
	"""Who can open the Positions page: how many PEOPLE, and which roles.

	Counts enabled Users, excluding `Administrator` and `Guest`, and it comes
	from the server - a figure worked out in a browser is a figure a browser can
	be wrong about. (Moved here from `alvoraa_portal.people_settings` in slice 100:
	the setter that writes the record lives in this app and must not import the portal.)
	"""
	roles = sorted({r.role for r in frappe.get_all(
		"Custom DocPerm", filters={"parent": POSITION, "read": 1}, fields=["role"],
		limit_page_length=0)})
	if not roles:
		# Frappe ignores the SHIPPED rows entirely once any custom row exists
		# for a doctype, and uses them when none does.
		roles = sorted({r.role for r in frappe.get_all(
			"DocPerm", filters={"parent": POSITION, "read": 1}, fields=["role"],
			limit_page_length=0)})
	if not roles:
		return {"people": 0, "roles": [], **({"users": []} if with_users else {})}
	users = {r.parent for r in frappe.get_all(
		"Has Role", filters={"role": ("in", roles), "parenttype": "User"},
		fields=["parent"], limit_page_length=0)}
	users -= {"Administrator", "Guest"}
	if not users:
		return {"people": 0, "roles": roles, **({"users": []} if with_users else {})}
	live = frappe.get_all("User", filters={"name": ("in", list(users)), "enabled": 1},
	                      pluck="name", limit_page_length=0)
	return {"people": len(live), "roles": roles, **({"users": live} if with_users else {})}


REACH_READER_CAP = 100


def position_reach():
	"""The most people any ONE Positions reader can open: Active employees inside that reader's own
	company and branch scope. Readers' scopes are read in bulk and readers who share a scope are counted
	once, so it is a handful of queries however many readers there are (measured 93 readers: see the
	implementation notes). Past REACH_READER_CAP readers it returns None and the panel prints no figure
	rather than a guess. Readers' scopes differ, so this is an upper bound ("up to N"), never "all N"."""
	from hrms.alvoraa_hr_core.access import permitted_employee_filters_many

	users = position_readers(with_users=True).get("users") or []
	if len(users) > REACH_READER_CAP:
		return None
	scopes = {frappe.as_json(f, indent=None): f for f in permitted_employee_filters_many(users).values()}
	best = 0
	for f in scopes.values():
		best = max(best, frappe.db.count("Employee", {**f, "status": "Active"}))
	return best


def manager_audience():
	"""How many managers a manager tick reaches, and how many people report to them (spec 7.5).

	A manager is an Active employee with an enabled login (no login, no team card) whom at least one
	other Active employee reports to. A manager who has left, or whose login is off, is not counted and
	neither are the people who report to them. The figure comes from the server, never the browser."""
	rows = frappe.get_all("Employee", filters={"status": "Active", "reports_to": ["is", "set"]},
	                      fields=["name", "reports_to"], limit_page_length=0)
	rows = [r for r in rows if r.reports_to != r.name]
	managers = {r.reports_to for r in rows}
	if not managers:
		return {"managers": 0, "reports": 0}
	users = {m.name: m.user_id for m in frappe.get_all(
		"Employee", filters={"name": ["in", list(managers)], "status": "Active", "user_id": ["is", "set"]},
		fields=["name", "user_id"], limit_page_length=0)}
	enabled = set(frappe.get_all("User", filters={"name": ["in", list(set(users.values()))], "enabled": 1},
	                             pluck="name", limit_page_length=0)) if users else set()
	counted = {m for m, u in users.items() if u in enabled}
	return {"managers": len(counted), "reports": sum(1 for r in rows if r.reports_to in counted)}


def audience_count(key):
	"""The one number a warning panel prints for this key: managers, or people."""
	a = audience_for(key)
	return a["managers"] if key == "alvoraa_manager_sees_team_details" else a["people"]


def audience_for(key):
	return manager_audience() if key == "alvoraa_manager_sees_team_details" else position_readers()


@frappe.whitelist()
def get_visibility_warning(key=None):
	"""What the warning card needs: its version and who it would reach now.
	HR Manager or System Manager, like the setting (D25)."""
	from frappe import _

	if key not in VISIBILITY_KEYS + (POSITIONS_DOCS_KEY,):
		frappe.throw(_("Unknown setting."), frappe.ValidationError)
	if not may_change_access_key(key):
		frappe.throw(_("Only an HR Manager or a System Manager can change who sees these details."), frappe.PermissionError)
	aud = dict(audience_for(key))
	if key != "alvoraa_manager_sees_team_details":
		aud["reach"] = position_reach()
	return {"warning_version": WARNING_VERSION, "audience": aud,
	        "private_fields": list(people_fields.PRIVATE_FIELDS)}


def confirm_role():
	return cstr(get(CONFIRM_ROLE_KEY)).strip() or "HR Manager"


def payroll_role():
	"""The role that gets a new joiner's payroll task (slice 189), or "" when it is the HR
	Managers. A broad role (Employee, Guest, ...) or one that does not exist is the same as
	blank: it falls back to HR Managers, so a typo never hands the task to everybody."""
	role = cstr(get("alvoraa_payroll_role")).strip()
	if not role or role in BROAD_ROLES or not frappe.db.exists("Role", role):
		return ""
	return role


def eligible_confirmers(role):
	"""Enabled users who hold `role` AND a role that can save Left. Three
	reads, whatever the headcount; a broad or unknown role gives nobody.
	Company scope is applied by the caller, per person reported."""
	if not role or role in BROAD_ROLES or not frappe.db.exists("Role", role):
		return []
	holders = frappe.get_all("Has Role", filters={"role": role, "parenttype": "User"},
	                         pluck="parent", limit_page_length=0)
	holders = [u for u in set(holders) if u not in ("Administrator", "Guest")]
	if not holders:
		return []
	enabled = frappe.get_all("User", filters={"name": ("in", holders), "enabled": 1},
	                         pluck="name", limit_page_length=0)
	if not enabled:
		return []
	writers = frappe.get_all("Has Role", filters={"role": ("in", LEAVER_WRITERS),
	                                              "parenttype": "User",
	                                              "parent": ("in", enabled)},
	                         pluck="parent", limit_page_length=0)
	return sorted(set(writers))


def _log_access_change(endpoint, key, rule=DEFAULT_RULE):
	"""The same JSON line shape as a refusal, so one grep finds both. The key
	only - the old and new values are in the Version record."""
	import json

	try:
		# ALV-391: through the helper, or the line is written at a level the
		# logger throws away. See hrms.alvoraa_hr_core.access.security_logger.
		from hrms.alvoraa_hr_core.access import security_logger
		security_logger().warning(json.dumps({
			"event": "changed",
			"at": str(frappe.utils.now_datetime()),
			"user": frappe.session.user,
			"endpoint": endpoint,
			"doctype": "DefaultValue",
			"name": key,
			"rule": rule,
		}))
	except Exception:
		pass


# ── cover that has quietly become permanent ──────────────────────────────────

@frappe.whitelist()
def long_running_cover():
	"""Cover that has outlasted what this organisation considers temporary.

	This is the one that matters. The failure is not somebody at 130% on day
	one - that was a decision. It is nobody noticing on day two hundred, by
	which point a person has been doing two jobs for most of a year and nobody
	ever revisited it.

	So the useful number is not the load, it is HOW LONG it has been true.
	"""
	frappe.only_for(["HR Manager", "HR User", "System Manager"])
	limit = cint(get("alvoraa_cover_max_days"))
	today = frappe.utils.nowdate()

	out = []
	for row in frappe.get_all(
			"Alvoraa Position Assignment",
			filters={"assignment_type": ("!=", "Permanent"),
			         "from_date": ("<=", today)},
			fields=["name", "employee", "employee_name", "position", "weight",
			        "assignment_type", "from_date", "to_date", "covering_for"]):
		if row.to_date and str(row.to_date) < today:
			continue
		days = frappe.utils.date_diff(today, row.from_date)
		if days < limit:
			continue
		out.append({
			**row,
			"days": days,
			"over_by": days - limit,
			# What somebody actually decides between.
			"ends_on": row.to_date or "open-ended",
		})

	out.sort(key=lambda r: -r["days"])
	return {"limit_days": limit, "cover": out, "count": len(out)}


def alert_on_long_cover():
	"""Daily. Writes nothing and blocks nothing - it puts the list where HR
	will see it, which is the whole intervention."""
	found = long_running_cover.__wrapped__() if hasattr(long_running_cover, "__wrapped__") \
		else long_running_cover()
	if not found["count"]:
		return
	frappe.log_error(
		title=f"Cover running longer than {found['limit_days']} days",
		message="\n".join(
			f"{c['employee_name']} covering {c['position']} for {c['days']} days "
			f"({c['assignment_type']}, ends {c['ends_on']})" for c in found["cover"]))
	return found
