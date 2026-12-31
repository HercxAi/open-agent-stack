# System health report for Omarchy / Arch + Hyprland.
# Emits JSON for the agent powershell tool.

$ErrorActionPreference = "Stop"

function Read-FirstLine([string]$Path) {
    if (Test-Path $Path) {
        return (Get-Content -Path $Path -TotalCount 1)
    }
    return $null
}

$mem = @{}
Get-Content /proc/meminfo | ForEach-Object {
    if ($_ -match "^(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+(\d+)") {
        $mem[$Matches[1]] = [int]$Matches[2]
    }
}

$load = (Get-Content /proc/loadavg) -split "\s+"
$df = (df -Pk / | Select-Object -Last 1) -split "\s+"
$diskUsedPct = $df[4]

$hypr = $null -ne (Get-Process -Name Hyprland -ErrorAction SilentlyContinue)
$ollama = $null -ne (Get-Process -Name ollama -ErrorAction SilentlyContinue)

$failed = @()
try {
    $failed = @(systemctl --failed --no-legend --plain 2>$null | ForEach-Object { ($_ -split "\s+")[0] })
} catch {
    $failed = @()
}

[pscustomobject]@{
    hostname     = hostname
    kernel       = (uname -r)
    uptime       = (uptime -p)
    load1        = [double]$load[0]
    load5        = [double]$load[1]
    load15       = [double]$load[2]
    memTotalKb   = $mem["MemTotal"]
    memAvailKb   = $mem["MemAvailable"]
    swapTotalKb  = $mem["SwapTotal"]
    swapFreeKb   = $mem["SwapFree"]
    diskRoot     = $diskUsedPct
    hyprland     = $hypr
    ollama       = $ollama
    failedUnits  = $failed
    pwsh         = $PSVersionTable.PSVersion.ToString()
} | ConvertTo-Json -Compress -Depth 5
