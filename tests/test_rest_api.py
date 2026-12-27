import numpy as np
import pytest
pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from phybora.rest import app
from phybora.api import generate

client = TestClient(app)
config = {"family": "pinned_lattice", "dimension": 3, "seed": 42,
          "placement_seed": 17, "geometry_seed": 8, "pattern": "overlap"}

def test_metadata_and_exact_evaluation():
    assert client.get("/health").json()["engine"] == "PHYBORA-v1.0"
    assert len(client.get("/v1/families").json()["families"]) == 5
    assert client.get("/openapi.json").status_code == 200
    p = generate(**config)
    res = client.post("/v1/instances", json=config)
    assert res.status_code == 200
    m = res.json()
    assert m["manifest"] == p.manifest()
    x, y = p.sample(10, 3)
    res = client.post("/v1/evaluate", json={"config":config,"points":x.tolist()})
    assert res.status_code == 200
    np.testing.assert_array_equal(res.json()["values"],y)
    assert res.json()["instance_sha256"] == p.manifest()["instance_sha256"]
    sampled = client.post("/v1/sample", json={"config":config,"n_samples":10,"sample_seed":3})
    assert sampled.status_code == 200
    np.testing.assert_array_equal(sampled.json()["points"],x)
    np.testing.assert_array_equal(sampled.json()["values"],y)

@pytest.mark.parametrize("payload", [
    {"config":config,"points":[[0,0]]},
    {"config":config,"points":[[0,0,2]]},
    {"config":{**config,"dimension":81},"points":[[0,0,0]]},
    {"config":{**config,"controls":{"stiffness_scale":0.001}},"points":[[0,0,0]]},
    {"config":{**config,"family":"unknown"},"points":[[0,0,0]]},
])
def test_reject_invalid_requests(payload):
    assert client.post("/v1/evaluate", json=payload).status_code == 422
