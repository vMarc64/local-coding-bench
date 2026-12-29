"""The HTML of each page. The texts come from README.md, HOW_TO_READ.md, ANALYSIS.md and RESULTS.md's own tables."""
import html
import json
import re

from .. import report
from .figures import LONG, SIZES, agent, effort, gigabytes, is_older, median, on_mac
from .markdown import BLOB, REPOSITORY, Markdown, esc
from .prompts import Prompts

NUMBERS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
METRICS = (("write", "Writing"), ("read", "Reading"), ("wait", "First wait"))


def data(x):
    """JSON inside a script element."""
    return json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def script(x, name=""):
    return f'<script type="application/json"{f" id={name}" if name else ""}>{data(x)}</script>'


def term(text, anchor):
    """A word which opens its explanation."""
    return f'<a class="term" href="how-to-read.html#{anchor}">{text}</a>'


def plural(n, word):
    return f"{n} {word}{'s' if n > 1 else ''}"


def choice(name, label, options, checked):
    """A row of buttons where one is chosen; `options` are (id, value, text, more attributes)."""
    return f'<div class="seg" role="radiogroup" aria-label="{label}">' + "".join(
        f'<input type="radio" name="{name}" id="{i}" value="{esc(v)}"{more}{" checked" if v == checked else ""}>'
        f'<label for="{i}">{esc(text)}</label>' for i, v, text, more in options) + "</div>"


def metric_choice():
    return choice("fig", "Figure shown", [(f"fig-{k}", k, text, "") for k, text in METRICS], "write")


def dots(runs):
    marks = "".join(f'<i class="{"ok" if r["success"] else ""}"></i>' for r in runs)
    return f'<span class="dots">{marks}<b>{report.solved(runs)}</b></span>'


def without_script(address, name):
    return f'<noscript><p class="note">This needs JavaScript. The figures are also in <a href="{address}">{name}</a>.</p></noscript>'


def without_title(text):
    return re.sub(r"\A# .+\n", "", text)


class Views:
    def __init__(self, root, figures, texts, results):
        """`texts`: the pages written by hand. `results`: RESULTS.md, for the links to what is only there."""
        self.f = figures
        self.texts = texts
        self.md = Markdown(self._addresses(results))
        self.entries = self._conclusions()
        self.prompts = Prompts(root, self.md)
        self.table = {m[1]: (m[2], m[3]) for m in re.finditer(  # the table of the tasks: what it is, hidden tests
            r"^\| \[([\w-]+)\].*?\| (.+?) \| (\d+) \|", texts["README.md"], re.M)}
        self.grid = figures.grid(BLOB)
        self.how = self.md.file("HOW_TO_READ.md", without_title(texts["HOW_TO_READ.md"]))
        self.definitions = dict(re.findall(r'<section class="entry" id="([^"]+)">(.*?)</section>', self.how, re.S))

    def _addresses(self, results):
        """Where each anchor of RESULTS.md is on the site."""
        pages = {a: f"{BLOB}RESULTS.md#{a}" for a in re.findall(r'<a id="([^"]+)"></a>', results)}
        pages.update({"summary": "index.html", "older-models": "older-models.html", "claude": "compare.html#claude",
                      "agents": "compare.html#agents"})
        for s in self.f.main:
            pages[s.id] = s.id + ".html"
            for a in re.findall(r'<a id="([^"]+)"></a>', report.section(s, self.f.tasks)):
                if a != s.id:
                    pages[a] = f"{s.id}.html#{a[len(s.id) + 1:]}"
        return pages

    def _conclusions(self):
        text, entries = self.texts["ANALYSIS.md"], []
        parts = [(m.start(), m[1]) for m in re.finditer(r"^## (.+)$", text, re.M)]
        for m in re.finditer(r'<a id="([^"]+)"></a>\n\n#+ (.+?) · (\S+)\n(.*?)(?=\n<a id=|\n## |\Z)', text, re.S):
            part = [title for at, title in parts if at <= m.start()][-1:]
            entries.append({"id": m[1], "title": m[2], "day": m[3], "body": m[4], "part": part[0] if part else ""})
        return entries

    # ---- pieces used by several pages

    def name(self, s):
        mac = " (Mac)" if on_mac(s) else ""
        return f"{esc(report.model(s.first))} <span>on {esc(report.engine(s.first))}{mac}</span>"

    def link(self, s, text=None):
        return f'<a href="{s.id}.html">{text or esc(" on ".join(report.key(s.first)))}</a>'

    def efforts(self, s):
        best = self.f.best(s)
        return list(dict.fromkeys(effort(c) for c in ([best] if best else s.now or s.older)))

    def bar(self, s, value, top, label="", tip="", below="", empty=None):
        c = (self.f.best(s) or (s.now or s.older)[-1])["settings"].get("effort")
        tag = f' <span class="tag" data-tip="Thinking effort">{esc(c)}</span>' if c else ""
        who = f'<a class="who" href="{s.id}.html">{self.name(s)}{tag}</a>'
        return self.row(who, self.f.colour(s), value, top, label, tip, below, empty)

    @staticmethod
    def row(who, colour, value, top, label="", tip="", below="", empty=None):
        if value is None:
            return (f'<div class="row"><div class="l">{who}<span class="none">{esc(empty or report.not_measured())}'
                    f'</span></div><span class="bar empty"></span></div>')
        return (f'<div class="row" data-tip="{esc(tip)}"><div class="l">{who}<span class="v">{esc(label)}</span></div>'
                f'<span class="bar"><i style="width:{value / top * 100:.2f}%;background:var(--c{colour})">'
                f"</i></span>{below}</div>")

    def conclusion(self, e):
        return (f'<li><a href="conclusions.html#{e["id"]}"><span>{self.md.inline(e["title"])}</span>'
                f'<small>{e["day"]}</small></a></li>')

    # ---- the ranking

    def _engine_line(self, s, top):
        best, f = self.f.best(s), self.f
        point = f.point(best, "60K") if best else None
        if point and point["write"]:
            speed = (f'<div class="num">{report.number(point["write"])} <small>tok/s</small></div><span class="bar">'
                     f'<i style="width:{point["write"] / top * 100:.1f}%;background:var(--c{f.colour(s)})"></i></span>')
        else:
            speed = f'<span class="none">{esc(f.gap(s, "60K"))}</span>'
        typical = f.typical_time(s)
        time = f'<div class="num">{report.duration(typical)}</div>' if typical else '<span class="none">not run</span>'
        solved = ""
        for task in f.tasks:
            now = f.task_runs(s, task)
            old = [r for c in s.older for r in c["tasks"] if r["task"] == task]
            if now or old:
                solved += f"<span><em>{report.TASKS[task][0]}{'' if now else ', older tests'}</em>{dots(now or old)}</span>"
        solved = f'<div class="pips">{solved}</div>' if solved else '<span class="none">no task run</span>'
        tags = "".join(f'<span class="tag">{esc(e)}</span> ' for e in self.efforts(s))
        window = report.windows(s).replace("*", "")
        return (f'<div class="eng"><a href="{s.id}.html" aria-label="{esc(" on ".join(report.key(s.first)))}">'
                f'{esc(report.engine(s.first))}{" (Mac)" if on_mac(s) else ""}</a>'
                f'<div><span class="lab">Writing at 60K</span>{speed}</div>'
                f'<div class="{"" if typical else "nil"}"><span class="lab">Time for openjarvis</span>{time}</div>'
                f'<div class="t">{solved}</div><div class="ew">{tags}<small>{window}</small></div></div>')

    @staticmethod
    def _rank_line(rank, model, use, engines, count):
        return (f'<li class="rank {"solo" if count == 1 else "duo"}"><span class="n">{rank or ""}</span>'
                f'<div><span class="name">{esc(model)}</span><span class="use">{esc(use)}</span></div>'
                f'<div class="engs">{engines}</div></li>')

    def ranking(self):
        """One line per rank and model, with one row inside per engine."""
        f, groups, ranked, others = self.f, {}, "", ""
        top = max((p["write"] for s in f.timed for p in [f.point(f.best(s), "60K")] if p and p["write"]), default=1)
        for s in f.main:
            rank = f.ranking.get(report.key(s.first), {}).get("rank")
            groups.setdefault((rank, report.model(s.first)) if rank else (None, s.id), []).append(s)
        for (rank, _), group in groups.items():
            first = group[0].first
            use = f.ranking.get(report.key(first), {}).get("use", "Not ranked yet")
            line = self._rank_line(rank, report.model(first), use, "".join(self._engine_line(s, top) for s in group),
                                   len(group))
            if rank:
                ranked += line
            else:
                others += line
        for c in f.planned:
            use = f.ranking.get(report.key(c), {}).get("use", "To come")
            others += self._rank_line(None, report.model(c), use, f'<div class="eng"><span>{esc(report.engine(c))}</span>'
                                      '<span class="none">not run yet</span></div>', 2)
        head = ('<div class="rank rkh"><span></span><span>Model, and what I use it for</span><div class="eng">'
                f'<span>Engine</span><span>{term("Writing", "writing")} with {term("60K tokens", "filled")} in the '
                f'conversation</span><span>{term("Time", "median")} for openjarvis</span><span>'
                f'{term("Tasks solved", "solved")}, one dot per run</span><span>{term("Effort", "effort")} and '
                f'{term("window", "window")}</span></div></div>')
        return (f'<div class="box">{head}<ol class="rk">{ranked}</ol>'
                + (f'<p class="sub2">Not ranked</p><ul class="rk">{others}</ul>' if others else "") + "</div>")

    def home(self):
        f, small = self.f, []
        for s in f.timed:
            curve = f.curve(s)
            short = report.model(s.first).split()[0] + (" (Mac)" if on_mac(s) else " " + report.engine(s.first))
            small.append({**curve, "n": short, "under": int(report.engine(s.first) == "llama.cpp"),
                          "p": [p for p in curve["p"] if p["k"] >= 60]})
        times = [(s, f.typical_time(s), f.task_runs(s, report.TYPICAL)) for s in f.played if f.typical_time(s)]
        longest = max((t for _, t, _ in times), default=1)
        tasks = "".join(self.bar(s, t, longest, report.duration(t),
                                 f"{report.duration(t)}, median\n{report.solved(runs)} runs solved")
                        for s, t, runs in times)
        card = gigabytes(f.hardware.get("gpu"))
        used = "".join(self.bar(s, x, card, report.gib(x), f"{report.gib(x)}\nThe most seen with this setting")
                       for s in f.main if not s.first.get("machine") for x in [f.memory(s)[0]] if x is not None)
        first = list({e["part"]: e for e in reversed(self.entries)}.values())[::-1]
        claude = ' <a href="compare.html#claude">Claude on the same tasks, for scale</a>' if f.scale else ""

        def box(title, address, what, body):
            return f'<div class="box"><h3><a href="{address}">{title}<small>{what}</small></a></h3>{body}</div>'

        hint = without_script("compare.html?view=bars", "the Compare page")
        chart = ('<div class="chart mini"><svg role="img" aria-label="Writing speed at 60K, 120K and 180K; the figures '
                 f'are on the Compare page"></svg>{script(small)}{hint}</div>')
        return (
            '<main class="wrap"><div class="head"><div><h1>My local coding model tests</h1><p>One machine, my settings, '
            f'what I measured, failures included. {esc(f.hardware.get("gpu"))}. Last measurement: '
            f'{f.last.replace("T", " ")}.</p></div></div>{self.ranking()}'
            '<p class="note">Ranked for my own use on this PC, not a general ranking. '
            '<a href="conclusions.html#ranking">Why I rank them this way</a> '
            '<a href="older-models.html">Models tried before</a> <a href="tested.html">Look for another setting</a>'
            f'{claude}</p>'
            f'<div class="three">{box("Writing speed", "compare.html#speed", "tok/s, by size", chart)}'
            f'{box("Time for openjarvis", "compare.html#tasks", "median", tasks)}'
            f'{box("Memory on the card", "compare.html#memory", f"out of {card} GB", used)}</div>'
            f'<div class="box"><h3><a href="conclusions.html">What I conclude<small>all {len(self.entries)}</small></a>'
            f'</h3><ul class="list">{"".join(map(self.conclusion, first))}</ul></div></main>')

    # ---- compare

    def _speed_bars(self):
        f, out = self.f, ""
        points = {(s.id, z): f.point(f.best(s), z) for s in f.timed for z in LONG}
        for size in LONG:
            out += f'<div class="box"><h3>{size} tokens in the conversation</h3>'
            for k, _ in METRICS:
                top = max((p[k] for p in points.values() if p and p[k]), default=1)
                out += f'<div class="m m-{k}">'
                for s in f.timed:
                    p, best = points[s.id, size], f.best(s)
                    if not p or p[k] is None:
                        out += self.bar(s, None, top, empty=f.gap(s, size))
                        continue
                    label = report.duration(p[k]) if k == "wait" else f"{report.number(p[k])} tok/s"
                    rows = [r for r in best["speed"] if r["size"] == size]
                    exact = {"write": lambda: report.speed([r.get("write_tps") for r in rows]) + " tok/s",
                             "read": lambda: report.speed_cells(s, best, rows)[2] + " tok/s",
                             "wait": lambda: report.wait(rows)}[k]()
                    tip = f"{exact}\nWindow {report.setting(best)}\n{plural(p['runs'], 'run')} · {report.when(best)}"
                    out += self.bar(s, p[k], top, label, tip)
                out += "</div>"
            out += "</div>"
        return out

    def _speed(self):
        f = self.f
        curves = [f.curve(s) for s in f.timed]
        legend = "".join(
            f'<span><svg width="26" height="10" aria-hidden="true"><path d="M1 5H25" stroke="var(--c{c["c"]})" '
            f'stroke-width="2"{" stroke-dasharray=" + chr(34) + "6 4" + chr(34) if c["dash"] else ""}/>'
            f'<circle cx="13" cy="5" r="4" fill="var(--c{c["c"]})"/></svg><i>{esc(c["n"])} <small>{esc(c["t"])}</small>'
            "</i></span>" for c in curves)
        holes = " · ".join(
            f"{esc(c['n'])}: " + ", ".join(f"{p['k']}K {esc(p['gap'])}" for p in c["p"] if "gap" in p)
            for c in curves if any("gap" in p for p in c["p"]))
        cards = "".join(
            f'<div class="box chart cmp" data-m="{k}"><h3>{title}<small>{unit}</small></h3><svg role="img" tabindex="0" '
            f'aria-label="{title} by size of the conversation; the bars give the figures at 60K, 120K and 180K"></svg>'
            "</div>" for k, title, unit in (("write", "Writing", "tok/s, higher is better"),
                                            ("read", "Reading", "tok/s, higher is better"),
                                            ("wait", "Wait before the first word", "lower is better")))
        rest = " · ".join(f"{self.link(s)} ({esc(f.gap(s))})" for s in f.main if s not in f.timed)
        view = choice("view", "View", [("v-curves", "curves", "Curves", ""), ("v-bars", "bars", "Bars", "")], "curves")
        return (
            '<section class="sec w" id="speed"><div class="head"><div><h2>Speed</h2><p class="cv">By number of '
            f'{term("tokens already in the conversation", "filled")}. A vertical line shows the lowest and highest '
            'session of the same setting.</p><p class="br"><span class="m m-write">How fast it '
            f'{term("writes", "writing")}, thinking included. Longer is better.</span><span class="m m-read">How fast it '
            f'{term("reads", "reading")} new text. Longer is better.</span><span class="m m-wait">Time to read the whole '
            f'conversation {term("before the first word", "wait")}. Shorter is better.</span></p></div>'
            f'<div class="segs"><div class="br">{metric_choice()}</div>{view}</div></div>'
            f'<div class="cv"><div class="legend">{legend}</div><div class="three">{cards}</div>'
            f'{script(curves, "curves")}{without_script(BLOB + "RESULTS.md", "RESULTS.md")}</div><div class="three br">{self._speed_bars()}</div>'
            + (f'<p class="note cv">No point: {holes}.</p>' if holes else "")
                + "".join(f'<p class="note cv">{esc(x)}</p>'
                          for x in report.limits([c for s in f.main for c in s.now], "compare"))
            + (f'<p class="note">No speed at these sizes: {rest}.</p>' if rest else "") + "</section>")

    def _task_bar(self, s, runs, top):
        middle, marks = median([r["seconds"] for r in runs]), {}
        for r in runs:
            if r.get("mark"):
                marks[r["mark"]] = marks.get(r["mark"], 0) + 1
        note = "".join(f" · {plural(n, 'run')} {m}" if m.startswith("cut") else f" · {m}: {plural(n, 'run')}"
                       for m, n in marks.items())
        low, high = (report.duration(pick(r["seconds"] for r in runs)) for pick in (min, max))
        tip = [f"{report.duration(middle)}, median"]
        tip += [f"Run {r['run']}: {report.duration(r['seconds'])}, {r['passed']}/{r['total']} tests"
                + (f" ({r['mark']})" if r.get("mark") else "") for r in runs]
        return self.bar(s, middle, top, report.duration(middle), "\n".join(tip),
                        f'<div class="sub">{dots(runs)}<span>{low} to {high}{esc(note)}</span></div>')

    def _hidden_tests(self, task, played):
        """How many hidden tests passed, for a task which is not always solved."""
        total = next(runs for _, runs in played if runs)[0]["total"]
        out = (f'<div class="box hid"><h3>{report.TASKS[task][0]}: hidden tests passed, one dot per run</h3>'
               '<div class="hr">')
        for s, runs in played:
            if not runs:
                continue
            seen, marks, passed = {}, "", [r["passed"] for r in runs]
            for n in passed:
                seen[n] = seen.get(n, 0) + 1
                marks += (f'<i style="left:{n / total * 100:.2f}%;top:{9 - (seen[n] - 1) * 5}px;'
                          f'background:var(--c{self.f.colour(s)})"></i>')
            tip = f"{', '.join(map(str, passed))} of {total}\n{' on '.join(report.key(s.first))}"
            out += (f'<div class="row" data-tip="{esc(tip)}"><div class="l"><a class="who" href="{s.id}.html">'
                    f'{self.name(s)}</a><span class="none">{min(passed)} to {max(passed)}</span></div>'
                    f'<div class="strip">{marks}</div></div>')
        return out + f'</div><div class="scale"><span>0</span><span>{total} = solved</span></div></div>'

    def _tasks(self):
        f, boxes, hidden = self.f, "", ""
        for task in f.tasks:
            short = report.TASKS.get(task, (task,))[0]
            played = [(s, f.task_runs(s, task)) for s in f.played]
            top = max(median([r["seconds"] for r in runs]) for _, runs in played if runs)
            boxes += (f'<div class="box"><h3>{esc(short)}</h3><p class="about">{self.md.inline(self.table.get(short, ("",))[0])}</p>'
                      "<div>")
            boxes += "".join(self._task_bar(s, runs, top) if runs else self.bar(s, None, top, empty="not run")
                             for s, runs in played)
            boxes += "".join(
                f'<div class="row soon"><div class="l"><span class="who">{esc(report.model(c))} <span>on '
                f'{esc(report.engine(c))}</span></span><span class="none">to come</span></div>'
                '<span class="bar empty"></span></div>' for c in f.planned) + "</div></div>"
            if any(r["passed"] < r["total"] for _, runs in played for r in runs):
                hidden += self._hidden_tests(task, played)
        rest = " · ".join(self.link(s) + (" (older tests only)" if any(c["tasks"] for c in s.older) else "")
                          for s in f.main if s not in f.played)
        return (
            '<section class="sec" id="tasks"><div class="head"><div><h2>Coding tasks</h2><p>'
            f'{term("Median time", "median")} of a run. A full dot is a run which {term("solved", "solved")} the task, '
            f'an empty dot one which did not.</p></div></div><div class="three">{boxes}</div>{hidden}'
            + (f'<p class="note">Not run on these tasks yet: {rest}.</p>' if rest else "") + "</section>")

    def _memory(self):
        f = self.f
        here = [s for s in f.main if not s.first.get("machine")]
        seen = [s for s in here if any(x is not None for x in f.memory(s))]

        def panel(i, title, room):
            rows = ""
            for s in seen:
                x = f.memory(s)[i]
                whole = re.search(r"whole PC: ([\d.]+ GiB)", report.cost(s) or "") if i else None
                rows += (self.bar(s, x, room, report.gib(x), f"{report.gib(x)}\nThe most seen with this setting")
                         if x is not None else self.bar(
                    s, None, room, empty=f"server alone not measured, whole PC {whole[1]}" if whole else None))
            return f'<div class="box"><h3>{title}, out of {room} GB</h3>{rows}</div>'

        rest = " · ".join(self.link(s) for s in here if s not in seen)
        other = "".join(f' On another machine: {self.link(s, esc(report.model(s.first)))} ({esc(s.first["machine"])}), '
                        f"{esc(report.cost(s) or report.not_measured())}." for s in f.main if s.first.get("machine"))
        return (
            '<section class="sec" id="memory"><div class="head"><div><h2>What it takes in memory</h2><p>'
            f'{term("The most the server took", "cost")}, with the setting shown above. A full line is all my PC has.'
            f'</p></div></div><div class="two">{panel(0, "On the card", gigabytes(f.hardware.get("gpu")))}'
            f'{panel(1, "In the PC", gigabytes(f.hardware.get("ram")))}</div>'
            f'<p class="note">{f"Not measured: {rest}." if rest else ""}{other}</p></section>')

    def _scale_row(self, e, values, top, show, below="", empty=None):
        """One line of "Claude, for scale" or "pi and Claude Code": the median, then the range. Claude, and another
        agent than pi, have no colour of their own."""
        if e.get("paired") and e["section"]:
            who = f'<a class="who" href="{e["section"].id}.html">{self.name(e["section"])} <span>with {esc(e["agent"])}</span>'
            colour = self.f.colour(e["section"]) if e["agent"] == "pi" else 0
        elif e["section"]:
            who, colour = f'<a class="who" href="{e["section"].id}.html">{self.name(e["section"])}', self.f.colour(e["section"])
        else:
            who = (f'<a class="who" href="tested.html?model={report.slug(e["model"])}">{esc(e["model"])} '
                   "<span>in Claude Code</span>")
            colour = 0
        who += (f' <span class="tag" data-tip="Thinking effort">{esc(e["effort"])}</span>' if e["effort"] else "") + "</a>"
        if not values:
            return self.row(who, colour, None, top, empty=empty)
        middle, low, high = median(values), show(min(values)), show(max(values))
        span = f"{low} to {high}" if low != high else ""  # one run: no range
        return self.row(who, colour, middle, top, show(middle), "\n".join(x for x in (f"{show(middle)}, median", span, f"with {e['agent']}") if x),
                        f'<div class="sub">{below}<span>{span}</span></div>' if below or span else "")

    def _apart(self, rows):
        """Task by task, time and tokens: the boxes of "Claude, for scale" and of "pi and Claude Code"."""
        out = ""
        if not rows:
            return ""

        def result(e):
            note = report.cut_note(e)
            return dots(e["runs"]) + (f"<span>{note}</span>" if note else "")

        columns = (
            ("Time", "median", report.duration, lambda r: r["seconds"], result),
            ("Tokens written", "median", report.number, lambda r: r.get("tokens_out"), None),
            ("Tokens read", "in all, median", report.number, report.tokens_read, None))
        for task, entries in rows:
            boxes = ""
            for title, what, show, value, below in columns:
                lines = [(e, [x for x in map(value, e["runs"]) if x is not None]) for e in entries]
                top = max((median(v) for _, v in lines if v), default=1)
                boxes += f'<div class="box"><h3>{title}<small>{what}</small></h3>' + "".join(
                    self._scale_row(e, v, top, show, below(e) if below else "", report.cut_note(e) if below else None)
                    for e, v in lines) + "</div>"
            # All open: without JavaScript nothing is hidden. On a narrow screen site.js keeps the first one only.
            out += (f'<details class="fold task" open><summary><h3>{esc(report.TASKS.get(task, (task,))[0])}</h3></summary>'
                    f'<div class="three scale3">{boxes}</div></details>')
        return out

    def _claude(self):
        """Apart from my models and never in my ranking: another program, on another machine."""
        out = self._apart(self.f.scale)
        if not out:
            return ""
        return (
            '<section class="sec" id="claude"><div class="head"><div><h2>Claude, for scale</h2><p>Claude Code for them, '
            'pi for my local models: not the same program, so this is not a ranking.</p></div></div>'
            f'<div>{out}</div><p class="note">A {term("token", "token")} is not the same size from one model to another. '
            f'{term("Tokens read", "tokens-read")} count the whole conversation again at each round trip, cache included. '
            f'<a href="{BLOB}RESULTS.md#claude">The same figures as text, with the part of the cache</a></p></section>')

    def _agents(self):
        """The same model with another program than pi: apart too."""
        out = self._apart([(task, [{**e, "paired": True} for e in entries]) for task, entries in self.f.agents])
        if not out:
            return ""
        # How many runs each agent had, counted from the results: the sentence stays true when they change.
        said = []
        for who in sorted({e["agent"] for _, entries in self.f.agents for e in entries}, key=lambda a: a == "pi"):
            counts = sorted({len(e["runs"]) for _, entries in self.f.agents for e in entries if e["agent"] == who})
            low, high = (NUMBERS[n] if n < len(NUMBERS) else str(n) for n in (counts[0], counts[-1]))
            number = low if low == high else f"{low} to {high}"
            said.append(f"{number} {'' if said else 'run ' if counts == [1] else 'runs '}with {who}")
        said = ", ".join(said)
        caveats = report.limits([c for _, entries in self.f.agents for e in entries for c in e["sessions"]], "agents")
        return (
            '<section class="sec" id="agents"><div class="head"><div><h2>pi and Claude Code</h2><p>Same model, '
            f'server and settings. {said[0].upper()}{said[1:]}: a first look, not a ranking.</p></div></div>'
            f'<div>{out}</div>' + "".join(f'<p class="note">{esc(x)}</p>' for x in caveats) + '<p class="note">'
            f'<a href="{BLOB}RESULTS.md#agents">The same figures as text, with the tests passed</a></p></section>')

    def compare(self):
        return (f'<main class="wrap"><h1>Compare</h1>{self._speed()}{self._tasks()}{self._memory()}{self._agents()}{self._claude()}'
                "</main>")

    # ---- what I tested

    def _filters(self):
        g, soon = self.grid, self.grid["soon"]
        # Every row of the grid can be chosen, tested or not: in the order of the grid, then the older tests.
        models, engines = (list(dict.fromkeys([row[i] for row in g["main"]] + [r[k] for r in g["r"]]))
                           for i, k in enumerate("me"))
        drafts = sorted({r["k"] for r in g["r"]}, key=lambda k: (k != "no draft", k))
        later = [e for e in [soon["e"]] if e and e not in engines]
        lists = (("m", "Model", models + soon["m"], soon["m"]), ("e", "Engine", engines + later, later),
                 ("a", "Agent", g["a"], soon["a"]), ("z", "Conversation", g["z"], []), ("w", "Window", g["w"], []),
                 ("k", "Draft", drafts, []))
        return "".join(
            f'<label class="pill" for="f-{k}"><span>{label}</span><select id="f-{k}" data-k="{k}">'
            '<option value="">All</option>' + "".join(
                f'<option value="{esc(v)}">{esc(v)}{" (to come)" if v in later else ""}</option>' for v in values)
            + "</select></label>" for k, label, values, later in lists)

    def tested(self):
        g = self.grid
        efforts = choice("f", "Thinking effort", [(f"f-f-{i}", v, v or "All", "") for i, v in enumerate(["", *g["f"]])], "")
        columns = choice("by", "Columns", [(f"by-{k}", k, text, f' data-n="{text}"') for k, text in (
            ("f", "Effort"), ("a", "Agent"), ("w", "Window"))], "f")
        views = choice("tv", "View", [("tv-tasks", "tasks", "Coding tasks", ""),
                                      ("tv-speed", "speed", "Speed tests", "")], "tasks")
        total = len(self.f.done)
        short = sum(bool(r["s"]) and not any(z in r["s"] for z in SIZES) for r in g["r"])
        return (
            '<main class="wrap" id="tested" data-view="tasks"><div class="head"><div><h1>What I tested, and what I did '
            'not</h1><p class="vt">Coding tasks done by an agent, checked by hidden tests.</p><p class="vs">Text sent '
            f'straight to the model, no agent, no task.</p></div>{views}</div>'
            f'{without_script(BLOB + "RESULTS.md", "RESULTS.md")}'
            f'<div class="filters"><fieldset class="eff vt" aria-label="Thinking effort">'
            f'{term("Thinking effort", "effort")}{efforts}</fieldset>{self._filters()}'
            '<button type="button" class="btn quiet" id="clear" hidden>Clear</button></div>'
            '<div class="box ans" role="status"><i class="pt"></i><div><b></b><span></span></div></div>'
            '<div class="box"><div class="head" style="margin-bottom:12px"><h2>By model</h2><div class="eff by vt">'
            f'<span>Columns</span>{columns}</div><span class="g vs">Columns: '
            f'{term("tokens already in the conversation", "filled")}</span></div><div class="gw"><div class="grid"></div>'
            f'</div><p class="note vs" id="short" style="margin-top:10px">{short} older sessions only used very short '
            "texts (under 2K): they are in the list below.</p></div>"
            '<div class="box again" hidden><div class="head"><div><h2>Same test, played again</h2><p>Same setting, same '
            "test, several sessions. Widest gap first. From 10% apart, I give a cause only when my measurements show it.</p></div></div>"
            '<div class="ag"></div><button type="button" class="btn agm" hidden></button></div>'
            '<div class="box tb"><div class="head"><h2>Sessions <small id="sn"></small></h2><label class="pill" '
            'for="sort"><span>Sort</span><select id="sort"><option value="new">Newest first</option><option value="old">'
            'Oldest first</option></select></label></div><div class="sl"></div><button type="button" class="btn" '
            'id="more" style="margin-top:12px" hidden></button></div>'
            f'<p class="note">{total - len(g["r"])} other sessions, on each model\'s page: accuracy checks, memory, '
            f'several conversations. Raw data, for a program or an agent: <a href="{REPOSITORY}/tree/main/results">'
            f'results/*.json</a>, one file per session, {total} sessions. The same figures as text: '
            f'<a href="{BLOB}RESULTS.md">RESULTS.md</a> and <a href="{BLOB}CAMPAIGNS.md">CAMPAIGNS.md</a>.</p>'
            f'{script(g, "lines")}{self.prompts.templates()}</main>')

    # ---- one page per model and engine

    def _models(self, current):
        def line(address, chosen, text):
            return f'<a href="{address}"{" aria-current=page" if chosen else ""}>{text}</a>'

        label = next((", ".join(report.key(s.first)) for s in self.f.main if s.id == current), "Models tried before")
        links = "".join(line(f"{s.id}.html", s.id == current, f"{esc(report.model(s.first))}<span>"
                             f"{esc(report.engine(s.first))}</span>") for s in self.f.main)
        if self.f.lone:
            links += line("older-models.html", current == "older-models", "Models tried before")
        return (f'<aside class="side"><details open><summary>{esc(label)}</summary><nav aria-label="Models">{links}</nav>'
                "</details></aside>")

    def _facts(self, s):
        f, best, facts = self.f, self.f.best(s), []
        if best:
            for size in LONG:
                p = f.point(best, size)
                facts.append((f"{report.number(p['write'])} tok/s" if p and p["write"] else f.gap(s, size),
                              f"Writing at {size}"))
        else:
            facts.append((f.gap(s), "Writing"))
        if f.typical_time(s):
            facts.append((report.duration(f.typical_time(s)), "Time for openjarvis"))
        facts += [(", ".join(self.efforts(s)), "Thinking effort"), (report.windows(s).replace("*", ""), "Window"),
                  (report.cost(s) or report.not_measured(), "What it costs")]
        return '<div class="facts">' + "".join(
            f'<div><b class="{"txt" if len(a) > 14 else ""}">{esc(a)}</b><span>{esc(b)}</span></div>'
            for a, b in facts) + "</div>"

    def _speed_chart(self, s):
        best = self.f.best(s)
        if not best:
            return ""
        lines = self.f.every_session(s)
        kept = " (the setting I keep)" if report.config(best) in s.kept else ""
        others = ('<span><i style="background:var(--line2)"></i>my other settings and sessions</span>'
                  if len(lines) > 1 else "")
        return (f'<div class="box chart"><div class="head"><h2>Speed</h2>{metric_choice()}</div><div class="key"><span>'
                f'<i style="background:var(--c{self.f.colour(s)})"></i>{esc(report.setting(best))}{kept}</span>{others}'
                '</div><svg role="img" aria-label="Speed by size of the conversation; every figure is in the tables '
                f'below"></svg>{script(lines)}</div>')

    def _sources(self, s):
        sessions = s.now + s.older
        rows = [f"| {report.when(c)} | {report.setting(c, True)} | [runs and command](CAMPAIGNS.md#{c['id']}) | "
                f"[{self.f.files[c['id']]}](results/{self.f.files[c['id']]}) |" for c in sessions]
        return (f'<details class="fold" id="sources"><summary>Sources: {plural(len(sessions), "session")}</summary><div>'
                + self.md.table(["| Date | Setting | Every run | Raw data |", "|-|-|-|-|", *rows]) + "</div></details>")

    def model(self, s):
        """The tables are those of RESULTS.md, folded."""
        place, md = self.f.ranking.get(report.key(s.first), {}), self.md
        intro, *blocks = re.split(r'<a id="([^"]+)"></a>\n\n### (.+)\n', report.section(s, self.f.tasks))
        source = next(x for x in intro.split("\n\n") if x.startswith("Model file"))
        missing = next((x for x in intro.split("\n\n") if x.startswith("Not measured")), "")
        folds, opened = "", "tasks" if s.now else "older"
        for i in range(0, len(blocks), 3):
            anchor, title, body = blocks[i][len(s.id) + 1:], blocks[i + 1], blocks[i + 2].strip()
            end = re.search(r"\n\n((?:Not measured|Two conversations at once): .+)$", body) if i + 3 == len(blocks) else None
            if end:
                missing, body = end[1], body[:end.start()]
            folds += (f'<details class="fold" id="{anchor}"{" open" if anchor == opened else ""}><summary>{title}'
                      f"</summary><div>{md.convert(body)}</div></details>")
        about = [e for e in self.entries if re.search(
            rf"RESULTS\.md#{re.escape(s.id)}-(speed|tasks|checks|turns|together|memory|settings|older)\)", e["body"])]
        chart = self._speed_chart(s)
        side = ('<div class="box"><h2>What I conclude</h2><ul class="list" style="margin-top:8px">'
                f'{"".join(map(self.conclusion, about))}</ul></div>') if about else ""
        rank = f"Rank {place['rank']}. " if place.get("rank") else ""
        mine = [r for r in self.grid["r"] if r["id"] == s.id]
        return (
            f'<div class="app">{self._models(s.id)}<main class="wrap"><div><h1>{esc(" on ".join(report.key(s.first)))}'
            f'</h1><p style="color:var(--ink2);margin-top:4px">{rank}{esc(place.get("use", "Not ranked yet"))}</p></div>'
            f'<div class="box">{self._facts(s)}<p class="note" style="margin-top:14px">{md.inline(source)}</p></div>'
            + (f'<div class="split">{chart}{side}</div>' if chart or side else "")
            + '<div class="box again" hidden><h2>Same test, played again</h2><p class="g">From 10% apart, I give a cause only '
              'when my measurements show it.</p><div class="ag"></div><button type="button" class="btn agm" hidden></button>'
              f'{script(mine)}</div><div class="box"><h2 style="margin-bottom:6px">All the figures</h2>{folds}'
              f'{self._sources(s)}{f"<p class=note>{esc(missing)}</p>" if missing else ""}</div></main></div>')

    def older(self):
        return (f'<div class="app">{self._models("older-models")}<main class="wrap doc"><h1>Models tried before</h1>'
                f"{self.md.convert(report.older_tables(self.f.lone))}</main></div>")

    # ---- the pages of text

    @staticmethod
    def text_page(title, body, lead=""):
        """A long page with its contents on the left: every title has an id, so every line there is a link."""
        ids, links = set(re.findall(r'\bid="([^"]+)"', body)), []
        grouped = '<section class="entry"' in body

        def heading(m):
            section, anchor, level, text = m.groups()
            plain = re.sub(r" <small>.*?</small>|<[^>]+>", "", text)
            if not anchor and level == "4":
                return m[0]
            own = anchor or report.slug(html.unescape(plain))
            while not anchor and own in ids:
                own += "-more"
            ids.add(own)
            links.append(f'<a href="#{own}"{" class=grp" if grouped and not anchor else ""}>{plain}</a>')
            return m[0] if anchor else f'<h{level} id="{own}">{text}</h{level}>'

        body = re.sub(r'(<section class="(?:entry|box task)" id="([^"]+)">\s*)?<h([1-4])>(.*?)</h\3>', heading, body)
        return (f'<div class="app"><aside class="side docside"><details open><summary>On this page</summary><nav '
                f'aria-label="On this page">{"".join(links)}</nav></details></aside>'
                f'<main class="wrap doc"><h1>{title}</h1>{lead}{body}</main></div>')

    def conclusions(self):
        return self.text_page("What I conclude", self.md.file("ANALYSIS.md", without_title(self.texts["ANALYSIS.md"])))

    def how_to_read(self):
        return self.text_page("How to read the figures", self.how)

    def tasks(self):
        return self.text_page(
            "Tasks and prompts", self.prompts.page(self.f.tasks, {k: v[1] for k, v in self.table.items()}),
            '<p class="lead">What I ask the models, word for word. My prompts are in French, my daily language.</p>')

    def about(self):
        text = self.texts["README.md"]
        text = re.sub(r"<details>\n<summary>The exact prompts</summary>.*?</details>", "PROMPTS", text, flags=re.S)
        body = self.md.file("README.md", text[text.index("## My PC"):])
        body = body.replace("<p>PROMPTS</p>", '<p>The exact prompts are on the page <a href="tasks.html">Tasks</a>.</p>')
        for name in self.prompts.html:
            body = re.sub(rf'<td><a href="[^"]+">{name}</a>', f'<td><a href="tasks.html#{name}">{name}</a>', body)
        return self.text_page("My PC and my tests", body)
