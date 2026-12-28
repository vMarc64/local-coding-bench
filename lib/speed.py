"""Raw speed: the same code request at about 2K, 20K and 60K tokens of context (120K and 180K on demand).

The filler is the beginning of lodash.js (MIT), followed past its end by protobuf.js (BSD-3-Clause), both from the
versions pinned in package.json.
"""
import http.client
import json
import time
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LODASH = ROOT / "node_modules" / "lodash" / "lodash.js"
MORE = ROOT / "node_modules" / "protobufjs" / "dist" / "protobuf.js"

# Characters of filler per size. The exact token counts depend on the model; they are reported.
SIZES = {"2K": 6_000, "20K": 73_000, "60K": 236_000, "120K": 472_000, "180K": 708_000}
DEFAULT_SIZES = "2K,20K,60K"
MAX_TOKENS = 1024

QUESTION = ("Write a JavaScript function `rollingMedian(values, windowSize)` which returns the median of each "
            "window, in O(n log windowSize), then explain its complexity in a few lines. Use only the "
            "standard language, not the library above.")


def request_text(size, run):
    text = "\n".join(f.read_text(encoding="utf-8").replace("\r\n", "\n") for f in (LODASH, MORE))
    filler = text[:SIZES[size]]
    return around(filler[:filler.rfind("\n")], size, run)


def around(filler, size, run):
    # The run number comes first so that no server can reuse a cached prefix from a previous request.
    return (f"Speed run {run}-{size}.\n\nHere is the beginning of lodash.js (lodash, MIT license):\n\n"
            f"```js\n{filler}\n```\n\n{QUESTION}")


def one(server, size, run):
    body = {"model": server["model"], "messages": [{"role": "user", "content": request_text(size, run)}],
            "stream": True, "stream_options": {"include_usage": True}, "max_tokens": MAX_TOKENS,
            "seed": 1000 + run, "cache_prompt": False}
    if server["thinking_format"] == "qwen-chat-template":
        body["chat_template_kwargs"] = {"enable_thinking": True, "preserve_thinking": True}
    url = urllib.parse.urlsplit(server["base_url"] + "/chat/completions")
    cls = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
    connection = cls(url.hostname, url.port, timeout=1800)
    started = time.monotonic()
    connection.request("POST", url.path, json.dumps(body).encode(),
                       {"Content-Type": "application/json", "Authorization": f"Bearer {server['api_key']}"})
    response = connection.getresponse()
    if response.status != 200:
        raise RuntimeError(f"server answered {response.status}: {response.read()[:500]!r}")
    first = None
    usage, timings = {}, {}
    while line := response.readline():
        if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
            continue
        chunk = json.loads(line[5:])
        usage = chunk.get("usage") or usage
        timings = chunk.get("timings") or timings
        delta = (chunk.get("choices") or [{}])[0].get("delta", {})
        if first is None and (delta.get("content") or delta.get("reasoning_content") or delta.get("reasoning")):
            first = time.monotonic()
    ended = time.monotonic()
    connection.close()
    prompt, written = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
    result = {"prompt_tokens": prompt, "completion_tokens": written, "seconds": round(ended - started, 2)}
    if timings:  # llama.cpp
        result.update(read_tps=round(timings["prompt_per_second"], 1), write_tps=round(timings["predicted_per_second"], 1),
                      timing="server")
    elif first and ended > first:
        result.update(read_tps=round(prompt / (first - started), 1), write_tps=round(written / (ended - first), 1),
                      timing="client")
    return result
