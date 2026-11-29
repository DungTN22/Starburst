"""Figure 7: full simulated sweeps vs actual-paper vector curves, 2x4 panels."""
from pathlib import Path
import sys,json,hashlib,pickle,time
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'reproduction/paper_overlay'))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from pypdf import PdfReader
from build_overlays import extract, distance_to_polyline
from inspect_sources import PAPER,verify_paper,forms
from extract_forms import save_form
from reproduction.fig07 import run_helios,run_philly
SKILL=Path.home()/'.codex/skills/nature-figure'
sys.path.insert(0,str(SKILL/'scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure7_paper_comparison'
POLICIES=['No-Wait','Constant-Wait','Constant-Wait + No-SJ','Starburst (No-TE)','Starburst']
COLORS=dict(zip(POLICIES,['tab:blue','tab:orange','tab:green','tab:purple','tab:red']))
MARKERS=dict(zip(POLICIES,['+','v','^','s','o']))
COLOR_NAMES=dict(zip(POLICIES,['blue','orange','green','purple','red']))
PLAN=[('helios',ROOT/'check/runs/fig07_helios_full',run_helios,1853756.1241666232,4651.911388888889,'Im12'),('philly',ROOT/'reproduction_results/fig07_philly_full_1103',run_philly,1155998.77277777,2559.3205555555555,'Im13')]
METRICS=['normalized_savings','savings_pct','avg_jct','cluster_utilization']
YLABELS=['Cost Savings (norm.)','Cost Savings (%)','Avg. JCT (hr)','Cluster Utilization']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':8.5,'axes.labelsize':9,'xtick.labelsize':8,'ytick.labelsize':8,'legend.fontsize':8,'pdf.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False,'axes.linewidth':.65})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_sim(plan):
 ds,folder,mod,volume,span,form=plan;m=json.loads((folder/'manifest.json').read_text());source=folder/'summary.csv';df=pd.read_csv(source)
 assert len(df)==160 and not df.duplicated(['nodes','policy']).any()
 assert set(df.policy)==set(POLICIES) and set(df.nodes)==set(m['nodes'])
 trace=ROOT/'data/helios_original/cluster_log.csv' if ds=='helios' else Path.home()/'philly-traces/trace-data/cluster_job_log'
 assert sha(trace)==m.get('sha256',m.get('trace_sha256')),'Trace hash mismatch'
 source_audit=[]
 for key,value in m.get('source_sha256',{}).items():
  actual=sha(ROOT/key);matches=actual==value
  source_audit.append(dict(path=key,recorded_sha256=value,current_sha256=actual,matches=matches))
  if not matches and not Path(key).is_absolute():raise AssertionError(('Simulator source mismatch',key))
  if not matches and Path(key).name!='run_fig7_helios.py':raise AssertionError(('Unreviewed source mismatch',key))
 specs={(c['cluster_size'],mod.label(c)):c for c in mod.policy_specs(m['nodes'])};audit=[]
 for row in df.itertuples():
  path=folder/f'{row.nodes}_{row.policy.replace(" ","_")}.pkl'
  # Trusted simulator checkpoint generated locally by the recorded Figure7 runner.
  with path.open('rb') as f:r=pickle.load(f)
  c=specs[(row.nodes,row.policy)];sp=r['simulator_spec'];base,factor=c['waiting_policy'].rsplit('-',1)
  assert sp['waiting_policy']==base and sp['waiting_factor']==float(factor)
  assert all(sp[k]==v for k,v in c.items() if k!='waiting_policy')
  assert len(r['idx'])==m['jobs'] and sp['warmup_jobs']==m['warmup']
  for k in ['total_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(float(r['stats'][k]),getattr(row,k),rtol=1e-11,atol=1e-8),(ds,row.nodes,row.policy,k)
  mask=(r['idx']>=m['warmup'])&(r['idx']<=m['jobs']-m['warmup'])
  e=abs(float(np.mean((r['start']-r['arrival']+r['runtime'])[mask]))-row.avg_jct);assert e<1e-8
  audit.append(dict(dataset=ds,nodes=row.nodes,policy=row.policy,jobs=m['jobs'],jct_error_hours=e))
 baseline=df[df.policy=='No-Wait'].set_index('nodes').total_cloud_cost
 df['baseline_cost']=df.nodes.map(baseline);df['savings_cost_units']=df.baseline_cost-df.total_cloud_cost
 df['savings_converted']=2.5*df.savings_cost_units
 denom=float(df.savings_converted.max());assert denom>0
 df['normalized_savings']=df.savings_converted/denom
 with np.errstate(divide='ignore',invalid='ignore'):df['savings_pct']=np.where(df.baseline_cost<=10000,0,100*(1-df.total_cloud_cost/df.baseline_cost))
 df['system_load']=volume/(span*df.nodes*8);df['dataset']=ds
 assert np.isfinite(df[METRICS+['system_load']]).all().all()
 return df,audit,dict(dataset=ds,source=str(source.relative_to(ROOT)),source_sha256=sha(source),source_file_audit=source_audit,trace_sha256=sha(trace),jobs=m['jobs'],nodes=sorted(m['nodes']),configs=len(df),notebook_volume=volume,notebook_span=span,observed_volume=m.get('gpu_hours'),observed_span=m.get('arrival_span_hours'),savings_normalization_denominator=denom,notes='Published notebook constants define x; observed trace totals may differ, especially Philly. First column uses max-normalized savings to compare with the PDF display, not absolute USD.')
def draw(data,refs,stem,subset=None,overlay=True):
 names=subset or ['helios','philly'];nr=len(names);fig,axs=plt.subplots(nr,4,figsize=(10.8,6.25 if nr==2 else 3.6),squeeze=False)
 fig.subplots_adjust(left=.065,right=.99,bottom=.19 if nr==2 else .25,top=.84 if nr==2 else .74,wspace=.38,hspace=.78)
 policy_handles=[Line2D([],[],color=COLORS[p],lw=1.2,marker=MARKERS[p],markersize=3.4,markerfacecolor='white',label=p) for p in POLICIES]
 fig.legend(handles=policy_handles,loc='upper center',bbox_to_anchor=(.52,.995),ncol=5,frameon=False,handlelength=2,columnspacing=1.25)
 src=[Line2D([],[],color='#777777',lw=2,alpha=.5,label='Paper reference: solid'),Line2D([],[],color='#222222',ls='--',marker='o',markerfacecolor='white',ms=3,lw=1.1,label='Simulation: dashed + markers')]
 if overlay:fig.legend(handles=src,loc='upper center',bbox_to_anchor=(.52,.944 if nr==2 else .91),ncol=2,frameon=False)
 for rr,ds in enumerate(names):
  df=data[ds]
  for j,ax in enumerate(axs[rr]):
   ref=refs[ds][j];series={s['color']:s for s in ref['series']}
   for policy in POLICIES:
    if j<2 and policy=='No-Wait':continue
    g=df[df.policy==policy].sort_values('system_load');color=COLORS[policy]
    if overlay:
     v=series[COLOR_NAMES[policy]]['xy'];ax.plot(v[:,0],v[:,1],color=color,lw=2.1,alpha=.4,zorder=1)
    ax.plot(g.system_load,g[METRICS[j]],color=color,lw=1.05,ls='--' if overlay else '-',marker=MARKERS[policy],ms=3,markerfacecolor='white',markeredgewidth=.75,markevery=1,zorder=3)
   # Identical System Load display across both datasets, with every source row retained in CSV.
   ax.set_xlim(.2,3);ax.set_xticks([.5,1,1.5,2,2.5,3]);ax.set_ylim(ref['ylim']);ax.set_yticks(ref['yticks']);ax.grid(alpha=.25,lw=.55);ax.set_axisbelow(True)
   ax.set(xlabel='System Load (s)',ylabel=YLABELS[j]);ax.tick_params(length=2,width=.6)
   from matplotlib.transforms import Bbox
   bounds=Bbox.from_extents(*[ax.get_xlim()[0],ax.get_ylim()[0],ax.get_xlim()[1],ax.get_ylim()[1]])
   for line in list(ax.lines):
    xx,yy=line.get_data();xx=np.asarray(xx);yy=np.asarray(yy)
    marker=line.get_marker();line.set_marker('None')
    pieces=[]
    for a,b in zip(np.column_stack([xx,yy])[:-1],np.column_stack([xx,yy])[1:]):
     delta=b-a;t0,t1=0.,1.;valid=True
     for pp,qq in zip([-delta[0],delta[0],-delta[1],delta[1]],[a[0]-bounds.x0,bounds.x1-a[0],a[1]-bounds.y0,bounds.y1-a[1]]):
      if pp==0:
       if qq<0:valid=False;break
      elif pp<0:t0=max(t0,qq/pp)
      else:t1=min(t1,qq/pp)
     if valid and t0<=t1:
      aa=a+t0*delta;bb=a+t1*delta
      if pieces and np.allclose(pieces[-1],aa,rtol=0,atol=1e-12):pieces.append(bb)
      else:pieces.extend([[np.nan,np.nan],aa,bb])
    vertices_clipped=np.array(pieces).reshape(-1,2)
    line.set_data(vertices_clipped[:,0],vertices_clipped[:,1])
    if marker not in ['None',None,'']:
     inside=(xx>=bounds.x0)&(xx<=bounds.x1)&(yy>=bounds.y0)&(yy<=bounds.y1)
     ax.plot(xx[inside],yy[inside],linestyle='none',marker=marker,color=line.get_color(),markersize=3,markerfacecolor='white',markeredgewidth=.75,zorder=3)
  pos=axs[rr][0].get_position();label='Helios (Venus)' if ds=='helios' else 'Philly'
  fig.text(.53,pos.y0-.108 if nr==2 else .105,f'({"a" if ds=="helios" else "b"}) End-to-end results over {label}.',ha='center',va='top',fontsize=9)
 fig.text(.065,.018,'Norm.: savings / maximum savings within each dataset; raw converted values are saved in CSV.',fontsize=7.5,va='bottom')
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,json_out=str(OUT/f'{stem}.alignment.json'),strict=True)
 fig.savefig(OUT/f'{stem}.png',dpi=300)
 fig.savefig(OUT/f'{stem}.pdf')
 fig.savefig(OUT/f'{stem}.svg')
 plt.close(fig)
def main():
 tic=time.perf_counter();OUT.mkdir(parents=True,exist_ok=True)
 contract=dict(question='Does the full simulator reproduce Figure7 cost-JCT-utilization tradeoffs?',archetype='quantitative grid',panels=['normalized savings','relative savings vs No-Wait','average JCT','cluster utilization'],rows=['Helios Venus','Philly'],backend='Python/matplotlib',sources='Actual-paper vector curves and independently audited simulator checkpoints',uncertainty='One deterministic recorded sweep; no invented error bars or significance claims',display_domain='Common System Load 0.2 to 3.0; out-of-frame observations retained in CSV')
 (OUT/'figure_contract.json').write_text(json.dumps(contract,indent=2),encoding='utf8')
 verify_paper();reader=PdfReader(PAPER);paper_forms={x['name'].strip('/'):x for x in forms(reader) if x['page']==10}
 data={};refs={};audit=[];provenance=[];vertices=[];dist=[]
 for plan in PLAN:
  ds=plan[0];df,aa,pr=load_sim(plan);data[ds]=df;audit+=aa;provenance.append(pr)
  refpath=OUT/f'paper_{ds}_reference.pdf';assert plan[-1] in paper_forms;save_form(paper_forms[plan[-1]],refpath);refs[ds]=extract(refpath);assert len(refs[ds])==4
  for j,ref in enumerate(refs[ds]):
   for s in ref['series']:
    policy=next(p for p in POLICIES if COLOR_NAMES[p]==s['color'])
    for k,(x,y) in enumerate(s['xy']):vertices.append(dict(dataset=ds,panel=j+1,policy=policy,vertex=k,system_load=x,value=y))
    g=df[df.policy==policy].sort_values('system_load');xy=g[['system_load',METRICS[j]]].to_numpy();inside=(xy[:,0]>=.2)&(xy[:,0]<=3)&(xy[:,1]>=ref['ylim'][0])&(xy[:,1]<=ref['ylim'][1]);scale=np.array([2.8,np.ptp(ref['ylim'])]);dd=[distance_to_polyline(q,s['xy'],scale) for q in xy[inside]]
    dist.append(dict(dataset=ds,panel=j+1,policy=policy,source_points=len(xy),displayed_points=int(inside.sum()),max_axis_scaled_geometric_distance=max(dd,default=0),median_axis_scaled_geometric_distance=float(np.median(dd)) if dd else None))
 pd.concat(data.values()).to_csv(OUT/'simulation_metrics.csv',index=False);pd.DataFrame(audit).to_csv(OUT/'checkpoint_audit.csv',index=False);pd.DataFrame(vertices).to_csv(OUT/'paper_curve_vertices.csv',index=False);pd.DataFrame(dist).to_csv(OUT/'overlay_distances.csv',index=False)
 for stem,subset,over in [('figure7_overlay',None,True),('figure7_simulation',None,False),('figure7_helios_overlay',['helios'],True),('figure7_philly_overlay',['philly'],True)]:draw(data,refs,stem,subset,over)
 checks=dict(complete=True,configs=320,expected=320,panels=8,all_checkpoint_stats_match_csv=True,max_recomputed_jct_error_hours=max(r['jct_error_hours'] for r in audit),simulator_and_trace_hashes_match=True,runner_provenance_caveat='Historical Helios controller hash differs from current controller; recorded checkpoint specs and stats audited independently. No resume or rerun performed.',paper_sha256=sha(PAPER),provenance=provenance,elapsed_render_and_audit_seconds=time.perf_counter()-tic,simulation_rerun=False,scope='Replot of full previously executed simulator sweeps; not the sparse three-node quick plot',axis_scaled_distance_is_geometric_only=True)
 (OUT/'checks.json').write_text(json.dumps(checks,indent=2),encoding='utf8');print(json.dumps({k:v for k,v in checks.items() if k!='provenance'}),flush=True)
if __name__=='__main__':main()
