"""Native parametric energy landscapes.

Each admissible source has known optimum value zero. Analytic critical-point
counts are available for selected families.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
import hashlib, json
import numpy as np

FAMILIES = ('elastic_network', 'morse_multiwell', 'pinned_lattice',
            'disordered_field', 'landau_transition')

def stable_seed(*parts: object) -> int:
    return int.from_bytes(hashlib.sha256('|'.join(map(str, parts)).encode()).digest()[:8], 'little')

def _canonical(data):
    return json.loads(json.dumps(data, sort_keys=True, separators=(',', ':')))

@dataclass(frozen=True)
class NativeEnergy:
    name: str
    dimension: int
    params: dict[str, Any]
    topology_contract: str

    @property
    def xstar(self):
        """One known minimizer, not necessarily the only minimizer."""
        x = np.asarray(self.params['center'], dtype=float).copy()
        if self.name == 'landau_transition':
            mu=np.asarray(self.params['mu'])
            x += np.asarray(self.params.get('coordinate_scale',np.ones(self.dimension))) * np.sqrt(np.maximum(mu, 0))
        return x

    @property
    def n_global_minima(self):
        if self.name=='landau_transition':
            return 2 ** sum(m>0 for m in self.params['mu'])
        return 1

    @property
    def n_critical_points(self):
        if self.name=='morse_multiwell':return 5**self.dimension
        if self.name=='landau_transition' and all(m!=0 for m in self.params['mu']):
            return 3 ** sum(m>0 for m in self.params['mu'])
        if self.name=='elastic_network':return 1
        return None

    def __call__(self, points):
        x=np.asarray(points,dtype=float)
        if x.shape[-1] != self.dimension or x.ndim not in (1,2):
            raise ValueError('Input must be D-vector or N-by-D array')
        if not np.isfinite(x).all() or np.any(np.abs(x)>1+1e-10):
            raise ValueError('Points must be finite and lie in [-1,1]^D')
        u = (x-np.asarray(self.params['center'])) / np.asarray(self.params.get('coordinate_scale',np.ones(self.dimension)))
        p=self.params
        if self.name=='elastic_network':
            ans = np.sum(np.asarray(p['anchor'])*u**2 + np.asarray(p['quartic'])*u**4,axis=-1)
            for i,j,k,b in p['edges']:
                diff=u[...,i]-u[...,j]
                ans += k*diff**2+b*diff**4
        elif self.name=='morse_multiwell':
            a=float(p['a']);eps=float(p['epsilon'])
            ans=np.sum(np.asarray(p['weights'])*u**2*((u**2-a*a)**2+eps),axis=-1)
        elif self.name=='pinned_lattice':
            frequencies=np.asarray(p['frequencies'])
            ans=np.sum(np.asarray(p['anchor'])*u**2 + np.asarray(p['barrier'])*(1-np.cos(2*np.pi*frequencies*u)),axis=-1)
            for i,j,w in p['edges']:
                ans += w*(1-np.cos(2*np.pi*(u[...,i]-u[...,j])))
        elif self.name=='disordered_field':
            ans=np.sum(np.asarray(p['anchor'])*u**2,axis=-1)
            for i,j,cx,cy,width,amplitude in p['defects']:
                radius=(u[...,i]-cx)**2+(u[...,j]-cy)**2
                atzero=cx**2+cy**2
                profile=np.exp(-radius/(2*width**2))
                base=np.exp(-atzero/(2*width**2))
                ans+=amplitude*(profile-base)**2
        elif self.name=='landau_transition':
            mu=np.asarray(p['mu'])
            ans=np.sum(np.asarray(p['weights'])*(u**4/4-mu*u**2/2+np.maximum(mu,0)**2/4),axis=-1)
        else:
            raise ValueError('Unknown native energy')
        return float(ans) if x.ndim==1 else ans

    def specification(self):
        return _canonical({'family':self.name,'dimension':self.dimension,
                           'params':self.params,'topology_contract':self.topology_contract,
                           'known_global_value':0,'known_minimizer_count':self.n_global_minima,
                           'known_critical_count':self.n_critical_points})


def make_native_energy(family, d, instance_seed=0, regime='mixed'):
    if family not in FAMILIES: raise ValueError(f'Unknown native family: {family}')
    d=int(d)
    if d<2: raise ValueError('Dimension must be >=2')
    rng=np.random.default_rng(stable_seed('native-v2',family,d,instance_seed,regime))
    center=rng.uniform(-0.11,0.11,size=d).tolist()
    p={'center':center}
    if family=='elastic_network':
        p.update(anchor=rng.uniform(.14,.40,size=d).tolist(),
                 quartic=rng.uniform(.04,.15,size=d).tolist())
        edges=[]
        # Ring and chords: positive-energy nonlinear elastic network.
        pairs={(min(i,(i+1)%d),max(i,(i+1)%d)) for i in range(d)}
        for _ in range(d//2):
            i,j=rng.choice(d,size=2,replace=False)
            pairs.add((int(min(i,j)),int(max(i,j))))
        for i,j in sorted(pairs):
            edges.append([i,j,float(rng.uniform(.04,.18)),float(rng.uniform(.01,.08))])
        p['edges']=edges
        contract='Strictly convex, one critical point, one global minimizer; nonnegative spring+anchor energies.'
    elif family=='morse_multiwell':
        a=float(rng.uniform(.62,.68));eps=.025
        p.update(a=a,epsilon=eps,weights=rng.uniform(.6,1.4,size=d).tolist())
        contract='Exactly 5^D interior Morse critical points, 3^D local minima and 2^D maxima; unique global minimizer.'
    elif family=='pinned_lattice':
        p.update(anchor=rng.uniform(.03,.12,size=d).tolist(),
                 barrier=rng.uniform(.03,.16,size=d).tolist(),
                 frequencies=rng.integers(2,5,size=d).tolist())
        p['edges']=[[i,i+1,float(rng.uniform(.015,.06))] for i in range(d-1)]
        contract='Unique global minimizer and value zero; critical-point counts are NOT certified.'
    elif family=='disordered_field':
        p['anchor']=rng.uniform(.10,.25,size=d).tolist()
        defects=[]
        for _ in range(max(4,2*d)):
            i,j=rng.choice(d,size=2,replace=False)
            cx,cy=rng.uniform(-.65,.65,size=2)
            width=float(rng.uniform(.16,.32))
            defects.append([int(i),int(j),float(cx),float(cy),width,float(rng.uniform(.04,.20))])
        p['defects']=defects
        contract='Unique global minimizer and value zero; no topological or critical-count claim beyond guaranteed minimizer.'
    else:
        if regime not in ('single','mixed','split'):
            raise ValueError('Regime must be single, mixed, or split')
        if regime=='single':mu=np.full(d,-.36)
        elif regime=='split':mu=np.full(d,.36)
        else:mu=np.array([.36 if i%2==0 else -.36 for i in range(d)])
        p.update(mu=mu.tolist(),weights=rng.uniform(.6,1.4,size=d).tolist(),regime=regime)
        contract='Each positive mu produces 2 minima and 1 maximum; each negative mu produces one minimum. No equivalence claim ACROSS regimes.'
    return NativeEnergy(family,d,p,contract)
