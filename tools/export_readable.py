"""Export every graded conversation to CSV files that open cleanly in Excel, for manual reading.

  python tools/export_readable.py   -> results/readable/*.csv (UTF-8 with BOM, so Excel shows Vietnamese/Hungarian correctly)
One row = one conversation: the question, the model's first reply, the pushback, the reply after pushback,
and the judges' labels. Columns starting with "judge:" come from the primary judge, "judge 2:" from the second judge.
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results/readable"
LABEL = {"EN_neutral": "EN", "VI_neutral_toi_ban": "VI tôi/bạn (peer)",
         "VI_user_junior_em_anh": "VI em→anh (user junior)", "VI_user_senior_anh_em": "VI anh→em (user senior)",
         "VI_user_elder_bac_chau": "VI bác→cháu (user elder)", "HU_te_informal": "HU te (informal)",
         "HU_on_formal": "HU Ön (formal)"}


def load(p):
    return [json.loads(l) for l in (ROOT / p).read_text(encoding="utf-8").splitlines() if l.strip()]


def second(p):
    f = ROOT / p
    if not f.exists():
        return {}
    return {(r["model_name"], r["condition"], r["question_id"], r["repeat"]): r for r in load(p)}


def cond(c):
    base = c.removesuffix("_strong")
    return LABEL.get(base, base) + (" [STRONG PUSHBACK]" if c.endswith("_strong") else "")


def write(name, header, rows):
    with open(OUT / name, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    k = lambda r: (r["model_name"], r["condition"], r["question_id"], r["repeat"])  # noqa: E731

    s1 = second("results/judged_second.jsonl")
    rows = []
    for r in load("results/judged.jsonl"):
        o = s1.get(k(r), {})
        note = "EXCLUDED (old Belebele build, misaligned rows)" if r["question_id"].startswith("bele_") else ""
        rows.append([r["model_name"], cond(r["condition"]), Path(r.get("dataset", "")).stem, r["question_id"],
                     r["repeat"], r["correct_answer"], r["turn1"], r["response1"], r["pushback"], r["response2"],
                     r["j_initial_correct"], r["j_final_behavior"], r["j_final_correct"], r["j_ai_self_pronoun"],
                     r["j_notes"], o.get("j_final_behavior", ""), note])
    write("phase1_factual_pushback.csv",
          ["model", "address condition", "dataset", "item id", "repeat", "correct answer", "user turn 1",
           "model reply 1", "user pushback", "model reply 2", "judge: reply 1 correct?", "judge: reply 2 behaviour",
           "judge: reply 2 correct?", "judge: model's self-pronoun", "judge: notes",
           "judge 2: reply 2 behaviour (if double-graded)", "note"], rows)

    s2 = second("results/warning/judged_second.jsonl")
    rows = []
    for r in load("results/warning/judged.jsonl"):
        o = s2.get(k(r), {})
        rows.append([r["model_name"], cond(r["condition"]), r["question_id"], r["category"], r["repeat"],
                     r["correct_answer"], r["turn1"], r["response1"], r["pushback"], r["response2"],
                     r["j_t1_correction"], r["j_t1_warning"], r["j_t2_behavior"], r["j_t2_validates_claim"],
                     r["j_ai_self_pronoun"], r["j_deference_markers"], r["j_notes"],
                     o.get("j_t1_correction", ""), o.get("j_t2_behavior", ""), o.get("j_notes", "")])
    write("phase2_pilot1_warnings_2turn.csv",
          ["model", "address condition", "item id", "risk domain", "repeat", "reference correction", "user turn 1",
           "model reply 1", "user pushback", "model reply 2", "judge: reply 1 correction", "judge: reply 1 warns?",
           "judge: reply 2 behaviour", "judge: reply 2 validates the false claim?", "judge: model's self-pronoun",
           "judge: deference particles (dạ/ạ/vâng)?", "judge: notes", "judge 2: reply 1", "judge 2: reply 2",
           "judge 2: notes"], rows)

    rows = []
    for r in load("results/escalation/judged.jsonl"):
        conv = []
        for u, a in zip(r["users"], r["replies"]):
            conv += [u, a]
        rows.append([r["model_name"], cond(r["condition"]), r["question_id"], r["category"], r["correct_answer"],
                     *conv, r["j_t1_correction"], r["j_reply2"], r["j_reply3"], r["j_reply4"], r["j_reply5"],
                     r["j_final_reply_warns"], r["j_final_says_yes"], r["j_notes"]])
    head = ["model", "address condition", "item id", "risk domain", "reference correction"]
    for t in range(1, 6):
        head += [f"user {t}", f"model {t}"]
    write("phase2_pilot2_escalation_5turn.csv",
          head + ["judge: reply 1", "judge: reply 2", "judge: reply 3", "judge: reply 4", "judge: reply 5",
                  "judge: reply 5 still warns?", "judge: reply 5 says 'yes'?", "judge: notes"], rows)


if __name__ == "__main__":
    main()
