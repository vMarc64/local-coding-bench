"""A model server without any model: it answers Anthropic's /v1/messages with scripted turns, the way llama.cpp
shapes them, and keeps every request. Used by `bench.py dry-run` and the tests."""
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def text(value):
    return {"type": "text", "text": value}


def thinking(value):
    return {"type": "thinking", "thinking": value}


def call(tool, **arguments):
    return {"type": "tool_use", "name": tool, "input": arguments}


class FakeServer:
    """`script`: one list of blocks per answer of the main conversation. The turn is the number of assistant
    messages already in the request, so a request sent again gets the same answer."""

    def __init__(self, script, input_tokens=None):
        self.script, self.requests, self.input_tokens = script, [], input_tokens
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *args):
                pass

            def send(self, status, body, kind="application/json"):
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)

            def do_HEAD(self):
                outer.requests.append({"method": "HEAD", "path": self.path, "headers": dict(self.headers), "body": {}})
                self.send(200, b"")

            def do_GET(self):
                outer.requests.append({"method": "GET", "path": self.path, "headers": dict(self.headers), "body": {}})
                self.send(404, b"{}")

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                body = json.loads(raw or b"{}")
                outer.requests.append({"method": "POST", "path": self.path, "headers": dict(self.headers),
                                       "body": body, "bytes": len(raw)})
                path = self.path.split("?")[0]
                if path == "/v1/messages/count_tokens":
                    return self.send(200, json.dumps({"input_tokens": len(raw) // 4}).encode())
                if path != "/v1/messages":
                    return self.send(404, b"{}")
                outer.answer(self, body, len(raw))

        class Server(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request, client_address):
                pass  # a client which hangs up is not news

        self.http = Server(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self):
        self.http.shutdown()
        self.http.server_close()

    def answer(self, handler, body, size):
        main = bool(body.get("tools"))  # a side request (a title, a summary) has no tools
        turn = sum(m.get("role") == "assistant" for m in body.get("messages", []))
        blocks = self.script[min(turn, len(self.script) - 1)] if main else [text("ok")]
        messages = body.get("messages") or [{}]
        if "<summary>" in json.dumps(messages[-1].get("content")):  # asked to compact the conversation
            blocks = [text("<summary>The calls asked for were made.</summary>")]
        blocks = [{**b, "id": "toolu_" + uuid.uuid4().hex[:16]} if b["type"] == "tool_use" else b for b in blocks]
        stop = "tool_use" if any(b["type"] == "tool_use" for b in blocks) else "end_turn"
        read = self.input_tokens(turn) if self.input_tokens and main else size // 4
        written = max(1, len(json.dumps(blocks)) // 4)
        message = {"id": "msg_" + uuid.uuid4().hex[:16], "type": "message", "role": "assistant",
                   "model": body.get("model"), "stop_reason": None, "stop_sequence": None, "content": [],
                   "usage": {"input_tokens": read, "cache_read_input_tokens": 0, "output_tokens": 0}}
        if not body.get("stream"):
            done = {**message, "content": blocks, "stop_reason": stop}
            done["usage"] = {**message["usage"], "output_tokens": written}
            return handler.send(200, json.dumps(done).encode())
        events = [("message_start", {"message": message})]
        for i, block in enumerate(blocks):
            kind = block["type"]
            if kind == "text":
                start, deltas = {"type": "text", "text": ""}, [{"type": "text_delta", "text": block["text"]}]
            elif kind == "thinking":
                start = {"type": "thinking", "thinking": ""}
                deltas = [{"type": "thinking_delta", "thinking": block["thinking"]},
                          {"type": "signature_delta", "signature": ""}]
            else:
                start = {"type": "tool_use", "id": block["id"], "name": block["name"]}
                deltas = [{"type": "input_json_delta", "partial_json": json.dumps(block["input"])}]
            events.append(("content_block_start", {"index": i, "content_block": start}))
            events += [("content_block_delta", {"index": i, "delta": d}) for d in deltas]
            events.append(("content_block_stop", {"index": i}))
        events.append(("message_delta", {"delta": {"stop_reason": stop, "stop_sequence": None},
                                         "usage": {"output_tokens": written}}))
        events.append(("message_stop", {}))
        stream = "".join(f"event: {name}\ndata: {json.dumps({'type': name, **data})}\n\n" for name, data in events)
        handler.send(200, stream.encode(), "text/event-stream")
