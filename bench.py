#!/usr/bin/env python3
"""Local coding bench: speed and three coding tasks against any OpenAI-compatible server.

    python bench.py check                       # build the containers, no model needed
    python bench.py dry-run                     # Claude Code against a fake server: network and guard
    python bench.py run --label my-config --base-url http://127.0.0.1:8080/v1
    python bench.py run --label sonnet --agent claude-code --account --model claude-sonnet-5-6 --only mini-bug
    python bench.py report                      # write RESULTS.md and CAMPAIGNS.md from results/
"""
import argparse
import contextlib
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
WEEK_LIMIT = 0.02  # --account: share of my week the bench may use in all (see work/quota.json)


def get_json(url, api_key):
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}",
                                                   "User-Agent": "local-coding-bench"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.loads(r.read())


def describe_server(args):
    if args.account:  # a Claude model with my sign-in: nothing to ask a server, no window or limit of mine
        return {**claude.account(args.model, args.effort, args.budget_usd), "api_key": None, "token": None,
                "context": None, "max_tokens": None, "build": None, "props": {}, "thinking_format": None}
    base = (args.base_url or "http://127.0.0.1:8080/v1").rstrip("/")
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
    if args.account:
        return {"name": claude.NAME, "version": claude.version(), "settings": {
            "account": True, "effort": args.effort, "budget_per_run_usd": args.budget_usd,
            "compaction": "automatic, Claude Code's own", "extensions": "the bench guard only",
            "context_files": "none", "command_time_limit": "that of the task"}}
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
        "engine": {"name": "Anthropic API"} if args.account else  # it has no version I can read
        {"name": "llama.cpp" if server["build"] else "unknown", "version": server["build"] or "unknown"},
        "model": {"name": name, "files": files},
        "settings": {"effort": args.effort} if args.account else
        {"context": server["context"], "max_output_tokens": server["max_tokens"],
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
    if args.account:  # what the dry run measured is about my own server, its tools aside
        data["harness"]["settings"].update({"tools": ", ".join(imposed["tools"]),
                                            "network": "not watched: the model is at Anthropic"})
        return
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
        # With my sign-in the model is not on this PC: its memory would be that of whatever else runs here.
        with contextlib.nullcontext() if args.account else telemetry.Sampler(args.server_pid) as memory:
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
    # Only the number of hidden checks goes to the results (total - passed). Their names are never shown: they stay
    # in verdict.json, in the work folder.
    record = {"task": task.id, "run": number, "started": started, **outcome, "had_error": bool(error),
              "error": re.sub(r"(https?://|[A-Za-z]:[/\\]|/(home|Users)/)\S*", "...", error or "")[:200],
              "passed": verdict["passed"], "total": verdict["total"], "success": verdict["success"] and not outcome["broken_tool_calls"],
              **speeds, **({"memory": memory.peaks} if memory else {})}
    data["tasks"].append(record)
    save(data)
    keep_trace(data, task, number, trial)
    print(f"{task.id} #{number}: {record['passed']}/{record['total']} in {record['seconds']} s, "
          f"{record['tokens_out']} tokens written, context {record['max_context']}", flush=True)
    return record


def run_within_quota(args, server, data, task, number, log):
    """One run with my sign-in, the share of the week read before and after. The bench stops for good once its runs
    have used WEEK_LIMIT of the week. The figure is the whole account's: other sessions count too."""
    work = Path(args.work).resolve()
    ledger = work / "quota.json"
    quota = json.loads(ledger.read_text()) if ledger.exists() else {"spent": 0}

    def book(now_used):
        quota["spent"] = round(quota["spent"] + max(0, now_used - quota.pop("open")), 4)

    def stop_if_over():
        if quota["spent"] >= WEEK_LIMIT:
            sys.exit(f"STOP: the runs of the bench have used {quota['spent'] * 100:.0f} points of my week, "
                     f"the limit is {WEEK_LIMIT * 100:.0f}: see {ledger}")

    before = claude.week_used(work / "quota-probe")
    if "open" in quota:  # a run which was cut short: what it used still counts
        book(before)
        ledger.write_text(json.dumps(quota))
    stop_if_over()
    quota["open"] = before
    ledger.write_text(json.dumps(quota))
    record = run_task(args, server, data, task, number, log, None)
    after = claude.week_used(work / "quota-probe")
    book(after)
    ledger.write_text(json.dumps(quota))
    record["week_share"] = round(max(0, after - before), 4)  # what the run used, not where my week stands
    if record.get("context_window"):  # the one Claude Code says it works with
        data["settings"]["context"] = record["context_window"]
    save(data)
    print(f"week used: {before:.0%} before, {after:.0%} after; the bench in all: {quota['spent'] * 100:.0f} points",
          flush=True)
    stop_if_over()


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
    if args.account:
        if args.agent != "claude-code" or not args.model:
            sys.exit("--account goes with --agent claude-code and --model")
        if args.base_url or args.api_key:
            sys.exit("--account talks to Anthropic with my sign-in: no --base-url, no --api-key")
        if unnamed := [x for x in wanted if x not in tasks.TASKS]:
            sys.exit(f"--account: name the tasks with --only ({', '.join(unnamed)} is not one)")
    server = describe_server(args)
    if args.agent == "claude-code":
        claude.check(server)
        if not args.account:
            claude.speaks_anthropic(server)
    data = load(args.label)
    if (other := data.get("harness", {}).get("name")) and other != args.agent:
        sys.exit(f"--label {args.label} holds an unfinished {other} campaign: one label per agent")
    if args.account and data.get("model", {}).get("name", args.model) != args.model:
        sys.exit(f"--label {args.label} holds an unfinished campaign of another model: one label per model")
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
            network = None if args.account else netwatch.Network(server["base_url"])
        for task in tasks.TASKS.values():
            if task.id not in wanted and "tasks" not in wanted:
                continue
            done = {r["run"] for r in data["tasks"] if r["task"] == task.id}
            for number in range(1, (args.runs or task.passes) + 1):
                if number not in done:
                    if args.account:
                        run_within_quota(args, server, data, task, number, log)
                    else:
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
    # With my sign-in one run of each task comes first: the campaign stays open until every task has all its passes.
    data["finished"] = not args.account or all(
        sum(r["task"] == t for r in data["tasks"]) >= tasks.TASKS[t].passes for t in wanted)
    save(data)
    print(f"done in {time.monotonic() - started:.0f} s: {RESULTS / data['file']}")


def command_report(args):
    from lib import website  # only here: nothing else needs the site
    files = report.write(ROOT, args.out)
    print(f"RESULTS.md, CAMPAIGNS.md and {website.write(ROOT, args.out)} pages of docs/ written from {files} files")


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
    run.add_argument("--base-url", help="your server (default: http://127.0.0.1:8080/v1)")
    run.add_argument("--account", action="store_true",
                     help="a Claude model with the sign-in Claude Code has here (--agent claude-code, --model)")
    run.add_argument("--effort", default="high", help="--account: effort asked to the model")
    run.add_argument("--budget-usd", type=float, default=3.0, help="--account: price limit of one run")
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
    table = commands.add_parser("report", help="write RESULTS.md, CAMPAIGNS.md and the site (docs/) from results/")
    table.add_argument("--out", type=Path, help="folder to write them in (default: here)")
    table.set_defaults(do=command_report)
    for p in (run, check, dry):
        p.add_argument("--work", default=str(ROOT / "work"), help="downloads and trial folders")
    args = parser.parse_args()
    args.do(args)


if __name__ == "__main__":
    main()
