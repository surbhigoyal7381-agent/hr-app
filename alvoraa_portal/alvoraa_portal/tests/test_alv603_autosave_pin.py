"""ALV-603: the appraisal form saves by itself, one field at a time.

The page now sends only the box that changed. That is safe only while the server
stamps a rating when a RATING arrives, and never when only a comment arrives
(a stamp resets the "numbers changed" flag). This pin reads the source, so it
needs no site and cannot be fooled by test data. Break it by moving the
stamp_rating call out of `if rating is not None`.
"""

import ast
import os
import unittest

_SRC = os.path.join(os.path.dirname(__file__), "..", "..", "..", "alvoraa_goals", "alvoraa_goals", "review_items.py")


def _set_item_rating():
	tree = ast.parse(open(_SRC, encoding="utf-8").read())
	return next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "set_item_rating")


class TestAlv603CommentNeverStamps(unittest.TestCase):
	def test_a_comment_alone_never_stamps_the_rating(self):
		fn = _set_item_rating()
		stamps = []

		def walk(node, guards):
			for child in ast.iter_child_nodes(node):
				if isinstance(child, ast.Call) and getattr(child.func, "id", "") == "stamp_rating":
					stamps.append(guards)
				walk(child, guards + [ast.unparse(child.test)] if isinstance(child, ast.If) else guards)

		walk(fn, [])
		self.assertEqual(len(stamps), 1, "set_item_rating should stamp in exactly one place")
		self.assertIn("rating is not None", stamps[0], "the stamp must sit inside `if rating is not None`")
