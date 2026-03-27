"""
CLI Interface for Clinical AI CI/CD Pipeline

Commands:
  run-eval          Run the evaluation harness
  compare           Compare current results to baseline
  update-baseline   Set current results as a new baseline
  format-comment    Generate a PR comment markdown
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Determine the project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Add project root to sys.path for imports
sys.path.insert(0, str(PROJECT_ROOT))

try:
    import click
except ImportError:
    # Fallback if click is not installed -- provide a minimal argparse CLI
    print("Warning: 'click' package not found. Install with: pip install click")
    print("Falling back to basic argument parsing.\n")

    import argparse

    def main_fallback() -> None:
        parser = argparse.ArgumentParser(description="Clinical AI CI/CD CLI")
        sub = parser.add_subparsers(dest="command")

        run_eval_p = sub.add_parser("run-eval")
        run_eval_p.add_argument("--output", default=None)
        run_eval_p.add_argument("--test-dir", default=None)

        compare_p = sub.add_parser("compare")
        compare_p.add_argument("--baseline", required=True)
        compare_p.add_argument("--current", default=None)
        compare_p.add_argument("--threshold", type=float, default=0.10)

        update_p = sub.add_parser("update-baseline")
        update_p.add_argument("--current", default=None)
        update_p.add_argument("--name", default=None)

        comment_p = sub.add_parser("format-comment")
        comment_p.add_argument("--baseline", required=True)
        comment_p.add_argument("--current", default=None)
        comment_p.add_argument("--output", default=None)

        args = parser.parse_args()
        if args.command == "run-eval":
            _run_eval(args.output, args.test_dir)
        elif args.command == "compare":
            _compare(args.baseline, args.current, args.threshold)
        elif args.command == "update-baseline":
            _update_baseline(args.current, args.name)
        elif args.command == "format-comment":
            _format_comment(args.baseline, args.current, args.output)
        else:
            parser.print_help()

    main_fallback()
    sys.exit(0)


from src.eval_runner import run_evaluation
from src.baseline_compare import compare_to_baseline, format_comparison_text
from src.pr_commenter import generate_pr_comment, save_comment


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------

def _run_eval(output: str | None, test_dir: str | None) -> dict:
    """Run the evaluation and optionally save results."""
    results = run_evaluation(test_dir=test_dir)

    if output:
        results.save(output)
    else:
        # Save to default location
        default_output = str(PROJECT_ROOT / "outputs" / "current_results.json")
        results.save(default_output)

    return results.to_dict()


def _compare(baseline: str, current: str | None, threshold: float) -> str:
    """Compare current results to baseline."""
    # Resolve paths relative to project root
    baseline_path = str(PROJECT_ROOT / baseline) if not os.path.isabs(baseline) else baseline

    current_path = None
    current_data = None

    if current:
        current_path = str(PROJECT_ROOT / current) if not os.path.isabs(current) else current
    else:
        # Try default location
        default_current = str(PROJECT_ROOT / "outputs" / "current_results.json")
        if os.path.exists(default_current):
            current_path = default_current
        else:
            # Run eval first
            print("No current results found. Running evaluation...")
            results = run_evaluation()
            current_data = results.to_dict()

    result = compare_to_baseline(
        baseline_path=baseline_path,
        current_path=current_path,
        current_data=current_data,
        threshold=threshold,
    )

    text = format_comparison_text(result)
    print(text)
    return text


def _update_baseline(current: str | None, name: str | None) -> None:
    """Update baseline from current results."""
    # Load current results
    if current:
        current_path = str(PROJECT_ROOT / current) if not os.path.isabs(current) else current
        with open(current_path, "r") as f:
            current_data = json.load(f)
    else:
        default_current = str(PROJECT_ROOT / "outputs" / "current_results.json")
        if os.path.exists(default_current):
            with open(default_current, "r") as f:
                current_data = json.load(f)
        else:
            print("No current results found. Run evaluation first.")
            return

    # Build baseline format
    rubric_means = current_data.get("rubric_means", {})
    rubric_scores = current_data.get("rubric_scores", {})

    if not rubric_scores and rubric_means:
        rubric_scores = {
            rubric: {"mean": score, "per_note": {}}
            for rubric, score in rubric_means.items()
        }

    baseline_name = name or f"baseline_v{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    baseline = {
        "baseline_version": baseline_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "created_by": "kavosh",
        "description": f"Auto-generated baseline from eval run {current_data.get('run_id', 'unknown')}",
        "model": current_data.get("model", "unknown"),
        "rubric_scores": rubric_scores,
        "overall_score": current_data.get("overall_score", 0.0),
        "note_count": current_data.get("note_count", 0),
        "rubric_count": len(rubric_means),
    }

    output_path = PROJECT_ROOT / "baselines" / f"{baseline_name}.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(baseline, f, indent=2)

    print(f"Baseline saved to {output_path}")


def _format_comment(baseline: str, current: str | None, output: str | None) -> None:
    """Generate a PR comment markdown."""
    baseline_path = str(PROJECT_ROOT / baseline) if not os.path.isabs(baseline) else baseline

    current_path = None
    current_data = None

    if current:
        current_path = str(PROJECT_ROOT / current) if not os.path.isabs(current) else current
    else:
        default_current = str(PROJECT_ROOT / "outputs" / "current_results.json")
        if os.path.exists(default_current):
            current_path = default_current
        else:
            print("No current results found. Running evaluation...")
            results = run_evaluation()
            current_data = results.to_dict()

    result = compare_to_baseline(
        baseline_path=baseline_path,
        current_path=current_path,
        current_data=current_data,
    )

    commit_sha = os.environ.get("GITHUB_SHA", "local")
    run_id = os.environ.get("GITHUB_RUN_ID", "local-run")

    comment = generate_pr_comment(
        result,
        run_id=run_id,
        commit_sha=commit_sha,
    )

    if output:
        output_path = str(PROJECT_ROOT / output) if not os.path.isabs(output) else output
        save_comment(comment, output_path)
    else:
        print(comment)


# ---------------------------------------------------------------------------
# Click CLI
# ---------------------------------------------------------------------------

@click.group()
def cli() -> None:
    """Clinical AI CI/CD Pipeline CLI."""
    pass


@cli.command("run-eval")
@click.option("--output", "-o", default=None, help="Output file path for results JSON")
@click.option("--test-dir", default=None, help="Directory containing test note files")
def cmd_run_eval(output: str | None, test_dir: str | None) -> None:
    """Run the evaluation harness against the test set."""
    _run_eval(output, test_dir)


@cli.command("compare")
@click.option("--baseline", "-b", required=True, help="Path to baseline JSON file")
@click.option("--current", "-c", default=None, help="Path to current results JSON file")
@click.option("--threshold", "-t", default=0.10, type=float, help="Regression threshold (default: 0.10)")
def cmd_compare(baseline: str, current: str | None, threshold: float) -> None:
    """Compare current evaluation results to a baseline."""
    _compare(baseline, current, threshold)


@cli.command("update-baseline")
@click.option("--current", "-c", default=None, help="Path to current results JSON file")
@click.option("--name", "-n", default=None, help="Name for the new baseline")
def cmd_update_baseline(current: str | None, name: str | None) -> None:
    """Set current results as a new baseline."""
    _update_baseline(current, name)


@cli.command("format-comment")
@click.option("--baseline", "-b", required=True, help="Path to baseline JSON file")
@click.option("--current", "-c", default=None, help="Path to current results JSON file")
@click.option("--output", "-o", default=None, help="Output file path for the markdown comment")
def cmd_format_comment(baseline: str, current: str | None, output: str | None) -> None:
    """Generate a formatted PR comment markdown."""
    _format_comment(baseline, current, output)


if __name__ == "__main__":
    cli()
