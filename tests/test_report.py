"""The report makes a section and a summary line by itself for a new model, and touches nothing else.

Run: python -m unittest discover -s tests
"""
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from lib import report  # noqa: E402

FAKE = {
    "label": "fake", "started": "2027-03-01T10:00:00",
    "model": {"title": "Fake Model 12B", "quantization": "Q4", "source": "https://example.com/fake"},
    "engine": {"title": "FakeEngine", "version": "9.9", "source": "https://example.com/engine", "command": "fake -c 65536"},
    "settings": {"context": 65536, "draft": "none", "effort": "high"},
    "speed": [{"size": "60K", "run": n, "prompt_tokens": 60000, "completion_tokens": 1024, "read_tps": 1000.0,
               "write_tps": w, "memory": {"server_vram_gib": 10, "server_gpu_shared_gib": 0.2}}
              for n, w in ((1, 50.0), (2, 52.0), (3, 48.0))],
    "tasks": [{"task": "mini-bug", "run": 1, "passed": 6, "total": 6, "success": True, "seconds": 30.0,
               "tokens_out": 900, "max_context": 5000}],
}
MINIMAL = {"label": "bare", "started": "2027-03-02T10:00:00", "model": {"name": "bare-model"},
           "engine": {"name": "bare-engine"}, "settings": {"context": 32768}, "speed": [], "tasks": []}


class Report(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "results").mkdir()
        for f in (ROOT / "results").glob("*.json"):
            shutil.copy(f, self.root / "results")
        shutil.copy(ROOT / "ranking.json", self.root)
        for name in ("HOW_TO_READ.md", "ANALYSIS.md", "README.md"):
            (self.root / name).write_text("by hand", encoding="utf-8")

    def without_my_account_runs(self):
        """For the tests which add their own runs of another agent and count the rows: also those against my server."""
        for pattern in ("*-account.json", "*-claude.json"):
            for f in (self.root / "results").glob(pattern):
                f.unlink()

    def pages(self):
        report.write(self.root)
        return [(self.root / n).read_text(encoding="utf-8") for n in ("RESULTS.md", "CAMPAIGNS.md")]

    def add(self, name, data):
        path = self.root / "results" / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_new_model_then_removed(self):
        before = self.pages()
        path = self.add("2027-03-01T1000_fake.json", FAKE)
        results, details = self.pages()
        self.assertIn("## Fake Model 12B on FakeEngine", results)
        summary = next(l for l in results.splitlines() if l.startswith("| [Fake Model 12B]"))
        self.assertIn("60K: 50", summary)
        self.assertIn("Not ranked yet", summary)
        self.assertIn("mini-bug **1/1**", summary)
        self.assertIn("(#fake-model-12b-fakeengine)", summary)
        self.assertIn("fake -c 65536", details)
        dated = re.compile(r"^Last measurement.*$", re.M)
        kept = set(dated.sub("", results).splitlines())
        self.assertEqual([l for l in dated.sub("", before[0]).splitlines() if l not in kept], [])
        path.unlink()
        self.assertEqual(self.pages(), before)

    def test_new_runs_join_the_section_of_their_model(self):
        before = self.pages()[0]
        source = json.loads(next((self.root / "results").glob("*T1835_*.json")).read_text(encoding="utf-8"))
        source.update(started="2027-03-01T10:00:00", tasks=[])
        for r in source["speed"]:
            r["size"], r["prompt_tokens"] = "120K", 125000
        self.add("2027-03-01T1000_again.json", source)
        after = self.pages()[0]
        self.assertEqual(before.count("\n## "), after.count("\n## "))
        self.assertIn("| 120K | 2027-03-01 10:00 | 9 |", after)

    def test_file_with_the_bare_minimum(self):
        self.add("2027-03-02T1000_bare.json", MINIMAL)
        self.assertIn("## bare-model on bare-engine", self.pages()[0])

    def test_only_blocks_with_figures(self):
        results = self.pages()[0]
        self.assertNotRegex(results, r"#+ [^\n]+\n\n(Not measured|None)")
        self.assertIn("Not measured: speed, coding tasks, several conversations in turn, two conversations at once.",
                      results)

    def test_setting_i_keep_is_bold_until_a_later_file_says_no(self):
        self.add("2027-03-01T1000_fake.json", {**FAKE, "kept": True})
        self.assertIn("| **64K, no draft** |", self.pages()[0])
        self.add("2027-03-02T1000_fake.json", {**FAKE, "started": "2027-03-02T10:00:00", "kept": False})
        self.assertNotIn("| **64K, no draft** |", self.pages()[0])

    def test_one_way_to_write_a_duration(self):
        self.assertEqual([report.duration(x) for x in (1.24, 59.4, 59.6, 89, 111, 5400)],
                         ["1.2 s", "59 s", "1 min 00", "1 min 29", "1 min 51", "90 min 00"])
        for page in self.pages():
            tables = "\n".join(l for l in page.splitlines() if l.startswith("| ") and "Note |" not in l)
            self.assertEqual(re.findall(r"\b(?:[6-9]\d|\d{3,}) s\b", tables), [])

    def test_another_agent_is_compared_apart(self):
        self.without_my_account_runs()
        self.add("2027-03-01T1000_fake.json", {**FAKE, "harness": {"name": "pi", "version": "1.8.0"}})
        before = self.pages()[0]
        run = {"task": "mini-bug", "run": 1, "passed": 2, "total": 6, "success": False, "seconds": 99.0,
               "tokens_out": 1234, "max_context": 9000, "first_input_tokens": 4321, "model_seconds": 80.0,
               "first_token_s": 3.0, "tool_seconds": 1.0, "stream_write_tps": 40.0, "refused_calls": 2}
        self.add("2027-03-03T1000_other.json", {
            **FAKE, "label": "other", "started": "2027-03-03T10:00:00", "speed": [], "tasks": [run],
            "harness": {"name": "claude-code", "version": "2.1.352", "settings": {"effort": "high"}}})
        results, details = self.pages()
        # Nothing of it in my ranking, nor in the section of the model.
        own, compared = results.split('<a id="agents"></a>')
        kept = before.split('<a id="more"></a>')[0]
        added = [l for l in own.splitlines() if l not in kept.splitlines() and not l.startswith("Last measurement")]
        self.assertEqual([l for l in added if l], ["Another agent than pi with the same model: [comparison](#agents)."])
        rows = [l for l in compared.splitlines() if l.startswith("| [mini-bug]")]
        self.assertEqual([l.split(" | ")[2:4] for l in rows], [["pi", "**1/1**"], ["Claude Code", "**0/1**"]])
        self.assertIn("| 4,321 |", rows[1])
        self.assertIn("| not measured |", rows[0])
        self.assertIn("effort: high", compared)
        self.assertIn(" · Claude Code</summary>", details)
        self.assertIn("| Time in the model |", details)
        how = (ROOT / "HOW_TO_READ.md").read_text(encoding="utf-8")
        for anchor in re.findall(r"HOW_TO_READ\.md#([\w-]+)", compared):
            self.assertIn(f'<a id="{anchor}">', how)

    def test_claude_models_are_shown_for_scale(self):
        local = {"task": "mini-bug", "run": 1, "passed": 6, "total": 6, "success": True, "seconds": 50.0,
                 "tokens_in": 1, "tokens_cached": 2, "tokens_out": 3, "max_context": 9}
        self.without_my_account_runs()
        self.add("2027-03-01T1000_fake.json", {**FAKE, "tasks": [local],
                                               "harness": {"name": "pi", "version": "1.8.0"}})
        before = self.pages()[0]
        run = {**local, "seconds": 30.0, "tokens_in": 100000, "tokens_cached": 1000000, "tokens_cache_written": 100000,
               "tokens_out": 100000, "stream_write_tps": 181.0, "cost_usd": 3.4, "week_share": 0.01}
        self.add("2027-03-03T1000_sonnet.json", {
            "label": "sonnet", "started": "2027-03-03T10:00:00", "tasks": [run],
            "model": {"name": "claude-sonnet-5-6"}, "engine": {"name": "Anthropic API"}, "settings": {"effort": "high"},
            "harness": {"name": "claude-code", "version": "2.1.352", "settings": {"account": True}}})
        results, details = self.pages()
        own, scale = results.split('<a id="claude"></a>')
        kept = before.split('<a id="more"></a>')[0]
        added = [l for l in own.splitlines() if l not in kept.splitlines() and not l.startswith("Last measurement")]
        self.assertEqual([l for l in added if l], ["The same tasks done by Claude models: [for scale](#claude)."])
        self.assertNotIn('id="agents"', results)
        rows = [l.split(" | ") for l in scale.splitlines() if l.startswith("| [mini-bug]")]
        self.assertEqual(rows[0][1:4], ["Claude Sonnet 5.6", "Claude Code 2.1.352", "high"])
        self.assertIn(["Muse Glimmer 1.5 30B", "Citri, pi", "high"], [r[1:4] for r in rows[1:]])
        self.assertIn(["Muse Glimmer 1.5 30B", "llama.cpp, pi", "high"], [r[1:4] for r in rows[1:]])
        self.assertEqual({r[2].split(", ")[1] for r in rows[1:]}, {"pi"})
        self.assertNotIn("| - |", scale.split("## ")[1])
        # Written, read in all, new, from the cache, put in the cache: the last one is not counted by my servers.
        self.assertIn("| 100,000 | 1,200,000 | 100,000 | 1,000,000 | 100,000 | 181 |", scale)
        self.assertEqual({r[10] for r in rows[1:]}, {"not measured"})
        for page in (results, details):  # the results keep the prices, the pages do not show them
            self.assertNotRegex(page, r"(?i)\busd\b|_usd|\bprice|\$\d|my week")
        self.assertIn("effort high · Claude Code</summary>", details)
        how = (ROOT / "HOW_TO_READ.md").read_text(encoding="utf-8")
        for anchor in re.findall(r"HOW_TO_READ\.md#([\w-]+)", scale):
            self.assertIn(f'<a id="{anchor}">', how)

    def test_ranking_is_data(self):
        def order():
            text = self.pages()[0].split('<a id="older-models">')[0]
            return re.findall(r"^\| (\d+) \| \[([^]]+)\]\([^)]*\) \| \[([^]]+)\]", text, re.M)
        path = self.root / "ranking.json"
        ranking = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(order(), [(str(x["rank"]), x["model"], x["engine"]) for x in ranking if x.get("rank")])
        ranking[0]["rank"], ranking[1]["rank"] = 2, 1
        ranking[1]["use"] = "Something new"
        path.write_text(json.dumps(ranking), encoding="utf-8")
        self.assertEqual(order()[0], ("1", ranking[1]["model"], ranking[1]["engine"]))
        self.assertIn("| Something new |", self.pages()[0])
        path.write_text(json.dumps([{"rank": 1, "model": "Typo", "engine": "Citri"}]), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.pages()
        path.unlink()
        self.assertIn("Not ranked yet", self.pages()[0])

    def test_older_models_are_not_in_the_summary(self):
        summary = self.pages()[0].split("## Summary")[1].split("\n## ")[0]
        for name in ("Qwen3-Coder", "gpt-oss", "Qwen3.8", "Qwen3.5"):
            self.assertNotIn(name, summary)
        self.assertEqual(summary.count("(#older-models)"), 1)

    def test_unusual_data(self):
        self.assertEqual(report.bits("K q5_1, V q5_1"), "K q5_1, V q5_1")
        odd = {**FAKE, "speed": [{"size": "60K", "runs": 3, "read_range": [900, 1100], "write_tps": 50.0}]}
        self.add("2027-03-01T1000_fake.json", odd)
        self.assertIn("| 60K | 2027-03-01 10:00 | 3 | not measured | 50.0 |", self.pages()[0])

    def test_hand_written_pages_are_never_touched(self):
        self.pages()
        for name in ("HOW_TO_READ.md", "ANALYSIS.md", "README.md"):
            self.assertEqual((self.root / name).read_text(encoding="utf-8"), "by hand")

    def test_every_link_between_the_pages(self):
        """The committed pages are up to date, and each link leads to an existing file and anchor."""
        fresh = dict(zip(("RESULTS.md", "CAMPAIGNS.md"), self.pages()))
        names = ("README.md", "RESULTS.md", "HOW_TO_READ.md", "ANALYSIS.md", "CAMPAIGNS.md", "USAGE.md")
        text = {n: (ROOT / n).read_text(encoding="utf-8") for n in names}
        for name, page in fresh.items():
            self.assertEqual(text[name], page, f"{name}: run python bench.py report")
        ids = {n: re.findall(r'<a id="([^"]+)"', page) for n, page in text.items()}
        for name, page in text.items():
            self.assertEqual(len(ids[name]), len(set(ids[name])), name)
            for target in re.findall(r"\]\((?!https?:)([^)\s]+)\)", page):
                file, _, anchor = target.partition("#")
                self.assertTrue((ROOT / (file or name)).exists(), f"{name}: {target}")
                if anchor:
                    self.assertIn(anchor, ids[file or name], f"{name}: {target}")


if __name__ == "__main__":
    unittest.main()
