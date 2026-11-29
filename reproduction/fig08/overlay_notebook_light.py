"""Figure8 light measurements over the unmodified saved notebook PNGs."""
from pathlib import Path
import sys,json,base64,hashlib,math
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure8_notebook_light_overlay';NB=ROOT/'skyburst/notebooks/fig8_pareto_end2end.ipynb'
CAL={'helios':dict(cell=8,box=[92,10,461,260],xlim=[1.48,4],ypx=[21,192,248],yval=[1,.25,0]),'philly':dict(cell=4,box=[61,10,454,272],xlim=[4,6],ypx=[22,69,260],yval=[1,.8,0])}
POL=['Constant-Wait','Constant-Wait + No-SJ','Starburst (No-TE)','Starburst'];COL=['tab:orange','tab:green','tab:purple','tab:red'];MARK=['D','s','o','*']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clipline(x,y,lim):
 xmin,xmax,ymin,ymax=lim;pieces=[];xy=np.column_stack([x,y])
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
 return np.array(pieces).reshape(-1,2)
def main():
 OUT.mkdir(exist_ok=True);nb=json.loads(NB.read_text(encoding='utf8'));data={};images={};checks=[];outside=[]
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='How do measured reduced Pareto sweeps compare with saved original notebook plots?',archetype='image plate + quant',panels=['Helios Pareto','Philly Pareto'],backend='Python',reference='Unmodified notebook image/png outputs',x='Actual measured avg_jct',y='total_cloud_cost / maximum total_cloud_cost in the light dataframe',uncertainty='One fixed workload window; sparse selected factors; no confidence intervals',axes='Original notebook limits retained'),indent=2))
 for ds,c in CAL.items():
  raw=next(o['data']['image/png'] for o in nb['cells'][c['cell']]['outputs'] if 'image/png' in o.get('data',{}));raw=''.join(raw) if isinstance(raw,list) else raw;path=OUT/f'{ds}_original_notebook.png';path.write_bytes(base64.b64decode(raw));images[ds]=plt.imread(path)
  folder=ROOT/f'reproduction_results/quick_steady_v2/08_{ds}';m=json.loads((folder/'manifest.json').read_text());q=pd.read_csv(folder/'metrics.csv');check=json.loads((folder/'checks.json').read_text())
  assert check['complete'] and len(q)==16 and not q.duplicated('index').any();assert sha(Path(m['trace']))==m['trace_sha256']
  for key,h in m['source_sha256'].items():assert sha(ROOT/key)==h,('Simulator source mismatch',key)
  cfg=dict(zip(m['original_indices'],m['original_configs']));labels={};factors={}
  for idx,conf in cfg.items():
   name,f=conf['waiting_policy'].rsplit('-',1);factors[idx]=float(f)
   if name=='constant':labels[idx]='Constant-Wait + No-SJ' if conf['long_job_thres']>0 else 'Constant-Wait'
   elif name.startswith('linear_cost'):labels[idx]='Starburst'
   elif name.startswith('linear_capacity'):labels[idx]='Starburst (No-TE)'
   else:raise ValueError(name)
  for row in q.itertuples():
   r=json.loads((folder/f'run_{row.index:04}.json').read_text())
   for metric in ['total_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(r[metric],getattr(row,metric),rtol=1e-11,atol=1e-9)
   lines=(folder/f'run_{row.index:04}.log').read_text().splitlines();a=next(line.split() for line in lines if line.strip().startswith('fifo '))
   for metric,k in [('total_cloud_cost',3),('avg_jct',6)]:assert math.isclose(float(a[k]),getattr(row,metric),rel_tol=1e-5,abs_tol=1e-5)
  q['policy']=q['index'].map(labels);q['waiting_factor']=q['index'].map(factors);denom=float(q.total_cloud_cost.max());assert denom>0
  q['notebook_norm_cloud_cost']=q.total_cloud_cost/denom;q['normalization_denominator']=denom
  yc=np.polyfit(c['ypx'],c['yval'],1);c['ylim']=np.polyval(yc,[c['box'][3],c['box'][1]]).tolist()
  q['inside_original_frame']=(q.avg_jct>=c['xlim'][0])&(q.avg_jct<=c['xlim'][1])&(q.notebook_norm_cloud_cost>=c['ylim'][0])&(q.notebook_norm_cloud_cost<=c['ylim'][1])
  q.to_csv(OUT/f'{ds}_light_overlay_values.csv',index=False);data[ds]=q
  outside.append(dict(dataset=ds,total=16,inside=int(q.inside_original_frame.sum()),outside=int((~q.inside_original_frame).sum())))
  checks.append(dict(dataset=ds,notebook_cell=c['cell'],png_sha256=sha(path),source_csv=str(folder/'metrics.csv'),source_csv_sha256=sha(folder/'metrics.csv'),trace_sha256=m['trace_sha256'],source_hashes_match=True,console_logs_match=True,jobs=45000,source_jobs=300000,measured_jobs=25001,warmup=10000,recorded_elapsed_seconds=check['elapsed_seconds'],successful_config_seconds=check['successful_config_seconds'],normalization_denominator=denom,calibration=c,calibration_precision='Raster tick centres approximately 0.5 pixel',reference_caveats='Notebook hardcodes original No-Wait marker and drops Helios green rows 66,67. Background unchanged; light observations are not dropped by those row numbers.'))
 def render(fig,ds,left_px,w,h):
  c=CAL[ds];img=images[ds];ih,iw=img.shape[:2]
  x0,y0,x1,y1=c['box'];scale=250/(y1-y0);top_pad=10-y0*scale
  bg=fig.add_axes([left_px/w,(h-top_pad-ih*scale)/h,iw*scale/w,ih*scale/h]);bg.imshow(img,interpolation='none');bg.axis('off')
  ax=fig.add_axes([(left_px+x0*scale)/w,(h-top_pad-y1*scale)/h,(x1-x0)*scale/w,(y1-y0)*scale/h],label=ds)
  ax.set(xlim=c['xlim'],ylim=c['ylim']);ax.set_axis_off();ax.patch.set_alpha(0)
  for p,color,mark in zip(POL,COL,MARK):
   z=data[ds][data[ds].policy==p].sort_values('waiting_factor');x=z.avg_jct.to_numpy();y=z.notebook_norm_cloud_cost.to_numpy();v=clipline(x,y,[*c['xlim'],*c['ylim']]);ax.plot(v[:,0],v[:,1],color=color,ls='--',lw=1.6,zorder=5)
   mask=z.inside_original_frame.to_numpy();ax.plot(x[mask],y[mask],color=color,ls='none',marker=mark,ms=8,markerfacecolor='white',markeredgewidth=1.5,zorder=6)
  co=next(r for r in outside if r['dataset']==ds)
  fig.text((left_px+60)/w,1-345/h,f'{ds.upper()} | Dashed + hollow: light runs (45,000 jobs)',fontsize=9,va='top')
  fig.text((left_px+60)/w,1-365/h,f'Outside original frame: {co["outside"]}/16 points; retained in CSV.',fontsize=9,va='top')
  fig.text((left_px+60)/w,1-385/h,'Normalization: cost / max cost of all 16 light configurations.',fontsize=8,va='top')
  return ax
 for ds in CAL:
  fig=plt.figure(figsize=(6.2,4.55),dpi=100);render(fig,ds,35,620,455)
  fig.legend(handles=[Line2D([],[],color=c,ls='--',marker=mk,markerfacecolor='white',label=p,ms=5) for p,c,mk in zip(POL,COL,MARK)],loc='lower center',bbox_to_anchor=(.5,.015),ncol=2,frameon=False,fontsize=8)
  for ext in ['png','pdf','svg']:fig.savefig(OUT/f'{ds}_notebook_with_light.{ext}',dpi=200)
  plt.close(fig)
 fig=plt.figure(figsize=(10,4.55),dpi=100);axes=[render(fig,'helios',0,1000,455),render(fig,'philly',522,1000,455)]
 fig.legend(handles=[Line2D([],[],color=c,ls='--',marker=mk,markerfacecolor='white',label=p,ms=5) for p,c,mk in zip(POL,COL,MARK)],loc='lower center',bbox_to_anchor=(.5,.018),ncol=4,frameon=False,fontsize=9)
 # Uniform image scaling aligns panel heights without changing original limits
 # or the aspect ratio of either saved notebook bitmap.
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axes,row_groups=[[a.get_label() for a in axes]],json_out=str(OUT/'alignment.json'),strict=True)
 for ext in ['png','pdf','svg']:fig.savefig(OUT/f'figure8_notebook_with_light.{ext}',dpi=200)
 plt.close(fig)
 pd.DataFrame(outside).to_csv(OUT/'outside_frame.csv',index=False)
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,notebook=str(NB),notebook_sha256=sha(NB),backgrounds_unmodified=True,new_simulation=False,light_configs=32,provenance=checks,outside_frame=outside,normalization_scope='Same notebook formula applied to all 16 available light configurations independently for each dataset, not to each policy separately; sparse sampling can miss the maximum of an exhaustive light sweep.',no_wait='Original marker belongs to notebook; no independent No-Wait light run invented.'),indent=2))
 print(json.dumps(outside),flush=True)
if __name__=='__main__':main()
