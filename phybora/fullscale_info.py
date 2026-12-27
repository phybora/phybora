"""Budget-controlled spatial-accessibility diagnostics; no claim of intrinsic MI loss."""
import numpy as np
from scipy.spatial import cKDTree
from scipy.stats import spearmanr

def _features(x):
    x=np.asarray(x,float); n,d=x.shape
    cols=[np.ones(n),*list(x.T)]
    for i in range(d):
        for j in range(i,d):cols.append(x[:,i]*x[:,j])
    return np.stack(cols,axis=1)

def _predict(model, trainx, trainy, queryx):
    if model=='knn':
        tree=cKDTree(trainx); k=min(5,len(trainx))
        _,idx=tree.query(queryx,k=k)
        if k==1:return trainy[np.asarray(idx).reshape(-1)]
        return np.mean(trainy[idx],axis=1)
    if model=='quadratic_ridge':
        X=_features(trainx);Z=_features(queryx)
        xm=np.mean(trainy);ym=trainy-xm
        # Regularized primal/dual ridge, deterministic and numerically stable.
        lam=1e-3*max(1.,float(np.var(ym)))
        if X.shape[1]<=X.shape[0]:
            mat=X.T@X+lam*np.eye(X.shape[1]);w=np.linalg.solve(mat,X.T@ym)
        else:
            mat=X@X.T+lam*np.eye(X.shape[0]);w=X.T@np.linalg.solve(mat,ym)
        return Z@w+xm
    raise ValueError(model)

def run_information(instance, seed, budgets=(32,128,512), validation_n=128,
                    candidates_n=128, models=('knn','quadratic_ridge'), scale=1.):
    """Training observations are nested; test/candidate evaluations are offline diagnostics.

    Extra candidate query is counted separately at B+1. Validation/candidate
    scores must never be used to tune model hyperparameters.
    """
    rng=np.random.default_rng(int(seed));d=instance.dimension
    budgets=sorted(set(int(v) for v in budgets));mx=max(budgets)
    trainx=rng.uniform(-1,1,(mx,d));valx=rng.uniform(-1,1,(validation_n,d))
    cands=rng.uniform(-1,1,(candidates_n,d))
    trainy=np.asarray(instance(trainx));valy=np.asarray(instance(valx))
    candy=np.asarray(instance(cands))
    output=[];scale=max(1e-10,float(scale))
    for B in budgets:
        for name in models:
            prediction=np.asarray(_predict(name,trainx[:B],trainy[:B],valx))
            qpred=np.asarray(_predict(name,trainx[:B],trainy[:B],cands))
            selection=int(np.argmin(qpred))
            corr=float(spearmanr(valy,prediction).statistic)
            if not np.isfinite(corr):corr=0.
            mse=float(np.mean((prediction-valy)**2)/scale**2)
            proposal=float(candy[selection]);best=float(min(trainy[:B]))
            output.append({'model':name,'training_fe':B,'extra_proposal_fe':1,
                           'offline_validation_fe':validation_n,
                           'offline_candidate_assessment_fe':candidates_n,
                           'nrmse_squared':mse,'spearman':corr,
                           'best_training':best,'proposed_value':proposal,
                           'best_after_proposal':min(best,proposal),
                           'proposal_regret':max(0.,proposal),
                           'post_proposal_regret':max(0.,min(best,proposal))})
    return output
