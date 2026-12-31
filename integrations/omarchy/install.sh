#!/usr/bin/env bash
# Install PowerShell, Ollama, and Open Agent Stack on Omarchy (Arch + Hyprland).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DRY_RUN=0
SKIP_PACKAGES=0
INSTALL_DESKTOP=1

usage() {
  cat <<'EOF'
Usage: integrations/omarchy/install.sh [--dry-run] [--skip-packages] [--no-desktop]

Installs:
  - PowerShell (pwsh) via Omarchy helpers, yay, or paru (AUR powershell-bin)
  - Ollama
  - this agent stack in a local virtualenv
  - optional Walker desktop entry and Hyprland binding snippet
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1 ;;
    --skip-packages) SKIP_PACKAGES=1 ;;
    --no-desktop) INSTALL_DESKTOP=0 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 1 ;;
  esac
  shift
done

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "dry-run: $*"
  else
    eval "$@"
  fi
}

have() { command -v "$1" >/dev/null 2>&1; }

install_pwsh() {
  if have pwsh; then
    echo "pwsh already installed: $(command -v pwsh)"
    return
  fi
  echo "Installing PowerShell (pwsh)..."
  if have omarchy-pkg-add && pacman -Si powershell-bin >/dev/null 2>&1; then
    run "omarchy-pkg-add powershell-bin"
  elif have yay; then
    run "yay -S --needed --noconfirm powershell-bin"
  elif have paru; then
    run "paru -S --needed --noconfirm powershell-bin"
  elif have omarchy-pkg-aur-install; then
    echo "Omarchy AUR helper is interactive. Falling back to yay/paru is preferred."
    echo "Install yay, then re-run, or run: yay -S powershell-bin"
    exit 1
  else
    echo "Need yay or paru to install AUR package powershell-bin." >&2
    exit 1
  fi
}

install_ollama() {
  if have ollama; then
    echo "ollama already installed: $(command -v ollama)"
    return
  fi
  echo "Installing Ollama..."
  if have omarchy-pkg-add; then
    run "omarchy-pkg-add ollama"
  elif have pacman; then
    run "sudo pacman -S --needed --noconfirm ollama"
  else
    echo "pacman not found; install Ollama from https://ollama.com" >&2
    exit 1
  fi
}

install_stack() {
  echo "Installing Open Agent Stack from $ROOT"
  if ! have python3; then
    if have omarchy-pkg-add; then
      run "omarchy-pkg-add python"
    else
      run "sudo pacman -S --needed --noconfirm python"
    fi
  fi
  run "python3 -m venv \"$ROOT/.venv\""
  run "\"$ROOT/.venv/bin/pip\" install -U pip"
  run "\"$ROOT/.venv/bin/pip\" install -e \"$ROOT\""
  if [[ "$DRY_RUN" -eq 0 ]]; then
    mkdir -p "$HOME/.local/bin"
    ln -sfn "$ROOT/.venv/bin/oas" "$HOME/.local/bin/oas"
  else
    echo "dry-run: ln -sfn $ROOT/.venv/bin/oas $HOME/.local/bin/oas"
  fi
}

install_desktop() {
  [[ "$INSTALL_DESKTOP" -eq 1 ]] || return
  local desktop_dir="$HOME/.local/share/applications"
  local hypr_snippet="$ROOT/integrations/omarchy/hypr/bindings.conf"
  run "mkdir -p \"$desktop_dir\""
  run "cp \"$ROOT/integrations/omarchy/desktop/open-agent-stack.desktop\" \"$desktop_dir/open-agent-stack.desktop\""
  echo "Walker will pick up Open Agent Stack from $desktop_dir"
  echo "Optional Hyprland binding:"
  cat "$hypr_snippet"
}

echo "Open Agent Stack Omarchy install"
echo "repo: $ROOT"
if [[ "$SKIP_PACKAGES" -eq 0 ]]; then
  install_pwsh
  install_ollama
else
  echo "Skipping package installs"
  echo "PowerShell package: powershell-bin (provides pwsh)"
fi
install_stack
install_desktop

cat <<EOF

Next:
  ollama pull llama3.2
  ollama pull nomic-embed-text
  export OAS_CONFIG="$ROOT/integrations/omarchy/config.yaml"
  oas doctor
  oas chat --agent omarchy-automator --agents-dir "$ROOT/integrations/omarchy/agents"

Try:
  Run the Omarchy health report and summarize disk and memory.
EOF
