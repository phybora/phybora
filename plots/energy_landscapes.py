"""Plot archived PHYBORA/Native v2.3 physical source models; no optimizer evaluations.
Retains archival source-code implementation and exact source/representation parameters.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
ROOT=Path(__file__).resolve().parents[1]

from phybora.placed import make_placed_instance
matrix=pd.read_csv(ROOT/'fullscale'/'planned_instance_matrix.csv')
qfile=ROOT/'data'/'aggregated'/'qualification_source_scales.csv'
qs=pd.read_csv(qfile).set_index('base_id')['source_scale'].to_dict()

families=[('elastic_network','Elastic network'),('morse_multiwell','Sextic multiwell'),('pinned_lattice','Pinned lattice'),('disordered_field','Disordered field'),('landau_transition','Landau transition')]
xx=np.linspace(-1.,1.,141)
X,Y=np.meshgrid(xx,xx)
P=np.column_stack([X.ravel(),Y.ravel()])
# moderate size; only 2D

def construct(row, override=None):
    return make_placed_instance(str(row.family),int(row.dimension),int(row.instance_seed),int(row.placement_seed),geometry_seed=int(row.geometry_seed),pattern=str(row.pattern),strength=float(row.strength),mode='free',regime=str(row.regime),controls=json.loads(row.controls_json) if override is None else override,source_mode='spread')

# five rows x two: SAME archived source and placement, identity vs strength 1.4 local
fig,axs=plt.subplots(5,2,figsize=(8.25,13.55),sharex=True,sharey=True,layout='constrained')
for i,(fam,label) in enumerate(families):
    fr=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.instance_seed==1001)&(matrix.split=='design')]
    rid=fr[fr.pattern=='identity'].iloc[0]
    rtr=fr[(fr.pattern=='local')&(fr.strength==1.4)].iloc[0]
    # archived scale same between equivalent reps
    scale=qs.get(str(rid.base_id),1.0)
    imaps=[]
    for row in [rid,rtr]:
        obj=construct(row)
        vals=np.asarray(obj(P)).reshape(X.shape)
        # exact stored source scale, same color limits within a source pair
        z=np.log10(1+np.maximum(vals,0)/scale)
        imaps.append((z,obj))
    vmax=max(np.quantile(z,.99) for z,_ in imaps)
    for j,(z,obj) in enumerate(imaps):
        ax=axs[i,j]
        im=ax.contourf(X,Y,z,levels=np.linspace(0,vmax,34),cmap='viridis',extend='max')
        ax.contour(X,Y,z,levels=np.linspace(max(vmax/15,1e-8),vmax,9),colors='k',linewidths=.26,alpha=.4)
        xstar=obj.minimizer
        ax.plot(xstar[0],xstar[1],'x',ms=5,mew=1.25,color='crimson')
        ax.set_aspect('equal');ax.set_xlim(-1,1);ax.set_ylim(-1,1)
        ax.tick_params(labelsize=6,length=2)
        if j==0:ax.set_ylabel(label+'\n$x_2$',fontsize=8)
        if i==4:ax.set_xlabel('$x_1$',fontsize=8)
        if i==0:ax.set_title(['Placed identity','Equivalent local twist ($1.4$)'][j],fontsize=9,pad=4)
    cb=fig.colorbar(im,ax=axs[i,:],shrink=.81,aspect=15,pad=.012)
    cb.ax.tick_params(labelsize=6,length=2)
    cb.set_label(r'$\log_{10}(1+F/S)$',fontsize=6)
fig.savefig(ROOT/'figures'/'all_five_families_matched.pdf',bbox_inches='tight',pad_inches=.06)
fig.savefig(ROOT/'figures'/'all_five_families_matched.png',dpi=170,bbox_inches='tight',pad_inches=.06)
plt.close(fig)

# five rows x three: same instance and placement seed, change generator recipe; separate source problems
fig,axs=plt.subplots(5,3,figsize=(9.25,12.55),sharex=True,sharey=True,layout='constrained')
for i,(fam,label) in enumerate(families):
    seedrow=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.instance_seed==1001)&(matrix.pattern=='identity')].iloc[0]
    img=[]
    for level in ['low','mid','high']:
        row=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.property_level==level)&(matrix.pattern=='identity')].iloc[0].copy()
        row['instance_seed']=int(seedrow.instance_seed)
        row['placement_seed']=int(seedrow.placement_seed)
        inst=construct(row)
        v=np.asarray(inst(P)).reshape(X.shape)
        z=np.log10(1.+np.maximum(v,0)) # unscaled for fixed-seed structural depiction
        img.append((z,inst,row))
    vmax=max(np.quantile(z,.99) for z,_,_ in img)
    for j,(z,inst,row) in enumerate(img):
        ax=axs[i,j]
        im=ax.contourf(X,Y,z,levels=np.linspace(0,vmax,32),cmap='viridis',extend='max')
        ax.contour(X,Y,z,levels=np.linspace(max(vmax/10,1e-9),vmax,7),colors='black',linewidths=.24,alpha=.45)
        m=inst.minimizer
        ax.plot(m[0],m[1],'x',ms=4.8,mew=1.1,color='crimson')
        ax.set_aspect('equal');ax.tick_params(labelsize=6,length=2)
        if j==0:ax.set_ylabel(label+'\n$x_2$',fontsize=8)
        if i==4:ax.set_xlabel('$x_1$',fontsize=8)
        if i==0:ax.set_title(['Low control recipe','Mid control recipe','High control recipe'][j],fontsize=9,pad=4)
    cb=fig.colorbar(im,ax=axs[i,:],shrink=.84,aspect=18,pad=.012)
    cb.ax.tick_params(labelsize=6,length=2)
    cb.set_label(r'$\log_{10}(1+F)$',fontsize=6)
fig.savefig(ROOT/'figures'/'all_five_families_controls.pdf',bbox_inches='tight',pad_inches=.06)
fig.savefig(ROOT/'figures'/'all_five_families_controls.png',dpi=160,bbox_inches='tight',pad_inches=.06)
plt.close(fig)
print('Created 5x2 equivalent-representation gallery and 5x3 fixed-seed recipe gallery')


# Compact IEEE full-width gallery: native, placed identity, represented version.
fig,axa=plt.subplots(3,5,figsize=(11.8,7.0),layout='constrained')
for j,(fam,label) in enumerate(families):
    fr=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.instance_seed==1001)&(matrix.split=='design')]
    rid=fr[fr.pattern=='identity'].iloc[0]
    rtr=fr[(fr.pattern=='local')&(fr.strength==1.4)].iloc[0]
    v_id=construct(rid);v_tr=construct(rtr)
    scale=qs[str(rid.base_id)]
    items=[]
    for vals,point in [(v_id.source(P),v_id.source.xstar),(v_id(P),v_id.minimizer),(v_tr(P),v_tr.minimizer)]:
        z=np.log10(1.+np.maximum(np.asarray(vals).reshape(X.shape),0)/scale)
        items.append((z,np.asarray(point)))
    vmax=max(np.quantile(z,.99) for z,_ in items)
    for i,(z,point) in enumerate(items):
        ax=axa[i,j]
        im=ax.contourf(X,Y,z,levels=np.linspace(0,vmax,30),cmap='viridis',extend='max')
        ax.contour(X,Y,z,levels=np.linspace(max(vmax/8,1e-8),vmax,7),colors='black',linewidths=.20,alpha=.4)
        ax.plot(*point,marker='x',color='crimson',ms=3.4,mew=1)
        ax.set_aspect('equal');ax.set_xlim(-1,1);ax.set_ylim(-1,1)
        ax.set_xticks([-1,0,1]);ax.set_yticks([-1,0,1]);ax.tick_params(labelsize=5,length=2,pad=1)
        if j>0:ax.set_yticklabels([])
        if i<2:ax.set_xticklabels([])
        if i==0:ax.set_title(label,fontsize=8.6,pad=3)
        if j==0:ax.set_ylabel(['Native energy $V$',r'Placed $V\circ T^{-1}$',r'Represented $V\circ T^{-1}\circ\Phi$'][i],fontsize=8)
    cb=fig.colorbar(im,ax=axa[:,j],location='bottom',shrink=.82,aspect=20,pad=.022)
    cb.set_ticks([0.,vmax]);cb.set_ticklabels(['0',f'{vmax:.2f}']);cb.ax.tick_params(labelsize=6,length=1,pad=1)
fig.savefig(ROOT/'figures'/'five_families_matched_wide.pdf',bbox_inches='tight',pad_inches=.045)
fig.savefig(ROOT/'figures'/'five_families_matched_wide.png',dpi=190,bbox_inches='tight',pad_inches=.045)
plt.close(fig)

# Compact IEEE full-width physical-control gallery: underlying native V only.
fig,axa=plt.subplots(3,5,figsize=(11.8,7.0),layout='constrained')
for j,(fam,label) in enumerate(families):
    base=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.instance_seed==1001)&(matrix.pattern=='identity')].iloc[0]
    items=[]
    for level in ('low','mid','high'):
        row=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.property_level==level)&(matrix.pattern=='identity')].iloc[0].copy()
        row['instance_seed']=int(base.instance_seed);row['placement_seed']=int(base.placement_seed)
        obj=construct(row).source
        vals=np.asarray(obj(P)).reshape(X.shape)
        z=np.log10(1.+np.maximum(vals,0))
        items.append((z,obj.xstar))
    vmax=max(np.quantile(z,.99) for z,_ in items)
    for i,(z,point) in enumerate(items):
        ax=axa[i,j]
        im=ax.contourf(X,Y,z,levels=np.linspace(0,vmax,30),cmap='viridis',extend='max')
        ax.contour(X,Y,z,levels=np.linspace(max(vmax/8,1e-8),vmax,7),colors='black',linewidths=.20,alpha=.4)
        ax.plot(*point,marker='x',color='crimson',ms=3.4,mew=1)
        ax.set_aspect('equal');ax.set_xlim(-1,1);ax.set_ylim(-1,1)
        ax.set_xticks([-1,0,1]);ax.set_yticks([-1,0,1]);ax.tick_params(labelsize=5,length=2,pad=1)
        if j>0:ax.set_yticklabels([])
        if i<2:ax.set_xticklabels([])
        if i==0:ax.set_title(label,fontsize=8.6,pad=3)
        if j==0:ax.set_ylabel(['Low controls','Mid controls','High controls'][i],fontsize=8)
    cb=fig.colorbar(im,ax=axa[:,j],location='bottom',shrink=.82,aspect=20,pad=.022)
    cb.set_ticks([0.,vmax]);cb.set_ticklabels(['0',f'{vmax:.2f}']);cb.ax.tick_params(labelsize=6,length=1,pad=1)
fig.savefig(ROOT/'figures'/'five_families_controls_wide.pdf',bbox_inches='tight',pad_inches=.045)
fig.savefig(ROOT/'figures'/'five_families_controls_wide.png',dpi=190,bbox_inches='tight',pad_inches=.045)
plt.close(fig)
print('Created five-family native/placed/equivalent gallery and native-source control gallery')
