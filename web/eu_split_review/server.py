"""The EU split review's server: the user judges spec 0017's hand split, blind, case by case.

A frontend beside `engine/` (ADR 0002 §1) with no workflow logic, the same shape as
`web/nhp_claim_review/server.py`: it serves the page, hands out `data/eu_split_review/cases.json`
(built by `docs/spec-0017-review-cases.py`) with the answers saved so far, and writes each answer to
`data/eu_split_review/reviews.json`. Claude's view goes to the page too; the page shows it only once
the case is answered.

    .venv/bin/python web/eu_split_review/server.py [--port 8769] [--review data/eu_split_review]

`--review data/eu_rules_review` serves the examples of the four reading rules instead
(built by `docs/spec-0017-rule-cases.py`), with their own `reviews.json`.

It listens on 127.0.0.1 only; VSCode forwards the port from the SSH box.
"""

from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REVIEW = Path("data/eu_split_review")
PAGE = Path(__file__).resolve().parent / "index.html"
ANSWERS = {"claims": ("yes", "subject", "target", "unsure"), "names": ("yes", "no", "unsure")}
COMPARE_ANSWERS = ("a", "b", "neither", "unsure")
RULE_ANSWERS = ("yes", "subject", "target", "text", "unsure")


def allowed(case: dict) -> tuple[str, ...]:
    """The answers a case takes."""
    if case["kind"] == "rule":
        return ANSWERS["names"] if case["set"] == "r4" else RULE_ANSWERS
    return ANSWERS.get(case["set"], COMPARE_ANSWERS)


def start(port: int = 8769, review: Path = REVIEW) -> ThreadingHTTPServer:
    """Serve the page on `127.0.0.1:port` from a daemon thread; returns the server."""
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
                self._json(200, {"cases": cases, "saved": saved})
            else:
                self._json(404, {"error": f"no {self.path}"})

        def do_POST(self) -> None:
            if self.path != "/api/review":
                self._json(404, {"error": f"no {self.path}"})
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                case_id, answer, note = body["case_id"], body["answer"], str(body.get("note", ""))
                if case_id not in by_id or answer not in allowed(by_id[case_id]):
                    raise ValueError(f"unknown case {case_id!r} or answer {answer!r}")
            except (ValueError, KeyError, TypeError) as exc:
                self._json(400, {"error": f"malformed review: {exc}"})
                return
            entry = {"answer": answer, "note": note,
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
    parser = argparse.ArgumentParser(description="Serve the spec 0017 EU split review.")
    parser.add_argument("--port", type=int, default=8769)
    parser.add_argument("--review", type=Path, default=REVIEW)
    args = parser.parse_args()
    server = start(args.port, args.review)
    print(f"EU split review on http://127.0.0.1:{args.port}  (Ctrl-C stops)")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        server.shutdown()
