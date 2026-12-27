# Published package installation verification

The scientific edition is PHYBORA-v1.0. The software release currently
under verification is `phybora-benchmark==1.0.0rc7`. The numerical engine,
historical manifests, experimental files and frozen release tag are unchanged.

## Clean installation

Run from a directory **outside** a source checkout:

```shell
python -m pip install "phybora-benchmark[optimizers,rest]==1.0.0rc7" "httpx>=0.27,<1"
python -m phybora --version
python -m phybora list
python -m phybora algorithms
```

The extras are optional for normal use. The installed-package test requires
`httpx` only when testing the HTTP service. Use a separate environment for
research to avoid interference from other packages.

Run a small real benchmark campaign (choose a new output folder):

```shell
python -m phybora run v1 --algorithm de pso cmaes --family elastic_network --dimension 5 --instance-seed 42 --runs 2 --budget 101 --out phybora-smoke
```

The number 101 is a smoke-test setting, **not** a benchmark limit.
Inspect `summary.json`, `results.csv`, `plan.json` and `runs.jsonl`. Early
optimizer stopping is reported accurately; it is not padded to the budget.

## Automated installation matrix

The [Published package installation workflow](https://github.com/phybora/phybora/actions/workflows/pypi-installation.yml)
runs on Ubuntu, macOS and Windows with Python 3.10 and 3.12. Each job
installs the exact public release (including optimizer and REST extras)
from PyPI, outside the checkout, checks dependencies, and confirms that
the imported module comes from the installed distribution. It checks:

- Five energy families, four representation patterns, dimensions 2 and 5
  (40 configured instances), known optimum, vector evaluation and same-environment
  save/replay.
- All seven optimizer adapters, FE limits and final traces.
- Atomic rejection of oversized FE batches.
- CLI edition and algorithm catalogues, and a two-repeat installed-package
  campaign with DE, PSO and CMA-ES, including durable output files.
- A reviewed local external module adapter consuming its complete evaluation budget.
- Seven optional REST checks, including numerical agreement with the Python
  API and invalid-point rejection.

Every matrix job uploads its own environment and test result as a JSON
artifact. A successful source-checkout build alone is not a substitute.

The release build uploaded on 2026-12-27 was independently installed from its
verified GitHub Actions artifact on Linux x86_64, Python 3.12.16, NumPy 2.3.5,
SciPy 1.17.0: 40 instances, six base optimizers, four CLI campaign runs,
one external adapter run and seven REST checks, all passed. The local artifact test did not test
the optional CMA-ES dependency or independently redownload the wheel from PyPI.
A user also demonstrated a public PyPI install and both catalogues on
Windows/Python 3.15. The new hosted matrix is designed to confirm all
three operating systems from the PyPI index; do not report it as passing
until its jobs actually complete.

The same script may be run manually from outside the source checkout:

```shell
python /path/to/phybora/tests/smoke_installed_package.py --with-cma --with-rest
```

Omit either flag if the corresponding extras are not installed. Use
`--report` to choose the JSON report path. This is functional smoke testing,
not a research performance comparison or a rerun of the historical campaign.
