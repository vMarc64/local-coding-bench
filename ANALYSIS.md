# What I conclude

My reading of the [results](RESULTS.md), with the date of each conclusion. A new measurement can change one: I then
date it again. The words are explained in [HOW_TO_READ.md](HOW_TO_READ.md).

<a id="ranking"></a>

## Why I rank them this way · 2026-12-28

[My ranking](RESULTS.md#summary) is for my own use, on this PC. It does not say which model is the best.

1. **Muse on Citri**, my main choice for coding and testing. The three tasks do not explain it: Muse and Qwen solve the
   same ones, and tb3 does not separate them. My preference comes from using it, and from other private tests, whose results
   I do not publish.
2. **Qwen4 on llama.cpp**, for precise jobs where speed counts. It reads faster than Muse on Citri and takes less time
   on openjarvis, but not on the two other tasks.
3. **Muse on llama.cpp**, when Citri does not work. The same model, much slower, but steady: the same figures in the
   afternoon and at night.
4. **Nano**. On paper it should be better than Muse, but at what price? I tested it again on 2026-12-29
   ([below](#nano)) and have not placed it anew yet.
5. **DeepSeek V4.1 Flash**. Better than Muse on paper too, but too slow with the settings I tried. Not planned for now: Nano
   comes first.

## Muse

<a id="citri"></a>

### Citri is the best engine for Muse · 2026-12-28

Same model, same card: it writes almost three times faster than llama.cpp without a draft at 60K, and 2.6 times faster
at 180K. Tasks take 2 to 5 times less time, with the same number solved. Changing the engine mattered more than any
setting. Its weak point: one answer at a time.

Tables: [speed on Citri](RESULTS.md#muse-glimmer-1-5-30b-citri-speed), [speed on llama.cpp](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-speed), [tasks on Citri](RESULTS.md#muse-glimmer-1-5-30b-citri-tasks), [tasks on llama.cpp](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-tasks).

<a id="unreliable-192k"></a>

### The draft at 192K is not reliable · 2026-12-28

The same command wrote 60 tokens per second in the afternoon and 25 at night. The server then had about 0.8 GiB less on
the card. I did not find why. The six tasks run in that state were solved, but more slowly than without a draft. At
256K, the draft spilled every time.

On 20 GB, a draft and a large window compete for the same room. 128K with a draft fits and is faster, but I want to
keep the large window.

Tables: [speed](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-speed), [memory](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-memory).

<a id="depth"></a>

### On llama.cpp, a short draft is better · 2026-12-27

Depths 2 and 3 are the best. At 15, it is slower than without a draft. `ngram-mod` brings almost nothing on this test.
Only one or two runs per setting.

Table: [speed, 64K window](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-speed).

<a id="broken-call"></a>

### One broken tool call with Citri, never seen again · 2026-12-27

On private coding tickets, 1 answer out of 183 wrote its command as plain text. The agent stopped, believing it was
done. Replayed 62 times, that moment and others like it went well. It did not happen in the 11 runs of the bench. It is
rare.

Table: [checks on Citri](RESULTS.md#muse-glimmer-1-5-30b-citri-checks).

<a id="recall"></a>

### Nothing shows that Citri damages the answers · 2026-12-28

It stores the conversation in 4 bits, against 8 bits for my llama.cpp. It could have forgotten things. At 113K and
163K, it finds at least as many markers as llama.cpp, and its copies of code are exact. The sample is small.

Tables: [checks on Citri](RESULTS.md#muse-glimmer-1-5-30b-citri-checks), [checks on llama.cpp](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-checks).

<a id="limits-not-held"></a>

### Two limits which did not hold · 2026-12-27

- The thinking limit of llama.cpp: set to 8,192 tokens, one answer wrote 17,600 (from my notes).
- One tb3 run lasted 90 minutes: the model had started a script which never ends, and pi does not stop a command which
  loops.

Table: [tasks on llama.cpp](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-tasks).

## Qwen4

<a id="qwen-window"></a>

### 128K, no more · 2026-12-28

At 192K and 256K, more of it spills into the PC's memory, and I gain no speed. Even at 128K, the setting I keep is
marked as spilled in the session with the tasks, but its writing did not collapse the way it did with Muse.

Tables: [speed](RESULTS.md#qwen4-35b-a3b-llama-cpp-speed), [memory](RESULTS.md#qwen4-35b-a3b-llama-cpp-memory).

<a id="qwen-draft"></a>

### Qwen's draft hardly helps here · 2026-12-28

At 2K, it gains a little. At 20K and 60K, it is just as fast without a draft, and the card does not spill. During the
tasks it writes faster than in this test, but I have not run the tasks without it. To be done before I decide.

Tables: [speed](RESULTS.md#qwen4-35b-a3b-llama-cpp-speed), [tasks](RESULTS.md#qwen4-35b-a3b-llama-cpp-tasks).

<a id="citron"></a>

### Citron set aside, as a precaution · 2026-12-28

I ran two copy tests on both engines. In a 53K conversation, one block came out wrong 4 times out of 10 on Citron, and
never on llama.cpp: a `\s*` was missing from a regular expression, which changes what the code does. The other test, 24
lines of regular expressions at 48K, shows no real difference: 1 wrong copy out of 13 on Citron, 2 out of 13 on
llama.cpp.

So a single block points at Citron, and I have not proved the cause. I stopped there: neither speed nor tasks.

Tables: [checks on Citron](RESULTS.md#qwen4-35b-a3b-citron-checks), [checks on llama.cpp](RESULTS.md#qwen4-35b-a3b-llama-cpp-checks).

<a id="experts"></a>

### Why Qwen writes fast without a special engine · 2026-12-27

Qwen4 35B-A3B is split into 256 experts and uses only 8 of them per token. With Muse, the whole model works on every
token. On the same engine and without a draft, Qwen therefore writes much faster. Citri closes the gap for Muse. Its
author explains it by code written for this model only; I have not checked.

Tables: [Qwen's speed](RESULTS.md#qwen4-35b-a3b-llama-cpp-speed), [Muse's speed](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-speed).

## The tasks

<a id="tb3"></a>

### tb3: never solved in this series, but Muse did it once before · 2026-12-28

In the current series, nobody solves tb3. Yet on 2026-12-21, Muse on llama.cpp passed all 36 tests, then 32 on the
second run. The model, the engine, the agent and the prompt were the same. The thinking limit was twice as high, and
the launcher and the command filter were different. I do not add those runs to the others. So the task can be done, but
not reliably.

Tables: [current series](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-tasks), [older tests](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-older).

<a id="quality"></a>

### Muse and Qwen: no visible difference in quality · 2026-12-28

Both solve the two easier tasks every time. On tb3, their runs overlap, between 24 and 34 tests. With so few
runs, this bench alone cannot rank them: [my ranking](#ranking) comes from elsewhere.

nanobot, another public task, separates nothing: every model tried on 2026-12-21 got 59/62.

Table: [summary](RESULTS.md#summary).

## Several conversations

<a id="several"></a>

### In turn, yes; at once, no · 2026-12-28

- **llama.cpp**: storing the conversations in the PC's memory changes everything. Coming back takes about a second
  instead of reading it all again, for 2 to 4 GiB per extra conversation.
- **Citri**: coming back is just as fast, but one time out of four, at 120K, it read everything again. Cause unknown.
- **Two at once on llama.cpp**: fine as long as both are writing. When one has a long text read, the other almost stops.

No answer mixed up two conversations.

Tables: [in turn, llama.cpp](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-turns), [in turn, Citri](RESULTS.md#muse-glimmer-1-5-30b-citri-turns), [at once, llama.cpp](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-together).

<a id="wait-grows"></a>

### The wait comes mostly from how much there is to read · 2026-12-28

Muse on Citri, 256K window:

| Tokens to read | Time to read it all | The same if the speed did not drop | Time to write 1,000 tokens |
|---|---|---|---|
| 59,915 | 48 s | 48 s | 9 s |
| 125,107 | 1 min 51 | 1 min 39 | 10 s |
| 184,704 | 2 min 59 | 2 min 27 | 11 s |

The drop in speed counts, but much less than the length of the text.

Table: [speed on Citri](RESULTS.md#muse-glimmer-1-5-30b-citri-speed).

## The other models

<a id="nano"></a>

### Nano 95B: it runs on Maya, not placed anew yet · 2026-12-29

With Maya 1.2.34, 30 GB of PC memory allowed to the model and the PC left alone, it wrote 41 to 43 tokens per second
from 20K to 120K. It solved mini-bug 3 times out of 3 and openjarvis 2 out of 3, and passed 34 of 36 tests on tb3 in
each of 3 runs. With 6 CPU threads it writes 12.5% faster than with the default; the tasks were played without that.

On 2026-12-27, with 8 GB allowed and the PC in use, my memory guard had stopped it before any measurement. Two other
versions ran on llama.cpp and solved mini-bug, but slowly. I did not run the longer tasks with those.

Tables: [speed](RESULTS.md#nemochonk-nano-95b-maya-speed), [tasks](RESULTS.md#nemochonk-nano-95b-maya-tasks),
[memory](RESULTS.md#nemochonk-nano-95b-maya-memory), [the two others](RESULTS.md#nemochonk-nano-95b-llama-cpp-older).

<a id="deepseek"></a>

### DeepSeek V4.1 Flash: too slow on this PC, not planned for now · 2026-12-28

On 2026-12-20, it solved mini-bug, in 45 to 80 minutes. That is too slow to use, with the settings I tried.

Tables: [on Maya](RESULTS.md#deepseek-v4-1-flash-maya-older), [on llama.cpp](RESULTS.md#deepseek-v4-1-flash-llama-cpp-older).

<a id="neutrino"></a>

### Neutrino-2: for short requests · 2026-12-27

Small, and it fits easily on a 24 GB Mac. But it reads slowly: several minutes of waiting on a long new text. A good
first draft of documentation from small sources, to be proofread. Its engine is published without its source code. I
have not tried it on the coding tasks.

Tables: [speed](RESULTS.md#neutrino-2-fermion-research-speed), [checks](RESULTS.md#neutrino-2-fermion-research-checks).

<a id="tried-before"></a>

### Models tried before: none kept · 2026-12-21

- **Qwen3-Coder 30B and gpt-oss 20B**: fast, but no ticket solved. Codex's edit tool worked badly with them, and
  Qwen3-Coder did no better with three other agents.
- **Qwen3.8 27B**: one ticket out of three.
- **Qwen3.5 27B and 9B**: tried only on small requests.

I will not run them again.

Table: [models tried before](RESULTS.md#older-models).

## Measurements I do not fully trust

<a id="doubts"></a>

### What may have skewed a figure · 2026-12-29

- **Qwen's filled-text sessions, night of 2026-12-29**: reading far slower than two nights before with the same command,
  573 tokens per second against about 2,000 in the 128K window, 148 against 950 to 1,900 in the 256K one. Not explained.
- **Qwen's reading speed at 60K, afternoon of 2026-12-27**: about half of what it was at night. Probably a memory limit
  in my own launcher, not proved.
- **tb3 with Qwen, runs 2 and 5**: slowed server. I keep them and mark them.
- **From the evening of 2026-12-27**: the settings close to the limit had up to 1 GiB less on the card. The others give
  the same figures as before. Cause unknown.

Tables: [Qwen's speed](RESULTS.md#qwen4-35b-a3b-llama-cpp-speed), [Qwen's tasks](RESULTS.md#qwen4-35b-a3b-llama-cpp-tasks), [Muse's memory](RESULTS.md#muse-glimmer-1-5-30b-llama-cpp-memory).
