"""RESULTS.md from results/: every campaign, oldest first, every run.

One results file is one campaign; files are never overwritten by a later campaign. The tables are computed here;
the only hand-written texts are results/overview.md (top of the page) and the notes in results/notes/.
The GPU memory columns count the model server alone (dedicated memory, and what spilled to system memory), not
everything else running on the card.
"""
import json
import re
import statistics

SIZES = ("2K", "20K", "60K", "120K", "180K")
UNKNOWN = "unknown"
SETUP = {
    "hardware": [("gpu", "GPU"), ("gpu_driver", "GPU driver"), ("cpu", "CPU"), ("motherboard", "Motherboard"),
                 ("ram", "RAM"), ("disks", "Disks"), ("os", "System")],
    "engine": [("name", "Engine"), ("version", "Engine version"), ("command", "Server command line")],
    "model": [("name", "Model"), ("quantization", "Quantization"), ("files", "Model files")],
    "settings": [("context", "Context"), ("kv_cache", "KV cache"), ("placement", "Placement"),
                 ("draft", "Draft / speculation"), ("effort", "Thinking effort"),
                 ("reasoning_budget", "Thinking budget (tokens)"), ("temperature", "Temperature"),
                 ("top_p", "Top-p"), ("top_k", "Top-k"), ("min_p", "Min-p"), ("seed", "Seed"),
                 ("max_output_tokens", "Output limit per answer")],
    "harness": [("name", "Harness"), ("version", "Harness version"), ("settings", "Harness settings")],
}


def load(folder):
    campaigns = [json.loads(f.read_text(encoding="utf-8")) for f in folder.glob("*.json")]
    return sorted(campaigns, key=lambda c: (c.get("started", ""), c["label"]))


def value(x):
    if x is None or x == "" or x == {} or x == []:
        return UNKNOWN
    return str(x).replace("|", "\\|").replace("\n", " ")


def number(x, digits=0):
    return UNKNOWN if x is None else f"{x:,.{digits}f}"


def spread(values, digits=0):
    values = [v for v in values if v is not None]
    if not values:
        return UNKNOWN
    middle = number(statistics.median(values), digits)
    low, high = number(min(values), digits), number(max(values), digits)
    return middle if low == high else f"{middle} ({low}-{high})"


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def harness(c):
    return value(c.get("harness", {}).get("name"))


def when(c):
    return value(c.get("started", "")[:16].replace("T", " "))


def memory(runs, key):
    return spread([r.get("memory", {}).get(key) for r in runs], 1)


def task_names(c):
    return dict.fromkeys(r["task"] for r in c["tasks"])


def summary(campaigns):
    tasks, speed = [], []
    for c in campaigns:
        for name in task_names(c):
            runs = [r for r in c["tasks"] if r["task"] == name]
            tasks.append([
                when(c), c["label"], harness(c), name, f"{sum(r['success'] for r in runs)}/{len(runs)}",
                spread([r["passed"] for r in runs]) + f" of {max(r['total'] for r in runs)}",
                spread([r["seconds"] for r in runs]), spread([r["tokens_out"] for r in runs]),
                spread([r.get("write_tps") for r in runs], 1), spread([r.get("read_tps") for r in runs]),
                spread([r["max_context"] for r in runs]), memory(runs, "server_vram_gib"),
                memory(runs, "server_gpu_shared_gib"), memory(runs, "ram_used_gib")])
        for size in SIZES:
            runs = [r for r in c["speed"] if r["size"] == size]
            if runs:
                speed.append([
                    when(c), c["label"], size, len(runs), spread([r["prompt_tokens"] for r in runs]),
                    spread([r.get("read_tps") for r in runs]), spread([r.get("write_tps") for r in runs], 1),
                    memory(runs, "server_vram_gib"), memory(runs, "server_gpu_shared_gib"),
                    memory(runs, "ram_used_gib")])
    return ("### Coding tasks\n\nMedian (minimum-maximum) over the runs.\n\n" + table(
        ["Date", "Config", "Harness", "Task", "Solved", "Tests passed", "Time (s)", "Tokens written",
         "Write tok/s", "Read tok/s", "Max context", "Server GPU memory (GiB)", "Server GPU spill (GiB)", "PC RAM (GiB)"],
        tasks) + "\n\n### Raw speed\n\n" + table(
        ["Date", "Config", "Context", "Runs", "Prompt tokens", "Read tok/s", "Write tok/s", "Server GPU memory (GiB)",
         "Server GPU spill (GiB)", "PC RAM (GiB)"], speed))


def why(run):
    """Why a run failed or stopped; empty when it solved the task."""
    reasons = [run["flag"]] if run.get("flag") else []
    if run.get("exit") == "timeout":
        reasons.append("time limit")
    if run.get("truncated"):
        reasons.append("answer cut by the output limit")
    if run.get("had_error"):
        reasons.append("agent error: " + run.get("error", UNKNOWN))
    if run.get("broken_tool_calls"):
        reasons.append("tool call written as text, the agent stopped")
    if not run["success"] and run["passed"] < run["total"]:
        names = run.get("failed_tests") or []
        shown = ", ".join(n.split("::")[-1] for n in names[:4]) + (", ..." if len(names) > 4 else "")
        reasons.append(f"{run['total'] - run['passed']} hidden tests failed" + (f" ({shown})" if shown else ""))
    return value("; ".join(reasons)) if reasons else ""


def setup(c):
    rows = []
    for section, fields in SETUP.items():
        data = c.get(section, {})
        for key, title in fields:
            x = data.get(key)
            if key == "files" and x:
                x = "<br>".join(f"`{f['file']}`, {number(f['size'])} bytes, SHA-256 `{f['sha256']}`" for f in x)
            elif key == "command" and x:
                x = f"`{x}`"
            elif isinstance(x, dict):
                x = ", ".join(f"{k}: {v}" for k, v in x.items())
            rows.append([title, value(x)])
    rows.append(["Bench version (commit)", value(c.get("bench", {}).get("commit"))])
    rows.append(["Started", when(c)])
    if c.get("note"):
        rows.append(["Note", value(c["note"])])
    return table(["Setting", "Value"], rows)


def campaign(c):
    out = [setup(c)]
    if c["tasks"]:
        rows = [[
            r["task"], r["run"], value(r.get("started", "")[11:19]), harness(c), number(r["seconds"]),
            f"{r['passed']}/{r['total']}", "yes" if r["success"] else "no", number(r["tokens_out"]),
            number(r.get("reasoning_tokens")), number(r.get("thinking_chars")), number(r.get("tokens_in")),
            number(r.get("tokens_cached")), number(r.get("write_tps"), 1), number(r.get("read_tps")),
            number(r["max_context"]), number(r["turns"]), number(r["tool_calls"]),
            number(r.get("memory", {}).get("server_vram_gib"), 1),
            number(r.get("memory", {}).get("server_gpu_shared_gib"), 1),
            number(r.get("memory", {}).get("ram_used_gib"), 1), why(r)] for r in c["tasks"]]
        out.append("### Every task run\n\n" + table(
            ["Task", "Run", "At", "Harness", "Time (s)", "Tests", "Solved", "Tokens written", "of which thinking",
             "Thinking (characters)", "Tokens read (new)", "Tokens read (cached)", "Write tok/s", "Read tok/s",
             "Max context", "Turns", "Tool calls", "Server GPU memory (GiB)", "Server GPU spill (GiB)", "PC RAM (GiB)",
             "Why it failed or stopped"], rows))
    if c["speed"]:
        rows = [[
            r["size"], r["run"], value(r.get("started", "")[11:19]), number(r["seconds"], 1),
            number(r["prompt_tokens"]), number(r["completion_tokens"]), number(r.get("read_tps")),
            number(r.get("write_tps"), 1), number(r.get("memory", {}).get("server_vram_gib"), 1),
            number(r.get("memory", {}).get("server_gpu_shared_gib"), 1),
            number(r.get("memory", {}).get("ram_used_gib"), 1)] for r in c["speed"]]
        out.append("### Every speed run\n\n" + table(
            ["Context", "Run", "At", "Time (s)", "Tokens read", "Tokens written", "Read tok/s", "Write tok/s",
             "Server GPU memory (GiB)", "Server GPU spill (GiB)", "PC RAM (GiB)"], rows))
    return folded(f"<b>{when(c)} - {c['label']}</b> (harness: {harness(c)})", "\n\n".join(out))


def folded(title, body):
    return f"<details>\n<summary>{title}</summary>\n\n{body}\n\n</details>"


def in_brief(chosen, campaigns):
    """One row per chosen setup, from its latest campaign. chosen: (label, setup name, draft) triples."""
    picked = []
    for label, name, draft in chosen:
        found = [c for c in campaigns if c["label"] == label]
        if found:
            picked.append((found[-1], name, draft))
    tasks = list(dict.fromkeys(t for c, _, _ in picked for t in task_names(c)))
    rows = []
    for c, name, draft in picked:
        row = [name, number(c.get("settings", {}).get("context")), draft]
        for task in tasks:
            runs = [r for r in c["tasks"] if r["task"] == task]
            if not runs:
                row.append("not run")
                continue
            solved = sum(r["success"] for r in runs)
            tests = "" if solved == len(runs) else (
                f" ({number(statistics.median(r['passed'] for r in runs))}/{runs[0]['total']} tests)")
            row.append(f"**{solved}/{len(runs)}**{tests}, {number(statistics.median(r['seconds'] for r in runs))} s")
        at60 = [r for r in c["speed"] if r["size"] == "60K"]
        for key in ("write_tps", "read_tps"):
            values = [r[key] for r in at60 if r.get(key) is not None]
            row.append(number(statistics.median(values)) if values else UNKNOWN)
        rows.append(row)
    main = table(["Setup", "Context window", "Draft model", *tasks, "Writes tok/s at 60K", "Reads tok/s at 60K"], rows)
    return main, per_task(picked, tasks)


def tool_time(run):
    """Time spent running the model's commands. A command still running when the time limit stopped the run has no
    duration of its own: it then gets what is left after writing and reading."""
    if run.get("unfinished_tool"):
        return run["seconds"] - (run.get("write_seconds") or 0) - (run.get("read_seconds") or 0)
    return run.get("tool_seconds")


def per_task(picked, tasks):
    """For each task and setup: tokens written, round trips, and where the time went."""
    rows = []
    for task in tasks:
        for c, name, _ in picked:
            runs = [r for r in c["tasks"] if r["task"] == task]
            if not runs:
                continue
            def middle(values):
                values = [v for v in values if v is not None]
                return number(statistics.median(values)) if values else UNKNOWN
            rows.append([
                task, name, spread([r["tokens_out"] for r in runs]), middle([r["turns"] for r in runs]),
                middle([r.get("write_seconds") for r in runs]), middle([r.get("read_seconds") for r in runs]),
                middle([tool_time(r) for r in runs]), middle([r["seconds"] for r in runs])])
    return table(["Task", "Setup", "Tokens written", "Round trips", "Writing (s)", "Reading (s)", "Commands (s)",
                  "Total (s)"], rows)


BRIEF = re.compile(r"<!-- in-brief\n(.*?)\n-->", re.S)


def overview(root, campaigns):
    """results/overview.md with its "in brief" block replaced by the tables, and the first table alone."""
    path = root / "results" / "overview.md"
    if not path.exists():
        return None, None
    text = path.read_text(encoding="utf-8").strip()
    block = BRIEF.search(text)
    if not block:
        return text, None
    chosen = [[x.strip() for x in line.split("|")] for line in block[1].splitlines() if line.strip()]
    brief, details = in_brief(chosen, campaigns)
    both = (f"{brief}\n\nTokens written per task (median, minimum-maximum), round trips with the model and where the time "
            "went (medians, so the parts do not add up exactly to the total). A token is not the same size from one "
            f"model to another: compare token counts within a model, times across models.\n\n{details}")
    return text[:block.start()] + both + text[block.end():], brief


def study(s):
    """A note (results/notes/*.json): its own explanation, then its tables of measurements."""
    where = ", ".join(value(s.get(k)) for k in ("date", "model", "engine", "gpu"))
    tables = [table(t["columns"], [[value(x) for x in row] for row in t["rows"]]) for t in s["tables"]]
    return "\n\n".join([f"## {s['title']}", f"{where}.", *s["text"], *tables])


def write(root):
    """Write RESULTS.md, and the summary between the markers of README.md."""
    campaigns = load(root / "results")
    if not campaigns:
        raise SystemExit("no results yet")
    last = max(c.get("updated", c.get("started", "")) for c in campaigns)[:16].replace("T", " ")
    head = (f"# Results\n\nLast measurement: {value(last)}. Generated by `python bench.py report` from "
            "`results/`: do not edit. Every campaign is kept and folded at the bottom, oldest first.")
    top, brief = overview(root, campaigns)
    studies = [study(json.loads(f.read_text(encoding="utf-8")))
               for f in sorted((root / "results" / "notes").glob("*.json"))]
    every = folded("Every campaign in two tables (tasks, raw speed)", summary(campaigns))
    text = "\n\n".join([head, *([top] if top else []), *studies, "## All campaigns", every,
                        *map(campaign, campaigns)]) + "\n"
    (root / "RESULTS.md").write_text(text, encoding="utf-8", newline="\n")
    readme = root / "README.md"
    begin, end = "<!-- RESULTS -->", "<!-- /RESULTS -->"
    content = readme.read_text(encoding="utf-8")
    if begin in content and end in content:
        block = (f"{begin}\n\nLast measurement: {value(last)}. Every run, with all settings, is in "
                 f"[RESULTS.md](RESULTS.md).\n\n{brief or summary(campaigns)}\n\n{end}")
        content = content[:content.index(begin)] + block + content[content.index(end) + len(end):]
        readme.write_text(content, encoding="utf-8", newline="\n")
    return len(campaigns)
