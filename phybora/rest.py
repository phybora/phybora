"""Optional stateless HTTP adapter for the v1 scientific API."""
from __future__ import annotations

import os
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from .api import families, generate
from .registry import list_versions, describe
from ._version import __version__

Family = Literal["elastic_network", "morse_multiwell", "pinned_lattice",
                 "disordered_field", "landau_transition"]
MAX_DIMENSION = 80
MAX_BATCH = 4096


class InstanceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    family: Family
    dimension: int = Field(default=10, ge=2, le=MAX_DIMENSION, strict=True)
    seed: int = Field(default=0, ge=0, le=2**53-1, strict=True)
    placement_seed: int | None = Field(default=None, ge=0, le=2**53-1, strict=True)
    geometry_seed: int = Field(default=0, ge=0, le=2**53-1, strict=True)
    pattern: Literal["identity", "local", "disjoint", "overlap"] = "identity"
    strength: FiniteFloat = Field(default=1.0, ge=0, le=20)
    mode: Literal["free", "anchored"] = "free"
    regime: Literal["single", "mixed", "split"] = "mixed"
    controls: dict[str, FiniteFloat] | None = Field(default=None, max_length=6)
    source_mode: Literal["spread", "legacy"] = "spread"


class EvaluationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: InstanceConfig
    points: list[list[FiniteFloat]] = Field(min_length=1, max_length=MAX_BATCH)

    @model_validator(mode="after")
    def validate_points(self):
        if any(len(row) != self.config.dimension for row in self.points):
            raise ValueError("Each point must contain dimension coordinates")
        if any(abs(x) > 1.0 for row in self.points for x in row):
            raise ValueError("All coordinates must belong to [-1,1]")
        return self


class SampleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    config: InstanceConfig
    n_samples: int = Field(default=100, ge=1, le=MAX_BATCH, strict=True)
    sample_seed: int = Field(default=0, ge=0, le=2**53-1, strict=True)


def make_problem(config: InstanceConfig):
    try:
        return generate(**config.model_dump())
    except (ValueError, TypeError, OverflowError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def create_app() -> FastAPI:
    app = FastAPI(title="PHYBORA v1 API", version=__version__,
                  description="Stateless adapter of the frozen PHYBORA objective engine.")
    origins = [s.strip() for s in os.getenv("PHYBORA_CORS_ORIGINS", "").split(",") if s.strip()]
    if origins:
        if "*" in origins:
            raise ValueError("Set explicit PHYBORA_CORS_ORIGINS instead of a wildcard")
        app.add_middleware(CORSMiddleware, allow_origins=origins,
                           allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.get("/health")
    def health():
        return {"status": "ok", "engine": "PHYBORA-v1.0"}

    @app.get("/versions")
    def versions(kind: Literal["edition", "variant"] | None = None):
        return {"versions": [describe(v) for v in list_versions(kind=kind) if describe(v)["official"]]}

    @app.get("/v1/families")
    def list_families():
        return {"families": families(), "max_dimension": MAX_DIMENSION, "max_batch": MAX_BATCH}

    @app.post("/v1/instances")
    def instance(config: InstanceConfig):
        p = make_problem(config)
        return {"config": p.config, "bounds": p.bounds, "optimum": p.optimum,
                "minimizer": p.minimizer.tolist(), "manifest": p.manifest()}

    @app.post("/v1/evaluate")
    def evaluate(request: EvaluationRequest):
        p = make_problem(request.config)
        values = p.evaluate(np.asarray(request.points, dtype=float))
        return {"values": values.tolist(), "instance_sha256": p.manifest()["instance_sha256"]}

    @app.post("/v1/sample")
    def sample(request: SampleRequest):
        p = make_problem(request.config)
        x, y = p.sample(request.n_samples, request.sample_seed)
        return {"points": x.tolist(), "values": y.tolist(),
                "instance_sha256": p.manifest()["instance_sha256"]}

    return app


app = create_app()
