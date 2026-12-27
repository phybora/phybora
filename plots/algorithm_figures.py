"""Visualizations from immutable Native v2.3 aggregate diagnostic CSVs."""
from pathlib import Path
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
R=Path(__file__).resolve().parents[1]/'data'/'aggregated'
O=Path(__file__).resolve().parents[1]/'figures'
fs=['morse_multiwell','landau_transition','elastic_network','disordered_field','pinned_lattice']
fn=['Sextic multiwell','Landau transition','Elastic network','Disordered field','Pinned lattice']
algs=['cma','de','es','random'];an=['CMA-ES','DE','ES','Random']
d=pd.read_csv(R/'difficulty_by_family_dimension_algorithm.csv')
d=d[d.split=='heldout']
fig,axs=plt.subplots(1,3,figsize=(11.7,3.25),layout='constrained')
for ax,dim in zip(axs,[2,5,10]):
 t=np.array([[100*d[(d.family==f)&(d.dimension==dim)&(d.algorithm==a)].target_success.iloc[0] for a in algs] for f in fs])
 im=ax.imshow(t,origin='upper',vmin=0,vmax=100,cmap='viridis',aspect='auto')
 ax.set_title(f'$D={dim}$',fontsize=10)
 ax.set_xticks(range(4),an,fontsize=8)
 ax.set_yticks(range(5),fn if dim==2 else ['']*5,fontsize=8)
 for i in range(5):
  for j in range(4):
   ax.text(j,i,f'{t[i,j]:.0f}',ha='center',va='center',fontsize=8,color='white' if t[i,j]<56 else 'black')
 ax.tick_params(axis='both',length=0)
cb=fig.colorbar(im,ax=axs,shrink=.8,pad=.015);cb.set_label(r'Success at $g\leq 0.01$ (%)',fontsize=8)
fig.savefig(O/'algorithm_family_dimension_heldout.pdf',bbox_inches='tight',pad_inches=.05)
fig.savefig(O/'algorithm_family_dimension_heldout.png',dpi=180,bbox_inches='tight',pad_inches=.05)
plt.close(fig)

# observed checkpoints have full coverage for selected D10 identity subsets
q=pd.read_csv(R/'anytime_observed_conditional_with_coverage.csv')
fig,axs=plt.subplots(1,2,figsize=(9.6,3.05),layout='constrained')
for ax,fam,title in zip(axs,['disordered_field','pinned_lattice'],['Disordered field ($D=10$)','Pinned lattice ($D=10$)']):
 for alg,lab in zip(algs,an):
  x=q[(q.split=='heldout')&(q.family==fam)&(q.dimension==10)&(q.identity=='identity')&(q.algorithm==alg)].sort_values('fraction_budget')
  assert len(x)==4 and x.coverage.min()>=.999
  ax.plot(2000*x.fraction_budget,x.mean_observed_gap,label=lab,linewidth=1.6,marker='o',markersize=3)
 ax.set_title(title,fontsize=9);ax.set_xlabel('Function evaluations',fontsize=8);ax.set_ylabel('Mean normalized gap $g$',fontsize=8)
 ax.tick_params(labelsize=7);ax.grid(alpha=.2)
axs[1].legend(fontsize=7,loc='upper right',frameon=False)
fig.savefig(O/'anytime_two_difficult_regimes.pdf',bbox_inches='tight',pad_inches=.05)
fig.savefig(O/'anytime_two_difficult_regimes.png',dpi=180,bbox_inches='tight',pad_inches=.05)
plt.close(fig)
print('Saved algorithm family-dimensional heatmap and budget-resolved held-out convergence figures')
