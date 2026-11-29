"""Plot stored AI pilot evaluations without pooling different experiment protocols."""
from pathlib import Path
import hashlib
import json
import sys
import subprocess

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MaxNLocator

ROOT = Path('C:/Starburst')
OUT = ROOT / 'reproduction/report/ai_comparison_20261118'
OUT.mkdir(parents=True, exist_ok=True)
QA = Path('C:/Users/hongp/.codex/skills/nature-figure/scripts')
sys.path.insert(0, str(QA))
from audit_panel_alignment import require_matplotlib_panel_alignment

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
    'axes.spines.top': False, 'axes.spines.right': False,
    'pdf.fonttype': 42, 'svg.fonttype': 'none', 'axes.axisbelow': True})

CONTRACT = {
    'question': 'AI thay đổi chi phí, JCT và thời gian chờ so với baseline trong từng bộ test như thế nào?',
    'claim': 'Lợi ích phụ thuộc baseline và chỉ số; không có xếp hạng chung giữa các harness.',
    'archetype': 'quantitative grid', 'backend': 'python',
    'panels': ['chi phí tài nguyên', 'JCT trung bình', 'tổng thời gian chờ', 'chờ lãng phí hoặc P95'],
    'bar_origin': 0, 'uncertainty': 'Stored selected-policy aggregate evaluations; no inferred confidence intervals.',
    'exports': ['png', 'pdf', 'svg', 'csv'], 'new_training_or_simulation': False,
    'roundoff_rule': 'Absolute wait below 1e-8 job-minutes is displayed as zero; original CSV is retained.'}
(OUT/'figure_contract.json').write_text(json.dumps(CONTRACT, ensure_ascii=False, indent=2), encoding='utf-8')

SPECS = [
 {'id':'01_event_reward', 'title':'Học ngân sách chờ: PPO và REINFORCE',
  'subtitle':'Ba kịch bản test × 250 job; mỗi cột là trung bình của ba kịch bản',
  'path':'C:/Starburst_ppo_trial/results/summary.csv',
  'policies': [('constant_0','No-Wait'),('constant_15','Constant-15'),('queue_aware','Queue-aware'),
      ('ppo_w10.0_s42','PPO'),('reinforce_w0.1_s43','REINFORCE')],
  'note':'PPO và REINFORCE là các ứng viên được chọn riêng trên validation, khác hệ số phạt cloud.',
  'caption':'Hình AI-1. PPO và REINFORCE được so với ba baseline trên cùng bộ test. REINFORCE giảm chi phí và JCT so Queue-aware, nhưng tăng chờ lãng phí. Hai ứng viên khác hệ số phạt cloud nên hình không cô lập tác động của riêng thuật toán.'},
 {'id':'02_ppo_v2', 'title':'PPO v2: thay đổi thời lượng học và đầu vào',
  'subtitle':'Ba kịch bản test × 250 job; mỗi cột là trung bình của ba kịch bản',
  'path':'C:/Starburst_ppo_v2/results/summary.csv',
  'policies':[('constant_0','No-Wait'),('constant_15','Constant-15'),('queue_aware','Queue-aware'),
      ('simple24_w1.0_s42','PPO: 16 đặc trưng\n24 lượt huấn luyện'),('simple96_w1.0_s42','PPO: 16 đặc trưng\n96 lượt huấn luyện'),('rich96_w1.0_s42','PPO: 240 đặc trưng\n96 lượt huấn luyện')],
  'note':'',
  'caption':'Hình AI-2. So sánh ba cấu hình PPO v2 với No-Wait, Constant-15 và Queue-aware.'},
 {'id':'03_ppo_10k', 'title':'PPO v2: đánh giá trên 10.000 job liên tục',
  'subtitle':'Cùng 10.000 job, cụm 4 node; mỗi cột là kết quả của một lượt đánh giá',
  'path':'C:/Starburst_ppo_v2/results_10k/summary.csv',
  'policies':[('direct_cloud','No-Wait'),('queue_aware','Queue-aware'),('ai_rich96','AI Rich-96')],
  'note':'Chi phí AI gần bằng No-Wait: chênh lệch 0,00821 giờ tài nguyên có trọng số.',
  'caption':'Hình AI-3. Trên 10.000 job, Rich-96 giảm cả tổng chờ và chờ lãng phí so Queue-aware. So No-Wait, chi phí gần như bằng nhau và JCT tăng khoảng 0,495 giây/job. Đây là một lượt đánh giá, chưa phải bằng chứng ổn định qua nhiều seed.'},
 {'id':'04_pcn', 'title':'PCN-inspired: đánh đổi chi phí và thời gian',
  'subtitle':'Tám kịch bản test × 256 job; chi phí và tổng chờ cộng trên cả tám lượt',
  'path':'C:/Starburst_placement_ai/pcn_wait_pilot/results/test_summary.csv',
  'policies':[('no_wait','No-Wait'),('constant','Constant-15'),('compute','Compute-Wait'),('pcn','PCN-inspired')],
  'note':'JCT và P95 là trung bình chỉ số từng kịch bản; P95 không phải phân vị của dữ liệu gộp.',
  'caption':'Hình AI-4. Biến thể PCN-inspired tiết kiệm chi phí so No-Wait và Constant-15 nhưng chưa vượt Compute-Wait. So Compute-Wait, chi phí, JCT và P95 đều tăng. Tổng chờ được đổi từ job-giờ sang job-phút; không có chỉ số chờ lãng phí trong CSV tổng hợp này.'},
 {'id':'05_placement', 'title':'PPO chọn cách đặt job lên node — kết quả lịch sử',
  'subtitle':'Cùng 10.000 job test; simulator lịch sử, trước bản sửa stable-v2',
  'path':'C:/Starburst_placement_ai/placement_100k/comparison_longer/summary.csv',
  'policies':[('first-fit','First-fit'),('best-fit','Best-fit'),('worst-fit','Worst-fit'),
      ('ppo_old','PPO cũ'),('ppo_longer','PPO học dài')],
  'note':'Hai checkpoint PPO khác cả seed và số episode; cần đánh giá lại trên engine đã sửa.',
  'caption':'Hình AI-5. PPO học dài cải thiện JCT và thời gian chờ so PPO cũ, nhưng chưa vượt Best-fit. Các số liệu này được tạo trên simulator lịch sử có vấn đề đã ghi nhận về sự kiện và tài nguyên đa node; chỉ dùng làm kết quả khảo sát, chưa làm bằng chứng cải thiện chính.'}
]

def fmt(v, digits=2):
    return f'{v:,.{digits}f}'.replace(',', '_').replace('.', ',').replace('_', '.')

selected = set(sys.argv[1:])
records=[]
for s in SPECS:
    if selected and s['id'] not in selected:
        records.append(next(r for r in json.loads((OUT/'manifest.json').read_text(encoding='utf-8')) if r['id']==s['id']))
        continue
    src=Path(s['path']); raw=pd.read_csv(src)
    key='method' if s['id']=='04_pcn' else 'policy'
    assert raw[key].is_unique
    assert set(raw[key]) == {k for k,_ in s['policies']}, 'Every stored policy must be plotted'
    d=raw.set_index(key).loc[[k for k,_ in s['policies']]].copy()
    d.insert(0,'display_policy',[v for _,v in s['policies']])
    if s['id']=='04_pcn':
        d['cloud_cost']=d['cost']; d['total_wait_minutes']=d['wait_hours']*60
    for c in ['total_wait_minutes','wasted_wait_minutes']:
        if c in d:
            assert (d[c]>=-1e-8).all()
            d.loc[d[c].abs()<1e-8,c]=0.
    d.to_csv(OUT/(s['id']+'_source_data.csv'),encoding='utf-8-sig')
    metrics=[('cloud_cost','a  Chi phí cloud','Giờ tài nguyên có trọng số'),
        ('mean_jct_minutes','b  Thời gian hoàn thành trung bình','Phút/job'),
        ('total_wait_minutes','c  Tổng thời gian chờ','Job-phút')]
    metrics.append(('p95_jct_minutes','d  JCT P95 trung bình','Phút/job') if s['id']=='04_pcn'
        else ('wasted_wait_minutes','d  Chờ rồi vẫn chuyển cloud','Job-phút'))
    fig,axs=plt.subplots(2,2,figsize=(10.6,7.25))
    fig.subplots_adjust(left=.155,right=.97,bottom=.13,top=.80,wspace=.66,hspace=.65)
    fig.text(.055,.965,s['title'],fontsize=15,weight='bold',va='top')
    fig.text(.055,.917,s['subtitle'],fontsize=10,va='top')
    fig.text(.055,.872,'Màu xám: baseline  |  Màu xanh: AI  |  Giá trị thấp hơn là tốt hơn',fontsize=10,color='#36546b')
    y=np.arange(len(d))
    colors=['#197d92' if any(t in label for t in ['PPO','REINFORCE','Simple','Rich','PCN','AI ']) else '#a8b2bf' for label in d.display_policy]
    for ax,(metric,title,unit) in zip(axs.flat,metrics):
        v=d[metric].to_numpy(float)
        assert np.isfinite(v).all()
        ax.barh(y,v,color=colors,height=.6,zorder=3)
        ax.set_yticks(y,labels=d.display_policy,fontsize=9)
        ax.invert_yaxis(); ax.set_ylim(len(y)-.4,-.65)
        ax.set_xlim(0,max(v.max()*1.34,1))
        ax.set_title(title,fontsize=11,weight='bold',loc='left',pad=12)
        ax.set_xlabel(unit,fontsize=9,labelpad=5)
        ax.xaxis.set_major_locator(MaxNLocator(3))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda x,_:fmt(x,0)))
        ax.tick_params(axis='both',length=0,labelsize=9)
        ax.grid(False)
        digits=5 if s['id']=='03_ppo_10k' and metric=='cloud_cost' else (4 if metric=='mean_jct_minutes' else 2)
        for yi,value in zip(y,v):
            ax.text(value+ax.get_xlim()[1]*.018,yi,fmt(value,digits),va='center',fontsize=8.5)
    # Notes live outside the quantitative panels, with no overlays or truncated axes.
    if s['note']:
        fig.text(.055,.047,s['note'],fontsize=9,va='bottom',color='#3c4650')
    fig.canvas.draw()
    base=OUT/s['id']
    require_matplotlib_panel_alignment(fig,json_out=str(base)+'.alignment.json',strict=True,tolerance_pt=1.5,gutter_tolerance_pt=1.5)
    fig.savefig(str(base)+'.png',dpi=300,facecolor='white')
    fig.savefig(str(base)+'.pdf',facecolor='white')
    fig.savefig(str(base)+'.svg',facecolor='white')
    plt.close(fig)
    rec={**s,'source_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'rows':len(d),
         'excluded_rows':0,'new_simulation':False,'cost_unit':'GPU-hours + CPU-hours/53'}
    records.append(rec)
    print(s['id'], 'rendered',len(d),'policies')
(OUT/'manifest.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')

md=['# Đồ thị so sánh AI và baseline','',
    'Các đồ thị được dựng từ CSV đã lưu, không huấn luyện hoặc chạy mô phỏng mới. Mỗi hình chỉ so sánh các phương án trong cùng bộ test. Các cột dùng trục bắt đầu từ 0, có ghi số cụ thể. Chi phí tính bằng GPU-hours + CPU-hours/53, không phải USD. JCT là thời gian từ lúc job đến đến khi hoàn thành. Tổng chờ và chờ lãng phí tính bằng job-phút; mười job chờ một phút đóng góp mười job-phút.', '',
    'Không có khoảng tin cậy trên các bảng tổng hợp này; các chênh lệch nhỏ chưa được khẳng định có ý nghĩa thống kê. Không cộng hoặc lấy trung bình kết quả giữa các hình.','']
for i,s in enumerate(SPECS,1):
    md += [f'## {i}. {s["title"]}', '',f'![{s["title"]}]({s["id"]}.png)','',s['caption'],'',f'CSV nguồn: {s["path"]}', '']
md += ['## Các nhánh chưa có đủ chỉ số để vẽ cùng mẫu','',
    'Random Forest mới được đánh giá accuracy và MAE dự báo; chưa có rollout lập lịch để đo chi phí, JCT và thời gian chờ. Lookahead là đối chứng thay một quyết định, chưa phải scheduler hoàn chỉnh. Vì vậy hai nhánh này không được đưa vào bảng xếp hạng chi phí–JCT–thời gian chờ.','',
    '## Trạng thái đồng bộ Docs','', 'Chưa chèn: kết nối Google Drive báo USER_NOT_LOGGED_IN; trình duyệt không khả dụng. Ảnh và chú thích đã lưu để đồng bộ khi kết nối hoạt động.']
(OUT/'README_VI.md').write_text('\n'.join(md),encoding='utf-8')
html='<html><meta charset="utf-8"><title>So sánh AI và baseline</title><style>body{font:17px Arial;max-width:1050px;margin:40px auto;line-height:1.5}img{width:100%}section{margin-bottom:50px}</style><h1>So sánh AI và baseline</h1><p>Mỗi hình là một bộ test riêng. Chi phí tính bằng giờ tài nguyên có trọng số; JCT tính bằng phút/job; thời gian chờ tính bằng job-phút.</p>'
for s in SPECS:
    html+=f'<section><h2>{s["title"]}</h2><img src="{s["id"]}.png"><p>{s["caption"]}</p><a href="{s["id"]}.pdf">PDF</a> · <a href="{s["id"]}_source_data.csv">CSV</a></section>'
(OUT/'index.html').write_text(html+'</html>',encoding='utf-8')
