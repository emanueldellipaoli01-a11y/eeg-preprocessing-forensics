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
    if not np.isfinite([tmin_s, tmax_s]).all():
        raise ValueError("Metric window bounds must be finite.")
    if tmin_s > tmax_s:
        raise ValueError("tmin_s must be <= tmax_s.")
    if channel not in evoked.ch_names:
        raise ValueError(f"Channel {channel!r} not found.")
    if not len(evoked.times):
        raise ValueError("Evoked data contains no time samples.")

    times = evoked.times
    if tmin_s < times[0] or tmax_s > times[-1]:
        raise ValueError("Requested metric window is outside the epoch.")

    idx = evoked.ch_names.index(channel)
    mask = (times >= tmin_s) & (times <= tmax_s)
    if not np.any(mask):
        raise ValueError("Requested metric window contains no samples.")

    values = evoked.data[idx, mask]
    if not np.all(np.isfinite(values)):
        raise ValueError("Metric contains non-finite values.")
    return float(np.mean(values))
