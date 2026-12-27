"""Hidden-test verifier, run INSIDE the verifier container.

Usage: python verify_pytest.py <project folder> <folder with `files/` and `list.txt`>
  1. copy the hidden test files (relative to the project) over the agent's project;
  2. run pytest on the ids of list.txt;
  3. write /logs/verifier/ctrf.json (one entry per test) and reward.txt (1 if all pass, else 0).
Standard library only.
"""
import json
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path("/logs/verifier")


def main(project, tests):
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copytree(tests / "files", project, dirs_exist_ok=True)
    ids = [l.strip() for l in (tests / "list.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    junit = OUT / "junit.xml"
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
                        f"--junitxml={junit}", *ids], cwd=project, capture_output=True, text=True)
    print(r.stdout[-4000:], r.stderr[-2000:])
    seen = {}
    if junit.exists():
        for case in ET.parse(junit).getroot().iter("testcase"):
            name = f"{case.get('classname')}::{case.get('name')}"
            seen[name] = not any(e.tag in ("failure", "error", "skipped") for e in case)
    passed = sum(seen.values())
    total = max(len(seen), len(ids))
    (OUT / "ctrf.json").write_text(json.dumps({"results": {
        "tool": {"name": "pytest"}, "summary": {"tests": total, "passed": passed},
        "tests": [{"name": n, "status": "passed" if ok else "failed"} for n, ok in seen.items()]}}, indent=2))
    ok = r.returncode == 0 and len(seen) >= len(ids) and passed == len(seen)
    (OUT / "reward.txt").write_text("1\n" if ok else "0\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
