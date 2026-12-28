"""Claude Code in the bench: what it is given, what is read back, and the watch of what tries to leave.

Run: python -m unittest discover -s tests
The sessions with the real Claude Code are in the dry run (`python bench.py dry-run`), played here when it is
installed (`npm ci`); no model, no container.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from lib import claude, dryrun, netwatch, proc, relay, tasks  # noqa: E402

SERVER = {"base_url": "http://127.0.0.1:8080/v1", "model": "local-model", "context": 131072, "max_tokens": 32768,
          "thinking_format": "qwen-chat-template"}


class Environment(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.trial = Path(folder.name)

    def environment(self, **server):
        host = {"ANTHROPIC_API_KEY": "host-key", "CLAUDE_CODE_OAUTH_TOKEN": "host-oauth", "AOSD_TERMINAL": "x",
                "CLAUDECODE": "1", "OPENAI_API_KEY": "host-openai", "ANTHROPIC_BASE_URL": "https://example.invalid"}
        with mock.patch.dict(os.environ, host):
            return claude.environment(self.trial, {**SERVER, **server}, 600)

    def test_nothing_of_the_host_and_a_new_home(self):
        env = self.environment()
        self.assertEqual(env["ANTHROPIC_AUTH_TOKEN"], claude.TOKEN)
        self.assertEqual(env["ANTHROPIC_BASE_URL"], "http://127.0.0.1:8080")
        for name in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "AOSD_TERMINAL", "CLAUDECODE", "OPENAI_API_KEY"):
            self.assertNotIn(name, env)
        for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "CLAUDE_CONFIG_DIR"):
            self.assertTrue(Path(env[name]).is_relative_to(self.trial), name)
        for name in ("OPUS", "SONNET", "HAIKU", "FABLE"):
            self.assertEqual(env[f"ANTHROPIC_DEFAULT_{name}_MODEL"], "local-model")
        self.assertEqual(env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"], "1")
        self.assertIn("preserve_thinking", env["CLAUDE_CODE_EXTRA_BODY"])
        self.assertNotIn("CLAUDE_CODE_EXTRA_BODY", self.environment(thinking_format=None))

    def test_the_docker_client_keeps_the_real_home_and_no_proxy(self):
        env = self.environment()
        env.update(netwatch.Network(SERVER["base_url"]).environment(), BANC_CONTENEUR="x")
        with mock.patch.dict(os.environ, env, clear=True):
            seen = relay._env_docker()
        self.assertFalse([k for k in seen if k.startswith("BANC_") or k.upper().endswith("_PROXY")])
        for name in ("HOME", "USERPROFILE"):
            self.assertEqual(seen.get(name), os.environ.get(name), name)

    def test_through_the_relay_docker_gets_the_real_home(self):
        """The `docker` of the agent's shell: the relay, then a docker client made up to note what it gets."""
        env = self.environment()
        worktree, seen = self.trial / "project", self.trial / "seen.jsonl"
        worktree.mkdir()
        (worktree / "a.txt").write_text("a", encoding="utf-8")
        tasks.git(["init", "-q"], cwd=worktree)
        note = self.trial / "note.py"
        note.write_text("import json, os, sys\nsys.stdin.buffer.read() if '-i' in sys.argv else None\n"
                        f"open({str(seen)!r}, 'a').write(json.dumps([sys.argv[1:3], os.environ.get('USERPROFILE'), "
                        "os.environ.get('HOME'), os.environ.get('HTTP_PROXY')]) + '\\n')\n", encoding="utf-8")
        if netwatch.WINDOWS:
            client = self.trial / "docker.cmd"
            client.write_text(f'@"{sys.executable}" "{note}" %*\r\n', encoding="utf-8", newline="")
        else:
            client = self.trial / "docker"
            client.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{note}" "$@"\n', encoding="utf-8")
            client.chmod(0o755)
        network = netwatch.Network(SERVER["base_url"])
        self.addCleanup(network.close)
        env.update(network.environment(), BANC_CONTENEUR="lcb-x", BANC_WORKTREE=str(worktree),
                   BANC_MONTAGE="/testbed", BANC_RELAIS_ETAT=str(self.trial / "state.json"),
                   BANC_DOCKER_REEL=str(client))
        done = subprocess.run([sys.executable, relay.__file__, "exec", "lcb-x", "ls"], cwd=worktree, env=env,
                              capture_output=True, text=True, timeout=60,
                              creationflags=subprocess.CREATE_NO_WINDOW if netwatch.WINDOWS else 0)
        self.assertEqual(done.returncode, 0, done.stderr)
        calls = [json.loads(line) for line in seen.read_text().splitlines()]
        self.assertEqual([c[0] for c in calls], [["exec", "-i"], ["exec", "lcb-x"], ["exec", "lcb-x"]])
        for _, profile, home, proxy in calls:
            self.assertEqual((profile, home, proxy),
                             (os.environ.get("USERPROFILE"), os.environ.get("HOME"), None))

    def test_the_command_refuses_by_default(self):
        args = claude.command(self.trial, SERVER, "read,edit,write,ls", "do it", self.environment())
        self.assertEqual(args[0], str(claude.CLI))
        self.assertEqual(args[args.index("--tools") + 1], "Read,Edit,Write,Glob")
        self.assertEqual(args[args.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(args[args.index("--setting-sources") + 1], "")
        self.assertIn("--strict-mcp-config", args)
        self.assertFalse([x for x in args if "skip-permissions" in x or "bypass" in x.lower()])
        self.assertEqual(args[-2:], ["--", "do it"])
        self.assertNotIn("env", json.loads((self.trial / "claude-settings.json").read_text()))
        hook = claude.guard_settings()["hooks"]["PreToolUse"][0]
        self.assertEqual(hook["matcher"], "*")
        self.assertEqual(hook["hooks"][0]["onFailure"], "block")
        self.assertTrue(hook["hooks"][0]["command"].endswith("|| exit 2"))

    def test_the_server_has_to_speak_as_anthropic(self):
        from lib import fake_server

        fake = fake_server.FakeServer([[fake_server.text("o")]])
        self.addCleanup(fake.close)
        claude.speaks_anthropic({**SERVER, "base_url": fake.url})
        self.assertEqual(fake.requests[-1]["headers"]["Authorization"], f"Bearer {claude.TOKEN}")
        with self.assertRaises(SystemExit):
            claude.speaks_anthropic({**SERVER, "base_url": fake.url.removesuffix("/v1") + "/elsewhere"})

    def test_an_anthropic_server_is_refused(self):
        for url in ("https://api.anthropic.com/v1", "https://claude.ai/v1", "https://API.Anthropic.com./v1"):
            with self.assertRaises(SystemExit):
                claude.check({"base_url": url})


class Account(unittest.TestCase):
    """With my sign-in: nothing of mine but the configuration folder, and requests only to Anthropic."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.trial = Path(folder.name)
        self.server = claude.account("claude-sonnet-5-6", "high", 3.0, self.trial / "made-up-config")
        host = {"ANTHROPIC_API_KEY": "host-key", "ANTHROPIC_BASE_URL": "https://example.invalid",
                "HTTPS_PROXY": "http://example.invalid", "CLAUDE_CODE_OAUTH_TOKEN": "host-oauth"}
        with mock.patch.dict(os.environ, host):
            self.env = claude.environment(self.trial, self.server, 600)

    def test_only_the_configuration_folder_is_mine(self):
        self.assertEqual(self.env["CLAUDE_CONFIG_DIR"], str(self.trial / "made-up-config"))
        for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA"):
            self.assertTrue(Path(self.env[name]).is_relative_to(self.trial / "home"), name)
        self.assertFalse([k for k in self.env if k.startswith("ANTHROPIC_") or k.upper().endswith("_PROXY")])
        for name in ("CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CODE_MAX_OUTPUT_TOKENS", "CLAUDE_CODE_MAX_CONTEXT_TOKENS"):
            self.assertNotIn(name, self.env)
        self.assertTrue(claude.account("m", "high", 1)["account"].endswith(".claude"))

    def test_the_command_line_pins_where_requests_go(self):
        args = claude.command(self.trial, self.server, "read,bash", "do it", self.env)
        self.assertEqual(args[args.index("--effort") + 1], "high")
        self.assertEqual(args[args.index("--max-budget-usd") + 1], "3.0")
        self.assertIn("--no-session-persistence", args)
        self.assertEqual(args[args.index("--setting-sources") + 1], "")
        settings = json.loads((self.trial / "claude-settings.json").read_text())
        self.assertEqual(settings["env"]["ANTHROPIC_BASE_URL"], "https://api.anthropic.com")
        for name in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY", "HTTPS_PROXY", "BASH_ENV", "CLAUDE_ENV_FILE"):
            self.assertEqual(settings["env"][name], "", name)
        self.assertEqual(settings["env"]["CLAUDE_CODE_DISABLE_CLAUDE_MDS"], "1")
        self.assertNotIn("cleanupPeriodDays", settings)  # one, however long, starts the clean-up of old conversations
        self.assertEqual(settings["hooks"], claude.guard_settings()["hooks"])

    def test_a_conversation_file_which_disappears_ends_the_bench(self):
        config = Path(self.server["account"])
        mine = [config / "projects" / "p" / "a.jsonl", config / "projects" / "p" / "s" / "subagents" / "b.jsonl"]
        for path in mine:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("{}", encoding="utf-8")
        self.assertEqual(claude.conversations(config), {"p/a.jsonl", "p/s/subagents/b.jsonl"})
        said = []

        def session(*effect):
            def run(*a, **k):
                for f in effect:
                    f()
                return 0, 1.0

            with mock.patch.object(proc, "run", run):
                return claude.launch(self.server, [], self.trial, {}, self.trial / "t", 9, None, say=said.append)

        more = config / "projects" / "p" / "new.jsonl"
        self.assertEqual(session(lambda: more.write_text("{}", encoding="utf-8")), (0, 1.0))  # more is fine
        self.assertEqual(said[-1], "conversation files: 2 before, 3 after, 0 gone")
        with self.assertRaisesRegex(SystemExit, "1 conversation file"):
            session(mine[1].unlink)

        def broken():  # even when the session ends badly
            more.unlink()
            raise OSError("cut short")

        with self.assertRaisesRegex(SystemExit, "p/new.jsonl"):
            session(broken)

    def test_the_last_gate(self):
        claude.refuse_leaks(self.server, self.env, None)
        for name in ("ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "HTTPS_PROXY", "CLAUDE_CODE_USE_BEDROCK"):
            with self.assertRaises(SystemExit, msg=name):
                claude.refuse_leaks(self.server, {**self.env, name: "http://127.0.0.1:1"}, None)
        with self.assertRaises(SystemExit):
            claude.refuse_leaks({**self.server, "base_url": "http://127.0.0.1:8080"}, self.env, None)
        with self.assertRaises(SystemExit):
            claude.refuse_leaks(self.server, self.env, object())
        with self.assertRaises(SystemExit):
            claude.check({**self.server, "base_url": "http://127.0.0.1:8080"})


class Opening(unittest.TestCase):
    """The system/init event: anything more than asked ends the bench."""

    def event(self, **change):
        return {"tools": ["Read", "Bash"], "mcp_servers": [], "skills": [], "slash_commands": [], "agents": [],
                "plugins": [{"name": "cc-plugin-privacy", "path": "builtin"}], "permissionMode": "dontAsk",
                "output_style": "default", "claude_code_version": claude.version(), "apiKeySource": "none",
                "model": "claude-sonnet-5-6", "served_by_anthropic": True, **change}

    def test_as_asked(self):
        server = claude.account("claude-sonnet-5-6", "high", 3.0)
        self.assertEqual(claude.init_problems(self.event(), server, "read,bash"), [])
        self.assertEqual(claude.init_problems(self.event(tools=[]), server, ""), [])

    def test_anything_else(self):
        server = claude.account("claude-sonnet-5-6", "high", 3.0)
        for change in ({"tools": ["Read", "Bash", "Agent"]}, {"tools": ["Read"]}, {"mcp_servers": [{"name": "x"}]},
                       {"skills": ["x"]}, {"slash_commands": ["x"]}, {"agents": ["claude"]},
                       {"plugins": [{"name": "x", "path": "builtin"}]},
                       {"plugins": [{"name": "cc-plugin-privacy", "path": "C:/mine"}]},
                       {"memory_paths": {"auto": "C:/mine"}}, {"permissionMode": "bypassPermissions"},
                       {"model": "other"}, {"apiKeySource": "ANTHROPIC_API_KEY"}, {"served_by_anthropic": False},
                       {"claude_code_version": "0"}):
            self.assertTrue(claude.init_problems(self.event(**change), server, "read,bash"), change)
        for missing in ("tools", "mcp_servers", "skills", "agents", "plugins", "served_by_anthropic"):
            event = self.event()
            del event[missing]
            self.assertTrue(claude.init_problems(event, server, "read,bash"), missing)


class Trace(unittest.TestCase):
    def read(self, events, guard):
        with tempfile.TemporaryDirectory() as folder:
            trace, log = Path(folder) / "t.jsonl", Path(folder) / "g.jsonl"
            trace.write_text("\n".join(map(json.dumps, events)), encoding="utf-8")
            log.write_text("".join(json.dumps(x) + "\n" for x in guard), encoding="utf-8")
            return claude.read_trace(trace, log)

    def session(self, failed):
        start = {"id": "m1", "usage": {"input_tokens": 900, "cache_read_input_tokens": 100, "output_tokens": 0}}
        return [
            {"type": "stream_event", "ttft_ms": 2000, "event": {"type": "message_start", "message": start}},
            {"type": "assistant", "timestamp": "2027-01-01T10:00:05Z",
             "message": {"id": "m1", "content": [{"type": "thinking", "thinking": "abc"}]}},
            {"type": "assistant", "timestamp": "2027-01-01T10:00:06Z",
             "message": {"id": "m1", "content": [{"type": "tool_use", "id": "t1", "name": "Read"}]}},
            {"type": "stream_event", "event": {"type": "message_delta", "delta": {"stop_reason": "tool_use"},
                                               "usage": {"output_tokens": 50}}},
            {"type": "user", "timestamp": "2027-01-01T10:00:09Z",
             "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "is_error": failed}]}},
            {"type": "result", "subtype": "success", "duration_api_ms": 12000, "usage": {}}]

    def test_figures(self):
        r = self.read(self.session(False), [{"id": "t1", "allowed": True}])
        self.assertEqual((r["tokens_in"], r["tokens_cached"], r["tokens_out"], r["first_input_tokens"],
                          r["max_context"], r["turns"], r["tool_calls"], r["thinking_chars"]),
                         (900, 100, 50, 1000, 1050, 1, 1, 3))
        self.assertEqual((r["model_seconds"], r["tool_seconds"], r["first_token_s"], r["stream_write_tps"]),
                         (12.0, 3.0, 2.0, 5.0))
        self.assertNotIn("reasoning_tokens", r)
        self.assertNotIn("tokens_cache_written", r)
        self.assertEqual(r["unguarded_calls"], [])

    def test_a_tool_which_ran_without_the_guard_is_seen(self):
        self.assertEqual(self.read(self.session(False), [])["unguarded_calls"], ["Read"])
        self.assertEqual(self.read(self.session(False), [{"id": "t1", "allowed": False}])["unguarded_calls"], ["Read"])
        self.assertEqual(self.read(self.session(True), [])["unguarded_calls"], [])


class Watch(unittest.TestCase):
    def test_the_proxy_refuses_and_notes(self):
        network = netwatch.Network(SERVER["base_url"])
        self.addCleanup(network.close)
        stopped = []
        network.proxy.stop_agent = lambda: stopped.append(True)
        host, port = network.proxy.url.removeprefix("http://").split(":")
        with socket.create_connection((host, int(port)), timeout=5) as s:
            s.sendall(b"CONNECT api.example.invalid:443 HTTP/1.1\r\n\r\n")
            self.assertTrue(s.recv(100).startswith(b"HTTP/1.1 403"))
        self.assertEqual(network.attempts, ["proxy: CONNECT api.example.invalid:443 HTTP/1.1"])
        self.assertEqual(stopped, [True])

    @unittest.skipUnless(netwatch.WINDOWS, "the TCP table is read on Windows only")
    def test_a_connection_which_does_not_use_the_proxy_is_seen_and_ends_the_agent(self):
        network = netwatch.Network(SERVER["base_url"])
        self.addCleanup(network.close)
        # 192.0.2.1 is an address for examples: nobody answers, the attempt stays visible.
        code = "import socket,time; s=socket.socket(); s.setblocking(False); s.connect_ex(('192.0.2.1',443)); time.sleep(20)"
        with tempfile.TemporaryDirectory() as folder:
            started = time.monotonic()
            proc.run([sys.executable, "-c", code], folder, dict(os.environ), Path(folder) / "out", 30, watch=network)
        self.assertLess(time.monotonic() - started, 10, "the agent was not stopped")
        self.assertTrue(network.outside and "192.0.2.1:443" in network.outside[0], network.outside)


@unittest.skipUnless(claude.CLI.exists(), "Claude Code is not installed (`npm ci`)")
class DryRun(unittest.TestCase):
    def test_nothing_leaves_and_the_guard_holds(self):
        with tempfile.TemporaryDirectory(prefix="lcb-dry-", ignore_cleanup_errors=True) as folder:
            said = []
            passed, report = dryrun.run(folder, thinking_format="qwen-chat-template", say=said.append)
        self.assertTrue(passed, "\n".join(said))
        self.assertEqual(len(report["scenarios"]), 13)


if __name__ == "__main__":
    unittest.main()
