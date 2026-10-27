import os
"""Figure 8: original simulator, full released grid, per-configuration checkpoints."""
import argparse, contextlib, hashlib, itertools, json, os, pickle, re, sys, time, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[1]
RESULTS = Path(os.environ.get('STARBURST_FIG8_RESULTS', str(ROOT/'results'))).resolve()
UPSTREAM = REPO_ROOT
sys.path.insert(0, str(UPSTREAM))
import numpy as np
from skyburst import job_gen, run_simulator
from skyburst.filter_config import apply_filter_config
from skyburst.simulator import DEFAULT_SIMULATOR_SPEC
from skyburst.traces.helios import load_helios_traces
from skyburst.traces.philly import load_philly_traces


def load_jobs(spec, trace_dir=None):
    """Use author generators, optionally with an explicitly supplied trace path."""
    if trace_dir is None:
        return job_gen.load_processed_jobs(spec)
    kw={k:spec[k] for k in ['arrival_rate','cv_factor','total_jobs','seed']}
    if spec['dataset']=='helios_gen':
        return job_gen.generate_helios_jobs(load_helios_traces(str(trace_dir)),**kw)
    return job_gen.generate_philly_gpu_jobs(load_philly_traces(str(trace_dir)),**kw)


def configurations(dataset, total):
    text = (UPSTREAM/'simulator_scripts/fig8.sh').read_text()
    block = text.split('# Pareto curve: Helios Trace.')[0 if dataset == 'philly' else 1]
    policies = re.search(r'--waiting_policy (.*?)--', block, re.S).group(1)
    policies = policies.replace('\\', '').split()
    policies = [p.replace('inear_capacity_', 'linear_capacity_') if p.startswith('inear_') else p for p in policies]
    configs = []
    for policy, threshold, ratio, loop in itertools.product(policies, [-1, .25], [-1, 3], [0, 1]):
        c = dict(DEFAULT_SIMULATOR_SPEC)
        c.update(cluster_size=64, cpus_per_node=48, waiting_policy=policy,
                 long_job_thres=threshold, preempt_cloud_ratio=ratio, loop=loop,
                 jobgen_spec=dict(dataset=dataset+'_gen', arrival_rate=32 if dataset=='philly' else 36,
                                  cv_factor=1., total_jobs=total, job_runtime=4., seed=1337))
        configs.append(c)
    return apply_filter_config(dataset+'_pareto', configs)


def run(dataset, total, trace_dir=None, max_configs=None):
    if total <= 10000:
        raise ValueError('Measurement interval requires total_jobs > 2 * warmup_jobs')
    out = RESULTS/f'{dataset}_{total}'
    out.mkdir(parents=True, exist_ok=True)
    configs = configurations(dataset, total)
    manifest = dict(dataset=dataset, total_jobs=total, warmup_jobs=5000, seed=1337,
                    configurations=len(configs), upstream_commit='39a380a451619dd99bb03bbab14b8012f3f2bd4b',
                    corrections=['Remove stray shell backslash', 'inear_capacity_filter_cpu -> linear_capacity_filter_cpu'],
                    configs=configs)
    filename='cluster_job_log' if dataset=='philly' else 'cluster_log.csv'
    trace = trace_dir/filename if trace_dir else Path.home()/('philly-traces/trace-data/cluster_job_log' if dataset=='philly' else 'HeliosData/data/Venus/cluster_log.csv')
    manifest['trace'] = str(trace)
    manifest['trace_sha256'] = hashlib.sha256(trace.read_bytes()).hexdigest()
    manifest['simulator_sha256'] = hashlib.sha256((UPSTREAM/'skyburst/simulator.py').read_bytes()).hexdigest()
    manifest['source_sha256']={name:hashlib.sha256((UPSTREAM/'skyburst'/name).read_bytes()).hexdigest()
                              for name in ['simulator.py','job_generator.py','waiting_policy.py','filter_config.py','cluster.py']}
    manifest['max_configs_this_invocation']=max_configs
    old_path=out/'manifest.json'
    if old_path.exists():
        old=json.loads(old_path.read_text(encoding='utf8'))
        for key in ['trace_sha256','source_sha256','total_jobs','seed','warmup_jobs','configs']:
            # Older local checkpoints predate source_sha256; retain them when
            # the trace, grid, and measurement settings still match.
            if old.get(key) is None:
                continue
            if old.get(key)!=manifest.get(key):
                raise ValueError(f'Refusing incompatible resume: {key}. Choose a new --out directory.')
    (out/'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf8')
    print(f'Generating {dataset}: {total} jobs; {len(configs)} configurations', flush=True)
    jobs = load_jobs(configs[0]['jobgen_spec'],trace_dir)
    import skyburst.simulator as simulator
    from tqdm import tqdm
    simulator.tqdm = lambda *a, **kw: tqdm(*a, **dict(kw, disable=True))
    # Prioritize the released operating points, then interleave all four curves.
    # Checkpoint IDs remain the original filtered-grid indices.
    def priority(item):
        idx, c = item
        policy, factor = c['waiting_policy'].split('-')
        factor = float(factor)
        target = (1 if dataset=='philly' else .5) if policy=='constant' else (.08 if dataset=='philly' else .04) if 'cost' in policy else (.8 if dataset=='philly' else .2)
        return (0 if policy=='constant' and factor==0 and c['long_job_thres']==-1 else 1 if factor==target else 2 if factor==0 else 3, factor, idx)
    executed=0
    for idx, conf in sorted(enumerate(configs), key=priority):
        path = out/f'run_{idx:03}.pkl'
        if path.exists():
            continue
        start = time.time()
        print(f'START {idx+1}/{len(configs)} {conf["waiting_policy"]} SJ={conf["long_job_thres"]}', flush=True)
        np.random.seed(1337)
        with open(out/f'run_{idx:03}.txt', 'w', encoding='utf8') as log, contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            result = run_simulator(jobs, conf)
        assert all(np.isfinite(v) for v in result['stats'].values())
        assert result['stats']['system_utilization'] > 0
        with open(path.with_suffix('.tmp'), 'wb') as f:
            pickle.dump(result, f)
        path.with_suffix('.tmp').replace(path)
        print(f'DONE {idx+1}/{len(configs)} {time.time()-start:.1f}s {result["stats"]}', flush=True)
        subprocess.run([sys.executable, str(ROOT/'plot_fig8.py')], check=True)
        executed+=1
        if max_configs is not None and executed>=max_configs:
            print('STOP: requested partial pipeline check; not a complete paper reproduction',flush=True)
            return
    print('COMPLETE', dataset, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--dataset', choices=['helios','philly'], default='helios')
    p.add_argument('--total-jobs', type=int, default=300000)
    p.add_argument('--trace-dir',type=Path,help='Directory containing cluster_log.csv or cluster_job_log')
    p.add_argument('--out',type=Path,help='Parent output directory; separate subfolder per dataset/job count')
    p.add_argument('--dry-run',action='store_true',help='Inspect filtered grid without loading traces')
    p.add_argument('--max-configs',type=int,help='Run only this many new configurations, for pipeline checks')
    args = p.parse_args()
    if args.max_configs is not None and args.max_configs<1:p.error('--max-configs must be positive')
    if args.out:
        RESULTS=args.out.resolve()
        os.environ['STARBURST_FIG8_RESULTS']=str(RESULTS)
    if args.dry_run:
        configs=configurations(args.dataset,args.total_jobs)
        print(json.dumps(dict(dataset=args.dataset,total_jobs=args.total_jobs,configurations=len(configs)),indent=2))
    else:
        run(args.dataset,args.total_jobs,args.trace_dir,args.max_configs)
