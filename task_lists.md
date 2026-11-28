# SkyBurst Task Lists

For adjustable number of epochs, the job will run `--num_train_epochs` epochs. The default is 1 epoch for all models.
The total execution time is roughly the running time multiplied by the number of epochs.

For adjustable number of GPUs, the job will use all available GPUs on the node. The batch size we are using is proportional to the number of GPUs.
For example, if the batch size is 32 for 1 GPU, then the batch size will be 64 for 2 GPUs, 128 for 4 GPUs, and 256 for 8 GPUs.
With more GPUs, the tasks might be faster if the communication overhead is not too high.

NOTE: GPT-2 model is way bigger than BERT model. So we downside some GPT-2 models to make them comparable to BERT models (to make sure the running time is not too long).

The following table is the list of GPU jobs.
If we consider choices of #GPUs (1,2,4,8), then the total amount of jobs is ~80. This can be easily extented by changing the number of epochs, or submitting the same job with a different name.

The running time is a rough estimation with maximum number of GPUs (usually 8) and 1 epoch. For most of the jobs, running time with 1 GPU does not differ too much from 8 GPUs, except large models like BERT small, GPT-2 mini, GPT-2 small, where 8 GPUs would be 2-3x faster than 1 GPU.

| Index | Command Line                                                    | Model                           |    Dataset |   n_epochs |     n_gpus | Type | Running Time |
|-------|-----------------------------------------------------------------|---------------------------------|------------|------------|------------|------|--------------|
|     1 | /tasks/pytorch-regression.py                                    | N/A                             |        N/A |          1 |          1 | test |         ~1m  |
|     2 | /tasks/pytorch-mnist.py                                         | LeNet modern variant            |      MNIST | adjustable |          1 | test |         ~5m  |
|     3 | /tasks/pytorch-cifar10-efficientnet_v2_m.py                     | EfficientNet V2                 |    CIFAR10 | adjustable | adjustable |   CV |       5-10m  |
|     4 | /tasks/pytorch-cifar10-mobilenet_v3_small.py                    | MobileNet v3                    |    CIFAR10 | adjustable | adjustable |   CV |       5-10m  |
|     5 | /tasks/pytorch-cifar10-resnet50.py                              | ResNet-50                       |    CIFAR10 | adjustable | adjustable |   CV |       5-10m  |
|     6 | /tasks/tasks/pytorch-cifar10-resnet101.py                       | ResNet-101                      |    CIFAR10 | adjustable | adjustable |   CV |       5-10m  |
|     7 | /tasks/tasks/pytorch-cifar10-resnext50_32x4d.py                 | ResNext-50 (32x4d)              |    CIFAR10 | adjustable | adjustable |   CV |       5-10m  |
|     8 | /tasks/tasks/pytorch-cifar10-vgg11.py                           | VGG-11                          |    CIFAR10 | adjustable | adjustable |   CV |       5-10m  |
|     9 | /tasks/huggingface-bert-wikitext.py --dataset wikitext-2 --per_device_train_batch_size 32 --hidden_size 128 --num_hidden_layers 2  --num_attention_heads 4 | BERT (tiny)                           |  WikiText-2 | adjustable | adjustable |  NLP |       3-5m  |
|    10 | /tasks/huggingface-bert-wikitext.py --dataset wikitext-2 --per_device_train_batch_size 16 --hidden_size 256 --num_hidden_layers 4  --num_attention_heads 4 | BERT (mini)                           |  WikiText-2 | adjustable | adjustable |  NLP |      5-10m  |
|    11 | /tasks/huggingface-bert-wikitext.py --dataset wikitext-2 --per_device_train_batch_size 8 --hidden_size 512 --num_hidden_layers 4  --num_attention_heads 8 | BERT (small)                          |  WikiText-2 | adjustable | adjustable |  NLP |      5-10m  |
|    12 | /tasks/huggingface-bert-wikitext.py --dataset wikitext-103 --per_device_train_batch_size 32 --hidden_size 128 --num_hidden_layers 2  --num_attention_heads 4 | BERT (tiny)                           |  WikiText-103 | adjustable | adjustable |  NLP |     1h  |
|    13 | /tasks/huggingface-bert-wikitext.py --dataset wikitext-103 --per_device_train_batch_size 16 --hidden_size 256 --num_hidden_layers 4  --num_attention_heads 4 | BERT (mini)                           |  WikiText-103 | adjustable | adjustable |  NLP |     2h  |
|    14 | /tasks/huggingface-bert-wikitext.py --dataset wikitext-103 --per_device_train_batch_size 8 --hidden_size 512 --num_hidden_layers 4  --num_attention_heads 8 | BERT (small)                          |  WikiText-103 | adjustable | adjustable |  NLP |      4h  |
|    15 | /tasks/huggingface-gpt-wikitext.py --dataset wikitext-2 --per_device_train_batch_size 16 --n_embd 256 --n_layer 4 --n_head 4  | GPT-2 (tiny variant similar to BERT mini)  |  WikiText-2 | adjustable | adjustable |  NLP |       5m  |
|    16 | /tasks/huggingface-gpt-wikitext.py --dataset wikitext-2 --per_device_train_batch_size 8 --n_embd 512 --n_layer 8 --n_head 8 | GPT-2 (mini variant similar to BERT medium)  |  WikiText-2 | adjustable | adjustable |  NLP |       10m  |
|    17 | /tasks/huggingface-gpt-wikitext.py --dataset wikitext-2 --per_device_train_batch_size 4 --n_embd 768 --n_layer 12 --n_head 12 | GPT-2 (small)                          |  WikiText-2 | adjustable | adjustable |  NLP |      15m  |
|    18 | /tasks/huggingface-gpt-wikitext.py --dataset wikitext-103 --per_device_train_batch_size 16 --n_embd 256 --n_layer 4 --n_head 4  | GPT-2 (tiny variant similar to BERT mini)  |  WikiText-103 | adjustable | adjustable |  NLP |       2h  |
|    19 | /tasks/huggingface-gpt-wikitext.py --dataset wikitext-103 --per_device_train_batch_size 8 --n_embd 512 --n_layer 8 --n_head 8 | GPT-2 (mini variant similar to BERT medium)  |  WikiText-103 | adjustable | adjustable |  NLP |       4h  |
|    20 | /tasks/huggingface-gpt-wikitext.py --dataset wikitext-103 --per_device_train_batch_size 4 --n_embd 768 --n_layer 12 --n_head 12 | GPT-2 (small)                          |  WikiText-103 | adjustable | adjustable |  NLP |      7h  |
|    21 | /tasks/huggingface-gpt-wmt16.py --language_pair fi-en --per_device_train_batch_size 16 --n_embd 256 --n_layer 4 --n_head 4  | GPT-2 (tiny variant similar to BERT mini)  |  WMT-16 (fi-en pair) | adjustable | adjustable |  NLP |       2h  |
|    22 | /tasks/huggingface-gpt-wmt16.py --language_pair fi-en --per_device_train_batch_size 8 --n_embd 512 --n_layer 8 --n_head 8 | GPT-2 (mini variant similar to BERT medium)  |  WMT-16 (fi-en pair) | adjustable | adjustable |  NLP |       3h  |
|    23 | /tasks/huggingface-gpt-wmt16.py --language_pair fi-en --per_device_train_batch_size 4 --n_embd 768 --n_layer 12 --n_head 12 | GPT-2 (small)                          |  WMT-16 (fi-en pair) | adjustable | adjustable |  NLP |      6h  |

Suggested configurations for large jobs: 4-8 GPUs for Job 21-23, 2-4 GPUs for Job 12-4 and 18-20. This considers the trade-off between individual job running time (if it is too long, then total job running time is too long) and total job running time (if it take too many GPUs, then no GPUs for other jobs, which also makes total running time too long). Any number of GPUs for other jobs does not matter so much.









source venv/bin/activate

PHẦN 1: Xem / Lấy AKI (Access Key ID) và SAK (Secret Access Key) ở đâu?
1. Nguyên tắc bảo mật của AWS:
Access Key ID (AKI): Luôn hiển thị công khai trên Console (bắt đầu bằng AKIA...).
Secret Access Key (SAK): AWS CHỈ CHO PHÉP XEM VÀ TẢI VỀ 1 LẦN DUY NHẤT ngay tại thời điểm bạn nhấn "Create access key". Sau khi đóng cửa sổ đó lại, AWS sẽ mã hóa và vĩnh viễn không cho xem lại vì lý do an toàn.
2. Nếu trước đây bạn đã tạo rồi thì tìm lại ở đâu?

Hãy kiểm tra theo thứ tự ưu tiên sau:

Tìm file tải về trên máy tính: Mở thư mục Downloads trên Windows, tìm file có tên dạng credentials.csv hoặc accessKeys.csv. Trong file này có đủ 2 cột Access key ID và Secret access key.
Nếu trên máy tính từng gõ aws configure trước đây:
Mở file cấu hình đã lưu trên Windows tại: C:\Users\<Tên_User>\.aws\credentials
Mở bằng Notepad, bạn sẽ thấy cả AKI và SAK được lưu dạng văn bản.
3. Nếu không tìm thấy file cũ thì làm sao?

👉 Cách nhanh nhất (chỉ mất 30 giây): Tạo một cặp Key mới!

Đăng nhập vào AWS Console
.
Gõ tìm IAM trên thanh tìm kiếm 
→
→ Chọn Users 
→
→ Bấm vào tên User của bạn.
Chuyển sang tab Security credentials.
Kéo xuống mục Access keys 
→
→ Bấm Create access key.
Chọn mục đích là Command Line Interface (CLI) 
→
→ Tích vào ô xác nhận 
→
→ Nhấn Next 
→
→ Nhấn Create access key.
⚠️ QUAN TRỌNG: Màn hình sẽ hiện ra cả 2 chuỗi:
Access key: AKIAIOSFODNN7EXAMPLE (Copy lại)
Secret access key: wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY (Bấm nút Show để copy, hoặc bấm Download .csv file lưu về máy).
Nhấn Done. (Nếu key cũ không dùng nữa, bạn có thể bấm Actions 
→
→ Deactivate hoặc Delete key cũ đi).
PHẦN 2: STEP-BY-STEP CHẠY TRÊN WSL2 (DÙNG VENV)

Toàn bộ các bước dưới đây được thực hiện trong cửa sổ Terminal của Ubuntu (WSL2):

BƯỚC 1: Chuẩn bị mã nguồn & Thiết lập Python Virtual Environment (venv)

Đồng bộ mã nguồn từ ổ D vào thư mục gốc của WSL2:

bash
# Đi về thư mục home của Linux
cd ~
# Copy toàn bộ project từ ổ D (bỏ qua venv cũ của Windows nếu có)
rsync -av --exclude 'venv' --exclude '.git/modules' /mnt/d/Project/Starbust/starburst/ ~/starburst/
cd ~/starburst

Cài đặt các gói hệ thống cần thiết cho Ubuntu:

bash
sudo apt-get update
sudo apt-get install -y python3-pip python3-venv rsync git curl

Tạo và kích hoạt môi trường ảo (venv):

bash
# Tạo virtual environment tên là 'venv'
python3 -m venv venv
# Kích hoạt venv (mỗi lần mở terminal mới đều cần chạy dòng này)
source venv/bin/activate

(Khi thấy đầu dòng lệnh xuất hiện chữ (venv) tức là bạn đã vào môi trường ảo thành công).

Cài đặt thư viện của dự án vào venv:

bash
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
BƯỚC 2: Cài đặt SkyPilot & Đăng nhập AWS trong venv

Cài đặt AWS CLI và SkyPilot:

bash
pip install awscli "skypilot[aws]"

Cấu hình thông tin AWS (Dùng AKI và SAK vừa lấy ở Phần 1):

bash
aws configure

Nhập các thông tin khi được hỏi:

AWS Access Key ID [None]: (Dán AKI của bạn)
AWS Secret Access Key [None]: (Dán SAK của bạn)
Default region name [None]: us-east-1 (hoặc ap-southeast-1 Singapore)
Default output format [None]: json

Kiểm tra kết nối SkyPilot với AWS:

bash
sky check

👉 Khi thấy dòng AWS: enabled (màu xanh lá) xuất hiện là SkyPilot đã kết nối thành công và sẵn sàng tạo máy ảo trên AWS!

BƯỚC 3: Sửa Code hỗ trợ AWS và dùng máy ảo CPU giá rẻ

Mở file starburst/cluster_managers/skypilot_manager.py (bạn có thể gõ nano starburst/cluster_managers/skypilot_manager.py hoặc mở bằng VS Code thông qua lệnh code .):

Tìm hàm launch_skypilot_job (khoảng dòng 12) và sửa lại như sau:

python
def launch_skypilot_job(job_name, job_command, job_resources, preempted=False):
    task = sky.Task(
        job_name,
        workdir=None,
        setup=None,
        run=job_command,
    )
    num_cpus = job_resources.get('cpu', 1)
    num_cpus = f'{num_cpus}+'
    
    # [CẤU HÌNH CHO AWS]: Dùng CPU để test siêu rẻ (~$0.04/giờ), không lo hạn mức GPU
    task.set_resources({
        sky.Resources(
            cloud=sky.AWS(), 
            cpus=num_cpus, 
            region='us-east-1' # Trùng với region trong aws configure
        )
    })
    
    job_id = str(uuid.uuid4())[:8]
    sky.launch(
        cluster_name=f'{job_name}-{job_id}',
        task=task,
        idle_minutes_to_autostop=1, # Tự tắt máy sau 1 phút rảnh
        down=True,                  # Tự huỷ máy ảo để ngừng tính tiền
        detach_setup=True,
        detach_run=True,
        stream_logs=False,
    )
BƯỚC 4: Chạy NHÓM 1 (Bộ mô phỏng skyburst 
→
→ Vẽ Fig 7)

Phần này chạy thuần toán học trên CPU, không tốn tiền Cloud:

Chạy script mô phỏng rút gọn (chọn 4 cluster sizes, 2000 jobs):

bash
# Đảm bảo venv đang bật: source ~/starburst/venv/bin/activate
mkdir -p ~/logs
python run_simulator_sweep.py \
  --dataset philly \
  --cluster_size 16 32 48 64 \
  --total_jobs 2000 \
  --sched_alg fifo \
  --waiting_policy zero-1 constant-1 linear_cost-0.076 \
  --seed 1994 \
  --log ~/logs/my_scaled_philly.log

(Lệnh này chỉ mất khoảng 3 - 5 phút để hoàn thành).

Vẽ biểu đồ Nhóm 1:

Mở Jupyter Notebook trong venv:
bash
pip install jupyter
jupyter notebook --no-browser
Mở file skyburst/notebooks/fig7_simulator_end2end.ipynb.
Đổi dòng nạp log thành:
python
log_path = Path('~/logs/my_scaled_philly.log').expanduser()
Chạy toàn bộ cell 
→
→ Xuất ra biểu đồ Cost Savings vs System Load đúng xu hướng bài báo!
BƯỚC 5: Chạy NHÓM 2 (Hệ thống thật: Kind K8s + Đẩy Job lên AWS EC2 
→
→ Vẽ Gantt Chart)

Cài đặt Kind & Kubectl trong WSL2 (nếu chưa có):

bash
# Cài kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
# Cài Kind
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.20.0/kind-linux-amd64
chmod +x ./kind
sudo mv ./kind /usr/local/bin/kind

(Đảm bảo Docker Desktop trên Windows đang bật và đã tích chọn: Settings 
→
→ Resources 
→
→ WSL Integration 
→
→ Bật cho Ubuntu).

Khởi tạo cụm Kind 2 nodes On-premise:

bash
kind create cluster --name kind --config chakra/tests/kind-cluster.yaml
kubectl config rename-context kind-kind local

Cấu hình kịch bản thu nhỏ (starburst/sweep_examples/artifact_eval/starburst.yaml): Kiểm tra file cấu hình đảm bảo các thông số sau:

yaml
workload_type: artifact_eval
submit_time: 120       # Sinh job trong 2 phút
random_seed: 13
arrival_dist: uniform
arrival_param: 10      # Cứ 10 giây sinh 1 job
min_arrival_time: 3
mean_duration: 30      # Job chạy 30 giây
min_duration: 15
max_duration: 60
gpu_dist: [0.7, 0.3, 0, 0]
gpu_sizes: [1, 2, 4, 8]
image: gcr.io/sky-burst/skyburst:latest
waiting_policy: [compute]
waiting_budget: 0.25
queue_policy: fifo
loop: True
min_waiting_time: 5    # Chờ quá 5s ở local là kích hoạt burst lên AWS
clusters:
  onprem:
    cluster_type: k8
    cluster_name: local
  cloud:
    cluster_type: skypilot # <-- Kích hoạt đẩy lên AWS EC2 thật!
    cluster_name: cloud

Chạy hệ thống thật:

bash
# Cấp quyền thực thi và chạy
chmod +x real_scripts/*.sh
./real_scripts/starburst.sh

Hiện tượng thực tế bạn sẽ thấy:

Các job đầu tiên nhảy vào cụm Kind cục bộ chạy.
Khi cụm Kind đầy chỗ 
→
→ Job tiếp theo phải xếp hàng chờ quá 5 giây.
Ngay lập tức, Starburst kích hoạt SkyPilot.
Bạn mở AWS EC2 Console (trên trình duyệt) sẽ thấy: 1 máy ảo EC2 mới toanh xuất hiện với trạng thái Initializing, nhận job chạy, sau khi hoàn thành máy ảo sẽ tự động đổi sang Shutting-down và tự hủy!

Xử lý log và vẽ biểu đồ Gantt:

bash
cd ~/starburst/starburst/sweep
python process_logs.py --log_path ../sweep_logs/<MÃ_RUN_ID_VỪA_CHẠY>
Mở Jupyter Notebook: starburst/plots/plot_real.ipynb.
Nhập mã <MÃ_RUN_ID_VỪA_CHẠY> vào SWEEP_LOG_IDS.
Bấm chạy 
→
→ Bạn sẽ có biểu đồ Gantt Chart 2 tầng: Tầng dưới là các job chạy trên Kind local, và tầng trên là các job chạy trên máy ảo AWS EC2!














Cách xử lý triệt để ImagePullBackOf(Chỉ 2 lệnh build và nạp image vào Kind):

Bạn chạy 2 lệnh sau trên terminal Ubuntu:

Bước 1: Build image chakra:latest từ Dockerfile:
bash
docker build -t chakra:latest -f chakra/Dockerfile chakra/

(Lệnh này chỉ mất khoảng 30 giây đến 1 phút để đóng gói bộ lập lịch Chakra)

Bước 2: Nạp image chakra:latest vừa build vào cụm Kind:
bash
kind load docker-image chakra:latest --name kind






note: # 1. Xem trạng thái của tất cả các Pod (kể cả chakra-scheduler)
kubectl get pods -A






Khi terminal chạy xong, bạn kiểm tra kết quả bằng cách nào?
1. Xem các Job đã chạy ở Local:
bash
kubectl get jobs

(Bạn sẽ thấy các Job chạy trên cụm Kind đạt trạng thái Complete 1/1).

2. Xem các Job đã tràn lên Cloud:

Tìm thư mục kết quả mới nhất vừa sinh ra trong starburst/sweep_logs/:

bash
ls -lt starburst/sweep_logs/

Xem nội dung file log Cloud (ví dụ thư mục 1793522198):

bash
cat starburst/sweep_logs/1793522198/events/0.log

(Bạn sẽ thấy Job 11 và các Job bị timeout xuất hiện trong file này với đầy đủ thời gian đến, thời gian bắt đầu và runtime!)

3. BƯỚC CUỐI CÙNG: Xử lý dữ liệu và Vẽ biểu đồ Gantt Chart

Chạy script tổng hợp dữ liệu:

bash
cd ~/Starbust/starburst/starburst/sweep
python process_logs.py --log_path ../sweep_logs/1793522198

Vẽ biểu đồ Gantt:

Mở file starburst/plots/plot_real.ipynb trên VS Code.
Tìm cell cấu hình SWEEP_LOG_IDS (khoảng ô thứ 2):
python
SWEEP_LOG_IDS = {
    'starburst': '1793522198',  # Điền đúng mã số thư mục vừa chạy của bạn
}
Chọn Kernel venv và bấm Run All 
→
→ Bạn sẽ có ngay biểu đồ thanh tiến độ Gantt Chart 2 tầng tuyệt đẹp: hiển thị rõ ràng những job nào chạy ở On-premise Kind và những job nào đã tràn lên Cloud do chính máy tính của bạn vừa tính toán và điều phối!