#!/usr/bin/env python3
"""Local coding bench: speed and three coding tasks against any OpenAI-compatible server.

    python bench.py check                       # build the containers, no model needed
    python bench.py run --label my-config --base-url http://127.0.0.1:8080/v1
    python bench.py report                      # Markdown tables from results/
"""
import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True
from lib import agent, containers, report, speed, tasks, telemetry  # noqa: E402

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def get_json(url, api_key):
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}",
                                                   "User-Agent": "local-coding-bench"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.loads(r.read())


def describe_server(args):
    base = args.base_url.rstrip("/")
    model = args.model or get_json(base + "/models", args.api_key)["data"][0]["id"]
    context, build = args.context, None
    try:  # llama.cpp only
        props = get_json(base.removesuffix("/v1") + "/props", args.api_key)
        context = context or props["default_generation_settings"]["n_ctx"]
        build = props.get("build_info")
    except Exception:
        pass
    if not context:
        sys.exit("--context is required: the server does not report its context size.")
    return {"base_url": base, "api_key": args.api_key, "model": model, "context": context, "build": build,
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
        out = {f"{k}_tps": round(n / ms * 1000, 1) for k, (n, ms) in totals.items() if ms}
        out.update({f"{k}_seconds": round(ms / 1000, 1) for k, (n, ms) in totals.items() if ms})
        return out


def load(label):
    path = RESULTS / f"{label}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"label": label, "speed": [], "tasks": []}


def save(data):
    RESULTS.mkdir(exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    (RESULTS / f"{data['label']}.json").write_text(text, encoding="utf-8", newline="\n")


def run_speed(args, server, data):
    done = {(r["size"], r["run"]) for r in data["speed"]}
    for size in speed.SIZES:
        for run in range(1, args.speed_runs + 1):
            if (size, run) in done:
                continue
            with telemetry.Sampler(args.server_pid) as memory:
                result = speed.one(server, size, run)
            data["speed"].append({"size": size, "run": run, **result, "memory": memory.peaks})
            save(data)
            print(f"speed {size} #{run}: {result}", flush=True)


def run_task(args, server, data, task, number, log):
    work = Path(args.work).resolve()
    cache = work / "cache"
    trial = work / "trials" / args.label / task.id / f"run{number}"
    shutil.rmtree(trial, ignore_errors=True)
    if trial.exists():
        sys.exit(f"cannot empty {trial}")
    trial.mkdir(parents=True)
    worktree = trial / "project"
    worktree.mkdir()
    task.prepare(worktree, cache)
    env = agent.environment(trial)
    container = None
    try:
        image = task.agent_image(cache)
        task.verify_image(cache)  # built before the clock starts
        if image:
            container = containers.start_sandbox(image)
            agent.add_container(env, trial, worktree, container, task.mount)
        log.mark()
        with telemetry.Sampler(args.server_pid) as memory:
            outcome = agent.run(trial, server, task, task.prompt(cache), env, worktree)
        speeds = log.speeds()
    finally:
        if container:
            containers.remove(container)
    if not outcome["tokens_out"]:
        sys.exit(f"no answer from the model (see {trial / 'pi.jsonl'}.stderr): run not recorded. {outcome['error']}")
    tasks.git(["add", "-A"], cwd=worktree)
    (trial / "diff.patch").write_bytes(tasks.git(["diff", "--cached", "--binary"], cwd=worktree).stdout)
    verdict = task.verify(worktree, cache)
    (trial / "verdict.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")
    error = outcome.pop("error")
    record = {"task": task.id, "run": number, **outcome, "had_error": bool(error),
              "passed": verdict["passed"], "total": verdict["total"], "success": verdict["success"],
              "failed_tests": verdict["failures"], **speeds, "memory": memory.peaks}
    data["tasks"].append(record)
    save(data)
    print(f"{task.id} #{number}: {record['passed']}/{record['total']} in {record['seconds']} s, "
          f"{record['tokens_out']} tokens written, context {record['max_context']}", flush=True)


def command_run(args):
    if not re.fullmatch(r"[\w.-]+", args.label):
        sys.exit("--label: letters, digits, dot, dash and underscore only")
    for tool in ("git", "node", "docker"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not on PATH")
    if not agent.PI.exists() or not speed.LODASH.exists():
        sys.exit("run `npm ci` first")
    server = describe_server(args)
    data = load(args.label)
    data.setdefault("date", date.today().isoformat())
    data["server"] = {"model": re.split(r"[/\\]", server["model"])[-1], "context": server["context"],
                      "build": server["build"], "max_tokens": server["max_tokens"],
                      "thinking_format": server["thinking_format"]}
    data["harness"] = {"pi": json.loads((ROOT / "package.json").read_text())["dependencies"]
                       ["@earendil-works/pi-coding-agent"], "python": platform.python_version(),
                       "os": platform.system()}
    if args.note:
        data["note"] = args.note
    log = ServerLog(args.server_log)
    wanted = args.only.split(",")
    started = time.monotonic()
    if "speed" in wanted:
        run_speed(args, server, data)
    for task in tasks.TASKS.values():
        if task.id not in wanted and "tasks" not in wanted:
            continue
        done = {r["run"] for r in data["tasks"] if r["task"] == task.id}
        for number in range(1, (args.runs or task.passes) + 1):
            if number not in done:
                run_task(args, server, data, task, number, log)
    print(f"done in {time.monotonic() - started:.0f} s: {RESULTS / (args.label + '.json')}")


def command_check(args):
    """Build every image, then run the hidden tests on the untouched projects: each task must fail."""
    work = Path(args.work).resolve()
    broken = []
    for task in tasks.TASKS.values():
        worktree = work / "check" / task.id
        shutil.rmtree(worktree, ignore_errors=True)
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
    run.add_argument("--base-url", default="http://127.0.0.1:8080/v1")
    run.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY") or "local")
    run.add_argument("--model", help="model name to send (default: the first one the server lists)")
    run.add_argument("--context", type=int, help="context size (default: asked to llama.cpp)")
    run.add_argument("--max-tokens", type=int, default=32768, help="output limit per answer")
    run.add_argument("--thinking-format", choices=["qwen-chat-template"],
                     help="how to switch thinking on (Qwen models)")
    run.add_argument("--server-log", help="llama.cpp server log, for read and write speeds during the tasks")
    run.add_argument("--server-pid", type=int, help="server process, for its own memory")
    run.add_argument("--only", default="speed,tasks", help="speed, tasks, or task ids, comma separated")
    run.add_argument("--speed-runs", type=int, default=3)
    run.add_argument("--runs", type=int, help="runs per task (default: 3, and 5 for the task that separates)")
    run.add_argument("--note", help="free text kept with the results")
    run.set_defaults(do=command_run)
    check = commands.add_parser("check", help="build the containers and check the tasks, without any model")
    check.set_defaults(do=command_check)
    table = commands.add_parser("report", help="Markdown tables from results/")
    table.set_defaults(do=lambda a: print(report.markdown(RESULTS)))
    for p in (run, check):
        p.add_argument("--work", default=str(ROOT / "work"), help="downloads and trial folders")
    args = parser.parse_args()
    args.do(args)


if __name__ == "__main__":
    main()
