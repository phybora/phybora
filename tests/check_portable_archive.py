"""Verify the historical archive across floating-point math-library implementations.

Run from any directory: python tests/check_portable_archive.py
The original byte-exact replay remains available as tests/check_full_archive.py.
Only one_known_minimizer may differ numerically. All other manifest fields must
reproduce the existing SHA-256 exactly after inserting its hash-certified
historical coordinate vector.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from phybora import make_placed_instance
import numpy as np

EXPECTED_COUNT = 3100
MINIMIZER_ATOL = 1e-12
OBJECTIVE_ATOL = 1e-11


def digest(payload):
    data = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def key(row):
    return (row["base_id"], row["pattern"], str(row["geometry_seed"]),
            format(float(row["strength"]), ".12g"))


def verify_manifest(manifest, archived_vector, expected_hash):
    """Return (raw exact match, max abs error); reject all other changes."""
    payload = dict(manifest)
    supplied_hash = payload.pop("instance_sha256")
    if digest(payload) != supplied_hash:
        raise ValueError("Internally inconsistent regenerated manifest")
    local_vector = np.asarray(payload["one_known_minimizer"], dtype=float)
    canonical = np.asarray(archived_vector, dtype=float)
    if (local_vector.ndim != 1 or canonical.shape != local_vector.shape
            or not np.all(np.isfinite(local_vector))
            or not np.all(np.isfinite(canonical))):
        raise ValueError("Invalid minimizer shape or values")
    error = float(np.max(np.abs(local_vector - canonical)))
    if error > MINIMIZER_ATOL:
        raise ValueError(f"Minimizer error {error} exceeds {MINIMIZER_ATOL}")
    payload["one_known_minimizer"] = archived_vector
    if digest(payload) != expected_hash:
        raise ValueError("Archived manifest SHA-256 mismatch after canonical minimizer substitution")
    return supplied_hash == expected_hash, error


def main():
    start = time.perf_counter()
    with (ROOT / "fullscale/planned_instance_matrix.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    with (ROOT / "data/aggregated/qualification_results.csv").open(newline="") as f:
        ref = list(csv.DictReader(f))
    index = {key(r): r["instance_sha256"] for r in ref}
    vectors = json.loads((ROOT / "provenance/ARCHIVED_MINIMIZERS.json").read_text())
    if not (len(rows) == len(ref) == len(index) == len(vectors) == EXPECTED_COUNT):
        raise ValueError("Unexpected archive size or duplicate keys")
    if set(index.values()) != set(vectors):
        raise ValueError("Archived minimizer table must cover the original hashes exactly")
    seen = set()
    exact = verified = 0
    bad = []
    max_error = max_resid = 0.0
    for i, r in enumerate(rows):
        try:
            k = key(r)
            if k in seen:
                raise ValueError("Duplicate instance in plan")
            seen.add(k)
            expected = index[k]
            vector = vectors[expected]
            obj = make_placed_instance(
                r["family"], int(r["dimension"]), int(r["instance_seed"]),
                int(r["placement_seed"]), int(r["geometry_seed"]), r["pattern"],
                float(r["strength"]), mode="free", regime=r["regime"],
                controls=json.loads(r["controls_json"]), source_mode="spread")
            manifest = obj.archived_manifest()
            is_exact, error = verify_manifest(manifest, vector, expected)
            # Both the recalculated and historical coordinates must achieve the
            # known optimum to a strict absolute numerical tolerance.
            residuals = [abs(float(obj(np.asarray(v)))) for v in
                         (manifest["one_known_minimizer"], vector)]
            if any(not math.isfinite(v) or v > OBJECTIVE_ATOL for v in residuals):
                raise ValueError(f"Known optimum residuals: {residuals}")
            exact += int(is_exact)
            verified += 1
            max_error = max(max_error, error)
            max_resid = max(max_resid, *residuals)
        except Exception as exc:
            bad.append([i, r["base_id"], str(exc)])
    if seen != set(index):
        bad.append(["plan", "archive key coverage mismatch"])
    print(json.dumps({
        "checked": len(rows), "raw_exact": exact,
        "portable_verified": verified,
        "minimizer_roundoff_only": verified - exact,
        "failures": len(bad),
        "max_abs_minimizer_error": max_error,
        "max_abs_objective_residual": max_resid,
        "elapsed_s": round(time.perf_counter() - start, 2),
        "first_failures": bad[:5],
    }, indent=2))
    if bad or verified != EXPECTED_COUNT:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
