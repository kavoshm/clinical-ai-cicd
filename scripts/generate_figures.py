"""
Generate documentation figures for the Clinical AI CI/CD Pipeline.

Reads actual baseline and evaluation data from the project to create:
  1. cicd_architecture.png   - Pipeline flow diagram
  2. baseline_comparison.png - Grouped bar chart: v1 vs v2 baseline scores
  3. eval_pass_fail.png      - Pass/fail chart from eval results
  4. score_trends.png        - Line chart: score evolution from v1 to v2
  5. test_coverage.png       - Bar chart: test notes by category/urgency

Usage:
    python scripts/generate_figures.py
"""

import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

# ---------------------------------------------------------------------------
# Project paths
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BASELINES_DIR = PROJECT_ROOT / "baselines"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
IMAGES_DIR = PROJECT_ROOT / "docs" / "images"

# ---------------------------------------------------------------------------
# Color palette (dark theme)
# ---------------------------------------------------------------------------

BG_COLOR = "#1a1a2e"
SURFACE_COLOR = "#16213e"
TEXT_COLOR = "#e0e0e0"
GRID_COLOR = "#2a2a4a"
PRIMARY = "#b85450"
PASS_COLOR = "#4a7c59"
FAIL_COLOR = "#b85450"
ACCENT_BLUE = "#4f7cac"
ACCENT_ORANGE = "#c47e3a"
MUTED_TEXT = "#8888aa"

RUBRIC_COLORS = {
    "accuracy": PRIMARY,
    "completeness": ACCENT_BLUE,
    "conciseness": ACCENT_ORANGE,
    "clinical_relevance": PASS_COLOR,
}


def apply_dark_theme():
    """Apply a consistent dark theme to matplotlib."""
    plt.rcParams.update({
        "figure.facecolor": BG_COLOR,
        "axes.facecolor": SURFACE_COLOR,
        "axes.edgecolor": GRID_COLOR,
        "axes.labelcolor": TEXT_COLOR,
        "axes.titlesize": 14,
        "axes.titleweight": "bold",
        "text.color": TEXT_COLOR,
        "xtick.color": TEXT_COLOR,
        "ytick.color": TEXT_COLOR,
        "grid.color": GRID_COLOR,
        "grid.alpha": 0.4,
        "legend.facecolor": SURFACE_COLOR,
        "legend.edgecolor": GRID_COLOR,
        "legend.fontsize": 10,
        "font.family": "sans-serif",
        "font.size": 11,
    })


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

def load_json(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


def load_baselines():
    v1 = load_json(BASELINES_DIR / "baseline_v1.json")
    v2 = load_json(BASELINES_DIR / "baseline_v2.json")
    return v1, v2


def load_eval_results():
    passing = load_json(OUTPUTS_DIR / "eval_results_passing.json")
    failing = load_json(OUTPUTS_DIR / "eval_results_failing.json")
    return passing, failing


def load_test_notes():
    test_dir = PROJECT_ROOT / "tests" / "test_set"
    notes = []
    for fp in sorted(test_dir.glob("note_*.json")):
        notes.append(load_json(fp))
    return notes


# ---------------------------------------------------------------------------
# Figure 1: CI/CD Architecture Diagram
# ---------------------------------------------------------------------------

def generate_cicd_architecture(output_path: Path):
    """Pipeline diagram: Git Push -> GitHub Actions -> Eval Runner ->
    Baseline Compare -> [Pass/Fail Gate] -> PR Comment"""
    apply_dark_theme()
    fig, ax = plt.subplots(figsize=(14, 5))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 5)
    ax.axis("off")
    fig.patch.set_facecolor(BG_COLOR)

    # Title
    ax.text(7, 4.6, "CI/CD Pipeline for Clinical AI Evaluation",
            ha="center", va="center", fontsize=16, fontweight="bold",
            color=TEXT_COLOR)

    # Define boxes: (x_center, y_center, label, color)
    boxes = [
        (1.5, 2.5, "Git Push\n/ PR", PRIMARY),
        (4.0, 2.5, "GitHub\nActions", ACCENT_BLUE),
        (6.5, 2.5, "Eval Runner\n(10 notes\n4 rubrics)", ACCENT_ORANGE),
        (9.0, 2.5, "Baseline\nCompare", ACCENT_BLUE),
        (11.5, 3.5, "PASS", PASS_COLOR),
        (11.5, 1.5, "FAIL", FAIL_COLOR),
        (13.2, 2.5, "PR\nComment", PRIMARY),
    ]

    for (cx, cy, label, color) in boxes:
        w, h = 2.0, 1.4
        if label in ("PASS", "FAIL"):
            w, h = 1.6, 0.9
        rect = FancyBboxPatch(
            (cx - w / 2, cy - h / 2), w, h,
            boxstyle="round,pad=0.15",
            facecolor=color, edgecolor=TEXT_COLOR, linewidth=1.3, alpha=0.92,
        )
        ax.add_patch(rect)
        ax.text(cx, cy, label, ha="center", va="center",
                fontsize=9, fontweight="bold", color="white")

    # Arrows between main flow
    arrow_style = dict(arrowstyle="-|>", color=TEXT_COLOR, lw=1.8,
                       mutation_scale=16)
    for (x1, x2, y) in [(2.5, 3.0, 2.5), (5.0, 5.5, 2.5),
                         (7.5, 8.0, 2.5)]:
        ax.annotate("", xy=(x2, y), xytext=(x1, y),
                     arrowprops=arrow_style)

    # Fork arrows to PASS / FAIL
    ax.annotate("", xy=(10.7, 3.5), xytext=(10.0, 2.8),
                arrowprops=dict(arrowstyle="-|>", color=PASS_COLOR, lw=1.8,
                                mutation_scale=14))
    ax.annotate("", xy=(10.7, 1.5), xytext=(10.0, 2.2),
                arrowprops=dict(arrowstyle="-|>", color=FAIL_COLOR, lw=1.8,
                                mutation_scale=14))

    # Converge to PR Comment
    ax.annotate("", xy=(12.4, 2.8), xytext=(12.3, 3.3),
                arrowprops=dict(arrowstyle="-|>", color=TEXT_COLOR, lw=1.5,
                                mutation_scale=14))
    ax.annotate("", xy=(12.4, 2.2), xytext=(12.3, 1.7),
                arrowprops=dict(arrowstyle="-|>", color=TEXT_COLOR, lw=1.5,
                                mutation_scale=14))

    # Threshold labels
    ax.text(9.0, 0.6, "Threshold: 10% max regression per rubric",
            ha="center", fontsize=9, color=MUTED_TEXT, style="italic")

    plt.tight_layout()
    fig.savefig(output_path, dpi=180, bbox_inches="tight",
                facecolor=BG_COLOR, edgecolor="none")
    plt.close(fig)
    print(f"  Saved {output_path.name}")


# ---------------------------------------------------------------------------
# Figure 2: Baseline Comparison (grouped bar chart)
# ---------------------------------------------------------------------------

def generate_baseline_comparison(output_path: Path):
    """Grouped bar chart comparing baseline_v1 vs baseline_v2 scores per rubric."""
    apply_dark_theme()
    v1, v2 = load_baselines()

    rubrics = list(v1["rubric_scores"].keys())
    rubric_labels = [r.replace("_", " ").title() for r in rubrics]
    v1_scores = [v1["rubric_scores"][r]["mean"] for r in rubrics]
    v2_scores = [v2["rubric_scores"][r]["mean"] for r in rubrics]

    x = np.arange(len(rubrics))
    width = 0.32

    fig, ax = plt.subplots(figsize=(10, 5.5))

    bars1 = ax.bar(x - width / 2, v1_scores, width, label="Baseline v1 (GPT-4o-mini)",
                   color=ACCENT_BLUE, edgecolor=TEXT_COLOR, linewidth=0.5, alpha=0.9)
    bars2 = ax.bar(x + width / 2, v2_scores, width, label="Baseline v2 (GPT-4o)",
                   color=ACCENT_ORANGE, edgecolor=TEXT_COLOR, linewidth=0.5, alpha=0.9)

    # Value labels on bars
    for bar in bars1:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.008,
                f"{bar.get_height():.3f}", ha="center", va="bottom",
                fontsize=8.5, color=TEXT_COLOR)
    for bar in bars2:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.008,
                f"{bar.get_height():.3f}", ha="center", va="bottom",
                fontsize=8.5, color=TEXT_COLOR)

    # Delta annotations
    for i, (s1, s2) in enumerate(zip(v1_scores, v2_scores)):
        delta = ((s2 - s1) / s1) * 100
        color = PASS_COLOR if delta >= 0 else FAIL_COLOR
        sign = "+" if delta >= 0 else ""
        ax.text(x[i], max(s1, s2) + 0.035, f"{sign}{delta:.1f}%",
                ha="center", va="bottom", fontsize=9, fontweight="bold",
                color=color)

    ax.set_ylabel("Mean Score")
    ax.set_title("Baseline Comparison: v1 vs v2 Rubric Scores")
    ax.set_xticks(x)
    ax.set_xticklabels(rubric_labels)
    ax.set_ylim(0.70, 1.0)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="lower right")

    # Overall score annotation
    ax.text(0.02, 0.97,
            f"Overall: v1={v1['overall_score']:.3f}  v2={v2['overall_score']:.3f}  "
            f"(+{((v2['overall_score'] - v1['overall_score']) / v1['overall_score']) * 100:.1f}%)",
            transform=ax.transAxes, fontsize=9, color=MUTED_TEXT, va="top")

    plt.tight_layout()
    fig.savefig(output_path, dpi=180, bbox_inches="tight",
                facecolor=BG_COLOR, edgecolor="none")
    plt.close(fig)
    print(f"  Saved {output_path.name}")


# ---------------------------------------------------------------------------
# Figure 3: Eval Pass/Fail Chart
# ---------------------------------------------------------------------------

def generate_eval_pass_fail(output_path: Path):
    """Chart from eval_results_passing and eval_results_failing showing
    which rubrics pass/fail with green/red color coding."""
    apply_dark_theme()
    passing, failing = load_eval_results()

    rubrics = list(passing["rubric_means"].keys())
    rubric_labels = [r.replace("_", " ").title() for r in rubrics]

    # Load v1 baseline for threshold comparison
    v1 = load_json(BASELINES_DIR / "baseline_v1.json")
    baseline_means = {r: v1["rubric_scores"][r]["mean"]
                      for r in v1["rubric_scores"]}
    threshold = 0.10

    pass_scores = [passing["rubric_means"][r] for r in rubrics]
    fail_scores = [failing["rubric_means"][r] for r in rubrics]
    baseline_vals = [baseline_means[r] for r in rubrics]
    threshold_vals = [baseline_means[r] * (1 - threshold) for r in rubrics]

    x = np.arange(len(rubrics))
    width = 0.28

    fig, ax = plt.subplots(figsize=(10, 5.5))

    # Baseline reference bars (thin, behind)
    ax.bar(x, baseline_vals, width * 2.8, color=GRID_COLOR, alpha=0.3,
           label="Baseline v1", edgecolor="none")

    # Passing run
    pass_colors = [PASS_COLOR for _ in rubrics]
    ax.bar(x - width / 2 - 0.02, pass_scores, width,
           color=pass_colors, edgecolor=TEXT_COLOR, linewidth=0.5,
           alpha=0.9, label="Passing Run")

    # Failing run with per-rubric color
    fail_colors = []
    for i, r in enumerate(rubrics):
        delta_pct = (fail_scores[i] - baseline_vals[i]) / baseline_vals[i]
        fail_colors.append(FAIL_COLOR if delta_pct < -threshold else ACCENT_ORANGE)
    ax.bar(x + width / 2 + 0.02, fail_scores, width,
           color=fail_colors, edgecolor=TEXT_COLOR, linewidth=0.5,
           alpha=0.9, label="Failing Run")

    # Threshold line per rubric
    for i in range(len(rubrics)):
        ax.plot([x[i] - 0.4, x[i] + 0.4], [threshold_vals[i], threshold_vals[i]],
                color=FAIL_COLOR, linewidth=1.5, linestyle="--", alpha=0.7)

    # Value labels
    for i in range(len(rubrics)):
        ax.text(x[i] - width / 2 - 0.02, pass_scores[i] + 0.008,
                f"{pass_scores[i]:.3f}", ha="center", va="bottom",
                fontsize=8, color=PASS_COLOR, fontweight="bold")
        ax.text(x[i] + width / 2 + 0.02, fail_scores[i] + 0.008,
                f"{fail_scores[i]:.3f}", ha="center", va="bottom",
                fontsize=8, color=fail_colors[i], fontweight="bold")

    # Status labels
    for i in range(len(rubrics)):
        # Passing run status
        p_delta = (pass_scores[i] - baseline_vals[i]) / baseline_vals[i]
        p_status = "PASS" if p_delta >= -threshold else "FAIL"
        p_color = PASS_COLOR if p_status == "PASS" else FAIL_COLOR

        # Failing run status
        f_delta = (fail_scores[i] - baseline_vals[i]) / baseline_vals[i]
        f_status = "PASS" if f_delta >= -threshold else "FAIL"
        f_color = PASS_COLOR if f_status == "PASS" else FAIL_COLOR

        ax.text(x[i] - width / 2 - 0.02, 0.62, p_status, ha="center",
                fontsize=7, fontweight="bold", color=p_color)
        ax.text(x[i] + width / 2 + 0.02, 0.62, f_status, ha="center",
                fontsize=7, fontweight="bold", color=f_color)

    # Threshold legend entry
    ax.plot([], [], color=FAIL_COLOR, linewidth=1.5, linestyle="--",
            label="10% Threshold")

    ax.set_ylabel("Mean Score")
    ax.set_title("Evaluation Gate: Pass vs Fail Scenarios")
    ax.set_xticks(x)
    ax.set_xticklabels(rubric_labels)
    ax.set_ylim(0.58, 1.0)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="upper right", fontsize=9)

    plt.tight_layout()
    fig.savefig(output_path, dpi=180, bbox_inches="tight",
                facecolor=BG_COLOR, edgecolor="none")
    plt.close(fig)
    print(f"  Saved {output_path.name}")


# ---------------------------------------------------------------------------
# Figure 4: Score Trends (line chart v1 -> v2)
# ---------------------------------------------------------------------------

def generate_score_trends(output_path: Path):
    """Line chart showing score evolution from v1 baseline to v2 baseline per rubric."""
    apply_dark_theme()
    v1, v2 = load_baselines()

    rubrics = list(v1["rubric_scores"].keys())
    versions = ["v1\n(GPT-4o-mini)", "v2\n(GPT-4o)"]
    x = np.array([0, 1])

    fig, ax = plt.subplots(figsize=(9, 5.5))

    colors = [PRIMARY, ACCENT_BLUE, ACCENT_ORANGE, PASS_COLOR]
    markers = ["o", "s", "D", "^"]

    for i, rubric in enumerate(rubrics):
        s1 = v1["rubric_scores"][rubric]["mean"]
        s2 = v2["rubric_scores"][rubric]["mean"]
        label = rubric.replace("_", " ").title()

        ax.plot(x, [s1, s2], marker=markers[i], markersize=10,
                linewidth=2.5, color=colors[i], label=label, alpha=0.9)

        # Score annotations
        ax.text(-0.08, s1, f"{s1:.3f}", ha="right", va="center",
                fontsize=9, color=colors[i])
        ax.text(1.08, s2, f"{s2:.3f}", ha="left", va="center",
                fontsize=9, color=colors[i])

        # Delta annotation at midpoint
        delta = ((s2 - s1) / s1) * 100
        sign = "+" if delta >= 0 else ""
        mid_y = (s1 + s2) / 2
        color = PASS_COLOR if delta >= 0 else FAIL_COLOR
        ax.text(0.5, mid_y + 0.004, f"{sign}{delta:.1f}%",
                ha="center", va="bottom", fontsize=8, color=color,
                fontweight="bold", style="italic")

    # Overall trend
    o1 = v1["overall_score"]
    o2 = v2["overall_score"]
    ax.plot(x, [o1, o2], marker="*", markersize=13, linewidth=3,
            color=TEXT_COLOR, label="Overall", alpha=0.7, linestyle="--")
    ax.text(-0.08, o1, f"{o1:.3f}", ha="right", va="center",
            fontsize=9, color=MUTED_TEXT)
    ax.text(1.08, o2, f"{o2:.3f}", ha="left", va="center",
            fontsize=9, color=MUTED_TEXT)

    ax.set_ylabel("Mean Score")
    ax.set_title("Score Trends: Baseline v1 to v2")
    ax.set_xticks(x)
    ax.set_xticklabels(versions, fontsize=11)
    ax.set_xlim(-0.3, 1.3)
    ax.set_ylim(0.78, 0.95)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="lower right", ncol=2)

    # Context annotation
    ax.text(0.5, 0.02,
            "Model upgrade: GPT-4o-mini -> GPT-4o | Prompt change: summarize_v1 -> summarize_v2",
            transform=ax.transAxes, ha="center", fontsize=8,
            color=MUTED_TEXT, style="italic")

    plt.tight_layout()
    fig.savefig(output_path, dpi=180, bbox_inches="tight",
                facecolor=BG_COLOR, edgecolor="none")
    plt.close(fig)
    print(f"  Saved {output_path.name}")


# ---------------------------------------------------------------------------
# Figure 5: Test Coverage (test notes by category/urgency)
# ---------------------------------------------------------------------------

def generate_test_coverage(output_path: Path):
    """Bar chart showing the 10 test notes categorized by type/urgency."""
    apply_dark_theme()
    notes = load_test_notes()

    # Categorize notes
    category_map = {}
    for note in notes:
        cat = note["expected_category"]
        if cat not in category_map:
            category_map[cat] = []
        category_map[cat].append(note["note_id"])

    # Define urgency levels
    urgency_order = ["Emergency", "Referral", "Routine", "Follow-up"]
    urgency_colors = {
        "Emergency": FAIL_COLOR,
        "Referral": ACCENT_ORANGE,
        "Routine": ACCENT_BLUE,
        "Follow-up": PASS_COLOR,
    }

    categories = [c for c in urgency_order if c in category_map]
    counts = [len(category_map[c]) for c in categories]
    colors = [urgency_colors[c] for c in categories]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5),
                                     gridspec_kw={"width_ratios": [1.3, 1]})

    # Left: horizontal bar chart
    y = np.arange(len(categories))
    bars = ax1.barh(y, counts, color=colors, edgecolor=TEXT_COLOR,
                    linewidth=0.5, height=0.55, alpha=0.9)

    for bar, count, cat in zip(bars, counts, categories):
        note_ids = ", ".join(category_map[cat])
        ax1.text(bar.get_width() + 0.15, bar.get_y() + bar.get_height() / 2,
                 f"{count} notes ({note_ids})",
                 ha="left", va="center", fontsize=9, color=TEXT_COLOR)

    ax1.set_yticks(y)
    ax1.set_yticklabels(categories, fontsize=11)
    ax1.set_xlabel("Number of Test Notes")
    ax1.set_title("Test Set Coverage by Category")
    ax1.set_xlim(0, max(counts) + 2.5)
    ax1.grid(axis="x", alpha=0.3)
    ax1.invert_yaxis()

    # Right: detail table-style view
    ax2.axis("off")
    ax2.set_title("Test Note Details", fontsize=12, fontweight="bold",
                  pad=15)

    row_y = 0.92
    # Header
    ax2.text(0.02, row_y, "Note ID", fontsize=9, fontweight="bold",
             color=MUTED_TEXT, transform=ax2.transAxes)
    ax2.text(0.30, row_y, "Category", fontsize=9, fontweight="bold",
             color=MUTED_TEXT, transform=ax2.transAxes)
    ax2.text(0.62, row_y, "Chief Complaint", fontsize=9, fontweight="bold",
             color=MUTED_TEXT, transform=ax2.transAxes)

    row_y -= 0.04
    ax2.plot([0.02, 0.98], [row_y, row_y], color=GRID_COLOR,
             linewidth=0.8, transform=ax2.transAxes, clip_on=False)
    row_y -= 0.02

    for note in sorted(notes, key=lambda n: (
        urgency_order.index(n["expected_category"]), n["note_id"]
    )):
        cat = note["expected_category"]
        color = urgency_colors[cat]
        # Extract chief complaint (first few words of text after "CC:")
        text = note["text"]
        cc = text.split(".")[0].replace("CC: ", "").strip()
        if len(cc) > 30:
            cc = cc[:28] + "..."

        ax2.text(0.02, row_y, note["note_id"].replace("note_", "#"),
                 fontsize=8.5, color=TEXT_COLOR, transform=ax2.transAxes,
                 family="monospace")
        ax2.text(0.30, row_y, cat, fontsize=8.5, color=color,
                 fontweight="bold", transform=ax2.transAxes)
        ax2.text(0.62, row_y, cc, fontsize=8.5, color=TEXT_COLOR,
                 transform=ax2.transAxes)
        row_y -= 0.07

    plt.tight_layout()
    fig.savefig(output_path, dpi=180, bbox_inches="tight",
                facecolor=BG_COLOR, edgecolor="none")
    plt.close(fig)
    print(f"  Saved {output_path.name}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Generating figures in {IMAGES_DIR}/\n")

    generate_cicd_architecture(IMAGES_DIR / "cicd_architecture.png")
    generate_baseline_comparison(IMAGES_DIR / "baseline_comparison.png")
    generate_eval_pass_fail(IMAGES_DIR / "eval_pass_fail.png")
    generate_score_trends(IMAGES_DIR / "score_trends.png")
    generate_test_coverage(IMAGES_DIR / "test_coverage.png")

    print(f"\nAll figures generated successfully.")


if __name__ == "__main__":
    main()
