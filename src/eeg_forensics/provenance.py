from __future__ import annotations

import hashlib
import importlib
import importlib.metadata
import json
import subprocess
import sys
from pathlib import Path
from typing import Any


def configuration_hash(config: dict[str, Any]) -> str:
    payload = json.dumps(
        config,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode()
    return hashlib.sha256(payload).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit(path: Path | None = None) -> str | None:
    command = ["git"]
    if path is not None:
        command.extend(["-C", str(path)])
    command.extend(["rev-parse", "HEAD"])

    try:
        return subprocess.check_output(
            command,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def git_worktree_status(path: Path | None = None) -> dict[str, Any]:
    command = ["git"]
    if path is not None:
        command.extend(["-C", str(path)])
    command.extend(["status", "--porcelain", "--untracked-files=all"])

    try:
        output = subprocess.check_output(
            command,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return {
            "available": False,
            "is_clean": None,
            "modified_files": [],
        }

    modified_files = [
        line[3:].strip()
        for line in output.splitlines()
        if len(line) >= 4
    ]

    return {
        "available": True,
        "is_clean": not modified_files,
        "modified_files": modified_files,
    }


def software_versions() -> dict[str, str]:
    versions = {"python": sys.version.split()[0]}

    try:
        versions["eeg-preprocessing-forensics"] = (
            importlib.metadata.version("eeg-preprocessing-forensics")
        )
    except importlib.metadata.PackageNotFoundError:
        versions["eeg-preprocessing-forensics"] = "not-installed"

    for name in ["mne", "numpy", "scipy", "pandas", "matplotlib", "yaml"]:
        try:
            module = importlib.import_module(name)
            versions[name] = getattr(module, "__version__", "unknown")
        except ImportError:
            versions[name] = "not-installed"

    return versions


def classify_source_verification(
    *,
    source_kind: str,
    raw_sha256: str,
    expected_sha256: str | None,
) -> str:
    if expected_sha256 is not None:
        if raw_sha256.casefold() == expected_sha256.casefold():
            return "sha256_match"
        return "sha256_mismatch"

    if source_kind == "mne_erp_core_fetcher":
        return "official_mne_fetcher"

    return "unverified_local_file"
