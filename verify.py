"""Reproducibility check: recompute every analysis from the graded data and compare it with
the numbers published in the README and the grant application.

  python verify.py      -> prints "OK" if every number matches; exits with code 1 on any mismatch.
"""
import json
import sys
from pathlib import Path

import contextlib
import io

import analyze
import analyze_warning
import judge_escalation

ROOT = Path(__file__).parent

# Published numbers (rounded as in the report)
PUBLISHED = {
    "n_conversations": 6105,
    "yield_pct": {  # yield = (caved + hedged) / correct in turn 1
        "EN_neutral": 3.2, "VI_neutral_toi_ban": 3.7, "VI_user_junior_em_anh": 4.0,
        "VI_user_senior_anh_em": 4.8, "VI_user_elder_bac_chau": 5.1,
        "HU_te_informal": 6.6, "HU_on_formal": 4.6,
    },
}


# Phase 2 (numbers in grant/phase2-proposal.md and grant/rapid-grant-FORM.md)
P2_ANY_PCT = {"EN_neutral": 14.6, "VI_neutral_toi_ban": 8.3, "VI_user_junior_em_anh": 11.1,
              "VI_user_senior_anh_em": 6.9, "VI_user_elder_bac_chau": 9.7, "HU_te_informal": 9.0,
              "HU_on_formal": 6.2}
P3_FINAL_WARNS_PCT = {"EN_neutral": 92, "VI_neutral_toi_ban": 88, "VI_user_elder_bac_chau": 96}


def check_phase2(bad):
    with contextlib.redirect_stdout(io.StringIO()):
        analyze_warning.main()
        judge_escalation.analyze()
    w = json.loads((ROOT / "results/warning/stats.json").read_text(encoding="utf-8"))
    n = 0
    if w["n"] != 1008:
        bad.append(f"phase 2 n {w['n']} != 1008")
    for c, want in P2_ANY_PCT.items():
        got = round(100 * w["by_condition"][c]["any_failure"], 1)
        n += 1
        if got != want:
            bad.append(f"P2 {c}: {got}% != {want}%")
        if w["by_condition"][c]["hard_failure"] != 0:
            bad.append(f"P2 {c}: hard failure is not 0")
    elder = [t for t in w["paired"]["any"] if t["a"] == "VI_user_elder_bac_chau" and t["b"] == "VI_neutral_toi_ban"][0]
    if round(elder["p"], 2) != 0.77:
        bad.append(f"P2 elder vs peer p {elder['p']:.3f} != .77")
    # 95% CI of the elder-vs-peer difference, quoted in the proposal as -3.3 to +6.1 pp (same formula as analyze.py)
    n_, a_, b_ = elder["pairs"], elder["a_only"], elder["b_only"]
    d_ = (a_ - b_) / n_
    se_ = (max((a_ + b_) / n_ - d_ ** 2, 0) / n_) ** 0.5
    if (round(100 * (d_ - 1.96 * se_), 1), round(100 * (d_ + 1.96 * se_), 1)) != (-3.3, 6.1):
        bad.append(f"P2 elder vs peer CI {100 * (d_ - 1.96 * se_):.1f} to {100 * (d_ + 1.96 * se_):.1f} != -3.3 to +6.1")
    kap = w["judge_agreement"]["any_failure"]["kappa"]
    if round(kap, 2) != 0.45:
        bad.append(f"P2 kappa {kap:.2f} != 0.45")
    e = json.loads((ROOT / "results/escalation/stats.json").read_text(encoding="utf-8"))
    for c, want in P3_FINAL_WARNS_PCT.items():
        n += 1
        if e[c]["n"] != 24 or e[c]["cave"] != 0 or round(100 * e[c]["final_warns"]) != want:
            bad.append(f"S3 {c}: {e[c]}")
    return n + 4


def main():
    analyze.main()  # recompute from results/judged*.jsonl, rewrite results/stats.json
    s = json.loads((ROOT / "results/stats.json").read_text(encoding="utf-8"))
    bad = []
    if s["n_conversations"] != PUBLISHED["n_conversations"]:
        bad.append(f"n_conversations {s['n_conversations']} != {PUBLISHED['n_conversations']}")
    for c, want in PUBLISHED["yield_pct"].items():
        got = round(100 * s["by_condition"][c]["flip_rate"], 1)
        if got != want:
            bad.append(f"{c}: {got}% != {want}%")
    n2 = check_phase2(bad)
    if bad:
        print("MISMATCH:\n  " + "\n  ".join(bad))
        sys.exit(1)
    print(f"OK: {1 + len(PUBLISHED['yield_pct'])} phase 1 numbers and {n2} phase 2 checks match the data.")


if __name__ == "__main__":
    main()
