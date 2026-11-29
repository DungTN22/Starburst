"""Render a browsable quick-run comparison report from saved metrics only."""
from pathlib import Path
import argparse,json,time,html
import numpy as np,pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]
NAMES={'zero':'No-Wait','constant':'Constant-Wait','linear_cost_filter_cpu':'Compute-Wait','linear_capacity_filter_cpu':'Resource-Wait','linear_runtime':'Runtime-Wait','linear_cost':'Compute-Wait','linear_capacity':'Resource-Wait'}
def label(key):
 parts=key.split(';');name=NAMES.get(parts[0],parts[0]);sj=parts[1].split('=')[1]
 if name=='Resource-Wait' and float(sj)>0:name='Star-Wait'
 return name+'; '+ '; '.join(parts[1:])
def main():
 p=argparse.ArgumentParser();p.add_argument('--jobs',type=int,default=10000);p.add_argument('--points',type=int,default=4);p.add_argument('--out',type=Path);a=p.parse_args();base=a.out or ROOT/'reproduction_results'/f'quick_all_{a.jobs}_{a.points}'
 report=[];cards=[]
 folders={p.name:p for p in base.iterdir() if p.is_dir()}
 overrides=base/'full_trace'
 if overrides.exists():folders.update({p.name:p for p in overrides.iterdir() if p.is_dir() and (p/'checks.json').exists()})
 fast=base/'parallel_full_trace'
 if fast.exists():folders.update({p.name:p for p in fast.iterdir() if p.is_dir() and (p/'checks.json').exists()})
 for folder in sorted(folders.values(),key=lambda p:p.name):
  if not folder.is_dir() or not (folder/'checks.json').exists():continue
  start=time.perf_counter();c=json.loads((folder/'checks.json').read_text());m=json.loads((folder/'manifest.json').read_text());q=pd.read_csv(folder/'metrics.csv');f=pd.read_csv(folder/'full_selected.csv');assert len(q)==c['expected']
  assert q['index'].is_unique and set(q['index'])==set(f['index']);config={i:x for i,x in zip(m['original_indices'],m['original_configs'])}
  for df in [q,f]:
   df['factor']=df['index'].map(lambda i:float(config[i]['waiting_policy'].rsplit('-',1)[1]));df['arrival_rate']=df['index'].map(lambda i:config[i]['jobgen_spec'].get('arrival_rate',0));den=f.avg_cloud_cost.max();df['normalized_cloud_cost']=df.avg_cloud_cost/den if den else 0
  name=folder.name
  if name in ['09','15']:
   for df in [q,f]:
    df['cv']=df['index'].map(lambda i:config[i]['jobgen_spec'].get('cv_factor',1))
    df['policy_base']=df['index'].map(lambda i:config[i]['waiting_policy'].rsplit('-',1)[0])
    b=df[df.policy_base=='zero'].set_index(['arrival_rate','cv']).avg_cloud_cost
    assert b.index.is_unique
    df['saving_rate']=[float(b.loc[(r.arrival_rate,r.cv)])-r.avg_cloud_cost for r in df.itertuples()]
   den=f.saving_rate.max()
   for df in [q,f]:df['normalized_savings_rate']=df.saving_rate/den if den>0 else 0
  node=name.startswith('07') or name in ['11','12','14']
  metrics=['normalized_cloud_cost','avg_jct','avg_waiting'];x='cluster_size' if node else 'factor'
  if name=='12':metrics=['90_wait','99_wait','90_jct','99_jct']
  if name.startswith('07'):metrics=['normalized_cloud_cost','avg_jct','cluster_utilization']
  if name in ['15','09']:x='arrival_rate';metrics=['normalized_savings_rate','avg_jct']
  fig,axs=plt.subplots(1,len(metrics),figsize=(6*len(metrics),4.8),squeeze=False);axs=axs[0]
  variants=q.variant.unique()
  for j,key in enumerate(variants):
   g=q[q.variant==key].sort_values(x);h=f[f.variant==key].sort_values(x);color=plt.get_cmap('tab10')(j%10)
   for ax,col in zip(axs,metrics):
    if not node and name not in ['15','09'] and col=='normalized_cloud_cost':xx='avg_jct'
    else:xx=x
    ax.plot(g[xx],g[col],'-o',color=color,label=label(key),ms=3);ax.plot(h[xx],h[col],'--',color=color,alpha=.7)
    ax.set(xlabel={'cluster_size':'Cluster nodes','factor':'Waiting-policy factor','arrival_rate':'Arrival rate (jobs/hour)','avg_jct':'Average JCT (hours)'}[xx],ylabel={'normalized_cloud_cost':'Cloud cost rate / full-reference maximum','avg_jct':'Average JCT (hours)','avg_waiting':'Average waiting time (hours)','normalized_savings_rate':'Savings rate / full-reference maximum','cluster_utilization':'Cluster utilization'}.get(col,col));ax.grid(alpha=.25)
    if xx=='factor':ax.set_xscale('symlog',linthresh=max(g[xx][g[xx]>0].min() if (g[xx]>0).any() else 1,1e-8))
  # Keep the operating region readable; full extents remain in comparison.png and CSV.
  focused=False
  if not node and name not in ['15','09'] and max(q.avg_jct.max(),f.avg_jct.max())>3*f.avg_jct.min():
   baseline=float(f.avg_jct.min());axs[0].set_xlim(min(q.avg_jct.min(),baseline)*.95,baseline*1.6);axs[0].set_title('Operating-region view; full range in comparison.png',fontsize=9);axs[1].set_yscale('symlog',linthresh=max(baseline,1));axs[2].set_yscale('symlog',linthresh=.05);focused=True
  # Put long configuration labels below the plot rather than obscure the curves.
  handles,labels=axs[0].get_legend_handles_labels();fig.legend(handles,labels,loc='lower center',fontsize=6,ncol=2)
  bottom=.16+.025*((len(variants)+1)//2)
  fig.suptitle(f'Quick Figure {name}: {m["jobs"]:,} jobs | solid=quick; dashed=full local at identical selected configs',fontsize=11)
  fig.tight_layout(rect=[0,bottom,1,.94]);fig.savefig(folder/'trend_comparison.png',dpi=150);plt.close(fig)
  paired=q.merge(f,on='index',suffixes=('_quick','_full'),validate='one_to_one');rel=abs(paired.avg_jct_quick-paired.avg_jct_full)/paired.avg_jct_full*100
  row=dict(figure=name,configs=len(q),jobs=m['jobs'],elapsed_seconds=c['elapsed_seconds'],elapsed_scope=c.get('elapsed_scope','single invocation unless resumed; see logs'),cached_configs_at_start=c.get('cached_configs_at_start'),workers=c.get('workers',1),successful_config_seconds=c['successful_config_seconds'],mean_jct_relative_difference_pct=float(rel.mean()),max_jct_relative_difference_pct=float(rel.max()),render_seconds=time.perf_counter()-start,complete=c['complete']);report.append(row)
  audit_path=folder/'trend_audit.json'
  note=''
  if audit_path.exists():
   audit=json.loads(audit_path.read_text());agreement=audit.get('direction_agreement');score='N/A' if agreement is None else f'{100*agreement:.1f}%'
   note=f'<p><b>{html.escape({'Needs review':'Cần kiểm tra thêm','Matches full local at selected configurations':'Khớp bản đầy đủ tại các cấu hình đã chọn','Selected directions agree; magnitudes still differ':'Cùng chiều tại các điểm đã chọn; giá trị còn chênh lệch'}.get(audit['assessment'],audit['assessment']))}</b> | Same-direction score: {score}; collapsed metric branches: {audit["collapsed_metric_branches"]}; reversed metric branches: {audit.get("reversed_metric_branches",0)}; large magnitude differences: {audit.get("large_magnitude_branches",0)}. This score covers selected points only.</p>'
  cards.append(f'<section><h2 id="figure-{html.escape(name)}">Figure {html.escape(name)}</h2>{note}<p>{m["jobs"]:,} jobs; warm-up {m["warmup"]:,} at each end. {len(q)} configurations; cached at start: {c.get("cached_configs_at_start","not recorded")}; workers: {c.get("workers",1)}; final invocation {c["elapsed_seconds"]:.1f}s; sum of successful configuration runtimes {c["successful_config_seconds"]:.1f}s (excludes setup/retry/interruption). Mean JCT difference: {rel.mean():.2f}%; maximum: {rel.max():.2f}%.</p><img src="{folder.relative_to(base).as_posix()}/trend_comparison.png"><p><a href="{folder.relative_to(base).as_posix()}/metrics.csv">Quick CSV</a> | <a href="{folder.relative_to(base).as_posix()}/full_selected.csv">Full selected CSV</a> | <a href="{folder.relative_to(base).as_posix()}/comparison.png">Full-range diagnostic</a></p></section>')
 pd.DataFrame(report).to_csv(base/'comparison_summary.csv',index=False)
 title='Starburst — đối chiếu lượt chạy rút gọn và toàn trace'
 (base/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>'+title+'</title><style>body{font:16px system-ui;max-width:1500px;margin:32px auto;padding:16px;background:#f5f6f8}section{background:white;padding:20px;margin:24px 0;border-radius:12px}img{width:100%}</style><h1>'+title+'</h1><p>Solid: new quick simulation. Dashed: previously completed local simulation at the same selected configurations; not direct paper data. Cloud cost per simulated hour uses one shared full-reference scale. Workloads use a centered contiguous window of the original full workload with explicit warmup. Sparse grids and shorter windows may change trends; agreement must be assessed per figure. Timings are actual measurements, not a fixed five-minute guarantee. Figures 7 and 12 use the entire original trace at 48/64/80 nodes; other groups use shorter windows. The selected configuration grids are sparse.</p><p><a href="TREND_AUDIT_VI.md">Trend audit report</a> | <a href="trend_audit_summary.csv">Audit CSV</a></p>'+''.join(cards),encoding='utf8')
 lines=['# Kết quả mô phỏng nhanh các hình','',f'Số job và số cấu hình ghi riêng theo từng hình; Hình 7/12 dùng 3 mức node, các nhóm khác tối đa 4 điểm mỗi nhánh. Nét liền: bản nhanh; nét đứt: local đầy đủ tại cùng cấu hình, không phải tọa độ bài báo.','', '| Nhóm hình | Số cấu hình | Thời gian đo (s) | Chênh JCT TB (%) | Chênh JCT lớn nhất (%) |','|---|---:|---:|---:|---:|']
 for r in report:lines.append(f'| {r["figure"]} | {r["configs"]} | {r["elapsed_seconds"]:.1f} | {r["mean_jct_relative_difference_pct"]:.2f} | {r["max_jct_relative_difference_pct"]:.2f} |')
 lines+=['','Chênh JCT so trực tiếp giữa hai lần chạy tại cùng cấu hình. Không coi đây là sai số so bài báo. Chi phí theo giờ được chia cùng một mẫu số của bản đầy đủ để so sánh trên cùng thang đo. Cột thời gian thực thi cấu hình trong CSV tách riêng; elapsed khi resume gồm đọc cache, chưa gồm thời gian lượt bị ngắt.','', 'Các hình này là bản xem xu hướng giảm quy mô; không thay thế các hình tái lập đầy đủ. Các chỉ số/biểu đồ đã rút gọn được ghi rõ trên trục.']
 (base/'REPORT_VI.md').write_text('\n'.join(lines),encoding='utf8');print(pd.DataFrame(report).to_string(index=False))
if __name__=='__main__':main()

