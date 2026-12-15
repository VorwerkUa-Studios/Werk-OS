import importlib.util
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODULE_SPEC = importlib.util.spec_from_file_location(
    "check_upstream_community", ROOT / "scripts" / "check-upstream-community.py"
)
if MODULE_SPEC is None or MODULE_SPEC.loader is None:
    raise RuntimeError("Could not load upstream community checker")
community = importlib.util.module_from_spec(MODULE_SPEC)
sys.modules[MODULE_SPEC.name] = community
MODULE_SPEC.loader.exec_module(community)


class UpstreamCommunityTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
        self.feed = community.Feed(
            "sched-ext/scx discussions",
            "https://github.com/sched-ext/scx/discussions.atom",
            "github.com",
            "/sched-ext/scx/discussions/",
        )

    def test_atom_feed_filters_old_entries_and_escapes_titles(self):
        payload = b"""<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>recent</id>
            <title>CVE [#1] &lt;script&gt; | details</title>
            <updated>2026-12-14T10:00:00Z</updated>
            <link rel="alternate" href="https://github.com/sched-ext/scx/discussions/1"/>
          </entry>
          <entry>
            <id>old</id>
            <title>Old topic</title>
            <updated>2026-12-01T10:00:00Z</updated>
            <link rel="alternate" href="https://github.com/sched-ext/scx/discussions/2"/>
          </entry>
        </feed>"""

        signals = community.parse_feed(payload, self.feed, self.now)
        report = community.render_report(signals, self.now)

        self.assertEqual(len(signals), 1)
        self.assertIn("CVE \\[\\#1\\]", report)
        self.assertNotIn("<script>", report)
        self.assertNotIn("Old topic", report)

    def test_rejected_kernel_cve_notices_are_not_reported_as_findings(self):
        feed = community.FEEDS[0]
        payload = b"""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><id>rejected</id><title>REJECTED: CVE-2026-1</title>
          <updated>2026-12-14T11:00:00Z</updated>
          <link href="https://lore.kernel.org/linux-cve-announce/rejected/"/></entry>
          <entry><id>valid</id><title>CVE-2026-2: kernel fix</title>
          <updated>2026-12-14T10:00:00Z</updated>
          <link href="https://lore.kernel.org/linux-cve-announce/valid/"/></entry>
        </feed>"""

        signals = community.parse_feed(payload, feed, self.now)

        self.assertEqual([signal.title for signal in signals], ["CVE-2026-2: kernel fix"])

    def test_feed_rejects_external_links_and_entity_declarations(self):
        external_link = b"""<feed xmlns="http://www.w3.org/2005/Atom">
          <entry><id>unsafe</id><title>Unsafe</title>
          <updated>2026-12-14T10:00:00Z</updated>
          <link href="https://example.com/topic"/></entry>
        </feed>"""
        with self.assertRaises(ValueError):
            community.parse_feed(external_link, self.feed, self.now)

        entity_feed = b'<!DOCTYPE feed [<!ENTITY x "boom">]><feed/>'
        with self.assertRaises(ValueError):
            community.parse_feed(entity_feed, self.feed, self.now)


if __name__ == "__main__":
    unittest.main()
