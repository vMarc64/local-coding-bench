# My local coding model tests

I run coding models on my own PC, and I test them: different models, settings, engines and agents. This repo is where
I keep the results. One machine, my settings, what I measured, including what went wrong.

I judge a setup on whole coding tasks first (time, tokens written, hidden tests passed), and on raw speed second, with
the context already filled, because my real coding sessions get that long.

<!-- RESULTS -->

Last measurement: 2026-12-28 05:13. Every run, with all settings, is in [RESULTS.md](RESULTS.md).

| Setup | Context window | Draft model | mini-bug | pc-swe-openjarvis-465 | tb3-bun-sourcemap-leak | Writes tok/s at 60K | Reads tok/s at 60K |
|---|---|---|---|---|---|---|---|
| Muse Glimmer 1.5 30B (Q4_K) on Citri | 262,144 | DFlash | **3/3**, 22 s | **3/3**, 172 s | **0/5** (27/36 tests), 262 s | 107 | 1,234 |
| Qwen4 35B-A3B (IQ3_XXS) on llama.cpp | 131,072 | MTP, depth 2 | **3/3**, 32 s | **3/3**, 137 s | **0/7** (27/36 tests), 319 s | 96 | 2,008 |
| Muse Glimmer 1.5 30B (Q4_K) on llama.cpp | 262,144 | none | **3/3**, 74 s | **3/3**, 376 s | **0/5** (29/36 tests), 1,218 s | 37 | 604 |

<!-- /RESULTS -->

## My PC

| | |
|---|---|
| GPU | AMD Radeon RX 7900 XT, 20 GB, driver 26.12.1 |
| CPU | Intel Core i5-13600KF |
| Motherboard | ASUS ROG STRIX B660-A GAMING WIFI D4 |
| RAM | 64 GB DDR4-3200 (4 x 16 GB, Corsair CMK32GX4M2E3200C16) |
| Disks | NVMe SSD Crucial P3 1 TB (models) and Samsung 970 EVO 500 GB |
| OS | Windows 11 Pro, build 26300 |
| Server | llama.cpp b13501, Vulkan |
| Agent | pi 1.8.0, no extension besides my guard |

The task containers ran on a second computer, so that they cost the model machine neither CPU nor memory.

## What I tried so far

| Setup | Verdict | What happened |
|---|---|---|
| Muse Glimmer 1.5 30B on Citri, 256K | **Kept** | The fastest way I found to run Muse on this card. [Details](RESULTS.md#citri-the-engine-written-for-muse) |
| Muse on llama.cpp, 256K, no draft | **Kept as the fallback** | Slow but steady: same figures in the afternoon and at night. [Details](RESULTS.md#why-the-context-window-had-to-shrink-on-a-20-gb-card) |
| Muse on llama.cpp, 192K, DFlash draft (`dflash2`) | Dropped | Wrote 60 tok/s in the afternoon, 25 at night: it no longer fit on the card, and I did not find why. [Details](RESULTS.md#why-the-context-window-had-to-shrink-on-a-20-gb-card) |
| Muse on llama.cpp, 256K, DFlash draft | Does not fit | Spills into system memory and writes slower than without a draft. [Details](RESULTS.md#why-the-context-window-had-to-shrink-on-a-20-gb-card) |
| Muse on llama.cpp, 64K and 128K, other drafts and depths | Dropped | 128K fits and writes faster than without a draft, but my longest conversations go past it. A depth of 15 is slower than no draft at all. [Details](RESULTS.md#all-campaigns) |
| Muse on llama.cpp, 256K, n-gram draft (`ngram-mod`) | Dropped | Hardly faster than no draft on the speed test (one run). [Details](RESULTS.md#all-campaigns) |
| Qwen4 35B-A3B on llama.cpp, 128K, MTP draft, depth 2 | **Kept** for Qwen | Stays nearly on the card. [Details](RESULTS.md#qwen4-35b-a3b-mtp-draft-and-context-window-on-a-20-gb-card) |
| Qwen on llama.cpp, 192K and 256K | Dropped | Works, but spills into system memory and writes slower. [Details](RESULTS.md#qwen4-35b-a3b-mtp-draft-and-context-window-on-a-20-gb-card) |
| NemoChonk Nano 95B (Mistral), 3-bit, on Maya | Does not fit | My memory guard stopped it during its first requests: no speed figure. [Details](RESULTS.md#does-not-fit-nano-95b-3-bit-on-a-20-gb-card-with-64-gb-of-ram) |
| Neutrino-2 by Fermion Research, on a Mac | Speed only | Small and usable, but long to read a filled context. It has not run the coding tasks. [Details](RESULTS.md#neutrino-2-on-a-mac-another-machine-not-part-of-this-bench) |

## What I take from it

- All three setups in the first table solve the two easier tasks every time. None solves the hard one.
- Changing the engine did more for Muse than any setting: Citri writes about three times faster than llama.cpp without
  a draft.
- On 20 GB, a draft model and a large window fight for the same memory. A setting that just fits in the afternoon may
  not fit at night.
- I see no clear difference in quality between Muse and Qwen on so few runs.

## What I want to try next

The same tasks with Claude models, then the same models in another agent.

## How I test

Three coding tasks, done by a coding agent ([pi](https://github.com/earendil-works/pi)) and checked by hidden tests,
then raw speed at about 2K, 20K and 60K tokens of context (120K and 180K for some settings). I never compare speed
alone: a model which writes twice as fast can still take longer, or fail.

My prompts are in French, my daily language; they are reproduced as they were sent. In the two Docker tasks, the
agent is told to run code with `docker exec "$BANC_CONTENEUR" ...`.

### mini-bug

Mine, 6 hidden tests. A date bug in a 15-line function: every decent model should pass, it checks the setup. The
agent has file tools only, no shell.

> Dans `echeances.py`, `prochaine_echeance` rend parfois une mauvaise date (en décembre, après le jour d échéance, la date rendue est fausse). Trouve et corrige le bug, avec le plus petit changement possible, et ajoute un test dans `tests/test_echeances.py` qui échoue avant la correction et réussit après. Lance `python -m pytest -q tests`.
> Quand tu as fini, résume en deux lignes.
>
> Travaille exclusivement dans cette copie. Le pilote exécute les tests après tes modifications : indique à la fin les tests que tu proposes et distingue-les de ceux effectivement exécutés. N’ouvre aucun service, navigateur ou compte. Utilise les outils de fichiers du harnais. Termine avec un court compte rendu en français.

### pc-swe-openjarvis-465

A real bug report of [OpenJarvis](https://github.com/open-jarvis/OpenJarvis/issues/297), fixed by its
[PR #465](https://github.com/open-jarvis/OpenJarvis/pull/465). 18 hidden tests (1 fails before the fix). Time limit
1 hour. The prompt is [this header](tasks/pc-swe-openjarvis-465/prompt_header.md), then the body of
[issue #297](https://github.com/open-jarvis/OpenJarvis/issues/297) (in English), then:

> N’ouvre aucun navigateur ou compte. Utilise les outils de fichiers du harnais pour lire et modifier le dépôt, et la seule commande docker exec permise pour lancer le code. Termine avec un court compte rendu en français.

### tb3-bun-sourcemap-leak

From [Terminal-Bench 3](https://github.com/harbor-framework/terminal-bench/tree/9db2eac3a7f03ade643297cde7f5e21cb5a2d659/tasks/bun-sourcemap-leak):
fix the release pipeline of a small Bun/TypeScript app which leaks private sources. 36 hidden checks (17 pass
before any change). Time limit 90 minutes. This is the task which separates configurations, hence at least 5 runs. The prompt
is [this header](tasks/tb3-bun-sourcemap-leak/prompt_header.md), then the upstream
[instruction.md](https://github.com/harbor-framework/terminal-bench/blob/9db2eac3a7f03ade643297cde7f5e21cb5a2d659/tasks/bun-sourcemap-leak/instruction.md)
without its canary comment and its time limit sentence, then the same closing paragraph as above.

### Raw speed

`Speed run N-SIZE.` followed by the beginning of `lodash.js` 4.18.1 (6,000, 73,000 or 236,000 characters; 472,000 or
708,000 for 120K and 180K, where the end of `lodash.js` is followed by `protobuf.js` 7.6.6) and:

> Write a JavaScript function `rollingMedian(values, windowSize)` which returns the median of each window, in O(n log windowSize), then explain its complexity in a few lines. Use only the standard language, not the library above.

At most 1,024 tokens are written. The run number comes first so that no cached prefix is reused.

### How to read the figures

- Every cell is the **median (minimum-maximum)** of the runs.
- **Time** is the whole agent session, tool calls included, not only generation.
- **Tokens written** include thinking.
- **Read / write tok/s** come from the llama.cpp log (tasks) or response (speed test): tokens divided by time over
  all the requests of a run.
- **Max context**: the largest prompt plus answer of a session.
- **GPU spill**: system memory used by the GPU (Windows "shared GPU memory"), model server only. 0.3 to 1 GiB was
  normal in my runs, depending on the model; more means it does not fit on the card.

### Limits

- Three tasks and 3 to 7 runs: enough to see large gaps, not to rank close configurations. One failed run out of 5
  is not a trend.
- `mini-bug` and `pc-swe-openjarvis-465` are easy for current models: they compare time and tokens more than
  quality.
- Public tasks may be part of a model's training data.
- A fixed seed does not make Vulkan runs identical.
- The container images install the latest dependencies allowed by the projects when you build them.
- The GPU memory columns count the model server only, not what the desktop uses on the same card.

## The exact settings I used

The settings of every other run, Citri included, are in [RESULTS.md](RESULTS.md#all-campaigns).

### Muse Glimmer 1.5 30B, Q4_K

File `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` (15.7 GB) from
[meta-models/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF). Entirely on
the GPU, no draft model (at 256K of context, the DFlash draft did not fit on the card in my earlier runs).

```sh
llama-server -m Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf -ngl 99 -fa on --jinja -np 1 --fit off \
  --cache-ram 0 -c 262144 -ctk q8_0 -ctv q8_0 --temp 1.0 --top-p 0.95 --top-k 64 --min-p 0 \
  --reasoning-effort high --reasoning-format deepseek --reasoning-budget 8192 --seed 291219
python bench.py run --label muse-glimmer-30b-q4_k --server-log server.log
```

### Qwen4 35B-A3B, UD-IQ3_XXS, with MTP

Files `UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-0000{1,2}-of-00002.gguf` (28.7 GB) from
[unsloth/Qwen4-35B-A3B-GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), with its MTP head (speculative
decoding, 2 tokens). The per-layer token embeddings stay on the CPU and are read on demand. With the draft, the window
is **128K**: 192K and 256K spill into system memory and write slower (see the note in [RESULTS.md](RESULTS.md)).

```sh
llama-server -m Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf -ngl 999 -fa on --jinja -np 1 --fit off \
  --cache-ram 0 -c 131072 -ctk q8_0 -ctv q8_0 -ot per_layer_token_embd=CPU --load-mode mmap --lazy-mode on \
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --reasoning-effort high --reasoning-format deepseek \
  --reasoning-budget 4096 --seed 291219 --spec-type draft-mtp --spec-draft-n-max 2
python bench.py run --label qwen4-35b-iq3xxs-mtp2-128k --server-log server.log --thinking-format qwen-chat-template
```

`qwen4-35b-iq3xxs-no-mtp-128k` is the same command without the two `--spec` options (speed test only).

## The script

The script is here if you want to reuse it: [USAGE.md](USAGE.md). Read its Safety part first: the agent runs on your
machine behind a command filter, **not a sandbox**.

My code is under the MIT license. Third-party sources, their versions and licenses:
[THIRD_PARTY.md](THIRD_PARTY.md). No third-party task is copied here and no solution is published.
