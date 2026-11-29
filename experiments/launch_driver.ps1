param(
    [Parameter(Mandatory = $true)][string]$Model,
    [Parameter(Mandatory = $true)][string]$Tag,
    [Parameter(Mandatory = $true)][string]$Free,
    [Parameter(Mandatory = $true)][string]$RoutineId,
    [string]$WaitId = '',
    [string]$Conditions = 'standard surface inference',
    [int]$Trials = 3,
    [int]$TrialOffset = 0,
    [int]$Concurrency = 4,
    [int]$FreeReserve = 450,
    [switch]$ExitWhenQuotaLow
)
# Runs one driver. With -ExitWhenQuotaLow the driver exits when the free quota is used
# up (a scheduled relaunch continues it) and the analysis routine is woken only when
# the driver log says ALL DONE or STOP; otherwise it is woken after every run.
$ErrorActionPreference = 'Continue'
$agentDir = 'C:\Users\Julio\OpenBot\Agents\agent-141d5bef-1f71-4626-a2d4-7e72fb1a0c4d'
$repo = Join-Path $agentDir 'ptbr-informal-tool-calling'
$tau2 = Join-Path $agentDir 'tau2-bench-ref'
$env:PYTHONUTF8 = '1'
$env:OPENROUTER_API_KEY = (Get-Content -Raw 'C:\Users\Julio\AppData\Roaming\OpenBot\agent-api-keys\.vault\agent-141d5bef-1f71-4626-a2d4-7e72fb1a0c4d\OPENROUTER_API_KEY').Trim()
$logDir = Join-Path $repo "runs\main\$Tag"
New-Item -ItemType Directory -Force $logDir | Out-Null
$driverLog = Join-Path $logDir 'driver.log'

# Do not start a second driver for the same tag.
$running = @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -match 'drive\.py' -and $_.CommandLine -match "--tag $Tag(\s|$)" })
if ($running.Count -gt 0) { exit 0 }

Set-Location $tau2
# Force an array: with one condition PowerShell would otherwise splat the string char by char.
$condList = @($Conditions -split '\s+' | Where-Object { $_ })
$extra = @()
if ($ExitWhenQuotaLow) { $extra += '--exit-when-quota-low' }
& "$tau2\.venv\Scripts\python.exe" "$repo\experiments\drive.py" --model $Model --tag $Tag --free $Free --trials $Trials --trial-offset $TrialOffset --concurrency $Concurrency --free-reserve $FreeReserve @extra --conditions @condList *>> (Join-Path $logDir 'driver.stdout.txt')
$code = $LASTEXITCODE

$last = if (Test-Path $driverLog) { (Get-Content $driverLog -Tail 1) } else { '' }
if ($ExitWhenQuotaLow -and $last -notmatch 'ALL DONE|STOP') { exit 0 }

$body = @{ payload = "driver $Tag ($Conditions) finished, exit=$code, last log line: $last" }
if ($WaitId) { $body.waitId = $WaitId }
$payload = $body | ConvertTo-Json -Compress
$base = (Get-Content -Raw 'C:\Users\Julio\AppData\Roaming\OpenBot\automation\url').Trim()
$token = (Get-Content -Raw 'C:\Users\Julio\AppData\Roaming\OpenBot\automation\token').Trim()
Invoke-RestMethod -Method Post -Uri ($base + "/v1/agents/agent-141d5bef-1f71-4626-a2d4-7e72fb1a0c4d/routines/$RoutineId/run") -Headers @{ Authorization = 'Bearer ' + $token } -ContentType 'application/json' -Body $payload | Out-Null
