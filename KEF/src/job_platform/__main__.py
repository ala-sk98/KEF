"""Entry point for the job platform worker.

Usage: python -m src.job_platform

Starts the worker loop that polls for pending jobs and executes them.
"""

from src.job_platform.worker import main

if __name__ == "__main__":
    main()
