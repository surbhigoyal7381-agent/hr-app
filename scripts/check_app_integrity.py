"""Pre-flight checks that need no bench, no database and no site.

Catches the failure modes a rename introduces, which normal linting does not:
  - a doctype whose name, folder and filename disagree (Frappe cannot load it)
  - a doctype whose "module" is not in the app's modules.txt
  - a doctype controller class that does not match the doctype name. Frappe derives it
    as doctype.replace(" ", "").replace("-", "") and raises ImportError otherwise; on
    the next `bench migrate` that doctype is treated as ORPHANED AND DELETED
  - a hooks.py handler pointing at a function that does not exist
    (a missed permission hook fails OPEN - it silently widens visibility)
  - a patches.txt entry pointing at a module with no execute()
"""
import ast, glob, io, json, os, re, sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APPS = {"alvoraa_goals": "alvoraa_goals", "alvoraa_portal": "alvoraa_portal"}
errors, checks = [], 0


def err(msg):
	errors.append(msg)


def module_path_to_file(app_dir, app_pkg, dotted):
	parts = dotted.split(".")
	if parts[0] != app_pkg:
		return None
	stem = os.path.join(REPO, app_dir, *parts)
	for cand in (stem + ".py", os.path.join(stem, "__init__.py")):
		if os.path.isfile(cand):
			return cand
	return None


def defined_names(py_file):
	try:
		tree = ast.parse(io.open(py_file, encoding="utf-8-sig", errors="ignore").read())
	except (OSError, SyntaxError) as e:
		return None
	return {n.name for n in ast.walk(tree)
	        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}


for app_dir, app_pkg in APPS.items():
	base = os.path.join(REPO, app_dir, app_pkg)
	if not os.path.isdir(base):
		err("app package missing: %s/%s" % (app_dir, app_pkg))
		continue

	mods = [m.strip() for m in io.open(os.path.join(base, "modules.txt"),
	                                   encoding="utf-8").read().split("\n") if m.strip()]

	# 1. module name <-> directory
	for m in mods:
		checks += 1
		scrub = m.lower().replace(" ", "_").replace("-", "_")
		if not os.path.isdir(os.path.join(base, scrub)):
			err("module %r declared in modules.txt but directory %r missing" % (m, scrub))

	# 2. doctype name <-> folder <-> filename <-> module
	for p in glob.glob(os.path.join(base, "*", "doctype", "*", "*.json")):
		try:
			j = json.load(io.open(p, encoding="utf-8"))
		except Exception as e:
			err("unparseable JSON: %s (%s)" % (p, e)); continue
		if not isinstance(j, dict) or j.get("doctype") != "DocType":
			continue
		checks += 1
		name, folder = j.get("name", ""), os.path.basename(os.path.dirname(p))
		fname, scrub = os.path.basename(p)[:-5], name.lower().replace(" ", "_").replace("-", "_")
		rel = os.path.relpath(p, REPO).replace("\\", "/")
		if folder != scrub:
			err("doctype %r: folder is %r, expected %r  (%s)" % (name, folder, scrub, rel))
		if fname != scrub:
			err("doctype %r: file is %r.json, expected %r.json  (%s)" % (name, fname, scrub, rel))
		if j.get("module") not in mods:
			err("doctype %r: module %r not in modules.txt %s  (%s)" % (name, j.get("module"), mods, rel))

		# Controller class. Frappe: classname = doctype.replace(" ","").replace("-","")
		# A mismatch raises ImportError, and remove_orphan_doctypes() then DELETES the
		# doctype on the next migrate. Silent, and destructive.
		checks += 1
		ctrl = os.path.join(os.path.dirname(p), scrub + ".py")
		want = name.replace(" ", "").replace("-", "")
		if not os.path.isfile(ctrl):
			err("doctype %r: controller %s.py missing  (%s)" % (name, scrub, rel))
		else:
			names_ = defined_names(ctrl)
			if names_ is None:
				err("doctype %r: controller unparseable  (%s)" % (name, rel))
			elif want not in names_:
				err("doctype %r: controller class %r missing in %s.py (found: %s)" % (
					name, want, scrub, ", ".join(sorted(names_)) or "nothing"))

	# 2b. report name <-> folder <-> filename <-> module <-> execute()
	#
	# THE MISS THIS EXISTS FOR (15-16 Oct 2026). The salary report shipped to
	# PRODUCTION at `alvoraa_portal/report/...` - one level above the module
	# folder - and was named "Salary Components and Workings" inside a folder
	# called `salary_components_workings`. Frappe looks under
	# `<app>/<module>/report/<scrubbed report name>/`; it found nothing, and
	# `bench migrate` finished without a word of complaint. The report simply
	# did not exist on the site.
	#
	# Eight unit tests passed the whole time. They imported the module directly
	# (`from ...report.x import x`), which is exactly the path that was NOT
	# broken - the folder layout and the name-to-script lookup are the two
	# things a direct import skips. Nothing short of opening the report, or
	# this check, could have caught it.
	checks += 1
	if os.path.isdir(os.path.join(base, "report")):
		err("%s/%s/report/ exists - reports must live under a MODULE directory "
		    "(%s/%s/<module>/report/), or Frappe never registers them and "
		    "migrate says nothing"
		    % (app_dir, app_pkg, app_dir, app_pkg))

	for p in glob.glob(os.path.join(base, "*", "report", "*", "*.json")):
		try:
			j = json.load(io.open(p, encoding="utf-8"))
		except Exception as e:
			err("unparseable JSON: %s (%s)" % (p, e)); continue
		if not isinstance(j, dict) or j.get("doctype") != "Report":
			continue
		checks += 1
		name = j.get("name") or j.get("report_name") or ""
		folder = os.path.basename(os.path.dirname(p))
		fname = os.path.basename(p)[:-5]
		scrub = name.lower().replace(" ", "_").replace("-", "_")
		rel = os.path.relpath(p, REPO).replace("\\", "/")
		mod_dir = os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))

		if folder != scrub:
			err("report %r: folder is %r, expected %r - Frappe builds the path to "
			    "the script from the REPORT NAME  (%s)" % (name, folder, scrub, rel))
		if fname != scrub:
			err("report %r: file is %r.json, expected %r.json  (%s)"
			    % (name, fname, scrub, rel))
		if j.get("report_name") and j.get("report_name") != name:
			err("report %r: report_name is %r - the two must agree  (%s)"
			    % (name, j.get("report_name"), rel))
		if j.get("module") not in mods:
			err("report %r: module %r not in modules.txt %s  (%s)"
			    % (name, j.get("module"), mods, rel))
		else:
			want_dir = j["module"].lower().replace(" ", "_").replace("-", "_")
			if mod_dir != want_dir:
				err("report %r: sits in module folder %r but declares module %r, "
				    "whose folder is %r  (%s)"
				    % (name, mod_dir, j["module"], want_dir, rel))

		if j.get("report_type") == "Script Report":
			checks += 1
			script = os.path.join(os.path.dirname(p), scrub + ".py")
			if not os.path.isfile(script):
				err("report %r: a Script Report needs %s.py beside its json  (%s)"
				    % (name, scrub, rel))
			else:
				names_ = defined_names(script)
				if names_ is None:
					err("report %r: script does not parse  (%s)" % (name, rel))
				elif "execute" not in names_:
					err("report %r: %s.py defines no execute()  (%s)"
					    % (name, scrub, rel))

	# 2c. every HTML comment opens once and closes once
	#
	# THE MISS THIS EXISTS FOR (16 Oct 2026). Rewriting a comment left its old
	# first line behind, so the file held two `<!--` for one `-->`:
	#
	#     <!-- Add or change one seat. A seat with nobody in it is how a vacancy
	#     <!-- One dialog, one seat.
	#
	# A browser closes at the first `-->` it meets, which left the TAIL of the
	# second comment rendering as ordinary text on the page - outside any
	# panel, so it appeared on whatever screen the reader happened to open:
	#
	#     "internal" means somebody already here, not an unpublished advert. -->
	#
	# Surbhi found it on the attendance analytics page, which does not contain
	# it. Nothing else would have: the template parses, the tests pass, and the
	# stray words only show in a browser.
	for p in glob.glob(os.path.join(REPO, app_dir, app_pkg, "**", "*.html"),
	                   recursive=True):
		checks += 1
		try:
			html = io.open(p, encoding="utf-8").read()
		except OSError as e:
			err("unreadable template: %s (%s)" % (p, e)); continue
		rel = os.path.relpath(p, REPO).replace("\\", "/")
		depth = 0
		for m in re.finditer(r"<!--|-->", html):
			line = html[:m.start()].count("\n") + 1
			if m.group() == "<!--":
				depth += 1
				if depth > 1:
					err("%s line %d: a second '<!--' inside an open comment - the "
					    "browser closes at the first '-->' and the rest renders "
					    "as text" % (rel, line))
					depth = 1
			else:
				depth -= 1
				if depth < 0:
					err("%s line %d: '-->' with no comment open - these words "
					    "show on the page" % (rel, line))
					depth = 0
		if depth:
			err("%s: a comment is never closed - everything after it is "
			    "swallowed" % rel)

	# 3. hooks.py dotted handlers must resolve
	hooks = os.path.join(base, "hooks.py")
	if os.path.isfile(hooks):
		src = io.open(hooks, encoding="utf-8-sig").read()
		try:
			tree = ast.parse(src)
		except SyntaxError as e:
			err("hooks.py does not parse: %s" % e); tree = None
		if tree:
			for node in ast.walk(tree):
				if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
					continue
				dotted = node.value
				if not dotted.startswith(app_pkg + ".") or dotted.count(".") < 2:
					continue
				checks += 1
				mod, fn = dotted.rsplit(".", 1)
				f = module_path_to_file(app_dir, app_pkg, mod)
				if f is None:
					err("hooks.py -> %s : module not found" % dotted); continue
				names = defined_names(f)
				if names is None:
					err("hooks.py -> %s : module unparseable" % dotted)
				elif fn not in names:
					err("hooks.py -> %s : %r not defined in %s" % (
						dotted, fn, os.path.relpath(f, REPO).replace("\\", "/")))

	# 4. patches.txt entries must exist and expose execute()
	pt = os.path.join(base, "patches.txt")
	if os.path.isfile(pt):
		for line in io.open(pt, encoding="utf-8"):
			line = line.strip()
			if not line or line.startswith("#"):
				continue
			checks += 1
			f = module_path_to_file(app_dir, app_pkg, line)
			if f is None:
				err("patches.txt -> %s : module not found" % line); continue
			names = defined_names(f)
			if names is None or "execute" not in names:
				err("patches.txt -> %s : no execute()" % line)


# ── Portal page templates ────────────────────────────────────────────────────
# Both checks below are regressions that already happened once and are invisible
# until someone clicks. Neither shows up in linting or in a bench migrate.
PORTAL_WWW = os.path.join(REPO, "alvoraa_portal", "alvoraa_portal", "www")

for page in sorted(glob.glob(os.path.join(PORTAL_WWW, "*.html"))):
	name = os.path.basename(page)
	html = io.open(page, encoding="utf-8-sig", errors="ignore").read()

	if "{% extends" not in html:
		continue

	# 1. Double footer. A page carrying its own <footer> must suppress Frappe's.
	if "<footer" in html:
		checks += 1
		if "{% block footer %}" not in html:
			err("%s : renders its own <footer> but does not override "
			    "`{%% block footer %%}` - Frappe's Standard Footer renders too "
			    "(two footers). context.no_footer does NOT do this." % name)

	# 2. Tab panes escaping their panel. Compare each gp-tab-* pane's ancestors.
	panes = re.findall(r'<div\b[^>]*id="(gp-tab-[^"]+)"', html)
	if panes:
		stack, outside = [], []
		for m in re.finditer(r'<div\b[^>]*>|</div>', html):
			tag = m.group(0)
			if tag == "</div>":
				if stack:
					stack.pop()
				continue
			idm = re.search(r'id="([^"]+)"', tag)
			pane = idm.group(1) if idm else None
			if pane and pane.startswith("gp-tab-") and "panel-goals" not in stack:
				outside.append(pane)
			stack.append(pane)
		checks += 1
		if outside:
			err("%s : %s outside #panel-goals - switchPanel() only hides .panel "
			    "elements, so these stay visible on every page once opened"
			    % (name, ", ".join(sorted(set(outside)))))


# 3. `context.no_footer` is a DEAD flag - it appears nowhere in Frappe v16. Code that
#    sets it reads as "this page has no footer" while Frappe renders one anyway. The
#    working mechanism is a `{% block footer %}{% endblock %}` override in the template.
for ctrl in sorted(glob.glob(os.path.join(PORTAL_WWW, "*.py"))):
	checks += 1
	if "context.no_footer" in io.open(ctrl, encoding="utf-8", errors="ignore").read():
		err("%s : sets context.no_footer, which does nothing in Frappe v16. "
		    "Override `{%% block footer %%}` in the template instead."
		    % os.path.basename(ctrl))


# 4. Inline on*= handlers resolve only against GLOBAL scope. This page wraps most of
#    its code in an IIFE, so a helper declared inside it is invisible to a button -
#    the click throws ReferenceError and NOTHING happens, silently. That is exactly
#    how Apply Leave / New Claim died. A handler must be a column-0 `function NAME(`
#    or be attached with `window.NAME =`.
EVENTS = ("onclick=", "onchange=", "oninput=", "onsubmit=",
          "onkeyup=", "onkeydown=", "onfocus=", "onblur=")
NOT_FUNCS = {"if", "for", "while", "return", "function", "typeof", "new", "var",
             "JSON", "Math", "Number", "String", "Array", "Object", "Boolean",
             "parseInt", "parseFloat", "isNaN", "encodeURIComponent",
             "decodeURIComponent", "alert", "confirm", "prompt", "setTimeout",
             "setInterval", "rgba", "rgb", "url", "translate", "rotate", "scale"}
CONCAT = re.compile(chr(39) + r"[^']*?[+][^+]*?[+][^']*?" + chr(39), re.S)
BSQ = chr(92) + chr(34)      # backslash-quote, as it appears in JS-built HTML
IDENT = re.compile(r"(?<![.\w$])([A-Za-z_$][\w$]*)\s*\(")

for page in sorted(glob.glob(os.path.join(PORTAL_WWW, "*.html"))):
	name = os.path.basename(page)
	html = io.open(page, encoding="utf-8-sig", errors="ignore").read()

	handlers = set()
	for ev in EVENTS:
		i = 0
		while True:
			i = html.find(ev, i)
			if i < 0:
				break
			# Stop at the attribute's own closing quote. Handlers also appear inside
			# JS-generated HTML, where the quotes are backslash-escaped.
			rest = html[i + len(ev):]
			if rest.startswith(BSQ):
				end = rest.find(BSQ, len(BSQ))
				seg = rest[len(BSQ):end] if end > 0 else ""
			elif rest[:1] in ('"', "'"):
				q = rest[0]
				end = rest.find(q, 1)
				seg = rest[1:end] if end > 0 else ""
			else:
				seg = ""
			# Handlers built by JS contain concatenated expressions such as
			#   onclick=\"f('  +  esc(x)  +  ')\"
			# The concatenated part runs at BUILD time in the enclosing scope, not on
			# click, so drop it before looking for handler names.
			seg = CONCAT.sub("", seg)
			handlers.update(n for n in IDENT.findall(seg) if n not in NOT_FUNCS)
			i += len(ev)
	if not handlers:
		continue

	reachable = set(re.findall(r"^function ([A-Za-z_$][\w$]*)", html, re.M))
	reachable |= set(re.findall(r"window\.([A-Za-z_$][\w$]*)\s*=", html))
	checks += 1
	dead = sorted(h for h in handlers if h not in reachable)
	if dead:
		err("%s : inline handler(s) not reachable from global scope: %s - the click "
		    "throws ReferenceError and nothing happens. Declare at top level or "
		    "attach with `window.NAME =`." % (name, ", ".join(dead)))


# 5. Cross-app imports into the vendored hrms tree. A wrong module path raises
#    ImportError only when that code path first runs - and if the caller swallows
#    the failure (a front-end error handler that just hides a panel), it is silent.
#    hrms lives in this repo, so the symbol can be resolved at build time.
HRMS_ROOT = os.path.join(REPO, "hrms")

def module_level_assigned(py_file):
	"""Names bound by a top-level `X = ...` or `X: T = ...`. Section 5 only: an
	import may take a constant, but a hooks.py or patches.txt handler may not be one."""
	try:
		tree = ast.parse(io.open(py_file, encoding="utf-8-sig", errors="ignore").read())
	except (OSError, SyntaxError):
		return set()
	out = set()
	for n in tree.body:
		targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(n, ast.AnnAssign) else []
		for t in targets:
			out.update(x.id for x in ast.walk(t) if isinstance(x, ast.Name))
	return out


for app_dir in APPS:
	for py in glob.glob(os.path.join(REPO, app_dir, "**", "*.py"), recursive=True):
		try:
			tree = ast.parse(io.open(py, encoding="utf-8-sig", errors="ignore").read())
		except SyntaxError:
			continue
		for node in ast.walk(tree):
			if not isinstance(node, ast.ImportFrom) or not node.module:
				continue
			if not node.module.startswith("hrms."):
				continue
			checks += 1
			rel = node.module.replace(".", os.sep)
			cand = [os.path.join(HRMS_ROOT, rel + ".py"),
			        os.path.join(HRMS_ROOT, rel, "__init__.py")]
			src = next((c for c in cand if os.path.exists(c)), None)
			where = "%s -> %s" % (os.path.relpath(py, REPO).replace(os.sep, "/"), node.module)
			if src is None:
				err("%s : module does not exist in the hrms tree" % where)
				continue
			names = defined_names(src)
			if names is None:
				continue
			names |= module_level_assigned(src)
			# `from pkg import submodule`: a sibling .py or package counts as defined
			pkg_dir = os.path.dirname(src) if src.endswith("__init__.py") else None
			missing = [a.name for a in node.names
			           if a.name != "*" and a.name not in names
			           and not (pkg_dir and (
			               os.path.isfile(os.path.join(pkg_dir, a.name + ".py")) or
			               os.path.isfile(os.path.join(pkg_dir, a.name, "__init__.py"))))]
			if missing:
				err("%s : %s not defined there" % (where, ", ".join(missing)))


# ── Doctype controllers must define the class Frappe will look for ─────────
#
# Frappe builds the controller class name by ONLY stripping spaces and hyphens
# from the doctype name. It does NOT capitalise. So "Mode of Payment" resolves
# to `ModeofPayment` - lowercase o - and a file defining `ModeOfPayment` fails
# with ImportError.
#
# That is not a crash you get to see. `remove_orphan_doctypes()` treats an
# ImportError as "this doctype no longer exists in code" and DELETES the DocType
# record on every migrate. It happened for real to Mode of Payment: our hrms
# fork carried a hand-written stub with the wrong capitalisation, so every
# migrate destroyed ERPNext's doctype and left 18 fields pointing at nothing.
#
# The whole failure is one letter, and nothing reports it.
CONTROLLER_ROOTS = ["alvoraa_goals", "alvoraa_portal", "hrms"]

for app_dir in CONTROLLER_ROOTS:
	root = os.path.join(REPO, app_dir)
	for jf in glob.glob(os.path.join(root, "**", "*.json"), recursive=True):
		folder = os.path.basename(os.path.dirname(jf))
		if os.path.basename(jf) != folder + ".json":
			continue                      # not a doctype definition
		try:
			d = json.load(io.open(jf, encoding="utf-8-sig"))
		except Exception:
			continue
		if not isinstance(d, dict) or d.get("doctype") != "DocType" or d.get("custom"):
			continue
		py = jf[:-5] + ".py"
		if not os.path.exists(py):
			continue                      # some doctypes ship no controller
		checks += 1
		want = (d.get("name") or "").replace(" ", "").replace("-", "")
		names = defined_names(py)
		if names is None:
			continue
		if want not in names:
			err("%s : doctype '%s' needs class '%s', but the controller defines %s. "
			    "Frappe strips spaces without capitalising, so this doctype would be "
			    "deleted as an orphan on every migrate."
			    % (os.path.relpath(py, REPO).replace(os.sep, "/"),
			       d.get("name"), want, sorted(names & {want.lower(), want.upper()} or
			                                   {n for n in names if n.lower() == want.lower()})
			       or "no matching class"))


# ── Our apps must not redefine a doctype Frappe or ERPNext already owns ────
#
# Apps sync in install order, and hrms syncs AFTER erpnext. So a doctype defined
# in both places is not a merge - ours simply WINS, and ERPNext's real definition
# is thrown away.
#
# This happened, and it was expensive. One commit swept 14 stub copies of ERPNext
# doctypes into the hrms fork: a 10-field `Company` against ERPNext's 131, a
# 5-field `Account` against 21, a `Fiscal Year` missing `auto_created`. Every site
# then ran on the stubs. The chart of accounts could not be built, so ERPNext's
# setup wizard died halfway - which is why every new tenant kept meeting
# "Setup your organization" no matter how many times we "fixed" it.
#
# Nothing reported any of it. The class-name check above did not catch it either,
# because the stubs had the right class names; they were just smaller.
#
# The upstream list is read from the installed bench when available. Without a
# bench (a bare CI checkout) the check is skipped rather than guessed at - a
# hardcoded list of 811 doctype names would rot within one upgrade.
UPSTREAM_APPS = ("frappe", "erpnext")


def _find_bench_apps():
	"""Locate an installed bench's apps/ directory, or None.

	Probed rather than hardcoded: the container puts it at /home/frappe, CI at
	/home/runner, and a developer may have it anywhere. A single hardcoded path
	makes the check SKIP silently in every environment but one - which is the
	same shape of failure it exists to catch.
	"""
	env = os.environ.get("BENCH_APPS_PATH")
	if env:
		return env if os.path.isdir(os.path.join(env, "frappe")) else None

	candidates = [
		"/home/frappe/frappe-bench/apps",
		os.path.expanduser("~/frappe-bench/apps"),
		os.path.join(os.path.dirname(REPO), "frappe-bench", "apps"),
	]
	for c in candidates:
		if os.path.isdir(os.path.join(c, "frappe")):
			return c
	return None


BENCH_APPS = _find_bench_apps()

def _upstream_doctypes():
	if not BENCH_APPS:
		return None
	found = {}
	for app in UPSTREAM_APPS:
		root = os.path.join(BENCH_APPS, app)
		if not os.path.isdir(root):
			return None                      # no bench here - skip, do not guess
		for dirpath, _dirs, files in os.walk(root):
			fname = os.path.basename(dirpath) + ".json"
			if fname not in files:
				continue
			try:
				d = json.load(io.open(os.path.join(dirpath, fname), encoding="utf-8-sig"))
			except Exception:
				continue
			if isinstance(d, dict) and d.get("doctype") == "DocType" and not d.get("custom"):
				found[d.get("name")] = app
	return found


_upstream = _upstream_doctypes()
if _upstream is None:
	print("note: no bench found - skipping the doctype-shadowing check "
	      "(set BENCH_APPS_PATH to run it)")
else:
	for app_dir in CONTROLLER_ROOTS:
		for jf in glob.glob(os.path.join(REPO, app_dir, "**", "*.json"), recursive=True):
			folder = os.path.basename(os.path.dirname(jf))
			if os.path.basename(jf) != folder + ".json":
				continue
			try:
				d = json.load(io.open(jf, encoding="utf-8-sig"))
			except Exception:
				continue
			if not isinstance(d, dict) or d.get("doctype") != "DocType" or d.get("custom"):
				continue
			checks += 1
			owner = _upstream.get(d.get("name"))
			if owner:
				err("%s : doctype '%s' is already owned by %s. Ours syncs later and "
				    "REPLACES it, silently losing every field the upstream version has. "
				    "Extend it with custom fields instead (see hrms/setup.py)."
				    % (os.path.relpath(jf, REPO).replace(os.sep, "/"), d.get("name"), owner))


print("app integrity: %d checks" % checks)
if errors:
	print("FAIL - %d problem(s):" % len(errors))
	for e in errors:
		print("   " + e)
	sys.exit(1)
print("OK - all consistent")
