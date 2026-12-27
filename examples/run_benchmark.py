"""A small two-optimizer experiment; choose your own FE budget in real studies."""
from pathlib import Path
import phybora

if __name__ == "__main__":
    p = phybora.generate("disordered_field", dimension=10, seed=42,
                         version="PHYBORA-v1.0", pattern="overlap")
    result = phybora.run(p, "de", budget=1000, seed=7)
    print(result.nfe, result.best_value, result.error, result.status)
    print(phybora.run_experiment(
        version="PHYBORA-v1.0", families=["elastic_network", "pinned_lattice"],
        dimensions=[5, 10], instance_seeds=[42], algorithms=["de", "pso"],
        runs=2, budget=300, out=Path("results") / "example_campaign"))
