# Analysis scripts for "A data-driven methodology for auditing online courses"

This repository contains the scripts that produce the numbers, supplementary tables and figures of the article
*A data-driven methodology for auditing online courses: From learner behaviour and feedback to item-level
recommendations for quality improvement*.

## What is here

| Path | Purpose |
|---|---|
| `scripts/build_s1_s10.py` | per-course summary (S1) and export size and build time (S10) |
| `scripts/build_s2_s8.py` | per-item table (S2) and the five item-selection methods (S8) |
| `scripts/build_s3.py` | reader findings and quotation fidelity (S3) |
| `scripts/build_s4.py`, `scripts/writer_calls.py` | writer section requests and model calls, from the call logs (S4) |
| `scripts/run_s5_windows.sh`, `scripts/build_s5.py` | robustness to the exit inactivity window, 14/30/60/90 days (S5) |
| `scripts/build_s6.py` | robustness of the problem-item set to the score thresholds (S6) |
| `scripts/build_s7.py` | before–after evaluation of a course redesign with unchanged modules as controls (S7) |
| `scripts/build_s9.py` | ablation of pipeline components (S9) |
| `scripts/regression_rq1.py` | item-level exit-hazard regressions (RQ1) |
| `scripts/kappa_bootstrap.py` | Cohen's kappa and bootstrap confidence intervals (RQ2) |
| `scripts/build_text_pool.py` | sampling frame of masked learner texts for expert annotation |
| `scripts/engine_copy/` | copy of the pipeline's deterministic analysis step with the exit window as a parameter (`CR_EXIT_DAYS`), used for S5 |
| `VERIFIER_RULES.md` | the checks that code applies to every model output, and the model settings |
| `prompts/reader_prompts.md`, `prompts/writer_prompts.md` | the reader and writer prompts, verbatim; `{...}` marks values filled in by code |
| `scripts/new_analyses.py` | analyses of Sections 5.1-5.6 not covered above: binomial (cloglog) exit-hazard models, video length, exit concentration, score distribution, kappa and top-k overlap, flag rates by item type, equal-budget comparison (k = 3, 5, 10), standardised-hazard check, fix type by defect category |
| `scripts/make_fig2.py` | Fig. 2 (export size, build time, data reduction) |
| `scripts/make_figures.py` | Figs. 7-10 (run after `new_analyses.py`, which writes `equal_budget.csv`) |

Figs. 1 and 3-6 are a diagram and dashboard screenshots and are not produced by code here. The aggregated tables are read from `DATA_DIR`.

## What is not here, and why the scripts will not run as published

The scripts need data that cannot be shared (see *Data availability* in the article):

- the course platform's research exports and the per-course intermediate files derived from them, which are provided
  under a data-use agreement that does not permit redistribution;
- the aggregated tables S1–S10, which are available from the corresponding author on reasonable request and with the
  permission of the data provider;
- the mapping between course codes (C01–C34) and courses, which is kept confidential to protect the course provider.

Several scripts also call the production audit pipeline (the deterministic analysis step and the text-masking and
number-checking helpers). The pipeline is proprietary and not publicly available; its rules are described in Section 3
of the article and in `VERIFIER_RULES.md`. The scripts expect it at the path given by the environment variable `PIPELINE_DIR`. The exit-window sensitivity (S5) uses `scripts/engine_copy/analyze.py`, a copy of the pipeline's analysis step in which the 30-day exit window is a parameter (`CR_EXIT_DAYS`).

Paths to data that are not public are read from the folder `_internal/` and from environment variables:

| Variable | Meaning |
|---|---|
| `PIPELINE_DIR` | location of the production pipeline (not public) |
| `RAW_DIR` | folder with the raw course exports (not public) |
| `RUN_LOG` | build log of the pipeline, used for build times (not public) |
| `USER_ID_COL` | name of the learner-identifier column in the exports (partner-specific) |

## Requirements

Python 3.11 with pandas, NumPy, SciPy, statsmodels 0.15 and DuckDB 1.3.2; bootstrap seed 0.

## Licence

<!-- LICENCE: choose before publishing, e.g. MIT -->
