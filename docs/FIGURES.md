# Figures and source data

Execute from the repository root after installing `.[analysis]`:

```bash
python plots/energy_landscapes.py
python plots/summary_figures.py
python plots/algorithm_figures.py
python plots/source_distribution.py
python plots/three_dimensional.py
```

The energy galleries are evaluated directly from PHYBORA's frozen mathematical implementation and `fullscale/planned_instance_matrix.csv`. Other paper plots read published aggregate result tables in `data/aggregated/`, which are retained in the release. These scripts reproduce plotted data and labels; visual appearance may vary slightly with plotting-library versions. The generated PDF figures are written to `figures/`. Source code and aggregated inputs are included so figures can be regenerated.

The two optional 3D galleries are produced from evaluated two-dimensional source surfaces. Their plots contain only scientific panel labels; figure titles and explanatory captions belong in manuscript LaTeX, not inside the PDFs. The 3D row depicts the third 2D row (twisted representation or high-control recipe, respectively). Reproducing the figures **does not** rerun the 131 million optimization evaluations.

For rigorous data provenance, see the SHA-256-referenced original study plans. Some figure data are aggregated; full raw optimizer results are not included in this archive.
