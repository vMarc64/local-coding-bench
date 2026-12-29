"""RESULTS.md and CAMPAIGNS.md from results/*.json, and my ranking from ranking.json.

One file is one measurement session. Everything is grouped here by model and engine: a file with a new model or engine
makes its own section and its own line in the summary. My sessions are with pi: one with another agent never enters
those sections nor my ranking, it goes to "Same model, other agent". What the figures mean is in HOW_TO_READ.md, what I conclude from
them in ANALYSIS.md: both are written by hand and never touched by this script. The file format is in USAGE.md.
"""
import json
import re
import statistics

SIZES = ("2K", "20K", "60K", "120K", "180K")
TASKS = {
    "mini-bug": ("mini-bug", "https://github.com/vMarc64/local-coding-bench/tree/main/tasks/mini-bug"),
    "pc-swe-openjarvis-465": ("openjarvis", "https://github.com/open-jarvis/OpenJarvis/pull/465"),
    "tb3-bun-sourcemap-leak": ("tb3", "https://github.com/harbor-framework/terminal-bench/tree/"
                               "9db2eac3a7f03ade643297cde7f5e21cb5a2d659/tasks/bun-sourcemap-leak"),
    "deb-swe-nanobot-4129": ("nanobot", "https://github.com/HKUDS/nanobot/pull/4129"),
}
TYPICAL = "pc-swe-openjarvis-465"  # the task of average length: its time is in the summary
SPILL = 0.5  # GiB of shared memory above the lowest seen for this model and engine: marked as spilled


AGENT_NAMES = {"claude-code": "Claude Code"}


def agent_name(c):
    name = c["harness"].get("name")
    return AGENT_NAMES.get(name, name or "pi")


def other_agent(c):
    """A session with another agent than pi (older tests keep their place, their tables name the agent)."""
    return not c.get("older") and not c.get("planned") and agent_name(c) != "pi"


def with_account(c):
    """A Claude model with my sign-in: no model of this PC, never beside pi as "the same model"."""
    return bool(c["harness"].get("settings", {}).get("account"))


def unknown():
    return "unknown"


def not_measured():
    return "not measured"


# ---- small formats

def value(x):
    if x is None or x == "" or x == {} or x == []:
        return unknown()
    if isinstance(x, dict):
        x = ", ".join(f"{k}: {v}" for k, v in x.items())
    return str(x).replace("|", "\\|").replace("\n", " ")


def number(x, digits=0):
    if x is None:
        return unknown()
    return f"{x + 1e-9:,.{digits}f}"


def spread(values, show=number, to="-"):
    values = [v for v in values if v is not None]
    if not values:
        return None
    middle, low, high = (show(f(values)) for f in (statistics.median, min, max))
    return middle if low == high else f"{middle} ({low}{to}{high})"


def speed(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    whole = statistics.median(values) >= 100 or all(isinstance(v, int) for v in values)
    return spread(values, lambda v: number(v, 0 if whole else 1))


def duration(s):
    if s is None:
        return unknown()
    if s < 9.95:
        return f"{number(s, 1)} s"
    if s < 59.5:
        return f"{number(s)} s"
    minutes, seconds = divmod(int(s + 0.5), 60)
    return f"{minutes} min {seconds:02d}"


def durations(values):
    """Median and range."""
    return spread(values, duration, " to ")


def times(n):
    return f"{n} time" + ("s" if n > 1 else "")


def natural(text):
    """Sort key which puts depth 2 before depth 15."""
    return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", text)]


def bits(x):
    """'K q8_0, V q8_0' -> 8 bits."""
    found = re.fullmatch(r"K (\w+), V \1", x or "")
    size = {"q8_0": 8, "q4_0": 4, "f16": 16}.get(found[1]) if found else None
    return f"{size} bits" if size else x


def window(n):
    return unknown() if not n else f"{n // 1024}K" if n % 1024 == 0 else f"{round(n / 1000)}K"


def tokens(size):
    """'60K' -> 60, '<1K' -> 0.5: sizes in reading order."""
    found = re.search(r"\d+", str(size or ""))
    return 0 if not found else int(found[0]) - (0.5 if "<" in size else 0)


def when(c, hour=True):
    day, _, time = c.get("started", "").partition("T")
    if not day:
        return unknown()
    return day if not hour or c.get("time_unknown") or not time else f"{day} {time[:5]}"


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(value(x) if x is not None else not_measured() for x in r) + " |"
                              for r in rows])


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def link(text, url):
    return f"[{text}]({url})" if url else text


def guide(text, anchor):
    """A column title which leads to its explanation."""
    return f"[{text}](HOW_TO_READ.md#{anchor})"


def heading(level, text, anchor):
    return f'<a id="{anchor}"></a>\n\n{"#" * level} {text}'


# ---- reading the data files

def load(folder):
    found = []
    for path in folder.glob("*.json"):
        c = json.loads(path.read_text(encoding="utf-8"))
        c["id"] = slug(path.stem)
        for key in ("speed", "tasks", "conversations", "memory", "checks"):
            c.setdefault(key, [])
        for key in ("model", "engine", "settings", "hardware", "harness"):
            c.setdefault(key, {})
        if with_account(c):  # the model is not on this PC: the memory read during its runs is that of something else
            c["memory"], c["tasks"] = [], [{k: v for k, v in r.items() if k != "memory"} for r in c["tasks"]]
            c["harness"]["settings"].pop("budget_per_run_usd", None)  # my guard, in dollars: the pages show tokens
        found.append(c)
    return sorted(found, key=lambda c: (c.get("started", ""), c["model"].get("quantization") or "",
                                        c["settings"].get("context") or 0, c["label"]))


def model(c):
    name = c["model"].get("title") or c["model"].get("name") or unknown()
    claude = re.fullmatch(r"claude-([a-z]+)-(\d+)-(\d+)", name)
    return f"Claude {claude[1].capitalize()} {claude[2]}.{claude[3]}" if claude else name


def engine(c):
    return c["engine"].get("title") or c["engine"].get("name") or unknown()


def key(c):
    return model(c), engine(c)


def draft(c):
    """The draft setting in a few words, read from the server options when it is not written plainly."""
    raw = c["settings"].get("draft")
    text = raw
    if not text or text == "none":
        return "no draft"
    kind = re.search(r"--spec-type (\S+)", text)
    if not kind:
        return text
    depth = re.search(r"--spec-draft-n-max (\d+)", text)
    name = {"draft-dflash2": "DFlash2", "draft-dflash": "DFlash", "draft-mtp": "MTP"}.get(kind[1], kind[1])
    return name + (f", depth {depth[1]}" if depth else "")


def lazy(c):
    return "--lazy-mode on" in f"{c['engine'].get('command')} {c['settings'].get('draft')}"


def setting(c, quantization=False):
    s = c["settings"]
    if with_account(c):
        return f"effort {value(s.get('effort'))}"
    parts = [c["model"].get("quantization")] if quantization and c["model"].get("quantization") else []
    parts += [window(s.get("context")), draft(c)]
    parts += ["read on demand"] if lazy(c) else []
    return ", ".join(parts)


def config(c):
    s = c["settings"]
    return (c["model"].get("quantization"), s.get("context"), draft(c), lazy(c), s.get("slots", 1))


def runs(rows):
    return sum(r.get("runs", 1) for r in rows)


def memory(row, name):
    return row.get("memory", {}).get(name)


def most(values):
    return max((v for v in values if v is not None), default=None)


class Section:
    """Everything measured with one model on one engine."""

    def __init__(self, campaigns):
        self.now = [c for c in campaigns if not c.get("older")]
        self.older = [c for c in campaigns if c.get("older")]
        self.first = (self.now or self.older)[-1]
        self.id = slug("-".join(key(self.first)))
        shared = [x for c in self.now for x in [memory(r, "server_gpu_shared_gib") for r in c["speed"] + c["tasks"]]
                  + [m.get("server_gpu_shared_gib") for m in c["memory"]] if x is not None]
        self.normal = min(shared, default=None)
        self.kept = set()  # the settings I keep: the last file which says so, or says no longer, decides
        for c in self.now:
            if "kept" in c:
                (self.kept.add if c["kept"] else self.kept.discard)(config(c))
        self.configs = {}
        for c in self.now:
            if c["speed"] or c["tasks"]:
                self.configs.setdefault(config(c), []).append(c)

    def name(self, c, more=""):
        """The setting, in bold when I keep it."""
        text = setting(c) + more
        return f"**{text}**" if config(c) in self.kept else text

    def played(self):
        """Settings which ran the coding tasks, the kept one then most runs first; without any, the one with the most
        sizes."""
        def weight(group):
            return (sum(len(c["tasks"]) for c in group), len({r["size"] for c in group for r in c["speed"]}))
        ranked = sorted(self.configs.values(), key=lambda g: (config(g[0]) in self.kept, *weight(g)), reverse=True)
        return [g for g in ranked if weight(g)[0]] or ranked[:1]

    def spill(self, x):
        if x is None:
            return None
        text = f"{number(x, 2)} GiB"
        return text + " (spilled)" if x > self.normal + SPILL else text


# ---- the tables of a section

def source_line(s):
    seen = {}
    for c in s.now or s.older:
        seen.setdefault((c["model"].get("quantization"), c["model"].get("source")), c)
    models = ", ".join(link(quantization or model(s.first), url) for quantization, url in seen)
    drafts = {c["model"]["draft_source"] for c in s.now if c["model"].get("draft_source")}
    line = f"Model file: {models}"
    if drafts:
        line += " · " + link("draft", sorted(drafts)[0])
    versions = list(dict.fromkeys(c["engine"]["version"].split(",")[0].split(" ")[-1]
                                  for c in s.now or s.older if c["engine"].get("version")))
    line += f" · Engine: {link(engine(s.first), s.first['engine'].get('source'))}"
    line += f" {', '.join(versions)}" if versions else ""
    days = sorted({c["started"][:10] for c in s.now or s.older})
    line += " · " + " to ".join(dict.fromkeys(when({"started": d}) for d in (days[0], days[-1])))
    line += f" · {s.first['machine']}" if s.first.get("machine") else ""
    return line + (" · from my notes" if s.first.get("from_notes") else "")


def settings_table(s):
    """One line per draft; each window leads to its exact command line."""
    rows = {}
    for c in s.now:
        x = c["settings"]
        limit = str(x.get("reasoning_budget") or "-")
        line = (c["model"].get("quantization") or "-", draft(c) + (", read on demand" if lazy(c) else ""),
                bits(x.get("kv_cache")) or "-", x.get("effort") or "-",
                number(int(limit)) if limit.isdigit() else limit)
        slots = x.get("slots", 1)
        name = window(x.get("context")) + (f", {slots} slots" if slots > 1 else "")
        name += {None: "", 0: ", not stored"}.get(x.get("stored"), ", stored")
        address = f"[{name}](CAMPAIGNS.md#{c['id']})"
        address = f"**{address}**" if config(c) in s.kept else address
        rows.setdefault(line, {}).setdefault(name, (x.get("context") or 0, address))
    return table([guide("File", "file"), guide("Draft", "draft"),
                  guide("Conversation cache", "cache"),
                  guide("Thinking effort", "effort"),
                  guide("Thinking limit (tokens)", "effort"),
                  "Window (leads to the command)"],
                 [[*line, " · ".join(x for _, x in sorted(found.values()))]
                  for line, found in sorted(rows.items(), key=lambda x: natural(" ".join(x[0])))]
                 ) if rows else None


def wait(rows):
    """Time to read the whole conversation: tokens / reading speed, or the measured one when tokens are unknown."""
    if any(r.get("prompt_tokens") and r.get("read_tps") for r in rows):
        return duration(statistics.median(r["prompt_tokens"] for r in rows if r.get("prompt_tokens"))
                        / statistics.median(r["read_tps"] for r in rows if r.get("read_tps")))
    return next((duration(r["first_token_s"]) for r in rows if r.get("first_token_s")), None)


def speed_cells(s, c, rows):
    ranges = [x for r in rows for x in r.get("read_range", [])]
    reading = speed([r.get("read_tps") for r in rows])
    if ranges and reading:
        reading += f" ({number(min(ranges))}-{number(max(ranges))})"
    return [when(c), runs(rows), reading, speed([r.get("write_tps") for r in rows]), wait(rows),
            s.spill(most(memory(r, "server_gpu_shared_gib") for r in rows))]


def speed_header():
    return [guide("Tokens already in the conversation", "filled")], [
        "Measured", guide("Runs", "median"),
        guide("Reading (tok/s)", "reading"),
        guide("Writing (tok/s)", "writing"),
        guide("Wait before the first word", "wait"),
        guide("Shared memory", "spill")]


def speed_tables(s):
    out, (left, right) = [], speed_header()
    main = s.played()
    for group in main:
        rows = []
        measured = {r["size"] for c in group for r in c["speed"]}
        for size in sorted(measured | set(SIZES), key=tokens):
            found = [[size, *speed_cells(s, c, [r for r in c["speed"] if r["size"] == size])]
                     for c in group if any(r["size"] == size for r in c["speed"])]
            too_big = tokens(size) * 1000 > (group[0]["settings"].get("context") or 10 ** 9)
            rows += found or [[size, "does not fit in the window" if too_big
                               else None, "", "", "", "", ""]]
        kept = " (the setting I keep)" if config(group[0]) in s.kept else ""
        out.append(f"**Window {setting(group[0])}**{kept}\n\n" + filled(left + right, rows))
    others = {}
    for group in s.configs.values():
        if group not in main:
            others.setdefault(group[0]["settings"].get("context") or 0, []).append(group)
    for size, groups in sorted(others.items()):
        rows = []
        for group in sorted(groups, key=lambda g: natural(setting(g[0]))):
            for x in sorted({r["size"] for c in group for r in c["speed"]}, key=tokens):
                for c in group:
                    mine = [r for r in c["speed"] if r["size"] == x]
                    rows += [[setting(c).split(", ", 1)[1], x, *speed_cells(s, c, mine)]] if mine else []
        out.append(f"**Window {window(size)}, other settings**\n\n" + filled(
            [guide("Draft", "draft"), *left, *right], rows))
    return "\n\n".join(out) or None


def filled(header, rows):
    """A table where "" stays an empty cell."""
    lines = table(header, [["\0" if x == "" else x for x in r] for r in rows])
    return lines.replace("\0", "")


def task_name(name):
    if name == "private-tickets":
        return "private coding tickets"
    return link(*TASKS[name]) if name in TASKS else name


def cut(run):
    """Stopped by the limit I set on a run of Claude, before the end: neither solved nor failed."""
    return not run["success"] and (run.get("flag") or "").startswith("cut by")


def solved(rows):
    return f"{sum(bool(r['success']) for r in rows)}/{len(rows)}"


def tests(rows):
    """Hidden tests passed at each run, with what cut or slowed a run."""
    marks = list(dict.fromkeys(r["mark"] for r in rows if r.get("mark")))
    if any(r.get("total") is None for r in rows):
        return ", ".join(marks) or "-"
    each = ", ".join(str(r["passed"]) + (f" ({r['mark']})" if r.get("mark") else "") for r in rows)
    return f"{each} / {rows[0]['total']}"


def in_order(names):
    order = list(TASKS)
    return sorted(dict.fromkeys(names), key=lambda n: order.index(n) if n in order else len(order))


def task_table(s, columns):
    rows = []
    for group in s.configs.values():
        played = [r for c in group for r in c["tasks"]]
        for name in columns if played else []:
            mine = [r for r in played if r["task"] == name]
            if not mine:
                rows.append([task_name(name), s.name(group[0]), "not run", "", "", "", "", ""])
                continue
            rows.append([
                task_name(name), s.name(group[0]), f"**{solved(mine)}**", tests(mine),
                durations([r["seconds"] for r in mine]), spread([r.get("tokens_out") for r in mine]),
                speed([r.get("write_tps") for r in mine]),
                f"{number(most(r.get('max_context') for r in mine) / 1000)}K"])
    return filled(["Task", "Setting", guide("Solved", "solved"),
                   guide("Tests passed, run by run", "solved"),
                   guide("Time", "median"), guide("Tokens written", "token"),
                   guide("Writing (tok/s)", "writing"),
                   "Longest conversation"], rows) if rows else None


def check_table(s):
    rows = []
    for c in s.now:
        for x in c["checks"]:
            result = str(x["count"]) if "count" in x else f"{x['good']}/{x['total']}"
            rows.append([x["kind"], x.get("size") or "-", s.name(c),
                         result + (" (from my notes)" if x.get("from_notes") else "")])
    rows.sort(key=lambda r: value(r[0]))
    return table([guide("Check", "checks"),
                  guide("Tokens already in the conversation", "filled"),
                  "Setting", "Result"], rows) if rows else None


def gib(x):
    return None if x is None else f"{number(x, 1)} GiB"


def low_high(values):
    low, high = duration(min(values)), duration(max(values))
    return low if low == high else f"{low} to {high}"


def turns_table(s):
    rows = []
    for c in s.now:
        for x in c["conversations"]:
            if x["mode"] != "turns":
                continue
            stored = c["settings"].get("stored")
            again = [v for v in x["back_s"] if v > 10]
            quick = [v for v in x["back_s"] if v <= 10]
            back = low_high(quick) if quick else low_high(again)
            if again:
                back += f"; read again in full {times(len(again))} out of {len(x['back_s'])}"
                back += f" ({low_high(again)})" if quick else ""
            label = s.name(c, "" if stored is None else ", stored in PC memory" if stored else ", not stored")
            rows.append([x["size"], x["conversations"], label, low_high(x["first_s"]), back,
                         gib(memory(x, "server_ram_gib")), x["mixed"]])
    rows.sort(key=lambda r: (tokens(r[0]), r[2], r[1]))
    return table(["Tokens in each conversation", "Conversations",
                  "Setting", guide("Wait, first time", "wait"),
                  guide("Wait, coming back", "turns"),
                  "PC memory of the server",
                  "Mixed-up answers"], rows) if rows else None


def together_table(s):
    rows = []
    for c in s.now:
        for x in c["conversations"]:
            if x["mode"] != "together":
                continue
            if x.get("unsupported"):
                continue
            if x.get("refused"):
                rows.append([x.get("size") or "-", s.name(c), x["refused"], "", "", "", ""])
                continue
            rows.append([x["size"], s.name(c), number(x["alone_tps"], 1), number(x["both_tps"], 1),
                         number(x["while_reading_tps"], 1), duration(x["other_first_s"]),
                         s.spill(memory(x, "server_gpu_shared_gib"))])
    return filled(["Tokens in each conversation", "Setting",
                   guide("Writing alone (tok/s)", "together"),
                   guide("Two at once, total (tok/s)", "together"),
                   guide("While the other reads (tok/s)", "together"),
                   guide("Wait of the other", "wait"),
                   guide("Shared memory", "spill")], rows) if rows else None


def memory_table(s):
    rows = []
    for c in s.now:
        lines = c["memory"] or ([{k: most(memory(r, k) for r in c["speed"] + c["tasks"]) for k in (
            "server_vram_gib", "server_gpu_shared_gib", "server_ram_gib")}] if c["speed"] or c["tasks"] else [])
        rows += [[s.name(c), when(c), gib(x.get("server_vram_gib")), s.spill(x.get("server_gpu_shared_gib")),
                  gib(x.get("server_ram_gib")), x["status"] if x.get("status") else ""]
                 for x in lines if any(v is not None for v in x.values())]
    rows.sort(key=lambda r: (natural(r[0].strip("*")), r[1]))
    return filled(["Setting", "Measured", guide("On the card", "spill"),
                   guide("Shared memory", "spill"),
                   "PC memory of the server", "Remark"],
                  rows) if rows else None


def older_tables(sections):
    """Older tests: other settings, never added to the figures above. Several sections: one more pair of columns."""
    several = len(sections) > 1
    head = ["Model", "Engine"] if several else []
    task_rows, speed_rows = [], []
    for s in sections:
        for group in regroup(s.older):
            c = group[0]
            first = [link(model(c), c["model"].get("source")), link(engine(c), c["engine"].get("source"))]
            first = first if several else []
            version = (c["engine"].get("version") or "").split("-")[0]
            what = setting(c, True) + (f", {version}" if version else "")
            notes = " (from my notes)" if c.get("from_notes") else ""
            played = [r for x in group for r in x["tasks"]]
            for name in in_order(r["task"] for r in played):
                mine = [r for r in played if r["task"] == name]
                agent = f"{c['harness'].get('name')} {c['harness'].get('version')}"
                spent = ", ".join(duration(r["seconds"]) for r in mine if r.get("seconds"))
                task_rows.append([*first, when(c, False), task_name(name), what, agent, f"{solved(mine)}{notes}",
                                  tests(mine), spent or None,
                                  speed([r.get("write_tps") for r in mine]), c["older"]])
            for size in sorted({r["size"] for r in c["speed"]}, key=tokens):
                mine = [r for r in c["speed"] if r["size"] == size]
                place = c["settings"].get("placement")
                kv = c["settings"].get("kv_cache")
                more = "".join(f", {x}" for x in (place, f"{bits(kv)} cache" if kv else None) if x)
                speed_rows.append([*first, when(c, False), what + more, size, runs(mine),
                                   speed([r.get("read_tps") for r in mine]), speed([r.get("write_tps") for r in mine]),
                                   c["older"]])
    out = []
    if task_rows:
        out.append(table([*head, "Date", "Task", "Setting", "Agent",
                          guide("Solved", "solved"), "Tests passed",
                          "Time", guide("Writing (tok/s)", "writing"),
                          guide("What differs", "older")], task_rows))
    if speed_rows:
        out.append(table([*head, "Date", "Setting",
                          guide("Tokens already in the conversation", "filled"),
                          "Runs", guide("Reading (tok/s)", "reading"),
                          guide("Writing (tok/s)", "writing"),
                          guide("What differs", "older")], speed_rows))
    return "\n\n".join(out) or None


def regroup(campaigns):
    """Task files with the same setting, agent and difference are the runs of one line; speed files stay apart."""
    groups = {}
    for c in campaigns:
        same = (config(c), str(c["older"]), str(c["harness"])) if c["tasks"] else c["id"]
        groups.setdefault(same, []).append(c)
    return list(groups.values())


def limits(campaigns, part):
    """What a session says must be read beside the figures of one block, once each."""
    return list(dict.fromkeys(c["limits"][part] for c in campaigns if part in c.get("limits", {})))


def section(s, columns):
    """The blocks which hold figures, figures first; the others are named in one last line."""
    blocks = [
        ("speed", "Speed", speed_tables(s) if s.configs else None),
        ("tasks", "Coding tasks", task_table(s, columns)),
        ("checks", "Accuracy checks", check_table(s)),
        ("turns", "Several conversations in turn", turns_table(s)),
        ("together", "Two conversations at once", together_table(s)),
        ("memory", "Memory", memory_table(s)),
        ("settings", "Settings", settings_table(s)),
        ("older", "Older tests, other settings", older_tables([s]))]
    out = [heading(2, f"{model(s.first)} on {engine(s.first)}", s.id), source_line(s)]
    out += ["\n\n".join([heading(3, name, f"{s.id}-{part}"), *limits(s.now, part), body])
            for part, name, body in blocks if body]
    notes = list(dict.fromkeys(x["unsupported"] for c in s.now for x in c["conversations"] if x.get("unsupported")))
    missing = [name.lower() for part, name, body in blocks[:6] if not body and not (part == "together" and notes)]
    last = ["Not measured: " + ", ".join(missing) + "."] if s.now and missing else []
    last += [f"Two conversations at once: {x}." for x in notes]
    return "\n\n".join(out + ([" ".join(last)] if last else []))


# ---- another agent with the same model

def agent_tables(mine, others, columns):
    """For each model and engine tried with another agent: the same tasks and the same setting, pi beside it."""
    groups = {}
    for c in others:
        if c["tasks"]:
            groups.setdefault((*key(c), agent_name(c)), {}).setdefault(config(c), []).append(c)
    out = []
    for (name, where, agent), configs in sorted(groups.items()):
        rows, imposed = [], {}
        for setup_, group in configs.items():
            base = [c for c in mine if key(c) == (name, where) and config(c) == setup_ and not c.get("older")]
            played = [r for c in group for r in c["tasks"]]
            tasks = [r for c in base for r in c["tasks"]]
            for task in in_order([r["task"] for r in played] + [x for x in columns if x in {r["task"] for r in tasks}]):
                for who, runs_ in (("pi", tasks), (agent, played)):
                    found = [r for r in runs_ if r["task"] == task]
                    head = [task_name(task), setting(group[0], True), who]
                    rows.append([*head, f"**{solved(found)}**", tests(found),
                                 durations([r["seconds"] for r in found]),
                                 spread([r.get("tokens_out") for r in found]),
                                 spread([r.get("first_input_tokens") or None for r in found]),
                                 speed([r.get("write_tps") for r in found])] if found
                                else [*head, "not run", "", "", "", "", ""])
            for c in group:
                what = value(c["harness"].get("settings"))
                imposed.setdefault((value(c["harness"].get("version")), what), None)
        anchor = "agents-" + slug(f"{name} {where} {agent}")
        out += [heading(3, f"{name} on {where}: pi and {agent}", anchor),
                filled(["Task", "Setting", guide("Agent", "agent"), guide("Solved", "solved"),
                        guide("Tests passed, run by run", "solved"), guide("Time", "median"),
                        guide("Tokens written", "token"), guide("First message (tokens)", "first-message"),
                        guide("Writing (tok/s)", "writing")], rows),
                f"What {agent} was set to, or set by itself:",
                table(["Version", "Settings"], [list(x) for x in imposed]),
                *limits([c for group in configs.values() for c in group], "agents")]
    if not out:
        return []
    return [heading(2, "Same model, other agent", "agents"),
            "All the other figures of this page are made with pi. Here another agent does the same tasks with the same "
            "model, server and settings. It is not in my ranking.", *out]


def agent_rows(main, others):
    """[(task, entries)] for the tasks another agent played: for each model and engine, pi then that agent, with the
    same setting. The same shape as scale_rows, for the charts of the site."""
    groups = {}
    for c in others:
        if c["tasks"]:
            groups.setdefault((*key(c), agent_name(c)), []).append(c)
    sections = {key(s.first): s for s in main}
    out = []
    for task in in_order(r["task"] for group in groups.values() for c in group for r in c["tasks"]):
        entries = []
        for (name, where, who), group in sorted(groups.items()):
            s, settings = sections.get((name, where)), {config(c) for c in group}
            if not any(r["task"] == task for c in group for r in c["tasks"]):
                continue
            base = [c for c in (s.now if s else []) if config(c) in settings]
            if not any(r["task"] == task for c in base for r in c["tasks"]):
                continue  # nothing to put beside: the table of RESULTS.md has it
            for agent, sessions in (("pi", base), (who, group)):
                played = [r for c in sessions for r in c["tasks"] if r["task"] == task]
                entries.append({"model": name, "engine": where, "agent": agent, "section": s, "sessions": sessions,
                                "effort": sessions[0]["settings"].get("effort"),
                                "runs": [r for r in played if not cut(r)], "cut": sum(map(cut, played))})
        if entries:
            out.append((task, entries))
    return out


# ---- Claude models, beside mine

def tokens_read(run, part=None):
    """Tokens the model was given: new, from the cache, put in the cache, or all of them. None when not counted."""
    parts = [run.get(k) for k in ("tokens_in", "tokens_cached", "tokens_cache_written")]
    if part is not None:
        return parts[part]
    return None if None in parts[:2] else sum(parts[:2]) + (parts[2] or 0)


def claude_order(name):
    """Haiku, Sonnet, Opus, each from the oldest to the newest."""
    families = ["Haiku", "Sonnet", "Opus"]
    words = name.split()
    return next((families.index(w) for w in words if w in families), len(families)), words[-1]


def scale_rows(main, accounts):
    """[(task, entries)] for the tasks the Claude models played: their runs, then those of my current local models.

    The same rows make the table of RESULTS.md and the charts of the site. An entry without a run on a task stays, not
    measured, unless it has none on any of them. `cut` counts the runs my budget stopped: they say nothing of the model.
    """
    claude_runs = {}
    for c in accounts:
        claude_runs.setdefault((model(c), c["settings"].get("effort")), []).append(c)
    entries = []
    for (who, effort), group in sorted(claude_runs.items(), key=lambda x: (claude_order(x[0][0]), str(x[0][1]))):
        versions = ", ".join(dict.fromkeys(c["harness"].get("version") or "" for c in group))
        entries.append({"model": who, "engine": None, "agent": f"{agent_name(group[0])} {versions}".strip(),
                        "effort": effort, "sessions": group, "section": None})
    for s in main:
        for group in s.played()[:1]:
            entries.append({"model": model(s.first), "engine": engine(s.first), "agent": "pi",
                            "effort": group[0]["settings"].get("effort"), "sessions": group, "section": s})
    names = in_order(r["task"] for c in accounts for r in c["tasks"])
    entries = [e for e in entries if any(r["task"] in names for c in e["sessions"] for r in c["tasks"])]
    out = []
    for task in names:
        found = []
        for e in entries:
            played = [r for c in e["sessions"] for r in c["tasks"] if r["task"] == task]
            found.append({**e, "runs": [r for r in played if not cut(r)], "cut": sum(map(cut, played))})
        out.append((task, found))
    return out


def cut_note(e):
    return f"{e['cut']} run{'s' if e['cut'] > 1 else ''} cut by the budget" if e["cut"] else ""


def account_tables(rows):
    """Task by task: the Claude models, then my current local models."""
    if not rows:
        return []
    body, sessions = [], {}
    for task, entries in rows:
        for e in entries:
            local, runs_ = e["section"] is not None, e["runs"]
            result = ", ".join(x for x in (f"**{solved(runs_)}**" if runs_ else "", cut_note(e)) if x)
            body.append([task_name(task), e["model"], f"{e['engine']}, {e['agent']}" if local else e["agent"],
                         value(e["effort"]), result or "not run", durations([r["seconds"] for r in runs_]),
                         *[spread(x) or not_measured() for x in (
                             [r.get("tokens_out") for r in runs_], [tokens_read(r) for r in runs_],
                             *[[tokens_read(r, part) for r in runs_] for part in range(3)])],
                         speed([r.get("write_tps" if local else "stream_write_tps") for r in runs_])])
            if not local:
                sessions.update((c["id"], f"[{e['model']}](CAMPAIGNS.md#{c['id']})") for c in e["sessions"])
    body = [[not_measured() if x is None else x for x in r] for r in body]
    return [heading(2, "Claude, for scale", "claude"),
            "Claude does the same tasks, with the same time limit and the same check, through Claude Code with my "
            "subscription. My local models go through pi: not the same program, so this gives a scale, not a ranking. "
            "My ranking has local models only. Claude's writing speed is counted from its answers as they arrive, "
            "network included; the local one comes from the server's log: they are not measured alike.",
            filled(["Task", "Model", "Engine, " + guide("agent", "agent"), guide("Effort", "effort"),
                    guide("Solved", "solved"), guide("Time", "median"), guide("Tokens written", "token"),
                    guide("Tokens read, in all", "tokens-read"), "of which new", "from the cache", "put in the cache",
                    guide("Writing (tok/s)", "as-received")], body),
            "Every run, with the tests passed: " + ", ".join(sessions.values()) + "."]


# ---- the summary

def headline(s):
    """Writing speed from 60K up (or the largest size measured), from the session which went furthest."""
    if not s.now:
        old = [r.get("write_tps") for c in s.older for r in c["speed"] + c["tasks"] if r.get("write_tps")]
        if not old:
            return None
        low, high = (number(x, 1 if x < 10 else 0) for x in (min(old), max(old)))
        return "older tests: " + (low if low == high else f"{low} - {high}")
    group = (s.played() or [s.now])[0]
    best = max(group, key=lambda c: (max((tokens(r["size"]) for r in c["speed"]), default=0),
                                     runs(c["speed"]), c["started"]))
    points = {}
    for r in best["speed"]:
        points.setdefault(r["size"], []).append(r.get("write_tps"))
    sizes = sorted((x for x in points if tokens(x) >= 60), key=tokens) or sorted(points, key=tokens)[-1:]
    result = next((c["result"] for c in s.now if c.get("result")), None)
    return " · ".join(f"{x}: {number(statistics.median(points[x]))}" for x in sizes) or result


def cost(s):
    """The most memory seen with the setting shown: on the card, and in the PC."""
    group = s.played()[0] if s.configs else s.now or s.older
    found = [r.get("memory") or {} for c in group for r in c["speed"] + c["tasks"]]
    found += [m for c in group for m in c["memory"]]
    card, server, whole = (most(m.get(k) for m in found) for k in (
        "server_vram_gib", "server_ram_gib", "ram_used_gib"))
    if card is None and server is None:
        return None
    parts = [f"{gib(card)} on the card"] if card is not None else []
    parts.append(f"{gib(server)} of PC memory" if server is not None else "PC memory of the server not measured"
                 + (f" (whole PC: {gib(whole)})" if whole is not None else ""))
    return ", ".join(parts)


def windows(s):
    """The window of the setting shown, in bold when I keep it; every window for older tests."""
    if s.now:
        c = s.played()[0][0] if s.configs else s.first
        text = window(c["settings"].get("context"))
        return f"**{text}**" if config(c) in s.kept else text
    sizes = sorted({c["settings"].get("context") or 0 for c in s.older})
    return " to ".join(dict.fromkeys(window(n) for n in (sizes[0], sizes[-1])))


def tasks_solved(s, columns):
    lines = []
    for name in columns:
        now = [r for g in s.played()[:1] for c in g for r in c["tasks"] if r["task"] == name]
        old = [r for c in s.older for r in c["tasks"] if r["task"] == name]
        if now or old:
            short = TASKS[name][0] if name in TASKS else name
            lines.append(short + (f" **{solved(now)}**" if now else "") + (f" (older: {solved(old)})" if old else ""))
    return "<br>".join(lines) or "not run"


def summary(sections, columns, planned, ranking):
    """My ranking, from ranking.json; what has no rank comes below."""
    ranked, others = [], []
    for s in sections:
        c = s.played()[0][0] if s.configs else s.first
        place = ranking.get(key(c), {})
        machine = f" ({c['machine']})" if c.get("machine") else ""
        times = [r["seconds"] for g in s.played()[:1] for x in g for r in x["tasks"] if r["task"] == TYPICAL]
        row = [link(model(c), c["model"].get("source")) + machine, link(engine(c), c["engine"].get("source")),
               place.get("use", "Not ranked yet"), windows(s), headline(s), tasks_solved(s, columns),
               duration(statistics.median(times)) if times else "not run", cost(s), f"[see](#{s.id})"]
        if place.get("rank"):
            ranked.append([str(place["rank"]), *row])
        else:
            others.append(row)
    others += [[model(c), engine(c), ranking.get(key(c), {}).get("use", "To come"), "-", None, "not run yet",
                "not run yet", None, "-"] for c in planned]
    head = ["Model", "Engine", "I use it for", guide("Window", "window"),
            guide("Writing (tok/s) at 60K, 120K, 180K", "writing"), guide("Tasks solved", "solved"),
            guide(f"Time for {TASKS[TYPICAL][0]}", "median"), guide("What it costs", "cost"), "Results"]
    out = []
    if ranked:
        out += ["Ranked for my own use on this PC, not a general ranking. [Why](ANALYSIS.md#ranking).",
                table(["Rank", *head], ranked)]
    if others:
        out += ["**Not ranked**", table(head, others)]
    return "\n\n".join(out)


def organize(campaigns, ranking):
    """Sections in the order of my ranking, then by date; models with only older tests and no place in it: last."""
    groups = {}
    for c in campaigns:
        if not c.get("planned"):
            groups.setdefault(key(c), []).append(c)
    sections = [Section(g) for g in groups.values()]
    planned = [c for c in campaigns if c.get("planned") and model(c) not in {model(s.first) for s in sections}]
    lost = set(ranking) - set(groups) - {key(c) for c in planned}
    if lost:
        raise SystemExit("ranking.json: no result for " + ", ".join(" on ".join(k) for k in sorted(lost)))
    known = {name for name, _ in ranking} | {model(s.first) for s in sections if s.now}
    order = list(ranking)
    main = [s for s in sections if model(s.first) in known]
    main.sort(key=lambda s: (order.index(key(s.first)) if key(s.first) in ranking else len(order),
                             (s.now or s.older)[0]["started"]))
    lone = sorted((s for s in sections if s not in main), key=lambda s: key(s.first))
    return main, lone, planned


# ---- CAMPAIGNS.md: every file, every run

SETUP = {
    "hardware": [("gpu", "GPU"), ("gpu_driver", "GPU driver"), ("cpu", "CPU"),
                 ("motherboard", "Motherboard"), ("ram", "RAM"), ("disks", "Disks"),
                 ("os", "System")],
    "engine": [("name", "Engine"), ("version", "Engine version"),
               ("command", "Server command line")],
    "model": [("title", "Model"), ("quantization", "Quantization"),
              ("files", "Model files")],
    "settings": [("context", "Window (tokens)"), ("kv_cache", "Conversation cache"),
                 ("placement", "Placement"), ("draft", "Draft"),
                 ("effort", "Thinking effort"),
                 ("reasoning_budget", "Thinking limit (tokens)"),
                 ("temperature", "Temperature"), ("top_p", "Top-p"), ("top_k", "Top-k"),
                 ("min_p", "Min-p"), ("seed", "Seed"),
                 ("max_output_tokens", "Output limit per answer")],
    "harness": [("name", "Agent"), ("version", "Agent version"),
                ("settings", "Agent settings")],
}


def why(run):
    """Why a run failed or stopped; empty when it solved the task."""
    if cut(run):
        return f"{run['flag']}, not counted"
    reasons = [run["mark"]] if run.get("mark") else [run["flag"]] if run.get("flag") else []
    if run.get("exit") == "timeout" and not run.get("mark"):
        reasons.append("time limit")
    if run.get("truncated"):
        reasons.append("answer cut by the output limit")
    if run.get("had_error"):
        reasons.append("agent error: " + run.get("error", unknown()))
    if run.get("broken_tool_calls"):
        reasons.append("tool call written as text")
    if not run["success"] and run.get("total") and run["passed"] < run["total"]:
        reasons.append(f"{run['total'] - run['passed']} hidden tests failed")  # never their names
    return "; ".join(reasons)


def setup(c):
    rows = []
    for part, fields in SETUP.items():
        for name, title in fields:
            x = c[part].get(name)
            if x in (None, "", [], {}) and part != "hardware":
                continue
            if name == "files":
                x = "<br>".join(f"`{f['file']}`, {number(f['size'])} bytes, SHA-256 `{f['sha256']}`" for f in x)
            elif name == "command":
                x = f"`{x}`"
            rows.append([title, value(x)])
    for name, title in (("older", "What differs"), ("note", "Note")):
        if c.get(name):
            rows.append([title, c[name]])
    if c.get("bench"):
        rows.append(["Bench version (commit)", c["bench"].get("commit")])
    rows.append(["Started", when(c)])
    return table(["Setting", "Value"], rows)


def campaign(c):
    out = [setup(c)]
    figures = [("write_tps", "Writing (tok/s)", 1), ("read_tps", "Reading (tok/s)", 0)]
    gpu = [("server_vram_gib", "On the card (GiB)", 1),
           ("server_gpu_shared_gib", "Shared memory (GiB)", 2),
           ("ram_used_gib", "PC memory used (GiB)", 1)]

    def show(x, digits):
        return duration(x) if digits == "time" else number(x, digits)

    def rows_of(entries, first, columns):
        shown = [x for x in columns if any(r.get(x[0]) is not None for r in entries)]
        spent = [x for x in gpu if any(memory(r, x[0]) is not None for r in entries)]
        body = [[*first(r), *[show(r.get(k), d) for k, _, d in shown],
                 *[number(memory(r, k), d) for k, _, d in spent]]
                for r in entries]
        return [title for _, title, _ in shown + spent], body

    if c["tasks"] and all(r.get("seconds") for r in c["tasks"]):
        head, body = rows_of(c["tasks"], lambda r: [r["task"], r["run"], f"{r['passed']}/{r['total']}" if r.get("total")
                                                    else "solved" if r["success"] else "failed",
                                                    why(r) or "-"], [
            ("seconds", "Time", "time"), ("tokens_out", "Tokens written", 0),
            ("reasoning_tokens", "of which thinking", 0),
            ("tokens_in", "Tokens read (new)", 0),
            ("tokens_cached", "Tokens read (cached)", 0), *figures,
            ("write_seconds", "Writing time", "time"), ("read_seconds", "Reading time", "time"),
            ("tool_seconds", "Commands time", "time"),
            ("model_seconds", "Time in the model", "time"), ("first_token_s", "Wait before the first word", "time"),
            ("stream_write_tps", "Writing as received (tok/s)", 1),
            ("first_input_tokens", "First message", 0), ("tokens_cache_written", "Tokens put in cache", 0),
            ("max_context", "Longest conversation", 0),
            ("turns", "Round trips", 0), ("tool_calls", "Tool calls", 0), ("refused_calls", "Calls refused", 0)])
        out.append(table(["Task", "Run", "Tests", "Why it failed or stopped", *head], body))
    if c["speed"]:
        head, body = rows_of(c["speed"], lambda r: [r["size"], r.get("run", f"{r.get('runs', 1)} (median)")], [
            ("prompt_tokens", "Tokens read", 0), ("completion_tokens", "Tokens written", 0),
            ("seconds", "Time", "time"), *figures])
        out.append(table(["Tokens already in the conversation", "Run", *head], body))
    title = f"{when(c)} · {model(c)} · {engine(c)} · {setting(c, True)}"
    title += f" · {agent_name(c)}" if other_agent(c) else ""
    return f'<a id="{c["id"]}"></a>\n\n<details>\n<summary>{title}</summary>\n\n' + "\n\n".join(out) + "\n\n</details>"


# ---- writing the two pages

def pages(campaigns, ranking):
    mine = [c for c in campaigns if not other_agent(c)]
    main, lone, planned = organize(mine, ranking)
    done = [c for c in campaigns if not c.get("planned")]
    columns = in_order(r["task"] for c in mine if not c.get("older") and not c.get("planned") for r in c["tasks"])
    others = [c for c in campaigns if other_agent(c)]
    compared = agent_tables(mine, [c for c in others if not with_account(c)], columns)
    scale = account_tables(scale_rows(main, [c for c in others if with_account(c)]))
    last = max((c.get("updated") or c["started"])[:16] for c in done)
    generated = "Generated by `python bench.py report` from `results/`: do not edit."
    last = "Last measurement: " + when({"started": last}) + ". "
    results = ["# Results", last + generated,
               heading(2, "Summary", "summary"), summary(main, columns, planned, ranking),
               *(["Older models, which I will not run again: [Models tried before](#older-models)."] if lone else []),
               *(["Another agent than pi with the same model: [comparison](#agents)."] if compared else []),
               *(["The same tasks done by Claude models: [for scale](#claude)."] if scale else []),
               *[section(s, columns) for s in main],
               *compared, *scale]
    if lone:
        results += [heading(2, "Models tried before", "older-models"), older_tables(lone)]
    results += [heading(2, "More", "more"),
                "- [How to read these figures](HOW_TO_READ.md)\n- [What I conclude from them](ANALYSIS.md)\n"
                "- [Every session, every run](CAMPAIGNS.md)"]
    details = ["# Every session, every run", last + generated + " Oldest first. Back to the [results](RESULTS.md).",
               *[campaign(c) for c in done]]
    return "\n\n".join(results) + "\n", "\n\n".join(details) + "\n"


def write(root, out=None):
    campaigns = load(root / "results")
    if not any(not c.get("planned") for c in campaigns):
        raise SystemExit("no results yet")
    path = root / "ranking.json"
    entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    ranking = {(x["model"], x["engine"]): x for x in sorted(entries, key=lambda x: x.get("rank") or len(entries) + 1)}
    out = out or root
    for name, text in zip(("RESULTS.md", "CAMPAIGNS.md"), pages(campaigns, ranking)):
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    return len(campaigns)
