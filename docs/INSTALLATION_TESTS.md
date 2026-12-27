# Published package installation verification

The scientific edition is PHYBORA-v1.0. The first published release candidate is `phybora-benchmark==1.0.0rc7`; the stable release target is `1.0.0`. The numerical engine,
historical manifests, experimental files and frozen release tag are unchanged.

## Clean installation

Run from a directory **outside** a source checkout. Use the stable version after publication, or retain `1.0.0rc7` until the publishing workflow succeeds:

```shell
python -m pip install "phybora-benchmark[optimizers,rest]==1.0.0" "httpx>=0.27,<1"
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
Windows/Python 3.15. The hosted RC7 matrix ([run 52128174964](https://github.com/phybora/phybora/actions/runs/52128174964))
passed all four Windows/Linux jobs, including CMA-ES. Both macOS jobs
were cancelled before test execution, including the rerun. macOS is
unverified, not a demonstrated compatibility failure.

The same script may be run manually from outside the source checkout:

```shell
python /path/to/phybora/tests/smoke_installed_package.py --version 1.0.0 --with-cma --with-rest
```

Omit either flag if the corresponding extras are not installed. Use
`--report` to choose the JSON report path. This is functional smoke testing,
not a research performance comparison or a rerun of the historical campaign.

## Stable release gate

The tag-triggered publication workflow builds exactly one set of release
distributions. The already-built wheel is installed in separate hosted jobs
on Windows, Linux and the explicit macOS 15 ARM runner (Python 3.10 and 3.12).
Each job validates the actual installed release with CMA-ES and REST extras.
The PyPI publish job requires all six jobs to succeed. GitHub Release
creation follows successful publication. No scientific source or frozen
archive is changed to achieve portability.

The published-package workflow runs again after a successful publish
workflow, installing the released version from PyPI. It can also be
dispatched manually with a specific version. Push and pull-request checks
default to the already-published RC7 to avoid testing an unavailable release.
If a hosted runner is cancelled, do not count that as a passing test, and
rerun only unfinished jobs. When the PyPI step has succeeded, do not rerun a
successful publish job or recreate its tag; PyPI versions are immutable.
