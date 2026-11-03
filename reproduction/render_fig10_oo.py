"""Render and audit the completed OO/No-OO panel using the original notebook."""
import gzip, hashlib, json, os, pickle, sys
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
    source = ROOT/'reproduction_results/ralph/ablate_out_of_order_pareto'
    manifest = json.loads((source/'manifest.json').read_text())
    assert len(manifest['configs']) == 74
    for name, digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == digest, name
    trace = Path.home()/'philly-traces/trace-data/cluster_job_log'
    assert hashlib.sha256(trace.read_bytes()).hexdigest() == manifest['trace_sha256']
    rows, audit = [], []
    for i, config in enumerate(manifest['configs']):
        with gzip.open(source/f'run_{i:04}.pkl.gz', 'rb') as f:
            result = pickle.load(f)
        spec = result['simulator_spec']
        policy, factor = config['waiting_policy'].rsplit('-', 1)
        assert spec['waiting_policy'] == policy and spec['waiting_factor'] == float(factor)
        assert all(spec[k] == v for k, v in config.items() if k != 'waiting_policy')
        n = len(result['idx']); warm = spec['warmup_jobs']
        assert n == 300000 and np.array_equal(result['idx'],np.arange(n))
        scalar=json.loads((source/f'run_{i:04}.json').read_text())
        assert scalar['index']==i and scalar['jobs']==n, i
        assert all(scalar[k]==float(v) for k,v in result['stats'].items()), i
        mask = (result['idx'] >= warm) & (result['idx'] <= n-warm)
        recomputed = float(np.mean((result['start']-result['arrival']+result['runtime'])[mask]))
        error = abs(recomputed-float(result['stats']['avg_jct']))
        assert error < 1e-7
        assert all(np.isfinite(v) for v in result['stats'].values())
        audit.append(dict(index=i, jobs=n, measured_jobs=int(mask.sum()), jct_error_hours=error))
        rows.append(utils.flatten_dict(dict(simulator_spec=spec, stats=result['stats']), preserve_name=True))
    out = ROOT/'reproduction/report/fig10_local'
    (out/'figures/evaluation').mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(out/'oo_metrics.csv', index=False)
    pd.DataFrame(audit).to_csv(out/'oo_audit.csv', index=False)
    maximum=float(df.total_cloud_cost.max())
    baselines=df[(df.waiting_policy=='linear_cost') & (df.waiting_factor==0)]
    assert not baselines.empty, 'Missing zero-wait Compute-Wait baseline'
    baseline=float(baselines.total_cloud_cost.iloc[0])
    assert baseline>0 and np.allclose(baselines.total_cloud_cost,baseline,rtol=1e-12,atol=1e-7)
    normalization=df[['waiting_policy','waiting_factor','loop','long_job_thres',
                      'preempt_cloud_ratio','avg_jct','total_cloud_cost']].copy()
    normalization['notebook_normalized_cost']=normalization.total_cloud_cost/maximum
    normalization['zero_wait_relative_cost']=normalization.total_cloud_cost/baseline
    normalization.to_csv(out/'oo_normalization_audit.csv',index=False)
    peak=normalization.loc[normalization.total_cloud_cost.idxmax()].to_dict()
    notebook = json.loads((ROOT/'skyburst/notebooks/fig10_ablate_pareto.ipynb').read_text())
    env = dict(plt=plt, np=np, pd=pd, loop_pareto_df=df)
    previous = Path.cwd()
    try:
        os.chdir(out)
        exec(''.join(notebook['cells'][7]['source']), env)
        exec(''.join(notebook['cells'][8]['source']), env)
        plt.gcf().savefig(out/'figure10b_oo_local.png', dpi=200, bbox_inches='tight')
        plt.close('all')
    finally:
        os.chdir(previous)
    (out/'oo_checks.json').write_text(json.dumps(dict(
        configurations=74, expected=74, jobs_each=300000, source_and_trace_hashes_match=True,
        configurations_match=True, max_recomputed_jct_error_hours=max(a['jct_error_hours'] for a in audit),
        scalar_checkpoints_match=True,
        plot_source='Released Figure 10 notebook cells 7 and 8',
        normalization_denominator=maximum,
        zero_wait_cost=baseline,zero_wait_notebook_coordinate=baseline/maximum,
        maximum_cost_configuration=peak,
        normalization_scope='Original notebook maximum over all 74 configurations. Baseline-relative values are diagnostic only and do not replace the plotted values.',
        paper_numeric_comparison='pending'), indent=2))
    print('PASS: 74 configurations, hashes, configuration identity, per-job JCT audit')

if __name__ == '__main__':
    main()
