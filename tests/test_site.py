"""The site of docs/ comes from the same files as RESULTS.md, invents nothing and loads nothing from elsewhere.

Run: python -m unittest discover -s tests
"""
import contextlib
import html
import io
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from lib import report, speed, website  # noqa: E402
from lib.tasks import TASKS  # noqa: E402
from lib.website.figures import Figures  # noqa: E402
from test_report import FAKE, MINIMAL  # noqa: E402

HAND = ("README.md", "HOW_TO_READ.md", "ANALYSIS.md", "ranking.json", "gaps.json", "prompts.json", "package.json")


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids, self.links, self.loaded, self.open = [], [], [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.ids += [a["id"]] if "id" in a else []
        self.links += [a["href"]] if tag == "a" else []
        self.loaded += [v for k, v in attrs if k in ("src", "srcset", "poster", "data") and v]
        self.loaded += [a["href"]] if tag == "link" else []
        if tag not in ("meta", "link", "input", "br", "path", "circle", "img"):
            self.open.append(tag)

    def handle_endtag(self, tag):
        if tag in ("path", "circle"):
            return
        assert self.open and self.open[-1] == tag, f"</{tag}> closes {self.open[-3:]} at line {self.getpos()}"
        self.open.pop()


class Site(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        shutil.copytree(ROOT / "results", self.root / "results")
        for name in HAND:
            shutil.copy(ROOT / name, self.root)
        shutil.copytree(ROOT / "tasks", self.root / "tasks")

    def build(self):
        report.write(self.root)
        website.write(self.root)
        return {p.relative_to(self.root / "docs").as_posix(): p.read_bytes()
                for p in (self.root / "docs").rglob("*") if p.is_file()}

    def pages(self):
        return {n: b.decode("utf-8") for n, b in self.build().items() if n.endswith(".html")}

    def add(self, name, data):
        path = self.root / "results" / name
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    @staticmethod
    def lines(pages):
        return json.loads(re.search(r'<script type="application/json" id=lines>(.*?)</script>', pages["tested.html"])[1])

    def test_docs_are_up_to_date(self):
        made = self.build()
        there = {p.relative_to(ROOT / "docs").as_posix(): p.read_bytes().replace(b"\r\n", b"\n")
                 if p.suffix != ".woff2" else p.read_bytes() for p in (ROOT / "docs").rglob("*") if p.is_file()}
        self.assertEqual(sorted(made), sorted(there))
        self.assertEqual([n for n in made if made[n] != there[n]], [], "run python bench.py report")

    def test_every_link_arrives_and_nothing_comes_from_elsewhere(self):
        files = self.build()
        pages = {n: Page(b.decode("utf-8")) for n, b in files.items() if n.endswith(".html")}
        campaigns = (self.root / "CAMPAIGNS.md").read_text(encoding="utf-8")
        for name, page in pages.items():
            self.assertEqual(page.open, [], name)
            self.assertEqual(len(page.ids), len(set(page.ids)), name)
            for url in page.loaded:
                self.assertTrue(url == "data:," or url in files, f"{name} loads {url}")
            for url in page.links:
                if "://" in url:
                    if "CAMPAIGNS.md#" in url:
                        self.assertIn(f'<a id="{url.split("#")[1]}"></a>', campaigns)
                    continue
                self.assertFalse(url.startswith(("/", "javascript:")), url)
                target, _, anchor = url.partition("#")
                target = target.split("?")[0] or name
                self.assertIn(target, pages, f"{name} -> {url}")
                if anchor:
                    self.assertIn(anchor, pages[target].ids, f"{name} -> {url}")
        for name in ("style.css", "site.js"):
            text = files[name].decode("utf-8").replace("http://www.w3.org/2000/svg", "")
            self.assertNotIn("://", text, name)
            for url in re.findall(r"url\((?!\")([^)]+)\)", text):
                self.assertIn(url, files)

    def test_new_model_then_removed(self):
        before = self.build()
        path = self.add("2027-03-01T1000_fake.json", FAKE)
        pages = self.pages()
        self.assertIn("fake-model-12b-fakeengine.html", pages)
        self.assertIn("Not ranked yet", pages["fake-model-12b-fakeengine.html"])
        home = pages["index.html"]
        self.assertIn('<div class="num">50 <small>tok/s</small></div>', home)
        self.assertLess(home.index("Not ranked</p>"), home.index("Fake Model 12B"))
        self.assertIn(["Fake Model 12B", "FakeEngine"], self.lines(pages)["main"])
        path.unlink()
        self.assertEqual(self.build(), before)

    def test_the_bare_minimum_and_strange_texts(self):
        self.add("2027-03-02T1000_bare.json", MINIMAL)
        nasty = "</script><script>alert(1)</script>"
        self.add("2027-03-02T1100_nasty.json", {**FAKE, "model": {"title": nasty}, "note": nasty})
        for name, text in self.pages().items():
            self.assertNotIn("<script>alert", text, name)
            self.assertEqual(Page(text).open, [], name)

    def test_not_measured_is_never_zero(self):
        rows = [{"size": "60K", "run": 1, "prompt_tokens": 60000, "write_tps": None, "read_tps": 900.0},
                {"size": "2K", "run": 1, "prompt_tokens": 2000, "write_tps": 80.0, "read_tps": None}]
        self.add("2027-03-01T1000_fake.json", {**FAKE, "speed": rows, "tasks": []})
        pages = self.pages()
        page = pages["fake-model-12b-fakeengine.html"]
        self.assertIn('<b class="">not measured</b><span>Writing at 60K</span>', page)
        self.assertIn("does not fit in its 64K window</b><span>Writing at 120K</span>", page)
        found = next(r for r in self.lines(pages)["r"] if r["m"] == "Fake Model 12B")
        self.assertEqual(found["s"], {"2K": [80.0, 80.0, 80.0, 1, None, None], "60K": [None, None, None, 1, 900, 66.7]})
        for name, text in pages.items():
            self.assertNotRegex(text, r">0(\.0)? <small>tok/s|>0(\.0)? tok/s|>0 s<|width:0(\.0+)?%|NaN|None<|>None|undefined",
                                name)
        curves = json.loads(re.search(r"id=curves>(.*?)</script>", pages["compare.html"])[1])
        for line in curves:
            for point in line["p"]:
                self.assertTrue(point.get("gap") or any(point[k] for k in ("write", "read", "wait")))
                self.assertNotIn(0, [point.get(k) for k in ("write", "read", "wait")])

    def test_the_figures_are_those_of_the_results(self):
        pages, figures = self.pages(), Figures(self.root)
        results = (self.root / "RESULTS.md").read_text(encoding="utf-8")
        for s in figures.main:
            words = html.unescape(re.sub(r"<[^>]+>", " ", pages[s.id + ".html"]))
            words = re.sub(r"\s+", " ", words)
            own = results.split(f'<a id="{s.id}"></a>')[1].split("\n## ")[1]
            for row in (l for l in own.splitlines() if l.startswith("| ")):
                for cell in re.split(r"(?<!\\)\|", row)[1:-1]:
                    cell = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell)
                    cell = re.sub(r"\s+", " ", re.sub(r"[*`]|<br>", " ", cell).replace("\\|", "|")).strip()
                    self.assertIn(cell.replace(" ", ""), words.replace(" ", ""), f"{s.id}: {row}")

    def test_every_row_of_the_grid_can_be_chosen_in_its_order(self):
        pages = self.pages()
        grid = self.lines(pages)
        for i, name in enumerate("me"):
            box = re.search(rf'<select id="f-{name}".*?</select>', pages["tested.html"], re.S)[0]
            options = [html.unescape(x) for x in re.findall(r'<option value="([^"]+)">', box)]
            rows = list(dict.fromkeys(row[i] for row in grid["main"]))
            self.assertEqual(options[:len(rows)], rows)
            self.assertEqual(len(options), len(set(options)))
            self.assertLessEqual({r[name] for r in grid["r"]}, set(options))
        self.assertIn("Citron", options)  # a row without any test

    def test_reasons_are_data(self):
        gaps = json.loads((self.root / "gaps.json").read_text(encoding="utf-8"))
        self.assertIn("set aside before the speed test", self.pages()["index.html"])
        gaps[1]["reason"] = "the reason of the day"
        (self.root / "gaps.json").write_text(json.dumps(gaps), encoding="utf-8")
        self.assertIn("the reason of the day", self.pages()["index.html"])
        gaps[1]["model"] = "No such model"
        (self.root / "gaps.json").write_text(json.dumps(gaps), encoding="utf-8")
        with self.assertRaises(SystemExit):
            self.build()
        (self.root / "gaps.json").unlink()
        self.assertNotIn("set aside before the speed test", self.pages()["index.html"])

    def test_a_cause_only_when_the_memory_shows_it(self):
        def session(day, speed, shared):
            rows = [{**r, "write_tps": speed, "memory": {"server_vram_gib": 10, "server_gpu_shared_gib": shared}}
                    for r in FAKE["speed"]]
            self.add(f"2027-03-0{day}T1000_fake.json",
                     {**FAKE, "started": f"2027-03-0{day}T10:00:00", "speed": rows, "tasks": []})

        def cause():
            found = [r["y"] for r in self.lines(self.pages())["r"] if r["m"] == "Fake Model 12B"]
            self.assertEqual(found[0], found[1])
            return found[0].get("Writing at 60K")

        session(1, 50.0, 0.2)
        session(2, 25.0, 1.9)
        self.assertIn("1.90 GiB of the server in the PC's shared memory", cause())
        session(2, 25.0, 0.2)
        self.assertEqual(cause(), "Cause not known.")
        session(2, 25.0, None)
        self.assertEqual(cause(), "Cause not known.")
        session(2, 70.0, 1.9)  # more memory outside the card, and faster: it proves nothing
        self.assertEqual(cause(), "Cause not known.")
        session(2, 48.0, 1.9)
        self.assertIsNone(cause())

    def test_another_agent_does_not_enter_my_ranking(self):
        before = self.pages()
        self.add("2027-03-03T1000_other.json", {**FAKE, "harness": {"name": "claude-code", "version": "2.1"}})
        pages = self.pages()
        self.assertNotIn("Fake Model 12B", pages["index.html"] + pages["compare.html"])
        self.assertEqual(sorted(pages), sorted(before))
        self.assertEqual({r["a"] for r in self.lines(pages)["r"] if r["m"] == "Fake Model 12B"}, {"Claude Code"})

    def test_prompts_are_shown_as_sent(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            pages = self.pages()
        self.assertEqual(out.getvalue(), "")
        for name in ("tasks.html", "tested.html"):
            said = [html.unescape(x) for x in re.findall(r'<div class="said">(.*?)</div>', pages[name], re.S)]
            for task in TASKS.values():
                mine = (ROOT / "tasks" / task.id / "prompt.md").is_file()
                text = (ROOT / "tasks" / task.id / ("prompt.md" if mine else "prompt_header.md")).read_text(encoding="utf-8")
                parts = [text.strip() + "\n\n" + task.suffix.strip()] if mine else [text.strip(), task.suffix.strip()]
                for part in parts:
                    self.assertIn(part, said)
            self.assertTrue(any(speed.QUESTION in x for x in said))
            self.assertEqual(pages[name].count("<summary>English translation</summary>"), len(TASKS))

    def test_a_changed_prompt_loses_its_translation_and_is_reported(self):
        path = self.root / "tasks" / "mini-bug" / "prompt.md"
        path.write_text(path.read_text(encoding="utf-8") + "Encore une phrase.\n", encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            page = self.pages()["tasks.html"]
        self.assertEqual(out.getvalue().count("WARNING"), 1)
        self.assertIn("mini-bug/prompt.md", out.getvalue())
        self.assertIn("Encore une phrase.", page)
        self.assertEqual(page.count("<summary>English translation</summary>"), len(TASKS) - 1)

    def test_the_same_model_with_another_agent_is_beside_pi(self):
        compare, figures = self.pages()["compare.html"], Figures(self.root)
        part = compare.split('id="agents"')[1].split("</section>")[0]
        for _, entries in figures.agents:
            for model, engine in {(e["model"], e["engine"]) for e in entries}:
                who = [e["agent"] for e in entries if (e["model"], e["engine"]) == (model, engine)]
                self.assertEqual(who, ["pi", "Claude Code"], model)
        self.assertEqual([task for task, _ in figures.agents],
                         ["mini-bug", "pc-swe-openjarvis-465", "tb3-bun-sourcemap-leak"])
        self.assertIn("with pi", part)
        self.assertIn("with Claude Code", part)
        said = "One run with Claude Code, three to seven with pi: a first look, not a ranking."
        self.assertEqual(compare.count(said), 1)
        self.assertLess(part.index(said), part.index("<details"), "under the title, before the figures")
        for task, entries in figures.agents:
            # Muse then Qwen, pi then Claude Code: on tb3, pi has 5 runs with Muse and 7 with Qwen.
            runs = [5, 1, 7, 1] if task.startswith("tb3") else [3, 1] * (len(entries) // 2)
            self.assertEqual([len(e["runs"]) for e in entries], runs, task)

    @unittest.skipUnless(shutil.which("node"), "node runs the script of the pages")
    def test_a_cell_of_the_grid_never_sums_two_agents(self):
        rows = self.lines(self.pages())["r"]
        asked = []
        for model in ("Qwen4 35B-A3B", "Muse Glimmer 1.5 30B"):
            both = [r for r in rows if (r["m"], r["e"], r["f"]) == (model, "llama.cpp", "high") and r["j"]]
            self.assertEqual({r["a"] for r in both}, {"pi", "Claude Code"}, model)
            asked += [both, [r for r in both if r["a"] == "pi"]]
        run = """const vm = require('vm'), fs = require('fs'), any = new Proxy(function () {}, { get: () => any, apply: () => any });
const page = vm.createContext({ document: any, addEventListener: () => {}, matchMedia: () => any });
vm.runInContext(fs.readFileSync(process.argv[1], 'utf8'), page);
const cells = JSON.parse(fs.readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(cells.map(rs => page.cellText(rs, 'tasks', '', 'llama.cpp', false))));"""
        done = subprocess.run([shutil.which("node"), "-e", run, str(self.root / "docs" / "site.js")],
                              input=json.dumps(asked), capture_output=True, encoding="utf-8", check=True,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        cells = json.loads(done.stdout)
        for both, alone in zip(cells[::2], cells[1::2]):
            first, mark, second = both.partition('<span class="agent">with Claude Code</span>')
            self.assertEqual(first, alone, "the figures of pi are those of its runs only")
            self.assertTrue(mark and "openjarvis <b>1/1</b>" in second, both)
            self.assertNotIn("with pi", alone)

    def test_claude_is_apart_and_without_memory(self):
        pages, figures = self.pages(), Figures(self.root)
        compare, scale = pages["compare.html"].split('id="claude"')
        scale = scale.split("</section>")[0]
        results = (self.root / "RESULTS.md").read_text(encoding="utf-8").split('<a id="claude"></a>')[1]
        self.assertNotIn("Claude Opus", compare + pages["index.html"])
        self.assertIn('href="compare.html#claude"', pages["index.html"])
        self.assertEqual([task for task, _ in figures.scale],
                         ["mini-bug", "pc-swe-openjarvis-465", "tb3-bun-sourcemap-leak"])
        for _, entries in figures.scale:
            who = [(e["model"], e["engine"]) for e in entries]
            self.assertEqual([m for m, _ in who[:5]], [
                "Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Sonnet 5.6", "Claude Opus 5.5", "Claude Opus 5.6"])
            self.assertIn(("Muse Glimmer 1.5 30B", "Citri"), who)
            self.assertIn(("Muse Glimmer 1.5 30B", "llama.cpp"), who)
            for e in entries:
                for show, values in ((report.duration, [r["seconds"] for r in e["runs"]]),
                                     (report.number, [r["tokens_out"] for r in e["runs"]]),
                                     (report.number, [report.tokens_read(r) for r in e["runs"]])):
                    if values:  # a model which has not played a task yet keeps its line
                        self.assertIn(show(statistics.median(values)), scale)
                        self.assertIn(show(statistics.median(values)), results)
        self.assertNotRegex(scale, r"GiB|unknown|Anthropic API")
        for name, page in pages.items():
            self.assertNotRegex(page, r"(?i)\busd\b|_usd|\$\d|public api|anthropic api|my week", name)
        self.assertIn('<option value="Claude Code">Claude Code</option>', pages["tested.html"].split('id="f-e"')[1].split("</select>")[0])
        local = max((c.get("updated") or c["started"])[:16] for c in figures.done if not report.with_account(c))
        self.assertIn(f'Last measurement: {local.replace("T", " ")}.', pages["index.html"])
        for c in report.load(self.root / "results"):
            if report.with_account(c):
                self.assertFalse(c["memory"] or any("memory" in r for r in c["tasks"]))
                raw = (self.root / "results" / figures.files[c["id"]]).read_text(encoding="utf-8")
                self.assertNotRegex(raw, r"_gib|\"memory\"")
                own = (self.root / "CAMPAIGNS.md").read_text(encoding="utf-8").split(f'<a id="{c["id"]}"></a>')[1]
                self.assertNotIn("GiB", own.split("</details>")[0])

    def test_claude_runs_to_come(self):
        """tb3, older versions, a run my budget cut, a figure or a task missing: nothing to change in the pages."""
        for f in (self.root / "results").glob("*-tb3-account.json"):  # these runs are made up below
            f.unlink()
        run = {"task": "tb3-bun-sourcemap-leak", "run": 1, "passed": 1, "total": 1, "success": True, "seconds": 601.0,
               "tokens_in": 5, "tokens_cached": 7000000, "tokens_cache_written": 90000, "tokens_out": 45678,
               "stream_write_tps": 150.0, "cost_usd": 7.5}
        cut = {**run, "run": 2, "passed": 0, "success": False, "seconds": 5999.0, "flag": "cut by the budget",
               "had_error": True, "error": "Reached maximum budget ($8)", "cost_usd": 8.01}
        for hour, name, tasks in ((10, "claude-opus-5-5", [cut]), (11, "claude-sonnet-5-5", [run, cut]),
                                  (12, "claude-sonnet-5-6", [{**run, "tokens_cached": None}])):
            self.add(f"2027-03-03T{hour}00_{name}.json", {
                "label": name, "started": f"2027-03-03T{hour}:00:00", "tasks": tasks, "model": {"name": name},
                "engine": {"name": "Anthropic API"}, "settings": {"effort": "high"},
                "harness": {"name": "claude-code", "version": "2.1.352",
                            "settings": {"account": True, "budget_per_run_usd": 8.0}}})
        pages, scale = self.pages(), Figures(self.root).scale
        section = pages["compare.html"].split('id="claude"')[1].split("</section>")[0]
        self.assertEqual(section.count("<details"), 3)
        self.assertEqual(section.count(" open>"), 3, "readable without JavaScript")
        for _, entries in scale:  # the same lines for each task, in the same order
            self.assertEqual([e["model"] for e in entries][:5], [
                "Claude Haiku 5.5", "Claude Sonnet 5.5", "Claude Sonnet 5.6", "Claude Opus 5.5", "Claude Opus 5.6"])
        tb3 = {e["model"]: e for e in dict(scale)["tb3-bun-sourcemap-leak"] if not e["section"]}
        self.assertEqual([(len(e["runs"]), e["cut"]) for e in tb3.values()], [(0, 0), (1, 1), (1, 0), (0, 1), (0, 0)])
        block = section.split("<h3>tb3</h3>")[1]
        self.assertIn("<b>1/1</b></span><span>1 run cut by the budget</span>", block)
        self.assertIn('<span class="none">1 run cut by the budget</span>', block)
        self.assertIn('<span class="none">not measured</span>', block)
        self.assertNotIn("0/", block.split("Muse")[0])
        self.assertNotIn("10 min 01 to", block, "no range for one run")
        results, details = ((self.root / n).read_text(encoding="utf-8") for n in ("RESULTS.md", "CAMPAIGNS.md"))
        rows = [l.split(" | ") for l in results.split('<a id="claude"></a>')[1].splitlines() if l.startswith("| [tb3]")]
        by = {r[1]: r for r in rows}
        self.assertEqual(by["Claude Sonnet 5.5"][4:8], ["**1/1**, 1 run cut by the budget", "10 min 01", "45,678", "7,090,005"])
        self.assertEqual(by["Claude Opus 5.5"][4:7], ["1 run cut by the budget", "not measured", "not measured"])
        self.assertEqual(by["Claude Sonnet 5.6"][7:11], ["not measured", "5", "not measured", "90,000"])
        self.assertIn("| cut by the budget, not counted |", details)
        for text in (*pages.values(), results, details):
            self.assertNotRegex(text, r"(?i)_usd|\$\d")

    def test_nothing_private_nor_borrowed(self):
        hidden = [l.strip() for p in (ROOT / "tasks").rglob("hidden/**/*") if p.is_file()
                  for l in p.read_text(encoding="utf-8").splitlines() if len(l.strip()) > 25]
        self.assertTrue(hidden)
        for name, text in self.pages().items():
            plain = html.unescape(text)
            self.assertNotRegex(plain, r"(?i)canary guid|[a-z]:[\\/]users|/home/\w|/Users/|BEGIN CANARY|claude\.ai/|"
                                       r"\baosd?\b|\baoe-|[\w.]+@[\w-]+\.(?:com|fr|net)", name)
            for line in hidden:
                self.assertNotIn(line, plain, name)


if __name__ == "__main__":
    unittest.main()
