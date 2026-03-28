# CI/CD Pipeline for Clinical AI

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-4f7cac?style=flat-square&logo=python&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-CI%2FCD-b85450?style=flat-square&logo=githubactions&logoColor=white)
![License: MIT](https://img.shields.io/badge/License-MIT-4a7c59?style=flat-square)

A GitHub Actions workflow that runs an evaluation harness on every push, compares results to a versioned baseline, gates pull request merges on quality thresholds, and posts a detailed summary comment to the PR. Built for clinical AI systems where quality regressions carry real patient safety implications.

---

## Architecture

![CI/CD Architecture](docs/images/cicd_architecture.png)

```mermaid
flowchart TD
    A["Git Push / PR"] --> B["GitHub Actions\neval-gate.yml"]
    B --> C["Run Eval Harness\n(10 notes x 4 rubrics)"]
    C --> D["Score Results\naccuracy, completeness,\nconciseness, clinical relevance"]
    D --> E["Baseline Comparator\n(load versioned baseline)"]
    E --> F{"Per-Rubric\nDelta Check"}
    F -- "all rubrics\nwithin -10%" --> G["PASS"]
    F -- "any rubric\ndropped > 10%" --> H["FAIL"]
    G --> I["PR Comment\n(score table + recommendations)"]
    H --> I
    I --> J["Upload Artifacts\n(30-day retention)"]

    style A fill:#e3f2fd,stroke:#1565c0
    style G fill:#e8f5e9,stroke:#2e7d32
    style H fill:#ffebee,stroke:#c62828
    style F fill:#fff3e0,stroke:#e65100
    style I fill:#f3e5f5,stroke:#6a1b9a
```

The pipeline follows a linear flow from code change to quality gate:

1. A developer pushes code or opens a pull request
2. GitHub Actions triggers the evaluation workflow
3. The **Eval Runner** processes 10 clinical test notes through classification and summarization, scoring each on 4 rubrics
4. The **Baseline Comparator** loads the latest baseline and calculates per-rubric percentage changes
5. A **Pass/Fail gate** determines whether any rubric dropped more than 10% from the baseline
6. A formatted **PR Comment** is posted with a score comparison table, per-rubric status, and actionable recommendations

---

## How It Works

### Step 1: Evaluation Harness

The eval runner (`src/eval_runner.py`) processes each of the 10 clinical test notes through:

- **Classification** -- Assigns a category (Emergency, Routine, Follow-up, Referral)
- **Summarization** -- Generates a concise clinical summary
- **Entity extraction** -- Identifies key clinical findings

Each output is then scored on 4 rubrics:

| Rubric | What It Measures |
|--------|-----------------|
| **Accuracy** | Correctness of classification and extracted facts |
| **Completeness** | Coverage of key clinical information |
| **Conciseness** | Appropriate brevity without losing critical details |
| **Clinical Relevance** | Focus on clinically actionable information |

### Step 2: Baseline Comparison

The comparator (`src/baseline_compare.py`) loads the latest baseline and calculates the percentage change for each rubric. The 10% threshold absorbs natural LLM score variance while catching meaningful regressions.

![Baseline Comparison](docs/images/baseline_comparison.png)

The chart above shows the actual score evolution from Baseline v1 (GPT-4o-mini) to Baseline v2 (GPT-4o). Accuracy, completeness, and clinical relevance all improved after the model upgrade. Conciseness decreased slightly (-1.2%) due to more detailed structured outputs -- an expected and acceptable trade-off.

### Step 3: Pass/Fail Gate

The gate evaluates each rubric independently. A single overall score could hide regressions in individual dimensions -- a drop in accuracy masked by an improvement in conciseness, for example.

![Pass/Fail Gate](docs/images/eval_pass_fail.png)

The chart compares a passing eval run against a failing one. In the failing scenario, a prompt regression caused accuracy to drop to 0.720 (-17.2%) and clinical relevance to 0.750 (-15.7%), both well below the 10% threshold line. Completeness and conciseness remained within bounds.

### Step 4: Score Trends

Tracking scores across baseline versions reveals the impact of model upgrades and prompt changes over time.

![Score Trends](docs/images/score_trends.png)

The transition from v1 to v2 shows the effect of upgrading from GPT-4o-mini to GPT-4o and refining the summarization prompt. Three rubrics improved while conciseness saw a minor, expected decrease.

### Step 5: PR Comment

A formatted markdown comment is posted to the pull request with:

- Overall pass/fail status
- Score comparison table with deltas and trend indicators
- Collapsible per-rubric details
- Actionable recommendations

#### Sample PR Comment (Passing)

```markdown
## Clinical AI Eval Results

> **Status: PASSED** -- All rubrics are within the 10% regression threshold.

### Score Comparison

| Rubric             | Baseline | Current | Delta   | Status |
|--------------------|----------|---------|---------|--------|
| Accuracy           | 0.870    | 0.885   | +1.72%  | PASS   |
| Completeness       | 0.845    | 0.830   | -1.78%  | PASS   |
| Conciseness        | 0.820    | 0.810   | -1.22%  | PASS   |
| Clinical Relevance | 0.890    | 0.900   | +1.12%  | PASS   |
| **Overall**        | **0.856**| **0.856**| **+0.00%** | PASS |

### Recommendations

All rubrics are within acceptable thresholds. No action required.

**Notable improvements:**
- Accuracy: +1.7% improvement
- Clinical Relevance: +1.1% improvement

Consider updating the baseline to capture these improvements:
`python src/cli.py update-baseline`
```

---

## GitHub Actions Workflow

The workflow is defined in `.github/workflows/eval-gate.yml` and triggers on:

- **Push** to `main` or `develop` branches (when `src/`, `baselines/`, `tests/`, or the workflow file changes)
- **Pull requests** targeting `main`

### Workflow Steps

```
1. Checkout code
2. Set up Python 3.11 with pip cache
3. Install dependencies from requirements.txt
4. Run unit tests (pytest)
5. Run evaluation harness (10 notes x 4 rubrics)
6. Compare results to baseline (10% threshold)
7. Generate PR comment markdown
8. Post/update PR comment via GitHub Script
9. Upload eval results as artifact (30-day retention)
10. Gate check -- exit 1 if any rubric failed
```

The workflow uses `actions/github-script@v7` to find and update an existing bot comment (rather than creating duplicates on each push), and uploads results as artifacts for audit trails.

### Required Permissions

```yaml
permissions:
  contents: read
  pull-requests: write
```

---

## Baseline Management

Baselines are versioned JSON files committed to the repository in `baselines/`. Each baseline contains per-note scores across all rubrics, along with metadata about the model, prompt versions, and change rationale.

![Baseline Comparison](docs/images/baseline_comparison.png)

### Baseline Format

```json
{
  "baseline_version": "v2",
  "created_at": "2025-02-01T14:30:00Z",
  "created_by": "kavosh",
  "model": "gpt-4o",
  "prompt_versions": {
    "classification": "classify_v1",
    "summarization": "summarize_v2"
  },
  "change_notes": "Upgraded model from gpt-4o-mini to gpt-4o...",
  "rubric_scores": {
    "accuracy": { "mean": 0.905, "per_note": { ... } },
    "completeness": { "mean": 0.880, "per_note": { ... } },
    "conciseness": { "mean": 0.810, "per_note": { ... } },
    "clinical_relevance": { "mean": 0.915, "per_note": { ... } }
  },
  "overall_score": 0.878
}
```

### When to Update the Baseline

- After intentional improvements (prompt changes, model upgrades)
- Never automatically -- always requires an explicit CLI command
- Always include the change reason in the baseline metadata

```bash
python src/cli.py update-baseline --name baseline_v3
```

---

## Test Set Coverage

The test set contains 10 clinical notes spanning 4 categories and varying levels of urgency, ensuring the pipeline is evaluated across realistic clinical scenarios.

![Test Coverage](docs/images/test_coverage.png)

| Category | Count | Notes | Clinical Scenarios |
|----------|-------|-------|--------------------|
| **Emergency** | 3 | #001, #007, #009 | STEMI, anaphylaxis, ischemic stroke |
| **Referral** | 1 | #006 | Chronic tension headache |
| **Routine** | 3 | #002, #004, #008 | Diabetes management, chronic cough, well-child check |
| **Follow-up** | 3 | #003, #005, #010 | Post-cholecystectomy, laceration repair, knee replacement |

---

## CLI Usage

The CLI (`src/cli.py`) provides four commands for local development and CI integration:

```bash
# Run the evaluation harness
python src/cli.py run-eval
python src/cli.py run-eval --output outputs/results.json
python src/cli.py run-eval --test-dir tests/test_set

# Compare current results to a baseline
python src/cli.py compare --baseline baselines/baseline_v1.json
python src/cli.py compare --baseline baselines/baseline_v1.json --current outputs/results.json
python src/cli.py compare --baseline baselines/baseline_v1.json --threshold 0.05

# Generate a PR comment markdown
python src/cli.py format-comment --baseline baselines/baseline_v1.json
python src/cli.py format-comment --baseline baselines/baseline_v1.json --output outputs/comment.md

# Update baseline after intentional improvements
python src/cli.py update-baseline --name baseline_v3
python src/cli.py update-baseline --current outputs/results.json --name baseline_v3
```

---

## Testing

Unit tests, integration tests, and PR commenter tests cover the full pipeline:

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test modules
python -m pytest tests/test_eval_runner.py -v
python -m pytest tests/test_baseline_compare.py -v
python -m pytest tests/test_pr_commenter.py -v
python -m pytest tests/test_integration.py -v
```

### Test Coverage

| Module | Tests | What They Cover |
|--------|-------|-----------------|
| `test_eval_runner.py` | 14 | Test set loading, classification, scoring functions, full pipeline, serialization, determinism |
| `test_baseline_compare.py` | 12 | Rubric comparison, threshold logic, edge cases, format extraction, serialization, error handling |
| `test_pr_commenter.py` | 45 | Status indicators, comment generation (pass/fail), metadata inclusion, recommendations, rubric-specific advice, file output, markdown structure, edge cases |
| `test_integration.py` | 18 | Full end-to-end pipeline (load notes -> evaluate -> compare -> comment), serialization roundtrip, cross-baseline comparison, pass/fail scenario propagation, data consistency |

Key test properties verified:
- All scores fall within [0, 1]
- All 4 rubrics are present in results
- Results are deterministic across identical runs
- Exact threshold boundary (-10.0%) passes; just beyond (-10.1%) fails
- Zero baseline scores do not cause division by zero
- Missing baseline files raise appropriate errors
- Full pipeline composes correctly end-to-end (integration)
- PR comments contain correct structure, rubric names, and markdown tables
- Comparison deltas are mathematically consistent with baseline and current scores
- Serialized results survive roundtrip through JSON and remain valid for comparison

---

## Project Structure

```
clinical-ai-cicd/
├── .github/workflows/
│   └── eval-gate.yml              # GitHub Actions workflow
├── baselines/
│   ├── baseline_v1.json           # Initial baseline (GPT-4o-mini)
│   └── baseline_v2.json           # Updated baseline (GPT-4o)
├── src/
│   ├── __init__.py
│   ├── eval_runner.py             # Evaluation harness (scoring + processing)
│   ├── baseline_compare.py        # Baseline comparison logic
│   ├── pr_commenter.py            # PR comment markdown generator
│   └── cli.py                     # Click CLI interface
├── tests/
│   ├── __init__.py
│   ├── test_set/                  # 10 clinical note JSON files
│   │   ├── note_001.json          # Emergency: Chest pain / STEMI
│   │   ├── note_002.json          # Routine: Diabetes follow-up
│   │   ├── ...
│   │   └── note_010.json          # Follow-up: Knee replacement
│   ├── test_eval_runner.py        # Unit tests for eval runner
│   ├── test_baseline_compare.py   # Unit tests for comparator
│   ├── test_pr_commenter.py       # Unit tests for PR comment formatter
│   └── test_integration.py        # End-to-end integration tests
├── outputs/
│   ├── eval_results_passing.json  # Sample passing eval results
│   ├── eval_results_failing.json  # Sample failing eval results
│   └── sample_pr_comment.md       # Sample formatted PR comment
├── scripts/
│   └── generate_figures.py        # Documentation figure generator
├── docs/images/                   # Generated PNG figures
├── requirements.txt
├── .gitignore
├── LICENSE
└── README.md
```

---

## Design Decisions

### 1. Synthetic Scoring over Live API Calls

The eval harness uses deterministic synthetic scores in CI to avoid API costs, rate limits, and non-determinism. Real API-based evals run on a separate schedule (nightly). This means CI runs are fast, free, and reproducible -- critical for a quality gate that runs on every push.

### 2. 10% Regression Threshold

Chosen to allow minor score fluctuations (LLM non-determinism) while catching meaningful regressions. This was tuned by observing score variance across 50 identical runs. A 2-5% fluctuation is normal with `temperature=0`; 10% indicates a genuine problem.

### 3. Per-Rubric Gating (Not Overall Score)

A single overall score could hide regressions in individual dimensions. Per-rubric gating ensures that a drop in accuracy is not masked by an improvement in conciseness. In clinical AI, a regression in accuracy has different implications than a regression in conciseness.

### 4. Baseline Versioning in the Repository

Baselines are committed to the repo (not external storage) so that every commit has a clear record of what quality bar it was measured against. This creates an auditable history of quality expectations alongside the code that produces them.

### 5. PR Comment over Status Check

A status check gives pass/fail, but the PR comment provides context: which rubrics changed, by how much, and what to do about it. Developers can see the quality impact of their changes without leaving the PR page.

### 6. Comment Update Instead of Append

The workflow finds and updates an existing bot comment rather than creating duplicates on each push. This keeps the PR conversation clean and makes it easy to see the latest quality status at a glance.

---

## Synthetic vs Real Evaluation

The CI pipeline uses **deterministic synthetic scoring** by default. This guarantees fast, free, reproducible evaluations on every push. However, synthetic scores are a proxy -- they simulate LLM judgment using heuristic rules (keyword matching, length ratios, structural checks) rather than actual model-based evaluation.

### The Correlation Question

A critical open question is: **how well do synthetic scores predict real LLM evaluation scores?** If synthetic accuracy of 0.88 corresponds to a real LLM-judged accuracy of 0.72, the quality gate may be passing changes that a production evaluator would flag.

### Running a Correlation Study

To establish correlation between synthetic and real scores:

1. Run the evaluation in both modes on the same test set
2. Compare per-rubric scores across all 10 notes
3. Compute Pearson/Spearman correlation coefficients
4. Document the mapping and confidence intervals

```bash
# Synthetic mode (default, used in CI)
python src/cli.py run-eval --output outputs/synthetic_results.json

# Real mode (requires OPENAI_API_KEY, used for validation)
USE_LLM_SCORING=true python src/cli.py run-eval --output outputs/real_results.json

# Compare the two result sets
python src/cli.py compare \
  --baseline outputs/synthetic_results.json \
  --current outputs/real_results.json
```

### Recommendation

Run the correlation study at least once per model upgrade. If correlation drops below 0.80 on any rubric, recalibrate the synthetic scoring heuristics. The synthetic scores are valuable for CI gating, but they must be periodically validated against real LLM evaluation to remain trustworthy.

---

## Baseline Management Policy

Baselines encode the quality bar for the clinical AI system. Updating a baseline is an explicit decision with patient safety implications -- it should never be automated or taken lightly.

### Approval Process

1. **Proposal**: Developer runs the evaluation, confirms improvements, and opens a PR with the new baseline file and a clear rationale in `change_notes`
2. **Review**: At least one designated reviewer (clinical AI lead or senior engineer) must approve baseline changes. The reviewer verifies:
   - The improvement is intentional (model upgrade, prompt refinement), not accidental
   - No rubric has regressed without documented justification
   - The `change_notes` field explains *why* the quality bar is moving
3. **Merge**: Baseline PRs are merged only after review approval. The new baseline takes effect on subsequent CI runs

### When to Update

- After intentional improvements (prompt changes, model upgrades) that produce measurably better scores
- After validating that synthetic score improvements correlate with real LLM score improvements
- Never as a workaround to make a failing CI gate pass without addressing the underlying regression

### When Not to Update

- To bypass a failing quality gate without investigating the cause
- Automatically or on a schedule -- baselines require human judgment
- After unverified changes where the source of improvement is unclear

### Rollback Procedure

If a baseline update proves problematic (e.g., a downstream regression is discovered after merge):

1. **Revert the baseline file** to the previous version: `git revert <commit-sha-of-baseline-update>`
2. **Re-run CI** to confirm the reverted baseline catches the regression
3. **Document the rollback** in the commit message and in a follow-up `change_notes` entry
4. **Investigate** why the original baseline update was approved and whether the review process needs strengthening

### Version History

All baselines are committed to `baselines/` with monotonically increasing version numbers. Git history provides a complete audit trail of every quality bar change, who approved it, and why.

---

## Monitoring & Observability

The CI pipeline runs on every push and PR, but without observability, failures can go unnoticed. This section defines what to track and how to detect problems early.

### Key Metrics

| Metric | Source | Why It Matters |
|--------|--------|---------------|
| Per-rubric mean scores (per run) | `outputs/current_results.json` | Track quality trends over time |
| Pass/fail rate (per week) | GitHub Actions run history | Detect increasing failure frequency |
| Evaluation latency (wall clock) | GitHub Actions step duration | Catch slowdowns from model changes or test set growth |
| Per-note score variance | Eval results `per_note` data | Identify unstable notes that cause flaky gates |
| Baseline age (days since last update) | `baselines/*.json` `created_at` field | Stale baselines may mask drift |

### Alerting Strategy

- **Gate failure on `main`**: Immediate notification (Slack/email). Any failure on the main branch means a regression reached production code
- **Consecutive PR failures (3+)**: Alert the team lead. Repeated failures may indicate a systemic issue (model degradation, test set staleness) rather than isolated bad PRs
- **Evaluation timeout (>10 min)**: Alert on infrastructure issues. The synthetic pipeline should complete in seconds; prolonged runs suggest environmental problems
- **Baseline staleness (>90 days)**: Periodic reminder to validate that the current baseline still reflects production quality expectations

### Dashboard Design

A monitoring dashboard should surface:

1. **Score trend chart**: Per-rubric means plotted over the last 30 runs, with the baseline as a horizontal reference line and the threshold band shaded
2. **Pass/fail history**: Binary pass/fail per run, color-coded, to spot streaks of failures
3. **Rubric heatmap**: Per-note x per-rubric grid for the latest run, highlighting cells below threshold in red
4. **Baseline timeline**: Vertical markers showing when baselines were updated, overlaid on the score trend chart

Data for the dashboard can be sourced from GitHub Actions artifacts (30-day retention) or from a lightweight metrics store populated by a post-eval script.

---

## Known Limitations

### Per-Note Regression Detection

The current quality gate operates on **aggregate rubric means only**. A single note could regress catastrophically (e.g., an Emergency note misclassified as Routine) while the mean across all 10 notes remains above the threshold.

**Example**: If `note_009` (ischemic stroke) drops from 0.95 to 0.40 on accuracy, the per-rubric mean might only fall from 0.905 to 0.850 -- a -6.1% change that passes the 10% gate. The stroke note is effectively misclassified, but the aggregate gate does not flag it.

**Risk**: In clinical AI, a single catastrophic misclassification can have patient safety consequences. Aggregate-only gating masks individual note regressions behind stable averages.

**Mitigation (future)**: Add per-note threshold checks that flag any individual note dropping more than 20% from its baseline score. This requires storing per-note scores in the baseline (already present in the `per_note` fields) and adding a secondary gate that evaluates note-level changes alongside rubric-level aggregates.

---

## Future Improvements

- **Temporal analysis**: Track evaluation scores over time across runs, not just current vs baseline. Plot trend charts showing whether the model is improving or degrading over weeks and months. This provides the operational view a clinical AI team needs for long-term quality management.

- **Multi-model comparison**: Run the same test set through multiple models (GPT-4o, GPT-4o-mini, Claude, Gemini) and compare on all rubrics. This is critical for model selection decisions in healthcare where cost, latency, and quality must be balanced.

- **Evaluation caching**: If the same note + same model version produces the same evaluation, cache the result. This reduces API costs for re-runs and speeds up CI when only non-model code has changed.

- **Adversarial test cases**: Expand beyond the current 10-note test set with deliberately challenging inputs: ambiguous notes, contradictory information, extremely short notes, notes with misspellings and non-standard abbreviations, and notes that blur category boundaries. These stress-test the pipeline's robustness.

- **Per-note regression gating**: As described in Known Limitations, add a secondary gate that checks individual note scores against their baseline values, not just rubric-level aggregates.

- **Nightly real-evaluation job**: Separate from PR-gated CI. Run real LLM evaluation on a larger test set (50+ notes) on a schedule to catch model drift that synthetic PR-level checks might miss.

- **Evaluation cost tracking**: When using real LLM evaluation, track tokens per evaluation, cost per run, and cost trends over time. This matters for budget planning and demonstrates operational maturity.

---

## Challenges

### Flaky Evals

LLM outputs are non-deterministic. Even with `temperature=0`, minor variations in outputs can cause score fluctuations of 2-5%. Mitigations:
- Use `temperature=0` and set seeds where supported
- Run each test case 3x and average scores
- Use the 10% threshold to absorb natural variance

### Score Variance Across Rubrics

Different rubric dimensions have different natural variance. Accuracy scores tend to be stable; conciseness scores can fluctuate more due to their sensitivity to output length. Future improvement: per-rubric thresholds tuned to each dimension's observed variance.

### Baseline Management

When should the baseline be updated? Too often and regressions sneak through. Too rarely and minor improvements never get captured. The approach requires explicit CLI commands and change documentation in the baseline metadata, ensuring baselines are updated only on intentional improvements.

### Prompt Regression Detection

The failing eval scenario (`eval_results_failing.json`) demonstrates a real risk: a prompt template accidentally reverted to v0 during a refactor. The classification prompt lost category-specific instructions, causing misclassifications of Follow-up and Referral notes. Without the CI gate, this regression would have reached production.

---

## What I Learned

- **Evaluation is a first-class concern.** Investing in eval infrastructure pays off immediately. It catches regressions that manual testing misses and creates accountability for quality.

- **Non-determinism requires statistical thinking.** Binary pass/fail is the wrong model for LLM outputs. Thresholds, averages, and confidence intervals are essential. The 10% threshold is not arbitrary -- it is calibrated to the observed variance.

- **CI/CD for AI is different from CI/CD for software.** Traditional CI tests are binary (pass or fail). AI CI must handle continuous quality metrics, acceptable variance ranges, and graceful degradation. A score drop from 0.87 to 0.85 is not the same as a test failure.

- **PR comments are powerful feedback loops.** Seeing quality scores on every PR changes how developers think about prompt changes and model upgrades. It makes quality visible and actionable at the point of decision.

- **Baselines encode institutional knowledge.** A baseline is not just a set of numbers -- it records what model was used, what prompts were active, and why the quality bar was set where it is. This metadata is as valuable as the scores themselves.

---

## Setup

```bash
# Clone the repository
git clone https://github.com/kavosh-monfared/clinical-ai-cicd.git
cd clinical-ai-cicd

# Install dependencies
pip install -r requirements.txt

# Run the evaluation locally
python src/cli.py run-eval

# Compare to baseline
python src/cli.py compare --baseline baselines/baseline_v1.json

# Run tests
python -m pytest tests/ -v

# Generate documentation figures
python scripts/generate_figures.py
```

---

## Docker

### Build the Image

```bash
docker build -t clinical-ai-cicd .
```

### Run with Docker

```bash
# Show available CLI commands
docker run clinical-ai-cicd --help

# Run the evaluation harness (synthetic mode, no API key needed)
docker run clinical-ai-cicd run-eval

# Run evaluation with real LLM scoring (requires API key)
docker run -e OPENAI_API_KEY=sk-your-key-here clinical-ai-cicd run-eval

# Compare current results to a baseline
docker run clinical-ai-cicd compare --baseline baselines/baseline_v1.json

# Generate a PR comment markdown
docker run clinical-ai-cicd format-comment --baseline baselines/baseline_v1.json
```

To persist evaluation results across runs, mount a volume:

```bash
docker run -v $(pwd)/outputs:/app/outputs \
    clinical-ai-cicd run-eval --output outputs/results.json
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.
