# Optimizers, external repositories and experiments

PHYBORA provides a researcher-controlled experiment runner rather than a
fixed competition protocol. The new optimizer layer does **not** change the
historical v1 numerical generator, the original fullscale solver code, or
reported manuscript experiments.

## Included algorithm options

The following are documented reference implementations or external-library
adapters, not claimed to reproduce any original algorithm publication exactly.

| ID | Method and defaults |
|---|---|
| random | Uniform random search |
| es | (1+1)-ES, relative initial step `sigma=0.09`; multiplicative adaptation |
| de | Asynchronous DE/rand/1/bin; population 30, F=0.8, CR=0.9, clipping |
| pso | Global-best PSO; population 30, inertia 0.7298, cognitive/social 1.49618, span velocity clipping |
| ga | Steady-state real-coded GA; population 30, binary tournaments, interpolation, Gaussian mutation probability 0.1, replace worst if improved |
| scipy-de | SciPy's differential_evolution; population multiplier 6, mutation (0.5,1), CR=0.7, no polishing |
| cmaes | Optional installed pycma adapter, unit-box scaling, sigma 0.14; alias `cma` |

Install the optional dependency for CMA-ES:

```sh
python -m pip install "phybora-benchmark[optimizers]==1.0.0rc7"
```

The five NumPy reference algorithms and SciPy adapter are included with the
base installation. SciPy and pycma retain their upstream licences; no
third-party optimizer source is bundled. New algorithms may be registered
without modifying the benchmark generator. DE requires at least four FEs;
PSO and GA require at least two for population initialization. Population
size is reduced to fit a smaller requested budget when possible.

## Evaluation budgets

There is **no PHYBORA-imposed upper limit on the number of objective
evaluations**. Set any positive integer budget and any positive repetition
count. There is no compulsory dimension multiplier, time limit, or default
competition budget. Users are responsible for computational resources.

```python
import phybora

p = phybora.generate("elastic_network", dimension=20, seed=42,
                     version="PHYBORA-v1.0")
result = phybora.run(p, "de", budget=1_000_000, seed=7,
                     settings={"population": 100, "mutation": 0.6},
                     trace_every=1000)
result.save("run.json")
print(result.nfe, result.best_value, result.error, result.status)
```

A fresh counter is created for each call. One point consumes one FE; an
N-by-D array consumes N. Invalid shape, nonfinite or out-of-box coordinates,
and batches larger than the remaining budget raise without consuming FEs.
Atomic over-budget rejection allows the optimizer to retry with a smaller
batch. The best solution is determined exclusively from evaluated candidates,
not the algorithm's return value. A target hit is recorded without forcing
early termination; target error defaults to 1e-8. No fake FEs or trace padding
are added after optimizer termination. The status is `budget_exhausted`,
`returned_early`, or `batch_over_budget`. Unexpected individual errors
propagate; campaigns record failed runs and continue.

The evaluator counts scalar calls even for a batched request, so the
numerical path is the same for all adapters. Trace samples are captured at
FE 1, every trace interval, and the final completed FE. Adjust the interval
to control memory and output sizes for very large budgets. Report early and
failed runs as such, not as full-budget runs.

## External algorithm contract (compatible with GNBG)

Use your own callable, a reviewed local/installed module, or an independently
distributed plugin. The optimizer receives only the objective callable,
dimension, a **copy** of the (D,2) NumPy bounds array, the requested budget,
and an explicit algorithm seed. Extra settings are keyword arguments.

```python
import numpy as np

def optimize(objective, dimension, bounds, budget, seed):
    rng = np.random.default_rng(seed)
    while objective.remaining:
        n = min(128, objective.remaining)
        objective(rng.uniform(bounds[:,0], bounds[:,1], (n, dimension)))
```

The objective exposes `remaining`, `used`, and `budget` as well as
`__call__`. Optimizers must not inspect private evaluator or benchmark
internals, which contain the known optimum. This protocol is not a security
sandbox. Use independently reviewed trusted code only.

### Existing algorithms in other repositories

Clone or install approved upstream packages into the same Python environment,
pinning a specific commit or release for reproducibility. Example (replace
the placeholders with the real repository and commit):

```sh
python -m pip install "git+https://github.com/OWNER/REPOSITORY.git@FULL_COMMIT_SHA"
```

Alternatively, use a reviewed local checkout without installing it:
```sh
phybora run v1 --algorithm my_adapter:optimize --algorithm-path /path/to/reviewed/checkout --family elastic_network --dimension 10 --budget 100000 --out results/external
```

If the repository's solver API differs, create a thin wrapper satisfying
the contract above. PHYBORA does not download, update, execute arbitrary URLs,
or infer APIs of unfamiliar algorithms automatically. Upstream licences
and distribution conditions must be respected.

For the GNBG reference algorithms, install a reviewed GNBG checkout containing
its `gnbg.algorithms` module, then use these entry points:

```python
import phybora
p = phybora.generate("pinned_lattice", 10, 42)
r = phybora.run(p, "gnbg.algorithms:jade", budget=100_000, seed=7,
                source="https://github.com/dsmlossf/gnbg-benchmark",
                revision="REPLACE_WITH_PINNED_COMMIT")
```

The same mechanism works for `gnbg.algorithms:random_search`, `:de`,
`:pso`, `:ga`, `:cmaes`, `:shade`, and `:lshade`; confirm
availability in your installed GNBG version. Those are GNBG reference
variants, not a second PHYBORA implementation or author-provided originals.
The exact GNBG source snapshot retrieved for validation (Git blob
`30d1c23393eed0f19ed86a50374842ebe711f1be`, algorithms.py) ran all eight
methods to 257 FEs each on a PHYBORA instance. The full GNBG installation
was not tested or bundled. For a paper, use the actual pinned checkout commit.

### Installed plugins and local registration

A separately packaged adapter can advertise an entry point in its own
`pyproject.toml`:

```toml
[project.entry-points."phybora.optimizers"]
my_solver = "my_package.adapter:optimize"
```

After installation, call `phybora.run(p, "plugin:my_solver", budget=...`).
List installed plugin metadata using `phybora algorithms`. Listing does not
load code; selecting a plugin imports and executes it explicitly.
Duplicate plugin names are rejected at resolution.

For programmatic registration:

```python
phybora.register_optimizer(phybora.Optimizer(
    "my-solver", optimize, "My solver adapter", "my-repository", "commit-id"
))
result = phybora.run(p, "my-solver", budget=100_000, seed=11)
```

Names already registered cannot be overwritten. Registrations are local to
the current Python process. Full external dependency versions and repository
commit hashes must be recorded by the researcher; adapter-file hashes do not
authenticate transitive dependencies or prove a declared revision.

## Campaigns

```bash
phybora list
phybora describe PHYBORA-v1.0
phybora algorithms
phybora run PHYBORA-v1.0 --algorithm de pso ga --families elastic_network landau_transition --dimensions 10 20 40 --instance-seeds 42 43 --runs 30 --budget 1000000 --out results/study
```

These are example commands, not a mandated experiment design. Choose budgets,
configurations, seeds, targets, and repetitions appropriate to your research.
The Python `phybora.run_experiment` interface accepts the same axes and
`instance_config` / `algorithm_settings` dictionaries. The CLI accepts JSON
objects via `--instance-config` and `--algorithm-settings`. Use identical
instance settings, seeds and budgets for matched comparisons. Every
algorithm gets the same algorithm seed for the same repetition.

Each new output directory includes `plan.json`, `results.csv`,
`runs.jsonl` (complete records and traces), and a final `summary.json`.
Rows are flushed after each run. An existing directory is never overwritten.
Metadata includes the edition, configuration, instance/archived fingerprints,
adapter identity, declared source and revision, adapter source-file SHA-256
when available, package versions, raw objective/error, target hit FE, status,
and elapsed time. Failed runs have an error message, not a fabricated score.
The current runner is serial and does not implement automatic restart,
parallel jobs, or official cross-edition rankings. For independent
parallelization, use separate output directories.
