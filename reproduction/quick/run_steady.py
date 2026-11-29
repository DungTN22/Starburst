"""Sequential, resumable quick reruns with fixed, outcome-independent windows."""
import json,subprocess,sys,time,os,msvcrt
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reproduction_results/quick_steady_v2'
PLAN=[('07_helios',40000),('07_philly',40000),('08_helios',45000),('08_philly',45000),('09',40000),('10_waiting',40000),('10_oo',45000),('11',35000),('12',50000),('13_helios',50000),('13_philly',50000),('14',35000),('15',30000),('16_queue',50000),('16_binpack',60000)]
def save(obj):
 p=OUT/'queue_status.json';q=p.with_suffix('.tmp');q.write_text(json.dumps(obj,indent=2),encoding='utf8');q.replace(p)
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 with (OUT/'controller.lock').open('a+b') as lock:
  lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
  msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  t=time.time();done=[]
  for name,n in PLAN:
   check=OUT/name/'checks.json'
   if check.exists() and json.loads(check.read_text())['complete']:done.append(name);continue
   warm=min(10000,n//4)
   args=[sys.executable,'-u',str(ROOT/'reproduction/quick/other_figures.py'),'--jobs',str(n),'--points','4','--steady','--warmup',str(warm),'--out',str(OUT),'--figures',name]
   with (OUT/f'{name}_stdout.log').open('a',encoding='utf8') as log:
    child=subprocess.Popen(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    save(dict(state='running',controller_pid=os.getpid(),child_pid=child.pid,figure=name,jobs=n,warmup=warm,done=done,started_unix=t))
    print('START',name,n,'PID',child.pid,flush=True)
    code=child.wait()
   if code:
    save(dict(state='failed',figure=name,exit_code=code,done=done));raise SystemExit(code)
   done.append(name)
   subprocess.run([sys.executable,str(ROOT/'reproduction/quick/summarize.py'),'--out',str(OUT)],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
   print('COMPLETE',name,flush=True)
  save(dict(state='complete',done=done,elapsed_seconds=time.time()-t))
if __name__=='__main__':main()
