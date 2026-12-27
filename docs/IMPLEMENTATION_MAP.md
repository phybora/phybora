# Manuscript-to-implementation correspondence

## Core mathematical objective

The public entry point `phybora.make_placed_instance` constructs:

\[ F_{\Phi}(x) = V(T^{-1}(\Phi(x))), \quad x\in[-1,1]^D. \]

Here `V` is a native nonnegative energy in `phybora/sources.py`, the smooth minimizer placement `T` is produced by `phybora/transport.py`, and the equivalent representation `\Phi` by `phybora/flows.py` and `transport.make_placed_representation`. The assembled `PlacedInstance` is implemented in `phybora/placed.py`. The objective value at a known optimum is zero; its known minimizer is `Phi^{-1}(target)`.

The five source families are:

| Paper name | Frozen code identifier | Energy construction |
|---|---|---|
| Elastic network | `elastic_network` | Positive quadratic and quartic anchoring with positive edge-coupling energies |
| Sextic multiwell | `morse_multiwell` | Separable sextic energy with specified interior stationary points |
| Pinned lattice | `pinned_lattice` | Positive quadratic anchoring, sinusoidal pinning and periodic edge couplings |
| Disordered field | `disordered_field` | Positive anchor plus nonnegative squared localized defect profiles |
| Landau transition | `landau_transition` | Separable quartic Landau energies in single, mixed and split regimes |

Nonnegative coefficients, Morse stationary-point bounds, admissible source centers and Landau interior-well conditions are enforced by the generating construction and control validation. The exact critical-point count is characterized analytically for selected families and regimes, not generically for every landscape.

## Theoretical properties

- `PairTwist` and `PlateauTwist` are compactly supported two-coordinate radial rotations; their inverses reverse the rotation angle, and each step has Jacobian determinant one.
- The compositions preserve the coordinate box and Lebesgue volume. They preserve critical values and stationary-point types within each source under smooth invertibility assumptions.
- Ideal uniform independent random-search fitness values have the same distribution under equivalent representations; identical numerical trajectories for common-seed random-search runs are **not** implied.
- `problem.manifest()` reports the PHYBORA suite identity and a SHA-256 of its public fields. The separate `problem.archived_manifest()` reproduces the 3,100 historical experimental hashes exactly. Both identify the same numerical objective. Immutable provenance constants are isolated in `phybora/_archive_compatibility.py`.

## Experiment protocol

`phybora/fullscale_solvers.py` implements objective-only reference Random Search, ES, SciPy DE and CMA-ES; `scripts/fullscale_jobs.py` implements frozen task planning, qualification, data merging, information metrics and optimization records. Under the full plans the evaluation budget is `200*D`; the success target is `0.01*source_scale`, and the reported normalized gap is `max(best,0)/source_scale`, not a target-subtracted quantity. Eight optimizer repetitions are performed per representation and method.

`phybora/fullscale_info.py` implements the finite-budget diagnostic learners (kNN and quadratic ridge) with training budgets 32, 128 and 512. The outcomes are auxiliary diagnostics and are not a prerequisite for benchmark validity.

## Numerical evidence

The frozen design matrix has 300 physical sources and 3,100 source-representation configurations. The archived 3,100 numeric qualification records are included. The completed full experiments contain 99,200 optimizer records and 11,160 information entries, but those raw merged CSVs are not distributed here. The included aggregate analysis datasets reproduce published descriptive figures; separate scripts can reanalyze raw CSVs when archived. The code release itself does not assert full independent reconstruction from missing raw results.
