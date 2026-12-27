#!/usr/bin/env python3
"""Reproducible 3D extensions of two PHYBORA v4 manuscript figures.

Only evaluates the archived PHYBORA Native v2.3 mathematical generator
at a fixed 2D visualization grid; no optimization experiments are run.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable
from matplotlib.gridspec import GridSpec

SRC=Path(__file__).resolve().parents[1]
OUT=SRC/'figures'/'three_dimensional'
OUT.mkdir(parents=True, exist_ok=True)
from phybora.placed import make_placed_instance

matrix = pd.read_csv(SRC/'fullscale'/'planned_instance_matrix.csv')
scales = pd.read_csv(SRC/'data'/'aggregated'/'qualification_source_scales.csv').set_index('base_id')['source_scale'].to_dict()
families = [('elastic_network','Elastic network'),('morse_multiwell','Sextic multiwell'),('pinned_lattice','Pinned lattice'),('disordered_field','Disordered field'),('landau_transition','Landau transition')]
xx = np.linspace(-1,1,161)
X,Y = np.meshgrid(xx,xx)
P=np.column_stack([X.ravel(),Y.ravel()])

plt.rcParams.update({
    'font.family':'DejaVu Serif','font.size':10,'axes.titlesize':12,
    'axes.labelsize':9,'xtick.labelsize':8,'ytick.labelsize':8,
    'pdf.fonttype':42,'ps.fonttype':42,
    'mathtext.fontset':'dejavuserif',
    'figure.facecolor':'white',
})

def construct(row):
    return make_placed_instance(str(row.family),int(row.dimension),int(row.instance_seed),int(row.placement_seed),geometry_seed=int(row.geometry_seed),pattern=str(row.pattern),strength=float(row.strength),mode='free',regime=str(row.regime),controls=json.loads(row.controls_json),source_mode='spread')

def get_instances(kind,fam):
    if kind == 'matched':
        fr=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.instance_seed==1001)&(matrix.split=='design')]
        rid=fr[fr.pattern=='identity'].iloc[0]
        rtr=fr[(fr.pattern=='local')&(fr.strength==1.4)].iloc[0]
        obj=construct(rid); tr=construct(rtr)
        scale=float(scales[str(rid.base_id)])
        items=[]
        for vals, point, typ in [(obj.source(P),obj.source.xstar,'native'),(obj(P),obj.minimizer,'placed'),(tr(P),tr.minimizer,'twist')]:
            z=np.log10(1+np.maximum(np.asarray(vals).reshape(X.shape),0)/scale)
            items.append((z, np.asarray(point,dtype=float), typ))
        return items
    base=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.instance_seed==1001)&(matrix.pattern=='identity')].iloc[0]
    items=[]
    for level in ('low','mid','high'):
        row=matrix[(matrix.family==fam)&(matrix.dimension==2)&(matrix.property_level==level)&(matrix.pattern=='identity')].iloc[0].copy()
        row['instance_seed']=int(base.instance_seed)
        row['placement_seed']=int(base.placement_seed)
        obj=construct(row).source
        z=np.log10(1.+np.maximum(np.asarray(obj(P)).reshape(X.shape),0))
        items.append((z, np.asarray(obj.xstar,dtype=float), level))
    return items

def make(kind):
    if kind=='matched':
        title=r'Five mathematically defined energy families in D=2'
        labels=['Native energy','Placed source','Twist, strength 1.4','3D detail: twist']
        zlabel=r'$\log_{10}(1+F/S)$'
        filestem='PHYBORA_Five_Energy_Families_with_3D'
        bottom='3D surfaces depict the strength-1.4 representation (third row).'
    else:
        title='Native energy landscapes for the five source families under low, mid and high generator-control recipes'
        labels=['Low control','Mid control','High control','3D detail: high']
        zlabel=r'$\log_{10}(1+V)$'
        filestem='PHYBORA_Native_Energy_Control_Recipes_with_3D'
        bottom='3D surfaces depict the high-control native energy (third row).'
    fig=plt.figure(figsize=(16.5,12.25),facecolor='white')
    gs=GridSpec(5,5,figure=fig,height_ratios=[1,1,1,1.34,0.06],
                left=.071,right=.961,bottom=.061,top=.962,wspace=.145,hspace=.16)
    data={}
    for j,(fam,family_name) in enumerate(families):
        items=get_instances(kind,fam)
        data[fam]=items
        # Same color limits for the three contours and the 3D depiction in each family.
        # Robustly scaled to avoid a single outer-boundary point obscuring the surface details.
        vmax=max(float(np.quantile(z,.99)) for z,_,_ in items)
        norm=Normalize(vmin=0,vmax=vmax,clip=True)
        for i,(z,minimum,typ) in enumerate(items):
            ax=fig.add_subplot(gs[i,j])
            im=ax.pcolormesh(X,Y,z,cmap='viridis',norm=norm,shading='auto',rasterized=True)
            cs=np.linspace(max(vmax/9,1e-8),vmax,8)
            ax.contour(X,Y,z,levels=cs,colors='#151515',linewidths=.28,alpha=.48)
            ax.plot(minimum[0],minimum[1],marker='x',color='crimson',ms=7,mew=1.7,zorder=5)
            ax.set_xlim(-1,1); ax.set_ylim(-1,1);ax.set_aspect('equal',adjustable='box')
            ax.set_xticks([-1,0,1]);ax.set_yticks([-1,0,1]);ax.tick_params(labelsize=8,direction='out',length=2.5,pad=2)
            if j>0: ax.tick_params(labelleft=False)
            if i<2: ax.tick_params(labelbottom=False)
            if i==0:ax.set_title(family_name,fontsize=12,fontweight='bold',pad=9)
            if j==0:ax.set_ylabel(labels[i]+'\n'+r'$x_2$',fontsize=10,labelpad=8)
            if i==2:ax.set_xlabel(r'$x_1$',fontsize=9,labelpad=1)
        z,minimum,_=items[2]
        ax3=fig.add_subplot(gs[3,j],projection='3d')
        # Sample full objective, reduce surface mesh only for display efficiency.
        sl=np.s_[::2,::2]
        ax3.plot_surface(X[sl],Y[sl],z[sl],cmap='viridis',norm=norm,
                         rcount=81,ccount=81,linewidth=0,antialiased=True,
                         shade=False,rasterized=True)
        # Exact known minimizer with known zero-valued objective.
        ax3.scatter([minimum[0]],[minimum[1]],[.005*max(vmax,1e-6)],
                     marker='x',s=28,c='crimson',depthshade=False,zorder=10)
        ax3.set_xlim(-1,1);ax3.set_ylim(-1,1)
        ax3.set_zlim(0,max(vmax,float(np.max(z))))
        ax3.view_init(elev=31,azim=-62)
        ax3.set_box_aspect((1,1,.62),zoom=1.015)
        ax3.set_xlabel(r'$x_1$',fontsize=8,labelpad=-7)
        ax3.set_ylabel(r'$x_2$',fontsize=8,labelpad=-7)
        ax3.set_zlabel('Energy',fontsize=7,labelpad=-4)
        ax3.set_xticks([-1,0,1]);ax3.set_yticks([-1,0,1]);ax3.set_zticks([0,round(float(np.max(z)),1)])
        ax3.tick_params(axis='both',labelsize=7,pad=-2)
        ax3.xaxis.pane.fill=False;ax3.yaxis.pane.fill=False;ax3.zaxis.pane.fill=False
        for axis in [ax3.xaxis,ax3.yaxis,ax3.zaxis]:
            axis._axinfo['grid'].update({'linewidth':0.28,'color':(0.65,0.65,0.65,0.4)})
        if j==0:
            fig.text(.017,.24,labels[3],rotation=90,va='center',ha='center',fontsize=10)
        cax=fig.add_subplot(gs[4,j])
        cb=fig.colorbar(ScalarMappable(norm=norm,cmap='viridis'),cax=cax,orientation='horizontal')
        cb.set_ticks([0,vmax]); cb.set_ticklabels(['0',f'{vmax:.3g}'])
        cb.ax.tick_params(labelsize=8,pad=2,length=2)
    # Titles are provided by manuscript LaTeX captions.
    
    
    from matplotlib.backends.backend_pdf import PdfPages
    pdf_path=OUT/(filestem+'.pdf');png_path=OUT/(filestem+'.png')
    with PdfPages(pdf_path,metadata={'Title':title,'Author':'PHYBORA figures (reproduced from Native v2.3 generator)','Subject':'Reproducible 2D/3D physical-energy landscapes'}) as pdf:
        pdf.savefig(fig,facecolor='white')
    fig.savefig(png_path,dpi=160,facecolor='white')
    print(pdf_path, pdf_path.stat().st_size)
    plt.close(fig)
    return pdf_path

if __name__ == '__main__':
    make('matched')
    make('controls')
