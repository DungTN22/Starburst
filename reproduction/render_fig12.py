"""Audit Figure 12 checkpoints; render the original notebook only after completion."""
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
    source = ROOT/'reproduction_results/ralph/ablate_jct_percentile'
    manifest = json.loads((source/'manifest.json').read_text())
    assert len(manifest['configs']) == 96
    for name, digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    trace = Path.home()/'HeliosData/data/Venus/cluster_log.csv'
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == manifest['trace_sha256']
    # Snapshot completed scalar checkpoints only; an in-flight pickle is excluded.
    indexes = [i for i in range(96) if (source/f'run_{i:04}.json').exists()]
    if not args.audit_only and len(indexes) != 96:
        raise RuntimeError(f'Incomplete sweep: {len(indexes)}/96; use --audit-only')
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
        assert spec['jobgen_spec']['dataset'] == 'helios'
        mask = (result['idx'] >= warm) & (result['idx'] <= n-warm)
        recomputed = float(np.mean((result['start']-result['arrival']+result['runtime'])[mask]))
        waits = (result['start']-result['arrival'])[mask]
        jcts = waits + result['runtime'][mask]
        measured = {'avg_jct':recomputed, 'avg_waiting':float(np.mean(waits)),
                    '90_wait':float(np.percentile(waits,90,method='nearest')),
                    '99_wait':min(24,float(np.percentile(waits,99,method='nearest'))),
                    '90_jct':float(np.percentile(jcts,90,method='nearest')),
                    '99_jct':float(np.percentile(jcts,99,method='nearest'))}
        error = max(abs(v-float(result['stats'][k])) for k,v in measured.items())
        assert error < 1e-7
        assert all(np.isfinite(v) and scalar[k] == float(v) for k, v in result['stats'].items())
        audit.append(dict(index=i, jobs=n, measured_jobs=int(mask.sum()), max_metric_error_hours=error))
        rows.append(utils.flatten_dict(dict(simulator_spec=spec, stats=result['stats']), preserve_name=True))
    out = ROOT/'reproduction/report/fig12_local'
    (out/'figures/evaluation').mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out/'metrics.csv', index=False)
    pd.DataFrame(audit).to_csv(out/'audit.csv', index=False)
    checks = dict(completed_audited=len(rows), expected=96, complete=len(rows)==96,
                  source_and_trace_hashes_match=True, configurations_match=True,
                  jobs_each=sorted({a['jobs'] for a in audit}),
                  max_recomputed_metric_error_hours=max(a['max_metric_error_hours'] for a in audit),
                  plot_source='Released Figure 12 notebook cells 3-6 and 8-11',
                  plot_rendered=False, paper_numeric_comparison='pending', caveat='Notebook solid curve labelled 50% uses mean, not median; 99_wait capped at 24 hours in simulator')
    if not args.audit_only:
        notebook = json.loads((ROOT/'skyburst/notebooks/fig12_ablate_jct_percentile.ipynb').read_text())
        env = dict(plt=plt, np=np, pd=pd, helios_jct_df=df)
        previous = Path.cwd()
        try:
            os.chdir(out)
            for definition, call, name in [(3,4,'wait90'),(5,6,'jct90'),(8,9,'wait99'),(10,11,'jct99')]:
                exec(''.join(notebook['cells'][definition]['source']), env)
                exec(''.join(notebook['cells'][call]['source']), env)
                plt.gcf().savefig(out/f'{name}.png', dpi=200, bbox_inches='tight')
                plt.close('all')
            fig, axes = plt.subplots(2,2,figsize=(12,10))
            for ax, name in zip(axes.flat, ['wait90','wait99','jct90','jct99']):
                ax.imshow(plt.imread(out/f'{name}.png')); ax.axis('off')
            fig.tight_layout()
            fig.savefig(out/'figure12_local.png',dpi=180,bbox_inches='tight')
            plt.close(fig)
        finally:
            os.chdir(previous)
        checks['plot_rendered'] = True
    (out/'checks.json').write_text(json.dumps(checks, indent=2))
    print(json.dumps(checks))

if __name__ == '__main__':
    main()

