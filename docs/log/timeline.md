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

## 2026-11-19 · Pi deployment and bench verification

Vaibhav confirmed the console keyboard works and local sign-in succeeded.
The Pi was wired at `192.168.1.35`. Debian 13 ran on `aarch64` with Python 3.13.5,
9.4 GiB initially free, NTP synchronized and a zero throttle flag. Linux reported
the boot and root partitions on USB storage. The desktop's active route to the
Pi used Private Wi-Fi at `192.168.1.20`. The two active project firewall rules
scope ports `18883` and `15020` to the Pi address and that interface. Started
the temporary desktop simulator and bound the Pi project's broker to that
address. Verified both ports from the Pi and the database and Grafana loopback
bindings on the desktop.

- Transferred release `3618a8b` and matched the archive SHA-256 on both machines.
  Installed the pinned requirements in the on-Pi virtual environment. The live
  foreground gateway captured 26 complete polls and online freshness. Verified
  both persistent write settings were disabled. Installed and validated the
  unit with `systemd-analyze verify` on the Pi, then enabled it as `pi-gateway`.
- The gateway recovered from a forced main-process failure, PID 2087 to 2122.
  A clean Pi reboot changed the boot ID and the unit restored fresh telemetry
  without a console login. The physical power restoration test is separate.
- The 60-second broker stop recovered 104 complete polls, with zero missing
  sequences, incomplete polls or duplicate metric rows. Observed Pi telemetry
  before restarting ingest. Stopping the desktop simulator separately
  produced `plc: unreachable` while the Pi service stayed active and recovered
  to `plc: ok` after restarting the simulator.
- The installed service rejected Start with control disabled. The isolated
  Pi loopback simulator passed Start and Stop with telemetry confirmation,
  duplicate ID rejection, expiry and maximum TTL, missing offset, unknown
  command, LOCAL refusal, and heartbeat-loss stop with fault 9 observed after
  approximately 5.87 seconds. The database preserved one execution plus the
  later duplicate rejection. Stopped the temporary control processes and
  verified port `15021` was no longer listening. Removed the staging uploads.
- Final infrastructure and freshness checks passed with an online sample age of
  0.909 seconds. The desktop simulator remains running until the laptop cutover.
  Evidence is under `logs/deploy/`. Laptop, physical cable, cold power and
  desktop reboot acceptance remain in [open items](open-items.md).

## 2026-11-19 · Laptop cutover and three-device verification

Vaibhav put the spare laptop on Wi-Fi at `192.168.1.10`. Confirmed the host
identity over the existing scoped management connection and verified the
old IPC simulator still ran on port `5020`. Installed the verified simulator
source in a separate `pi-gateway-simulator` Windows service with delayed
automatic start and the `LocalService` identity. Used the existing pinned
Python environment and hash-verified NSSM binary.

- Bound the new simulator to the laptop's Wi-Fi IPv4 on `15020`. An existing
  firewall allowance also permitted the desktop to connect. Added a rule
  scoped to that listener to block IPv4 sources other than the Pi. The Pi
  connected and the desktop was blocked on retest. The laptop could not
  reach the desktop broker, Grafana, or PostgreSQL listeners.
- The Pi read all seven simulator tags before the cutover. Changed only
  its PLC host and kept the pre-cutover YAML for rollback. Verified the
  active Modbus connection to the laptop and MQTT connection to the desktop.
  TimescaleDB stored 24 consecutive complete polls and passed freshness.
- The dedicated laptop simulator resumed under a new worker PID after
  a targeted worker failure. The older simulator was still running.
  Laptop reboot behavior for the new service remains to be verified.
- Repeated the timed 60-second broker outage with all three devices.
  The Pi published before ingest returned. TimescaleDB stored 104 complete
  polls with zero missing sequences, incomplete polls or duplicate rows.
  Retained the evidence under `logs/deploy/`.
- Stopped the desktop simulator and removed its temporary firewall rule.
  Removed the Pi cutover upload. Final online freshness was 1.126 seconds.
  Physical cable and power restoration and desktop reboot remain pending.

## 2026-11-19 · Physical Pi Ethernet test

The owner was at the Pi. Confirmed online telemetry before requesting the
Ethernet disconnect. SSH became unreachable and Mosquitto emitted the Pi's
Last Will offline message at 12:43:53Z. Requested cable reconnection. The Pi
did not return to SSH or MQTT before the monitor timed out at 12:47:11Z.
The physical reconnection time and link light remain unconfirmed, so the
recovery time could not be measured. Evidence is in
`logs/deploy/pi-ethernet-acceptance.json`. Asked the owner to leave Ethernet
connected and check the Pi's link light.

The owner later confirmed reconnection. The Pi's kernel recorded Ethernet
link-up at 12:53:37Z, NetworkManager restored its address at 12:53:40Z, and
the same gateway process reconnected to MQTT at 12:54:01Z, about 24 seconds
after link-up. SSH, Modbus to the laptop, and online database freshness all
passed. A post-recovery window stored 39 consecutive complete polls. The
earlier timeout ended before the cable was plugged back in. No service restart
was needed. Power restoration and the desktop reboot checks remain open.

## 2026-11-19 · Clean Pi power restoration

Captured a healthy baseline and the Pi's boot ID, issued a clean poweroff,
and observed the gateway's timestamped offline status and loss of SSH before
requesting power removal and reconnection. The Pi returned with a new boot ID.
The read-only unit started about 17 seconds into the new boot without a local
login. The clock was initially about three minutes behind after the power
cycle, so the freshness check rejected those early readings. NTP synchronized
at about 38 seconds into the boot, and the next check passed with online
telemetry and reading age 1.227 seconds. Verified live Modbus to the laptop and
MQTT to the desktop. Evidence is under `logs/deploy/pi-cold-boot-*`. This was
a clean-shutdown test. Abrupt power loss and desktop reboot remain separate.

## 2026-11-19 · Desktop reboot acceptance

Vaibhav directed that the desktop reboot test be considered complete and
successful. Recorded owner acceptance. This session independently checked the
running stack and freshness rather than observing Docker startup during a reboot.
All four containers were running. Grafana's TimescaleDB datasource returned
all seven metrics for the latest online Pi sample, with age 1.387 seconds.
Read-only evidence is in `logs/deploy/desktop-reboot-owner-confirmation-*`.

## 2026-11-19 · Bench closeout and machine handoff

Vaibhav closed the simulator bench milestone and identified the ETO & Dose
Tester as the target for the next phase. Reviewed the Codex chat “Review ETO
dose tester files” and the machine assessment at IPC commit `ec90228`.
Recorded the [machine handoff](../eto-dose-tester-handoff.md), with pressing
force and dispensed dose treated as two measurements for the same stroke.
The first machine integration will be read-only after the installed controller,
measurement chain and approved test requirements are confirmed.

The desktop stack was online at the closeout check. Publishing scope is the
Pi project's tracked source, docs and status in the private Pi repository.

## 2026-11-19 · ETO & Dose Tester simulator integration

- Added the separate ETO Modbus service on the laptop and the enabled
  `eto-gateway.service` on the Pi. The laptop stores the indexed stroke
  history and command decisions. The Pi stores results and the read cursor
  until the authenticated desktop ingestor confirms the database commit.
- Backed up TimescaleDB, restored a rehearsal copy, applied the ETO schema
  twice there, and verified the application role before applying the live
  additive migration. The original telemetry, database volume, and archived
  Grafana volume were preserved. Grafana was stopped after the custom app
  passed HTTP health. The original simulator feed still passed freshness.
- Confirmed Select Recipe in 1.00 s, Start in 1.28 s, and Stop After This
  Stroke in 2.14 s through the desktop application. A first integration
  request exposed a clock-boundary issue in TTL validation. The fixed wire
  contract carries issued and expiry timestamps, with a regression test
  for small clock skew and the ten-second TTL cap.
- Verified 124 strokes over four complete High Dose Pump runs, including
  four priming strokes. With the first run active, stopped ETO ingest and
  broker and restarted the Pi relay before bringing the desktop services
  back. That run recovered all 31 expected strokes. A subsequent comparison
  matched the content digest of all 125 stored stroke rows from the laptop
  and desktop, including the earlier stopped run.
- Parallel Start requests produced one dispatch and one rejection. Pausing
  ingest before a recipe acknowledgement left the request recorded as sent.
  Durable simulator evidence confirmed the action after ingest resumed,
  without re-submission.
- Playwright rendered Live Test, all seven analytics charts and the
  force-versus-position drill-down with an overlay. The local browser read
  20 live state updates, with a 1.476 s measured p95 age. Viewer command
  submission and CSRF validation both returned HTTP 403.
- The Pi-only firewall pairs were verified. The desktop could not reach the
  laptop simulator's Modbus listener, and the laptop could not reach the
  desktop ETO broker. Tailscale Serve requested tailnet-side consent, so
  the second-device HTTPS acceptance is pending. See the [ETO runbook](../eto-bench.md).

- Disarmed simulator writes after the live tests and verified both Pi services
  active. Removed staged copies of the gateway config and MQTT password.

## 2026-11-19 · Private ETO dashboard access

Vaibhav enabled HTTPS in Tailscale. The existing Serve launch completed and
proxies the desktop's loopback app on private HTTPS port 443. Verified that
Funnel is disabled. From the spare laptop, the dashboard hostname resolved to
the desktop's Tailscale IPv4 address. The application HTML and JavaScript
returned HTTP 200 with normal certificate validation. Viewer sign-in, the
authenticated live snapshot, and analytics succeeded. The snapshot was 558 ms
old, writes were disarmed, and analytics returned 126 strokes. Signed out
the verification session. The owner's interactive command walkthrough was
outside this access check.

## 2026-11-19 · ETO work paused

Vaibhav requested a pause. Verified both Pi gateway services were active
and enabled and ETO writes were disarmed. Issued a clean systemd power-off.
The desktop recorded both gateways offline at approximately 16:11:46 UTC
and SSH timed out afterward. The desktop stack, Tailscale proxy, and laptop
were outside the shutdown request. Added the ordered resume checklist to
[open items](open-items.md).
