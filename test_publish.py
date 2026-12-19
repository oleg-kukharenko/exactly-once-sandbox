"""python3 -m unittest -v — the safeguards hold, and each switch breaks one."""
import subprocess
import sys
import unittest
from pathlib import Path

from publish import scenario

HERE = Path(__file__).parent


class Safeguards(unittest.TestCase):
    def test_late_retry_sends_the_decided_channels(self):
        _, bus = scenario("late-retry")
        self.assertEqual(bus, [("decision.made:x1", "site")])

    def test_redelivery_leaves_one_message(self):
        _, bus = scenario("redelivery")
        self.assertEqual(len(bus), 1)

    def test_published_draft_is_skipped(self):
        lines, _ = scenario("late-retry")
        self.assertEqual(lines[-1], "skipped: published")


class Bugs(unittest.TestCase):
    """Each test turns one safeguard off and shows the bug it prevents."""

    def test_without_dedupe_redelivery_double_posts(self):
        _, bus = scenario("redelivery", dedupe=False)
        self.assertEqual(len(bus), 2)

    def test_without_snapshot_late_retry_changes_the_channels(self):
        _, bus = scenario("late-retry", from_snapshot=False)
        self.assertEqual(bus, [("decision.made:x1", "site,telegram")])


class Article(unittest.TestCase):
    def test_example_prints_what_the_article_says(self):
        out = subprocess.check_output([sys.executable, str(HERE / "example.py")], text=True)
        self.assertEqual(out.splitlines(), [
            "crashed in publishing",
            "published to site",
            "skipped: published",
            "1 message on the bus, channels: site",
        ])


if __name__ == "__main__":
    unittest.main()
