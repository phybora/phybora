"""Reproduce one source-level figure from the immutable aggregated v2.3 data."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from pathlib import Path
root=Path(__file__).resolve().parents[1]
p=root/'data/aggregated/identity_source_difficulty.csv'
d=pd.read_csv(p)
d=d[d.split.eq('heldout')]
# pool 4 reference algorithms within the physical source, NOT 32 pseudoreplicate trials.
s=d.groupby(['base_id','family','dimension'],as_index=False).mean_gap.mean()
order=['morse_multiwell','landau_transition','elastic_network','disordered_field','pinned_lattice']
labels=['Sextic\nmultiwell','Landau\ntransition','Elastic\nnetwork','Disordered\nfield','Pinned\nlattice']
fig,ax=plt.subplots(figsize=(6.9,3.3))
vals=[np.log10(s.loc[s.family.eq(f),'mean_gap'].clip(lower=1e-12)) for f in order]
ax.boxplot(vals,positions=np.arange(1,6),widths=.48,showfliers=False,whis=(0,100),patch_artist=False)
markers={2:'o',5:'^',10:'s'}
for i,f in enumerate(order,1):
    t=s[s.family.eq(f)].sort_values(['dimension','base_id'])
    for dim,m in markers.items():
        x=t[t.dimension.eq(dim)]
        rng=np.random.default_rng(12345+i*10+dim)
        dx=rng.uniform(-.20,.20,len(x))
        ax.scatter(i+dx,np.log10(x.mean_gap.clip(lower=1e-12)),s=10,marker=m,alpha=.55,edgecolors='none',label=f'D={dim}' if i==1 else None)
ax.axhline(-2,linestyle=':',linewidth=1,color='0.25')
ax.text(5.55,-1.92,'target',fontsize=7,ha='right')
ax.set_ylabel(r'$\log_{10}$ mean normalized gap per physical source',fontsize=9)
ax.set_xticks(np.arange(1,6),labels,fontsize=8)
ax.set_ylim(-10,1.25)
ax.grid(axis='y',linestyle=':',alpha=.35)
ax.legend(frameon=False,fontsize=7,ncol=3,loc='lower left')
fig.tight_layout(pad=.6)
fig.savefig(root/'figures/source_level_difficulty_distribution.pdf',bbox_inches='tight')
fig.savefig(root/'figures/source_level_difficulty_distribution.png',dpi=180,bbox_inches='tight')
print('held-out sources:',len(s),'per family:',s.groupby('family').size().to_dict())
