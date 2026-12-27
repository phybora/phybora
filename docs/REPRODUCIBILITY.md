# Reproducing frozen Native v2.3 experiments

The original experiment-run IDs and seed domains are reproducibility identifiers,
not part of PHYBORA's public name. Newly created plans identify the project as
`PHYBORA-v1.0`. `manifest()` emits PHYBORA-branded metadata; only
`archived_manifest()` emits the exact legacy manifest required to replay frozen work. Do not edit the plans or `fullscale/planned_instance_matrix.csv`: they are SHA-256-addressed evidence and preserve deterministic seeds, source designs, evaluation budgets, and repetition pairing.

## Source-level computation

```bash
# Verify one frozen plan (read-only):
python scripts/fullscale_jobs.py pending --run-id native_v23_qualify_all_01

# Execute an individual task in a writable checkout:
python scripts/fullscale_jobs.py task --run-id native_v23_qualify_all_01 --index 0

# Summarize verified completion:
python scripts/fullscale_jobs.py summary --run-id native_v23_qualify_all_01

# Only when all tasks are complete:
python scripts/fullscale_jobs.py finish --run-id native_v23_qualify_all_01
```

Frozen full-study plans: `native_v23_qualify_all_01` (300 source-level tasks), `native_v23_info_design_01` (180 tasks), `native_v23_opt_design_01` (5,760 tasks), `native_v23_opt_heldout_01` (3,840 tasks). The original qualification table is also bundled for comparison. Total recorded optimization records were 99,200 and total recorded evaluations 131,198,442.

The `finish` action refuses incomplete or invalid tasks. Completed task shards are checksum-verified and skipped rather than overwritten. Running the full plans can require substantial computation; there is no need to rerun them to use the generator.

The runner writes `results/<run_id>/shards/` and merged CSVs under `results/<run_id>/merged/`. Use a writable repository copy. No account-specific SLURM directives are needed; array job schedulers can execute one task index per worker. If several workers share a filesystem, assign each task index to a single writer and do not execute `finish` until all tasks are complete.

## Independent analyses from original raw CSVs

After staging merged results at the paths above, run:

```bash
python analysis/full_stage_d.py --project . --out results/stage_d_public
python analysis/regime_diagnostics.py --project . --out results/regime_diagnostics_public
```

The Stage D script additionally requires the original information dataset. The regime diagnostics only require optimization design and held-out CSVs. Both analyses validate their original column conventions and expected counts; they do not call the benchmark objectives.

For source-level descriptive analysis, see:

```bash
python scripts/fullscale_analyze.py \
  --qualify-run native_v23_qualify_all_01 \
  --information-run native_v23_info_design_01 \
  --optimization-run native_v23_opt_design_01 \
  --out results/descriptive_summary
```

## Replication and software environment

The frozen plans record optimization algorithms and repetitions, and the matrix records every source and representation. Each optimizer's objective is called through an evaluation-counting wrapper. Its target is `0.01*source_scale`, but target attainment does not terminate the run. The stored normalized gap is `max(best,0)/source_scale`, with the known optimum equal to zero. Most trial evaluations reach `200D`; a small number terminate internally. The source scale is the 80th-minus-20th percentile spread of 256 deterministic uniform native-energy evaluations.

Use recorded package versions or a versioned execution environment for strict numerical replication. Dependency or BLAS changes can affect optimizer trajectories and floating-point details, especially for CMA-ES. Exact byte-for-byte identity of rerun optimizer CSVs across arbitrary software versions is **not guaranteed**.

## Integrated-analysis synthetic compatibility test

```bash
python tests/smoke_stage_d_synthetic.py
```

This creates temporary **synthetic** CSVs with the full output schema and record counts to verify the analysis pipeline. It is not a rerun of the actual experiment, and its simulated values must not be interpreted as scientific findings.

The portable archive verifier checks the original manifest fingerprints and numerical minimizers without requiring byte-identical math-library rounding. See [strict and portable replay](PORTABLE_ARCHIVE_REPLAY.md).
