from unittest.mock import patch

import frappe


def ensure_item_group():
	"""Return an Item Group, creating one only if the site has none."""
	existing = frappe.get_value("Item Group", {"is_group": 0}, "name") or frappe.get_value(
		"Item Group", {}, "name"
	)
	if existing:
		return existing
	doc = frappe.get_doc({"doctype": "Item Group", "item_group_name": "Alvoraa Test Group"})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_uom():
	"""Return a UOM, creating one only if the site has none."""
	for candidate in ("Nos", "Unit"):
		if frappe.db.exists("UOM", candidate):
			return candidate
	existing = frappe.get_value("UOM", {}, "name")
	if existing:
		return existing
	doc = frappe.get_doc({"doctype": "UOM", "uom_name": "Nos"})
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_item(item_code):
	"""Create (or reuse) an Item so a Vendor Order Item can link to it.

	`Vendor Order Item.sku` is a required Link to Item. The tests use literal SKU codes
	- SKU-A, TEST-SKU-001 and so on - which exist on a developer machine that has been
	seeded but on no fresh site, so every order insert failed with LinkValidationError.

	Same lesson as the goals suite: a test should create what it links to.
	"""
	if frappe.db.exists("Item", item_code):
		return item_code

	doc = frappe.get_doc(
		{
			"doctype": "Item",
			"item_code": item_code,
			"item_name": item_code,
			"item_group": ensure_item_group(),
			"stock_uom": ensure_uom(),
			"is_stock_item": 0,
		}
	)
	doc.flags.ignore_permissions = True
	doc.insert(ignore_permissions=True)
	frappe.db.commit()
	return doc.name


def ensure_items(*item_codes):
	"""Convenience wrapper for the several SKUs a test module uses."""
	return [ensure_item(code) for code in item_codes]


def ensure_fiscal_years(*dates):
	"""Active April-March fiscal years covering `dates` (default: today and a year ago).

	A brand-new test site has no Fiscal Year at all. Tests that post a Sales Invoice
	or a Salary Structure Assignment used to get one only because another module
	(test_leave_year) happened to run earlier and commit it. Frappe discovers test
	files in directory order, and adding a file changes that order: on 24 Sep 2026
	CI started failing 15 tests with "Date 2026-09-24 is not in any active Fiscal
	Year" after a new test file was added. So a test that needs a year makes it.

	Reuses the names test_leave_year uses, never creates an overlapping year, and
	commits: get_fiscal_year runs its own cached query.
	"""
	from erpnext.accounts.utils import FiscalYearError, get_fiscal_year
	from frappe.utils import add_days, getdate, nowdate

	for d in (dates or (nowdate(), add_days(nowdate(), -365))):
		d = getdate(d)
		try:
			get_fiscal_year(d)
			continue
		except FiscalYearError:
			pass
		start = d.year if d.month >= 4 else d.year - 1
		name = f"TEST-{start}-{start + 1}"
		if frappe.db.exists("Fiscal Year", name):
			frappe.db.set_value("Fiscal Year", name, "disabled", 0)
		else:
			doc = frappe.get_doc({
				"doctype": "Fiscal Year",
				"year": name,
				"year_start_date": f"{start}-04-01",
				"year_end_date": f"{start + 1}-03-31",
				"auto_created": 0,
				"disabled": 0,
			})
			doc.flags.ignore_permissions = True
			doc.insert(ignore_permissions=True)
		frappe.db.commit()
		frappe.cache.delete_value("fiscal_years")


def set_org_switch(key, value="1"):
	"""Set an Organisation Settings switch (late rules, attendance scoring) for a
	test, and return a function that puts the old value back.

	Use it as `cls.addClassCleanup(set_org_switch(KEY))`. Defaults are cached,
	so a rollback alone would leave the cache saying "on" for the next suite.
	"""
	before = frappe.db.get_default(key)
	frappe.db.set_default(key, value)
	return lambda: frappe.db.set_default(key, before or "")


def ensure_gender():
	"""Return a Gender, creating one only if the site has none.

	Employee.gender is a required Link. A test site that skipped the setup
	wizard has no Gender rows, so a hard-coded "Male" is not a record and the
	insert dies with LinkValidationError. Same idea as `_gender()` in
	test_payroll_flags.
	"""
	existing = frappe.db.get_value("Gender", {}, "name")
	if existing:
		return existing
	return frappe.get_doc({"doctype": "Gender", "gender": "Other"}).insert(
		ignore_permissions=True).name


def ensure_warehouse_type():
	"""Make the "Transit" Warehouse Type, if the site does not have it.

	Inserting a Company runs ERPNext's `create_default_warehouses`, and its
	"Goods In Transit" warehouse links to Warehouse Type "Transit". That record
	arrives with the setup wizard, which a bare test site never ran, so the
	Company insert dies with LinkValidationError. It used to pass in CI only
	because an earlier module in the same batch had made it.
	"""
	if not frappe.db.exists("Warehouse Type", "Transit"):
		frappe.get_doc({"doctype": "Warehouse Type", "name": "Transit"}).insert(
			ignore_permissions=True)
	return "Transit"


def today_is(date):
	"""Make Frappe's `nowdate()` / `today()` answer `date` ("yyyy-mm-dd") inside a `with`.

	Frappe builds "today" from one function, so patching it there moves every
	module that imported `nowdate` by name. The clock starts at noon on `date`
	and keeps ticking: a stopped clock makes Frappe think a document it has
	just saved was changed by somebody else.
	"""
	import datetime
	from unittest.mock import patch

	from frappe.utils import get_datetime

	start, began = get_datetime("%s 12:00:00" % date), datetime.datetime.now()
	return patch("frappe.utils.data.now_datetime",
	             side_effect=lambda: start + (datetime.datetime.now() - began))


def todayable():
	"""ALV-789 (owner, 25 Dec 2026): the four away reasons cannot be started for today. The filing-window tests are
	about which DAYS may be asked for, and today is the day they must reach, so they file as a request that predates
	that rule: only that one check is off. The rule itself is tested in `test_away_reason_times_alv789`."""
	from alvoraa_portal import punch_fix
	return patch.object(punch_fix, "refuse_away_today", lambda *a, **k: None)


def predated():
	"""ALV-770/789: a one-day request for one of the four away reasons (On Duty, Work From Home, Field Work, Training)
	with no time, on an Absent day with no scan, is refused at filing. A test that is about something else files such
	a request as one that predates the rule: only that filing refusal is switched off, for those four reasons only,
	and the approval check stays real. Use as `with predated():` or start it in setUp with `addCleanup(stop)`."""
	from alvoraa_portal import punch_fix
	real = punch_fix.refuse_no_time_on_no_punch_day
	return patch.object(punch_fix, "refuse_no_time_on_no_punch_day",
	                    lambda d, at: None if at == "filing" and d.reason in punch_fix.AWAY_REASONS else real(d, at))
