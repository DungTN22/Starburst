"""Complete full-trace checks after the active sequential sweep, then audit/render."""
from pathlib import Path
import json,os,subprocess,sys,time,msvcrt
ROOT=Path(__file__).resolve().parents[2];BASE=ROOT/'reproduction_results/quick_steady_v2'
def main():
 with (BASE/'finalizer.lock').open('a+b') as lock:
  lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
  while True:
   s=json.loads((BASE/'queue_status.json').read_text())
   if s['state']=='failed':raise RuntimeError(s)
   if s['state']=='complete':break
   time.sleep(5)
  for name in ['07_helios','07_philly','12']:
   check=BASE/'full_trace'/name/'checks.json'
   if check.exists() and json.loads(check.read_text())['complete']:continue
   print('START full trace',name,flush=True)
   with (BASE/f'{name}_full_trace_stdout.log').open('a',encoding='utf8') as log:
    args=[sys.executable,'-u',str(ROOT/'reproduction/quick/full_trace_parallel.py'),'--figure',name,'--workers','3']
    child=subprocess.Popen(args,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
    (BASE/'finalizer_status.json').write_text(json.dumps(dict(state='running',figure=name,controller_pid=os.getpid(),child_pid=child.pid)),encoding='utf8')
    code=child.wait()
   if code:raise RuntimeError((name,code))
   subprocess.run([sys.executable,str(ROOT/'reproduction/quick/audit_steady.py')],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
   subprocess.run([sys.executable,str(ROOT/'reproduction/quick/summarize.py'),'--out',str(BASE)],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
   print('COMPLETE full trace',name,flush=True)
  (BASE/'finalizer_status.json').write_text(json.dumps(dict(state='complete',controller_pid=os.getpid())),encoding='utf8')
  print('ALL COMPLETE',flush=True)
if __name__=='__main__':main()
