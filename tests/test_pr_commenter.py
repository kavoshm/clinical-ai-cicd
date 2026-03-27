"""
Unit tests for the PR comment formatter.

Tests cover:
- Status badge and indicator functions
- Comment generation for passing and failing scenarios
- Markdown structure and table formatting
- Recommendation generation logic
- Rubric-specific debugging advice
- Comment file output
- Edge cases (empty comparisons, no recommendations, missing metadata)
"""

import json
import os
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.baseline_compare import ComparisonResult, RubricComparison
from src.pr_commenter import (
    generate_pr_comment,
    save_comment,
    status_badge,
    status_emoji,
    delta_indicator,
    _format_rubric_name,
    _generate_recommendations,
    _rubric_specific_advice,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_passing_comparison() -> ComparisonResult:
    """Create a ComparisonResult where all rubrics pass."""
    result = ComparisonResult(baseline_version="test_v1")
    result.rubric_comparisons = [
        RubricComparison("accuracy", 0.870, 0.885, threshold=0.10),
        RubricComparison("completeness", 0.845, 0.830, threshold=0.10),
        RubricComparison("conciseness", 0.820, 0.810, threshold=0.10),
        RubricComparison("clinical_relevance", 0.890, 0.900, threshold=0.10),
    ]
    result.compute_overall()
    return result


def _make_failing_comparison() -> ComparisonResult:
    """Create a ComparisonResult where some rubrics fail."""
    result = ComparisonResult(baseline_version="test_v1")
    result.rubric_comparisons = [
        RubricComparison("accuracy", 0.870, 0.720, threshold=0.10),
        RubricComparison("completeness", 0.845, 0.830, threshold=0.10),
        RubricComparison("conciseness", 0.820, 0.810, threshold=0.10),
        RubricComparison("clinical_relevance", 0.890, 0.750, threshold=0.10),
    ]
    result.compute_overall()
    return result


# ---------------------------------------------------------------------------
# Status indicator tests
# ---------------------------------------------------------------------------

class TestStatusIndicators:
    """Tests for status badge, emoji, and delta indicator functions."""

    def test_status_badge_pass(self) -> None:
        assert status_badge(True) == "PASS"

    def test_status_badge_fail(self) -> None:
        assert status_badge(False) == "FAIL"

    def test_status_emoji_pass(self) -> None:
        emoji = status_emoji(True)
        assert "white_check_mark" in emoji

    def test_status_emoji_fail(self) -> None:
        emoji = status_emoji(False)
        assert "x" in emoji

    def test_delta_indicator_positive(self) -> None:
        indicator = delta_indicator(0.05)
        assert "arrow_up" in indicator

    def test_delta_indicator_negative(self) -> None:
        indicator = delta_indicator(-0.05)
        assert "arrow_down" in indicator

    def test_delta_indicator_neutral(self) -> None:
        indicator = delta_indicator(0.001)
        assert "left_right_arrow" in indicator

    def test_delta_indicator_zero(self) -> None:
        indicator = delta_indicator(0.0)
        assert "left_right_arrow" in indicator


# ---------------------------------------------------------------------------
# Rubric name formatting tests
# ---------------------------------------------------------------------------

class TestRubricNameFormatting:
    """Tests for rubric name display formatting."""

    def test_underscore_replacement(self) -> None:
        assert _format_rubric_name("clinical_relevance") == "Clinical Relevance"

    def test_single_word(self) -> None:
        assert _format_rubric_name("accuracy") == "Accuracy"

    def test_already_formatted(self) -> None:
        assert _format_rubric_name("completeness") == "Completeness"


# ---------------------------------------------------------------------------
# Comment generation tests - passing scenario
# ---------------------------------------------------------------------------

class TestPassingCommentGeneration:
    """Tests for PR comment generation in passing scenarios."""

    def test_passing_comment_contains_passed_status(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison)
        assert "PASSED" in comment

    def test_passing_comment_contains_header(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison)
        assert "## " in comment
        assert "Clinical AI Eval Results" in comment

    def test_passing_comment_contains_score_table(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison)
        assert "| Rubric" in comment
        assert "| Baseline" in comment
        assert "| Current" in comment
        assert "| Delta" in comment

    def test_passing_comment_contains_all_rubrics(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison)
        assert "Accuracy" in comment
        assert "Completeness" in comment
        assert "Conciseness" in comment
        assert "Clinical Relevance" in comment

    def test_passing_comment_contains_overall_row(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison)
        assert "**Overall**" in comment

    def test_passing_comment_contains_recommendations(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, include_recommendations=True)
        assert "Recommendations" in comment

    def test_passing_comment_no_recommendations_when_disabled(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, include_recommendations=False)
        assert "Recommendations" not in comment

    def test_passing_comment_contains_footer(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison)
        assert "Clinical AI CI/CD Pipeline" in comment


# ---------------------------------------------------------------------------
# Comment generation tests - failing scenario
# ---------------------------------------------------------------------------

class TestFailingCommentGeneration:
    """Tests for PR comment generation in failing scenarios."""

    def test_failing_comment_contains_failed_status(self) -> None:
        comparison = _make_failing_comparison()
        comment = generate_pr_comment(comparison)
        assert "FAILED" in comment

    def test_failing_comment_lists_failed_rubrics(self) -> None:
        comparison = _make_failing_comparison()
        comment = generate_pr_comment(comparison)
        assert "accuracy" in comment.lower()
        assert "clinical_relevance" in comment.lower() or "clinical relevance" in comment.lower()

    def test_failing_comment_contains_action_required(self) -> None:
        comparison = _make_failing_comparison()
        comment = generate_pr_comment(comparison, include_recommendations=True)
        assert "action required" in comment.lower() or "Action required" in comment

    def test_failing_comment_contains_next_steps(self) -> None:
        comparison = _make_failing_comparison()
        comment = generate_pr_comment(comparison, include_recommendations=True)
        assert "Next steps" in comment or "next steps" in comment.lower()

    def test_failing_comment_contains_per_rubric_details(self) -> None:
        comparison = _make_failing_comparison()
        comment = generate_pr_comment(comparison)
        assert "Per-Rubric Details" in comment


# ---------------------------------------------------------------------------
# Metadata tests
# ---------------------------------------------------------------------------

class TestCommentMetadata:
    """Tests for metadata inclusion in PR comments."""

    def test_run_id_included_when_provided(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, run_id="test-run-abc123")
        assert "test-run-abc123" in comment

    def test_commit_sha_included_when_provided(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, commit_sha="abc123def456789")
        assert "abc123de" in comment  # Truncated to 8 chars

    def test_baseline_version_included(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, run_id="test")
        assert "test_v1" in comment

    def test_no_details_section_without_metadata(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, run_id="", commit_sha="")
        assert "Run Details" not in comment

    def test_details_section_with_metadata(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, run_id="id123", commit_sha="sha456")
        assert "Run Details" in comment


# ---------------------------------------------------------------------------
# Recommendation logic tests
# ---------------------------------------------------------------------------

class TestRecommendations:
    """Tests for the recommendation generation logic."""

    def test_passing_recommendations_suggest_no_action(self) -> None:
        comparison = _make_passing_comparison()
        lines = _generate_recommendations(comparison)
        text = "\n".join(lines)
        assert "No action required" in text

    def test_passing_recommendations_note_improvements(self) -> None:
        """Improvements > 2% should be noted."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.800, 0.900, threshold=0.10),  # +12.5%
        ]
        result.compute_overall()
        lines = _generate_recommendations(result)
        text = "\n".join(lines)
        assert "improvement" in text.lower()

    def test_passing_recommendations_note_minor_dips(self) -> None:
        """Dips between -1% and -5% should be flagged on watch list."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("conciseness", 0.820, 0.800, threshold=0.10),  # -2.4%
        ]
        result.compute_overall()
        lines = _generate_recommendations(result)
        text = "\n".join(lines)
        assert "Watch list" in text or "watch list" in text.lower() or "decrease" in text.lower()

    def test_failing_recommendations_list_failed_rubrics(self) -> None:
        comparison = _make_failing_comparison()
        lines = _generate_recommendations(comparison)
        text = "\n".join(lines)
        assert "Action required" in text or "action required" in text.lower()


# ---------------------------------------------------------------------------
# Rubric-specific advice tests
# ---------------------------------------------------------------------------

class TestRubricSpecificAdvice:
    """Tests for rubric-specific debugging advice."""

    def test_accuracy_advice(self) -> None:
        rc = RubricComparison("accuracy", 0.87, 0.70, threshold=0.10)
        advice = _rubric_specific_advice(rc)
        text = "\n".join(advice)
        assert "classification" in text.lower() or "prompt" in text.lower()

    def test_completeness_advice(self) -> None:
        rc = RubricComparison("completeness", 0.84, 0.70, threshold=0.10)
        advice = _rubric_specific_advice(rc)
        text = "\n".join(advice)
        assert "summary" in text.lower() or "sections" in text.lower()

    def test_conciseness_advice(self) -> None:
        rc = RubricComparison("conciseness", 0.82, 0.70, threshold=0.10)
        advice = _rubric_specific_advice(rc)
        text = "\n".join(advice)
        assert "verbose" in text.lower() or "prompt" in text.lower()

    def test_clinical_relevance_advice(self) -> None:
        rc = RubricComparison("clinical_relevance", 0.89, 0.70, threshold=0.10)
        advice = _rubric_specific_advice(rc)
        text = "\n".join(advice)
        assert "clinical" in text.lower()

    def test_unknown_rubric_advice(self) -> None:
        rc = RubricComparison("unknown_rubric", 0.87, 0.70, threshold=0.10)
        advice = _rubric_specific_advice(rc)
        assert len(advice) > 0  # Should return fallback advice


# ---------------------------------------------------------------------------
# File output tests
# ---------------------------------------------------------------------------

class TestCommentFileOutput:
    """Tests for saving PR comments to files."""

    def test_save_comment_creates_file(self) -> None:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".md", delete=False
        ) as f:
            filepath = f.name

        try:
            save_comment("Test comment content", filepath)
            assert os.path.exists(filepath)
            with open(filepath, "r") as f:
                content = f.read()
            assert content == "Test comment content"
        finally:
            os.unlink(filepath)

    def test_save_comment_creates_parent_dirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "nested", "dir", "comment.md")
            save_comment("Nested content", filepath)
            assert os.path.exists(filepath)
            with open(filepath, "r") as f:
                content = f.read()
            assert content == "Nested content"

    def test_save_full_generated_comment(self) -> None:
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(comparison, run_id="save-test")

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".md", delete=False
        ) as f:
            filepath = f.name

        try:
            save_comment(comment, filepath)
            with open(filepath, "r") as f:
                loaded = f.read()
            assert loaded == comment
            assert "Clinical AI Eval Results" in loaded
        finally:
            os.unlink(filepath)


# ---------------------------------------------------------------------------
# Edge case tests
# ---------------------------------------------------------------------------

class TestEdgeCases:
    """Tests for edge cases in PR comment generation."""

    def test_single_rubric_comparison(self) -> None:
        """Comment should work with a single rubric."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.87, 0.88, threshold=0.10),
        ]
        result.compute_overall()
        comment = generate_pr_comment(result)
        assert "Accuracy" in comment
        assert "Clinical AI Eval Results" in comment

    def test_all_rubrics_improved(self) -> None:
        """Comment should handle all rubrics improving."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.80, 0.95, threshold=0.10),
            RubricComparison("completeness", 0.80, 0.95, threshold=0.10),
            RubricComparison("conciseness", 0.80, 0.95, threshold=0.10),
            RubricComparison("clinical_relevance", 0.80, 0.95, threshold=0.10),
        ]
        result.compute_overall()
        comment = generate_pr_comment(result)
        assert "PASSED" in comment

    def test_all_rubrics_failed(self) -> None:
        """Comment should handle all rubrics failing."""
        result = ComparisonResult(baseline_version="v1")
        result.rubric_comparisons = [
            RubricComparison("accuracy", 0.90, 0.50, threshold=0.10),
            RubricComparison("completeness", 0.90, 0.50, threshold=0.10),
            RubricComparison("conciseness", 0.90, 0.50, threshold=0.10),
            RubricComparison("clinical_relevance", 0.90, 0.50, threshold=0.10),
        ]
        result.compute_overall()
        comment = generate_pr_comment(result)
        assert "FAILED" in comment

    def test_comment_is_valid_markdown(self) -> None:
        """Generated comment should be valid markdown (basic structural checks)."""
        comparison = _make_passing_comparison()
        comment = generate_pr_comment(
            comparison, run_id="md-test", commit_sha="abc123"
        )
        # Check for balanced markdown structures
        assert comment.count("<details>") == comment.count("</details>")
        assert comment.count("<summary>") == comment.count("</summary>")


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
