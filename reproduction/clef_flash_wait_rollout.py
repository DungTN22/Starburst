"""Replay recorded Clef-Flash wait choices alongside two Starburst rules."""

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import pandas as pd

from jev_wait_smoke import CASES, WAIT_OPTIONS


def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harness-dir", type=Path, default=root.with_name("Starburst_ppo_v2"))
    parser.add_argument("--decisions", type=Path, default=root / "reproduction_results/clef_flash_wait_smoke.json")
    parser.add_argument("--out", type=Path, default=root / "reproduction_results/clef_flash_rollout")
    args = parser.parse_args()

    sys.path.insert(0, str(args.harness_dir.resolve()))
    import harness
    from skyburst.job import Job

    source = args.decisions.read_bytes()
    recorded = json.loads(source)
    decisions = {row["case"]: row for row in recorded["cases"]}
    if (recorded["provider"] != "Cloudflare Workers AI" or recorded["model"] != "clef-flash"
            or recorded["http_status"] != 200 or len(recorded["cases"]) != len(CASES)
            or decisions.keys() != {case[0] for case in CASES}):
        raise ValueError("Expected a successful Clef-Flash response for all six cases.")

    harness.NODE_COUNT = 1
    rows, events = [], []
    for name, forecast, free, required in CASES:
        decision = decisions[name]
        rule_wait = next((budget for budget in WAIT_OPTIONS if forecast is not None and budget >= forecast), 0)
        model_wait = decision["model_wait_minutes"]
        if decision["rule_wait_minutes"] != rule_wait or model_wait not in WAIT_OPTIONS:
            raise ValueError(f"Invalid or inconsistent wait decision for {name}")
        # For the unknown case, the background job releases beyond the 30-minute observation window.
        release_delay = 60 if forecast is None else forecast
        for policy, budget in (("rule", rule_wait), ("queue_aware", None), ("clef_flash", model_wait)):
            jobs = [Job(1, arrival=1, runtime=1, resources={"GPUs": required, "CPUs": 8})]
            if free < 8:
                jobs.insert(0, Job(0, arrival=0, runtime=1 + release_delay / 60,
                                   resources={"GPUs": 8 - free, "CPUs": 8}))

            def choose_budget(features):
                return budget if features["job_idx"] == 1 else 0

            stats, trace = harness.run(jobs, policy, callback=None if budget is None else choose_budget)
            target_trace = trace[trace.idx == 1]
            state = target_trace[target_trace.event == "arrival_features"].iloc[0]
            projected = -1 if forecast is None or forecast > 15 else forecast
            if state.max_node_gpus != free or not math.isclose(state.projected_wait_minutes, projected, abs_tol=1e-9):
                raise ValueError(f"Unexpected initial state for {name}/{policy}")
            if free < 8 and not math.isclose(60 * state.min_remaining_hours, release_delay, abs_tol=1e-9):
                raise ValueError(f"Unexpected resource release for {name}/{policy}")
            target = stats[stats.idx == 1].iloc[0]
            if stats.loc[stats.idx == 0, "cloud_entries"].sum() != 0:
                raise ValueError(f"Background job left the local cluster in {name}/{policy}")

            queue_event = target_trace[target_trace.event == "queue_enter"].iloc[0]
            rows.append(dict(case=name, policy=policy, forecast_minutes=forecast, free_gpus=free,
                             budget_minutes=queue_event.budget_minutes, cloud=bool(target.cloud_entries),
                             cloud_cost=target.cloud_cost, jct_minutes=target.jct_hours * 60,
                             cloud_wait_minutes=target.wait_initial_cloud_hours * 60 if target.cloud_entries else None))
            events.append(trace.assign(case=name, policy=policy))

    results = pd.DataFrame(rows)
    summary = results.groupby("policy", sort=False).agg(
        target_jobs=("case", "count"), cloud_jobs=("cloud", "sum"), cloud_cost=("cloud_cost", "sum"),
        mean_jct_minutes=("jct_minutes", "mean"), total_cloud_wait_minutes=("cloud_wait_minutes", "sum"),
        mean_cloud_wait_minutes=("cloud_wait_minutes", "mean"),
    )
    args.out.mkdir(parents=True, exist_ok=True)
    results.to_csv(args.out / "jobs.csv", index=False)
    pd.concat(events, ignore_index=True).to_csv(args.out / "events.csv", index=False)
    summary.to_csv(args.out / "summary.csv")
    metadata = dict(decision_source=str(args.decisions.resolve()), decision_sha256=hashlib.sha256(source).hexdigest(),
                    model=recorded["model"], provider=recorded["provider"], mode="recorded response replay",
                    harness=str(Path(harness.__file__).resolve()),
                    harness_sha256=hashlib.sha256(Path(harness.__file__).read_bytes()).hexdigest(),
                    cluster_nodes=1, gpu_per_node=8, cpu_per_node=96, target_runtime_minutes=60,
                    target_cpus=8, cloud_cost_unit="(GPUs + CPUs / 53) * cloud hours")
    (args.out / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(summary.to_string())


if __name__ == "__main__":
    main()
