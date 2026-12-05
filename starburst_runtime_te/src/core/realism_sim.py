"""Extended real-world simulation engine for Modules E-I.

Implements strictly backward-compatible event-loop extensions without modifying C:\\Starburst\\skyburst:
  - Contention-aware preemption checkpoint bandwidth sharing (preempt_bw_gbps)
  - Finite cloud GPU quotas (max_cloud_gpus), dynamic Spot pricing, price-aware waiting, Spot revocations & egress fees
  - Per-job heterogeneous cloud runtime multipliers, inter-node cloud penalty, & shared WAN data-transfer contention
  - User-level fairness (Jain's index, worst-10% user inflation), P95/P99 tail metrics, short-job slowdown & SLA tracking
  - Causal infrastructure node outages (MTBF/MTTR) and runtime stragglers
  - Feed-forward queue-brake + anti-windup Guardrail PI controller eliminating s > 1.4 overload overshoot
"""

from __future__ import annotations

import copy
import heapq
import math
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple

import numpy as np

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.sim_runner import _summarize_finished_jobs, round_vm_gpus, run_hybrid_star_sim  # noqa: E402
from skyburst import Cluster, Job, utils  # noqa: E402


def default_diurnal_spot_price(t_hr: float) -> float:
    """Realistic diurnal + occasional Spot surge price multiplier (mean ~ 1.0)."""
    base = 1.0 + 0.30 * math.sin(2.0 * math.pi * (t_hr - 6.0) / 24.0)
    # Periodic 2-hour high-demand price spikes every 36 hours (up to ~2.5x)
    phase = t_hr % 36.0
    spike = 1.20 if 18.0 <= phase <= 20.0 else 0.0
    return max(0.55, base + spike)


def _compute_extended_metrics(
    finished_jobs: List[Job],
    warmup_jobs: int,
    symmetric_warmup_cohort: bool,
    sla_mult: float,
    priority_mask: Optional[np.ndarray],
) -> Dict[str, Any]:
    """Compute fairness, tail, SLA, quota, heterogeneity, contention & fault metrics."""
    n_tot = len(finished_jobs)
    user_rt_sum: Dict[str, float] = defaultdict(float)
    user_jct_sum: Dict[str, float] = defaultdict(float)
    user_cnt: Dict[str, int] = defaultdict(int)

    jct_list: List[float] = []
    short_jcts: List[float] = []
    short_rts: List[float] = []
    long_jcts: List[float] = []
    long_rts: List[float] = []

    hp_total = 0
    hp_violations = 0
    quota_wait_tot = 0.0
    quota_stockouts = 0
    wan_wait_tot = 0.0
    preempt_ovh_tot = 0.0
    spot_revs_tot = 0
    node_fault_restarts = 0
    straggler_jobs = 0
    egress_cost_tot = 0.0
    market_cloud_cost = 0.0

    for job in finished_jobs:
        is_warmup = (
            (job.idx < warmup_jobs or job.idx >= n_tot - warmup_jobs)
            if symmetric_warmup_cohort
            else (job.idx < warmup_jobs or job.idx > n_tot - warmup_jobs)
        )
        if is_warmup:
            continue

        jct = float(getattr(job, "real_jct_hr", job.runtime + job.start - job.arrival))
        orig_rt = float(getattr(job, "orig_runtime", job.runtime))
        uid = str(getattr(job, "user_id", f"u_{job.idx % 10}"))
        user_rt_sum[uid] += orig_rt
        user_jct_sum[uid] += jct
        user_cnt[uid] += 1
        jct_list.append(jct)

        if orig_rt <= 0.25:
            short_jcts.append(jct)
            short_rts.append(orig_rt)
        else:
            long_jcts.append(jct)
            long_rts.append(orig_rt)

        is_hp = bool(getattr(job, "is_high_prio", False))
        if is_hp:
            hp_total += 1
            # SLA violation if realized JCT exceeds sla_mult * base_runtime (or min 10 min slack)
            if jct > max(orig_rt * sla_mult, orig_rt + 10.0 / 60.0):
                hp_violations += 1

        quota_wait_tot += float(getattr(job, "cloud_quota_wait_hr", 0.0))
        quota_stockouts += int(getattr(job, "cloud_stockout", 0))
        wan_wait_tot += float(getattr(job, "wan_transfer_hr", 0.0))
        preempt_ovh_tot += float(getattr(job, "preempt_overhead_hr", 0.0))
        spot_revs_tot += int(getattr(job, "spot_revocations", 0))
        node_fault_restarts += int(getattr(job, "fault_restarts", 0))
        straggler_jobs += int(getattr(job, "is_straggler", 0))
        egress_cost_tot += float(getattr(job, "egress_cost", 0.0))
        market_cloud_cost += float(getattr(job, "market_cloud_cost", 0.0))

    n_scored = max(1, len(jct_list))
    inflations = [
        (user_jct_sum[u] / max(user_rt_sum[u], 1e-9))
        for u, cnt in user_cnt.items()
        if cnt >= 2 and user_rt_sum[u] > 0.0
    ]
    if inflations:
        arr_inf = np.asarray(inflations, dtype=np.float64)
        # Jain fairness on efficiency ratios (base_rt / realized_jct in (0, 1]) so 1.0 = perfectly fair
        eff = 1.0 / np.maximum(arr_inf, 1.0)
        jain_eff = float((eff.sum() ** 2) / (len(eff) * np.sum(eff ** 2)))
        worst10_user_inf = float(np.percentile(arr_inf, 90))
        worst_user_inf = float(np.max(arr_inf))
    else:
        jain_eff = 1.0
        worst10_user_inf = 1.0
        worst_user_inf = 1.0

    short_inf = float(sum(short_jcts) / max(sum(short_rts), 1e-9)) if short_rts else 1.0
    long_inf = float(sum(long_jcts) / max(sum(long_rts), 1e-9)) if long_rts else 1.0

    return {
        "p95_jct_hr": float(np.percentile(jct_list, 95, method="nearest")),
        "p99_jct_real_hr": float(np.percentile(jct_list, 99, method="nearest")),
        "mean_jct_real_hr": float(np.mean(jct_list)),
        "jain_fairness_idx": jain_eff,
        "worst10_user_inflation": worst10_user_inf,
        "worst_user_inflation": worst_user_inf,
        "short_job_inflation": short_inf,
        "long_job_inflation": long_inf,
        "hp_jobs": int(hp_total),
        "hp_sla_violations": int(hp_violations),
        "hp_sla_violation_pct": float(100.0 * hp_violations / hp_total) if hp_total > 0 else 0.0,
        "mean_quota_wait_min": float(60.0 * quota_wait_tot / n_scored),
        "cloud_stockouts": int(quota_stockouts),
        "mean_wan_wait_min": float(60.0 * wan_wait_tot / n_scored),
        "mean_preempt_ovh_min": float(60.0 * preempt_ovh_tot / n_scored),
        "spot_revocations": int(spot_revs_tot),
        "node_fault_restarts": int(node_fault_restarts),
        "straggler_jobs": int(straggler_jobs),
        "egress_cost": float(egress_cost_tot),
        "market_cloud_cost": float(market_cloud_cost),
    }


def _generate_node_faults(
    cluster_size: int,
    horizon_hr: float,
    mtbf_hr: float,
    mttr_hr: float,
    rng: np.random.Generator,
) -> List[Tuple[float, int, float]]:
    """Generate sorted (t_down, node_idx, t_up) single-node outage intervals."""
    if mtbf_hr <= 0.0 or mttr_hr <= 0.0 or cluster_size <= 0:
        return []
    events: List[Tuple[float, int, float]] = []
    # Independent Poisson stream across cluster_size nodes -> rate = cluster_size / mtbf_hr
    t = 0.0
    max_t = max(horizon_hr + 100.0, 200.0)
    mean_inter = float(mtbf_hr) / float(cluster_size)
    while t < max_t:
        t += float(rng.exponential(mean_inter))
        if t >= max_t:
            break
        node_idx = int(rng.integers(0, cluster_size))
        events.append((t, node_idx, t + float(mttr_hr)))
    return events


def _advance_transfers(xfers: List[List[Any]], dt_hr: float, bw_gbps: float) -> Tuple[List[List[Any]], List[Any]]:
    """Advance fluid-shared network transfers over dt_hr; return (active, finished)."""
    if not xfers or dt_hr <= 0.0:
        return xfers, []
    total_gb_per_hr = float(bw_gbps) * 3600.0 / 8.0
    per_flow_gb = (total_gb_per_hr / len(xfers)) * dt_hr
    still_active: List[List[Any]] = []
    finished: List[Any] = []
    for item in xfers:
        item[0] -= per_flow_gb
        if item[0] <= 1e-9:
            finished.append(item[1])
        else:
            still_active.append(item)
    return still_active, finished


def _next_transfer_time(xfers: List[List[Any]], cur_t: float, bw_gbps: float) -> Optional[float]:
    if not xfers or bw_gbps <= 0.0:
        return None
    rate_per_flow = (float(bw_gbps) * 3600.0 / 8.0) / len(xfers)
    min_rem = min(item[0] for item in xfers)
    return cur_t + max(0.0, min_rem / rate_per_flow)


def run_realistic_starburst_sim(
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
    symmetric_warmup_cohort: bool = True,
    warmup_jobs: int = 1000,
    gpus_per_node: int = 8,
    cpus_per_node: int = 48,
    # --- Gap 2 contention ---
    preempt_bw_gbps: float = 0.0,
    ckpt_gb_per_gpu: float = 0.0,
    preempt_ctrl_hr: float = 0.0,
    # --- Assumption 1: Cloud quota, dynamic Spot, revocations, egress ---
    max_cloud_gpus: int = 0,
    price_fn: Optional[Callable[[float], float]] = None,
    price_aware_beta: float = 0.0,
    spot_revocation_rate_per_hr: float = 0.0,
    spot_waste_per_rev_hr: float = 0.10,
    egress_cost_per_gb: float = 0.0,
    resource_hr_tariff: float = 1.0,
    # --- Assumption 2: Cloud heterogeneity & data-size WAN transfer ---
    cloud_speed_mult_arr: Optional[np.ndarray] = None,
    wan_bw_gbps: float = 0.0,
    base_data_gb: float = 0.0,
    data_gb_per_gpu_hr: float = 0.0,
    static_data_delay_hr: float = 0.0,
    hetero_aware: bool = False,
    # --- Assumption 3: User fairness, priority & SLA ---
    user_ids: Optional[List[str]] = None,
    priority_mask: Optional[np.ndarray] = None,
    sla_mult: float = 1.5,
    max_wait_high_prio_hr: Optional[float] = None,
    user_wait_cap_mult: Optional[float] = None,
    # --- Assumption 5: Infrastructure node faults & stragglers ---
    node_mtbf_hr: float = 0.0,
    node_mttr_hr: float = 0.0,
    straggler_prob: float = 0.0,
    straggler_mult: float = 2.0,
    fault_seed: int = 2026,
) -> Dict[str, Any]:
    """Run Starburst event-loop simulation with realistic cloud/infra/fairness extensions."""
    has_realism_ext = any(
        [
            preempt_bw_gbps > 0.0,
            max_cloud_gpus > 0,
            price_fn is not None,
            spot_revocation_rate_per_hr > 0.0,
            egress_cost_per_gb > 0.0,
            cloud_speed_mult_arr is not None,
            wan_bw_gbps > 0.0,
            static_data_delay_hr > 0.0,
            hetero_aware,
            priority_mask is not None,
            max_wait_high_prio_hr is not None,
            user_wait_cap_mult is not None,
            node_mtbf_hr > 0.0,
            straggler_prob > 0.0,
        ]
    )

    if not has_realism_ext:
        return run_hybrid_star_sim(
            jobs=jobs,
            cluster_size=cluster_size,
            beta=beta,
            init_alpha=init_alpha,
            preempt_cloud_ratio=preempt_cloud_ratio,
            long_job_thres=long_job_thres,
            preempt_overhead_hr=preempt_overhead_hr,
            preempt_overhead_per_gpu_hr=preempt_overhead_per_gpu_hr,
            cost_gate_threshold=cost_gate_threshold,
            non_preemptible_mask=non_preemptible_mask,
            include_first_cloud_seg_on_retimeout=include_first_cloud_seg_on_retimeout,
            vm_discrete_rounding=vm_discrete_rounding,
            cloud_boot_delay_hr=cloud_boot_delay_hr,
            symmetric_warmup_cohort=symmetric_warmup_cohort,
            warmup_jobs=warmup_jobs,
            gpus_per_node=gpus_per_node,
            cpus_per_node=cpus_per_node,
        )

    sort_func = utils.generate_sorting_function("fifo")
    jobs = copy.deepcopy(jobs)
    rng = np.random.default_rng(fault_seed)

    # Generate reproducible per-job straggler & Spot revocation realizations (never exposed before run)
    n_jobs_init = len(jobs)
    if straggler_prob > 0.0:
        straggler_flags = rng.random(n_jobs_init) < float(straggler_prob)
    else:
        straggler_flags = np.zeros(n_jobs_init, dtype=bool)
    spot_draws = rng.random(n_jobs_init)
    spot_draws2 = rng.random(n_jobs_init)

    if non_preemptible_mask is not None:
        np_mask = np.asarray(non_preemptible_mask, dtype=bool)
        if len(np_mask) != n_jobs_init:
            raise ValueError("non_preemptible_mask length mismatch")
    else:
        np_mask = None

    if priority_mask is not None:
        hp_mask = np.asarray(priority_mask, dtype=bool)
        if len(hp_mask) != n_jobs_init:
            raise ValueError("priority_mask length mismatch")
    else:
        hp_mask = None

    for pos, j in enumerate(jobs):
        idx_l = j.idx if 0 <= j.idx < n_jobs_init else pos
        j.orig_idx = pos
        j.orig_arrival = j.arrival
        j.orig_runtime = j.runtime
        j.non_preemptible = bool(np_mask[idx_l]) if np_mask is not None else False
        j.is_high_prio = bool(hp_mask[idx_l]) if hp_mask is not None else False
        j.user_id = str(user_ids[idx_l]) if user_ids is not None else f"u_{idx_l % 20}"
        j.cloud_speed_mult = float(cloud_speed_mult_arr[idx_l]) if cloud_speed_mult_arr is not None else 1.0
        j.data_gb = float(base_data_gb + data_gb_per_gpu_hr * j.resources["GPUs"] * j.runtime)
        j.was_profiled = False
        j.prof_hr = 0.0
        j.preempt_overhead_hr = 0.0
        j.cloud_launches = 0
        j.cloud_quota_wait_hr = 0.0
        j.cloud_stockout = 0
        j.wan_transfer_hr = 0.0
        j.spot_revocations = 0
        j.fault_restarts = 0
        j.is_straggler = int(bool(straggler_flags[idx_l]))
        j.spot_u = float(spot_draws[idx_l])
        j.spot_u2 = float(spot_draws2[idx_l])
        j.base_rate_per_hr = float(j.resources["GPUs"] + j.resources["CPUs"] / 53.0)
        j._egress_billed = False
        j._wan_transferred = False
        j._pending_preempt_seg = False
        j.egress_cost = 0.0
        j.market_cloud_cost = 0.0
        j.real_jct_hr = j.runtime

    boot_hr = max(0.0, float(cloud_boot_delay_hr))
    horizon_hr = max((j.arrival for j in jobs), default=0.0) + 50.0
    fault_schedule = _generate_node_faults(cluster_size, horizon_hr, node_mtbf_hr, node_mttr_hr, rng)
    fault_ptr = 0
    # Track currently down node blockers so we never collide
    active_fault_blockers: Dict[int, Job] = {}

    queue: List[Job] = []
    finished_jobs: List[Job] = []

    # Fluid-shared preemption checkpoint transfers & WAN cloud data transfers
    ckpt_xfers: List[List[Any]] = []
    wan_xfers: List[List[Any]] = []
    cloud_pending: List[Job] = []
    cloud_active_heap: List[Tuple[float, int, int, bool, Job]] = []  # (finish_t, eff_gpus, seq, is_seg1, job)
    cloud_heap_seq = 0
    used_cloud_gpus = 0

    def _eff_cloud_gpus(cj: Job) -> int:
        raw_g = round_vm_gpus(cj.resources["GPUs"]) if vm_discrete_rounding else int(cj.resources["GPUs"])
        if max_cloud_gpus > 0:
            return min(int(max_cloud_gpus), int(raw_g))
        return int(raw_g)

    # Causal per-user rolling inflation tracker (completed jobs only)
    user_done_jct: Dict[str, float] = defaultdict(float)
    user_done_rt: Dict[str, float] = defaultdict(float)

    cluster = Cluster(
        num_nodes=int(cluster_size),
        num_gpus_per_node=int(gpus_per_node),
        num_cpus_per_node=int(cpus_per_node),
        backfill=False,
        binpack="first-fit",
    )

    def _finish_cloud_job(cj: Job, t_done: float) -> None:
        finished_jobs.append(cj)
        if not has_realism_ext:
            return
        real_jct = t_done - cj.orig_arrival
        cj.real_jct_hr = real_jct
        user_done_jct[cj.user_id] += real_jct
        user_done_rt[cj.user_id] += cj.orig_runtime

    def _admit_to_cloud(cj: Job, t_cur: float, is_preempt_seg: bool = False) -> None:
        nonlocal used_cloud_gpus
        eff_g = _eff_cloud_gpus(cj)
        cj.cloud_quota_wait_hr += max(0.0, t_cur - cj.cloud_req_t)
        used_cloud_gpus += eff_g

        # Cloud compute speed multiplier (+ straggler if unrealized locally)
        comp_base = float(long_job_thres) if is_preempt_seg else float(cj.runtime)
        c_rt = comp_base * cj.cloud_speed_mult
        if cj.is_straggler and not getattr(cj, "_straggler_applied", False):
            c_rt *= float(straggler_mult)
            cj._straggler_applied = True

        # Spot revocations while executing on cloud (Poisson expected count = rate * c_rt)
        n_rev = 0
        rev_waste_hr = 0.0
        u_rev = cj.spot_u if is_preempt_seg or cj.cloud_launches <= 1 else cj.spot_u2
        if spot_revocation_rate_per_hr > 0.0 and not getattr(cj, "non_preemptible", False):
            lam = spot_revocation_rate_per_hr * c_rt
            p0 = math.exp(-lam)
            p1 = p0 * lam
            if u_rev > p0 + p1:
                n_rev = 2
            elif u_rev > p0:
                n_rev = 1
            if n_rev > 0:
                rev_waste_hr = n_rev * (float(spot_waste_per_rev_hr) + boot_hr)
        cj.spot_revocations += n_rev

        p_mult = float(price_fn(t_cur)) if price_fn is not None else 1.0
        # WAN data transfer delay on first cloud hop: fluid-shared WAN or static delay
        if wan_bw_gbps > 0.0 and cj.data_gb > 0.0 and (not getattr(cj, "_wan_transferred", False)):
            cj.cloud_comp_dur_hr = c_rt + boot_hr + rev_waste_hr
            cj.cloud_c_rt = c_rt
            cj.cloud_p_mult = p_mult
            cj.cloud_is_seg1 = bool(is_preempt_seg)
            cj.cloud_eff_g = eff_g
            cj.wan_start_t = t_cur
            wan_xfers.append([cj.data_gb, cj])
            return

        wan_hr = 0.0 if getattr(cj, "_wan_transferred", False) else float(static_data_delay_hr)
        cj.wan_transfer_hr += wan_hr
        cj._wan_transferred = True
        tot_cloud_span = c_rt + boot_hr + wan_hr + rev_waste_hr
        _compute_and_push_cloud(
            cj, t_cur, tot_cloud_span, eff_g, p_mult, c_rt, wan_hr + boot_hr + rev_waste_hr, is_seg1=is_preempt_seg
        )

    def _compute_and_push_cloud(
        cj: Job,
        t_cur: float,
        tot_span: float,
        eff_g: int,
        p_mult: float,
        comp_rt: float,
        ovh_span: float,
        is_seg1: bool = False,
    ) -> None:
        nonlocal cloud_heap_seq
        raw_w = float(getattr(cj, "base_rate_per_hr", cj.resources["GPUs"] + cj.resources["CPUs"] / 53.0))
        rnd_w = (round_vm_gpus(cj.resources["GPUs"]) if vm_discrete_rounding else cj.resources["GPUs"]) + cj.resources["CPUs"] / 53.0
        if raw_w <= 0.0:
            rnd_w = 0.0
        billed_hr = comp_rt + ovh_span
        m_cost = rnd_w * billed_hr * p_mult * float(resource_hr_tariff)
        egress = (float(egress_cost_per_gb) * cj.data_gb) if (not getattr(cj, "_egress_billed", False)) else 0.0
        if egress > 0.0:
            cj._egress_billed = True
            cj.egress_cost += egress
        cj.seg1_p_mult = p_mult if is_seg1 else getattr(cj, "seg1_p_mult", p_mult)
        cj.market_cloud_cost += m_cost + egress
        t_finish = t_cur + tot_span
        cloud_heap_seq += 1
        heapq.heappush(cloud_active_heap, (t_finish, eff_g, cloud_heap_seq, bool(is_seg1), cj))

    def _start_ckpt_or_reenter(cj: Job, t_done: float) -> None:
        cj.preempt_cloud = True
        cj.start = None
        cj.deadline = None
        cj.state = None
        ckpt_sz = float(ckpt_gb_per_gpu) * cj.resources["GPUs"]
        if preempt_bw_gbps > 0.0 and ckpt_sz > 0.0:
            cj.ckpt_start_t = t_done
            cj.ckpt_timeout_t = t_done
            ckpt_xfers.append([ckpt_sz, cj])
            return
        job_ovh_hr = max(
            0.0,
            float(preempt_overhead_hr) + float(preempt_overhead_per_gpu_hr) * cj.resources["GPUs"],
        ) + float(preempt_ctrl_hr)
        cj.preempt_overhead_hr = job_ovh_hr
        rnd_w = (round_vm_gpus(cj.resources["GPUs"]) if vm_discrete_rounding else cj.resources["GPUs"]) + cj.resources["CPUs"] / 53.0
        cj.market_cloud_cost += rnd_w * job_ovh_hr * float(getattr(cj, "seg1_p_mult", 1.0)) * float(resource_hr_tariff)
        cj.new_arrival = t_done + job_ovh_hr
        _insert_job_sorted(cj, cj.new_arrival)

    def _insert_job_sorted(j_obj: Job, t_entry: float) -> None:
        pos = 0
        for obj in jobs:
            obj_arr = obj.new_arrival if obj.preempt_cloud else obj.arrival
            if obj_arr > t_entry:
                break
            pos += 1
        jobs.insert(pos, j_obj)

    t = 0.0
    t_prev = 0.0

    while len(jobs) > 0 or len(queue) > 0 or cluster.active_jobs or ckpt_xfers or wan_xfers or cloud_pending or cloud_active_heap:
        dt = max(0.0, t - t_prev)
        t_prev = t

        # 0a. Advance fluid-shared checkpoint transfers (started after cloud segment-1 completes)
        if ckpt_xfers and dt > 0.0:
            ckpt_xfers, done_ckpts = _advance_transfers(ckpt_xfers, dt, preempt_bw_gbps)
            for cj in done_ckpts:
                actual_ovh = max(0.0, t - cj.ckpt_start_t) + float(preempt_ctrl_hr)
                cj.preempt_overhead_hr = actual_ovh
                rnd_w = (round_vm_gpus(cj.resources["GPUs"]) if vm_discrete_rounding else cj.resources["GPUs"]) + cj.resources["CPUs"] / 53.0
                cj.market_cloud_cost += rnd_w * actual_ovh * float(getattr(cj, "seg1_p_mult", 1.0)) * float(resource_hr_tariff)
                cj.new_arrival = t + float(preempt_ctrl_hr)
                _insert_job_sorted(cj, cj.new_arrival)

        # 0b. Advance fluid-shared WAN data transfers for cloud bursts (schedule compute ONLY — do NOT add wan_hr again)
        if wan_xfers and dt > 0.0:
            wan_xfers, done_wans = _advance_transfers(wan_xfers, dt, wan_bw_gbps)
            for cj in done_wans:
                wan_hr = max(0.0, t - cj.wan_start_t)
                cj.wan_transfer_hr += wan_hr
                cj._wan_transferred = True
                eff_g = int(getattr(cj, "cloud_eff_g", _eff_cloud_gpus(cj)))
                c_rt = float(getattr(cj, "cloud_c_rt", cj.runtime * cj.cloud_speed_mult))
                ovh = cj.cloud_comp_dur_hr - c_rt
                _compute_and_push_cloud(
                    cj,
                    t,
                    cj.cloud_comp_dur_hr,
                    eff_g,
                    cj.cloud_p_mult,
                    c_rt,
                    ovh + wan_hr,
                    is_seg1=bool(getattr(cj, "cloud_is_seg1", False)),
                )

        # 0c. Clear finished cloud executions (and release cloud GPU quota!)
        while cloud_active_heap and cloud_active_heap[0][0] <= t + 1e-12:
            t_done, eff_g, _, is_seg1, cj = heapq.heappop(cloud_active_heap)
            used_cloud_gpus = max(0, used_cloud_gpus - eff_g)
            if is_seg1:
                _start_ckpt_or_reenter(cj, t_done)
            else:
                _finish_cloud_job(cj, t_done)

        # 0d. Admit cloud-pending jobs if quota freed
        if cloud_pending:
            still_wait: List[Job] = []
            for cj in cloud_pending:
                eff_g = _eff_cloud_gpus(cj)
                if max_cloud_gpus <= 0 or used_cloud_gpus + eff_g <= max_cloud_gpus:
                    _admit_to_cloud(cj, t, is_preempt_seg=bool(getattr(cj, "_pending_preempt_seg", False)))
                else:
                    still_wait.append(cj)
            cloud_pending = still_wait

        # 0e. Clear finished local cluster jobs & expired fault blockers
        # Remove fault blockers first if t >= recover_t (handled naturally by cluster.try_clear via blocker.runtime!)
        completed_jobs = cluster.try_clear(t)
        for cj in completed_jobs:
            if getattr(cj, "_is_fault_blocker", False):
                active_fault_blockers.pop(int(cj._fault_node), None)
                continue
            finished_jobs.append(cj)
            if has_realism_ext:
                real_jct = t - cj.orig_arrival
                cj.real_jct_hr = real_jct
                user_done_jct[cj.user_id] += real_jct
                user_done_rt[cj.user_id] += cj.orig_runtime

        # 0f. Trigger scheduled local node outages (causal infrastructure failures)
        while fault_ptr < len(fault_schedule) and fault_schedule[fault_ptr][0] <= t + 1e-12:
            t_down, f_node, t_up = fault_schedule[fault_ptr]
            fault_ptr += 1
            if f_node in active_fault_blockers or (not jobs and not queue and not cluster.active_jobs):
                continue
            # Evict any real job currently using f_node back to job arrival queue with checkpoint waste
            evict_ids = [
                aj_id for aj_id, aj in cluster.active_jobs.items()
                if (not getattr(aj, "_is_fault_blocker", False)) and (f_node in aj.allocated_gpus)
            ]
            for aj_id in evict_ids:
                aj = cluster.active_jobs.pop(aj_id)
                aj_cpu_pn = aj.num_cpus / aj.nodes
                for n_idx, gpu_list in aj.allocated_gpus.items():
                    nd = cluster.nodes[n_idx]
                    for gid in gpu_list:
                        nd.gpu_dict[gid] = None
                    nd.free_gpus += len(gpu_list)
                    nd.free_cpus += aj_cpu_pn
                aj.allocated_gpus = {}
                elapsed = max(0.0, t - aj.start)
                # Keep at least 10% or 1 minute remaining + 5-min recovery restart penalty
                rem = max(min(aj.runtime, 60.0 / 3600.0), aj.runtime - elapsed + 0.08)
                aj.fault_restarts += 1
                aj.preempt_cloud = False  # re-enter normal local queue cleanly
                aj.runtime = rem
                aj.start = None
                aj.deadline = None
                aj.state = None
                aj.arrival = t + 0.05
                aj.new_arrival = aj.arrival
                _insert_job_sorted(aj, aj.arrival)

            # Place synthetic node blocker occupying all GPUs & CPUs on f_node until t_up
            nd_obj = cluster.nodes[f_node]
            free_g_ids = [idx for idx, owner in nd_obj.gpu_dict.items() if owner is None]
            if free_g_ids:
                blocker = Job(
                    idx=-100000 - fault_ptr,
                    arrival=t,
                    runtime=max(1e-4, t_up - t),
                    resources={"GPUs": len(free_g_ids), "CPUs": nd_obj.free_cpus},
                    nodes=1,
                )
                blocker._is_fault_blocker = True
                blocker._fault_node = f_node
                blocker.start = t
                blocker.state = "FAULT-BLOCKER"
                for gid in free_g_ids:
                    nd_obj.gpu_dict[gid] = blocker
                blocker.allocated_gpus[f_node] = list(free_g_ids)
                nd_obj.free_gpus = 0
                nd_obj.free_cpus = 0
                cluster.active_jobs[blocker.idx] = blocker
                active_fault_blockers[f_node] = blocker

        # 1. Check expired waiting deadlines in local queue -> burst to cloud or trigger preemption
        i = 0
        while i < len(queue):
            job = queue[i]
            if t > job.deadline - job.runtime + 1e-11:
                raise ValueError(f"Job {job.idx} timed out: {t} > {job.deadline - job.runtime}")
            elif t >= job.deadline - job.runtime - 1e-11:
                queue.remove(job)
                job.state = "TIMEOUT-CLOUD"
                job.start = t
                job.cloud_launches += 1
                can_preempt = (
                    preempt_cloud_ratio > 0
                    and (not job.preempt_cloud)
                    and (not getattr(job, "non_preemptible", False))
                    and (job.runtime > long_job_thres)
                )
                if can_preempt:
                    job._pending_preempt_seg = True
                else:
                    job._pending_preempt_seg = False
                job.cloud_req_t = t
                eff_g = _eff_cloud_gpus(job)
                if max_cloud_gpus > 0 and used_cloud_gpus + eff_g > max_cloud_gpus:
                    job.cloud_stockout += 1
                    cloud_pending.append(job)
                else:
                    _admit_to_cloud(job, t, is_preempt_seg=can_preempt)
            else:
                i += 1

        # 2. Admit arriving jobs (first arrivals & preempted re-entries)
        i = 0
        while i < len(jobs):
            job = jobs[i]
            cur_arr = job.new_arrival if job.preempt_cloud else job.arrival
            if cur_arr < t - 1e-11:
                raise ValueError(f"Missed arrival for job {job.idx}: {cur_arr} < {t}")
            elif cur_arr <= t + 1e-11:
                jobs.remove(job)
                if job.preempt_cloud:
                    arrival = job.new_arrival
                    raw_wait = max(0.0, beta * job.resources["GPUs"] - long_job_thres)
                    waiting_time = preempt_cloud_ratio * raw_wait
                    if job.is_high_prio and max_wait_high_prio_hr is not None:
                        waiting_time = min(waiting_time, float(max_wait_high_prio_hr))
                else:
                    arrival = job.arrival
                    pred_rt = float(getattr(job, "pred_runtime", job.runtime))
                    est_cost = (job.resources["GPUs"] + job.resources["CPUs"] / 53.0) * pred_rt
                    alpha_eff = float(init_alpha)
                    if price_fn is not None and price_aware_beta != 0.0:
                        p_now = float(price_fn(t))
                        alpha_eff *= max(0.25, min(4.0, p_now ** float(price_aware_beta)))
                    if hetero_aware:
                        # Strictly causal: estimate data volume from causal pred_rt, NEVER future job.data_gb
                        pred_data_gb = float(base_data_gb + data_gb_per_gpu_hr * job.resources["GPUs"] * pred_rt)
                        data_penalty = (pred_data_gb * 8.0 / max(wan_bw_gbps, 1.0) / 3600.0) * job.resources["GPUs"] if wan_bw_gbps > 0 else 0.0
                        est_cost = est_cost * job.cloud_speed_mult + data_penalty
                    if alpha_eff > 0.0 and pred_rt > long_job_thres and est_cost >= cost_gate_threshold:
                        waiting_time = max(0.0, alpha_eff * est_cost)
                    else:
                        waiting_time = 0.0

                    # Fairness & High-priority SLA wait caps (purely causal)
                    if job.is_high_prio and max_wait_high_prio_hr is not None:
                        waiting_time = min(waiting_time, float(max_wait_high_prio_hr))
                    if user_wait_cap_mult is not None and user_done_rt.get(job.user_id, 0.0) > 0.0:
                        u_inf = user_done_jct[job.user_id] / user_done_rt[job.user_id]
                        if u_inf > float(user_wait_cap_mult):
                            waiting_time *= max(0.1, float(user_wait_cap_mult) / u_inf)

                job._base_arr = float(arrival)
                job._orig_wait = float(waiting_time)
                job.set_deadline(deadline=arrival + job.runtime + waiting_time)
                queue.append(job)
            else:
                break

        queue.sort(key=sort_func)

        # 3. Try bin-packing queued jobs onto local cluster (priority high-prio first only if enabled)
        i = 0
        while i < len(queue):
            job = queue[i]
            # Wait: temporarily skip local cluster ONLY if max_wait_high_prio_hr? No, everyone wants local!
            can_fit, _ = cluster.try_fit_v2(t, job)
            if can_fit:
                queue.remove(job)
                if job.is_straggler and not getattr(job, "_straggler_applied", False):
                    job.runtime *= float(straggler_mult)
                    job._straggler_applied = True
            else:
                i += 1

        # 4. Compute exact next event timestamp
        next_time_list = [job.start + job.runtime for _, job in cluster.active_jobs.items()]
        if len(jobs) > 0:
            cur_job = jobs[0]
            next_time_list.append(cur_job.new_arrival if cur_job.preempt_cloud else cur_job.arrival)
        for q in queue:
            next_time_list.append(q.deadline - q.runtime)
        t_ck = _next_transfer_time(ckpt_xfers, t, preempt_bw_gbps)
        if t_ck is not None:
            next_time_list.append(t_ck)
        t_wn = _next_transfer_time(wan_xfers, t, wan_bw_gbps)
        if t_wn is not None:
            next_time_list.append(t_wn)
        if cloud_active_heap:
            next_time_list.append(cloud_active_heap[0][0])
        if fault_ptr < len(fault_schedule) and (jobs or queue or cluster.active_jobs):
            next_time_list.append(fault_schedule[fault_ptr][0])

        if not next_time_list:
            break
        nxt = min(next_time_list)
        if nxt < t and abs(nxt - t) > 1e-6:
            raise ValueError(f"Simulator went back in time: {t} -> {nxt}")
        t = max(t, nxt)

    end_sim_jobs = cluster.try_clear(1e12)
    real_left = [j for j in end_sim_jobs if not getattr(j, "_is_fault_blocker", False)]
    assert len(real_left) == 0 and len(jobs) == 0 and len(queue) == 0 and not ckpt_xfers and not wan_xfers and not cloud_pending and not cloud_active_heap
    finished_jobs.sort(key=lambda x: x.idx)

    res = _summarize_finished_jobs(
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
    if has_realism_ext:
        ext = _compute_extended_metrics(
            finished_jobs=finished_jobs,
            warmup_jobs=warmup_jobs,
            symmetric_warmup_cohort=symmetric_warmup_cohort,
            sla_mult=sla_mult,
            priority_mask=hp_mask,
        )
        res["summary_stats"].update(ext)
        # Keep true market cost & realized JCT cleanly exposed
        res["summary_stats"]["total_market_cost"] = ext["market_cloud_cost"]
        res["summary_stats"]["avg_real_jct"] = ext["mean_jct_real_hr"]
        res["summary_stats"]["p95_real_jct"] = ext["p95_jct_hr"]
        res["summary_stats"]["p99_real_jct"] = ext["p99_jct_real_hr"]
    return res


def run_overload_safe_pi_sim(
    jobs: List[Job],
    cluster_size: int = 64,
    target_jct_inc: float = 0.05,
    init_alpha: float = 0.04,
    kp: float = 4.0,
    ki: float = 0.5,
    k_ff_queue: float = 6.0,
    brake_power: float = 2.0,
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
    """Run causal Guardrail Feed-Forward PI controller preventing s > 1.4 overload overshoot.

    Strictly causal inputs only:
      1. Completed-job window ratio rho_t = sum(wait) / sum(orig_runtime)
      2. Real-time queue pressure q_pressure(t) = (sum_{q in queue} (t - q.orig_arrival)) / (max(1, n_done) * avg_rt_causal)
         and instantaneous queue-age excess over target_jct_inc
      3. Causal submission-time predicted load s_hat(t) over recent arrival horizon (never touches future true runtimes!)
      4. Asymmetric anti-windup clamping integral error during overload braking.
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
    # Rolling recent submission stream (arrival_t, gpu_num * pred_rt) for causal load estimation s_hat(t)
    recent_subs: Deque[Tuple[float, float]] = deque(maxlen=300)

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
    cap_gpus = float(cluster_size * gpus_per_node)

    def _causal_queue_brake(cur_t: float) -> Tuple[float, float]:
        # Strictly causal: uses only current queue entry times t - q.orig_arrival and completed_window avg runtime
        if len(completed_window) < 10 or not queue:
            # Cold-start guardrail before enough completions: cap by arrival load s_hat
            est_s = 0.0
            if len(recent_subs) >= 30:
                dt_span = max(0.25, recent_subs[-1][0] - recent_subs[0][0])
                est_s = sum(d for _, d in recent_subs) / (cap_gpus * dt_span)
            cold_brake = math.exp(-float(brake_power) * max(0.0, est_s - 1.0))
            return cold_brake, 0.0

        sum_w_done = sum(w for w, _ in completed_window)
        sum_r_done = sum(r for _, r in completed_window)
        avg_r_done = sum_r_done / len(completed_window)
        inflight_wait_q = sum(max(0.0, cur_t - q.orig_arrival) for q in queue)
        # Amortize active backlog wait across rolling completed work + current queued jobs
        denom = max(sum_r_done + len(queue) * avg_r_done, 1e-6)
        backlog_ratio = (sum_w_done + inflight_wait_q) / denom
        mean_q_age_ratio = (inflight_wait_q / len(queue)) / max(avg_r_done, 1e-6)

        est_s = 0.0
        if len(recent_subs) >= 30:
            dt_span = max(0.25, recent_subs[-1][0] - recent_subs[0][0])
            est_s = sum(d for _, d in recent_subs) / (cap_gpus * dt_span)

        # Trigger strong exponential feed-forward brake whenever backlog, queue age, or s_hat > target
        excess = max(
            0.0,
            backlog_ratio - float(target_jct_inc) * 0.85,
            0.35 * (mean_q_age_ratio - float(target_jct_inc) * 1.5),
            0.25 * max(0.0, est_s - 1.05),
        )
        brake = math.exp(-float(k_ff_queue) * excess)
        return float(max(0.02, min(1.0, brake))), float(backlog_ratio)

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
            brake_now, b_ratio = _causal_queue_brake(t)
            # Track effective inflation including current queue pressure
            eff_rho = max(rho_t, 0.7 * b_ratio)
            # Aim slightly below hard cap (85% of target) so random load spikes keep headroom
            setpoint = float(target_jct_inc) * 0.85
            err = setpoint - eff_rho
            # Asymmetric anti-windup: decay integral quickly under overshoot or braking
            if err < 0.0 or brake_now < 0.85:
                integral_err = float(np.clip(min(integral_err, 0.0) + 1.5 * err, -0.6, 0.25))
            else:
                integral_err = float(np.clip(integral_err + err, -0.6, 0.25))
            step_gain = (1.5 * kp if err < 0.0 else kp) * err + ki * integral_err
            alpha_t = float(np.clip(alpha_t * math.exp(step_gain), alpha_min, alpha_max))
            if brake_now < 0.70 and queue:
                # Causal deadline tightening during acute overload spike so queued jobs do not sit on stale waits
                for q in queue:
                    base_arr = float(getattr(q, "_base_arr", q.orig_arrival))
                    orig_w = float(getattr(q, "_orig_wait", max(0.0, q.deadline - base_arr - q.runtime)))
                    tight_dl = max(t + q.runtime, min(q.deadline, base_arr + q.runtime + brake_now * orig_w))
                    q.set_deadline(deadline=tight_dl)
            completions_since_update = 0
            controller_trace.append(
                {
                    "t": float(t),
                    "alpha_t": alpha_t,
                    "alpha_eff": alpha_t * brake_now,
                    "brake": brake_now,
                    "rho_t": rho_t,
                    "eff_rho": eff_rho,
                    "err": err,
                    "completed_count": float(total_completions),
                }
            )

        i = 0
        while i < len(queue):
            job = queue[i]
            if t > job.deadline - job.runtime + 1e-11:
                raise ValueError(f"Job {job.idx} timed out: {t} > {job.deadline}")
            elif t >= job.deadline - job.runtime - 1e-11:
                queue.remove(job)
                job.state = "TIMEOUT-CLOUD"
                job.start = t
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
                        float(preempt_overhead_hr) + float(preempt_overhead_per_gpu_hr) * job.resources["GPUs"],
                    )
                    job.preempt_overhead_hr = job_ovh_hr
                    job.new_arrival = t + long_job_thres + job_ovh_hr
                    job.start = None
                    job.deadline = None
                    job.state = None
                    pos = 0
                    for obj in jobs:
                        obj_arr = obj.new_arrival if obj.preempt_cloud else obj.arrival
                        if obj_arr > job.new_arrival:
                            break
                        pos += 1
                    jobs.insert(pos, job)
                    continue
                finished_jobs.append(job)
                heapq.heappush(
                    cloud_comp_heap,
                    (float(t + job.runtime), float(job.start - job.orig_arrival), float(job.orig_runtime)),
                )
            else:
                i += 1

        i = 0
        while i < len(jobs):
            job = jobs[i]
            cur_arr = job.new_arrival if job.preempt_cloud else job.arrival
            if cur_arr < t - 1e-11:
                raise ValueError("Should not have entered here!")
            elif cur_arr <= t + 1e-11:
                jobs.remove(job)
                brake_now, _ = _causal_queue_brake(t)
                alpha_eff = max(alpha_min, alpha_t * brake_now)
                if job.preempt_cloud:
                    arrival = job.new_arrival
                    raw_wait = max(0.0, alpha_eff * job.resources["GPUs"] - long_job_thres)
                    waiting_time = preempt_cloud_ratio * raw_wait
                else:
                    arrival = job.arrival
                    if not hasattr(job, "pred_runtime"):
                        raise AttributeError(f"Job {job.idx} missing explicit pred_runtime")
                    pred_rt = float(job.pred_runtime)
                    recent_subs.append((float(arrival), float(job.resources["GPUs"]) * pred_rt))
                    est_cost = (job.resources["GPUs"] + job.resources["CPUs"] / 53.0) * pred_rt
                    if mode == "selective_hybrid":
                        if init_ratio > 0.0 and pred_rt > long_job_thres and est_cost >= cost_gate_threshold:
                            waiting_time = max(0.0, init_ratio * alpha_eff * est_cost)
                        else:
                            waiting_time = 0.0
                    else:
                        waiting_time = max(0.0, alpha_eff * est_cost)
                job._base_arr = float(arrival)
                job._orig_wait = float(waiting_time)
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
        for q in queue:
            next_time_list.append(q.deadline - q.runtime)
        if cloud_comp_heap and (len(jobs) > 0 or len(queue) > 0 or cluster.active_jobs):
            next_time_list.append(cloud_comp_heap[0][0])
        if not next_time_list:
            break
        nxt = min(next_time_list)
        if nxt < t and abs(nxt - t) > 1e-6:
            raise ValueError(f"Simulator went back in time: {t} -> {nxt}")
        t = max(t, nxt)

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
    # Attach causal controller telemetry & realized offered load s for defense verification (Audit #9)
    n_tot = len(finished_jobs)
    scored = [
        j for j in finished_jobs
        if not ((j.idx < warmup_jobs or j.idx >= n_tot - warmup_jobs) if symmetric_warmup_cohort else (j.idx < warmup_jobs or j.idx > n_tot - warmup_jobs))
    ]
    if len(scored) >= 2:
        t0_arr = min(j.orig_arrival for j in scored)
        t1_arr = max(j.orig_arrival for j in scored)
        demand_ghr = sum(j.orig_runtime * j.resources["GPUs"] for j in scored)
        offered_load_s = float(demand_ghr / (cap_gpus * max(t1_arr - t0_arr, 1e-6)))
        win_sz = 500
        win_ratios: List[float] = []
        for s_idx in range(0, max(1, len(scored) - win_sz + 1), max(1, win_sz // 2)):
            sl = scored[s_idx : s_idx + win_sz]
            if len(sl) < 100:
                continue
            w_s = sum(max(0.0, float(j.start - j.orig_arrival)) for j in sl)
            r_s = sum(float(j.orig_runtime) for j in sl)
            win_ratios.append(100.0 * w_s / max(r_s, 1e-6))
        max_win_wait_pct = float(max(win_ratios)) if win_ratios else 0.0
    else:
        offered_load_s = 0.0
        max_win_wait_pct = 0.0

    brakes = [tr["brake"] for tr in controller_trace]
    res["summary_stats"]["offered_load_s"] = offered_load_s
    res["summary_stats"]["max_win_wait_pct"] = max_win_wait_pct
    res["summary_stats"]["mean_brake"] = float(np.mean(brakes)) if brakes else 1.0
    res["summary_stats"]["min_brake"] = float(np.min(brakes)) if brakes else 1.0
    res["summary_stats"]["pct_braked"] = float(100.0 * np.mean([b < 0.99 for b in brakes])) if brakes else 0.0
    res["controller_trace"] = controller_trace
    return res
