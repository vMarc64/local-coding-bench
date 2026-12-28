# Running the script

I wrote this script for my own tests ([README.md](README.md)). It talks to a server that speaks the OpenAI chat
completions API; I have only used it with llama.cpp and Citri.

Needs: Git (with Git Bash on Windows), Node 22.19 or later, Python 3.12, Docker (local, or remote with
`DOCKER_HOST`), and a model server.

```sh
npm ci
python bench.py check      # builds the containers; each untouched project must fail its hidden tests
python bench.py run --label my-gpu-my-model --base-url http://127.0.0.1:8080/v1 --server-log server.log
python bench.py report      # writes RESULTS.md, CAMPAIGNS.md and the site in docs/ from results/
```

One `run` command plays everything for one configuration: the speed test 3 times per size, `mini-bug` and
`pc-swe-openjarvis-465` 3 times, `tb3-bun-sourcemap-leak` 5 times. Expect from one to several hours. Interrupted
runs resume where they stopped. Each campaign gets its own file, `results/<date>_<label>.json`: a finished one is never
overwritten, so the pages keep the history.

Useful options:

| Option | Use |
|---|---|
| `--thinking-format qwen-chat-template` | switch thinking on for Qwen models |
| `--server-log FILE` | llama.cpp log (`llama-server ... 2> server.log`): read and write speeds during the tasks |
| `--server-pid N` | record the server's own memory; the GPU memory columns need it (Windows only, `unknown` otherwise) |
| `--meta FILE.json` | what the bench cannot find alone (see below) |
| `--speed-sizes 60K,120K,180K` | context sizes of the speed test (2K, 20K and 60K by default) |
| `--only speed` | or `tasks`, or task names |
| `--context N`, `--model NAME`, `--api-key KEY` | when the server cannot be asked |

The bench sends no sampling settings: they, and the thinking effort, are part of **your** configuration.

The bench records what it can find (system, CPU, GPU and driver on Windows, engine version, sampling defaults and
model file checksums on llama.cpp, agent version). Give the rest with `--meta`; what is missing is written
`unknown`, never guessed. No machine name or path, please.

```json
{"hardware": {"gpu": "...", "gpu_driver": "...", "motherboard": "...", "ram": "...", "disks": "..."},
 "engine": {"title": "...", "source": "https://...", "command": "llama-server -m model.gguf ..."},
 "model": {"title": "...", "quantization": "...", "source": "https://..."},
 "settings": {"kv_cache": "...", "placement": "...", "draft": "...", "effort": "...", "reasoning_budget": 0}}
```

`title` is the name shown on the pages, `source` the page of the exact file or version.

To compare your figures with mine, keep the prompts, tasks and limits as they are.

## Adding results

`python bench.py report` reads every `results/*.json` and writes two pages: `RESULTS.md` (figures) and `CAMPAIGNS.md`
(every session, every run). Nothing else is needed: a new model or engine gets its own section and its own line in the
summary. `README.md`, `HOW_TO_READ.md` and `ANALYSIS.md` are written by hand; the command never touches them.

One file is one session. `bench.py run` writes it. A measurement made another way is a file written by hand, with the
same head (`label`, `started`, `hardware`, `engine`, `model`, `settings`) and any of these lists:

| Key | One entry |
|---|---|
| `speed` | `size` ("60K"), `run`, `prompt_tokens`, `read_tps`, `write_tps`, `memory`. Only a median left: `runs` instead of `run` |
| `tasks` | `task`, `run`, `passed`, `total`, `success`, `seconds`, `tokens_out`, `write_tps`, `max_context`; `mark` for a run cut or slowed |
| `conversations` | in turn: `mode` "turns", `size`, `conversations`, `first_s`, `back_s`, `mixed`; at once: `mode` "together", `size`, `alone_tps`, `both_tps`, `while_reading_tps`, `other_first_s`; or `unsupported` / `refused` with the reason |
| `memory` | `server_vram_gib`, `server_gpu_shared_gib`, `server_ram_gib`, `status` |
| `checks` | `kind`, `size`, `good`, `total` (or `count`) |

Optional, for the whole file: `older` (what differs: the file then goes to the "older tests" table and is never added to
the other figures), `from_notes` (the raw file is lost), `time_unknown` (only the day is shown), `machine` (not my usual
PC), `result` (shown in the summary when there is no speed), `planned` (a line in the summary, no figures), `kept` (true: the setting I keep, shown in bold; a
later file with the same setting and `false` ends it).

The summary is my ranking. It comes from `ranking.json`: one entry per model and engine, with `use` and, when it is
ranked, `rank`. A model which is not in it appears below the ranking as "Not ranked yet"; one with only older tests goes
to "Models tried before".

The same command writes the site in `docs/`: plain pages which load nothing from another site. To read it, open
`docs/index.html`, or run `python -m http.server --bind 127.0.0.1 --directory docs 8100`. A new model gets its own page.
The code is in `lib/website/`; do not edit `docs/`.

A figure which is missing is shown as "not measured", never as 0. When I know why, the reason is in `gaps.json`: `model`,
`engine`, `reason`, and `setting` or `size` when it is only about those. `only` is the one model an engine can run, and
`asked` the models shown with this reason. The prompts of the page "Tasks" are read from the code which sends them; `prompts.json` holds the sentences around them
and the English translations, each with the start of the sha256 of its original. A prompt which changed is shown without
its translation, and the command prints a warning. A `planned` file can name its models in `planned_models`.

`python -m unittest discover -s tests` checks the report and the site, with a made-up model added then removed, and every link
between the pages.

## Safety

The programs written by the model only run inside containers **without network**, limited in memory and CPU, with
nothing mounted from your disk and no environment variable of your machine.

The agent program itself runs on your machine, with your rights. A guard (`agent/guard.ts`, tested by `npm test`)
refuses file paths outside the trial folder and every shell command other than `docker exec` into the trial's
container. **It is a command filter, not a sandbox**: a way around it may remain. Run the bench on a machine or a
virtual machine where nothing private can be read, above all when the model server is not yours.

The guard was tightened after the published runs: the earlier version let some commands read files outside the trial
folder. I checked the commands of the 41 published task runs: none did, and all 686 shell commands which ran then are
still accepted.
