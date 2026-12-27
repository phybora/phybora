# Release status: 1.0.0 stable release target

The v1 benchmark generator retains the frozen RC3 numerical engine with
an additive Python API, optional REST adapter and GPL-3.0-only software
licence. Original manifests, seed domains, parameters, archived results
and historical instance fingerprints are unchanged. RC6 adds a version registry, counted reference optimizers, external
optimizer adapters and a serial experiment runner to the previous
licensing/governance candidate. RC7 extends the registry with independently
versioned named variants, optional canonical lineage, catalog filtering
and distinct future implementation namespaces. Neither candidate is a
new scientific benchmark edition; no speculative variant is shipped.

The software is ready for use subject to the distribution documentation.
The public v1 repository is https://github.com/phybora/phybora.
The tag [v1.0.0rc7](https://github.com/phybora/phybora/tree/v1.0.0rc7)
was successfully [published to PyPI](https://pypi.org/project/phybora-benchmark/1.0.0rc7/)
on 2026-12-27. [Publishing workflow](https://github.com/phybora/phybora/actions/runs/52083991011).
The source validation passed 63 tests and all 3,100 raw historical
fingerprints on its recorded CI runner. Installed-package checks and the
cross-platform workflow are described in [installation tests](INSTALLATION_TESTS.md).
The public RC7 installed-package matrix passed on Windows and Linux under
Python 3.10 and 3.12. Both macOS jobs were cancelled before test execution;
no macOS pass or compatibility failure was established. Version 1.0.0
preserves the scientific engine and changes only the software version,
release documentation and verification/publication tooling. Its tag-triggered
publication is gated on all six installed-wheel jobs, including macOS.
A successful workflow is required to claim stable PyPI publication.
Production REST hosting is not claimed. Full archival reproducibility still requires
the original raw experimental merged CSVs to be deposited or clearly linked,
and final software archival metadata to be completed. The preprint citation
is recorded in CITATION.cff and CITATION.md; no software DOI is claimed.

The original and updated tests, package installation and 3,100-instance
portable fingerprint replay are verified; the unmodified strict replay depends on the floating-point environment. See [portable archive replay](PORTABLE_ARCHIVE_REPLAY.md). The full optimizer campaign was not rerun;
exact optimizer output equivalence across Python/numerical library
versions is not guaranteed. The unpublished v2 research branch remains
outside this release.
