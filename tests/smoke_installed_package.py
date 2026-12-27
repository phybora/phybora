"""Black-box smoke test of an installed distribution, never the source tree."""
import argparse
import asyncio
import csv
from importlib import metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import numpy as np
import phybora


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def cli(*args, cwd):
    result = subprocess.run([sys.executable, "-m", "phybora", *args],
                            cwd=cwd, check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


async def rest_checks():
    import httpx
    from phybora.rest import app
    config = {"family": "elastic_network", "dimension": 2, "seed": 42,
              "placement_seed": 1409, "pattern": "local", "strength": 1.4}
    problem = phybora.generate(**config)
    points = [[0.0, 0.0], [0.2, -0.2]]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url="http://testserver") as client:
        health = (await client.get("/health")).raise_for_status().json()
        check(health["status"] == "ok", "REST health")
        versions = (await client.get("/versions")).raise_for_status().json()
        check(any(v["id"] == "PHYBORA-v1.0" for v in versions["versions"]), "REST versions")
        family_data = (await client.get("/v1/families")).raise_for_status().json()
        check(len(family_data["families"]) == 5, "REST families")
        instance = (await client.post("/v1/instances", json=config)).raise_for_status().json()
        check(instance["manifest"]["instance_sha256"] == problem.manifest()["instance_sha256"],
              "REST generation identity")
        response = (await client.post("/v1/evaluate", json={
            "config": config, "points": points})).raise_for_status().json()
        np.testing.assert_allclose(response["values"], problem(points), rtol=1e-12, atol=1e-12)
        response = (await client.post("/v1/sample", json={
            "config": config, "n_samples": 8, "sample_seed": 12})).raise_for_status().json()
        check(len(response["points"]) == len(response["values"]) == 8, "REST sampling")
        invalid = await client.post("/v1/evaluate", json={"config": config, "points": [[2, 0]]})
        check(invalid.status_code == 422, "REST invalid-point rejection")
    return 7


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="1.0.0rc7")
    parser.add_argument("--with-cma", action="store_true")
    parser.add_argument("--with-rest", action="store_true")
    parser.add_argument("--report", type=Path, default=Path("phybora-smoke-report.json"))
    args = parser.parse_args()

    distribution = metadata.distribution("phybora-benchmark")
    module_path = Path(phybora.__file__).resolve()
    expected_path = Path(distribution.locate_file("phybora/__init__.py")).resolve()
    check(expected_path.is_file() and module_path == expected_path, "Imported a source checkout, not the installed wheel")
    check(distribution.version == phybora.__version__ == args.version, "Unexpected installed release")
    report = {"distribution": distribution.metadata["Name"], "version": distribution.version,
              "module_path": str(module_path), "python": platform.python_version(),
              "platform": platform.platform(), "machine": platform.machine(),
              "dependencies": {d: metadata.version(d) for d in ["numpy", "scipy"]},
              "generated_instances": 0, "optimizer_results": [], "cli_campaign": None,
              "external_campaign": None, "rest_checks": 0, "status": "running"}

    families = ("elastic_network", "morse_multiwell", "pinned_lattice",
                "disordered_field", "landau_transition")
    check(set(phybora.describe("v1")["families"]) == set(families), "v1 family catalog")
    check("PHYBORA-v1.0" in phybora.list_suites(), "v1 registry")
    with tempfile.TemporaryDirectory(prefix="phybora-installed-") as temp:
        work = Path(temp)
        for family in families:
            for d in (2, 5):
                for pattern in ("identity", "local", "disjoint", "overlap"):
                    p = phybora.generate(family, dimension=d, seed=42,
                        placement_seed=1409, geometry_seed=7, pattern=pattern, strength=1.4)
                    check(p.dimension == d and p.bounds == [(-1.0, 1.0)] * d, "Problem bounds")
                    check(p.optimum == 0 and abs(float(p(p.minimizer))) < 1e-11, "Known optimum")
                    x, y = p.sample(8, seed=21)
                    check(x.shape == (8, d) and np.asarray(y).shape == (8,), "Batch return shape")
                    np.testing.assert_allclose(y, [p(row) for row in x], rtol=1e-12, atol=1e-12)
                    p.save(work / "instance.json")
                    replayed = phybora.load(work / "instance.json")
                    check(replayed.manifest() == p.manifest(), "Same-environment save/load")
                    report["generated_instances"] += 1

        p = phybora.generate("elastic_network", dimension=5, seed=42)
        methods = ["random", "es", "de", "pso", "ga", "scipy-de"]
        if args.with_cma:
            methods.append("cmaes")
            report["dependencies"]["cma"] = metadata.version("cma")
        availability = {item["id"]: item["available"] for item in phybora.list_algorithms()}
        for method in methods:
            check(availability.get(method) is True, f"Missing optimizer {method}")
            result = phybora.run(p, method, budget=101, seed=7, trace_every=10)
            check(0 < result.nfe <= result.budget == 101, f"{method} FE accounting")
            if method in {"random", "es", "de", "pso", "ga"}:
                check(result.nfe == 101, f"{method} did not consume its smoke budget")
            check(np.isfinite(result.best_value), f"{method} nonfinite result")
            np.testing.assert_allclose(result.best_value, p(result.best_x), rtol=1e-12, atol=1e-12)
            check(result.trace[-1][0] == result.nfe, f"{method} final trace")
            report["optimizer_results"].append({"algorithm": method, "budget": result.budget,
                 "nfe": result.nfe, "status": result.status, "best_value": result.best_value})

        # Verify atomic rejection of oversized batches against the installed runner.
        q = phybora.BudgetedObjective(p, 3)
        try:
            q(np.zeros((4, 5)))
        except phybora.BudgetExhausted:
            check(q.used == 0 and q.remaining == 3, "Over-budget request was not atomic")
        else:
            raise AssertionError("Over-budget request was accepted")
        q(np.zeros((3, 5)))
        check(q.used == 3 and q.remaining == 0, "Batch FE counting")

        versions = cli("list", cwd=work)
        check(any(v["id"] == "PHYBORA-v1.0" for v in versions), "CLI list")
        listed = cli("algorithms", cwd=work)
        check(set(methods) <= {a["id"] for a in listed if a["available"]}, "CLI algorithms")
        cli_methods = ["de", "pso"] + (["cmaes"] if args.with_cma else [])
        summary = cli("run", "v1", "--algorithm", *cli_methods,
                      "--family", "elastic_network", "--dimension", "5",
                      "--instance-seed", "42", "--runs", "2", "--budget", "101",
                      "--out", "campaign", cwd=work)
        count = len(cli_methods) * 2
        check(summary["planned"] == summary["completed"] == count and summary["failed"] == 0,
              "CLI campaign completeness")
        output = work / "campaign"
        check(all((output / f).is_file() for f in ("plan.json", "results.csv", "runs.jsonl", "summary.json")),
              "Campaign file set")
        with (output / "results.csv").open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        check(len(rows) == count and all(0 < int(r["nfe"]) <= int(r["budget"]) == 101 for r in rows),
              "Campaign rows and FE budgets")
        report["cli_campaign"] = summary

        # Prove that a reviewed local adapter can be imported from outside the
        # installed distribution, without copying its source into PHYBORA.
        (work / "smoke_adapter.py").write_text(
            "import numpy as np\n"
            "def optimize(objective, dimension, bounds, budget, seed):\n"
            "    rng = np.random.default_rng(seed)\n"
            "    while objective.remaining:\n"
            "        n = min(13, objective.remaining)\n"
            "        objective(rng.uniform(bounds[:,0], bounds[:,1], (n, dimension)))\n",
            encoding="utf-8")
        external = cli("run", "v1", "--algorithm", "smoke_adapter:optimize",
                       "--algorithm-path", str(work), "--family", "elastic_network",
                       "--dimension", "5", "--budget", "101", "--out", "external", cwd=work)
        check(external["completed"] == external["full_budget"] == 1 and external["failed"] == 0,
              "Installed external adapter execution")
        report["external_campaign"] = external

    if args.with_rest:
        report["dependencies"]["fastapi"] = metadata.version("fastapi")
        report["dependencies"]["httpx"] = metadata.version("httpx")
        report["rest_checks"] = asyncio.run(rest_checks())
    report["status"] = "passed"
    args.report.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
