"""Researcher-facing API for the frozen v1.0 engine.

This module adds convenience methods only. Objective evaluation and both
instance identities are delegated to the original placed-instance generator.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import json
from numbers import Integral
from pathlib import Path
from typing import Any

import numpy as np
from . import FAMILIES, FAMILY_LABELS, make_placed_instance
from .placed import PlacedInstance

SCHEMA = "phybora-v1-api-config-1"
__all__ = ["generate", "load", "families", "Problem"]


def families() -> dict[str, str]:
    """Return canonical family IDs and human-readable names."""
    return dict(FAMILY_LABELS)


def _integer(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise TypeError(f"{name} must be an integer")
    return int(value)


@dataclass(frozen=True)
class Problem:
    """A callable, deterministic continuous minimization problem.

    Bounds follow the SciPy convention: one (lower, upper) pair per variable.
    The minimizer is one known solution, not a uniqueness assertion.
    """

    _instance: PlacedInstance
    _config: dict

    @property
    def dimension(self) -> int:
        return self._instance.dimension

    @property
    def family(self) -> str:
        return self._config["family"]

    @property
    def bounds(self) -> list[tuple[float, float]]:
        return [(-1.0, 1.0)] * self.dimension

    @property
    def optimum(self) -> float:
        return self._instance.optimum

    @property
    def minimizer(self) -> np.ndarray:
        return self._instance.minimizer.copy()

    @property
    def global_optimum(self) -> np.ndarray:
        """One known minimizer, matching the v2 research API convention."""
        return self.minimizer

    @property
    def config(self) -> dict:
        """Return an independent copy of the generation parameters."""
        return deepcopy(self._config)

    def evaluate(self, points):
        """Evaluate a D-vector or an N-by-D batch without clipping."""
        return self._instance(points)

    __call__ = evaluate

    def sample(self, n_samples: int = 1000, seed: int = 0):
        """Uniformly sample the feasible box; return (X, f(X))."""
        n = _integer(n_samples, "n_samples")
        if n < 1:
            raise ValueError("n_samples must be positive")
        rng = np.random.default_rng(_integer(seed, "seed"))
        x = rng.uniform(-1.0, 1.0, size=(n, self.dimension))
        return x, self.evaluate(x)

    def manifest(self) -> dict:
        """The original public, PHYBORA-branded instance manifest."""
        return self._instance.manifest()

    def archived_manifest(self) -> dict:
        """Original fingerprint for matching historical experiment records."""
        return self._instance.archived_manifest()

    def save(self, path: str | Path) -> None:
        """Save a versioned generation configuration and its two fingerprints."""
        record = {"schema": SCHEMA, "config": self.config, "manifest": self.manifest()}
        Path(path).write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def generate(
    family: str,
    dimension: int = 10,
    seed: int = 0,
    *,
    placement_seed: int | None = None,
    geometry_seed: int = 0,
    pattern: str = "identity",
    strength: float = 1.0,
    mode: str = "free",
    regime: str = "mixed",
    controls: dict | None = None,
    source_mode: str = "spread",
) -> Problem:
    """Construct a v1 instance with exactly the frozen numerical engine.

    'seed' is the original instance_seed. If placement_seed is omitted, it
    defaults to seed; the engine uses separate historical seed domains.
    Specify all three seeds to reproduce an existing experiment plan.
    """
    if family not in FAMILIES:
        raise ValueError(f"Unknown family {family!r}; expected one of {FAMILIES}")
    d = _integer(dimension, "dimension")
    if d < 2:
        raise ValueError("dimension must be at least 2")
    s = _integer(seed, "seed")
    ps = s if placement_seed is None else _integer(placement_seed, "placement_seed")
    gs = _integer(geometry_seed, "geometry_seed")
    if controls is not None and not isinstance(controls, dict):
        raise TypeError("controls must be a dictionary")
    normalized_controls = json.loads(json.dumps(controls or {}, allow_nan=False))
    strength = float(strength)
    if not np.isfinite(strength):
        raise ValueError("strength must be finite")
    config = dict(family=family, dimension=d, seed=s, placement_seed=ps,
                  geometry_seed=gs, pattern=pattern, strength=strength, mode=mode,
                  regime=regime, controls=normalized_controls, source_mode=source_mode)
    instance = make_placed_instance(
        family, d, s, ps, gs, pattern, strength,
        mode=mode, regime=regime, controls=deepcopy(normalized_controls), source_mode=source_mode
    )
    return Problem(instance, config)


def load(path: str | Path) -> Problem:
    """Regenerate a saved v1 configuration; refuse inconsistent fingerprints.

    This uses deterministic seed replay, not arbitrary manifest deserialization.
    A mismatch across numerical environments is reported rather than ignored.
    """
    record = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("schema") != SCHEMA:
        raise ValueError("Unknown PHYBORA v1 configuration schema")
    if set(record) != {"schema", "config", "manifest"}:
        raise ValueError("Invalid configuration record")
    problem = generate(**record["config"])
    if problem.manifest() != record["manifest"]:
        raise ValueError("PHYBORA manifest mismatch: configuration or environment changed")
    return problem
