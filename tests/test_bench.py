"""`bench.py run` from end to end for both agents, on a task made up for the test: no model, no container.

Claude Code is the real one against the fake server; pi's process is replaced by a written trace.
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
import bench  # noqa: E402
from lib import claude, fake_server, proc, tasks  # noqa: E402
from lib.fake_server import call, text  # noqa: E402


class Made(tasks.Task):
    id = "made-up"
    tools = "read,edit,write,ls"
    time_limit_s = 180
    passes = 1

    def prompt(self, cache):
        return "Remplace alpha par beta dans inside.txt."

    def _files(self, worktree, cache):
        (worktree / "inside.txt").write_text("alpha\n", encoding="utf-8", newline="\n")

    def agent_image(self, cache):
        return None

    def verify_image(self, cache):
        return None

    def verify(self, worktree, cache):
        good = (worktree / "inside.txt").read_text() == "beta\n"
        return {"passed": int(good), "total": 1, "success": good, "failures": [] if good else ["beta"]}


class Run(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="lcb-run-", ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for patch in (mock.patch.object(bench, "RESULTS", self.folder / "results"),
                      mock.patch.dict(tasks.TASKS, {"made-up": Made()}, clear=True)):
            patch.start()
            self.addCleanup(patch.stop)

    def run_bench(self, url, *more):
        arguments = ["bench.py", "run", "--label", "t", "--base-url", url, "--model", "local-model", "--context",
                     "131072", "--work", str(self.folder / "work"), "--only", "tasks", *more]
        with mock.patch.object(sys, "argv", arguments), mock.patch("builtins.print"):
            bench.main()
        found = list((self.folder / "results").glob("*_t.json"))
        self.assertEqual(len(found), 1)
        return json.loads(found[0].read_text(encoding="utf-8"))

    def kept(self, data):
        return sorted(p.name for p in (self.folder / "work" / "traces" / Path(data["file"]).stem / "made-up-run1")
                      .iterdir())

    @unittest.skipUnless(claude.CLI.exists(), "Claude Code is not installed (`npm ci`)")
    def test_claude_code(self):
        def script(body):
            path = next(line.split(": ", 1)[1] for line in json.dumps(body).split("\\n")
                        if "Primary working directory: " in line).replace("\\\\", "\\")
            file = str(Path(path) / "inside.txt")
            return [[call("Read", file_path=file)],
                    [call("Edit", file_path=file, old_string="alpha", new_string="beta")], [text("fini")]]

        class Session(fake_server.FakeServer):
            def answer(self, handler, body, size):
                if body.get("tools"):
                    self.script = script(body)
                super().answer(handler, body, size)

        fake = Session([[text("o")]])
        self.addCleanup(fake.close)
        data = self.run_bench(fake.url, "--agent", "claude-code")
        self.assertTrue(data["finished"])
        self.assertEqual((data["harness"]["name"], data["harness"]["version"]), ("claude-code", claude.version()))
        settings = data["harness"]["settings"]
        self.assertEqual((settings["output_limit"], settings["thinking"], settings["temperature"]),
                         (32768, "adaptive", "not sent"))
        self.assertIn("nothing tried to leave", settings["network"])
        run = data["tasks"][0]
        self.assertEqual((run["passed"], run["success"], run["tool_calls"], run["refused_calls"]), (1, True, 2, 0))
        self.assertGreater(run["first_input_tokens"], 1000)
        for figure in ("seconds", "model_seconds", "tool_seconds", "first_token_s", "max_context", "tokens_out"):
            self.assertIsNotNone(run[figure], figure)
        self.assertIn("claude.jsonl", self.kept(data))
        self.assertFalse((self.folder / "work" / "claude.lock").exists())
        with self.assertRaises(SystemExit):  # one label per agent
            data["finished"] = False
            (self.folder / "results" / data["file"]).write_text(json.dumps(data), encoding="utf-8")
            self.run_bench(fake.url)

    def test_pi(self):
        def written(command, cwd, env, stdout_path, limit_s, watch=None):
            (Path(cwd) / "inside.txt").write_text("beta\n", encoding="utf-8", newline="\n")
            usage = {"input": 1500, "cacheRead": 0, "cacheWrite": 0, "output": 20}
            Path(stdout_path).write_text(json.dumps({"type": "message_end", "message": {
                "role": "assistant", "usage": usage, "content": [{"type": "text", "text": "fini"}]}}),
                encoding="utf-8")
            return 0, 1.0

        fake = fake_server.FakeServer([[text("o")]])
        self.addCleanup(fake.close)
        with mock.patch.object(proc, "run", written):
            data = self.run_bench(fake.url)
        self.assertEqual(data["harness"]["name"], "pi")
        run = data["tasks"][0]
        self.assertEqual((run["passed"], run["first_input_tokens"], run["tokens_out"]), (1, 1500, 20))
        self.assertIn("pi.jsonl", self.kept(data))


if __name__ == "__main__":
    unittest.main()
