import mne
import numpy as np
import pytest

from eeg_forensics.metrics import mean_window_amplitude


def make_evoked() -> mne.Evoked:
    info = mne.create_info(["FCz"], sfreq=10.0, ch_types=["eeg"])
    data = np.array([[0.0, 1.0, 2.0, 3.0, 4.0]])
    return mne.EvokedArray(data, info, tmin=-0.2, verbose=False)


def test_mean_window_amplitude_returns_mean_in_si_volts():
    evoked = make_evoked()
    expected = np.mean(
        evoked.data[0, (evoked.times >= 0.0) & (evoked.times <= 0.2)]
    )
    result = mean_window_amplitude(evoked, "FCz", 0.0, 0.2)
    assert np.isclose(result, expected)


def test_mean_window_amplitude_rejects_missing_channel():
    with pytest.raises(ValueError, match="not found"):
        mean_window_amplitude(make_evoked(), "Cz", 0.0, 0.1)


def test_mean_window_amplitude_rejects_inverted_window():
    with pytest.raises(ValueError, match="tmin_s"):
        mean_window_amplitude(make_evoked(), "FCz", 0.2, 0.0)


def test_mean_window_amplitude_rejects_window_outside_epoch():
    with pytest.raises(ValueError, match="outside the epoch"):
        mean_window_amplitude(make_evoked(), "FCz", -0.3, 0.1)


def test_mean_window_amplitude_rejects_window_without_samples():
    with pytest.raises(ValueError, match="no samples"):
        mean_window_amplitude(make_evoked(), "FCz", 0.01, 0.04)


def test_mean_window_amplitude_rejects_non_finite_data():
    evoked = make_evoked()
    evoked.data[0, 2] = np.nan
    with pytest.raises(ValueError, match="non-finite"):
        mean_window_amplitude(evoked, "FCz", 0.0, 0.1)
