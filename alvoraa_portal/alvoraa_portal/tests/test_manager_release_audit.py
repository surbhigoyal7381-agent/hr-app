"""Audit, 6 Dec 2026: "Until the manager has submitted, the employee shouldn't be
able to see anything the manager has entered."

"Manager has submitted" = the review moves from Manager Review to Employee Final
Review (submit_manager_review). Before that, and again after a send-back to
Employee Review, nothing the manager typed may reach the employee.

How it proves it. The manager (and invited reviewer, and HR) write a marker
string, or a distinctive rating, into every field they can fill, through the
real endpoints. Then, at each stage, the employee calls every function and
REST/desk read they can reach, and the raw JSON - including the text of any
refusal - is searched for the markers. A marker found where the rule says it
must not be is a leak.

Two kinds of marker:
  RELEASED  may appear from Employee Final Review on (the rule allows it)
  NEVER     must not reach the employee at any stage

Known leaks found by this audit are listed in KNOWN_LEAKS and pinned by their
own expected-failure tests, so the sweep stays useful for everything else and a
fix shows up as an "unexpected success". Each needs the product owner's decision
(docs/slices/097-role-jd-kras-appraisal/06c-manager-release-audit.md).

Synthetic people and records only, tagged S010D.
"""

import json
import unittest
from unittest.mock import patch

import frappe

from alvoraa_portal.tests.test_review_copies_010d import _row_for
from alvoraa_portal.tests.test_review_screens_010d import _Screens

RELEASED_STAGES = ("Employee Final Review", "HR Review", "Completed")

# marker -> kind
MARKERS = {
	"MGRMARK-ITEM-COMMENT": "released",
	"4.37": "released",                    # manager item rating
	"3.73": "released",                    # overall rating
	"MGRMARK-FEEDBACK": "released",
	"MGRMARK-REMOVAL-REASON": "released",
	"MGRMARK-TITLE": "released",           # item renamed by the manager inside the review
	"MGRMARK-ACTION-ITEM": "released",
	"MGRMARK-FORWARD-PLAN": "released",
	"REVMARK-COMMENT": "released",         # invited reviewer, shown only if the manager ticks it
	"4.11": "released",                    # HR calibrated rating (replaces overall at HR Review)
	"MGRMARK-INTERNAL-NOTES": "never",
	"MGRMARK-POTENTIAL-COMMENT": "never",
	"1.93": "never",                       # item potential
	"2.71": "never",                       # overall potential
	"REVMARK-PAGE-COMMENT": "never",
	"HRMARK-CALIBRATION": "never",
}
# The send-back reason is meant for the employee; reported, never a leak.
RETURN_REASON = "MGRMARK-RETURN-REASON"

# Keys that carry a manager's judgement. A truthy value under one of them, in a
# response to the employee before release, is a leak even without a marker.
JUDGEMENT_KEYS = {
	"manager_rating", "manager_comment", "overall_rating", "final_score", "total_score",
	"avg_feedback_score", "manager_feedback", "invited_reviewer_comments", "manager_rated_by",
	"overall_rated_by", "removed_by",
}
NEVER_KEYS = {
	"potential_rating", "potential_comment", "potential_category", "avg_potential_rating",
	"manager_internal_notes", "calibration_notes",
}

# (marker, path) pairs this audit found leaking before release (first run,
# 6 Dec 2026). Each one is a decision for the product owner; each is pinned by
# an expected-failure test below, so a fix shows up as an unexpected success.
KNOWN_LEAKS = {
}


# ALV-589 slice A only: once the manager has submitted, the renamed title is part of
# what the employee was given, so after the HR send-back (sweeps 6 and 7) it stays.
# Slice C replaces this with the full rule for what stays after a send-back.
KEPT_AFTER_SUBMIT = {
	("MGRMARK-TITLE", "pa.get_my_review"),
	("MGRMARK-TITLE", "growth_api.get_self_review"),
	("MGRMARK-TITLE", "pa.get_cycle_items"),
}


def _walk(obj, path=""):
	if isinstance(obj, dict):
		for k, v in obj.items():
			yield k, v
			yield from _walk(v)
	elif isinstance(obj, (list, tuple)):
		for v in obj:
			yield from _walk(v)


class _Audit(_Screens):
	def _subject_calls(self, r):
		import alvoraa_portal.goals_api as ga
		import alvoraa_portal.growth_api as gr
		import alvoraa_portal.home_api as home
		import alvoraa_portal.hr_api as hr
		import alvoraa_portal.kra_api as kra
		import alvoraa_portal.my_profile as mp
		import alvoraa_portal.performance_api as pa
		from frappe import client
		from frappe.desk import reportview
		from frappe.desk.form import load
		from frappe.www import printview

		ap, cycle, me = r.ap, r.cycle, self.subject
		ext_dt = "Alvoraa Appraisal Extension"

		def getdoc(doctype):
			def run():
				frappe.local.response = frappe._dict(docs=[])
				load.getdoc(doctype, ap)
				return list(frappe.local.response.get("docs") or [])
			return run

		def report(doctype, fields):
			def run():
				frappe.local.form_dict = frappe._dict(
					doctype=doctype, fields=json.dumps(fields), filters=json.dumps({"name": ap}))
				return reportview.get()
			return run

		return [
			# performance_api - the employee's own review paths
			("pa.get_performance_context", lambda: pa.get_performance_context()),
			("pa.get_my_kpis", lambda: pa.get_my_kpis(cycle)),
			("pa.get_my_appraisal", lambda: pa.get_my_appraisal(cycle)),
			("pa.list_appraisals", lambda: pa.list_appraisals(cycle)),
			("pa.get_appraisals", lambda: pa.get_appraisals(cycle)),
			("pa.get_appraisal", lambda: pa.get_appraisal(ap)),
			("pa.get_appraisal_extension", lambda: pa.get_appraisal_extension(ap)),
			("pa.get_my_appraisals", lambda: pa.get_my_appraisals()),
			("pa.get_my_review", lambda: pa.get_my_review(ap)),
			("pa.get_available_for_review", lambda: pa.get_available_for_review(ap)),
			("pa.get_employee_final_review", lambda: pa.get_employee_final_review(ap)),
			("pa.get_cycle_items", lambda: pa.get_cycle_items(cycle)),
			("pa.get_team_reviews", lambda: pa.get_team_reviews(cycle)),
			("pa.get_team_kpis", lambda: pa.get_team_kpis(cycle)),
			("pa.get_performance_tree", lambda: pa.get_performance_tree(cycle)),
			("pa.get_upward_feedback_received", lambda: pa.get_upward_feedback_received(cycle)),
			("pa.get_review_settings", lambda: pa.get_review_settings()),
			("pa.get_rating_scales", lambda: pa.get_rating_scales()),
			# performance_api - manager / reviewer / HR paths, called by the employee
			("pa.get_manager_review(manager)", lambda: pa.get_manager_review(ap, view="manager")),
			("pa.get_manager_review(hr)", lambda: pa.get_manager_review(ap, view="hr")),
			("pa.get_reviewer_view", lambda: pa.get_reviewer_view(ap)),
			("pa.get_team_appraisal(self)", lambda: pa.get_team_appraisal(me, cycle)),
			("pa.suggest_ratings(self)", lambda: pa.suggest_ratings(me, cycle)),
			("pa.get_cycle_config", lambda: pa.get_cycle_config(cycle)),
			("pa.hr_list_appraisals", lambda: pa.hr_list_appraisals(cycle)),
			("pa.hr_cycle_summary", lambda: pa.hr_cycle_summary(cycle)),
			("pa.hr_list_kpis", lambda: pa.hr_list_kpis(cycle, me)),
			("pa.export_cycle_kpis_csv", lambda: pa.export_cycle_kpis_csv(cycle)),
			("pa.get_calibration_overview", lambda: pa.get_calibration_overview(cycle)),
			("pa.get_calibration_note", lambda: pa.get_calibration_note(ap)),
			("pa.get_calibration_matrix", lambda: pa.get_calibration_matrix(cycle)),
			("pa.get_calibration_signoff", lambda: pa.get_calibration_signoff(cycle)),
			# other portal modules that read the review or the appraisal
			("growth_api.get_growth", lambda: gr.get_growth()),
			("growth_api.get_self_review", lambda: gr.get_self_review(ap)),
			("goals_api.get_appraisal_data", lambda: ga.get_appraisal_data()),
			("goals_api.get_my_goals", lambda: ga.get_my_goals()),
			("home_api.get_home", lambda: home.get_home()),
			("kra_api.get_my_kras", lambda: kra.get_my_kras()),
			("hr_api.get_employee_scorecard(self)", lambda: hr.get_employee_scorecard(me)),
			("my_profile.get_my_role", lambda: mp.get_my_role()),
			# Frappe's generic REST and desk reads
			("client.get Appraisal", lambda: client.get("Appraisal", ap)),
			("client.get Extension", lambda: client.get(ext_dt, ap)),
			("client.get_list Appraisal", lambda: client.get_list("Appraisal", fields=["*"])),
			("client.get_list Extension", lambda: client.get_list(ext_dt, fields=["*"])),
			("client.get_list Review Item", lambda: client.get_list(
				"Alvoraa Review Item", fields=["*"], parent=ext_dt)),
			("client.get_list Action Item", lambda: client.get_list(
				"Appraisal Action Item", fields=["*"], parent=ext_dt)),
			("client.get_value Extension", lambda: client.get_value(
				ext_dt, ["manager_feedback", "manager_internal_notes", "overall_rating"], ap)),
			("client.get_list Version", lambda: client.get_list(
				"Version", fields=["*"], filters={"ref_doctype": ["in", [ext_dt, "Appraisal", "Alvoraa Review Item"]]})),
			("client.get_list Comment", lambda: client.get_list(
				"Comment", fields=["*"], filters={"reference_doctype": ["in", [ext_dt, "Appraisal"]]})),
			("desk getdoc Appraisal", getdoc("Appraisal")),
			("desk getdoc Extension", getdoc(ext_dt)),
			("reportview Extension", report(ext_dt, ["name", "manager_feedback", "overall_rating"])),
			("reportview Appraisal", report("Appraisal", ["name", "final_score", "total_score"])),
			("print Extension", lambda: printview.get_html_and_style(ext_dt, ap)),
			("print Appraisal", lambda: printview.get_html_and_style("Appraisal", ap)),
		]

	def _status(self, ap):
		return frappe.db.get_value("Alvoraa Appraisal Extension", ap, "review_status")

	def _sweep(self, r, label):
		"""Run every employee path; return (leaks, refused, texts).

		leaks:   (label, path, what) for each marker or key the rule forbids here
		refused: paths that raised, by name
		"""
		stage = self._status(r.ap)
		released = stage in RELEASED_STAGES
		show_reviewers = frappe.db.get_value("Alvoraa Appraisal Extension", r.ap, "reviewer_comments_visible")
		leaks, refused, texts = [], [], {}
		self._as(self.subject_user)
		try:
			for path, call in self._subject_calls(r):
				frappe.local.form_dict = frappe._dict()
				frappe.local.response = frappe._dict(docs=[])
				try:
					out = call()
					text = json.dumps(out, default=str)
				except Exception as e:      # a refusal: its words are searched too
					frappe.db.rollback()
					out = None
					text = f"REFUSED {type(e).__name__}: {e}"
					refused.append(path)
				texts[path] = text
				for marker, kind in MARKERS.items():
					if marker not in text:
						continue
					if kind == "never":
						leaks.append((label, path, marker))
					elif not released:
						leaks.append((label, path, marker))
					elif marker.startswith("REVMARK") and not show_reviewers:
						leaks.append((label, path, marker))
				for key, value in _walk(out):
					if key in NEVER_KEYS and value not in (None, "", 0, 0.0, [], {}):
						leaks.append((label, path, f"key:{key}"))
					elif key in JUDGEMENT_KEYS and not released and value not in (None, "", 0, 0.0, [], {}):
						leaks.append((label, path, f"key:{key}"))
		finally:
			frappe.set_user("Administrator")
		return leaks, refused, texts

	def _subject_item_names(self, ap):
		import alvoraa_portal.performance_api as pa

		self._as(self.subject_user)
		try:
			page = pa.get_my_review(ap)
		finally:
			frappe.set_user("Administrator")
		names = set()
		for g in page["goals"]:
			names.add(g["name"])
			names.update(k["name"] for k in g.get("kpis") or [])
		names.update(k["name"] for k in page["standalone_kpis"])
		names.update(k["name"] for k in page["removed_items"])
		return names

	def _run_flow(self):
		"""The whole review, with the manager, a reviewer and HR writing markers.

		Returns (r, sweeps, notes): sweeps is a list of (label, leaks, refused, texts).
		"""
		import alvoraa_portal.performance_api as pa

		mails = []
		real_sendmail = frappe.sendmail

		def record(*args, **kwargs):
			mails.append(kwargs)
			return real_sendmail(*args, **kwargs)

		self._mail = patch("frappe.sendmail", side_effect=record)
		self._mail.start()
		self.addCleanup(self._mail.stop)

		r = self._review(status="Employee Review")
		ext = self._ext(r.ap)
		goal_row = _row_for(ext, r.goal).name
		rated_row = _row_for(ext, r.under).name
		removed_row = _row_for(ext, r.alone).name
		sweeps = []

		def sweep(label):
			leaks, refused, texts = self._sweep(r, label)
			sweeps.append((label, self._status(r.ap), leaks, refused, texts))

		baseline = self._subject_item_names(r.ap)
		sweep("1 Employee Review, before the manager writes")

		# The employee rates the item the manager will remove, so the copy is kept
		# with its reason (an unrated copy is discarded under the default setting,
		# and its reason would then never be stored at all).
		self._as(self.subject_user)
		pa.save_review_item_rating(r.ap, removed_row, 3)
		frappe.set_user("Administrator")
		# The employee sends the self-review (status set directly; the self-review
		# endpoint itself is not under audit here).
		self._set_status(r.ap, "Manager Review")

		# ── The manager writes everything they can, during Manager Review ──
		self._as(self.manager_user)
		pa.save_review_item_rating(r.ap, rated_row, 4.37, "MGRMARK-ITEM-COMMENT",
		                           potential_rating=1.93, potential_comment="MGRMARK-POTENTIAL-COMMENT")
		pa.save_review_item_definition(r.ap, goal_row, title="MGRMARK-TITLE goal renamed by manager")
		pa.remove_review_item(r.ap, removed_row, reason="MGRMARK-REMOVAL-REASON", acknowledge=1)
		pa.save_manager_review(r.ap, manager_feedback="MGRMARK-FEEDBACK draft",
		                       manager_internal_notes="MGRMARK-INTERNAL-NOTES", overall_rating=3.73,
		                       potential_rating=2.71)
		pa.add_action_item(r.ap, "MGRMARK-ACTION-ITEM")
		pa.save_forward_planning(r.ap, "MGRMARK-FORWARD-PLAN")
		pa.invite_reviewer(r.ap, self.stranger, json.dumps(["past-objectives"]))
		self._as(self.stranger_user)
		pa.submit_reviewer_comments(r.ap, "REVMARK-COMMENT", json.dumps({"past-objectives": "REVMARK-PAGE-COMMENT"}))
		frappe.set_user("Administrator")

		sweep("2 Manager Review, manager has saved but not submitted")
		vanished_mr = baseline - self._subject_item_names(r.ap)

		# ── Send-back by the manager ──
		self._as(self.manager_user)
		pa.return_for_revision(r.ap, RETURN_REASON)
		frappe.set_user("Administrator")
		sweep("3 Employee Review, after the MANAGER sent it back")
		vanished_er = baseline - self._subject_item_names(r.ap)

		# Re-sent; the manager submits.
		self._set_status(r.ap, "Manager Review")
		self._as(self.manager_user)
		pa.submit_manager_review(r.ap, manager_feedback="MGRMARK-FEEDBACK final",
		                         manager_internal_notes="MGRMARK-INTERNAL-NOTES", overall_rating=3.73,
		                         potential_rating=2.71, reviewer_comments_visible=1)
		frappe.set_user("Administrator")
		sweep("4 Employee Final Review (released)")

		self._as(self.subject_user)
		pa.acknowledge_final_review(r.ap)
		self._as(self.hr_user)
		pa.save_calibration_note(r.ap, "HRMARK-CALIBRATION", calibrated_rating=4.11)
		frappe.set_user("Administrator")
		sweep("5 HR Review (released, calibrated)")

		# ── Send-back by HR ──
		self._as(self.hr_user)
		pa.return_for_revision(r.ap, RETURN_REASON)
		frappe.set_user("Administrator")
		sweep("6 Employee Review, after HR sent it back")
		vanished_hr = baseline - self._subject_item_names(r.ap)

		# Every manager field is now filled; force the earliest stage too.
		self._set_status(r.ap, "Not Started")
		sweep("7 Not Started (forced, all manager fields filled)")

		# Round two to completion.
		self._set_status(r.ap, "Manager Review")
		self._as(self.manager_user)
		pa.submit_manager_review(r.ap, manager_feedback="MGRMARK-FEEDBACK final",
		                         manager_internal_notes="MGRMARK-INTERNAL-NOTES", overall_rating=3.73,
		                         potential_rating=2.71, reviewer_comments_visible=1)
		self._as(self.subject_user)
		pa.acknowledge_final_review(r.ap)
		self._as(self.hr_user)
		pa.advance_review_status(r.ap)
		frappe.set_user("Administrator")
		sweep("8 Completed")

		to_subject = [m for m in mails if self.subject_user in (m.get("recipients") or [])]
		mail = json.dumps(to_subject, default=str)
		notes = frappe._dict(vanished_mr=vanished_mr, vanished_er=vanished_er, vanished_hr=vanished_hr,
		                     removed_row=removed_row, emails=len(to_subject), all_mails=len(mails), mail=mail)
		return r, sweeps, notes


class TestManagerEntriesStayHiddenUntilSubmit(_Audit):
	def test_no_manager_entry_reaches_the_employee_before_submit_except_the_known_leaks(self):
		r, sweeps, notes = self._run_flow()

		every = []
		for label, stage, leaks, refused, _texts in sweeps:
			print(f"\n[{label}] stage={stage} calls={len(self._subject_calls(r))} refused={len(refused)}")
			for path in refused:
				print(f"  refused {path}: {_texts[path][:110]}")
			for leak in sorted(set(leaks)):
				print(f"  LEAK {leak[1]} -> {leak[2]}")
			every.extend(leaks)

		print(f"\nremoved item vanished from the employee's list: MR={sorted(notes.vanished_mr)} "
		      f"ER-after-manager={sorted(notes.vanished_er)} ER-after-HR={sorted(notes.vanished_hr)}")
		print(f"emails sent: {notes.all_mails}; to the employee: {notes.emails}; markers in them: "
		      f"{sorted(m for m in list(MARKERS) + [RETURN_REASON] if m in notes.mail)}")

		# The sweep must actually observe something: the released stages must show
		# the manager's feedback, or "0 leaks" would mean nothing.
		released_texts = " ".join(t for label, stage, _l, _r, texts in sweeps
		                          if stage == "Employee Final Review" for t in texts.values())
		self.assertIn("MGRMARK-FEEDBACK", released_texts, "the oracle never saw a released marker")
		self.assertIn("MGRMARK-ITEM-COMMENT", released_texts)
		self.assertIn("MGRMARK-REMOVAL-REASON", released_texts)
		self.assertIn("REVMARK-COMMENT", released_texts)
		# And every NEVER marker really was stored, so its absence means something.
		ext = self._ext(r.ap)
		stored = json.dumps(ext.as_dict(), default=str)
		for marker, kind in MARKERS.items():
			if kind == "never":
				self.assertIn(marker, stored, f"{marker} was never stored; the check proves nothing")

		unexpected = sorted({(path, what, label) for label, path, what in every
		                     if (what, path) not in KNOWN_LEAKS
		                     and not ((what, path) in KEPT_AFTER_SUBMIT and label[:2] in ("6 ", "7 "))})
		self.assertEqual(unexpected, [], "manager entries reached the employee:\n" +
		                 "\n".join(f"{p} -> {w}   [{l}]" for p, w, l in unexpected))

		# No email to the employee carries a manager marker before release.
		for marker, kind in MARKERS.items():
			if kind == "never":
				self.assertNotIn(marker, notes.mail, f"{marker} reached the employee by email")


class TestKnownLeaksBeforeSubmit(_Audit):
	"""One small case per leak, each stating the rule. They fail today (expected);
	when a leak is closed its test passes and unittest reports an unexpected
	success, so the decorator and the KNOWN_LEAKS row must then be removed."""

	def _in_manager_review(self):
		r = self._review(status="Employee Review")
		self._set_status(r.ap, "Manager Review")
		return r, self._ext(r.ap)

	def _subject_text(self, call):
		self._as(self.subject_user)
		try:
			return json.dumps(call(), default=str)
		finally:
			frappe.set_user("Administrator")

	def test_L1_manager_definition_change_is_hidden_until_submit(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, _row_for(ext, r.goal).name, title="MGRMARK-L1")
		frappe.set_user("Administrator")
		self.assertNotIn("MGRMARK-L1", self._subject_text(lambda: pa.get_my_review(r.ap)))

	def test_L2_manager_action_item_is_hidden_until_submit(self):
		import alvoraa_portal.performance_api as pa

		r, _ext = self._in_manager_review()
		self._as(self.manager_user)
		pa.add_action_item(r.ap, "MGRMARK-L2")
		frappe.set_user("Administrator")
		self.assertNotIn("MGRMARK-L2", self._subject_text(lambda: pa.get_appraisal_extension(r.ap)))

	def test_L3_manager_forward_planning_is_hidden_until_submit(self):
		import alvoraa_portal.performance_api as pa

		r, _ext = self._in_manager_review()
		self._as(self.manager_user)
		pa.save_forward_planning(r.ap, "MGRMARK-L3")
		frappe.set_user("Administrator")
		self.assertNotIn("MGRMARK-L3", self._subject_text(lambda: pa.get_appraisal_extension(r.ap)))

	def test_L4_manager_removal_does_not_change_the_employees_list_until_submit(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		before = self._subject_item_names(r.ap)
		self._as(self.manager_user)
		pa.remove_review_item(r.ap, _row_for(ext, r.alone).name, reason="why", acknowledge=1)
		frappe.set_user("Administrator")
		self.assertEqual(self._subject_item_names(r.ap), before)


class TestAlv589ManagerEntriesAreHeldBackAndThenReleased(_Audit):
	"""ALV-589 slice A: what the employee reads before the manager submits, and
	that it all arrives, once, when the manager submits."""

	def _subject_page(self, ap):
		import alvoraa_portal.performance_api as pa

		self._as(self.subject_user)
		try:
			return pa.get_my_review(ap)
		finally:
			frappe.set_user("Administrator")

	def _item(self, page, name):
		for g in page["goals"]:
			for k in g.get("kpis") or []:
				if k["name"] == name:
					return k
		for k in page["standalone_kpis"]:
			if k["name"] == name:
				return k
		return None

	def _in_manager_review(self):
		r = self._review(status="Employee Review")
		self._set_status(r.ap, "Manager Review")
		return r, self._ext(r.ap)

	def _submit(self, r):
		import alvoraa_portal.performance_api as pa

		self._as(self.manager_user)
		pa.submit_manager_review(r.ap, manager_feedback="done")
		frappe.set_user("Administrator")

	def test_L1_a_changed_target_does_not_show_in_the_employees_numbers_until_submit(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		row = _row_for(ext, r.under).name
		before = self._item(self._subject_page(r.ap), row)
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, row, target_value=200)
		frappe.set_user("Administrator")
		now = self._item(self._subject_page(r.ap), row)
		self.assertEqual((before["target_value"], before["attainment_pct"]),
		                 (now["target_value"], now["attainment_pct"]))
		self._as(self.manager_user)
		mine = self._item(pa.get_manager_review(r.ap, view="manager"), row)
		frappe.set_user("Administrator")
		self.assertEqual(200, mine["target_value"], "the manager must see their own change")
		self._submit(r)
		released = self._item(self._subject_page(r.ap), row)
		self.assertEqual(200, released["target_value"])
		self.assertNotEqual(before["attainment_pct"], released["attainment_pct"])

	def test_L1_the_reviewer_does_not_see_the_unsubmitted_definition_change_either(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		self._as(self.manager_user)
		pa.invite_reviewer(r.ap, self.stranger, json.dumps(["past-objectives"]))
		pa.save_review_item_definition(r.ap, _row_for(ext, r.goal).name, title="MGRMARK-L1-REVIEWER")
		self._as(self.stranger_user)
		text = json.dumps(pa.get_reviewer_view(r.ap), default=str)
		frappe.set_user("Administrator")
		self.assertNotIn("MGRMARK-L1-REVIEWER", text)

	def test_L1_a_second_change_does_not_overwrite_what_the_employee_last_saw(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		row = _row_for(ext, r.goal).name
		original = self._item_title(r.ap, row)
		self._as(self.manager_user)
		pa.save_review_item_definition(r.ap, row, title="first change")
		pa.save_review_item_definition(r.ap, row, title="second change")
		frappe.set_user("Administrator")
		self.assertEqual(original, self._item_title(r.ap, row))

	def _item_title(self, ap, name):
		for g in self._subject_page(ap)["goals"]:
			if g["name"] == name:
				return g["title"]

	def test_L4_a_removal_the_manager_made_is_discarded_at_submit_not_before(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		row = _row_for(ext, r.alone).name
		self.assertEqual("Discard the copy", ext.removal_mode, "the test needs the default setting")
		self._as(self.manager_user)
		pa.remove_review_item(r.ap, row, reason="why", acknowledge=1)
		frappe.set_user("Administrator")
		self.assertIsNotNone(self._item(self._subject_page(r.ap), row), "the employee still sees it")
		self.assertEqual(1, _row_for(self._ext(r.ap), r.alone).removed, "kept, marked removed, until submit")
		self._submit(r)
		self.assertIsNone(self._item(self._subject_page(r.ap), row))
		self.assertEqual([], [x for x in self._subject_page(r.ap)["removed_items"] if x["name"] == row])
		self.assertFalse([x for x in self._ext(r.ap).review_items if x.name == row], "discarded at submit")

	def test_L4_a_rated_removal_shows_its_reason_from_submit(self):
		import alvoraa_portal.performance_api as pa

		r, ext = self._in_manager_review()
		row = _row_for(ext, r.alone).name
		self._as(self.manager_user)
		pa.save_review_item_rating(r.ap, row, 3)
		pa.remove_review_item(r.ap, row, reason="MGRMARK-L4-REASON", acknowledge=1)
		frappe.set_user("Administrator")
		self.assertNotIn("MGRMARK-L4-REASON", json.dumps(self._subject_page(r.ap), default=str))
		self._submit(r)
		self.assertIn("MGRMARK-L4-REASON", json.dumps(self._subject_page(r.ap), default=str))

	def test_L2_action_items_reach_the_employee_at_submit(self):
		import alvoraa_portal.performance_api as pa

		r, _ext = self._in_manager_review()
		self._as(self.manager_user)
		pa.add_action_item(r.ap, "MGRMARK-L2-RELEASED")
		frappe.set_user("Administrator")
		self._submit(r)
		self._as(self.subject_user)
		text = json.dumps(pa.get_appraisal_extension(r.ap), default=str)
		frappe.set_user("Administrator")
		self.assertIn("MGRMARK-L2-RELEASED", text)

	def test_L2_an_action_item_can_only_be_added_in_manager_review(self):
		import alvoraa_portal.performance_api as pa

		r = self._review(status="Employee Review")
		self._as(self.manager_user)
		with self.assertRaises(frappe.ValidationError):
			pa.add_action_item(r.ap, "too early")
		frappe.set_user("Administrator")
		self._set_status(r.ap, "Employee Final Review")
		self._as(self.manager_user)
		with self.assertRaises(frappe.ValidationError):
			pa.add_action_item(r.ap, "too late")
		frappe.set_user("Administrator")
		self.assertEqual([], list(self._ext(r.ap).action_items))


	def test_L3_the_two_plans_are_kept_apart_and_the_managers_arrives_at_submit(self):
		import alvoraa_portal.performance_api as pa

		r, _ext = self._in_manager_review()
		self._as(self.subject_user)
		pa.save_forward_planning(r.ap, "EMPLOYEE-OWN-PLAN")
		self._as(self.manager_user)
		pa.save_forward_planning(r.ap, "MGRMARK-L3-PLAN")
		frappe.set_user("Administrator")
		ext = self._ext(r.ap)
		self.assertEqual(("EMPLOYEE-OWN-PLAN", "MGRMARK-L3-PLAN"),
		                 (ext.next_period_goals_text, ext.manager_next_period_goals_text),
		                 "the manager's save must not overwrite the employee's plan")
		self._as(self.subject_user)
		mine = pa.get_appraisal_extension(r.ap)
		frappe.set_user("Administrator")
		self.assertEqual("EMPLOYEE-OWN-PLAN", mine["next_period_goals_text"])
		self.assertEqual("", mine["manager_next_period_goals_text"])
		self._submit(r)
		self._as(self.subject_user)
		released = pa.get_appraisal_extension(r.ap)
		frappe.set_user("Administrator")
		self.assertEqual(("EMPLOYEE-OWN-PLAN", "MGRMARK-L3-PLAN"),
		                 (released["next_period_goals_text"], released["manager_next_period_goals_text"]))
		self._as(self.manager_user)
		seen_by_manager = pa.get_appraisal_extension(r.ap)
		frappe.set_user("Administrator")
		self.assertEqual(("EMPLOYEE-OWN-PLAN", "MGRMARK-L3-PLAN"),
		                 (seen_by_manager["next_period_goals_text"], seen_by_manager["manager_next_period_goals_text"]))

	def test_L3_the_employees_own_plan_is_not_overwritten_by_the_manager_before_it_is_sent(self):
		# The bug this replaces: one shared field, last writer wins.
		import alvoraa_portal.performance_api as pa

		r, _ext = self._in_manager_review()
		self._as(self.subject_user)
		pa.save_forward_planning(r.ap, "FIRST-EMPLOYEE")
		self._as(self.manager_user)
		pa.save_forward_planning(r.ap, "MANAGER-WROTE")
		self._as(self.subject_user)
		pa.save_forward_planning(r.ap, "SECOND-EMPLOYEE")
		frappe.set_user("Administrator")
		ext = self._ext(r.ap)
		self.assertEqual(("SECOND-EMPLOYEE", "MANAGER-WROTE"),
		                 (ext.next_period_goals_text, ext.manager_next_period_goals_text))


if __name__ == "__main__":
	unittest.main()
