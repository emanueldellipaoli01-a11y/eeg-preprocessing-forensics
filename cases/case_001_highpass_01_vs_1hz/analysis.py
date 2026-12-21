"""Run the two Case 001 preprocessing variants and write the results."""

from __future__ import annotations

import json
import platform
import sys
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mne
import numpy as np
import pandas as pd
import yaml

from eeg_forensics.events import incorrect_response_events
from eeg_forensics.metrics import mean_window_amplitude
from eeg_forensics.provenance import (
    classify_source_verification,
    configuration_hash,
    file_sha256,
    git_commit,
    git_worktree_status,
    software_versions,
)
from eeg_forensics.validation import validate_manifest

CASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = CASE_DIR / "config.yaml"


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _reference_metadata(raw: mne.io.BaseRaw) -> dict[str, Any]:
    eeg_channels = [
        channel
        for channel, channel_type in zip(
            raw.ch_names,
            raw.get_channel_types(),
            strict=True,
        )
        if channel_type == "eeg"
    ]
    projectors = [
        {
            "description": str(projector.get("desc", "")),
            "active": bool(projector.get("active", False)),
            "kind": str(projector.get("kind", "")),
        }
        for projector in raw.info["projs"]
    ]
    return {
        "custom_ref_applied": str(raw.info.get("custom_ref_applied")),
        "projectors": projectors,
        "bad_channels": list(raw.info["bads"]),
        "eeg_channels": eeg_channels,
    }


def _load_raw(
    subject: int,
    raw_path: Path | None,
    cfg: dict[str, Any],
) -> tuple[mne.io.BaseRaw, str, str, Path]:
    filename = cfg["raw_filename_template"].format(subject=subject)

    if raw_path is not None:
        if not raw_path.exists():
            raise FileNotFoundError(raw_path)
        raw = mne.io.read_raw_fif(
            raw_path,
            preload=True,
            verbose=False,
        )
        return raw, file_sha256(raw_path), "local_file", raw_path

    data_dir = Path(mne.datasets.erp_core.data_path(verbose=False))
    path = data_dir / filename
    raw = mne.io.read_raw_fif(path, preload=True, verbose=False)
    return raw, file_sha256(path), "mne_erp_core_fetcher", path


def _preprocess(
    raw: mne.io.BaseRaw,
    highpass_hz: float,
    cfg: dict[str, Any],
    events: np.ndarray,
) -> mne.Epochs:
    work = raw.copy()
    filter_cfg = cfg["filter"]
    work.filter(
        l_freq=highpass_hz,
        h_freq=filter_cfg["lowpass_hz"],
        method=filter_cfg.get("method", "fir"),
        phase=filter_cfg.get("phase", "zero"),
        verbose=False,
    )

    reference = cfg.get("reference", "preserve")
    if reference != "preserve":
        work.set_eeg_reference(
            reference,
            projection=False,
            verbose=False,
        )

    epoch_cfg = cfg["epoching"]
    return mne.Epochs(
        work,
        events,
        event_id={"incorrect_response": 1},
        tmin=epoch_cfg["tmin_s"],
        tmax=epoch_cfg["tmax_s"],
        baseline=tuple(cfg["baseline_s"]),
        picks="eeg",
        preload=True,
        reject={"eeg": cfg["rejection_uV"]["eeg"] * 1e-6},
        reject_by_annotation=True,
        verbose=False,
    )


def _subject_result(
    subject: int,
    raw_path: Path | None,
    cfg: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, mne.Evoked], str, str, Path, dict[str, Any]]:
    raw, raw_sha256, source_kind, source_path = _load_raw(
        subject,
        raw_path,
        cfg,
    )
    reference_metadata = _reference_metadata(raw)
    print(
        f"Reference metadata for Subject {subject:03d}:\n"
        f"{json.dumps(reference_metadata, indent=2)}"
    )

    # Select events once so both pipelines use the same candidate trials.
    events = incorrect_response_events(
        raw,
        **cfg.get("event_selection", {}),
    )
    candidate_count = len(events)

    highpass_by_variant = {
        "A": cfg["variant_a"]["highpass_hz"],
        "B": cfg["variant_b"]["highpass_hz"],
    }
    epochs_by_variant = {
        variant: _preprocess(raw, cutoff, cfg, events)
        for variant, cutoff in highpass_by_variant.items()
    }

    channel = cfg["metric"]["channel"]
    for variant, epochs in epochs_by_variant.items():
        if channel not in epochs.ch_names:
            raise RuntimeError(f"Metric channel {channel!r} not found for variant {variant}.")

    common_selection = np.intersect1d(
        epochs_by_variant["A"].selection,
        epochs_by_variant["B"].selection,
    )
    if common_selection.size == 0:
        raise RuntimeError("No trial was accepted by both preprocessing variants.")

    rows: list[dict[str, Any]] = []
    common_evokeds: dict[str, mne.Evoked] = {}
    for variant, epochs in epochs_by_variant.items():
        common_epochs = epochs[np.isin(epochs.selection, common_selection)]
        if len(common_epochs) != common_selection.size:
            raise RuntimeError(f"Trial matching failed for variant {variant}.")

        common_evokeds[variant] = common_epochs.average()
        trial_sets = {
            "common": common_epochs,
            "own": epochs,
        }
        for trial_set, selected_epochs in trial_sets.items():
            evoked = selected_epochs.average()
            metric_value = mean_window_amplitude(
                evoked,
                channel,
                cfg["metric"]["tmin_s"],
                cfg["metric"]["tmax_s"],
            )
            accepted_count = len(selected_epochs)
            rows.append(
                {
                    "subject": subject,
                    "variant": variant,
                    "highpass_hz": highpass_by_variant[variant],
                    "trial_set": trial_set,
                    "primary_metric_uv": metric_value * 1e6,
                    "n_candidate_events": candidate_count,
                    "n_epochs": accepted_count,
                    "n_excluded_epochs": candidate_count - accepted_count,
                }
            )

    return (
        pd.DataFrame(rows),
        common_evokeds,
        raw_sha256,
        source_kind,
        source_path,
        reference_metadata,
    )


def _plot_waveforms(
    evokeds: dict[str, mne.Evoked],
    output: Path,
    channel: str,
) -> None:
    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    for label, evoked in evokeds.items():
        idx = evoked.ch_names.index(channel)
        ax.plot(evoked.times, evoked.data[idx] * 1e6, label=label)
    ax.axvline(0, linestyle="--", linewidth=1)
    ax.axhline(0, linewidth=0.8)
    ax.set(
        xlabel="Time relative to response (s)",
        ylabel="Amplitude (µV)",
        title=f"ERP CORE Flankers — {channel}: A vs B",
    )
    ax.legend(title="Variant")
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def _plot_difference(
    evokeds: dict[str, mne.Evoked],
    output: Path,
    channel: str,
) -> None:
    evoked_a = evokeds["A"]
    evoked_b = evokeds["B"]
    idx = evoked_a.ch_names.index(channel)
    difference = (evoked_a.data[idx] - evoked_b.data[idx]) * 1e6

    fig, ax = plt.subplots(figsize=(8.4, 4.8))
    ax.plot(evoked_a.times, difference)
    ax.axvline(0, linestyle="--", linewidth=1)
    ax.axhline(0, linewidth=0.8)
    ax.set(
        xlabel="Time relative to response (s)",
        ylabel="A − B (µV)",
        title=f"Difference waveform — {channel}",
    )
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def _plot_subjects(summary: pd.DataFrame, output: Path) -> None:
    primary_summary = summary[summary["trial_set"] == "common"]
    pivot = primary_summary.pivot(
        index="subject",
        columns="variant",
        values="primary_metric_uv",
    )
    difference = pivot["A"] - pivot["B"]

    fig, ax = plt.subplots(figsize=(7.0, 4.8))
    ax.axhline(0, linewidth=0.8)
    ax.scatter(np.arange(len(difference)), difference.values)
    ax.set(
        xticks=np.arange(len(difference)),
        xticklabels=difference.index,
        xlabel="Subject",
        ylabel="A − B (µV)",
        title="Subject-level primary metric difference (common trials)",
    )
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def run_case(
    *,
    subjects: Iterable[int],
    raw_path: Path | None,
    case_dir: Path,
) -> None:
    cfg = load_config()
    subjects = list(subjects)
    if not subjects or any(
        isinstance(subject, bool) or not isinstance(subject, int) or subject < 1
        for subject in subjects
    ):
        raise ValueError("subjects must contain one or more positive integer identifiers.")
    if len(set(subjects)) != len(subjects):
        raise ValueError("subjects must not contain duplicates.")
    if raw_path is not None and len(subjects) != 1:
        raise ValueError("--raw-path supplies one recording; use exactly one subject.")
    if raw_path is None and subjects != [1]:
        raise ValueError(
            "The integrated MNE ERP CORE fetcher in this case supplies Subject 001 only. "
            "Obtain additional recordings separately and provide one local file per run."
        )

    result_dir = case_dir / "results"
    figure_dir = case_dir / "figures"
    result_dir.mkdir(parents=True, exist_ok=True)
    figure_dir.mkdir(parents=True, exist_ok=True)

    # Capture the state of the analysis code before regenerating tracked outputs.
    git_sha = git_commit(CASE_DIR)
    worktree = git_worktree_status(CASE_DIR)
    configuration_file_sha256 = file_sha256(CONFIG_PATH)

    all_rows: list[pd.DataFrame] = []
    raw_hashes: dict[str, str] = {}
    source_kinds: dict[str, str] = {}
    source_verification: dict[str, str] = {}
    source_paths: dict[str, str] = {}
    reference_metadata_by_subject: dict[str, dict[str, Any]] = {}
    event_counts: dict[str, int] = {}
    evoked_by_variant: dict[str, list[mne.Evoked]] = {"A": [], "B": []}

    for subject in subjects:
        (
            subject_rows,
            common_evokeds,
            raw_sha256,
            source_kind,
            source_path,
            reference_metadata,
        ) = _subject_result(subject, raw_path, cfg)
        subject_key = str(subject)

        raw_hashes[subject_key] = raw_sha256
        source_kinds[subject_key] = source_kind
        source_paths[subject_key] = "local_path_redacted"
        reference_metadata_by_subject[subject_key] = reference_metadata
        event_counts[subject_key] = int(
            subject_rows["n_candidate_events"].iloc[0]
        )

        expected_sha256 = (
            cfg.get("provenance", {})
            .get("expected_raw_sha256_by_subject", {})
            .get(subject_key)
        )
        source_verification[subject_key] = classify_source_verification(
            source_kind=source_kind,
            raw_sha256=raw_sha256,
            expected_sha256=expected_sha256,
        )
        all_rows.append(subject_rows)
        for variant, evoked in common_evokeds.items():
            evoked_by_variant[variant].append(evoked)

    summary = pd.concat(all_rows, ignore_index=True)
    common_summary = summary[summary["trial_set"] == "common"]
    own_summary = summary[summary["trial_set"] == "own"]
    common_pivot = common_summary.pivot(
        index="subject",
        columns="variant",
        values="primary_metric_uv",
    )
    own_pivot = own_summary.pivot(
        index="subject",
        columns="variant",
        values="primary_metric_uv",
    )
    common_difference = common_pivot["A"] - common_pivot["B"]
    own_difference = own_pivot["A"] - own_pivot["B"]

    grand_evokeds = {
        variant: mne.combine_evoked(evokeds, weights="equal")
        for variant, evokeds in evoked_by_variant.items()
        if evokeds
    }
    summary.to_csv(result_dir / "summary_long.csv", index=False)

    source_is_verified = all(
        value in {"sha256_match", "official_mne_fetcher"}
        for value in source_verification.values()
    )
    manifest = {
        "analysis_schema_version": 2,
        "case_id": cfg["case_id"],
        "dataset": "ERP CORE",
        "dataset_version": cfg.get("dataset_version", "v1.1.1"),
        "raw_file_sha256_by_subject": raw_hashes,
        "raw_source_kind_by_subject": source_kinds,
        "raw_source_path_by_subject": source_paths,
        "raw_source_verification_by_subject": source_verification,
        "reference_metadata_by_subject": reference_metadata_by_subject,
        "subjects": [int(subject) for subject in sorted(subjects)],
        "pipeline_a": cfg["variant_a"],
        "pipeline_b": cfg["variant_b"],
        "primary_trial_set": "common",
        "secondary_trial_set": "own",
        "primary_metric": (
            f"mean {cfg['metric']['channel']} amplitude "
            f"{cfg['metric']['tmin_s']:g}–{cfg['metric']['tmax_s']:g} s "
            "post-response (µV), common trials"
        ),
        "metric_A_mean_uv": float(common_pivot["A"].mean()),
        "metric_B_mean_uv": float(common_pivot["B"].mean()),
        "difference_mean_uv": float(common_difference.mean()),
        "difference_sd_uv": (
            float(common_difference.std(ddof=1))
            if len(common_difference) > 1
            else None
        ),
        "metric_A_own_mean_uv": float(own_pivot["A"].mean()),
        "metric_B_own_mean_uv": float(own_pivot["B"].mean()),
        "difference_own_trials_mean_uv": float(own_difference.mean()),
        "n_subjects": int(len(common_difference)),
        "n_candidate_events_by_subject": event_counts,
        "n_epochs_by_subject_and_variant": common_summary[
            ["subject", "variant", "n_epochs", "n_excluded_epochs", "n_candidate_events"]
        ].to_dict(orient="records"),
        "n_epochs_by_subject_variant_trial_set": summary[
            [
                "subject",
                "variant",
                "trial_set",
                "n_epochs",
                "n_excluded_epochs",
                "n_candidate_events",
            ]
        ].to_dict(orient="records"),
        "software_versions": software_versions(),
        "python_version": sys.version,
        "platform": platform.platform(),
        "git_commit": git_sha,
        "git_worktree_available": worktree["available"],
        "git_worktree_clean_at_start": worktree["is_clean"],
        "git_modified_files_at_start": worktree["modified_files"],
        "configuration_hash": configuration_hash(cfg),
        "configuration_file_sha256": configuration_file_sha256,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "execution_status": (
            "empirical_executed" if source_is_verified else "unverified_source"
        ),
        "claims": {
            "observed": source_is_verified,
            "generalization": False,
            "provenance_complete": bool(
                git_sha
                and worktree["available"]
                and worktree["is_clean"] is True
            ),
        },
    }

    paired = common_difference.dropna().to_numpy(dtype=float)
    if len(paired) >= 2 and np.std(paired, ddof=1) > 0:
        manifest["paired_cohens_dz"] = float(
            np.mean(paired) / np.std(paired, ddof=1)
        )
    else:
        manifest["paired_cohens_dz"] = None

    validate_manifest(manifest)
    with (result_dir / "manifest.json").open("w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)

    comparison_table = pd.DataFrame(
        {
            "Aspect": [
                "High-pass cutoff",
                "Subjects",
                "Mean common-trial metric (µV)",
                "Mean own-trial metric (µV)",
                "Mean common-trial A−B (µV)",
                "Mean accepted common epochs",
                "Mean accepted own epochs",
            ],
            "Variant A": [
                cfg["variant_a"]["highpass_hz"],
                "same",
                manifest["metric_A_mean_uv"],
                manifest["metric_A_own_mean_uv"],
                manifest["difference_mean_uv"],
                float(common_summary[common_summary["variant"] == "A"]["n_epochs"].mean()),
                float(own_summary[own_summary["variant"] == "A"]["n_epochs"].mean()),
            ],
            "Variant B": [
                cfg["variant_b"]["highpass_hz"],
                "same",
                manifest["metric_B_mean_uv"],
                manifest["metric_B_own_mean_uv"],
                "—",
                float(common_summary[common_summary["variant"] == "B"]["n_epochs"].mean()),
                float(own_summary[own_summary["variant"] == "B"]["n_epochs"].mean()),
            ],
        }
    )
    comparison_table.to_csv(result_dir / "comparison_table.csv", index=False)

    if grand_evokeds:
        _plot_waveforms(
            grand_evokeds,
            figure_dir / "erp_variant_a_vs_b.png",
            cfg["metric"]["channel"],
        )
        _plot_difference(
            grand_evokeds,
            figure_dir / "erp_difference.png",
            cfg["metric"]["channel"],
        )
        _plot_subjects(
            common_summary,
            figure_dir / "subject_level_difference.png",
        )

    print(summary.to_string(index=False))
    print(f"Wrote results to {result_dir}")
