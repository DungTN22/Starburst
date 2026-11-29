"""Run full-trace configurations concurrently without changing simulator semantics."""
import argparse,contextlib,copy,json,os,subprocess,sys,time,msvcrt
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np
from skyburst import job_gen,run_simulator
from skyburst.traces.helios import load_helios_traces
from skyburst.traces.philly import load_philly_traces
from reproduction.quick.other_figures import atomic,variant
JOBS=None
def setup(trace,ds):
 global JOBS
 raw=load_helios_traces(str(Path(trace).parent)) if ds=='helios' else load_philly_traces(str(Path(trace).parent))
 JOBS=job_gen.process_helios_jobs(raw) if ds=='helios' else job_gen.process_philly_jobs(raw)
def execute(out,idx,original,warm):
 c=copy.deepcopy(original);c['warmup_jobs']=warm;n=len(JOBS);measured=JOBS[warm:n-warm+1];tic=time.perf_counter();np.random.seed(c['jobgen_spec'].get('seed',1994))
 with (Path(out)/f'run_{idx:04}.log').open('w') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):r=run_simulator(JOBS,c)
 stats={k:float(v) for k,v in r['stats'].items()};assert all(np.isfinite(v) for v in stats.values())
 mask=(r['idx']>=warm)&(r['idx']<=n-warm)
 err=abs(float(np.mean((r['start']-r['arrival']+r['runtime'])[mask]))-stats['avg_jct']);assert err<1e-8
 workload=dict(window_offset=0,source_jobs=n,warmup_jobs=warm,measured_jobs=len(measured),mean_runtime_hours=float(np.mean([j.runtime for j in measured])),offered_gpu_load=float(sum(j.runtime*j.num_gpus for j in measured)/max(measured[-1].arrival-measured[0].arrival,1e-9)/(c['cluster_size']*c['gpus_per_node'])))
 atomic(Path(out)/f'run_{idx:04}.json',dict(index=idx,variant=variant(original),seconds=time.perf_counter()-tic,jobs=n,jct_recompute_error=err,cluster_size=c['cluster_size'],**workload,**stats))
 return idx
def main():
 p=argparse.ArgumentParser();p.add_argument('--figure',required=True,choices=['07_helios','07_philly','12']);p.add_argument('--workers',type=int,default=3);p.add_argument('--out-base',type=Path,default=ROOT/'reproduction_results/quick_steady_v2/full_trace');a=p.parse_args();base=a.out_base;base.mkdir(parents=True,exist_ok=True);out=base/a.figure;out.mkdir(exist_ok=True);lock=(out/'parallel.lock').open('a+b');lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1);tic=time.perf_counter()
 args=[sys.executable,str(ROOT/'reproduction/quick/other_figures.py'),'--steady','--full-trace','--nodes','48','64','80','--points','3','--out',str(base),'--figures',a.figure]
 subprocess.run(args+['--prepare-only'],cwd=ROOT,check=True)
 m=json.loads((out/'manifest.json').read_text());pending=[(i,c) for i,c in zip(m['original_indices'],m['original_configs']) if not (out/f'run_{i:04}.json').exists()]
 for i,c in zip(m['original_indices'],m['original_configs']):
  cp=out/f'run_{i:04}.json'
  if cp.exists():
   row=json.loads(cp.read_text());assert row['index']==i and row['jobs']==m['jobs'] and row['warmup_jobs']==m['warmup'] and row['cluster_size']==c['cluster_size'] and row['jct_recompute_error']<1e-8,('Invalid checkpoint',cp)
   assert all(np.isfinite(row[k]) for k in ['avg_jct','avg_cloud_cost','total_cloud_cost','avg_waiting'])
 ds=m['original_configs'][0]['jobgen_spec']['dataset'];warm=m['warmup']
 with ProcessPoolExecutor(max_workers=a.workers,initializer=setup,initargs=(m['trace'],ds)) as pool:
  jobs=[pool.submit(execute,str(out),i,c,warm) for i,c in pending]
  for f in as_completed(jobs):print('DONE',a.figure,f.result(),flush=True)
 subprocess.run(args,cwd=ROOT,check=True)
 check=json.loads((out/'checks.json').read_text());check.update(elapsed_seconds=time.perf_counter()-tic,elapsed_scope='parallel invocation including worker startup, trace loading and rendering; includes resumed cache if any',workers=a.workers,cached_configs_at_start=len(m['original_indices'])-len(pending));atomic(out/'checks.json',check)
 print('COMPLETE parallel',a.figure,check['elapsed_seconds'],flush=True)
if __name__=='__main__':main()
