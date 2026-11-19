# ETO & Dose Tester simulator bench

The ETO stack uses the spare laptop as the PLC emulator, the Pi as the relay,
and the Windows desktop for storage and the custom dashboard. The existing
`pi-sim-01` setup is a separate regression baseline. The ETO namespace is
`factory/pi-lab/eto-sim-01/eto/v1`. Its force curves, recipe limits, and
calibration reference are synthetic.

## Run a supervised demo

1. Connect your phone or laptop to the approved Tailscale network and open the
   desktop's HTTPS Serve URL. On the desktop, the local app listens on
   `127.0.0.1:3080`. Check that Pi and PLC both show online and that the state
   is fresh.
2. Sign in with the provisioned Operator account. The Viewer account can open
   the same reports and audit trail with controls disabled. Account passwords
   are provisioned locally under the protected runtime directory.
3. During an approved bench session, arm the Pi using its local console or
   administrative SSH session. Example for a 10-minute session:

   ```sh
   sudo /usr/local/sbin/eto-arm 10
   ```

   The lease is root-owned and held in `/run`. An expiry, reboot, or
   `sudo /usr/local/sbin/eto-arm off` disarms the relay. Restarting Windows or the
   emulator never creates a run. A run interrupted by loss of the emulator
   process gets an interrupted disposition.
4. Select a synthetic recipe and wait for confirmation. Start a run and check
   the active recipe, run ID, and requested stroke count. Use **Stop after this
   stroke** during a run. Check that the current stroke is recorded and the run
   ends with `operator stop`. A command timeout is reconciled with its durable
   simulator evidence. Investigate the audit record before repeating an
   uncertain request.
5. Open **Runs & analytics**, check the paired results, and export a CSV. Open
   a stroke to inspect its curve and compare it with another stroke in the run.
   Disarm the bench when finished.

## Deployment and recovery

- Laptop. Run `python -m eto_gateway.emulator --host <laptop-LAN-IP> --port
  15021 --db <persistent SQLite file> --identity <unique UUID>` using the pinned
  gateway requirements. Install the separate `eto-dose-simulator` service
  under LocalService and restrict inbound TCP 15021 to the Pi. Preserve the
  simulator database and identity together. `--mode local`, `--not-ready`,
  and the named deterministic `--fixture` options are available for supervised
  tests. Existing service and port 15020 are a separate bench.
- Desktop. Run `deploy/windows/eto-runtime.ps1` with the desktop LAN address
  and private HTTPS origin. Build the app with `docker compose --profile eto
  build eto-app` from `cloud/`. Run `deploy/windows/eto-users.ps1` to provision
  the Operator and Viewer hashes from the protected local passwords.
  Prepare a restored copy and apply the additive schema with
  `deploy/windows/eto-database.ps1 -ApplyLive`. Apply the scoped firewall rules
  with the elevated `deploy/windows/eto-desktop-access.ps1`. Enable Tailscale
  Serve only after checking the existing tailnet policy and proxy configuration.
  Keep the broker on loopback until its inbound scope is verified. Then set
  `ETO_MQTT_BIND_ADDRESS` to the verified desktop LAN address and start with
  `docker compose --profile eto up -d --build` from `cloud/`. The dashboard
  and database are on loopback. The Pi accesses MQTT over TLS and the desktop
  app reaches MQTT on the Compose network.
- Pi. Install a versioned release with `deploy/pi/install-eto.sh`, using the
  hash of the staged package. The service runs as `eto-gateway`. Its root-owned
  config under `/etc/eto-gateway` pins the laptop host and simulator UUID and
  specifies the TLS CA and separate MQTT secret file. The result spool lives in
  `/var/lib/eto-gateway`. Rollback selects a previous versioned release and
  restarts the service. The spool stays in place. When a release changes the
  emulator wire contract, upgrade or roll back the laptop, Pi, and desktop as a
  coordinated set with writes disarmed.
- Health. From the project root run
  `python tools/check_home_lab.py --machine pi-sim-01 --eto`. This checks the
  original feed and ETO desktop services. For ETO end-to-end checks, first check
  the dashboard for fresh PLC state, then use
  `python tools/verify_eto_bench.py --exercise-simulator` within an armed bench
  window. Adding `--recovery` temporarily stops the ETO broker and ingest and
  prints the window for the Pi service restart. The original services and
  volumes stay available.
- Audit and data. The dashboard detects a missed simulator sequence range
  when its historical slots roll over. It flags conflicting repeats, invalid
  strokes, and lost history. Keep the Pi spool, Windows emulator history, and
  database volume for diagnosis. A successful MQTT publish does not release a
  spool record. The desktop acknowledges the SHA-256 of the exact event after
  the database commit. Identical replay is safe.

## Interfaces

The simulator map is defined in `gateway/eto_gateway/wire.py`. `ETO1` state uses
a fixed read-only input-register block. A persistent source UUID identifies a
history and a separate boot epoch prevents commands from crossing an emulator
restart. Monotonic history sequences map to fixed-size slots. A full slot is
read in one Modbus response and verified against the requested sequence. The
isolated command mailbox only accepts the three versioned simulator requests.
Requests carry a UUID, source epoch, issued and expiry timestamps, and the
expected recipe or run. The gateway uses the pinned source identity before
writing. Production adapter mapping belongs to a separate approved scope.

The ETO MQTT leaves are `presence`, `state`, `event`, `delivery/ack`, and
`cmd`. Presence and live state are retained. Results and commands use QoS 1,
with separate ACLs for publication, event ingestion, and desktop commit receipts.
The browser uses `/api/snapshot` and `/api/stream` for live state,
`/api/commands` for explicit requests, and `/api/runs`, `/api/analytics`,
`/api/export`, and `/api/audit` for reports. Admin setup and write arming are
local operations.

See the [machine handoff](eto-dose-tester-handoff.md) for commissioning
prerequisites. Give the PLC programmer a coherent stroke result interface with
per-channel validity, recipe and calibration revisions, retention and gap
behavior, and trace acquisition at the PLC if required by the approved spec.
Verify the machine with a production read-only profile first. Plant approval
and supervised acceptance govern each later remote action.
