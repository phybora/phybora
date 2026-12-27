"""Exact, compactly supported, area-preserving minimizer transport.

Move a designated interior point via *finite compositions of exact half-turns*.
Each half-turn is a compact annular Hamiltonian map of an existing coordinate
pair with unit determinant. Each map admits an exact inverse and unit Jacobian determinant.

The constructed map T maps source point a to target b. To relocate the minimum
of V from a to b, the placed objective is W(x) = V(T^{-1}(x)).
"""
from __future__ import annotations
import hashlib, json
import numpy as np
from .flows import TwistFlow, PairTwist
from dataclasses import dataclass
from .sources import stable_seed
from ._archive_compatibility import ARCHIVED_PLACEMENT_SEED_DOMAIN, ARCHIVED_REPRESENTATION_SEED_DOMAIN


@dataclass(frozen=True)
class PlateauTwist:
    """C-infinity radial half-turn, rigid in the transported-point neighbourhood.

    Rotates through `strength` for r <= inner, is identity for r >= outer,
    interpolates via a smooth flat-ended transition. Analytic 2D det = 1.
    """
    pair: tuple[int,int]
    center: tuple[float,float]
    inner: float
    outer: float
    strength: float

    def __post_init__(self):
        if not (0 < self.inner < self.outer and self.outer < 1):
            raise ValueError('Invalid smooth plateau support')
        if any(abs(c)+self.outer>=1 for c in self.center):
            raise ValueError('Plateau support escapes box')

    def apply(self,coords,inverse=False):
        x=np.asarray(coords,dtype=float)
        out=x.copy()
        i,j=self.pair
        u=x[...,i]-self.center[0]
        v=x[...,j]-self.center[1]
        r=np.hypot(u,v)
        a=np.zeros_like(r,dtype=float)
        a=np.where(r<=self.inner,self.strength,a)
        mid=(r>self.inner)&(r<self.outer)
        if np.any(mid):
            s=np.asarray((r-self.inner)/(self.outer-self.inner))
            s=np.clip(s,1.e-14,1.-1.e-14)
            with np.errstate(under='ignore',divide='ignore',invalid='ignore'):
                t=np.exp(-1./s)
                v2=np.exp(-1./(1.-s))
                value=self.strength*v2/(t+v2)
            a=np.where(mid,value,a)
        if inverse:a=-a
        co=np.cos(a);si=np.sin(a)
        out[...,i]=self.center[0]+co*u-si*v
        out[...,j]=self.center[1]+si*u+co*v
        return out

    def specification(self):
        return {'kind':'compact_Cinf_plateau_Hamiltonian_halfturn',
                'pair':list(self.pair),'center':list(self.center),
                'inner':self.inner,'outer':self.outer,
                'strength':self.strength}


def deterministic_target(d: int, seed: int, low: float = .26, high: float = .74) -> np.ndarray:
    """Target on a reproducible signed interior shell; avoids concentration at origin."""
    d=int(d)
    if not (d>=2 and 0<low<high<.80):
        raise ValueError('Invalid target bounds')
    rng=np.random.default_rng(stable_seed(ARCHIVED_PLACEMENT_SEED_DOMAIN,d,int(seed)))
    return rng.choice([-1.,1.],size=d)*rng.uniform(low,high,size=d)


def transport_between(source, target, placement_seed=0, max_hop=.14) -> TwistFlow:
    """Produce an exact smooth volume-preserving map T(source)=target.

    Each coordinate is moved in hops by a half-turn in its (i,j) plane.
    The half-turn's radius is |delta|/2 with annulus [.4r, 1.6r].
    At the transported point the normalized radius is .5 and angle=pi.
    Outer annuli stay inside the box; no boundary points move.
    """
    a=np.asarray(source,dtype=float)
    b=np.asarray(target,dtype=float)
    if a.ndim!=1 or b.shape!=a.shape or a.size<2:
        raise ValueError('Source/target must be same D-vectors, D>=2')
    if (not np.isfinite(a).all() or not np.isfinite(b).all()
       or np.max(np.abs(a))>.79 or np.max(np.abs(b))>.79):
        raise ValueError('Endpoints must lie in [-.79,.79]^D')
    if not (0<max_hop<=.16):
        raise ValueError('max_hop must be in (0,.16]')
    d=a.size
    pos=a.copy()
    steps=[]
    for i in range(d):
        j=(i+1)%d
        n=int(np.ceil(abs(b[i]-pos[i])/max_hop))
        if n==0:continue
        step=(b[i]-pos[i])/n
        for _ in range(n):
            old=pos.copy()
            new=old.copy();new[i]+=step
            c=((old[i]+new[i])/2., old[j])
            r=abs(step)/2.
            # Half-turn is rigid on a plateau containing the moving point;
            # the transition region has an infinitely smooth taper.
            # This avoids excessive derivatives along transported trajectories.
            inner=float(r+.015)
            margin=min(1.-abs(c[0]),1.-abs(c[1]))
            outer=float(min(.23,.85*margin))
            if outer<=inner:
                raise AssertionError('No safe compact plateau support')
            s=PlateauTwist(pair=(i,j),center=(float(c[0]),float(c[1])),
                           inner=inner,outer=outer,strength=float(np.pi))
            steps.append(s)
            pos=new
    flow=TwistFlow(d,tuple(steps),'transport',int(placement_seed),'hamiltonian_minimizer_transport')
    mapped=flow(a)
    if not np.allclose(mapped,b,rtol=0,atol=1e-10):
        raise AssertionError(f'Transport failed to reach target: {np.max(abs(mapped-b))}')
    return flow


def make_placed_representation(d, geometry_seed, pattern, strength, target,
                               mode='free') -> TwistFlow:
    """Independently seeded local/disjoint/overlap twists near a placed optimum.

    Anchored flows fix a neighbourhood of the placed point; free flows shift
    their supports. Each support radius adapts to available boundary clearance.
    """
    d=int(d);target=np.asarray(target,float)
    if target.shape!=(d,) or np.max(abs(target))>.79:
        raise ValueError('Target outside safe interior')
    if mode not in ('free','anchored'):
        raise ValueError('Unknown representation mode')
    if pattern not in ('identity','local','disjoint','overlap'):
        raise ValueError('Unknown representation pattern')
    if not np.isfinite(strength) or strength<0 or strength>3:
        raise ValueError('Strength must lie in [0,3]')
    rng=np.random.default_rng(stable_seed(ARCHIVED_REPRESENTATION_SEED_DOMAIN,d,geometry_seed,pattern,mode))
    perm=rng.permutation(d)
    if pattern=='identity':pairs=[]
    elif pattern=='local':pairs=[(int(perm[0]),int(perm[1]))]
    elif pattern=='disjoint':pairs=[(int(perm[i]),int(perm[i+1])) for i in range(0,d-1,2)]
    else:pairs=[(int(perm[i]),int(perm[i+1])) for i in range(d-1)]
    steps=[]
    for i,j in pairs:
        if mode=='anchored':
            center=target[[i,j]].copy()
        else:
            center=target[[i,j]].copy()+rng.uniform(-.17,.17,size=2)
            center=np.clip(center,-.82,.82)
        clearance=1.-max(abs(center[0]),abs(center[1]))
        outer=float(min(.55,.82*clearance))
        inner=.10*outer
        steps.append(PairTwist((i,j),(float(center[0]),float(center[1])),
                              inner,outer,float(strength)/max(1,len(pairs))**.5))
    return TwistFlow(d,tuple(steps),mode,int(geometry_seed),pattern)
