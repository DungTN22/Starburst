"""Audit Figure 16 checkpoints; render the original notebook only after completion."""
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
    parser.add_argument('--panel', choices=['scheduling','binpacking'], required=True)
    args = parser.parse_args()
    expected = 51 if args.panel == 'scheduling' else 34
    stage = 'sched_alg_pareto' if args.panel == 'scheduling' else 'binpack_pareto'
    source = ROOT/f'reproduction_results/ralph/{stage}'
    manifest = json.loads((source/'manifest.json').read_text())
    assert len(manifest['configs']) == expected
    for name, digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    trace = Path.home()/'philly-traces/trace-data/cluster_job_log'
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == manifest['trace_sha256']
    # Snapshot completed scalar checkpoints only; an in-flight pickle is excluded.
    indexes = [i for i in range(expected) if (source/f'run_{i:04}.json').exists()]
    if not args.audit_only and len(indexes) != expected:
        raise RuntimeError(f'Incomplete sweep: {len(indexes)}/{expected}; use --audit-only')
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
        assert spec['jobgen_spec']['dataset'] == 'philly_gen'
        mask = (result['idx'] >= warm) & (result['idx'] <= n-warm)
        recomputed = float(np.mean((result['start']-result['arrival']+result['runtime'])[mask]))
        error = abs(recomputed-float(result['stats']['avg_jct']))
        assert error < 1e-7
        assert all(np.isfinite(v) and scalar[k] == float(v) for k, v in result['stats'].items())
        audit.append(dict(index=i, jobs=n, measured_jobs=int(mask.sum()), jct_error_hours=error))
        rows.append(utils.flatten_dict(dict(simulator_spec=spec, stats=result['stats']), preserve_name=True))
    out = ROOT/f'reproduction/report/fig16_local/{args.panel}'
    (out/'figures/evaluation').mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out/'metrics.csv', index=False)
    pd.DataFrame(audit).to_csv(out/'audit.csv', index=False)
    checks = dict(completed_audited=len(rows), expected=expected, complete=len(rows)==expected,
                  source_and_trace_hashes_match=True, configurations_match=True,
                  jobs_each=sorted({a['jobs'] for a in audit}),
                  max_recomputed_jct_error_hours=max((a['jct_error_hours'] for a in audit), default=None),
                  plot_source='Released Figure 16 notebook: queue/binpacking notebook cells 3-4 or 7-8 (upstream fig15)',
                  plot_rendered=False, paper_numeric_comparison='pending')
    if not args.audit_only:
        notebook = json.loads((ROOT/'skyburst/notebooks/fig15_ablate_queue_binpack.ipynb').read_text())
        env = dict(plt=plt, np=np, pd=pd, **{'sched_alg_df' if args.panel=='scheduling' else 'binpack_df':df})
        previous = Path.cwd()
        try:
            os.chdir(out)
            exec(''.join(notebook['cells'][3 if args.panel=='scheduling' else 7]['source']), env)
            exec(''.join(notebook['cells'][4 if args.panel=='scheduling' else 8]['source']), env)
            plt.gcf().savefig(out/'figure16_local.png', dpi=200, bbox_inches='tight')
            plt.close('all')
        finally:
            os.chdir(previous)
        checks['plot_rendered'] = True
    (out/'checks.json').write_text(json.dumps(checks, indent=2))
    print(json.dumps(checks))

if __name__ == '__main__':
    main()

