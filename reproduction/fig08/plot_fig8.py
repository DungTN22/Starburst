import os
"""Plot measured checkpoints. No digitized, fitted, or invented reference values."""
import json, os, pickle, sys, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parents[1]
RESULTS = Path(os.environ.get('STARBURST_FIG8_RESULTS', str(ROOT/'results'))).resolve()
sys.path.insert(0, str(REPO_ROOT))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reproduction.figure_checks import require_matplotlib_panel_alignment

def main():
    out = RESULTS
    rows, counts = [], {}
    for dataset in ['philly', 'helios']:
        folder = out/f'{dataset}_300000'
        expected = json.loads((folder/'manifest.json').read_text())['configurations'] if (folder/'manifest.json').exists() else 0
        paths = sorted(folder.glob('run_*.pkl'))
        counts[dataset] = [len(paths), expected]
        for path in paths:
            with path.open('rb') as f:
                r = pickle.load(f)
            c = r['simulator_spec']
            policy = c['waiting_policy']
            label = ('Constant-Wait + No-SJ' if c['long_job_thres']>0 else 'Constant-Wait') if policy=='constant' else 'Starburst (No-TE)' if 'capacity' in policy else 'Starburst'
            rows.append(dict(dataset=dataset, checkpoint=path.stem, label=label,
                             waiting_policy=policy, waiting_factor=c['waiting_factor'],
                             long_job_thres=c['long_job_thres'], **r['stats']))
    if not rows:
        return
    df = pd.DataFrame(rows)
    for dataset in counts:
        mask = df.dataset==dataset
        if mask.any():
            df.loc[mask, 'normalized_cloud_cost'] = df.loc[mask, 'total_cloud_cost']/df.loc[mask, 'total_cloud_cost'].max()
    df.to_csv(out/'figure8_summary.tmp.csv', index=False)
    os.replace(out/'figure8_summary.tmp.csv',out/'figure8_summary.csv')
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size': 10, 'pdf.fonttype':42, 'svg.fonttype':'none', 'axes.spines.top':False, 'axes.spines.right':False})
    colors = {'Constant-Wait':'tab:orange','Constant-Wait + No-SJ':'tab:green','Starburst':'tab:red','Starburst (No-TE)':'tab:purple'}
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.6))
    for ax, dataset, letter in zip(axes, ['philly','helios'], ['a','b']):
        sub = df[df.dataset==dataset]
        for label, color in colors.items():
            grp = sub[sub.label==label].sort_values('waiting_factor')
            ax.plot(grp.avg_jct, grp.normalized_cloud_cost, color=color, marker='.', ms=5, label=label)
        base = sub[(sub.waiting_policy=='constant') & (sub.waiting_factor==0) & (sub.long_job_thres==-1)]
        if len(base):
            ax.scatter(base.avg_jct, base.normalized_cloud_cost, marker='X', color='tab:blue', s=55, zorder=4, label='No-Wait')
        ax.set_title(f'{dataset.capitalize()}: {counts[dataset][0]}/{counts[dataset][1]} configurations', fontsize=11)
        ax.text(0,1.12,letter,transform=ax.transAxes,fontweight='bold',fontsize=12)
        ax.set_xlabel('Average JCT (hours)')
        ax.set_ylabel('Normalized cloud cost')
        ax.set_ylim(bottom=-.02, top=1.05)
        ax.grid(alpha=.25)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5,.07), ncol=3, frameon=False)
    complete = all(a==b and b>0 for a,b in counts.values())
    state = 'COMPLETE' if complete else 'IN PROGRESS — incomplete curves'
    fig.text(.5,.015,f'{state} | 300,000 jobs/trace; seed 1337; warmup 5,000 at each end',ha='center',fontsize=9)
    fig.subplots_adjust(left=.07,right=.98,bottom=.32,top=.81,wspace=.32)
    require_matplotlib_panel_alignment(fig,json_out=str(out/'figure8.alignment.json'),strict=True)
    fig.savefig(out/'figure8_local.tmp.png', dpi=300)
    fig.savefig(out/'figure8_local.tmp.pdf')
    fig.savefig(out/'figure8_local.tmp.svg')
    for ext in ['png','pdf','svg']:
        os.replace(out/f'figure8_local.tmp.{ext}', out/f'figure8_local.{ext}')
    plt.close(fig)
    selected = df[((df.label.str.startswith('Constant')) & (df.waiting_factor.isin([0,.5,1]))) |
                  ((df.label=='Starburst') & (df.waiting_factor.isin([.04,.08]))) |
                  ((df.label=='Starburst (No-TE)') & (df.waiting_factor.isin([.2,.8])))]
    report = '# Hình 8 — kết quả mô phỏng local\n\n'
    report += f'Trạng thái: {state}. Philly {counts["philly"]}; Helios {counts["helios"]} (đã xong, cần chạy).\n\n'
    report += '300.000 job cho mỗi trace, seed 1337, FIFO, 64 node × 8 GPU, 48 CPU/node. Arrival: Philly 32, Helios 36 job/giờ. Loại warmup 5.000 job đầu và cuối theo simulator gốc.\n\n'
    report += selected[['dataset','label','waiting_factor','avg_jct','total_cloud_cost','normalized_cloud_cost']].to_markdown(index=False)+'\n\n'
    report += ('Trục Y theo notebook: chi phí cấu hình / chi phí lớn nhất trong toàn bộ sweep của trace. '
               'Trong lúc chưa đủ cấu hình, mẫu số tạm thời là max của phần đã chạy và sẽ được cập nhật. '
               'Không bỏ hai dòng Helios [66,67] như notebook, không đặt tọa độ No-Wait bằng tay, không nối dữ liệu tác giả thành kết quả local. '
               'Chưa có đối chiếu số với log gốc tác giả nên chưa kết luận khớp bài báo.\n')
    (out/'RESULTS_VI.md').write_text(report, encoding='utf8')
    (out/'status.json').write_text(json.dumps(dict(complete=complete, counts=counts),indent=2))
    if complete:
        subprocess.run([sys.executable,str(ROOT/'audit_raw_results.py')],check=True,
                       stdout=subprocess.DEVNULL)
    if (out/'author_pdf_curve_vertices.csv').exists():
        subprocess.run([sys.executable,str(ROOT/'compare_fig8.py')],check=False,
                       stdout=subprocess.DEVNULL)

if __name__=='__main__':
    RESULTS.mkdir(parents=True,exist_ok=True)
    lock = RESULTS/'plot.lock'
    try:
        fd = os.open(lock, os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:
        sys.exit(0)
    try:
        main()
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)
