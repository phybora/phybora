#!/usr/bin/env python3
"""Descriptive science reports, not hypothesis discovery or confirmatory p-values."""
import argparse,json,os,sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
def data(run,stage):
    if run is None:return None
    p=ROOT/'results'/run/'merged'/'results.csv'
    s=ROOT/'results'/run/'merged'/'summary.json'
    if not p.exists() or not s.exists():raise RuntimeError(f'Missing verified {stage} merge: {run}')
    meta=json.loads(s.read_text())
    if meta['stage']!=stage:raise RuntimeError(f'Stage mismatch for {run}')
    return pd.read_csv(p)
def outcsv(df,path):
    df.to_csv(path,index=False)
def summarize(qual,info,opt,out):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f'Output directory is not empty: {out}')
    out.mkdir(exist_ok=True,parents=True)
    report={'qualification':None,'information':None,'optimization':None,'notes':['Descriptive validation only; physical sources are independent sampling units.',
        'Information results quantify fixed-model/policy accessibility, not intrinsic entropy or Shannon information loss.',
        'The heldout split is not inspected until explicitly requested.']}
    if qual is not None:
        if (qual['determinant_error']>1e-3).any() or (qual['minimizer_error']>1e-8).any():
            raise RuntimeError('Invalid qualifications detected')
        stats=qual.groupby(['family','dimension','pattern'],dropna=False).agg(
            count=('rms_displacement','size'),
            rms_mean=('rms_displacement','mean'),
            rms_max=('rms_displacement','max'),
            active_mean=('activity_rate','mean'),
            jac_ratio_mean=('jacobian_singular_ratio','mean'),
            origin_median=('origin_value','median'),
            inverse_max=('inverse_error','max'),
            determinant_max=('determinant_error','max')).reset_index()
        outcsv(stats,out/'coverage_summary.csv')
        report['qualification']={'representations':len(qual),'bases':int(qual.base_id.nunique()),
               'determinant_max':float(qual.determinant_error.max()),
               'inverse_max':float(qual.inverse_error.max()),
               'rms_min':float(qual.rms_displacement.min()),
               'rms_max':float(qual.rms_displacement.max())}
    if info is not None:
        # Each physical base gets equal weight in this descriptively pooled view.
        st=info.groupby(['base_id','family','dimension','pattern','model','training_fe'],dropna=False).agg(
              mse=('nrmse_squared','mean'),rho=('spearman','mean'),
              regret=('post_proposal_regret','mean')).reset_index()
        st2=st.groupby(['family','dimension','pattern','model','training_fe'],dropna=False).agg(
              sources=('base_id','nunique'),mean_mse=('mse','mean'),mean_spearman=('rho','mean'),
              mean_regret=('regret','mean')).reset_index()
        outcsv(st2,out/'learnability_by_family.csv')
        report['information']={'model_budget_records':len(info), 'bases':int(info.base_id.nunique())}
    if opt is not None:
        avg=opt.groupby(['base_id','family','dimension','algorithm','pattern','geometry_seed','strength'],dropna=False).agg(
               gap=('normalized_gap','mean'),
               hit_rate=('hit_fe',lambda v:float(v.notna().mean())),
               nfe=('nfe','mean')).reset_index()
        ident=avg[avg.pattern=='identity'][['base_id','algorithm','gap']].rename(columns={'gap':'identity_gap'})
        delta=avg.merge(ident,on=['base_id','algorithm'],how='left',validate='many_to_one')
        if delta.identity_gap.isna().any():raise RuntimeError('Missing identity comparisons')
        delta['paired_log_gap_change']=np.log10(1+delta.gap)-np.log10(1+delta.identity_gap)
        outcsv(delta,out/'source_paired_representation_changes.csv')
        per_source=delta.groupby(['base_id','family','dimension','algorithm','pattern'],dropna=False).agg(
            paired_mean=('paired_log_gap_change','mean')).reset_index()
        summary=per_source.groupby(['family','dimension','algorithm','pattern'],dropna=False).agg(
            sources=('base_id','nunique'),mean_paired=('paired_mean','mean'),
            median_paired=('paired_mean','median')).reset_index()
        outcsv(summary,out/'algorithm_sensitivity_by_family.csv')
        # Practical-tie aware algorithm conclusion stability. Aggregate stochastic
        # repetitions FIRST, never regard 8 seeds as 8 independent sources.
        opt2=opt.copy()
        opt2['score']=np.log10(1+np.maximum(opt2.normalized_gap,0))
        means=opt2.groupby(['base_id','algorithm','pattern','geometry_seed','strength'],dropna=False).agg(
            score=('score','mean')).reset_index()
        pv=means.pivot_table(index=['base_id','pattern','geometry_seed','strength'],
            columns='algorithm',values='score').reset_index()
        algorithms=sorted(opt.algorithm.unique())
        eps=.03
        comparisons=[]
        for base, group in pv.groupby('base_id'):
            ident=group.loc[group.pattern=='identity']
            if len(ident)!=1:raise RuntimeError('Expected exactly one identity per source')
            row0=ident.iloc[0]
            for i,a in enumerate(algorithms):
                for b in algorithms[i+1:]:
                    if a not in pv.columns or b not in pv.columns:continue
                    if pd.isna(row0[a]) or pd.isna(row0[b]):continue
                    initial=float(row0[a]-row0[b])
                    baseline_sign=int(np.sign(initial)) if abs(initial)>eps else 0
                    for _,row in group.iterrows():
                        if pd.isna(row[a]) or pd.isna(row[b]):continue
                        delta=float(row[a]-row[b])
                        observed_sign=int(np.sign(delta)) if abs(delta)>eps else 0
                        comparisons.append({'base_id':base,'algorithm_a':a,'algorithm_b':b,
                            'pattern':row['pattern'],'geometry_seed':row['geometry_seed'],
                            'strength':row['strength'],
                            'baseline_difference':initial,'difference':delta,
                            'baseline_sign':baseline_sign,'observed_sign':observed_sign,
                            'nontrivial_reversal':bool(baseline_sign*observed_sign==-1),
                            'ambiguous_tie':bool(observed_sign==0 or baseline_sign==0)})
        comparisons=pd.DataFrame(comparisons)
        if len(comparisons):
            outcsv(comparisons,out/'pairwise_algorithm_conclusions.csv')
            source_agg=comparisons.groupby(['base_id','algorithm_a','algorithm_b'],dropna=False).agg(
                reversals=('nontrivial_reversal','sum'),
                comparisons=('nontrivial_reversal','size'),
                ambiguous=('ambiguous_tie','sum')).reset_index()
            outcsv(source_agg,out/'source_level_reversal_counts.csv')
        report['optimization']={'optimizer_runs':len(opt),'actual_optimizer_evaluations':int(opt.nfe.sum()),
            'base_sources':int(opt.base_id.nunique()),'early_stop_fraction':float((opt.nfe<opt.budget).mean()),
            'pairwise_reversals':int(comparisons.nontrivial_reversal.sum()) if len(comparisons) else 0,
            'pairwise_comparisons':len(comparisons),'practical_tie_tolerance_log10_1p':eps}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--qualify-run');p.add_argument('--information-run');p.add_argument('--optimization-run')
    p.add_argument('--out',default='results/fullscale_analysis')
    a=p.parse_args()
    if not any((a.qualify_run,a.information_run,a.optimization_run)):
        p.error('At least one run is required')
    summarize(data(a.qualify_run,'qualify'),data(a.information_run,'information'),
              data(a.optimization_run,'optimization'),ROOT/a.out)
