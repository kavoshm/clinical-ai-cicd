"""
Unit tests for the baseline comparison logic.

Tests cover:
- Baseline loading and parsing
- Rubric comparison calculations
- Pass/fail threshold logic
- Overall aggregation
- Edge cases (missing rubrics, zero scores, exact threshold)
"""

import json
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.baseline_compare import (
    ComparisonResult,
    RubricComparison,
    compare_to_baseline,
    extract_rubric_means,
    format_comparison_text,
    load_baseline,
)


# ---------------------------------------------------------------------------
# Helper to create temporary baseline files
# ---------------------------------------------------------------------------

def _write_temp_baseline(data: dict) -> str:
    """Write a temporary baseline JSON file and return its path."""
    fd, filepath = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    return filepath


SAMPLE_BASELINE = {
    "baseline_version": "test_v1",
    "rubric_scores": {
        "accuracy": {"mean": 0.870, "per_note": {}},
        "completeness": {"mean": 0.845, "per_note": {}},
        "conciseness": {"mean": 0.820, "per_note": {}},
        "clinical_relevance": {"mean": 0.890, "per_note": {}},
    },
    "overall_score": 0.856,
}


# ---------------------------------------------------------------------------
# RubricComparison tests
# ---------------------------------------------------------------------------

class TestRubricComparison:
    """Tests for individual rubric comparison logic."""

    def test_passing_comparison(self) -> None:
        """A small improvement should pass."""
        rc = RubricComparison(
            rubric="accuracy",
            baseline_score=0.870,
            current_score=0.885,
            threshold=0.10,
        )
        assert rc.passed is True
        assert rc.delta > 0
        assert rc.delta_percent > 0

    def test_failing_comparison(self) -> None:
        """A large drop should fail."""
        rc = RubricComparison(
            rubric="accuracy",
            baseline_score=0.870,
            current_score=0.750,  # -13.8%
            threshold=0.10,
        )
        assert rc.passed is False
        assert rc.delta < 0

    def test_exact_threshold_passes(self) -> None:
        """A drop exactly at the threshold should pass."""
        rc = RubricComparison(
            rubric="accuracy",
            baseline_score=1.000,
            current_score=0.900,  # exactly -10%
            threshold=0.10,
        )
        assert rc.passed is True

    def test_just_beyond_threshold_fails(self) -> None:
        """A drop just beyond the threshold should fail."""
        rc = RubricComparison(
            rubric="accuracy",
            baseline_score=1.000,
            current_score=0.899,  # -10.1%
            threshold=0.10,
        )
        assert rc.passed is False

    def test_zero_baseline_handles_gracefully(self) -> None:
        """Zero baseline should not cause division by zero."""
        rc = RubricComparison(
            rubric="accuracy",
            baseline_score=0.0,
            current_score=0.5,
            threshold=0.10,
        )
        assert rc.delta_percent == 0.0
        # With zero baseline, delta_percent is 0, which is >= -threshold
        assert rc.passed is True

    def test_improvement_always_passes(self) -> None:
        """Any improvement over baseline should always pass."""
        rc = RubricComparison(
            rubric="accuracy",
            baseline_score=0.500,
            current_score=0.900,  # +80%
            threshold=0.10,
        )
        assert rc.passed is True
        assert rc.delta_percent > 0


# ---------------------------------------------------------------------------
# Rubric mean extraction tests
# ---------------------------------------------------------------------------

class TestExtractRubricMeans:
    """Tests for extracting rubric means from different formats."""

    def test_baseline_format(self) -> None:
        """Should extract means from baseline format."""
        means = extract_rubric_means(SAMPLE_BASELINE)
        assert means["accuracy"] == 0.870
        assert means["clinical_relevance"] == 0.890

    def test_results_format(self) -> None:
        """Should extract means from results format."""
        data = {
            "rubric_means": {
                "accuracy": 0.885,
                "completeness": 0.830,
            }
        }
        means = extract_rubric_means(data)
        assert means["accuracy"] == 0.885

    def test_invalid_format_raises(self) -> None:
        """Should raise ValueError for unrecognized format."""
        try:
            extract_rubric_means({"unknown_key": "data"})
            assert False, "Should have raised ValueError"
        except ValueError:
            pass


# ---------------------------------------------------------------------------
# Full comparison tests
# ---------------------------------------------------------------------------

class TestCompareToBaseline:
    """Tests for the full comparison pipeline."""

    def test_passing_comparison(self) -> None:
        """Results within threshold should pass."""
        baseline_path = _write_temp_baseline(SAMPLE_BASELINE)
        try:
            result = compare_to_baseline(
                baseline_path=baseline_path,
                current_data={
                    "rubric_means": {
                        "accuracy": 0.885,
                        "completeness": 0.830,
                        "conciseness": 0.810,
                        "clinical_relevance": 0.900,
                    }
                },
                threshold=0.10,
            )
            assert result.overall_passed is True
            assert len(result.failed_rubrics) == 0
        finally:
            os.unlink(baseline_path)

    def test_failing_comparison(self) -> None:
        """Results below threshold should fail."""
        baseline_path = _write_temp_baseline(SAMPLE_BASELINE)
        try:
            result = compare_to_baseline(
                baseline_path=baseline_path,
                current_data={
                    "rubric_means": {
                        "accuracy": 0.700,  # -19.5% drop
                        "completeness": 0.830,
                        "conciseness": 0.810,
                        "clinical_relevance": 0.900,
                    }
                },
                threshold=0.10,
            )
            assert result.overall_passed is False
            assert "accuracy" in result.failed_rubrics
        finally:
            os.unlink(baseline_path)

    def test_multiple_failures(self) -> None:
        """Multiple rubrics can fail simultaneously."""
        baseline_path = _write_temp_baseline(SAMPLE_BASELINE)
        try:
            result = compare_to_baseline(
                baseline_path=baseline_path,
                current_data={
                    "rubric_means": {
                        "accuracy": 0.700,      # fail
                        "completeness": 0.700,   # fail
                        "conciseness": 0.810,    # pass
                        "clinical_relevance": 0.900,  # pass
                    }
                },
                threshold=0.10,
            )
            assert result.overall_passed is False
            assert len(result.failed_rubrics) == 2
            assert "accuracy" in result.failed_rubrics
            assert "completeness" in result.failed_rubrics
        finally:
            os.unlink(baseline_path)

    def test_strict_threshold(self) -> None:
        """A strict threshold (1%) should catch small drops."""
        baseline_path = _write_temp_baseline(SAMPLE_BASELINE)
        try:
            result = compare_to_baseline(
                baseline_path=baseline_path,
                current_data={
                    "rubric_means": {
                        "accuracy": 0.855,      # -1.7% drop
                        "completeness": 0.830,   # -1.8%
                        "conciseness": 0.810,    # -1.2%
                        "clinical_relevance": 0.880,  # -1.1%
                    }
                },
                threshold=0.01,  # 1% threshold
            )
            assert result.overall_passed is False
            assert len(result.failed_rubrics) == 4  # All fail at 1% threshold
        finally:
            os.unlink(baseline_path)

    def test_comparison_result_serialization(self) -> None:
        """ComparisonResult should serialize to valid JSON."""
        baseline_path = _write_temp_baseline(SAMPLE_BASELINE)
        try:
            result = compare_to_baseline(
                baseline_path=baseline_path,
                current_data={
                    "rubric_means": {
                        "accuracy": 0.885,
                        "completeness": 0.830,
                        "conciseness": 0.810,
                        "clinical_relevance": 0.900,
                    }
                },
            )
            data = result.to_dict()
            json_str = json.dumps(data)
            parsed = json.loads(json_str)
            assert "overall_passed" in parsed
            assert "rubrics" in parsed
            assert len(parsed["rubrics"]) == 4
        finally:
            os.unlink(baseline_path)

    def test_missing_baseline_raises(self) -> None:
        """Missing baseline file should raise FileNotFoundError."""
        try:
            compare_to_baseline(
                baseline_path="/tmp/nonexistent_baseline_12345.json",
                current_data={"rubric_means": {"accuracy": 0.9}},
            )
            assert False, "Should have raised FileNotFoundError"
        except FileNotFoundError:
            pass


# ---------------------------------------------------------------------------
# Formatting tests
# ---------------------------------------------------------------------------

class TestFormatting:
    """Tests for comparison result formatting."""

    def test_format_includes_pass(self) -> None:
        """Passing result should show PASS in output."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.87, 0.88, threshold=0.10),
        ]
        result.compute_overall()
        text = format_comparison_text(result)
        assert "PASS" in text

    def test_format_includes_fail(self) -> None:
        """Failing result should show FAIL in output."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.87, 0.70, threshold=0.10),
        ]
        result.compute_overall()
        text = format_comparison_text(result)
        assert "FAIL" in text

    def test_format_includes_all_rubrics(self) -> None:
        """Formatted output should include all rubric names."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.87, 0.88, threshold=0.10),
            RubricComparison("completeness", 0.84, 0.83, threshold=0.10),
        ]
        result.compute_overall()
        text = format_comparison_text(result)
        assert "accuracy" in text
        assert "completeness" in text


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
