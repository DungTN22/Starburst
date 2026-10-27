"""Run the original Starburst Figure 7 policies, without changing the simulator.

Example (full Venus trace, a reduced node grid):
python reproduce_fig7.py --trace-dir PATH_TO_VENUS --nodes 16 48 80 144
Use --limit 10000 --warmup 200 for a pipeline check, not a paper reproduction.
"""
import argparse
import contextlib
import hashlib
import itertools
import json
import pickle
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reproduction.figure_checks import require_matplotlib_panel_alignment
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none'})

from skyburst import job_gen, run_simulator
from skyburst.filter_config import helios_end2end_filter
from skyburst.simulator import DEFAULT_SIMULATOR_SPEC
from skyburst.traces.helios import load_helios_traces


def policy_specs(nodes):
    # Copy Figure 7's released shell script and filter, rather than retune policies.
    rows = []
    for n, policy, queue, threshold, loop, ratio in itertools.product(
        nodes, ['zero-1', 'constant-0.454', 'linear_cost_filter_cpu-0.04',
                'linear_capacity_filter_cpu-0.234'],
        [10, 1000000], [-1, .25], [0, 1], [-1, 3]):
        rows.append(dict(cluster_size=n, waiting_policy=policy,
                         max_queue_length=queue, long_job_thres=threshold,
                         loop=loop, preempt_cloud_ratio=ratio))
    return helios_end2end_filter(rows)


def label(c):
    p = c['waiting_policy']
    if p.startswith('zero'): return 'No-Wait'
    if p.startswith('constant'):
        return 'Constant-Wait + No-SJ' if c['long_job_thres'] > 0 else 'Constant-Wait'
    return 'Starburst (No-TE)' if p.startswith('linear_capacity') else 'Starburst'


def worker(task):
    cache, conf, output = task
    with open(cache, 'rb') as f:
        jobs = pickle.load(f)  # trusted cache produced by this script only
    np.random.seed(1994)
    start = time.perf_counter()
    # Keep the original simulator's progress and console output in a per-run file.
    with open(str(output) + '.txt', 'w', encoding='utf8') as log:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            result = run_simulator(jobs, conf)
    with open(output.with_suffix('.tmp'), 'wb') as f:
        pickle.dump(result, f)
    output.with_suffix('.tmp').replace(output)
    return dict(nodes=conf['cluster_size'], policy=label(conf),
                elapsed_seconds=time.perf_counter()-start, **result['stats'])


def plot(rows, manifest, out):
    df = pd.DataFrame(rows)
    base = df[df.policy == 'No-Wait'].set_index('nodes').total_cloud_cost
    df['baseline_cost'] = df.nodes.map(base)
    df['savings_pct_raw'] = np.where(df.baseline_cost > 0,
        100*(1-df.total_cloud_cost/df.baseline_cost), np.nan)
    # The released notebook suppresses relative savings at very low baseline cost.
    df['savings_pct_notebook'] = np.where(df.baseline_cost <= 10000, 0,
                                        df.savings_pct_raw)
    df['savings_cost_units'] = df.baseline_cost-df.total_cloud_cost
    # Original notebook's published normalization constants for the full trace.
    volume = 1853756.1241666232 if manifest['limit'] == 0 else manifest['gpu_hours']
    span = 4651.911388888889 if manifest['limit'] == 0 else manifest['arrival_span_hours']
    df['system_load'] = volume/(span*df.nodes*8)
    df['savings_usd_notebook'] = 2.5*df.savings_cost_units
    df.to_csv(out/'summary.csv', index=False)
    # Fail visibly if any run was lost or a non-finite metric reached the plot.
    expected = {(n, label(c)) for c in policy_specs(manifest['nodes'])
                for n in [c['cluster_size']]}
    actual = set(zip(df.nodes,df.policy))
    if actual != expected or len(df) != len(expected):
        raise ValueError('Incomplete or duplicate policy/node results.')
    if not np.isfinite(df[['total_cloud_cost','avg_jct','cluster_utilization']]).all().all():
        raise ValueError('Non-finite simulator statistics.')
    audit = {'runs':len(df),'expected_runs':len(expected),
             'all_policy_node_pairs_present':True,
             'baseline_costs_nonnegative':bool((df.baseline_cost>=0).all()),
             'trace_matches_notebook':manifest.get('paper_notebook_trace_check'),
             'not_a_full_figure_reproduction':True,
             'reason':'Helios panel only; no numeric comparison against published logs yet.'}
    (out/'checks.json').write_text(json.dumps(audit,indent=2),encoding='utf8')
    colors = {'No-Wait':'tab:blue', 'Constant-Wait':'tab:orange',
              'Constant-Wait + No-SJ':'tab:green', 'Starburst':'tab:red',
              'Starburst (No-TE)':'tab:purple'}
    fig, axs = plt.subplots(1, 4, figsize=(17, 4))
    columns = ['savings_usd_notebook','savings_pct_notebook','avg_jct','cluster_utilization']
    labels = ['Cost savings ($), notebook conversion','Cost savings (%)',
              'Average JCT (hours)','GPU cluster utilization']
    for name, g in df.groupby('policy', sort=False):
        g = g.sort_values('system_load')
        for i, (col, title) in enumerate(zip(columns, labels)):
            if i < 2 and name == 'No-Wait': continue
            axs[i].plot(g.system_load, g[col], '-o', label=name, color=colors[name], ms=4)
            axs[i].set(xlabel='System load (s)', ylabel=title)
    for ax in axs:
        ax.grid(alpha=.3)
        ax.spines[['top','right']].set_visible(False)
    handles, names = axs[2].get_legend_handles_labels()
    fig.legend(handles,names,loc='upper center',ncol=5,frameon=False)
    scope = 'FULL HELIOS TRACE / NODE GRID RECORDED IN MANIFEST' if manifest['limit']==0 else 'PIPELINE CHECK / TRUNCATED TRACE'
    fig.text(.5,.01,scope+' — Original simulator and released Figure 7 policies.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.05,1,.87))
    require_matplotlib_panel_alignment(fig, json_out=str(out/'figure7.alignment.json'))
    for suffix in ['png','pdf','svg']:
        fig.savefig(out/f'figure7_helios.{suffix}',dpi=300,bbox_inches='tight')
    plt.close(fig)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--trace-dir', type=Path)
    p.add_argument('--dry-run', action='store_true')
    p.add_argument('--nodes', type=int, nargs='+', default=[16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60, 64, 68, 72, 76, 80, 84, 88, 92, 96, 100, 104, 108, 112, 116, 120, 124, 132, 136, 140, 144])
    p.add_argument('--limit',type=int,default=0,help='0 means full processed trace')
    p.add_argument('--warmup',type=int,default=5000)
    p.add_argument('--workers',type=int,default=2)
    p.add_argument('--resume',action='store_true',help='Reuse completed runs with matching manifest')
    p.add_argument('--out',type=Path,default=Path('reproduction_results/fig7_helios'))
    args = p.parse_args()
    if args.dry_run:
        print(json.dumps({'dataset': 'helios', 'nodes': args.nodes, 'configurations': len(policy_specs(args.nodes))}, indent=2))
        return
    if args.trace_dir is None:
        p.error('--trace-dir is required unless --dry-run is used')
    if args.workers < 1:
        p.error('--workers must be positive')
    out = args.out.resolve(); out.mkdir(parents=True,exist_ok=True)
    previous = json.loads((out/'manifest.json').read_text()) if args.resume and (out/'manifest.json').exists() else None
    trace = args.trace_dir.resolve()/'cluster_log.csv'
    jobs = job_gen.process_helios_jobs(load_helios_traces(str(trace.parent)))
    full_count = len(jobs)
    if args.limit: jobs = jobs[:args.limit]
    if len(jobs) <= 2*args.warmup+1:
        raise ValueError('Too few jobs for warmup at both ends. Lower --warmup.')
    manifest = dict(trace=str(trace),sha256=hashlib.sha256(trace.read_bytes()).hexdigest(),
        full_processed_jobs=full_count,jobs=len(jobs),limit=args.limit,warmup=args.warmup,
        nodes=args.nodes,seed=1994,gpu_hours=sum(j.num_gpus*j.runtime for j in jobs),
        arrival_span_hours=jobs[-1].arrival-jobs[0].arrival,
        git_commit=subprocess.check_output(['git','-C',str(REPO_ROOT),'rev-parse','HEAD'],text=True).strip(),
        source_files=['simulator_scripts/fig7.sh','skyburst/filter_config.py',
                      'skyburst/notebooks/fig7_simulator_end2end.ipynb'],
        caveats=['Only Helios panel is run; Philly requires its original trace.',
                 'Node grid may be smaller than paper; default full-trace load uses notebook constants.',
                 'GPU/CPU weighted cost and $2.5 multiplier copied from released code, not current prices.',
                 'Original warmup boundary and accounting are intentionally unchanged.'])
    manifest['source_sha256'] = {path.relative_to(REPO_ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest() for path in [REPO_ROOT/'skyburst/simulator.py',REPO_ROOT/'skyburst/cluster.py', REPO_ROOT/'skyburst/job_generator.py',REPO_ROOT/'skyburst/waiting_policy.py', REPO_ROOT/'skyburst/filter_config.py']}
    manifest['adapter_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    # These reference totals validate the trace conversion, not scheduling results.
    manifest['paper_notebook_trace_check'] = {
        'gpu_hours_reference':1853756.1241666232,
        'arrival_span_hours_reference':4651.911388888889,
        'gpu_hours_match':bool(np.isclose(sum(j.num_gpus*j.runtime for j in jobs),1853756.1241666232)),
        'arrival_span_match':bool(np.isclose(jobs[-1].arrival-jobs[0].arrival,4651.911388888889))}
    cache = out/'jobs.pkl'
    with cache.open('wb') as f: pickle.dump(jobs,f)
    tasks=[]
    for conf in policy_specs(args.nodes):
        spec={**DEFAULT_SIMULATOR_SPEC,**conf,'gpus_per_node':8,'cpus_per_node':48,
              'warmup_jobs':args.warmup,'snapshot':False,
              'jobgen_spec':{'dataset':'helios','seed':1994}}
        tasks.append((cache,spec,out/f"{conf['cluster_size']}_{label(conf).replace(' ','_')}.pkl"))
    manifest['runs']=len(tasks)
    if previous:
        for key in ['sha256','jobs','limit','warmup','nodes','source_sha256']:
            if previous[key] != manifest[key]:
                raise ValueError(f'Cannot resume: manifest mismatch for {key}')
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(f'{len(jobs)} jobs; {len(tasks)} runs; output={out}',flush=True)
    rows=[]
    pending=[]
    for task in tasks:
        if args.resume and task[2].exists():
            with task[2].open('rb') as f: existing=pickle.load(f)
            rows.append(dict(nodes=task[1]['cluster_size'],policy=label(task[1]),
                             elapsed_seconds=float('nan'),**existing['stats']))
        else:
            pending.append(task)
    print(f'Reusing {len(rows)} completed runs; launching {len(pending)}',flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for future in as_completed([pool.submit(worker,t) for t in pending]):
            row=future.result();rows.append(row)
            pd.DataFrame(rows).to_csv(out/'progress.csv',index=False)
            print(f"{len(rows)}/{len(tasks)} {row['nodes']} {row['policy']} {row['elapsed_seconds']:.1f}s",flush=True)
    plot(rows,manifest,out)
    print('Finished: summary.csv, figure7_helios.png, figure7_helios.pdf',flush=True)


if __name__ == '__main__': main()\n