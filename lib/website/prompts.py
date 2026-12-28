"""What was asked of the models: read from the code which sends it, never copied from somebody else.

prompts.json holds the sentences around it and the English translations. Each translation carries the start of the
sha256 of its original: a prompt which changed loses its translation, and the command says so.
"""
import hashlib
import json

from .. import report, speed
from ..tasks import TASKS
from .markdown import esc

GAP = "\0"


def limit(seconds):
    return f"{seconds // 3600} h" if seconds % 3600 == 0 else f"{seconds // 60} min"


def said(text):
    return f'<div class="said">{esc(text)}</div>'


class Prompts:
    def __init__(self, root, markdown):
        self.root, self.md, self.warnings = root, markdown, []
        words = json.loads((root / "prompts.json").read_text(encoding="utf-8"))
        self.about = words["tasks"]
        self.english = {x["of"]: x["en"] for x in words["translations"]}
        package = json.loads((root / "package.json").read_text(encoding="utf-8"))
        self.versions = {**package.get("dependencies", {}), **package.get("devDependencies", {})}
        self.html = {}  # short name of the task: its prompt
        for task in TASKS.values():
            if task.id in self.about:
                self.html[report.TASKS[task.id][0]] = self._task(task)
            else:
                self.warnings.append(f"prompts.json says nothing about {task.id}: its prompt is not on the site")
        self.html["speed-test"] = self._speed()

    def _piece(self, text, name):
        """(as sent, its translation or None)"""
        text = text.strip()
        english = self.english.get(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16])
        if not english:
            self.warnings.append(f"the prompt has changed, its translation in prompts.json is not shown: {name}")
        return text, english

    def _task(self, task):
        about = self.about[task.id]
        file = "prompt_header.md" if "link" in about else "prompt.md"
        first = self._piece((self.root / "tasks" / task.id / file).read_text(encoding="utf-8"), f"{task.id}/{file}")
        last = self._piece(task.suffix, f"end of the {task.id} prompt")

        def whole(i):
            if "link" not in about:
                return said(f"{first[i]}\n\n{last[i]}")
            text, why = about["link"]
            return f'{said(first[i])}<p class="pgap">Here comes {self.md.inline(text)}. {esc(why)}</p>{said(last[i])}'

        out = f'<div class="prompt" lang="fr">{whole(0)}</div>'
        if first[1] and last[1]:
            out += ('<details class="tr"><summary>English translation</summary><div class="prompt"><p class="note">For the '
                    f"reader. The model received the French text.</p>{whole(1)}</div></details>")
        return out

    def _speed(self):
        before, after = speed.around(GAP, "60K", 1).split(GAP)
        version = self.versions["lodash"]
        return ('<div class="prompt"><p class="pgap">First run at 60K, as an example.</p>' + said(before.strip())
                + '<p class="pgap">Here comes the text to read: the beginning of <a href="https://github.com/lodash/lodash/'
                f'blob/{version}/lodash.js">lodash.js</a> {version}, as long as the size asks.</p>'
                + said(after.strip()) + "</div>")

    def templates(self):
        return "".join(f"<template id=pr-{name}>{text}</template>" for name, text in self.html.items())

    # ---- the page

    @staticmethod
    def _section(name, title, asks, facts, prompt, side):
        facts = "".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in facts)
        side = "".join(f'<h3 class="h">{a}</h3><p>{b}</p>' for a, b in side)
        return (f'<section class="box task" id="{name}"><h2>{title}</h2><p class="asks">{asks}</p><div class="facts">{facts}'
                f'</div><div class="tc"><div><h3 class="h">Prompt, as sent</h3>{prompt}</div><div>{side}</div></div></section>')

    def page(self, tasks, hidden_tests):
        out = ""
        for task in (TASKS[t] for t in tasks if t in TASKS and t in self.about):
            name, about = report.TASKS[task.id][0], self.about[task.id]
            facts = [(hidden_tests[name], "Hidden tests"), (limit(task.time_limit_s), "Time limit"),
                     (task.passes, "Runs in a full test")]
            side = [(title, self.md.inline(about[k])) for k, title in (
                ("check", "How it is checked"), ("changed", "What I changed"), ("source", "Source")) if k in about]
            out += self._section(name, name, esc(about["asks"]), facts, self.html[name], side)
        sizes = list(speed.SIZES.items())
        out += self._section(
            "speed-test", "Speed test",
            "Not a task: a long text to read, then a small coding request. The answer is timed, not checked.",
            [(f"{speed.MAX_TOKENS:,} tokens", "Longest answer"), (3, "Runs per size, unless stated otherwise"),
             (", ".join(speed.SIZES), "Sizes")], self.html["speed-test"],
            [("What changes", "The numbers of the first line change at every run, so that nothing is reused from the run "
              "before."),
             ("Where the text comes from",
              f"The first {sizes[0][1]:,} characters of lodash.js for {sizes[0][0]}, up to {sizes[-1][1]:,} for "
              f'{sizes[-1][0]}. When lodash.js is too short, <a href="https://github.com/protobufjs/protobuf.js">'
              f"protobuf.js</a> {self.versions['protobufjs']} follows. lodash is under the MIT license, protobuf.js under "
              "BSD-3-Clause.")])
        return out + (
            '<section class="box task" id="older-tests"><h2>Older tests</h2><p class="asks">The prompts of my older tests '
            "were not kept with their results: these sessions say “prompt not kept”.</p><p><b>nanobot</b>: a public task, "
            f'from <a href="{report.TASKS["deb-swe-nanobot-4129"][1]}">pull request #4129</a> of nanobot. No longer in my '
            "tests.</p><p><b>private tickets</b>: private coding tickets.</p></section>")
