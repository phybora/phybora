"""Objective-only, evaluation-counted reference solvers. Never expose instance metadata."""
from dataclasses import dataclass
import numpy as np

class BudgetReached(Exception):
    pass

@dataclass
class RunResult:
    best: float
    nfe: int
    hit_fe: int | None
    early: bool
    checkpoints: list

class Counter:
    def __init__(self, objective, budget, target, checkpoints):
        self.objective=objective;self.budget=int(budget);self.target=float(target)
        self.n=0;self.best=float('inf');self.hit=None;self.checkpoints={int(v) for v in checkpoints}
        self.history=[]
    def __call__(self,x):
        if self.n>=self.budget:raise BudgetReached
        y=float(self.objective(np.asarray(x,float)))
        if not np.isfinite(y): raise ValueError('Non-finite objective')
        self.n+=1;self.best=min(self.best,y)
        if self.hit is None and self.best<=self.target:self.hit=self.n
        if self.n in self.checkpoints:self.history.append([self.n,self.best])
        return y
    def result(self):
        if not self.n:raise RuntimeError('Algorithm performed no evaluations')
        return RunResult(self.best,self.n,self.hit,self.n<self.budget,self.history)

def solve(objective,algorithm,seed,budget,dimension,target):
    """A deterministic seed per (source, algorithm, repetition) pairs representations."""
    d=int(dimension); B=int(budget)
    if B<max(12,4*d):raise ValueError('Budget too small')
    rng=np.random.default_rng(int(seed))
    checkpoints=sorted({min(B,k*d) for k in (20,50,100,200)}|{B})
    b=Counter(objective,B,target,checkpoints)
    if algorithm=='random':
        for _ in range(B):b(rng.uniform(-1,1,d))
    elif algorithm=='es':
        x=rng.uniform(-.7,.7,d); fx=b(x);sigma=.18
        while b.n<B:
            y=np.clip(x+sigma*rng.normal(size=d),-1,1)
            fy=b(y)
            if fy<fx:x=y;fx=fy;sigma=min(.55,sigma*1.09)
            else:sigma=max(.015,sigma*.985)
    elif algorithm=='de':
        from scipy.optimize import differential_evolution
        try:
            differential_evolution(b,[(-1.,1.)]*d,popsize=6,maxiter=10**7,
                                   polish=False,tol=0.,atol=0.,
                                   mutation=(.5,1.),recombination=.7,rng=rng)
        except BudgetReached:pass
    elif algorithm=='cma':
        try:import cma
        except ImportError as e:raise RuntimeError('CMA-ES package missing: pip install cma') from e
        cseed=int(seed)%(2**31-2)+1
        x0=rng.uniform(-.45,.45,d)
        es=cma.CMAEvolutionStrategy(x0,.28,{'bounds':[[-1.]*d,[1.]*d],
            'seed':cseed,'verbose':-9,'verb_disp':0,'tolfun':0,
            'tolx':0,'maxfevals':B})
        while b.n<B and not es.stop():
            pop=es.ask();values=[];positions=[]
            for p in pop:
                if b.n>=B:break
                values.append(b(p));positions.append(p)
            if len(pop)==len(positions):es.tell(positions,values)
            else:break
    else:raise ValueError('Unknown algorithm '+repr(algorithm))
    return b.result()
