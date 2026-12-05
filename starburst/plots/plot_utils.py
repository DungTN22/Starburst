import re
import os 
from collections import OrderedDict
import pandas as pd
import yaml
import heapq
import numpy as np
from tabulate import tabulate

def read_yaml(log_path):
	with open(log_path, "r") as f:
		loaded_data = yaml.safe_load(f)
	return loaded_data

def retrieve_events_df(event_number, log_path: str = '../sweep_logs'):
	'''
	Offload all data cleaning to pandas, and none through python
	'''
	cluster_data_path = f"{log_path}/" + str(event_number) + '/events/'
	job_data_path = f"{log_path}/" + str(event_number) + '/jobs/'
	sweep_data_path = f"{log_path}/" + str(event_number) + "/sweep.yaml"
	
	files = os.listdir(job_data_path)
	for i in range(len(files)):
		file = str(i) + ".yaml"
		cluster_log_path = cluster_data_path + file
		job_log_path = job_data_path + file
		try: 
			cluster_event_data = read_yaml(log_path=cluster_log_path)
			submission_data = read_yaml(log_path=job_log_path)
			with open(sweep_data_path, "r") as f:
				sweep_data = yaml.safe_load(f)
		except Exception as e:
			print(e)
			continue 

	cluster_event_data_df = pd.DataFrame.from_dict(cluster_event_data)
	submission_data_df = pd.DataFrame.from_dict(submission_data)
	sweep_data_df = pd.DataFrame.from_dict(sweep_data)
	return cluster_event_data_df, submission_data_df, sweep_data_df


def gather_job_statistics(cluster_event_df=None, submission_df=None, sweep_df=None, cloud_log_list=None, run_id = 0, sweep_name = None):
    '''
    Parse all the logs and return a dictionary of jobs.
    '''
    columns = ['idx', 'runtime', 'arrival', 'num_gpus', 'allocated_gpus', 'start', 'num_cpus', 'wait_times', 'state']

    jobs = {}
    for col in columns: 
        jobs[col] = []

    all_nodes = {}
    intervals = {}

    # Process Cloud jobs on Logs
    if cloud_log_list:
        for job in cloud_log_list:
            match = re.search(r"Job: (\S+) \| Arrival: ([\d.]+) \| Start: +([\d.]+) \| Runtime: (\d+) \| cpu: (\d+) \| gpu: (\d+) \| Preempted: (\S+)", job)
            if match:
                match = match.groups()
                job_name = str(match[0])
                arrival = float(match[1])
                try:
                    job_id = int(job_name.split('-')[1])
                except (ValueError, IndexError):
                    continue
                if job_id not in submission_df:
                    continue
                job_dict = submission_df[job_id]
                arrival = job_dict.get('scheduler_submit_time', arrival)
                submit = float(match[2])
                if submit < arrival:
                    submit = arrival
                duration = float(match[3])
                preempted = match[6]
                if preempted == "True":
                    continue
                end = submit + 2 + duration             
                times = {"arrival": arrival, "submit": submit, "pod_start": submit + 2, "job_end": end, 'state': 'TIMEOUT-CLOUD', "job_name": job_name}
                intervals[job_id] = times   

    print(f'# Cloud Jobs {len(intervals)}')
    # Process Events DF    
    cluster = cluster_event_df["onprem"]
       
    pod_start_times = {'-'.join(k.split('-')[:3]): v for k,v in cluster.get('pod_started', {}).items()}
    job_start_times = cluster.get('job_successfulcreate', {})
    all_job_names = list(job_start_times.keys())
    job_end_times = cluster.get('job_completed', {})
    pod_nodes = {'-'.join(k.split('-')[:3]): v for k,v in cluster.get('pod_node', {}).items()}
    nodes_instances = cluster.get('node_instances', {})
    temp = 0
    for node in nodes_instances:
        if node not in all_nodes:
            all_nodes[node] = temp
            temp += 1

    for pod, node in pod_nodes.items():
        if node and node not in all_nodes:
            all_nodes[node] = temp
            temp += 1

    # Duyet qua cac job theo submission_df de dam bao lay dung job thuoc sweep nay
    for job_id_raw in submission_df:
        if job_id_raw == 'hyperparameters':
            continue
        try:
            job_id = int(job_id_raw)
        except (ValueError, TypeError):
            continue
        if job_id in intervals:
            continue

        # Tim ten job chinh xac thuoc sweep hien tai
        expected_job_name = f"job-{job_id}-{sweep_name}" if sweep_name else None
        matched_job = None
        if expected_job_name and expected_job_name in job_start_times:
            matched_job = expected_job_name
        else:
            for jn in all_job_names:
                if jn.startswith(f"job-{job_id}-") and (not sweep_name or sweep_name in jn):
                    matched_job = jn
                    break

        job = matched_job if matched_job else f"job-{job_id}"
        job_arrival = submission_df[job_id].get('scheduler_submit_time', 0)
        job_submit = job_start_times.get(job, job_arrival)
        
        # Guard against stale K8s events from hours ago
        if job_arrival > 0 and (job_submit < job_arrival or job_submit == 0):
            job_submit = job_arrival
        elif job_submit > 0 and job_arrival == 0:
            job_arrival = job_submit

        job_start = pod_start_times.get(job, job_submit)
        if job_start < job_submit:
            job_start = job_submit

        job_duration = submission_df[job_id].get('job_duration', 40)
        if job in job_end_times and job_end_times[job] > job_start:
            job_end = job_end_times[job]
        else:
            job_end = job_start + job_duration

        times = {"arrival": job_arrival, \
                "submit": job_submit, \
                "pod_start": job_start, \
                "job_end": job_end, \
                "state": "LOCAL", \
                "job_name": job,
            }
        intervals[job_id] = times

    print(f'# Total Jobs {len(intervals)}')

    if not intervals:
        hyperparameters = submission_df.get(run_id, {})
        jobs['stats'] = hyperparameters
        return jobs

    min_arrival_time = min(v['arrival'] for v in intervals.values())
    # sort intervals by the key
    intervals = OrderedDict(sorted(intervals.items(), key=lambda x: int(x[0])))
    for i, (key, value) in enumerate(intervals.items()):
        job_id = int(key)
        job_name = value['job_name']
        jobs['idx'].append(int(job_id))
        jobs['runtime'].append(max(0.0, (value['job_end'] - value['pod_start']) / 3600.0))
        
        jobs['start'].append(max(0.0, (value['submit'] - min_arrival_time) / 3600.0))
        jobs['arrival'].append(max(0.0, (value['arrival'] - min_arrival_time) / 3600.0))
        job_dict = submission_df[job_id]
        if job_dict.get('workload_type') == 'artifact_eval':
            gpu = int(job_dict['resources']['cpu'] // 3)
            if gpu <= 0:
                gpu = 1
        else:
            gpu = job_dict['resources']['gpu']
        jobs['num_gpus'].append(gpu)
        jobs['num_cpus'].append(job_dict['resources']['cpu'])
        jobs['wait_times'].append(max(0.0, (value['pod_start'] - value['arrival']) / 3600.0))
        jobs['state'].append(value['state'])

        if value['state'] == 'TIMEOUT-CLOUD':
            jobs['allocated_gpus'].append({})
        else:
            node_name = pod_nodes.get(job_name, None)
            if node_name and node_name not in all_nodes:
                all_nodes[node_name] = len(all_nodes)
            node_idx = all_nodes.get(node_name, 0)
            jobs['allocated_gpus'].append({node_idx: []})

    hyperparameters = submission_df.get(run_id, {})
    jobs['stats'] = hyperparameters
    return jobs 

def index_mapping(jobs=None, gpus_per_node=8, workload='gpu', debug=False):
    '''
    Implement greedly algorithm with heap to place jobs to free resource indicies
    '''
    workload = 'gpu'
    GPUS_PER_NODE = gpus_per_node
    allocated_nodes = set(list(j)[0] for j in jobs['allocated_gpus'] if j)
    nodes = list(allocated_nodes) if allocated_nodes else [0]
    
    node_jobs = {}
    node_queues = {}
    for node in nodes:
        node_queues[node] = [i for i in range(GPUS_PER_NODE)]
        node_jobs[node] = []

    global_queue = [] # Queue sorted on end time -- earliest to latest end time
    job_id_to_index = {} 

    for i in range(len(jobs['arrival'])):
        job_id = jobs['idx'][i]
        if jobs['state'][i] == 'TIMEOUT-CLOUD':
            continue
        if not jobs['allocated_gpus'][i]:
            continue
        job_node = list(jobs['allocated_gpus'][i])[0]
        if job_node not in node_queues:
            node_queues[job_node] = [x for x in range(GPUS_PER_NODE)]
            node_jobs[job_node] = []

        job_id_to_index[job_id] = i
        if workload == 'gpu':
            job_cpu_size = jobs['num_gpus'][i]
        else: 
            job_cpu_size = jobs['num_cpus'][i]
        job_arrival = jobs['start'][i]
        job_runtime = jobs['runtime'][i]
        
        for end_time, end_job_id in list(global_queue):
            if job_arrival >= end_time:
                released_index = job_id_to_index.get(end_job_id)
                if released_index is not None and released_index < len(jobs['allocated_gpus']):
                    for released_node in jobs['allocated_gpus'][released_index]: 
                        released_cpus = jobs['allocated_gpus'][released_index][released_node]
                        released_node_queue = node_queues.get(released_node, [])
                        if end_job_id in node_jobs.get(released_node, []):
                            node_jobs[released_node].remove(end_job_id)
                        for cpu in released_cpus:
                            heapq.heappush(released_node_queue, cpu)
                if (end_time, end_job_id) in global_queue:
                    global_queue.remove((end_time, end_job_id))

        global_queue.append((job_arrival + job_runtime, job_id))
        job_allocated_cpus = []
        node_queue = node_queues[job_node]
        node_jobs[job_node].append(job_id)
        try:
            for j in range(job_cpu_size):
                cpu_index = heapq.heappop(node_queue)
                job_allocated_cpus.append(cpu_index)
        except Exception:
            if debug:
                print("not enough cpus to fit jobs")
                print(node_queue)
                print(job_allocated_cpus)
        
        if debug:
            print(f'job_cpu_size {job_cpu_size}')
            print(f'allocated resources -- cpus or gpus: {job_allocated_cpus}')

        jobs['allocated_gpus'][i] = {job_node: job_allocated_cpus}

    return jobs

def parse_sweep(event_number=0, log_path='../sweep_logs/'):
    events_dfs, submission_df, sweep_df = retrieve_events_df(event_number=event_number, log_path=log_path)
    run_id = 0
    cluster_event_df = events_dfs

    estimated_runtimes = []
    for job in submission_df:
        if job == 'hyperparameters':
            continue
        estimated_runtimes.append(submission_df[job]["job_duration"])
    
    cloud_log_file = f'{log_path}/{event_number}/events/{0}.log'
    if os.path.exists(cloud_log_file):
        with open(cloud_log_file, "r") as f:
            cloud_logs = f.read().split('\n')
    else:
        cloud_logs = []

    runs = {}
    run = gather_job_statistics(cluster_event_df=cluster_event_df, submission_df=submission_df, sweep_df=sweep_df, run_id=run_id, cloud_log_list=cloud_logs, sweep_name=str(event_number))
    runs[run_id] = pd.Series(run)
    runs_df = pd.DataFrame.from_dict(runs)
    runs_df = runs_df.transpose()
    return runs_df.loc[0]

def compute_stats(jobs_df, warmup_jobs=5):
    total_waiting_time = 0.0
    total_running_time = 0.0
    num_jobs = 0
    total_cloud_cost = 0
    sum_local_space = 0.0
    sum_cloud_space = 0.0

    total_jobs = len(jobs_df['arrival'])
    if total_jobs == 0:
        return {'total_cloud_cost': 0}
    if total_jobs <= 2 * warmup_jobs:
        warmup_jobs = 0

    start_time = jobs_df['arrival'][warmup_jobs]
    end_time = jobs_df['arrival'][total_jobs - warmup_jobs - 1]
    time_span = end_time - start_time
    if time_span <= 0:
        max_rt = max(jobs_df['runtime']) if len(jobs_df['runtime']) > 0 else 1.0
        time_span = max_rt if max_rt > 0 else 1.0

    jct_list = []
    wait_list = []

    for idx in range(total_jobs):
        job_idx = jobs_df['idx'][idx]
        job_arrival = jobs_df['arrival'][idx]
        job_runtime = jobs_df['runtime'][idx]
        job_start = jobs_df['start'][idx]
        job_state = jobs_df['state'][idx]
        job_gpus = jobs_df['num_gpus'][idx]
        job_cost = jobs_df['num_gpus'][idx] * jobs_df['runtime'][idx]

        inter_start = max(job_start, start_time)
        inter_end = min(job_start + job_runtime, end_time)
        if warmup_jobs > 0 and (job_idx < warmup_jobs or job_idx > total_jobs - warmup_jobs):
            if job_state == 'LOCAL':
                if inter_end >= inter_start:
                    sum_local_space += job_gpus * (inter_end - inter_start)
            elif job_state == 'TIMEOUT-CLOUD':
                if inter_end >= inter_start:
                    sum_cloud_space += job_gpus * (inter_end - inter_start)
            continue
        if job_state == 'TIMEOUT-CLOUD':
            total_waiting_time += job_start - job_arrival
            if inter_end >= inter_start:
                sum_cloud_space += job_gpus * (inter_end - inter_start)
            total_cloud_cost += job_cost
        elif job_state == 'LOCAL':
            total_waiting_time += job_start - job_arrival
            if inter_end >= inter_start:
                sum_local_space += job_gpus * (inter_end - inter_start)

        jct_list.append(job_runtime + job_start - job_arrival)
        wait_list.append(job_start - job_arrival)
        total_running_time += job_runtime
        num_jobs += 1

    stats_dict = {}

    stats_dict['total_cloud_cost'] = total_cloud_cost
    stats_dict['avg_cloud_cost'] = total_cloud_cost / time_span if time_span > 0 else 0
    stats_dict['avg_waiting'] = total_waiting_time / num_jobs if num_jobs > 0 else 0
    stats_dict['avg_jct'] = (total_waiting_time + total_running_time) / num_jobs if num_jobs > 0 else 0
    stats_dict['90_jct'] = np.percentile(jct_list, 90, method='nearest') if jct_list else 0
    stats_dict['99_jct'] = np.percentile(jct_list, 99, method='nearest') if jct_list else 0

    stats_dict['avg_wait'] = np.mean(wait_list) if wait_list else 0
    stats_dict['90_wait'] = np.percentile(wait_list, 90, method='nearest') if wait_list else 0
    stats_dict['99_wait'] = min(24, np.percentile(wait_list, 99, method='nearest')) if wait_list else 0

    denom = 4 * 8 * time_span
    stats_dict['cluster_utilization'] = sum_local_space / denom if denom > 0 else 0
    stats_dict['system_utilization'] = (sum_local_space + sum_cloud_space) / denom if denom > 0 else 0

    headers = ['# Cluster Nodes',
        'Total Cloud Cost', 'Avg. Cloud Cost', 'Avg. Waiting', 'Avg. JCT',
        '90th JCT', '99th JCT', 'Cluster Utilization', 'System Utilization'
    ]
    data = [(4, \
        stats_dict['total_cloud_cost'], stats_dict['avg_cloud_cost'], \
        stats_dict['avg_waiting'], stats_dict['avg_jct'], stats_dict['90_jct'], stats_dict['99_jct'], stats_dict['cluster_utilization'], stats_dict['system_utilization'])]
    print(tabulate(data, headers=headers))
    return stats_dict
