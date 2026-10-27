import os
"""Test the explicit No-TE factor=0.25 in author notebook, separate from fig8.sh grid.

This is a source-discrepancy test, never a replacement for the released sweep.
"""
import contextlib,json,pickle,time,argparse
from pathlib import Path
import numpy as np
from run_fig8 import configurations,job_gen,run_simulator,load_jobs
ROOT=Path(__file__).resolve().parent
REPO_ROOT=ROOT.parents[1]
RESULTS=Path(os.environ.get('STARBURST_FIG8_RESULTS',str(ROOT/'results'))).resolve()
parser=argparse.ArgumentParser()
parser.add_argument('--trace-dir',type=Path)
args=parser.parse_args()
out=RESULTS/'notebook_factor_check'
out.mkdir(parents=True,exist_ok=True)
target=out/'helios_capacity_0.25.pkl'
if target.exists():
    print('Already complete',flush=True)
else:
    c=next(c for c in configurations('helios',300000) if c['waiting_policy']=='linear_capacity_filter_cpu-0.2')
    c['waiting_policy']='linear_capacity_filter_cpu-0.25'
    (out/'manifest.json').write_text(json.dumps(dict(config=c,
        purpose='Explicit factor 0.25 in fig8_pareto_end2end.ipynb marker condition; differs from fig8.sh factor 0.2',
        extra_case=True,not_part_of_full_grid=True),indent=2))
    print('START extra source-discrepancy test: Helios No-TE factor=0.25, 300000 jobs',flush=True)
    jobs=load_jobs(c['jobgen_spec'],args.trace_dir)
    import skyburst.simulator as simulator
    from tqdm import tqdm
    simulator.tqdm=lambda *a,**kw:tqdm(*a,**dict(kw,disable=True))
    np.random.seed(1337)
    with (out/'simulator.txt').open('w') as f,contextlib.redirect_stdout(f),contextlib.redirect_stderr(f):
        r=run_simulator(jobs,c)
    with target.open('wb') as f:pickle.dump(r,f)
    print('DONE',r['stats'],flush=True)
