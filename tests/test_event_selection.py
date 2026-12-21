import mne
import numpy as np
import pytest

from eeg_forensics.events import incorrect_response_events


def make_raw_with_flanker_annotations() -> mne.io.RawArray:
    info = mne.create_info(["FCz"], sfreq=100.0, ch_types=["eeg"])
    raw = mne.io.RawArray(np.zeros((1, 500)), info, verbose=False)
    annotations = mne.Annotations(
        onset=[0.5, 0.9, 1.3, 1.8, 2.0, 2.1, 3.0, 4.2],
        duration=[0.0] * 8,
        description=[
            "stimulus/compatible/target_left",
            "response/right",  # Incorrect; RT = 0.4 s.
            "stimulus/compatible/target_right",
            "response/right",  # Correct; RT = 0.5 s.
            "stimulus/compatible/target_left",
            "response/left",  # Too fast; RT = 0.1 s.
            "stimulus/compatible/target_right",
            "response/left",  # Too slow; RT = 1.2 s.
        ],
    )
    raw.set_annotations(annotations)
    return raw


def test_selects_only_valid_incorrect_responses():
    events = incorrect_response_events(make_raw_with_flanker_annotations())
    np.testing.assert_array_equal(events, np.array([[90, 0, 1]]))


def test_reaction_time_limits_are_configurable():
    with pytest.raises(RuntimeError, match="No valid incorrect-response"):
        incorrect_response_events(
            make_raw_with_flanker_annotations(),
            min_rt_s=0.45,
            max_rt_s=0.8,
        )


def test_rejects_invalid_event_selection_settings():
    with pytest.raises(ValueError, match="association_window_s"):
        incorrect_response_events(
            make_raw_with_flanker_annotations(),
            association_window_s=0,
        )


def test_requires_response_annotations():
    info = mne.create_info(["FCz"], sfreq=100.0, ch_types=["eeg"])
    raw = mne.io.RawArray(np.zeros((1, 100)), info, verbose=False)
    raw.set_annotations(
        mne.Annotations(
            onset=[0.2],
            duration=[0.0],
            description=["stimulus/compatible/target_left"],
        )
    )
    with pytest.raises(RuntimeError, match="Missing response annotations"):
        incorrect_response_events(raw)
