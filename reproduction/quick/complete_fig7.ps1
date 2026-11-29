$ErrorActionPreference='Stop'
$root='C:\Starburst\reproduction_results\quick_steady_v2'
while(-not (Test-Path -LiteralPath "$root\full_trace\07_helios\checks.json")){Start-Sleep -Milliseconds 250}
$p=Get-CimInstance Win32_Process -Filter 'ProcessId=19356'
if($p -and $p.CommandLine -match 'other_figures.py' -and $p.CommandLine -match '07_helios'){Stop-Process -Id 19356}
python3.13 -u C:\Starburst\reproduction\quick\full_trace_parallel.py --figure 07_philly --workers 3
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
python3.13 C:\Starburst\reproduction\quick\audit_steady.py
if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
python3.13 C:\Starburst\reproduction\quick\summarize.py --out C:\Starburst\reproduction_results\quick_steady_v2
