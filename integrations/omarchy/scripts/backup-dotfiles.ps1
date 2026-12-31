# Back up common dotfiles into ~/Backups/dotfiles/<timestamp>.
param(
    [string]$Destination = "$HOME/Backups/dotfiles"
)

$ErrorActionPreference = "Stop"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$target = Join-Path $Destination $stamp
New-Item -ItemType Directory -Path $target -Force | Out-Null

$files = @(
    "$HOME/.bashrc",
    "$HOME/.zshrc",
    "$HOME/.gitconfig",
    "$HOME/.config/starship.toml"
)

$copied = foreach ($file in $files) {
    if (Test-Path $file) {
        Copy-Item -Path $file -Destination $target -Force
        [pscustomobject]@{ path = $file; copied = $true }
    } else {
        [pscustomobject]@{ path = $file; copied = $false }
    }
}

[pscustomobject]@{
    backup = $target
    items  = @($copied)
} | ConvertTo-Json -Compress -Depth 5
