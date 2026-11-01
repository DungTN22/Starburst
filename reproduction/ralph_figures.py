"""Bounded Ralph-style sweep loop: original grids, checkpoints, retry, journal.

Uses author scripts as configuration sources. Results are new simulator runs;
reference PDFs are never used as measured data. Original source is not modified.
"""
import argparse, contextlib, gzip, hashlib, json, os, pickle, re, shlex
import shutil, sys, time, traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
from skyburst import job_gen, run_simulator, utils
from tqdm import tqdm
import skyburst.simulator as simulator
simulator.tqdm=lambda *a,**kw:tqdm(*a,**dict(kw,disable=True))

def atomic(path,data):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2),encoding='utf8'); tmp.replace(path)

def plans():
    # Preserve script names: fig14 is burstiness and fig15 is queue/binpacking.
    source=(ROOT/'run_simulator_sweep.py').read_text()
    prefix=source.split('    final_simulator_results = run_grid_search(run_configs)')[0]
    answer=[]
    for script in ['fig10.sh','fig11.sh','fig12.sh','fig13.sh','appendix.sh','fig14.sh','fig15.sh']:
        text=(ROOT/'simulator_scripts'/script).read_text().replace('\\\n',' ')
        blocks=re.findall(r'^python run_simulator_sweep.py\s+(.*?)(?=^python |\Z)',text,re.S|re.M)
        for block in blocks:
            # Only the paper's data-gravity appendix experiment is queued here.
            if script=='appendix.sh' and '--filter_name philly_data_gravity' not in block: continue
            clean=' '.join(line.split('#')[0] for line in block.splitlines())
            tokens=[t for t in shlex.split(clean) if t!='\\']
            corrections=[]
            for i,t in enumerate(tokens):
                if t=='contant-0.25': tokens[i]='constant-0.25'; corrections.append('contant-0.25 -> constant-0.25')
            argv=sys.argv
            try:
                sys.argv=['run_simulator_sweep.py',*tokens]
                ns={'__name__':'__main__','__file__':str(ROOT/'run_simulator_sweep.py')}
                exec(compile(prefix,str(ROOT/'run_simulator_sweep.py'),'exec'),ns)
            finally: sys.argv=argv
            name=Path(ns['args'].log).stem
            configs=list({json.dumps(c,sort_keys=True):c for c in ns['run_configs']}.values())
            answer.append(dict(name=name,script=script,configs=configs,corrections=corrections,
                duplicate_configs_removed=len(ns['run_configs'])-len(configs)))
    return answer

def plot_progress(out,rows,total):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    frame=pd.DataFrame(rows); frame.to_csv(out/'summary.csv',index=False)
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for policy,g in frame.groupby('waiting_policy'):
        axes[0].scatter(g.avg_jct,g.total_cloud_cost,label=policy,s=8)
        axes[1].scatter(g.index,g.avg_jct,s=8)
    axes[0].set(xlabel='Average JCT (hours)',ylabel='Raw cloud cost (simulator units)')
    axes[1].set(xlabel='Configuration index',ylabel='Average JCT (hours)')
    fig.suptitle(f'Local run diagnostics: {len(rows)}/{total}. Paper layout/comparison pending.')
    fig.tight_layout(); fig.savefig(out/'diagnostic_local.png',dpi=150); plt.close(fig)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--smoke',action='store_true',help='One 2000-job configuration only')
    args=parser.parse_args(); queue=plans()
    if args.dry_run:
        print(json.dumps([{k:v for k,v in p.items() if k!='configs'}|{'count':len(p['configs'])} for p in queue],indent=2)); return
    base=ROOT/'reproduction_results'/('ralph_smoke' if args.smoke else 'ralph'); base.mkdir(parents=True,exist_ok=True)
    lock=base/'lock.json'
    # Exclusive creation prevents two controllers from writing the same files.
    with lock.open('x') as f: json.dump({'pid':os.getpid()},f)
    def status(**kw):
        data=dict(time=time.strftime('%Y-%m-%dT%H:%M:%S%z'),**kw)
        atomic(base/'status.json',data)
        with (base/'journal.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(data)+'\n')
        print(json.dumps(data),flush=True)
    sources={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'run_simulator_sweep.py',*sorted((ROOT/'skyburst').glob('*.py'))]}
    try:
        for plan in queue:
            out=base/plan['name']; out.mkdir(exist_ok=True)
            configs=plan['configs']
            if args.smoke:
                configs=configs[:1]
                for c in configs: c['jobgen_spec']['total_jobs']=2000;c['warmup_jobs']=100
            manifest=dict(**{k:v for k,v in plan.items() if k!='configs'},configs=configs,source_sha256=sources)
            dataset=configs[0]['jobgen_spec']['dataset']
            trace=Path.home()/('HeliosData/data/Venus/cluster_log.csv' if dataset.startswith('helios') else 'philly-traces/trace-data/cluster_job_log')
            manifest['trace_sha256']=hashlib.sha256(trace.read_bytes()).hexdigest()
            path=out/'manifest.json'
            if path.exists() and json.loads(path.read_text())!=manifest:raise ValueError('Incompatible resume: '+str(path))
            atomic(path,manifest); rows=[]; cached_key=None;jobs=None
            for idx,c in enumerate(configs):
                dest=out/f'run_{idx:04}.json'
                if dest.exists():rows.append(json.loads(dest.read_text())); continue
                if shutil.disk_usage(base).free<3*1024**3:raise RuntimeError('Disk free <3 GiB; retaining checkpoints and stopping')
                key=json.dumps(c['jobgen_spec'],sort_keys=True)
                if key!=cached_key:
                    jobs=job_gen.load_processed_jobs(c['jobgen_spec'])
                    if args.smoke:jobs=jobs[:2000]
                    cached_key=key
                for attempt in range(1,4):
                    try:
                        status(stage=plan['name'],index=idx,total=len(configs),state='running',attempt=attempt)
                        start=time.time(); np.random.seed(c['jobgen_spec']['seed'])
                        with (out/f'run_{idx:04}.log').open('a',encoding='utf8') as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log): result=run_simulator(jobs,c)
                        stats={k:float(v) for k,v in result['stats'].items()}
                        if not all(np.isfinite(v) for v in stats.values()):raise ValueError('Non-finite metrics')
                        # Compact job arrays retained for independent checks and notebook plotting.
                        gz=out/f'run_{idx:04}.pkl.gz'; tmp=gz.with_suffix('.tmp')
                        with gzip.open(tmp,'wb',compresslevel=1) as f:pickle.dump(result,f)
                        tmp.replace(gz)
                        row=dict(index=idx,waiting_policy=c['waiting_policy'],seconds=time.time()-start,jobs=len(jobs),**stats)
                        atomic(dest,row);rows.append(row);del result
                        plot_progress(out,rows,len(configs))
                        status(stage=plan['name'],state='checkpoint_saved',completed=len(rows),total=len(configs))
                        break
                    except Exception:
                        status(stage=plan['name'],state='retry',attempt=attempt,error=traceback.format_exc())
                        if attempt==3: raise
                if args.smoke:return
            status(stage=plan['name'],state='simulation_complete',completed=len(rows),paper_numeric_comparison='pending',paper_layout='pending')
        status(stage='queue',state='simulation_complete',paper_verification='pending')
    except Exception:
        status(stage='queue',state='failed',error=traceback.format_exc());raise
    finally:lock.unlink(missing_ok=True)

if __name__=='__main__':main()
