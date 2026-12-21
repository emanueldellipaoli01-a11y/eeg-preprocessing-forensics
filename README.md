# EEG Preprocessing Forensics

Code and results for controlled comparisons of EEG preprocessing choices.

The guiding principle is to keep the data, selected trials, and downstream
analysis fixed while changing one preprocessing decision at a time. Every
published result should be traceable to its input recording, configuration,
software environment, and Git state.

The repository currently contains one case.

## Case 001 — High-pass 0.1 Hz vs 1 Hz

The case compares two high-pass filter settings in the ERP CORE Flankers task:

- 0.1 Hz
- 1.0 Hz

The outcome is mean FCz amplitude from 0 to 100 ms after an incorrect response.
The primary comparison uses **common trials**: only trials retained by both
preprocessing variants. Results using all trials retained separately by each
variant are reported as a secondary analysis.

The case was designed around ERP CORE Subject 001.

## Data provenance

The case uses the ERP CORE Flankers data made available through the MNE-Python
ERP CORE fetcher. Important: the fetcher provides a **modified version** of the
ERP CORE data prepared for the MNE tutorial; it should not be described as a
bit-for-bit copy of the original distributed recordings. The MNE documentation
also describes the reference and montage as already configured in this
tutorial dataset.

- Dataset: ERP CORE v1.1.1
- NEMAR record: nm000132
- DOI: https://doi.org/10.82901/nemar.nm000132
- License: CC-BY-4.0
- MNE data documentation:
  https://mne.tools/1.12/auto_tutorials/evoked/30_eeg_erp.html

Raw EEG recordings are not stored in this repository. The exact input file is
identified by its SHA-256 digest in the case manifest. The analysis records
whether the source was hash-matched, provided by the official MNE fetcher, or
unverified.

The integrated MNE fetcher used for this case provides the Subject 001
Flankers recording. Additional subjects require a separate acquisition/import
step. The current `--raw-path` option accepts one local recording at a time;
the repository does not yet implement a multi-file local import interface.

## Analysis

The two pipelines differ only in high-pass cutoff. Shared settings include:

- FIR zero-phase filtering, low-pass 40 Hz
- the reference already present in the input recording is preserved by default;
  the analysis prints reference metadata before preprocessing
- response-locked epochs from −0.5 to 1.0 s
- baseline from −0.5 to −0.2 s
- EEG rejection threshold: 150 µV
- incorrect-response events selected using the configurable reaction-time
  limits in the case YAML
- FCz scoring window: 0–100 ms after response

Events are selected once before either pipeline runs. This ensures both
variants start from the same candidate event set. The analysis then reports
four rows per subject in `summary_long.csv`: common and own trials for each
of variants A and B.

See the case README and `config.yaml` for the precise settings and output
definitions.

## Reproducing the case

Create an environment and install the package:

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
```

Run the checks:

```bash
python -m compileall -q src cases tests
python -m pytest -q
ruff format --check .
ruff check .
python tools/validate_registry.py
```

Run the MNE-fetched Subject 001 recording:

```bash
python -m cases.case_001_highpass_01_vs_1hz.run --subjects 1
```

Or supply one local recording:

```bash
python -m cases.case_001_highpass_01_vs_1hz.run \
    --raw-path /path/to/ERP-CORE_Subject-001_Task-Flankers_eeg.fif
```

Before the next empirical run, inspect the printed reference metadata and
confirm the recording's reference documentation. Do not apply a second
reference operation without documenting why it is required.

The checked-in result files currently contain the earlier, per-variant trial
analysis. They have deliberately not been replaced by unverified or estimated
common-trial values. Regenerate the manifest, CSV files, figures, and case
registry together only after the reference check and a successful full test
run.

## Repository layout

```text
cases/      case-specific analyses and results
src/        shared utilities
metadata/   case and dataset metadata
tests/      unit, regression, and synthetic checks
tools/      repository utilities
.github/    CI and GitHub templates
```

## Current scope

Case 001 is a single-subject sensitivity analysis. It does not support
population-level inference. The current MNE fetcher path is limited to Subject
001; additional subjects must be acquired separately before a multi-subject
result can be produced.
