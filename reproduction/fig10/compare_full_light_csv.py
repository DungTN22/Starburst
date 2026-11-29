"""Figure10 CSV-only full/light comparison, waiting and OO ablations."""
from pathlib import Path
import sys,json,hashlib,math
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from reproduction.fig08.overlay_notebook_light import clipline
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure10_csv_comparison'
PARTS={'waiting':('ablate_waiting_policies_pareto','waiting_policy_metrics.csv',88,20),'oo':('ablate_out_of_order_pareto','oo_metrics.csv',74,16)}
POL=['Constant-Wait','Runtime-Wait','Resource-Wait','Star-Wait','Compute-Wait'];COL={'Constant-Wait':'tab:orange','Runtime-Wait':'tab:green','Resource-Wait':'tab:blue','Star-Wait':'tab:purple','Compute-Wait':'tab:red'};MARK={'Constant-Wait':'v','Runtime-Wait':'^','Resource-Wait':'D','Star-Wait':'s','Compute-Wait':'o'}
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'axes.labelsize':10,'xtick.labelsize':9,'ytick.labelsize':9,'legend.fontsize':9,'axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.7,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def label(c):
 p=c['waiting_policy'].rsplit('-',1)[0]
 if p=='constant':return 'Constant-Wait'
 if p=='linear_runtime':return 'Runtime-Wait'
 if p=='linear_cost':return 'Compute-Wait'
 if p=='linear_capacity':return 'Star-Wait' if c['long_job_thres']>0 else 'Resource-Wait'
 raise ValueError(p)
def main():
 OUT.mkdir(exist_ok=True)
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='Do reduced experiments retain full local Figure10 cost-JCT tradeoffs?',archetype='quantitative grid',panels=['Waiting-policy ablation: Helios','OO ablation: Philly'],backend='Python',sources='162 full numerical records and 36 light records',uncertainty='One seed/window; four factors per branch; no inferred intervals',y='cost / global maximum over all branches within each part and profile',display='Main view includes all waiting endpoints; OO uses notebook JCT 3.9-4.8; separate all-range image',encodings='Policy color; full solid+filled vs light dashed+hollow; OO circles vs No-OO squares'),indent=2))
 data={};audit=[];pairs=[];domain=[]
 for part,(name,csvname,nf,nq) in PARTS.items():
  folder=ROOT/f'reproduction_results/ralph/{name}';fm=json.loads((folder/'manifest.json').read_text());qfolder=ROOT/f'reproduction_results/quick_steady_v2/10_{part}';qm=json.loads((qfolder/'manifest.json').read_text());fpath=ROOT/f'reproduction/report/fig10_local/{csvname}';qpath=qfolder/'metrics.csv';f=pd.read_csv(fpath);q=pd.read_csv(qpath)
  assert len(f)==nf==len(fm['configs']) and len(q)==nq and not q.duplicated('index').any();f['index']=np.arange(nf)
  assert sha(Path(qm['trace']))==qm['trace_sha256']==fm['trace_sha256']
  sourcehash=[]
  for path,h in fm['source_sha256'].items():
   current=sha(ROOT/path);sourcehash.append(dict(path=path,matches=current==h,recorded_sha256=h,current_sha256=current))
   if Path(path).name!='run_simulator_sweep.py':assert current==h,('Full simulator source mismatch',path)
  for path,h in qm['source_sha256'].items():assert sha(ROOT/path)==h,('Light simulator source mismatch',path)
  cfg=dict(zip(qm['original_indices'],qm['original_configs']))
  for idx,c in cfg.items():assert c==fm['configs'][idx],('Configuration mismatch',part,idx)
  for d,profile,path in [(f,'full',fpath),(q,'light',qpath)]:
   configs=fm['configs'] if profile=='full' else cfg;oldpolicy=d.waiting_policy.copy() if profile=='full' else None
   d['policy']=d['index'].map(lambda i:label(configs[i]));d['factor']=d['index'].map(lambda i:float(configs[i]['waiting_policy'].rsplit('-',1)[1]));d['loop']=d['index'].map(lambda i:int(configs[i]['loop']));d['part']=part;d['profile']=profile
   assert not d.duplicated(['policy','loop','factor']).any()
   if profile=='full':
    for r in d.itertuples():
     c=configs[r.index];assert c['waiting_policy'].rsplit('-',1)[0]==oldpolicy.iloc[r.index];assert np.isclose(r.factor,r.waiting_factor)
   for r in d.itertuples():
    rp=(folder if profile=='full' else qfolder)/f'run_{r.index:04}.json';rec=json.loads(rp.read_text())
    for metric in ['total_cloud_cost','avg_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(rec[metric],getattr(r,metric),rtol=1e-11,atol=1e-9),(part,profile,r.index,metric)
   den=float(d.total_cloud_cost.max());assert den>0;d['normalized_cloud_cost']=d.total_cloud_cost/den;d['normalization_denominator']=den
   assert np.isfinite(d[['avg_jct','normalized_cloud_cost','factor']]).all().all();d.to_csv(OUT/f'{part}_{profile}_plot_data.csv',index=False)
   runcheck=json.loads((qfolder/'checks.json').read_text()) if profile=='light' else None
   audit.append(dict(part=part,profile=profile,source=str(path),source_sha256=sha(path),rows=len(d),jobs=300000 if profile=='full' else int(d.jobs.iloc[0]),normalization_denominator=den,all_scalar_json_metrics_match=True,source_file_audit=sourcehash if profile=='full' else None,recorded_light_elapsed_seconds=runcheck['elapsed_seconds'] if runcheck else None))
  z=q.merge(f,on=['part','index','policy','loop','factor'],suffixes=('_light','_full'),validate='one_to_one');assert len(z)==nq;z['jct_delta_percent']=100*(z.avg_jct_light/z.avg_jct_full-1);pairs.append(z);data[part]=(f,q)
  if part=='oo':
   for d,profile in [(f,'full'),(q,'light')]:domain.append(dict(part=part,profile=profile,points=len(d),outside_main_x_domain=int(((d.avg_jct<3.9)|(d.avg_jct>4.8)).sum()),xmin=3.9,xmax=4.8))
 pd.concat(pairs).to_csv(OUT/'paired_same_configuration.csv',index=False);pd.DataFrame(domain).to_csv(OUT/'display_domain_counts.csv',index=False)
 def draw(stem,parts,allranges=False):
  nr=len(parts);fig,axes=plt.subplots(1,nr,figsize=(11.8 if nr==2 else 6.6,5.1),squeeze=False);axes=axes[0];fig.subplots_adjust(left=.075 if nr==2 else .13,right=.985,bottom=.18,top=.70,wspace=.25)
  fig.legend(handles=[Line2D([],[],color='#333333',ls='-',marker='o',ms=4,label='Đầy đủ: 300.000 job'),Line2D([],[],color='#333333',ls='--',marker='o',markerfacecolor='white',ms=5,label='Rút gọn (nét đứt, ký hiệu rỗng)')],loc='upper center',bbox_to_anchor=(.53,.995),ncol=2,frameon=False,handlelength=3.5)
  for ax,part in zip(axes,parts):
   f,q=data[part];lo=min(f.avg_jct.min(),q.avg_jct.min());hi=max(f.avg_jct.max(),q.avg_jct.max());pad=max((hi-lo)*.045,.006);xlim=(lo-pad,hi+pad) if part=='waiting' or allranges else (3.9,4.8);ylim=(-.035,1.045)
   if part=='waiting':
    legend=[Line2D([],[],color=COL[p],marker=MARK[p],ms=4,label=p) for p in POL];ncol=2
   else:
    legend=[Line2D([],[],color=COL[p],lw=1.4,label=p) for p in ['Star-Wait','Compute-Wait']]+[Line2D([],[],color='#555555',ls='none',marker='o',ms=5,label='OO'),Line2D([],[],color='#555555',ls='none',marker='s',ms=5,label='No-OO')];ncol=2
   pos=ax.get_position();fig.legend(handles=legend,loc='upper center',bbox_to_anchor=((pos.x0+pos.x1)/2,.92),ncol=ncol,frameon=False,fontsize=9)
   policies=POL if part=='waiting' else ['Star-Wait','Compute-Wait']
   for p in policies:
    for loop in ([1] if part=='waiting' else [0,1]):
     marker=MARK[p] if part=='waiting' else ('o' if loop else 's')
     for d,style,ms,hollow in [(f,'-',3,False),(q,'--',5.5,True)]:
      z=d[(d.policy==p)&(d.loop==loop)].sort_values('factor');x=z.avg_jct.to_numpy();y=z.normalized_cloud_cost.to_numpy();v=clipline(x,y,[*xlim,*ylim]);ax.plot(v[:,0],v[:,1],color=COL[p],ls=style,lw=1.2)
      inside=(x>=xlim[0])&(x<=xlim[1]);ax.plot(x[inside],y[inside],ls='none',color=COL[p],marker=marker,ms=ms,markerfacecolor='white' if hollow else COL[p],markeredgewidth=1)
   ax.set(xlim=xlim,ylim=ylim,xlabel='Avg. JCT (hr)',ylabel='Normalized Cloud Cost');ax.grid(alpha=.25,lw=.55)
   caption='(a) Chính sách chờ — Helios' if part=='waiting' else '(b) Bật/tắt OO — Philly';fig.text((pos.x0+pos.x1)/2,.065,caption,ha='center',fontsize=10)
   reduction='Rút gọn từ 300.000 xuống 40.000 job' if part=='waiting' else 'Rút gọn từ 300.000 xuống 45.000 job'
   fig.text((pos.x0+pos.x1)/2,.015,reduction,ha='center',fontsize=10,fontweight='bold')
  fig.canvas.draw()
  if nr>1:require_matplotlib_panel_alignment(fig,axes=axes,json_out=str(OUT/f'{stem}.alignment.json'),strict=True)
  fig.savefig(OUT/f'{stem}.png',dpi=300);fig.savefig(OUT/f'{stem}.pdf');fig.savefig(OUT/f'{stem}.svg');plt.close(fig)
 draw('figure10_full_vs_light_csv',['waiting','oo']);draw('figure10_full_vs_light_csv_all_ranges',['waiting','oo'],True)
 for part in PARTS:draw(f'figure10_{part}_full_vs_light_csv',[part])
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,new_simulation=False,full_records=162,light_records=36,sources=audit,reference='Full local numerical reproduction; not author raw results or notebook bitmap',normalization='Global maximum per panel and profile, shared across policies and both OO branches',line_order='Increasing waiting factor; no smoothing or Pareto filtering',main_domains=domain,all_observations_saved=True,profile_encoding='Full solid+filled; light dashed+hollow',oo_encoding='Circle OO, square No-OO; linestyle reserved for full/light',footnotes='Explanations in Vietnamese caption/README, not English image footer'),indent=2))
 print('Figure10 CSV comparison exported: 162 full + 36 light records')
if __name__=='__main__':main()
