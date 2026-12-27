"""Example of an adapter that could live in an independently maintained repository.

Use `phybora run ... --algorithm external_optimizer:optimize` after installing
the reviewed module on your Python import path. This example is original and
does not download or copy an upstream implementation.
"""
import numpy as np


def optimize(objective, dimension, bounds, budget, seed, batch_size=16):
    rng = np.random.default_rng(seed)
    if not isinstance(batch_size, int) or batch_size < 1:
        raise ValueError("batch_size must be a positive integer")
    lo, hi = np.asarray(bounds).T
    while objective.remaining:
        n = min(batch_size, objective.remaining)
        objective(rng.uniform(lo, hi, (n, dimension)))
