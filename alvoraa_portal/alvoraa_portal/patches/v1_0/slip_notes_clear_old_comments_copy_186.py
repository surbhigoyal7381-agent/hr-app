"""Slice 186 (ALV-708), Dec 2026: empty the `_comments` copy on every Salary Slip once.

Slice 186 empties the copy whenever a note is saved, but only from the release on. A note written before the
release keeps its first words in the slip's own `_comments` column, and a list read of Salary Slip that asks for
that column hands them to anyone who can list slips (found on ppj.dev, 18 Dec 2026). The notes themselves stay
as Comment rows, so HR loses nothing: the Desk form reads Comment, not this copy. Safe to run twice."""
import frappe


def execute():
	frappe.db.set_value("Salary Slip", {"_comments": ["is", "set"]}, "_comments", None, update_modified=False)
