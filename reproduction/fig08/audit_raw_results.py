import os
"""Check saved simulation arrays against published metrics, without rerunning scheduling."""
import json, pickle, sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent
REPO_ROOT=ROOT.parents[1]
RESULTS=Path(os.environ.get('STARBURST_FIG8_RESULTS',str(ROOT/'results'))).resolve()
rows=[]
for dataset in ['philly','helios']:
    for path in sorted((RESULTS/f'{dataset}_300000').glob('run_*.pkl')):
        with path.open('rb') as f:r=pickle.load(f)
        c=r['simulator_spec'];n=len(r['idx']);w=c['warmup_jobs']
        assert n==300000 and np.array_equal(r['idx'],np.arange(n)),path
        assert c['jobgen_spec']['seed']==1337 and c['cluster_size']==64 and c['cpus_per_node']==48,path
        assert all(np.isfinite(v) for v in r['stats'].values()),path
        # Preserve the author's inclusive upper-index condition exactly.
        selected=(r['idx']>=w)&(r['idx']<=n-w)
        jct=r['start']-r['arrival']+r['runtime']
        value=float(np.mean(jct[selected]))
        error=abs(value-r['stats']['avg_jct'])
        assert error<1e-10,(path,error)
        assert np.all(r['start']>=r['arrival']-1e-8),path
        rows.append(dict(dataset=dataset,checkpoint=path.stem,total_jobs=n,
            selected_jct_jobs=int(selected.sum()),saved_jct=r['stats']['avg_jct'],
            recomputed_jct=value,absolute_error=error,pass_checks=True))
out=RESULTS
pd.DataFrame(rows).to_csv(out/'raw_result_audit.csv',index=False)
report=dict(checked_checkpoints=len(rows),total_jobs_each=300000,
    measured_jct_jobs_each=290001,max_jct_recompute_error=max(r['absolute_error'] for r in rows),
    all_passed=True,note='Inclusive upper bound is inherited from author simulator; no statistical correction applied')
(out/'raw_result_audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
