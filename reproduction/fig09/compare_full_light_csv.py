"""Figure9 direct numerical comparison: full local CSV vs measured light CSV."""
from pathlib import Path
import sys,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure9_csv_comparison'
FULL=ROOT/'reproduction_results/fig09/summary.csv';LIGHT=ROOT/'reproduction_results/figure9_notebook_light_overlay/light_overlay_values.csv'
POL=['No-Wait','Constant-Wait','Runtime-Wait','Resource-Wait','Star-Wait','Compute-Wait'];COL=['tab:blue','tab:orange','tab:green','tab:brown','tab:purple','tab:red'];MARK=['+','v','^','D','s','o']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 OUT.mkdir(exist_ok=True);f=pd.read_csv(FULL);q=pd.read_csv(LIGHT);q['system_load']=q.system_load_notebook
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='How do measured light-run waiting-policy results differ from full local simulation?',archetype='quantitative grid',panels=['normalized cost savings','average JCT'],sources='156 full CSV records and 24 light CSV records',notebook_background=False,uncertainty='One seed and fixed reduced window; no invented intervals',x='arrival_rate * profile mean GPU-hours/job /512',normalization='Each profile uses one global maximum savings across all of its policies and rates',backend='Python/matplotlib'),indent=2))
 source_audit=[]
 for d,kind,path,n in [(f,'full',FULL,156),(q,'light',LIGHT,24)]:
  assert len(d)==n and not d.duplicated(['arrival_rate','policy']).any() and set(d.policy)==set(POL)
  if kind=='full':original_folder=ROOT/'reproduction_results/fig09'
  else:original_folder=ROOT/'reproduction_results/quick_steady_v2/09'
  for r in d.itertuples():
   checkpoint=original_folder/(f'run_{r.index:03}.json' if kind=='full' else f'run_{r.index:04}.json');rec=json.loads(checkpoint.read_text())
   for metric in ['avg_jct','total_cloud_cost','avg_cloud_cost','cluster_utilization']:assert np.isclose(rec[metric],getattr(r,metric),rtol=1e-11,atol=1e-9),(kind,r.index,metric)
  base=d[d.policy=='No-Wait'].set_index('arrival_rate');d['baseline_cost']=d.arrival_rate.map(base.total_cloud_cost);d['converted_savings']=2.5*(d.baseline_cost-d.total_cloud_cost);den=float(d.converted_savings.max());assert den>0
  d['savings_normalized']=d.converted_savings/den;d['normalization_denominator']=den
  old='normalized_cost_savings' if kind=='full' else 'notebook_normalized_cost_savings';assert np.allclose(d.savings_normalized,d[old],atol=1e-10)
  d['savings_per_hour']=2.5*(d.arrival_rate.map(base.avg_cloud_cost)-d.avg_cloud_cost)
  d['profile']=kind;assert np.isfinite(d[['system_load','avg_jct','converted_savings','savings_normalized','savings_per_hour']]).all().all()
  d.to_csv(OUT/f'{kind}_plot_data.csv',index=False)
  source_audit.append(dict(profile=kind,source=str(path),source_sha256=sha(path),rows=len(d),all_rows_match_recorded_json=True,jobs=int(d.jobs.iloc[0]),loads=int(d.arrival_rate.nunique()),normalization_denominator=den,mean_gpu_hours_per_job=float((d.system_load/d.arrival_rate*512).mean())))
 paired=q.merge(f,on=['policy','arrival_rate'],suffixes=('_light','_full'),validate='one_to_one');paired['jct_delta_hours']=paired.avg_jct_light-paired.avg_jct_full;paired['jct_delta_percent']=100*(paired.avg_jct_light/paired.avg_jct_full-1);paired.to_csv(OUT/'paired_same_arrival_rate.csv',index=False)
 fig,axs=plt.subplots(1,2,figsize=(11.4,4.4));fig.subplots_adjust(left=.075,right=.985,bottom=.14,top=.70,wspace=.24)
 fig.suptitle('Figure 9 — full local simulation vs light experiment (drawn from CSV)',fontsize=12,y=.99)
 fig.legend(handles=[Line2D([],[],color=c,marker=mk,ms=4,label=p) for p,c,mk in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.53,.94),ncol=3,frameon=False)
 fig.legend(handles=[Line2D([],[],color='#333333',lw=1.5,marker='o',ms=3,label='Full: 300,000 jobs, 26 loads'),Line2D([],[],color='#333333',lw=1.3,ls='--',marker='o',markerfacecolor='white',ms=6,label='Light: 40,000 jobs, 4 loads')],loc='upper center',bbox_to_anchor=(.53,.79),ncol=2,frameon=False)
 for j,key in enumerate(['savings_normalized','avg_jct']):
  ax=axs[j]
  for p,c,mk in zip(POL,COL,MARK):
   if j==0 and p=='No-Wait':continue
   a=f[f.policy==p].sort_values('system_load');b=q[q.policy==p].sort_values('system_load')
   ax.plot(a.system_load,a[key],color=c,lw=1.4,marker=mk,ms=3,alpha=.9)
   ax.plot(b.system_load,b[key],color=c,lw=1.25,ls='--',marker=mk,ms=6,markerfacecolor='white',markeredgewidth=1.2)
  ax.set(xlabel='System Load (s)',ylabel='Cost savings (normalized)' if j==0 else 'Avg. JCT (hr)');ax.set_xlim(0,max(f.system_load.max(),q.system_load.max())*1.035);ax.grid(alpha=.25,lw=.55)
  if j==0:ax.set_ylim(min(f[key].min(),q[key].min())-.04,1.05)
  else:
   lo=min(f[key].min(),q[key].min());hi=max(f[key].max(),q[key].max());ax.set_ylim(lo-.02*(hi-lo),hi+.04*(hi-lo))
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axs,json_out=str(OUT/'alignment.json'),strict=True)
 fig.savefig(OUT/'figure9_full_vs_light_csv.png',dpi=300);fig.savefig(OUT/'figure9_full_vs_light_csv.pdf');fig.savefig(OUT/'figure9_full_vs_light_csv.svg');plt.close(fig)
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,reference_is='Full local numerical simulation, not author raw results and not a notebook raster',csv_sources=source_audit,paired_rows=len(paired),jct_mean_delta_percent=float(paired.jct_delta_percent.mean()),sources_unchanged_after_plot=sha(FULL)==source_audit[0]['source_sha256'] and sha(LIGHT)==source_audit[1]['source_sha256']),indent=2))
 print(json.dumps(source_audit),flush=True)
if __name__=='__main__':main()
