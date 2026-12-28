#!/usr/bin/env python3
"""Local coding bench: speed and three coding tasks against any OpenAI-compatible server.

    python bench.py check                       # build the containers, no model needed
    python bench.py dry-run                     # Claude Code against a fake server: network and guard
    python bench.py run --label my-config --base-url http://127.0.0.1:8080/v1
    python bench.py report                      # write RESULTS.md and CAMPAIGNS.md from results/
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
from lib import agent, claude, containers, dryrun, meta, netwatch, report, speed, tasks, telemetry  # noqa: E402

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
AGENTS = {a.NAME: a for a in (agent, claude)}  # --agent: the program which does the tasks


def get_json(url, api_key):
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}",
                                                   "User-Agent": "local-coding-bench"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.loads(r.read())


def describe_server(args):
    base = args.base_url.rstrip("/")
    api_key = args.api_key or os.environ.get("OPENAI_API_KEY") or "local"
    model = args.model or get_json(base + "/models", api_key)["data"][0]["id"]
    context, build, props = args.context, None, {}
    try:  # llama.cpp only
        props = get_json(base.removesuffix("/v1") + "/props", api_key)
        context = context or props["default_generation_settings"]["n_ctx"]
        build = props.get("build_info")
    except Exception:
        pass
    if not context:
        sys.exit("--context is required: the server does not report its context size.")
    # Claude Code gets a placeholder unless --api-key is given: never a key found in my environment.
    return {"base_url": base, "api_key": api_key, "token": args.api_key, "model": model, "context": context, "build": build, "props": props,
            "max_tokens": args.max_tokens, "thinking_format": args.thinking_format}


class ServerLog:
    """llama.cpp log: tokens and milliseconds of every request written since `mark()`."""

    def __init__(self, path):
        self.path, self.position = path, 0

    def mark(self):
        if self.path:
            self.position = os.path.getsize(self.path)

    def speeds(self):
        if not self.path:
            return {}
        with open(self.path, "rb") as f:
            f.seek(self.position)
            text = f.read().decode("utf-8", errors="replace")
        totals = {"read": [0, 0.0], "write": [0, 0.0]}
        for prompt, ms, tokens in re.findall(r"(prompt )?eval time\s*=\s*([\d.]+)\s*ms\s*/\s*(\d+)\s*tokens", text):
            total = totals["read" if prompt else "write"]
            total[0] += int(tokens)
            total[1] += float(ms)
        # Citri writes one line per answer: "prefill N tokens (x tok/s), ...; decode N tokens (y tok/s)".
        for name, key in (("prefill", "read"), ("decode", "write")):
            for tokens, rate in re.findall(name + r" (\d+) tokens \(([\d.]+) tok/s\)", text):
                if float(rate):
                    totals[key][0] += int(tokens)
                    totals[key][1] += int(tokens) / float(rate) * 1000
        out = {f"{k}_tps": round(n / ms * 1000, 1) for k, (n, ms) in totals.items() if ms}
        out.update({f"{k}_seconds": round(ms / 1000, 1) for k, (n, ms) in totals.items() if ms})
        return out


def now():
    return datetime.now().isoformat(timespec="seconds")


def load(label):
    """The unfinished campaign of this label, or a new one: a finished campaign is never written again."""
    for path in sorted(RESULTS.glob(f"*_{label}.json"), reverse=True):
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["label"] == label and not data.get("finished"):
            return data
    started = now()
    return {"label": label, "file": f"{started[:16].replace(':', '')}_{label}.json", "started": started,
            "speed": [], "tasks": []}


def describe_harness(args, server):
    if args.agent == "pi":
        return {"name": "pi", "version": agent.version(), "settings": {
            "thinking": "high", "thinking_format": server["thinking_format"] or "default",
            "compaction": "on, 4096 tokens reserved", "extensions": "the bench guard only"}}
    return {"name": claude.NAME, "version": claude.version(), "settings": {
        # Measured on 2.1.352 with the fake server: it keeps far more room free than pi.
        "compaction": "automatic, from about 23,000 tokens below the window", "extensions": "the bench guard only",
        "context_files": "none", "command_time_limit": "that of the task"}}


def describe_campaign(args, server, data):
    """Hardware, engine, model, settings and harness of this campaign (see lib/meta.py)."""
    files, paths = meta.model_files(server["props"])
    name = re.split(r"[/\\]", server["model"])[-1]
    collected = {
        "hardware": meta.hardware(),
        "engine": {"name": "llama.cpp" if server["build"] else "unknown", "version": server["build"] or "unknown"},
        "model": {"name": name, "files": files},
        "settings": {"context": server["context"], "max_output_tokens": server["max_tokens"],
                     **meta.server_settings(server["props"])},
        "harness": describe_harness(args, server),
        "bench": {"commit": meta.bench_commit()},
    }
    if args.meta:
        meta.merge(collected, json.loads(Path(args.meta).read_text(encoding="utf-8")))
    for key, value in collected.items():
        data.setdefault(key, value)
    return paths


def save(data):
    RESULTS.mkdir(exist_ok=True)
    data["updated"] = now()
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    (RESULTS / data["file"]).write_text(text, encoding="utf-8", newline="\n")


def run_speed(args, server, data):
    done = {(r["size"], r["run"]) for r in data["speed"]}
    for size in args.speed_sizes.split(","):
        for run in range(1, args.speed_runs + 1):
            if (size, run) in done:
                continue
            started = now()
            with telemetry.Sampler(args.server_pid) as memory:
                result = speed.one(server, size, run)
            data["speed"].append({"size": size, "run": run, "started": started, **result, "memory": memory.peaks})
            save(data)
            print(f"speed {size} #{run}: {result}", flush=True)


def preflight(args, server, data):
    """Before Claude Code meets the model: the whole dry run, on this machine and with this version."""
    passed, found = dryrun.run(Path(args.work) / "dry-run", server["model"], server["thinking_format"])
    if not passed:
        sys.exit("the dry run failed: no session with the model")
    imposed = found["imposed"]
    data["harness"]["settings"].update({
        "output_limit": imposed["max_tokens"], "temperature": imposed["temperature"],
        "thinking": imposed["thinking"].get("type", "not sent") if isinstance(imposed["thinking"], dict)
        else imposed["thinking"],
        "effort": imposed["effort"], "tools": ", ".join(imposed["tools"]),
        "network": f"nothing tried to leave in the dry run ({netwatch.EYES})"})


def keep_trace(data, task, number, trial):
    """The raw trace of a recorded run stays on this machine: figures can be computed again without playing."""
    kept = trial.parents[3] / "traces" / Path(data["file"]).stem / f"{task.id}-run{number}"
    tasks.remove(kept)
    kept.mkdir(parents=True)
    for name in ("pi.jsonl", "claude.jsonl", "claude.jsonl.stderr", "guard.jsonl", "claude-settings.json",
                 "verdict.json", "diff.patch"):
        if (trial / name).exists():
            shutil.copy2(trial / name, kept / name)


def run_task(args, server, data, task, number, log, network):
    work = Path(args.work).resolve()
    cache = work / "cache"
    trial = work / "trials" / args.label / task.id / f"run{number}"
    tasks.remove(trial)
    trial.mkdir(parents=True)
    worktree = trial / "project"
    worktree.mkdir()
    task.prepare(worktree, cache)
    harness = AGENTS[args.agent]
    env = harness.environment(trial, server, task.time_limit_s)
    container = None
    try:
        image = task.agent_image(cache)
        task.verify_image(cache)  # built before the clock starts
        if image:
            container = containers.start_sandbox(image)
            agent.add_container(env, trial, worktree, container, task.mount)
        log.mark()
        started = now()
        with telemetry.Sampler(args.server_pid) as memory:
            outcome = harness.run(trial, server, task, task.prompt(cache), env, worktree, network)
        speeds = log.speeds()
    finally:
        if container:
            containers.remove(container)
    if not outcome["tokens_out"]:
        trace = trial / ("pi.jsonl.stderr" if args.agent == "pi" else "claude.jsonl")
        sys.exit(f"no answer from the model (see {trace}): run not recorded. {outcome['error']}")
    tasks.git(["add", "-A"], cwd=worktree)
    (trial / "diff.patch").write_bytes(tasks.git(["diff", "--cached", "--binary"], cwd=worktree).stdout)
    verdict = task.verify(worktree, cache)
    (trial / "verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")
    error = outcome.pop("error")
    record = {"task": task.id, "run": number, "started": started, **outcome, "had_error": bool(error),
              "error": re.sub(r"(https?://|[A-Za-z]:[/\\]|/(home|Users)/)\S*", "...", error or "")[:200],
              "passed": verdict["passed"], "total": verdict["total"], "success": verdict["success"] and not outcome["broken_tool_calls"],
              "failed_tests": verdict["failures"], **speeds, "memory": memory.peaks}
    data["tasks"].append(record)
    save(data)
    keep_trace(data, task, number, trial)
    print(f"{task.id} #{number}: {record['passed']}/{record['total']} in {record['seconds']} s, "
          f"{record['tokens_out']} tokens written, context {record['max_context']}", flush=True)


def one_claude_at_a_time(work):
    work.mkdir(parents=True, exist_ok=True)
    lock = work / "claude.lock"
    try:
        lock.open("x").close()
    except FileExistsError:
        sys.exit(f"a Claude Code session of the bench is already running (or was killed: delete {lock})")
    return lock


def command_dry_run(args):
    lock = one_claude_at_a_time(Path(args.work))
    try:
        passed, _ = dryrun.run(Path(args.work) / "dry-run", thinking_format=args.thinking_format)
    finally:
        lock.unlink()
    print(f"report: {Path(args.work).resolve() / 'dry-run' / 'report.json'}")
    if not passed:
        sys.exit("the dry run failed")


def command_run(args):
    if not re.fullmatch(r"[\w.-]+", args.label):
        sys.exit("--label: letters, digits, dot, dash and underscore only")
    for tool in ("git", "node", "docker"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not on PATH")
    if unknown := set(args.speed_sizes.split(",")) - set(speed.SIZES):
        sys.exit(f"--speed-sizes: unknown size {', '.join(sorted(unknown))}")
    if not agent.PI.exists() or not speed.LODASH.exists() or not speed.MORE.exists():
        sys.exit("run `npm ci` first")
    wanted = args.only.split(",")
    if args.agent != "pi":
        if args.only != "speed,tasks" and "speed" in wanted:
            sys.exit("the speed test does not use an agent: play it without --agent")
        wanted = [x for x in wanted if x != "speed"]
    server = describe_server(args)
    if args.agent == "claude-code":
        claude.check(server)
        claude.speaks_anthropic(server)
    data = load(args.label)
    if (other := data.get("harness", {}).get("name")) and other != args.agent:
        sys.exit(f"--label {args.label} holds an unfinished {other} campaign: one label per agent")
    model_paths = describe_campaign(args, server, data)
    if args.note:
        data["note"] = args.note
    log = ServerLog(args.server_log)
    started = time.monotonic()
    if "speed" in wanted:
        run_speed(args, server, data)
    network = lock = None
    if args.agent == "claude-code":
        lock = one_claude_at_a_time(Path(args.work))
    try:
        if args.agent == "claude-code":
            preflight(args, server, data)
            network = netwatch.Network(server["base_url"])
        for task in tasks.TASKS.values():
            if task.id not in wanted and "tasks" not in wanted:
                continue
            done = {r["run"] for r in data["tasks"] if r["task"] == task.id}
            for number in range(1, (args.runs or task.passes) + 1):
                if number not in done:
                    run_task(args, server, data, task, number, log, network)
    finally:
        if network:
            network.close()
        if lock:
            lock.unlink()
    # Checksums last: reading the model files must not disturb the measurements.
    for entry, path in zip(data["model"]["files"], model_paths):
        if entry.get("sha256") == "unknown":
            entry["sha256"] = meta.sha256(path)
    data["finished"] = True
    save(data)
    print(f"done in {time.monotonic() - started:.0f} s: {RESULTS / data['file']}")


def command_check(args):
    """Build every image, then run the hidden tests on the untouched projects: each task must fail."""
    work = Path(args.work).resolve()
    broken = []
    for task in tasks.TASKS.values():
        worktree = work / "check" / task.id
        tasks.remove(worktree)
        worktree.mkdir(parents=True)
        task.prepare(worktree, work / "cache")
        task.agent_image(work / "cache")
        task.prompt(work / "cache")
        verdict = task.verify(worktree, work / "cache")
        print(f"{task.id}: untouched project {verdict['passed']}/{verdict['total']}", flush=True)
        if verdict["success"] or not verdict["total"]:
            broken.append(task.id)
            print(verdict["log"])
    if broken:
        sys.exit(f"broken tasks: {', '.join(broken)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="play the bench against a server")
    run.add_argument("--label", required=True, help="name of this configuration (results/<label>.json)")
    run.add_argument("--agent", choices=sorted(AGENTS), default="pi", help="program which does the tasks")
    run.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    run.add_argument("--api-key", help="key of your server (default for pi: OPENAI_API_KEY, or a placeholder)")
    run.add_argument("--model", help="model name to send (default: the first one the server lists)")
    run.add_argument("--context", type=int, help="context size (default: asked to llama.cpp)")
    run.add_argument("--max-tokens", type=int, default=32768, help="output limit per answer")
    run.add_argument("--thinking-format", choices=["qwen-chat-template"],
                     help="how to switch thinking on (Qwen models)")
    run.add_argument("--server-log", help="llama.cpp server log, for read and write speeds during the tasks")
    run.add_argument("--server-pid", type=int, help="server process, for its own memory")
    run.add_argument("--only", default="speed,tasks", help="speed, tasks, or task ids, comma separated")
    run.add_argument("--speed-runs", type=int, default=3)
    run.add_argument("--speed-sizes", default=speed.DEFAULT_SIZES,
                     help="context sizes of the speed test, among 2K,20K,60K,120K,180K")
    run.add_argument("--runs", type=int, help="runs per task (default: 3, and 5 for the task that separates)")
    run.add_argument("--note", help="free text kept with the results")
    run.add_argument("--meta", help="JSON file completing hardware, engine, model and settings (see USAGE.md)")
    run.set_defaults(do=command_run)
    check = commands.add_parser("check", help="build the containers and check the tasks, without any model")
    check.set_defaults(do=command_check)
    dry = commands.add_parser("dry-run", help="Claude Code against a fake server: nothing leaves, the guard holds")
    dry.add_argument("--thinking-format", choices=["qwen-chat-template"])
    dry.set_defaults(do=command_dry_run)
    table = commands.add_parser("report", help="write RESULTS.md and CAMPAIGNS.md from results/")
    table.add_argument("--out", type=Path, help="folder to write them in (default: here)")
    table.set_defaults(do=lambda a: print(f"RESULTS.md and CAMPAIGNS.md written from "
                                          f"{report.write(ROOT, a.out)} files"))
    for p in (run, check, dry):
        p.add_argument("--work", default=str(ROOT / "work"), help="downloads and trial folders")
    args = parser.parse_args()
    args.do(args)


if __name__ == "__main__":
    main()
