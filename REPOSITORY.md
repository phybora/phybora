# Repository candidate and provenance

Prepared on 2026-12-27 from the existing PHYBORA project artifacts. The two
scientific versions must not be mixed.

| Ref | Meaning |
|---|---|
| main | v1.0.0: frozen RC3 engine plus Python API, REST adapter, GPL-3.0-only licence, governance, edition/variant and optimizer registries, experiment runner, tests and CI |
| v1.0.0rc3 | Exact extracted v1.0.0rc3 release candidate |
| v1.0.0rc4 | Earlier local GPLv3 packaging candidate |
| v1.0.0rc5 | Governance and licensing release candidate |
| v1.0.0rc6 | Extensible benchmarking platform release candidate |
| v1.0.0rc7 | Public PyPI release candidate; open-ended edition and variant registry with lineage |
| v1.0.0 | Stable release target, gated on installed-wheel tests across Windows, Linux and macOS |
| research/v2 | Separate frozen ARES research checkout (not public) |
| v2.0.0-dev2-frozen-ares | Exact extracted frozen research package |

The original RC3 release is byte-identical in its historical tag. The main
branch updates package metadata, release documentation and licence information;
it does not change the frozen numerical implementation, data, instance plans
or fingerprint semantics. The optional API wraps the existing
`make_placed_instance` function. RC6 introduced the additive benchmark platform. RC7 adds named variant
metadata, lineage, extension namespaces and catalog filtering. No historical solver
code has been changed. The public RC7 tag was pushed and published to PyPI
on 2026-12-27. Earlier candidate tags and the private research freeze are
local archival references, not necessarily public Git refs.

The two immutable sources remain unchanged in the author's saved files:

- PHYBORA_Public_Code_Release_v1_0_RC3.zip
  SHA-256: 913dd73de0ef4ba0326f78ab6104f238983754bbefff27fd027d1416d59413e9
- PHYBORA_v2_Frozen_ARES_Study.zip
  SHA-256: 69e69db0ee4a3a4857f41a654f08dea66de63531b4a0c39274ce5e5f9dfe3ec5

## Validation in this assembly

Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0, CMA 4.6.0.
The full existing RC3 checksum check passed (83/83). All 3,100 historical
instance fingerprints matched. All 17 original tests passed, including
the optional CMA-ES coverage. The additive Python API and REST tests brought
the RC5 total to 40 passing tests. The RC6 platform adds 16 tests, including
strict FE accounting, a 10^18-FE budget without executing that many FEs,
external module and entry-point adapters and multi-algorithm campaigns.
RC7 adds 3 tests for multiple editions, variants, lineage and dispatch. Two third-party deprecation warnings were
observed, with no failures. The v2 branch passed 196 original tests, exact
freeze verification with the recorded dependencies, quickstart replay
and the optimizer test harness. The lock includes 45 source hashes, 2,200
data hashes and one lock digest. No full optimization campaign was rerun.

## Publication and archival requirements

The maintainer selected GPL-3.0-only for v1, matching GNBG. The original
licence placeholder remains in the immutable RC3 tag only. The official
website is https://phybora.github.io/. The official public code repository is https://github.com/phybora/phybora;
the package is https://pypi.org/project/phybora-benchmark/. The
preprint citation is included; archival software citation and raw data
availability must still be addressed before a complete archival release.
Publish only the cleared v1 branch. Do not push the v2 research branch or its tag to a public repository without a
separate decision; the study is not confirmatory evidence of superiority.
