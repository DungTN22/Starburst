"""Audit completed scalar checkpoints and render with the released Fig. 9 notebook."""
import hashlib, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reproduction.fig09.run_fig9 import grid, label

def main():
    source = ROOT/'reproduction_results/fig09'
    manifest = json.loads((source/'manifest.json').read_text())
    configs = grid(300000, 5000)
    assert manifest['configs'] == configs, 'Configuration mismatch'
    for name, digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/'skyburst'/name).read_bytes()).hexdigest() == digest, name
    trace = Path.home()/'HeliosData/data/Venus/cluster_log.csv'
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == manifest['trace_sha256'], 'Trace hash mismatch'
    paths = sorted(source.glob('run_*.json'))
    assert len(paths) == len(configs) == 156
    rows = []
    for i, (path, config) in enumerate(zip(paths, configs)):
        row = json.loads(path.read_text())
        assert row['index'] == i and row['policy'] == label(config)
        assert row['arrival_rate'] == config['jobgen_spec']['arrival_rate'] and row['jobs'] == 300000
        assert all(np.isfinite(v) for v in row.values() if isinstance(v, (int, float)))
        policy, factor = config['waiting_policy'].rsplit('-', 1)
        row.update(waiting_policy=policy, waiting_factor=float(factor),
                   long_job_thres=config['long_job_thres'], preempt_cloud_ratio=config['preempt_cloud_ratio'],
                   cluster_size=config['cluster_size'], gpus_per_node=config['gpus_per_node'])
        rows.append(row)
    df = pd.DataFrame(rows)
    # The notebook only uses the mean GPU-runtime product. Preserve that exact
    # sufficient statistic from the runner, without pretending to retain job arrays.
    volumes = df.system_load*512/df.arrival_rate
    assert np.ptp(volumes) < 1e-10
    df['num_gpus'] = [np.array([1.0]) for _ in rows]
    df['runtime'] = [np.array([volumes.iloc[0]]) for _ in rows]
    out = ROOT/'reproduction/report/fig09_local'
    (out/'figures/evaluation').mkdir(parents=True, exist_ok=True)
    df.drop(columns=['num_gpus', 'runtime']).to_csv(out/'metrics.csv', index=False)
    notebook = json.loads((ROOT/'skyburst/notebooks/fig9_ablate_waiting_policy.ipynb').read_text())
    env = dict(plt=plt, np=np, pd=pd, waiting_policy_df=df)
    previous = Path.cwd()
    try:
        os.chdir(out)
        exec(''.join(notebook['cells'][3]['source']), env)
        exec(''.join(notebook['cells'][4]['source']), env)
        plt.gcf().savefig(out/'figure9_local.png', dpi=200, bbox_inches='tight')
        plt.close('all')
    finally:
        os.chdir(previous)
    checks = dict(configurations=156, expected=156, jobs_each=300000,
                  source_hashes_match=True, trace_hash_matches=True,
                  mean_gpu_runtime_hours=float(volumes.iloc[0]),
                  plot_source='Original notebook cells 3 and 4',
                  normalization='2.5*(No-Wait cost - policy cost), divided by maximum over all 156 configurations',
                  limitation='Only scalar checkpoints retained: independent per-job JCT recomputation unavailable',
                  paper_numeric_comparison='pending')
    (out/'checks.json').write_text(json.dumps(checks, indent=2))
    print('PASS: 156 configurations; manifest and trace verified; original notebook rendered')

if __name__ == '__main__':
    main()
