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
    [int]$FreeReserve = 450
)
# Runs one main-run driver, then wakes the OpenBot routine with a short payload.
$ErrorActionPreference = 'Continue'
$agentDir = 'C:\Users\Julio\OpenBot\Agents\agent-141d5bef-1f71-4626-a2d4-7e72fb1a0c4d'
$repo = Join-Path $agentDir 'ptbr-informal-tool-calling'
$tau2 = Join-Path $agentDir 'tau2-bench-ref'
$env:PYTHONUTF8 = '1'
$env:OPENROUTER_API_KEY = (Get-Content -Raw 'C:\Users\Julio\AppData\Roaming\OpenBot\agent-api-keys\.vault\agent-141d5bef-1f71-4626-a2d4-7e72fb1a0c4d\OPENROUTER_API_KEY').Trim()
$logDir = Join-Path $repo "runs\main\$Tag"
New-Item -ItemType Directory -Force $logDir | Out-Null
Set-Location $tau2
# Force an array: with one condition PowerShell would otherwise splat the string char by char.
$condList = @($Conditions -split '\s+' | Where-Object { $_ })
& "$tau2\.venv\Scripts\python.exe" "$repo\experiments\drive.py" --model $Model --tag $Tag --free $Free --trials $Trials --trial-offset $TrialOffset --concurrency $Concurrency --free-reserve $FreeReserve --conditions @condList *>> (Join-Path $logDir 'driver.stdout.txt')
$code = $LASTEXITCODE
$body = @{ payload = "driver $Tag ($Conditions) finished, exit=$code, log=runs\main\$Tag\driver.log" }
if ($WaitId) { $body.waitId = $WaitId }
$payload = $body | ConvertTo-Json -Compress
$base = (Get-Content -Raw 'C:\Users\Julio\AppData\Roaming\OpenBot\automation\url').Trim()
$token = (Get-Content -Raw 'C:\Users\Julio\AppData\Roaming\OpenBot\automation\token').Trim()
Invoke-RestMethod -Method Post -Uri ($base + "/v1/agents/agent-141d5bef-1f71-4626-a2d4-7e72fb1a0c4d/routines/$RoutineId/run") -Headers @{ Authorization = 'Bearer ' + $token } -ContentType 'application/json' -Body $payload | Out-Null
