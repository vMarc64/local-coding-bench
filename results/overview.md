## In short

**The machine** (one machine only): AMD Radeon RX 7900 XT, 20 GB · Intel Core i5-13600KF · 64 GB DDR4-3200 · Windows 11.

**The test**: the same harness (pi 1.8.0) and the same three coding tasks for every setup: `mini-bug` (small), `pc-swe-openjarvis-465` (medium) and `tb3-bun-sourcemap-leak` (hard, the one that separates). Solved means every hidden test passes.

In the first table, times are medians per task and speeds are the raw speed test with 60K tokens of context already filled.

<!-- in-brief
muse-glimmer-30b-q4_k-citri | Muse Glimmer 1.5 30B (Q4_K) on Citri | DFlash
qwen4-35b-iq3xxs-mtp2-128k | Qwen4 35B-A3B (IQ3_XXS) on llama.cpp | MTP, depth 2
muse-glimmer-30b-q4_k | Muse Glimmer 1.5 30B (Q4_K) on llama.cpp | none
-->

**What we take from it**

- WHAT_WE_TAKE

**Limits**: 3 to 7 runs per task, one machine, and each setup runs with its own best known settings, so window and draft model differ. Read a difference of a few hidden tests or a few seconds as noise.

## Why a dense model keeps up with a mixture-of-experts model here

Read from the headers of the model files: Qwen4 35B-A3B holds **256 experts and uses 8** of them for each token (41 layers, width 2,048). Muse Glimmer 30B has **no experts**: all the weights of its 52 layers (width 6,656) work on every token.

| Measured, 60K tokens of context filled | Writes tok/s |
|---|---|
| Qwen on llama.cpp, no draft | about 100 (90 with a 256K window) |
| Muse on llama.cpp, no draft | 37 |
| Muse on llama.cpp, DFlash draft, 192K window | 60 |
| Muse on Citri, DFlash draft | 107 |
| Qwen on llama.cpp, MTP draft | 111 |

- **Measured**: on the same engine without a draft, the expert model is far ahead, as the architectures suggest: it does much less arithmetic per token.
- **Measured**: Muse on Citri writes about as fast as Qwen with its draft. The DFlash draft alone takes Muse from 37 to 60 on llama.cpp; going from 60 to 107 needs the other engine.
- **Assumed, not verified by us**: Citri's gain comes from GPU kernels written for this one model and card (that is what its author describes). Citri also keeps the conversation cache in 4 bits, where we run llama.cpp with 8 bits, which may count too.

## Doubtful measurements, replayed or not

DOUBTFUL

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
