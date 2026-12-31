# Omarchy integration

PowerShell automation for Omarchy, the Arch Linux + Hyprland desktop.

## Install

```bash
bash integrations/omarchy/install.sh
```

The script installs `pwsh` from the AUR package `powershell-bin` using `yay`
or `paru`. If `omarchy-pkg-add` is present and the package is already in a
configured repo, that helper is used first. It also installs Ollama and this
agent stack.

Preview the steps without changing the machine:

```bash
bash integrations/omarchy/install.sh --dry-run --skip-packages
```

## Agent

```bash
export OAS_CONFIG="$PWD/integrations/omarchy/config.yaml"
oas chat --agent omarchy-automator --agents-dir integrations/omarchy/agents
```

Example prompts:

```
Run the health report and tell me if disk or memory is tight.
Dry-run a cache cleanup.
Back up my Hyprland config and dotfiles.
```

Scripts live in `scripts/`. Routines live in `routines.yaml`.

## Launcher

The install script copies `desktop/open-agent-stack.desktop` into
`~/.local/share/applications`, which Walker indexes. An optional Hyprland
binding is in `hypr/bindings.conf`.
