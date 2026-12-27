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

Last measurement: 2026-12-27 19:16. Every run, with all settings, is in [RESULTS.md](RESULTS.md).

### Coding tasks

Median (minimum-maximum) over the runs.

| Date | Config | Harness | Task | Solved | Tests passed | Time (s) | Tokens written | Write tok/s | Read tok/s | Max context | GPU memory (GiB) | GPU spill (GiB) | PC RAM (GiB) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026-12-27 14:15 | muse-glimmer-30b-q4_k | pi | mini-bug | 1/1 | 6 of 6 | 71 | 2,446 | 38.4 | 648 | 5,406 | 17.6 | 1.9 | 24.9 |
| 2026-12-27 17:10 | qwen4-35b-iq3xxs-mtp2-128k | pi | mini-bug | 3/3 | 6 of 6 | 32 (23-32) | 3,259 (2,368-3,346) | 127.3 (126.0-128.5) | 888 (880-925) | 5,854 (4,907-6,228) | 19.6 | 1.0 (1.0-1.1) | 33.0 (33.0-34.3) |
| 2026-12-27 17:10 | qwen4-35b-iq3xxs-mtp2-128k | pi | pc-swe-openjarvis-465 | 3/3 | 18 of 18 | 137 (130-220) | 11,747 (10,212-17,756) | 120.8 (118.6-121.8) | 1,547 (1,237-1,641) | 31,569 (31,444-45,485) | 19.6 (19.6-19.7) | 1.0 (1.0-1.1) | 34.6 (33.6-35.0) |
| 2026-12-27 17:10 | qwen4-35b-iq3xxs-mtp2-128k | pi | tb3-bun-sourcemap-leak | 0/5 | 27 (25-31) of 36 | 319 (260-867) | 30,367 (24,799-70,023) | 112.5 (48.9-117.2) | 927 (492-1,008) | 41,153 (33,705-96,536) | 19.8 (19.7-19.8) | 1.0 (1.0-1.9) | 36.7 (36.4-38.8) |
| 2026-12-27 18:35 | muse-glimmer-30b-q4_k-citri | pi | mini-bug | 3/3 | 6 of 6 | 22 (20-24) | 2,941 (2,588-3,204) | 182.8 (165.2-187.0) | 889 (820-983) | 5,926 (5,484-6,049) | 18.7 | 1.0 | 19.0 (18.5-19.4) |
| 2026-12-27 18:35 | muse-glimmer-30b-q4_k-citri | pi | pc-swe-openjarvis-465 | 3/3 | 18 of 18 | 172 (158-200) | 15,175 (12,269-18,111) | 156.2 (148.9-158.9) | 863 (829-895) | 39,560 (38,372-54,640) | 18.7 (18.7-18.9) | 1.0 | 20.2 (19.5-20.6) |
| 2026-12-27 18:35 | muse-glimmer-30b-q4_k-citri | pi | tb3-bun-sourcemap-leak | 0/5 | 27 (25-29) of 36 | 262 (214-340) | 26,515 (20,749-32,377) | 141.0 (130.6-152.4) | 662 (516-722) | 42,012 (32,651-48,186) | 18.6 | 1.0 | 20.6 (20.1-20.7) |

### Raw speed

| Date | Config | Context | Runs | Prompt tokens | Read tok/s | Write tok/s | GPU memory (GiB) | GPU spill (GiB) | PC RAM (GiB) |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-27 14:15 | muse-glimmer-30b-q4_k | 2K | 3 | 1,921 | 700 (689-701) | 37.9 (37.7-38.3) | 17.5 | 1.9 | 26.9 (26.0-27.1) |
| 2026-12-27 14:15 | muse-glimmer-30b-q4_k | 20K | 3 | 20,375 | 690 (678-690) | 37.6 (37.4-37.6) | 17.5 | 1.9 | 25.2 (24.8-25.6) |
| 2026-12-27 14:15 | muse-glimmer-30b-q4_k | 60K | 3 | 59,915 | 604 (604-611) | 36.6 (36.3-37.9) | 17.6 | 1.9 | 25.2 (24.6-25.5) |
| 2026-12-27 14:30 | muse-q4k-64k-dflash2-n15 | 2K | 2 | 1,921 | 708 (662-754) | 24.1 (23.1-25.0) | 18.4 | 1.7 | 24.9 (24.8-24.9) |
| 2026-12-27 14:30 | muse-q4k-64k-dflash2-n15 | 20K | 2 | 20,375 | 710 (678-742) | 23.5 (23.1-23.8) | 18.4 | 1.8 | 25.5 (25.2-25.8) |
| 2026-12-27 14:30 | muse-q4k-64k-dflash2-n15 | 60K | 2 | 59,915 | 644 (640-649) | 20.2 (20.0-20.5) | 18.4 (18.3-18.4) | 1.7 (1.7-1.8) | 27.1 (27.0-27.1) |
| 2026-12-27 14:39 | muse-q4k-64k-dflash2-n7 | 2K | 1 | 1,921 | 744 | 47.1 | 18.3 | 1.7 | 23.9 |
| 2026-12-27 14:39 | muse-q4k-64k-dflash2-n7 | 20K | 1 | 20,375 | 739 | 47.5 | 18.3 | 1.7 | 23.9 |
| 2026-12-27 14:39 | muse-q4k-64k-dflash2-n7 | 60K | 1 | 59,915 | 647 | 49.4 | 18.4 | 1.7 | 23.8 |
| 2026-12-27 14:43 | muse-q4k-64k-dflash-n7 | 2K | 1 | 1,921 | 744 | 47.1 | 18.3 | 1.7 | 23.6 |
| 2026-12-27 14:43 | muse-q4k-64k-dflash-n7 | 20K | 1 | 20,375 | 736 | 48.2 | 18.3 | 1.7 | 23.6 |
| 2026-12-27 14:43 | muse-q4k-64k-dflash-n7 | 60K | 1 | 59,915 | 644 | 49.2 | 18.4 | 1.7 | 23.5 |
| 2026-12-27 14:46 | muse-q4k-64k-dflash2-n3 | 2K | 1 | 1,921 | 747 | 71.7 | 18.3 | 1.7 | 23.7 |
| 2026-12-27 14:46 | muse-q4k-64k-dflash2-n3 | 20K | 1 | 20,375 | 740 | 67.3 | 18.3 | 1.7 | 23.7 |
| 2026-12-27 14:46 | muse-q4k-64k-dflash2-n3 | 60K | 1 | 59,915 | 646 | 55.4 | 18.3 | 1.7 | 24.0 |
| 2026-12-27 14:50 | muse-q4k-256k-ngram-mod | 2K | 1 | 1,921 | 763 | 39.8 | 17.5 | 1.9 | 24.0 |
| 2026-12-27 14:50 | muse-q4k-256k-ngram-mod | 20K | 1 | 20,375 | 752 | 39.7 | 17.5 | 1.9 | 24.2 |
| 2026-12-27 14:50 | muse-q4k-256k-ngram-mod | 60K | 1 | 59,915 | 659 | 37.9 | 17.5 | 1.9 | 25.7 |
| 2026-12-27 14:53 | muse-q4k-128k-dflash2-n7 | 2K | 1 | 1,921 | 742 | 47.0 | 18.7 | 1.8 | 24.2 |
| 2026-12-27 14:53 | muse-q4k-128k-dflash2-n7 | 20K | 1 | 20,375 | 731 | 48.0 | 18.8 | 1.8 | 24.2 |
| 2026-12-27 14:53 | muse-q4k-128k-dflash2-n7 | 60K | 1 | 59,915 | 642 | 49.1 | 18.7 | 1.8 | 20.7 |
| 2026-12-27 14:57 | muse-q4k-64k-dflash2-n2 | 2K | 1 | 1,921 | 735 | 64.1 | 18.2 | 1.7 | 19.8 |
| 2026-12-27 14:57 | muse-q4k-64k-dflash2-n2 | 20K | 1 | 20,375 | 736 | 57.9 | 18.3 | 1.7 | 20.0 |
| 2026-12-27 14:57 | muse-q4k-64k-dflash2-n2 | 60K | 1 | 59,915 | 641 | 57.2 | 18.2 | 1.7 | 20.6 |
| 2026-12-27 16:57 | qwen4-35b-iq3xxs-mtp-128k | 2K | 1 | 1,979 | 1,569 | 144.6 | 19.5 | 1.2 | 18.4 |
| 2026-12-27 16:57 | qwen4-35b-iq3xxs-mtp-128k | 20K | 1 | 22,223 | 2,214 | 119.5 | 19.6 | 1.2 | 18.8 |
| 2026-12-27 16:57 | qwen4-35b-iq3xxs-mtp-128k | 60K | 1 | 65,749 | 1,037 | 100.6 | 19.6 | 1.4 | 19.5 |
| 2026-12-27 17:02 | qwen4-35b-iq3xxs-sans-mtp-256k | 2K | 1 | 1,979 | 1,829 | 98.9 | 18.7 | 2.9 | 20.0 |
| 2026-12-27 17:02 | qwen4-35b-iq3xxs-sans-mtp-256k | 20K | 1 | 22,223 | 2,400 | 95.3 | 18.8 | 2.9 | 20.5 |
| 2026-12-27 17:02 | qwen4-35b-iq3xxs-sans-mtp-256k | 60K | 1 | 65,749 | 2,166 | 89.8 | 18.9 | 2.9 | 21.2 |
| 2026-12-27 17:04 | qwen4-35b-iq3xxs-mtp-128k-n1 | 2K | 1 | 1,979 | 1,657 | 115.4 | 19.5 | 1.2 | 18.7 |
| 2026-12-27 17:04 | qwen4-35b-iq3xxs-mtp-128k-n1 | 20K | 1 | 22,223 | 2,223 | 118.3 | 19.6 | 1.2 | 19.1 |
| 2026-12-27 17:04 | qwen4-35b-iq3xxs-mtp-128k-n1 | 60K | 1 | 65,749 | 1,035 | 95.5 | 19.6 | 1.4 | 20.1 |
| 2026-12-27 17:06 | qwen4-35b-iq3xxs-mtp-128k-n3 | 2K | 1 | 1,979 | 1,543 | 99.9 | 19.5 | 1.2 | 18.7 |
| 2026-12-27 17:06 | qwen4-35b-iq3xxs-mtp-128k-n3 | 20K | 1 | 22,223 | 2,214 | 115.1 | 19.6 | 1.2 | 19.1 |
| 2026-12-27 17:06 | qwen4-35b-iq3xxs-mtp-128k-n3 | 60K | 1 | 65,749 | 1,038 | 97.3 | 19.6 | 1.4 | 20.1 |
| 2026-12-27 17:08 | qwen4-35b-iq3xxs-mtp-128k-n2-mmap | 2K | 1 | 1,979 | 1,665 | 146.6 | 19.5 | 1.0 | 34.2 |
| 2026-12-27 17:08 | qwen4-35b-iq3xxs-mtp-128k-n2-mmap | 20K | 1 | 22,223 | 2,217 | 122.6 | 19.6 | 1.0 | 34.7 |
| 2026-12-27 17:08 | qwen4-35b-iq3xxs-mtp-128k-n2-mmap | 60K | 1 | 65,749 | 1,072 | 101.7 | 19.6 | 1.1 | 35.9 |
| 2026-12-27 17:10 | qwen4-35b-iq3xxs-mtp2-128k | 2K | 3 | 1,979 | 2,120 (1,713-2,151) | 128.4 (114.5-146.8) | 19.5 | 1.0 | 34.6 (34.6-34.7) |
| 2026-12-27 17:10 | qwen4-35b-iq3xxs-mtp2-128k | 20K | 3 | 22,223 | 2,284 (2,217-2,288) | 121.1 (107.6-124.9) | 19.6 | 1.0 | 35.2 (35.1-35.2) |
| 2026-12-27 17:10 | qwen4-35b-iq3xxs-mtp2-128k | 60K | 3 | 65,749 | 610 (608-1,072) | 111.3 (103.2-114.0) | 19.6 | 1.1 | 36.0 (36.0-36.2) |
| 2026-12-27 17:20 | qwen4-35b-iq3xxs-mtp-192k | 2K | 1 | 1,979 | 1,551 | 137.3 | 19.6 | 2.2 | 17.1 |
| 2026-12-27 17:20 | qwen4-35b-iq3xxs-mtp-192k | 20K | 1 | 22,223 | 2,182 | 110.7 | 19.6 | 2.2 | 17.6 |
| 2026-12-27 17:20 | qwen4-35b-iq3xxs-mtp-192k | 60K | 1 | 65,749 | 756 | 91.9 | 19.7 | 2.4 | 18.3 |
| 2026-12-27 17:22 | qwen4-35b-iq3xxs-mtp2-256k-mmap | 2K | 1 | 1,979 | 1,656 | 119.5 | 19.4 | 3.2 | 33.8 |
| 2026-12-27 17:22 | qwen4-35b-iq3xxs-mtp2-256k-mmap | 20K | 1 | 22,223 | 1,938 | 98.9 | 19.5 | 3.2 | 34.2 |
| 2026-12-27 17:22 | qwen4-35b-iq3xxs-mtp2-256k-mmap | 60K | 1 | 65,749 | 1,213 | 86.1 | 19.6 | 3.4 | 35.1 |
| 2026-12-27 18:30 | qwen4-35b-iq3xxs-no-mtp-128k | 2K | 3 | 1,979 | 2,177 (1,770-2,257) | 105.7 (103.2-108.0) | 18.8 | 0.9 | 33.8 (33.8-34.3) |
| 2026-12-27 18:30 | qwen4-35b-iq3xxs-no-mtp-128k | 20K | 3 | 22,223 | 2,460 (2,419-2,464) | 106.4 (105.6-106.5) | 18.8 | 0.9 | 34.0 (33.7-34.2) |
| 2026-12-27 18:30 | qwen4-35b-iq3xxs-no-mtp-128k | 60K | 3 | 65,749 | 2,298 (2,260-2,305) | 99.7 (99.2-99.9) | 18.9 (18.9-19.0) | 0.9 | 33.9 (33.8-34.4) |
| 2026-12-27 18:35 | muse-glimmer-30b-q4_k-citri | 2K | 3 | 1,921 | 1,215 (1,140-1,217) | 132.0 (120.9-136.7) | 18.6 (18.6-18.7) | 1.0 | 17.3 (17.2-17.3) |
| 2026-12-27 18:35 | muse-glimmer-30b-q4_k-citri | 20K | 3 | 20,375 | 1,323 (1,309-1,324) | 106.7 (106.0-131.6) | 18.7 | 1.0 | 17.5 (17.5-17.6) |
| 2026-12-27 18:35 | muse-glimmer-30b-q4_k-citri | 60K | 3 | 59,915 | 1,234 (1,232-1,239) | 107.1 (103.4-112.4) | 18.7 | 1.0 | 17.9 (17.8-17.9) |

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
| `--server-pid N` | also record the server's own memory |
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
nothing mounted from your disk and no environment variable of your machine. The agent can read and write files in
its own trial folder, and its only shell command is `docker exec` into its own container (`agent/guard.ts`).
The agent program itself runs on your machine.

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
is **128K**: at 192K and 256K the server stops (see the note in [RESULTS.md](RESULTS.md)).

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
- **GPU spill**: system memory used by the GPU (Windows "shared GPU memory"), whole machine. A few hundred MB are
  normal; growth with a model means it does not fit on the card.

## Limits

- Three tasks and 3 to 5 runs: enough to see large gaps, not to rank close configurations. One failed run out of 5
  is not a trend.
- `mini-bug` and `pc-swe-openjarvis-465` are easy for current models: they compare time and tokens more than
  quality.
- Public tasks may be part of a model's training data.
- A fixed seed does not make Vulkan runs identical.
- The container images install the latest dependencies allowed by the projects when you build them.
- GPU memory counts everything on the card, desktop included.

## Add your configuration

1. Start your server, run `python bench.py run --label <gpu>-<model>-<quant> --base-url ...`.
2. Send your `results/<date>_<label>.json` in a pull request, made with `--meta` so that it holds your hardware and
   your exact server command line. The file holds figures and settings only: no code, no path, no machine name.
3. Do not edit prompts, tasks or limits: otherwise your figures cannot be compared.

## Sources and licenses

Our code is under the MIT license. Third-party sources, their versions and licenses:
[THIRD_PARTY.md](THIRD_PARTY.md). No third-party task is copied here and no solution is published.
