import contextlib
import io
import sys
import unittest
from unittest.mock import patch

import check_channels


class CheckChannelsCliTest(unittest.TestCase):
    def test_rejects_nonpositive_attempts(self):
        for value in ("0", "-1"):
            with self.subTest(attempts=value):
                argv = ["check_channels.py", "--attempts", value]
                stderr = io.StringIO()
                with patch.object(sys, "argv", argv), contextlib.redirect_stderr(stderr):
                    with self.assertRaises(SystemExit) as error:
                        check_channels.parse_args()

                self.assertEqual(error.exception.code, 2)
                self.assertIn("--attempts must be at least 1", stderr.getvalue())
