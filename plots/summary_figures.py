from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
src=Path(__file__).resolve().parents[1]/'data'/'aggregated'
stage=Path(__file__).resolve().parents[1]/'data'/'aggregated'
out=Path(__file__).resolve().parents[1]/'figures'; out.mkdir(exist_ok=True)
colors={'design':'#7c8ea2','heldout':'#0f5578'}
order=['morse_multiwell','landau_transition','elastic_network','disordered_field','pinned_lattice']
names={'morse_multiwell':'Sextic multiwell','landau_transition':'Landau transition','elastic_network':'Elastic network','disordered_field':'Disordered field','pinned_lattice':'Pinned lattice'}
df=pd.read_csv(src/'difficulty_family_overview.csv')
fig,ax=plt.subplots(figsize=(7.1,3.1)); x=np.arange(len(order));w=.36
for i,s in enumerate(('design','heldout')):
 y=[float(df[(df.family==f)&(df.split==s)].target_success.iloc[0])*100 for f in order]
 ax.bar(x+(i-.5)*w,y,width=w,label='Design' if s=='design' else 'Held-out',color=colors[s])
ax.set_xticks(x,[names[f].replace(' ','\n',1) for f in order]);ax.set_ylim(0,106);ax.set_ylabel('Target attainment (%)');ax.legend(loc='upper right',frameon=False,ncol=2);ax.grid(axis='y',alpha=.15)
fig.tight_layout();fig.savefig(out/'identity_success.pdf',bbox_inches='tight');plt.close(fig)

q=pd.read_csv(src/'difficulty_by_family_dimension_algorithm.csv')
q=q[q.split=='heldout'].groupby(['family','dimension'],as_index=False)['target_success'].mean()
arr=np.array([[q[(q.family==f)&(q.dimension==d)].target_success.iloc[0]*100 for d in [2,5,10]] for f in order])
fig,ax=plt.subplots(figsize=(4.8,2.9)); im=ax.imshow(arr,aspect='auto',vmin=0,vmax=100,cmap='Blues')
ax.set_xticks(range(3),['2','5','10']);ax.set_yticks(range(5),[names[f] for f in order]);ax.set_xlabel('Dimension');
for i in range(5):
 for j in range(3):ax.text(j,i,f'{arr[i,j]:.1f}',ha='center',va='center',fontsize=8,color='white' if arr[i,j]>64 else '#222222')
fig.colorbar(im,ax=ax,label='Attainment (%)',fraction=.06,pad=.05);fig.tight_layout();fig.savefig(out/'family_dimension_heatmap.pdf',bbox_inches='tight');plt.close(fig)

m=pd.read_csv(src/'multitarget_attainment_exploratory.csv')
m=m[m.split=='heldout'].groupby(['family','threshold_over_source_scale'],as_index=False).apply(lambda d: np.average(d.attained_by_termination,weights=d.n_rows),include_groups=False).rename(columns={None:'attain'})
# groupby apply output may have column 0
if 'attain' not in m.columns:m=m.rename(columns={0:'attain'})
fig,ax=plt.subplots(figsize=(6.8,3.0))
styles=['o-','s-','^-','D-','v-']
for fam,st in zip(order,styles):
 d=m[m.family==fam].sort_values('threshold_over_source_scale')
 ax.plot(np.log10(d.threshold_over_source_scale),100*d.attain,st,ms=4,label=names[fam])
ax.set_xticks([-4,-3,-2,-1],['$10^{-4}$','$10^{-3}$','$10^{-2}$','$10^{-1}$']);ax.set_ylim(-2,105)
ax.set_xlabel('Normalized target threshold');ax.set_ylabel('Attained by termination (%)');ax.grid(alpha=.18)
ax.legend(fontsize=7,frameon=False,ncol=2,loc='upper left');fig.tight_layout();fig.savefig(out/'target_ladder.pdf',bbox_inches='tight');plt.close(fig)

e=pd.read_csv(stage/'heldout_primary_source_clustered_effects.csv').sort_values('algorithm')
fig,ax=plt.subplots(figsize=(6.0,2.75)); yy=np.arange(len(e)); mid=e.mean_delta_score.to_numpy()
err=np.array([mid-e.ci95_lo.to_numpy(),e.ci95_hi.to_numpy()-mid]);ax.errorbar(mid,yy,xerr=err,fmt='o',capsize=3,color='#0f5578');ax.axvline(0,lw=1,ls='--',color='gray');ax.set_yticks(yy,[a.upper() if a!='random' else 'Random' for a in e.algorithm]);ax.set_xlabel('Mean transformed $-$ identity score (95% source bootstrap CI)');ax.grid(axis='x',alpha=.15);fig.tight_layout();fig.savefig(out/'representation_effects.pdf',bbox_inches='tight');plt.close(fig)
print('Figures created:',[p.name for p in out.iterdir()])
