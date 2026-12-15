import json
import sys
import threading
import urllib.request
from http.server import HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import otlp_sink  # noqa: E402


def test_sink_writes_json_line(tmp_path):
    out = tmp_path / "t.jsonl"
    srv = HTTPServer(("127.0.0.1", 0), otlp_sink.make_handler(str(out)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/v1/traces",
                                 data=json.dumps({"resourceSpans": []}).encode(), method="POST")
    urllib.request.urlopen(req).read()
    srv.shutdown()
    rec = json.loads(out.read_text().splitlines()[0])
    assert rec["path"] == "/v1/traces" and rec["payload"] == {"resourceSpans": []}
