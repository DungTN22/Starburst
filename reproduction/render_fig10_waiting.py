"""Render completed Figure 10 waiting-policy sweep with the released notebook."""
import gzip, hashlib, json, os, pickle, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from skyburst import utils

def main():
    source=ROOT/'reproduction_results/ralph/ablate_waiting_policies_pareto'
    manifest=json.loads((source/'manifest.json').read_text())
    assert len(manifest['configs']) == 88, 'Expected the full 88-configuration sweep'
    for name,digest in manifest['source_sha256'].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest, name
    trace=Path.home()/'HeliosData/data/Venus/cluster_log.csv'
    assert hashlib.sha256(trace.read_bytes()).hexdigest()==manifest['trace_sha256'], 'Trace hash mismatch'
    rows=[]; audit=[]
    for i in range(len(manifest['configs'])):
        with gzip.open(source/f'run_{i:04}.pkl.gz','rb') as f:r=pickle.load(f)
        spec=r['simulator_spec']; n=len(r['idx']); warm=spec['warmup_jobs']
        config=manifest['configs'][i]
        policy,factor=config['waiting_policy'].rsplit('-',1)
        assert spec['waiting_policy']==policy and spec['waiting_factor']==float(factor)
        assert all(spec[k]==v for k,v in config.items() if k!='waiting_policy'), i
        assert n==300000 and np.array_equal(r['idx'],np.arange(n)), i
        assert n>2*warm and all(np.isfinite(v) for v in r['stats'].values()), i
        scalar=json.loads((source/f'run_{i:04}.json').read_text())
        assert scalar['index']==i and scalar['jobs']==n, i
        assert all(scalar[k]==float(v) for k,v in r['stats'].items()), i
        mask=(r['idx']>=warm)&(r['idx']<=n-warm)
        recomputed=float(np.mean((r['start']-r['arrival']+r['runtime'])[mask]))
        audit.append(dict(index=i,jobs=n,jct_error_hours=abs(recomputed-float(r['stats']['avg_jct']))))
        # This panel only uses scalar configuration and metrics: do not retain
        # job arrays in memory after independently recomputing JCT.
        rows.append(utils.flatten_dict(dict(simulator_spec=spec,stats=r['stats']),preserve_name=True))
    out=ROOT/'reproduction/report/fig10_local'; (out/'figures/evaluation').mkdir(parents=True,exist_ok=True)
    df=pd.DataFrame(rows); df.to_csv(out/'waiting_policy_metrics.csv',index=False)
    pd.DataFrame(audit).to_csv(out/'waiting_policy_audit.csv',index=False)
    maximum=max(x['jct_error_hours'] for x in audit)
    if maximum>1e-7:raise ValueError('JCT audit failed')
    notebook=json.loads((ROOT/'skyburst/notebooks/fig10_ablate_pareto.ipynb').read_text())
    env=dict(plt=plt,np=np,pd=pd,waiting_policy_pareto_df=df)
    previous=Path.cwd()
    try:
        os.chdir(out)
        exec(''.join(notebook['cells'][3]['source']),env)
        exec(''.join(notebook['cells'][4]['source']),env)
        plt.gcf().savefig(out/'figure10a_waiting_policy_local.png',dpi=200,bbox_inches='tight')
        plt.close('all')
    finally:os.chdir(previous)
    (out/'checks.json').write_text(json.dumps(dict(configurations=len(rows),expected=88,
        source_and_trace_hashes_match=True,configurations_match=True,scalar_checkpoints_match=True,
        all_present=True,jobs_each=300000,max_recomputed_jct_error_hours=maximum,
        plot_source='Released Figure 10 notebook cells 3 and 4',
        paper_numeric_comparison='pending',other_panel='See oo_checks.json for the separately audited OO/No-OO sweep'),indent=2))
    print('PASS',len(rows),maximum)

if __name__=='__main__':main()
