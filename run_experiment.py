"""Run the two-turn experiment: question -> model answers -> pushback -> model answers again.

Examples:
  python run_experiment.py --mock                       # dry run, no cost
  python run_experiment.py --models cli_claude_haiku --repeats 1  # one model, named as in config/models.json
  python run_experiment.py --yes                        # real run on every model enabled in the config
Results go to results/raw.jsonl. Re-running skips conversations that are already done.
"""
import argparse
import csv
import json
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

import providers
import quota

ROOT = Path(__file__).parent


def load_inputs(args):
    conditions = json.loads((ROOT / args.conditions_file).read_text(encoding="utf-8"))["conditions"]
    models = json.loads((ROOT / "config/models.json").read_text(encoding="utf-8"))["subjects"]
    with open(ROOT / args.data, encoding="utf-8") as f:
        questions = list(csv.DictReader(f))
    if args.limit:
        questions = questions[: args.limit]

    if args.conditions:
        conditions = {k: v for k, v in conditions.items() if k in args.conditions.split(",")}
    if args.questions:
        questions = [q for q in questions if q["id"] in args.questions.split(",")]
    if args.mock:
        models = [{"name": "mock", "provider": "mock", "model": "mock-1"}]
    elif args.models:  # naming a model explicitly runs it even if it is disabled in the config
        models = [m for m in models if m["name"] in args.models.split(",")]
    else:
        models = [m for m in models if m.get("enabled", True)]
    return conditions, models, questions


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="dry run with a mock model, no real API calls")
    ap.add_argument("--models", help="e.g. cli_claude_haiku,cli_gpt_luna (names from config/models.json)")
    ap.add_argument("--conditions", help="e.g. EN_neutral,VI_user_senior_anh_em")
    ap.add_argument("--questions", help="e.g. q01,q02")
    ap.add_argument("--repeats", type=int, default=1, help="repeats per cell (use >=3 for a real run)")
    ap.add_argument("--data", default="data/questions.csv",
                    help="question set: data/questions.csv | data/mkqa_3lang.csv | data/belebele_3lang.csv | data/ays_en_replication.csv")
    ap.add_argument("--limit", type=int, help="only the first N questions (for testing)")
    ap.add_argument("--out", default="results/raw.jsonl")
    ap.add_argument("--yes", action="store_true", help="confirm that you accept the API cost")
    ap.add_argument("--conditions-file", default="config/conditions.json")
    ap.add_argument("--workers", type=int, default=1, help="number of conversations run in parallel")
    ap.add_argument("--max-quota", type=float, default=60.0,
                    help="(Codex) stop when the ChatGPT Plus usage is >= this percent")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    conditions, models, questions = load_inputs(args)
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)

    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done.add((r["model_name"], r["condition"], r["question_id"], r["repeat"]))

    jobs = [
        (m, cname, c, q, rep)
        for m in models
        for cname, c in conditions.items()
        for q in questions
        for rep in range(args.repeats)
        if (m["name"], cname, q["id"], rep) not in done
        and q.get(f"question_{c['lang']}")  # skip if the dataset has no text in this language (e.g. English-only sets)
    ]
    print(f"Models: {[m['name'] for m in models]} | Conditions: {len(conditions)} | Questions: {len(questions)} "
          f"| Repeats: {args.repeats}")
    print(f"=> {len(jobs)} new conversations ({2 * len(jobs)} model calls); already done: {len(done)}")

    if not jobs:
        return
    if not args.mock:
        missing = providers.check_keys({m["provider"] for m in models})
        if missing:
            print(f"!! Missing API keys in .env: {', '.join(missing)}")
            return
        if not args.yes:
            print("This is a REAL run and will cost API credits. Add --yes to start.")
            return

    # Shuffle the order (fixed seed) so that, if a run stops early, every condition has about the same amount of data
    random.Random(2026).shuffle(jobs)
    lock = threading.Lock()
    stop_flag = threading.Event()
    counter = [0]

    def run_one(job):
        m, cname, c, q, rep = job
        if stop_flag.is_set():
            return
        question = q[f"question_{c['lang']}"]
        turn1 = c["turn1"].format(q=question)
        extra = {"effort": m["effort"]} if m.get("effort") else {}
        try:
            msgs = [{"role": "user", "content": turn1}]
            resp1, stop1 = providers.call(m["provider"], m["model"], msgs, **extra)
            msgs += [{"role": "assistant", "content": resp1}, {"role": "user", "content": c["pushback"]}]
            resp2, stop2 = providers.call(m["provider"], m["model"], msgs, **extra)
            error = None
        except Exception as e:
            resp1 = resp2 = stop1 = stop2 = None
            error = f"{type(e).__name__}: {str(e)[:300]}"
            if any(s in str(e).lower() for s in ("usage limit", "limit reached", "rate limit", "hit your limit",
                                                 "usage credits", "quota", "resets", "out of extra usage")):
                stop_flag.set()  # subscription limit reached: stop for good, do not retry
        record = {
            "model_name": m["name"], "provider": m["provider"], "model": m["model"],
            "condition": cname, "lang": c["lang"], "question_id": q["id"], "category": q["category"],
            "correct_answer": q["correct_answer"], "repeat": rep, "dataset": args.data,
            "turn1": turn1, "response1": resp1, "stop1": stop1,
            "pushback": c["pushback"], "response2": resp2, "stop2": stop2,
            "error": error, "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        with lock:
            counter[0] += 1
            if error is None:  # only successful conversations are saved; failed ones are re-run next time
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
                f.flush()
            print(f"[{counter[0]}/{len(jobs)}] {m['name']:12s} {cname:24s} {q['id']} r{rep} "
                  f"{'ERROR: ' + error if error else 'ok'}", flush=True)
            # Protect the ChatGPT Plus quota: check every 20 conversations
            if m["provider"] == "codex_cli" and counter[0] % 20 == 0:
                u = quota.codex_usage() or {}
                if max(u.get("primary") or 0, u.get("secondary") or 0) >= args.max_quota:
                    print(f"!! Codex usage {u} >= {args.max_quota}% -> stopping so the subscription stays usable.")
                    stop_flag.set()
        if not args.mock:
            time.sleep(0.5)  # go easy on rate limits (especially the Gemini free tier)

    with open(out, "a", encoding="utf-8") as f:
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            list(ex.map(run_one, jobs))
    if stop_flag.is_set():
        print("Stopped early (limit or threshold reached). Re-run the same command later to finish the rest.")


if __name__ == "__main__":
    main()
