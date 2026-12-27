# Release status: 1.0.0rc7 release candidate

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
No public GitHub push, official version publication, hosted REST deployment,
or PyPI publication is claimed. Full archival reproducibility still requires
the original raw experimental merged CSVs to be deposited or clearly linked,
and final software archival metadata to be completed. The preprint citation
is recorded in CITATION.cff and CITATION.md; no software DOI is claimed.

The original and updated tests, package installation and 3,100-instance
portable fingerprint replay are verified; the unmodified strict replay depends on the floating-point environment. See [portable archive replay](PORTABLE_ARCHIVE_REPLAY.md). The full optimizer campaign was not rerun;
exact optimizer output equivalence across Python/numerical library
versions is not guaranteed. The unpublished v2 research branch remains
outside this release.
