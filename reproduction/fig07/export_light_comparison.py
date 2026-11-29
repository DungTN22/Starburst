"""Export Figure7 full inputs, reduced-window inputs and independent light results."""
from pathlib import Path
import sys,json,hashlib,shutil,time
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from reproduction.fig07 import run_helios,run_philly
from skyburst import job_gen
from skyburst.traces.helios import load_helios_traces
from skyburst.traces.philly import load_philly_traces
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure7_light_data';QUICK=ROOT/'reproduction_results/quick_steady_v2'
POL=['No-Wait','Constant-Wait','Constant-Wait + No-SJ','Starburst (No-TE)','Starburst']
COL=['tab:blue','tab:orange','tab:green','tab:purple','tab:red'];MARK=['+','v','^','s','o']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':8,'axes.labelsize':8,'xtick.labelsize':7,'ytick.labelsize':7,'legend.fontsize':8,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 OUT.mkdir(exist_ok=True);(OUT/'figure_contract.json').write_text(json.dumps(dict(question='How does a measured reduced workload differ from the full trace?',panels=['savings per hour','savings percent','JCT','utilization'],comparison='Prior independent 40000-job window runs vs full local simulations; PDF vertices supplied separately',uncertainty='One fixed window; no confidence intervals',x='Full-trace nominal load for matched configuration comparison; actual offered load supplied separately'),indent=2))
 allrows=[];audit=[];runtime=[];profiles={}
 full=pd.read_csv(ROOT/'reproduction_results/figure7_paper_comparison/simulation_metrics.csv')
 for ds,mod in [('helios',run_helios),('philly',run_philly)]:
  target=OUT/ds;target.mkdir(exist_ok=True);source=QUICK/('07_'+ds);m=json.loads((source/'manifest.json').read_text());check=json.loads((source/'checks.json').read_text());trace=Path(m['trace'])
  assert sha(trace)==m['trace_sha256']
  for path,h in m['source_sha256'].items():assert sha(ROOT/path)==h,('Source mismatch',path)
  raw=load_helios_traces(str(trace.parent)) if ds=='helios' else load_philly_traces(str(trace.parent))
  jobs=job_gen.process_helios_jobs(raw) if ds=='helios' else job_gen.process_philly_jobs(raw)
  inputs=pd.DataFrame([dict(original_idx=j.idx,arrival_hours=j.arrival,runtime_hours=j.runtime,gpus=j.num_gpus,cpus=j.num_cpus,cost_units=j.cost,nodes_required=j.nodes) for j in jobs])
  assert len(inputs)==(170384 if ds=='helios' else 83154)
  inputs.to_csv(target/'original_processed_jobs.csv',index=False)
  q=pd.read_csv(source/'metrics.csv');assert len(q)==20 and not q.duplicated(['index']).any();assert check['complete']
  for r in q.itertuples():
   record=json.loads((source/f'run_{r.index:04}.json').read_text())
   for key in ['avg_jct','total_cloud_cost','avg_cloud_cost','cluster_utilization']:
    assert np.isclose(record[key],getattr(r,key),atol=1e-9,rtol=1e-11)
  offsets=q.window_offset.unique();assert len(offsets)==1;off=int(offsets[0]);n=int(q.jobs.iloc[0]);warm=int(q.warmup_jobs.iloc[0]);assert n==40000
  light=inputs.iloc[off:off+n].copy();light['local_idx']=np.arange(n);light['arrival_local_hours']=light.arrival_hours-light.arrival_hours.iloc[0];light['included_in_job_statistics']=(light.local_idx>=warm)&(light.local_idx<=n-warm)
  light.to_csv(target/'light_40000_jobs.csv',index=False)
  selected=light[light.included_in_job_statistics];mean=float(selected.runtime_hours.mean());assert np.allclose(q.mean_runtime_hours,mean,atol=1e-10)
  power=float((selected.runtime_hours*selected.gpus).sum()/(selected.arrival_hours.iloc[-1]-selected.arrival_hours.iloc[0])/8)
  assert np.allclose(q.offered_gpu_load,power/q.cluster_size,atol=1e-10)
  labels={idx:mod.label(conf) for idx,conf in zip(m['original_indices'],m['original_configs'])};q['policy']=q['index'].map(labels);q['nodes']=q.cluster_size;q['dataset']=ds;q['profile']='light_40000'
  f=full[full.dataset==ds].copy();f['profile']='full_trace';f['measured_jobs']=len(inputs)-10000+1;f['warmup_jobs']=5000;f['jobs']=len(inputs)
  fsel=inputs.iloc[5000:len(inputs)-5000+1];fp=float((fsel.runtime_hours*fsel.gpus).sum()/(fsel.arrival_hours.iloc[-1]-fsel.arrival_hours.iloc[0])/8);f['offered_gpu_load']=fp/f.nodes
  nominal=f[['nodes','system_load']].drop_duplicates().set_index('nodes').system_load;q['system_load']=q.nodes.map(nominal)
  for d in [f,q]:
   base=d[d.policy=='No-Wait'].set_index('nodes').avg_cloud_cost;d['baseline_cost_per_hour']=d.nodes.map(base);d['savings_per_hour']=2.5*(d.baseline_cost_per_hour-d.avg_cloud_cost)
   # Shared metric definition, without the notebook's absolute-total threshold,
   # which is sample-length-dependent. Preserve negative savings explicitly.
   d['relative_savings_pct']=np.where(d.baseline_cost_per_hour>1e-9,100*(1-d.avg_cloud_cost/d.baseline_cost_per_hour),np.nan)
  unreliable=set(f[(f.policy=='No-Wait')&(f.total_cloud_cost<=10000)].nodes)
  for d in [f,q]:
   d['relative_savings_pct_raw']=d.relative_savings_pct
   d['relative_savings_low_baseline']=d.nodes.isin(unreliable)
   d.loc[d.relative_savings_low_baseline,'relative_savings_pct']=np.nan
  f.to_csv(target/'full_results.csv',index=False);q.to_csv(target/'light_results.csv',index=False)
  paired=q.merge(f,on=['nodes','policy'],suffixes=('_light','_full'),validate='one_to_one');paired['jct_difference_pct']=100*(paired.avg_jct_light/paired.avg_jct_full-1);paired.to_csv(target/'paired_comparison.csv',index=False)
  for metric in ['avg_jct','cluster_utilization','savings_per_hour','relative_savings_pct']:
   for p in POL:
    z=paired[paired.policy==p].sort_values('system_load_light');a=z[metric+'_full'].to_numpy();b=z[metric+'_light'].to_numpy();da=np.diff(a);db=np.diff(b);valid=(abs(da)>1e-8)&(abs(db)>1e-8)
    audit.append(dict(dataset=ds,policy=p,metric=metric,paired_points=len(z),mean_absolute_difference=float(np.nanmean(abs(a-b))),direction_agreement=float(np.mean(np.sign(da[valid])==np.sign(db[valid]))) if valid.any() else None,nonflat_intervals=int(valid.sum())))
  runtime.append(dict(dataset=ds,full_jobs=len(inputs),light_jobs=n,light_measured_jobs=len(selected),light_configs=20,light_window_offset=off,nodes=','.join(map(str,sorted(q.nodes.unique()))),recorded_elapsed_seconds=check['elapsed_seconds'],sum_successful_config_seconds=check['successful_config_seconds'],mean_jct_difference_pct=float(paired.jct_difference_pct.mean()),max_abs_jct_difference_pct=float(abs(paired.jct_difference_pct).max())))
  for fn in ['manifest.json','checks.json']:shutil.copy2(source/fn,target/('light_'+fn))
  profiles[ds]=(f,q);allrows.extend([f,q]);print(ds,'inputs exported, validated',flush=True)
 pd.concat(allrows).to_csv(OUT/'all_metrics.csv',index=False);pd.DataFrame(runtime).to_csv(OUT/'runtime_and_scope.csv',index=False);pd.DataFrame(audit).to_csv(OUT/'trend_checks.csv',index=False)
 shutil.copy2(ROOT/'reproduction_results/figure7_paper_comparison/paper_curve_vertices.csv',OUT/'paper_reference_vertices_NOT_author_raw_results.csv')
 for actual in [False,True]:
  fig,axs=plt.subplots(2,4,figsize=(12,6.5));fig.subplots_adjust(left=.07,right=.985,top=.81,bottom=.17,wspace=.42,hspace=.75)
  fig.legend(handles=[Line2D([],[],color=c,label=p) for p,c in zip(POL,COL)],loc='upper center',bbox_to_anchor=(.52,.99),ncol=5,frameon=False)
  fig.legend(handles=[Line2D([],[],color='grey',lw=2,alpha=.5,label='Full trace: solid'),Line2D([],[],color='black',ls='--',marker='o',ms=4,label='Light: dashed + markers (40,000 jobs)')],loc='upper center',bbox_to_anchor=(.52,.935),ncol=2,frameon=False)
  metrics=['savings_per_hour','relative_savings_pct','avg_jct','cluster_utilization'];labels=['Savings / hour (2.5 x cost units)','Savings vs No-Wait (%)','Average JCT (hours)','Cluster utilization']
  x='offered_gpu_load' if actual else 'system_load'
  xmax=max(float(z[x].max()) for pair in profiles.values() for z in pair)*1.035
  for rr,(ds,(f,q)) in enumerate(profiles.items()):
   for j,(metric,label) in enumerate(zip(metrics,labels)):
    ax=axs[rr,j]
    for p,c,mark in zip(POL,COL,MARK):
     if j<2 and p=='No-Wait':continue
     a=f[f.policy==p].sort_values(x);b=q[q.policy==p].sort_values(x)
     ax.plot(a[x],a[metric],color=c,lw=1.8,alpha=.4)
     ax.plot(b[x],b[metric],color=c,lw=1,ls='--',marker=mark,ms=4,markerfacecolor='white')
    ax.set(xlabel='System Load (measured offered load)' if actual else 'System Load (full-trace reference)',ylabel=label,xlim=(0,xmax));ax.grid(alpha=.25);ax.spines[['top','right']].set_visible(False)
   fig.text(.52,axs[rr,0].get_position().y0-.10,'Helios (Venus)' if ds=='helios' else 'Philly',ha='center',fontsize=9)
  fig.text(.07,.022,'Light window: sparse points; peak unresolved. Percent omitted for near-zero full baseline; raw ratios remain in CSV.',fontsize=8)
  stem='figure7_light_actual_load' if actual else 'figure7_light_vs_full';fig.canvas.draw();require_matplotlib_panel_alignment(fig,json_out=str(OUT/f'{stem}.alignment.json'),strict=True)
  fig.savefig(OUT/f'{stem}.png',dpi=300);fig.savefig(OUT/f'{stem}.pdf');fig.savefig(OUT/f'{stem}.svg');plt.close(fig)
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,light_configs=40,full_configs=320,new_simulations_run=False,trace_and_simulator_hashes_match=True,input_window_and_measured_load_verified=True,elapsed_scope='Runtime values copied from recorded light-run logs; this export is not a new simulation',runtime=runtime),indent=2))
 print(json.dumps(runtime),flush=True)
if __name__=='__main__':main()
