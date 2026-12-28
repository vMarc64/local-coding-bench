# local-coding-bench

How fast is your local model at coding, and how often does it actually get the job done? This bench answers with
the same requests for every configuration, against any server that speaks the OpenAI chat completions API
(llama.cpp, vLLM, LM Studio, Ollama...).

It measures:

- **three coding tasks**, done by a coding agent ([pi](https://github.com/earendil-works/pi)) and checked by hidden
  tests: total time, tokens written (thinking included), tests passed, largest context used, GPU and PC memory;
- **raw speed**: one code request at about 2K, 20K and 60K tokens of context (120K and 180K with
  `--speed-sizes 60K,120K,180K`), read and write tokens per second,
  GPU memory and spill into system memory.

Never compare speed alone: a model which writes twice as fast can still take longer, or fail.

## Results

<!-- RESULTS -->

Last measurement: 2026-12-28 05:13. Every run, with all settings, is in [RESULTS.md](RESULTS.md).

| Setup | Context window | Draft model | mini-bug | pc-swe-openjarvis-465 | tb3-bun-sourcemap-leak | Writes tok/s at 60K | Reads tok/s at 60K |
|---|---|---|---|---|---|---|---|
| Muse Glimmer 1.5 30B (Q4_K) on Citri | 262,144 | DFlash | **3/3**, 22 s | **3/3**, 172 s | **0/5** (27/36 tests), 262 s | 107 | 1,234 |
| Qwen4 35B-A3B (IQ3_XXS) on llama.cpp | 131,072 | MTP, depth 2 | **3/3**, 32 s | **3/3**, 137 s | **0/7** (27/36 tests), 319 s | 96 | 2,008 |
| Muse Glimmer 1.5 30B (Q4_K) on llama.cpp | 262,144 | none | **3/3**, 74 s | **3/3**, 376 s | **0/5** (29/36 tests), 1,218 s | 37 | 604 |

<!-- /RESULTS -->

## Run it on your machine

Needs: Git (with Git Bash on Windows), Node 22.19 or later, Python 3.12, Docker (local, or remote with
`DOCKER_HOST`), and a model server.

```sh
npm ci
python bench.py check      # builds the containers; each untouched project must fail its hidden tests
python bench.py run --label my-gpu-my-model --base-url http://127.0.0.1:8080/v1 --server-log server.log
python bench.py report      # writes RESULTS.md and the summary above
```

One `run` command plays everything for one configuration: the speed test 3 times per size, `mini-bug` and
`pc-swe-openjarvis-465` 3 times, `tb3-bun-sourcemap-leak` 5 times. Expect from one to several hours. Interrupted
runs resume where they stopped. Each campaign gets its own file, `results/<date>_<label>.json`: a finished one is never
overwritten, so `RESULTS.md` keeps the history.

Useful options:

| Option | Use |
|---|---|
| `--thinking-format qwen-chat-template` | switch thinking on for Qwen models |
| `--server-log FILE` | llama.cpp log (`llama-server ... 2> server.log`): read and write speeds during the tasks |
| `--server-pid N` | record the server's own memory; the GPU memory columns need it (Windows only, `unknown` otherwise) |
| `--meta FILE.json` | what the bench cannot find alone (see below) |
| `--only speed` | or `tasks`, or task names |
| `--context N`, `--model NAME`, `--api-key KEY` | when the server cannot be asked |

The bench sends no sampling settings: they, and the thinking effort, are part of **your** configuration.

The bench records what it can find (system, CPU, GPU and driver on Windows, engine version, sampling defaults and
model file checksums on llama.cpp, agent version). Give the rest with `--meta`; what is missing is written
`unknown`, never guessed. No machine name or path, please.

```json
{"hardware": {"gpu": "...", "gpu_driver": "...", "motherboard": "...", "ram": "...", "disks": "..."},
 "engine": {"command": "llama-server -m model.gguf ..."},
 "model": {"quantization": "..."},
 "settings": {"kv_cache": "...", "placement": "...", "draft": "...", "effort": "...", "reasoning_budget": 0}}
```

### Safety

The programs written by the model only run inside containers **without network**, limited in memory and CPU, with
nothing mounted from your disk and no environment variable of your machine.

The agent program itself runs on your machine, with your rights. A guard (`agent/guard.ts`, tested by `npm test`)
refuses file paths outside the trial folder and every shell command other than `docker exec` into the trial's
container. **It is a command filter, not a sandbox**: a way around it may remain. Run the bench on a machine or a
virtual machine where nothing private can be read, above all when the model server is not yours.

The guard was tightened after the published runs: the earlier version let some commands read files outside the trial
folder. We checked the commands of the 41 published task runs: none did, and all 686 shell commands which ran then are
still accepted.

## Our configurations

### Hardware

| | |
|---|---|
| GPU | AMD Radeon RX 7900 XT, 20 GB, driver 26.12.1 |
| CPU | Intel Core i5-13600KF |
| Motherboard | ASUS ROG STRIX B660-A GAMING WIFI D4 |
| RAM | 64 GB DDR4-3200 (4 x 16 GB, Corsair CMK32GX4M2E3200C16) |
| Disks | NVMe SSD Crucial P3 1 TB (models) and Samsung 970 EVO 500 GB |
| OS | Windows 11 Pro, build 26300 |
| Server | llama.cpp b13501, Vulkan |
| Agent | pi 1.8.0, no extension besides the bench's guard |

The task containers ran on a second computer, so that they cost the model machine neither CPU nor memory.

### Muse Glimmer 1.5 30B, Q4_K

File `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf` (15.7 GB) from
[meta-models/Muse-Glimmer-1.5-30B-GGUF](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF). Entirely on
the GPU, no draft model (at 256K of context, the DFlash draft did not fit on the card in our earlier runs).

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

## The requests, word for word

Our prompts are in French (our daily language); they are reproduced as they were sent. In the two Docker tasks, the
agent is told to run code with `docker exec "$BANC_CONTENEUR" ...`.

### mini-bug

Ours, 6 hidden tests. A date bug in a 15-line function: every decent model should pass, it checks the setup. The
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
before any change). Time limit 90 minutes. This is the task which separates configurations, hence 5 runs. The prompt
is [this header](tasks/tb3-bun-sourcemap-leak/prompt_header.md), then the upstream
[instruction.md](https://github.com/harbor-framework/terminal-bench/blob/9db2eac3a7f03ade643297cde7f5e21cb5a2d659/tasks/bun-sourcemap-leak/instruction.md)
without its canary comment and its time limit sentence, then the same closing paragraph as above.

### Raw speed

`Speed run N-SIZE.` followed by the beginning of `lodash.js` 4.18.1 (6,000, 73,000 or 236,000 characters; 472,000 or
708,000 for 120K and 180K, where the end of `lodash.js` is followed by `protobuf.js` 7.6.6) and:

> Write a JavaScript function `rollingMedian(values, windowSize)` which returns the median of each window, in O(n log windowSize), then explain its complexity in a few lines. Use only the standard language, not the library above.

At most 1,024 tokens are written. The run number comes first so that no cached prefix is reused.

## How to read the figures

- Every cell is the **median (minimum-maximum)** of the runs.
- **Time** is the whole agent session, tool calls included, not only generation.
- **Tokens written** include thinking.
- **Read / write tok/s** come from the llama.cpp log (tasks) or response (speed test): tokens divided by time over
  all the requests of a run.
- **Max context**: the largest prompt plus answer of a session.
- **GPU spill**: system memory used by the GPU (Windows "shared GPU memory"), model server only. 0.3 to 1 GiB was
  normal in our runs, depending on the model; more means it does not fit on the card.

## Limits

- Three tasks and 3 to 5 runs: enough to see large gaps, not to rank close configurations. One failed run out of 5
  is not a trend.
- `mini-bug` and `pc-swe-openjarvis-465` are easy for current models: they compare time and tokens more than
  quality.
- Public tasks may be part of a model's training data.
- A fixed seed does not make Vulkan runs identical.
- The container images install the latest dependencies allowed by the projects when you build them.
- The GPU memory columns count the model server only, not what the desktop uses on the same card.

## Add your configuration

1. Start your server, run `python bench.py run --label <gpu>-<model>-<quant> --base-url ...`.
2. Send your `results/<date>_<label>.json` in a pull request, made with `--meta` so that it holds your hardware and
   your exact server command line. The file holds figures and settings only: no code, no path, no machine name.
3. Do not edit prompts, tasks or limits: otherwise your figures cannot be compared.

## Sources and licenses

Our code is under the MIT license. Third-party sources, their versions and licenses:
[THIRD_PARTY.md](THIRD_PARTY.md). No third-party task is copied here and no solution is published.
