"""Mathematical invariants and frozen-v2.3 instance identity checks."""
import csv
import json
import hashlib
from pathlib import Path
import numpy as np
import pytest
from phybora import make_placed_instance, make_controlled_energy
from phybora.sources import FAMILIES
from phybora.fullscale_solvers import solve

ROOT=Path(__file__).resolve().parents[1]

def frozen_rows():
    with (ROOT/'fullscale/planned_instance_matrix.csv').open(newline='') as file:
        return list(csv.DictReader(file))

def construct(row):
    return make_placed_instance(
        row['family'],int(row['dimension']),int(row['instance_seed']),
        int(row['placement_seed']),int(row['geometry_seed']),row['pattern'],
        float(row['strength']),mode='free',regime=row['regime'],
        controls=json.loads(row['controls_json']),source_mode='spread')

def test_frozen_design_and_plan_checksums():
    matrix=ROOT/'fullscale/planned_instance_matrix.csv'
    assert hashlib.sha256(matrix.read_bytes()).hexdigest()=='67a44480fa1f389337d9021fb26f6fb82cc7ae3207acb8120e3ef4de0b1ac85b'
    rows=frozen_rows()
    assert len(rows)==3100
    assert len({r['base_id'] for r in rows})==300
    assert len({r['base_id'] for r in rows if r['split']=='design'})==180
    assert len({r['base_id'] for r in rows if r['split']=='heldout'})==120
    for p in sorted((ROOT/'plans').glob('*/config.json')):
        data=json.loads(p.read_text())
        expected=data.pop('plan_sha256')
        actual=hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        assert actual==expected,p
        assert data['design_sha256']==hashlib.sha256(matrix.read_bytes()).hexdigest()

def test_source_nonnegativity_and_known_optima():
    for family in FAMILIES:
        for d in (2,5,10):
            regimes=('single','mixed','split') if family=='landau_transition' else ('mixed',)
            for regime in regimes:
                native=make_controlled_energy(family,d,1013,regime=regime,center_mode='spread')
                assert abs(native(native.xstar))<1e-12
                sample=np.random.default_rng(71+d).uniform(-1,1,(30,d))
                assert np.min(native(sample))>=-1e-13
                assert native.n_global_minima>=1

def test_equivalent_representation_and_inverse():
    rows=frozen_rows()
    # Coverage across source families, dimensions and identities/active geometries.
    selected=[]
    for family in FAMILIES:
      for dimension in ('2','5','10'):
        for pattern in ('identity','local','disjoint','overlap'):
          cand=next((r for r in rows if r['family']==family and r['dimension']==dimension
                     and r['pattern']==pattern),None)
          if cand is not None:selected.append(cand)
    for j,row in enumerate(selected):
        obj=construct(row)
        assert abs(obj(obj.minimizer))<1e-11
        rng=np.random.default_rng(300+j)
        x=rng.uniform(-.70,.70,(8,obj.dimension))
        y=obj.geometry(x)
        assert np.max(abs(obj.geometry(y,inverse=True)-x))<1e-10
        v=obj.source(obj.transport(y,inverse=True))
        assert np.max(abs(obj(x)-v))<1e-12
        assert np.isfinite(obj(x)).all()

def test_archived_manifest_replays():
    with (ROOT/'data/aggregated/qualification_results.csv').open(newline='') as file:
        q=list(csv.DictReader(file))
    rows=frozen_rows()
    assert len(q)==len(rows)==3100
    lookup={(r['base_id'],r['pattern'],r['geometry_seed'],format(float(r['strength']),'.12g')):r
            for r in q}
    picks=np.linspace(0,len(rows)-1,75,dtype=int)
    for i in picks:
        r=rows[i]
        obj=construct(r)
        key=(r['base_id'],r['pattern'],r['geometry_seed'],format(float(r['strength']),'.12g'))
        assert obj.archived_manifest()['instance_sha256']==lookup[key]['instance_sha256']

def test_stored_qualification_errors():
    with (ROOT/'data/aggregated/qualification_results.csv').open(newline='') as file:
        q=list(csv.DictReader(file))
    thresholds={'minimizer_error':1e-13,'inverse_error':1e-12,
       'paired_equality_error':1e-11,'determinant_error':1e-7}
    for k,cap in thresholds.items():
        assert max(abs(float(r[k])) for r in q)<cap

def test_reference_solver_bounds():
    row=next(r for r in frozen_rows() if r['family']=='disordered_field' and r['dimension']=='2')
    obj=construct(row)
    for name in ('random','es','de'):
        a=solve(obj,name,seed=137,budget=60,dimension=2,target=1e-8)
        b=solve(obj,name,seed=137,budget=60,dimension=2,target=1e-8)
        assert a.best==b.best
        assert 0<a.nfe<=60
        assert a.nfe==b.nfe
        assert a.hit_fe is None or 0<a.hit_fe<=a.nfe
        assert all(0<i<=a.nfe for i,v in a.checkpoints)

def test_cma_solver_when_available():
    pytest.importorskip('cma')
    row=next(r for r in frozen_rows() if r['family']=='disordered_field' and r['dimension']=='2')
    obj=construct(row)
    out=solve(obj,'cma',seed=117,budget=80,dimension=2,target=1e-8)
    assert 0<out.nfe<=80
    assert np.isfinite(out.best)
