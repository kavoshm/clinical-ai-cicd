# =============================================================================
# CI/CD Pipeline for Clinical AI — Dockerfile
# =============================================================================
# Runs the evaluation pipeline that scores clinical AI outputs against
# baselines and generates PR comments. Provides a Click CLI for running
# evaluations, comparing baselines, formatting comments, and updating
# baselines.
#
# Build:  docker build -t clinical-ai-cicd .
# Run:    docker run clinical-ai-cicd run-eval
# =============================================================================

# --- Stage 1: Base image ---
# Use Python 3.11 slim for a smaller image footprint.
FROM python:3.11-slim AS base

# --- Stage 2: Set working directory ---
WORKDIR /app

# --- Stage 3: Install system dependencies ---
# Build tools needed for native Python package compilation.
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential \
    && rm -rf /var/lib/apt/lists/*

# --- Stage 4: Install Python dependencies ---
# Copy requirements.txt first to leverage Docker layer caching.
# Dependencies change less frequently than source code.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- Stage 5: Copy application source code ---
# Copy source, baselines, test data, and output directories.
COPY src/ src/
COPY baselines/ baselines/
COPY tests/ tests/
COPY outputs/ outputs/

# --- Stage 6: Create non-root user for security ---
# Running as root inside a container is a security risk.
# The appuser needs write access to outputs/ for eval results.
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app
USER appuser

# --- Stage 7: Configure environment ---
# OPENAI_API_KEY is passed at runtime for real (non-synthetic) evaluation.
# Synthetic mode (default) works without an API key.
ENV PYTHONUNBUFFERED=1

# --- Stage 8: Set the CLI as the entry point ---
# The CLI is invoked via `python src/cli.py <command>`.
# Users pass commands and flags after the image name:
#   docker run clinical-ai-cicd run-eval
#   docker run clinical-ai-cicd compare --baseline baselines/baseline_v1.json
#   docker run clinical-ai-cicd format-comment --baseline baselines/baseline_v1.json
#   docker run clinical-ai-cicd update-baseline --name baseline_v3
ENTRYPOINT ["python", "src/cli.py"]

# --- Stage 9: Default command ---
# Show help if no command is provided.
CMD ["--help"]
