"""Minimal standalone instance generation (no experiment infrastructure needed)."""
import numpy as np
from phybora import make_placed_instance

problem = make_placed_instance(
    family="disordered_field", dimension=2, instance_seed=1001,
    placement_seed=1409, geometry_seed=1, pattern="local", strength=1.4,
    controls={"stiffness_scale":1.0, "disorder_strength_scale":1.0, "defect_fraction":1.0},
    source_mode="spread")
print("Optimum value:", problem.optimum)
print("Known minimizer:", problem.minimizer)
print("Evaluation at optimum:", problem(problem.minimizer))
print("Objective at origin:", problem(np.zeros(problem.dimension)))
print("Generator:", problem.manifest()["generator"])
print("PHYBORA instance fingerprint:", problem.manifest()["instance_sha256"])
print("Archived experiment fingerprint:", problem.manifest()["archived_instance_sha256"])
