import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from textwrap import dedent
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "pr_check.yml"


class PRCheckTest(unittest.TestCase):
    def test_gate_only_touches_new_active_urls_within_each_list(self):
        select, summarize = re.findall(
            r"^ {10}python3 -[^\n]*<<'PYEOF'\n(.*?)^ {10}PYEOF$",
            WORKFLOW.read_text(encoding="utf-8"),
            re.MULTILINE | re.DOTALL,
        )
        with TemporaryDirectory() as directory:
            repo = Path(directory)
            (repo / "lists").mkdir()
            shutil.copy(ROOT / "check_channels.py", repo)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", *args],
                    cwd=repo, text=True,
                ).strip()

            def write_list(name, content):
                (repo / "lists" / f"{name}.md").write_text(content, encoding="utf-8")

            git("init", "-q")
            write_list("alpha", dedent("""\
                | 1 | Shared | [>](https://example.invalid/shared) |
                | 2 | Changed | [>](https://example.invalid/old) |
                | 3 | Restored | [x](https://example.invalid/restored) |
                | 4 | Disabled | [x](https://example.invalid/disabled) |
                """))
            git("add", "lists")
            git("commit", "-qm", "Base")
            base = git("rev-parse", "HEAD")
            write_list("alpha", dedent("""\
                | 5 | Shared | [>](https://example.invalid/shared) | New EPG |
                | 2 | Changed | [>](https://example.invalid/new) |
                | 3 | Restored | [>](https://example.invalid/restored) |
                | 4 | Disabled | [x](https://example.invalid/invalid-new) |
                """))
            write_list("beta", "| 1 | New Shared | [>](https://example.invalid/shared) |\n")
            git("add", "lists")
            git("commit", "-qm", "Update lists")

            env = dict(os.environ, GITHUB_STEP_SUMMARY=str(repo / "summary"))
            subprocess.run([sys.executable, "-c", dedent(select), base], cwd=repo, env=env, check=True)
            rows = [
                {"list": name, "channel": name, "state": "dead", "url": "https://example.invalid/shared"}
                for name in ("alpha", "beta")
            ]
            results = repo / "pr_run.jsonl"
            summarize_command = [sys.executable, "-c", dedent(summarize)]
            results.write_text(json.dumps(rows[0]) + "\n", encoding="utf-8")
            subprocess.run(summarize_command, cwd=repo, env=env, check=True)

            (repo / "summary").write_text("", encoding="utf-8")
            results.write_text(
                "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8",
            )
            result = subprocess.run(summarize_command, cwd=repo, env=env)
            self.assertEqual(result.returncode, 1)
            summary = (repo / "summary").read_text(encoding="utf-8")
            self.assertIn("This check fails: 1 channel(s)", summary)
            self.assertIn("Pre-existing streams with issues (1)", summary)
            streams = json.loads((repo / "pr_lists.json").read_text(encoding="utf-8"))
            self.assertEqual(
                streams["changed_streams"],
                [
                    ["alpha", "https://example.invalid/new"],
                    ["alpha", "https://example.invalid/restored"],
                    ["beta", "https://example.invalid/shared"],
                ],
            )


if __name__ == "__main__":
    unittest.main()
