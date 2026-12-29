"""Download Health Canada's Licensed Natural Health Products Database (LNHPD) through its public API.

Four tables, as the API returns them, to data/lnhpd/raw/<DATE>/:

- productlicence.json         every product name and licence, one request
- productpurpose.jsonl        recommended uses          (164,311 rows on 2026-12-12)
- productrisk.jsonl           cautions and warnings     (265,186 rows)
- medicinalingredient.jsonl   medicinal ingredients     (836,045 rows)

The last three come 100 rows a page (a `limit` parameter is ignored), one page a line: {"page", "total", "data"}.
One connection, one request at a time, about 8 hours. A rerun resumes after the last whole page. Non-medicinal
ingredients are left out: the API gives them only per product. Emails when done or stopped. From the repo root:

    tmux new-session -d -s lnhpd ".venv/bin/python docs/lnhpd-download.py >> data/lnhpd/raw/2026-12-12/run.log 2>&1"
"""

import json
import logging
import sys
import time
import traceback
import urllib.request
from pathlib import Path

sys.path.insert(0, ".")
from engine.notify import notify  # noqa: E402

API = "https://health-products.canada.ca/api/natural-licences"
OUT = Path("data/lnhpd/raw/2026-12-12")
PAUSE_S = 0.1
TRIES = 8  # waits of 5 s, 10 s, ... up to 5 minutes between them


def fetch(url, timeout):
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return json.load(response)
        except (OSError, ValueError) as exc:  # URLError, timeouts and a cut-off body
            if attempt == TRIES - 1:
                raise
            wait = min(5 * 2**attempt, 300)
            logging.warning("%s: %r, again in %d s", url, exc, wait)
            time.sleep(wait)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "productlicence.json"
    if not path.exists():
        rows = fetch(f"{API}/productlicence/?lang=en&type=json", 600)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        tmp.rename(path)

    summary = []
    for table in ("productpurpose", "productrisk", "medicinalingredient"):
        path = OUT / f"{table}.jsonl"
        # Resume after the last whole line; a line cut off by a stop is dropped.
        page = rows = 0
        if path.exists():
            whole = 0
            with open(path, "rb") as f:
                for line in f:
                    if not line.endswith(b"\n"):
                        break
                    whole += len(line)
                    done = json.loads(line)
                    page, rows = done["page"], rows + len(done["data"])
            with open(path, "rb+") as f:
                f.truncate(whole)
        started, first = time.time(), page
        with open(path, "a", encoding="utf-8") as f:
            while True:
                got = fetch(f"{API}/{table}/?lang=en&type=json&page={page + 1}", 120)
                total = got["metadata"]["pagination"]["total"]
                if got["data"]:
                    page += 1
                    rows += len(got["data"])
                    f.write(json.dumps({"page": page, "total": total, "data": got["data"]}, ensure_ascii=False) + "\n")
                    f.flush()
                if not got["data"] or not got["metadata"]["pagination"]["next"]:
                    break
                if page % 100 == 0:
                    left = (total / 100 - page) * (time.time() - started) / (page - first)
                    logging.info("%s: page %d, %d of %d rows, about %d min left", table, page, rows, total, left / 60)
                time.sleep(PAUSE_S)
        summary.append(f"{table}: {rows} rows, the API says {total}" + ("" if rows == total else "  <-- DIFFER"))
        logging.info(summary[-1])
    notify("LNHPD download finished", "\n".join(summary))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        main()
    except BaseException as e:
        notify("LNHPD download stopped", "".join(traceback.format_exception(e))[-3000:])
        raise
