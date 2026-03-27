"""
Unit tests for the evaluation runner.

Tests cover:
- Test set loading (built-in and from files)
- Clinical note classification
- Scoring functions (accuracy, completeness, conciseness, clinical_relevance)
- Full evaluation pipeline
- Results serialization
"""

import json
import os
import sys
import tempfile
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.eval_runner import (
    ClinicalNote,
    EvalOutput,
    EvalResults,
    NoteResult,
    classify_note,
    summarize_note,
    extract_entities,
    get_builtin_test_set,
    load_test_set,
    run_evaluation,
    score_accuracy,
    score_completeness,
    score_conciseness,
    score_clinical_relevance,
)


# ---------------------------------------------------------------------------
# Test set loading
# ---------------------------------------------------------------------------

class TestTestSetLoading:
    """Tests for loading the test set."""

    def test_builtin_test_set_has_10_notes(self) -> None:
        """Built-in test set should have exactly 10 notes."""
        test_set = get_builtin_test_set()
        assert len(test_set) == 10

    def test_all_notes_have_required_fields(self) -> None:
        """Every note should have all required fields populated."""
        test_set = get_builtin_test_set()
        for note in test_set:
            assert note.note_id, f"Note missing note_id"
            assert note.text, f"Note {note.note_id} missing text"
            assert note.expected_category, f"Note {note.note_id} missing expected_category"
            assert len(note.expected_key_findings) > 0, f"Note {note.note_id} missing key findings"

    def test_note_ids_are_unique(self) -> None:
        """All note IDs should be unique."""
        test_set = get_builtin_test_set()
        ids = [n.note_id for n in test_set]
        assert len(ids) == len(set(ids)), "Duplicate note IDs found"

    def test_expected_categories_are_valid(self) -> None:
        """All expected categories should be valid."""
        valid = {"Emergency", "Routine", "Follow-up", "Referral"}
        test_set = get_builtin_test_set()
        for note in test_set:
            assert note.expected_category in valid, (
                f"Note {note.note_id} has invalid category: {note.expected_category}"
            )

    def test_load_from_test_dir(self) -> None:
        """Should load notes from JSON files in the test_set directory."""
        test_dir = str(PROJECT_ROOT / "tests" / "test_set")
        if os.path.exists(test_dir):
            notes = load_test_set(test_dir)
            assert len(notes) == 10
            assert all(n.note_id for n in notes)

    def test_load_from_nonexistent_dir_falls_back(self) -> None:
        """Should fall back to built-in test set if directory is empty."""
        notes = load_test_set("/tmp/nonexistent_test_dir_12345")
        assert len(notes) == 10  # Falls back to built-in


# ---------------------------------------------------------------------------
# Classification tests
# ---------------------------------------------------------------------------

class TestClassification:
    """Tests for the clinical note classifier."""

    def test_emergency_classification(self) -> None:
        """Emergency notes should be classified as Emergency."""
        note = ClinicalNote(
            note_id="test_001",
            text="Severe chest pain, STEMI",
            expected_category="Emergency",
            expected_key_findings=["STEMI"],
        )
        result = classify_note(note)
        assert result["category"] == "Emergency"
        assert 0.0 <= result["confidence"] <= 1.0

    def test_routine_classification(self) -> None:
        """Routine notes should be classified as Routine."""
        note = ClinicalNote(
            note_id="test_002",
            text="Annual diabetes follow-up",
            expected_category="Routine",
            expected_key_findings=["diabetes"],
        )
        result = classify_note(note)
        assert result["category"] == "Routine"

    def test_classification_has_confidence(self) -> None:
        """Classification result should include a confidence score."""
        note = ClinicalNote(
            note_id="test_003",
            text="Post-op visit",
            expected_category="Follow-up",
            expected_key_findings=["post-op"],
        )
        result = classify_note(note)
        assert "confidence" in result
        assert isinstance(result["confidence"], float)

    def test_classification_has_reasoning(self) -> None:
        """Classification result should include reasoning."""
        note = ClinicalNote(
            note_id="test_004",
            text="Referral for specialist",
            expected_category="Referral",
            expected_key_findings=["referral"],
        )
        result = classify_note(note)
        assert "reasoning" in result
        assert len(result["reasoning"]) > 0


# ---------------------------------------------------------------------------
# Scoring tests
# ---------------------------------------------------------------------------

class TestScoring:
    """Tests for the rubric scoring functions."""

    def _make_note_and_output(
        self,
        note_id: str = "test_note",
        category: str = "Emergency",
        key_findings: list[str] | None = None,
    ) -> tuple[ClinicalNote, EvalOutput]:
        if key_findings is None:
            key_findings = ["STEMI", "chest pain"]

        note = ClinicalNote(
            note_id=note_id,
            text="Patient presents with severe chest pain. Assessment: STEMI.",
            expected_category=category,
            expected_key_findings=key_findings,
        )
        output = EvalOutput(
            note_id=note_id,
            classification={"category": category, "confidence": 0.95},
            summary="Patient presents with severe chest pain. Assessment: STEMI diagnosed.",
            entities={"key_findings": key_findings},
        )
        return note, output

    def test_accuracy_score_range(self) -> None:
        """Accuracy score should be between 0 and 1."""
        note, output = self._make_note_and_output()
        score = score_accuracy(note, output)
        assert 0.0 <= score.score <= 1.0
        assert score.rubric == "accuracy"

    def test_completeness_score_range(self) -> None:
        """Completeness score should be between 0 and 1."""
        note, output = self._make_note_and_output()
        score = score_completeness(note, output)
        assert 0.0 <= score.score <= 1.0
        assert score.rubric == "completeness"

    def test_conciseness_score_range(self) -> None:
        """Conciseness score should be between 0 and 1."""
        note, output = self._make_note_and_output()
        score = score_conciseness(note, output)
        assert 0.0 <= score.score <= 1.0
        assert score.rubric == "conciseness"

    def test_clinical_relevance_score_range(self) -> None:
        """Clinical relevance score should be between 0 and 1."""
        note, output = self._make_note_and_output()
        score = score_clinical_relevance(note, output)
        assert 0.0 <= score.score <= 1.0
        assert score.rubric == "clinical_relevance"

    def test_scores_have_reasoning(self) -> None:
        """All scores should include reasoning."""
        note, output = self._make_note_and_output()
        for scorer in [score_accuracy, score_completeness, score_conciseness, score_clinical_relevance]:
            score = scorer(note, output)
            assert score.reasoning, f"{score.rubric} missing reasoning"

    def test_correct_classification_improves_accuracy(self) -> None:
        """Correct classification should give a higher accuracy score."""
        note = ClinicalNote(
            note_id="acc_test",
            text="Emergency case with STEMI",
            expected_category="Emergency",
            expected_key_findings=["STEMI"],
        )

        correct_output = EvalOutput(
            note_id="acc_test",
            classification={"category": "Emergency", "confidence": 0.95},
            summary="STEMI case",
            entities={"key_findings": ["STEMI"]},
        )

        wrong_output = EvalOutput(
            note_id="acc_test",
            classification={"category": "Routine", "confidence": 0.60},
            summary="STEMI case",
            entities={"key_findings": ["STEMI"]},
        )

        correct_score = score_accuracy(note, correct_output)
        wrong_score = score_accuracy(note, wrong_output)
        assert correct_score.score > wrong_score.score


# ---------------------------------------------------------------------------
# Full evaluation tests
# ---------------------------------------------------------------------------

class TestEvaluation:
    """Tests for the full evaluation pipeline."""

    def test_run_evaluation_returns_results(self) -> None:
        """run_evaluation should return EvalResults with data."""
        results = run_evaluation()
        assert isinstance(results, EvalResults)
        assert len(results.note_results) == 10
        assert results.overall_score > 0

    def test_results_have_all_rubrics(self) -> None:
        """Results should have scores for all 4 rubrics."""
        results = run_evaluation()
        expected_rubrics = {"accuracy", "completeness", "conciseness", "clinical_relevance"}
        assert set(results.rubric_means.keys()) == expected_rubrics

    def test_rubric_means_are_valid(self) -> None:
        """Rubric means should be between 0 and 1."""
        results = run_evaluation()
        for rubric, mean in results.rubric_means.items():
            assert 0.0 <= mean <= 1.0, f"{rubric} mean out of range: {mean}"

    def test_results_serialization(self) -> None:
        """Results should serialize to valid JSON."""
        results = run_evaluation()
        data = results.to_dict()
        json_str = json.dumps(data)
        parsed = json.loads(json_str)
        assert "rubric_means" in parsed
        assert "overall_score" in parsed
        assert parsed["note_count"] == 10

    def test_results_save_and_load(self) -> None:
        """Results should save to and load from JSON file."""
        results = run_evaluation()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            filepath = f.name

        try:
            results.save(filepath)
            with open(filepath, "r") as f:
                loaded = json.load(f)
            assert loaded["note_count"] == 10
            assert "rubric_means" in loaded
        finally:
            os.unlink(filepath)

    def test_results_are_deterministic(self) -> None:
        """Two runs with the same data should produce identical scores."""
        results1 = run_evaluation()
        results2 = run_evaluation()

        for rubric in results1.rubric_means:
            assert abs(results1.rubric_means[rubric] - results2.rubric_means[rubric]) < 0.001, (
                f"Non-deterministic scores for {rubric}: "
                f"{results1.rubric_means[rubric]} vs {results2.rubric_means[rubric]}"
            )


# ---------------------------------------------------------------------------
# Run tests
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
