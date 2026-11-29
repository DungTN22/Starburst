$ErrorActionPreference='Stop'
Set-Location C:\Starburst
python3.13 -u reproduction/quick/full_trace_parallel.py --figure 07_philly --workers 3
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
python3.13 -u reproduction/quick/full_trace_parallel.py --figure 07_helios --workers 3 --out-base C:\Starburst\reproduction_results\quick_steady_v2\parallel_full_trace
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
python3.13 -u reproduction/quick/full_trace_parallel.py --figure 12 --workers 3 --out-base C:\Starburst\reproduction_results\quick_steady_v2\parallel_full_trace
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
python3.13 reproduction/quick/audit_steady.py
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
python3.13 reproduction/quick/summarize.py --out C:\Starburst\reproduction_results\quick_steady_v2
exit $LASTEXITCODE
