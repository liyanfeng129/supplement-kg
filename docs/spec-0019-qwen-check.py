"""Spec 0019 Q-A: Qwen drops the non-claims the cleaning rules leave.

Qwen sees the section and the sentence, one at a time, and answers claim, not_claim or unsure
(`docs/spec-0019-qwen-prompt.md`); only `not_claim` is dropped. A sentence on the reviewed list is never sent.

`run` and `report` test it on the claims Claude read on 2026-12-19 that the rules neither drop, join nor split
(`docs/spec-0019-nhp-cleaning-check.py --cases`): `drawn` are the random 3,000, `same product` the other claims of
products with a claim that was not ok. What counts is how many kept claims are none, then how many real ones are lost.

`full` runs it over every sentence (`docs/spec-0019-nhp-cleaning-check.py --texts` first). Each answer is written to
data/nhp_attribution_check/qwen_claim/full/ as it arrives. Stop it at any time; the same command goes on with the
sentences that have no valid answer yet. Emails when done or on an error. About 9 hours; run it detached:

    tmux new-session -d -s qwen-full '.venv/bin/python docs/spec-0019-qwen-check.py full \
        >> data/nhp_attribution_check/qwen_claim/full/run.log 2>&1'
"""

import collections
import hashlib
import json
import logging
import os
import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, ".")
from engine.controllers.qwen_controller import QwenController  # noqa: E402
from engine.models.base_model import Check, Prompt  # noqa: E402
from engine.notify import notify  # noqa: E402

OUT = Path("data/nhp_attribution_check/qwen_claim")
FULL = OUT / "full"
SYSTEM = Path("docs/spec-0019-qwen-prompt.md").read_text(encoding="utf-8").strip()
SHA = hashlib.sha256(SYSTEM.encode()).hexdigest()[:16]
KEPT = {"drawn": (2887, 67), "same product": (3094, 163)}    # claims, non-claims after the rules, reviewed list included
ANSWER = re.compile(r"\s*`?answer\s*:\s*`?(claim|not_claim|unsure)`?\s*\.?\s*", re.I)
CHECKS = (Check("closed", lambda p, g: ANSWER.fullmatch(g.text) is not None,
                "Answer with one line only: `answer: claim`, `answer: not_claim` or `answer: unsure`."),)


def read_lines(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def ask(texts, path):
    """Ask Qwen each (kind, text) that has no valid answer in `path` yet, adding each answer as it arrives."""
    done = set()
    if path.exists():
        data = path.read_bytes()
        whole = data[:data.rfind(b"\n") + 1]                               # a kill can cut the last line short
        if len(whole) < len(data):
            os.truncate(path, len(whole))
        done = {(r["kind"], r["text"]) for r in map(json.loads, whole.split(b"\n")[:-1]) if r["answer"]}
    todo = [(k, Prompt(system=SYSTEM, user=f"Listed under: {k[0].capitalize()}\nSentence: {k[1]}", stop=("<|im_end|>",),
                       max_tokens=16)) for k in texts if k not in done]
    logging.info("%d sentences, %d answered already, %d to do", len(done) + len(todo), len(done), len(todo))
    if not todo:
        return
    controller = QwenController()
    try:
        with open(path, "a", encoding="utf-8") as f:
            for (kind, text), o in controller.stream(todo, checks=CHECKS, total=len(todo), n_already_done=len(done),
                                                     parse=lambda t: {"answer": ANSWER.fullmatch(t).group(1).lower()}):
                f.write(json.dumps({"kind": kind, "text": text, "answer": o.parsed["answer"] if o.ok else None,
                                    "sha": SHA}, ensure_ascii=False) + "\n")
                f.flush()
    finally:
        controller.close()


def run():
    ask(dict.fromkeys((c["kind"], c["text"]) for c in read_lines(OUT / "cases.jsonl")), OUT / f"qwen_all_{SHA}.jsonl")


def report():
    cases = read_lines(OUT / "cases.jsonl")
    said = {(r["kind"], r["text"]): r["answer"] for r in read_lines(OUT / f"qwen_all_{SHA}.jsonl")}
    drop = [said.get((c["kind"], c["text"])) == "not_claim" for c in cases]
    print(f"prompt {SHA}: {len(cases)} claims, {len(said)} texts, answers {dict(collections.Counter(said.values()))}")
    for read, (n, n_non) in KEPT.items():
        hit = [c["claim"] for c, x in zip(cases, drop) if x and c["read"] == read]
        lost, found = sum(hit), len(hit) - sum(hit)
        kept, non = n - len(hit), n_non - found
        print(f"  {read:12}: kept non-claims {n_non} of {n} ({n_non / n:.2%}) -> {non} of {kept} ({non / kept:.2%}) | "
              f"real claims lost {lost} of {n - n_non} ({lost / (n - n_non):.1%})")
    for title, claim, dropped in (("real claims lost", True, True), ("non-claims kept", False, False)):
        print(f"\n{title}:")
        for c, x in zip(cases, drop):
            if c["claim"] == claim and x == dropped:
                print(f"- [{c['read']} | {c['kind']} {c['screen']}] {c['text'][:170]}")


def full():
    texts = {(t["kind"], t["text"]): t["ids"] for t in read_lines(FULL / "texts.jsonl")}
    path = FULL / f"answers_{SHA}.jsonl"
    ask(texts, path)
    last = {(r["kind"], r["text"]): r["answer"] for r in read_lines(path)}  # a sentence asked again: its last answer
    said = {k: last[k] for k in texts}
    n = collections.Counter(said.values())
    claims = sum(len(texts[k]) for k, answer in said.items() if answer == "not_claim")
    summary = (f"{len(said)} sentences read: {n['claim']} claim, {n['not_claim']} not_claim, {n['unsure']} unsure, "
               f"{n[None]} without a valid answer (kept). not_claim drops {claims} of "
               f"{sum(map(len, texts.values()))} claims.")
    logging.info(summary)
    notify("spec 0019 Qwen full run finished", summary)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    try:
        {"run": run, "report": report, "full": full}[sys.argv[1]]()
    except Exception:
        if sys.argv[1] == "full":
            notify("spec 0019 Qwen full run stopped", traceback.format_exc()[-3000:])
        raise
