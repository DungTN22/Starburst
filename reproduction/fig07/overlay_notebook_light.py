"""Overlay saved light simulator observations on untouched notebook PNG outputs.
Calibration uses raster grid/tick centres (subpixel precision not claimed).
"""
from pathlib import Path
import base64,json,hashlib,sys
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure7_notebook_light_overlay'
NB=ROOT/'skyburst/notebooks/fig7_simulator_end2end.ipynb'
POL=['No-Wait','Constant-Wait','Constant-Wait + No-SJ','Starburst (No-TE)','Starburst']
COL=['tab:blue','tab:orange','tab:green','tab:purple','tab:red']
MARK=['+','D','^','s','o']
# Grid centres read from the saved raster, matched to visible tick values.
CAL={
 'helios':dict(cell=4,left=[125,611,1097,1583],right=[500,986,1472,1958],xgrids=[[164,231,299,366,433,500],[650,717,785,852,919,986],[1136,1204,1271,1338,1405,1472],[1622,1690,1757,1824,1891,1958]],ygrids=[[94,160,226,292],[73,129,185,241,297],[94,147,201,254,308],[126,206,287]],yticks=[[600000,400000,200000,0],[100,75,50,25,0],[1.7,1.65,1.6,1.55,1.5],[.8,.6,.4]]),
 'philly':dict(cell=8,left=[125,608,1090,1573],right=[510,993,1476,1958],xgrids=[[162,231,301,371,440,510],[645,714,784,853,923,993],[1127,1197,1267,1336,1406,1476],[1610,1680,1749,1819,1889,1958]],ygrids=[[101,199,298],[95,147,199,251,303],[115,172,229,286],[72,165,258]],yticks=[[200000,100000,0],[80,60,40,20,0],[4.4,4.2,4,3.8],[1,.8,.6]])}
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def render(fig,ds,top_px,total_h,images,frames,df):
 image=images[ds];h,w=image.shape[:2];cfg=CAL[ds]
 bg=fig.add_axes([0,(total_h-top_px-h)/total_h,1,h/total_h]);bg.imshow(image,interpolation='none');bg.axis('off')
 axes=[];counts=[]
 for j,key in enumerate(['notebook_cost_diff','notebook_cost_mult','avg_jct','cluster_utilization']):
  frame=frames[ds][j];left,right=cfg['left'][j],cfg['right'][j];bottom,top=314,63
  ax=fig.add_axes([left/w,(total_h-top_px-bottom)/total_h,(right-left)/w,(bottom-top)/total_h],label=f'{ds}_{j}_{top_px}')
  ax.set(xlim=frame['xlim'],ylim=frame['ylim']);ax.set_axis_off();ax.patch.set_alpha(0);axes.append(ax)
  clipped=0;n=0
  for policy,color,mark in zip(POL,COL,MARK):
   if j<2 and policy=='No-Wait':continue
   g=df[df.policy==policy].sort_values('system_load');x=g.system_load.to_numpy();y=g[key].to_numpy();inside=(x>=min(frame['xlim']))&(x<=max(frame['xlim']))&(y>=min(frame['ylim']))&(y<=max(frame['ylim']))
   clipped+=int((~inside).sum());n+=len(g)
   # Standard clipping preserves the original frame. All observations stay in CSV.
   # Clip visible segment geometry without moving any original observation.
   pieces=[];xmin,xmax=sorted(frame['xlim']);ymin,ymax=sorted(frame['ylim'])
   xy=np.column_stack([x,y])
   for a,b in zip(xy[:-1],xy[1:]):
    delta=b-a;t0,t1=0.,1.;valid=True
    for pp,qq in zip([-delta[0],delta[0],-delta[1],delta[1]],[a[0]-xmin,xmax-a[0],a[1]-ymin,ymax-a[1]]):
     if pp==0:
      if qq<0:valid=False;break
     elif pp<0:t0=max(t0,qq/pp)
     else:t1=min(t1,qq/pp)
    if valid and t0<=t1:
     aa=a+t0*delta;bb=a+t1*delta
     if pieces and np.allclose(pieces[-1],aa,rtol=0,atol=1e-12):pieces.append(bb)
     else:pieces.extend([[np.nan,np.nan],aa,bb])
   v=np.array(pieces).reshape(-1,2)
   ax.plot(v[:,0],v[:,1],color=color,ls='--',lw=1.5,clip_on=True,zorder=5)
   ax.plot(x[inside],y[inside],color=color,linestyle='none',marker=mark,ms=7,markerfacecolor='white',markeredgewidth=1.5,zorder=6)
  counts.append(dict(dataset=ds,panel=j+1,metric=key,observations=n,outside_frame=clipped,inside_frame=n-clipped))
 # Everything below the original 379-pixel bitmap is explanatory, not replacement axes.
 y0=top_px+h+16
 fig.text(.065,1-y0/total_h,f'{ds.upper()} | Original notebook output above; added dashed lines + open markers = 40,000-job light runs.',fontsize=11,va='top')
 fig.legend(handles=[Line2D([],[],color=c,ls='--',marker=m,markerfacecolor='white',label=p,lw=1.5,ms=5) for p,c,m in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.52,1-(y0+21)/total_h),ncol=5,frameon=False,fontsize=10)
 msg='Points outside original frame: '+ '; '.join(f'P{z["panel"]}: {z["outside_frame"]}/{z["observations"]}' for z in counts)+'. Values retained in CSV; no axis expansion.'
 fig.text(.065,1-(y0+61)/total_h,msg,fontsize=10,va='top')
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axes,row_groups=[[ax.get_label() for ax in axes]],json_out=str(OUT/f'{ds}_{top_px}.alignment.json'),strict=True)
 return counts

def main():
 OUT.mkdir(exist_ok=True);notebook=json.loads(NB.read_text(encoding='utf8'));images={};frames={};data={};evidence=[]
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='Where do independent light-run results lie on the original saved notebook axes?',archetype='image plate + quant',panels=4,datasets=['Helios','Philly'],background='Unmodified saved notebook PNG output',overlay='Measured 40000-job runs already stored locally',axis_rule='Fixed original raster axes calibrated from printed ticks; outside-frame points reported',uncertainty='No repeated runs; no error bars',cost='Exactly notebook total-cost difference, without max-normalization or per-hour conversion'),indent=2))
 for ds,cfg in CAL.items():
  raw=notebook['cells'][cfg['cell']]['outputs'][0]['data']['image/png'];raw=''.join(raw) if isinstance(raw,list) else raw;p=OUT/f'{ds}_original_notebook.png';p.write_bytes(base64.b64decode(raw));images[ds]=plt.imread(p);assert images[ds].shape[:2]==(379,1984)
  frames[ds]=[]
  for j in range(4):
   # Pixel-to-value affine maps; 0.5-pixel grid rounding is reported explicitly.
   xc=np.polyfit(cfg['xgrids'][j],[.5,1,1.5,2,2.5,3],1);yc=np.polyfit(cfg['ygrids'][j],cfg['yticks'][j],1)
   frames[ds].append(dict(panel=j+1,box_px=[cfg['left'][j],63,cfg['right'][j],314],xlim=np.polyval(xc,[cfg['left'][j],cfg['right'][j]]).tolist(),ylim=np.polyval(yc,[314,63]).tolist(),x_tick_pixels=cfg['xgrids'][j],x_tick_values=[.5,1,1.5,2,2.5,3],y_tick_pixels=cfg['ygrids'][j],y_tick_values=cfg['yticks'][j],calibration='Affine from printed ticks; raster grid-centre precision approximately 0.5 pixel'))
  source=ROOT/f'reproduction_results/quick_steady_v2/07_{ds}';m=json.loads((source/'manifest.json').read_text());q=pd.read_csv(source/'metrics.csv');assert len(q)==20
  from reproduction.fig07 import run_helios,run_philly
  mod=run_helios if ds=='helios' else run_philly;labels={i:mod.label(c) for i,c in zip(m['original_indices'],m['original_configs'])};q['policy']=q['index'].map(labels)
  base=q[q.policy=='No-Wait'].set_index('cluster_size').total_cloud_cost;q['baseline_total_cost']=q.cluster_size.map(base)
  q['notebook_cost_diff']=2.5*(q.baseline_total_cost-q.total_cloud_cost)
  q['notebook_cost_mult']=np.where(q.baseline_total_cost<=10000,0,100*(1-q.total_cloud_cost/q.baseline_total_cost))
  vol,span=(1853756.1241666232,4651.911388888889) if ds=='helios' else (1155998.77277777,2559.3205555555555)
  q['system_load']=vol/(span*q.cluster_size*8)
  assert q.policy.notna().all() and not q.duplicated(['policy','cluster_size']).any()
  for row in q.itertuples():
   original=json.loads((source/f'run_{row.index:04}.json').read_text())
   for metric in ['total_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(getattr(row,metric),original[metric],rtol=1e-11,atol=1e-9)
  q.to_csv(OUT/f'{ds}_light_overlay_values.csv',index=False);data[ds]=q
  evidence.append(dict(dataset=ds,notebook_cell=cfg['cell'],notebook_png_sha256=sha(p),light_csv=str(source/'metrics.csv'),light_csv_sha256=sha(source/'metrics.csv'),frames=frames[ds]))
 clipped=[]
 for ds in ['helios','philly']:
  fig=plt.figure(figsize=(19.84,4.9),dpi=100);clipped.extend(render(fig,ds,0,490,images,frames,data[ds]))
  fig.savefig(OUT/f'{ds}_notebook_with_light.png',dpi=100);fig.savefig(OUT/f'{ds}_notebook_with_light.pdf');fig.savefig(OUT/f'{ds}_notebook_with_light.svg');plt.close(fig)
 fig=plt.figure(figsize=(19.84,9.8),dpi=100)
 for ds,top in [('helios',0),('philly',490)]:render(fig,ds,top,980,images,frames,data[ds])
 fig.savefig(OUT/'figure7_notebook_with_light.png',dpi=100);fig.savefig(OUT/'figure7_notebook_with_light.pdf');fig.savefig(OUT/'figure7_notebook_with_light.svg');plt.close(fig)
 pd.DataFrame(clipped).to_csv(OUT/'outside_frame.csv',index=False)
 (OUT/'checks.json').write_text(json.dumps(dict(notebook=str(NB),notebook_sha256=sha(NB),source_notebook_outputs_unmodified=True,light_runs=40,new_simulation=False,frames=evidence,outside_frame=clipped,normalization='None; notebook formulas verbatim',comparison_limitation='Light workload duration and composition differ. Total savings are on original money axis, so smaller sample has smaller exposure. System Load uses notebook full-trace constants, not measured light-window offered load.'),indent=2))
 print(json.dumps(clipped),flush=True)
if __name__=='__main__':main()
