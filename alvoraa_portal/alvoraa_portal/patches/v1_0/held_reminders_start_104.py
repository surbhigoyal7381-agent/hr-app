"""Slice 104, Dec 2026: the held-day reminder starts ON, from 1 Dec 2026, for every company that already
holds odd-punch days. Companies without that switch are left alone. Runs before after_migrate, so it makes
the Company fields itself first. Safe to run twice: a company that already has a start date keeps it."""
import frappe

from alvoraa_portal import held_day as hd

START = "2026-12-01"


def execute():
	hd.after_migrate()
	for name in frappe.get_all(hd.COMPANY, filters={hd.SWITCH: 1, hd.REMIND_FROM: ["is", "not set"]}, pluck="name"):
		frappe.db.set_value(hd.COMPANY, name, {hd.REMIND: 1, hd.REMIND_FROM: START}, update_modified=False)
