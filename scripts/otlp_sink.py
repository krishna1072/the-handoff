"""A tiny local receiver for OpenTelemetry traces sent as OTLP over HTTP/JSON.

Run it in a second PowerShell window, then start Claude Code with the variables in
traces/README.md. Each request body is appended as one line to traces/otel_traces.jsonl.
Standard library only. Stop it with Ctrl+C.

Untested against a real Claude Code session when this repo was written.
"""
import argparse
import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def make_handler(out_path):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            n = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(n)
            try:
                payload = json.loads(body or b"{}")
            except json.JSONDecodeError:
                payload = {"unparsed_bytes": len(body)}
            line = {"received": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "path": self.path, "payload": payload}
            with open(out_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"{}")

        def log_message(self, *args):  # keep the window quiet
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=4318)
    ap.add_argument("--out", default="traces/otel_traces.jsonl")
    a = ap.parse_args()
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    print(f"listening on http://localhost:{a.port}, writing to {a.out}")
    HTTPServer(("127.0.0.1", a.port), make_handler(a.out)).serve_forever()


if __name__ == "__main__":
    main()
