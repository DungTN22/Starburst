"""Conceptual Starburst model for the reproduction report; not measured output."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle
plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none'})
out=Path(__file__).resolve().parent
fig,ax=plt.subplots(figsize=(12,8));fig.patch.set_facecolor('#ffffff');ax.set(xlim=(0,12),ylim=(0,8));ax.axis('off')
navy='#182D47';slate='#586B80';blue='#2466B0';green='#21846B';amber='#B87323';rule='#DEE6EF'
def text(x,y,s,size=11,color=slate,weight='normal',ha='left'):
 ax.text(x,y,s,fontsize=size,color=color,weight=weight,ha=ha,va='center',linespacing=1.55)
def card(x,y,w,h,num,title,body,color,fill):
 ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.025,rounding_size=.16',fc=fill,ec=rule,lw=1.2))
 ax.add_patch(Circle((x+.36,y+h-.4),.17,fc=color,ec='none'));text(x+.36,y+h-.4,num,9,'white','bold','center')
 text(x+.68,y+h-.4,title,12,navy,'bold');text(x+.25,y+.55,body,10.5)
def arrow(points,color=slate):
 for a,b in zip(points[:-2],points[1:-1]):ax.plot([a[0],b[0]],[a[1],b[1]],color=color,lw=1.6)
 ax.add_patch(FancyArrowPatch(points[-2],points[-1],arrowstyle='-|>',mutation_scale=16,color=color,lw=1.6))
text(.5,7.5,'STARBURST  /  MÔ HÌNH HỆ THỐNG',20,navy,'bold')
text(.5,7.02,'Cluster riêng + cloud • Lập lịch job tính toán theo lô',12)
ax.plot([.5,11.5],[6.68,6.68],color=rule,lw=1)
card(.5,3.7,2.65,1.7,'1','JOB ĐẾN','Yêu cầu tài nguyên\nGPU, CPU và runtime',blue,'#F1F6FC')
card(3.75,3.3,3.6,2.5,'2','BỘ LẬP LỊCH','Tính ngân sách chờ theo policy\nQuản lý hàng đợi\nThử cấp tài nguyên local',blue,'#F1F6FC')
card(8.6,4.95,2.9,1.45,'3','CLUSTER RIÊNG','Tài nguyên hữu hạn\nThực thi job local',green,'#EEF7F3')
card(8.6,2.65,2.9,1.45,'4','CLOUD','Thực thi job chuyển lên\nPhát sinh chi phí thuê',amber,'#FFF6EB')
arrow([(3.15,4.55),(3.75,4.55)],blue)
arrow([(7.35,5.1),(7.95,5.1),(7.95,5.67),(8.6,5.67)],green)
text(7.85,6.06,'Có chỗ',10,green,ha='center')
arrow([(7.35,3.95),(7.95,3.95),(7.95,3.36),(8.6,3.36)],amber)
text(7.85,2.98,'Hết hạn chờ',10,amber,ha='center')
ax.add_patch(FancyBboxPatch((3.75,2.22),3.6,.65,boxstyle='round,pad=.02,rounding_size=.12',fc='white',ec=rule,lw=1))
text(5.55,2.55,'Chưa có chỗ + còn hạn → tiếp tục chờ',9.8,slate,ha='center')
ax.plot([5.55,5.55],[2.88,3.28],color=rule,lw=1.4)
ax.add_patch(FancyBboxPatch((.5,.72),11,.98,boxstyle='round,pad=.02,rounding_size=.13',fc='#F6F8FB',ec=rule,lw=1))
text(.8,1.35,'MỤC TIÊU ĐÁNH GIÁ',10,blue,'bold')
text(.8,.98,'Chi phí cloud thấp hơn   •   JCT tăng có kiểm soát   •   Tận dụng cluster riêng',11,navy)
text(.5,.3,'Sơ đồ khái niệm. JCT = thời gian chờ + thực thi; OO/backfill và xử lý job phụ thuộc cấu hình.',9)
fig.subplots_adjust(0,0,1,1)
for ext in ['png','svg','pdf']:fig.savefig(out/f'starburst_system_model.{ext}',dpi=220,bbox_inches='tight',pad_inches=.12)
