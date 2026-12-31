# Back up Hyprland and Omarchy desktop config.
param(
    [string]$Destination = "$HOME/Backups/hyprland"
)

$ErrorActionPreference = "Stop"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$target = Join-Path $Destination $stamp
New-Item -ItemType Directory -Path $target -Force | Out-Null

$sources = @(
    "$HOME/.config/hypr",
    "$HOME/.config/walker",
    "$HOME/.config/omarchy"
)

$copied = foreach ($source in $sources) {
    if (Test-Path $source) {
        $name = Split-Path $source -Leaf
        Copy-Item -Path $source -Destination (Join-Path $target $name) -Recurse -Force
        [pscustomobject]@{ source = $source; copied = $true }
    } else {
        [pscustomobject]@{ source = $source; copied = $false }
    }
}

[pscustomobject]@{
    backup = $target
    items  = @($copied)
} | ConvertTo-Json -Compress -Depth 5
