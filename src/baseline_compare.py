"""
Baseline Comparator for Clinical AI Evaluation

Compares current evaluation results to a baseline version.
For each rubric, calculates the percentage change and determines
pass/fail based on a configurable threshold (default: 10%).

A rubric "fails" if the current score is more than the threshold
below the baseline score.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------

@dataclass
class RubricComparison:
    """Comparison result for a single rubric."""

    rubric: str
    baseline_score: float
    current_score: float
    delta: float = 0.0
    delta_percent: float = 0.0
    passed: bool = True
    threshold: float = 0.10

    def __post_init__(self) -> None:
        self.delta = self.current_score - self.baseline_score
        if self.baseline_score > 0:
            self.delta_percent = self.delta / self.baseline_score
        else:
            self.delta_percent = 0.0
        # Fails if current is more than threshold below baseline
        self.passed = self.delta_percent >= -self.threshold


@dataclass
class ComparisonResult:
    """Complete comparison between baseline and current results."""

    baseline_version: str
    rubric_comparisons: list[RubricComparison] = field(default_factory=list)
    overall_passed: bool = True
    overall_baseline: float = 0.0
    overall_current: float = 0.0
    overall_delta_percent: float = 0.0
    failed_rubrics: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def compute_overall(self) -> None:
        """Compute overall pass/fail from individual rubrics."""
        self.failed_rubrics = [
            rc.rubric for rc in self.rubric_comparisons if not rc.passed
        ]
        self.overall_passed = len(self.failed_rubrics) == 0

        if self.rubric_comparisons:
            self.overall_baseline = sum(
                rc.baseline_score for rc in self.rubric_comparisons
            ) / len(self.rubric_comparisons)
            self.overall_current = sum(
                rc.current_score for rc in self.rubric_comparisons
            ) / len(self.rubric_comparisons)
            if self.overall_baseline > 0:
                self.overall_delta_percent = (
                    (self.overall_current - self.overall_baseline) / self.overall_baseline
                )

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "baseline_version": self.baseline_version,
            "overall_passed": self.overall_passed,
            "overall_baseline": round(self.overall_baseline, 4),
            "overall_current": round(self.overall_current, 4),
            "overall_delta_percent": round(self.overall_delta_percent * 100, 2),
            "failed_rubrics": self.failed_rubrics,
            "rubrics": [
                {
                    "rubric": rc.rubric,
                    "baseline": round(rc.baseline_score, 4),
                    "current": round(rc.current_score, 4),
                    "delta": round(rc.delta, 4),
                    "delta_percent": round(rc.delta_percent * 100, 2),
                    "passed": rc.passed,
                    "threshold": rc.threshold,
                }
                for rc in self.rubric_comparisons
            ],
            "metadata": self.metadata,
        }


# ---------------------------------------------------------------------------
# Baseline loading
# ---------------------------------------------------------------------------

def load_baseline(filepath: str) -> dict[str, Any]:
    """Load a baseline JSON file."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Baseline file not found: {filepath}")
    with open(path, "r") as f:
        return json.load(f)


def load_current_results(filepath: str) -> dict[str, Any]:
    """Load current evaluation results JSON file."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"Results file not found: {filepath}")
    with open(path, "r") as f:
        return json.load(f)


def extract_rubric_means(data: dict[str, Any]) -> dict[str, float]:
    """
    Extract rubric mean scores from either baseline or results format.

    Handles two formats:
    - Baseline format: {"rubric_scores": {"accuracy": {"mean": 0.87}, ...}}
    - Results format: {"rubric_means": {"accuracy": 0.87, ...}}
    """
    # Results format
    if "rubric_means" in data:
        return data["rubric_means"]

    # Baseline format
    if "rubric_scores" in data:
        return {
            rubric: info["mean"]
            for rubric, info in data["rubric_scores"].items()
        }

    raise ValueError("Unrecognized data format: no rubric_means or rubric_scores found")


# ---------------------------------------------------------------------------
# Comparison logic
# ---------------------------------------------------------------------------

def compare_to_baseline(
    baseline_path: str,
    current_path: Optional[str] = None,
    current_data: Optional[dict[str, Any]] = None,
    threshold: float = 0.10,
) -> ComparisonResult:
    """
    Compare current evaluation results to a baseline.

    Args:
        baseline_path: Path to the baseline JSON file.
        current_path: Path to the current results JSON file.
        current_data: Current results as a dictionary (alternative to current_path).
        threshold: Maximum allowed percentage drop per rubric (default: 10%).

    Returns:
        ComparisonResult with per-rubric and overall pass/fail.
    """
    baseline_data = load_baseline(baseline_path)
    baseline_means = extract_rubric_means(baseline_data)

    if current_data:
        current_means = extract_rubric_means(current_data)
    elif current_path:
        result_data = load_current_results(current_path)
        current_means = extract_rubric_means(result_data)
    else:
        raise ValueError("Either current_path or current_data must be provided")

    result = ComparisonResult(
        baseline_version=baseline_data.get("baseline_version", "unknown"),
        metadata={
            "baseline_path": baseline_path,
            "threshold": threshold,
            "baseline_model": baseline_data.get("model", "unknown"),
        },
    )

    # Compare each rubric
    all_rubrics = set(list(baseline_means.keys()) + list(current_means.keys()))
    for rubric in sorted(all_rubrics):
        baseline_score = baseline_means.get(rubric, 0.0)
        current_score = current_means.get(rubric, 0.0)

        comparison = RubricComparison(
            rubric=rubric,
            baseline_score=baseline_score,
            current_score=current_score,
            threshold=threshold,
        )
        result.rubric_comparisons.append(comparison)

    result.compute_overall()
    return result


def format_comparison_text(result: ComparisonResult) -> str:
    """Format comparison result as readable text."""
    lines = [
        "=" * 60,
        "BASELINE COMPARISON RESULTS",
        "=" * 60,
        f"Baseline version: {result.baseline_version}",
        "",
        f"{'Rubric':<25} {'Baseline':<10} {'Current':<10} {'Delta':<10} {'Status':<8}",
        f"{'-'*25} {'-'*10} {'-'*10} {'-'*10} {'-'*8}",
    ]

    for rc in result.rubric_comparisons:
        delta_str = f"{rc.delta_percent*100:+.2f}%"
        status = "PASS" if rc.passed else "FAIL"
        lines.append(
            f"{rc.rubric:<25} {rc.baseline_score:<10.4f} {rc.current_score:<10.4f} "
            f"{delta_str:<10} {status:<8}"
        )

    lines.extend([
        "",
        f"OVERALL: {'PASS' if result.overall_passed else 'FAIL'}",
        f"Overall baseline: {result.overall_baseline:.4f}",
        f"Overall current:  {result.overall_current:.4f}",
        f"Overall delta:    {result.overall_delta_percent*100:+.2f}%",
    ])

    if result.failed_rubrics:
        lines.extend([
            "",
            f"FAILED RUBRICS: {', '.join(result.failed_rubrics)}",
            "These rubrics dropped more than "
            f"{result.rubric_comparisons[0].threshold*100:.0f}% from baseline.",
        ])

    lines.append("=" * 60)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Run comparison with sample data."""
    import os

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    baseline_path = os.path.join(base_dir, "baselines", "baseline_v1.json")

    # Simulate current results (slight improvement in accuracy, small drop in conciseness)
    current_data = {
        "rubric_means": {
            "accuracy": 0.885,
            "completeness": 0.830,
            "conciseness": 0.810,
            "clinical_relevance": 0.900,
        }
    }

    result = compare_to_baseline(
        baseline_path=baseline_path,
        current_data=current_data,
        threshold=0.10,
    )

    print(format_comparison_text(result))
    print(f"\nJSON output:")
    print(json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    main()
