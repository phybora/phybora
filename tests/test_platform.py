"""Tests for the additive benchmark platform, not historical optimizer replay."""
import csv
import json
from importlib import metadata
import numpy as np
import pytest
import phybora
from phybora.api import generate as frozen_generate
from phybora.registry import Edition, Registry
from phybora.optimizers import resolve_optimizer


def problem():
    return phybora.generate("elastic_network", 3, 7, pattern="overlap")


def test_version_registry_is_additive():
    assert phybora.list_versions() == ("PHYBORA-v1.0",)
    assert phybora.describe("PHYBORA-I")["official"]
    p = problem()
    frozen = frozen_generate("elastic_network", 3, 7, pattern="overlap")
    assert p.manifest() == frozen.manifest()
    assert p.archived_manifest() == frozen.archived_manifest()
    with pytest.raises(ValueError, match="Unavailable"):
        phybora.generate("elastic_network", version="PHYBORA-v2.0")
    r = Registry()
    class LocalProblem:
        def __call__(self, x): return 0.
        def manifest(self): return {"suite":"example-v9", "instance_sha256":"example"}
    r.register(Edition("example-v9", lambda **kw: LocalProblem(), "test fixture", ("example",), ("v9",)))
    assert not r.describe("v9")["official"]
    assert r.generate("example", version="v9").manifest()["suite"] == "example-v9"
    with pytest.raises(ValueError, match="already"):
        r.register(Edition("another", lambda **kw: None, "test", ("a",), ("v9",)))
    with pytest.raises(ValueError, match="inconsistent"):
        r.register(Edition("invalid", lambda **kw: LocalProblem(), "test", ("a",)))
        r.generate("a", version="invalid")


@pytest.mark.parametrize("alg", ["random","es","de","pso","ga","scipy-de","cmaes"])
def test_optimizer_accounting_and_replay(alg):
    if alg == "cmaes":
        pytest.importorskip("cma")
    p = problem()
    a = phybora.run(p, alg, budget=61, seed=12, trace_every=7)
    b = phybora.run(p, alg, budget=61, seed=12, trace_every=7)
    assert a.nfe == 61
    assert a.status == "budget_exhausted"
    assert a.best_value == b.best_value
    assert a.best_x == b.best_x
    assert a.trace == b.trace
    assert p(a.best_x) == pytest.approx(a.best_value)
    assert a.error == a.best_value - p.optimum
    assert a.trace[0][0] == 1 and a.trace[-1][0] == 61
    assert all(i[1] >= j[1] for i,j in zip(a.trace,a.trace[1:]))
    assert a.algorithm["adapter_file_sha256"]
    assert a.environment["phybora-benchmark"] == phybora.__version__


def test_only_user_budget_is_enforced():
    p = problem()
    counter = phybora.BudgetedObjective(p, budget=10**18)
    assert counter.remaining == 10**18
    assert counter([0,0,0]) == p([0,0,0])
    assert counter.used == 1
    assert counter.remaining == 10**18 - 1
    with pytest.raises(ValueError): phybora.BudgetedObjective(p, budget=True)
    with pytest.raises(ValueError): phybora.BudgetedObjective(p, budget=0)


def test_batch_and_invalid_requests_are_atomic():
    p = problem()
    c = phybora.BudgetedObjective(p, 3)
    x = np.zeros((2,3))
    assert np.array_equal(c(x), [p(row) for row in x])
    with pytest.raises(phybora.BudgetExhausted): c(x)
    with pytest.raises(ValueError): c([0,0,2])
    with pytest.raises(ValueError): c([0,0,np.nan])
    with pytest.raises(ValueError): c([0,0])
    assert c.remaining == 1 and c.used == 2
    assert c(np.zeros(3)) == p(np.zeros(3))
    with pytest.raises(phybora.BudgetExhausted): c(np.zeros(3))


def test_early_termination_and_untrusted_return():
    p = problem()
    def optimizer(obj, dimension, bounds, budget, seed):
        assert bounds.shape == (dimension,2)
        obj(np.zeros(dimension))
        return {"best": -1e99}  # ignored, cannot forge best result
    r = phybora.run(p, optimizer, budget=21)
    assert r.nfe == 1 and r.status == "returned_early" and r.best == p(np.zeros(3))
    def oversized(obj, dimension, bounds, budget, seed):
        obj(np.zeros(dimension))
        obj(np.zeros((budget,dimension)))
    r = phybora.run(p, oversized, budget=21)
    assert r.status == "batch_over_budget" and r.nfe == 1
    with pytest.raises(RuntimeError, match="no evaluations"):
        phybora.run(p, lambda *a: None, budget=10)


def test_plugin_and_module_adapter(tmp_path, monkeypatch):
    # Emulate an independently installed Python distribution and entry point.
    (tmp_path/"example_optimizer.py").write_text(
        "import numpy as np\ndef optimize(objective, dimension, bounds, budget, seed):\n"
        "    rng = np.random.default_rng(seed)\n"
        "    while objective.remaining:\n"
        "        objective(rng.uniform(bounds[:,0], bounds[:,1]))\n")
    dist = tmp_path/"example_phy-0.1.dist-info"; dist.mkdir()
    (dist/"METADATA").write_text("Metadata-Version: 2.1\nName: example-phy\nVersion: 0.1\n")
    (dist/"entry_points.txt").write_text("[phybora.optimizers]\nexample = example_optimizer:optimize\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert any(a["id"] == "plugin:example" for a in phybora.list_algorithms())
    p = problem()
    a = phybora.run(p, "plugin:example", budget=17, seed=12)
    b = phybora.run(p, "example_optimizer:optimize", budget=17, seed=12,
                    source="reviewed-repository", revision="declared-commit")
    assert a.best == b.best and a.nfe == b.nfe == 17
    assert a.algorithm["declared_revision"] == "0.1"
    assert b.algorithm["declared_revision"] == "declared-commit"
    with pytest.raises(ValueError, match="Unknown algorithm"): resolve_optimizer("not-installed")
    with pytest.raises(ValueError, match="not a URL"): resolve_optimizer("https://example.com")


def test_campaign_exports_and_error_status(tmp_path):
    def fails(*args): raise RuntimeError("adapter failure")
    output = tmp_path/"campaign"
    args = dict(version="v1", families=["elastic_network"], dimensions=[2,3],
                instance_seeds=[8], algorithms=["de","random",fails], runs=2,
                budget=25, out=output, algorithm_seed=11)
    result = phybora.run_experiment(**args)
    assert result == {"planned":12,"completed":8,"full_budget":8,"early":0,"failed":4}
    rows = list(csv.DictReader((output/"results.csv").open()))
    assert len(rows) == 12 and sum(r["status"] == "failed" for r in rows) == 4
    complete = [json.loads(line) for line in (output/"runs.jsonl").read_text().splitlines()]
    assert len(complete) == 12
    assert {r["seed"] for r in rows} == {"11","12"}
    assert json.loads((output/"plan.json").read_text())["version"] == "PHYBORA-v1.0"
    assert json.loads((output/"summary.json").read_text()) == result
    with pytest.raises(FileExistsError): phybora.run_experiment(**args)


def test_cli_commands(tmp_path, capsys):
    from phybora.__main__ import main
    assert main(["list"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["id"] == "PHYBORA-v1.0"
    assert main(["algorithms"]) == 0
    assert len(json.loads(capsys.readouterr().out)) >= 7
    assert main(["run","v1","--family","elastic_network","--dimension","2",
                 "--algorithm","random","--budget","11","--out",str(tmp_path/"cli")]) == 0
    assert json.loads(capsys.readouterr().out)["full_budget"] == 1


def test_rest_versions():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from phybora.rest import app
    response = TestClient(app).get("/versions")
    assert response.status_code == 200
    assert [e["id"] for e in response.json()["versions"]] == ["PHYBORA-v1.0"]


def test_cli_local_checkout(tmp_path, capsys):
    from phybora.__main__ import main
    local = tmp_path/"local"; local.mkdir()
    (local/"my_local_optimizer.py").write_text(
        "import numpy as np\ndef optimize(objective, dimension, bounds, budget, seed):\n"
        "    while objective.remaining: objective(np.zeros(dimension))\n")
    assert main(["run","v1","--algorithm","my_local_optimizer:optimize",
                 "--algorithm-path", str(local), "--family","elastic_network","--dimension","2",
                 "--budget","9","--out",str(tmp_path/"external")]) == 0
    assert json.loads(capsys.readouterr().out)["full_budget"] == 1


def test_open_ended_suite_catalog_and_lineage():
    r = Registry()
    def dummy(**kw): return None
    r.register(Edition("main-v1", dummy, "fixture", ("a",), ("first",)))
    # Multiple future editions, sibling variants, an independent variant
    # and an update of the same variant; none is an invented official suite.
    r.register(Edition("main-v3", dummy, "fixture", ("a",), based_on="first"))
    r.register(Edition("main-v19", dummy, "fixture", ("a",), based_on="main-v3"))
    for name, base in [("variant-alpha-v1", "main-v1"), ("variant-beta-v1", "main-v3"),
                       ("variant-alpha-v2", "variant-alpha-v1"), ("independent", None)]:
        r.register(Edition(name, dummy, "fixture", ("b",), kind="variant", based_on=base))
    assert r.list_versions(kind="edition") == ("main-v1", "main-v3", "main-v19")
    assert r.list_variants() == ("variant-alpha-v1", "variant-beta-v1", "variant-alpha-v2", "independent")
    assert len(r.list_versions()) == 7
    assert r.describe("main-v3")["based_on"] == "main-v1"
    assert r.describe("variant-alpha-v2")["based_on"] == "variant-alpha-v1"
    assert r.describe("independent")["based_on"] is None
    assert not r.describe("variant-alpha-v1")["official"]
    with pytest.raises(ValueError, match="based_on"):
        r.register(Edition("bad", dummy, "fixture", ("b",), kind="variant", based_on="bad"))
    with pytest.raises(ValueError, match="kind"):
        r.register(Edition("bad", dummy, "fixture", ("b",), kind="unrecognized"))
    with pytest.raises(ValueError, match="already registered"):
        r.register(Edition("variant-alpha-v1", dummy, "fixture", ("b",), kind="variant"))
    assert len(r.list_versions()) == 7
    assert phybora.list_suites() == phybora.list_versions()
    assert phybora.list_variants() == ()


def test_named_variant_uses_same_runner(tmp_path, monkeypatch):
    import hashlib
    import phybora.runner as runner
    r = Registry()
    class Demo:
        def __init__(self, suite, family, dimension, seed):
            self.dimension = dimension
            self.bounds = [(-1, 1)] * dimension
            self.optimum = 0.
            self.config = dict(family=family, dimension=dimension, seed=seed)
            self.suite = suite
        def __call__(self, x): return float(np.sum(np.asarray(x)**2))
        def manifest(self):
            digest = hashlib.sha256(json.dumps([self.suite, self.config], sort_keys=True).encode()).hexdigest()
            return dict(suite=self.suite, instance_sha256=digest)
    suite = "test-named-variant-v4"
    r.register(Edition(suite, lambda **kw: Demo(suite, **kw), "test only", ("demo",),
                       aliases=("variant-demo",), kind="variant"))
    monkeypatch.setattr(runner,"registry",r)
    summary = runner.run_experiment(version="variant-demo", families=["demo"], dimensions=[2],
                                    instance_seeds=[7], algorithms=["random"], budget=13,
                                    out=tmp_path/"result")
    assert summary["full_budget"] == 1
    plan = json.loads((tmp_path/"result"/"plan.json").read_text())
    assert plan["version"] == suite and plan["suite_kind"] == "variant" and plan["based_on"] is None
    result = json.loads((tmp_path/"result"/"runs.jsonl").read_text())
    assert result["version"] == suite and result["nfe"] == 13


def test_filtered_catalog_cli_and_rest(capsys):
    from phybora.__main__ import main
    assert main(["list", "--kind", "variant"]) == 0
    assert json.loads(capsys.readouterr().out) == []
    assert main(["list", "--kind", "edition"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["kind"] == "edition"
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from phybora.rest import app
    with TestClient(app) as c:
        assert c.get("/versions?kind=variant").json() == {"versions": []}
        assert c.get("/versions?kind=edition").json()["versions"][0]["id"] == "PHYBORA-v1.0"
        assert c.get("/versions?kind=bad").status_code == 422
