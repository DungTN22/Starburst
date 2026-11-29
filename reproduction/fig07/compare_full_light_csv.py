"""Figure7 full vs light CSVs, preserving notebook metric definitions."""
from pathlib import Path
import sys,json,hashlib,argparse
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
from reproduction.fig07 import run_helios,run_philly
OUT=ROOT/'reproduction_results/figure7_csv_comparison'
POL=['No-Wait','Constant-Wait','Constant-Wait + No-SJ','Starburst (No-TE)','Starburst'];COL=['tab:blue','tab:orange','tab:green','tab:purple','tab:red'];MARK=['+','v','^','s','o']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':9,'xtick.labelsize':8,'ytick.labelsize':8,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 global OUT
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--light-root',type=Path,default=ROOT/'reproduction_results/quick_steady_v2')
 parser.add_argument('--out',type=Path,default=OUT)
 args=parser.parse_args()
 OUT=args.out
 OUT.mkdir(exist_ok=True)
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='How does a light fixed-window experiment compare with the complete Figure7 local sweeps?',archetype='quantitative grid',panels=['absolute cost savings','percent cost savings','avg JCT','utilization'],rows=['Helios','Philly'],sources='Full local CSVs and independent measured light-run CSVs',uncertainty='Single fixed window/seed; no inferred precision',cost='Original Figure7 notebook formula 2.5*(baseline total cost - policy total cost), no max-normalization',comparison_limit='Different workload exposure: absolute savings are not a fair standalone ranking across profiles',backend='Python/matplotlib'),indent=2))
 data={};audit=[];paired=[]
 for ds,mod,fullpath,volume,span in [('helios',run_helios,ROOT/'check/runs/fig07_helios_full/summary.csv',1853756.1241666232,4651.911388888889),('philly',run_philly,ROOT/'reproduction_results/fig07_philly_full_1103/summary.csv',1155998.77277777,2559.3205555555555)]:
  source=args.light_root/f'07_{ds}';lightpath=source/'metrics.csv';f=pd.read_csv(fullpath);q=pd.read_csv(lightpath);m=json.loads((source/'manifest.json').read_text());cfg=dict(zip(m['original_indices'],m['original_configs']))
  checks=json.loads((source/'checks.json').read_text())
  assert checks['complete'] and checks['source_trace_hash_match'] and set(q['index'])==set(cfg)
  q['policy']=q['index'].map(lambda i:mod.label(cfg[i]));q['nodes']=q.cluster_size
  assert (q.jobs==m['jobs']).all() and q.groupby('nodes').policy.nunique().eq(len(POL)).all()
  for d,name,path,n in [(f,'full',fullpath,160),(q,'light',lightpath,len(cfg))]:
   assert len(d)==n and not d.duplicated(['nodes','policy']).any() and set(d.policy)==set(POL)
   if name=='light':
    for r in d.itertuples():
     old=json.loads((source/f'run_{r.index:04}.json').read_text())
     for metric in ['avg_jct','total_cloud_cost','cluster_utilization']:assert np.isclose(getattr(r,metric),old[metric],rtol=1e-11,atol=1e-9)
   base=d[d.policy=='No-Wait'].set_index('nodes');d['baseline_cost']=d.nodes.map(base.total_cloud_cost);d['cost_savings']=2.5*(d.baseline_cost-d.total_cloud_cost)
   with np.errstate(divide='ignore',invalid='ignore'):d['cost_savings_percent']=np.where(d.baseline_cost<=10000,0,100*(1-d.total_cloud_cost/d.baseline_cost))
   d['cost_savings_per_hour']=2.5*(d.nodes.map(base.avg_cloud_cost)-d.avg_cloud_cost)
   d['system_load']=volume/(span*d.nodes*8);d['dataset']=ds;d['profile']=name
   assert np.isfinite(d[['cost_savings','cost_savings_percent','avg_jct','cluster_utilization','system_load']]).all().all()
   d.to_csv(OUT/f'{ds}_{name}_plot_data.csv',index=False)
   audit.append(dict(dataset=ds,profile=name,source=str(path),source_sha256=sha(path),rows=len(d),nodes=int(d.nodes.nunique())))
  z=q.merge(f,on=['policy','nodes','dataset'],suffixes=('_light','_full'),validate='one_to_one');z['jct_delta_percent']=100*(z.avg_jct_light/z.avg_jct_full-1);paired.append(z);data[ds]=(f,q)
 light_nodes={q.nodes.nunique() for _,q in data.values()}
 light_jobs={int(j) for _,q in data.values() for j in q.jobs.unique()}
 assert len(light_nodes)==len(light_jobs)==1
 point_count=light_nodes.pop();job_count=light_jobs.pop()
 light_count=sum(len(q) for _,q in data.values())
 pd.concat(paired).to_csv(OUT/'paired_same_node_policy.csv',index=False)
 def draw(stem,dslist):
  nr=len(dslist);fig,axes=plt.subplots(nr,4,figsize=(13.2,6.8 if nr==2 else 4.0),squeeze=False);fig.subplots_adjust(left=.065,right=.99,bottom=.15 if nr==2 else .25,top=.80 if nr==2 else .68,wspace=.40,hspace=.65)
  fig.legend(handles=[Line2D([],[],color=c,marker=m,ms=4,label=p) for p,c,m in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.53,.995),ncol=5,frameon=False)
  fig.legend(handles=[Line2D([],[],color='#333333',lw=1.4,marker='o',ms=3,label='Bản đầy đủ: 32 mức node'),Line2D([],[],color='#333333',ls='--',marker='o',markerfacecolor='white',ms=5,label=f'Bản chạy nhẹ: {job_count:,} job, {point_count} mức node'.replace(',','.'))],loc='upper center',bbox_to_anchor=(.53,.935 if nr==2 else .89),ncol=2,frameon=False)
  keys=['cost_savings','cost_savings_percent','avg_jct','cluster_utilization'];labels=['Cost Savings ($)','Cost Savings (%)','Avg. JCT (hr)','Cluster Utilization']
  xmax=max(float(d.system_load.max()) for ds in dslist for d in data[ds])*1.035
  for rr,ds in enumerate(dslist):
   for j,(key,ylabel) in enumerate(zip(keys,labels)):
    ax=axes[rr,j]
    for p,c,m in zip(POL,COL,MARK):
     if j<2 and p=='No-Wait':continue
     a=data[ds][0];a=a[a.policy==p].sort_values('system_load');b=data[ds][1];b=b[b.policy==p].sort_values('system_load')
     ax.plot(a.system_load,a[key],color=c,lw=1.2,marker=m,ms=2.4,alpha=.9)
     ax.plot(b.system_load,b[key],color=c,lw=1.15,ls='--',marker=m,ms=4.8,markerfacecolor='white',markeredgewidth=1)
    ax.set(xlabel='System Load (s)',ylabel=ylabel,xlim=(0,xmax));ax.grid(alpha=.23,lw=.55)
    if j==0:ax.yaxis.set_major_formatter(FuncFormatter(lambda x,pos:f'{x:,.0f}'))
   caption='(a) Helios (Venus)' if ds=='helios' else '(b) Philly';fig.text(.53,axes[rr,0].get_position().y0-(.09 if nr==2 else .14),caption,ha='center',fontsize=10)
  fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=list(axes.flat),json_out=str(OUT/f'{stem}.alignment.json'),strict=True)
  fig.savefig(OUT/f'{stem}.png',dpi=300);fig.savefig(OUT/f'{stem}.pdf');fig.savefig(OUT/f'{stem}.svg');plt.close(fig)
 draw('figure7_full_vs_light_csv',['helios','philly']);draw('figure7_helios_full_vs_light_csv',['helios']);draw('figure7_philly_full_vs_light_csv',['philly'])
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,total_configs=320+light_count,full_configs=320,light_configs=light_count,reference='Full local simulator output; not author raw results or a notebook image',sources=audit,metrics_match_original_figure7_notebook=True,max_normalization_applied=False,all_observations_retained=True,sparse_line_note=f'Dashed segments join {point_count} measured node settings',caption_notes='Absolute savings depend on workload duration; System Load is the full-trace nominal reference using notebook constants for both profiles'),indent=2))
 print(f'Figure7 CSV plots written; 320 full + {light_count} light observations')
if __name__=='__main__':main()
