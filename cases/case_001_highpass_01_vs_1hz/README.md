# Case 001 — High-pass 0.1 Hz vs 1 Hz

## Question

How much does changing the continuous-EEG high-pass cutoff from 0.1 Hz to
1.0 Hz change a response-locked ERN amplitude estimate in the ERP CORE Flankers
task?

## Data and provenance

- Dataset: ERP CORE v1.1.1, Flankers task
- NEMAR record: nm000132
- DOI: https://doi.org/10.82901/nemar.nm000132
- License: CC-BY-4.0
- Subject: 001
- Raw-file SHA-256: recorded in `results/manifest.json`

The integrated MNE-Python fetcher supplies a **modified tutorial version** of
the ERP CORE Flankers data. It is not a byte-for-byte copy of the original
distributed recordings. See the [MNE ERP CORE tutorial documentation](https://mne.tools/1.12/auto_tutorials/evoked/30_eeg_erp.html).

Raw EEG files are not stored in this repository.

## Pipelines

The two pipelines differ only in high-pass cutoff.

| Setting | Variant A | Variant B |
| --- | ---: | ---: |
| High-pass | 0.1 Hz | 1.0 Hz |
| Low-pass | 40 Hz | 40 Hz |
| Filter | FIR, zero phase | FIR, zero phase |
| Reference | Preserve input reference | Preserve input reference |
| Epoch | −0.5 to 1.0 s | same |
| Baseline | −0.5 to −0.2 s | same |
| Rejection | 150 µV | same |
| Event | Incorrect response | same |
| Sensor | FCz | same |
| Scoring window | 0–100 ms | same |

The reference is not silently recomputed. The analysis prints the following
recording metadata before preprocessing: reference flag, projectors, bad
channels, and EEG channel names. Review these fields and the dataset's
acquisition documentation before deciding whether any reference operation is
needed.

## Event selection

Incorrect responses are identified from the stimulus and response annotations.
The closest preceding stimulus is associated with each response. The YAML
configuration controls the association window and the acceptable reaction-time
interval:

```yaml
event_selection:
  association_window_s: 1.5
  min_rt_s: 0.2
  max_rt_s: 1.0
```

Event selection happens once before the A and B pipelines, so the two variants
start with the same candidate events.

## Metrics and result fields

| Metric | Meaning |
| --- | --- |
| Common trials | Primary result; only trials accepted by both A and B |
| Own trials | Secondary result; all trials accepted by each pipeline separately |
| Accepted epochs | Candidate epochs retained after epoch rejection |
| Excluded epochs | Candidate epochs not retained by that trial set |
| SHA-256 | Identity of the input recording, recorded in the manifest |

The long-format CSV contains four rows per subject: A/common, A/own, B/common,
and B/own. The primary metric and primary figures use common trials only.

## Published outputs

The numeric result files currently checked into this repository were generated
by the earlier analysis, which calculated each variant from its own accepted
trials. They are retained as historical outputs and have **not** been relabelled
as common-trial results. Do not use them as the output of the revised primary
analysis.

After the reference metadata has been reviewed and the complete test suite has
passed, rerun the analysis on the real recording and update the manifest, both
CSV files, figures, and case registry together. Do not edit empirical values
manually.

## Scope and limitations

The current MNE fetcher path provides Subject 001 only. Additional subjects
must be obtained separately. The current `--raw-path` option accepts one
local recording per run; there is no multi-file local import interface.

This is a single-subject analysis. It does not support population-level
inference.

## Reproduction

Install the development dependencies from the repository root:

```bash
python -m pip install -e ".[dev]"
```

Run the MNE fetcher case:

```bash
python -m cases.case_001_highpass_01_vs_1hz.run --subjects 1
```

Or provide one local recording:

```bash
python -m cases.case_001_highpass_01_vs_1hz.run \
    --raw-path /path/to/ERP-CORE_Subject-001_Task-Flankers_eeg.fif
```

Run the checks before empirical execution:

```bash
python -m compileall -q src cases tests
python -m pytest -q
ruff format --check .
ruff check .
python tools/validate_registry.py
```

## References

1. Acunzo, D., Mackenzie, I. G., & van Rossum, M. C. W. (2012). Systematic
   biases in early ERP and ERF components as a result of high-pass filtering.
   *Journal of Neuroscience Methods, 209*(1), 212–218.
   https://doi.org/10.1016/j.jneumeth.2012.06.011
2. Tanner, D., Morgan-Short, K., & Luck, S. J. (2015). How inappropriate
   high-pass filters can produce artifactual effects and incorrect conclusions
   in ERP studies of language and cognition. *Psychophysiology, 52*(8),
   997–1009. https://doi.org/10.1111/psyp.12437
3. Zhang, G., & Luck, S. J. (2024). Optimal filters for ERP research I: A
   general approach for selecting filter settings. *Psychophysiology, 61*(6),
   e14496. https://doi.org/10.1111/psyp.14496
4. Kappenman, E. S., Farrens, J. L., Zhang, W., Stewart, A. X., & Luck, S. J.
   (2021). ERP CORE: An open resource for human event-related potential
   research. *NeuroImage, 225*, 117465.
   https://doi.org/10.1016/j.neuroimage.2020.117465
5. NEMAR. ERP CORE v1.1.1. https://doi.org/10.82901/nemar.nm000132
