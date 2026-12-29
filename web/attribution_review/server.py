"""The attribution review's server: the user answers spec 0014's label question, blind, case by case.

A frontend beside `engine/` (ADR 0002 §1) with no workflow logic: it serves the page, hands out
`review/cases.json` (built by `docs/spec-0014-review-cases.py`) with the answers saved so far, and
writes each answer to `review/reviews.json`. Qwen's answer and Claude's reading go to the page too; the
page shows them only once the case is answered.

    .venv/bin/python web/attribution_review/server.py [--port 8767] [--review DIR]

`--review` serves another folder of cases in the same layout: the NHP products of spec 0010 Q21 are in
`data/nhp_attribution_check/review` (built by `docs/spec-0010-check-review-cases.py`).

It listens on 127.0.0.1 only; VSCode forwards the port from the SSH box.
"""

from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REVIEW = Path("data/dsld/runs/full214780-r4-2610131822-0/attribution_check/review")
PAGE = Path(__file__).resolve().parent / "index.html"
PROMPT = Path("engine/repositories/prompts/attribution_check/prompt.md")
ANSWERS = ("yes", "no", "unsure")


def start(port: int = 8767, review: Path = REVIEW) -> ThreadingHTTPServer:
    """Serve the page on `127.0.0.1:port` from a daemon thread, with the cases in `review`; returns the server."""
    cases = json.loads((review / "cases.json").read_text(encoding="utf-8"))["cases"]
    by_id = {c["case_id"]: c for c in cases}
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
                self._json(200, {"cases": cases, "saved": saved, "rules": PROMPT.read_text(encoding="utf-8")})
            else:
                self._json(404, {"error": f"no {self.path}"})

        def do_POST(self) -> None:
            if self.path != "/api/review":
                self._json(404, {"error": f"no {self.path}"})
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                case_id, answer, note = body["case_id"], body["answer"], str(body.get("note", ""))
                if case_id not in by_id or answer not in ANSWERS:
                    raise ValueError(f"unknown case {case_id!r} or answer {answer!r}")
            except (ValueError, KeyError, TypeError) as exc:
                self._json(400, {"error": f"malformed review: {exc}"})
                return
            entry = {"answer": answer, "note": note, "dsld_id": by_id[case_id]["dsld_id"],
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
    parser = argparse.ArgumentParser(description="Serve the spec 0014 attribution review.")
    parser.add_argument("--port", type=int, default=8767)
    parser.add_argument("--review", type=Path, default=REVIEW)
    args = parser.parse_args()
    server = start(args.port, args.review)
    print(f"attribution review on http://127.0.0.1:{args.port}  (Ctrl-C stops)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        server.shutdown()
