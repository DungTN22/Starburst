param(
    [string]$PythonExe = 'C:\Users\hongp\AppData\Local\Microsoft\WindowsApps\python3.13.exe',
    [string]$OutputRoot = 'C:\Starburst\reproduction_results\fig08_full_1103'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location -LiteralPath $repo
New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$queueLock = Join-Path $OutputRoot 'queue.lock'
$lockStream = [System.IO.File]::Open($queueLock, 'CreateNew', 'Write', 'None')
$lockStream.Dispose()
$statusPath = Join-Path $OutputRoot 'queue_status.json'
function Save-QueueStatus([hashtable]$State) {
    $State['time'] = [DateTimeOffset]::Now.ToString('o')
    $State['controller_pid'] = $PID
    $State | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $statusPath -Encoding UTF8
}
try {
    $datasets = @(
        @{ name='philly'; trace='C:\Users\hongp\philly-traces\trace-data'; expected=80 },
        @{ name='helios'; trace='C:\Users\hongp\HeliosData\data\Venus'; expected=73 }
    )
    foreach ($dataset in $datasets) {
        $running = @(Get-CimInstance Win32_Process | Where-Object {
            $_.Name -match '^python' -and $_.CommandLine -match 'run_fig8\.py'
        })
        if ($running.Count -gt 0) { throw 'A Figure 8 runner is already active; refusing duplicate launch.' }
        if ((Get-PSDrive -Name ([IO.Path]::GetPathRoot($OutputRoot).Substring(0,1))).Free -lt 3GB) {
            throw 'Less than 3 GiB free; retaining all checkpoints.'
        }
        $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
        $stdout = Join-Path $OutputRoot ($dataset.name + '_' + $stamp + '_stdout.log')
        $stderr = Join-Path $OutputRoot ($dataset.name + '_' + $stamp + '_stderr.log')
        $runner = Join-Path $PSScriptRoot 'run_fig8.py'
        # The Python runner validates trace, source hashes and the complete grid
        # against its existing manifest before reusing any completed checkpoint.
        $arguments = @('-u', $runner, '--dataset', $dataset.name, '--trace-dir', $dataset.trace, '--out', $OutputRoot)
        $child = Start-Process -FilePath $PythonExe -ArgumentList $arguments -WorkingDirectory $repo -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        # Retain the native handle before waiting so Windows PowerShell preserves ExitCode.
        $childHandle = $child.Handle
        Save-QueueStatus @{state='running'; dataset=$dataset.name; child_pid=$child.Id; stdout=$stdout; stderr=$stderr; expected=$dataset.expected}
        $child.WaitForExit()
        if ($null -eq $child.ExitCode) { throw 'Child exit code unavailable; refusing to advance.' }
        if ($child.ExitCode -ne 0) { throw ('Figure 8 ' + $dataset.name + ' exited with code ' + $child.ExitCode + '; inspect ' + $stderr) }
        $folder = Join-Path $OutputRoot ($dataset.name + '_300000')
        $completed = @(Get-ChildItem -LiteralPath $folder -Filter 'run_*.pkl' -File).Count
        if ($completed -ne $dataset.expected) { throw ('Incomplete sweep: ' + $completed + '/' + $dataset.expected) }
        Save-QueueStatus @{state='simulation_complete'; dataset=$dataset.name; completed=$completed; expected=$dataset.expected}
    }
    Save-QueueStatus @{state='simulation_complete'; dataset='both'; report_and_paper_audit='pending'}
} catch {
    Save-QueueStatus @{state='failed'; error=$_.Exception.Message}
    throw
} finally {
    Remove-Item -LiteralPath $queueLock -ErrorAction SilentlyContinue
}

