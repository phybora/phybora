"""Reproducible, objective-only experiment runner for registered PHYBORA editions."""
from __future__ import annotations

import csv
import json
import platform
from dataclasses import asdict, dataclass
from importlib.metadata import version, PackageNotFoundError
from numbers import Integral
from pathlib import Path
from time import perf_counter

import numpy as np

from .optimizers import resolve_optimizer, provenance
from .registry import registry


class BudgetExhausted(RuntimeError):
    """A candidate or batch would exceed the researcher-selected FE budget."""


def _int(value, name, minimum=0):
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


class BudgetedObjective:
    """One FE per row; nonconforming or over-budget requests consume no FEs.

    Only the callable and remaining/budget are public optimizer-facing API.
    This is not a sandbox: optimizers must not inspect evaluator internals.
    """
    def __init__(self, problem, budget, target_error=1e-8, trace_every=100):
        self._problem = problem
        self._budget = _int(budget, "budget", 1)
        self._trace_every = _int(trace_every, "trace_every", 1)
        self._dimension = _int(problem.dimension, "dimension", 1)
        self._bounds = np.asarray(problem.bounds, dtype=float).copy()
        if (self._bounds.shape != (self._dimension, 2) or not np.all(np.isfinite(self._bounds))
                or np.any(self._bounds[:, 0] >= self._bounds[:, 1])):
            raise ValueError("Expected finite, strictly ordered (D,2) box bounds")
        self._optimum = float(problem.optimum)
        self._target_error = float(target_error)
        if not np.isfinite(self._optimum) or not np.isfinite(self._target_error) or self._target_error < 0:
            raise ValueError("Known optimum and nonnegative target_error must be finite")
        self._nfe = 0
        self._best = float("inf")
        self._best_x = None
        self._hit_fe = None
        self._trace = []

    @property
    def budget(self):
        return self._budget

    @property
    def remaining(self):
        return self._budget - self._nfe

    @property
    def used(self):
        """Counted evaluations; compatible with existing GNBG adapters."""
        return self._nfe

    def __call__(self, x):
        points = np.asarray(x, dtype=float)
        scalar = points.ndim == 1
        if scalar:
            points = points[None, :]
        if points.ndim != 2 or points.shape[1] != self._dimension or not len(points):
            raise ValueError("Expected one D-vector or nonempty N-by-D array")
        if len(points) > self.remaining:
            raise BudgetExhausted("Request exceeds remaining FE budget; no evaluations consumed")
        if (not np.all(np.isfinite(points)) or np.any(points < self._bounds[:,0])
                or np.any(points > self._bounds[:,1])):
            raise ValueError("Candidate coordinates must be finite and within bounds")
        values = []
        for row in points:
            # Scalar evaluation ensures identical numerical path for scalar and batch calls.
            val = float(self._problem(row.copy()))
            if not np.isfinite(val):
                raise ValueError("Benchmark returned a non-finite objective")
            self._nfe += 1
            values.append(val)
            if val < self._best:
                self._best = val
                self._best_x = row.copy()
            if self._hit_fe is None and self._best - self._optimum <= self._target_error:
                self._hit_fe = self._nfe
            if self._nfe == 1 or self._nfe % self._trace_every == 0 or not self.remaining:
                self._trace.append([self._nfe, self._best])
        return values[0] if scalar else np.asarray(values)

    def _final_trace(self):
        trace = [x.copy() for x in self._trace]
        if self._nfe and trace[-1][0] != self._nfe:
            trace.append([self._nfe, self._best])
        return trace


@dataclass
class RunResult:
    version: str
    family: str
    dimension: int
    instance_sha256: str
    archived_instance_sha256: str | None
    config: dict
    algorithm: dict
    settings: dict
    seed: int
    budget: int
    nfe: int
    best_value: float
    best_x: list[float]
    optimum: float
    error: float
    target_error: float
    hit_fe: int | None
    status: str
    trace: list
    elapsed_seconds: float
    environment: dict

    @property
    def best(self):
        return self.best_value

    def to_dict(self):
        return asdict(self)

    def save(self, path):
        Path(path).write_text(json.dumps(self.to_dict(), indent=2, allow_nan=False) + "\n", encoding="utf-8")


def environment():
    result = {"python": platform.python_version(), "platform": platform.platform()}
    for dist in ("phybora-benchmark", "numpy", "scipy", "cma"):
        try:
            result[dist] = version(dist)
        except PackageNotFoundError:
            result[dist] = None
    from ._version import __version__
    result["phybora-benchmark"] = __version__
    return result


def _json_object(value, name):
    if value is not None and not isinstance(value, dict):
        raise TypeError(f"{name} must be a dictionary")
    return json.loads(json.dumps(value or {}, allow_nan=False))


def run(problem, algorithm="de", *, budget, seed=0, settings=None,
        target_error=1e-8, trace_every=100, source=None, revision=None):
    """Run one algorithm against a fresh counted objective.

    The requested budget is any positive integer, with no package-imposed
    upper bound. Natural stopping or an oversized batch can finish early;
    neither is padded. Algorithm output is ignored; only evaluated candidates
    determine the result. Unexpected optimizer errors propagate.
    """
    seed = _int(seed, "seed")
    options = _json_object(settings, "settings")
    counter = BudgetedObjective(problem, budget, target_error, trace_every)
    spec = resolve_optimizer(algorithm, source=source, revision=revision)
    manifest = problem.manifest()
    cfg = _json_object(problem.config, "problem.config")
    bounds = counter._bounds.copy()
    start = perf_counter()
    blocked = False
    try:
        spec.optimize(counter, counter._dimension, bounds, counter.budget, seed, **options)
    except BudgetExhausted:
        blocked = True
    if counter._nfe == 0:
        raise RuntimeError("Optimizer performed no evaluations")
    status = "budget_exhausted" if not counter.remaining else (
        "batch_over_budget" if blocked else "returned_early")
    return RunResult(str(manifest["suite"]), cfg["family"], counter._dimension,
                     str(manifest["instance_sha256"]), manifest.get("archived_instance_sha256"),
                     cfg, provenance(spec), options, seed, counter.budget, counter._nfe,
                     counter._best, counter._best_x.tolist(), counter._optimum,
                     counter._best - counter._optimum, counter._target_error, counter._hit_fe,
                     status, counter._final_trace(), perf_counter() - start, environment())


def run_experiment(*, version="PHYBORA-v1.0", families, dimensions, instance_seeds,
                   algorithms, runs=1, budget, out, algorithm_seed=0,
                   instance_config=None, algorithm_settings=None, target_error=1e-8,
                   trace_every=100):
    """Serial Cartesian campaign with paired algorithm seeds and durable JSONL/CSV.

    A fresh generated instance and a fresh FE counter are used per run.
    Preserve completed rows and record failures explicitly; no automatic resume.
    The output directory must not exist. No automatic package downloads occur.
    """
    edition = registry.get(version)
    f = tuple(families)
    ds = tuple(_int(d, "dimension", 1) for d in dimensions)
    seeds = tuple(_int(s, "instance seed") for s in instance_seeds)
    specs = tuple(resolve_optimizer(a) for a in algorithms)
    repeats = _int(runs, "runs", 1)
    b = _int(budget, "budget", 1)
    aseed = _int(algorithm_seed, "algorithm_seed")
    step = _int(trace_every, "trace_every", 1)
    extra = _json_object(instance_config, "instance_config")
    settings = _json_object(algorithm_settings, "algorithm_settings")
    if not all((f, ds, seeds, specs)) or any(x not in edition.families for x in f):
        raise ValueError("Select nonempty families, dimensions, seeds and algorithms for the edition")
    if any(len(set(x)) != len(x) for x in (f, ds, seeds, tuple(s.id for s in specs))):
        raise ValueError("Duplicate campaign selections")
    if set(extra) & {"family", "dimension", "seed", "version"}:
        raise ValueError("instance_config cannot override campaign axes")
    if set(settings) - {s.id for s in specs} or any(not isinstance(v, dict) for v in settings.values()):
        raise ValueError("algorithm_settings must map selected canonical IDs to option dictionaries")
    target = float(target_error)
    if not np.isfinite(target) or target < 0:
        raise ValueError("target_error must be finite and nonnegative")
    path = Path(out)
    path.mkdir(parents=True, exist_ok=False)
    plan = dict(schema="phybora-experiment-1", version=edition.id,
                suite_kind=edition.kind, based_on=edition.based_on, families=f,
                dimensions=ds, instance_seeds=seeds, algorithms=[provenance(s) for s in specs],
                algorithm_settings=settings, instance_config=extra, runs=repeats,
                budget=b, algorithm_seed=aseed, target_error=target, trace_every=step,
                environment=environment())
    (path/"plan.json").write_text(json.dumps(plan, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    fields = ["version","family","dimension","instance_seed","algorithm","repeat","seed",
              "budget","nfe","best_value","error","hit_fe","status","instance_sha256","message"]
    summary = dict(planned=len(f)*len(ds)*len(seeds)*len(specs)*repeats,
                   completed=0, full_budget=0, early=0, failed=0)
    with (path/"runs.jsonl").open("x", encoding="utf-8") as jf, (path/"results.csv").open("x", newline="", encoding="utf-8") as cf:
        writer = csv.DictWriter(cf, fields)
        writer.writeheader()
        for family in f:
            for d in ds:
                for instance_seed in seeds:
                    for spec in specs:
                        for rep in range(repeats):
                            row = dict(version=edition.id, family=family, dimension=d, instance_seed=instance_seed,
                                       algorithm=spec.id, repeat=rep, seed=aseed+rep, budget=b)
                            try:
                                p = registry.generate(family, d, instance_seed, version=edition.id, **extra)
                                result = run(p, spec, budget=b, seed=aseed+rep, settings=settings.get(spec.id),
                                             target_error=target, trace_every=step)
                                record = {**result.to_dict(), "instance_seed":instance_seed, "repeat":rep}
                                row.update(nfe=result.nfe, best_value=result.best_value, error=result.error,
                                           hit_fe=result.hit_fe, status=result.status, instance_sha256=result.instance_sha256)
                                summary["completed"] += 1
                                summary["full_budget" if result.nfe == b else "early"] += 1
                            except Exception as exc:
                                row.update(status="failed", message=f"{type(exc).__name__}: {exc}")
                                record = dict(row)
                                summary["failed"] += 1
                            jf.write(json.dumps(record, allow_nan=False) + "\n"); jf.flush()
                            writer.writerow(row); cf.flush()
    (path/"summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
