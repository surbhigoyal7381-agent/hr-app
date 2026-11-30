"""Run one slice of an app's tests, balanced by how long each file takes (ALV-501).

Frappe's own run-parallel-tests cuts the sorted file list into slices of equal
test COUNT. Count is a poor guide to time: with four slices CI ran 21, 44, 21
and 40 minutes. This keeps Frappe's runner and Frappe's file order, and changes
one thing: where the cuts fall. They fall by seconds from ci_test_timings.json.

    python scripts/ci_test_part.py --app alvoraa_portal --part 2 --parts 5
    python scripts/ci_test_part.py --app alvoraa_portal --part 2 --parts 5 --list

Run from the bench folder with the bench's own python (env/bin/python).
A file missing from the timings file counts as the median, so a new test file
needs no edit here; refresh the timings now and then from a CI log.
"""
import argparse
import json
import os
import statistics

TIMINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci_test_timings.json")


def split_by_time(names, timings, parts):
	"""Cut `names` (in order) into `parts` runs of near-equal total seconds.
	Returns lists of positions in `names`: each position lands in exactly one
	run, and order is kept, like Frappe's own split."""
	median = statistics.median(timings.values())
	weights = [timings.get(n, median) for n in names]
	total = sum(weights)
	runs = [[] for _ in range(parts)]
	before = 0.0
	for i, w in enumerate(weights):
		# the run that holds the middle of this file's time
		runs[min(int((before + w / 2) / total * parts), parts - 1)].append(i)
		before += w
	return runs


def main():
	ap = argparse.ArgumentParser()
	ap.add_argument("--app", required=True)
	ap.add_argument("--part", type=int, required=True)
	ap.add_argument("--parts", type=int, required=True)
	ap.add_argument("--list", action="store_true", help="print this part's files and stop")
	args = ap.parse_args()
	if not 1 <= args.part <= args.parts:
		raise SystemExit("--part must be between 1 and --parts")

	os.chdir("sites")
	import frappe
	from frappe.parallel_test_runner import ParallelTestRunner, get_all_tests

	frappe.init("test_site")
	app_path = frappe.get_app_path(args.app)
	timings = json.load(open(TIMINGS))
	tests = get_all_tests(args.app)
	run = split_by_time([t[-1][:-3] for t in tests], timings, args.parts)[args.part - 1]
	mine = [tests[i] for i in run]

	if args.list:
		print("\n".join("/".join(t) for t in mine))
		return

	class OnePart(ParallelTestRunner):
		def get_test_file_list(self):
			return mine

	site = "test_site"
	print(f"Part {args.part} of {args.parts}: {len(mine)} test files of {len(tests)} in {app_path}")
	OnePart(args.app, site=site, build_number=args.part, total_builds=args.parts).setup_and_run()


if __name__ == "__main__":
	main()
