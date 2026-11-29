"""Figure11 numerical full/light comparison; original notebook metric formulas."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure11_csv_comparison'
FULL=ROOT/'reproduction/report/fig11_local/metrics.csv';LIGHT=ROOT/'reproduction_results/quick_steady_v2/11/metrics.csv'
POL=['No-Wait','Constant-Wait','Star-Wait','Compute-Wait'];COL=dict(zip(POL,['tab:blue','tab:orange','tab:purple','tab:red']))
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def label(c):
 p=c['waiting_policy'].rsplit('-',1)[0]
 return {'zero':'No-Wait','constant':'Constant-Wait','linear_capacity':'Star-Wait','linear_cost':'Compute-Wait'}[p]
def main():
 OUT.mkdir(exist_ok=True);f=pd.read_csv(FULL);q=pd.read_csv(LIGHT)
 folder=ROOT/'reproduction_results/ralph/philly_ablate_out_of_order';fm=json.loads((folder/'manifest.json').read_text());qm=json.loads((LIGHT.parent/'manifest.json').read_text());qc=json.loads((LIGHT.parent/'checks.json').read_text());assert qc['complete']
 assert len(f)==224==len(fm['configs']) and len(q)==28
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='How does a reduced Philly workload change Figure11 OO cost/JCT curves?',archetype='quantitative grid',panels=['Normalized cost savings','Avg JCT'],backend='Python',sources='224 full CSV records and 28 light CSV records',uncertainty='Single window/seed; no invented intervals',normalization='Original notebook savings divided by absolute maximum across all policies/OO states in each profile',x='Notebook full-trace nominal System Load at the same node count',reduction='83154 to 35000 jobs'),indent=2))
 assert sha(Path(qm['trace']))==qm['trace_sha256']==fm['trace_sha256']
 sourceaudit=[]
 for path,h in fm['source_sha256'].items():
  actual=sha(ROOT/path);sourceaudit.append(dict(path=path,matches=actual==h,recorded=h,current=actual))
  if Path(path).name!='run_simulator_sweep.py':assert actual==h,('Source mismatch',path)
 for path,h in qm['source_sha256'].items():assert sha(ROOT/path)==h,('Quick source mismatch',path)
 cfg=dict(zip(qm['original_indices'],qm['original_configs']))
 for i,c in cfg.items():assert c==fm['configs'][i]
 f['index']=np.arange(len(f));provenance=[]
 for d,name,configs,path,runfolder,njobs in [(f,'full',fm['configs'],FULL,folder,83154),(q,'light',cfg,LIGHT,LIGHT.parent,35000)]:
  d['policy']=d['index'].map(lambda i:label(configs[i]));d['nodes']=d['index'].map(lambda i:int(configs[i]['cluster_size']));d['loop']=d['index'].map(lambda i:int(configs[i]['loop']));assert set(d.policy)==set(POL) and not d.duplicated(['nodes','policy','loop']).any()
  for r in d.itertuples():
   rec=json.loads((runfolder/f'run_{r.index:04}.json').read_text());assert rec['jobs']==njobs
   for key in ['total_cloud_cost','avg_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(rec[key],getattr(r,key),rtol=1e-11,atol=1e-9),(name,r.index,key)
   if name=='full':assert int(r.cluster_size)==r.nodes
  base=d[(d.policy=='No-Wait')&(d.loop==1)].set_index('nodes');assert not base.index.duplicated().any()
  d['baseline_cost']=d.nodes.map(base.total_cloud_cost);d['cost_savings_converted']=2.5*(d.baseline_cost-d.total_cloud_cost);den=abs(float(d.cost_savings_converted.max()));assert den>0
  d['normalized_savings']=d.cost_savings_converted/den;d['normalization_denominator']=den;d['system_load']=1155998.77277777/(2559.3205555555555*d.nodes*8);d['profile']=name
  d['cost_savings_per_hour']=2.5*(d.nodes.map(base.avg_cloud_cost)-d.avg_cloud_cost)
  assert np.isfinite(d[['normalized_savings','avg_jct','system_load']]).all().all();d.to_csv(OUT/f'{name}_plot_data.csv',index=False)
  provenance.append(dict(profile=name,source=str(path),source_sha256=sha(path),rows=len(d),jobs=njobs,node_settings=int(d.nodes.nunique()),normalization_denominator=den,all_metrics_match_recorded_json=True))
 pair=q.merge(f,on=['nodes','policy','loop'],suffixes=('_light','_full'),validate='one_to_one');assert len(pair)==28;pair['jct_delta_percent']=100*(pair.avg_jct_light/pair.avg_jct_full-1);pair.to_csv(OUT/'paired_same_configuration.csv',index=False)
 fig,axs=plt.subplots(1,2,figsize=(11.8,5.1));fig.subplots_adjust(left=.075,right=.985,bottom=.21,top=.68,wspace=.23)
 fig.legend(handles=[Line2D([],[],color=c,lw=1.4,label=p) for p,c in COL.items()],loc='upper center',bbox_to_anchor=(.53,.995),ncol=4,frameon=False)
 fig.legend(handles=[Line2D([],[],color='#333333',ls='-',marker='o',ms=4,label='Đầy đủ: 83.154 job'),Line2D([],[],color='#333333',ls='--',marker='o',markerfacecolor='white',ms=5,label='Rút gọn: 35.000 job')],loc='upper center',bbox_to_anchor=(.53,.91),ncol=2,frameon=False,handlelength=3)
 fig.legend(handles=[Line2D([],[],color='#555555',ls='none',marker='o',ms=5,label='OO: bật'),Line2D([],[],color='#555555',ls='none',marker='s',ms=5,label='No-OO: tắt')],loc='upper center',bbox_to_anchor=(.53,.82),ncol=2,frameon=False)
 for j,key in enumerate(['normalized_savings','avg_jct']):
  ax=axs[j]
  for p,c in COL.items():
   if j==0 and p=='No-Wait':continue
   for loop in ([1] if p=='No-Wait' else [0,1]):
    marker='o' if loop else 's'
    for d,style,ms,hollow in [(f,'-',3,False),(q,'--',5.5,True)]:
     z=d[(d.policy==p)&(d.loop==loop)].sort_values('system_load');ax.plot(z.system_load,z[key],color=c,ls=style,lw=1.2,marker=marker,ms=ms,markerfacecolor='white' if hollow else c,markeredgewidth=1)
  ax.set(xlabel='System Load (s)',ylabel='Normalized Cost Savings' if j==0 else 'Avg. JCT (hr)');ax.set_xlim(0,max(f.system_load.max(),q.system_load.max())*1.035);ax.grid(alpha=.25,lw=.55)
 fig.text(.53,.095,'Hình 11 — Ảnh hưởng của cơ chế OO trên Philly',ha='center',fontsize=11)
 fig.text(.53,.035,'Rút gọn từ 83.154 xuống 35.000 job',ha='center',fontsize=11,fontweight='bold')
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axs,json_out=str(OUT/'alignment.json'),strict=True)
 fig.savefig(OUT/'figure11_full_vs_light_csv.png',dpi=300);fig.savefig(OUT/'figure11_full_vs_light_csv.pdf');fig.savefig(OUT/'figure11_full_vs_light_csv.svg');plt.close(fig)
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,reference='Full local numerical simulation, not author raw data',full_records=224,light_records=28,provenance=provenance,source_file_audit=sourceaudit,trace_hash_match=True,light_elapsed_seconds=qc['elapsed_seconds'],paired_records=28,all_observations_retained=True,line_order='Increasing nominal load; no smoothing; only four measured light node settings',normalization='One maximum per profile shared by all policies and OO states; notebook formula',x_caveat='Both profiles use notebook full-trace load constants at matched node count; measured light input load differs',style='Solid+filled full; dashed+hollow light; circles OO, squares No-OO'),indent=2))
 print('Figure11 exported: 224 full and 28 light records; 83154 -> 35000 jobs')
if __name__=='__main__':main()
