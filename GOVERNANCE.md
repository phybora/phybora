# PHYBORA project governance

PHYBORA (PHYsics-derived Benchmark for Optimization Regime Analysis) is an
independent scientific benchmarking project founded and maintained by
Rohit Salgotra. The original PHYBORA software is copyright © 2026 Rohit
Salgotra, as confirmed by its founder. Contributor rights and existing
third-party notices are respected.

## Project stewardship

The founder is the current official release authority and maintainer of
PHYBORA. The maintainer:

- approves and reviews changes to the official source repository;
- decides which mathematical extensions become official benchmark editions;
- oversees published specifications, reference instances, API compatibility,
  version identifiers, release tags and scientific citation;
- preserves the frozen identity, parameters, seed domains and original
  experimental provenance of previously released benchmark editions;
- may appoint additional maintainers and reviewers.

A pull request, fork, third-party publication or independently distributed
extension does not become an official PHYBORA release by itself. Acceptance
into the official project requires maintainer review and approval.

## Official releases and independent use

Official releases have a version, an immutable source reference, documented
scientific scope, qualification tests and reproducible configuration or
instance fingerprints. Historical release tags are not rewritten to change
their mathematical behavior. Versioned additions must distinguish new
objective semantics from packaging, API or documentation changes.

Scientific users can generate custom problem instances, evaluate algorithms,
study and modify the software and share GPLv3-compliant forks independently.
No maintainer permission is required to exercise the rights granted by
GPL-3.0-only. Official-release approval concerns inclusion in the maintained
project and claims of official status, not those independently licensed
rights.

## Proposing an official extension

Contributions should include the mathematical construction, implementation,
domain and optimum guarantees, applicable limitations, independent numerical
checks, deterministic seeds, provenance and a clear distinction between
development evidence and confirmatory experiments. The maintainer reviews
the scientific validity, compatibility, provenance and licensing of
proposed changes before accepting an official addition.

See [CONTRIBUTING.md](CONTRIBUTING.md),
[project identity](docs/PROJECT_IDENTITY.md), and
[alternative licensing](docs/COMMERCIAL_LICENSING.md).
