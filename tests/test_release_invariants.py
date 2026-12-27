"""Additional publication-release invariants; no frozen objective changes."""
import csv
import json
from pathlib import Path
import numpy as np
import pytest
from phybora import make_placed_instance, make_controlled_energy
from phybora.sources import stable_seed
from phybora._archive_compatibility import ARCHIVED_SOURCE_SCALE_SEED_DOMAIN

ROOT=Path(__file__).resolve().parents[1]

def _design():
    with (ROOT/'fullscale/planned_instance_matrix.csv').open(newline='') as fh:
        return list(csv.DictReader(fh))

def _problem(r):
    return make_placed_instance(
        r['family'], int(r['dimension']), int(r['instance_seed']),
        int(r['placement_seed']), int(r['geometry_seed']),
        r['pattern'], float(r['strength']), mode='free',
        regime=r['regime'], controls=json.loads(r['controls_json']),
        source_mode='spread')

def _fd_det(mapper, x, step=1e-6):
    d=len(x)
    J=np.column_stack([(mapper(x+step*np.eye(d)[i])-mapper(x-step*np.eye(d)[i]))/(2*step)
                       for i in range(d)])
    return np.linalg.det(J)

def test_same_source_representation_composition_and_known_minimum():
    rows=_design()
    for family in ('elastic_network','morse_multiwell','pinned_lattice',
                   'disordered_field','landau_transition'):
        for d in ('2','5','10'):
            options=[r for r in rows if r['family']==family and r['dimension']==d]
            grouped={}
            for r in options: grouped.setdefault(r['base_id'], []).append(r)
            candidate=next((rs for rs in grouped.values() if
                            any(r['pattern']=='identity' for r in rs) and
                            any(r['pattern']!='identity' for r in rs)))
            baseline=_problem(next(r for r in candidate if r['pattern']=='identity'))
            twist=_problem(next(r for r in candidate if r['pattern']!='identity'))
            x=np.random.default_rng(541+int(d)).uniform(-.80,.80,(12,int(d)))
            # Same source and placement; only the representation changes.
            assert np.allclose(twist(x),baseline(twist.geometry(x)),atol=2e-11,rtol=0)
            assert abs(float(baseline(baseline.minimizer)))<1e-11
            assert abs(float(twist(twist.minimizer)))<1e-11
            assert np.max(abs(twist.geometry(twist.geometry(x),inverse=True)-x))<1e-10

def test_local_twists_and_transport_have_unit_jacobian():
    rows=_design()
    targets=[]
    for family in ('elastic_network','morse_multiwell','pinned_lattice',
                   'disordered_field','landau_transition'):
        targets.append(next(r for r in rows if r['family']==family and
                            r['dimension']=='2' and r['pattern']=='local'))
    active_geom=0;active_transport=0
    for r in targets:
        problem=_problem(r)
        for st in problem.geometry.steps[:1]:
            x=problem.target.copy();i,j=st.pair
            rr=.5*(st.inner+st.outer)
            x[i]=st.center[0]+rr;x[j]=st.center[1]
            assert abs(_fd_det(problem.geometry,x)-1.) < 4e-5
            active_geom+=1
        for st in problem.transport.steps[:1]:
            x=problem.source.xstar.copy();i,j=st.pair
            rr=.5*(st.inner+st.outer)
            x[i]=st.center[0]+rr;x[j]=st.center[1]
            assert abs(_fd_det(st.apply,x)-1.)<4e-5
            active_transport+=1
    assert active_geom==5 and active_transport>=4

def test_archived_source_scale_reconstruction():
    rows=_design()
    with (ROOT/'data/aggregated/qualification_results.csv').open(newline='') as fh:
        q=list(csv.DictReader(fh))
    stored={r['base_id']:float(r['source_scale']) for r in q}
    per_base={}
    for r in rows: per_base.setdefault(r['base_id'], r)
    selected=[next(r for r in per_base.values() if r['family']==f and
                   r['dimension']==d and r['split']==split)
              for f in ('elastic_network','morse_multiwell','pinned_lattice',
                        'disordered_field','landau_transition')
              for d in ('2','5','10')
              for split in ('design','heldout')]
    for r in selected:
        v=make_controlled_energy(r['family'],int(r['dimension']),int(r['instance_seed']),
            regime=r['regime'],center_mode='spread',**json.loads(r['controls_json']))
        rng=np.random.default_rng(stable_seed(ARCHIVED_SOURCE_SCALE_SEED_DOMAIN,r['base_id']))
        vals=v(rng.uniform(-1,1,(256,int(r['dimension']))))
        scale=max(1e-8,float(np.quantile(vals,.8)-np.quantile(vals,.2)))
        assert abs(scale-stored[r['base_id']]) < 2e-12

def test_physical_parameter_and_geometry_error_contracts():
    with pytest.raises(ValueError,match='out of range'):
        make_controlled_energy('pinned_lattice',2,3,center_mode='spread',barrier_scale=5.)
    with pytest.raises(ValueError,match='Unknown controls'):
        make_controlled_energy('pinned_lattice',2,3,center_mode='spread',phantom=1)
    with pytest.raises(ValueError,match='Strength'):
        make_placed_instance('elastic_network',2,3,6,strength=float('nan'))
    with pytest.raises(ValueError,match='Strength'):
        make_placed_instance('elastic_network',2,3,6,strength=-0.5)
    with pytest.raises(ValueError,match='Regime'):
        make_placed_instance('landau_transition',2,3,6,regime='undefined')

def test_morse_and_landau_counts_at_admissible_parameters():
    for d in (2,5,10):
        morse=make_controlled_energy('morse_multiwell',d,11,center_mode='spread')
        assert morse.n_critical_points==5**d
        assert morse.n_global_minima==1
        for regime,n in [('single',1),('mixed',2**((d+1)//2)),('split',2**d)]:
            landau=make_controlled_energy('landau_transition',d,11,
                                          regime=regime,center_mode='spread')
            assert landau.n_global_minima==n
            assert abs(landau(landau.xstar))<1e-11
