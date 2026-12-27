# PHYBORA v1.0: Python API

The package is named `phybora-benchmark` and imported as `phybora`. This
repository candidate retains the original 1.0.0rc3 engine and adds a
convenience and version-aware experiment API (RC7), licensed under GPL-3.0-only.
The first public release candidate, [1.0.0rc7](https://pypi.org/project/phybora-benchmark/1.0.0rc7/), is published on PyPI. The stable installation commands below refer to version 1.0.0 and apply after the gated publishing workflow succeeds. Until then, pin 1.0.0rc7.

## Install the published package

```shell
python -m pip install phybora-benchmark==1.0.0
python -m phybora list
```

To additionally enable CMA-ES:

```shell
python -m pip install "phybora-benchmark[optimizers]==1.0.0"
```

From a cloned source checkout, `python -m pip install .` remains available.

## Generate and evaluate

```python
from phybora.api import generate, families, load

print(families())
problem = generate(
    family="elastic_network", dimension=10, seed=42,
    placement_seed=1409, geometry_seed=7,
    pattern="overlap", strength=1.4,
)
print(problem.bounds)
print(problem.optimum)                  # known global minimum value, zero
print(problem(problem.minimizer))        # evaluated numerical residual
X, y = problem.sample(100, seed=21)      # vectorized uniform evaluation
problem.save("instance.json")
replayed = load("instance.json")         # checks both instance fingerprints
```

The original API remains available:

```python
from phybora import make_placed_instance
p = make_placed_instance("elastic_network", 10, 42, 1409, 7,
                         "overlap", 1.4)
```

Use the original seeds and settings for historical reproduction. The API's
`seed` is the original `instance_seed`; its default placement seed is the
same integer, passed to the separate placement seed domain. The public
and archival fingerprints are distinct and preserved. Saved API files
are seed-based replay specifications, not numerical-environment-independent
serialized objectives. A mismatch is an error rather than a silent fallback.

## Version-aware API and experiment runner

See [version extensions](EXTENSIONS.md) and [optimizer guide](OPTIMIZERS.md) for the higher-level `phybora.generate`, `phybora.run` and `phybora.run_experiment` interface, external plugins, and researcher-selected budgets.

## Integration with an optimizer

```python
from scipy.optimize import differential_evolution
result = differential_evolution(problem, problem.bounds, rng=123,
                                maxiter=100, popsize=10, polish=False)
print(result.fun, result.fun - problem.optimum)
```

This is an integration example, not a registered experiment or an equal-budget
benchmark comparison.

## Families

| Identifier | Energy construction |
|---|---|
| elastic_network | Elastic network |
| morse_multiwell | Sextic multiwell |
| pinned_lattice | Pinned lattice |
| disordered_field | Disordered field |
| landau_transition | Landau transition |

Dimensions must be at least 2. Domain: [-1,1]^D. Evaluations accept a
D-vector or an N-by-D array; out-of-domain and non-finite input are rejected
by the frozen engine. Patterns: identity, local, disjoint, overlap.
The original `make_placed_instance` signature and physical controls are
unchanged (see the implementation and existing documentation).

## CLI

```shell
python -m phybora --family pinned_lattice --dimension 5 --instance-seed 42 --placement-seed 1409 --geometry-seed 7 --pattern overlap --strength 1.4
```

The CLI prints the known minimizer, numerical residual and both fingerprints.
A remote HTTP API is not required to use the package. Research users can
run locally without a web server.
