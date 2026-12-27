"""PHYBORA: physics-derived benchmark generation for continuous optimization.

Core source and transformation definitions reproduce the archived Native v2.3
mathematics, seeds and instance manifests.
"""
from .sources import FAMILIES, NativeEnergy, make_native_energy
from .controls import make_controlled_energy
from .placed import PlacedInstance, make_placed_instance
from .flows import PairTwist, TwistFlow
from .transport import deterministic_target, transport_between, make_placed_representation
from .identity import PROJECT_NAME, PROJECT_SUITE, PROJECT_EXPANSION

FAMILY_LABELS = {
    "elastic_network": "Elastic network",
    "morse_multiwell": "Sextic multiwell",
    "pinned_lattice": "Pinned lattice",
    "disordered_field": "Disordered field",
    "landau_transition": "Landau transition",
}

__all__ = ["PROJECT_NAME", "PROJECT_SUITE", "PROJECT_EXPANSION", "FAMILIES", "FAMILY_LABELS", "NativeEnergy", "make_native_energy",
           "make_controlled_energy", "PlacedInstance", "make_placed_instance",
           "PairTwist", "TwistFlow", "deterministic_target",
           "transport_between", "make_placed_representation"]

# Version-aware facade for new experiments; old generator/API remain unchanged.
from ._version import __version__
from .registry import (Edition, Registry, list_versions, list_suites, list_variants,
                       describe, register_version, register_suite, generate)
from .api import load
from .optimizers import Optimizer, list_algorithms, register_optimizer
from .runner import BudgetExhausted, BudgetedObjective, RunResult, run, run_experiment

__all__ += ["__version__", "Edition", "Registry", "list_versions", "list_suites", "list_variants", "describe",
            "register_version", "register_suite", "generate", "load", "Optimizer", "list_algorithms",
            "register_optimizer", "BudgetExhausted", "BudgetedObjective", "RunResult",
            "run", "run_experiment"]
