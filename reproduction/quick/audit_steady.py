"""Assess trend direction and magnitude without fitting any simulated result."""
from pathlib import Path
import json, numpy as np, pandas as pd
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'reproduction_results/quick_steady_v2'
def main():
 folders={p.name:p for p in BASE.iterdir() if p.is_dir()}
 if (BASE/'full_trace').exists():folders.update({p.name:p for p in (BASE/'full_trace').iterdir() if p.is_dir() and (p/'checks.json').exists()})
 if (BASE/'parallel_full_trace').exists():folders.update({p.name:p for p in (BASE/'parallel_full_trace').iterdir() if p.is_dir() and (p/'checks.json').exists()})
 rows=[]
 for name,p in sorted(folders.items()):
  if not (p/'checks.json').exists():continue
  q=pd.read_csv(p/'metrics.csv');f=pd.read_csv(p/'full_selected.csv');m=json.loads((p/'manifest.json').read_text());configs=dict(zip(m['original_indices'],m['original_configs']))
  assert q['index'].is_unique and f['index'].is_unique and set(q['index'])==set(f['index'])
  axis='nodes' if name.startswith('07') or name in ['11','12','14'] else 'rate' if name in ['09','15'] else 'factor'
  for d in [q,f]:d['sweep_x']=d['index'].map(lambda i:configs[i]['cluster_size'] if axis=='nodes' else configs[i]['jobgen_spec']['arrival_rate'] if axis=='rate' else float(configs[i]['waiting_policy'].rsplit('-',1)[1]))
  if name in ['09','15']:
   for d in [q,f]:
    d['rate']=d['index'].map(lambda i:configs[i]['jobgen_spec']['arrival_rate'])
    d['cv']=d['index'].map(lambda i:configs[i]['jobgen_spec'].get('cv_factor',1))
    d['base']=d['index'].map(lambda i:configs[i]['waiting_policy'].rsplit('-',1)[0])
    baseline=d[d.base=='zero'].set_index(['rate','cv']).avg_cloud_cost
    assert baseline.index.is_unique
    d['saving_rate']=[float(baseline.loc[(r.rate,r.cv)])-r.avg_cloud_cost for r in d.itertuples()]
  pairs=q.merge(f,on='index',suffixes=('_q','_f'),validate='one_to_one')
  details=[]
  cols=['avg_jct','avg_cloud_cost','avg_waiting']
  plotted=['avg_jct','avg_cloud_cost']
  if name in ['09','15']:cols+=['saving_rate'];plotted=['avg_jct','saving_rate']
  if name=='12':plotted=['90_wait','99_wait','90_jct','99_jct']
  if name=='12':cols+=['90_wait','99_wait','90_jct','99_jct']
  for key,g in pairs.groupby('variant_q',sort=False):
   g=g.sort_values('sweep_x_q')
   for col in cols:
    a=g[col+'_q'].to_numpy();b=g[col+'_f'].to_numpy();tol=max(float(np.ptp(b))*.01,1e-7)
    meaningful=abs(np.diff(b))>tol
    signs=np.sign(np.diff(a));signref=np.sign(np.diff(b));directions=float(np.mean(signs[meaningful]==signref[meaningful])) if meaningful.any() else None
    flatloss=bool(np.ptp(b)>max(abs(b.mean())*.01,1e-6) and np.ptp(a)<np.ptp(b)*.05)
    details.append(dict(variant=key,metric=col,points=len(g),direction_agreement=directions,collapsed_trend=flatloss,quick_range=float(np.ptp(a)),full_range=float(np.ptp(b)),quick_endpoint_change=float(a[-1]-a[0]),full_endpoint_change=float(b[-1]-b[0]),mean_absolute_difference=float(np.mean(abs(a-b))),range_normalized_error=float(np.mean(abs(a-b))/max(float(np.ptp(b)),abs(float(b.mean()))*.01,1e-7))))
  pd.DataFrame(details).to_csv(p/'trend_audit.csv',index=False)
  j=abs(pairs.avg_jct_q-pairs.avg_jct_f)/pairs.avg_jct_f*100
  meaningful=[d['direction_agreement'] for d in details if d['direction_agreement'] is not None and d['metric'] in plotted]
  agreement=float(np.mean(meaningful)) if meaningful else None
  flags=sum(d['collapsed_trend'] for d in details)
  large_magnitude=sum(d['range_normalized_error']>.5 for d in details if d['metric'] in plotted)
  reversed_branches=sum(d['direction_agreement'] is not None and d['direction_agreement']<1 for d in details if d['metric'] in plotted)
  check=json.loads((p/'checks.json').read_text())
  result=dict(figure=name,jobs=int(m['jobs']),configs=len(q),warmup=int(m['warmup']),elapsed_seconds=check['elapsed_seconds'],successful_config_seconds=check['successful_config_seconds'],workers=check.get('workers',1),cached_configs_at_start=check.get('cached_configs_at_start'),elapsed_scope=check.get('elapsed_scope','single invocation unless resumed; see logs'),jct_mean_difference_percent=float(j.mean()),jct_max_difference_percent=float(j.max()),direction_agreement=agreement,collapsed_metric_branches=flags,reversed_metric_branches=reversed_branches,large_magnitude_branches=large_magnitude,assessment='Needs review' if flags or reversed_branches or large_magnitude or float(j.mean())>10 or agreement is not None and agreement<.8 else ('Matches full local at selected configurations' if float(j.max())<1e-7 else 'Selected directions agree; magnitudes still differ'),mean_runtime_hours=float(q.mean_runtime_hours.mean()),offered_gpu_load_min=float(q.offered_gpu_load.min()),offered_gpu_load_max=float(q.offered_gpu_load.max()),full_trace='entire original trace' in m['mode'])
  rows.append(result)
  (p/'trend_audit.json').write_text(json.dumps(result,indent=2),encoding='utf8')
 df=pd.DataFrame(rows);df.to_csv(BASE/'trend_audit_summary.csv',index=False)
 lines=['# Đánh giá các lượt chạy lại','', 'Các lượt này chạy simulator; không huấn luyện mô hình. Đường đứt là bản local đầy đủ tại cùng cấu hình, không phải số liệu trích trực tiếp từ PDF. Không thay số mô phỏng để làm khớp hình.','', 'Cửa sổ được đặt ở giữa workload trước khi xem kết quả; giữ seed, arrival rate, CV, tài nguyên và policy gốc. Đầu và cuối cửa sổ được loại khỏi thống kê theo warm-up đã ghi. Hình 7 và 12 ưu tiên kết quả giữ toàn bộ trace ở các mức node 48/64/80; các nhóm còn lại dùng cửa sổ ngắn.','', 'Nhãn cần kiểm tra được gắn khi chênh JCT trung bình trên 10%, tỷ lệ cùng chiều dưới 80%, hoặc có nhánh bị phẳng hay khác chiều ở bước biến thiên có ý nghĩa. Sai lệch biên độ lớn được đánh dấu khi sai lệch tuyệt đối trung bình vượt 50% biên độ bản đầy đủ (dùng sàn 1% giá trị trung bình để tránh chia gần 0). Hình 9/15 đánh giá trực tiếp mức tiết kiệm chi phí so với No-Wait, đúng đại lượng vẽ. Đây là ngưỡng sàng lọc thực hành, không phải kiểm định thống kê. Tỷ lệ cùng chiều so dấu chênh lệch giữa các điểm liền nhau, bỏ thay đổi của bản đầy đủ nhỏ hơn 1% biên độ nhánh. Đây là kiểm tra mô tả ở các điểm đã chọn, không chứng minh khớp toàn đường cong.','', '| Nhóm | Job | Cấu hình | Thời gian (s) | Chênh JCT TB (%) | Cùng chiều | Nhánh mất xu hướng | Nhánh khác chiều | Nhánh lệch biên độ lớn |','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
 for r in rows:
  agree='—' if r['direction_agreement'] is None else f"{100*r['direction_agreement']:.1f}%"
  lines.append(f"| {r['figure']} | {r['jobs']} | {r['configs']} | {r['elapsed_seconds']:.1f} | {r['jct_mean_difference_percent']:.2f} | {agree} | {r['collapsed_metric_branches']} | {r['reversed_metric_branches']} | {r['large_magnitude_branches']} |")
 lines+=['','Cột thời gian là elapsed của lượt gọi hoàn tất, gồm tạo workload và vẽ ban đầu. Nếu resume, cột này không gồm các lượt trước; tổng thời gian cấu hình thành công được ghi riêng trong CSV, không gồm setup, retry và gián đoạn. Mục tiêu khoảng 300 giây/nhóm; không cam kết mọi nhóm hoàn tất đúng 5 phút. Chạy lại khi có checkpoint sẽ có thời gian lịch và thời gian thực thi khác nhau.','', 'Giới hạn: một cửa sổ và một seed chưa đủ đánh giá độ biến thiên; tải CPU của Helios và các job kéo dài qua biên cửa sổ có thể làm khác kết quả. Các phân vị đuôi cần đọc cùng kích thước mẫu. Nhánh mất xu hướng hoặc khác chiều được giữ nguyên và đánh dấu cần kiểm tra.']
 (BASE/'TREND_AUDIT_VI.md').write_text('\n'.join(lines),encoding='utf8')
 print(df.to_string(index=False))
if __name__=='__main__':main()
