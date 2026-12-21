from __future__ import annotations

import re
from datetime import datetime


VALID_EXECUTION_STATUSES = {
    "empirical_executed",
    "unverified_source",
    "not_executed",
    "smoke_test",
}

VALID_SOURCE_VERIFICATIONS = {
    "sha256_match",
    "sha256_mismatch",
    "official_mne_fetcher",
    "unverified_local_file",
}

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)


def validate_manifest(manifest: dict) -> None:
    """
    Validate the structure and consistency of an analysis manifest.
    """

    # Required manifest fields.
    required = {
        "case_id",
        "dataset",
        "pipeline_a",
        "pipeline_b",
        "primary_metric",
        "n_subjects",
        "software_versions",
        "configuration_hash",
        "execution_status",
        "claims",
        "timestamp_utc",
    }

    missing = sorted(required - set(manifest))

    if missing:
        raise ValueError(
            f"Manifest is missing required fields: {missing}"
        )

    # Validate the number of subjects.
    n_subjects = manifest["n_subjects"]

    if (
        isinstance(n_subjects, bool)
        or not isinstance(n_subjects, int)
        or n_subjects < 1
    ):
        raise ValueError(
            "n_subjects must be a positive integer."
        )

    # Validate execution status.
    if manifest["execution_status"] not in VALID_EXECUTION_STATUSES:
        raise ValueError("Unknown execution status.")

    # Validate mapping fields.
    if not isinstance(manifest["claims"], dict):
        raise ValueError("claims must be a mapping.")

    if not isinstance(manifest["pipeline_a"], dict):
        raise ValueError("pipeline_a must be a mapping.")

    if not isinstance(manifest["pipeline_b"], dict):
        raise ValueError("pipeline_b must be a mapping.")

    if not isinstance(manifest["software_versions"], dict):
        raise ValueError("software_versions must be a mapping.")

    # Validate configuration SHA-256.
    config_hash = manifest["configuration_hash"]

    if (
        not isinstance(config_hash, str)
        or not _SHA256_RE.fullmatch(config_hash)
    ):
        raise ValueError(
            "configuration_hash must be a valid 64-character SHA-256 digest."
        )

    # Validate UTC timestamp.
    timestamp = manifest["timestamp_utc"]

    try:
        parsed_timestamp = datetime.fromisoformat(timestamp)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "timestamp_utc must be a valid ISO-8601 timestamp."
        ) from exc

    if parsed_timestamp.tzinfo is None:
        raise ValueError(
            "timestamp_utc must include a timezone."
        )

    # Validate claims.
    claims = manifest["claims"]

    observed = claims.get("observed")

    if observed is not None and not isinstance(observed, bool):
        raise ValueError(
            "claims.observed must be a boolean."
        )

    if (
        manifest["execution_status"] == "empirical_executed"
        and observed is not True
    ):
        raise ValueError(
            "empirical_executed requires claims.observed=true."
        )

    if (
        manifest["execution_status"] == "unverified_source"
        and observed is True
    ):
        raise ValueError(
            "unverified_source requires claims.observed=false."
        )

    # Validate source verification information, when present.
    source_verification = manifest.get(
        "raw_source_verification_by_subject"
    )

    if source_verification is not None:

        if not isinstance(source_verification, dict):
            raise ValueError(
                "raw_source_verification_by_subject must be a mapping."
            )

        for value in source_verification.values():
            if (
                not isinstance(value, str)
                or value not in VALID_SOURCE_VERIFICATIONS
            ):
                raise ValueError(
                    "Unknown raw source verification value."
                )

        # A mismatched or unverified source cannot be reported
        # as an empirically verified result.
        if (
            manifest["execution_status"] == "empirical_executed"
            and any(
                value in {
                    "sha256_mismatch",
                    "unverified_local_file",
                }
                for value in source_verification.values()
            )
        ):
            raise ValueError(
                "empirical_executed cannot contain "
                "unverified or mismatched sources."
            )
