"""Figure 9: released grid, original simulator, resumable summary checkpoints."""
import argparse, contextlib, hashlib, itertools, json, re, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from skyburst import job_gen, run_simulator
from skyburst.simulator import DEFAULT_SIMULATOR_SPEC
from skyburst.filter_config import apply_filter_config
from skyburst.traces.helios import load_helios_traces

def grid(total, warmup):
    script = (ROOT/'simulator_scripts/fig9.sh').read_text().replace('\\\n', ' ')
    rates = [int(x) for x in re.search(r'--arrival (.*?)--', script, re.S)[1].split()]
    policies = re.search(r'--waiting_policy (.*?)--', script, re.S)[1].split()
    configs = []
    for rate, policy, threshold, ratio in itertools.product(rates, policies, [-1,.25], [-1,3]):
        c = dict(DEFAULT_SIMULATOR_SPEC)
        c.update(cpus_per_node=48, cluster_size=64, loop=1, sched_alg='fifo', waiting_policy=policy,
                 long_job_thres=threshold, preempt_cloud_ratio=ratio, warmup_jobs=warmup,
                 jobgen_spec=dict(dataset='helios_gen', arrival_rate=rate, cv_factor=1.,total_jobs=total,seed=1994))
        configs.append(c)
    return apply_filter_config('ablate_waiting_policy', configs)

def label(c):
    p = c['waiting_policy']
    if p.startswith('zero'): return 'No-Wait'
    if p.startswith('constant'): return 'Constant-Wait'
    if p.startswith('linear_cost'): return 'Compute-Wait'
    if p.startswith('linear_runtime'): return 'Runtime-Wait'
    return 'Star-Wait' if c['long_job_thres']>0 else 'Resource-Wait'

def write_json(p, data):
    tmp = p.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2), encoding='utf8')
    tmp.replace(p)

def plot(out, expected, total):
    rows = [json.loads(p.read_text()) for p in sorted(out.glob('run_*.json'))]
    df = pd.DataFrame(rows)
    if df.empty: return
    df['baseline_cost'] = df.arrival_rate.map(df[df.policy=='No-Wait'].set_index('arrival_rate').total_cloud_cost)
    df['cost_savings_usd'] = 2.5*(df.baseline_cost-df.total_cloud_cost)
    maximum = df.cost_savings_usd.max()
    df['normalized_cost_savings'] = df.cost_savings_usd/maximum if maximum>0 else 0.
    df.to_csv(out/'summary.csv', index=False)
    fig, axes = plt.subplots(1,2,figsize=(12,4))
    colors=['tab:blue','tab:orange','tab:green','tab:brown','tab:purple','tab:red']
    names=['No-Wait','Constant-Wait','Runtime-Wait','Resource-Wait','Star-Wait','Compute-Wait']
    for name,color in zip(names,colors):
        g=df[df.policy==name].sort_values('system_load')
        for ax,col in zip(axes,['normalized_cost_savings','avg_jct']):
            ax.plot(g.system_load,g[col],'-o',color=color,label=name,ms=3)
    for ax,y in zip(axes,['Normalized cost savings','Average JCT (hours)']):
        ax.set(xlabel='System load (s)',ylabel=y); ax.grid(alpha=.3)
    axes[1].legend(fontsize=8,ncol=2)
    fig.suptitle(f'Figure 9 local simulator | {len(rows)}/{expected} configurations | {total:,} jobs/run')
    fig.tight_layout()
    fig.savefig(out/'figure9_local.png',dpi=200); plt.close(fig)
    write_json(out/'status.json',dict(completed=len(rows),expected=expected,complete=len(rows)==expected,
        scope='full' if total==300000 else 'smoke',normalization='Maximum observed savings; provisional until sweep complete'))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--trace-dir',type=Path,required=True)
    p.add_argument('--out',type=Path,default=ROOT/'reproduction_results/fig09')
    p.add_argument('--total-jobs',type=int,default=300000)
    p.add_argument('--warmup',type=int,default=5000)
    p.add_argument('--max-configs',type=int)
    p.add_argument('--dry-run',action='store_true')
    a=p.parse_args(); configs=grid(a.total_jobs,a.warmup)
    if a.dry_run: print('Configurations:',len(configs)); return
    if a.total_jobs<=2*a.warmup+1: p.error('Too few jobs for warmup')
    a.out.mkdir(parents=True,exist_ok=True)
    manifest=dict(configs=configs,trace_sha256=hashlib.sha256((a.trace_dir/'cluster_log.csv').read_bytes()).hexdigest(),
        source_sha256={n:hashlib.sha256((ROOT/'skyburst'/n).read_bytes()).hexdigest() for n in ['simulator.py','cluster.py','waiting_policy.py','job_generator.py','filter_config.py']},seed=1994)
    mp=a.out/'manifest.json'
    if mp.exists() and json.loads(mp.read_text())!=manifest: raise ValueError('Incompatible resume manifest')
    write_json(mp,manifest)
    traces=load_helios_traces(str(a.trace_dir)); executed=0
    import skyburst.simulator as sim
    from tqdm import tqdm
    sim.tqdm=lambda *args,**kw:tqdm(*args,**dict(kw,disable=True))
    for rate, group in itertools.groupby(configs,key=lambda c:c['jobgen_spec']['arrival_rate']):
        group=list(group)
        pending=[(configs.index(c),c) for c in group if not (a.out/f'run_{configs.index(c):03}.json').exists()]
        if not pending: continue
        jobs=job_gen.generate_helios_jobs(traces,**{k:v for k,v in group[0]['jobgen_spec'].items() if k!='dataset'})
        volume=float(np.mean([j.num_gpus*j.runtime for j in jobs]))
        for idx,c in pending:
            print(f'START {idx+1}/{len(configs)} arrival={rate} {label(c)}',flush=True)
            start=time.time(); np.random.seed(1994)
            with (a.out/f'run_{idx:03}.log').open('w',encoding='utf8') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
                result=run_simulator(jobs,c)
            stats={k:float(v) for k,v in result['stats'].items()}
            if not all(np.isfinite(v) for v in stats.values()): raise ValueError('Non-finite metrics')
            row=dict(index=idx,arrival_rate=rate,policy=label(c),system_load=rate*volume/512,
                     seconds=time.time()-start,jobs=len(jobs),**stats)
            write_json(a.out/f'run_{idx:03}.json',row)
            plot(a.out,len(configs),a.total_jobs)
            print(f'DONE {idx+1}/{len(configs)} {row["seconds"]:.1f}s',flush=True)
            del result
            executed+=1
            if a.max_configs and executed>=a.max_configs: return
    print('COMPLETE',flush=True)

if __name__=='__main__': main()
