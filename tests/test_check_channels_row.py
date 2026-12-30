"""Tests for how check_channels.py reads a channel row."""

import unittest

from check_channels import ROW


class RowTest(unittest.TestCase):
    """The URL of a row must be read in full."""

    def test_reads_the_whole_url(self):
        """Parentheses inside a URL do not end it early."""
        for url in (
            "https://example.com/live/index.m3u8",
            "https://example.com/Live/channel(name)/index.m3u8",
            "https://example.com/preview.ism/manifest(format=mpd,audio-only=false)",
        ):
            with self.subTest(url=url):
                row = f'| 1 | Name | [>]({url}) | <img src="https://example.com/a_(b).png"/> | id |'
                match = ROW.match(row)
                self.assertIsNotNone(match)
                self.assertEqual(match.group(3), url)


if __name__ == "__main__":
    unittest.main()
