#!/usr/bin/env python3
"""PHYBORA / Native v2.3 independent integrated Stage D, source-clustered analysis.
Inputs are verified Native v2.3 merged CSVs in a user-supplied project directory.
Does NOT execute objective functions or optimizers. No file deletion.
"""
from __future__ import annotations
import argparse, hashlib, json, math, warnings
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

EXPECTED = {
    'native_v23_info_design_01': (11160, 180),
    'native_v23_opt_design_01': (59520, 180),
    'native_v23_opt_heldout_01': (39680, 120),
}
REQ_OPT = ['base_id','family','dimension','algorithm','pattern','geometry_seed','strength',
           'repetition','random_seed','best','target','source_scale','budget','nfe',
           'normalized_gap','checkpoints']
REQ_INFO = ['base_id','family','dimension','pattern','geometry_seed','strength','model',
            'training_fe','nrmse_squared','spearman','proposal_regret','source_scale']
REP = ['base_id','family','dimension','pattern','geometry_seed','strength']
SOURCE = ['base_id','family','dimension']
SEED=230416

def filehash(path:Path):
    h=hashlib.sha256()
    with path.open('rb') as fh:
        for piece in iter(lambda:fh.read(4*1024*1024),b''): h.update(piece)
    return h.hexdigest()

def dump(obj,path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,sort_keys=True,default=lambda x: x.item() if isinstance(x,np.generic) else str(x))+'\n')

def write(df,path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path,index=False,float_format='%.11g')

def canonicalize(df):
    df=df.copy()
    df['base_id']=df.base_id.astype(str)
    for c in ['family','pattern']:
        df[c]=df[c].astype(str)
    df['dimension']=pd.to_numeric(df.dimension,errors='raise').astype('int64')
    for c in ['geometry_seed','strength']:
        # Canonical keys make literal 1, 1.0 and 1.000000 equivalent.
        v=pd.to_numeric(df[c],errors='coerce')
        orig=df[c].astype('string')
        df[c]=[('NA' if pd.isna(b) else format(float(b),'.12g')) if pd.notna(b) or pd.isna(a) else str(a)
               for a,b in zip(orig,v)]
    return df

def check_schema(df,fields,label):
    missing=sorted(set(fields)-set(df.columns))
    if missing: raise ValueError(f'{label} missing required columns: {missing}')

def load_one(root,run_id,fields,manifest):
    path=root/'results'/run_id/'merged'/'results.csv'
    summary=root/'results'/run_id/'merged'/'summary.json'
    if not path.is_file() or not summary.is_file():raise FileNotFoundError(f'Incomplete merged input: {run_id}')
    df=pd.read_csv(path,low_memory=False)
    check_schema(df,fields,run_id)
    df=canonicalize(df)
    v=json.loads(summary.read_text())
    expected_rows,expected_sources=EXPECTED[run_id]
    if len(df)!=expected_rows or df.base_id.nunique()!=expected_sources:
        raise ValueError(f'{run_id}: expected ({expected_rows},{expected_sources}) rows/sources, got ({len(df)},{df.base_id.nunique()})')
    if int(v['records'])!=len(df) or int(v['unique_native_sources'])!=df.base_id.nunique():
        raise ValueError(f'{run_id}: merged summary disagree with CSV')
    h=filehash(path)
    manifest[run_id]={'results_csv':str(path),'results_csv_sha256':h,'summary_json_sha256':filehash(summary),
                      'summary_merged_sha256':v.get('merged_sha256'),
                      'summary_hash_equals_csv_hash':h==v.get('merged_sha256'),
                      'rows':len(df),'unique_sources':df.base_id.nunique(),
                      'merged_summary':v}
    return df

def check_data(info,design,heldout,out):
    log={}
    info_s=set(info.base_id); design_s=set(design.base_id); heldout_s=set(heldout.base_id)
    if info_s != design_s:raise ValueError('Stage B sources != Stage C design sources')
    if design_s.intersection(heldout_s):raise ValueError('Design/heldout physical sources overlap')
    for label,d in [('design',design),('heldout',heldout)]:
        for c in ['normalized_gap','nfe','budget','source_scale','best','target']:
            d[c]=pd.to_numeric(d[c],errors='raise')
        d['repetition']=pd.to_numeric(d.repetition,errors='raise').astype(int)
        if (d[['normalized_gap','nfe','budget','source_scale','best','target']].isna().any().any()):
            raise ValueError(f'{label}: missing numeric optimizer values')
        if not np.isfinite(d[['normalized_gap','nfe','budget','source_scale','best','target']].to_numpy()).all():
            raise ValueError(f'{label}: nonfinite optimizer values')
        if (d.source_scale<=0).any():raise ValueError(f'{label}: nonpositive source_scale')
        if (d.nfe<0).any() or (d.nfe > d.budget).any():raise ValueError(f'{label}: invalid nfe/budget')
        if (d.normalized_gap< -1e-8).any():raise ValueError(f'{label}: substantially negative gap')
        if 'split' in d and not (d['split'].astype(str)==label).all():
            raise ValueError(f'{label}: split labels disagree with input run')
        if set(d.algorithm.astype(str).unique()) != {'random','es','de','cma'}:
            raise ValueError(f'{label}: expected exactly random, es, de, cma')
        if (d.duplicated(REP+['algorithm','repetition'])).any():
            raise ValueError(f'{label}: duplicate optimizer representation-algorithm-repetition')
        per_rep=d.groupby(REP+['algorithm'],dropna=False).agg(reps=('repetition','nunique'),
            rows=('repetition','size')).reset_index()
        if not ((per_rep.reps==8)&(per_rep.rows==8)).all():
            write(per_rep.loc[(per_rep.reps!=8)|(per_rep.rows!=8)],out/f'{label}_replication_violations.csv')
            raise ValueError(f'{label}: expected exactly 8 replicates per representation/algorithm')
        identity=d[d.pattern=='identity']
        idcount=identity.groupby(['base_id','algorithm','repetition'],dropna=False).size()
        if (idcount!=1).any() or len(idcount)!=len(d.base_id.unique())*4*8:
            raise ValueError(f'{label}: expected one identity per source/algorithm/repetition')
        budget_mismatch=(np.abs(d.budget-200*d.dimension)>1e-8)
        # Native v2.3 fullscale_jobs.py stores max(result.best, 0) / source_scale.
        # `target` is a success threshold, NOT the mathematical optimum.
        expected_gap=np.maximum(d.best,0)/d.source_scale
        residual=np.abs(expected_gap-d.normalized_gap)
        if not np.allclose(expected_gap.to_numpy(), d.normalized_gap.to_numpy(),
                           rtol=1e-10, atol=1e-10):
            raise ValueError(f'{label}: stored normalized_gap disagrees with the implemented Native v2.3 definition')
        target_ratio=d.target/d.source_scale
        log[label]={
            'n_sources':len(set(d.base_id)), 'n_rows':len(d),
            'n_representations':len(d[REP].drop_duplicates()),
            'n_algorithms':d.algorithm.nunique(),
            'replicates_per_representation':8,
            'nfe_over_budget_violations':int((d.nfe>d.budget).sum()),
            'budget_not_200_times_dimension':int(budget_mismatch.sum()),
            'nfe_less_than_budget_fraction':float(np.mean(d.nfe<d.budget)),
            'normalized_gap_definition':'max(best,0)/source_scale',
            'target_definition':'optimizer success threshold (not mathematical optimum)',
            'normalized_gap_formula_mae_diagnostic':float(np.mean(residual)),
            'normalized_gap_formula_max_abs_diff_diagnostic':float(np.max(residual)),
            'normalized_gap_formula_fraction_over_1e_minus_6':float(np.mean(residual>1e-6)),
            'target_over_source_scale_min':float(target_ratio.min()),
            'target_over_source_scale_max':float(target_ratio.max()),
            'target_success_fraction':float(np.mean(d.best<=d.target)),
            'near_zero_normalized_gap_fraction':float(np.mean(d.normalized_gap<=1e-8)),
            'n_identity_rows':len(identity),
            'source_counts_by_family':{str(k):int(v) for k,v in d[SOURCE].drop_duplicates().family.value_counts().items()},
            'source_counts_by_dimension':{str(k):int(v) for k,v in d[SOURCE].drop_duplicates().dimension.value_counts().items()},
        }
    if 'split' in info and not (info['split'].astype(str)=='design').all():
        raise ValueError('Information data contain non-design split labels')
    info['training_fe']=pd.to_numeric(info.training_fe,errors='raise').astype(int)
    for c in ['nrmse_squared','spearman','proposal_regret','source_scale']:
        info[c]=pd.to_numeric(info[c],errors='raise')
    if info[REQ_INFO[8:]].isna().any().any() or (info.source_scale<=0).any():
        raise ValueError('Invalid information values')
    if not np.isfinite(info[REQ_INFO[8:]].to_numpy(dtype=float)).all():
        raise ValueError('Nonfinite information measurements')
    if info.duplicated(REP+['model','training_fe']).any():
        raise ValueError('Duplicate Stage B representation-model-budget')
    counts=info.groupby(REP,dropna=False).size()
    if not (counts==6).all():raise ValueError('Each information representation must have 6 model/budget records')
    log['info']={'n_rows':len(info),'sources':len(info_s),'n_representations':len(counts),
                 'n_design_overlap':len(info_s&design_s),'heldout_info_available':False,
                 'models':sorted(info.model.unique().tolist()),
                 'training_budgets':sorted(int(i) for i in info.training_fe.unique())}
    dump(log,out/'data_quality_protocol_audit.json')
    return log

def paired_scores(df):
    df=df.copy()
    df['algorithm']=df.algorithm.astype(str)
    df['score']=np.log10(1+np.maximum(df.normalized_gap.to_numpy(dtype=float),0))
    identity=df.loc[df.pattern=='identity',['base_id','algorithm','repetition','score','normalized_gap','random_seed']].copy()
    identity=identity.rename(columns={'score':'identity_score','normalized_gap':'identity_gap','random_seed':'identity_random_seed'})
    pairs=df.merge(identity,on=['base_id','algorithm','repetition'],validate='many_to_one',how='left')
    if pairs.identity_score.isna().any(): raise ValueError('Missing source-matched identity scores')
    pairs['delta_score']=pairs.score-pairs.identity_score
    pairs['delta_gap']=pairs.normalized_gap-pairs.identity_gap
    pairs['identical_random_seed']=pairs.random_seed.astype(str)==pairs.identity_random_seed.astype(str)
    # Stage-C common-random-numbers are not assumed if random seeds differ.
    pairs['target_success']=(pairs.best<=pairs.target).astype(float)
    pairs['near_zero_normalized_gap']=(pairs.normalized_gap<=1e-8).astype(float)
    reps=pairs.groupby(REP+['algorithm'],dropna=False).agg(
        mean_score=('score','mean'),identity_mean_score=('identity_score','mean'),
        delta_score=('delta_score','mean'),delta_gap=('delta_gap','mean'),
        mean_gap=('normalized_gap','mean'),n_repetitions=('repetition','size'),
        common_seed_fraction=('identical_random_seed','mean'),
        target_success_fraction=('target_success','mean'),
        near_zero_gap_fraction=('near_zero_normalized_gap','mean')).reset_index()
    if not (reps.n_repetitions==8).all():raise ValueError('Incorrect seeds per representation')
    return pairs,reps

def deterministic_seed(label):
    return int.from_bytes(hashlib.sha256((str(SEED)+label).encode()).digest()[:8],'big')

def bootstrap_vals(values,label,nboot=2000):
    y=np.asarray(values,dtype=float)
    y=y[np.isfinite(y)]
    if len(y)==0:return [np.nan,np.nan]
    if len(y)==1:return [float(y[0]),float(y[0])]
    rng=np.random.default_rng(deterministic_seed(label))
    samples=rng.integers(0,len(y),size=(nboot,len(y)))
    avgs=y[samples].mean(axis=1)
    return np.quantile(avgs,[.025,.975]).tolist()

def summarize_effects(reps,split,out,nboot):
    non=reps[reps.pattern!='identity']
    # Primary unit is one source x algorithm: average across that source's representations.
    per_source=non.groupby(SOURCE+['algorithm'],dropna=False).agg(
        delta_score=('delta_score','mean'),
        median_delta_score=('delta_score','median'),
        mean_abs_delta_score=('delta_score',lambda x:float(np.mean(np.abs(x)))),
        max_abs_delta_score=('delta_score',lambda x:float(np.max(np.abs(x)))),
        n_alternate_representations=('delta_score','size')).reset_index()
    write(per_source,out/f'{split}_per_source_algorithm_effects.csv')
    rows=[]
    for algorithm,sub in per_source.groupby('algorithm'):
        y=sub.delta_score.to_numpy()
        lo,hi=bootstrap_vals(y,f'{split}-{algorithm}',nboot)
        try:p=float(stats.wilcoxon(y,zero_method='wilcox').pvalue) if np.any(y!=0) else 1.0
        except ValueError:p=np.nan
        rows.append(dict(split=split,algorithm=algorithm,sources=len(y),mean_delta_score=float(y.mean()),
                         median_delta_score=float(np.median(y)),ci95_lo=lo,ci95_hi=hi,
                         mean_absolute_change=float(sub.mean_abs_delta_score.mean()),
                         source_fraction_positive=float(np.mean(y>0)),
                         source_fraction_negative=float(np.mean(y<0)),
                         exploratory_wilcoxon_p=p))
    summary=pd.DataFrame(rows)
    write(summary,out/f'{split}_primary_source_clustered_effects.csv')
    gr=[]
    for key,sub in per_source.groupby(['family','dimension','algorithm']):
        y=sub.delta_score.to_numpy()
        lo,hi=bootstrap_vals(y,f'{split}-{key}',nboot)
        gr.append(dict(zip(['family','dimension','algorithm'],key),split=split,sources=len(y),
                    mean_delta_score=float(y.mean()),median_delta_score=float(np.median(y)),
                    ci95_lo=lo,ci95_hi=hi,
                    source_fraction_positive=float(np.mean(y>0))))
    by_family=pd.DataFrame(gr)
    write(by_family,out/f'{split}_source_clustered_family_dimension_effects.csv')
    by_pattern=non.groupby(['family','dimension','algorithm','pattern','strength'],dropna=False).agg(
        n_sources=('base_id','nunique'),mean_delta_score=('delta_score','mean'),
        median_delta_score=('delta_score','median')).reset_index()
    write(by_pattern,out/f'{split}_pattern_strength_effects_descriptive.csv')
    return per_source,summary,by_family

def ranking_analysis(reps,split,out):
    eps_values=[0.01,0.03,0.05,0.10]
    pivot=reps.pivot_table(index=REP,columns='algorithm',values='mean_score',aggfunc='first').reset_index()
    algos=sorted(reps.algorithm.unique().tolist())
    iden=pivot[pivot.pattern=='identity']
    if iden.base_id.duplicated().any():raise ValueError('Duplicate source identity in ranking table')
    iden=iden[['base_id']+algos].rename(columns={a:f'id_{a}' for a in algos})
    pv=pivot.merge(iden,on='base_id',validate='many_to_one')
    pv=pv[pv.pattern!='identity'].copy()
    rows=[]
    for aidx, a in enumerate(algos):
        for b in algos[aidx+1:]:
            source_delta=pv[a]-pv[b]
            id_delta=pv[f'id_{a}']-pv[f'id_{b}']
            for eps in eps_values:
                baseline_sign=np.where(abs(id_delta)>eps,np.sign(id_delta),0)
                current_sign=np.where(abs(source_delta)>eps,np.sign(source_delta),0)
                valid=(baseline_sign!=0)&(current_sign!=0)
                rr=pd.DataFrame({'base_id':pv.base_id.values,'algorithm_a':a,'algorithm_b':b,
                    'threshold':eps,'reversal':(baseline_sign*current_sign==-1),
                    'comparable':valid,'tied_or_ambiguous':~valid})
                rows.append(rr)
    allpairs=pd.concat(rows,ignore_index=True)
    result=[]
    for eps,sub in allpairs.groupby('threshold'):
        per_src=sub.groupby('base_id').agg(reversals=('reversal','sum'),
                        comparable=('comparable','sum'),total=('reversal','size')).reset_index()
        # Ineligible/tied are not counted as reversals, and denominator is explicit.
        per_src['source_reversal_rate']=np.where(per_src.comparable>0,
                                 per_src.reversals/per_src.comparable,np.nan)
        write(per_src,out/f'{split}_reversal_by_source_eps_{eps:.2f}.csv')
        values=per_src.source_reversal_rate.dropna().to_numpy()
        lo,hi=bootstrap_vals(values,f'reversal-{split}-{eps}',2000)
        result.append({'split':split,'practical_tie_epsilon':float(eps),
                  'total_source_rep_algorithm_pair_cases':int(sub.shape[0]),
                  'fully_comparable_cases':int(sub.comparable.sum()),
                  'observed_reversals':int(sub.reversal.sum()),
                  'pooled_case_reversal_fraction':float(sub.reversal.sum()/max(1,sub.comparable.sum())),
                  'mean_source_reversal_rate':float(np.mean(values)) if len(values) else np.nan,
                  'source_clustered_ci95_lo':lo,'source_clustered_ci95_hi':hi,
                  'sources_with_comparable_pairs':len(values),
                  'ambiguous_fraction':float(sub.tied_or_ambiguous.mean())})
    outdf=pd.DataFrame(result)
    write(outdf,out/f'{split}_ranking_reversal_threshold_sensitivity.csv')
    return outdf

def info_features(info,opt_rep,out):
    identity=info[info.pattern=='identity'][['base_id','model','training_fe',
          'nrmse_squared','spearman','proposal_regret','source_scale']].copy()
    if identity.duplicated(['base_id','model','training_fe']).any():
        raise ValueError('Information identity control must be unique')
    identity=identity.rename(columns={c:f'id_{c}' for c in ['nrmse_squared','spearman','proposal_regret','source_scale']})
    paired=info.merge(identity,on=['base_id','model','training_fe'],how='left',validate='many_to_one')
    if paired.id_nrmse_squared.isna().any():raise ValueError('Missing information identity controls')
    paired['delta_nrmse_squared']=paired.nrmse_squared-paired.id_nrmse_squared
    paired['delta_rank_loss']=paired.id_spearman-paired.spearman
    paired['delta_proposal_regret_scaled']=(paired.proposal_regret-paired.id_proposal_regret)/paired.source_scale
    paired=paired[paired.pattern!='identity'].copy()
    pairs=pd.melt(paired,id_vars=REP+['model','training_fe'],
       value_vars=['delta_nrmse_squared','delta_rank_loss','delta_proposal_regret_scaled'],
       var_name='feature',value_name='value')
    pairs['column']=pairs['feature']+'__'+pairs.model.astype(str)+'__'+pairs.training_fe.astype(str)
    features=pairs.pivot_table(index=REP,columns='column',values='value',aggfunc='first').reset_index()
    features.columns.name=None
    opt=opt_rep[opt_rep.pattern!='identity'].copy()
    merged=opt.merge(features,on=REP,how='left',validate='many_to_one',indicator=True)
    info_cols=[c for c in features if c not in REP]
    coverage={'n_optimizer_representation_algorithm_units':len(opt),
              'n_matched':int((merged._merge=='both').sum()),
              'fraction_matched':float(np.mean(merged._merge=='both')),
              'n_information_feature_columns':len(info_cols)}
    dump(coverage,out/'information_optimization_join_coverage.json')
    if coverage['fraction_matched']<0.99:
        write(merged[merged._merge!='both'][REP+['algorithm']],out/'unmatched_information_optimizer_keys.csv')
        raise ValueError('Information/optimizer representation join below 99%')
    merged=merged.drop(columns='_merge')
    # Overall and source-specific rank correlations are exploratory associations, not causal identification.
    correlations=[]
    for alg,group in merged.groupby('algorithm'):
        for feature in info_cols:
            valid=group[[feature,'delta_score']].replace([np.inf,-np.inf],np.nan).dropna()
            if len(valid)>3 and valid[feature].nunique()>1 and valid.delta_score.nunique()>1:
                rho,p=stats.spearmanr(valid[feature],valid.delta_score)
            else:rho,p=np.nan,np.nan
            correlations.append(dict(algorithm=alg,feature=feature,units=len(valid),
                                  spearman_rho=rho,exploratory_p=p))
    corr=pd.DataFrame(correlations)
    write(corr,out/'information_optimization_exploratory_correlations.csv')
    return merged,info_cols,coverage

def design_matrix(data,cat_cols,num_cols,columns=None):
    cat=pd.get_dummies(data[cat_cols].astype(str),dtype=float,columns=cat_cols)
    numeric=data[num_cols].apply(pd.to_numeric,errors='coerce').astype(float).reset_index(drop=True)
    mat=pd.concat([cat.reset_index(drop=True),numeric],axis=1)
    if columns is not None:mat=mat.reindex(columns=columns,fill_value=0.)
    mat=mat.replace([np.inf,-np.inf],np.nan)
    return mat

def ridge_predict(train,test,y,lam=10.0,weights=None):
    train=np.asarray(train,dtype=float);test=np.asarray(test,dtype=float)
    means=np.nanmean(train,axis=0)
    means[~np.isfinite(means)]=0.
    train=np.where(np.isfinite(train),train,means)
    test=np.where(np.isfinite(test),test,means)
    sd=np.std(train,axis=0)
    sd[(~np.isfinite(sd))|(sd<1e-10)]=1.
    a=(train-means)/sd;b=(test-means)/sd
    a=np.c_[np.ones(len(a)),a]
    b=np.c_[np.ones(len(b)),b]
    if weights is None: weights=np.ones(len(a),dtype=float)
    weights=np.asarray(weights,dtype=float)
    if (weights<=0).any() or len(weights)!=len(a):
        raise ValueError('Invalid source-balancing fit weights')
    # Each independent physical source carries equal aggregate training weight.
    sw=np.sqrt(weights)
    aw=a*sw[:,None]
    gram=aw.T@aw
    reg=np.eye(gram.shape[0])*lam
    reg[0,0]=0.
    coef=np.linalg.solve(gram+reg,aw.T@(np.asarray(y,dtype=float)*sw))
    return b@coef

def score_predictions(y,yp,sources):
    z=pd.DataFrame({'base_id':np.asarray(sources),'y':np.asarray(y),'yp':np.asarray(yp)})
    z['sq']=(z.y-z.yp)**2
    per=z.groupby('base_id').agg(mse=('sq','mean'),target_mean=('y','mean')).reset_index()
    mse=float(per.mse.mean())
    # Source-weighted target variance (each physical source same weight).
    global_mean=float(per.target_mean.mean())
    vari=z.assign(sq=(z.y-global_mean)**2).groupby('base_id').sq.mean().mean()
    return {'sources':len(per),'observations':len(z),'source_weighted_rmse':float(np.sqrt(mse)),
            'source_weighted_r2':float(1-mse/vari) if vari>1e-16 else None}

def comparison_ci(y,pred_a,pred_b,sources,label):
    # Positive improvement: pred_b has lower source-averaged MSE than pred_a.
    z=pd.DataFrame({'source':np.asarray(sources),
        'mse_a':(np.asarray(y)-np.asarray(pred_a))**2,
        'mse_b':(np.asarray(y)-np.asarray(pred_b))**2})
    per=z.groupby('source').agg(mse_a=('mse_a','mean'),mse_b=('mse_b','mean'))
    improvement=(per.mse_a-per.mse_b).to_numpy()
    lo,hi=bootstrap_vals(improvement,label,2000)
    return {'sources':len(improvement), 'mean_source_mse_improvement':float(improvement.mean()),
            'source_clustered_ci95_lo':float(lo),'source_clustered_ci95_hi':float(hi),
            'fraction_sources_improved':float(np.mean(improvement>0))}

def predictive_tests(design_rep,holdout_rep,info_join,info_cols,out):
    cat=['family','algorithm','pattern']
    num=['dimension','strength']
    # source-matched transformed rows, not identity controls.
    des=design_rep[design_rep.pattern!='identity'].copy().reset_index(drop=True)
    hol=holdout_rep[holdout_rep.pattern!='identity'].copy().reset_index(drop=True)
    # Encoding vocabulary comes strictly from the design split; unseen heldout
    # categories do not influence feature definition or model selection.
    struct_design=design_matrix(des,cat,num).reset_index(drop=True)
    struct_heldout=design_matrix(hol,cat,num,columns=struct_design.columns).reset_index(drop=True)
    # Physical source IDs must not be used as a predictor.
    y=des.delta_score.to_numpy(float)
    yh=hol.delta_score.to_numpy(float)
    src=des.base_id.astype(str).to_numpy()
    unique=np.unique(src)
    rng=np.random.default_rng(SEED)
    shuffled=rng.permutation(unique)
    source_to_fold={s:i%5 for i,s in enumerate(shuffled)}
    folds=np.array([source_to_fold[s] for s in src])
    pred_struct=np.zeros(len(des))
    pred_info=np.zeros(len(des))
    pred_mean=np.zeros(len(des))
    fit_weights=1/des.groupby('base_id').base_id.transform('size').to_numpy(dtype=float)
    # align mechanism data by explicit keys (not row position).
    im=info_join[REP+['algorithm']+info_cols].copy()
    joined=des.merge(im,on=REP+['algorithm'],how='left',validate='one_to_one')
    if len(joined)!=len(des):raise ValueError('Mechanism merge changed row count')
    for key in REP+['algorithm']:
        if not des[key].reset_index(drop=True).equals(joined[key].reset_index(drop=True)):
            raise ValueError('Mechanism merge order/keys failed')
    inf=joined[info_cols].apply(pd.to_numeric,errors='coerce').reset_index(drop=True)
    withinfo=pd.concat([struct_design,inf],axis=1)
    for fold in range(5):
        tr=folds!=fold;te=~tr
        pred_struct[te]=ridge_predict(struct_design.loc[tr].values,struct_design.loc[te].values,y[tr],weights=fit_weights[tr])
        pred_info[te]=ridge_predict(withinfo.loc[tr].values,withinfo.loc[te].values,y[tr],weights=fit_weights[tr])
        pred_mean[te]=float(np.average(y[tr],weights=fit_weights[tr]))
    cv={'source_grouped_5fold':{
        'zero_change_baseline':score_predictions(y,np.zeros(len(y)),src),
        'constant_mean':score_predictions(y,pred_mean,src),
        'structural_only':score_predictions(y,pred_struct,src),
        'structural_plus_stage_b_information':score_predictions(y,pred_info,src),
        'information_increment_over_structural':comparison_ci(y,pred_struct,pred_info,src,'info-increment-design'),
        'interpretation':'Exploratory design-source CV only, not information-based held-out confirmation; fixed ridge lambda 10, source-balanced fitting.'}}
    write(pd.DataFrame({'base_id':src,'algorithm':des.algorithm,'actual_delta':y,
              'source_fold':folds,'pred_structural':pred_struct,'pred_plus_information':pred_info}),
          out/'design_source_grouped_prediction_cv.csv')
    # Frozen structural prediction from design to entirely unseen heldout physical sources.
    prediction=ridge_predict(struct_design.values,struct_heldout.values,y,weights=fit_weights)
    baseline=np.full(len(hol),float(np.average(y,weights=fit_weights)))
    cv['design_to_heldout_structural_prediction']={
          'zero_change_baseline':score_predictions(yh,np.zeros(len(yh)),hol.base_id),
          'constant_training_mean':score_predictions(yh,baseline,hol.base_id),
          'structural_model_trained_on_design':score_predictions(yh,prediction,hol.base_id),
          'improvement_over_constant_mean':comparison_ci(yh,baseline,prediction,hol.base_id,'heldout-pred-vs-mean'),
          'improvement_over_zero_change':comparison_ci(yh,np.zeros(len(yh)),prediction,hol.base_id,'heldout-pred-vs-zero'),
          'note':'Only structural predictors transfer; Stage B information features are unavailable on heldout sources.'}
    write(hol[REP+['algorithm','delta_score']].assign(predicted_structural=prediction),
          out/'heldout_structural_predictions.csv')
    dump(cv,out/'predictive_generalization_results.json')
    return cv

def draw_figures(des,hol,primary,out,mechanism=None):
    figdir=out/'figures';figdir.mkdir(exist_ok=True)
    fig,ax=plt.subplots(figsize=(8,4.5))
    for split,arr in [('design',des),('heldout',hol)]:
        points=arr.groupby('algorithm').delta_score.agg(['mean','median']).reset_index()
        ax.plot(points.algorithm,points['mean'],'o-',label=split)
    ax.axhline(0,color='gray',linewidth=0.8)
    ax.set_ylabel('Source-averaged transformed minus identity log-gap')
    ax.set_xlabel('Optimizer');ax.set_title('Representation effect (equal-weight physical sources)')
    ax.legend();fig.tight_layout();fig.savefig(figdir/'source_average_representation_effects.png',dpi=200);plt.close(fig)
    fam=pd.concat([des.assign(split='design'),hol.assign(split='heldout')])
    heat=fam.pivot_table(index=['family','algorithm'],columns='split',values='delta_score',aggfunc='mean')
    fig,ax=plt.subplots(figsize=(7,7))
    vals=heat.to_numpy(float);bound=np.nanmax(np.abs(vals));bound=bound if bound>1e-12 else 1
    im=ax.imshow(vals,aspect='auto',cmap='coolwarm',vmin=-bound,vmax=bound)
    ax.set_yticks(range(len(heat)));ax.set_yticklabels([f'{a}: {b}' for a,b in heat.index],fontsize=8)
    ax.set_xticks(range(len(heat.columns)));ax.set_xticklabels(heat.columns)
    ax.set_title('Representation effects by family and optimizer')
    fig.colorbar(im,ax=ax,label='Mean paired log-gap change',shrink=.75)
    fig.tight_layout();fig.savefig(figdir/'family_optimizer_heldout_heatmap.png',dpi=200);plt.close(fig)
    if mechanism is not None:
        feature='delta_nrmse_squared__knn__128'
        if feature in mechanism and mechanism[feature].notna().any():
            sample=mechanism.sample(n=min(3500,len(mechanism)),random_state=SEED)
            fig,ax=plt.subplots(figsize=(7,5))
            for algo, g in sample.groupby('algorithm'):
                ax.scatter(g[feature],g.delta_score,s=9,alpha=.22,label=algo)
            ax.axhline(0,color='gray',linewidth=.8)
            ax.set_xlabel('Paired Stage B kNN squared-NRMSE change (128 FE)')
            ax.set_ylabel('Paired Stage C optimization log-gap change')
            ax.legend(markerscale=2);fig.tight_layout()
            fig.savefig(figdir/'information_optimization_exploratory_scatter.png',dpi=200)
            plt.close(fig)

def write_report(out,manifest,audit,primary,rankings,predict,coverage):
    des=primary[primary.split=='design'];hol=primary[primary.split=='heldout']
    # FDR across 8 principal algorithm/split exploratory contrasts.
    tmp=primary.copy();p=tmp.exploratory_wilcoxon_p.astype(float)
    mask=p.notna()
    pvals=p[mask].to_numpy();order=np.argsort(pvals);adjusted=np.empty(len(pvals))
    if len(pvals):
        sortedp=pvals[order];qm=np.minimum.accumulate((sortedp*len(pvals)/np.arange(1,len(pvals)+1))[::-1])[::-1]
        adjusted[order]=np.minimum(1,qm)
    tmp['exploratory_bh_q']=np.nan
    tmp.loc[mask,'exploratory_bh_q']=adjusted
    write(tmp,out/'primary_effects_exploratory_fdr.csv')
    s=['# PHYBORA — Integrated scientific analysis',
       '',f'Generated UTC: {datetime.now(timezone.utc).isoformat()}', '',
       '## Scope and replication unit','',
       'All 99,200 optimization records (59,520 design + 39,680 heldout), and all 11,160 Stage B information records.',
       'Independent physical source (`base_id`) is the statistical unit; optimization repetitions and representations are repeated observations.',
       'Primary metric: log10(1 + max(normalized_gap, 0)); positive transformed-minus-identity effect means worse optimization.',
       'Native v2.3 stores normalized_gap = max(best,0)/source_scale. The separate `target` field is a success cutoff, not the known optimum; target-based success is best <= target.',
       'The normalized gap is measured from the known zero optimum, while target success is evaluated against the specified threshold.','',
       '## Full-scale primary result (per source then across sources)','',
       '| Split | Optimizer | Sources | Mean paired effect | 95% source-bootstrap CI | Exploratory BH q |',
       '|---|---|---:|---:|---|---:|']
    for _,r in tmp.sort_values(['split','algorithm']).iterrows():
        s.append(f"| {r['split']} | {r['algorithm']} | {int(r['sources'])} | {r['mean_delta_score']:.6g} | [{r['ci95_lo']:.6g}, {r['ci95_hi']:.6g}] | {r['exploratory_bh_q']:.3g} |")
    s.extend(['','## Practical-tie-aware algorithm conclusion sensitivity','','| Split | epsilon | Reversals / comparable cases | Mean source reversal rate |',
       '|---|---:|---:|---:|'])
    for _,r in rankings.sort_values(['split','practical_tie_epsilon']).iterrows():
        s.append(f"| {r['split']} | {r['practical_tie_epsilon']:.2f} | {int(r['observed_reversals'])} / {int(r['fully_comparable_cases'])} | {r['mean_source_reversal_rate']:.4g} |")
    s.extend(['','## Predictive tests','',
        'The 180-source design is used for 5-fold source-grouped cross-validation of structural-only vs structural-plus-information models.',
        'The 120-source heldout test evaluates a frozen structural-only model: heldout information measurements were not supplied.',
        'A better design CV result for information features is not proof of causal mechanism or heldout information-feature generalization.','',
        '```json',json.dumps(predict,indent=2),'```','',
        '## Audit caveats and remaining checks','',
        '- The generator and transformations are **not** mathematically certified solely from aggregate CSVs. Inspect source code and exact transformations separately for equivalence, invariants, and domain mappings.',
        '- The original Stage B audit is independent, but this script is a new independent re-analysis of Stage C data, not independent reproduction of each optimization trajectory.',
        '- Contrast p-values are exploratory; BH is reported to avoid unadjusted mass-testing, not as a substitute for prespecified primary hypotheses.',
        '- `checkpoints` are retained in input; convergence trace parsing is separately inspected, not fabricated when schema is unknown.',
        '- Source-clustered bootstrap assumes distinct physical sources are independent within each split. Confirm how the original generator seeded source clusters.',
        '- Representation differences can reflect optimizer coordinate invariance, boundary treatment and sampling conventions; causal mechanism claims need explicit controls.',
        '- The heldout information-accessibility study is unavailable, so the Stage B information predictor cannot be confirmatorily tested on the 120 heldout sources.',
        '- The project\'s existing `fullscale_analyze.py` and Stage B independent audit remain useful triangulation references.',
        '', '## Files','',
        'See `input_manifest.json`, `data_quality_protocol_audit.json`, `primary_effects_exploratory_fdr.csv`, the source-level effect tables,',
        'ranking-reversal sensitivity tables, `information_optimization_join_coverage.json`, `predictive_generalization_results.json`, and figures.',
        ''])
    (out/'SCIENTIFIC_REPORT.md').write_text('\n'.join(s))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--bootstrap',type=int,default=2000)
    args=p.parse_args()
    if args.bootstrap<200:raise ValueError('Bootstrap replicates should be >= 200')
    root=args.project.resolve();out=args.out.resolve()
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f'Output directory is not empty: {out}')
    out.mkdir(parents=True,exist_ok=True)
    manifest={'project_root':str(root),'script_sha256':filehash(Path(__file__)),
              'analysis_utc':datetime.now(timezone.utc).isoformat(),
              'bootstrap_replicates':args.bootstrap,'runs':{}}
    print('Reading all verified source data',flush=True)
    info=load_one(root,'native_v23_info_design_01',REQ_INFO,manifest['runs'])
    des=load_one(root,'native_v23_opt_design_01',REQ_OPT,manifest['runs'])
    hol=load_one(root,'native_v23_opt_heldout_01',REQ_OPT,manifest['runs'])
    write(pd.concat([info[REP].drop_duplicates().assign(split='info_design'),
                     des[REP].drop_duplicates().assign(split='opt_design'),
                     hol[REP].drop_duplicates().assign(split='opt_heldout')]),out/'representation_inventory.csv')
    print('Checking source separation, budget/replication and optimizer result validity',flush=True)
    audit=check_data(info,des,hol,out)
    # Diagnostic checkpoint format examples only; do not misinterpret raw lists.
    checkpoint_examples={run: {'first_values':df.checkpoints.astype(str).head(3).tolist(),
        'value_type_counts':{str(k):int(v) for k,v in df.checkpoints.map(type).map(lambda t:t.__name__).value_counts().items()}}
        for run,df in [('design',des),('heldout',hol)]}
    dump(checkpoint_examples,out/'checkpoint_format_examples.json')
    source_d=des[SOURCE].drop_duplicates().assign(split='design')
    source_h=hol[SOURCE].drop_duplicates().assign(split='heldout')
    write(pd.concat([source_d,source_h]),out/'source_split_inventory.csv')
    allprimary=[];allrank=[];per={};reps={}
    for label,data in [('design',des),('heldout',hol)]:
        print(f'Paired full-scale optimization analysis for {label}: {len(data)} records',flush=True)
        pairs,rr=paired_scores(data)
        reps[label]=rr
        write(rr,out/f'{label}_representation_algorithm_effects.csv')
        per[label],summary,_=summarize_effects(rr,label,out,args.bootstrap)
        allprimary.append(summary)
        allrank.append(ranking_analysis(rr,label,out))
    primary=pd.concat(allprimary,ignore_index=True)
    rankings=pd.concat(allrank,ignore_index=True)
    print('Joining full Stage B information to matched Stage C design representations',flush=True)
    join,cols,coverage=info_features(info,reps['design'],out)
    print('Performing source-grouped predictive CV and frozen heldout structural test',flush=True)
    predictive=predictive_tests(reps['design'],reps['heldout'],join,cols,out)
    print('Generating publication-facing figures and full report',flush=True)
    draw_figures(per['design'],per['heldout'],primary,out,join)
    write_report(out,manifest,audit,primary,rankings,predictive,coverage)
    dump(manifest,out/'input_manifest.json')
    done={'result':'COMPLETED','stage':'PHYBORA Native v2.3 integrated analysis',
          'design_optimization_records':len(des),'heldout_optimization_records':len(hol),
          'information_records':len(info),'design_sources':des.base_id.nunique(),
          'heldout_sources':hol.base_id.nunique(),'primary_metric':'log10(1+max(normalized_gap,0))',
          'metric_definitions':'normalized_gap=max(best,0)/source_scale; target_success=(best<=target)',
          'input_sha256':{k:v['results_csv_sha256'] for k,v in manifest['runs'].items()}}
    dump(done,out/'COMPLETED.json')
    print(json.dumps(done,indent=2),flush=True)
    print('Scientific report:',out/'SCIENTIFIC_REPORT.md',flush=True)

if __name__=='__main__':
    main()
