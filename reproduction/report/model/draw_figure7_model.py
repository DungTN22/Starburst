"""Figure 7 reproduction pipeline, drawn from local adapters and author settings."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,Circle
plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none'})
out=Path(__file__).resolve().parent
fig,ax=plt.subplots(figsize=(12,10));fig.patch.set_facecolor('white');ax.set(xlim=(0,12),ylim=(0,10));ax.axis('off')
navy='#182D47';muted='#586B80';blue='#2466B0';green='#21846B';border='#DCE5EF'
def txt(x,y,s,size=11,c=muted,weight='normal',ha='left'):ax.text(x,y,s,fontsize=size,color=c,weight=weight,ha=ha,va='center',linespacing=1.55)
def card(x,y,w,h,n,title,lines,color=blue):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.02,rounding_size=.13',fc='#F3F7FC',ec=border,lw=1.2));ax.add_patch(Circle((x+.32,y+h-.35),.16,fc=color,ec='none'));txt(x+.32,y+h-.35,str(n),9,'white','bold','center');txt(x+.62,y+h-.35,title,11.5,navy,'bold');txt(x+.23,y+.64,lines,10.2)
def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=16,lw=1.6,color=blue))
txt(.4,9.5,'HÌNH 7  /  MÔ HÌNH TÁI LẬP THỰC NGHIỆM',19,navy,'bold')
txt(.4,9.03,'Từ trace gốc đến số liệu kiểm tra được và bốn biểu đồ đánh giá',11.5)
ax.plot([.4,11.6],[8.7,8.7],color=border,lw=1)
card(.4,6.55,3.3,1.8,1,'DỮ LIỆU ĐẦU VÀO','Philly: cluster_job_log\nHelios Venus: cluster_log.csv\nGhi SHA-256 của trace và mã')
card(4.35,6.55,3.3,1.8,2,'CHUẨN BỊ JOB','Lọc job theo loader tác giả\nSắp theo thời điểm đến\nĐổi về Job: arrival, runtime, GPU')
card(8.3,6.55,3.3,1.8,3,'THIẾT KẾ SWEEP','32 kích thước cluster × 5 policy\n160 cấu hình / trace\nCấu hình từ fig7.sh + filter')
arrow((3.7,7.45),(4.35,7.45));arrow((7.65,7.45),(8.3,7.45))
# Fixed settings and policy key stay next to the sweep, outside measured outputs.
ax.add_patch(FancyBboxPatch((.4,4.77),7.25,1.15,boxstyle='round,pad=.02,rounding_size=.12',fc='#F8FAFC',ec=border,lw=1))
txt(.63,5.62,'ĐIỀU KIỆN GIỮ NHẤT QUÁN',10,blue,'bold')
txt(.63,5.15,'Seed 1994 • Warmup 5.000 mỗi đầu • 8 GPU và 48 CPU/node\nGiữ grid gốc (không có node 128); tham số policy khác theo trace',9.8)
arrow((11.4,6.55),(11.4,4.0))
card(8.3,2.05,3.3,1.95,4,'CHẠY SIMULATOR GỐC','Chạy từng cấu hình\nQueue → local hoặc cloud\nLưu checkpoint, log và runtime')
card(4.35,2.05,3.3,1.95,5,'KIỂM TRA VÀ TÍNH SỐ','Đủ cấu hình; hash và spec khớp\nTính lại JCT từ từng job\nGhép No-Wait cùng số node')
card(.4,2.05,3.3,1.95,6,'DỰNG VÀ ĐỐI CHIẾU','4 biểu đồ / trace\nTheo công thức notebook\nĐối chiếu đúng Hình 7 trong PDF',green)
arrow((8.3,3.03),(7.65,3.03));arrow((4.35,3.03),(3.7,3.03))
# Policy list aligned beneath stage 3.
txt(8.48,5.74,'5 POLICY SAU FILTER',9.6,blue,'bold')
txt(8.48,5.2,'No-Wait • Constant-Wait\nConstant-Wait + No-SJ\nStarburst • Starburst (No-TE)',9.6)
ax.add_patch(FancyBboxPatch((.4,.65),11.2,.95,boxstyle='round,pad=.02,rounding_size=.12',fc='#EDF6F2',ec=border,lw=1))
txt(.65,1.28,'ĐẦU RA HÌNH 7',10,green,'bold');txt(.65,.92,'Tiết kiệm USD*   |   Tiết kiệm %   |   JCT trung bình   |   Mức sử dụng GPU',11,navy)
txt(.4,.27,'* Theo hệ số và chuẩn hóa của notebook. Dữ liệu vẽ là output local; PDF bài báo chỉ dùng đối chiếu.',9)
fig.subplots_adjust(0,0,1,1)
for ext in ['png','svg','pdf']:fig.savefig(out/f'figure7_reproduction_model.{ext}',dpi=210,bbox_inches='tight',pad_inches=.12)

