# Clean user caches. Defaults to a dry run. Pass -Apply to delete.
param(
    [switch]$Apply
)

$ErrorActionPreference = "Stop"
$targets = @(
    "$HOME/.cache/thumbnails",
    "$HOME/.cache/pip",
    "$HOME/.cache/yarn",
    "$HOME/.cache/mozilla",
    "$HOME/.cache/chromium"
)

$report = foreach ($path in $targets) {
    $exists = Test-Path $path
    $bytes = 0
    if ($exists) {
        $bytes = (Get-ChildItem -Path $path -Recurse -Force -ErrorAction SilentlyContinue |
            Measure-Object -Property Length -Sum).Sum
        if (-not $bytes) { $bytes = 0 }
    }
    if ($Apply -and $exists) {
        Remove-Item -Path $path -Recurse -Force -ErrorAction SilentlyContinue
    }
    [pscustomobject]@{
        path    = $path
        exists  = $exists
        bytes   = [int64]$bytes
        removed = [bool]($Apply -and $exists)
    }
}

[pscustomobject]@{
    apply   = [bool]$Apply
    dryRun  = -not $Apply
    targets = @($report)
} | ConvertTo-Json -Compress -Depth 5
