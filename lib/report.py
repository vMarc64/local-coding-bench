"""Markdown tables from results/*.json: median (minimum to maximum)."""
import json
import statistics


def spread(values, digits=0):
    values = [v for v in values if v is not None]
    if not values:
        return "-"
    f = lambda v: f"{v:,.{digits}f}"
    middle = f(statistics.median(values))
    low, high = f(min(values)), f(max(values))
    return middle if low == high else f"{middle} ({low}-{high})"


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def markdown(folder):
    configs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.json"))]
    speed_rows, task_rows = [], []
    for c in configs:
        for size in ("2K", "20K", "60K"):
            runs = [r for r in c["speed"] if r["size"] == size]
            if not runs:
                continue
            memory = lambda key: spread([r["memory"].get(key) for r in runs], 1)
            speed_rows.append([c["label"], size, len(runs), spread([r["prompt_tokens"] for r in runs]),
                               spread([r.get("read_tps") for r in runs]), spread([r.get("write_tps") for r in runs], 1),
                               memory("vram_gib"), memory("gpu_shared_gib"), memory("ram_used_gib")])
        names = dict.fromkeys(r["task"] for r in c["tasks"])
        for name in names:
            runs = [r for r in c["tasks"] if r["task"] == name]
            memory = lambda key: spread([r["memory"].get(key) for r in runs], 1)
            task_rows.append([
                c["label"], name, len(runs), f"{sum(r['success'] for r in runs)}/{len(runs)}",
                spread([r["passed"] for r in runs]) + f" of {max(r['total'] for r in runs)}",
                spread([r["seconds"] for r in runs]), spread([r["tokens_out"] for r in runs]),
                spread([r.get("write_tps") for r in runs], 1), spread([r.get("read_tps") for r in runs]),
                spread([r["max_context"] for r in runs]), memory("vram_gib"), memory("gpu_shared_gib"),
                memory("ram_used_gib")])
    return ("### Tasks\n\n" + table(
        ["Config", "Task", "Runs", "Solved", "Hidden tests passed", "Time (s)", "Tokens written",
         "Write tok/s", "Read tok/s", "Max context", "GPU memory (GiB)", "GPU spill (GiB)", "PC RAM (GiB)"],
        task_rows) + "\n\n### Raw speed\n\n" + table(
        ["Config", "Context", "Runs", "Prompt tokens", "Read tok/s", "Write tok/s", "GPU memory (GiB)",
         "GPU spill (GiB)", "PC RAM (GiB)"], speed_rows))
