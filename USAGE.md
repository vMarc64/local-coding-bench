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

## Another agent: Claude Code

The tasks can be played with [Claude Code](https://code.claude.com/docs) instead of pi, against the same server: it
needs `/v1/messages` (llama.cpp with `--jinja`). `npm ci` installs the version pinned in `package.json`; the one you
may have installed for yourself is neither used nor updated.

```sh
python bench.py dry-run --thinking-format qwen-chat-template     # no model: network and guard, about one minute
python bench.py run --label my-config-claude --agent claude-code --base-url http://127.0.0.1:8080/v1 \
  --thinking-format qwen-chat-template --server-log server.log --meta meta.json
```

Give the same server command and the same `--meta` as your pi campaign: the two are compared only when the settings
match. A campaign plays the tasks only (the speed test uses no agent), one session per run, never two at once. It
starts with the dry run, and does not start if anything in it fails. These runs never enter the summary ranking: the
results go to "Same model, other agent".

What Claude Code gets: a new, empty configuration and home folder for every run, a placeholder token, the model's name
for every model alias, a cleaned environment, no settings file, no `CLAUDE.md` or `AGENTS.md`, no memory, no MCP
server, no skills, and the five tools Read, Edit, Write, Glob (it has no `ls`) and Bash. The answer limit is pi's
(`--max-tokens`), a command may run as long as the task, and for Qwen it sends the template settings pi sends. What it
sets by itself (thinking, effort, compaction) is written with the results.

Recorded for each run, besides what pi records: time in the model and in commands, wait before the first word, size of
the first message, calls refused. The raw traces stay in `work/traces/`. The names of the hidden checks are never
shown: the results hold only how many passed, the names stay in `work/traces/` (`verdict.json`). A figure
which cannot be read is left
"not measured": llama.cpp does not count the thinking tokens apart.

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

### A Claude model, with my own sign-in

```
python bench.py run --label sonnet-account --agent claude-code --account --model claude-sonnet-5-6 --only mini-bug,pc-swe-openjarvis-465 --runs 1
python bench.py run --label sonnet-account --agent claude-code --account --model claude-sonnet-5-6 --only mini-bug,pc-swe-openjarvis-465
```

The first command plays one run of each task, the second the runs still missing (effort `high`, `--budget-usd` 3 per
run). The bench stops for good once its runs have used 2 points of my week in all (`work/quota.json`; delete it to
start a new budget). The results keep the share each run used, never where my week stands. The pages show tokens,
never prices: those stay in `results/`, and the public rates in `prices.json`. A run the budget cut is shown as such and
not counted as a failure. Windows and Linux only.

What differs from a run against my own server:

- `CLAUDE_CONFIG_DIR` points to my `~/.claude`, where Claude Code reads its sign-in. The bench never opens it. The
  profile and home folders are still new and empty, so none of my Git Bash startup files runs.
- No `ANTHROPIC_*` variable, key, token or proxy. The address `https://api.anthropic.com` is pinned in the settings
  of the command line: without that, the `env` block of a global configuration file wins over the environment.
- My settings, memory, instructions, rules, agents, skills, plugins and MCP servers stay out. Old conversations are
  not cleaned up: with my settings left out and no `cleanupPeriodDays` given, Claude Code pauses its clean-up.
- The conversation files under that folder are listed by name before and after every session (none is opened): one
  missing and the bench stops.
- Claude Code still writes into that folder, as any session does: its global file `.claude.json`, a backup of it, the
  state of its built-in plugins, shell snapshots.
- The memory of the PC is not recorded: the model is not on it.
- The opening event of every session must show the tools asked and no MCP server, skill, slash command, agent,
  memory or plugin other than the built-in ones, or the bench stops.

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
later file with the same setting and `false` ends it), `limits` (a sentence to read beside the figures, by block:
`speed`, `tasks`, `turns` or `agents`; `compare` is shown under the speed curves of the page Compare).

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

Claude Code goes through the same rules (`agent/claude_rules.ts`), by a hook given on its command line, in a mode
where no write and no command runs unless the hook allows it. A hook which is missing, crashes or hangs blocks the
call: the dry run breaks it in four ways and checks that nothing runs. It also removes it: only reads of the project
then run. A run in which a tool ran without the guard's "allow" is thrown away.

**Network.** Claude Code is meant to talk to your server only, with its optional traffic switched off. The bench does
not take that on trust: every other request goes to a proxy which refuses it, and on Windows the system's TCP table is
read every 20 ms for a connection which would not use the proxy. The first attempt stops the bench, and the run is not
recorded. With a remote Docker (`DOCKER_HOST=ssh://...`), one more road is allowed: `ssh.exe`, to that host, on port 22;
a `tcp://` remote Docker is refused by the watch. This is a watch, not a firewall: a connection opened and closed between two readings could escape the second
check. No account or sign-in of yours is used, and an Anthropic address is refused as `--base-url`.

The guard was tightened after the published runs: the earlier version let some commands read files outside the trial
folder. I checked the commands of the 41 published task runs: none did, and all 686 shell commands which ran then are
still accepted.
