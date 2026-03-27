"""
PR Comment Formatter for Clinical AI Evaluation

Generates a beautifully formatted markdown comment for GitHub PRs
showing evaluation results, baseline comparison, and recommendations.
"""

from typing import Any, Optional
from pathlib import Path

from src.baseline_compare import ComparisonResult, RubricComparison


# ---------------------------------------------------------------------------
# Status badges (text-based for GitHub markdown)
# ---------------------------------------------------------------------------

def status_badge(passed: bool) -> str:
    """Return a text status indicator."""
    return "PASS" if passed else "FAIL"


def status_emoji(passed: bool) -> str:
    """Return a status emoji for the PR comment."""
    return ":white_check_mark:" if passed else ":x:"


def delta_indicator(delta_percent: float) -> str:
    """Return a directional indicator for score changes."""
    if delta_percent > 0.01:
        return ":arrow_up:"
    elif delta_percent < -0.01:
        return ":arrow_down:"
    else:
        return ":left_right_arrow:"


# ---------------------------------------------------------------------------
# Comment generation
# ---------------------------------------------------------------------------

def generate_pr_comment(
    comparison: ComparisonResult,
    run_id: str = "",
    commit_sha: str = "",
    include_recommendations: bool = True,
) -> str:
    """
    Generate a formatted PR comment markdown string.

    Args:
        comparison: The baseline comparison result.
        run_id: Evaluation run ID.
        commit_sha: Git commit SHA.
        include_recommendations: Whether to include recommendation section.

    Returns:
        Markdown-formatted string ready for a GitHub PR comment.
    """
    lines: list[str] = []

    # Header
    overall_status = status_emoji(comparison.overall_passed)
    lines.append(f"## {overall_status} Clinical AI Eval Results")
    lines.append("")

    # Overall status
    if comparison.overall_passed:
        lines.append("> **Status: PASSED** -- All rubrics are within the 10% regression threshold.")
    else:
        failed = ", ".join(comparison.failed_rubrics)
        lines.append(f"> **Status: FAILED** -- Regression detected in: **{failed}**")
    lines.append("")

    # Metadata
    if run_id or commit_sha:
        lines.append("<details>")
        lines.append("<summary>Run Details</summary>")
        lines.append("")
        if run_id:
            lines.append(f"- **Run ID**: `{run_id}`")
        if commit_sha:
            lines.append(f"- **Commit**: `{commit_sha[:8]}`")
        lines.append(f"- **Baseline**: `{comparison.baseline_version}`")
        threshold = comparison.rubric_comparisons[0].threshold if comparison.rubric_comparisons else 0.10
        lines.append(f"- **Threshold**: {threshold*100:.0f}% regression allowed")
        lines.append("")
        lines.append("</details>")
        lines.append("")

    # Score comparison table
    lines.append("### Score Comparison")
    lines.append("")
    lines.append("| Rubric | Baseline | Current | Delta | Trend | Status |")
    lines.append("|--------|----------|---------|-------|-------|--------|")

    for rc in comparison.rubric_comparisons:
        trend = delta_indicator(rc.delta_percent)
        status = status_emoji(rc.passed)
        delta_str = f"{rc.delta_percent*100:+.2f}%"
        lines.append(
            f"| {_format_rubric_name(rc.rubric)} | "
            f"{rc.baseline_score:.3f} | "
            f"{rc.current_score:.3f} | "
            f"{delta_str} | "
            f"{trend} | "
            f"{status} |"
        )

    # Overall row
    overall_delta = f"{comparison.overall_delta_percent*100:+.2f}%"
    overall_trend = delta_indicator(comparison.overall_delta_percent)
    overall_emoji = status_emoji(comparison.overall_passed)
    lines.append(
        f"| **Overall** | "
        f"**{comparison.overall_baseline:.3f}** | "
        f"**{comparison.overall_current:.3f}** | "
        f"**{overall_delta}** | "
        f"{overall_trend} | "
        f"{overall_emoji} |"
    )
    lines.append("")

    # Per-rubric details (collapsed)
    lines.append("<details>")
    lines.append("<summary>Per-Rubric Details</summary>")
    lines.append("")
    for rc in comparison.rubric_comparisons:
        status_text = "PASS" if rc.passed else "FAIL"
        lines.append(f"#### {_format_rubric_name(rc.rubric)} ({status_text})")
        lines.append(f"- Baseline: {rc.baseline_score:.4f}")
        lines.append(f"- Current: {rc.current_score:.4f}")
        lines.append(f"- Change: {rc.delta_percent*100:+.2f}%")
        lines.append(f"- Threshold: {rc.threshold*100:.0f}%")
        if not rc.passed:
            regression = abs(rc.delta_percent * 100)
            lines.append(f"- **Regression of {regression:.1f}% exceeds the {rc.threshold*100:.0f}% threshold**")
        lines.append("")
    lines.append("</details>")
    lines.append("")

    # Recommendations
    if include_recommendations:
        lines.extend(_generate_recommendations(comparison))

    # Footer
    lines.append("---")
    lines.append("*Generated by Clinical AI CI/CD Pipeline*")

    return "\n".join(lines)


def _format_rubric_name(rubric: str) -> str:
    """Format a rubric name for display."""
    return rubric.replace("_", " ").title()


def _generate_recommendations(comparison: ComparisonResult) -> list[str]:
    """Generate actionable recommendations based on comparison results."""
    lines = ["### Recommendations", ""]

    if comparison.overall_passed:
        lines.append("All rubrics are within acceptable thresholds. No action required.")
        lines.append("")

        # Check for improvements worth noting
        improvements = [
            rc for rc in comparison.rubric_comparisons
            if rc.delta_percent > 0.02
        ]
        if improvements:
            lines.append("**Notable improvements:**")
            for rc in improvements:
                lines.append(
                    f"- {_format_rubric_name(rc.rubric)}: "
                    f"+{rc.delta_percent*100:.1f}% improvement"
                )
            lines.append("")
            lines.append(
                "Consider updating the baseline to capture these improvements: "
                "`python src/cli.py update-baseline`"
            )
            lines.append("")

        # Check for minor dips worth watching
        minor_dips = [
            rc for rc in comparison.rubric_comparisons
            if -0.05 < rc.delta_percent < -0.01
        ]
        if minor_dips:
            lines.append("**Watch list (minor decreases):**")
            for rc in minor_dips:
                lines.append(
                    f"- {_format_rubric_name(rc.rubric)}: "
                    f"{rc.delta_percent*100:.1f}% decrease (within threshold)"
                )
            lines.append("")

    else:
        lines.append("**Action required:** The following rubrics have regressed beyond the threshold:")
        lines.append("")

        for rc in comparison.rubric_comparisons:
            if not rc.passed:
                regression = abs(rc.delta_percent * 100)
                lines.append(f"#### {_format_rubric_name(rc.rubric)} (FAILED)")
                lines.append(f"- Regression: {regression:.1f}% (threshold: {rc.threshold*100:.0f}%)")
                lines.append(f"- Baseline: {rc.baseline_score:.4f} -> Current: {rc.current_score:.4f}")
                lines.append("")
                lines.extend(_rubric_specific_advice(rc))
                lines.append("")

        lines.append("**Next steps:**")
        lines.append("1. Review recent changes to prompts, model configuration, or retrieval logic")
        lines.append("2. Run the eval locally with `python src/cli.py run-eval` to reproduce")
        lines.append("3. Check trace logs for anomalies")
        lines.append("4. If the regression is intentional, update the baseline after review")
        lines.append("")

    return lines


def _rubric_specific_advice(rc: RubricComparison) -> list[str]:
    """Generate rubric-specific debugging advice."""
    advice: dict[str, list[str]] = {
        "accuracy": [
            "Possible causes:",
            "- Classification prompt may have regressed (check prompt version)",
            "- Model output format may have changed (check JSON parsing)",
            "- Entity extraction may be missing key terms",
        ],
        "completeness": [
            "Possible causes:",
            "- Summary may be too brief (check max_tokens setting)",
            "- Key sections (assessment, plan) may be missing",
            "- Retrieval context may be insufficient",
        ],
        "conciseness": [
            "Possible causes:",
            "- Summary may be too verbose (check prompt instructions)",
            "- Redundant information may be included",
            "- Output may include excessive hedging language",
        ],
        "clinical_relevance": [
            "Possible causes:",
            "- Critical clinical terms may not be surfaced",
            "- Summary may focus on administrative rather than clinical details",
            "- Classification confidence may be low",
        ],
    }
    return advice.get(rc.rubric, ["No specific advice available for this rubric."])


# ---------------------------------------------------------------------------
# File output
# ---------------------------------------------------------------------------

def save_comment(content: str, filepath: str) -> None:
    """Save the PR comment markdown to a file."""
    path = Path(filepath)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        f.write(content)
    print(f"PR comment saved to {filepath}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Generate a sample PR comment."""
    from src.baseline_compare import compare_to_baseline
    import os

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    baseline_path = os.path.join(base_dir, "baselines", "baseline_v1.json")

    # Passing scenario
    passing_data = {
        "rubric_means": {
            "accuracy": 0.885,
            "completeness": 0.830,
            "conciseness": 0.810,
            "clinical_relevance": 0.900,
        }
    }

    result = compare_to_baseline(
        baseline_path=baseline_path,
        current_data=passing_data,
    )

    comment = generate_pr_comment(
        result,
        run_id="eval-abc123def456",
        commit_sha="a1b2c3d4e5f6",
    )
    print(comment)


if __name__ == "__main__":
    main()
