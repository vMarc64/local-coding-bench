"""The names of the hidden checks of tb3 are never shown: no file of the repository may hold one, only their number.

No list of them is written here. The pattern of a name is enough; where the task has been downloaded (work folder,
not tracked), every name is also looked for without its prefix, and so are the folders of the hidden fixtures.
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lib import report  # noqa: E402

UPSTREAM = ROOT / "work" / "cache" / "downloads" / "tb3-bun-sourcemap-leak" / "tests"
NAME = re.compile(r"HC_[A-Za-z0-9]+_\w+")


def repository():
    """Text of every file git tracks, or would with the next `git add`."""
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT,
                            capture_output=True, check=True).stdout.decode("utf-8")
    for name in filter(None, listed.split("\0")):
        if (ROOT / name).is_file():
            yield name, name + "\n" + (ROOT / name).read_text(encoding="utf-8", errors="replace")


class HiddenNames(unittest.TestCase):
    def found(self, pattern):
        """File and count only: a failing test must not print the names either."""
        return {name: len(hits) for name, text in repository() if (hits := pattern.findall(text))}

    def test_no_name_in_the_repository(self):
        self.assertEqual(self.found(NAME), {})

    @unittest.skipUnless(UPSTREAM.exists(), "tb3 is not downloaded (`python bench.py check`)")
    def test_no_other_form_in_the_repository(self):
        checks = (UPSTREAM / "checks.py").read_text(encoding="utf-8")
        words = [n[3:] for n in re.findall(r"^def (HC_\w+)", checks, re.M)]
        self.assertGreater(len(words), 30, "the checks are no longer read: the pattern of this test is out of date")
        words += [p.name for d in ("*", "*/*") for p in (UPSTREAM / "fixtures").glob(d) if p.is_dir()]
        self.assertEqual(self.found(re.compile("|".join(map(re.escape, words)))), {})

    def test_report_gives_only_the_number(self):
        run = {"success": False, "passed": 34, "total": 36, "failed_tests": ["a::made_up_one", "made_up_two"]}
        self.assertEqual(report.why(run), "2 hidden tests failed")


if __name__ == "__main__":
    unittest.main()
