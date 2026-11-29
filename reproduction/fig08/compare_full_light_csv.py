"""Figure8: direct comparison of full and reduced Pareto CSVs."""
from pathlib import Path
import sys,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from reproduction.fig08.overlay_notebook_light import clipline
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure8_csv_comparison';FULL=ROOT/'reproduction/report/fig08_fresh/figure8_summary.csv'
POL=['Constant-Wait','Constant-Wait + No-SJ','Starburst (No-TE)','Starburst'];COL=['tab:orange','tab:green','tab:purple','tab:red'];MARK=['v','^','s','o']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def policy(c):
 p=c['waiting_policy'].rsplit('-',1)[0]
 if p=='constant':return 'Constant-Wait + No-SJ' if c['long_job_thres']>0 else 'Constant-Wait'
 if p.startswith('linear_cost'):return 'Starburst'
 if p.startswith('linear_capacity'):return 'Starburst (No-TE)'
 raise ValueError(p)
def main():
 OUT.mkdir(exist_ok=True);full=pd.read_csv(FULL);assert len(full)==153
 recorded_audit_path=ROOT/'reproduction/report/fig08_fresh/raw_result_audit.csv';recorded_audit=pd.read_csv(recorded_audit_path);assert len(recorded_audit)==153 and recorded_audit.pass_checks.all()
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='How do light-run policy tradeoffs compare with complete local Figure8 sweeps?',archetype='quantitative grid',panels=['Helios Pareto','Philly Pareto'],backend='Python',sources='153 full numerical records and 32 independent light records',reference='Full local reproduction; not author raw data or notebook bitmap',x='Measured average JCT in hours',y='Total cloud cost / global maximum within each dataset-profile',uncertainty='One fixed workload window/seed; no invented intervals',display='Focused notebook x domains plus separate all-endpoint view; no rows removed from CSV'),indent=2))
 data={};provenance=[];pairlist=[];domain_counts=[]
 for ds,n in [('helios',73),('philly',80)]:
  fm=json.loads((ROOT/f'reproduction_results/fig08_full_1103/{ds}_300000/manifest.json').read_text());folder=ROOT/f'reproduction_results/quick_steady_v2/08_{ds}';qm=json.loads((folder/'manifest.json').read_text());qpath=folder/'metrics.csv';q=pd.read_csv(qpath);f=full[full.dataset==ds].copy();f['policy']=f.label
  assert len(f)==n and len(q)==16 and not f.duplicated('checkpoint').any() and not q.duplicated('index').any()
  assert sha(Path(qm['trace']))==qm['trace_sha256']==fm['trace_sha256']
  for path,h in qm['source_sha256'].items():assert sha(ROOT/path)==h,('Quick source hash mismatch',path)
  for path,h in fm['source_sha256'].items():assert sha(ROOT/'skyburst'/path)==h,('Full source hash mismatch',path)
  for r in f.itertuples():
   idx=int(r.checkpoint.split('_')[-1]);c=fm['configs'][idx];assert policy(c)==r.policy;assert np.isclose(float(c['waiting_policy'].rsplit('-',1)[1]),r.waiting_factor)
   a=recorded_audit[(recorded_audit.dataset==ds)&(recorded_audit.checkpoint==r.checkpoint)];assert len(a)==1 and np.isclose(float(a.saved_jct.iloc[0]),r.avg_jct,rtol=1e-11,atol=1e-9)
   log=ROOT/f'reproduction_results/fig08_full_1103/{ds}_300000/{r.checkpoint}.txt';tokens=next(line.split() for line in log.read_text().splitlines() if line.strip().startswith('fifo '))
   for key,k in [('total_cloud_cost',3),('avg_jct',6)]:assert math.isclose(float(tokens[k]),getattr(r,key),rel_tol=1e-5,abs_tol=1e-5),(ds,r.checkpoint,key)
  cfg=dict(zip(qm['original_indices'],qm['original_configs']));q['policy']=q['index'].map(lambda i:policy(cfg[i]));q['waiting_factor']=q['index'].map(lambda i:float(cfg[i]['waiting_policy'].rsplit('-',1)[1]));q['checkpoint']=q['index'].map(lambda i:f'run_{i:03}');q['dataset']=ds
  for r in q.itertuples():
   assert cfg[r.index]==fm['configs'][r.index],('Full/light configuration mismatch',ds,r.index)
   saved=json.loads((folder/f'run_{r.index:04}.json').read_text())
   for key in ['total_cloud_cost','avg_jct','avg_cloud_cost','cluster_utilization']:assert np.isclose(saved[key],getattr(r,key),rtol=1e-11,atol=1e-9)
  for d,name,path in [(f,'full',FULL),(q,'light',qpath)]:
   assert set(d.policy)==set(POL) and not d.duplicated(['policy','waiting_factor']).any();den=float(d.total_cloud_cost.max());assert den>0
   d['cost_normalized']=d.total_cloud_cost/den;d['normalization_denominator']=den;d['profile']=name
   if name=='full':assert np.allclose(d.cost_normalized,d.normalized_cloud_cost,atol=1e-10)
   assert np.isfinite(d[['cost_normalized','avg_jct','waiting_factor','total_cloud_cost']]).all().all()
   d.to_csv(OUT/f'{ds}_{name}_plot_data.csv',index=False)
   provenance.append(dict(dataset=ds,profile=name,source=str(path),source_sha256=sha(path),rows=len(d),jobs=300000 if name=='full' else 45000,normalization_denominator=den,source_and_trace_hashes_match=True,full_matches_prior_checkpoint_audit_and_console=True if name=='full' else None,light_matches_recorded_json=True if name=='light' else None))
  paired=q.merge(f,on=['dataset','checkpoint','policy','waiting_factor'],suffixes=('_light','_full'),validate='one_to_one');assert len(paired)==16;paired['jct_delta_percent']=100*(paired.avg_jct_light/paired.avg_jct_full-1);pairlist.append(paired);data[ds]=(f,q)
  xlo,xhi=(1.48,4) if ds=='helios' else (4,6)
  for d,name in [(f,'full'),(q,'light')]:domain_counts.append(dict(dataset=ds,profile=name,observations=len(d),outside_focused_x_domain=int(((d.avg_jct<xlo)|(d.avg_jct>xhi)).sum()),xmin=xlo,xmax=xhi))
 pd.concat(pairlist).to_csv(OUT/'paired_same_configuration.csv',index=False);pd.DataFrame(domain_counts).to_csv(OUT/'display_domain_counts.csv',index=False)
 def draw(stem,datasets,focus=True):
  fig,axs=plt.subplots(1,len(datasets),figsize=(10.6 if len(datasets)==2 else 6.2,4.65),squeeze=False);axs=axs[0];fig.subplots_adjust(left=.08 if len(datasets)==2 else .14,right=.985,bottom=.19,top=.74,wspace=.23)
  fig.legend(handles=[Line2D([],[],color=c,marker=m,ms=4,label=p) for p,c,m in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.53,.995),ncol=2,frameon=False)
  fig.legend(handles=[Line2D([],[],color='#333333',lw=1.4,marker='o',ms=3,label='Full: 300,000 jobs'),Line2D([],[],color='#333333',lw=1.2,ls='--',marker='o',markerfacecolor='white',ms=5,label='Light: 45,000 jobs')],loc='upper center',bbox_to_anchor=(.53,.845),ncol=2,frameon=False)
  for ax,ds in zip(axs,datasets):
   f,q=data[ds];xlim=((1.48,4) if ds=='helios' else (4,6)) if focus else (min(f.avg_jct.min(),q.avg_jct.min())*.97,max(f.avg_jct.max(),q.avg_jct.max())*1.04);ylim=(-.035,1.045)
   for p,c,m in zip(POL,COL,MARK):
    for d,style,ms,hollow in [(f,'-',3,False),(q,'--',5.5,True)]:
     z=d[d.policy==p].sort_values('waiting_factor');x=z.avg_jct.to_numpy();y=z.cost_normalized.to_numpy();v=clipline(x,y,[*xlim,*ylim]);ax.plot(v[:,0],v[:,1],color=c,ls=style,lw=1.25)
     mask=(x>=xlim[0])&(x<=xlim[1])&(y>=ylim[0])&(y<=ylim[1]);ax.plot(x[mask],y[mask],ls='none',color=c,marker=m,ms=ms,markerfacecolor='white' if hollow else c,markeredgewidth=1)
   ax.set(xlim=xlim,ylim=ylim,xlabel='Avg. JCT (hr)',ylabel='Normalized Cloud Cost');ax.grid(alpha=.25,lw=.55)
   caption='(a) Helios (Venus)' if ds=='helios' else '(b) Philly';fig.text((ax.get_position().x0+ax.get_position().x1)/2,.045,caption,ha='center',fontsize=10)
  fig.canvas.draw()
  if len(axs)>1:require_matplotlib_panel_alignment(fig,axes=axs,json_out=str(OUT/f'{stem}.alignment.json'),strict=True)
  fig.savefig(OUT/f'{stem}.png',dpi=300);fig.savefig(OUT/f'{stem}.pdf');fig.savefig(OUT/f'{stem}.svg');plt.close(fig)
 draw('figure8_full_vs_light_csv',['helios','philly'],True);draw('figure8_full_vs_light_csv_all_ranges',['helios','philly'],False)
 for ds in data:draw(f'figure8_{ds}_full_vs_light_csv',[ds],True)
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,full_configs=153,light_configs=32,reference='Fresh full local numerical sweep, not historical snapshot or author raw results',provenance=provenance,prior_raw_audit_sha256=sha(recorded_audit_path),display_domains=domain_counts,normalization='One global maximum per dataset/profile, never per policy; same formula as notebook, sparse light grid may miss exhaustive maximum',point_exclusion='No CSV rows removed; focused view clips x at notebook domains; all-range version includes every endpoint',line_order='Increasing waiting factor; no Pareto filtering, smoothing, or removal of non-dominated/dominated observations',caption_location='Vietnamese caption file and README; no English explanation footer in image'),indent=2))
 print(json.dumps(domain_counts),flush=True)
if __name__=='__main__':main()
