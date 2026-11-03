from pathlib import Path
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,Circle
plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none'})
out=Path(__file__).resolve().parent;data=json.loads((out/'figure_models_spec.json').read_text(encoding='utf8'))
for n,d in data.items():
 fig,ax=plt.subplots(figsize=(12,10));fig.patch.set_facecolor('white');ax.set(xlim=(0,12),ylim=(0,10));ax.axis('off');navy='#182D47';muted='#586B80';blue='#2466B0';green='#21846B';border='#DCE5EF'
 def txt(x,y,s,size=11,c=muted,weight='normal',ha='left'):ax.text(x,y,s,fontsize=size,color=c,weight=weight,ha=ha,va='center',linespacing=1.55)
 def card(x,y,num,title,lines,color=blue):
  ax.add_patch(FancyBboxPatch((x,y),3.3,1.9,boxstyle='round,pad=.02,rounding_size=.13',fc='#F3F7FC',ec=border,lw=1.2));ax.add_patch(Circle((x+.32,y+1.55),.16,fc=color,ec='none'));txt(x+.32,y+1.55,str(num),9,'white','bold','center');txt(x+.62,y+1.55,title,11.1,navy,'bold');txt(x+.23,y+.64,lines,10)
 def arrow(a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=16,lw=1.6,color=blue))
 txt(.4,9.5,f'HÌNH {n}  /  MÔ HÌNH TÁI LẬP THỰC NGHIỆM',19,navy,'bold');txt(.4,9.03,d[0],12);ax.plot([.4,11.6],[8.7,8.7],color=border,lw=1)
 card(.4,6.5,1,'DỮ LIỆU ĐẦU VÀO',d[1]);card(4.35,6.5,2,'CHUẨN BỊ WORKLOAD',d[2]);card(8.3,6.5,3,'THIẾT KẾ SWEEP',d[3]);arrow((3.7,7.45),(4.35,7.45));arrow((7.65,7.45),(8.3,7.45));arrow((11.4,6.5),(11.4,4.0))
 ax.add_patch(FancyBboxPatch((.4,4.77),7.25,1.15,boxstyle='round,pad=.02,rounding_size=.12',fc='#F8FAFC',ec=border,lw=1));txt(.63,5.62,'ĐIỀU KIỆN GIỮ NHẤT QUÁN',10,blue,'bold');txt(.63,5.15,d[4],9.6)
 txt(8.48,5.74,d[5],9.4,blue,'bold');txt(8.48,5.2,d[6],9.3)
 card(8.3,2.05,4,'CHẠY SIMULATOR GỐC','Chạy từng cấu hình\nLưu checkpoint và log\nGhi thời lượng từng lượt')
 card(4.35,2.05,5,'KIỂM TRA VÀ TÍNH SỐ',d[7]);card(.4,2.05,6,'DỰNG VÀ ĐỐI CHIẾU',d[8],green);arrow((8.3,3.03),(7.65,3.03));arrow((4.35,3.03),(3.7,3.03))
 ax.add_patch(FancyBboxPatch((.4,.65),11.2,.95,boxstyle='round,pad=.02,rounding_size=.12',fc='#EDF6F2',ec=border,lw=1));txt(.65,1.28,'ĐẦU RA CẦN ĐÁNH GIÁ',10,green,'bold');txt(.65,.92,d[9],10.5,navy);txt(.4,.27,d[10],8.8)
 fig.subplots_adjust(0,0,1,1)
 for ext in ['png','svg','pdf']:fig.savefig(out/f'figure{n}_reproduction_model.{ext}',dpi=180,bbox_inches='tight',pad_inches=.12)
 plt.close(fig)
