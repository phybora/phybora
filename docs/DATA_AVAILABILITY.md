# Data provenance and availability

## Bundled evidence

- `fullscale/planned_instance_matrix.csv`: exact 3,100-row frozen design, SHA-256 `67a44480fa1f389337d9021fb26f6fb82cc7ae3207acb8120e3ef4de0b1ac85b`.
- `plans/*/config.json`: four frozen qualification/information/optimization plans, each with its own plan hash.
- `data/aggregated/qualification_results.csv` and `qualification_summary.json`: archived 3,100 numerical qualification records.
- `appendix_data/`: publication analysis tables and figure-data inputs.

## Raw optimization outputs not included

The exact original merged optimizer result CSVs, 59,520 design records and 39,680 held-out records, and the 11,160-row information dataset are **not included** in this distributable candidate. The code under `analysis/` can recompute the principal summaries once they are supplied, but users cannot independently regenerate the paper's aggregate results solely from the included data without repeating those experiments.

Expected archival paths for original runs:

- `results/native_v23_info_design_01/merged/results.csv`
- `results/native_v23_opt_design_01/merged/results.csv`
- `results/native_v23_opt_heldout_01/merged/results.csv`

Original published-aggregate source hashes from the previous scientific audit (subject to verification when raw datasets are staged):

- information: `8759323ef19f686780879a36e3aed91d793d542cd6a07e8f7f92c740474e7055`
- optimization design: `8d3a5bb79bb982e5bb85e5540a47495af9c38a6fffc25977f083c0fd10ecf997`
- optimization held-out: `3205ce2c085eceeb89db34cad0fa90ad6c9ba113decc781de937102b365064f7`

A public archival data deposit of these original merged CSVs is recommended prior to publication. Preserve filenames and data hashes without rewriting recorded results.
