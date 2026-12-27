#!/usr/bin/env python3
"""PHYBORA / Native v2.3: descriptive difficulty-regime and controllability diagnostics.

No optimizer calls or generator calls. Input CSVs are read-only.
Outputs are descriptive and exploratory; mathematical generator certification is separate.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

EXPECTED = {'design': 59520, 'heldout': 39680}
REQUIRED = {'algorithm','base_id','best','budget','checkpoints','dimension','early',
            'family','geometry_seed','hit_fe','nfe','normalized_gap','pattern',
            'random_seed','repetition','source_scale','split','strength','target'}
K = ['split','base_id','algorithm','repetition']
RK = ['split','base_id','algorithm','repetition','pattern','geometry_seed','strength']

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for part in iter(lambda:f.read(1<<20),b''):
            h.update(part)
    return h.hexdigest()

def save(df, path):
    df.to_csv(path,index=False,float_format='%.12g')

def seed_from_id(s):
    x=re.search(r'_s(\d+)$',str(s))
    return int(x.group(1)) if x else str(s)

def validate(df, split, expected):
    miss=REQUIRED-set(df.columns)
    if miss: raise ValueError(f'{split}: missing columns: {sorted(miss)}')
    if expected and len(df)!=EXPECTED[split]:
        raise ValueError(f'{split} unexpected records {len(df)} (expected {EXPECTED[split]})')
    if not set(df.split.astype(str))=={split}:
        raise ValueError(f'{split}: split label mismatch {df.split.value_counts().to_dict()}')
    if df[RK].duplicated().any():
        raise ValueError(f'{split}: duplicate representation/repetition keys')
    numeric=['best','budget','dimension','nfe','normalized_gap','repetition','source_scale','target','strength']
    if not np.isfinite(df[numeric].to_numpy(dtype=float)).all():
        raise ValueError(f'{split}: nonfinite numeric data')
    if (df.source_scale<=0).any() or (df.nfe>df.budget).any() or (df.nfe<=0).any():
        raise ValueError(f'{split}: invalid source_scale or evaluation counts')
    gap=np.maximum(df.best,0)/df.source_scale
    residual=np.max(np.abs(gap-df.normalized_gap))
    if residual>1e-8: raise ValueError(f'{split}: stored normalized gap inconsistent: {residual}')
    if not np.allclose(df.target/df.source_scale,0.01,atol=1e-9,rtol=1e-6):
        raise ValueError(f'{split}: target not consistently 1% of source scale')
    count=df.groupby(RK,dropna=False).size()
    if len(count)!=len(df): raise ValueError('duplicate keys')
    # Strict identity: exactly 8 independent repetition records per source/algorithm.
    identity=df[df.pattern=='identity']
    reps=identity.groupby(['base_id','algorithm']).size()
    if len(reps)==0 or not reps.eq(8).all():
        raise ValueError(f'{split}: expected exactly 8 identity repetitions per source/algorithm')
    repids=identity.groupby(['base_id','algorithm']).repetition.nunique()
    if not repids.eq(8).all(): raise ValueError('Repeated identity repetition indices')
    per_src=identity.groupby('base_id').algorithm.nunique()
    if not per_src.eq(4).all(): raise ValueError('Expected four algorithms per source')
    return {'split':split,'records':len(df),'sources':int(df.base_id.nunique()),
            'representations':int(df[['base_id','pattern','geometry_seed','strength']].drop_duplicates().shape[0]),
            'max_gap_reconstruction_error':float(residual),
            'early_stop_fraction':float((df.nfe<df.budget).mean()),
            'seed_labels':int(df.base_id.map(seed_from_id).nunique())}

def bootstrap_mean(v, groups=None, n=2000, seed=101):
    rng=np.random.default_rng(seed)
    a=np.asarray(v,float)
    if groups is None: groups=np.arange(len(a))
    groups=np.asarray(groups)
    u,inv=np.unique(groups,return_inverse=True)
    means=np.zeros(len(u)); weights=np.zeros(len(u))
    for i in range(len(u)):
        vv=a[inv==i]; means[i]=vv.mean(); weights[i]=len(vv)
    if len(u)<2:return (float(np.mean(a)),np.nan,np.nan)
    inds=rng.integers(0,len(u),(n,len(u)))
    # Equal source weight within a cluster; cluster size itself may differ.
    stats=np.sum(means[inds]*weights[inds],axis=1)/np.sum(weights[inds],axis=1)
    return (float(a.mean()),float(np.quantile(stats,.025)),float(np.quantile(stats,.975)))

def difficulty(df,out):
    idf=df[df.pattern=='identity'].copy()
    idf['success']=idf.best<=idf.target+1e-12
    idf['score']=np.log10(1+idf.normalized_gap.clip(lower=0))
    source=idf.groupby(['split','base_id','family','dimension','algorithm'],as_index=False).agg(
        target_success=('success','mean'),median_gap=('normalized_gap','median'),
        mean_gap=('normalized_gap','mean'),mean_score=('score','mean'),
        n=('best','size'),early_fraction=('early','mean'))
    source['seed_label']=source.base_id.map(seed_from_id)
    source['regime']=np.select([source.target_success>=.95,source.target_success<=.05],
        ['easy_at_target','hard_at_target'],default='intermediate_at_target')
    save(source,out/'identity_source_difficulty.csv')
    family=source.groupby(['split','family','dimension','algorithm'],as_index=False).agg(
        n_sources=('base_id','nunique'),target_success=('target_success','mean'),
        median_source_gap=('median_gap','median'),mean_score=('mean_score','mean'),
        early_fraction=('early_fraction','mean'),
        hard_share=('regime',lambda s:float((s=='hard_at_target').mean())),
        intermediate_share=('regime',lambda s:float((s=='intermediate_at_target').mean())),
        easy_share=('regime',lambda s:float((s=='easy_at_target').mean())))
    save(family,out/'difficulty_by_family_dimension_algorithm.csv')
    overall=source.groupby(['split','family'],as_index=False).agg(
        n_source_algorithm_units=('base_id','size'),
        target_success=('target_success','mean'),mean_gap=('mean_gap','mean'),
        hard_share=('regime',lambda s:float((s=='hard_at_target').mean())),
        intermediate_share=('regime',lambda s:float((s=='intermediate_at_target').mean())),
        easy_share=('regime',lambda s:float((s=='easy_at_target').mean())))
    save(overall,out/'difficulty_family_overview.csv')
    # Exploratory multi-target attained-by-termination sensitivity; NOT a fixed full-budget analysis.
    targets=[1e-4,1e-3,1e-2,1e-1]
    rows=[]
    for t in targets:
        p=idf.assign(attained=idf.best/idf.source_scale<=t+1e-12)
        r=p.groupby(['split','family','dimension','algorithm'],as_index=False).agg(
            attained_by_termination=('attained','mean'),
            stopped_before_full_budget=('nfe',lambda _:np.nan))
        r['threshold_over_source_scale']=t
        r['n_rows']=p.groupby(['split','family','dimension','algorithm']).size().values
        r['early_stop_fraction']=p.groupby(['split','family','dimension','algorithm']).apply(
            lambda x:float((x.nfe<x.budget).mean()),include_groups=False).values
        r.drop(columns='stopped_before_full_budget',inplace=True)
        rows.append(r)
    save(pd.concat(rows,ignore_index=True),out/'multitarget_attainment_exploratory.csv')
    # Source-level optimizer discriminability, no transformation confounding.
    pivot=source.pivot_table(index=['split','base_id','family','dimension'],columns='algorithm',
                             values='mean_score',aggfunc='first')
    spread=pivot.max(axis=1)-pivot.min(axis=1)
    spr=spread.rename('algorithm_score_spread').reset_index()
    save(spr,out/'optimizer_discrimination_per_source.csv')
    agg=spr.groupby(['split','family','dimension'],as_index=False).agg(
        sources=('base_id','nunique'),median_score_spread=('algorithm_score_spread','median'),
        mean_score_spread=('algorithm_score_spread','mean'))
    save(agg,out/'optimizer_discrimination_by_family.csv')
    return source,overall

def representation(df,out):
    df=df.copy()
    df['score']=np.log10(1+df.normalized_gap.clip(lower=0))
    identity=df[df.pattern=='identity'][K+['score','normalized_gap','random_seed']].rename(
        columns={'score':'id_score','normalized_gap':'id_gap','random_seed':'id_random_seed'})
    t=df[df.pattern!='identity'].merge(identity,on=K,how='left',validate='many_to_one')
    if t.id_score.isna().any():raise ValueError('Missing paired identity')
    if not (t.random_seed.astype(str)==t.id_random_seed.astype(str)).all():
        raise ValueError('Random seeds differ between matched identity and transformed runs')
    t['delta']=t.score-t.id_score
    t['abs_delta']=t.delta.abs()
    t['delta_gap']=t.normalized_gap-t.id_gap
    save(t[['split','base_id','family','dimension','algorithm','repetition','pattern',
            'geometry_seed','strength','delta','abs_delta','delta_gap','id_score','id_gap']],
         out/'matched_representation_repetition_effects.csv')
    # Average 8 stochastic repetitions BEFORE measuring a representation-level change.
    r=t.groupby(['split','base_id','family','dimension','algorithm',
                 'pattern','geometry_seed','strength'],as_index=False).agg(
        delta=('delta','mean'),mean_gap_delta=('delta_gap','mean'),
        seed_difference_sd=('delta','std'),identity_score=('id_score','mean'),
        transformed_score=('score','mean'),n_reps=('delta','size'))
    if not r.n_reps.eq(8).all():raise ValueError('Expected 8 repetitions per representation/algorithm')
    r['abs_delta']=r.delta.abs()
    save(r,out/'representation_effects_by_source.csv')
    v=r.groupby(['split','base_id','family','dimension','algorithm'],as_index=False).agg(
        mean_directional=('delta','mean'),mean_absolute=('abs_delta','mean'),
        mean_identity_score=('identity_score','mean'),
        max_absolute=('abs_delta','max'),n_representations=('delta','size'))
    # Bounded descriptive baseline-relative number, with explicit floor; NOT a scale-invariant effect.
    for floor in (0.001,0.01):
        v[f'abs_over_identity_with_floor_{str(floor).replace(".","p")}']=\
            v.mean_absolute/np.maximum(v.mean_identity_score,floor)
    save(v,out/'representation_sensitivity_per_source_algorithm.csv')
    groups=[]
    for (split,fam,d,alg),g in v.groupby(['split','family','dimension','algorithm']):
        srmean,lo,hi=bootstrap_mean(g.mean_absolute.to_numpy(),n=1000)
        groups.append({'split':split,'family':fam,'dimension':d,'algorithm':alg,
                       'n_sources':len(g),'mean_absolute':srmean,'CI_source_lo':lo,'CI_source_hi':hi,
                       'mean_directional':g.mean_directional.mean(),
                       'mean_identity_score':g.mean_identity_score.mean()})
    save(pd.DataFrame(groups),out/'representation_sensitivity_stratified.csv')
    # Matched-strength comparison in SAME source, geometry seed, pattern, algorithm and repetition.
    a=r[np.isclose(r.strength,.8)].copy()
    b=r[np.isclose(r.strength,1.4)].copy()
    keys=['split','base_id','family','dimension','algorithm','pattern','geometry_seed']
    pairs=a[keys+['delta','abs_delta']].merge(
        b[keys+['delta','abs_delta']],on=keys,suffixes=('_08','_14'),how='inner',validate='one_to_one')
    pairs['strength_signed_change']=pairs.delta_14-pairs.delta_08
    pairs['strength_abs_change']=pairs.abs_delta_14-pairs.abs_delta_08
    save(pairs,out/'matched_strength_pairs.csv')
    s=pairs.groupby(['split','base_id','family','dimension','algorithm','pattern'],as_index=False).agg(
        signed_change=('strength_signed_change','mean'),
        absolute_change=('strength_abs_change','mean'),
        n_geometries=('geometry_seed','size'))
    save(s,out/'strength_change_per_source.csv')
    sums=s.groupby(['split','family','dimension','algorithm','pattern'],as_index=False).agg(
        sources=('base_id','nunique'),
        signed_mean=('signed_change','mean'),
        absolute_mean=('absolute_change','mean'),
        fraction_abs_increase=('absolute_change',lambda x:float((x>0).mean())))
    save(sums,out/'strength_change_stratified.csv')
    # Exploratory source- and seed-label-resampled uncertainty, pooled within source and algorithm.
    cluster=[]
    for (split,alg),g in v.groupby(['split','algorithm']):
        seeds=g.base_id.map(seed_from_id).values
        for label,values in [('signed',g.mean_directional.values),('magnitude',g.mean_absolute.values)]:
            mean,lo,hi=bootstrap_mean(values,n=2000)
            m2,l2,h2=bootstrap_mean(values,seeds,n=2000)
            cluster.append({'split':split,'algorithm':alg,'measure':label,
                'n_sources':len(g),'n_seed_labels':len(np.unique(seeds)),
                'mean':mean,'source_CI_lo':lo,'source_CI_hi':hi,
                'seed_label_CI_lo':l2,'seed_label_CI_hi':h2})
    save(pd.DataFrame(cluster),out/'source_and_seed_label_uncertainty_exploratory.csv')
    return v,s

def parse_checkpoints(df,out):
    # Checkpoint values can represent only observed performance: do not forward-fill after early stopping.
    items=[]; bad=0; stop_missing=0
    fracs=(.1,.25,.5,1.)
    for row in df.itertuples(index=False):
        try:
            cps=json.loads(row.checkpoints) if isinstance(row.checkpoints,str) else row.checkpoints
            if not isinstance(cps,list):raise ValueError('not a list')
            p={int(float(k)):float(v) for k,v in cps}
        except (TypeError,ValueError,KeyError):
            bad+=1; continue
        for f in fracs:
            fe=round(float(row.budget)*f)
            if fe>row.nfe+1e-9:
                stop_missing+=1;continue
            if fe not in p:
                # Do not interpolate or fabricate unrecorded checkpoints.
                continue
            items.append({'split':row.split,'base_id':row.base_id,'family':row.family,
                          'dimension':row.dimension,'algorithm':row.algorithm,
                          'pattern':row.pattern,'geometry_seed':row.geometry_seed,
                          'strength':row.strength,'repetition':row.repetition,
                          'fraction_budget':f,'fe':fe,
                          'checkpoint_gap':max(0.,p[fe])/row.source_scale})
    if not items:
        (out/'anytime_status.json').write_text(json.dumps({'status':'NO_USABLE_CHECKPOINTS','bad_json':bad},indent=2))
        return
    c=pd.DataFrame(items)
    if c.duplicated(RK+['fraction_budget']).any():raise ValueError('Duplicate checkpoint keys')
    # Equalizer explicitly measures whether early-stopping leaves a selective subset.
    counts=df.groupby(['split','family','dimension','algorithm'],as_index=False).size().rename(columns={'size':'total_rows'})
    c['identity']=np.where(c.pattern=='identity','identity','transformed')
    totals=df.assign(identity=np.where(df.pattern=='identity','identity','transformed')).groupby(
        ['split','family','dimension','algorithm','identity'],as_index=False).size().rename(columns={'size':'total_rows'})
    summary=c.groupby(['split','family','dimension','algorithm','identity','fraction_budget'],as_index=False).agg(
        observed_rows=('checkpoint_gap','size'),mean_observed_gap=('checkpoint_gap','mean'),
        median_observed_gap=('checkpoint_gap','median'))
    summary=summary.merge(totals,on=['split','family','dimension','algorithm','identity'],validate='many_to_one')
    summary['coverage']=summary.observed_rows/summary.total_rows
    save(summary,out/'anytime_observed_conditional_with_coverage.csv')
    # Side-by-side paired effects only when both identity and transformed checkpoint were recorded.
    base=c[c.identity=='identity'][K+['fraction_budget','checkpoint_gap']].rename(
        columns={'checkpoint_gap':'id_checkpoint_gap'})
    tc=c[c.identity!='identity'].merge(base,on=K+['fraction_budget'],validate='many_to_one')
    tc['delta_log_gap']=np.log10(1+tc.checkpoint_gap)-np.log10(1+tc.id_checkpoint_gap)
    source=tc.groupby(['split','base_id','family','dimension','algorithm','fraction_budget'],as_index=False).agg(
        observed_matched_pairs=('delta_log_gap','size'),mean_paired_effect=('delta_log_gap','mean'),
        mean_absolute_representation_effect=('delta_log_gap',lambda x:float(np.mean(np.abs(x)))))
    save(source,out/'anytime_paired_source_descriptive.csv')
    (out/'anytime_status.json').write_text(json.dumps({'status':'COMPLETED','bad_checkpoint_rows':bad,
        'observed_checkpoint_rows':len(c),'post_early_stop_checkpoints_excluded':stop_missing,
        'interpretation':'Only observed checkpoints; coverage varies after early stopping. Conditional curves are not unbiased fixed-budget comparisons.'},indent=2)+'\n')

def plot_results(out):
    overview=pd.read_csv(out/'difficulty_family_overview.csv')
    piv=overview.pivot(index='family',columns='split',values='target_success')
    ax=piv.plot(kind='bar',figsize=(9,4))
    ax.set_ylabel('Identity-representation target success')
    ax.set_ylim(0,1.02)
    ax.set_xlabel('Physical source family')
    ax.legend(loc='best')
    plt.xticks(rotation=25,ha='right');plt.tight_layout();plt.savefig(out/'figures'/'identity_success_by_family.png',dpi=180);plt.close()
    v=pd.read_csv(out/'representation_sensitivity_stratified.csv')
    tmp=v.groupby(['split','family'],as_index=False).mean_absolute.mean()
    piv=tmp.pivot(index='family',columns='split',values='mean_absolute')
    ax=piv.plot(kind='bar',figsize=(9,4))
    ax.set_ylabel('Mean absolute paired log-gap effect')
    ax.set_xlabel('Family (descriptive; baseline difficulty varies)')
    plt.xticks(rotation=25,ha='right');plt.tight_layout();plt.savefig(out/'figures'/'representation_magnitude_by_family.png',dpi=180);plt.close()
    x=pd.read_csv(out/'strength_change_stratified.csv')
    if not x.empty:
        g=x.groupby(['split','pattern'],as_index=False).absolute_mean.mean()
        piv=g.pivot(index='pattern',columns='split',values='absolute_mean')
        ax=piv.plot(kind='bar',figsize=(7,4))
        ax.axhline(0,lw=1,linestyle='--',color='gray')
        ax.set_ylabel('Strength 1.4 minus 0.8: absolute-effect change')
        ax.set_xlabel('Transformation pattern (exploratory)')
        plt.xticks(rotation=0);plt.tight_layout();plt.savefig(out/'figures'/'matched_strength_effect.png',dpi=180);plt.close()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--project',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--allow-nonstandard-counts',action='store_true',help='Only for unit tests')
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)  # NEVER overwrite an analysis
    (a.out/'figures').mkdir()
    inputs={}
    frames=[];checks=[]
    for split,run in [('design','native_v23_opt_design_01'),('heldout','native_v23_opt_heldout_01')]:
        path=a.project/'results'/run/'merged'/'results.csv'
        if not path.is_file():raise FileNotFoundError(path)
        df=pd.read_csv(path)
        info=validate(df,split,not a.allow_nonstandard_counts)
        checks.append(info)
        inputs[run]={'file':str(path),'sha256':sha256(path),'records':len(df)}
        frames.append(df)
    df=pd.concat(frames,ignore_index=True)
    design=set(df.loc[df.split=='design','base_id'])
    held=set(df.loc[df.split=='heldout','base_id'])
    if design & held:raise ValueError('Design/heldout physical sources overlap')
    source,overall=difficulty(df,a.out)
    representation(df,a.out)
    parse_checkpoints(df,a.out)
    plot_results(a.out)
    report={'status':'COMPLETED','generated_utc':datetime.now(timezone.utc).isoformat(),
        'inputs':inputs,'validation':checks,'methodological_limits':[
        'Original source optimum and invertibility require separate source-code certification.',
        'Easy/hard regime is conditional on this optimizer panel, 200D budget and 1% success target.',
        'Multitarget attainment is by observed termination; early-stopped runs are censored for stricter targets.',
        'Anytime checkpoints after early stopping are not filled or treated as failures.',
        'Numeric seed-label bootstrap is a sensitivity analysis, not proof of dependence.',
        'Transformation strength effects are observational matched contrasts, not proven monotonic control.',
        'No external BBOB or GNBG comparison has been conducted.'
        ]}
    (a.out/'COMPLETED.json').write_text(json.dumps(report,indent=2)+'\n')
    overview_txt=overall.to_string(index=False)
    doc='''# PHYBORA — Difficulty-regime and diagnostic audit\n\n'''
    doc+='This is a full-scale **descriptive** reuse of completed design and held-out optimizer records, not new function evaluations.\n\n'
    doc+='## Family-level regime overview (identity representation only)\n\n````\n'+overview_txt+'\n````\n\n'
    doc+='## Reading the results\n\n'
    doc+='- The original success target is best <= 0.01 × source_scale; target difficulty is budget- and algorithm-dependent.\n'
    doc+='- Identity-based regimes remove representation-count imbalance across D=2/5/10.\n'
    doc+='- Matched transformations and strength comparisons retain source, representation geometry and algorithm pairing.\n'
    doc+='- Bootstrap source and numeric seed-label intervals are **exploratory**, especially with eight held-out seed labels.\n'
    doc+='- Multitarget and anytime estimates have right-censoring/early stopping caveats.\n'
    doc+='- Existing information-based prediction failures do not invalidate generator diagnostics.\n'
    doc+='- Before publication, verify objective optimum, feasible-domain equivalence, generator parameter control and seeding from original code.\n\n'
    doc+='See the individual CSVs for the complete family/dimension/algorithm-specific evidence and the figures directory.\n'
    (a.out/'REPORT.md').write_text(doc)
    print(json.dumps({'status':'COMPLETED','output':str(a.out),'records':len(df),'source_count':len(design)+len(held),
                      'figures':len(list((a.out/'figures').glob('*.png')))},indent=2))

if __name__=='__main__': main()
