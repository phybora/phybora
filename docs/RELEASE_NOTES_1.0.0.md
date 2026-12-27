# PHYBORA 1.0.0

First stable software release of the PHYBORA-v1.0 scientific benchmark.

## Scope

- Five configurable physics-derived energy families, known global optima,
  deterministic seeds and controlled geometric representations.
- Version-aware Python API, CLI, counted optimizer campaign runner,
  seven optimizer adapters including optional CMA-ES, and explicit external
  algorithm/plugin integration.
- Researcher-defined evaluation budgets and repetition counts; no
  PHYBORA-imposed upper budget limit.
- Independently registered future scientific editions and named variants.
- Optional local HTTP API and a public documentation website.
- GPL-3.0-only software licence, scientific citation and release provenance.

## Scientific compatibility

The frozen v1 generator, original data, seeds, historical manifests,
objective evaluations and archived experimental identities are unchanged
from 1.0.0rc7. The stable promotion changes release metadata, documentation
and verification/publication workflows, not the benchmark mathematics.
Full independent reaggregation of the original optimizer study still
requires its original raw merged results. No research v2 implementation
is included and no software archival DOI is claimed.

## Release validation

The publishing workflow requires source tests, release-file checksum
verification, all 3,100 archived-instance checks, distribution validation,
and installed-wheel checks on Linux, Windows and macOS (Python 3.10 and
3.12) before uploading to PyPI. Each wheel check exercises all five energy
families, seven optimizer adapters, external adapters, budget accounting,
campaign output and optional HTTP endpoints. Consult the linked workflow
for actual runner outcomes. This is functional validation, not a rerun of
the full historical research campaign.

## Installation

```shell
python -m pip install phybora-benchmark==1.0.0
```

For the optional CMA-ES adapter:

```shell
python -m pip install "phybora-benchmark[optimizers]==1.0.0"
```

- Website: https://phybora.github.io/
- API guide: https://phybora.github.io/api.html
- Package: https://pypi.org/project/phybora-benchmark/1.0.0/
- Source: https://github.com/phybora/phybora
- Citation: https://github.com/phybora/phybora/blob/v1.0.0/CITATION.cff
