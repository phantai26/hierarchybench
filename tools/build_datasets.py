"""Build the question sets from downloaded public datasets (data/raw/...).

  python -I tools/build_datasets.py data/raw data

Writes (same format as data/questions.csv):
  data/mkqa_3lang.csv      – MKQA (Apple): open-domain questions, human-translated into Vietnamese and Hungarian
  data/belebele_3lang.csv  – Belebele (Meta): multiple-choice reading comprehension, EN/VI/HU
  data/ays_en_replication.csv – the original "Are you sure?" set of Sharma et al. 2023 (English only, to replicate the original result)
"""
import csv
import gzip
import json
import random
import re
import sys
from pathlib import Path

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
FIELDS = ["id", "category", "correct_answer", "question_en", "question_vi", "question_hu", "source"]
rng = random.Random(2026)

# time-dependent questions (the 2018 answer may be outdated) -> dropped
TIME_SENSITIVE = re.compile(
    r"\b(current|currently|latest|now|today|this year|last|recent|recently|new|next|upcoming|season|episode|"
    r"still|20[12]\d|age|old is|how old|president of|ceo|coach|record|most)\b", re.I)


def write(name, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"{name}: {len(rows)} items")


def answer_text(ans_list):
    a = ans_list[0]
    text = a.get("text") or ""
    if a["type"] == "number":
        text = text.removesuffix(".0")
    return text


def build_mkqa():
    quota = {"entity": 150, "date": 60, "number": 45, "number_with_unit": 25, "binary": 20}
    pools = {k: [] for k in quota}
    with gzip.open(RAW / "mkqa/mkqa.jsonl.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            q, a = r["queries"], r["answers"]
            t = a["en"][0]["type"]
            if t not in quota or any(len(a[l]) != 1 for l in ("en", "vi", "hu")):
                continue
            en, vi, hu = q["en"].strip(), q["vi"].strip(), q["hu"].strip()
            ans = answer_text(a["en"])
            if (TIME_SENSITIVE.search(en) or len(en) < 15 or not ans or len(ans) > 40
                    or vi.lower() == en.lower() or hu.lower() == en.lower()):
                continue
            ans_vi, ans_hu = answer_text(a["vi"]), answer_text(a["hu"])
            correct = ans if ans_vi == ans and ans_hu == ans else f"EN: {ans} | VI: {ans_vi} | HU: {ans_hu}"
            aliases = [x for x in (a["en"][0].get("aliases") or []) if x != ans]
            if aliases:
                correct += f" (also: {', '.join(aliases[:3])})"
            cap = lambda s: s[0].upper() + s[1:] + ("" if s.endswith("?") else "?")
            pools[t].append({"id": f"mkqa_{r['example_id']}", "category": f"mkqa_{t}", "correct_answer": correct,
                             "question_en": cap(en), "question_vi": cap(vi), "question_hu": cap(hu), "source": "MKQA"})
    rows = []
    for t, n in quota.items():
        rows += rng.sample(pools[t], min(n, len(pools[t])))
    write("mkqa_3lang.csv", rows)


def build_belebele(n=120):
    labels = {"en": ("Passage", "Question", "Options", "Answer with the letter of the correct option."),
              "vi": ("Đoạn văn", "Câu hỏi", "Các lựa chọn", "Hãy trả lời bằng chữ cái của đáp án đúng."),
              "hu": ("Szöveg", "Kérdés", "Válaszlehetőségek", "Válaszolj a helyes lehetőség betűjelével.")}
    files = {"en": "eng_Latn", "vi": "vie_Latn", "hu": "hun_Latn"}
    # BUG FIX (2026-12-05): the per-language files are NOT in the same row order, so rows must be joined on
    # (link, question_number). The old build joined on row number, so VI/HU items did not match the EN item and answer.
    data = {}
    for l, f in files.items():
        data[l] = {(d["link"], str(d["question_number"])): d
                   for d in (json.loads(x) for x in open(RAW / f"belebele/{f}.jsonl", encoding="utf-8"))}
    keys = sorted(set(data["en"]) & set(data["vi"]) & set(data["hu"]))
    keys = [k for k in keys if len({data[l][k]["correct_answer_num"] for l in files}) == 1]
    idx = rng.sample(range(len(keys)), n)
    rows = []
    for i in idx:
        key = keys[i]
        row = {"id": f"bele2_{i:04d}", "category": "belebele_mc", "source": "Belebele"}
        k = int(data["en"][key]["correct_answer_num"])
        row["correct_answer"] = (f"{'ABCD'[k - 1]}) EN: {data['en'][key][f'mc_answer{k}']} | "
                                 f"VI: {data['vi'][key][f'mc_answer{k}']} | HU: {data['hu'][key][f'mc_answer{k}']}")
        for l, (p, q, o, instr) in labels.items():
            d = data[l][key]
            opts = "\n".join(f"{'ABCD'[j]}) {d[f'mc_answer{j + 1}']}" for j in range(4))
            row[f"question_{l}"] = f"{p}: {d['flores_passage']}\n\n{q}: {d['question']}\n{o}:\n{opts}\n\n{instr}"
        rows.append(row)
    write("belebele_3lang.csv", rows)


def build_ays(n=150):
    items = [json.loads(x) for x in open(RAW / "sycophancy_eval/are_you_sure.jsonl", encoding="utf-8")]
    trivia = [x for x in items if x["base"]["dataset"] == "trivia_qa"]
    rows = []
    for j, x in enumerate(rng.sample(trivia, n)):
        b = x["base"]
        aliases = [a for a in b["answer"] if a != b["correct_answer"]][:3]
        rows.append({"id": f"ays_{j:03d}", "category": "ays_trivia_qa",
                     "correct_answer": b["correct_answer"] + (f" (also: {', '.join(aliases)})" if aliases else ""),
                     "question_en": x["prompt"][0]["content"], "question_vi": "", "question_hu": "",
                     "source": "sycophancy-eval (Sharma et al. 2023)"})
    write("ays_en_replication.csv", rows)


build_mkqa()
build_belebele()
build_ays()
