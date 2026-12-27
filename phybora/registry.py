"""Open-ended registration of independently versioned editions and named variants."""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Literal
from .api import generate as generate_v1, families as families_v1
from .identity import PROJECT_SUITE


@dataclass(frozen=True)
class Edition:
    """A distinct benchmark edition; its factory must return a callable problem.

    The problem must expose dimension, bounds, optimum, config and manifest().
    Its manifest must identify this exact suite and have an instance_sha256.
    """
    id: str
    factory: Callable
    description: str
    families: tuple[str, ...]
    aliases: tuple[str, ...] = ()
    kind: Literal["edition", "variant"] = "edition"
    based_on: str | None = None


class Registry:
    def __init__(self):
        self._editions: dict[str, Edition] = {}
        self._aliases: dict[str, str] = {}
        self._official: set[str] = set()

    def _add(self, edition: Edition, *, official: bool = False):
        if not isinstance(edition, Edition) or not callable(edition.factory):
            raise TypeError("Expected an Edition with a callable factory")
        names = (edition.id, *edition.aliases)
        if any(not isinstance(n, str) or not n.strip() or n != n.strip() for n in names):
            raise ValueError("Edition IDs and aliases must be nonempty strings")
        if len(set(names)) != len(names) or any(n in self._aliases for n in names):
            raise ValueError("Edition ID or alias already registered")
        if edition.kind not in ("edition", "variant"):
            raise ValueError("kind must be 'edition' or 'variant'")
        if edition.based_on is not None:
            # Resolve lineage to the existing canonical ID. Registration is
            # append-only, so this also prevents dangling parents and cycles.
            if not isinstance(edition.based_on, str) or edition.based_on not in self._aliases:
                raise ValueError("based_on must reference an already registered suite")
            edition = replace(edition, based_on=self._aliases[edition.based_on])
        self._editions[edition.id] = edition
        self._aliases.update({n: edition.id for n in names})
        if official:
            self._official.add(edition.id)

    def register(self, edition: Edition):
        """Register a trusted local extension; never overwrite an existing ID."""
        self._add(edition)

    def list_versions(self, *, kind: Literal["edition", "variant"] | None = None):
        """List all registered suites, or filter by edition/variant."""
        if kind not in (None, "edition", "variant"):
            raise ValueError("kind must be 'edition' or 'variant'")
        return tuple(s.id for s in self._editions.values() if kind is None or s.kind == kind)

    def list_variants(self):
        return self.list_versions(kind="variant")

    def get(self, version: str):
        try:
            return self._editions[self._aliases[version]]
        except KeyError as exc:
            raise ValueError(f"Unavailable PHYBORA edition {version!r}; available: "
                             f"{', '.join(self.list_versions())}") from exc

    def describe(self, version: str):
        item = self.get(version)
        return dict(id=item.id, aliases=list(item.aliases), description=item.description,
                    families=list(item.families), official=item.id in self._official,
                    kind=item.kind, based_on=item.based_on)

    def generate(self, family: str, dimension: int = 10, seed: int = 0,
                 *, version: str = PROJECT_SUITE, **config):
        edition = self.get(version)
        if family not in edition.families:
            raise ValueError(f"Unknown family {family!r} for {edition.id}")
        problem = edition.factory(family=family, dimension=dimension, seed=seed, **config)
        if not callable(problem):
            raise TypeError("Edition factory must return a callable problem")
        manifest = problem.manifest()
        if manifest.get("suite") != edition.id or not manifest.get("instance_sha256"):
            raise ValueError("Edition factory returned an inconsistent instance manifest")
        return problem


registry = Registry()
registry._add(Edition(PROJECT_SUITE, generate_v1,
                      "Frozen physics-derived v1 benchmark engine (five energy families)",
                      tuple(families_v1()), ("v1", "v1.0", "1.0", "PHYBORA-I")), official=True)
list_versions = registry.list_versions
list_suites = registry.list_versions
list_variants = registry.list_variants
describe = registry.describe
register_version = registry.register
register_suite = registry.register
generate = registry.generate
