"""Audit Figure 14 checkpoints; render the original notebook only after completion."""
import argparse, gzip, hashlib, json, os, pickle, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from skyburst import utils

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-only', action='store_true')
    args = parser.parse_args()
    source = ROOT/'reproduction_results/ralph/philly_data_gravity'
    manifest = json.loads((source/'manifest.json').read_text())
    assert len(manifest['configs']) == 192
    for name, digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    trace = Path.home()/'philly-traces/trace-data/cluster_job_log'
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == manifest['trace_sha256']
    # Snapshot completed scalar checkpoints only; an in-flight pickle is excluded.
    indexes = [i for i in range(192) if (source/f'run_{i:04}.json').exists()]
    if not args.audit_only and len(indexes) != 192:
        raise RuntimeError(f'Incomplete sweep: {len(indexes)}/192; use --audit-only')
    rows, audit = [], []
    for i in indexes:
        config = manifest['configs'][i]
        with gzip.open(source/f'run_{i:04}.pkl.gz', 'rb') as f:
            result = pickle.load(f)
        spec = result['simulator_spec']
        policy, factor = config['waiting_policy'].rsplit('-', 1)
        assert spec['waiting_policy'] == policy and spec['waiting_factor'] == float(factor)
        assert all(spec[k] == v for k, v in config.items() if k != 'waiting_policy')
        scalar = json.loads((source/f'run_{i:04}.json').read_text())
        n = len(result['idx']); warm = spec['warmup_jobs']
        assert scalar['index'] == i and scalar['jobs'] == n and n > 2*warm
        assert spec['jobgen_spec']['dataset'] == 'philly'
        mask = (result['idx'] >= warm) & (result['idx'] <= n-warm)
        runtimes = result['runtime'].copy()
        # Arrays precede the original simulator's data-gravity accounting step.
        if spec['data_gravity'] != -1:
            runtimes = runtimes + (result['state']=='TIMEOUT-CLOUD')*spec['data_gravity']
        recomputed = float(np.mean((result['start']-result['arrival']+runtimes)[mask]))
        error = abs(recomputed-float(result['stats']['avg_jct']))
        assert error < 1e-7
        assert all(np.isfinite(v) and scalar[k] == float(v) for k, v in result['stats'].items())
        audit.append(dict(index=i, jobs=n, measured_jobs=int(mask.sum()), jct_error_hours=error))
        rows.append(utils.flatten_dict(dict(simulator_spec=spec, stats=result['stats']), preserve_name=True))
    out = ROOT/'reproduction/report/fig14_local'
    (out/'figures/evaluation').mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out/'metrics.csv', index=False)
    pd.DataFrame(audit).to_csv(out/'audit.csv', index=False)
    checks = dict(completed_audited=len(rows), expected=192, complete=len(rows)==192,
                  source_and_trace_hashes_match=True, configurations_match=True,
                  jobs_each=sorted({a['jobs'] for a in audit}),
                  max_recomputed_jct_error_hours=max(a['jct_error_hours'] for a in audit),
                  plot_source='Released Figure 14 appendix notebook cells 15 and 16',
                  plot_rendered=False, paper_numeric_comparison='pending')
    if not args.audit_only:
        notebook = json.loads((ROOT/'skyburst/notebooks/appendix.ipynb').read_text())
        env = dict(plt=plt, np=np, pd=pd, data_df=df)
        previous = Path.cwd()
        try:
            os.chdir(out)
            exec(''.join(notebook['cells'][15]['source']), env)
            exec(''.join(notebook['cells'][16]['source']), env)
            plt.gcf().savefig(out/'figure14_local.png', dpi=200, bbox_inches='tight')
            plt.close('all')
        finally:
            os.chdir(previous)
        checks['plot_rendered'] = True
    (out/'checks.json').write_text(json.dumps(checks, indent=2))
    print(json.dumps(checks))

if __name__ == '__main__':
    main()
