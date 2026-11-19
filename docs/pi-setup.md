# Set up the Raspberry Pi gateway

> Historical setup for the original `pi-sim-01` benchmark at commit `cad5358`.
> Grafana is retired from the current stack. See the [ETO runbook](eto-bench.md)
> for the active custom dashboard and the separate simulator profile.

The Pi runs the gateway. The desktop runs the database, broker, ingest and
Grafana. The spare laptop runs the simulated PLC for final acceptance.

## 1. First boot · Vaibhav

1. Gather the Pi 5, a blank microSD card and reader, a suitable USB-C supply,
   cooling, and an Ethernet cable. Check the vendor's
   [Pi 5 power guidance](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#raspberry-pi-5).
2. On Windows create `"$env:USERPROFILE\.ssh"` if needed, then generate a
   dedicated, passphrase-protected key with
   `ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\pi_gateway_ed25519" -C pi-gateway`.
   Use a unique filename if that path exists. The file ending in `.pub` goes to
   Imager. Keep the other file and its passphrase on your desktop.
3. In Raspberry Pi Imager choose **Raspberry Pi 5** and **Raspberry Pi OS Lite
   (64-bit)**. Set hostname `pi-gateway`, your own admin username and password,
   and SSH public-key authentication. Leave Wi-Fi unconfigured for the wired
   test. Verify the selected storage is the intended microSD card before writing.
4. Fit the card and cooling, plug Ethernet into the trusted home router, and
   connect power. Find `pi-gateway` in the router's device list if
   `pi-gateway.local` does not resolve. Record its wired IPv4 address locally.
5. For the initial SSH trust check, read the fingerprint with
   `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` at the Pi console using a
   keyboard and micro-HDMI display, or obtain it through another trusted local
   management channel. Compare it to the SSH prompt before accepting the host key.
   Unlock the key locally for lead-run SSH with
   `ssh-add "$env:USERPROFILE\.ssh\pi_gateway_ed25519"`. If Windows OpenSSH
   Authentication Agent is disabled, you can change it to Manual and start it
   from administrator PowerShell using `Set-Service ssh-agent -StartupType Manual`
   and `Start-Service ssh-agent`. Share the address, username and public host-key
   fingerprint with Sol. Keep passwords and private key material with you.

[Raspberry Pi Imager and first boot](https://www.raspberrypi.com/documentation/computers/getting-started.html#headless-remote-setup)

## 2. Desktop stack and simulator · Sol

On Windows, create a project-local `gateway/.venv` and install
`gateway/requirements.txt` plus pytest. In `cloud/` create the ignored `.env`
from `.env.example` once and replace every example password with separate
random secrets. Use URL-safe passwords for the inherited database DSN.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Start with loopback. Grafana is at `http://127.0.0.1:3001`, MQTT at
`127.0.0.1:18883`, and PostgreSQL at `127.0.0.1:5434`. For a smoke test on the
desktop, run the following in separate terminals from the repo root and use
`gateway/config/gateway.example.yaml` directly.

```powershell
gateway/.venv/Scripts/python.exe tools/sim_plc.py --host 127.0.0.1 --port 15020
```

```powershell
Push-Location gateway
try { ./.venv/Scripts/python.exe -m ipc_gateway --config config/gateway.example.yaml }
finally { Pop-Location }
```

For Pi access, verify current DHCP addresses and interface names. Scope an inbound
Windows firewall rule for broker port `18883` to the desktop's wired LAN address
and the Pi's verified IPv4 address on the actual interface and profile. Set
`MQTT_BIND_ADDRESS` to that desktop IPv4 in the Pi project's `.env`, then recreate
only Mosquitto with `docker compose up -d --no-deps mosquitto`. Confirm from the Pi
that the listener is reachable and verify local bindings and firewall scope.
Grafana and PostgreSQL stay on loopback. Use no WAN forwarding, VPN listener,
or wildcard bind for the anonymous broker.

For the first Pi smoke, the desktop simulator may bind to that same LAN IP on
`15020` with its own Pi-scoped firewall rule. For final acceptance, run
`tools/sim_plc.py --host <laptop-wired-IP> --port 15020 --mode remote --heartbeat-timeout 6`
from the same source revision on the spare laptop with the pinned Python
dependencies. Bind only its selected lab interface and scope its inbound rule to
the Pi. Stop the desktop simulator and remove its temporary rule after switching.
Use the current verified address if a DHCP lease changes.

The current laptop deployment uses the unattended `pi-gateway-simulator`
Windows service, running as `LocalService` on Private Wi-Fi at `192.168.1.10:15020`.
It runs a verified copy of `sim_plc.py` from `C:\ProgramData\Pi-Gateway-Lab` using
the existing pinned simulator Python environment. Use that service for normal
operation and recovery. The separate IPC simulator owns port `5020`. The
Pi project's allow and block rules for `15020` are scoped to the laptop's Wi-Fi
listener and permit the Pi's verified IPv4 address.

## 3. Stage and run the service · Sol

Over verified SSH, check `cat /etc/os-release`, `uname -m`, `python3 --version`,
`df -h /`, `timedatectl status`, and `vcgencmd get_throttled`. Allow updates to
finish before rebooting. Install a venv-capable Python using Raspberry Pi OS
packages. Confirm the Pi reaches both lab endpoints before installing the unit.
If the Pi prompts for a sudo password, Vaibhav runs the privileged commands
from his trusted session.

Build a transfer archive on Windows from a reviewed, committed Pi release.
Transfer it via SCP and compare SHA-256 values on Windows and the Pi. The archive
contains code, tests, and the unit. Real YAML and secrets are provisioned separately.

```powershell
$release = git rev-parse HEAD
New-Item -ItemType Directory -Path logs/deploy -Force | Out-Null
$archive = "logs/deploy/pi-gateway-$release.tar"
git archive --format=tar --output=$archive $release gateway deploy/pi tools/sim_plc.py
Get-FileHash -Algorithm SHA256 $archive
```

On the Pi, use the verified commit and archive names in the following steps.
Use `set -e` in a deployment script or check each command before proceeding.
The initial `mkdir` for a release must succeed before extracting. For an existing
release, use a new approved commit or inspect and reuse the verified installation.

```bash
root=/opt/raspberry-pi-gateway
release_id=REVIEWED_COMMIT
release="$root/releases/$release_id"
archive="$HOME/pi-gateway-$release_id.tar"
sudo apt update && sudo apt install python3-venv
getent passwd pi-gateway >/dev/null || sudo useradd --system --user-group \
  --no-create-home --shell /usr/sbin/nologin pi-gateway
sudo install -d -m 0755 "$root/releases"
sudo mkdir -m 0755 "$release"
sudo tar --no-same-owner -xf "$archive" -C "$release"
sudo python3 -m venv "$release/.venv"
sudo "$release/.venv/bin/python" -m pip install -r "$release/gateway/requirements.txt"
sudo install -d -o root -g pi-gateway -m 0750 /etc/raspberry-pi-gateway
```

Prepare `gateway.yaml` from the example with the verified simulator and broker
addresses, preserving `pi-lab`, `pi-sim-01`, `gw-pi-sim-01`, `control.enabled:
false` and `control.heartbeat.enabled: false`. If upgrading, take a protected
copy of the existing YAML first. Install the local file with
`sudo install -o root -g pi-gateway -m 0640 "$HOME/gateway.yaml" /etc/raspberry-pi-gateway/gateway.yaml`.
For first deployment, run the following as a foreground check,
then stop it before starting the service. Confirm online telemetry and check
that the startup log says control is disabled.

```bash
cd "$release/gateway"
sudo -u pi-gateway "$release/.venv/bin/python" -c \
  'from ipc_gateway.config import load; c = load("/etc/raspberry-pi-gateway/gateway.yaml"); assert not c.control_enabled and not c.heartbeat.get("enabled")'
sudo -u pi-gateway "$release/.venv/bin/python" -m ipc_gateway \
  --config /etc/raspberry-pi-gateway/gateway.yaml
```

Activate the verified release. Record the current symlink target before switching
an existing installation. Leave release directories intact to retain rollback.

```bash
sudo ln -s "$release" "$root/current.next"
sudo mv -T "$root/current.next" "$root/current"
sudo install -m 0644 "$release/deploy/pi/pi-gateway.service" /etc/systemd/system/pi-gateway.service
sudo systemd-analyze verify /etc/systemd/system/pi-gateway.service
sudo systemctl daemon-reload
sudo systemctl enable pi-gateway.service
sudo systemctl restart pi-gateway.service
systemctl is-enabled pi-gateway.service
systemctl show pi-gateway.service -p MainPID -p ActiveState -p User
journalctl -u pi-gateway.service -n 30 --no-pager
```

To roll back, set `release` to the previous verified directory, repeat the
symlink switch, reinstall that release's unit, verify it, reload and restart.
Restore the protected config copy if the deployment changed it. Recheck
read-only settings and freshness. For a first-install failure without a prior
release, stop and disable the failed service and retain its journal for diagnosis.
Use the [bench acceptance runbook](bench-acceptance.md) after a healthy deployment.
