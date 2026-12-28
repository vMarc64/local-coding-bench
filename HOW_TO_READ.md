# How to read the figures

What each column of [RESULTS.md](RESULTS.md) means, and how I compute it. The numbers on this page are round examples,
not results.

## The basic words

<a id="token"></a>

### Token

A piece of a word or of code. K = one thousand tokens. Speeds are in tokens per second (tok/s). Tokens written include
the model's thinking. A token is not the same size from one model to another: compare tokens within one model, and
times between models.

<a id="agent"></a>

### Agent

The program which reads the model's answers and does what it asks: read and write files, run commands. I use pi. When
I play the same tasks with another one, the two are compared apart, under "Same model, other agent" in
[RESULTS.md](RESULTS.md), and only my pi runs enter the ranking.

<a id="tokens-read"></a>

### Tokens read

Everything the model was given during a run. The whole conversation goes back to it at each round trip, so the same
tokens count several times. They are of three kinds: new, taken from the cache (already read, not worked out again) and
put in the cache (read for the first time and kept for the next round trips). Claude's service counts the last kind
apart. My local servers do not: it is "not measured" for them, and those tokens are among the new ones. To compare what
was read for the first time, take new plus put in the cache for Claude, and new for a local model.

<a id="first-message"></a>

### First message

What the model reads before its first answer: the agent's own instructions, the description of its tools and the task.
An agent which starts with a long one takes longer to say its first word and leaves less room in the window.

<a id="window"></a>

### Window

The most a conversation can hold. I choose it at startup, and it takes memory on the card even when it is empty. 256K
means 262,144 tokens.

<a id="filled"></a>

### Tokens already in the conversation

What the conversation holds when I measure: instructions, code read, earlier answers. Example: "window 256K, 60K
already in the conversation" means the model has about 60,000 tokens in front of it, with room left up to 256K. Sizes
are rounded: the exact count is in [CAMPAIGNS.md](CAMPAIGNS.md).

<a id="file"></a>

### File

The same model exists in several compressed versions. The name (Q4_K, IQ3_XXS...) tells which one: the smaller the
number, the lighter the file, and the more the model may lose.

## Speeds

<a id="reading"></a>

### Reading

How fast the model reads new text. The engine reports it: tokens read, divided by the reading time.

<a id="writing"></a>

### Writing

How fast it answers, thinking included. For tasks, it is the average over all the answers of a run. In the summary,
"60K: 50" means 50 tokens per second with 60K tokens already in the conversation.

<a id="wait"></a>

### Wait before the first word

The time to read the whole conversation when nothing is in memory yet. In the speed tables I compute it: tokens to
read, divided by the reading speed. In the tables with several conversations it is timed. The first word is usually the
start of the thinking, not of the answer.

<a id="longer"></a>

### Why it takes longer as the conversation grows

There are two steps.

1. **Reading.** The whole text goes through once. Twice the text, at least twice the wait. At 1,000 tokens per second,
   60K take one minute and 120K take two.
2. **Writing.** Each new token is compared with all the ones before it. The more there are, the longer it takes: the
   speed drops a little.

Reading everything normally happens only once. After that, the engine keeps what it has read and reads only what is
new. The same calculation with real figures is in [ANALYSIS.md](ANALYSIS.md#wait-grows).

<a id="as-received"></a>

### Writing as received

In the runs of some agents: the tokens written, divided by the time of the requests once the wait before each answer is
taken off. It is timed by the agent, network included, so it is not the same measure as "Writing", which the server
reports.

<a id="median"></a>

### Runs, median, range

A run is one complete try. The figure shown is the **median**: the middle value once they are sorted. In parentheses,
the lowest and the highest. No parentheses: a single run, or runs which all gave the same figure. The time of a task
counts everything: reading, writing, commands.

## Settings

A setting in **bold** is the one I keep for this model on this engine. Why is in [ANALYSIS.md](ANALYSIS.md).

<a id="draft"></a>

### Draft and depth

A small model proposes the next tokens, the large one checks them. When it guesses right, time is saved; when it
guesses wrong, time is lost. The **depth** is how many tokens are proposed at a time.

- **DFlash, DFlash2**: a separate small model, made for Muse.
- **MTP**: a part of the model itself, meant for this.
- **ngram-mod**: no small model, the engine copies sequences already seen in the conversation.
- **Read on demand**: a large table of the model stays on the disk and is read only when needed.

<a id="cache"></a>

### Conversation cache

What the engine keeps of what it has already read. It is stored with more or less detail: 16 bits, 8 bits or 4 bits.
Fewer bits take less room, and may cost accuracy.

<a id="effort"></a>

### Thinking effort and limit

The effort tells the model to think little (low) or a lot (high, xhigh) before it answers. The limit is the number of
thinking tokens I ask it not to exceed. "-": no such setting.

<a id="cost"></a>

### What it costs

In the summary: the most memory the model server took with the setting shown, on the graphics card and in the PC.
"Whole PC" counts every program running; I give it when the server alone was not measured.

<a id="spill"></a>

### On the card, shared memory, spilled

"On the card": the graphics memory taken by the model server, not counting the desktop. "Shared memory": what the card
borrows from the PC's memory, which is much slower. A little is normal, and the normal amount depends on the model and
the engine.

I write **spilled** when it is more than 0.5 GiB above the lowest value seen with this model and this engine. It is a
plain rule: a model measured with a single setting cannot be marked.

## Tasks and checks

<a id="solved"></a>

### Solved

All the hidden tests pass, and the model never saw them. "2/3": two runs solved out of three. There is no half success,
but I give the number of tests passed at each run.

<a id="checks"></a>

### Accuracy checks

Questions whose answer I know, asked in a conversation which is already filled.

- **Markers**: I hide codes in the text and ask for them later.
- **Exact copy**: I ask for a block seen earlier, and compare character by character. Refusals are not counted.
- **Well-formed tool call**: the model asks the agent for an action in the right format. When it is malformed, the
  agent sees only text and stops.

<a id="turns"></a>

### Several conversations in turn

Only one answers at a time, and I come back to one I had left. "Stored": the engine keeps it in the PC's memory and
picks it up again. "Not stored": it forgets it and reads everything again.

<a id="together"></a>

### Two conversations at once

The server has two slots, and each gets half of the window. Three measurements: one conversation alone, the total when
both are writing, and the speed of one while the other has a long text read.

<a id="older"></a>

### Older tests

Tests made with another launcher, another engine version or other settings. I keep them apart and never add them to the
others. The "What differs" column tells why.

## Cells without a figure

| Cell | Meaning |
|---|---|
| not measured | I did not try it, or the figure was not recorded |
| not run | The task was not run with this setting |
| does not fit in the window | The conversation would be larger than the window |
| from my notes | I no longer have the raw file, only my report |
| cut at 90 min | The time limit stopped the run |
| stopped by my memory guard | My own safety stop: it ends a test when less than 8 GiB of PC memory is free |
| slowed server | The server was slow during this run: the time is not typical |
