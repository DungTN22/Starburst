"""Centralized portable path resolution for starburst_runtime_te."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = PROJECT_ROOT / "src"
RESULTS_DIR = PROJECT_ROOT / "results"
FIGURES_DIR = PROJECT_ROOT / "figures"
DELIVERABLES_DIR = PROJECT_ROOT / "deliverables"
ASSETS_DIR = DELIVERABLES_DIR / "assets"
ASSETS_A4_DIR = DELIVERABLES_DIR / "assets_a4"
REPORT_UET_DIR = DELIVERABLES_DIR / "report_uet"


def resolve_starburst_repo() -> Path:
    """Locate the Starburst base repository (override via STARBURST_REPO env var)."""
    env_val = os.environ.get("STARBURST_REPO")
    if env_val:
        return Path(env_val).expanduser().resolve()
    parent_repo = PROJECT_ROOT.parent
    if (parent_repo / "skyburst").is_dir():
        return parent_repo
    return Path(r"C:\Starburst")


STARBURST_REPO = resolve_starburst_repo()
HELIOS_SPLITS_DIR = STARBURST_REPO / "data" / "helios_gpu_splits"
HELIOS_ORIG_LOG = STARBURST_REPO / "data" / "helios_original" / "cluster_log.csv"
OVERLAYS_ROOT = STARBURST_REPO / "reproduction" / "report" / "overlays"


def resolve_philly_log_path() -> Path:
    """Locate the Philly trace log (override via PHILLY_LOG_PATH env var)."""
    env_val = os.environ.get("PHILLY_LOG_PATH")
    if env_val:
        return Path(env_val).expanduser().resolve()
    repo_candidate = STARBURST_REPO / "data" / "philly-traces" / "trace-data" / "cluster_job_log"
    if repo_candidate.exists():
        return repo_candidate
    return Path.home() / "philly-traces" / "trace-data" / "cluster_job_log"


PHILLY_LOG_PATH = resolve_philly_log_path()
