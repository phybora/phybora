# Release verification and scientific provenance

The public interface and newly created experimental plans identify the generator
as PHYBORA. Frozen Native v2.3 suite labels, historical seed domains and their
checksums are preserved in the archive-compatibility layer and old plan files;
`archived_manifest()` is used whenever verifying prior experimental evidence.
`manifest()` instead returns a PHYBORA-branded, independently hashed record.

## Tests

```bash
python -m pytest -q
python tests/check_portable_archive.py  # required cross-platform archive verification
python tests/check_full_archive.py      # strict byte-exact replay; environment-dependent
python tests/verify_release_checksums.py
python tests/smoke_stage_d_synthetic.py
```

The direct archive checker also works from a clean source checkout without installation.
The extended invariants check matched source/representation composition,
active transformation and transport Jacobian determinants, reconstruction of
30 archived source scales, parameter rejection and analytic stationary-point
counts. The portable fingerprint test verifies all 3,100 archived manifests, with a hash-certified historical minimizer and independent numerical checks. The raw exact replay count is reported separately; see [portable replay](PORTABLE_ARCHIVE_REPLAY.md).
The RC6 and RC7 platform tests cover the version registry, external module and
entry-point adapters, arbitrarily large chosen budgets, atomic batches,
seven optimizer choices, deterministic replay and campaign output. RC7
also tests arbitrary numbered editions, sibling and multi-release named
variants, optional lineage, invalid registrations, the common campaign
runner and CLI/REST catalog filters.
None of these reproductions reruns the historical 131-million-evaluation
optimizer study. Tests requiring CMA-ES must run with the optional `cma`
package installed.

## Release checks and remaining research archives

The v1 software licence has been selected (GPL-3.0-only). The historical
RC3 checksum manifest remains in the immutable tag and a provenance copy;
the current release manifest checks the 1.0.0 distribution files. Full
reaggregation still requires data availability metadata. The original merged optimization and information result
CSVs are separate from this source archive. A public deposit or verified links
are necessary for full independent reaggregation. See DATA_AVAILABILITY.md.

The stable publication workflow builds the wheel once and runs the installed-wheel
smoke test on Windows, Linux and macOS with Python 3.10 and 3.12 before
PyPI publication. The GitHub release is created only after successful PyPI
publication. This verifies software portability, not archived raw-data availability.
