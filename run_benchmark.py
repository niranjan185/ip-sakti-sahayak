#!/usr/bin/env python
"""Reproducible benchmark runner for IP-SAKTI Sahayak (Task 3.5).

Usage:
    python run_benchmark.py [--dataset data/eval/benchmark_dataset.json] [--output data/eval/benchmark_results.json]
"""

import os
import sys
from pathlib import Path

# Add project root and virtual environment site-packages
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / ".venv" / "Lib" / "site-packages"))

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

import argparse
from backend.app.cli import cmd_evaluate


def main():
    parser = argparse.ArgumentParser(description="Run Multi-Jurisdiction Legal Benchmark Evaluation")
    parser.add_argument(
        "--dataset",
        type=str,
        default="data/eval/benchmark_dataset.json",
        help="Path to benchmark JSON dataset (default: data/eval/benchmark_dataset.json)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/eval/benchmark_results.json",
        help="Path to output results JSON (default: data/eval/benchmark_results.json)",
    )
    args = parser.parse_args()
    cmd_evaluate(args)


if __name__ == "__main__":
    main()

