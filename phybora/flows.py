"""Smooth compact radial twists with an exact inverse and determinant one.

The 2D map is polar (r,theta)->(r,theta+tau*b(r)). A composition of
pairwise maps is volume preserving but overlapping pairs need NOT share one
canonical symplectic structure in higher dimensions.
"""
from dataclasses import dataclass
import numpy as np
from .sources import stable_seed

@dataclass(frozen=True)
class PairTwist:
    pair:tuple[int,int]
    center:tuple[float,float]
    inner:float
    outer:float
    strength:float

    def __post_init__(self):
        if self.inner<=0 or self.outer<=self.inner or self.outer>=1:
            raise ValueError('Annulus not valid')
        if any(abs(c)+self.outer>=1 for c in self.center):
            raise ValueError('Support must be strictly inside box')

    def _angle(self,u):
        r=np.linalg.norm(u,axis=-1)
        s=(r-self.inner)/(self.outer-self.inner)
        alpha=np.zeros_like(r,dtype=float)
        good=(s>0)&(s<1)
        if np.ndim(s)==0:
            if bool(good):alpha=np.asarray(self.strength*np.exp(4.-1./(s*(1.-s))))
        else:
            alpha[good]=self.strength*np.exp(4.-1./(s[good]*(1.-s[good])))
        return alpha

    def apply(self,coords,inverse=False):
        x=np.asarray(coords,float)
        y=x.copy()
        i,j=self.pair
        u=x[...,i]-self.center[0]
        v=x[...,j]-self.center[1]
        a=self._angle(np.stack([u,v],axis=-1))
        if inverse:a=-a
        co=np.cos(a);si=np.sin(a)
        y[...,i]=self.center[0]+co*u-si*v
        y[...,j]=self.center[1]+si*u+co*v
        return y

    def specification(self):
        return dict(pair=list(self.pair),center=list(self.center),inner=self.inner,
                    outer=self.outer,strength=self.strength)

@dataclass(frozen=True)
class TwistFlow:
    dimension:int
    steps:tuple[PairTwist,...]
    mode:str
    geometry_seed:int
    name:str

    def __call__(self,points,inverse=False):
        x=np.asarray(points,float)
        if x.ndim not in (1,2) or x.shape[-1]!=self.dimension:
            raise ValueError('Bad dimensions')
        if not np.isfinite(x).all() or np.any(np.abs(x)>1+1e-10):
            raise ValueError('Point outside [-1,1]^D')
        out=x.copy()
        for step in (reversed(self.steps) if inverse else self.steps):
            out=step.apply(out,inverse=inverse)
        if np.any(np.abs(out)>1+1e-9):
            raise AssertionError('Flow escaped box')
        return out

    def jacobian_fd(self,point,h=2e-6):
        x=np.asarray(point,float)
        if x.shape!=(self.dimension,):raise ValueError('Jacobian at D-vector')
        cols=[]
        for i in range(self.dimension):
            y=x.copy();z=x.copy();y[i]+=h;z[i]-=h
            cols.append((self(y)-self(z))/(2*h))
        return np.stack(cols,axis=1)

    def specification(self):
        return dict(dimension=self.dimension,mode=self.mode,
                    geometry_seed=str(self.geometry_seed),name=self.name,
                    steps=[s.specification() for s in self.steps],
                    determinant_analytic=1.0,
                    proof='Compact annular Hamiltonian twists; finite compositions preserve box and Lebesgue volume')


def make_flow(d, geometry_seed=0, mode='anchored', pattern='local', strength=1., anchor=None):
    d=int(d)
    if d<2:raise ValueError('Requires >=2 coordinates')
    if mode not in ('anchored','free'):raise ValueError('Use anchored or free')
    if pattern not in ('identity','local','disjoint','overlap'):
        raise ValueError('Unknown pattern')
    anchor=np.zeros(d) if anchor is None else np.asarray(anchor,float)
    if anchor.shape!=(d,) or np.any(np.abs(anchor)>.12):
        raise ValueError('Anchor must be inside the chosen safe region')
    rng=np.random.default_rng(stable_seed('native-v2-flow',d,geometry_seed,pattern))
    perm=rng.permutation(d)
    if pattern=='identity':pairs=[]
    elif pattern=='local':pairs=[(int(perm[0]),int(perm[1]))]
    elif pattern=='disjoint':pairs=[(int(perm[i]),int(perm[i+1])) for i in range(0,d-1,2)]
    else:pairs=[(int(perm[i]),int(perm[i+1])) for i in range(d-1)]
    steps=[]
    for i,j in pairs:
        if mode=='anchored': center=(float(anchor[i]),float(anchor[j]))
        else:
            offset=rng.choice([-1,1],size=2)*rng.uniform(.20,.26,size=2)
            center=(float(anchor[i]+offset[0]),float(anchor[j]+offset[1]))
        # Anchored maps fix a whole neighbourhood of the base global minimizer.
        # Free maps may move it and hence alter the optimum's local Hessian.
        steps.append(PairTwist((i,j),center,.07,.60,float(strength)/max(1,len(pairs))**.5))
    return TwistFlow(d,tuple(steps),mode,int(geometry_seed),pattern)
