"""Wrapper around the unmodified native Starburst simulator (C:\\Starburst\\skyburst)."""

from __future__ import annotations

import contextlib
import copy
import heapq
import io
import math
import sys
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import STARBURST_REPO  # noqa: E402

if str(STARBURST_REPO) not in sys.path:
    sys.path.insert(0, str(STARBURST_REPO))

import skyburst.simulator as sb_sim  # noqa: E402
from skyburst import Cluster, Job, run_simulator, utils, waiting_policy  # noqa: E402


class _SilentTqdm:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    def update(self, n: int = 1) -> None:
        pass

    def close(self) -> None:
        pass


def round_vm_gpus(num_gpus: int) -> int:
    """Map requested GPU count to discrete public cloud VM tiers (1, 2, 4, 8, or 8*k)."""
    g = int(num_gpus)
    if g <= 0:
        return 0
    if g == 1:
        return 1
    if g == 2:
        return 2
    if g <= 4:
        return 4
    if g <= 8:
        return 8
    return 8 * int(math.ceil(g / 8.0))


def deadline_pred_linear_cost_fn(job: Job, waiting_factor: float = 1.0) -> float:
    """Compute Compute-Wait deadline using explicit job.pred_runtime while keeping true job.runtime & cost."""
    if not hasattr(job, "pred_runtime"):
        raise AttributeError(f"Job {getattr(job, 'idx', '?')} missing explicit pred_runtime for predictive policy")
    pred_rt = float(job.pred_runtime)
    est_cost = (job.resources["GPUs"] + job.resources["CPUs"] / 53.0) * pred_rt
    return job.arrival + waiting_factor * est_cost + job.runtime


def deadline_weighted_resource_fn(job: Job, waiting_factor: float = 1.0) -> float:
    """Wait proportional to weighted resource cost (GPUs + CPUs/53.0) without runtime estimate."""
    weight = job.resources["GPUs"] + job.resources["CPUs"] / 53.0
    return job.arrival + waiting_factor * weight + job.runtime


_ORIG_LOOKUP = waiting_policy.lookup_linear_function
_PATCHED = False


def ensure_waiting_policy_patched() -> None:
    """Wrap skyburst.waiting_policy.lookup_linear_function once for pred_linear_cost & weighted_resource."""
    global _PATCHED
    if _PATCHED:
        return

    def _wrapped_lookup(func_type: str, waiting_factor: float = 1.0):
        if func_type == "pred_linear_cost":
            return lambda x: deadline_pred_linear_cost_fn(x, waiting_factor=waiting_factor)
        if func_type == "weighted_resource":
            return lambda x: deadline_weighted_resource_fn(x, waiting_factor=waiting_factor)
        return _ORIG_LOOKUP(func_type, waiting_factor=waiting_factor)

    waiting_policy.lookup_linear_function = _wrapped_lookup
    _PATCHED = True


def align_predictions_by_id(
    raw_df: pd.DataFrame,
    pred_df: pd.DataFrame,
    pred_col: str,
    id_col: str = "job_id",
) -> np.ndarray:
    """Align prediction column to raw_df strictly by unique job_id rather than row order."""
    if id_col not in raw_df.columns or id_col not in pred_df.columns:
        raise KeyError(f"Missing alignment key '{id_col}'")
    if pred_df[id_col].duplicated().any():
        raise ValueError(f"Duplicate '{id_col}' entries found in pred_df")
    mapping = pd.Series(pred_df[pred_col].to_numpy(dtype=np.float64), index=pred_df[id_col].astype(str))
    aligned = raw_df[id_col].astype(str).map(mapping)
    if aligned.isna().any():
        missing = int(aligned.isna().sum())
        raise ValueError(f"{missing} jobs in raw_df lacked matching '{id_col}' predictions")
    return aligned.to_numpy(dtype=np.float64)


def build_jobs_from_df(
    df: pd.DataFrame,
    pred_runtime_hr: Optional[np.ndarray] = None,
    require_sorted_submit: bool = True,
) -> List[Job]:
    """Build skyburst.Job objects preserving true runtime/cost and attaching pred_runtime."""
    sub_dt = pd.to_datetime(df["submit_time"])
    if require_sorted_submit and not sub_dt.is_monotonic_increasing:
        raise ValueError("df['submit_time'] must be sorted non-decreasingly before building jobs")
    t0 = sub_dt.min()
    arrivals = ((sub_dt - t0).dt.total_seconds() / 3600.0).to_numpy(dtype=np.float64)
    runtimes = (df["duration"].to_numpy(dtype=np.float64)) / 3600.0
    gpus = df["gpu_num"].to_numpy(dtype=int)
    cpus = df["cpu_num"].to_numpy(dtype=int)
    nodes = df["node_num"].to_numpy(dtype=int)

    if pred_runtime_hr is None:
        preds = runtimes
    else:
        preds = np.asarray(pred_runtime_hr, dtype=np.float64)
        assert len(preds) == len(df)

    jobs: List[Job] = []
    for i in range(len(df)):
        g = int(gpus[i])
        c = int(cpus[i])
        rt = float(runtimes[i])
        cost = (g + c / 53.0) * rt
        j = Job(
            idx=i,
            arrival=float(arrivals[i]),
            runtime=rt,
            resources={"GPUs": g, "CPUs": c},
            cost=float(cost),
            nodes=int(nodes[i]),
        )
        j.pred_runtime = float(preds[i])
        jobs.append(j)
    return jobs


def run_native_sim(
    jobs: List[Job],
    cluster_size: int = 64,
    waiting_policy_name: str = "linear_cost",
    waiting_factor: float = 0.04,
    preempt_cloud_ratio: float = -1.0,
    long_job_thres: float = -1.0,
    warmup_jobs: int = 1000,
    gpus_per_node: int = 8,
    cpus_per_node: int = 48,
    quiet: bool = True,
) -> Dict[str, Any]:
    """Run native skyburst.run_simulator with standard Helios settings."""
    ensure_waiting_policy_patched()
    spec = {
        "cluster_size": int(cluster_size),
        "gpus_per_node": int(gpus_per_node),
        "cpus_per_node": int(cpus_per_node),
        "sched_alg": "fifo",
        "binpack_alg": "first-fit",
        "waiting_policy": waiting_policy_name,
        "waiting_factor": float(waiting_factor),
        "loop": True,
        "backfill": False,
        "predict_wait": 0,
        "time_estimator_error": 0,
        "preempt_cloud_ratio": float(preempt_cloud_ratio),
        "long_job_thres": float(long_job_thres),
        "warmup_jobs": int(warmup_jobs),
    }

    if quiet:
        orig_tqdm = sb_sim.tqdm
        sb_sim.tqdm = _SilentTqdm
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                res = run_simulator(jobs, spec)
        finally:
            sb_sim.tqdm = orig_tqdm
    else:
        res = run_simulator(jobs, spec)

    n = len(res["idx"])
    scored_mask = (res["idx"] >= warmup_jobs) & (res["idx"] <= n - warmup_jobs)
    states = res["state"][scored_mask]
    starts = res["start"][scored_mask]
    arrivals = res["arrival"][scored_mask]
    waits = starts - arrivals

    cloud_mask = states == "TIMEOUT-CLOUD"
    cloud_job_fraction = float(np.mean(cloud_mask)) if len(states) > 0 else 0.0
    wasted_wait_hr = float(np.sum(waits[cloud_mask])) if np.any(cloud_mask) else 0.0
    total_wait_hr = float(np.sum(waits)) if len(waits) > 0 else 0.0

    stats = dict(res["stats"])
    stats["scored_jobs"] = int(np.sum(scored_mask))
    stats["cloud_jobs"] = int(np.sum(cloud_mask))
    stats["cloud_job_fraction"] = cloud_job_fraction
    stats["wasted_wait_hr"] = wasted_wait_hr
    stats["total_wait_hr"] = total_wait_hr
    if preempt_cloud_ratio > 0 and long_job_thres > 0:
        runtimes = res["runtime"][scored_mask]
        deadlines = res["deadline"][scored_mask]
        preempt_mask = (runtimes > long_job_thres) & (deadlines >= arrivals + runtimes + long_job_thres - 1e-9)
        stats["preempted_jobs"] = int(np.sum(preempt_mask))
    else:
        stats["preempted_jobs"] = 0
    res["summary_stats"] = stats
    return res


def run_hybrid_star_sim(
    jobs: List[Job],
    cluster_size: int = 64,
    beta: float = 0.2,
    init_alpha: float = 0.04,
    preempt_cloud_ratio: float = 3.0,
    long_job_thres: float = 0.25,
    preempt_overhead_hr: float = 0.0,
    preempt_overhead_per_gpu_hr: float = 0.0,
    cost_gate_threshold: float = 0.0,
    non_preemptible_mask: Optional[np.ndarray] = None,
    include_first_cloud_seg_on_retimeout: bool = False,
    vm_discrete_rounding: bool = False,
    cloud_boot_delay_hr: float = 0.0,
    profile_mask: Optional[np.ndarray] = None,
    profile_overhead_hr: float = 0.0,
    symmetric_warmup_cohort: bool = False,
    warmup_jobs: int = 1000,
    gpus_per_node: int = 8,
    cpus_per_node: int = 48,
) -> Dict[str, Any]:
    """Run Starburst event-loop semantics with Hybrid Star-Wait & extended realism options.

    Backward compatibility:
      - With all new flags at defaults (False / 0.0 / None), behavior and floating-point
        association match the original Starburst simulator bit-for-bit.
    Causal 1-epoch micro-profiling (profile_mask + profile_overhead_hr > 0):
      - Profiled jobs first run an out-of-queue probe of duration p_dur = min(prof_hr, rt).
      - Only after profiling finishes at orig_arrival + p_dur is the noisy estimate released:
          * If rt <= p_dur, the job finishes cleanly during the probe (0 queue wait, 0 cloud wait).
          * If rt > p_dur, remaining work (rt - p_dur) is admitted at arrival = orig_arrival + p_dur
            with scaled remaining cost and remaining prediction max(0, pred_rt - p_dur).
      - JCT is measured from orig_arrival (so it includes p_dur + queue wait + remaining runtime),
        and profiling compute cost p_dur * (GPUs + CPUs/53) is billed in profiling_cost and
        total_billed_with_prof_cost.
    """
    sort_func = utils.generate_sorting_function("fifo")
    jobs = copy.deepcopy(jobs)

    if non_preemptible_mask is not None:
        mask_arr = np.asarray(non_preemptible_mask, dtype=bool)
        if len(mask_arr) != len(jobs):
            raise ValueError(f"non_preemptible_mask len ({len(mask_arr)}) != len(jobs) ({len(jobs)})")
        for pos, j in enumerate(jobs):
            idx_lookup = j.idx if 0 <= j.idx < len(mask_arr) else pos
            j.non_preemptible = bool(mask_arr[idx_lookup])
    else:
        for j in jobs:
            j.non_preemptible = False

    probe_finished_jobs: List[Job] = []
    if profile_mask is not None and profile_overhead_hr > 0.0:
        pmask_arr = np.asarray(profile_mask, dtype=bool)
        if len(pmask_arr) != len(jobs):
            raise ValueError(f"profile_mask len ({len(pmask_arr)}) != len(jobs) ({len(jobs)})")
        remaining_jobs: List[Job] = []
        for pos, j in enumerate(jobs):
            idx_lookup = j.idx if 0 <= j.idx < len(pmask_arr) else pos
            j.orig_arrival = j.arrival
            j.orig_runtime = j.runtime
            j.preempt_overhead_hr = 0.0
            j.cloud_launches = 0
            j.was_profiled = bool(pmask_arr[idx_lookup])
            if j.was_profiled:
                p_dur = min(float(profile_overhead_hr), j.runtime)
                j.prof_hr = p_dur
                rem_rt = j.runtime - p_dur
                if rem_rt <= 1e-12:
                    # Finished completely inside 1-epoch probe before needing cluster queue/cloud
                    j.start = j.orig_arrival + p_dur
                    j.runtime = 0.0
                    j.cost = 0.0
                    j.state = "PROFILED-DONE"
                    probe_finished_jobs.append(j)
                    continue
                unit_w = j.resources["GPUs"] + j.resources["CPUs"] / 53.0
                j.arrival = j.orig_arrival + p_dur
                j.runtime = rem_rt
                j.cost = float(unit_w * rem_rt)
                if hasattr(j, "pred_runtime"):
                    j.pred_runtime = max(1.0 / 3600.0, float(j.pred_runtime) - p_dur)
                remaining_jobs.append(j)
            else:
                j.prof_hr = 0.0
                remaining_jobs.append(j)
        remaining_jobs.sort(key=lambda obj: (obj.arrival, obj.idx))
        jobs = remaining_jobs
    else:
        for j in jobs:
            j.orig_arrival = j.arrival
            j.orig_runtime = j.runtime
            j.was_profiled = False
            j.prof_hr = 0.0
            j.preempt_overhead_hr = 0.0
            j.cloud_launches = 0

    boot_hr = max(0.0, float(cloud_boot_delay_hr))
    queue: List[Job] = []
    finished_jobs: List[Job] = list(probe_finished_jobs)
    cluster = Cluster(
        num_nodes=int(cluster_size),
        num_gpus_per_node=int(gpus_per_node),
        num_cpus_per_node=int(cpus_per_node),
        backfill=False,
        binpack="first-fit",
    )
    t = 0.0

    while len(jobs) > 0 or len(queue) > 0 or cluster.active_jobs:
        completed_jobs = cluster.try_clear(t)
        finished_jobs.extend(completed_jobs)

        i = 0
        while i < len(queue):
            job = queue[i]
            if t > job.deadline - job.runtime:
                raise ValueError(f"Job {job.idx} has timed out: {t} > {job.deadline}")
            elif t == job.deadline - job.runtime:
                queue.remove(job)
                job.state = "TIMEOUT-CLOUD"
                job.start = job.deadline - job.runtime
                job.cloud_launches += 1
                can_preempt = (
                    preempt_cloud_ratio > 0
                    and (not job.preempt_cloud)
                    and (not getattr(job, "non_preemptible", False))
                    and (job.runtime > long_job_thres)
                )
                if can_preempt:
                    job.preempt_cloud = True
                    job_ovh_hr = max(
                        0.0,
                        float(preempt_overhead_hr)
                        + float(preempt_overhead_per_gpu_hr) * job.resources["GPUs"],
                    )
                    job.preempt_overhead_hr = job_ovh_hr
                    if job_ovh_hr == 0.0 and boot_hr == 0.0:
                        job.new_arrival = job.deadline - job.runtime + long_job_thres
                    else:
                        job.new_arrival = (
                            job.deadline - job.runtime + long_job_thres + boot_hr + job_ovh_hr
                        )
                    job.start = None
                    job.deadline = None
                    job.state = None
                    position = 0
                    for obj in jobs:
                        obj_arr = obj.new_arrival if obj.preempt_cloud else obj.arrival
                        if obj_arr > job.new_arrival:
                            break
                        position += 1
                    jobs.insert(position, job)
                    continue
                finished_jobs.append(job)
            else:
                i += 1

        i = 0
        while i < len(jobs):
            job = jobs[i]
            if job.arrival < t and job.new_arrival < t:
                raise ValueError("Should not have entered here!")
            elif job.arrival == t or job.new_arrival == t:
                jobs.remove(job)
                if job.preempt_cloud:
                    arrival = job.new_arrival
                    raw_wait = max(0.0, beta * job.resources["GPUs"] - long_job_thres)
                    waiting_time = preempt_cloud_ratio * raw_wait
                else:
                    arrival = job.arrival
                    if not hasattr(job, "pred_runtime") and init_alpha > 0.0:
                        raise AttributeError(f"Job {job.idx} missing pred_runtime")
                    pred_rt = float(getattr(job, "pred_runtime", job.runtime))
                    est_cost = (job.resources["GPUs"] + job.resources["CPUs"] / 53.0) * pred_rt
                    if (
                        init_alpha > 0.0
                        and pred_rt > long_job_thres
                        and est_cost >= cost_gate_threshold
                    ):
                        waiting_time = max(0.0, init_alpha * est_cost)
                    else:
                        waiting_time = 0.0
                job.set_deadline(deadline=arrival + job.runtime + waiting_time)
                queue.append(job)
            else:
                break

        queue.sort(key=sort_func)

        i = 0
        while i < len(queue):
            job = queue[i]
            can_fit, _ = cluster.try_fit_v2(t, job)
            if can_fit:
                queue.remove(job)
            else:
                i += 1

        next_time_list = [job.start + job.runtime for _, job in cluster.active_jobs.items()]
        if len(jobs) > 0:
            cur_job = jobs[0]
            next_time_list.append(cur_job.new_arrival if cur_job.preempt_cloud else cur_job.arrival)
        if queue:
            for q in queue:
                next_time_list.append(q.deadline - q.runtime)
        if not next_time_list:
            break
        if min(next_time_list) < t and abs(min(next_time_list) - t) > 1e-6:
            raise ValueError(f"Simulator went back in time: {t}->{min(next_time_list)}")
        t = min(next_time_list)

    end_sim_jobs = cluster.try_clear(1e12)
    assert len(end_sim_jobs) == 0 and len(jobs) == 0 and len(queue) == 0
    finished_jobs.sort(key=lambda x: x.idx)

    return _summarize_finished_jobs(
        finished_jobs=finished_jobs,
        cluster_size=cluster_size,
        gpus_per_node=gpus_per_node,
        warmup_jobs=warmup_jobs,
        long_job_thres=long_job_thres,
        include_first_cloud_seg_on_retimeout=include_first_cloud_seg_on_retimeout,
        vm_discrete_rounding=vm_discrete_rounding,
        boot_hr=boot_hr,
        symmetric_warmup_cohort=symmetric_warmup_cohort,
    )


def run_adaptive_compute_wait_sim(
    jobs: List[Job],
    cluster_size: int = 64,
    target_jct_inc: float = 0.05,
    init_alpha: float = 0.04,
    kp: float = 4.0,
    ki: float = 0.5,
    window_jobs: int = 200,
    update_every: int = 20,
    min_window: int = 30,
    alpha_min: float = 1e-4,
    alpha_max: float = 10.0,
    mode: str = "compute_wait",
    init_ratio: float = 0.25,
    cost_gate_threshold: float = 0.0,
    preempt_cloud_ratio: float = -1.0,
    long_job_thres: float = 0.25,
    preempt_overhead_hr: float = 0.0,
    preempt_overhead_per_gpu_hr: float = 0.0,
    include_first_cloud_seg_on_retimeout: bool = True,
    symmetric_warmup_cohort: bool = True,
    warmup_jobs: int = 1000,
    gpus_per_node: int = 8,
    cpus_per_node: int = 48,
) -> Dict[str, Any]:
    """Run strictly causal online PI budget-tracking controller on Starburst event loop.

    Only jobs whose realized execution has ALREADY finished (finish_time <= current t)
    enter the rolling control window via cluster.try_clear(t) and a cloud-completion
    min-heap. Thus controller updates never read future runtimes of queued or in-flight jobs.
    """
    sort_func = utils.generate_sorting_function("fifo")
    jobs = copy.deepcopy(jobs)
    for j in jobs:
        j.orig_arrival = j.arrival
        j.orig_runtime = j.runtime
        j.non_preemptible = False
        j.was_profiled = False
        j.prof_hr = 0.0
        j.preempt_overhead_hr = 0.0
        j.cloud_launches = 0

    queue: List[Job] = []
    finished_jobs: List[Job] = []
    cloud_comp_heap: List[Tuple[float, float, float]] = []
    completed_window: Deque[Tuple[float, float]] = deque(maxlen=int(window_jobs))

    cluster = Cluster(
        num_nodes=int(cluster_size),
        num_gpus_per_node=int(gpus_per_node),
        num_cpus_per_node=int(cpus_per_node),
        backfill=False,
        binpack="first-fit",
    )

    alpha_t = float(init_alpha)
    integral_err = 0.0
    completions_since_update = 0
    total_completions = 0
    controller_trace: List[Dict[str, float]] = []

    t = 0.0
    while len(jobs) > 0 or len(queue) > 0 or cluster.active_jobs:
        completed_local = cluster.try_clear(t)
        for cj in completed_local:
            finished_jobs.append(cj)
            completed_window.append((float(cj.start - cj.orig_arrival), float(cj.orig_runtime)))
            completions_since_update += 1
            total_completions += 1

        while cloud_comp_heap and cloud_comp_heap[0][0] <= t + 1e-12:
            _, wait_hr, rt_hr = heapq.heappop(cloud_comp_heap)
            completed_window.append((wait_hr, rt_hr))
            completions_since_update += 1
            total_completions += 1

        if len(completed_window) >= min_window and completions_since_update >= update_every:
            sum_wait = sum(w for w, _ in completed_window)
            sum_rt = sum(r for _, r in completed_window)
            rho_t = sum_wait / max(sum_rt, 1e-9)
            err = float(target_jct_inc) - rho_t
            integral_err = float(np.clip(integral_err + err, -0.5, 0.5))
            alpha_t = float(np.clip(alpha_t * math.exp(kp * err + ki * integral_err), alpha_min, alpha_max))
            completions_since_update = 0
            controller_trace.append(
                {
                    "t": float(t),
                    "alpha_t": alpha_t,
                    "rho_t": rho_t,
                    "err": err,
                    "completed_count": float(total_completions),
                }
            )

        i = 0
        while i < len(queue):
            job = queue[i]
            if t > job.deadline - job.runtime:
                raise ValueError(f"Job {job.idx} timed out: {t} > {job.deadline}")
            elif t == job.deadline - job.runtime:
                queue.remove(job)
                job.state = "TIMEOUT-CLOUD"
                job.start = job.deadline - job.runtime
                job.cloud_launches += 1
                can_preempt = (
                    mode == "selective_hybrid"
                    and preempt_cloud_ratio > 0
                    and (not job.preempt_cloud)
                    and (job.runtime > long_job_thres)
                )
                if can_preempt:
                    job.preempt_cloud = True
                    job_ovh_hr = max(
                        0.0,
                        float(preempt_overhead_hr)
                        + float(preempt_overhead_per_gpu_hr) * job.resources["GPUs"],
                    )
                    job.preempt_overhead_hr = job_ovh_hr
                    job.new_arrival = (
                        job.deadline - job.runtime + long_job_thres + job_ovh_hr
                    )
                    job.start = None
                    job.deadline = None
                    job.state = None
                    position = 0
                    for obj in jobs:
                        obj_arr = obj.new_arrival if obj.preempt_cloud else obj.arrival
                        if obj_arr > job.new_arrival:
                            break
                        position += 1
                    jobs.insert(position, job)
                    continue
                finished_jobs.append(job)
                # Causal cloud finish time: t is job.start (re-entry wait already includes preempt_overhead_hr)
                heapq.heappush(
                    cloud_comp_heap,
                    (float(t + job.runtime), float(job.start - job.orig_arrival), float(job.orig_runtime)),
                )
            else:
                i += 1

        i = 0
        while i < len(jobs):
            job = jobs[i]
            if job.arrival < t and job.new_arrival < t:
                raise ValueError("Should not have entered here!")
            elif job.arrival == t or job.new_arrival == t:
                jobs.remove(job)
                if job.preempt_cloud:
                    arrival = job.new_arrival
                    raw_wait = max(0.0, alpha_t * job.resources["GPUs"] - long_job_thres)
                    waiting_time = preempt_cloud_ratio * raw_wait
                else:
                    arrival = job.arrival
                    if not hasattr(job, "pred_runtime"):
                        raise AttributeError(f"Job {job.idx} missing explicit pred_runtime")
                    pred_rt = float(job.pred_runtime)
                    est_cost = (job.resources["GPUs"] + job.resources["CPUs"] / 53.0) * pred_rt
                    if mode == "selective_hybrid":
                        if init_ratio > 0.0 and pred_rt > long_job_thres and est_cost >= cost_gate_threshold:
                            waiting_time = max(0.0, init_ratio * alpha_t * est_cost)
                        else:
                            waiting_time = 0.0
                    else:
                        waiting_time = max(0.0, alpha_t * est_cost)
                job.set_deadline(deadline=arrival + job.runtime + waiting_time)
                queue.append(job)
            else:
                break

        queue.sort(key=sort_func)

        i = 0
        while i < len(queue):
            job = queue[i]
            can_fit, _ = cluster.try_fit_v2(t, job)
            if can_fit:
                queue.remove(job)
            else:
                i += 1

        next_time_list = [job.start + job.runtime for _, job in cluster.active_jobs.items()]
        if len(jobs) > 0:
            cur_job = jobs[0]
            next_time_list.append(cur_job.new_arrival if cur_job.preempt_cloud else cur_job.arrival)
        if queue:
            for q in queue:
                next_time_list.append(q.deadline - q.runtime)
        if cloud_comp_heap and (len(jobs) > 0 or len(queue) > 0 or cluster.active_jobs):
            next_time_list.append(cloud_comp_heap[0][0])
        if not next_time_list:
            break
        if min(next_time_list) < t and abs(min(next_time_list) - t) > 1e-6:
            raise ValueError(f"Simulator went back in time: {t}->{min(next_time_list)}")
        t = min(next_time_list)

    end_sim_jobs = cluster.try_clear(1e12)
    assert len(end_sim_jobs) == 0 and len(jobs) == 0 and len(queue) == 0
    finished_jobs.sort(key=lambda x: x.idx)

    res = _summarize_finished_jobs(
        finished_jobs=finished_jobs,
        cluster_size=cluster_size,
        gpus_per_node=gpus_per_node,
        warmup_jobs=warmup_jobs,
        long_job_thres=long_job_thres,
        include_first_cloud_seg_on_retimeout=include_first_cloud_seg_on_retimeout,
        vm_discrete_rounding=False,
        boot_hr=0.0,
        symmetric_warmup_cohort=symmetric_warmup_cohort,
    )
    res["controller_trace"] = controller_trace
    return res


def _summarize_finished_jobs(
    finished_jobs: List[Job],
    cluster_size: int,
    gpus_per_node: int,
    warmup_jobs: int,
    long_job_thres: float,
    include_first_cloud_seg_on_retimeout: bool,
    vm_discrete_rounding: bool,
    boot_hr: float,
    symmetric_warmup_cohort: bool = False,
) -> Dict[str, Any]:
    n_tot = len(finished_jobs)
    if n_tot <= 2 * warmup_jobs + 1:
        raise ValueError(f"Not enough jobs ({n_tot}) for warmup_jobs={warmup_jobs}")
    start_arr_i = warmup_jobs
    end_arr_i = n_tot - warmup_jobs if symmetric_warmup_cohort else n_tot - warmup_jobs - 1
    start_time = getattr(finished_jobs[start_arr_i], "orig_arrival", finished_jobs[start_arr_i].arrival)
    end_time = getattr(finished_jobs[end_arr_i], "orig_arrival", finished_jobs[end_arr_i].arrival)
    span = end_time - start_time
    if span <= 0.0:
        raise ValueError(f"Non-positive measurement span: {span}")

    total_waiting_time = 0.0
    total_running_time = 0.0
    total_prof_time = 0.0
    total_boot_time = 0.0
    num_jobs = 0
    total_cloud_cost = 0.0
    total_prof_cost = 0.0
    sum_local_space = 0.0
    sum_cloud_space = 0.0
    jct_list: List[float] = []
    wait_list: List[float] = []
    cloud_jobs = 0
    preempted_jobs = 0
    retimeout_cloud_jobs = 0
    non_preemptible_cloud_jobs = 0
    profiled_jobs = 0
    profiling_gpu_hours = 0.0
    wasted_wait_hr = 0.0
    total_wait_hr = 0.0

    for job in finished_jobs:
        inter_start = max(job.start, start_time)
        inter_end = min(job.start + job.runtime, end_time)
        is_warmup = (
            (job.idx < warmup_jobs or job.idx >= n_tot - warmup_jobs)
            if symmetric_warmup_cohort
            else (job.idx < warmup_jobs or job.idx > n_tot - warmup_jobs)
        )
        if is_warmup:
            if job.state == "LOCAL" and inter_end >= inter_start:
                sum_local_space += job.num_gpus * (inter_end - inter_start)
            elif job.state == "TIMEOUT-CLOUD" and inter_end >= inter_start:
                sum_cloud_space += job.num_gpus * (inter_end - inter_start)
            continue

        orig_arr = float(getattr(job, "orig_arrival", job.arrival))
        orig_rt = float(getattr(job, "orig_runtime", job.runtime))
        wait_hr = job.start - orig_arr
        total_wait_hr += wait_hr
        if job.preempt_cloud:
            preempted_jobs += 1
        job_ovh_hr = float(getattr(job, "preempt_overhead_hr", 0.0))
        prof_hr = float(getattr(job, "prof_hr", 0.0))
        if getattr(job, "was_profiled", False):
            profiled_jobs += 1
            profiling_gpu_hours += prof_hr * job.resources["GPUs"]
            total_prof_cost += prof_hr * (job.resources["GPUs"] + job.resources["CPUs"] / 53.0)
            if job.state != "PROFILED-DONE":
                total_prof_time += prof_hr

        if vm_discrete_rounding:
            raw_w = job.resources["GPUs"] + job.resources["CPUs"] / 53.0
            rnd_w = round_vm_gpus(job.resources["GPUs"]) + job.resources["CPUs"] / 53.0
            eff_cost = job.cost * ((rnd_w / raw_w) if raw_w > 0.0 else 1.0)
            eff_gpus_cloud = float(round_vm_gpus(job.resources["GPUs"]))
        else:
            eff_cost = job.cost
            eff_gpus_cloud = float(job.num_gpus)

        if job.state == "PROFILED-DONE":
            # Finished inside out-of-queue probe: JCT = orig_rt (= prof_hr), 0 queue wait, 0 cloud
            jct_list.append(orig_rt)
            wait_list.append(0.0)
            total_running_time += orig_rt
            num_jobs += 1
            continue

        if job.state == "TIMEOUT-CLOUD":
            # Queue wait is job.start - job.arrival; JCT vs orig_arrival also covers prof_hr + boot_hr
            q_wait_hr = job.start - job.arrival
            total_waiting_time += q_wait_hr
            wasted_wait_hr += q_wait_hr
            cloud_jobs += 1
            if getattr(job, "non_preemptible", False):
                non_preemptible_cloud_jobs += 1
            if inter_end >= inter_start:
                sum_cloud_space += eff_gpus_cloud * (inter_end - inter_start)

            if job.preempt_cloud:
                retimeout_cloud_jobs += 1
                if include_first_cloud_seg_on_retimeout:
                    n_launch = int(getattr(job, "cloud_launches", 2))
                    billed_hr = job.runtime + long_job_thres + job_ovh_hr + n_launch * boot_hr
                    total_cloud_cost += eff_cost * (billed_hr / job.runtime)
                    if inter_end >= inter_start and vm_discrete_rounding:
                        pass  # covered in sum_cloud_space for re-launched span
                elif job_ovh_hr > 0.0 or boot_hr > 0.0:
                    total_cloud_cost += eff_cost * (1.0 + (job_ovh_hr + boot_hr) / job.runtime)
                else:
                    total_cloud_cost += eff_cost
            else:
                if boot_hr > 0.0:
                    total_cloud_cost += eff_cost * (1.0 + boot_hr / job.runtime)
                else:
                    total_cloud_cost += eff_cost
            total_boot_time += boot_hr
            extra_jct = boot_hr + prof_hr
        elif job.state == "LOCAL":
            q_wait_hr = job.start - job.arrival
            total_waiting_time += q_wait_hr
            if inter_end >= inter_start:
                sum_local_space += job.num_gpus * (inter_end - inter_start)
            if job.preempt_cloud:
                if job_ovh_hr == 0.0 and boot_hr == 0.0:
                    total_cloud_cost += eff_cost / (job.runtime / long_job_thres)
                else:
                    total_cloud_cost += eff_cost * ((long_job_thres + boot_hr + job_ovh_hr) / job.runtime)
            extra_jct = prof_hr
        else:
            raise ValueError(f"Invalid job state: {job.state}")

        if extra_jct == 0.0 and orig_arr == job.arrival:
            jct_list.append(job.runtime + job.start - job.arrival)
            wait_list.append(job.start - job.arrival)
        else:
            jct_list.append(job.runtime + job.start - job.arrival + extra_jct)
            wait_list.append(job.start - job.arrival)
        total_running_time += job.runtime
        num_jobs += 1

    total_extra_jct = total_prof_time + total_boot_time
    avg_jct_val = (
        (total_waiting_time + total_running_time) / num_jobs
        if total_extra_jct == 0.0
        else (total_waiting_time + total_running_time + total_extra_jct) / num_jobs
    )
    summary_stats = {
        "total_cloud_cost": float(total_cloud_cost),
        "profiling_cost": float(total_prof_cost),
        "total_billed_with_prof_cost": float(total_cloud_cost + total_prof_cost),
        "avg_cloud_cost": float(total_cloud_cost / span),
        "avg_waiting": float(total_waiting_time / num_jobs),
        "avg_jct": float(avg_jct_val),
        "90_jct": float(np.percentile(jct_list, 90, method="nearest")),
        "99_jct": float(np.percentile(jct_list, 99, method="nearest")),
        "avg_wait": float(np.mean(wait_list)),
        "90_wait": float(np.percentile(wait_list, 90, method="nearest")),
        "99_wait": float(min(24, np.percentile(wait_list, 99, method="nearest"))),
        "cluster_utilization": float(sum_local_space / (cluster_size * gpus_per_node * span)),
        "system_utilization": float((sum_local_space + sum_cloud_space) / (cluster_size * gpus_per_node * span)),
        "scored_jobs": int(num_jobs),
        "cloud_jobs": int(cloud_jobs),
        "cloud_job_fraction": float(cloud_jobs / num_jobs),
        "wasted_wait_hr": float(wasted_wait_hr),
        "total_wait_hr": float(total_wait_hr),
        "preempted_jobs": int(preempted_jobs),
        "retimeout_cloud_jobs": int(retimeout_cloud_jobs),
        "non_preemptible_cloud_jobs": int(non_preemptible_cloud_jobs),
        "profiled_jobs": int(profiled_jobs),
        "profiling_gpu_hours": float(profiling_gpu_hours),
    }
    return {
        "summary_stats": summary_stats,
        "finished_jobs": finished_jobs,
    }
