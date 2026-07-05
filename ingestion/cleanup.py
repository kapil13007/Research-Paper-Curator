"""Remove temp PDFs and intermediate artifacts after a run."""
import os
import shutil

from ingestion.config import IngestConfig


def clean_workdir() -> None:
    if os.path.isdir(IngestConfig.WORK_DIR):
        shutil.rmtree(IngestConfig.WORK_DIR, ignore_errors=True)
    print(f"[cleanup] removed {IngestConfig.WORK_DIR}")
