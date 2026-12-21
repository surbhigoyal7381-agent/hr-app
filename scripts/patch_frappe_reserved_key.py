"""Bring one line of upstream Frappe forward into our pinned release (ALV-753).

    python scripts/patch_frappe_reserved_key.py <bench path>
    python scripts/patch_frappe_reserved_key.py --check <bench path>

Upstream's version-16 branch lists one more internal attribute in
`RESERVED_KEYWORDS`, the names a document never takes from the data it is
given. The release we pin does not have it yet. This adds the same line.

Built like patch_frappe_binary_file_content.py: it matches the exact lines it
changes, FAILS THE BUILD if they have moved, and is safe to run twice.

**If this fails the build, do not delete it.** Read `RESERVED_KEYWORDS` in the
new Frappe. If upstream's own list already has the line, this script says so
and does nothing; it, its step in deploy/Dockerfile, and its step and cache key
entry in .github/workflows/ci.yml can then all be removed.
"""

import io
import os
import sys

REL = os.path.join("apps", "frappe", "frappe", "model", "base_document.py")
KEY = '\t\t"_action",\n'
OLD = '\t\t"_parent_doc",\n\t\t"_doc_before_save",\n\t\t"dont_update_if_missing",\n'
NEW = '\t\t"_parent_doc",\n\t\t"_doc_before_save",\n' + KEY + '\t\t"dont_update_if_missing",\n'


def main(argv):
	check_only = "--check" in argv
	rest = [a for a in argv if not a.startswith("--")]
	path = os.path.join(rest[0] if rest else "/home/frappe/frappe-bench", REL)

	if not os.path.isfile(path):
		print(f"patch_frappe_reserved_key: {path} does not exist", file=sys.stderr)
		return 2

	text = io.open(path, encoding="utf-8").read()
	if text.count(NEW) == 1:
		print("patch_frappe_reserved_key: already there")
		return 0
	if check_only:
		print("patch_frappe_reserved_key: NOT applied", file=sys.stderr)
		return 1
	if text.count(OLD) != 1:
		print(f"patch_frappe_reserved_key: expected RESERVED_KEYWORDS exactly once in {path}, found "
		      f"{text.count(OLD)}. Frappe has changed it; read the module docstring.", file=sys.stderr)
		return 1

	io.open(path, "w", encoding="utf-8", newline="").write(text.replace(OLD, NEW))
	print(f"patch_frappe_reserved_key: applied to {path}")
	return 0


if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
