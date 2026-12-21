
from __future__ import annotations

import numpy as np
import mne


def incorrect_response_events(
    raw: mne.io.BaseRaw,
    *,
    association_window_s: float = 1.5,
    min_rt_s: float = 0.2,
    max_rt_s: float = 1.0,
) -> np.ndarray:
    """
    Return response-locked events for incorrect ERP CORE Flankers trials.

    The closest preceding stimulus is associated with each response.
    Only trials with reaction times between 200 and 1000 ms are retained.

    Returns
    -------
    events : ndarray, shape (n_events, 3)
        Response events with event code 1.
    """

    if association_window_s <= 0:
        raise ValueError("association_window_s must be positive.")

    if min_rt_s < 0 or max_rt_s <= min_rt_s:
        raise ValueError("Invalid reaction-time interval.")

    all_events, all_event_id = mne.events_from_annotations(
        raw,
        verbose=False,
    )

    required_events = {
        "response/left",
        "response/right",
    }

    missing = required_events - set(all_event_id)

    if missing:
        raise RuntimeError(
            f"Missing response annotations: {sorted(missing)}"
        )

    metadata, response_events, _ = mne.epochs.make_metadata(
        events=all_events,
        event_id=all_event_id,
        tmin=-association_window_s,
        tmax=0.0,
        sfreq=raw.info["sfreq"],
        row_events=["response/left", "response/right"],
        keep_last=["stimulus", "response"],
    )

    if len(metadata) != len(response_events):
        raise RuntimeError(
            "Metadata and response events have different lengths."
        )

    if metadata.empty:
        raise RuntimeError("No response events were found.")

    metadata = metadata.copy()

    # Find the side of the target in the last preceding stimulus.
    last_stimulus = metadata["last_stimulus"].astype("string")

    stimulus_side = (
        last_stimulus
        .str.rsplit("_", n=1)
        .str[-1]
    )

    response_side = metadata["last_response"].astype("string")

    metadata["response_correct"] = (
        stimulus_side == response_side
    )

    # MNE stores stimulus latency relative to the response.
    metadata["reaction_time_s"] = -metadata["stimulus"]

    has_stimulus = last_stimulus.notna()

    valid_rt = metadata["reaction_time_s"].between(
        min_rt_s,
        max_rt_s,
        inclusive="both",
    )

    incorrect = (
        has_stimulus
        & valid_rt
        & ~metadata["response_correct"]
    )

    selected = response_events[incorrect.to_numpy()].copy()

    if selected.size == 0:
        raise RuntimeError(
            "No valid incorrect-response events were found."
        )

    # Both response sides receive the same epoch event identifier.
    selected[:, 2] = 1

    return selected
