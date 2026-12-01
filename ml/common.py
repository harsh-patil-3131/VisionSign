"""Shared helpers for the Stage 2 scripts.

The keypoint extraction and metrics code is loaded directly from the backend (single source of truth),
without importing the backend package (which needs the web dependencies).
"""
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(os.path.dirname(ROOT), "backend")
SEQ_LEN = 30
FEATURES = 1662
DEFAULT_SIGNS = ["HELLO", "THANK YOU", "YES"]  # the Stage 2 3-sign dataset


def _load(name: str, rel_path: str):
    path = os.path.join(BACKEND, rel_path)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


keypoints = _load("vs_keypoints", os.path.join("app", "vision", "keypoints.py"))
metrics = _load("vs_metrics", os.path.join("app", "pipeline", "metrics.py"))


def label_dir(label: str) -> str:
    """Folder name for a label ('THANK YOU' -> 'THANK_YOU')."""
    return label.upper().replace(" ", "_")


def dir_label(name: str) -> str:
    return name.upper().replace("_", " ")
