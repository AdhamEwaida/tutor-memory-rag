import unittest

from tutor.data import Fixtures
from tutor.sonic import lookup, prepare


class VoiceBridge(unittest.TestCase):
    def test_scoped_lookup(self):
        source = Fixtures()
        start = prepare(source, "sara", [])
        self.assertEqual(start["lesson_id"], "P01")
        info = lookup(source, "sara", [], "P01", "dashboard")
        self.assertIn("S01", [r["id"] for r in info["memory"]])
        self.assertNotIn("S01", str(lookup(source, "omar", [], "R01", "dashboard")))

    def test_no_unknown_voice_lesson(self):
        with self.assertRaises(ValueError):
            lookup(Fixtures(), "omar", [], "no", "dashboard")
