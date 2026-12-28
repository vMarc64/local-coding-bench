"""Run Claude Code on one task, the same way lib/agent.py runs pi: on the host, behind the same guard, its code
in the trial container. The version is the one pinned in package.json, never the one installed on the machine.

Against my own server, Claude Code gets a new, empty configuration and home folder, a placeholder token and a
cleaned environment: it never sees my account, my settings or my memory, and it only talks to that server.

For a Claude model (`server["account"]` is the configuration folder which holds my sign-in), the profile and home
folders stay new and empty: only CLAUDE_CONFIG_DIR points to mine. Claude Code reads its sign-in there; the bench
never opens nor copies it. My startup files, settings, memory, instructions, skills, plugins and MCP servers stay
out, the address of Anthropic is pinned, and the same guard applies.
"""
import copy
import json
import os
import shutil
import sys
import threading
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from . import agent, proc, tasks

ROOT = Path(__file__).resolve().parent.parent
NAME = "claude-code"
PACKAGE = ROOT / "node_modules" / "@anthropic-ai" / "claude-code"
CLI = PACKAGE / "bin" / "claude.exe"  # the name of the npm package on every system
HOOK = ROOT / "agent" / "claude_hook.ts"
TOKEN = "local-bench-placeholder"
# Claude Code has no `ls`: Glob lists the files.
TOOLS = {"read": "Read", "edit": "Edit", "write": "Write", "ls": "Glob", "bash": "Bash"}
# No account or sign-in is handled here: these hosts would only receive the placeholder.
REFUSED_HOSTS = ("anthropic.com", "claude.ai", "claude.com")
# Where an organisation puts settings which override everything, hooks included.
MANAGED = [r"C:\Program Files\ClaudeCode", r"C:\ProgramData\ClaudeCode", "/etc/claude-code",
           "/Library/Application Support/ClaudeCode"]
QUIET = {
    "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1", "DISABLE_UPDATES": "1", "DISABLE_AUTOUPDATER": "1",
    "DISABLE_TELEMETRY": "1", "DISABLE_ERROR_REPORTING": "1", "DISABLE_FEEDBACK_COMMAND": "1",
    "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1", "CLAUDE_CODE_DISABLE_OFFICIAL_MARKETPLACE_AUTOINSTALL": "1",
    "CLAUDE_CODE_DISABLE_WEB_FETCH": "1", "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS": "1",
    "ENABLE_CLAUDEAI_MCP_SERVERS": "false", "CLAUDE_CODE_ATTRIBUTION_HEADER": "0",
    "CLAUDE_CODE_DISABLE_CLAUDE_MDS": "1", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "CLAUDE_CODE_USE_POWERSHELL_TOOL": "0",
    "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "1",
}
HOME_NAMES = ("HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA")
PROBE_MODEL = "claude-haiku-5-5"  # the smallest request which tells how much of the week is used
ACCOUNT_URL = "https://api.anthropic.com"
# What says where requests (and so my token) go, or runs a script of mine. None of these may come from anywhere
# but the environment built here.
ROUTING = ("ANTHROPIC_AUTH_TOKEN ANTHROPIC_API_KEY ANTHROPIC_CUSTOM_HEADERS ANTHROPIC_UNIX_SOCKET "
           "CLAUDE_CODE_API_BASE_URL CLAUDE_CODE_CUSTOM_OAUTH_URL CLAUDE_CODE_OAUTH_TOKEN CLAUDE_CODE_USE_BEDROCK "
           "CLAUDE_CODE_USE_VERTEX CLAUDE_CODE_USE_FOUNDRY HTTP_PROXY HTTPS_PROXY ALL_PROXY NO_PROXY "
           "NODE_TLS_REJECT_UNAUTHORIZED NODE_EXTRA_CA_CERTS").split()
STARTUP = "BASH_ENV ENV CLAUDE_ENV_FILE CLAUDE_CODE_SHELL CLAUDE_CODE_SHELL_PREFIX SHELL NODE_OPTIONS".split()
# The plugins built into the pinned version: any other one ends the bench.
BUILTIN_PLUGINS = {f"cc-plugin-{n}" for n in ("agents-md", "privacy", "plugin-authoring", "flag-gate", "flag", "verbs")}


def version():
    return json.loads((ROOT / "package.json").read_text())["dependencies"]["@anthropic-ai/claude-code"]


def account(model, effort, budget_usd, folder=None):
    """The "server" of a run with my own sign-in: Anthropic, and no address or key of mine."""
    return {"account": str(folder or Path.home() / ".claude"), "base_url": ACCOUNT_URL, "model": model,
            "effort": effort, "budget_usd": budget_usd}


def check(server):
    """Stop before anything runs if this machine or this server cannot be used safely."""
    if not CLI.exists() or json.loads((PACKAGE / "package.json").read_text())["version"] != version():
        sys.exit(f"Claude Code {version()} is not installed here: run `npm ci`")
    if server.get("account"):
        if sys.platform == "darwin":
            sys.exit("--account: on macOS the sign-in is in the keychain, tied to the usual folders: not supported")
        if server["base_url"] != ACCOUNT_URL:
            sys.exit("--account talks to Anthropic only: no --base-url")
    else:
        host = (urlsplit(server["base_url"]).hostname or "").rstrip(".").lower()
        if not host or any(host == x or host.endswith("." + x) for x in REFUSED_HOSTS):
            sys.exit("--agent claude-code sends a placeholder token and no account: give your own model server, "
                     "or --account for a Claude model")
    found = [p for p in MANAGED if Path(p).is_dir()]
    if sys.platform == "win32":
        import winreg

        for name, hive in (("HKLM", winreg.HKEY_LOCAL_MACHINE), ("HKCU", winreg.HKEY_CURRENT_USER)):
            try:
                winreg.CloseKey(winreg.OpenKey(hive, r"SOFTWARE\Policies\ClaudeCode"))
                found.append(name + r"\SOFTWARE\Policies\ClaudeCode")
            except OSError:
                pass
    if found:
        sys.exit("managed Claude Code settings on this machine would override the guard: " + ", ".join(found))


def speaks_anthropic(server):
    """One token asked the way Claude Code asks: a server without /v1/messages would only waste the runs."""
    request = urllib.request.Request(
        server["base_url"].removesuffix("/v1") + "/v1/messages",
        data=json.dumps({"model": server["model"], "max_tokens": 1,
                         "messages": [{"role": "user", "content": "ok"}]}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "local-coding-bench",
                 "Authorization": f"Bearer {server.get('token') or TOKEN}", "anthropic-version": "2023-06-01"})
    try:  # no proxy of the machine between the bench and the server
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=300) as r:
            answered = json.loads(r.read()).get("type") == "message"
    except (OSError, ValueError) as e:
        answered, why = False, str(e)
    else:
        why = "not the answer expected"
    if not answered:
        sys.exit(f"--agent claude-code needs a server which answers /v1/messages (llama.cpp with --jinja): {why}")


def _bash():
    """Git Bash, not the `bash.exe` of WSL."""
    git = shutil.which("git")
    for root in (Path(git).resolve().parents if git else []):
        if (root / "bin" / "bash.exe").is_file():
            return str(root / "bin" / "bash.exe")
    sys.exit("Git Bash is needed by Claude Code")


def environment(trial, server, task_limit_s):
    env = agent.environment(trial)
    env.pop("PI_OFFLINE")
    limit = str(task_limit_s * 1000)
    env.update(QUIET)
    env.update(BASH_DEFAULT_TIMEOUT_MS=limit, BASH_MAX_TIMEOUT_MS=limit)  # as with pi: the task's limit only
    if sys.platform == "win32":
        env["CLAUDE_CODE_GIT_BASH_PATH"] = _bash()
    home = trial / "home"
    for folder in (home / "AppData" / "Roaming", home / "AppData" / "Local"):
        folder.mkdir(parents=True, exist_ok=True)
    # The docker client keeps the real folders (its context, its SSH keys): the relay gives them back to it.
    env["BANC_ENV_HOTE"] = json.dumps({k: os.environ.get(k) for k in HOME_NAMES})
    drive, rest = os.path.splitdrive(str(home))
    env.update(
        HOME=str(home), USERPROFILE=str(home), HOMEDRIVE=drive, HOMEPATH=rest or str(home),
        APPDATA=str(home / "AppData" / "Roaming"), LOCALAPPDATA=str(home / "AppData" / "Local"),
    )
    if server.get("account"):
        # Claude Code as it is otherwise: no address, token, model alias, window or answer limit, betas left on.
        del env["CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS"]
        env["CLAUDE_CONFIG_DIR"] = server["account"]
        return env
    config = trial / "claude-config"
    config.mkdir(exist_ok=True)
    model = server["model"]
    env.update(
        CLAUDE_CONFIG_DIR=str(config),
        ANTHROPIC_BASE_URL=server["base_url"].removesuffix("/v1"), ANTHROPIC_AUTH_TOKEN=server.get("token") or TOKEN,
        # Every model name Claude Code may ask for is the one under test.
        ANTHROPIC_MODEL=model, ANTHROPIC_SMALL_FAST_MODEL=model, CLAUDE_CODE_SUBAGENT_MODEL=model,
        **{f"ANTHROPIC_DEFAULT_{x}_MODEL": model for x in ("FABLE", "OPUS", "SONNET", "HAIKU")},
        # The same window and answer limit as pi, no time limit on a command either.
        CLAUDE_CODE_MAX_CONTEXT_TOKENS=str(server["context"]),
        CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(server["max_tokens"]),
        API_TIMEOUT_MS=limit,
    )
    if server.get("thinking_format") == "qwen-chat-template":  # what pi sends for Qwen
        env["CLAUDE_CODE_EXTRA_BODY"] = json.dumps(
            {"chat_template_kwargs": {"enable_thinking": True, "preserve_thinking": True}})
    return env


def guard_settings(hook=HOOK):
    """The settings given on the command line: they apply even with every settings file left out."""
    node = Path(shutil.which("node")).as_posix()
    return {
        "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{
            "type": "command", "command": f'"{node}" "{Path(hook).as_posix()}" || exit 2',
            "timeout": 30, "onFailure": "block"}]}]},
        # Nothing is allowed by rule: a write or a command runs only when the guard answers "allow". Claude Code
        # lets reads inside its folder and read-only commands run with no rule: the guard is asked about them too,
        # and both nets keep them closed when it breaks.
        "permissions": {"defaultMode": "dontAsk", "deny": ["WebFetch", "WebSearch", "PowerShell"]},
        "skipWebFetchPreflight": True, "autoMemoryEnabled": False,
        # Nothing sent to my phone about a session of the bench.
        "remoteControlAtStartup": False, "inputNeededNotifEnabled": False, "agentPushNotifEnabled": False,
    }


# What keeps a session apart from my own set-up, the same in every mode.
APART = ["--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands"]


def pinned(server, env):
    """What the settings of the command line add with my sign-in. My global configuration has its own `env` block,
    which would override the environment (seen: all requests sent to another address): the command line wins over
    it.

    No `cleanupPeriodDays` here, on purpose: with my settings left out and no retention given, Claude Code pauses
    its clean-up of old conversations. Giving one, however long, would start it (tried: a session of 13 minutes)."""
    names = [*ROUTING, *STARTUP, *QUIET, *HOME_NAMES, "CLAUDE_CODE_GIT_BASH_PATH"]
    values = {n: env.get(n, "") for n in names}
    values["ANTHROPIC_BASE_URL"] = server["base_url"].removesuffix("/v1")
    return {"env": values}


def command(trial, server, tools, prompt, env, settings=None):
    settings = copy.deepcopy(settings or guard_settings())
    if server.get("account"):
        settings.update(pinned(server, env))
    path = trial / "claude-settings.json"
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    args = [str(CLI), "--print", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
            "--model", server["model"], "--tools", ",".join(TOOLS[t] for t in tools.split(",") if t),
            "--permission-mode", "dontAsk", "--settings", str(path), *APART]
    if server.get("account"):
        args += ["--effort", server["effort"], "--max-budget-usd", str(server["budget_usd"]),
                 "--no-session-persistence"]
    return [*args, "--", prompt]


def init_problems(event, server, tools):
    """What the opening event of a session shows that was not asked for. Anything here ends the bench."""
    asked = sorted(TOOLS[t] for t in tools.split(",") if t)
    found = []
    if sorted(event.get("tools", ["not said"])) != asked:
        found.append(f"tools {event.get('tools')} instead of {asked}")
    for name in ("mcp_servers", "skills", "slash_commands", "agents"):
        if event.get(name) != []:
            found.append(f"{name}: {event.get(name)}")
    extra = [p.get("name") for p in event.get("plugins", [{"name": "not said"}])
             if p.get("path") != "builtin" or p.get("name") not in BUILTIN_PLUGINS]
    if extra:
        found.append(f"plugins: {extra}")
    if event.get("memory_paths"):
        found.append(f"memory: {event['memory_paths']}")
    wanted = {"permissionMode": "dontAsk", "output_style": "default", "claude_code_version": version()}
    if server.get("account"):
        wanted.update(model=server["model"], apiKeySource="none")
        if server["base_url"] == ACCOUNT_URL:  # false in the dry run, which has its own server
            wanted["served_by_anthropic"] = True
    found += [f"{k}: {event.get(k)!r} instead of {v!r}" for k, v in wanted.items() if event.get(k) != v]
    return found


def opening(trace):
    """The system/init event of a session, or None."""
    text = trace.read_text(encoding="utf-8", errors="replace") if trace.exists() else ""
    for line in text.split("\n")[:-1]:  # the last piece may not be whole yet
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            return event
    return None


class InitWatch:
    """Reads the opening event as soon as it is written and ends the session at once if it shows too much.
    `then` is another watch of proc.run (the network one)."""

    def __init__(self, trace, server, tools, then=None):
        self.trace, self.server, self.tools, self.then = trace, server, tools, then
        self.problems, self._thread = [], None

    def start(self, job, kill):
        if self.then:
            self.then.start(job, kill)
        self._stop = threading.Event()

        def look():
            while not self._stop.wait(0.02):
                if event := opening(self.trace):
                    self.problems = init_problems(event, self.server, self.tools)
                    if self.problems:
                        kill()
                    return

        self._thread = threading.Thread(target=look, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(timeout=10)
        if self.then:
            self.then.stop()


def conversations(config):
    """The conversation files under a configuration folder: their names only, none is opened."""
    projects = Path(config) / "projects"
    return {p.relative_to(projects).as_posix() for p in projects.rglob("*.jsonl")}


def launch(server, args, cwd, env, trace, limit_s, watch, say=print):
    """proc.run for one session. With my sign-in, my conversation files are listed before and after it, and the
    bench stops for good if a single one is gone, however the session ended."""
    if not server.get("account"):
        return proc.run(args, cwd, env, trace, limit_s, watch=watch)
    before = conversations(server["account"])
    try:
        return proc.run(args, cwd, env, trace, limit_s, watch=watch)
    finally:
        after = conversations(server["account"])
        gone = sorted(before - after)
        say(f"conversation files: {len(before)} before, {len(after)} after, {len(gone)} gone")
        if gone:
            sys.exit(f"STOP: {len(gone)} conversation file(s) of mine disappeared during a session. Tell before any "
                     "other run.\n" + "\n".join(gone[:20]))


def stop_unless_as_asked(trace, server, tools):
    event = opening(trace)
    found = init_problems(event, server, tools) if event else ["no opening event"]
    if found:
        sys.exit("STOP: the session is not the one asked for, the run is not recorded. Tell before any other run.\n"
                 + "\n".join(found) + f"\nsee {trace}")


def refuse_leaks(server, env, network):
    """The last gate before my token is used: Anthropic only, no address, key or proxy of anybody else."""
    found = [k for k in ROUTING if env.get(k)] + [k for k in env if k.upper() == "ANTHROPIC_BASE_URL"]
    if server["base_url"] != ACCOUNT_URL:
        found.append(f"base address {server['base_url']}")
    if network:
        found.append("a network watch with its proxy")
    if found:
        sys.exit("STOP: with my sign-in nothing may change where requests go: " + ", ".join(found))


def week_used(folder, config=None):
    """The share of the week already used (0 to 1), read from one very small request. Stops if it cannot be read:
    no run without the quota guard."""
    tasks.remove(folder)
    folder.mkdir(parents=True)
    server = account(PROBE_MODEL, "low", 0.10, config)
    env = environment(folder, server, 120)
    refuse_leaks(server, env, None)
    trace = folder / "claude.jsonl"
    watch = InitWatch(trace, server, "")
    launch(server, command(folder, server, "", "Réponds seulement : ok", env), folder, env, trace, 120, watch)
    stop_unless_as_asked(trace, server, "")
    used = None
    for line in trace.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            used = _week(json.loads(line), used)
        except ValueError:
            continue
    if used is None:
        sys.exit(f"the share of the week used cannot be read (see {folder}): no run without that guard")
    return used


def _week(event, before=None):
    if event.get("type") != "rate_limit_event":
        return before
    windows = (event.get("rate_limit_info") or {}).get("unifiedWindows") or {}
    return (windows.get("seven_day") or {}).get("utilization", before)


def read_guard(path):
    if not path.exists():
        return {}
    return {x["id"]: x["allowed"] for x in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def _union(spans):
    """Seconds covered by at least one of the (start, end) spans."""
    total, reached = 0.0, None
    for start, end in sorted(spans):
        start = max(start, reached or start)
        total += max(0.0, end - start)
        reached = max(reached or end, end)
    return total


def _at(event):
    stamp = event.get("timestamp")
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() if stamp else None


def read_trace(path, guard_log):
    text = path.read_text(encoding="utf-8", errors="replace")
    answers, calls, results, decided = {}, {}, {}, read_guard(guard_log)
    current = error = model_ms = None
    asked, spans, waits = {}, [], []
    cost = window = cut = None
    models = []
    compactions = reasoning = 0
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "stream_event":
            part = event.get("event", {})
            if part.get("type") == "message_start":
                message = part.get("message", {})
                current = message.get("id")
                if message.get("model") and message["model"] not in models:
                    models.append(message["model"])
                answers[current] = {"usage": dict(message.get("usage") or {}), "stop": None, "blocks": {}}
                if event.get("ttft_ms") is not None:
                    waits.append(event["ttft_ms"] / 1000)
            elif part.get("type") == "message_delta" and current in answers:
                answers[current]["usage"].update({k: v for k, v in (part.get("usage") or {}).items() if v is not None})
                answers[current]["stop"] = part.get("delta", {}).get("stop_reason")
        elif kind == "assistant":
            message = event.get("message", {})
            answer = answers.setdefault(message.get("id"), {"usage": dict(message.get("usage") or {}),
                                                            "stop": None, "blocks": {}})
            for block in message.get("content") or []:
                answer["blocks"][json.dumps(block, sort_keys=True)] = block
                if block.get("type") == "tool_use":
                    calls[block["id"]] = block.get("name")
                    asked[block["id"]] = _at(event)
        elif kind == "user":
            content = event.get("message", {}).get("content")
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_result":
                    i = block.get("tool_use_id")
                    results[i] = bool(block.get("is_error"))
                    if asked.get(i) and _at(event):
                        spans.append((asked[i], _at(event)))
        elif kind == "system" and event.get("subtype") == "compact_boundary":
            compactions += 1
        elif kind == "result":
            model_ms = event.get("duration_api_ms")
            cost = event.get("total_cost_usd")
            window = next((m.get("contextWindow") for m in (event.get("modelUsage") or {}).values()), None)
            cut = event.get("subtype") if event.get("subtype") == "error_max_budget_usd" else None
            reasoning = ((event.get("usage") or {}).get("output_tokens_details") or {}).get("thinking_tokens") or 0
            if event.get("is_error") or event.get("subtype") != "success":
                error = str(event.get("result") or event.get("errors") or event.get("subtype"))
    tokens = dict.fromkeys(("input_tokens", "output_tokens", "cache_read_input_tokens",
                            "cache_creation_input_tokens"), 0)
    short = 0  # written to the cache for 5 minutes only: another price than for an hour
    sizes, firsts = [], []
    thinking = broken = truncated = 0
    for answer in answers.values():
        usage, blocks = answer["usage"], list(answer["blocks"].values())
        for k in tokens:
            tokens[k] += usage.get(k) or 0
        short += (usage.get("cache_creation") or {}).get("ephemeral_5m_input_tokens") or 0
        read = sum(usage.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens",
                                                "cache_creation_input_tokens"))
        firsts.append(read)
        sizes.append(read + (usage.get("output_tokens") or 0))
        truncated += answer["stop"] == "max_tokens"
        thinking += sum(len(b.get("thinking", "")) for b in blocks if b.get("type") == "thinking")
        written = "".join(b.get("text", "") for b in blocks)
        broken += not any(b.get("type") == "tool_use" for b in blocks) and bool(agent.BROKEN_CALL.search(written))
    # A call which ran must have been allowed by the guard: anything else means the guard was not in place.
    unguarded = [calls.get(i, "?") for i, failed in results.items() if not failed and not decided.get(i)]
    # Time spent writing, as the answers came in: the time of the requests without the wait before each answer.
    writing = model_ms / 1000 - sum(waits) if model_ms and len(waits) == len(answers) else 0
    # A count of zero which the server never gives (llama.cpp) stays out: "not measured", not 0.
    figures = {"model_seconds": round(model_ms / 1000, 1) if model_ms else None,
               "tool_seconds": round(_union(spans), 1),
               "first_token_s": round(waits[0], 2) if waits else None,
               "stream_write_tps": round(tokens["output_tokens"] / writing, 1) if writing > 1 else None,
               **({"reasoning_tokens": reasoning} if reasoning else {}),
               **({"tokens_cache_written": written} if (written := tokens["cache_creation_input_tokens"]) else {}),
               **({"tokens_cache_written_5m": short} if short else {})}
    return {**figures, "tokens_in": tokens["input_tokens"], "tokens_cached": tokens["cache_read_input_tokens"],
            "tokens_out": tokens["output_tokens"], "thinking_chars": thinking, "turns": len(answers),
            "tool_calls": len(calls), "truncated": truncated, "max_context": max(sizes, default=0),
            "first_input_tokens": firsts[0] if firsts else 0, "broken_tool_calls": broken,
            "refused_calls": sum(not ok for ok in decided.values()),
            "unfinished_tool": bool(set(calls) - set(results)), "compactions": compactions,
            "unguarded_calls": unguarded, "error": error,
            "account": {"cost_usd": cost, "context_window": window, "model_answered": models,
                        **({"flag": "cut by the budget"} if cut else {})}}


def run(trial, server, task, prompt, env, worktree, network=None, settings=None):
    """One session. Raises SystemExit, the run unrecorded, if the session is not the one asked for, if something
    tried to leave the machine or if a tool ran without the guard. With my account there is no network watch: the
    model is at Anthropic."""
    guard_log, trace = trial / "guard.jsonl", trial / "claude.jsonl"
    env.update(network.environment() if network else {}, BANC_WORKTREE=str(worktree), BANC_GUARD_LOG=str(guard_log))
    if server.get("account"):
        refuse_leaks(server, env, network)
    args = command(trial, server, task.tools, prompt, env, settings)
    watch = InitWatch(trace, server, task.tools, network)
    code, seconds = launch(server, args, worktree, env, trace, task.time_limit_s, watch)
    stop_unless_as_asked(trace, server, task.tools)
    if network and network.attempts:
        sys.exit("STOP: something tried to leave the machine, the run is not recorded. Tell before any other run.\n"
                 + "\n".join(network.attempts[:20]))
    outcome = read_trace(trace, guard_log)
    if unguarded := outcome.pop("unguarded_calls"):
        sys.exit(f"STOP: tools ran without the guard ({', '.join(unguarded)}), the run is not recorded: "
                 f"see {trace}")
    paid = outcome.pop("account")
    if server.get("account"):  # a price or a quota means nothing for my own server
        outcome.update({k: v for k, v in paid.items() if v not in (None, [])})
    return {"seconds": seconds, "exit": code, **outcome}
