"""Synthetic end-to-end compatibility test for the published v2.3 CSV schema/counts.
Creates temporary fake data only (not scientific results); not part of original experimental analyses.
Usage: python tests/smoke_stage_d_synthetic.py
"""
from pathlib import Path
import tempfile, subprocess, sys, json, hashlib
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parents[1] / 'analysis'

def make(root):
    rng=np.random.default_rng(45)
    allopt={'native_v23_opt_design_01':[],'native_v23_opt_heldout_01':[]}
    info=[]
    families=['disordered_field','elastic_network','landau_transition','morse_multiwell','pinned_lattice']
    for i in range(300):
        split='design' if i<180 else 'heldout'
        run='native_v23_opt_design_01' if i<180 else 'native_v23_opt_heldout_01'
        # 60/120 design, 40/80 heldout sources use 5/13 representations respectively.
        ix=i if i<180 else i-180
        nrep=5 if ix%3==0 else 13
        src=f'src_{i:04d}';fam=families[i%5];dim=[2,5,10,20][i%4]
        reprs=[('identity',0,0)] + [('rotation' if j%2 else 'shear',j%3+1,j/10) for j in range(1,nrep)]
        baseline={}
        for algo in ['random','es','de','cma']:
            for seed in range(8):
                baseline[(algo,seed)]=float(rng.uniform(.05,.9))
        for pattern,geom,strength in reprs:
            fbase=dict(base_id=src,family=fam,dimension=dim,pattern=pattern,
                       geometry_seed=geom,strength=strength,split=split)
            for algo in ['random','es','de','cma']:
                for seed in range(8):
                    gap=max(0.0001,baseline[(algo,seed)]+(0 if pattern=='identity' else (strength*.03+rng.normal(0,.02))))
                    allopt[run].append(dict(**fbase,algorithm=algo,repetition=seed,random_seed=1000+seed,
                      best=gap,source_scale=1.0,target=.01,budget=200*dim,nfe=200*dim,
                      normalized_gap=gap,early=False,hit_fe=np.nan,checkpoints='[]'))
            if split=='design':
                for model in ['knn','quadratic_ridge']:
                    for b in [32,128,512]:
                        info.append(dict(**fbase,model=model,training_fe=b,nrmse_squared=float(.2+b**-.5+strength*.01),
                          spearman=float(.7-strength*.02),proposal_regret=float(.3+strength*.02),
                          source_scale=1.0,best_after_proposal=0.,best_training=0.,extra_proposal_fe=0,
                          offline_candidate_assessment_fe=0,offline_validation_fe=0,post_proposal_regret=.2,
                          proposed_value=.2))
    allopt['native_v23_info_design_01']=info
    for name, rows in allopt.items():
        o=root/'results'/name/'merged';o.mkdir(parents=True)
        d=pd.DataFrame(rows);d.to_csv(o/'results.csv',index=False)
        summary={'records':len(d),'unique_native_sources':d.base_id.nunique(),
                 'merged_sha256':hashlib.sha256((o/'results.csv').read_bytes()).hexdigest()}
        (o/'summary.json').write_text(json.dumps(summary))

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        make(root)
        output=root/'independent_stage_d'
        cmd=[sys.executable,str(HERE/'full_stage_d.py'),'--project',str(root),'--out',str(output),'--bootstrap','200']
        print('TEST:', ' '.join(cmd),flush=True)
        subprocess.run(cmd,check=True)
        completed=json.loads((output/'COMPLETED.json').read_text())
        assert completed['design_optimization_records']==59520
        assert completed['heldout_optimization_records']==39680
        assert completed['information_records']==11160
        assert (output/'SCIENTIFIC_REPORT.md').is_file()
        assert (output/'design_source_grouped_prediction_cv.csv').is_file()
        audit=json.loads((output/'data_quality_protocol_audit.json').read_text())
        assert audit['design']['normalized_gap_formula_max_abs_diff_diagnostic'] < 1e-10
        assert audit['heldout']['normalized_gap_formula_max_abs_diff_diagnostic'] < 1e-10
        assert 'target_success_fraction' in audit['design']
        rr=pd.read_csv(output/'design_representation_algorithm_effects.csv')
        assert 'target_success_fraction' in rr.columns and 'near_zero_gap_fraction' in rr.columns
        print('PASS: Full-scale synthetic fixture end to end, corrected gap and success definitions',flush=True)
if __name__=='__main__':main()
