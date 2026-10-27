import os
"""Compare local numerical results with independently recovered author PDF curves.

Distances measure agreement of drawn curves, not paired configuration errors.
"""
import json, sys, pickle, os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ROOT=Path(__file__).resolve().parent
REPO_ROOT=ROOT.parents[1]
RESULTS=Path(os.environ.get('STARBURST_FIG8_RESULTS',str(ROOT/'results'))).resolve()
sys.path.insert(0,str(REPO_ROOT))
from reproduction.figure_checks import require_matplotlib_panel_alignment
from extract_reference_curves import COLORS

def closest(point,vertices,scale):
    a=vertices[:-1]/scale;b=vertices[1:]/scale;p=point/scale
    ab=b-a
    denom=np.sum(ab*ab,axis=1)
    t=np.divide(np.sum((p-a)*ab,axis=1),denom,out=np.zeros(len(a)),where=denom>0)
    q=a+np.clip(t,0,1)[:,None]*ab
    distances=np.linalg.norm(q-p,axis=1)
    index=int(np.argmin(distances))
    return q[index]*scale,float(distances[index])

def main():
    out=RESULTS
    local=pd.read_csv(out/'figure8_summary.csv')
    paper_available=(out/'paper_figure8_curve_vertices.csv').exists()
    reference=pd.read_csv(out/('paper_figure8_curve_vertices.csv' if paper_available else 'author_pdf_curve_vertices.csv'))
    provenance=json.loads((out/'author_pdf_provenance.json').read_text())
    records=[]
    for _,row in local.iterrows():
        meta=next(m for m in provenance if m['dataset']==row.dataset)
        xmin,xmax=meta['xlimits']
        visible=xmin<=row.avg_jct<=xmax and 0<=row.normalized_cloud_cost<=1.000001
        ref=reference[(reference.dataset==row.dataset)&(reference.label==row.label)]
        vertices=ref[['avg_jct','normalized_cloud_cost']].to_numpy()
        point=np.array([row.avg_jct,row.normalized_cloud_cost])
        nearest,distance=closest(point,vertices,np.array([xmax-xmin,1.]))
        validvertices=ref[ref.within_displayed_axes][['avg_jct','normalized_cloud_cost']].to_numpy()
        vertex_error=np.max(abs(validvertices-point),axis=1)
        v=validvertices[int(np.argmin(vertex_error))]
        records.append(dict(row,within_published_axes=visible,
            closest_reference_jct=nearest[0],closest_reference_cost=nearest[1],
            delta_jct_hours=row.avg_jct-nearest[0],delta_normalized_cost=row.normalized_cloud_cost-nearest[1],
            normalized_curve_distance=distance,
            closest_vertex_jct=v[0],closest_vertex_cost=v[1],
            vertex_max_abs_error=float(min(vertex_error)),
            matches_reference_vertex_to_1e_minus_7=bool(min(vertex_error)<1e-7)))
    compared=pd.DataFrame(records)
    compared.to_csv(out/'figure8_point_comparison.csv',index=False)
    visible=compared[compared.within_published_axes]
    summary=visible.groupby(['dataset','label']).agg(
        measured_points=('checkpoint','count'),vertex_matches=('matches_reference_vertex_to_1e_minus_7','sum'),
        mean_curve_distance=('normalized_curve_distance','mean'),max_curve_distance=('normalized_curve_distance','max'),
        mean_absolute_jct_projection_error_hours=('delta_jct_hours',lambda x:abs(x).mean()),
        mean_absolute_cost_projection_error=('delta_normalized_cost',lambda x:abs(x).mean())).reset_index()
    summary.to_csv(out/'figure8_comparison_summary.csv',index=False)
    complete=all(int(sum(local.dataset==dataset))==expected for dataset,expected in [('philly',80),('helios',73)])
    extra_text=''
    extra_path=out/'notebook_factor_check/helios_capacity_0.25.pkl'
    if extra_path.exists():
        with extra_path.open('rb') as f:extra=pickle.load(f)
        maximum=float(local[local.dataset=='helios'].total_cloud_cost.max())
        point=np.array([extra['stats']['avg_jct'],extra['stats']['total_cloud_cost']/maximum])
        ref=reference[(reference.dataset=='helios')&(reference.label=='Starburst (No-TE)')&reference.within_displayed_axes]
        vertices=ref[['avg_jct','normalized_cloud_cost']].to_numpy()
        error=np.max(abs(vertices-point),axis=1)
        extra_check=dict(waiting_factor=.25,avg_jct=float(point[0]),normalized_cost=float(point[1]),
            max_coordinate_error_to_reference_vertex=float(min(error)),matches_to_1e_minus_7=bool(min(error)<1e-7),
            reason='Factor 0.25 explicitly present in author notebook marker condition, unlike factor 0.2 in shell sweep',
            excluded_from_main_grid_counts=True)
        standalone=pd.read_csv(out/'author_pdf_curve_vertices.csv')
        sv=standalone[(standalone.dataset=='helios')&(standalone.label=='Starburst (No-TE)')][['avg_jct','normalized_cloud_cost']].to_numpy()
        extra_check['reference']='Actual paper Figure 8' if paper_available else 'Standalone figure PDF'
        extra_check['error_to_standalone_vertex']=float(np.max(abs(sv-point),axis=1).min())
        (out/'notebook_factor_check/comparison.json').write_text(json.dumps(extra_check,indent=2))
        extra_text='\n\nKiểm tra phụ theo factor=0.25 ghi rõ trong notebook: '+json.dumps(extra_check,ensure_ascii=False)+'\n'
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'pdf.fonttype':42,'svg.fonttype':'none',
                         'axes.spines.right':False,'axes.spines.top':False})
    fig,axes=plt.subplots(1,2,figsize=(10.5,4.9))
    for ax,dataset,letter in zip(axes,['philly','helios'],['a','b']):
        meta=next(m for m in provenance if m['dataset']==dataset)
        for label,color in COLORS.items():
            ref=reference[(reference.dataset==dataset)&(reference.label==label)]
            loc=local[(local.dataset==dataset)&(local.label==label)].sort_values('waiting_factor')
            ax.plot(ref.avg_jct,ref.normalized_cloud_cost,'--',color=color,lw=2,alpha=.8,zorder=2)
            ax.plot(loc.avg_jct,loc.normalized_cloud_cost,'-',color=color,lw=1,alpha=.7,zorder=3)
            ax.scatter(loc.avg_jct,loc.normalized_cloud_cost,s=13,color=color,zorder=4)
        n=int(sum(local.dataset==dataset)); total=80 if dataset=='philly' else 73
        ax.set_title(f'{dataset.capitalize()} — local {n}/{total} configurations',fontsize=11)
        ax.text(0,1.12,letter,transform=ax.transAxes,fontsize=12,fontweight='bold')
        ax.set_xlim(*meta['xlimits']);ax.set_ylim(-.025,1.04)
        ax.set_xlabel('Average JCT (hours)');ax.set_ylabel('Normalized cloud cost')
        ax.grid(alpha=.25)
    family=[Line2D([0],[0],color=c,lw=2,label=k) for k,c in COLORS.items()]
    styles=[Line2D([0],[0],color='.25',ls='-',marker='.',label='Local simulation'),
            Line2D([0],[0],color='.25',ls='--',label='Paper Figure 8' if paper_available else 'Author PDF curve')]
    fig.legend(handles=family,loc='lower center',bbox_to_anchor=(.5,.13),ncol=2,frameon=False)
    fig.legend(handles=styles,loc='lower center',bbox_to_anchor=(.5,.07),ncol=2,frameon=False)
    state='COMPLETE SWEEP' if complete else 'PARTIAL SWEEP'
    fig.text(.5,.015,state+(' | Reference: paper Figure 8, PDF page 11 (printed p. 46)' if paper_available else ' | Reference: standalone author PDF curves'),ha='center',fontsize=9)
    fig.subplots_adjust(left=.075,right=.98,top=.82,bottom=.36,wspace=.31)
    require_matplotlib_panel_alignment(fig,json_out=str(out/'figure8_overlay.alignment.json'),strict=True)
    fig.savefig(out/'figure8_overlay.tmp.png',dpi=300)
    fig.savefig(out/'figure8_overlay.tmp.pdf')
    fig.savefig(out/'figure8_overlay.tmp.svg')
    for ext in ['png','pdf','svg']:
        os.replace(out/f'figure8_overlay.tmp.{ext}',out/f'figure8_overlay.{ext}')
    plt.close(fig)
    exact=int(visible.matches_reference_vertex_to_1e_minus_7.sum())
    text='# Hình 8 — đối chiếu mô phỏng local với PDF vector của tác giả\n\n'
    text+=f'Đã đối chiếu {len(local)} điểm local; {len(visible)} điểm nằm trong khung trục PDF, {len(local)-len(visible)} điểm ngoài khung vẫn giữ trong CSV. {exact}/{len(visible)} điểm trong khung trùng một đỉnh cùng policy của PDF ở ngưỡng 1e-7 trên cả hai tọa độ.\n\n'
    text+=summary.to_markdown(index=False)+'\n\n'
    text+=('Nguồn tham chiếu là hai PDF figure được Git theo dõi trong repo tác giả; đã kiểm tra blob hash khớp checkout upstream commit 39a380a451619dd99bb03bbab14b8012f3f2bd4b. '
        'Chưa xác minh chúng trùng bản PDF cuối của bài báo; ảnh PNG lưu trong notebook có thể khác phiên bản. '
        'Đường nét đứt được trích từ các path vector, hiệu chuẩn bằng grid/tick PDF. Không dùng đường local để tạo đường tham chiếu.\n\n'
        'Sai số đường cong: với mỗi điểm local, tìm hình chiếu gần nhất trên các đoạn thẳng PDF cùng policy; khoảng cách được chuẩn hóa theo độ rộng trục X và một đơn vị trục Y. '
        'Các delta JCT/cost là độ lệch tới hình chiếu đó, KHÔNG phải sai số giữa hai lần chạy cùng waiting factor. '
        'PDF không ghi waiting factor tại từng đỉnh và không chứa absolute cloud cost. Những điểm khớp hình học không tự chứng minh cấu hình gốc giống nhau.\n\n'
        'Ngưỡng trùng đỉnh 1e-7 chỉ kiểm tra độ khớp tọa độ sau chuyển đổi vector, không phải ngưỡng chấp nhận khoa học. '
        'Mọi sai lệch được giữ trong bảng; không tinh chỉnh tham số hoặc co giãn đường local để làm khớp. '
        'Chuẩn hóa chi phí local vẫn dùng max của các cấu hình đã hoàn tất, có thể đổi khi sweep đủ.\n\n'
        'Chưa hoàn tất sweep. Các kết luận chỉ áp dụng cho các điểm đã chạy và tham chiếu PDF figure này. '
        'Không thể kết luận tái lập toàn bộ bài báo; log gốc tác giả vẫn chưa truy cập được.\n')
    text+='\nNhiều cấu hình có thể cho cùng tọa độ khi đường cong bão hòa; số điểm trùng không phải số lần lặp thống kê độc lập. Chỉ chạy một seed theo cấu hình phát hành.\n'
    text+=extra_text
    if paper_available:
        text=text.replace('đối chiếu mô phỏng local với PDF vector của tác giả','đối chiếu mô phỏng local trực tiếp với Hình 8 bài báo')
        start=text.index('Nguồn tham chiếu là hai PDF figure')
        end=text.index('Sai số đường cong:',start)
        verified=json.loads((out/'paper_figure_verification.json').read_text(encoding='utf8'))
        source_note=('Nguồn tham chiếu chính là Hình 8 trích trực tiếp từ atc24-luo (2).pdf trong thư mục học phần của bạn, trang PDF 11, trang in 46. '
            f'SHA256 bài báo: {verified["paper_sha256"]}. Đã trích đủ 8 đường vector và kiểm tra hệ trục. '
            'Bảy đường giống hệt các PDF figure trong repo; đường Helios No-TE có khác biệt, nên dùng đường trong bài báo cho toàn bộ so sánh này. '
            'Đường nét đứt được lấy từ vector của bài báo; các đường local chỉ dùng số đo simulator mới.\n\n')
        text=text[:start]+source_note+text[end:]
        text=text.replace('Chỉ áp dụng cho các điểm đã chạy và tham chiếu PDF figure này','Chỉ áp dụng cho các điểm đã chạy và Hình 8 trong bản bài báo đã kiểm tra')
    differences=visible[~visible.matches_reference_vertex_to_1e_minus_7]
    text+='\nCác điểm trong khung chưa trùng đỉnh tham chiếu (không loại bỏ):\n\n'
    text+=differences[['dataset','label','waiting_factor','avg_jct','normalized_cloud_cost','vertex_max_abs_error','normalized_curve_distance']].to_markdown(index=False)+'\n'
    audit=out/'raw_result_audit.json'
    if audit.exists():
        text+='\nKiểm tra độc lập mảng output simulator: '+audit.read_text()+'\n'
    if complete:
        text=text.replace('Chưa hoàn tất sweep.','Đã hoàn tất sweep 153 cấu hình.')
    (out/'COMPARISON_VI.md').write_text(text,encoding='utf8')
    print(summary.to_string(index=False))
    print(f'Vertex matches: {exact}/{len(visible)} visible points; total local={len(local)}')

if __name__=='__main__':
    RESULTS.mkdir(parents=True,exist_ok=True)
    lock=RESULTS/'comparison.lock'
    try: fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
    except FileExistsError:sys.exit(0)
    try:main()
    finally:
        os.close(fd)
        lock.unlink(missing_ok=True)
