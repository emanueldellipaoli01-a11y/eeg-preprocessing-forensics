import pytest

from eeg_forensics.provenance import classify_source_verification
from eeg_forensics.validation import validate_manifest


def valid_manifest() -> dict:
    return {
        "case_id": "case_001",
        "dataset": "synthetic",
        "pipeline_a": {"highpass_hz": 0.1},
        "pipeline_b": {"highpass_hz": 1.0},
        "primary_metric": "mean amplitude",
        "n_subjects": 1,
        "software_versions": {"python": "3"},
        "configuration_hash": "a" * 64,
        "execution_status": "smoke_test",
        "timestamp_utc": "2026-09-05T00:00:00+00:00",
        "claims": {"observed": True},
    }


def test_manifest_validation_accepts_valid_manifest():
    validate_manifest(valid_manifest())


def test_manifest_rejects_boolean_subject_count():
    manifest = valid_manifest()
    manifest["n_subjects"] = True
    with pytest.raises(ValueError, match="positive integer"):
        validate_manifest(manifest)


def test_manifest_rejects_invalid_configuration_hash():
    manifest = valid_manifest()
    manifest["configuration_hash"] = "abc"
    with pytest.raises(ValueError, match="SHA-256"):
        validate_manifest(manifest)


def test_manifest_requires_pipeline_mappings():
    manifest = valid_manifest()
    manifest["pipeline_a"] = ["not", "a", "mapping"]
    with pytest.raises(ValueError, match="pipeline_a"):
        validate_manifest(manifest)


def test_unverified_source_cannot_claim_observed():
    manifest = valid_manifest()
    manifest["execution_status"] = "unverified_source"
    manifest["claims"]["observed"] = True
    with pytest.raises(ValueError, match="unverified_source"):
        validate_manifest(manifest)


def test_mne_fetcher_hash_mismatch_is_not_verified():
    result = classify_source_verification(
        source_kind="mne_erp_core_fetcher",
        raw_sha256="aaaaaaaa",
        expected_sha256="bbbbbbbb",
    )
    assert result == "sha256_mismatch"


def test_matching_hash_is_verified_case_insensitively():
    result = classify_source_verification(
        source_kind="local_file",
        raw_sha256="abcdef123",
        expected_sha256="ABCDEF123",
    )
    assert result == "sha256_match"


def test_mne_fetcher_without_expected_hash_is_identified():
    result = classify_source_verification(
        source_kind="mne_erp_core_fetcher",
        raw_sha256="anything",
        expected_sha256=None,
    )
    assert result == "official_mne_fetcher"


def test_local_file_without_expected_hash_is_unverified():
    result = classify_source_verification(
        source_kind="local_file",
        raw_sha256="anything",
        expected_sha256=None,
    )
    assert result == "unverified_local_file"


def test_empirical_manifest_rejects_mismatched_hash_provenance():
    manifest = valid_manifest()
    manifest["execution_status"] = "empirical_executed"
    manifest["claims"]["observed"] = True
    manifest["raw_source_verification_by_subject"] = {"1": "sha256_mismatch"}
    with pytest.raises(ValueError, match="mismatched sources"):
        validate_manifest(manifest)
