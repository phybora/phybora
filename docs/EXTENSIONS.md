# Adding future editions and named variants

The scientific edition and the Python package release are different concepts.
PHYBORA-v1.0 is the frozen five-family generator; 1.0.0 is the stable software release target
providing access to that same edition. The registry is deliberately
open-ended: it is not a v1/v2 switch, and has no limit on the number of
registered suites. Every suite retains its own generator, configuration,
validation and provenance.

- **Numbered editions** (kind=edition): the core scientific progression,
  such as future v2.0, v3.0, or later editions.
- **Named variants** (kind=variant): independent specialist benchmark
  suites with their own release identifiers; a variant can have multiple
  successive releases without advancing the core edition.
- **Software package releases**: the Python distribution version tracks
  API, optimizer and documentation changes independently of benchmark IDs.

A suggested naming convention is `PHYBORA-vMAJOR.MINOR` for numbered
editions and `PHYBORA-<variant>-vMAJOR.MINOR` for named variants. This is
a convention, not a parser restriction or a reservation of any names.
Future variants can derive from any existing edition/variant or stand
independently. No speculative suite or empty benchmark is registered today.

The package reserves `phybora/editions/` and `phybora/variants/` as
namespaces for future official engines. The frozen v1 implementation
remains in its original modules. An independent engine can also live in
a separate reviewed package or repository and be explicitly registered.

```python
import phybora
print(phybora.list_suites())  # all available suites
print(phybora.list_versions(kind="edition"))
print(phybora.list_variants())
print(phybora.describe("PHYBORA-v1.0"))
p = phybora.generate("elastic_network", dimension=10, seed=42,
                     version="PHYBORA-v1.0")
```

Only the v1 engine is registered as official today. The private research
version is not distributed in this package. An unavailable version raises
an explicit error rather than silently substituting v1.

## Extension contract

Register an `Edition` (the descriptor for either kind of suite) with an ID,
factory, description, family IDs, optional aliases, a kind ("edition" or
"variant") and optional `based_on` lineage. The parent is a *registered*
suite ID or alias and is stored as the canonical ID. A new suite can have
no parent; lineage is informational and does not import, inherit or change
another engine. Existing IDs and aliases cannot be reused. Register the
parent first for linked variants; this prevents dangling lineage and cycles. Its factory accepts `family, dimension, seed, **config`
and returns an independently versioned callable continuous minimization
problem. The runner requires:

- `dimension` and finite (D,2) `bounds` (not necessarily [-1,1]).
- A deterministic scalar objective and known finite `optimum`.
- A JSON-compatible `config` containing at least `family`.
- `manifest()` with exact edition ID in `suite`, a stable
  `instance_sha256`, and an optional `archived_instance_sha256`.

For example, when your new engine is implemented and verified:

```python
from phybora import Edition, register_suite
from my_research_engine import generate as engine_factory

register_suite(Edition(
    id="my-experimental-variant-v1",
    factory=engine_factory,
    description="Independent experimental extension",
    families=("family_a", "family_b"),
    aliases=("my-variant",),
    kind="variant",
    based_on="PHYBORA-v1.0",  # optional; omit for an independent variant
))
```

This illustrates the interface; it does not ship an invented new benchmark.
Use `kind="edition"` (the default) for a numbered edition. The earlier
`register_version` and `list_versions` names remain supported.
`list_versions()` lists both kinds for backwards compatibility; the
explicit `list_suites()` alias does the same. The catalog can be filtered
through the Python API, `phybora list --kind variant`, or the optional
REST discovery endpoint `GET /versions?kind=variant`. Experiments record
the canonical suite identifier, kind and lineage in their campaign plan.
The caller controls local and experimental registrations. They cannot
overwrite existing IDs or aliases and are marked unofficial. The CLI sees
official compiled-in editions out of the box; runtime registrations exist
within the process that made them. The original `phybora.api.generate` and
`phybora.api.load` retain their v1 behavior. The top-level
`phybora.generate(..., version=...)` and campaign runner are version-aware.

For an official future release the maintainer adds a verified implementation
in the appropriate extension namespace (or compatible independent module)
and an entry in `phybora/registry.py`, updates version-specific documentation and
package metadata, verifies generator/manifests, archives source and tests,
and releases it as a new tagged candidate. Preserve historical tags, IDs,
seeds and outputs. Add version-specific configuration replay/API routes
as appropriate; the current top-level `load(path)` and REST evaluation routes
are explicitly the existing v1 format. The REST `GET /versions` lists
official suites only. A new variant can use the current evaluator and runner
if it satisfies the continuous single-objective minimization contract.
Variants with different problem types (e.g., discrete or multiobjective)
will require a validated corresponding evaluation/runner interface; the
namespace does not claim their algorithms or mathematics already exist. A new registration is not proof of scientific
validity or permission to use the PHYBORA official project identity.

No fixed optimizer list, benchmark budget, population size, dimension
schedule, repetition count, or research execution time is imposed on new
editions by the experiment runner. Individual mathematical engines may
have intrinsic constraints; optimizer algorithms may have their own
minimum initialization requirements. Preserve those as explicit,
version-specific and algorithm-specific checks.
