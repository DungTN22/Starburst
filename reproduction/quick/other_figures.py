"""Quick comparisons from released configurations; no simulator changes or fitted curves."""
import argparse,contextlib,copy,hashlib,json,sys,time,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from skyburst import job_gen,run_simulator
from skyburst.simulator import DEFAULT_SIMULATOR_SPEC
from skyburst.traces.helios import load_helios_traces
from skyburst.traces.philly import load_philly_traces
from reproduction.fig08.run_fig8 import configurations
from reproduction.fig09.run_fig9 import label as label9
from reproduction.fig07 import run_helios,run_philly
import skyburst.simulator as sim
from tqdm import tqdm
sim.tqdm=lambda *args,**kw:tqdm(*args,**dict(kw,disable=True))
PLANS=[('10_waiting','ablate_waiting_policies_pareto'),('10_oo','ablate_out_of_order_pareto'),('11','philly_ablate_out_of_order'),('12','ablate_jct_percentile'),('13_helios','ablate_helios_waiting_budget'),('13_philly','ablate_philly_waiting_budget'),('14','philly_data_gravity'),('15','burst'),('16_queue','sched_alg_pareto'),('16_binpack','binpack_pareto')]

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def atomic(p,obj):
 q=p.with_suffix('.tmp');q.write_text(json.dumps(obj,indent=2),encoding='utf8');q.replace(p)
def variant(c):
 p=c['waiting_policy'];base=p.rsplit('-',1)[0]
 return f"{base};SJ={c.get('long_job_thres')};OO={c.get('loop')};DG={c.get('data_gravity')};CV={c['jobgen_spec'].get('cv_factor',1)};{c.get('sched_alg')}/{c.get('binpack_alg')};PCR={c.get('preempt_cloud_ratio')};Q={c.get('max_queue_length')};TE={c.get('time_estimator_error')}"
def subset(configs,axis,points):
 groups={}
 for i,c in enumerate(configs):
  # Keep each policy/OO/DG/CV/scheduling variant, sample only its sweep axis.
  k=variant(c)
  if axis=='arrival':v=c['jobgen_spec']['arrival_rate']
  elif axis=='factor':v=float(c['waiting_policy'].rsplit('-',1)[1])
  else:v=c['cluster_size']
  groups.setdefault(k,[]).append((v,i,c))
 chosen=[]
 for items in groups.values():
  items.sort(key=lambda x:(x[0],x[1]));positions=np.unique(np.linspace(0,len(items)-1,min(points,len(items)),dtype=int))
  chosen.extend(items[i] for i in positions)
 return sorted(chosen,key=lambda x:x[1])

def main():
 p=argparse.ArgumentParser();p.add_argument('--jobs',type=int,default=3000);p.add_argument('--points',type=int,default=4);p.add_argument('--figures',nargs='*');p.add_argument('--dry-run',action='store_true');p.add_argument('--steady',action='store_true');p.add_argument('--warmup',type=int,default=10000);p.add_argument('--out',type=Path);p.add_argument('--full-trace',action='store_true');p.add_argument('--nodes',type=int,nargs='*');p.add_argument('--prepare-only',action='store_true');a=p.parse_args()
 if a.jobs<200 or a.points<2:p.error('Require jobs>=200, points>=2')
 outbase=a.out or ROOT/'reproduction_results'/f'quick_all_{a.jobs}_{a.points}';outbase.mkdir(exist_ok=True)
 helios=ROOT/'data/helios_original/cluster_log.csv';philly=Path.home()/'philly-traces/trace-data/cluster_job_log'
 sources={'helios':helios,'philly':philly};raw={};allplans=[]
 for dataset,mod,full in [('helios',run_helios,ROOT/'check/runs/fig07_helios_full'),('philly',run_philly,ROOT/'reproduction_results/fig07_philly_full_1103')]:
  m=json.loads((full/'manifest.json').read_text());cfg=[]
  for v in mod.policy_specs(m['nodes']):
   c=copy.deepcopy(DEFAULT_SIMULATOR_SPEC);c.update(v);c.update(cpus_per_node=48,jobgen_spec={'dataset':dataset,'seed':1994},warmup_jobs=5000);cfg.append(c)
  allplans.append(('07_'+dataset,cfg,'nodes',full,m,'fig7'))
 for dataset in ['helios','philly']:
  full=ROOT/f'reproduction_results/fig08_full_1103/{dataset}_300000';m=json.loads((full/'manifest.json').read_text());allplans.append(('08_'+dataset,m['configs'],'factor',full,m,'fig8'))
 for name,folder in PLANS:
  full=ROOT/'reproduction_results/ralph'/folder;m=json.loads((full/'manifest.json').read_text());axis='nodes' if name in ['11','12','14'] else 'factor';allplans.append((name,m['configs'],axis,full,m,'ralph'))
 full=ROOT/'reproduction_results/fig09';m=json.loads((full/'manifest.json').read_text());allplans.append(('09',m['configs'],'arrival',full,m,'fig9'))
 for name,configs,axis,full,m,kind in allplans:
  if a.figures and name not in a.figures:continue
  if a.full_trace:
   assert a.nodes and (kind=='fig7' or name=='12')
   a.jobs=m['jobs'] if kind=='fig7' else 170384;a.warmup=m['warmup'] if kind=='fig7' else 5000;chosen=[(c['cluster_size'],i,c) for i,c in enumerate(configs) if c['cluster_size'] in a.nodes]
  elif a.nodes and kind=='fig7':
   chosen=[(c['cluster_size'],i,c) for i,c in enumerate(configs) if c['cluster_size'] in a.nodes]
   assert {v for v,_,_ in chosen}==set(a.nodes), ('Unknown Figure 7 node setting',a.nodes)
  else:chosen=subset(configs,axis,a.points)
  print(f'PLAN {name}: {len(chosen)} configs',flush=True)
  if a.dry_run:continue
  begin=time.perf_counter();out=outbase/name;out.mkdir(exist_ok=True)
  ds=configs[0]['jobgen_spec']['dataset'].split('_')[0];trace=sources[ds]
  expected=m.get('trace_sha256',m.get('sha256'));assert digest(trace)==expected,('Trace hash mismatch',name)
  # Require the simulator sources associated with the full result to match.
  for key,value in m.get('source_sha256',{}).items():
   path=Path(key);path=path if path.is_absolute() else ROOT/path
   if path.name in ['simulator.py','job_generator.py','cluster.py','waiting_policy.py','filter_config.py']:
    if not path.exists():path=ROOT/'skyburst'/path.name
    assert path.exists() and digest(path)==value,('Source mismatch',path)
  provenance=dict(name=name,jobs=a.jobs,points=a.points,trace=str(trace),trace_sha256=expected,source_sha256={str(x.relative_to(ROOT)):digest(x) for x in (ROOT/'skyburst').glob('*.py')},original_indices=[i for _,i,_ in chosen],original_configs=[c for _,_,c in chosen],mode='entire original trace; original warmup; sparse cluster-node sweep' if a.full_trace else 'centered contiguous window from original full workload; unchanged arrival rate; empty cluster with explicit warmup' if a.steady else ('synthetic smaller sample' if '_gen' in configs[0]['jobgen_spec']['dataset'] else 'chronological prefix of real trace; empty initial cluster'),steady=a.steady,warmup=a.warmup if a.steady else max(10,a.jobs//20))
  mp=out/'manifest.json'
  if mp.exists():assert json.loads(mp.read_text())==provenance,'Incompatible quick resume'
  atomic(mp,provenance)
  if a.prepare_only:continue
  if ds not in raw:raw[ds]=load_helios_traces(str(trace.parent)) if ds=='helios' else load_philly_traces(str(trace.parent))
  cache={};rows=[];refs=[];cached_count=sum((out/f'run_{i:04}.json').exists() for _,i,_ in chosen)
  ref7=pd.read_csv(full/'summary.csv') if kind=='fig7' else None
  for _,idx,original in chosen:
   dest=out/f'run_{idx:04}.json';c=copy.deepcopy(original);spec=c['jobgen_spec'];seed=spec.get('seed',1994);c['warmup_jobs']=a.warmup if a.steady else max(10,a.jobs//20)
   assert a.jobs>2*c['warmup_jobs']+1
   if '_gen' in spec['dataset'] and not a.steady:spec['total_jobs']=a.jobs
   key=json.dumps(spec,sort_keys=True)
   if not dest.exists():
    if key not in cache:
     if '_gen' in spec['dataset']:
      kw={k:spec[k] for k in ['arrival_rate','cv_factor','total_jobs','seed']};fn=job_gen.generate_helios_jobs if ds=='helios' else job_gen.generate_philly_gpu_jobs;cache[key]=fn(raw[ds],**kw)
     else:
      fn=job_gen.process_helios_jobs if ds=='helios' else job_gen.process_philly_jobs;cache[key]=fn(raw[ds]) if a.steady else fn(raw[ds])[:a.jobs]
    source_jobs=cache[key]
    offset=max(0,(len(source_jobs)-a.jobs)//2) if a.steady else 0
    jobs=copy.deepcopy(source_jobs[offset:offset+a.jobs]);arrival0=jobs[0].arrival
    for k,job in enumerate(jobs):job.idx=k;job.arrival-=arrival0
    warm=c['warmup_jobs'];measured=jobs[warm:len(jobs)-warm+1]
    workload=dict(window_offset=offset,source_jobs=len(source_jobs),warmup_jobs=warm,measured_jobs=len(measured),mean_runtime_hours=float(np.mean([j.runtime for j in measured])),offered_gpu_load=float(sum(j.runtime*j.num_gpus for j in measured)/max(measured[-1].arrival-measured[0].arrival,1e-9)/(c['cluster_size']*c['gpus_per_node'])))
    tic=time.perf_counter();np.random.seed(seed)
    with (out/f'run_{idx:04}.log').open('w') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):r=run_simulator(jobs,c)
    stats={k:float(v) for k,v in r['stats'].items()};assert all(np.isfinite(v) for v in stats.values())
    runtime=r['runtime'].copy()
    if c.get('data_gravity',-1)!=-1:runtime=runtime+(r['state']=='TIMEOUT-CLOUD')*c['data_gravity']
    mask=(r['idx']>=c['warmup_jobs'])&(r['idx']<=len(jobs)-c['warmup_jobs']);err=abs(float(np.mean((r['start']-r['arrival']+runtime)[mask]))-stats['avg_jct']);assert err<1e-8
    atomic(dest,dict(index=idx,variant=variant(original),seconds=time.perf_counter()-tic,jobs=len(jobs),jct_recompute_error=err,cluster_size=c['cluster_size'],**workload,**stats))
   row=json.loads(dest.read_text());row['variant']=variant(original);rows.append(row)
   if kind=='fig7':
    mod=run_helios if ds=='helios' else run_philly;z=ref7[(ref7.nodes==original['cluster_size'])&(ref7.policy==mod.label(original))];assert len(z)==1;ref=z.iloc[0].to_dict()
   elif kind=='fig8':
    ref=pd.read_csv(ROOT/'reproduction/report/fig08_fresh/figure8_summary.csv');ref=ref[(ref.dataset==ds)&(ref.checkpoint==f'run_{idx:03}')].iloc[0].to_dict()
   elif kind=='fig9':ref=json.loads((full/f'run_{idx:03}.json').read_text())
   else:ref=json.loads((full/f'run_{idx:04}.json').read_text())
   refs.append(dict(ref,index=idx,variant=variant(original),cluster_size=original['cluster_size']))
   print(f'DONE {name} {len(rows)}/{len(chosen)}',flush=True)
  quick=pd.DataFrame(rows);reference=pd.DataFrame(refs);quick.to_csv(out/'metrics.csv',index=False);reference.to_csv(out/'full_selected.csv',index=False)
  metrics=['avg_jct','90_jct','99_jct'] if name=='12' else ['normalized_cloud_cost','avg_jct']
  for df in [quick,reference]:
   den=reference.avg_cloud_cost.max();df['normalized_cloud_cost']=df.avg_cloud_cost/den if den else 0
  fig,axs=plt.subplots(1,len(metrics),figsize=(13,4.8),squeeze=False);axs=axs[0]
  for j,(key,g) in enumerate(quick.groupby('variant',sort=False)):
   f=reference[reference.variant==key];color=f'C{j%10}'
   for ax,metric in zip(axs,metrics):
    x='cluster_size' if axis=='nodes' else 'avg_jct';g=g.sort_values(x);f=f.sort_values(x)
    ax.plot(g[x],g[metric],'-o',color=color,ms=3,label=key);ax.plot(f[x],f[metric],'--',color=color,alpha=.65);ax.set(xlabel='Cluster nodes' if axis=='nodes' else 'Average JCT (hours)',ylabel=metric);ax.grid(alpha=.25)
  # Pareto cases need only cost vs JCT; second panel shows per-config JCT explicitly.
  if axis=='factor':
   axs[1].clear()
   for j,(key,g) in enumerate(quick.groupby('variant',sort=False)):
    f=reference[reference.variant==key];axs[1].plot(g['index'],g.avg_jct,'-o',color=f'C{j%10}',ms=3);axs[1].plot(f['index'],f.avg_jct,'--',color=f'C{j%10}',alpha=.65)
   axs[1].set(xlabel='Original configuration index (not continuous parameter)',ylabel='Average JCT (hours)');axs[1].grid(alpha=.25)
  axs[0].legend(fontsize=5,loc='best');fig.suptitle(f'Quick Figure {name}: {a.jobs} jobs; solid=quick, dashed=full local at same selected configurations',fontsize=10);fig.tight_layout();fig.savefig(out/'comparison.png',dpi=150);plt.close(fig)
  atomic(out/'checks.json',dict(complete=True,cached_configs_at_start=cached_count,elapsed_scope='current invocation including cache reads; excludes prior invocations and interruption' if cached_count else 'single invocation including load, simulation and initial plot',configs=len(rows),expected=len(chosen),elapsed_seconds=time.perf_counter()-begin,successful_config_seconds=sum(x['seconds'] for x in rows),jct_error_max=max(x['jct_recompute_error'] for x in rows),source_trace_hash_match=True,normalization='Cloud cost per simulated hour divided by the shared full-reference maximum' ,limitations='Sparse configurations. Full original trace with original warmup.' if a.full_trace else 'Reduced contiguous window and sparse configurations; warmup does not guarantee convergence. Full local reference is not direct paper data.',steady=a.steady,warmup_jobs=a.warmup if a.steady else max(10,a.jobs//20)))
  print(f'COMPLETE {name} {time.perf_counter()-begin:.1f}s',flush=True)
if __name__=='__main__':main()

