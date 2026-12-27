# PHYBORA

**PHYsics-derived Benchmark for Optimization Regime Analysis**  
Official website: [phybora.github.io](https://phybora.github.io/).
Associated preprint: [PHYBORA: A Physics-Derived Benchmark Generator for Optimization Regime Analysis](https://arxiv.org/abs/2612.08162).

PHYBORA generates continuous optimization objectives from five stylized physical-energy constructions: elastic networks, sextic multiwell energies, pinned lattices, disordered fields, and Landau-type transitions. Native sources have a known global value of zero. Smooth, box-preserving, volume-preserving coordinate maps allow comparisons between equivalent representations of the same source landscape.

## Installation

Python 3.10 or later. The stable software release target is 1.0.0,
providing the same frozen PHYBORA-v1.0 scientific edition as the first
[published release candidate](https://pypi.org/project/phybora-benchmark/1.0.0rc7/).
The stable installation commands below apply once the gated
[publication workflow](https://github.com/phybora/phybora/actions/workflows/publish.yml)
succeeds. Until then, install 1.0.0rc7 explicitly.

```bash
python -m pip install phybora-benchmark==1.0.0
python -m phybora list
```

For CMA-ES, install the optional optimizer extra:

```bash
python -m pip install "phybora-benchmark[optimizers]==1.0.0"
```

For development from a cloned source checkout, use
`python -m pip install -e ".[full]"` in a virtual environment.
The `analysis` extra supplies Pandas and Matplotlib; the separate `rest`
extra supplies the local HTTP service. See the [installed-package
verification guide](docs/INSTALLATION_TESTS.md).

## Researcher API

See the [website API guide](https://phybora.github.io/api.html), [Python API guide](docs/PYTHON_API.md) and [optional REST API](docs/REST_API.md). The original generator remains available through the interface below.

## Algorithm benchmarking, editions and variants

The unified Python interface follows the GNBG-style version/optimizer
registry. The current official edition is PHYBORA-v1.0. Independent future
numbered editions and named specialist variants (including later releases
of each variant) can be registered without changing the frozen v1 engine.
The suite registry is open-ended; no unfinished suite is listed as available.

```python
import phybora
print(phybora.list_suites())
print(phybora.list_variants())
print(phybora.list_algorithms())
p = phybora.generate("elastic_network", dimension=20, seed=42, version="PHYBORA-v1.0")
r = phybora.run(p, "de", budget=100000, seed=7)
print(r.nfe, r.error)
```

```bash
phybora algorithms
phybora run PHYBORA-v1.0 --algorithm de pso ga --family elastic_network --dimensions 10 20 --runs 5 --budget 100000 --out results/demo
```

Seven optimizer choices (Random, ES, DE, PSO, GA, SciPy DE and optional
CMA-ES), explicitly installed third-party algorithms and local plugins are
supported. **Researchers choose any positive FE budget; there is no
PHYBORA-imposed maximum.** These are new reference benchmarking options,
not replacements for the frozen historical experiment protocol.
See [optimizer and experiment guide](docs/OPTIMIZERS.md) and
[future editions](docs/EXTENSIONS.md).

## Quick start

```bash
python examples/quickstart.py
python -m phybora --family pinned_lattice --dimension 2 --pattern local --strength 1.4
```

```python
from phybora import make_placed_instance
problem = make_placed_instance(
    "elastic_network", dimension=5, instance_seed=1003,
    placement_seed=2003, geometry_seed=18, pattern="local",
    strength=1.4, source_mode="spread")
print(problem.optimum, problem(problem.minimizer))
print(problem.manifest()["generator"], problem.manifest()["suite"])
```

A generated **instance** is a specific source, placement and representation. The public
`problem.manifest()` identifies the benchmark as `PHYBORA-v1.0` and provides a public SHA-256.
For replay of the frozen qualification and optimization plans,
`problem.archived_manifest()` uses the original experiment-specific manifest format; exact raw hashes depend on the numerical environment.
The two fingerprints are linked in the public manifest; they are not interchangeable. The five family identifiers are in `phybora.FAMILIES`. The historical programmatic key `morse_multiwell` denotes the paper's *sextic multiwell* family; it is not the exponential molecular Morse potential.

## Benchmark design

- `elastic_network`: positive anchor, quartic and edge-coupling energies.
- `morse_multiwell`: a separable sextic polynomial with analytically characterized interior stationary points under admissible parameters.
- `pinned_lattice`: positive anchoring plus periodic pinning and coupling.
- `disordered_field`: nonnegative localized defect penalties.
- `landau_transition`: controlled single/mixed/split potential wells.

Valid nonnegative energies are composed with a source-minimizer transport and an optional representation flow. The transformations preserve the feasible box and volume and have explicit inverses. They preserve the fixed source's critical-point topology and the uniform-sampling fitness distribution, subject to the construction's admissibility assumptions. Optimization difficulty is **algorithm-, target-, budget- and configuration-dependent**.

## Testing

```bash
python -m pytest -q
python tests/check_portable_archive.py
python tests/verify_release_checksums.py
# Strict byte-exact replay (numerical-environment dependent):
python tests/check_full_archive.py
```

The test suite checks representative source construction, known minimizers, inverse mappings, objective composition, frozen plan hashes and archived instance fingerprints. The portable archive check verifies all 3,100 frozen instance fingerprints, allowing only independently verified minimizer roundoff. See [strict and portable replay](docs/PORTABLE_ARCHIVE_REPLAY.md). Source/plan metadata and existing results are never overwritten by the tests.

## Reproducing the manuscript

The exact 300-source design matrix and immutable original study plans are included. Use `scripts/fullscale_jobs.py` for qualification, information measurements and objective-only optimization trials. The experiment panel comprises Random Search, ES, SciPy DE and `cma` CMA-ES with eight repetitions per source/representation and budget `200D`. The frozen plan IDs and instance-manifest IDs are intentionally retained for provenance.

**Start with:** [`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md) and
[`docs/IDENTITY_AND_COMPATIBILITY.md`](docs/IDENTITY_AND_COMPATIBILITY.md). Figures can be regenerated from the included aggregate tables and source specifications using the scripts in `plots/`; see [`docs/FIGURES.md`](docs/FIGURES.md).

The package includes qualification and aggregated analysis tables; **the 99,200 original optimizer records are not bundled**. To reaggregate the paper from raw outcomes, the three original merged-run CSV datasets must be supplied. See [`docs/DATA_AVAILABILITY.md`](docs/DATA_AVAILABILITY.md) and [`docs/RELEASE_VERIFICATION.md`](docs/RELEASE_VERIFICATION.md). The preprint DOI is documented in CITATION.md. No software archive DOI or unconfirmed source repository URL is asserted.

## Citation, licensing and scope

For scientific use, please cite the PHYBORA preprint; see [`CITATION.md`](CITATION.md). The v1 software is licensed under [GNU GPL version 3 only](LICENSE) (GPL-3.0-only), following the GNBG project approach. Copyright © 2026 Rohit Salgotra. See [copyright and scope](COPYRIGHT.md) and [licensing policy](docs/LICENSING.md). The mathematical implementation and original experiments are frozen. The alternative 3D figures do not replace the archived manuscript's reference results.

## Independent project stewardship

Founder and official release maintainer: Rohit Salgotra. See the [project governance](GOVERNANCE.md), [identity and naming policy](docs/PROJECT_IDENTITY.md), [alternative licensing policy](docs/COMMERCIAL_LICENSING.md), and [contribution guide](CONTRIBUTING.md). GPLv3-compliant use, including commercial use and independent redistribution, remains permitted without separate approval. Proprietary licensing outside GPLv3 requires a separate agreement from the relevant rights holders.
