## In short

**The machine** (one machine only): AMD Radeon RX 7900 XT, 20 GB · Intel Core i5-13600KF · 64 GB DDR4-3200 · Windows 11.

**The test**: the same harness (pi 1.8.0) and the same three coding tasks for every setup: `mini-bug` (small), `pc-swe-openjarvis-465` (medium) and `tb3-bun-sourcemap-leak` (hard, the one that separates). Solved means every hidden test passes. The agent runs bare: pi alone, with no added instructions, skills, extensions or MCP, except the bench guard, which filters its commands and file paths (a filter, not a sandbox; tightened after these runs, see Safety in the README).

In the first table, times are medians per task and speeds are the raw speed test with 60K tokens of context already filled.

<!-- in-brief
muse-glimmer-30b-q4_k-citri | Muse Glimmer 1.5 30B (Q4_K) on Citri | DFlash
qwen4-35b-iq3xxs-mtp2-128k | Qwen4 35B-A3B (IQ3_XXS) on llama.cpp | MTP, depth 2
muse-glimmer-30b-q4_k | Muse Glimmer 1.5 30B (Q4_K) on llama.cpp | none
-->

**What we take from it**

- `mini-bug` and `openjarvis` are solved at every run by all three setups. None solves `tb3`: the best single run passes 34 of its 36 hidden tests (Muse on llama.cpp), the medians are 27 to 29.
- Muse on Citri and Qwen write about three times faster than Muse on llama.cpp with 60K of context, and finish a task 2 to 5 times sooner. There is no clear difference in quality on so few runs.
- A 20 GB card leaves little margin. The DFlash draft of Muse fit a 192K window in the afternoon and no longer did that night; Qwen with its MTP draft stays nearly on the card at 128K.

**Limits**: 3 to 7 runs per task, one machine, and each setup runs with its own best known settings, so window and draft model differ. Read a difference of a few hidden tests or a few seconds as noise. For Muse on llama.cpp, the thinking budget set on the server (8,192 tokens) did not hold: one answer wrote 17,600 tokens. One of its five `tb3` runs was cut at 90 minutes (the model started a script that never ended), so the time of that run is inflated.

**Next**: the same tasks with Claude models, then with another harness and the same models.

## Why a dense model keeps up with a mixture-of-experts model here

Read from the headers of the model files: Qwen4 35B-A3B holds **256 experts and uses 8** of them for each token (41 layers, width 2,048). Muse Glimmer 30B has **no experts**: all the weights of its 52 layers (width 6,656) work on every token.

| Measured, 60K tokens of context filled | Writes tok/s |
|---|---|
| Qwen on llama.cpp, no draft | about 100 (90 with a 256K window) |
| Muse on llama.cpp, no draft | 37 |
| Muse on llama.cpp, DFlash draft, 192K window, when it fits on the card (20 to 25 when it spills) | 60 |
| Muse on Citri, DFlash draft | 107 |
| Qwen on llama.cpp, MTP draft | 96 |

- **Measured**: on the same engine without a draft, the expert model is far ahead, as the architectures suggest: it does much less arithmetic per token.
- **Measured**: on this speed test, the MTP draft of Qwen does not make it write faster with 20K or 60K of context (103 against 106, 96 against 100); it helps a little at 2K (115 against 106).
- **Measured**: Muse on Citri writes about as fast as Qwen with its draft. The DFlash draft alone takes Muse from 37 to 60 on llama.cpp; going from 60 to 107 needs the other engine.
- **Assumed, not verified by us**: Citri's gain comes from GPU kernels written for this one model and card (that is what its author describes). Citri also keeps the conversation cache in 4 bits, where we run llama.cpp with 8 bits, which may count too.

## Doubtful measurements, replayed or not

Figures that looked wrong, or rested on a single run, were measured again the same night (three runs, nothing else running).

| Figure | Before | Measured again | Why |
|---|---|---|---|
| Qwen reading with 60K of context, bench campaign | 610 tok/s | 2,008 tok/s | probably a memory cap of our test harness (not proven) |
| Qwen `tb3` runs 2 and 5, on a slowed server | 668 s and 867 s | kept and marked; two more runs: 581 s (24/36) and 216 s (25/36) | part of the server memory had moved to shared memory |
| Muse on llama.cpp, 256K: 1.9 GiB spilled in one table, 1.06 in another | two counters | not measured again | one counted the whole card, the other the server alone; only the server is counted now |
| Muse, no draft, writing at 60K / 120K / 180K (one run) | 37.4 / 35.8 / 34.4 | 37.4 / 36.0 / 34.4 | confirmed |
| Muse, DFlash, 128K window, at 60K / 120K (one run) | 56.1 / 51.8 | 63.5 / 53.1 | confirmed |
| Muse, DFlash, 192K window, at 60K (three runs in the afternoon) | 60.0 | 24.7 | the setting spilled: from the evening on, the server got about 1 GiB less of the card (cause not found) |
| Muse, DFlash, 192K window, at 120K / 180K (one run) | 50.5 / 48.2 | 21.7 / 20.2 | same |
| Muse, DFlash, 256K window, at 60K / 120K (one run) | writes 21.8 / 21.6, reads 654 / 540 | writes 20.4 / 18.9, reads 157 / 147 | a spilled setting; reading varies a lot |
| Qwen, windows and draft depths (one run each) | see its table below | see its table below | writing 5 to 30% lower at night, reading about twice as fast with MTP |

From the evening on, the same settings got up to 1 GiB less of the card and put it in shared memory instead, even once the desktop's own use of the card was back to its afternoon level. From about 1 a.m. some 15 GiB of RAM also stayed in use by no visible program. We did not find the cause; the PC was not restarted. Settings close to the limit of the card feel it (Muse with DFlash at 192K, Qwen's writing speed); the others gave the same figures.

## Citri, the engine written for Muse

- Source: [mldixdev/citri-museglimmer15-rx7900xtx-windows](https://github.com/mldixdev/citri-museglimmer15-rx7900xtx-windows) at commit `ce85e69` (MIT, an unofficial Windows port of kazuho's Citri, core llama.cpp `385e30a`). We built it from source, without its web page, listening on the local machine only.
- One answer at a time, no forced JSON output, conversation cache in 4 bits.
- **No fixed draft depth**: at each turn Citri drafts a tree of 8 or 16 candidates, up to 15 tokens ahead, and copies from the context when a passage repeats. That is why the advice of the model's author, a depth of 15, holds with Citri and not with our llama.cpp, where a fixed depth of 15 is slower than 3 (measured with a 64K window).
- **Broken tool calls**: none in this bench. Outside it, on two real coding tickets of ours, **1 answer out of 183** returned a tool call as plain text and the agent stopped, believing it was done. Replaying that turn 20 times and 14 other editing turns 3 times gave 0 out of 62.
- **Recall in a full context** (find markers placed in a long conversation), same texts and seeds on both engines. At 113K: Citri 30/32, llama.cpp 27/32. At 163K: 11/12 on both. A small sample: nothing shows that the 4-bit cache hurts recall.
- We keep llama.cpp as the fallback. An automatic return to it when Citri fails to start or crashes is planned; it has not run in real use yet.

## Neutrino-2 on a Mac (another machine, not part of this bench)

Neutrino-2 by **Fermion Research** (a 26B model in 4.8 GB) on an Apple M5 Pro with 24 GB, macOS 26.6, engine `fermion-research` 0.3.42, window 131,072. Raw speed only, with our own script; median of three runs, nothing taken from cache.

| Context filled | Reads tok/s | Writes tok/s | Wait before the first token |
|---|---|---|---|
| 2K | 735 | 68 | 3 s |
| 60K | 467 | 54 | 2 min 09 s |
| 120K | 338 | 46 | 5 min 55 s |

The process held 6.3 GB at most. The engine is a compiled library published without its source, under the Fermion Community License 1.1 (free for personal use; results may be published when the model and Fermion Research are named). It has not run the coding tasks.
