"""Figure12 CSV full/light comparison: mean and P90/P99 waiting/JCT."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
matplotlib.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure12_csv_comparison';FULL=ROOT/'reproduction/report/fig12_local/metrics.csv';LIGHT=ROOT/'reproduction_results/quick_steady_v2/12/metrics.csv'
POL=['Constant-Wait','Star-Wait','Compute-Wait'];COL=dict(zip(POL,['tab:blue','tab:orange','tab:red']))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def label(c):return {'constant':'Constant-Wait','linear_capacity_filter_cpu':'Star-Wait','linear_cost_filter_cpu':'Compute-Wait'}[c['waiting_policy'].rsplit('-',1)[0]]
def main():
 OUT.mkdir(exist_ok=True);f=pd.read_csv(FULL);q=pd.read_csv(LIGHT);folder=ROOT/'reproduction_results/ralph/ablate_jct_percentile';fm=json.loads((folder/'manifest.json').read_text());qm=json.loads((LIGHT.parent/'manifest.json').read_text());qc=json.loads((LIGHT.parent/'checks.json').read_text());assert qc['complete'] and len(f)==96 and len(q)==12
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='How do light-window mean and tail waiting/JCT differ from full Figure12 results?',archetype='quantitative grid',panels=['Waiting mean/P90','JCT mean/P90','Waiting mean/P99','JCT mean/P99'],backend='Python',sources='96 full and12 light CSV records',uncertainty='One window/seed; no error bars',normalization='No y normalization; hours',encodings='Color policy; solid/filled full vs dashed/hollow light; circles mean vs squares quantile',caveat='Notebook label 50% is mean not median; original simulator caps 99_wait at24h'),indent=2))
 assert sha(Path(qm['trace']))==qm['trace_sha256']==fm['trace_sha256'];hashaudit=[]
 for path,h in fm['source_sha256'].items():
  actual=sha(ROOT/path);hashaudit.append(dict(path=path,matches=actual==h))
  if Path(path).name!='run_simulator_sweep.py':assert actual==h,('Source mismatch',path)
 for path,h in qm['source_sha256'].items():assert sha(ROOT/path)==h
 cfg=dict(zip(qm['original_indices'],qm['original_configs']))
 for i,c in cfg.items():assert c==fm['configs'][i]
 f['index']=np.arange(len(f));provenance=[];metrics=['avg_waiting','90_wait','99_wait','avg_jct','90_jct','99_jct']
 for d,name,configs,path,runfolder,jobs in [(f,'full',fm['configs'],FULL,folder,170384),(q,'light',cfg,LIGHT,LIGHT.parent,50000)]:
  d['policy']=d['index'].map(lambda i:label(configs[i]));d['nodes']=d['index'].map(lambda i:int(configs[i]['cluster_size']));assert not d.duplicated(['nodes','policy']).any()
  for r in d.itertuples():
   old=json.loads((runfolder/f'run_{r.index:04}.json').read_text());assert old['jobs']==jobs
   for k in metrics:assert np.isclose(old[k],d.loc[d["index"]==r.index,k].iloc[0],rtol=1e-11,atol=1e-9),(name,r.index,k)
  d['system_load']=1853756.1241666232/(4651.911388888889*d.nodes*8);d['profile']=name;assert np.isfinite(d[metrics+['system_load']]).all().all();d.to_csv(OUT/f'{name}_plot_data.csv',index=False)
  provenance.append(dict(profile=name,source=str(path),source_sha256=sha(path),rows=len(d),jobs=jobs,node_settings=int(d.nodes.nunique()),all_six_metrics_match_recorded_json=True))
 pair=q.merge(f,on=['nodes','policy'],suffixes=('_light','_full'),validate='one_to_one');assert len(pair)==12;pair.to_csv(OUT/'paired_same_node_policy.csv',index=False)
 panels=[('avg_waiting','90_wait','Wait Time (hr)','(a) Thời gian chờ: trung bình và P90'),('avg_jct','90_jct','JCT (hr)','(b) JCT: trung bình và P90'),('avg_waiting','99_wait','Wait Time (hr)','(c) Thời gian chờ: trung bình và P99'),('avg_jct','99_jct','JCT (hr)','(d) JCT: trung bình và P99')]
 def draw(stem,indices):
  nr=2 if len(indices)==4 else 1;fig,axes=plt.subplots(nr,2,figsize=(11.8,8.2 if nr==2 else 5.1),squeeze=False);fig.subplots_adjust(left=.075,right=.985,bottom=.15 if nr==2 else .23,top=.78 if nr==2 else .68,wspace=.23,hspace=.48)
  fig.legend(handles=[Line2D([],[],color=c,lw=1.4,label=p) for p,c in COL.items()],loc='upper center',bbox_to_anchor=(.53,.995),ncol=3,frameon=False)
  fig.legend(handles=[Line2D([],[],color='#333333',ls='-',marker='o',ms=4,label='Đầy đủ: 170.384 job'),Line2D([],[],color='#333333',ls='--',marker='o',markerfacecolor='white',ms=5,label='Rút gọn: 50.000 job')],loc='upper center',bbox_to_anchor=(.53,.94 if nr==2 else .90),ncol=2,frameon=False)
  fig.legend(handles=[Line2D([],[],color='#555555',ls='none',marker='o',ms=5,label='Tròn: trung bình'),Line2D([],[],color='#555555',ls='none',marker='s',ms=5,label='Vuông: P90 hoặc P99 theo panel')],loc='upper center',bbox_to_anchor=(.53,.885 if nr==2 else .81),ncol=2,frameon=False)
  for ax,i in zip(axes.flat,indices):
   mean,tail,yl,title=panels[i]
   for p,c in COL.items():
    for d,ls,ms,hollow in [(f,'-',3,False),(q,'--',5.5,True)]:
     z=d[d.policy==p].sort_values('system_load')
     for k,mark in [(mean,'o'),(tail,'s')]:ax.plot(z.system_load,z[k],color=c,ls=ls,lw=1.2,marker=mark,ms=ms,markerfacecolor='white' if hollow else c,markeredgewidth=1)
   ax.set(xlabel='System Load (s)',ylabel=yl,xlim=(0,max(f.system_load.max(),q.system_load.max())*1.035));ax.grid(alpha=.25,lw=.55);pos=ax.get_position();fig.text((pos.x0+pos.x1)/2,pos.y0-(.065 if nr==2 else .11),title,ha='center',fontsize=10)
  fig.text(.53,.025,'Rút gọn từ 170.384 xuống 50.000 job',ha='center',fontsize=11,fontweight='bold')
  fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=list(axes.flat),json_out=str(OUT/f'{stem}.alignment.json'),strict=True)
  fig.savefig(OUT/f'{stem}.png',dpi=300);fig.savefig(OUT/f'{stem}.pdf');fig.savefig(OUT/f'{stem}.svg');plt.close(fig)
 draw('figure12_full_vs_light_csv',[0,1,2,3]);draw('figure12_p90_full_vs_light_csv',[0,1]);draw('figure12_p99_full_vs_light_csv',[2,3])
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,reference='Full local simulator results, not author raw data',full_records=96,light_records=12,sources=provenance,source_hash_audit=hashaudit,trace_hash_match=True,all_observations_retained=True,all_six_metrics_match_json=True,light_elapsed_seconds=qc['elapsed_seconds'],light_successful_config_seconds=qc['successful_config_seconds'],x='Notebook full-trace nominal System Load at matched node counts; actual light workload differs',statistics='Means are means, not medians; P90/P99 directly as saved by original simulator including99_wait24h cap',line_note='Only four measured node settings per light policy; straight segments not extra observations',reduction='170384 to50000 jobs'),indent=2));print('Figure12 exported:96 full+12 light;170384 ->50000 jobs')
if __name__=='__main__':main()
