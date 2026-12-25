"""ALV-793 (slice 208): free the leavers' seats, add the seats that are missing, seat the unseated.

One company at a time. Three things, in this order:

  1. END the seat links held by people who are no longer Active (Left, and the ones marked
     Inactive, which are kept on their own sheet for the owner to confirm). A link that would
     end before it began is DELETED instead.
  2. ADD the positions that are missing. One per designation + department + branch that the
     unseated people have and no existing position carries. Existing positions are never
     changed, except that their SEAT COUNT is raised where more people are put in than it holds.
     (Pointing a new position at an existing parent makes Frappe mark that parent as a group and
     move its tree numbers. That is the tree's own bookkeeping, and it is not counted as a change.)
  3. SEAT every Active person who holds no seat, in the one position that matches their
     designation + department + branch. Two matching positions: the one with room, else the
     person goes on the "needs a look" sheet and is left alone.

    DRY RUN (the default): writes the review sheets (CSV) into --out-dir and changes nothing.
        env/bin/python apps/alvoraa_portal/../../scripts/alv793_seat_the_unseated.py \\
            --site <site> --company "<company>" --out-dir /path/outside/the/repo/alv793
    APPLY:  add --apply   (refused unless the dry run ran and the plan is the same now)
    UNDO:   --undo --out-dir the same folder
    One folder takes one run. A second apply into a folder that holds undo.json is refused.

Leave out anybody by listing their Employee IDs, one per line, in --skip-file. They are then
not freed and not seated by this run. The dry run and the apply must be given the same file.
The skip file holds only for this run: once the nightly check (ALV-791) is switched on, it
frees the seat of anybody marked Left, on the skip list or not.

Never run it against production without the owner's yes on the sheets. Run it with the bench's
own python from the bench folder; never pipe it into `bench console`.

The sheets hold real names. Proposed (the owner has not decided): delete them, the plan file and
the extract they came from 30 days after the run. Files are written readable by their owner only
(umask 077). --out-dir must be outside the repository (the script refuses
otherwise), and nothing it writes goes to a log. The undo file is written and flushed BEFORE any
change. Changes go in chunks of 50, committed per chunk. Safe to run twice: a second dry run
finds nothing to do.
"""

import argparse
import csv
import getpass
import hashlib
import json
import math
import os
import re
import sys

CHUNK = 50
MANAGER_SEAT_TOP_UP = 3      # a manager seat short by this many places or fewer is raised by the run (owner, 25 Dec 2026)
PLAN_FILE = "plan.json"
UNDO_FILE = "undo.json"
TAG = "Seated from the reporting structure (ALV-793 run "     # the reason on a seat link the run makes
NOTE = "ALV-793 seat clean-up run "                            # the start of every note the run writes
OWN_FILES = ("1-leavers-to-free.csv", "2-links-to-delete.csv", "3-positions-to-add.csv",
             "4-people-to-seat.csv", "5-seat-counts-to-raise.csv", "6-needs-a-look.csv",
             "7-hr-to-seat-by-hand.csv", "summary.txt", PLAN_FILE, UNDO_FILE)


# ── the plan ─────────────────────────────────────────────────────────────────

def build_plan(frappe, company, as_at, skip=()):
	from frappe.utils import add_days

	skip = set(skip)
	day_before = str(add_days(as_at, -1))
	staff = {e.name: e for e in frappe.get_all(
		"Employee", filters={"company": company},
		fields=["name", "employee_name", "status", "designation", "department", "branch",
		        "reports_to", "date_of_joining", "relieving_date"],
		limit_page_length=0)}
	positions = {p.name: p for p in frappe.get_all(
		"Alvoraa Position", filters={"company": company},
		fields=["name", "position_title", "status", "seats", "designation", "department",
		        "branch", "reports_to_position", "effective_from", "effective_to"],
		limit_page_length=0)}
	every_link = [a for a in frappe.get_all(
		"Alvoraa Position Assignment", filters={"position": ("in", list(positions) or [""])},
		fields=["name", "employee", "position", "weight", "assignment_type", "from_date",
		        "to_date", "is_primary"],
		limit_page_length=0)
		if not a.to_date or str(a.to_date) >= as_at]
	links = [a for a in every_link if str(a.from_date) <= as_at]
	# A link that starts later still takes its place in the seat (as hiring.py counts it).
	starts_later = [a for a in every_link if str(a.from_date) > as_at]

	plan = {"company": company, "as_at": as_at, "leavers": [], "deletes": [], "new_positions": [],
	        "seating": [], "raises": [], "look": [], "by_hand": []}
	# Seats HR fills by hand: a seat a reporting line points at (owner, 24 Dec 2026). Judged on the
	# tree as it is before this run. A manager's seat (another position reports to it) is filled by
	# the run itself (owner, 25 Dec 2026), within its places: see "manager seats" below.
	hand_seats = {}
	for to in frappe.get_all("Alvoraa Reporting Line", filters={"to_position": ("in", list(positions) or [""])},
	                         pluck="to_position"):
		hand_seats.setdefault(to, "a reporting line points at it, so its holder owes dotted-line feedback")

	# 1. Leavers' links.
	ending = set()
	for a in links + starts_later:      # a leaver's link that starts later is a never-held link: deleted
		e = staff.get(a.employee)
		if not e or e.status == "Active" or a.employee in skip:
			continue
		if (a.assignment_type or "Permanent") != "Permanent":
			plan["look"].append({"employee": a.employee, "why": "Their link is cover, not a permanent seat. "
			                     "Not touched by this run. Once the nightly check is switched on, it ends this link "
			                     "if the person is marked Left."})
			continue
		end = str(e.relieving_date) if (e.status == "Left" and e.relieving_date) else day_before
		if end >= as_at:
			# A last day that is today or later is not written (owner, 24 Dec 2026: the nightly
			# check empties the seat). The person stays in the seat until a later run.
			plan["look"].append({"employee": a.employee, "why": "Marked Left with a last day that has not "
			                     "passed yet ({0}). Their seat is not touched; run this again after that "
			                     "day.".format(end)})
			continue
		row = {"link": a.name, "employee": a.employee, "position": a.position,
		       "status": e.status, "end_date": end, "from_date": str(a.from_date),
		       "weight": float(a.weight), "to_date_before": str(a.to_date) if a.to_date else None}
		(plan["deletes"] if str(a.from_date) > end else plan["leavers"]).append(row)
		ending.add(a.name)

	# Who is seated after step 1, and how full each position is.
	live = [a for a in links if a.name not in ending]
	coming = [a for a in starts_later if a.name not in ending]
	seated = {a.employee for a in live} | {a.employee for a in coming}     # a joiner already has a seat to come
	filled = {}
	for a in live + coming:
		filled[a.position] = filled.get(a.position, 0.0) + float(a.weight) / 100.0
	primary_seat = {}
	for a in sorted(live, key=lambda r: (not r.is_primary, r.name)):
		primary_seat.setdefault(a.employee, a.position)

	# 2 and 3. The unseated.
	abbr = frappe.db.get_value("Company", company, "abbr")

	def trim(part):
		if not part or not abbr:
			return part
		part = re.sub(r"\s*-\s*%s$" % re.escape(abbr), "", part)
		return re.sub(r"^%s\s+" % re.escape(abbr), "", part).strip()

	def title(k):
		return " - ".join(p for p in [k[0], trim(k[1]), trim(k[2])] if p)

	def in_effect(p):
		return not ((p.effective_from and str(p.effective_from) > as_at)
		            or (p.effective_to and str(p.effective_to) < as_at))

	by_key = {}
	for p in positions.values():
		if p.status == "Active" and in_effect(p):
			by_key.setdefault((p.designation or None, p.department or None, p.branch or None), []).append(p)

	by_hand_seat = {}       # person left for HR -> the seat they would fit
	fitted = {}             # person -> how many seats fit them, for the sheet's wording
	planned = {}            # existing position -> people added
	groups = {}             # key -> members
	where = {}              # employee -> ("existing", name) or ("new", key)
	for name in sorted(staff):
		e = staff[name]
		if e.status != "Active" or name in seated or name in skip:
			continue
		if not e.designation or not e.branch:
			plan["look"].append({"employee": name, "why": "No designation or no branch on the "
			                     "employee record, so no seat can be chosen."})
			continue
		key = (e.designation, e.department or None, e.branch)
		have = by_key.get(key, [])
		if not have:
			groups.setdefault(key, []).append(name)
			where[name] = ("new", key)
			continue

		def room(p):
			return float(p.seats or 0) - filled.get(p.name, 0.0) - planned.get(p.name, 0)

		if len(have) == 1:
			target = have[0]
		else:
			target = max(sorted(have, key=lambda p: p.name), key=room)
			if room(target) < 1 - 0.01:
				plan["look"].append({"employee": name, "why": "{0} positions match and none has room. "
				                     "Choose one by hand.".format(len(have))})
				continue
		if target.name in hand_seats:
			# The person is not seated, but the seat they would fit is remembered: the new positions
			# made for their team report to it (D7).
			by_hand_seat[name] = target.name
			plan["by_hand"].append({"employee": name, "position": target.name, "why": "HR to seat by hand: "
			    + (("the only fitting seat is " if len(have) == 1 else
			        "{0} seats fit; the one with most room, {1}, is ".format(len(have), target.name))
			       + hand_seats[target.name]) + "."})
			continue
		planned[target.name] = planned.get(target.name, 0) + 1
		where[name] = ("existing", target.name)
		fitted[name] = len(have)

	# New positions, one per group; title must be free.
	taken = set(positions)
	titles = {}
	for key, members in sorted(groups.items(), key=lambda kv: title(kv[0])):
		t = title(key)
		if t in taken:
			for m in members:
				plan["look"].append({"employee": m, "why": "A position called '{0}' exists but does not "
				                     "match (closed, frozen or another department). Not seated.".format(t)})
				where.pop(m, None)
			continue
		taken.add(t)
		titles[key] = t

	def seat_of(employee):
		w = where.get(employee)
		if w:
			return titles.get(w[1]) if w[0] == "new" else w[1]
		return primary_seat.get(employee) or by_hand_seat.get(employee)

	parents = {}
	for key, t in titles.items():
		votes = []
		for m in groups[key]:
			boss = staff[m].reports_to
			seat = seat_of(boss) if boss else None
			if seat and seat != t:
				votes.append(seat)
		parents[t] = max(sorted(set(votes)), key=votes.count) if votes else None
	for t in list(parents):          # a loop of new positions pointing at each other: cut it
		seen, at = {t}, parents[t]
		while at in parents and at:
			if at in seen:
				parents[t] = None
				break
			seen.add(at)
			at = parents[at]
	# Manager seats (owner, 25 Dec 2026): a seat another position reports to - today, or because a
	# position this run makes reports to it - is judged once for the whole run: the people waiting for
	# it minus its free places is how far it is short. Short by MANAGER_SEAT_TOP_UP or fewer: the run
	# raises the seat and seats them all (it goes on the raises sheet like any seat). Short by more:
	# none of them is seated and all go to HR by hand with the places to raise. Same for both kinds.
	manager_seats = {p.reports_to_position for p in positions.values() if p.reports_to_position in positions}
	manager_seats |= {t for t in parents.values() if t in positions}
	shown_as_manager = manager_seats | {t for t in parents.values() if t}      # for the sheets: new seats too
	for pos in sorted(planned):
		short = math.ceil(filled.get(pos, 0.0) + planned[pos] - float(positions[pos].seats or 0) - 0.01)
		if pos in manager_seats and short > MANAGER_SEAT_TOP_UP:
			for name in sorted(n for n, w in where.items() if w == ("existing", pos)):
				del where[name]
				by_hand_seat[name] = pos
				plan["by_hand"].append({"employee": name, "position": pos, "why": "HR to seat by hand: "
				    + (("the only fitting seat is " if fitted[name] == 1 else
				        "{0} seats fit; the one with most room, {1}, is ".format(fitted[name], pos))
				       + "a manager's seat that is short by more than {0} places.".format(MANAGER_SEAT_TOP_UP))})
			del planned[pos]

	waiting = {}
	for r in plan["by_hand"]:
		waiting[r["position"]] = waiting.get(r["position"], 0) + 1
	for r in plan["by_hand"]:
		places = float(positions[r["position"]].seats or 0)
		free = places - filled.get(r["position"], 0.0)
		r.update({"places": places, "free": free, "waiting": waiting[r["position"]],
		          "raise_by": max(0, math.ceil(waiting[r["position"]] - free - 0.01))})

	for pos, n in sorted(planned.items()):
		need = filled.get(pos, 0.0) + n
		have_seats = float(positions[pos].seats or 0)
		if need > have_seats + 0.01:
			plan["raises"].append({"position": pos, "from": have_seats, "to": float(math.ceil(need - 0.01)),
			                       "people": n, "manager_seat": pos in shown_as_manager})

	for key, t in sorted(titles.items(), key=lambda kv: kv[1]):
		plan["new_positions"].append({
			"title": t, "designation": key[0], "department": key[1], "branch": key[2],
			"seats": float(len(groups[key])), "parent": parents[t], "people": len(groups[key]),
			"no_parent_because": None if parents[t] else sorted(
				{staff[staff[m].reports_to].employee_name if staff.get(staff[m].reports_to)
				 else "(no manager set)" for m in groups[key]})})

	for name, w in sorted(where.items()):
		seat = titles.get(w[1]) if w[0] == "new" else w[1]
		if not seat:
			continue
		e = staff[name]
		plan["seating"].append({"employee": name, "position": seat, "new": w[0] == "new",
		                        "manager_seat": seat in shown_as_manager,
		                        "from_date": str(e.date_of_joining or as_at)})
	plan["hash"] = hashlib.sha256(json.dumps(
		{k: v for k, v in plan.items() if k != "hash"}, sort_keys=True, default=str).encode()).hexdigest()
	plan["names"] = {n: staff[n].employee_name for n in staff}
	return plan


# ── the sheets ───────────────────────────────────────────────────────────────

def _csv(path, header, rows):
	with open(path, "w", newline="", encoding="utf-8-sig") as f:
		w = csv.writer(f)
		w.writerow(header)
		w.writerows(rows)


def write_sheets(frappe, plan, out_dir):
	n = plan["names"]
	seats = {p.name: p for p in frappe.get_all(
		"Alvoraa Position", filters={"company": plan["company"]}, fields=["name", "branch", "seats"],
		limit_page_length=0)}
	new = {p["title"]: p for p in plan["new_positions"]}
	raises = {r["position"]: r for r in plan["raises"]}

	rows = []
	for r in sorted(plan["leavers"], key=lambda r: (r["status"] != "Left", n.get(r["employee"], ""))):
		inactive = r["status"] != "Left"
		last = ""
		if inactive:
			seen = frappe.get_all("Employee Checkin", filters={"employee": r["employee"]},
			                      order_by="time desc", limit_page_length=1, pluck="time")
			last = str(seen[0])[:10] if seen else "none on record"
		rows.append([("Marked " + r["status"] + " - please confirm") if inactive else "Left",
		             n.get(r["employee"], ""), r["employee"], "" if inactive else r["end_date"], last,
		             r["position"], seats.get(r["position"], {}).get("branch", "") if r["position"] in seats else "",
		             "{0}'s seat in {1} will show empty from {2}.".format(
			             n.get(r["employee"], ""), r["position"], str(frappe.utils.add_days(r["end_date"], 1)))
		             + (" No last day is recorded, so today is used." if inactive else ""),
		             ""])
	_csv(os.path.join(out_dir, "1-leavers-to-free.csv"),
	     ["Group", "Name", "Employee ID", "Last day", "Last check-in (Inactive rows only)", "Seat", "Branch",
	      "What will happen", "To keep them in the seat for this run, put their Employee ID in the skip file. "
	      "Once the nightly check is switched on, it still frees anybody marked Left"], rows)

	_csv(os.path.join(out_dir, "2-links-to-delete.csv"),
	     ["Name", "Employee ID", "Seat", "Linked from", "Last day", "What will happen"],
	     [[n.get(r["employee"], ""), r["employee"], r["position"], r["from_date"], r["end_date"],
	       "{0} left on {1}, before this link began on {2}, so the link is deleted. They never held the "
	       "seat on the register.".format(n.get(r["employee"], ""), r["end_date"], r["from_date"])]
	      for r in plan["deletes"]])

	_csv(os.path.join(out_dir, "3-positions-to-add.csv"),
	     ["Position", "Designation", "Department", "Branch", "Seats", "People", "Reports to", "What will happen"],
	     [[p["title"], p["designation"], p["department"] or "", p["branch"], p["seats"], p["people"],
	       p["parent"] or "none yet", "A new position is made with {0} seat(s). {1}".format(
		       p["seats"], ("It reports to " + p["parent"] + ".") if p["parent"] else
		       "It has no parent. Manager(s) with no seat: " + ", ".join(p["no_parent_because"]) + ".")]
	      for p in plan["new_positions"]])

	_csv(os.path.join(out_dir, "4-people-to-seat.csv"),
	     ["Name", "Employee ID", "Seat", "New position?", "Manager's seat?", "Seat count", "Starts", "What will happen"],
	     [[n.get(r["employee"], ""), r["employee"], r["position"], "yes" if r["new"] else "no",
	       "yes" if r["manager_seat"] else "no",
	       ("{0} -> {1}".format(int(raises[r["position"]]["from"]), int(raises[r["position"]]["to"]))
	        if r["position"] in raises else ""), r["from_date"],
	       "{0} is put in {1} at full weight from {2}.".format(n.get(r["employee"], ""), r["position"], r["from_date"])]
	      for r in plan["seating"]])

	_csv(os.path.join(out_dir, "5-seat-counts-to-raise.csv"),
	     ["Position", "Seats now", "Seats after", "People added", "Manager's seat?", "What will happen"],
	     [[r["position"], int(r["from"]), int(r["to"]), r["people"], "yes" if r["manager_seat"] else "no",
	       "The seat count goes from {0} to {1} so the {2} new person(s) fit.".format(
		       int(r["from"]), int(r["to"]), r["people"])] for r in plan["raises"]])

	_csv(os.path.join(out_dir, "6-needs-a-look.csv"),
	     ["Name", "Employee ID", "Why they are left alone"],
	     [[n.get(r["employee"], ""), r["employee"], r["why"]] for r in plan["look"]])

	_csv(os.path.join(out_dir, "7-hr-to-seat-by-hand.csv"),
	     ["Name", "Employee ID", "Seat", "Why they are not seated by this run", "Places in the seat",
	      "Free places now", "People waiting for it", "HR must raise the seat by"],
	     [[n.get(r["employee"], ""), r["employee"], r["position"], r["why"], "{0:g}".format(r["places"]),
	       "{0:g}".format(r["free"]), r["waiting"], r["raise_by"]] for r in plan["by_hand"]])

	with open(os.path.join(out_dir, "summary.txt"), "w") as f:
		f.write("Leavers freed: {0} ({1} left, {2} marked Inactive)\n".format(
			len(plan["leavers"]), sum(1 for r in plan["leavers"] if r["status"] == "Left"),
			sum(1 for r in plan["leavers"] if r["status"] != "Left")))
		f.write("Links deleted (never held): {0}\n".format(len(plan["deletes"])))
		f.write("New positions: {0}\n".format(len(plan["new_positions"])))
		f.write("People seated: {0}\n".format(len(plan["seating"])))
		f.write("People this run seats into a manager's seat: {0}\n".format(
			sum(1 for r in plan["seating"] if r["manager_seat"])))
		f.write("Seat counts raised: {0} positions, {1} places\n".format(
			len(plan["raises"]), int(sum(r["to"] - r["from"] for r in plan["raises"]))))
		f.write("Left alone, needs a look: {0}\n".format(len(plan["look"])))
		f.write("HR to seat by hand (a dotted-line seat, or a manager's seat short by more than {1} places): {0}\n".format(len(plan["by_hand"]), MANAGER_SEAT_TOP_UP))
		f.write("Plan fingerprint: {0}\n".format(plan["hash"]))
		f.write("These sheets hold real names. Proposed, awaiting the owner's decision: delete them "
		        "30 days after the run.\n")


# ── apply and undo ───────────────────────────────────────────────────────────

POSITION_FIELDS = ("position_title", "company", "status", "is_key_position", "reports_to_position",
                   "department", "designation", "grade", "branch", "cost_center", "effective_from",
                   "effective_to", "notes")


def _mark(frappe, doctype, name, run_id, what):
	"""A note carrying the run tag on a record the run changed. Undo looks for these: a seat count
	that merely differs, or a position with the same title, is not proof the run happened here."""
	frappe.get_doc({"doctype": "Comment", "comment_type": "Info", "reference_doctype": doctype,
	                "reference_name": name,
	                "content": NOTE + run_id + ": " + what}).insert(ignore_permissions=True)


def snapshot(frappe, company):
	return {p.name: {k: str(p.get(k)) if p.get(k) is not None else None for k in POSITION_FIELDS}
	        for p in frappe.get_all("Alvoraa Position", filters={"company": company},
	                                fields=["name"] + list(POSITION_FIELDS), limit_page_length=0)}


def apply_plan(frappe, plan, out_dir, run_id, operator=None):
	from frappe.utils import add_days

	from hrms.alvoraa_org_structure import register

	before = snapshot(frappe, plan["company"])
	seats_before = {r["position"]: r["from"] for r in plan["raises"]}
	deleted_rows = [frappe.get_doc("Alvoraa Position Assignment", r["link"]).as_dict()
	                for r in plan["deletes"]]
	undo = {"run": run_id, "operator": operator, "started": str(frappe.utils.now()),
	        "company": plan["company"], "site": frappe.local.site,
	        "ended": [{"link": r["link"], "to_date_before": r["to_date_before"], "to_date": r["end_date"]}
	                  for r in plan["leavers"]],
	        "deleted": json.loads(json.dumps(deleted_rows, default=str)),
	        "seats_before": seats_before,
	        "new_positions": [p["title"] for p in plan["new_positions"]]}
	with open(os.path.join(out_dir, UNDO_FILE), "w") as f:
		json.dump(undo, f)
		f.flush()
		os.fsync(f.fileno())

	done = 0
	for batch in [plan["leavers"][i:i + CHUNK] for i in range(0, len(plan["leavers"]), CHUNK)]:
		for r in batch:
			register._end(frappe.get_doc("Alvoraa Position Assignment", r["link"]),
			              add_days(r["end_date"], 1))
			_mark(frappe, "Alvoraa Position Assignment", r["link"], run_id, "ended")
		frappe.db.commit()
		done += len(batch)
	for r in plan["deletes"]:
		# Not permanent: Deleted Documents keeps a copy besides undo.json (security review SF3).
		frappe.delete_doc("Alvoraa Position Assignment", r["link"], force=True, ignore_permissions=True)
	frappe.db.commit()
	for r in plan["raises"]:
		frappe.db.set_value("Alvoraa Position", r["position"], "seats", r["to"])
		_mark(frappe, "Alvoraa Position", r["position"], run_id, "seat count raised")
	frappe.db.commit()

	made, pending = set(), list(plan["new_positions"])
	existing = set(before)
	while pending:
		ready = [p for p in pending if not p["parent"] or p["parent"] in existing or p["parent"] in made]
		if not ready:
			ready = [dict(pending[0], parent=None)]       # cannot happen after the loop cut; never hang
		for p in ready:
			frappe.get_doc({
				"doctype": "Alvoraa Position", "position_title": p["title"], "company": plan["company"],
				"status": "Active", "seats": p["seats"], "designation": p["designation"],
				"department": p["department"], "branch": p["branch"],
				"reports_to_position": p["parent"]}).insert(ignore_permissions=True)
			_mark(frappe, "Alvoraa Position", p["title"], run_id, "position made")
			made.add(p["title"])
		pending = [p for p in pending if p["title"] not in made]
	frappe.db.commit()

	seated = 0
	for i in range(0, len(plan["seating"]), CHUNK):
		for r in plan["seating"][i:i + CHUNK]:
			frappe.get_doc({
				"doctype": "Alvoraa Position Assignment", "employee": r["employee"],
				"position": r["position"], "weight": 100, "assignment_type": "Permanent",
				"is_primary": 1, "from_date": r["from_date"],
				"reason": TAG + run_id + ")"}).insert(ignore_permissions=True)
		frappe.db.commit()
		seated += len(plan["seating"][i:i + CHUNK])
		print("seated {0} of {1}".format(seated, len(plan["seating"])))

	# An existing position may change only its seat count (and the tree's own numbers).
	after = snapshot(frappe, plan["company"])
	changed = [n for n, v in before.items() if after.get(n) != v]
	return {"ended": done, "deleted": len(plan["deletes"]), "created": len(made), "seated": seated,
	        "existing_positions_changed_beyond_seats": changed}


def _has_marks(frappe, undo):
	"""Is this run's own mark on this site? Its tagged seat links or notes, or a link it deleted that is
	still gone."""
	return bool(
		frappe.db.exists("Alvoraa Position Assignment", {"reason": ("like", TAG + undo["run"] + "%")})
		or frappe.db.exists("Comment", {"content": ("like", NOTE + undo["run"] + ":%")})
		or any(not frappe.db.exists("Alvoraa Position Assignment", r["name"])
		       and frappe.db.exists("Deleted Document", {"deleted_doctype": "Alvoraa Position Assignment",
		                                                  "deleted_name": r["name"]})
		       for r in undo["deleted"]))


def undo_run(frappe, out_dir, company):
	"""Undo the run whose undo file is in the folder (one run per folder)."""
	path = os.path.join(out_dir, UNDO_FILE)
	if not os.path.exists(path):
		sys.exit("Refused: there is no undo file in {0}.".format(out_dir))
	with open(path) as f:
		undo = json.load(f)
	run = undo["run"]
	if undo.get("site") != frappe.local.site or undo.get("company") != company:
		sys.exit("Refused: this undo file was written for another site or company. Use the undo file "
		         "from the run you mean to undo.")
	# A copy of the same site keeps the same name, so the check above would pass there. Only a real
	# mark of the run counts (see `_has_marks`), never a seat count that merely differs.
	if not _has_marks(frappe, undo):
		sys.exit("Refused: nothing marked with run {0} is on this site (nothing was written yet, it was "
		         "undone already, or this undo file is from another copy of it). Use the undo file from "
		         "the run you mean to undo.".format(run))
	for name in frappe.get_all("Alvoraa Position Assignment",
	                           filters={"reason": ("like", TAG + run + "%")}, pluck="name"):
		frappe.delete_doc("Alvoraa Position Assignment", name, force=True, ignore_permissions=True,
		                  delete_permanently=True)
	frappe.db.commit()
	# Children before parents: a position with something reporting to it is left for the next pass.
	left = [t for t in undo["new_positions"] if frappe.db.exists("Alvoraa Position", t)]
	while left:
		gone = [t for t in left if not frappe.db.exists("Alvoraa Position Assignment", {"position": t})
		        and not frappe.db.exists("Alvoraa Position", {"reports_to_position": t})]
		if not gone:
			break
		for t in gone:
			frappe.delete_doc("Alvoraa Position", t, force=True, ignore_permissions=True)
		left = [t for t in left if t not in gone]
	kept, not_put_back = [], []
	for pos, seats in undo["seats_before"].items():
		if not frappe.db.exists("Alvoraa Position", pos):
			continue
		# HR may have seated somebody by hand since the run. Never lower a seat below the people in it.
		held = sum(frappe.get_all("Alvoraa Position Assignment", filters={"position": pos, "to_date": ("is", "not set")},
		                          pluck="weight") or [0]) / 100.0
		if held > seats:
			kept.append(pos)
			continue
		doc = frappe.get_doc("Alvoraa Position", pos)
		doc.db_set("seats", seats)
		doc.save_version()
	for r in undo["ended"]:
		if str(frappe.db.get_value("Alvoraa Position Assignment", r["link"], "to_date")) == r["to_date"]:
			doc = frappe.get_doc("Alvoraa Position Assignment", r["link"])
			# HR may have filled the place by hand since the run. Never put a seat over its places.
			if r["to_date_before"] is None or r["to_date_before"] >= str(frappe.utils.nowdate()):
				places = float(frappe.db.get_value("Alvoraa Position", doc.position, "seats") or 0)
				held = sum(frappe.get_all("Alvoraa Position Assignment",
				                          filters={"position": doc.position, "to_date": ("is", "not set")},
				                          pluck="weight") or [0]) / 100.0
				if held + float(doc.weight) / 100.0 > places + 0.01:
					not_put_back.append((doc.employee, doc.position))
					continue
			doc.db_set("to_date", r["to_date_before"])
			doc.save_version()
	for row in undo["deleted"]:
		if not frappe.db.exists("Alvoraa Position Assignment", row["name"]):
			frappe.get_doc(dict(row, doctype="Alvoraa Position Assignment")).db_insert()
	# The run's notes stay as the trail, marked as undone. They no longer count as a mark of a run.
	for name, content in frappe.get_all("Comment", filters={"content": ("like", NOTE + run + ":%")},
	                                    fields=["name", "content"], as_list=True):
		frappe.db.set_value("Comment", name, "content", "Undone: " + content, update_modified=False)
	frappe.db.commit()
	print("Undone: run {0}.".format(run))
	for pos in kept:
		print("NOT undone: the seat count of {0} stays as it is. People were seated in it since the run, "
		      "and fewer places than people is not allowed. Lower it by hand once they have moved.".format(pos))
	for employee, pos in not_put_back:
		print("NOT put back: {0} in {1}. Every place in that seat has been filled since the run, and a "
		      "seat may not hold more people than it has places. Reopen the link by hand once a place "
		      "is free.".format(employee, pos))
	return {"seat_counts_kept": kept, "not_put_back": not_put_back}


# ── the command ──────────────────────────────────────────────────────────────

def run(site, company, out_dir, apply=False, undo=False, skip_file=None, as_at=None,
        _in_test_site=None, operator=None):
	"""`_in_test_site` is for tests only; the command line never sets it."""
	out_dir = os.path.abspath(out_dir)
	repo = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
	if out_dir.startswith(repo + os.sep) or out_dir == repo:
		sys.exit("Refused: the sheets hold real names. Keep --out-dir outside the repository.")

	import frappe

	if not _in_test_site:
		frappe.init(site=site)
		frappe.connect()
	# Sheets and the undo file hold real names: readable by their owner only. A folder the script
	# makes is 0700. A folder that was already there, and files that are not the script's, are
	# left as they are.
	old_umask = os.umask(0o077)
	try:
		os.makedirs(out_dir, exist_ok=True)
		frappe.set_user("Administrator")
		if undo:
			return undo_run(frappe, out_dir, company)
		skip = []
		if skip_file:
			with open(skip_file) as f:
				skip = [x.strip() for x in f if x.strip()]
		as_at = as_at or frappe.utils.nowdate()
		plan = build_plan(frappe, company, as_at, skip)
		print("Company: {0}. Leavers {1}, deletes {2}, new positions {3}, to seat {4}, seat counts raised {5}, "
		      "left alone {6}.".format(company, len(plan["leavers"]), len(plan["deletes"]),
		                               len(plan["new_positions"]), len(plan["seating"]), len(plan["raises"]),
		                               len(plan["look"])))
		plan_path = os.path.join(out_dir, PLAN_FILE)
		if not apply and os.path.exists(os.path.join(out_dir, UNDO_FILE)):
			sys.exit("Refused: this folder already holds an applied run, and a dry run would overwrite the "
			         "sheets that run was approved on. Use a new --out-dir.")
		if not apply:
			write_sheets(frappe, plan, out_dir)
			with open(plan_path, "w") as f:
				json.dump({"hash": plan["hash"], "site": frappe.local.site, "company": company,
				           "run": frappe.generate_hash(length=8),
				           "operator": operator or getpass.getuser()}, f)
			print("Dry run: nothing was changed. Sheets are in " + out_dir + ". Add --apply to do it.")
			return plan
		if os.path.exists(os.path.join(out_dir, UNDO_FILE)):
			sys.exit("Refused: this folder already holds the undo file of an earlier run. One folder takes "
			         "one run. Use a new --out-dir: run the dry run there, read its sheets, then apply.")
		if not os.path.exists(plan_path):
			sys.exit("Refused: run the dry run first, with the same --out-dir.")
		with open(plan_path) as f:
			saved = json.load(f)
		expected = saved["hash"]
		if saved.get("site") != frappe.local.site or saved.get("company") != company:
			sys.exit("Refused: the dry run in this folder was for another site or company. Run the "
			         "dry run again here.")
		if expected != plan["hash"]:
			sys.exit("Refused: the plan is not the one the sheets showed (the data changed, or the skip "
			         "file differs). Run the dry run again and read the sheets.")
		run_id = saved["run"]
		operator = operator or getpass.getuser()
		print("Run id {0}, operator {1}.".format(run_id, operator))
		out = apply_plan(frappe, plan, out_dir, run_id, operator)
		print("Done: {0}. Undo file is in {1}.".format(out, out_dir))
		out["plan"] = plan
		return out
	finally:
		for n in OWN_FILES:
			if os.path.exists(os.path.join(out_dir, n)):
				os.chmod(os.path.join(out_dir, n), 0o600)
		os.umask(old_umask)
		if not _in_test_site:
			frappe.destroy()


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--site", required=True)
	ap.add_argument("--company", required=True)
	ap.add_argument("--out-dir", required=True)
	ap.add_argument("--skip-file")
	ap.add_argument("--apply", action="store_true")
	ap.add_argument("--undo", action="store_true")
	ap.add_argument("--operator")
	a = ap.parse_args()
	run(a.site, a.company, a.out_dir, apply=a.apply, undo=a.undo, skip_file=a.skip_file,
	    operator=a.operator)


if __name__ == "__main__":
	main()
