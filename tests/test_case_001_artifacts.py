import csv
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
CASE_DIR = ROOT / "cases" / "case_001_highpass_01_vs_1hz"
RESULTS = CASE_DIR / "results"
FIGURES = CASE_DIR / "figures"


def test_case_001_published_artifacts_exist():
    assert (RESULTS / "manifest.json").is_file()
    assert (RESULTS / "comparison_table.csv").is_file()
    assert (RESULTS / "summary_long.csv").is_file()

    for name in (
        "erp_difference.png",
        "erp_variant_a_vs_b.png",
        "subject_level_difference.png",
    ):
        path = FIGURES / name
        assert path.is_file()
        assert path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_case_001_manifest_is_empirical_and_redacted():
    manifest = json.loads(
        (RESULTS / "manifest.json").read_text(encoding="utf-8")
    )

    assert manifest["case_id"] == "case_001"
    assert manifest["dataset"] == "ERP CORE"
    assert manifest["dataset_version"] == "v1.1.1"
    assert manifest["subjects"] == [1]
    assert manifest["execution_status"] == "empirical_executed"
    assert manifest["claims"]["observed"] is True
    assert manifest["claims"]["generalization"] is False
    assert (
        manifest["raw_source_path_by_subject"]["1"]
        == "local_path_redacted"
    )


def test_case_001_csv_results_match_manifest():
    manifest = json.loads(
        (RESULTS / "manifest.json").read_text(encoding="utf-8")
    )

    # The checked-in results predate common-trial scoring. Do not rewrite
    # empirical numbers until the recording has been reprocessed.
    if manifest.get("analysis_schema_version") != 2:
        pytest.skip(
            "Legacy published results; regenerate only after the reference check."
        )

    with (RESULTS / "summary_long.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) == 4
    common_rows = {
        row["variant"]: row
        for row in rows
        if row["trial_set"] == "common"
    }
    own_rows = {
        row["variant"]: row
        for row in rows
        if row["trial_set"] == "own"
    }
    assert set(common_rows) == {"A", "B"}
    assert set(own_rows) == {"A", "B"}

    assert int(common_rows["A"]["n_epochs"]) == int(
        common_rows["B"]["n_epochs"]
    )
    for row in rows:
        assert int(row["n_epochs"]) + int(row["n_excluded_epochs"]) == int(
            row["n_candidate_events"]
        )

    assert np.isclose(
        float(common_rows["A"]["primary_metric_uv"]),
        manifest["metric_A_mean_uv"],
    )
    assert np.isclose(
        float(common_rows["B"]["primary_metric_uv"]),
        manifest["metric_B_mean_uv"],
    )
    assert np.isclose(
        float(own_rows["A"]["primary_metric_uv"]),
        manifest["metric_A_own_mean_uv"],
    )
    assert np.isclose(
        float(own_rows["B"]["primary_metric_uv"]),
        manifest["metric_B_own_mean_uv"],
    )

    with (RESULTS / "comparison_table.csv").open(
        newline="", encoding="utf-8"
    ) as handle:
        table = list(csv.DictReader(handle))
    values = {row["Aspect"]: row for row in table}
    assert np.isclose(
        float(values["Mean common-trial metric (µV)"]["Variant A"]),
        manifest["metric_A_mean_uv"],
    )
    assert np.isclose(
        float(values["Mean common-trial metric (µV)"]["Variant B"]),
        manifest["metric_B_mean_uv"],
    )
    assert np.isclose(
        float(values["Mean common-trial A−B (µV)"]["Variant A"]),
        manifest["difference_mean_uv"],
    )
