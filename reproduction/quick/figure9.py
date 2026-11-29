"""Small Figure 9 sweep for trend inspection; separate from full reproduction."""
import sys,time,json,contextlib,copy,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from reproduction.fig09.run_fig9 import grid,label
from skyburst import job_gen,run_simulator
from skyburst.traces.helios import load_helios_traces
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
 p=argparse.ArgumentParser();p.add_argument('--jobs',type=int,default=3000);p.add_argument('--plot-only',action='store_true');p.add_argument('--trace-dir',type=Path,required=True);a=p.parse_args()
 if a.jobs<100: p.error('jobs must be at least 100')
 start=time.perf_counter();out=ROOT/'reproduction_results/quick_fig09';out.mkdir(parents=True,exist_ok=True)
 if a.plot_only:
  df=pd.read_csv(out/'metrics.csv');trace=a.trace_dir;rows=df.to_dict('records')
 else:
  configs=grid(a.jobs,max(10,a.jobs//20));rates=sorted(set(c['jobgen_spec']['arrival_rate'] for c in configs))
  rates=[rates[i] for i in np.linspace(0,len(rates)-1,7,dtype=int)]
  configs=[c for c in configs if c['jobgen_spec']['arrival_rate'] in rates]
  trace=a.trace_dir;traces=load_helios_traces(str(trace))
  import skyburst.simulator as sim
  from tqdm import tqdm
  sim.tqdm=lambda *args,**kw:tqdm(*args,**dict(kw,disable=True))
  rows=[]
  with (out/'simulator.log').open('w') as log:
   for rate in rates:
    group=[c for c in configs if c['jobgen_spec']['arrival_rate']==rate]
    jobs=job_gen.generate_helios_jobs(traces,**{k:v for k,v in group[0]['jobgen_spec'].items() if k!='dataset'})
    volume=float(np.mean([j.num_gpus*j.runtime for j in jobs]))
    for c in group:
     np.random.seed(1994)
     with contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):r=run_simulator(jobs,c)
     stats={k:float(v) for k,v in r['stats'].items()};assert all(np.isfinite(v) for v in stats.values())
     rows.append(dict(policy=label(c),arrival_rate=rate,system_load=rate*volume/512,**stats))
  df=pd.DataFrame(rows);base=df[df.policy=='No-Wait'].set_index('arrival_rate').total_cloud_cost
  df['saving']=df.arrival_rate.map(base)-df.total_cloud_cost;den=df.saving.max();df['normalized_cost_savings']=df.saving/den if den>0 else 0
  df.to_csv(out/'metrics.csv',index=False)
 full=pd.read_csv(ROOT/'reproduction/report/fig09_local/metrics.csv')
 fb=full[full.policy=='No-Wait'].set_index('arrival_rate').total_cloud_cost
 full['saving']=full.arrival_rate.map(fb)-full.total_cloud_cost
 full['normalized_cost_savings']=full.saving/full.saving.max()
 fig,axs=plt.subplots(1,2,figsize=(12,4.4))
 for i,(policy,g) in enumerate(df.groupby('policy',sort=False)):
  color=f'C{i}';g=g.sort_values('system_load');f=full[full.policy==policy].sort_values('system_load')
  for ax,col in zip(axs,['normalized_cost_savings','avg_jct']):
   ax.plot(g.system_load,g[col],'-o',color=color,label=policy,ms=3)
   ax.plot(f.system_load,f[col],'--',color=color,alpha=.65)
 for ax,y in zip(axs,['Normalized cost savings','Average JCT (hours)']):ax.set(xlabel='System load',ylabel=y);ax.grid(alpha=.25)
 axs[1].legend(fontsize=7,ncol=2);fig.suptitle(f'Quick Figure 9: {a.jobs} jobs/config, {trace.parent.name}/{trace.name}; solid=quick, dashed=full local')
 fig.tight_layout();fig.savefig(out/f'comparison_{a.jobs}.png',dpi=160);plt.close(fig)
 elapsed=time.perf_counter()-start
 if not a.plot_only:
  import shutil,hashlib
  shutil.copy2(out/'metrics.csv',out/f'metrics_{a.jobs}.csv')
  provenance=dict(jobs=a.jobs,trace=str(trace.resolve()),trace_sha256=hashlib.sha256((trace/'cluster_log.csv').read_bytes()).hexdigest(),seed=1994,warmup=max(10,a.jobs//20),configs=len(rows))
  (out/f'provenance_{a.jobs}.json').write_text(json.dumps(provenance,indent=2))
 (out/('plot_timing.json' if a.plot_only else 'timing.json')).write_text(json.dumps(dict(elapsed_seconds=elapsed,plot_only=a.plot_only,jobs=a.jobs,trace=str(trace.resolve()),configs=len(rows),scope='Includes loading, simulation and plotting; quick trend demonstration, not full paper reproduction'),indent=2))
 print(json.dumps(dict(seconds=elapsed,configs=len(rows),image=str(out/f'comparison_{a.jobs}.png'))))
if __name__=='__main__':main()



