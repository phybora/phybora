# PHYBORA

**PHYsics-derived Benchmark for Optimization Regime Analysis**

PHYBORA is a configurable physics-derived benchmark generator for continuous
optimization. The v1 engine generates five physical-energy families, exposes
known global minimum values, and supports controlled changes in spatial
geometry with exact historical instance identities.

[Official website](https://phybora.github.io/) · [Scientific citation](../CITATION.md)

The v1 software uses GPL-3.0-only. The first public release candidate, 1.0.0rc7, is available on [PyPI](https://pypi.org/project/phybora-benchmark/1.0.0rc7/). Version 1.0.0 is the stable release target; its installation command applies once the gated [publishing workflow](https://github.com/phybora/phybora/actions/workflows/publish.yml) succeeds. Full raw experiment data and archival citation metadata remain separate tasks.

## Python

```bash
python -m pip install phybora-benchmark==1.0.0
```

```python
from phybora.api import generate

problem = generate("elastic_network", dimension=10, seed=42,
                   placement_seed=1409, pattern="overlap", strength=1.4)
X, y = problem.sample(100, seed=1)
print(problem.optimum, problem(problem.minimizer))
problem.save("instance.json")
```

[Website API guide](https://phybora.github.io/api.html) ·
[Python API guide](../docs/PYTHON_API.md) ·
[Optimizers and external plugins](../docs/OPTIMIZERS.md) ·
[Future editions](../docs/EXTENSIONS.md) ·
[Optional HTTP API](../docs/REST_API.md) ·
[Original release documentation](../README.md) ·
[Reproduction guide](../docs/REPRODUCIBILITY.md) ·
[Release status](../docs/RELEASE_STATUS.md) ·
[Repository and validation notes](../REPOSITORY.md)

## Versions

- **v1.0**: manuscript-compatible frozen numerical engine; the `main`
  software includes an optional convenience API without altering the engine.
- **v2.0**: separate research development on composition, coupling and
  geometry. The frozen ARES study is an independent private research
  branch and is not included in the v1 public software.

Do not treat local mathematical qualification or pilot performance as
completed confirmatory experiments.

## Copyright

Copyright © 2026 Rohit Salgotra. Licensed under [GPL-3.0-only](../LICENSE).
See [copyright](../COPYRIGHT.md), [licensing policy](../docs/LICENSING.md) and [contribution guidance](../CONTRIBUTING.md).

## Project stewardship

Founder and official release maintainer: Rohit Salgotra.
[Governance](../GOVERNANCE.md) · [Project identity](../docs/PROJECT_IDENTITY.md) · [Alternative licensing](../docs/COMMERCIAL_LICENSING.md). GPLv3-compliant independent forks and commercial use do not require approval; the maintainer controls official release status.
