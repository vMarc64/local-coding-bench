# Running the script

I wrote this script for my own tests ([README.md](README.md)). It talks to a server that speaks the OpenAI chat
completions API; I have only used it with llama.cpp and Citri.

Needs: Git (with Git Bash on Windows), Node 22.19 or later, Python 3.12, Docker (local, or remote with
`DOCKER_HOST`), and a model server.

```sh
npm ci
python bench.py check      # builds the containers; each untouched project must fail its hidden tests
python bench.py run --label my-gpu-my-model --base-url http://127.0.0.1:8080/v1 --server-log server.log
python bench.py report      # writes RESULTS.md and the summary in README.md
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
| `--speed-sizes 60K,120K,180K` | context sizes of the speed test (2K, 20K and 60K by default) |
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

To compare your figures with mine, keep the prompts, tasks and limits as they are.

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
