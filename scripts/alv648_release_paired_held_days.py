"""ALV-648: release Held days whose punches already pair.

A day is held when its punch count is odd. The hold is decided ONCE, when the row is
first written (`held_day.hold_odd_punch_day`), and nothing ever re-judges it. A punch
that arrives later can make the count even while the label stays Held, so the person
is not paid for a day they clearly worked. Three ways in:

  * a machine punch after midnight, which belongs to the shift day before (ALV-402).
    The code fix in this change stops that happening again; it does not repair the
    days that are already wrong.
  * HR typing the missing punch straight into the Desk.
  * the employee punching from their own phone.

The last two never release a day by themselves, on purpose (slice 085, SEC-5), so
those days need a human. This script is that human's tool for the ones already stuck.

    DRY RUN (the default): lists every day it would release and changes nothing.
        env/bin/python apps/alvoraa_portal/../../scripts/alv648_release_paired_held_days.py \
            --site dtc.alvoraa.co --undo-file /path/outside/the/repo/alv648-undo.jsonl
    APPLY:  add --apply   (refused unless the dry run ran first and found the same days)
    UNDO:   --undo --undo-file the same file

Run it with the bench's own python, from the bench folder. Never pipe it into
`bench console` - a piped script loses multi-line blocks silently.

Safe to run twice: a day that is no longer Held is not a candidate. The undo list is
written and flushed BEFORE any change. Changes go in chunks of 50, committed per chunk.

It can never invent hours. Each day is worked out from its own punches by
`held_day.worked_out`, the same function HR's approval and the machine release run.
A day whose salary slip is already submitted is still released - the record must be
right - but it is counted and listed separately, because that slip will NOT change
and somebody has to pay the difference by hand.
"""

import argparse
import getpass
import json
import os
import sys

CHUNK = 50


def candidates(frappe):
	"""Every submitted Held day whose counted punches already pair."""
	import alvoraa_portal.held_day as held

	rows = frappe.get_all(
		"Attendance",
		filters={"docstatus": 1, "status": "Held"},
		fields=["name", "employee", "employee_name", "attendance_date", "shift", "company",
		        "status", "working_hours", "in_time", "out_time", "late_entry", "early_exit",
		        "half_day_status", "alvoraa_release_how", "alvoraa_release_by"],
		order_by="attendance_date asc", limit_page_length=0)
	out = []
	for r in rows:
		if not r.shift:
			continue   # no shift, no hours: `release_paired_day` refuses these too
		logs = held._day_logs(r.employee, r.attendance_date, r.shift)
		if len(logs) < 2 or len(logs) % 2:
			continue
		r.punches = [str(x.time)[11:16] for x in logs]
		status, hours, late, early, in_time, out_time = held.worked_out(
			frappe._dict(r, attendance_date=r.attendance_date))
		if status == "Held":
			continue   # the engine would still hold it: leave it alone and say so
		r.new_status, r.new_hours = status, hours
		r.outcome = (status, hours, late, early, in_time, out_time)
		r.slip_final = held.is_in_final_slip(r.employee, r.attendance_date)
		out.append(r)
	return out


def show(todo):
	final = sum(1 for r in todo if r.slip_final)
	print(f"{len(todo)} held day(s) would be released. "
	      f"{final} of them sit in a salary slip that is already final.")
	print("")
	print(f"{'Employee':<14} {'Name':<22} {'Day':<12} {'Punches':<22} {'Now':<10} -> {'Becomes':<10} Hours  Slip")
	for r in todo:
		print(f"{r.employee:<14} {str(r.employee_name or '')[:21]:<22} {str(r.attendance_date):<12} "
		      f"{', '.join(r.punches)[:21]:<22} {r.status:<10} -> {r.new_status:<10} "
		      f"{float(r.new_hours):>5.2f}  {'FINAL' if r.slip_final else ''}")
	print("")


def release(frappe, todo, undo_path, run_id, who):
	import alvoraa_portal.held_day as held

	# The WHOLE list is on disk, flushed, before any row changes.
	with open(undo_path, "a") as f:
		for r in todo:
			f.write(json.dumps({
				"name": r.name, "status": r.status, "working_hours": float(r.working_hours or 0),
				"in_time": str(r.in_time) if r.in_time else None,
				"out_time": str(r.out_time) if r.out_time else None,
				"late_entry": int(r.late_entry or 0), "early_exit": int(r.early_exit or 0),
				"half_day_status": r.half_day_status,
				"alvoraa_release_how": r.alvoraa_release_how,
				"alvoraa_release_by": r.alvoraa_release_by}) + "\n")
		f.flush()
		os.fsync(f.fileno())
	done = 0
	for start in range(0, len(todo), CHUNK):
		for r in todo[start:start + CHUNK]:
			held._write_release(r.name, frappe._dict(r), r.outcome, "HR decision",
			                    f"ALV-648 repair {run_id} ({who})")
			# set_value writes no Version row, so the audit trail is this Comment.
			frappe.get_doc("Attendance", r.name).add_comment(
				"Info", f"Released by the ALV-648 repair, run {run_id} by {who}. Its punches "
				f"already paired, so nothing was missing. It was Held with "
				f"{float(r.working_hours or 0):.2f} hours and is now {r.new_status} with "
				f"{float(r.new_hours):.2f}.")
			held.refresh_draft_slip(r.employee, r.attendance_date)
		frappe.db.commit()
		done += min(CHUNK, len(todo) - start)
		print(f"released {done} of {len(todo)}")


def undo_run(frappe, undo_path):
	with open(undo_path) as f:
		entries = [json.loads(line) for line in f if line.strip()]
	back = 0
	for e in entries:
		name = e.pop("name")
		if frappe.db.get_value("Attendance", name, "status") == "Held":
			continue   # somebody held it again since: leave their decision alone
		frappe.db.set_value("Attendance", name, e)
		frappe.get_doc("Attendance", name).add_comment(
			"Info", "Put back by the undo of the ALV-648 repair.")
		back += 1
		if back % CHUNK == 0:
			frappe.db.commit()
	frappe.db.commit()
	print(f"Put back {back} of {len(entries)} day(s). Days held again since were left alone.")


def run(site, undo_file, apply=False, undo=False, _in_test_site=None, operator=None):
	"""`_in_test_site` is for tests only: a test passes its own site name and an already
	open connection, so this path can run end to end. The command line never sets it."""
	undo_path = os.path.abspath(undo_file)
	repo = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
	if undo_path.startswith(repo + os.sep):
		sys.exit("Refused: keep the undo file outside the repository.")

	import frappe

	if not _in_test_site:
		frappe.init(site=site)
		frappe.connect()
	try:
		frappe.set_user("Administrator")
		options = (frappe.get_meta("Attendance").get_field("status").options or "").split("\n")
		if "Held" not in options:
			sys.exit("Refused: Attendance has no Held status on this site. Migrate first.")
		if undo:
			return undo_run(frappe, undo_path)

		print(f"Site: {site}")
		todo = candidates(frappe)
		show(todo)
		dry_path = undo_path + ".dryrun"
		if not apply:
			with open(dry_path, "w") as f:
				json.dump({"count": len(todo), "names": sorted(r.name for r in todo)}, f)
			print("Dry run: nothing was changed. Add --apply to release them.")
			return {"count": len(todo), "rows": todo}
		if not os.path.exists(dry_path):
			sys.exit("Refused: run the dry run first, with the same undo file.")
		with open(dry_path) as f:
			expected = json.load(f)
		if expected["names"] != sorted(r.name for r in todo):
			sys.exit(f"Refused: the dry run found {expected['count']} day(s) and the days are "
			         f"different now ({len(todo)}). Something changed. Run the dry run again "
			         "and read both lists.")
		run_id = frappe.generate_hash(length=8)
		who = operator or getpass.getuser()
		print(f"Run id {run_id}, operator {who}.")
		release(frappe, todo, undo_path, run_id, who)
		print("Done. Undo list: " + undo_path)
		return {"count": len(todo), "rows": todo}
	finally:
		if not _in_test_site:
			frappe.destroy()


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--site", required=True)
	ap.add_argument("--undo-file", required=True)
	ap.add_argument("--apply", action="store_true")
	ap.add_argument("--undo", action="store_true")
	ap.add_argument("--operator", help="who is running it; defaults to the login name on this computer")
	args = ap.parse_args()
	run(args.site, args.undo_file, apply=args.apply, undo=args.undo, operator=args.operator)


if __name__ == "__main__":
	main()
