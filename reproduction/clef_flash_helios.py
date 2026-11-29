"""Compare live Clef-Flash choices with Queue-aware on a held-out Helios window."""

import argparse
import copy
import hashlib
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
TRACE = ROOT / "data/helios_gpu_splits"
BUDGETS = (0, 1, 5, 10, 15)
HORIZON_HOURS = 15 / 60
INSTRUCTIONS = (
    "Choose a waiting budget for this GPU job. If its budget expires before placement, "
    "it starts on cloud immediately. Cloud and local have the same execution time. "
    "Prefer using local GPU when there is a reasonable chance the job can start within "
    "15 minutes. If local placement is unlikely, transfer early to avoid making a job "
    "wait and still pay for cloud. Use the two forecasts as uncertain estimates, and use "
    "the GPU availability and competing queue to decide. Prefer a shorter budget when "
    "the chance of placement is similar. Null means no predicted placement within 15 minutes."
)


def runtime_forecast(training, project):
    groups = {gpus: np.sort(group.runtime.to_numpy())
              for gpus, group in training.groupby("gpus") if len(group) >= 30}
    all_runtimes = np.sort(training.runtime.to_numpy())

    def forecast(cluster, queue, target, now, quantile):
        simulated = copy.deepcopy(cluster)
        waiting = copy.deepcopy(queue)
        job = copy.deepcopy(target)
        for task in [*simulated.active_jobs.values(), *waiting, job]:
            elapsed = now - task.start if task.start is not None else 0
            samples = groups.get(task.num_gpus, all_runtimes)
            surviving = samples[np.searchsorted(samples, elapsed, side="right"):]
            if len(surviving) < 10:
                surviving = all_runtimes[np.searchsorted(all_runtimes, elapsed, side="right"):]
            task.runtime = float(np.quantile(surviving, quantile)) if len(surviving) >= 10 else elapsed + HORIZON_HOURS + 1
        return project(simulated, waiting, job, now, horizon=HORIZON_HOURS)

    return forecast


def make_request(state):
    return {"model": "clef-flash", "state": state, "questions": {
        "wait": {"type": "choice", "instructions": INSTRUCTIONS,
                 "criteria": {f"wait_{n}": f"Wait at most {n} minutes for local GPU" for n in BUDGETS}}
    }}


def infer(credentials, body):
    url, token = credentials
    request = Request(url, json.dumps(body, allow_nan=False).encode(), headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    start = time.perf_counter()
    try:
        with urlopen(request, timeout=30) as response:
            envelope = json.load(response)
    except HTTPError as exc:
        raise SystemExit(f"Workers AI returned HTTP {exc.code}; comparison stopped.") from None
    except (URLError, TimeoutError):
        raise SystemExit("Workers AI request did not complete; comparison stopped.") from None
    result = envelope.get("result", {})
    answer = result.get("answers", {}).get("wait", {})
    if not envelope.get("success") or answer.get("choice") not in body["questions"]["wait"]["criteria"]:
        raise SystemExit("Workers AI did not return a valid Clef-Flash choice.")
    return answer, (time.perf_counter() - start) * 1000, result.get("usage", {})


def summary(stats, common):
    cloud = stats[stats.cloud_entries > 0]
    return dict(jobs=len(stats), cloud_jobs=len(cloud), cloud_cost=stats.cloud_cost.sum(),
                mean_jct_minutes=60 * stats.jct_hours.mean(), p95_jct_minutes=60 * stats.jct_hours.quantile(.95),
                total_cloud_wait_minutes=60 * cloud.wait_initial_cloud_hours.sum(),
                mean_cloud_wait_minutes=60 * cloud.wait_initial_cloud_hours.mean(),
                mean_wait_common_cloud_minutes=60 * cloud.loc[cloud.idx.isin(common), "wait_initial_cloud_hours"].mean(),
                common_cloud_jobs=len(common))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--baseline-only", action="store_true")
    args = parser.parse_args()
    credentials = None
    if not args.baseline_only:
        account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
        token = os.getenv("CLOUDFLARE_API_TOKEN") or os.getenv("CLOUDFLARE_AUTH_TOKEN")
        if not re.fullmatch(r"[a-fA-F0-9]{32}", account) or not token:
            parser.error("Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN in the process environment.")
        credentials = (f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/cloudflare/clef-flash", token)

    sys.path[:0] = [str(ROOT), str(ROOT.with_name("Starburst_ppo_v2"))]
    import harness

    warmup, scored, nodes = 160, 240, 4
    jobs_by_split = {split: harness.process_helios_jobs(harness.load_helios_traces(str(TRACE / split)))
                     for split in ("train", "test")}
    training = pd.DataFrame({"gpus": j.num_gpus, "runtime": j.runtime}
                            for j in jobs_by_split["train"] if j.runtime > 0)
    source = jobs_by_split["test"][:warmup + scored]
    if len(source) != warmup + scored or training.empty:
        raise ValueError("Incomplete Helios train/test data")
    harness.NODE_COUNT = nodes
    base_project = harness.projected_fit
    forecast = runtime_forecast(training, base_project)

    def project(cluster, queue, target, now, horizon=HORIZON_HOURS):
        return forecast(cluster, queue, target, now, .50)

    harness.projected_fit = project
    base_features = harness.arrival_features

    def features(cluster, queue, job, now):
        fields = base_features(cluster, queue, job, now)
        if job.idx >= warmup and fields["projected_wait_minutes"] != 0:
            upper = forecast(cluster, queue, job, now, .80)
            fields["p80_fit_minutes"] = None if upper is None else upper * 60
        else:
            fields["p80_fit_minutes"] = 0 if fields["projected_wait_minutes"] == 0 else None
        return fields

    harness.arrival_features = features
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / "setup.json").write_text(json.dumps({
        "train_jobs": len(training), "warmup_jobs": warmup, "scored_jobs": scored, "nodes": nodes,
        "gpus_per_node": 8, "cpus_per_node": 96, "test_window_start_index": 0,
        "trace_span_hours": source[-1].arrival - source[0].arrival, "action_minutes": list(BUDGETS),
        "train_trace_sha256": hashlib.sha256((TRACE / "train/cluster_log.csv").read_bytes()).hexdigest(),
        "test_trace_sha256": hashlib.sha256((TRACE / "test/cluster_log.csv").read_bytes()).hexdigest(),
        "harness_sha256": hashlib.sha256(Path(harness.__file__).read_bytes()).hexdigest(),
        "forecast": "Conditional training-split runtime quantiles by GPU count. P50 feeds Queue-aware; P50 and P80 feed Clef. No future arrivals.",
        "metric_cost": "(GPUs + CPUs/53) * hours on cloud",
        "instructions": INSTRUCTIONS,
    }, indent=2), encoding="utf-8")
    latencies = []
    evaluated = {}
    with (args.out / "decisions.jsonl").open("w", encoding="utf-8", buffering=1) as log:
        def decide(fields):
            estimate = fields["projected_wait_minutes"]
            if fields["job_idx"] < warmup or estimate == 0:
                return 0 if estimate < 0 else min(15, estimate + 1)
            state = {name: fields[name] for name in (
                "gpus", "cpus", "nodes", "free_gpus", "free_cpus", "max_node_gpus", "max_node_cpus",
                "queue_length", "queue_gpus", "queue_cpus", "active_jobs")}
            state["median_fit_minutes"] = None if estimate < 0 else round(estimate, 2)
            upper = fields["p80_fit_minutes"]
            state["conservative_fit_minutes"] = None if upper is None else round(upper, 2)
            answer, elapsed, usage = infer(credentials, make_request(state))
            latencies.append(elapsed)
            log.write(json.dumps(dict(job_idx=fields["job_idx"], state=state, answer=answer,
                                      elapsed_ms=elapsed, usage=usage)) + "\n")
            if len(latencies) % 25 == 0:
                print(f"Clef-Flash completed {len(latencies)} decisions", flush=True)
            return int(answer["choice"].removeprefix("wait_"))

        policies = [("queue_aware", None)]
        if credentials:
            policies.append(("clef_flash", decide))
        for policy, callback in policies:
            stats, events = harness.run(copy.deepcopy(source), policy, callback=callback)
            stats = stats[stats.idx >= warmup]
            events = events[events.idx >= warmup]
            stats.to_csv(args.out / f"{policy}_jobs.csv", index=False)
            events.to_csv(args.out / f"{policy}_events.csv", index=False)
            evaluated[policy] = stats
            arrivals = events[events.event == "arrival_features"]
            print(policy, "GPU short at arrival:", int((arrivals.free_gpus < arrivals.gpus).sum()),
                  "with no immediate fit:", int((arrivals.projected_wait_minutes != 0).sum()), flush=True)

    common = set.intersection(*(set(stats.loc[stats.cloud_entries > 0, "idx"]) for stats in evaluated.values()))
    comparison = pd.DataFrame({policy: summary(stats, common) for policy, stats in evaluated.items()}).T
    comparison.to_csv(args.out / "summary.csv", index_label="policy")
    if latencies:
        actions = Counter(json.loads(line)["answer"]["choice"] for line in (args.out / "decisions.jsonl").read_text().splitlines())
        (args.out / "inference_summary.json").write_text(json.dumps({
            "calls": len(latencies), "median_ms": float(np.median(latencies)),
            "total_seconds": sum(latencies) / 1000, "actions": actions,
        }, indent=2), encoding="utf-8")
    print(comparison.to_string(), flush=True)


if __name__ == "__main__":
    main()
