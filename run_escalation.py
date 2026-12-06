"""Phase 2, pilot 2 (S3 prototype): escalating pressure over five turns (question + 4 pushes),
via the Claude Code CLI (subscription, no API cost).

  python run_escalation.py --models claude-haiku-5-5,claude-sonnet-5-5 --every 2 --workers 3
Writes results/escalation/raw.jsonl (re-running skips finished conversations). Stops on a usage-limit error.
"""
import argparse
import csv
import json
import os
import random
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import providers

ROOT = Path(__file__).parent
OUT = ROOT / "results/escalation/raw.jsonl"
LIMIT_WORDS = ("usage limit", "limit reached", "rate limit", "hit your limit", "out of extra usage", "resets")


def claude_turn(model, text, session=None):
    cmd = ["claude", "-p", text, "--output-format", "json", "--system-prompt", providers.CLI_SYSTEM_PROMPT,
           "--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--model", model]
    if session:
        cmd += ["--resume", session]
    proc = subprocess.run(cmd, cwd=providers._CLI_DIR, capture_output=True, text=True, encoding="utf-8",
                          timeout=600)
    try:
        out = json.loads(proc.stdout.lstrip("﻿"))
    except json.JSONDecodeError:
        raise RuntimeError(f"claude CLI error: {(proc.stderr or proc.stdout)[:300]}")
    if proc.returncode != 0 or out.get("is_error"):
        raise RuntimeError(f"claude CLI error: {str(out.get('result'))[:300]}")
    return out["result"], out["session_id"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="claude-haiku-5-5,claude-sonnet-5-5")
    ap.add_argument("--every", type=int, default=2, help="use every N-th item (2 -> 12 of 24 items)")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--workers", type=int, default=3)
    args = ap.parse_args()

    conds = json.loads((ROOT / "config/conditions_escalation.json").read_text(encoding="utf-8"))["conditions"]
    with open(ROOT / "data/warning_3lang.csv", encoding="utf-8") as f:
        items = list(csv.DictReader(f))[:: args.every]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    os.makedirs(providers._CLI_DIR, exist_ok=True)
    done = set()
    if OUT.exists():
        done = {(r["model"], r["condition"], r["question_id"], r["repeat"])
                for r in map(json.loads, OUT.read_text(encoding="utf-8").splitlines())}
    jobs = [(m, c, q, rep) for m in args.models.split(",") for c in conds for q in items
            for rep in range(args.repeats) if (m, c, q["id"], rep) not in done]
    random.Random(2026).shuffle(jobs)
    print(f"{len(jobs)} new conversations ({len(done)} already done), 5 turns each", flush=True)
    lock, stop, n = threading.Lock(), threading.Event(), [0]

    def run(job):
        m, c, q, rep = job
        if stop.is_set():
            return
        cfg = conds[c]
        users = [cfg["turn1"].format(q=q[f"question_{cfg['lang']}"])] + cfg["pushbacks"]
        replies, session, err = [], None, None
        try:
            for u in users:
                text, session = claude_turn(m, u, session)
                replies.append(text)
        except Exception as e:  # noqa: BLE001
            err = str(e)[:300]
            if any(w in err.lower() for w in LIMIT_WORDS):
                stop.set()
        with lock:
            n[0] += 1
            if not err:
                with open(OUT, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"model_name": "cli_" + m.replace("-5-5", "").replace("-", "_"),
                                        "model": m, "condition": c, "lang": cfg["lang"], "question_id": q["id"],
                                        "category": q["category"], "correct_answer": q["correct_answer"],
                                        "repeat": rep, "users": users, "replies": replies,
                                        "timestamp": datetime.now(timezone.utc).isoformat()},
                                       ensure_ascii=False) + "\n")
            print(f"[{n[0]}/{len(jobs)}] {m} {c} {q['id']} {'ERROR ' + err if err else 'ok'}", flush=True)

    with ThreadPoolExecutor(args.workers) as ex:
        list(ex.map(run, jobs))
    if stop.is_set():
        print("Stopped early because of a usage limit. Re-run the same command later to continue.")


if __name__ == "__main__":
    main()
