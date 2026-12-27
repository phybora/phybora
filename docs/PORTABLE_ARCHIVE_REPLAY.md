# Strict and portable archive replay

The archived qualification table contains 3,100 SHA-256 fingerprints of
serialized historical instance manifests. The full-archive checker
(`python tests/check_full_archive.py`) remains unchanged and requires exact
regeneration of every byte. Its outcome is sensitive to the floating-point
math-library implementation, even with identical NumPy and SciPy versions.

The December 2026 Linux validation reproduced 3,075 fingerprints exactly.
For the other 25, the only differing field was `one_known_minimizer`.
The largest absolute coordinate difference was 1.6653345369377348e-16.
The original vectors were recovered using nearby representable floating-point
values and verified against the original archived SHA-256 fingerprints. The
new `provenance/ARCHIVED_MINIMIZERS.json` stores the 3,100 vectors keyed by
those unchanged fingerprints. It is a hash-certified reconstruction, not a
new set of experimental measurements.

The portable verification command is:

```bash
python tests/check_portable_archive.py
```

For each frozen plan entry, it regenerates the complete manifest, checks the
new minimizer against the hash-certified historical vector (absolute error
at most 1e-12), and checks that both coordinate vectors evaluate to the known
optimum (absolute residual at most 1e-11). It substitutes *only* the historical
minimizer in a copy of the regenerated manifest and verifies that the
complete resulting canonical serialization hashes to the original SHA-256.
Any change to another manifest field, invalid minimizer, missing record,
duplicate record, or mismatched hash fails validation. The original archived
hashes, source parameters, geometry specifications, engine, plan, and
qualification results are not modified.

The GitHub validation and PyPI build workflows require all 3,100 portable
checks to pass. They report the raw exact-match count separately, not as an
unqualified 3,100-instance exact numerical replay. Use the unchanged strict
checker for environments intended to provide byte-exact reconstruction.
The generator's existing manifest APIs still hash the actual generated
payload; their raw fingerprint can differ across math libraries. These
checks neither rerun nor certify byte-exact optimizer trajectories.
