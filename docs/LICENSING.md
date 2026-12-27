# Common PHYBORA software licensing policy

PHYBORA v1 follows GNBG's GPL-3.0-only software licensing approach:
researchers can run, study, modify and redistribute the software according
to the terms of the GNU GPL version 3. The unmodified licence text is in
LICENSE. No academic-only or non-commercial condition is added.

## Scope

| Component | Licence or release status |
|---|---|
| Original PHYBORA v1 generator, evaluator and supporting software | GPL-3.0-only |
| Python facade, CLI, REST adapter, examples, tests, build and analysis scripts | GPL-3.0-only |
| Project-controlled technical documentation | GPL-3.0-only |
| External dependencies and third-party material | Respective upstream licences and terms; not relicensed |
| Research papers, figures, original experiment data and archival evidence | Their respective rights and documented permissions; not automatically covered by the software licence |
| Unpublished v2 research branch | Separate private archive; subsequent licensing decision required before release |

The maintainer's 27 December 2026 confirmation records their stated
authority over the original independently developed code and decision to
use GPL-3.0-only. This is not an independent determination of legal rights.
Preserve original attribution and disclose any third-party rights as
contributions are incorporated.

Running the benchmark does not in itself require researchers to release
their independent optimization algorithms or license numerical results
under GPLv3. Distribution of a covered derivative or combined work must
comply with the licence; the application of the licence in a particular
integration depends on the relationship between the software components.
GPLv3 does not impose an academic-only restriction. Consult the full
licence for the applicable obligations, including corresponding source
when distributing covered object code.

## Official governance and optional alternative licensing

The maintainer controls the official repository and releases. Independent
GPLv3-compliant forks and commercial uses do not require maintainer approval.
See [GOVERNANCE.md](../GOVERNANCE.md), [project identity](PROJECT_IDENTITY.md),
and [alternative licensing](COMMERCIAL_LICENSING.md). Separate proprietary
licensing requires an explicit written agreement from the relevant rights
holders; no such grant is implied here.

## Release discipline

Future official code contributions follow this common licence, subject to
authority and compatibility checks. Historical benchmark identities and
original source archives are immutable; additive development proceeds in
versioned releases. Retain copyright notices and provenance records.
Provide matching corresponding source with distributed wheels as required
by GPLv3.

Use the official citation and record instance fingerprints in evaluations.
See CITATION.md and CONTRIBUTING.md. These are scientific reproducibility
and project-maintenance practices, not additional restrictions on using
the software.

Standard licence: https://www.gnu.org/licenses/gpl-3.0.html
