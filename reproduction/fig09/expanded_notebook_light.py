"""Additional expanded view: original notebook plot areas + all light-run points.
Units and metric formulas stay unchanged; display limits are explicitly expanded.
"""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np,pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from reproduction.fig09.overlay_notebook_light import OUT,POL,COL,MARK
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'pdf.fonttype':42,'svg.fonttype':'none'})
q=pd.read_csv(OUT/'light_overlay_values.csv');checks=json.loads((OUT/'checks.json').read_text());frames=checks['frames'];image=plt.imread(OUT/'original_notebook.png')
fig,axes=plt.subplots(1,2,figsize=(11.4,4.8));fig.subplots_adjust(left=.07,right=.985,bottom=.19,top=.72,wspace=.23)
fig.suptitle('Figure 9 — expanded view to show every light-run endpoint',fontsize=12,y=.99)
fig.legend(handles=[Line2D([],[],color=c,ls='--',marker=m,ms=5,markerfacecolor='white',label=p) for p,c,m in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.53,.94),ncol=3,frameon=False,fontsize=9)
fig.text(.53,.755,'Solid + filled: original notebook. Dashed + hollow: measured light runs.',ha='center',fontsize=9)
for j,key in enumerate(['notebook_normalized_cost_savings','avg_jct']):
 ax=axes[j];f=frames[j];x0,y0,x1,y1=f['box'];crop=image[y0:y1+1,x0:x1+1]
 ax.imshow(crop,extent=[*f['xlim'],*f['ylim']],origin='upper',interpolation='none',aspect='auto',zorder=1)
 for p,c,m in zip(POL,COL,MARK):
  if j==0 and p=='No-Wait':continue
  z=q[q.policy==p].sort_values('arrival_rate');ax.plot(z.system_load_notebook,z[key],color=c,ls='--',lw=1.2,marker=m,ms=5,markerfacecolor='white',markeredgewidth=1.2,zorder=4)
 ax.add_patch(Rectangle((f['xlim'][0],f['ylim'][0]),np.ptp(f['xlim']),np.ptp(f['ylim']),fill=False,lw=.8,ls=':',edgecolor='#777777',zorder=2))
 ax.set_xlim(0,float(q.system_load_notebook.max())+.07)
 v=q[key];low=min(float(v.min()),f['ylim'][0]);high=max(float(v.max()),f['ylim'][1]);margin=(high-low)*.035;ax.set_ylim(low-margin,high+margin)
 ax.set(xlabel='System Load (s)',ylabel='Cost savings (normalized)' if j==0 else 'Avg. JCT (hr)');ax.spines[['top','right']].set_visible(False)
 if j==0:ax.set_yticks([0,.2,.4,.6,.8,1])
 else:ax.set_yticks([1.55,1.6,1.65,1.7,1.75,1.8,1.85,1.9])
 ax.set_axisbelow(True);ax.grid(color='#eeeeee',lw=.5)
fig.text(.07,.07,'Display limits expanded; dotted outline marks the original frame. Original curves are unchanged raster crops.',fontsize=9)
fig.text(.07,.025,'Only four measured loads per policy; straight dashed segments join those points. No smoothing or new simulations.',fontsize=9)
fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axes,json_out=str(OUT/'expanded.alignment.json'),strict=True)
fig.savefig(OUT/'figure9_full_lines_expanded.png',dpi=200);fig.savefig(OUT/'figure9_full_lines_expanded.pdf');fig.savefig(OUT/'figure9_full_lines_expanded.svg');plt.close(fig)
(OUT/'expanded_checks.json').write_text(json.dumps(dict(source_values_sha256=hashlib.sha256((OUT/'light_overlay_values.csv').read_bytes()).hexdigest(),original_raster_sha256=hashlib.sha256((OUT/'original_notebook.png').read_bytes()).hexdigest(),method='Map original raster panel crops onto calibrated data-coordinate extents; add measured light points and linear connections; expanded limits only',new_simulation=False,points=24,original_axis_overlay='figure9_notebook_with_light.png',scope='Supplementary expanded view, not the original-axis figure'),indent=2))
print('Expanded overlay written')
