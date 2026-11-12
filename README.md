# Linux Setup

> Fast disaster recovery and new PC setup for Arch Linux + Wayland (Hyprland)

Automates system setup using Ansible for packages, GNU Stow for dotfiles, and Ansible Vault for secrets.

## Prerequisites

- Fresh Arch Linux installation
- Internet connection
- Sudo access

## Quick Start

```bash
# Download and run
curl -O https://raw.githubusercontent.com/WoutDeleu/linux-setup/main/bootstrap.sh
chmod +x bootstrap.sh
./bootstrap.sh
```

## What It Does

1. Installs Ansible, Git, and Stow via `pacman`
2. Clones this repository to `~/linux-setup`
3. Runs the Ansible playbook (prompts for sudo password)

## Repository Structure

```
linux-setup/
├── bootstrap.sh          # Entry point — run on a fresh Arch install
├── SETUP_LOG.md          # Running log of manual steps (source for future automation)
├── ansible/              # Ansible playbooks
│   ├── inventory.ini
│   └── playbook.yml
└── dotfiles/             # Config files managed with GNU Stow
    ├── hyprland/         # ~/.config/hypr/
    ├── waybar/           # ~/.config/waybar/
    ├── terminal/         # ~/.config/<terminal>/
    ├── nvim/             # ~/.config/nvim/
    └── git/              # ~/.gitconfig etc.
```

## Workflow

### Logging new setup steps
As you configure the system manually, log commands and decisions in `SETUP_LOG.md` under the relevant category. Once a step is automated, remove it from the log.

### Adding packages to Ansible
Edit `ansible/playbook.yml` and add packages to the relevant section. Run manually:

```bash
cd ~/linux-setup/ansible
ansible-playbook -i inventory.ini playbook.yml --ask-become-pass
```

### Adding dotfiles
```bash
# Copy config to dotfiles/ maintaining directory structure relative to $HOME
# Example: ~/.config/hypr/hyprland.conf → dotfiles/hyprland/.config/hypr/hyprland.conf
cd ~/linux-setup/dotfiles
stow hyprland   # creates symlinks in $HOME
```

### Managing secrets
```bash
ansible-vault encrypt vars/secrets.yml
ansible-vault edit vars/secrets.yml
```

## Keep awake

Click the coffee cup beside Waybar's notification icon to toggle keep-awake
mode. A yellow background means it is enabled. The terminal controls the same
state, and Waybar updates immediately:

```bash
keep-awake on
keep-awake off
keep-awake toggle
keep-awake status
```

While enabled, a systemd idle inhibitor prevents hypridle's automatic screen
blanking, locking and suspend-then-hibernate on both AC and battery. Lid-close
sleep, manual locking/sleep and critical-battery hibernation remain available.
This keeps the session unlocked: only enable it in a trusted environment.
It resets to off when the graphical session ends or the machine reboots.

The command and service belong to the `systemd` Stow package; the bar belongs
to `waybar`. On a new machine, deploy from the repository root:

```bash
stow --ignore='^etc$' -t "$HOME" systemd waybar hyprland
systemctl --user daemon-reload
systemctl --user restart hypridle.service
```

Reload/restart Waybar after deploying its configuration. Do not enable
`keep-awake.service` at boot; `keep-awake on` starts it only when needed.
The `systemd/etc` files are system-level settings, not home-directory dotfiles.
Service errors can be inspected with
`journalctl --user -u keep-awake.service`.

## Docker and VPNs in Waybar

The blue connections island sits immediately left of CPU/RAM, with Docker
first, then Tailscale and F5 VPN. The Docker icon shows the running-container count.
Hover for container names/status and stopped/paused counts. It refreshes every
five seconds and hides when the Docker daemon is unavailable, but remains
visible with `0` when the daemon is running without containers. Connection
errors (such as missing Docker group permissions) show a red warning with details.

VPN icons appear only while connected and retain their existing hover details,
left-click tools and right-click connection controls. The shared island has no
background or border when Docker and both VPNs are inactive.

Click to toggle lazydocker in a centered floating Kitty window. Like the other
bar tools, opening it closes any other terminal popup. This requires `docker`,
`lazydocker`, `kitty`, and `python3`, plus Docker access without sudo (see
`SETUP_LOG.md` for installation and Docker group setup). It uses the current
Docker CLI context, including rootless Docker.

Deploy the `waybar` and `hyprland` Stow packages, then reload Hyprland and
restart Waybar to pick up the new module and floating-window rules.

## License

Personal configuration repository. Fork and adapt as needed.
