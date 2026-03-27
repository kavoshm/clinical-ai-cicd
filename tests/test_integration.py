"""
Integration tests for the full Clinical AI CI/CD pipeline.

These tests exercise the complete workflow end-to-end:
  1. Load clinical notes from the test set
  2. Run evaluation (classification, summarization, scoring)
  3. Compare results against a baseline
  4. Generate a PR comment from the comparison

Unlike unit tests, these tests verify that all modules compose correctly
and that data flows through the entire pipeline without transformation errors.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.eval_runner import run_evaluation, load_test_set, EvalResults
from src.baseline_compare import (
    compare_to_baseline,
    format_comparison_text,
    extract_rubric_means,
    ComparisonResult,
)
from src.pr_commenter import generate_pr_comment, save_comment


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _write_temp_json(data: dict) -> str:
    """Write data to a temporary JSON file and return its path."""
    fd, filepath = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    return filepath


BASELINE_V1_PATH = str(PROJECT_ROOT / "baselines" / "baseline_v1.json")
BASELINE_V2_PATH = str(PROJECT_ROOT / "baselines" / "baseline_v2.json")


# ---------------------------------------------------------------------------
# Full pipeline integration tests
# ---------------------------------------------------------------------------

class TestFullPipelineIntegration:
    """End-to-end integration tests for the complete workflow."""

    def test_full_workflow_load_eval_compare_comment(self) -> None:
        """
        Full pipeline: load notes -> evaluate -> compare baseline -> generate comment.

        This is the primary integration test. It exercises every stage of the
        CI/CD pipeline in the same sequence as the GitHub Actions workflow.
        """
        # Stage 1: Load test set
        test_set = load_test_set()
        assert len(test_set) == 10, "Test set should contain 10 notes"

        # Stage 2: Run evaluation
        results = run_evaluation()
        assert isinstance(results, EvalResults)
        assert len(results.note_results) == 10
        assert results.overall_score > 0

        # Stage 3: Compare to baseline
        result_data = results.to_dict()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=result_data,
            threshold=0.10,
        )
        assert isinstance(comparison, ComparisonResult)
        assert comparison.baseline_version == "v1"
        assert len(comparison.rubric_comparisons) == 4

        # Stage 4: Generate PR comment
        comment = generate_pr_comment(
            comparison,
            run_id=results.run_id,
            commit_sha="integration-test-sha",
        )
        assert isinstance(comment, str)
        assert len(comment) > 100, "PR comment should have substantial content"
        assert "Clinical AI Eval Results" in comment
        assert "Score Comparison" in comment

    def test_full_workflow_with_file_based_test_set(self) -> None:
        """Full pipeline using file-based test set from tests/test_set/ directory."""
        test_dir = str(PROJECT_ROOT / "tests" / "test_set")
        if not os.path.exists(test_dir):
            return  # Skip if test_set directory is missing

        # Load from files
        test_set = load_test_set(test_dir)
        assert len(test_set) == 10

        # Run evaluation with the file-based test set
        results = run_evaluation(test_dir=test_dir)
        assert len(results.note_results) == 10

        # Compare to baseline
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )
        assert len(comparison.rubric_comparisons) == 4

    def test_full_workflow_with_serialization_roundtrip(self) -> None:
        """
        Full pipeline with intermediate serialization.

        Mirrors the CI workflow where eval results are saved to disk,
        then loaded back for baseline comparison.
        """
        # Run evaluation
        results = run_evaluation()

        # Save to disk (simulating CI artifact)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            results_path = f.name

        try:
            results.save(results_path)

            # Load back from disk (simulating separate CI step)
            with open(results_path, "r") as f:
                loaded_data = json.load(f)

            # Verify the roundtrip preserves structure
            assert "rubric_means" in loaded_data
            assert "overall_score" in loaded_data
            assert loaded_data["note_count"] == 10

            # Compare loaded results to baseline
            comparison = compare_to_baseline(
                baseline_path=BASELINE_V1_PATH,
                current_path=results_path,
            )
            assert isinstance(comparison, ComparisonResult)
            assert len(comparison.rubric_comparisons) == 4

            # Generate comment from comparison
            comment = generate_pr_comment(comparison, run_id="roundtrip-test")
            assert "Clinical AI Eval Results" in comment

        finally:
            os.unlink(results_path)


# ---------------------------------------------------------------------------
# Cross-baseline integration tests
# ---------------------------------------------------------------------------

class TestCrossBaselineIntegration:
    """Tests that verify the pipeline works with both baseline versions."""

    def test_comparison_against_v1_baseline(self) -> None:
        """Current eval results should be comparable to baseline v1."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )
        assert comparison.baseline_version == "v1"
        # Verify all 4 rubrics are compared
        rubric_names = {rc.rubric for rc in comparison.rubric_comparisons}
        assert rubric_names == {"accuracy", "completeness", "conciseness", "clinical_relevance"}

    def test_comparison_against_v2_baseline(self) -> None:
        """Current eval results should be comparable to baseline v2."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V2_PATH,
            current_data=results.to_dict(),
        )
        assert comparison.baseline_version == "v2"
        rubric_names = {rc.rubric for rc in comparison.rubric_comparisons}
        assert rubric_names == {"accuracy", "completeness", "conciseness", "clinical_relevance"}

    def test_both_baselines_produce_valid_comments(self) -> None:
        """PR comments should be valid for comparisons against either baseline."""
        results = run_evaluation()
        result_data = results.to_dict()

        for baseline_path in [BASELINE_V1_PATH, BASELINE_V2_PATH]:
            comparison = compare_to_baseline(
                baseline_path=baseline_path,
                current_data=result_data,
            )
            comment = generate_pr_comment(comparison)
            assert "Clinical AI Eval Results" in comment
            assert "Score Comparison" in comment
            assert "Recommendations" in comment


# ---------------------------------------------------------------------------
# Passing and failing scenario integration tests
# ---------------------------------------------------------------------------

class TestPassFailScenarios:
    """Integration tests for passing and failing evaluation scenarios."""

    def test_passing_scenario_end_to_end(self) -> None:
        """A passing scenario should flow through the entire pipeline cleanly."""
        passing_data = {
            "rubric_means": {
                "accuracy": 0.885,
                "completeness": 0.830,
                "conciseness": 0.810,
                "clinical_relevance": 0.900,
            }
        }

        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=passing_data,
        )
        assert comparison.overall_passed is True
        assert len(comparison.failed_rubrics) == 0

        comment = generate_pr_comment(comparison, run_id="pass-test")
        assert "PASSED" in comment
        assert "FAILED" not in comment.split("Status:")[1].split("\n")[0]

        text = format_comparison_text(comparison)
        assert "OVERALL: PASS" in text

    def test_failing_scenario_end_to_end(self) -> None:
        """A failing scenario should propagate failure through the pipeline."""
        failing_data = {
            "rubric_means": {
                "accuracy": 0.720,
                "completeness": 0.780,
                "conciseness": 0.815,
                "clinical_relevance": 0.750,
            }
        }

        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=failing_data,
        )
        assert comparison.overall_passed is False
        assert len(comparison.failed_rubrics) > 0

        comment = generate_pr_comment(comparison, run_id="fail-test")
        assert "FAILED" in comment
        assert "Action required" in comment or "action required" in comment.lower()

        text = format_comparison_text(comparison)
        assert "OVERALL: FAIL" in text
        assert "FAILED RUBRICS" in text

    def test_sample_passing_results_file_against_v1(self) -> None:
        """The shipped passing results file should pass against baseline v1."""
        passing_file = str(PROJECT_ROOT / "outputs" / "eval_results_passing.json")
        if not os.path.exists(passing_file):
            return

        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_path=passing_file,
        )
        assert comparison.overall_passed is True

    def test_sample_failing_results_file_against_v1(self) -> None:
        """The shipped failing results file should fail against baseline v1."""
        failing_file = str(PROJECT_ROOT / "outputs" / "eval_results_failing.json")
        if not os.path.exists(failing_file):
            return

        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_path=failing_file,
        )
        assert comparison.overall_passed is False


# ---------------------------------------------------------------------------
# PR comment content validation
# ---------------------------------------------------------------------------

class TestPRCommentContentIntegration:
    """Tests that verify PR comment content is structurally correct."""

    def test_comment_contains_all_rubric_names(self) -> None:
        """PR comment should mention all 4 rubrics."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )
        comment = generate_pr_comment(comparison)

        assert "Accuracy" in comment
        assert "Completeness" in comment
        assert "Conciseness" in comment
        assert "Clinical Relevance" in comment

    def test_comment_contains_markdown_table(self) -> None:
        """PR comment should contain a properly formatted markdown table."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )
        comment = generate_pr_comment(comparison)

        # Check for table headers
        assert "| Rubric" in comment
        assert "| Baseline" in comment
        assert "| Current" in comment
        assert "| Delta" in comment

    def test_comment_save_and_load(self) -> None:
        """PR comment should be savable to a file and loadable."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )
        comment = generate_pr_comment(comparison, run_id="save-test")

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".md", delete=False
        ) as f:
            comment_path = f.name

        try:
            save_comment(comment, comment_path)
            with open(comment_path, "r") as f:
                loaded = f.read()
            assert loaded == comment
            assert "Clinical AI Eval Results" in loaded
        finally:
            os.unlink(comment_path)

    def test_comment_with_run_metadata(self) -> None:
        """PR comment should include run ID and commit SHA when provided."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )
        comment = generate_pr_comment(
            comparison,
            run_id="meta-test-123",
            commit_sha="abc123def456789",
        )
        assert "meta-test-123" in comment
        assert "abc123de" in comment  # Truncated to 8 chars


# ---------------------------------------------------------------------------
# Data consistency integration tests
# ---------------------------------------------------------------------------

class TestDataConsistencyIntegration:
    """Tests that verify data consistency across pipeline stages."""

    def test_eval_rubrics_match_baseline_rubrics(self) -> None:
        """Eval results should produce the same rubric set as the baselines."""
        results = run_evaluation()
        eval_rubrics = set(results.rubric_means.keys())

        with open(BASELINE_V1_PATH, "r") as f:
            baseline = json.load(f)
        baseline_rubrics = set(extract_rubric_means(baseline).keys())

        assert eval_rubrics == baseline_rubrics, (
            f"Rubric mismatch: eval has {eval_rubrics}, baseline has {baseline_rubrics}"
        )

    def test_serialized_results_are_valid_for_comparison(self) -> None:
        """Serialized eval results should be directly usable as comparison input."""
        results = run_evaluation()
        result_dict = results.to_dict()

        # The serialized dict must be parseable by extract_rubric_means
        means = extract_rubric_means(result_dict)
        assert len(means) == 4
        for rubric, score in means.items():
            assert 0.0 <= score <= 1.0

    def test_comparison_deltas_are_mathematically_consistent(self) -> None:
        """Comparison deltas should be consistent with baseline and current scores."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )

        for rc in comparison.rubric_comparisons:
            expected_delta = rc.current_score - rc.baseline_score
            assert abs(rc.delta - expected_delta) < 1e-9, (
                f"{rc.rubric}: delta {rc.delta} != expected {expected_delta}"
            )
            if rc.baseline_score > 0:
                expected_pct = expected_delta / rc.baseline_score
                assert abs(rc.delta_percent - expected_pct) < 1e-9

    def test_overall_scores_are_mean_of_rubrics(self) -> None:
        """Overall scores should be the arithmetic mean of rubric scores."""
        results = run_evaluation()
        comparison = compare_to_baseline(
            baseline_path=BASELINE_V1_PATH,
            current_data=results.to_dict(),
        )

        expected_baseline = sum(
            rc.baseline_score for rc in comparison.rubric_comparisons
        ) / len(comparison.rubric_comparisons)
        assert abs(comparison.overall_baseline - expected_baseline) < 1e-9

        expected_current = sum(
            rc.current_score for rc in comparison.rubric_comparisons
        ) / len(comparison.rubric_comparisons)
        assert abs(comparison.overall_current - expected_current) < 1e-9


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
