# Optional HTTP API for websites

The REST service uses the **same v1 Python engine**; it does not create a
different benchmark implementation. It is a local/deployable service, not
a live hosted API or a requirement for Python users.

```sh
python -m pip install "phybora-benchmark[rest]==1.0.0rc7"
python -m uvicorn phybora.rest:app --host 127.0.0.1 --port 8000
```

Interactive OpenAPI documentation: http://127.0.0.1:8000/docs

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Service health |
| GET | /versions | Official registered editions and named variants; optional `kind=edition` or `kind=variant` filter |
| GET | /v1/families | Families and service limits |
| POST | /v1/instances | Generate config, bounds, optimum and manifest |
| POST | /v1/evaluate | Evaluate a batch using the supplied configuration |
| POST | /v1/sample | Deterministic uniform sampling |

The service is stateless: repeat the exact config for each call. A response
includes the public instance fingerprint, so clients can check identity.

```json
{
  "config": {
    "family": "elastic_network",
    "dimension": 2,
    "seed": 42,
    "placement_seed": 1409,
    "pattern": "local",
    "strength": 1.4
  },
  "points": [[0, 0], [0.2, -0.2]]
}
```

Send this JSON to POST /v1/evaluate; returned values are in the same order
as the input. For instance metadata, submit just the config to
POST /v1/instances. For sampling, send config, n_samples, sample_seed.

Web service bounds are intentionally conservative (dimensions 2–80,
maximum 4,096 points, bounded strength and seed). Those are service
limits, not new mathematical constraints on the local Python API. There is
no local evaluation-budget ceiling. External optimizer execution and
long-running experiments are deliberately not exposed via the HTTP service;
run them in a trusted local/HPC/worker environment.
All objective values are computed by the frozen engine.

For a separate site origin, set `PHYBORA_CORS_ORIGINS` to its exact origin
(comma-separated origins allowed). Do not use a wildcard.
GitHub Pages alone does not execute Python. Before exposing a hosted
service, configure an HTTPS reverse proxy, request-body and rate limits,
health checks, infrastructure resource limits, and access controls if
needed. No production backend has been deployed.
