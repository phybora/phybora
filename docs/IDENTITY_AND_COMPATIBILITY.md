# PHYBORA identity and frozen experiment compatibility

The software, Python import, command line, new plan metadata and public
instance manifests use **PHYBORA**. The repository can be installed with
`pip install -e .`, imported as `phybora`, and run with `python -m phybora`.

Two fingerprints intentionally coexist:

- `problem.manifest()` returns a PHYBORA-branded manifest and SHA-256 computed
  over its public fields. It includes `archived_instance_sha256` for provenance.
- `problem.archived_manifest()` returns the exact historical representation
  and SHA-256 necessary for frozen study reproduction. It is not a new
  scientific objective or a different problem instance.

Frozen seed-domain constants are centralized in the private
`phybora._archive_compatibility` module and must not be renamed. The four
archived plans have their original suite identifiers and checksums. New plans
use `PHYBORA-v1.0`. The source matrix, archived identities and old directory
names are historical evidence, not the name of the public release.

Do not attempt to regenerate frozen hashes by changing the legacy seed-domain
strings: doing so would create different instances. All numerical source and
representation code, optimizers, experimental budgets, and original results
are otherwise unchanged.
