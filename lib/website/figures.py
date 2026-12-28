"""The figures of the site, taken with the functions which write RESULTS.md: same medians, same choice of session.

Nothing is written by hand here. Why a figure is missing is in gaps.json; why two sessions differ comes from the memory
measured in both, or is not known.
"""
import json
import re
import statistics

from .. import report

SIZES = ("2K", "20K", "60K", "120K", "180K")
LONG = SIZES[2:]  # the sizes of the bars and of the summary
COLOURS = 5  # --c1 to --c5 in style.css; --c0 for the models after them
EFFORTS = ("low", "medium", "high", "xhigh", "max")
AGENTS = {"claude-code": "Claude Code"}
GAP = 1.1  # two sessions of the same setting: under 10% apart, no cause is looked for
median = statistics.median


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def effort(c):
    return c["settings"].get("effort") or "not noted"


def agent(c):
    name = c["harness"].get("name")
    return AGENTS.get(name, name)


def is_older(section):
    """No current figure: the summary says "older tests: 15 - 29"."""
    return (report.headline(section) or "").startswith("older")


def on_mac(section):
    return "Mac" in (section.first.get("machine") or "")


def draft_kind(c):
    return re.sub(r"^built-in ", "", report.draft(c)).split(",")[0]


def task_name(name):
    if name == "private-tickets":
        return "private tickets"
    return report.TASKS[name][0] if name in report.TASKS else name


def gigabytes(text):
    found = re.search(r"(\d+) GB", text or "")
    return int(found[1]) if found else None


def rounded(x, digits=None):
    return None if x is None else round(x, digits)


class Figures:
    def __init__(self, root):
        campaigns = report.load(root / "results")
        self.done = [c for c in campaigns if not c.get("planned")]
        if not self.done:
            raise SystemExit("no results yet")
        self.files = {report.slug(p.stem): p.name for p in (root / "results").glob("*.json")}
        entries = read_json(root / "ranking.json")
        self.ranking = {(x["model"], x["engine"]): x
                        for x in sorted(entries, key=lambda x: x.get("rank") or len(entries) + 1)}
        # My ranking and the page of a model are made with pi: another agent only appears in "What I tested".
        mine = [c for c in campaigns if c.get("older") or c.get("planned") or agent(c) in (None, "pi")]
        self.main, self.lone, self.planned = report.organize(mine, self.ranking)
        self.agents = report.agent_rows(self.main, [c for c in self.done if report.other_agent(c)
                                                   and not report.with_account(c)])
        self.scale = report.scale_rows(self.main, [c for c in self.done if report.with_account(c)])
        self.tasks = report.in_order(r["task"] for c in mine if not c.get("older") and not c.get("planned")
                                     for r in c["tasks"])
        # The home page is about my local models: a session of Claude is not their last measurement.
        self.last = max((c.get("updated") or c["started"])[:16] for c in self.done if not report.with_account(c))
        known = [c["hardware"] for c in self.done if not c.get("machine")
                 and gigabytes(c["hardware"].get("gpu")) and gigabytes(c["hardware"].get("ram"))]
        self.hardware = known[-1]  # my usual PC
        self._read_gaps(read_json(root / "gaps.json"), campaigns)
        self._colours()
        self.timed = [s for s in self.main if self.best(s)]
        self.played = [s for s in self.main if any(self.task_runs(s, t) for t in self.tasks)]

    def _read_gaps(self, entries, campaigns):
        known = {report.key(c) for c in campaigns}
        for x in entries:
            if (x["model"], x["engine"]) not in known if "model" in x else x["engine"] not in {e for _, e in known}:
                raise SystemExit(f"gaps.json: no result for {x.get('model', 'any model')} on {x['engine']}")
        self.reasons = [x for x in entries if "only" not in x]
        self.only = [x for x in entries if "only" in x]

    def _colours(self):
        """One colour per model, in the order in which I first tested it: a new ranking repaints nothing."""
        mine = {report.model(s.first) for s in self.main}
        order = list(dict.fromkeys(report.model(c) for c in self.done if report.model(c) in mine))
        self.colours = {name: i if i <= COLOURS else 0 for i, name in enumerate(order, 1)}

    def colour(self, section):
        return self.colours[report.model(section.first)]

    # ---- speed

    def best(self, section):
        """The session shown in the summary of RESULTS.md: of the kept setting, the one which went furthest."""
        group = section.played()[0] if section.now and section.played() else []
        if not any(c["speed"] for c in group):
            return None
        return max(group, key=lambda c: (max((report.tokens(r["size"]) for r in c["speed"]), default=0),
                                         report.runs(c["speed"]), c["started"]))

    def point(self, c, size):
        """The medians of one session at one size, or None. A figure which was not measured stays None, never 0."""
        rows = [r for r in c["speed"] if r["size"] == size]
        if not rows:
            return None
        write, read, prompt = ([r[k] for r in rows if r.get(k)] for k in ("write_tps", "read_tps", "prompt_tokens"))
        wait = (median(prompt) / median(read) if prompt and read
                else next((r["first_token_s"] for r in rows if r.get("first_token_s")), None))
        return {"write": median(write) if write else None, "read": median(read) if read else None, "wait": wait,
                "runs": report.runs(rows), "low": min(write, default=None), "high": max(write, default=None)}

    def same_setting(self, section, c):
        return [x for x in section.now if x["speed"] and report.config(x) == report.config(c) and effort(x) == effort(c)]

    def gap(self, section, size=None):
        """Why there is no figure: the window, then gaps.json, then what the session says."""
        best = self.best(section)
        c = best or (section.now or section.older)[-1]
        limit = c["settings"].get("context")
        if best and size and limit and report.tokens(size) * 1000 > limit:
            return f"does not fit in its {report.window(limit)} window"
        for x in self.reasons:
            if ((x.get("model"), x["engine"]) == report.key(section.first) and x.get("size") in (None, size)
                    and x.get("setting") in (None, report.setting(c))):
                return x["reason"]
        said = None if best else report.headline(section)
        return f"{said} tok/s" if said and is_older(section) else said or report.not_measured()

    def size_gap(self, section, size):
        """The same for the grid of the speed tests, where the older tests are counted apart."""
        return "no speed test yet" if is_older(section) and not self.best(section) else self.gap(section, size)

    # ---- tasks and memory

    def task_runs(self, section, task):
        return [r for group in section.played()[:1] for c in group for r in c["tasks"] if r["task"] == task]

    def typical_time(self, section):
        times = [r["seconds"] for r in self.task_runs(section, report.TYPICAL)]
        return median(times) if times else None

    def memory(self, section):
        """The most seen with the setting of the summary: on the card, then in the PC."""
        group = section.played()[0] if section.configs else section.now or section.older
        found = [r.get("memory") or {} for c in group for r in c["speed"] + c["tasks"]]
        found += [m for c in group for m in c["memory"]]
        return [report.most(m.get(k) for m in found) for k in ("server_vram_gib", "server_ram_gib")]

    # ---- what the scripts of the pages draw

    def curve(self, section):
        """One line of the Compare page: the session of the summary, and all the sessions of the same setting."""
        best, points = self.best(section), []
        for size in SIZES:
            found = [(c, p) for c in sorted(self.same_setting(section, best), key=lambda c: c["started"])
                     for p in [self.point(c, size)] if p]
            point = {"k": report.tokens(size)}
            if found:
                shown = next((p for c, p in found if c is best), found[-1][1])
                point.update(self._drawn(shown), all=[{"d": report.when(c), **self._drawn(p)} for c, p in found])
            else:
                point["gap"] = self.gap(section, size)
            points.append(point)
        name = f"{report.model(section.first)} on {report.engine(section.first)}{' (Mac)' if on_mac(section) else ''}"
        before = self.timed[:self.timed.index(section)]
        second = any(report.model(s.first) == report.model(section.first) for s in before)
        return {"n": name, "t": report.setting(best), "d": report.when(best), "hi": 1, "c": self.colour(section),
                "dash": int(second), "p": points}

    def every_session(self, section):
        """The lines of the page of a model: each session apart, the one of the summary in colour."""
        best = self.best(section)
        return [{"t": report.setting(c), "d": report.when(c), "hi": int(c is best), "c": self.colour(section),
                 "p": [{"k": report.tokens(z), **self._drawn(p)} for z in SIZES for p in [self.point(c, z)] if p]}
                for c in section.now if c["speed"]]

    @staticmethod
    def _drawn(p):
        return {"n": p["runs"], "write": p["write"], "read": p["read"], "wait": p["wait"]}

    def sessions(self, blob):
        """Every session, newest first. Two sessions with the same `i` have the same setting."""
        pages = {report.key(s.first): s.id for s in self.main}
        pages.update({report.key(s.first): "older-models" for s in self.lone})
        numbers, out, shared = {}, [], {}
        for c in self.done:
            older, who = str(c.get("older") or ""), agent(c) if c["tasks"] else None
            same = (report.key(c), report.config(c), effort(c), older, who if older or who != "pi" else None)
            speed = {}
            for size in sorted({r["size"] for r in c["speed"]}, key=lambda z: (report.tokens(z), z)):
                p = self.point(c, size)
                if p["write"] or p["read"] or p["wait"]:
                    speed[size] = [rounded(p["write"], 1), rounded(p["low"], 1), rounded(p["high"], 1), p["runs"],
                                   rounded(p["read"]), rounded(p["wait"], 1)]
            tasks = {}
            for name in dict.fromkeys(r["task"] for r in c["tasks"]):
                rows = [r for r in c["tasks"] if r["task"] == name and not report.cut(r)]
                if not rows:
                    continue
                times = [r["seconds"] for r in rows if r.get("seconds")]
                tasks[task_name(name)] = [sum(bool(r["success"]) for r in rows), len(rows)] + (
                    [round(median(times), 1), round(min(times), 1), round(max(times), 1)] if times else [])
            out.append({
                "i": numbers.setdefault(same, len(numbers)), "m": report.model(c),
                # "Anthropic API" would read as paid by the token: these runs come from my subscription.
                "e": who if report.with_account(c) else report.engine(c),
                "f": effort(c), "a": who or "", "w": report.window(c["settings"].get("context")), "k": draft_kind(c),
                "d": report.draft(c) + (", read on demand" if report.lazy(c) else ""), "o": older,
                "t": report.when(c), "s": speed, "j": tasks, "v": self._details(c),
                "u": f"{blob}CAMPAIGNS.md#{c['id']}", "id": pages.get(report.key(c), ""),
                "y": {}})
            shared[id(out[-1])] = self._shared(c)
        self._add_causes(out, shared)
        return sorted(out, key=lambda r: r["t"], reverse=True)

    @staticmethod
    def _shared(c):
        """The most memory the server had outside the card, in the PC's shared memory."""
        found = [r.get("memory") or {} for r in c["speed"] + c["tasks"]] + c["memory"]
        return report.most(m.get("server_gpu_shared_gib") for m in found)

    @staticmethod
    def _add_causes(found, shared):
        """`y` of a session: why its result differs from the other sessions of the same setting, test by test.

        Only one cause can be read in my measurements: the slower sessions had more of the server outside the card.
        """
        groups = {}
        for r in found:
            for size, x in r["s"].items():
                if x[0]:
                    groups.setdefault((r["i"], "Writing at " + size), []).append((1 / x[0], shared[id(r)], r))
            for task, x in r["j"].items():
                if len(x) > 2:
                    groups.setdefault((r["i"], "Time for " + task), []).append((x[2], shared[id(r)], r))
        for (_, test), group in groups.items():
            group.sort(key=lambda x: x[0])
            if group[-1][0] / group[0][0] < GAP:
                continue
            memory, text = [m for _, m, _ in group], "Cause not known."
            if None not in memory and memory == sorted(memory) and memory[-1] - memory[0] > report.SPILL:
                text = (f"The slowest session had {memory[-1]:.2f} GiB of the server in the PC's shared memory, outside "
                        f"the card; the fastest, {memory[0]:.2f}. Why it changed is not known.")
            for _, _, r in group:
                r["y"][test] = text

    @staticmethod
    def _details(c):
        x, file = c["settings"], (c["model"].get("files") or [{}])[0]
        limit = str(x.get("reasoning_budget") or "")
        rows = [
            ("Model file", ", ".join(filter(None, (file.get("file") or c["model"].get("quantization"),
                                                   file.get("sha256") and "sha256 " + file["sha256"][:12])))),
            ("Engine", None if report.with_account(c) else  # the line below says it, with its version
             f"{report.engine(c)} {c['engine'].get('version') or 'version not noted'}"),
            ("Agent", f"{agent(c)} {c['harness'].get('version') or ''}".strip() if c["tasks"] and agent(c) else None),
            ("Thinking effort", x.get("effort")),
            ("Window", report.window(x.get("context")) + (f" ({x['context']:,} tokens)" if x.get("context") else "")),
            ("Draft", report.draft(c)), ("Conversation cache", x.get("kv_cache")), ("Placement", x.get("placement")),
            ("Sampling", ", ".join(f"{k} {x[k]}" for k in ("temperature", "top_p", "top_k", "min_p", "seed")
                                   if x.get(k) is not None)),
            ("Thinking limit", f"{int(limit):,} tokens" if limit.isdigit() else None),
            ("Conditions", f"older tests: {c['older']}" if c.get("older") else None), ("Note", c.get("note"))]
        return [[name, text] for name, text in rows if text]

    def grid(self, blob):
        """The data of "What I tested": the sessions, the columns, and what is planned or not possible."""
        sessions = [r for r in self.sessions(blob) if r["s"] or r["j"]]

        def seen(k):
            return list(dict.fromkeys(r[k] for r in sessions if r[k]))

        efforts, windows, agents = seen("f"), seen("w"), seen("a")
        known = [f for f in EFFORTS if f in efforts]
        known += sorted(f for f in efforts if f not in EFFORTS and f != "not noted")
        soon_models = [m for c in self.planned for m in c.get("planned_models") or [report.model(c)]
                       if m not in seen("m")]
        soon_agents = [a for a in dict.fromkeys(agent(c) for c in self.planned) if a and a not in agents]
        main = [list(report.key(s.first)) for s in self.main]
        main += [list(k) for k in dict.fromkeys((r["m"], r["e"]) for r in reversed(sessions) if not r["id"]) if list(k) not in main]
        return {
            "r": sessions, "z": list(SIZES), "f": known + [f for f in efforts if f == "not noted"],
            "a": sorted([*agents, *soon_agents], key=lambda a: (a != "pi", a not in soon_agents, a)),
            "w": sorted(windows, key=lambda w: (not w[:-1].isdigit(), int(w[:-1]) if w[:-1].isdigit() else 0)),
            "gap": {"|".join(report.key(s.first)): {z: self.size_gap(s, z) for z in SIZES} for s in self.main},
            "soon": {"m": soon_models, "e": report.engine(self.planned[0]) if soon_models else "", "a": soon_agents},
            "only": {x["engine"]: [x["only"], x["reason"]] for x in self.only},
            "main": main + [[m, x["engine"]] for x in self.only for m in x.get("asked", [])
                            if [m, x["engine"]] not in main]}
