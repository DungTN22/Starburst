"""CSV-only full/light comparisons for paper Figures13--16."""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from skyburst import job_gen
from skyburst.traces.philly import load_philly_traces
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
BASE=ROOT/'reproduction_results';PLANS={'13_helios':'ablate_helios_waiting_budget','13_philly':'ablate_philly_waiting_budget','14':'philly_data_gravity','15':'burst','16_queue':'sched_alg_pareto','16_binpack':'binpack_pareto'}
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def label(c):
 p=c['waiting_policy'].rsplit('-',1)[0]
 if p=='zero':return 'No-Wait'
 if p=='constant':return 'Constant-Wait'
 if p.startswith('linear_cost'):return 'Starburst'
 if p.startswith('linear_capacity'):return 'Starburst (No-TE)'
 raise ValueError(p)
def load(key):
 folder=BASE/'ralph'/PLANS[key];quick=BASE/'quick_steady_v2'/key;fm=json.loads((folder/'manifest.json').read_text());qm=json.loads((quick/'manifest.json').read_text());qc=json.loads((quick/'checks.json').read_text());assert qc['complete']
 fpath=folder/'summary.csv';qpath=quick/'metrics.csv';f=pd.read_csv(fpath);q=pd.read_csv(qpath);assert len(f)==len(fm['configs'])
 assert sha(Path(qm['trace']))==qm['trace_sha256']==fm['trace_sha256'];sourceaudit=[]
 for path,h in fm['source_sha256'].items():
  cur=sha(ROOT/path);sourceaudit.append(dict(path=path,matches=cur==h))
  if Path(path).name!='run_simulator_sweep.py':assert cur==h,('Source mismatch',key,path)
 for path,h in qm['source_sha256'].items():assert sha(ROOT/path)==h
 cfg=dict(zip(qm['original_indices'],qm['original_configs']))
 for i,c in cfg.items():assert c==fm['configs'][i]
 provenance=[]
 for d,name,configs,path,src in [(f,'full',fm['configs'],fpath,folder),(q,'light',cfg,qpath,quick)]:
  assert not d.duplicated('index').any()
  for r in d.itertuples():
   old=json.loads((src/f'run_{r.index:04}.json').read_text());assert old['jobs']==int(r.jobs)
   for k in ['total_cloud_cost','avg_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(old[k],getattr(r,k),rtol=1e-11,atol=1e-9),(key,name,r.index,k)
  d['policy']=d['index'].map(lambda i:label(configs[i]));d['factor']=d['index'].map(lambda i:float(configs[i]['waiting_policy'].rsplit('-',1)[1]));d['nodes']=d['index'].map(lambda i:int(configs[i]['cluster_size']));d['dg']=d['index'].map(lambda i:float(configs[i]['data_gravity']));d['cv']=d['index'].map(lambda i:float(configs[i]['jobgen_spec']['cv_factor']));d['rate']=d['index'].map(lambda i:configs[i]['jobgen_spec']['arrival_rate']);d['scheduler']=d['index'].map(lambda i:configs[i]['sched_alg']);d['binpack']=d['index'].map(lambda i:configs[i]['binpack_alg']);d['profile']=name
  provenance.append(dict(group=key,profile=name,source=str(path),source_sha256=sha(path),rows=len(d),jobs=int(d.jobs.iloc[0]),all_scalar_json_metrics_match=True,source_audit=sourceaudit if name=='full' else None))
 return f,q,dict(provenance=provenance,trace_sha256=qm['trace_sha256'],light_elapsed_seconds=qc['elapsed_seconds'],light_config_seconds=qc['successful_config_seconds'],manifest=qm)
def pareto_transform(f,q):
 for d in [f,q]:
  den=float(d.total_cloud_cost.max());assert den>0;d['cost_normalized']=d.total_cloud_cost/den;d['normalization_denominator']=den
 return f,q
def plot_series(ax,f,q,key,x,y,colors,markers=None,extra=None):
 for group,color in colors.items():
  for d,ls,ms,hollow in [(f,'-',3,False),(q,'--',5.5,True)]:
   z=d[d[key]==group]
   if extra is not None:z=z[extra(z)]
   z=z.sort_values(x if x!='avg_jct' else 'factor');marker=(markers or {}).get(group,'o')
   ax.plot(z[x],z[y],color=color,ls=ls,lw=1.2,marker=marker,ms=ms,markerfacecolor='white' if hollow else color,markeredgewidth=1)
 ax.grid(alpha=.25,lw=.55)
def save(fig,axs,out,stem):
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=list(np.asarray(axs).flat),json_out=str(out/f'{stem}.alignment.json'),strict=True)
 fig.savefig(out/f'{stem}.png',dpi=300);fig.savefig(out/f'{stem}.pdf');fig.savefig(out/f'{stem}.svg');plt.close(fig)
def prepare(num,keys):
 out=BASE/f'figure{num}_csv_comparison';out.mkdir(exist_ok=True);data={};meta={}
 for k in keys:
  f,q,m=load(k);data[k]=(f,q);meta[k]=m
 (out/'figure_contract.json').write_text(json.dumps(dict(figure=num,question='How do measured reduced and full local experiment curves compare?',archetype='quantitative grid',backend='Python/matplotlib',reference='Numerical local CSVs, not author raw results or notebook bitmap',uncertainty='One fixed window/seed; no confidence intervals',encodings='Solid+filled full, dashed+hollow light; color controlled experimental branch',sparse='Four sweep settings per light branch; no smoothing'),indent=2))
 return out,data,meta
def finish(num,out,data,meta,notes):
 pairs=[]
 for k,(f,q) in data.items():
  for d in [f,q]:assert np.isfinite(d[['avg_jct','total_cloud_cost']]).all().all()
  f.to_csv(out/f'{k}_full_plot_data.csv',index=False);q.to_csv(out/f'{k}_light_plot_data.csv',index=False)
  z=q.merge(f,on='index',suffixes=('_light','_full'),validate='one_to_one');assert len(z)==len(q);z['group']=k;z['jct_delta_percent']=100*(z.avg_jct_light/z.avg_jct_full-1);pairs.append(z)
 pd.concat(pairs).to_csv(out/'paired_same_configuration.csv',index=False)
 for m in meta.values():m.pop('manifest',None)
 (out/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,figure=num,groups=meta,notes=notes,all_observations_retained=True),indent=2))
 print('DONE',num,flush=True)
def fig13():
 out,data,meta=prepare(13,['13_helios','13_philly']);fig,axs=plt.subplots(1,2,figsize=(11.8,4.9));fig.subplots_adjust(left=.075,right=.985,bottom=.23,top=.75,wspace=.23)
 colors={'Constant-Wait':'tab:orange','Starburst (No-TE)':'tab:purple','Starburst':'tab:red'}
 fig.legend(handles=[Line2D([],[],color=c,marker='o',label=p) for p,c in colors.items()],loc='upper center',bbox_to_anchor=(.53,.995),ncol=3,frameon=False)
 fig.legend(handles=profile_handles(300000,50000),loc='upper center',bbox_to_anchor=(.53,.89),ncol=2,frameon=False)
 for ax,key,title in zip(axs,data,['(a) Helios (Venus)','(b) Philly']):
  f,q=pareto_transform(*data[key]);plot_series(ax,f,q,'policy','avg_jct','cost_normalized',colors);ax.set(xlabel='Avg. JCT (hr)',ylabel='Normalized Cloud Cost');pos=ax.get_position();fig.text((pos.x0+pos.x1)/2,.11,title,ha='center',fontsize=10)
 fig.text(.53,.035,'Rút gọn từ 300.000 xuống 50.000 job',ha='center',fontweight='bold',fontsize=11)
 save(fig,axs,out,'figure13_full_vs_light_csv');finish(13,out,data,meta,'Normalize cloud cost by global maximum per dataset/profile, not per policy. All endpoints shown.')
def profile_handles(full,light):
 fmt=lambda n:f'{n:,}'.replace(',','.')
 return [Line2D([],[],color='#333333',ls='-',marker='o',ms=4,label=f'Đầy đủ: {fmt(full)} job'),Line2D([],[],color='#333333',ls='--',marker='o',markerfacecolor='white',ms=5,label=f'Rút gọn: {fmt(light)} job')]
def fig14():
 out,data,meta=prepare(14,['14']);f,q=data['14']
 for d in [f,q]:
  base=d[(d.policy=='No-Wait')&(d.dg==-1)].set_index('nodes').total_cloud_cost;assert not base.index.duplicated().any();d['baseline_cost']=d.nodes.map(base);d['converted_savings']=2.5*(d.baseline_cost-d.total_cloud_cost);den=float(d.converted_savings.abs().max());assert den>0;d['normalized_savings']=d.converted_savings/den;d['normalization_denominator']=den;d['system_load']=1155998.77277777/(2559.3205555555555*d.nodes*8)
 fig,axs=plt.subplots(1,2,figsize=(11.8,5.2));fig.subplots_adjust(left=.075,right=.985,bottom=.21,top=.68,wspace=.23);colors={'No-Wait':'tab:blue','Constant-Wait':'tab:orange','Starburst':'tab:red'}
 fig.legend(handles=[Line2D([],[],color=c,label=p) for p,c in colors.items()],loc='upper center',bbox_to_anchor=(.53,.995),ncol=3,frameon=False);fig.legend(handles=profile_handles(83154,35000),loc='upper center',bbox_to_anchor=(.53,.91),ncol=2,frameon=False)
 fig.legend(handles=[Line2D([],[],color='#555555',ls='none',marker='o',label='Tròn: không DG'),Line2D([],[],color='#555555',ls='none',marker='s',label='Vuông: DG 0,25 giờ')],loc='upper center',bbox_to_anchor=(.53,.82),ncol=2,frameon=False)
 for j,y in enumerate(['normalized_savings','avg_jct']):
  ax=axs[j]
  for dg,mark in [(-1,'o'),(.25,'s')]:
   plot_series(ax,f,q,'policy','system_load',y,colors,{p:mark for p in colors},lambda z:z.dg==dg)
  ax.set(xlabel='System Load (s)',ylabel='Normalized Cost Savings' if j==0 else 'Avg. JCT (hr)');ax.set_xlim(0,max(f.system_load.max(),q.system_load.max())*1.035)
 fig.text(.53,.095,'Hình 14 — Ảnh hưởng của data gravity trên Philly',ha='center',fontsize=11);fig.text(.53,.035,'Rút gọn từ 83.154 xuống 35.000 job',ha='center',fontweight='bold',fontsize=11)
 save(fig,axs,out,'figure14_full_vs_light_csv');finish(14,out,data,meta,'Baseline No-Wait without DG at same node. Savings / max(abs(savings)) over all branches per profile. Nominal notebook Philly System Load; marker distinguishes DG. All rows retained including zero baseline curve.')
def fig15():
 out,data,meta=prepare(15,['15']);f,q=data['15'];m=meta['15']['manifest'];spec=m['original_configs'][0]['jobgen_spec'];raw=load_philly_traces(str(Path(m['trace']).parent));jobs=job_gen.generate_philly_gpu_jobs(raw,**{k:spec[k] for k in ['arrival_rate','cv_factor','total_jobs','seed']});volfull=float(np.mean([j.num_gpus*j.runtime for j in jobs]));off=int(q.window_offset.iloc[0]);win=jobs[off:off+30000];volq=float(np.mean([j.num_gpus*j.runtime for j in win]));sel=win[7500:22501];assert np.allclose(q.mean_runtime_hours,float(np.mean([j.runtime for j in sel])),atol=1e-10)
 for d,vol in [(f,volfull),(q,volq)]:
  base=d[d.policy=='No-Wait'].set_index(['cv','rate']).total_cloud_cost;assert not base.index.duplicated().any();d['baseline_cost']=[base.loc[(cv,rate)] for cv,rate in zip(d.cv,d.rate)];d['converted_savings']=2.5*(d.baseline_cost-d.total_cloud_cost);den=float(d.converted_savings.max());assert den>0;d['normalized_savings']=d.converted_savings/den;d['normalization_denominator']=den;d['system_load']=d.rate*vol/512
 fig,axs=plt.subplots(1,2,figsize=(11.8,5.0));fig.subplots_adjust(left=.075,right=.985,bottom=.22,top=.73,wspace=.23);colors={1.:'tab:blue',2.:'tab:orange',4.:'tab:green',8.:'tab:red'}
 fig.legend(handles=[Line2D([],[],color=c,marker='o',label=f'CV={int(cv)}') for cv,c in colors.items()],loc='upper center',bbox_to_anchor=(.53,.995),ncol=4,frameon=False);fig.legend(handles=profile_handles(300000,30000),loc='upper center',bbox_to_anchor=(.53,.90),ncol=2,frameon=False)
 for j,y in enumerate(['normalized_savings','avg_jct']):
  ax=axs[j];plot_series(ax,f,q,'cv','system_load',y,colors,extra=lambda z:z.policy!='No-Wait');ax.set(xlabel='System Load (s)',ylabel='Normalized Cost Savings' if j==0 else 'Avg. JCT (hr)');ax.set_xlim(0,max(f.system_load.max(),q.system_load.max())*1.035)
  if j==1:
   for d,ls,hollow in [(f,'-',False),(q,'--',True)]:
    z=d[(d.policy=='No-Wait')&(d.cv==1)].sort_values('rate');ax.plot(z.system_load,z.avg_jct,color='#666666',ls=ls,lw=1,marker='x',ms=4,label='No-Wait (CV=1)')
   fig.legend(handles=[Line2D([],[],color='#666666',marker='x',label='No-Wait (CV=1)')],loc='upper center',bbox_to_anchor=(.53,.82),frameon=False,fontsize=9)
 fig.text(.53,.10,'Hình 15 — Ảnh hưởng của độ dồn cụm công việc (CV)',ha='center',fontsize=11);fig.text(.53,.035,'Rút gọn từ 300.000 xuống 30.000 job',ha='center',fontweight='bold',fontsize=11)
 save(fig,axs,out,'figure15_full_vs_light_csv');finish(15,out,data,meta,dict(baseline='No-Wait matched CV and arrival rate; normalization global across CV within each profile',load='arrival_rate * mean job GPU-hours /512; full input and light window respectively',full_mean_gpu_hours=volfull,light_mean_gpu_hours=volq,reference='Notebook fig14_ablate_robustness corresponds to paper Figure15',plot_scope='No-Wait CV1 on JCT as original notebook; all other baseline rows remain in CSV'))
def fig16():
 out,data,meta=prepare(16,['16_queue','16_binpack']);fig,axs=plt.subplots(1,2,figsize=(11.8,5.1));fig.subplots_adjust(left=.075,right=.985,bottom=.24,top=.70,wspace=.23)
 fig.legend(handles=[Line2D([],[],color='#333333',ls='-',marker='o',label='Đầy đủ: 300.000 job'),Line2D([],[],color='#333333',ls='--',marker='o',markerfacecolor='white',label='Rút gọn (nét đứt, ký hiệu rỗng)')],loc='upper center',bbox_to_anchor=(.53,.995),ncol=2,frameon=False)
 for ax,key in zip(axs,data):
  f,q=pareto_transform(*data[key]);field='scheduler' if key=='16_queue' else 'binpack';colors={'fifo':'tab:blue','sjf':'tab:orange','edf':'tab:green'} if field=='scheduler' else {'first-fit':'tab:blue','best-fit':'tab:orange'};plot_series(ax,f,q,field,'avg_jct','cost_normalized',colors);ax.set(xlabel='Avg. JCT (hr)',ylabel='Normalized Cloud Cost');pos=ax.get_position();labels={'fifo':'FCFS','sjf':'SJF','edf':'EDF','first-fit':'First-Fit','best-fit':'Best-Fit'};fig.legend(handles=[Line2D([],[],color=c,marker='o',label=labels[p]) for p,c in colors.items()],loc='upper center',bbox_to_anchor=((pos.x0+pos.x1)/2,.89),ncol=len(colors),frameon=False)
  title='(a) Thuật toán lập lịch' if field=='scheduler' else '(b) Thuật toán bin-packing';red='Rút gọn từ 300.000 xuống 50.000 job' if field=='scheduler' else 'Rút gọn từ 300.000 xuống 60.000 job';fig.text((pos.x0+pos.x1)/2,.12,title,ha='center',fontsize=10);fig.text((pos.x0+pos.x1)/2,.045,red,ha='center',fontweight='bold',fontsize=10)
 save(fig,axs,out,'figure16_full_vs_light_csv');finish(16,out,data,meta,'Normalize cost by global maximum per panel/profile, not algorithm. All endpoints shown. Notebook fig15_ablate_queue_binpack corresponds to paper Figure16.')
if __name__=='__main__':
 fig13();fig14();fig15();fig16()
