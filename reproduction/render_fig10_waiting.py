"""Render completed Figure 10 waiting-policy sweep with the released notebook."""
import gzip, json, os, pickle, sys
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
    rows=[]; audit=[]
    for i in range(len(manifest['configs'])):
        with gzip.open(source/f'run_{i:04}.pkl.gz','rb') as f:r=pickle.load(f)
        spec=r['simulator_spec']; n=len(r['idx']); warm=spec['warmup_jobs']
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
    (out/'checks.json').write_text(json.dumps(dict(configurations=len(rows),expected=len(manifest['configs']),
        all_present=True,jobs_each=300000,max_recomputed_jct_error_hours=maximum,
        plot_source='Released Figure 10 notebook cells 3 and 4',
        paper_numeric_comparison='pending',other_panel='See oo_checks.json for the separately audited OO/No-OO sweep'),indent=2))
    print('PASS',len(rows),maximum)

if __name__=='__main__':main()
