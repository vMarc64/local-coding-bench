"""Run pi on one task and read what happened from its JSON trace. claude.py does the same for Claude Code."""
import json
import os
import re
import sys
from pathlib import Path

from . import proc, relay

ROOT = Path(__file__).resolve().parent.parent
PI = ROOT / "node_modules" / "@earendil-works" / "pi-coding-agent" / "dist" / "cli.js"

# The agent sees these host variables only.
KEEP = ("PATH PATHEXT SYSTEMROOT WINDIR SYSTEMDRIVE PROGRAMFILES PROGRAMFILES(X86) PROGRAMDATA LOCALAPPDATA "
        "USERPROFILE HOMEDRIVE HOMEPATH HOME COMSPEC USERNAME DOCKER_HOST SSH_AUTH_SOCK LANG").split()


def _write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


NAME = "pi"


def version():
    return json.loads((ROOT / "package.json").read_text())["dependencies"]["@earendil-works/pi-coding-agent"]


def environment(trial, server=None, task_limit_s=None):
    env = {k: os.environ[k] for k in KEEP if k in os.environ}
    temp = trial / "temp"
    temp.mkdir(exist_ok=True)
    gitconfig = trial / "gitconfig-empty"
    gitconfig.touch()
    env.update(TEMP=str(temp), TMP=str(temp), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", PI_OFFLINE="1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(gitconfig), GIT_TERMINAL_PROMPT="0",
               GIT_AUTHOR_NAME="bench", GIT_COMMITTER_NAME="bench",
               GIT_AUTHOR_EMAIL="bench@example.invalid", GIT_COMMITTER_EMAIL="bench@example.invalid")
    return env


def add_container(env, trial, worktree, container, mount):
    """Route the agent's `docker` command through the relay."""
    import shutil

    real = shutil.which("docker")
    shim = relay.installer_commande(trial / "bin", sys.executable)
    state = trial / "relay-state.json"
    env.update(BANC_CONTENEUR=container, BANC_WORKTREE=str(worktree), BANC_MONTAGE=mount,
               BANC_RELAIS_ETAT=str(state), BANC_DOCKER_REEL=real, **relay.ENV_GIT_BASH)
    env["PATH"] = str(shim) + os.pathsep + env["PATH"]
    relay.Relais(container, worktree, mount, state).pousser()


def command(trial, server, tools, prompt):
    config = trial / "agent"
    config.mkdir()
    compat = {"supportsDeveloperRole": False, "supportsReasoningEffort": False}
    if server["thinking_format"]:
        compat["thinkingFormat"] = server["thinking_format"]
    _write_json(config / "models.json", {"providers": {"local": {
        "api": "openai-completions", "baseUrl": server["base_url"], "apiKey": server["api_key"], "compat": compat,
        "models": [{"id": server["model"], "contextWindow": server["context"], "maxTokens": server["max_tokens"],
                    "reasoning": True}]}}})
    _write_json(config / "settings.json", {"enableAnalytics": False,
                                           "compaction": {"enabled": True, "reserveTokens": 4096}})
    sessions = trial / "session"
    sessions.mkdir()
    return ["node", str(PI), "--offline", "--agent-dir", str(config), "--session-dir", str(sessions),
            "--no-extensions", "--no-mcp", "--no-skills", "--no-prompt-templates", "--no-themes",
            "--no-context-files", "--no-approve", "--provider", "local", "--model", server["model"],
            "--thinking", "high", "--print", "--mode", "json", "-e", str(ROOT / "agent" / "guard.ts"),
            "--tools", tools, "--", prompt]


BROKEN_CALL = re.compile(r"<(?:[\w-]+:)?(?:function_calls|invoke)\b|<tool_call>|<function=")


def read_trace(path):
    tokens = dict.fromkeys(("input", "output", "cacheRead", "cacheWrite"), 0)
    turns = tool_calls = truncated = biggest = 0
    thinking = broken = 0
    error = first = None
    tool_ms, running = 0, set()
    text = path.read_text(encoding="utf-8", errors="replace")
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "tool_execution_start":
            tool_calls += 1
            running.add(event.get("toolCallId"))
        if event.get("type") == "tool_execution_end":
            running.discard(event.get("toolCallId"))
            tool_ms += event.get("durationMs") or 0
        message = event.get("message", {})
        if event.get("type") != "message_end" or message.get("role") != "assistant":
            continue
        turns += 1
        usage = message.get("usage", {})
        for k in tokens:
            tokens[k] += usage.get(k, 0) or 0
        if first is None:
            first = sum(usage.get(k, 0) or 0 for k in ("input", "cacheRead", "cacheWrite"))
        biggest = max(biggest, sum(usage.get(k, 0) or 0 for k in ("input", "cacheRead", "cacheWrite", "output")))
        truncated += message.get("stopReason") == "length"
        content = message.get("content")
        thinking += sum(len(b.get("thinking", "")) for b in content if isinstance(b, dict)) if isinstance(content, list) else 0
        error = message.get("errorMessage") or error
        # A tool call written as plain text: the agent loop sees no call and stops, believing it is done.
        blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
        written = "".join(b.get("text", "") for b in blocks) if blocks else str(content or "")
        broken += not any(b.get("type") == "toolCall" for b in blocks) and bool(BROKEN_CALL.search(written))
    return {"tokens_in": tokens["input"], "tokens_cached": tokens["cacheRead"], "tokens_out": tokens["output"],
            "thinking_chars": thinking, "turns": turns, "tool_calls": tool_calls, "truncated": truncated, "max_context": biggest,
            "first_input_tokens": first or 0,
            "broken_tool_calls": broken, "tool_seconds": round(tool_ms / 1000, 1), "unfinished_tool": bool(running),
            "compactions": len(re.findall(r'"type"\s*:\s*"compaction_(?:start|begin)"', text)), "error": error}


def run(trial, server, task, prompt, env, worktree, network=None):
    args = command(trial, server, task.tools, prompt)
    code, seconds = proc.run(args, worktree, env, trial / "pi.jsonl", task.time_limit_s)
    return {"seconds": seconds, "exit": code, **read_trace(trial / "pi.jsonl")}
