"""Objective-only reference algorithms and explicit trusted external adapters.

These implementations are for new studies, not replacements for the original
historical fullscale_solvers module. All candidates go through the runner.
"""
from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module, metadata, util
from hashlib import sha256
from inspect import getsourcefile
from pathlib import Path
from typing import Callable

import numpy as np


def _box(bounds):
    return np.asarray(bounds, float).T


def _population(population, budget, minimum):
    if isinstance(population, bool) or not isinstance(population, (int, np.integer)):
        raise ValueError("population must be an integer")
    if population < minimum:
        raise ValueError(f"population must be at least {minimum}")
    if budget < minimum:
        raise ValueError(f"budget must be at least {minimum} for this optimizer")
    return min(int(population), budget)


def random_search(objective, dimension, bounds, budget, seed):
    rng = np.random.default_rng(seed)
    lo, hi = _box(bounds)
    for _ in range(budget):
        objective(rng.uniform(lo, hi))


def evolution_strategy(objective, dimension, bounds, budget, seed, sigma=0.09):
    if not 0 < sigma <= 1:
        raise ValueError("sigma must be in (0,1]")
    rng = np.random.default_rng(seed)
    lo, hi = _box(bounds)
    x = rng.uniform(lo, hi)
    fx = objective(x)
    for _ in range(budget - 1):
        y = np.clip(x + sigma * (hi - lo) * rng.normal(size=dimension), lo, hi)
        fy = objective(y)
        if fy < fx:
            x, fx = y, fy
            sigma = min(0.275, sigma * 1.09)
        else:
            sigma = max(0.0075, sigma * 0.985)


def differential_evolution(objective, dimension, bounds, budget, seed,
                           population=30, mutation=0.8, crossover=0.9):
    """Asynchronous DE/rand/1/bin with clipping; documented reference variant."""
    if not 0 < mutation <= 2 or not 0 <= crossover <= 1:
        raise ValueError("Require 0 < mutation <= 2 and 0 <= crossover <= 1")
    rng = np.random.default_rng(seed)
    lo, hi = _box(bounds)
    n = _population(population, budget, 4)
    x = rng.uniform(lo, hi, (n, dimension))
    f = objective(x)
    while objective.remaining:
        for i in range(n):
            if not objective.remaining:
                return
            a, b, c = rng.choice(np.delete(np.arange(n), i), size=3, replace=False)
            trial = np.clip(x[a] + mutation * (x[b] - x[c]), lo, hi)
            mask = rng.random(dimension) < crossover
            mask[rng.integers(dimension)] = True
            trial = np.where(mask, trial, x[i])
            value = objective(trial)
            if value <= f[i]:
                x[i], f[i] = trial, value


def particle_swarm(objective, dimension, bounds, budget, seed,
                   population=30, inertia=0.7298, cognitive=1.49618, social=1.49618):
    if not all(np.isfinite(v) and v >= 0 for v in (inertia, cognitive, social)):
        raise ValueError("PSO coefficients must be finite and nonnegative")
    rng = np.random.default_rng(seed)
    lo, hi = _box(bounds)
    n = _population(population, budget, 2)
    x = rng.uniform(lo, hi, (n, dimension))
    velocity = rng.uniform(-0.1, 0.1, x.shape) * (hi - lo)
    best = x.copy()
    fbest = objective(x)
    while objective.remaining:
        k = min(n, objective.remaining)
        g = best[np.argmin(fbest)].copy()
        velocity[:k] = np.clip(inertia * velocity[:k] +
            cognitive * rng.random((k, dimension)) * (best[:k] - x[:k]) +
            social * rng.random((k, dimension)) * (g - x[:k]), -(hi - lo), hi - lo)
        x[:k] = np.clip(x[:k] + velocity[:k], lo, hi)
        vals = objective(x[:k])
        improved = vals < fbest[:k]
        best[:k][improved] = x[:k][improved]
        fbest[:k][improved] = vals[improved]


def genetic_algorithm(objective, dimension, bounds, budget, seed,
                      population=30, mutation=0.1):
    """Steady-state real-coded GA: binary tournament, blend, Gaussian mutation."""
    if not 0 <= mutation <= 1:
        raise ValueError("mutation must be in [0,1]")
    rng = np.random.default_rng(seed)
    lo, hi = _box(bounds)
    n = _population(population, budget, 2)
    x = rng.uniform(lo, hi, (n, dimension))
    scores = objective(x)
    def select():
        a, b = rng.choice(n, size=2, replace=False)
        return x[a if scores[a] <= scores[b] else b]
    while objective.remaining:
        w = rng.random(dimension)
        y = w * select() + (1-w) * select()
        y += (rng.random(dimension) < mutation) * rng.normal(0, 0.1, dimension) * (hi-lo)
        y = np.clip(y, lo, hi)
        score = objective(y)
        worst = int(np.argmax(scores))
        if score < scores[worst]:
            x[worst], scores[worst] = y, score


def scipy_de(objective, dimension, bounds, budget, seed, population_multiplier=6):
    from scipy.optimize import differential_evolution as de
    if (isinstance(population_multiplier, bool) or
            not isinstance(population_multiplier, (int, np.integer)) or population_multiplier < 1):
        raise ValueError("population_multiplier must be a positive integer")
    de(objective, bounds, rng=np.random.default_rng(seed),
       popsize=int(population_multiplier), maxiter=budget, polish=False,
       tol=0.0, atol=0.0, mutation=(0.5, 1.0), recombination=0.7)


def cma_es(objective, dimension, bounds, budget, seed, sigma=0.14):
    """Optional reference adapter for installed pycma; may stop naturally."""
    import cma
    if not 0 < sigma <= 1:
        raise ValueError("sigma must be in (0,1]")
    rng = np.random.default_rng(seed)
    lo, hi = _box(bounds)
    # Work in unit coordinates to accommodate unequal variable ranges.
    es = cma.CMAEvolutionStrategy(rng.uniform(0.25, 0.75, dimension), sigma, {
        "bounds": [0., 1.], "seed": int(seed) % (2**31-2) + 1,
        "verbose": -9, "verb_disp": 0, "verb_log": 0,
        "tolfun": 0, "tolx": 0, "maxfevals": budget})
    while objective.remaining and not es.stop():
        pop = es.ask()
        k = min(len(pop), objective.remaining)
        vals = objective(np.clip(lo + np.asarray(pop[:k]) * (hi-lo), lo, hi))
        if k == len(pop):
            es.tell(pop, vals.tolist())


@dataclass(frozen=True)
class Optimizer:
    id: str
    optimize: Callable
    description: str
    source: str
    revision: str | None = None
    dependency: str | None = None


_BUILTINS = (
    Optimizer("random", random_search, "Uniform random search", "PHYBORA reference"),
    Optimizer("es", evolution_strategy, "Adaptive (1+1)-ES", "PHYBORA reference"),
    Optimizer("de", differential_evolution, "Asynchronous DE/rand/1/bin", "PHYBORA reference"),
    Optimizer("pso", particle_swarm, "Global-best particle swarm", "PHYBORA reference"),
    Optimizer("ga", genetic_algorithm, "Steady-state real-coded genetic algorithm", "PHYBORA reference"),
    Optimizer("scipy-de", scipy_de, "SciPy differential_evolution adapter", "SciPy", dependency="scipy"),
    Optimizer("cmaes", cma_es, "pycma CMA-ES adapter", "pycma", dependency="cma"),
)
_registry = {spec.id: spec for spec in _BUILTINS}
_aliases = {"cma": "cmaes"}


def register_optimizer(spec: Optimizer):
    """Register explicitly in this process; cannot replace built-in names."""
    if not isinstance(spec, Optimizer) or not callable(spec.optimize):
        raise TypeError("Expected an Optimizer with a callable")
    if not isinstance(spec.id, str) or not spec.id or ":" in spec.id or spec.id in _registry or spec.id in _aliases:
        raise ValueError("Invalid or already registered optimizer ID")
    _registry[spec.id] = spec


def _package_version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def list_algorithms():
    """List local registry and installed entry-point metadata without loading plugins."""
    records = [dict(id=s.id, description=s.description, source=s.source,
                    dependency=s.dependency, available=not s.dependency or util.find_spec(s.dependency) is not None)
               for s in _registry.values()]
    for ep in metadata.entry_points(group="phybora.optimizers"):
        records.append(dict(id=f"plugin:{ep.name}", description=ep.value,
                            source=ep.dist.name if ep.dist else "installed entry point",
                            dependency=None, available=True))
    return records


def resolve_optimizer(algorithm: str | Callable | Optimizer, *, source=None, revision=None):
    """Resolve local ID, explicit callable, module:callable, or installed plugin:ID.

    No fetching, installation or remote code evaluation is performed. Importing
    an external module executes Python code; only use independently reviewed code.
    """
    if isinstance(algorithm, Optimizer):
        spec = algorithm
    elif callable(algorithm):
        spec = Optimizer(getattr(algorithm, "__name__", "external"), algorithm,
                         "User-supplied optimizer", source or "local callable", revision)
    elif isinstance(algorithm, str):
        key = _aliases.get(algorithm, algorithm)
        if key in _registry:
            spec = _registry[key]
        elif key.startswith("plugin:"):
            matches = list(metadata.entry_points(group="phybora.optimizers", name=key[7:]))
            if len(matches) != 1:
                raise ValueError(f"Expected exactly one installed entry point for {key!r}")
            ep = matches[0]
            spec = Optimizer(key, ep.load(), ep.value,
                             ep.dist.name if ep.dist else "installed entry point",
                             ep.dist.version if ep.dist else None)
        elif ":" in key:
            module, symbol = key.split(":", 1)
            if not all(p.isidentifier() for p in module.split(".")) or not symbol.isidentifier():
                raise ValueError("Expected an installed Python module:callable, not a URL or file")
            spec = Optimizer(key, getattr(import_module(module), symbol), "Explicit external adapter",
                             source or module, revision)
        else:
            raise ValueError(f"Unknown algorithm {key!r}; see phybora.list_algorithms()")
    else:
        raise TypeError("algorithm must be an ID, callable or Optimizer")
    if not callable(spec.optimize):
        raise TypeError("Optimizer adapter must be callable")
    if spec.dependency and util.find_spec(spec.dependency) is None:
        raise ImportError(f"{spec.id} requires {spec.dependency}; install the optional optimizer dependency")
    return spec


def provenance(spec):
    fn = spec.optimize
    digest = None
    try:
        file = getsourcefile(fn)
        if file and Path(file).is_file():
            digest = sha256(Path(file).read_bytes()).hexdigest()
    except (TypeError, OSError):
        pass
    return dict(id=spec.id, description=spec.description, source=spec.source,
                declared_revision=spec.revision, adapter=f"{getattr(fn, '__module__', '?')}:{getattr(fn, '__qualname__', type(fn).__name__)}",
                adapter_file_sha256=digest, dependency=spec.dependency,
                dependency_version=_package_version(spec.dependency) if spec.dependency else None)
