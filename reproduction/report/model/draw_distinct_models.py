from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch
import numpy as np
O=Path(__file__).resolve().parent
C='#19344F'; B='#2466B0';G='#21846B'; A='#B87323'
plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'none'})
def init(n,title,q):
 f,a=plt.subplots(figsize=(12,7));f.patch.set_facecolor('white');a.set(xlim=(0,12),ylim=(0,7));a.axis('off');a.text(.4,6.55,f'HÌNH {n}  /  {title}',size=18,weight='bold',color=C);a.text(.4,6.05,q,size=11,color=C);return f,a
def box(a,x,y,w,h,t,sub='',color=B):
 a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.02,rounding_size=.12',fc='#F3F7FB',ec=color,lw=1.1));a.text(x+w/2,y+h-.3,t,ha='center',va='center',size=11,weight='bold',color=color)
 if sub:a.text(x+w/2,y+.4,sub,ha='center',va='center',size=10,color=C,linespacing=1.5)
def ar(a,p,q,c=B):a.add_patch(FancyArrowPatch(p,q,arrowstyle='-|>',mutation_scale=15,color=c,lw=1.5))
def note(a,s):a.text(.4,.35,s,size=9,color='#53677D')
def save(n,f):
 for e in ['png','svg','pdf']:f.savefig(O/f'figure{n}_reproduction_model.{e}',dpi=180,bbox_inches='tight',pad_inches=.15)
 plt.close(f)
# 8: two datasets and parameterized operating points.
f,a=init(8,'CHỌN ĐIỂM ĐÁNH ĐỔI','Câu hỏi: muốn giảm thêm chi phí cloud thì phải chấp nhận JCT tăng bao nhiêu?')
for y,t,sub in [(4.25,'HELIOS','λ = 36; 73 cấu hình'),(2.1,'PHILLY','λ = 32; 80 cấu hình')]:
 box(a,.5,y,2.4,1.3,t,sub);ar(a,(2.9,y+.65),(3.6,y+.65));box(a,3.6,y,3.2,1.3,'QUÉT WAITING FACTOR','Constant / Starburst / No-SJ / No-TE');ar(a,(6.8,y+.65),(7.6,y+.65));box(a,7.6,y,3.8,1.3,'CÁC ĐIỂM (JCT, COST)','So đường policy trong từng trace',color=G)
note(a,'Giữ: 300.000 job, seed 1337, CV=1, 64 node. Mỗi panel chuẩn hóa riêng; không gộp hai workload.');save(8,f)
# 9: fan-out policy comparison.
f,a=init(9,'TÁCH TÁC ĐỘNG CHÍNH SÁCH CHỜ','Câu hỏi: cách tính thời gian chờ nào tạo ra mức tiết kiệm tốt hơn khi tải tăng?')
box(a,.4,2.65,2.2,1.5,'CÙNG WORKLOAD','Helios synthetic\n26 mức arrival rate')
names=['No-Wait','Constant-Wait','Runtime-Wait','Resource-Wait','Star-Wait','Compute-Wait']
for i,t in enumerate(names):
 x=3.25+(i%3)*2.8;y=4.05-(i//3)*1.75;box(a,x,y,2.35,1.1,t,'Một policy tại mỗi mức tải');ar(a,(2.6,3.4),(x,y+.55))
a.text(3.3,1.45,'26 tải × 6 policy = 156 cấu hình',size=13,color=C,weight='bold');a.text(3.3,1,'So: tiết kiệm cloud và JCT tại cùng tải',size=12,color=G)
note(a,'Giữ: seed 1994, 300.000 job, 64 node. Hình 9 chỉ còn scalar, chưa audit lại JCT từ mảng job.');save(9,f)
# 10: separate experiments.
f,a=init(10,'HAI PHÉP SO SÁNH TRÊN ĐƯỜNG COST–JCT','Câu hỏi: policy chờ và việc cho xét job phía sau làm thay đổi trade-off như thế nào?')
box(a,.5,4.8,5.1,.65,'(a) POLICY CHỜ — HELIOS, 88 CẤU HÌNH');box(a,6.4,4.8,5.1,.65,'(b) OO — PHILLY, 74 CẤU HÌNH')
box(a,.7,2.9,2,1.1,'Cùng job','λ=36; seed 1337');box(a,3.3,2.9,2,1.1,'Đổi policy','Quét waiting factor');ar(a,(2.7,3.45),(3.3,3.45))
box(a,6.6,3.55,2,1,'No-OO','Giữ thứ tự xét');box(a,9.2,3.55,2,1,'OO','Xét job phía sau',color=G)
box(a,6.6,2.1,4.6,.85,'Giữ workload, thay trạng thái OO','Quét factor cho từng policy');ar(a,(7.6,2.95),(7.6,3.55));ar(a,(10.2,2.95),(10.2,3.55))
a.text(.8,1.1,'Panel a: so các đường policy',size=12,color=G);a.text(6.6,1.1,'Panel b: so OO / No-OO',size=12,color=G)
note(a,'Cả hai sweep: 300.000 job, CV=1, 64 node. Nét liền/đứt ở panel b đều là local.');save(10,f)
# 11: head-of-line example.
f,a=init(11,'OO CÓ GIẢM CHẶN ĐẦU HÀNG?','Câu hỏi: cho phép xét job phía sau ảnh hưởng chi phí và JCT ra sao trên trace Philly thực?')
box(a,.5,4.3,3.3,1,'TÌNH HUỐNG MINH HỌA','Job đầu chưa đủ tài nguyên')
for i,(t,w) in enumerate([('A: lớn',1.6),('B: nhỏ',1.6),('C: nhỏ',1.6)]):box(a,4.4+i*2.2,4.3,w,1,t)
box(a,1,2,4.4,1.4,'No-OO','Giữ thứ tự xét; job sau có thể phải chờ');box(a,6.5,2,4.4,1.4,'OO','Có thể xét job phía sau để cấp chỗ',color=G)
ar(a,(5.2,4.3),(3.2,3.4));ar(a,(8.5,4.3),(8.7,3.4))
a.text(1,1.2,'32 node-grid × 7 tổ hợp policy/OO = 224 cấu hình',size=13,color=C)
note(a,'Giữ trace Philly 83.154 job, seed 1994; so cost và JCT cùng số node. Ví dụ A/B/C không phải số đo.');save(11,f)
# 12: qualitative distribution schematic.
f,a=init(12,'ĐO PHẦN ĐUÔI CỦA THỜI GIAN JOB','Câu hỏi: giá trị trung bình có che khuất những job phải chờ hoặc hoàn tất rất muộn không?')
box(a,.5,3.9,2.6,1.4,'OUTPUT TỪNG JOB','arrival, start, runtime\nChọn mask warmup')
box(a,4,4.35,3,.9,'WAIT = start − arrival');box(a,4,2.85,3,.9,'JCT = wait + runtime');ar(a,(3.1,4.5),(4,4.8));ar(a,(3.1,4),(4,3.3))
box(a,8,3.5,3.5,1.5,'THỐNG KÊ PHÂN BỐ','Mean • P90 • P99\nTheo policy và tải',color=G);ar(a,(7,4.8),(8,4.45));ar(a,(7,3.3),(8,4))
a.text(.7,2.1,'96 cấu hình = 32 kích thước cluster × 3 policy',size=13,color=C);a.text(.7,1.5,'Đầu ra: waiting P90/P99 và JCT P90/P99; đọc cùng mean.',size=12,color=G)
note(a,'Trace Helios 170.384 job. Lưu ý: đường notebook ghi “50%” dùng mean, không phải median.');save(12,f)
# 13: budgets as controls.
f,a=init(13,'ĐIỀU KHIỂN NGÂN SÁCH CHỜ','Câu hỏi: tăng ngân sách chờ đưa mỗi policy tới vị trí nào trên đường cost–JCT?')
for x,t,sub in [(1,'NGÂN SÁCH THẤP','Ít thời gian đợi local'),(4.6,'TĂNG NGÂN SÁCH','Nhiều cơ hội chờ tài nguyên'),(8.2,'ĐO LẠI COST VÀ JCT','Kiểm tra mức đánh đổi')]:box(a,x,3.6,2.8,1.5,t,sub)
ar(a,(3.8,4.35),(4.6,4.35));ar(a,(7.4,4.35),(8.2,4.35))
box(a,1,1.6,4.6,1,'HELIOS — 56 CẤU HÌNH','λ=36, cost chuẩn hóa riêng');box(a,6.4,1.6,4.6,1,'PHILLY — 53 CẤU HÌNH','λ=32, cost chuẩn hóa riêng')
note(a,'300.000 job, seed 1337, 64 node. Marker P theo notebook; P không mặc nhiên bằng waiting factor.');save(13,f)
# 14: paired perturbation.
f,a=init(14,'THÊM ĐỘ TRỄ CHUYỂN DỮ LIỆU','Câu hỏi: nếu job cloud phải đợi dữ liệu từ cluster riêng thì Starburst bị ảnh hưởng thế nào?')
box(a,.5,3,2.8,1.5,'CÙNG TRACE PHILLY','Cùng node và policy\n83.154 job')
box(a,4.2,4.1,3.2,1.2,'No-DG','Không cộng trễ giả định');box(a,4.2,2,3.2,1.2,'DG','Job cloud cộng 0,25 giờ',color=A);ar(a,(3.3,4),(4.2,4.7));ar(a,(3.3,3.5),(4.2,2.6))
box(a,8.3,3,3.1,1.5,'SO SÁNH CẶP','Chênh cost và JCT\nTại cùng điều kiện',color=G);ar(a,(7.4,4.7),(8.3,4));ar(a,(7.4,2.6),(8.3,3.5))
a.text(.7,1.1,'32 node × 3 policy × 2 trạng thái DG = 192 cấu hình',size=13,color=C)
note(a,'15 phút là giả định độ trễ cố định, không phải đo mạng. Audit JCT phải tính đúng accounting DG.');save(14,f)
# 15: arrival patterns are schematic.
f,a=init(15,'GIỮ TỐC ĐỘ TRUNG BÌNH, TĂNG ĐỘ DỒN JOB','Câu hỏi: biến động khoảng cách giữa các job đến ảnh hưởng mức tiết kiệm và JCT thế nào?')
seqs=[[.3,1.1,1.9,2.7,3.5,4.3,5.1],[.2,.5,1.6,1.8,3.2,4.4,5.2],[.2,.3,.4,2.8,2.9,4.9,5.2],[.2,.23,.26,.29,4.9,4.95,5]]
for j,(cv,seq) in enumerate(zip([1,2,4,8],seqs)):
 y=4.9-j*.85;a.text(.6,y,f'CV={cv}',size=12,color=C);a.plot([1.8,7.4],[y-.1,y-.1],c='#CBD7E3');
 for v in seq:a.plot([1.8+v,1.8+v],[y-.1,y+.3],c=B,lw=2)
box(a,8.4,2.15,3.1,2.3,'ĐÁNH GIÁ THEO CV','26 rate × 4 CV × 2 policy\n208 cấu hình\nCost savings và JCT',color=G)
a.text(.6,1.15,'Các vạch chỉ minh họa kiểu đến, không phải mẫu trace hoặc dữ liệu đo.',size=11,color=A)
note(a,'Philly_gen 300.000 job, seed 1000. Baseline No-Wait ghép cùng CV và rate; không suy rộng mọi điểm.');save(15,f)
# 16: ordering vs placement.
f,a=init(16,'CHỌN JOB KHÁC VỚI CHỌN CHỖ CHẠY','Câu hỏi: thay thứ tự xét job hay thay cách đặt job lên node có cải thiện cost–JCT không?')
box(a,.5,4.6,5.2,.8,'(a) SCHEDULING: CHỌN JOB NÀO TRƯỚC?');box(a,6.3,4.6,5.2,.8,'(b) BIN-PACKING: ĐẶT JOB VÀO NODE NÀO?')
for j,t in enumerate(['FIFO: theo thứ tự đến','SJF: ưu tiên job ngắn','EDF: ưu tiên deadline sớm']):box(a,.8,3.45-j*.8,4.6,.6,t)
for j,t in enumerate(['First-fit: chỗ phù hợp đầu tiên','Best-fit: chọn theo tiêu chí best-fit']):box(a,6.6,3.35-j*1.1,4.6,.85,t)
a.text(.9,1.15,'3 thuật toán × 17 factor = 51',size=12,color=G);a.text(6.7,1.15,'2 thuật toán × 17 factor = 34',size=12,color=G)
note(a,'Cùng Philly_gen 300.000 job, seed 1337, λ=32, 64 node, loop=1. So cloud cost chuẩn hóa và JCT.');save(16,f)
