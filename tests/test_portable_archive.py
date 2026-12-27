"""Regression tests proving that portable replay does not accept other changes."""
import math
import pytest
from check_portable_archive import digest, verify_manifest


def manifest(payload):
    return dict(payload, instance_sha256=digest(payload))


def test_roundoff_is_allowed_only_with_full_archived_hash_match():
    canonical = {"source": {"seed": 17}, "one_known_minimizer": [0.3, 0.6]}
    local = dict(canonical, one_known_minimizer=[math.nextafter(0.3, 1.0), 0.6])
    exact, error = verify_manifest(manifest(local), canonical["one_known_minimizer"], digest(canonical))
    assert not exact and 0 < error < 1e-12


def test_changed_source_is_rejected():
    canonical = {"source": {"seed": 17}, "one_known_minimizer": [0.3, 0.6]}
    local = dict(canonical, source={"seed": 18})
    with pytest.raises(ValueError, match="SHA-256"):
        verify_manifest(manifest(local), canonical["one_known_minimizer"], digest(canonical))


def test_changed_minimizer_is_rejected():
    canonical = {"source": {"seed": 17}, "one_known_minimizer": [0.3, 0.6]}
    local = dict(canonical, one_known_minimizer=[0.31, 0.6])
    with pytest.raises(ValueError, match="Minimizer error"):
        verify_manifest(manifest(local), canonical["one_known_minimizer"], digest(canonical))


def test_modified_reference_vector_is_rejected():
    canonical = {"source": {"seed": 17}, "one_known_minimizer": [0.3, 0.6]}
    with pytest.raises(ValueError, match="SHA-256"):
        verify_manifest(manifest(canonical), [math.nextafter(0.3, 1.0), 0.6], digest(canonical))
