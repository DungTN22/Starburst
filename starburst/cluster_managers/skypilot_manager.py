import math
import multiprocessing as mp
import time as time
from typing import List, Optional
import uuid

import sky

from starburst.types.job import Job
from starburst.utils import LogManager


def launch_skypilot_job(job_name, job_command, job_resources, preempted=False):
    print(f"\n>>> [SkyPilot AWS] Bat dau gui yeu cau tao may ao EC2 t3.micro tren AWS Sydney cho {job_name}...")
    task = sky.Task(
        job_name,
        workdir=None,
        setup=None,
        run=job_command,
    )
    
    task.set_resources({
        sky.Resources(
            cloud=sky.AWS(), 
            instance_type='t3.small', # Dùng t3.small chuẩn Free Tier của AWS ap-southeast-2
            region='ap-southeast-2'
        )
    })
    
    job_id = str(uuid.uuid4())[:8]
    cluster_name = f'{job_name}-{job_id}'
    try:
        sky.launch(
            task=task,
            cluster_name=cluster_name,
            idle_minutes_to_autostop=1, # Tự tắt máy sau 1 phút rảnh
            down=True,                  # Tự huỷ máy ảo để ngừng tính tiền
            retry_until_up=True,
        )
        print(f"\n============================================================")
        print(f">>> [SkyPilot AWS] Da tao thanh cong va khoi chay may ao {cluster_name} tren AWS Sydney!")
        print(f"============================================================\n")
    except Exception as e:
        print(f"\n>>> [SkyPilot AWS Loi] Khong the launch job {job_name}: {e}\n")
        import traceback
        traceback.print_exc()


class SkyPilotManager(object):
    """
    A cluster manager acting over SkyPilot.

    Assumes Skypilot manages a cluster of infinite resources.
    """

    def __init__(self, cluster_name: str, log_file: Optional[str] = None):
        self.cluster_name = cluster_name
        self.log_file = log_file
        if self.log_file:
            self.logger = LogManager(cluster_name, self.log_file)
        else:
            self.logger = None
        self.real_aws_launched = 0
        self.max_real_aws_jobs = 2  # Gioi han 1-2 jobs tao EC2 that de an toan quota va tiet kiem chi phi

    def get_cluster_resources(self):
        """ Gets total cluster resources for each node."""
        cluster_resources = {}
        cluster_resources[self.cluster_name] = {
            'cpu': math.inf,
            'memory': math.inf,
            'gpu': math.inf
        }
        return cluster_resources

    def get_allocatable_resources(self):
        return self.get_cluster_resources()

    def can_fit(self, job: Job):
        return True

    def submit_job(self, job: Job):
        estimated_runtime = job.annotations.get('estimated_runtime', None)
        log_string = (f'Job: {job.name} | '
                      f'Arrival: {job.arrival} | '
                      f'Start:  {time.time()} | '
                      f'Runtime: {estimated_runtime} | ')
        for r_type, r_count in job.resources.items():
            log_string += f'{r_type}: {r_count} | '
        log_string += f'Preempted: {job.preempt}'

        print(
            f'\n************************************************************\n'
            f'>>> [CLOUD BURSTING] PUSHING JOB TO AWS SKYPILOT: {job.name}\n'
            f'>>> Chi tiet: {log_string}\n'
            f'************************************************************\n'
        )

        # Ghi vao file events/0.log (de dung cho plot_real.ipynb)
        if self.logger:
            self.logger.append(log_string)

        # Ghi dong thoi vao file cloud_spillover.log ngay tai thu muc hien tai de de theo doi
        try:
            with open("cloud_spillover.log", "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {log_string}\n")
        except Exception:
            pass

        if self.real_aws_launched < self.max_real_aws_jobs:
            self.real_aws_launched += 1
            print(f"\n>>> [SKYPILOT AWS] CHẤP NHẬN TẠO MÁY ẢO EC2 THẬT TRÊN AWS ({self.real_aws_launched}/{self.max_real_aws_jobs}) CHO: {job.name}\n")
            job_process = mp.Process(
                target=launch_skypilot_job,
                args=(
                    job.name,
                    job.run,
                    job.resources,
                ),
            )
            job_process.start()
        else:
            print(f"\n>>> [SKYPILOT AWS LOG] Đã đạt giới hạn ({self.max_real_aws_jobs} jobs) tạo EC2 thật. Job {job.name} được ghi log Cloud để vẽ biểu đồ, không tốn thêm tài nguyên AWS.\n")
