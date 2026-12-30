import json
from pathlib import Path
import tempfile
import unittest

from generate_dashboard import render


class DashboardSnapshotTest(unittest.TestCase):
    def test_current_counts_and_problems_use_only_latest_run(self):
        rows = [
            ("2026-01-01", "test", "Example", "old", "dead"),
            ("2026-01-01", "retired", "Retired", "retired", "dead"),
            ("2026-01-02", "test", "Example", "new", "alive"),
            ("2026-01-02", "test", "Example", "alternate", "blocked"),
        ]
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / "history.jsonl"
            with history.open("w", encoding="utf-8") as handle:
                for date, name, channel, source, state in rows:
                    handle.write(json.dumps({
                        "checked_at": f"{date}T00:00:00Z",
                        "list": name,
                        "channel": channel,
                        "url": f"https://example.invalid/{source}.m3u8",
                        "state": state,
                    }) + "\n")
            html = render(history, generated_at="2026-01-02T00:00:00Z")

        self.assertIn("2 channels &middot; 1 lists", html)
        self.assertIn("https://example.invalid/alternate.m3u8", html)
        self.assertNotIn("https://example.invalid/old.m3u8", html)
        self.assertNotIn("https://example.invalid/retired.m3u8", html)
        self.assertIn("Alive share over time, 2026-01-01 to 2026-01-02", html)
