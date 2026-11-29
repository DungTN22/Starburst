"""Strictly causal data loading and online feature extraction for Helios Venus splits."""

from __future__ import annotations

import bisect
import heapq
import math
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

_SRC_DIR = Path(__file__).resolve().parents[1]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from core.paths import HELIOS_SPLITS_DIR, RESULTS_DIR  # noqa: E402
SHRINKAGE_MS = (3, 5, 10, 20)
DEFAULT_PRIOR_SEC = 300.0
DEFAULT_PRIOR_LOG = math.log1p(DEFAULT_PRIOR_SEC)

STATIC_NUM_FEATURES = [
    "gpu_num",
    "cpu_num",
    "node_num",
    "gpus_per_node_req",
    "cpus_per_node_req",
    "cpu_per_gpu",
    "resource_weight",
    "log1p_gpu",
    "log1p_cpu",
    "hour_sin",
    "hour_cos",
    "dow_sin",
    "dow_cos",
    "is_weekend",
]

CAUSAL_NUM_FEATURES = [
    "user_count",
    "user_log_mean",
    "user_log_std",
    "user_mean_sec",
    "user_median_sec",
    "user_p75_sec",
    "user_p90_sec",
    "user_long15m_rate",
    "user_long1h_rate",
    "user_recent5_log_mean",
    "user_recent20_log_mean",
    "user_recency_hr",
    "vc_count",
    "vc_log_mean",
    "vc_mean_sec",
    "vc_median_sec",
    "vc_p75_sec",
    "vc_long15m_rate",
    "ugpu_count",
    "ugpu_log_mean",
    "ugpu_mean_sec",
    "ugpu_median_sec",
    "vcgpu_count",
    "vcgpu_log_mean",
    "vcgpu_mean_sec",
    "vcgpu_median_sec",
    "global_count",
    "global_log_mean",
    "global_mean_sec",
    "global_median_sec",
    "user_eb_log_mean",
    "vc_eb_log_mean",
    "ugpu_eb_log_mean",
    "vcgpu_eb_log_mean",
]

CAT_FEATURES = ["user", "vc"]
ALL_MODEL_FEATURES = CAT_FEATURES + STATIC_NUM_FEATURES + CAUSAL_NUM_FEATURES


class TwoHeapMedian:
    """Maintain exact median in O(log N) per insertion."""

    def __init__(self) -> None:
        self.low: List[float] = []  # max-heap (negated)
        self.high: List[float] = []  # min-heap

    def add(self, value: float) -> None:
        if not self.low or value <= -self.low[0]:
            heapq.heappush(self.low, -value)
        else:
            heapq.heappush(self.high, value)
        if len(self.low) > len(self.high) + 1:
            heapq.heappush(self.high, -heapq.heappop(self.low))
        elif len(self.high) > len(self.low):
            heapq.heappush(self.low, -heapq.heappop(self.high))

    def median(self, fallback: float) -> float:
        n = len(self.low) + len(self.high)
        if n == 0:
            return fallback
        if len(self.low) > len(self.high):
            return -self.low[0]
        return 0.5 * (-self.low[0] + self.high[0])


class GlobalStats:
    """O(log N) global running statistics."""

    def __init__(self) -> None:
        self.count = 0
        self.sum_sec = 0.0
        self.sum_log = 0.0
        self.median_tracker = TwoHeapMedian()

    def add(self, dur_sec: float, log_dur: float) -> None:
        self.count += 1
        self.sum_sec += dur_sec
        self.sum_log += log_dur
        self.median_tracker.add(dur_sec)

    def mean_sec(self) -> float:
        return self.sum_sec / self.count if self.count > 0 else DEFAULT_PRIOR_SEC

    def log_mean(self) -> float:
        return self.sum_log / self.count if self.count > 0 else DEFAULT_PRIOR_LOG

    def median_sec(self) -> float:
        return self.median_tracker.median(DEFAULT_PRIOR_SEC)


class GroupStats:
    """Exact online group statistics with sorted runtimes for exact quantiles."""

    def __init__(self, track_quantiles: bool = True, track_recent: bool = False) -> None:
        self.count = 0
        self.sum_sec = 0.0
        self.sum_log = 0.0
        self.sum_log_sq = 0.0
        self.count_gt_900 = 0
        self.count_gt_3600 = 0
        self.last_end_sec = -1.0
        self.sorted_sec: List[float] | None = [] if track_quantiles else None
        self.recent5: deque[float] | None = deque(maxlen=5) if track_recent else None
        self.recent20: deque[float] | None = deque(maxlen=20) if track_recent else None

    def add(self, dur_sec: float, log_dur: float, end_sec: float) -> None:
        self.count += 1
        self.sum_sec += dur_sec
        self.sum_log += log_dur
        self.sum_log_sq += log_dur * log_dur
        if dur_sec > 900.0:
            self.count_gt_900 += 1
        if dur_sec > 3600.0:
            self.count_gt_3600 += 1
        if end_sec > self.last_end_sec:
            self.last_end_sec = end_sec
        if self.sorted_sec is not None:
            bisect.insort(self.sorted_sec, dur_sec)
        if self.recent5 is not None:
            self.recent5.append(log_dur)
        if self.recent20 is not None:
            self.recent20.append(log_dur)

    def quantile(self, q: float, fallback: float) -> float:
        if self.sorted_sec is None or self.count == 0:
            return fallback
        n = self.count
        if n == 1:
            return self.sorted_sec[0]
        pos = q * (n - 1)
        lo = int(math.floor(pos))
        hi = int(math.ceil(pos))
        if lo == hi:
            return self.sorted_sec[lo]
        frac = pos - lo
        return self.sorted_sec[lo] * (1.0 - frac) + self.sorted_sec[hi] * frac

    def median(self, fallback: float) -> float:
        return self.quantile(0.5, fallback)

    def log_mean(self, fallback: float) -> float:
        return self.sum_log / self.count if self.count > 0 else fallback

    def log_std(self, fallback: float = 0.0) -> float:
        if self.count < 2:
            return fallback
        mean = self.sum_log / self.count
        var = max(0.0, self.sum_log_sq / self.count - mean * mean)
        return math.sqrt(var)

    def mean_sec(self, fallback: float) -> float:
        return self.sum_sec / self.count if self.count > 0 else fallback


def load_helios_splits(splits_dir: Path = HELIOS_SPLITS_DIR) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Load train/validation/test splits and verify disjointness and chronological ordering."""
    frames = []
    for split in ("train", "validation", "test"):
        path = splits_dir / split / "cluster_log.csv"
        part = pd.read_csv(path)
        part["split"] = split
        frames.append(part)

    df = pd.concat(frames, ignore_index=True)
    assert len(df) == 65912, f"Expected 65,912 jobs, got {len(df)}"

    train_ids = set(df.loc[df["split"] == "train", "job_id"])
    val_ids = set(df.loc[df["split"] == "validation", "job_id"])
    test_ids = set(df.loc[df["split"] == "test", "job_id"])
    assert len(train_ids & val_ids) == 0
    assert len(train_ids & test_ids) == 0
    assert len(val_ids & test_ids) == 0
    assert len(train_ids) + len(val_ids) + len(test_ids) == len(df)

    df["submit_dt"] = pd.to_datetime(df["submit_time"])
    df["start_dt"] = pd.to_datetime(df["start_time"])
    df["end_dt"] = pd.to_datetime(df["end_time"])

    cut_val = df.loc[df["split"] == "validation", "submit_dt"].min()
    cut_test = df.loc[df["split"] == "test", "submit_dt"].min()

    assert df.loc[df["split"] == "train", "submit_dt"].max() <= cut_val
    assert df.loc[df["split"] == "validation", "submit_dt"].max() <= cut_test

    # Sort deterministically by (submit_dt, job_id) while preserving split assignment
    df = df.sort_values(["submit_dt", "job_id"], kind="mergesort").reset_index(drop=True)

    t0 = df["submit_dt"].min()
    df["submit_sec"] = (df["submit_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["end_sec"] = (df["end_dt"] - t0).dt.total_seconds().astype(np.float64)
    df["duration_sec"] = df["duration"].astype(np.float64)
    df["runtime_hr"] = df["duration_sec"] / 3600.0
    df["resource_weight"] = df["gpu_num"].astype(np.float64) + df["cpu_num"].astype(np.float64) / 53.0
    df["true_cost"] = df["resource_weight"] * df["runtime_hr"]

    val_train_drop = int(((df["split"] == "train") & (df["end_dt"] >= cut_val)).sum())
    test_train_drop = int((df["split"].isin(["train", "validation"]) & (df["end_dt"] >= cut_test)).sum())

    meta = {
        "total_jobs": int(len(df)),
        "train_jobs": int((df["split"] == "train").sum()),
        "val_jobs": int((df["split"] == "validation").sum()),
        "test_jobs": int((df["split"] == "test").sum()),
        "cut_val": str(cut_val),
        "cut_test": str(cut_test),
        "val_train_boundary_dropped": val_train_drop,
        "test_train_boundary_dropped": test_train_drop,
    }
    return df, meta


def extract_causal_features(df: pd.DataFrame) -> pd.DataFrame:
    """Compute strictly causal submission-time features in O(N log N)."""
    n = len(df)
    out = df.copy()

    gpu = out["gpu_num"].to_numpy(dtype=np.float64)
    cpu = out["cpu_num"].to_numpy(dtype=np.float64)
    node = np.maximum(out["node_num"].to_numpy(dtype=np.float64), 1.0)
    out["gpus_per_node_req"] = gpu / node
    out["cpus_per_node_req"] = cpu / node
    out["cpu_per_gpu"] = cpu / np.maximum(gpu, 1.0)
    out["log1p_gpu"] = np.log1p(gpu)
    out["log1p_cpu"] = np.log1p(cpu)

    hour = out["submit_dt"].dt.hour + out["submit_dt"].dt.minute / 60.0
    dow = out["submit_dt"].dt.dayofweek
    out["hour_sin"] = np.sin(2.0 * math.pi * hour / 24.0)
    out["hour_cos"] = np.cos(2.0 * math.pi * hour / 24.0)
    out["dow_sin"] = np.sin(2.0 * math.pi * dow / 7.0)
    out["dow_cos"] = np.cos(2.0 * math.pi * dow / 7.0)
    out["is_weekend"] = (dow >= 5).astype(np.float64)

    cols: Dict[str, np.ndarray] = {
        name: np.empty(n, dtype=np.float64)
        for name in CAUSAL_NUM_FEATURES + ["hist_median_hr"] + [f"hist_mean_hr_m{m}" for m in SHRINKAGE_MS]
    }

    users = out["user"].astype(str).tolist()
    vcs = out["vc"].astype(str).tolist()
    gpus_int = out["gpu_num"].astype(int).tolist()
    submit_secs = out["submit_sec"].to_numpy(dtype=np.float64)
    end_secs = out["end_sec"].to_numpy(dtype=np.float64)
    dur_secs = out["duration_sec"].to_numpy(dtype=np.float64)
    log_durs = np.log1p(dur_secs)

    global_stats = GlobalStats()
    user_stats: Dict[str, GroupStats] = defaultdict(lambda: GroupStats(track_quantiles=True, track_recent=True))
    vc_stats: Dict[str, GroupStats] = defaultdict(lambda: GroupStats(track_quantiles=True, track_recent=False))
    ugpu_stats: Dict[Tuple[str, int], GroupStats] = defaultdict(lambda: GroupStats(track_quantiles=True, track_recent=False))
    vcgpu_stats: Dict[Tuple[str, int], GroupStats] = defaultdict(lambda: GroupStats(track_quantiles=True, track_recent=False))

    completion_heap: List[Tuple[float, int]] = []

    for i in range(n):
        sub_t = float(submit_secs[i])
        # Strictly causal: only jobs with end_time < submit_time_i are visible
        while completion_heap and completion_heap[0][0] < sub_t:
            end_t, k = heapq.heappop(completion_heap)
            dk = float(dur_secs[k])
            lk = float(log_durs[k])
            uk = users[k]
            vk = vcs[k]
            gk = gpus_int[k]
            global_stats.add(dk, lk)
            user_stats[uk].add(dk, lk, end_t)
            vc_stats[vk].add(dk, lk, end_t)
            ugpu_stats[(uk, gk)].add(dk, lk, end_t)
            vcgpu_stats[(vk, gk)].add(dk, lk, end_t)

        u = users[i]
        v = vcs[i]
        g = gpus_int[i]

        g_cnt = float(global_stats.count)
        g_log_mean = global_stats.log_mean()
        g_mean_sec = global_stats.mean_sec()
        g_med_sec = global_stats.median_sec()
        g_long15 = 0.25  # smooth prior before completions exist

        vs = vc_stats.get(v)
        vc_cnt = float(vs.count) if vs else 0.0
        vc_log_mean = vs.log_mean(g_log_mean) if vs else g_log_mean
        vc_mean_sec = vs.mean_sec(g_mean_sec) if vs else g_mean_sec
        vc_med_sec = vs.median(g_med_sec) if vs else g_med_sec
        vc_p75_sec = vs.quantile(0.75, vc_med_sec) if vs and vs.count > 0 else vc_med_sec
        vc_long15 = (vs.count_gt_900 / vs.count) if vs and vs.count > 0 else g_long15

        us = user_stats.get(u)
        u_cnt = float(us.count) if us else 0.0
        u_log_mean = us.log_mean(vc_log_mean) if us else vc_log_mean
        u_log_std = us.log_std(0.0) if us else 0.0
        u_mean_sec = us.mean_sec(vc_mean_sec) if us else vc_mean_sec
        u_med_sec = us.median(vc_med_sec) if us else vc_med_sec
        u_p75_sec = us.quantile(0.75, u_med_sec) if us and us.count > 0 else vc_p75_sec
        u_p90_sec = us.quantile(0.90, u_p75_sec) if us and us.count > 0 else u_p75_sec
        u_long15 = (us.count_gt_900 / us.count) if us and us.count > 0 else vc_long15
        u_long1h = (us.count_gt_3600 / us.count) if us and us.count > 0 else 0.15
        u_rec5 = (sum(us.recent5) / len(us.recent5)) if us and us.recent5 else u_log_mean
        u_rec20 = (sum(us.recent20) / len(us.recent20)) if us and us.recent20 else u_log_mean
        u_recency_hr = ((sub_t - us.last_end_sec) / 3600.0) if us and us.count > 0 else -1.0

        ugs = ugpu_stats.get((u, g))
        ug_cnt = float(ugs.count) if ugs else 0.0
        ug_log_mean = ugs.log_mean(u_log_mean) if ugs else u_log_mean
        ug_mean_sec = ugs.mean_sec(u_mean_sec) if ugs else u_mean_sec
        ug_med_sec = ugs.median(u_med_sec) if ugs else u_med_sec

        vgs = vcgpu_stats.get((v, g))
        vg_cnt = float(vgs.count) if vgs else 0.0
        vg_log_mean = vgs.log_mean(vc_log_mean) if vgs else vc_log_mean
        vg_mean_sec = vgs.mean_sec(vc_mean_sec) if vgs else vc_mean_sec
        vg_med_sec = vgs.median(vc_med_sec) if vgs else vc_med_sec

        # Empirical Bayes shrunk log-means (weight = 5)
        w = 5.0
        vc_eb_log = (vs.sum_log + w * g_log_mean) / (vc_cnt + w) if vs else g_log_mean
        u_eb_log = (us.sum_log + w * vc_eb_log) / (u_cnt + w) if us else vc_eb_log
        vg_eb_log = (vgs.sum_log + w * vc_eb_log) / (vg_cnt + w) if vgs else vc_eb_log
        ug_eb_log = (ugs.sum_log + w * u_eb_log) / (ug_cnt + w) if ugs else u_eb_log

        cols["user_count"][i] = u_cnt
        cols["user_log_mean"][i] = u_log_mean
        cols["user_log_std"][i] = u_log_std
        cols["user_mean_sec"][i] = u_mean_sec
        cols["user_median_sec"][i] = u_med_sec
        cols["user_p75_sec"][i] = u_p75_sec
        cols["user_p90_sec"][i] = u_p90_sec
        cols["user_long15m_rate"][i] = u_long15
        cols["user_long1h_rate"][i] = u_long1h
        cols["user_recent5_log_mean"][i] = u_rec5
        cols["user_recent20_log_mean"][i] = u_rec20
        cols["user_recency_hr"][i] = u_recency_hr

        cols["vc_count"][i] = vc_cnt
        cols["vc_log_mean"][i] = vc_log_mean
        cols["vc_mean_sec"][i] = vc_mean_sec
        cols["vc_median_sec"][i] = vc_med_sec
        cols["vc_p75_sec"][i] = vc_p75_sec
        cols["vc_long15m_rate"][i] = vc_long15

        cols["ugpu_count"][i] = ug_cnt
        cols["ugpu_log_mean"][i] = ug_log_mean
        cols["ugpu_mean_sec"][i] = ug_mean_sec
        cols["ugpu_median_sec"][i] = ug_med_sec

        cols["vcgpu_count"][i] = vg_cnt
        cols["vcgpu_log_mean"][i] = vg_log_mean
        cols["vcgpu_mean_sec"][i] = vg_mean_sec
        cols["vcgpu_median_sec"][i] = vg_med_sec

        cols["global_count"][i] = g_cnt
        cols["global_log_mean"][i] = g_log_mean
        cols["global_mean_sec"][i] = g_mean_sec
        cols["global_median_sec"][i] = g_med_sec

        cols["user_eb_log_mean"][i] = u_eb_log
        cols["vc_eb_log_mean"][i] = vc_eb_log
        cols["ugpu_eb_log_mean"][i] = ug_eb_log
        cols["vcgpu_eb_log_mean"][i] = vg_eb_log

        # Hierarchical shrinkage baseline: hist_median_hr
        if ug_cnt >= 5:
            h_med = ug_med_sec
        elif u_cnt >= 3:
            h_med = u_med_sec
        elif vg_cnt >= 5:
            h_med = vg_med_sec
        elif vc_cnt >= 3:
            h_med = vc_med_sec
        else:
            h_med = g_med_sec
        cols["hist_median_hr"][i] = h_med / 3600.0

        # Hierarchical smoothed mean baselines: hist_mean_hr(m)
        vc_sum_sec = vs.sum_sec if vs else 0.0
        u_sum_sec = us.sum_sec if us else 0.0
        for m in SHRINKAGE_MS:
            vc_shrunk = (vc_sum_sec + m * g_mean_sec) / (vc_cnt + m)
            u_shrunk = (u_sum_sec + m * vc_shrunk) / (u_cnt + m)
            cols[f"hist_mean_hr_m{m}"][i] = u_shrunk / 3600.0

        heapq.heappush(completion_heap, (float(end_secs[i]), i))

    for col_name, arr in cols.items():
        out[col_name] = arr

    return out


def get_split_training_masks(df: pd.DataFrame, cut_val: pd.Timestamp, cut_test: pd.Timestamp) -> Tuple[pd.Series, pd.Series]:
    """Return strictly non-leaking training masks for validation and test phases."""
    val_train_mask = (df["split"] == "train") & (df["end_dt"] < cut_val)
    test_train_mask = df["split"].isin(["train", "validation"]) & (df["end_dt"] < cut_test)
    return val_train_mask, test_train_mask


def build_and_cache_features(out_dir: Path) -> Tuple[pd.DataFrame, Dict[str, object]]:
    """Build causal feature table and save summary metadata."""
    df_raw, meta = load_helios_splits()
    df_feat = extract_causal_features(df_raw)
    out_dir.mkdir(parents=True, exist_ok=True)
    df_feat.to_pickle(out_dir / "helios_causal_features.pkl")
    return df_feat, meta


if __name__ == "__main__":
    feat_df, meta_info = build_and_cache_features(RESULTS_DIR)
    print("Dataset metadata:", meta_info)
    print("Feature dataframe shape:", feat_df.shape)
