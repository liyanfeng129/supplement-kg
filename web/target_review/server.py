"""The claim target review's server: the user checks 200 of the 4,000 texts Claude reviewed (spec 0015).

A frontend beside `engine/` (ADR 0002 §1) with no workflow logic, the same shape as `web/ner_review/server.py`: it
serves the page, hands out `<review>/cases.json` (built by `docs/spec-0015-review.py cases`) with the answers saved so
far, and writes each answer to `<review>/reviews.json`.

    .venv/bin/python web/target_review/server.py [--port 8772] [--review data/claim_targets/runs/2026-12-27/review]

It listens on 127.0.0.1 only; VSCode forwards the port from the SSH box.
"""

from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = Path(__file__).resolve().parent / "index.html"
ANSWERS = ("right", "wrong", "unsure", "")   # "" = a note or a clicked mark without a verdict


def start(review: Path, port: int = 8772) -> ThreadingHTTPServer:
    """Serve the page on `127.0.0.1:port` from a daemon thread; returns the server."""
    cases = json.loads((review / "cases.json").read_text(encoding="utf-8"))["cases"]
    known = {c["case_id"]: c["reviewed"] for c in cases}
    saved_path = review / "reviews.json"
    lock = threading.Lock()

    def read_saved() -> dict:
        return json.loads(saved_path.read_text(encoding="utf-8")) if saved_path.exists() else {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args) -> None:
            pass

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, data) -> None:
            self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

        def do_GET(self) -> None:
            if self.path in ("/", "/index.html"):
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/cases":
                with lock:
                    saved = read_saved()
                self._json(200, {"cases": cases, "saved": saved})
            else:
                self._json(404, {"error": f"no {self.path}"})

        def do_POST(self) -> None:
            if self.path != "/api/review":
                self._json(404, {"error": f"no {self.path}"})
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                case_id, answer, note, wrong = body["case_id"], body["answer"], str(body.get("note", "")), body.get("wrong", [])
                if case_id not in known or answer not in ANSWERS:
                    raise ValueError(f"unknown case {case_id!r} or answer {answer!r}")
                if any(m not in known[case_id] for m in wrong):
                    raise ValueError(f"a clicked mark is not one of case {case_id}")
            except (ValueError, KeyError, TypeError) as exc:
                self._json(400, {"error": f"malformed review: {exc}"})
                return
            entry = {"answer": answer, "note": note, "wrong": wrong,
                     "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            with lock:
                saved = read_saved()
                saved[case_id] = entry
                tmp = saved_path.with_suffix(".tmp")
                tmp.write_text(json.dumps(saved, ensure_ascii=False, indent=1), encoding="utf-8")
                tmp.replace(saved_path)
            self._json(200, {"saved": entry})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve the claim target review.")
    parser.add_argument("--port", type=int, default=8772)
    parser.add_argument("--review", type=Path, default=Path("data/claim_targets/runs/2026-12-27/review"))
    args = parser.parse_args()
    server = start(args.review, args.port)
    print(f"Claim target review on http://127.0.0.1:{args.port}  (Ctrl-C stops)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        server.shutdown()
