"""Physical-energy parameters and admissibility checks."""
from dataclasses import replace
import copy
import numpy as np
from .sources import make_native_energy,stable_seed

ALLOWED={'stiffness_scale','coupling_scale','barrier_scale',
         'frequency_multiplier','disorder_strength_scale','defect_fraction'}

def make_controlled_energy(family,d,instance_seed=0,regime='mixed',center_mode='legacy',**controls):
    unknown=set(controls)-ALLOWED
    if unknown:raise ValueError('Unknown controls: '+repr(sorted(unknown)))
    if center_mode not in ('legacy','spread'):raise ValueError('Unknown source center mode')
    if not controls and center_mode=='legacy':return make_native_energy(family,d,instance_seed,regime)
    for key,value in controls.items():
        if not isinstance(value,(int,float)) or not np.isfinite(value):
            raise ValueError(f'{key} must be finite numeric')
    ranges={'stiffness_scale':(.2,3.),'coupling_scale':(.0,3.),
            'barrier_scale':(.7,1.8),'disorder_strength_scale':(.0,3.),
            'defect_fraction':(.25,1.)}
    for k,(lo,hi) in ranges.items():
        if k in controls and not lo<=controls[k]<=hi:raise ValueError(f'{k} out of range [{lo},{hi}]')
    if 'frequency_multiplier' in controls and controls['frequency_multiplier'] not in (1,2,3):
        raise ValueError('frequency_multiplier must be 1, 2 or 3')
    base=make_native_energy(family,d,instance_seed,regime)
    p=copy.deepcopy(base.params)
    if center_mode=='spread':
        # Construct interior source centers while retaining critical points in the box.
        rng=np.random.default_rng(stable_seed('native-v22-spread-centers',family,d,instance_seed,regime))
        center=rng.choice([-1.,1.],size=d)*rng.uniform(.22,.58,size=d)
        # The rescaling retains Morse/Landau critical points inside the box.
        scale=np.minimum(.72,.88*(.78-np.abs(center))/.75)
        p['center']=center.tolist()
        p['coordinate_scale']=scale.tolist()

    stiffness=float(controls.get('stiffness_scale',1.))
    coupling=float(controls.get('coupling_scale',1.))
    barrier=float(controls.get('barrier_scale',1.))
    disorder=float(controls.get('disorder_strength_scale',1.))
    fraction=float(controls.get('defect_fraction',1.))
    freq=int(controls.get('frequency_multiplier',1))
    if family=='elastic_network':
        p['anchor']=(np.array(p['anchor'])*stiffness).tolist()
        p['quartic']=(np.array(p['quartic'])*stiffness).tolist()
        p['edges']=[[i,j,k*coupling,b*coupling] for i,j,k,b in p['edges']]
    elif family=='morse_multiwell':
        p['weights']=(np.array(p['weights'])*stiffness).tolist()
        p['epsilon']=float(p['epsilon']/barrier)
        if not 0<p['epsilon']<p['a']**4/3:
            raise ValueError('Morse parameter epsilon violates Morse contract')
    elif family=='pinned_lattice':
        p['anchor']=(np.array(p['anchor'])*stiffness).tolist()
        p['barrier']=(np.array(p['barrier'])*barrier).tolist()
        p['edges']=[[i,j,w*coupling] for i,j,w in p['edges']]
        p['frequencies']=(np.array(p['frequencies'])*freq).astype(int).tolist()
    elif family=='disordered_field':
        p['anchor']=(np.array(p['anchor'])*stiffness).tolist()
        m=max(1,int(np.ceil(fraction*len(p['defects']))))
        p['defects']=[[i,j,x,y,width,a*disorder]
                      for i,j,x,y,width,a in p['defects'][:m]]
    elif family=='landau_transition':
        p['weights']=(np.array(p['weights'])*stiffness).tolist()
        mu=np.array(p['mu'])*np.sqrt(barrier)
        if np.max(np.abs(p['center']) + np.asarray(p.get('coordinate_scale',np.ones(d))) * np.sqrt(np.maximum(mu,0)))>=1:
            raise ValueError('Landau critical points would leave domain')
        p['mu']=mu.tolist()
    if family=='morse_multiwell':
        a=float(p['a']);eps=float(p['epsilon'])
        zplus=(2*a*a+np.sqrt(a**4-3*eps))/3
        sc=np.asarray(p.get('coordinate_scale',np.ones(d)))
        if np.any(np.abs(p['center'])+sc*np.sqrt(zplus)>=1):
            raise ValueError('Morse critical point would leave the bounded domain')
    p['physical_controls']={k:float(v) for k,v in sorted(controls.items())}
    p['center_mode']=center_mode
    return replace(base,params=p)
