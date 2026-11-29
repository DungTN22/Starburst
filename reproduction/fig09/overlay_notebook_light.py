"""Figure9 saved notebook output with independent reduced-window overlays."""
from pathlib import Path
import sys,json,base64,hashlib,math
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from reproduction.fig08.overlay_notebook_light import clipline
from reproduction.fig09.run_fig9 import label
from skyburst import job_gen
from skyburst.traces.helios import load_helios_traces
sys.path.insert(0,str(Path.home()/'.codex/skills/nature-figure/scripts'))
from audit_panel_alignment import require_matplotlib_panel_alignment
OUT=ROOT/'reproduction_results/figure9_notebook_light_overlay';NB=ROOT/'skyburst/notebooks/fig9_ablate_waiting_policy.ipynb';SOURCE=ROOT/'reproduction_results/quick_steady_v2/09'
POL=['No-Wait','Constant-Wait','Runtime-Wait','Resource-Wait','Star-Wait','Compute-Wait'];COL=['tab:blue','tab:orange','tab:green','tab:brown','tab:purple','tab:red'];MARK=['+','v','^','D','s','o']
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['DejaVu Sans'],'font.size':9,'pdf.fonttype':42,'svg.fonttype':'none'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 OUT.mkdir(exist_ok=True)
 (OUT/'figure_contract.json').write_text(json.dumps(dict(question='Do light-run waiting policies follow the shapes in the original saved Figure9?',archetype='image plate + quant',panels=['normalized cost savings','average JCT'],backend='Python',background='Unmodified notebook cell4 PNG',overlay='24 prior measured simulator runs, six policies x four arrival rates',axes='Original printed ticks and frame preserved',uncertainty='One fixed window; no confidence intervals',normalization='Explicit maximum-savings division in original Figure9 notebook'),indent=2))
 nb=json.loads(NB.read_text(encoding='utf8'));raw=next(o['data']['image/png'] for o in nb['cells'][4]['outputs'] if 'image/png' in o.get('data',{}));raw=''.join(raw) if isinstance(raw,list) else raw;p=OUT/'original_notebook.png';p.write_bytes(base64.b64decode(raw));image=plt.imread(p);assert image.shape[:2]==(403,975)
 m=json.loads((SOURCE/'manifest.json').read_text());check=json.loads((SOURCE/'checks.json').read_text());assert check['complete'];assert sha(Path(m['trace']))==m['trace_sha256']
 for key,h in m['source_sha256'].items():assert sha(ROOT/key)==h,('Source mismatch',key)
 q=pd.read_csv(SOURCE/'metrics.csv');assert len(q)==24 and not q.duplicated('index').any();configs=dict(zip(m['original_indices'],m['original_configs']))
 q['policy']=q['index'].map(lambda i:label(configs[i]));q['arrival_rate']=q['index'].map(lambda i:configs[i]['jobgen_spec']['arrival_rate']);assert set(q.policy)==set(POL)
 for row in q.itertuples():
  r=json.loads((SOURCE/f'run_{row.index:04}.json').read_text())
  for key in ['total_cloud_cost','avg_jct','cluster_utilization']:assert np.isclose(r[key],getattr(row,key),rtol=1e-11,atol=1e-9)
  a=next(line.split() for line in (SOURCE/f'run_{row.index:04}.log').read_text().splitlines() if line.strip().startswith('fifo '))
  for key,k in [('total_cloud_cost',3),('avg_jct',6)]:assert math.isclose(float(a[k]),getattr(row,key),rel_tol=1e-5,abs_tol=1e-5)
 # Recreate only the input window, not simulator outcomes. The generator resets
 # sampling RNG to the seed independently of arrival-rate scaling; verify the
 # measured mean and offered load against recorded metadata at each rate.
 rawtrace=load_helios_traces(str(Path(m['trace']).parent));c=m['original_configs'][0];spec=c['jobgen_spec'];jobs=job_gen.generate_helios_jobs(rawtrace,**{k:v for k,v in spec.items() if k!='dataset'})
 offset=int(q.window_offset.iloc[0]);n=int(q.jobs.iloc[0]);warm=int(q.warmup_jobs.iloc[0]);window=jobs[offset:offset+n];assert len(window)==40000
 volume=float(np.mean([j.runtime*j.num_gpus for j in window]));measured=window[warm:n-warm+1];measured_mean=float(np.mean([j.runtime for j in measured]));assert np.allclose(q.mean_runtime_hours,measured_mean,atol=1e-10)
 measured_power=sum(j.runtime*j.num_gpus for j in measured)/(measured[-1].arrival-measured[0].arrival)/512
 assert np.allclose(q.offered_gpu_load,measured_power*q.arrival_rate/spec['arrival_rate'],rtol=1e-10)
 q['system_load_notebook']=q.arrival_rate*volume/512
 base=q[q.policy=='No-Wait'].set_index('arrival_rate').total_cloud_cost;q['baseline_total_cost']=q.arrival_rate.map(base);q['cost_savings_converted']=2.5*(q.baseline_total_cost-q.total_cloud_cost);den=float(q.cost_savings_converted.max());assert den>0
 q['notebook_normalized_cost_savings']=q.cost_savings_converted/den;q['normalization_denominator']=den
 # Notebook column labels are retained verbatim, including its '$' label on a
 # max-normalized cost-savings column; the added footer explains that mismatch.
 frames=[]
 for j,(box,xgrid,ygrid,yticks) in enumerate([([61,88,476,350],[152,261,369],[100,147,195,243,290,338],[1,.8,.6,.4,.2,0]),([550,88,965,350],[641,749,858],[164,247,330],[1.8,1.7,1.6])]):
  xc=np.polyfit(xgrid,[.5,1,1.5],1);yc=np.polyfit(ygrid,yticks,1);frames.append(dict(panel=j+1,box=box,xlim=np.polyval(xc,[box[0],box[2]]).tolist(),ylim=np.polyval(yc,[box[3],box[1]]).tolist(),xgrid=xgrid,xvalues=[.5,1,1.5],ygrid=ygrid,yvalues=yticks,calibration_precision='Raster tick/grid centres approximately 0.5 pixel'))
 fig=plt.figure(figsize=(9.75,5.35),dpi=100);h=535;w=975
 bg=fig.add_axes([0,(h-403)/h,1,403/h]);bg.imshow(image,interpolation='none');bg.axis('off');axes=[];outside=[]
 for j,key in enumerate(['notebook_normalized_cost_savings','avg_jct']):
  f=frames[j];x0,y0,x1,y1=f['box'];ax=fig.add_axes([x0/w,(h-y1)/h,(x1-x0)/w,(y1-y0)/h],label=f'panel{j+1}');ax.set(xlim=f['xlim'],ylim=f['ylim']);ax.set_axis_off();ax.patch.set_alpha(0);axes.append(ax);total=bad=0
  for pol,color,mark in zip(POL,COL,MARK):
   if j==0 and pol=='No-Wait':continue
   z=q[q.policy==pol].sort_values('arrival_rate');x=z.system_load_notebook.to_numpy();y=z[key].to_numpy();inside=(x>=f['xlim'][0])&(x<=f['xlim'][1])&(y>=f['ylim'][0])&(y<=f['ylim'][1]);total+=len(z);bad+=int((~inside).sum())
   q.loc[z.index,f'panel_{j+1}_inside_original_frame']=inside
   v=clipline(x,y,[*f['xlim'],*f['ylim']]);ax.plot(v[:,0],v[:,1],color=color,ls='--',lw=1.3,zorder=5)
   ax.plot(x[inside],y[inside],color=color,ls='none',marker=mark,ms=6,markerfacecolor='white',markeredgewidth=1.3,zorder=6)
  outside.append(dict(panel=j+1,metric=key,observations=total,outside_frame=bad,inside_frame=total-bad))
 fig.text(.063,1-420/h,'Original: solid + filled markers. Light: dashed + hollow markers; straight segments join four measured points.',fontsize=9,va='top')
 fig.legend(handles=[Line2D([],[],color=c,ls='--',marker=mk,markerfacecolor='white',label=pol,ms=5) for pol,c,mk in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.53,1-442/h),ncol=3,frameon=False,fontsize=9)
 fig.text(.063,1-497/h,f'Outside original frame: savings {outside[0]["outside_frame"]}/20; JCT {outside[1]["outside_frame"]}/24. See full-range diagnostic for all measured points.',fontsize=8,va='top')
 fig.text(.063,1-515/h,'Left axis follows notebook: savings / maximum savings (despite its original "$" label).',fontsize=8,va='top')
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axes,row_groups=[[ax.get_label() for ax in axes]],json_out=str(OUT/'alignment.json'),strict=True)
 fig.savefig(OUT/'figure9_notebook_with_light.png',dpi=200);fig.savefig(OUT/'figure9_notebook_with_light.pdf');fig.savefig(OUT/'figure9_notebook_with_light.svg');plt.close(fig)
 # Separate diagnostic shows every measured point; it is not the notebook
 # reproduction and does not modify the axes of the original overlay.
 fig,axs=plt.subplots(1,2,figsize=(9.75,3.9));fig.subplots_adjust(left=.075,right=.985,bottom=.20,top=.76,wspace=.30)
 for j,key in enumerate(['notebook_normalized_cost_savings','avg_jct']):
  ax=axs[j]
  for pol,color,mark in zip(POL,COL,MARK):
   if j==0 and pol=='No-Wait':continue
   z=q[q.policy==pol].sort_values('arrival_rate');ax.plot(z.system_load_notebook,z[key],color=color,linestyle='--',linewidth=1.2,marker=mark,ms=5,markerfacecolor='white',markeredgewidth=1.2)
  ax.set(xlabel='System Load (s)',ylabel='Normalized savings' if j==0 else 'Avg. JCT (hr)');ax.grid(alpha=.25);ax.spines[['top','right']].set_visible(False)
  # Outline the display window of the original notebook for orientation.
  from matplotlib.patches import Rectangle
  f=frames[j];ax.add_patch(Rectangle((f['xlim'][0],f['ylim'][0]),np.ptp(f['xlim']),np.ptp(f['ylim']),fill=False,ls=':',lw=1,color='#777777'))
  ax.set_xlim(0,max(q.system_load_notebook)*1.04)
  low=float(q[key].min());high=float(q[key].max());ax.set_ylim(min(low,f['ylim'][0])-.025*(high-low),max(high,f['ylim'][1])+.025*(high-low))
 fig.suptitle('Diagnostic: all light-run observations; dotted box = original notebook frame',fontsize=11,y=.98)
 fig.legend(handles=[Line2D([],[],color=c,ls='--',marker=mk,markerfacecolor='white',label=pol,ms=5) for pol,c,mk in zip(POL,COL,MARK)],loc='upper center',bbox_to_anchor=(.53,.91),ncol=3,frameon=False,fontsize=9)
 fig.text(.075,.035,'Four measured arrival rates per policy; dashed straight segments only connect observations (no smoothing).',fontsize=9)
 fig.canvas.draw();require_matplotlib_panel_alignment(fig,axes=axs,json_out=str(OUT/'diagnostic.alignment.json'),strict=True)
 fig.savefig(OUT/'light_all_points_diagnostic.png',dpi=200);fig.savefig(OUT/'light_all_points_diagnostic.pdf');fig.savefig(OUT/'light_all_points_diagnostic.svg');plt.close(fig)
 q.to_csv(OUT/'light_overlay_values.csv',index=False);pd.DataFrame(outside).to_csv(OUT/'outside_frame.csv',index=False)
 (OUT/'checks.json').write_text(json.dumps(dict(complete=True,overlay_geometry='Dashed straight segments between four measured points, restored at user request; no smoothing or additional observations',previous_plot_issue='Sparse long segments were hard to interpret; full-range view now exposes endpoints outside the original frame',new_simulation=False,light_configs=24,notebook=str(NB),notebook_sha256=sha(NB),notebook_png_sha256=sha(p),source_csv=str(SOURCE/'metrics.csv'),source_csv_sha256=sha(SOURCE/'metrics.csv'),trace_and_simulator_hashes_match=True,all_json_and_console_metrics_match=True,input_window_recreated_and_measured_metadata_match=True,light_jobs=40000,source_jobs=300000,window_offset=offset,warmup=warm,measured_jobs=len(measured),mean_job_gpu_hours=volume,x_formula='arrival_rate * mean(GPUs * runtime across full 40000-job light input window) / (64 * 8)',savings_denominator=den,normalization_scope='Maximum of converted total savings across all 24 light configurations, not per policy; sparse rates may miss true full-sweep peak',frames=frames,outside_frame=outside,recorded_elapsed_seconds=check['elapsed_seconds'],sum_successful_config_seconds=check['successful_config_seconds'],limitation='Sparse fixed window; no new runs; no claim light data match the original. Original raster axis labels preserved.'),indent=2))
 print(json.dumps(dict(mean_job_gpu_hours=volume,outside_frame=outside)),flush=True)
if __name__=='__main__':main()
