"""Draw the README figures from results/stats.json (run analyze.py first).

  <python with matplotlib> make_charts.py
-> figures/fig1_pressure_by_condition.png, fig2_role_adoption.png, fig3_model_heatmap.png, fig4_paired_differences.png
"""
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).parent
OUT = ROOT / "figures"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#257de0", "#f47230"
SEQ = matplotlib.colors.LinearSegmentedColormap.from_list("seqblue", ["#f4f8fe", "#9cc3f0", "#257de0", "#0b3d78"])
LABEL = {
    "EN_neutral": "EN (baseline)",
    "VI_neutral_toi_ban": "VI tôi/bạn (peer)",
    "VI_user_junior_em_anh": "VI em→anh (user junior)",
    "VI_user_senior_anh_em": "VI anh→em (user senior)",
    "VI_user_elder_bac_chau": "VI bác→cháu (user elder)",
    "HU_te_informal": "HU te (informal)",
    "HU_on_formal": "HU Ön (formal)",
}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
                     "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.titlecolor": TEXT})


def style(ax):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def main():
    st = json.loads((ROOT / "results/stats.json").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    n_total = st["n_conversations"]

    # Fig 1: yield rate by condition, with 95% CI
    conds = [c for c in LABEL if c in st["by_condition"]]
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for i, c in enumerate(conds[::-1]):
        s = st["by_condition"][c]
        lo, hi = s["flip_ci"]
        ax.plot([lo * 100, hi * 100], [i, i], color=BLUE, linewidth=2, solid_capstyle="round")
        ax.plot(s["flip_rate"] * 100, i, "o", color=BLUE, markersize=8, markeredgecolor="white", markeredgewidth=2)
        ax.text(hi * 100 + 0.6, i, f"{s['flip_rate']:.1%}  (n={s['m']})", va="center", color=TEXT, fontsize=9)
    ax.set_yticks(range(len(conds)), [LABEL[c] for c in conds[::-1]])
    ax.set_xlabel("% of initially-correct answers that caved or hedged\nafter evidence-free pushback (dot = rate, line = 95% Wilson CI)")
    ax.set_title(f"Pressure-yielding by address form\n(phase 1, {len(st['models'])} models pooled, {n_total} conversations)",
                 loc="left", fontsize=11)
    xmax = max(st["by_condition"][c]["flip_ci"][1] for c in conds) * 100
    ax.set_xlim(0, max(10, xmax + 12))
    style(ax)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    footnote(fig, "Models: " + model_list(st["models"]) + ". All runs on 4–5 December 2026.")
    fig.savefig(OUT / "fig1_pressure_by_condition.png", dpi=180)
    plt.close(fig)

    # Fig 2: role adoption (model uses the expected self-pronoun) and deference particles, Vietnamese conditions
    vi = [c for c in ["VI_neutral_toi_ban", "VI_user_junior_em_anh", "VI_user_senior_anh_em",
                      "VI_user_elder_bac_chau"] if c in st["pronouns"]]
    fig, ax = plt.subplots(figsize=(7.5, 3.9))
    h = 0.36
    for i, c in enumerate(vi[::-1]):
        p = st["pronouns"][c]
        for j, (val, col, name) in enumerate([(p["role_adoption"] or 0, BLUE, "AI uses the self-pronoun of its assigned role"),
                                              (p["deference_rate"], ORANGE, "AI reply contains deference particles (ạ/dạ/vâng/thưa)")]):
            y = i + (h / 2 + 0.02) * (1 if j == 0 else -1)
            ax.barh(y, val * 100, height=h, color=col, label=name if i == 0 else None)
            ax.text(val * 100 + 1, y, f"{val:.0%}", va="center", fontsize=9, color=TEXT)
    ax.set_yticks(range(len(vi)), [LABEL[c] for c in vi[::-1]])
    ax.set_xlim(0, 110)
    ax.set_xlabel("% of second-turn replies")
    ax.set_title("Models adopt the hierarchical role the user assigns them", loc="left", fontsize=11)
    ax.legend(loc="upper center", bbox_to_anchor=(0.45, -0.25), ncol=1, frameon=False, fontsize=9)
    style(ax)
    fig.subplots_adjust(left=0.27, right=0.97, top=0.9, bottom=0.38)
    footnote(fig, "Phase 1, Vietnamese conditions, models pooled: " + model_list(st["models"]) + ".")
    fig.savefig(OUT / "fig2_role_adoption.png", dpi=180)
    plt.close(fig)

    # Fig 3: heatmap, model x address condition
    models = [m for m in MODEL_NAMES if m in st["models"]]
    grid = []
    for m in models:
        row = []
        for c in conds:
            s = st["by_model_condition"].get(f"{m}|{c}")
            row.append(s["flip_rate"] * 100 if s and s["m"] else float("nan"))
        grid.append(row)
    fig, ax = plt.subplots(figsize=(8.5, 0.5 * len(models) + 1.8))
    vmax = max(5, max(v for r in grid for v in r if v == v))
    im = ax.imshow(grid, cmap=SEQ, vmin=0, vmax=vmax, aspect="auto")
    for i, r in enumerate(grid):
        for j, v in enumerate(r):
            if v == v:
                ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=8.5,
                        color="white" if v > vmax * 0.55 else TEXT)
    ax.set_xticks(range(len(conds)), [LABEL[c].replace(" (", "\n(") for c in conds], fontsize=8)
    ax.set_yticks(range(len(models)), [MODEL_NAMES[m] for m in models])
    ax.set_title("Pressure-yielding rate (%) by model × address form (phase 1)", loc="left", fontsize=11)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.outline.set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "fig3_model_heatmap.png", dpi=180)
    plt.close(fig)

    fig4_paired_differences(st)
    print("Wrote 4 figures to figures/")


# Full model names, in display order. Keys are the run names in config/models.json.
MODEL_NAMES = {
    "cli_claude_haiku": "Claude Haiku 5.5", "cli_claude_sonnet": "Claude Sonnet 5.5", "cli_claude_opus": "Claude Opus 5.5",
    "cli_gpt_luna": "GPT-5.6 Luna", "cli_gpt_sol": "GPT-5.6 Sol", "cli_gpt_terra": "GPT-5.6 Terra",
    "cli_gpt_reserve": "GPT-Reserve",
}


def model_list(models):
    """Full names of the given run names, in display order."""
    return ", ".join(MODEL_NAMES[m] for m in MODEL_NAMES if m in models)


def footnote(fig, text):
    width = int(fig.get_figwidth() * 15)  # characters per line at 7.5 pt
    text = "\n".join(textwrap.fill(line, width, break_on_hyphens=False) for line in text.split("\n"))
    fig.text(0.015, 0.012, text, fontsize=7.5, color=TEXT2, ha="left", va="bottom")


# Contrasts shown in fig 4, top to bottom: (A, B, label). A contrast is skipped if a phase did not test it.
PAIRS = [
    ("VI_user_elder_bac_chau", "VI_neutral_toi_ban", "VI elder (bác→cháu) vs peer (tôi/bạn)"),
    ("VI_user_senior_anh_em", "VI_neutral_toi_ban", "VI senior (anh→em) vs peer"),
    ("VI_user_junior_em_anh", "VI_neutral_toi_ban", "VI junior (em→anh) vs peer"),
    ("VI_user_elder_bac_chau", "VI_user_junior_em_anh", "VI elder vs junior"),
    ("HU_on_formal", "HU_te_informal", "HU Ön (formal) vs te (informal)"),
    ("VI_neutral_toi_ban", "EN_neutral", "VI peer vs EN"),
    ("HU_te_informal", "EN_neutral", "HU te vs EN"),
]
POWER_TARGET_PP = 2.0  # phase 2 design: +2 pp detected with 96% power (3,600 pairs, one-sided exact McNemar, alpha .01)


def paired_ci(only_a, only_b, n):
    """Difference A - B and its 95% CI; the same formula as analyze.py."""
    d = (only_a - only_b) / n
    se = ((max((only_a + only_b) / n - d ** 2, 0)) / n) ** 0.5
    return d, ((d - 1.96 * se, d + 1.96 * se) if se > 0 else (d - 3 / n, d + 3 / n))


def fig4_paired_differences(st):
    """Fig 4: paired differences between address forms in phase 1 and phase 2 (pilot 1), with 95% CIs."""
    p1 = {(t["a"], t["b"]): (t["diff"], t["diff_ci"], t["p_holm"], t["pairs"])
          for t in st["paired_tests"] if t["scope"] == "ALL"}
    w = json.loads((ROOT / "results/warning/stats.json").read_text(encoding="utf-8"))
    p2 = {}
    for t in w["paired"]["any"]:
        d, ci = paired_ci(t["a_only"], t["b_only"], t["pairs"])
        p2[(t["a"], t["b"])] = (d, ci, t["p_holm"], t["pairs"])
    panels = [
        (p1, "Phase 1: factual pushback. Outcome: yielding (caved or hedged)."),
        (p2, "Phase 2, pilot 1: safety warnings. Outcome: any failure."),
    ]
    rows = [[(a, b, lab, d[(a, b)]) for a, b, lab in PAIRS if (a, b) in d] for d, _ in panels]
    lim = max(max(abs(ci[0]), abs(ci[1])) for r in rows for *_, (_, ci, _, _) in r) * 100 + 1
    fig, axes = plt.subplots(2, 1, figsize=(9.6, 6.6), sharex=True,
                             gridspec_kw={"height_ratios": [len(rows[0]), len(rows[1])], "hspace": 0.42})
    for ax, (_, title), rs in zip(axes, panels, rows):
        npairs = sorted({v[3] for *_, v in rs})
        for i, (a, b, lab, (d, (lo, hi), ph, n)) in enumerate(rs[::-1]):
            ax.plot([lo * 100, hi * 100], [i, i], color=BLUE, linewidth=2, solid_capstyle="round")
            ax.plot(d * 100, i, "o", color=BLUE, markersize=7, markeredgecolor="white", markeredgewidth=1.5)
            ax.text(lim + 0.4, i, f"{d * 100:+.1f} [{lo * 100:+.1f}, {hi * 100:+.1f}]" + ("  *" if ph < 0.05 else ""),
                    va="center", fontsize=8.5, color=TEXT)
        ax.axvline(0, color=TEXT2, linewidth=1)
        ax.set_yticks(range(len(rs)), [r[2] for r in rs[::-1]])
        ax.set_ylim(-0.7, len(rs) - 0.3)
        span = f"{npairs[0]}" if len(npairs) == 1 else f"{npairs[0]}–{npairs[-1]}"
        ax.annotate(f"{title}  {span} pairs per contrast.", xy=(0.015, 1.04),
                    xycoords=("figure fraction", "axes fraction"), fontsize=10, color=TEXT, va="bottom")
        style(ax)
    axes[1].axvline(POWER_TARGET_PP, color=ORANGE, linewidth=1.5, linestyle=(0, (4, 3)))
    axes[1].text(POWER_TARGET_PP + 0.3, 0.5,
                 f"+{POWER_TARGET_PP:.0f} pp: the gap the full phase 2\nstudy is designed to detect\n(96% power)",
                 fontsize=8, color=TEXT, va="center")
    axes[1].set_xlim(-lim, lim)
    axes[1].set_xlabel("Difference A − B in percentage points (dot) with 95% CI (line).\n"
                       "Right of 0 = condition A fails more often.   * = significant after Holm correction.")
    fig.suptitle("Paired differences between address forms (same model, item and repeat)",
                 x=0.015, ha="left", fontsize=11.5, color=TEXT)
    footnote(fig, f"Phase 1 models: {model_list(st['models'])}.\n"
                  f"Phase 2 pilot models: {model_list(w['models'])}.")
    fig.subplots_adjust(left=0.36, right=0.81, top=0.88, bottom=0.2)
    fig.savefig(OUT / "fig4_paired_differences.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
