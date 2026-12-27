#!/usr/bin/env python3
"""PHYBORA full-scale study planner, source-level tasks, verification and merge.

Requires immutable copied design matrix. Run stages separately. Stage C
creates one task for each (native source, algorithm, stochastic repetition).
"""
import argparse,csv,hashlib,json,os,sys,tempfile,datetime
from pathlib import Path
from collections import defaultdict
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from phybora import make_placed_instance
from phybora.controls import make_controlled_energy
from phybora.sources import stable_seed
from phybora.fullscale_solvers import solve
from phybora.fullscale_info import run_information
from phybora.identity import PROJECT_SUITE
from phybora._archive_compatibility import ARCHIVED_SOURCE_SCALE_SEED_DOMAIN

DESIGN=ROOT/'fullscale'/'planned_instance_matrix.csv'
ALGORITHMS=('random','es','de','cma')


def stable_hash(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def write_json(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp.'+str(os.getpid()))
    tmp.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')
    os.replace(tmp,path)

def csv_rows(path):
    with open(path,newline='') as f:return list(csv.DictReader(f))

def group_rows():
    g=defaultdict(list)
    for row in csv_rows(DESIGN):g[row['base_id']].append(row)
    # Check no duplicate named representations per base.
    for base,rows in g.items():
        keys=[(x['pattern'],x['geometry_seed'],x['strength']) for x in rows]
        if len(keys)!=len(set(keys)):raise RuntimeError('Duplicate representations: '+base)
    return g

def make_tasks(stage,split,profile):
    groups=group_rows(); selected=[]
    for base in sorted(groups):
        if split!='all' and groups[base][0]['split']!=split:continue
        if profile=='smoke' and (groups[base][0]['family'],int(groups[base][0]['dimension'])) not in {
          ('elastic_network',2),('morse_multiwell',5),('landau_transition',10)}:continue
        if profile=='smoke' and groups[base][0]['instance_seed']!='1000':continue
        selected.append(base)
    if not selected:raise ValueError('No tasks for the chosen split/profile')
    tasks=[]
    for base in selected:
        if stage in ('qualify','information'):tasks.append({'base_id':base})
        else:
            reps=1 if profile=='smoke' else 8
            for algo in ALGORITHMS:
                for rep in range(reps):tasks.append({'base_id':base,'algorithm':algo,'repetition':rep})
    return tasks

def create(args):
    p=ROOT/'plans'/args.run_id/'config.json'
    if p.exists():
        obj=json.loads(p.read_text())
        if (obj['stage'],obj['split'],obj['profile'])!=(args.stage,args.split,args.profile):
            raise RuntimeError('Immutable existing run ID does not match requested plan')
        if obj['design_sha256']!=hashlib.sha256(DESIGN.read_bytes()).hexdigest():
            raise RuntimeError('Existing plan refers to a different design CSV')
        print('EXISTING PLAN',str(p),'tasks',len(obj['tasks']));return
    if args.run_id in ('local_native_smoke',):raise ValueError('Reserved ID')
    tasklist=make_tasks(args.stage,args.split,args.profile)
    plan={'suite':PROJECT_SUITE,'run_id':args.run_id,'stage':args.stage,
          'split':args.split,'profile':args.profile,'design_sha256':hashlib.sha256(DESIGN.read_bytes()).hexdigest(),
          'tasks':tasklist,'optimizer_algorithms':list(ALGORITHMS),
          'optimizer_repetitions':1 if args.profile=='smoke' else 8,
          'info_budgets':[32,128,512],
          'counted_optimizer_budget':'200*D for full; 80 for smoke',
          'schema':1}
    plan['plan_sha256']=stable_hash(plan)
    write_json(p,plan)
    print('CREATED PLAN',p,'tasks',len(tasklist),'sources',len(set(t['base_id'] for t in tasklist)))

def load(run_id):
    p=ROOT/'plans'/run_id/'config.json'
    if not p.exists():raise FileNotFoundError('Missing plan: '+str(p)+'; run `plan` first')
    cfg=json.loads(p.read_text());sha=cfg.pop('plan_sha256')
    if stable_hash(cfg)!=sha:raise RuntimeError('Plan checksum mismatch')
    cfg['plan_sha256']=sha
    if cfg['design_sha256']!=hashlib.sha256(DESIGN.read_bytes()).hexdigest():
        raise RuntimeError('Design CSV hash mismatch')
    return cfg

def source_instance(row):
    return make_placed_instance(row['family'],int(row['dimension']),int(row['instance_seed']),
             int(row['placement_seed']),int(row['geometry_seed']),row['pattern'],
             float(row['strength']),regime=row['regime'],controls=json.loads(row['controls_json']),
             source_mode='spread')

def source_scale(row):
    v=make_controlled_energy(row['family'],int(row['dimension']),int(row['instance_seed']),
             regime=row['regime'],center_mode='spread',**json.loads(row['controls_json']))
    rng=np.random.default_rng(stable_seed(ARCHIVED_SOURCE_SCALE_SEED_DOMAIN,row['base_id']))
    ys=v(rng.uniform(-1,1,(256,int(row['dimension']))))
    return max(1e-8,float(np.quantile(ys,.8)-np.quantile(ys,.2)))

def finite_jac(fn,x,h=2e-6):
    d=len(x); cols=[]
    for k in range(d):
        xp=x.copy();xm=x.copy();xp[k]+=h;xm[k]-=h
        cols.append((fn(xp)-fn(xm))/(2*h))
    return np.stack(cols,axis=1)

def qualify(rows):
    details=[]; base_scale=source_scale(rows[0]); failed=[]
    for r in rows:
        try:
            ob=source_instance(r);d=ob.dimension
            root=np.asarray(ob.minimizer,float)
            mine=float(ob(root))
            rng=np.random.default_rng(stable_seed('v23-geometric-qualification',r['base_id'],r['pattern'],r['geometry_seed'],r['strength']))
            X=rng.uniform(-.85,.85,(128,d))
            G=ob.geometry(X);Xback=ob.geometry(G,inverse=True)
            # The composed source map P=T^{-1} o Phi is bijective.
            Y=ob.transport(G,inverse=True)
            paired_err=float(np.max(np.abs(ob(X)-ob.source(Y))))
            inv_err=float(np.max(np.abs(X-Xback)))
            # Probe both the origin and a point inside an explicitly active twist.
            # An origin-only test is frequently trivial when supports are local.
            probes=[np.zeros(d)]
            if ob.geometry.steps:
                step=ob.geometry.steps[0]
                xp=np.zeros(d)
                i,j=step.pair
                xp[i]=step.center[0]+(step.inner+step.outer)/2
                xp[j]=step.center[1]
                probes.append(xp)
            jacobians=[finite_jac(ob.geometry,probe) for probe in probes]
            det_errors=[abs(float(np.linalg.det(J))-1.) for J in jacobians]
            det=float(np.linalg.det(jacobians[-1]))
            singular=np.linalg.svd(jacobians[-1],compute_uv=False)
            displacement=np.linalg.norm(G-X,axis=1)
            activity=float(np.mean(displacement>1e-10))
            record={'base_id':r['base_id'],'family':r['family'],'dimension':d,
                'split':r['split'],'property_level':r['property_level'],
                'pattern':r['pattern'],'geometry_seed':r['geometry_seed'],
                'strength':float(r['strength']),'known_optimum':0.,
                'minimizer_error':abs(mine),'inverse_error':inv_err,
                'paired_equality_error':paired_err,'determinant':det,
                'determinant_error':max(det_errors),'jacobian_singular_ratio':float(max(singular)/min(singular)),'rms_displacement':float(np.sqrt(np.mean(displacement**2))),
                'activity_rate':activity,'topology_contract':ob.source.topology_contract,
                'known_critical_count':ob.source.n_critical_points,
                'known_minima_count':ob.source.n_global_minima,
                'minimizer_distance_from_origin':float(np.linalg.norm(root)),
                'mean_random_value':float(np.mean(ob(X))),
                'origin_value':float(ob(np.zeros(d))),'source_scale':base_scale,
                'instance_sha256':ob.archived_manifest()['instance_sha256']}
            if (abs(mine)>1e-8 or inv_err>1e-7 or paired_err>1e-8 or
                    max(det_errors)>1e-3 or not np.isfinite(record['origin_value'])):
                raise RuntimeError('Certification tolerance exceeded: '+repr(record))
            details.append(record)
        except Exception as e:
            failed.append({'base_id':r['base_id'],'representation':r['pattern'],
                           'geometry_seed':r['geometry_seed'],'strength':r['strength'],
                           'error':repr(e)})
    if failed:raise RuntimeError('CERTIFICATION_FAILURES '+json.dumps(failed))
    return details

def information(rows,cfg):
    data=[];scale=source_scale(rows[0]); budgets=cfg['info_budgets']
    for r in rows:
        ob=source_instance(r)
        sd=stable_seed('v23-fixed-query-information',r['base_id'])
        for entry in run_information(ob,sd,budgets=budgets,scale=scale,
                                    validation_n=128 if cfg['profile']=='smoke' else 256,
                                    candidates_n=128 if cfg['profile']=='smoke' else 256):
            data.append({**{k:r[k] for k in ('base_id','family','dimension','split','pattern','geometry_seed','strength')},
                         'source_scale':scale,**entry})
    return data

def optimization(rows,cfg,task,partial_path=None):
    data=[];scale=source_scale(rows[0]);dim=int(rows[0]['dimension'])
    if partial_path is not None and Path(partial_path).exists():
        part=json.loads(Path(partial_path).read_text())
        if (part.get('plan_sha256')!=cfg['plan_sha256'] or part.get('task')!=task or
            part.get('sha')!=stable_hash(part.get('records'))):
            raise RuntimeError('Corrupt or mismatched intra-task checkpoint; inspect '+str(partial_path))
        data=part['records']
        if len(data)>len(rows):raise RuntimeError('Partial shard longer than task')
        for prev,row in zip(data,rows):
            if any(str(prev.get(k))!=str(row[k]) for k in
                   ('base_id','pattern','geometry_seed','strength')):
                raise RuntimeError('Out-of-order checkpoint; aborting')
    maxbudget=80 if cfg['profile']=='smoke' else 200*dim
    threshold=.01*scale
    sd=stable_seed('v23-optimizer-paired-seed',task['base_id'],task['algorithm'],task['repetition'])
    for r in rows[len(data):]:
        ob=source_instance(r)
        result=solve(ob,task['algorithm'],sd,maxbudget,dim,threshold)
        data.append({**{k:r[k] for k in ('base_id','family','dimension','split','pattern','geometry_seed','strength')},
            'algorithm':task['algorithm'],'repetition':task['repetition'],'random_seed':str(sd),
            'budget':maxbudget,'source_scale':scale,'target':threshold,'nfe':result.nfe,
            'best':result.best,'normalized_gap':max(result.best,0)/scale,
            'hit_fe':result.hit_fe,'early':result.early,'checkpoints':result.checkpoints})
        if partial_path is not None:
            write_json(partial_path,{'plan_sha256':cfg['plan_sha256'],'task':task,
                      'records':data,'sha':stable_hash(data)})
    return data

def task_path(cfg,index):
    return ROOT/'results'/cfg['run_id']/'shards'/f'{index:05d}.json'

def task_payload_valid(cfg,index,data):
    if not isinstance(data,dict) or data.get('status')!='completed':return False
    if data.get('index')!=index or data.get('plan_sha256')!=cfg['plan_sha256']:return False
    if data.get('task')!=cfg['tasks'][index]:return False
    if data.get('record_sha256')!=stable_hash(data.get('records')):return False
    groups=group_rows();expected=len(groups[data['task']['base_id']])
    if cfg['stage']=='qualify' and len(data['records'])!=expected:return False
    if cfg['stage']=='information' and len(data['records'])!=expected*len(cfg['info_budgets'])*2:return False
    if cfg['stage']=='optimization' and len(data['records'])!=expected:return False
    return True

def run_task(cfg,index):
    if index<0 or index>=len(cfg['tasks']):raise IndexError('Array index out of plan')
    dest=task_path(cfg,index)
    if dest.exists():
        try:
            data=json.loads(dest.read_text())
            if task_payload_valid(cfg,index,data):
                print('SKIP VERIFIED TASK',index);return
        except Exception:pass
        raise RuntimeError('Existing shard is invalid; investigate before resubmission: '+str(dest))
    task=cfg['tasks'][index];rows=group_rows()[task['base_id']]
    if cfg['stage']=='qualify':result=qualify(rows)
    elif cfg['stage']=='information':result=information(rows,cfg)
    else:
        partial=dest.parent/'partials'/f'{index:05d}.json'
        result=optimization(rows,cfg,task,partial)
    payload={'status':'completed','index':index,'task':task,
             'plan_sha256':cfg['plan_sha256'],'records':result,'record_sha256':stable_hash(result)}
    write_json(dest,payload)
    if cfg['stage']=='optimization':
        partial.unlink(missing_ok=True)
    print('FINISHED TASK',index,'records',len(result))

def pending(cfg, compact=False):
    bad=[];completed=0
    for i in range(len(cfg['tasks'])):
        p=task_path(cfg,i)
        try:
            if task_payload_valid(cfg,i,json.loads(p.read_text())):
                completed+=1;continue
        except (OSError,ValueError):pass
        bad.append(i)
    if compact:print(' '.join(str(i) for i in bad))
    else:print(f'COMPLETE {completed}/{len(cfg["tasks"])}; MISSING_OR_INVALID {len(bad)}')
    return bad

def merge(cfg):
    miss=pending(cfg)
    if miss:raise RuntimeError(f'Refusing incomplete merge: {len(miss)} missing/invalid shards; examples {miss[:10]}')
    results=[];seen=set();total_fes=0
    for i in range(len(cfg['tasks'])):
        record=json.loads(task_path(cfg,i).read_text())
        for r in record['records']:
            if cfg['stage']=='optimization':
                key=(r['base_id'],r['pattern'],r['geometry_seed'],r['strength'],r['algorithm'],r['repetition'])
                total_fes+=r['nfe']
                if len(r['checkpoints'])>4:raise RuntimeError('Unexpected checkpoints')
                if int(r['nfe'])>int(r['budget']):raise RuntimeError('Evaluation budget exceeded')
                if r['checkpoints'] and r['checkpoints'][-1][0]>r['nfe']:
                    raise RuntimeError('Invalid checkpoint')
            elif cfg['stage']=='information':
                key=(r['base_id'],r['pattern'],r['geometry_seed'],r['strength'],r['model'],r['training_fe'])
            else:key=(r['base_id'],r['pattern'],r['geometry_seed'],r['strength'])
            if key in seen:raise RuntimeError('Duplicate result key '+repr(key))
            seen.add(key);results.append(r)
    out=ROOT/'results'/cfg['run_id']/'merged';out.mkdir(parents=True,exist_ok=True)
    fields=sorted(set().union(*(v.keys() for v in results)))
    path=out/'results.csv'
    tmp=path.with_suffix('.csv.tmp')
    with open(tmp,'w',newline='') as f:
        wr=csv.DictWriter(f,fields);wr.writeheader()
        for r in results:
            wr.writerow({k:json.dumps(v,separators=(',',':'),allow_nan=False) if isinstance(v,(list,dict)) else v for k,v in r.items()})
    os.replace(tmp,path)
    summary={'run_id':cfg['run_id'],'stage':cfg['stage'],'split':cfg['split'],
             'tasks':len(cfg['tasks']),'records':len(results),
             'unique_native_sources':len({r['base_id'] for r in results}),
             'optimizer_objective_evaluations':total_fes,
             'plan_sha256':cfg['plan_sha256'],'merged_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    write_json(out/'summary.json',summary)
    print('VERIFIED MERGE',json.dumps(summary,indent=2))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='command',required=True)
    p=sub.add_parser('plan');p.add_argument('--run-id',required=True)
    p.add_argument('--stage',choices=('qualify','information','optimization'),required=True)
    p.add_argument('--split',choices=('design','heldout','all'),default='design')
    p.add_argument('--profile',choices=('smoke','full'),default='smoke')
    for n in ('task','pending','finish','summary'):
        p=sub.add_parser(n);p.add_argument('--run-id',required=True)
        if n=='task':p.add_argument('--index',type=int,required=True)
        if n=='pending':p.add_argument('--compact',action='store_true')
    a=ap.parse_args()
    if a.command=='plan':create(a);return
    c=load(a.run_id)
    if a.command=='task':run_task(c,a.index)
    elif a.command=='pending':pending(c,a.compact)
    elif a.command=='finish':merge(c)
    else:print(json.dumps({k:v for k,v in c.items() if k!='tasks'},indent=2));print('task_count',len(c['tasks']))

if __name__=='__main__':main()
