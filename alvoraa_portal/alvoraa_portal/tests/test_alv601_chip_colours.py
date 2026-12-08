"""ALV-601: no status chip may have the same colour for its text and its background.

Reads the portal source, so it needs no site. It failed on `Feedback Ready`
(text and background both var(--green-lt)).
"""

import os
import re
import unittest

_JS = os.path.join(os.path.dirname(__file__), "..", "public", "js", "ess", "portal.js")


class TestAlv601ChipsAreReadable(unittest.TestCase):
	def test_no_chip_has_its_text_colour_equal_to_its_background(self):
		text = open(_JS, encoding="utf-8").read()
		same = [
			text.count("\n", 0, m.start()) + 1
			for m in re.finditer(r'bg:\s*"(var\([^"]+\))"\s*,\s*color:\s*"\1"', text)
		]
		self.assertEqual(same, [], "chip text is invisible on these lines of portal.js")
