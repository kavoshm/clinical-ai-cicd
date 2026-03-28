# Contributing to Clinical AI CI/CD

Thank you for your interest in contributing. This project is a GitHub Actions evaluation pipeline that scores clinical AI outputs against baselines, gates PR merges on quality thresholds, and posts detailed summary comments. Contributions that improve evaluation accuracy, baseline management, or reporting are especially welcome.

## Development Setup

```bash
git clone https://github.com/kavosh-monfared/clinical-ai-cicd.git
cd clinical-ai-cicd
pip install -r requirements.txt
```

No API key is needed -- the evaluation harness uses deterministic synthetic scoring by default.

## Running Tests

```bash
# Full test suite
python -m pytest tests/ -v

# Specific modules
python -m pytest tests/test_eval_runner.py -v
python -m pytest tests/test_baseline_compare.py -v
python -m pytest tests/test_pr_commenter.py -v
python -m pytest tests/test_integration.py -v
```

All tests must pass before submitting a pull request.

## Code Style

- **Type hints** on all function signatures and return types.
- **Pydantic models** for structured data where applicable.
- **Click CLI** conventions in `src/cli.py`. New commands should follow existing patterns.
- Baseline JSON files in `baselines/` must follow the established schema (see `baseline_v1.json` for reference).
- Keep scoring logic deterministic. Synthetic scores must produce identical results across identical runs.

## Submitting Changes

1. Fork the repository and create a feature branch (`git checkout -b feature/your-feature`).
2. Make your changes with tests covering new behavior.
3. Run the full test suite and confirm all tests pass.
4. If your change affects scoring or comparison logic, run `python src/cli.py run-eval` and `python src/cli.py compare --baseline baselines/baseline_v1.json` to verify results.
5. Open a pull request against `main` with a clear description of what changed and why.

## Clinical Safety Considerations

This pipeline serves as the quality gate for clinical AI systems. Regressions in the gate itself can allow unsafe outputs to reach production. If your change modifies any of the following, take extra care:

- **Scoring logic** (`src/eval_runner.py`) -- The scoring functions determine whether clinical outputs meet quality thresholds. A bug in scoring can silently pass dangerous regressions.
- **Threshold and comparison logic** (`src/baseline_compare.py`) -- The 10% regression threshold is calibrated to absorb natural LLM variance while catching meaningful regressions. Do not raise thresholds without documenting the justification.
- **Per-rubric gating** -- The pipeline gates on each rubric independently so that a drop in accuracy cannot be masked by an improvement in conciseness. Do not switch to overall-score-only gating.
- **Baseline files** (`baselines/*.json`) -- Baselines encode the quality bar. Updates require explicit justification in `change_notes`. Never update a baseline to work around a failing gate without addressing the underlying regression.

## Questions

Open an issue with the `[QUESTION]` prefix if you have questions about the codebase or contribution process.
