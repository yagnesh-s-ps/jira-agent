#!/usr/bin/env python3
"""Entry point for the Bug Trend Analysis RAG Assistant."""

import sys
import subprocess
import os
from pathlib import Path


def main():
    """Run the Streamlit application."""
    # Ensure we're in the project root directory
    project_root = Path(__file__).parent.resolve()
    os.chdir(project_root)

    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "src/app.py",
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false"
    ])


if __name__ == "__main__":
    main()
