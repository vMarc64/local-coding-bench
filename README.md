# My local coding model tests

I run coding models on my own PC and I test them: models, settings, engines, agents. One machine, my settings, what I
measured, failures included.

**The same results as a site, with charts and filters: <https://vmarc64.github.io/local-coding-bench/>**

| Page | What is in it |
|---|---|
| [RESULTS.md](RESULTS.md) | The figures: my ranking, then one section per model and engine |
| [HOW_TO_READ.md](HOW_TO_READ.md) | What each figure means and how I compute it |
| [ANALYSIS.md](ANALYSIS.md) | What I conclude from them, with the date |
| [CAMPAIGNS.md](CAMPAIGNS.md) | The details: every session, every run, the exact commands |
| [USAGE.md](USAGE.md) | The script: how to run it, how to add results |

## My PC

| | |
|---|---|
| GPU | AMD Radeon RX 7900 XT, 20 GB, driver 26.12.1 |
| CPU | Intel Core i5-13600KF |
| Motherboard | ASUS ROG STRIX B660-A GAMING WIFI D4 |
| RAM | 64 GB DDR4-3200 (4 x 16 GB, Corsair CMK32GX4M2E3200C16); 32 GB for the tests up to 2026-12-11 |
| Disks | NVMe SSD Crucial P3 1 TB (models), Samsung 970 EVO 500 GB |
| OS | Windows 11 Pro, build 26300 |
| Agent | [pi 1.8.0](https://github.com/earendil-works/pi/releases/tag/v1.8.0), nothing added, except my own filter on its commands |

The programs written by the model run in containers on a second computer: they take nothing from the model's machine.
One test ran on a Mac; it is marked.

## The bench

A full test is three coding tasks, done by the agent and checked by hidden tests, then a speed measurement. My prompts
are in French, my daily language.

| Task | What it is | Hidden tests | Time limit | Runs |
|---|---|---|---|---|
| [mini-bug](https://github.com/vMarc64/local-coding-bench/tree/main/tasks/mini-bug) | Mine: a date bug in a 15-line function. It mostly checks that everything works. | 6 | | 3 |
| [openjarvis](https://github.com/open-jarvis/OpenJarvis/pull/465) (`pc-swe-openjarvis-465`) | A real bug in a public project, from [its report](https://github.com/open-jarvis/OpenJarvis/issues/297) | 18 | 1 h | 3 |
| [tb3](https://github.com/harbor-framework/terminal-bench/tree/9db2eac3a7f03ade643297cde7f5e21cb5a2d659/tasks/bun-sourcemap-leak) (`tb3-bun-sourcemap-leak`) | Terminal-Bench 3: repair the release of a small app which leaks its sources. The hardest one. | 36 | 90 min | 5 or more |

**Speed.** The model receives the beginning of `lodash.js` 4.18.1 (followed by `protobuf.js` 7.6.6 for the large
sizes), then a small coding request. It writes 1,024 tokens at most. Three runs per size, unless stated otherwise. Each
run starts with a different number, so that nothing is reused from the run before.

<details>
<summary>The exact prompts</summary>

**mini-bug**

> Dans `echeances.py`, `prochaine_echeance` rend parfois une mauvaise date (en décembre, après le jour d échéance, la date rendue est fausse). Trouve et corrige le bug, avec le plus petit changement possible, et ajoute un test dans `tests/test_echeances.py` qui échoue avant la correction et réussit après. Lance `python -m pytest -q tests`.
> Quand tu as fini, résume en deux lignes.
>
> Travaille exclusivement dans cette copie. Le pilote exécute les tests après tes modifications : indique à la fin les tests que tu proposes et distingue-les de ceux effectivement exécutés. N’ouvre aucun service, navigateur ou compte. Utilise les outils de fichiers du harnais. Termine avec un court compte rendu en français.

**openjarvis**: [this header](tasks/pc-swe-openjarvis-465/prompt_header.md), the text of
[issue #297](https://github.com/open-jarvis/OpenJarvis/issues/297) (in English), then:

> N’ouvre aucun navigateur ou compte. Utilise les outils de fichiers du harnais pour lire et modifier le dépôt, et la seule commande docker exec permise pour lancer le code. Termine avec un court compte rendu en français.

**tb3**: [this header](tasks/tb3-bun-sourcemap-leak/prompt_header.md), the
[original instructions](https://github.com/harbor-framework/terminal-bench/blob/9db2eac3a7f03ade643297cde7f5e21cb5a2d659/tasks/bun-sourcemap-leak/instruction.md)
without their canary comment and their time limit sentence, then the same last paragraph.

**Speed**: `Speed run N-SIZE.`, the text to read, then:

> Write a JavaScript function `rollingMedian(values, windowSize)` which returns the median of each window, in O(n log windowSize), then explain its complexity in a few lines. Use only the standard language, not the library above.

</details>

## Limits

- Three tasks and 3 to 7 runs: enough to see large gaps, not to rank two close settings.
- The public tasks may have been used to train the models.
- The same seed does not give two identical runs on my card.
- Each model runs with the settings I prefer for it, so the window and the draft are not the same everywhere.
- The containers install the latest versions each project allows on the day they are built.

## The script

It is here if you want to reuse it. Read the safety part of [USAGE.md](USAGE.md) first: the agent runs on your machine
behind a command filter, **not in a sandbox**. My code is under the MIT license; other people's sources are listed in
[THIRD_PARTY.md](THIRD_PARTY.md).
