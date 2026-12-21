from __future__ import annotations

import numpy as np
from mne.evoked import Evoked


def mean_window_amplitude(
    evoked: Evoked,
    channel: str,
    tmin_s: float,
    tmax_s: float,
) -> float:
    """
    Return mean channel amplitude in an inclusive time window.

    The returned value is expressed in SI volts.
    """
    # Check that the time bounds are finite.
    if not np.isfinite([tmin_s, tmax_s]).all():
        raise ValueError("Metric window bounds must be finite.")

    # Reject inverted time windows.
    if tmin_s > tmax_s:
        raise ValueError("tmin_s must be <= tmax_s.")

    # Check that the requested channel exists.
    if channel not in evoked.ch_names:
        raise ValueError(f"Channel {channel!r} not found.")

    # Check that Evoked contains time samples.
    if not len(evoked.times):
        raise ValueError("Evoked data contains no time samples.")

    times = evoked.times

    # Check that the requested window is inside the epoch.
    if tmin_s < times[0] or tmax_s > times[-1]:
        raise ValueError("Requested metric window is outside the epoch.")

    # Select the requested channel.
    idx = evoked.ch_names.index(channel)

    # Select samples inside the inclusive time window.
    mask = (times >= tmin_s) & (times <= tmax_s)

    if not np.any(mask):
        raise ValueError("Requested metric window contains no samples.")

    # Extract the selected EEG values.
    values = evoked.data[idx, mask]

    # Reject NaN and infinite values.
    if not np.all(np.isfinite(values)):
        raise ValueError("Metric contains non-finite values.")

    # Return the mean amplitude in SI volts.
    return float(np.mean(values))
