"""Regression coverage for the additive v1 interface."""
import json
import numpy as np
import pytest
from phybora import FAMILIES, make_placed_instance
from phybora.api import families, generate, load

@pytest.mark.parametrize("family", FAMILIES)
@pytest.mark.parametrize("pattern", ["identity", "local", "overlap"])
def test_equivalent_to_frozen_engine(family, pattern):
    obj = generate(family, 5, 123, placement_seed=456, geometry_seed=7,
                   pattern=pattern, strength=1.4)
    original = make_placed_instance(family, 5, 123, 456, 7, pattern, 1.4)
    x, y = obj.sample(12, 89)
    np.testing.assert_array_equal(y, original(x))
    assert obj.manifest() == original.manifest()
    assert obj.archived_manifest() == original.archived_manifest()
    assert abs(obj(obj.minimizer) - obj.optimum) < 1e-10
    assert obj.bounds == [(-1, 1)] * 5
    assert obj.evaluate(x[0]) == original(x[0])

def test_replay_and_tamper(tmp_path):
    obj = generate("pinned_lattice", 3, 42, pattern="local")
    p = tmp_path / "instance.json"
    obj.save(p)
    new = load(p)
    x, y = obj.sample(25)
    np.testing.assert_array_equal(new(x), y)
    assert new.manifest() == obj.manifest()
    record = json.loads(p.read_text())
    record["config"]["seed"] += 1
    p.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="manifest mismatch"):
        load(p)

def test_invalid_inputs():
    with pytest.raises(ValueError): generate("invalid", 2)
    with pytest.raises(ValueError): generate("elastic_network", 1)
    with pytest.raises(TypeError): generate("elastic_network", 3.1)
    with pytest.raises(ValueError): generate("elastic_network", 2, strength=float("nan"))
    obj = generate("elastic_network", 2)
    with pytest.raises(ValueError): obj([2, 0])
    with pytest.raises(ValueError): obj.sample(0)
    assert set(families()) == set(FAMILIES)
    config = obj.config
    config["seed"] = 100
    assert obj.config["seed"] == 0
