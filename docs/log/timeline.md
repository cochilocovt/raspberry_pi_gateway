# Timeline

## 2026-11-19 · Raspberry Pi project

Vaibhav selected a fresh Raspberry Pi 5 (4 GB) and simulator-first acceptance.
Bootstrapped this separate repository from IPC `ec90228`, with dedicated Compose
ports and volumes, a read-only Pi service, deployment and recovery runbooks, and
the Sol and Terra handoff setup.

- Fresh Codex CLI launches reported GPT-6.2 Sol at medium and dispatched both
  named Terra roles at their configured GPT-6.1 Terra low settings. The scout's
  PowerShell workflow and `rg` lookup returned `CreateProcess: rejected: blocked by policy`.
  The runner's `agent_task.py preflight` was refused by the same policy before an
  edit or test. No child file changes. The lead checked the relevant sources and
  completed the helper edits and validation. See the [scorecard](delegation-scorecard.jsonl).
- Started Docker Desktop with the owner's approval. It also started the four old
  IPC containers via their restart policies. Returned those containers to their
  paused state and verified they exited. The new Pi stack is healthy on loopback.
- Windows regression tests passed: 18 gateway, 19 workflow/health helpers, and
  the targeted ingest shutdown test. Compose validated. WSL parsed the service
  unit with a stand-in executable. The installed Pi executable and service user
  are checked during deployment.
- Desktop simulator telemetry stored 26 consecutive samples with all seven
  metrics. Freshness passed with reading age 0.738 s. Grafana's datasource
  passed and the browser rendered all nine panels with `pi-sim-01` selected.
- The first one-minute replay lost sequence 28 during ingest shutdown. Added a
  graceful queue drain before database close. The regression failed on the old
  image and passed on the rebuilt image. The repeat had 121 samples with zero
  missing sequences, incomplete polls or duplicate metric rows. Mosquitto was
  down about 60 s. The gateway reconnected while ingest was still stopped.
- In a separate desktop loopback simulation, checked disabled-control refusal,
  Start and Stop with telemetry feedback, one execution of a duplicate ID, TTL
  and other payload rejection, LOCAL refusal and heartbeat loss. The simulator
  stopped with fault 9 after about 7.1 s as observed through telemetry. The
  database retained the three duplicate-ID events. Stopped the temporary
  gateways and simulators after the tests.

Sanitized local evidence is under `logs/agent-runs/P04-desktop-smoke/` and
`logs/agent-runs/P06-desktop-control/`. Pi and laptop commissioning, native
service and cable/power checks, scoped LAN exposure and a desktop reboot window
remain in [open items](open-items.md).

## 2026-11-19 · First-boot preparation

Installed Raspberry Pi Imager 2.0.8 from the WinGet package after its installer
hash verified, and confirmed the Imager window opened. Started an interactive
prompt to create the dedicated, passphrase-protected SSH key. Awaiting the card,
key confirmation, Pi first boot, wired IPv4 address and trusted host fingerprint.

The owner reported that Imager and Windows could not see the card. Windows
listed only the four internal drives, and a 32-second check found no removable
disk or newly enumerated USB device. Suggested a direct USB port and the Pi
5's built-in Network Install as a fallback using its own microSD slot.

Follow-up: Windows detected a 15.64 GB Generic Mass-Storage USB disk, separate
from the four internal drives, and the dedicated ED25519 public key existed.
The owner can match the capacity in Imager before writing.

After the owner flashed and booted the Pi, the desktop resolved
`pi-gateway.local` on the LAN. TCP port 22 and SSH key exchange worked.
Host trust and authentication await a console fingerprint and username.
Windows SSH Authentication Agent was disabled at the check.

The owner reported a keyboard-layout mismatch at the Pi console and asked to
change it over SSH. Enabled the Windows SSH agent with Manual startup and
verified the dedicated key is loaded. The LAN endpoint presented the same
host key as on first boot. Authentication and layout change await the Imager
username and explicit host-key trust or independent verification.

The owner approved the host key observed on the home LAN. Pinned it in a
dedicated Windows known-hosts file and verified key-based SSH on the Pi.
Used Raspberry Pi's keyboard setup tool to change the console layout from
`in` to `us`. A fresh SSH session verified `XKBLAYOUT="us"` and an active
keyboard setup service. Physical typing test remains with the owner.
