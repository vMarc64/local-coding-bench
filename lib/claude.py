"""Run Claude Code on one task, the same way lib/agent.py runs pi: on the host, behind the same guard, its code
in the trial container. The version is the one pinned in package.json, never the one installed on the machine.

Claude Code gets a new, empty configuration and home folder, a placeholder token and a cleaned environment: it
never sees my account, my settings or my memory, and it only talks to the server given with --base-url.
"""
import json
import os
import shutil
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit

from . import agent, proc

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
}
HOME_NAMES = ("HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA")


def version():
    return json.loads((ROOT / "package.json").read_text())["dependencies"]["@anthropic-ai/claude-code"]


def check(server):
    """Stop before anything runs if this machine or this server cannot be used safely."""
    if not CLI.exists() or json.loads((PACKAGE / "package.json").read_text())["version"] != version():
        sys.exit(f"Claude Code {version()} is not installed here: run `npm ci`")
    host = (urlsplit(server["base_url"]).hostname or "").rstrip(".").lower()
    if not host or any(host == x or host.endswith("." + x) for x in REFUSED_HOSTS):
        sys.exit("--agent claude-code sends a placeholder token and no account: give your own model server")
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
    home, config = trial / "home", trial / "claude-config"
    for folder in (home / "AppData" / "Roaming", home / "AppData" / "Local", config):
        folder.mkdir(parents=True, exist_ok=True)
    # The docker client keeps the real folders (its context, its SSH keys): the relay gives them back to it.
    env["BANC_ENV_HOTE"] = json.dumps({k: os.environ.get(k) for k in HOME_NAMES})
    drive, rest = os.path.splitdrive(str(home))
    model = server["model"]
    env.update(QUIET)
    env.update(
        HOME=str(home), USERPROFILE=str(home), HOMEDRIVE=drive, HOMEPATH=rest or str(home),
        APPDATA=str(home / "AppData" / "Roaming"), LOCALAPPDATA=str(home / "AppData" / "Local"),
        CLAUDE_CONFIG_DIR=str(config),
        ANTHROPIC_BASE_URL=server["base_url"].removesuffix("/v1"), ANTHROPIC_AUTH_TOKEN=server.get("token") or TOKEN,
        # Every model name Claude Code may ask for is the one under test.
        ANTHROPIC_MODEL=model, ANTHROPIC_SMALL_FAST_MODEL=model, CLAUDE_CODE_SUBAGENT_MODEL=model,
        **{f"ANTHROPIC_DEFAULT_{x}_MODEL": model for x in ("FABLE", "OPUS", "SONNET", "HAIKU")},
        # The same window and answer limit as pi, no time limit on a command either.
        CLAUDE_CODE_MAX_CONTEXT_TOKENS=str(server["context"]),
        CLAUDE_CODE_MAX_OUTPUT_TOKENS=str(server["max_tokens"]),
        BASH_DEFAULT_TIMEOUT_MS=str(task_limit_s * 1000), BASH_MAX_TIMEOUT_MS=str(task_limit_s * 1000),
        API_TIMEOUT_MS=str(task_limit_s * 1000),
    )
    if server.get("thinking_format") == "qwen-chat-template":  # what pi sends for Qwen
        env["CLAUDE_CODE_EXTRA_BODY"] = json.dumps(
            {"chat_template_kwargs": {"enable_thinking": True, "preserve_thinking": True}})
    if sys.platform == "win32":
        env["CLAUDE_CODE_GIT_BASH_PATH"] = _bash()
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
        "skipWebFetchPreflight": True,
    }


def command(trial, server, tools, prompt, settings=None):
    path = trial / "claude-settings.json"
    path.write_text(json.dumps(settings or guard_settings(), indent=2) + "\n", encoding="utf-8")
    return [str(CLI), "--print", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
            "--model", server["model"], "--tools", ",".join(TOOLS[t] for t in tools.split(",")),
            "--permission-mode", "dontAsk", "--settings", str(path), "--setting-sources", "",
            "--strict-mcp-config", "--disable-slash-commands", "--", prompt]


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
            reasoning = ((event.get("usage") or {}).get("output_tokens_details") or {}).get("thinking_tokens") or 0
            if event.get("is_error") or event.get("subtype") != "success":
                error = str(event.get("result") or event.get("errors") or event.get("subtype"))
    tokens = dict.fromkeys(("input_tokens", "output_tokens", "cache_read_input_tokens",
                            "cache_creation_input_tokens"), 0)
    sizes, firsts = [], []
    thinking = broken = truncated = 0
    for answer in answers.values():
        usage, blocks = answer["usage"], list(answer["blocks"].values())
        for k in tokens:
            tokens[k] += usage.get(k) or 0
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
               **({"tokens_cache_written": written} if (written := tokens["cache_creation_input_tokens"]) else {})}
    return {**figures, "tokens_in": tokens["input_tokens"], "tokens_cached": tokens["cache_read_input_tokens"],
            "tokens_out": tokens["output_tokens"], "thinking_chars": thinking, "turns": len(answers),
            "tool_calls": len(calls), "truncated": truncated, "max_context": max(sizes, default=0),
            "first_input_tokens": firsts[0] if firsts else 0, "broken_tool_calls": broken,
            "refused_calls": sum(not ok for ok in decided.values()),
            "unfinished_tool": bool(set(calls) - set(results)), "compactions": compactions,
            "unguarded_calls": unguarded, "error": error}


def run(trial, server, task, prompt, env, worktree, network, settings=None):
    """One session. Raises SystemExit, the run unrecorded, if something tried to leave the machine or a tool ran
    without the guard."""
    guard_log = trial / "guard.jsonl"
    env.update(network.environment(), BANC_WORKTREE=str(worktree), BANC_GUARD_LOG=str(guard_log))
    args = command(trial, server, task.tools, prompt, settings)
    code, seconds = proc.run(args, worktree, env, trial / "claude.jsonl", task.time_limit_s, watch=network)
    if network.attempts:
        sys.exit("STOP: something tried to leave the machine, the run is not recorded. Tell before any other run.\n"
                 + "\n".join(network.attempts[:20]))
    outcome = read_trace(trial / "claude.jsonl", guard_log)
    if unguarded := outcome.pop("unguarded_calls"):
        sys.exit(f"STOP: tools ran without the guard ({', '.join(unguarded)}), the run is not recorded: "
                 f"see {trial / 'claude.jsonl'}")
    return {"seconds": seconds, "exit": code, **outcome}
