---
name: omarchy-automation
description: Use PowerShell scripts for Omarchy health, cache, and backup tasks.
---

# Omarchy automation

Use this skill on an Omarchy (Arch + Hyprland) desktop.

1. Prefer `powershell` over `shell` for these tasks.
2. Health: run `integrations/omarchy/scripts/health-report.ps1`.
3. Caches: run `clean-caches.ps1` as a dry run first. Pass `-Apply` only after approval.
4. Before editing Hyprland or dotfiles, run `backup-hyprland.ps1` and `backup-dotfiles.ps1`.
5. Keep working directories inside the workspace or the user's home.
6. Never reboot, format disks, or delete `$HOME`.
